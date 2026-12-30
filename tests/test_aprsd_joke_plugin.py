#!/usr/bin/env python

"""Tests for `aprsd_joke_plugin` package."""

import hashlib
import importlib
import importlib.util
import io
import json
import logging
import os
import re
import sqlite3
import sys
import tarfile
import textwrap
import types
from pathlib import Path
from types import SimpleNamespace

import pytest

try:
    import tomllib
except ModuleNotFoundError:  # Python < 3.11
    tomllib = None

APRSD_FAMILY = {
    "aprsd",
    "aprsd-server",
    "aprsd-client",
    "aprsd-socket",
    "aprsd-socket-server",
    "aprsd-socket-client",
    "aprsd-plugin",
}


def _dependency_name(requirement):
    name = re.split(r"[<>=!~;\[\s]", requirement, maxsplit=1)[0]
    return name.lower().replace("_", "-")


def _project_dependencies(pyproject_text):
    if tomllib is not None:
        return tomllib.loads(pyproject_text)["project"]["dependencies"]
    # Python < 3.11 has no stdlib TOML parser; read the [project] array directly.
    project = pyproject_text.split("[project]", 1)[1].split("\n[", 1)[0]
    match = re.search(r"^dependencies\s*=\s*\[", project, re.MULTILINE)
    assert match, "missing [project].dependencies in pyproject.toml"
    start = match.end() - 1
    depth = 0
    quote = None
    escaped = False
    end = None
    for index in range(start, len(project)):
        char = project[index]
        if quote:
            if escaped:
                escaped = False
            elif char == "\\" and quote == '"':
                escaped = True
            elif char == quote:
                quote = None
        elif char in "\"'":
            quote = char
        elif char == "[":
            depth += 1
        elif char == "]":
            depth -= 1
            if depth == 0:
                end = index
                break
    assert end is not None, "unterminated [project].dependencies array"
    values = re.findall(r'"([^"]*)"' r"|'([^']*)'", project[start + 1 : end])
    return [a or b for a, b in values]


def _install_aprsd_stub():
    try:
        import aprsd
    except ImportError:
        aprsd = types.ModuleType("aprsd")
        packets = types.ModuleType("aprsd.packets")
        core = types.ModuleType("aprsd.packets.core")
        core.Packet = type("Packet", (), {})
        packets.core = core
        plugin_module = types.ModuleType("aprsd.plugin")
        plugin_module.APRSDRegexCommandPluginBase = type(
            "APRSDRegexCommandPluginBase", (), {}
        )
        utils = types.ModuleType("aprsd.utils")
        trace = types.ModuleType("aprsd.utils.trace")
        trace.trace = lambda func: func
        utils.trace = trace
        aprsd.packets = packets
        aprsd.plugin = plugin_module
        aprsd.utils = utils
        sys.modules["aprsd"] = aprsd
        sys.modules["aprsd.packets"] = packets
        sys.modules["aprsd.packets.core"] = core
        sys.modules["aprsd.plugin"] = plugin_module
        sys.modules["aprsd.utils"] = utils
        sys.modules["aprsd.utils.trace"] = trace


_install_aprsd_stub()

from aprsd_joke_plugin import aprsd_joke_plugin as plugin_module
from aprsd_joke_plugin import stats
from aprsd_joke_plugin.aprsd_joke_plugin import (
    DadJokePlugin,
    JokeAPIPlugin,
    JokeFlagPlugin,
)

ALLOWED_CATEGORIES = {"Misc", "Programming", "Dark", "Pun", "Spooky"}
ALLOWED_LANGUAGES = {"de", "en", "es", "fr", "pt"}


@pytest.fixture
def db():
    connection = sqlite3.connect(plugin_module.DB_PATH)
    yield connection
    connection.close()


@pytest.fixture(autouse=True)
def stats_db(tmp_path):
    path = tmp_path / "joke_stats.sqlite3"
    plugin_module.CONF.set_override(
        "stats_db_path", str(path), group="aprsd_joke_plugin"
    )
    yield path
    plugin_module.CONF.clear_override("stats_db_path", group="aprsd_joke_plugin")


def _stats_rows(path):
    if not path.exists():
        return []
    connection = sqlite3.connect(path)
    connection.row_factory = sqlite3.Row
    try:
        return [dict(row) for row in connection.execute("SELECT * FROM joke_requests")]
    finally:
        connection.close()


