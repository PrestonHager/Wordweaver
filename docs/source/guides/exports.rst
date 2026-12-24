Exports in depth
================

This guide says exactly what goes in each file the **File** menu exports.
For the short version, see :ref:`Exports` in the User Guide.

Interlinear Glosses are exported from the **Texts** page instead, as LaTeX or PDF. See :ref:`interlinear-glosses-as-latex` and :ref:`interlinear-glosses-as-pdf`.

.. contents:: In this guide
   :local:
   :depth: 2

Exporting a Lexicon as CSV
--------------------------

**File › Export Lexicon to CSV…** saves a spreadsheet with one row for each Definition, so an Entry with two meanings has two rows.
Its columns are the Entry's ID, its Form, the Definition's number, its Glosses, technical terms, description and Concept Reference, and the Entry's Tags.

When a cell has several values, like two Glosses, they're split by a semicolon.
A semicolon inside a value is written ``\;``, and a backslash is written ``\\``.

Exporting a Lexicon as LIFT
---------------------------

LIFT is the format SIL FieldWorks (FLEx), Lexique Pro, The Combine and other linguistics tools read.
Wordweaver writes LIFT 0.13, the version they all accept. In FieldWorks, use **File › Import › LIFT Lexicon**.

What goes in the file:

- Every Entry is one LIFT entry. Homophones stay separate entries, numbered as homographs, like *sat* 1 and *sat* 2.
- Its headword (the **lexical unit**) is its spelling in the primary Orthography.
  If the Language has no Orthography yet, or the Orthography can't spell the whole Form, the headword is the Form in IPA.
  An unfinished Entry has no headword.
- Its Form is its **pronunciation**, in IPA.
- Each Definition is a **sense**, so a word with Polysemy is one entry with several senses.
  Its Glosses are the sense's glosses, in the Project's Gloss Language, and its description is the sense's definition.
- The Part of Speech is on each sense, since that's where LIFT keeps it.
- Each Etymon is an **etymology**, with the Language it came from, the earlier Entry's Form, and its Glosses.
  Inherited words are marked ``proto``, Loanwords ``borrowed``, and Calques ``calque``.
  An Etymon whose earlier Entry has been removed is left out.
- Roots and Affixes are marked with their morph type, like ``root`` or ``suffix``, and words as ``stem``.

Text in your Language is tagged ``qaa-x-`` and the Language's name, like ``qaa-x-testish`` for spellings and ``qaa-fonipa-x-testish`` for IPA.
``qaa`` is the standard code for a language without one. FieldWorks asks which writing system each tag is when you import.
A spelling in a Script of your own is written with its Private Use code points, so install the Script's font (see :ref:`exporting-a-font`) to read it.

Each entry has an ID that stays the same every time you export, so importing a newer export into FieldWorks updates the entries you imported before, instead of adding them again.
The IDs come from the Language, so two different Projects never share them. A Project saved by an older version of Wordweaver gets its IDs the first time it's opened, so save it before you export.

Tags, technical terms, and Concept References aren't in the LIFT file yet. Use the CSV export for those.

Printable dictionary
--------------------

To print or share a Language's Lexicon, open the Language and click **File** → **Export Dictionary as PDF…**.
Write a short description of the Language for the title page, like who speaks it and where, pick what goes in, then click **Export…** and pick where to save the PDF.
Wordweaver keeps the description with the Language, so it's filled in next time.

The dictionary starts with a title page with the Language's name and description. It can have two directions, and each starts on a new page.
Under **Directions**, check either one or both:

- **Testish to English** lists every Entry by its spelling. Each one gets a paragraph like this one:

  .. code-block:: text

      shati /ʃati/ noun 1. cat. 2. small wild animal. From Proto-Testish /ʃata/ ‘cat’.

  - The headword is the Entry's spelling in the primary Orthography, in bold. Without an Orthography, it's the Form.
  - Then the Form in IPA, between slashes, and the Part of Speech in italics. An Affix without a Part of Speech shows its kind, like *suffix*.
  - Then the Definitions, numbered when there's more than one. Each has its Glosses, its technical terms in brackets, and its description.
  - Last, where the word came from: *From* a parent Language for an inherited Entry, or *Loanword from* and *Calque from* for a borrowed one.

  Entries are sorted by their spelling in the primary Orthography's Collation Order (see :ref:`collation-order`), or in the Script's
  Grapheme order when it doesn't set one, with a heading for each first letter. Homophones each get their own paragraph.

- **English to Testish** is the index, for looking up a word in your own language.
  Every Gloss is listed once, sorted alphabetically, ignoring capitals and accents, with the Entries it glosses after it:

  .. code-block:: text

      cat shati /ʃati/ noun; mau /mau/ noun

