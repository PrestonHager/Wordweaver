# wwapi/_changes.py

"""Language Changes on Descent links: editing them, previewing and tracing what they do, and Recalculating daughters (ADR 0001)."""

from descent import Descent, PreviewRow, RecalculationReport
from language_change import LanguageChange
from sound_change import SoundChange
from wordweaver_project import Language
from wwapi._base import Base, model_errors, mutation, operation
from wwapi.errors import Invalid, NotFound
from wwapi.resolve import Ref, candidates
from wwapi.shapes import change_shape, link_shape

class ChangesMixin(Base):
    @operation()
    def links(self, daughter: Ref | None = None) -> list[dict]:
        """Every Descent link, or the ones into one daughter, each with its Changes in order and its Intermediate Stages.

        :param daughter: Only the links into this Language, by name or ID.
        """
        descents = self._project.descents
        found = list(descents) if daughter is None else descents.links_into(self._language(daughter))
        return [link_shape(self._project, descent) for descent in found]

    @operation()
    def get_link(self, parent: Ref, daughter: Ref) -> dict:
        """One Descent link, with its Changes in order and its Intermediate Stages.

        :param parent: The parent's name or ID.
        :param daughter: The daughter's name or ID.
        """
        return link_shape(self._project, self._descent(parent, daughter))

    @operation()
    def changes(self, parent: Ref, daughter: Ref) -> list[dict]:
        """The Language Changes on a link, in the order they run.

        :param parent: The parent's name or ID.
        :param daughter: The daughter's name or ID.
        """
        descent = self._descent(parent, daughter)
        return [change_shape(change, index) for index, change in enumerate(self._project.descents.changes(descent))]

    @mutation
    def add_sound_change(self, parent: Ref, daughter: Ref, notation: str, name: str = "", description: str = "",
                         index: int | None = None) -> dict:
        """Add a Sound Change to a link. The daughter only changes when it's Recalculated.

        :param parent: The parent's name or ID.
        :param daughter: The daughter's name or ID.
        :param notation: The change, like "p > b / V_V": what changes, what it becomes, and where. Phoneme Classes go by their labels.
        :param name: A technical name, like "Lenition".
        :param description: A plain description, like "p voices between vowels".
        :param index: Where it goes in the link's order, counting from 0. By default, on the end.
        """
        descent = self._descent(parent, daughter)
        descents = self._project.descents
        with model_errors():
            change = descents.add_sound_change(descent, notation, name.strip(), description.strip(), index)
        return change_shape(change, descents.changes(descent).index(change))

    @mutation
    def set_change(self, parent: Ref, daughter: Ref, index: int, notation: str | None = None, name: str | None = None,
                   description: str | None = None, on: bool | None = None) -> dict:
        """Edit a Change on a link. Leave out what shouldn't change.

        :param parent: The parent's name or ID.
        :param daughter: The daughter's name or ID.
        :param index: The Change's place in the link's order, counting from 0.
        :param notation: New notation, for a Sound Change.
        :param name: A new technical name.
        :param description: A new plain description.
        :param on: Whether it runs. A Change that's off keeps its place, but Recalculation skips it.
        """
        descent = self._descent(parent, daughter)
        change = self._change(descent, index)
        descents = self._project.descents
        if notation is not None:
            if not isinstance(change, SoundChange):
                raise Invalid(f"Change {index} is a {change.kind.name.lower()} change, which has no Sound Change notation to rewrite")
            with model_errors():
                descents.set_notation(change, notation)
        if name is not None:
            change.name = name
        if description is not None:
            change.description = description
        if on is not None:
            change.enabled = on
        return change_shape(change, index)

    @mutation
    def move_change(self, parent: Ref, daughter: Ref, index: int, to: int) -> dict:
        """Move a Change to another place in its link's order.

        :param parent: The parent's name or ID.
        :param daughter: The daughter's name or ID.
        :param index: The Change's place now, counting from 0.
        :param to: Its new place. One past either end is moved to that end.
        """
        descent = self._descent(parent, daughter)
        change = self._change(descent, index)
        descents = self._project.descents
        descents.move_change(change, to)
        return link_shape(self._project, descent)

    @mutation
    def remove_change(self, parent: Ref, daughter: Ref, index: int) -> dict:
        """Take a Change off its link.

        :param parent: The parent's name or ID.
        :param daughter: The daughter's name or ID.
        :param index: The Change's place in the link's order, counting from 0.
        """
        descent = self._descent(parent, daughter)
        change = self._change(descent, index)
        removed = change_shape(change, index)
        self._project.descents.remove_change(change)
        return {"removed": removed, "link": link_shape(self._project, descent)}

    @mutation
    def add_stage(self, parent: Ref, daughter: Ref, name: str, position: int | None = None) -> dict:
        """Add a named Intermediate Stage partway along a link, like "Middle Proto-Sea".

        :param parent: The parent's name or ID.
        :param daughter: The daughter's name or ID.
        :param name: The Stage's name.
        :param position: How many of the link's Changes come before it. By default, all of them.
        """
        descent = self._descent(parent, daughter)
        with model_errors():
            stage = self._project.descents.add_stage(descent, name, position)
        return {"id": stage.id, "name": stage.name, "position": stage.position, "link": link_shape(self._project, descent)}

    @operation()
    def preview(self, parent: Ref, daughter: Ref, change: int | str, at: int | None = None) -> list[dict]:
        """What a Change does to the daughter, without changing anything: every parent Entry whose Form it changes, before and after.

        Each Form is what the whole link makes of the Entry, so `after` is what Recalculating gives the daughter.

        :param parent: The parent's name or ID.
        :param daughter: The daughter's name or ID.
        :param change: A Change on the link, by its index (digits count as an index), or the notation of a new Sound Change to try,
            like "s > h / _#".
        :param at: For new notation, where in the order to try it. By default, on the end.
        """
        descent = self._descent(parent, daughter)
        descents = self._project.descents
        if isinstance(change, str) and change.strip().isdigit():
            # From the CLI, or a client that sends every argument as a string. No notation is only digits.
            change = int(change.strip())
        with model_errors():
            if isinstance(change, int):
                rows = descents.preview_change(self._change(descent, change))
            else:
                rows = descents.preview_notation(descent, change, at)
        return [_row(row) for row in rows if row.form_changed or row.problem is not None]

    @operation()
    def trace(self, parent: Ref, daughter: Ref, entry: Ref) -> dict:
        """Step one of the parent's Entries through the link's Changes that are on, keeping its Form after each one.

        The end Form is what Recalculating gives the daughter's Entry, Exceptions included.

        :param parent: The parent's name or ID.
        :param daughter: The daughter's name or ID.
        :param entry: The parent's Entry, by ID or by a Gloss only it has.
        """
        descent = self._descent(parent, daughter)
        parent_language = self._language(parent)
        found = self._entry(parent_language, entry)
        trace = self._project.descents.trace(descent, found)
        changes = self._project.descents.changes(descent)
        steps = [{"index": changes.index(step.change), "change": _label(step.change), "form": str(step.after), "changed": step.changed,
                  "problem": step.problem} for step in trace.steps]
        exception = None
        if trace.exception is not None:
            exception = {"after_steps": trace.exception.index, "form": str(trace.exception.after),
                         "stage": trace.exception.stage.name if trace.exception.stage is not None else None}
        return {"entry_id": found.id, "gloss": found.glosses[0] if found.glosses else "", "start": str(trace.start), "steps": steps,
                "exception": exception, "end": str(trace.end), "problems": trace.problems}

    @mutation
    def recalculate(self, language: Ref | None = None) -> dict:
        """Recalculate daughters from their parents, so they're up to date. Nothing else ever changes a daughter's inherited Entries.

        With a Language, only that one. Without, every out-of-date Language, parents before daughters, so each one sees its
        parents' new Entries. Gives back what each Recalculation added, changed and removed, the Entries with Competing Forms
        still to pick, and the problems the Changes ran into.

        :param language: The Language to Recalculate, by name or ID. Leave it out for every out-of-date one.
        """
        project, descents = self._project, self._project.descents
        if language is not None:
            targets = [self._language(language)]
        else:
            # Whether a Language is out of date is checked as each one comes up, since Recalculating a parent can put its daughters out of date.
            targets = family_order(project.languages, descents)
        reports = []
        for target in targets:
            if language is None and not descents.is_out_of_date(target):
                continue
            with model_errors():
                report = project.recalculate(target)
            reports.append(_report(target, report))
        return {"languages": reports}

    @operation()
    def check(self, expectations: list[dict]) -> dict:
        """Check that Entries have the Forms you expect, like a test for a family's Regular Changes.

        Each expectation is {"language", "gloss", "form"}. Gives back the ones that don't match, with the Forms the Entries with
        that Gloss do have (none if no Entry has it). Recalculate first, since daughters only change then.

        :param expectations: The expected Forms, like [{"language": "Sea", "gloss": "dog", "form": "kada"}].
        """
        failures = []
        for expected in expectations:
            if not isinstance(expected, dict) or not {"language", "gloss", "form"} <= set(expected):
                raise Invalid(f"Each expectation needs a language, a gloss and a form, not {expected!r}")
            target = self._language(expected["language"])
            wanted = str(expected["form"]).replace(" ", "")
            gloss = str(expected["gloss"]).strip().casefold()
            actual = [str(entry.form) for entry in target.lexicon
                      if any(g.casefold() == gloss for definition in entry.definitions for g in definition.glosses)]
            if wanted not in actual:
                failures.append({"language": target.name, "gloss": expected["gloss"], "expected": expected["form"], "actual": actual})
        return {"checked": len(expectations), "passed": not failures, "failures": failures}

    # Helpers.

    def _change(self, descent: Descent, index: int) -> LanguageChange:
        changes = self._project.descents.changes(descent)
        if isinstance(index, bool) or not isinstance(index, int):
            raise Invalid(f"A Change is named by its index, a number, not {index!r}")
        if not 0 <= index < len(changes):
            listed = candidates(list(enumerate(changes)), lambda pair: f"{pair[0]}: {_label(pair[1])}")
            raise NotFound(f"The link has no Change {index}. Its Changes are: {listed}")
        return changes[index]

