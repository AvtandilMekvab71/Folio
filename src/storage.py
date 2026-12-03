from pathlib import Path
import sqlite3
from typing import Optional

DB_PATH = Path("data/folio_agent.db")


def get_conn() -> sqlite3.Connection:
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db() -> None:
    with get_conn() as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS watchlist (
                chat_id INTEGER NOT NULL,
                ticker TEXT NOT NULL,
                threshold_pct REAL NOT NULL DEFAULT 2.0,
                last_alert_price REAL,
                last_alert_at TEXT,
                PRIMARY KEY (chat_id, ticker)
            )
            """
        )
        conn.commit()


def add_watch(chat_id: int, ticker: str, threshold_pct: float = 2.0) -> None:
    ticker = ticker.upper().strip()
    with get_conn() as conn:
        conn.execute(
            """
            INSERT INTO watchlist (chat_id, ticker, threshold_pct)
            VALUES (?, ?, ?)
            ON CONFLICT(chat_id, ticker)
            DO UPDATE SET threshold_pct = excluded.threshold_pct
            """,
            (chat_id, ticker, abs(threshold_pct)),
        )
        conn.commit()


def remove_watch(chat_id: int, ticker: str) -> bool:
    ticker = ticker.upper().strip()
    with get_conn() as conn:
        cur = conn.execute(
            "DELETE FROM watchlist WHERE chat_id = ? AND ticker = ?",
            (chat_id, ticker),
        )
        conn.commit()
        return cur.rowcount > 0


def list_watches(chat_id: Optional[int] = None) -> list[sqlite3.Row]:
    with get_conn() as conn:
        if chat_id is None:
            return conn.execute("SELECT * FROM watchlist").fetchall()
        return conn.execute(
            "SELECT * FROM watchlist WHERE chat_id = ? ORDER BY ticker",
            (chat_id,),
        ).fetchall()


def update_alert_state(chat_id: int, ticker: str, price: float, iso_now: str) -> None:
    with get_conn() as conn:
        conn.execute(
            """
            UPDATE watchlist
            SET last_alert_price = ?, last_alert_at = ?
            WHERE chat_id = ? AND ticker = ?
            """,
            (price, iso_now, chat_id, ticker.upper()),
        )
        conn.commit()
