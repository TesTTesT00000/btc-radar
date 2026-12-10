"""Bitcoin Cycle Radar · رادار دورة البيتكوين — single-file edition.

Upload this one file plus requirements.txt to GitHub and deploy on Streamlit Community
Cloud. The `radar` package (data layer, metrics, engine, UI) is embedded below and loaded
in memory at startup; the code is identical to the multi-file project.

Run locally:  streamlit run streamlit_app.py
"""
from __future__ import annotations

import os
import sys
import types

_APP_DIR = os.path.dirname(os.path.abspath(__file__))
_ORDER = ['config', 'http', 'cache', 'sources', 'engine', 'metrics', 'collect', 'ui']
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

APP_TITLE = "رادار دورة البيتكوين"
APP_SUBTITLE = "Bitcoin Cycle Radar"

# How often the open dashboard re-runs itself (seconds).
REFRESH_SECONDS = int(os.environ.get("RADAR_REFRESH_SECONDS", "300"))

HTTP_TIMEOUT = 12  # seconds per request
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
    "fng": ((26, 46, 56, 76), (-2, -1, 0, 1, 2)),                   # Fear & Greed 0-100
    "mvrv": ((1.0, 1.5, 2.5, 3.2), (-2, -1, 0, 1, 2)),              # market cap / realized cap
}

WEATHER_RULES = {
    "fed": ((-0.20, -0.05, 0.05, 0.20), (2, 1, 0, -1, -2)),         # fed funds change, 90d, pct points
    "cpi": ((-0.30, -0.10, 0.10, 0.30), (2, 1, 0, -1, -2)),         # CPI YoY change over 3 months, pct points
    "us10y": ((-40.0, -15.0, 15.0, 40.0), (2, 1, 0, -1, -2)),       # 10Y yield change, 60d, bps
    "real10y": ((-40.0, -15.0, 15.0, 40.0), (2, 1, 0, -1, -2)),     # 10Y TIPS yield change, 60d, bps
    "dxy": ((-3.0, -1.0, 1.0, 3.0), (2, 1, 0, -1, -2)),             # dollar index change, 60d, %
    "stables": ((-2.0, -0.5, 0.5, 2.0), (-2, -1, 0, 1, 2)),         # stablecoin supply change, 30d, %
    "etf": ((-2.0, -0.5, 0.5, 2.0), (-2, -1, 0, 1, 2)),             # spot ETF net flow, last 10 days, $bn
}

# Weight of each metric inside its axis (default 1.0).
WEIGHTS = {"fed": 2.0}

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
        total=2,
        connect=2,
        read=2,
        backoff_factor=0.6,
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
            return _sorted_series(points)[-60:]
    raise ValueError("Farside table not found")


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


