"""Daily Kalshi paper settlements. Public market data only."""
import io
import json
import math
import time
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from statistics import NormalDist

import numpy as np
import pandas as pd
import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

START = date(2026, 12, 17)
END = date(2027, 1, 31)
LEDGER = Path(__file__).parent / "k1"
CONTRACT_CAP = 100
DOLLARS_PER_CONTRACT = 100
RISK_DIVISOR = 200  # 0.5% of settled equity
API = "https://external-api.kalshi.com/trade-api/v2/"
http = requests.Session()
http.mount("https://", HTTPAdapter(max_retries=Retry(
    total=4, backoff_factor=1, status_forcelist=[429, 500, 502, 503, 504])))


def get(path, **params):
    time.sleep(.25)
    response = http.get(API + path, params=params, timeout=30)
    response.raise_for_status()
    return response.json()["markets"]


def candles(day):
    url = f"https://data.binance.vision/data/spot/daily/klines/BTCUSDT/1m/BTCUSDT-1m-{day}.zip"
    response = http.get(url, timeout=40)
    response.raise_for_status()
    bars = pd.read_csv(io.BytesIO(response.content), compression="zip", header=None, usecols=range(5))
    bars.index = bars.pop(0) // 1_000_000 + 60
    if len(bars) != 1440 or not (np.diff(bars.index) == 60).all():
        raise ValueError(f"Incomplete spot candles for {day}")
    return bars


def fee(price):
    return math.ceil(7 * price * (1-price) - 1e-10) / 100


def evaluate(ticker, opened, outcome, quotes, bars, vol):
    reference = bars.loc[opened].mean()
    probabilities = []
    prices = []
    for minute in (5, 6):
        ts = opened + minute*60
        bid, ask = quotes[ts]
        if not 0 < ask-bid <= .050001 or not vol.loc[ts] > 0:
            return None
        scale = vol.loc[ts] * math.sqrt(14-minute + 1/3)
        p = NormalDist().cdf(math.log(bars.loc[ts, 4]/reference) / scale)
        if minute == 5:
            yes = p > (bid+ask)/2
        price = round(ask if yes else 1-bid, 5)
        prob = p if yes else 1-p
        if not .001 <= price <= .999 or prob-price-fee(price) < .05:
            return None
        probabilities.append(round(prob, 7))
        prices.append(price)
    return trade_record(ticker, opened, outcome, quotes, yes, price,
                        signal=probabilities[0], forecast=probabilities[1], signal_price=prices[0])


def evaluate_k4(ticker, opened, outcome, quotes, bars):
    move = bars.loc[opened, 4] / bars.loc[opened-3600, 4] - 1
    if move < .005:
        return None
    for minute in (5, 6):
        bid, ask = quotes[opened + minute*60]
        if not .00001 <= ask-bid <= .050001:
            return None
    price = round(1-bid, 5)
    if not (.001 <= price <= .999 and .001 <= ask <= .999):
        return None
    return trade_record(ticker, opened, outcome, quotes, False, price, rally=round(float(move), 8))


def trade_record(ticker, opened, outcome, quotes, yes, price, **signal):
    win = int(outcome == ("yes" if yes else "no"))
    delayed = None
    if opened+420 in quotes:
        bid, ask = quotes[opened+420]
        later = round(ask if yes else 1-bid, 5)
        if .001 <= later <= .999:
            delayed = round(win-later-fee(later), 5)
    stressed = min(1, price+.01)
    return dict(ticker=ticker, entry_ts=opened+360, side="YES" if yes else "NO", **signal,
                price=price, fee=fee(price), win=win, net=round(win-price-fee(price), 5),
                stress=round(win-stressed-fee(stressed), 5), delayed=delayed)


