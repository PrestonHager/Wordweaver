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

A few templates are simpler than the real thing for now.
Dissimilation only looks at the sound right next to it, syncope can't tell which vowels are stressed,
compensatory lengthening needs one Change for each vowel, and tonogenesis drops the sound but can't add the tone yet.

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

Scripts
-------

A Script is a set of Graphemes, the written symbols a Language uses, plus the direction its text runs.
Scripts belong to the whole Project, so related Languages can share one, the way the Romance languages share the Latin alphabet.
Open the **Scripts** page from the sidebar to see and edit them.

Making a Script
~~~~~~~~~~~~~~~

Type a name and click **Add** to make an empty Script.
To set up a romanization quickly, pick a Unicode script under **Start from**, like Latin, Cyrillic, Greek, Hebrew, or Arabic, and click **Add from Preset**.
That fills in the script's basic letters and its writing direction. If you type a name first, the new Script gets that name.

Each Script has a **Direction**: left to right, right to left, or top to bottom.
The preview under it shows every Grapheme laid out that way.

Removing a Script also removes every Orthography that writes with it. Wordweaver asks first and names them.

Adding Graphemes
~~~~~~~~~~~~~~~~

Add a Grapheme by its Unicode code point, written like ``U+0283``, ``0x283``, or just the character itself, like ``ʃ``.
The name is optional. Without one, the Grapheme takes its Unicode name, like "latin small letter esh".
Pick a Grapheme in the table to change its name or code point with **Update**, or take it out with **Remove**.

Invented scripts
~~~~~~~~~~~~~~~~

For a script of your own, use code points in a Unicode Private Use Area, like ``U+E000`` to ``U+F8FF``, and pick a **Font** that has your characters in it.
The Script's Graphemes are always shown in that font. A font that isn't installed on the computer is kept, and shows as "not installed".

You don't have to manage those code points yourself.
Add a Grapheme with a name and no code point, and it gets the next free one, starting at ``U+E000``.
When that area is full, it carries on in the Supplementary Private Use Area, from ``U+F0000``.

Once a Grapheme has a code point, it keeps it through every save and export, so text you've already typed keeps working with a newer font.
A removed Grapheme's code point isn't given to a new Grapheme, and two Scripts in a Project never get the same one, so their fonts can be installed side by side.
Code points you type yourself are never changed. Clearing the code point of a Private Use Grapheme keeps the one it has, and clearing any other gives it the next free one.

Drawing Glyphs
~~~~~~~~~~~~~~

A Glyph is the drawn shape of a Grapheme.
Pick a Grapheme in the table and click **Draw Glyph**, or double-click it, to open the Glyph editor.
Once a Grapheme has a Glyph, the table shows it drawn from the Glyph instead of from its code point in the Script's font.

The editor shows the Script's guide lines across the canvas, with the baseline as a solid line.
Draw each shape as a closed outline:

- With the **Pen**, click to add a corner point. Click and drag to add a smooth point, pulling out its handles.
  Click the first point again, or press Enter, to close the shape.
- With **Select**, drag a point to move it, or drag a handle to bend the curve.
  Square points are on the outline, round points are cubic handles, and diamonds are quadratic control points.
- Pick a point and click **Line**, **Quadratic**, or **Cubic** to change the segment that starts there.
  A quadratic curve has one control point, and a cubic curve has two handles.
- Press Delete to remove the picked point, or click **Clear** to start over.

Shapes inside other shapes are cut out as holes, like the middle of an "o".
Click **Save** to keep the Glyph. Saving an empty drawing takes the Glyph away.

Drawing freehand
^^^^^^^^^^^^^^^^

You can also draw a Glyph by hand, with a mouse or a pen tablet, and the app fits it to smooth curves for you.
Pick **Freehand** and draw a closed shape on the em square. When you let go, the shape is closed and fitted to curves.
Sharp turns stay as corners, and everything between them is smoothed.
Draw more shapes the same way. A shape inside another is cut out as a hole, just like with the Pen.

The **Smoothness** dial under the canvas sets how much small wobble in your drawing is ignored.
Turn it up for cleaner shapes with fewer curves, or down to follow your hand more closely.
The fitted shapes change as you turn it, so you can pick the amount that looks right.

Wordweaver keeps your original drawing with the Glyph, so you can open it later and turn the dial again without redrawing.
To fix one spot, use **Select** and the segment buttons on the fitted shapes, like any other Glyph.
Turning the dial again fits the drawing from scratch, which replaces fixes like these, but it leaves shapes drawn with the Pen alone.

