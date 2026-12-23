import json
import unittest
from datetime import datetime
from decimal import Decimal
from pathlib import Path

from expenses.policy import APPROVED, REJECTED, REVIEW, decide

POLICY = json.loads((Path(__file__).parents[1] / "policy.json").read_text())


def doc(*items):
    total = sum(Decimal(amount) for _, amount in items)
    return {"vendor": "V", "kind": "RECEIPT", "number": "1", "items": [[name, Decimal(amount)] for name, amount in items], "total": total, "currency": "EUR", "when": None, "text": ""}


def facts(*categories, **overrides):
    base = {"note": "ok", "transport_type": "none", "nights": 0, "client_name": "", "description_vague": False, "personal": False, "business_purpose_clear": True}
    base |= {f"item_{n}": {"category": category, "alcohol": False} for n, category in enumerate(categories, 1)}
    return base | overrides


def claim(amount, description="Lunch"):
    return {"id": "1", "amount_eur": amount, "description": description}


class PolicyTest(unittest.TestCase):
    def decision(self, claim_row, document, model_facts, duplicates=()):
        return decide(claim_row, document, model_facts, list(duplicates), POLICY)[2]

    def test_meal_limits(self):
        self.assertEqual(self.decision(claim("30.00"), doc(("Pasta", "30.00")), facts("meal")), APPROVED)
        self.assertEqual(self.decision(claim("40.00"), doc(("Steak", "40.00")), facts("meal")), REJECTED)
        with_client = facts("meal", client_name="Omega Ltd")
        self.assertEqual(self.decision(claim("60.00", "Lunch with client, Omega Ltd"), doc(("Fish", "60.00")), with_client), APPROVED)
        self.assertEqual(self.decision(claim("60.00", "Lunch"), doc(("Fish", "60.00")), with_client), REJECTED)

    def test_capped_categories(self):
        self.assertEqual(self.decision(claim("200.00"), doc(("Keyboard", "200.00")), facts("equipment")), APPROVED)
        self.assertEqual(self.decision(claim("200.01"), doc(("Keyboard", "200.01")), facts("equipment")), REVIEW)

    def test_category_is_largest_total(self):
        result = decide(claim("140.00"), doc(("Room", "110.00"), ("Dinner", "20.00"), ("Parking", "10.00")), facts("accommodation", "meal", "transport", nights=1), [], POLICY)
        self.assertEqual(result[:3], ("accommodation", Decimal("140.00"), APPROVED))

    def test_taxi_outside_working_hours(self):
        taxi = facts("transport", transport_type="taxi")
        ride = doc(("Ride", "12.00"))
        self.assertEqual(self.decision(claim("12.00"), ride | {"when": datetime(2026, 12, 15, 14, 20)}, taxi), APPROVED)
        self.assertEqual(self.decision(claim("12.00"), ride | {"when": datetime(2026, 12, 12, 3, 10)}, taxi), REJECTED)

    def test_rejections_and_reviews(self):
        self.assertEqual(self.decision(claim("30.00"), doc(("Bus", "10.00")), facts("transport")), REJECTED)
        self.assertEqual(self.decision(claim("300.00"), doc(("Room", "300.00")), facts("accommodation", nights=2)), REJECTED)
        self.assertEqual(self.decision(claim("-20.00"), doc(("Refund", "-20.00")), facts("equipment")), REVIEW)
        self.assertEqual(self.decision(claim("18.00"), doc(("Soup", "18.00")), facts("meal"), ["23"]), REVIEW)
        self.assertEqual(self.decision(claim("18.00"), doc(("Soup", "18.00")), None), REVIEW)
        self.assertEqual(self.decision(claim("18.00"), None, None), REVIEW)
