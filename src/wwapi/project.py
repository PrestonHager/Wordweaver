# wwapi/project.py

"""WWProject, and `open` and `new`, which make one."""

import os
from pathlib import Path

from wordweaver_project import Project
from wwapi._base import load_project
from wwapi._changes import ChangesMixin
from wwapi._docs import DocsMixin
from wwapi._exports import ExportsMixin
from wwapi._lexicon import LexiconMixin
from wwapi._orthography import OrthographyMixin
from wwapi._scripts import ScriptsMixin
from wwapi._languages import LanguagesMixin
from wwapi.errors import Conflict, Invalid

class WWProject(DocsMixin, LanguagesMixin, LexiconMixin, ChangesMixin, ScriptsMixin, OrthographyMixin, ExportsMixin):
    """One open Wordweaver project, with every API operation as a method.

    Every method returns plain data (dicts, lists, strings and numbers), and every change goes through Wordweaver's model,
    so it follows the same rules as the app. Changes stay in memory until `save`.
    """

def open(path: str | Path) -> WWProject:
    """Open a project file.

    :raises NotFound: If there's no file there.
    :raises Invalid: If it isn't a Wordweaver project.
    """
    path = os.fspath(path)
    return WWProject(load_project(path), path)

def new(name: str, path: str | Path | None = None) -> WWProject:
    """Make a new, empty project. Nothing is written until `save`.

    :param path: The file it saves to. Without one, it can't be saved.
    :raises Conflict: If there's already a file at `path`.
    """
    if not name.strip():
        raise Invalid("A project needs a name")
    path = os.fspath(path) if path is not None else None
    if path is not None and os.path.exists(path):
        raise Conflict(f"There's already a file at {path}. Open it instead")
    return WWProject(Project(name.strip()), path)
