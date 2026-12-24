Language Changes in depth
=========================

A Language Change is one step in how a parent Language became its daughter.
Most are :term:`Sound Changes <Sound Change>`, but words also change their meaning, and Grammar changes too.
This guide covers the notation, every kind of Change, and what comes out of them.
For the short version, see :ref:`Sound Changes <the-sound-changes-page>` in the User Guide.

.. contents:: In this guide
   :local:
   :depth: 2

Sound Changes
-------------

The **Sound Changes** page, in the sidebar's Family section, lists the :term:`Sound Changes <Sound Change>` on the link from each of the picked Language's parents.
The **Changes** button on a daughter's card opens it too. With two parents, pick the link at the top of the page.
Your edits are kept as soon as you make them, like on every page, but the daughter's words only change when you press **Recalculate** at the top of the page,
or on its card. Until then, the sidebar shows it as *Out of date*.
The arrows next to the list move the picked Change earlier or later, and the bin removes it.

Writing a Sound Change
~~~~~~~~~~~~~~~~~~~~~~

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

Syllables, Stress, and tone
~~~~~~~~~~~~~~~~~~~~~~~~~~~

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

If the notation can't be read, the page says what's wrong as you type.

Building a Change without notation
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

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

Order, and turning Changes off
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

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
~~~~~~~~~~~~~~~~~~~~~~~~

If you don't know where to start, press **From Catalog** on the Sound Changes page.
It lists common kinds of sound change, with the technical name next to a plain description, like *Lenition: a sound softens*,
so you can learn the terms as you go.
Pick one to see its template, an example, and anything the template can't do yet, then press **Add**.

The catalog covers assimilation, dissimilation, lenition, fortition, elision (with apocope, syncope, and aphaeresis), epenthesis,
metathesis, palatalization, merger, split, chain shift, monophthongization, diphthongization, compensatory lengthening, and tonogenesis.
It also has Grammatical Changes: Leveling, which makes irregular forms regular again (see `Leveling`_),
Analogy and Inflection Class Merge, which move words between Inflection Classes (see `Moving words between Inflection Classes`_),
the Category Changes, Fusion, which merges Affixes (see `Fusion: Affixes that merge`_), and Reanalysis (see `Reanalysis`_).

Adding one puts its template Changes on the end of the link, like ``p > b / V_V`` for lenition, with the catalog's name and description,
and picks the first one so you can adjust it to your Language right away.
A chain shift adds several Changes, in the order that keeps the sounds from merging.
Templates use the default Class labels, like ``V`` and ``C``.
If the parent has no Class with that label, nothing is added. The template goes in the form with what's wrong, so you can fix it and press **Add Change**.

Dissimilation is simpler than the real thing for now: it only looks at the sound right next to it.
Syncope, compensatory lengthening, and tonogenesis use syllables and Suprasegmentals (see `Syllables, Stress, and tone`_),
so they need the parent to have Syllable Structures, and syncope also needs it to use Stress.

The catalog also has the Category Changes (see `Gaining or losing a Category or Value`_): *Category innovation*, *Category loss*, *Value innovation*, and *Value loss*.
Their templates name a Category like *Number* or *Case*. If the parent has no Category by that name, nothing is added, and the template goes in the form so you can fix the names.
It also has *Grammaticalization* (see `Turning a word into an Affix`_), which names one of the parent's words, so picking it opens its builder.

Which words a Change hits
~~~~~~~~~~~~~~~~~~~~~~~~~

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

.. _previewing-and-tracing:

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

Grammatical Changes
-------------------

Not every change is to sounds. A Grammatical Change changes the Grammar, or how words are built or inflected.
Grammatical Changes go in the same list as the Sound Changes, and run in the same order.

Gaining or losing a Category or Value
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

A daughter can gain or lose grammatical distinctions too, like a dual next to singular and plural, or the loss of case.
These are **Category Changes**. They run in the list's order, so you can say the dual appeared after a sound change and before another one.
Type one in the notation box like a Sound Change:

