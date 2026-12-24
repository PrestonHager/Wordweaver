Language families in depth
==========================

This guide covers what happens between a parent and its daughters: Recalculating, the hand edits it keeps, inherited Grammar,
Intermediate Stages, and detaching a daughter.
The changes themselves, like Sound Changes, have their own guide: :doc:`language_changes`.
For the short version, see :ref:`Language families` in the User Guide.

.. contents:: In this guide
   :local:
   :depth: 2

Parents and daughters
---------------------

- On the Overview, each Language card has a **Daughter** button, which adds a new Language that descends from it.
  The new Language starts with a copy of its parent's Phoneme Inventory, and an empty Lexicon.
  It inherits its parent's Grammar straight away (see `Inherited Grammar`_), except the Inflection rules that attach Affixes,
  since the daughter only gets those Affixes when you Recalculate.
- The **Parent** button links a Language to another parent.
  Only Languages that wouldn't make a loop, like a Language descending from its own daughter, are offered.
- A daughter's card says which Languages it descends from, and has a **Recalculate** button and a **Changes** button, which opens its Sound Changes page.
  Its unlink button detaches it from a parent (see `Detaching a daughter`_).

The family graph
~~~~~~~~~~~~~~~~

Once one Language descends from another, the Overview also shows a **Family** graph under the cards.
It has a box for every Language in the Project, with its name and Language Kind, and an arrow from each parent to each daughter.
Parents are drawn above their daughters, and a Language with several parents, like a creole, appears once, below all of them.
The Language you're editing is filled in, and hovering over a box says which Languages it descends from.
Clicking a box scrolls up to that Language's card and flashes it, and outlines the box and its links until you click another box or empty space.
Double-clicking a box opens that Language's Lexicon.
The boxes narrow to fit the window, and only when it's too narrow even then does the graph scroll sideways, inside its own card.

Recalculating
-------------

Recalculating a daughter fills its Lexicon with inherited Entries, one for each Entry in its parents, with the same Definitions.
Their Forms are the parent's Forms after the Sound Changes on the link run on them (see :doc:`language_changes`).
It only happens when you press Recalculate, so editing a parent never changes a daughter behind your back.
Recalculating again updates the inherited Entries from their parents, adds new ones, and removes the ones whose parent Entry is gone.
Words you add to the daughter yourself are left alone.
Hand edits to an inherited Entry are kept as an Exception (see `Exceptions`_).

An inherited Entry is a Root, an Affix, or a word, like the parent Entry.
It gets the daughter's Part of Speech and Inflection Class that came from the parent Entry's ones, or none if the daughter left that one out.
From a second parent, it gets the ones with the same names in the daughter's Grammar instead.

Each inherited Entry lists its Etymon, the parent Entry it came from, under the Lexicon list and in the Entry editor, like *Inherited from Proto-Test: /kata/ 'dog'*.

Out-of-date daughters
---------------------

A daughter is **out of date** when something it inherits from has changed since you last Recalculated it.
Its card on the Overview shows an *Out of date* badge, and its **Recalculate** button stands out.
Hover over the badge to see which parents changed.

These make a daughter out of date:

- adding, removing, or editing an Entry in a parent: its Form, its Definitions, its Part of Speech, Inflection Class, or Morpheme role;
- changing a parent's Grammar, since the daughter inherits it, or the daughter's in a way that changes what its rules make of its inherited Entries;
- editing the daughter's inherited Grammar, which keeps a Grammar Exception;
- adding, editing, moving, removing, or turning off a Sound Change on a link into it, or changing its Scope;
- changing the parent's Syllable Structures, Phonemes, or Suprasegmentals (Stress, tones, or Length), when one of those Sound Changes uses syllables or Suprasegmentals;
- changing which Phonemes are in a Phoneme Class that one of those Sound Changes uses;
- adding or removing an Exception, so the daughter shows out of date after you edit an inherited Entry, until you Recalculate it;
- moving an Exception to another Stage, or moving a Stage that has Exceptions attached at it;
- changing a parent Text that's carried into the daughter, ticking or unticking **Carry into daughter Languages**,
  or removing or editing the daughter's copy of a carried Text (see :ref:`carrying-a-text-into-daughters`).

