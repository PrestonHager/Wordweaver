# translator/page.py
#
# The Translator page (#278): type native-language text, translate it into the picked Language, check the sense picked for
# each word, fill the Lexical Gaps, and add the result to a Text as real Sentences.
# main.py puts it in the sidebar's Language section, since it makes Sentences in the picked Language (ADR 0006).
#
# Analyzing can be slow, since the real Analyzer (#277) loads NLP models the first time, so it runs on a thread.
# Everything after that, matching senses to Definitions and ordering the words, is quick and reads the Lexicon,
# so it runs here on the main thread. Changing a word's sense re-ranks that token's senses and runs only that part again,
# with Translator.translate_analyzed, so the text isn't analyzed again.
#
# With the LLM sense picker turned on (#280, ADR 0010), the thread also asks it for each sentence's senses after analyzing,
# and the page keeps its picks and explanations like senses picked by hand, so changing a sense doesn't ask it again.
# If it fails, the built-in picker's senses are used and the page says why. Smoothing a back-translation runs on a thread too.

import importlib
import os
import sys
from collections.abc import Callable, Sequence
from dataclasses import replace
from importlib.util import find_spec

from PyQt6.QtCore import QThread, Qt, pyqtSignal
from PyQt6.QtGui import QKeySequence, QShortcut
from PyQt6.QtWidgets import (QButtonGroup, QCheckBox, QComboBox, QDialog, QDialogButtonBox, QFrame, QGridLayout, QHBoxLayout, QInputDialog, QLabel, QLineEdit, QListWidget,
                             QListWidgetItem, QPlainTextEdit, QScrollArea, QSizePolicy, QVBoxLayout, QWidget)

from borrow_dialog import form_problems
from grammar import PartOfSpeech
from interlinear import interlinear_gloss
from interlinear_view import InterlinearColumn
from ipa_input import IpaLineEdit
from lexicon import Entry, Form, SearchField
from script_text import ScriptWriter
from sense_picker import ensure_downloaded
from senses import NotDownloadedError, Sense, lookup_for
from texts import Sentence, Text
from texts_page import text_font
from translator.analyzer import AnalyzedSentence, Analyzer, FixedAnalyzer, SensePick, TopSensePicker
from translator.forward import ForwardSentence, ForwardTranslation, LexicalGap, TranslatedWord
from translator.gaps import gap_gloss
from translator.backward import BackTranslation, GlossedWord, Realizer, realizer_for
from translator.llm import (API_KEY_VARIABLE, DEFAULT_MODEL, ClientFactory, LlmError, LlmRealizer, LlmSensePicker, api_key,
                            keyring_available, save_api_key)
from translator.settings import TranslatorSettings, translator_settings
from translator.translator import Translator
from widgets import Button, Card, FlowLayout, PageHeader, label
from wordweaver_project import DEFAULT_GLOSS_LANGUAGE, Language, Project

# The module the real, offline Analyzer lives in (#277, ADR 0008). Its `make_analyzer(gloss_language)` checks spaCy, the Gloss Language's
# pipeline, and its wordnet are there without loading them, and raises an ImportError or OSError saying which isn't (ADR 0009).
ANALYZER_MODULE = "translator.nlp_analyzer"
INSTALL_TITLE = "The Analyzer isn't installed"
UNSUPPORTED_TITLE = "The Translator can't read this Gloss Language yet"

def install_help(gloss_language: str = DEFAULT_GLOSS_LANGUAGE) -> str:
    """How to install the Analyzer for a Gloss Language: spaCy, its pipeline, and its wordnet."""
    pipeline = _pipeline_for(gloss_language) or "en_core_web_sm"
    lookup = lookup_for(gloss_language)
    wordnet = lookup.name if lookup is not None else "Open English WordNet"
    return ("The Translator reads your text with spaCy, the small pipeline for your Gloss Language (about 12 to 16 MB), "
            f"and {wordnet}. They're optional, so install them once, then restart Wordweaver. After that, translating works offline.\n\n"
            "From Wordweaver's folder:\n"
            "    uv sync --extra translator\n"
            "Or with pip:\n"
            "    python -m pip install spacy\n"
            f"    python -m spacy download {pipeline}\n\n"
            f"{wordnet} is the same download the Lexicon uses for Concept References. "
            f"Click Download {wordnet} below, or download it from Link Sense… in the Entry editor.")

def _pipeline_for(gloss_language: str) -> str | None:
    try:
        return importlib.import_module(ANALYZER_MODULE).pipeline_for(gloss_language)
    except (ImportError, AttributeError):
        return None

INSTALL_HELP = install_help()
GAP_TIP = "No Definition in the Lexicon has this sense yet. Fill it under Lexical Gaps to translate it."
NEW_TEXT = "New Text…"
# The page's two modes.
FORWARD = "forward"
BACK = "back"
HOW_IT_WORKS = (
    "Link senses to your Definitions with Link Sense… in the Entry editor. The Translator finds a word by the sense linked to it, "
    "so bank the river side and bank the business can be different words.",
    "Type a sentence or a paragraph and click Translate. Each word shows the sense the Translator picked, and you can pick another if it guessed wrong.",
    "A sense with no Definition yet is a Lexical Gap. Coin a word for it, or use an Entry you have.",
    "Add the result to a Text, where its Sentences edit like any other.",
)

LLM_TITLE = "PICK SENSES WITH AN LLM"
LLM_WARNING = ("Turning this on sends text to an outside service, Anthropic. Each sentence you translate goes there with its words' "
               "candidate senses, and so does a Sentence's gloss when you smooth its translation back. Nothing else from your Project is sent. "
               "It's an app setting, the same for every Project, and it's off until you turn it on. "
               "Without it, the Translator works fully offline.")
LLM_FALLBACK = "The LLM couldn't be used, so the built-in picker chose the senses"

class AnalyzerUnavailable(Exception):
    """The offline Analyzer, or the NLP library or models it needs, isn't installed."""

class GlossLanguageUnsupported(AnalyzerUnavailable):
    """The offline Analyzer can't read the Project's Gloss Language, so installing things won't help."""

def check_analyzer(gloss_language: str = DEFAULT_GLOSS_LANGUAGE) -> "AnalyzerUnavailable | None":
    """Why the offline Analyzer can't be used for a Gloss Language, or None if it can. It's quick, since `make_analyzer` loads nothing."""
    try:
        load_analyzer(gloss_language)
    except AnalyzerUnavailable as e:
        return e
    return None

def needs_wordnet(problem: Exception | None) -> bool:
    """Whether the problem is only that the wordnet hasn't been downloaded, which the page can do itself."""
    return problem is not None and isinstance(problem.__cause__, NotDownloadedError)

def load_analyzer(gloss_language: str = DEFAULT_GLOSS_LANGUAGE) -> Analyzer:
    """Load the offline Analyzer for a Gloss Language. It can take a while the first time, so call it off the main thread.

    :raises GlossLanguageUnsupported: If the Analyzer can't read the Gloss Language.
    :raises AnalyzerUnavailable: If it, or the NLP library or models it needs, isn't installed.
    """
    try:
        module = importlib.import_module(ANALYZER_MODULE)
        return module.make_analyzer(gloss_language)
    except (ImportError, OSError, AttributeError) as e:
        unsupported = isinstance(e, getattr(sys.modules.get(ANALYZER_MODULE), "UnsupportedGlossLanguageError", ()))
        raise (GlossLanguageUnsupported if unsupported else AnalyzerUnavailable)(str(e) or e.__class__.__name__) from e

def _env_key() -> bool:
    return bool(os.environ.get(API_KEY_VARIABLE, "").strip())

def _plural(count: int, noun: str) -> str:
    return f"{count} {noun}{'' if count == 1 else 's'}"

def reranked(sentence: AnalyzedSentence, picks: dict[int, Sense]) -> AnalyzedSentence:
    """The sentence with each picked token's sense moved to the top of its candidates, so the Sense Picker takes it.

    The other senses keep their order, so picking the top one again puts things back as the Analyzer had them.
    """
    if not picks:
        return sentence
    tokens = list(sentence.tokens)
    for index, sense in picks.items():
        token = tokens[index]
        if sense in token.senses:
            tokens[index] = replace(token, senses=(sense,) + tuple(s for s in token.senses if s != sense))
    return AnalyzedSentence(sentence.text, tuple(tokens))

