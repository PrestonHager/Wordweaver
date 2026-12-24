# The Translator is a sub-project behind an Analyzer seam

Spec #27 adds a Translator that turns native-language text into Sentences in a Language, and back.
It needs an NLP library, WordNet senses, and maybe an LLM, none of which the rest of the app should have to know about or load.
So it's a separate sub-project: it depends on the core domain, and the core never depends on it.

## Decision

- **Where it lives**: the `src/translator/` package. It's imported as `translator`, like `wwformat`, since `src/` is on the path,
  so it needs no packaging changes and its tests run with the rest: `test/test_translator.py`, under the same
  `python -m unittest discover -s test -t .` command.
- **The boundary**: no module in `src/` outside the package imports it, except the app shell, `main.py`, which may import it to put the
  Translator page in the sidebar. A test in `test/test_translator.py` checks this, so it can't slip.
  The Translator reads the core through its public interfaces (the Lexicon's Entries and their Definitions and Concept References,
  the Grammar, Senses from `senses.py`) and writes to it only through them too, like `Text.add_sentence`.
  The core sees what it makes as ordinary Sentence tokens: a word is a `WordToken`, and a Lexical Gap stands in the Sentence as an
  `UnknownWordToken` of its lemma until it's filled, so the Sentence saves and edits like any other.
- **The Analyzer seam**: the NLP library only comes in through the `Analyzer` protocol in `translator/analyzer.py`.
  `analyze(text)` gives back `AnalyzedSentence`s, each with its native text and its `AnalyzedToken`s. A token has its text, a lemma,
  a Universal Dependencies Part of Speech tag and features, a `Role` (subject, verb, object, or other) with the index of the token it depends on,
  and candidate Senses, most likely first.
  Picking one sense per token is a second, smaller seam, the `SensePicker` protocol. The built-in one takes the top-ranked sense.
  Tests use `FixedAnalyzer`, which hands back fixed sentences, so no models are ever loaded in the fast suite.
- **The forward pipeline** (`translator/forward.py`): pick each token's sense, match it to a Definition by its Concept Reference
  (`translator/matching.py`), pick each word's Paradigm cell, put the words in the Language's Word Order by their Roles
  (`translator/ordering.py`), and build the tokens. Words with no sense, like "the", are dropped and listed on the result.
- **The public interface** is the `Translator` class: translate forward, translate back, and fill a Lexical Gap.
  This first step builds `translate_forward`, plus `translate_analyzed` for running the pipeline again on sentences that are already analyzed.

### Decisions made along the way

- The picked sense is the top-ranked one, and if it has no Definition it's a Lexical Gap, even when a lower-ranked sense has one.
  Falling back would quietly translate a different meaning.
- When several Entries have a Definition for the same sense, like synonyms, the first in the Lexicon is used, and the others are on the result.
- Affixes can't be words, so they never match. Unfinished Entries do: the sense isn't missing, only the Form is.
- Each word's Paradigm cell comes from its Universal Dependencies features (#275, `translator/features.py`). A built-in table maps each
  feature's values to Leipzig abbreviations, like `Number=Plur` to PL, and a Value matches by its abbreviation or by the Leipzig one for its name.
  A Category is the one for a feature when any of its Values matches any of that feature's abbreviations, whatever the Category is called.
  - A feature the word's Paradigm has no Category for is dropped quietly, even when another Part of Speech has one, like English verbs'
    Number agreement in a Language that marks number only on nouns. Otherwise every English verb would report a loss.
  - A feature whose Category is there but has no Value for it, like `Number=Dual` with only singular and plural, or whose Category another
    feature already filled, is a `FeatureLoss` on the word and on `ForwardSentence.losses`. The cell uses the Category's first Value instead.
  - A Category no feature fills uses its first Value, so a word that doesn't inflect still gets its one cell, which is its own Form.
    `Texts.check_tokens` won't take no Values for an Entry that inflects, so "no Values" wasn't an option.
  - The table isn't stored or user-editable. The Value abbreviations it matches are, so renaming PL is how a user steers it, and a stored
    table would need file-format fields and a page for little gain. `translate_sentence` takes a `FeatureMapping` for a different table.
  - Fused Values, like one marked `PST.PFV`, aren't split, so they only match a feature that maps to that whole abbreviation.
