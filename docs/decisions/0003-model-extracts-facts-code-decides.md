# 0003 Model extracts facts, code decides

Status: accepted
Date: 2026-12-23

## Context

A 4B model is unreliable at arithmetic and thresholds.

## Decision

The model reports facts about a claim. Deterministic code applies the limits and sets the decision.

## Consequences

- Decisions are reproducible and testable without the model.
- Injected text in a document cannot directly set a decision. It can still skew the reported facts.
- A new policy rule may need both a prompt field and code.