class _AnalyzeThread(QThread):
    # Loads the Analyzer if it isn't yet, then analyzes the text. The page reads the results once it's finished.

    # With a `picker`, the LLM one, it then picks each sentence's senses with it, stopping at the first failure.

    def __init__(self, analyzer: Analyzer | None, load: Callable[[], Analyzer], text: str, parent: QWidget | None = None,
                 picker: LlmSensePicker | None = None):
        super().__init__(parent)
        self.analyzer = analyzer
        self.load = load
        self.text = text
        self.picker = picker
        # The Gloss Language `load` loads the Analyzer for.
        self.gloss_language = DEFAULT_GLOSS_LANGUAGE
        self.sentences: list[AnalyzedSentence] = []
        self.error: Exception | None = None
        # The LLM's picks for each sentence's ambiguous tokens, and why it couldn't be used, if it couldn't.
        self.llm_picks: list[dict[int, SensePick]] = []
        self.llm_error: LlmError | None = None

    def run(self):
        try:
            if self.analyzer is None:
                self.analyzer = self.load()
            self.sentences = self.analyzer.analyze(self.text)
        except Exception as e:  # The Analyzer is a third-party library, so anything it raises is shown rather than lost on the thread.
            self.error = e
            return
        if self.picker is not None:
            self._pick(self.picker)

    def _pick(self, picker: LlmSensePicker):
        for sentence in self.sentences:
            if self.llm_error is not None:
                self.llm_picks.append({})
                continue
            try:
                picks = picker.pick(sentence)
            except Exception as e:  # Like a fake or future client that raises something other than LlmError. It falls back the same.
                picker.last_error = LlmError(str(e) or e.__class__.__name__)
                picks = []
            self.llm_error = picker.last_error
            # Only the ambiguous tokens' picks are the LLM's own. The rest are the built-in picker's anyway.
            self.llm_picks.append({} if self.llm_error is not None else
                                  {i: pick for i, pick in enumerate(picks) if pick is not None and len(sentence.tokens[i].senses) > 1})

class _SmoothThread(QThread):
    # Asks the LLM to smooth one back-translation's free translation. The card reads the result once it's finished.

    def __init__(self, realizer: LlmRealizer, words: Sequence[GlossedWord], ending: str, parent: QWidget | None = None):
        super().__init__(parent)
        self.realizer = realizer
        self.words = words
        self.ending = ending
        self.translation = ""

    def run(self):
        try:
            self.translation = self.realizer.realize(self.words, self.ending)
        except Exception as e:  # The same as above: a client that raises something else still falls back.
            self.realizer.last_error = LlmError(str(e) or e.__class__.__name__)
            self.translation = self.realizer.base.realize(self.words, self.ending)

class _RecordingRealizer:
    # Writes the built-in free translation, and keeps what it was given, so the LLM can smooth it on a thread afterwards.

    def __init__(self, base: Realizer):
        self.base = base
        self.words: Sequence[GlossedWord] = ()
        self.ending = ""

    def realize(self, words: Sequence[GlossedWord], ending: str) -> str:
        self.words, self.ending = tuple(words), ending
        return self.base.realize(words, ending)

class _ExplainedPicker:
    # The built-in picker, but a token whose top sense is the one the LLM picked gets the LLM's pick, with its explanation.
    # Senses picked by hand are moved to the top by `reranked` first, so they win over the LLM's.

    def __init__(self, explained: dict[int, dict[int, SensePick]]):
        # The LLM's picks, by the id of the sentence they're for.
        self.explained = explained

    def pick(self, sentence: AnalyzedSentence) -> list[SensePick | None]:
        picks = TopSensePicker().pick(sentence)
        llm = self.explained.get(id(sentence), {})
        return [llm[i] if pick is not None and i in llm and llm[i].sense == pick.sense else pick for i, pick in enumerate(picks)]

class CoinWordDialog(QDialog):
    """Coin a word for a Lexical Gap: a Form from the Word Generator, which you can change or generate again, and a Part of Speech."""

    def __init__(self, language: Language, gap: LexicalGap, parent: QWidget | None = None):
        super().__init__(parent)
        self.language = language
        self.gap = gap
        self.setWindowTitle("Coin a Word")
        self.setMinimumWidth(440)
        layout = QVBoxLayout(self)
        intro = label(f"Coin a new {language.name} word for “{gap_gloss(gap)}”: {gap.sense.label()}", None, self)
        intro.setWordWrap(True)
        layout.addWidget(intro)

        layout.addWidget(label("FORM", "section", self))
        row = QHBoxLayout()
        self.form_input = IpaLineEdit(self)
        self.form_input.setPlaceholderText("Leave it blank to add the Entry now and give it a Form later")
        self.form_input.textChanged.connect(self._check)
        row.addWidget(self.form_input, 1)
        self.generate_button = Button("Generate", "refresh-cw", tooltip="Make another Form with the Word Generator", parent=self)
        self.generate_button.clicked.connect(self.generate)
        row.addWidget(self.generate_button)
        layout.addLayout(row)
        self.problems = label("", "muted", self)
        self.problems.setWordWrap(True)
        layout.addWidget(self.problems)

        layout.addWidget(label("PART OF SPEECH", "section", self))
        self.part_of_speech_picker = QComboBox(self)
        self.part_of_speech_picker.addItem("None", None)
        for part_of_speech in language.grammar.parts_of_speech:
            self.part_of_speech_picker.addItem(part_of_speech.name, part_of_speech.id)
        # Start on the Part of Speech named like the sense's, like noun for a noun sense, so the word inflects.
        guess = self.part_of_speech_picker.findText(gap.sense.pos_name, Qt.MatchFlag.MatchFixedString) if gap.sense.pos else -1
        self.part_of_speech_picker.setCurrentIndex(max(guess, 0))
        layout.addWidget(self.part_of_speech_picker)

        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel, self)
        ok = buttons.button(QDialogButtonBox.StandardButton.Ok)
        assert ok is not None
        ok.setText("Coin Word")
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)
        self.generate()

    def generate(self):
        """Fill in a new Form from the Word Generator, or say why it couldn't make one."""
        try:
            form = self.language.generate_forms(1)[0]
        except (ValueError, IndexError) as e:
            self.problems.setText(f"The Word Generator couldn't make a Form ({e}). Type one, or check the Phonotactics' Syllable Structures.")
            return
        self.form_input.setText(str(form))

    def form(self) -> Form:
        return Form.parse(self.form_input.text(), self.language.inventory.symbols)

    def part_of_speech(self) -> PartOfSpeech | None:
        id = self.part_of_speech_picker.currentData()
        return next((p for p in self.language.grammar.parts_of_speech if p.id == id), None)

    def _check(self):
        # A Form that breaks the Phonotactics can still be coined, like on the Lexicon page, but it's flagged.
        form = self.form()
        problems = form_problems(form, self.language) if form else []
        self.problems.setText("\n".join(problems) if problems else "")

