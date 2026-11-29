# translator/translator.py
#
# The Translator's public interface, which the UI and tests use. See the package docstring for what's built so far.

from collections.abc import Iterable

from translator.analyzer import AnalyzedSentence, Analyzer, SensePicker, TopSensePicker
from translator.forward import ForwardSentence, ForwardTranslation, translate_sentence
from translator.matching import ConceptIndex
from wordweaver_project import Language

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

    def _sentence(self, sentence: AnalyzedSentence, index: ConceptIndex) -> ForwardSentence:
        return translate_sentence(sentence, self.picker.pick(sentence), index, self.language.grammar)

__all__ = ["Translator"]