- ``+Value Number: dual (DU)`` adds the Value *dual*, abbreviated *DU*, at the end of the Category *Number*. The abbreviation is optional.
- ``-Value Number: dual`` removes the Value *dual* from *Number*.
- ``+Category Aspect [Verb]: perfective (PFV), imperfective (IPFV)`` adds the Category *Aspect* for verbs, with two Values.
  The Parts of Speech in brackets and the Values after the colon are optional.
- ``-Category Case`` removes the Category *Case* and all its Values.

Or press **Add** next to the notation box, then **Category Change**, pick what happens, and pick or type the rest. It shows the notation it writes as you go.
With a Category Change picked, **Edit** opens it with its parts, and saving updates it.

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
- In a carried Text, a word keeps the Values the daughter still has. Losing a whole Category leaves the word bare, but losing one Value leaves it without one,
  and it's marked as not fitting its Paradigm, since nothing says which Value takes the lost one's place. Pick its cell again in the daughter's copy.
  The same goes for a word whose Part of Speech gains a Category.

The daughter's new Category or Value is marked *inherited*, keeps its ID from one Recalculation to the next, and you can rename it on the Grammar page like any inherited part,
which keeps a Grammar Exception. Turning the Change off takes it away again the next time you Recalculate.
Only a daughter's first link carries its Grammar, so on another link a Category Change does nothing, and the Sound Changes page says so.

Category Changes don't change any Entry's Form, so they have no Scope and don't show in a Trace.
**Preview** shows the parent's Grammar just before the Change next to the Grammar just after it, and says what it adds and removes, like
*Removes the Value plural from Number. Drops 1 Inflection rule that marked it.*
To see it in context, put an Intermediate Stage before and after it: the Stages dialog's **Grammar** tab shows the Grammar with and without the Value.

Turning a word into an Affix
~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Over time, full words wear down into grammar markers, like English *going to* becoming the future *gonna*.
This is **Grammaticalization**. Type one in the notation box:

- ``Grammaticalize ɡoɪŋ > suffix = Tense: future`` makes a suffix out of the parent's word *ɡoɪŋ*, marking the Value *future* the Grammar already has.
- ``Grammaticalize ɡoɪŋ ‘go’ > suffix /nə/ = Tense: +future (FUT)`` adds the gloss to pick between two words that sound the same,
  gives the Affix its own shape *nə*, and adds a new Value *future*, abbreviated *FUT*, to *Tense*. Plain ``'go'`` quotes work too.
- ``Grammaticalize ba > prefix = Tense: past, Aspect: perfective`` makes a prefix that marks two Values together, one from each Category.

Or press **Add** next to the notation box and pick **Grammaticalization…** (or *Grammaticalization* in the catalog), pick the word, how it attaches, an optional shape,
and the Value it marks (or **New Value…**), and it writes the notation for you.
With a Grammaticalization picked, **Edit** (or a double-click) opens the builder with its parts. Values after the first one are kept as they are.

When you Recalculate:

- The word stays in the daughter, the way *going* lives on next to *gonna*.
- The daughter also gets a new Affix Entry, glossed with the Value it marks, like *future*. Its Form is the word's, as the Changes above this one left it, or the shape you gave.
  The Changes below it run on the Affix too, so a later Sound Change can wear it down. That's why its place matters: a Sound Change above it shapes the word it came from,
  and one below shapes the Affix.
- Each Inflection Class whose Part of Speech has the Categories it marks gets a rule that attaches the Affix for those Values, so the daughter's Paradigms use it.
  If a Class already has a rule for exactly those Values, the new one goes just before it and takes its place, like a new future replacing an old one.
  The parent's cells for those Values aren't kept as Irregular Forms, since the new rule makes them now.
- The Affix, a new Value, and the rules keep their IDs from one Recalculation to the next. Rename the Value or edit or remove the rule on the Grammar page
  and it's kept as a Grammar Exception. The Affix Entry itself is remade from the Change each time, so change its shape in the Change, not in the Lexicon.
