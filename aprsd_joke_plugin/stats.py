import os
import sqlite3
from datetime import datetime, timezone

SCHEMA = """
CREATE TABLE IF NOT EXISTS joke_requests (
    id INTEGER PRIMARY KEY,
    requested_at TEXT NOT NULL,
    callsign TEXT,
    command TEXT NOT NULL,
    language TEXT,
    requested_category TEXT,
    category TEXT,
    joke_id INTEGER,
    joke_type TEXT NOT NULL,
    joke_text TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_joke_requests_callsign_requested_at
    ON joke_requests (callsign, requested_at);
CREATE INDEX IF NOT EXISTS idx_joke_requests_requested_at
    ON joke_requests (requested_at);
CREATE TABLE IF NOT EXISTS joke_suppressions (
    callsign TEXT,
    joke_id INTEGER,
    flagged_at TEXT,
    PRIMARY KEY (callsign, joke_id)
);
"""


def _connect(db_path):
    path = os.path.expanduser(db_path)
    parent = os.path.dirname(path)
    if parent:
        os.makedirs(parent, exist_ok=True)
    connection = sqlite3.connect(path)
    connection.executescript(SCHEMA)
    return connection


def record_joke_request(
    db_path,
    *,
    callsign,
    command,
    language=None,
    requested_category=None,
    category=None,
    joke_id=None,
    joke_type,
    joke_text,
):
    """Insert one sent-joke row into the stats database."""
    if not db_path:
        return
    connection = _connect(db_path)
    try:
        connection.execute(
            "INSERT INTO joke_requests ("
            "requested_at, callsign, command, language, requested_category, "
            "category, joke_id, joke_type, joke_text"
            ") VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                datetime.now(timezone.utc).isoformat(),
                callsign,
                command,
                language,
                requested_category,
                category,
                joke_id,
                joke_type,
                joke_text,
            ),
        )
        connection.commit()
    finally:
        connection.close()


def flag_latest_joke(db_path, callsign):
    """Suppress the most recent database joke sent to callsign."""
    if not db_path or not callsign:
        return None
    path = os.path.expanduser(db_path)
    if not os.path.exists(path):
        return None
    connection = _connect(db_path)
    try:
        row = connection.execute(
            "SELECT joke_id FROM joke_requests "
            "WHERE callsign = ? AND joke_id IS NOT NULL "
            "ORDER BY requested_at DESC, id DESC LIMIT 1",
            (callsign,),
        ).fetchone()
        if row is None:
            return None
        joke_id = row[0]
        connection.execute(
            "INSERT OR IGNORE INTO joke_suppressions (callsign, joke_id, flagged_at) "
            "VALUES (?, ?, ?)",
            (callsign, joke_id, datetime.now(timezone.utc).isoformat()),
        )
        connection.commit()
        return joke_id
    finally:
        connection.close()


def suppressed_joke_ids(db_path, callsign):
    """Return the set of joke ids suppressed for callsign."""
    if not db_path or not callsign:
        return set()
    path = os.path.expanduser(db_path)
    if not os.path.exists(path):
        return set()
    connection = _connect(db_path)
    try:
        return {
            row[0]
            for row in connection.execute(
                "SELECT joke_id FROM joke_suppressions WHERE callsign = ?",
                (callsign,),
            )
        }
    finally:
        connection.close()
