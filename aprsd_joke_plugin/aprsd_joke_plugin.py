import logging
import os
import random
import sqlite3
import textwrap

import requests
from aprsd import packets, plugin
from aprsd.utils import trace
from oslo_config import cfg

import aprsd_joke_plugin
from aprsd_joke_plugin import (
    conf,  # noqa
    stats,
)

CONF = cfg.CONF
LOG = logging.getLogger("APRSD")
DB_PATH = os.path.join(os.path.dirname(__file__), "data", "jokes.sqlite3")


def _record_joke(
    packet,
    command,
    *,
    language,
    requested_category,
    category,
    joke_id,
    joke_type,
    lines,
):
    try:
        stats.record_joke_request(
            CONF.aprsd_joke_plugin.stats_db_path,
            callsign=getattr(packet, "from_call", None),
            command=command,
            language=language,
            requested_category=requested_category,
            category=category,
            joke_id=joke_id,
            joke_type=joke_type,
            joke_text="\n".join(lines),
        )
    except Exception as e:
        LOG.error(f"Error recording joke request: {e}")


class JokeAPIPlugin(plugin.APRSDRegexCommandPluginBase):
    """Plugin that gets a joke from the bundled, filtered joke database.

    By default this will get a random joke in English from any category.

    The languages supported are:
    de - German
    en - English
    es - Spanish
    fr - French
    pt - Portuguese

    You can ask for a specific language by passing in
    l=<language>

    You can ask for a specific category by passing in
    c=<category>

    The categories supported are:
    Any - Any category
    Misc - Miscellaneous
    Programming - Programming jokes
    Dark - Dark jokes
    Pun - Pun jokes
    Spooky - Spooky jokes
    """

    version = aprsd_joke_plugin.__version__
    # Change this regex to match for your plugin's command
    # Tutorial on regex here: https://regexone.com/
    # Look for any command that starts with w or W
    command_regex = "^[jJ]"
    # the command is for ?
    # Change this value to a 1 word description of the plugin
    # this string is used for help
    command_name = "joke"

    enabled = False

    allowed_languages = ["de", "en", "es", "fr", "pt"]
    allowed_categories = ["Any", "Misc", "Programming", "Dark", "Pun", "Spooky"]
    category_mapping = {
        "any": "Any",
        "misc": "Misc",
        "prog": "Programming",
        "dark": "Dark",
        "pun": "Pun",
        "sp": "Spooky",
    }

    def setup(self):
        """Allows the plugin to do some 'setup' type checks in here.

        If the setup checks fail, set the self.enabled = False.  This
        will prevent the plugin from being called when packets are
        received."""
        # Do some checks here?
        self.enabled = CONF.aprsd_joke_plugin.enabled

    def create_threads(self):
        """This allows you to create and return a custom APRSDThread object.

        Create a child of the aprsd.threads.APRSDThread object and return it
        It will automatically get started.

        You can see an example of one here:
        https://github.com/craigerl/aprsd/blob/master/aprsd/threads.py#L141
        """
        if self.enabled:
            # You can create a background APRSDThread object here
            # Just return it for example:
            # https://github.com/hemna/aprsd-weewx-plugin/blob/master/aprsd_weewx_plugin/aprsd_weewx_plugin.py#L42-L50
            #
            return []

    def help(self):
        """Return help message with available languages and categories."""
        help_lines = [
            f"{self.command_name.lower()}: Get a random joke",
            "Usage: j [l=<lang>] [c=<cat>]",
            f"Languages: {', '.join(self.allowed_languages)}",
            f"Categories: {', '.join(sorted(self.category_mapping.keys()))}",
        ]
        return help_lines

    def _get_connection(self):
        connection = getattr(self, "_db_connection", None)
        if connection is None:
            connection = sqlite3.connect(DB_PATH)
            connection.row_factory = sqlite3.Row
            self._db_connection = connection
        return connection

    def _get_joke_ids(self, language: str, category: str):
        cache = getattr(self, "_joke_id_cache", None)
        if cache is None:
            cache = self._joke_id_cache = {}
        key = (language, category)
        if key in cache:
            return cache[key]
        connection = self._get_connection()
        ids = [
            row[0]
            for row in connection.execute(
                "SELECT id FROM jokes WHERE language = ? AND category = ?",
                (language, category),
            )
        ]
        cache[key] = ids
        return ids

    def get_joke(self, language: str, category: str, callsign=None) -> dict:
        """Get a random matching joke from the bundled database."""
        if category == "Any":
            categories = [
                row[0]
                for row in self._get_connection().execute(
                    "SELECT DISTINCT category FROM jokes WHERE language = ?",
                    (language,),
                )
            ]
            if not categories:
                return None
        else:
            categories = [category]
        suppressed = set()
        if callsign:
            try:
                suppressed = stats.suppressed_joke_ids(
                    CONF.aprsd_joke_plugin.stats_db_path, callsign
                )
            except (sqlite3.Error, OSError) as e:
                LOG.error(f"Error reading joke suppressions: {e}")
        available = {}
        for candidate_category in categories:
            ids = self._get_joke_ids(language, candidate_category)
            ids = [joke_id for joke_id in ids if joke_id not in suppressed]
            if ids:
                available[candidate_category] = ids
        if not available:
            return None
        if category == "Any":
            category = random.choice(list(available))
        row = (
            self._get_connection()
            .execute(
                "SELECT * FROM jokes WHERE id = ?",
                (random.choice(available[category]),),
            )
            .fetchone()
        )
        return dict(row) if row else None

    @trace.trace
    def process(self, packet: packets.core.Packet):
        """This is called when a received packet matches self.command_regex.

        This is only called when self.enabled = True and the command_regex
        matches in the contents of the packet["message_text"]."""

        if not self.enabled:
            LOG.info("JokeAPIPlugin Plugin is not enabled")
            return

        LOG.info("JokeAPIPlugin Plugin")
        message = packet.message_text

        # Parse the message for the language and category
        language = "en"
        category = "any"

        for word in message.split():
            if word.startswith("l="):
                language = word[2:].lower()
            elif word.startswith("c="):
                category = word[2:].lower()

        LOG.debug(f"Language: {language}")
        LOG.debug(f"Category: {category}")

        # Now valdate the language and category are in the allowed lists
        # the values passed in should be case insensitive
        if language not in self.allowed_languages:
            language = "en"
            return f"Invalid language. Use one of: {', '.join(self.allowed_languages)}"
        if category not in self.category_mapping.keys():
            category = "Any"
            return f"Invalid category. Use one of: {', '.join(self.category_mapping.keys())}"
        else:
            category = self.category_mapping[category]

        #
        # Get the joke
        joke = None
        try:
            joke = self.get_joke(
                language, category, callsign=getattr(packet, "from_call", None)
            )
        except Exception as e:
            LOG.error(f"Error getting joke: {e}")
            return "Error getting joke"

        if joke:
            LOG.info(f"Joke: {joke}")
            if joke["type"] == "single":
                lines = textwrap.wrap(joke["joke"], 67, break_long_words=False)
            elif joke["type"] == "twopart":
                joined = f"{joke['setup']} {joke['delivery']}"
                LOG.debug(f"Setup: {joke['setup']}")
                LOG.debug(f"Delivery: {joke['delivery']}")
                lines = textwrap.wrap(joined, 67, break_long_words=False)
            else:
                return "Unknown joke type"
            if lines:
                _record_joke(
                    packet,
                    self.command_name,
                    language=language,
                    requested_category=category,
                    category=joke.get("category"),
                    joke_id=joke.get("id"),
                    joke_type=joke["type"],
                    lines=lines,
                )
            return lines

        return f"No jokes available for language '{language}' and category '{category}'."


