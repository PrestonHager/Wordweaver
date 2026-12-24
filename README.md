# Wordweaver

[![Build](https://github.com/PrestonHager/Wordweaver/actions/workflows/python-app-build.yml/badge.svg)](https://github.com/PrestonHager/Wordweaver/actions/workflows/python-app-build.yml)
[![Test](https://github.com/PrestonHager/Wordweaver/actions/workflows/python-app.yml/badge.svg)](https://github.com/PrestonHager/Wordweaver/actions/workflows/python-app.yml)
[![Documentation Status](https://readthedocs.org/projects/wordweaver-app/badge/?version=latest)](https://wordweaver-app.readthedocs.io/en/latest/?badge=latest)

Wordweaver is a desktop app for inventing your own languages.
An invented language is called a constructed language, or *conlang*: think of Elvish in *The Lord of the Rings*, Klingon in *Star Trek*, or Dothraki in *Game of Thrones*.
Wordweaver helps you make one that hangs together, from its sounds and words to its grammar and writing system.

It's for worldbuilders, fiction writers, game designers, tabletop RPG players, hobby conlangers, and linguistics students and teachers.
You don't need a linguistics background to start.
The tutorial and the Glossary in the docs explain each term, and you can pick sounds by clicking them on a chart instead of learning phonetic symbols first.

With Wordweaver you can:

- Pick the sounds your language uses, and the ways they can go together.
- Generate new words that sound like they belong to the same language.
- Build a dictionary, starting from ready-made lists of basic words to translate.
- Set out the grammar: how words change for tense or number, and what order they go in.
- Design a writing system, draw its letters or symbols, and turn it into a font and a keyboard layout you can type with.
- Evolve a language over centuries into daughter languages, and see how each word changed.
- Write and translate texts, with word-by-word glosses under each line.
- Print a dictionary and a grammar sketch of your language as PDFs.

![Wordweaver with a Language open](docs/source/_static/screenshots/overview.png)

## Getting started

Download Wordweaver for your computer from the [latest release][0]:

- Windows: `Wordweaver-0.1.0-windows-x86_64-setup.exe`
- macOS (Apple Silicon): `Wordweaver-0.1.0-macos.dmg`. A download for Intel Macs comes with the next version.
- Linux: `Wordweaver-0.1.0-linux-x86_64.AppImage`

The builds aren't code signed yet, so Windows SmartScreen and macOS Gatekeeper warn you the first time you open Wordweaver.

Then follow the [Getting Started tutorial][11] to make your first Language, and see the [User Guide][12] for every page of the app.

## Features

- **Phonology and Phonotactics**: pick your Phonemes from the IPA chart, group them into Phoneme Classes, add Allophones, Stress and Tone,
  and set the Syllable Structures and Constraints that say which sounds can go together.
- **Word Generator**: generate Forms that follow your Phonotactics and Phoneme Frequency, then save them as Entries or use them to fill unfinished ones.
- **Lexicon and Concept Lists**: Entries with Forms, Glosses, Definitions and Tags, checked against your sounds,
  with links to WordNet and Concepticon, and seeding from a Concept List such as the Swadesh list.
- **Grammar**: Parts of Speech, Morphemes and Affixes, Grammatical Categories, Paradigm tables with Inflection Classes and Irregular Forms,
  Derivation, Word Order and Morphological Type.
- **Language families**: link daughter Languages to their parents on a family graph, write Sound Changes in standard notation or with a builder,
  and Recalculate the daughters to see every Entry, Paradigm and Text change.
  Semantic and Grammatical Changes, Intermediate Stages, Loanwords and Calques are there too.
- **Scripts and Glyphs**: draw each Grapheme's Glyph with Bézier tools, freehand strokes or composed pieces,
  then export the Script as an OpenType font and a keyboard layout for macOS, Windows and Linux.
- **Orthographies**: spell your Language's Forms in a Script, as an alphabet, abjad, abugida, syllabary or logography,
  with Spelling Rules for context, and read spelled text back into Forms.
- **Texts**: write Sentences from your Entries and show them with Interlinear Glosses, exportable as PDF or LaTeX.
- **Translator**: translate a sentence in your Gloss Language, like English, Spanish or French, into your Language, and fill any gaps it finds in your Lexicon.
  Its Analyzer is an optional install that runs from source, see the Contributing guide.
- **Exports**: a printable Dictionary PDF, a Grammar Sketch PDF, LIFT for other dictionary tools, and CSV.
- **Wordweaver API**: work on a Project from Python, from an AI agent over MCP, or from the `wwapi` command. See the [API docs][13].

See the [changelog](CHANGELOG.md) for everything in each release.

## Code signing policy

The Windows builds will be signed once SignPath Foundation accepts Wordweaver, and aren't yet:
free code signing provided by [SignPath.io](https://about.signpath.io), certificate by [SignPath Foundation](https://signpath.org).
The [code signing policy][15] says who approves each signature, and what Wordweaver sends over the network.

## Contributing

Bug reports, feature requests, code and documentation are all welcome.
The [Contributing guide][14] covers setup, tests, the Translator's Analyzer, the Project file format, the docs and packaging.

To run Wordweaver from source you need [uv][9], which installs Python 3.14 for you:

```bash
git clone https://github.com/PrestonHager/Wordweaver.git
cd Wordweaver
uv run wordweaver
```

## Bundled Concept Lists and texts

To seed a Lexicon, Wordweaver comes with these Concepticon lists:
Swadesh 100 (1955), Swadesh 215 (1955), Leipzig-Jakarta 100, Verb meanings 170, Pronouns 5, Concrete Nouns 200,
Body, Color, and Emotion 220, and Gabelentz Fieldwork 1074.

To start a Text, it comes with these passages to translate:
First Sentences (ten short everyday sentences), Aesop's *The North Wind and the Sun* in the English the International Phonetic Association has used since 1912,
Schleicher's *The Sheep and the Horses* (1868) in English, and *The Tower of Babel* (Genesis 11:1–9) in the King James Version.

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

[0]: https://github.com/PrestonHager/Wordweaver/releases/latest
[3]: https://creativecommons.org/licenses/by/4.0/
[4]: https://software.sil.org/charis/
[5]: https://openfontlicense.org
[6]: https://www.reportlab.com/opensource/
[7]: https://creativecommons.org/publicdomain/zero/1.0/
[8]: https://spacy.io
[9]: https://docs.astral.sh/uv/
[11]: https://wordweaver-app.readthedocs.io/en/latest/getting_started.html
[12]: https://wordweaver-app.readthedocs.io/en/latest/user_guide.html
[13]: https://wordweaver-app.readthedocs.io/en/latest/wordweaver_api.html
[14]: https://wordweaver-app.readthedocs.io/en/latest/contributing.html
[15]: https://wordweaver-app.readthedocs.io/en/latest/code_signing_policy.html
