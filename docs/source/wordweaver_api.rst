.. _Wordweaver API:

Wordweaver API
==============

The Wordweaver API lets a program, or an AI agent, work on a project without the app.
It comes three ways, which all do the same things:

- a **Python library**, ``wwapi``,
- an **MCP server**, ``wwapi-mcp``, which AI apps like Claude can use as tools,
- and a command, ``wwapi``, for one change at a time from a shell.

Every change goes through Wordweaver's own model, so it follows the same rules as the app:
a Form is checked against the Phoneme Inventory, notation is read the same way, and Recalculating a daughter gives the same Entries.

Installing
----------

The API comes with Wordweaver. From a clone of the repository::

    uv sync

That puts ``wwapi`` and ``wwapi-mcp`` on the path of the project's environment (run them with ``uv run wwapi …``).
From Python, put ``src`` on the path, or install the package, then ``import wwapi``.

How it works
------------

- **Names or IDs.** Languages, Scripts, Orthographies, Phoneme Classes and Graphemes can be named by name or by ID.
  A name that matches nothing, or more than one thing, is an error that lists what it could be.
  Entries are named by ID, or by a Gloss that only one Entry in that Lexicon has, like ``"dog"``.
  Graphemes can also be named by code point, like ``"U+E000"``.
- **Plain data.** Every call gives back dicts and lists that JSON can write: the same data from Python, from MCP, and from the command.
- **Saving.** Changes stay in memory until you save. The MCP server and the command save after each change, unless you ask them not to.
- **Only one writer at a time.** Saving refuses if the file changed since it was opened, for example because the app saved it.
  Reload to pick up the other changes, or save with ``force`` to write over them. It's safest to close the project in the app first.
- **Daughters change only when they're Recalculated**, the same as in the app.
  Every change tells you which Languages are now out of date, under ``out_of_date_languages``, and ``recalculate`` brings them up to date.
- **Errors** are Python exceptions: ``NotFound``, ``Ambiguous``, ``Invalid`` and ``Conflict``, all ``WWError``.
  Over MCP they're tool results marked as errors, with the same message.

Python
------

.. code-block:: python

    import wwapi

    project = wwapi.new("Sea Family", "sea.wwproj")
    project.add_language("Proto-Sea", "proto-language")
    project.set_phonemes("Proto-Sea", ["p", "t", "k", "a", "i", "u"])
    project.add_entry("Proto-Sea", "kata", ["dog"])

    project.add_daughter("Proto-Sea", "Sea")
    project.add_sound_change("Proto-Sea", "Sea", "t > d / V_V", name="Voicing")
    project.preview("Proto-Sea", "Sea", 0)        # what the Change does, before Recalculating
    project.recalculate()                         # every out-of-date Language, parents first
    project.entry("Sea", "dog")["form"]           # 'kada'
    project.check([{"language": "Sea", "gloss": "dog", "form": "kada"}])

    project.save()

Open an existing project with ``wwapi.open("sea.wwproj")``.

MCP server
----------

Start it with the project file. If the file isn't there yet, it starts a new project named after the file::

    wwapi-mcp path/to/sea.wwproj

It talks MCP over stdio. To add it to Claude Code::

    claude mcp add wordweaver -- uv run --directory /path/to/Wordweaver wwapi-mcp /path/to/sea.wwproj

For apps that take a JSON config, like Claude Desktop:

.. code-block:: json

    {
      "mcpServers": {
        "wordweaver": {
          "command": "uv",
          "args": ["run", "--directory", "/path/to/Wordweaver", "wwapi-mcp", "/path/to/sea.wwproj"]
        }
      }
    }

Each operation below is a tool named ``ww_`` and the operation, like ``ww_add_sound_change``.
Tools that change the project save it straight away. Pass ``"save": false`` to make several changes, then call ``ww_save``.
These resources can be read too: ``ww://summary``, ``ww://language/{name}``, ``ww://link/{parent}/{daughter}`` and ``ww://script/{name}``.

