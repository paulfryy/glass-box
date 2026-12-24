# Glassbox timing monitor

Starting Dec 24 at 02:06 UTC the three-way comparison includes Coinbase Advanced Trade BTC-USD. Connect to its public market_trades WebSocket 78s before the checkpoint. Require a snapshot before the final minute, contiguous sequence numbers, at least one in-minute trade and a following trade proving rollover. Never include the latter price. Fetch 16 previous closed candles separately in advance. Any failed leg leaves this path incomplete. Store status and elapsed times only. This measures availability, not exact historical candle equivalence. All three paths share the Kalshi candle check and separately fetch the next book.

Starting 2026-12-24 at 01:36 UTC, Kraken XBTUSD runs beside Coinbase. Each uses its own 17 completed bars and must see the next minute before evaluating. The shared Kalshi request is independent of both BTC polls. Neither source waits on the other to request a fresh book. The original Coinbase series remains intact. The comparison is purely diagnostic and never substitutes prices for the official K1 study.

Separate Worker and SQLite Durable Object. Public, read-only requests to Coinbase Exchange BTC-USD candles and Kalshi BTC15 candles and order books. No account access. No trading endpoints. No K1 signals, money, market prices or validation results are stored. Only elapsed times, slot, status and feed labels are retained. The calculation uses an approximate normal CDF for timing.

Cron wakes two minutes ahead. At the six-minute boundary, poll both candle feeds concurrently with a 15-second limit. Require a new Coinbase minute as evidence of rollover and timestamps on both Kalshi candles. Never read a price from the new Coinbase minute. A candle appearing is not proof it will never be revised. Elapsed times include polling, scheduling and network delays. Worker clocks advance with I/O, so the model step is included without claiming submillisecond precision. Post-calculation quote retrieval is a read, not a simulation of exchange order acknowledgment.

The public /timings endpoint serves 96 recent timing rows. The dashboard waits 30 seconds past each boundary before counting the slot. Missing checks and missing prior quotes fail the target. Percentiles use available stage data. Timing results do not change the original Binance-based strategy.

From the repository root run `node latency/test.mjs`, `python lab/render.py` and `node latency/test-page.mjs`. Deploy separately from the latency folder with Wrangler. The Pages deployment handles HTML only. The Worker stops measuring at 2027-01-16 00:00 UTC.
