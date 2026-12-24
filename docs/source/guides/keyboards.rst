Keyboards and input methods
===========================

This guide covers typing in your own Script, in Wordweaver and in any other app.
Most Scripts are typed with a Keyboard Layout. A logography has too many symbols for that, so it's typed with an input method instead.
For the short version, see :ref:`Keyboard Layouts` in the User Guide.

.. contents:: In this guide
   :local:
   :depth: 2

Keyboard Layouts
----------------

Each Script has a Keyboard Layout, on the **Scripts** page under its Graphemes.

Pick a layer at the top: **Base** for keys on their own, **Shift**, **AltGr**, or **Shift+AltGr**.
On a Mac, AltGr is the Option key.
Then click a key on the keyboard and pick the Grapheme it types from the list under it.
Keys with a Grapheme are outlined. **Clear Key** puts a key back the way it was.

Keys you don't map keep typing what they do on a US keyboard, so numbers, punctuation, and the space bar still work.
On the AltGr layers, keys you don't map type nothing.
The key labeled **ISO**, between left Shift and Z, is only on ISO keyboards, like most European ones.
Removing a Grapheme takes it off every key it was on.

The **Name** is what the layout is called once it's installed. Leave it empty to use the Script's name.

A Keyboard Layout has 196 spots, 49 keys on each of the 4 layers, so it can't type every Logogram of a logography with hundreds of them.
For a Script a logography writes with, or one with more Graphemes than that, the card says so: a logography is typed with an input method,
which finds a Logogram by its reading. Use the Keyboard Layout for what you type often, like punctuation, and export the font so the Logograms show.

Suggested layouts
~~~~~~~~~~~~~~~~~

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
~~~~~~~~~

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
~~~~~~~~~~~~~~~~~~~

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
~~~~~~~~~~~~~~~~~~~~~~~~~~~~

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
~~~~~~~~~~~~~~~~~~~~~~~~~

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

.. _typing-a-logography:

Typing a logography
-------------------

A logography has hundreds of Logograms, too many for a key each, so it's typed the way Chinese is typed with pinyin:
type a **reading** of the word, then pick its Logogram from a list of candidates.

Every Logogram gets readings of its own, from its Entry:

* its **Form**, written in plain letters, like /ʔəˈŋa/ as ``qenga``;
* its **spelling** in another Orthography of the Language, like a Latin romanization, if you pick one;
* its **first Gloss**, like ``sun``. A leading "to" or article, and what's in brackets, are left out, so "to eat (food)" is ``eat``.

The **Input Method** card on the Orthographies page, under Entry Rules, lists every Logogram with its readings.
Tick or untick **Form** and **First Gloss**, and pick an Orthography under **Spelling in**, to choose which readings every Logogram gets.
To add your own, like an alternative spelling, pick a Logogram, type its readings separated by commas, and click **Set Readings**.
Readings are saved with the Project, and older Projects get the readings from the Form and the first Gloss.

A reading is typed with the letters a to z only, since the digits pick a candidate. Capitals, accents, spaces and punctuation are left out,
so ``Šárka`` is ``sarka``. IPA is written in letters with this table, and everything else, like length, stress and tone, is left out:

