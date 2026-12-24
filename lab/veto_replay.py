"""Post-release diagnostic only. Daily Binance K1 has no live receipt timestamp."""
from datetime import datetime, timezone
import json
from pathlib import Path

import coinbase
import k1
from shadow import fetch

START = int(datetime(2026,12,24,17,tzinfo=timezone.utc).timestamp())
END = coinbase.END
OUTPUT = Path(__file__).with_suffix(".json")


def compare(now, data, trades, captures, read=fetch):
    if now < END+3600 or "records" not in data:
        raise ValueError("Pilot still sealed")
    by_slot = {}
    for row in data["records"]:
        t, rem = divmod(row["slot"],1000)
        if rem or t%900 or not START<=t<END or t in by_slot:
            raise ValueError("Unexpected pilot record")
        by_slot[t] = row
    if data["due"]!=(END-START)//900 or data["recorded"]!=len(by_slot):
        raise ValueError("Incomplete export")
    totals = dict(signals=0, paired=0, valid=0, vetoes=0, fills=0, retained_fills=0,
                  baseline=0, veto_rule=0)
    seen = set()
    for trade in trades:
        slot = trade["entry_ts"]-360
        if not START<=slot<END:
            continue
        if slot in seen or trade["side"] not in ("YES","NO"):
            raise ValueError("Unexpected Binance signal")
        seen.add(slot)
        totals["signals"] += 1
        row = by_slot.get(slot,{})
        if row.get("ticker")!=trade["ticker"]:
            continue
        votes = [row.get(k,{}) for k in ("coinbase","kraken")]
        if not all(v.get("side","missing") in ("YES","NO",None)
                   and 0<=v.get("ms",-1)<=3000 for v in votes):
            continue
        totals["paired"] += 1
        if captures.get(slot)!=trade["ticker"]:
            continue
        order = coinbase.replay(trade,read(str(slot)))
        if order is None:
            continue
        totals["valid"] += 1
        veto = any(v["side"] and v["side"]!=trade["side"] for v in votes)
        totals["vetoes"] += int(veto)
        if order["qty"]:
            totals["fills"] += 1
            totals["baseline"] += order["unit"]
            if not veto:
                totals["retained_fills"] += 1
                totals["veto_rule"] += order["unit"]
    return dict(totals,source="Delayed Binance archive, one contract. Excluded from live validation.")


def main():
    now = datetime.now(timezone.utc).timestamp()
    if now<END+3600 or OUTPUT.exists():
        return
    trades, captures = [], {}
    for ts in range(START-START%86400,END,86400):
        day = str(datetime.fromtimestamp(ts,timezone.utc).date())
        ledger = json.loads((k1.LEDGER/f"{day}.json").read_text())
        if ledger["day"]!=day:
            raise ValueError("Unexpected day")
        trades.extend(ledger["trades"])
        for w in json.loads(fetch(day)):
            if w.get("done"):
                captures[w["slot"]] = w["ticker"]
    response = k1.http.get("https://glassbox-latency.paulfrydryk.workers.dev/pilot",timeout=30)
    response.raise_for_status()
    result = compare(now,response.json(),trades,captures)
    OUTPUT.write_text(json.dumps(result,indent=2,allow_nan=False)+"\n")


if __name__=="__main__":
    main()
