Scripts and fonts
=================

This guide covers the **Scripts** page: designing your own symbols, building them from parts, and exporting them as a font.
For the short version, see :ref:`Scripts` in the User Guide.
To type with a Script, see :doc:`keyboards`.

A Script is a set of Graphemes, the written symbols a Language uses, plus the direction its text runs.
Scripts belong to the whole Project, so related Languages can share one, the way the Romance languages share the Latin alphabet.

.. contents:: In this guide
   :local:
   :depth: 2

Making a Script
---------------

Type a name and click **Add** to make an empty Script.
To set up a romanization quickly, pick a Unicode script under **Start from**, like Latin, Cyrillic, Greek, Hebrew, or Arabic, and click **Add from Preset**.
That fills in the script's basic letters and its writing direction. If you type a name first, the new Script gets that name.

Each Script has a **Direction**: left to right, right to left, or top to bottom.
The preview under it shows every Grapheme laid out that way.

Removing a Script also removes every Orthography that writes with it. Wordweaver asks first and names them.

Adding Graphemes
----------------

Add a Grapheme by its Unicode code point, written like ``U+0283``, ``0x283``, or just the character itself, like ``ʃ``.
The name is optional. Without one, the Grapheme takes its Unicode name, like "latin small letter esh".
Pick a Grapheme in the table to change its name or code point with **Update**, or take it out with **Remove**.
A Script with more than 40 Graphemes, like a logography, has a search box over the table: type part of a name, like a Logogram's Gloss,
a code point, like ``U+E01``, or the character itself, and the table shows only the Graphemes that fit, with how many it found.

Invented scripts
----------------

For a script of your own, use code points in a Unicode Private Use Area, like ``U+E000`` to ``U+F8FF``, and pick a **Font** that has your characters in it.
The Script's Graphemes are always shown in that font. A font that isn't installed on the computer is kept, and shows as "not installed".

You don't have to manage those code points yourself.
Add a Grapheme with a name and no code point, and it gets the next free one, starting at ``U+E000``.
When that area is full, it carries on in the Supplementary Private Use Area, from ``U+F0000``.

Once a Grapheme has a code point, it keeps it through every save and export, so text you've already typed keeps working with a newer font.
A removed Grapheme's code point isn't given to a new Grapheme, and two Scripts in a Project never get the same one, so their fonts can be installed side by side.
Code points you type yourself are never changed. Clearing the code point of a Private Use Grapheme keeps the one it has, and clearing any other gives it the next free one.

Drawing Glyphs
--------------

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

Made a mistake? Click **Undo** in the toolbar, or press Ctrl+Z, to take back the last change, and **Redo**, Ctrl+Shift+Z or Ctrl+Y, to put it back.
Every change is a step: adding, moving, or removing points, changing a segment, drawing a freehand shape or stroke,
turning a dial, and changing the spacing or guide lines. A whole drag is one step, so one wrong drag is one undo.
Undoing while the Pen is partway through a shape takes off its last point.
The history lasts until you close the editor. **Cancel** still throws away every change, and **Save** keeps the drawing as it is now.

Drawing freehand
~~~~~~~~~~~~~~~~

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
~~~~~~~~~~~~~~~~~~~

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
-----------------------

Guide lines help your Glyphs line up with each other.
There are five: the **ascender** (the top of the tallest Glyphs), the **cap height**, the **x-height**,
the **baseline** that every Glyph sits on, and the **descender** (the bottom of Glyphs that hang below the baseline).
Each Script has its own, and you change them under **Guide lines** beside the canvas.
The heights are in em units above the baseline, which is always at 0.
A new Script starts with an ascender of 800, a cap height of 700, an x-height of 500, and a descender of -200.

Each Glyph also has spacing, set under **Spacing**:

- The **Glyph width** is how far along the next Glyph starts. A new Glyph is 1000 units wide. (The **Width** dial for pen strokes is a different thing: it sets how thick the strokes are.)
- The **left side** is the gap before the shape. Changing it moves the shape sideways, and the width changes to keep the right side the same.
- The **right side** is the gap after the shape. Changing it changes the width.

