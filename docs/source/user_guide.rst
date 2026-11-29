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

Changes can also look at syllables and Suprasegmentals, written in braces:

- ``k > x / {Coda}``: /k/ becomes /x/ at the end of a syllable, but not at the start of one.
- ``V > ə / {unstressed}``: vowels in unstressed syllables reduce to /ə/.
- ``p > f / V_V {Onset}``: braces after the context are for the sounds that change.
- ``V > {long} / _s{Coda}``: braces right after a side of the context are for that side, so this lengthens a vowel before an /s/ that ends its syllable.
  Follow it with ``s > ∅ / {Coda}`` for compensatory lengthening.
- ``V > {tone ˩} / _b``: braces after the ``>`` are what the sounds get. With no sounds before them, the sounds stay as they are,
  so this gives a vowel before /b/ a low tone. Follow it with ``b > p`` for tonogenesis.
- ``a > e {long}``: /a/ becomes a long /eː/.

In the braces you can write a syllable position, ``Onset``, ``Nucleus``, or ``Coda``,
and Suprasegmentals: ``stressed`` or ``unstressed``, ``long`` or ``short``, ``tone ˥`` (any tone, written like ``˥``, ``55``, or ``high``),
``not tone ˥``, and ``toneless``. Put several in one pair of braces with commas, like ``{Coda, unstressed}``.
After the ``>``, ``stressed`` moves the word's Stress onto the syllable, ``unstressed`` takes a written ``ˈ`` off it,
and ``tone ˥`` or ``toneless`` gives the syllable a tone or takes it away.

To find syllables, Forms are split with the parent's Syllable Structures, the same way the Phonotactics check splits them.
Stress is where a ``ˈ`` in the Form puts it, or else where the parent's stress rule puts it.
With free stress and no ``ˈ``, the Stress can't be known, so neither ``stressed`` nor ``unstressed`` matches.
A tone is a tone letter after the syllable, like *pak˥*, or a tone mark on its vowel, like *pák*.
Stress and tone marks aren't sounds, so other Changes step over them, and a vowel keeps its tone mark when it changes.
Length is part of the sound, so ``long`` and ``short`` work without syllables.

If a Change needs syllables and a Form can't be split into them, the Change skips that Form and Recalculate lists it,
so you can fix the Form or the Syllable Structures.

If the notation can't be read, the dialog says what's wrong as you type.
Each Change can also have a technical name, like *Lenition*, and a plain description, like *a sound softens between vowels*.

Changes run from top to bottom, each one on what the ones before it made, so their order matters.
One Change can feed another, by making the sounds it needs, or bleed it, by taking them away.
For example, with ``a > e`` and then ``k > s / _e``, /ka/ becomes /se/. In the other order, it becomes /ke/.
Each Change changes every place it matches at once, so it can't feed itself.

Editing the Changes doesn't change the daughter until you Recalculate it.
