# Wordweaver

A toolbox for building constructed languages (conlangs).
This glossary covers the words we use for the languages, their sounds, their words, and how they're written and how they change.

## Projects and languages

**Project**:
A collection of Languages and Scripts, such as one language family or a whole invented world.
_Avoid_: Workspace, file

**Language**:
One conlang inside a Project, with its own Phoneme Inventory, Lexicon, Grammar, and Orthographies.
_Avoid_: Conlang (fine in casual talk, but not as a model name), project

**Descent**:
The link from a parent Language to a daughter Language that evolved from it.
A Language can have any number of parents and daughters.
A Project's Descent links make a family tree, or a graph when a Language has more than one parent.
_Avoid_: Inheritance (as a Language-level link), child, fork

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
_Avoid_: Syllable pattern, template, constraint

**Onset**, **Nucleus**, **Coda**:
The beginning, core, and end of a syllable.

**Phonotactic Constraint**:
A rule that bans or limits which Phonemes can appear where, such as "no /ŋ/ in an Onset" or "no stops in a word's last Coda".
A constraint can depend on where the syllable sits in the word.
A constraint can also require two spots to share an IPA feature, like "a Coda nasal matches the place of the next Onset".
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
It defaults to English and decides which open dictionary is searched for Concept References.
_Avoid_: Native language (fine in casual talk), locale

**Concept Reference**:
An optional link from a Definition to one exact sense in an open dictionary, such as an Open English WordNet synset or a Concepticon concept.
_Avoid_: Dictionary link, source

