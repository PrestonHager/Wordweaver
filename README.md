# Word Weaver

[![Build](https://github.com/PrestonHager/Wordweaver/actions/workflows/python-app-build.yml/badge.svg)](https://github.com/PrestonHager/Wordweaver/actions/workflows/python-app-build.yml)
[![Test](https://github.com/PrestonHager/Wordweaver/actions/workflows/python-app.yml/badge.svg)](https://github.com/PrestonHager/Wordweaver/actions/workflows/python-app.yml)
[![Documentation Status](https://readthedocs.org/projects/wordweaver-app/badge/?version=latest)](https://wordweaver-app.readthedocs.io/en/latest/?badge=latest)

Your complete toolbox for creating conlangs.

## Features

- **Phonology**: Define your conlang's phonology.
- **Grammar**: Define your conlang's grammar.
- **Word Generator**: Generate words in your conlang based on your grammar and phonology.
- **Dictionary**: Create and manage your conlang's lexicon.
- **Sound Change Applier**: Apply sound changes to words in your conlang.
- **Orthography**: Define your conlang's orthography.
- **Text**: Write and translate text in your conlang.
- **Export**: Export your conlang's data to a variety of formats, including a printable dictionary and a Grammar Sketch as PDF.

When seeding a Lexicon, the app includes these Concepticon lists:

- **Swadesh 100 (1955)**: A compact set of widely used basic words for quick vocabulary comparison.
- **Swadesh 215 (1955)**: A broad foundational vocabulary for basic words across everyday domains.
- **Leipzig-Jakarta 100**: Especially stable basic vocabulary for comparison.
- **Verb meanings 170**: Verb meanings for comparing actions and events.
- **Pronouns 5**: A small focused list of personal pronoun meanings.
- **Concrete Nouns 200**: Concrete nouns spanning common semantic fields and relations.
- **Body, Color, and Emotion 220**: Human body parts, colors, and emotion concepts.
- **Gabelentz Fieldwork 1074**: A broad fieldwork questionnaire including interrogatives such as who, what, where, why, and how.

To start a Text, the app includes these passages to translate:

- **First Sentences**: Ten short everyday sentences for a brand new language.
- **The North Wind and the Sun**: Aesop's fable in the English the International Phonetic Association has used since 1912.
- **The Sheep and the Horses**: Schleicher's fable (1868), in English.
- **The Tower of Babel**: Genesis 11:1–9 in the King James Version.

## Installation

Download the latest release from the [releases page][0] and run the installer.
Open the application by searching for "Word Weaver" in the start menu or library.

## Data and Credits

The Swadesh 100 concept list in `src/concept_lists/` and the Concepticon concepts you can link to come from Concepticon.
They're licensed under [CC BY 4.0][3].

> List, Johann Mattis & Tjuka, Annika & Blum, Frederic & Kučerová, Alžběta & Ugarte, Carlos Barrientos & Rzymski, Christoph & Greenhill, Simon & Forkel, Robert (eds.) 2025. Concepticon v3.4.0. A Resource for the Linking of Concept Lists. Leipzig: Max Planck Institute for Evolutionary Anthropology. https://concepticon.clld.org

Printable PDF exports, like the dictionary and the Grammar Sketch, are set in [Charis SIL][4], bundled in `src/fonts/charis_sil/`.
It's © SIL International and licensed under the [SIL Open Font License 1.1][5], with the license next to the font in `OFL.txt`.
The PDFs are made with [ReportLab][6], under the BSD license.
The Translator's optional Analyzer uses [spaCy][8] and its `en_core_web_sm` pipeline, both under the MIT license,
its Spanish pipeline `es_core_news_sm`, under the GPL 3.0, and its French pipeline `fr_core_news_sm`, under the LGPL for Linguistic Resources.
Its optional LLM sense picker uses Anthropic's `anthropic` SDK, under the Apache License 2.0, and `keyring`, under the MIT license.

The passages in `src/translation_texts/` are in the public domain, or written for Wordweaver and released under [CC0 1.0][7].
Each file says where its text is from and why it's free to use.
The King James Version is in the public domain everywhere except the United Kingdom, where the Crown's letters patent still cover it.

To add another Concepticon list, run `uv run python scripts/make_concept_list.py <list ID> "<name>"`, like `Swadesh-1971-100 "Swadesh 100 (1971)"`.

## Development

As an open-source project, we depend on the community for feedback such as bug reports and feature requests, as well as contributions such as code and documentation.
If you would like to contribute, please follow the instructions below for setting up the development environment.
If you only plan on writing documentation, you can skip the packaging step.

### Prerequisites

- [Python 3.14+][1]
- [uv package manager][9] (recommended) or pip
- [Nix][10] (optional, for Nix Flakes development)
- [This repository][2]

### Setup

#### Option 1: Using Nix Flakes (Recommended)

If you have Nix with flakes enabled, you can set up the development environment automatically:

```bash
git clone https://github.com/PrestonHager/Wordweaver.git
cd Wordweaver
nix develop
```

This will drop you into a shell with all dependencies installed. Then install Python dependencies:

```bash
uv sync
```

#### Option 2: Using uv (without Nix)

Clone the repository and install the dependencies with uv:

```bash
git clone https://github.com/PrestonHager/Wordweaver.git
cd Wordweaver
# Install uv if you haven't already
curl -LsSf https://astral.sh/uv/install.sh | sh  # Unix/macOS
# or: irm https://astral.sh/uv/install.ps1 | iex  # Windows

# Install dependencies
uv sync
```

#### Option 3: Using pip (legacy)

```bash
git clone https://github.com/PrestonHager/Wordweaver.git
cd Wordweaver
# Create a virtual environment and activate it
python -m venv .venv
source .venv/bin/activate   # or .venv\Scripts\activate on Windows
pip install -e .
```

### Running and Testing

To run the application:

```bash
# With uv
uv run python src/main.py

# Or with pip (after installing)
python src/main.py
```

To run the tests, use the `unittest` module. Run them as the `test` package (`-t .`), so `test/__init__.py` loads and frees each test's widgets; without it the UI tests get slower and slower:

```bash
# With uv
uv run python -m unittest discover -s test -t .

# Or with pip
python -m unittest discover -s test -t .
```

To lint the code, use `pylint`:

```bash
# With uv
uv run pylint --rcfile=pylintrc src

# Or with pip (after installing pylint)
pylint --rcfile=pylintrc src
```

### The Translator's Analyzer

The Translator reads the Project's Gloss Language with [spaCy][8] and the wordnet the Lexicon links Concept References to:
Open English WordNet for English, and Open Multilingual Wordnet for the others.
It reads these Gloss Languages:

| Gloss Language | spaCy pipeline | Wordnet |
| --- | --- | --- |
| English (`en`) | `en_core_web_sm` | Open English WordNet |
| French (`fr`) | `fr_core_news_sm` | Open Multilingual Wordnet (WOLF) |
| Spanish (`es`) | `es_core_news_sm` | Open Multilingual Wordnet (MCR) |

Any other Gloss Language, like German (no wordnet) or Italian (no pipeline we've tested), gives a message saying so instead of guessing.
spaCy is optional, so the app runs without it.
Install it and the pipelines (about 12 to 16 MB each) once, and then it works offline:

```bash
uv sync --extra translator
# Or with pip, with only the pipeline your Gloss Language needs:
python -m pip install spacy
python -m spacy download en_core_web_sm   # or es_core_news_sm, fr_core_news_sm
```

The wordnet is the same download the Lexicon uses for Concept References. Download it from a Definition's sense picker,
or from Python with `from senses import lookup_for; lookup_for("es").download()`, run from `src`, with your Gloss Language's code.

To add a Gloss Language that both spaCy and Open Multilingual Wordnet have, like Italian or Portuguese, add its pipeline to `SPACY_PIPELINES`
in `src/translator/nlp_analyzer.py`, add the pipeline's wheel to the `translator` extra and `tool.uv.sources` in `pyproject.toml`,
and give it a slow test in `test/test_nlp_analyzer.py`, like Spanish's.

The same extra installs `anthropic` and `keyring` for the optional LLM sense picker, which is off until you turn it on in the Translator page.
It reads its API key from `ANTHROPIC_API_KEY` or the OS keyring, never the Project. See ADR 0010 and the user guide's "Using an LLM to pick senses".
Its tests use a fake client, so the suite never calls the API.

The slow tests in `test/test_nlp_analyzer.py` run the real Analyzer for each Gloss Language, and skip when spaCy, its pipeline,
or the wordnet isn't installed. Set `WORDWEAVER_SKIP_SLOW=1` to skip them anyway.

### Changing the Project File Format

The `.wwproj` format lives in `src/wwformat`, and its payloads are defined in `src/wwformat/proto/wordweaver.proto`.
If you change the `.proto` file, regenerate `wordweaver_pb2.py` and its `wordweaver_pb2.pyi` type stub with the dev tools (`uv sync` installs them):

```bash
uv run python -m grpc_tools.protoc -I src/wwformat/proto --python_out=src/wwformat --pyi_out=src/wwformat src/wwformat/proto/wordweaver.proto
```

If the change means old files won't load, rebuild the bundled default Project too:

```bash
uv run python scripts/make_default_project.py
```

### Building the Documentation

To build the documentation use the `sphinx-build` command:

```bash
# With uv
uv run sphinx-build -b html docs docs/_build

# Or with pip (after installing sphinx)
sphinx-build -b html docs docs/_build
```

### Packaging

To package the application, use the `pyinstaller` module.

```bash
# With uv
uv run python -m PyInstaller Wordweaver.spec

# Or with pip (after installing PyInstaller)
python -m PyInstaller Wordweaver.spec
```

The packaged application will be in the `dist` directory.
You can then use the built binary to run the application.

When releasing a new version, update the version number in the `VERSION` file at the repository root and in `pyproject.toml`, and add the release to `CHANGELOG.md`.
The About dialog, the PyInstaller build and the Nix package all read `VERSION`.

To build an installer will depend on your operating system.
You must run the appropriate command for your system:

#### Windows

Instructions coming soon!

#### macOS

Instructions coming soon!

#### Linux

Instructions coming soon!

[0]: https://github.com/PrestonHager/Wordweaver/releases
[1]: https://www.python.org/downloads/
[2]: https://github.com/PrestonHager/Wordweaver
[3]: https://creativecommons.org/licenses/by/4.0/
[4]: https://software.sil.org/charis/
[5]: https://openfontlicense.org
[6]: https://www.reportlab.com/opensource/
[7]: https://creativecommons.org/publicdomain/zero/1.0/
[8]: https://spacy.io
[9]: https://docs.astral.sh/uv/
[10]: https://nixos.org/download.html
