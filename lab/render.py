#!/usr/bin/env python3
"""
Render the Strategy Lab and its legacy redirects from the saved lab files.
Runs without network access.

Usage: python lab/render.py
"""

import csv
import html
import json
import os
import shutil
from collections import defaultdict
from datetime import date, timedelta, datetime, timezone
from decimal import Decimal
from math import isfinite
from statistics import mean, stdev

import m1_exposure as exposure
import m1
import yaml
import m1_execution as execution
import m1_readiness as readiness
import k1
import shadow

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
REPO = "https://github.com/paulfryy/glass-box"
BANKROLL = 5000.0            # paper account size (results are the same in % terms)
REVIEW_WEEKS = (13, 26)
M1_START = "2026-09-28"
CONTROLS = [
    {"id": "basket", "name": "Just buy memecoins",
     "what": "Holds every qualifying memecoin in equal amounts, re-set each Monday. No picking, no shorts.",
     "backtest": "Jan 2024 – Sep 2026 backtest: −54%, worst drop −91%."},
    {"id": "longonly", "name": "Long-only momentum",
     "what": "M1's picks with the shorts removed: only the recent winners, fully invested.",
     "backtest": "Jan 2024 – Sep 2026 backtest: +84%, but a worst drop of −89%."},
]


NAV = [{"id": "overview", "label": "Overview", "href": "/"},
       {"id": "momentum", "label": "Momentum (M1)", "href": "/momentum/"},
       {"id": "m1-exposure", "label": "M1 Exposure", "href": "/m1-exposure/"},
       {"id": "carry", "label": "Carry", "href": "/carry/"},
       {"id": "seesaw", "label": "Seesaw", "href": "/seesaw/"},
       {"id": "controls", "label": "Controls", "href": "/controls/"}]
