"""Shared watchlists and disk-backed daily prices; no UI dependencies."""
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
import math
import os
import re
import sqlite3
import time

import pandas as pd
import yfinance as yf

from src import storage

TICKER_RE = re.compile(r"^[A-Z0-9.\-^=]{1,12}$")
DEFAULT_TICKERS = ["SPY", "NVDA", "ORCL", "GOOGL", "AMD"]
PERIOD_DAYS = {"1mo": 30, "3mo": 91, "6mo": 182, "1y": 365, "2y": 730}
PRICE_COLUMNS = ["Open", "High", "Low", "Close", "Volume"]


@contextmanager
def _connection():
    storage.DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(storage.DB_PATH, timeout=10.0)
    conn.row_factory = sqlite3.Row
    try:
        conn.execute("PRAGMA journal_mode=WAL;")
        with conn:
            yield conn
    finally:
        conn.close()


def resolve_chat_id() -> int:
    try:
        return int(os.getenv("DASHBOARD_CHAT_ID", ""))
    except (ValueError, TypeError):
        pass
    try:
        with _connection() as conn:
            row = conn.execute("SELECT chat_id FROM watchlist ORDER BY rowid ASC LIMIT 1").fetchone()
        return int(row[0]) if row else 0
    except sqlite3.Error:
        return 0


def _watches(chat_id):
    storage.init_db()
    return storage.list_watches(chat_id)


def sync_watchlist_tickers() -> list[str]:
    rows = _watches(resolve_chat_id())
    return [str(row["ticker"]) for row in rows] or DEFAULT_TICKERS.copy()


def add_ticker(t: str, threshold_pct: float | None = None) -> bool:
    t = t.strip().upper()
    if not TICKER_RE.fullmatch(t):
        return False
    chat_id = resolve_chat_id()
    rows = {row["ticker"]: row for row in _watches(chat_id)}
    if threshold_pct is None and t in rows:
        return False
    try:
        threshold = 2.0 if threshold_pct is None else abs(float(threshold_pct))
        if not math.isfinite(threshold):
            return False
    except (TypeError, ValueError):
        return False
    if t in rows and float(rows[t]["threshold_pct"]) == threshold:
        return False
    storage.add_watch(chat_id, t, threshold)
    return True


def remove_ticker(t: str) -> bool:
    t = t.strip().upper()
    if not TICKER_RE.fullmatch(t):
        return False
    chat_id = resolve_chat_id()
    _watches(chat_id)
    return storage.remove_watch(chat_id, t)


def _empty_prices():
    return pd.DataFrame(columns=PRICE_COLUMNS, index=pd.Index([], name="date"), dtype=float)


def _price_table(conn):
    conn.execute("""CREATE TABLE IF NOT EXISTS price_history (
        ticker TEXT NOT NULL, date TEXT NOT NULL, open REAL, high REAL,
        low REAL, close REAL, volume REAL, fetched_at REAL NOT NULL,
        PRIMARY KEY (ticker, date))""")


def get_price_history(ticker: str, period: str) -> pd.DataFrame:
    if period not in PERIOD_DAYS:
        raise ValueError(f"Unsupported period: {period}")
    cached = _empty_prices()
    start = (datetime.now(timezone.utc).date() - timedelta(days=PERIOD_DAYS[period])).isoformat()
    try:
        symbol = ticker.strip().upper()
    except Exception:
        return cached
    if not TICKER_RE.fullmatch(symbol):
        return cached
    try:
        with _connection() as conn:
            _price_table(conn)
            stats = conn.execute(
                "SELECT MIN(date), MAX(fetched_at) FROM price_history WHERE ticker=?", (symbol,)
            ).fetchone()
            cached = pd.read_sql_query(
                "SELECT date, open AS Open, high AS High, low AS Low, close AS Close, volume AS Volume "
                "FROM price_history WHERE ticker=? AND date>=? ORDER BY date",
                conn, params=(symbol, start), index_col="date",
            ).astype(float)
        slack = (datetime.fromisoformat(start) + timedelta(days=5)).date().isoformat()
        if stats[1] is not None and 0 <= time.time() - float(stats[1]) < 900 and stats[0] <= slack:
            cached.attrs["stale"] = False
            return cached
    except Exception:
        pass
    try:
        frame = yf.Ticker(symbol).history(period=period, interval="1d", auto_adjust=True)
        frame = frame.reindex(columns=PRICE_COLUMNS).astype(float).dropna(subset=["Close"])
        if frame.empty:
            raise ValueError("Empty market response")
        frame.index = pd.Index(pd.to_datetime(frame.index).strftime("%Y-%m-%d"), name="date")
        frame = frame[~frame.index.duplicated(keep="last")].sort_index()
        fetched_at = time.time()
        try:
            with _connection() as conn:
                _price_table(conn)
                conn.executemany(
                    """INSERT INTO price_history VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                    ON CONFLICT(ticker,date) DO UPDATE SET open=excluded.open, high=excluded.high,
                    low=excluded.low, close=excluded.close, volume=excluded.volume,
                    fetched_at=excluded.fetched_at""",
                    [(symbol, date, *values, fetched_at) for date, *values in frame.itertuples(name=None)],
                )
        except Exception:
            pass  # A cache write failure must not discard usable live prices.
        result = frame.loc[frame.index >= start].copy()
        result.attrs["stale"] = False
        return result
    except Exception:
        cached.attrs["stale"] = True
        return cached


def get_news(ticker: str, limit: int = 8) -> list[dict]:
    try:
        if limit <= 0:
            return []
        result = []
        for item in yf.Ticker(ticker.strip().upper()).news or []:
            content = item.get("content") or item
            provider = content.get("provider") or {}
            title = content.get("title") or item.get("title")
            url = ((content.get("canonicalUrl") or {}).get("url")
                   or (content.get("clickThroughUrl") or {}).get("url") or item.get("link"))
            if not title or not url:
                continue
            published = content.get("pubDate") or item.get("providerPublishTime") or ""
            if isinstance(published, (int, float)):
                published = datetime.fromtimestamp(published, timezone.utc).isoformat()
            result.append({"title": str(title), "publisher": provider.get("displayName") or item.get("publisher", ""),
                           "url": str(url), "published_at": str(published)})
            if len(result) >= limit:
                break
        return result
    except Exception:
        return []


def get_cache_stats() -> dict:
    try:
        with _connection() as conn:
            _price_table(conn)
            row = conn.execute("SELECT COUNT(*), MAX(fetched_at) FROM price_history").fetchone()
        return {"rows": row[0], "latest_fetched_at": row[1]}
    except Exception:
        return {"rows": 0, "latest_fetched_at": None}
