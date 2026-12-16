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
_ORDER = ['config', 'http', 'cache', 'sources', 'opps', 'engine', 'metrics', 'collect', 'ui', 'v51', 'feed', 'ui_v51', 'store', 'cycles', 'ui_cycles', 'bonds', 'lab', 'risk', 'ui_lab', 'ui_bonds', 'scenarios', 'ui_scenarios', 'ui_opps']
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
    # new-opportunities screen: about 70 requests and a minute of work, so every 6 hours
    "opps": 21600,
    "derivs": 900,
    # cycles tab: weekly and monthly series change slowly
    "gold_hist": 3 * 3600,
    "miners": 6 * 3600,
    "btc_long": 12 * 3600,
    "fng_all": 6 * 3600,
    "walcl": 12 * 3600, "tga": 12 * 3600, "rrp": 6 * 3600, "ecb": 12 * 3600, "boj": 24 * 3600,
    "eurusd": 12 * 3600, "usdjpy": 12 * 3600, "m2": 24 * 3600, "cfnai": 24 * 3600, "sahm": 24 * 3600,
    "t10y3m": 6 * 3600, "t10y2y": 6 * 3600, "claims": 12 * 3600, "vix": 3 * 3600, "spx": 3 * 3600,
    "nfci": 12 * 3600,
    "cu_au": 3 * 3600,
    "alts": 3 * 3600,
    "curve": 3 * 3600, "move": 3 * 3600, "credit": 3 * 3600, "ig": 12 * 3600, "tp": 12 * 3600,
    "real_hist": 12 * 3600,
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


# ------------------------------------------------------------------ the reader's clock (Norway)
LOCAL_TZ = "Europe/Oslo"
LOCAL_LABEL = "بتوقيت النرويج"
AR_MONTHS = ("يناير", "فبراير", "مارس", "أبريل", "مايو", "يونيو", "يوليو", "أغسطس", "سبتمبر", "أكتوبر", "نوفمبر", "ديسمبر")


def _eu_offset_hours(dt_utc) -> int:
    """Central European time without a tz database: +2 from the last Sunday of March 01:00 UTC
    to the last Sunday of October 01:00 UTC, +1 otherwise."""
    from datetime import datetime, timedelta, timezone

    def last_sunday(year, month):                # month is 3 or 10: the last day of the month, back to Sunday
        d = datetime(year, month + 1, 1, 1, tzinfo=timezone.utc) - timedelta(days=1)
        return d - timedelta(days=(d.weekday() + 1) % 7)

    y = dt_utc.year
    return 2 if last_sunday(y, 3) <= dt_utc < last_sunday(y, 10) else 1


def to_local(dt):
    """A UTC datetime (or ISO text) on the reader's clock."""
    from datetime import datetime, timedelta, timezone

    if dt is None:
        return None
    if isinstance(dt, str):
        try:
            dt = datetime.fromisoformat(dt.replace("Z", "+00:00"))
        except ValueError:
            return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    try:
        from zoneinfo import ZoneInfo

        return dt.astimezone(ZoneInfo(LOCAL_TZ))
    except Exception:  # noqa: BLE001 - no tz database: the EU rule gives the same answer for Norway
        utc = dt.astimezone(timezone.utc)
        return utc.astimezone(timezone(timedelta(hours=_eu_offset_hours(utc))))


def ar_date(d) -> str:
    """16 ديسمبر 2026 (a date, datetime or YYYY-MM-DD text)."""
    from datetime import date

    if d is None or d == "":
        return "—"
    if isinstance(d, str):
        try:
            d = date.fromisoformat(d[:10])
        except ValueError:
            return d
    return f"{d.day} {AR_MONTHS[d.month - 1]} {d.year}"


def local_stamp(dt, with_date: bool = True, seconds: bool = False) -> str:
    """'16 ديسمبر 2026 · 13:00' on the reader's clock; '—' when unknown."""
    loc = to_local(dt)
    if loc is None:
        return "—"
    clock = loc.strftime("%H:%M:%S" if seconds else "%H:%M")
    return f"{ar_date(loc.date())} · {clock}" if with_date else clock


def ago_ar(dt, now) -> str:
    """'منذ 25 دقيقة' / 'منذ 3 ساعات' / 'منذ يومين'."""
    from datetime import datetime, timezone

    if isinstance(dt, str):
        try:
            dt = datetime.fromisoformat(dt.replace("Z", "+00:00"))
        except ValueError:
            return ""
    if dt is None:
        return ""
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    mins = max(0, int((now - dt).total_seconds() // 60))
    if mins < 1:
        return "الآن"
    if mins < 60:
        return "منذ دقيقة" if mins == 1 else "منذ دقيقتين" if mins == 2 else f"منذ {mins} دقيقة" if mins > 10 else f"منذ {mins} دقائق"
    hours = mins // 60
    if hours < 24:
        return "منذ ساعة" if hours == 1 else "منذ ساعتين" if hours == 2 else f"منذ {hours} ساعة" if hours > 10 else f"منذ {hours} ساعات"
    days = hours // 24
    return "منذ يوم" if days == 1 else "منذ يومين" if days == 2 else f"منذ {days} يوماً" if days > 10 else f"منذ {days} أيام"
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
import threading
import time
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


def yahoo_history(symbol: str, range_: str = "5y", interval: str = "1d", adjusted: bool = False) -> list[list]:
    data = get_json(
        f"https://query1.finance.yahoo.com/v8/finance/chart/{symbol}",
        params={"range": range_, "interval": interval, "includePrePost": "false"},
    )
    return parse_yahoo_chart(data, adjusted)


def parse_yahoo_chart(data: dict, adjusted: bool = False) -> list[list]:
    """Daily closes. adjusted=True uses dividend-adjusted closes when Yahoo sends them (for bond funds)."""
    chart = data.get("chart") or {}
    if chart.get("error"):
        raise ValueError(str(chart["error"]))
    result = chart["result"][0]
    stamps = result.get("timestamp") or []
    indicators = result.get("indicators", {})
    closes = (indicators.get("quote") or [{}])[0].get("close") or []
    if adjusted:
        adj = (indicators.get("adjclose") or [{}])[0].get("adjclose") or []
        if len(adj) == len(stamps) and any(x is not None for x in adj):
            closes = adj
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
# FRED can be slow or unreachable from cloud servers. At most 3 requests go at once, and after a
# connection failure every FRED call fails at once for 15 minutes so the backups answer quickly.
_FRED_GATE = threading.BoundedSemaphore(3)
_FRED_STATE = {"down_until": 0.0, "why": ""}
FRED_TIMEOUT = (4, 10)


def fred_series(series_id: str, years: int = 3) -> list[list]:
    if time.monotonic() < _FRED_STATE["down_until"]:
        raise ConnectionError(f"FRED skipped: unreachable a few minutes ago ({_FRED_STATE['why']})")
    start = _start(365 * years)
    key = secret("FRED_API_KEY")
    try:
        with _FRED_GATE:
            if key:
                data = get_json(
                    "https://api.stlouisfed.org/fred/series/observations",
                    params={"series_id": series_id, "api_key": key, "file_type": "json", "observation_start": start},
                    timeout=FRED_TIMEOUT,
                )
                rows = parse_fred_json(data)
            else:
                text = get_text("https://fred.stlouisfed.org/graph/fredgraph.csv",
                                params={"id": series_id, "cosd": start}, timeout=FRED_TIMEOUT)
                rows = parse_fred_csv(text)
    except Exception as exc:  # noqa: BLE001 - any network failure trips the breaker
        if not isinstance(exc, ValueError):
            _FRED_STATE.update(down_until=time.monotonic() + 900, why=type(exc).__name__)
        raise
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


# pax-gold is a token backed by one troy ounce of London gold: a free, 24/7 gold price.
PORTFOLIO_COINS = ("bitcoin", "ethereum", "chainlink", "solana", "tether", "usd-coin", "pax-gold")


# Tokens the new-opportunities tab shows (set by the app when it draws the tab): their live prices ride the same
# price-bar call, so they cost no extra request.
EXTRA_IDS: list[str] = []


def coingecko_markets(ids=PORTFOLIO_COINS) -> dict:
    ids = tuple(ids) + tuple(i for i in EXTRA_IDS[:40] if i not in ids)
    data = get_json(
        "https://api.coingecko.com/api/v3/coins/markets",
        params={"vs_currency": "usd", "ids": ",".join(ids), "price_change_percentage": "24h,7d,30d,1y",
                "sparkline": "true", "per_page": 250},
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
                              "change_30d": _float(row.get("price_change_percentage_30d_in_currency")),
                              "change_1y": _float(row.get("price_change_percentage_1y_in_currency")),
                              "high_24h": _float(row.get("high_24h")), "low_24h": _float(row.get("low_24h")),
                              "mcap": _float(row.get("market_cap")),
                              "spark": [round(v, 6) for v in spark if v is not None], "as_of": now,
                              "change_basis": "24h"}
    if not out:
        raise ValueError("no coin prices")
    return out


KRAKEN_PAIRS = {"XBTUSD": "bitcoin", "ETHUSD": "ethereum", "SOLUSD": "solana", "LINKUSD": "chainlink",
                "USDTUSD": "tether", "USDCUSD": "usd-coin", "PAXGUSD": "pax-gold"}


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


# ---------------------------------------------------------------- Cycles: gold, miners, long history
def coinmetrics_gold() -> list[list]:
    """Daily gold price from PAX Gold (one token = one troy ounce), since late 2019."""
    data = get_json(
        f"{COINMETRICS}/timeseries/asset-metrics",
        params={"assets": "paxg", "metrics": "PriceUSD", "frequency": "1d", "start_time": "2019-09-01",
                "page_size": 10000},
    )
    return parse_coinmetrics(data, "PriceUSD")


def coingecko_gold_365() -> list[list]:
    data = get_json(
        "https://api.coingecko.com/api/v3/coins/pax-gold/market_chart",
        params={"vs_currency": "usd", "days": "365", "interval": "daily"},
        headers=_coingecko_headers(),
    )
    return parse_coingecko_chart(data)


def coinmetrics_miners(days: int = 800) -> list[list]:
    """Network hash rate (TH/s) and miners' daily issuance in USD: [[day, hashrate, issuance_usd], ...]."""
    data = get_json(
        f"{COINMETRICS}/timeseries/asset-metrics",
        params={"assets": "btc", "metrics": "HashRate,IssTotUSD", "frequency": "1d",
                "start_time": _start(days), "page_size": 10000},
    )
    return parse_coinmetrics_miners(data)


def parse_coinmetrics_miners(data: dict) -> list[list]:
    rows = {}
    for row in data.get("data", []):
        day = str(row.get("time") or "")[:10]
        hashrate, issued = _float(row.get("HashRate")), _float(row.get("IssTotUSD"))
        if day and (hashrate is not None or issued is not None):
            rows[day] = [day, None if hashrate is None else round(hashrate, 1),
                         None if issued is None else round(issued, 0)]
    if not rows:
        raise ValueError("no Coin Metrics miner rows")
    return [rows[d] for d in sorted(rows)]


def coinmetrics_long() -> list[list]:
    """Every daily close and MVRV since July 2010, for the historical test of the constitution's signal."""
    data = get_json(
        f"{COINMETRICS}/timeseries/asset-metrics",
        params={"assets": "btc", "metrics": "PriceUSD,CapMVRVCur", "frequency": "1d",
                "start_time": "2010-07-18", "page_size": 10000},
    )
    rows = parse_coinmetrics_daily(data)
    return [[d, round(c, 2), None if m is None else round(m, 4)] for d, c, m in rows]


def alternative_fng_all() -> list[list]:
    """The whole Fear & Greed history (it starts in February 2018)."""
    return parse_fng_history(get_json("https://api.alternative.me/fng/", params={"limit": 0, "format": "json"}))


def coinmetrics_alts(days: int = 800) -> dict[str, list[list]]:
    """Daily closes for ETH, SOL and LINK: {"eth": [[day, close], ...], ...}."""
    data = get_json(
        f"{COINMETRICS}/timeseries/asset-metrics",
        params={"assets": "eth,sol,link", "metrics": "PriceUSD", "frequency": "1d",
                "start_time": _start(days), "page_size": 10000},
    )
    return parse_coinmetrics_alts(data)


def parse_coinmetrics_alts(data: dict) -> dict[str, list[list]]:
    out: dict[str, dict[str, float]] = {}
    for row in data.get("data", []):
        asset, value = str(row.get("asset") or ""), _float(row.get("PriceUSD"))
        if asset and value is not None and row.get("time"):
            out.setdefault(asset, {})[str(row["time"])[:10]] = value
    if not out:
        raise ValueError("no Coin Metrics rows for eth, sol, link")
    return {asset: _sorted_series(points) for asset, points in out.items()}


# FRED series behind the money cycle, the economic cycle and risk appetite: key -> (series id, years)
FRED_CYCLES = {
    "walcl": ("WALCL", 3),          # Fed total assets, $ millions, weekly (Wednesday)
    "tga": ("WTREGEN", 3),          # Treasury General Account, $ millions, weekly
    "rrp": ("RRPONTSYD", 3),        # overnight reverse repo, $ billions, daily
    "ecb": ("ECBASSETSW", 3),       # ECB total assets, EUR millions, weekly
    "boj": ("JPNASSETS", 3),        # Bank of Japan total assets, 100 million yen, monthly
    "eurusd": ("DEXUSEU", 3),       # US dollars per euro, daily
    "usdjpy": ("DEXJPUS", 3),       # yen per US dollar, daily
    "m2": ("M2SL", 3),              # US M2 money stock, $ billions, monthly
    "cfnai": ("CFNAIMA3", 3),       # Chicago Fed National Activity Index, 3-month average; 0 = trend growth
    "sahm": ("SAHMREALTIME", 3),    # Sahm rule recession indicator, real time, pct points
    "t10y3m": ("T10Y3M", 3),        # 10-year minus 3-month Treasury, pct points, daily
    "t10y2y": ("T10Y2Y", 3),        # 10-year minus 2-year Treasury, pct points, daily
    "claims": ("ICSA", 3),          # initial jobless claims, weekly
    "vix": ("VIXCLS", 2),           # CBOE volatility index, daily
    "spx": ("SP500", 2),            # S&P 500 index, daily
    "nfci": ("NFCI", 2),            # Chicago Fed financial conditions; above 0 = tighter than average
}


# ---------------------------------------------------------------- Official backups for FRED series
_MEMO: dict = {}
_MEMO_LOCK = threading.Lock()


def _memo(key: str, ttl: float, fn):
    """Share one download between providers that need the same file (e.g. the Treasury curve)."""
    with _MEMO_LOCK:
        hit = _MEMO.get(key)
        if hit and time.monotonic() - hit[0] < ttl:
            return hit[1]
    value = fn()
    with _MEMO_LOCK:
        _MEMO[key] = (time.monotonic(), value)
    return value


def _us_day(text: str) -> str:
    month, day, year = text.strip().split("/")
    return f"{int(year):04d}-{int(month):02d}-{int(day):02d}"


def parse_treasury_csv(text: str) -> dict[str, dict[str, float]]:
    """Treasury daily curve CSV -> {column: {day: value}}; dates are MM/DD/YYYY, newest first."""
    reader = csv.reader(io.StringIO(text))
    header = next(reader, None)
    if not header or header[0].strip().lower() != "date":
        raise ValueError("unexpected Treasury CSV")
    cols: dict[str, dict[str, float]] = {h.strip(): {} for h in header[1:]}
    for record in reader:
        if not record or not record[0].strip():
            continue
        try:
            day = _us_day(record[0])
        except ValueError:
            continue
        for name, cell in zip(header[1:], record[1:]):
            value = _float(cell)
            if value is not None:
                cols[name.strip()][day] = value
    return cols


def treasury_curve(kind: str = "daily_treasury_yield_curve", years: int = 2) -> dict[str, dict[str, float]]:
    def load():
        this_year = datetime.now(UTC).year
        merged: dict[str, dict[str, float]] = {}
        for year in range(this_year - years + 1, this_year + 1):
            url = (f"https://home.treasury.gov/resource-center/data-chart-center/interest-rates/"
                   f"daily-treasury-rates.csv/{year}/all?type={kind}&field_tdr_date_value={year}&page&_format=csv")
            for name, points in parse_treasury_csv(get_text(url)).items():
                merged.setdefault(name.upper(), {}).update(points)
        if not any(merged.values()):
            raise ValueError("no Treasury rates")
        return merged
    return _memo(f"treasury:{kind}:{years}", 600, load)


def treasury_series(column: str, minus: str | None = None, kind: str = "daily_treasury_yield_curve") -> list[list]:
    """One maturity of the official Treasury curve, or the spread between two (e.g. 10 Yr minus 3 Mo)."""
    cols = treasury_curve(kind)
    a = cols.get(column.upper()) or {}
    if minus:
        b = cols.get(minus.upper()) or {}
        points = {d: round(a[d] - b[d], 2) for d in a if d in b}
    else:
        points = dict(a)
    if not points:
        raise ValueError(f"Treasury {column}: no rows")
    return _sorted_series(points)


def nyfed_effr(days: int = 800) -> list[list]:
    """Effective federal funds rate from the New York Fed (the source behind FRED's DFF)."""
    data = get_json(f"https://markets.newyorkfed.org/api/rates/unsecured/effr/last/{days}.json")
    return parse_nyfed_effr(data)


def parse_nyfed_effr(data: dict) -> list[list]:
    points = {}
    for row in data.get("refRates") or []:
        value = _float(row.get("percentRate"))
        if value is not None and row.get("effectiveDate"):
            points[str(row["effectiveDate"])[:10]] = value
    if not points:
        raise ValueError("no EFFR rows")
    return _sorted_series(points)


def nyfed_rrp(days: int = 1100) -> list[list]:
    """Overnight reverse repo accepted at the New York Fed, in $ billions (like FRED's RRPONTSYD)."""
    data = get_json("https://markets.newyorkfed.org/api/rp/reverserepo/propositions/search.json",
                    params={"startDate": _start(days), "endDate": datetime.now(UTC).strftime("%Y-%m-%d")})
    return parse_nyfed_rrp(data)


def parse_nyfed_rrp(data: dict) -> list[list]:
    points: dict[str, float] = {}
    for op in ((data.get("repo") or {}).get("operations") or []):
        if "reverse" not in str(op.get("operationType", "reverse")).lower():
            continue
        value = _float(op.get("totalAmtAccepted"))
        day = str(op.get("operationDate") or "")[:10]
        if value is not None and day:
            points[day] = points.get(day, 0.0) + value / 1e9
    if not points:
        raise ValueError("no reverse repo rows")
    return _sorted_series(points)


def treasury_tga(days: int = 1100) -> list[list]:
    """Treasury General Account closing balance from the Daily Treasury Statement, in $ millions."""
    data = get_json(
        "https://api.fiscaldata.treasury.gov/services/api/fiscal_service/v1/accounting/dts/operating_cash_balance",
        params={"filter": f"record_date:gte:{_start(days)}", "sort": "record_date", "page[size]": 10000,
                "fields": "record_date,account_type,close_today_bal,open_today_bal"},
    )
    return parse_treasury_tga(data)


def parse_treasury_tga(data: dict) -> list[list]:
    points = {}
    for row in data.get("data") or []:
        kind = str(row.get("account_type") or "").lower()
        if "closing balance" not in kind:
            continue
        value = _float(row.get("close_today_bal"))
        if value is None:
            value = _float(row.get("open_today_bal"))  # newer statements keep the closing figure here
        if value is not None and row.get("record_date"):
            points[str(row["record_date"])[:10]] = value
    if not points:
        raise ValueError("no TGA rows")
    return _sorted_series(points)


def nyfed_soma(days: int = 1100) -> list[list]:
    """Securities the Fed holds (SOMA), $ millions: most of the Fed's balance sheet, a stand-in for WALCL."""
    data = get_json("https://markets.newyorkfed.org/api/soma/summary.json")
    return parse_nyfed_soma(data, _start(days))


def parse_nyfed_soma(data: dict, start: str = "0000") -> list[list]:
    points = {}
    for row in ((data.get("soma") or {}).get("summary") or []):
        day = str(row.get("asOfDate") or "")[:10]
        value = _float(row.get("total"))
        if day >= start and value is not None:
            points[day] = value / 1e6
    if not points:
        raise ValueError("no SOMA rows")
    return _sorted_series(points)


def chicagofed_csv(url: str, date_col: str, value_col: str) -> list[list]:
    return parse_chicagofed(get_text(url), date_col, value_col)


def parse_chicagofed(text: str, date_col: str, value_col: str) -> list[list]:
    reader = csv.DictReader(io.StringIO(text))
    points = {}
    for row in reader:
        raw, value = (row.get(date_col) or "").strip(), _float(row.get(value_col))
        if not raw or value is None:
            continue
        if "/" in raw and len(raw.split("/")) == 2:          # CFNAI: 2026/10
            year, month = raw.split("/")
            day = f"{int(year):04d}-{int(month):02d}-01"
        else:                                                # NFCI: 12/05/2026
            day = _us_day(raw)
        points[day] = value
    if not points:
        raise ValueError(f"no {value_col} rows")
    return _sorted_series(points)


def chicagofed_cfnai() -> list[list]:
    return chicagofed_csv("https://www.chicagofed.org/-/media/publications/cfnai/cfnai-data-series-csv.csv",
                          "Date", "CFNAI_MA3")


def chicagofed_nfci() -> list[list]:
    return chicagofed_csv("https://www.chicagofed.org/-/media/publications/nfci/nfci-data-series-csv.csv",
                          "Friday_of_Week", "NFCI")


def bls_series(series_id: str) -> list[list]:
    """Monthly BLS series (public API v1, no key, about three years)."""
    return parse_bls(get_json(f"https://api.bls.gov/publicAPI/v1/timeseries/data/{series_id}"))


def parse_bls(data: dict) -> list[list]:
    if str(data.get("status", "")).upper() not in ("REQUEST_SUCCEEDED", ""):
        raise ValueError(f"BLS: {data.get('status')} {data.get('message')}")
    series = ((data.get("Results") or {}).get("series") or [{}])[0]
    points = {}
    for row in series.get("data") or []:
        period, value = str(row.get("period") or ""), _float(row.get("value"))
        if period.startswith("M") and period != "M13" and value is not None:
            points[f"{int(row['year']):04d}-{int(period[1:]):02d}-01"] = value
    if not points:
        raise ValueError("no BLS rows")
    return _sorted_series(points)


def sahm_from_unemployment(rows: list[list]) -> list[list]:
    """Sahm rule from the unemployment rate: 3-month average minus its lowest 3-month average in the prior 12 months."""
    values = [v for _, v in rows]
    out = {}
    ma3 = [None if i < 2 else sum(values[i - 2:i + 1]) / 3 for i in range(len(values))]
    for i in range(14, len(values)):
        prior = [m for m in ma3[i - 12:i] if m is not None]
        if ma3[i] is not None and prior:
            out[rows[i][0]] = round(ma3[i] - min(prior), 2)
    if not out:
        raise ValueError("not enough unemployment history for the Sahm rule")
    return _sorted_series(out)


def sahm_bls() -> list[list]:
    return sahm_from_unemployment(bls_series("LNS14000000"))


def frankfurter_fx(symbol: str, invert: bool, days: int = 1100) -> list[list]:
    """ECB reference rates via Frankfurter. invert=True gives USD per unit (like DEXUSEU)."""
    data = get_json(f"https://api.frankfurter.dev/v1/{_start(days)}..", params={"from": "USD", "to": symbol})
    points = {}
    for day, row in (data.get("rates") or {}).items():
        value = _float((row or {}).get(symbol))
        if value:
            points[str(day)[:10]] = 1 / value if invert else value
    if not points:
        raise ValueError(f"no USD/{symbol} rates")
    return _sorted_series(points)


def copper_gold_yahoo() -> list[list]:
    """Copper (USD/lb) divided by gold (USD/oz), x1000: rises when markets expect growth, falls on fear."""
    copper = dict((d, v) for d, v in yahoo_history("HG=F", "2y", "1d"))
    gold = dict((d, v) for d, v in yahoo_history("GC=F", "2y", "1d"))
    points = {d: round(copper[d] / gold[d] * 1000, 4) for d in copper if d in gold and gold[d]}
    if not points:
        raise ValueError("no copper/gold overlap")
    return _sorted_series(points)


# ---------------------------------------------------------------- Bond market
def treasury_years(kind: str, first_year: int) -> dict[str, dict[str, float]]:
    """Every year of a Treasury curve since first_year. Past years never change, so they are kept a week."""
    from concurrent.futures import ThreadPoolExecutor

    this_year = datetime.now(UTC).year

    def one(year):
        url = (f"https://home.treasury.gov/resource-center/data-chart-center/interest-rates/"
               f"daily-treasury-rates.csv/{year}/all?type={kind}&field_tdr_date_value={year}&page&_format=csv")
        ttl = 600 if year == this_year else 7 * 86400
        return _memo(f"treasury-year:{kind}:{year}", ttl, lambda: parse_treasury_csv(get_text(url)))

    merged: dict[str, dict[str, float]] = {}
    with ThreadPoolExecutor(max_workers=4) as pool:
        for cols in pool.map(one, range(first_year, this_year + 1)):
            for name, points in cols.items():
                merged.setdefault(name.upper(), {}).update(points)
    if not any(merged.values()):
        raise ValueError("no Treasury history")
    return merged


def treasury_bonds() -> dict[str, list[list]]:
    """3-month, 2-, 10- and 30-year Treasury yields for the last two years."""
    cols = treasury_curve()
    out = {name: _sorted_series(cols[name]) for name in ("3 MO", "2 YR", "10 YR", "30 YR") if cols.get(name)}
    if "10 YR" not in out or "2 YR" not in out:
        raise ValueError("Treasury curve without 2Y or 10Y")
    return out


def fred_bonds() -> dict[str, list[list]]:
    out = {"3 MO": fred_series("DGS3MO", 2), "2 YR": fred_series("DGS2", 2), "10 YR": fred_series("DGS10", 2)}
    try:
        out["30 YR"] = fred_series("DGS30", 2)
    except Exception:  # noqa: BLE001 - the 30-year is optional
        pass
    return out


def real_yield_history(first_year: int = 2015) -> list[list]:
    """Real 10-year Treasury yield, daily since first_year (for the Strategy Lab's bond rules)."""
    cols = treasury_years("daily_treasury_real_yield_curve", first_year)
    points = cols.get("10 YR") or {}
    if not points:
        raise ValueError("no real-yield history")
    return _sorted_series(points)


def credit_proxy(range_: str = "10y") -> list[list]:
    """High-yield bonds against Treasuries: HYG ÷ IEF, dividend-adjusted, x100.

    It falls when investors demand more to lend to risky companies (credit spreads widen)."""
    hyg = dict((d, v) for d, v in yahoo_history("HYG", range_, "1d", adjusted=True))
    ief = dict((d, v) for d, v in yahoo_history("IEF", range_, "1d", adjusted=True))
    points = {d: round(hyg[d] / ief[d] * 100, 4) for d in hyg if d in ief and ief[d]}
    if len(points) < 30:
        raise ValueError("not enough HYG/IEF overlap")
    return _sorted_series(points)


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
# radar/opps.py
# ======================================================================
_SOURCES['opps'] = r'''"""Top new opportunities: an institutional screen and watchlist for the high-risk sleeve. Not a buy list.

It never buys or sells, and nothing here changes a rule in the Today tab. A token that passes is a candidate
for research after the constitution's 30-day cooling period, within the high-risk sleeve (5% under V5.1),
bought only when the sleeve's cash reaches 150 dollars.

Funnel (every number keeps its source; a missing core number is never scored as neutral)
1. Universe: the 200 protocols with the most revenue over 30 days (DefiLlama /overview/fees), grouped by parent
   protocol (one token), without CEXs, stablecoin issuers, liquid staking or restaking derivatives, chains, and
   without the portfolio's own assets (BTC, ETH, SOL, LINK).
2. Bulk gates: holders revenue over 30 days above zero; fees over 30 days of 50,000 dollars or more; no exploit in
   the last 90 days (DefiLlama /hacks); TVL not down 40% in 30 days and, for TVL businesses, at least 5 million.
3. Per protocol (DefiLlama /summary/fees, the 60 largest survivors): the token (gecko_id), at least 6 months of
   revenue, and the revenue turn (last 90 days over the 90 before; 1.3x or more is an inflection).
4. Market gates (CoinGecko /coins/markets, one call): 24h volume of 500,000 dollars or more; volume / market cap
   between 0.1% and 100%; market cap / FDV and circulating / total supply of 15% or more.
5. Deep check (CoinGecko price history, the 25 best so far): the price over 90 days, the distance from the 200-day
   average, and the measured dilution: circulating supply = market cap / price each day, its growth over 180 days.
   Net yield = holders revenue per year / market cap − yearly supply growth. Rejected when negative, and when
   revenue fell more than 30% in 90 days while the price fell too (a falling knife).
6. Coverage and audit gates: a token missing any core field, or with no audit on DefiLlama, is watch-only and
   cannot enter the top 10.
7. Score out of 100, each part shown: revenue and accrual 30, tokenomics and dilution 20, revenue quality 15,
   liquidity and access 15, valuation divergence 10, revenue inflection 10.

The ranking is a research priority, not an expected return: a fair backtest is impossible because dead tokens
disappear from the data (survivorship).
"""
from __future__ import annotations

import math
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta, timezone

from . import http
from .config import secret

UTC = timezone.utc
LLAMA = "https://api.llama.fi"
CG = "https://api.coingecko.com/api/v3"
BIG_TIMEOUT = (8, 60)

UNIVERSE = 200
DEEP_LLAMA = 60
DEEP_CG = 25
TOP = 10
HR_BUY_AT = 150.0
CG_PAUSE = 2.2          # seconds between CoinGecko history calls: under 30 a minute, the Demo plan's limit

EXCLUDE_CATEGORIES = {"CEX", "Stablecoin Issuer", "Stablecoins", "Liquid Staking", "Liquid Restaking", "Restaked BTC",
                      "Chain", "Wallets"}
CORE_GECKO = {"bitcoin", "ethereum", "solana", "chainlink", "wrapped-bitcoin", "weth", "staked-ether"}
CORE_SYMBOLS = {"BTC", "ETH", "SOL", "LINK", "WBTC", "WETH", "STETH"}
STABLE_SYMBOLS = {"USDT", "USDC", "DAI", "USDS", "USDE", "FDUSD", "PYUSD", "USD1", "TUSD", "FRAX", "GHO", "CRVUSD", "RLUSD"}
TVL_CATEGORIES = {"Dexs", "Lending", "Derivatives", "Yield", "Yield Aggregator", "CDP", "Options", "Liquidity manager",
                  "Restaking", "Basis Trading", "RWA", "Insurance", "Bridge", "Cross Chain", "Perps", "Synthetics"}

MIN_FEES_30D = 50_000
MIN_VOLUME = 500_000
MIN_REVENUE_DAYS = 182
INFLECTION = 1.3
KNIFE_REVENUE = -0.30
KILL_REVENUE = -0.50
TVL_DROP = -0.40
MIN_TVL = 5_000_000
MIN_RATIO = 0.15
DEEP_RESEARCH_SCORE = 60

CORE_FIELDS = (("hr30", "عائد الحائزين 30 يوماً"), ("fees30", "الرسوم 30 يوماً"), ("age_days", "عمر الإيراد"),
               ("inflection", "انعطاف الإيراد"), ("mc", "القيمة السوقية"), ("fdv", "القيمة المخففة بالكامل"),
               ("volume", "حجم التداول"), ("price_chg_90", "تغير السعر 90 يوماً"), ("dilution", "التضخم المقاس"))

SOURCES = {
    "fees": "DefiLlama /overview/fees", "revenue": "DefiLlama /overview/fees (dailyRevenue)",
    "hr": "DefiLlama /overview/fees (dailyHoldersRevenue)", "summary": "DefiLlama /summary/fees",
    "protocols": "DefiLlama /protocols", "lite": "DefiLlama /lite/protocols2", "hacks": "DefiLlama /hacks",
    "markets": "CoinGecko /coins/markets", "chart": "CoinGecko /coins/{id}/market_chart",
    "kraken": "Kraken AssetPairs", "coinbase": "Coinbase Exchange products",
}


# ------------------------------------------------------------------ small helpers
def _f(x) -> float | None:
    try:
        v = float(x)
    except (TypeError, ValueError):
        return None
    return v if math.isfinite(v) else None


def _clip(x: float, lo: float = 0.0, hi: float = 1.0) -> float:
    return max(lo, min(hi, x))


def _pctile(values: dict[str, float | None]) -> dict[str, float]:
    """Percentile rank (0..1) of each value among the known ones."""
    known = sorted(v for v in values.values() if v is not None)
    out = {}
    for k, v in values.items():
        if v is None or not known:
            continue
        below = sum(1 for x in known if x < v)
        equal = sum(1 for x in known if x == v)
        out[k] = (below + 0.5 * equal) / len(known)
    return out


def _title(slug: str) -> str:
    return " ".join(w.capitalize() for w in slug.replace("parent#", "").split("-"))


# ------------------------------------------------------------------ 1. universe from the bulk lists
def entities(fees_rows, rev_rows, hr_rows) -> list[dict]:
    """Fee-list rows grouped into one entity per token (parent protocol when there is one)."""
    rows: dict[str, dict] = {}
    for kind, data in (("fees", fees_rows), ("rev", rev_rows), ("hr", hr_rows)):
        for r in data or []:
            if not isinstance(r, dict):
                continue
            pid = str(r.get("defillamaId") or r.get("id") or r.get("slug") or r.get("name") or "")
            if not pid:
                continue
            row = rows.setdefault(pid, {"id": pid, "name": r.get("displayName") or r.get("name"), "slug": r.get("slug"),
                                        "parent": r.get("parentProtocol"), "category": r.get("category"),
                                        "type": r.get("protocolType"), "fees30": None, "rev30": None, "hr30": None})
            row[{"fees": "fees30", "rev": "rev30", "hr": "hr30"}[kind]] = _f(r.get("total30d"))
            for k in ("parent", "category", "type", "slug"):
                if not row.get(k) and r.get({"parent": "parentProtocol", "type": "protocolType"}.get(k, k)):
                    row[k] = r.get({"parent": "parentProtocol", "type": "protocolType"}.get(k, k))
    groups: dict[str, dict] = {}
    for row in rows.values():
        key = row["parent"] or f"dl:{row['id']}"
        g = groups.setdefault(key, {"key": key, "slug": (row["parent"] or "").replace("parent#", "") or row["slug"],
                                    "name": _title(row["parent"]) if row["parent"] else row["name"],
                                    "children": [], "child_slugs": [], "fees30": None, "rev30": None, "hr30": None,
                                    "category": None, "_top": -1.0, "type": row["type"]})
        g["children"].append(row["id"])
        if row.get("slug"):
            g["child_slugs"].append((row["rev30"] or row["fees30"] or 0.0, row["slug"]))
        for k in ("fees30", "rev30", "hr30"):
            if row[k] is not None:
                g[k] = (g[k] or 0.0) + row[k]
        weight = row["rev30"] if row["rev30"] is not None else (row["fees30"] or 0.0)
        if weight > g["_top"]:
            g["_top"], g["category"] = weight, row["category"]
            if row["type"]:
                g["type"] = row["type"]
    out = []
    for g in groups.values():
        g.pop("_top", None)
        g["child_slugs"] = [slug for _, slug in sorted(g["child_slugs"], key=lambda x: -x[0])]
        out.append(g)
    return out


_EXCLUDE_LOWER = {c.lower() for c in EXCLUDE_CATEGORIES}
_EXCLUDE_WORDS = ("cex", "stablecoin", "liquid staking", "liquid restaking", "restaked")
_STABLE_ISSUERS = ("tether", "circle", "paxos", "first digital", "paypal usd", "ripple usd")


def out_of_scope(g: dict) -> bool:
    """CEXs, stablecoin issuers, liquid staking and restaking derivatives and chains, by category or name."""
    cat = str(g.get("category") or "").lower()
    name = str(g.get("name") or "").lower()
    return (g.get("type") == "chain" or cat in _EXCLUDE_LOWER or any(w in cat for w in _EXCLUDE_WORDS)
            or name.endswith(" cex") or any(name.startswith(w) for w in _STABLE_ISSUERS))


def universe(groups: list[dict]) -> tuple[list[dict], list[dict]]:
    """The 200 largest by 30-day revenue after the category exclusions, and the excluded ones."""
    kept, excluded = [], []
    for g in groups:
        if out_of_scope(g):
            excluded.append({**g, "reason": f"خارج النطاق ({g.get('category') or 'سلسلة'})"})
        else:
            kept.append(g)
    kept.sort(key=lambda g: -(g["rev30"] or 0.0))
    return kept[:UNIVERSE], excluded


# ------------------------------------------------------------------ 2. bulk gates
def index_protocols(protocols, lite) -> dict[str, dict]:
    """Per DefiLlama id: audits, gecko id, symbol, listing date and TVL now / a month ago."""
    out: dict[str, dict] = {}
    for p in protocols or []:
        if not isinstance(p, dict):
            continue
        pid = str(p.get("id") or p.get("defillamaId") or "")
        if not pid:
            continue
        audits = _f(p.get("audits")) or 0
        out[pid] = {"audited": bool(audits > 0 or p.get("audit_links")), "gecko": p.get("gecko_id"),
                    "symbol": p.get("symbol"), "listed": _f(p.get("listedAt")), "tvl": _f(p.get("tvl")), "tvl_m": None,
                    "parent": p.get("parentProtocol")}
    for p in lite or []:
        if not isinstance(p, dict):
            continue
        pid = str(p.get("defillamaId") or "")
        if not pid:
            continue
        e = out.setdefault(pid, {"audited": None, "gecko": None, "symbol": p.get("symbol"), "listed": _f(p.get("listedAt")),
                                 "tvl": None, "tvl_m": None, "parent": p.get("parentProtocol")})
        e["gecko"] = e["gecko"] or p.get("geckoId")
        e["tvl"] = e["tvl"] if e["tvl"] is not None else _f(p.get("tvl"))
        e["tvl_m"] = _f(p.get("tvlPrevMonth"))
    return out


def recent_hacks(hacks, now: datetime, days: int = 90) -> dict[str, dict]:
    """Exploits in the last `days`, by DefiLlama id and by parent id."""
    cut = (now - timedelta(days=days)).timestamp()
    out = {}
    for h in hacks or []:
        if not isinstance(h, dict) or (_f(h.get("date")) or 0) < cut:
            continue
        info = {"name": h.get("name"), "date": datetime.fromtimestamp(_f(h["date"]), UTC).date().isoformat(),
                "amount": _f(h.get("amount")), "technique": h.get("technique") or h.get("classification")}
        for k in (h.get("defillamaId"), h.get("parentProtocolId")):
            if k:
                out[str(k)] = info
    return out


def bulk_gates(g: dict, idx: dict, hacks: dict) -> str | None:
    """The first failed bulk gate, or None."""
    if not g.get("hr30") or g["hr30"] <= 0:
        return "لا عائد للحائزين (لا توزيع ولا شراء أو حرق)"
    if (g.get("fees30") or 0) < MIN_FEES_30D:
        return "رسوم 30 يوماً أقل من 50 ألف دولار"
    hit = hacks.get(g["key"]) or next((hacks[c] for c in g["children"] if c in hacks), None)
    if hit:
        return f"ثغرة خلال 90 يوماً ({hit['date']})"
    kids = [idx[c] for c in g["children"] if c in idx]
    tvl = sum(k["tvl"] for k in kids if k.get("tvl")) if any(k.get("tvl") for k in kids) else None
    tvl_m = sum(k["tvl_m"] for k in kids if k.get("tvl_m")) if any(k.get("tvl_m") for k in kids) else None
    g["tvl"], g["tvl_change_30"] = tvl, (tvl / tvl_m - 1) if tvl and tvl_m else None
    g["audited"] = any(k.get("audited") for k in kids) if kids else None
    g["gecko_hint"] = next((k["gecko"] for k in kids if k.get("gecko")), None)
    g["symbol_hint"] = next((k["symbol"] for k in kids if k.get("symbol") and k["symbol"] != "-"), None)
    listed = [k["listed"] for k in kids if k.get("listed")]
    g["listed"] = datetime.fromtimestamp(min(listed), UTC).date().isoformat() if listed else None
    if g["tvl_change_30"] is not None and g["tvl_change_30"] <= TVL_DROP:
        return "انهيار TVL بنسبة 40% أو أكثر في 30 يوماً"
    if g.get("category") in TVL_CATEGORIES and tvl is not None and tvl < MIN_TVL:
        return "TVL أقل من 5 ملايين دولار"
    return None


# ------------------------------------------------------------------ 3. revenue history per protocol
def revenue_profile(chart, today: date) -> dict:
    """Age of revenue, the 90-day turn and month-to-month stability from a daily [[ts, value], ...] chart."""
    days = []
    for p in chart or []:
        try:
            d = datetime.fromtimestamp(float(p[0]), UTC).date()
            v = float(p[1])
        except (TypeError, ValueError, IndexError, OSError):
            continue
        if d < today:                                   # today's figure is a partial day
            days.append((d, max(v, 0.0)))
    days.sort()
    if not days:
        return {"age_days": None, "inflection": None, "rev_chg_90": None, "months_ok": None, "first": None}
    first = next((d for d, v in days if v > 0), None)
    last = days[-1][0]
    vals = {d: v for d, v in days}

    def total(a: int, b: int) -> float:
        return sum(vals.get(last - timedelta(days=i), 0.0) for i in range(a, b))

    r90, r180 = total(0, 90), total(90, 180)
    months = [total(30 * i, 30 * (i + 1)) for i in range(6)]
    mean = sum(months) / 6
    age = (last - first).days + 1 if first else 0
    return {"age_days": age, "first": first.isoformat() if first else None,
            "inflection": r90 / r180 if r180 > 0 else None, "rev_chg_90": r90 / r180 - 1 if r180 > 0 else None,
            "r90": r90, "r90_180": r180,
            "months_ok": sum(1 for m in months if mean > 0 and m >= 0.5 * mean) if mean > 0 else 0,
            "top_month_share": max(months) / sum(months) if sum(months) > 0 else None}


# ------------------------------------------------------------------ 4-5. market data
def market_gates(m: dict) -> str | None:
    vol, mc, fdv = m.get("volume"), m.get("mc"), m.get("fdv")
    if vol is not None and vol < MIN_VOLUME:
        return "حجم تداول 24 ساعة أقل من 500 ألف دولار"
    if vol and mc:
        if vol / mc > 1.0:
            return "حجم التداول أكبر من القيمة السوقية (شبهة تداول وهمي)"
        if vol / mc < 0.001:
            return "سيولة ضعيفة جداً (حجم أقل من 0.1% من القيمة السوقية)"
    if mc and fdv and mc / fdv < MIN_RATIO:
        return "القيمة السوقية أقل من 15% من المخففة بالكامل"
    circ, total = m.get("circulating"), m.get("total_supply")
    if circ and total and circ / total < MIN_RATIO:
        return "المعروض المتداول أقل من 15% من الكلي"
    return None


def _pc(c: dict, key: str) -> float | None:
    v = _f(c.get(f"price_change_percentage_{key}_in_currency"))
    if v is None and key == "24h":
        v = _f(c.get("price_change_percentage_24h"))
    return None if v is None else v / 100


def market_row(c: dict) -> dict:
    ath = _f(c.get("ath_change_percentage"))
    return {"price": _f(c.get("current_price")), "mc": _f(c.get("market_cap")) or None,
            "fdv": _f(c.get("fully_diluted_valuation")) or None, "volume": _f(c.get("total_volume")),
            "circulating": _f(c.get("circulating_supply")), "total_supply": _f(c.get("total_supply")),
            "ath_chg": None if ath is None else ath / 100, "ath": _f(c.get("ath")), "ath_date": (c.get("ath_date") or "")[:10] or None,
            "chg_24h": _pc(c, "24h"), "chg_7d": _pc(c, "7d"), "chg_30d": _pc(c, "30d"), "chg_1y": _pc(c, "1y"),
            "price_at": c.get("last_updated"), "symbol": (c.get("symbol") or "").upper(), "cg_name": c.get("name")}


def history_profile(chart: dict | None) -> dict:
    """Price over 90 days, distance from the 200-day average and measured dilution from a CoinGecko chart."""
    out = {"price_chg_90": None, "vs_ma200": None, "vs_ma50": None, "ma50_vs_ma200": None, "dilution": None,
           "supply_days": None, "hist_chg_30": None, "hist_chg_365": None, "px": None, "px_from": None}
    if not isinstance(chart, dict):
        return out
    prices = [(int(t), float(v)) for t, v in (chart.get("prices") or []) if v and float(v) > 0]
    caps = {int(t) // 86_400_000: float(v) for t, v in (chart.get("market_caps") or []) if v and float(v) > 0}
    if len(prices) < 91:
        return out
    by_day = {t // 86_400_000: v for t, v in prices}
    days = sorted(by_day)
    pv = [by_day[d] for d in days]
    out["price_chg_90"] = pv[-1] / pv[-91] - 1
    out["hist_chg_30"] = pv[-1] / pv[-31] - 1
    if len(pv) >= 360:
        out["hist_chg_365"] = pv[-1] / pv[0] - 1
    ma50 = sum(pv[-50:]) / 50
    out["vs_ma50"] = pv[-1] / ma50 - 1
    if len(pv) >= 200:
        ma200 = sum(pv[-200:]) / 200
        out["vs_ma200"] = pv[-1] / ma200 - 1
        out["ma50_vs_ma200"] = ma50 / ma200 - 1
    # one close per calendar day, oldest first, for the chart and the price on the day cooling began
    first = days[0]
    filled, last = [], pv[0]
    for d in range(first, days[-1] + 1):
        last = by_day.get(d, last)
        filled.append(float(f"{last:.6g}"))
    out["px"] = filled
    out["px_from"] = datetime.fromtimestamp(first * 86_400, UTC).date().isoformat()
    supply = [(d, caps[d] / by_day[d]) for d in days if d in caps]
    if len(supply) >= 91:
        span = min(180, supply[-1][0] - supply[0][0])
        start = next((s for d, s in supply if d >= supply[-1][0] - span), supply[0][1])
        growth = supply[-1][1] / start - 1 if start > 0 else None
        if growth is not None and span >= 90:
            out["dilution"] = (1 + growth) ** (365 / span) - 1 if growth > -1 else None
            out["supply_days"] = span
    return out


def listing_sets(kraken, coinbase) -> tuple[set, set]:
    kr, cb = set(), set()
    for p in ((kraken or {}).get("result") or {}).values() if isinstance(kraken, dict) else []:
        ws = (p or {}).get("wsname") or ""
        if "/" in ws:
            base, quote = ws.split("/", 1)
            if quote in ("USD", "EUR", "USDT", "USDC"):
                kr.add({"XBT": "BTC", "XDG": "DOGE"}.get(base, base).upper())
    for p in coinbase or []:
        if isinstance(p, dict) and p.get("status", "online") == "online" and not p.get("trading_disabled"):
            if p.get("quote_currency") in ("USD", "EUR", "USDT", "USDC"):
                cb.add(str(p.get("base_currency", "")).upper())
    return kr, cb


# ------------------------------------------------------------------ 6-7. gates on the deep data, score, verdict
def deep_gates(t: dict) -> str | None:
    if t.get("rev_chg_90") is not None and t.get("price_chg_90") is not None:
        if t["rev_chg_90"] < KNIFE_REVENUE and t["price_chg_90"] < 0:
            return "الإيراد هبط أكثر من 30% في 90 يوماً مع هبوط السعر (سكين ساقطة)"
    if t.get("net_yield") is not None and t["net_yield"] < 0:
        return "العائد الصافي سالب: تضخم المعروض أكبر من عائد الحائزين"
    return None


def missing(t: dict) -> list[str]:
    return [label for key, label in CORE_FIELDS if t.get(key) is None]


def score_all(tokens: list[dict]) -> None:
    """Scores (0-100) with each part kept, percentiles taken within the scored set."""
    p_hr = _pctile({t["key"]: t.get("hr30") for t in tokens})
    p_yield = _pctile({t["key"]: t.get("hr_yield") for t in tokens})
    p_pf = _pctile({t["key"]: t.get("pf") for t in tokens})
    p_vol = _pctile({t["key"]: t.get("volume") for t in tokens})
    for t in tokens:
        k = t["key"]
        parts = {}
        parts["revenue"] = 10 * p_hr.get(k, 0) + 10 * p_yield.get(k, 0) + 10 * (1 - p_pf[k] if k in p_pf else 0)
        ratio = (t["mc"] / t["fdv"]) if t.get("mc") and t.get("fdv") else None
        dil = t.get("dilution")
        parts["tokenomics"] = (10 * _clip((ratio - MIN_RATIO) / (1 - MIN_RATIO)) if ratio is not None else 0) + (
            10 * _clip(1 - max(dil, 0) / 0.30) if dil is not None else 0)
        share = (t["hr30"] / t["fees30"]) if t.get("hr30") and t.get("fees30") else None
        parts["quality"] = (8 * (t["months_ok"] or 0) / 6 if t.get("months_ok") is not None else 0) + (
            7 * _clip(share / 0.5) if share is not None else 0)
        vm = t.get("vol_mc")
        band = 0.0
        if vm is not None:
            band = 5.0 if 0.005 <= vm <= 0.30 else 5 * _clip(vm / 0.005) if vm < 0.005 else 5 * _clip(1 - (vm - 0.30) / 0.70)
        listed = (3 if t.get("kraken") else 0) + (2 if t.get("coinbase") else 0)
        parts["liquidity"] = 5 * p_vol.get(k, 0) + band + listed
        div = 0.0
        if t.get("price_chg_90") is not None and t.get("rev_chg_90") is not None and t["rev_chg_90"] > -1:
            comp = (1 + t["price_chg_90"]) / (1 + t["rev_chg_90"])
            t["compression"] = comp
            if comp > 0:
                div = 7 * _clip((math.log(1.6) - math.log(comp)) / (math.log(1.6) - math.log(0.6)))
        if t.get("vs_ma200") is not None and t["vs_ma200"] <= 0.5:
            div += 3
        parts["valuation"] = div
        inf = t.get("inflection")
        parts["inflection"] = 0.0 if inf is None or inf < 1 else (
            2 + 4 * (inf - 1) / (INFLECTION - 1) if inf < INFLECTION else 6 + 4 * _clip((inf - INFLECTION) / (2 - INFLECTION)))
        t["parts"] = {key: round(v, 1) for key, v in parts.items()}
        t["score"] = round(sum(parts.values()), 1)


PART_MAX = {"revenue": 30, "tokenomics": 20, "quality": 15, "liquidity": 15, "valuation": 10, "inflection": 10}
PART_NAMES = {"revenue": "الإيراد والعائد للحائزين", "tokenomics": "اقتصاد الرمز والتضخم", "quality": "جودة الإيراد",
              "liquidity": "السيولة والإدراج", "valuation": "التقييم والتباعد", "inflection": "انعطاف الإيراد"}


def kill_switches(t: dict) -> list[dict]:
    """The four exits, each with its state today."""
    rc, hr, ny = t.get("rev_chg_90"), t.get("hr30"), t.get("net_yield")
    listed = bool(t.get("kraken") or t.get("coinbase"))
    vol_ok = (t.get("volume") or 0) >= MIN_VOLUME
    return [
        {"name": "الإيراد يهبط 50% خلال 90 يوماً", "now": None if rc is None else f"{rc * 100:+.0f}%",
         "state": None if rc is None else ("hit" if rc <= KILL_REVENUE else "near" if rc <= -0.30 else "ok")},
        {"name": "عائد الحائزين يصل إلى صفر", "now": None if hr is None else f"{hr:,.0f} دولار في 30 يوماً",
         "state": None if hr is None else ("hit" if hr <= 0 else "ok")},
        {"name": "العائد الصافي يصبح سالباً", "now": None if ny is None else f"{ny * 100:+.1f}% سنوياً",
         "state": None if ny is None else ("hit" if ny < 0 else "near" if ny < 0.01 else "ok")},
        {"name": "إلغاء الإدراج أو جفاف السيولة",
         "now": ("Kraken" if t.get("kraken") else "") + (" · " if t.get("kraken") and t.get("coinbase") else "")
                + ("Coinbase" if t.get("coinbase") else "") or "غير مدرج في Kraken ولا Coinbase",
         "state": "hit" if not vol_ok else ("ok" if listed else "near")},
    ]


def bear_case(t: dict) -> list[str]:
    out = []
    if t.get("dilution") is not None and t["dilution"] > 0.10:
        out.append(f"المعروض يزيد {t['dilution'] * 100:.0f}% سنوياً، فالعائد للحائزين يُستهلك بالتضخم.")
    if t.get("mc") and t.get("fdv") and t["mc"] / t["fdv"] < 0.5:
        out.append(f"القيمة السوقية {t['mc'] / t['fdv'] * 100:.0f}% فقط من المخففة بالكامل: فك قفل قادم محتمل.")
    if t.get("top_month_share") is not None and t["top_month_share"] > 0.35:
        out.append("أكثر من ثلث إيراد 6 أشهر جاء في شهر واحد: الإيراد قد يكون موجة مؤقتة.")
    if t.get("rev_chg_90") is not None and t["rev_chg_90"] < 0:
        out.append(f"الإيراد في آخر 90 يوماً أقل بـ{-t['rev_chg_90'] * 100:.0f}% من الـ90 قبلها.")
    if t.get("vs_ma200") is not None and t["vs_ma200"] > 0.5:
        out.append(f"السعر أعلى من متوسط 200 يوم بـ{t['vs_ma200'] * 100:.0f}%: مخاطرة الشراء بعد صعود حاد.")
    if not (t.get("kraken") or t.get("coinbase")):
        out.append("غير مدرج في Kraken ولا Coinbase: الوصول من النرويج أصعب ومخاطر المنصات أعلى.")
    if t.get("pf") is not None and t["pf"] > 50:
        out.append(f"السعر يساوي {t['pf']:.0f} ضعفاً للرسوم السنوية: تقييم مرتفع.")
    elif t.get("pf") is not None and t["pf"] < 8:
        out.append("مضاعف رسوم منخفض قد يعني أن السوق يتوقع هبوط الرسوم (فخ قيمة)، لا أنه رخيص.")
    if t.get("inflection") is not None and t["inflection"] >= INFLECTION:
        out.append("الانعطاف قد يكون موجة نشاط مؤقتة (حوافز أو مضاربة)، والتبريد 30 يوماً يختبر ذلك.")
    if t.get("hr30") and t.get("fees30") and t["hr30"] / t["fees30"] < 0.15:
        out.append(f"الحائزون يأخذون {t['hr30'] / t['fees30'] * 100:.0f}% فقط من الرسوم، والباقي للمزودين أو الخزينة.")
    out.append("أي بروتوكول قد يتعرض لثغرة أو منافسة تنقل الرسوم إلى غيره؛ والرموز الصغيرة تهبط أكثر من BTC في الأسواق الهابطة.")
    return out[:4]


def verdict(t: dict) -> tuple[str, str]:
    if t.get("reject"):
        return "reject", "مرفوض"
    if t.get("watch_reason"):
        return "watch_only", "مراقبة فقط"
    if (t.get("score") or 0) >= DEEP_RESEARCH_SCORE:
        return "research", "بحث معمّق بعد التبريد"
    return "watch", "مراقبة"


# ------------------------------------------------------------------ the screen
def screen(fetch: dict, now: datetime | None = None, cg_key: bool = True) -> dict:
    """Run the funnel. `fetch` holds callables: fees, revenue, hr, protocols, lite, hacks (no args),
    summary(slug), markets(ids), chart(gecko_id), kraken, coinbase. Any of them may fail."""
    now = now or datetime.now(UTC)
    today = now.date()
    errors: list[str] = []

    def call(name, *args):
        try:
            return fetch[name](*args)
        except Exception as exc:  # noqa: BLE001 - a failed source leaves its fields missing
            errors.append(f"{SOURCES.get(name, name)}: {type(exc).__name__}")
            return None

    groups = entities(call("fees"), call("revenue"), call("hr"))
    if not groups:
        return {"ok": False, "as_of": now.isoformat(timespec="seconds"), "errors": errors, "reason": "لا بيانات رسوم"}
    uni, excluded = universe(groups)
    idx = index_protocols(call("protocols"), call("lite"))
    hacks = recent_hacks(call("hacks"), now)
    rejected, passed = [], []
    for g in uni:
        reason = bulk_gates(g, idx, hacks)
        (rejected if reason else passed).append({**g, "reject": reason} if reason else g)
    passed.sort(key=lambda g: -(g["rev30"] or 0.0))
    deep = passed[:DEEP_LLAMA]
    beyond = passed[DEEP_LLAMA:]

    def summary(g, slug=None):
        try:
            return fetch["summary"](slug or g["slug"]) if (slug or g.get("slug")) else None
        except Exception:  # noqa: BLE001 - retried below, then counted
            return None

    # four at a time (DefiLlama answers bursts with errors), then each failure once more, slowly,
    # and then with the protocol's largest child (a parent's page can be missing while its versions exist)
    with ThreadPoolExecutor(max_workers=4) as pool:
        got = list(pool.map(summary, deep))
    summaries, failed = [], 0
    for g, s_ in zip(deep, got):
        if s_ is None and g.get("slug"):
            for slug in [g["slug"]] + [c for c in g.get("child_slugs", []) if c != g["slug"]][:2]:
                time.sleep(fetch.get("retry_pause", 1.0))
                s_ = summary(g, slug)
                if s_ is not None:
                    break
            failed += s_ is None
        summaries.append((g, s_))
    if failed:
        errors.append(f"{SOURCES['summary']}: {failed} من {len(deep)}")
    tokens = []
    for g, s in summaries:
        s = s if isinstance(s, dict) else {}
        gecko = s.get("gecko_id") or g.get("gecko_hint")
        symbol = (s.get("symbol") or g.get("symbol_hint") or "").upper().strip("- ")
        t = {**g, "name": s.get("name") or g["name"], "gecko": gecko, "symbol": symbol, "logo": s.get("logo")}
        if gecko in CORE_GECKO or symbol in CORE_SYMBOLS:
            excluded.append({**t, "reason": "من أصول محفظتك الأساسية"})
            continue
        if symbol in STABLE_SYMBOLS:
            excluded.append({**t, "reason": "عملة مستقرة"})
            continue
        if not gecko:
            rejected.append({**t, "reject": "لا رمز متداول موثّق على CoinGecko"})
            continue
        t.update(revenue_profile(s.get("totalDataChart"), today) if s else
                 {"age_days": None, "inflection": None, "rev_chg_90": None, "months_ok": None, "first": None})
        if t["age_days"] is not None and t["age_days"] < MIN_REVENUE_DAYS:
            rejected.append({**t, "reject": "أقل من 6 أشهر إيراد"})
            continue
        tokens.append(t)

    markets = call("markets", [t["gecko"] for t in tokens]) if tokens else []
    by_id = {c.get("id"): market_row(c) for c in markets or [] if isinstance(c, dict)}
    kr, cb = listing_sets(call("kraken"), call("coinbase"))
    alive = []
    for t in tokens:
        t.update(by_id.get(t["gecko"], {}))
        t["symbol"] = t.get("symbol") or ""
        t["kraken"], t["coinbase"] = t["symbol"] in kr, t["symbol"] in cb
        if t.get("mc") and t.get("volume") is not None:
            t["vol_mc"] = t["volume"] / t["mc"]
        reason = market_gates(t) if t.get("mc") else None
        if reason:
            rejected.append({**t, "reject": reason})
            continue
        if t.get("mc"):
            fees_y = (t.get("fees30") or 0) * 365 / 30
            t["pf"] = t["mc"] / fees_y if fees_y > 0 else None
            t["hr_yield"] = (t["hr30"] * 365 / 30) / t["mc"] if t.get("hr30") else None
        alive.append(t)

    score_all(alive)                                   # provisional order before the price histories
    alive.sort(key=lambda t: -t["score"])
    checked, unchecked = alive[:DEEP_CG], alive[DEEP_CG:]
    for i, t in enumerate(checked):
        chart = call("chart", t["gecko"]) if cg_key else None
        if cg_key and i < len(checked) - 1:
            time.sleep(fetch.get("pause", CG_PAUSE))
        t.update(history_profile(chart))
        if t.get("hr_yield") is not None and t.get("dilution") is not None:
            t["net_yield"] = t["hr_yield"] - t["dilution"]
    final = []
    for t in checked:
        reason = deep_gates(t)
        if reason:
            rejected.append({**t, "reject": reason})
            continue
        gaps = missing(t)
        if gaps:
            t["watch_reason"] = "ينقص: " + "، ".join(gaps)
        elif t.get("audited") is not True:
            t["watch_reason"] = "لا تدقيق أمني معلن على DefiLlama"
        final.append(t)
    score_all(final)
    for t in final:
        t["verdict"], t["verdict_text"] = verdict(t)
        t["kills"] = kill_switches(t)
        t["bear"] = bear_case(t)
        t["missing"] = missing(t)
        t["fresh"] = t.get("inflection") is not None and t["inflection"] >= INFLECTION
    eligible = sorted((t for t in final if not t.get("watch_reason")), key=lambda t: -t["score"])
    watch = sorted((t for t in final if t.get("watch_reason")), key=lambda t: -t["score"])
    top = eligible[:TOP]
    for i, t in enumerate(top, 1):
        t["rank"] = i
    rejected.sort(key=lambda t: -(t.get("rev30") or 0.0))
    coverage = (sum(1 - len(missing(t)) / len(CORE_FIELDS) for t in checked) / len(checked)) if checked else 0.0
    keep = ("key", "name", "symbol", "gecko", "category", "slug", "rev30", "fees30", "hr30", "tvl", "tvl_change_30",
            "audited", "listed", "first", "age_days", "inflection", "rev_chg_90", "months_ok", "top_month_share",
            "price", "mc", "fdv", "volume", "vol_mc", "circulating", "total_supply", "ath_chg", "pf", "hr_yield",
            "price_chg_90", "vs_ma200", "vs_ma50", "ma50_vs_ma200", "hist_chg_30", "hist_chg_365", "px", "px_from",
            "chg_24h", "chg_7d", "chg_30d", "chg_1y", "ath", "ath_date", "price_at",
            "dilution", "supply_days", "net_yield", "compression", "kraken", "coinbase",
            "score", "parts", "verdict", "verdict_text", "kills", "bear", "missing", "fresh", "rank", "watch_reason",
            "reject", "reason")

    def slim(t):
        return {k: t.get(k) for k in keep if k in t}

    return {
        "ok": True, "as_of": now.isoformat(timespec="seconds"), "cg_key": cg_key, "errors": errors,
        "counts": {"universe": len(uni), "excluded": len(excluded), "deep": len(checked), "eligible": len(eligible), "watch": len(watch), "rejected": len(rejected),
                   "beyond": len(beyond) + len(unchecked)},
        "coverage": coverage,
        "top": [slim(t) for t in top], "more": [slim(t) for t in eligible[TOP:TOP + 10]],
        "watch": [slim(t) for t in watch[:10]], "rejected": [slim(t) for t in rejected[:10]],
        "excluded": [slim(t) for t in excluded[:10]],
    }


# ------------------------------------------------------------------ live fetchers
def _cg_headers() -> dict:
    key = secret("CG_API_KEY")
    return {"x-cg-demo-api-key": key} if key else {}


def live_fetchers() -> dict:
    fees_params = {"excludeTotalDataChart": "true", "excludeTotalDataChartBreakdown": "true"}

    def overview(data_type=None):
        params = dict(fees_params, **({"dataType": data_type} if data_type else {}))
        return http.get_json(f"{LLAMA}/overview/fees", params=params, timeout=BIG_TIMEOUT).get("protocols")

    def lite():
        data = http.get_json(f"{LLAMA}/lite/protocols2", timeout=BIG_TIMEOUT)
        return data.get("protocols") if isinstance(data, dict) else data

    def summary(slug):
        return http.get_json(f"{LLAMA}/summary/fees/{slug}", params={"dataType": "dailyRevenue",
                                                                       "excludeTotalDataChartBreakdown": "true"},
                             timeout=BIG_TIMEOUT)

    def markets(ids):
        out = []
        for i in range(0, len(ids), 250):
            out += http.get_json(f"{CG}/coins/markets", params={"vs_currency": "usd", "ids": ",".join(ids[i:i + 250]),
                                                                "per_page": 250, "page": 1,
                                                                "price_change_percentage": "24h,7d,30d,1y"},
                                 headers=_cg_headers(), timeout=(6, 30))
        return out

    def chart(gecko):
        return http.get_json(f"{CG}/coins/{gecko}/market_chart", params={"vs_currency": "usd", "days": 365,
                                                                         "interval": "daily"},
                             headers=_cg_headers(), timeout=(6, 30))

    return {
        "pause": CG_PAUSE, "retry_pause": 1.0,
        "fees": lambda: overview(None), "revenue": lambda: overview("dailyRevenue"),
        "hr": lambda: overview("dailyHoldersRevenue"),
        "protocols": lambda: http.get_json(f"{LLAMA}/protocols", timeout=BIG_TIMEOUT), "lite": lite,
        "hacks": lambda: http.get_json(f"{LLAMA}/hacks", timeout=BIG_TIMEOUT), "summary": summary,
        "markets": markets, "chart": chart,
        "kraken": lambda: http.get_json("https://api.kraken.com/0/public/AssetPairs", timeout=(6, 30)),
        "coinbase": lambda: http.get_json("https://api.exchange.coinbase.com/products", timeout=(6, 30)),
    }


def screen_live() -> dict:
    """The cache provider: the whole funnel with live sources (about two minutes, in the background).

    When a source the whole screen rests on fails (a fee list, the market list, or most price histories),
    it raises, so the cache keeps showing the last complete screen instead of a hollow one."""
    out = screen(live_fetchers(), cg_key=bool(secret("CG_API_KEY")))
    if not out.get("ok"):
        raise ValueError(out.get("reason") or "screen failed")
    errors = out.get("errors") or []
    vital = [SOURCES[k] for k in ("fees", "revenue", "hr", "markets")]
    if any(e.startswith(v + ":") for e in errors for v in vital):
        raise ValueError("vital source failed: " + "; ".join(errors)[:300])
    charts = sum(1 for e in errors if e.startswith(SOURCES["chart"]))
    if out.get("cg_key") and charts > max(3, out["counts"].get("deep", 0) // 2):
        raise ValueError(f"{charts} CoinGecko histories failed")
    return out


# ------------------------------------------------------------------ cooling list kept in the portfolio link
def parse_watch(text: str | None) -> dict[str, dict]:
    """"gecko_id:YYYY-MM-DD@price;..." → {gecko_id: {"start": day, "price": price or None}} (the price is optional)."""
    out = {}
    for part in str(text or "").split(";"):
        if ":" not in part:
            continue
        k, rest = part.split(":", 1)
        d, _, px = rest.partition("@")
        k, d = k.strip(), d.strip()
        try:
            date.fromisoformat(d)
        except ValueError:
            continue
        if k:
            out[k] = {"start": d, "price": _f(px) if px else None}
    return out


def format_watch(items: dict[str, dict], limit: int = 8) -> str:
    rows = sorted(items.items(), key=lambda kv: kv[1]["start"])[:limit]
    return ";".join(f"{k}:{v['start']}" + (f"@{v['price']:.6g}" if v.get("price") else "") for k, v in rows)


def cooling(start: str, today: date) -> dict:
    days = (today - date.fromisoformat(start)).days
    return {"start": start, "day": max(0, days), "done": days >= 30, "ends": (date.fromisoformat(start) + timedelta(days=30)).isoformat()}



# ------------------------------------------------------------------ price, trend and profit or loss for the cards
def with_live(t: dict, live: dict | None, live_at=None) -> dict:
    """The token with the price bar's latest CoinGecko price when there is one (it refreshes every 30 seconds)."""
    out = dict(t)
    out["price_live"] = False
    out["price_time"] = t.get("price_at")
    if live and live.get("price"):
        out["price"] = live["price"]
        for k, src in (("chg_24h", "change_24h"), ("chg_7d", "change_7d"), ("chg_30d", "change_30d"), ("chg_1y", "change_1y")):
            if live.get(src) is not None:
                out[k] = live[src] / 100
        out["price_live"] = True
        out["price_time"] = live_at or live.get("as_of")
    return out


def price_on(t: dict, day: str | None) -> float | None:
    """The daily close on `day` from the stored year of history."""
    if not day or not t.get("px") or not t.get("px_from"):
        return None
    try:
        i = (date.fromisoformat(day[:10]) - date.fromisoformat(t["px_from"])).days
    except ValueError:
        return None
    return t["px"][i] if 0 <= i < len(t["px"]) else None


def _ago(t: dict, days: int) -> float | None:
    px = t.get("px") or []
    return px[-1 - days] if len(px) > days else None


def trend(t: dict) -> dict:
    """Up when the price is above its 50- and 200-day averages and the 50 is above the 200; down when all
    three are the other way round; otherwise sideways. Without a price history, the 30-day change decides."""
    p50, p200, cross = t.get("vs_ma50"), t.get("vs_ma200"), t.get("ma50_vs_ma200")
    if p50 is not None and p200 is not None and cross is not None:
        if p50 > 0 and p200 > 0 and cross > 0:
            return {"key": "up", "label": "صاعد", "why": "السعر فوق متوسط 50 يوماً و200 يوم، والمتوسط القصير فوق الطويل."}
        if p50 < 0 and p200 < 0 and cross < 0:
            return {"key": "down", "label": "هابط", "why": "السعر تحت متوسط 50 يوماً و200 يوم، والمتوسط القصير تحت الطويل."}
        side = "فوق" if p200 > 0 else "تحت"
        return {"key": "side", "label": "متذبذب", "why": f"إشارات مختلطة: السعر {side} متوسط 200 يوم لكن المتوسطات لم تصطف."}
    c30 = t.get("chg_30d") if t.get("chg_30d") is not None else t.get("hist_chg_30")
    if c30 is None:
        return {"key": None, "label": "غير متحقق", "why": "لا تاريخ سعر كافٍ."}
    if c30 > 0.05:
        return {"key": "up", "label": "صاعد", "why": "صعد أكثر من 5% في 30 يوماً (لا تاريخ متوسطات)."}
    if c30 < -0.05:
        return {"key": "down", "label": "هابط", "why": "هبط أكثر من 5% في 30 يوماً (لا تاريخ متوسطات)."}
    return {"key": "side", "label": "متذبذب", "why": "تغير أقل من 5% في 30 يوماً."}


def pnl(t: dict, cool: dict | None = None) -> list[dict]:
    """Profit or loss today for someone who bought 1 month, 3 months or 1 year ago, and since your cooling began."""
    price = t.get("price")
    rows = []
    if cool and price:
        start_px = cool.get("price") or price_on(t, cool.get("start"))
        rows.append({"label": "منذ بدء تبريدك", "day": cool.get("start"),
                     "value": price / start_px - 1 if start_px else None, "mine": True})
    for label, days, key in (("قبل شهر", 30, "chg_30d"), ("قبل 3 أشهر", 90, None), ("قبل سنة", 365, "chg_1y")):
        then = _ago(t, days)
        if then and price:
            value = price / then - 1
        elif key and t.get(key) is not None:
            value = t[key]
        elif days == 90 and t.get("price_chg_90") is not None:
            value = t["price_chg_90"]
        else:
            value = None
        rows.append({"label": label, "value": value})
    rows.append({"label": "من القمة التاريخية", "value": t.get("ath_chg"), "day": t.get("ath_date"), "ath": True})
    return rows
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

from . import opps, sources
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
    # Official sources first where FRED only republishes them; FRED stays as a backup.
    "us10y": [
        ("US Treasury", lambda: sources.treasury_series("10 Yr")),
        ("FRED (DGS10)", lambda: sources.fred_series("DGS10")),
        ("Yahoo Finance (^TNX)", sources.treasury_10y_yahoo),
    ],
    "real10y": [
        ("US Treasury (real yield)", lambda: sources.treasury_series("10 YR", kind="daily_treasury_real_yield_curve")),
        ("FRED (DFII10)", lambda: sources.fred_series("DFII10")),
    ],
    "fedfunds": [("New York Fed (EFFR)", sources.nyfed_effr), ("FRED (DFF)", lambda: sources.fred_series("DFF"))],
    "cpi": [("FRED (CPIAUCSL)", lambda: sources.fred_series("CPIAUCSL", years=3)),
            ("BLS (CUSR0000SA0)", lambda: sources.bls_series("CUSR0000SA0"))],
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
    # cycles tab and historical test
    "gold_hist": [("Coin Metrics (PAXG)", sources.coinmetrics_gold), ("CoinGecko (PAXG, 365d)", sources.coingecko_gold_365)],
    "miners": [("Coin Metrics", sources.coinmetrics_miners)],
    "btc_long": [("Coin Metrics", sources.coinmetrics_long)],
    "fng_all": [("Alternative.me", sources.alternative_fng_all)],
}


def _fred(series_id: str, years: int):
    return lambda: sources.fred_series(series_id, years=years)


for _key, (_sid, _years) in sources.FRED_CYCLES.items():
    PROVIDERS[_key] = [(f"FRED ({_sid})", _fred(_sid, _years))]

# Official backups for the cycle series. Same data as FRED first; stand-ins (marked) after FRED.
_FIRST = {
    "t10y3m": [("US Treasury (10Y−3M)", lambda: sources.treasury_series("10 Yr", minus="3 Mo"))],
    "t10y2y": [("US Treasury (10Y−2Y)", lambda: sources.treasury_series("10 Yr", minus="2 Yr"))],
    "rrp": [("New York Fed (RRP)", sources.nyfed_rrp)],
    "tga": [("US Treasury (Daily Statement)", sources.treasury_tga)],
    "cfnai": [("Chicago Fed (CFNAI-MA3)", sources.chicagofed_cfnai)],
    "nfci": [("Chicago Fed (NFCI)", sources.chicagofed_nfci)],
    "vix": [("Yahoo Finance (^VIX)", lambda: sources.yahoo_history("^VIX", "2y", "1d"))],
    "spx": [("Yahoo Finance (^GSPC)", lambda: sources.yahoo_history("^GSPC", "2y", "1d"))],
    "eurusd": [("ECB via Frankfurter", lambda: sources.frankfurter_fx("EUR", invert=True))],
    "usdjpy": [("ECB via Frankfurter", lambda: sources.frankfurter_fx("JPY", invert=False))],
}
_AFTER = {
    "walcl": [("New York Fed SOMA (stand-in)", sources.nyfed_soma)],
    "sahm": [("BLS unemployment (computed)", sources.sahm_bls)],
}
for _key, _chain in _FIRST.items():
    PROVIDERS[_key] = _chain + PROVIDERS[_key]
for _key, _chain in _AFTER.items():
    PROVIDERS[_key] = PROVIDERS[_key] + _chain
PROVIDERS["cu_au"] = [("Yahoo Finance (HG=F ÷ GC=F)", sources.copper_gold_yahoo)]
# bond market
PROVIDERS["curve"] = [("US Treasury (3M, 2Y, 10Y, 30Y)", sources.treasury_bonds), ("FRED (DGS*)", sources.fred_bonds)]
PROVIDERS["move"] = [("Yahoo Finance (^MOVE)", lambda: sources.yahoo_history("^MOVE", "10y", "1d"))]
PROVIDERS["credit"] = [("Yahoo Finance (HYG ÷ IEF)", sources.credit_proxy)]
PROVIDERS["ig"] = [("FRED (BAMLC0A0CM)", lambda: sources.fred_series("BAMLC0A0CM", 3))]
PROVIDERS["tp"] = [("FRED (THREEFYTP10)", lambda: sources.fred_series("THREEFYTP10", 3))]
PROVIDERS["real_hist"] = [("US Treasury (real yields since 2015)", sources.real_yield_history)]
PROVIDERS["alts"] = [("Coin Metrics", sources.coinmetrics_alts)]
PROVIDERS["opps"] = [("DefiLlama + CoinGecko (screen)", opps.screen_live)]

# Keys the constitution and the top of the page need; the cycles tab can fill in a refresh later.
CORE_KEYS = ("btc_spot", "btc_history", "fng", "mvrv", "dxy", "us10y", "real10y", "fedfunds", "cpi", "stables",
             "etf", "btc_daily", "fng_hist", "hy", "usdnok", "coins", "derivs", "chain")
CYCLE_KEYS = tuple(k for k in PROVIDERS if k not in CORE_KEYS)


_POOL = ThreadPoolExecutor(max_workers=16, thread_name_prefix="radar-fetch")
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
                keys=None, now: datetime | None = None, background=None,
                background_wait: float = 1.5) -> dict[str, Fetched]:
    """Stale-while-revalidate: never make the reader wait for a source that has a stored value.

    - Stored and younger than its TTL: used as is.
    - Stored but older: the stored value is shown now and a refresh starts in the background;
      the next run of the page shows the new value. It counts as live up to 2x its TTL.
    - Nothing stored yet (first visit), or the refresh button: the page waits up to `wait`
      seconds; whatever is still loading then is shown as unavailable or cached.
    `background` keys start at the same time but the page waits for them only `background_wait`
    more seconds, and the refresh button does not force them: they fill in on a later run.
    """
    now = now or datetime.now(UTC)
    keys = list(keys or PROVIDERS)
    later = [k for k in (background or ()) if k not in keys]
    out: dict[str, Fetched] = {}
    pending: dict[str, Future] = {}
    pending_later: dict[str, Future] = {}
    for key in keys + later:
        key_force = force and key not in later
        entry = cache.get(key)
        stored_at = _parse_time(entry.get("fetched_at")) if entry else None
        age = (now - stored_at).total_seconds() if stored_at else None
        if entry and not key_force and age is not None and age < TTL[key]:
            out[key] = Fetched(key, entry["payload"], entry["source"], stored_at, LIVE)
            continue
        future = _refresh(cache, key, key_force)
        if entry and not key_force:
            status = LIVE if age is not None and age < 2 * TTL[key] else CACHED
            out[key] = Fetched(key, entry["payload"], entry["source"], stored_at, status)
        else:
            (pending_later if key in later else pending)[key] = future
    if pending:
        futures_wait(list(pending.values()), timeout=wait)
    if pending_later:
        futures_wait(list(pending_later.values()), timeout=background_wait)
    for key, future in {**pending, **pending_later}.items():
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

from .config import (CYCLE_AVG, LOCAL_LABEL, REFRESH_SECONDS, THRESHOLDS, VALUATION_RULES, WEATHER_RULES, WEIGHTS, ar_date,
                     local_stamp, to_local)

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
        f'البيانات تتحدث تلقائياً كل {_minutes_ar(REFRESH_SECONDS)} · آخر فحص <span class="num">{local_stamp(now, with_date=False)}</span> {LOCAL_LABEL} · {ar_date(to_local(now).date())}</div>',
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
    # Part 4: the monthly buy runs 12 months (175 x 12 = 2,100). Part 4 rule 2 and the review list:
    # caps are enforced at the quarterly review (March, June, September, December), not on any day.
    "dca_months": 12, "review_months": (3, 6, 9, 12), "manual_check_days": 7,
}

REVIEW_MONTH_AR = {3: "مارس", 6: "يونيو", 9: "سبتمبر", 12: "ديسمبر"}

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
    # Set by the app, not typed: the day a stop switched on (the 3x sale, or 2x for the sleeve),
    # the sleeve's highest saved value since then, and the last weekly manual check.
    "btc_stop_from", "eth_stop_from", "link_stop_from", "sol_stop_from", "hr_stop_from", "hr_peak",
    "manual_check",
    # The new-opportunities tab's cooling list: "gecko_id:YYYY-MM-DD;..." (the day cooling started).
    "watch",
)

STOP_LEVEL = {"btc": 3, "eth": 3, "link": 3, "sol": 3, "hr": 2}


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
def _daily(series) -> list[tuple[str, float]]:
    out = []
    for row in series or []:
        try:
            d, v = str(row[0])[:10], num(row[1])
        except (TypeError, IndexError):
            continue
        if is_day(d) and v is not None and v > 0:
            out.append((d, v))
    out.sort()
    return out


def _stop(k: str, p: dict, daily: list, px, value):
    """Trailing stop as Part 5 measures it: from the highest DAILY close (UTC) since the stop switched on,
    checked against the last daily close. The live price is used only when no daily close exists.

    Returns (peak, reference price, basis): basis is 'close', 'live' or 'manual' (the high-risk sleeve,
    whose value is typed in)."""
    saved = num(p.get(k + "_peak")) or 0
    if k == "hr":
        return max(saved, value or 0) or None, value, "manual"
    if not daily:
        return max(saved, px or 0) or None, px, "live"
    since = str(p.get(k + "_stop_from") or "")
    hist = [v for d, v in daily if d >= since] if is_day(since) else []
    last = daily[-1][1]
    return max(saved, max(hist) if hist else 0, last), last, "close"


def holdings(portfolio: dict | None, prices: dict, fs: dict | None, closes: dict | None = None) -> list[dict]:
    """Per asset: value and weight against target and cap, next exit level, NOK tax, trailing stop.

    closes: daily closes per asset key ({"btc": [[day, close], ...], "eth": ...}) for the trailing stop."""
    p, fs = portfolio or {}, fs or {}
    closes = {k: _daily(v) for k, v in (closes or {}).items()}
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
        stop_on = done >= STOP_LEVEL[k]
        peak, ref, basis = _stop(k, p, closes.get(k), px, value)
        stop = peak * (1 - PLAN["stop_pct"][k] / 100) if stop_on and peak else None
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
            "stop_hit": stop is not None and ref is not None and ref > 0 and ref < stop,
            "stop_peak": None if not stop_on or not peak else money_round(peak), "stop_basis": basis,
            "stop_from": str(p.get(k + "_stop_from") or "") or None,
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


def months_between(start: str, today: str) -> int:
    """Whole months from start to today (a month counts once its day of month is reached)."""
    s, t = date.fromisoformat(start), date.fromisoformat(today)
    return (t.year - s.year) * 12 + (t.month - s.month) - (1 if t.day < s.day else 0)


def dca_schedule(portfolio: dict | None, now: datetime | None = None) -> dict:
    """Part 4 rule 1: 12 monthly buys from the constitution's start date."""
    p = portfolio or {}
    start = str(p.get("start_date") or "")
    if not is_day(start):
        return {"month": None, "end": None, "done": False}
    today = _today(now)
    n = PLAN["dca_months"]
    end = add_months(start, n)
    month = max(0, months_between(start, today)) + 1
    return {"month": min(month, n), "end": end, "done": today >= end}


def dca_split(hold: list[dict], portfolio: dict | None, now: datetime | None = None) -> list[dict]:
    """Part 4: default split by target weights; an asset 5+ points under target takes the whole payment.
    The high-risk sleeve is outside that exception (engineering rule 3 fixes its share on purpose).
    After the 12 monthly buys the monthly column is zero."""
    p = portfolio or {}
    finished = dca_schedule(portfolio, now)["done"]
    monthly = 0 if finished else (num(p.get("monthly")) or PLAN["monthly"])
    tranche = num(p.get("tranche")) or PLAN["tranche"]
    total = sum((h["value"] or 0) + (h["cash"] or 0) for h in hold)
    under = [] if finished else sorted(
        (h for h in hold if total > 0 and h["key"] != "hr" and h["gap_pts"] is not None
         and h["gap_pts"] <= -PLAN["rebalance_pts"]), key=lambda h: h["gap_pts"])
    pick = under[0] if under else None
    hr_cash = num(p.get("hr_cash")) or 0
    out = []
    for a in ASSETS:
        default = monthly * PLAN["targets"][a["k"]] / 100
        amount = (monthly if pick["key"] == a["k"] else 0) if pick else default
        note = ""
        if a["k"] == "hr" and (not finished or hr_cash >= PLAN["hr_buy_at"]):
            note = "بلغ النقد 150$: اشترِ الخانة دفعة واحدة" if hr_cash + amount >= PLAN["hr_buy_at"] else "يُحفظ نقداً بالكرونة"
        if finished:
            rule = "اكتمل الشراء الدوري (12 شهراً)"
        else:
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
    over_all = [h for h in hold if h["over_cap"]]
    review = next_review(today)
    # A cap is enforced only at the quarterly review; on other days it is a note, not the rule to act on.
    over = over_all if review["this_month"] else []
    dca = dca_schedule(p, now)
    note = ""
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
        note = (f"هذا شهر مراجعة ربعية ({review['label']}): اختر يوماً واحداً منه واقرأ الوزن فيه. "
                "إن بقي فوق السقف في ذلك اليوم يُباع الفائض، وإن نزل إلى السقف أو تحته فلا بيع.")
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
    elif dca["done"]:
        key, title, tone = "hold", "الاحتفاظ فقط", "mid"
        text = ("اكتملت أشهر الشراء الدوري الاثنا عشر. لا قاعدة أعلى مفعّلة: لا شراء ولا بيع حتى تتفعّل قاعدة "
                "من قواعدك.")
    else:
        key, title, tone = "dca", "الشراء الدوري فقط", "mid"
        text = "لا قاعدة أعلى مفعّلة. الشراء الدوري يستمر في موعده بغض النظر عن السعر أو الأخبار."

    # Lower rules that also apply today: shown under the top rule so none is hidden by the priority order.
    also = []
    if tranche == "due" and key not in ("tranche", "gates", "thesis"):
        also.append(f"الدفعة المشروطة رقم {done + 1:g} مستحقة أيضاً ({count:g} من 3 شروط)، وتُنفَّذ إلى جانب القاعدة أعلاه"
                    + ("، فالتجميد يمنع البيع غير المجدول فقط." if key == "freeze" else "."))
    if over_all and not over:
        names = "، ".join(f"{h['asset']} {h['weight']:g}% (السقف {h['cap']:g}%)" for h in over_all)
        also.append(f"فوق السقف: {names}. لا بيع الآن، فالسقف يُطبَّق في المراجعة الربعية القادمة ({review['label']}). "
                    "يُقرأ الوزن في يوم المراجعة نفسه.")

    last_check = str(p.get("manual_check") or "") if p else ""
    check_days = (date.fromisoformat(today) - date.fromisoformat(last_check)).days if is_day(last_check) else None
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
        "action_note": note, "also": also,
        "review_this_month": review["this_month"], "next_review": review["month"], "next_review_label": review["label"],
        "cap_pending": [h["asset"] for h in over_all] if not over else [],
        "dca_month": dca["month"], "dca_end": dca["end"], "dca_done": dca["done"],
        "manual_check": last_check if is_day(last_check) else None, "manual_days": check_days,
        "manual_due": check_days is None or check_days > PLAN["manual_check_days"],
        "sol_review_days": sol_days, "as_of": fs["close_date"],
    }


def stamp_portfolio(old: dict | None, new: dict, today: str) -> dict:
    """Bookkeeping the app does when the portfolio is saved, so the reader never types it:
    the day each trailing stop switched on (its exit level was recorded as sold), the high-risk sleeve's
    highest saved value since then, and the fields the form does not show (manual peaks, last manual check)."""
    old, out = dict(old or {}), dict(new)
    for k, level in STOP_LEVEL.items():
        was, now_ = num(old.get(k + "_done")) or 0, num(out.get(k + "_done")) or 0
        if now_ >= level:
            # switched on in this save: today; already on: keep its day (empty for portfolios saved before this field)
            out[k + "_stop_from"] = today if was < level else (old.get(k + "_stop_from") or "")
        else:
            out.pop(k + "_stop_from", None)
        if k != "hr" and old.get(k + "_peak") is not None and now_ >= level:
            out[k + "_peak"] = old[k + "_peak"]
    if (num(out.get("hr_done")) or 0) >= STOP_LEVEL["hr"]:
        restart = (num(old.get("hr_done")) or 0) < STOP_LEVEL["hr"]
        out["hr_peak"] = max(0 if restart else (num(old.get("hr_peak")) or 0), num(out.get("hr_value")) or 0)
    else:
        out.pop("hr_peak", None)
    for k in ("manual_check", "watch"):
        if old.get(k) and not out.get(k):
            out[k] = old[k]
    return out


def next_review(today: str) -> dict:
    """The quarterly review month holding today, or the next one (March, June, September, December)."""
    d = date.fromisoformat(today)
    if d.month in PLAN["review_months"]:
        m, y, this = d.month, d.year, True
    else:
        m, y, this = next(x for x in PLAN["review_months"] if x > d.month), d.year, False
    return {"this_month": this, "month": f"{y}-{m:02d}", "label": f"{REVIEW_MONTH_AR[m]} {y}"}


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


def evaluate(feed, months, stables, portfolio, prices, btc, now=None, alt_closes: dict | None = None) -> dict:
    """Run everything once; the UI reads this dict.

    alt_closes: daily closes of ETH, SOL and LINK ({"eth": [[day, close], ...], ...}) for their trailing stops;
    BTC's come from the feed itself."""
    fs = feed_stats(feed, months, now)
    closes = {"btc": [[r.get("date"), r.get("close")] for r in feed or [] if isinstance(r, dict)]}
    closes.update({k: v for k, v in (alt_closes or {}).items() if k in ("eth", "sol", "link")})
    hold = holdings(portfolio, prices, fs, closes)
    return {
        "feed": fs, "holdings": hold, "summary": port_sum(hold, fs, portfolio),
        "dca": dca_split(hold, portfolio, now), "rules": rules(fs, stables, portfolio, hold, prices, now),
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

from .config import LOCAL_LABEL, local_stamp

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
.rr-tick{display:grid;grid-template-columns:repeat(5,minmax(0,1fr));gap:10px;margin:6px 0 12px}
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
@media (max-width:760px){.rr-tick{grid-template-columns:repeat(2,minmax(0,1fr))}.rr-tick .rr-coin.gold{grid-column:1/-1}.rr-tiles{grid-template-columns:minmax(0,1fr)}}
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
.rr-rule p.x.rr-note{font-size:14.5px;color:var(--muted)}
.rr-also{margin-top:12px;padding:12px 14px;border-radius:12px;background:var(--panel2);border:1px dashed var(--line);font-size:14.5px;line-height:1.7}
.rr-also b{color:var(--ink)}.rr-also ul{margin:6px 0 0;padding-inline-start:20px}
.rr-kpi b small{display:block;color:var(--muted);font-size:12px;font-weight:500;margin-top:2px}
.rr-check{background:var(--panel2);border:1px solid var(--line);border-radius:14px;padding:12px 14px;margin-top:10px}
.rr-check b{font-size:14.5px}.rr-check ul{margin:6px 0 0;padding-inline-start:20px;color:var(--muted);font-size:13.5px;line-height:1.7}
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
    if ru.get("dca_month") is None:
        dca = "أدخل تاريخ البدء"
    elif ru.get("dca_done"):
        dca = "اكتمل (12 من 12)"
    else:
        dca = f'الشهر {_n(ru["dca_month"])} من {_n(12)}<small>حتى {_n(ru["dca_end"])}</small>'
    facts = [
        ("الدفعات المشروطة المنفذة", _n(format(ru["tranches_done"], "g")) + " من " + _n(format(ru["tranches_total"], "g"))),
        ("حالة الدفعة التالية", escape(ru["tranche_text"])),
        ("أقرب موعد للدفعة التالية", _n(ru["next_tranche_date"] or "—")),
        ("المهلة القصوى (18 شهراً)", _n(ru["deadline_date"] or "أدخل تاريخ البدء")),
        ("الشراء الدوري (12 شهراً)", dca),
        ("المراجعة الربعية", "هذا الشهر" if ru.get("review_this_month") else escape(ru.get("next_review_label") or "—")),
    ]
    kpi = "".join(f'<div class="rr-kpi"><span>{escape(a)}</span><b style="font-size:16px">{b}</b></div>' for a, b in facts)
    note = f'<p class="x rr-note">{_iso(ru["action_note"])}</p>' if ru.get("action_note") else ""
    also = ""
    if ru.get("also"):
        items = "".join(f"<li>{_iso(t)}</li>" for t in ru["also"])
        also = f'<div class="rr-also"><b>وأيضاً اليوم</b><ul>{items}</ul></div>'
    return _j(
        f'<section class="rr rr-rule rr-tone-{ru["tone"]}">',
        '<div class="rr-eyebrow">أعلى قاعدة مفعّلة الآن حسب تسلسل الأولويات (الجزء السابع)</div>',
        f'<div class="t">{escape(ru["action_title"])}</div>',
        f'<p class="x">{_iso(ru["action_text"])}</p>', note, also,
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
         ("solana", "SOL", "◎", "#14F1B5"), ("chainlink", "LINK", "⬡", "#4D8BFF"),
         ("pax-gold", "GOLD", "Au", "#E8C35A"))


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
    """Live price bar: BTC, ETH, SOL, LINK and gold (one ounce, via PAXG) with 24h change, 7-day line and today's range."""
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
            f'<div class="rr-coin{" gold" if cid == "pax-gold" else ""}" style="--c:{color}"><div class="top"><span class="sym"><i>{glyph}</i>{sym}</span>{chip}</div>'
            f'<div class="px">{_price(c.get("price"))}</div>{_spark(c.get("spark"), trend_up)}{rng}</div>')
    when, source = "", ""
    if fetched is not None and getattr(fetched, "fetched_at", None):
        when = f"{_n(local_stamp(fetched.fetched_at, with_date=False, seconds=True))} {LOCAL_LABEL}"
        source = fetched.source
    basis_ar = ("التغير خلال 24 ساعة، والخط لآخر 7 أيام" if basis == "24h" else "التغير منذ منتصف الليل UTC") + \
        "، والذهب للأونصة عبر PAXG"
    note = (f'<div class="rr-tick-note"><span class="rr-live">أسعار مباشرة · تتحدث كل 30 ثانية</span>'
            f'<span>{escape(basis_ar)} · {escape(source)} {when}</span></div>')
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
        f'<div><div class="h"><b>ب: إيقاف أصل واحد</b>{_manual_chip(ru)}</div>'
        '<small>تحقق يدوي أسبوعي: الشروط كاملة في بطاقة «الفحوص اليدوية» أدناه.</small></div>',
        f'<div><div class="h"><b>ج: نقطة مراجعة SOL</b><span class="rr-yes off">يونيو 2027</span></div>'
        f'<small>باقٍ {_n(ru["sol_review_days"])} يوماً: إيرادات تطبيقات سولانا تحت 91 مليون دولار مع خروج من صناديق SOL يعني تخفيض وزنها إلى 5%.</small></div>',
        "</div></div>",
    )


def _manual_chip(ru: dict) -> str:
    days = ru.get("manual_days")
    if days is None:
        return '<span class="rr-yes bad">لم يُسجَّل فحص</span>'
    if ru.get("manual_due"):
        return f'<span class="rr-yes bad">آخر فحص قبل {days} يوماً</span>'
    return f'<span class="rr-yes on">فُحص {"اليوم" if days == 0 else f"قبل {days} يوماً"}</span>'


def manual_card(ru: dict | None, has_portfolio: bool) -> str:
    """The checks the app cannot measure (Part 6 B and C, Part 10): a weekly checklist with the last check date."""
    if not ru:
        return ""
    items = (
        ("إيقاف أصل واحد (أي شرط يكفي، وتذهب الحصيلة إلى BTC)", (
            "توقف شبكة الأصل أكثر من 24 ساعة، أو أكثر من توقف واحد تجاوز 4 ساعات خلال 90 يوماً.",
            "ثغرة في البروتوكول نفسه، لا في تطبيق مبني عليه، تؤدي لخسارة أموال المستخدمين.",
            "حظر تنظيمي أو شطب من المنصات المرخصة الرئيسية في أوروبا.",
            "لـ LINK: إعلان رسمي بإلغاء شراكة DTCC أو استبدال Chainlink بحل منافس.")),
        (f"نقطة مراجعة SOL (30 يونيو 2027، باقٍ {ru['sol_review_days']} يوماً)", (
            "إيرادات تطبيقات سولانا لآخر 30 يوماً تحت 91 مليون دولار، مع خروج صافٍ من صناديق SOL في الربعين الأول والثاني: يُخفّض وزن SOL المستهدف إلى 5% ويذهب الفرق إلى BTC.",
            "التطبيق يعدّ الأيام فقط؛ الأرقام تُراجَع يدوياً في يونيو.")),
        ("قبل أي عملية", (
            "اكتب العملية وسببها في سجل القرارات قبل التنفيذ (البوابة 5).",
            "أي تعديل لقاعدة يُكتب بسببه وبياناته وينتظر 30 يوماً، ولا يُعدّل في أسبوع شهد حركة سعر حادة.")),
    )
    body = "".join(
        f'<div class="rr-check"><b>{escape(title)}</b><ul>{"".join(f"<li>{_iso(x)}</li>" for x in lines)}</ul></div>'
        for title, lines in items)
    last = ru.get("manual_check")
    status = (f'آخر فحص مسجَّل: {_n(last)}.' if last else "لم تسجّل أي فحص بعد.") + \
        (" اضغط الزر أدناه بعد كل فحص أسبوعي." if has_portfolio else " أدخل محفظتك أولاً ليُحفظ تاريخ الفحص.")
    return _j('<div class="rr rr-card"><h3>الفحوص اليدوية الأسبوعية</h3>',
              f'<div class="h" style="display:flex;justify-content:space-between;align-items:center;gap:8px">'
              f'<p class="cap" style="margin:0">ما لا يستطيع التطبيق قياسه. {status}</p>{_manual_chip(ru)}</div>',
              body, "</div>")


def buy_card(dca: list[dict]) -> str:
    rows = "".join(
        f'<tr><td><b>{escape(r["asset"])}</b></td><td>{_n(_usd(r["amount"]))}</td><td>{_n(_usd(r["tranche_amount"]))}</td>'
        f'<td>{escape(". ".join(x for x in (r["rule"], r["note"]) if x))}</td></tr>' for r in dca)
    return _j('<div class="rr rr-card"><h3>مبالغ الشراء حسب الدستور</h3>',
              '<p class="cap">الشراء الدوري يستمر في موعده حتى في الانهيارات. الدفعة المشروطة تُصرف فقط عندما تقول البطاقة أعلاه إنها مستحقة.</p>',
              '<div style="overflow-x:auto"><table class="rr-t2"><thead><tr><th>الأصل</th><th>الشراء الدوري هذا الشهر</th><th>الدفعة المشروطة</th><th>القاعدة</th></tr></thead>',
              f"<tbody>{rows}</tbody></table></div></div>")


# ------------------------------------------------------------------ portfolio
STOP_BASIS = {"close": "على الإغلاق اليومي", "live": "على السعر اللحظي: الإغلاق اليومي غير متاح الآن",
              "manual": "على القيمة التي تُدخلها"}


def portfolio_card(summary: dict, hold: list[dict], fs: dict | None, has_portfolio: bool, ru: dict | None = None) -> str:
    ru = ru or {}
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
        if h["over_cap"]:
            target += " · " + ("يُطبَّق في مراجعة هذا الشهر" if ru.get("review_this_month")
                               else "يُراجع في " + escape(ru.get("next_review_label") or "المراجعة الربعية"))
        if h["next_level"] is None:
            lvl, lcls = "اكتمل السلم", ""
        elif h["multiple"] is None:
            lvl, lcls = "—", ""
        else:
            price = (" عند " + _n(_usd(h["next_price"]))) if h["next_price"] is not None else ""
            state = "بلغ المستوى" if h["level_reached"] else "يبعد " + _n("%+.1f%%" % h["next_dist_pct"])
            lvl, lcls = f'{_n(str(h["next_level"]) + "x")}{price}<small>{state}</small>', "warn" if h["level_reached"] else ""
        if h["stop_on"] and h["stop_price"] is not None:
            peak = ("من قمة " + _n(_usd(h["stop_peak"])) + " · ") if h.get("stop_peak") else ""
            since = (" · منذ " + _n(h["stop_from"])) if h.get("stop_from") else ""
            stop = _n(_usd(h["stop_price"])) + f'<small>{peak}{STOP_BASIS.get(h.get("stop_basis"), "")}{since}</small>'
        else:
            stop = "غير مفعّل"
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

# ======================================================================
# radar/cycles.py
# ======================================================================
_SOURCES['cycles'] = r'''"""The money cycle, the economic cycle, risk appetite, gold, miners, and a historical test of the
constitution's capitulation signal.

All of it is context. The constitution (Part 10) keeps every buy and sell on its own rules, so
nothing here changes an amount or a date. Each reading carries its date, and a missing source
gives None instead of a guess.

Scores run from -2 to +2. For the macro dials (liquidity, economy, risk appetite) +2 is a strong
tailwind for risk assets. For the valuation dials (four-year cycle, MVRV, miners) -2 is
historically very cheap and +2 historically very expensive.
"""
from __future__ import annotations

import math
from bisect import bisect_right
from collections import deque
from datetime import date, timedelta

from .config import CYCLE_AVG, VALUATION_RULES
from .feed import _payload

FNG_MAX, FNG_DAYS, MVRV_MAX, DROP_PCT, DROP_WINDOW, GAP_DAYS = 15, 7, 0.80, 25, 90, 30


# ------------------------------------------------------------------ helpers
def _series(data: dict, key: str) -> list[tuple[str, float]]:
    out = []
    for row in _payload(data, key) or []:
        try:
            day, value = str(row[0])[:10], float(row[1])
        except (TypeError, ValueError, IndexError):
            continue
        if math.isfinite(value):
            out.append((day, value))
    out.sort()
    return out


class _At:
    """Value of a series on a day, or the last one before it."""

    def __init__(self, series):
        self.days = [d for d, _ in series]
        self.vals = [v for _, v in series]

    def __call__(self, day: str):
        i = bisect_right(self.days, day) - 1
        return self.vals[i] if i >= 0 else None


def shift(day: str, days: int) -> str:
    return (date.fromisoformat(day) + timedelta(days=days)).isoformat()


def pct(now, then):
    return None if now is None or not then else (now / then - 1) * 100


def score(value, cuts, scores):
    """A value below cuts[i] gets scores[i]; at or above the last cut, scores[-1]."""
    if value is None:
        return None
    for cut, s in zip(cuts, scores):
        if value < cut:
            return s
    return scores[-1]


def wavg(pairs):
    pairs = [(s, w) for s, w in pairs if s is not None]
    if not pairs:
        return None
    return sum(s * w for s, w in pairs) / sum(w for _, w in pairs)


def rolling_mean(values: list, n: int) -> list:
    out, total, window = [], 0.0, deque()
    for v in values:
        window.append(v)
        total += v
        if len(window) > n:
            total -= window.popleft()
        out.append(total / n if len(window) == n else None)
    return out


def tone(s, valuation=False):
    """good / mid / warn / bad for colouring a dial."""
    if s is None:
        return None
    if valuation:  # cheap is shown green, expensive red
        s = -s
    if s >= 0.75:
        return "good"
    if s > -0.75:
        return "mid"
    if s > -1.5:
        return "warn"
    return "bad"


def _dial(key, title, s, state, detail, ends, valuation=False, extra=None):
    out = {"key": key, "title": title, "score": None if s is None else round(s, 2), "state": state,
           "detail": detail, "ends": ends, "tone": tone(s, valuation), "valuation": valuation}
    out.update(extra or {})
    return out


MISSING = "بيانات ناقصة"


def _detail(bits: list[str], have: int, total: int) -> str:
    text = "، ".join(bits) if bits else "لا توجد قراءات متاحة الآن"
    return f"{text}. ({have} من {total} مؤشرات متاحة)"


def btc_closes(data: dict) -> list[tuple[str, float]]:
    """Longest daily BTC close series available: full history, else 400 days, else 5 years."""
    for key in ("btc_long", "btc_daily"):
        rows = _payload(data, key)
        if rows:
            return [(r[0], float(r[1])) for r in rows if r[1] is not None]
    return _series(data, "btc_history")


# ------------------------------------------------------------------ money cycle
def liquidity(data: dict, stables: dict | None = None) -> dict:
    walcl, tga, rrp = _series(data, "walcl"), _series(data, "tga"), _series(data, "rrp")
    net = []
    if walcl and tga and rrp:
        at_tga, at_rrp = _At(tga), _At(rrp)
        for day, assets in walcl:
            t, r = at_tga(day), at_rrp(day)
            if t is not None and r is not None:
                net.append((day, (assets - t - r * 1000) / 1e6))  # $ trillions
    net_now = net[-1] if net else None
    at_net = _At(net)
    net_13w = pct(net_now[1], at_net(shift(net_now[0], -91))) if net_now else None
    net_52w = pct(net_now[1], at_net(shift(net_now[0], -364))) if net_now else None

    # Fed + ECB + Bank of Japan balance sheets in dollars, at each month end
    ecb, boj, eur, jpy = (_series(data, k) for k in ("ecb", "boj", "eurusd", "usdjpy"))
    g3 = []
    if walcl and ecb and boj and eur and jpy:
        at_fed, at_ecb, at_boj, at_eur, at_jpy = _At(walcl), _At(ecb), _At(boj), _At(eur), _At(jpy)
        last = min(walcl[-1][0], ecb[-1][0], eur[-1][0], jpy[-1][0])
        y, m = int(last[:4]), int(last[5:7])
        stamps = []
        for _ in range(27):
            m -= 1
            if m == 0:
                y, m = y - 1, 12
            nxt = date(y + (m == 12), m % 12 + 1, 1)
            stamps.append((nxt - timedelta(days=1)).isoformat())
        for day in sorted(stamps) + [last]:
            parts = (at_fed(day), at_ecb(day), at_eur(day), at_boj(day), at_jpy(day))
            if None in parts or not parts[4]:
                continue
            fed, e, eu, b, j = parts
            g3.append((day, (fed + e * eu + b * 100 / j) / 1e6))  # $ trillions
    g3_now = g3[-1] if g3 else None
    at_g3 = _At(g3)
    g3_3m = pct(g3_now[1], at_g3(shift(g3_now[0], -92))) if g3_now else None
    g3_12m = pct(g3_now[1], at_g3(shift(g3_now[0], -365))) if g3_now else None

    m2 = _series(data, "m2")
    m2_yoy = m2_month = None
    if m2:
        by_month = {d[:7]: v for d, v in m2}
        m2_month = m2[-1][0][:7]
        prev = f"{int(m2_month[:4]) - 1}{m2_month[4:]}"
        m2_yoy = pct(by_month[m2_month], by_month.get(prev))

    dxy = _series(data, "dxy")
    dxy_60 = pct(dxy[-1][1], _At(dxy)(shift(dxy[-1][0], -60))) if dxy else None
    st30 = (stables or {}).get("change_30d_pct")

    parts = [(score(net_13w, (-3, -1, 1, 3), (-2, -1, 0, 1, 2)), 2),
             (score(g3_3m, (-3, -1, 1, 3), (-2, -1, 0, 1, 2)), 1),
             (score(m2_yoy, (0, 3, 6, 9), (-2, -1, 0, 1, 2)), 1),
             (score(st30, (-2, -0.5, 0.5, 2), (-2, -1, 0, 1, 2)), 1),
             (score(dxy_60, (-3, -1, 1, 3), (2, 1, 0, -1, -2)), 1)]
    have = sum(x is not None for x, _ in parts)
    # The verdict needs net liquidity (the main input) or at least 3 of the 5 inputs.
    s = wavg(parts) if (parts[0][0] is not None or have >= 3) else None
    state = MISSING if s is None else ("تتوسع" if s >= 0.75 else "تنكمش" if s <= -0.75 else "مختلطة")
    bits = []
    if net_13w is not None:
        bits.append("السيولة الأمريكية الصافية %+.1f%% في 13 أسبوعاً" % net_13w)
    if g3_3m is not None:
        bits.append("ميزانيات البنوك المركزية الثلاثة %+.1f%% في 3 أشهر" % g3_3m)
    if m2_yoy is not None:
        bits.append("M2 الأمريكي %+.1f%% سنوياً" % m2_yoy)
    if st30 is not None:
        bits.append("العملات المستقرة %+.1f%% في 30 يوماً" % st30)
    if dxy_60 is not None:
        bits.append("الدولار %+.1f%% في 60 يوماً" % dxy_60)
    return {
        "dial": _dial("liquidity", "دورة السيولة", s, state, _detail(bits, have, 5), ("تنكمش", "تتوسع")),
        "net": net, "net_now": net_now, "net_13w": net_13w, "net_52w": net_52w,
        "g3": g3, "g3_now": g3_now, "g3_3m": g3_3m, "g3_12m": g3_12m,
        "m2_yoy": m2_yoy, "m2_month": m2_month, "dxy_60": dxy_60, "stables_30": st30,
        "rrp_now": rrp[-1] if rrp else None, "tga_now": tga[-1] if tga else None,
    }


# ------------------------------------------------------------------ economic cycle
def economy(data: dict, cpi_months: list[dict]) -> dict:
    cf = _series(data, "cfnai")
    cf_now = cf[-1] if cf else None
    cf_3m = cf[-4][1] if len(cf) >= 4 else None
    sahm = _series(data, "sahm")
    sahm_now = sahm[-1] if sahm else None
    c3m = _series(data, "t10y3m")
    c3m_now = c3m[-1] if c3m else None
    c3m_min = min((v for d, v in c3m if d >= shift(c3m[-1][0], -365)), default=None) if c3m else None
    c2y = _series(data, "t10y2y")
    c2y_now = c2y[-1] if c2y else None
    claims = _series(data, "claims")
    claims_4w = claims_low = claims_rise = None
    if len(claims) >= 8:
        ma4 = rolling_mean([v for _, v in claims], 4)
        claims_4w = ma4[-1]
        recent = [v for (d, _), v in zip(claims, ma4) if v is not None and d >= shift(claims[-1][0], -364)]
        claims_low = min(recent) if recent else None
        claims_rise = pct(claims_4w, claims_low)

    yoy = [m for m in cpi_months if m.get("cpi_yoy") is not None]
    infl_now = yoy[-1]["cpi_yoy"] if yoy else None
    infl_month = yoy[-1]["month"] if yoy else None
    # trend over six months; with a shorter history, over as many months as there are (at least three)
    span = min(6, len(yoy) - 1) if len(yoy) >= 4 else None
    infl_6m = yoy[-1 - span]["cpi_yoy"] if span else None
    infl_trend = None if infl_now is None or infl_6m is None else infl_now - infl_6m

    if c3m_now is None:
        curve_s, curve_ar = None, "غير متاح"
    elif c3m_now[1] < 0:
        curve_s, curve_ar = -1, "منعكس: إنذار ركود تاريخي"
    elif c3m_min is not None and c3m_min < 0:
        curve_s, curve_ar = -1, "خرج من الانعكاس خلال عام: الفترة التي سبقت الركود تاريخياً"
    elif c3m_now[1] >= 1:
        curve_s, curve_ar = 1, "حاد الانحدار: طبيعي"
    else:
        curve_s, curve_ar = 0, "مسطح لكنه موجب"

    cu = _series(data, "cu_au")
    cu_now = cu[-1] if cu else None
    cu_3m = pct(cu_now[1], _At(cu)(shift(cu_now[0], -91))) if cu_now else None

    parts = [(score(cf_now and cf_now[1], (-0.7, -0.35, 0, 0.2), (-2, -1, 0, 1, 2)), 2),
             (score(sahm_now and sahm_now[1], (0, 0.3, 0.5), (1, 0, -1, -2)), 1),
             (curve_s, 1),
             (score(claims_rise, (3, 10, 20), (1, 0, -1, -2)), 1),
             (score(cu_3m, (-10, -3, 3, 10), (-2, -1, 0, 1, 2)), 1)]
    have = sum(x is not None for x, _ in parts)
    # The verdict needs a growth gauge (Chicago Fed or Sahm) and at least 3 inputs.
    s = wavg(parts) if (parts[0][0] is not None or parts[1][0] is not None) and have >= 3 else None
    if s is None:
        state = MISSING
    elif s >= 0.75:
        state = "نمو فوق الاتجاه"
    elif s > -0.75:
        state = "قريب من الاتجاه"
    elif s > -1.5:
        state = "يتباطأ"
    else:
        state = "إشارات ركود"
    flags = []
    if sahm_now and sahm_now[1] >= 0.5:
        flags.append("قاعدة ساهم تحققت (0.50 أو أكثر)")
    if cf_now and cf_now[1] <= -0.7:
        flags.append("مؤشر شيكاغو تحت −0.70")
    if c3m_now and c3m_now[1] < 0:
        flags.append("منحنى العائد منعكس")
    bits = []
    if cf_now:
        bits.append("نشاط شيكاغو %+.2f" % cf_now[1])
    if sahm_now:
        bits.append("ساهم %.2f" % sahm_now[1])
    if c3m_now:
        bits.append("منحنى 10س−3ش %+.2f" % c3m_now[1])
    if cu_3m is not None:
        bits.append("النحاس/الذهب %+.1f%% في 3 أشهر" % cu_3m)
    return {
        "dial": _dial("economy", "الدورة الاقتصادية", s, state, _detail(bits, have, 5), ("ركود", "توسع")),
        "cu_au": cu_now, "cu_au_3m": cu_3m,
        "cfnai": cf_now, "cfnai_3m": cf_3m, "sahm": sahm_now, "t10y3m": c3m_now, "t10y3m_min": c3m_min,
        "t10y2y": c2y_now, "curve_ar": curve_ar, "claims_4w": claims_4w, "claims_low": claims_low,
        "claims_rise": claims_rise, "claims_date": claims[-1][0] if claims else None,
        "infl_now": infl_now, "infl_6m": infl_6m, "infl_trend": infl_trend, "infl_month": infl_month,
        "infl_span": span,
        "flags": flags,
    }


CLOCK = {
    # key: (Arabic name, best asset class in the Merrill Lynch investment clock, what it has meant for risk assets)
    "reflation": ("إعادة الإنعاش", "السندات",
                  "النمو تحت الاتجاه والتضخم يتراجع: البنوك المركزية تخفض الفائدة، والسيولة تعود عادة قبل النمو."),
    "recovery": ("التعافي", "الأسهم",
                 "النمو فوق الاتجاه والتضخم يتراجع: أفضل بيئة تاريخية للأصول عالية المخاطر."),
    "overheat": ("السخونة", "السلع",
                 "النمو فوق الاتجاه والتضخم يرتفع: الأصول عالية المخاطر تعمل لكن الفائدة والعوائد ترتفع والتقلب يعود."),
    "stagflation": ("الركود التضخمي", "النقد",
                    "النمو تحت الاتجاه والتضخم يرتفع: البنوك المركزية تُبقي الفائدة مرتفعة، وهي أصعب بيئة للأصول عالية المخاطر."),
}


def clock(econ: dict) -> dict:
    cf, trend = econ.get("cfnai"), econ.get("infl_trend")
    if cf is None or trend is None:
        return {"key": None, "name": "غير متاح", "best": "—", "text": "يلزم مؤشر شيكاغو للنشاط واتجاه التضخم.",
                "growth_up": None, "infl_up": None}
    growth_up, infl_up = cf[1] > 0, trend > 0
    key = {(False, False): "reflation", (True, False): "recovery",
           (True, True): "overheat", (False, True): "stagflation"}[(growth_up, infl_up)]
    name, best, text = CLOCK[key]
    return {"key": key, "name": name, "best": best, "text": text, "growth_up": growth_up, "infl_up": infl_up}


# ------------------------------------------------------------------ risk appetite
def risk(data: dict) -> dict:
    spx = _series(data, "spx")
    spx_now = spx[-1] if spx else None
    spx_ma = None
    if len(spx) >= 200:
        spx_ma = sum(v for _, v in spx[-200:]) / 200
    spx_dist = pct(spx_now[1], spx_ma) if spx_now and spx_ma else None
    vix = _series(data, "vix")
    vix_now = vix[-1] if vix else None
    nfci = _series(data, "nfci")
    nfci_now = nfci[-1] if nfci else None
    hy = _series(data, "hy")
    hy_now = hy[-1] if hy else None
    # credit spreads are scored in the bond dial, so they are shown here but not counted twice
    parts = [(score(spx_dist, (-8, -2, 2, 8), (-2, -1, 0, 1, 2)), 1),
             (score(vix_now and vix_now[1], (15, 20, 28), (1, 0, -1, -2)), 1),
             (score(nfci_now and nfci_now[1], (-0.3, 0, 0.5), (1, 0, -1, -2)), 1)]
    have = sum(x is not None for x, _ in parts)
    s = wavg(parts) if have >= 2 else None
    state = MISSING if s is None else ("شهية للمخاطرة" if s >= 0.75 else "هروب من المخاطرة" if s <= -0.75 else "حذر")
    bits = []
    if spx_dist is not None:
        bits.append("S&P 500 %+.1f%% عن متوسط 200 جلسة" % spx_dist)
    if vix_now:
        bits.append("VIX %.1f" % vix_now[1])
    if nfci_now:
        bits.append("الظروف المالية %+.2f" % nfci_now[1])
    return {
        "dial": _dial("risk", "شهية المخاطرة", s, state, _detail(bits, have, 3), ("هروب", "إقبال")),
        "spx": spx_now, "spx_ma200": spx_ma, "spx_dist": spx_dist, "vix": vix_now, "nfci": nfci_now, "hy": hy_now,
    }


# ------------------------------------------------------------------ gold
def gold(data: dict, btc: list[tuple[str, float]], live: dict | None = None, btc_live: float | None = None) -> dict:
    g = _series(data, "gold_hist")
    live_gold = ((live or {}).get("pax-gold") or {}).get("price")
    if not g and not live_gold:
        return {"dial": _dial("gold", "البيتكوين مقابل الذهب", None, "غير متاح", "سعر الذهب غير متاح الآن.",
                              ("أضعف", "أقوى")), "price": None}
    price = live_gold or g[-1][1]
    rec_day, rec = max(g, key=lambda x: x[1]) if g else (None, None)
    if rec is not None and price > rec:
        rec_day, rec = "اليوم", price
    closes = [v for _, v in g]
    ma200 = sum(closes[-200:]) / 200 if len(closes) >= 200 else None
    at_g = _At(g)
    chg30 = pct(price, at_g(shift(g[-1][0], -30))) if g else None
    chg_ytd = None
    if g:
        year_end = f"{int(g[-1][0][:4]) - 1}-12-31"
        chg_ytd = pct(price, at_g(year_end))

    ratio = []
    if g and btc:
        at_btc = _At(btc)
        first_btc = btc[0][0]
        for day, gv in g:
            if day >= first_btc:
                b = at_btc(day)
                if b:
                    ratio.append((day, b / gv))
    r_now = (btc_live / price) if btc_live and price else (ratio[-1][1] if ratio else None)
    r_vals = [v for _, v in ratio]
    r_ma = sum(r_vals[-200:]) / 200 if len(r_vals) >= 200 else None
    r_peak_day, r_peak = max(ratio, key=lambda x: x[1]) if ratio else (None, None)
    r_365 = pct(r_now, _At(ratio)(shift(ratio[-1][0], -365))) if ratio else None
    r_vs_ma = pct(r_now, r_ma) if r_now and r_ma else None
    s = score(r_vs_ma, (-20, -5, 5, 20), (-2, -1, 0, 1, 2))
    state = "غير متاح" if s is None else ("البيتكوين أقوى" if s >= 1 else "البيتكوين أضعف" if s <= -1 else "متقاربان")
    detail = ("أونصة ذهب واحدة = %s، والبيتكوين يشتري %.1f أونصة" % (f"${price:,.0f}", r_now)) if r_now else \
        f"أونصة الذهب ${price:,.0f}"
    real10 = _series(data, "real10y")
    return {
        "dial": _dial("gold", "البيتكوين مقابل الذهب", s, state, detail, ("أضعف", "أقوى")),
        "price": price, "date": g[-1][0] if g else None, "record": rec, "record_day": rec_day,
        "from_record": pct(price, rec), "ma200": ma200, "above_ma": None if ma200 is None else price > ma200,
        "chg30": chg30, "chg_ytd": chg_ytd, "ratio": ratio, "ratio_now": r_now, "ratio_ma": r_ma,
        "ratio_vs_ma": r_vs_ma, "ratio_peak": r_peak, "ratio_peak_day": r_peak_day,
        "ratio_from_peak": pct(r_now, r_peak), "ratio_365": r_365, "real10y": real10[-1] if real10 else None,
    }


# ------------------------------------------------------------------ miners
def miners(data: dict, btc: list[tuple[str, float]]) -> dict:
    rows = _payload(data, "miners") or []
    hr = [(r[0], float(r[1])) for r in rows if r[1] is not None]
    iss = [(r[0], float(r[2])) for r in rows if len(r) > 2 and r[2] is not None]
    out = {"puell": None, "ribbon": None, "ma30": [], "ma60": [], "days": []}
    if len(iss) >= 365:
        vals = [v for _, v in iss]
        out["puell"] = (sum(vals[-7:]) / 7) / (sum(vals[-365:]) / 365)
        out["puell_date"] = iss[-1][0]
    if len(hr) >= 90:
        vals = [v for _, v in hr]
        ma30, ma60 = rolling_mean(vals, 30), rolling_mean(vals, 60)
        days = [d for d, _ in hr]
        capit = [a is not None and b is not None and a < b for a, b in zip(ma30, ma60)]
        streak = 0
        for c in reversed(capit):
            if not c:
                break
            streak += 1
        # Recovery signal (Capriole's hash ribbons): the 30-day average crosses back above the 60-day
        # after a capitulation, and BTC's 10-day average price is above its 20-day average.
        at_btc = _At(btc)
        last_signal = None
        pending = False
        for i in range(1, len(days)):
            if capit[i - 1] and not capit[i]:
                pending = True
            if capit[i]:
                pending = False
            if pending and btc:
                p10 = [at_btc(shift(days[i], -k)) for k in range(10)]
                p20 = [at_btc(shift(days[i], -k)) for k in range(20)]
                if None not in p20 and sum(p10) / 10 > sum(p20) / 20:
                    last_signal, pending = days[i], False
        out.update(ma30=ma30, ma60=ma60, days=days, ribbon={
            "capitulation": capit[-1], "streak": streak, "last_signal": last_signal,
            "hash_30d": pct(ma30[-1], ma30[-31]) if len(ma30) > 31 and ma30[-31] else None,
            "date": days[-1], "ma30_now": ma30[-1], "ma60_now": ma60[-1]})
    rib = out["ribbon"]
    s = score(out["puell"], (0.5, 0.8, 1.5, 3.0), (-2, -1, 0, 1, 2))
    if rib and rib["capitulation"]:
        state = "استسلام المعدّنين منذ %d يوماً" % rib["streak"]
    elif rib and rib["last_signal"] and rib["last_signal"] >= shift(rib["date"], -30):
        state = "إشارة تعافٍ من الاستسلام"
    elif out["puell"] is not None:
        state = "ضغط على المعدّنين" if out["puell"] < 0.8 else ("أرباح مرتفعة" if out["puell"] > 1.5 else "طبيعي")
    else:
        state = "غير متاح"
    detail = ("مضاعف Puell %.2f" % out["puell"]) if out["puell"] is not None else "مضاعف Puell غير متاح"
    out["dial"] = _dial("miners", "المعدّنون", s, state, detail, ("رخيص", "مكلف"), valuation=True)
    return out


# ------------------------------------------------------------------ four-year cycle and MVRV
def four_year(ctx: dict) -> dict:
    dd, dsa = ctx.get("drawdown"), ctx.get("days_since_ath")
    cuts, scores = VALUATION_RULES["drawdown"]
    s = score(dd, cuts, scores)
    avg = CYCLE_AVG["peak_to_bottom_days"]
    if dsa is None:
        state, detail = "غير متاح", "تاريخ القمة غير متاح."
    else:
        state = ("تجاوز متوسط مدة الهبوط" if dsa > avg else "داخل نافذة الهبوط المعتادة") if (dd or 0) < -20 else "قرب القمة"
        detail = "%d يوماً منذ القمة (المتوسط حتى القاع %d)، والسعر %+.0f%% عنها" % (dsa, avg, dd or 0)
    return _dial("cycle", "دورة الأربع سنوات", s, state, detail, ("رخيص", "مكلف"), valuation=True)


def mvrv_dial(fs: dict | None) -> dict:
    mv = (fs or {}).get("mvrv")
    cuts, scores = VALUATION_RULES["mvrv"]
    s = score(mv, cuts, scores)
    if mv is None:
        return _dial("mvrv", "MVRV على السلسلة", None, "غير متاح", "MVRV غير متاح الآن.", ("رخيص", "مكلف"), True)
    state = "تحت السعر المحقق" if mv < 1 else ("منطقة القمم التاريخية" if mv >= 3 else "فوق السعر المحقق")
    return _dial("mvrv", "MVRV على السلسلة", s, state, "MVRV %.2f، وحد الشرط ب 0.80" % mv, ("رخيص", "مكلف"), True)


# ------------------------------------------------------------------ the compass
def compass(liq: dict, eco: dict, rsk: dict, clk: dict, gld: dict, mine: dict, cyc: dict, mv: dict,
            bnd: dict | None = None) -> dict:
    bond_dial = (bnd or {}).get("dial") or _dial("bonds", "سوق السندات", None, MISSING, "لا توجد قراءات متاحة الآن.",
                                                  ("تشديد", "تيسير"))
    macro_parts = [(liq["dial"]["score"], 2), (eco["dial"]["score"], 1), (rsk["dial"]["score"], 1),
                   (bond_dial["score"], 1)]
    value_parts = [(cyc["score"], 1), (mv["score"], 1), (mine["dial"]["score"], 1)]
    macro = wavg(macro_parts) if sum(x is not None for x, _ in macro_parts) >= 3 else None
    value = wavg(value_parts) if sum(x is not None for x, _ in value_parts) >= 2 else None
    m_key = None if macro is None else ("tail" if macro >= 0.75 else "head" if macro <= -0.75 else "mixed")
    v_key = None if value is None else ("cheap" if value <= -0.75 else "dear" if value >= 0.75 else "mid")
    m_ar = {"tail": "داعمة", "head": "معاكسة", "mixed": "مختلطة", None: "بيانات ناقصة"}[m_key]
    v_ar = {"cheap": "رخيص تاريخياً", "dear": "مكلف تاريخياً", "mid": "متوسط", None: "غير معروف"}[v_key]
    reads = {
        ("cheap", "head"): "رخيص تاريخياً والرياح الكلية معاكسة. في الدورات السابقة تكوّن القاع ببطء وقد نزل السعر "
                           "أكثر قبل أن يرتد، ولهذا تتباعد دفعاتك 30 يوماً ويستمر الشراء الدوري في موعده.",
        ("cheap", "mixed"): "رخيص تاريخياً والرياح الكلية مختلطة. هذه منطقة التجميع التي صُممت لها دفعاتك المشروطة.",
        ("cheap", "tail"): "رخيص تاريخياً والرياح الكلية داعمة: من أندر المراحل في الدورات السابقة.",
        ("mid", "head"): "تقييم متوسط والرياح الكلية معاكسة: لا شرط شراء إضافي ولا سبب للبيع خارج السلم.",
        ("mid", "mixed"): "تقييم متوسط ورياح مختلطة: الشراء الدوري وحده يعمل.",
        ("mid", "tail"): "تقييم متوسط والرياح الكلية داعمة: مرحلة الصعود المعتادة، والقرار لسلم الخروج عند المضاعفات.",
        ("dear", "head"): "مكلف تاريخياً والرياح معاكسة: أخطر مزيج في الدورات السابقة. سلم الخروج والوقف المتحرك هما المرجع.",
        ("dear", "mixed"): "مكلف تاريخياً والرياح مختلطة: راجع مستويات سلم الخروج في تبويب «محفظتي».",
        ("dear", "tail"): "مكلف تاريخياً والرياح داعمة: مرحلة الاندفاع، والقرار لسلم الخروج عند المضاعفات فقط.",
    }
    return {"macro": None if macro is None else round(macro, 2), "value": None if value is None else round(value, 2),
            "macro_key": m_key, "value_key": v_key, "macro_ar": m_ar, "value_ar": v_ar,
            "read": reads.get((v_key, m_key), "مصادر الاقتصاد والسيولة لم تصل بعد، فلا توجد قراءة كاملة الآن. "
                              "راجع تبويب «المصادر» لترى أي مصدر متأخر."),
            "macro_dials": [liq["dial"], bond_dial, eco["dial"], rsk["dial"], gld["dial"]],
            "bond_alerts": (bnd or {}).get("alerts") or [],
            "value_dials": [cyc, mv, mine["dial"]], "clock": clk}


def build(data: dict, ctx: dict, fs: dict | None, stables: dict, cpi_months: list[dict], prices: dict) -> dict:
    btc = btc_closes(data)
    liq = liquidity(data, stables)
    eco = economy(data, cpi_months)
    clk = clock(eco)
    rsk = risk(data)
    gld = gold(data, btc, prices, ctx.get("price"))
    mine = miners(data, btc)
    cyc = four_year(ctx)
    mv = mvrv_dial(fs)
    from . import bonds  # bonds imports helpers from this module
    bnd = bonds.analyse(data)
    return {"liquidity": liq, "economy": eco, "clock": clk, "risk": rsk, "gold": gld, "miners": mine,
            "bonds": bnd, "compass": compass(liq, eco, rsk, clk, gld, mine, cyc, mv, bnd), "btc": btc}


# ------------------------------------------------------------------ historical test
def conditions(rows: list[tuple], fng: dict[str, float]) -> list[tuple[bool, bool, bool, float]]:
    """Constitution conditions A, B, C and the drop from the 90-day high, for every row (day, close, mvrv).

    Same definitions as v51.py; the rolling 90-day high uses a monotonic queue, so this is one pass."""
    days = [r[0] for r in rows]
    closes = [r[1] for r in rows]
    window: deque = deque()
    streak, last_low = 0, None
    out = []
    for i, (day, close, mvrv) in enumerate(rows):
        start = shift(day, -DROP_WINDOW)
        while window and days[window[0]] <= start:
            window.popleft()
        while window and closes[window[-1]] <= close:
            window.pop()
        window.append(i)
        drop = (close / closes[window[0]] - 1) * 100
        f = fng.get(day)
        if f is not None and f < FNG_MAX:
            streak = streak + 1 if last_low == shift(day, -1) else 1
            last_low = day
        else:
            streak = 0
        out.append((f is not None and f < FNG_MAX and streak >= FNG_DAYS,
                    mvrv is not None and mvrv <= MVRV_MAX, drop <= -DROP_PCT, drop))
    return out


def backtest(long_rows: list, fng_rows: list) -> dict | None:
    """Replay the constitution's capitulation signal on every day since 2010.

    Same definitions as v51.py: A = Fear & Greed under 15 for 7 days in a row; B = MVRV at or below
    0.80; C = close 25% or more under the highest close of the last 90 days; signal = 2 of 3; a new
    tranche needs 30 days since the last one. Fear & Greed starts in February 2018, so before that
    the signal needs both B and C.
    """
    rows = [(str(r[0])[:10], float(r[1]), None if r[2] is None else float(r[2]))
            for r in long_rows or [] if r and r[1]]
    rows.sort()
    if len(rows) < 400:
        return None
    fng = {str(d)[:10]: float(v) for d, v in fng_rows or []}
    fng_start = min(fng) if fng else None
    days = [d for d, _, _ in rows]
    closes = [c for _, c, _ in rows]
    last_day = days[-1]

    marks, tranches = [], []
    last_t = None
    fng_by_day = fng
    for i, (a, b, c, drop) in enumerate(conditions(rows, fng_by_day)):
        day, close, mvrv = rows[i]
        if a + b + c >= 2:
            marks.append(i)
            if last_t is None or day >= shift(last_t, GAP_DAYS):
                tranches.append({"i": i, "date": day, "price": close, "a": a, "b": b, "c": c,
                                 "mvrv": mvrv, "fng": fng_by_day.get(day), "drop": drop})
                last_t = day

    def fwd(i, horizon):
        target = shift(days[i], horizon)
        if target > last_day:
            return None
        j = bisect_right(days, target) - 1
        return (closes[j] / closes[i] - 1) * 100

    episode, prev, n = 0, None, 0
    for t in tranches:
        if prev is None or t["date"] > shift(prev, 180):
            episode, n = episode + 1, 0
        n += 1
        t["n"] = n
        t["episode"] = episode
        prev = t["date"]
        i = t["i"]
        for h in (90, 180, 365, 730):
            t[f"r{h}"] = fwd(i, h)
        end = bisect_right(days, shift(days[i], 365))
        seg = closes[i + 1:end]
        if seg:
            low = min(seg)
            t["worst"] = (low / closes[i] - 1) * 100
            t["worst_day"] = days[i + 1 + seg.index(low)]
        else:
            t["worst"] = t["worst_day"] = None
        t["to_now"] = (closes[-1] / closes[i] - 1) * 100

    def stats(values):
        values = sorted(v for v in values if v is not None)
        if not values:
            return None
        n = len(values)
        mid = values[n // 2] if n % 2 else (values[n // 2 - 1] + values[n // 2]) / 2
        return {"n": n, "median": mid, "min": values[0], "max": values[-1],
                "positive": 100 * sum(v > 0 for v in values) / n}

    base_from = bisect_right(days, "2011-01-01")
    baseline = {h: stats(fwd(i, h) for i in range(base_from, len(rows), 3)) for h in (90, 180, 365)}
    summary = {h: stats(t[f"r{h}"] for t in tranches) for h in (90, 180, 365, 730)}
    modern = [t for t in tranches if fng_start and t["date"] >= fng_start]
    summary_modern = {h: stats(t[f"r{h}"] for t in modern) for h in (90, 180, 365)}
    worst = stats(t["worst"] for t in tranches)

    eps = []
    for e in sorted({t["episode"] for t in tranches}):
        ts = [t for t in tranches if t["episode"] == e]
        first3 = ts[:3]
        avg = sum(t["price"] for t in first3) / len(first3)
        i0 = ts[0]["i"]
        target = bisect_right(days, shift(ts[-1]["date"], 365)) - 1
        eps.append({"episode": e, "start": ts[0]["date"], "end": ts[-1]["date"], "count": len(ts),
                    "avg3": avg, "low": min(closes[i0:target + 1]) if target >= i0 else None,
                    "r365_avg3": None if shift(first3[-1]["date"], 365) > last_day else
                    (closes[bisect_right(days, shift(first3[-1]["date"], 365)) - 1] / avg - 1) * 100,
                    "to_now_avg3": (closes[-1] / avg - 1) * 100})
    for t in tranches:
        t.pop("i", None)
    return {"tranches": tranches, "episodes": eps, "summary": summary, "summary_modern": summary_modern,
            "baseline": baseline, "worst": worst, "signal_days": len(marks), "days": len(rows),
            "first": days[0], "last": last_day, "fng_start": fng_start, "price_now": closes[-1],
            "series": [(days[i], closes[i]) for i in range(0, len(rows), 3)] + [(last_day, closes[-1])]}
'''

# ======================================================================
# radar/ui_cycles.py
# ======================================================================
_SOURCES['ui_cycles'] = r'''"""HTML blocks for the cycles tab and the historical test. Every block is one HTML string without blank lines."""
from __future__ import annotations

import re
from html import escape

from .ui_v51 import _j, _n, _pct, _usd

CSS = """<style>
header[data-testid="stHeader"],[data-testid="stToolbar"],[data-testid="stDecoration"],.stAppDeployButton{display:none !important}
[data-testid="stAppViewContainer"] .block-container{padding-top:.8rem !important}
.rr-kpi small span{display:inline;font-size:inherit;color:inherit}
.rc-head{display:grid;grid-template-columns:repeat(auto-fit,minmax(200px,1fr));gap:10px;margin-top:14px}
.rc-head>div{background:var(--panel2);border:1px solid var(--line);border-radius:14px;padding:12px 14px}
.rc-head span{display:block;color:var(--muted);font-size:12.5px}
.rc-head b{display:block;font-size:22px;margin-top:2px}
.rc-read{margin:12px 0 4px;font-size:15.5px;line-height:1.8;color:var(--ink);border-inline-start:3px solid var(--accent);padding-inline-start:12px}
.rr-card h4{font-size:14px;color:var(--muted);font-weight:600;margin:18px 0 8px}
.rc-dials{display:grid;grid-template-columns:repeat(auto-fit,minmax(230px,1fr));gap:10px}
.rc-dial{background:var(--panel2);border:1px solid var(--line);border-radius:14px;padding:12px 14px;display:grid;gap:8px;align-content:start}
.rc-dial .h{display:flex;justify-content:space-between;align-items:center;gap:8px}
.rc-dial .h b{font-size:15px}
.rc-chip{display:inline-block;border-radius:999px;padding:3px 10px;font-size:12.5px;font-weight:700;white-space:nowrap;color:var(--tone,var(--muted));background:color-mix(in srgb,var(--tone,#93A3B5) 18%,transparent)}
.rc-meter{position:relative;height:8px;border-radius:999px;margin:4px 0 0}
.rc-meter.m{background:linear-gradient(to left,var(--stop),var(--warn) 30%,var(--steady) 55%,var(--go))}
.rc-meter.v{background:linear-gradient(to left,var(--go),var(--steady) 45%,var(--warn) 70%,var(--stop))}
.rc-meter i{position:absolute;top:50%;width:16px;height:16px;border-radius:50%;background:var(--ink);border:3px solid var(--panel);transform:translate(50%,-50%);box-shadow:0 0 0 1px var(--line)}
.rc-ends{display:flex;justify-content:space-between;font-size:11px;color:var(--muted)}
.rc-dial small{color:var(--muted);font-size:12.5px;line-height:1.6}
.rc-clock{display:grid;grid-template-columns:74px minmax(0,1fr) minmax(0,1fr);gap:8px;margin-top:14px;align-items:stretch}
.rc-clock .ax{color:var(--muted);font-size:12px;display:grid;place-items:center;text-align:center;line-height:1.4}
.rc-q{background:var(--panel2);border:1px solid var(--line);border-radius:14px;padding:12px;display:grid;gap:4px;align-content:start;min-height:86px}
.rc-q b{font-size:15px}.rc-q span{color:var(--muted);font-size:12.5px}
.rc-q.now{border:2px solid var(--accent);background:linear-gradient(160deg,color-mix(in srgb,var(--accent) 16%,var(--panel2)),var(--panel2))}
.rc-q.now em{font-style:normal;font-size:11.5px;font-weight:700;color:#1B1104;background:var(--accent);border-radius:999px;padding:1px 8px;justify-self:start}
.rc-flags{margin:12px 0 0;padding:10px 14px;border-radius:12px;background:color-mix(in srgb,var(--stop) 12%,var(--panel2));border:1px solid color-mix(in srgb,var(--stop) 45%,var(--line));font-size:14px}
.rc-note{color:var(--muted);font-size:12.5px;line-height:1.7;margin:12px 0 0}
.rr-coin.gold .sym i{color:#2A1E02}
.rr-strip{display:flex;flex-wrap:wrap;gap:8px;align-items:center;margin:2px 0 16px;padding:12px 14px;background:var(--panel);border:1px solid var(--line);border-radius:16px;font-size:14px}
.rr-strip>span:first-child{color:var(--muted)}
.rr-strip p{flex-basis:100%;margin:4px 0 0;color:var(--ink);font-size:14px;line-height:1.7}
.rc-good{--tone:var(--go)}.rc-mid{--tone:var(--steady)}.rc-warn{--tone:var(--warn)}.rc-bad{--tone:var(--stop)}
@media (max-width:640px){.rc-clock{grid-template-columns:52px minmax(0,1fr) minmax(0,1fr);gap:6px}.rc-q{padding:10px;min-height:78px}.rc-q b{font-size:14px}.rc-head b{font-size:19px}}
/* navigation: every tab visible at once, no sideways scrolling; the open tab is the lit one */
.stTabs [data-baseweb="tab-list"]{display:flex;flex-wrap:wrap;gap:6px;overflow:visible !important;padding:6px 0 14px;margin-bottom:8px;border-bottom:1px solid var(--line);background:transparent}
.stTabs [data-baseweb="tab-highlight"],.stTabs [data-baseweb="tab-border"],.stTabs [data-baseweb="tab-list"]~button{display:none !important}
.stTabs button[data-baseweb="tab"]{flex:1 1 auto;height:auto;min-height:44px;margin:0 !important;padding:8px 11px;border-radius:12px;background:var(--panel);border:1px solid var(--line);color:var(--muted);transition:background .15s,border-color .15s,color .15s}
.stTabs button[data-baseweb="tab"] [data-testid="stMarkdownContainer"]{width:100%}
.stTabs button[data-baseweb="tab"] p{display:flex;align-items:center;justify-content:center;gap:6px;margin:0;font-size:14.5px;font-weight:600;color:inherit;white-space:nowrap;line-height:1.25}
.stTabs button[data-baseweb="tab"] [data-testid="stIconMaterial"]{font-size:19px;color:inherit;opacity:.85}
.stTabs button[data-baseweb="tab"]:hover{border-color:color-mix(in srgb,var(--steady) 60%,var(--line));color:var(--ink)}
.stTabs button[data-baseweb="tab"][aria-selected="true"]{background:linear-gradient(160deg,color-mix(in srgb,var(--steady) 28%,var(--panel2)),color-mix(in srgb,var(--steady) 10%,var(--panel2)));border-color:var(--steady);color:var(--ink);box-shadow:0 6px 18px -8px color-mix(in srgb,var(--steady) 75%,transparent)}
.stTabs button[data-baseweb="tab"][aria-selected="true"] [data-testid="stIconMaterial"]{color:var(--steady);opacity:1}
.stTabs button[data-baseweb="tab"]:focus-visible{outline:2px solid var(--steady);outline-offset:2px}
@media (min-width:900px){.stTabs [data-baseweb="tab-list"]{position:sticky;top:0;z-index:20;background:color-mix(in srgb,var(--bg) 90%,transparent);backdrop-filter:blur(10px)}}
@media (max-width:640px){
.stTabs [data-baseweb="tab-list"]{display:grid !important;grid-template-columns:repeat(4,minmax(0,1fr));gap:6px;padding:4px 0 12px}
.stTabs button[data-baseweb="tab"]{min-height:60px;padding:7px 2px;border-radius:12px}
.stTabs button[data-baseweb="tab"] p{flex-direction:column;gap:4px;font-size:11px;font-weight:600;white-space:normal;text-align:center;line-height:1.3}
.stTabs button[data-baseweb="tab"] [data-testid="stIconMaterial"]{font-size:22px}
}
</style>"""


def _t(x, fmt="{:.2f}", unit=""):
    return "—" if x is None else fmt.format(x) + unit


_ARABIC = re.compile(r"[\u0600-\u06FF]")
# Any number, signed or not, with $ or a unit, that is not glued to a letter (so "M2" and "10س" stay whole).
_NUMS = re.compile(r"(?<![\w.$-])(\d{4}-\d{2}(?:-\d{2})?|[+\-−]?\$?\d[\d,]*(?:\.\d+)?(?:%|T|B|K)?)(?![\w.])")


def _isoc(text: str) -> str:
    """Escape text and keep every number (with its sign) in reading order inside Arabic sentences."""
    return _NUMS.sub(lambda m: f'<span class="num">{m.group(1)}</span>', escape(text))


def _kpis(items) -> str:
    return '<div class="rr-kpis">' + "".join(
        f'<div class="rr-kpi"><span>{escape(a)}</span><b class="{"" if _ARABIC.search(b) else "num"}" style="font-size:{17 if _ARABIC.search(b) else 20}px">{escape(b)}</b>'
        + (f'<small style="display:block;color:var(--muted);font-size:11.5px;margin-top:2px">{_isoc(c)}</small>' if c else "")
        + "</div>" for a, b, c in items) + "</div>"


def dial(d: dict) -> str:
    tone = d.get("tone")
    chip = f'<span class="rc-chip rc-{tone}">{escape(d["state"])}</span>' if tone else \
        f'<span class="rc-chip">{escape(d["state"])}</span>'
    meter = ""
    if d.get("score") is not None:
        pos = (d["score"] + 2) / 4 * 100
        meter = (f'<div class="rc-meter {"v" if d.get("valuation") else "m"}"><i style="inset-inline-start:{pos:.0f}%"></i></div>'
                 f'<div class="rc-ends"><span>{escape(d["ends"][0])}</span><span>{escape(d["ends"][1])}</span></div>')
    return (f'<div class="rc-dial"><div class="h"><b>{escape(d["title"])}</b>{chip}</div>{meter}'
            f'<small>{_isoc(d["detail"])}</small></div>')


def _tone_of(key) -> str:
    return {"tail": "good", "cheap": "good", "mixed": "mid", "mid": "mid", "head": "bad", "dear": "bad"}.get(key, "mid")


def compass_card(comp: dict) -> str:
    clk = comp["clock"]
    return _j(
        '<div class="rr rr-card"><h3>بوصلة الدورات</h3>',
        '<p class="cap">السيولة والسندات والاقتصاد والأسواق والذهب وموقع البيتكوين في دورته، في مكان واحد. '
        'هذه قراءة للبيئة فقط: دستورك (الجزء العاشر) يُبقي كل شراء وبيع على قواعده في تبويب «اليوم». ليست نصيحة مالية.</p>',
        '<div class="rc-head">',
        f'<div><span>الرياح الكلية للأصول عالية المخاطر</span><b class="rc-{_tone_of(comp["macro_key"])}" style="color:var(--tone)">{escape(comp["macro_ar"])}</b></div>',
        f'<div><span>تقييم البيتكوين التاريخي</span><b class="rc-{_tone_of(comp["value_key"])}" style="color:var(--tone)">{escape(comp["value_ar"])}</b></div>',
        f'<div><span>ساعة الاستثمار</span><b>{escape(clk["name"])}</b></div>',
        '</div>',
        f'<p class="rc-read">{_isoc(comp["read"])}</p>',
        '<h4>الرياح الكلية</h4><div class="rc-dials">', "".join(dial(d) for d in comp["macro_dials"]), "</div>",
        '<h4>موقع البيتكوين في دورته</h4><div class="rc-dials">', "".join(dial(d) for d in comp["value_dials"]), "</div>",
        "</div>",
    )


def strip(comp: dict) -> str:
    """One line on the today tab: the environment around the rules, and bond warnings if any."""
    bond = next((d for d in comp["macro_dials"] if d["key"] == "bonds"), None)
    bond_chip = ""
    if bond:
        bond_chip = (f'<span class="rc-chip rc-{bond["tone"]}">السندات {escape(bond["state"])}</span>' if bond.get("tone")
                     else f'<span class="rc-chip">السندات {escape(bond["state"])}</span>')
    alerts = ""
    if comp.get("bond_alerts"):
        alerts = ('<p style="color:var(--warn)">تنبيه من السندات (للمعلومة، لا يغيّر مبالغ دستورك): '
                  + "، ".join(_isoc(a) for a in comp["bond_alerts"]) + ".</p>")
    return _j(
        '<div class="rr rr-strip"><span>البيئة الآن:</span>',
        f'<span class="rc-chip rc-{_tone_of(comp["macro_key"])}">الرياح {escape(comp["macro_ar"])}</span>',
        f'<span class="rc-chip rc-{_tone_of(comp["value_key"])}">التقييم {escape(comp["value_ar"])}</span>',
        bond_chip,
        f'<span class="rc-chip">{escape(comp["clock"]["name"])}</span>',
        alerts,
        f'<p>{_isoc(comp["read"])} التفاصيل في تبويبي «الدورات» و«السندات».</p></div>',
    )


def clock_card(clk: dict, eco: dict) -> str:
    def q(key, name, best):
        now = clk.get("key") == key
        return (f'<div class="rc-q{" now" if now else ""}">{"<em>نحن هنا</em>" if now else ""}<b>{name}</b>'
                f'<span>الأفضل تاريخياً: {best}</span></div>')

    cf, infl, prev = eco.get("cfnai"), eco.get("infl_now"), eco.get("infl_6m")
    growth = "—" if not cf else ("فوق الاتجاه" if cf[1] > 0 else "تحت الاتجاه")
    trend = "—" if eco.get("infl_trend") is None else ("يرتفع" if eco["infl_trend"] > 0 else "يتراجع")
    return _j(
        '<div class="rr rr-card"><h3>ساعة الاستثمار: أين الاقتصاد الآن</h3>',
        '<p class="cap">نموذج ساعة الاستثمار من Merrill Lynch يقسم الدورة إلى أربع مراحل حسب اتجاه النمو مقارنة بالاتجاه العام واتجاه التضخم، '
        'ولكل مرحلة فئة أصول تفوقت فيها تاريخياً. النمو هنا من مؤشر شيكاغو للنشاط الوطني (فوق الصفر = فوق الاتجاه)، '
        'والتضخم من تغير مؤشر أسعار المستهلك السنوي خلال 6 أشهر.</p>',
        '<div class="rc-clock"><div></div><div class="ax">التضخم يتراجع</div><div class="ax">التضخم يرتفع</div>',
        '<div class="ax">النمو فوق الاتجاه</div>', q("recovery", "التعافي", "الأسهم"), q("overheat", "السخونة", "السلع"),
        '<div class="ax">النمو تحت الاتجاه</div>', q("reflation", "إعادة الإنعاش", "السندات"), q("stagflation", "الركود التضخمي", "النقد"),
        "</div>",
        f'<p class="rc-read">{_isoc(clk["text"])}</p>',
        _kpis([
            ("النمو (شيكاغو، متوسط 3 أشهر)", _t(cf and cf[1], "{:+.2f}"), (cf[0][:7] + " · " + growth) if cf else ""),
            ("التضخم السنوي", _t(infl, "{:.1f}", "%"), ((eco.get("infl_month") or "") + " · " + trend) if infl is not None else ""),
            (f"التضخم قبل {eco.get('infl_span') or 6} أشهر", _t(prev, "{:.1f}", "%"), ""),
        ]),
        '<p class="rc-note">البيتكوين يتحرك عادة كأصل عالي المخاطر، فهو أقرب إلى الأسهم في هذا النموذج. '
        'مؤشر ISM الصناعي الذي يتابعه كثيرون ليس متاحاً مجاناً عبر FRED، لذلك يُستخدم مؤشر شيكاغو بديلاً.</p></div>',
    )


def liquidity_card(liq: dict) -> str:
    net, g3, rrp, tga = liq.get("net_now"), liq.get("g3_now"), liq.get("rrp_now"), liq.get("tga_now")
    return _j(
        '<div class="rr rr-card"><h3>دورة السيولة (دورة المال)</h3>',
        '<p class="cap">صافي السيولة الأمريكية = أصول الاحتياطي الفيدرالي − حساب الخزانة العامة − الريبو العكسي. '
        'عندما تتوسع السيولة يتوفر مال أكثر للأصول عالية المخاطر، وأبحاث السيولة العالمية تجد أنها تسبق العملات المشفرة بأسابيع. '
        'ميزانيات الفيدرالي والمركزي الأوروبي وبنك اليابان محسوبة بالدولار.</p>',
        _kpis([
            ("السيولة الأمريكية الصافية", _t(net and net[1], "${:.2f}T"), (net[0] + " · 13 أسبوعاً " + _pct(liq.get("net_13w"))) if net else ""),
            ("ميزانيات 3 بنوك مركزية", _t(g3 and g3[1], "${:.2f}T"), (g3[0] + " · 3 أشهر " + _pct(liq.get("g3_3m"))) if g3 else ""),
            ("M2 الأمريكي (سنوياً)", _pct(liq.get("m2_yoy")), liq.get("m2_month") or ""),
            ("العملات المستقرة (30 يوماً)", _pct(liq.get("stables_30")), ""),
            ("الدولار (60 يوماً)", _pct(liq.get("dxy_60")), "دولار أقوى = سيولة عالمية أقل"),
            ("حساب الخزانة العامة", _t(tga and tga[1] / 1e3, "${:.0f}B"), tga[0] if tga else ""),
            ("الريبو العكسي", _t(rrp and rrp[1], "${:.1f}B"), rrp[0] if rrp else ""),
        ]),
        "</div>",
    )


def economy_card(eco: dict) -> str:
    cf, sahm, c3, c2 = eco.get("cfnai"), eco.get("sahm"), eco.get("t10y3m"), eco.get("t10y2y")
    flags = ""
    if eco.get("flags"):
        flags = '<div class="rc-flags">إنذارات ركود نشطة: ' + "، ".join(escape(f) for f in eco["flags"]) + "</div>"
    return _j(
        '<div class="rr rr-card"><h3>الدورة الاقتصادية</h3>',
        '<p class="cap">أهم مؤشرات الركود المجانية: نشاط شيكاغو (تحت −0.70 بعد توسع = احتمال ركود)، وقاعدة ساهم '
        '(0.50 أو أكثر = بداية ركود تاريخياً)، ومنحنى العائد 10 سنوات ناقص 3 أشهر الذي يستخدمه نموذج الفيدرالي في نيويورك، '
        'وطلبات إعانة البطالة الأسبوعية.</p>',
        flags,
        _kpis([
            ("نشاط شيكاغو (3 أشهر)", _t(cf and cf[1], "{:+.2f}"), cf[0][:7] if cf else ""),
            ("قاعدة ساهم", _t(sahm and sahm[1], "{:.2f}"), (sahm[0][:7] + " · الإنذار عند 0.50") if sahm else ""),
            ("منحنى 10 سنوات − 3 أشهر", _t(c3 and c3[1], "{:+.2f}", "%"), eco.get("curve_ar") or ""),
            ("منحنى 10 سنوات − سنتين", _t(c2 and c2[1], "{:+.2f}", "%"), c2[0] if c2 else ""),
            ("طلبات البطالة (متوسط 4 أسابيع)", _t(eco.get("claims_4w") and eco["claims_4w"] / 1000, "{:.0f}K"),
             ("فوق أدنى مستوى في عام " + _pct(eco.get("claims_rise"))) if eco.get("claims_rise") is not None else ""),
        ]),
        "</div>",
    )


def risk_card(rsk: dict) -> str:
    spx, vix, nfci, hy = rsk.get("spx"), rsk.get("vix"), rsk.get("nfci"), rsk.get("hy")
    return _j(
        '<div class="rr rr-card"><h3>شهية المخاطرة في الأسواق</h3>',
        '<p class="cap">البيتكوين يتأثر بمزاج الأسواق الكبرى: الأسهم فوق متوسط 200 جلسة وتقلب منخفض وظروف تمويل سهلة تعني إقبالاً على المخاطرة.</p>',
        _kpis([
            ("S&P 500", _t(spx and spx[1], "{:,.0f}"), ("عن متوسط 200 جلسة " + _pct(rsk.get("spx_dist"))) if spx else ""),
            ("مؤشر الخوف VIX", _t(vix and vix[1], "{:.1f}"), "فوق 28 = ذعر" if vix else ""),
            ("الظروف المالية (شيكاغو)", _t(nfci and nfci[1], "{:+.2f}"), "تحت الصفر = أسهل من المتوسط" if nfci else ""),
            ("فارق السندات عالية المخاطر", _t(hy and hy[1], "{:.2f}", "%"), "4.5% ضغط · 6% أزمة" if hy else ""),
        ]),
        "</div>",
    )


def gold_card(gld: dict) -> str:
    if gld.get("price") is None:
        return '<div class="rr rr-card"><h3>الذهب</h3><p class="cap">سعر الذهب غير متاح الآن.</p></div>'
    rec_day = gld.get("record_day") or ""
    real = gld.get("real10y")
    return _j(
        '<div class="rr rr-card"><h3>الذهب والبيتكوين</h3>',
        '<p class="cap">سعر الذهب من رمز PAX Gold المغطى بأونصة ذهب واحدة، وقد يختلف قليلاً عن السعر الفوري. '
        'نسبة البيتكوين إلى الذهب هي عدد أونصات الذهب التي يشتريها بيتكوين واحد: ارتفاعها يعني أن السوق يفضّل البيتكوين على الذهب. '
        'العائد الحقيقي لسندات 10 سنوات هو أهم محرك تاريخي للذهب: ارتفاعه يضغط عليه.</p>',
        _kpis([
            ("أونصة الذهب", _usd(gld["price"]), gld.get("date") or ""),
            ("عن أعلى إغلاق", _pct(gld.get("from_record")), (_usd(gld.get("record")) + " · " + rec_day) if gld.get("record") else ""),
            ("منذ بداية العام", _pct(gld.get("chg_ytd")), ""),
            ("30 يوماً", _pct(gld.get("chg30")), ""),
            ("الاتجاه", "—" if gld.get("above_ma") is None else ("فوق متوسط 200 يوم" if gld["above_ma"] else "تحت متوسط 200 يوم"),
             _usd(gld.get("ma200")) if gld.get("ma200") else ""),
            ("أونصات ذهب لكل بيتكوين", _t(gld.get("ratio_now"), "{:.1f}"), ("عن متوسط 200 يوم " + _pct(gld.get("ratio_vs_ma"))) if gld.get("ratio_vs_ma") is not None else ""),
            ("النسبة عن ذروتها", _pct(gld.get("ratio_from_peak")),
             (_t(gld.get("ratio_peak"), "{:.1f}") + " أونصة · " + (gld.get("ratio_peak_day") or "")) if gld.get("ratio_peak") else ""),
            ("العائد الحقيقي 10 سنوات", _t(real and real[1], "{:.2f}", "%"), real[0] if real else ""),
        ]),
        "</div>",
    )


def miners_card(mine: dict) -> str:
    rib = mine.get("ribbon") or {}
    if rib:
        if rib["capitulation"]:
            state = f"استسلام جارٍ منذ {rib['streak']} يوماً"
        else:
            state = "لا استسلام"
    else:
        state = "—"
    last = rib.get("last_signal")
    return _j(
        '<div class="rr rr-card"><h3>المعدّنون: الضغط وإشارات القاع</h3>',
        '<p class="cap">مضاعف Puell = إيرادات المعدّنين اليومية من المكافآت (متوسط 7 أيام) ÷ متوسطها في سنة. تحت 0.5 كان تاريخياً قرب القيعان. '
        'أشرطة معدل التجزئة: عندما ينزل متوسط 30 يوماً تحت متوسط 60 يوماً يكون المعدّنون في استسلام، '
        'وعودته فوقه مع صعود السعر هي «إشارة التعافي». هذه إشارات للمعلومة؛ القرار لقواعدك.</p>',
        _kpis([
            ("مضاعف Puell", _t(mine.get("puell"), "{:.2f}"), mine.get("puell_date") or ""),
            ("أشرطة معدل التجزئة", state, rib.get("date") or ""),
            ("آخر إشارة تعافٍ", last or "لا توجد في الفترة", ""),
            ("معدل التجزئة (30 يوماً)", _pct(rib.get("hash_30d")), "تغير متوسط 30 يوماً"),
        ]),
        "</div>",
    )


# ------------------------------------------------------------------ historical test
def _stat_line(s, label):
    if not s:
        return (label, "—", "")
    return (label, _pct(s["median"]), "إيجابي في %.0f%% من %d حالة" % (s["positive"], s["n"]))


def backtest_card(bt: dict | None) -> str:
    if not bt:
        return ('<div class="rr rr-card"><h3>الاختبار التاريخي لإشارة الدستور</h3>'
                '<p class="cap">التاريخ الكامل لم يُحمّل بعد. يظهر بعد التحديث التالي.</p></div>')
    s, base, worst = bt["summary"], bt["baseline"], bt["worst"]
    n_t, n_e = len(bt["tranches"]), len(bt["episodes"])
    eps = "".join(
        f'<tr><td>{_n(e["start"])}<small>حتى {_n(e["end"])}</small></td><td>{_n(e["count"])}</td>'
        f'<td>{_n(_usd(e["avg3"]))}</td><td>{_n(_usd(e["low"]))}</td>'
        f'<td>{_n(_pct(e["r365_avg3"], d=0)) if e["r365_avg3"] is not None else "لم تكتمل السنة"}</td>'
        f'<td>{_n(_pct(e["to_now_avg3"], d=0))}</td></tr>' for e in bt["episodes"])
    modern = bt["summary_modern"].get(365)
    return _j(
        '<div class="rr rr-card"><h3>الاختبار التاريخي لإشارة الدستور</h3>',
        f'<p class="cap">أعدنا تشغيل الشروط أ وب وج كما في دستورك على كل يوم من {_n(bt["first"])} إلى {_n(bt["last"])}: '
        'إشارة عند تحقق شرطين من ثلاثة، ودفعة جديدة كل 30 يوماً على الأقل ما دامت الإشارة قائمة. '
        f'مؤشر الخوف والطمع يبدأ في {_n(bt["fng_start"] or "2018-02-01")}، فقبله تلزم الإشارة الشرطين ب وج معاً.</p>',
        _kpis([
            ("دفعات في التاريخ", str(n_t), f"في {n_e} موجات هبوط"),
            _stat_line(s.get(365), "الوسيط بعد سنة من الدفعة"),
            _stat_line(base.get(365), "الوسيط بعد سنة من أي يوم"),
            _stat_line(s.get(180), "الوسيط بعد 6 أشهر من الدفعة"),
            ("أسوأ هبوط بعد الدفعة (الوسيط)", _pct(worst["median"]) if worst else "—",
             ("الأسوأ على الإطلاق " + _pct(worst["min"])) if worst else ""),
            _stat_line(modern, "منذ 2018 (الشروط الثلاثة)"),
        ]),
        '<h4>كل موجة هبوط</h4>',
        '<div style="overflow-x:auto"><table class="rr-t2"><thead><tr><th>الموجة</th><th>الدفعات</th><th>متوسط أول 3 دفعات</th>'
        '<th>أدنى سعر حتى سنة بعد آخر دفعة</th><th>بعد سنة من الثالثة</th><th>حتى اليوم</th></tr></thead>',
        f"<tbody>{eps}</tbody></table></div>",
        '<p class="rc-note">«أسوأ هبوط بعد الدفعة» هو أدنى سعر خلال السنة التالية مقارنة بسعر الدفعة: '
        'هكذا كان الصبر المطلوب تاريخياً. العينة صغيرة (بضع دورات فقط)، والماضي لا يضمن المستقبل، '
        'والأرقام قبل الضرائب والرسوم. هذا اختبار لقواعدك وليس نصيحة مالية.</p></div>',
    )


def tranche_table(bt: dict | None) -> str:
    if not bt:
        return ""
    cond = lambda t: "".join(x for x, on in (("أ", t["a"]), ("ب", t["b"]), ("ج", t["c"])) if on)  # noqa: E731
    rows = "".join(
        f'<tr><td>{_n(t["date"])}<small>موجة {_n(t["episode"])} · دفعة {_n(t["n"])}</small></td>'
        f'<td>{_n(_usd(t["price"]))}<small>{escape(cond(t))}</small></td>'
        f'<td>{_n(_pct(t["r90"], d=0)) if t["r90"] is not None else "—"}</td>'
        f'<td>{_n(_pct(t["r365"], d=0)) if t["r365"] is not None else "—"}</td>'
        f'<td class="{"bad" if (t["worst"] or 0) <= -30 else ""}">{_n(_pct(t["worst"], d=0)) if t["worst"] is not None else "—"}</td>'
        f'<td>{_n(_pct(t["to_now"], d=0))}</td></tr>' for t in reversed(bt["tranches"]))
    return _j('<div class="rr rr-card" style="padding-top:12px"><div style="overflow-x:auto"><table class="rr-t2"><thead><tr>',
              '<th>تاريخ الدفعة</th><th>السعر والشروط</th><th>3 أشهر</th><th>سنة</th><th>أسوأ هبوط خلال سنة</th><th>حتى اليوم</th>',
              f"</tr></thead><tbody>{rows}</tbody></table></div></div>")


CYCLE_SOURCES = (
    ("gold_hist", "تاريخ الذهب (PAXG)"), ("miners", "معدل التجزئة وإيرادات المعدّنين"), ("btc_long", "تاريخ البيتكوين منذ 2010"),
    ("fng_all", "تاريخ الخوف والطمع"), ("walcl", "أصول الاحتياطي الفيدرالي"), ("tga", "حساب الخزانة العامة"),
    ("rrp", "الريبو العكسي"), ("ecb", "أصول المركزي الأوروبي"), ("boj", "أصول بنك اليابان"), ("eurusd", "اليورو مقابل الدولار"),
    ("usdjpy", "الدولار مقابل الين"), ("m2", "المعروض النقدي M2"), ("cfnai", "نشاط شيكاغو الوطني"), ("sahm", "قاعدة ساهم"),
    ("t10y3m", "منحنى 10 سنوات − 3 أشهر"), ("t10y2y", "منحنى 10 سنوات − سنتين"), ("claims", "طلبات إعانة البطالة"),
    ("vix", "مؤشر VIX"), ("spx", "S&P 500"), ("nfci", "الظروف المالية"), ("cu_au", "النحاس ÷ الذهب"),
    ("alts", "أسعار ETH وSOL وLINK اليومية"), ("curve", "منحنى عوائد الخزانة"), ("move", "تقلب السندات MOVE"),
    ("credit", "السندات الخطرة ÷ الحكومية"), ("hy", "فارق السندات عالية المخاطر"), ("ig", "فارق الشركات الجيدة"),
    ("tp", "علاوة المدة"), ("real_hist", "العائد الحقيقي منذ 2015"), ("opps", "فحص الفرص الجديدة (DefiLlama وCoinGecko)"),
)


def cycle_sources(data: dict) -> str:
    status_ar = {"live": "مباشر", "cached": "مخزّن", "unavailable": "غير متاح"}
    rows = []
    for key, label in CYCLE_SOURCES:
        f = data.get(key)
        status = f.status if f else "unavailable"
        last = "—"
        if f is not None and f.payload:
            try:
                series = (f.payload.get("eth") or f.payload.get("10 YR")) if isinstance(f.payload, dict) else f.payload
                last = str(series[-1][0])[:10]
            except (TypeError, KeyError, IndexError, AttributeError):
                last = "—"
        rows.append(f'<tr><td>{escape(label)}</td><td><span class="en" style="font-size:12.5px">{escape(f.source if f else "—")}</span></td>'
                    f'<td>{_n(last)}</td><td><span class="rr-badge {status}">{status_ar.get(status, status)}</span></td></tr>')
    return _j('<div class="rr rr-card"><h3>مصادر تبويب الدورات</h3>',
              '<p class="cap">بيانات شهرية وأسبوعية تتأخر بطبيعتها: نشاط شيكاغو وM2 وبنك اليابان شهرية، وأصول الفيدرالي والمركزي الأوروبي أسبوعية. '
              'لكل مصدر من FRED بديل رسمي (الخزانة الأمريكية، الفيدرالي في نيويورك، فيدرالي شيكاغو، مكتب العمل) يُستخدم تلقائياً إذا تعذر الوصول إلى FRED. '
              'إن بقي مصدر «غير متاح»، فالسبب في «سجل أخطاء المصادر» أسفل الصفحة.</p>',
              '<div style="overflow-x:auto"><table class="rr-t2"><thead><tr><th>البيانات</th><th>المصدر</th><th>آخر قراءة</th><th>الحالة</th></tr></thead>',
              f'<tbody>{"".join(rows)}</tbody></table></div></div>')
'''

# ======================================================================
# radar/bonds.py
# ======================================================================
_SOURCES['bonds'] = r'''"""The bond market: the price of money and an early read on stress.

Readings: 3-month, 2-, 10- and 30-year Treasury yields and how fast they move; the real 10-year
yield; the inflation the bond market prices in (10-year breakeven = nominal minus real); the curve
and its regime (bull/bear steepener/flattener); credit stress (high-yield spread from FRED when
reachable, otherwise high-yield bond fund ÷ Treasury fund); bond volatility (MOVE); term premium.

The dial scores -2..+2 as a tailwind for risk assets. Alerts are warnings only: the constitution's
amounts and dates do not change. Thresholds are shared with the Strategy Lab's bond rules, so a
warning in the app means the same thing as in the test.
"""
from __future__ import annotations

from .config import Y10_STRESS
from .cycles import MISSING, _At, _detail, _dial, _series, pct, score, shift
from .feed import _payload

REAL_JUMP_BP = 50       # real 10-year up this much in ~3 months
CREDIT_DROP_PCT = -4.0  # high-yield fund ÷ Treasury fund down this much in ~1 month
HY_STRESS = 6.0         # high-yield spread, %
HY_JUMP_BP = 150        # high-yield spread up this much in ~3 months
MOVE_PANIC = 140        # bond volatility

REGIMES = {
    "bull_steep": ("انحدار مع هبوط العوائد", "العوائد القصيرة تهبط أسرع: السوق يتوقع خفض الفائدة. يحدث عادة في بداية التيسير أو مع مخاوف التباطؤ."),
    "bear_steep": ("انحدار مع صعود العوائد", "العوائد الطويلة ترتفع أسرع: قلق من التضخم أو العجز الحكومي يرفع علاوة المدة، وهذا يضغط على الأصول عالية المخاطر."),
    "bull_flat": ("تسطح مع هبوط العوائد", "العوائد الطويلة تهبط أسرع: بحث عن الأمان ومخاوف على النمو."),
    "bear_flat": ("تسطح مع صعود العوائد", "العوائد القصيرة ترتفع أسرع: بنك مركزي يشدد السياسة النقدية."),
    "calm": ("هادئ", "العوائد تحركت أقل من 0.10 نقطة في 3 أشهر: لا رسالة قوية من السندات."),
}


def _chg_bp(series, days):
    if not series:
        return None
    then = _At(series)(shift(series[-1][0], -days))
    return None if then is None else (series[-1][1] - then) * 100


def _curve(data: dict) -> dict:
    payload = _payload(data, "curve") or {}
    out = {}
    for key, name in (("y3m", "3 MO"), ("y2", "2 YR"), ("y10", "10 YR"), ("y30", "30 YR")):
        rows = payload.get(name) if isinstance(payload, dict) else None
        out[key] = [(str(d)[:10], float(v)) for d, v in rows or [] if v is not None]
    if not out["y10"]:
        out["y10"] = _series(data, "us10y")
    return out


def regime(d2_bp, d10_bp) -> str | None:
    if d2_bp is None or d10_bp is None:
        return None
    if abs(d2_bp) < 10 and abs(d10_bp) < 10:
        return "calm"
    bear = (d2_bp + d10_bp) / 2 > 0
    steep = d10_bp - d2_bp > 0
    return ("bear" if bear else "bull") + ("_steep" if steep else "_flat")


def analyse(data: dict) -> dict:
    c = _curve(data)
    now = {k: (v[-1] if v else None) for k, v in c.items()}
    chg1m = {k: _chg_bp(v, 30) for k, v in c.items()}
    chg3m = {k: _chg_bp(v, 91) for k, v in c.items()}

    real = _series(data, "real10y")
    real_now = real[-1] if real else None
    real_3m = _chg_bp(real, 91)

    # 10-year breakeven inflation, day by day where both yields exist
    be = []
    if c["y10"] and real:
        at_real = _At(real)
        for d, v in c["y10"]:
            r = at_real(d)
            if r is not None and d >= real[0][0]:
                be.append((d, round(v - r, 3)))
    be_now = be[-1] if be else None
    be_3m = _chg_bp(be, 91)

    s2s10 = (now["y10"][1] - now["y2"][1]) if now["y10"] and now["y2"] else None
    s3m10 = (now["y10"][1] - now["y3m"][1]) if now["y10"] and now["y3m"] else None
    reg = regime(chg3m["y2"], chg3m["y10"])

    hy = _series(data, "hy")
    hy_now = hy[-1] if hy else None
    hy_3m = _chg_bp(hy, 91)
    ig = _series(data, "ig")
    ig_now = ig[-1] if ig else None
    credit = _series(data, "credit")
    credit_1m = pct(credit[-1][1], _At(credit)(shift(credit[-1][0], -30))) if credit else None
    credit_3m = pct(credit[-1][1], _At(credit)(shift(credit[-1][0], -91))) if credit else None
    move = _series(data, "move")
    move_now = move[-1] if move else None
    tp = _series(data, "tp")
    tp_now = tp[-1] if tp else None
    tp_3m = _chg_bp(tp, 91)

    # ---- dial
    if hy_now is not None:
        credit_s = min(score(hy_now[1], (3, 4.5, 6), (1, 0, -1, -2)),
                       score(hy_3m, (-50, 50, HY_JUMP_BP), (1, 0, -1, -2)) if hy_3m is not None else 1)
    else:
        credit_s = score(credit_3m, (-4, -1.5, 1.5, 4), (-2, -1, 0, 1, 2))
    parts = [(score(real_3m, (-40, -10, 10, 40), (2, 1, 0, -1, -2)), 2),
             (credit_s, 2),
             (score(move_now and move_now[1], (80, 110, MOVE_PANIC), (1, 0, -1, -2)), 1)]
    have = sum(x is not None for x, _ in parts)
    s = None
    if have >= 2:
        from .cycles import wavg
        s = wavg(parts)
        if now["y10"] and now["y10"][1] >= Y10_STRESS:
            s = min(s, -1.5)                       # the constitution's 10-year stress line
    state = MISSING if s is None else ("تيسير" if s >= 0.75 else "تشديد" if s <= -0.75 else "محايدة")
    bits = []
    if real_3m is not None:
        bits.append("العائد الحقيقي %+.0f نقطة أساس في 3 أشهر" % real_3m)
    if hy_now is not None:
        bits.append("فارق السندات الخطرة %.2f%%" % hy_now[1])
    elif credit_3m is not None:
        bits.append("السندات الخطرة مقابل الحكومية %+.1f%% في 3 أشهر" % credit_3m)
    if move_now is not None:
        bits.append("تقلب السندات %.0f" % move_now[1])

    # ---- alerts (warnings only)
    alerts = []
    if now["y10"] and now["y10"][1] >= Y10_STRESS:
        alerts.append("عائد 10 سنوات %.2f%%، فوق حد الضغط في دستورك (%.2f%%)" % (now["y10"][1], Y10_STRESS))
    if hy_now is not None and (hy_now[1] >= HY_STRESS or (hy_3m or 0) >= HY_JUMP_BP):
        alerts.append("فارق السندات عالية المخاطر %.2f%% (%+.0f نقطة أساس في 3 أشهر): الائتمان يضيق" % (hy_now[1], hy_3m or 0))
    elif credit_1m is not None and credit_1m <= CREDIT_DROP_PCT:
        alerts.append("السندات عالية المخاطر هبطت %.1f%% مقابل الحكومية في شهر: الائتمان يضيق" % credit_1m)
    if move_now is not None and move_now[1] >= MOVE_PANIC:
        alerts.append("تقلب السندات (MOVE) %.0f، في منطقة الذعر" % move_now[1])
    if real_3m is not None and real_3m >= REAL_JUMP_BP:
        alerts.append("العائد الحقيقي قفز %+.0f نقطة أساس في 3 أشهر" % real_3m)

    return {
        "dial": _dial("bonds", "سوق السندات", s, state, _detail(bits, have, 3), ("تشديد", "تيسير")),
        "now": now, "chg1m": chg1m, "chg3m": chg3m, "curve": c,
        "real": real_now, "real_3m": real_3m, "real_series": real,
        "be": be_now, "be_3m": be_3m, "be_series": be,
        "s2s10": s2s10, "s3m10": s3m10, "regime": reg,
        "regime_ar": REGIMES[reg] if reg else None,
        "hy": hy_now, "hy_3m": hy_3m, "ig": ig_now, "credit_1m": credit_1m, "credit_3m": credit_3m,
        "move": move_now, "tp": tp_now, "tp_3m": tp_3m, "alerts": alerts,
    }


# ------------------------------------------------------------------ for the Strategy Lab
def stress_flags(days: list[str], real_rows: list, credit_rows: list, move_rows: list) -> tuple[list[bool], str | None]:
    """For each day: was bond stress on, with the same thresholds as the alerts? Also the first day the
    rule can be judged (three months after all three inputs exist); before it every flag is False."""
    real = [(str(d)[:10], float(v)) for d, v in real_rows or []]
    credit = [(str(d)[:10], float(v)) for d, v in credit_rows or []]
    move = [(str(d)[:10], float(v)) for d, v in move_rows or []]
    if not (real and credit and move):
        return [False] * len(days), None
    first = shift(max(real[0][0], credit[0][0], move[0][0]), 91)
    at_r, at_c, at_m = _At(real), _At(credit), _At(move)
    out = []
    for d in days:
        if d < first:
            out.append(False)
            continue
        r_now, r_then = at_r(d), at_r(shift(d, -91))
        c_now, c_then = at_c(d), at_c(shift(d, -30))
        m_now = at_m(d)
        jump = r_now is not None and r_then is not None and (r_now - r_then) * 100 >= REAL_JUMP_BP
        crack = c_now is not None and bool(c_then) and (c_now / c_then - 1) * 100 <= CREDIT_DROP_PCT
        panic = m_now is not None and m_now >= MOVE_PANIC
        out.append(jump or crack or panic)
    return out, first


def real_change_bp(days: list[str], real_rows: list) -> list[float | None]:
    """Change of the real 10-year yield over the previous ~3 months, in basis points, for each day."""
    real = [(str(d)[:10], float(v)) for d, v in real_rows or []]
    if not real:
        return [None] * len(days)
    at = _At(real)
    out = []
    for d in days:
        now, then = at(d), at(shift(d, -91))
        out.append(None if now is None or then is None or d < shift(real[0][0], 91) else (now - then) * 100)
    return out
'''

# ======================================================================
# radar/lab.py
# ======================================================================
_SOURCES['lab'] = r'''"""Strategy Lab: well-known, rule-based ways to invest, replayed on bitcoin's daily history.

Every strategy gets the same money: the constitution's monthly amount arrives on the first day of
each month. Money a strategy does not spend waits as cash at 0% interest (conservative). Every buy
or sell pays FEE. Nothing looks ahead: each decision uses only closes up to that day.

Two kinds of return, because money arrives over time:
- money-weighted (IRR): what the money you put in earned per year; the fair way to compare plans;
- time-weighted: how one dollar left in the strategy grew; used for volatility, drawdown and Sharpe.

These are historical tests of rules, not forecasts and not advice.
"""
from __future__ import annotations

import math
from statistics import pstdev

from .cycles import GAP_DAYS, conditions, shift

FEE = 0.0025          # 0.25% per trade, a typical retail exchange fee
MONTHLY = 175.0       # the constitution's monthly amount
PERIODS = (("2015-01-01", "منذ 2015"), ("2018-02-01", "منذ 2018"), ("2021-01-01", "منذ 2021"))

STRATEGIES = {
    "dca": ("شراء شهري ثابت", "يشتري المبلغ الشهري كاملاً في أول كل شهر مهما كان السعر."),
    "constitution": ("روح دستورك", "80% من المبلغ يُشترى شهرياً، و20% تُدّخر وتُصرف على 3 دفعات حين تتحقق إشارة الاستسلام "
                                    "(شرطان من أ وب وج، وبين الدفعات 30 يوماً)."),
    "mvrv": ("شراء حسب التقييم", "يضاعف الشراء حين MVRV تحت 1، ويخففه فوق 2.5، ويتوقف فوق 3.5 ويدّخر المال."),
    "trend": ("فلتر الاتجاه (10 أشهر)", "قاعدة Faber: نهاية كل شهر، إن كان السعر فوق متوسط آخر 10 إغلاقات شهرية "
                                       "يبقى مستثمراً بالكامل، وإلا يبيع كل شيء وينتظر نقداً."),
    "voltarget": ("استهداف التقلب", "يحدد حجم المركز ليبقى تقلب الحساب قرب 60% سنوياً: مركز أصغر حين يشتد التقلب، "
                                    "ويعيد الموازنة أسبوعياً."),
    "takeprofit": ("شراء شهري + جني أرباح القمم", "يشتري شهرياً ما دام MVRV تحت 3، ويبيع 25% عند أول بلوغ لـ 3 ثم 3.5 ثم 4 "
                                                 "في كل دورة، ويعيد شراء ذلك النقد على 6 أشهر حين ينزل MVRV تحت 1."),
    "bondbrake": ("دستورك + فرامل السندات", "مثل «روح دستورك»، لكن الدفعة المشروطة تنتظر ما دام في السندات ضغط: قفزة العائد "
                                            "الحقيقي 0.50 نقطة في 3 أشهر، أو هبوط السندات الخطرة 4% مقابل الحكومية في شهر، أو MOVE فوق 140."),
    "realtilt": ("شراء حسب العائد الحقيقي", "يشتري 1.5 ضعف المبلغ حين ينخفض العائد الحقيقي لعشر سنوات 0.25 نقطة أو أكثر في 3 أشهر، "
                                            "ونصفه حين يرتفع بالقدر نفسه، ويدّخر الباقي."),
}
BOND_KEYS = ("bondbrake", "realtilt")
# each bond rule against the strategy it changes
BOND_BASE = {"bondbrake": "constitution", "realtilt": "dca"}


class Account:
    def __init__(self):
        self.cash = 0.0
        self.units = 0.0
        self.trades = 0

    def buy(self, usd: float, price: float) -> None:
        usd = min(usd, self.cash)
        if usd < 1:
            return
        self.cash -= usd
        self.units += usd * (1 - FEE) / price
        self.trades += 1

    def sell(self, units: float, price: float) -> None:
        units = min(units, self.units)
        if units * price < 1:
            return
        self.units -= units
        self.cash += units * price * (1 - FEE)
        self.trades += 1

    def value(self, price: float) -> float:
        return self.cash + self.units * price


# ------------------------------------------------------------------ strategies
def _dca():
    def step(acct, i, ctx):
        if ctx["new_month"][i]:
            acct.buy(acct.cash, ctx["close"][i])
    return step


def _mvrv():
    def step(acct, i, ctx):
        if not ctx["new_month"][i]:
            return
        mv = ctx["mvrv"][i]
        if mv is None:
            mult = 1.0
        elif mv < 1:
            mult = 2.0
        elif mv < 1.5:
            mult = 1.25
        elif mv < 2.5:
            mult = 1.0
        elif mv < 3.5:
            mult = 0.5
        else:
            mult = 0.0
        acct.buy(MONTHLY * mult, ctx["close"][i])
    return step


def _constitution(brake: bool = False):
    state = {"last": None, "n": 0, "last_signal": None}

    def step(acct, i, ctx):
        price, day = ctx["close"][i], ctx["day"][i]
        reserve_before = acct.cash
        if ctx["new_month"][i]:
            acct.buy(MONTHLY * 0.8, price)
        if ctx["signal"][i]:
            if state["last_signal"] is None or day > shift(state["last_signal"], 180):
                state["n"] = 0                      # a new bear market: three fresh tranches
            state["last_signal"] = day
            if brake and ctx["bond_stress"][i]:
                return                              # the tranche waits for calmer bonds
            if state["n"] < 3 and (state["last"] is None or day >= shift(state["last"], GAP_DAYS)):
                share = 1 / (3 - state["n"])         # 1/3, then 1/2, then all of the reserve
                acct.buy(min(acct.cash, reserve_before) * share, price)
                state["n"] += 1
                state["last"] = day
    return step


def _trend():
    state = {"on": False}

    def step(acct, i, ctx):
        if not ctx["new_month"][i]:
            return
        sma = ctx["sma10m"][i]
        price = ctx["close"][i]
        state["on"] = sma is None or ctx["prev_month_close"][i] > sma
        if state["on"]:
            acct.buy(acct.cash, price)
        else:
            acct.sell(acct.units, price)
    return step


def _voltarget(target: float = 0.60):
    def step(acct, i, ctx):
        if not (ctx["new_month"][i] or ctx["weekly"][i]):
            return
        vol = ctx["vol30"][i]
        want = 1.0 if not vol else min(1.0, target / vol)
        price = ctx["close"][i]
        total = acct.value(price)
        if total <= 0:
            return
        gap = want * total - acct.units * price
        if abs(gap) / total < 0.10 and not ctx["new_month"][i]:
            return
        if gap > 0:
            acct.buy(gap, price)
        else:
            acct.sell(-gap / price, price)
    return step


def _takeprofit():
    state = {"armed": [3.0, 3.5, 4.0]}

    def step(acct, i, ctx):
        mv, price = ctx["mvrv"][i], ctx["close"][i]
        if mv is not None:
            if mv < 1.5:
                state["armed"] = [3.0, 3.5, 4.0]
            while state["armed"] and mv >= state["armed"][0]:
                state["armed"].pop(0)
                acct.sell(acct.units * 0.25, price)
        if ctx["new_month"][i]:
            if mv is not None and mv < 1:
                acct.buy(MONTHLY + max(0.0, acct.cash - MONTHLY) / 6, price)
            elif mv is None or mv < 3:
                acct.buy(MONTHLY, price)
    return step


def _realtilt():
    def step(acct, i, ctx):
        if not ctx["new_month"][i]:
            return
        chg = ctx["real_chg"][i]
        mult = 1.0 if chg is None else (1.5 if chg <= -25 else 0.5 if chg >= 25 else 1.0)
        acct.buy(MONTHLY * mult, ctx["close"][i])
    return step


BUILDERS = {"dca": _dca, "constitution": _constitution, "mvrv": _mvrv, "trend": _trend,
            "voltarget": _voltarget, "takeprofit": _takeprofit,
            "bondbrake": lambda: _constitution(brake=True), "realtilt": _realtilt}


# ------------------------------------------------------------------ context and metrics
def _context(rows: list[tuple], fng: dict[str, float], start: str, bond_inputs: dict | None = None) -> dict | None:
    """Per-day inputs for all strategies, computed once on the full history, then cut at start."""
    if len(rows) < 400:
        return None
    days = [r[0] for r in rows]
    closes = [r[1] for r in rows]
    conds = conditions(rows, fng)
    signal = [a + b + c >= 2 for a, b, c, _ in conds]
    # month-end closes and the 10-month average known at the start of each month
    month_end: dict[str, float] = {}
    for d, c in zip(days, closes):
        month_end[d[:7]] = c
    months = sorted(month_end)
    sma_at, prev_close_at = {}, {}
    for k in range(1, len(months)):
        prior = [month_end[m] for m in months[max(0, k - 10):k]]
        prev_close_at[months[k]] = month_end[months[k - 1]]
        sma_at[months[k]] = sum(prior) / len(prior) if len(prior) == 10 else None
    # 30-day realised volatility, annualised
    rets = [0.0] + [math.log(closes[i] / closes[i - 1]) for i in range(1, len(closes))]
    vol30 = [None] * len(closes)
    for i in range(31, len(closes)):
        vol30[i] = pstdev(rets[i - 29:i + 1]) * math.sqrt(365)
    first = next((i for i, d in enumerate(days) if d >= start), None)
    if first is None or len(days) - first < 180:
        return None
    ctx = {"day": days[first:], "close": closes[first:], "mvrv": [r[2] for r in rows][first:],
           "signal": signal[first:], "vol30": vol30[first:]}
    n = len(ctx["day"])
    ctx["new_month"] = [k == 0 or ctx["day"][k][:7] != ctx["day"][k - 1][:7] for k in range(n)]
    ctx["weekly"] = [k % 7 == 0 for k in range(n)]
    ctx["sma10m"] = [sma_at.get(d[:7]) for d in ctx["day"]]
    ctx["prev_month_close"] = [prev_close_at.get(d[:7], c) for d, c in zip(ctx["day"], ctx["close"])]
    from . import bonds
    b = bond_inputs or {}
    ctx["bond_stress"], ctx["bond_first"] = bonds.stress_flags(ctx["day"], b.get("real"), b.get("credit"), b.get("move"))
    ctx["real_chg"] = bonds.real_change_bp(ctx["day"], b.get("real"))
    real = b.get("real") or []
    ctx["real_first"] = shift(str(real[0][0])[:10], 91) if real else None
    return ctx


def xirr(flows: list[tuple[str, float]]) -> float | None:
    """Annual money-weighted return for dated cash flows (negative = money in)."""
    if not flows or all(f >= 0 for _, f in flows) or all(f <= 0 for _, f in flows):
        return None
    from datetime import date as _d
    t0 = _d.fromisoformat(flows[0][0])
    pts = [((_d.fromisoformat(d) - t0).days / 365.0, f) for d, f in flows]

    def npv(rate):
        return sum(f / (1 + rate) ** t for t, f in pts)

    lo, hi = -0.99, 10.0
    f_lo, f_hi = npv(lo), npv(hi)
    if f_lo * f_hi > 0:
        return None
    for _ in range(100):
        mid = (lo + hi) / 2
        f_mid = npv(mid)
        if f_lo * f_mid <= 0:
            hi, f_hi = mid, f_mid
        else:
            lo, f_lo = mid, f_mid
    return (lo + hi) / 2 * 100


def run(key: str, ctx: dict) -> dict:
    acct = Account()
    step = BUILDERS[key]()
    values, index, exposure = [], [], []
    flows = []
    level = 1.0
    prev_value = None
    for i, day in enumerate(ctx["day"]):
        price = ctx["close"][i]
        deposit = MONTHLY if ctx["new_month"][i] else 0.0
        if deposit:
            acct.cash += deposit
            flows.append((day, -deposit))
        step(acct, i, ctx)
        v = acct.value(price)
        if prev_value and prev_value > 0:
            level *= (v - deposit) / prev_value
        index.append(level)
        values.append(v)
        exposure.append(acct.units * price / v if v > 0 else 0.0)
        prev_value = v
    flows.append((ctx["day"][-1], values[-1]))
    daily = [index[k] / index[k - 1] - 1 for k in range(1, len(index)) if index[k - 1] > 0]
    years = max(len(index) / 365.0, 1e-9)
    peak, mdd = 0.0, 0.0
    for x in index:
        peak = max(peak, x)
        mdd = min(mdd, x / peak - 1)
    worst12 = min((index[k] / index[k - 365] - 1 for k in range(365, len(index))), default=None)
    vol = pstdev(daily) * math.sqrt(365) if len(daily) > 2 else None
    mean = sum(daily) / len(daily) * 365 if daily else None
    contributed = -sum(f for _, f in flows[:-1])
    return {
        "key": key, "name": STRATEGIES[key][0], "rule": STRATEGIES[key][1],
        "contributed": contributed, "final": values[-1], "multiple": values[-1] / contributed if contributed else None,
        "irr": xirr(flows), "twr_cagr": (index[-1] ** (1 / years) - 1) * 100 if index[-1] > 0 else None,
        "vol": None if vol is None else vol * 100, "sharpe": None if not vol else mean / vol,
        "max_dd": mdd * 100, "worst_12m": None if worst12 is None else worst12 * 100,
        "exposure": sum(exposure) / len(exposure) * 100, "cash_end": acct.cash, "trades": acct.trades,
        "index": [(ctx["day"][k], index[k]) for k in range(0, len(index), 3)] + [(ctx["day"][-1], index[-1])],
    }


def _bond_ready(key: str, ctx: dict) -> bool:
    """A bond rule is judged only where its inputs cover the period (within four months of its start)."""
    first = ctx["bond_first"] if key == "bondbrake" else ctx["real_first"]
    return first is not None and first <= shift(ctx["day"][0], 120)


def compare(results: list[dict]) -> list[dict]:
    by_key = {r["key"]: r for r in results}
    out = []
    for key, base in BOND_BASE.items():
        a, b = by_key.get(key), by_key.get(base)
        if not a or not b or a["irr"] is None or b["irr"] is None:
            continue
        out.append({"key": key, "name": a["name"], "base": b["name"], "d_irr": a["irr"] - b["irr"],
                    "d_dd": a["max_dd"] - b["max_dd"], "d_final": a["final"] - b["final"],
                    "d_sharpe": None if a["sharpe"] is None or b["sharpe"] is None else a["sharpe"] - b["sharpe"]})
    return out


def lab(long_rows: list, fng_rows: list, bond_inputs: dict | None = None) -> dict | None:
    rows = [(str(r[0])[:10], float(r[1]), None if r[2] is None else float(r[2]))
            for r in long_rows or [] if r and r[1]]
    rows.sort()
    fng = {str(d)[:10]: float(v) for d, v in fng_rows or []}
    out = {}
    for start, label in PERIODS:
        ctx = _context(rows, fng, start, bond_inputs)
        if ctx is None:
            continue
        keys = [k for k in STRATEGIES if k not in BOND_KEYS or _bond_ready(k, ctx)]
        results = [run(k, ctx) for k in keys]
        stress_days = sum(ctx["bond_stress"])
        out[start] = {"label": label, "start": ctx["day"][0], "end": ctx["day"][-1], "results": results,
                      "compare": compare(results), "stress_share": stress_days / len(ctx["day"]) * 100,
                      "bonds_missing": [STRATEGIES[k][0] for k in BOND_KEYS if k not in keys]}
    return out or None
'''

# ======================================================================
# radar/risk.py
# ======================================================================
_SOURCES['risk'] = r'''"""Portfolio risk: how much the portfolio moves, how the coins move together, and what a bad month could cost.

Uses daily closes for BTC (Coin Metrics) and ETH, SOL, LINK (Coin Metrics). Weights come from the
saved portfolio; without one, from the constitution's target weights. The high-risk sleeve has no
fixed coin, so it is left out of the model and named as left out.
These are historical measures, not forecasts.
"""
from __future__ import annotations

import math
from statistics import mean, pstdev

from .v51 import PLAN

MODELLED = ("btc", "eth", "link", "sol")
NAMES = {"btc": "BTC", "eth": "ETH", "link": "LINK", "sol": "SOL"}


def _aligned(series: dict[str, list], days: int = 730) -> tuple[list[str], dict[str, list[float]]]:
    maps = {k: {d: float(v) for d, v in rows} for k, rows in series.items() if rows}
    if not maps:
        return [], {}
    common = sorted(set.intersection(*(set(m) for m in maps.values())))[-(days + 1):]
    return common, {k: [m[d] for d in common] for k, m in maps.items()}


def _returns(prices: list[float]) -> list[float]:
    return [prices[i] / prices[i - 1] - 1 for i in range(1, len(prices))]


def _cov(a: list[float], b: list[float]) -> float:
    ma, mb = mean(a), mean(b)
    return sum((x - ma) * (y - mb) for x, y in zip(a, b)) / len(a)


def weights_from(holdings: list[dict] | None) -> tuple[dict[str, float], str, float | None]:
    """Weights over the modelled coins, where they came from, and the share of the portfolio left out."""
    hold = {h["key"]: (h.get("value") or 0) + (h.get("cash") or 0) for h in holdings or []}
    total = sum(hold.values())
    modelled = sum(hold.get(k, 0) for k in MODELLED)
    if modelled > 0:
        return ({k: hold.get(k, 0) / modelled for k in MODELLED}, "portfolio",
                (1 - modelled / total) * 100 if total else 0.0)
    t = PLAN["targets"]
    base = sum(t[k] for k in MODELLED)
    return {k: t[k] / base for k in MODELLED}, "targets", t["hr"] / sum(t.values()) * 100


def analyse(btc: list, alts: dict | None, weights: dict[str, float], value_usd: float | None = None,
            usdnok: float | None = None) -> dict | None:
    series = {"btc": btc}
    for k in ("eth", "link", "sol"):
        if alts and alts.get(k):
            series[k] = alts[k]
    days, px = _aligned(series)
    if len(days) < 120:
        return None
    keys = [k for k in MODELLED if k in px]
    w_raw = {k: weights.get(k, 0) for k in keys}
    w_sum = sum(w_raw.values()) or 1
    w = {k: v / w_sum for k, v in w_raw.items()}
    rets = {k: _returns(px[k]) for k in keys}
    last = {k: r[-365:] for k, r in rets.items()}

    assets = []
    for k in keys:
        r1 = last[k]
        p = px[k][-366:]
        peak, mdd = p[0], 0.0
        for x in p:
            peak = max(peak, x)
            mdd = min(mdd, x / peak - 1)
        beta = _cov(r1, last["btc"]) / _cov(last["btc"], last["btc"]) if "btc" in last else None
        assets.append({"key": k, "name": NAMES[k], "weight": w[k] * 100,
                       "vol_1y": pstdev(r1) * math.sqrt(365) * 100,
                       "vol_30d": pstdev(rets[k][-30:]) * math.sqrt(365) * 100,
                       "max_dd_1y": mdd * 100, "beta": beta,
                       "chg_1y": (px[k][-1] / px[k][-366] - 1) * 100 if len(px[k]) > 366 else None})

    corr = {}
    for a in keys:
        for b in keys:
            sa, sb = pstdev(last[a]), pstdev(last[b])
            corr[(a, b)] = _cov(last[a], last[b]) / (sa * sb) if sa and sb else None

    port = [sum(w[k] * rets[k][i] for k in keys) for i in range(len(rets["btc"]))]
    p1 = port[-365:]
    vol_p = pstdev(p1) * math.sqrt(365)
    cov = {(a, b): _cov(last[a], last[b]) for a in keys for b in keys}
    var_p = sum(w[a] * w[b] * cov[(a, b)] for a in keys for b in keys)
    contrib = {a: (w[a] * sum(w[b] * cov[(a, b)] for b in keys) / var_p * 100) if var_p else None for a in keys}
    for row in assets:
        row["risk_share"] = contrib[row["key"]]

    # 30-day results of the same weights over the whole window (overlapping windows)
    level = [1.0]
    for r in port:
        level.append(level[-1] * (1 + r))
    r30 = [(level[i] / level[i - 30] - 1, days[i]) for i in range(30, len(level))]
    ordered = sorted(x for x, _ in r30)
    n5 = max(1, int(len(ordered) * 0.05))
    var95 = -ordered[n5 - 1] * 100 if ordered else None
    cvar95 = -mean(ordered[:n5]) * 100 if ordered else None
    worst, worst_day = min(r30) if r30 else (None, None)

    betas = {a["key"]: a["beta"] for a in assets}
    stress = []
    for shock in (-20, -40, -60):
        move = sum(w[k] * max(-95.0, (betas.get(k) or 1) * shock) for k in keys)
        stress.append({"btc": shock, "portfolio": move})

    def money(pct):
        if value_usd is None or pct is None:
            return None, None
        usd = value_usd * pct / 100
        return usd, (usd * usdnok if usdnok else None)

    return {
        "days": len(days), "from": days[0], "to": days[-1], "assets": assets, "corr": corr, "keys": keys,
        "vol": vol_p * 100, "var95": var95, "cvar95": cvar95,
        "worst30": None if worst is None else worst * 100, "worst30_end": worst_day,
        "stress": [dict(s, usd=money(s["portfolio"])[0], nok=money(s["portfolio"])[1]) for s in stress],
        "var95_money": money(-var95 if var95 is not None else None),
        "value_usd": value_usd, "usdnok": usdnok,
    }


def position_size(account: float, risk_pct: float, entry: float, stop: float) -> dict | None:
    """The fixed-fraction rule: size a trade so hitting the stop loses risk_pct of the account."""
    if not account or not entry or not stop or stop >= entry or risk_pct <= 0:
        return None
    risk_usd = account * risk_pct / 100
    per_unit = entry - stop
    units = risk_usd / per_unit
    size = units * entry
    return {"risk_usd": risk_usd, "units": units, "size_usd": size, "size_pct": size / account * 100,
            "stop_pct": per_unit / entry * 100, "target_2r": entry + 2 * per_unit,
            "capped": size > account}
'''

# ======================================================================
# radar/ui_lab.py
# ======================================================================
_SOURCES['ui_lab'] = r'''"""HTML for the Strategy Lab tab and the portfolio-risk card. One HTML string per block, no blank lines."""
from __future__ import annotations

from html import escape

from .ui_cycles import _isoc, _kpis, _t
from .ui_v51 import _j, _n, _pct, _usd

CSS = """<style>
.lb-grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(260px,1fr));gap:10px;margin-top:12px}
.lb-s{background:var(--panel2);border:1px solid var(--line);border-radius:14px;padding:14px;display:grid;gap:8px;align-content:start}
.lb-s.top{border-color:color-mix(in srgb,var(--go) 60%,var(--line))}
.lb-s .h{display:flex;justify-content:space-between;align-items:center;gap:8px}
.lb-s .h b{font-size:16px}
.lb-s p{margin:0;color:var(--muted);font-size:12.5px;line-height:1.6}
.lb-big{font-size:26px;font-weight:800;line-height:1.1}
.lb-big small{font-size:12.5px;color:var(--muted);font-weight:500;margin-inline-start:6px}
.lb-row{display:flex;flex-wrap:wrap;gap:6px}
.lb-row>span{background:var(--panel);border:1px solid var(--line);border-radius:999px;padding:3px 9px;font-size:12.5px;color:var(--ink)}
.lb-badges{display:flex;gap:6px;flex-wrap:wrap}
.lb-badge{font-size:11.5px;font-weight:700;border-radius:999px;padding:2px 9px;background:color-mix(in srgb,var(--go) 20%,transparent);color:var(--go)}
.lb-badge.dd{background:color-mix(in srgb,var(--steady) 20%,transparent);color:var(--steady)}
.lb-ev{margin:14px 0 0;padding:0;list-style:none;display:grid;gap:8px}
.lb-ev li{background:var(--panel2);border:1px solid var(--line);border-radius:12px;padding:10px 12px;font-size:13.5px;line-height:1.7}
.lb-ev b{color:var(--accent)}
.rk-corr td,.rk-corr th{text-align:center !important}
</style>"""


def lab_intro() -> str:
    return _j(
        '<div class="rr rr-card"><h3>مختبر الاستراتيجيات</h3>',
        '<p class="cap">ست طرق معروفة للاستثمار وقاعدتان من سوق السندات، أعدنا تشغيلها على تاريخ البيتكوين اليومي. كل طريقة تتلقى المال نفسه: '
        '175$ في أول كل شهر (مبلغك الشهري)، والمال الذي لا تصرفه يبقى نقداً بلا فائدة، وكل عملية شراء أو بيع تدفع رسوماً 0.25%. '
        'لا تنظر أي قاعدة إلى المستقبل: كل قرار يستخدم الأسعار حتى يومه فقط.</p>',
        '<ul class="lb-ev">',
        '<li><b>عائد المال سنوياً</b> هو المقياس العادل حين يدخل المال شهرياً: كم ربح كل دولار وضعته في السنة، مع احتساب موعد دخوله.</li>',
        '<li><b>أسوأ هبوط</b> هو أكبر انخفاض من قمة إلى قاع مرّ به الحساب. القاعدة التي لا تستطيع الالتزام بها في هبوط كهذا لا تنفعك مهما كان عائدها.</li>',
        '<li><b>شارب</b> = العائد مقسوماً على التقلب (بلا فائدة خالية من المخاطر). أعلى = عائد أكثر لكل وحدة مخاطرة.</li>',
        "</ul></div>",
    )


def _strategy(r: dict, best_irr: bool, best_dd: bool) -> str:
    badges = ""
    if best_irr or best_dd:
        badges = '<div class="lb-badges">' + ('<span class="lb-badge">أعلى عائد على المال</span>' if best_irr else "") + \
                 ('<span class="lb-badge dd">أقل هبوط</span>' if best_dd else "") + "</div>"
    irr = _pct(r["irr"]) if r["irr"] is not None else "—"
    chips = [
        f'المال ×{r["multiple"]:.1f}' if r["multiple"] else "—",
        "أسوأ هبوط " + _pct(r["max_dd"], d=0),
        "شارب " + _t(r["sharpe"], "{:.2f}"),
        "التقلب " + _pct(r["vol"], signed=False, d=0),
        "مستثمر " + _pct(r["exposure"], signed=False, d=0) + " من الوقت",
        f'{r["trades"]} عملية',
    ]
    if r.get("worst_12m") is not None:
        chips.append("أسوأ 12 شهراً " + _pct(r["worst_12m"], d=0))
    return _j(
        f'<div class="lb-s{" top" if best_irr else ""}"><div class="h"><b>{escape(r["name"])}</b></div>', badges,
        f'<div class="lb-big num">{irr}<small>سنوياً على المال</small></div>',
        f'<p>{_isoc(r["rule"])}</p>',
        f'<p>دخل {_n(_usd(r["contributed"]))} وأصبح {_n(_usd(r["final"]))}'
        + (f'، منها {_n(_usd(r["cash_end"]))} نقداً' if r["cash_end"] >= 1 else "") + "</p>",
        '<div class="lb-row">' + "".join(f"<span>{_isoc(c)}</span>" for c in chips) + "</div></div>",
    )


def lab_results(period: dict | None) -> str:
    if not period:
        return ('<div class="rr rr-card"><h3>النتائج</h3><p class="cap">تاريخ البيتكوين الكامل لم يُحمّل بعد. '
                'يظهر بعد التحديث التالي.</p></div>')
    res = period["results"]
    irr_best = max((r for r in res if r["irr"] is not None), key=lambda r: r["irr"], default=None)
    dd_best = max(res, key=lambda r: r["max_dd"])
    ordered = sorted(res, key=lambda r: -(r["irr"] if r["irr"] is not None else -1e9))
    cards = "".join(_strategy(r, r is irr_best, r is dd_best) for r in ordered)
    return _j(
        f'<div class="rr rr-card"><h3>النتائج {escape(period["label"])}</h3>',
        f'<p class="cap">من {_n(period["start"])} إلى {_n(period["end"])}، مرتبة حسب العائد على المال. '
        'النتائج قبل الضرائب، وفترة واحدة من التاريخ قد لا تتكرر. هذه مقارنة لقواعد وليست نصيحة مالية.</p>',
        f'<div class="lb-grid">{cards}</div></div>',
    )


def evidence() -> str:
    return _j(
        '<div class="rr rr-card"><h3>ما تقوله الأبحاث عن هذه القواعد</h3><ul class="lb-ev">',
        '<li><b>الشراء الشهري مقابل المبلغ الواحد:</b> أبحاث Vanguard على الأسهم والسندات وجدت أن استثمار المبلغ كله فوراً تفوّق '
        'على تقسيطه في نحو ثلثي الفترات، لأن المال يبقى في السوق وقتاً أطول. التقسيط يقلل الندم والهبوط، لا العائد المتوقع. '
        'دخلك الشهري لا يتوفر دفعة واحدة، لذلك الشراء الشهري هنا هو الطريقة الطبيعية لا تنازلاً.</li>',
        '<li><b>فلتر الاتجاه:</b> قاعدة متوسط 10 أشهر (أو 200 يوم) التي نشرها Mebane Faber هدفها الأساسي تقليل الهبوط الكبير '
        'وليس التفوق على السوق، ومن عيوبها البيع والشراء المتكرر حين يتذبذب السعر حول المتوسط.</li>',
        '<li><b>استهداف التقلب:</b> دراسة Moreira وMuir (Journal of Finance) وجدت أن تقليل المخاطرة حين يرتفع التقلب رفع العائد '
        'المعدّل بالمخاطر في أصول كثيرة، ودراسات لاحقة وجدت أن الفائدة تختلف حسب الفترة لكن تقليل الخسائر الحادة أثبت.</li>',
        '<li><b>التقييم على السلسلة (MVRV):</b> تاريخياً كانت القيعان تحت 1 والقمم فوق 3، لكن القمم صارت أدنى في كل دورة، '
        'فقواعد البيع عند حدود ثابتة قد لا تُفعَّل في الدورة التالية.</li>',
        "</ul></div>",
    )


# ------------------------------------------------------------------ portfolio risk
def _share(x):
    if x is None:
        return "—"
    x = round(x)
    return f"{x:.0f}%" if x else "0%"


def risk_card(rk: dict | None, source: str, left_out: float | None) -> str:
    if not rk:
        return ('<div class="rr rr-card"><h3>مخاطر المحفظة</h3><p class="cap">أسعار ETH وSOL وLINK اليومية لم تُحمّل بعد. '
                'تظهر بعد التحديث التالي.</p></div>')
    basis = "أوزان محفظتك المحفوظة" if source == "portfolio" else "الأوزان المستهدفة في دستورك (لا توجد محفظة محفوظة)"
    vm = rk.get("var95_money") or (None, None)
    var_note = ""
    if vm[0] is not None:
        var_note = _usd(abs(vm[0])) + ((" · " + f"{abs(vm[1]):,.0f} kr") if vm[1] is not None else "")
    rows = "".join(
        f'<tr><td>{escape(a["name"])}</td><td>{_n(_pct(a["weight"], signed=False, d=0))}</td>'
        f'<td>{_n(_pct(a["vol_1y"], signed=False, d=0))}</td><td>{_n(_pct(a["vol_30d"], signed=False, d=0))}</td>'
        f'<td>{_n(_t(a["beta"], "{:.2f}"))}</td><td>{_n(_share(a["risk_share"]))}</td>'
        f'<td>{_n(_pct(a["max_dd_1y"], d=0))}</td></tr>' for a in rk["assets"])
    keys = rk["keys"]
    names = {"btc": "BTC", "eth": "ETH", "link": "LINK", "sol": "SOL"}
    corr = "".join(
        "<tr><th>" + names[a] + "</th>" + "".join(
            f'<td>{_n(_t(rk["corr"][(a, b)], "{:.2f}"))}</td>' for b in keys) + "</tr>" for a in keys)
    def stress_row(s):
        usd = _n(_usd(abs(s["usd"]))) if s["usd"] is not None else "—"
        nok = _n("{:,.0f} kr".format(abs(s["nok"]))) if s["nok"] is not None else "—"
        return (f'<tr><td>{_n(_pct(s["btc"], d=0))}</td><td>{_n(_pct(s["portfolio"], d=0))}</td>'
                f"<td>{usd}</td><td>{nok}</td></tr>")

    stress = "".join(stress_row(s) for s in rk["stress"])
    excluded = ""
    if left_out:
        excluded = f'الحصة عالية المخاطر ({left_out:.0f}%) خارج النموذج لأن عملتها غير محددة. '
    return _j(
        '<div class="rr rr-card"><h3>مخاطر المحفظة</h3>',
        f'<p class="cap">محسوبة على {_isoc(basis)} من أسعار يومية ({_n(rk["from"])} إلى {_n(rk["to"])}). {excluded}'
        'هذه قياسات تاريخية لما قد يحدث، لا توقعات.</p>',
        _kpis([
            ("تقلب المحفظة السنوي", _pct(rk["vol"], signed=False, d=0), "كم تتحرك عادة في سنة"),
            ("خسارة شهر سيئ (95%)", _pct(-rk["var95"], d=0) if rk["var95"] is not None else "—",
             (var_note + " · شهر من كل 20 كان أسوأ") if var_note else "شهر من كل 20 كان أسوأ"),
            ("متوسط أسوأ 5% من الأشهر", _pct(-rk["cvar95"], d=0) if rk["cvar95"] is not None else "—", ""),
            ("أسوأ 30 يوماً في الفترة", _pct(rk["worst30"], d=0) if rk["worst30"] is not None else "—",
             ("انتهت " + rk["worst30_end"]) if rk.get("worst30_end") else ""),
        ]),
        '<h4>كل عملة</h4><div style="overflow-x:auto"><table class="rr-t2"><thead><tr><th>العملة</th><th>الوزن</th>'
        '<th>تقلب سنة</th><th>تقلب 30 يوماً</th><th>بيتا لـ BTC</th><th>حصتها من المخاطر</th><th>أسوأ هبوط في سنة</th></tr></thead>',
        f"<tbody>{rows}</tbody></table></div>",
        '<p class="rc-note">«حصتها من المخاطر» تبيّن كم تساهم كل عملة في تقلب المحفظة كلها: عملة بوزن 10% قد تحمل 15% من المخاطر '
        'إذا كانت أكثر تقلباً. «بيتا» = كم تتحرك العملة عادة إذا تحرك البيتكوين 1%.</p>',
        '<h4>كيف تتحرك العملات معاً (الارتباط خلال سنة)</h4>',
        '<div style="overflow-x:auto"><table class="rr-t2 rk-corr"><thead><tr><th></th>'
        + "".join(f"<th>{names[k]}</th>" for k in keys) + f"</tr></thead><tbody>{corr}</tbody></table></div>",
        '<p class="rc-note">1.00 = تتحرك معاً تماماً. ارتباط فوق 0.8 يعني أن التنويع بين هذه العملات يحمي قليلاً في الهبوط.</p>',
        '<h4>اختبار الضغط: إذا هبط البيتكوين</h4>',
        '<div style="overflow-x:auto"><table class="rr-t2"><thead><tr><th>هبوط BTC</th><th>المحفظة تقريباً</th>'
        f'<th>بالدولار</th><th>بالكرونة</th></tr></thead><tbody>{stress}</tbody></table></div>',
        '<p class="rc-note">كل عملة تُحرَّك ببيتاها التاريخي. في الذعر الحقيقي يرتفع الارتباط وتكون الخسارة غالباً أكبر.</p></div>',
    )


def sizing_result(ps: dict | None) -> str:
    if not ps:
        return ('<div class="rr rr-card" style="padding-top:12px"><p class="cap">أدخل سعر وقف تحت سعر الدخول لحساب حجم المركز.</p></div>')
    warn = ""
    if ps["capped"]:
        warn = '<div class="rc-flags">الحجم المحسوب أكبر من حسابك: الوقف قريب جداً من الدخول، والصفقة تحتاج رافعة مالية.</div>'
    return _j(
        '<div class="rr rr-card" style="padding-top:12px">', warn,
        _kpis([
            ("المبلغ المعرّض للخسارة", _usd(ps["risk_usd"]), "إذا ضُرب الوقف"),
            ("حجم المركز", _usd(ps["size_usd"]), _pct(ps["size_pct"], signed=False, d=0) + " من الحساب"),
            ("الكمية", f'{ps["units"]:.6f}', ""),
            ("المسافة إلى الوقف", _pct(-ps["stop_pct"], d=1), ""),
            ("هدف 2R", _usd(ps["target_2r"]), "ربح يساوي ضعف المخاطرة"),
        ]),
        '<p class="rc-note">قاعدة الكسر الثابت: حجم الصفقة يُحسب من الوقف، لا العكس. الرسوم والانزلاق السعري ليست ضمن الحساب. '
        'هذه آلة حاسبة، وليست توصية بالدخول في أي صفقة.</p></div>',
    )
'''

# ======================================================================
# radar/ui_bonds.py
# ======================================================================
_SOURCES['ui_bonds'] = r'''"""HTML for the bond-market card, the bond alerts and the lab's verdict on bond rules."""
from __future__ import annotations

from html import escape

from .ui_cycles import _isoc, _kpis, _t, dial
from .ui_v51 import _j, _n, _pct


def _bp(x):
    return "—" if x is None else f"{x:+.0f} نقطة أساس"


def _y(pair):
    return _t(pair and pair[1], "{:.2f}", "%")


def bond_card(b: dict) -> str:
    now, c3, c1 = b["now"], b["chg3m"], b["chg1m"]
    reg = b.get("regime_ar")
    credit_value, credit_note = "—", ""
    if b.get("hy"):
        credit_value = _t(b["hy"][1], "{:.2f}", "%")
        credit_note = "فارق السندات عالية المخاطر · 3 أشهر " + _bp(b.get("hy_3m"))
    elif b.get("credit_3m") is not None:
        credit_value = _pct(b["credit_3m"])
        credit_note = "صندوق السندات الخطرة مقابل الحكومية، 3 أشهر (بديل الفارق)"
    move = b.get("move")
    move_note = ""
    if move:
        v = move[1]
        move_note = "هادئ" if v < 80 else "طبيعي" if v < 110 else "مرتفع" if v < 140 else "ذعر"
    alerts = ""
    if b.get("alerts"):
        alerts = '<div class="rc-flags">تنبيهات السندات: ' + "، ".join(_isoc(a) for a in b["alerts"]) + "</div>"
    return _j(
        '<div class="rr rr-card"><h3>سوق السندات</h3>',
        '<p class="cap">السندات تحدد سعر المال. العائد الحقيقي (بعد التضخم) يحدد جاذبية أصل لا يدفع فائدة مثل البيتكوين، '
        'وفوارق الائتمان وتقلب السندات تُظهر الضغط غالباً قبل أن تراه الأسهم والعملات المشفرة. '
        'العلاقة مع البيتكوين ليست ثابتة: انقلبت من عكسية قوية في 2022 إلى موجبة في 2026، فهذه قراءة للظروف لا أداة توقيت.</p>',
        alerts,
        f'<div class="rc-dials" style="margin-top:12px">{dial(b["dial"])}</div>',
        (f'<p class="rc-read"><b>شكل المنحنى في 3 أشهر: {escape(reg[0])}.</b> {_isoc(reg[1])}</p>' if reg else ""),
        _kpis([
            ("عائد سنتين", _y(now.get("y2")), "3 أشهر " + _bp(c3.get("y2"))),
            ("عائد 10 سنوات", _y(now.get("y10")), "3 أشهر " + _bp(c3.get("y10")) + " · شهر " + _bp(c1.get("y10"))),
            ("عائد 30 سنة", _y(now.get("y30")), "3 أشهر " + _bp(c3.get("y30"))),
            ("العائد الحقيقي 10 سنوات", _y(b.get("real")), "3 أشهر " + _bp(b.get("real_3m"))),
            ("التضخم الذي يسعّره السوق (10 سنوات)", _y(b.get("be")), "3 أشهر " + _bp(b.get("be_3m"))),
            ("منحنى 10 سنوات − سنتين", _t(b.get("s2s10"), "{:+.2f}", "%"), "موجب = طبيعي، سالب = منعكس"),
            ("منحنى 10 سنوات − 3 أشهر", _t(b.get("s3m10"), "{:+.2f}", "%"), ""),
            ("الائتمان", credit_value, credit_note),
            ("فارق الشركات الجيدة", _y(b.get("ig")), "Investment grade" if b.get("ig") else ""),
            ("تقلب السندات MOVE", _t(move and move[1], "{:.0f}"), move_note + (" · 140 = ذعر" if move else "")),
            ("علاوة المدة 10 سنوات", _y(b.get("tp")), ("3 أشهر " + _bp(b.get("tp_3m"))) if b.get("tp") else ""),
        ]),
        '<p class="rc-note">التضخم الذي يسعّره السوق = عائد 10 سنوات العادي ناقص الحقيقي. علاوة المدة = العائد الإضافي الذي '
        'يطلبه المستثمرون مقابل الإقراض لمدة طويلة. فارق الشركات الجيدة وعلاوة المدة من FRED فقط، فقد يظهران «—» إذا تعذر الوصول إليه.</p>',
        "</div>",
    )


def lab_verdict(period: dict | None) -> str:
    if not period:
        return ""
    rows = period.get("compare") or []
    missing = period.get("bonds_missing") or []
    if not rows and not missing:
        return ""
    lines = []
    for c in rows:
        better = c["d_irr"] > 0.05
        worse = c["d_irr"] < -0.05
        word = "رفعت" if better else "خفّضت" if worse else "لم تغيّر تقريباً"
        dd_word = "أصغر" if c["d_dd"] > 0.5 else "أكبر" if c["d_dd"] < -0.5 else "مشابه"
        lines.append(
            f'<li><b>{escape(c["name"])}</b> مقابل «{escape(c["base"])}»: قاعدة السندات {word} العائد السنوي على المال '
            f'({_n(_pct(c["d_irr"], d=2))} نقطة)، وأسوأ هبوط {dd_word} ({_n(_pct(c["d_dd"], d=1))} نقطة)'
            + (f'، وشارب {_n(_t(c["d_sharpe"], "{:+.2f}"))}' if c["d_sharpe"] is not None else "") + ".</li>")
    if missing:
        lines.append("<li>لم تُختبر في هذه الفترة لأن بيانات السندات لا تغطي بدايتها: " + "، ".join(escape(m) for m in missing) + ".</li>")
    share = period.get("stress_share")
    note = (f'كان في السندات ضغط في {_n(_pct(share, signed=False, d=0))} من أيام الفترة. '
            if share is not None and any(c["key"] == "bondbrake" for c in rows) else "")
    return _j(
        '<div class="rr rr-card"><h3>هل تساعد قواعد السندات؟</h3>',
        f'<p class="cap">{note}هذه مقارنة تاريخية لفترة واحدة. أضف قاعدة إلى دستورك فقط إن تحسّنت النتيجة في أكثر من فترة '
        'ولسبب تفهمه، لا لأن رقماً واحداً ارتفع.</p>',
        f'<ul class="lb-ev">{"".join(lines)}</ul></div>',
    )
'''

# ======================================================================
# radar/scenarios.py
# ======================================================================
_SOURCES['scenarios'] = r'''"""Scenarios for the next 3 months, 1 year or 3 years, built only from Bitcoin's own history.

Context only, like the Cycles and Bonds tabs: nothing here changes a rule, an amount or a date in the Today tab.

Method (conditional, volatility-normalised block bootstrap on historical analogs)
1. State of the market each day since 2010:
   valuation  log(MVRV)                                  (Coin Metrics)
   trend      log(close / 200-day average)
   volatility log(30-day realised volatility, annualised)
   cycle      position in the halving cycle (sine and cosine of the share of ~4 years elapsed);
              used for the 1- and 3-year horizons, where the halving cycle dominates.
   Each is standardised (z-score) with the history known on that day.
2. Analogs: the 80 past days whose state is closest to today's, at least 5 days apart, from 2012 on, and only
   days whose whole horizon is already known. A Gaussian kernel gives closer days more weight.
3. Volatility normalisation: each analog's later returns are multiplied by (today's 1-year volatility ÷ its
   1-year volatility then), clipped to 0.4-1.5. Bitcoin's swings, up and down, have shrunk as it grew; this puts
   old cycles on today's scale (filtered historical simulation) instead of replaying 2013-sized moves.
4. Monte Carlo: paths made of 10-day blocks; block j is the j-th ten days after an analog drawn by weight.
   Blocks keep the shape of real markets (crash, rebound, drift); mixing analogs gives more paths than analogs.
5. Scenarios on the result at the horizon (3 months ±15%; 1 year -33% / +50%; 3 years halving / doubling).
   Probabilities are shares of paths. Touch probabilities use each path's daily closes.
6. Validation: every 30 days since 2014 the same method runs with only the data known that day and is compared
   with what happened: band coverage, and a Brier score against the unconditional distribution (every past
   result, equally weighted and normalised the same way). For 3 years this rests on very few cycles; the tab
   says how many independent results there are.

Seeds come from the date of the last daily close, so the picture holds for the day and changes with new data.
"""
from __future__ import annotations

from datetime import date, timedelta

import numpy as np

BLOCK = 10
K_ANALOGS = 80
MIN_GAP = 5
START = "2012-01-01"          # analogs from here on: before 2012 the market was too thin to compare
EVAL_START = "2014-01-01"
MIN_CANDIDATES = 365
CHUNK = 2500
VAL_PATHS = 600
EVAL_STEPS = {90: 30, 365: 30, 1095: 60}
SCALE_CLIP = (0.4, 1.5)
HALVINGS = ("2009-01-03", "2012-11-28", "2016-07-09", "2020-05-11", "2024-04-20")
CYCLE_DAYS = 1458
QUANTS = (10, 25, 50, 75, 90)

# days, paths, sampling step for touch/fan (days), bucket edges as simple returns, labels
HORIZONS = {
    1095: {"days": 1095, "paths": 10_000, "step": 7, "edges": (-0.5, 1.0), "label": "3 سنوات", "after": "بعد 3 سنوات",
           "within": "خلال 3 سنوات", "cycle": True,
           "bucket": ("انخفاض إلى النصف أو أسوأ", "بين النصف والضعف", "تضاعف أو أكثر")},
    365: {"days": 365, "paths": 10_000, "step": 7, "edges": (-1 / 3, 0.5), "label": "سنة", "after": "بعد سنة",
          "within": "خلال سنة", "cycle": True,
          "bucket": ("هبوط الثلث أو أكثر", "بين −33% و+50%", "صعود 50% أو أكثر")},
    90: {"days": 90, "paths": 20_000, "step": 1, "edges": (-0.15, 0.15), "label": "3 أشهر", "after": "بعد 90 يوماً",
         "within": "خلال 90 يوماً", "cycle": False,
         "bucket": ("هبوط 15% أو أكثر", "بين −15% و+15%", "صعود 15% أو أكثر")},
}
SCEN = (("bear", "الهابط", "#FF5A5F"), ("base", "الأساسي", "#4DA3FF"), ("bull", "الصاعد", "#2BD67B"))


# ------------------------------------------------------------------ inputs
def _clean(long_rows) -> tuple[list[str], np.ndarray, np.ndarray]:
    days, close, mvrv = [], [], []
    for row in long_rows or []:
        try:
            d, c = str(row[0])[:10], float(row[1])
        except (TypeError, ValueError, IndexError):
            continue
        if c <= 0 or (days and d <= days[-1]):
            continue
        m = row[2] if len(row) > 2 else None
        try:
            m = float(m) if m is not None else np.nan
        except (TypeError, ValueError):
            m = np.nan
        days.append(d)
        close.append(c)
        mvrv.append(m if m and m > 0 else np.nan)
    return days, np.asarray(close, dtype=float), np.asarray(mvrv, dtype=float)


def _rolling_vol(ret: np.ndarray, window: int) -> np.ndarray:
    n = len(ret)
    out = np.full(n, np.nan)
    if n > window:
        win = np.lib.stride_tricks.sliding_window_view(ret[1:], window)
        out[window:] = win.std(axis=1, ddof=1) * np.sqrt(365)
    return out


def _cycle_phase(days: list[str]) -> np.ndarray:
    ords = np.array([date.fromisoformat(d).toordinal() for d in days])
    hv = np.array([date.fromisoformat(h).toordinal() for h in HALVINGS])
    last = hv[np.searchsorted(hv, ords, side="right") - 1]
    return ((ords - last) / CYCLE_DAYS) % 1.0


def features(close: np.ndarray, mvrv: np.ndarray, days: list[str] | None = None):
    """Daily log returns (ret[i] = log c[i]/c[i-1], ret[0] = 0), the state matrix (n x 5, NaN until known)
    and the 1-year volatility used to normalise returns."""
    n = len(close)
    lc = np.log(close)
    ret = np.zeros(n)
    ret[1:] = np.diff(lc)
    f = np.full((n, 5), np.nan)
    with np.errstate(invalid="ignore", divide="ignore"):
        f[:, 0] = np.log(mvrv)
    if n >= 200:
        cs = np.concatenate([[0.0], np.cumsum(close)])
        f[199:, 1] = lc[199:] - np.log((cs[200:] - cs[:-200]) / 200)
    f[:, 2] = np.log(np.maximum(_rolling_vol(ret, 30), 1e-6))
    if days is not None:
        ph = _cycle_phase(days)
        f[:, 3], f[:, 4] = np.sin(2 * np.pi * ph), np.cos(2 * np.pi * ph)
    else:
        f[:, 3:] = 0.0
    return ret, f, _rolling_vol(ret, 365)


def _weights(cycle: bool) -> np.ndarray:
    return np.array([1.0, 1.0, 1.0] + ([np.sqrt(0.5)] * 2 if cycle else [0.0, 0.0]))


def _neighbors(f, cand, x, mu, sd, fw):
    """The K nearest candidate days (at least MIN_GAP apart) and their kernel weights."""
    z = (f[cand] - mu) / sd * fw
    d = np.sqrt(((z - (x - mu) / sd * fw) ** 2).sum(axis=1))
    order = np.argsort(d, kind="stable")
    chosen, taken = [], np.zeros(len(f) + MIN_GAP + 1, dtype=bool)
    for o in order:
        t = cand[o]
        if taken[max(0, t - MIN_GAP + 1):t + MIN_GAP].any():
            continue
        chosen.append(o)
        taken[t] = True
        if len(chosen) == K_ANALOGS:
            break
    sel = np.asarray(chosen)
    dist = d[sel]
    h = max(float(np.median(dist)), 1e-6)
    w = np.exp(-0.5 * (dist / h) ** 2)
    return cand[sel], w / w.sum(), dist


def _scale(vol1y: np.ndarray, now_i: int, idx: np.ndarray) -> np.ndarray:
    """Today's 1-year volatility over the analog's, clipped; 1 where either is unknown."""
    v_now, v_then = vol1y[now_i], vol1y[idx]
    s = np.where(np.isfinite(v_then) & (v_then > 0) & np.isfinite(v_now), v_now / np.where(v_then > 0, v_then, 1), 1.0)
    return np.clip(s, *SCALE_CLIP)


def _sample(ret, starts, w, scale, n_paths, nb, H, rng) -> np.ndarray:
    """Block bootstrap: n_paths x H daily returns; block j of a path is days 10j+1..10j+10 after a start day drawn
    by weight, multiplied by that day's volatility scale."""
    pick = rng.choice(len(starts), size=(n_paths, nb), p=w)
    pos = (starts[pick][:, :, None] + (1 + BLOCK * np.arange(nb))[None, :, None] + np.arange(BLOCK)[None, None, :])
    r = ret[pos] * scale[pick][:, :, None]
    return r.reshape(n_paths, nb * BLOCK)[:, :H]


def _wquant(values: np.ndarray, weights: np.ndarray, qs) -> np.ndarray:
    order = np.argsort(values)
    v, w = values[order], weights[order]
    c = (np.cumsum(w) - 0.5 * w) / w.sum()
    return np.interp(np.asarray(qs) / 100.0, c, v)


def _buckets(r: np.ndarray, edges) -> np.ndarray:
    """0 bear, 1 base, 2 bull for log returns at the horizon."""
    out = np.ones(len(r), dtype=int)
    out[r <= np.log1p(edges[0])] = 0
    out[r >= np.log1p(edges[1])] = 2
    return out


def _shift(day: str, n: int) -> str:
    return (date.fromisoformat(day) + timedelta(days=n)).isoformat()


def _setup(days, close, mvrv, horizon):
    """Shared by the run and the validation: returns, states, which days are usable, and the forward length."""
    hz = HORIZONS[horizon]
    ret, f, vol1y = features(close, mvrv, days)
    ok = np.isfinite(f[:, :3]).all(axis=1) & np.isfinite(vol1y)
    nb = -(-hz["days"] // BLOCK)
    return hz, ret, f, vol1y, ok, nb * BLOCK, nb


# ------------------------------------------------------------------ the engine
def run(long_rows, horizon: int = 90) -> dict | None:
    """Everything that does not depend on today's live price (cached until new daily data arrives)."""
    if horizon not in HORIZONS:
        raise ValueError(horizon)
    days, close, mvrv = _clean(long_rows)
    n = len(days)
    if n < 600:
        return None
    hz, ret, f, vol1y, ok, length, nb = _setup(days, close, mvrv, horizon)
    H = hz["days"]
    if not ok.any():
        return None
    last = int(np.flatnonzero(ok)[-1])
    start = next((i for i, d in enumerate(days) if d >= START), n)
    cand = np.flatnonzero(ok[:max(0, n - length)])
    cand = cand[cand >= start]
    if len(cand) < MIN_CANDIDATES:
        return None
    fw = _weights(hz["cycle"])
    hist = ok[start:last + 1]
    fh = f[start:last + 1][hist]
    mu, sd = fh.mean(axis=0), np.maximum(fh.std(axis=0), 1e-9)
    idx, w, dist = _neighbors(f, cand, f[last], mu, sd, fw)
    scale = _scale(vol1y, last, idx)
    fwd = (ret[idx[:, None] + np.arange(1, H + 1)[None, :]] * scale[:, None]).astype(np.float32)

    step = hz["step"]
    cols = np.arange(step - 1, H, step)
    if cols[-1] != H - 1:
        cols = np.append(cols, H - 1)
    edges = np.concatenate([[0], cols + 1])
    rng = np.random.default_rng(int(days[-1].replace("-", "")) + horizon)
    P = hz["paths"]
    end = np.empty(P, dtype=np.float32)
    s_cum = np.empty((P, len(cols)), dtype=np.float32)
    s_min = np.empty((P, len(cols)), dtype=np.float32)
    s_max = np.empty((P, len(cols)), dtype=np.float32)
    for a in range(0, P, CHUNK):
        m = min(CHUNK, P - a)
        cum = np.cumsum(_sample(ret, idx, w, scale, m, nb, H, rng), axis=1).astype(np.float32)
        end[a:a + m] = cum[:, -1]
        s_cum[a:a + m] = cum[:, cols]
        s_min[a:a + m] = np.minimum.reduceat(cum, edges[:-1], axis=1)
        s_max[a:a + m] = np.maximum.reduceat(cum, edges[:-1], axis=1)
    bucket = _buckets(end, hz["edges"])
    fan = np.percentile(s_cum, QUANTS, axis=0)
    path_min = s_min.min(axis=1)
    scen = {}
    for b, (key, name, color) in enumerate(SCEN):
        msk = bucket == b
        enough = msk.sum() >= 50
        scen[key] = {
            "key": key, "name": name, "color": color, "p": float(msk.mean()), "n": int(msk.sum()),
            "band": np.percentile(s_cum[msk], (25, 50, 75), axis=0) if enough else None,
            "ends": np.percentile(end[msk], (25, 50, 75)) if enough else None,
            "worst": float(np.median(path_min[msk])) if enough else None,
            "best": float(np.median(s_max[msk].max(axis=1))) if enough else None,
        }
    r_an = fwd.sum(axis=1)
    analogs = sorted(({"date": days[t], "weight": float(wi), "ret": float(np.expm1(r)), "dist": float(di), "scale": float(s)}
                      for t, wi, r, di, s in zip(idx, w, r_an, dist, scale)), key=lambda a: a["date"])
    x = f[last]
    return {
        "horizon": H, "hz": {k: v for k, v in hz.items()}, "as_of": days[last], "data_end": days[-1],
        "close": float(close[last]),
        "closes": [(days[i], float(close[i])) for i in range(max(0, n - 760), n)],
        "state": {"mvrv": float(np.exp(x[0])), "trend_pct": float(np.expm1(x[1]) * 100), "vol_pct": float(np.exp(x[2]) * 100),
                  "vol1y_pct": float(vol1y[last] * 100), "phase": float(_cycle_phase([days[last]])[0])},
        "analog_state": {"mvrv": float(np.exp(np.average(f[idx, 0], weights=w))),
                         "trend_pct": float(np.expm1(np.average(f[idx, 1], weights=w)) * 100),
                         "vol_pct": float(np.exp(np.average(f[idx, 2], weights=w)) * 100),
                         "phase": float(np.average(_cycle_phase([days[t] for t in idx]), weights=w)),
                         "scale": float(np.average(scale, weights=w))},
        "anchors": _anchors(close, mvrv, last),
        "step_days": [int(c) + 1 for c in cols], "fan": fan, "end": end, "s_min": s_min, "s_max": s_max,
        "path_min": path_min, "scen": scen, "analogs": analogs, "episodes": episodes(analogs),
        "n_candidates": int(len(cand)), "paths": P, "block": BLOCK, "k": int(len(idx)),
        "vol_used": float(fwd.std() * np.sqrt(365) * 100),
        "validation": validate(days, ret, f, vol1y, ok, start, horizon),
    }


def _anchors(close: np.ndarray, mvrv: np.ndarray, last: int) -> dict:
    valid = np.flatnonzero(np.isfinite(mvrv[:last + 1]))
    rp = float(close[valid[-1]] / mvrv[valid[-1]]) if len(valid) else None
    ma200 = float(close[last - 199:last + 1].mean()) if last >= 199 else None
    return {"realized": rp, "b_trigger": None if rp is None else rp * 0.80,
            "thesis": None if rp is None else rp * 0.70, "ma200": ma200, "ath": float(close.max())}


def episodes(analogs: list[dict]) -> list[dict]:
    """Analog days grouped into market episodes (a gap of more than 45 days starts a new one)."""
    out = []
    for a in analogs:
        if out and (date.fromisoformat(a["date"]) - date.fromisoformat(out[-1]["end"])).days <= 45:
            e = out[-1]
            e["end"], e["weight"] = a["date"], e["weight"] + a["weight"]
            e["rets"].append(a["ret"])
        else:
            out.append({"start": a["date"], "end": a["date"], "weight": a["weight"], "rets": [a["ret"]]})
    for e in out:
        rs = np.array(e.pop("rets"))
        e["ret_median"] = float(np.median(rs))
        e["count"] = int(len(rs))
    return sorted(out, key=lambda e: -e["weight"])


def validate(days, ret, f, vol1y, ok, start, horizon) -> dict | None:
    """Point-in-time test of the analog distribution every 30 days (see the module notes)."""
    hz = HORIZONS[horizon]
    H = hz["days"]
    fw = _weights(hz["cycle"])
    n = len(days)
    r_all = np.full(n, np.nan)
    if n > H:
        cs = np.concatenate([[0.0], np.cumsum(ret)])
        r_all[:n - H] = cs[H + 1:n + 1] - cs[1:n - H + 1]
    first_eval = next((i for i, d in enumerate(days) if d >= EVAL_START), n)
    nb = -(-H // BLOCK)
    length = nb * BLOCK
    rng = np.random.default_rng(horizon)
    rows = []
    for e in range(first_eval, n - H, EVAL_STEPS[horizon]):
        if not ok[e]:
            continue
        cand = np.flatnonzero(ok[:max(0, e - length + 1)])
        cand = cand[cand >= start]
        if len(cand) < MIN_CANDIDATES:
            continue
        fh = f[start:e + 1][ok[start:e + 1]]
        mu, sd = fh.mean(axis=0), np.maximum(fh.std(axis=0), 1e-9)
        idx, w, _ = _neighbors(f, cand, f[e], mu, sd, fw)
        # the same simulation as today's picture, with fewer paths, for the method and for the unconditional baseline
        rc = _sample(ret, idx, w, _scale(vol1y, e, idx), VAL_PATHS, nb, H, rng).sum(axis=1)
        ru = _sample(ret, cand, np.full(len(cand), 1.0 / len(cand)), _scale(vol1y, e, cand), VAL_PATHS, nb, H, rng).sum(axis=1)
        qc, qu = np.percentile(rc, (10, 25, 75, 90)), np.percentile(ru, (10, 25, 75, 90))
        pc = np.bincount(_buckets(rc, hz["edges"]), minlength=3) / len(rc)
        pu = np.bincount(_buckets(ru, hz["edges"]), minlength=3) / len(ru)
        real = r_all[e]
        o = np.zeros(3)
        o[_buckets(np.array([real]), hz["edges"])[0]] = 1
        rows.append((days[e], real, qc, qu, ((pc - o) ** 2).sum(), ((pu - o) ** 2).sum()))
    if len(rows) < 8:
        return None
    real = np.array([r[1] for r in rows])
    qc = np.array([r[2] for r in rows])
    qu = np.array([r[3] for r in rows])
    cover = lambda q, lo, hi: float(((real >= q[:, lo]) & (real <= q[:, hi])).mean())  # noqa: E731
    brier_c = float(np.mean([r[4] for r in rows]))
    brier_u = float(np.mean([r[5] for r in rows]))
    span = (date.fromisoformat(rows[-1][0]) - date.fromisoformat(rows[0][0])).days
    return {
        "n": len(rows), "from": rows[0][0], "to": rows[-1][0], "independent": int(span // H) + 1,
        "cover80": cover(qc, 0, 3), "cover50": cover(qc, 1, 2),
        "cover80_u": cover(qu, 0, 3), "cover50_u": cover(qu, 1, 2),
        "width80": float(np.median(np.expm1(qc[:, 3]) - np.expm1(qc[:, 0]))),
        "width80_u": float(np.median(np.expm1(qu[:, 3]) - np.expm1(qu[:, 0]))),
        "brier": brier_c, "brier_u": brier_u, "skill": 1 - brier_c / brier_u if brier_u > 0 else None,
    }


# ------------------------------------------------------------------ in today's prices
LEVELS = (("b_trigger", "حد الشرط ب (MVRV 0.80)", True), ("thesis", "خط موت الفرضية (MVRV 0.70)", True),
          ("realized", "السعر المحقق (MVRV 1)", False), ("ma200", "متوسط 200 يوم", False),
          ("ath", "أعلى إغلاق في التاريخ", False))


def at_price(sc: dict | None, spot: float | None, extra_levels: list[tuple] | None = None) -> dict | None:
    """The cached picture in dollars from today's price (the live price when there is one).

    extra_levels: (key, name, price, below) for levels of your own, such as the exit ladder of your BTC."""
    if not sc:
        return None
    s0 = float(spot) if spot and spot > 0 else sc["close"]
    start = sc["data_end"]
    xdays = [_shift(start, d) for d in sc["step_days"]]
    fan = {q: [s0 * float(np.exp(v)) for v in row] for q, row in zip(QUANTS, sc["fan"])}
    scen = []
    for b, (key, name, color) in enumerate(SCEN):
        s = sc["scen"][key]
        item = {k: s[k] for k in ("key", "name", "color", "p", "n")}
        item["label"] = sc["hz"]["bucket"][b]
        if s["band"] is not None:
            item["band"] = {q: [s0 * float(np.exp(v)) for v in row] for q, row in zip((25, 50, 75), s["band"])}
            item["ends"] = [s0 * float(np.exp(v)) for v in s["ends"]]
            item["worst_pct"] = float(np.expm1(s["worst"]) * 100)
            item["best_pct"] = float(np.expm1(s["best"]) * 100)
        scen.append(item)
    wanted = [(k, nm, sc["anchors"].get(k), below) for k, nm, below in LEVELS] + list(extra_levels or [])
    levels = []
    for key, name, lvl, below in wanted:
        if not lvl or lvl <= 0:
            continue
        g = float(np.log(lvl / s0))
        hit = (sc["s_min"] <= g) if below else (sc["s_max"] >= g)
        already = (g >= 0) if below else (g <= 0)
        touched = hit.any(axis=1)
        p = 1.0 if already else float(touched.mean())
        first = None
        if not already and touched.sum() >= 50:
            first = _shift(start, sc["step_days"][int(np.median(hit[touched].argmax(axis=1)))])
        levels.append({"key": key, "name": name, "price": float(lvl), "dist_pct": (lvl / s0 - 1) * 100, "below": below,
                       "p_touch": p, "already": already, "first": first,
                       "p_end": float((sc["end"] <= g).mean()) if below else float((sc["end"] >= g).mean())})
    end = sc["end"]
    H = sc["horizon"]
    med = s0 * float(np.exp(np.median(end)))
    return {
        "spot": s0, "as_of": sc["as_of"], "days": xdays, "fan": fan, "scen": scen, "levels": levels,
        "median_end": med, "p10_end": s0 * float(np.exp(np.percentile(end, 10))),
        "p90_end": s0 * float(np.exp(np.percentile(end, 90))), "p_up": float((end > 0).mean()),
        "cagr_median": (med / s0) ** (365 / H) - 1 if H >= 365 else None,
        "worst_median_pct": float(np.expm1(np.median(sc["path_min"])) * 100),
    }


# ------------------------------------------------------------------ signposts (context, not inputs)
def _val(x):
    if isinstance(x, (list, tuple)):
        x = x[-1] if x else None
    try:
        return None if x is None else float(x)
    except (TypeError, ValueError):
        return None


def signposts(fs: dict | None, stables: dict | None, bonds: dict | None, liquidity: dict | None,
              price: float | None, ma200: float | None) -> list[dict]:
    """Readings that, by the usual market logic, lean toward one scenario. They do not enter the probabilities."""
    fs, stables, bonds, liquidity = fs or {}, stables or {}, bonds or {}, liquidity or {}
    out = []

    def add(name, value, text, lean, rule):
        out.append({"name": name, "value": value, "text": text, "lean": lean, "rule": rule})

    etf = _val(fs.get("etf_30_bn"))
    add("تدفقات صناديق BTC (30 جلسة)", etf, None if etf is None else f"{etf:+.2f} مليار دولار",
        None if etf is None else ("bear" if etf < 0 else "bull" if etf > 0 else "base"),
        "خروج صافٍ يميل للهابط، ودخول صافٍ للصاعد")
    st30 = _val(stables.get("change_30d_pct"))
    add("العملات المستقرة (30 يوماً)", st30, None if st30 is None else f"{st30:+.1f}%",
        None if st30 is None else ("bear" if st30 < -1 else "bull" if st30 > 1 else "base"),
        "انكماش أكثر من 1% يميل للهابط، وتوسع أكثر من 1% للصاعد")
    real = _val(bonds.get("real_3m"))
    add("العائد الحقيقي 10 سنوات (3 أشهر)", real, None if real is None else f"{real / 100:+.2f} نقطة",
        None if real is None else ("bear" if real >= 25 else "bull" if real <= -25 else "base"),
        "ارتفاع 0.25 نقطة أو أكثر يميل للهابط، وهبوطه للصاعد")
    hy = _val(bonds.get("hy_3m"))
    add("فارق السندات عالية المخاطر (3 أشهر)", hy, None if hy is None else f"{hy / 100:+.2f} نقطة",
        None if hy is None else ("bear" if hy >= 50 else "bull" if hy <= -50 else "base"),
        "اتساع 0.50 نقطة أو أكثر يميل للهابط، وضيقه للصاعد")
    move = _val(bonds.get("move"))
    add("تقلب السندات MOVE", move, None if move is None else f"{move:.0f}",
        None if move is None else ("bear" if move >= 110 else "bull" if move < 80 else "base"),
        "110 أو أكثر يميل للهابط، وتحت 80 للصاعد")
    dff = _val(fs.get("dff_change_bp"))
    add("الفائدة الأمريكية (90 يوماً)", dff, None if dff is None else f"{dff / 100:+.2f} نقطة",
        None if dff is None else ("bear" if dff > 10 else "bull" if dff < -10 else "base"),
        "رفع الفائدة يميل للهابط، وخفضها للصاعد")
    liq = _val((liquidity.get("dial") or {}).get("score"))
    add("مؤشر السيولة (تبويب الدورات)", liq, None if liq is None else f"{liq:+.2f}",
        None if liq is None else ("bear" if liq <= -0.75 else "bull" if liq >= 0.75 else "base"),
        "−0.75 أو أقل يميل للهابط، و+0.75 أو أكثر للصاعد")
    trend = None if not (price and ma200) else (price / ma200 - 1) * 100
    add("السعر مقابل متوسط 200 يوم", trend, None if trend is None else f"{trend:+.1f}%",
        None if trend is None else ("bear" if trend < 0 else "bull"),
        "تحت المتوسط يميل للهابط، وفوقه للصاعد")
    return out
'''

# ======================================================================
# radar/ui_scenarios.py
# ======================================================================
_SOURCES['ui_scenarios'] = r'''"""HTML for the scenarios tab (radar/scenarios.py does the math): 3 months, 1 year or 3 years."""
from __future__ import annotations

from html import escape

from .ui_cycles import _NUMS

CSS = """<style>
.sc-head{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:10px;margin-top:14px}
.sc-p{border-radius:16px;padding:14px;border:1px solid color-mix(in srgb,var(--c) 55%,var(--line));
background:linear-gradient(160deg,color-mix(in srgb,var(--c) 18%,var(--panel2)),var(--panel2));display:grid;gap:2px}
.sc-p>span{color:var(--muted);font-size:12.5px}.sc-p>b{font-size:30px;line-height:1.1;color:var(--c)}.sc-p b .num{color:inherit}
.sc-p small{color:var(--muted);font-size:12px;line-height:1.5}
.sc-warn{margin:14px 0 0;padding:10px 14px;border-radius:12px;background:var(--panel2);border:1px dashed var(--line);font-size:13.5px;color:var(--muted);line-height:1.7}
.sc-warn.strong{border-style:solid;border-color:color-mix(in srgb,var(--warn) 55%,var(--line));background:color-mix(in srgb,var(--warn) 9%,var(--panel2));color:var(--ink)}
.sc-facts{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:8px;margin-top:12px}
.sc-facts div{background:var(--panel2);border:1px solid var(--line);border-radius:12px;padding:9px 12px}
.sc-facts>div>span{display:block;color:var(--muted);font-size:12px}.sc-facts b{font-size:15.5px}
.sc-card{border-top:4px solid var(--c)}
.sc-title{display:flex;justify-content:space-between;align-items:baseline;gap:10px;flex-wrap:wrap}
.sc-title h3{margin:0}.sc-title b{font-size:26px;color:var(--c)}
.sc-cols{display:grid;grid-template-columns:1fr 1fr;gap:10px;margin-top:12px}
.sc-cols>div{background:var(--panel2);border:1px solid var(--line);border-radius:12px;padding:10px 12px;font-size:13.5px;line-height:1.7}
.sc-cols h4{margin:0 0 4px;font-size:13px;color:var(--muted);font-weight:600}
.sc-cols ul{margin:0;padding-inline-start:18px}
.sc-lean{display:inline-block;border-radius:999px;padding:2px 10px;font-size:12px;font-weight:700;white-space:nowrap;
color:var(--c);background:color-mix(in srgb,var(--c) 18%,transparent)}
.sc-bar{height:8px;border-radius:999px;background:var(--panel2);overflow:hidden;border:1px solid var(--line);min-width:70px}
.sc-bar i{display:block;height:100%;background:var(--c)}
.rr-table small.sc-only-m{display:none}
@media (max-width:640px){.sc-head{gap:6px}.sc-p{padding:10px}.sc-p>b{font-size:24px}.sc-cols{grid-template-columns:1fr}.rr-table small.sc-only-m{display:block}}
</style>"""

COLORS = {"bear": "#FF5A5F", "base": "#4DA3FF", "bull": "#2BD67B"}
LEAN = {"bear": "يميل للهابط", "base": "محايد", "bull": "يميل للصاعد"}


def _n(text) -> str:
    return _NUMS.sub(lambda m: f'<span class="num">{m.group(0)}</span>', escape(str(text)))


def _usd(v) -> str:
    return "—" if v is None else f"${v:,.0f}"


def _pct(v, signed=False) -> str:
    if v is None:
        return "—"
    if abs(v) < 0.5:
        v = 0.0
    return (f"{v:+,.0f}%" if v else "0%") if signed else f"{v:,.0f}%"


def _j(*parts) -> str:
    return "".join(parts)


def _month(day: str | None) -> str:
    if not day:
        return "—"
    months = ("يناير", "فبراير", "مارس", "أبريل", "مايو", "يونيو", "يوليو", "أغسطس", "سبتمبر", "أكتوبر", "نوفمبر", "ديسمبر")
    return f"{months[int(day[5:7]) - 1]} {day[:4]}"


def unavailable(reason: str) -> str:
    return _j('<div class="rr rr-card"><h3>السيناريوهات</h3>', f'<p class="cap">{escape(reason)}</p></div>')


def intro_card(p: dict, sc: dict) -> str:
    """Probabilities first, then what they rest on."""
    hz = sc["hz"]
    long = sc["horizon"] >= 365
    tiles = "".join(
        f'<div class="sc-p" style="--c:{COLORS[s["key"]]}"><span>{escape(s["name"])}</span><b>{_n(_pct(s["p"] * 100))}</b>'
        f'<small>{escape(s["label"])}</small></div>'
        for s in p["scen"])
    facts = [
        ("السعر الآن", _usd(p["spot"])),
        (f"الوسيط {hz['after']}", _usd(p["median_end"])),
        ("نطاق 80% من المسارات", f'{_usd(p["p10_end"])} – {_usd(p["p90_end"])}'),
        ("احتمال الإغلاق أعلى من اليوم", _pct(p["p_up"] * 100)),
    ]
    if long:
        facts.append(("العائد السنوي للمسار الوسيط", _pct(p["cagr_median"] * 100, True)))
    facts += [("أعمق هبوط في الطريق (الوسيط)", _pct(p["worst_median_pct"], True)),
              ("آخر بيانات يومية", sc["data_end"]), ("المسارات · الحالات المشابهة", f'{sc["paths"]:,} · {sc["k"]}')]
    f = "".join(f'<div><span>{escape(a)}</span><b>{_n(b)}</b></div>' for a, b in facts)
    v = sc.get("validation") or {}
    caution = ""
    if long:
        caution = (f'<p class="sc-warn strong">على {escape(hz["label"])} لا يوجد في تاريخ البيتكوين إلا نحو '
                   f'{_n(v.get("independent", "—"))} نتائج مستقلة، وعوائد كل دورة كانت أصغر من التي قبلها. لذلك عُدّلت عوائد '
                   'الفترات القديمة حسب تقلبها، والنتيجة تصف ما حدث بعد ظروف مشابهة ولا تعد بتكراره. اقرأ النطاق قبل النسب.</p>')
    return _j(
        f'<div class="rr rr-card"><h3>السيناريوهات ({escape(hz["label"])})</h3>',
        f'<p class="cap">ثلاثة احتمالات لسعر البيتكوين {escape(hz["after"])}، محسوبة من {sc["paths"]:,} مسار مبني من أيام '
        'تاريخية تشبه السوق اليوم في التقييم والاتجاه والتقلب'
        + ("، وفي موقعها من دورة التنصيف" if hz.get("cycle") else "") + '.</p>',
        f'<div class="sc-head">{tiles}</div><div class="sc-facts">{f}</div>', caution,
        '<p class="sc-warn">محاكاة احتمالية، ليست تنبؤاً مضموناً. سياق فقط: قرارات الشراء والبيع من تبويب «اليوم» '
        'وحده، ولا يغيّر هذا التبويب أي قاعدة أو مبلغ أو موعد.</p></div>')


def scenario_card(s: dict, posts: list[dict], sc: dict) -> str:
    color = COLORS[s["key"]]
    hz = sc["hz"]
    if s["key"] == "base":
        sup = [x for x in posts if x["lean"] == "base"]
        inv, inv_text = [], "ميل عدة مؤشرات بقوة في اتجاه واحد، صعوداً أو هبوطاً."
    else:
        other = "bull" if s["key"] == "bear" else "bear"
        sup = [x for x in posts if x["lean"] == s["key"]]
        inv, inv_text = [x for x in posts if x["lean"] == other], ""
    n_paths = format(s["n"], ",")
    li = lambda xs: "".join(f'<li>{escape(x["name"])}: {_n(x["text"])}</li>' for x in xs)  # noqa: E731
    facts = ""
    if s.get("ends"):
        lo, mid, hi = s["ends"]
        facts = _j('<div class="sc-facts">',
                   f'<div><span>نصف مسارات هذا السيناريو تنتهي بين</span><b>{_n(_usd(lo))} – {_n(_usd(hi))}</b></div>',
                   f'<div><span>الوسيط في نهايته</span><b>{_n(_usd(mid))}</b></div>',
                   f'<div><span>أعمق هبوط وسيط في الطريق</span><b>{_n(_pct(s["worst_pct"], True))}</b></div>',
                   f'<div><span>أعلى صعود وسيط في الطريق</span><b>{_n(_pct(s["best_pct"], True))}</b></div>',
                   "</div>")
    else:
        facts = ('<p class="rc-note">' + ("لم ينتهِ أي مسار في هذا السيناريو." if not s["n"] else
                 "مسارات هذا السيناريو أقل من 50، فلا يكفي عددها لرسمه أو لوصف نطاقه.") + "</p>")
    note = "مؤشرات المتابعة لا تدخل في الاحتمال؛ تُعرض لتعرف ما الذي يقوّي السيناريو أو يضعفه."
    if sc["horizon"] >= 365:
        note += f" وهي قراءات قصيرة الأجل، فأثرها على {hz['label']} أضعف."
    return _j(
        f'<div class="rr rr-card sc-card" style="--c:{color}"><div class="sc-title"><h3>السيناريو {escape(s["name"])}</h3>'
        f'<b>{_n(_pct(s["p"] * 100))}</b></div>',
        f'<p class="cap" style="margin:4px 0 0">{escape(s["label"])} {escape(hz["after"])} · {_n(n_paths)} مسار</p>',
        facts,
        '<div class="sc-cols">',
        f'<div><h4>ما يدعمه الآن</h4>{"<ul>" + li(sup) + "</ul>" if sup else "لا مؤشر متابعة يميل إليه الآن."}</div>',
        f'<div><h4>ما يبطله</h4>{"<ul>" + li(inv) + "</ul>" if inv else escape(inv_text or "لا مؤشر متابعة يعاكسه الآن.")}</div>',
        f'</div><p class="rc-note">{escape(note)}</p></div>')


def levels_card(p: dict, sc: dict) -> str:
    hz = sc["hz"]
    long = sc["horizon"] >= 365
    rows = []
    for lv in p["levels"]:
        if lv["already"]:
            touch = "السعر " + ("تحته" if lv["below"] else "فوقه") + " الآن"
        else:
            touch = _pct(lv["p_touch"] * 100)
        word = "تحته" if lv["below"] else "فوقه"
        first = ""
        if long:
            first = (f'<td>{_n(_month(lv["first"])) if lv["first"] else "—"}'
                     '<small class="sc-only-m">أول وصول (وسيط المسارات التي تصل)</small></td>')
        rows.append(
            f'<tr><td><b>{escape(lv["name"])}</b></td><td>{_n(_usd(lv["price"]))}<small>{_n(_pct(lv["dist_pct"], True))} من الآن</small></td>'
            f'<td>{_n(touch)}<small>{"اليوم" if lv["already"] else "يلمسه " + escape(hz["within"])}</small></td>{first}'
            f'<td>{_n(_pct(lv["p_end"] * 100))}<small>إغلاق {word} {escape(hz["after"])}</small></td></tr>')
    head = (f'<th>المستوى</th><th>السعر</th><th>يلمسه {escape(hz["within"])}</th>'
            + ('<th>أول وصول (وسيط)</th>' if long else "") + f'<th>{escape(hz["after"])}</th>')
    return _j(
        f'<div class="rr rr-card"><h3>احتمال الوصول إلى مستويات دستورك {escape(hz["within"])}</h3>',
        '<p class="cap">على الإغلاقات اليومية لكل مسار، وبمستويات اليوم (السعر المحقق والمتوسطات تتحرك مع الوقت). الشرط ب يحتاج '
        'إغلاقاً عند حده أو تحته؛ وموت الفرضية يحتاج 6 أشهر تحت خطها مع شرطين آخرين، فاللمس وحده لا يكفي. '
        'مستويات سلم الخروج تظهر إذا أدخلت متوسط تكلفة BTC في «محفظتي».</p>',
        f'<div class="rr-tablewrap"><table class="rr-table"><thead><tr>{head}</tr></thead><tbody>',
        "".join(rows), "</tbody></table></div></div>")


def analogs_card(sc: dict) -> str:
    st, an, hz = sc["state"], sc["analog_state"], sc["hz"]
    comp = [
        ("MVRV", f'{st["mvrv"]:.2f}', f'{an["mvrv"]:.2f}'),
        ("السعر مقابل متوسط 200 يوم", _pct(st["trend_pct"], True), _pct(an["trend_pct"], True)),
        ("التقلب السنوي (30 يوماً)", _pct(st["vol_pct"]), _pct(an["vol_pct"])),
    ]
    if hz.get("cycle"):
        comp.append(("الموقع من دورة التنصيف (4 سنوات)", _pct(st["phase"] * 100), _pct(an["phase"] * 100)))
    crow = "".join(f'<tr><td>{escape(a)}</td><td><b>{_n(b)}</b><small class="sc-only-m">اليوم</small></td>'
                   f'<td>{_n(c)}<small class="sc-only-m">الحالات المشابهة</small></td></tr>' for a, b, c in comp)
    lo_b, hi_b = hz["edges"]
    eps = []
    for e in sc["episodes"][:6]:
        span = e["start"] if e["start"] == e["end"] else f'{e["start"]} → {e["end"]}'
        r = e["ret_median"]
        color = "var(--go)" if r >= hi_b else "var(--stop)" if r <= lo_b else "var(--steady)"
        eps.append(f'<tr><td>{_n(span)}<small>{_n(e["count"])} يوم</small></td>'
                   f'<td><div class="sc-bar" style="--c:var(--steady)"><i style="width:{min(100, e["weight"] * 100):.0f}%"></i></div>'
                   f'<small>{_n(_pct(e["weight"] * 100))}</small></td>'
                   f'<td style="color:{color}"><b>{_n(_pct(r * 100, True))}</b><small class="sc-only-m">{escape(hz["after"])}</small></td></tr>')
    return _j(
        '<div class="rr rr-card"><h3>على ماذا تستند الاحتمالات</h3>',
        f'<p class="cap">أقرب {sc["k"]} يوماً في التاريخ إلى حالة السوق اليوم، من {sc["n_candidates"]:,} يوم منذ 2012 '
        f'اكتملت فترتها التالية ({escape(hz["label"])}). الأقرب يأخذ وزناً أكبر.</p>',
        '<div class="rr-tablewrap"><table class="rr-table"><thead><tr><th>المقياس</th><th>اليوم</th><th>متوسط الحالات المشابهة</th>'
        f'</tr></thead><tbody>{crow}</tbody></table></div>',
        f'<h4>أهم الفترات المشابهة وما حدث بعدها {escape(hz["after"])}</h4>',
        '<div class="rr-tablewrap"><table class="rr-table"><thead><tr><th>الفترة</th><th>الوزن</th>'
        f'<th>{escape(hz["after"])} (الوسيط، بعد التعديل)</th></tr></thead><tbody>{"".join(eps)}</tbody></table></div>',
        f'<p class="rc-note">تقلب البيتكوين لسنة كاملة اليوم {_n(_pct(st["vol1y_pct"]))}. {_scale_text(an["scale"])} '
        'الماضي يصف ما حدث في ظروف مشابهة، ولا يضمن أن يتكرر.</p></div>')


def _scale_text(k: float) -> str:
    x = _n(format(k, ".2f"))
    if k < 0.97:
        return f"عوائد الحالات المشابهة صُغّرت بمعامل {x} في المتوسط لتناسبه، لأن تلك الفترات كانت أعنف."
    if k > 1.03:
        return f"عوائد الحالات المشابهة كُبّرت بمعامل {x} في المتوسط لتناسبه، لأن تلك الفترات كانت أهدأ."
    return f"تقلب الحالات المشابهة قريب من تقلب اليوم، فبقي معامل التعديل {x} تقريباً."


def validation_card(v: dict | None, sc: dict) -> str:
    hz = sc["hz"]
    if not v:
        return _j('<div class="rr rr-card"><h3>دقة الطريقة تاريخياً</h3>',
                  f'<p class="cap">لا يكفي التاريخ المحمّل لاختبار الطريقة على {escape(hz["label"])}.</p></div>')
    skill = v.get("skill")
    if skill is None:
        verdict = "لا يمكن الحكم."
    elif skill > 0.02:
        verdict = f"احتمالات السيناريوهات كانت أدق من التوزيع غير المشروط بنحو {skill * 100:.0f}% (مقياس Brier)."
    elif skill > -0.02:
        verdict = "احتمالات السيناريوهات كانت بدقة التوزيع غير المشروط تقريباً: الفائدة الأساسية هي النطاق، لا الاتجاه."
    else:
        verdict = "احتمالات السيناريوهات كانت أقل دقة من التوزيع غير المشروط: اعتبرها تقريبية جداً."
    rows = (
        ("نطاق 80% احتوى النتيجة الفعلية", _pct(v["cover80"] * 100), "80%", _pct(v["cover80_u"] * 100)),
        ("نطاق 50% احتوى النتيجة الفعلية", _pct(v["cover50"] * 100), "50%", _pct(v["cover50_u"] * 100)),
        ("عرض نطاق 80% (الوسيط)", _pct(v["width80"] * 100), "أضيق أفضل", _pct(v["width80_u"] * 100)),
    )
    body = "".join(f'<tr><td>{escape(a)}</td><td><b>{_n(b)}</b><small class="sc-only-m">هذه الطريقة</small></td>'
                   f'<td>{_n(c)}<small class="sc-only-m">المثالي</small></td>'
                   f'<td>{_n(d)}<small class="sc-only-m">بلا شروط</small></td></tr>' for a, b, c, d in rows)
    weak = ""
    if v["independent"] <= 5:
        weak = (f'<p class="sc-warn strong">الاختبارات متداخلة: كل نتيجة تغطي {escape(hz["label"])}، فلا يوجد إلا نحو '
                f'{_n(v["independent"])} نتائج مستقلة فعلاً. هذا الاختبار ضعيف إحصائياً على هذا المدى، ولا يثبت دقة ولا ينفيها.</p>')
    return _j(
        '<div class="rr rr-card"><h3>دقة الطريقة تاريخياً</h3>',
        f'<p class="cap">أُعيد تشغيل الطريقة نفسها من {_n(v["from"])} إلى {_n(v["to"])} ({_n(v["n"])} اختباراً)، '
        f'بالبيانات المعروفة في ذلك اليوم فقط، ثم قورنت بما حدث {escape(hz["after"])}.</p>',
        '<div class="rr-tablewrap"><table class="rr-table"><thead><tr><th>المقياس</th><th>هذه الطريقة</th><th>المثالي</th>'
        f'<th>بلا شروط (كل الأيام)</th></tr></thead><tbody>{body}</tbody></table></div>',
        f'<p class="rc-read">{escape(verdict)}</p>', weak, '</div>')


def signposts_card(posts: list[dict], sc: dict) -> str:
    counts = {k: sum(1 for x in posts if x["lean"] == k) for k in ("bear", "base", "bull")}
    rows = []
    for x in posts:
        if x["lean"] is None:
            chip = '<span class="sc-lean" style="--c:var(--muted)">بيانات ناقصة</span>'
        else:
            chip = f'<span class="sc-lean" style="--c:{COLORS[x["lean"]]}">{LEAN[x["lean"]]}</span>'
        rows.append(f'<tr><td><b>{escape(x["name"])}</b><small>{escape(x["rule"])}</small></td>'
                    f'<td>{_n(x["text"] or "—")}</td><td>{chip}</td></tr>')
    extra = " وهي قراءات لأشهر قليلة، فأثرها على المدى الطويل أضعف." if sc["horizon"] >= 365 else ""
    return _j(
        '<div class="rr rr-card"><h3>مؤشرات المتابعة</h3>',
        f'<p class="cap">قراءات من تبويبات التطبيق الأخرى: {_n(counts["bear"])} تميل للهابط، {_n(counts["bull"])} للصاعد، '
        f'{_n(counts["base"])} محايدة. لا تدخل في حساب الاحتمالات، فعلاقتها بالسعر غير ثابتة.{escape(extra)}</p>',
        '<div class="rr-tablewrap"><table class="rr-table"><thead><tr><th>المؤشر</th><th>الآن</th><th>الميل</th></tr></thead>'
        f'<tbody>{"".join(rows)}</tbody></table></div></div>')


def method(sc: dict) -> str:
    hz = sc["hz"]
    items = [
        "حالة السوق كل يوم منذ 2010: MVRV، والسعر مقابل متوسط 200 يوم، والتقلب السنوي لآخر 30 يوماً"
        + ("، والموقع من دورة التنصيف (للسنة و3 سنوات)" if hz.get("cycle") else "")
        + ". كل رقم يُوحَّد بانحرافه عن متوسطه التاريخي.",
        f"الحالات المشابهة: أقرب 80 يوماً إلى اليوم منذ 2012، بينها 5 أيام على الأقل، وكل منها اكتملت فترته التالية ({hz['label']}). "
        "الأقرب يأخذ وزناً أكبر (نواة غاوسية).",
        "تعديل التقلب: عوائد كل حالة مشابهة تُضرب في (تقلب سنة اليوم ÷ تقلب سنة يومها)، بين 0.4 و1.5، لأن حركة البيتكوين "
        "صعوداً وهبوطاً صغرت مع كبر السوق.",
        f"المحاكاة: {sc['paths']:,} مسار، كل مسار قطع من 10 أيام؛ القطعة رقم j هي الأيام العشرة رقم j بعد حالة مشابهة "
        "تُختار حسب وزنها. القطع تحفظ شكل الحركة الحقيقية، والخلط يعطي مسارات أكثر من الحالات.",
        f"السيناريوهات تُعرَّف بالنتيجة {hz['after']}: {hz['bucket'][0]}، أو {hz['bucket'][1]}، أو {hz['bucket'][2]}. "
        "الاحتمال = نسبة المسارات.",
        "التحقق: الطريقة نفسها منذ 2014، بالبيانات المعروفة يومها فقط، مقارنةً بالنتيجة الفعلية وبالتوزيع بلا شروط "
        "(كل الأيام السابقة بالوزن نفسه وبالتعديل نفسه).",
        "البذرة العشوائية من تاريخ آخر بيانات يومية: الصورة ثابتة خلال اليوم وتتغير مع البيانات الجديدة. السعر اللحظي "
        "يحرّك نقطة البداية فقط.",
        "لا تدخل الأخبار ولا الماكرو في الاحتمالات؛ تظهر في «مؤشرات المتابعة» منفصلة.",
    ]
    return ('<div class="rr rr-card"><ol style="margin:0;padding-inline-start:20px;line-height:1.9;font-size:14px">'
            + "".join(f"<li>{escape(t)}</li>" for t in items) + "</ol></div>")
'''

# ======================================================================
# radar/ui_opps.py
# ======================================================================
_SOURCES['ui_opps'] = r'''"""HTML for the new-opportunities tab (radar/opps.py does the screen). Research only: no buy button.

Layout: a header with the scan's state, a ranking board (price, 24h move, trend, one-year result, score), then one
detail card per token (opened from the board's list): price and trend, profit or loss, fundamentals, valuation,
liquidity, the score's parts, the case for and against, the four kill switches and cooling.
Times are on the reader's clock (Norway) and dates are written out in Arabic, so nothing is mirrored.
"""
from __future__ import annotations

import re
from datetime import date, datetime, timedelta
from html import escape

from . import opps
from .config import LOCAL_LABEL, ago_ar, ar_date, local_stamp

_NUMS = re.compile(r"(?<![\w.$:-])(\d{4}-\d{2}-\d{2}|\d{1,2}:\d{2}(?::\d{2})?|[+\-−]?\$?\d[\d,]*(?:\.\d+)?(?:%|x|M|B|K|T)?)(?![\w.:])")

CSS = """<style>
.op-hero .op-top{display:flex;justify-content:space-between;align-items:flex-start;gap:10px;flex-wrap:wrap}
.op-hero h3{font-size:21px}
.op-pill{display:inline-flex;align-items:center;gap:6px;border-radius:999px;padding:4px 12px;font-size:12.5px;font-weight:700;white-space:nowrap;
color:var(--warn);background:color-mix(in srgb,var(--warn) 14%,transparent);border:1px solid color-mix(in srgb,var(--warn) 40%,transparent)}
.op-status{display:flex;flex-wrap:wrap;gap:6px 16px;margin-top:10px;font-size:13px;color:var(--muted)}
.op-status b{color:var(--ink);font-weight:600}
.op-sum{display:grid;grid-template-columns:repeat(5,minmax(0,1fr));gap:8px;margin-top:14px}
.op-sum>div{background:var(--panel2);border:1px solid var(--line);border-radius:12px;padding:10px 12px}
.op-sum>div>span{display:block;color:var(--muted);font-size:12px}.op-sum b{font-size:20px}
.op-rule{margin-top:12px;padding:10px 14px;border-radius:12px;border-inline-start:3px solid var(--warn);background:var(--panel2);font-size:13.5px;line-height:1.75}
.op-rule b{color:var(--warn)}
.op-ban{margin:10px 0 0;padding:10px 14px;border-radius:12px;border:1px solid color-mix(in srgb,var(--warn) 45%,var(--line));
background:color-mix(in srgb,var(--warn) 8%,var(--panel2));font-size:13.5px;line-height:1.75}
/* ranking board */
.op-board{display:grid;gap:0;margin-top:8px}
.op-row{display:grid;grid-template-columns:34px minmax(0,1.7fr) minmax(0,1fr) minmax(0,.8fr) minmax(0,.9fr) minmax(0,.8fr) minmax(0,.75fr);
gap:6px 10px;align-items:center;padding:11px 4px;border-bottom:1px solid #16202B;font-size:14px}
.op-row:last-child{border-bottom:0}
.op-row.op-th{color:var(--muted);font-size:12px;padding-top:4px;padding-bottom:8px}
.op-row .m{display:contents}
.op-row .r{display:inline-grid;place-items:center;width:28px;height:28px;border-radius:9px;background:var(--panel2);border:1px solid var(--line);font-weight:700;font-size:13px}
.op-row .n b{display:block;font-size:15px;line-height:1.3}.op-row .n small{color:var(--muted);font-size:12px}
.op-row .p{font-weight:700;direction:ltr;text-align:right}
.op-row .s{text-align:center}.op-row .s b{display:block;font-size:18px;line-height:1;color:var(--c)}
.op-row .s i{display:block;height:4px;margin-top:5px;border-radius:999px;background:var(--panel2);overflow:hidden}
.op-row .s i em{display:block;height:100%;background:var(--c)}
.op-ml{display:none;color:var(--muted);font-size:11px;margin-inline-end:4px}
.op-chg{display:inline-flex;align-items:center;gap:3px;font-weight:700;direction:ltr;white-space:nowrap}
.op-chg.up{color:var(--go)}.op-chg.dn{color:var(--stop)}.op-chg.na{color:var(--muted);font-weight:500}
.op-tr{display:inline-flex;align-items:center;gap:4px;border-radius:999px;padding:2px 9px;font-size:12px;font-weight:700;white-space:nowrap;
color:var(--t);background:color-mix(in srgb,var(--t) 16%,transparent)}
/* detail card */
.op-tok{border-top:4px solid var(--c);margin-top:4px}
.op-head{display:flex;justify-content:space-between;align-items:flex-start;gap:10px;flex-wrap:wrap}
.op-head h3{margin:0;display:flex;align-items:center;gap:8px;flex-wrap:wrap}
.op-rank{display:inline-grid;place-items:center;min-width:30px;height:30px;border-radius:10px;background:var(--panel2);border:1px solid var(--line);font-size:15px}
.op-sym{color:var(--muted);font-size:14px;font-weight:600;direction:ltr}
.op-score{text-align:center;min-width:84px;padding:8px 10px;border-radius:12px;background:var(--panel2);border:1px solid var(--line)}
.op-score b{display:block;font-size:28px;line-height:1;color:var(--c)}.op-score small{color:var(--muted);font-size:11.5px}
.op-tags{display:flex;gap:6px;flex-wrap:wrap;margin-top:8px}
.op-tag{display:inline-block;border-radius:999px;padding:2px 10px;font-size:12px;font-weight:700;color:var(--t);
background:color-mix(in srgb,var(--t) 18%,transparent);white-space:nowrap}
.op-sec{margin-top:16px}
.op-sec>h4{display:flex;justify-content:space-between;align-items:baseline;gap:8px;margin:0 0 8px;padding-bottom:6px;border-bottom:1px solid var(--line);
font-size:13.5px;color:var(--ink);font-weight:700}
.op-sec>h4 small{color:var(--muted);font-weight:500;font-size:11.5px;direction:ltr}
.op-two{display:grid;grid-template-columns:1.1fr 1fr;gap:10px}
.op-box{background:var(--panel2);border:1px solid var(--line);border-radius:12px;padding:12px 14px;min-width:0}
.op-px b{display:block;font-size:30px;line-height:1.15;direction:ltr;text-align:right}
.op-px .op-chg{font-size:15px}
.op-px small{display:block;color:var(--muted);font-size:12px;margin-top:6px;line-height:1.6}
.op-spark{display:block;width:100%;height:46px;margin-top:8px}
.op-trend{display:grid;gap:8px}
.op-trend p{margin:0;color:var(--muted);font-size:12.5px;line-height:1.6}
.op-mini{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:6px}
.op-mini div{text-align:center;border-radius:10px;background:var(--panel);border:1px solid var(--line);padding:6px 4px}
.op-mini span{display:block;color:var(--muted);font-size:11px}
.op-pl{display:grid;grid-template-columns:repeat(5,minmax(0,1fr));gap:8px}
.op-pl>div{background:var(--panel2);border:1px solid var(--line);border-radius:12px;padding:9px 10px;min-width:0}
.op-pl>div.mine{border-color:color-mix(in srgb,var(--steady) 60%,var(--line))}
.op-pl>div>span{display:block;color:var(--muted);font-size:11.5px;line-height:1.4}
.op-pl>div>b{display:block;font-size:17px;margin-top:2px}
.op-pl em{display:inline-block;font-style:normal;font-size:11px;font-weight:700;border-radius:999px;padding:1px 8px;margin-top:4px}
.op-pl em.up{color:var(--go);background:color-mix(in srgb,var(--go) 16%,transparent)}
.op-pl em.dn{color:var(--stop);background:color-mix(in srgb,var(--stop) 16%,transparent)}
.op-pl small{display:block;color:var(--muted);font-size:10.5px;margin-top:3px}
.op-facts{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:8px}
.op-facts>div{background:var(--panel2);border:1px solid var(--line);border-radius:12px;padding:8px 10px;min-width:0}
.op-facts>div>span{display:block;color:var(--muted);font-size:11.5px;line-height:1.4}.op-facts b{font-size:15px}
.op-facts i{display:block;font-style:normal;color:var(--muted);font-size:10.5px;margin-top:2px;overflow-wrap:anywhere}
.op-parts{display:grid;gap:7px}
.op-part{display:grid;grid-template-columns:170px minmax(0,1fr) 52px;gap:8px;align-items:center;font-size:13px}
.op-part>span:first-child{color:var(--muted)}.op-part>span:last-child{direction:ltr;text-align:left}
.op-bar{height:8px;border-radius:999px;background:var(--panel2);border:1px solid var(--line);overflow:hidden}.op-bar i{display:block;height:100%;background:var(--c)}
.op-cols{display:grid;grid-template-columns:1fr 1fr;gap:10px}
.op-cols>div{background:var(--panel2);border:1px solid var(--line);border-radius:12px;padding:10px 12px;font-size:13.5px;line-height:1.7}
.op-cols h5{margin:0 0 4px;font-size:12.5px;color:var(--muted);font-weight:600}.op-cols ul{margin:0;padding-inline-start:18px}
.op-kill{display:grid;grid-template-columns:1fr 1fr;gap:8px}
.op-kill>div{display:grid;grid-template-columns:minmax(0,1fr) auto;gap:4px 10px;align-items:center;background:var(--panel2);border:1px solid var(--line);border-radius:12px;padding:9px 12px;font-size:13.5px}
.op-kill small{grid-column:1/-1;color:var(--muted);font-size:12px}
.op-cool{margin-top:16px;padding:11px 14px;border-radius:12px;border:1px dashed var(--line);background:var(--panel2);font-size:13.5px;line-height:1.75}
.op-cool.on{border-style:solid;border-color:color-mix(in srgb,var(--steady) 60%,var(--line))}
.op-cool.ready{border-style:solid;border-color:color-mix(in srgb,var(--go) 60%,var(--line));background:color-mix(in srgb,var(--go) 8%,var(--panel2))}
.op-cool .no{display:block;margin-top:4px;color:var(--warn);font-weight:700}
.op-list{display:grid;gap:6px;margin-top:10px}
.op-list>div{display:grid;grid-template-columns:minmax(0,1fr) auto;gap:2px 10px;background:var(--panel2);border:1px solid var(--line);border-radius:12px;padding:9px 12px;font-size:13.5px}
.op-list small{grid-column:1/-1;color:var(--muted);font-size:12.5px;line-height:1.6}
.op-src{margin-top:12px;color:var(--muted);font-size:11.5px;line-height:1.6}
.op-h{margin:18px 0 8px;font-size:15px;font-weight:700;color:var(--ink)}
.op-row .op-why{grid-column:2/-1;color:var(--muted);font-size:12px;line-height:1.5}
[data-testid="stExpander"] .rr-card{padding:14px 14px;margin-bottom:8px}
[data-testid="stExpander"] details summary p{font-weight:600}
@media (max-width:640px){
.op-sum{grid-template-columns:repeat(3,minmax(0,1fr))}.op-sum b{font-size:18px}
.op-row.op-th{display:none}
.op-row{grid-template-columns:30px minmax(0,1fr) auto;gap:6px 10px;padding:12px 2px}
.op-row .r{grid-row:1/3;align-self:start}.op-row .n{grid-column:2;grid-row:1}.op-row .s{grid-column:3;grid-row:1}
.op-row .m{display:flex;flex-wrap:wrap;align-items:center;gap:4px 12px;grid-column:2/4;grid-row:2;font-size:13px}
.op-ml{display:inline}
.op-row .op-why{grid-row:3}
.op-two,.op-cols,.op-kill{grid-template-columns:1fr}
.op-pl{grid-template-columns:repeat(2,minmax(0,1fr))}
.op-facts{grid-template-columns:repeat(2,minmax(0,1fr))}
.op-part{grid-template-columns:118px minmax(0,1fr) 44px;font-size:12.5px}
.op-px b{font-size:26px}
}
</style>"""

VERDICT_COLOR = {"research": "#2BD67B", "watch": "#4DA3FF", "watch_only": "#FFB020", "reject": "#FF5A5F"}
TREND_COLOR = {"up": "#2BD67B", "down": "#FF5A5F", "side": "#FFB020", None: "#9AA8B6"}
TREND_GLYPH = {"up": "▲", "down": "▼", "side": "◆", None: "•"}
STATE = {"ok": ("سليم", "#2BD67B"), "near": ("قريب", "#FFB020"), "hit": ("مُفعّل", "#FF5A5F"), None: ("غير متحقق", "#9AA8B6")}
COOL_TAG = {"cooling": ("تبريد", "#4DA3FF"), "ready": ("مؤهلة لكتابة تعديل", "#2BD67B"),
            "failed": ("لم تعد مؤهلة", "#FF5A5F"), "gone": ("غير موجودة", "#9AA8B6")}
NO_BUY_TEXT = "الشراء غير ممكن حتى يبلغ رصيد الخانة 150$"
NO_BUY = NO_BUY_TEXT.replace("$", "&#36;")


# ------------------------------------------------------------------ formatting
def _n(text) -> str:
    return _NUMS.sub(lambda m: f'<span class="num">{m.group(0)}</span>', escape(str(text))).replace("$", "&#36;")


def money(v) -> str:
    if v is None:
        return "—"
    a = abs(v)
    for size, unit in ((1e12, "T"), (1e9, "B"), (1e6, "M"), (1e3, "K")):
        if a >= size:
            x = v / size
            return f"${x:,.1f}{unit}" if abs(x) < 100 else f"${x:,.0f}{unit}"
    return f"${v:,.0f}"


def price(v) -> str:
    if v is None:
        return "—"
    if v >= 1000:
        return f"${v:,.0f}"
    if v >= 1:
        return f"${v:,.2f}"
    if v >= 0.01:
        return f"${v:.4f}"
    return f"${v:.4g}"


def pct(v, signed=True, digits=0) -> str:
    if v is None:
        return "—"
    x = v * 100
    if abs(x) < 0.5 * 10 ** -digits:
        x = 0.0
    return f"{x:+,.{digits}f}%" if signed and x else f"{x:,.{digits}f}%"


def chg(v, digits=1) -> str:
    """▲ 2.3% in green, ▼ 4.1% in red, — when unknown."""
    if v is None:
        return '<span class="op-chg na">—</span>'
    x = v * 100
    if abs(x) < 0.05:
        return '<span class="op-chg na">0%</span>'
    up = x > 0
    return f'<span class="op-chg {"up" if up else "dn"}">{"▲" if up else "▼"} {abs(x):,.{digits}f}%</span>'


def _usd(text: str) -> str:
    return escape(text).replace("$", "&#36;")


def _tag(text, color) -> str:
    return f'<span class="op-tag" style="--t:{color}">{escape(text)}</span>'


def _trend_chip(tr: dict) -> str:
    return (f'<span class="op-tr" style="--t:{TREND_COLOR[tr["key"]]}">{TREND_GLYPH[tr["key"]]} '
            f'{escape(tr["label"])}</span>')


def _fact(label, value, src=None) -> str:
    return f'<div><span>{escape(label)}</span><b>{_n(value)}</b>' + (f"<i>{escape(src)}</i>" if src else "") + "</div>"


def _clock(dt) -> str:
    """'16 ديسمبر 2026 · <13:00> بتوقيت النرويج' with the time kept in one left-to-right piece."""
    stamp = local_stamp(dt)
    if stamp == "—":
        return "—"
    day, _, clock = stamp.partition(" · ")
    return f'{escape(day)} · <span class="num">{clock}</span> {LOCAL_LABEL}'


def _time_only(dt) -> str:
    stamp = local_stamp(dt, with_date=False)
    return "—" if stamp == "—" else f'<span class="num">{stamp}</span>'


def notice(text: str) -> str:
    return f'<p class="op-ban">{_n(text)}</p>'


def unavailable(reason: str) -> str:
    return (f'<div class="rr rr-card op-hero"><div class="op-top"><h3>أفضل 10 فرص جديدة</h3><span class="op-pill">بحثي فقط</span></div>'
            f'<p class="cap">{escape(reason)}</p></div>')


# ------------------------------------------------------------------ header
FRIENDLY = {
    "DefiLlama /summary/fees": "تاريخ الإيراد (DefiLlama)", "DefiLlama /protocols": "التدقيقات وTVL (DefiLlama)",
    "DefiLlama /lite/protocols2": "TVL قبل شهر (DefiLlama)", "DefiLlama /hacks": "سجل الثغرات (DefiLlama)",
    "CoinGecko /coins/markets": "الأسعار والقيمة السوقية (CoinGecko)", "CoinGecko /coins/{id}/market_chart": "تاريخ الأسعار (CoinGecko)",
    "Kraken AssetPairs": "قائمة Kraken", "Coinbase Exchange products": "قائمة Coinbase",
}


def _errors_text(errors: list[str]) -> str:
    seen, parts = set(), []
    for e in errors:
        src, _, rest = e.partition(":")
        if src in seen:
            continue
        seen.add(src)
        name = FRIENDLY.get(src, src)
        rest = rest.strip()
        parts.append(f"{name}: تعذر {rest} بروتوكولاً" if " من " in rest else name)
    return "، ".join(parts)


def key_note(state: str | None, where: str | None = None) -> str:
    """What the reader sees about CG_API_KEY: missing, found after the last scan, or typed inside a section."""
    if state == "missing":
        return ('<div class="sc-warn strong"><b>مفتاح CoinGecko غير موجود في Secrets</b>، فلا تاريخ سعر ولا تضخم مقاس، '
                'وكل العملات «مراقبة فقط». في Manage app ← Settings ← Secrets اكتب هذا في <b>أول سطر من الملف</b>، '
                'قبل أي قسم مثل [portfolio]، ثم Save:'
                '<code style="display:block;direction:ltr;text-align:left;margin-top:8px;padding:8px 10px;border-radius:8px;'
                'background:var(--panel);font-size:13px">CG_API_KEY = "CG-…"</code></div>')
    if state == "rescanning":
        return ('<div class="op-ban">وجدت المفتاح الآن، لكن آخر فحص جرى قبل إضافته. أعدت الفحص في الخلفية '
                '(نحو دقيقتين)، وتظهر النتائج الكاملة هنا تلقائياً.</div>')
    if state == "nested" and where:
        return (f'<p class="sc-warn">المفتاح موجود داخل قسم [{escape(where)}] ويعمل، لكن الأوضح نقله إلى أول ملف Secrets '
                'قبل أي قسم.</p>')
    return ""


def intro_card(out: dict, hr_cash, now: datetime, key_state: str | None = None, key_where: str | None = None) -> str:
    c = out.get("counts", {})
    as_of = out.get("as_of")
    nxt = None
    try:
        nxt = datetime.fromisoformat(as_of) + timedelta(seconds=21600)
    except (TypeError, ValueError):
        pass
    boxes = (("فُحص", c.get("universe")), ("اجتاز كل البوابات", c.get("eligible")), ("مراقبة فقط", c.get("watch")),
             ("مرفوض", c.get("rejected")), ("اكتمال البيانات", pct(out.get("coverage"), signed=False)))
    tiles = "".join(f'<div><span>{escape(a)}</span><b>{_n("—" if b is None else b)}</b></div>' for a, b in boxes)
    cash = "" if hr_cash is None else f" · رصيد خانتك الآن <b>{_n(money(hr_cash))}</b>"
    if key_state is None and not out.get("cg_key"):
        key_state = "missing"
    key = key_note(key_state, key_where)
    errs = "" if not out.get("errors") else (
        '<p class="sc-warn">بيانات لم ترد في آخر فحص، وحقولها «غير متحقق» لا «محايدة»: '
        + _n(_errors_text(out["errors"])) + ".</p>")
    return (f'<div class="rr rr-card op-hero"><div class="op-top"><div><h3>أفضل 10 فرص جديدة</h3>'
            f'<p class="cap">لخانة المخاطرة العالية · من أعلى 200 بروتوكول بإيراد 30 يوماً بعد بوابات العمر والإيراد والتضخم '
            f'والسيولة والتدقيق</p></div><span class="op-pill">بحثي فقط · ليس توصية</span></div>'
            f'<div class="op-status"><span>آخر فحص: <b>{_clock(as_of)}</b> ({escape(ago_ar(as_of, now))})</span>'
            f'<span>الفحص التالي نحو <b>{_time_only(nxt)}</b></span><span>الأسعار تتحدث كل 30 ثانية</span></div>'
            f'<div class="op-sum">{tiles}</div>'
            f'<div class="op-rule"><b>القاعدة:</b> لا شراء من هذا التبويب. المرشح يدخل تبريد 30 يوماً ثم يُعاد فحصه، '
            f'والشراء إن حدث فضمن خانة المخاطرة العالية (5%) فقط. {NO_BUY}{cash}.</div>{key}{errs}</div>')


# ------------------------------------------------------------------ ranking board
def _one_year(t: dict):
    rows = [r for r in opps.pnl(t) if r["label"] == "قبل سنة"]
    return rows[0]["value"] if rows else None


def board_card(tokens: list[dict]) -> str:
    if not tokens:
        return ""
    head = ('<div class="op-row op-th"><span>#</span><span>العملة</span><span>السعر</span><span>24 ساعة</span>'
            '<span>الاتجاه</span><span>لو اشتريت قبل سنة</span><span style="text-align:center">النتيجة</span></div>')
    rows = []
    for t in tokens:
        color = VERDICT_COLOR.get(t.get("verdict"), "#4DA3FF")
        tr = opps.trend(t)
        score = t.get("score") or 0
        rows.append(
            f'<div class="op-row" style="--c:{color}"><span class="r">{t.get("rank") or "·"}</span>'
            f'<span class="n"><b>{escape(t.get("name") or "")}</b><small><span class="op-sym">{escape(t.get("symbol") or "")}</span>'
            f' · {escape(t.get("verdict_text") or "")}</small></span>'
            f'<span class="m"><span class="p">{_usd(price(t.get("price")))}</span>'
            f'<span><small class="op-ml">24 ساعة</small>{chg(t.get("chg_24h"))}</span>'
            f'<span>{_trend_chip(tr)}</span>'
            f'<span><small class="op-ml">قبل سنة</small>{chg(_one_year(t), 0)}</span></span>'
            f'<span class="s"><b>{_n(format(score, ".0f"))}</b><i><em style="width:{min(100, score):.0f}%"></em></i></span></div>')
    return (f'<div class="rr rr-card"><h3>الترتيب</h3><p class="cap">أولوية بحث وليست عائداً متوقعاً. السعر والتغير مباشران من CoinGecko؛ '
            f'الاتجاه من متوسطي 50 و200 يوم. افتح أي عملة تحت الجدول لتفاصيلها.</p><div class="op-board">{head}{"".join(rows)}</div></div>')


# ------------------------------------------------------------------ detail card
def _spark(t: dict) -> str:
    px = list((t.get("px") or [])[-90:])
    if t.get("price_live") and t.get("price") and px:
        px[-1] = t["price"]
    if len(px) < 10:
        return ""
    lo, hi = min(px), max(px)
    span = (hi - lo) or hi or 1
    w, h = 300, 46
    pts = " ".join(f"{i * w / (len(px) - 1):.1f},{h - 3 - (v - lo) / span * (h - 6):.1f}" for i, v in enumerate(px))
    color = "#2BD67B" if px[-1] >= px[0] else "#FF5A5F"
    return (f'<svg class="op-spark" viewBox="0 0 {w} {h}" preserveAspectRatio="none" aria-label="سعر 90 يوماً">'
            f'<polyline points="{pts}" fill="none" stroke="{color}" stroke-width="2" vector-effect="non-scaling-stroke"/></svg>')


def _price_box(t: dict) -> str:
    when = _clock(t.get("price_time")) if t.get("price_time") else "—"
    basis = "مباشر من شريط الأسعار" if t.get("price_live") else "من آخر فحص"
    return (f'<div class="op-box op-px"><b>{_usd(price(t.get("price")))}</b>{chg(t.get("chg_24h"), 2)} '
            f'<span style="color:var(--muted);font-size:12.5px">خلال 24 ساعة</span>'
            f'{_spark(t)}<small>آخر سعر: {when} · {basis}<br>الخط: آخر 90 يوماً</small></div>')


def _trend_box(t: dict) -> str:
    tr = opps.trend(t)
    c90 = t.get("price_chg_90")
    mini = "".join(f'<div><span>{escape(a)}</span>{chg(b)}</div>' for a, b in
                   (("7 أيام", t.get("chg_7d")), ("30 يوماً", t.get("chg_30d") if t.get("chg_30d") is not None else t.get("hist_chg_30")),
                    ("90 يوماً", c90)))
    ma = []
    if t.get("vs_ma50") is not None:
        ma.append(f"عن متوسط 50 يوماً {pct(t['vs_ma50'])}")
    if t.get("vs_ma200") is not None:
        ma.append(f"عن متوسط 200 يوم {pct(t['vs_ma200'])}")
    return (f'<div class="op-box op-trend"><div>{_trend_chip(tr)}</div><p>{escape(tr["why"])}</p>'
            f'<div class="op-mini">{mini}</div>' + (f'<p>{_n(" · ".join(ma))}</p>' if ma else "") + "</div>")


def _pnl_box(t: dict, cool: dict | None) -> str:
    cells = []
    for r in opps.pnl(t, cool):
        v = r["value"]
        badge = ""
        if v is not None and not r.get("ath"):
            badge = '<em class="up">ربح</em>' if v > 0.0005 else '<em class="dn">خسارة</em>' if v < -0.0005 else ""
        sub = f'<small>{escape(ar_date(r["day"]))}</small>' if r.get("day") else ""
        cells.append(f'<div class="{"mine" if r.get("mine") else ""}"><span>{escape(r["label"])}</span>'
                     f'<b>{_n(pct(v, digits=1))}</b>{badge}{sub}</div>')
    return f'<div class="op-pl">{"".join(cells)}</div>'


def _thesis(t: dict) -> list[str]:
    out = []
    if t.get("hr30"):
        out.append(f"يعيد للحائزين {money(t['hr30'])} في 30 يوماً"
                   + (f"، أي {pct(t.get('hr_yield'), signed=False, digits=1)} سنوياً من قيمته السوقية." if t.get("hr_yield") else "."))
    if t.get("net_yield") is not None:
        out.append(f"العائد الصافي بعد التضخم المقاس {pct(t['net_yield'], digits=1)} سنوياً.")
    if t.get("fresh"):
        out.append(f"انعطاف إيراد: آخر 90 يوماً {t['inflection']:.2f}x مما قبلها.")
    elif t.get("inflection") is not None:
        out.append(f"الإيراد مستقر نسبياً: آخر 90 يوماً {t['inflection']:.2f}x مما قبلها.")
    comp = t.get("compression")
    if comp is not None and comp < 0.85:
        out.append("السعر هبط أكثر من الإيراد في 90 يوماً: مضاعف السعر إلى الرسوم انضغط (سؤال بحث، لا إشارة).")
    if t.get("months_ok") is not None:
        out.append(f"{t['months_ok']} من آخر 6 أشهر كان إيرادها نصف المتوسط أو أكثر.")
    return out[:4]


def _sec(title: str, body: str, src: str = "") -> str:
    return f'<div class="op-sec"><h4><span>{escape(title)}</span>' + (f"<small>{escape(src)}</small>" if src else "") + f"</h4>{body}</div>"


def detail_card(t: dict, cool: dict | None, hr_cash, today: date) -> str:
    color = VERDICT_COLOR.get(t.get("verdict"), "#4DA3FF")
    tags = [_tag(t.get("verdict_text") or "", color)]
    if t.get("fresh"):
        tags.append(_tag("انعطاف إيراد", "#4DA3FF"))
    if t.get("category"):
        tags.append(_tag(t["category"], "#9AA8B6"))
    if t.get("audited") is True:
        tags.append(_tag("مُدقّق أمنياً", "#9AA8B6"))
    ratio = t["mc"] / t["fdv"] if t.get("mc") and t.get("fdv") else None
    listed = " · ".join(x for x, on in (("Kraken", t.get("kraken")), ("Coinbase", t.get("coinbase"))) if on) or "غير مدرج"
    fundamentals = "".join((
        _fact("إيراد 30 يوماً", money(t.get("rev30")), "DefiLlama"),
        _fact("للحائزين 30 يوماً", money(t.get("hr30")), "DefiLlama"),
        _fact("عائد الحائزين/سنة", pct(t.get("hr_yield"), signed=False, digits=1), "÷ القيمة السوقية"),
        _fact("انعطاف الإيراد", "—" if t.get("inflection") is None else f"{t['inflection']:.2f}x", "90 ÷ 90–180 يوماً"),
        _fact("الإيراد 90 يوماً", pct(t.get("rev_chg_90")), "مقابل الـ90 قبلها"),
        _fact("عمر الإيراد", "—" if t.get("age_days") is None else f"{t['age_days'] // 30} شهراً", "DefiLlama"),
    ))
    valuation = "".join((
        _fact("العائد الصافي/سنة", pct(t.get("net_yield"), digits=1), "عائد الحائزين − التضخم"),
        _fact("التضخم المقاس/سنة", pct(t.get("dilution"), digits=1), "القيمة ÷ السعر، 180 يوماً"),
        _fact("السعر ÷ الرسوم السنوية", "—" if t.get("pf") is None else f"{t['pf']:.1f}x", "CoinGecko + DefiLlama"),
        _fact("القيمة السوقية", money(t.get("mc")), "CoinGecko"),
        _fact("المخففة بالكامل", money(t.get("fdv")), "CoinGecko"),
        _fact("المتداول ÷ المخفف", pct(ratio, signed=False), "CoinGecko"),
    ))
    liquidity = "".join((
        _fact("حجم 24 ساعة", money(t.get("volume")), "CoinGecko"),
        _fact("الحجم ÷ القيمة", pct(t.get("vol_mc"), signed=False, digits=1), "الصحي 0.5%–30%"),
        _fact("الإدراج", listed, "مطابقة بالرمز"),
    ))
    got = t.get("parts") or {}
    parts = "".join(
        f'<div class="op-part"><span>{escape(opps.PART_NAMES[k])}</span><div class="op-bar"><i style="width:'
        f'{100 * got.get(k, 0) / m:.0f}%"></i></div><span>{_n(format(got.get(k, 0), ".0f") + "/" + str(m))}</span></div>'
        for k, m in opps.PART_MAX.items())
    score = format(t.get("score") or 0, ".0f")
    thesis = "".join(f"<li>{_n(x)}</li>" for x in _thesis(t)) or "<li>—</li>"
    bear = "".join(f"<li>{_n(x)}</li>" for x in t.get("bear") or [])
    kills = "".join(
        f'<div><span>{escape(k["name"])}</span>{_tag(STATE[k["state"]][0], STATE[k["state"]][1])}'
        f'<small>الآن: {_n(k["now"] or "غير متحقق")}</small></div>' for k in t.get("kills") or [])
    rank = f'<span class="op-rank">{t["rank"]}</span>' if t.get("rank") else ""
    watch = f'<p class="sc-warn">{escape(t["watch_reason"])}</p>' if t.get("watch_reason") else ""
    return (f'<div class="rr rr-card op-tok" style="--c:{color}"><div class="op-head"><div><h3>{rank}{escape(t.get("name") or "")}'
            f'<span class="op-sym">{escape(t.get("symbol") or "")}</span></h3><div class="op-tags">{"".join(tags)}</div></div>'
            f'<div class="op-score"><b>{_n(score)}</b><small>من 100 · أولوية بحث</small></div></div>{watch}'
            + _sec("السعر والاتجاه", f'<div class="op-two">{_price_box(t)}{_trend_box(t)}</div>', "CoinGecko")
            + _sec("ربح أو خسارة اليوم لمن اشترى…", _pnl_box(t, cool), "على السعر الحالي")
            + _sec("الإيراد", f'<div class="op-facts">{fundamentals}</div>')
            + _sec("التقييم والتضخم", f'<div class="op-facts">{valuation}</div>')
            + _sec("السيولة والإدراج", f'<div class="op-facts">{liquidity}</div>')
            + _sec(f"النتيجة {score} من 100", f'<div class="op-parts">{parts}</div>', "نسبية بين المرشحين")
            + _sec("الحجة", f'<div class="op-cols"><div><h5>لماذا اجتاز</h5><ul>{thesis}</ul></div>'
                            f'<div><h5>الحجة المضادة</h5><ul>{bear}</ul></div></div>')
            + _sec("مفاتيح الإيقاف الأربعة", f'<div class="op-kill">{kills}</div>', "أي واحد منها = خروج إن ملكتها")
            + cool_box(t, cool, hr_cash, today)
            + f'<p class="op-src">CoinGecko: {escape(t.get("gecko") or "")} · DefiLlama: {escape(t.get("slug") or "")}</p></div>')


# backwards name
token_card = detail_card


# ------------------------------------------------------------------ cooling
def cool_state(t: dict | None, start: str, today: date, start_price: float | None = None) -> dict:
    """Where a cooled token stands today: still cooling, eligible to write an amendment, or no longer eligible."""
    c = opps.cooling(start, today)
    c["price"] = start_price
    ends = ar_date(c["ends"])
    if not c["done"]:
        c.update(state="cooling", text=f"اليوم {c['day']} من 30 · ينتهي {ends}.")
    elif t is None:
        c.update(state="gone", text="انتهى التبريد، لكن العملة ليست في نتائج فحص اليوم (خرجت من النطاق أو البيانات ناقصة).")
    elif t.get("reject"):
        c.update(state="failed", text=f"انتهى التبريد وأعادت الأداة الفحص: لم تعد مؤهلة ({t['reject']}).")
    elif t.get("verdict") == "research":
        c.update(state="ready", text="انتهى التبريد وأعادت الأداة الفحص: «مؤهلة لكتابة تعديل» على خطتك.")
    else:
        c.update(state="failed", text=f"انتهى التبريد وأعادت الأداة الفحص: الحكم اليوم «{t.get('verdict_text') or 'مراقبة'}»، "
                                      "فلا تعديل الآن.")
    return c


def cool_box(t: dict, cool: dict | None, hr_cash, today: date) -> str:
    low = hr_cash is None or hr_cash < opps.HR_BUY_AT
    no = f'<span class="no">{NO_BUY}.</span>' if low else (
        f'<span>رصيد الخانة {_n(money(hr_cash))}: الحد الأدنى للشراء متحقق، والشراء يبقى قرارك بعد كتابة التعديل.</span>')
    if not cool:
        return (f'<div class="op-cool"><b>التبريد لم يبدأ.</b> الزر تحت هذه البطاقة يحفظ تاريخ اليوم وسعره في رابط محفظتك، '
                f'وبعد 30 يوماً تعيد الأداة الفحص.{no}</div>')
    return (f'<div class="op-cool {"ready" if cool["state"] == "ready" else "on"}"><b>التبريد:</b> بدأ {escape(ar_date(cool["start"]))} · '
            f'{_n(cool["text"])}{no}</div>')


def cooling_card(rows: list[tuple[str, dict, dict | None]], hr_cash) -> str:
    if not rows:
        return ""
    items = []
    for gid, c, t in rows:
        t = t or {}
        since = None
        if t.get("price"):
            start_px = c.get("price") or opps.price_on(t, c["start"])
            since = t["price"] / start_px - 1 if start_px else None
        px = f'{_usd(price(t.get("price")))} · منذ البدء {chg(since)}' if t.get("price") else ""
        items.append(
            f'<div><span><b>{escape(t.get("name") or gid)}</b> <span class="op-sym">{escape(t.get("symbol") or "")}</span></span>'
            f'{_tag(*COOL_TAG[c["state"]])}<small>بدأ {escape(ar_date(c["start"]))} · {_n(c["text"])}'
            + (f"<br>{px}" if px else "") + "</small></div>")
    low = hr_cash is None or hr_cash < opps.HR_BUY_AT
    return (f'<div class="rr rr-card"><h3>قائمة التبريد</h3><p class="cap">محفوظة في رابط محفظتك. «مؤهلة لكتابة تعديل» '
            f'تعني أن تكتب التعديل وتعتمده بقواعد دستورك، لا أن تشتري الآن.</p><div class="op-list">{"".join(items)}</div>'
            + (f'<p class="op-ban">{NO_BUY}.</p>' if low else "") + "</div>")


def list_card(title: str, cap: str, rows: list[dict], field: str) -> str:
    if not rows:
        return ""
    items = "".join(
        f'<div><span><b>{escape(r.get("name") or "")}</b> <span class="op-sym">{escape(r.get("symbol") or "")}</span></span>'
        f'<span>{_n(money(r.get("rev30")))}<small style="display:inline;margin-inline-start:4px">إيراد 30 يوماً</small></span>'
        f'<small>{_n(r.get(field) or "")}</small></div>' for r in rows)
    return f'<div class="rr rr-card"><h3>{escape(title)}</h3><p class="cap">{escape(cap)}</p><div class="op-list">{items}</div></div>'


def watch_card(rows: list[dict]) -> str:
    """Watch only: passed the reject gates but miss a core field or an audit. Price, move and trend still shown."""
    if not rows:
        return ""
    items = []
    for t in rows:
        tr = opps.trend(t)
        items.append(
            f'<div class="op-row" style="--c:#FFB020"><span class="r">·</span>'
            f'<span class="n"><b>{escape(t.get("name") or "")}</b><small><span class="op-sym">{escape(t.get("symbol") or "")}</span>'
            f' · إيراد 30 يوماً {_n(money(t.get("rev30")))}</small></span>'
            f'<span class="m"><span class="p">{_usd(price(t.get("price")))}</span>'
            f'<span><small class="op-ml">24 ساعة</small>{chg(t.get("chg_24h"))}</span><span>{_trend_chip(tr)}</span>'
            f'<span><small class="op-ml">قبل سنة</small>{chg(t.get("chg_1y"), 0)}</span></span>'
            f'<span class="s"><b>{_n(format(t.get("score") or 0, ".0f"))}</b></span>'
            f'<small class="op-why">{_n(t.get("watch_reason") or "")}</small></div>')
    return (f'<div class="rr rr-card"><h3>مراقبة فقط</h3><p class="cap">اجتازت بوابات الرفض لكن ينقصها حقل أساسي أو تدقيق أمني، '
            f'فلا تدخل العشرة الأوائل حتى تكتمل.</p><div class="op-board">{"".join(items)}</div></div>')


def heading(text: str) -> str:
    return f'<div class="rr op-h">{escape(text)}</div>'


def method() -> str:
    gates = (
        "النطاق: أعلى 200 بروتوكول بإيراد 30 يوماً (DefiLlama)، مجمّعة حسب البروتوكول الأم، بلا منصات مركزية ولا مُصدري عملات مستقرة ولا مشتقات التخزين السائل ولا سلاسل، وبلا BTC وETH وSOL وLINK.",
        "العمر شرط دخول: 6 أشهر إيراد على الأقل. والحداثة تُقاس بانعطاف الإيراد: آخر 90 يوماً ÷ الـ90 قبلها، و1.3x أو أكثر = انعطاف.",
        "رفض: لا عائد للحائزين، رسوم 30 يوماً أقل من 50 ألف دولار، ثغرة خلال 90 يوماً، هبوط TVL بنسبة 40% في 30 يوماً، حجم أقل من 500 ألف دولار، الحجم ÷ القيمة أكبر من 100% أو أقل من 0.1%، المتداول أقل من 15% من المخفف.",
        "التضخم المقاس: المعروض المتداول = القيمة السوقية ÷ السعر لكل يوم من تاريخ CoinGecko، ونموه في 180 يوماً محولاً إلى نسبة سنوية. العائد الصافي = عائد الحائزين السنوي ÷ القيمة السوقية − التضخم؛ سالب = رفض.",
        "بوابة التباعد: هبوط الإيراد أكثر من 30% في 90 يوماً مع هبوط السعر = سكين ساقطة (رفض). هبوط السعر مع ثبات الإيراد = تقييم انضغط (سؤال بحث).",
        "بوابة التغطية: كل حقل أساسي يحمل مصدره؛ أي حقل ناقص = «مراقبة فقط»، لأن «غير متحقق» ليس «محايداً». وبوابة التدقيق: لا تدقيق معلن على DefiLlama = مراقبة فقط.",
        "النتيجة من 100: الإيراد والعائد 30، اقتصاد الرمز 20، جودة الإيراد 15، السيولة والإدراج 15، التقييم والتباعد 10، الانعطاف 10. النسب مئينية داخل المرشحين، فهي ترتيب نسبي لا قيمة مطلقة.",
        "«بحث معمّق بعد التبريد» = 60 من 100 أو أكثر مع اجتياز كل البوابات. ما دون ذلك «مراقبة».",
    )
    reading = (
        "الاتجاه: «صاعد» حين يكون السعر فوق متوسطي 50 و200 يوم والمتوسط القصير فوق الطويل، و«هابط» حين يكون العكس في الثلاثة، وغير ذلك «متذبذب».",
        "ربح أو خسارة: نتيجة من اشترى قبل شهر أو 3 أشهر أو سنة لو باع بالسعر الحالي، ومنذ يوم بدء تبريدك. هذا وصف لما حدث، لا توقع.",
        "السعر الحالي يأتي مع شريط الأسعار كل 30 ثانية؛ قبل أول تحديث له يظهر سعر آخر فحص مع وقته.",
        "كل الأوقات بتوقيت النرويج.",
    )
    limits = (
        "لا يوجد اختبار تاريخي عادل لهذا الفحص: العملات الميتة تختفي من البيانات (انحياز البقاء)، فالترتيب أولوية بحث وليس عائداً متوقعاً.",
        "جداول فك القفل ونسب المطلعين في DefiLlama مدفوعة، فالأداة تستعمل بدلاً منها المتداول ÷ المخفف والتضخم المقاس فعلاً.",
        "الإدراج في Kraken وCoinbase يُطابق بالرمز، وقد يتشابه رمزان لعملتين مختلفتين: تحقق يدوياً قبل أي خطوة.",
        "مفاتيح الإيقاف تُحسب من آخر فحص (كل 6 ساعات)، وعتبة «قريب» تحذير مبكر وليست قاعدة خروج.",
    )

    def block(title, items, tag="ul"):
        return f'<h3 style="margin-top:12px">{title}</h3><{tag}>' + "".join(f"<li>{_n(x)}</li>" for x in items) + f"</{tag}>"

    return ('<div class="rr rr-card">' + block("البوابات بالترتيب", gates, "ol") + block("كيف تقرأ البطاقة", reading)
            + block("حدود الطريقة", limits) + "</div>")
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
# A key typed under the [portfolio] section (TOML puts every line after a [section] header inside it) is found too.
SECRET_KEYS = ("COINGECKO_DEMO_API_KEY", "CG_API_KEY", "SOSOVALUE_API_KEY", "FRED_API_KEY")
SECRET_WHERE: dict[str, str] = {}


def _find_secret(name: str):
    try:
        if name in st.secrets:
            return str(st.secrets[name]).strip(), "top"
        for section, value in st.secrets.items():
            if hasattr(value, "keys") and name in value:
                return str(value[name]).strip(), str(section)
    except Exception:  # noqa: BLE001 - no secrets file is fine
        pass
    return None, None


for _key in SECRET_KEYS:
    _value, _where = _find_secret(_key)
    if _value:
        os.environ[_key] = _value
        SECRET_WHERE[_key] = _where

from radar import config, cycles, feed, lab, opps, risk, scenarios, sources, store, ui, ui_bonds, ui_cycles, ui_lab, ui_opps, ui_scenarios, ui_v51, v51  # noqa: E402
from radar.cache import DiskCache  # noqa: E402
from radar.collect import CORE_KEYS, CYCLE_KEYS, collect_all  # noqa: E402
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


def liquidity_chart(liq: dict, btc: list) -> None:
    net = liq.get("net") or []
    if len(net) < 20:
        return
    import plotly.graph_objects as go

    net = [p for p in net if p[0] >= cycles.shift(net[-1][0], -900)]
    at_btc = cycles._At(btc)
    x = [d for d, _ in net]
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=x, y=[v for _, v in net], name="السيولة الأمريكية الصافية", line=dict(color="#4DA3FF", width=2.2),
                             hovertemplate="$%{y:.2f}T<extra>السيولة</extra>"))
    fig.add_trace(go.Scatter(x=x, y=[at_btc(d) for d in x], name="البيتكوين", yaxis="y2", line=dict(color="#F7931A", width=1.6),
                             hovertemplate="$%{y:,.0f}<extra>BTC</extra>"))
    fig.update_layout(**DARK, height=380, title=_title("صافي السيولة الأمريكية (تريليون $) مقابل البيتكوين"),
                      xaxis=dict(gridcolor="#1F2B38"), yaxis=dict(gridcolor="#1F2B38", tickprefix="$", ticksuffix="T"),
                      yaxis2=dict(overlaying="y", side="left", type="log", showgrid=False, tickprefix="$", tickformat="~s"))
    show(fig)


def gold_chart(gld: dict) -> None:
    ratio = gld.get("ratio") or []
    if len(ratio) < 250:
        return
    import plotly.graph_objects as go

    ma = cycles.rolling_mean([v for _, v in ratio], 200)
    keep = [i for i, (d, _) in enumerate(ratio) if d >= cycles.shift(ratio[-1][0], -1460)]
    x = [ratio[i][0] for i in keep]
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=x, y=[ratio[i][1] for i in keep], name="أونصات ذهب لكل بيتكوين", line=dict(color="#E8C35A", width=1.8),
                             hovertemplate="%{y:.1f} أونصة<extra></extra>"))
    fig.add_trace(go.Scatter(x=x, y=[ma[i] for i in keep], name="متوسط 200 يوم", line=dict(color="#93A3B5", width=1.4, dash="dot"),
                             hovertemplate="%{y:.1f}<extra>200 يوم</extra>"))
    fig.update_layout(**DARK, height=360, title=_title("كم أونصة ذهب يشتري بيتكوين واحد"),
                      xaxis=dict(gridcolor="#1F2B38"), yaxis=dict(gridcolor="#1F2B38"))
    show(fig)


def miners_chart(mine: dict) -> None:
    days, ma30, ma60 = mine.get("days") or [], mine.get("ma30") or [], mine.get("ma60") or []
    if len(days) < 90:
        return
    import plotly.graph_objects as go

    keep = [i for i, d in enumerate(days) if d >= cycles.shift(days[-1], -365) and ma60[i] is not None]
    x = [days[i] for i in keep]
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=x, y=[ma60[i] / 1e6 for i in keep], name="متوسط 60 يوماً", line=dict(color="#93A3B5", width=1.6),
                             hovertemplate="%{y:,.0f} EH/s<extra>60 يوماً</extra>"))
    fig.add_trace(go.Scatter(x=x, y=[ma30[i] / 1e6 for i in keep], name="متوسط 30 يوماً", line=dict(color="#22D3A0", width=2),
                             hovertemplate="%{y:,.0f} EH/s<extra>30 يوماً</extra>"))
    fig.update_layout(**DARK, height=340, title=_title("أشرطة معدل التجزئة: 30 يوماً تحت 60 = استسلام المعدّنين"),
                      xaxis=dict(gridcolor="#1F2B38"), yaxis=dict(gridcolor="#1F2B38", ticksuffix=" EH/s"))
    show(fig)


SCEN_ANCHORS = (("realized", "السعر المحقق", "#C9D4DF", "dot"), ("b_trigger", "حد الشرط ب", "#FFB020", "dash"),
                ("thesis", "خط موت الفرضية", "#FF5A5F", "dash"), ("ma200", "متوسط 200 يوم", "#B48CFF", "dot"))


def _rgba(hex_color: str, alpha: float) -> str:
    h = hex_color.lstrip("#")
    return f"rgba({int(h[0:2], 16)},{int(h[2:4], 16)},{int(h[4:6], 16)},{alpha})"


def _scenario_base(fig, sc: dict, p: dict, history_days: int) -> None:
    hist = sc["closes"][-history_days:]
    fig.add_trace(go_scatter(x=[d for d, _ in hist], y=[v for _, v in hist], name="آخر الأسعار", mode="lines",
                             line=dict(color="#C9D4DF", width=1.6), hovertemplate="$%{y:,.0f}<extra></extra>"))
    for key, name, color, dash in SCEN_ANCHORS:
        lvl = sc["anchors"].get(key)
        if lvl:
            fig.add_hline(y=lvl, line=dict(color=color, width=1, dash=dash), annotation_text=f"{name} ${lvl:,.0f}",
                          annotation_position="top left", annotation_font=dict(size=11, color=color))


def go_scatter(**kw):
    import plotly.graph_objects as go

    return go.Scatter(**kw)


def _band(fig, x, lo, hi, color, alpha, name):
    fig.add_trace(go_scatter(x=x, y=hi, mode="lines", line=dict(width=0), hoverinfo="skip", showlegend=False))
    fig.add_trace(go_scatter(x=x, y=lo, mode="lines", line=dict(width=0), fill="tonexty", fillcolor=_rgba(color, alpha),
                             name=name, hoverinfo="skip"))


def _history_days(sc: dict) -> int:
    return {90: 120, 365: 365, 1095: 730}.get(sc["horizon"], 120)


def _halving_mark(fig, sc: dict, halving: str | None) -> None:
    """The next halving, when it falls inside the horizon (a shape and a label: add_vline mislabels date axes)."""
    if not halving or not sc["hz"].get("cycle"):
        return
    end = cycles.shift(sc["data_end"], sc["horizon"])
    if not (sc["data_end"] < halving <= end):
        return
    fig.add_shape(type="line", x0=halving, x1=halving, yref="paper", y0=0, y1=1,
                  line=dict(color="#F7931A", width=1, dash="dot"))
    fig.add_annotation(x=halving, y=1, yref="paper", text="التنصيف القادم (تقديري)", showarrow=False,
                       font=dict(size=11, color="#F7931A"), yanchor="bottom")


def scenario_fan_chart(sc: dict | None, p: dict | None, halving: str | None = None) -> None:
    if not sc or not p:
        return
    import plotly.graph_objects as go

    x = [sc["data_end"]] + p["days"]
    fan = {q: [p["spot"]] + v for q, v in p["fan"].items()}
    fig = go.Figure()
    _scenario_base(fig, sc, p, _history_days(sc))
    _halving_mark(fig, sc, halving)
    _band(fig, x, fan[10], fan[90], "#4DA3FF", 0.14, "80% من المسارات")
    _band(fig, x, fan[25], fan[75], "#4DA3FF", 0.30, "50% من المسارات")
    fig.add_trace(go.Scatter(x=x, y=fan[50], name="الوسيط", mode="lines", line=dict(color="#4DA3FF", width=2.4),
                             hovertemplate="$%{y:,.0f}<extra>الوسيط</extra>"))
    fig.update_layout(**{**DARK, "legend": dict(orientation="h", x=1, xanchor="right", y=-0.12, yanchor="top")},
                      height=430, title=_title(f"أين تقع الأسعار {sc['hz']['after']}: كل المسارات"),
                      xaxis=dict(gridcolor="#1F2B38"), yaxis=dict(type="log", gridcolor="#1F2B38", tickprefix="$", tickformat="~s"))
    show(fig)


def scenario_chart(sc: dict | None, p: dict | None, key: str, halving: str | None = None) -> None:
    if not sc or not p:
        return
    s = next((x for x in p["scen"] if x["key"] == key), None)
    if not s or not s.get("band"):
        return
    import plotly.graph_objects as go

    color = ui_scenarios.COLORS[key]
    x = [sc["data_end"]] + p["days"]
    band = {q: [p["spot"]] + v for q, v in s["band"].items()}
    fig = go.Figure()
    _scenario_base(fig, sc, p, _history_days(sc))
    _halving_mark(fig, sc, halving)
    _band(fig, x, band[25], band[75], color, 0.22, "نصف مسارات السيناريو")
    fig.add_trace(go.Scatter(x=x, y=band[50], name="المسار الوسيط", mode="lines", line=dict(color=color, width=2.6),
                             hovertemplate="$%{y:,.0f}<extra></extra>"))
    fig.update_layout(**{**DARK, "legend": dict(orientation="h", x=1, xanchor="right", y=-0.14, yanchor="top")},
                      height=330, title=_title(f"السيناريو {s['name']} · {s['p'] * 100:.0f}%"),
                      xaxis=dict(gridcolor="#1F2B38"), yaxis=dict(type="log", gridcolor="#1F2B38", tickprefix="$", tickformat="~s"))
    show(fig)


@st.cache_resource
def _scenario_store() -> dict:
    return {}


@st.cache_resource
def _opps_memo() -> dict:
    return {}


def opps_tab(data: dict, portfolio: dict | None, now: datetime, prices: dict) -> None:
    """New opportunities: research only. The cooling list lives in the portfolio link (field "watch")."""
    today = now.date()
    hr_cash = v51.num((portfolio or {}).get("hr_cash")) if portfolio else None
    f = data.get("opps")
    out = f.payload if f is not None and f.ok and isinstance(f.payload, dict) else None
    if out is None:
        html(ui_opps.unavailable("الفحص يعمل في الخلفية لأول مرة (نحو دقيقتين)، وتظهر النتائج هنا تلقائياً."
                                 if f is None or f.error == "still loading" else
                                 "تعذر الفحص الآن: مصادر DefiLlama أو CoinGecko لم ترد. تُعاد المحاولة تلقائياً."))
    else:
        key_now = bool(os.environ.get("CG_API_KEY"))
        where = SECRET_WHERE.get("CG_API_KEY")
        state = None if out.get("cg_key") else "missing"
        if key_now and not out.get("cg_key"):
            # the key was added after this scan: scan again once, in the background
            memo = _opps_memo()
            if memo.get("rescan_for") != out.get("as_of"):
                memo["rescan_for"] = out.get("as_of")
                collect_all(get_cache(), force=True, keys=["opps"], wait=0.5)
            state = "rescanning"
        elif key_now and where and where != "top":
            state = "nested"
        html(ui_opps.intro_card(out, hr_cash, now, state, where))
    if st.button("تحديث الفحص ↻", key="opps_refresh", use_container_width=True,
                 help="يعيد الفحص كاملاً في الخلفية (نحو دقيقتين)؛ الفحص يتجدد وحده كل 6 ساعات"):
        collect_all(get_cache(), force=True, keys=["opps"], wait=1.0)
        st.session_state["opps_msg"] = "بدأ الفحص من جديد في الخلفية؛ تظهر النتائج هنا خلال دقيقتين."
    msg = st.session_state.pop("opps_msg", None)
    if msg:
        html(ui_opps.notice(msg))
    if out is None:
        return
    watch = opps.parse_watch((portfolio or {}).get("watch"))
    # live prices for the board, the cards and the cooling list ride the price bar's CoinGecko call
    shown = [t.get("gecko") for t in (out.get("top") or []) + (out.get("more") or []) + (out.get("watch") or [])
             if t.get("gecko")]
    sources.EXTRA_IDS[:] = list(dict.fromkeys(shown + list(watch)))[:40]
    coins_f = data.get("coins")
    live_at = coins_f.fetched_at if coins_f is not None and coins_f.ok else None

    def live(t: dict | None) -> dict | None:
        return None if t is None else opps.with_live(t, prices.get(t.get("gecko")), live_at)

    found = {t.get("gecko"): t for key in ("rejected", "watch", "more", "top") for t in out.get(key) or [] if t.get("gecko")}
    cools = {gid: ui_opps.cool_state(found.get(gid), w["start"], today, w.get("price")) for gid, w in watch.items()}
    top = [live(t) for t in out.get("top") or []]

    def set_watch(items: dict) -> None:
        save_portfolio({**portfolio, "watch": opps.format_watch(items)})
        st.rerun()

    if not top:
        html(ui_opps.unavailable("لا عملة اجتازت كل البوابات في فحص اليوم. هذا مقبول: الفحص يرفض أكثر مما يقبل."))
    else:
        html(ui_opps.board_card(top))
        html(ui_opps.heading("التفاصيل"))
    for t in top:
        gid = t.get("gecko")
        state = cools.get(gid)
        mark = " · ❄ تبريد" if state else ""
        with st.expander(f"المرتبة {t.get('rank')} · {t.get('name')} ({t.get('symbol') or gid}) · النتيجة {t.get('score') or 0:.0f} من 100{mark}"):
            html(ui_opps.detail_card(t, state, hr_cash, today))
            if not portfolio:
                st.caption("احفظ محفظتك أولاً في تبويب «محفظتي» ليُحفظ التبريد في رابطك.")
            elif gid in watch:
                if st.button("إزالة من التبريد", key=f"uncool_{gid}", use_container_width=True):
                    set_watch({k: v for k, v in watch.items() if k != gid})
            elif st.button(f"❄ ابدأ التبريد 30 يوماً · {t.get('symbol') or gid}", key=f"cool_{gid}", use_container_width=True):
                low = hr_cash is None or hr_cash < opps.HR_BUY_AT
                st.session_state["opps_msg"] = (f"بدأ تبريد {t.get('name') or gid} اليوم، وتعيد الأداة فحصه بعد 30 يوماً. "
                                                + (ui_opps.NO_BUY_TEXT + "." if low else "الشراء يبقى قرارك بعد كتابة التعديل."))
                set_watch({**watch, gid: {"start": today.isoformat(), "price": t.get("price")}})
    rows = [(gid, c, live(found.get(gid))) for gid, c in cools.items()]
    html(ui_opps.cooling_card(rows, hr_cash))
    for gid, c, t in rows:
        if gid not in {x.get("gecko") for x in top} and st.button(
                f"إزالة {(t or {}).get('symbol') or gid} من التبريد", key=f"uncool_list_{gid}", use_container_width=True):
            set_watch({k: v for k, v in watch.items() if k != gid})
    html(ui_opps.watch_card([live(t) for t in out.get("watch") or []]))
    with st.expander("المرفوضة: أبرز 10 وأسباب رفضها"):
        html(ui_opps.list_card("المرفوضة", "مرتبة حسب إيراد 30 يوماً.", out.get("rejected") or [], "reject"))
        html(ui_opps.list_card("خارج النطاق", "مستبعدة بالتعريف لا بالجودة.", out.get("excluded") or [], "reason"))
    with st.expander("كيف يعمل الفحص وكيف تقرأ البطاقة"):
        html(ui_opps.method())


def run_scenarios(data: dict, horizon: int) -> dict | None:
    """The engine runs once per new daily close and horizon (one to two seconds); the live price only moves the start."""
    long_rows = feed._payload(data, "btc_long")
    if not long_rows:
        return None
    key = (str(long_rows[-1][0]), len(long_rows))
    store_ = _scenario_store()
    if store_.get("key") != key:
        store_.clear()
        store_["key"] = key
    if horizon not in store_:
        with st.spinner("حساب السيناريوهات…"):
            try:
                store_[horizon] = scenarios.run(long_rows, horizon)
            except Exception:  # noqa: BLE001 - a bad history leaves the tab with its explanation
                store_[horizon] = None
    return store_[horizon]


def backtest_chart(bt: dict | None) -> None:
    if not bt or not bt.get("tranches"):
        return
    import plotly.graph_objects as go

    series = bt["series"]
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=[d for d, _ in series], y=[v for _, v in series], name="البيتكوين", mode="lines",
                             line=dict(color="#C9D4DF", width=1.3), hovertemplate="$%{y:,.0f}<extra></extra>"))
    groups = (("بعد سنة: ربح", "#22D3A0", lambda t: t["r365"] is not None and t["r365"] >= 0),
              ("بعد سنة: خسارة", "#FF5D6C", lambda t: t["r365"] is not None and t["r365"] < 0),
              ("لم تكتمل السنة", "#FFB020", lambda t: t["r365"] is None))
    for name, color, test in groups:
        ts = [t for t in bt["tranches"] if test(t)]
        if ts:
            fig.add_trace(go.Scatter(x=[t["date"] for t in ts], y=[t["price"] for t in ts], name=name, mode="markers",
                                     marker=dict(color=color, size=9, line=dict(color="#05080C", width=1)),
                                     hovertemplate="%{x}<br>$%{y:,.0f}<extra>دفعة</extra>"))
    fig.update_layout(**DARK, height=420, title=_title("كل دفعة كانت ستُصرف بقواعد دستورك منذ 2010"),
                      xaxis=dict(gridcolor="#1F2B38"), yaxis=dict(type="log", gridcolor="#1F2B38", tickprefix="$", tickformat="~s"))
    show(fig)


@st.cache_resource
def _backtest_store() -> dict:
    return {}


def bond_chart(b: dict) -> None:
    c = b.get("curve") or {}
    if len(c.get("y10") or []) < 20:
        return
    import plotly.graph_objects as go

    end = c["y10"][-1][0]
    start = cycles.shift(end, -730)
    fig = go.Figure()
    lines = (("y2", "سنتان", "#4DA3FF", "solid"), ("y10", "10 سنوات", "#F7931A", "solid"), ("y30", "30 سنة", "#B48CFF", "solid"))
    for key, name, color, dash in lines:
        pts = [(d, v) for d, v in c.get(key) or [] if d >= start]
        if pts:
            fig.add_trace(go.Scatter(x=[d for d, _ in pts], y=[v for _, v in pts], name=name, mode="lines",
                                     line=dict(color=color, width=1.6, dash=dash), hovertemplate="%{y:.2f}%<extra>" + name + "</extra>"))
    for series, name, color in ((b.get("real_series"), "الحقيقي 10 سنوات", "#22D3A0"),
                                (b.get("be_series"), "التضخم المتوقع", "#93A3B5")):
        pts = [(d, v) for d, v in series or [] if d >= start]
        if pts:
            fig.add_trace(go.Scatter(x=[d for d, _ in pts], y=[v for _, v in pts], name=name, mode="lines",
                                     line=dict(color=color, width=1.3, dash="dot"), hovertemplate="%{y:.2f}%<extra>" + name + "</extra>"))
    fig.update_layout(**DARK, height=380, title=_title("عوائد الخزانة الأمريكية والعائد الحقيقي والتضخم المتوقع (%)"),
                      xaxis=dict(gridcolor="#1F2B38"), yaxis=dict(gridcolor="#1F2B38", ticksuffix="%"))
    show(fig)


def lab_chart(period: dict | None) -> None:
    if not period:
        return
    import plotly.graph_objects as go

    colors = {"dca": "#C9D4DF", "constitution": "#F7931A", "mvrv": "#22D3A0", "trend": "#4DA3FF",
              "voltarget": "#B48CFF", "takeprofit": "#FFB020", "bondbrake": "#FF5D6C", "realtilt": "#5EE6FF"}
    fig = go.Figure()
    for r in period["results"]:
        fig.add_trace(go.Scatter(x=[d for d, _ in r["index"]], y=[v for _, v in r["index"]], name=r["name"], mode="lines",
                                 line=dict(color=colors.get(r["key"], "#93A3B5"), width=1.8 if r["key"] == "constitution" else 1.3),
                                 hovertemplate="%{y:.2f}x<extra>" + r["name"] + "</extra>"))
    fig.update_layout(**DARK, height=420, title=_title("نمو دولار واحد بقي في كل استراتيجية (مقياس لوغاريتمي)"),
                      xaxis=dict(gridcolor="#1F2B38"), yaxis=dict(type="log", gridcolor="#1F2B38", ticksuffix="x"))
    show(fig)


def run_lab(data: dict) -> dict | None:
    long_rows = feed._payload(data, "btc_long")
    fng_all = feed._payload(data, "fng_all")
    if not long_rows:
        return None
    bond_inputs = {"real": feed._payload(data, "real_hist"), "credit": feed._payload(data, "credit"),
                   "move": feed._payload(data, "move")}
    stamp = tuple((v[-1][0], len(v)) if v else None for v in bond_inputs.values())
    key = ("lab", long_rows[-1][0], len(long_rows), fng_all[-1][0] if fng_all else None, stamp)
    store_ = _backtest_store()
    if key not in store_:
        for old in [k for k in store_ if k and k[0] == "lab"]:
            store_.pop(old)
        store_[key] = lab.lab(long_rows, fng_all or [], bond_inputs)
    return store_[key]


def sizing_tool(default_account: float | None, price: float | None) -> None:
    with st.expander("حاسبة حجم الصفقة (قاعدة المخاطرة الثابتة)"):
        a, b = st.columns(2)
        with a:
            account = st.number_input("حجم الحساب ($)", min_value=0.0, value=float(round(default_account or 10_000)),
                                      step=100.0, format="%.0f")
            entry = st.number_input("سعر الدخول ($)", min_value=0.0, value=float(round(price or 50_000)), step=100.0,
                                    format="%.0f")
        with b:
            risk_pct = st.number_input("المخاطرة في الصفقة (% من الحساب)", min_value=0.1, value=1.0, step=0.25,
                                       format="%.2f")
            stop = st.number_input("سعر وقف الخسارة ($)", min_value=0.0, value=float(round((price or 50_000) * 0.9)),
                                   step=100.0, format="%.0f")
        html(ui_lab.sizing_result(risk.position_size(account, risk_pct, entry, stop)))


def run_backtest(data: dict) -> dict | None:
    """The full replay takes a fraction of a second; it is kept until new history arrives."""
    long_rows = feed._payload(data, "btc_long")
    fng_all = feed._payload(data, "fng_all")
    if not long_rows:
        return None
    key = (long_rows[-1][0], len(long_rows), fng_all[-1][0] if fng_all else None, len(fng_all or []))
    store_ = _backtest_store()
    if key not in store_:
        for old in [k for k in store_ if k and k[0] != "lab"]:
            store_.pop(old)
        store_[key] = cycles.backtest(long_rows, fng_all or [])
    return store_[key]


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
        return {k: saved[k] for k in saved if k in v51.PORTFOLIO_FIELDS}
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
            save_portfolio(v51.stamp_portfolio(p, new, datetime.now(UTC).date().isoformat()))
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
html(ui_cycles.CSS)
html(ui_lab.CSS)
html(ui_scenarios.CSS)
html(ui_opps.CSS)
for _flag, _mode in (("bridge_save", "save"), ("bridge_clear", "clear")):
    if st.session_state.get(_flag):
        bridge(_mode, st.session_state.pop(_flag) if _mode == "save" else "")
        st.session_state.pop(_flag, None)


@st.fragment(run_every=config.TICKER_SECONDS)
def price_bar() -> None:
    data = collect_all(get_cache(), keys=["coins"], wait=5)
    coins = data["coins"]
    html(ui_v51.ticker(coins.payload or {}, coins if coins.ok else None))


TABS = (("today", "اليوم"), ("account_balance_wallet", "محفظتي"), ("cycle", "الدورات"), ("account_balance", "السندات"),
        ("query_stats", "السيناريوهات"), ("travel_explore", "فرص جديدة"), ("science", "مختبر الاستراتيجيات"), ("history", "اختبار تاريخي"),
        ("map", "خريطة الأسعار"), ("insights", "المؤشرات والرسوم"), ("database", "المصادر"))


def tab_labels() -> list[str]:
    """Tab names with a Material icon each; plain names on a Streamlit too old to draw icons in labels."""
    try:
        major, minor = (int(x) for x in str(getattr(st, "__version__", "0.0")).split(".")[:2])
        icons = (major, minor) >= (1, 36)
    except ValueError:
        icons = False
    return [f":material/{icon}: {name}" if icons else name for icon, name in TABS]


@st.fragment(run_every=config.REFRESH_SECONDS)
def dashboard() -> None:
    head, action = st.columns([5, 1], vertical_alignment="bottom")
    with action:
        force = st.button("تحديث الآن ↻", key="refresh", help="يطلب كل المصادر من جديد")

    if force:
        with st.spinner("جلب البيانات من جديد…"):
            data = collect_all(get_cache(), force=True, keys=CORE_KEYS, background=CYCLE_KEYS)
    else:
        data = collect_all(get_cache(), keys=CORE_KEYS, background=CYCLE_KEYS)
    now = datetime.now(UTC)
    metrics, ctx = build_metrics(data, now)
    signal = decide(metrics)
    phase = cycle_phase(ctx)

    portfolio = load_portfolio()
    rows = feed.daily_rows(data)
    stables = feed.stablecoins(data)
    prices = feed.prices(data)
    btc = {"price": ctx.get("price"), "ma200": ctx.get("ma200d"), "ma200w": ctx.get("ma200w")}
    alts_daily = data.get("alts")
    res = v51.evaluate(rows, feed.cpi_months(data), stables, portfolio, prices, btc, now,
                       alts_daily.payload if alts_daily and alts_daily.ok and isinstance(alts_daily.payload, dict) else None)
    derivs_f = data.get("derivs")
    derivs = derivs_f.payload if derivs_f and derivs_f.ok else None
    cyc = cycles.build(data, ctx, res["feed"], stables, feed.cpi_months(data), prices)
    bt = run_backtest(data)
    lab_out = run_lab(data)
    alts_f = data.get("alts")
    weights, w_source, left_out = risk.weights_from(res["holdings"] if portfolio else None)
    port_value = res["summary"].get("value_usd") if portfolio else None
    rk = risk.analyse(cyc["btc"], alts_f.payload if alts_f and alts_f.ok else None, weights,
                      port_value, res["summary"].get("usdnok"))
    loading = [k for k in CYCLE_KEYS if data.get(k) is not None and data[k].error == "still loading"]

    with head:
        html(ui.header(data, now))

    tabs = st.tabs(tab_labels())
    with tabs[0]:
        html(ui_v51.rule_card(res["rules"], res["feed"], ctx.get("price")))
        html(ui_cycles.strip(cyc["compass"]))
        left, right = st.columns([1, 1.25], gap="medium")
        with left:
            html(ui_v51.conditions_card(res["rules"], res["feed"]))
        with right:
            html(ui_v51.buy_card(res["dca"]))
        html(ui_v51.switches_card(res["rules"], res["feed"], stables))
        html(ui_v51.manual_card(res["rules"], bool(portfolio)))
        if portfolio and st.button("✓ راجعت الفحوص اليدوية اليوم", key="manual_checked", use_container_width=True):
            save_portfolio({**portfolio, "manual_check": now.date().isoformat()})
            st.rerun()
    with tabs[1]:
        html(ui_v51.portfolio_card(res["summary"], res["holdings"], res["feed"], bool(portfolio), res["rules"]))
        portfolio_form(portfolio)
        html(ui_lab.risk_card(rk, w_source, left_out))
        sizing_tool(port_value, ctx.get("price"))
    with tabs[2]:
        if loading:
            st.caption(f"ما زالت {len(loading)} من مصادر الدورات تُحمّل للمرة الأولى، وتظهر تلقائياً خلال دقيقتين.")
        html(ui_cycles.compass_card(cyc["compass"]))
        html(ui_cycles.clock_card(cyc["clock"], cyc["economy"]))
        html(ui_cycles.liquidity_card(cyc["liquidity"]))
        liquidity_chart(cyc["liquidity"], cyc["btc"])
        left, right = st.columns(2, gap="medium")
        with left:
            html(ui_cycles.economy_card(cyc["economy"]))
        with right:
            html(ui_cycles.risk_card(cyc["risk"]))
        html(ui_cycles.gold_card(cyc["gold"]))
        gold_chart(cyc["gold"])
        html(ui_cycles.miners_card(cyc["miners"]))
        miners_chart(cyc["miners"])
    with tabs[3]:
        html(ui_bonds.bond_card(cyc["bonds"]))
        bond_chart(cyc["bonds"])
    with tabs[4]:
        horizon = st.radio("المدى", [1095, 365, 90], index=0, horizontal=True, key="scen_horizon",
                           format_func=lambda h: scenarios.HORIZONS[h]["label"])
        sc = run_scenarios(data, horizon)
        if sc is None:
            html(ui_scenarios.unavailable(
                "تاريخ البيتكوين الطويل ما زال يُحمّل، ويظهر هذا التبويب تلقائياً خلال دقيقتين."
                if feed._payload(data, "btc_long") is None else "لا يكفي التاريخ المتاح لبناء السيناريوهات على هذا المدى."))
        else:
            btc_h = next((h for h in res["holdings"] if h["key"] == "btc"), None) if portfolio else None
            cost = btc_h.get("avg_cost") if btc_h else None
            ladder = [(f"ladder{m}", f"سلم الخروج {m}x لمتوسط تكلفتك", cost * m, False) for m in v51.PLAN["ladder"]] if cost else []
            scp = scenarios.at_price(sc, ctx.get("price"), ladder)
            posts = scenarios.signposts(res["feed"], stables, cyc["bonds"], cyc["liquidity"], ctx.get("price"),
                                        sc["anchors"].get("ma200"))
            eta = ctx.get("next_halving_eta")
            halving = eta.date().isoformat() if hasattr(eta, "date") else None
            html(ui_scenarios.intro_card(scp, sc))
            scenario_fan_chart(sc, scp, halving)
            for item in scp["scen"]:
                html(ui_scenarios.scenario_card(item, posts, sc))
                scenario_chart(sc, scp, item["key"], halving)
            html(ui_scenarios.levels_card(scp, sc))
            html(ui_scenarios.signposts_card(posts, sc))
            html(ui_scenarios.analogs_card(sc))
            html(ui_scenarios.validation_card(sc["validation"], sc))
            with st.expander("كيف تُحسب السيناريوهات"):
                html(ui_scenarios.method(sc))
    with tabs[5]:
        opps_tab(data, portfolio, now, prices)
    with tabs[6]:
        html(ui_lab.lab_intro())
        if lab_out:
            starts = list(lab_out)
            pick = st.radio("الفترة", starts, index=0, horizontal=True, key="lab_period",
                            format_func=lambda k: lab_out[k]["label"])
            html(ui_lab.lab_results(lab_out.get(pick)))
            html(ui_bonds.lab_verdict(lab_out.get(pick)))
            lab_chart(lab_out.get(pick))
        else:
            html(ui_lab.lab_results(None))
        html(ui_lab.evidence())
    with tabs[7]:
        html(ui_cycles.backtest_card(bt))
        backtest_chart(bt)
        if bt:
            with st.expander(f"كل الدفعات ({len(bt['tranches'])})"):
                html(ui_cycles.tranche_table(bt))
    with tabs[8]:
        html(ui_v51.levels_card(res["levels"]))
    with tabs[9]:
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
        st.markdown("#### الرسوم")
        realized_chart(rows)
        price_chart(ctx)
        fng = data.get("fng_hist")
        bars_chart((fng.payload or [])[-120:] if fng and fng.ok else [], "الخوف والطمع اليومي (الأحمر تحت 15، حد الشرط أ)",
                   "", line=v51.PLAN["fng_max"], red_below=v51.PLAN["fng_max"])
        etf = data.get("etf")
        bars_chart((etf.payload or [])[-90:] if etf and etf.ok else [], "صافي تدفق صناديق BTC الفورية اليومي (مليون $)",
                   "M$", scale=1e-6, red_below=0)
    with tabs[10]:
        html(ui_v51.feed_sources(res["feed"], data))
        html(ui_cycles.cycle_sources(data))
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
