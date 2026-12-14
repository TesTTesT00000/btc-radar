"""Bitcoin Cycle Radar PRO · رادار دورة البيتكوين — single-file edition.

Upload this one file plus requirements.txt to GitHub and deploy on Streamlit Community
Cloud. The `radar` package (data layer, constitution V5.1 engine, metrics, UI) is embedded
below and loaded in memory at startup; the code is identical to the multi-file project.

Run locally:  streamlit run streamlit_app.py
"""
from __future__ import annotations

import os
import sys
import types

_APP_DIR = os.path.dirname(os.path.abspath(__file__))
_ORDER = ['config', 'http', 'cache', 'sources', 'engine', 'metrics', 'collect', 'ui', 'v51', 'feed', 'ui_v51', 'store']
_SOURCES: dict[str, str] = {}

# ======================================================================
# radar/__init__.py
# ======================================================================
_SOURCES['__init__'] = r'''"""Bitcoin Cycle Radar: data layer, metrics and decision engine (no Streamlit imports)."""
'''

# ======================================================================
# radar/config.py
# ======================================================================
_SOURCES['config'] = r'''"""Static configuration: cache lifetimes, scoring rules and cycle constants.

Every threshold the signal depends on lives here, so the rules can be read and
tuned in one place.
"""
from __future__ import annotations

import os

APP_TITLE = "رادار دورة البيتكوين PRO"
APP_SUBTITLE = "Bitcoin Cycle Radar"

# How often the open dashboard re-runs itself (seconds).
REFRESH_SECONDS = int(os.environ.get("RADAR_REFRESH_SECONDS", "120"))

HTTP_TIMEOUT = 8  # seconds per request
# On a first visit with an empty cache, the page waits at most this long before drawing.
FIRST_LOAD_WAIT = float(os.environ.get("RADAR_FIRST_LOAD_WAIT", "9"))
# Prices in the top bar refresh this often (seconds).
TICKER_SECONDS = int(os.environ.get("RADAR_TICKER_SECONDS", "30"))
USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/131.0 Safari/537.36 BitcoinCycleRadar/1.0"
)

# Last good value of every source is kept here and survives restarts.
CACHE_PATH = os.environ.get(
    "RADAR_CACHE_PATH",
    os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), ".radar_cache.json"),
)

# Seconds a stored payload counts as fresh. Inside this window no request is sent,
# which keeps every source well under its free-tier rate limit.
TTL = {
    "btc_spot": 90,
    "btc_history": 6 * 3600,
    "fng": 3600,
    "mvrv": 6 * 3600,      # BGeometrics free tier allows 8 requests/hour, 15/day
    "dxy": 1800,
    "us10y": 6 * 3600,
    "real10y": 6 * 3600,
    "fedfunds": 12 * 3600,
    "cpi": 24 * 3600,
    "stables": 1800,
    "etf": 3 * 3600,
    "chain": 600,
    "btc_daily": 3 * 3600,
    "fng_hist": 3600,
    "hy": 6 * 3600,
    "usdnok": 6 * 3600,
    "coins": 25,
    "derivs": 900,
}

# ---------------------------------------------------------------------------
# Scoring rules: (cuts, scores). A value below cuts[i] gets scores[i];
# a value at or above the last cut gets scores[-1].
# Valuation: -2 = very cheap ... +2 = very expensive.
# Weather:   -2 = strong headwind ... +2 = strong tailwind.
# ---------------------------------------------------------------------------
VALUATION_RULES = {
    "drawdown": ((-60.0, -40.0, -20.0, -5.0), (-2, -1, 0, 1, 2)),   # % below ATH
    "mayer": ((0.8, 1.0, 1.5, 2.4), (-2, -1, 0, 1, 2)),             # price / 200-day MA
    "price_200wma": ((1.0, 1.5, 2.5, 4.0), (-2, -1, 0, 1, 2)),      # price / 200-week MA
    "pi": ((0.45, 0.6, 0.8, 0.95), (-2, -1, 0, 1, 2)),              # 111-day MA / (2 x 350-day MA); 1.0 = past tops
    "fng": ((15, 30, 55, 80), (-2, -1, 0, 1, 2)),                   # Fear & Greed 0-100 (Alternative.me)
    "mvrv": ((0.8, 1.0, 2.0, 3.0), (-2, -1, 0, 1, 2)),              # market cap / realized cap
}

WEATHER_RULES = {
    "fed": ((-0.40, -0.10, 0.10, 0.40), (2, 1, 0, -1, -2)),         # fed funds change, 90d, pct points
    "cpi": ((-0.50, -0.15, 0.15, 0.50), (2, 1, 0, -1, -2)),         # CPI YoY change over 3 months, pct points
    "us10y": ((-40.0, -10.0, 10.0, 40.0), (2, 1, 0, -1, -2)),       # 10Y yield change, 60d, bps
    "real10y": ((-40.0, -10.0, 10.0, 40.0), (2, 1, 0, -1, -2)),     # 10Y TIPS yield change, 60d, bps
    "dxy": ((-3.0, -1.0, 1.0, 3.0), (2, 1, 0, -1, -2)),             # dollar index change, 60d, %
    "hy": ((3.0, 4.5, 6.0, 1e9), (1, 0, -1, -2, -2)),               # high-yield spread level, %; 4.5 stress, 6 crisis
    "stables": ((-2.0, -0.5, 0.5, 2.0), (-2, -1, 0, 1, 2)),         # stablecoin supply change, 30d, %
    "etf": ((-3.0, -1.0, 1.0, 3.0), (-2, -1, 0, 1, 2)),             # spot ETF net flow, last 30 sessions, $bn
}

# A 10-year yield above this level scores as a strong headwind whatever its trend (constitution V5.1).
Y10_STRESS = 5.25

# Weight of each metric inside its axis (default 1.0).
WEIGHTS = {"fed": 2.0, "mvrv": 2.0}

# Axis averages beyond these values pick the row / column of the matrix.
THRESHOLDS = {"cheap": -0.75, "expensive": 0.75, "tailwind": 0.75, "headwind": -0.75}

# Below this share of an axis's weight, the axis is treated as neutral.
MIN_COVERAGE = 0.5

# ---------------------------------------------------------------------------
# Cycle constants
# ---------------------------------------------------------------------------
HALVING_INTERVAL = 210_000
# Timestamps of the halving blocks, used when the block explorer is unreachable.
KNOWN_HALVINGS = {
    210_000: "2012-11-28T15:24:38+00:00",
    420_000: "2016-07-09T16:46:13+00:00",
    630_000: "2020-05-11T19:23:43+00:00",
    840_000: "2024-04-20T00:09:27+00:00",
}
# Averages of past cycles (2013-2025), from daily closes; approximate.
CYCLE_AVG = {
    "peak_to_bottom_days": 382,
    "halving_to_peak_days": 495,
    "halving_to_bottom_days": 863,
    "halving_period_days": 1460,
}


def weight_of(key: str) -> float:
    return WEIGHTS.get(key, 1.0)


def secret(name: str) -> str | None:
    """Optional API keys come from the environment (app.py copies Streamlit secrets in)."""
    value = os.environ.get(name, "").strip()
    return value or None
'''

# ======================================================================
# radar/http.py
# ======================================================================
_SOURCES['http'] = r'''"""One shared HTTP session with timeouts and limited retries on server errors.

429 (rate limited) is not retried: the cache serves the last good value instead,
which is faster than waiting out a Retry-After header.
"""
from __future__ import annotations

import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

from .config import HTTP_TIMEOUT, USER_AGENT


def _session() -> requests.Session:
    session = requests.Session()
    retry = Retry(
        total=1,
        connect=1,
        read=1,
        backoff_factor=0.4,
        status_forcelist=(500, 502, 503, 504),
        allowed_methods=frozenset({"GET"}),
        raise_on_status=False,
    )
    adapter = HTTPAdapter(max_retries=retry, pool_connections=16, pool_maxsize=16)
    session.mount("https://", adapter)
    session.mount("http://", adapter)
    session.headers.update(
        {
            "User-Agent": USER_AGENT,
            "Accept": "application/json, text/csv, text/html;q=0.9, */*;q=0.8",
            "Accept-Language": "en-US,en;q=0.9",
        }
    )
    return session


SESSION = _session()


def get(url: str, params: dict | None = None, headers: dict | None = None,
        timeout: float = HTTP_TIMEOUT) -> requests.Response:
    response = SESSION.get(url, params=params, headers=headers, timeout=timeout)
    response.raise_for_status()
    return response


def get_json(url: str, **kwargs):
    return get(url, **kwargs).json()


def get_text(url: str, **kwargs) -> str:
    return get(url, **kwargs).text
'''

# ======================================================================
# radar/cache.py
# ======================================================================
_SOURCES['cache'] = r'''"""Disk-backed last-good-value cache.

Every source goes through ``fetch_resilient``:
  1. A stored payload younger than its TTL is returned without a request (status "live").
  2. Otherwise each provider is tried in order; the first success is stored and returned ("live").
  3. If all providers fail, the last stored payload is returned with its timestamp ("cached").
  4. If nothing was ever stored, the result is "unavailable" and the dashboard keeps running.
"""
from __future__ import annotations

import json
import os
import tempfile
import threading
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, Iterable

UTC = timezone.utc
LIVE, CACHED, UNAVAILABLE = "live", "cached", "unavailable"

Provider = tuple[str, Callable[[], Any]]


@dataclass
class Fetched:
    key: str
    payload: Any
    source: str
    fetched_at: datetime | None
    status: str
    error: str | None = None

    @property
    def ok(self) -> bool:
        return self.payload is not None


class DiskCache:
    """A JSON file of {key: {payload, source, fetched_at}}; thread-safe, atomic writes."""

    def __init__(self, path: str | os.PathLike):
        self.path = Path(path)
        self._lock = threading.Lock()
        self._data: dict = self._load()

    def _load(self) -> dict:
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
            return data if isinstance(data, dict) else {}
        except (OSError, ValueError):
            return {}

    def get(self, key: str) -> dict | None:
        with self._lock:
            entry = self._data.get(key)
            return dict(entry) if entry else None

    def put(self, key: str, payload: Any, source: str, when: datetime | None = None) -> None:
        when = when or datetime.now(UTC)
        with self._lock:
            self._data[key] = {"payload": payload, "source": source, "fetched_at": when.isoformat()}
            self._flush()

    def _flush(self) -> None:
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            fd, tmp = tempfile.mkstemp(prefix=".radar_", suffix=".tmp", dir=str(self.path.parent))
        except OSError:
            return  # read-only disk: keep working from memory
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as handle:
                json.dump(self._data, handle, ensure_ascii=False)
            os.replace(tmp, self.path)
        except OSError:
            try:
                os.unlink(tmp)
            except OSError:
                pass


def _parse_time(value: Any) -> datetime | None:
    try:
        parsed = datetime.fromisoformat(str(value))
    except (TypeError, ValueError):
        return None
    return parsed if parsed.tzinfo else parsed.replace(tzinfo=UTC)


def _is_empty(payload: Any) -> bool:
    return payload is None or (hasattr(payload, "__len__") and len(payload) == 0)


def fetch_resilient(cache: DiskCache, key: str, providers: Iterable[Provider], ttl: float,
                    force: bool = False, now: datetime | None = None) -> Fetched:
    now = now or datetime.now(UTC)
    entry = cache.get(key)

    if entry and not force:
        stored_at = _parse_time(entry.get("fetched_at"))
        if stored_at and (now - stored_at).total_seconds() < ttl:
            return Fetched(key, entry["payload"], entry["source"], stored_at, LIVE)

    errors: list[str] = []
    for name, provider in providers:
        try:
            payload = provider()
            if _is_empty(payload):
                raise ValueError("empty response")
            cache.put(key, payload, name, now)
            return Fetched(key, payload, name, now, LIVE)
        except Exception as exc:  # noqa: BLE001 - any provider failure falls through to the next
            errors.append(f"{name}: {type(exc).__name__}: {str(exc)[:180]}")

    error = " | ".join(errors) or None
    if entry:
        return Fetched(key, entry["payload"], entry["source"], _parse_time(entry.get("fetched_at")), CACHED, error)
    return Fetched(key, None, "—", None, UNAVAILABLE, error)
'''

# ======================================================================
# radar/sources.py
# ======================================================================
_SOURCES['sources'] = r'''"""Fetchers for every public data source.

Each fetcher returns a small JSON-serialisable payload:
  * series  -> sorted list of [YYYY-MM-DD, float]
  * records -> dict of plain values
Each network call is separate from its parser so parsers can be unit-tested offline.
"""
from __future__ import annotations

import csv
import io
import re
from datetime import datetime, timedelta, timezone

from .config import HALVING_INTERVAL, KNOWN_HALVINGS, secret
from .http import get_json, get_text

UTC = timezone.utc
COINMETRICS = "https://community-api.coinmetrics.io/v4"


def _day(ts_seconds: float) -> str:
    return datetime.fromtimestamp(float(ts_seconds), UTC).strftime("%Y-%m-%d")


def _float(value) -> float | None:
    try:
        out = float(value)
    except (TypeError, ValueError):
        return None
    return out if out == out else None  # drop NaN


def _start(days: int) -> str:
    return (datetime.now(UTC) - timedelta(days=days)).strftime("%Y-%m-%d")


def _sorted_series(points: dict[str, float]) -> list[list]:
    return [[day, value] for day, value in sorted(points.items())]


# ---------------------------------------------------------------- BTC spot + ATH
def _coingecko_headers() -> dict:
    key = secret("COINGECKO_DEMO_API_KEY")
    return {"x-cg-demo-api-key": key} if key else {}


def coingecko_btc() -> dict:
    data = get_json(
        "https://api.coingecko.com/api/v3/coins/bitcoin",
        params={"localization": "false", "tickers": "false", "market_data": "true",
                "community_data": "false", "developer_data": "false", "sparkline": "false"},
        headers=_coingecko_headers(),
    )
    return parse_coingecko_btc(data)


def parse_coingecko_btc(data: dict) -> dict:
    md = data["market_data"]
    price = _float(md["current_price"]["usd"])
    if not price:
        raise ValueError("no USD price")
    return {
        "price": price,
        "ath": _float(md["ath"]["usd"]),
        "ath_date": str(md["ath_date"]["usd"])[:10],
        "change_24h": _float(md.get("price_change_percentage_24h")),
        "as_of": md.get("last_updated") or data.get("last_updated"),
    }


def kraken_btc() -> dict:
    return parse_kraken_ticker(get_json("https://api.kraken.com/0/public/Ticker", params={"pair": "XBTUSD"}))


def parse_kraken_ticker(data: dict) -> dict:
    if data.get("error"):
        raise ValueError("; ".join(data["error"]))
    ticker = next(iter(data["result"].values()))
    price = _float(ticker["c"][0])
    if not price:
        raise ValueError("no last trade price")
    return {"price": price, "ath": None, "ath_date": None, "change_24h": None,
            "as_of": datetime.now(UTC).isoformat()}


# ---------------------------------------------------------------- BTC daily history
def coinmetrics_price_history(days: int = 1700) -> list[list]:
    data = get_json(
        f"{COINMETRICS}/timeseries/asset-metrics",
        params={"assets": "btc", "metrics": "PriceUSD", "frequency": "1d",
                "start_time": _start(days), "page_size": 10000},
    )
    return parse_coinmetrics(data, "PriceUSD")


def parse_coinmetrics(data: dict, metric: str) -> list[list]:
    points = {}
    for row in data.get("data", []):
        value = _float(row.get(metric))
        if value is not None and row.get("time"):
            points[str(row["time"])[:10]] = value
    if not points:
        raise ValueError(f"no {metric} rows")
    return _sorted_series(points)


def yahoo_history(symbol: str, range_: str = "5y", interval: str = "1d") -> list[list]:
    data = get_json(
        f"https://query1.finance.yahoo.com/v8/finance/chart/{symbol}",
        params={"range": range_, "interval": interval, "includePrePost": "false"},
    )
    return parse_yahoo_chart(data)


def parse_yahoo_chart(data: dict) -> list[list]:
    chart = data.get("chart") or {}
    if chart.get("error"):
        raise ValueError(str(chart["error"]))
    result = chart["result"][0]
    stamps = result.get("timestamp") or []
    closes = (result.get("indicators", {}).get("quote") or [{}])[0].get("close") or []
    points = {}
    for stamp, close in zip(stamps, closes):
        value = _float(close)
        if value is not None:
            points[_day(stamp)] = value  # the latest value of a day wins
    if not points:
        raise ValueError("empty chart")
    return _sorted_series(points)


def coingecko_history_365() -> list[list]:
    data = get_json(
        "https://api.coingecko.com/api/v3/coins/bitcoin/market_chart",
        params={"vs_currency": "usd", "days": "365", "interval": "daily"},
        headers=_coingecko_headers(),
    )
    return parse_coingecko_chart(data)


def parse_coingecko_chart(data: dict) -> list[list]:
    points = {}
    for stamp_ms, price in data.get("prices", []):
        value = _float(price)
        if value is not None:
            points[_day(float(stamp_ms) / 1000)] = value
    if not points:
        raise ValueError("no prices")
    return _sorted_series(points)


# ---------------------------------------------------------------- Fear & Greed
def alternative_fng() -> dict:
    return parse_fng(get_json("https://api.alternative.me/fng/", params={"limit": 2, "format": "json"}))


def parse_fng(data: dict) -> dict:
    latest = data["data"][0]
    return {"value": int(latest["value"]), "label": str(latest.get("value_classification", "")),
            "date": _day(int(latest["timestamp"]))}


# ---------------------------------------------------------------- MVRV
def coinmetrics_mvrv() -> dict:
    data = get_json(
        f"{COINMETRICS}/timeseries/asset-metrics",
        params={"assets": "btc", "metrics": "CapMVRVCur", "frequency": "1d",
                "page_size": 7, "paging_from": "end"},
    )
    day, value = parse_coinmetrics(data, "CapMVRVCur")[-1]
    return {"value": value, "date": day}


def bgeometrics_mvrv() -> dict:
    return parse_bgeometrics_mvrv(get_json("https://bitcoin-data.com/v1/mvrv/last"))


def parse_bgeometrics_mvrv(data) -> dict:
    if isinstance(data, list):
        data = data[-1]
    value = _float(data.get("mvrv"))
    if value is None:
        raise ValueError("no mvrv field")
    day = data.get("d") or (_day(int(data["unixTs"])) if data.get("unixTs") else None)
    return {"value": value, "date": str(day)[:10] if day else None}


# ---------------------------------------------------------------- FRED (no key needed)
def fred_series(series_id: str, years: int = 3) -> list[list]:
    start = _start(365 * years)
    key = secret("FRED_API_KEY")
    if key:
        data = get_json(
            "https://api.stlouisfed.org/fred/series/observations",
            params={"series_id": series_id, "api_key": key, "file_type": "json", "observation_start": start},
        )
        rows = parse_fred_json(data)
    else:
        text = get_text("https://fred.stlouisfed.org/graph/fredgraph.csv", params={"id": series_id, "cosd": start})
        rows = parse_fred_csv(text)
    if not rows:
        raise ValueError(f"FRED {series_id}: no observations")
    return rows


def parse_fred_csv(text: str) -> list[list]:
    reader = csv.reader(io.StringIO(text))
    header = next(reader, None)
    if not header or len(header) < 2:
        raise ValueError("unexpected FRED CSV")
    points = {}
    for record in reader:
        if len(record) < 2:
            continue
        value = _float(record[1].strip()) if record[1].strip() not in ("", ".") else None
        if value is not None and re.match(r"\d{4}-\d{2}-\d{2}", record[0].strip()):
            points[record[0].strip()[:10]] = value
    return _sorted_series(points)


def parse_fred_json(data: dict) -> list[list]:
    points = {}
    for obs in data.get("observations", []):
        if obs.get("value") not in (None, "", "."):
            value = _float(obs["value"])
            if value is not None:
                points[obs["date"][:10]] = value
    return _sorted_series(points)


def treasury_10y_yahoo() -> list[list]:
    """^TNX fallback; some feeds quote it x10, so the scale is normalised to percent."""
    rows = yahoo_history("^TNX", "1y", "1d")
    values = sorted(v for _, v in rows)
    if values and values[len(values) // 2] > 20:
        rows = [[d, v / 10.0] for d, v in rows]
    return rows


# ---------------------------------------------------------------- Dollar index
def dxy_yahoo() -> list[list]:
    return yahoo_history("DX-Y.NYB", "1y", "1d")


def dollar_fred() -> list[list]:
    """Broad trade-weighted dollar (DTWEXBGS): a different index than DXY, used for its trend only."""
    return fred_series("DTWEXBGS", years=2)


# ---------------------------------------------------------------- Stablecoins
def defillama_stables() -> list[list]:
    return parse_defillama(get_json("https://stablecoins.llama.fi/stablecoincharts/all"))


def parse_defillama(data: list) -> list[list]:
    points = {}
    for row in data:
        total = row.get("totalCirculatingUSD") or {}
        value = sum(v for v in total.values() if isinstance(v, (int, float)))
        if value > 0:
            points[_day(int(row["date"]))] = float(value)
    if not points:
        raise ValueError("no stablecoin totals")
    return _sorted_series(points)[-400:]


# ---------------------------------------------------------------- Spot ETF flows
def sosovalue_etf() -> list[list]:
    key = secret("SOSOVALUE_API_KEY")
    if not key:
        raise RuntimeError("SOSOVALUE_API_KEY not set")
    data = get_json(
        "https://openapi.sosovalue.com/openapi/v1/etfs/summary-history",
        params={"symbol": "BTC", "country_code": "US", "limit": 30},
        headers={"x-soso-api-key": key},
    )
    return parse_sosovalue(data)


def parse_sosovalue(data) -> list[list]:
    if isinstance(data, dict):
        data = data.get("data") or data.get("list") or []
    points = {}
    for row in data:
        value = _float(row.get("total_net_inflow", row.get("totalNetInflow")))
        if value is not None and row.get("date"):
            points[str(row["date"])[:10]] = value
    if not points:
        raise ValueError("no ETF rows")
    return _sorted_series(points)


def farside_etf() -> list[list]:
    html = get_text("https://farside.co.uk/bitcoin-etf-flow-all-data/",
                    headers={"Accept": "text/html,application/xhtml+xml"})
    return parse_farside(html)


def _farside_number(cell) -> float | None:
    text = str(cell).strip().replace(",", "")
    if text in ("", "-", "nan", "None"):
        return 0.0 if text == "-" else None
    negative = text.startswith("(") and text.endswith(")")
    value = _float(text.strip("()"))
    if value is None:
        return None
    return -value if negative else value


def parse_farside(html: str) -> list[list]:
    """Farside lists daily flows in US$ millions with negatives in brackets."""
    import pandas as pd  # local import keeps the module light for the other sources

    tables = pd.read_html(io.StringIO(html))
    for table in tables:
        columns = [" ".join(map(str, c)) if isinstance(c, tuple) else str(c) for c in table.columns]
        total_idx = next((i for i, c in enumerate(columns) if "total" in c.lower()), None)
        if total_idx is None:
            continue
        points = {}
        for _, row in table.iterrows():
            day = pd.to_datetime(str(row.iloc[0]).strip(), format="%d %b %Y", errors="coerce")
            if pd.isna(day):
                continue
            value = _farside_number(row.iloc[total_idx])
            if value is not None:
                points[day.strftime("%Y-%m-%d")] = value * 1_000_000
        if points:
            return _sorted_series(points)[-160:]
    raise ValueError("Farside table not found")


# ---------------------------------------------------------------- Constitution V5.1 inputs
def coinmetrics_daily(days: int = 400) -> list[list]:
    """Daily close (PriceUSD) and MVRV (CapMVRVCur) from Coin Metrics: [[day, close, mvrv], ...]."""
    data = get_json(
        f"{COINMETRICS}/timeseries/asset-metrics",
        params={"assets": "btc", "metrics": "PriceUSD,CapMVRVCur", "frequency": "1d",
                "start_time": _start(days), "page_size": 10000},
    )
    return parse_coinmetrics_daily(data)


def parse_coinmetrics_daily(data: dict) -> list[list]:
    rows = {}
    for row in data.get("data", []):
        day = str(row.get("time") or "")[:10]
        close, mvrv = _float(row.get("PriceUSD")), _float(row.get("CapMVRVCur"))
        if day and close is not None:
            rows[day] = [day, close, mvrv]
    if not rows:
        raise ValueError("no Coin Metrics daily rows")
    return [rows[d] for d in sorted(rows)]


def alternative_fng_history(limit: int = 120) -> list[list]:
    return parse_fng_history(get_json("https://api.alternative.me/fng/", params={"limit": limit, "format": "json"}))


def parse_fng_history(data: dict) -> list[list]:
    points = {}
    for row in data.get("data", []):
        value = _float(row.get("value"))
        if value is not None and row.get("timestamp"):
            points[_day(int(row["timestamp"]))] = value
    if not points:
        raise ValueError("no Fear & Greed rows")
    return _sorted_series(points)


def frankfurter_usdnok(days: int = 150) -> list[list]:
    """USD to NOK reference rates from the European Central Bank, via Frankfurter."""
    data = get_json(f"https://api.frankfurter.dev/v1/{_start(days)}..", params={"from": "USD", "to": "NOK"})
    return parse_frankfurter(data)


def parse_frankfurter(data: dict) -> list[list]:
    points = {}
    rates = data.get("rates") or {}
    if "NOK" in rates and data.get("date"):  # the /latest shape
        rates = {data["date"]: rates}
    for day, row in rates.items():
        value = _float((row or {}).get("NOK"))
        if value is not None:
            points[str(day)[:10]] = value
    if not points:
        raise ValueError("no USD/NOK rates")
    return _sorted_series(points)


PORTFOLIO_COINS = ("bitcoin", "ethereum", "chainlink", "solana", "tether", "usd-coin")


def coingecko_markets(ids=PORTFOLIO_COINS) -> dict:
    data = get_json(
        "https://api.coingecko.com/api/v3/coins/markets",
        params={"vs_currency": "usd", "ids": ",".join(ids), "price_change_percentage": "24h,7d",
                "sparkline": "true"},
        headers=_coingecko_headers(),
    )
    return parse_coingecko_markets(data)


def parse_coingecko_markets(data: list) -> dict:
    out = {}
    now = datetime.now(UTC).isoformat()
    for row in data or []:
        price = _float(row.get("current_price"))
        if row.get("id") and price:
            spark = ((row.get("sparkline_in_7d") or {}).get("price") or [])[::3]
            out[row["id"]] = {"price": price, "change_24h": _float(row.get("price_change_percentage_24h")),
                              "change_7d": _float(row.get("price_change_percentage_7d_in_currency")),
                              "high_24h": _float(row.get("high_24h")), "low_24h": _float(row.get("low_24h")),
                              "mcap": _float(row.get("market_cap")),
                              "spark": [round(v, 6) for v in spark if v is not None], "as_of": now,
                              "change_basis": "24h"}
    if not out:
        raise ValueError("no coin prices")
    return out


KRAKEN_PAIRS = {"XBTUSD": "bitcoin", "ETHUSD": "ethereum", "SOLUSD": "solana", "LINKUSD": "chainlink",
                "USDTUSD": "tether", "USDCUSD": "usd-coin"}


def kraken_markets() -> dict:
    """Fallback prices from Kraken. Change is measured from today's 00:00 UTC open."""
    data = get_json("https://api.kraken.com/0/public/Ticker", params={"pair": ",".join(KRAKEN_PAIRS)})
    return parse_kraken_markets(data)


def parse_kraken_markets(data: dict) -> dict:
    if data.get("error"):
        raise ValueError("; ".join(data["error"]))
    alias = {"XXBTZUSD": "XBTUSD", "XETHZUSD": "ETHUSD", "USDTZUSD": "USDTUSD"}
    out = {}
    now = datetime.now(UTC).isoformat()
    for key, row in (data.get("result") or {}).items():
        coin = KRAKEN_PAIRS.get(alias.get(key, key))
        last, open_ = _float(row["c"][0]), _float(row.get("o"))
        if coin and last:
            out[coin] = {"price": last, "change_24h": (last / open_ - 1) * 100 if open_ else None,
                         "high_24h": _float(row["h"][1]), "low_24h": _float(row["l"][1]),
                         "spark": [], "as_of": now, "change_basis": "utc_day"}
    if not out:
        raise ValueError("no Kraken prices")
    return out


def okx_derivatives() -> dict:
    """BTC perpetual funding rate and open interest on OKX (public, no key)."""
    fund = get_json("https://www.okx.com/api/v5/public/funding-rate", params={"instId": "BTC-USDT-SWAP"})
    oi = get_json("https://www.okx.com/api/v5/public/open-interest", params={"instType": "SWAP", "instId": "BTC-USDT-SWAP"})
    return parse_okx(fund, oi)


def parse_okx(fund: dict, oi: dict) -> dict:
    f = (fund.get("data") or [{}])[0]
    o = (oi.get("data") or [{}])[0]
    rate = _float(f.get("fundingRate"))
    if rate is None:
        raise ValueError("no funding rate")
    return {"funding_pct": rate * 100, "funding_annual_pct": rate * 100 * 3 * 365,
            "oi_usd": _float(o.get("oiUsd")), "date": _day(int(o.get("ts") or f.get("fundingTime") or 0) / 1000)}


# ---------------------------------------------------------------- Chain / halving
def chain_state(base: str = "https://mempool.space/api") -> dict:
    height = int(get_text(f"{base}/blocks/tip/height").strip())
    last_halving = (height // HALVING_INTERVAL) * HALVING_INTERVAL
    halving_time = None
    try:
        block_hash = get_text(f"{base}/block-height/{last_halving}").strip()
        block = get_json(f"{base}/block/{block_hash}")
        halving_time = datetime.fromtimestamp(int(block["timestamp"]), UTC).isoformat()
    except Exception:  # noqa: BLE001 - the known-date table covers this
        halving_time = KNOWN_HALVINGS.get(last_halving)
    avg_block_seconds = 600.0
    try:
        adjustment = get_json(f"{base}/v1/difficulty-adjustment")
        avg_block_seconds = float(adjustment["timeAvg"]) / 1000.0 or 600.0
    except Exception:  # noqa: BLE001 - blockstream has no such endpoint
        pass
    return {"height": height, "last_halving_height": last_halving,
            "last_halving_time": halving_time, "avg_block_seconds": avg_block_seconds}
'''