The command
-----------

Each operation is a command with dashes, and each argument an option named after it.
Text is taken as typed, and anything else as JSON::

    wwapi sea.wwproj summary
    wwapi sea.wwproj add-entry --language Proto-Sea --form pisu --glosses '["fish"]'
    wwapi sea.wwproj add-sound-change --parent Proto-Sea --daughter Sea --notation "s > h / _#"
    wwapi sea.wwproj recalculate
    wwapi --new "Sea Family" sea.wwproj add-language --name Proto-Sea

The result is printed as JSON. Changes are saved unless you pass ``--no-save``.
``wwapi sea.wwproj --help`` lists the operations, and ``wwapi sea.wwproj add-entry --help`` explains one.

Operations
----------

Project
~~~~~~~

- ``save(force=False)``, ``reload()``: Write the file, or read it again, throwing away unsaved changes.
- ``summary()``: The project's name, Languages, links, Scripts, and the Languages that are out of date.
- ``family_tree(format="mermaid")``: The family as a Mermaid flowchart, or as JSON with ``format="json"``.
- ``docs(folder, group_by)``: Markdown pages about the project (see below).

Languages and Phonemes
~~~~~~~~~~~~~~~~~~~~~~

- ``languages()``, ``language(name)``: Every Language, or one.
- ``add_language(name, kind, description)``: A new root Language. Kinds: language, proto-language, dialect, creole.
- ``add_daughter(parent, name, kind, description)``: A daughter, starting with a copy of the parent's Phonemes.
- ``link(parent, daughter)``, ``unlink(parent, daughter)``: Add a second parent, like a creole's, or detach one.
- ``set_language(name, kind, description, stress, rename, descriptors, length)``: Edit a Language. ``stress`` is a rule like penultimate, or none.
  ``length`` turns Length on or off.
  ``descriptors`` replaces its Descriptors, like ``[{"name": "Era", "value": "Bronze Age"}]``, and leaves the description as it is.
- ``set_phonemes``, ``add_phoneme``, ``remove_phoneme``: The Phoneme Inventory.
- ``add_class``, ``set_class``, ``remove_class``: Phoneme Classes, by name or label.
- ``phonotactics(language)``: Its Syllable Structures and Phonotactic Constraints, with their IDs, and whether it uses Stress and Length.
- ``add_syllable_structure``, ``set_syllable_structure``, ``remove_syllable_structure``: Syllable Structures, like ``(C)V(C)``.
  ``long_positions`` says which positions can hold a long Phoneme, counting from 0, and ``frequency`` how common it is in generated Forms.