- Turning the Change off, removing it, or removing the word from the parent takes the Affix, its rule, and any new Value away again.

Only a daughter's first link carries its Grammar, so on another link a Grammaticalization makes the Affix but no rule, and the Sound Changes page says so.
It has no Scope. For the Changes after it, the Affix is an Affix with no Part of Speech, so only a Regular Change with no filters reaches it.
**Preview** shows the Grammar before and after it with a line like *Makes the suffix /nə/ ‘future’ from the word ɡoɪŋ ‘go’, which stays too.*
The Stages dialog's **Grammar** tab shows the rule with the Affix's Form at each Stage.
If you Detach the daughter, the Affix becomes its own Entry.
In carried Texts, the word joins the word next to it, which takes the Affix (see :ref:`carrying-a-text-into-daughters`).

Fusion: Affixes that merge
~~~~~~~~~~~~~~~~~~~~~~~~~~

In a **Fusion**, two Affixes that are used together merge into one,
which is how an agglutinative language, with one Affix per meaning, becomes fusional.
Say the parent's verbs take a past suffix *-ta* and then a plural suffix *-pi*, so *kata-ta-pi* is "cut" in the past plural.
After a Fusion, the daughter has one Affix, *-tapi*, that marks past and plural at once, glossed *PST.PL*, so the word is *kata-tapi*.

To add one, press **From Catalog**, pick **Fusion**, and press **Add**.
Pick the two Affixes, in the order they're written in a word. **Used together** lists the pairs the parent's Inflection rules already stack,
so the usual pick is one click. Only two prefixes or two suffixes can fuse.
Leave **Fused Form** blank to join the two Forms, as the Changes before the Fusion left them, or type the Form the Affix should have.
Leave **Gloss** blank to use the Values' abbreviations, like *PST.PL*.
The Fusion shows in the list like ``-ta + -pi > -tapi``. Pick it and press **Edit** (or double-click it) to change its Affixes.
**Scope** picks which Inflection Classes it fuses in, by Part of Speech or Inflection Class.

When you Recalculate:

- The daughter gets a new Affix Entry, *-tapi*, which says which Fusion made it. It belongs to the Fusion, so Recalculating makes it again each time:
  change its Form or Gloss on the Fusion (**Edit**), not in the Entry editor.
- In each Inflection Class that uses both, the cell with both Values gets one rule that attaches *-tapi*. The two old Affixes still come down,
  but each one only marks the cells without the other's Value: *-ta* marks past singular and *-pi* present plural.
  So every Affix in the Paradigm now marks a tense and a number together.
- A word built from *-ta* right before *-pi*, like *kat-ta-pi*, is built from *-tapi* instead.
- Changes after the Fusion run on the fused Affix like on any other Entry.
- The Morphological Type label isn't changed for you, since it's yours to set. The Grammar page points out that the Grammar now looks fusional, though.

A Fusion changes the Grammar, not any Entry's Form, so **Preview** shows the daughter's Grammar before and after it, with how many Inflection rules it adds and drops.
If no Inflection Class uses the two Affixes together, nothing fuses. If you remove one of the Affixes from the parent, or it stops being a prefix or suffix, the Fusion is dropped.

Reanalysis
~~~~~~~~~~

Sometimes speakers cut a word into different pieces than it was built from.
English *a napron* became *an apron*, and *hamburger*, from *Hamburg* + *-er*, came apart as *ham* + *burger*.
That's **Reanalysis**: the word sounds the same, but its Morpheme breakdown is redrawn.

Daughters inherit each word's breakdown, made of the daughter's own copies of the parent's Roots and Affixes.
To redraw one, press **From Catalog** on the Sound Changes page and pick **Reanalysis**. It opens its own editor:

- **Word** picks one of the parent's words. **Now** shows its breakdown and its Form at this point on the link, after the Changes above it.
- **New breakdown** is the Form with ``+`` where each boundary goes. Move a ``+`` to move a boundary, like ``a+napron`` to ``an+apron``,
  add one to split a Morpheme, like ``ham+burger``, or take one out to join two. Only the ``+`` marks can change, not the sounds.