Drawing pen strokes
^^^^^^^^^^^^^^^^^^^

For scripts that look handwritten, pick **Stroke** and draw each line the way you'd write it with a pen.
When you let go, the line is fitted to smooth curves and drawn as wide as the **Width** dial says, with round ends and round corners.
Tap without moving to make a dot.

Strokes that cross or touch are joined into one shape, so where they overlap stays filled.
A stroke that goes all the way round, like an "o", leaves a hole in the middle.

Turn **Width** before you draw to pick how wide your strokes are, or turn it afterwards to make every stroke thicker or thinner.
**Smoothness** works on strokes just like on closed shapes.
Both dials refit your strokes from what you drew, so you never have to redraw them.

You can mix strokes with closed shapes and the Pen. A closed shape or Pen shape that overlaps a stroke cuts a hole in it, like any overlapping shapes.
Fixing a stroke's outline with **Select** works too, but turning a dial or drawing another stroke fits the strokes again and replaces those fixes.
Removing every point of a stroke's outline removes the strokes that made it.

Guide lines and spacing
~~~~~~~~~~~~~~~~~~~~~~~

Guide lines help your Glyphs line up with each other.
There are five: the **ascender** (the top of the tallest Glyphs), the **cap height**, the **x-height**,
the **baseline** that every Glyph sits on, and the **descender** (the bottom of Glyphs that hang below the baseline).
Each Script has its own, and you change them under **Guide lines** beside the canvas.
The heights are in em units above the baseline, which is always at 0.
A new Script starts with an ascender of 800, a cap height of 700, an x-height of 500, and a descender of -200.

Each Glyph also has spacing, set under **Spacing**:

- The **width** is how far along the next Glyph starts. A new Glyph is 1000 units wide.
- The **left side** is the gap before the shape. Changing it moves the shape sideways, and the width changes to keep the right side the same.
- The **right side** is the gap after the shape. Changing it changes the width.

The two solid lines on the canvas are where the Glyph starts and where the next one starts, and the dotted lines are the edges of the shape,
so the gaps between them are the side bearings. A side can be less than 0, so a shape can reach into the Glyph next to it.
The preview under them shows the Script's Glyphs next to each other with your changes, and the Script's preview on the Scripts page shows them the same way.
Guide lines and spacing are only kept when you click **Save**.

Building Graphemes from Components
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

A Grapheme can be built from other Graphemes in the same Script, called its Components.
That's how a Chinese character is built from radicals, a Hangul block from jamo, or an abugida syllable from a consonant and a vowel mark.

Pick a Grapheme in the table, and its Components show in the **Components** card below.
To add one, pick the Grapheme to use, its role, and its placement, and click **Add**.

- The **role** says what the Component hints at. A **Semantic Component** hints at meaning, a **Phonetic Component** hints at sound, and **Shape** is just part of how the Grapheme looks.
- The **placement** says where it sits: left, right, above, below, inside, around, or over the other Components.

Components are kept in order. Pick one to change its role and placement with **Update**, move it with the arrows, or take it off with **Remove**.
The same Component can be used more than once, like 木 twice in 林.
A Grapheme can't be built from itself, even through other Components, so those aren't offered.

The card also lists every Grapheme the picked one is a Component of, so you can see its family.
The **Built from** column in the Grapheme table shows each Grapheme's Components.
If you remove a Grapheme that's a Component of others, Wordweaver lists them and asks first, then takes it off them.

Composed Glyphs
^^^^^^^^^^^^^^^

A Grapheme built from Components gets its Glyph from theirs, so you draw each radical or jamo once and every Grapheme that uses it is drawn for you.
Once every Component has a Glyph, the table shows the composed Grapheme drawn from them. Until then, it shows from its code point,
and the **Components** card says which Components are still to draw.
When you change a Component's Glyph, every Grapheme built from it changes too, even through other Components, like 木 in 林 in 森.

Each Component's placement gives it a spot in the composed Glyph, in the em square from the descender to the ascender:

- **Left**, **Inside**, and **Right** Components share a row, side by side, with the left ones first.
- Each **Above** Component gets its own row over them, and each **Below** Component its own row under them, so a Hangul block like 한 is ㅎ left, ㅏ right, and ㄴ below.
- An **Around** Component fills the whole square, and the others go in the middle of it.
- An **Over** Component stays just where it was drawn, on top of the others, which suits marks drawn in place.

