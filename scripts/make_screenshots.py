# scripts/make_screenshots.py
#
# Make the screenshots for the Getting Started page in docs/source/_static/screenshots/.
# It builds a small sample Project, Kelvari, the way the Getting Started page does, opens the real main window on it,
# and saves a PNG of each page. Run it from the repo root with `uv run python scripts/make_screenshots.py`.
# It runs Qt offscreen, so it needs no screen, and it never touches your own settings or recent Project.

import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "src"
sys.path.append(str(SRC))
OUTPUT = ROOT / "docs" / "source" / "_static" / "screenshots"

from PyQt6.QtCore import QSettings
from PyQt6.QtGui import QFontDatabase, QImage
from PyQt6.QtWidgets import QApplication, QWidget

from concepticon import concept_lists
from lexicon import Form
from seed_texts import add_missing_words, missing_words, seed_text, seed_texts
from grammar import WordOrder
from wordweaver_project import Language, Project

# The sample Language: its sounds, how they're spelled, and the seed for the Word Generator, so every run makes the same words.
PROJECT_NAME = "My First Conlang"
LANGUAGE_NAME = "Kelvari"
DESCRIPTION = "Kelvari is a small sample Language, made by following the Getting Started guide."
# A new Project starts with 14 sounds. The guide takes 4 out and puts 3 in, in this order.
REMOVED_PHONEMES = ["b", "d", "f", "ɾ"]
ADDED_PHONEMES = ["t", "m", "ʃ"]
PHONEMES = ["n", "p", "k", "s", "l", "a", "e", "i", "o", "u", "t", "m", "ʃ"]
SPELLINGS = {"ʃ": "sh"}
SYLLABLE_STRUCTURES = ["CV", "CVC"]
# The Word Generator's Forms, Min syllables, Max syllables, and Seed boxes.
GENERATED_FORMS = 100
GENERATED_SYLLABLES = (1, 2)
GENERATOR_SEED = 7
CONCEPT_LIST = "Swadesh-1955-100"
SEED_TEXT = "First Sentences"
# The Sentence translated in the sample, and the words in it, by their Gloss.
TRANSLATED_SENTENCE = "I see a dog."
TRANSLATED_GLOSSES = ["I", "see", "dog"]
WINDOW_SIZE = (1280, 800)

def _fill_with_generated_forms(language: Language):
    """Click Generate in the Word Generator, then Fill Unfinished, with the settings the Getting Started page gives."""
    batch = language.generate_syllables(GENERATED_FORMS, GENERATED_SYLLABLES, GENERATOR_SEED)
    language.lexicon.fill_unfinished([Form(symbol for syllable in syllables for symbol in syllable.symbols) for syllables in batch])

def _entry_with_gloss(language: Language, gloss: str):
    # The first Entry with this Gloss, like the Texts page matches a word.
    for entry in language.lexicon:
        if gloss in entry.glosses:
            return entry
    raise LookupError(f"No Entry has the Gloss {gloss!r}")

def build_sample_project() -> Project:
    """Build Kelvari through the model, following the steps of the Getting Started page in order."""
    # 1. New Project, which starts from the default Project, with one Language.
    project = Project.load(SRC / "default.wwproj")
    project.name = PROJECT_NAME
    project.file = None
    language = project.languages[0]
    language.name = LANGUAGE_NAME
    language.description = DESCRIPTION

    # 2. Phonology: about a dozen sounds.
    for symbol in REMOVED_PHONEMES:
        language.inventory.remove(symbol)
    for symbol in ADDED_PHONEMES:
        language.inventory.add(symbol)

    # 3. Phonotactics: simple syllables.
    for notation in SYLLABLE_STRUCTURES:
        language.phonotactics.add_syllable_structure(notation)

    # 4. Lexicon: seed from the Swadesh 100, then fill the unfinished Entries with generated Forms.
    swadesh = next(concept_list for concept_list in concept_lists() if concept_list.id == CONCEPT_LIST)
    language.lexicon.seed_from_concept_list(swadesh)
    _fill_with_generated_forms(language)

    # 5. Grammar: two Parts of Speech, a Category for nouns, and the Word Order.
    grammar = language.grammar
    noun = grammar.add_part_of_speech("noun")
    grammar.add_part_of_speech("verb")
    number = grammar.add_category("number", [noun])
    grammar.add_value(number, "singular", "SG")
    grammar.add_value(number, "plural", "PL")
    grammar.word_order = WordOrder.SOV

    # 6. Orthographies: a Latin Script, and a Romanization that spells each Phoneme with a letter.
    latin = project.scripts.add_from_preset("Latin")
    romanization = language.orthographies.add("Romanization", latin)
    for phoneme in PHONEMES:
        romanization.add_rule([phoneme], romanization.parse_graphemes(SPELLINGS.get(phoneme, phoneme)))

    # 7. Texts: First Sentences, with the words it needs added and given Forms, and one Sentence translated.
    seed = next(seed for seed in seed_texts() if seed.name == SEED_TEXT)
    text = seed_text(language.texts, seed)
    add_missing_words(language.lexicon, missing_words(language.lexicon, seed.words))
    _fill_with_generated_forms(language)
    sentence = next(sentence for sentence in text.sentences if sentence.translation == TRANSLATED_SENTENCE)
    words = " ".join(str(_entry_with_gloss(language, gloss).form) for gloss in TRANSLATED_GLOSSES)
    text.set_tokens(sentence, language.texts.parse(words))
    return project

def _settle(app: QApplication):
    # Let layouts, deferred deletes and repaints finish before a grab.
    for _ in range(5):
        app.processEvents()

def _save(widget: QWidget, name: str, app: QApplication):
    _settle(app)
    image = widget.grab().toImage()
    _save_image(image, OUTPUT / name)

