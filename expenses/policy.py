from collections import defaultdict
from decimal import Decimal, InvalidOperation

from .documents import is_readable

CATEGORIES = ["meal", "transport", "accommodation", "equipment", "software", "services", "other"]
CAPPED = ("equipment", "software", "services")
APPROVED, REJECTED, REVIEW = "APPROVED", "REJECTED", "MANUAL_REVIEW"


def to_decimal(value):
    try:
        return Decimal(str(value).strip())
    except InvalidOperation:
        return None


def decide(claim, doc, facts, duplicate_ids, policy):
    limits = {name: Decimal(value) for name, value in policy["limits"].items()}
    claimed = to_decimal(claim["amount_eur"])
    if not is_readable(doc):
        amount = (doc and doc["total"]) or claimed or Decimal(0)
        return "other", amount, REVIEW, "The document could not be read reliably. Check the total, currency and line items against the claim by hand."
    total = doc["total"]
    if facts is None:
        return "other", total, REVIEW, "The AI assessment failed after several retries. Review the whole claim by hand."

    sums = defaultdict(Decimal)
    for n, (_, amount) in enumerate(doc["items"], 1):
        sums[facts[f"item_{n}"]["category"]] += abs(amount)
    category = max(sums, key=sums.get)
    note = facts["note"].strip().rstrip(".")
    where = f"{doc['kind'].lower() or 'document'} {doc['number']} from {doc['vendor']}"

    if total < 0:
        return category, total, REVIEW, f"Credit note (negative amount): {where}. Check which earlier claim it refunds and offset it there."

    rejects, reviews, details = [], [], []
    if total != claimed:
        rejects.append(f"the claim says {claim['amount_eur']} EUR but the document total is {total} EUR")
    alcohol = [name for n, (name, _) in enumerate(doc["items"], 1) if facts[f"item_{n}"]["alcohol"]]
    if alcohol:
        rejects.append(f"alcohol is not reimbursed ({', '.join(alcohol)})")
    if facts["personal"] or facts["description_vague"] or not facts["business_purpose_clear"]:
        label = "looks like a personal expense" if facts["personal"] else "no clear business purpose"
        rejects.append(f"{label} ({note})")
    if sums["meal"]:
        client = facts["client_name"].strip()
        with_client = bool(client) and client.lower() in claim["description"].lower()
        limit = limits["client_meal_max"] if with_client else limits["meal_max"]
        kind = f"meal with client {client}" if with_client else "meal without a named client"
        if sums["meal"] > limit:
            rejects.append(f"{kind} costs {sums['meal']} EUR, over the {limit} EUR limit")
        details.append(f"{kind} is within the {limit} EUR limit")
    if sums["accommodation"]:
        nights = max(1, facts["nights"])
        rate = (sums["accommodation"] / nights).quantize(Decimal("0.01"))
        if rate > limits["night_max"]:
            rejects.append(f"accommodation costs {rate} EUR per night, over the {limits['night_max']} EUR limit")
        details.append(f"accommodation at {rate} EUR per night is within the {limits['night_max']} EUR limit")
    when = doc["when"]
    if facts["transport_type"] == "taxi" and when and (when.weekday() >= 5 or not limits["workday_from"] <= when.hour < limits["workday_until"]):
        rejects.append(f"the taxi ride on {when:%A at %H:%M} is outside working hours, so it does not count as business travel")
    if category == "transport":
        details.append({"public": "public transport is always approved", "taxi": "the taxi ride is for business"}.get(facts["transport_type"], "transport for business"))
    capped = sum(sums[name] for name in CAPPED)
    if capped > limits["review_over"]:
        reviews.append(f"{' and '.join(name for name in CAPPED if sums[name])} worth {capped} EUR is over the {limits['review_over']} EUR approval limit; check that the purchase is needed and was agreed in advance")
    elif capped:
        details.append(f"{' and '.join(name for name in CAPPED if sums[name])} is within the {limits['review_over']} EUR limit")
    if duplicate_ids:
        reviews.append(f"the same {where} is also attached to claim {', '.join(duplicate_ids)}; check which claim is valid and that it is paid only once")

    if rejects:
        return category, total, REJECTED, f"Rejected: {'; '.join(rejects)}."
    if reviews:
        return category, total, REVIEW, f"Needs review: {'; '.join(reviews)}."
    return category, total, APPROVED, f"{note}. The amount matches the claim and {'; '.join(details) or 'no policy rule is broken'}."