# ======================================================================
# radar/engine.py
# ======================================================================
_SOURCES['engine'] = r'''"""Decision engine: band scores -> two axes -> 3x3 matrix -> one signal, plus the cycle phase."""
from __future__ import annotations

import math
from dataclasses import dataclass, field

from .config import CYCLE_AVG, MIN_COVERAGE, THRESHOLDS

LIVE_WEIGHT, CACHED_WEIGHT = 1.0, 0.5  # how much a stale value counts toward confidence


def band_score(value, rule) -> int | None:
    """Score a value with (cuts, scores): below cuts[i] -> scores[i], else scores[-1]."""
    if value is None:
        return None
    try:
        x = float(value)
    except (TypeError, ValueError):
        return None
    if math.isnan(x):
        return None
    cuts, scores = rule
    for cut, score in zip(cuts, scores):
        if x < cut:
            return score
    return scores[-1]


@dataclass
class Axis:
    score: float | None
    coverage: float       # share of the axis weight that has a value
    freshness: float      # like coverage, but a cached value counts half
    agreement: float      # share of non-zero weight that points the same way as the average
    used: int
    total: int


def axis(metrics, group: str) -> Axis:
    items = [m for m in metrics if m.group == group]
    total_w = sum(m.weight for m in items) or 1.0
    scored = [m for m in items if m.score is not None]
    used_w = sum(m.weight for m in scored)
    if not used_w:
        return Axis(None, 0.0, 0.0, 0.0, 0, len(items))
    avg = sum(m.score * m.weight for m in scored) / used_w
    fresh_w = sum(m.weight * (LIVE_WEIGHT if m.status == "live" else CACHED_WEIGHT) for m in scored)
    nonzero = [m for m in scored if m.score != 0]
    if not nonzero:
        agreement = 1.0
    elif abs(avg) < 1e-9:
        agreement = 0.5
    else:
        same = sum(m.weight for m in nonzero if (m.score > 0) == (avg > 0))
        agreement = same / sum(m.weight for m in nonzero)
    return Axis(avg, used_w / total_w, fresh_w / total_w, agreement, len(scored), len(items))


@dataclass(frozen=True)
class Cell:
    title_ar: str
    title_en: str
    action_ar: str
    dca_multiplier: float
    sell_pct: int
    tone: str  # go | steady | warn | stop


# Market context only. The constitution (v51.py) decides what to buy or sell; this grid
# describes the backdrop, as Part 10 of the constitution asks of the dashboard.
MATRIX: dict[tuple[str, str], Cell] = {
    ("cheap", "tailwind"): Cell("رخيص + رياح داعمة", "CHEAP · TAILWIND",
                                "السعر منخفض تاريخياً والسيولة داعمة.", 1.0, 0, "go"),
    ("cheap", "neutral"): Cell("رخيص + طقس محايد", "CHEAP · NEUTRAL",
                               "السعر منخفض تاريخياً والاقتصاد بلا اتجاه واضح.", 1.0, 0, "go"),
    ("cheap", "headwind"): Cell("رخيص + رياح معاكسة", "CHEAP · HEADWIND",
                                "السعر منخفض تاريخياً لكن الفائدة والسيولة ضاغطة، وقد يطول القاع.", 1.0, 0, "go"),
    ("fair", "tailwind"): Cell("عادل + رياح داعمة", "FAIR · TAILWIND",
                               "السعر في منتصف نطاقه والسيولة داعمة.", 1.0, 0, "steady"),
    ("fair", "neutral"): Cell("عادل + طقس محايد", "FAIR · NEUTRAL",
                              "لا إشارة قوية في أي اتجاه.", 1.0, 0, "steady"),
    ("fair", "headwind"): Cell("عادل + رياح معاكسة", "FAIR · HEADWIND",
                               "السعر في منتصف نطاقه والسيولة ضاغطة.", 1.0, 0, "warn"),
    ("expensive", "tailwind"): Cell("غالٍ + رياح داعمة", "EXPENSIVE · TAILWIND",
                                    "السعر مرتفع تاريخياً والسيولة ما زالت داعمة.", 1.0, 0, "warn"),
    ("expensive", "neutral"): Cell("غالٍ + طقس محايد", "EXPENSIVE · NEUTRAL",
                                   "السعر مرتفع تاريخياً: راجع مستويات سلم الخروج في محفظتك.", 1.0, 0, "stop"),
    ("expensive", "headwind"): Cell("غالٍ + رياح معاكسة", "EXPENSIVE · HEADWIND",
                                    "أخطر سياق تاريخياً: سعر مرتفع وسيولة ضاغطة.", 1.0, 0, "stop"),
}


@dataclass
class Signal:
    valuation: Axis
    weather: Axis
    v_key: str
    w_key: str
    cell: Cell
    confidence: int
    borderline: bool
    warnings: list[str] = field(default_factory=list)


def classify(v: float | None, w: float | None) -> tuple[str, str]:
    if v is None:
        v_key = "fair"
    elif v <= THRESHOLDS["cheap"]:
        v_key = "cheap"
    elif v >= THRESHOLDS["expensive"]:
        v_key = "expensive"
    else:
        v_key = "fair"
    if w is None:
        w_key = "neutral"
    elif w >= THRESHOLDS["tailwind"]:
        w_key = "tailwind"
    elif w <= THRESHOLDS["headwind"]:
        w_key = "headwind"
    else:
        w_key = "neutral"
    return v_key, w_key


def decide(metrics) -> Signal:
    val, wea = axis(metrics, "valuation"), axis(metrics, "weather")
    warnings: list[str] = []
    v_in = val.score if val.coverage >= MIN_COVERAGE else None
    w_in = wea.score if wea.coverage >= MIN_COVERAGE else None
    if v_in is None:
        warnings.append("بيانات التقييم غير كافية، فاعتُبر السعر «عادلاً».")
    if w_in is None:
        warnings.append("بيانات الطقس الاقتصادي غير كافية، فاعتُبر الطقس «محايداً».")
    v_key, w_key = classify(v_in, w_in)

    margins = [abs(x - t) for x, ts in ((v_in, ("cheap", "expensive")), (w_in, ("tailwind", "headwind")))
               if x is not None for t in (THRESHOLDS[k] for k in ts)]
    borderline = bool(margins) and min(margins) < 0.15
    if borderline:
        warnings.append("الإشارة قريبة من حدّ مربع مجاور، وقد تتغير مع أي تحديث صغير.")

    strength = min(1.0, 0.55 + 0.45 * min((min(margins) if margins else 0.0) / 0.75, 1.0))
    confidence = round(100 * math.sqrt(max(val.freshness, 0) * max(wea.freshness, 0))
                       * (val.agreement + wea.agreement) / 2 * strength)
    stale = [m.label for m in metrics if m.status == "cached" and m.score is not None]
    if stale:
        warnings.append("قيم مخزّنة (المصدر لم يستجب): " + "، ".join(stale) + ".")
    return Signal(val, wea, v_key, w_key, MATRIX[(v_key, w_key)], confidence, borderline, warnings)


# ------------------------------------------------------------------ cycle phase
PHASES_AR = {"accumulation": "التراكم", "markup": "الصعود", "distribution": "التوزيع", "markdown": "الهبوط"}
_PHASE_START = {"accumulation": 0.0, "markup": 0.25, "distribution": 0.5, "markdown": 0.75}


def _clamp(x: float) -> float:
    return max(0.0, min(1.0, x))


def _stage(pos: float, key: str) -> str:
    frac = (pos - _PHASE_START[key]) / 0.25
    prefix = "بداية " if frac < 0.34 else ("أواخر " if frac > 0.8 else "منتصف ")
    return prefix + PHASES_AR[key]


def cycle_phase(ctx: dict) -> dict:
    """Two independent estimates of where we are on the 4-phase curve (positions 0..1)."""
    pb, hp, hb, period = (CYCLE_AVG[k] for k in ("peak_to_bottom_days", "halving_to_peak_days",
                                                  "halving_to_bottom_days", "halving_period_days"))
    out: dict = {"price_key": None, "price_pos": None, "price_ar": "غير متاح",
                 "clock_key": None, "clock_pos": None, "clock_ar": "غير متاح"}

    dd, dsa = ctx.get("drawdown"), ctx.get("days_since_ath")
    mayer, slope, dsh = ctx.get("mayer"), ctx.get("ma200d_slope"), ctx.get("days_since_halving")
    price, ma200d = ctx.get("price"), ctx.get("ma200d")
    if None not in (dd, dsa, price, ma200d, slope):
        above = price > ma200d
        near_peak_time = dsh is not None and hp - 90 <= dsh <= hp + 150
        if dd > -20 and ((mayer or 0) >= 1.8 or near_peak_time):
            key, pos = "distribution", 0.5 + 0.25 * _clamp(dsa / 90)
        elif above and slope > 0:
            key, pos = "markup", 0.25 + 0.25 * _clamp(1 + dd / 50)
        elif not above and slope < 0:
            key, pos = "markdown", 0.75 + 0.25 * _clamp(dsa / pb)
        elif dd <= -45:
            key, pos = "accumulation", 0.25 * _clamp((ctx.get("days_since_low") or 0) / 365)
        elif slope >= 0:
            key, pos = "markup", 0.25 + 0.25 * _clamp(1 + dd / 50)
        else:
            key, pos = "markdown", 0.75 + 0.25 * _clamp(dsa / pb)
        label = _stage(pos, key)
        if key == "markdown" and dsa > pb:
            label += " (تجاوز متوسط مدة الهبوط التاريخية)"
        out.update(price_key=key, price_pos=round(pos, 3), price_ar=label)

    if dsh is not None:
        if dsh < hp - 90:
            key, pos = "markup", 0.25 + 0.25 * _clamp(dsh / (hp - 90))
        elif dsh < hp + 60:
            key, pos = "distribution", 0.5 + 0.25 * _clamp((dsh - hp + 90) / 150)
        elif dsh < hb:
            key, pos = "markdown", 0.75 + 0.25 * _clamp((dsh - hp - 60) / (hb - hp - 60))
        else:
            key, pos = "accumulation", 0.25 * _clamp((dsh - hb) / (period - hb))
        out.update(clock_key=key, clock_pos=round(pos, 3), clock_ar=_stage(pos, key))
    return out
'''

