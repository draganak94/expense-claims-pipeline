# Requirements

One requirement per line. Mark each `must` or `should`.

## Functional

- must: run from the command line with `python3 -m expenses`.
- must: read claims from `data/claims.csv`, their PDFs from `data/documents/` and the policy from `policy.json`.
- must: write one row per claim to `results.csv` with columns `id`, `category`, `amount_eur`, `decision`, `reasoning`.
- must: use only `APPROVED`, `REJECTED` or `MANUAL_REVIEW` as decision.
- must: use only `meal`, `transport`, `accommodation`, `equipment`, `software`, `services` or `other` as category.
- must: write `amount_eur` with two decimals.
- must: give readable reasoning that tells a reviewer what to check.
- must: approve a meal up to 30 EUR, or up to 80 EUR with a client whose name is stated.
- must: always approve public transport, and a taxi only when it is for business.
- must: approve accommodation up to 120 EUR per night.
- must: approve equipment, software and services up to and including 200 EUR, and send more than 200 EUR to manual review.
- must: not reimburse alcohol.
- must: not reimburse personal expenses.
- must: require a clear business purpose for every claim.
- must: require the claimed amount to match the document.
- must: send a document submitted more than once to manual review.
- must: send a credit note (negative amount) to manual review.
- must: work with any OpenAI-compatible API, local or cloud (Ollama, Gemini, OpenAI and others), set in `.env` or the environment.
- must: space model requests by a configurable rate (`REQUESTS_PER_MINUTE`, default 15).
- must: retry rate limits, server errors, timeouts and connection errors with exponential backoff, honouring `Retry-After`.
- must: not crash on bad input or a failed model call; send the claim to manual review.
- must: never store the API key in the repo.

## Non-functional

- should: default to the self-hosted Ollama instance.
- must: fit in an 8192-token context.
- must: handle one model request at a time.
- should: use only the Python standard library plus `pdftotext`.
