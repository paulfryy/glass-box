import unittest
from unittest.mock import patch
import veto_replay as v


class Veto(unittest.TestCase):
    def test_delay(self):
        with self.assertRaises(ValueError):
            v.compare(v.END,{},[],{})
        t = v.START
        def replay(side,ms):
            r = dict(slot=t*1000,ticker="T",coinbase=dict(side=side,ms=ms),
                     kraken=dict(side=None,ms=200))
            d = dict(records=[r],due=(v.END-t)//900,recorded=1)
            trade = dict(entry_ts=t+360,side="YES",ticker="T")
            with patch.object(v.coinbase,"replay",return_value=dict(qty=50,unit=-.5)):
                return v.compare(v.END+3600,d,[trade],{t:"T"},lambda _:b"")
        self.assertEqual(replay(None,3000)["veto_rule"],-.5)
        self.assertEqual(replay("NO",3000)["veto_rule"],0)
        self.assertEqual(replay("NO",3000)["baseline"],-.5)
        self.assertEqual(replay("NO",3001)["valid"],0)
