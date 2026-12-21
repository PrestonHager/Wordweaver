# wwapi/_exports.py

"""The app's exports: a Lexicon as CSV, a printable dictionary and a Grammar Sketch as PDF, and a Script as a font.

Each one uses the same code as the app's Export menu, so the files are the same as the app makes.
"""

from pathlib import Path

import exports
from wwapi._base import Base, model_errors, operation
from wwapi.resolve import Ref

class ExportsMixin(Base):
    @operation()
    def export_lexicon_csv(self, language: Ref, path: str) -> dict:
        """Write a Language's Lexicon to a CSV file, with one row per Definition, the way the app's Export Lexicon to CSV does.

        :param language: The Language's name or ID.
        :param path: The file to write.
        """
        target = self._language(language)
        with model_errors():
            text = self._project.export_lexicon_csv(target)
            # The text starts with a byte order mark already, and newline="" keeps the CSV's own line endings.
            with open(path, "w", encoding="utf-8", newline="") as file:
                file.write(text)
        return {"path": path, "rows": sum(len(entry.definitions) for entry in target.lexicon)}

    @operation()
    def export_dictionary_pdf(self, language: Ref, path: str, conlang_to_native: bool = True, native_to_conlang: bool = True) -> dict:
        """Write a Language's printable dictionary to a PDF: a title page, the Entries sorted by their primary Orthography's spelling,
        and an index sorted by Gloss.

        :param language: The Language's name or ID.
        :param path: The file to write.
        :param conlang_to_native: Put in the Entries, sorted by their spelling.
        :param native_to_conlang: Put in the native-language index, sorted by Gloss.
        """
        target = self._language(language)
        with model_errors():
            contents = exports.export_dictionary_pdf(self._project, target, path, conlang_to_native=conlang_to_native,
                                                     native_to_conlang=native_to_conlang)
        return {"path": path, "bytes": len(contents)}

    @operation()
    def export_grammar_sketch_pdf(self, language: Ref, path: str) -> dict:
        """Write a Language's Grammar Sketch to a PDF, with the sections and notes kept on the Language.

        :param language: The Language's name or ID.
        :param path: The file to write.
        """
        target = self._language(language)
        with model_errors():
            contents = exports.export_grammar_sketch_pdf(self._project, target, path)
        return {"path": path, "bytes": len(contents)}

    @operation()
    def export_font(self, script: Ref, path: str) -> dict:
        """Write a Script as an OpenType (.ttf) font, with its install instructions in a text file next to it.
        Graphemes without a Glyph are left out.

        :param script: The Script's name or ID.
        :param path: The font file to write.
        """
        target = self._script(script)
        with model_errors():
            font = self._project.export_font(target)
            font_path, instructions = font.write(Path(path))
        return {"path": str(font_path), "instructions": str(instructions), "family": font.family, "version": font.version,
                "glyphs": len(font.glyph_names), "left_out": [grapheme.name for grapheme in font.left_out]}