# ======================================================================
# radar/metrics.py
# ======================================================================
_SOURCES['metrics'] = r'''"""Turn fetched payloads into scored metrics and the context the UI needs."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone

import pandas as pd

from .cache import CACHED, LIVE, UNAVAILABLE, Fetched
from .config import (HALVING_INTERVAL, KNOWN_HALVINGS, VALUATION_RULES, WEATHER_RULES, Y10_STRESS,
                     weight_of)
from .engine import band_score

UTC = timezone.utc
_RANK = {LIVE: 0, CACHED: 1, UNAVAILABLE: 2}


@dataclass
class Metric:
    key: str
    label: str
    group: str               # valuation | weather | cycle
    value: float | None
    display: str
    score: int | None
    weight: float
    source: str
    status: str              # live | cached | unavailable
    data_date: str | None
    fetched_at: datetime | None
    note: str = ""
    detail: str = ""         # secondary Arabic line; numbers inside are bidi-isolated


# ------------------------------------------------------------------ helpers
def series_of(fetched: Fetched | None) -> pd.Series | None:
    if fetched is None or not fetched.payload:
        return None
    try:
        points = {pd.Timestamp(day): float(value) for day, value in fetched.payload}
    except (TypeError, ValueError):
        return None
    series = pd.Series(points, dtype="float64").sort_index()
    series = series[~series.index.duplicated(keep="last")].dropna()
    return series if len(series) else None


def value_days_ago(series: pd.Series, days: int) -> float | None:
    cutoff = series.index[-1] - pd.Timedelta(days=days)
    past = series.loc[:cutoff]
    return float(past.iloc[-1]) if len(past) else None


def meta(*fetched: Fetched | None) -> tuple[str, str, datetime | None]:
    """Worst status, joined source names and oldest fetch time of the inputs."""
    items = [f for f in fetched if f is not None]
    if not items:
        return UNAVAILABLE, "—", None
    status = max((f.status for f in items), key=lambda s: _RANK[s])
    names = []
    for f in items:
        if f.source and f.source != "—" and f.source not in names:
            names.append(f.source)
    times = [f.fetched_at for f in items if f.fetched_at]
    return status, " + ".join(names) or "—", (min(times) if times else None)


def usd(x: float | None, digits: int = 0) -> str:
    return "—" if x is None else f"${x:,.{digits}f}"


def signed(x: float | None, digits: int = 1, suffix: str = "") -> str:
    return "—" if x is None else f"{x:+.{digits}f}{suffix}"


def iso(x) -> str:
    """Wrap a number/date in Unicode first-strong isolates so it reads correctly inside Arabic text."""
    return f"\u2068{x}\u2069"


def _last_day(series: pd.Series | None) -> str | None:
    return None if series is None else series.index[-1].strftime("%Y-%m-%d")


def _metric(key, label, group, value, display, rule, fetched, data_date=None, note="", score_value=None, detail=""):
    status, source, fetched_at = meta(*fetched)
    if value is None:
        status = UNAVAILABLE
    score = band_score(score_value if score_value is not None else value, rule) if rule else None
    return Metric(key, label, group, value, display if value is not None else "—", score,
                  weight_of(key), source, status, data_date, fetched_at, note,
                  detail if value is not None else "")


# ------------------------------------------------------------------ main builder
def build_metrics(data: dict[str, Fetched], now: datetime | None = None) -> tuple[list[Metric], dict]:
    now = now or datetime.now(UTC)
    ctx: dict = {"now": now}
    out: list[Metric] = []

    spot_f, hist_f = data.get("btc_spot"), data.get("btc_history")
    spot = spot_f.payload if spot_f and spot_f.ok else None
    hist = series_of(hist_f)
    ctx["history"] = hist

    price = float(spot["price"]) if spot else (float(hist.iloc[-1]) if hist is not None else None)
    ctx["price"] = price
    ctx["change_24h"] = spot.get("change_24h") if spot else None

    # ---- ATH and drawdown (CoinGecko ATH, cross-checked with the history maximum)
    ath = ath_day = None
    if spot and spot.get("ath"):
        ath, ath_day = float(spot["ath"]), str(spot.get("ath_date") or "")[:10] or None
    if hist is not None:
        hist_max = float(hist.max())
        if ath is None or hist_max > ath:
            ath, ath_day = hist_max, hist.idxmax().strftime("%Y-%m-%d")
    if price and ath and price > ath:
        ath, ath_day = price, now.strftime("%Y-%m-%d")
    drawdown = (price / ath - 1) * 100 if price and ath else None
    days_since_ath = (now.date() - date.fromisoformat(ath_day)).days if ath_day else None
    ctx.update(ath=ath, ath_date=ath_day, drawdown=drawdown, days_since_ath=days_since_ath)

    # ---- moving averages from the daily history
    ma200d = ma200d_prev = ma200w = None
    if hist is not None and len(hist) >= 200:
        ma200d = float(hist.iloc[-200:].mean())
        if len(hist) >= 230:
            ma200d_prev = float(hist.iloc[-230:-30].mean())
    weekly = hist.resample("W-SUN").last().dropna() if hist is not None else None
    if weekly is not None and len(weekly) >= 200:
        ma200w = float(weekly.iloc[-200:].mean())
    pi = None
    if hist is not None and len(hist) >= 350:
        pi = float(hist.iloc[-111:].mean()) / (2 * float(hist.iloc[-350:].mean()))
    ma50 = float(hist.iloc[-50:].mean()) if hist is not None and len(hist) >= 50 else None
    mayer = price / ma200d if price and ma200d else None
    ratio_200w = price / ma200w if price and ma200w else None
    slope = (ma200d / ma200d_prev - 1) * 100 if ma200d and ma200d_prev else None
    days_since_low = None
    if hist is not None and len(hist) > 30:
        year = hist.loc[hist.index[-1] - pd.Timedelta(days=365):]
        days_since_low = (hist.index[-1] - year.idxmin()).days
    ctx.update(ma200d=ma200d, ma200w=ma200w, mayer=mayer, ratio_200w=ratio_200w, pi=pi, ma50=ma50,
               ma200d_slope=slope, days_since_low=days_since_low)

    hist_day = _last_day(hist)
    chg24 = ctx["change_24h"]
    out.append(_metric("price", "سعر البيتكوين · BTC Price", "cycle", price, usd(price), None,
                       [spot_f] if spot else [hist_f],
                       data_date=(str(spot.get("as_of") or "")[:10] if spot else hist_day),
                       detail=f"تغير 24 ساعة {iso(signed(chg24, 1, '%'))}" if chg24 is not None else ""))
    out.append(_metric("drawdown", "الهبوط من القمة · Drawdown from ATH", "valuation", drawdown,
                       f"{drawdown:.1f}%" if drawdown is not None else "", VALUATION_RULES["drawdown"],
                       [spot_f] if spot and spot.get("ath") else [hist_f], data_date=ath_day,
                       detail=f"القمة {iso(usd(ath))} بتاريخ {iso(ath_day)}"))
    out.append(_metric("mayer", "مضاعف ماير · Mayer Multiple", "valuation", mayer,
                       f"{mayer:.2f}" if mayer else "", VALUATION_RULES["mayer"],
                       [spot_f if spot else None, hist_f], data_date=hist_day,
                       detail=f"متوسط 200 يوم {iso(usd(ma200d))}"))
    out.append(_metric("price_200wma", "السعر ÷ متوسط 200 أسبوع · Price / 200W MA", "valuation", ratio_200w,
                       f"{ratio_200w:.2f}" if ratio_200w else "", VALUATION_RULES["price_200wma"],
                       [spot_f if spot else None, hist_f], data_date=hist_day,
                       note="" if ma200w else "يحتاج 200 أسبوع من التاريخ",
                       detail=f"متوسط 200 أسبوع {iso(usd(ma200w))}"))

    out.append(_metric("pi", "مؤشر Pi للقمة · Pi Cycle Top ratio", "valuation", pi,
                       f"{pi:.2f}" if pi else "", VALUATION_RULES["pi"], [hist_f], data_date=hist_day,
                       detail="متوسط 111 يوماً ÷ ضعف متوسط 350 يوماً؛ 1.00 = قمم الدورات السابقة"))

    fng_f = data.get("fng")
    fng = fng_f.payload if fng_f and fng_f.ok else None
    out.append(_metric("fng", "الخوف والطمع · Fear & Greed", "valuation",
                       float(fng["value"]) if fng else None, str(fng["value"]) if fng else "",
                       VALUATION_RULES["fng"], [fng_f], data_date=fng.get("date") if fng else None,
                       detail=iso(fng["label"]) if fng else ""))

    mvrv_f = data.get("mvrv")
    mvrv = mvrv_f.payload if mvrv_f and mvrv_f.ok else None
    out.append(_metric("mvrv", "MVRV · Market / Realized Cap", "valuation",
                       float(mvrv["value"]) if mvrv else None, f"{float(mvrv['value']):.2f}" if mvrv else "",
                       VALUATION_RULES["mvrv"], [mvrv_f], data_date=mvrv.get("date") if mvrv else None,
                       detail="أقل من 1 = السعر تحت متوسط تكلفة الحائزين"))

    # ---- macro weather
    fed = series_of(data.get("fedfunds"))
    fed_chg = None
    if fed is not None and (past := value_days_ago(fed, 90)) is not None:
        fed_chg = float(fed.iloc[-1]) - past
    out.append(_metric("fed", "اتجاه الفائدة · Fed Funds (Δ90d)", "weather", fed_chg,
                       f"{fed.iloc[-1]:.2f}%" if fed_chg is not None else "", WEATHER_RULES["fed"],
                       [data.get("fedfunds")], data_date=_last_day(fed),
                       detail=f"التغير خلال 90 يوماً {iso(signed(fed_chg, 2))} نقطة"))

    cpi = series_of(data.get("cpi"))
    cpi_chg = cpi_yoy = None
    if cpi is not None and len(cpi) >= 16:
        yoy = (cpi / cpi.shift(12) - 1).dropna() * 100
        if len(yoy) >= 4:
            cpi_yoy, cpi_chg = float(yoy.iloc[-1]), float(yoy.iloc[-1] - yoy.iloc[-4])
    out.append(_metric("cpi", "التضخم · CPI YoY (Δ3m)", "weather", cpi_chg,
                       f"{cpi_yoy:.1f}%" if cpi_chg is not None else "", WEATHER_RULES["cpi"],
                       [data.get("cpi")], data_date=_last_day(cpi),
                       detail=f"التغير خلال 3 أشهر {iso(signed(cpi_chg, 2))} نقطة"))

    for key, label in (("us10y", "عائد 10 سنوات · US 10Y (Δ60d)"),
                       ("real10y", "العائد الحقيقي · 10Y Real/TIPS (Δ60d)")):
        s = series_of(data.get(key))
        chg = None
        if s is not None and (past := value_days_ago(s, 60)) is not None:
            chg = (float(s.iloc[-1]) - past) * 100
        m = _metric(key, label, "weather", chg, f"{s.iloc[-1]:.2f}%" if chg is not None else "",
                    WEATHER_RULES[key], [data.get(key)], data_date=_last_day(s),
                    detail=f"التغير خلال 60 يوماً {iso(signed(chg, 0, ' bp'))}")
        if key == "us10y" and s is not None and float(s.iloc[-1]) > Y10_STRESS:
            m.score, m.note = -2, f"فوق {Y10_STRESS}%: ضغط حسب دستورك"
        out.append(m)

    dxy_f = data.get("dxy")
    dxy = series_of(dxy_f)
    dxy_chg = None
    if dxy is not None and (past := value_days_ago(dxy, 60)):
        dxy_chg = (float(dxy.iloc[-1]) / past - 1) * 100
    broad = bool(dxy_f and "DTWEXBGS" in dxy_f.source)
    out.append(_metric("dxy", "مؤشر الدولار · DXY (Δ60d)", "weather", dxy_chg,
                       f"{dxy.iloc[-1]:.2f}" if dxy_chg is not None else "", WEATHER_RULES["dxy"],
                       [dxy_f], data_date=_last_day(dxy),
                       note="بديل: مؤشر الدولار الواسع من FRED" if broad else "",
                       detail=f"التغير خلال 60 يوماً {iso(signed(dxy_chg, 1, '%'))}"))

    hy = series_of(data.get("hy"))
    hy_level = float(hy.iloc[-1]) if hy is not None else None
    out.append(_metric("hy", "فارق السندات عالية المخاطر · HY Spread", "weather", hy_level,
                       f"{hy_level:.2f}%" if hy_level is not None else "", WEATHER_RULES["hy"],
                       [data.get("hy")], data_date=_last_day(hy),
                       detail="فوق 4.5% ضغط، وفوق 6% أزمة"))

    st = series_of(data.get("stables"))
    st_chg = None
    if st is not None and (past := value_days_ago(st, 30)):
        st_chg = (float(st.iloc[-1]) / past - 1) * 100
    out.append(_metric("stables", "العملات المستقرة · Stablecoin Supply (Δ30d)", "weather", st_chg,
                       f"${st.iloc[-1] / 1e9:,.1f}B" if st_chg is not None else "", WEATHER_RULES["stables"],
                       [data.get("stables")], data_date=_last_day(st),
                       detail=f"التغير خلال 30 يوماً {iso(signed(st_chg, 2, '%'))}"))

    etf = series_of(data.get("etf"))
    etf_bn = None
    if etf is not None and len(etf) >= 3:
        etf_bn = float(etf.iloc[-30:].sum()) / 1e9
    out.append(_metric("etf", "تدفقات ETF · US Spot ETF Flows (30 sessions)", "weather", etf_bn,
                       f"{'+' if etf_bn >= 0 else '−'}${abs(etf_bn):.2f}B" if etf_bn is not None else "",
                       WEATHER_RULES["etf"], [data.get("etf")], data_date=_last_day(etf),
                       detail=f"صافي آخر {iso(min(30, len(etf)))} جلسة تداول" if etf is not None else ""))

    # ---- cycle timing (block height from the chain, ATH date from CoinGecko)
    chain_f = data.get("chain")
    chain = chain_f.payload if chain_f and chain_f.ok else None
    halving_time = height = blocks_left = eta = None
    chain_meta = [chain_f]
    if chain:
        height = int(chain["height"])
        last_h = int(chain["last_halving_height"])
        halving_time = chain.get("last_halving_time") or KNOWN_HALVINGS.get(last_h)
        blocks_left = last_h + HALVING_INTERVAL - height
        eta = now + timedelta(seconds=blocks_left * float(chain.get("avg_block_seconds") or 600))
    else:
        past_halvings = [t for t in KNOWN_HALVINGS.values() if datetime.fromisoformat(t) <= now]
        halving_time = past_halvings[-1] if past_halvings else None
        chain_meta = [Fetched("chain", "known", "جدول التنصيفات المعروفة", None, CACHED)]
    days_since_halving = (now - datetime.fromisoformat(halving_time)).days if halving_time else None
    ctx.update(height=height, blocks_to_halving=blocks_left, next_halving_eta=eta,
               last_halving_time=halving_time, days_since_halving=days_since_halving)

    out.append(_metric("days_since_ath", "أيام منذ القمة · Days since ATH", "cycle",
                       float(days_since_ath) if days_since_ath is not None else None, str(days_since_ath),
                       None, [spot_f] if spot and spot.get("ath") else [hist_f], data_date=ath_day,
                       detail=f"يوماً · متوسط الهبوط تاريخياً {iso(382)} يوماً"))
    out.append(_metric("days_since_halving", "أيام منذ التنصيف · Days since Halving", "cycle",
                       float(days_since_halving) if days_since_halving is not None else None,
                       str(days_since_halving), None, chain_meta,
                       data_date=str(halving_time)[:10] if halving_time else None,
                       detail=("يوماً" + (f" · الكتلة {iso(f'{height:,}')} · بقي {iso(f'{blocks_left:,}')} كتلة"
                                         if height else ""))))
    return out, ctx
'''

# ======================================================================
# radar/collect.py
# ======================================================================
_SOURCES['collect'] = r'''"""Fetch every source in parallel, each through its chain of fallbacks."""
from __future__ import annotations

import threading
from concurrent.futures import Future, ThreadPoolExecutor
from concurrent.futures import wait as futures_wait
from datetime import datetime

from . import sources
from .cache import CACHED, LIVE, UNAVAILABLE, UTC, DiskCache, Fetched, _parse_time, fetch_resilient
from .config import FIRST_LOAD_WAIT, TTL

# key -> ordered providers (name shown in the data table, callable)
PROVIDERS = {
    "btc_spot": [
        ("CoinGecko", sources.coingecko_btc),
        ("Kraken", sources.kraken_btc),
    ],
    "btc_history": [
        ("Coin Metrics", sources.coinmetrics_price_history),
        ("Yahoo Finance", lambda: sources.yahoo_history("BTC-USD", "5y", "1d")),
        ("CoinGecko (365d)", sources.coingecko_history_365),
    ],
    "fng": [("Alternative.me", sources.alternative_fng)],
    "mvrv": [
        ("Coin Metrics", sources.coinmetrics_mvrv),
        ("BGeometrics", sources.bgeometrics_mvrv),
    ],
    "dxy": [
        ("Yahoo Finance (DXY)", sources.dxy_yahoo),
        ("FRED (DTWEXBGS)", sources.dollar_fred),
    ],
    "us10y": [
        ("FRED (DGS10)", lambda: sources.fred_series("DGS10")),
        ("Yahoo Finance (^TNX)", sources.treasury_10y_yahoo),
    ],
    "real10y": [("FRED (DFII10)", lambda: sources.fred_series("DFII10"))],
    "fedfunds": [("FRED (DFF)", lambda: sources.fred_series("DFF"))],
    "cpi": [("FRED (CPIAUCSL)", lambda: sources.fred_series("CPIAUCSL", years=3))],
    "stables": [("DefiLlama", sources.defillama_stables)],
    "etf": [
        ("SoSoValue", sources.sosovalue_etf),
        ("Farside", sources.farside_etf),
    ],
    "btc_daily": [("Coin Metrics", sources.coinmetrics_daily)],
    "fng_hist": [("Alternative.me", sources.alternative_fng_history)],
    "hy": [("FRED (BAMLH0A0HYM2)", lambda: sources.fred_series("BAMLH0A0HYM2", years=1))],
    "usdnok": [("ECB via Frankfurter", sources.frankfurter_usdnok)],
    "coins": [("CoinGecko", sources.coingecko_markets), ("Kraken", sources.kraken_markets)],
    "derivs": [("OKX", sources.okx_derivatives)],
    "chain": [
        ("mempool.space", sources.chain_state),
        ("blockstream.info", lambda: sources.chain_state("https://blockstream.info/api")),
    ],
}


_POOL = ThreadPoolExecutor(max_workers=10, thread_name_prefix="radar-fetch")
_INFLIGHT: dict[str, Future] = {}
_LOCK = threading.Lock()


def _refresh(cache: DiskCache, key: str, force: bool) -> Future:
    """Start a fetch for `key` unless one is already running; return its future."""
    with _LOCK:
        future = _INFLIGHT.get(key)
        if future is None or future.done():
            future = _POOL.submit(fetch_resilient, cache, key, PROVIDERS[key], TTL[key], force)
            _INFLIGHT[key] = future
        return future


def collect_all(cache: DiskCache, force: bool = False, wait: float = FIRST_LOAD_WAIT,
                keys=None, now: datetime | None = None) -> dict[str, Fetched]:
    """Stale-while-revalidate: never make the reader wait for a source that has a stored value.

    - Stored and younger than its TTL: used as is.
    - Stored but older: the stored value is shown now and a refresh starts in the background;
      the next run of the page shows the new value. It counts as live up to 2x its TTL.
    - Nothing stored yet (first visit), or the refresh button: the page waits up to `wait`
      seconds; whatever is still loading then is shown as unavailable or cached.
    """
    now = now or datetime.now(UTC)
    out: dict[str, Fetched] = {}
    pending: dict[str, Future] = {}
    for key in keys or PROVIDERS:
        entry = cache.get(key)
        stored_at = _parse_time(entry.get("fetched_at")) if entry else None
        age = (now - stored_at).total_seconds() if stored_at else None
        if entry and not force and age is not None and age < TTL[key]:
            out[key] = Fetched(key, entry["payload"], entry["source"], stored_at, LIVE)
            continue
        future = _refresh(cache, key, force)
        if entry and not force:
            status = LIVE if age is not None and age < 2 * TTL[key] else CACHED
            out[key] = Fetched(key, entry["payload"], entry["source"], stored_at, status)
        else:
            pending[key] = future
    if pending:
        futures_wait(list(pending.values()), timeout=wait)
    for key, future in pending.items():
        if future.done():
            out[key] = future.result()
            continue
        entry = cache.get(key)
        if entry:
            out[key] = Fetched(key, entry["payload"], entry["source"], _parse_time(entry.get("fetched_at")),
                               CACHED, "still loading")
        else:
            out[key] = Fetched(key, None, "—", None, UNAVAILABLE, "still loading")
    return out
'''

