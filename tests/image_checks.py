import json
from html.parser import HTMLParser
from urllib.request import urlopen
from urllib.parse import urljoin, urlparse

base = "http://127.0.0.1:8010/"
class Assets(HTMLParser):
    paths = []
    font_stylesheets = []
    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == "script" and attrs.get("src"):
            self.paths.append(attrs["src"])
        if tag == "link" and attrs.get("rel") == "stylesheet":
            href = attrs["href"]
            if urlparse(href).hostname == "fonts.googleapis.com":
                self.font_stylesheets.append(href)
            else:
                self.paths.append(href)
p = Assets()
p.feed(urlopen(base, timeout=5).read().decode())
assert p.paths, "UI references no compiled assets"
for path in p.paths:
    assert not path.startswith(("http:", "https:", "//")), "UI asset is not baked in"
    with urlopen(urljoin(base, path), timeout=10) as response:
        assert response.status == 200
        assert "text/html" not in response.headers.get("Content-Type", ""), path
        assert response.read(1), path
from legal_helper.config import load_settings
from openai import OpenAI
s = load_settings()
assert s.provider == "openai"
assert s.openai_model == s.openai_fast_model == "test-model"
assert s.default_jurisdiction == "UK"
assert not s.learning_enabled and not s.enable_web_search
assert str(OpenAI(api_key=s.openai_api_key).base_url) == "http://127.0.0.1:1/v1/"