Things Recalculation doesn't use, like a Sound Change's name, a Stage's name, a Stage without Exceptions, or a parent Entry's Tags when no Change's Scope filters by Tags, don't count.
A new daughter is out of date until it's first Recalculated, and so is one in a Project saved by an older version of Wordweaver.
Recalculating a daughter can make its own daughters out of date in turn.

After you Recalculate, a report lists the Entries that were added, changed, and removed, with each one's Form before and after,
and the parts of the inherited Grammar that were added, changed, and removed, like *Value dual (DU)* or *Word Order, now SVO*.
Entries that mean something new, like after a Semantic Change, are listed under **Meaning changed**, with their Glosses before and after.
If nothing changed, the status bar just says the daughter was already up to date.

.. _exceptions:

Exceptions
----------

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
~~~~~~~~~~~~~~~~~~~~~

If the link has Intermediate Stages (see `Intermediate Stages`_), the Entry editor has a **Keep it at** list, so you can attach the Exception at a Stage instead of the end of the link.
Then the Form you type is the Form *at that Stage*: Recalculating runs the Changes above the Stage, puts your Form on in place of what they made, and then runs the Changes below the Stage on it.
So if *kata* became *kete* by Middle Test and *t > d / V_V* comes after it, keeping *kita* at Middle Test gives the daughter *kida*.
An Exception at the end isn't changed by any Sound Change.

- The Lexicon page marks it **✎ Exception at Middle Test**, and says what the Changes make at the Stage, like *keeps the Form /kita/ at Middle Test (the Changes make /kete/ there)*.
- Pick **The end of the link** in the editor to move it back to the end.
- An Exception moves with its Stage, so moving the Stage moves where the Form goes on.
- The Stage's Lexicon shows the kept Form, marked **✎**, at that Stage and at the Stages after it.
- A Trace (see :ref:`previewing-and-tracing`) shows a **✎ Exception** row where the Exception goes on, at its Stage or at the end, so the Form it ends on is what Recalculating gives.
  A Preview runs the Changes below a Stage on the Forms kept there too. Exceptions at the end don't show in a Preview, since no Change touches them.

.. _competing-forms:

Competing Forms
~~~~~~~~~~~~~~~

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

.. _inherited-grammar:

Inherited Grammar
-----------------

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
~~~~~~~~~~~~~~~~~~

When you edit an inherited part of a daughter's Grammar on the Grammar page, like renaming a Value, changing its abbreviation, linking a Category to another Part of Speech,
changing what a rule attaches, or picking a different Word Order, the edit is kept as a **Grammar Exception**, so Recalculating doesn't undo it.
Like an Exception on an Entry, it only keeps what you edited: rename a Value, and its abbreviation still follows the parent.
Edit something back to what the parent has, and the Grammar Exception stops keeping it.

Removing an inherited part keeps it removed, so Recalculating doesn't bring it back. Removing a Category doesn't need a Grammar Exception for each of its Values too.

- The **Inherited Grammar** card says how many Grammar Exceptions the daughter has.
- **Undo Kept Edits** drops them all. The next time you Recalculate, the inherited Grammar goes back to what the parent's makes.

A Grammar Exception goes with its part when the parent no longer has it.

Daughters from older versions
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Before Wordweaver inherited the Grammar, a new daughter got a one-time copy of its parent's Parts of Speech, Classes, Categories and Values, and you made its Inflection rules yourself.
When you open such a Project, its daughters show as out of date. The first time you Recalculate one:

- The parts it has with the same names as its parent's become inherited, and keep their IDs. Anything you'd changed about them is kept as a Grammar Exception, so nothing changes.
- Your own Inflection rules stay. A parent rule for cells you already have your own rule for is left out (kept as a removed Grammar Exception), so the daughter's Paradigms don't change.
  The parent's other rules, and anything the parent has that the daughter doesn't, come down.

The same happens when you link an existing Language to a new parent with **Parent**, and it's the Language's first parent.

