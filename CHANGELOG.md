# Changelog

All notable changes to Wordweaver are written here.
Each version's section is also its GitHub Release's notes.

## [Unreleased]


## [0.3.1-rc.1] - 2026-12-25

A release candidate for 0.3.1, to try out before the final version. Nothing in the app itself has changed since 0.3.0.

### Security
- Updated docutils, which builds the documentation, to 0.23.2 for two security fixes. The app doesn't include it, so 0.3.0 isn't affected.

## [0.3.0] - 2026-12-24

Wordweaver 0.3.0 can install newer versions by itself (#349). It also adds Phonotactics rules that couldn't be written before, and fixes the
Word Generator getting stuck on some of them (#363).

### Added
- Wordweaver can install a newer version by itself on Windows, macOS and Linux, then open your Project again. It shows what's new, and you can
  install it, be reminded later, or skip that version (#349). This works for updating from this version on, not to it.
- Help has two new switches, both off: Install Updates Automatically downloads updates and installs them when you quit, and Include Pre-releases
  offers versions that aren't finished yet.
- Phonotactic Constraints can apply to every syllable except the last, for a cluster that's only allowed at the end of a word.
- Constraints can limit a sequence to a list, like a vowel and a glide only as /ai̯/, /ei̯/ or /oi̯/.
- A match constraint can ask for the same Phoneme, not only the same place, for doubled consonants like the /tt/ in *tatt*.
- Syllable Structures can have a Frequency, so a rare shape only turns up in a few generated Forms.
- The Wordweaver API can add, switch and remove Phonotactic Constraints, turn Length on, and say which positions can be long.

### Fixed
- The Word Generator no longer gets stuck when constraints leave a Syllable Structure few places to go. If the rules allow too few Forms, it stops and says so.
- A constraint about the last syllable no longer keeps the Word Generator from using what it bans in the other syllables.
- A constraint with **Anywhere** and **Across syllable boundaries** only catches sequences that start in the syllables you picked.
  Before, one for the first or middle syllables also caught sequences in later ones, so **some Forms that broke the Phonotactics now pass.**

### Changed
- In a Language with Phonotactic Constraints, the same seed can give different Forms than in 0.2.0.
- Wordweaver 0.2.0 can open a Project that uses the new kinds of constraints, but shows them switched off and in a simpler form.
  **Saving the Project in 0.2.0 loses the new rules and the Frequencies of Syllable Structures.**

## [0.2.0] - 2026-12-24

Wordweaver 0.2.0 opens Projects with a double-click, adds a download for Intel Macs, and fixes bugs with accented letters, /u̯/ and losing unsaved work.

### Added
- Double-click a `.wwproj` file to open it in Wordweaver on Windows and macOS, and on Linux once the AppImage is added to the desktop. You can also give the file on the command line (#348).
- A download for Intel Macs, next to the Apple silicon one. Both need macOS 14 or newer (#348).
- `Wordweaver.exe` shows its name and version in its Properties (#350).
- `Wordweaver --self-test` checks that a copy of the app has everything it needs, and every release build has to pass it (#348).

### Fixed
- File › New Project asks to save unsaved changes before it replaces the open Project, instead of losing them.
- Closing the app on Windows works with a Project whose file name has letters outside the system's encoding, like `ʃ`.
- Sound Changes and Allophone Rules accept letters like ã typed as one character, and match them however they're written, including with a tone mark (#357).
- /u̯/, as in the diphthong /au̯/, is now a non-syllabic vowel instead of the consonant /w/, so Classes, Sound Changes and syllables treat it like /i̯/ (#356).
  **If a Language uses /u̯/, its daughters can get different words the next time you Recalculate.** A daughter shows as out of date if its Sound Changes use a Class that /u̯/ moved into or out of, like Vowel or Consonant.
- Wordweaver no longer crashes on startup when installed as a Python package, and new Projects there start with the default Project's contents. The MCP server and LIFT exports now give Wordweaver's version (#355).

### Changed
- Typing shortcuts now include Z-SAMPA codes next to X-SAMPA, for more laterals, clicks, and Extended IPA letters and diacritics (#352).
  **If you learned Wordweaver's own shortcuts, these changed:** ⱱ is now `\\b` instead of `\\V`, and the tone letters ˥ ˦ ˧ ˨ ˩ are now `\<5>` `\<4>` `\<3>` `\<2>` `\<1>` instead of `\_5` `\_4` `\_3` `\_2` `\_1`.
  The tie bar is now `\_`, as in `t\_s` for t͡s. The old `\__` still works, and you need it before a letter that's also a diacritic's code, as in `p\__f` for p͡f.

### Documentation
- The User Guide is a short page of basics, with the detail in separate guides (#353).
- A code signing policy page, which also lists everything Wordweaver sends over the network (#350).

## [0.1.0] - 2026-12-23

Wordweaver 0.1.0 rebuilds the app around a new Project file and grows it from a phonology editor into a whole conlanging toolbox:
Lexicon, Phonotactics, Grammar, language families and Sound Changes, Scripts with their own Glyphs, fonts and keyboards,
printable exports, a Translator, and an API for scripts and AI agents.
Projects saved by 0.0.1 don't open in 0.1.0: it reports them as damaged.

### Projects and phonology
- A new `.wwproj` Project format (v1): several Languages in one Project, fast appended patch saves, automatic and manual compaction, zlib compression for large chunks, and clear errors for corrupt or newer files (#17, #28, #29, #31–#34, #50).
- Fixed voicing and place in the IPA chart (#26). Off-chart Phonemes with IPA validation (#30), and Phonemes with diacritics such as aspirated, nasalized and non-syllabic sounds (#319).
- Phoneme Classes (#35), Phoneme Frequency and Suprasegmental settings (#36), and Allophone Rules (#37).
- Easier IPA input: a symbol palette and typing shortcuts in every IPA field (#291).

### Lexicon
- Entries with Forms, Glosses and full Definitions, with Polysemy (#18, #40, #41).
- Forms are checked against the Phoneme Inventory, including long Phonemes (#42, #164), with Homophone warnings (#43).
- Search, sort and Tags (#44, #45), and export to CSV (#46).
- Concept References to Open English WordNet, Open Multilingual Wordnet and Concepticon, and seeding a Lexicon from a concept list such as Swadesh 100, from the File menu or the Lexicon page (#47–#49, #286, #295).

### Phonotactics and the Word Generator
- Syllable Structures with a Form check (#52), and a Word Generator built on them (#53) that follows Phoneme Frequency (#163).
- Constraints: position bans by word position (#54), sequence bans and requirements across syllable boundaries (#55), a Coda nasal that matches the next Onset's place (#162), and switching Constraints on and off (#161).
- Stress, Tone and Length on syllables (#56, #57), and a list of Lexicon Entries that break the Phonotactics (#58).
- Save generated Forms as Coinages (#59), and fill unfinished Entries from generated Forms (#60).

### Grammar
- Parts of Speech (#61), Roots, Affixes and words built from Morphemes (#62), and Grammatical Categories and Values (#63).
- Affix Inflection with a Paradigm table (#64), several Inflection Classes (#65), Affix shapes that depend on the Root's sounds (#66), vowel-change Inflection (#67), and Irregular Forms and Suppletion (#68, #185).
- Phonotactics warnings on Paradigm cells (#69), Derivation (#70, #182), infixes and circumfixes (#183, #184), and Word Order and Morphological Type (#71).
- A glossary and domain diagram for the Grammar (#186).

### Language families and Language Changes
- Descent links with inherited Entries (#21, #72), and a family graph on the Overview that fits the window and finds a Language's card when you click its box (#73, #337, #339).
- Sound Changes in standard notation, run in order, reordered and turned off (#74, #75), with a preview and an Entry trace (#76), syllable positions and Suprasegmentals in contexts (#77), a catalog of common changes (#78), and a plain-language builder (#79).
- Out-of-date daughters with a Recalculation report (#80), Sporadic Changes and Scope filters (#81), recalculated Paradigms (#82), and Exceptions (#83).
- Intermediate Stages, with their own Exceptions, which can be promoted to Languages (#84, #85, #87). Detach a daughter (#88), resolve competing Forms from two parents (#89), and get a suggested shared ancestor (#90).
- Loanwords adapted to the Phonotactics (#91), "follow source" Borrowings (#92), and Calques and Entries with several Etymons (#93).
- Semantic Changes of six kinds, and splitting and merging Definitions (#23, #116, #117).
- Grammatical Changes: adding or removing Categories and Values, Grammaticalization, Leveling, Analogy and merged Inflection Classes, Reanalysis, Fusion, and Word Order Shift, with daughter Grammar computed through Recalculation (#115, #118–#124), plus a hint when the Morphological Type no longer fits (#126).
- Custom descriptors on Languages, such as Era and Region (#323).

### Scripts, Orthographies and Texts
- Scripts and Graphemes in a Project (#22, #96), alphabet Orthographies with digraphs and a gap report (#97), context-dependent Spelling Rules and abjads (#98), Entry-level rules for logographies (#99), and syllable-level rules for syllabaries and abugidas (#100).
- Graphemes built from Components (#101), Hangul-style block composition (#102), and reading spelled text back into Forms (#103).
- Texts and Sentences built from Entries (#104), capitalization, punctuation and word-break conventions (#105), an Interlinear Gloss view (#106), and seeding Texts from bundled translation texts (#288).
- Texts carried into daughters through Recalculation, following the Grammatical Changes (#107, #125).
- Script descent, where a Grapheme names its source Grapheme, and custom descriptors on Scripts (#322, #324).

### Glyphs, fonts and keyboards
- A Glyph editor with Bézier tools (#24, #128), guide lines and metrics (#129), freehand Glyphs as closed shapes or pen strokes (#130, #131), composed Glyphs (#132), and undo and redo in the Glyph editors (#287).
- Glyphs show wherever their Script is used (#133). Graphemes get automatic Private Use Area code points (#134), and a Script exports as an OpenType font (#135).
- Keyboard Layouts exported as macOS `.keylayout`, Windows `.klc` and Linux XKB, with dead keys and a suggested starting layout (#136–#139).
- Logographies: seed Logograms from unused words and draw them in order (#285), move them into a Script for a font and keyboard (#308), and an input method that turns a typed reading into a Logogram (#309).

### Exports
- LIFT export of a Lexicon (#25, #265).
- A printable PDF dictionary with a native-language index, collation and filters, showing invented Scripts' Glyphs (#266–#268).
- A Grammar Sketch PDF with sound-system, Grammar, Orthography and history sections (#269–#271).
- Interlinear Glosses as PDF or LaTeX (#272, #273).

### Translator
- A Translator sub-project that translates forward through Universal Dependencies features (#27, #274, #275), reports and fills Lexical Gaps (#276), and translates Sentences back into the native language (#279).
- A real offline Analyzer built on spaCy (#277), for English, Spanish and French Gloss Languages (#281).
- A Translator page to translate, check senses, and save the results as Sentences (#278).
- An optional LLM sense picker, off until you turn it on (#280).

### Wordweaver API
- A Python library, a `wwapi` command and a `wwapi-mcp` MCP server for working on Projects from scripts and AI agents (#321, #325). They cover Languages and sounds, the Lexicon, Language Changes with preview, trace and Recalculate, Scripts and Glyphs, Orthographies and spelling, and exports (#326–#331).
- MCP resources (#332) and generated Markdown docs for a Project (#333).

### Interface
- Sidebar sections for Project, Language and Family, with Sound Changes as its own page (#293). Sidebar rows stay readable at the default size (#338).
- Dropdowns, number boxes and sliders leave the mouse wheel to the page unless you've clicked into them (#336).
- Edit › Copy uses Qt's clipboard. On Linux, Wordweaver no longer fails to open when xclip, xsel or wl-clipboard isn't installed, and it no longer depends on pyperclip.
- Wordweaver checks GitHub for a newer version at most once a day and shows a notice with a link when there is one. It sends no Project data. A new Help menu has Check for Updates and a switch to turn the daily check off (#348).

### Building and development
- Dependencies are managed with uv, with a Nix flake for development (#5). `requirements.txt` is gone.
- Wordweaver needs Python 3.14.
- CI builds Linux, macOS and Windows executables with current GitHub Actions (#7). A version tag puts the builds in a draft GitHub Release.
- Downloads are a Windows installer, a macOS disk image for Apple Silicon and a Linux AppImage, with a `SHA256SUMS` file to check them (#348). They aren't code signed yet, so Windows and macOS warn you the first time you open Wordweaver (#350).
- The app has one version number, in `VERSION`.
- The macOS bundle and Windows app ID are now `com.prestonhager.wordweaver` (#5).

### Documentation
- A Getting Started tutorial with screenshots (#344), a Glossary (#346), an installation guide (#347), and a fuller User Guide.

### Known limitations
- The packaged executables don't include the Translator's Analyzer (spaCy and its pipelines) or the LLM sense picker (`anthropic`, `keyring`). To use them, run Wordweaver from source with `uv sync --extra translator`.
- The `wwapi` command and the MCP server come with a source or wheel install, not with the packaged executables.
- Wordnet data for Concept References downloads the first time you search for a sense, so that needs a network connection.
- Only the Glyph editors have undo and redo. Edit › Paste does nothing yet.
- Phonotactic Constraints can be added, switched off and removed, but not edited in place (#54).
- "Fill Unfinished" fills unfinished Entries in Lexicon order. You can't yet pick which Entry gets a generated Form, or open the generator from an Entry (#60).
- The API's `export_dictionary_pdf` has the two directions but not the Tag and Part of Speech filters (#331).
- The Nix flake's development shell works, but its `packages.default` doesn't yet package all of the app's dependencies.

## [0.0.1-beta] - 2024-03-29

The first preview: a Phoneme Inventory editor with the IPA chart.

[0.2.0]: https://github.com/PrestonHager/Wordweaver/compare/v0.1.0...v0.2.0
[0.1.0]: https://github.com/PrestonHager/Wordweaver/compare/v0.0.1-beta...v0.1.0
[0.0.1-beta]: https://github.com/PrestonHager/Wordweaver/releases/tag/v0.0.1-beta
