# 0004 Schema-constrained output

Status: accepted
Date: 2026-12-23

## Context

Code reads the model reply, so it must parse and cover every line item.

## Decision

Pass a JSON schema in the request (`response_format` of type `json_schema`), built per document with one `item_N` object per line item.

## Consequences

- Output parses and covers every line.
- The schema constrains the shape, not whether the facts are right.
