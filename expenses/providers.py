import json
import os
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

RETRIES = 5
RETRYABLE = (403, 408, 429, 500, 502, 503, 504)

last_call = [0.0]


def log(message):
    print(message, file=sys.stderr, flush=True)


DEFAULTS = {
    "LLM_BASE_URL": "http://vivobook:11434/v1",
    "LLM_MODEL": "qwen3:4b",
    "LLM_REASONING_EFFORT": "none",
    "REQUESTS_PER_MINUTE": "15",
}


def build_request(base_url, model, api_key, effort, system, user, schema):
    headers = {"Content-Type": "application/json"}
    if api_key:
        headers["Authorization"] = f"Bearer {api_key}"
    body = {
        "model": model,
        "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
        "temperature": 0,
        "response_format": {"type": "json_schema", "json_schema": {"name": "facts", "strict": True, "schema": schema}},
    }
    if effort:
        body["reasoning_effort"] = effort
    return f"{base_url}/chat/completions", headers, body


def load_env(path=".env"):
    try:
        lines = Path(path).read_text(encoding="utf-8").splitlines()
    except FileNotFoundError:
        return
    for line in lines:
        name, separator, value = line.partition("=")
        if separator and not name.lstrip().startswith("#"):
            os.environ.setdefault(name.strip(), value.strip().strip("'\""))


def settings():
    values = {name: os.environ.get(name, default).strip() for name, default in DEFAULTS.items()}
    try:
        min_interval = 60 / float(values["REQUESTS_PER_MINUTE"])
    except (ValueError, ZeroDivisionError):
        raise ValueError(f"REQUESTS_PER_MINUTE must be a positive number, got {values['REQUESTS_PER_MINUTE']!r}") from None
    if min_interval < 0 or not values["LLM_BASE_URL"] or not values["LLM_MODEL"]:
        raise ValueError("LLM_BASE_URL, LLM_MODEL and a positive REQUESTS_PER_MINUTE must be set")
    api_key = os.environ.get("LLM_API_KEY", "").strip()
    return values["LLM_BASE_URL"].rstrip("/"), values["LLM_MODEL"], api_key, values["LLM_REASONING_EFFORT"], min_interval


def ask_model(system, user, schema):
    base_url, model, api_key, effort, min_interval = settings()
    url, headers, body = build_request(base_url, model, api_key, effort, system, user, schema)
    request = urllib.request.Request(url, data=json.dumps(body).encode(), headers=headers)
    for attempt in range(RETRIES):
        wait = last_call[0] + min_interval - time.monotonic()
        if wait > 0:
            time.sleep(wait)
        last_call[0] = time.monotonic()
        delay = 2 ** attempt * 2
        try:
            with urllib.request.urlopen(request, timeout=300) as response:
                return json.loads(json.load(response)["choices"][0]["message"]["content"])
        except urllib.error.HTTPError as error:
            if error.code not in RETRYABLE:
                raise
            retry_after = error.headers.get("Retry-After") or ""
            delay = max(delay, int(retry_after)) if retry_after.isdigit() else delay
            problem = f"HTTP {error.code}"
        except (urllib.error.URLError, TimeoutError, ConnectionError, ValueError, KeyError, IndexError) as error:
            problem = repr(error)
        log(f"  model call failed ({problem}), retry {attempt + 1}/{RETRIES} in {delay}s")
        time.sleep(delay)
    raise RuntimeError(f"model unavailable after {RETRIES} attempts")