class DadJokePlugin(plugin.APRSDRegexCommandPluginBase):
    """Plugin that gets a random dad joke from icanhazdadjoke.com.

    You can find the API documentation here: https://icanhazdadjoke.com/api

    This plugin responds to messages starting with 'd' or 'D' and returns
    a random dad joke from the icanhazdadjoke.com API.
    """

    version = aprsd_joke_plugin.__version__
    command_regex = "^[dD]"
    command_name = "dadjoke"

    enabled = False

    def setup(self):
        """Allows the plugin to do some 'setup' type checks in here.

        If the setup checks fail, set the self.enabled = False.  This
        will prevent the plugin from being called when packets are
        received."""
        self.enabled = True

    def create_threads(self):
        """This allows you to create and return a custom APRSDThread object.

        Create a child of the aprsd.threads.APRSDThread object and return it
        It will automatically get started.

        You can see an example of one here:
        https://github.com/craigerl/aprsd/blob/master/aprsd/threads.py#L141
        """
        if self.enabled:
            return []

    def help(self):
        """Return help message for the dad joke plugin."""
        help_lines = [
            f"{self.command_name.lower()}: Get a random dad joke",
            "Usage: d",
        ]
        return help_lines

    def get_dad_joke(self) -> dict:
        """Get a dad joke from the icanhazdadjoke.com API."""
        url = "https://icanhazdadjoke.com/"
        headers = {
            "Accept": "application/json",
            "User-Agent": "APRSD DadJoke Plugin (https://github.com/hemna/aprsd-joke-plugin)",
        }
        response = requests.get(url, headers=headers)
        response.raise_for_status()
        return response.json()

    @trace.trace
    def process(self, packet: packets.core.Packet):
        """This is called when a received packet matches self.command_regex.

        This is only called when self.enabled = True and the command_regex
        matches in the contents of the packet["message_text"]."""

        LOG.info("DadJokePlugin Plugin")

        # Get the dad joke
        try:
            joke_data = self.get_dad_joke()
            joke_text = joke_data.get("joke")
            if not joke_text:
                return textwrap.wrap("No joke found.", 67, break_long_words=False)
            LOG.debug(f"Dad joke: {joke_text}")
            # Wrap the joke to fit APRS message limits (67 characters per line)
            lines = textwrap.wrap(joke_text, 67, break_long_words=False)
            if lines:
                _record_joke(
                    packet,
                    self.command_name,
                    language=None,
                    requested_category=None,
                    category=None,
                    joke_id=None,
                    joke_type="dadjoke",
                    lines=lines,
                )
            return lines
        except Exception as e:
            LOG.error(f"Error getting dad joke: {e}")
            return "Error getting dad joke"


