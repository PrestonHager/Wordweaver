# exports.py

"""The Project's exports, one function for each kind.

Each takes the Project and what to export, plus its options, and returns the file's contents, or also writes them to a path.
They read the domain through the same public interfaces the UI uses, never the file format.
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
