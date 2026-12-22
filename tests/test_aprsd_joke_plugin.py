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
    match = re.search(r"^dependencies\s*=\s*\[(.*?)\]", project, re.S | re.M)
    assert match, "missing [project].dependencies in pyproject.toml"
    values = re.findall(r'"([^"]*)"' r"|'([^']*)'", match.group(1))
    return [a or b for a, b in values]


def test_project_dependencies_have_no_aprsd_family_entry():
    pyproject = Path(__file__).resolve().parents[1] / "pyproject.toml"
    dependencies = _project_dependencies(pyproject.read_text())
    names = {_dependency_name(dep) for dep in dependencies}
    assert names.isdisjoint(APRSD_FAMILY), names & APRSD_FAMILY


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