# ======================================================================
# radar/ui.py
# ======================================================================
_SOURCES['ui'] = r'''"""HTML/CSS building blocks for the dashboard (dark, high contrast, RTL).

Everything returns one HTML string with no blank lines or leading indentation,
so Streamlit's Markdown renderer never turns it into a code block.
"""
from __future__ import annotations

import math
from datetime import datetime, timezone
from html import escape

from .config import CYCLE_AVG, REFRESH_SECONDS, THRESHOLDS, VALUATION_RULES, WEATHER_RULES, WEIGHTS

UTC = timezone.utc
V_AR = {"cheap": "رخيص", "fair": "عادل", "expensive": "غالٍ"}
W_AR = {"tailwind": "داعم", "neutral": "محايد", "headwind": "ضاغط"}

CSS = """<style>
@import url('https://fonts.googleapis.com/css2?family=IBM+Plex+Sans+Arabic:wght@400;500;600;700&family=JetBrains+Mono:wght@500;700&display=swap');
:root{--bg:#06090D;--panel:#0D131A;--panel2:#121B24;--line:#1F2B38;--ink:#F3F6F9;--muted:#9AA8B6;
--go:#2BD67B;--steady:#4DA3FF;--warn:#FFB020;--stop:#FF5A5F;--tone:var(--steady)}
.stApp{background:var(--bg)}
header[data-testid="stHeader"]{background:transparent}
[data-testid="stAppViewContainer"] .block-container{direction:rtl;text-align:right;max-width:1280px;padding-top:1.2rem;padding-bottom:3rem}
[data-testid="stMarkdownContainer"],.stButton button,[data-testid="stExpander"] summary p{font-family:'IBM Plex Sans Arabic','Noto Sans Arabic',system-ui,sans-serif}
[data-testid="stPlotlyChart"]{direction:ltr}
.stButton button{background:var(--panel2);border:1px solid var(--line);color:var(--ink);border-radius:12px;min-height:44px;font-weight:600}
.stButton button:hover{border-color:var(--steady);color:var(--ink)}
.rr{color:var(--ink)}
.rr .num{direction:ltr;unicode-bidi:isolate;font-variant-numeric:tabular-nums;white-space:nowrap}
.rr .en{font-family:'JetBrains Mono',ui-monospace,monospace;direction:ltr;unicode-bidi:isolate}
.rr-head{display:flex;justify-content:space-between;align-items:flex-end;gap:16px;flex-wrap:wrap}
.rr-h1{font-size:clamp(26px,3.4vw,38px);font-weight:700;margin:0;line-height:1.1;color:var(--ink)}
.rr-sub{color:var(--muted);font-size:14px;margin-top:6px}
.rr-health{color:var(--muted);font-size:13px;text-align:left;line-height:1.7}
.rr-health b{color:var(--ink)}
.rr-top{position:relative;border-radius:20px;padding:26px 28px;margin:14px 0 18px;background:radial-gradient(120% 140% at 100% 0%,color-mix(in srgb,var(--tone) 16%,transparent) 0%,var(--panel) 55%);border:1px solid color-mix(in srgb,var(--tone) 55%,var(--line))}
.tone-go{--tone:var(--go)}.tone-steady{--tone:var(--steady)}.tone-warn{--tone:var(--warn)}.tone-stop{--tone:var(--stop)}
.rr-eyebrow{color:var(--muted);font-size:14px}
.rr-signal{font-size:clamp(30px,4.6vw,54px);font-weight:700;line-height:1.12;color:var(--tone);margin-top:4px}
.rr-signal-en{color:var(--ink);opacity:.8;font-size:15px;margin-top:6px;text-align:right}
.rr-action{font-size:18px;line-height:1.6;margin:12px 0 0;color:var(--ink)}
.rr-kpis{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:10px;margin-top:18px}
.rr-kpi{background:var(--panel2);border:1px solid var(--line);border-radius:14px;padding:12px 14px}
.rr-kpi span{display:block;color:var(--muted);font-size:12.5px}
.rr-kpi b{display:block;font-size:24px;margin-top:2px;text-align:right}
.rr-warn{margin:14px 0 0;padding:0;list-style:none;font-size:13.5px;color:var(--warn);line-height:1.7}
.rr-card{background:var(--panel);border:1px solid var(--line);border-radius:18px;padding:20px 22px;margin-bottom:16px}
.rr-card h3{font-size:19px;margin:0 0 4px;color:var(--ink);font-weight:700}
.rr-card .cap{color:var(--muted);font-size:13px;margin:0}
.rr-sl-val{font-size:40px;font-weight:700;line-height:1;margin:14px 0 4px}
.rr-track{position:relative;height:16px;border-radius:8px;margin:22px 0 10px}
.rr-track.val{background:linear-gradient(to left,var(--go),#2A3644 50%,var(--stop))}
.rr-track.mac{background:linear-gradient(to left,var(--stop),#2A3644 50%,var(--go))}
.rr-track i.cut{position:absolute;top:-6px;bottom:-6px;width:2px;background:var(--bg);opacity:.9}
.rr-pin{position:absolute;top:50%;width:28px;height:28px;border-radius:50%;background:var(--ink);border:5px solid var(--bg);box-shadow:0 0 0 2px var(--ink),0 0 18px rgba(255,255,255,.35);transform:translate(50%,-50%)}
.rr-ticks,.rr-ends{display:flex;justify-content:space-between;font-size:12.5px;color:var(--muted)}
.rr-ends{font-size:14px;color:var(--ink);font-weight:600;margin-top:4px}
.rr-grid{display:grid;grid-template-columns:58px repeat(3,minmax(0,1fr));gap:8px;margin-top:14px}
.rr-grid .hd{color:var(--muted);font-size:13px;text-align:center;align-self:end;font-weight:600}
.rr-grid .rl{color:var(--muted);font-size:13px;writing-mode:vertical-rl;transform:rotate(180deg);text-align:center;align-self:center;justify-self:center;font-weight:600}
.rr-cell{position:relative;background:var(--panel2);border:1px solid var(--line);border-radius:14px;padding:12px 12px 30px;min-height:118px;opacity:.72}
.rr-cell b{display:block;font-size:15px;line-height:1.35;color:var(--ink)}
.rr-cell .en{display:block;font-size:10.5px;color:var(--muted);margin-top:4px}
.rr-cell .x{display:block;font-size:12.5px;color:var(--muted);margin-top:6px}
.rr-cell.on{opacity:1;border:2px solid var(--tone);background:color-mix(in srgb,var(--tone) 14%,var(--panel2));box-shadow:0 0 24px color-mix(in srgb,var(--tone) 30%,transparent)}
.rr-cell.on b{color:var(--tone)}
.rr-cell .dot{position:absolute;width:14px;height:14px;border-radius:50%;background:var(--ink);box-shadow:0 0 0 3px var(--tone);transform:translate(50%,-50%)}
.rr-wave{width:100%;height:auto;display:block;margin-top:10px}
.rr-qs{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));direction:ltr;text-align:center;font-size:12.5px;color:var(--muted);margin-top:2px}
.rr-qs b{display:block;color:var(--ink);font-size:13.5px}
.rr-legend{display:flex;flex-wrap:wrap;gap:16px;font-size:12.5px;color:var(--muted);margin-top:10px}
.rr-legend i{display:inline-block;width:12px;height:12px;border-radius:50%;margin-inline-end:6px;vertical-align:-1px;background:var(--ink)}
.rr-legend i.o{background:transparent;border:2px solid var(--warn)}
.rr-facts{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:10px;margin-top:14px}
.rr-facts div{background:var(--panel2);border:1px solid var(--line);border-radius:12px;padding:10px 12px}
.rr-facts>div>span{display:block;color:var(--muted);font-size:12px}
.rr-facts span.num{display:inline}
.rr-facts b{display:block;font-size:17px;margin-top:2px}
.rr-tablewrap{overflow-x:auto;background:var(--panel);border:1px solid var(--line);border-radius:18px;padding:8px 14px 4px;margin-top:6px}
.rr-table{width:100%;border-collapse:collapse;font-size:14px;min-width:760px}
.rr-table th{color:var(--muted);font-weight:500;font-size:12.5px;text-align:right;padding:12px 8px;border-bottom:1px solid var(--line)}
.rr-table td{padding:12px 8px;border-bottom:1px solid #16202B;vertical-align:top;color:var(--ink)}
.rr-table tr.grp td{color:var(--steady);font-weight:700;font-size:13px;padding-top:18px;border-bottom:1px solid var(--line)}
.rr-table small{display:block;color:var(--muted);font-size:11.5px;margin-top:3px}
.rr-chip{display:inline-block;min-width:40px;text-align:center;border-radius:999px;padding:3px 9px;font-weight:700;font-size:13px;direction:ltr;background:#1B2631;color:var(--ink)}
.rr-chip.good{background:color-mix(in srgb,var(--go) 22%,transparent);color:var(--go)}
.rr-chip.bad{background:color-mix(in srgb,var(--stop) 22%,transparent);color:var(--stop)}
.rr-badge{display:inline-flex;align-items:center;gap:6px;font-size:12.5px;padding:3px 10px;border-radius:999px;border:1px solid;white-space:nowrap}
.rr-badge::before{content:"";width:8px;height:8px;border-radius:50%;background:currentColor}
.rr-badge.live{color:var(--go);border-color:color-mix(in srgb,var(--go) 45%,transparent)}
.rr-badge.cached{color:var(--warn);border-color:color-mix(in srgb,var(--warn) 45%,transparent)}
.rr-badge.unavailable{color:var(--stop);border-color:color-mix(in srgb,var(--stop) 45%,transparent)}
.rr-method{line-height:1.8;font-size:14.5px;color:var(--ink)}
.rr-method code{direction:ltr;unicode-bidi:isolate}
.rr-foot{color:var(--muted);font-size:12.5px;text-align:center;margin-top:24px;line-height:1.7}
@media (max-width:640px){.rr-kpis{grid-template-columns:repeat(2,minmax(0,1fr))}.rr-kpi b{font-size:20px}.rr-tablewrap{padding:4px 12px}.rr-table{min-width:0}.rr-table thead{display:none}.rr-table tr{display:grid;grid-template-columns:minmax(0,1fr) auto;gap:4px 12px;padding:12px 0;border-bottom:1px solid #16202B}.rr-table td{border:0;padding:0}.rr-table td:nth-child(1){grid-column:1/-1;font-weight:600}.rr-table td:nth-child(2){grid-column:1;grid-row:2}.rr-table td:nth-child(3){grid-column:2;grid-row:2}.rr-table td:nth-child(4){grid-column:1;grid-row:3}.rr-table td:nth-child(5){grid-column:2;grid-row:3}.rr-table tr.grp{display:block;padding:14px 0 6px}.rr-top{padding:20px}.rr-grid{grid-template-columns:30px repeat(3,minmax(0,1fr));gap:6px}.rr-cell{padding:9px;min-height:96px}.rr-cell b{font-size:13px}.rr-cell .en{display:none}}
@media (prefers-reduced-motion:reduce){.rr *{transition:none!important;animation:none!important}}
</style>"""


# ------------------------------------------------------------------ small helpers
def _join(*parts: str) -> str:
    return "".join(p for p in parts if p)


def _usd(x) -> str:
    return "—" if x is None else f"${x:,.0f}"


def ago(when: datetime | None, now: datetime | None = None) -> str:
    if when is None:
        return "—"
    now = now or datetime.now(UTC)
    minutes = max(0, int((now - when).total_seconds() // 60))
    if minutes < 1:
        return "الآن"
    if minutes < 60:
        return f"منذ {minutes} د"
    if minutes < 48 * 60:
        return f"منذ {minutes // 60} س"
    return f"منذ {minutes // 1440} ي"


def _right_pct(v: float) -> float:
    """-2 sits at the right edge (RTL start), +2 at the left edge."""
    return (max(-2.0, min(2.0, v)) + 2.0) / 4.0 * 100.0


# ------------------------------------------------------------------ header
def _minutes_ar(seconds: int) -> str:
    m = max(1, round(seconds / 60))
    return {1: "دقيقة", 2: "دقيقتين"}.get(m, f"{m} دقائق" if m <= 10 else f"{m} دقيقة")


def title() -> str:
    return _join(
        '<div class="rr rr-head"><div>',
        '<h1 class="rr-h1">رادار دورة البيتكوين <span style="color:var(--accent,#F7931A)">PRO</span></h1>',
        '<div class="rr-sub">Bitcoin Cycle Radar PRO · دستورك V5.1</div></div></div>',
    )


def header(data: dict, now: datetime) -> str:
    """Health line: how many sources are live, and when the data was last checked."""
    counts = {"live": 0, "cached": 0, "unavailable": 0}
    for fetched in data.values():
        counts[fetched.status] = counts.get(fetched.status, 0) + 1
    return _join(
        '<div class="rr rr-health" style="text-align:right">',
        f'المصادر: <b>{counts["live"]}</b> مباشر · <b>{counts["cached"]}</b> مخزّن · <b>{counts["unavailable"]}</b> غير متاح<br>',
        f'البيانات تتحدث تلقائياً كل {_minutes_ar(REFRESH_SECONDS)} · آخر فحص <span class="num">{now.strftime("%H:%M")} UTC</span></div>',
    )


# ------------------------------------------------------------------ top signal bar
def signal_bar(sig, ctx: dict) -> str:
    cell = sig.cell
    kpis = [
        ("مضاعف الشراء الدوري", f"×{cell.dca_multiplier:g}"),
        ("جني الأرباح المقترح", f"{cell.sell_pct}%"),
        ("ثقة الإشارة", f"{sig.confidence}%"),
        ("سعر البيتكوين", _usd(ctx.get("price"))),
        ("المربع الحالي", f"{V_AR[sig.v_key]} × {W_AR[sig.w_key]}"),
    ]
    kpi_html = "".join(
        f'<div class="rr-kpi"><span>{escape(label)}</span><b class="{"num" if i < 4 else ""}">{escape(value)}</b></div>'
        for i, (label, value) in enumerate(kpis)
    )
    warn_html = ""
    if sig.warnings:
        warn_html = '<ul class="rr-warn">' + "".join(f"<li>{escape(w)}</li>" for w in sig.warnings) + "</ul>"
    return _join(
        f'<section class="rr rr-top tone-{cell.tone}">',
        '<div class="rr-eyebrow">الإشارة الآن · GENIUS SIGNAL</div>',
        f'<div class="rr-signal">{escape(cell.title_ar)}</div>',
        f'<div class="rr-signal-en en">{escape(cell.title_en)}</div>',
        f'<p class="rr-action">{escape(cell.action_ar)}</p>',
        f'<div class="rr-kpis">{kpi_html}</div>',
        warn_html,
        "</section>",
    )


# ------------------------------------------------------------------ sliders
def slider(kind: str, ax) -> str:
    if kind == "valuation":
        title, cap, cls = "السعر (التقييم) · Valuation", "من رخيص (−2) إلى غالٍ (+2)", "val"
        ends = ("رخيص (−2)", "غالٍ (+2)")
        cuts = (THRESHOLDS["cheap"], THRESHOLDS["expensive"])
    else:
        title, cap, cls = "الطقس الاقتصادي · Macro Weather", "من ضاغط (−2) إلى داعم (+2)", "mac"
        ends = ("ضاغط (−2)", "داعم (+2)")
        cuts = (THRESHOLDS["headwind"], THRESHOLDS["tailwind"])
    value = "—" if ax.score is None else f"{ax.score:+.2f}"
    pin = "" if ax.score is None else f'<i class="rr-pin" style="right:{_right_pct(ax.score):.1f}%"></i>'
    cut_html = "".join(f'<i class="cut" style="right:{_right_pct(c):.2f}%"></i>' for c in cuts)
    ticks = "".join(f'<span class="num">{t}</span>' for t in ("−2", "−1", "0", "+1", "+2"))
    return _join(
        '<div class="rr rr-card">',
        f"<h3>{title}</h3><p class=\"cap\">{cap}</p>",
        f'<div class="rr-sl-val num">{value}</div>',
        f'<div class="rr-track {cls}">{cut_html}{pin}</div>',
        f'<div class="rr-ticks">{ticks}</div>',
        f'<div class="rr-ends"><span>{ends[0]}</span><span>{ends[1]}</span></div>',
        f'<p class="cap" style="margin-top:10px">{ax.used} من {ax.total} مؤشرات متاحة · تغطية {round(ax.coverage * 100)}% · اتفاق {round(ax.agreement * 100)}%</p>',
        "</div>",
    )


# ------------------------------------------------------------------ 3x3 matrix
_V_BANDS = {"cheap": (-2.0, THRESHOLDS["cheap"]), "fair": (THRESHOLDS["cheap"], THRESHOLDS["expensive"]),
            "expensive": (THRESHOLDS["expensive"], 2.0)}
_W_BANDS = {"tailwind": (THRESHOLDS["tailwind"], 2.0), "neutral": (THRESHOLDS["headwind"], THRESHOLDS["tailwind"]),
            "headwind": (-2.0, THRESHOLDS["headwind"])}


def matrix(sig, cells: dict) -> str:
    parts = ['<div class="rr rr-card"><h3>مصفوفة القرار · Decision Matrix</h3>',
             '<p class="cap">الأعمدة: السعر. الصفوف: الطقس الاقتصادي. المربع المضيء هو موقعنا الآن.</p>',
             '<div class="rr-grid"><div></div>']
    for v_key in ("cheap", "fair", "expensive"):
        parts.append(f'<div class="hd">{V_AR[v_key]}</div>')
    for w_key in ("tailwind", "neutral", "headwind"):
        parts.append(f'<div class="rl">{W_AR[w_key]}</div>')
        for v_key in ("cheap", "fair", "expensive"):
            cell = cells[(v_key, w_key)]
            on = v_key == sig.v_key and w_key == sig.w_key
            plan = escape(cell.action_ar)
            dot = ""
            if on and sig.valuation.score is not None and sig.weather.score is not None:
                lo, hi = _V_BANDS[v_key]
                fx = (min(max(sig.valuation.score, lo), hi) - lo) / (hi - lo)
                lo, hi = _W_BANDS[w_key]
                fy = 1 - (min(max(sig.weather.score, lo), hi) - lo) / (hi - lo)
                dot = f'<i class="dot" style="right:{10 + fx * 80:.0f}%;top:{70 + fy * 20:.0f}%"></i>'
            parts.append(
                f'<div class="rr-cell{" on tone-" + cell.tone if on else ""}">'
                f"<b>{escape(cell.title_ar)}</b><span class=\"en\">{escape(cell.title_en)}</span>"
                f'<span class="x">{plan}</span>{dot}</div>'
            )
    parts.append("</div></div>")
    return "".join(parts)


# ------------------------------------------------------------------ cycle card
def _wave_y(p: float) -> float:
    lo, hi = 0.82, 0.18

    def smooth(x: float) -> float:
        return x * x * (3 - 2 * x)

    if p < 0.25:
        return lo + 0.025 * math.sin(p / 0.25 * math.pi * 3)
    if p < 0.5:
        return lo + (hi - lo) * smooth((p - 0.25) / 0.25)
    if p < 0.75:
        return hi + 0.025 * math.sin((p - 0.5) / 0.25 * math.pi * 3)
    return hi + (lo - hi) * smooth((p - 0.75) / 0.25)


def cycle_card(ctx: dict, phase: dict) -> str:
    w, h, pad = 600.0, 160.0, 14.0

    def x(p: float) -> float:
        return pad + p * (w - 2 * pad)

    def y(p: float) -> float:
        return 12 + _wave_y(p) * (h - 24)

    path = "M" + " L".join(f"{x(i / 200):.1f},{y(i / 200):.1f}" for i in range(201))
    shades = (f'<rect x="{x(0):.1f}" y="0" width="{(w - 2 * pad) / 4:.1f}" height="{h}" fill="#2BD67B" opacity=".08"/>'
              f'<rect x="{x(0.5):.1f}" y="0" width="{(w - 2 * pad) / 4:.1f}" height="{h}" fill="#FFB020" opacity=".08"/>')
    dividers = "".join(f'<line x1="{x(q):.1f}" x2="{x(q):.1f}" y1="4" y2="{h - 4}" stroke="#1F2B38" stroke-dasharray="4 4"/>'
                       for q in (0.25, 0.5, 0.75))
    marks = ""
    if phase.get("clock_pos") is not None:
        p = phase["clock_pos"]
        marks += f'<circle cx="{x(p):.1f}" cy="{y(p):.1f}" r="11" fill="none" stroke="#FFB020" stroke-width="3"/>'
    if phase.get("price_pos") is not None:
        p = phase["price_pos"]
        marks += f'<circle cx="{x(p):.1f}" cy="{y(p):.1f}" r="8" fill="#F3F6F9" stroke="#06090D" stroke-width="3"/>'
    svg = (f'<svg class="rr-wave" viewBox="0 0 {w:.0f} {h:.0f}" role="img" aria-label="منحنى دورة السوق وموقعنا الحالي">'
           f'{shades}{dividers}<path d="{path}" fill="none" stroke="#4DA3FF" stroke-width="3" stroke-linejoin="round"/>{marks}</svg>')

    eta = ctx.get("next_halving_eta")
    def n(x) -> str:
        return f'<span class="num">{escape(str(x))}</span>'

    dsa, dsh = ctx.get("days_since_ath"), ctx.get("days_since_halving")
    facts = [
        ("أيام منذ القمة", f"{n(dsa)} يوماً" if dsa is not None else "—",
         f'المتوسط التاريخي للهبوط {n(CYCLE_AVG["peak_to_bottom_days"])} يوماً'),
        ("أيام منذ التنصيف", f"{n(dsh)} يوماً" if dsh is not None else "—",
         f'القاع تاريخياً بعد نحو {n(CYCLE_AVG["halving_to_bottom_days"])} يوماً'),
        ("الكتلة الحالية", n(f'{ctx["height"]:,}') if ctx.get("height") else "—",
         f'بقي {n(format(ctx["blocks_to_halving"], ","))} كتلة' if ctx.get("blocks_to_halving") else ""),
        ("التنصيف القادم (تقدير)", n(eta.strftime("%Y-%m-%d")) if eta else "—", "من متوسط زمن الكتل الحالي"),
    ]
    facts_html = "".join(f"<div><span>{a}</span><b>{b}</b><span>{c}</span></div>" for a, b, c in facts)
    return _join(
        '<div class="rr rr-card"><h3>أين نحن في الدورة · Cycle Position</h3>',
        f'<p class="cap">حسب السعر: <b style="color:var(--ink)">{escape(phase["price_ar"])}</b> · '
        f'حسب ساعة التنصيف: <b style="color:var(--warn)">{escape(phase["clock_ar"])}</b></p>',
        svg,
        '<div class="rr-qs"><div><b>التراكم</b>قاع ممتد</div><div><b>الصعود</b>اتجاه صاعد</div>'
        '<div><b>التوزيع</b>قرب القمة</div><div><b>الهبوط</b>اتجاه هابط</div></div>',
        '<div class="rr-legend"><span><i></i>حسب السعر والمتوسطات</span><span><i class="o"></i>حسب ساعة التنصيف</span></div>',
        f'<div class="rr-facts">{facts_html}</div></div>',
    )


# ------------------------------------------------------------------ data table
_GROUP_AR = {"valuation": "التقييم (السعر)", "weather": "الطقس الاقتصادي", "cycle": "توقيت الدورة"}
_STATUS_AR = {"live": "مباشر", "cached": "مخزّن", "unavailable": "غير متاح"}


def _chip(metric) -> str:
    if metric.score is None:
        return '<span class="rr-chip">—</span>'
    good = metric.score < 0 if metric.group == "valuation" else metric.score > 0
    cls = "" if metric.score == 0 else ("good" if good else "bad")
    text = f"{metric.score:+d}" if metric.score else "0"
    return f'<span class="rr-chip {cls}">{text}</span>'


def data_table(metrics, now: datetime) -> str:
    rows = []
    for group in ("valuation", "weather", "cycle"):
        rows.append(f'<tr class="grp"><td colspan="5">{_GROUP_AR[group]}</td></tr>')
        for m in (m for m in metrics if m.group == group):
            when = "" if m.status == "unavailable" else f"<small>{ago(m.fetched_at, now)}</small>"
            weight = f" · وزن ×{m.weight:g}" if m.weight != 1 else ""
            note = f"<small>{escape(m.note)}</small>" if m.note else ""
            detail = f"<small>{escape(m.detail)}</small>" if m.detail else ""
            date_line = (f'<small>بيانات <span class="num">{escape(m.data_date)}</span>{weight}</small>'
                         if m.data_date else (f"<small>{weight[3:]}</small>" if weight else ""))
            rows.append(
                "<tr>"
                f"<td>{escape(m.label)}{note}</td>"
                f'<td><b class="num" style="font-size:15px">{escape(m.display)}</b>{detail}{date_line}</td>'
                f"<td>{_chip(m)}</td>"
                f'<td><span class="en" style="font-size:12.5px">{escape(m.source)}</span></td>'
                f'<td><span class="rr-badge {m.status}">{_STATUS_AR[m.status]}</span>{when}</td>'
                "</tr>"
            )
    return _join(
        '<div class="rr rr-tablewrap"><table class="rr-table"><thead><tr>',
        "<th>المؤشر</th><th>القيمة الحالية</th><th>الدرجة</th><th>مصدر البيانات</th><th>الحالة</th>",
        "</tr></thead><tbody>", "".join(rows), "</tbody></table></div>",
    )


# ------------------------------------------------------------------ methodology + footer
def _rule_text(rule) -> str:
    cuts, scores = rule
    parts = [f"&lt; {cuts[0]:g} → {scores[0]:+d}"]
    parts += [f"{cuts[i - 1]:g} … {cuts[i]:g} → {scores[i]:+d}" for i in range(1, len(cuts))]
    parts.append(f"≥ {cuts[-1]:g} → {scores[-1]:+d}")
    return " · ".join(parts)


def methodology() -> str:
    names = {
        "drawdown": "الهبوط من القمة (%)", "mayer": "مضاعف ماير", "price_200wma": "السعر ÷ متوسط 200 أسبوع",
        "fng": "الخوف والطمع", "mvrv": "MVRV", "fed": "تغير الفائدة خلال 90 يوماً (نقطة)",
        "cpi": "تغير التضخم السنوي خلال 3 أشهر (نقطة)", "us10y": "تغير عائد 10 سنوات خلال 60 يوماً (bp)",
        "real10y": "تغير العائد الحقيقي خلال 60 يوماً (bp)", "dxy": "تغير الدولار خلال 60 يوماً (%)",
        "stables": "تغير العملات المستقرة خلال 30 يوماً (%)", "etf": "صافي تدفقات ETF آخر 30 جلسة ($ مليار)",
        "pi": "مؤشر Pi للقمة", "hy": "فارق السندات عالية المخاطر (%)",
    }
    rules = "".join(f"<li><b>{names[k]}</b>{' (وزن ×' + format(WEIGHTS[k], 'g') + ')' if k in WEIGHTS else ''}: "
                    f'<code>{_rule_text(r)}</code></li>'
                    for k, r in {**VALUATION_RULES, **WEATHER_RULES}.items())
    return _join(
        '<div class="rr rr-method">',
        "<p>كل مؤشر يأخذ درجة من −2 إلى +2. متوسط درجات التقييم الموزون يحدد العمود "
        f"(≤ {THRESHOLDS['cheap']:g} رخيص، ≥ {THRESHOLDS['expensive']:g} غالٍ)، "
        f"ومتوسط درجات الطقس يحدد الصف (≥ {THRESHOLDS['tailwind']:g} داعم، ≤ {THRESHOLDS['headwind']:g} ضاغط). "
        "إذا غاب أكثر من نصف وزن أحد المحورين يُعتبر ذلك المحور محايداً.</p>",
        f"<ul>{rules}</ul>",
        "<p>عائد 10 سنوات فوق 5.25% يأخذ −2 مهما كان اتجاهه، كما في دستورك. هذه المصفوفة سياق للمعلومة فقط؛ "
        "القرار لقواعد دستورك في تبويب «اليوم».</p>",
        "<p>ثقة الإشارة = تغطية البيانات (القيمة المخزّنة تُحسب نصفاً) × اتفاق المؤشرات × البعد عن حدود المربعات.</p>",
        "<p>كل مصدر له سلسلة بدائل؛ وإذا فشلت كلها تُعرض آخر قيمة ناجحة مع وقتها بدلاً من التوقف.</p></div>",
    )


def footer() -> str:
    return ('<div class="rr rr-foot">أداة تعليمية تطبّق قواعد ثابتة على بيانات عامة، وليست نصيحة مالية. '
            "الأنماط التاريخية قد لا تتكرر.<br>Data: CoinGecko · Coin Metrics · Alternative.me · FRED · "
            "Yahoo Finance · DefiLlama · SoSoValue/Farside · ECB · OKX · mempool.space</div>")
'''

