Texts and Interlinear Glosses in depth
======================================

This guide covers the **Texts** page: writing Sentences, carrying a Text into daughter Languages, and glossed examples for a paper.
For the short version, see :ref:`Texts` in the User Guide.

A Text is a story, a poem, or a set of examples written in one Language.
Open the **Texts** page from the sidebar to write Texts in the picked Language.
Type a name and click **Add** to start one. You can rename or remove it, and removing a Text with Sentences asks first.

.. contents:: In this guide
   :local:
   :depth: 2

Starting from a seed text
-------------------------

If you'd rather not make up a text, click **New Text from Seed…** next to **Add** and pick one of the passages that come with Wordweaver.
Each one shows how many Sentences it has, and the dialog says where it's from and why it's free to use:

- **First Sentences**: ten short everyday sentences, like "I see a dog.", for a brand new language. Written for Wordweaver, and released under CC0.
- **The North Wind and the Sun**: Aesop's fable in the English that the International Phonetic Association has used since 1912. Public domain.
- **The Sheep and the Horses**: Schleicher's fable from 1868, translated into English from his German. Public domain.
- **The Tower of Babel**: Genesis 11:1–9 in the King James Version, one Sentence per verse. Public domain, outside the United Kingdom.

Click **Add Text** to add a Text with that name, or with a number after it if you already have one.
Each Sentence starts with its English as the free translation and no words yet, so it shows as "(no words yet)".
Pick a Sentence, type its words in your Language, and click **Update**.

Then **Words You Need** lists the content words of the passage, like ``wind`` or ``cloak``, that no Entry has a Gloss for yet.
A Gloss matches whatever its case, and ignoring a note in brackets, so an Entry glossed ``warm (hot)`` from the Swadesh 100 counts for ``warm``.
Untick any you don't want, and click **Add** to add the rest as unfinished Entries, the same way seeding from a Concept List does,
then fill in their Forms on the **Lexicon** page. Click **Skip** to leave the Lexicon as it is.

.. _writing-sentences:

Writing Sentences
-----------------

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

.. _words-that-aren-t-in-the-lexicon:

Words that aren't in the Lexicon
--------------------------------

A word that doesn't match any Entry is marked with ⚠ and "Not in the Lexicon".
Pick it in the **Words** table, check its Form, type a Gloss, and click **Coin Entry** to add it to the Lexicon.
Every place you typed that word, in any Text, then uses the new Entry.

If you remove an Entry that a Text uses, the Lexicon warns you first.
Its words stay in the Text, marked as not in the Lexicon, so you can coin them again.

Reading a Text in an Orthography
--------------------------------

Use **Show in** to read the Text in IPA or in any of the Language's Orthographies. It starts on the primary one.
Each word is spelled from its inflected Form, and a ``?`` marks each Phoneme with no Spelling Rule.
Sentences with gaps or unknown words are shown in red, with a ⚠ line saying what's wrong.

.. _carrying-a-text-into-daughters:

Carrying a Text into daughters
------------------------------

To read the same story told centuries later, tick **Carry into daughter Languages** under a Text's name.
The next time you Recalculate a daughter, it gets a copy of the Text, with the same name, or with the parent's name added if the daughter already has a Text by that name.

- Each word of the copy is the daughter's Entry inherited from the word's Entry, so it's spelled with the daughter's Form after the Sound Changes.
- An inflected word keeps its Paradigm cell, matched in the daughter's Grammar by the names of its Grammatical Categories and Values, like *Number: plural*.
  If the daughter has no Value by that name, the word goes without it. If what's left isn't a cell of the word's Paradigm, it's marked with ⚠.
- A word with no inherited Entry in the daughter is marked with ⚠ as not in the Lexicon, written with its Form after the Sound Changes.
  Unknown words and punctuation are copied as they are.
- The free translation is copied.
- Orthographies aren't carried, so the copy is shown in the daughter's own Orthographies, or in IPA.

The copy says which Text it was carried from. Each time you Recalculate the daughter, its Sentences are rebuilt from the parent's, so editing the parent's Text reaches the copy.

- If you edit a Sentence in the copy, it's marked ✎ *Edited by hand*, and Recalculating keeps your edit, like an Exception.
  Pick it and click **Rebuild** to drop your edit, so the next Recalculation rebuilds it from the parent's.
  If the parent's Sentence is removed, your edited copy of it goes too.
- Sentences you add to the copy stay, after the carried Sentence they followed.
  A carried Sentence you remove or move comes back where the parent's Text has it, and removing the whole copy brings it back too.
  Rename the copy as you like: Recalculating keeps the name.
