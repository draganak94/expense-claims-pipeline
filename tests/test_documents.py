import unittest
from decimal import Decimal

from expenses.documents import parse_document

TEXT = """Taxi Brzi d.o.o.
TAXI RECEIPT                                          No. 62586/2026
Item                              Qty         Price         Amount
Ride: Futoski put 87 -              1         14.00            14.00
Narodnog fronta 12 (Tuesday
TOTAL                                                  14.00 EUR
"""


class DocumentsTest(unittest.TestCase):
    def test_parse_wrapped_item(self):
        parsed = parse_document(TEXT)
        self.assertEqual(parsed["items"], [["Ride: Futoski put 87 - Narodnog fronta 12 (Tuesday", Decimal("14.00")]])
        self.assertEqual((parsed["total"], parsed["number"], parsed["kind"]), (Decimal("14.00"), "62586/2026", "TAXI RECEIPT"))
