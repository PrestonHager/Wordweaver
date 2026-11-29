.. _User Guide:

User Guide
==========

This section is work in progress. Changes are expected and current documentation is not stable.
If you would like to help us improve this documentation, see the `Contributing <contributing>`_ section for more.

Scripts
-------

A Script is a set of Graphemes, the written symbols a Language uses, plus the direction its text runs.
Scripts belong to the whole Project, so related Languages can share one, the way the Romance languages share the Latin alphabet.
Open the **Scripts** page from the sidebar to see and edit them.

Making a Script
^^^^^^^^^^^^^^^

Type a name and click **Add** to make an empty Script.
To set up a romanization quickly, pick a Unicode script under **Start from**, like Latin, Cyrillic, Greek, Hebrew, or Arabic, and click **Add from Preset**.
That fills in the script's basic letters and its writing direction. If you type a name first, the new Script gets that name.

Each Script has a **Direction**: left to right, right to left, or top to bottom.
The preview under it shows every Grapheme laid out that way.

Adding Graphemes
^^^^^^^^^^^^^^^^

Add a Grapheme by its Unicode code point, written like ``U+0283``, ``0x283``, or just the character itself, like ``ʃ``.
The name is optional. Without one, the Grapheme takes its Unicode name, like "latin small letter esh".
Pick a Grapheme in the table to change its name or code point with **Update**, or take it out with **Remove**.

Invented scripts
^^^^^^^^^^^^^^^^

For a script of your own, use code points in a Unicode Private Use Area, like ``U+E000`` to ``U+F8FF``, and pick a **Font** that has your characters in it.
The Script's Graphemes are always shown in that font. A font that isn't installed on the computer is kept, and shows as "not installed".

You don't have to manage those code points yourself.
Add a Grapheme with a name and no code point, and it gets the next free one, starting at ``U+E000``.
When that area is full, it carries on in the Supplementary Private Use Area, from ``U+F0000``.

Once a Grapheme has a code point, it keeps it through every save and export, so text you've already typed keeps working with a newer font.
A removed Grapheme's code point isn't given to a new Grapheme, and two Scripts in a Project never get the same one, so their fonts can be installed side by side.
Code points you type yourself are never changed. Clearing the code point of a Private Use Grapheme keeps the one it has, and clearing any other gives it the next free one.

Drawing Glyphs
^^^^^^^^^^^^^^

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
""""""""""""""""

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
"""""""""""""""""""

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
^^^^^^^^^^^^^^^^^^^^^^^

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
^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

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
