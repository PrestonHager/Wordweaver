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

Removing a Script also removes every Orthography that writes with it. Wordweaver asks first and names them.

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

Suggested layouts
"""""""""""""""""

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
"""""""""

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

Exporting for Windows (.klc)
""""""""""""""""""""""""""""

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
"""""""""""""""""""""""""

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
^^^^^^^^^^^^^^^^^^^^^

Type a name, pick the Script it writes with, and click **Add**. Add a Script on the **Scripts** page first if there isn't one yet.
The first Orthography is the primary one. Pick another and click **Make Primary** to change that.
The primary Orthography's spelling is shown first everywhere.

Each Orthography has a **Writing System Type**: alphabet, abjad, abugida, syllabary, logography, or featural.
It's only a label that says how the Orthography uses its Script, and it doesn't change how anything is spelled.

Spelling Rules
^^^^^^^^^^^^^^

A Spelling Rule says how to write a Phoneme, or a sequence of Phonemes, with Graphemes.
Type the Phonemes in IPA, like ``ʃ`` or ``ts``, and the Graphemes to write them with, like ``sh`` or ``c``, and click **Add**.
Type Graphemes as the characters themselves, or as code points like ``U+E000`` for an invented script.
Leave the Graphemes empty for Phonemes that aren't written at all.

To spell a Form, Wordweaver goes through its Phonemes and uses the longest rule that fits at each point.
That's how digraphs work: with rules for ``t``, ``s``, and ``ts``, the Form /tsa/ is spelled with the ``ts`` rule, not ``t`` then ``s``.
If two rules spell the same Phonemes, the higher one in the table wins. Use the arrow buttons to move a rule up or down.

If you remove a Grapheme from its Script, the rules that write it are kept but shown in red, and they spell nothing until you fix them.

Gaps
^^^^

Under the rules, **Gaps** lists every Form in the Lexicon that the Orthography can't fully spell, and the Phonemes that had no rule.
In a spelling, a ``?`` marks each Phoneme that couldn't be spelled.
Add rules for those Phonemes to fill the gaps.

The **Lexicon** shows each Entry's spelling in every Orthography next to its Form, written like ⟨shala⟩, with the primary one first.
Hover over an Entry to see which Orthography each spelling is from.