The two solid lines on the canvas are where the Glyph starts and where the next one starts, and the dotted lines are the edges of the shape,
so the gaps between them are the side bearings. A side can be less than 0, so a shape can reach into the Glyph next to it.
The preview under them shows the Script's Glyphs next to each other with your changes, and the Script's preview on the Scripts page shows them the same way.
Guide lines and spacing are only kept when you click **Save**.

Building Graphemes from Components
----------------------------------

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
~~~~~~~~~~~~~~~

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
**Undo** and **Redo** work here too, with the same keys as in the Glyph editor, and a whole drag is one step.

If a composed Glyph needs a touch that moving and scaling can't give it, click **Draw by hand**.
The Glyph editor opens with the composed Glyph to start from, and once you save, that drawing is used instead.
It doesn't follow its Components any more until you open **Compose Glyph** again and click **Follow Components**.
Saving an empty drawing in the Glyph editor does the same.

Components that overlap are each filled on their own in the composed Glyph editor and in an exported font, but elsewhere in the app overlaps are cut out as holes, like overlapping shapes in one Glyph.

Script descent
--------------

Scripts evolve too: a picture of a road wears down into a sign, which becomes a letter in another Script.
Pick a Grapheme, and the **Source Grapheme** card says which Grapheme it evolved from, its source, and the chain back from there,
like *Evolved from ka (Runes) ← road (Pictures)*. It also lists the Graphemes that evolved from the picked one.

To give it a source, pick the Script it's in, which can be this Script or any other, pick the Grapheme, and click **Set Source**.
**Clear Source** takes it away. A Grapheme can't evolve from itself, even through others, so Wordweaver says so if you try.
If you remove a Grapheme, the ones that evolved from it no longer have a source.

.. _Deriving a Glyph:

Deriving a Glyph
~~~~~~~~~~~~~~~~

Once the source has a Glyph, click **Derive Glyph** to redraw the picked Grapheme's Glyph from it, the way its shape changed over time.
Write the steps one per line, in order, and the dialog shows the source and what the steps make of it:

- ``drop_strokes 2`` takes out the 2nd piece. Pieces are the drawn shapes and pen strokes, then any Bézier contours, counted from 1.
- ``simplify 20`` takes out drawn points within 20 em units of a straight line, so a wobbly line gets straighter.
- ``angular`` turns every curve into a straight line. After it, the Glyph is drawn with Bézier tools, not freehand.
- ``round 30`` fits the drawing 30 Smoothness smoother, so it has fewer, rounder curves.
- ``rotate 90`` turns it 90 degrees anticlockwise, about its middle.
- ``mirror`` flips it left to right, and ``mirror vertical`` upside down.
- ``scale 0.8`` makes it smaller, and ``scale 1 0.8`` only shorter.

``simplify`` and ``round`` need a Glyph drawn by hand. If a step doesn't fit, the dialog says why and **Derive** stays off.
Deriving replaces the picked Grapheme's Glyph, and its source stays as it was. A derived freehand Glyph can be drawn over and refitted like any other.

.. _exporting-a-font:

Exporting a font
----------------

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

Each glyph is named after its Grapheme, in plain letters, like ``water``. A name that apps would read as a different character,
like ``sun`` (☼) or ``one`` (1) for a Logogram named after its Gloss, gets its code point in front, like ``uniE000.sun``,
so text copied out of a PDF made with the font comes out as the Logogram, not as something else.

Holes and overlaps in a Glyph look the same in the font as in Wordweaver.
A Grapheme keeps its code point in every export, so text you've already typed keeps working with a newer font. Uninstall the old version before you install a new one.

The font is a TrueType font (``.ttf``), which works on every system, in browsers, and in PDFs.
Curves are turned into the kind TrueType uses, so they can move by up to one unit.
For a right-to-left Script, set the text direction to right to left in the app you type in, since Private Use Area characters run left to right on their own.
A top-to-bottom Script's font has vertical spacing for apps with vertical text layout.

Seeing your Glyphs
------------------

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