# ======================================================================
# radar/v51.py
# ======================================================================
_SOURCES['v51'] = r'''"""The user's constitution V5.1 as code.

Every number here comes from the constitution text. The same rules run in the
Claude version of the radar (calc.js), and tests/test_v51.py checks that both
give the same answers on the same data.
"""
from __future__ import annotations

import math
from datetime import date, datetime, timedelta, timezone

UTC = timezone.utc

PLAN = {
    "targets": {"btc": 45, "eth": 25, "link": 15, "sol": 10, "hr": 5},
    "caps": {"btc": None, "eth": 35, "link": 20, "sol": 15, "hr": 7.5},
    "stop_pct": {"btc": 35, "eth": 35, "link": 45, "sol": 45, "hr": 45},
    "ladder": (2, 3, 5), "ladder_sell_pct": 20, "hr_sell_2x_pct": 50,
    "fng_max": 15, "fng_days": 7, "mvrv_max": 0.80, "drop_pct": 25, "drop_window": 90,
    "tranche_gap_days": 30, "deadline_months": 18,
    "thesis_mvrv": 0.70, "thesis_months": 6, "thesis_stable_pct": -15, "thesis_etf_months": 3,
    "freeze_pct": 15, "tax_pct": 22, "rebalance_pts": 5, "hr_buy_at": 150,
    "monthly": 175, "tranche": 300, "tranches": 3,
    "sol_review": "2027-06-30", "hy_stress": 4.5, "hy_crisis": 6.0, "y10_stress": 5.25,
}

ASSETS = (
    {"k": "btc", "id": "bitcoin", "name": "BTC"},
    {"k": "eth", "id": "ethereum", "name": "ETH"},
    {"k": "link", "id": "chainlink", "name": "LINK"},
    {"k": "sol", "id": "solana", "name": "SOL"},
    {"k": "hr", "id": None, "name": "عالية المخاطر"},
)

PORTFOLIO_FIELDS = (
    "start_date", "monthly", "tranche", "tranches_total", "tranches_done", "last_tranche",
    "g1", "g2", "g3", "g4", "g5",
    "btc_units", "btc_cost", "btc_done", "btc_peak",
    "eth_units", "eth_cost", "eth_done", "eth_peak",
    "link_units", "link_cost", "link_done", "link_peak",
    "sol_units", "sol_cost", "sol_done", "sol_peak",
    "hr_value", "hr_cost", "hr_cash", "hr_done",
)


# ------------------------------------------------------------------ helpers
def num(v) -> float | None:
    if v is None or v == "" or isinstance(v, bool):
        return None
    try:
        out = float(v)
    except (TypeError, ValueError):
        return None
    return out if math.isfinite(out) else None


def _round(x, digits):
    if x is None or not math.isfinite(x):
        return None
    # JS Math.round: half up (towards +inf)
    f = 10 ** digits
    return math.floor(x * f + 0.5) / f


def r1(x): return _round(x, 1)
def r2(x): return _round(x, 2)
def r4(x): return _round(x, 4)
def rint(x): return None if x is None else int(math.floor(x + 0.5))


def is_day(s) -> bool:
    if not isinstance(s, str) or len(s) != 10:
        return False
    try:
        date.fromisoformat(s)
        return True
    except ValueError:
        return False


def add_days(d: str, n: int) -> str:
    return (date.fromisoformat(d) + timedelta(days=n)).isoformat()


def add_months(d: str, n: int) -> str:
    """Same as JS setUTCMonth: overflowing days roll into the next month."""
    x = date.fromisoformat(d)
    m = x.month - 1 + n
    y, m = x.year + m // 12, m % 12 + 1
    first = date(y, m, 1)
    return (first + timedelta(days=x.day - 1)).isoformat()


def boolish(v) -> bool:
    return v is True or v in ("true", "True", 1, "1", "on")


def _today(now: datetime | None) -> str:
    return (now or datetime.now(UTC)).astimezone(UTC).date().isoformat()


# ------------------------------------------------------------------ daily readings
def feed_stats(feed: list[dict], months: list[dict], now: datetime | None = None) -> dict | None:
    """Daily close, MVRV, fear streak, ETF months, macro changes: the inputs of every rule."""
    rows = []
    for r in feed:
        d = str(r.get("date") or "")[:10]
        if not is_day(d):
            continue
        rows.append({"date": d, "close": num(r.get("close")), "mvrv": num(r.get("mvrv")), "fng": num(r.get("fng")),
                     "etf": num(r.get("etf_musd")), "dff": num(r.get("dff")), "dgs10": num(r.get("dgs10")),
                     "dfii10": num(r.get("dfii10")), "hy": num(r.get("hy")), "dxy": num(r.get("dxy")),
                     "usdnok": num(r.get("usdnok"))})
    rows.sort(key=lambda r: r["date"])
    if not rows:
        return None

    def last(k):
        for r in reversed(rows):
            if r[k] is not None:
                return r
        return None

    def before(k, d):
        best = None
        for r in rows:
            if r["date"] <= d and r[k] is not None:
                best = r
        return best

    closes = [r for r in rows if r["close"] is not None]
    lc = closes[-1] if closes else None
    hi = drop = prev = day_chg = vol30 = None
    if lc:
        start = add_days(lc["date"], -PLAN["drop_window"])
        for r in closes:
            if r["date"] > start and (hi is None or r["close"] > hi["close"]):
                hi = r
        drop = (lc["close"] / hi["close"] - 1) * 100 if hi else None
        prev = closes[-2] if len(closes) > 1 else None
        day_chg = (lc["close"] / prev["close"] - 1) * 100 if prev else None
        tail = closes[-31:]
        lr = [math.log(tail[i]["close"] / tail[i - 1]["close"]) for i in range(1, len(tail))]
        if len(lr) >= 20:
            m = sum(lr) / len(lr)
            vol30 = math.sqrt(sum((x - m) ** 2 for x in lr) / (len(lr) - 1)) * math.sqrt(365) * 100
    lm = next((r for r in reversed(rows) if r["mvrv"] is not None and r["close"] is not None), None)
    rp = lm["close"] / lm["mvrv"] if lm else None

    fr = [r for r in rows if r["fng"] is not None]
    streak, streak_from = 0, None
    for i in range(len(fr) - 1, -1, -1):
        if fr[i]["fng"] >= PLAN["fng_max"]:
            break
        if i < len(fr) - 1 and (date.fromisoformat(fr[i + 1]["date"]) - date.fromisoformat(fr[i]["date"])).days != 1:
            break
        streak += 1
        streak_from = fr[i]["date"]

    er = [r for r in rows if r["etf"] is not None]
    e30 = er[-30:]
    etf30 = sum(r["etf"] for r in e30) if e30 else None
    cur_month = (lc["date"] if lc else rows[-1]["date"])[:7]
    mk = sorted({r["date"][:7] for r in er if r["date"][:7] < cur_month})
    first_etf = er[0]["date"] if er else None
    msum = [{"m": m, "sum": sum(r["etf"] for r in er if r["date"][:7] == m),
             "full": bool(first_etf and first_etf <= m + "-03")} for m in mk]
    neg_months = 0
    for x in reversed(msum):
        if not x["full"] or x["sum"] >= 0:
            break
        neg_months += 1
    last_m = msum[-3:]

    ends = []
    for m in sorted({r["date"][:7] for r in closes if r["date"][:7] < cur_month}):
        e = before("mvrv", m + "-31")
        if e and e["date"][:7] == m:
            ends.append(e["mvrv"])
    low_months = 0
    for v in reversed(ends):
        if v >= PLAN["thesis_mvrv"]:
            break
        low_months += 1

    def change(k, days):
        lr_ = last(k)
        if not lr_:
            return None, None, None
        b = before(k, add_days(lr_["date"], -days))
        return lr_[k], (lr_[k] - b[k]) if b else None, lr_["date"]

    dff, dff_ch, dff_d = change("dff", 90)
    y10, y10_ch, y10_d = change("dgs10", 60)
    ry, ry_ch, _ = change("dfii10", 60)
    hy, hy_ch, hy_d = change("hy", 30)
    dl = last("dxy")
    db = before("dxy", add_days(dl["date"], -60)) if dl else None
    nk, fl = last("usdnok"), last("fng")

    cm = []
    for m in months or []:
        key = str(m.get("month") or "")[:7]
        yoy = num(m.get("cpi_yoy"))
        if yoy is not None and len(key) == 7 and key[4] == "-":
            cm.append({"m": key, "yoy": yoy})
    cm.sort(key=lambda x: x["m"])
    cl = cm[-1] if cm else None
    c3 = None
    if cl:
        lim = add_months(cl["m"] + "-01", -3)[:7]
        older = [x for x in cm if x["m"] <= lim]
        c3 = older[-1] if older else None

    as_of = rows[-1]["date"]

    def bp(x):
        return None if x is None else rint(x * 100)

    return {
        "feed_date": as_of,
        "feed_age_days": max(0, (date.fromisoformat(_today(now)) - date.fromisoformat(as_of)).days),
        "close": r2(lc["close"]) if lc else None, "close_date": lc["date"] if lc else None,
        "prev_close": r2(prev["close"]) if prev else None, "day_change_pct": r1(day_chg),
        "hi90": r2(hi["close"]) if hi else None, "hi90_date": hi["date"] if hi else None, "drop_pct": r1(drop),
        "c_trigger_price": rint(hi["close"] * (1 - PLAN["drop_pct"] / 100)) if hi else None,
        "vol30_pct": r1(vol30),
        "mvrv": r4(lm["mvrv"]) if lm else None, "mvrv_date": lm["date"] if lm else None,
        "realized_price": rint(rp) if rp else None,
        "b_trigger_price": rint(rp * PLAN["mvrv_max"]) if rp else None,
        "thesis_price": rint(rp * PLAN["thesis_mvrv"]) if rp else None,
        "fng": fl["fng"] if fl else None, "fng_date": fl["date"] if fl else None,
        "fng_streak": streak, "fng_streak_from": streak_from,
        "etf_30_bn": r2(etf30 / 1000) if etf30 is not None else None, "etf_sessions": len(e30),
        **{f"etf_m{i + 1}": (r2(last_m[i]["sum"] / 1000) if i < len(last_m) else None) for i in range(3)},
        **{f"etf_m{i + 1}_label": (last_m[i]["m"] if i < len(last_m) else None) for i in range(3)},
        "etf_neg_months": neg_months, "mvrv_low_months": low_months,
        "dff": dff, "dff_change_bp": bp(dff_ch), "dff_date": dff_d,
        "us10y": y10, "us10y_change_bp": bp(y10_ch), "us10y_date": y10_d,
        "real10y": ry, "real10y_change_bp": bp(ry_ch),
        "hy": hy, "hy_change_bp": bp(hy_ch), "hy_date": hy_d,
        "dollar": r2(dl["dxy"]) if dl else None,
        "dollar_change_pct": r1((dl["dxy"] / db["dxy"] - 1) * 100) if dl and db else None,
        "usdnok": nk["usdnok"] if nk else None, "usdnok_date": nk["date"] if nk else None,
        "cpi_yoy": cl["yoy"] if cl else None, "cpi_month": cl["m"] if cl else None,
        "cpi_yoy_3m_ago": c3["yoy"] if c3 else None,
    }


# ------------------------------------------------------------------ portfolio
def holdings(portfolio: dict | None, prices: dict, fs: dict | None) -> list[dict]:
    """Per asset: value and weight against target and cap, next exit level, NOK tax, trailing stop."""
    p, fs = portfolio or {}, fs or {}
    nok = num(fs.get("usdnok"))
    hr_cash = num(p.get("hr_cash")) or 0
    base = []
    for a in ASSETS:
        units, cost = num(p.get(a["k"] + "_units")) or 0, num(p.get(a["k"] + "_cost")) or 0
        px = None if a["k"] == "hr" else num((prices.get(a["id"]) or {}).get("price"))
        value = (num(p.get("hr_value")) or 0) if a["k"] == "hr" else (None if px is None else units * px)
        base.append((a, units, cost, px, value))
    total = sum(b[4] or 0 for b in base) + hr_cash
    out = []
    for a, units, cost, px, value in base:
        k = a["k"]
        sleeve = (value or 0) + (hr_cash if k == "hr" else 0)
        weight = sleeve / total * 100 if total > 0 else None
        avg = None if k == "hr" else (cost / units if units > 0 and cost > 0 else None)
        if k == "hr":
            multiple = value / cost if cost > 0 and value else None
        else:
            multiple = px / avg if avg and px else None
        done = num(p.get(k + "_done")) or 0
        levels = (2,) if k == "hr" else PLAN["ladder"]
        nxt = next((L for L in levels if L > done), None)
        reached = nxt is not None and multiple is not None and multiple >= nxt
        sold_levels = len([L for L in PLAN["ladder"] if L <= done])
        base_units = num(p.get(k + "_base")) or (units / max(0.2, 1 - PLAN["ladder_sell_pct"] / 100 * sold_levels) if units > 0 else 0)
        sell_pct = PLAN["hr_sell_2x_pct"] if k == "hr" else PLAN["ladder_sell_pct"]
        if nxt is None:
            sell_units = sell_value = sell_cost = None
        elif k == "hr":
            sell_units = units * sell_pct / 100
            sell_value = (value or 0) * sell_pct / 100
            sell_cost = cost * sell_pct / 100
        else:
            sell_units = base_units * sell_pct / 100
            sell_value = sell_units * px if px else None
            sell_cost = sell_units * avg if avg else None
        gain = sell_value - sell_cost if sell_value is not None and sell_cost is not None else None
        stop_on = done >= (2 if k == "hr" else 3)
        btc_close = num(fs.get("close")) if k == "btc" else None
        peak = max(num(p.get(k + "_peak")) or 0, btc_close or 0, px or 0)
        stop = peak * (1 - PLAN["stop_pct"][k] / 100) if stop_on and peak else None
        ref = btc_close if btc_close else px
        cap = PLAN["caps"][k]

        def money_round(x):
            return None if x is None else (rint(x) if x >= 100 else r2(x))

        out.append({
            "asset": a["name"], "key": k, "units": r4(units) if units else 0, "price": money_round(px),
            "value": None if value is None else rint(value), "cash": rint(hr_cash) if k == "hr" else 0,
            "cost": rint(cost), "avg_cost": money_round(avg),
            "pnl_pct": r1((value / cost - 1) * 100) if cost > 0 and value is not None else None,
            "multiple": r2(multiple), "weight": r1(weight), "target": PLAN["targets"][k], "cap": cap,
            "gap_pts": None if weight is None else r1(weight - PLAN["targets"][k]),
            "over_cap": cap is not None and weight is not None and weight > cap,
            "ladder_done": done, "next_level": nxt,
            "next_price": money_round(nxt * avg) if nxt and avg else None,
            "next_dist_pct": r1((nxt / multiple - 1) * 100) if nxt and multiple else None,
            "level_reached": reached,
            "sell_units": None if sell_units is None else r4(sell_units),
            "sell_value": None if sell_value is None else rint(sell_value),
            "tax_nok": rint(gain * PLAN["tax_pct"] / 100 * nok) if gain is not None and gain > 0 and nok else 0,
            "stop_on": stop_on, "stop_price": None if stop is None else rint(stop),
            "stop_hit": stop is not None and ref is not None and ref < stop,
        })
    return out


def port_sum(hold: list[dict], fs: dict | None, portfolio: dict | None) -> dict:
    fs, p = fs or {}, portfolio or {}
    nok = num(fs.get("usdnok"))
    value = sum(h["value"] or 0 for h in hold)
    cash = sum(h["cash"] or 0 for h in hold)
    cost = sum(h["cost"] or 0 for h in hold)
    gain = value - cost
    pos = sum(h["value"] - h["cost"] for h in hold if h["value"] is not None and h["value"] > h["cost"])
    return {
        "has_portfolio": bool(portfolio) and cost > 0,
        "value_usd": rint(value), "cash_usd": rint(cash), "cost_usd": rint(cost), "pnl_usd": rint(gain),
        "pnl_pct": r1(gain / cost * 100) if cost > 0 else None,
        "value_nok": rint((value + cash) * nok) if nok else None, "pnl_nok": rint(gain * nok) if nok else None,
        "tax_all_nok": rint(pos * PLAN["tax_pct"] / 100 * nok) if nok else None, "usdnok": nok,
        "monthly": num(p.get("monthly")) or PLAN["monthly"],
    }


def dca_split(hold: list[dict], portfolio: dict | None) -> list[dict]:
    """Part 4: default split by target weights; an asset 5+ points under target takes the whole payment.
    The high-risk sleeve is outside that exception (engineering rule 3 fixes its share on purpose)."""
    p = portfolio or {}
    monthly = num(p.get("monthly")) or PLAN["monthly"]
    tranche = num(p.get("tranche")) or PLAN["tranche"]
    total = sum((h["value"] or 0) + (h["cash"] or 0) for h in hold)
    under = sorted((h for h in hold if total > 0 and h["key"] != "hr" and h["gap_pts"] is not None
                    and h["gap_pts"] <= -PLAN["rebalance_pts"]), key=lambda h: h["gap_pts"])
    pick = under[0] if under else None
    hr_cash = num(p.get("hr_cash")) or 0
    out = []
    for a in ASSETS:
        default = monthly * PLAN["targets"][a["k"]] / 100
        amount = (monthly if pick["key"] == a["k"] else 0) if pick else default
        note = ""
        if a["k"] == "hr":
            note = "بلغ النقد 150$: اشترِ الخانة دفعة واحدة" if hr_cash + amount >= PLAN["hr_buy_at"] else "يُحفظ نقداً بالكرونة"
        rule = ("استثناء الـ5 نقاط: الدفعة كاملة" if pick["key"] == a["k"] else "") if pick else "التوزيع الافتراضي"
        out.append({"asset": a["name"], "key": a["k"], "amount": r2(amount),
                    "tranche_amount": r2(tranche * PLAN["targets"][a["k"]] / 100), "rule": rule, "note": note})
    return out


# ------------------------------------------------------------------ the rules
TRANCHE_TEXT = {
    "complete": "اكتملت الدفعات المشروطة",
    "deadline": "انتهت مهلة 18 شهراً: الباقي يُضخ شراءً دورياً على 6 أشهر",
    "thesis": "موقوفة: موت الفرضية يلغي الشراء",
    "gates": "موقوفة: بوابة من بوابات البقاء غير محققة",
    "no_signal": "بانتظار الإشارة (شرطان من ثلاثة)",
    "wait_gap": "الإشارة قائمة، لكن لم تمر 30 يوماً على الدفعة السابقة",
    "due": "مستحقة الآن حسب قاعدتك",
}


def rules(fs: dict | None, stables: dict | None, portfolio: dict | None, hold: list[dict],
          prices: dict, now: datetime | None = None) -> dict | None:
    """Conditions A/B/C, tranches, kill switches and the freeze, then the top rule by the priority order."""
    if not fs:
        return None
    st, p = stables or {}, portfolio or None
    today = _today(now)
    a_met = fs["fng"] is not None and fs["fng"] < PLAN["fng_max"] and fs["fng_streak"] >= PLAN["fng_days"]
    b_met = fs["mvrv"] is not None and fs["mvrv"] <= PLAN["mvrv_max"]
    c_met = fs["drop_pct"] is not None and fs["drop_pct"] <= -PLAN["drop_pct"]
    count = sum((a_met, b_met, c_met))
    signal = count >= 2
    gates = [boolish(p.get(f"g{i}")) for i in range(1, 6)] if p else None
    gates_ok = all(gates) if gates is not None else None
    done = (num(p.get("tranches_done")) or 0) if p else 0
    total = (num(p.get("tranches_total")) or PLAN["tranches"]) if p else PLAN["tranches"]
    size = (num(p.get("tranche")) or PLAN["tranche"]) if p else PLAN["tranche"]
    last_t = str(p.get("last_tranche")) if p and is_day(str(p.get("last_tranche") or "")) else None
    next_ok = add_days(last_t, PLAN["tranche_gap_days"]) if last_t else today
    start = str(p.get("start_date")) if p and is_day(str(p.get("start_date") or "")) else None
    deadline = add_months(start, PLAN["deadline_months"]) if start else None
    t1 = fs["mvrv_low_months"] >= PLAN["thesis_months"]
    t2 = st.get("change_180d_pct") is not None and st["change_180d_pct"] <= PLAN["thesis_stable_pct"]
    t3 = fs["etf_neg_months"] >= PLAN["thesis_etf_months"]
    thesis = t1 and t2 and t3

    frz = None
    if (fs["day_change_pct"] is not None and fs["day_change_pct"] <= -PLAN["freeze_pct"]
            and fs["close_date"] and today <= add_days(fs["close_date"], 1)):
        frz = "BTC"
    for a in ASSETS:
        if frz or not a["id"]:
            continue
        c = prices.get(a["id"]) or {}
        if c.get("change_24h") is not None and c["change_24h"] <= -PLAN["freeze_pct"]:
            frz = a["name"]

    if done >= total:
        tranche = "complete"
    elif deadline and today > deadline:
        tranche = "deadline"
    elif thesis:
        tranche = "thesis"
    elif gates_ok is False:
        tranche = "gates"
    elif not signal:
        tranche = "no_signal"
    elif today < next_ok:
        tranche = "wait_gap"
    else:
        tranche = "due"

    reach = [h for h in hold if h["level_reached"]]
    hit = [h for h in hold if h["stop_hit"]]
    over = [h for h in hold if h["over_cap"]]
    if gates_ok is False:
        key, title, tone = "gates", "أوقف كل شراء جديد", "bad"
        text = "بوابة من بوابات البقاء غير محققة (الإيقاف الشخصي). إذا احتجت المال، يُباع بالترتيب: عالية المخاطر، ثم SOL، ثم LINK، ثم ETH، ثم BTC."
    elif thesis:
        key, title, tone = "thesis", "موت الفرضية: خروج كامل", "bad"
        text = "الشروط الثلاثة لموت الفرضية مجتمعة. قاعدتك: تصفية المحفظة على 4 دفعات أسبوعية، لا بضغطة واحدة."
    elif frz:
        key, title, tone = "freeze", "تجميد 24 ساعة", "warn"
        text = f"هبط {frz} بنسبة 15% أو أكثر في يوم. ممنوع أي بيع غير مجدول 24 ساعة، والشراء الدوري المجدول يستمر."
    elif hit:
        key, tone = "stop", "warn"
        title = "الوقف المتحرك: " + "، ".join(h["asset"] for h in hit)
        text = "أغلق السعر تحت مستوى الوقف. قاعدتك: يُباع الباقي من هذا الأصل، وتُنقل 22% من الربح المحقق إلى حساب الضرائب."
    elif reach:
        key, tone = "ladder", "warn"
        title = "مستوى خروج متدرج: " + "، ".join(f"{h['asset']} ×{h['next_level']}" for h in reach)
        text = "بلغ السعر مستوى في سلم الخروج. قاعدتك: يُباع 20% من الوحدات (50% لخانة عالية المخاطر عند 2x)، والحصيلة إلى الكرونة، و22% من الربح لحساب الضرائب."
    elif over:
        key, tone = "cap", "warn"
        title = "تجاوز سقف: " + "، ".join(h["asset"] for h in over)
        text = "في المراجعة الربعية يُباع الفائض حتى يعود الأصل لوزنه المستهدف، والحصيلة إلى BTC. هذا حدث ضريبي، فسجّله."
    elif tranche == "due":
        key, tone = "tranche", "good"
        title = f"الدفعة المشروطة رقم {done + 1:g} مستحقة"
        text = (f"تحقق {count} من 3 شروط للاستسلام. قاعدتك: دفعة بقيمة {size:g} دولار موزعة حسب الأوزان مع تفضيل "
                "الأبعد تحت وزنه، بعد التأكد من البوابات الخمس وكتابتها في سجل القرارات.")
        if gates_ok is None:
            text += " لم تُدخل بواباتك بعد في قسم محفظتي، فتأكد منها أولاً."
    elif tranche == "deadline":
        key, title, tone = "deadline", "انتهت مهلة الانتظار", "mid"
        text = "لم تتحقق الإشارة خلال 18 شهراً. قاعدتك: يُضخ المبلغ المتبقي شراءً دورياً على 6 أشهر."
    else:
        key, title, tone = "dca", "الشراء الدوري فقط", "mid"
        text = "لا قاعدة أعلى مفعّلة. الشراء الدوري يستمر في موعده بغض النظر عن السعر أو الأخبار."

    sol_days = (date.fromisoformat(PLAN["sol_review"]) - date.fromisoformat(today)).days
    b_price = f"${fs['b_trigger_price']:,}" if fs.get("b_trigger_price") else "—"
    return {
        "a_met": a_met, "b_met": b_met, "c_met": c_met, "signals": count, "signal_on": signal,
        "a_text": "لا بيانات" if fs["fng"] is None else f"القراءة {fs['fng']:g}، تحت 15 منذ {fs['fng_streak']} يوماً متتالياً",
        "b_text": "لا بيانات" if fs["mvrv"] is None else f"MVRV {fs['mvrv']:.2f}، يتحقق عند {b_price}",
        "c_text": "لا بيانات" if fs["drop_pct"] is None else f"الإغلاق أقل بـ{abs(fs['drop_pct']):.1f}% من أعلى إغلاق خلال 90 يوماً",
        "gates_ok": gates_ok, "gates_known": gates is not None, "gates_count": sum(gates) if gates is not None else None,
        "tranche_state": tranche, "tranche_text": TRANCHE_TEXT[tranche],
        "tranches_done": done, "tranches_total": total, "tranche_size": size,
        "next_tranche_date": None if done >= total else next_ok, "last_tranche": last_t,
        "start_date": start, "deadline_date": deadline,
        "thesis_1": t1, "thesis_2": t2, "thesis_3": t3, "thesis_on": thesis, "thesis_count": sum((t1, t2, t3)),
        "freeze_on": bool(frz), "freeze_asset": frz or "",
        "action_key": key, "action_title": title, "action_text": text, "tone": tone,
        "sol_review_days": sol_days, "as_of": fs["close_date"],
    }


def levels(btc: dict, fs: dict | None, hold: list[dict]) -> list[dict]:
    """Every BTC price where one of the rules (or a key indicator) changes, highest first."""
    fs = fs or {}
    b = next((h for h in hold if h["key"] == "btc"), {})
    now = btc.get("price") or fs.get("close")
    if not now:
        return []
    avg = b.get("avg_cost")
    items = [
        ("now", "السعر الآن", now, "now"),
        ("l5", "سلم الخروج 5x من متوسط تكلفتك", avg * 5 if avg else None, "sell"),
        ("l3", "سلم الخروج 3x (استرداد رأس المال كاملاً)", avg * 3 if avg else None, "sell"),
        ("l2", "سلم الخروج 2x", avg * 2 if avg else None, "sell"),
        ("stop", "الوقف المتحرك", b.get("stop_price"), "sell"),
        ("cost", "متوسط تكلفتك", avg, "info"),
        ("hi90", "أعلى إغلاق خلال 90 يوماً", fs.get("hi90"), "info"),
        ("ma200", "متوسط 200 يوم", btc.get("ma200"), "info"),
        ("rp", "السعر المحقق (MVRV = 1)", fs.get("realized_price"), "info"),
        ("c", "الشرط ج: هبوط 25% من قمة 90 يوماً", fs.get("c_trigger_price"), "buy"),
        ("b", "الشرط ب: MVRV = 0.80", fs.get("b_trigger_price"), "buy"),
        ("ma200w", "متوسط 200 أسبوع", btc.get("ma200w"), "info"),
        ("thesis", "خط موت الفرضية (0.70 × السعر المحقق)", fs.get("thesis_price"), "kill"),
    ]
    out = [{"key": k, "label": label, "kind": kind, "price": rint(price),
            "dist_pct": 0 if k == "now" else r1((price / now - 1) * 100), "above": price > now}
           for k, label, price, kind in items if price is not None and math.isfinite(price) and price > 0]
    out.sort(key=lambda x: (-x["price"], 0 if x["key"] == "now" else 1))
    return out


def evaluate(feed, months, stables, portfolio, prices, btc, now=None) -> dict:
    """Run everything once; the UI reads this dict."""
    fs = feed_stats(feed, months, now)
    hold = holdings(portfolio, prices, fs)
    return {
        "feed": fs, "holdings": hold, "summary": port_sum(hold, fs, portfolio),
        "dca": dca_split(hold, portfolio), "rules": rules(fs, stables, portfolio, hold, prices, now),
        "levels": levels(btc, fs, hold),
    }
'''

