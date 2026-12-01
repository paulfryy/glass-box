const marks = Array.from(document.querySelectorAll("[data-live-mark]"), node => ({
  node,
  ...JSON.parse(node.dataset.liveMark),
}));
const dollars = new Intl.NumberFormat("en-US", { style: "currency", currency: "USD" });
const time = new Intl.DateTimeFormat(undefined, { hour: "numeric", minute: "2-digit", timeZoneName: "short" });
const minimumCoverage = 0.8;

async function quotesFrom(url, read) {
  try {
    const response = await fetch(url, { signal: AbortSignal.timeout(7000) });
    if (!response.ok) return new Map();
    return new Map(read(await response.json()));
  } catch {
    return new Map();
  }
}

function labQuotes() {
  return quotesFrom("https://api.glassbox.gripe/prices", data => data.ok
    ? Object.entries(data.prices).map(([symbol, price]) => [symbol, [price, data.asOf * 1000]])
    : []);
}

function okxQuotes(type) {
  const suffix = type === "SWAP" ? "-USDT-SWAP" : "-USDT";
  return quotesFrom(`https://www.okx.com/api/v5/market/tickers?instType=${type}`, data =>
    data.data.filter(row => row.instId.endsWith(suffix)).map(row => [
      row.instId.slice(0, -suffix.length) + "USDT", [Number(row.last), Number(row.ts)],
    ]));
}

function bitgetQuotes() {
  return quotesFrom("https://api.bitget.com/api/v2/mix/market/tickers?productType=USDT-FUTURES", data =>
    data.data.map(row => [row.symbol, [Number(row.lastPr), Number(row.ts)]]));
}

function usableQuote(holding, books, now, closedAt) {
  const [symbol, , close, market = "futures"] = holding;
  for (const book of books[market]) {
    const quote = book.get(symbol);
    if (!quote) continue;
    const [price, timestamp] = quote;
    const ratio = price / close;
    // Closely named contracts can have different units or represent different assets.
    if (timestamp >= Math.max(closedAt, now - 180000) && timestamp <= now + 60000 && ratio >= 0.5 && ratio <= 2) {
      return { ratio, timestamp };
    }
  }
  return null;
}

function showMark({ node, balance, day, holdings }, books, now) {
  if (!holdings.length) {
    node.textContent = `Live estimate ${dollars.format(balance)} · cash`;
    return;
  }
  const closedAt = Date.parse(day) + 86400000;
  let change = 0;
  let gross = 0;
  let covered = 0;
  let matched = 0;
  let oldest = Infinity;
  for (const holding of holdings) {
    const weight = holding[1];
    gross += Math.abs(weight);
    const quote = usableQuote(holding, books, now, closedAt);
    if (!quote) continue;
    covered += Math.abs(weight);
    change += weight * (quote.ratio - 1);
    oldest = Math.min(oldest, quote.timestamp);
    matched++;
  }
  const complete = matched === holdings.length;
  const coverage = Math.floor(100 * covered / gross);
  const needsBothLegs = holdings.some(holding => holding[3] === "spot");
  if (complete || (!needsBothLegs && covered / gross >= minimumCoverage)) {
    const label = complete ? "Live estimate" : "Partial live estimate";
    const coverageLabel = complete ? "" : ` · ${coverage}% quoted`;
    node.textContent = `${label} ${dollars.format(balance * (1 + change))}${coverageLabel} · ${time.format(oldest)}`;
  } else {
    node.textContent = `Live estimate unavailable · ${coverage}% quoted`;
  }
}

async function refreshMarks() {
  if (document.hidden) return;
  const needsFutures = marks.some(mark => mark.holdings.some(holding => !holding[3]));
  const needsCarry = marks.some(mark => mark.holdings.some(holding => holding[3] === "spot"));
  const [lab, spot, swaps] = await Promise.all([
    needsFutures ? labQuotes() : new Map(),
    needsCarry ? okxQuotes("SPOT") : new Map(),
    needsCarry || needsFutures ? okxQuotes("SWAP") : new Map(),
  ]);
  const books = { futures: [lab, swaps], spot: [spot], perp: [swaps] };
  const needsFallback = marks.some(({ day, holdings }) => holdings.some(holding =>
    !holding[3] && !usableQuote(holding, books, Date.now(), Date.parse(day) + 86400000)));
  if (needsFallback) books.futures.push(await bitgetQuotes());
  const now = Date.now();
  for (const mark of marks) showMark(mark, books, now);
}

if (marks.length) {
  refreshMarks();
  setInterval(refreshMarks, 60000);
}
