Building a Lexicon
==================

This guide covers everything about the words of a Language: Entries and their meanings, starting from a Concept List,
the Word Generator, and words borrowed from other Languages.
For the short version, see :ref:`Lexicon` in the User Guide.

.. contents:: In this guide
   :local:
   :depth: 2

The Lexicon page
----------------

Along the top of the **Lexicon** page are **Manage Tags**, **Borrow**, **Calque**, **Seed…**, and **Add Entry**.
Under them is the list of Entries, with a search box and filters, and **Edit**, **Remove**, and **Derive…** for the picked Entry.
Under the list is the picked Entry's **Paradigm**.
An empty Lexicon shows *No Entries yet* instead.

Each Entry in the list shows its Form, its spelling in each Orthography, its Part of Speech, its Glosses, and its Tags, like
*/ʃat/ ⟨shat⟩ (noun)  cat  [animals]*.
A Root says *(Root)*, an Affix says what kind it is, like *(Suffix: -i)*, and a word built from Morphemes shows them, like *= ʃat + -i*.
Hover over an Entry to see its spellings, its Concept References, and anything it breaks in the Phonotactics.

.. _adding-and-editing-entries:

Adding and editing Entries
--------------------------

Click **Add Entry** to open the Entry editor. Double-click an Entry, or pick it and click **Edit**, to change it.
Nothing changes until you click **OK**, so **Cancel** leaves the Lexicon as it was.

- **Form**: the word in IPA, like *kata*. It's checked against the Phoneme Inventory as you type.
  A sound the inventory doesn't have gets a warning, like */q/ isn't in the Phoneme Inventory.*, with an **Add to Inventory** button that adds it on the spot.
  Phonemes you add this way stay even if you cancel the editor. Text that isn't IPA gets a warning too.
  The warnings never stop you saving, and you can leave the Form empty for now (see `Filling unfinished Entries`_).
- **Part of Speech** and **Inflection Class**: pick them from the ones on the Grammar page. **(none)** leaves the Entry without one.
- **Tags**: tick the Tags for this Entry, or click **New Tag** to make one (see `Tags`_).
- **Morpheme**: whether the Entry is a **Word**, a **Root**, or an **Affix**, and for an Affix, how it attaches (see :ref:`affixes`).
  A Word can be built from Morphemes: click **Add Morpheme…** to pick a Root or Affix, and use **Remove**, **Move Up**, and **Move Down** to put them in order.
  The breakdown shows under them, like *un- + sun + -s* over *not-sun-PL*.
- **Etymons**: where the Entry came from. An Entry with none is a Coinage, a word you made up yourself (see `Coinages`_).

Glosses and Definitions
~~~~~~~~~~~~~~~~~~~~~~~

A :term:`Gloss` is a short word or phrase in your own language that says what a Definition means, like *cat*.
The Entry editor has a list of the Entry's Definitions, and the fields for the picked one:

- **Glosses**: one per line. Every Definition needs at least one.
- **Technical terms**: optional, one per line, like *ablative*.
- **Description**: optional, the meaning in your own words.
- **Concept Reference**: an optional link to an exact sense in an open dictionary (see `Concept References and the sense picker`_).

Polysemy
~~~~~~~~

An Entry can have several related meanings, like one word for both *river* and *road*. That's called Polysemy.
Click **Add Definition** to give the Entry another meaning, and **Move Up** and **Move Down** to put the main one first.
**Remove Definition** takes the picked one out, but an Entry always keeps at least one.
In the Lexicon, an Entry with several Definitions numbers them, like *1. river  2. road*.

Words that only sound the same but mean unrelated things should be separate Entries. Those are Homophones (see `Homophone warnings`_).

.. _concept-references-and-the-sense-picker:

Concept References and the sense picker
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

A :term:`Concept Reference` links a Definition to one exact sense in an open dictionary, so *bank* can mean the river bank and not the money one.
It's optional, but it helps the Translator pick the right word, and it's how seeded Entries know which concept they're for.

Pick a Definition in the Entry editor, then:

- **Link Sense…** searches the wordnet for your :term:`Gloss Language`, like the Open English WordNet for English.
- **Link Concept…** searches Concepticon, which has the concepts in lists like the Swadesh 100, and works in any Gloss Language.
- **Unlink** takes the link off. Every Definition of an Entry has its own link.

Both open the sense picker, which searches for the Definition's first Gloss straight away.
Type another word and click **Search** to look again, then pick the sense you mean and click **Link Sense**, or double-click it.
The first time you search a dictionary, Wordweaver asks before downloading it. A wordnet is about 100 MB, and the download only happens once.
If there's no wordnet for your Gloss Language, the editor says so, and you can still link a Concepticon concept or leave the Definition unlinked.

