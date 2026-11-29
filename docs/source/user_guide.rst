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
  It inherits its parent's Grammar straight away (see `Inherited Grammar`_), except the Inflection rules that attach Affixes,
  since the daughter only gets those Affixes when you Recalculate.
- The **Parent** button links a Language to another parent.
  Only Languages that wouldn't make a loop, like a Language descending from its own daughter, are offered.
- A daughter's card says which Languages it descends from, and has a **Recalculate** button and a **Changes** button.
  Its unlink button detaches it from a parent (see `Detaching a daughter`_).

Once one Language descends from another, the Overview also shows a **Family** graph under the cards.
It has a box for every Language in the Project, with its name and Language Kind, and an arrow from each parent to each daughter.
Parents are drawn above their daughters, and a Language with several parents, like a creole, appears once, below all of them.
The Language you're editing is highlighted, hovering over a box says which Languages it descends from, and clicking a box opens that Language's Lexicon.

Recalculating a daughter fills its Lexicon with inherited Entries, one for each Entry in its parents, with the same Definitions.
Their Forms are the parent's Forms after the Sound Changes on the link run on them (see below).
It only happens when you press Recalculate, so editing a parent never changes a daughter behind your back.
Recalculating again updates the inherited Entries from their parents, adds new ones, and removes the ones whose parent Entry is gone.
Words you add to the daughter yourself are left alone.
Hand edits to an inherited Entry are kept as an Exception (see below).

An inherited Entry is a Root, an Affix, or a word, like the parent Entry.
It gets the daughter's Part of Speech and Inflection Class that came from the parent Entry's ones, or none if the daughter left that one out.
From a second parent, it gets the ones with the same names in the daughter's Grammar instead.

Each inherited Entry lists its Etymon, the parent Entry it came from, under the Lexicon list and in the Entry editor, like *Inherited from Proto-Test: /kata/ 'dog'*.

Out-of-date daughters
~~~~~~~~~~~~~~~~~~~~~

A daughter is **out of date** when something it inherits from has changed since you last Recalculated it.
Its card on the Overview shows an *Out of date* badge, and its **Recalculate** button stands out.
Hover over the badge to see which parents changed.

These make a daughter out of date:

- adding, removing, or editing an Entry in a parent: its Form, its Definitions, its Part of Speech, Inflection Class, or Morpheme role;
- changing a parent's Grammar, since the daughter inherits it, or the daughter's in a way that changes what its rules make of its inherited Entries;
- editing the daughter's inherited Grammar, which keeps a Grammar Exception;
- adding, editing, moving, removing, or turning off a Sound Change on a link into it, or changing its Scope;
- changing the parent's Syllable Structures, Stress, or tones, when one of those Sound Changes uses syllables or Suprasegmentals;
- changing which Phonemes are in a Phoneme Class that one of those Sound Changes uses;
- adding or removing an Exception, so the daughter shows out of date after you edit an inherited Entry, until you Recalculate it;
- moving an Exception to another Stage, or moving a Stage that has Exceptions attached at it.

Things Recalculation doesn't use, like a Sound Change's name, a Stage's name, a Stage without Exceptions, or a parent Entry's Tags when no Change's Scope filters by Tags, don't count.
A new daughter is out of date until it's first Recalculated, and so is one in a Project saved by an older version of Wordweaver.
Recalculating a daughter can make its own daughters out of date in turn.

After you Recalculate, a report lists the Entries that were added, changed, and removed, with each one's Form before and after,
and the parts of the inherited Grammar that were added, changed, and removed, like *Value dual (DU)* or *Word Order, now SVO*.
If nothing changed, the status bar just says the daughter was already up to date.

Exceptions
~~~~~~~~~~

When you edit an inherited Entry's Form or Definitions in the Entry editor, the edit is kept as an Exception, so Recalculating doesn't undo it.
Recalculating runs the link's Sound Changes as usual and then puts the Exception back on top, at the end of the link.
An Exception only keeps what you edited: if you only changed the Form, the Definitions still follow the parent Entry, and the other way round.
Edit something back to what the Changes make, and the Exception stops keeping it.

- On the Lexicon page, Entries with an Exception are marked **✎ Exception**, and **Exceptions only** lists just those.
- Under the list, a picked Entry says what its Exception keeps and what the Changes would make instead, like *Exception: keeps the Form /gada/ (the Changes make /kada/)*.
- **Remove Exception** takes it off. The Entry goes back to what the Changes make the next time you Recalculate.

