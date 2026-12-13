# Bitcoin Cycle Radar PRO · رادار دورة البيتكوين

A fully automatic Streamlit dashboard that applies **your constitution V5.1** to live public
data. The first tab answers one question: which of your written rules is active today,
in your own priority order. The interface is dark, high-contrast and right-to-left Arabic.

If an API fails, the dashboard shows the last good value with its timestamp instead of crashing.
The same rules run in the Claude version of the radar; `tests/test_v51.py` checks that both
give identical answers on the same data.

## Tabs

| Tab | What it shows |
|---|---|
| **اليوم** (Today) | The top active rule (gates → thesis death → 24h freeze → trailing stop → exit ladder → caps → conditional tranche → monthly DCA), conditions A/B/C, this month's buy split, gates and kill switches |
| **محفظتي** (Portfolio) | Value, weights against targets and caps, next exit-ladder price, trailing stop, 22% tax estimate in NOK, and the form to enter your holdings and gates |
| **خريطة الأسعار** (Price map) | Every BTC price where one of your rules fires, highest first, with the distance from today's price |
| **مؤشرات المحترفين** (Pro indicators) | MVRV, realized price, Mayer, 200W MA, Pi cycle, volatility, trend, funding, Fed, CPI, real yields, the dollar, credit spreads, ETF flows, stablecoins, plus the valuation × weather context grid and the cycle position (information only, per Part 10) |
| **الرسوم** (Charts) | Close vs realized price with the 0.80 and 0.70 lines, price with 200D/200W averages, Fear & Greed with the 15 line, daily ETF flows |
| **المصادر** (Sources) | Freshness of every input the rules use, the methodology and the error log |

## The rules (from the constitution)

- **Capitulation signal:** 2 of 3 on the daily close.
  - A: Alternative.me Fear & Greed below 15 for 7 consecutive days.
  - B: Coin Metrics MVRV ≤ 0.80.
  - C: close 25% or more below the highest close of the last 90 days.
- **Conditional tranches:** due when the signal is on, all five gates hold, 30 days have passed since the last tranche, and the 18-month deadline from your start date has not passed.
- **Monthly DCA split:** 45/25/15/10/5. An asset 5+ points under its target takes the whole payment. The high-risk sleeve is outside that exception, because engineering rule 3 fixes its share at $8.75 a month on purpose (otherwise the first payment would always go to it, since it starts at zero).
- **Exit ladder:** 20% of the units held when 2x is first reached, at 2x, 3x and 5x of your average cost; 50% for the high-risk sleeve at 2x. Trailing stop after 3x: 35% under the peak close for BTC and ETH, 45% for the rest.
- **Thesis death:** 6 consecutive month-end MVRV readings under 0.70, stablecoin supply down more than 15% in 180 days, and net ETF outflows in each of the last 3 calendar months.
- **24h freeze:** a daily close 15% or more below the previous close.

## Run it

```bash
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt
streamlit run app.py
```

The page refreshes itself every 5 minutes (`RADAR_REFRESH_SECONDS` changes this). The
**تحديث الآن** button forces a full refetch.

### Your portfolio

Fill the form in the **محفظتي** tab and press **احفظ محفظتي**. That keeps it for the current
session. To keep it permanently, copy the `[portfolio]` text the app shows into
**App settings → Secrets** on Streamlit Cloud (or `.streamlit/secrets.toml` locally).
`.streamlit/secrets.toml.example` documents every field.

### Optional keys (Secrets)

| Key | Why |
|---|---|
| `SOSOVALUE_API_KEY` | ETF flows from SoSoValue. Without it the app reads Farside's public table |
| `COINGECKO_DEMO_API_KEY` | Higher CoinGecko rate limits (free Demo key) |
| `FRED_API_KEY` | Official FRED JSON API instead of the public CSV download |

## Architecture

```
bitcoin-cycle-radar/
├── app.py                  Streamlit page: tabs, Plotly charts, portfolio form, auto-refresh fragment
├── radar/
│   ├── config.py           TTLs, scoring bands, weights, thresholds, cycle constants
│   ├── http.py             Shared requests session: timeouts, retries on 5xx
│   ├── cache.py            Disk cache + fetch_resilient(): live → fallback → last good → unavailable
│   ├── sources.py          One fetcher + one pure parser per API
│   ├── collect.py          Provider chains, fetched in parallel
│   ├── metrics.py          Raw data → scored indicators (value, score, source, status, timestamp)
│   ├── engine.py           Axis averages → context grid, confidence, cycle phase
│   ├── feed.py             Fetched sources → daily rows for the constitution engine
│   ├── v51.py              Constitution V5.1: signals, tranches, kill switches, ladder, priority order
│   ├── ui.py               HTML/CSS components for the indicators and cycle
│   └── ui_v51.py           HTML for the Today, Portfolio and Price map tabs
├── tests/                  Offline tests, incl. parity with the Claude radar and an end-to-end app run
├── tools/build_bundle.py   Builds the single-file streamlit_app.py
├── .streamlit/config.toml  Dark theme
└── requirements.txt
```

## Data sources (no key needed)

| Input | Primary | Fallbacks | Fresh for |
|---|---|---|---|
| BTC price, ATH | CoinGecko `/coins/bitcoin` | Kraken | 90 s |
| ETH, LINK, SOL, USDT, USDC prices | CoinGecko `/coins/markets` | — | 2 min |
| Daily close + MVRV (conditions B, C, freeze, thesis) | Coin Metrics Community `PriceUSD`, `CapMVRVCur` | — | 3 h |
| Daily price history (Mayer, 200W MA, Pi cycle) | Coin Metrics Community | Yahoo, CoinGecko 365d | 6 h |
| Fear & Greed history (condition A) | Alternative.me | — | 1 h |
| US spot ETF flows | SoSoValue (key) | Farside all-data table | 3 h |
| Fed funds, CPI, 10Y, real 10Y, broad dollar, HY spread | FRED | Yahoo for DXY and 10Y | 6–24 h |
| Stablecoin supply | DefiLlama | — | 30 min |
| USD/NOK | ECB via Frankfurter | — | 6 h |
| Funding rate, open interest | OKX public API | — | 15 min |
| Block height, halving | mempool.space | blockstream.info, built-in dates | 10 min |

## Tests

```bash
pip install pytest
python -m pytest -q
```

## Known limits

- Skatteetaten uses Norges Bank exchange rates and FIFO; the NOK tax figures here use the ECB rate and your average cost, so treat them as estimates.
- Per-asset kill switches (network halts, protocol exploits, EU bans, the LINK–DTCC partnership) have no reliable data feed and stay a weekly manual check.
- The trailing-stop peak for ETH, LINK and SOL uses the stored `X_peak` or the current price; enter the peak close in Secrets if a stop is active.
- Farside may block automated requests at times; the last good ETF data is then shown as cached.

This is an educational tool that applies your written rules to public data. It is not financial advice.
