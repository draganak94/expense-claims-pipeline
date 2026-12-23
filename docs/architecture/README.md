# Architecture

Diagram: [`diagram.md`](diagram.md).

## Components

| Component | Where | Notes |
|-----------|-------|-------|
| Command line | `expenses/__main__.py`, `expenses/pipeline.py`: `run` | Reads the claims, runs each one, writes the results |
| Parser | `expenses/documents.py`: `read_pdf`, `parse_document` | `pdftotext` (poppler-utils) and regex: vendor, number, date and time, line items, total. No model |
| Fact extraction | `expenses/facts.py`: `extract_facts`, `validate_facts` | One model call per readable claim. The answer is checked and asked for once more if invalid |
| Model providers | `expenses/providers.py`: `ask_model` | One OpenAI-compatible call for local and cloud models (Ollama, Gemini and others), set in `.env`. Temperature 0, JSON schema output, shared rate limit and retries |
| Decision | `expenses/policy.py`: `decide` | Applies the policy in code |
| Policy | `policy.json` | Limits used by the code, rule texts sent to the model |
| Input | `data/` | `claims.csv` and `documents/*.pdf` |
| Output | `results.csv` | One row per claim |
| Ollama (default provider) | `vivobook:11434`, Docker, `deploy/docker-compose.yml` | One model loaded, one request at a time, 8192 context |

The model reports facts only: category and alcohol flag per line item, transport type, hotel nights, client name, vague-description flag, personal-use flag, business-purpose flag and a one-sentence note. The claim category is the one with the largest line-item total.

Guards:

- A client name counts only if it appears in the claim description.
- A document must be in EUR and its line items must sum to the total.
- An unreadable document or a failed model call gives `MANUAL_REVIEW`.

## Host

AMD Ryzen 5 5600H (6 cores, 12 threads), 16 GB RAM. The Vega iGPU is not used, so inference runs on CPU.

## Models

| Model | Role | Speed on host |
|-------|------|---------------|
| `qwen3:4b` | Default. Text and tool calls | 14 tok/s, 4 s load |
| `nemotron-3.5-bolt:e4b` | Images and audio only | 6 to 9 tok/s, 10 s load |

Switching models reloads them, so a workflow should stay on one model where it can. `qwen3:4b` thinks by default; the pipeline sends `reasoning_effort: none` to switch that off.