- The copy is carried too, so the story goes on into the daughter's own daughters. Untick it in the daughter to stop it there.
- A Word Order Shift on the link puts each carried Sentence's words in the daughter's order, like *the dog eats the bread* from *the dog the bread eats*
  (see :ref:`word-order-shifts`). Each link's Texts follow that link's Shifts.
- Carried words follow Grammatical Changes too:

  - After a Reanalysis, a word shows its new Morpheme breakdown in the Interlinear Gloss, like *am-fo* for a word that was one Root.
  - After a Fusion, a word whose cell used both Affixes uses the fused one, like *ed-tapi* for *ed-ta-pi*.
  - After a Grammaticalization, the word that became an Affix joins the word next to it, which takes the Affix:
    *ed kot* 'eat go' becomes *ed-kot* 'eat-FUT'. A suffix joins the word before it, and a prefix the word after it,
    or the other side if that word can't take it, like a noun when the Affix marks a Tense.
    With no word next to it that can take it, the word stays as it is, since it lives on in the daughter.
    If the word next to it already has an Affix for that Category, like a past *ed-ta*, or has no cell for it, the app can't tell what the word meant there.
    It's marked with ⚠ as not in the Lexicon, written the way the daughter says it, and the Recalculation report lists its Sentence
    under *Sentences with a word to fix* each time, until you fix it by hand.
- If you untick **Carry into daughter Languages** in the parent, remove the parent's Text, or detach the daughter, the copy becomes the daughter's own Text, with the Sentences it has then.
  Recalculating doesn't change it after that. Ticking the box again makes a new copy.

.. _interlinear-gloss:

Interlinear Gloss
-----------------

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

.. _interlinear-glosses-as-latex:

Interlinear Glosses as LaTeX
~~~~~~~~~~~~~~~~~~~~~~~~~~~~

To put examples in a paper, click **Copy as LaTeX** to copy the Sentence, or **Save .tex…** to save every Sentence of the Text,
spelled the way the view shows them. Each Sentence is one numbered example for the ``expex`` package:

.. code-block:: latex

    \ex
    \begingl
    \gla shati miranu. //
    \glb ʃat-i mira-nu //
    \glc cat-\textsc{pl} see-\textsc{pst}.\textsc{pl} //
    \glft ‘The cats saw.’ //
    \endgl
    \xe

- Put ``\usepackage{expex}`` in your preamble, and compile with XeLaTeX or LuaLaTeX, since the IPA line needs a Unicode engine
  and a font with IPA, like Charis SIL or Doulos SIL.
- Abbreviations like ``PST`` are in small caps, the way the Leipzig Glossing Rules print them. A person number in front, like the 3 in ``3SG``, isn't.
- Characters LaTeX treats specially, like ``%``, ``&``, and ``_``, are escaped, so they print as they are.
- A Script you made up has its Graphemes at Private Use code points, which LaTeX writes as ``\symbol{"E000}``.
  A comment at the top of the file says how to load the Script's font for the first line. Export the font first with **Export Font** on the **Scripts** page, and install it.

Wordweaver uses ``expex`` rather than ``gb4e``, the other common glossing package, because ``expex`` takes any number of lines with the free translation inside the same example,
and ``gb4e`` changes how ``^`` and ``_`` work, which can break other packages and IPA typed into the file.

.. _interlinear-glosses-as-pdf:

Interlinear Glosses as PDF
~~~~~~~~~~~~~~~~~~~~~~~~~~

To print or share examples, click **Save PDF…**. Every Sentence of the Text is ticked; untick the ones to leave out,
or click **None** and tick the few you want, then click **Export…** and pick where to save the PDF.
It's spelled the way the view shows the Sentences. Each Sentence is one numbered example:

.. code-block:: text

    (1)  shati    miranu.
         /ʃati/   /miranu/
         ʃat-i    mira-nu
         cat-PL   see-PST.PL
    ‘The cats saw.’

- The lines are the spelling, the word's whole Form in IPA, its Morphemes, and their Glosses, lined up word by word, with the free translation under them.
  When the Sentences are shown in IPA, the spelling already is the Form, so that line is left out.
- Abbreviations like ``PST`` are in small caps, by the same rule as the LaTeX export.
- Examples keep their number in the Text, so if you only export Sentences 1 and 3, they're still (1) and (3).
- A long Sentence wraps onto more rows, keeping each word's lines together.
- The PDF is set in Charis SIL, saved inside the PDF, like the printable dictionary.
  A first line in a Script you made up is set in the Script's own font, made from its Glyphs the way **Export Font** makes it, and saved inside the PDF too.
