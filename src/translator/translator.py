# translator/translator.py
#
# The Translator's public interface, which the UI and tests use. See the package docstring for what's built so far.

from collections.abc import Iterable

from grammar import PartOfSpeech
from interlinear import PRIMARY, OrthographyChoice
from lexicon import Entry, Form
from orthography import Orthography
from texts import Sentence
from translator.analyzer import AnalyzedSentence, Analyzer, SensePicker, TopSensePicker
from translator.backward import BackTranslation, Realizer, realizer_for, translate_sentence_back
from translator.forward import ForwardSentence, ForwardTranslation, LexicalGap, translate_sentence
from translator.gaps import coin_word, reuse_entry
from translator.matching import ConceptIndex, Match
from wordweaver_project import DEFAULT_GLOSS_LANGUAGE, Language

class Translator:
    """Translates between native-language text and one Language's Sentences, with an Analyzer for the native language.

    It reads the Language's Lexicon and Grammar each time, so it always sees the latest edits, and it only changes the
    Language through the core's own interfaces, like Text.add_sentence.
    """

    def __init__(self, language: Language, analyzer: Analyzer, picker: SensePicker | None = None):
        """
        :param analyzer: Analyzer: Reads native-language text into sentences. Tests use a FixedAnalyzer.
        :param picker: SensePicker | None: Picks each token's sense. None picks the sense the Analyzer ranked most likely.
        """
        self.language = language
        self.analyzer = analyzer
        self.picker: SensePicker = picker if picker is not None else TopSensePicker()

    def translate_forward(self, text: str) -> ForwardTranslation:
        """Translate native-language text, a sentence or a whole paragraph, into the Language.

        Nothing is added to the Language: use ForwardTranslation.add_to to put the result in a Text.
        """
        return self.translate_analyzed(self.analyzer.analyze(text))

    def translate_analyzed(self, sentences: Iterable[AnalyzedSentence]) -> ForwardTranslation:
        """Translate sentences that were already analyzed, like ones with a sense picked by hand, without analyzing the text again."""
        index = ConceptIndex(self.language.lexicon)
        return ForwardTranslation(tuple(self._sentence(sentence, index) for sentence in sentences))

    def translate_back(self, sentence: Sentence, gloss_language: str = DEFAULT_GLOSS_LANGUAGE, realizer: Realizer | None = None,
                       orthography: Orthography | OrthographyChoice | None = PRIMARY) -> BackTranslation:
        """Translate a Sentence of the Language back into the Gloss Language: its gloss line and a free translation.

        Nothing is changed in the Language: use BackTranslation.fill to write the free translation into the Sentence.

        :param gloss_language: str: The Project's Gloss Language, which picks the built-in Realizer (see backward.realizer_for).
        :param realizer: Realizer | None: Writes the free translation instead of the built-in one, like an LLM smoothing it (#280).
        :param orthography: The Orthography the Interlinear Gloss's first line is spelled in, as in interlinear_gloss.
        """
        realizer = realizer if realizer is not None else realizer_for(gloss_language)
        return translate_sentence_back(self.language, sentence, realizer, orthography)

    def fill_gap(self, gap: LexicalGap, entry: Entry | None = None, *, form: Form | str | None = None,
                 part_of_speech: PartOfSpeech | None = None, syllables: tuple[int, int] = (1, 3), seed: int | None = None) -> Match:
        """Fill a Lexical Gap from a translation, so translating again uses the word. Returns the Entry and Definition that fill it.

        - With an `entry`, reuse it: it gets another Definition with the gap's lemma as its Gloss and the gap's Concept Reference.
          If it already has one with that reference, nothing changes.
        - With no `entry`, coin a word: a new Entry with that one Definition, and a Form from the Word Generator, or `form` if it's given.
          `syllables` and `seed` go to the Word Generator, and `part_of_speech` is the new Entry's, if given.
          An empty `form` makes an unfinished Entry, to give a Form later.

        Sentences already in a Text keep the gap's Unknown Word: translate again to get the word.

        :raises KeyError: If `entry` isn't in the Language's Lexicon.
        :raises ValueError: If `entry` is an Affix, if `form` or `part_of_speech` is given with an `entry`, or when coining,
            if the sense already has a Definition or the Word Generator can't make a Form.
        """
        if entry is not None:
            if form is not None or part_of_speech is not None:
                raise ValueError("A Form or Part of Speech is only for coining a word, not for reusing an Entry")
            return reuse_entry(self.language, gap, entry)
        return coin_word(self.language, gap, form, part_of_speech, syllables, seed)

    def _sentence(self, sentence: AnalyzedSentence, index: ConceptIndex) -> ForwardSentence:
        return translate_sentence(sentence, self.picker.pick(sentence), index, self.language.grammar)

__all__ = ["Translator"]
