import unittest

import k1


class SizingTests(unittest.TestCase):
    def test_fee_inclusive_boundaries(self):
        self.assertEqual(k1.quantity(5000, .50, .02), 48)
        self.assertEqual(k1.quantity(5000, .48, .02), 50)
        self.assertEqual(k1.quantity(4999.99, .48, .02), 49)
        self.assertEqual(k1.quantity(5099.99, .10, .01), 50)
        self.assertEqual(k1.quantity(5100, .10, .01), 51)
        self.assertEqual(k1.quantity(7500, .10, .01), 75)
        self.assertEqual(k1.quantity(10000, .10, .01), 100)
        self.assertEqual(k1.quantity(20000, .10, .01), 100)
        self.assertEqual(k1.quantity(10000, .50, .02), 96)
        self.assertEqual(k1.quantity(100, .75, .02), 0)

    def test_compound_and_preserve_reference(self):
        trade = dict(price=.48, fee=.02, net=-.50, stress=-.51, delayed=None, win=0)
        days = [dict(day="2026-12-17", markets=2,
                     trades=[dict(trade, entry_ts=2), dict(trade, entry_ts=1)])]
        account = k1.summary(days, 5000)
        first, second = account["trades"]
        self.assertEqual(first["entry_ts"], 1)
        self.assertEqual(first["quantity"], 50)
        self.assertEqual(second["quantity"], 49)
        self.assertEqual(second["fee"], .98)
        self.assertEqual(second["stress"], -24.99)
        self.assertIsNone(second["delayed"])
        self.assertEqual(account["balance"], 4950.50)
        self.assertEqual(account["single"]["balance"], 4999)
        self.assertEqual(account["single"]["trades"][1]["fee"], .02)
        self.assertEqual(k1.summary(days, 5000), account)