KALSHI = [
    ("k1", "K1", "Model pricing", "Buy YES or NO when the same side clears the pricing threshold twice."),
    ("k1-n", "K1-N", "NO only", "Take only K1 signals that predict an overpriced YES contract."),
    ("k4", "K4", "After a rally", "Buy NO if BTC rose at least 0.5% in the hour before the market opened."),
    ("k1-k4", "K1+K4", "Both signals", "Buy NO when K1 selects NO and the K4 rally filter also passes."),
]
FORWARD = [
    {"id": "carry", "name": "BTC + ETH cash-and-carry", "start": "2026-10-05", "cp13": "2027-01-04", "cp26": "2027-04-05",
     "cash_line": True,
     "short": "Holds BTC and ETH while shorting the same amount of their futures, collecting the funding leveraged buyers pay.",
     "what": "Half the account buys BTC and ETH; the other half backs an equal short in their perpetual futures. Price moves "
             "cancel out, so the account earns (or pays) funding: the fee that leveraged long traders usually pay shorts.",
     "why": "It's here because it was the best version in our carry backtest (+4.5% a year, worst drop −1.2%), but it wasn't "
            "the version we pre-registered as primary, so its past doesn't count as evidence.",
     "update_note": "Updated daily around 09:30 UTC.",
     "positions_title": "Positions (re-set each Monday close)",
     "positions_note": "Long spot and short futures in equal amounts, so price moves cancel.",
     "bar": "Verdict: 'still alive' only if the account beats cash (4% a year, about +1.96% over 26 weeks) after costs.",
     "caveats": ["Funding has been low lately: our backtest made about 0% in 2025–2026, and the Aug–Sep 2026 replay earned "
                 "funding at only about 2.8% a year.",
                 "Binance publishes funding monthly, so the most recent weeks don't include it yet and will be revised.",
                 "The futures leg is on Binance, which isn't available to US residents (Coinbase offers US-regulated "
                 "BTC and ETH perpetual-style futures with different funding)."],
     "rules": ["Half the account buys BTC and ETH spot in equal amounts; the other half is margin for an equal short in each "
               "coin's Binance USD-M perpetual future.",
               "Re-set to equal weights each Monday close; brought back to target at each daily close.",
               "Costs: spot 0.40% fee + 0.05% slippage, futures 0.05% fee + 0.05% slippage, on every dollar traded; funding as published.",
               "Data: Binance's free public archive (data.binance.vision)."],
     "proof_note": "Each week's positions file is committed by an automated GitHub job when it's published."},
    {"id": "seesaw", "name": "Seesaw (S1-smooth72)", "start": "2026-10-05", "cp13": "2027-01-04", "cp26": "2027-04-05",
     "cash_line": False,
     "short": "Bets on altcoins moving opposite to the big coins' last move, averaged over 3 days to keep trading costs down.",
     "what": "When the biggest coins (BTC, ETH, XRP, LTC, EOS) move, other coins tend to move the opposite way in the next hour, "
             "a 'seesaw' effect from published research. This account goes long the 50 most-traded altcoins predicted to rise "
             "and short those predicted to fall, averaging its positions over the last 72 hours so it trades slowly enough to "
             "cover costs.",
     "why": "It's here because it was our closest near-miss: positive after costs in a 2024–2026 test (+15% a year) but too "
            "dependent on 2026 and a few big days to pass.",
     "update_note": "Positions are recalculated every hour from data available before that hour; the account is updated "
                    "daily around 09:30 UTC.",
     "positions_title": "Positions at the latest hour",
     "positions_note": "Positions change a little every hour as the 72-hour average moves.",
     "bar": "Verdict: 'still alive' only if the account is up after taker costs and its daily Sharpe ratio is at least 0.5.",
     "caveats": ["Hourly positions are computed once a day, after the fact, by fixed public code using only data from before "
                 "each hour. They can't be published hour by hour, so the safeguard is that the rule leaves no choices: anyone "
                 "can re-run the code on the published files.",
                 "The underlying effect is real but small; in testing, the account's results depended on a few big days.",
                 "These are offshore Binance futures, not available to US residents, and real trading would need limit "
                 "orders to keep costs down. Treat this as research only."],
     "rules": ["Coins: each Monday close, the 50 most-traded eligible Binance USD-M perpetuals from a fixed list of 712 "
               "(frozen Oct 3, 2026), excluding BTC, ETH, XRP, LTC and EOS. Each week's list is published in lists.csv.",
               "Prediction: for each coin, a least-squares fit of its next-hour return on the five big coins' latest hourly "
               "returns over the previous 720 hours, refitted daily at 00:00 UTC.",
               "Target every hour: long the 20% with the highest prediction, short the 20% with the lowest, each side half the account.",
               "Held position: the average of the last 72 hourly targets.",
               "Costs: 0.05% fee + 0.05% slippage on every dollar traded; funding charged hourly as published.",
               "Data: Binance's free public archive (data.binance.vision)."],
     "proof_note": "Each day's hourly positions file is committed by an automated GitHub job the next morning."},
]


def rows(name):
    p = os.path.join(HERE, name)
    return list(csv.DictReader(open(p, encoding="utf-8"))) if os.path.exists(p) else []


def status(name="status.txt"):
    p = os.path.join(HERE, name)
    return dict(line.strip().split("=", 1) for line in open(p) if "=" in line) if os.path.exists(p) else {}


def execution_reviews():
    root = os.path.join(HERE, execution.FOLDER)
    publications = os.path.join(root, "publications")
    reviews = []
    if not os.path.isdir(publications):
        return reviews
    for name in sorted(os.listdir(publications), reverse=True):
        with open(os.path.join(publications, name), encoding="utf-8") as f:
            publication = json.load(f)
        result_path = os.path.join(root, "comparisons", name)
        if os.path.exists(result_path):
            with open(result_path, encoding="utf-8") as f:
                results = json.load(f)
        else:
            results = {}
        matched = [row["delay_cost_usd"] for row in results.values() if row["state"] == "matched"]
        reviews.append({"week": publication["week"], "commit": publication["commit"],
                        "public_by_utc": publication["public_by_utc"], "total": len(publication["orders"]),
                        "matched": len(matched), "waiting": len(publication["orders"]) - len(results)
                        + sum(row["state"] == "waiting_for_archive" for row in results.values()),
                        "delay_cost_usd": round(sum(matched), 2), "has_results": bool(results)})
    return reviews


