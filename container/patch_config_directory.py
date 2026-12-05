"""Redirect user configuration only, preserving packaged application resources."""
from pathlib import Path
import sys
root = Path(sys.argv[1])
def replace(path, old, new, count=1):
    source = path.read_text()
    if source.count(old) != count:
        raise SystemExit(f"Config-directory patch no longer matches {path.name}; review required")
    path.write_text(source.replace(old, new))
p = root / "legal_helper/config.py"
replace(p, '_PROJECT_ROOT / _API_KEY_FILENAME', '_CONFIG_KEY_PATH', count=2)
replace(p, '_API_KEY_FILENAME = Path("legal_helper") / "api_key"', '_API_KEY_FILENAME = Path("legal_helper") / "api_key"\n_CONFIG_ROOT = Path(os.getenv("LEGAL_HELPER_CONFIG_DIR", str(_PROJECT_ROOT)))\n_CONFIG_KEY_PATH = (_CONFIG_ROOT / "api_key" if os.getenv("LEGAL_HELPER_CONFIG_DIR")\n                    else _PROJECT_ROOT / _API_KEY_FILENAME)')
replace(p, 'load_dotenv(_PROJECT_ROOT / ".env", override=False)', 'load_dotenv(_CONFIG_ROOT / ".env", override=False)')
replace(p, 'cfg_path = _PROJECT_ROOT / "config.yaml"', 'cfg_path = _CONFIG_ROOT / "config.yaml"')
p = root / "legal_helper/mcp/registry.py"
replace(p, 'path = root / ".mcp.json"', 'path = (Path(os.environ["LEGAL_HELPER_CONFIG_DIR"]) / "mcp.json"\n                if os.getenv("LEGAL_HELPER_CONFIG_DIR") else root / ".mcp.json")')
