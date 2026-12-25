# wwapi/_languages.py

"""Languages and their Phonemes: the family, each Language's settings, Phoneme Inventory, Phoneme Classes, Phonotactics and Allophones."""

from typing import Literal

from phoneme_classes import PhonemeClass
from phonotactics import ConstraintAtom, ConstraintMode, IPAFeature, PhonotacticConstraint, StressRule, SyllablePart, SyllablePosition, SyllableStructure
from wordweaver_project import Language, LanguageKind
from wwapi._base import Base, descriptor_pairs, model_errors, mutation, operation
from wwapi.errors import Invalid, NotFound
from wwapi.resolve import Ref, candidates, enum_name, parse_enum, resolve
from wwapi.shapes import allophone_rule_shape, class_shape, constraint_shape, language_shape, link_shape, phonotactics_shape, syllable_structure_shape

# What `stress` takes to turn Stress off.
NO_STRESS = "none"

class LanguagesMixin(Base):
    # The family.

    @mutation
    def add_language(self, name: str, kind: str = "language", description: str = "") -> dict:
        """Add a new root Language, with no parents.

        :param name: Its name, which no other Language may have.
        :param kind: "language", "proto-language", "dialect" or "creole". It's only a label.
        :param description: A short description, like "The language of the river people".
        """
        language_kind = parse_enum("Language kind", LanguageKind, kind)
        language = self._project.add_language(self._new_language_name(name), language_kind)
        language.description = description.strip()
        return language_shape(self._project, language)

    @mutation
    def add_daughter(self, parent: Ref, name: str, kind: str = "language", description: str = "") -> dict:
        """Add a Language that descends from `parent`. It starts with a copy of the parent's Phoneme Inventory and Grammar,
        and an empty Lexicon that Recalculating fills in.

        :param parent: The parent Language's name or ID.
        :param name: The new Language's name, which no other Language may have.
        :param kind: "language", "proto-language", "dialect" or "creole".
        :param description: A short description.
        """
        parent_language = self._language(parent)
        language_kind = parse_enum("Language kind", LanguageKind, kind)
        with model_errors():
            daughter = self._project.add_daughter(parent_language, self._new_language_name(name), language_kind)
        daughter.description = description.strip()
        return language_shape(self._project, daughter)

    @mutation
    def link(self, parent: Ref, daughter: Ref) -> dict:
        """Say a Language also descends from another one, like a creole's second parent. Gives back the new link.

        :param parent: The new parent's name or ID.
        :param daughter: The daughter's name or ID.
        """
        parent_language, daughter_language = self._language(parent), self._language(daughter)
        with model_errors():
            descent = self._project.descents.link(parent_language, daughter_language)
        return link_shape(self._project, descent)

    @mutation
    def unlink(self, parent: Ref, daughter: Ref) -> dict:
        """Detach a daughter from one of its parents. The daughter keeps every Form it has now: the Entries that came down the link become
        ordinary Entries, keeping their Etymons, and the link's Changes and Stages go with it.

        :param parent: The parent's name or ID.
        :param daughter: The daughter's name or ID.
        """
        descent = self._descent(parent, daughter)
        with model_errors():
            report = self._project.descents.detach(descent)
        return {"ordinary": len(report.ordinary), "folded": len(report.folded), "irregular_forms": report.irregular_forms,
                "changes": report.changes, "stages": report.stages}

    @mutation
    def set_language(self, name: Ref, kind: str | None = None, description: str | None = None, stress: str | None = None,
                     rename: str | None = None, descriptors: list[dict] | None = None, length: bool | None = None) -> dict:
        """Edit a Language's settings. Leave out what shouldn't change.

        :param name: The Language's name or ID.
        :param kind: "language", "proto-language", "dialect" or "creole".
        :param description: A new description.
        :param stress: Where Stress goes: "initial", "final", "penultimate", "antepenultimate" or "free", or "none" to stop using Stress.
        :param rename: A new name, which no other Language may have.
        :param descriptors: Its Descriptors, which replace the ones it has, in this order, each like {"name": "Era", "value": "Bronze Age"}.
            They're apart from the description, which stays. [] takes them all off.
        :param length: Whether it uses Length, long Phonemes like aː. `set_syllable_structure` says which positions can be long.
        """
        language = self._language(name)
        pairs = descriptor_pairs(descriptors) if descriptors is not None else None
        new_kind = parse_enum("Language kind", LanguageKind, kind) if kind is not None else None
        rule = None
        if stress is not None and stress.strip().lower() != NO_STRESS:
            rule = parse_enum("stress rule (or \"none\")", StressRule, stress)
        new_name = self._new_language_name(rename, language) if rename is not None else None
        if pairs is not None:
            # Checked before anything changes, so bad Descriptors leave the Language as it was.
            with model_errors():
                language.descriptors.replace(pairs)
        if new_kind is not None:
            language.kind = new_kind
        if description is not None:
            language.description = description.strip()
        if stress is not None:
            language.suprasegmentals.stress = rule is not None
            if rule is not None:
                language.phonotactics.stress_rule = rule
        if length is not None:
            language.suprasegmentals.length = length
        if new_name is not None:
            language.name = new_name
        return language_shape(self._project, language)

    @operation()
    def family_tree(self, format: Literal["mermaid", "json"] = "mermaid") -> dict:
        """The Descent graph: every Language and the links between them.

        :param format: "mermaid" gives a Mermaid flowchart under `mermaid`. "json" gives `languages`, `links` and `roots`.
        """
        project, descents = self._project, self._project.descents
        if format == "json":
            return {
                "languages": [{"id": language.id, "name": language.name, "kind": enum_name(language.kind),
                               "out_of_date": descents.is_out_of_date(language)} for language in project.languages],
                "links": [{"id": d.id, "parent": descents.parent_of(d).name, "daughter": descents.daughter_of(d).name} for d in descents],
                "roots": [language.name for language in project.languages if not descents.parents(language)],
            }
        if format != "mermaid":
            raise Invalid(f"{format!r} isn't a family tree format. It can be: mermaid, json")
        lines = ["graph TD"]
        for language in project.languages:
            label = language.name.replace('"', "'")
            kind = "" if language.kind is LanguageKind.LANGUAGE else f"<br/><i>{language.kind}</i>"
            lines.append(f'    L{language.id}["{label}{kind}"]')
        for descent in descents:
            lines.append(f"    L{descent.parent_id} --> L{descent.daughter_id}")
        return {"mermaid": "\n".join(lines)}

    # Phonemes.

    @mutation
    def set_phonemes(self, language: Ref, ipa: list[str]) -> dict:
        """Make a Language's Phoneme Inventory exactly these Phonemes. Ones it had that aren't listed are removed,
        ones it already had keep their place, and new ones go on the end.

        :param language: The Language's name or ID.
        :param ipa: The Phonemes, each as its IPA symbol.
        """
        target = self._language(language)
        with model_errors():
            target.inventory.set_symbols([symbol.strip() for symbol in ipa])
        return language_shape(self._project, target)

    @mutation
    def add_phoneme(self, language: Ref, ipa: str) -> dict:
        """Add a Phoneme to a Language's Phoneme Inventory.

        :param language: The Language's name or ID.
        :param ipa: The Phoneme's IPA symbol, like "ʃ".
        """
        target = self._language(language)
        with model_errors():
            target.inventory.add(ipa.strip())
        return language_shape(self._project, target)

    @mutation
    def remove_phoneme(self, language: Ref, ipa: str) -> dict:
        """Take a Phoneme out of a Language's Phoneme Inventory. Forms that use it keep it.

        :param language: The Language's name or ID.
        :param ipa: The Phoneme's IPA symbol.
        """
        target = self._language(language)
        symbol = ipa.strip()
        if symbol not in target.inventory:
            raise NotFound(f"{target.name} has no Phoneme {symbol}. Its Phonemes are: {candidates(target.inventory.symbols, str)}")
        target.inventory.remove(symbol)
        return language_shape(self._project, target)

    @mutation
    def add_class(self, language: Ref, name: str, label: str = "", phonemes: list[str] | None = None) -> dict:
        """Add a Phoneme Class, like Stops, that Sound Changes, Syllable Structures and contexts can name.

        :param language: The Language's name or ID.
        :param name: The Class's name.
        :param label: A short label for Syllable Structures, like C or Nf: a capital letter, maybe followed by small letters or digits.
        :param phonemes: Its Phonemes, from the Inventory.
        """
        target = self._language(language)
        self._check_in_inventory(target, phonemes or [])
        with model_errors():
            phoneme_class = target.add_class(name.strip(), label.strip())
            for symbol in phonemes or []:
                phoneme_class.add(symbol)
        return class_shape(phoneme_class) | {"language": target.name}

    @mutation
    def set_class(self, language: Ref, name: str, rename: str | None = None, label: str | None = None,
                  phonemes: list[str] | None = None) -> dict:
        """Edit a Phoneme Class. Leave out what shouldn't change.

        :param language: The Language's name or ID.
        :param name: The Class's name, or its label.
        :param rename: A new name.
        :param label: A new label, or "" to take its label away.
        :param phonemes: Its Phonemes from now on, from the Inventory.
        """
        target = self._language(language)
        phoneme_class = self._class(target, name)
        self._check_in_inventory(target, phonemes or [])
        with model_errors():
            if rename is not None:
                phoneme_class.name = rename.strip()
            if label is not None:
                phoneme_class.label = label.strip()
            if phonemes is not None:
                for symbol in list(phoneme_class.symbols):
                    if symbol not in phonemes:
                        phoneme_class.remove(symbol)
                for symbol in phonemes:
                    phoneme_class.add(symbol)
        return class_shape(phoneme_class) | {"language": target.name}

    @mutation
    def remove_class(self, language: Ref, name: str) -> dict:
        """Remove one of a Language's own Phoneme Classes. The default Classes, like Consonant and Vowel, can't be removed.

        :param language: The Language's name or ID.
        :param name: The Class's name, or its label.
        """
        target = self._language(language)
        phoneme_class = self._class(target, name)
        with model_errors():
            target.remove_class(phoneme_class)
        return {"removed": phoneme_class.name, "language": target.name}

    @mutation
    def add_syllable_structure(self, language: Ref, notation: str, long_positions: list[int] | None = None,
                               frequency: float | None = None) -> dict:
        """Add a Syllable Structure to a Language's Phonotactics.

        :param language: The Language's name or ID.
        :param notation: The structure in Class labels, with optional parts in brackets, like "(C)V(C)".
        :param long_positions: Which positions can hold a long Phoneme, counting from 0, when the Language uses Length.
        :param frequency: How common it is in generated Forms, as a weight. 1 is normal, and 0.05 is rare.
        """
        target = self._language(language)
        with model_errors():
            structure = target.phonotactics.add_syllable_structure(notation)
            try:
                self._change_structure(structure, long_positions, frequency)
            except ValueError:
                target.phonotactics.remove_syllable_structure(structure)
                raise
        return {"language": target.name, **syllable_structure_shape(structure),
                "syllable_structures": [s.notation for s in target.phonotactics.syllable_structures]}

    @mutation
    def remove_syllable_structure(self, language: Ref, notation: str) -> dict:
        """Remove a Syllable Structure from a Language's Phonotactics.

        :param language: The Language's name or ID.
        :param notation: The structure, written as it's listed, like "(C)V(C)".
        """
        target = self._language(language)
        target.phonotactics.remove_syllable_structure(self._structure(target, notation))
        return {"language": target.name, "syllable_structures": [s.notation for s in target.phonotactics.syllable_structures]}

    @mutation
    def set_syllable_structure(self, language: Ref, notation: str, new_notation: str | None = None,
                               long_positions: list[int] | None = None, frequency: float | None = None) -> dict:
        """Edit a Syllable Structure. Leave out what shouldn't change.

        :param language: The Language's name or ID.
        :param notation: The structure, written as it's listed, like "(C)V(C)".
        :param new_notation: What to change it to. Positions that keep their label keep their Length.
        :param long_positions: Which positions can hold a long Phoneme, counting from 0, so [1] is the V of "(C)V(C)". [] allows none.
            It only matters when the Language uses Length, which `set_language` turns on.
        :param frequency: How common it is in generated Forms, as a weight. 1 is normal, and 0.05 is rare.
        """
        target = self._language(language)
        structure = self._structure(target, notation)
        old = (structure.notation, structure.long_positions, structure.frequency)
        with model_errors():
            try:
                if new_notation is not None:
                    structure.notation = new_notation
                self._change_structure(structure, long_positions, frequency)
            except ValueError:
                # Put back anything that changed first, so a mistake leaves the structure as it was.
                structure._notation, structure.long_positions, structure.frequency = old
                raise
        return {"language": target.name, **syllable_structure_shape(structure)}

    @operation("read")
    def phonotactics(self, language: Ref) -> dict:
        """A Language's Phonotactics: its Syllable Structures with their Length and frequency, its Phonotactic Constraints with their IDs,
        and whether it uses Stress and Length.

        :param language: The Language's name or ID.
        """
        return phonotactics_shape(self._language(language))

    @mutation
    def add_constraint(self, language: Ref, sequence: list[str], mode: str = "ban", part: str | None = None, position: str = "any",
                       across_boundaries: bool = True, allowed: list[list[str]] | None = None, feature: str = "place",
                       target: str | None = None, target_part: str | None = None) -> dict:
        """Add a Phonotactic Constraint, a rule about which Phonemes can go where. Give each sound as a Phoneme, or a Class's label or name.

        :param language: The Language's name or ID.
        :param sequence: The sounds in a row that it's about, like ["l", "k"] or ["N"]. A "match" takes just one.
        :param mode: "ban" the sequence, "allow" nothing else in that part, "limit" the sequence to the ones in `allowed`,
            or make its sound "match" a later one.
        :param part: The syllable part it's in: "onset", "nucleus" or "coda". Leave it out for anywhere.
        :param position: Which syllables it's about: "any", "first", "middle", "last", "only", "non-first" or "non-last".
            A one-syllable word's syllable is both first and last.
        :param across_boundaries: Whether a sequence can run into the next syllable. For a "match", whether the later sound is in the next
            syllable, and not in the same one.
        :param allowed: For "limit", what the sequence can be, like [["a", "i̯"], ["e", "i̯"]] for ["V", "G"].
        :param feature: For "match", what the two sounds share: "place", or "phoneme" when they have to be the same Phoneme.
        :param target: For "match", which later sound it has to match. Leave it out for any Phoneme.
        :param target_part: For "match", the syllable part the later sound is in. Leave it out for anywhere.
        """
        owner = self._language(language)
        kind = parse_enum("constraint mode", ConstraintMode, mode)
        where = parse_enum("syllable part", SyllablePart, part) if part is not None else None
        which = parse_enum("syllable position", SyllablePosition, position)
        shared = parse_enum("feature", IPAFeature, feature)
        target_where = parse_enum("syllable part", SyllablePart, target_part) if target_part is not None else None
        if allowed is not None and kind is not ConstraintMode.LIMIT:
            raise Invalid("Only a \"limit\" constraint takes `allowed`")
        if kind is not ConstraintMode.MATCH and (target is not None or target_part is not None or shared is not IPAFeature.PLACE):
            raise Invalid("Only a \"match\" constraint takes `feature`, `target` and `target_part`")
        atoms = [self._atom(owner, sound) for sound in sequence]
        rules = owner.phonotactics
        with model_errors():
            if kind is ConstraintMode.MATCH:
                if len(atoms) != 1:
                    raise Invalid("A \"match\" constraint takes one sound in `sequence`")
                constraint = rules.add_match_constraint(atoms[0], where, self._atom(owner, target) if target is not None else None,
                                                        target_where, shared, which, across_boundaries)
            elif kind is ConstraintMode.LIMIT:
                choices = [[self._atom(owner, sound) for sound in choice] for choice in allowed or []]
                constraint = rules.add_limit_constraint(atoms, choices, where, which, across_boundaries)
            else:
                constraint = rules.add_constraint(atoms, where, which, across_boundaries, kind)
        return {"language": owner.name, **constraint_shape(constraint)}

    @mutation
    def set_constraint(self, language: Ref, constraint: int, enabled: bool) -> dict:
        """Switch a Phonotactic Constraint on or off. A switched-off one stays in the list, but nothing follows it.

        :param language: The Language's name or ID.
        :param constraint: The constraint's ID, from `phonotactics`.
        :param enabled: Whether it's on.
        """
        owner = self._language(language)
        found = self._constraint(owner, constraint)
        found.enabled = enabled
        return {"language": owner.name, **constraint_shape(found)}

    @mutation
    def remove_constraint(self, language: Ref, constraint: int) -> dict:
        """Remove a Phonotactic Constraint.

        :param language: The Language's name or ID.
        :param constraint: The constraint's ID, from `phonotactics`.
        """
        owner = self._language(language)
        found = self._constraint(owner, constraint)
        owner.phonotactics.remove_constraint(found)
        return {"removed": str(found), "language": owner.name}

    def _structure(self, language: Language, notation: str) -> SyllableStructure:
        structures = language.phonotactics.syllable_structures
        structure = next((s for s in structures if s.notation == notation.strip()), None)
        if structure is None:
            raise NotFound(f"{language.name} has no Syllable Structure {notation}. It has: {candidates(structures, lambda s: s.notation)}")
        return structure

    def _change_structure(self, structure: SyllableStructure, long_positions: list[int] | None, frequency: float | None):
        if long_positions is not None:
            structure.long_positions = long_positions
        if frequency is not None:
            structure.frequency = frequency

    def _constraint(self, language: Language, id: int) -> PhonotacticConstraint:
        return resolve("Phonotactic Constraint", language.phonotactics.constraints, id, name=str, where=f" in {language.name}")

    def _atom(self, language: Language, sound: str) -> ConstraintAtom:
        # A Class by its label or name, or else a Phoneme, like a context takes them.
        side = self._side(language, sound)
        if isinstance(side, PhonemeClass):
            return ConstraintAtom(side.label or side.name, True)
        # The model says so if it isn't in the Language.
        phoneme = language.inventory.get(sound.strip())
        return ConstraintAtom(phoneme.symbol if phoneme is not None else sound.strip(), False)

    @mutation
    def add_allophone_rule(self, language: Ref, phoneme: str, allophone: str, before: str | None = None, after: str | None = None) -> dict:
        """Say a Phoneme is pronounced as an Allophone in a context, like /t/ → [ɾ] / Vowel _ Vowel.

        :param language: The Language's name or ID.
        :param phoneme: The Phoneme's IPA symbol.
        :param allophone: How it's pronounced there, in IPA.
        :param before: What comes before it: a Phoneme, a Phoneme Class's name or label, or "#" for the start of the word. Leave it out for anything.
        :param after: What comes after it, the same way. "#" is the end of the word.
        """
        target = self._language(language)
        with model_errors():
            rule = target.add_allophone_rule(phoneme.strip(), allophone.strip(), self._side(target, before), self._side(target, after))
        return allophone_rule_shape(rule) | {"language": target.name}

    @mutation
    def remove_allophone_rule(self, language: Ref, rule: int) -> dict:
        """Remove an Allophone rule.

        :param language: The Language's name or ID.
        :param rule: The rule's ID, from the Language's `allophone_rules`.
        """
        target = self._language(language)
        found = next((r for r in target.allophone_rules if r.id == rule), None)
        if found is None:
            raise NotFound(f"{target.name} has no Allophone rule {rule}. Its rules are: "
                           f"{candidates(target.allophone_rules, lambda r: f'{r.id} ({r.phoneme} > {r.allophone})')}")
        target.remove_allophone_rule(found)
        return {"removed": rule, "language": target.name}

    # Helpers.

    def _new_language_name(self, name: str, renaming: Language | None = None) -> str:
        name = name.strip()
        if not name:
            raise Invalid("A Language needs a name")
        if any(language.name == name and language is not renaming for language in self._project.languages):
            raise Invalid(f"There's already a Language named {name}. Languages are named by name, so each needs its own")
        return name

    def _class(self, language: Language, name: str) -> PhonemeClass:
        classes = language.classes
        by_label = [c for c in classes if c.label and c.label == name.strip()]
        if by_label and not any(c.name == name.strip() for c in classes):
            return by_label[0]
        return resolve("Phoneme Class", classes, name, where=f" in {language.name}")

    def _check_in_inventory(self, language: Language, symbols: list[str]):
        missing = [symbol for symbol in symbols if symbol not in language.inventory]
        if missing:
            raise Invalid(f"{', '.join(missing)} {'is' if len(missing) == 1 else 'are'} not in {language.name}'s Phoneme Inventory, "
                          f"which has: {candidates(language.inventory.symbols, str)}")
