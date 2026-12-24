The Translator in depth
=======================

This guide covers installing the Translator's Analyzer, checking its translations, and the optional LLM.
For the short version, see :ref:`Translator` in the User Guide.

The **Translator** page turns text in your Gloss Language, a sentence or a whole paragraph, into Sentences in the picked Language.
It works offline, and it doesn't learn from your Language: it matches each word's exact sense to one of your Definitions,
and puts the words in the Language's Word Order.

It finds a word through the sense linked to its Definition (see :ref:`concept-references-and-the-sense-picker`), so link senses with **Link Sense…** in the Entry editor first.
That's how *bank* the river side and *bank* the business can be two different words.

.. contents:: In this guide
   :local:
   :depth: 2

.. _installing-the-analyzer:

Installing the Analyzer
-----------------------

The Translator reads your text in the Project's Gloss Language with an Analyzer: `spaCy <https://spacy.io>`_ and its small pipeline
for that language find each word's lemma and its role in the sentence, and the wordnet your Concept References come from gives its likely senses.
It reads these Gloss Languages:

- **English** (``en``), with ``en_core_web_sm`` and Open English WordNet.
- **French** (``fr``), with ``fr_core_news_sm`` and Open Multilingual Wordnet's French wordnet.
- **Spanish** (``es``), with ``es_core_news_sm`` and Open Multilingual Wordnet's Spanish wordnet.

For any other Gloss Language, the page says it can't read it yet, rather than guessing.
Open Multilingual Wordnet doesn't know which sense of a word is the most common, so in French and Spanish the first sense picked is more often wrong
than in English. Check each word's sense, and pick another where it guessed wrong.

They're an optional part of Wordweaver, so the rest of the app runs without them. Install them once, and then translating works offline.
For now, you can only add them to Wordweaver when you run it from source (see :doc:`/contributing`), not to the downloaded app.

From Wordweaver's folder, with `uv <https://docs.astral.sh/uv/>`_:

.. code-block:: bash

    uv sync --extra translator

Or with pip:

.. code-block:: bash

    python -m pip install spacy
    python -m spacy download en_core_web_sm

With pip, download your Gloss Language's pipeline in place of ``en_core_web_sm``, like ``es_core_news_sm``. uv installs all three.

The wordnet is the same download the Lexicon uses for Concept References. If it isn't downloaded yet, the Translator page has a
button to download it, like **Download Open English WordNet**, or you can download it from **Link Sense…** in the Entry editor. It needs the internet once.

Until everything's installed, the page says what's missing, like *spaCy isn't installed*, and the **Translate** button is off.
After installing spaCy, restart Wordweaver. **Check Again** looks again without restarting, like after downloading the wordnet another way.
The first translation after starting loads the pipeline, which can take a little while. The window stays responsive while it does.
Translating Sentences back doesn't need any of this.

Translating
-----------

Type your text and click **Translate**, or press **Ctrl+Enter**. Each sentence gets a card:

- The native sentence, and under it the translation laid out like an Interlinear Gloss, spelled in the primary Orthography, or in IPA.
- **Words** lists each content word, the sense picked for it, and the Entry it became, like */riba/ 'bank'*. If several Entries have that sense, like synonyms, the first in the Lexicon is used, and the rest are named when you hover over it.
- A word is inflected for what the native word marks, like a plural or a past tense, where the Language's Grammar has a Value for it.
  If the word marks something the Language can't express on it, like a dual where nouns only have singular and plural, a red line under the word says so, and which Value it uses instead.
- Words with no sense of their own, like *the*, are left out, and the card says which.

The sense picked for a word is the one the Analyzer thought most likely, or the LLM's pick if you turned it on (see `Using an LLM to pick senses`_). If it guessed wrong, pick another in the word's list, and the translation updates straight away, without reading the text again.

Lexical Gaps
------------

A sense with no Definition in the Language is a Lexical Gap. It shows in red in the translation, and the **Lexical Gaps** card lists each one once, with two ways to fill it:

- **Coin Word…** makes a new Entry with that sense. Its Form starts as one from the Word Generator, which you can change or **Generate** again,
  and its Part of Speech starts as the one named like the sense's, like *noun*. Leave the Form blank to add it unfinished and give it a Form later on the Lexicon page.
- **Use Entry…** gives an Entry you already have another Definition with that sense. Affixes aren't listed, since they can't be words on their own.

Either way, the translation updates to use the word.

Adding the result to a Text
---------------------------

Pick a Text, or **New Text…**, and click **Add Sentences**. Each sentence becomes a real Sentence at the end of the Text, with the native sentence as its free translation,
so it edits like any other on the Texts page. A Lexical Gap you didn't fill goes in as a word that isn't in the Lexicon, to coin there.
**Open in Texts** shows the Text.

Translating Sentences back
--------------------------

Click **Back from** *your Language* at the top of the page to read a Sentence in your Gloss Language. This doesn't need the Analyzer.
Pick a Text and one of its Sentences, and the page shows:

- **Word by word**: each word's Gloss, with its Values' abbreviations, like *dog-PL see-PST*, from its Interlinear Gloss.
  If a word isn't in the Lexicon or doesn't fit its Paradigm, a red line says so.
- **Free translation**: a smooth sentence made from those Glosses, like *The dogs saw.* English gets a proper sentence.
  Other Gloss Languages, set in **Project Settings…**, get the word-by-word line for now.

Click **Fill Translation** to put it in the Sentence's free translation, replacing the one it has. The button is off when they're already the same.

.. _using-an-llm-to-pick-senses:

Using an LLM to pick senses
---------------------------

Picking each word's sense is the hardest step, and the built-in picker only goes by which words a sense's definition shares with the sentence.
You can turn on an LLM, Anthropic's Claude, to pick the senses instead and say why. It's off until you turn it on, and the Translator works fully without it.

.. warning::

   Turning it on sends text to an outside service, Anthropic. Each sentence you translate goes there, with the candidate senses of its words that have more than one.
   When you click **Smooth with LLM**, the Sentence's word-by-word gloss and its free translation go there too.
   Nothing else from your Project is sent: not its name, your Language's name, its words, or its other Texts.
   What Anthropic does with it is up to its own terms, so leave it off for anything you want to keep private.

To turn it on, scroll to **Pick senses with an LLM** at the bottom of the Translator page and tick the box. It's an app setting, like the theme,
so it's the same for every Project you open, and it's never saved in a Project file.

It needs:

- The ``anthropic`` package, which ``uv sync --extra translator`` installs. With pip, ``python -m pip install anthropic``.
- An Anthropic API key. Set the ``ANTHROPIC_API_KEY`` environment variable before starting Wordweaver, or click **Save Key…** to keep it in your
  system's keyring, which needs the ``keyring`` package (``uv sync --extra translator`` installs that too). The key is never saved in the Project or in the app's settings file.
- The internet, each time you translate.

**Model** is the Claude model it asks, ``claude-sonnet-5-5`` unless you pick another. Leave it blank to go back to that one.

With it on, **Translate** asks the LLM once a sentence, after reading the text, and the window stays responsive while it waits.
Words with only one sense aren't asked about. Each word the LLM picked says why under its sense, like *✦ Picked by the LLM: a dog is more likely to see a river bank.*
You can still pick another sense, and picking the LLM's again brings its explanation back, without asking it again.

If it can't be used, like with no internet or no API key, the senses come from the built-in picker instead, and the page says why next to the
translation and on the setting. Translating still works.

Translating back, **Smooth with LLM** asks it to make the free translation read naturally. Check that it still says what the gloss does,
then **Fill Translation** as usual. If it fails, the built-in free translation stays.
