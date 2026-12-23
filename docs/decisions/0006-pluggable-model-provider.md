# 0006 Pluggable model provider

Status: accepted
Date: 2026-12-23

## Context

The pipeline should not be tied to a local or a cloud model. Most providers, Gemini included, accept the OpenAI chat completions format. Ollama accepts it too, but only its own API lets us switch off thinking and set the context size.

## Decision

Two call styles behind one `ask_model` with shared rate limit and retries: `ollama` and `openai`. `gemini` is the `openai` style with Google's URL and model as defaults. Provider, URL, model and key come from `.env` or the environment.

## Consequences

- A new OpenAI-compatible provider needs no code, only `.env` values.
- Structured-output support differs per provider, so `validate_facts` checks every answer.
- With a cloud provider, claim data leaves our hardware.
- Only Ollama was run end to end.
