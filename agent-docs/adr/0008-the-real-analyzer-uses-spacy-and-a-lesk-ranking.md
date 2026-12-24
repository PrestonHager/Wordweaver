# The real Analyzer uses spaCy and a Lesk ranking

The Translator's Analyzer seam (ADR 0007) needs a real implementation (#277): tokens, lemmas, Universal Dependencies Parts of Speech
and features, dependency roles, and Open English WordNet senses ranked for each content word. It has to work offline once installed,
and one sentence has to take about a second or less after loading.

## Decision

- **spaCy**, with the small English pipeline `en_core_web_sm`, in `translator/nlp_analyzer.py` as `SpacyAnalyzer`.
  It's an optional dependency group, `translator` in `pyproject.toml`, so the core app installs without it.
  The pipeline isn't on PyPI, so `tool.uv.sources` points uv at spaCy's own release wheel.
- **Senses come from `senses.lookup_for("en")`**, the same `WordNetSenses` the Concept Reference picker uses, so a token's Senses are the same type,
  with the same IDs, as the Concept References on Definitions, and matching works. Candidates are filtered by Part of Speech
  (NOUN to `n`, VERB to `v`, ADJ to `a` and `s`, ADV to `r`). Proper nouns, numbers, auxiliaries, and function words get none.
- **Word-sense disambiguation is a simplified Lesk ranking** (`LeskRanker`): a sense whose gloss and lemmas share more content words
  with the rest of the sentence comes first, and ties keep Open English WordNet's own order.
- **Three swappable parts**: the spaCy pipeline by name, which decides the native language; the `SenseLookup`; and the `SenseRanker`.
  #281 passes another language's pipeline and an Open Multilingual Wordnet lookup, and #280's LLM is a `SensePicker` that picks from the
  ranked list afterwards, so neither needs to change this module.
- **Roles**: the sentence root is VERB when it's a verb or auxiliary. Its `nsubj`/`nsubjpass`/`csubj` dependents are SUBJECT and
  its `dobj`/`obj` dependents are OBJECT. Everything else, including subjects and objects of subordinate clauses, is OTHER and goes with its head.
- **Errors**: `make_analyzer()`, which the Translator page (#278) calls, checks everything is there without loading it. It, and `analyze`, raise
  `SpacyNotInstalledError` (an `ImportError`) when spaCy is missing, `ModelNotInstalledError` (an `OSError`) when its pipeline is,
  and `WordNetNotDownloadedError` (a `senses.NotDownloadedError` and an `OSError`) when the wordnet is, so the page only has to catch the built-in two.
  It doesn't analyze with no senses, since every word would then look like it was dropped.
- **Loading**: spaCy is only imported on the first `analyze`, and the pipeline loads once behind a lock, about a second. NER is excluded,
  since it isn't used. After that, a sentence takes tens of milliseconds.

## Considered Options

- **Stanza**: more accurate UD parses and native UD treebank labels, but it needs PyTorch, which is hundreds of MB, and is several times slower
  per sentence on a CPU. Its models are downloaded at runtime to a cache, where spaCy's are an ordinary installed package.
  spaCy's English pipeline uses ClearNLP labels (`dobj`, `nsubjpass`), which we map, but its Parts of Speech and morphological features are UD.
- **Most common sense only** (`DictionaryOrderRanker`, kept for comparison and for callers that want it): Open English WordNet keeps
  Princeton WordNet's sense order, which was by frequency in a tagged corpus, and the most common sense is a strong baseline.
  But it can never use the context, so "money in the bank" would get the river bank.
- **Full Lesk with examples and related synsets**: better coverage, but the `Sense` type has only a gloss and lemmas, and walking relations
  costs a lookup per candidate. The simple version only reorders senses when the sentence actually shares words with a gloss, so in the worst
  case it falls back to the most common sense.

## Consequences

- Lesk is sparse: short glosses often share no words with the sentence, and then the most common sense wins. The UI (#278) lets the user change it.
- A stray overlap can promote a wrong sense. Only content words count, and common words in glosses are ignored, to keep that rare.
- The slow tests in `test/test_nlp_analyzer.py` skip when spaCy, its pipeline, or the wordnet is missing, or when `WORDWEAVER_SKIP_SLOW` is set.
- Other Gloss Languages (#281) use the same Analyzer with another pipeline and Open Multilingual Wordnet senses. See ADR 0009.