The sides are named after the Project's Gloss Language.

To make a themed word list, check Tags or Parts of Speech under the directions.
With Tags checked, only Entries with at least one of them go in. With Parts of Speech checked, only Entries with one of them go in.
With both, an Entry needs to pass both, like nouns tagged *animals*. The filters apply to both directions, and with nothing checked, every Entry goes in.
The dialog says how many Entries will go in.
Entries that don't have a Form yet, like ones seeded from a Concept List, are left out.

The PDF is set in Charis SIL, a font made for IPA, and the font is saved inside the PDF, so it looks the same on any computer and prints as it shows.

If the primary Orthography writes with a Script you drew Glyphs for, the headwords and letter headings show your Glyphs.
The Script's font, the same one **Export Font** makes, is saved inside the PDF too, so readers don't need to install it.
Graphemes you haven't drawn yet are set in Charis SIL, so a Grapheme with a code point like ``a`` still shows,
but one that only has a Private Use code point shows as an empty box until it has a Glyph.
Your font only has a regular style, so bold headwords in it look regular.

.. _grammar-sketch:

Grammar Sketch
--------------

A Grammar Sketch is a readable write-up of a Language to share, like with a friend or on a blog.
Open the Language and click **File** → **Export Grammar Sketch as PDF…**.

- Write a short description for the title page, the same one the printable dictionary uses.
- The list on the left has every section. Untick the ones you don't want, to make a short or a long version.
- Click a section to write your own notes for it on the right. They go under the section's heading, before the tables.
  Leave a blank line between paragraphs.

Click **Export…** and pick where to save the PDF.
Wordweaver keeps the sections you picked and your notes with the Language, so they're there next time, and saves them with the Project.

The Sketch starts with a title page, then the **Sound System**:

- **Phoneme Inventory**: the consonants and vowels laid out as IPA charts, with only the rows and columns your Language uses.
  Sounds the charts don't have, like affricates and clicks, are listed under them with what each one is.
- **Phoneme Classes**: every Class with Phonemes in it, with its label, like *Nasal N m n*.
- **Allophone Rules**: each rule's Phoneme, its Allophone, and where it applies, like */t/ [ɾ] Vowel _ Vowel*.
- **Suprasegmentals**: whether the Language uses Stress, and where it falls, its tones, and whether Phonemes can be long.
- **Phonotactics**: the Syllable Structures, each with an example syllable, the Phonotactic Constraints that are turned on,
  and up to 8 example words from the Lexicon, split into syllables with their meanings.
  The examples cover every Syllable Structure first, and words that break the Phonotactics are skipped.
  If no word in the Lexicon fits yet, it shows a few words the Phonotactics would make instead.

Then the **Grammar**:

- **Grammatical Categories**: the Parts of Speech, then each Category with its Values and their abbreviations, like
  *number singular (SG), plural (PL)*, and the Parts of Speech it applies to.
- **Word Order and Morphological Type**: the Word Order and Morphological Type you picked on the Grammar page, each in a sentence.
- **Sample Paradigms**: one Paradigm for each Inflection Class, using the first finished word in the Lexicon in that Class,
  laid out like the Paradigm on the Lexicon page. Each cell has the Form, after its spelling in the primary Orthography if there is one.
  Irregular Forms are marked with \*. Parts of Speech without Categories don't inflect, so they're left out,
  and only the first 4 Inflection Classes of each Part of Speech are shown.

Then **Writing**:

- **Orthographies**: each Orthography, the primary one first, with what kind of writing system it is and its Script.
  Its spelling table lists every Spelling Rule in order, with the sounds, how they're written, and where, like
  */s/ ss Vowel _ Vowel*, plus a Unit column when a rule spells a Syllable or a Vowel Mark.
  Words written with an Entry-level rule, like Logograms, are listed under it, up to 20 of them.
  Then come its capitalization and word breaks, and any punctuation it writes with its own Graphemes.

Then the **History**:

- **Descent**: the Language's parents, and any older ancestors further back.
  For each parent there's a numbered list of the Changes on the link from it, in the order they run, each with its notation,
  its kind (Sound, Semantic, Grammatical, or Syntactic), and the name and description you gave it on the Sound Changes page.
  Intermediate Stages show where they fall between the Changes. Changes you've turned off are left out, since Recalculation skips them.
  A Language with no parents says it has no recorded history.
- **Borrowings**: every Loanword and Calque in the Lexicon, with the Language and the word it came from,
  and whether it follows its source.

A section with nothing in it yet says so, like "Testish has no Allophone Rules yet.", so readers know it isn't missing.
Like the dictionary, the PDF is set in Charis SIL, with the font saved inside it.
Spellings in a Script with drawn Glyphs are set in that Script's own font, which is saved in the PDF too.
