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

Once one Language descends from another, the Overview also shows a **Family** graph under the cards.
It has a box for every Language in the Project, with its name and Language Kind, and an arrow from each parent to each daughter.
Parents are drawn above their daughters, and a Language with several parents, like a creole, appears once, below all of them.
The Language you're editing is highlighted, hovering over a box says which Languages it descends from, and clicking a box opens that Language's Lexicon.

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

You don't have to know the notation. The **Build** button opens a builder that asks four plain questions:

- **What changes?** Pick sounds or Phoneme Classes from the list and press **Add**. Leave it empty to add a new sound.
- **What does it become?** Pick the sounds it becomes. Leave it empty to drop it.
- **What comes before?** and **What comes after?** Pick *anything*, *# edge of a word*, a Phoneme Class, or a sound.

You can also type an IPA sound into a list, like ``ɛ``, even if the parent doesn't have it, and press **Add**.
Remove a piece with its **×**.
As you go, the builder shows the notation it's writing, like ``p > b / V_V``, and says what it does in words, like *"/p/ becomes /b/ after a Vowel and before a Vowel"*, so you can learn the notation from it.
Press **OK** to save it.
If a Change is picked, the builder opens with its parts and saving updates it. Otherwise it adds a new Change.
Each Change can also have a technical name, like *Lenition*, and a plain description, like *a sound softens between vowels*.

Changes run from top to bottom, each one on what the ones before it made, so their order matters.
One Change can feed another, by making the sounds it needs, or bleed it, by taking them away.
For example, with ``a > e`` and then ``k > s / _e``, /ka/ becomes /se/. In the other order, it becomes /ke/.
Each Change changes every place it matches at once, so it can't feed itself.

Editing the Changes doesn't change the daughter until you Recalculate it.

To try a different order, drag a Change up or down the list, or pick it and use the up and down arrows.
To see what a Change does, untick it to turn it off without removing it.
A Change that's off is greyed out and marked *(off)*. It keeps its place in the order, but Recalculation skips it until you tick it again.
The order and the on/off switches are saved with the Project.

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

Loanwords
~~~~~~~~~

Any Language can borrow a word from any other Language in the Project as a Loanword, even one it's not related to.
On the Lexicon page, press **Borrow**, pick the Language to borrow from, and pick the word.

The word's Form is adapted to fit the borrowing Language:

- Sounds it doesn't have become the closest ones it does, so /θ/ might become /s/ and /y/ might become /i/.
  A consonant stays a consonant and a vowel stays a vowel.
- If the Form doesn't fit its Syllable Structures, the fewest sounds are added or dropped to make it fit, adding before dropping.
  With only ``CV`` syllables, /kat/ becomes /kati/.
  The added vowel is the Language's most common one, going by its Phoneme Frequencies.
- A long sound where the Language can't have one is made short.
- Sounds are dropped, added, or swapped one at a time to clear the Phonotactic Constraints it breaks.

The dialog shows the adapted Form and what was done to it, and you can change the Form before you borrow it.
It's checked against the Phonotactics as you type.
When the Form can't be made to fit, the dialog says so and shows what it still breaks, and you can fix it by hand or borrow it anyway.

The Loanword gets the source word's Definitions, and its Etymon says where it came from, like *Borrowed as a Loanword from Lender: /kat/ 'cat'*.
Recalculating doesn't change Loanwords, even when a daughter borrows from its own parent.

Calques
~~~~~~~

A Calque, or loan translation, borrows a word's meaning but builds it from the borrowing Language's own Morphemes, the way English *skyscraper* became French *gratte-ciel* ("scrapes-sky").
On the Lexicon page, press **Calque**, pick the Language and the word, then press **Add Morpheme…** to pick each of your Language's Roots and Affixes in order.
Only Entries whose Morpheme role is Root or Affix can be picked, so set that in the Entry editor first.

The Form starts as the Morphemes' Forms joined together, and you can change it before you make the Calque, for example to add a linking vowel.
It's checked against the Phonotactics as you type.
The Calque gets the source word's Definitions, the Morphemes as its Morpheme breakdown, and an Etymon like *Borrowed as a Calque from Lender: /skaiskreipa/ 'skyscraper'*.
Like Loanwords, Recalculating doesn't change Calques.

Several Etymons
~~~~~~~~~~~~~~~

An Entry can have more than one Etymon, for compounds and blends that came from several words, like a *television* built from a word for "far" in one Language and a word for "sight" in another.
In the Entry editor, the **Etymons** row lists where the Entry came from.
Press **Add Etymon…**, pick whether it came as a Loanword or a Calque, and pick the word.
Press **Remove** to take one off. An Entry with no Etymons left is a Coinage.
The changes are saved when you press OK, and new Etymons go after the ones already there.

Inherited Etymons come from Recalculating, so they can't be added or removed by hand.
You can still add a borrowed Etymon to an inherited Entry, and Recalculating keeps it.
