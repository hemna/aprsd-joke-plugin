#!/usr/bin/env python3
"""Build the bundled joke SQLite database from JokeAPI-v2 data.

The source data is downloaded from the pinned JokeAPI-v2 commit, filtered to
remove racist, sexist and explicit jokes, deduplicated by normalized text, and
written to aprsd_joke_plugin/data/jokes.sqlite3.
"""

import argparse
import io
import json
import os
import sqlite3
import tarfile
import urllib.request

SOURCE_URL = "https://git.sv443.net/Sv443/JokeAPI-v2"
PINNED_REF = "22d68e787b4f5c18d779b57383216e004d92305a"
ARCHIVE_URL = f"{SOURCE_URL}/archive/{PINNED_REF}.tar.gz"
LANGUAGES = ("de", "en", "es", "fr", "pt")
ALLOWED_CATEGORIES = {"Misc", "Programming", "Dark", "Pun", "Spooky"}
EXCLUDED_FLAGS = ("racist", "sexist", "explicit")
DEFAULT_OUTPUT = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
    "aprsd_joke_plugin",
    "data",
    "jokes.sqlite3",
)


def normalize_text(text):
    """Normalize joke text for deduplication."""
    return " ".join(text.lower().split())


def joke_text(joke):
    if joke["type"] == "single":
        return joke.get("joke") or ""
    return f"{joke.get('setup') or ''} {joke.get('delivery') or ''}"


def is_allowed(joke):
    flags = joke.get("flags") or {}
    if any(flags.get(flag) for flag in EXCLUDED_FLAGS):
        return False
    return joke.get("category") in ALLOWED_CATEGORIES


def load_jokes(archive_bytes):
    """Yield (language, joke) pairs from the JokeAPI-v2 archive."""
    with tarfile.open(fileobj=io.BytesIO(archive_bytes), mode="r:gz") as archive:
        for language in LANGUAGES:
            suffix = f"/data/jokes/jokes-{language}.json"
            member = next(
                (m for m in archive.getmembers() if m.name.endswith(suffix)),
                None,
            )
            if member is None:
                raise RuntimeError(f"missing {suffix} in JokeAPI-v2 archive")
            data = json.load(archive.extractfile(member))
            for joke in data.get("jokes", []):
                yield language, joke


def build_database(output_path, archive_bytes):
    os.makedirs(os.path.dirname(os.path.abspath(output_path)), exist_ok=True)
    if os.path.exists(output_path):
        os.remove(output_path)

    connection = sqlite3.connect(output_path)
    try:
        connection.execute(
            """
            CREATE TABLE jokes (
                id INTEGER PRIMARY KEY,
                language TEXT NOT NULL,
                category TEXT NOT NULL,
                type TEXT NOT NULL,
                joke TEXT,
                setup TEXT,
                delivery TEXT,
                flags TEXT NOT NULL DEFAULT '{}',
                source TEXT NOT NULL,
                source_id TEXT
            )
            """
        )
        connection.execute(
            "CREATE INDEX idx_jokes_language_category ON jokes(language, category)"
        )

        seen = set()
        rows = []
        for language, joke in load_jokes(archive_bytes):
            if not is_allowed(joke):
                continue
            normalized = normalize_text(joke_text(joke))
            key = (language, normalized)
            if key in seen:
                continue
            seen.add(key)
            flags = joke.get("flags") or {}
            rows.append(
                (
                    language,
                    joke["category"],
                    joke["type"],
                    joke.get("joke") if joke["type"] == "single" else None,
                    joke.get("setup") if joke["type"] == "twopart" else None,
                    joke.get("delivery") if joke["type"] == "twopart" else None,
                    json.dumps(flags, sort_keys=True),
                    "jokeapi-v2",
                    str(joke.get("id", "")),
                )
            )

        connection.executemany(
            """
            INSERT INTO jokes (
                language, category, type, joke, setup, delivery,
                flags, source, source_id
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            rows,
        )
        connection.commit()
        return len(rows)
    finally:
        connection.close()


def download_archive(url=ARCHIVE_URL):
    with urllib.request.urlopen(url, timeout=60) as response:
        return response.read()


def main():
    parser = argparse.ArgumentParser(
        description="Build the bundled JokeAPI-v2 SQLite joke database."
    )
    parser.add_argument("--output", default=DEFAULT_OUTPUT)
    parser.add_argument("--url", default=ARCHIVE_URL)
    args = parser.parse_args()
    count = build_database(args.output, download_archive(args.url))
    print(f"Wrote {count} jokes to {args.output}")


if __name__ == "__main__":
    main()