An Exception goes with its Entry, so it's dropped if you remove the Entry or the parent Entry it came from.
Only edits made in the Entry editor are kept this way. Other changes to a daughter's Forms, like filling in unfinished Entries, are still overwritten.

Exceptions at a Stage
^^^^^^^^^^^^^^^^^^^^^

If the link has Intermediate Stages (see below), the Entry editor has a **Keep it at** list, so you can attach the Exception at a Stage instead of the end of the link.
Then the Form you type is the Form *at that Stage*: Recalculating runs the Changes above the Stage, puts your Form on in place of what they made, and then runs the Changes below the Stage on it.
So if *kata* became *kete* by Middle Test and *t > d / V_V* comes after it, keeping *kita* at Middle Test gives the daughter *kida*.
An Exception at the end isn't changed by any Sound Change.

- The Lexicon page marks it **✎ Exception at Middle Test**, and says what the Changes make at the Stage, like *keeps the Form /kita/ at Middle Test (the Changes make /kete/ there)*.
- Pick **The end of the link** in the editor to move it back to the end.
- An Exception moves with its Stage, so moving the Stage moves where the Form goes on.
- The Stage's Lexicon shows the kept Form, marked **✎**, at that Stage and at the Stages after it.
- A Trace shows a **✎ Exception** row where the Exception goes on, at its Stage or at the end, so the Form it ends on is what Recalculating gives.
  A Preview runs the Changes below a Stage on the Forms kept there too. Exceptions at the end don't show in a Preview, since no Change touches them.

Competing Forms
^^^^^^^^^^^^^^^

When a daughter has two parents that both inherited the same word, like a creole of two Languages that come from one Proto-Language, it gets one Entry for that word, with an Etymon from each parent.
Words are only joined this way when they come from the same earlier Entry. Two parents' words that just mean the same thing stay separate Entries.
If the parents' Sound Changes give the word different Forms, Wordweaver doesn't guess which one the daughter keeps.

- Until you pick, the Entry has the first parent's Form, and it's marked **⚠ Competing Forms** on the Lexicon page. **Competing Forms** lists just those.
- Under the list, a picked Entry says what each parent gives it, like *Competing Forms: /kada/ from West; /gata/ from East*.
- **Pick Form…** lets you choose one. The pick is kept as an Exception at the end of the link, so Recalculating keeps it, and the Entry is no longer marked.
  If the Entry's Exception was at a Stage, it moves to the end, and the pick replaces the Form it kept.
- Editing the Form yourself in the Entry editor counts as a pick too.
- **Remove Exception** unpicks it, and the Entry goes back to the first parent's Form the next time you Recalculate.
- After you Recalculate, the status bar says how many Entries still have Competing Forms to pick from.

The Definitions, Part of Speech, and Inflection Class still come from the first parent. If you pick a parent's Form, the Entry's Irregular Forms come from that parent's Paradigm.
Like any Exception, a pick keeps its Form when the parents change, so look again after a big change upstream.

Inherited Grammar
~~~~~~~~~~~~~~~~~

A daughter's Grammar is inherited from its parent too, the same way its Entries are.
Recalculating carries the parent's Parts of Speech, Grammatical Categories and Values, Inflection Classes, Inflection rules, Word Order, and Morphological Type down into the daughter,
so an edit to the parent's Grammar, like a new Value or a renamed Category, shows up in the daughter the next time you Recalculate it.
The inherited Inflection rules attach the daughter's own inherited Affixes, so its Paradigms work right away: if the parent's plural is *-i*, the daughter's is whatever its Sound Changes made of *-i*.

- On the Grammar page, a daughter has an **Inherited Grammar** card at the top saying where its Grammar comes from, and the inherited parts are marked *inherited* in the lists.
- You can still add your own Parts of Speech, Categories, Values, Classes, and rules. Recalculating leaves those alone, and keeps each one right after the inherited one it came after.
  The inherited ones follow the parent's order.
- Derivation rules aren't inherited. Each Language has its own.

With two parents, the Grammar comes from the first one, since a Language has one Grammar. Words from the other parent get the Parts of Speech and Inflection Classes with the same names.

Grammar Exceptions
^^^^^^^^^^^^^^^^^^