class UseEntryDialog(QDialog):
    """Pick an Entry the Language already has, to give it a Definition with a Lexical Gap's sense."""

    def __init__(self, language: Language, gap: LexicalGap, parent: QWidget | None = None):
        super().__init__(parent)
        self.language = language
        self.setWindowTitle("Use an Entry")
        self.resize(460, 420)
        layout = QVBoxLayout(self)
        intro = label(f"Pick the {language.name} word that means “{gap_gloss(gap)}”: {gap.sense.label()}. "
                      "It gets another Definition with this sense.", None, self)
        intro.setWordWrap(True)
        layout.addWidget(intro)
        self.search_box = QLineEdit(self)
        self.search_box.setPlaceholderText("Search Glosses")
        self.search_box.setClearButtonEnabled(True)
        self.search_box.textChanged.connect(self.update_entries)
        layout.addWidget(self.search_box)
        self.entry_list = QListWidget(self)
        self.entry_list.setObjectName("EntryList")
        self.entry_list.itemDoubleClicked.connect(lambda *_: self.accept())
        self.entry_list.currentItemChanged.connect(lambda *_: self._update_ok())
        layout.addWidget(self.entry_list, 1)
        self.buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel, self)
        ok = self.buttons.button(QDialogButtonBox.StandardButton.Ok)
        assert ok is not None
        ok.setText("Use Entry")
        self.buttons.accepted.connect(self.accept)
        self.buttons.rejected.connect(self.reject)
        layout.addWidget(self.buttons)
        self.update_entries()

    def update_entries(self):
        """List the Entries matching the search, leaving out Affixes, which can't be words on their own."""
        self.entry_list.clear()
        for entry in self.language.lexicon.search(self.search_box.text(), SearchField.GLOSS):
            if entry.is_affix:
                continue
            form = f"/{entry.form}/" if entry.form else "(no Form yet)"
            item = QListWidgetItem(f"{form}  {'; '.join(entry.glosses)}", self.entry_list)
            item.setData(Qt.ItemDataRole.UserRole, entry.id)
        if self.entry_list.count():
            self.entry_list.setCurrentRow(0)
        self._update_ok()

    def picked(self) -> Entry | None:
        item = self.entry_list.currentItem()
        return self.language.lexicon.get(item.data(Qt.ItemDataRole.UserRole)) if item is not None else None

    def pick(self, entry: Entry):
        for row in range(self.entry_list.count()):
            item = self.entry_list.item(row)
            if item is not None and item.data(Qt.ItemDataRole.UserRole) == entry.id:
                self.entry_list.setCurrentItem(item)

    def _update_ok(self):
        ok = self.buttons.button(QDialogButtonBox.StandardButton.Ok)
        if ok is not None:
            ok.setEnabled(self.picked() is not None)

class SentenceCard(Card):
    """One translated sentence: the native sentence, the translation as an Interlinear Gloss, and each word with its picked sense."""

    # Sent with the token's index in the native sentence and the sense picked for it.
    sense_picked = pyqtSignal(int, object)  # pyright: ignore[reportCallIssue]  PyQt6 stub bug, see pyproject.

    def __init__(self, number: int, language: Language, sentence: ForwardSentence, original: AnalyzedSentence,
                 glyphs=None, parent: QWidget | None = None):
        """
        :param original: The sentence as the Analyzer read it, so the sense pickers list the senses in its order.
        """
        super().__init__(parent)
        self.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Maximum)
        self.sentence = sentence
        title = QHBoxLayout()
        title.addWidget(label(f"SENTENCE {number}", "section", self))
        gaps = len(sentence.gaps)
        if gaps:
            badge = label(_plural(gaps, "Lexical Gap"), "badge", self)
            badge.setProperty("tone", "warning")
            title.addWidget(badge)
        title.addStretch()
        self.content.addLayout(title)
        self.native = label(sentence.translation, "muted", self)
        self.native.setWordWrap(True)
        self.native.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        self.content.addWidget(self.native)

        # The translation, laid out like the Texts page's Interlinear Gloss, in the primary Orthography.
        orthography = language.orthographies.primary
        gloss = interlinear_gloss(language, Sentence(0, sentence.tokens, sentence.translation), orthography)
        self.columns_widget = QWidget(self)
        columns = FlowLayout(self.columns_widget, spacing=18)
        font = text_font(self, orthography)
        writer = ScriptWriter(glyphs) if glyphs is not None else None
        script = orthography.script if orthography is not None else None
        self.columns: list[InterlinearColumn] = []
        for word in gloss.words:
            column = InterlinearColumn(word, font, self.columns_widget, writer, script)
            if word.is_unknown:
                column.setToolTip(GAP_TIP)
            columns.addWidget(column)
            self.columns.append(column)
        self.content.addWidget(self.columns_widget)
        if not gloss.words:
            self.content.addWidget(label("Nothing to translate: none of its words has a sense.", "muted", self))

        # Then each word, the sense picked for it, and what it became.
        if sentence.words:
            self.content.addWidget(label("WORDS", "section", self))
            grid = QGridLayout()
            grid.setHorizontalSpacing(12)
            grid.setVerticalSpacing(6)
            grid.setColumnStretch(1, 1)
            self.sense_pickers: dict[int, QComboBox] = {}
            self.loss_labels: list[QLabel] = []
            # The LLM's explanation of the sense it picked, under that word, by the token's index.
            self.explanation_labels: dict[int, QLabel] = {}
            row = 0
            for word in sentence.words:
                grid.addWidget(label(word.source.text, "cardTitle", self), row, 0)
                grid.addWidget(self._sense_picker(word, original.tokens[word.index].senses), row, 1)
                grid.addWidget(self._result_label(word), row, 2)
                row += 1
                if word.pick.explanation:
                    explanation = label(f"✦ Picked by the LLM: {word.pick.explanation}", "muted", self)
                    explanation.setWordWrap(True)
                    explanation.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
                    grid.addWidget(explanation, row, 1, 1, 2)
                    self.explanation_labels[word.index] = explanation
                    row += 1
                # Grammatical features the Language can't express on this word, like a dual where it only has singular and plural.
                for loss in word.lost:
                    lost = label(f"⚠ {loss.feature}={loss.value} can't be expressed: its {loss.category.name} uses {loss.used.name}", "error", self)
                    lost.setWordWrap(True)
                    lost.setToolTip(str(loss))
                    grid.addWidget(lost, row, 1, 1, 2)
                    self.loss_labels.append(lost)
                    row += 1
            self.content.addLayout(grid)
        else:
            self.sense_pickers = {}
            self.loss_labels: list[QLabel] = []
            self.explanation_labels = {}
        if sentence.dropped:
            words = ", ".join(dict.fromkeys(t.text for t in sentence.dropped if not t.is_punctuation))
            if words:
                left_out = label(f"Left out, since they have no sense of their own: {words}", "muted", self)
                left_out.setWordWrap(True)
                self.content.addWidget(left_out)

    def _sense_picker(self, word: TranslatedWord, senses: tuple[Sense, ...]) -> QComboBox:
        picker = QComboBox(self)
        picker.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
        picker.setMinimumContentsLength(24)
        picker.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        for rank, sense in enumerate(senses):
            picker.addItem(sense.label() + ("  (most likely)" if rank == 0 and len(senses) > 1 else ""), sense)
            picker.setItemData(rank, sense.label(), Qt.ItemDataRole.ToolTipRole)
        picker.setCurrentIndex(max(senses.index(word.sense), 0) if word.sense in senses else 0)
        picker.setToolTip(word.sense.label() + (f"\n\n{word.pick.explanation}" if word.pick.explanation else ""))
        picker.setEnabled(len(senses) > 1)
        picker.currentIndexChanged.connect(lambda _index, p=picker, i=word.index: self.sense_picked.emit(i, p.currentData()))
        self.sense_pickers[word.index] = picker
        return picker

    def _result_label(self, word: TranslatedWord) -> QWidget:
        entry, definition = word.entry, word.definition
        if entry is None or definition is None:
            result = label("⚠ Lexical Gap", "error", self)
            result.setToolTip(GAP_TIP)
            return result
        form = f"/{entry.form}/" if entry.form else "(no Form yet)"
        result = label(f"{form}  ‘{'; '.join(definition.glosses)}’", None, self)
        if word.others:
            result.setText(result.text() + f"  +{_plural(len(word.others), 'synonym')}")
            result.setToolTip("Other Entries with this sense: " + ", ".join(f"/{m.entry.form}/" for m in word.others)
                              + ". The first one in the Lexicon is used.")
        return result

