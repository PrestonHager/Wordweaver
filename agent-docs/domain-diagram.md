# Domain Diagram

How the terms in `CONTEXT.md` relate to each other.
It's split into diagrams by area, because one big diagram is too much for Mermaid to lay out.
Class names are the glossary terms with the spaces removed.

Update this whenever `CONTEXT.md` changes.

## Projects and change

```mermaid
classDiagram
    direction LR
    Project "1" *-- "*" Language
    Project "1" *-- "*" Script
    Language "*" --> "1" LanguageKind : Proto-Language, Language, Dialect, Creole
    Language "1" *-- "*" Descriptor : ordered
    Language "1" --> "*" Descent : parent
    Descent "*" --> "1" Language : daughter
    Descent "1" *-- "*" LanguageChange : ordered
    Descent "1" *-- "*" IntermediateStage : between Changes
    IntermediateStage ..> LanguageChange : views the Lexicon and Grammar after the ones before it
    SoundChange --|> LanguageChange
    SemanticChange --|> LanguageChange
    GrammaticalChange --|> LanguageChange
    SyntacticChange --|> LanguageChange
    WordOrderShift --|> SyntacticChange
    WordOrderShift ..> PartOfSpeech : finds verbs and nouns by the parent's
    Fusion --|> GrammaticalChange
    Fusion ..> Affix : merges two of the parent's into one new
    Fusion ..> InflectionClass : one rule for both Values in each that uses them together
    Fusion ..> MadeMorpheme : makes the fused Affix as
    SoundChangeCatalog ..> Fusion : lists
    Reanalysis --|> GrammaticalChange
    Reanalysis ..> Entry : redraws a word's Morpheme boundaries
    Reanalysis ..> MadeMorpheme : makes the new parts
    Recalculation ..> MadeMorpheme : remakes from its Change
    Detach ..> MadeMorpheme : makes the daughter's own
    class MadeMorpheme["made Entry"]
    SoundChange ..> Form : rewrites
    SoundChange ..> PhonemeClass : contexts from the parent
    SoundChangeCatalog ..> SoundChange : templates for
    Leveling --|> GrammaticalChange
    Leveling ..> IrregularForm : takes Recalculated ones off, in its Scope
    Leveling ..> Paradigm : makes regular partway along the link
    SoundChangeCatalog ..> Leveling : lists
    Analogy --|> GrammaticalChange
    InflectionClassMerge --|> GrammaticalChange
    Analogy ..> InflectionClass : moves Entries into the model
    InflectionClassMerge ..> InflectionClass : folds one into another
    CategoryChange --|> GrammaticalChange
    CategoryChange ..> GrammaticalCategory : adds or removes
    CategoryChange ..> Value : adds or removes
    SoundChangeCatalog ..> CategoryChange : templates for
    SoundChangeCatalog ..> Analogy : lists
    SoundChangeCatalog ..> InflectionClassMerge : lists
    Leveling ..> Analogy : levels to the Class it moved into
    SoundChangeCatalog ..> SemanticChange : lists the six kinds of
    SemanticChange ..> Definition : replaces one, in the user's words
    SemanticChange ..> ConceptReference : clears, keeps, or links
    SemanticSplit --|> LanguageChange
    SemanticMerger --|> LanguageChange
    SemanticSplit ..> Entry : gives some Definitions new inherited Entries, made_by the split
    SemanticMerger ..> Definition : makes two one
    Grammaticalization --|> GrammaticalChange
    Grammaticalization ..> Entry : makes a new Affix Entry from a parent word
    Grammaticalization ..> Inflection : adds a rule attaching the Affix
    Grammaticalization ..> Value : marks, or adds
    SoundChangeCatalog ..> Grammaticalization : lists
    Preview ..> LanguageChange : without and with
    Preview ..> Entry : lists changed
    Trace ..> Entry : follows one
    Trace ..> LanguageChange : step per enabled
    SoundChange ..> SyllableStructure : splits Forms with the parent's
    SoundChange ..> Suprasegmental : checks and changes Stress, Tone, Length
    LanguageChange "1" --> "1" Scope
    RegularChange ..> Scope : all matching Entries
    SporadicChange ..> Scope : chosen Entries
    Scope ..> Entry : picks
    Scope ..> PartOfSpeech : filters by
    Scope ..> InflectionClass : filters by
    Scope ..> Tag : filters by
    Promotion ..> IntermediateStage : turns into Language
    Promotion ..> Descent : splits in two at the Stage
    Promotion ..> ChangeException : moves ones at or before the Stage into the new Language
    SharedAncestor ..> Descent : suggested when daughters' links start with the same Changes
    SharedAncestor ..> Promotion : splits the first link the same way
    SharedAncestor ..> LanguageChange : holds the shared ones
    class SharedAncestor["Shared Ancestor"]
    Recalculation ..> Descent : reruns Changes
    Recalculation ..> Entry : rebuilds inherited
    Recalculation ..> Etymon : follows inherited
    Recalculation ..> Descent : marks up to date
    Recalculation ..> Paradigm : evolves every cell of
    Recalculation ..> IrregularForm : keeps mismatched cells as
    Recalculation ..> InheritedGrammar : carries down the first link
    InheritedGrammar ..> PartOfSpeech : computed from the parent's
    InheritedGrammar ..> GrammaticalCategory : computed from the parent's
    InheritedGrammar ..> InflectionClass : computed from the parent's, with rules
    InheritedGrammar ..> WordOrder : computed from the parent's
    class InheritedGrammar["Inherited Grammar"]
    Descent "1" *-- "*" GrammarException : on the first link
    GrammarException ..> InheritedGrammar : hand edit kept
    Recalculation ..> GrammarException : puts back after the Changes
    Detach ..> InheritedGrammar : makes the daughter's own
    Etymon ..> Descent : inherited down
    ChangeException ..> Entry : hand edit kept
    ChangeException ..> IntermediateStage : attached at
    Descent "1" *-- "*" ChangeException : attached at the end or a Stage
    Recalculation ..> ChangeException : puts back at its Stage or after the Changes
    ChangeException ..> IrregularForm : a kept Form stops Recalculated ones
    Recalculation ..> CompetingForms : joins Entries that share an ancestor
    CompetingForms ..> Entry : two inherited Etymons, different Forms
    CompetingForms ..> ChangeException : the pick is kept as
    class CompetingForms["Competing Forms"]
    Detach ..> Descent : takes away
    Detach ..> Entry : makes inherited ones ordinary
    Detach ..> Etymon : keeps, detached
    Detach ..> ChangeException : folds into the Entry
    Detach ..> IrregularForm : turns Recalculated ones hand-made
    class ChangeException["Exception"]
```

