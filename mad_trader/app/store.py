"""Private, single-operator catalog. Only the server chooses file names."""
import json
import os
import sqlite3
from contextlib import contextmanager, closing
from datetime import datetime, UTC
from pathlib import Path

from ..accounting.model import encode, sha

HOME = Path(os.environ.get("MAD_HOME", Path.home() / "Library/Application Support/MAD Trader")).resolve()
if HOME.is_relative_to(Path(__file__).resolve().parents[2]):
    raise RuntimeError("Choose a private directory outside the checkout")
NAMES = ("replay", "market-data", "portfolio", "risk", "simulate", "agents", "learn")


def now():
    return datetime.now(UTC).isoformat()


@contextmanager
def db():
    HOME.mkdir(mode=0o700, parents=True, exist_ok=True)
    with closing(sqlite3.connect(HOME / "catalog.sqlite")) as c, c:
        c.row_factory = sqlite3.Row
        yield c


def initialize():
    with db() as c:
        c.executescript("""
        CREATE TABLE IF NOT EXISTS owner(id INTEGER PRIMARY KEY,salt BLOB,hash BLOB);
        CREATE TABLE IF NOT EXISTS attempts(at REAL);
        CREATE TABLE IF NOT EXISTS sessions(token TEXT PRIMARY KEY,csrf TEXT,expires REAL);
        CREATE TABLE IF NOT EXISTS commands(id TEXT PRIMARY KEY,at TEXT,actor TEXT,target TEXT,
        evidence TEXT,decision TEXT,outcome TEXT);
        CREATE TABLE IF NOT EXISTS runs(
        id TEXT PRIMARY KEY, kind TEXT, state TEXT, progress INTEGER, created TEXT,
        source TEXT, digest TEXT, data TEXT, receipt TEXT, requested TEXT);
        CREATE TABLE IF NOT EXISTS drafts(id TEXT PRIMARY KEY, kind TEXT, body TEXT);
        CREATE TABLE IF NOT EXISTS prefs(id INTEGER PRIMARY KEY, body TEXT);
        """)


def save(key, kind, data, source, state="recorded", receipt=None):
    raw = encode(data)
    with db() as c:
        c.execute("""INSERT INTO runs VALUES(?,?,?,100,?,?,?,?,?,NULL)
        ON CONFLICT(id) DO UPDATE SET state=excluded.state, progress=100,
        source=excluded.source,digest=excluded.digest,data=excluded.data,receipt=excluded.receipt""",
                  (key, kind, state, now(), source, sha(raw), raw, receipt))


def load(key):
    with db() as c:
        row = c.execute("SELECT * FROM runs WHERE id=?", (key,)).fetchone()
        if not row or not row["data"] or sha(row["data"]) != row["digest"]:
            raise ValueError("Snapshot unavailable")
        return row, json.loads(row["data"])
