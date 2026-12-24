# translator/__init__.py

"""The Translator: native-language text into Sentences in a Language, and Sentences back (spec #27, ADR 0007).

It's a sub-project: it depends on the core domain, and the core never imports it.
It only reaches into the core through Sentences, Entries and their Definitions and Concept References, the Grammar,
and the Lexical Gaps it reports, and changes the Language only through the core's own interfaces.
The one exception is the app shell, `main.py`, which may import it to put the Translator page in the sidebar.
test_translator.py checks that no other module outside this package does.

Layout:

- `analyzer.py`: the Analyzer seam, the only place an NLP library comes in. An Analyzer reads text into AnalyzedSentences,
  whose tokens have a lemma, a Universal Dependencies Part of Speech and features, a Role (subject, verb, object, or other)
  with the token it depends on, and candidate WordNet Senses, most likely first. A SensePicker then picks one sense per token.
  FixedAnalyzer hands back fixed sentences, for tests.
- `matching.py`: a ConceptIndex finds the Definitions whose Concept Reference is a sense.
- `ordering.py`: puts words in the Language's Word Order by their Roles.
- `features.py`: maps a word's Universal Dependencies features to the Values of its Paradigm, by Leipzig abbreviations,
  and reports what the picked cell can't express.
- `forward.py`: the forward pipeline, from AnalyzedSentences to ForwardSentences, whose tokens go into a Text as real Sentences.
- `backward.py`: the backward pipeline, from a Sentence's Interlinear Gloss to a BackTranslation: its gloss line, its words with
  their roles, and a free translation a Realizer writes. English has a rule-based Realizer, and other Gloss Languages get the gloss line.
- `translator.py`: the Translator, the public interface the UI uses: translate forward, translate back, and fill a Lexical Gap.
- `llm.py`: the optional LLM (#280, ADR 0010): LlmSensePicker, a second SensePicker with an explanation for each pick, and LlmRealizer,
  which smooths a back-translation. Both sit on an LlmClient, which AnthropicClient implements, and fall back to the built-in ones on failure.
- `settings.py`: the app setting that turns the LLM on, which is off by default and kept in QSettings, never in the Project.
- `page.py`: the Translator page. It isn't imported here, so loading the package doesn't load Qt.

Where the rest of #27 goes:

- #276 Lexical Gaps: done. `Translator.fill_gap` (in `gaps.py`) coins a word with the Word Generator, or gives an existing Entry
  another Definition, with the gap's Concept Reference. Until then, gaps stand in the Sentence as Unknown Words.
- #277 the real Analyzer: an `nlp_analyzer.py` with a class that has `analyze`, loading its models lazily,
  and a `make_analyzer()` the page calls, raising ImportError or OSError when the library or models are missing.
- #278 the Translator page: done. `page.py` in this package, added to the sidebar's Language section by `main.py` (ADR 0006).
  It changes a picked sense with `Translator.translate_analyzed`, so it doesn't analyze the text again.
  It checks and loads the real Analyzer with `make_analyzer()` from `nlp_analyzer.py`, and says how to install what's missing.
  Picking a Sentence of a Text on the page translates it back, and can fill its free translation.
- #280 the LLM sense picker: done. `llm.LlmSensePicker`, a second SensePicker, whose explanations go in SensePick.explanation,
  and `llm.LlmRealizer`, passed to `Translator.translate_back`. The page asks it on its analyzing thread, only with the setting on.
- #281 other Gloss Languages: done. `nlp_analyzer.make_analyzer(gloss_language)` picks the language's spaCy pipeline from
  `SPACY_PIPELINES` and its Open Multilingual Wordnet senses, and says when it can't read a Gloss Language (ADR 0009).
  Back-translation's free translation is the gloss line for any Gloss Language without a Realizer in `backward.realizer_for`.
"""

from translator.analyzer import (PUNCTUATION_POS, AnalyzedSentence, AnalyzedToken, Analyzer, FixedAnalyzer, Role, SensePick, SensePicker,
                                 TopSensePicker)
from translator.backward import BackTranslation, EnglishRealizer, GlossedWord, GlossLineRealizer, Realizer, WordKind
from translator.features import DEFAULT_MAPPING, DEFAULT_TABLE, FeatureLoss, FeatureMapping
from translator.forward import ForwardSentence, ForwardTranslation, LexicalGap, TranslatedWord
from translator.matching import ConceptIndex, Match
from translator.translator import Translator

__all__ = ["DEFAULT_MAPPING", "DEFAULT_TABLE", "PUNCTUATION_POS", "AnalyzedSentence", "AnalyzedToken", "Analyzer", "BackTranslation",
           "ConceptIndex", "EnglishRealizer", "FeatureLoss", "FeatureMapping", "FixedAnalyzer", "ForwardSentence", "ForwardTranslation",
           "GlossLineRealizer", "GlossedWord", "LexicalGap", "Match", "Realizer", "Role", "SensePick", "SensePicker", "TopSensePicker",
           "TranslatedWord", "Translator", "WordKind"]
