import io
import json
import os
import tempfile
import unittest
import urllib.error
from pathlib import Path
from unittest.mock import patch

from expenses.facts import facts_schema, validate_facts
from expenses.providers import ask_model, build_request, load_env, settings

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
    def test_request_shape(self):
        url, headers, body = build_request("http://host/v1", "m", "key", "none", "sys", "usr", SCHEMA)
        self.assertEqual(url, "http://host/v1/chat/completions")
        self.assertEqual(headers["Authorization"], "Bearer key")
        self.assertEqual(body["response_format"]["json_schema"]["schema"], SCHEMA)
        self.assertEqual((body["model"], body["reasoning_effort"]), ("m", "none"))

    def test_optional_key_and_effort(self):
        _, headers, body = build_request("http://host/v1", "m", "", "", "sys", "usr", SCHEMA)
        self.assertNotIn("Authorization", headers)
        self.assertNotIn("reasoning_effort", body)

    def test_load_env_keeps_existing_values(self):
        with tempfile.TemporaryDirectory() as folder, patch.dict(os.environ, {"LLM_MODEL": "kept"}, clear=True):
            path = Path(folder) / ".env"
            path.write_text("# note\nLLM_MODEL=ignored\nLLM_API_KEY='secret'\nLLM_REASONING_EFFORT=\n")
            load_env(path)
            load_env(Path(folder) / "missing")
            self.assertEqual(settings()[1:4], ("kept", "secret", ""))

    @patch.dict(os.environ, {}, clear=True)
    def test_retries_on_503(self):
        failure = urllib.error.HTTPError("http://host", 503, "busy", {}, None)
        success = io.BytesIO(json.dumps({"choices": [{"message": {"content": '{"a": 1}'}}]}).encode())
        with patch("urllib.request.urlopen", side_effect=[failure, success]) as urlopen, patch("time.sleep") as sleep:
            self.assertEqual(ask_model("sys", "usr", SCHEMA), {"a": 1})
        self.assertEqual(urlopen.call_count, 2)
        sleep.assert_any_call(2)

    def test_settings_fail_early(self):
        for env in ({"REQUESTS_PER_MINUTE": "fast"}, {"REQUESTS_PER_MINUTE": "0"}, {"LLM_MODEL": ""}):
            with self.subTest(env), patch.dict(os.environ, env, clear=True), self.assertRaises(ValueError):
                settings()

    def test_validate_facts(self):
        self.assertEqual(validate_facts(FACTS, 1), FACTS)
        with self.assertRaises(ValueError):
            validate_facts(FACTS, 2)
        for bad in ({"nights": True}, {"transport_type": "boat"}, {"personal": "no"}, {"item_1": {"category": "food", "alcohol": False}}):
            with self.subTest(bad), self.assertRaises(ValueError):
                validate_facts(FACTS | bad, 1)
