# Expense claims pipeline

AI pipeline that processes employee expense claims. For each claim it reads the attached PDF and writes the expense category, the amount in EUR and a decision (`APPROVED`, `REJECTED` or `MANUAL_REVIEW`) with a short explanation.

## Run

Requirements: Python 3.10+, `pdftotext` (`sudo apt install poppler-utils`) and a model behind an OpenAI-compatible API. No Python packages to install.

```sh
cp .env.example .env
python3 -m expenses
```

This reads `data/claims.csv`, `data/documents/` and `policy.json` and writes `results.csv`. Progress and the raw model answer for each claim go to stderr. All four paths can be changed, see `python3 -m expenses --help`.

The model is set in `.env` (environment variables of the same name win over the file). There is one kind of call, the OpenAI chat completions format, which Ollama, Gemini, OpenAI, Groq, OpenRouter, LM Studio and vLLM all accept. Local or cloud is only a different URL.

| Variable | Default | Meaning |
|----------|---------|---------|
| `LLM_BASE_URL` | `http://vivobook:11434/v1` | API base URL |
| `LLM_MODEL` | `qwen3:4b` | Model name |
| `LLM_API_KEY` | not set | Sent as a bearer token when set |
| `LLM_REASONING_EFFORT` | `none` | Switches off thinking on models that think by default. Leave empty for models that do not accept it |
| `REQUESTS_PER_MINUTE` | `15` | Rate limit for model calls |

Local Ollama, as in `.env.example`:

```sh
LLM_BASE_URL=http://localhost:11434/v1
LLM_MODEL=qwen3:4b
LLM_REASONING_EFFORT=none
```

Google Gemini (free key from aistudio.google.com/api-keys):

```sh
LLM_BASE_URL=https://generativelanguage.googleapis.com/v1beta/openai
LLM_MODEL=gemini-flash-lite-latest
LLM_API_KEY=your-key
LLM_REASONING_EFFORT=
```

API key: put it in `.env` as `LLM_API_KEY`. `.env` is in `.gitignore`, so it is never committed; only `.env.example` without a key is in the repository. A self-hosted Ollama needs no key.

Tests (no model needed): `python3 -m unittest`

## Layout

- `expenses/__main__.py`: command line
- `expenses/pipeline.py`: runs all claims and writes the results
- `expenses/documents.py`: PDF text and parser
- `expenses/facts.py`: prompt, schema and check of the model's answer
- `expenses/providers.py`: model call, `.env` loading, rate limit and retries
- `.env.example`: model settings to copy into `.env`
- `expenses/policy.py`: policy rules and decision
- `tests/`: unit tests
- `policy.json`: limits and rule texts
- `deploy/docker-compose.yml`: Ollama server for the model host

## Model

Main model: `qwen3:4b` on a self-hosted Ollama server (CPU only, about 14 tokens per second). `results.csv` comes from this model.

- No API cost, no daily quota, and claim data stays on our hardware.
- The output is constrained to a JSON schema, so the answer always parses.
- A 4B model is weak at arithmetic and at applying several rules at once. The pipeline is built around that: the model is asked only for facts it is good at, and never for the decision.

One run of 40 claims takes about 10 minutes, one request at a time.

Cross-check: the same code was run on Google `gemini-flash-lite-latest` (free tier, 15 requests per minute) and the output is in `results_gemini.csv`. That run took 3 minutes. Both models give the same decision and amount on all 40 claims. Categories differ on one claim, noted under "With more time". During the Gemini run the API returned several HTTP 503 and one 403; all were retried and no claim was lost.

### Where the model ran

The committed `results.csv` was produced with the model on a second PC on the local network, not on the machine that ran the pipeline:

- Host `vivobook`: AMD Ryzen 5 5600H, 16 GB RAM, no GPU in use, Ollama in Docker on port 11434.
- Limits: one model loaded, one request at a time, 8192 token context.
- The pipeline reached it over HTTP at `http://vivobook:11434`.

To set up the same server, on the model host:

```sh
docker compose -f deploy/docker-compose.yml up -d
docker exec ollama ollama pull qwen3:4b
```

`deploy/docker-compose.yml` sets those limits (`OLLAMA_NUM_PARALLEL`, `OLLAMA_MAX_LOADED_MODELS`, `OLLAMA_CONTEXT_LENGTH`) and keeps models in a named volume. Then point the pipeline at it with `LLM_BASE_URL=http://<host>:11434/v1`. Ollama has no authentication, so keep the port inside a trusted network.

## How it arrives at a result

