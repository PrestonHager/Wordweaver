# The Wordweaver API wraps the model for Python, an MCP server and a CLI

Spec #321 asks for a program API for Wordweaver projects, so scripts and AI agents can build and evolve a conlang family without the app,
and get exactly the app's results. It's the definition from the world bible's `tools/wwapi/SPEC.md`, split into tickets #325 to #333.

## Decision

- **One class, `WWProject`, in the `src/wwapi/` package.** `wwapi.open(path)` and `wwapi.new(name, path=None)` make one. Each area of
  operations is a mixin in its own module (`_languages`, `_lexicon`, `_changes`, `_scripts`, `_orthography`, `_exports`, `_docs`), all on
  `_base.Base`, which holds the file, finding records, and the errors. Every operation calls the model's own public methods
  (`Project`, `Descents`, `Lexicon`, `Orthography`, `Scripts`, `Glyphs`, `logography_seed`, `script_change`, `exports`), never the
  file format, so validation, Exceptions and Recalculation are the app's. `WWProject.project` hands out the model for anything else.
- **Plain data out.** Every operation returns dicts and lists of strings, numbers and booleans (`shapes.py` and each mixin's `*_shape`),
  so the Python, MCP and CLI layers return the same thing.
- **Names in, IDs too.** Languages, Scripts, Orthographies, Phoneme Classes and Graphemes are named by name or ID, through `resolve.resolve`:
  an ID (an int, or a string of digits), else an exact name, else a name ignoring case. A string of digits that's no ID,
  like "1066", is tried as a name. Graphemes also go by code point, like `U+E000`.
  Entries go by ID, or by a Gloss only one Entry of that Lexicon has. A miss is `NotFound` and more than one match is `Ambiguous`,
  and both list the candidates. Enums are read from their names in lower case with dashes, like `proto-language`.
- **Errors.** `WWError` and its subclasses `NotFound`, `Ambiguous`, `Invalid` and `Conflict` (`errors.py`). `_base.model_errors`
  turns the model's `ValueError`, `NotationError`, `KeyError` and `OSError` into them, keeping the model's message.
- **Operations mark themselves.** `@operation()` marks a read, and `@mutation` a change. A mutation's result is a dict, and the decorator
  adds `out_of_date_languages`: every Language in the project that needs Recalculating after the call, not only the ones this
  call put out of date, so an agent always knows what's left to do. Daughters only change on `recalculate` (ADR 0001).
  `introspect.py` reads the marked methods, their type hints and their docstrings' `:param:` lines, so a new operation is written once.
- **Explicit saves, and one writer.** Changes stay in memory until `save()`. `save` remembers the file's modification time and size,
  and refuses with `Conflict` when they changed since it was opened or last saved, like when the app saved it, unless `force=True`.
  `reload()` reads the file again. `Project.save` then appends a patch or compacts, as it always does (ADR 0003).
- **The MCP server is hand-written JSON-RPC over stdio** (`mcp_server.py`), not the official `mcp` package.
  MCP over stdio is one JSON-RPC message per line, and the server needs `initialize`, `ping`, `tools/list`, `tools/call`,
  `resources/list`, `resources/templates/list` and `resources/read`, so it's about 250 lines. The `mcp` package would add pydantic, anyio,
  starlette, httpx and more to an app that installs as a desktop program, and its decorators would duplicate the schemas `introspect.py`
  already builds from the signatures. `Server.handle` takes one message and gives back the answer, so it's tested in-process, and
  `test_wwapi_mcp.py` also drives a real server over pipes. The cost is keeping up with the protocol by hand: it speaks `2025-06-18`.
  - Every operation is a tool named `ww_<operation>`, with an `inputSchema` from the method and `readOnlyHint` for reads.
    There's no `ww_open` or `ww_new`: a server has one project, the one it was started with.
    Arguments are checked against the `inputSchema` before the operation runs, so a wrong type is a tool error and changes nothing.
    Results are JSON text content, plus `structuredContent` when they're an object. A `WWError`, a model error or bad arguments
    is a result with `isError: true` and the message. An unknown tool or method is a JSON-RPC error.
  - Mutating tools take `save` (default true) and save after the change, adding `saved` to the result. `save: false` batches
    changes until `ww_save`. A save that conflicts is an error that says the change was made but not saved.
  - Resources `ww://summary`, `ww://language/{name}`, `ww://link/{parent}/{daughter}` and `ww://script/{name}` (names URL-encoded)
    read as the matching operations' JSON, unsaved changes included. A URI that names nothing is error -32002 with the candidates.
  - `wwapi-mcp path` opens the project, or starts a new one named after the file if there's nothing there yet.
- **The `wwapi` CLI** (`cli.py`) makes each operation a command (`add-sound-change`) with an option per parameter (`--notation`).
  Text and names are taken as typed, and anything else is read as JSON. Mutations save unless `--no-save`. `--new NAME` makes a project.
- **Packaging.** The wheel now holds the whole of `src` at the top level (`only-include` and `sources` in `pyproject.toml`), since the
  app's modules import each other by bare name. It used to hold only `main.py`, so the `wordweaver` entry point couldn't run from a wheel
  either. `wwapi` and `wwapi-mcp` are entry points next to `wordweaver`.
- **Qt only for PNGs.** `render` to `.png` draws with Qt's `QPainter`, on the `offscreen` platform, through `glyph_editor.outline_path`.
  SVGs, and everything else, don't need Qt.

## Deviations from the definition

The definition said names and shapes could improve as long as every change is written here.

- **The package is `wwapi`, not `api`.** The wheel puts `src` at the top level, where `api` would be too generic a module name.
- **Mutation results carry `out_of_date_languages`**, and MCP ones `saved`, rather than the definition's bare shapes.
  `remove_*` operations give back `{"removed": ...}`. `save` gives `{"saved": path}`, and `reload` the new summary.
- **Shapes have more in them.** Language adds `allophone_rules` and `descriptors`, and Script adds `descriptors`. Entry adds `inherited`, `exception` and `unpicked`, and each
  Etymon `follows_source`. An Etymon's `kind` is the model's `inherited`, `loanword` or `calque`, not `borrowed`. Link adds `out_of_date`
  and Stages their `id`. Change and PreviewRow add `id` and `problem`. Grapheme's `code_point` is written like `U+E000`, and it adds
  `source` (its Source Grapheme, `{id, script, name}`, or null), `text` and `composed`. Spelling adds `grapheme_names`. Orthography's `type` is the Writing System Type.
- **`preview(parent, daughter, change, at=None)`**: `change` is a Change's index (an int, or a string of digits from the CLI) or
  new notation (a string), and only rows
  whose Form the Change changes, or that it skips with a problem, come back.
- **`trace`** gives `{start, steps, exception, end, problems}`, each step `{index, change, form, changed, problem}`, where `form` is the
  Form after the step and `change` its notation or name.
- **`recalculate`** gives `{"languages": [...]}`, one report per Language. Without a Language it goes in family order and checks each one
  as it comes up, so a daughter that Recalculating its parent puts out of date goes too.
- **`check`** gives `{checked, passed, failures}`, each failure `{language, gloss, expected, actual}` with `actual` the Forms the
  Gloss's Entries have.
- **`family_tree`** gives `{"mermaid": text}`, or `{languages, links, roots}` for `"json"`.
- **`borrow(language, entry, borrower, follow_source=False)`** takes the source Language, since an Entry named by Gloss needs one.
- **`spell(language, orthography, form=None, entry=None)`** takes a Form or an Entry by name, since a Gloss and a Form can look alike.
- **`set_language(stress="none")`** stops using Stress. Any other `stress` turns Stress on with that rule.
- **Added operations**: `get_link` and `script` (the resources' reads), `remove_syllable_structure`, `remove_allophone_rule`,
  and `move_orthography(copy=False)`, which is the Script Change dialog's Copy option. From the gaps: `set_script`, `set_source`,
  `grapheme_history` and `derive_glyph`.
- **Descriptors are set whole.** `set_language(descriptors=)`, `add_script(descriptors=)` and `set_script(descriptors=)` take the full list,
  `[{"name": "Era", "value": "Bronze Age"}]`, which replaces what's there, so an agent never has to address one by index.
- **A Source Grapheme in another Script** is named by `source` and `source_script`, since Grapheme names are only unique-ish within a Script.
- **`derive_glyph` steps are text**, like `"rotate 90"`, the same as the app's Derive Glyph dialog, so one notation serves both.
- **`set_change` only rewrites a Sound Change's notation.** Other kinds of Change are listed and can be renamed, turned off, moved and removed,
  but only Sound Changes can be added. The rest need their own operations later.
- **`docs` script sheets draw the Glyphs themselves**, with the same outlines as `render`, since a sheet is a grid of labelled
  Glyphs rather than a line of text. `docs` keeps a `.wordweaver-docs` list of the files it wrote, and running it again removes only
  those that are gone, so a person's own files in the folder are safe.
- **`export_dictionary_pdf`** has the two directions but not yet the Tag and Part of Speech filters.
- **Stricter than the app in three places**, since an agent can't see a warning badge:
  `add_entry` and `set_entry` refuse a Form with Phonemes the Phoneme Inventory doesn't have (the app only warns);
  `add_language`, `add_daughter`, `set_language(rename=)` and `add_script` refuse a name another Language or Script has, since names are
  how the API finds them; and `remove_entry` refuses an inherited Entry, since Recalculating would bring it back.
- **No undo.** The app's undo history is the window's. The API changes the model directly and the file is the record.

## Gaps

The definition named four things Wordweaver didn't have. Three are now in the model, the file (as new optional fields, ADR 0003),
the app and the API:

- Script descent, a Grapheme's Source Grapheme, and Glyph Derivation: #322. The first version of the API wrote the source into the
  Grapheme's name, like `ka ← road`. That's gone: names are left as they are, so a project made with it keeps such names until they're renamed.
- Descriptors on Languages, like Era or Region: #323.
- Descriptors on Scripts: #324.

Still open:

- Diacritics on Phonemes: #319.