def test_project_dependencies_have_no_aprsd_family_entry():
    pyproject = Path(__file__).resolve().parents[1] / "pyproject.toml"
    dependencies = _project_dependencies(pyproject.read_text())
    names = {_dependency_name(dep) for dep in dependencies}
    assert names.isdisjoint(APRSD_FAMILY), names & APRSD_FAMILY


def test_dependencies_fallback_matches_tomllib_and_handles_extras(monkeypatch):
    pyproject = Path(__file__).resolve().parents[1] / "pyproject.toml"
    text = pyproject.read_text()
    expected = _project_dependencies(text)
    monkeypatch.setattr(sys.modules[__name__], "tomllib", None)
    assert _project_dependencies(text) == expected
    sample = '[project]\ndependencies = ["requests[socks]>=2", "aprsd"]\n'
    assert _project_dependencies(sample) == ["requests[socks]>=2", "aprsd"]


def test_plugin_loads_with_aprsd(monkeypatch):
    if "aprsd" not in sys.modules:
        try:
            importlib.import_module("aprsd")
        except ImportError:
            macro = types.ModuleType("aprsd")
            packets = types.ModuleType("aprsd.packets")
            core = types.ModuleType("aprsd.packets.core")
            core.Packet = type("Packet", (), {})
            plugin = types.ModuleType("aprsd.plugin")
            plugin.APRSDRegexCommandPluginBase = type(
                "APRSDRegexCommandPluginBase", (), {}
            )
            utils = types.ModuleType("aprsd.utils")
            trace = types.ModuleType("aprsd.utils.trace")
            trace.trace = lambda func: func
            macro.packets = packets
            macro.plugin = plugin
            macro.utils = utils
            packets.core = core
            utils.trace = trace
            for name, module in {
                "aprsd": macro,
                "aprsd.packets": packets,
                "aprsd.packets.core": core,
                "aprsd.plugin": plugin,
                "aprsd.utils": utils,
                "aprsd.utils.trace": trace,
            }.items():
                monkeypatch.setitem(sys.modules, name, module)

    try:
        import requests  # noqa: F401
    except ImportError:
        monkeypatch.setitem(sys.modules, "requests", types.ModuleType("requests"))

    module = importlib.import_module("aprsd_joke_plugin.aprsd_joke_plugin")
    assert module.JokeAPIPlugin.command_name == "joke"
    assert module.DadJokePlugin.command_name == "dadjoke"
    assert module.JokeFlagPlugin.command_name == "flag"
    assert module.JokeFlagPlugin.command_regex == "^[fF]lag"


def test_database_schema(db):
    columns = [row[1] for row in db.execute("PRAGMA table_info(jokes)")]
    assert columns == [
        "id",
        "language",
        "category",
        "type",
        "joke",
        "setup",
        "delivery",
        "flags",
        "source",
        "source_id",
    ]
    indexes = db.execute("PRAGMA index_list(jokes)").fetchall()
    index_columns = []
    for index in indexes:
        index_columns.append(
            [row[2] for row in db.execute(f"PRAGMA index_info('{index[1]}')")]
        )
    assert ["language", "category"] in index_columns


def test_database_filters_and_shape(db):
    rows = db.execute(
        "SELECT language, category, type, joke, setup, delivery, flags, source "
        "FROM jokes"
    ).fetchall()
    assert rows
    languages = {row[0] for row in rows}
    assert languages == ALLOWED_LANGUAGES
    for language, category, joke_type, joke, setup, delivery, flags, source in rows:
        assert category in ALLOWED_CATEGORIES
        assert language in ALLOWED_LANGUAGES
        parsed_flags = json.loads(flags)
        assert not parsed_flags.get("racist")
        assert not parsed_flags.get("sexist")
        assert not parsed_flags.get("explicit")
        assert source in {
            "jokeapi-v2",
            "official_joke_api",
            "pyjokes",
            "blagues_api",
            "kivson_charadas",
            "repositorios_charadas",
            "piadas_ruins",
            "jokes_spanish_tm",
            "chistemalo",
            "chistes_eugenio",
            "witz_api",
            "shuttie_dadjokes",
            "one_liner_joke",
            "geek_joke_api",
            "norrisbot",
            "yesinteractive_dadjokes",
            "ultirequiem_joke_api",
            "readme_jokes",
            "indian_jokes_api",
            "walks_into_a_bar",
            "reddit_dadjokes",
            "short_jokes",
            "funny_data",
            "one_million_reddit_jokes",
            "rapidata_multilingual_jokes",
        }
        assert joke_type in {"single", "twopart"}
        if joke_type == "single":
            assert joke
            assert setup is None
            assert delivery is None
        else:
            assert setup
            assert delivery
            assert joke is None


