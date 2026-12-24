# wwapi/resolve.py

"""Find a record by name or ID, the way every API operation names Languages, Scripts, Orthographies and Graphemes."""

from collections.abc import Callable, Iterable, Sequence
from typing import TypeVar

from wwapi.errors import Ambiguous, Invalid, NotFound

T = TypeVar("T")

# How many candidates an error lists before it says how many more there are.
MAX_CANDIDATES = 20

Ref = int | str

def as_id(ref: Ref) -> int | None:
    """The ID a reference names, if it's an ID: an int, or a string of digits. None if it's a name."""
    if isinstance(ref, bool):
        raise Invalid(f"{ref!r} isn't a name or an ID")
    if isinstance(ref, int):
        return ref
    if isinstance(ref, str) and ref.strip().isdigit():
        return int(ref.strip())
    if not isinstance(ref, str):
        raise Invalid(f"{ref!r} isn't a name or an ID")
    return None

def candidates(items: Iterable[T], describe: Callable[[T], str]) -> str:
    """The items, described, for an error message."""
    described = [describe(item) for item in items]
    if not described:
        return "there aren't any"
    shown = ", ".join(described[:MAX_CANDIDATES])
    more = len(described) - MAX_CANDIDATES
    return shown + (f", and {more} more" if more > 0 else "")

def resolve(kind: str, items: Sequence[T], ref: Ref, name: Callable[[T], str] = lambda item: item.name,  # type: ignore[attr-defined]
            id: Callable[[T], int] = lambda item: item.id, where: str = "") -> T:  # type: ignore[attr-defined]
    """Find the one item a reference names: by ID, or else by its exact name, or else by its name ignoring case.
    A string of digits is an ID first, and a name only when no ID matches it.

    :param kind: What's being looked for, like "Language", for the messages.
    :param where: Where it was looked for, like " in Proto-Test", for the messages.
    :raises NotFound: If nothing matches. The message lists the candidates.
    :raises Ambiguous: If more than one thing matches. The message lists them with their IDs.
    """
    describe = lambda item: f"{name(item)} (ID {id(item)})"
    wanted = as_id(ref)
    if wanted is not None:
        for item in items:
            if id(item) == wanted:
                return item
        if not isinstance(ref, str) or not any(name(item) == ref.strip() for item in items):
            raise NotFound(f"No {kind}{where} has ID {wanted}. The {kind}s are: {candidates(items, describe)}")
        # A name that's all digits, like "1066", and no ID it could be: find it by name.
    assert isinstance(ref, str)
    text = ref.strip()
    found = [item for item in items if name(item) == text]
    if not found:
        found = [item for item in items if name(item).casefold() == text.casefold()]
    if len(found) == 1:
        return found[0]
    if not found:
        raise NotFound(f"No {kind}{where} is named {text!r}. The {kind}s are: {candidates(items, describe)}")
    raise Ambiguous(f"{len(found)} {kind}s{where} are named {text!r}, so name one by ID: {candidates(found, describe)}")

def parse_enum(kind: str, enum, value: str | int):
    """Read an enum value from its name, ignoring case and treating spaces, dashes and underscores alike, like "proto-language".

    :raises Invalid: If it isn't one of the names. The message lists them.
    """
    if isinstance(value, enum):
        return value
    key = str(value).strip().upper().replace("-", "_").replace(" ", "_")
    for member in enum:
        if member.name == key:
            return member
    names = ", ".join(enum_name(member) for member in enum)
    raise Invalid(f"{value!r} isn't a {kind}. It can be: {names}")

def enum_name(member) -> str:
    """How the API writes an enum value: its name in lower case, with dashes, like "proto-language"."""
    return member.name.lower().replace("_", "-")
