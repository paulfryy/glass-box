# Coinbase MKR2 pilot and MKR5 registration · 2026-12-24 UTC

Paper only. The original Binance validation and its 50-contract shadow remain separate. Overlapping dates are correlated. Historical comparisons informed these hypotheses.

## Coinbase MKR2

Enroll all 2,112 KXBTC15M openings Dec 25, 2026 through Jan 15, 2027 UTC. No extensions or interim scoring. First recorded decision wins. Release after Jan 16 01:00 UTC and official settlements. Missing data never trigger a substitute.

Use the frozen latency/probe.mjs K1 implementation including its Gaussian approximation. Coinbase BTC/USD supplies 16 prior candles and a streamed final minute. Require 5 cents of estimated edge after modeled taker fees at minutes five and six on the same side. Require a prior book and fresh recheck received within 3,000 ms after minute six. Report timing coverage including misses. Count all scheduled openings in the primary denominator, including abstentions and missed fills at zero.

Require complete private capture for signals. Use last valid receipt in seconds 359, 361 and 363 with round trip under one second, two internal sides and spread at most 5 cents. Keep the 359 bid only if at or inside the 363 bid and below the ask. Twice displayed size ahead at equal price, zero inside. Fill from opposing non-block deduplicated volume at price beyond queue or strictly through, whichever is greater, on [364,422). Whole contracts only. Hold to settlement. Charge 1 cent per contract, stress 2 cents.

Primary one contract. Report net cents per scheduled opening and 95% percentile interval resampling 20,000 sets of four circular seven-day UTC blocks truncated to 22 days, NumPy default_rng seed 42. Require at least 95% on-time openings with completed capture metadata, valid replay for 95% of timely signals and 100 filled markets or call inconclusive. Require positive lower bound and positive stressed mean for a follow-up. Secondary fixed cap 50 on $5,000 with partial fills, no compounding. No capital allocation.

Operational check Dec 24 17:00 through Dec 26 17:00 UTC exclusive. Count all 192 scheduled windows, target 95% on time. No change to enrollment based on this check.

## MKR5 disagreement veto

Register only. The seven conflicting historical fills are discovery data. Use the first 60 consecutive full UTC days of a separately declared capture starting no earlier than Jan 17, 2027. No interim scoring, extensions or retroactive selection.

Run frozen K1 independently on Binance BTC/USDT, Kraken XBT/USD and Coinbase BTC/USD with identical Kalshi quotes, 17 consecutive completed bars per feed and receipt timestamps by second 363. Require all three valid feeds. Keep a Binance signal unless either other feed explicitly signals the opposite. Two abstentions are allowed. Missing inputs exclude the opening from both arms. No confirmation requirement.

One contract with the same 359/361/363 book, queue, tape, settlement and fee rules above. Compare against Binance alone on identical complete openings. Require 95% complete coverage and 100 filled MKR5 markets. Primary paired improvement and standalone MKR5 net cents per eligible Binance signal include vetoes and misses at zero. Pool numerators and denominators over 20,000 circular seven-day block draws of nine starts truncated to 60 days, seed 42. Report undefined draws separately. Both lower 95% percentile endpoints and both stressed means must exceed zero. Inadequate coverage, fills or undefined estimates are inconclusive.
