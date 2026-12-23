# 0001 Self-hosted Ollama

Status: accepted
Date: 2026-12-23

## Context

The workflow needs an LLM. `vivobook` already runs Ollama in Docker.

## Decision

Use that Ollama instance, exposed on port 11434 to the local network.

## Consequences

- No API costs, data stays on our hardware.
- CPU-only inference: small models, 8192 context, one request at a time.
- Ollama has no authentication. Anyone on the network can use it.
