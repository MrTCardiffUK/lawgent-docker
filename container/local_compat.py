"""Opt-in local tool exposure policy; no transport or provider replacement."""
from fnmatch import fnmatchcase
import os


def defer_tools() -> bool:
    return os.getenv("LEGAL_HELPER_DEFER_TOOLS", "1").strip().lower() not in {"0", "false", "no", "off"}


def author_mcp() -> bool:
    return os.getenv("LEGAL_HELPER_AUTHOR_MCP", "0").strip().lower() in {"1", "true", "yes", "on"}


def filter_mcp_tools(tools):
    """Additional ceiling on MCP access; never overrides skill permissions.

    Unset preserves upstream. Explicit empty denies all, rather than silently
    granting access after a malformed deployment-variable substitution.
    """
    raw = os.getenv("LEGAL_HELPER_MCP_ALLOWLIST")
    if raw is None:
        return list(tools)
    patterns = [p.strip() for p in raw.split(",") if p.strip()]
    return [tool for tool in tools if any(fnmatchcase(tool.name, p) for p in patterns)]


def local_prompt(text: str) -> str:
    if defer_tools():
        return text
    text = text.replace("hosted web search and fetch", "the explicitly registered search and retrieval functions")
    text = text.replace("hosted web search", "an available search function")
    return text + """\n\n# Local provider capabilities
Use only functions actually present in this request. Call them directly using
structured function calls; there is no provider-native tool search or hidden
tool discovery. Do not emit pseudo tool calls in answer text. When available,
use search_rotation__search_web for web search and search_rotation__fetch_url
to read pages. National Archives MCP tools provide UK legislation, not case
law. Follow each registered tool's schema; do not invent tool names or arguments.
Read primary-source text before citing it, verify the title, provision and URL
against the returned text, and distinguish verified citations from unresolved
ones. A search snippet alone does not verify a quotation. If a necessary tool
is unavailable or fails, state that limitation; never claim retrieval occurred.
Specialists retain their own connector permissions; delegation does not grant
access to otherwise unavailable tools."""