Each Component's Glyph is stretched to fill its spot.
To adjust it, pick the composed Grapheme and click **Compose Glyph**, or double-click it.
Pick a Component in the list or on the canvas, then drag it, or change **Move right**, **Move up**, **Width**, and **Height**.
The dotted box is the spot its placement gives it, and **Reset** puts it back.
**Glyph width** sets how far along the next Glyph starts.

If a composed Glyph needs a touch that moving and scaling can't give it, click **Draw by hand**.
The Glyph editor opens with the composed Glyph to start from, and once you save, that drawing is used instead.
It doesn't follow its Components any more until you open **Compose Glyph** again and click **Follow Components**.
Saving an empty drawing in the Glyph editor does the same.

Components that overlap are each filled on their own in the composed Glyph editor and in an exported font, but elsewhere in the app overlaps are cut out as holes, like overlapping shapes in one Glyph.

Exporting a font
~~~~~~~~~~~~~~~~

Once you've drawn some Glyphs, you can export the Script as a font, so you can install it and write with your script in other apps.
Pick the Script and click **Export Font**. The button is ready as soon as one Grapheme has a Glyph.

- **Font name** is the name apps list the font by. Leave it empty to name the font after the Script.
- **Version** is a number like ``1.000``. Raise it each time you export, like ``1.001``, so you can tell the fonts apart.
  ``1.2`` means ``1.200``.

Wordweaver keeps both with the Script, so they're filled in next time.
Click **Export…** and pick where to save the font. A short "How to install" text file is saved next to it, and the dialog shows the same steps:

- **Windows**: right-click the ``.ttf`` file and click **Install**.
- **macOS**: double-click the file, then click **Install** in Font Book.
- **Linux**: copy the file into ``~/.local/share/fonts``, then run ``fc-cache -f``.

What goes in the font:

- Every Grapheme with a Glyph, on its code point, with its width and side spacing. Graphemes without a Glyph are left out, and the dialog lists them.
- Composed Graphemes, as their own glyphs with their composed shape, so they look right in any app.
  In the font, Components that overlap are filled where they cross, the way the composed Glyph editor shows them.
- The Script's guide lines, which set the font's x-height, cap height, and line spacing.
- A space, unless you've drawn one yourself.

Holes and overlaps in a Glyph look the same in the font as in Wordweaver.
A Grapheme keeps its code point in every export, so text you've already typed keeps working with a newer font. Uninstall the old version before you install a new one.

The font is a TrueType font (``.ttf``), which works on every system, in browsers, and in PDFs.
Curves are turned into the kind TrueType uses, so they can move by up to one unit.
For a right-to-left Script, set the text direction to right to left in the app you type in, since Private Use Area characters run left to right on their own.
A top-to-bottom Script's font has vertical spacing for apps with vertical text layout.

Seeing your Glyphs
~~~~~~~~~~~~~~~~~~

Once a Grapheme has a Glyph, Wordweaver draws it from the Glyph everywhere it writes with the Script, so you don't have to install a font to see your script:

- the spellings next to each Entry in the **Lexicon**, and in the Paradigm table, which spells each cell in the primary Orthography,
- the **Spelling** column of an Orthography's rules and Entry Rules, its written punctuation marks and the preview under them, the Gaps list, and the words you read back,
- the Sentences on the **Texts** page, the **Word** column, and the first line of the Interlinear Gloss.

Graphemes without a Glyph are shown from their code point in the Script's font, as before, and a composed Grapheme shows once every Component has a Glyph.
Glyphs are as tall as the text around them, spaced by their widths, and follow the light and dark themes.
A right to left Script reads right to left, and a top to bottom Script is written across, since a line in a list or table only goes one way.
When you change a Glyph, every page shows the new one straight away.

Boxes you type a Script's Graphemes in, like **Read Back** and the word separator, and the Grapheme pickers on the **Scripts** page,
can only show text, so Wordweaver loads your Glyphs as a font while it runs (the same font **Export Font** makes) and shows them in it.
It's made again whenever your Glyphs change. Tooltips still show the Graphemes' code points in the Script's font.

Keyboard Layouts
~~~~~~~~~~~~~~~~

A Keyboard Layout lets you type a Script in any app on your computer, not just in Wordweaver.
Each Script has one, on the **Scripts** page under its Graphemes.

Pick a layer at the top: **Base** for keys on their own, **Shift**, **AltGr**, or **Shift+AltGr**.
On a Mac, AltGr is the Option key.
Then click a key on the keyboard and pick the Grapheme it types from the list under it.
Keys with a Grapheme are outlined. **Clear Key** puts a key back the way it was.