## Translation

```mermaid
classDiagram
    direction LR
    Translator ..> Sentence : produces and reads
    Translator ..> Analyzer : reads native text with
    Translator ..> ConceptReference : matches senses by
    ConceptReference ..> Definition : points from
    Translator ..> LexicalGap : reports
    LexicalGap ..> WordGenerator : can be filled by
    LexicalGap ..> UnknownWord : stands in the Sentence as
```

## Sounds

```mermaid
classDiagram
    direction LR
    Language "1" *-- "1" PhonemeInventory
    Language "1" *-- "1" Phonotactics
    PhonemeInventory "1" o-- "*" Phoneme
    PhonemeClass "*" o-- "*" Phoneme : groups
    Phoneme "1" --> "0..1" PhonemeFrequency
    Phoneme "1" --> "*" Allophone
    Phonotactics "1" *-- "*" SyllableStructure
    Phonotactics "1" *-- "*" PhonotacticConstraint
    Phonotactics "1" *-- "*" AllophoneRule
    AllophoneRule ..> Allophone : picks
    SyllableStructure ..> PhonemeClass : Onset, Nucleus, Coda, by label
    Phonotactics ..> Form : splits into syllables and checks
    SyllableStructure ..> Suprasegmental : Stress, Tone, Length
    PhonotacticConstraint ..> PhonemeClass : limits
    WordGenerator ..> Phonotactics : follows
    WordGenerator ..> PhonemeFrequency : weighs by
```

## Words