1. **Read the document, no AI.** `pdftotext` extracts the text. A small parser reads the vendor, document number, date and time, line items and the total. If the line items do not add up to the total, or the currency is not EUR, the claim goes to `MANUAL_REVIEW`.
2. **Ask the model for facts.** One call per claim with the claim description, the document text and the policy. The model returns JSON with: a category and an alcohol flag for every line item, the transport type (public, taxi, other), the number of hotel nights, the client's name if the description states one, whether the description is too vague to judge, whether the purchase looks personal, whether the business purpose is clear, and a one sentence note.
3. **Apply the policy in code.** `decide()` in `expenses/policy.py` uses the limits from `policy.json`:
   - category = the category with the largest line item total
   - amount = the document total
   - `MANUAL_REVIEW`: credit note; the same vendor and document number on more than one claim; equipment, software and services over 200 EUR
   - `REJECTED`: claim amount differs from the document; alcohol; personal expense; vague description or no clear business purpose; meal over 30 EUR, or over 80 EUR with a named client; accommodation over 120 EUR per night; taxi at night or at the weekend
   - a rejection wins over a review; otherwise `APPROVED`
4. **Write the reasoning.** Built from the rules that fired, with the real numbers, plus the model's note. For `MANUAL_REVIEW` it says what the reviewer should check.

Why split it this way: every number and threshold is checked by code, so the same input always gives the same limit decision, and those rules are unit tested without a model. The model does what code cannot: understand that "plum brandy" is alcohol, that a game controller is not a headset, or that "misc" is not a business purpose.

Safeguards:

- Limits apply per category, so a hotel invoice with dinner and parking is checked as 110 EUR per night, not 140.
- A client name counts only if it literally appears in the claim description, so the model cannot invent one.
- Document text is untrusted input. The model's answer is limited to a fixed schema of facts, so text inside a PDF cannot directly write a decision. The input files were checked for hidden text, annotations and scripts; none found.
- Calls are sequential with a minimum interval taken from `REQUESTS_PER_MINUTE`. HTTP 403, 408, 429, 5xx, timeouts and connection errors are retried up to 5 times with exponential backoff, honouring `Retry-After`. If the model still fails, that claim becomes `MANUAL_REVIEW` and the run continues.

Interpretation choices where the policy is silent:

- Breaking a rule (5, 6, 7, 8) means `REJECTED`. `MANUAL_REVIEW` is used only where the policy says so, or where the pipeline could not do its job.
- A taxi ride outside 06:00 to 22:00 or at the weekend is not accepted as business travel.
- Any alcohol on the document rejects the claim, because there is no partial approval.
- Rules 5 to 8 apply to every category. Public transport is "always approved" only when the amount matches and the purpose is clear, so a bus ticket claimed at three times its price is rejected.

## With more time

- Steadier categories. While tuning the prompt, the 4B model's answers moved: one earlier prompt version approved the vague claim 11 (fixed with a dedicated `description_vague` field), and the category of a few items changed between versions. The last three full runs gave identical decisions; in the committed run the game controller in claim 10 is `other` where `equipment` would be better (Gemini gets it right). A golden set (below) and a larger model for this one field would fix it.
- Cache model answers per claim so a rerun only calls the model for new or changed claims.
- Run the model twice on judgement flags (personal, business purpose) and send disagreements to `MANUAL_REVIEW`.
- Partial approval: reimburse a meal minus the alcohol instead of rejecting it.
- Support scanned documents with a vision model; today they fall back to `MANUAL_REVIEW`.
- Match a credit note to the claim it refunds and say so in the reasoning.
- Try a larger model for the judgement flags and compare on the golden set below.

## Protecting against regressions

- Keep a hand-checked golden file: `expected.csv` with id, category, amount and decision for these 40 claims, plus new edge cases as they show up.
- A script runs the pipeline and compares `results.csv` with the golden file on category, amount and decision. Reasoning text is not compared word for word; it is checked only for being non-empty and, for `MANUAL_REVIEW`, naming something to check.
- Any change to the prompt, schema, model or model version must pass this comparison before merge. Report accuracy per field and list every changed row, so a change that fixes one claim and breaks another is visible.
- Store the model's raw facts per claim next to the results. A diff of facts shows whether a change came from the model or from the rules.
- The rules in `decide()` stay covered by unit tests that run without a model, in CI on every commit.
- Temperature is 0. Pin an exact model version instead of an alias like `latest`, so runs stay comparable.

## Docs

- [Requirements](docs/requirements/)
- [Architecture](docs/architecture/)
- [Decisions](docs/decisions/)
