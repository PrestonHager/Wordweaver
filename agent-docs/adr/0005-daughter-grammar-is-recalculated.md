# Daughter Grammar is recalculated too

This extends ADR 0001 from a daughter's Entries to its Grammar.
A daughter's inherited Grammar (its Parts of Speech, Grammatical Categories and Values, Inflection Classes and rules, Word Order, and Morphological Type) is computed from its parent's by running the Language Changes on the Descent link, the same way its inherited Entries are.
We picked this because Grammatical and Syntactic Changes can only work if the Grammar flows down a link: a Value a Change adds, or a Word Order it shifts, has to come out of Recalculation, and an edit to the parent's Grammar has to reach its daughters.
Until now a daughter got a one-time copy of its parent's Grammar outline, which surprised anyone who had read ADR 0001.

## Considered Options

- **Keep the one-time copy**: simpler, but Grammatical Changes would have nothing to change, and every edit to a parent's Grammar would have to be redone by hand in each daughter.
- **Match records by name each time**: no new data in the file, but renaming a Value in either Language would break the match, and the daughter's records couldn't keep their IDs.

## Consequences

- Each inherited Grammar record remembers where it came from (its link, and the parent's record or the Change that made it), so it keeps its ID across Recalculations, like an inherited Entry.
- The Change pass carries a whole Language state, every Entry and the Grammar, so later kinds of Change can alter either.
- Hand edits to inherited Grammar are kept as Grammar Exceptions, which work like Exceptions on Entries, and a removed record stays removed.
- A Language has one Grammar, so only a daughter's first link carries it. Entries from other parents match its Parts of Speech and Inflection Classes by name.
- Derivation rules stay each Language's own, and Irregular Forms still come from evolving Paradigms (ADR 0002).
- Daughters from older files, and Languages that get their first parent later, fit the carried Grammar in around what they have the first time: records with the same names are taken over, differences become Grammar Exceptions, and a parent rule for cells the daughter already fills is left out, so nothing changes until the user edits it.
