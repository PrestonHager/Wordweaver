# Other Gloss Languages use a spaCy pipeline and Open Multilingual Wordnet

The Translator reads text in the Project's Gloss Language (#281). The real Analyzer (ADR 0008) was English only, though the Lexicon's
Concept References already work for about thirty Gloss Languages through Open Multilingual Wordnet (`senses.lookup_for`).

## Decision

- **`make_analyzer(gloss_language: str = "en")`** builds the `SpacyAnalyzer` for a Gloss Language code, like `es` or `es-MX`, by its primary subtag:
  the spaCy pipeline in `SPACY_PIPELINES`, and the `SenseLookup` from `senses.lookup_for`, so a token's Senses are the same Open Multilingual
  Wordnet senses, with the same ILI IDs, that the Concept Reference picker links Definitions to, and matching works unchanged.
  An ILI is the same concept in every wordnet, so Spanish *perro* and Open English WordNet's *dog* are both `i46360`.
- **Supported**: English, Spanish (`es_core_news_sm`), and French (`fr_core_news_sm`). Both new pipelines go in the `translator` extra, through
  `tool.uv.sources` like English's. A Gloss Language is supported only when it has both a pipeline in `SPACY_PIPELINES` and a wordnet.
  We only list pipelines we've tested, and README's Translator section says how to add one.
- **Unsupported** Gloss Languages raise `UnsupportedGlossLanguageError`, an `OSError` like a missing pipeline, so the Translator page,
  which catches `ImportError` and `OSError`, shows its message. It names the Gloss Language and the ones the Translator reads.
  It never falls back to English, since an English parse of Spanish text would look like a translation and be nonsense.
- **A lowercase proper noun is looked up as a noun.** The small pipelines sometimes tag a common noun as `PROPN`,
  like *perro* in Spanish's "El perro bebe leche.", and proper nouns get no senses. Every Gloss Language we read capitalizes real proper nouns.
  The token keeps its tagged Part of Speech.
- **The ranker is still `LeskRanker`.** It compares the sentence's lemmas with each sense's lemmas and gloss, which in OMW is the wordnet's own
  definition when it has one and otherwise the ILI's English one, so Spanish context words can still pick a sense, like *banco* with *dinero*.
- **Back-translation** needs nothing new: `backward.realizer_for` already gives any Gloss Language but English the gloss line as its free translation.
- **The UD features and roles** need nothing new either. The Spanish and French pipelines use UD dependency labels (`nsubj`, `obj`),
  which `nlp_analyzer` already maps, and `features.py` maps UD features whatever the language.

## Considered Options

- **Every OMW language spaCy has a pipeline for** (Catalan, Danish, Dutch, Finnish, Greek, Italian, Japanese, Chinese, and more): one line each,
  but untested. Japanese and Chinese need extra tokenizer packages, and a pipeline whose lemmas don't match the wordnet's would look like
  a Lexicon full of Lexical Gaps. Adding one is a pipeline, a wheel, and a slow test.
- **Stanza**, which has UD models for many more languages: rejected for the same reasons as in ADR 0008, PyTorch and its size.
- **A separate extra per language**: smaller installs, but more to explain, and the pipelines are about 15 MB each.

## Consequences

- Open Multilingual Wordnet has no sense frequencies, and lists a word's synsets in ILI order, which is close to arbitrary. With no context
  clue Lesk keeps that order, so the first sense is a much weaker guess than in English: Spanish *agua*'s first synset is a toad.
  The Translator page lets the user pick another. Ordering by Open English WordNet's sense order through the ILI would help, but
  would need it downloaded as well, and it's left for later.
- The small pipelines mis-tag more than English's: French "Les chiens mangent." parses *mangent* as an adverb. Bigger pipelines
  (`_md`, `_lg`) would be better but are 40 to 500 MB.
- `es_core_news_sm` is GPL 3.0 and `fr_core_news_sm` LGPL-LR, which Wordweaver's GPL 3.0 is compatible with. The README lists them.
- The slow tests in `test/test_nlp_analyzer.py` cover Spanish fully and French with a smoke test, and skip, like English's, when the pipeline
  or wordnet is missing or `WORDWEAVER_SKIP_SLOW` is set.