def test_database_deduplicates_normalized_text(db):
    seen = set()
    for language, joke_type, joke, setup, delivery in db.execute(
        "SELECT language, type, joke, setup, delivery FROM jokes"
    ):
        if joke_type == "single":
            text = joke
        else:
            text = f"{setup} {delivery}"
        key = (language, " ".join(text.lower().split()))
        assert key not in seen
        seen.add(key)


def test_get_joke_selects_from_bundled_database(db, monkeypatch):
    def no_network(*args, **kwargs):
        raise AssertionError("network call attempted")

    monkeypatch.setattr(plugin_module.requests, "get", no_network)
    plugin = JokeAPIPlugin()

    joke = plugin.get_joke("en", "Programming")
    assert joke["language"] == "en"
    assert joke["category"] == "Programming"
    assert joke["type"] in {"single", "twopart"}

    present_categories = {
        row[0]
        for row in db.execute(
            "SELECT DISTINCT category FROM jokes WHERE language = 'en'"
        )
    }
    assert present_categories == ALLOWED_CATEGORIES
    for category in present_categories:
        joke_id = db.execute(
            "SELECT id FROM jokes WHERE language = 'en' AND category = ? LIMIT 1",
            (category,),
        ).fetchone()[0]

        def choose(ids, i=joke_id):
            assert i in ids
            return i

        monkeypatch.setattr(plugin_module.random, "choice", choose)
        assert plugin.get_joke("en", category)["category"] == category


def test_get_joke_any_selects_category_uniformly(db, monkeypatch):
    plugin = JokeAPIPlugin()
    present_categories = {
        row[0]
        for row in db.execute(
            "SELECT DISTINCT category FROM jokes WHERE language = 'en'"
        )
    }
    assert present_categories == ALLOWED_CATEGORIES
    for category in present_categories:
        category_ids = {
            row[0]
            for row in db.execute(
                "SELECT id FROM jokes WHERE language = 'en' AND category = ?",
                (category,),
            )
        }
        calls = []

        def fake_choice(options):
            calls.append(list(options))
            if len(calls) == 1:
                return category
            assert set(options) == category_ids
            return options[0]

        monkeypatch.setattr(plugin_module.random, "choice", fake_choice)
        assert plugin.get_joke("en", "Any")["category"] == category
        assert sorted(calls[0]) == sorted(present_categories)


def test_process_formats_single_and_twopart(monkeypatch):
    plugin = JokeAPIPlugin()
    plugin.enabled = True
    packet = SimpleNamespace(message_text="j")
    monkeypatch.setattr(
        plugin_module.requests,
        "get",
        lambda *args, **kwargs: (_ for _ in ()).throw(AssertionError("network")),
    )

    single = "This is a long single joke that should wrap across multiple lines."
    monkeypatch.setattr(
        plugin,
        "get_joke",
        lambda language, category, callsign=None: {"type": "single", "joke": single},
    )
    result = plugin.process(packet)
    assert result == textwrap.wrap(single, 67, break_long_words=False)

    setup = "This is a long setup for a two part joke that should wrap."
    delivery = "And this is the long delivery that should also wrap across lines."
    monkeypatch.setattr(
        plugin,
        "get_joke",
        lambda language, category, callsign=None: {
            "type": "twopart",
            "setup": setup,
            "delivery": delivery,
        },
    )
    result = plugin.process(packet)
    assert result == textwrap.wrap(f"{setup} {delivery}", 67, break_long_words=False)


def test_process_twopart_joined_fits_two_messages(monkeypatch):
    plugin = JokeAPIPlugin()
    plugin.enabled = True
    monkeypatch.setattr(
        plugin,
        "get_joke",
        lambda language, category, callsign=None: {
            "type": "twopart",
            "setup": "A. Vegetarian. Claimed to be my. Girlfriend. Which is strange because",
            "delivery": "I'd never seen herbivore",
        },
    )
    result = plugin.process(SimpleNamespace(message_text="j"))
    assert result == [
        "A. Vegetarian. Claimed to be my. Girlfriend. Which is strange",
        "because I'd never seen herbivore",
    ]


