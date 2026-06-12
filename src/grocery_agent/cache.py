from __future__ import annotations

import json
import sqlite3
import time
from pathlib import Path

CACHE_PATH = Path.home() / ".cache" / "grocery-prices-agent" / "prices.sqlite"
DEFAULT_TTL_SECONDS = 6 * 3600


def _db() -> sqlite3.Connection:
    CACHE_PATH.parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(CACHE_PATH)
    con.execute(
        "CREATE TABLE IF NOT EXISTS search_cache ("
        "  store TEXT NOT NULL,"
        "  query TEXT NOT NULL,"
        "  limit_n INTEGER NOT NULL,"
        "  fetched_at REAL NOT NULL,"
        "  payload TEXT NOT NULL,"
        "  PRIMARY KEY (store, query, limit_n)"
        ")"
    )
    return con


def get(store: str, query: str, limit: int, ttl: int = DEFAULT_TTL_SECONDS) -> list[dict] | None:
    with _db() as con:
        row = con.execute(
            "SELECT fetched_at, payload FROM search_cache WHERE store=? AND query=? AND limit_n=?",
            (store, query, limit),
        ).fetchone()
    if not row:
        return None
    fetched_at, payload = row
    if time.time() - fetched_at > ttl:
        return None
    return json.loads(payload)


def put(store: str, query: str, limit: int, payload: list[dict]) -> None:
    with _db() as con:
        con.execute(
            "INSERT OR REPLACE INTO search_cache(store, query, limit_n, fetched_at, payload)"
            " VALUES (?, ?, ?, ?, ?)",
            (store, query, limit, time.time(), json.dumps(payload)),
        )


def clear() -> None:
    with _db() as con:
        con.execute("DELETE FROM search_cache")
