"""Small, fail-closed upstream patch for opt-in local function calling."""
from pathlib import Path
import sys

root = Path(sys.argv[1]) / "legal_helper"

def replace(file, old, new, count=1):
    path = root / file
    source = path.read_text()
    if source.count(old) != count:
        raise SystemExit(f"Local compatibility patch no longer matches {file}; review upstream changes")
    path.write_text(source.replace(old, new))

replace("tool_exposure.py", "import copy\n", "import copy\nfrom .local_compat import defer_tools\n")
replace("tool_exposure.py", "    out: list[Any] = []\n    for tool in tools:", "    if not defer_tools():\n        return [_with_defer(tool, None) for tool in tools]\n    out: list[Any] = []\n    for tool in tools:")
replace("tool_exposure.py", "    deferred = [t for t in tools if is_deferred(t)]", "    if not defer_tools():\n        return [_with_defer(t, None) for t in tools if not (isinstance(t, dict) and str(t.get('type', '')).startswith('tool_search'))]\n    deferred = [t for t in tools if is_deferred(t)]")
replace("tool_exposure.py", "    deferred = [d for d in defs if d.get(\"defer_loading\")]", "    if not defer_tools():\n        return [_with_defer(d, None) for d in defs if d.get('type') != 'tool_search']\n    deferred = [d for d in defs if d.get(\"defer_loading\")]")
replace("tool_exposure.py", '    descriptions = {**GROUP_DESCRIPTIONS, **_live_descriptions(), **pack_group_descriptions()}\n    lines =', '    if not defer_tools():\n        return "# Available tools\\nCall the registered functions directly. No provider-native tool discovery is available."\n    descriptions = {**GROUP_DESCRIPTIONS, **_live_descriptions(), **pack_group_descriptions()}\n    lines =')
# Filter at the existing registry-to-function boundary; keep discovery and transport intact.
replace("tools/mcp_tools.py", '    return out\n', '    from ..local_compat import filter_mcp_tools\n\n    return filter_mcp_tools(out)\n')
# workflow=False is also used for a specialist surface: never bypass its permissions.
replace("workflow.py", '    # Capability-side tools wait behind the provider\'s tool search.\n', '''    from .local_compat import author_mcp

    if workflow and author_mcp():
        from .tools.mcp_tools import visible_mcp_function_tools
        from .tools import _active_pack_jurisdictions

        packs = list(settings.active_domain_packs)
        jurisdictions = list(dict.fromkeys([
            settings.default_jurisdiction, *settings.secondary_jurisdictions,
            *_active_pack_jurisdictions(packs),
        ]))
        tools.extend(visible_mcp_function_tools(jurisdictions, packs))
    # Capability-side tools wait behind the provider's tool search.
''')
replace("authoring.py", '    return "\\n\\n".join(blocks) + _build_parent_addendum(settings)', '    from .local_compat import local_prompt\n\n    return local_prompt("\\n\\n".join(blocks) + _build_parent_addendum(settings))')