- Each part then gets a row. A part can keep one of the parent's Roots or Affixes, or be a **New Root**, **New prefix**, or **New suffix** with a Gloss.
  The rows start with a guess: a part that lines up with an old Morpheme keeps it, and a new one takes the role and Gloss of the old Morpheme it overlaps most,
  so *an* starts as a prefix glossed *INDEF* and *apron* as a Root glossed *apron*. Change them to what you mean.

After you Recalculate, the daughter's word is built from the new parts. Its Form and Definitions don't change.
Each new part is a new Root or Affix in the daughter, marked *made by Reanalysis* in the Lexicon.
Recalculating remakes its Form, Gloss, and role from the Change, so edit the Change to change those. A Part of Speech or Tags you give it stay.
The Changes after the Reanalysis run on the new parts too, so a later ``p > b`` makes *abron*.
The old Morphemes stay in the daughter, since other words may still use them.

The boundaries are drawn on the word's Form where the Change sits. If you later add a Change before it that makes the Form longer or shorter,
the boundaries no longer fit: the Reanalysis skips the word, Recalculating says so, and **Preview** lists it. Pick the Change and press **Edit** to draw them again.
Turning the Change off or removing it puts the parent's breakdown back and removes the new parts the next time you Recalculate.
An Exception on the word, keeping its Form or Definitions, still works, and the breakdown stays redrawn.
If you detach the daughter, the new parts become its own Entries.

Moving words between Inflection Classes
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Words don't only change their sounds. They can also start inflecting like other words.
Two kinds of Change do this. Press **Add** next to the notation box on the Sound Changes page, or **From Catalog**, and pick one: they're listed with their technical name and a plain description like every other kind.
Before it's added, it asks for the parent's Inflection Classes it works on, and its name and description, which start as the catalog's.

- **Analogy: words take on the pattern of another Inflection Class.**
  Pick the parent's *model* Class, then pick the Change in the list and press **Scope** to choose which words move, like a Sporadic Scope with just *dive*.
  After Recalculating, those words are in the model Class in the daughter and inflect by its rules.
  So if *drive, drove* is Strong and *dive, dived* is regular, an Analogy into Strong gives *dive, dove*.
  It works the other way too: an Analogy into the regular Class makes Strong verbs regular.
  Only words of the model Class's Part of Speech move, whatever the Scope says.
- **Inflection Class Merge: two Inflection Classes fall together into one.**
  Pick the Class that goes and the one it merges into, of the same Part of Speech.
  Every word in the first Class moves into the second, and the first Class and its rules are gone from the daughter.
  It takes the whole Class, so it has no Scope.
  A Part of Speech's default Class can't go, but you can merge other Classes into it.

Double-click one in the list, or pick it and press **Edit**, to pick other Classes, or edit its name and description in the form and press **Save Changes**.
Preview only shows Forms and meanings, which these don't change, so Recalculate to see what they do.

A word that moved has its Paradigm worked out as if it had always been in its new Class, and the Sound Changes run on that.
So Irregular Forms that came from Recalculating its old pattern go away, and new ones only come where the Sound Changes make the new pattern irregular.
Irregular Forms the parent word itself has still come down.

Analogy and Leveling both make words inflect more alike, but differently.
Leveling keeps a word in its own Inflection Class and makes its Paradigm regular by that Class's rules.
Analogy moves it into another Class, so it follows that Class's pattern, and the pattern can be irregular, like *dove*.
A Leveling after an Analogy levels the word to the Class it moved into.

Order matters here too. An Analogy into a Class that a merge before it already took away does nothing,
and words moved into a Class that later merges move on into the Class that survives.
An Analogy or merge whose Class you remove from the parent is dropped, like a Change whose Phoneme Class you remove.

Semantic Changes
----------------

