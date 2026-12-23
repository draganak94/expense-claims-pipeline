import json
import os
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

RETRIES = 5
RETRYABLE = (408, 429, 500, 502, 503, 504)

last_call = [0.0]


def log(message):
    print(message, file=sys.stderr, flush=True)


def build_ollama(base_url, model, api_key, system, user, schema):
    headers = {"Authorization": f"Bearer {api_key}"} if api_key else {}
    return f"{base_url}/api/chat", headers, {
        "model": model,
        "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
        "format": schema,
        "stream": False,
        "think": False,
        "options": {"temperature": 0, "num_ctx": 4096},
    }


def text_ollama(response):
    return response["message"]["content"]


def build_openai(base_url, model, api_key, system, user, schema):
    return f"{base_url}/chat/completions", {"Authorization": f"Bearer {api_key}"}, {
        "model": model,
        "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
        "temperature": 0,
        "response_format": {"type": "json_schema", "json_schema": {"name": "facts", "strict": True, "schema": schema}},
    }


def text_openai(response):
    return response["choices"][0]["message"]["content"]


PROVIDERS = {
    "ollama": {"build": build_ollama, "text": text_ollama, "base_url": "http://vivobook:11434", "model": "qwen3:4b", "needs_key": False},
    "gemini": {"build": build_openai, "text": text_openai, "base_url": "https://generativelanguage.googleapis.com/v1beta/openai", "model": "gemini-flash-lite-latest", "needs_key": True},
    "openai": {"build": build_openai, "text": text_openai, "base_url": "https://api.openai.com/v1", "model": "gpt-4o-mini", "needs_key": True},
}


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
    name = os.environ.get("LLM_PROVIDER", "ollama")
    if name not in PROVIDERS:
        raise ValueError(f"unknown LLM_PROVIDER {name!r}, use one of: {', '.join(PROVIDERS)}")
    provider = PROVIDERS[name]
    api_key = os.environ.get("LLM_API_KEY")
    if provider["needs_key"] and not api_key:
        raise ValueError(f"LLM_API_KEY must be set for LLM_PROVIDER={name}")
    base_url = os.environ.get("LLM_BASE_URL", provider["base_url"]).rstrip("/")
    model = os.environ.get("LLM_MODEL", provider["model"])
    return provider, base_url, model, api_key, 60 / float(os.environ.get("REQUESTS_PER_MINUTE", "15"))


def ask_model(system, user, schema):
    provider, base_url, model, api_key, min_interval = settings()
    url, headers, body = provider["build"](base_url, model, api_key, system, user, schema)
    request = urllib.request.Request(url, data=json.dumps(body).encode(), headers={"Content-Type": "application/json"} | headers)
    for attempt in range(RETRIES):
        wait = last_call[0] + min_interval - time.monotonic()
        if wait > 0:
            time.sleep(wait)
        last_call[0] = time.monotonic()
        delay = 2 ** attempt * 2
        try:
            with urllib.request.urlopen(request, timeout=300) as response:
                return json.loads(provider["text"](json.load(response)))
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