# ======================================================================
# radar/feed.py
# ======================================================================
_SOURCES['feed'] = r'''"""Turn the fetched sources into the daily rows the constitution engine (v51.py) reads.

The Claude version of the radar stores the same rows in its database; here they are
rebuilt from live sources on every refresh.
"""
from __future__ import annotations

from datetime import date, timedelta

from .cache import Fetched


def _payload(data: dict, key: str):
    fetched: Fetched | None = data.get(key)
    return fetched.payload if fetched is not None and fetched.ok and fetched.payload else None


def daily_rows(data: dict) -> list[dict]:
    rows: dict[str, dict] = {}

    def put(day: str, field: str, value):
        if value is None:
            return
        rows.setdefault(day, {"date": day})[field] = value

    for day, close, mvrv in _payload(data, "btc_daily") or []:
        put(day, "close", close)
        put(day, "mvrv", mvrv)
    for day, value in _payload(data, "fng_hist") or []:
        put(day, "fng", value)
    for day, usd in _payload(data, "etf") or []:
        put(day, "etf_musd", round(float(usd) / 1e6, 1))
    for key, field in (("fedfunds", "dff"), ("us10y", "dgs10"), ("real10y", "dfii10"), ("hy", "hy"),
                       ("dxy", "dxy"), ("usdnok", "usdnok")):
        for day, value in _payload(data, key) or []:
            put(day, field, value)
    return [rows[d] for d in sorted(rows)]


def cpi_months(data: dict) -> list[dict]:
    series = {day[:7]: float(v) for day, v in (_payload(data, "cpi") or [])}
    out = []
    for month in sorted(series):
        y, m = month.split("-")
        prev = f"{int(y) - 1}-{m}"
        row = {"month": month, "cpi": series[month]}
        if prev in series:
            row["cpi_yoy"] = round((series[month] / series[prev] - 1) * 100, 2)
        out.append(row)
    return out


def stablecoins(data: dict) -> dict:
    """Total stablecoin supply (DefiLlama) now and its change over 30 and 180 days."""
    series = _payload(data, "stables") or []
    if not series:
        return {}
    last_day, last_value = series[-1]

    def at(days):
        cutoff = (date.fromisoformat(last_day) - timedelta(days=days)).isoformat()
        older = [v for d, v in series if d <= cutoff]
        return older[-1] if older else None

    def pct(days):
        then = at(days)
        return round((last_value / then - 1) * 100, 1) if then else None

    return {"supply_bn": round(last_value / 1e9, 1), "change_30d_pct": pct(30), "change_180d_pct": pct(180),
            "date": last_day}


def prices(data: dict) -> dict:
    coins = dict(_payload(data, "coins") or {})
    spot = _payload(data, "btc_spot")
    if spot and "bitcoin" not in coins:
        coins["bitcoin"] = {"price": spot.get("price"), "change_24h": spot.get("change_24h")}
    return coins
'''

