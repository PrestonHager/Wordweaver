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

You can also add a Grapheme with a name and no code point, for a symbol you'll draw later.
It's shown as not displayable until it has a code point or a Glyph.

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
