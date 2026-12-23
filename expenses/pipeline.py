import csv
import json
import subprocess
from collections import defaultdict
from pathlib import Path

from .documents import duplicate_key, is_readable, parse_document, read_pdf
from .facts import extract_facts
from .policy import decide
from .providers import load_env, log, settings


def run(claims_path, documents_dir, policy_path, out_path):
    load_env()
    settings()
    policy = json.loads(Path(policy_path).read_text(encoding="utf-8"))
    with open(claims_path, newline="", encoding="utf-8") as file:
        claims = list(csv.DictReader(file))

    docs, seen = {}, defaultdict(list)
    for claim in claims:
        try:
            docs[claim["id"]] = parse_document(read_pdf(Path(documents_dir) / claim["document"]))
            seen[duplicate_key(docs[claim["id"]])].append(claim["id"])
        except (OSError, ValueError, subprocess.SubprocessError) as error:
            log(f"claim {claim['id']}: cannot read {claim['document']}: {error}")
            docs[claim["id"]] = None

    with open(out_path, "w", newline="", encoding="utf-8") as file:
        writer = csv.writer(file)
        writer.writerow(["id", "category", "amount_eur", "decision", "reasoning"])
        for claim in claims:
            doc, facts = docs[claim["id"]], None
            if is_readable(doc):
                try:
                    facts = extract_facts(claim, doc, policy)
                except Exception as error:
                    log(f"claim {claim['id']}: {error}")
            duplicates = [other for other in seen[duplicate_key(doc)] if other != claim["id"]] if doc else []
            try:
                category, amount, decision, reasoning = decide(claim, doc, facts, duplicates, policy)
            except (KeyError, TypeError, AttributeError) as error:
                log(f"claim {claim['id']}: unusable model answer: {error!r}")
                category, amount, decision, reasoning = decide(claim, doc, None, duplicates, policy)
            writer.writerow([claim["id"], category, f"{amount:.2f}", decision, reasoning])
            file.flush()
            log(f"claim {claim['id']}: {category} {amount:.2f} {decision} | {json.dumps(facts, ensure_ascii=False)}")