# ======================================================================
# radar/ui_v51.py
# ======================================================================
_SOURCES['ui_v51'] = r'''"""HTML blocks for the constitution V5.1 tabs: today's rule, kill switches, buys, portfolio, price map.

Same rules as v51.py; every block returns one HTML string without blank lines.
"""
from __future__ import annotations

import re
from html import escape

CSS = """<style>
:root{--bg:#05080C;--panel:#0C121A;--panel2:#111A24;--line:#1C2836;--ink:#EEF3F8;--muted:#93A3B5;
--accent:#F7931A;--accent2:#FFC15E;--go:#22D3A0;--steady:#5AA9FF;--warn:#FFB020;--stop:#FF5D6C}
.stApp{background:radial-gradient(1200px 600px at 100% -10%,rgba(247,147,26,.07),transparent 60%),var(--bg)}
[data-testid="stAppViewContainer"] .block-container{padding-top:.8rem;max-width:1180px}
/* tabs: a segmented bar that scrolls sideways on a phone */
[data-testid="stTabs"] [data-baseweb="tab-list"]{gap:4px;padding:5px;background:var(--panel);border:1px solid var(--line);border-radius:16px;overflow-x:auto;scrollbar-width:none;position:sticky;top:0;z-index:5}
[data-testid="stTabs"] [data-baseweb="tab-list"]::-webkit-scrollbar{display:none}
[data-testid="stTabs"] [data-baseweb="tab"]{height:42px;padding:0 16px;border-radius:12px;background:transparent;color:var(--muted);white-space:nowrap;transition:background .15s,color .15s}
[data-testid="stTabs"] [data-baseweb="tab"] p{font-family:'IBM Plex Sans Arabic',sans-serif;font-weight:600;font-size:14.5px}
[data-testid="stTabs"] [data-baseweb="tab"]:hover{color:var(--ink);background:var(--panel2)}
[data-testid="stTabs"] [data-baseweb="tab"][aria-selected="true"]{background:linear-gradient(135deg,var(--accent),var(--accent2));color:#1B1104;box-shadow:0 4px 18px rgba(247,147,26,.28)}
[data-testid="stTabs"] [data-baseweb="tab"][aria-selected="true"] p{color:#1B1104}
[data-testid="stTabs"] [data-baseweb="tab-highlight"],[data-testid="stTabs"] [data-baseweb="tab-border"]{display:none}
/* buttons */
.stButton button,[data-testid="stFormSubmitButton"] button{background:linear-gradient(135deg,var(--accent),var(--accent2));color:#1B1104;border:0;border-radius:12px;min-height:46px;font-weight:700;padding:0 20px;box-shadow:0 6px 22px rgba(247,147,26,.22);transition:transform .1s,box-shadow .15s}
.stButton button p,[data-testid="stFormSubmitButton"] button p{color:#1B1104;font-weight:700}
.stButton button:hover,[data-testid="stFormSubmitButton"] button:hover{color:#1B1104;box-shadow:0 8px 28px rgba(247,147,26,.38)}
.stButton button:active,[data-testid="stFormSubmitButton"] button:active{transform:scale(.98)}
.st-key-refresh button{background:var(--panel2);color:var(--ink);border:1px solid var(--line);box-shadow:none}
.st-key-refresh button p{color:var(--ink)}
.st-key-clear_portfolio button{background:transparent;color:var(--stop);border:1px solid color-mix(in srgb,var(--stop) 55%,transparent);box-shadow:none}
.st-key-clear_portfolio button p{color:var(--stop)}
/* expanders, inputs, checkboxes */
[data-testid="stExpander"] details{background:var(--panel);border:1px solid var(--line);border-radius:16px}
[data-testid="stExpander"] summary{padding:14px 16px}
[data-testid="stExpander"] summary p{font-weight:700;color:var(--ink)}
[data-baseweb="input"],[data-baseweb="base-input"],[data-baseweb="select"]>div{background:var(--panel2)!important;border-color:var(--line)!important;border-radius:10px!important}
[data-testid="stCheckbox"] label p{color:var(--ink)}
[data-testid="stCheckbox"] [role="checkbox"][aria-checked="true"]>div,[data-testid="stCheckbox"] input:checked+div{background:var(--accent)!important;border-color:var(--accent)!important}
[data-testid="stPlotlyChart"]{background:var(--panel);border:1px solid var(--line);border-radius:18px;padding:6px 4px;margin-bottom:14px;touch-action:pan-y}
/* price bar */
.rr-tick{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:10px;margin:6px 0 12px}
.rr-coin{position:relative;overflow:hidden;background:linear-gradient(160deg,var(--panel2),var(--panel));border:1px solid var(--line);border-radius:16px;padding:12px 14px 8px}
.rr-coin .top{display:flex;justify-content:space-between;align-items:center;gap:6px}
.rr-coin .sym{display:inline-flex;align-items:center;gap:7px;font-weight:700;font-size:14px;direction:ltr}
.rr-coin .sym i{display:inline-grid;place-items:center;width:24px;height:24px;border-radius:50%;font-style:normal;font-size:12px;color:#0B0F14;background:var(--c)}
.rr-coin .px{font-size:clamp(19px,2.6vw,26px);font-weight:700;margin-top:6px;direction:ltr;text-align:left;font-variant-numeric:tabular-nums;letter-spacing:-.3px}
.rr-coin .chg{font-size:12.5px;font-weight:700;border-radius:999px;padding:2px 8px;direction:ltr;white-space:nowrap}
.rr-coin .chg.up{color:var(--go);background:color-mix(in srgb,var(--go) 16%,transparent)}
.rr-coin .chg.dn{color:var(--stop);background:color-mix(in srgb,var(--stop) 16%,transparent)}
.rr-coin svg{display:block;width:100%;height:34px;margin-top:4px}
.rr-coin .rng{display:flex;justify-content:space-between;font-size:10.5px;color:var(--muted);direction:ltr;margin-top:2px}
.rr-tick-note{color:var(--muted);font-size:11.5px;margin:-4px 2px 10px;display:flex;justify-content:space-between;gap:8px;flex-wrap:wrap}
.rr-live{display:inline-flex;align-items:center;gap:6px}
.rr-live::before{content:"";width:7px;height:7px;border-radius:50%;background:var(--go);box-shadow:0 0 0 0 rgba(34,211,160,.6);animation:rrpulse 2s infinite}
@keyframes rrpulse{0%{box-shadow:0 0 0 0 rgba(34,211,160,.55)}70%{box-shadow:0 0 0 8px rgba(34,211,160,0)}100%{box-shadow:0 0 0 0 rgba(34,211,160,0)}}
/* condition tiles */
.rr-tiles{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:10px;margin-top:12px}
.rr-tile{background:var(--panel2);border:1px solid var(--line);border-radius:14px;padding:12px;display:grid;gap:6px;align-content:start}
.rr-tile.met{border-color:color-mix(in srgb,var(--go) 60%,var(--line));background:linear-gradient(160deg,color-mix(in srgb,var(--go) 12%,var(--panel2)),var(--panel2))}
.rr-tile .k{display:flex;justify-content:space-between;align-items:center;gap:6px}
.rr-tile .k b{font-size:15px}
.rr-tile .ic{display:inline-grid;place-items:center;width:26px;height:26px;border-radius:50%;font-weight:800;font-size:14px;background:#1B2631;color:var(--muted)}
.rr-tile.met .ic{background:var(--go);color:#04140E}
.rr-tile small{color:var(--muted);font-size:12.5px;line-height:1.55}
.rr-tile .v{font-size:22px;font-weight:700;direction:ltr;text-align:right;white-space:nowrap}
@media (max-width:760px){.rr-tick{grid-template-columns:repeat(2,minmax(0,1fr))}.rr-tiles{grid-template-columns:minmax(0,1fr)}}
.rr-tone-good{--tone:var(--go)}.rr-tone-mid{--tone:var(--steady)}.rr-tone-warn{--tone:var(--warn)}.rr-tone-bad{--tone:var(--stop)}
.rr-rule{position:relative;border-radius:20px;padding:24px 26px;margin:10px 0 16px;background:radial-gradient(120% 140% at 100% 0%,color-mix(in srgb,var(--tone) 16%,transparent) 0%,var(--panel) 55%);border:1px solid color-mix(in srgb,var(--tone) 55%,var(--line))}
.rr-rule .t{font-size:clamp(26px,4.2vw,44px);font-weight:700;line-height:1.15;color:var(--tone);margin-top:4px}
.rr-rule p.x{font-size:16.5px;line-height:1.75;margin:10px 0 0;color:var(--ink)}
.rr-two{display:grid;grid-template-columns:repeat(auto-fit,minmax(300px,1fr));gap:14px}
.rr-cond{display:grid;gap:12px;margin-top:10px}
.rr-cond>div{display:grid;grid-template-columns:minmax(0,1fr) auto;gap:4px 10px;align-items:start;padding-bottom:12px;border-bottom:1px solid var(--line)}
.rr-cond>div:last-child{border:0;padding:0}
.rr-cond small{grid-column:1/-1;color:var(--muted);font-size:13px}
.rr-yes{display:inline-block;border-radius:999px;padding:3px 12px;font-size:13px;font-weight:700;white-space:nowrap}
.rr-yes.on{background:color-mix(in srgb,var(--go) 22%,transparent);color:var(--go)}
.rr-yes.bad{background:color-mix(in srgb,var(--stop) 22%,transparent);color:var(--stop)}
.rr-yes.off{background:#1B2631;color:var(--muted)}
.rr-sw{display:grid;grid-template-columns:repeat(auto-fit,minmax(250px,1fr));gap:12px;margin-top:10px}
.rr-sw>div{background:var(--panel2);border:1px solid var(--line);border-radius:14px;padding:14px;display:grid;gap:8px;align-content:start}
.rr-sw .h{display:flex;justify-content:space-between;align-items:center;gap:8px}
.rr-sw small{color:var(--muted);font-size:12.5px;line-height:1.6}
.rr-sub{display:flex;justify-content:space-between;gap:8px;font-size:13px;align-items:center}
.rr-t2{width:100%;border-collapse:collapse;font-size:14px}
.rr-t2 th{color:var(--muted);font-weight:500;font-size:12.5px;text-align:right;padding:10px 6px;border-bottom:1px solid var(--line)}
.rr-t2 td{padding:10px 6px;border-bottom:1px solid #16202B;vertical-align:top}
.rr-t2 td small{display:block;color:var(--muted);font-size:11.5px;margin-top:2px}
.rr-t2 td.warn{box-shadow:inset 0 -3px 0 var(--warn)}.rr-t2 td.bad{box-shadow:inset 0 -3px 0 var(--stop)}
.rr-kpi b span.num{display:inline;color:inherit;font-size:inherit}
.rr-t2 td small .num{display:inline}
.rr-lv{list-style:none;margin:10px 0 0;padding:0}
.rr-lv li{display:grid;grid-template-columns:104px minmax(0,1fr) 70px;gap:10px;align-items:center;padding:10px 12px;border-bottom:1px solid #16202B;border-inline-start:4px solid transparent}
.rr-lv li.sell{border-inline-start-color:var(--warn)}.rr-lv li.buy{border-inline-start-color:var(--go)}.rr-lv li.kill{border-inline-start-color:var(--stop)}
.rr-lv li.now{background:var(--panel2);border:2px solid var(--ink);border-radius:12px;font-weight:700}
.rr-lv li span:last-child{text-align:left;color:var(--muted)}
@media (max-width:640px){.rr-rule{padding:18px}.rr-t2{font-size:13px}.rr-t2 td,.rr-t2 th{padding:8px 3px}.rr-lv li{grid-template-columns:88px minmax(0,1fr) 58px;padding:9px 6px}}
</style>"""


def _usd(x) -> str:
    if x is None:
        return "—"
    body = f"${abs(x):,.0f}" if abs(x) >= 100 else f"${abs(x):,.2f}"
    return ("−" if x < 0 else "") + body


def _n(text) -> str:
    return f'<span class="num">{escape(str(text))}</span>'


def _pct(x, signed=True, d=1) -> str:
    if x is None:
        return "—"
    return f"{x:+.{d}f}%" if signed else f"{x:.{d}f}%"


def _yes(value, yes="متحقق", no="غير متحقق", bad=False) -> str:
    if value is None:
        return '<span class="rr-yes off">غير معروف</span>'
    cls = ("bad" if bad else "on") if value else "off"
    return f'<span class="rr-yes {cls}">{yes if value else no}</span>'


_NUM_RE = re.compile(r"(\$[\d,]+(?:\.\d+)?|[+\-−]?\d+(?:\.\d+)?%)")


def _iso(text: str) -> str:
    """Escape text and keep money and percentages in reading order inside Arabic sentences."""
    return _NUM_RE.sub(lambda m: f'<span class="num">{m.group(1)}</span>', escape(text))


def _j(*parts) -> str:
    return "".join(p for p in parts if p)


# ------------------------------------------------------------------ today
def rule_card(ru: dict | None, fs: dict | None, price) -> str:
    if not ru or not fs:
        return ('<div class="rr rr-rule rr-tone-mid"><div class="rr-eyebrow">دستورك V5.1</div>'
                '<div class="t">البيانات اليومية غير متاحة الآن</div>'
                '<p class="x">لا يمكن تقييم الشروط أ وب وج بدون إغلاق Coin Metrics والخوف والطمع. جرّب «تحديث الآن».</p></div>')
    facts = [
        ("الدفعات المشروطة المنفذة", _n(format(ru["tranches_done"], "g")) + " من " + _n(format(ru["tranches_total"], "g"))),
        ("حالة الدفعة التالية", escape(ru["tranche_text"])),
        ("أقرب موعد للدفعة التالية", _n(ru["next_tranche_date"] or "—")),
        ("المهلة القصوى (18 شهراً)", _n(ru["deadline_date"] or "أدخل تاريخ البدء")),
    ]
    kpi = "".join(f'<div class="rr-kpi"><span>{escape(a)}</span><b style="font-size:16px">{b}</b></div>' for a, b in facts)
    return _j(
        f'<section class="rr rr-rule rr-tone-{ru["tone"]}">',
        '<div class="rr-eyebrow">أعلى قاعدة مفعّلة الآن حسب تسلسل الأولويات (الجزء السابع)</div>',
        f'<div class="t">{escape(ru["action_title"])}</div>',
        f'<p class="x">{_iso(ru["action_text"])}</p>',
        f'<p class="x" style="color:var(--muted);font-size:14px">أغلق البيتكوين عند {_n(_usd(fs["close"]))} يوم {_n(fs["close_date"])} '
        f'حسب <span class="num">Coin Metrics</span>. السعر الآن {_n(_usd(price))}. شروط الاستسلام المتحققة: {_n(ru["signals"])} من 3.</p>',
        f'<div class="rr-kpis">{kpi}</div></section>',
    )


def conditions_card(ru: dict | None, fs: dict | None = None) -> str:
    if not ru:
        return ""
    fs = fs or {}
    mv = fs.get("mvrv")
    drop = fs.get("drop_pct")
    tiles = [
        ("أ · الخوف", ru["a_met"], "—" if fs.get("fng") is None else "%g" % fs["fng"],
         "تحت 15 لسبعة أيام متتالية", ru["a_text"]),
        ("ب · التكلفة", ru["b_met"], "—" if mv is None else "%.2f" % mv, "MVRV ≤ 0.80", ru["b_text"]),
        ("ج · الهبوط", ru["c_met"], "—" if drop is None else "%+.1f%%" % drop,
         "25% تحت قمة 90 يوماً", ru["c_text"]),
    ]
    body = "".join(
        f'<div class="rr-tile{" met" if met else ""}"><div class="k"><b>{escape(name)}</b>'
        f'<span class="ic">{"✓" if met else "✗"}</span></div><span class="v">{escape(val)}</span>'
        f'<small>{_iso(rule)}<br>{_iso(text)}</small></div>'
        for name, met, val, rule, text in tiles)
    return _j('<div class="rr rr-card"><h3>إشارة الاستسلام</h3>',
              f'<p class="cap">تتحقق باجتماع شرطين من ثلاثة على الإغلاق اليومي. المتحقق الآن: {_n(ru["signals"])} من 3.</p>',
              f'<div class="rr-tiles">{body}</div></div>')


COINS = (("bitcoin", "BTC", "₿", "#F7931A"), ("ethereum", "ETH", "Ξ", "#8EA2FF"),
         ("solana", "SOL", "◎", "#14F1B5"), ("chainlink", "LINK", "⬡", "#4D8BFF"))


def _spark(points: list, up: bool) -> str:
    pts = [float(p) for p in points or [] if p is not None]
    if len(pts) < 2:
        return ""
    lo, hi = min(pts), max(pts)
    span = hi - lo or 1.0
    w, h = 120.0, 34.0
    path = " ".join(f"{i * w / (len(pts) - 1):.1f},{h - 2 - (p - lo) / span * (h - 4):.1f}" for i, p in enumerate(pts))
    color = "var(--go)" if up else "var(--stop)"
    return (f'<svg viewBox="0 0 120 34" preserveAspectRatio="none" aria-hidden="true">'
            f'<polyline points="{path}" fill="none" stroke="{color}" stroke-width="1.6" stroke-linejoin="round" '
            f'vector-effect="non-scaling-stroke"/></svg>')


def _price(x) -> str:
    if x is None:
        return "—"
    return f"${x:,.0f}" if x >= 1000 else (f"${x:,.2f}" if x >= 1 else f"${x:,.4f}")


def ticker(prices: dict, fetched=None) -> str:
    """Live price bar: BTC, ETH, SOL, LINK with 24h change, 7-day line and today's range."""
    cards = []
    basis = "24h"
    for cid, sym, glyph, color in COINS:
        c = prices.get(cid) or {}
        basis = c.get("change_basis", basis)
        chg = c.get("change_24h")
        up = chg is None or chg >= 0
        chip = "" if chg is None else f'<span class="chg {"up" if up else "dn"}">{chg:+.2f}%</span>'
        trend_up = (c.get("change_7d") or chg or 0) >= 0
        rng = ""
        if c.get("low_24h") and c.get("high_24h"):
            rng = f'<div class="rng"><span>L {_price(c["low_24h"])}</span><span>H {_price(c["high_24h"])}</span></div>'
        cards.append(
            f'<div class="rr-coin" style="--c:{color}"><div class="top"><span class="sym"><i>{glyph}</i>{sym}</span>{chip}</div>'
            f'<div class="px">{_price(c.get("price"))}</div>{_spark(c.get("spark"), trend_up)}{rng}</div>')
    when, source = "", ""
    if fetched is not None and getattr(fetched, "fetched_at", None):
        when = fetched.fetched_at.strftime("%H:%M:%S UTC")
        source = fetched.source
    basis_ar = "التغير خلال 24 ساعة، والخط لآخر 7 أيام" if basis == "24h" else "التغير منذ منتصف الليل UTC"
    note = (f'<div class="rr-tick-note"><span class="rr-live">أسعار مباشرة · تتحدث كل 30 ثانية</span>'
            f'<span>{escape(basis_ar)} · {escape(source)} {_n(when)}</span></div>')
    return '<div class="rr"><div class="rr-tick">' + "".join(cards) + "</div>" + note + "</div>"


def switches_card(ru: dict | None, fs: dict | None, stables: dict) -> str:
    if not ru or not fs:
        return ""
    parts = []
    for i in (1, 2, 3):
        label, value = fs.get("etf_m%d_label" % i), fs.get("etf_m%d" % i)
        parts.append(_n(label or "—") + " " + _n("—" if value is None else "%+.2fB$" % value))
    months = " · ".join(parts)
    gates = ("لم تُدخل بعد" if not ru["gates_known"] else f'{_n(ru["gates_count"])} من 5')
    return _j(
        '<div class="rr rr-card"><h3>البوابات ومفاتيح الإيقاف والتجميد</h3><div class="rr-sw">',
        f'<div><div class="h"><b>بوابات البقاء الخمس</b>{_yes(ru["gates_ok"], "محققة", "مكسورة")}</div>'
        f'<small>المحقق: {gates}. تُعدّل في تبويب «محفظتي». انكسار أي بوابة يوقف كل شراء جديد.</small></div>',
        f'<div><div class="h"><b>أ: موت الفرضية</b>{_yes(ru["thesis_on"], "مفعّل", "غير مفعّل", bad=True)}</div>'
        f'<div class="rr-sub"><span>إغلاقات شهرية تحت 0.70 × السعر المحقق: {_n(fs["mvrv_low_months"])} من 6</span>{_yes(ru["thesis_1"], bad=True)}</div>'
        f'<div class="rr-sub"><span>العملات المستقرة خلال 180 يوماً: {_n(_pct(stables.get("change_180d_pct")))} (يلزم {_n("−15%")})</span>{_yes(ru["thesis_2"], bad=True)}</div>'
        f'<div class="rr-sub"><span>أشهر متتالية بخروج من صناديق BTC: {_n(fs["etf_neg_months"])} من 3</span>{_yes(ru["thesis_3"], bad=True)}</div>'
        f'<small>آخر ثلاثة أشهر: {months}. خط السعر: {_n(_usd(fs.get("thesis_price")))}.</small></div>',
        f'<div><div class="h"><b>تجميد 24 ساعة</b>{_yes(ru["freeze_on"], "مفعّل", "غير مفعّل", bad=True)}</div>'
        f'<small>آخر إغلاق مقابل الذي قبله: {_n(_pct(fs.get("day_change_pct")))}. يتفعّل عند −15% أو أكثر. للعملات الأخرى يُستخدم تغير 24 ساعة.</small></div>',
        '<div><div class="h"><b>ب: إيقاف أصل واحد</b><span class="rr-yes off">تحقق يدوي</span></div>'
        '<small>توقف شبكة أكثر من 24 ساعة، أو ثغرة في البروتوكول نفسه، أو حظر في أوروبا، أو لـ LINK إلغاء شراكة DTCC. راجعها أسبوعياً.</small></div>',
        f'<div><div class="h"><b>ج: نقطة مراجعة SOL</b><span class="rr-yes off">يونيو 2027</span></div>'
        f'<small>باقٍ {_n(ru["sol_review_days"])} يوماً: إيرادات تطبيقات سولانا تحت 91 مليون دولار مع خروج من صناديق SOL يعني تخفيض وزنها إلى 5%.</small></div>',
        "</div></div>",
    )


def buy_card(dca: list[dict]) -> str:
    rows = "".join(
        f'<tr><td><b>{escape(r["asset"])}</b></td><td>{_n(_usd(r["amount"]))}</td><td>{_n(_usd(r["tranche_amount"]))}</td>'
        f'<td>{escape(". ".join(x for x in (r["rule"], r["note"]) if x))}</td></tr>' for r in dca)
    return _j('<div class="rr rr-card"><h3>مبالغ الشراء حسب الدستور</h3>',
              '<p class="cap">الشراء الدوري يستمر في موعده حتى في الانهيارات. الدفعة المشروطة تُصرف فقط عندما تقول البطاقة أعلاه إنها مستحقة.</p>',
              '<div style="overflow-x:auto"><table class="rr-t2"><thead><tr><th>الأصل</th><th>الشراء الدوري هذا الشهر</th><th>الدفعة المشروطة</th><th>القاعدة</th></tr></thead>',
              f"<tbody>{rows}</tbody></table></div></div>")


# ------------------------------------------------------------------ portfolio
def portfolio_card(summary: dict, hold: list[dict], fs: dict | None, has_portfolio: bool) -> str:
    nok = summary.get("usdnok")
    kpis = [
        ("قيمة المحفظة", _usd(summary["value_usd"])),
        ("ربح أو خسارة غير محققة", f'{_usd(summary["pnl_usd"])} ({_pct(summary["pnl_pct"])})'),
        ("القيمة بالكرونة", "—" if summary["value_nok"] is None else f'{summary["value_nok"]:,} kr'),
        ("ضريبة 22% لو بِعت كل الرابح اليوم", "—" if summary["tax_all_nok"] is None else f'{summary["tax_all_nok"]:,} kr'),
    ]
    kpi = "".join(f'<div class="rr-kpi"><span>{escape(a)}</span><b class="num" style="font-size:20px">{escape(b)}</b></div>' for a, b in kpis)
    rows = []
    for h in hold:
        sub = (("نقد متراكم " + _n(_usd(h["cash"]))) if h["cash"] else "قيمة تُدخلها يدوياً") if h["key"] == "hr" else \
              ((_n("%.4f" % h["units"]) + " وحدة") if h["units"] else "لا وحدات بعد")
        wcls = "bad" if h["over_cap"] else ("warn" if h["gap_pts"] is not None and h["gap_pts"] <= -5 else "")
        target = "هدف " + _n("%g%%" % h["target"]) + (" · سقف " + _n("%g%%" % h["cap"]) if h["cap"] else "")
        if h["next_level"] is None:
            lvl, lcls = "اكتمل السلم", ""
        elif h["multiple"] is None:
            lvl, lcls = "—", ""
        else:
            price = (" عند " + _n(_usd(h["next_price"]))) if h["next_price"] is not None else ""
            state = "بلغ المستوى" if h["level_reached"] else "يبعد " + _n("%+.1f%%" % h["next_dist_pct"])
            lvl, lcls = f'{_n(str(h["next_level"]) + "x")}{price}<small>{state}</small>', "warn" if h["level_reached"] else ""
        stop = _n(_usd(h["stop_price"])) if h["stop_on"] else "غير مفعّل"
        weight = "—" if h["weight"] is None else "%.1f%%" % h["weight"]
        rows.append(
            f'<tr><td><b>{escape(h["asset"])}</b><small>{sub}</small></td>'
            f'<td>{_n(_usd(h["value"]))}<small>{_n(_pct(h["pnl_pct"])) if h["pnl_pct"] is not None else ""}</small></td>'
            f'<td class="{wcls}">{_n(weight)}<small>{target}</small></td>'
            f'<td>{_n(_usd(h["avg_cost"]))}</td><td class="{lcls}">{lvl}</td>'
            f'<td class="{"bad" if h["stop_hit"] else ""}">{stop}</td></tr>')
    empty = "" if has_portfolio else ('<p class="rr-action" style="color:var(--warn)">لم تُدخل محفظتك بعد. '
                                      'افتح «تعديل محفظتي وبواباتي» أدناه وأدخل الوحدات والتكلفة الإجمالية بالدولار.</p>')
    rate = f'سعر الكرونة (البنك المركزي الأوروبي): {_n(f"{nok:.4f}")} كرونة للدولار.' if nok else ""
    return _j('<div class="rr rr-card"><h3>محفظتي</h3>', empty, f'<div class="rr-kpis">{kpi}</div>',
              '<div style="overflow-x:auto;margin-top:14px"><table class="rr-t2"><thead><tr><th>الأصل</th><th>القيمة</th><th>الوزن</th>'
              '<th>متوسط التكلفة</th><th>مستوى الخروج التالي</th><th>الوقف المتحرك</th></tr></thead>',
              f'<tbody>{"".join(rows)}</tbody></table></div>',
              '<p class="cap" style="margin-top:10px">الوزن من القيمة السوقية لما تملكه، وحصة عالية المخاطر تشمل نقدها. '
              f'مستويات الخروج من متوسط تكلفتك بالدولار، والضريبة تُحسب بالكرونة وبطريقة FIFO، فالأرقام الضريبية تقريبية. {rate}</p></div>')


# ------------------------------------------------------------------ price map
def levels_card(rows: list[dict]) -> str:
    if not rows:
        return '<div class="rr rr-card"><h3>خريطة الأسعار</h3><p class="cap">السعر غير متاح الآن.</p></div>'
    items = "".join(
        f'<li class="{r["kind"]}"><b class="num">{_usd(r["price"])}</b><span>{escape(r["label"])}</span>'
        f'<span class="num">{"" if r["key"] == "now" else "%+.1f%%" % r["dist_pct"]}</span></li>' for r in rows)
    return _j('<div class="rr rr-card"><h3>خريطة أسعار البيتكوين: أين تتفعّل قواعدك</h3>',
              '<p class="cap">كل مستوى يهم دستورك من الأعلى إلى الأدنى، والمسافة بينه وبين السعر الآن.</p>',
              f'<ol class="rr-lv">{items}</ol>',
              '<div class="rr-legend"><span><i style="background:var(--warn);border-radius:2px"></i>بيع حسب السلم أو الوقف</span>'
              '<span><i style="background:var(--go);border-radius:2px"></i>شرط شراء</span>'
              '<span><i style="background:var(--stop);border-radius:2px"></i>مفتاح إيقاف</span></div></div>')


# ------------------------------------------------------------------ pro context
def pro_kpis(fs: dict | None, ctx: dict, stables: dict, derivs: dict | None) -> str:
    fs = fs or {}
    items = [
        ("MVRV (Coin Metrics)", "—" if fs.get("mvrv") is None else f'{fs["mvrv"]:.2f}'),
        ("السعر المحقق", _usd(fs.get("realized_price"))),
        ("الخوف والطمع", "—" if fs.get("fng") is None else f'{fs["fng"]:g}'),
        ("تدفقات ETF (30 جلسة)", "—" if fs.get("etf_30_bn") is None else f'{fs["etf_30_bn"]:+.2f}B$'),
        ("التقلب السنوي (30 يوماً)", _pct(fs.get("vol30_pct"), signed=False)),
        ("الاتجاه (50 مقابل 200 يوم)", "—" if not (ctx.get("ma50") and ctx.get("ma200d")) else
         ("تقاطع ذهبي" if ctx["ma50"] > ctx["ma200d"] else "تقاطع الموت")),
        ("العملات المستقرة", "—" if stables.get("supply_bn") is None else f'${stables["supply_bn"]:,.1f}B'),
        ("تمويل العقود الدائمة (OKX، سنوياً)", "—" if not derivs else f'{derivs["funding_annual_pct"]:+.1f}%'),
    ]
    kpi = "".join(f'<div class="rr-kpi"><span>{escape(a)}</span><b class="num" style="font-size:20px">{escape(b)}</b></div>' for a, b in items)
    return _j('<div class="rr rr-card"><h3>مؤشرات المحترفين</h3>',
              '<p class="cap">التقييم على السلسلة، والسيولة والفائدة، والتدفقات، والرافعة، والمزاج. '
              'الجزء العاشر من دستورك يجعلها للمعلومة فقط: لا تطلق أي بيع، والقرار للقواعد في تبويب «اليوم».</p>',
              f'<div class="rr-kpis">{kpi}</div></div>')


def feed_sources(fs: dict | None, data: dict) -> str:
    fs = fs or {}
    labels = [("btc_daily", "الإغلاق اليومي وMVRV", fs.get("mvrv_date")), ("fng_hist", "الخوف والطمع", fs.get("fng_date")),
              ("etf", "تدفقات صناديق BTC", None), ("fedfunds", "الفائدة الأمريكية", fs.get("dff_date")),
              ("us10y", "عائد 10 سنوات", fs.get("us10y_date")), ("hy", "فارق السندات عالية المخاطر", fs.get("hy_date")),
              ("cpi", "التضخم", fs.get("cpi_month")), ("usdnok", "الدولار مقابل الكرونة", fs.get("usdnok_date")),
              ("stables", "العملات المستقرة", None), ("coins", "أسعار محفظتك", None)]
    status_ar = {"live": "مباشر", "cached": "مخزّن", "unavailable": "غير متاح"}
    rows = []
    for key, label, day in labels:
        f = data.get(key)
        status = f.status if f else "unavailable"
        rows.append(f'<tr><td>{escape(label)}</td><td><span class="en" style="font-size:12.5px">{escape(f.source if f else "—")}</span></td>'
                    f'<td>{_n(day or "—")}</td><td><span class="rr-badge {status}">{status_ar.get(status, status)}</span></td></tr>')
    return _j('<div class="rr rr-card"><h3>مصادر قواعد الدستور</h3>',
              '<p class="cap">إذا كان مصدر «مخزّناً» أو «غير متاح»، فالقاعدة التي تعتمد عليه محسوبة على آخر قيمة ناجحة: تحقق منها قبل أي دفعة.</p>',
              '<div style="overflow-x:auto"><table class="rr-t2"><thead><tr><th>البيانات</th><th>المصدر</th><th>آخر قراءة</th><th>الحالة</th></tr></thead>',
              f'<tbody>{"".join(rows)}</tbody></table></div></div>')
'''