.. list-table::
   :header-rows: 1

   * - Typed as
     - IPA
   * - ``a``
     - ʌ, æ, ɐ, ɑ
   * - ``b``
     - ʙ, ɓ
   * - ``c``
     - ǀ, ǂ
   * - ``ch``
     - t͡ʃ, tʃ, t͡ɕ, tɕ
   * - ``d``
     - ɖ, ɗ
   * - ``dh``
     - ð
   * - ``dz``
     - d͡z
   * - ``e``
     - ɘ, ə, ɛ, ɜ
   * - ``er``
     - ɚ, ɝ
   * - ``f``
     - ɸ
   * - ``g``
     - ɡ, ɢ, ɠ, ʛ
   * - ``gh``
     - ɣ
   * - ``h``
     - ħ, ʕ, ɦ, ʜ, ʢ, ʰ
   * - ``hl``
     - ɬ
   * - ``hy``
     - ç
   * - ``i``
     - ɨ, ɪ
   * - ``j``
     - d͡ʒ, dʒ, d͡ʑ, dʑ, ɟ, ʄ
   * - ``kh``
     - χ
   * - ``l``
     - ɺ, ɮ, ɭ, ʟ, ɫ, ˡ
   * - ``ly``
     - ʎ
   * - ``m``
     - ɱ
   * - ``n``
     - ɳ, ɴ, ⁿ
   * - ``ng``
     - ŋ
   * - ``ny``
     - ɲ
   * - ``o``
     - ø, ɵ, ɤ, œ, ɞ, ɔ, ɶ, ɒ
   * - ``p``
     - ʘ
   * - ``q``
     - ʔ, ʡ, ǃ
   * - ``r``
     - ʀ, ɾ, ɽ, ʁ, ɹ, ɻ
   * - ``sh``
     - ʃ, ʂ, ɕ, ɧ
   * - ``t``
     - ʈ
   * - ``th``
     - θ
   * - ``ts``
     - t͡s
   * - ``u``
     - y, ʉ, ɯ, ʏ, ʊ
   * - ``v``
     - ⱱ, β, ʋ
   * - ``w``
     - ɰ, ɥ, ʷ
   * - ``wh``
     - ʍ
   * - ``x``
     - ǁ
   * - ``y``
     - ʝ, j, ʲ
   * - ``zh``
     - ʒ, ʐ, ʑ

Other letters keep their usual reading, except that a Gloss or a Latin spelling isn't IPA, so its ``y`` and ``j`` stay as they are.

In a text box written in the logography, like the words box on the Texts page with the logography picked, the **Read Back** box,
or the **Try it** box on the Input Method card, typing a reading shows its candidates under the cursor:

* Ones whose reading is exactly what you typed come first, then ones whose reading starts with it.
  Among those, the ones you've picked most often come first, then the ones with the shorter reading.
* **Space** picks the first candidate, and **1** to **9** pick that one. **↓** and **↑** move to another, and to the next page.
* **Enter** keeps the letters you typed, and **Escape** takes them out.
* **Backspace** takes a letter off the reading.

The Logogram goes in as its Private Use character, so it shows in the Script's font, and the Texts page reads it back as its Entry.
The button at the end of the box turns the input method off, to type plain letters, and on again.

Typing a logography in other apps
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

The Input Method card exports the readings for your system's own input methods, so you can type the Logograms anywhere with the Script's exported font.
Each export has its install steps, which Wordweaver shows after you save it. The candidates start in the same order as in Wordweaver.

* **Linux (fcitx5)** saves a table for fcitx5 and its ``.conf`` next to it. Turn the table into fcitx5's format with
  ``libime_tabledict name.fcitx5.txt name.main.dict`` (from the libime package, ``libime-bin`` on Debian and Ubuntu),
  copy ``name.main.dict`` into ``~/.local/share/fcitx5/table/`` and ``name.conf`` into ``~/.local/share/fcitx5/inputmethod/``,
  restart fcitx5 with ``fcitx5 -r``, and add it in Fcitx Configuration, with **Only Show Current Language** unticked.
* **Linux (IBus)** saves an ibus-table source. Turn it into a table with ``ibus-table-createdb -n name.db -s name.txt``,
  copy ``name.db`` into ``~/.local/share/ibus-table/byo-tables/``, run ``ibus restart``, and add it in IBus Preferences,
  or on GNOME in **Settings ▸ Keyboard ▸ Input Sources**, where it's under **Other**.
* **macOS (.inputplugin)** saves the table format macOS installs on its own, with no app to build.
  Double-click it, or copy it into ``~/Library/Input Methods``, log out and back in,
  then add it in **System Settings ▸ Keyboard ▸ Text Input**, with **Edit**, then **+**.
* **Windows (Rime)**: Windows' own input methods can't load a table of readings. Microsoft Pinyin and the Japanese IME's user dictionaries
  only take pinyin or kana readings, and a new input method would be a program you'd have to build and sign.
  So Windows gets the two plain-text files of Rime, a free input method that installs like any app (Weasel, from rime.im).
  Copy ``name.schema.yaml`` and ``name.dict.yaml`` into Weasel's User Folder, add ``name`` to the ``schema_list`` in ``default.custom.yaml``,
  and pick **Deploy**. The same files work with Rime on a Mac (Squirrel) and on Linux (ibus-rime or fcitx5-rime).

On the Scripts page, the Keyboard Layout card of a Script that a logography writes with says so, and **Open Input Method** goes to this card.