```mermaid
classDiagram
    direction LR
    Language "1" *-- "1" Lexicon
    Lexicon "1" *-- "*" Entry
    Entry "1" *-- "1" Form
    Entry "1" *-- "1..*" Definition
    Definition "1" o-- "*" Gloss
    Definition "1" --> "0..1" ConceptReference
    Project "1" --> "1" GlossLanguage
    Gloss ..> GlossLanguage : written in
    GlossLanguage ..> ConceptReference : picks the wordnet to search
    Entry "1" --> "*" Etymon : came from
    Etymon ..> Entry : earlier Entry
    Borrowing --|> Etymon
    Loanword --|> Borrowing
    Calque --|> Borrowing
    Loanword ..> Phonotactics : Form adapted to
    Loanword ..> PhonemeInventory : sounds swapped into
    Recalculation ..> Loanword : updates one that follows its source
    Calque ..> Morpheme : built from the borrower's
    WordGenerator ..> Form : coins
    Entry "*" --> "*" Tag
    ConceptList ..> Lexicon : seeds unfinished Entries
    ConceptList ..> ConceptReference : links each seeded Entry
    LIFTExport ..> Lexicon : exports
    LIFTExport ..> Orthography : spells with the primary
    LIFTExport ..> GlossLanguage : glosses in
    Entry ..> Morpheme : is or is built from, in order
    Root --|> Morpheme
    Affix --|> Morpheme
    Affix "*" --> "1" AffixType : prefix, suffix, infix, circumfix
    Affix "1" --> "0..1" InfixPosition : an infix has one
    InfixPosition ..> PhonemeClass : goes next to the first or last of
    Affix "1" --> "0..1" CircumfixParts : a circumfix splits into
```

## Grammar

```mermaid
classDiagram
    direction LR
    Language "1" *-- "1" Grammar
    Grammar "1" *-- "*" PartOfSpeech
    Grammar "1" *-- "*" GrammaticalCategory
    Grammar "1" *-- "*" DerivationRule
    Grammar "1" --> "1" WordOrder
    Grammar "1" --> "1" MorphologicalType
    MorphologicalTypeHint ..> MorphologicalType : says the Grammar no longer fits
    GrammaticalCategory "1" *-- "*" Value
    GrammaticalCategory "*" --> "*" PartOfSpeech : applies to
    PartOfSpeech "1" *-- "1..*" InflectionClass
    PartOfSpeech "1" --> "1" DefaultInflectionClass : one of its Classes
    DefaultInflectionClass --|> InflectionClass
    InflectionClass "1" *-- "*" InflectionRule : ordered
    Entry "*" --> "0..1" PartOfSpeech
    Entry "*" --> "0..1" InflectionClass : the default if none
    InflectionRule "*" --> "1..*" Value : marks
    InflectionRule "1" *-- "1" MorphemeAction
    DerivationRule "*" --> "1" PartOfSpeech : from
    DerivationRule "*" --> "1" PartOfSpeech : to
    DerivationRule "1" *-- "1" MorphemeAction
    MorphemeAction ..> Affix : attaches
    MorphemeAction ..> RootChange : or makes
    MorphemeAction "1" --> "0..1" Condition : A _ B
    RootChange ..> Root : changes a sound in
    Condition ..> PhonemeClass : can name
    Condition ..> Phoneme : can name
    Derivation ..> DerivationRule : applies
    Derivation ..> Entry : makes new
    Entry "*" --> "0..1" Entry : derived from
    Entry "*" --> "0..1" DerivationRule : derived by
    Entry "1" --> "1" Paradigm : generated, not stored
    Paradigm ..> Value : one cell per mix of
    InflectionRule ..> Paradigm : fills cells of
    Entry "1" *-- "*" IrregularForm : stored Paradigm cells
    IrregularForm ..> Paradigm : replaces a cell of
    Suppletion --|> IrregularForm
    Suppletion "*" --> "1" Root : built from
    Phonotactics ..> Paradigm : checks each cell, warns
```

## Writing and texts

