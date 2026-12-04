"""Include configured main models first in UI options; reject upstream drift."""
from pathlib import Path
import sys

path = Path(sys.argv[1]) / "legal_helper/server.py"
source = path.read_text()
for provider in ("claude_code", "openai", "anthropic"):
    old = f'[*settings.high_effort_models_for_provider("{provider}"), settings.{provider}_fast_model]'
    new = f'[settings.{provider}_model, *settings.high_effort_models_for_provider("{provider}"), settings.{provider}_fast_model]'
    if source.count(old) != 1:
        raise SystemExit(f"Runtime model patch no longer matches {provider}; review required")
    source = source.replace(old, new, 1)
path.write_text(source)
