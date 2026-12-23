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
"""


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
    path = os.path.expanduser(db_path)
    parent = os.path.dirname(path)
    if parent:
        os.makedirs(parent, exist_ok=True)
    connection = sqlite3.connect(path)
    try:
        connection.executescript(SCHEMA)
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