Keys you don't map keep typing what they do on a US keyboard, so numbers, punctuation, and the space bar still work.
On the AltGr layers, keys you don't map type nothing.
The key labeled **ISO**, between left Shift and Z, is only on ISO keyboards, like most European ones.
Removing a Grapheme takes it off every key it was on.

The **Name** is what the layout is called once it's installed. Leave it empty to use the Script's name.

Suggested layouts
^^^^^^^^^^^^^^^^^

You don't have to start from an empty keyboard. Pick an Orthography under **Suggest from** and click **Suggest Layout**.
Wordweaver spells your Lexicon in that Orthography to see which Graphemes are most common, then puts each Grapheme on the key it looks or sounds most like:

* A Grapheme that's a Latin letter goes on its own key, and one with an accent goes on the key of its plain letter, so ``š`` goes on S.
* Otherwise it goes by the Phonemes the Orthography's Spelling Rules write with it, so a Grapheme for /θ/ goes on T and one for /ʃ/ on S.
* Otherwise it goes by its name: Cyrillic ``ж`` ("zhe") goes on Z, and an invented Grapheme named "tinco" on T.
* When two Graphemes want the same key, the more common one gets the base layer, and the other gets Shift, then AltGr, then Shift+AltGr.
  A capital goes on Shift above its small letter, like on a US keyboard.
* Graphemes that aren't like any key fill the free letter keys, the home row first, then the top and bottom rows, then the same on Shift.
  The AltGr layers can use every key but the space bar.

On Base and Shift, only the letter keys are filled, so numbers and punctuation keep working, unless a Grapheme is like one, like a glottal stop on the apostrophe key.
The same Orthography and Lexicon always give the same layout. If there's no Orthography for the Script, pick **The Graphemes alone**, and it goes by their characters and names.

If the layout already has keys, Wordweaver asks first. **Keep My Keys** leaves every key and dead key you've set alone and only fills the free keys, and Graphemes that already have a key don't get another.
**Replace All** clears every key and dead key first. The layout's name is kept either way.
The suggestion is a normal layout, so you can change any key afterwards.

Dead keys
^^^^^^^^^

A dead key types nothing when you press it. Instead it changes what the next key types, so you can type a mark, like an abugida vowel sign, before the Grapheme it goes with.

1. Pick a key and a layer, and give the key a Grapheme if you like. It doesn't need one: an unmapped key can be dead too, as long as it types something on that layer.
2. Click **Dead Key**. The key gets a dot in its corner.
3. Click **Following Keys**. The keyboard now shows what each key types right after the dead key.
4. Pick a key, on any layer, and pick the Grapheme it should type after the dead key. **Clear Key** takes it away again.
5. Click **Done** to go back.

A key you don't set types the dead key's own Grapheme and then its own, the same as without the dead key, and the space bar types just the dead key's own Grapheme.
Click **Dead Key** again to make it a normal key. That forgets what its following keys type.
Taking a dead key's Grapheme away, with **Clear Key** or **Nothing**, makes it a normal key too.

Each system handles dead keys a little differently:

* **macOS** can do everything.
* **Windows** dead keys can only use characters up to U+FFFF, so a dead key, a following key, or a result in Supplementary Private Use Area-A (U+F0000 and up) is left out.
  Windows also goes by what a following key types, not which key it is, so two keys that type the same Grapheme get the same result.
* **Linux** has no dead keys for any character, so they're saved in a second file, an XCompose file, next to the XKB file. It has the same "same Grapheme, same result" rule as Windows.

When an export has to leave something out, Wordweaver says what after you save it.

Exporting for macOS
^^^^^^^^^^^^^^^^^^^

Click **Export for macOS (.keylayout)** and pick where to save the file. Wordweaver then shows how to install it:

1. Copy the ``.keylayout`` file into ``~/Library/Keyboard Layouts``. In Finder, pick **Go ▸ Go to Folder** and type that path.
   Use ``/Library/Keyboard Layouts`` instead to install it for everyone on the Mac.
2. Log out and back in.
3. Open **System Settings ▸ Keyboard ▸ Text Input**, click **Edit**, then **+**, and add your layout. It's usually under **Others**.
4. Pick it from the input menu in the menu bar to type with it.

Install your Script's font too, so the characters show up.
While you hold Command or Control, keys type the usual US letters, so shortcuts like Command-C keep working.
Apple's own ISO keyboards send each other's codes for the key left of 1 and the ISO key, so on those keyboards what you put on those two keys comes out swapped.