The Lexicon shows each linked Definition's concept after its Glosses, like *water ⇢ WATER*, and the Entry editor shows the concept's gloss and definition.
The concepts in the lists that come with Wordweaver are always named.
Any other Concepticon concept is named once Concepticon is downloaded, which happens the first time you search it. Until then, only its ID shows, like ``concepticon:3362``, and the editor says why.
Concepticon has retired some concepts in favor of others, like *THIGH* in favor of *UPPER LEG (THIGH)*.
Searching gives the one that replaces it, and the editor tells you when a Definition still links to a retired one, so you can link it again.

Homophone warnings
~~~~~~~~~~~~~~~~~~

When you click **OK** on an Entry whose Form another Entry already has, a **Homophone** window lists those Entries.

- **Open Entry** opens the picked one, so you can add your meaning to it as another Definition instead. Then you're back in your editor to decide again.
- **Save Anyway** saves a separate Entry with the same Form.
- **Cancel** takes you back to the editor.

It only asks when the Form is new, so editing the Glosses of a known Homophone doesn't ask every time.

Removing Entries
~~~~~~~~~~~~~~~~

Pick an Entry and click **Remove**. Wordweaver asks first, and says what else goes with it:
the words built from it lose it from their Morphemes, the Inflection and Derivation rules that attach it are removed,
Entries derived from it stay but no longer link back to it, and words in Texts that use it are marked as not in the Lexicon.

Tags
----

A :term:`Tag` is a label of your own for Entries, like *animals* or *sacred words*, for anything the Grammar doesn't cover.
Tags belong to the Project, so every Language can use the same ones.

- In the Entry editor, tick the Tags for the Entry under **Tags**. **New Tag** makes one and ticks it.
- **Manage Tags** at the top of the page lists every Tag with how many Entries have it, in every Language.
  Click **Add** to make one, **Rename** (or double-click it) to rename it, and **Remove** to delete it. Removing a Tag takes it off its Entries in every Language, so Wordweaver asks first.

Searching and sorting
---------------------

Type in **Search** to find Entries, and pick what it searches in the box next to it:

- **Gloss**, the default, finds Entries with a matching Gloss in any Definition, whatever its case.
- **Form** finds Entries by their Form in IPA, ignoring spaces.
- **Description** searches the Definitions' descriptions.

**Tag** shows only the Entries with one Tag, or **All Entries**.
**Sort** puts them in order: **Best match** puts exact matches first, then ones that start with what you typed, then ones that only contain it.
**Form** sorts by Form, with Entries with no Form last, and **Gloss** sorts by the first Gloss.

The filters under the search box narrow the list down more:

- **Unfinished only** shows only the Entries with no Form yet.
- **Breaks the Phonotactics** shows only the Entries whose Form breaks the Phonotactics, with what they break (see :ref:`entries-that-break-the-phonotactics`).
- **Part of Speech** shows only one Part of Speech, like all the verbs. Once you pick one, a second box shows only one of its Inflection Classes.
- A daughter Language also gets **Exceptions only** (see :ref:`exceptions`), and one with two parents gets **Competing Forms** (see :ref:`competing-forms`).

Seeding from a Concept List
---------------------------

A :term:`Concept List` is a published list of basic meanings, like the :term:`Swadesh List`, that most languages have words for.
Wordweaver comes with eight, from 5 pronouns to a 1,074-word fieldwork list.
Click **Seed…**, or pick **File › Seed from Concept List…**, and pick a list. Each one says how many concepts it has.
Wordweaver adds an unfinished Entry for each concept, with a Gloss and a Concept Reference to the concept, and shows just the new Entries with **Unfinished only** ticked.
Concepts the Language already has an Entry for are skipped, so you can seed twice, or seed two lists that share concepts, without getting duplicates.
When a list has the same concept twice under different words, like *desk* and *table*, both words go on one Entry as Glosses.
A window then says how many it added and skipped, and credits Concepticon, where the lists come from.

Then fill in the Forms, by hand in the Entry editor or with the Word Generator (see `Filling unfinished Entries`_).

.. _the-word-generator:

The Word Generator
------------------

The :term:`Word Generator` invents new Forms that fit the Language's Syllable Structures and Phonotactic Constraints.
It's at the bottom of the **Phonotactics** page.

1. Pick how many **Forms** to make, and the **Min syllables** and **Max syllables** for each.
2. Type a number in **Seed** to get the same Forms each time you generate with it, or leave it blank for new ones each time.
3. Click **Generate**.

It picks sounds by their Phoneme Frequency, so common Phonemes come up more (see :ref:`phoneme-frequency`), and skips Forms that are already in the Lexicon.
A Syllable Structure with a low Frequency only turns up in a few of them.
Each Form shows its syllable breaks, Stress, Tone, and Length, like *ˈka.ta*.
If it can't make a Form, like when there are no Syllable Structures yet or the constraints rule nearly everything out, it says why.

