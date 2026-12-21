# wwapi/_orthography.py

"""Orthographies: how a Language writes its Forms with a Script, through Spelling Rules, Entry-level rules (Logograms) and Seeding."""

from lexicon import Form
from logography_seed import seed_candidates, seed_logography
from orthography import Orthography, SpellingRule, SpellingUnit, WritingSystemType
from script_change import change_script
from sound_context import Context
from wordweaver_project import Language
from wwapi._base import Base, model_errors, mutation, operation
from wwapi.errors import Invalid
from wwapi.resolve import Ref, enum_name, parse_enum, resolve
from wwapi.shapes import side_text

def orthography_shape(language: Language, orthography: Orthography) -> dict:
    """An Orthography: its Language and Script, its type, how many Spelling Rules and Entry-level rules it has, and whether it's primary."""
    return {"id": orthography.id, "name": orthography.name, "language": language.name, "script": orthography.script.name,
            "type": enum_name(orthography.writing_system_type), "rules": len(orthography.rules), "entry_rules": len(orthography.entry_rules),
            "primary": language.orthographies.primary is orthography}

def rule_shape(orthography: Orthography, rule: SpellingRule) -> dict:
    """A Spelling Rule: the Phonemes it spells, the Graphemes it writes them with, its unit, and its context."""
    return {"id": rule.id, "orthography": orthography.name, "phonemes": list(rule.phonemes),
            "graphemes": [g.name if g is not None else None for g in orthography.graphemes_of(rule)],
            "unit": enum_name(rule.unit).replace("-", "_"), "before": side_text(rule.context.before), "after": side_text(rule.context.after),
            "notation": rule.notation}

