# 0002 qwen3:4b as default model

Status: accepted
Date: 2026-12-23

## Context

The host runs inference on CPU. Measured generation speed: `qwen3:4b` 14 tok/s, `nemotron-3.5-bolt:e4b` 6 to 9 tok/s.

## Decision

Use `qwen3:4b` for all text and tool-calling steps. Use `nemotron-3.5-bolt:e4b` only when a step needs images or audio.

## Consequences

- About twice the throughput of the larger model.
- Weaker reasoning than a 7B+ model. Keep prompts and steps small.
