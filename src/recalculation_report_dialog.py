# recalculation_report_dialog.py
#
# What one Recalculation did to a daughter: the Entries it added, changed, and removed, with their old and new Forms,
# and the inherited Grammar records it added, changed, and removed (ADR 0005), and the Entries whose Definitions changed.

from PyQt6.QtCore import QSize
from PyQt6.QtWidgets import QDialog, QDialogButtonBox, QHeaderView, QTreeWidget, QTreeWidgetItem, QVBoxLayout, QWidget

from change_preview_dialog import meaning_text
from descent import RecalculationReport
from descent_exception import EntryContent
from grammar import Grammar, GrammaticalCategory, InflectionClass, InflectionRule, PartOfSpeech, Value
from grammar_exception import GrammarRecordKind
from inherited_grammar import GrammarRecord
from lexicon import Entry, Form
from morphological_type import type_mismatch, type_name
from widgets import DialogBody, fit_to_screen, label
from wordweaver_project import Language

def report_summary(daughter: Language, report: RecalculationReport) -> str:
    """One line for the status bar and the top of the report, like "Recalculated Test: 1 added, 2 changed, 0 removed.".

    When Recalculation touched any Irregular Forms (ADR 0002), or the inherited Grammar (ADR 0005), it adds a count of those too,
    and likewise of carried Texts it rebuilt and of Forms a Change had to skip, and when Entries have Competing Forms with none picked yet,
    it says how many.
    """
    if report.is_empty:
        message = f"{daughter.name} was already up to date."
    else:
        message = f"Recalculated {daughter.name}: {len(report.added)} added, {len(report.changed)} changed, {len(report.removed)} removed."
    irregular = (len(report.irregular_added), len(report.irregular_changed), len(report.irregular_removed))
    if any(irregular):
        message += " Irregular Forms: {} new, {} changed, {} removed.".format(*irregular)
    grammar = (len(report.grammar_added), len(report.grammar_changed) + len(report.grammar_settings_changed), len(report.grammar_removed))
    if any(grammar):
        message += " Grammar: {} new, {} changed, {} removed.".format(*grammar)
    if report.definitions_changed:
        count = len(report.definitions_changed)
        message += f" {count} {'Entry means' if count == 1 else 'Entries mean'} something new."
    if report.texts:
        count = len(report.texts)
        message += f" {count} carried {'Text' if count == 1 else 'Texts'} rebuilt."
        if report.texts_reordered:
            count = len(report.texts_reordered)
            message += f" {count} {'was' if count == 1 else 'were'} put in the new Word Order."
    # Sentences a Word Order Shift couldn't sort out stay in the old order, so say how many, even when nothing changed, like Competing Forms.
    if report.sentences_unordered:
        count = len(report.sentences_unordered)
        message += (f" {count} carried {'Sentence keeps' if count == 1 else 'Sentences keep'} the old Word Order, "
                    "since its subject, verb, and object couldn't be found.")
    # Words a Grammatical Change couldn't map are flagged, so say how many Sentences have one, even when nothing changed.
    if report.sentences_unmapped:
        count = len(report.sentences_unmapped)
        message += (f" {count} carried {'Sentence has' if count == 1 else 'Sentences have'} a word a Grammatical Change couldn't map, "
                    "flagged for you to fix.")
    if report.problems:
        message += f" Some Changes skipped {len(report.problems)} {'Form' if len(report.problems) == 1 else 'Forms'}."
    # Entries whose parents disagree wait for you to pick a Form, so say how many, even when nothing changed.
    if report.competing:
        count = len(report.competing)
        message += f" {count} {'Entry has' if count == 1 else 'Entries have'} Competing Forms to pick from."
    return message

def type_hint_text(daughter: Language) -> str:
    """A line saying the daughter's Grammar now looks like another Morphological Type than its label, or "" when it matches (#126)."""
    reading = type_mismatch(daughter.grammar, daughter.lexicon)
    if reading is None:
        return ""
    return (f"{daughter.name}'s Grammar now looks {type_name(reading.type)}, but its Morphological Type is still "
            f"{type_name(daughter.grammar.morphological_type)}. {reading.reason} You can change it on the Grammar page.")

