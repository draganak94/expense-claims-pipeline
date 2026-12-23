# 0005 pdftotext and regex parser

Status: accepted
Date: 2026-12-23

## Context

The documents are text PDFs with one layout. A vision model is slow on CPU and needs a model switch.

## Decision

Extract text with `pdftotext` and parse it with regex. Do not send PDFs to a vision model.

## Consequences

- Parsing is fast and repeatable.
- Requires poppler-utils.
- Scanned or differently laid out documents fail the sum check and go to `MANUAL_REVIEW`.
