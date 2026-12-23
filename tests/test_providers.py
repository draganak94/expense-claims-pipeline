import io
import json
import os
import tempfile
import unittest
import urllib.error
from pathlib import Path
from unittest.mock import patch

from expenses.facts import facts_schema, validate_facts
from expenses.providers import PROVIDERS, ask_model, load_env, settings

SCHEMA = facts_schema(1)
FACTS = {
    "note": "ok",
    "item_1": {"category": "meal", "alcohol": False},
    "transport_type": "none",
    "nights": 0,
    "client_name": "",
    "description_vague": False, "personal": False,
    "business_purpose_clear": True,
}


class ProvidersTest(unittest.TestCase):
    def build(self, name):
        return PROVIDERS[name]["build"]("http://host", "m", "key", "sys", "usr", SCHEMA)

    def test_ollama(self):
        url, headers, body = self.build("ollama")
        self.assertEqual(url, "http://host/api/chat")
        self.assertEqual(headers, {"Authorization": "Bearer key"})
        self.assertEqual(body["format"], SCHEMA)
        self.assertEqual(PROVIDERS["ollama"]["text"]({"message": {"content": "{}"}}), "{}")

    def test_gemini(self):
        with patch.dict(os.environ, {"LLM_PROVIDER": "gemini", "LLM_API_KEY": "key"}, clear=True):
            provider, base_url, model, api_key, _ = settings()
        self.assertEqual(provider["build"], PROVIDERS["openai"]["build"])
        self.assertEqual((base_url, model), ("https://generativelanguage.googleapis.com/v1beta/openai", "gemini-flash-lite-latest"))

    def test_load_env_keeps_existing_values(self):
        with tempfile.TemporaryDirectory() as folder, patch.dict(os.environ, {"LLM_MODEL": "kept"}, clear=True):
            path = Path(folder) / ".env"
            path.write_text("# note\nLLM_MODEL=ignored\nLLM_API_KEY='secret'\n\n")
            load_env(path)
            load_env(Path(folder) / "missing")
            self.assertEqual((os.environ["LLM_MODEL"], os.environ["LLM_API_KEY"]), ("kept", "secret"))

    def test_openai(self):
        url, headers, body = self.build("openai")
        self.assertEqual(url, "http://host/chat/completions")
        self.assertEqual(headers, {"Authorization": "Bearer key"})
        self.assertEqual(body["response_format"]["json_schema"]["schema"], SCHEMA)
        self.assertEqual(PROVIDERS["openai"]["text"]({"choices": [{"message": {"content": "{}"}}]}), "{}")

    @patch.dict(os.environ, {}, clear=True)
    def test_retries_on_503(self):
        failure = urllib.error.HTTPError("http://host", 503, "busy", {}, None)
        success = io.BytesIO(json.dumps({"message": {"content": '{"a": 1}'}}).encode())
        with patch("urllib.request.urlopen", side_effect=[failure, success]) as urlopen, patch("time.sleep") as sleep:
            self.assertEqual(ask_model("sys", "usr", SCHEMA), {"a": 1})
        self.assertEqual(urlopen.call_count, 2)
        sleep.assert_any_call(2)

    def test_settings_fail_early(self):
        for env, message in (({"LLM_PROVIDER": "nope"}, "unknown LLM_PROVIDER"), ({"LLM_PROVIDER": "gemini"}, "LLM_API_KEY"), ({"LLM_PROVIDER": "openai"}, "LLM_API_KEY")):
            with self.subTest(env), patch.dict(os.environ, env, clear=True), self.assertRaisesRegex(ValueError, message):
                settings()

    def test_validate_facts(self):
        self.assertEqual(validate_facts(FACTS, 1), FACTS)
        with self.assertRaises(ValueError):
            validate_facts(FACTS, 2)
        for bad in ({"nights": True}, {"transport_type": "boat"}, {"personal": "no"}, {"item_1": {"category": "food", "alcohol": False}}):
            with self.subTest(bad), self.assertRaises(ValueError):
                validate_facts(FACTS | bad, 1)
