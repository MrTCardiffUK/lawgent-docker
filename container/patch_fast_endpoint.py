"""Apply the optional fast OpenAI endpoint patch; fail closed on upstream drift."""
from pathlib import Path
import sys

path = Path(sys.argv[1]) / "legal_helper/providers/openai_provider.py"
source = path.read_text()
old = '''        if not settings.openai_api_key:
            raise RuntimeError("OPENAI_API_KEY is not set")
        self.settings = settings
        # Generous timeout (parity with the Anthropic provider) so a long
        # non-streaming generation at the raised max_tokens isn't cut off by
        # the SDK's default ~10-minute timeout.
        self.client = OpenAI(api_key=settings.openai_api_key, timeout=1800.0)'''
new = '''        import os

        api_key = (os.getenv("OPENAI_FAST_API_KEY") if fast else None) or settings.openai_api_key
        base_url = os.getenv("OPENAI_FAST_BASE_URL") if fast else None
        if not api_key:
            raise RuntimeError("OPENAI_API_KEY or applicable OPENAI_FAST_API_KEY is not set")
        self.settings = settings
        # Preserve SDK default endpoint resolution when no fast override is set.
        kwargs = {"base_url": base_url} if base_url else {}
        self.client = OpenAI(api_key=api_key, timeout=1800.0, **kwargs)'''
if source.count(old) != 1:
    raise SystemExit("Fast endpoint patch no longer matches upstream; review required")
path.write_text(source.replace(old, new, 1))
