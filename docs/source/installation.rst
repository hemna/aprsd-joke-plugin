.. highlight:: shell

============
Installation
============


Stable release
--------------

To install aprsd-joke-plugin, run this command in your terminal:

.. code-block:: console

    $ pip install aprsd-joke-plugin

This is the preferred method to install, as it will always install the most recent stable release.

If you don't have `pip`_ installed, this `Python installation guide`_ can guide
you through the process.

.. _pip: https://pip.pypa.io
.. _Python installation guide: http://docs.python-guide.org/en/latest/starting/installation/


From sources
------------

The sources can be downloaded from the `Github repo`_.

You can either clone the public repository:

.. code-block:: console

    $ git clone git://github.com/hemna/aprsd-joke-plugin

Or download the `tarball`_:

.. code-block:: console

    $ curl -OJL https://github.com/hemna/aprsd-joke-plugin/tarball/master

Once you have a copy of the source, you can install it with:

.. code-block:: console

    $ pip install .


What is installed
-----------------

Release 2.0 ships the bundled SQLite joke dataset inside the package at
``aprsd_joke_plugin/data/jokes.sqlite3``. Also included are the data source
notes (``aprsd_joke_plugin/data/SOURCES.md``), the per-source licence texts
under ``aprsd_joke_plugin/data/licenses/``, ``LICENSE-JokeAPI-v2.txt``, and
``BUILD_REPORT.md``.

``JokeAPIPlugin`` reads this bundled dataset and needs no internet connection
at runtime. The ``JokeAPIPlugin`` class name is kept for compatibility with
existing APRSD configurations. The separate ``DadJokePlugin`` still calls
``icanhazdadjoke.com`` and needs network access.

See :doc:`usage` for commands and :doc:`readme` for the dataset overview and
rebuild instructions.


.. _Github repo: https://github.com/hemna/aprsd-joke-plugin
.. _tarball: https://github.com/hemna/aprsd-joke-plugin/tarball/master
