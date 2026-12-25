# wwapi/shapes.py

"""The plain data every API operation returns: dicts and lists that JSON can write, never model objects.

Each function here turns one model record into its shape. The shapes are listed in the API's ADR (0011) and the user docs.
"""

from typing import TYPE_CHECKING

from wwapi.resolve import enum_name

if TYPE_CHECKING:
    from descent import Descents
    from wordweaver_project import Language, Project

def stress_of(language: "Language") -> str | None:
    """Where Stress goes, like "penultimate", or None when the Language doesn't use Stress."""
    if not language.suprasegmentals.stress:
        return None
    return enum_name(language.phonotactics.stress_rule)

def descriptor_list(descriptors) -> list[dict]:
    """A Language's or Script's Descriptors as the API gives them back, in their order."""
    return [{"name": d.name, "value": d.value} for d in descriptors]

def language_shape(project: "Project", language: "Language") -> dict:
    """A Language: its settings, Phonemes, family and how many Entries it has."""
    descents = project.descents
    return {
        "id": language.id,
        "name": language.name,
        "kind": enum_name(language.kind),
        "description": language.description,
        "descriptors": descriptor_list(language.descriptors),
        "parents": [parent.name for parent in descents.parents(language)],
        "daughters": [daughter.name for daughter in descents.daughters(language)],
        "out_of_date": descents.is_out_of_date(language),
        "phonemes": list(language.inventory.symbols),
        "classes": [class_shape(phoneme_class) for phoneme_class in language.classes],
        "stress": stress_of(language),
        "length": language.suprasegmentals.length,
        "syllable_structures": [structure.notation for structure in language.phonotactics.syllable_structures],
        "allophone_rules": [allophone_rule_shape(rule) for rule in language.allophone_rules],
        "entries": len(language.lexicon),
        "orthographies": [orthography.name for orthography in language.orthographies],
    }

def class_shape(phoneme_class) -> dict:
    """A Phoneme Class: its name, the label notation uses for it, and its Phonemes."""
    return {"name": phoneme_class.name, "label": phoneme_class.label, "phonemes": list(phoneme_class.symbols)}

def syllable_structure_shape(structure) -> dict:
    """A Syllable Structure: its notation, which positions can be long (from 0), and how common it is in generated Forms (None counts as 1)."""
    return {"notation": structure.notation, "long_positions": sorted(structure.long_positions), "frequency": structure.frequency,
            "problem": structure.problem}

def constraint_shape(constraint) -> dict:
    """A Phonotactic Constraint: what it says in words, then its parts, named like `add_constraint` takes them."""
    from phonotactics import ConstraintMode
    shape = {
        "id": constraint.id,
        "text": str(constraint),
        "enabled": constraint.enabled,
        "mode": enum_name(constraint.mode),
        "sequence": [atom.value for atom in constraint.atoms],
        "part": enum_name(constraint.part) if constraint.part is not None else None,
        "position": enum_name(constraint.position),
        "across_boundaries": constraint.across_boundaries,
    }
    if constraint.mode is ConstraintMode.LIMIT:
        shape["allowed"] = [[atom.value for atom in choice] for choice in constraint.allowed]
    if constraint.mode is ConstraintMode.MATCH:
        shape["feature"] = enum_name(constraint.feature)
        shape["target"] = constraint.target.value if constraint.target is not None else None
        shape["target_part"] = enum_name(constraint.target_part) if constraint.target_part is not None else None
    return shape

def phonotactics_shape(language: "Language") -> dict:
    """A Language's Phonotactics: its Syllable Structures and Phonotactic Constraints, and whether it uses Stress and Length."""
    rules = language.phonotactics
    return {
        "language": language.name,
        "stress": stress_of(language),
        "length": rules.uses_length,
        "syllable_structures": [syllable_structure_shape(structure) for structure in rules.syllable_structures],
        "constraints": [constraint_shape(constraint) for constraint in rules.constraints],
    }

def side_text(side) -> str | None:
    """One side of a context as notation: a Phoneme's symbol, a Phoneme Class's name, "#" for a word boundary, or None for anything."""
    from phoneme_classes import PhonemeClass
    from sound_context import WordBoundary
    if side is None:
        return None
    if isinstance(side, WordBoundary):
        return "#"
    if isinstance(side, PhonemeClass):
        return side.name
    return str(side)

def allophone_rule_shape(rule) -> dict:
    """An Allophone rule: the Phoneme, the Allophone it's pronounced as, and the context on each side."""
    return {"id": rule.id, "phoneme": str(rule.phoneme), "allophone": rule.allophone,
            "before": side_text(rule.context.before), "after": side_text(rule.context.after)}

def out_of_date_names(project: "Project") -> list[str]:
    """The names of the Languages that should be Recalculated, in Project order."""
    descents: "Descents" = project.descents
    return [language.name for language in project.languages if descents.is_out_of_date(language)]

def change_shape(change, index: int) -> dict:
    """A Language Change: where it is in its link's order, its kind, its notation (if its kind has one), name, description, and whether it's on."""
    notation = getattr(change, "notation", None)
    return {
        "index": index,
        "id": change.id,
        "kind": enum_name(change.kind),
        "notation": notation if isinstance(notation, str) else None,
        "name": change.name,
        "description": change.description,
        "on": change.enabled,
    }

def link_shape(project: "Project", descent) -> dict:
    """A Descent link: its parent and daughter, its Changes in order, and its Intermediate Stages."""
    descents = project.descents
    return {
        "id": descent.id,
        "parent": descents.parent_of(descent).name,
        "daughter": descents.daughter_of(descent).name,
        "out_of_date": descents.is_link_out_of_date(descent),
        "changes": [change_shape(change, index) for index, change in enumerate(descents.changes(descent))],
        "stages": [{"id": stage.id, "name": stage.name, "position": stage.position} for stage in descents.stages(descent)],
    }

def entry_shape(project: "Project", language: "Language", entry) -> dict:
    """An Entry: its Form, Glosses and Definitions, its Etymons, and its Competing Forms if its parents give it different ones."""
    descents = project.descents
    etymons = []
    for etymon in entry.etymons:
        earlier = descents.earlier_entry(etymon)
        etymons.append({
            "kind": etymon.kind.name.lower(),
            "language": earlier[0].name if earlier is not None else None,
            "entry_id": etymon.earlier_entry_id,
            "form": str(earlier[1].form) if earlier is not None else None,
            "follows_source": etymon.follows_source,
        })
    competing = descents.competing_forms(entry) if entry.is_inherited else []
    return {
        "id": entry.id,
        "language": language.name,
        "form": str(entry.form),
        "glosses": list(entry.glosses),
        "definitions": [{"glosses": list(d.glosses), "terms": list(d.terms), "description": d.description} for d in entry.definitions],
        "etymons": etymons,
        "inherited": entry.is_inherited,
        "exception": descents.exception_of(entry) is not None,
        "competing": [{"parent": descents.parent_of(c.descent).name, "form": str(c.form)} for c in competing] if len(competing) > 1 else [],
        "unpicked": descents.is_unpicked(entry) if entry.is_inherited else False,
    }
