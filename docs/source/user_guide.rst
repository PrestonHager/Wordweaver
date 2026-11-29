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
  The new Language starts with a copy of its parent's Phoneme Inventory and an empty Lexicon.
- The **Parent** button links a Language to another parent.
  Only Languages that wouldn't make a loop, like a Language descending from its own daughter, are offered.
- A daughter's card says which Languages it descends from, and has a **Recalculate** button and a **Changes** button.

Recalculating a daughter fills its Lexicon with inherited Entries, one for each Entry in its parents, with the same Definitions.
Their Forms are the parent's Forms after the Sound Changes on the link run on them (see below).
It only happens when you press Recalculate, so editing a parent never changes a daughter behind your back.
Recalculating again updates the inherited Entries from their parents, adds new ones, and removes the ones whose parent Entry is gone.
Words you add to the daughter yourself are left alone.
For now, hand edits to an inherited Entry are overwritten the next time you Recalculate.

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

Previewing and tracing
~~~~~~~~~~~~~~~~~~~~~~

Before you keep a Change, press **Preview** to see what it would do.
It lists every Entry whose Form would come out differently in the daughter, with its Form *before* (from the other Changes) and *after* (with this one too).
The after Forms are what Recalculating then gives the daughter.
With a Change picked in the list, Preview shows what it does where it is, including any edit you've typed into the form, even if it's turned off.
With nothing picked, it shows what the notation would do as a new Change on the end.
A Change that a later one undoes, like ``u > o`` followed by ``o > u / _#``, only shows the Entries where its effect lasts.

Press **Trace** to follow one Entry along the link.
Pick a parent Entry at the top, and it shows its Form to start with, then its Form after each Change that's turned on, from top to bottom.
Changes that didn't touch it are greyed out, and the last Form is what Recalculating gives the daughter.

Neither one saves anything or changes the daughter.