```mermaid
classDiagram
    direction LR
    Project "1" *-- "*" Script
    Script "1" *-- "*" Grapheme
    Grapheme "1" --> "0..1" Glyph
    Script "1" *-- "1" GuideLines
    Glyph "1" *-- "1" GlyphMetrics
    FreehandGlyph --|> Glyph
    FreehandGlyph "1" --> "1" Smoothness
    FreehandGlyph "1" *-- "*" PenStroke
    PenStroke ..> Smoothness : fitted with
    Grapheme "1" *-- "*" Component
    Component ..> Grapheme : is a
    Script "1" *-- "*" Descriptor : ordered
    Grapheme "*" --> "0..1" SourceGrapheme : evolved from
    SourceGrapheme ..> Grapheme : is a, in any Script
    GlyphDerivation ..> SourceGrapheme : redraws the Glyph of
    GlyphDerivation ..> Glyph : makes
    ComposedGlyph --|> Glyph
    ComposedGlyph ..> Component : built from the Glyphs of
    ScriptFont ..> Script : exports
    ScriptFont ..> Glyph : one glyph for each
    ScriptFont ..> GuideLines : metrics from
    SemanticComponent --|> Component
    PhoneticComponent --|> Component
    Language "1" *-- "*" Orthography
    Orthography "*" --> "1" Script : writes with
    Orthography "1" --> "1" WritingSystemType
    Orthography "1" *-- "*" SpellingRule : ordered
    Orthography "1" --> "1" Capitalization
    Orthography "1" --> "1" WordBreak
    WordBreak ..> Grapheme : separator
    Orthography ..> Grapheme : writes punctuation with
    Orthography ..> Grapheme : Collation Order, ordered
    Capitalization ..> Grapheme : capital pairs in the Script
    SpellingRule ..> Phoneme : reads a sequence of
    SpellingRule ..> Grapheme : writes
    SpellingRule "1" --> "1" Context : applies in
    SpellingRule "1" --> "1" SpellingUnit : phonemes, syllable, or vowel mark
    Orthography ..> Phonotactics : splits Forms into syllables with
    Orthography "1" *-- "*" EntrySpellingRule : one per Entry
    EntrySpellingRule ..> Entry : spells as a whole
    EntrySpellingRule ..> Grapheme : writes
    Logogram --|> Grapheme
    EntrySpellingRule ..> Logogram : seeded with one
    Logogram ..> Entry : named after the first Gloss of
    Orthography "1" *-- "*" CompositionRule : ordered
    CompositionRule ..> Grapheme : writes each syllable as a composed
    Orthography ..> Form : spells
    Script "1" *-- "1" KeyboardLayout
    KeyboardLayout ..> Grapheme : maps keys to
    KeyboardLayout "1" *-- "*" DeadKey
    DeadKey ..> Grapheme : maps following keys to
    KeyboardLayout ..> Orthography : suggested from
    Orthography ..> SpellingGap : reports
    SpellingGap ..> Form : can't fully spell
    Orthography ..> Reading : reads text into
    Reading ..> Form : gives candidate
    Reading ..> Entry : lists first
    Language "1" *-- "*" Text
    Text "1" *-- "*" Sentence
    Sentence "1" o-- "*" Morpheme
    Sentence ..> Entry : each word points at
    Sentence ..> Value : each word's Paradigm cell
    Sentence ..> Orthography : shown in
    Sentence "1" *-- "*" UnknownWord : flagged until coined
    Text ..> Text : carried copy rebuilt from the parent's
    SeedText ..> Text : seeds, with translation-only Sentences
    SeedText ..> Lexicon : seeds unfinished Entries for missing words
    Recalculation ..> Text : rebuilds carried copies
    WordOrderShift ..> Sentence : reorders carried copies
    Grammaticalization ..> Sentence : joins its source word to the word it marks in carried copies
    UnknownWord ..> Entry : coined as
    InterlinearGloss ..> Sentence : lays out
    InterlinearGloss ..> Orthography : first line spelled in
    InterlinearGloss ..> Value : glosses by abbreviation
    GrammarSketch ..> Language : describes
    Language "1" *-- "1" GrammarSketchSettings : section choices and notes
    GrammarSketch ..> GrammarSketchSettings : has the sections turned on in
    GrammarSketch ..> PhonemeInventory : charts
    GrammarSketch ..> Phonotactics : gives example words for
    PrintableDictionary ..> Lexicon : lists the Entries with a Form of
    PrintableDictionary ..> Orthography : sorted and spelled in the primary, in its Collation Order
    PrintableDictionary ..> Gloss : native-language index sorted by
    PrintableDictionary ..> Tag : filtered by
    PrintableDictionary ..> PartOfSpeech : filtered by
```