When you edit an inherited part of a daughter's Grammar on the Grammar page, like renaming a Value, changing its abbreviation, linking a Category to another Part of Speech,
changing what a rule attaches, or picking a different Word Order, the edit is kept as a **Grammar Exception**, so Recalculating doesn't undo it.
Like an Exception on an Entry, it only keeps what you edited: rename a Value, and its abbreviation still follows the parent.
Edit something back to what the parent has, and the Grammar Exception stops keeping it.

Removing an inherited part keeps it removed, so Recalculating doesn't bring it back. Removing a Category doesn't need a Grammar Exception for each of its Values too.

- The **Inherited Grammar** card says how many Grammar Exceptions the daughter has.
- **Undo Kept Edits** drops them all. The next time you Recalculate, the inherited Grammar goes back to what the parent's makes.

A Grammar Exception goes with its part when the parent no longer has it.

Daughters from older versions
^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

Before Wordweaver inherited the Grammar, a new daughter got a one-time copy of its parent's Parts of Speech, Classes, Categories and Values, and you made its Inflection rules yourself.
When you open such a Project, its daughters show as out of date. The first time you Recalculate one:

- The parts it has with the same names as its parent's become inherited, and keep their IDs. Anything you'd changed about them is kept as a Grammar Exception, so nothing changes.
- Your own Inflection rules stay. A parent rule for cells you already have your own rule for is left out (kept as a removed Grammar Exception), so the daughter's Paradigms don't change.
  The parent's other rules, and anything the parent has that the daughter doesn't, come down.

The same happens when you link an existing Language to a new parent with **Parent**, and it's the Language's first parent.

Detaching a daughter
~~~~~~~~~~~~~~~~~~~~

When you want to take a daughter's words over by hand for good, detach it from its parent with the unlink button on its card.
Wordweaver asks first, and says what will happen. With more than one parent, pick which one to detach from.

- The link goes, with its Sound Changes and Intermediate Stages.
- The Entries inherited through it become ordinary Entries, with the Forms and Definitions they have now. Recalculating the daughter won't change them, so later edits to the parent don't flow down.
- Each one's Exception is folded into it, so it keeps what the Exception kept, even if you hadn't Recalculated since.
  A Form kept at a Stage gets the Changes after the Stage, as Recalculating would give it.
- Irregular Forms that came from Recalculation become hand-made ones, so they stay too.
- If the daughter's Grammar came down that link, it stays as it is, and becomes the daughter's own. Its Grammar Exceptions go, since what they kept is in the Grammar already.
  If the daughter has another parent, its Grammar comes from that one from then on, fitting in around what the daughter has, like a daughter from an older version.
- Their Etymons stay, marked *(detached)*, like *Inherited from Proto-Test: /kata/ 'dog' (detached)*, so you can still see where they came from.
  Nothing would put a detached Etymon back, so you can remove it in the Entry editor.

A daughter with other parents keeps those links, and their Entries stay inherited.
An Entry that came down both links stays inherited from the other one, and its Exception moves there.
A Form it kept at a Stage moves as the Form it gives at the end of the link that's gone. A Form it kept at the end goes, since that was a pick between the two parents' Competing Forms.
Detaching can't be undone, but you can add the parent again with **Parent** and Recalculate, which adds new inherited Entries next to the old ones.

Removing a parent Language detaches its daughters from it the same way, except that their Etymons now point at Entries that are gone.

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

You don't have to know the notation. The **Build** button opens a builder that asks a few plain questions:

- **What changes?** Pick sounds or Phoneme Classes from the list and press **Add**. Leave it empty to add a new sound.
- **What does it become?** Pick the sounds it becomes. Leave it empty to drop it.
- **What comes before?** and **What comes after?** Pick *anything*, *# edge of a word*, a Phoneme Class, or a sound.
- **Only where it's…** and **What else does it get?**, and a second list next to each side, add syllable positions and Suprasegmentals,
  like *Coda*, *unstressed*, or *tone ˩*, which go in braces in the notation (see above). Type several with commas, like *Coda, unstressed*.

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

The Sound Change catalog
^^^^^^^^^^^^^^^^^^^^^^^^

If you don't know where to start, press **From Catalog** in the Changes dialog.
It lists common kinds of sound change, with the technical name next to a plain description, like *Lenition: a sound softens*,
so you can learn the terms as you go.
Pick one to see its template, an example, and anything the template can't do yet, then press **Add**.

The catalog covers assimilation, dissimilation, lenition, fortition, elision (with apocope, syncope, and aphaeresis), epenthesis,
metathesis, palatalization, merger, split, chain shift, monophthongization, diphthongization, compensatory lengthening, and tonogenesis.