Exporting for Windows (.klc)
^^^^^^^^^^^^^^^^^^^^^^^^^^^^

Click **Export for Windows (.klc)** and pick where to save the file.
It's a source file for Microsoft Keyboard Layout Creator (MSKLC), a free tool from Microsoft that turns it into an installer:

1. Install Microsoft Keyboard Layout Creator.
2. Open the ``.klc`` file in it with **File ▸ Load Source File**.
3. Pick **Project ▸ Build DLL and Setup Package**. It makes a folder with ``setup.exe`` in it.
4. Run ``setup.exe``, then sign out and back in.
5. Your layout shows up under **English (United States)** in **Settings ▸ Time & Language ▸ Language & Region**. Switch to it with **Windows+Space**.

AltGr is the right Alt key, or Ctrl+Alt.
While you hold Ctrl, keys still work as shortcuts, like Ctrl+C.
A Script has no Windows language of its own, so the layout is installed as an English (United States) one.

Exporting for Linux (XKB)
^^^^^^^^^^^^^^^^^^^^^^^^^

Click **Export for Linux (XKB)** and pick where to save the file.
It's an XKB symbols file, named after the layout in lowercase, like ``tengwar``, with no extension:

1. Copy it into ``/usr/share/X11/xkb/symbols/``, for example with ``sudo cp tengwar /usr/share/X11/xkb/symbols/``.
   On Wayland you can copy it into ``~/.config/xkb/symbols/`` instead, which doesn't need ``sudo``.
2. To type with it right away on X11, run ``setxkbmap tengwar``. Run ``setxkbmap us`` to go back.
3. On GNOME, add it to your input sources with
   ``gsettings set org.gnome.desktop.input-sources sources "[('xkb', 'us'), ('xkb', 'tengwar')]"``,
   then log out and back in. Switch layouts with **Super+Space**.

AltGr is the right Alt key. The layout won't show up in your desktop's list of layouts, since that list only has the ones Linux ships with.

If the layout has dead keys, Wordweaver saves them next to the XKB file as an XCompose file, like ``tengwar.XCompose``:

4. Copy it to ``~/.XCompose``, or add its lines to the end of the one you have, then log out and back in.

Most apps read ``~/.XCompose``, on both X11 and Wayland. An app that doesn't types a dead key's own Grapheme straight away.
The file starts with ``include "%L"``, so the compose sequences your language already has keep working.

Orthographies
-------------

An Orthography is how one Language writes its Forms in one of the Project's Scripts.
A Language can have several, like a native script and a romanization, and one of them is marked as primary.
Two Languages can write with the same Script and still spell things their own way.
Open the **Orthographies** page from the sidebar to edit the picked Language's Orthographies.

Making an Orthography
~~~~~~~~~~~~~~~~~~~~~

Type a name, pick the Script it writes with, and click **Add**. Add a Script on the **Scripts** page first if there isn't one yet.
The first Orthography is the primary one. Pick another and click **Make Primary** to change that.
The primary Orthography's spelling is shown first everywhere, and it's the one the Paradigm table spells each cell in.

Each Orthography has a **Writing System Type**: alphabet, abjad, abugida, syllabary, logography, or featural.
It's only a label that says how the Orthography uses its Script, and it doesn't change how anything is spelled.

Spelling Rules
~~~~~~~~~~~~~~

A Spelling Rule says how to write a Phoneme, or a sequence of Phonemes, with Graphemes.
Type the Phonemes in IPA, like ``ʃ`` or ``ts``, and the Graphemes to write them with, like ``sh`` or ``c``, and click **Add**.
Type Graphemes as the characters themselves, or as code points like ``U+E000`` for an invented script.
Leave the Graphemes empty for Phonemes that aren't written at all.

To spell a Form, Wordweaver goes through its Phonemes and uses the longest rule that fits at each point.
That's how digraphs work: with rules for ``t``, ``s``, and ``ts``, the Form /tsa/ is spelled with the ``ts`` rule, not ``t`` then ``s``.
If two rules spell the same Phonemes, the higher one in the table wins. Use the arrow buttons to move a rule up or down.