Pick some Forms in the list (hold **Ctrl** or **Shift** to pick several), then:

- **Add Selected** adds each one to the Lexicon as a new Entry, with an empty Definition for you to fill in.
- **Add All** adds every Form in the list.
- **Fill Unfinished** gives the Forms to unfinished Entries (see below).

Forms you add leave the list, so you can go on picking from the rest.
Only the sounds and Length go in the Lexicon. Stress and Tone stay on the generated list.

Filling unfinished Entries
~~~~~~~~~~~~~~~~~~~~~~~~~~

An Entry with no Form yet is unfinished, like the ones seeded from a Concept List. The Lexicon shows *(no Form yet)* for it.
On the Word Generator, **Fill Unfinished** gives the Forms you picked, or every Form in the list if you didn't pick any, to the unfinished Entries, in Lexicon order, one each.
So seed the Swadesh 100, generate 100 Forms, and click **Fill Unfinished** to give each of them a word.
Forms left over stay in the list. To pick a Form for one Entry yourself, type it in the Entry editor instead.

Coinages
--------

A word you make up from scratch, with no Etymon, is a Coinage. Every Entry you add yourself and every Form from the Word Generator is one.
The Entry editor's **Etymons** says *None, so it's a Coinage.*
Other Entries come from somewhere: inherited from a parent Language when you :term:`Recalculate`, or borrowed with **Borrow** or **Calque** (see `Loanwords`_ and `Calques`_).
**Add Etymon…** in the Entry editor says a Coinage also came from a word in another Language, like each half of a compound.

You can coin words from the **Texts** page too: type a word that isn't in the Lexicon in a Sentence, and click **Coin Entry** (see :ref:`words-that-aren-t-in-the-lexicon`).

Loanwords
---------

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
Recalculating doesn't change Loanwords, even when a daughter borrows from its own parent, unless they follow their source.

Following the source
~~~~~~~~~~~~~~~~~~~~

Tick **Follow source** in the Borrow dialog to keep a Loanword in step with the word it came from.
Each time you Recalculate the borrowing Language, the Loanword gets the source word's Definitions again, and its Form is adapted again from the source word's Form as it is then.
A Loanword that doesn't follow its source keeps its Form.
While **Follow source** is ticked, the dialog keeps the adapted Form, since that's what Recalculating would put back.

You can turn it on or off later in the Entry editor: pick the Loanword's Etymon in the **Etymons** row and tick or untick **Follow source**, then press OK.
Its Etymon then ends in *(follows its source)*.
An Entry can follow only one source, and only a Loanword can follow one: a Calque is built from your own Morphemes, and an inherited Entry already comes from its parent.
If you edit a followed Loanword's Form or Definitions by hand, it stops following its source, so Recalculating doesn't undo your edit.

When a followed source word changes, the borrowing Language is out of date, like a daughter whose parent changed.
Its card on the Overview shows the *Out of date* badge, and hovering over it names the Languages the changed words came from.
A Language with followed Loanwords has a **Recalculate** button even if it has no parents.
Changing the borrowing Language's own sounds or Phonotactics in a way that adapts the Form differently counts too.
After Recalculating, the report lists each updated Loanword under *Changed*.

Calques
-------

A Calque, or loan translation, borrows a word's meaning but builds it from the borrowing Language's own Morphemes, the way English *skyscraper* became French *gratte-ciel* ("scrapes-sky").
On the Lexicon page, press **Calque**, pick the Language and the word, then press **Add Morpheme…** to pick each of your Language's Roots and Affixes in order.
Only Entries whose Morpheme role is Root or Affix can be picked, so set that in the Entry editor first.

The Form starts as the Morphemes' Forms joined together, and you can change it before you make the Calque, for example to add a linking vowel.
It's checked against the Phonotactics as you type.
The Calque gets the source word's Definitions, the Morphemes as its Morpheme breakdown, and an Etymon like *Borrowed as a Calque from Lender: /skaiskreipa/ 'skyscraper'*.
Like Loanwords, Recalculating doesn't change Calques.

Several Etymons
---------------

An Entry can have more than one Etymon, for compounds and blends that came from several words, like a *television* built from a word for "far" in one Language and a word for "sight" in another.
In the Entry editor, the **Etymons** row lists where the Entry came from.
Press **Add Etymon…**, pick whether it came as a Loanword or a Calque, and pick the word.
Press **Remove** to take one off. An Entry with no Etymons left is a Coinage.
The changes are saved when you press OK, and new Etymons go after the ones already there.

Inherited Etymons come from Recalculating, so they can't be added or removed by hand.
You can still add a borrowed Etymon to an inherited Entry, and Recalculating keeps it.
