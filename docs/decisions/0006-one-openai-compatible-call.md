# 0006 One OpenAI-compatible model call

Status: accepted
Date: 2026-12-23

## Context

The pipeline should not be tied to a local or a cloud model. Ollama, Gemini and most other providers accept the OpenAI chat completions format with a JSON schema. Tested on our Ollama server: `reasoning_effort: none` switches off thinking for `qwen3:4b` in that format too, so a separate Ollama call is not needed.

## Decision

One call, `POST {LLM_BASE_URL}/chat/completions`, with shared rate limit and retries. URL, model, key and reasoning effort come from `.env` or the environment. No provider-specific code.

## Consequences

- Switching between local and cloud is a change in `.env`, no code.
- Structured-output support differs per provider, so `validate_facts` checks every answer.
- With a cloud provider, claim data leaves our hardware.
- Run end to end on Ollama `qwen3:4b` and on Gemini `gemini-flash-lite-latest`: same decisions on all 40 claims.
- Gemini returned a temporary HTTP 403, so 403 is retried. A wrong key on a provider that answers 403 costs five retries per claim.