Meanings drift too: English *nice* once meant "foolish", and *dog* once meant one strong breed of dog.
A **Semantic Change** gives words a new meaning in the daughter. It sits in the same list as the Sound Changes,
runs in the same order, and works with Scopes, Intermediate Stages, and Exceptions the same way.

Press **Add** next to the notation box, then **Semantic Change**, and pick a kind. Each one shows its technical name next to a plain description:

- **Broadening**: a word's meaning gets wider, and **Narrowing**: it gets narrower.
- **Amelioration**: a word's meaning gets nicer, and **Pejoration**: it gets worse.
- **Metaphor**: a word gains a meaning by likeness, like *the foot of a hill*, and **Metonymy**: by association, like *the crown* for the monarch.

The kinds are also in the catalog (**From Catalog**), after the Sound Changes, with an example of each.

Then write the new Definition in your own words: its Glosses (separated by ``;``), and any technical terms and description.
The kind is the label that teaches the term. What the daughter's Entry ends up meaning is exactly what you write, whatever the kind.
**Changes** picks which of each Entry's Definitions it replaces, the first by default. The others stay as they are.
An Entry that doesn't have that Definition is skipped, and Recalculating says so.

A changed meaning usually doesn't match its dictionary sense any more, so the Definition's Concept Reference is cleared.
Pick **Keep it** to keep the old one, or **Link to** and type a new one, like ``oewn:oewn-02084071-n``.

A new Semantic Change hits every Entry, so pick it in the list and press **Scope** to make it Sporadic for one word, or narrow it to a Tag.
To change its kind or Definition later, pick it and press **Edit**, or double-click it.
**Preview** and **Trace** show the meanings next to the Forms, and so does an Intermediate Stage, so a Stage before the Change shows the old meaning and one after it the new one.

If you edit an inherited Entry's Definitions by hand, the edit is kept as an Exception and wins over every Semantic Change, wherever the Exception is attached.

Splitting and merging meanings
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

A word with several meanings can come apart: English *flour* and *flower* were once one word.
Two more kinds, at the bottom of **Add** → **Semantic Change** and in the catalog, work on a Polysemous Entry's Definitions:

- **Semantic split**: a word with several meanings becomes separate words.
  Pick the Entry, then, for each of its Definitions, whether it **Stays** or goes to **New Entry 1**, **New Entry 2**, and so on.
  Only Entries with two Definitions or more where the split goes are listed. The Entry keeps the Definitions that stay, and has to keep at least one.
  After Recalculating, each new Entry has the same Form and is inherited from the same parent Entry, so its history shows,
  and the Changes after the split run on each one on its own: a later Semantic Change on *Definition 2* only reaches an Entry that still has one.
  You can edit a new Entry by hand like any inherited Entry, and the edit is kept as an Exception. Carried Texts keep using the Entry that was split.
- **Semantic merger**: two of a word's meanings become one. Pick the two Definitions by number.
  The merged Definition has both of their Glosses. Entries with fewer Definitions are left alone, so press **Scope** to narrow it, or leave it for every word.

If a Change before a split leaves the Entry too few Definitions, the split is skipped, Recalculating says so, and its new Entries are removed.

.. _word-order-shifts:

Word Order Shifts
-----------------

A **Word Order Shift** is a *Syntactic Change*: the usual order of subject, verb, and object changes, like SOV to SVO.
Press **Add** next to the notation box on the Sound Changes page, then **Word Order Shift…**, pick the order it shifts from and to, and press **Add**.
It's in the catalog (**From Catalog**) too, as *Word Order Shift: the usual order of subject, verb, and object changes*.
It shows in the list like ``SOV > SVO``, and runs in its place in the order like any other Change.

- When you Recalculate, the daughter's Word Order becomes the new one. An Intermediate Stage before the Shift still shows the old one.
- It only runs if the Word Order is the one it shifts from by the time it's reached, like a Sound Change whose sound isn't there.
  The dialog says what the Word Order is at that point. So ``SOV > SVO`` then ``SVO > VSO`` makes a VSO daughter, and turning off the first stops both.
