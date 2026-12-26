import unittest
from collections import defaultdict
from datetime import datetime, timezone

import k1
from render import settled_history


class KalshiHistoryTest(unittest.TestCase):
    def test_daily_balances_match_net_trades(self):
        for key, account in k1.accounts(5000).items():
            if not account["through"]:
                continue
            for book in (account, account["single"]):
                daily = defaultdict(float)
                for t in book["trades"]:
                    day = datetime.fromtimestamp(t["entry_ts"], timezone.utc).date()
                    daily[day.isoformat()] += t["net"]
                points = settled_history(book["trades"], k1.START, account["through"],
                                         5000, book["balance"])
                balance = 5000
                for day, value in points[1:]:
                    balance += daily[day]
                    self.assertAlmostEqual(value, balance, places=5, msg=f"{key} {day}")

    def test_pilot_units_and_flat_days(self):
        ts = datetime(2026, 12, 25, tzinfo=timezone.utc).timestamp()
        rows = [dict(ts=ts+86400, unit=-.12, qty=2), dict(ts=ts, unit=.1, qty=5)]
        self.assertEqual(settled_history(rows, "2026-12-24", "2026-12-27", 5000, 5000.26),
                         [["Start", 5000], ["2026-12-24", 5000], ["2026-12-25", 5000.5],
                          ["2026-12-26", 5000.26], ["2026-12-27", 5000.26]])
        with self.assertRaises(ValueError):
            settled_history(rows, "2026-12-25", "2026-12-25", 5000, 5000.26)
        with self.assertRaises(ValueError):
            settled_history([], "2026-12-25", "2026-12-25", 5000, 5001)
