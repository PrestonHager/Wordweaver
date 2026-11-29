# intermediate_stage.py
#
# Intermediate Stages: named points partway along a Descent link's Language Changes, like "Middle Proto-X".
# Descents adds, moves, and views them, since it knows the link's Changes.

class IntermediateStage:
    """A named point partway along a Descent link's Language Changes, like "Middle Proto-X".

    Its `position` is how many of the link's Changes come before it, so 0 is the parent's own Lexicon,
    and one past the last Change is what the daughter gets.
    Only the name and position are kept. Viewing it runs the Changes before it (see Descents.stage_lexicon),
    so it has no Lexicon, Grammar, or Texts of its own.

    Descents edits the name and position, so it can check them against the link.
    """

    def __init__(self, id: int, name: str, position: int):
        # Stages are made by Descents.add_stage, which hands out the ID.
        self._id = id
        self._name = name
        self._position = position

    @property
    def id(self) -> int:
        return self._id

    @property
    def name(self) -> str:
        """The Stage's name, like "Middle Proto-X". It's never blank."""
        return self._name

    @property
    def position(self) -> int:
        """How many of the link's Changes run before this Stage, counting the ones turned off."""
        return self._position

    def __repr__(self) -> str:
        return f"<IntermediateStage {self.id}: {self.name!r} after {self.position}>"

def check_stage_name(name: str) -> str:
    """Tidy up a Stage name, and refuse a blank one.

    :raises ValueError: If the name is blank.
    """
    name = " ".join(name.split())
    if not name:
        raise ValueError("Give the Stage a name, like Middle Proto-Test")
    return name

__all__ = ["IntermediateStage", "check_stage_name"]