def test_process_parses_arguments_and_validates(monkeypatch):
    plugin = JokeAPIPlugin()
    plugin.enabled = True
    called = {}

    def fake_get_joke(language, category, callsign=None):
        called["args"] = (language, category)
        return {"type": "single", "joke": "short joke"}

    monkeypatch.setattr(plugin, "get_joke", fake_get_joke)

    assert plugin.process(SimpleNamespace(message_text="j l=DE c=prog")) == [
        "short joke"
    ]
    assert called["args"] == ("de", "Programming")

    assert plugin.process(SimpleNamespace(message_text="j l=xx")) == (
        "Invalid language. Use one of: de, en, es, fr, pt"
    )
    assert plugin.process(SimpleNamespace(message_text="j c=xx")) == (
        "Invalid category. Use one of: any, misc, prog, dark, pun, sp"
    )


def test_process_empty_result_returns_real_reply(monkeypatch):
    plugin = JokeAPIPlugin()
    plugin.enabled = True
    monkeypatch.setattr(
        plugin, "get_joke", lambda language, category, callsign=None: None
    )

    result = plugin.process(SimpleNamespace(message_text="j l=de c=dark"))
    assert result == "No jokes available for language 'de' and category 'Dark'."
    assert result != "some reply message"


def test_process_records_single_joke(stats_db, monkeypatch):
    plugin = JokeAPIPlugin()
    plugin.enabled = True
    joke = {"id": 42, "type": "single", "joke": "short joke", "category": "Misc"}
    monkeypatch.setattr(
        plugin, "get_joke", lambda language, category, callsign=None: joke
    )

    packet = SimpleNamespace(message_text="j l=DE c=prog", from_call="W1ABC-9")
    assert plugin.process(packet) == ["short joke"]

    rows = _stats_rows(stats_db)
    assert len(rows) == 1
    row = rows[0]
    assert row["id"] == 1
    assert row["requested_at"].endswith("+00:00")
    assert row["callsign"] == "W1ABC-9"
    assert row["command"] == "joke"
    assert row["language"] == "de"
    assert row["requested_category"] == "Programming"
    assert row["category"] == "Misc"
    assert row["joke_id"] == 42
    assert row["joke_type"] == "single"
    assert row["joke_text"] == "short joke"

    connection = sqlite3.connect(stats_db)
    try:
        columns = [
            row[1] for row in connection.execute("PRAGMA table_info(joke_requests)")
        ]
        assert columns == [
            "id",
            "requested_at",
            "callsign",
            "command",
            "language",
            "requested_category",
            "category",
            "joke_id",
            "joke_type",
            "joke_text",
        ]
        index_columns = []
        for index in connection.execute("PRAGMA index_list(joke_requests)"):
            index_columns.append(
                [
                    row[2]
                    for row in connection.execute(f"PRAGMA index_info('{index[1]}')")
                ]
            )
        assert ["callsign", "requested_at"] in index_columns
        assert ["requested_at"] in index_columns
    finally:
        connection.close()


def test_process_records_any_category_and_twopart_text(stats_db, monkeypatch):
    plugin = JokeAPIPlugin()
    plugin.enabled = True
    seen = {}
    joke = {
        "id": 7,
        "type": "twopart",
        "setup": "Why did the chicken cross the road?",
        "delivery": "To get to the other side.",
        "category": "Pun",
    }

    def fake_get_joke(language, category, callsign=None):
        seen["args"] = (language, category)
        return joke

    monkeypatch.setattr(plugin, "get_joke", fake_get_joke)
    result = plugin.process(SimpleNamespace(message_text="j", from_call="K1XYZ"))
    assert seen["args"] == ("en", "Any")
    assert result == textwrap.wrap(
        f"{joke['setup']} {joke['delivery']}", 67, break_long_words=False
    )

    rows = _stats_rows(stats_db)
    assert len(rows) == 1
    assert rows[0]["requested_category"] == "Any"
    assert rows[0]["category"] == "Pun"
    assert rows[0]["joke_type"] == "twopart"
    assert rows[0]["joke_text"] == "\n".join(result)