def grammar_rows(report: RecalculationReport, grammar: Grammar) -> list[tuple[str, list[str]]]:
    """The Grammar part of the report as groups of rows, like ("Grammar changed", ["Value plural (PL)"]). Empty groups are left out."""
    changed = [grammar_record_text(record, grammar) for record in report.grammar_changed]
    changed += [_setting_text(kind, grammar) for kind in report.grammar_settings_changed]
    groups = (("Grammar added", [grammar_record_text(r, grammar) for r in report.grammar_added]), ("Grammar changed", changed),
              ("Grammar removed", [grammar_record_text(r, grammar) for r in report.grammar_removed]))
    return [(name, rows) for name, rows in groups if rows]

def unordered_rows(report: RecalculationReport, daughter: Language) -> list[str]:
    """The carried Sentences a Word Order Shift couldn't reorder, each as the daughter reads it, so you can find and fix them."""
    return [daughter.texts.spell(sentence).text() for sentence in report.sentences_unordered]

def unmapped_rows(report: RecalculationReport, daughter: Language) -> list[str]:
    """The carried Sentences with a word a Grammatical Change couldn't map, each as the daughter reads it, so you can find and fix them."""
    return [daughter.texts.spell(sentence).text() for sentence in report.sentences_unmapped]

def grammar_record_text(record: GrammarRecord, grammar: Grammar) -> str:
    """A Grammar record in a few words, like "Value plural (PL)" or "Inflection rule for plural"."""
    if isinstance(record, PartOfSpeech):
        return f"Part of Speech {record.name}"
    if isinstance(record, GrammaticalCategory):
        return f"Grammatical Category {record.name}"
    if isinstance(record, Value):
        return f"Value {record.name}" + (f" ({record.abbreviation})" if record.abbreviation else "")
    if isinstance(record, InflectionClass):
        return f"Inflection Class {record.name}"
    assert isinstance(record, InflectionRule)
    # A removed rule's Values may be gone too, so it just says what it was.
    values = [grammar.get_value(id) for id in record.value_ids]
    names = ", ".join(v.name for v in values if v is not None)
    return f"Inflection rule for {names}" if names else "Inflection rule"

def _setting_text(kind: GrammarRecordKind, grammar: Grammar) -> str:
    if kind is GrammarRecordKind.WORD_ORDER:
        return f"Word Order, now {grammar.word_order.name}"
    return f"Morphological Type, now {grammar.morphological_type.name.lower()}"

def report_rows(report: RecalculationReport) -> list[tuple[str, list[tuple[str, str, str]]]]:
    """The report as groups of rows, like ("Changed", [("wolf", "/lupu/", "/lubi/")]). Groups with no Entries are left out.

    Each row is an Entry's Glosses, its old Form, and its new Form. An added Entry has no old Form, and a removed one has no new Form.
    """
    groups = (("Added", report.added), ("Changed", report.changed), ("Removed", report.removed))
    return [(name, [_row(report, entry) for entry in entries]) for name, entries in groups if entries]

def meaning_rows(report: RecalculationReport) -> list[tuple[str, str, str]]:
    """The Entries whose Definitions changed, like after a Semantic Change: each one's Form, and its Glosses before and after."""
    return [(_form_text(entry.form), meaning_text(report.old_definitions.get(entry.id, ())), meaning_text(EntryContent.of(entry).definitions))
            for entry in report.definitions_changed]

def _row(report: RecalculationReport, entry: Entry) -> tuple[str, str, str]:
    return "; ".join(entry.glosses) or "(no Gloss)", _form_text(report.old_form(entry)), _form_text(report.new_form(entry))

def _form_text(form: Form | None) -> str:
    if form is None:
        return ""
    return f"/{form}/" if form.phonemes else "(no Form)"