Adding one puts its template Changes on the end of the link, like ``p > b / V_V`` for lenition, with the catalog's name and description,
and picks the first one so you can adjust it to your Language right away.
A chain shift adds several Changes, in the order that keeps the sounds from merging.
Templates use the default Class labels, like ``V`` and ``C``.
If the parent has no Class with that label, nothing is added. The template goes in the form with what's wrong, so you can fix it and press **Add Change**.

Dissimilation is simpler than the real thing for now: it only looks at the sound right next to it.
Syncope, compensatory lengthening, and tonogenesis use syllables and Suprasegmentals (see above),
so they need the parent to have Syllable Structures, and syncope also needs it to use Stress.

The catalog also has the Category Changes (see `Gaining or losing a Category or Value`_): *Category innovation*, *Category loss*, *Value innovation*, and *Value loss*.
Their templates name a Category like *Number* or *Case*. If the parent has no Category by that name, nothing is added, and the template goes in the form so you can fix the names.

Previewing and tracing
^^^^^^^^^^^^^^^^^^^^^^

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

Gaining or losing a Category or Value
^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

A daughter can gain or lose grammatical distinctions too, like a dual next to singular and plural, or the loss of case.
These are **Category Changes**, a kind of Grammatical Change, and they go in the same list as the Sound Changes, in the same order,
so you can say the dual appeared after a sound change and before another one.
Type one in the notation box like a Sound Change:

- ``+Value Number: dual (DU)`` adds the Value *dual*, abbreviated *DU*, at the end of the Category *Number*. The abbreviation is optional.
- ``-Value Number: dual`` removes the Value *dual* from *Number*.
- ``+Category Aspect [Verb]: perfective (PFV), imperfective (IPFV)`` adds the Category *Aspect* for verbs, with two Values.
  The Parts of Speech in brackets and the Values after the colon are optional.
- ``-Category Case`` removes the Category *Case* and all its Values.

Or press **Category** next to the notation box, pick what happens, and pick or type the rest. It shows the notation it writes as you go.
With a Category Change picked, **Category** opens with its parts, and saving updates it.

The names are the parent's, as the Changes above this one left them, ignoring case. So a Change can remove a Value that a Change above it added.
New names can't use ``: , [ ] ( )``, since the notation uses them.
A Change follows its Category or Value even if you rename it in the parent later. If the parent removes it, the Change stops counting, and isn't saved.

When you Recalculate:

- **Adding a Value** gives the daughter's Paradigms a cell for it in every row, since a Paradigm has a cell for every combination of Values.
  No Inflection rule marks it yet, so its cells are the bare Form until you give the daughter a rule for it, using the Affixes it has.
- **Removing a Value** drops its Paradigm cells, and every Inflection rule that marks it.
  That includes a fused rule that marks it along with other Values, like a past-plural rule when the plural goes, since keeping the rest of the rule would mark more cells than before.
  The daughter's own rules that mark it go too, and so do Irregular Forms in its cells, like *feet* when the plural goes, even ones you made by hand.
- **Removing a Category** removes all its Values that way.
- **Adding a Category** gives the Parts of Speech it's for a cell for each of its Values, times the cells they had.

The daughter's new Category or Value is marked *inherited*, keeps its ID from one Recalculation to the next, and you can rename it on the Grammar page like any inherited part,
which keeps a Grammar Exception. Turning the Change off takes it away again the next time you Recalculate.
Only a daughter's first link carries its Grammar, so on another link a Category Change does nothing, and the dialog says so.

Category Changes don't change any Entry's Form, so they have no Scope and don't show in a Trace.
**Preview** shows the parent's Grammar just before the Change next to the Grammar just after it, and says what it adds and removes, like
*Removes the Value plural from Number. Drops 1 Inflection rule that marked it.*
To see it in context, put an Intermediate Stage before and after it: the Stages dialog's **Grammar** tab shows the Grammar with and without the Value.

Which words a Change hits
^^^^^^^^^^^^^^^^^^^^^^^^^

A new Change is **Regular**: like a sound law, it hits every Entry its notation matches.
To pick which Entries it hits, choose the Change in the list and press **Scope**.

- **Sporadic** makes the Change hit only the parent Entries you tick, for one-offs like *brid* becoming *bird*.
  The search box finds Entries by Form or Gloss.
