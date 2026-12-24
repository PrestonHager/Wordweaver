# wwapi/__init__.py

"""The Wordweaver API: open a project and work with it from Python, like the app does. See ADR 0011 and the user docs.

    import wwapi
    project = wwapi.open("family.wwproj")
    project.add_sound_change("Proto-Test", "Test", "k > g / V _ V")
    project.recalculate()
    project.save()
"""

from wwapi.errors import Ambiguous, Conflict, Invalid, NotFound, WWError
from wwapi.project import WWProject, new, open

__all__ = ["Ambiguous", "Conflict", "Invalid", "NotFound", "WWError", "WWProject", "new", "open"]
