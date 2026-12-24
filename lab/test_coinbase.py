import unittest
from datetime import datetime, timezone
import coinbase as cb
import test_shadow


class Pilot(unittest.TestCase):
    def test_sealed(self):
        self.assertIsNone(cb.build(cb.END+3599,dict(released=True)))
        self.assertIsNone(cb.build(cb.END+3600,dict(released=False)))

    def test_replay(self):
        f = test_shadow.ShadowTest()
        f.setUp()
        self.assertIsNone(cb.replay(f.trade,f.raw()))
        f.books.append(dict(f.books[-1],sent=f.slot+363,received=f.slot+363.2))
        def qty(**kw):
            return cb.replay(f.trade,f.raw(**kw))["qty"]
        self.assertEqual(qty(second=363),0)
        self.assertEqual(qty(second=364),3)
        self.assertEqual(qty(second=421,price=".39",size="100"),50)
        self.assertEqual(qty(second=422),0)
        self.assertEqual(cb.replay(f.trade,f.raw(second=364))["unit"],.59)

    def test_release(self):
        slot = cb.START
        d = dict(slot=slot*1000,ticker="sample",side=None)
        def read(key):
            self.assertIn("-",key)
            return '[{"slot":%d,"ticker":"sample","done":true}]'%slot
        def settle(*args,**kwargs):
            return [dict(open_time=datetime.fromtimestamp(slot,timezone.utc).isoformat(),
                         ticker="sample",result="yes")]
        result = cb.build(cb.END+3600,dict(released=True,onTime=1,decisions=[d]),read,settle)
        self.assertEqual((result["complete"],result["verdict"]),(1,"Inconclusive"))
        rows = [dict(ts=slot+i*900,qty=3,unit=.59) for i in range(100)]
        x = cb.summarize(rows,2112,100)
        self.assertEqual((x["net"],x["stress"],x["balance"]),(59,58,5177))
