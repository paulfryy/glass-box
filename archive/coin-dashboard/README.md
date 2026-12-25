# Coin dashboard archive

This folder preserves the featured pump.fun coin page and the old coin checker. The Strategy Lab build does not publish these pages. The enclosing `pump.pro` workspace keeps earlier launch materials in `launch/`.

The Worker here still schedules Strategy Lab. Its single ten-minute UTC trigger dispatches `update.yml` each time and also dispatches `lab.yml` at 09:20 and 21:20 using the scheduled time. Do not add a second lab trigger. From `worker/`, build with `wrangler deploy --dry-run --outdir .wrangler/check` and run `node test_schedule.mjs` for a simulated day with no external dispatches.