class GapsCard(Card):
    """Every Lexical Gap in the translation, once per sense, with buttons to coin a word for it or use an Entry the Language has."""

    coin_requested = pyqtSignal(object)  # pyright: ignore[reportCallIssue]  PyQt6 stub bug, see pyproject.
    reuse_requested = pyqtSignal(object)  # pyright: ignore[reportCallIssue]  PyQt6 stub bug, see pyproject.

    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        title = QHBoxLayout()
        title.addWidget(label("LEXICAL GAPS", "section", self))
        self.count = label("0", "badge", self)
        self.count.setProperty("tone", "warning")
        title.addWidget(self.count)
        title.addStretch()
        self.content.addLayout(title)
        how_to = label("These senses have no Definition in the Language yet, so they stand in the translation as unknown words. "
                       "Coin a new word for one, or give it to an Entry you already have, and the translation updates.", "muted", self)
        how_to.setWordWrap(True)
        self.content.addWidget(how_to)
        self.rows = QVBoxLayout()
        self.rows.setSpacing(6)
        self.content.addLayout(self.rows)
        self.gaps: list[LexicalGap] = []
        self.coin_buttons: list[Button] = []
        self.reuse_buttons: list[Button] = []

    def set_gaps(self, gaps: tuple[LexicalGap, ...]):
        """List the gaps, once per sense, in the order they first come up."""
        while self.rows.count():
            item = self.rows.takeAt(0)
            widget = item.widget() if item is not None else None
            if widget is not None:
                widget.hide()
                widget.deleteLater()
        counts: dict[Sense, int] = {}
        unique: dict[Sense, LexicalGap] = {}
        for gap in gaps:
            counts[gap.sense] = counts.get(gap.sense, 0) + 1
            unique.setdefault(gap.sense, gap)
        self.gaps = list(unique.values())
        self.coin_buttons, self.reuse_buttons = [], []
        for gap in self.gaps:
            row = QWidget(self)
            layout = QHBoxLayout(row)
            layout.setContentsMargins(0, 0, 0, 0)
            text = QVBoxLayout()
            text.setSpacing(0)
            times = counts[gap.sense]
            text.addWidget(label(f"{gap.text}" + (f"  ×{times}" if times > 1 else ""), "cardTitle", row))
            sense = label(gap.sense.label(), "muted", row)
            sense.setWordWrap(True)
            text.addWidget(sense)
            layout.addLayout(text, 1)
            coin = Button("Coin Word…", "wand-sparkles", tooltip="Make a new Entry for this sense, with a Form from the Word Generator", parent=row)
            coin.clicked.connect(lambda _checked=False, g=gap: self.coin_requested.emit(g))
            layout.addWidget(coin, 0, Qt.AlignmentFlag.AlignTop)
            reuse = Button("Use Entry…", "book-open", tooltip="Give an Entry you already have a Definition with this sense", parent=row)
            reuse.clicked.connect(lambda _checked=False, g=gap: self.reuse_requested.emit(g))
            layout.addWidget(reuse, 0, Qt.AlignmentFlag.AlignTop)
            self.coin_buttons.append(coin)
            self.reuse_buttons.append(reuse)
            self.rows.addWidget(row)
        self.count.setText(str(len(self.gaps)))
        self.setVisible(bool(self.gaps))

class BackTranslationCard(Card):
    """Pick a Sentence of one of the Language's Texts and see it translated back: its gloss line and a free translation,
    which can fill the Sentence's own free translation."""

    # The Sentence's free translation was filled.
    changed = pyqtSignal()  # pyright: ignore[reportCallIssue]  PyQt6 stub bug, see pyproject.

    def __init__(self, parent: QWidget | None = None, settings: TranslatorSettings | None = None, make_client: ClientFactory | None = None):
        """
        :param settings: TranslatorSettings | None: Whether smoothing with the LLM is offered. None uses the app's.
        :param make_client: ClientFactory | None: Makes the LLM client to smooth with. None uses the settings' Anthropic one.
        """
        super().__init__(parent)
        self.project: Project | None = None
        self.language: Language | None = None
        self.back: BackTranslation | None = None
        self.settings = settings if settings is not None else translator_settings
        self.make_client = make_client
        # The built-in free translation's input, kept for smoothing, and the thread smoothing it.
        self._recorded: _RecordingRealizer | None = None
        self.smoother: _SmoothThread | None = None
        self.content.addWidget(label("TRANSLATE A SENTENCE BACK", "section", self))
        how_to = label("Pick a Sentence to read it in your Gloss Language: word by word, and as a free translation "
                       "you can put in the Sentence.", "muted", self)
        how_to.setWordWrap(True)
        self.content.addWidget(how_to)
        pickers = QHBoxLayout()
        self.text_picker = QComboBox(self)
        self.text_picker.setMinimumWidth(160)
        self.text_picker.setToolTip("The Text the Sentence is in")
        self.text_picker.currentIndexChanged.connect(self._fill_sentence_picker)
        pickers.addWidget(self.text_picker)
        self.sentence_picker = QComboBox(self)
        self.sentence_picker.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.sentence_picker.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
        self.sentence_picker.setMinimumContentsLength(24)
        self.sentence_picker.currentIndexChanged.connect(self._show_back)
        pickers.addWidget(self.sentence_picker, 1)
        self.content.addLayout(pickers)
        self.nothing = label("", "muted", self)
        self.nothing.setWordWrap(True)
        self.content.addWidget(self.nothing)

        self.result = QWidget(self)
        result = QVBoxLayout(self.result)
        result.setContentsMargins(0, 4, 0, 0)
        result.setSpacing(4)
        self.sentence_text = label("", "cardTitle", self.result)
        self.sentence_text.setWordWrap(True)
        result.addWidget(self.sentence_text)
        result.addWidget(label("WORD BY WORD", "section", self.result))
        self.gloss_line = label("", "ipa", self.result)
        self.gloss_line.setWordWrap(True)
        self.gloss_line.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        result.addWidget(self.gloss_line)
        self.incomplete = label("Some words aren't in the Lexicon or don't fit their Paradigm, so they show as ? or as typed.", "error", self.result)
        self.incomplete.setWordWrap(True)
        result.addWidget(self.incomplete)
        result.addSpacing(6)
        result.addWidget(label("FREE TRANSLATION", "section", self.result))
        self.free_translation = label("", None, self.result)
        self.free_translation.setWordWrap(True)
        self.free_translation.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        self.free_translation.setStyleSheet("font-size: 15px;")
        result.addWidget(self.free_translation)
        smooth_row = QHBoxLayout()
        self.smooth_note = label("", "muted", self.result)
        self.smooth_note.setWordWrap(True)
        smooth_row.addWidget(self.smooth_note, 1)
        self.smooth_button = Button("Smooth with LLM", "wand-sparkles", "ghost", parent=self.result,
                                    tooltip="Ask the LLM to make the free translation read naturally. This sends the Sentence's gloss to Anthropic.")
        self.smooth_button.clicked.connect(self.smooth)
        smooth_row.addWidget(self.smooth_button, 0, Qt.AlignmentFlag.AlignTop)
        result.addLayout(smooth_row)
        fill_row = QHBoxLayout()
        self.current = label("", "muted", self.result)
        self.current.setWordWrap(True)
        fill_row.addWidget(self.current, 1)
        self.fill_button = Button("Fill Translation", "check", "primary", parent=self.result,
                                  tooltip="Put this free translation in the Sentence, replacing the one it has")
        self.fill_button.clicked.connect(self.fill)
        fill_row.addWidget(self.fill_button, 0, Qt.AlignmentFlag.AlignTop)
        result.addLayout(fill_row)
        self.content.addWidget(self.result)
        self.result.hide()

    def set_language(self, project: Project | None, language: Language | None):
        self.project = project
        self.language = language
        self.refresh()

    def refresh(self):
        """List the Texts and Sentences again, keeping the picked ones, and translate the picked Sentence back again."""
        picked = self.text_picker.currentData()
        self.text_picker.blockSignals(True)
        self.text_picker.clear()
        for text in self.language.texts if self.language is not None else ():
            self.text_picker.addItem(text.name, text.id)
        index = self.text_picker.findData(picked) if picked is not None else -1
        self.text_picker.setCurrentIndex(index if index >= 0 else 0)
        self.text_picker.blockSignals(False)
        self._fill_sentence_picker()

    def picked_text(self) -> Text | None:
        id = self.text_picker.currentData()
        return self.language.texts.get(id) if self.language is not None and id is not None else None

    def picked_sentence(self) -> Sentence | None:
        text = self.picked_text()
        id = self.sentence_picker.currentData()
        return text.get_sentence(id) if text is not None and id is not None else None

    def pick(self, text: Text, sentence: Sentence):
        """Pick a Sentence of a Text and translate it back."""
        self.text_picker.setCurrentIndex(self.text_picker.findData(text.id))
        self.sentence_picker.setCurrentIndex(self.sentence_picker.findData(sentence.id))

    def _fill_sentence_picker(self):
        picked = self.sentence_picker.currentData()
        text = self.picked_text()
        self.sentence_picker.blockSignals(True)
        self.sentence_picker.clear()
        if text is not None and self.language is not None:
            for number, sentence in enumerate(text.sentences, start=1):
                line = self.language.texts.spell(sentence, self.language.orthographies.primary).text()
                self.sentence_picker.addItem(f"{number}. {line or '(no words yet)'}", sentence.id)
        index = self.sentence_picker.findData(picked) if picked is not None else -1
        self.sentence_picker.setCurrentIndex(index if index >= 0 else 0)
        self.sentence_picker.blockSignals(False)
        self.text_picker.setEnabled(self.text_picker.count() > 0)
        self.sentence_picker.setEnabled(self.sentence_picker.count() > 0)
        name = self.language.name if self.language is not None else "This Language"
        if self.text_picker.count() == 0:
            self.nothing.setText(f"{name} has no Texts yet. Write one on the Texts page, or translate into {name} and add it to a Text.")
        elif self.sentence_picker.count() == 0:
            self.nothing.setText("This Text has no Sentences yet.")
        else:
            self.nothing.setText("")
        self.nothing.setVisible(bool(self.nothing.text()))
        self._show_back()

    def _show_back(self):
        sentence, language = self.picked_sentence(), self.language
        if sentence is None or language is None:
            self.back = None
            self.result.hide()
            return
        gloss_language = self.project.gloss_language if self.project is not None else DEFAULT_GLOSS_LANGUAGE
        self._recorded = _RecordingRealizer(realizer_for(gloss_language))
        self.back = Translator(language, FixedAnalyzer()).translate_back(sentence, gloss_language, self._recorded)
        back = self.back
        self.smooth_note.setText("")
        self._update_smoothing()
        self.sentence_text.setText(back.gloss.text or "(no words yet)")
        self.gloss_line.setText(back.gloss_line)
        self.incomplete.setVisible(not back.is_complete)
        self.free_translation.setText(back.free_translation or "(nothing to translate)")
        self.current.setText(f"Its free translation now: {sentence.translation}" if sentence.translation else "It has no free translation yet.")
        self.fill_button.setEnabled(back.fills_translation)
        self.result.show()

    # Smoothing with the LLM.

    def is_smoothing(self) -> bool:
        return self.smoother is not None

    def _update_smoothing(self):
        # Only offered with the LLM turned on, and while there's a translation to smooth.
        on = self.settings.llm_enabled
        self.smooth_button.setVisible(on)
        self.smooth_button.setEnabled(on and not self.is_smoothing() and self.back is not None and bool(self.back.free_translation))
        self.smooth_button.setText("Smoothing…" if self.is_smoothing() else "Smooth with LLM")
        self.smooth_note.setVisible(bool(self.smooth_note.text()))

    def smooth(self):
        """Ask the LLM to smooth the free translation, on a thread. `wait_smoothing` blocks until it's done, for tests."""
        recorded = self._recorded
        if not self.settings.llm_enabled or self.is_smoothing() or self.back is None or recorded is None or not self.back.free_translation:
            return
        client = (self.make_client or self.settings.make_client)()
        self.smoother = _SmoothThread(LlmRealizer(client, recorded.base), recorded.words, recorded.ending, self)
        self.smoother.finished.connect(self._on_smoothed)
        self.smooth_note.setText("Asking the LLM…")
        self._update_smoothing()
        self.smoother.start()

    def wait_smoothing(self):
        if self.smoother is not None:
            self.smoother.wait()
            self._on_smoothed()

    def _on_smoothed(self):
        thread = self.smoother
        if thread is None or not thread.isFinished():
            return
        self.smoother = None
        thread.deleteLater()
        back = self.back
        # The picked Sentence can change while it's asking. Then the answer is for another one, so it's dropped.
        if back is None or tuple(thread.words) != tuple(self._recorded.words if self._recorded is not None else ()):
            self._update_smoothing()
            return
        error = thread.realizer.last_error
        if error is not None:
            self.smooth_note.setText(f"The LLM couldn't be used, so this is the built-in translation: {error}")
        else:
            self.back = replace(back, free_translation=thread.translation)
            self.free_translation.setText(thread.translation or "(nothing to translate)")
            self.fill_button.setEnabled(self.back.fills_translation)
            self.smooth_note.setText("✦ Smoothed by the LLM. Check it still says what the gloss does.")
        self._update_smoothing()

    def fill(self):
        """Put the free translation in the picked Sentence."""
        text = self.picked_text()
        if self.back is None or text is None or not self.back.fills_translation:
            return
        self.back.fill(text)
        self._show_back()
        self.changed.emit()

