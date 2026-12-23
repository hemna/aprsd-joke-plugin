Contributing
============

Contributions are very welcome. To learn more, see the Contributor Guide.

.. note::

   This project follows the standard APRSD plugin contribution guidelines.

Working with the bundled dataset
--------------------------------

Release 2.0 reads jokes from ``aprsd_joke_plugin/data/jokes.sqlite3`` instead of
making runtime API requests. The ``JokeAPIPlugin`` class name is kept for
compatibility, and the separate ``DadJokePlugin`` continues to use
``icanhazdadjoke.com``.

Rebuild the database from the pinned sources listed in
``aprsd_joke_plugin/data/SOURCES.md``:

.. code-block:: console

   $ python tools/build_dataset.py

The default build includes the JokeAPI-v2 base and all Tier 1 sources. Add the
Tier 2 sources with ``--include-large``:

.. code-block:: console

   $ python tools/build_dataset.py --include-large

Tier 2 ``funny_data`` requires ``pyarrow`` (the ``build`` dependency group in
``pyproject.toml``). The builder writes the SQLite file and regenerates
``aprsd_joke_plugin/data/BUILD_REPORT.md`` with per-source kept/rejected counts,
categories, and rejection reasons.

Keep the dataset clean and attributed:

* Content screening drops empty, malformed, too-short, and too-long entries,
  rows flagged racist, sexist, explicit, or NSFW, and rows matching the
  multilingual whole-word blocklists in ``tools/build_dataset.py``. Add tests
  for any screening rule you change.
* Update ``aprsd_joke_plugin/data/SOURCES.md`` with every source's repository,
  pinned revision, tier, license, and files.
* Add or update the full license text under
  ``aprsd_joke_plugin/data/licenses/<source>.txt`` and preserve CC-BY and other
  attribution requirements and pinned revisions.
* Regenerate ``BUILD_REPORT.md`` by running the builder; do not hand-edit counts.

Run the test suite before sending changes:

.. code-block:: console

   $ uv run pytest