def _label(change: LanguageChange) -> str:
    notation = getattr(change, "notation", None)
    return notation if isinstance(notation, str) and notation else (change.name or change.kind.name.lower())

def _row(row: PreviewRow) -> dict:
    return {"entry_id": row.entry.id, "gloss": row.entry.glosses[0] if row.entry.glosses else "", "before": str(row.before),
            "after": str(row.after), "problem": row.problem}

def _entry_summary(entry) -> dict:
    return {"entry_id": entry.id, "form": str(entry.form), "glosses": list(entry.glosses)}

def _report(language: Language, report: RecalculationReport) -> dict:
    return {
        "language": language.name,
        "added": [_entry_summary(entry) for entry in report.added],
        "changed": [{"entry_id": entry.id, "gloss": entry.glosses[0] if entry.glosses else "",
                     "before": str(report.old_form(entry)) if report.old_form(entry) is not None else None, "after": str(entry.form)}
                    for entry in report.changed],
        "removed": [_entry_summary(entry) for entry in report.removed],
        "competing": [_entry_summary(entry) for entry in report.competing],
        "problems": [{"entry_id": problem.entry.id, "change": _label(problem.change), "message": problem.message} for problem in report.problems],
        "grammar_changed": bool(report.grammar_added or report.grammar_changed or report.grammar_removed or report.grammar_settings_changed),
    }

def family_order(languages: list[Language], descents) -> list[Language]:
    """The Languages with every parent before its daughters, keeping Project order where the family allows."""
    ordered: list[Language] = []
    placed: set[int] = set()
    remaining = list(languages)
    while remaining:
        ready = [language for language in remaining if all(parent.id in placed for parent in descents.parents(language))]
        if not ready:
            # Descents never makes a loop, but don't hang if a file somehow has one.
            ready = remaining[:1]
        for language in ready:
            ordered.append(language)
            placed.add(language.id)
            remaining.remove(language)
    return ordered
