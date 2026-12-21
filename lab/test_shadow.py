import gzip
import json
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
import shadow


class ShadowTest(unittest.TestCase):
    def setUp(self):
        self.slot = int(datetime.combine(shadow.START,datetime.min.time(),timezone.utc).timestamp())
        self.trade = dict(ticker="sample",entry_ts=self.slot+360,side="YES",win=1)
        self.books = [dict(kind="book",sent=self.slot+s, received=self.slot+s+.2,
                           data=dict(orderbook_fp=dict(yes_dollars=[["0.40","10"]],
                                                       no_dollars=[["0.58","5"]]))) for s in [359,361]]

    def raw(self, price=".40", size="23.5", side="no", second=362):
        trade = dict(ticker="sample",trade_id="1",yes_price_dollars=price,count_fp=size,
                     taker_side=side,created_time=datetime.fromtimestamp(self.slot+second,timezone.utc).isoformat())
        rows = [dict(kind="market",data=dict(markets=[dict(ticker="sample")])),*self.books,
                dict(kind="tape",data=dict(trades=[trade,trade],cursor="")),
                dict(kind="end",done=True,slot=self.slot,pages=1,trades=2)]
        return gzip.compress(b"\n".join(json.dumps(r).encode() for r in rows))

    def test_partial_and_expiry(self):
        row = shadow.replay(self.trade,self.raw())
        self.assertEqual((row["qty"],row["net"]),(13,7.8))
        self.assertEqual(shadow.replay(self.trade,self.raw(second=422))["qty"],0)
        self.assertEqual(shadow.replay(self.trade,self.raw(".39","80"))["qty"],50)

    def test_no_and_gap(self):
        t = dict(self.trade,side="NO",win=0)
        self.assertEqual(shadow.replay(t,self.raw(".42","15","yes"))["net"],-5.8)
        self.books.pop()
        self.assertIsNone(shadow.replay(t,self.raw()))

    def test_release(self):
        def metadata(day):
            self.assertIn(day,[str(d) for d in shadow.DAYS])
            return json.dumps([dict(slot=self.slot,ticker="sample",done=True)])
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root/"k1").mkdir()
            for d in shadow.DAYS:
                (root/"k1"/f"{d}.json").write_text(json.dumps(dict(markets=96,trades=[self.trade] if d==shadow.START else [])))
            hidden = shadow.build(shadow.RELEASE-timedelta(days=1),metadata,root)
            self.assertEqual(set(hidden),{"expected","captured","through","released"})
            self.assertFalse(hidden["released"])
            result = shadow.build(shadow.RELEASE,lambda k:self.raw() if k==str(self.slot) else metadata(k),root)
            self.assertEqual((result["expected"],result["balance"],result["partial"]),(2400,5007.8,1))