def book_of(pos, latest):
    """The latest week's positions with entry and latest close."""
    weeks = sorted({p["week"] for p in pos})
    cur = [p for p in pos if weeks and p["week"] == weeks[-1]]
    return weeks, [{"coin": p["symbol"].replace("USDT", ""), "side": p["side"], "weight": float(p["weight"]),
                    "entry": float(p["entry_close"]), "now": latest.get(p["symbol"]), "published": p["published_utc"]} for p in cur]


def equity_points(eq):
    return [{"d": r["date"], "e": float(r["equity"]), "b": float(r["btc_equity"])} for r in eq]


def close_on(closes, day):
    return next((r for r in closes if r["time"][:10] == day), {})


def weekly_book(positions, day):
    week = max((p["week"] for p in positions if p["week"] <= day), default=None)
    return [p for p in positions if p["week"] == week]


def reference_price(value):
    price = float(value or 0)
    return price if isfinite(price) and price > 0 else None


def futures_holdings(positions, closes, size=1):
    return [[p["symbol"], float(p["weight"]) * size, reference_price(closes.get(p["symbol"]))]
            for p in positions if float(p["weight"]) * size]


def live_mark(point, holdings):
    return {"balance": point["e"], "day": point["d"], "holdings": holdings}


def weekly_history(eq):
    """Group daily rows by the Monday that started the holding week."""
    wk = defaultdict(lambda: {"net": 1.0, "cost": 0.0, "funding": 0.0, "days": 0})
    prev_btc = BANKROLL
    for r in eq:
        d = date.fromisoformat(r["date"]) - timedelta(days=1)          # the close the day's return started from
        monday = d - timedelta(days=d.weekday())
        w = wk[monday.isoformat()]
        w["net"] *= 1 + float(r["net"])
        w["cost"] += float(r["cost"])
        w["funding"] += float(r["funding"])
        w["days"] += 1
        w["btc_start"] = w.get("btc_start", prev_btc)
        w["btc_end"] = float(r["btc_equity"])
        prev_btc = float(r["btc_equity"])
    return [{"week": k, "ret": v["net"] - 1, "cost": v["cost"], "funding": v["funding"], "days": v["days"],
             "btc": v["btc_end"] / v["btc_start"] - 1} for k, v in sorted(wk.items())]


def summary(points):
    """Value, return since start and worst drop from a list of equity points."""
    peak, dd = BANKROLL, 0.0
    for p in points:
        peak = max(peak, p["e"])
        dd = min(dd, p["e"] / peak - 1)
    v = points[-1]["e"] if points else BANKROLL
    return {"value": v, "ret": v / BANKROLL - 1, "worst": dd}


def exposure_accounts(folder, start):
    labels = (
        ("M1 full exposure", "Holds M1 at its original sizing."),
        ("M1 half exposure", "Always holds 50% of M1’s position weights during an active week."),
        ("M1 volatility cap", "Cuts position weights when trailing M1 volatility exceeds 20% annualized."),
    )
    accounts = []
    for name, (label, description) in zip(exposure.ACCOUNTS, labels):
        account_folder = f"{folder}/{name}"
        equity = rows(f"{account_folder}/equity.csv")
        points = equity_points(equity)
        daily = [float(r["net"]) for r in equity]
        volatility = stdev(daily) if len(daily) > 1 else 0
        sharpe = mean(daily) / volatility * 365**0.5 if volatility and len(daily) >= 28 else None
        accounts.append({"id": name, "name": label, "what": description, "kind": "control", "start": start,
                         "href": "/m1-exposure/", "equity": points, "status": status(f"{account_folder}/status.txt"),
                         "sharpe": sharpe, **summary(points)})
    return accounts