A rule can also say **Where** it applies, so one Phoneme can be spelled differently in different places.
Pick what has to come right before the Phonemes and right after them: anything, the word edge (``#``), a Phoneme Class, or a Phoneme.
This is the same notation as Allophone Rules. For example, with a rule /s/ → ``s`` and a rule /s/ → ``ss`` where Vowel _ Vowel,
the Form /asa/ is spelled ``assa`` and /sat/ is spelled ``sat``.
The longest rule still wins first. Among rules for the same Phonemes that fit, the one that says more about where it applies wins,
so a rule with both sides set beats a rule with one side, which beats a rule for anywhere. Only then does the order in the table matter.
If no rule fits a Phoneme in some place, like when its only rule is for between vowels, that spot is a gap.

If you remove a Grapheme from its Script, the rules that write it are kept but shown in red, and they spell nothing until you fix them.
If you remove a Phoneme or Phoneme Class that a rule's context names, the rule is shown in red and spells nothing too.
Give it a new context before you save, since a rule whose context is gone isn't saved, just like an Allophone Rule.

Abjads
~~~~~~

An abjad writes consonants and leaves most vowels out.
Set the Writing System Type to abjad, and click **Leave Out Vowels** to add a rule that writes nothing for each vowel that doesn't have a rule yet.
You can also add one by hand: type the Phoneme and leave the Graphemes empty.
Phonemes left out like this aren't gaps. They're spelled, just with nothing.
Add rules with a context for the places where a vowel is written after all, like /a/ → ``ا`` where # _ for a vowel at the start of a word.

Syllabaries and abugidas
~~~~~~~~~~~~~~~~~~~~~~~~

The box before the Phonemes picks what a rule matches. Most rules are **Phonemes** rules, which write their Phonemes wherever they are.

A **Syllable** rule writes a whole syllable, which is how you build a syllabary, like ``ka`` → か.
Wordweaver splits each Form into syllables with the Language's Syllable Structures from the **Phonotactics** page,
so add those first. Syllable rules are tried before Phonemes rules at the start of each syllable, and the longest one that fits wins.
A syllable rule can also write just the start of a syllable, and Phonemes rules write the rest, like ``ka`` → か and ``n`` → ん for /kan/.
In an Orthography with syllable rules, each syllable is spelled on its own, and a syllable nothing can spell shows up as one gap, like "no rule for /tu/".
New rules start as Syllable rules when the Orthography's Writing System Type is syllabary.

A **Vowel mark** rule is for an abugida like Devanagari, where each consonant letter carries a vowel and other vowels are marks on it.
Add Phonemes rules for the consonant letters, and for the vowels on their own, like ``i`` → इ. Then add a Vowel mark rule for each vowel's mark, like ``i`` → ि.
The mark is used when the vowel comes right after a consonant in the same syllable, so /ki/ is written कि. Anywhere else, like at the start of a word, the vowel's own letter is used.
For the inherent vowel, which the consonant letter already carries, add a Vowel mark rule with no Graphemes, like ``a`` → nothing, so /ka/ is just क.
A Form that doesn't fit the Syllable Structures is still spelled: syllable rules don't fit anywhere in it, and a vowel mark goes on any vowel right after a consonant.
Contexts (**Where**) work for Syllable and Vowel mark rules too. They look at the whole Form, so ``#`` is the edge of the word, not of the syllable.

Entry Rules and logographies
~~~~~~~~~~~~~~~~~~~~~~~~~~~~

A logography writes whole words, not sounds. Under the Spelling Rules, **Entry Rules** lets you give an Entry its own Graphemes, like a logogram.
Pick the Entry (type to find it), type its Graphemes, like ``U+E000``, and click **Add**.
An Entry Rule always wins over the Spelling Rules, so an Entry with its own logogram is spelled with it, even when the Spelling Rules could spell its Form.
Each Entry can have one Entry Rule per Orthography. Pick a row to change its Graphemes with **Update**, or click **Remove** to spell the Entry by its sound again.

A word built from Morphemes, with no Entry Rule of its own, is written with its Morphemes' Entry Rules in order, as long as every one of them has one.
Otherwise it's spelled by its sound.

An Entry without an Entry Rule falls back to the Spelling Rules. In a logography with no Spelling Rules at all, it's listed under **Gaps**, so you can see which words still need a logogram.
Removing an Entry from the Lexicon also removes its Entry Rules. If you remove a Grapheme an Entry Rule writes, the rule is shown in red and the Entry is spelled by its sound until you fix it.

Blocks and featural scripts
~~~~~~~~~~~~~~~~~~~~~~~~~~~

A featural script like Hangul writes each sound with its own letter, then packs a syllable's letters into one block, so ㄱ + ㅏ + ㄴ is written 간.
To do that, first build the blocks on the **Scripts** page: add each block as a Grapheme with its code point, and give it the letters as Components,
in order, with their placements, like ㄱ on the left, ㅏ on the right, and ㄴ below.
Then add Spelling Rules for the letters in the Orthography, like ``k`` → ㄱ, as for an alphabet.

Under **Blocks**, each **Composition Rule** is one layout a block can have, like Left + Right + Below.
Pick a placement for each of the syllable's Graphemes (two to four of them) and click **Add**, or click **Use the Script's Layouts** to add a rule for every layout the Script's blocks are built in.
The table shows how many of the Script's blocks each layout has.

Once an Orthography has a Composition Rule, each syllable is spelled on its own with the Spelling Rules, then written as one block:
the block whose Components are the syllable's Graphemes, in order, with a rule's placements.
The roles of the Components don't matter, but the placements do, so for Hangul you'd add both Left + Right (가) and Above + Below (고).
If two rules both find a block for the same letters, the higher one in the table wins.

- A syllable with no matching block is a gap, and **Gaps** says "no block for /sa/ (ㅅ + ㅏ)". Build the block, or add a rule for its layout, to fill it.
- A syllable written with one Grapheme isn't composed, so a Syllable rule can still write a whole block itself, like a syllable with no Onset written ``a`` → ㅇ + ㅏ, which then becomes 아.
- A Form that doesn't fit the Syllable Structures is composed as one block.
- Entry Rules still win, and their Graphemes aren't composed.

Conventions
~~~~~~~~~~~

Under the rules, **Conventions** says how Texts are written in the Orthography.
They don't change how a Form is spelled, only how a Sentence is written out on the **Texts** page.

- **Capitalization** is **Off**, or **Start of a Sentence** to give the first word a capital, like *Shati mira.*
  Only the word's first Grapheme changes, so ⟨sh⟩ becomes ⟨Sh⟩.
  A letter is capitalized only if its capital is in the Script too, so Scripts without case, like Hebrew, Arabic,
  or an invented script in Private Use code points, are left as they are. The card says so.
- **Between words** is a **Space**, a **Separator**, or **Nothing**.
  For a separator, type its Grapheme, like ``·``, and click **Set**. It goes between two words,
  but not next to punctuation, since the mark already splits the words. Pick **Nothing** for scripts written without breaks.
- **Punctuation** lists the marks written with Graphemes of their own. Type the mark as you type it in Sentences, like ``?``,
  and the Graphemes to write it with, like ``;`` for Greek, and click **Set**. Leave the Graphemes empty to leave the mark out.
  Marks that aren't in the table are written as typed.

Under the table, the first Sentence of the Language's Texts is written out with the conventions, so you can check them.
You still type Sentences with spaces between words and the marks as you usually type them.
If you remove a Grapheme the conventions use, the separator falls back to a space and the mark is written as typed until you fix it.

Gaps
~~~~

Under the rules, **Gaps** lists every Form in the Lexicon that the Orthography can't fully spell, and the Phonemes, or syllables, that had no rule.
In a spelling, a ``?`` marks each Phoneme, or syllable, that couldn't be spelled.
Add rules for those Phonemes to fill the gaps.

The **Lexicon** shows each Entry's spelling in every Orthography next to its Form, written like ⟨shala⟩, with the primary one first.
Hover over an Entry to see which Orthography each spelling is from.

Reading Text Back
~~~~~~~~~~~~~~~~~

**Read Back** turns text written in the Orthography back into the Forms it spells.
Type or paste the text and click **Read**. Each word is read on its own, and words are split at spaces and at punctuation the Script doesn't have.
The Orthography's **Conventions** are undone too: its separator and the Graphemes it writes punctuation with split words, and with capitals on, a capital at the start of a word is read as its small letter. A Grapheme a Spelling Rule writes is always read as itself.
A block written by a **Blocks** rule is split into its Components and read as one syllable. A block whose layout has no rule is only read if a Spelling Rule writes it.
Type Graphemes as the characters themselves, or as code points like ``U+E000``.

Reading back isn't always one-to-one, so each word lists every Form that spells it:

- With rules /ʃ/ → ``sh``, /s/ → ``s``, and /h/ → ``h``, the word ``shak`` could be /ʃak/ or /shak/.
- In an abjad, the vowels aren't written, so ``kt`` could be /kt/, /kata/, /kit/, and many more.
- If two rules write the same Graphemes, either Phoneme could be behind them.

Under the Forms, Read Back says where the word is ambiguous, like "⟨sh⟩ can be read as /ʃ/ or /sh/".
Forms that an Entry in the Lexicon has come first, with the Entry's Gloss. Then come Forms that fit the Phonotactics,
if the Language has Syllable Structures, then the Forms that leave the fewest Phonemes unwritten.
A Form is only listed if spelling it gives back exactly the same text, so contexts are respected:
with a rule that writes /s/ as ``ss`` between vowels, ``assa`` reads as /asa/ (or /assa/), but ``asa`` can't be read.

An abjad word can have thousands of readings, so Read Back stops after the first 200, starting with the ones that leave the fewest Phonemes out.
Lexicon Entries are always found, however many readings there are.

When a word can't be read, Read Back says where it stopped: a character that isn't a Grapheme in the Script,
a Grapheme no Spelling Rule writes, or a spot where the rules that write it don't fit.

Texts
-----

A Text is a story, a poem, or a set of examples written in one Language.
Open the **Texts** page from the sidebar to write Texts in the picked Language.
Type a name and click **Add** to start one. You can rename or remove it, and removing a Text with Sentences asks first.

Writing Sentences
~~~~~~~~~~~~~~~~~

Type a Sentence's words in the first box, and what it means in the **Free translation** box, then click **Add** or press Enter.
Type each word in IPA, like ``ʃati``, or spelled in the Orthography you're viewing, like ``shati``.
Wordweaver links each word to an Entry in the Lexicon, or to one of its inflected forms from its Paradigm.
So ``ʃati`` can be the plural of the Entry /ʃat/, and the Sentence shows it as a plural even if you later change the Grammar's rules.
Punctuation, like ``.``, ``,``, ``¿``, or ``«``, is kept as it is.

Pick a Sentence to change it. Its words and translation go back in the boxes, and **Update** saves your changes.
Use the arrow buttons to move it up or down, and **Remove** to take it out.
**New Sentence** clears the boxes so you can type another.

Under the boxes, **Words** shows each word of the picked Sentence, with its Form, its Entry's Glosses, and the Values of the inflected form, like ``PL``.
If a word could be more than one Entry, like two Homophones, pick it in the table and choose which one it is.

Words that aren't in the Lexicon
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

A word that doesn't match any Entry is marked with ⚠ and "Not in the Lexicon".
Pick it in the **Words** table, check its Form, type a Gloss, and click **Coin Entry** to add it to the Lexicon.
Every place you typed that word, in any Text, then uses the new Entry.

If you remove an Entry that a Text uses, the Lexicon warns you first.
Its words stay in the Text, marked as not in the Lexicon, so you can coin them again.

Reading a Text in an Orthography
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Use **Show in** to read the Text in IPA or in any of the Language's Orthographies. It starts on the primary one.
Each word is spelled from its inflected Form, and a ``?`` marks each Phoneme with no Spelling Rule.
Sentences with gaps or unknown words are shown in red, with a ⚠ line saying what's wrong.

Interlinear Gloss
~~~~~~~~~~~~~~~~~

Pick a Sentence to see it as an **Interlinear Gloss**, the layout linguists use for examples.
Each word gets a column with three lines, and the free translation goes underneath in quotes:

.. code-block:: text

    shati   miranu.
    ʃat-i   mira-nu
    cat-PL  see-PST.PL
    ‘The cats saw.’

- The first line is the Sentence spelled in the Orthography picked in **Show in**, or in IPA, with that Orthography's **Conventions**:
  its capitals and punctuation show in the word columns too, and its word break goes between them in the first line.
- The second line splits each word into its Morphemes, in IPA, with a hyphen between them.
- The third line glosses each Morpheme. A Root uses its first Definition's first Gloss, and an inflectional Affix uses the
  abbreviations of the Values it marks, like ``PL``. When one Affix marks several Values, they're joined with a period, like ``PST.PL``.
  You can change a Value's abbreviation on the **Grammar** page.
- A Value with no Affix of its own, like an unmarked singular, goes on the Root's Gloss with a period, like ``cat.SG``.
  An Irregular Form isn't split, so all its Values go there too, like ``go.PST``.
- A Value made by a Root change goes on with a backslash, like ``sing\PST``, and an infix goes in angle brackets, like ``s<um>ulat`` over ``write<AV>``.
- A circumfix is glossed on both sides of what it wraps, like ``ge-spil-t`` over ``PTCP-play-PTCP``. One that isn't split into its two parts yet leaves the word whole.
- A word built from Morphemes is split into them, like ``u-sol`` over ``not-sun``, as long as their Forms still add up to the word's Form.
- A word that isn't in the Lexicon shows as typed, with ``?`` for its Gloss, in red.

Click **Copy** to copy the Interlinear Gloss as plain text, with the columns lined up for a fixed-width font.
