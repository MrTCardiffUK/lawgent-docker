"""Opt-in deployment acceptance test; uses existing runtime credentials/config.
Run inside the deployed container, never in public CI. Makes real read-only MCP
and model requests. Prints tool names and pass/fail only, not keys or endpoints.
"""
import json
import re
import sys
from types import SimpleNamespace
from unittest.mock import patch
from legal_helper.tools import mcp_tools
from legal_helper.mcp.adapter import qualify_mcp_tool_name
from legal_helper.config import load_settings
from legal_helper.workflow import author_tool_surface
from legal_helper.authoring import author_system_prompt
from legal_helper.providers.base import build_provider
from legal_helper.local_compat import author_mcp, defer_tools


def main():
    assert author_mcp() and not defer_tools(), "Enable local compatibility first"
    settings = load_settings(refresh=True)
    assert not settings.enable_web_search and not settings.enable_web_fetch
    tools = author_tool_surface(settings)
    names = {getattr(t, "name", "") for t in tools}
    required = {"search_rotation__search_web", "search_rotation__fetch_url"}
    assert required <= names, "Required Search Rotation tools are not exposed"
    assert any(n.startswith("national_archives__") for n in names), "No National Archives tools exposed"
    provider = build_provider(settings)
    tasks = [
        ("web_search", "Use search_rotation__search_web to find the official legislation.gov.uk page for the Human Rights Act 1998. Return its title and URL.", lambda n: n == "search_rotation__search_web"),
        ("webpage_retrieval", "Use search_rotation__fetch_url to read https://www.legislation.gov.uk/ukpga/1998/42/section/6 . State the section heading and cite the URL.", lambda n: n == "search_rotation__fetch_url"),
        ("uk_legislation", "Use the National Archives MCP legislation tools to retrieve section 6 of the Human Rights Act 1998. Read the tool schemas and use the appropriate discovery/lookup steps. Return its heading, one short quotation and source URL. This is legislation, not case law.", lambda n: n.startswith("national_archives__")),
        ("citation_verification", "Verify this citation against retrieved primary text, using National Archives MCP or search_rotation__fetch_url: Human Rights Act 1998, section 6(1), 'It is unlawful for a public authority to act in a way which is incompatible with a Convention right.' Fetch https://www.legislation.gov.uk/ukpga/1998/42/section/6 if needed. Report whether the quotation matches and give the source URL; do not rely on model memory.", lambda n: n.startswith("national_archives__") or n == "search_rotation__fetch_url"),
    ]
    for label, prompt, matches in tasks:
        observed = []
        original = mcp_tools.http_call_tool
        def record(spec, name, arguments):
            output = original(spec, name, arguments)
            observed.append(SimpleNamespace(name=qualify_mcp_tool_name(spec.name, name), result=output))
            return output
        with patch.object(mcp_tools, "http_call_tool", side_effect=record):
            result = provider.run(author_system_prompt(settings), [{"role": "user", "content": prompt}], tools, max_iterations=8)
        called = {c.name for c in result.tool_calls}
        evidence = [c for c in observed if c.name in called and matches(c.name) and c.result]
        assert evidence, f"{label}: model did not execute the required tool"
        assert result.text.strip(), f"{label}: empty answer"
        for call in evidence:
            try:
                payload = json.loads(call.result)
            except (ValueError, TypeError):
                payload = None
            assert not (isinstance(payload, dict) and (payload.get("error") or payload.get("isError"))), f"{label}: MCP returned an error"
        if label == "citation_verification":
            text = re.sub(r"\s+", " ", " ".join(c.result for c in evidence)).lower()
            quote = "it is unlawful for a public authority to act in a way which is incompatible with a convention right"
            assert quote in text, "citation_verification: exact quotation not present in retrieved evidence"
            assert "legislation.gov.uk" in text, "citation_verification: primary source URL absent from evidence"
        print(json.dumps({"check": label, "status": "passed", "tools": [c.name for c in evidence]}), flush=True)


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        # Avoid printing provider exceptions that may contain private connection details.
        print(json.dumps({"status": "failed", "error_type": type(exc).__name__}), flush=True)
        sys.exit(1)