MATRIX: dict[tuple[str, str], Cell] = {
    ("cheap", "tailwind"): Cell("شراء قوي", "AGGRESSIVE BUY",
                                "ضاعف الشراء الدوري، واستخدم ربع الكاش الاحتياطي على دفعات.", 2.0, 0, "go"),
    ("cheap", "neutral"): Cell("شراء متزايد", "BUY MORE",
                               "زِد الشراء الدوري مرة ونصف، واحتفظ بباقي الكاش.", 1.5, 0, "go"),
    ("cheap", "headwind"): Cell("تجميع بطيء واحتفاظ بالكاش", "SLOW ACCUMULATION & HOLD CASH",
                                "اشترِ بالمبلغ الأساسي فقط، واحتفظ بالكاش لقاع قد يكون أعمق.", 1.0, 0, "go"),
    ("fair", "tailwind"): Cell("استمر في الشراء الدوري", "STEADY DCA",
                               "الشراء الدوري بالمبلغ الأساسي.", 1.0, 0, "steady"),
    ("fair", "neutral"): Cell("استمر في الخطة", "HOLD & DCA",
                              "الشراء الدوري بالمبلغ الأساسي دون زيادة.", 1.0, 0, "steady"),
    ("fair", "headwind"): Cell("احتفظ بالكاش", "HOLD CASH",
                               "خفّض الشراء الدوري إلى النصف وانتظر تحسن الطقس.", 0.5, 0, "warn"),
    ("expensive", "tailwind"): Cell("احتفظ وابدأ جني الأرباح", "HOLD & TRIM",
                                    "أوقف الشراء الجديد، وبِع 10% من أرباحك.", 0.0, 10, "warn"),
    ("expensive", "neutral"): Cell("جني الأرباح", "TAKE PROFIT",
                                   "أوقف الشراء، وبِع 20% من أرباحك على دفعات.", 0.0, 20, "stop"),
    ("expensive", "headwind"): Cell("خفّض المخاطرة", "REDUCE RISK",
                                    "بِع 30% من أرباحك على دفعات وارفع نسبة الكاش.", 0.0, 30, "stop"),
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
from .config import (HALVING_INTERVAL, KNOWN_HALVINGS, VALUATION_RULES, WEATHER_RULES,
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
    mayer = price / ma200d if price and ma200d else None
    ratio_200w = price / ma200w if price and ma200w else None
    slope = (ma200d / ma200d_prev - 1) * 100 if ma200d and ma200d_prev else None
    days_since_low = None
    if hist is not None and len(hist) > 30:
        year = hist.loc[hist.index[-1] - pd.Timedelta(days=365):]
        days_since_low = (hist.index[-1] - year.idxmin()).days
    ctx.update(ma200d=ma200d, ma200w=ma200w, mayer=mayer, ratio_200w=ratio_200w,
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
        out.append(_metric(key, label, "weather", chg, f"{s.iloc[-1]:.2f}%" if chg is not None else "",
                           WEATHER_RULES[key], [data.get(key)], data_date=_last_day(s),
                           detail=f"التغير خلال 60 يوماً {iso(signed(chg, 0, ' bp'))}"))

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
        etf_bn = float(etf.iloc[-10:].sum()) / 1e9
    out.append(_metric("etf", "تدفقات ETF · US Spot ETF Flows (10d)", "weather", etf_bn,
                       f"{'+' if etf_bn >= 0 else '−'}${abs(etf_bn):.2f}B" if etf_bn is not None else "",
                       WEATHER_RULES["etf"], [data.get("etf")], data_date=_last_day(etf),
                       detail=f"صافي آخر {iso(min(10, len(etf)))} أيام تداول" if etf is not None else ""))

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

from concurrent.futures import ThreadPoolExecutor

from . import sources
from .cache import DiskCache, Fetched, fetch_resilient
from .config import TTL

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
    "chain": [
        ("mempool.space", sources.chain_state),
        ("blockstream.info", lambda: sources.chain_state("https://blockstream.info/api")),
    ],
}


def collect_all(cache: DiskCache, force: bool = False, workers: int = 8) -> dict[str, Fetched]:
    with ThreadPoolExecutor(max_workers=workers) as pool:
        futures = {
            key: pool.submit(fetch_resilient, cache, key, providers, TTL[key], force)
            for key, providers in PROVIDERS.items()
        }
        return {key: future.result() for key, future in futures.items()}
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
def header(data: dict, now: datetime) -> str:
    counts = {"live": 0, "cached": 0, "unavailable": 0}
    for fetched in data.values():
        counts[fetched.status] = counts.get(fetched.status, 0) + 1
    return _join(
        '<div class="rr rr-head"><div>',
        '<h1 class="rr-h1">رادار دورة البيتكوين</h1>',
        f'<div class="rr-sub">Bitcoin Cycle Radar · تحديث تلقائي كل {REFRESH_SECONDS // 60} دقائق</div></div>',
        '<div class="rr-health">',
        f'المصادر: <b>{counts["live"]}</b> مباشر · <b>{counts["cached"]}</b> مخزّن · <b>{counts["unavailable"]}</b> غير متاح<br>',
        f'آخر تشغيل <span class="num">{now.strftime("%Y-%m-%d %H:%M")} UTC</span></div></div>',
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
            plan = f"شراء ×{cell.dca_multiplier:g}" if cell.sell_pct == 0 else f"بيع {cell.sell_pct}% من الأرباح"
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
        '<div class="rr-qs"><div><b>التراكم</b>اشترِ</div><div><b>الصعود</b>احتفظ</div>'
        '<div><b>التوزيع</b>بِع تدريجياً</div><div><b>الهبوط</b>اجمع ببطء</div></div>',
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
        "stables": "تغير العملات المستقرة خلال 30 يوماً (%)", "etf": "صافي تدفقات ETF آخر 10 أيام ($ مليار)",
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
        "<p>ثقة الإشارة = تغطية البيانات (القيمة المخزّنة تُحسب نصفاً) × اتفاق المؤشرات × البعد عن حدود المربعات.</p>",
        "<p>كل مصدر له سلسلة بدائل؛ وإذا فشلت كلها تُعرض آخر قيمة ناجحة مع وقتها بدلاً من التوقف.</p></div>",
    )


def footer() -> str:
    return ('<div class="rr rr-foot">أداة تعليمية تطبّق قواعد ثابتة على بيانات عامة، وليست نصيحة مالية. '
            "الأنماط التاريخية قد لا تتكرر.<br>Data: CoinGecko · Coin Metrics · Alternative.me · FRED · "
            "Yahoo Finance · DefiLlama · SoSoValue/Farside · mempool.space</div>")
'''


def _load_radar() -> None:
    """Register the embedded modules as the in-memory package `radar` (once per process)."""
    pkg = sys.modules.get("radar")
    if pkg is not None and getattr(pkg, "_bundled", False):
        return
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


_load_radar()

# ======================================================================
# app.py
# ======================================================================
import os
from datetime import datetime, timezone

import pandas as pd
import streamlit as st

st.set_page_config(
    page_title="رادار دورة البيتكوين · Bitcoin Cycle Radar",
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

from radar import config, ui  # noqa: E402
from radar.cache import DiskCache  # noqa: E402
from radar.collect import collect_all  # noqa: E402
from radar.engine import MATRIX, cycle_phase, decide  # noqa: E402
from radar.metrics import build_metrics  # noqa: E402

UTC = timezone.utc


@st.cache_resource
def get_cache() -> DiskCache:
    return DiskCache(config.CACHE_PATH)


def html(block: str) -> None:
    st.markdown(block, unsafe_allow_html=True)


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
                             line=dict(color="#F3F6F9", width=1.7),
                             hovertemplate="$%{y:,.0f}<extra>السعر</extra>"))
    fig.add_trace(go.Scatter(x=hist.index, y=ma200d.values, name="متوسط 200 يوم", mode="lines",
                             line=dict(color="#4DA3FF", width=1.5, dash="dot"),
                             hovertemplate="$%{y:,.0f}<extra>200 يوم</extra>"))
    fig.add_trace(go.Scatter(x=hist.index, y=ma200w.values, name="متوسط 200 أسبوع", mode="lines",
                             line=dict(color="#2BD67B", width=2.4),
                             hovertemplate="$%{y:,.0f}<extra>200 أسبوع</extra>"))
    start = hist.index[0]
    for stamp in config.KNOWN_HALVINGS.values():
        day = pd.Timestamp(stamp[:10])
        if day >= start:
            fig.add_vline(x=day, line=dict(color="#FFB020", width=1, dash="dash"))
            fig.add_annotation(x=day, y=1.02, yref="paper", text="تنصيف", showarrow=False,
                               font=dict(color="#FFB020", size=12))
    fig.update_layout(
        template="plotly_dark", height=430, hovermode="x unified",
        paper_bgcolor="#0D131A", plot_bgcolor="#0D131A",
        margin=dict(l=12, r=12, t=56, b=12),
        title=dict(text="سعر البيتكوين مع متوسط 200 يوم و200 أسبوع (مقياس لوغاريتمي)", x=1, xanchor="right",
                   font=dict(size=16, color="#F3F6F9")),
        legend=dict(orientation="h", x=1, xanchor="right", y=1.0, yanchor="bottom", bgcolor="rgba(0,0,0,0)"),
        font=dict(family="IBM Plex Sans Arabic, sans-serif", color="#F3F6F9"),
        xaxis=dict(gridcolor="#1F2B38", showspikes=True, spikecolor="#9AA8B6"),
        yaxis=dict(type="log", gridcolor="#1F2B38", tickprefix="$", tickformat="~s"),
    )
    try:
        st.plotly_chart(fig, width="stretch", config={"displayModeBar": False})
    except TypeError:  # older Streamlit
        st.plotly_chart(fig, use_container_width=True, config={"displayModeBar": False})


html(ui.CSS)


@st.fragment(run_every=config.REFRESH_SECONDS)
def dashboard() -> None:
    head, action = st.columns([5, 1], vertical_alignment="bottom")
    with action:
        force = st.button("تحديث الآن ↻", help="يتجاوز الذاكرة المؤقتة ويطلب كل المصادر من جديد")

    with st.spinner("جلب البيانات المباشرة…"):
        data = collect_all(get_cache(), force=force)
    now = datetime.now(UTC)
    metrics, ctx = build_metrics(data, now)
    signal = decide(metrics)
    phase = cycle_phase(ctx)

    with head:
        html(ui.header(data, now))
    html(ui.signal_bar(signal, ctx))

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

    price_chart(ctx)
    html(ui.data_table(metrics, now))

    with st.expander("كيف تُحسب الإشارة · Methodology"):
        html(ui.methodology())
    failures = [f for f in data.values() if f.error]
    if failures:
        with st.expander(f"سجل أخطاء المصادر ({len(failures)})"):
            for fetched in failures:
                st.code(f"[{fetched.key}] {fetched.status}: {fetched.error}", language=None)
    html(ui.footer())


dashboard()
