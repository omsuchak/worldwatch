import json
import sqlite3
import threading
from datetime import datetime, timedelta, timezone
from typing import Optional

from .config import DB_PATH

_lock = threading.Lock()

SCHEMA = """
CREATE TABLE IF NOT EXISTS events (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    ts TEXT NOT NULL,
    cam_id TEXT NOT NULL,
    cam_name TEXT NOT NULL,
    type TEXT NOT NULL,
    label TEXT NOT NULL,
    caption TEXT NOT NULL,
    confidence REAL NOT NULL,
    place TEXT NOT NULL,
    country TEXT NOT NULL,
    lat REAL NOT NULL,
    lon REAL NOT NULL,
    thumb TEXT,
    page_url TEXT,
    details TEXT
);
CREATE INDEX IF NOT EXISTS idx_events_type ON events(type);
CREATE INDEX IF NOT EXISTS idx_events_cam ON events(cam_id);
CREATE TABLE IF NOT EXISTS cam_status (
    cam_id TEXT PRIMARY KEY,
    last_checked TEXT,
    online INTEGER,
    weather TEXT,
    sun_elevation REAL
);
"""


def connect() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.executescript(SCHEMA)
    return conn


_conn = connect()


def insert_event(e: dict) -> int:
    cols = ["ts", "cam_id", "cam_name", "type", "label", "caption", "confidence", "place", "country",
            "lat", "lon", "thumb", "page_url", "details"]
    row = {**e, "details": json.dumps(e.get("details") or {})}
    with _lock:
        cur = _conn.execute(
            f"INSERT INTO events ({','.join(cols)}) VALUES ({','.join('?' for _ in cols)})",
            [row.get(c) for c in cols],
        )
        _conn.commit()
        return int(cur.lastrowid)


def upsert_status(cam_id: str, ts: str, online: bool, weather: Optional[str], sun: Optional[float]) -> None:
    with _lock:
        _conn.execute(
            "INSERT INTO cam_status (cam_id, last_checked, online, weather, sun_elevation) VALUES (?,?,?,?,?) "
            "ON CONFLICT(cam_id) DO UPDATE SET last_checked=excluded.last_checked, online=excluded.online, "
            "weather=excluded.weather, sun_elevation=excluded.sun_elevation",
            (cam_id, ts, int(online), weather, sun),
        )
        _conn.commit()


def _row(r: sqlite3.Row) -> dict:
    d = dict(r)
    d["details"] = json.loads(d["details"] or "{}")
    return d


def query_events(types: list[str] | None = None, q: str | None = None, country: str | None = None,
                 cam_id: str | None = None, after_id: int | None = None, before_id: int | None = None,
                 limit: int = 50) -> list[dict]:
    where, args = [], []
    if types:
        where.append(f"type IN ({','.join('?' for _ in types)})")
        args += types
    if q:
        like = f"%{q.lower()}%"
        where.append("(lower(label) LIKE ? OR lower(caption) LIKE ? OR lower(place) LIKE ? "
                     "OR lower(cam_name) LIKE ? OR lower(country) LIKE ?)")
        args += [like] * 5
    if country:
        where.append("country = ?")
        args.append(country.upper())
    if cam_id:
        where.append("cam_id = ?")
        args.append(cam_id)
    if after_id is not None:
        where.append("id > ?")
        args.append(after_id)
    if before_id is not None:
        where.append("id < ?")
        args.append(before_id)
    sql = "SELECT * FROM events"
    if where:
        sql += " WHERE " + " AND ".join(where)
    sql += " ORDER BY id DESC LIMIT ?"
    args.append(max(1, min(limit, 200)))
    with _lock:
        return [_row(r) for r in _conn.execute(sql, args).fetchall()]


def facets() -> dict:
    with _lock:
        types = {r["type"]: r["n"] for r in _conn.execute("SELECT type, COUNT(*) n FROM events GROUP BY type")}
        countries = {r["country"]: r["n"] for r in
                     _conn.execute("SELECT country, COUNT(*) n FROM events GROUP BY country ORDER BY n DESC")}
        total = _conn.execute("SELECT COUNT(*) FROM events").fetchone()[0]
    return {"total": total, "types": types, "countries": countries}


def statuses() -> dict[str, dict]:
    with _lock:
        return {r["cam_id"]: dict(r) for r in _conn.execute("SELECT * FROM cam_status")}


def recent_events(hours: int = 6) -> list[dict]:
    cutoff = (datetime.now(timezone.utc) - timedelta(hours=hours)).isoformat(timespec="seconds")
    with _lock:
        rows = _conn.execute(
            "SELECT cam_id, type, label, ts, details FROM events WHERE ts >= ? ORDER BY id", (cutoff,)
        ).fetchall()
    return [{**dict(r), "details": json.loads(r["details"] or "{}")} for r in rows]
