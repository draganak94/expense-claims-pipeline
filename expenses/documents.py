import re
import subprocess
from datetime import datetime
from decimal import Decimal

HEADER = re.compile(r"^(.*?)\s{2,}No\.\s*(\S+)$")
ITEM = re.compile(r"^(.*?)\s+(\d+)\s+(-?\d+\.\d{2})\s+(-?\d+\.\d{2})$")
WHEN = re.compile(r"^Date:\s*(\d{2} \w{3} \d{4})\s+Time:\s*(\d{2}:\d{2})$")
TOTAL = re.compile(r"^TOTAL\s+(-?\d+\.\d{2})\s+([A-Z]{3})$")


def read_pdf(path):
    return subprocess.run(
        ["pdftotext", "-layout", str(path), "-"], capture_output=True, text=True, check=True, timeout=60
    ).stdout


def parse_document(text):
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    doc = {"vendor": lines[0] if lines else "", "kind": "", "number": "", "items": [], "total": None, "currency": "", "when": None, "text": "\n".join(lines)}
    in_items = False
    for line in lines:
        if match := TOTAL.match(line):
            doc["total"], doc["currency"] = Decimal(match[1]), match[2]
            in_items = False
        elif re.match(r"^Item\s+Qty", line):
            in_items = True
        elif in_items:
            if match := ITEM.match(line):
                doc["items"].append([match[1], Decimal(match[4])])
            elif doc["items"]:
                doc["items"][-1][0] += " " + line
        elif match := HEADER.match(line):
            doc["kind"], doc["number"] = match[1], match[2]
        elif match := WHEN.match(line):
            doc["when"] = datetime.strptime(f"{match[1]} {match[2]}", "%d %b %Y %H:%M")
    return doc


def is_readable(doc):
    return bool(doc and doc["items"] and doc["currency"] == "EUR" and sum(amount for _, amount in doc["items"]) == doc["total"])


def duplicate_key(doc):
    return (doc["vendor"], doc["number"]) if doc["number"] else doc["text"]