def test_process_records_dad_joke(stats_db, monkeypatch):
    plugin = DadJokePlugin()
    plugin.enabled = True
    monkeypatch.setattr(
        plugin,
        "get_dad_joke",
        lambda: {"joke": "I only know 25 letters of the alphabet."},
    )
    packet = SimpleNamespace(message_text="d", from_call="N0CALL")
    result = plugin.process(packet)
    assert result == ["I only know 25 letters of the alphabet."]

    rows = _stats_rows(stats_db)
    assert len(rows) == 1
    row = rows[0]
    assert row["callsign"] == "N0CALL"
    assert row["command"] == "dadjoke"
    assert row["language"] is None
    assert row["requested_category"] is None
    assert row["category"] is None
    assert row["joke_id"] is None
    assert row["joke_type"] == "dadjoke"
    assert row["joke_text"] == "I only know 25 letters of the alphabet."


def test_process_does_not_record_non_joke_replies(stats_db, monkeypatch):
    plugin = JokeAPIPlugin()
    plugin.enabled = True
    assert plugin.process(SimpleNamespace(message_text="j l=xx", from_call="A")) == (
        "Invalid language. Use one of: de, en, es, fr, pt"
    )
    assert plugin.process(SimpleNamespace(message_text="j c=xx", from_call="A")) == (
        "Invalid category. Use one of: any, misc, prog, dark, pun, sp"
    )
    monkeypatch.setattr(
        plugin, "get_joke", lambda language, category, callsign=None: None
    )
    assert plugin.process(SimpleNamespace(message_text="j l=de c=dark")) == (
        "No jokes available for language 'de' and category 'Dark'."
    )

    def raise_error(language, category, callsign=None):
        raise RuntimeError("boom")

    monkeypatch.setattr(plugin, "get_joke", raise_error)
    assert plugin.process(SimpleNamespace(message_text="j")) == "Error getting joke"
    monkeypatch.setattr(
        plugin, "get_joke", lambda language, category, callsign=None: {"type": "other"}
    )
    assert plugin.process(SimpleNamespace(message_text="j")) == "Unknown joke type"

    dad = DadJokePlugin()
    dad.enabled = True
    monkeypatch.setattr(
        dad,
        "get_dad_joke",
        lambda: (_ for _ in ()).throw(RuntimeError("boom")),
    )
    assert dad.process(SimpleNamespace(message_text="d")) == "Error getting dad joke"
    monkeypatch.setattr(dad, "get_dad_joke", lambda: {"joke": ""})
    assert dad.process(SimpleNamespace(message_text="d")) == ["No joke found."]

    assert _stats_rows(stats_db) == []


def test_stats_persist_across_plugin_restart(stats_db, monkeypatch):
    for callsign in ("AAA", "BBB"):
        plugin = JokeAPIPlugin()
        plugin.enabled = True
        monkeypatch.setattr(
            plugin,
            "get_joke",
            lambda language, category, callsign=None: {
                "id": 1,
                "type": "single",
                "joke": "hi",
                "category": "Misc",
            },
        )
        plugin.process(SimpleNamespace(message_text="j", from_call=callsign))

    rows = _stats_rows(stats_db)
    assert [row["callsign"] for row in rows] == ["AAA", "BBB"]
    assert [row["joke_text"] for row in rows] == ["hi", "hi"]


def test_empty_stats_path_disables_recording(stats_db, monkeypatch):
    plugin_module.CONF.set_override("stats_db_path", "", group="aprsd_joke_plugin")
    plugin = JokeAPIPlugin()
    plugin.enabled = True
    monkeypatch.setattr(
        plugin,
        "get_joke",
        lambda language, category, callsign=None: {
            "id": 1,
            "type": "single",
            "joke": "hi",
            "category": "Misc",
        },
    )
    assert plugin.process(SimpleNamespace(message_text="j", from_call="AAA")) == ["hi"]
    assert not stats_db.exists()


def test_stats_write_failure_logs_and_still_returns_joke(stats_db, monkeypatch, caplog):
    plugin = JokeAPIPlugin()
    plugin.enabled = True
    monkeypatch.setattr(
        plugin,
        "get_joke",
        lambda language, category, callsign=None: {
            "id": 1,
            "type": "single",
            "joke": "hi",
            "category": "Misc",
        },
    )
    monkeypatch.setattr(
        stats,
        "record_joke_request",
        lambda *args, **kwargs: (_ for _ in ()).throw(
            sqlite3.OperationalError("disk full")
        ),
    )
    with caplog.at_level(logging.ERROR):
        result = plugin.process(SimpleNamespace(message_text="j", from_call="AAA"))
    assert result == ["hi"]
    assert "Error recording joke request: disk full" in caplog.text