class OrthographyMixin(Base):
    @operation()
    def orthographies(self, language: Ref) -> list[dict]:
        """A Language's Orthographies.

        :param language: The Language's name or ID.
        """
        target = self._language(language)
        return [orthography_shape(target, orthography) for orthography in target.orthographies]

    @mutation
    def add_orthography(self, language: Ref, name: str, script: Ref, type: str = "alphabet", primary: bool = False) -> dict:
        """Add an Orthography to a Language, writing with one of the project's Scripts. The first one is primary.

        :param language: The Language's name or ID.
        :param name: Its name, which none of the Language's other Orthographies may have.
        :param script: The Script it writes with, by name or ID.
        :param type: "alphabet", "abjad", "abugida", "syllabary", "logography" or "featural". It's only a label.
        :param primary: Make it the Language's primary Orthography, which exports spell Entries with.
        """
        target = self._language(language)
        writes_with = self._script(script)
        kind = parse_enum("writing system type", WritingSystemType, type)
        with model_errors():
            orthography = target.orthographies.add(name.strip(), writes_with, kind)
        if primary:
            target.orthographies.primary = orthography
        return orthography_shape(target, orthography)

    @mutation
    def add_spelling_rule(self, language: Ref, orthography: Ref, phonemes: str | list[str], graphemes: list[Ref],
                          unit: str = "phonemes", before: str | None = None, after: str | None = None) -> dict:
        """Add a Spelling Rule to the end of an Orthography's rules: some Phonemes, and the Graphemes they're written with.

        :param language: The Language's name or ID.
        :param orthography: The Orthography's name or ID.
        :param phonemes: The Phonemes, as IPA text like "ts" or a list of symbols.
        :param graphemes: The Graphemes of the Orthography's Script, by name, ID or code point. Empty for Phonemes that aren't written.
        :param unit: "phonemes" for a run of Phonemes, "syllable" for a whole syllable (or its start), or "vowel_mark" for an abugida's
            vowel mark on a consonant.
        :param before: What has to come before: a Phoneme, a Phoneme Class's name or label, or "#" for the start of the word.
        :param after: What has to come after, the same way. "#" is the end of the word.
        """
        target = self._language(language)
        found = self._orthography(target, orthography)
        phonemes_spelled = Form.parse(phonemes, target.inventory.symbols).phonemes if isinstance(phonemes, str) else tuple(p.strip() for p in phonemes)
        written = [self._grapheme(found.script, ref) for ref in graphemes]
        spelling_unit = parse_enum("spelling unit", SpellingUnit, unit)
        context = Context(self._side(target, before), self._side(target, after))
        with model_errors():
            rule = found.add_rule(phonemes_spelled, written, context, spelling_unit)
        return rule_shape(found, rule)

    @mutation
    def add_entry_spelling(self, language: Ref, orthography: Ref, entry: Ref, graphemes: list[Ref]) -> dict:
        """Write a whole Entry with some Graphemes, like a Logogram. It wins over the sound-level Spelling Rules.

        :param language: The Language's name or ID.
        :param orthography: The Orthography's name or ID.
        :param entry: The Entry's ID, or a Gloss only it has.
        :param graphemes: The Graphemes of the Orthography's Script, by name, ID or code point.
        """
        target = self._language(language)
        found = self._orthography(target, orthography)
        word = self._entry(target, entry)
        written = [self._grapheme(found.script, ref) for ref in graphemes]
        with model_errors():
            found.add_entry_rule(word, written)
        return orthography_shape(target, found)

    @mutation
    def seed_logography(self, language: Ref, orthography: Ref) -> dict:
        """Seed a logography: give each finished Entry without an Entry-level rule its own new Grapheme in the Orthography's Script,
        named after its first Gloss, with a Private Use code point and the Entry-level rule that writes it. Draw the Glyphs after.

        :param language: The Language's name or ID.
        :param orthography: The Orthography's name or ID.
        """
        target = self._language(language)
        found = self._orthography(target, orthography)
        with model_errors():
            seeded = seed_logography(found, seed_candidates(target, found))
        return {"orthography": orthography_shape(target, found),
                "seeded": [{"entry_id": s.entry.id, "gloss": s.entry.glosses[0] if s.entry.glosses else "", "grapheme": s.grapheme.name,
                            "grapheme_id": s.grapheme.id} for s in seeded]}

    @operation()
    def spell(self, language: Ref, orthography: Ref, form: str | None = None, entry: Ref | None = None) -> dict:
        """Spell a Form, or an Entry, in an Orthography. Give one or the other.

        An Entry is spelled with its Entry-level rule if it has one. Phonemes no rule spells are gaps, shown as ? in `text`.

        :param language: The Language's name or ID.
        :param orthography: The Orthography's name or ID.
        :param form: A Form in IPA.
        :param entry: An Entry's ID, or a Gloss only it has.
        """
        target = self._language(language)
        found = self._orthography(target, orthography)
        if (form is None) == (entry is None):
            raise Invalid("Give spell a form or an entry, not both or neither")
        subject = self._entry(target, entry) if entry is not None else Form.parse(form or "", target.inventory.symbols)
        with model_errors():
            spelling = found.spell(subject)
        return {"text": spelling.text(), "graphemes": [g.id for g in spelling.graphemes], "grapheme_names": [g.name for g in spelling.graphemes],
                "gaps": list(spelling.missing), "complete": spelling.is_complete}

    @mutation
    def move_orthography(self, language: Ref, orthography: Ref, to_script: Ref, copy: bool = False) -> dict:
        """Make an Orthography write with another Script (a Script Change), bringing the Graphemes it writes with, and their Glyphs, along.

        Graphemes something else still uses are copied instead of moved, and ones the target already has, by code point, are matched.

        :param language: The Language's name or ID.
        :param orthography: The Orthography's name or ID.
        :param to_script: The Script to move it to, by name or ID.
        :param copy: Copy every Grapheme, leaving the old Script as it is.
        """
        target = self._language(language)
        found = self._orthography(target, orthography)
        script = self._script(to_script)
        with model_errors():
            change = change_script(self._project, found, script, copy)
        return {"orthography": orthography_shape(target, found), "moved": [g.name for g in change.moved],
                "copied": [g.name for g in change.copied], "matched": [g.name for g, _ in change.matched]}

    # Helpers.

    def _orthography(self, language: Language, ref: Ref) -> Orthography:
        return resolve("Orthography", list(language.orthographies), ref, where=f" in {language.name}")