def current_books(day):
    """Replay saved M1 weights through the official close, without fetching new data."""
    with open(os.path.join(HERE, "universe.yaml"), encoding="utf-8") as f:
        symbols = yaml.safe_load(f)["perps"]
    prices, volumes = (m1.load(name).loc[:day, symbols] for name in ("closes", "volumes"))
    if prices.index[-1].date().isoformat() != day:
        raise ValueError("Missing official close for live marks")
    eligible = m1.live_eligible(prices, volumes)
    books = {}
    for key, rule in [("momentum", m1.weights), ("basket", m1.basket), ("longonly", m1.long_only)]:
        folder = HERE if key == "momentum" else os.path.join(HERE, "controls", key)
        path = os.path.join(folder, "positions.csv")
        # At the live edge tomorrow's price cannot be required for a published holding.
        available = prices.notna() & prices.shift(-1).notna()
        available.iloc[-1] = prices.iloc[-1].notna()
        weights = m1.honor_published(rule(prices, eligible), available, path, key)
        books[key] = readiness.hold_unpublished(weights, path)
    return books, volumes


def active_book(weights, day):
    current = weights.loc[day]
    return [dict(symbol=s, weight=float(w)) for s, w in current.items() if abs(w) > 1e-9]


def annotate_targets(book, weights, volumes, week, day):
    for item in book:
        symbol = item["coin"] + "USDT"
        item["inactive"] = bool(abs(weights.loc[day, symbol]) <= 1e-9)
        item["zeroVolume"] = bool(volumes.loc[week, symbol] == 0)


def exposure_comparisons(weights, closes):
    log = rows(exposure.LOG)
    start = log[0]["week"] if log else exposure.START
    accounts = exposure_accounts(exposure.FOLDER, start)
    replay = exposure_accounts(exposure.REPLAY, M1_START)
    scales = {row["week"]: float(row["scale"]) for row in log}
    for account in accounts:
        if not account["equity"]:
            continue
        last = account["equity"][-1]
        day = date.fromisoformat(last["d"])
        monday = (day - timedelta(days=day.weekday())).isoformat()
        sizes = dict(zip(exposure.ACCOUNTS, (1, exposure.FIXED, scales.get(monday, 0))))
        size = sizes[account["id"]] if monday in scales else 0
        holdings = futures_holdings(active_book(weights, last["d"]), close_on(closes, last["d"]), size)
        account["liveMark"] = live_mark(last, holdings)
    write("exposure.html", {"accounts": accounts, "start": start, "schedule": exposure.START, "bankroll": BANKROLL,
                            "scales": log[::-1], "replay": replay, "nav": NAV, "repo": REPO}, exposure.FOLDER)
    return accounts, replay


def settled_history(rows, start, through, initial, final):
    """Group settled results by UTC entry day, preserving flat days."""
    day, end = date.fromisoformat(str(start)), date.fromisoformat(str(through))
    closing = {}
    balance = Decimal(str(initial))
    for row in sorted(rows, key=lambda t: t.get("entry_ts", t.get("ts"))):
        opened = datetime.fromtimestamp(row.get("entry_ts", row.get("ts")), timezone.utc).date()
        if not day <= opened <= end:
            raise ValueError("Trade outside published period")
        if "balance" in row:
            balance = Decimal(str(row["balance"]))
        else:
            balance += Decimal(str(row["unit"])) * row["qty"]
        closing[opened] = float(balance)
    if abs(float(balance)-final) > .00001:
        raise ValueError("Chart and published balance disagree")
    points = [["Start", initial]]
    while day <= end:
        points.append([day.isoformat(), closing.get(day, points[-1][1])])
        day += timedelta(days=1)
    return points