def settle(day, bars):
    start = int(pd.Timestamp(day, tz="UTC").timestamp())
    markets = get("markets", series_ticker="KXBTC15M", limit=1000,
                  min_close_ts=start+899, max_close_ts=start+86401)
    contracts = {}
    for market in markets:
        opened = int(pd.Timestamp(market["open_time"]).timestamp())
        if not start <= opened < start+86400:
            continue
        if market["result"] not in ("yes", "no"):
            raise ValueError(f"Pending settlement {market['ticker']}")
        contracts[market["ticker"]] = (opened, market["result"])
    if len(contracts) < 80 or len(set(t[0] for t in contracts.values())) != len(contracts):
        raise ValueError(f"Unexpected market coverage on {day}")
    vol = np.log(bars[4]).diff().rolling(15).std()
    keys = sorted(contracts, key=lambda k: contracts[k][0])
    trades = []
    rallies = []
    for i in range(0, len(keys), 12):
        batch = keys[i:i+12]
        result = get("markets/candlesticks", market_tickers=",".join(batch), period_interval=1,
                     start_ts=contracts[batch[0]][0]+240, end_ts=contracts[batch[-1]][0]+420)
        by_key = {item["market_ticker"]: item["candlesticks"] for item in result}
        for key in batch:
            quotes = {bar["end_period_ts"]: (float(bar["yes_bid"]["close_dollars"]),
                                            float(bar["yes_ask"]["close_dollars"]))
                      for bar in by_key[key]}
            trade = evaluate(key, *contracts[key], quotes, bars, vol)
            if trade:
                trades.append(trade)
            rally = evaluate_k4(key, *contracts[key], quotes, bars)
            if rally:
                rallies.append(rally)
    return dict(day=str(day), markets=len(keys), trades=trades, rallies=rallies)


def accounts(bankroll):
    days = [json.loads(path.read_text()) for path in sorted(LEDGER.glob("*.json"))]
    books = {"k1": [], "k1-n": [], "k4": [], "k1-k4": []}
    for day in days:
        no = [t for t in day["trades"] if t["side"] == "NO"]
        rallies = {t["ticker"]: t for t in day["rallies"]}
        both = [dict(t, rally=rallies[t["ticker"]]["rally"]) for t in no if t["ticker"] in rallies]
        selections = {"k1": day["trades"], "k1-n": no, "k4": day["rallies"], "k1-k4": both}
        for key, selected in selections.items():
            books[key].append(dict(day=day["day"], markets=day["markets"], trades=selected))
    return {key: summary(book, bankroll) for key, book in books.items()}


def contract_cap(balance):
    return min(CONTRACT_CAP, round(balance * 10000) // (DOLLARS_PER_CONTRACT * 10000))


def quantity(balance, price, unit_fee):
    # Use integer hundredths of a cent to avoid rounding up at the risk limit.
    budget = round(balance * 10000) // RISK_DIVISOR
    unit_cost = round((price + unit_fee) * 10000)
    return min(contract_cap(balance), budget // unit_cost)


def replay(trades, bankroll, hybrid):
    balance = peak = bankroll
    drawdown = 0
    ledger = []
    for trade in trades:
        size = quantity(balance, trade["price"], trade["fee"]) if hybrid else 1
        if size == 0:
            continue
        row = dict(trade, quantity=size, cap=contract_cap(balance) if hybrid else 1,
                   risk=round(size*(trade["price"]+trade["fee"]), 5))
        for field in ("fee", "net", "stress", "delayed"):
            if trade[field] is not None:
                row[field] = round(size * trade[field], 5)
        balance = round(balance + row["net"], 5)
        row["balance"] = balance
        ledger.append(row)
        peak = max(peak, balance)
        drawdown = min(drawdown, balance/peak-1)
    return dict(balance=balance, drawdown=drawdown, trades=ledger, cap=contract_cap(balance) if hybrid else 1,
                count=len(ledger), wins=sum(t["win"] for t in ledger))


def summary(days, bankroll):
    trades = sorted((t for day in days for t in day["trades"]), key=lambda t: t["entry_ts"])
    hybrid = replay(trades, bankroll, True)
    single = replay(trades, bankroll, False)
    lower = None
    if len(days) == (END-START).days+1 and trades:
        totals = np.array([sum(t["net"] for t in day["trades"]) for day in days])
        counts = np.array([len(day["trades"]) for day in days])
        idx = np.random.default_rng(42).integers(len(days), size=(20000, len(days)))
        samples = totals[idx].sum(1) / counts[idx].sum(1).clip(min=1)
        lower = float(np.quantile(samples, .05/3))
    return dict(**hybrid, single=single, lower=lower,
                through=days[-1]["day"] if days else None, markets=sum(d["markets"] for d in days))


def update():
    last = min(END, datetime.now(timezone.utc).date()-timedelta(days=1))
    day = START
    previous = None
    while day <= last:
        path = LEDGER / f"{day}.json"
        if not path.exists():
            if previous is None:
                previous = candles(day-timedelta(days=1))
            current = candles(day)
            record = settle(day, pd.concat([previous, current]))
            previous = current
            LEDGER.mkdir(exist_ok=True)
            temporary = path.with_suffix(".tmp")
            temporary.write_text(json.dumps(record, indent=2, allow_nan=False)+"\n")
            temporary.replace(path)
        else:
            previous = None
        day += timedelta(days=1)


if __name__ == "__main__":
    update()
