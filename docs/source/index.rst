.. Wordweaver documentation master file, created by
   sphinx-quickstart on Wed Apr  3 19:04:20 2024.
   You can adapt this file completely to your liking, but it should at least
   contain the root `toctree` directive.

Wordweaver Documentation
========================

Wordweaver is a free desktop app for making your own languages, called :term:`conlangs <Conlang>` (constructed languages).
It runs on Windows, macOS and Linux, and it keeps each of your languages in a Project file on your computer.

It's for anyone who wants a language that feels real: worldbuilders, writers, game designers, tabletop RPG players,
hobby conlangers, and linguistics students and teachers.
You don't need a linguistics background.
The app walks you through each part, and the :doc:`glossary` explains the terms as you meet them.

.. image:: _static/screenshots/overview.png
   :alt: The Wordweaver window, with the sidebar on the left and the Overview page showing a Project's Languages and their family graph.

With Wordweaver you can:

- Pick your language's sounds from the IPA chart, and set the rules for how they make syllables.
- Generate words that sound like they belong together, and keep them in a Lexicon with their meanings.
- Build its grammar: prefixes and suffixes, inflection tables, and word order.
- Write it in the Latin alphabet, or design a Script of your own.
- Write Texts in it, with a word-by-word gloss under each sentence.
- Evolve it over centuries with sound changes, and branch it into a family of daughter languages.
- Print a dictionary or a grammar sketch as a PDF, or export your words to a spreadsheet.

Where to start
--------------

1. :doc:`installation`: download Wordweaver and get it running on your computer.
2. :doc:`getting_started`: make your first Language, step by step.
3. :doc:`user_guide`: what every page of the app is for, and how to do the common tasks.
4. :doc:`glossary`: what the language words mean, like Phoneme or Affix.

When you want to go deeper on one topic, like language families or drawing a Script, pick a guide from the **Guides** list below.

If something in these docs is missing or unclear, please `open an issue <https://github.com/PrestonHager/Wordweaver/issues>`_.

For developers and contributors
-------------------------------

To work on a Project from a program or an AI agent, see the :doc:`wordweaver_api`.
If you want to help make Wordweaver better, see :doc:`contributing`.
We need developers, designers, writers, and artists.
If you want to use the application's code in your own project, see the :doc:`api_reference`.

.. toctree::
   :maxdepth: 1
   :caption: Contents:

   installation
   getting_started
   user_guide
   glossary
   code_signing_policy

.. toctree::
   :maxdepth: 1
   :caption: Guides:

   guides/typing_ipa
   guides/sounds
   guides/lexicon
   guides/grammar
   guides/scripts
   guides/keyboards
   guides/orthographies
   guides/texts
   guides/translator
   guides/language_families
   guides/language_changes
   guides/exports

.. toctree::
   :maxdepth: 1
   :caption: For developers:

   wordweaver_api
   contributing
   api_reference

Indices and tables
==================

* :ref:`genindex`
* :ref:`modindex`
* :ref:`search`
