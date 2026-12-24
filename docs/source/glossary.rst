.. _Glossary:

Glossary
========

This page explains the linguistics words and the Wordweaver words used in these docs, for readers who have never studied linguistics.

.. glossary::
   :sorted:

   Affix
      A :term:`Morpheme` that can't stand on its own and attaches to a :term:`Root`, like *un-* and *-s* in *undoes*.
      Wordweaver has four kinds: a :term:`Prefix`, a :term:`Suffix`, an :term:`Infix`, and a :term:`Circumfix`.
      You add Affixes as Entries on the **Lexicon** page and attach them with rules on the **Grammar** page.

   Allophone
      One of the slightly different ways a :term:`Phoneme` is pronounced, depending on the sounds around it.
      The *p* in *pin* has a puff of air and the *p* in *spin* doesn't, but English speakers hear them as the same sound.
      You write the rules for them on the **Phonology** page.

   Circumfix
      An :term:`Affix` in two parts that wraps around a word, one part before it and one after it.
      German *gespielt* "played" wraps *spiel* in *ge-…-t*.

   Coda
      The consonants at the end of a :term:`Syllable`, after the :term:`Nucleus`.
      In *cats*, the coda is *ts*.
      A syllable can have no coda, like *see*.

   Concept List
      A published list of basic meanings in a set order, which linguists use to compare languages.
      The :term:`Swadesh List` is the best known.
      On the **Lexicon** page, **Seed…** adds an unfinished :term:`Entry` for each concept in a list, ready for you to fill in a :term:`Form`.

   Concept Reference
      An optional link from one meaning of an :term:`Entry` to the exact sense it means in an open dictionary, like the Concepticon concept WATER.
      It tells *bank* "river edge" apart from *bank* "place for money", and other tools can read it.
      You link one in the Entry editor on the **Lexicon** page.

   Conlang
      Short for "constructed language": a language someone invented on purpose, rather than one that grew up naturally.
      Tolkien's Quenya, Klingon, and Esperanto are conlangs.
      In Wordweaver, each conlang is a :term:`Language` in a :term:`Project`.

   Daughter Language
      A :term:`Language` that evolved from an older one, its parent, through :term:`Sound Changes <Sound Change>` and other changes.
      Spanish and French are daughters of Latin.
      In Wordweaver, click **Daughter** on a Language's card on the **Overview** page to add one, linked to it by :term:`Descent`.

   Definition
      One meaning of an :term:`Entry`.
      An Entry can have several, like English *run* meaning both "move fast" and "manage a business".
      Each Definition is described by one or more :term:`Glosses <Gloss>` or a longer note.

   Descent
      The link from a parent :term:`Language` to a :term:`Daughter Language` that evolved from it.
      A Language can have several parents and several daughters, so a :term:`Project`'s Descent links make a family tree.
      The link holds the changes between the two, which you edit on the **Sound Changes** page in the sidebar's Family section.

   Entry
      One item in a :term:`Language`'s :term:`Lexicon`, like one headword in a dictionary.
      It has one :term:`Form` and one or more :term:`Definitions <Definition>`, and can be a :term:`Root`, an :term:`Affix`, or a whole word.
      An Entry with no Form yet, like one seeded from a :term:`Concept List`, is unfinished.

   Etymon
      An earlier word that a word came from.
      The etymon of English *dish* is Latin *discus*.
      In Wordweaver an :term:`Entry` lists its Etymons, each one inherited from a parent Language or borrowed from another Language.

   Form
      How an :term:`Entry` is said in your conlang, written in :term:`IPA`, like /kat/.
      How it's spelled is a separate thing, which comes from an :term:`Orthography`.

   Gloss
      A short word or phrase in your own language that says what a word means, like "water" for Spanish *agua*.
      A :term:`Definition` can have several.
      Glosses are also what you see under each word in an :term:`Interlinear Gloss`.

   Gloss Language
      The language you write your :term:`Glosses <Gloss>` in, like English.
      You set it in **Project Settings…**, and it picks which dictionary is searched for :term:`Concept References <Concept Reference>`.

   Glyph
      The drawn shape of a :term:`Grapheme`, for when your :term:`Script` is one you invented.
      You draw it with **Draw Glyph** on the **Scripts** page, and Wordweaver can export the Script as a font.

   Grammar
      A :term:`Language`'s rules for building and changing words, like its :term:`Grammatical Categories <Grammatical Category>`, :term:`Inflection` rules, and :term:`Word Order`.
      You edit it on the **Grammar** page.

   Grammatical Category
      A kind of difference a language marks on its words, like tense (*walk*, *walked*) or number (*dog*, *dogs*).
      Each category has values, like past and present, or singular and plural.
      You set them up on the **Grammar** page.

   Grapheme
      One written symbol in a :term:`Script`, like the letter *b* or the Japanese kana *か*.
      Each one has a Unicode code point, so it can be typed and saved as text.

   Infix
      An :term:`Affix` that goes inside a :term:`Root` instead of before or after it.
      Tagalog puts *-um-* inside *sulat* "write" to make *sumulat* "wrote".
      English has a playful one in *abso-bloody-lutely*.

   Inflection
      Changing a word to show a :term:`Grammatical Category`, without making it a new word, like *dog* and *dogs*, or *walk* and *walked*.
      Wordweaver works out inflected forms from your :term:`Grammar` rules, so you don't store each one in the :term:`Lexicon`.

   Inflection Class
      A group of words that inflect the same way.
      English *sing, sang, sung* and *ring, rang, rung* are in one class, and *walk, walked* is in another.
      You add classes and their rules on the **Grammar** page.

   Interlinear Gloss
      The standard way linguists lay out a sentence: the sentence, the word split into its :term:`Morphemes <Morpheme>`, a :term:`Gloss` under each piece, and a translation.
      For example, *cat-s* over *cat-PL*, then "cats".
      The **Texts** page shows your sentences this way.

   Intermediate Stage
      A named point partway along a :term:`Descent` link, like "Middle Elvish", that shows what the words looked like after some of the changes but not all.
      It isn't a full :term:`Language`, but you can turn it into one later.
      Open it with **Intermediate Stages…** in the sidebar's Family section.

   IPA
      The International Phonetic Alphabet: one symbol for each speech sound, used the same way for every language.
      English *ship* is written /ʃɪp/, because *sh* is one sound.
      Wordweaver writes every :term:`Phoneme` and :term:`Form` in IPA.

   Language
      One :term:`Conlang` in a :term:`Project`, with its own sounds, :term:`Lexicon`, :term:`Grammar`, and :term:`Orthographies <Orthography>`.
      You pick which one you're working on in the sidebar, and its pages are in the sidebar's Language section.

   Lexicon
      A :term:`Language`'s dictionary: all its :term:`Entries <Entry>`.
      You add and edit words on the **Lexicon** page.

   Loanword
      A word one language takes from another, like English *café* from French.
      Its sounds are usually changed to fit the borrowing language.
      Click **Borrow** on the **Lexicon** page to add one, and Wordweaver adapts its :term:`Form` to your Language's sounds.

   Morpheme
      The smallest piece of a word that has a meaning of its own.
      *Unkindness* has three: *un-*, *kind*, and *-ness*.
      A morpheme is either a :term:`Root` or an :term:`Affix`.

   Morphological Type
      The general way a language builds words.
      An isolating language, like Vietnamese, keeps words short and unchanged, an agglutinative one, like Turkish, strings many :term:`Affixes <Affix>` together, and a fusional one, like Spanish, packs several meanings into one ending.
      A polysynthetic one can say a whole sentence in one long word.
      You pick it on the **Grammar** page.

   Nucleus
      The core of a :term:`Syllable`, almost always a vowel.
      In *cat*, the nucleus is the *a*.

   Onset
      The consonants at the start of a :term:`Syllable`, before the :term:`Nucleus`.
      In *string*, the onset is *str*.
      A syllable can have no onset, like *it*.

   Orthography
      The way a :term:`Language` is written: which letters spell which sounds, and rules like capitalization.
      English spells the sound /f/ as *f* in *fun* and *ph* in *phone*.
      A Language can have several, and you set them up on the **Orthographies** page.

   Paradigm
      The full table of a word's inflected forms, like *I am, you are, she is* for *be*.
      Wordweaver builds each :term:`Entry`'s Paradigm from its :term:`Inflection Class` and shows it on the **Lexicon** page.

   Part of Speech
      The kind of job a word does in a sentence, like noun, verb, or adjective.
      You add Parts of Speech on the **Grammar** page and give one to each :term:`Entry`.

   Phoneme
      One of the sounds that a language uses to tell words apart.
      English *pat* and *bat* differ only in /p/ and /b/, so those are two phonemes.
      You write each one as an :term:`IPA` symbol, and add them on the **Phonology** page.

   Phoneme Class
      A named group of :term:`Phonemes <Phoneme>` that behave alike, like consonants, vowels, or nasals.
      A class can have a short label, like C or V, which you use in a :term:`Syllable Structure`.
      You edit them on the **Phonology** page.

   Phoneme Inventory
      The full set of :term:`Phonemes <Phoneme>` a :term:`Language` uses.
      Hawaiian has only about thirteen, and English has about forty.
      You build it on the **Phonology** page.

   Phonotactic Constraint
      One rule about which sounds can go where, like "no /ŋ/ at the start of a word".
      English follows that one: *sing* ends in /ŋ/, but no English word starts with it.
      You add them on the **Phonotactics** page.

   Phonotactics
      All of a language's rules about how its sounds can be put together.
      English allows *str* at the start of a word, as in *string*, but not *tsr*.
      In Wordweaver, they're your :term:`Syllable Structures <Syllable Structure>` and :term:`Phonotactic Constraints <Phonotactic Constraint>`, on the **Phonotactics** page.

   Prefix
      An :term:`Affix` that goes before the word it attaches to, like *re-* in *redo*.

   Project
      The file you work in, saved as a ``.wwproj`` file.
      It holds one or more :term:`Languages <Language>` and :term:`Scripts <Script>`, such as one language family or a whole invented world.
      Its pages, like **Overview** and **Scripts**, are in the sidebar's Project section.

   Proto-Language
      The older language that a family of languages descends from.
      Proto-Indo-European is the ancestor of English, Hindi, Russian, and many more.
      In Wordweaver it's a :term:`Language` with :term:`Daughter Languages <Daughter Language>`.

   Recalculate
      Rebuilding a :term:`Daughter Language`'s inherited words and grammar from its parent by running all the changes on the :term:`Descent` link again.
      It only happens when you ask, with the **Recalculate** button on the **Overview** or **Sound Changes** page.
      Hand edits you've made to inherited words are kept.

   Root
      The :term:`Morpheme` that carries the main meaning of a word, like *kind* in *unkindness*.

   Script
      A set of written symbols, its :term:`Graphemes <Grapheme>`, and which way it's written, like the Latin alphabet or Arabic.
      Any :term:`Language` in a :term:`Project` can use any of its Scripts, and you can invent your own on the **Scripts** page.

   Sound Change
      A regular change in how sounds are said as a language gets older, written like ``p > f / V_V``, which means "/p/ becomes /f/ between vowels".
      Latin *p* became *f* at the start of words in Germanic languages, which is why Latin *pater* matches English *father*.
      You add them to a :term:`Descent` link on the **Sound Changes** page.

   Stress
      Saying one :term:`Syllable` of a word louder or longer than the others.
      In English it can change the meaning: *REcord* is a noun and *reCORD* is a verb.
      Stress is a :term:`Suprasegmental`.

   Suffix
      An :term:`Affix` that goes after the word it attaches to, like *-ed* in *walked*.

   Suprasegmental
      A property of a whole :term:`Syllable` rather than one sound, like :term:`Stress`, :term:`Tone`, or length.
      You set which ones your :term:`Language` uses on the **Phonology** page.

   Swadesh List
      A list of about a hundred basic meanings, like "water", "I", and "two", that almost every language has a word for.
      The linguist Morris Swadesh made it for comparing languages, and it's a good first set of words for a :term:`Conlang`.
      It's one of the :term:`Concept Lists <Concept List>` you can seed a :term:`Lexicon` from.

   Syllable
      A beat of a word, built around a vowel.
      *Window* has two syllables, *win* and *dow*, and *cat* has one.
      Each syllable has an :term:`Onset`, a :term:`Nucleus`, and a :term:`Coda`, though the Onset and Coda can be empty.

   Syllable Structure
      The shapes a :term:`Syllable` is allowed to have, written with :term:`Phoneme Class` labels, like ``(C)V(C)``.
      Here C is a consonant and V a vowel, and parentheses mean a part is optional, so *a*, *ka*, *ak*, and *kak* all fit.
      You set them on the **Phonotactics** page.

   Tag
      A free label you put on :term:`Entries <Entry>`, like "animals" or "sacred words", to find and filter them later.
      You add Tags in the Entry editor on the **Lexicon** page.

   Text
      A passage written in one of your :term:`Languages <Language>`, like a story or a poem, made of sentences.
      You write and translate Texts on the **Texts** page.

   Tone
      Using the pitch of your voice to tell words apart.
      In Mandarin, *mā* with a high, level pitch means "mother", and *mǎ* with a dipping pitch means "horse".
      Tone is a :term:`Suprasegmental`.

   Word Generator
      A Wordweaver tool that makes up new words that fit your :term:`Language`'s :term:`Phonotactics`, skipping words already in the :term:`Lexicon`.
      It's on the **Phonotactics** page, under **Generate**.

   Word Order
      The usual order of the subject, verb, and object in a sentence.
      English is SVO, as in *the cat (S) ate (V) the fish (O)*, and Japanese is SOV.
      You pick it on the **Grammar** page.

Learn more
----------

These are good places to start if you're new to building languages.

- `The IPA chart <https://www.internationalphoneticassociation.org/content/ipa-chart>`_, from the International Phonetic Association, with every :term:`IPA` symbol.
- `Constructed language <https://en.wikipedia.org/wiki/Constructed_language>`_ on Wikipedia, for the history of :term:`conlangs <Conlang>`.
- `Concepticon <https://concepticon.clld.org>`_, the database of concepts behind Wordweaver's :term:`Concept Lists <Concept List>` and :term:`Concept References <Concept Reference>`.
- `The Language Construction Kit <https://www.zompist.com/kit.html>`_ by Mark Rosenfelder, a friendly guide to making a conlang from scratch.
