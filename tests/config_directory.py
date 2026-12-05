"""Exercise seeded files, real loaders, env precedence and restart preservation."""
from pathlib import Path
import json
import os
from legal_helper.config import load_settings
from legal_helper.mcp.registry import load_registry

root = Path(os.environ["LEGAL_HELPER_CONFIG_DIR"])
assert set(("config.yaml", "mcp.json", ".env", "api_key")) <= {p.name for p in root.iterdir()}
assert json.loads((root / "mcp.json").read_text()) == {"mcpServers": {}}
assert "test-only-not-a-secret" not in (root / "api_key").read_text()
p = root / "config.yaml"
p.write_text(p.read_text().replace("citation_style: oscola", "citation_style: bluebook"))
(root / ".env").write_text("CONFIG_PERSISTENCE_CHECK=kept\nOPENAI_MODEL=must-not-override-portainer\n")
(root / "api_key").write_text("OPENAI_API_KEY=must-not-override-portainer\n")
settings = load_settings(refresh=True)
assert settings.citation_style == "bluebook"
assert settings.openai_model == "test-model"
assert settings.openai_api_key == "test-only-not-a-secret"
assert settings.api_key_path == root / "api_key"
(root / "mcp.json").write_text(json.dumps({"mcpServers": {"config-test": {"type": "http", "url": "http://tools.invalid/mcp"}}}))
assert any(spec.name == "config-test" for spec in load_registry())
print("Persistent config loaders and environment precedence checks passed")
