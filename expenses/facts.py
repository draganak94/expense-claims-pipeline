from .policy import CATEGORIES
from .providers import ask_model, log

TRANSPORT_TYPES = ["public", "taxi", "other", "none"]

SYSTEM = """You check employee expense claims for Example Ltd. You get the claim description written by the employee and the text of the attached document with its numbered line items. Report facts as JSON. Do not approve or reject: a later step applies the amount limits.

Company policy:
{rules}

Fields:
- note: one short sentence of at most 20 words saying what the document shows and whether it fits the claim description.
- item_N.category: meal = food and any drinks, including alcoholic ones. transport = bus, train, taxi, flight, parking, fuel. accommodation = hotel nights only; a room rented for a meeting or workshop is services. software = anything sold as a license, plan or subscription, and digital goods such as apps, icon packs, games. services = work done for us by another company: printing (business cards, flyers), translation, courses and training (also online), installation, and rental of a meeting room, venue or workspace. equipment = physical goods you take away such as hardware, devices, books, office supplies. other = items that cannot be identified, like "Item 1", or that fit none of the above. A refund gets the category of the refunded item.
- item_N.alcohol: true only for alcoholic drinks (beer, wine, brandy, spirits, cocktails).
- transport_type: public = bus, train, tram, metro, passes. taxi. other. none = no transport on the document.
- nights: total hotel nights billed, 0 if there is no overnight stay.
- client_name: the client company or person named in the claim description, else an empty string.
- description_vague: true if the claim description names neither what was bought nor why, like "misc", "expenses", "various" or "other". False for any description that names a thing or a reason, even with typos.
- personal: true if the items are for private use or leisure (games, gifts, entertainment), or the document shows something different from what the description claims.
- business_purpose_clear: false if the description is vague (like "misc" or "expenses"), the items cannot be identified, or the circumstances point to private use (like a taxi ride in the middle of the night or at the weekend). Typos do not make a description unclear."""


def facts_schema(item_count):
    item = {
        "type": "object",
        "properties": {"category": {"type": "string", "enum": CATEGORIES}, "alcohol": {"type": "boolean"}},
        "required": ["category", "alcohol"],
        "additionalProperties": False,
    }
    properties = {"note": {"type": "string"}}
    properties |= {f"item_{n}": item for n in range(1, item_count + 1)}
    properties |= {
        "transport_type": {"type": "string", "enum": TRANSPORT_TYPES},
        "nights": {"type": "integer"},
        "client_name": {"type": "string"},
        "description_vague": {"type": "boolean"},
        "personal": {"type": "boolean"},
        "business_purpose_clear": {"type": "boolean"},
    }
    return {"type": "object", "properties": properties, "required": list(properties), "additionalProperties": False}


def validate_facts(facts, item_count):
    if not isinstance(facts, dict):
        raise ValueError("answer is not an object")
    checks = {
        "note": lambda value: isinstance(value, str),
        "transport_type": lambda value: value in TRANSPORT_TYPES,
        "nights": lambda value: type(value) is int,
        "client_name": lambda value: isinstance(value, str),
        "description_vague": lambda value: isinstance(value, bool),
        "personal": lambda value: isinstance(value, bool),
        "business_purpose_clear": lambda value: isinstance(value, bool),
    }
    checks |= {
        f"item_{n}": lambda value: isinstance(value, dict) and value.get("category") in CATEGORIES and isinstance(value.get("alcohol"), bool)
        for n in range(1, item_count + 1)
    }
    for key, valid in checks.items():
        if key not in facts or not valid(facts[key]):
            raise ValueError(f"missing or invalid {key}")
    return facts


def extract_facts(claim, doc, policy):
    items = "\n".join(f"item_{n}: {name} = {amount} EUR" for n, (name, amount) in enumerate(doc["items"], 1))
    user = f"Claim description: {claim['description']}\n\nDocument:\n{doc['text']}\n\nLine items:\n{items}"
    system = SYSTEM.format(rules="\n".join(f"{n}. {rule}" for n, rule in enumerate(policy["rules"], 1)))
    count = len(doc["items"])
    schema = facts_schema(count)
    try:
        return validate_facts(ask_model(system, user, schema), count)
    except ValueError as error:
        log(f"  invalid model answer ({error}), asking once more")
    return validate_facts(ask_model(system, user, schema), count)