def _save_image(image: QImage, path: Path):
    # Quality 0 is the smallest PNG Qt makes; PNGs are lossless, so it only takes longer to write.
    if not image.save(str(path), "PNG", 0):
        raise OSError(f"Couldn't save {path}")
    print(f"Saved {path.relative_to(ROOT)} ({path.stat().st_size // 1024} KB)")

def _scroll_to(page: QWidget, widget: QWidget):
    # Scroll a page's scroll area so a card is at the top.
    from PyQt6.QtWidgets import QScrollArea
    scroll = page.findChild(QScrollArea)
    if scroll is not None:
        bar = scroll.verticalScrollBar()
        if bar is not None:
            bar.setValue(widget.y() - 12)

def _dictionary_png(project: Project, language: Language, window, app: QApplication):
    """Export the Dictionary PDF and render its first page, or grab the Export Dictionary dialog without a renderer."""
    from dictionary_export_dialog import ExportDictionaryDialog
    from exports import export_dictionary_pdf
    pdftoppm = shutil.which("pdftoppm")
    if pdftoppm is None:
        print("pdftoppm isn't installed, so dictionary_pdf.png is the Export Dictionary dialog instead of the PDF.")
        dialog = ExportDictionaryDialog(project, language, window)
        dialog.show()
        _save(dialog, "dictionary_pdf.png", app)
        dialog.close()
        return
    with tempfile.TemporaryDirectory() as folder:
        pdf = Path(folder) / f"{language.name} Dictionary.pdf"
        export_dictionary_pdf(project, language, pdf)
        # Page 1 is the title page, so the first entries on page 2 go next to it.
        subprocess.run([pdftoppm, "-png", "-r", "60", "-f", "1", "-l", "2", str(pdf), str(Path(folder) / "page")], check=True)
        pages = [QImage(str(path)) for path in sorted(Path(folder).glob("page*.png"))]
        _save_image(_side_by_side(pages), OUTPUT / "dictionary_pdf.png")

def _side_by_side(pages: list[QImage], gap: int = 24) -> QImage:
    # The pages next to each other on a grey desk, each with a thin border, like a PDF viewer shows them.
    from PyQt6.QtGui import QColor, QPainter
    width = sum(page.width() for page in pages) + gap * (len(pages) + 1)
    height = max(page.height() for page in pages) + gap * 2
    image = QImage(width, height, QImage.Format.Format_RGB32)
    image.fill(QColor("#e5e5ea"))
    painter = QPainter(image)
    x = gap
    for page in pages:
        painter.drawImage(x, gap, page)
        painter.setPen(QColor("#b0b0b8"))
        painter.drawRect(x - 1, gap - 1, page.width() + 1, page.height() + 1)
        x += page.width() + gap
    painter.end()
    return image

def make_screenshots():
    OUTPUT.mkdir(parents=True, exist_ok=True)
    # Qt draws offscreen, and the app's settings, like the theme and recent IPA symbols, go to a throwaway folder.
    # Both have to happen before the app's modules are imported, since the theme reads its setting on import.
    os.environ["QT_QPA_PLATFORM"] = "offscreen"
    settings = tempfile.TemporaryDirectory(prefix="wordweaver-screenshots-")
    QSettings.setDefaultFormat(QSettings.Format.IniFormat)
    QSettings.setPath(QSettings.Format.IniFormat, QSettings.Scope.UserScope, settings.name)
    app = QApplication.instance() or QApplication([])
    assert isinstance(app, QApplication)
    # The IPA font ships with the app, so IPA never comes out as boxes, whatever fonts the machine has.
    for font in sorted((SRC / "fonts" / "charis_sil").glob("*.ttf")):
        QFontDatabase.addApplicationFont(str(font))
    from main import App
    from theme import theme
    # Always the light theme, without saving it as a setting.
    theme.mode = "light"
    theme.apply(app)

    # First, the welcome page, with no Project open.
    window = App(None)
    window.resize(*WINDOW_SIZE)
    window.show()
    _save(window, "welcome.png", app)

    # Then the sample Project, one page at a time.
    project = build_sample_project()
    window.project = project
    window._update_main_view()
    language = project.languages[0]
    window._open_page("overview")
    _save(window, "overview.png", app)
    window._open_page("phonology")
    _save(window, "phonology.png", app)
    window._open_page("phonotactics")
    _save(window, "phonotactics.png", app)
    window._open_page("lexicon")
    window.lexicon_page.unfinished_filter.setChecked(False)
    _save(window, "lexicon.png", app)
    window._open_page("grammar")
    categories = window.grammar_page.categories_card
    categories.list.setCurrentRow(0)
    _settle(app)
    _scroll_to(window.grammar_page, window.grammar_page.parts_of_speech_card)
    _save(window, "grammar.png", app)
    window._open_page("orthographies")
    window.orthography_page.list_card.pick(language.orthographies.primary)
    _settle(app)
    # The Spelling Rules are what this step adds, so they go at the top.
    _scroll_to(window.orthography_page, window.orthography_page.orthography_card)
    _save(window, "orthographies.png", app)
    window._open_page("texts")
    texts = window.texts_page
    texts.list_card.pick(next(iter(language.texts)))
    text = texts.text_card.text
    assert text is not None
    texts.text_card.pick(next(sentence for sentence in text.sentences if sentence.translation == TRANSLATED_SENTENCE))
    _settle(app)
    _scroll_to(texts, texts.text_card)
    _save(window, "texts.png", app)
    _dictionary_png(project, language, window, app)
    # Leave without closing the window, since closing it forgets the recent Project in your own cache.
    window.hide()
    settings.cleanup()

if __name__ == "__main__":
    make_screenshots()