**Concept List**:
A published list of Concepticon concepts in a set order, like the Swadesh 100.
Seeding a Lexicon from one adds an unfinished Entry for each concept that isn't linked yet, with a Gloss and a Concept Reference.
_Avoid_: Word list, Swadesh list (that's just one Concept List)

**Polysemy**:
When one Entry has several related Definitions, like one word meaning both "river" and "road".
_Avoid_: Multiple meanings

**Homophone**:
One of two or more separate Entries that share a Form but have unrelated Definitions.
They may or may not be spelled the same.
_Avoid_: Duplicate

**Etymon**:
An earlier Entry that an Entry came from.
Each Etymon is marked inherited (from a parent Language, down one Descent link) or borrowed (from any other Language), and an Entry can have several.
A compound or a blend has one for each word it came from, in order.
Borrowed Etymons can be added and removed by hand, but only Recalculation adds or removes inherited ones.
An Entry with an inherited Etymon is an **inherited Entry**: Recalculation made it, and rebuilds it from that Etymon each time.
_Avoid_: Source, origin, ancestor

**Coinage**:
An Entry with no Etymon, made up from scratch by the user or the Word Generator.
_Avoid_: New word, original

**Borrowing**:
An Entry one Language takes from another Language, usually one it doesn't descend from.
Recalculation never rebuilds it, even when it was taken from a parent.
_Avoid_: Import, copy

**Loanword**:
A Borrowing that takes the source Entry's Form and Definitions, with the Form adapted to the borrower's sounds.
Adapting swaps each Phoneme the borrower doesn't have for the closest one it does, then drops or adds sounds until the Form passes the borrower's Phonotactics.
_Avoid_: Loan, foreign word

**Calque**:
A Borrowing that takes the source Entry's meaning and structure, but builds it from the borrower's own Morphemes.
It gets the source Entry's Definitions, and the Morphemes are its Morpheme breakdown. Its Form starts as their Forms joined in order.
_Avoid_: Loan translation (fine as a plain-language label)

**Word Generator**:
The tool that invents new Forms that follow a Language's Phonotactics and Phoneme Frequencies, skipping Forms already in the Lexicon.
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
_Avoid_: Exception (that's a hand edit on a Descent link), override

**Suppletion**:
An Irregular Form built from a different Root, like English "go" and "went", which it points at.
_Avoid_: Replacement

**Word Order**:
The basic order of subject, verb, and object in a sentence, like SOV or SVO.

**Morphological Type**:
How a Language builds words: isolating, agglutinative, fusional, or polysynthetic.
_Avoid_: Language type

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

**Script Font**:
A Script exported as an OpenType font, with each Grapheme that has a Glyph on its code point, so the Script can be used in other apps.
It has the name and version set on the Script, which default to the Script's name and 1.000.
_Avoid_: Font (on its own, that's the font a Script is shown in), typeface

**Orthography**:
A Language's conventions for writing its Forms in a Script, including Spelling Rules, punctuation, capitalization, and word breaks.
A Language can have several, with one marked as primary, and several Languages can write with the same Script.
_Avoid_: Writing system, spelling, romanization (that's just one Orthography)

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

**Sentence**:
One sentence of a Text, stored as an ordered list of tokens and a free translation, so it can be shown in any Orthography.
Each word points at an Entry and the Paradigm cell Values it uses, so the plain text is never stored.
_Avoid_: Line, string

**Unknown Word**:
A word typed in a Sentence that isn't in the Lexicon yet, kept as typed and flagged until it's coined as an Entry.
_Avoid_: Missing word, Lexical Gap (that's a native-language sense with no Definition)

**Interlinear Gloss**:
The standard linguistics layout for a Sentence: the text, its Morpheme breakdown, a Gloss for each Morpheme, and a free translation.
Each word is a column, and its Morphemes are split by hyphens in both lines, like `ʃat-i` over `cat-PL`.
A Root is glossed by its first Definition's first Gloss, and Values by their Leipzig abbreviations, with fused Values joined by a period, like `PST.PL`.
_Avoid_: Breakdown, annotation

**Grammar Sketch**:
A readable write-up of a Language's sounds, Phonotactics, Grammar, and Orthographies, made for export.
_Avoid_: Reference grammar (that's a much bigger book), summary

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
You can type the notation or build it by answering plain questions (what changes, what it becomes, what comes before and after), which writes the same notation.
_Avoid_: Sound rule, transformation

**Sound Change Catalog**:
The list of common kinds of Sound Change that ships with the app, like Lenition or Metathesis.
Each kind has its technical name, a plain description, and template Changes, and picking one adds those Changes to a link for the user to adjust.
The added Changes keep the kind's name and description, but nothing else ties them to the catalog.
_Avoid_: Preset, library, rule list

**Preview**:
What a Language Change would do to a daughter before it's kept: every Entry whose Form would come out differently, with its Form from the link without the Change and with it.
The Forms with it are what Recalculation then gives the daughter. Nothing is saved.
_Avoid_: Dry run, simulation

**Trace**:
One Entry's history along a Descent link: its Form to start with, then its Form after each enabled Language Change, in order.
The last Form is what Recalculation gives the inherited Entry. Nothing is saved.
_Avoid_: Derivation (that's a word-building term), history log

**Intermediate Stage**:
A named point partway through a Descent link's Changes, like "Middle Proto-X", that shows what the Entries looked like at that point without being a full Language.
It has no Lexicon, Grammar, or Texts of its own.
_Avoid_: Checkpoint, snapshot, sub-language

**Promotion**:
Turning an Intermediate Stage into a full Language, which splits its Descent link in two at that point.
_Avoid_: Conversion, upgrade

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

**Grammatical Change**:
A Language Change that alters Morphemes or Grammar, like a full word turning into an Affix.

**Syntactic Change**:
A Language Change that alters sentence structure, like a shift in Word Order.

**Recalculation**:
Rebuilding a daughter Language's inherited Entries from its parents by running the Language Changes again.
It only happens when the user asks for it.
Each parent Entry gives one inherited Entry, which keeps its record ID from one Recalculation to the next, and one whose parent Entry is gone is removed.
The inherited Entry takes its parent Entry's Morpheme role, and the daughter's own Part of Speech and Inflection Class with the same names.
The Changes also run on every cell of the parent Entry's Paradigm, and a cell that comes out different from what the daughter's own Inflection rules make is kept as an Irregular Form.
Cells are matched across the two Grammars by their Categories' and Values' names.
_Avoid_: Refresh, sync, regenerate

**Exception**:
A hand edit to an inherited Entry, attached at a point on a Descent link (an Intermediate Stage or the end), that's kept through Recalculation.
Changes after that point still apply to it.
_Avoid_: Override, irregular (that's a grammar term)

## Translation

**Translator**:
A separate tool that turns native-language text into Sentences in a Language, and Sentences back into native-language text.
It works by matching word senses to Definitions through their Concept References.
_Avoid_: Translation service, AI

**Lexical Gap**:
A native-language sense that has no matching Definition in a Language.
_Avoid_: Missing word, unknown word

## Reserved

These words are set aside for later, so don't use them for anything else.

**Accent**:
A regional way of pronouncing a Language, made of its own Allophone Rules.