def write(template, data, *out, title=None):
    css = open(os.path.join(HERE, "common.css"), encoding="utf-8").read()
    tpl = open(os.path.join(HERE, template), encoding="utf-8").read().replace("__CSS__", css)
    if title:
        tpl = tpl.replace("__TITLE__", html.escape(title))
    head, body = tpl.split("</style>", 1)
    if data.get("curves"):
        with open(os.path.join(HERE, "kalshi-chart.js"), encoding="utf-8") as script:
            body += "<script>\n"+script.read()+"\n</script>"
        with open(os.path.join(HERE, "kalshi-chart.css"), encoding="utf-8") as style:
            head += "\n"+style.read()
    active = "/kalshi/" if template in ("k1.html","shadow.html","latency.html","coinbase.html") else "/"
    tabs = '<nav class="wrap categories" aria-label="Strategy categories"><div class="tabs">'
    for href, label in [("/", "Crypto"), ("/kalshi/", "Kalshi")]:
        current = ' aria-current="page"' if href == active else ''
        tabs += f'<a href="{href}"{current}>{label}</a>'
    body = tabs + '</div></nav>' + body
    page = ("<!doctype html><html lang=\"en\"><head><meta charset=\"utf-8\">"
            "<meta name=\"viewport\" content=\"width=device-width, initial-scale=1, viewport-fit=cover\">"
            "<style>body{margin:0}</style>" + head + "</style></head><body>"
            + body.replace("__DATA__", json.dumps(data).replace("</", "<\\/")) + "</body></html>")
    d = os.path.join(ROOT, "public", *out)
    os.makedirs(d, exist_ok=True)
    open(os.path.join(d, "index.html"), "w", encoding="utf-8").write(page)


def write_redirects():
    for page in NAV:
        target = page["href"]
        folder = os.path.join(ROOT, "public", "lab", target.strip("/"))
        os.makedirs(folder, exist_ok=True)
        with open(os.path.join(folder, "index.html"), "w", encoding="utf-8") as f:
            f.write(f'<!doctype html><html lang="en"><meta charset="utf-8"><title>Strategy Lab moved</title>'
                    f'<link rel="canonical" href="{target}"><meta http-equiv="refresh" content="0;url={target}">'
                    f'<p>The Strategy Lab moved. <a href="{target}">Continue to {page["label"]}</a>.</p></html>')


