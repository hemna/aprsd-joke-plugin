#!/usr/bin/env python

"""Tests for `aprsd_joke_plugin` package."""

import importlib
import re
import sys
import types
from pathlib import Path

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
