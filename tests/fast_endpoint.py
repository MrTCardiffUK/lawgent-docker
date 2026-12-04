"""Verify endpoint and credential selection without network calls."""
import os
from types import SimpleNamespace
from unittest.mock import patch
from legal_helper.providers import openai_provider as provider

settings = SimpleNamespace(openai_api_key="main-key", openai_model="main", openai_fast_model="fast", openai_reasoning_effort="none")
for env, fast, expected in [
    ({}, False, {"api_key": "main-key", "timeout": 1800.0}),
    ({}, True, {"api_key": "main-key", "timeout": 1800.0}),
    ({"OPENAI_FAST_BASE_URL": "http://fast.invalid/v1", "OPENAI_FAST_API_KEY": "fast-key"}, False, {"api_key": "main-key", "timeout": 1800.0}),
    ({"OPENAI_FAST_BASE_URL": "http://fast.invalid/v1", "OPENAI_FAST_API_KEY": "fast-key"}, True, {"api_key": "fast-key", "timeout": 1800.0, "base_url": "http://fast.invalid/v1"}),
    ({"OPENAI_FAST_BASE_URL": "http://fast.invalid/v1"}, True, {"api_key": "main-key", "timeout": 1800.0, "base_url": "http://fast.invalid/v1"}),
    ({"OPENAI_FAST_BASE_URL": "", "OPENAI_FAST_API_KEY": ""}, True, {"api_key": "main-key", "timeout": 1800.0}),
]:
    with patch.dict(os.environ, env, clear=True), patch.object(provider, "OpenAI") as client:
        instance = provider.OpenAIProvider(settings, fast=fast)
        client.assert_called_once_with(**expected)
        assert instance.model == ("fast" if fast else "main")
print("Fast endpoint tests passed")
