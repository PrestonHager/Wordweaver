# exports.py

"""Export a Language, or a Text, to files other apps can read (spec #25).

There's one function per export type, named ``export_<type>``. Each one:

- takes the Project, then what's exported (a Language or a Text), then its options as keyword arguments,
- reads the domain only through the public interfaces the UI uses, never the file format,
- returns the file's bytes, and also writes them to ``path`` when one is given,
- raises ValueError if what's exported isn't in the Project, and OSError if ``path`` can't be written.

The exports so far:

- ``export_dictionary_pdf``: a Language's printable dictionary as PDF, built by dictionary_export.py and rendered by pdf_document.py.

This module doesn't use Qt, so it can be tested and used without the app.
"""

from pathlib import Path

from wordweaver_project import Language, Project

def export_dictionary_pdf(project: Project, language: Language, path: str | Path | None = None) -> bytes:
    """Return a Language's printable dictionary as a PDF, and write it to `path` too when one is given. See dictionary_export.

    :raises ValueError: If the Language isn't in the Project.
    :raises OSError: If the file can't be written.
    """
    contents = project.export_dictionary_pdf(language)
    if path is not None:
        Path(path).write_bytes(contents)
    return contents

__all__ = ["export_dictionary_pdf"]
