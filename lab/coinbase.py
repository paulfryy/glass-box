"""Sealed Coinbase pilot. Replay forked from shadow to leave the original study frozen."""
import gzip
import json
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path

import numpy as np
import k1
from shadow import fetch, scaled

START = int(datetime(2026,12,25,tzinfo=timezone.utc).timestamp())
DAYS = 22
END = START + DAYS*86400
FILE = Path(__file__).with_suffix(".json")
URL = "https://glassbox-latency.paulfrydryk.workers.dev/forward"


def replay(trade, raw):
    slot = trade["entry_ts"] - 360
    side = trade["side"].lower()
    opp = "no" if side == "yes" else "yes"
    books, prints = {}, {}
    pages = count = 0
    cursor = end = ticker = None
    for line in gzip.decompress(raw).splitlines():
        r = json.loads(line)
        if r["kind"] == "market":
            ticker = r["data"]["markets"][0]["ticker"]
        elif r["kind"] == "book":
            s = int(r["received"] - slot)
            if s in (359,361,363) and 0 <= r["received"]-r["sent"] < 1:
                books[s] = r["data"]["orderbook_fp"]
        elif r["kind"] == "tape":
            pages += 1
            cursor = r["data"].get("cursor")
            for t in r["data"]["trades"]:
                count += 1
                if t["ticker"] != trade["ticker"] or prints.setdefault(t["trade_id"], t) != t:
                    raise ValueError("Trade identity conflict")
        elif r["kind"] == "end":
            end = r
    if (ticker != trade["ticker"] or not end or end["slot"] != slot or not end["done"]
            or not pages or cursor or pages != end["pages"] or count != end["trades"]):
        raise ValueError("Incomplete capture")
    quotes = {}
    for s in (359,361,363):
        def best(key):
            return max(((scaled(p,10000),scaled(q,100)) for p,q in
                        books.get(s,{}).get(key+"_dollars") or [] if Decimal(str(q))>0), default=(0,0))
        bid, depth = best(side)
        ask = 10000-best(opp)[0]
        if not 0 < bid < ask < 10000 or ask-bid > 500:
            return None
        quotes[s] = bid, ask, depth
    price = quotes[359][0]
    bid, ask, depth = quotes[363]
    posted = bid <= price < ask
    at = through = 0
    if posted:
        for t in prints.values():
            if t.get("is_block_trade") or t["taker_side"] != opp:
                continue
            elapsed = datetime.fromisoformat(t["created_time"]).timestamp()-slot
            if not 364 <= elapsed < 422:
                continue
            p = scaled(t["yes_price_dollars"],10000)
            if side == "no":
                p = 10000-p
            if p == price:
                at += scaled(t["count_fp"],100)
            elif p < price:
                through += scaled(t["count_fp"],100)
    qty = min(50, max(at-(2*depth if bid==price else 0),through)//100)
    return dict(ts=slot+360, side=trade["side"], posted=posted, price=price/10000,
                qty=qty, unit=(10000*trade["win"]-price-100)/10000)


def summarize(rows, complete, signals):
    daily = np.zeros(DAYS)
    filled = [r for r in rows if r["qty"]]
    for r in filled:
        daily[(r["ts"]-START)//86400] += r["unit"]
    starts = np.random.default_rng(42).integers(DAYS, size=(20000,4,1))
    idx = ((starts+np.arange(7))%DAYS).reshape(20000,28)[:,:DAYS]
    lo, hi = np.percentile(daily[idx].mean(axis=1)*100/96,[2.5,97.5])
    net = round(float(daily.sum()),4)
    stress = round(net-.01*len(filled),4)
    sufficient = complete >= .95*96*DAYS and len(rows) >= .95*signals and len(filled)>=100
    verdict = ("Inconclusive" if not sufficient else
               "Further testing warranted" if lo>0 and stress>0 else "Did not pass")
    equity = 5000+np.cumsum([0]+[r["qty"]*r["unit"] for r in filled])
    return dict(complete=complete,signals=signals,replayed=len(rows),fills=len(filled),
                wins=sum(r["unit"]>0 for r in filled),net=net,stress=stress,
                cents=round(net*100/(96*DAYS),5),interval=[round(float(x),5) for x in (lo,hi)],
                balance=round(float(equity[-1]),4),contracts=sum(r["qty"] for r in filled),
                drawdown=round(float(max(np.maximum.accumulate(equity)-equity)),4),
                verdict=verdict,rows=rows)


def build(now, data, read=fetch, markets=k1.get):
    if now < END+3600 or not data["released"]:
        return None
    decisions = {}
    for d in data["decisions"]:
        slot, remainder = divmod(d["slot"],1000)
        if (remainder or slot%900 or not START<=slot<END or slot in decisions
                or d["side"] not in ("YES","NO",None)):
            raise ValueError("Invalid decision record")
        decisions[slot] = d
    if len(decisions)!=data["onTime"]:
        raise ValueError("Incomplete decision export")
    signals = sum(d["side"] is not None for d in decisions.values())
    complete = 0
    rows = []
    for start in range(START,END,86400):
        day = datetime.fromtimestamp(start,timezone.utc).date()
        captures = {w["slot"]:w["ticker"] for w in json.loads(read(str(day))) if w.get("done")}
        outcomes = {}
        for m in markets("markets",series_ticker="KXBTC15M",limit=1000,
                         min_close_ts=start+899,max_close_ts=start+86401):
            slot = int(datetime.fromisoformat(m["open_time"]).timestamp())
            if slot in outcomes:
                raise ValueError("Duplicate settlement")
            outcomes[slot] = (m["ticker"],m["result"])
        for slot in range(start,start+86400,900):
            d = decisions.get(slot)
            if not d or captures.get(slot)!=d["ticker"]:
                continue
            ticker, result = outcomes.get(slot,(None,None))
            if ticker!=d["ticker"] or result not in ("yes","no"):
                raise ValueError("Missing or pending settlement")
            complete += 1
            if d["side"]:
                trade = dict(entry_ts=slot+360,ticker=ticker,side=d["side"],
                             win=int(result.upper()==d["side"]))
                r = replay(trade,read(str(slot)))
                if r is not None:
                    rows.append(r)
    return summarize(rows,complete,signals)


if __name__ == "__main__":
    now = datetime.now(timezone.utc).timestamp()
    if now>=END+3600 and not FILE.exists():
        response = k1.http.get(URL,timeout=30)
        response.raise_for_status()
        result = build(now,response.json())
        if result is None:
            raise RuntimeError("Waiting for Coinbase release")
        FILE.write_text(json.dumps(result,indent=2,allow_nan=False)+"\n")