- **Parts of Speech**, **Inflection Classes**, and **Tags** narrow down a Change of either kind, so it can hit only verbs, or only strong verbs.
  Tick more than one in a list to take any of them, like nouns or verbs.
  A Change with ticks in more than one list only hits Entries that pass every list, like verbs tagged *old*.
  Leave a list unticked to not filter by it.

The Scope is checked on the parent's Entry, with the parent's Parts of Speech and Inflection Classes.
Changes with a Scope other than plain Regular show it in the list, like *[Sporadic: 2 Entries · verb]*.
If you remove a ticked Entry from the parent, it just drops out.
If you remove every Part of Speech, Inflection Class, or Tag ticked in one of a Change's lists, the Change could no longer hit anything, so it's dropped,
like a Change whose Phoneme Class you remove.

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
- An Entry whose Form you've edited, so an Exception keeps it, inflects by the daughter's rules, and Recalculating keeps no Irregular Forms for it.
  The ones you made by hand stay. Remove the Exception and Recalculate to get the Irregular Forms back.
  Picking one of two parents' Competing Forms is different: the Entry takes that parent's Irregular Forms (see Competing Forms).

Intermediate Stages
~~~~~~~~~~~~~~~~~~~

An Intermediate Stage is a named point partway through a link's Sound Changes, like *Middle Proto-Test*.
It lets you look at the middle of a history without making a whole Language for it.

The **Stages** button on a daughter's card lists the link's Changes from top to bottom, with its Stages between them.
With two parents, pick the link at the top.

- To add a Stage, type its name and press **Add Stage**. It goes right after the Change you've picked, or at the end if you haven't picked one.
- To rename a Stage, pick it, type the new name, and press **Rename**.
- The up and down arrows move the picked Stage past one Change.
- **Remove** takes the Stage off. The Changes around it stay as they are.
  If Exceptions are attached at the Stage, you're asked whether to **Move to the End** of the link, where the Changes below the Stage no longer run on them, or remove them too.

Pick a Stage to see its parent's whole Lexicon as it was there: each Entry's Form in the parent, next to its Form after the Changes above the Stage.
The **Grammar** tab next to it shows the Grammar as it was there too: the Word Order and Morphological Type, Parts of Speech, Categories and their Values,
and each Inflection Class's rules, with each Affix as the Changes above the Stage left it, like *plural +/e/*.
A Stage at the very top shows the parent's own Forms, and one at the very bottom shows what Recalculating gives the daughter, before any Exceptions at the end.
Changes that are turned off are skipped, the same as when you Recalculate.

A Stage keeps only its name and its place, so it always shows the Changes as they are now, and you don't have to Recalculate to see it.
It has no Lexicon, Grammar, or Texts of its own. Its Grammar names the parent's records, since the daughter's are only made when you Recalculate.
Moving Changes around doesn't move a Stage, so it stays after the same number of Changes.
Adding or removing a Change above a Stage moves the Stage along with it, so the Changes above it stay the same.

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
Recalculating doesn't change Loanwords, even when a daughter borrows from its own parent, unless they follow their source.

Following the source
^^^^^^^^^^^^^^^^^^^^

Tick **Follow source** in the Borrow dialog to keep a Loanword in step with the word it came from.
Each time you Recalculate the borrowing Language, the Loanword gets the source word's Definitions again, and its Form is adapted again from the source word's Form as it is then.
A Loanword that doesn't follow its source keeps its Form.
While **Follow source** is ticked, the dialog keeps the adapted Form, since that's what Recalculating would put back.

You can turn it on or off later in the Entry editor: pick the Loanword's Etymon in the **Etymons** row and tick or untick **Follow source**, then press OK.
Its Etymon then ends in *(follows its source)*.
An Entry can follow only one source, and only a Loanword can follow one: a Calque is built from your own Morphemes, and an inherited Entry already comes from its parent.
If you edit a followed Loanword's Form or Definitions by hand, it stops following its source, so Recalculating doesn't undo your edit.

When a followed source word changes, the borrowing Language is out of date, like a daughter whose parent changed.
Its card on the Overview shows the *Out of date* badge, and hovering over it names the Languages the changed words came from.
A Language with followed Loanwords has a **Recalculate** button even if it has no parents.
Changing the borrowing Language's own sounds or Phonotactics in a way that adapts the Form differently counts too.
After Recalculating, the report lists each updated Loanword under *Changed*.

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