- It changes the whole Language, so it has no Scope, and it doesn't change any Forms, so there's nothing to Preview.
- To change it, pick it and press **Edit**, or double-click it. Its name and description save from the form like any Change's.
- If you set the daughter's Word Order by hand, that's kept as a Grammar Exception, like any edit to its Grammar.

Carried Texts follow the Shift (see :ref:`carrying-a-text-into-daughters`). Words don't say yet whether they're the subject or the object,
so it works them out from their Parts of Speech, which you tick in the Shift's dialog: the **Verbs**, and the **Nouns and pronouns** that head the subject and object.
It starts with the parent's Parts of Speech named *verb*, and *noun* or *pronoun*. In each carried Sentence:

- The verb is the run of words whose Part of Speech is a verb, like *will eat*.
- If the old order has the subject and object on different sides of the verb, like SVO, each side is one of them, whatever words it has.
- If both are on one side, like SOV, that side is split between its two nouns. Other words stay with their noun:
  after it if the side starts with a noun, and before it if the side ends with one. So *the dog the bread eats* becomes *the dog eats the bread*.
  With just one noun, that side is the subject, as in *the dog sleeps*.
- Punctuation at the start and end stays put, so the full stop stays last.

A Sentence where that doesn't work keeps the parent's order: one with no verb, with two verbs apart, with a comma or other punctuation in the middle,
with three nouns or none where it needs two, or with words where the old order has none, like after the verb in SOV.
The Recalculation report says how many Sentences kept the old order and lists them, so you can edit them by hand.
A Sentence of one word, or one you edited by hand in the copy, is left alone.

Irregular Forms from history
----------------------------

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
- Recalculating again replaces the Irregular Forms it made before. Ones you made yourself, and Suppletion, are never touched,
  unless a Sporadic Leveling picks the Entry (see `Leveling`_).
  Editing one that came from Recalculating makes it yours, so it's kept from then on.
- Until you give the daughter its own Inflection rules, it has nothing to inflect with, so every inflected cell is kept as an Irregular Form.
  Add the rules, using the inherited Affixes, then Recalculate, and only the real irregulars are left.
- A cell that evolves into nothing is left regular.
- An Entry whose Form you've edited, so an Exception keeps it, inflects by the daughter's rules, and Recalculating keeps no Irregular Forms for it.
  The ones you made by hand stay. Remove the Exception and Recalculate to get the Irregular Forms back.
  Picking one of two parents' Competing Forms is different: the Entry takes that parent's Irregular Forms (see :ref:`competing-forms`).

Leveling
~~~~~~~~

Over time, languages often get rid of irregular forms, like English *foots* for *feet* in children's speech, or *helped* for the old *holp*.
A **Leveling** Change does this. (To make a word follow another Inflection Class's pattern instead, use Analogy: see `Moving words between Inflection Classes`_.)
Press **From Catalog** on the Sound Changes page and pick **Leveling**, or Analogical leveling, *irregular forms in a Paradigm become regular*.
It goes on the end of the link, shown as ``level``, and you can rename it, give it a Scope, move it, and turn it off like any other Change.
Its notation can't be rewritten, and Preview has nothing to show for it, since it doesn't change any Entry's Form.

Where it goes in the list matters, just like with Sound Changes.
At its place, every cell of each Entry's Paradigm goes back to what the rules make at that point, and the Changes after it run on that.

- After the Changes that made *føt*, it takes *føt* away, so the plural is *fot*, just what the daughter's rules make.
- Before them, there's nothing irregular yet, so it does nothing, and *føt* still comes out.
- A Change after it can make a new irregular plural, which is kept as usual.

Give it a Scope to level only some words, like one Inflection Class or the Entries with a Tag.
Irregular Forms you made yourself and Suppletion are left alone,
unless the Scope is **Sporadic** and picks that Entry: then they're taken off too, for as long as the Change is there.
An Entry whose Form you've edited is left alone, since it already inflects by the daughter's rules.
The status bar counts the Irregular Forms a Leveling takes off as removed. Turn it off and Recalculate to get them back.
