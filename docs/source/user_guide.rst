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

Keyboard Layouts
^^^^^^^^^^^^^^^^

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

Exporting for macOS
"""""""""""""""""""

Click **Export for macOS (.keylayout)** and pick where to save the file. Wordweaver then shows how to install it:

1. Copy the ``.keylayout`` file into ``~/Library/Keyboard Layouts``. In Finder, pick **Go ▸ Go to Folder** and type that path.
   Use ``/Library/Keyboard Layouts`` instead to install it for everyone on the Mac.
2. Log out and back in.
3. Open **System Settings ▸ Keyboard ▸ Text Input**, click **Edit**, then **+**, and add your layout. It's usually under **Others**.
4. Pick it from the input menu in the menu bar to type with it.

Install your Script's font too, so the characters show up.
While you hold Command or Control, keys type the usual US letters, so shortcuts like Command-C keep working.
Apple's own ISO keyboards send each other's codes for the key left of 1 and the ISO key, so on those keyboards what you put on those two keys comes out swapped.