# ======================================================================
# radar/store.py
# ======================================================================
_SOURCES['store'] = r'''"""Keep the portfolio across refreshes without a server database.

The portfolio is packed into a short token that lives in two places on the reader's own phone:
  1. the page address (?p=...), so a refresh keeps it;
  2. the browser's local storage, so opening the app again from a shortcut brings it back.
Nothing is stored on the server, so other visitors of the app never see it.
"""
from __future__ import annotations

import base64
import json
import zlib

from . import v51

PARAM = "p"
STORAGE_KEY = "btc_radar_portfolio_v1"
_KEEP_ZERO = {"monthly", "tranche", "tranches_total"}


def encode(portfolio: dict) -> str:
    compact = {}
    for key in v51.PORTFOLIO_FIELDS:
        value = portfolio.get(key)
        if value is None or value == "" or value is False or (value == 0 and key not in _KEEP_ZERO):
            continue
        if isinstance(value, float) and value.is_integer():
            value = int(value)
        compact[key] = value
    raw = json.dumps(compact, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
    return base64.urlsafe_b64encode(zlib.compress(raw, 9)).decode("ascii").rstrip("=")


def decode(token: str | None) -> dict | None:
    if not token or len(token) > 4000:
        return None
    try:
        raw = zlib.decompress(base64.urlsafe_b64decode(token + "=" * (-len(token) % 4)))
        data = json.loads(raw.decode("utf-8"))
    except Exception:  # noqa: BLE001 - a damaged link just means no saved portfolio
        return None
    if not isinstance(data, dict):
        return None
    return {k: data[k] for k in v51.PORTFOLIO_FIELDS if k in data}


def bridge_html(mode: str, token: str = "") -> str:
    """A hidden script: save the token on this phone, clear it, or bring it back into the address.

    `restore` adds ?p=<saved token> to the page address and reloads once when the address has
    none; a 15-second guard prevents any reload loop.
    """
    if mode not in ("save", "clear", "restore"):
        raise ValueError(mode)
    safe = "".join(ch for ch in token if ch.isalnum() or ch in "-_")
    return f"""<script>
(function () {{
  var KEY = "{STORAGE_KEY}", MODE = "{mode}", TOKEN = "{safe}";
  var w = window.parent || window, st, ss;
  try {{ st = w.localStorage; ss = w.sessionStorage; }} catch (e) {{
    try {{ st = window.localStorage; ss = window.sessionStorage; }} catch (e2) {{ return; }}
  }}
  try {{
    if (MODE === "save") {{ st.setItem(KEY, TOKEN); return; }}
    if (MODE === "clear") {{ st.removeItem(KEY); return; }}
    var saved = st.getItem(KEY);
    if (!saved) return;
    var u = new URL(w.location.href);
    if (u.searchParams.get("{PARAM}")) return;
    var last = Number(ss && ss.getItem("btc_radar_restore_at") || 0);
    if (Date.now() - last < 15000) return;
    if (ss) ss.setItem("btc_radar_restore_at", String(Date.now()));
    u.searchParams.set("{PARAM}", saved);
    w.location.replace(u.toString());
  }} catch (e) {{}}
}})();
</script>"""
'''


def _load_radar() -> None:
    """Register the embedded modules as the in-memory package `radar`.

    Streamlit Cloud runs a new commit in the same Python process, so modules from an older
    version of this file can still sit in sys.modules. They are replaced when the code differs.
    """
    import hashlib

    bundle_id = hashlib.sha1("".join(_SOURCES[k] for k in ["__init__", *_ORDER]).encode("utf-8")).hexdigest()
    pkg = sys.modules.get("radar")
    if pkg is not None and getattr(pkg, "_bundle_id", None) == bundle_id:
        return
    for name in [n for n in sys.modules if n == "radar" or n.startswith("radar.")]:
        del sys.modules[name]
    pkg = types.ModuleType("radar")
    pkg.__path__ = []
    pkg.__package__ = "radar"
    pkg.__file__ = os.path.join(_APP_DIR, "radar", "__init__.py")
    exec(compile(_SOURCES["__init__"], pkg.__file__, "exec"), pkg.__dict__)
    sys.modules["radar"] = pkg
    for short in _ORDER:
        name = f"radar.{short}"
        module = types.ModuleType(name)
        module.__package__ = "radar"
        module.__file__ = os.path.join(_APP_DIR, "radar", f"{short}.py")
        sys.modules[name] = module
        exec(compile(_SOURCES[short], module.__file__, "exec"), module.__dict__)
        setattr(pkg, short, module)
    pkg._bundled = True
    pkg._bundle_id = bundle_id


_load_radar()

# ======================================================================
# app.py
# ======================================================================

import os
from datetime import date, datetime, timezone

import pandas as pd
import streamlit as st

st.set_page_config(
    page_title="رادار دورة البيتكوين PRO · Bitcoin Cycle Radar",
    page_icon="₿",
    layout="wide",
    initial_sidebar_state="collapsed",
)

# Optional API keys in .streamlit/secrets.toml become environment variables for the fetchers.
try:
    for _key in ("COINGECKO_DEMO_API_KEY", "SOSOVALUE_API_KEY", "FRED_API_KEY"):
        if _key in st.secrets and not os.environ.get(_key):
            os.environ[_key] = str(st.secrets[_key])
except Exception:  # noqa: BLE001 - no secrets file is fine
    pass

from radar import config, feed, store, ui, ui_v51, v51  # noqa: E402
from radar.cache import DiskCache  # noqa: E402
from radar.collect import collect_all  # noqa: E402
from radar.engine import MATRIX, cycle_phase, decide  # noqa: E402
from radar.metrics import build_metrics  # noqa: E402

UTC = timezone.utc
DARK = dict(template="plotly_dark", paper_bgcolor="#0C121A", plot_bgcolor="#0C121A",
            font=dict(family="IBM Plex Sans Arabic, sans-serif", color="#EEF3F8"),
            margin=dict(l=10, r=10, t=56, b=10), hovermode="x unified", dragmode=False,
            hoverlabel=dict(bgcolor="#111A24", bordercolor="#F7931A", font=dict(color="#EEF3F8")),
            legend=dict(orientation="h", x=1, xanchor="right", y=1.0, yanchor="bottom", bgcolor="rgba(0,0,0,0)"))
# Touching a chart shows the values; it never zooms, pans or selects (a stray drag used to zoom into
# an empty range, which looked like the chart had disappeared).
CHART_CONFIG = {"displayModeBar": False, "scrollZoom": False, "doubleClick": False, "showTips": False,
                "responsive": True, "staticPlot": False}


@st.cache_resource
def get_cache() -> DiskCache:
    return DiskCache(config.CACHE_PATH)


def html(block: str) -> None:
    st.markdown(block, unsafe_allow_html=True)


def show(fig) -> None:
    fig.update_xaxes(fixedrange=True)
    fig.update_yaxes(fixedrange=True)
    try:
        st.plotly_chart(fig, width="stretch", theme=None, config=CHART_CONFIG)
    except TypeError:  # older Streamlit
        st.plotly_chart(fig, use_container_width=True, theme=None, config=CHART_CONFIG)


def _title(text: str) -> dict:
    return dict(text=text, x=1, xanchor="right", font=dict(size=16, color="#F3F6F9"))


# ------------------------------------------------------------------ charts
def price_chart(ctx: dict) -> None:
    hist: pd.Series | None = ctx.get("history")
    if hist is None or len(hist) < 30:
        html('<div class="rr rr-card"><h3>السعر والمتوسطات</h3><p class="cap">تاريخ الأسعار غير متاح الآن.</p></div>')
        return
    import plotly.graph_objects as go

    ma200d = hist.rolling(200).mean()
    weekly = hist.resample("W-SUN").last()
    ma200w = weekly.rolling(200).mean().reindex(hist.index, method="ffill")
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=hist.index, y=hist.values, name="السعر", mode="lines",
                             line=dict(color="#F3F6F9", width=1.7), hovertemplate="$%{y:,.0f}<extra>السعر</extra>"))
    fig.add_trace(go.Scatter(x=hist.index, y=ma200d.values, name="متوسط 200 يوم", mode="lines",
                             line=dict(color="#4DA3FF", width=1.5, dash="dot"), hovertemplate="$%{y:,.0f}<extra>200 يوم</extra>"))
    fig.add_trace(go.Scatter(x=hist.index, y=ma200w.values, name="متوسط 200 أسبوع", mode="lines",
                             line=dict(color="#2BD67B", width=2.4), hovertemplate="$%{y:,.0f}<extra>200 أسبوع</extra>"))
    start = hist.index[0]
    for stamp in config.KNOWN_HALVINGS.values():
        day = pd.Timestamp(stamp[:10])
        if day >= start:
            fig.add_vline(x=day, line=dict(color="#FFB020", width=1, dash="dash"))
            fig.add_annotation(x=day, y=1.02, yref="paper", text="تنصيف", showarrow=False, font=dict(color="#FFB020", size=12))
    fig.update_layout(**DARK, height=430, title=_title("سعر البيتكوين مع متوسط 200 يوم و200 أسبوع (لوغاريتمي)"),
                      xaxis=dict(gridcolor="#1F2B38"), yaxis=dict(type="log", gridcolor="#1F2B38", tickprefix="$", tickformat="~s"))
    show(fig)


def realized_chart(rows: list[dict]) -> None:
    rows = [r for r in rows if r.get("close") and r.get("mvrv")][-365:]
    if len(rows) < 20:
        return
    import plotly.graph_objects as go

    x = [r["date"] for r in rows]
    rp = [r["close"] / r["mvrv"] for r in rows]
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=x, y=[r["close"] for r in rows], name="الإغلاق اليومي", line=dict(color="#F3F6F9", width=1.8),
                             hovertemplate="$%{y:,.0f}<extra>الإغلاق</extra>"))
    fig.add_trace(go.Scatter(x=x, y=rp, name="السعر المحقق (MVRV = 1)", line=dict(color="#4DA3FF", width=2),
                             hovertemplate="$%{y:,.0f}<extra>المحقق</extra>"))
    fig.add_trace(go.Scatter(x=x, y=[v * v51.PLAN["mvrv_max"] for v in rp], name="خط الشرط ب (0.80)",
                             line=dict(color="#2BD67B", width=1.5, dash="dash"), hovertemplate="$%{y:,.0f}<extra>0.80</extra>"))
    fig.add_trace(go.Scatter(x=x, y=[v * v51.PLAN["thesis_mvrv"] for v in rp], name="خط موت الفرضية (0.70)",
                             line=dict(color="#FF5A5F", width=1.2, dash="dot"), hovertemplate="$%{y:,.0f}<extra>0.70</extra>"))
    fig.update_layout(**DARK, height=400, title=_title("الإغلاق مقابل السعر المحقق: خطا الشرط ب وموت الفرضية"),
                      xaxis=dict(gridcolor="#1F2B38"), yaxis=dict(gridcolor="#1F2B38", tickprefix="$", tickformat="~s"))
    show(fig)


def bars_chart(points: list, title: str, unit: str, line: float | None = None, scale: float = 1.0,
               red_below: float | None = None) -> None:
    if not points:
        return
    import plotly.graph_objects as go

    x = [d for d, _ in points]
    y = [v * scale for _, v in points]
    colors = ["#FF5A5F" if red_below is not None and v < red_below else "#4DA3FF" for v in y]
    fig = go.Figure(go.Bar(x=x, y=y, marker_color=colors, hovertemplate="%{y:,.1f}" + unit + "<extra></extra>"))
    if line is not None:
        fig.add_hline(y=line, line=dict(color="#FF5A5F", dash="dash"))
    fig.update_layout(**DARK, height=300, title=_title(title), showlegend=False,
                      xaxis=dict(gridcolor="#1F2B38"), yaxis=dict(gridcolor="#1F2B38"))
    show(fig)


# ------------------------------------------------------------------ portfolio (session + Secrets)
def bridge(mode: str, token: str = "") -> None:
    """Run the hidden script that keeps the portfolio on this phone (see radar/store.py)."""
    try:
        import streamlit.components.v1 as components

        components.html(store.bridge_html(mode, token), height=0)
    except Exception:  # noqa: BLE001 - the address still keeps the portfolio
        pass


def load_portfolio() -> dict | None:
    """This session's save, then the page address (?p=), then Secrets; else ask the phone for it."""
    if st.session_state.get("portfolio"):
        return st.session_state["portfolio"]
    token = st.query_params.get(store.PARAM)
    from_link = store.decode(token) if token else None
    if from_link:
        st.session_state["portfolio"] = from_link
        return from_link
    try:
        saved = st.secrets.get("portfolio")
    except Exception:  # noqa: BLE001 - no secrets file
        saved = None
    if saved:
        return {k: saved[k] for k in saved}
    bridge("restore")
    return None


def save_portfolio(new: dict) -> None:
    token = store.encode(new)
    st.session_state["portfolio"] = new
    st.query_params[store.PARAM] = token
    st.session_state["bridge_save"] = token


def clear_portfolio() -> None:
    st.session_state.pop("portfolio", None)
    if store.PARAM in st.query_params:
        del st.query_params[store.PARAM]
    st.session_state["bridge_clear"] = True


def _toml(p: dict) -> str:
    lines = ["[portfolio]"]
    for k in v51.PORTFOLIO_FIELDS:
        v = p.get(k)
        if v is None or v == "":
            continue
        if isinstance(v, bool):
            lines.append(f"{k} = {'true' if v else 'false'}")
        elif isinstance(v, (int, float)):
            lines.append(f"{k} = {v:g}")
        else:
            lines.append(f'{k} = "{v}"')
    return "\n".join(lines)


def portfolio_form(current: dict | None) -> None:
    p = dict(current or {})

    def f(key, default=0.0):
        value = v51.num(p.get(key))
        return default if value is None else value

    def d(key):
        value = p.get(key)
        return date.fromisoformat(value) if v51.is_day(str(value or "")) else None

    with st.expander("تعديل محفظتي وبواباتي", expanded=not current):
        with st.form("portfolio_form"):
            st.markdown("**بوابات البقاء**")
            gates_text = ("صفر ديون استهلاكية ولا رافعة مالية", "درع طوارئ من 3 إلى 6 أشهر في حساب منفصل",
                          "المبلغ فائض حقيقي يمكن أن يصل إلى صفر", "دخل ثابت وتحققت من أهلية dagpenger لدى NAV",
                          "سجل القرارات جاهز وأكتب فيه قبل كل عملية")
            gates = [st.checkbox(f"البوابة {i}: {t}", value=v51.boolish(p.get(f"g{i}")), key=f"g{i}")
                     for i, t in enumerate(gates_text, 1)]
            st.markdown("**الخطة**")
            c1, c2, c3 = st.columns(3)
            start = c1.date_input("تاريخ بدء الدستور", value=d("start_date"))
            monthly = c2.number_input("الشراء الدوري الشهري ($)", min_value=0.0, value=f("monthly", 175.0), step=5.0)
            tranche = c3.number_input("قيمة الدفعة المشروطة ($)", min_value=0.0, value=f("tranche", 300.0), step=10.0)
            c1, c2, c3 = st.columns(3)
            total = c1.number_input("عدد الدفعات المشروطة", min_value=0, value=int(f("tranches_total", 3)), step=1)
            done = c2.number_input("الدفعات المنفذة", min_value=0, value=int(f("tranches_done", 0)), step=1)
            last = c3.date_input("تاريخ آخر دفعة مشروطة", value=d("last_tranche"))
            assets = {}
            for k, name in (("btc", "BTC"), ("eth", "ETH"), ("link", "LINK"), ("sol", "SOL")):
                st.markdown(f"**{name}**")
                c1, c2, c3 = st.columns(3)
                levels = [0, 2, 3, 5]
                assets[k] = (
                    c1.number_input(f"عدد وحدات {name}", min_value=0.0, value=f(f"{k}_units"), step=0.0001, format="%.6f"),
                    c2.number_input(f"التكلفة الإجمالية لـ {name} ($)", min_value=0.0, value=f(f"{k}_cost"), step=10.0),
                    c3.selectbox(f"آخر مستوى خروج نفذته في {name}", levels, index=levels.index(int(f(f"{k}_done"))) if int(f(f"{k}_done")) in levels else 0,
                                 format_func=lambda x: "لا شيء بعد" if x == 0 else f"{x}x"),
                )
            st.markdown("**خانة عالية المخاطر**")
            c1, c2, c3, c4 = st.columns(4)
            hr_value = c1.number_input("قيمتها الحالية ($)", min_value=0.0, value=f("hr_value"), step=5.0)
            hr_cost = c2.number_input("تكلفتها ($)", min_value=0.0, value=f("hr_cost"), step=5.0)
            hr_cash = c3.number_input("النقد المتراكم لها ($)", min_value=0.0, value=f("hr_cash"), step=5.0)
            hr_done = c4.selectbox("بيع 50% عند 2x", [0, 2], index=1 if f("hr_done") >= 2 else 0,
                                   format_func=lambda x: "نُفذ" if x else "لم يُنفذ")
            saved = st.form_submit_button("احفظ محفظتي", use_container_width=True)
        if saved:
            new = {"start_date": start.isoformat() if start else "", "monthly": monthly, "tranche": tranche,
                   "tranches_total": int(total), "tranches_done": int(done), "last_tranche": last.isoformat() if last else "",
                   "hr_value": hr_value, "hr_cost": hr_cost, "hr_cash": hr_cash, "hr_done": hr_done}
            for i, g in enumerate(gates, 1):
                new[f"g{i}"] = bool(g)
            for k, (units, cost, lvl) in assets.items():
                new.update({f"{k}_units": units, f"{k}_cost": cost, f"{k}_done": lvl})
                if p.get(f"{k}_peak") is not None:
                    new[f"{k}_peak"] = p[f"{k}_peak"]
            save_portfolio(new)
            st.rerun()
        if current:
            if st.button("امسح محفظتي من هذا الهاتف", key="clear_portfolio"):
                clear_portfolio()
                st.rerun()
            st.caption("تُحفظ محفظتك في هذا الهاتف وفي رابط الصفحة فقط، ولا تُرسل إلى أي خادم. لا تشارك رابطاً فيه ‎?p= مع أحد. "
                       "للحفظ على كل أجهزتك: الصق هذا النص في Settings ← Secrets في Streamlit Cloud.")
            st.code(_toml(current), language="toml")


html(ui.CSS)
html(ui_v51.CSS)
for _flag, _mode in (("bridge_save", "save"), ("bridge_clear", "clear")):
    if st.session_state.get(_flag):
        bridge(_mode, st.session_state.pop(_flag) if _mode == "save" else "")
        st.session_state.pop(_flag, None)


@st.fragment(run_every=config.TICKER_SECONDS)
def price_bar() -> None:
    data = collect_all(get_cache(), keys=["coins"], wait=5)
    coins = data["coins"]
    html(ui_v51.ticker(coins.payload or {}, coins if coins.ok else None))


@st.fragment(run_every=config.REFRESH_SECONDS)
def dashboard() -> None:
    head, action = st.columns([5, 1], vertical_alignment="bottom")
    with action:
        force = st.button("تحديث الآن ↻", key="refresh", help="يطلب كل المصادر من جديد")

    if force:
        with st.spinner("جلب البيانات من جديد…"):
            data = collect_all(get_cache(), force=True)
    else:
        data = collect_all(get_cache())
    now = datetime.now(UTC)
    metrics, ctx = build_metrics(data, now)
    signal = decide(metrics)
    phase = cycle_phase(ctx)

    portfolio = load_portfolio()
    rows = feed.daily_rows(data)
    stables = feed.stablecoins(data)
    prices = feed.prices(data)
    btc = {"price": ctx.get("price"), "ma200": ctx.get("ma200d"), "ma200w": ctx.get("ma200w")}
    res = v51.evaluate(rows, feed.cpi_months(data), stables, portfolio, prices, btc, now)
    derivs_f = data.get("derivs")
    derivs = derivs_f.payload if derivs_f and derivs_f.ok else None

    with head:
        html(ui.header(data, now))

    tabs = st.tabs(["اليوم", "محفظتي", "خريطة الأسعار", "مؤشرات المحترفين", "الرسوم", "المصادر"])
    with tabs[0]:
        html(ui_v51.rule_card(res["rules"], res["feed"], ctx.get("price")))
        left, right = st.columns([1, 1.25], gap="medium")
        with left:
            html(ui_v51.conditions_card(res["rules"], res["feed"]))
        with right:
            html(ui_v51.buy_card(res["dca"]))
        html(ui_v51.switches_card(res["rules"], res["feed"], stables))
    with tabs[1]:
        html(ui_v51.portfolio_card(res["summary"], res["holdings"], res["feed"], bool(portfolio)))
        portfolio_form(portfolio)
    with tabs[2]:
        html(ui_v51.levels_card(res["levels"]))
    with tabs[3]:
        html(ui_v51.pro_kpis(res["feed"], ctx, stables, derivs))
        left, right = st.columns(2, gap="medium")
        with left:
            html(ui.slider("valuation", signal.valuation))
        with right:
            html(ui.slider("weather", signal.weather))
        left, right = st.columns([1.15, 1], gap="medium")
        with left:
            html(ui.matrix(signal, MATRIX))
        with right:
            html(ui.cycle_card(ctx, phase))
        html(ui.data_table(metrics, now))
    with tabs[4]:
        realized_chart(rows)
        price_chart(ctx)
        fng = data.get("fng_hist")
        bars_chart((fng.payload or [])[-120:] if fng and fng.ok else [], "الخوف والطمع اليومي (الأحمر تحت 15، حد الشرط أ)",
                   "", line=v51.PLAN["fng_max"], red_below=v51.PLAN["fng_max"])
        etf = data.get("etf")
        bars_chart((etf.payload or [])[-90:] if etf and etf.ok else [], "صافي تدفق صناديق BTC الفورية اليومي (مليون $)",
                   "M$", scale=1e-6, red_below=0)
    with tabs[5]:
        html(ui_v51.feed_sources(res["feed"], data))
        with st.expander("كيف تُحسب الإشارة · Methodology"):
            html(ui.methodology())
        failures = [f for f in data.values() if f.error]
        if failures:
            with st.expander(f"سجل أخطاء المصادر ({len(failures)})"):
                for fetched in failures:
                    st.code(f"[{fetched.key}] {fetched.status}: {fetched.error}", language=None)
    html(ui.footer())


html(ui.title())
price_bar()
dashboard()