class RecalculationReportDialog(QDialog):
    """Shows what Recalculating a daughter changed in its Lexicon. It only reads the report, so closing it undoes nothing."""

    def __init__(self, daughter: Language, report: RecalculationReport, parent: QWidget | None=None, available: QSize | None=None):
        super().__init__(parent)
        self.setWindowTitle(f"Recalculated {daughter.name}")
        body = QWidget(self)
        layout = QVBoxLayout(body)
        layout.setContentsMargins(0, 0, 0, 0)
        self.summary = label(report_summary(daughter, report), "cardTitle", self)
        self.summary.setWordWrap(True)
        layout.addWidget(self.summary)
        # When the Grammar no longer looks like its Morphological Type, say so, since a Grammatical Change may be why (#126).
        self.type_hint = label(type_hint_text(daughter), parent=self)
        self.type_hint.setWordWrap(True)
        self.type_hint.setVisible(bool(self.type_hint.text()))
        layout.addWidget(self.type_hint)
        help = label("Each Entry's Glosses, then its Form before and after Recalculating.", "muted", self)
        help.setWordWrap(True)
        layout.addWidget(help)

        # One group for each of added, changed, and removed, open so you can read it all at once.
        self.tree = QTreeWidget(self)
        self.tree.setColumnCount(3)
        self.tree.setHeaderLabels(["Entry", "Before", "After"])
        self.tree.setRootIsDecorated(False)
        self.tree.setMinimumHeight(220)
        header = self.tree.header()
        if header is not None:
            header.setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        for name, rows in report_rows(report):
            group = QTreeWidgetItem(self.tree, [f"{name} ({len(rows)})"])
            group.setFirstColumnSpanned(True)
            for row in rows:
                QTreeWidgetItem(group, list(row))
            group.setExpanded(True)
        # Then the Entries that mean something new, with their Glosses before and after.
        meanings = meaning_rows(report)
        if meanings:
            group = QTreeWidgetItem(self.tree, [f"Meaning changed ({len(meanings)})"])
            group.setFirstColumnSpanned(True)
            for row in meanings:
                QTreeWidgetItem(group, list(row))
            group.setExpanded(True)
        # Then the inherited Grammar, which has no Forms, so each row spans the columns.
        for name, texts in grammar_rows(report, daughter.grammar):
            group = QTreeWidgetItem(self.tree, [f"{name} ({len(texts)})"])
            group.setFirstColumnSpanned(True)
            for text in texts:
                QTreeWidgetItem(group, [text]).setFirstColumnSpanned(True)
            group.setExpanded(True)
        # Then the carried Sentences left in the old Word Order (see word_order_shift.reorder).
        unordered = unordered_rows(report, daughter)
        if unordered:
            group = QTreeWidgetItem(self.tree, [f"Sentences in the old Word Order ({len(unordered)})"])
            group.setFirstColumnSpanned(True)
            for text in unordered:
                QTreeWidgetItem(group, [text]).setFirstColumnSpanned(True)
            group.setExpanded(True)
        # And the ones with a word a Grammatical Change couldn't map (see carried_texts.follow_grammaticalizations).
        unmapped = unmapped_rows(report, daughter)
        if unmapped:
            group = QTreeWidgetItem(self.tree, [f"Sentences with a word to fix ({len(unmapped)})"])
            group.setFirstColumnSpanned(True)
            for text in unmapped:
                QTreeWidgetItem(group, [text]).setFirstColumnSpanned(True)
            group.setExpanded(True)
        self.tree.setVisible(not report.is_empty or bool(unordered) or bool(unmapped))
        layout.addWidget(self.tree)

        outer = QVBoxLayout(self)
        self.body = DialogBody(body, self)
        outer.addWidget(self.body)
        close = QDialogButtonBox(QDialogButtonBox.StandardButton.Close, self)
        close.rejected.connect(self.reject)
        outer.addWidget(close)
        self.setMinimumWidth(460)
        fit_to_screen(self, self.body, available=available)

__all__ = ["RecalculationReportDialog", "grammar_record_text", "grammar_rows", "meaning_rows", "report_rows", "report_summary", "type_hint_text",
           "unmapped_rows", "unordered_rows"]
