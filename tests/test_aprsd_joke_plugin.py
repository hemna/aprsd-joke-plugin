#!/usr/bin/env python

"""Tests for `aprsd_joke_plugin` package."""

import importlib.util
import io
import json
import os
import sqlite3
import sys
import tarfile
import textwrap
import types
from types import SimpleNamespace

import pytest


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
from aprsd_joke_plugin.aprsd_joke_plugin import JokeAPIPlugin

ALLOWED_CATEGORIES = {"Misc", "Programming", "Dark", "Pun", "Spooky"}
ALLOWED_LANGUAGES = {"de", "en", "es", "fr", "pt"}


@pytest.fixture
def db():
    connection = sqlite3.connect(plugin_module.DB_PATH)
    yield connection
    connection.close()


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
        lambda language, category: {"type": "single", "joke": single},
    )
    result = plugin.process(packet)
    assert result == textwrap.wrap(single, 67, break_long_words=False)

    setup = "This is a long setup for a two part joke that should wrap."
    delivery = "And this is the long delivery that should also wrap across lines."
    monkeypatch.setattr(
        plugin,
        "get_joke",
        lambda language, category: {
            "type": "twopart",
            "setup": setup,
            "delivery": delivery,
        },
    )
    result = plugin.process(packet)
    assert result == textwrap.wrap(setup, 67, break_long_words=False) + textwrap.wrap(
        delivery, 67, break_long_words=False
    )


def test_process_parses_arguments_and_validates(monkeypatch):
    plugin = JokeAPIPlugin()
    plugin.enabled = True
    called = {}

    def fake_get_joke(language, category):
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
    monkeypatch.setattr(plugin, "get_joke", lambda language, category: None)

    result = plugin.process(SimpleNamespace(message_text="j l=de c=dark"))
    assert result == "No jokes available for language 'de' and category 'Dark'."
    assert result != "some reply message"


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
