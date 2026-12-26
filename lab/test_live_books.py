import json
import unittest

from render import active_book, annotate_targets, current_books


class LiveBookTest(unittest.TestCase):
    def test_december_inactive_targets_remain_in_public_record(self):
        books, volumes = current_books("2026-12-25")
        weights = books["momentum"]
        targets = [{"coin": coin} for coin in ("PNUT", "PIPPIN", "PUMP")]
        annotate_targets(targets, weights, volumes, "2026-12-21", "2026-12-25")
        self.assertEqual([p["inactive"] for p in targets], [True, True, False])
        self.assertEqual([p["zeroVolume"] for p in targets], [True, False, False])
        json.dumps(targets)
        self.assertEqual(len(active_book(weights, "2026-12-21")), 13)
        self.assertEqual(len(active_book(weights, "2026-12-25")), 11)
        for book in books.values():
            self.assertNotIn("PNUTUSDT", [p["symbol"] for p in active_book(book, "2026-12-25")])