class JokeFlagPlugin(plugin.APRSDRegexCommandPluginBase):
    """Plugin that lets a callsign flag its most recent joke as inappropriate.

    The flagged joke id is suppressed for that callsign only and is never sent
    to it again.
    """

    version = aprsd_joke_plugin.__version__
    command_regex = "^[fF]lag"
    command_name = "flag"

    enabled = False

    def setup(self):
        self.enabled = CONF.aprsd_joke_plugin.enabled

    def create_threads(self):
        if self.enabled:
            return []

    def help(self):
        return [
            f"{self.command_name.lower()}: Flag your most recent joke as inappropriate",
            "Usage: flag",
        ]

    @trace.trace
    def process(self, packet: packets.core.Packet):
        if not self.enabled:
            LOG.info("JokeFlagPlugin is not enabled")
            return

        callsign = getattr(packet, "from_call", None)
        try:
            joke_id = stats.flag_latest_joke(
                CONF.aprsd_joke_plugin.stats_db_path, callsign
            )
        except (sqlite3.Error, OSError) as e:
            LOG.error(f"Error flagging joke: {e}")
            return "Error flagging joke"
        if joke_id is None:
            return "No recent joke to flag."
        return (
            f"Flagged joke {joke_id} as inappropriate; "
            "it will not be sent to you again."
        )