Detaching a daughter
--------------------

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
- The daughter's copies of the parent's carried Texts become Texts of its own, with the Sentences they have now.

A daughter with other parents keeps those links, and their Entries stay inherited.
An Entry that came down both links stays inherited from the other one, and its Exception moves there.
A Form it kept at a Stage moves as the Form it gives at the end of the link that's gone. A Form it kept at the end goes, since that was a pick between the two parents' Competing Forms.
Detaching can't be undone, but you can add the parent again with **Parent** and Recalculate, which adds new inherited Entries next to the old ones.

Removing a parent Language detaches its daughters from it the same way, except that their Etymons now point at Entries that are gone.

.. _intermediate-stages:

Intermediate Stages
-------------------

An Intermediate Stage is a named point partway through a link's Sound Changes, like *Middle Proto-Test*.
It lets you look at the middle of a history without making a whole Language for it.

The **Stages** button on a daughter's card, or **Intermediate Stages…** in the sidebar's Family section, lists the link's Changes from top to bottom, with its Stages between them.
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

Promoting a Stage
~~~~~~~~~~~~~~~~~

When a Stage needs to be a Language of its own, with its own Lexicon you can edit and its own daughters, pick it and press **Promote**.
Wordweaver says what will happen and asks first. Promoting *Middle Test* on the link from Proto-Test to Test:

- Makes a new Language called *Middle Test*, between Proto-Test and Test. Rename it like any other Language.
  It starts with copies of Proto-Test's sounds (its Phonemes, Phoneme Classes, Syllable Structures, Phonotactic Constraints, and Suprasegmentals)
  and inherits Proto-Test's Grammar, the same as a new daughter.
- Splits the link in two at the Stage. The Changes above the Stage go on the link from Proto-Test to Middle Test, and the ones below it
  on the link from Middle Test to Test, in the same order. Turned-off Changes stay turned off, and Scopes pick the same words.
- Gives Middle Test the Stage's Lexicon: each of Proto-Test's words as the Changes above the Stage made it.
- Moves the Exceptions attached at the Stage, or at a Stage above it, into Middle Test, where they're hand edits on its words.
  The ones at the end of the link, or at a Stage below it, stay with Test.
- Keeps the other Stages on their side of the split. The Stage you promoted goes, since Middle Test takes its place.

Test's words now come from Middle Test's, so Test shows **Out of date**. Recalculating it gives every word the same Form as before.
Loanwords that follow their source aren't on the link, so they're left as they are.

Middle Test inherits Proto-Test's Grammar, Inflection rules included, the same as a new daughter, and Test's Grammar now comes from Middle Test's,
keeping every record, so its Paradigms and Irregular Forms stay the same too.

Suggesting a shared ancestor
~~~~~~~~~~~~~~~~~~~~~~~~~~~~

When two or more daughters of the same Language start with the same Sound Changes, those Changes could have happened once,
in a Language they both come from. Wordweaver spots this and shows a fork icon on the parent's card.
Hover over it to see which daughters share how many Changes, and click it to see the shared Changes.

Two Changes count as the same when they have the same notation and Scope, and are both on or both off.
Their names and descriptions don't have to match.
If you've attached an Exception at a Stage partway through the shared Changes, they stop at that Stage, since the hand edit is for that daughter only.

Nothing changes until you press **Add ancestor**. Type a name for the new Language first, or keep the suggested one, like *Proto-Alpha-Beta*.
Adding it works like promoting a Stage:

- The new Language goes between the parent and the daughters, with copies of the parent's sounds, and it inherits the parent's Grammar.
  The daughters' Grammar now comes from the new Language's.
- The link from the parent to the new Language gets the shared Changes. Each daughter's link keeps the Changes after them, in the same order.
- Stages within the shared Changes move to the link into the new Language. A Stage with the same name in the same place on two daughters is kept once.
- Exceptions stay with their daughters.

The daughters then show **Out of date**. Recalculating them gives every word the same Form as before.
With three daughters, where two share more Changes than all three, there's a suggestion for each. Pick the one you want at the top of the dialog.
