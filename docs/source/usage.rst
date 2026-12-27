=====
Usage
=====

Once installed and configured, send a message to your APRSD instance starting
with ``j`` or ``J`` to get a random joke from the bundled 2.0 dataset. The
``JokeAPIPlugin`` class name is kept for compatibility with existing
configurations; it makes no network requests at runtime.

Basic Usage
-----------

Send a message starting with ``j`` to get a random joke in English:

.. code::

   j

This returns a random joke from any category in English.

Specify Language
----------------

To get a joke in a specific language, use the ``l=<language>`` parameter:

.. code::

   j l=es

Supported languages:

* ``de`` - German
* ``en`` - English (default)
* ``es`` - Spanish
* ``fr`` - French
* ``pt`` - Portuguese

Language values are case-insensitive. An unsupported value returns an
``Invalid language`` reply.

Specify Category
----------------

To get a joke from a specific category, use the ``c=<category>`` parameter:

.. code::

   j c=pun

Supported categories:

* ``any`` - Any category (default)
* ``misc`` - Miscellaneous
* ``prog`` - Programming jokes
* ``dark`` - Dark jokes
* ``pun`` - Pun jokes
* ``sp`` - Spooky jokes

Category names are case-insensitive. You can use the full names or
abbreviations listed above. An unsupported value returns an ``Invalid
category`` reply.

Combining Parameters
--------------------

You can combine language and category parameters:

.. code::

   j l=es c=pun

This returns a pun joke in Spanish.

If no joke matches the requested language and category, the plugin replies
with ``No jokes available`` for that language and category.

Examples
--------

Get a random joke:

.. code::

   j

Get a programming joke in English:

.. code::

   j c=prog

Get a pun joke in Spanish:

.. code::

   j l=es c=pun

Get a spooky joke in French:

.. code::

   j l=fr c=sp

Example Interaction
-------------------

Here is an example of how a user would interact with the plugin via APRS
messages:

**User sends:**

.. code::

   j

**APRSD responds:**

.. code::

   Why don't scientists trust atoms? Because they make up everything!

**User sends:**

.. code::

   j c=prog

**APRSD responds:**

.. code::

   Why do programmers prefer dark mode? Because light attracts bugs!

**User sends:**

.. code::

   j l=es c=pun

**APRSD responds:**

.. code::

   ¿Qué hace una abeja en el gimnasio? ¡Zum-ba!

Responses are automatically wrapped to fit APRS message limits (67 characters
per line), so longer jokes may be split across multiple messages.

How It Works
------------

The plugin:

1. Responds to messages starting with ``j`` or ``J``
2. Parses optional language (``l=``) and category (``c=``) parameters
3. Validates the language and category against allowed values
4. Picks a random matching joke from the bundled SQLite database at
   ``aprsd_joke_plugin/data/jokes.sqlite3``
5. Returns the joke formatted for APRS message limits (67 characters per line)
6. Records the request in the local SQLite stats database when ``stats_db_path``
   is set

The 2.0 database is generated from a pinned JokeAPI-v2 base plus pinned
permissive supplement sources, normalized and content-screened to remove
racist, sexist, sexual, and explicit entries. It ships with the package; see
``aprsd_joke_plugin/data/SOURCES.md``, ``aprsd_joke_plugin/data/licenses/``,
``aprsd_joke_plugin/data/BUILD_REPORT.md``, and ``tools/build_dataset.py``.

Request Statistics
------------------

Sent joke requests are recorded in a local SQLite database at
``~/.aprsd/joke_stats.sqlite3`` by default. Configure the path in the plugin
section; set it to an empty string to disable recording:

.. code:: ini

   [aprsd_joke_plugin]
   stats_db_path = ~/.aprsd/joke_stats.sqlite3

Dad Joke Plugin
---------------

``DadJokePlugin`` is separate from ``JokeAPIPlugin``. Enable it in
``enabled_plugins``:

.. code:: ini

   [DEFAULT]
   enabled_plugins = aprsd_joke_plugin.aprsd_joke_plugin.DadJokePlugin

Then send a message starting with ``d`` or ``D`` to get a random dad joke from
``icanhazdadjoke.com``. This plugin uses the network; ``JokeAPIPlugin`` does
not.

Flag Joke Plugin
----------------

``JokeFlagPlugin`` lets a callsign flag its most recent database joke as
inappropriate. Enable it in ``enabled_plugins``:

.. code:: ini

   [DEFAULT]
   enabled_plugins = aprsd_joke_plugin.aprsd_joke_plugin.JokeFlagPlugin

Then send a message starting with ``flag``. The plugin confirms the flagged
joke id and suppresses that joke id for that callsign in the stats database
only; other callsigns are unaffected and the bundled jokes database is never
modified. A callsign with no recent database joke gets
``No recent joke to flag.``.

Verifying It's Working
----------------------

After starting APRSD, check the logs for messages like:

.. code::

   INFO: Registering Base plugin 'JokeAPIPlugin'(x.x.x)

Send a test message to your APRSD instance:

.. code::

   j

You should receive a joke in response.