class TranslatorPage(QWidget):
    """Translate native-language text into the picked Language, and add it to a Text as real Sentences."""

    # The Lexicon changed, from filling a Lexical Gap, or a Text did, from adding Sentences.
    changed = pyqtSignal()  # pyright: ignore[reportCallIssue]  PyQt6 stub bug, see pyproject.
    # Sent with a Text the user wants to open on the Texts page.
    text_requested = pyqtSignal(object)  # pyright: ignore[reportCallIssue]  PyQt6 stub bug, see pyproject.

    def __init__(self, parent: QWidget | None = None, analyzer: Analyzer | None = None,
                 load: Callable[[str], Analyzer] = load_analyzer, check: Callable[[str], Exception | None] = check_analyzer,
                 settings: TranslatorSettings | None = None, make_client: ClientFactory | None = None):
        """
        :param analyzer: Analyzer | None: The Analyzer to use, whatever the Gloss Language.
            None loads the offline one for the Project's Gloss Language with `load` the first time you translate.
        :param check: Callable[[str], Exception | None]: Why `load` wouldn't work for a Gloss Language, or None,
            so the page can say how to install it before you try.
        :param settings: TranslatorSettings | None: The app preferences for the LLM sense picker. None uses the app's own.
        :param make_client: ClientFactory | None: Makes the LLM client when it's turned on. None uses the settings' Anthropic one.
            Tests pass a fake, so nothing is sent.
        """
        super().__init__(parent)  # pyright: ignore[reportArgumentType]  PyQt6 stub bug, see pyproject.
        self.setObjectName("Page")
        self.project: Project | None = None
        self.language: Language | None = None
        self.analyzer = analyzer
        self.load = load
        self.check = check
        # The Gloss Language the page loaded `analyzer` for, so it loads another one when that changes. None for one it was given.
        self.analyzer_gloss_language: str | None = None
        # Why the offline Analyzer can't be used, from `check` or a failed load, or None.
        self.problem: Exception | None = None
        # The text as the Analyzer read it, the senses picked by hand in each sentence, and what that translates to.
        self.analyzed: list[AnalyzedSentence] = []
        self.picks: dict[int, dict[int, Sense]] = {}
        self.result: ForwardTranslation | None = None
        self.worker: _AnalyzeThread | None = None
        self.sentence_cards: list[SentenceCard] = []
        self.settings = settings if settings is not None else translator_settings
        self._make_client = make_client
        # The LLM's picks in each sentence, by token, like senses picked by hand but with explanations, and why it couldn't be used.
        self.llm_picks: dict[int, dict[int, SensePick]] = {}
        self.llm_error: LlmError | None = None

        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        scroll = QScrollArea(self)
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        outer.addWidget(scroll)
        body = QWidget(scroll)
        scroll.setWidget(body)
        layout = QVBoxLayout(body)
        layout.setContentsMargins(32, 28, 32, 32)
        layout.setSpacing(16)

        self.header = PageHeader("Translator", "", body)
        layout.addWidget(self.header)

        # Two ways to go: into the Language from the Gloss Language, or a Sentence of the Language back.
        modes = QHBoxLayout()
        modes.setSpacing(6)
        self.forward_button = Button("Into the Language", "languages", "tool", parent=body)
        self.back_button = Button("Back from the Language", "arrow-right-left", "tool", parent=body)
        self.mode_group = QButtonGroup(self)
        for button in (self.forward_button, self.back_button):
            button.setCheckable(True)
            self.mode_group.addButton(button)
            modes.addWidget(button)
        modes.addStretch()
        self.forward_button.setChecked(True)
        self.forward_button.clicked.connect(lambda: self.set_mode(FORWARD))
        self.back_button.clicked.connect(lambda: self.set_mode(BACK))
        layout.addLayout(modes)

        self.forward_panel = QWidget(body)
        forward = QVBoxLayout(self.forward_panel)
        forward.setContentsMargins(0, 0, 0, 0)
        forward.setSpacing(16)
        layout.addWidget(self.forward_panel)

        # Without an Analyzer, nothing can be translated, so say how to get one first.
        self.install_card = Card(body)
        install_title = QHBoxLayout()
        self.install_title = label(INSTALL_TITLE, "cardTitle", self.install_card)
        install_title.addWidget(self.install_title, 1)
        self.install_card.content.addLayout(install_title)
        self.install_text = label(INSTALL_HELP, "muted", self.install_card)
        self.install_text.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        self.install_text.setWordWrap(True)
        self.install_card.content.addWidget(self.install_text)
        self.install_error = label("", "error", self.install_card)
        self.install_error.setWordWrap(True)
        self.install_error.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        self.install_card.content.addWidget(self.install_error)
        download_row = QHBoxLayout()
        self.download_button = Button("Download Open English WordNet", "download", parent=self.install_card,
                                      tooltip="Download the wordnet the senses come from. It needs the internet once.")
        self.download_button.clicked.connect(self.download_wordnet)
        download_row.addWidget(self.download_button)
        self.recheck_button = Button("Check Again", "refresh-cw", "ghost", parent=self.install_card,
                                     tooltip="See whether the Analyzer is installed now")
        self.recheck_button.clicked.connect(self.check_again)
        download_row.addWidget(self.recheck_button)
        download_row.addStretch()
        self.install_card.content.addLayout(download_row)
        forward.addWidget(self.install_card)

        # The text to translate.
        input_card = Card(body)
        input_card.content.addWidget(label("TEXT TO TRANSLATE", "section", input_card))
        self.input = QPlainTextEdit(input_card)
        self.input.setPlaceholderText("Type a sentence or a whole paragraph, like: The dog sees the river.")
        self.input.setTabChangesFocus(True)
        self.input.setFixedHeight(110)
        self.input.textChanged.connect(self._update_buttons)
        input_card.content.addWidget(self.input)
        row = QHBoxLayout()
        self.status = label("Ctrl+Enter translates.", "muted", input_card)
        self.status.setWordWrap(True)
        row.addWidget(self.status, 1)
        self.translate_button = Button("Translate", "languages", "primary", parent=input_card)
        self.translate_button.clicked.connect(self.translate)
        row.addWidget(self.translate_button)
        input_card.content.addLayout(row)
        for keys in ("Ctrl+Return", "Ctrl+Enter"):
            QShortcut(QKeySequence(keys), self.input, self.translate)
        forward.addWidget(input_card)

        # Saving the result into a Text.
        self.save_card = Card(body)
        save_row = QHBoxLayout()
        save_text = QVBoxLayout()
        save_text.setSpacing(2)
        save_text.addWidget(label("ADD TO A TEXT", "section", self.save_card))
        self.save_note = label("", "muted", self.save_card)
        self.save_note.setWordWrap(True)
        save_text.addWidget(self.save_note)
        save_row.addLayout(save_text, 1)
        self.text_picker = QComboBox(self.save_card)
        self.text_picker.setMinimumWidth(180)
        self.text_picker.setToolTip("The Text the Sentences go at the end of")
        save_row.addWidget(self.text_picker, 0, Qt.AlignmentFlag.AlignTop)
        self.add_button = Button("Add Sentences", "list-plus", "primary", parent=self.save_card)
        self.add_button.clicked.connect(self.add_to_text)
        save_row.addWidget(self.add_button, 0, Qt.AlignmentFlag.AlignTop)
        self.save_card.content.addLayout(save_row)
        added_row = QHBoxLayout()
        self.added = label("", None, self.save_card)
        self.added.setWordWrap(True)
        added_row.addWidget(self.added, 1)
        self.open_text_button = Button("Open in Texts", "external-link", "ghost", parent=self.save_card)
        self.open_text_button.clicked.connect(self._open_added_text)
        added_row.addWidget(self.open_text_button)
        self.save_card.content.addLayout(added_row)
        self.save_error = label("", "error", self.save_card)
        self.save_error.setWordWrap(True)
        self.save_card.content.addWidget(self.save_error)
        self.added_text: Text | None = None
        forward.addWidget(self.save_card)

        self.gaps_card = GapsCard(body)
        self.gaps_card.coin_requested.connect(self.coin_word)
        self.gaps_card.reuse_requested.connect(self.use_entry)
        forward.addWidget(self.gaps_card)

        self.sentences_widget = QWidget(body)
        self.sentences_layout = QVBoxLayout(self.sentences_widget)
        self.sentences_layout.setContentsMargins(0, 0, 0, 0)
        self.sentences_layout.setSpacing(16)
        forward.addWidget(self.sentences_widget)

        # Until something's translated, say how it works, since it relies on senses linked to the Definitions.
        self.empty = Card(body)
        self.empty.content.addWidget(label("HOW IT WORKS", "section", self.empty))
        for number, step in enumerate(HOW_IT_WORKS, start=1):
            line = label(f"{number}.  {step}", None, self.empty)
            line.setWordWrap(True)
            self.empty.content.addWidget(line)
        forward.addWidget(self.empty)
        forward.addWidget(self._llm_card(body))
        # Translating back needs no Analyzer, only the Lexicon and Grammar.
        self.back_panel = BackTranslationCard(body, self.settings, self._make_client)
        self.back_panel.changed.connect(self.changed.emit)
        layout.addWidget(self.back_panel)
        layout.addStretch()
        # Wrapped labels can make the layout hand the cards spare height, so they keep to what they need and the stretch takes the rest.
        for card in body.findChildren(Card):
            card.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Maximum)
        self.mode = FORWARD
        self.set_mode(FORWARD)
        self._check_analyzer()
        self._show_result()

    def _llm_card(self, parent: QWidget) -> Card:
        # The app setting for the LLM sense picker, with what turning it on sends where, said up front.
        card = self.llm_card = Card(parent)
        card.content.addWidget(label(LLM_TITLE, "section", card))
        self.llm_checkbox = QCheckBox("Ask an LLM, Anthropic's Claude, to pick each word's sense and explain why", card)
        self.llm_checkbox.setChecked(self.settings.llm_enabled)
        self.llm_checkbox.toggled.connect(self.set_llm_enabled)
        card.content.addWidget(self.llm_checkbox)
        self.llm_warning = label(LLM_WARNING, "muted", card)
        self.llm_warning.setWordWrap(True)
        card.content.addWidget(self.llm_warning)
        self.llm_options = QWidget(card)
        options = QGridLayout(self.llm_options)
        options.setContentsMargins(0, 4, 0, 0)
        options.setHorizontalSpacing(12)
        options.setColumnStretch(1, 1)
        options.addWidget(label("Model", None, self.llm_options), 0, 0)
        self.llm_model = QLineEdit(self.llm_options)
        self.llm_model.setPlaceholderText(DEFAULT_MODEL)
        self.llm_model.setText(self.settings.llm_model)
        self.llm_model.setToolTip(f"The Anthropic model's ID. Leave it blank for {DEFAULT_MODEL}.")
        self.llm_model.editingFinished.connect(self._save_llm_model)
        options.addWidget(self.llm_model, 0, 1)
        options.addWidget(label("API key", None, self.llm_options), 1, 0)
        self.llm_key_status = label("", "muted", self.llm_options)
        self.llm_key_status.setWordWrap(True)
        options.addWidget(self.llm_key_status, 1, 1)
        self.llm_key_button = Button("Save Key…", "key-round", "ghost", parent=self.llm_options,
                                     tooltip="Keep the API key in your system's keyring, never in the Project")
        self.llm_key_button.clicked.connect(self.save_llm_key)
        options.addWidget(self.llm_key_button, 1, 2, Qt.AlignmentFlag.AlignTop)
        card.content.addWidget(self.llm_options)
        self.llm_status = label("", "error", card)
        self.llm_status.setWordWrap(True)
        self.llm_status.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        card.content.addWidget(self.llm_status)
        self._update_llm()
        return card

    def set_llm_enabled(self, on: bool):
        """Turn the LLM sense picker on or off. It's an app setting, so it's remembered for every Project."""
        self.settings.llm_enabled = on
        if self.llm_checkbox.isChecked() != on:
            self.llm_checkbox.setChecked(on)
        if not on:
            self.llm_error = None
        self._update_llm()
        self.back_panel._update_smoothing()

    def _save_llm_model(self):
        self.settings.llm_model = self.llm_model.text()

    def save_llm_key(self) -> bool:
        """Ask for an API key and keep it in the OS keyring. A blank one deletes it there."""
        key, ok = QInputDialog.getText(self, "Save API Key", "Your Anthropic API key. It's kept in your system's keyring, never in the Project. "
                                       "Leave it blank to delete the saved one.", QLineEdit.EchoMode.Password)
        if not ok:
            return False
        try:
            save_api_key(key)
        except LlmError as e:
            self.llm_status.setText(str(e))
            self._update_llm()
            return False
        self._update_llm()
        return True

    def _update_llm(self):
        on = self.settings.llm_enabled
        self.llm_options.setVisible(on)
        self.llm_key_button.setVisible(keyring_available())
        if find_spec("anthropic") is None:
            self.llm_key_status.setText("The anthropic package isn't installed. Install it with: uv sync --extra translator")
        elif api_key() is not None:
            self.llm_key_status.setText(f"Found in {API_KEY_VARIABLE}." if _env_key() else "Found in the keyring.")
        else:
            self.llm_key_status.setText(f"None found. Set the {API_KEY_VARIABLE} environment variable"
                                        + (", or save one in the keyring." if keyring_available() else ", then restart Wordweaver."))
        if not on:
            self.llm_status.setText("")
        elif self.llm_error is not None:
            self.llm_status.setText(f"{LLM_FALLBACK}: {self.llm_error}")
        self.llm_status.setVisible(bool(self.llm_status.text()))

    def make_client(self):
        """The LLM client to ask, made fresh with the settings as they are now."""
        return (self._make_client or self.settings.make_client)()

    def use_client(self, make_client: ClientFactory | None):
        """Make LLM clients with this from now on, for picking senses and smoothing, like a fake one in tests. None uses the settings' own."""
        self._make_client = make_client
        self.back_panel.make_client = make_client

    def set_mode(self, mode: str):
        """Show translating into the Language (FORWARD) or translating its Sentences back (BACK)."""
        self.mode = mode
        (self.forward_button if mode == FORWARD else self.back_button).setChecked(True)
        self.forward_panel.setVisible(mode == FORWARD)
        self.back_panel.setVisible(mode == BACK)
        if mode == BACK:
            self.back_panel.refresh()

    # Setting up.

    def set_language(self, project: Project | None, language: Language | None):
        """Translate into another Language. What was typed stays, but the old translation goes, since it was in the old Language."""
        changed = language is not self.language
        self.project = project
        self.language = language
        name = language.name if language is not None else "the Language"
        self.header.subtitle.setText(f"Translate text in your Gloss Language into {name}, check the sense of each word, "
                                     f"and add the result to a Text. Or translate {name}'s Sentences back.")
        self.forward_button.setText(f"Into {name}")
        self.back_button.setText(f"Back from {name}")
        self.back_panel.set_language(project, language)
        self._follow_gloss_language()
        if changed:
            self.analyzed, self.picks, self.result = [], {}, None
            self.llm_picks, self.llm_error = {}, None
            self.added_text = None
        self._fill_text_picker()
        self._show_result()

    def set_analyzer(self, analyzer: Analyzer | None):
        """Use this Analyzer from now on, like a FixedAnalyzer in tests. None loads the offline one again the next time."""
        self.analyzer = analyzer
        self.analyzer_gloss_language = None
        self._check_analyzer()

    @property
    def gloss_language(self) -> str:
        return self.project.gloss_language if self.project is not None else DEFAULT_GLOSS_LANGUAGE

    def _follow_gloss_language(self):
        # The Gloss Language can change in Project Settings. An Analyzer the page loaded reads only the old one, so it goes,
        # and the next translation loads the new one. What was analyzed already stays, since its senses are still the ones it had.
        if self.analyzer_gloss_language is not None and self.analyzer_gloss_language != self.gloss_language and not self.is_busy():
            self.set_analyzer(None)

    def refresh(self):
        """Translate the same analyzed text again, after the Lexicon or Grammar changed somewhere else."""
        self._fill_text_picker()
        self.back_panel.refresh()
        if self.analyzed:
            self._retranslate()
        else:
            self._update_buttons()

    def showEvent(self, a0):
        # Definitions and Texts change on other pages, so the translation is redone on the way in. It doesn't analyze again.
        super().showEvent(a0)
        # The Analyzer can be installed while Wordweaver runs, so it's checked again too, unless it's loaded already.
        self._follow_gloss_language()
        if self.analyzer is None and not self.is_busy():
            self._check_analyzer()
        if self.language is not None:
            self.refresh()

    def analyzer_available(self) -> bool:
        return self.analyzer is not None or self.problem is None

    def _check_analyzer(self):
        # Whether the offline Analyzer can be loaded, checked when the page is set up or shown, not on every keystroke.
        self.problem = None if self.analyzer is not None else self.check(self.gloss_language)
        self._show_problem()

    def _show_problem(self):
        problem = self.problem
        unsupported = isinstance(problem, GlossLanguageUnsupported)
        # Installing won't help with a Gloss Language the Analyzer can't read, so then it only says which ones it can.
        self.install_title.setText(UNSUPPORTED_TITLE if unsupported else INSTALL_TITLE)
        self.install_text.setText(install_help(self.gloss_language))
        self.install_text.setVisible(not unsupported)
        self.install_error.setText(str(problem) if unsupported else f"Not ready yet: {problem}" if problem is not None else "")
        lookup = lookup_for(self.gloss_language)
        self.download_button.setText(f"Download {lookup.name if lookup is not None else 'the wordnet'}")
        self.download_button.setVisible(needs_wordnet(problem))
        self._update_buttons()

    def check_again(self):
        """See whether the Analyzer can be loaded now, like after installing it."""
        self._check_analyzer()
        if self.problem is None:
            self.status.setText("The Analyzer is ready.")

    def download_wordnet(self) -> bool:
        """Download the Gloss Language's wordnet, asking first, then check the Analyzer again."""
        lookup = lookup_for(self.gloss_language)
        if lookup is None or not ensure_downloaded(lookup, self):
            return False
        self.check_again()
        return True

    # Translating.

    def is_busy(self) -> bool:
        return self.worker is not None

    def translate(self):
        """Analyze the typed text on a thread, then translate it. `wait` blocks until it's done, for tests."""
        text = self.input.toPlainText().strip()
        if self.language is None or self.is_busy() or not text or not self.analyzer_available():
            return
        self.status.setText("Loading the Analyzer… The first time can take a little while." if self.analyzer is None else "Translating…")
        gloss_language = self.gloss_language
        picker = LlmSensePicker(self.make_client()) if self.settings.llm_enabled else None
        self.worker = _AnalyzeThread(self.analyzer, lambda: self.load(gloss_language), text, self, picker)
        self.worker.gloss_language = gloss_language
        self.worker.finished.connect(self._on_analyzed)
        self._update_buttons()
        self.worker.start()

    def wait(self):
        """Wait for the text to be analyzed, and show the translation, and for a back-translation being smoothed."""
        self.back_panel.wait_smoothing()
        if self.worker is not None:
            self.worker.wait()
            self._on_analyzed()

    def _on_analyzed(self):
        thread = self.worker
        # Its finished signal can still arrive after `wait` read it.
        if thread is None or not thread.isFinished():
            return
        self.worker = None
        thread.deleteLater()
        if thread.error is not None:
            if isinstance(thread.error, AnalyzerUnavailable):
                self.problem = thread.error
                self._show_problem()
                self.status.setText("The Translator can't read this Gloss Language yet." if isinstance(thread.error, GlossLanguageUnsupported)
                                    else "The Analyzer isn't installed.")
            else:
                self.status.setText(f"Couldn't translate: {thread.error}")
            self._update_buttons()
            return
        if self.analyzer is None:
            self.analyzer_gloss_language = thread.gloss_language
        self.analyzer = thread.analyzer
        self.analyzed = thread.sentences
        self.picks = {}
        self.llm_picks = {i: picks for i, picks in enumerate(thread.llm_picks) if picks}
        self.llm_error = thread.llm_error if thread.picker is not None else None
        self._update_llm()
        self.added_text = None
        self.added.setText("")
        self._retranslate()
        if not self.analyzed:
            self.status.setText("The Analyzer found no sentences in that text.")
        else:
            gaps = len(self.gaps_card.gaps)
            self.status.setText(f"Translated {_plural(len(self.analyzed), 'sentence')}."
                                + (f" {_plural(gaps, 'sense')} still {'needs' if gaps == 1 else 'need'} a word." if gaps else "")
                                + (f" {LLM_FALLBACK}: {self.llm_error}" if self.llm_error is not None else ""))

    def _retranslate(self):
        if self.language is None:
            return
        # The LLM's picks first, then the ones picked by hand over them.
        sentences = [reranked(sentence, {**{t: p.sense for t, p in self.llm_picks.get(i, {}).items()}, **self.picks.get(i, {})})
                     for i, sentence in enumerate(self.analyzed)]
        picker = _ExplainedPicker({id(sentence): self.llm_picks.get(i, {}) for i, sentence in enumerate(sentences)})
        # translate_analyzed doesn't use the Analyzer, so any will do when it isn't loaded.
        translator = Translator(self.language, self.analyzer if self.analyzer is not None else FixedAnalyzer(), picker)
        self.result = translator.translate_analyzed(sentences) if sentences else None
        self._show_result()

    def pick_sense(self, sentence: int, token: int, sense: Sense):
        """Use another of a word's candidate senses, and translate again without analyzing the text again."""
        if not 0 <= sentence < len(self.analyzed):
            return
        picks = self.picks.setdefault(sentence, {})
        llm = self.llm_picks.get(sentence, {}).get(token)
        if sense == (llm.sense if llm is not None else self.analyzed[sentence].tokens[token].senses[0]):
            picks.pop(token, None)
        else:
            picks[token] = sense
        self._retranslate()

    def _show_result(self):
        for card in self.sentence_cards:
            card.hide()
            card.deleteLater()
        self.sentence_cards = []
        result, language = self.result, self.language
        if result is not None and language is not None:
            glyphs = self.project.glyphs if self.project is not None else None
            for i, (sentence, original) in enumerate(zip(result.sentences, self.analyzed)):
                card = SentenceCard(i + 1, language, sentence, original, glyphs, self.sentences_widget)
                card.sense_picked.connect(lambda token, sense, s=i: self.pick_sense(s, token, sense))
                self.sentences_layout.addWidget(card)
                self.sentence_cards.append(card)
        self.sentences_widget.setVisible(bool(self.sentence_cards))
        has_result = result is not None and bool(result.sentences)
        self.gaps_card.set_gaps(result.gaps if result is not None else ())
        self.save_card.setVisible(has_result)
        self.empty.setVisible(not has_result)
        self._update_save_note()
        self._update_buttons()

    def _update_buttons(self):
        available = self.analyzer_available()
        self.install_card.setVisible(not available)
        self.install_error.setVisible(bool(self.install_error.text()))
        busy = self.is_busy()
        self.input.setReadOnly(busy)
        self.translate_button.setText("Translating…" if busy else "Translate")
        self.translate_button.setEnabled(self.language is not None and available and not busy and bool(self.input.toPlainText().strip()))
        self.add_button.setEnabled(self.language is not None and self.result is not None and bool(self.result.sentences))
        self.open_text_button.setVisible(self.added_text is not None)
        self.added.setVisible(bool(self.added.text()))
        self.save_error.setVisible(bool(self.save_error.text()))

    # Lexical Gaps.

    def coin_word(self, gap: LexicalGap) -> Entry | None:
        """Ask for a Form and Part of Speech, and coin a new Entry for the gap."""
        if self.language is None:
            return None
        dialog = CoinWordDialog(self.language, gap, self)
        if dialog.exec() != QDialog.DialogCode.Accepted:
            return None
        return self._fill(gap, None, form=dialog.form(), part_of_speech=dialog.part_of_speech())

    def use_entry(self, gap: LexicalGap) -> Entry | None:
        """Ask for an Entry the Language has, and give it a Definition with the gap's sense."""
        if self.language is None:
            return None
        dialog = UseEntryDialog(self.language, gap, self)
        if dialog.exec() != QDialog.DialogCode.Accepted or dialog.picked() is None:
            return None
        return self._fill(gap, dialog.picked())

    def _fill(self, gap: LexicalGap, entry: Entry | None, form: Form | None = None, part_of_speech: PartOfSpeech | None = None) -> Entry | None:
        if self.language is None:
            return None
        translator = Translator(self.language, self.analyzer if self.analyzer is not None else FixedAnalyzer())
        try:
            if entry is None:
                match = translator.fill_gap(gap, form=form if form is not None else Form(), part_of_speech=part_of_speech)
            else:
                match = translator.fill_gap(gap, entry)
        except (KeyError, ValueError) as e:
            self.status.setText(f"Couldn't fill “{gap_gloss(gap)}”: {e}")
            return None
        form_text = f"/{match.entry.form}/" if match.entry.form else "a new unfinished Entry"
        self.status.setText(f"“{gap_gloss(gap)}” is now {form_text}." + ("" if entry is None else " It has another Definition."))
        self._retranslate()
        self.changed.emit()
        return match.entry

    # Adding to a Text.

    def _fill_text_picker(self):
        picked = self.text_picker.currentData()
        self.text_picker.blockSignals(True)
        self.text_picker.clear()
        texts = list(self.language.texts) if self.language is not None else []
        for text in texts:
            self.text_picker.addItem(text.name, text.id)
        self.text_picker.addItem(NEW_TEXT, None)
        index = self.text_picker.findData(picked) if picked is not None else -1
        self.text_picker.setCurrentIndex(index if index >= 0 else 0)
        self.text_picker.blockSignals(False)

    def _update_save_note(self):
        result = self.result
        if result is None:
            self.save_note.setText("")
            return
        note = f"Adds {_plural(len(result.sentences), 'Sentence')}, each with its native text as the free translation."
        gaps = len(result.gaps)
        if gaps:
            note += f" {_plural(gaps, 'Lexical Gap')} {'goes' if gaps == 1 else 'go'} in as unknown words, to coin on the Texts page or fill here first."
        self.save_note.setText(note)

    def picked_text(self) -> Text | None:
        id = self.text_picker.currentData()
        return self.language.texts.get(id) if self.language is not None and id is not None else None

    def add_to_text(self) -> Text | None:
        """Add the translation to the picked Text as real Sentences, or to a new Text, asking for its name."""
        if self.language is None or self.result is None or not self.result.sentences:
            return None
        text = self.picked_text()
        if text is None:
            default = self._new_text_name()
            name, ok = QInputDialog.getText(self, "New Text", "Name of the new Text:", text=default)
            if not ok:
                return None
            try:
                text = self.language.texts.add(name)
            except ValueError as e:
                self.save_error.setText(str(e))
                self._update_buttons()
                return None
        try:
            added = self.result.add_to(text)
        except ValueError as e:
            self.save_error.setText(str(e))
            self._update_buttons()
            return None
        self.save_error.setText("")
        self.added_text = text
        self.added.setText(f"Added {_plural(len(added), 'Sentence')} to {text.name}.")
        self._fill_text_picker()
        self.text_picker.setCurrentIndex(self.text_picker.findData(text.id))
        self._update_buttons()
        self.changed.emit()
        return text

    def _new_text_name(self) -> str:
        assert self.language is not None
        names = {text.name for text in self.language.texts}
        number = 1
        while f"Translation {number}" in names:
            number += 1
        return f"Translation {number}"

    def _open_added_text(self):
        if self.added_text is not None:
            self.text_requested.emit(self.added_text)

__all__ = ["ANALYZER_MODULE", "BACK", "FORWARD", "INSTALL_HELP", "UNSUPPORTED_TITLE", "AnalyzerUnavailable", "BackTranslationCard", "CoinWordDialog",
           "GapsCard", "GlossLanguageUnsupported", "SentenceCard", "TranslatorPage", "UseEntryDialog", "check_analyzer", "install_help",
           "load_analyzer", "needs_wordnet", "reranked"]