def main():
    st = status()
    latest = {r["symbol"]: float(r["close"]) for r in rows("latest.csv")}

    # ---- M1, the candidate
    eq = rows("equity.csv")
    positions = rows("positions.csv")
    weeks, book = book_of(positions, latest)
    proof_status = {}
    sp = os.path.join(HERE, "proofs", "status.json")
    if os.path.exists(sp):
        proof_status = json.load(open(sp))
    proofs = [{**r, "bitcoin_block": (proof_status.get(r["week"]) or {}).get("bitcoin_block")}
              for r in rows(os.path.join("proofs", "index.csv"))]
    band_path = os.path.join(HERE, "band.json")
    band = json.load(open(band_path)) if os.path.exists(band_path) else None
    readiness_path = os.path.join(HERE, readiness.REPORT)
    signal = json.load(open(readiness_path, encoding="utf-8")) if os.path.exists(readiness_path) else None
    m1_points = equity_points(eq)
    m1_closes = rows("data/closes.csv")
    books, volumes = current_books(st["data_through"])
    marks = {}
    if m1_points:
        last = m1_points[-1]
        closes = close_on(m1_closes, last["d"])
        active = active_book(books["momentum"], last["d"])
        if book:
            annotate_targets(book, books["momentum"], volumes, weeks[-1], last["d"])
        marks["momentum"] = live_mark(last, futures_holdings(active, closes))
        marks["btc"] = live_mark({**last, "e": last["b"]}, [["BTCUSDT", 1, reference_price(closes.get("BTCUSDT"))]])
    write("template.html", {
        "status": st, "bankroll": BANKROLL, "weeks": weeks, "book": book, "history": weekly_history(eq),
        "equity": m1_points, "review_weeks": REVIEW_WEEKS, "repo": REPO, "proofs": proofs, "band": band,
        "readiness": signal, "execution": execution_reviews(), "liveMark": marks.get("momentum"),
    }, "momentum")

    # ---- controls
    controls = []
    for c in CONTROLS:
        ceq = rows(os.path.join("controls", c["id"], "equity.csv"))
        cpositions = rows(os.path.join("controls", c["id"], "positions.csv"))
        cweeks, cbook = book_of(cpositions, latest)
        pts = equity_points(ceq)
        mark = None
        if pts:
            day = pts[-1]["d"]
            weights = books[c["id"]]
            if cbook:
                annotate_targets(cbook, weights, volumes, cweeks[-1], day)
            holdings = futures_holdings(active_book(weights, day), close_on(m1_closes, day))
            marks[c["id"]] = mark = live_mark(pts[-1], holdings)
        controls.append({**c, "equity": pts, "book": cbook, "weeks": cweeks, "liveMark": mark,
                         "history": weekly_history(ceq), **summary(pts)})
    write("controls.html", {"status": st, "bankroll": BANKROLL, "repo": REPO, "controls": controls,
                            "m1": m1_points}, "controls")

    # ---- overview / scoreboard
    btc = [{"d": p["d"], "e": p["b"]} for p in m1_points]
    m1_dates = [(date.fromisoformat(M1_START) + timedelta(weeks=n)).isoformat() for n in REVIEW_WEEKS]
    board = [{"id": "momentum", "name": "Momentum rule (M1)", "kind": "candidate", "href": "/momentum/",
              "what": "Bets on the memecoins that have been rising and against the ones that have been falling.",
              "equity": m1_points, "status": st, "checkpoints": m1_dates,
              "bar": "Positive net return at week 26", **summary(m1_points)}]
    board += [{"id": c["id"], "name": c["name"], "kind": "control", "href": "/controls/", "what": c["what"],
               "equity": c["equity"], "status": st, **summary(c["equity"])} for c in controls]
    accounts, exposure_replay = exposure_comparisons(books["momentum"], m1_closes)
    marks.update({a["id"]: a["liveMark"] for a in accounts if a.get("liveMark")})
    board += accounts
    board.append({"id": "btc", "name": "Hold BTC", "kind": "benchmark", "href": None,
                  "what": "Reference return using BTC perpetual closes.", "equity": btc, "status": st, **summary(btc)})
    # ---- forward tests (started 2026-10-05; lab/forward_protocol.md)
    for f in FORWARD:
        fid = f["id"]
        fst = status(os.path.join(fid, "status.txt"))
        feq = rows(os.path.join(fid, "equity.csv"))
        pts = equity_points(feq)
        day = pts[-1]["d"] if pts else ""
        if fid == "carry":
            pos = rows(os.path.join(fid, "positions.csv"))
            wk = sorted({p["week"] for p in pos})
            fbook = [{"coin": p["symbol"].replace("USDT", ""), "leg": p["leg"], "weight": float(p["weight"]),
                      "ref": float(p["entry_close"])} for p in pos if wk and p["week"] == wk[-1]]
            closes = close_on(rows("carry/data.csv"), day)
            holdings = [[p["symbol"], float(p["weight"]),
                         reference_price(closes.get(f"{p['symbol'].removesuffix('USDT')}_{p['leg']}")), p["leg"]]
                        for p in weekly_book(pos, day)]
        else:
            held = rows(os.path.join(fid, "latest.csv"))
            fbook = [{"coin": r["symbol"].replace("USDT", ""), "weight": float(r["held_weight"]), "ref": float(r["close"])}
                     for r in held]
            closes = close_on(rows("seesaw/daily_close.csv"), day)
            holdings = futures_holdings([dict(p, weight=p["held_weight"]) for p in held], closes)
        mark = None
        if pts:
            marks[fid] = mark = live_mark(pts[-1], holdings)
        pst = json.load(open(os.path.join(HERE, "proofs", fid, "status.json"))) \
            if os.path.exists(os.path.join(HERE, "proofs", fid, "status.json")) else {}
        fproofs = [{**r, "bitcoin_block": (pst.get(r["week"]) or {}).get("bitcoin_block")}
                   for r in rows(os.path.join("proofs", fid, "index.csv"))]
        write("forward.html", {"status": fst, "bankroll": BANKROLL, "repo": REPO, "strategy": f, "nav": NAV,
                               "equity": pts, "history": weekly_history(feq), "book": fbook, "proofs": fproofs, "liveMark": mark},
              fid, title=f["name"])
        bar = "Beat the +1.96% cash hurdle at week 26" if f["cash_line"] else "Positive net return and daily Sharpe ≥ 0.5 at week 26"
        board.insert(1 + FORWARD.index(f), {"id": fid, "name": f["name"], "kind": "candidate", "href": f"/{fid}/",
                                           "what": f["short"], "start": f["start"], "equity": pts, "status": fst,
                                           "checkpoints": [f["cp13"], f["cp26"]], "bar": bar, **summary(pts)})
    paper = k1.accounts(BANKROLL)
    categories = [{"id": "kalshi", "label": "Overview", "href": "/kalshi/"}]
    board_k = []
    curves = []
    for key, label, title, rule in KALSHI:
        item = dict(id=key, label=label, href=f"/{key}/", title=title, rule=rule)
        categories.append(item)
        account = paper[key]
        if account["through"]:
            curves.append(dict(label=label, index=len(curves),
                **{name: settled_history(book["trades"], k1.START, account["through"], BANKROLL, book["balance"])
                   for name, book in [("hybrid",account),("single",account["single"])]}))
        fields = ("balance", "drawdown", "count", "wins")
        board_k.append(dict(**item, **{field: account[field] for field in fields},
                            single={field: account["single"][field] for field in fields}))
    special = dict(id="mkr2", label="MKR2 · 50", href="/mkr2/")
    kalshi_nav = categories + [special, dict(id="coinbase", label="Coinbase MKR2", href="/coinbase/"),
                               dict(id="latency", label="Latency", href="/latency/")]
    result = os.path.join(HERE, "coinbase.json")
    pilot = None
    pilot_curves = []
    if os.path.exists(result):
        with open(result) as f:
            pilot = json.load(f)
            pilot_curves.append(dict(label="50-contract cap", index=0,
                hybrid=settled_history(pilot.pop("rows"),"2026-12-25","2027-01-15",5000,pilot["balance"])))
    write("coinbase.html",dict(nav=kalshi_nav,result=pilot,curves=pilot_curves),"coinbase",title="Coinbase MKR2")
    write("latency.html",dict(nav=kalshi_nav), "latency", title="Latency")
    snapshot = shadow.read()
    shadow_curves = []
    if snapshot["released"]:
        shadow_curves.append(dict(label="MKR2 · 50", index=0,
            hybrid=settled_history(snapshot["rows"],shadow.START,snapshot["through"],shadow.INITIAL,snapshot["balance"])))
    write("shadow.html",dict(nav=kalshi_nav, bankroll=shadow.INITIAL, size=shadow.SIZE,
                             curves=shadow_curves, **snapshot), "mkr2", title="MKR2")
    write("k1.html", dict(nav=kalshi_nav, bankroll=BANKROLL, id="kalshi", board=board_k, shadow=snapshot,
                          curves=curves,through=paper["k1"]["through"]), "kalshi", title="Kalshi")
    for item in categories[1:]:
        key = item["id"]
        write("k1.html", dict(nav=kalshi_nav, bankroll=BANKROLL,
              curves=[c for c in curves if c["label"]==item["label"]], **item, **paper[key]), key, title=item["label"])
    write("overview.html", {"start": M1_START, "bankroll": BANKROLL, "repo": REPO, "board": board,
                            "replay": exposure_replay, "liveMarks": marks})
    shutil.copyfile(os.path.join(HERE, "live-marks.js"), os.path.join(ROOT, "public", "live-marks.js"))
    write_redirects()

    print(f"built public/lab (overview, momentum, controls): {len(weeks)} week(s), {len(eq)} day(s) of results "
          f"(data through {html.escape(st.get('data_through', '?'))})")


if __name__ == "__main__":
    main()
