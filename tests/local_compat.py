"""Regression checks against the patched upstream modules, with no network."""
import os
from unittest.mock import patch
from legal_helper import tool_exposure as exposure, workflow, authoring
from legal_helper.config import Settings
from legal_helper import tools as skill_tools
from legal_helper.tools import mcp_tools
from legal_helper.mcp.registry import McpServerSpec
from legal_helper.local_compat import filter_mcp_tools, local_prompt
from legal_helper.providers.openai_provider import _tool_to_openai, _call_local_tool

spec = McpServerSpec(name="search_rotation", transport="http", url="http://tools.invalid/mcp")
schema = {"name": "search_web", "description": "Search web", "inputSchema": {"type": "object", "properties": {"query": {"type": "string"}}, "required": ["query"]}}
search = mcp_tools._wrap_as_function_tool(spec, schema)
fetch = mcp_tools._wrap_as_function_tool(spec, {**schema, "name": "fetch_url"})
assert search is not None and fetch is not None
settings = Settings(provider="openai", default_jurisdiction="UK", enable_web_search=False, enable_web_fetch=False)

def names(tools):
    return {exposure.tool_name(t) for t in tools}

with patch.dict(os.environ, {}, clear=True):
    assert filter_mcp_tools([search, fetch]) == [search, fetch]
    assert local_prompt("hosted web search") == "hosted web search"
    deferred = [exposure._with_defer(search, True)]
    assert exposure.is_deferred(deferred[0])
    assert any(t.get("type") == "tool_search" for t in exposure.openai_tools([_tool_to_openai(t) for t in deferred]))
    with patch.object(mcp_tools, "visible_mcp_function_tools", return_value=[search]) as discover:
        assert search.name not in names(workflow.author_tool_surface(settings))
        discover.assert_not_called()

local = {"LEGAL_HELPER_DEFER_TOOLS": "0", "LEGAL_HELPER_AUTHOR_MCP": "1", "LEGAL_HELPER_MCP_ALLOWLIST": "search_rotation__search_web,national_archives__*"}
with patch.dict(os.environ, local, clear=True):
    assert filter_mcp_tools([search, fetch]) == [search]
    with patch.dict(os.environ, {"LEGAL_HELPER_MCP_ALLOWLIST": ""}):
        assert filter_mcp_tools([search]) == []
    with patch.dict(os.environ, {"LEGAL_HELPER_MCP_ALLOWLIST": "search_rotation__*"}):
        assert filter_mcp_tools([search, fetch]) == [search, fetch]
    with patch.object(mcp_tools, "visible_mcp_specs", return_value=[spec]), patch.object(mcp_tools, "_tools_list_for", return_value=(schema, {**schema, "name": "fetch_url"})):
        actual = mcp_tools.visible_mcp_function_tools(["UK"], [])
        assert names(actual) == {search.name}
        assert search.name in names(workflow.author_tool_surface(settings))
        assert search.name not in names(workflow.author_tool_surface(settings, legal=False, workflow=False))
        for allowed, expected in [(None, True), (set(), False), ({search.name}, True), ({fetch.name}, False)]:
            with patch.object(skill_tools, "_skill_allowed_connectors", return_value=allowed), patch.object(skill_tools, "is_external_skill", return_value=False):
                selected = skill_tools.skill_tools_for_task("review-contract", jurisdictions=["UK"])
                assert (search.name in names(selected)) == expected, allowed
                assert fetch.name not in names(selected)
    loaded = exposure.mark_deferred(deferred)
    assert not any(exposure.is_deferred(t) for t in loaded)
    defs = exposure.openai_tools([_tool_to_openai(t) for t in loaded])
    assert all(d["type"] == "function" and "defer_loading" not in d for d in defs)
    assert defs[0]["name"] == search.name
    assert "query" in defs[0]["parameters"]["properties"]
    assert not any(exposure.is_deferred(t) for t in exposure.anthropic_tools(deferred))
    assert "Tools on demand" not in exposure.on_demand_block()
    prompt = authoring.author_system_prompt(settings)
    assert "hosted web search" not in prompt
    assert "UK legislation, not case" in prompt
    assert "No provider-native tool discovery" in prompt
    # Exercise the real OpenAI -> BetaFunctionTool -> native MCP dispatch path.
    with patch.object(mcp_tools, "http_call_tool", return_value='{"url":"https://example.org","text":"fixture"}') as call:
        result = _call_local_tool({search.name: search}, search.name, '{"query":"legislation"}')
        call.assert_called_once_with(spec, "search_web", {"query": "legislation"})
        assert "fixture" in result
print("Local tool exposure, MCP permission intersection, prompt and dispatch tests passed")
