# wwapi/_lexicon.py

"""The Lexicon: finding, adding, editing and borrowing Entries, settling Competing Forms, and following Etymons up and down the family."""

from descent_exception import EntryContent
from lexicon import Entry, EtymonKind, Form, SearchField, check_form
from wordweaver_project import Language
from wwapi._base import Base, model_errors, mutation, operation
from wwapi.errors import Ambiguous, Invalid, NotFound
from wwapi.resolve import Ref, as_id, candidates
from wwapi.shapes import entry_shape

class LexiconMixin(Base):
    @operation()
    def entries(self, language: Ref, search: str | None = None, gloss: str | None = None) -> list[dict]:
        """A Language's Entries, in Lexicon order, or the ones that match.

        :param language: The Language's name or ID.
        :param search: Text to find in a Form, a Gloss, or a Definition's description. Best matches come first.
        :param gloss: Only the Entries with exactly this Gloss in a Definition, ignoring case.
        """
        target = self._language(language)
        found: list[Entry] = list(target.lexicon)
        if search is not None and search.strip():
            ranked: list[Entry] = []
            for field in (SearchField.GLOSS, SearchField.FORM, SearchField.DESCRIPTION):
                ranked += [entry for entry in target.lexicon.search(search, field) if entry not in ranked]
            found = ranked
        if gloss is not None:
            found = [entry for entry in found if _has_gloss(entry, gloss)]
        return [entry_shape(self._project, target, entry) for entry in found]

    @operation()
    def entry(self, language: Ref, entry: Ref) -> dict:
        """One Entry, with its Definitions, Etymons and Competing Forms.

        :param language: The Language's name or ID.
        :param entry: The Entry's ID, or a Gloss that only one of the Language's Entries has.
        """
        target = self._language(language)
        return entry_shape(self._project, target, self._entry(target, entry))

    @mutation
    def add_entry(self, language: Ref, form: str, glosses: list[str], description: str = "") -> dict:
        """Add an Entry to a Language's Lexicon, with one Definition.

        :param language: The Language's name or ID.
        :param form: How it's said, in IPA. It's split into the Language's Phonemes, and every sound has to be in its Phoneme Inventory.
            An empty Form makes an unfinished Entry.
        :param glosses: The Definition's Glosses, like ["dog", "hound"]. It needs at least one.
        :param description: A longer description for the Definition.
        """
        target = self._language(language)
        parsed = self._form(target, form)
        with model_errors():
            entry = target.lexicon.add(parsed, glosses, description=description.strip())
        return entry_shape(self._project, target, entry)

    @mutation
    def set_entry(self, language: Ref, entry: Ref, form: str | None = None, glosses: list[str] | None = None,
                  description: str | None = None) -> dict:
        """Edit an Entry's Form, or its first Definition's Glosses or description. Leave out what shouldn't change.

        Editing an inherited Entry keeps the edit as its Exception, like the app does, so Recalculating doesn't undo it.

        :param language: The Language's name or ID.
        :param entry: The Entry's ID, or a Gloss only it has.
        :param form: Its new Form, in IPA, checked against the Phoneme Inventory.
        :param glosses: The first Definition's new Glosses.
        :param description: The first Definition's new description.
        """
        target = self._language(language)
        found = self._entry(target, entry)
        parsed = self._form(target, form) if form is not None else None
        before = EntryContent.of(found)
        with model_errors():
            if parsed is not None or glosses is not None:
                target.lexicon.edit(found, form=parsed, glosses=glosses)
            if description is not None:
                target.lexicon.edit_definition(found, found.definitions[0], description=description.strip())
            self._project.descents.keep_edits(found, before)
        return entry_shape(self._project, target, found)

    @mutation
    def remove_entry(self, language: Ref, entry: Ref) -> dict:
        """Remove a hand-made Entry. Inherited Entries can't be removed, since Recalculating brings them back: change the parent instead.

        :param language: The Language's name or ID.
        :param entry: The Entry's ID, or a Gloss only it has.
        """
        target = self._language(language)
        found = self._entry(target, entry)
        if found.is_inherited:
            raise Invalid(f"/{found.form}/ is inherited, so Recalculating would bring it back. Change or remove the parent's Entry, "
                          "or unlink the daughter, instead")
        shape = entry_shape(self._project, target, found)
        with model_errors():
            target.lexicon.remove(found)
        return {"removed": shape}

    @mutation
    def borrow(self, language: Ref, entry: Ref, borrower: Ref, follow_source: bool = False) -> dict:
        """Borrow an Entry into another Language as a Loanword, with its Form adapted to the borrower's Phonotactics.

        :param language: The name or ID of the Language the Entry is in.
        :param entry: The Entry's ID, or a Gloss only it has.
        :param borrower: The name or ID of the Language that borrows it.
        :param follow_source: Update the Loanword from its source each time the borrower is Recalculated.
        """
        source = self._language(language)
        found = self._entry(source, entry)
        target = self._language(borrower)
        with model_errors():
            loanword = self._project.borrow(found, target, follows_source=follow_source)
        return entry_shape(self._project, target, loanword)

    @mutation
    def pick_competing(self, language: Ref, entry: Ref, parent: Ref) -> dict:
        """Settle an Entry's Competing Forms by picking the Form one parent gives it. The pick is kept as its Exception.

        :param language: The daughter's name or ID.
        :param entry: The Entry's ID, or a Gloss only it has.
        :param parent: The name or ID of the parent whose Form to keep.
        """
        target = self._language(language)
        found = self._entry(target, entry)
        parent_language = self._language(parent)
        descents = self._project.descents
        competing = descents.competing_forms(found)
        if len(competing) < 2:
            raise Invalid(f"/{found.form}/ in {target.name} has no Competing Forms to pick from")
        pick = next((c for c in competing if descents.parent_of(c.descent) is parent_language), None)
        if pick is None:
            raise NotFound(f"{parent_language.name} doesn't give /{found.form}/ a Form. Its parents' Forms are: "
                           f"{candidates(competing, lambda c: f'{descents.parent_of(c.descent).name} /{c.form}/')}")
        with model_errors():
            descents.pick_form(found, pick.form)
        return entry_shape(self._project, target, found)

    @operation()
    def descendants(self, language: Ref, entry: Ref) -> list[dict]:
        """The Entries that come from an Entry, in every Language below it, by following Etymons: inherited ones and borrowings.

        Each has its Language, ID, Form and Glosses, the kind of Etymon that brought it, the Language it came from, and how many steps down it is.

        :param language: The Language's name or ID.
        :param entry: The Entry's ID, or a Gloss only it has.
        """
        target = self._language(language)
        start = self._entry(target, entry)
        found: list[dict] = []
        seen = {start.id}
        frontier: list[tuple[Language, Entry, int]] = [(target, start, 0)]
        while frontier:
            earlier_language, earlier, depth = frontier.pop(0)
            for later_language in self._project.languages:
                for later in later_language.lexicon:
                    etymon = next((e for e in later.etymons if e.earlier_entry_id == earlier.id), None)
                    if etymon is None or later.id in seen:
                        continue
                    seen.add(later.id)
                    found.append({"language": later_language.name, "entry_id": later.id, "form": str(later.form), "glosses": list(later.glosses),
                                  "kind": _etymon_kind(etymon.kind), "from_language": earlier_language.name, "from_entry_id": earlier.id,
                                  "depth": depth + 1})
                    frontier.append((later_language, later, depth + 1))
        return found

    @operation()
    def ancestry(self, language: Ref, entry: Ref) -> list[dict]:
        """An Entry's Etymon chain back to a root: the Entry, then the Entry it came from, and so on.

        Each step after the first says what kind of Etymon led to it from the step before. An Entry with several Etymons, like a Calque
        or a word a creole got from two parents, is followed through its first one.

        :param language: The Language's name or ID.
        :param entry: The Entry's ID, or a Gloss only it has.
        """
        target = self._language(language)
        current = self._entry(target, entry)
        chain = [_step(target, current, None)]
        seen = {current.id}
        while current.etymons:
            etymon = current.etymons[0]
            found = self._project.descents.earlier_entry(etymon)
            if found is None or found[1].id in seen:
                break
            earlier_language, current = found
            seen.add(current.id)
            chain.append(_step(earlier_language, current, _etymon_kind(etymon.kind)))
        return chain

    # Helpers.

    def _entry(self, language: Language, ref: Ref) -> Entry:
        """An Entry by its ID, or by a Gloss only it has in the Language's Lexicon."""
        describe = lambda e: f"{e.id} /{e.form}/ '{', '.join(e.glosses)}'"
        wanted = as_id(ref)
        if wanted is not None:
            entry = language.lexicon.get(wanted)
            if entry is None:
                raise NotFound(f"{language.name} has no Entry with ID {wanted}")
            return entry
        assert isinstance(ref, str)
        found = [entry for entry in language.lexicon if _has_gloss(entry, ref)]
        if len(found) == 1:
            return found[0]
        if not found:
            glosses = sorted({gloss for entry in language.lexicon for definition in entry.definitions for gloss in definition.glosses})
            raise NotFound(f"No Entry in {language.name} has the Gloss {ref!r}. Its Glosses are: {candidates(glosses, str)}")
        raise Ambiguous(f"{len(found)} Entries in {language.name} have the Gloss {ref!r}, so name one by ID: {candidates(found, describe)}")

    def _form(self, language: Language, text: str) -> Form:
        """IPA text as a Form of the Language's Phonemes. Every sound has to be in its Phoneme Inventory."""
        symbols = language.inventory.symbols
        form = Form.parse(text, symbols)
        check = check_form(form, symbols)
        if check.invalid:
            raise Invalid(f"/{text}/ has {', '.join(check.invalid)}, which {'isn' if len(check.invalid) == 1 else 'aren'}'t IPA")
        if check.unknown:
            raise Invalid(f"/{text}/ has {', '.join(check.unknown)}, which {language.name}'s Phoneme Inventory doesn't have. "
                          f"Add {'it' if len(check.unknown) == 1 else 'them'} with add_phoneme first. It has: {candidates(symbols, str)}")
        return form

def _has_gloss(entry: Entry, gloss: str) -> bool:
    wanted = gloss.strip().casefold()
    return any(g.casefold() == wanted for definition in entry.definitions for g in definition.glosses)

def _etymon_kind(kind: EtymonKind) -> str:
    return kind.name.lower()

def _step(language: Language, entry: Entry, kind: str | None) -> dict:
    return {"language": language.name, "entry_id": entry.id, "form": str(entry.form), "glosses": list(entry.glosses), "kind": kind}
