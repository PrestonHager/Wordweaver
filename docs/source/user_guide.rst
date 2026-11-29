.. _User Guide:

User Guide
==========

This section is work in progress. Changes are expected and current documentation is not stable.
If you would like to help us improve this documentation, see the `Contributing <contributing>`_ section for more.

Language families
-----------------

Languages in a Project can be linked by Descent, so a daughter Language evolves from a parent.
A Language can have any number of parents and daughters, like a creole with two parents.

- On the Overview, each Language card has a **Daughter** button, which adds a new Language that descends from it.
  The new Language starts with a copy of its parent's Phoneme Inventory, and an empty Lexicon.
  It also gets a copy of its parent's Parts of Speech, Inflection Classes, Grammatical Categories and Values, but not its Inflection rules,
  since those attach Affixes the daughter only gets when you Recalculate.
  After that, the two Grammars are separate, so you can change either one.
- The **Parent** button links a Language to another parent.
  Only Languages that wouldn't make a loop, like a Language descending from its own daughter, are offered.
- A daughter's card says which Languages it descends from, and has a **Recalculate** button and a **Changes** button.

Recalculating a daughter fills its Lexicon with inherited Entries, one for each Entry in its parents, with the same Definitions.
Their Forms are the parent's Forms after the Sound Changes on the link run on them (see below).
It only happens when you press Recalculate, so editing a parent never changes a daughter behind your back.
Recalculating again updates the inherited Entries from their parents, adds new ones, and removes the ones whose parent Entry is gone.
Words you add to the daughter yourself are left alone.
For now, hand edits to an inherited Entry are overwritten the next time you Recalculate.

An inherited Entry is a Root, an Affix, or a word, like the parent Entry.
It gets the Part of Speech and Inflection Class with the same names in the daughter's Grammar, or none if the daughter doesn't have one by that name.
An infix keeps its Infix Position, using the daughter's Phoneme Class with the same name.
A circumfix keeps its split if its two parts, changed on their own, still make up its new Form. Otherwise, split it again by hand.

Each inherited Entry lists its Etymon, the parent Entry it came from, under the Lexicon list and in the Entry editor, like *Inherited from Proto-Test: /kata/ 'dog'*.

Sound Changes
~~~~~~~~~~~~~

The **Changes** button on a daughter's card lists the Sound Changes on the link from each of its parents.
Write each one in the usual notation, ``target > replacement / before_after``:

- ``p > b / V_V``: /p/ becomes /b/ between vowels.
- ``k > tʃ / _i``: /k/ becomes /tʃ/ before /i/.
- ``e > ∅ / _#``: /e/ is dropped at the end of a word.
- ``∅ > e / #_s``: /e/ is added before /s/ at the start of a word.
- ``mp > m``: /mp/ becomes /m/ everywhere.

The parts are:

- The sounds that change, before the ``>``. They can be several sounds, and Phoneme Classes count, like ``VC``.
- What they become, after the ``>``. Write ``∅`` (or ``0``) to drop them.
- The context, after the ``/``, which is optional. ``_`` is where the changing sounds go.
  Each side of the ``_`` can be one sound, one Phoneme Class, ``#`` for the edge of a word, or nothing.

Phoneme Classes are the parent's, written by their label, like ``V`` or ``C``, or by their name, like ``Vowel``.
Write a name with spaces in square brackets, like ``[Front vowel]``.
A sound an earlier Change made still counts as a vowel or a stop for the default Classes, even if the parent doesn't have it.
A Change whose Phoneme Class you remove from the parent stops counting and is dropped.

If the notation can't be read, the dialog says what's wrong as you type.
Each Change can also have a technical name, like *Lenition*, and a plain description, like *a sound softens between vowels*.

Changes run from top to bottom, each one on what the ones before it made, so their order matters.
One Change can feed another, by making the sounds it needs, or bleed it, by taking them away.
For example, with ``a > e`` and then ``k > s / _e``, /ka/ becomes /se/. In the other order, it becomes /ke/.
Each Change changes every place it matches at once, so it can't feed itself.

Editing the Changes doesn't change the daughter until you Recalculate it.

Irregular Forms from history
~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Recalculating runs the Changes on every cell of each parent Entry's Paradigm, not just its Form.
Each evolved cell is compared with what the daughter's own Inflection rules make,
and the cells that differ are kept as Irregular Forms, so irregular words come out of history the way they do in real languages.

For example, say Proto-Test marks the plural with *-i*, so *fot* "foot" has the plural *foti*.
The daughter has i-umlaut, ``o > ø`` before a sound that came from *t* before *i*, and then loses final *i*.
The singular stays *fot*, but the plural becomes *føt*.
The daughter's own plural rule attaches its inherited plural suffix, which is now empty, so it makes *fot*.
The two don't match, so *føt* is kept as an Irregular Form, like English *foot* and *feet*.
A word like *kat*, *kati* has no *o* to change, so its plural comes out *kat*, just what the rules make, and nothing is stored.

- Cells are matched by the names of their Categories and Values, so renaming one in the daughter's Grammar loses the match.
- The status bar says how many Irregular Forms were added, changed, and removed.
- In the Paradigm table, hover over an irregular cell to see whether it's *from Recalculating* or *made by hand*, and what it replaces.
- Recalculating again replaces the Irregular Forms it made before. Ones you made yourself, and Suppletion, are never touched.
  Editing one that came from Recalculating makes it yours, so it's kept from then on.
- Until you give the daughter its own Inflection rules, it has nothing to inflect with, so every inflected cell is kept as an Irregular Form.
  Add the rules, using the inherited Affixes, then Recalculate, and only the real irregulars are left.
- A cell that evolves into nothing is left regular.