def test_get_joke_returns_none_for_missing_data():
    plugin = JokeAPIPlugin()
    assert plugin.get_joke("de", "Dark") is None
    assert plugin.get_joke("zz", "Any") is None


def test_process_no_jokes_against_bundled_database():
    plugin = JokeAPIPlugin()
    plugin.enabled = True
    result = plugin.process(SimpleNamespace(message_text="j l=de c=dark"))
    assert result == "No jokes available for language 'de' and category 'Dark'."


def _load_build_dataset():
    path = os.path.join(
        os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
        "tools",
        "build_dataset.py",
    )
    spec = importlib.util.spec_from_file_location("build_dataset", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _archive_bytes(jokes_by_language):
    buffer = io.BytesIO()
    with tarfile.open(fileobj=buffer, mode="w:gz") as archive:
        for language in ("de", "en", "es", "fr", "pt"):
            data = json.dumps(
                {"jokes": jokes_by_language.get(language, [])}
            ).encode()
            info = tarfile.TarInfo(
                f"JokeAPI-v2-abc/data/jokes/jokes-{language}.json"
            )
            info.size = len(data)
            archive.addfile(info, io.BytesIO(data))
    return buffer.getvalue()


def test_build_dataset_filters_dedupes_and_writes_schema(tmp_path):
    build_dataset = _load_build_dataset()
    jokes = {
        "en": [
            {
                "id": 1,
                "category": "Misc",
                "type": "single",
                "joke": "Hello world",
                "flags": {"racist": False, "sexist": False, "explicit": False},
            },
            {
                "id": 2,
                "category": "Misc",
                "type": "single",
                "joke": "Racist joke",
                "flags": {"racist": True},
            },
            {
                "id": 3,
                "category": "Misc",
                "type": "single",
                "joke": "Sexist joke",
                "flags": {"sexist": True},
            },
            {
                "id": 4,
                "category": "Misc",
                "type": "single",
                "joke": "Explicit joke",
                "flags": {"explicit": True},
            },
            {
                "id": 5,
                "category": "NotAllowed",
                "type": "single",
                "joke": "Bad category",
                "flags": {},
            },
            {
                "id": 6,
                "category": "Programming",
                "type": "twopart",
                "setup": "Why?",
                "delivery": "Because.",
                "flags": {},
            },
            {
                "id": 7,
                "category": "Misc",
                "type": "single",
                "joke": "  HELLO   world ",
                "flags": {},
            },
        ],
        "de": [
            {
                "id": 8,
                "category": "Misc",
                "type": "single",
                "joke": "Hallo Welt",
                "flags": {},
            }
        ],
    }
    output = tmp_path / "nested" / "jokes.sqlite3"
    count = build_dataset.build_database(
        output, _archive_bytes(jokes), sources=["jokeapi-v2"]
    )
    assert count == 3

    connection = sqlite3.connect(output)
    try:
        columns = [row[1] for row in connection.execute("PRAGMA table_info(jokes)")]
        assert columns == [
            "id",
            "language",
            "category",
            "type",
            "joke",
            "setup",
            "delivery",
            "flags",
            "source",
            "source_id",
        ]
        index_columns = []
        for index in connection.execute("PRAGMA index_list(jokes)"):
            index_columns.append(
                [
                    row[2]
                    for row in connection.execute(
                        f"PRAGMA index_info('{index[1]}')"
                    )
                ]
            )
        assert ["language", "category"] in index_columns

        rows = connection.execute(
            "SELECT language, category, type, joke, setup, delivery, flags, "
            "source, source_id FROM jokes ORDER BY id"
        ).fetchall()
        assert len(rows) == 3
        assert rows[0][0:2] == ("de", "Misc")
        assert rows[1] == (
            "en",
            "Misc",
            "single",
            "Hello world",
            None,
            None,
            json.dumps(
                {"racist": False, "sexist": False, "explicit": False},
                sort_keys=True,
            ),
            "jokeapi-v2",
            "1",
        )
        assert rows[2] == (
            "en",
            "Programming",
            "twopart",
            None,
            "Why?",
            "Because.",
            "{}",
            "jokeapi-v2",
            "6",
        )
    finally:
        connection.close()


def test_flag_plugin_confirms_and_records_suppression(stats_db):
    plugin = JokeAPIPlugin()
    plugin.enabled = True
    plugin_module.stats.record_joke_request(
        str(stats_db),
        callsign="W1ABC-9",
        command="joke",
        joke_id=42,
        joke_type="single",
        joke_text="short joke",
    )
    flag = JokeFlagPlugin()
    flag.enabled = True
    result = flag.process(SimpleNamespace(message_text="flag", from_call="W1ABC-9"))
    assert result == (
        "Flagged joke 42 as inappropriate; it will not be sent to you again."
    )
    connection = sqlite3.connect(stats_db)
    try:
        rows = connection.execute(
            "SELECT callsign, joke_id, flagged_at FROM joke_suppressions"
        ).fetchall()
    finally:
        connection.close()
    assert rows == [("W1ABC-9", 42, rows[0][2])]
    assert rows[0][2].endswith("+00:00")


def test_flag_suppression_persists_and_is_idempotent(stats_db):
    stats.record_joke_request(
        str(stats_db),
        callsign="AAA",
        command="joke",
        joke_id=9,
        joke_type="single",
        joke_text="x",
    )
    assert stats.flag_latest_joke(str(stats_db), "AAA") == 9
    assert stats.flag_latest_joke(str(stats_db), "AAA") == 9
    connection = sqlite3.connect(stats_db)
    try:
        rows = connection.execute(
            "SELECT callsign, joke_id FROM joke_suppressions"
        ).fetchall()
    finally:
        connection.close()
    assert rows == [("AAA", 9)]
    assert stats.suppressed_joke_ids(str(stats_db), "AAA") == {9}


def test_flag_no_recent_joke_leaves_state_unchanged(stats_db):
    flag = JokeFlagPlugin()
    flag.enabled = True
    assert flag.process(SimpleNamespace(message_text="flag", from_call="N0CALL")) == (
        "No recent joke to flag."
    )
    assert not stats_db.exists()

    stats.record_joke_request(
        str(stats_db),
        callsign="OTHER",
        command="joke",
        joke_id=3,
        joke_type="single",
        joke_text="x",
    )
    stats.record_joke_request(
        str(stats_db),
        callsign="DAD",
        command="dadjoke",
        joke_id=None,
        joke_type="dadjoke",
        joke_text="x",
    )
    assert flag.process(SimpleNamespace(message_text="flag", from_call="N0CALL")) == (
        "No recent joke to flag."
    )
    assert flag.process(SimpleNamespace(message_text="flag", from_call="DAD")) == (
        "No recent joke to flag."
    )
    assert stats.suppressed_joke_ids(str(stats_db), "N0CALL") == set()
    assert stats.suppressed_joke_ids(str(stats_db), "DAD") == set()
    assert stats.suppressed_joke_ids(str(stats_db), "OTHER") == set()


def test_flag_after_dad_joke_reports_no_recent_database_joke(stats_db):
    flag = JokeFlagPlugin()
    flag.enabled = True
    stats.record_joke_request(
        str(stats_db),
        callsign="AAA",
        command="joke",
        joke_id=7,
        joke_type="single",
        joke_text="x",
    )
    stats.record_joke_request(
        str(stats_db),
        callsign="AAA",
        command="dadjoke",
        joke_id=None,
        joke_type="dadjoke",
        joke_text="y",
    )
    assert flag.process(SimpleNamespace(message_text="flag", from_call="AAA")) == (
        "No recent joke to flag."
    )
    assert stats.suppressed_joke_ids(str(stats_db), "AAA") == set()


def test_flag_error_returns_message(stats_db, monkeypatch, caplog):
    flag = JokeFlagPlugin()
    flag.enabled = True
    monkeypatch.setattr(
        stats,
        "flag_latest_joke",
        lambda *args, **kwargs: (_ for _ in ()).throw(
            sqlite3.OperationalError("locked")
        ),
    )
    with caplog.at_level(logging.ERROR):
        result = flag.process(SimpleNamespace(message_text="flag", from_call="AAA"))
    assert result == "Error flagging joke"
    assert "Error flagging joke: locked" in caplog.text


def test_get_joke_skips_suppressed_ids_per_callsign(stats_db, db, monkeypatch):
    joke_id = db.execute(
        "SELECT id FROM jokes WHERE language = 'en' AND category = 'Programming' "
        "LIMIT 1"
    ).fetchone()[0]
    stats.record_joke_request(
        str(stats_db),
        callsign="AAA",
        command="joke",
        joke_id=joke_id,
        joke_type="single",
        joke_text="x",
    )
    assert stats.flag_latest_joke(str(stats_db), "AAA") == joke_id
    plugin = JokeAPIPlugin()
    seen = []

    def fake_choice(options):
        seen.append(list(options))
        return options[0]

    monkeypatch.setattr(plugin_module.random, "choice", fake_choice)
    selected = plugin.get_joke("en", "Programming", callsign="AAA")
    assert selected is not None
    assert selected["id"] != joke_id
    assert joke_id not in seen[-1]

    seen.clear()
    plugin.get_joke("en", "Programming", callsign="BBB")
    assert joke_id in seen[-1]


def test_get_joke_any_skips_fully_suppressed_category(stats_db, db):
    spooky_ids = [
        row[0]
        for row in db.execute(
            "SELECT id FROM jokes WHERE language = 'en' AND category = 'Spooky'"
        )
    ]
    assert spooky_ids
    for joke_id in spooky_ids:
        stats.record_joke_request(
            str(stats_db),
            callsign="AAA",
            command="joke",
            joke_id=joke_id,
            joke_type="single",
            joke_text="x",
        )
        assert stats.flag_latest_joke(str(stats_db), "AAA") == joke_id
    plugin = JokeAPIPlugin()
    selected = plugin.get_joke("en", "Any", callsign="AAA")
    assert selected is not None
    assert selected["category"] != "Spooky"


def test_get_joke_survives_corrupt_stats_database(tmp_path, caplog):
    bad = tmp_path / "bad.sqlite3"
    bad.write_text("not a sqlite database")
    plugin_module.CONF.set_override(
        "stats_db_path", str(bad), group="aprsd_joke_plugin"
    )
    plugin = JokeAPIPlugin()
    plugin.enabled = True
    with caplog.at_level(logging.ERROR):
        result = plugin.process(
            SimpleNamespace(message_text="j c=prog", from_call="AAA")
        )
    assert isinstance(result, list)
    assert result
    assert "Error reading joke suppressions" in caplog.text


def test_flag_does_not_modify_shared_jokes_database(stats_db, db):
    before = hashlib.sha256(Path(plugin_module.DB_PATH).read_bytes()).hexdigest()
    joke_id = db.execute(
        "SELECT id FROM jokes WHERE language = 'en' AND category = 'Programming' "
        "LIMIT 1"
    ).fetchone()[0]
    stats.record_joke_request(
        str(stats_db),
        callsign="AAA",
        command="joke",
        joke_id=joke_id,
        joke_type="single",
        joke_text="x",
    )
    flag = JokeFlagPlugin()
    flag.enabled = True
    assert flag.process(SimpleNamespace(message_text="flag", from_call="AAA")) == (
        f"Flagged joke {joke_id} as inappropriate; "
        "it will not be sent to you again."
    )
    after = hashlib.sha256(Path(plugin_module.DB_PATH).read_bytes()).hexdigest()
    assert after == before
    assert db.execute("SELECT id FROM jokes WHERE id = ?", (joke_id,)).fetchone()


def test_flag_helpers_guard_empty_path_and_callsign(stats_db, tmp_path):
    assert stats.flag_latest_joke("", "AAA") is None
    assert stats.flag_latest_joke(str(stats_db), "") is None
    assert stats.suppressed_joke_ids("", "AAA") == set()
    assert stats.suppressed_joke_ids(str(stats_db), "") == set()
    assert stats.suppressed_joke_ids(str(tmp_path / "missing.sqlite3"), "AAA") == set()


def test_record_joke_request_accepts_bare_filename(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    stats.record_joke_request(
        "stats.db",
        callsign="AAA",
        command="joke",
        joke_id=1,
        joke_type="single",
        joke_text="x",
    )
    assert Path("stats.db").exists()


def test_flag_plugin_setup_enable_threads_and_help():
    plugin_module.CONF.set_override(
        "enabled", True, group="aprsd_joke_plugin"
    )
    try:
        flag = JokeFlagPlugin()
        flag.setup()
        assert flag.enabled is True
        assert flag.create_threads() == []
    finally:
        plugin_module.CONF.clear_override("enabled", group="aprsd_joke_plugin")
    assert flag.help() == [
        "flag: Flag your most recent joke as inappropriate",
        "Usage: flag",
    ]


def test_flag_plugin_disabled_returns_no_reply():
    flag = JokeFlagPlugin()
    assert flag.process(SimpleNamespace(message_text="flag", from_call="AAA")) is None
    assert flag.create_threads() is None
