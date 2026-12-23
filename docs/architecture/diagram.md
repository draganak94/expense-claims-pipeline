# Diagram

```mermaid
flowchart LR
    claims[data/claims.csv] --> decide
    pdfs[data/documents/*.pdf] --> text[pdftotext] --> parser[parser]
    parser --> check{readable?}
    check -- yes --> model[model facts<br>default: Ollama qwen3:4b]
    model --> decide[policy rules in code]
    policy[policy.json] --> model
    policy --> decide
    decide --> results[results.csv]
    check -- no --> review[MANUAL_REVIEW]
    model -- failed after retries --> review
    review --> results
```