- Ordering uses the Analyzer's roles, not `word_order_shift.reorder`'s guesses from Parts of Speech. Each word goes with the subject,
  verb, or object it depends on, keeping its native order inside that phrase. Anything that depends on none of them goes with the verb.
  A free Word Order, or a sentence with no verb, keeps the native order.
- Punctuation at either end of a sentence stays there. Punctuation inside it is dropped, since one Sentence is one clause for now.
- The page (#278) analyzes on a `QThread`, since the real Analyzer loads its models the first time, and runs the rest of the pipeline on the main thread,
  since it reads the Lexicon and is quick. It keeps the sentences as the Analyzer read them and the senses picked by hand, and re-ranks those tokens
  for `translate_analyzed`, so the sense pickers keep listing senses in the Analyzer's order.
- The page finds the real Analyzer by importing `translator.nlp_analyzer` and calling its `make_analyzer()`, which raises an ImportError or OSError
  when spaCy, its pipeline, or the wordnet is missing (ADR 0008). Since it loads nothing, the page calls it up front, when it's set up and shown,
  to say what's missing before you try, and offers to download the wordnet itself, since that's the one part it can fetch.
- Coining a word from the page starts its Part of Speech on the Language's one named like the sense's, like noun, so the word can inflect.

## Where the rest of #27 plugs in

- **#276 Lexical Gaps**: `Translator.fill_gap(gap, ...)`, taking a `LexicalGap` from the result, in a `gaps.py`. Filling it adds a Definition
  with the gap's Concept Reference through the Lexicon, and the next translation picks it up, since the Translator re-reads the Lexicon each time.
- **#277 the real Analyzer**: a class with `analyze` in its own module, loading its models lazily, once. Nothing else changes.
- **#278 the Translator page**: `translator/page.py`, added to the sidebar's Language section by `main.py`, since it makes Sentences in the picked
  Language (ADR 0006). Changing a word's sense re-ranks that token's senses and calls `translate_analyzed`, so the text isn't analyzed again.
- **#279 back-translation**: `Translator.translate_back(sentence, gloss_language, realizer)`, in `backward.py`, built on `interlinear.py`.
  It gives a `BackTranslation`: the Sentence's Interlinear Gloss and gloss line, its `GlossedWord`s with the role each one has, and a free
  translation, which `BackTranslation.fill(text)` writes into the Sentence. Roles come from `word_order_shift.reorder`, putting the Sentence
  in SVO. A `Realizer` writes the free translation: a rule-based English one (articles, plural -s, past and future, agreement, a dropped
  subject put back from the verb's person), or the gloss line for other Gloss Languages until #281. A Sentence whose roles can't be found,
  like one with no verb or in a free Word Order, keeps its own order. Unknown Words are read as nouns, since they're mostly Lexical Gaps.
- **#280 the LLM sense picker**: a second `SensePicker`, passed to the Translator. Its explanation goes in `SensePick.explanation`. Done, see ADR 0010.
- **#281 other Gloss Languages**: an Analyzer for that language, whose Senses come from Open Multilingual Wordnet, so they match the Concept
  References linked under that Gloss Language.

## Considered Options

- **A top-level package next to `src/`, with its own tests folder**: a harder boundary, but `-s test` wouldn't find its tests,
  and the PyInstaller spec and the path setup in every test would need changes.
- **Modules in `src/` named `translator_*.py`**: no new package, but nothing would mark or check the boundary.
- **Reuse `word_order_shift.reorder`** for the Word Order: it already reorders Sentences, but it has to guess the subject and object from
  Parts of Speech and gives up on many sentences, while the Analyzer gives the roles outright.

## Consequences

- New Translator code goes in the package, and the core can't call it. If the core ever needs something from it, that's a sign the thing
  belongs in the core instead.
- The fast suite never needs an NLP library. Tests for the real Analyzer (#277) are slow tests that skip when its models aren't installed.
