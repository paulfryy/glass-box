"""Fixed 50-contract paper replay. Only publish capture totals before release."""
import gzip
import json
import os
import re
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from pathlib import Path
import requests

START = date(2026, 12, 22)
RELEASE = date(2027, 1, 16)
DAYS = [START + timedelta(days=i) for i in range((RELEASE-START).days)]
ROOT = Path(__file__).resolve().parent
FILE = ROOT / "shadow.json"
SIZE = 50
INITIAL = 5000


def read():
    if FILE.exists():
        return json.loads(FILE.read_text())
    return dict(released=False, through=None, captured=0, expected=0)


def fetch(path):
    host = os.environ["MKR_HOST"]
    if not re.fullmatch(r"https://glassbox-mkr1\.[a-z0-9-]+\.workers\.dev", host):
        raise ValueError("Invalid collector host")
    response = requests.get(f"{host}/{path}", timeout=45, allow_redirects=False,
                            headers={"Authorization": "Bearer " + os.environ["MKR_KEY"]})
    if response.status_code != 200:
        raise RuntimeError(f"Collector returned {response.status_code}")
    return response.content


def scaled(value, factor):
    return int(round(Decimal(str(value))*factor))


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
            if s in (359,361) and 0 <= r["received"]-r["sent"] < 1:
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
    for s in (359,361):
        def best(key):
            return max(((scaled(p,10000),scaled(q,100)) for p,q in
                        books.get(s,{}).get(key+"_dollars") or [] if Decimal(str(q))>0), default=(0,0))
        bid, depth = best(side)
        ask = 10000-best(opp)[0]
        if not 0 < bid < ask < 10000 or ask-bid > 500:
            return None
        quotes[s] = bid, ask, depth
    price = quotes[359][0]
    bid, ask, depth = quotes[361]
    posted = bid <= price < ask
    at = through = 0
    if posted:
        for t in prints.values():
            if t.get("is_block_trade") or t["taker_side"] != opp:
                continue
            elapsed = datetime.fromisoformat(t["created_time"]).timestamp()-slot
            if not 362 <= elapsed < 422:
                continue
            p = scaled(t["yes_price_dollars"],10000)
            if side == "no":
                p = 10000-p
            if p == price:
                at += scaled(t["count_fp"],100)
            elif p < price:
                through += scaled(t["count_fp"],100)
    qty = min(SIZE, max(at-(depth if bid==price else 0),through)//100)
    return dict(ts=slot+360, side=trade["side"], posted=posted, price=price/10000,
                qty=qty, net=qty*(10000*trade["win"]-price)/10000)


def build(today, get=fetch, root=ROOT):
    days = [d for d in DAYS if d < today]
    complete = {}
    for day in days:
        for w in json.loads(get(str(day))):
            slot = int(w["slot"])
            if w.get("done") and not slot%900 and datetime.fromtimestamp(slot,timezone.utc).date()==day:
                complete[slot] = w["ticker"]
    state = dict(released=False, through=str(days[-1]) if days else None,
                 captured=len(complete), expected=96*len(days))
    if today < RELEASE:
        return state
    paths = [root/"k1"/f"{day}.json" for day in days]
    if not all(p.exists() for p in paths):
        return state
    days_data = [json.loads(p.read_text()) for p in paths]
    trades = sorted((t for day in days_data for t in day["trades"]),key=lambda t:t["entry_ts"])
    rows = []
    balance = peak = INITIAL
    dd = 0
    for trade in trades:
        slot = trade["entry_ts"]-360
        if complete.get(slot) != trade["ticker"]:
            continue
        row = replay(trade,get(str(slot)))
        if row is None:
            continue
        balance = round(balance+row["net"],4)
        peak = max(peak,balance)
        dd = max(dd,peak-balance)
        rows.append(dict(**row,balance=balance))
    return dict(state,released=True,rows=rows,signals=len(trades),markets=sum(d["markets"] for d in days_data),
                balance=balance,drawdown=round(dd,4),contracts=sum(r["qty"] for r in rows),
                partial=sum(0<r["qty"]<SIZE for r in rows),fills=sum(r["qty"]>0 for r in rows))


if __name__ == "__main__":
    today = datetime.now(timezone.utc).date()
    if not read()["released"] and today >= START:
        state = build(today)
        FILE.write_text(json.dumps(state,indent=2,allow_nan=False)+"\n")
