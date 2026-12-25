# Wordweaver

A toolbox for building constructed languages (conlangs).
This glossary covers the words we use for the languages, their sounds, their words, and how they're written and how they change.

## Projects and languages

**Project**:
A collection of Languages and Scripts, such as one language family or a whole invented world.
_Avoid_: Workspace, file

**Language**:
One conlang inside a Project, with its own Phoneme Inventory, Lexicon, Grammar, and Orthographies.
It can have a short description, which goes on the title page of its exports, like the Printable Dictionary and the Grammar Sketch.
It can also have Descriptors.
_Avoid_: Conlang (fine in casual talk, but not as a model name), project

**Descriptor**:
A detail the user adds to a Language or a Script, with a name and a value, like *Era: Bronze Age* or *Region: The coast*.
A Language or Script has any number, in the user's order, with no two named the same, ignoring case. Any name will do, even *Description*, which is apart from a Language's own description.
They're only descriptions: nothing in the model reads them, but exports and generated docs show them, and generated docs can group by one.
_Avoid_: Tag (that's a label on Entries), field, property, attribute

**Descent**:
The link from a parent Language to a daughter Language that evolved from it.
A Language can have any number of parents and daughters.
A Project's Descent links make a family tree, or a graph when a Language has more than one parent.
_Avoid_: Inheritance (as a Language-level link), child, fork

**Detach**:
Taking away a Descent link while keeping every Form in the daughter, so the Entries that came down it become ordinary Entries you edit by hand.
The link's Language Changes and Intermediate Stages go with it, its Exceptions are folded into their Entries, and Irregular Forms from Recalculation turn hand-made.
A Form an Exception keeps at a Stage is folded the way Recalculation uses it: the Changes after the Stage still run on it.
The Entries keep their inherited Etymons, which are **detached**: they name no link, so Recalculation leaves them alone.
An Entry that also comes down another link stays inherited from that one, and its Exception moves there, at the end. A Form kept at a Stage is folded first, so it moves as the Form it gives. A Form kept at the end goes, since it was a pick between the two links' Competing Forms.
The Inherited Grammar the link carried stays as it is and becomes the daughter's own, and its Grammar Exceptions go, since what they kept is in the Grammar already. The next link, if there is one, carries the Grammar from then on.
Removing a parent Language detaches its daughters from it the same way.
_Avoid_: Unlink, fork, freeze

**Language Kind**:
A label the user picks to describe a Language: Proto-Language, Language, Dialect, or Creole.
It's only a description and doesn't change how the Language works.
_Avoid_: Language type, role

**Proto-Language**:
A Language Kind for a Language that others descend from, usually simpler, used as the starting point for Language Change.
_Avoid_: Root language, base language

**Dialect**:
A Language Kind for a regional variety of another Language whose words and grammar differ, not just its pronunciation.
It's usually linked to that Language by Descent with only a few Changes.
_Avoid_: Variant, accent (that's pronunciation only)

## Sounds

**Phoneme**:
A single distinctive sound of a Language, written as an IPA symbol.
The symbol is one IPA consonant or vowel, maybe with IPA diacritics after it, like /pʰ/, /ã/ or /e̯/. A Phoneme with diacritics has its letter's features, so /pʰ/ is still a Stop.
_Avoid_: Sound, character, IPAChar

**Phoneme Inventory**:
The set of Phonemes a Language uses.
_Avoid_: Phonology (that's the whole sound system, not just the set)

**Phoneme Class**:
A named group of Phonemes, like consonants, vowels, or nasals.
Classes overlap, so one Phoneme can be in many.
IPA features give the default Classes, and the user can change them.
Any Class can have a short label, like C, V, or N, which Syllable Structures use to name it.
_Avoid_: Category, type, Phonemes enum

**Phoneme Frequency**:
An optional weight saying how common a Phoneme is in a Language.
Phonemes without one are treated as equally common.
_Avoid_: Probability, chance

**Allophone**:
One of the ways a Phoneme is actually pronounced, like the flapped /t/ in English "butter".
_Avoid_: Variant, alternate sound

**Allophone Rule**:
A rule saying which Allophone a Phoneme is pronounced as in a given context.
_Avoid_: Pronunciation rule

**Suprasegmental**:
A property of a syllable rather than a single Phoneme: **Stress**, **Tone**, or **Length**.
_Avoid_: Prosody (fine in casual talk), accent (we'll save that word for regional pronunciation)

**Phonotactics**:
All of a Language's rules about how its Phonemes can combine.
_Avoid_: Constraints (on its own), syllable rules

**Syllable Structure**:
The allowed shape of a syllable, like `(C)V(C)`, built from Onset, Nucleus, and Coda positions that each draw from a Phoneme Class.
Each position is written as a Class's short label, parentheses make it optional, and positions next to each other make a cluster, like `(C)(C)V`.
Checking a Form splits it into syllables by maximal Onset, and a Form that can't be split breaks the Phonotactics.
It can have a frequency, a weight like a Phoneme Frequency for how often the Word Generator picks it. Checking a Form ignores it.
_Avoid_: Syllable pattern, template, constraint

**Onset**, **Nucleus**, **Coda**:
The beginning, core, and end of a syllable.
A Nucleus needs at least one syllabic vowel. A non-syllabic vowel like /e̯/ fills a vowel position, but only next to a syllabic one, as in the diphthong /ae̯/.

**Phonotactic Constraint**:
A rule that bans or limits which Phonemes can appear where, such as "no /ŋ/ in an Onset" or "no stops in a word's last Coda".
A constraint can depend on where the syllable sits in the word.
A constraint can also require two spots to share an IPA feature, like "a Coda nasal matches the place of the next Onset", or to be the same Phoneme.
And it can limit a sequence to a list, like "a vowel and a glide only as /ai̯/ or /ei̯/".
_Avoid_: Phonemic constraint, restriction

## Words

**Lexicon**:
A Language's dictionary of Entries.
_Avoid_: Dictionary, word list

**Entry**:
One item in a Lexicon, with one Form and one or more Definitions.
An Entry can be a Root, an Affix, or a word built from Morphemes.
An Entry whose Form is still empty, like one seeded from a Concept List, is **unfinished**.
_Avoid_: Word (too vague), lexeme

**Form**:
How an Entry is said in the conlang, written in IPA.
_Avoid_: Spelling (that's what an Orthography produces), value

**Definition**:
One precise meaning of an Entry.
It can be described with one or more Glosses, technical linguistic terms, or a longer description.
_Avoid_: Meaning (fine in casual talk), sense, translation

**Gloss**:
A short word or phrase in the user's native language that helps describe a Definition.
_Avoid_: Translation, key

**Gloss Language**:
The Project-level setting for which natural language Glosses are written in, as a code like `en`.
It defaults to English and decides which open dictionary is searched for Concept References, and which language the Translator reads.
_Avoid_: Native language (fine in casual talk), locale

**Concept Reference**:
An optional link from a Definition to one exact sense in an open dictionary, such as an Open English WordNet synset or a Concepticon concept.
_Avoid_: Dictionary link, source

**Concept List**:
A published list of Concepticon concepts in a set order, like the Swadesh 100.
Seeding a Lexicon from one adds an unfinished Entry for each concept that isn't linked yet, with a Gloss and a Concept Reference.
_Avoid_: Word list, Swadesh list (that's just one Concept List)

**LIFT Export**:
A Language's Lexicon exported as LIFT 0.13, the XML format SIL FieldWorks and other linguistics tools read.
Each Entry is one LIFT entry, with its spelling in the primary Orthography, its Form, and one sense for each Definition, so Polysemy stays on one entry and Homophones stay separate.
Each entry's guid comes from its record ID and the Language's own UUID, so exporting again updates the same entries in the other tool.
_Avoid_: LIFT file (fine for the file itself), FieldWorks export

**Polysemy**:
When one Entry has several related Definitions, like one word meaning both "river" and "road".
A Semantic split can give some of them Entries of their own in a daughter, and a Semantic merger can make two of them one.
_Avoid_: Multiple meanings

**Homophone**:
One of two or more separate Entries that share a Form but have unrelated Definitions.
They may or may not be spelled the same.
_Avoid_: Duplicate

**Etymon**:
An earlier Entry that an Entry came from.
Each Etymon is marked inherited (from a parent Language, down one Descent link) or borrowed (from any other Language), and an Entry can have several.
A compound or a blend has one for each word it came from, in order.
Borrowed Etymons can be added and removed by hand, but only Recalculation adds or removes inherited ones, except that a detached one can be removed by hand.
An Entry with an inherited Etymon down a Descent link is an **inherited Entry**: Recalculation made it, and rebuilds it from that Etymon each time.
An inherited Entry has two or more inherited Etymons when its Language's parents both inherited the same word (see Competing Forms).
One whose Etymons are all detached (see Detach) is an ordinary Entry again.
_Avoid_: Source, origin, ancestor

**Coinage**:
An Entry with no Etymon, made up from scratch by the user or the Word Generator.
_Avoid_: New word, original

**Borrowing**:
An Entry one Language takes from another Language, usually one it doesn't descend from.
Recalculation never rebuilds it, even when it was taken from a parent, unless it's a Loanword that follows its source.
_Avoid_: Import, copy

**Loanword**:
A Borrowing that takes the source Entry's Form and Definitions, with the Form adapted to the borrower's sounds.
Adapting swaps each Phoneme the borrower doesn't have for the closest one it does, then drops or adds sounds until the Form passes the borrower's Phonotactics.
A Loanword can **follow its source**: then each time the borrower is Recalculated, it takes its source Entry's Definitions again and its source's Form adapted again.
One that doesn't follow its source keeps its Form.
An Entry follows at most one source, a Calque or an inherited Entry can't follow one, and a hand edit to the Form or Definitions stops it following.
_Avoid_: Loan, foreign word

**Calque**:
A Borrowing that takes the source Entry's meaning and structure, but builds it from the borrower's own Morphemes.
It gets the source Entry's Definitions, and the Morphemes are its Morpheme breakdown. Its Form starts as their Forms joined in order.
_Avoid_: Loan translation (fine as a plain-language label)

**Word Generator**:
The tool that invents new Forms that follow a Language's Phonotactics, Phoneme Frequencies, and Syllable Structure frequencies, skipping Forms already in the Lexicon.
_Avoid_: Phoneme generator, randomizer

## Grammar

**Grammar**:
A Language's rules for building and changing words: its Parts of Speech, Grammatical Categories, Inflection Classes with their Inflection rules, Derivation rules, Word Order, and Morphological Type.
It makes each Entry's Paradigm and applies Derivations, and keeps how the rules run to itself.
_Avoid_: Morphology (that's only part of it), rules

**Morpheme**:
The smallest piece of a Language that carries meaning, either a Root or an Affix.
_Avoid_: Part, piece

**Root**:
A Morpheme that carries the core meaning of a word.
_Avoid_: Stem (a Root plus some Affixes), base

**Affix**:
A Morpheme that attaches to a Root or to the Form built so far.
Its Affix Type says how: as a prefix, a suffix, an infix, or a circumfix.
An Affix that marks several Values at once, like one meaning "past plural", is a **fusional Affix**.
_Avoid_: Ending, marker, fusional ending

**Affix Type**:
How an Affix attaches: a **prefix** goes before the Form, a **suffix** after it, an **infix** goes into the Root at its Infix Position, and a **circumfix** wraps the Form in its Circumfix Parts.
_Avoid_: Attachment type, affix kind

**Infix Position**:
Where an infix Affix goes into the Root, said as before or after the first or last sound in a Phoneme Class, like "after the first Consonant" for Tagalog *-um-*.
A Form with no sound in that Class has nowhere to put the infix, so a rule attaching it doesn't apply.
_Avoid_: Insertion point, slot

**Circumfix Parts**:
The front and back parts a circumfix Affix splits its Form into, like *ge-* and *-t* in German *gespielt*, written `ge-…-t`.
A rule attaching it puts the front part before the Form and the back part after it, and each part needs at least one sound.
A circumfix that isn't split yet, like one from a file made before Circumfix Parts, can't be attached until you split it.
_Avoid_: Split point, halves

**Part of Speech**:
The grammatical role of an Entry, like noun or verb.
Each one has its own Inflection Classes, one of them the Default Inflection Class.
_Avoid_: Word class, word type

**Grammatical Category**:
A kind of distinction a Language marks, like tense, number, or case.
Each has a set of **Values**, like past, plural, or accusative, and links to the Parts of Speech it applies to.
A Value has a Leipzig abbreviation, like `PST` or `PL`, for glosses.
_Avoid_: Feature, attribute

**Inflection**:
Making different forms of the same word to show Grammatical Category Values, like "dog" and "dogs".
Inflected forms are generated by the Grammar, not stored in the Lexicon.
_Avoid_: Conjugation, declension (fine as plain-language labels for verbs and nouns)

**Derivation**:
Making a new Entry from an existing one by applying a Derivation rule, like "kindness" from "kind".
_Avoid_: Word building

**Inflection Class**:
A group of Entries that inflect the same way, like the strong verbs of English (*sing, sang, sung*).
Each Inflection Class belongs to one Part of Speech and has its own Inflection rules.
_Avoid_: Category, conjugation group, declension group

**Default Inflection Class**:
The Inflection Class every Part of Speech starts with, named "Default".
An Entry with a Part of Speech but no Inflection Class picked inflects by it, and Entries move to it when their Class is removed.
It can't be removed while its Part of Speech is there.
_Avoid_: Base class, fallback

**Inflection rule**:
A rule in an Inflection Class that runs a Morpheme action for the Paradigm cells that have all the Values it marks.
Rules run from the top down, so suffixes stack in that order.
Rules that mark the same Values are alternatives, and only the first whose condition fits is used, which is how an Affix gets different shapes.
_Avoid_: Inflection (that's the process, not one rule), paradigm rule, ending rule

**Derivation rule**:
A rule that makes a new Entry of one Part of Speech from an Entry of another, or the same, Part of Speech, by running a Morpheme action, like *-ness* turning an adjective into a noun.
Unlike an Inflection rule, it runs only when the user picks it, and it says why when it doesn't fit instead of being skipped.
The new Entry remembers the Entry and the Derivation rule it came from, and is a normal Entry from then on.
_Avoid_: Word-building rule, derivation (that's the process)

**Morpheme action**:
What an Inflection rule or Derivation rule does to a Form: attach an Affix Entry, or make a Root change.
Both kinds of rule share it, so it works the same in both.
Either one can have a condition.
_Avoid_: Operation, effect

**Root change**:
A Morpheme action that changes one sound in the Root into another, or drops it, like *i → a* for *sing* and *sang*.
It's written `X → Y / A _ B`, with `∅` for a dropped sound, and changes every match in the Root at once.
It only touches the Root, never the sounds of Affixes already attached.
_Avoid_: Sound Change (that's a Language Change), vowel change, ablaut (fine as plain-language labels)

**Condition**:
What has to come right before and after the spot a Morpheme action works on, written `A _ B` where the `_` is the spot.
Each side is a Phoneme, a Phoneme Class, `#` for the edge of a word, or nothing in particular, which is left out, like `Vowel _` or `_ ŋ`.
For a prefix or suffix the spot is where the Affix goes, for an infix it's the spot in the Root, for a Root change it's the sound that changes, and for a circumfix each side is checked next to the part it touches inside the Form.
It's the same notation as an Allophone Rule's context, and is always written with a space on each side of the `_`.
_Avoid_: Environment, context (fine for Allophone Rules), `A_B` with no spaces

**Tag**:
A free label the user puts on Entries, like "animals" or "sacred words", for anything the Grammar doesn't cover.
_Avoid_: Category, group, label

**Paradigm**:
The full table of a word's inflected forms, one cell for each mix of Values from the Grammatical Categories its Part of Speech has.
It's made by running the Entry's Inflection rules and never stored, except for its Irregular Forms.
Each cell is checked against the Phonotactics, and a cell that breaks them gets a warning, not an error.
_Avoid_: Conjugation table

**Irregular Form**:
A cell in an Entry's Paradigm that doesn't follow its Inflection rules, so it's stored on the Entry.
It either comes out of Recalculation, when Changes reshape an inflected form, or is filled in by hand.
Recalculation replaces the ones it made each time, and leaves the hand-made ones and Suppletion alone.
A Leveling takes the ones Recalculation made off the Entries in its Scope.
Detaching a daughter turns the ones Recalculation made into hand-made ones.
_Avoid_: Exception (that's a hand edit on a Descent link), override

**Suppletion**:
An Irregular Form built from a different Root, like English "go" and "went", which it points at.
_Avoid_: Replacement

**Word Order**:
The basic order of subject, verb, and object in a sentence, like SOV or SVO.

**Morphological Type**:
How a Language builds words: isolating, agglutinative, fusional, or polysynthetic.
It's a label the user picks, and the app never sets it. When the Grammar looks like another type, the Grammar page shows a Morphological Type hint.
_Avoid_: Language type

**Morphological Type hint**:
A note on the Grammar page, and in the Recalculation report, that a Language's Grammar looks like another Morphological Type than its label, with why and a button to use that type.
The type it looks like comes from the Morphemes per word form and the share of Inflection rules that mark more than one Value or change the Root (`morphological_type.read_type`).
It's a hint, never an error, and only the user's pick changes the label.
_Avoid_: Type warning, Type error

**Inherited Grammar**:
The part of a daughter's Grammar that's computed from its parent's through Recalculation, like its inherited Entries (ADR 0005): the Parts of Speech, Grammatical Categories and Values, Inflection Classes, Inflection rules, Word Order, and Morphological Type.
It comes down the daughter's first Descent link only, since a Language has one Grammar. Entries from its other parents get its Parts of Speech and Inflection Classes by name.
Each inherited record keeps its record ID from one Recalculation to the next, and remembers what it came from: the parent's record, or the Language Change that made it.
The daughter's own records, like a Value only it has, are left alone, and stay right after the inherited record they came after. Inherited ones are in the parent's order.
The first time a link carries the Grammar, as in a daughter from an older file, the daughter's own records with the same names are taken over, and anything different about them is kept as Grammar Exceptions, so nothing changes. An inherited rule for cells the daughter already has its own rule for is left out the same way.
Derivation rules aren't inherited, and Irregular Forms come from evolving each Paradigm (see Irregular Form).
_Avoid_: Copied Grammar, outline

## Writing

**Script**:
A set of Graphemes and a writing direction, which any Language in the Project can write with.
It can also name a font to show its Graphemes in, so an invented script can use Private Use Area characters.
_Avoid_: Alphabet (that's only one kind), font

**Grapheme**:
One written symbol in a Script.
It has a Unicode code point.
One added without a code point gets the next free Private Use Area code point automatically, which never changes and isn't handed out again after the Grapheme is removed.
_Avoid_: Letter, character, glyph

**Glyph**:
The drawn shape of a Grapheme, made of closed outlines of straight lines and Bézier curves on a 1000-unit em grid.
A Grapheme has at most one.
A Grapheme with a Glyph still has its code point, so text and fonts can refer to it, but it's drawn from its Glyph wherever the app shows it.
_Avoid_: Grapheme, icon

**Glyph Metrics**:
How a Glyph is spaced in text: its **Advance Width**, how far along the next Glyph starts, and its left and right **Side Bearings**, the gaps between the shape and the start and end of that width.
Only the Advance Width is kept, and the Side Bearings come from where the shape is.
_Avoid_: Kerning (that's spacing between particular pairs), padding

**Guide Lines**:
The heights a Script's Glyphs line up on: the baseline at 0, x-height, cap height, ascender, and descender.
Each Script has its own.
_Avoid_: Vertical metrics (fine for fonts), rulers

**Freehand Glyph**:
A Glyph the user draws by hand, which the app fits to smooth curves.
It can be drawn as pen strokes with a width, or as closed shapes.
It keeps the original drawing, so it can be refitted with another Smoothness, and its fitted outline can still be fixed with the Bézier tools.
_Avoid_: Handwritten glyph, handwriting (that sounds like handwriting recognition), sketch

**Smoothness**:
How much small wobble in a Freehand Glyph gets ignored when it's fitted to curves.
_Avoid_: Tolerance, precision

**Pen Stroke**:
One line of a Freehand Glyph drawn like writing with a round pen: its centre line is fitted with the Glyph's Smoothness, then swept as wide as its **Stroke Width**, with round ends and joins.
Pen Strokes that overlap are joined into one outline, so overlaps stay filled.
_Avoid_: Brush stroke, line (fine in casual talk; the editor's tool is just called Stroke)

**Component**:
A Grapheme used as part of a bigger Grapheme in the same Script, like a jamo in a Hangul block or a radical in a Chinese character.
A **Semantic Component** hints at meaning, a **Phonetic Component** hints at sound, and any other Component is just shape.
Each one has a placement, like left, above, or inside, which can be fine-tuned by moving and scaling it, and a Grapheme can't contain itself, even through other Components.
_Avoid_: Particle (that's a Part of Speech), radical, stroke

**Composed Glyph**:
The Glyph of a Grapheme built from Components, made from its Components' Glyphs set by their placements.
It follows them, so changing a Component's Glyph changes every Grapheme built from it, and it only shows once every Component has a Glyph.
A Glyph drawn by hand for a composed Grapheme is used instead, and stops it following its Components until it's cleared.
_Avoid_: Composite (fine for fonts), ligature (that joins separate Graphemes)

**Source Grapheme**:
The Grapheme another Grapheme evolved from, which can be in any Script, like a picture of a road that wore down into the letter *ka*.
Following Source Graphemes back gives a Grapheme's **Script descent**. A Grapheme can't evolve from itself, even through others,
and one whose source was removed has none.
_Avoid_: Parent (that's a Language's Descent), ancestor, etymon (that's for Entries), origin

**Glyph Derivation**:
Redrawing a Grapheme's Glyph from its Source Grapheme's with named steps, run in order: drop strokes, simplify, angular, round, rotate, mirror, and scale.
The source doesn't change. The result is a Freehand Glyph while the drawing lasts, and a Bézier one after an angular step or from a Bézier source.
_Avoid_: Derivation (that's word formation in the Grammar), transform, morph

**Script Font**:
A Script exported as an OpenType font, with each Grapheme that has a Glyph on its code point, so the Script can be used in other apps.
It has the name and version set on the Script, which default to the Script's name and 1.000.
_Avoid_: Font (on its own, that's the font a Script is shown in), typeface

**Orthography**:
A Language's conventions for writing its Forms in a Script, including Spelling Rules, punctuation, capitalization, and word breaks.
A Language can have several, with one marked as primary, and several Languages can write with the same Script.
_Avoid_: Writing system, spelling, romanization (that's just one Orthography)

**Collation Order**:
The order an Orthography's spellings are sorted in, as a list of its Script's Graphemes, like in the Printable Dictionary.
Graphemes it doesn't list come after, in the Script's order, and a capital it doesn't list sorts with its small letter.
An Orthography without one sorts in its Script's Grapheme order.
_Avoid_: Alphabetical order (a conlang's order is its own), sort order

**Spelling Rule**:
One rule of an Orthography that writes a Phoneme or a sequence of Phonemes with Graphemes, like /ʃ/ → "sh".
A rule can have a context in the shared A_B notation, like /s/ → "ss" / Vowel _ Vowel, and then only applies where it fits.
A rule can also write no Graphemes, so its Phonemes are left out, which is how an abjad drops its vowels. Those aren't Spelling Gaps.
Rules are tried longest match first, so a digraph rule beats single-Phoneme rules.
Of rules for the same Phonemes, the one with the more specific context wins, then the earlier one.
A rule's unit says what it matches: Phonemes anywhere, a **Syllable** (tried first at the start of each syllable, for syllabaries), or a **Vowel Mark**.
Contexts work the same for every unit, and always look at the whole Form, so `#` is the word edge, not a syllable edge.
An **Entry-level** Spelling Rule writes a whole Entry with Graphemes instead, like a logogram, and always wins over the sound-level ones.
A word built from Morphemes that all have Entry-level rules is written with theirs.
_Avoid_: Mapping, transliteration rule

**Logogram**:
A Grapheme that writes a whole Entry through an Entry-level Spelling Rule, like 日 for "sun".
**Seeding** a logography adds one to the Orthography's Script for each finished Entry without an Entry-level rule, named after the Entry's first Gloss, with an automatic Private Use code point and the rule that links them.
A Logogram is **undrawn** while it's a rule's only Grapheme, is in a Private Use Area, and has no Glyph, and those are drawn in the order of the rules.
Undoing a seed removes its Logograms and their rules together, except for ones that have a Glyph or that something else uses by then.
A logography seeded onto a shared Script can **move** to a Script of its own, taking the Graphemes it writes with and their Glyphs along,
so it gets its own font and Keyboard Layout. A Grapheme another Orthography still writes with is copied instead of moved.
_Avoid_: Logograph, character, ideogram (that's a sign for an idea, not a word)

**Reading**:
What you type to get a Logogram in a logography's **Input Method**, like pinyin for Chinese, written with the letters a to z only.
Each Logogram's default readings are its Entry's Form romanized, its spelling in another Orthography of the Language you pick, and its first Gloss, and you can add custom ones.
Typing a reading offers the Logograms it could be as **candidates**, exact readings first, then the ones you've picked most.
_Avoid_: Code, key, romanization (that's one kind of reading)

**Vowel Mark**:
A Grapheme an abugida puts on a consonant for the vowel after it in the same syllable, like ि for /i/ in Devanagari.
The **Inherent Vowel** is the one a consonant letter carries without a mark, written as a Vowel Mark rule with no Graphemes.
_Avoid_: Matra (that's Devanagari's own word), diacritic

**Composition Rule**:
One layout of a **Block**, like Left + Right + Below, as one Component placement per Grapheme.
Once an Orthography has one, it writes each syllable as one Block: a Grapheme of the Script whose Components are the syllable's Graphemes, in order, with a rule's placements, like ㄱ + ㅏ + ㄴ → 간 in Hangul.
The first rule whose Block is in the Script wins. Roles don't matter. Every Grapheme has a code point (an automatic Private Use one if it isn't given one), so every Block can be used.
A syllable written with one Grapheme isn't composed.
_Avoid_: Ligature (that's two letters joined in an alphabet), conjunct, syllable block (fine in casual talk)

**Spelling Gap**:
A Form an Orthography can't fully spell, because some of its Phonemes, or syllables, have no Spelling Rule.
In a logography, it's an Entry with no Entry-level rule.
In an Orthography with Composition Rules, it's also a syllable with no matching Block.
_Avoid_: Missing spelling, error

**Reading**:
Spelled text turned back into the Forms it spells, word by word, using an Orthography's Spelling Rules backwards.
Reading can be ambiguous, like an abjad that leaves vowels out or two rules that write the same Graphemes,
so each word gets every **Candidate Form** that spells it, with Forms that Lexicon Entries have listed first.
_Avoid_: Parsing, transliteration, decoding

**Capitalization**:
An Orthography's convention for capitals: off, or a capital on the first word of a Sentence.
It only uses capitals the Script has, so Scripts without case are never capitalized.
_Avoid_: Case, title case

**Word Break**:
What an Orthography writes between two words of a Sentence: a space, a separator Grapheme like ·, or nothing.
_Avoid_: Delimiter, spacing

**Writing System Type**:
A label on an Orthography saying how it uses its Script: alphabet, abjad, abugida, syllabary, logography, or featural.
_Avoid_: Script type

**Keyboard Layout**:
A mapping from physical keys to Graphemes, so the user can type a Script outside the app.
Each Script has one, and it maps a key position on one of four modifier layers (base, Shift, AltGr, and Shift+AltGr) to a Grapheme.
Key positions come from one physical model, the ISO/ANSI scan positions, which every export format shares.
Unmapped keys keep typing what they do on a US keyboard.
A key on a layer can also be a Dead Key.
A layout can start from a suggestion based on an Orthography, which puts each Grapheme on the key it looks or sounds like, with the most common Graphemes on the base layer, and keeps keys the user already mapped.
_Avoid_: Keymap, keyboard (on its own)

**Dead Key**:
A key on one layer of a Keyboard Layout that types nothing when it's pressed, and changes what the next key types.
Each following key and layer can have a result, the Grapheme it types instead after the Dead Key.
A following key without a result types the Dead Key's own text and then its own, and space types just the Dead Key's own text, which is whatever the key types on that layer.
Used for marks like abugida vowel signs, typed before the base Grapheme.
_Avoid_: Accent key, combining key, compose key (that's Linux's own way to do it)

## Texts

**Text**:
A passage written in one Language, made of Sentences.
_Avoid_: Document, corpus

**Carried Text**:
A Text marked to be carried into its Language's daughters, so you can read the same story told centuries later.
Each Recalculation rebuilds the daughter's **copy** of it: each word points at the daughter Entry inherited from the word's Entry,
with the daughter's Values that have the same Category and Value names, and the free translation is copied.
A word whose Entry has no inherited Entry in the daughter becomes an Unknown Word, spelled with its Form evolved down the link.
The copy keeps its record IDs, and is carried too, so the story goes on down the family.
A carried Sentence edited by hand in the copy is kept through Recalculation, like an Exception, until it's rebuilt.
Sentences added to the copy by hand stay, and a copy whose parent Text is gone, unmarked, or detached becomes the daughter's own.
Orthographies aren't carried, so the copy is read in the daughter's own.
A Word Order Shift on the link puts each carried Sentence's words in the new order (see Word Order Shift).
Carried words follow Grammatical Changes too. A Reanalysis or a Fusion changes what a word is built from, not which word or Paradigm cell it is,
so the carried word shows the new breakdown or the fused Affix through its Entry and cell. A Grammaticalization makes two words one:
its source word joins the word next to it that it can mark (a suffix looks before it first, a prefix after it), which takes the Affix's Values in its cell,
like *ed kot* 'eat go' becoming *ed-kot* 'eat-FUT'. With no such word next to it, the source word stays, since it lives on in the daughter.
When that word already marks the Category with an Affix, or has no cell for the Values, the app can't **map** the source word,
so it becomes an Unknown Word like one with no inherited Entry, and the Recalculation report lists its Sentence every time.
_Avoid_: Translated text, evolved text

**Seed Text**:
A well-known passage that ships with the app for translation practice, like *The North Wind and the Sun*, with its English Sentences in order,
its content words in dictionary form, and where it's from and why it's free to use.
Seeding a Text from one adds a Text whose Sentences have only their free translations, ready to translate,
then offers to add an unfinished Entry for each content word that no Entry has a matching Gloss for, like seeding from a Concept List.
_Avoid_: Template, sample text, corpus

**Sentence**:
One sentence of a Text, stored as an ordered list of tokens and a free translation, so it can be shown in any Orthography.
Each word points at an Entry and the Paradigm cell Values it uses, so the plain text is never stored.
A Sentence can have a translation and no tokens yet, like one seeded from a Seed Text.
_Avoid_: Line, string

**Unknown Word**:
A word typed in a Sentence that isn't in the Lexicon yet, kept as typed and flagged until it's coined as an Entry.
_Avoid_: Missing word, Lexical Gap (that's a native-language sense with no Definition)

**Interlinear Gloss**:
The standard linguistics layout for a Sentence: the text, its Morpheme breakdown, a Gloss for each Morpheme, and a free translation.
Each word is a column, and its Morphemes are split by hyphens in both lines, like `ʃat-i` over `cat-PL`.
A Root is glossed by its first Definition's first Gloss, and Values by their Leipzig abbreviations, with fused Values joined by a period, like `PST.PL`.
It can be exported as LaTeX, one `expex` example per Sentence, with the abbreviations in small caps.
_Avoid_: Breakdown, annotation

**Grammar Sketch**:
A readable write-up of a Language's sounds, Phonotactics, Grammar, and Orthographies, made for export as a PDF.
It has a title page with the Language's name and description, then a fixed list of sections, grouped into parts like the Sound System.
The Sound System's sections are the Phoneme Inventory (as IPA consonant and vowel charts), Phoneme Classes, Allophone Rules, Suprasegmentals,
and Phonotactics with example words.
Each section can be turned on or off, and each holds free-text notes, which go under its heading. The choices and notes are kept on the Language.
_Avoid_: Reference grammar (that's a much bigger book), summary

**Printable Dictionary**:
A Language's Lexicon exported as a PDF to read or print, with a title page with the Language's name and description.
It has one or both directions. Conlang to native language lists the Entries sorted by their spelling in the primary Orthography's
Collation Order, under a heading for each first Grapheme, and each shows its spelling, its Form in IPA, its Part of Speech,
its numbered Definitions, and its Etymons. The **native-language index** lists each Gloss once, sorted alphabetically, with the Entries it glosses.
Tag and Part of Speech filters limit the Entries in both directions, for a themed word list. Unfinished Entries are left out.
Spellings in a Script with Glyphs are set in its exported Script Font, which is embedded in the PDF.
_Avoid_: Lexicon (that's the Entries themselves), word list

## Change

**Language Change**:
Any change on a Descent link that turns a parent Language's features into a daughter's.
There are four kinds: Sound Change, Semantic Change, Grammatical Change, and Syntactic Change.
Each one is shown with its technical name and a plain description, has a Scope, and can be turned off without removing it.
_Avoid_: Evolution, mutation

Changes on a Descent link run in order, and that order (the relative chronology) matters.
A Change that's turned off keeps its place in the order, and Recalculation skips it.

**Sound Change**:
A Language Change that alters Phonemes in Forms, like "/p/ becomes /f/ between vowels".
It's written in the usual notation, `p > f / V_V`: the sounds that change, what they become, and a context.
Its Phoneme Classes are the parent Language's, and it changes every match in a Form at once.
Its context can also name a syllable position or a Suprasegmental in braces, like `k > x / {Coda}` or `V > ə / {unstressed}`,
and it can give or take away a Suprasegmental, like `V > {tone ˩} / _b`.
For those, Forms are split into syllables with the parent's Syllable Structures, and a Form that can't be split is skipped and reported.
You can type the notation or build it by answering plain questions (what changes, what it becomes, what comes before and after), which writes the same notation.
_Avoid_: Sound rule, transformation

**Leveling**:
A Grammatical Change that makes Irregular Forms regular again, like "feet" becoming "foots".
At its place in the link's order, every Paradigm cell of the Entries in its Scope is swapped for what the rules make at that point, and the Changes after it run on that.
So it takes away what the Changes before it made irregular, and a Change after it can make a new Irregular Form.
Recalculation then keeps no Irregular Form for a leveled cell unless a later Change made one. The Entry's own Form doesn't change, so Preview and Trace show nothing for it.
Hand-made Irregular Forms and Suppletion stay, unless the Scope is Sporadic and picks the Entry, which takes those off too. An Entry whose Exception keeps its Form is left alone.
_Avoid_: Regularization, Analogy (see Analogy for how they differ)

**Sound Change Catalog**:
The list of common kinds of Sound Change that ships with the app, like Lenition or Metathesis.
It also has other kinds of Language Change: Leveling, which has nothing to fill in but its Scope, and Analogy and Inflection Class Merge, which ask for the parent's Inflection Classes when they're added.
Each kind has its technical name, a plain description, and template Changes, and picking one adds those Changes to a link for the user to adjust.
The added Changes keep the kind's name and description, but nothing else ties them to the catalog. It has Category Changes too, like Value loss, and Grammaticalization.
The same catalog lists the six kinds of Semantic Change, whose template is a new Definition the user writes, so picking one opens its editor, and the Semantic split and Semantic merger, which open theirs.
_Avoid_: Preset, library, rule list

**Preview**:
What a Language Change would do to a daughter before it's kept: every Entry whose Form or Definitions would come out differently, with what the link makes of it without the Change and with it.
The Forms with it are what the Changes then give the daughter. A Form an Exception keeps at an Intermediate Stage goes on there, so the Changes after it run on it, but one kept at the end doesn't show. Nothing is saved.
It runs the Changes the way Recalculation does, with their Scopes and skipping ones that are off, except that the previewed Change runs even when it's off.
There are two shapes, and each kind of Change uses one. A Change that changes Entries, like a Sound Change, a Semantic Change, or a Reanalysis, is previewed Entry by Entry
(Descents.preview_change for one on the link, with `candidate` for an unsaved edit, and preview_new_change for one not added yet).
A Change that only changes the Grammar, like a Category Change or a Fusion, is previewed as the Grammar before and after it (Descents.preview_grammar).
A Change whose effect is only on Paradigms, like a Leveling or an Analogy, has nothing either one shows, so it isn't previewed.
_Avoid_: Dry run, simulation

**Trace**:
One Entry's history along a Descent link: its Form to start with, then its Form after each enabled Language Change, in order, and its Definitions too when a Semantic Change changes them.
If the inherited Entry has an Exception that keeps the Form, the Trace shows it going on where it's attached, and the later Changes run on it, so the last Form is what Recalculation gives the inherited Entry. Nothing is saved.
Preview and Trace both show a Form a Change had to skip, like one it can't split into syllables, the same as Recalculation reports it.
_Avoid_: Derivation (that's a word-building term), history log

**Intermediate Stage**:
A named point partway through a Descent link's Changes, like "Middle Proto-X", that shows what the Entries and the Grammar looked like at that point without being a full Language.
It has no Lexicon, Grammar, or Texts of its own.
Only its name and place are kept: its place is how many of the link's Changes come before it, and its Lexicon and Grammar are worked out from the parent's by running them.
Reordering the Changes doesn't move it, but adding or removing a Change before it keeps the same Changes before it.
Its Lexicon shows the Forms kept by Exceptions attached at it, or at a Stage before it, and the Definitions as the Semantic Changes before it left them.
Removing it asks whether the Exceptions attached at it move to the end of the link or are removed too.
_Avoid_: Checkpoint, snapshot, sub-language

**Promotion**:
Turning an Intermediate Stage into a full Language, which splits its Descent link in two at that point.
The new Language goes between the parent and the daughter, with copies of the parent's sounds, the Stage's Lexicon, and the parent's Grammar, inherited down the link into it.
The Changes before the Stage go on the link into it and the ones after on the link out of it, in order, with Scopes that pick the same Entries.
The Exceptions attached at or before the Stage move into it as hand edits, and the later ones stay on the daughter.
The daughter's inherited Etymons then point at the new Language's Entries, and Recalculating the daughter gives every Form it had before.
_Avoid_: Conversion, upgrade

**Shared Ancestor**:
A Language the app suggests putting between a parent and two or more of its daughters whose Descent links start with the same Changes.
Two Changes are the same when they're the same kind, with the same notation and Scope, and both on or both off. Their names don't count.
The shared Changes stop before any Intermediate Stage with Exceptions attached, since those are hand edits for one daughter only.
Accepting it splits the first daughter's link like Promotion, and the other daughters' links then start at the new Language without the shared Changes.
Their Stages within the shared Changes move to the link into the new Language, and their Exceptions stay with them.
Nothing changes until the suggestion is accepted, and Recalculating each daughter afterwards gives every Form it had before.
_Avoid_: Merge, common parent

**Scope**:
Which Entries a Language Change applies to, checked on the parent Entry each inherited Entry comes from.
It's Regular or Sporadic, and either kind can filter by the parent's Parts of Speech and Inflection Classes, and by Tags.
An Entry passes a filter if it has any of the filter's values, and has to pass every filter in use, so "verbs tagged old or rare" is one Scope.
New Changes are Regular with no filters.
_Avoid_: Filter, target

**Regular Change**:
A Language Change whose Scope is every Entry that matches its conditions.
_Avoid_: Sound law (fine in casual talk), global change

**Sporadic Change**:
A Language Change whose Scope is a chosen set of the parent's Entries, like *brid* becoming *bird* and no other word.
_Avoid_: Irregular change, one-off

**Semantic Change**:
A Language Change that alters an Entry's Definitions, like a meaning getting broader.
It's one of six named kinds: Broadening and Narrowing (a meaning gets wider or narrower), Amelioration and Pejoration (nicer or worse), and Metaphor and Metonymy (a new meaning by likeness or by association).
The kind is the label that teaches the term. What the change does is its new Definition, written in the user's own words, which replaces one Definition of each Entry in its Scope (the first, unless it picks another), so every kind runs the same way.
An Entry without that Definition is skipped and reported, like a Form a Sound Change can't split.
The changed Definition's Concept Reference is cleared, unless the Change keeps the old one or links a new one.
It's added from the Change list or the catalog, where each kind shows its technical name and plain description, and is named for its kind until the user renames it.
_Avoid_: Meaning shift, sense change

**Semantic split**:
A Semantic Change that gives some of one Polysemous Entry's Definitions Entries of their own in the daughter, so its meanings can go their own ways.
It picks the parent Entry and the Definitions each new Entry takes, by position where the split sits on the link. The Entry keeps the rest, and its ID, so it has to keep at least one.
Each new Entry has the same Form and an inherited Etymon to the parent Entry, and is made by the Change, which finds it again each Recalculation so it keeps its ID.
The Changes after the split run on each new Entry on its own, and a new Entry can have an Exception, which goes at the end of the link.
Carried Texts keep pointing at the Entry that kept the ID. A split that no longer fits, like after a merger before it, is skipped and reported, and its new Entries go.
_Avoid_: Homonym split, sense split

**Semantic merger**:
A Semantic Change that makes two of an Entry's Definitions one, by position, so meanings collapse together.
The merged Definition goes where the first was, with both Definitions' Glosses and terms in order without repeats and both descriptions.
Its Concept Reference stays if the two agree or only one has one, and is cleared otherwise. An Entry with fewer Definitions is left alone, so a Regular Scope works.
_Avoid_: Definition join

**Grammatical Change**:
A Language Change that alters Morphemes or Grammar, like a full word turning into an Affix.

**Analogy**:
A Grammatical Change that moves the Entries in its Scope into a model Inflection Class, so they inflect by its rules, like *dive, dived* becoming *dive, dove* after *drive, drove*.
Only Entries of the model Class's Part of Speech move. A moved Entry's Paradigm is worked out as if the parent Entry had been in the model Class all along, so its Recalculation Irregular Forms only stay where the Changes make the new pattern irregular. The parent Entry's own Irregular Forms still evolve.
Leveling and Analogy both make words inflect more alike, but Leveling keeps an Entry in its own Inflection Class and makes its Paradigm regular by that Class's rules, while Analogy moves it into another Class, so it follows that Class's pattern, regular or irregular.
A Leveling after an Analogy levels to the Class the Entry moved into.
_Avoid_: Regularization (that's Leveling), reclassification

**Inflection Class Merge**:
A Grammatical Change that folds one Inflection Class into another of the same Part of Speech, so the daughter only has the one that survives, and the merged Class's Entries inflect by its rules.
The merged Class and its rules are gone from the daughter. A Part of Speech's default Class can't be the one that goes, but other Classes can merge into it.
It takes the whole Class, so it has no Scope.
_Avoid_: Class collapse, Analogy (that moves chosen Entries, not a whole Class)

**Category Change**:
A Grammatical Change that adds or removes a Grammatical Category, or one Value of a Category, like a daughter gaining a dual or losing case.
Its Category or Value is the parent's, or one an earlier Change on the same link made, and it follows that record even when it's renamed.
Adding a Value gives the daughter's Paradigms cells for it. Removing one drops its cells, every Inflection rule that marks it (fused ones too), and the Irregular Forms in its cells.
It changes only the Grammar, so it has no Scope, and it's previewed as the Grammar before and after it.
_Avoid_: Grammar edit, feature change

**Fusion**:
A Grammatical Change where two Affixes that are used together, like a past -ta and then a plural -pi, merge into one portmanteau Affix, -tapi, that marks both Values at once (glossed PST.PL).
It's how agglutinative grammar becomes fusional.
It names two of the parent's prefixes, or two suffixes, in the order they're written in a word.
In each Inflection Class that uses them together, the cells with both their Values get one rule attaching the fused Affix instead, and each of the two keeps marking the cells without the other's Value, so -ta marks past singular and -pi present plural.
The fused Affix is a **made Entry** of the Fusion (see below), so it keeps its ID from one Recalculation to the next, and its Form and Gloss are edited on the Fusion.
A word built from the first Affix right before the second, like *kat+ta+pi*, is built from the fused Affix instead, *kat+tapi*.
Its Form is the two Forms as the Changes before it left them, joined, unless the Fusion gives one, and the Changes after it run on it. Its Gloss is the fused Values' abbreviations, unless it gives one.
Its Scope picks the Inflection Classes it fuses in. It never sets the Morphological Type, which stays the user's label.
_Avoid_: Merger (that's a Sound Change), portmanteau Change

**Reanalysis**:
A Grammatical Change that redraws the Morpheme boundaries of one of the parent's words, like *a napron* becoming *an apron*, or *hamburger* coming apart as *ham* + *burger*.
It moves a boundary, splits a Morpheme, or joins Morphemes, and the word's Form and Definitions stay the same.
The boundaries are drawn on the word's Form where the Change sits on the link, so when earlier Changes later make that Form a different length, the Change skips the word and the report says why.
Each new part either keeps one of the parent's Roots or Affixes, or is a **made Morpheme**: a new Root or Affix the Change makes in the daughter from that part of the Form, with the Gloss the user gives it (it starts as the Gloss of the old Morpheme the part overlaps most).
A made Morpheme is a made Entry of its Change (see below).
_Avoid_: Rebracketing (fine in casual talk), resegmentation

**Made Entry**:
An Entry in a daughter that a Language Change on a link made, rather than one inherited from a parent Entry, like a Reanalysis's made Morpheme or a Fusion's fused Affix.
It's keyed by the Change and which of the Change's Entries it is (its *made by*), not by an Etymon, since it has no parent Entry, and Recalculation finds it again by that key, so it keeps its record ID.
Every Change that makes Entries does it this way, so the Changes that split, merge, or grammaticalize Entries make them the same way too.
It belongs to its Change: Recalculation remakes its Form, Definitions, and role from the Change each time, the later Changes on the link run on it, and it goes when the Change no longer makes it.
So it has no Exception: it's edited on its Change. Inflection rules and word breakdowns can name it, and the daughter's copies point at the daughter's Entry.
Detaching the daughter makes it the daughter's own, and Recalculation leaves it alone from then on.
_Avoid_: Stand-in Entry (that's only the made Entry's starting point inside a run of the Changes)

**Grammaticalization**:
A Grammatical Change that turns one of the parent's words into an Affix in the daughter, like English "going to" becoming the future "gonna".
The daughter gets a new Affix Entry made from the word (the word itself stays too), and, on the link that carries the Grammar, an Inflection rule in each Inflection Class
whose Part of Speech has the marked Categories, attaching the Affix for the Values it marks. It can mark Values the Grammar has by then, or add a new one.
The Affix starts with the word's Form as the Changes before it left it, or a shape the Change gives, and the Changes after it shape it, so its place in the order matters.
The new rule goes just before any rule for the same Values, so it takes their place, and the parent's Paradigm cells for those Values start afresh from it instead of becoming Irregular Forms.
The Affix is a Made Entry of the Grammaticalization, so it keeps its ID from one Recalculation to the next and is edited on the Change, not by an Exception.
The new Value and rule keep hand edits as Grammar Exceptions. After a Detach, the Affix becomes the daughter's own.
In Carried Texts, the word joins the word next to it that it marks (see Carried Text).
_Avoid_: Affixation, word-to-affix

**Syntactic Change**:
A Language Change that alters sentence structure, like a shift in Word Order. It changes the whole Language, so it has no Scope.
Carried Texts follow it: each carried Sentence is rebuilt from the parent's words put through the link's Syntactic Changes.

**Word Order Shift**:
The first Syntactic Change: the Word Order goes from one order to another, like SOV to SVO.
It only runs where the Word Order is the one it shifts from by the time it's reached, so a Stage before it shows the old Word Order.
Words have no syntax yet, so in a carried Sentence it finds the verb, and the nouns heading the subject and object, by their Parts of Speech, which it names.
A Sentence it can't sort out keeps the parent's order, and Recalculation reports it.
_Avoid_: Syntax change, reordering rule

**Recalculation**:
Rebuilding a daughter Language's inherited Entries and Inherited Grammar from its parents by running the Language Changes again.
It only happens when the user asks for it.
Each link's Changes run in order on the whole parent Language at once, its Entries and its Grammar, so a Change can change either.
Each parent Entry gives one inherited Entry, with the Form and Definitions the Changes made, which keeps its record ID (and its Definitions theirs) from one Recalculation to the next, and one whose parent Entry is gone is removed.
With two parents, a parent Entry that shares an ancestor Entry with one the daughter already got down another link joins it instead, as another inherited Etymon (see Competing Forms).
The first link also carries the Inherited Grammar, with its Grammar Exceptions on top.
The inherited Entry takes its parent Entry's Morpheme role, and the daughter's Part of Speech and Inflection Class carried from the parent Entry's ones (or, down another link, the daughter's ones with the same names).
An Analogy or Inflection Class Merge on the way gives it the Class it moved into instead, and its Paradigm cells are worked out by that Class's rules.
An inherited word takes its parent word's Morpheme breakdown, made of the daughter's Entries inherited from those Morphemes, or the one a Reanalysis redrew. A word whose parent has no breakdown keeps the one it has.
The Changes also run on every cell of the parent Entry's Paradigm, and a cell that comes out different from what the daughter's own Inflection rules make is kept as an Irregular Form.
A cell a Leveling leveled starts from what it made there, and only the Changes after the Leveling run on it.
Cells are matched across the two Grammars by where the daughter's Values came from, or by their Categories' and Values' names down another link.
Then the Entry's Exception, if it has one, goes on top. One attached at an Intermediate Stage puts its Form on there instead: the Changes before the Stage run, then the kept Form replaces what they made, then the Changes after the Stage run on it.
It reports the inherited Entries it added, changed, and removed, with their old and new Forms, the ones whose Definitions changed, how many Irregular Forms it added, changed, and removed, and the Inherited Grammar records it added, changed, and removed.
A daughter is **out of date** when anything a link into it reads has changed since its last Recalculation: the parent's Entries with their Grammar, Paradigms, and Morpheme breakdowns, the parent's whole Grammar for the first link, the Changes and their Scopes, the parent's Grammar when a Leveling is on another link, the parent's Phonotactics when a Change needs syllables, the link's Exceptions and Grammar Exceptions and the Stages they're attached at, and what the daughter's own Inflection rules make of its inherited Entries.
Intermediate Stages without Exceptions don't count, and neither does a Stage's name.
Last, it rebuilds the daughter's copies of its parents' Carried Texts, and the Carried Texts and those copies count for out of date too.
Recalculating a Language also updates its Loanwords that follow their source, even when it has no parents.
It's out of date, too, when updating one would change it: when its source Entry's Form or Definitions changed, or the borrower's own Phonotactics now adapt the Form differently.
_Avoid_: Refresh, sync, regenerate

**Exception**:
A hand edit to an inherited Entry, attached at a point on a Descent link (an Intermediate Stage or the end), that's kept through Recalculation.
Changes after that point still apply to it, so a Form kept at a Stage is the Form there, and the Entry's Form is what the later Changes make of it.
New Exceptions go at the end, and the user can move one to a Stage. It moves with its Stage.
It keeps the Form, the Definitions, or both, and the parts it doesn't keep still come from the parent.
Kept Definitions always go on at the end of the link, wherever the Exception is attached, so a hand-edited meaning wins over every Semantic Change.
Removing it brings back what the Changes make the next time the daughter is Recalculated.
Detaching the daughter from the link folds it into its Entry.
An Exception that keeps the Form, wherever it's attached, also stops Recalculation from making Irregular Forms for the Entry, since its Form no longer comes from the parent's, so it inflects by the daughter's own rules. Hand-made Irregular Forms stay.
The Entries inherited from it further down the family still get theirs, since the Language inherited its parent's Inflection rules, so its cells for the kept Form are history too.
A pick of one of the parents' Competing Forms is different: it takes that parent's Paradigm instead.
_Avoid_: Override, irregular (that's a grammar term)

**Grammar Exception**:
A hand edit to a daughter's Inherited Grammar, kept on the link that carries it so it survives Recalculation, like an Exception is for an Entry.
It's for one computed record, or for the Word Order or the Morphological Type, and keeps the parts that were edited: a name, a Value's abbreviation, a Category's Parts of Speech, or what an Inflection rule does. The parts it doesn't keep still come from the parent.
Removing an inherited record keeps a **removed** one, so Recalculation leaves the record out. A record removed along with what it's in, like the Values of a removed Category, needs none of its own.
Editing a part back to what the parent makes drops it. One for a record the parent no longer has goes with it.
Removing it brings back what the Changes make the next time the daughter is Recalculated.
_Avoid_: Grammar override

**Competing Forms**:
The different Forms that two parents give one inherited Entry.
A daughter's Entry gets an inherited Etymon from each parent whose Entry shares an ancestor Entry with it, like a Proto-Language word that came down two lines of descent. Entries that only mean the same thing aren't joined.
They're joined when the second one is first inherited, and Entries made separately stay separate.
Recalculation never guesses: until you pick, the Entry has its first parent's Form, Definitions, Grammar, and Paradigm, and it's flagged.
The **pick** is kept as an Exception that keeps the Form, so it survives Recalculation; a hand-edited Form counts as a pick too.
A pick that is one of the parents' Forms takes that parent's Paradigm, so its Irregular Forms come from there. Any other Form inherits none, like any Exception that keeps a Form.
Removing the Exception unpicks it, and losing the first parent's Entry makes the Entry take everything from the next one.
_Avoid_: Conflict, clash, merge

## Translation

**Translator**:
A separate tool that turns native-language text into Sentences in a Language, and Sentences back into native-language text.
It works by matching word senses to Definitions through their Concept References.
_Avoid_: Translation service, AI

**Analyzer**:
The part of the Translator that reads native-language text: it splits it into sentences and words, and gives each word a lemma, its Universal Dependencies Part of Speech and features, its role in the clause (subject, verb, object, or other), and its candidate WordNet senses, most likely first.
It's the only place an NLP library comes in (ADR 0007).
_Avoid_: Parser, NLP

**Lexical Gap**:
A native-language sense that has no matching Definition in a Language.
Until it's filled, it stands in its Sentence as an Unknown Word.
_Avoid_: Missing word, unknown word

## Reserved

These words are set aside for later, so don't use them for anything else.

**Accent**:
A regional way of pronouncing a Language, made of its own Allophone Rules.
