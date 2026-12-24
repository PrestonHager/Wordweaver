.. _Contributing:

Contributing
============

Wordweaver is open source, and it depends on its community for bug reports and feature requests, as well as code and documentation.
Report bugs and ask for features in the `issue tracker <https://github.com/PrestonHager/Wordweaver/issues>`_.
This page shows you how to set up Wordweaver to work on it.
If you only plan on writing documentation, you can skip `Packaging`_.

Prerequisites
-------------

- `Python 3.14 <https://www.python.org/downloads/>`_ or later. uv can install it for you.
- The `uv <https://docs.astral.sh/uv/>`_ package manager, which installs the dependencies from ``pyproject.toml`` and ``uv.lock``.
- `Nix <https://nixos.org/download.html>`_ with flakes, only if you'd like a Nix development shell.
- A clone of `the repository <https://github.com/PrestonHager/Wordweaver>`_.

Setup
-----

Clone the repository and install the dependencies with uv::

    git clone https://github.com/PrestonHager/Wordweaver.git
    cd Wordweaver
    uv sync

If you don't have uv yet, install it with ``curl -LsSf https://astral.sh/uv/install.sh | sh`` on Linux and macOS,
or ``irm https://astral.sh/uv/install.ps1 | iex`` in PowerShell on Windows.

``uv sync`` makes a ``.venv`` with the app's dependencies and the ``dev`` group, which has the tools for linting, testing, the docs and packaging.
Add ``--locked`` to use exactly the versions in ``uv.lock``, like CI does.

With Nix
~~~~~~~~

If you have Nix with flakes turned on, ``nix develop`` gives you a shell with Python 3.14, uv, and the system libraries Qt needs.
Run ``uv sync`` in that shell to install the Python dependencies.
See ``nix/README.md`` in the repository for more.

Running and testing
-------------------

To run the app::

    uv run wordweaver

``uv run python src/main.py`` does the same.

To run the tests, use the ``unittest`` module.
Run them as the ``test`` package (``-t .``), so ``test/__init__.py`` loads and frees each test's widgets.
Without it the UI tests get slower and slower::

    uv run python -m unittest discover -s test -t .

On a machine without a display, like CI, set ``QT_QPA_PLATFORM=offscreen`` first.
To run one test file, name its module, like ``uv run python -m unittest test.test_lexicon``.

CI lints with flake8, and stops on syntax errors and undefined names::

    uv run flake8 src test scripts --count --select=E9,F63,F7,F82 --show-source --statistics

pylint is installed too, for a fuller check::

    uv run pylint --rcfile=pylintrc src

To check types the way VS Code's Pylance does, run ``uvx pyright``.

The Translator's Analyzer
-------------------------

The Translator reads the Project's Gloss Language with `spaCy <https://spacy.io>`_ and the wordnet the Lexicon links Concept References to:
Open English WordNet for English, and Open Multilingual Wordnet for the others.
It reads these Gloss Languages:

================  ===================  ================================
Gloss Language    spaCy pipeline       Wordnet
================  ===================  ================================
English (``en``)  ``en_core_web_sm``   Open English WordNet
French (``fr``)   ``fr_core_news_sm``  Open Multilingual Wordnet (WOLF)
Spanish (``es``)  ``es_core_news_sm``  Open Multilingual Wordnet (MCR)
================  ===================  ================================

Any other Gloss Language, like German (no wordnet) or Italian (no pipeline we've tested), gives a message saying so instead of guessing.
spaCy is optional, so the app runs without it, and the packaged builds don't include it.
Install it and the pipelines (about 12 to 16 MB each) once, and then it works offline::

    uv sync --extra translator

The wordnet is the same download the Lexicon uses for Concept References.
Download it from a Definition's sense picker, or from Python with ``from senses import lookup_for; lookup_for("es").download()``, run from ``src``, with your Gloss Language's code.

To add a Gloss Language that both spaCy and Open Multilingual Wordnet have, like Italian or Portuguese:

- add its pipeline to ``SPACY_PIPELINES`` in ``src/translator/nlp_analyzer.py``,
- add the pipeline's wheel to the ``translator`` extra and ``tool.uv.sources`` in ``pyproject.toml``,
- and give it a slow test in ``test/test_nlp_analyzer.py``, like Spanish's.

The same extra installs ``anthropic`` and ``keyring`` for the optional LLM sense picker, which is off until you turn it on in the Translator page.
It reads its API key from ``ANTHROPIC_API_KEY`` or the OS keyring, never the Project.
See ADR 0010 in ``agent-docs/adr/`` and :ref:`using-an-llm-to-pick-senses`.
Its tests use a fake client, so the suite never calls the API.

The slow tests in ``test/test_nlp_analyzer.py`` run the real Analyzer for each Gloss Language.
They skip when spaCy, its pipeline, or the wordnet isn't installed.
Set ``WORDWEAVER_SKIP_SLOW=1`` to skip them anyway.

Changing the Project file format
--------------------------------

The ``.wwproj`` format lives in ``src/wwformat``, and its payloads are defined in ``src/wwformat/proto/wordweaver.proto``.
If you change the ``.proto`` file, regenerate ``wordweaver_pb2.py`` and its ``wordweaver_pb2.pyi`` type stub with the dev tools::

    uv run python -m grpc_tools.protoc -I src/wwformat/proto --python_out=src/wwformat --pyi_out=src/wwformat src/wwformat/proto/wordweaver.proto

If the change means old files won't load, rebuild the bundled default Project too::

    uv run python scripts/make_default_project.py

Adding a Concept List
---------------------

To add another Concepticon list, give its Concepticon ID and the name to show in the app::

    uv run python scripts/make_concept_list.py Swadesh-1971-100 "Swadesh 100 (1971)"

Building the documentation
--------------------------

The documentation is in ``docs/source``, and it's for people using the app.
The :ref:`User Guide` stays short, with the common tasks on every page of the app. Put the depth, like edge cases and worked examples, in the matching guide in ``docs/source/guides``.
Notes for developers and AI agents, like the ADRs, go in ``agent-docs/`` instead.
To build the documentation::

    uv run sphinx-build -b html docs/source docs/build/html

Open ``docs/build/html/index.html`` to read it.
Add ``-W`` to turn warnings into errors, and fix any your change adds.
Read the Docs builds the same pages from ``.readthedocs.yaml``, with the ``docs`` extra.

Packaging
---------

To package the app, run PyInstaller with ``Wordweaver.spec``::

    uv run python -m PyInstaller --noconfirm Wordweaver.spec

The packaged app is in the ``dist`` directory.
On Windows, ``makensis /NOCD src/wordweaver.nsi`` then builds the installer from it, with `NSIS <https://nsis.sourceforge.io>`_.
The Build workflow, ``.github/workflows/python-app-build.yml``, does all of this on Linux, macOS and Windows.

To release a new version:

#. Update the version number in ``VERSION`` and in ``pyproject.toml``. The About dialog, the PyInstaller build and the Nix package all read ``VERSION``.
#. Add the release to ``CHANGELOG.md``, under a heading like ``## [0.1.0] - 2026-12-22``.
#. Push a version tag, like ``v0.1.0``.
   The Build workflow builds every platform and puts the files in a draft GitHub Release, with that version's notes from the changelog, to check and publish by hand.