- ``add_constraint(language, sequence, mode, part, position, across_boundaries, allowed, feature, target, target_part)``: A Phonotactic Constraint.
  ``mode`` is ban, allow, limit (to the sequences in ``allowed``) or match (a ``feature`` of a later sound, place or phoneme).
  For example, ``add_constraint("Proto-Sea", ["l", "k"], part="coda", position="non-last")`` only lets */lk/* end a word.
- ``set_constraint(language, constraint, enabled)``, ``remove_constraint(language, constraint)``: Switch one on or off, or remove it, by its ID.
- ``add_allophone_rule``, ``remove_allophone_rule``: Allophones. Contexts are a Phoneme, a Class, or ``#`` for a word edge.

Lexicon
~~~~~~~

- ``entries(language, search, gloss)``: The Lexicon, or the Entries that match.
- ``entry(language, entry)``: One Entry, with its Definitions, Etymons and Competing Forms.
- ``add_entry(language, form, glosses, description)``: A new Entry. Its Form can only use Phonemes in the Phoneme Inventory.
- ``set_entry(language, entry, form, glosses, description)``: Edit an Entry. Edits to inherited Entries are kept as Exceptions.
- ``remove_entry(language, entry)``: Remove a hand-made Entry.
- ``borrow(language, entry, borrower, follow_source)``: A Loanword, adapted to the borrower.
- ``pick_competing(language, entry, parent)``: Settle Competing Forms with one parent's Form.
- ``descendants(language, entry)``, ``ancestry(language, entry)``: Follow an Entry's Etymons down the family, or back to a root.

Changes
~~~~~~~

- ``links(daughter)``, ``get_link(parent, daughter)``: Descent links, with their Changes and Intermediate Stages.
- ``changes(parent, daughter)``: A link's Changes, in order. Each is named by its index from 0.
- ``add_sound_change(parent, daughter, notation, name, description, index)``: A Sound Change, like ``p > b / V_V``.
- ``set_change(parent, daughter, index, notation, name, description, on)``: Edit a Change, or turn it off.
- ``move_change(…, index, to)``, ``remove_change(…, index)``: Reorder or remove one.
- ``add_stage(parent, daughter, name, position)``: An Intermediate Stage.
- ``preview(parent, daughter, change, at)``: What a Change, or notation you're trying, does to each Entry.
- ``trace(parent, daughter, entry)``: One Entry, step by step through the link.
- ``recalculate(language)``: One Language, or every out-of-date one, parents first.
- ``check(expectations)``: Which expected Forms don't match, so Regular Changes can be tested.

Writing
~~~~~~~

- ``scripts()``, ``script(name)``, ``add_script(name, direction, descriptors)``: Scripts.
- ``set_script(name, rename, direction, descriptors)``: Edit a Script.
- ``graphemes(script)``, ``add_grapheme(script, name, code_point, source, source_script)``: Graphemes. Without a code point, one in the Private Use Area.
- ``set_source(script, grapheme, source, source_script)``: Say which Grapheme it evolved from, in any Script, or ``null`` for none.
- ``script_descent(script, grapheme)``: The chain of Source Graphemes back from it, and the Graphemes that evolved from it.
- ``derive_glyph(script, grapheme, steps)``: Redraw its Glyph from its source's, with steps like ``["simplify 20", "rotate 90"]``.
- ``draw_glyph(script, grapheme, strokes, width, smoothness)``: A Freehand Glyph from pen strokes on the 1000-unit em grid.
- ``glyph(script, grapheme)``: The Glyph's strokes and outline.
- ``render(script, text, path, size)``: Text drawn from the Glyphs, to an ``.svg`` or ``.png`` file.
- ``orthographies(language)``, ``add_orthography(…, script, type, primary)``: Orthographies.
- ``add_spelling_rule(…, phonemes, graphemes, unit, before, after)``: Spelling Rules, by Phonemes, syllable or vowel mark.
- ``add_entry_spelling(language, orthography, entry, graphemes)``: A Logogram: an Entry written with its own Graphemes.
- ``seed_logography(language, orthography)``: Seeding: a new Grapheme for each Entry without one.
- ``spell(language, orthography, form=…, entry=…)``: How a Form or Entry is spelled, and its gaps.
- ``move_orthography(language, orthography, to_script, copy)``: Script Change.

The steps for ``derive_glyph`` are the ones the app's Derive Glyph dialog takes: see :ref:`Deriving a Glyph` in the user guide.

Exports and docs
~~~~~~~~~~~~~~~~

The exports use the same code as the app's Export menu:
``export_lexicon_csv(language, path)``, ``export_dictionary_pdf(language, path)``, ``export_grammar_sketch_pdf(language, path)``
and ``export_font(script, path)``.

``docs(folder)`` writes Markdown about the whole project: an index, a page per Language with its Descriptors, Phonemes and Lexicon,
a page per link with its Changes in order, the family tree, a table per root Language of each word's Forms in its descendants,
and a sheet per Script with its Descriptors, an SVG of its Glyphs, and each Grapheme's Source Grapheme.
Pass ``group_by="Era"`` to group the index's Languages and Scripts by that Descriptor.
Run it again after changes: it rewrites its pages and leaves your own files alone.
