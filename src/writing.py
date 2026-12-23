# writing.py
#
# Scripts and their Graphemes. A Script belongs to the Project, so any of its Languages can write with it.
# A Grapheme can be built from Components, which are other Graphemes in the same Script.
# A Grapheme can have a Glyph (see glyphs.py). Orthographies and Spelling Rules build on these later,
# so Graphemes are only ever pointed at by their stable ID.

import re
import unicodedata
from collections.abc import Callable, Iterable, Iterator
from dataclasses import dataclass, replace
from enum import IntEnum
from typing import TYPE_CHECKING

from descriptors import Descriptors
from guide_lines import DEFAULT_GUIDE_LINES, GuideLines

if TYPE_CHECKING:
    from glyphs import Glyph

from keyboard import KeyboardLayout

# The highest code point Unicode has.
MAX_CODE_POINT = 0x10FFFF

# The Private Use Areas, where an invented script can put its Graphemes and show them with its own font.
# They're in the order automatic code points fill them: the Basic Multilingual Plane's first,
# then Supplementary Private Use Area-A, then -B.
PRIVATE_USE_AREAS = ((0xE000, 0xF8FF), (0xF0000, 0xFFFFD), (0x100000, 0x10FFFD))

# A Component's scale is in thousandths, so 1000 is its normal size and 500 is half.
FULL_SCALE = 1000
# How small and how big a Component can be scaled: from a thousandth up to ten times.
MIN_SCALE = 1
MAX_SCALE = 10 * FULL_SCALE
# How far a Component can be moved, in em units. It's what a Glyph coordinate can hold.
MAX_OFFSET = 32767

class WritingDirection(IntEnum):
    """Which way a Script's text runs."""
    # The values match the WritingDirection enum in the .proto, so they can be saved as is.
    LEFT_TO_RIGHT = 0
    RIGHT_TO_LEFT = 1
    TOP_TO_BOTTOM = 2

    def __str__(self) -> str:
        return self.name.replace("_", " ").capitalize()

class ComponentRole(IntEnum):
    """What a Component tells you about the Grapheme it's part of."""
    # The values match the ComponentRole enum in the .proto, so they can be saved as is.
    # Just shape: it's part of how the Grapheme looks, and doesn't hint at anything.
    SHAPE = 0
    # A Semantic Component hints at the Grapheme's meaning, like a radical in a Chinese character.
    SEMANTIC = 1
    # A Phonetic Component hints at its sound, like the phonetic half of a Chinese character.
    PHONETIC = 2

    def __str__(self) -> str:
        return {ComponentRole.SHAPE: "Shape", ComponentRole.SEMANTIC: "Semantic Component",
                ComponentRole.PHONETIC: "Phonetic Component"}[self]

class ComponentPlacement(IntEnum):
    """Where a Component sits within the Grapheme it's part of.

    These cover Chinese-style characters (side by side, one above another, one inside another, one over another),
    Hangul blocks (an initial on the left or above, a vowel on the right or below, a final below),
    and abugida vowel marks (above, below, before, or after the consonant).
    """
    # The values match the ComponentPlacement enum in the .proto, so they can be saved as is.
    LEFT = 0
    RIGHT = 1
    ABOVE = 2
    BELOW = 3
    # Inside the Components placed around it, like 大 in 因.
    INSIDE = 4
    # Around the Components placed inside it, like 囗 in 因.
    AROUND = 5
    # Drawn over the others, crossing them.
    OVER = 6

    def __str__(self) -> str:
        return self.name.capitalize()

@dataclass(frozen=True)
class Component:
    """One Grapheme used as part of a bigger one, with its role and where it sits.

    It points at the other Grapheme by ID, and that Grapheme is always in the same Script.
    A Grapheme can use the same Component more than once, like 木 twice in 林.
    """
    grapheme_id: int
    role: ComponentRole = ComponentRole.SHAPE
    placement: ComponentPlacement = ComponentPlacement.LEFT
    # How it's moved and scaled from where its placement puts it in a composed Glyph (see glyph_composition.py).
    # The offset is in em units. The scale is in thousandths (FULL_SCALE is its normal size), across and up,
    # around the middle of the spot its placement gives it.
    offset: tuple[int, int] = (0, 0)
    scale: tuple[int, int] = (FULL_SCALE, FULL_SCALE)

    def __post_init__(self):
        # Check them, and make sure they're the enums even if plain numbers were given.
        object.__setattr__(self, "role", ComponentRole(self.role))
        object.__setattr__(self, "placement", ComponentPlacement(self.placement))
        offset, scale = tuple(self.offset), tuple(self.scale)
        if len(offset) != 2 or any(not isinstance(v, int) or isinstance(v, bool) or not -MAX_OFFSET - 1 <= v <= MAX_OFFSET for v in offset):
            raise ValueError("A Component's offset has to be two whole numbers of em units that fit in 16 bits")
        if len(scale) != 2 or any(not isinstance(v, int) or isinstance(v, bool) or not MIN_SCALE <= v <= MAX_SCALE for v in scale):
            raise ValueError("A Component's scale has to be two whole numbers of thousandths, from 1 up to 10000")
        object.__setattr__(self, "offset", offset)
        object.__setattr__(self, "scale", scale)

    @property
    def is_adjusted(self) -> bool:
        """Whether it's been moved or scaled from where its placement puts it."""
        return self.offset != (0, 0) or self.scale != (FULL_SCALE, FULL_SCALE)

def is_private_use(code_point: int) -> bool:
    """Whether a code point is in one of Unicode's Private Use Areas."""
    return any(start <= code_point <= end for start, end in PRIVATE_USE_AREAS)

def check_code_point(code_point: int) -> int:
    """Make sure a number can be a Grapheme's code point, and give it back.

    Surrogates and control characters can't be written on their own, so they're refused.

    :raises ValueError: If it isn't a code point a Grapheme can have.
    """
    if not isinstance(code_point, int) or not 0 < code_point <= MAX_CODE_POINT:
        raise ValueError(f"{code_point!r} isn't a Unicode code point")
    if unicodedata.category(chr(code_point)) in ("Cs", "Cc"):
        raise ValueError(f"{code_point_notation(code_point)} can't be written on its own")
    return code_point

def parse_code_point(text: str) -> int:
    """Read a code point the way people write them: "U+0061", "0x61", "61", or the character itself, like "a".

    A single character is always the character itself, so "a" is U+0061 and "5" is U+0035.
    Anything longer is read as hex, like after "U+".

    :raises ValueError: If it isn't one code point.
    """
    text = text.strip()
    if not text:
        raise ValueError("Type a code point, like U+0061, or the character itself")
    if len(text) == 1:
        return check_code_point(ord(text))
    digits = text
    for prefix in ("U+", "u+", "0x", "0X"):
        if digits.startswith(prefix):
            digits = digits[len(prefix):]
            break
    try:
        return check_code_point(int(digits, 16))
    except ValueError:
        raise ValueError(f"{text!r} isn't a code point, like U+0061") from None

def code_point_notation(code_point: int) -> str:
    """Write a code point the standard way, like U+0061."""
    return f"U+{code_point:04X}"

def default_grapheme_name(code_point: int) -> str:
    """The name a Grapheme gets if you don't give it one: its Unicode name, like "latin small letter a".

    Private Use Area code points don't have one, so they're named by their code point, like "U+E000".
    """
    return unicodedata.name(chr(code_point), "").lower() or code_point_notation(code_point)

# The longest name an exported font can have. A PostScript font name can't be any longer.
MAX_FONT_NAME_LENGTH = 63
# The biggest major version an exported font can have, which is what the font's version number can hold.
MAX_FONT_VERSION_MAJOR = 32767

@dataclass(frozen=True, order=True)
class FontVersion:
    """The version of a Script's exported font, like 1.002: a major number, then a minor one in thousandths, the way fonts write it."""
    major: int = 1
    minor: int = 0

    def __post_init__(self):
        for value in (self.major, self.minor):
            if not isinstance(value, int) or isinstance(value, bool):
                raise ValueError("A font version is made of whole numbers")
        if not 0 <= self.major <= MAX_FONT_VERSION_MAJOR:
            raise ValueError(f"A font version has to be from 0 up to {MAX_FONT_VERSION_MAJOR}.999")
        if not 0 <= self.minor <= 999:
            raise ValueError("A font version's minor number has to be from 0 to 999, like 1.002")

    @classmethod
    def parse(cls, text: str) -> "FontVersion":
        """Read a version like "1", "1.2" (which is 1.200), or "1.002". A leading "v" or "Version" is fine too.

        :raises ValueError: If it isn't one.
        """
        match = re.fullmatch(r"(?:v(?:ersion)?\s*)?(\d+)(?:\.(\d{1,3}))?", text.strip(), re.IGNORECASE)
        if match is None:
            raise ValueError(f"{text.strip()!r} isn't a font version, like 1.000")
        major, minor = match.groups()
        return cls(int(major), int(minor.ljust(3, "0")) if minor else 0)

    def __str__(self) -> str:
        return f"{self.major}.{self.minor:03d}"

DEFAULT_FONT_VERSION = FontVersion()

def check_font_name(name: str) -> str:
    """Tidy up a name for a Script's exported font and give it back. An empty name means the font is named after the Script.

    :raises ValueError: If it's too long or has control characters in it.
    """
    name = " ".join(name.split())
    if len(name) > MAX_FONT_NAME_LENGTH:
        raise ValueError(f"A font name can be at most {MAX_FONT_NAME_LENGTH} characters long")
    if any(unicodedata.category(c).startswith("C") for c in name):
        raise ValueError("A font name can't have control characters in it")
    return name

class PrivateUseAssigner:
    """Hands out automatic Private Use Area code points to Graphemes that don't have one.

    It takes the next free code point after the last one it handed out, filling the Basic Multilingual Plane's
    Private Use Area (U+E000 to U+F8FF) first, then Supplementary Private Use Area-A, then -B.
    It never goes back, so a code point stays retired after its Grapheme is removed, and text typed with an
    older font never turns into a different Grapheme. Code points a Grapheme already has are skipped.
    """

    def __init__(self, in_use: Callable[[], set[int]]):
        """
        :param in_use: Callable[[], set[int]]: The code points Graphemes have right now, which are skipped.
        """
        self._in_use = in_use
        self._last: int | None = None

    @property
    def last(self) -> int | None:
        """The last code point handed out, or None if none has been yet. It's saved, so loading carries on after it."""
        return self._last

    @last.setter
    def last(self, code_point: int | None):
        if code_point is not None and not is_private_use(code_point):
            raise ValueError(f"{code_point_notation(code_point)} isn't in a Private Use Area")
        self._last = code_point

    def next(self) -> int:
        """Hand out the next free code point.

        :raises ValueError: If every Private Use Area code point after the last one is taken.
        """
        in_use = self._in_use()
        for start, end in PRIVATE_USE_AREAS:
            if self._last is not None and self._last > end:
                continue
            first = start if self._last is None or self._last < start else self._last + 1
            for code_point in range(first, end + 1):
                if code_point not in in_use:
                    self._last = code_point
                    return code_point
        raise ValueError("There are no Private Use Area code points left")

class Grapheme:
    """One written symbol in a Script.

    It has a stable ID, a name, a Unicode code point, an optional Glyph, and an optional list of Components.
    One added without a code point gets an automatic one in a Private Use Area, which never changes after that.
    """

    def __init__(self, id: int, script_id: int, name: str, code_point: int | None, components: Iterable[Component] = ()):
        # Graphemes are made and changed by their Script, which hands out the ID and checks the Components.
        self._id = id
        self._script_id = script_id
        self._name = name
        self._code_point = code_point
        # Set and cleared by the Project's Glyphs (see glyphs.py), so the Glyph goes when the Grapheme does.
        # For a composed Grapheme it's only there once it has a width or a drawn override (see glyphs.py).
        self._glyph: "Glyph | None" = None
        self._components: list[Component] = list(components)
        # The Script it's in, set by the Script, so it can find its Components to tell whether it has a composed Glyph.
        self._script: "Script | None" = None
        # The Source Grapheme it evolved from, by ID, in any Script. Set by the Project's Scripts, which checks it.
        self._source_id: int | None = None

    @property
    def id(self) -> int:
        return self._id

    @property
    def script_id(self) -> int:
        return self._script_id

    @property
    def name(self) -> str:
        return self._name

    @property
    def code_point(self) -> int | None:
        return self._code_point

    @property
    def source_id(self) -> int | None:
        """The ID of the Source Grapheme it evolved from, which can be in any Script. Ask the Project's Scripts for the Grapheme,
        since one that was removed counts as none."""
        return self._source_id

    @property
    def components(self) -> list[Component]:
        """The Components it's built from, in order. Empty if it isn't built from any."""
        return list(self._components)

    @property
    def is_composed(self) -> bool:
        """Whether it's built from Components."""
        return bool(self._components)

    @property
    def text(self) -> str | None:
        """The Grapheme as a string to show, or None if it isn't displayable."""
        return chr(self._code_point) if self._code_point is not None else None

    @property
    def has_glyph(self) -> bool:
        """Whether the Grapheme is drawn from a Glyph. Get it from the Project's Glyphs.

        That's its own drawn Glyph, or for a composed Grapheme, the Glyph built from its Components once every one of them has a Glyph.
        """
        return self._has_glyph(frozenset())

    def _has_glyph(self, seen: frozenset[int]) -> bool:
        glyph = self._glyph
        if glyph is not None and not glyph.is_composed:
            return True
        # Scripts don't let a Grapheme contain itself, but `seen` makes sure a loop can't recurse forever anyway.
        if not self._components or self._script is None or self._id in seen:
            return False
        seen = seen | {self._id}
        for component in self._components:
            part = self._script.get_grapheme(component.grapheme_id)
            if part is None or not part._has_glyph(seen):
                return False
        return True

    @property
    def is_displayable(self) -> bool:
        """Whether the Grapheme can be shown, either from its code point or from its Glyph."""
        return self._code_point is not None or self.has_glyph

    @property
    def is_private_use(self) -> bool:
        """Whether the code point is in a Private Use Area, so it needs its Script's font to show."""
        return self._code_point is not None and is_private_use(self._code_point)

    @property
    def notation(self) -> str:
        """The code point written like U+0061, or "" if there isn't one."""
        return code_point_notation(self._code_point) if self._code_point is not None else ""

    def __repr__(self) -> str:
        return f"<Grapheme {self.id} {self.name!r} {self.notation or 'no code point'}>"

@dataclass(frozen=True)
class ScriptPreset:
    """An existing Unicode script a Script can start from, with the code points it fills in, in order."""
    name: str
    direction: WritingDirection
    code_points: tuple[int, ...]

def _span(first: str, last: str, skip: str = "") -> tuple[int, ...]:
    return tuple(c for c in range(ord(first), ord(last) + 1) if chr(c) not in skip)

# Each preset is a script's basic letters, capitals first where it has them.
# NOTE: they're only a quick start. Accented letters and extras can be added by code point afterwards.
PRESETS: dict[str, ScriptPreset] = {preset.name: preset for preset in (
    ScriptPreset("Latin", WritingDirection.LEFT_TO_RIGHT, _span("A", "Z") + _span("a", "z")),
    # Cyrillic as used for Russian, with Ё and ё in their usual place after Е and е.
    ScriptPreset("Cyrillic", WritingDirection.LEFT_TO_RIGHT,
                 _span("А", "Е") + (ord("Ё"),) + _span("Ж", "Я") + _span("а", "е") + (ord("ё"),) + _span("ж", "я")),
    # The reserved code point between ρ and σ (U+03A2) is skipped, and final ς sits before σ like in Unicode.
    ScriptPreset("Greek", WritingDirection.LEFT_TO_RIGHT, _span("Α", "Ω", "΢") + _span("α", "ω")),
    ScriptPreset("Hebrew", WritingDirection.RIGHT_TO_LEFT, _span("א", "ת")),
    # The 28 basic letters, without the hamza forms and other extras in the same block.
    ScriptPreset("Arabic", WritingDirection.RIGHT_TO_LEFT, _span("ا", "غ", "ة") + _span("ف", "ي", "ى")),
)}

class Script:
    """A set of Graphemes and a writing direction, which any Language in the Project can write with.

    The font is the family used to show its Graphemes, which is how Private Use Area code points get a shape
    before the Glyph editor exists. An empty font means the app's own.
    It's exported as a font of its own (see font_export.py) with the export font name and version kept here.
    """

    def __init__(self, id: int, name: str, new_id: Callable[[], int], direction: WritingDirection = WritingDirection.LEFT_TO_RIGHT, font: str = "",
                 assigner: PrivateUseAssigner | None = None):
        # Scripts are made by the Project's Scripts, which hands out the IDs and automatic code points.
        # On its own, a Script only keeps its own Graphemes' code points apart.
        self._id = id
        self._name = name
        self._new_id = new_id
        self._assigner = assigner or PrivateUseAssigner(lambda: {g.code_point for g in self._graphemes if g.code_point is not None})
        self.direction = direction
        self.font = font
        # The heights its Glyphs line up on in the Glyph editor.
        self.guide_lines = DEFAULT_GUIDE_LINES
        # What its exported font is called and which version it is (see font_export.py).
        self.export_font_name = ""
        self.export_font_version = DEFAULT_FONT_VERSION
        # The user's own Descriptors, like Era, for when it was used. See descriptors.py.
        self.descriptors = Descriptors()
        # In the order the user sees them, like alphabetical order.
        self._graphemes: list[Grapheme] = []
        # The same Graphemes by ID, so finding one stays quick in a logography with thousands.
        self._by_id: dict[int, Grapheme] = {}
        self._keyboard_layout = KeyboardLayout(self)

    @property
    def id(self) -> int:
        return self._id

    @property
    def name(self) -> str:
        return self._name

    @property
    def direction(self) -> WritingDirection:
        return self._direction

    @direction.setter
    def direction(self, direction: WritingDirection):
        self._direction = WritingDirection(direction)

    @property
    def font(self) -> str:
        """The font family the Graphemes are shown in, or "" for the app's own."""
        return self._font

    @font.setter
    def font(self, font: str):
        self._font = font.strip()

    @property
    def guide_lines(self) -> GuideLines:
        """The heights of the baseline, x-height, cap height, ascender, and descender its Glyphs line up on."""
        return self._guide_lines

    @guide_lines.setter
    def guide_lines(self, guide_lines: GuideLines):
        if not isinstance(guide_lines, GuideLines):
            raise TypeError("A Script's guide lines have to be GuideLines")
        self._guide_lines = guide_lines

    @property
    def export_font_name(self) -> str:
        """The family name of the font it's exported as, or "" to name the font after the Script."""
        return self._export_font_name

    @export_font_name.setter
    def export_font_name(self, name: str):
        """:raises ValueError: If the name is too long or has control characters in it."""
        self._export_font_name = check_font_name(name)

    @property
    def export_font_family(self) -> str:
        """The family name its exported font gets: the one set for it, or else the Script's name."""
        return self._export_font_name or self._name

    @property
    def export_font_version(self) -> FontVersion:
        """The version of the font it's exported as, so you can tell exports apart."""
        return self._export_font_version

    @export_font_version.setter
    def export_font_version(self, version: FontVersion):
        if not isinstance(version, FontVersion):
            raise TypeError("A Script's font version has to be a FontVersion")
        self._export_font_version = version

    @property
    def graphemes(self) -> list[Grapheme]:
        return list(self._graphemes)

    @property
    def keyboard_layout(self) -> KeyboardLayout:
        """Which key types which of the Script's Graphemes, so it can be typed outside the app. Every Script has one."""
        return self._keyboard_layout

    def add_grapheme(self, code_point: int | str | None = None, name: str | None = None) -> Grapheme:
        """Add a Grapheme to the end of the Script.

        The code point can be a number, or text like "U+E000" or "a" (see parse_code_point).
        Without one, the Grapheme gets the next automatic Private Use Area code point, and it needs a name then.
        Without a name, it gets its Unicode name.

        :raises ValueError: If the code point isn't valid or another Grapheme in the Script has it, or there's no name,
            or there are no Private Use Area code points left.
        """
        code_point = self._check_code_point(code_point)
        name = self._check_name(name, code_point)
        if code_point is None:
            code_point = self._assigner.next()
        grapheme = Grapheme(self._new_id(), self.id, name, code_point)
        self._append(grapheme)
        return grapheme

    def add_graphemes(self, code_points: list[int]) -> list[Grapheme]:
        """Add a Grapheme for each code point the Script doesn't have yet, each with its Unicode name, and return the new ones.

        :raises ValueError: If a code point isn't valid. Nothing is added then.
        """
        # Check them all first, so a bad one doesn't leave half of them added.
        new = []
        for code_point in code_points:
            check_code_point(code_point)
            if self.grapheme_for(code_point) is None and code_point not in new:
                new.append(code_point)
        return [self.add_grapheme(code_point) for code_point in new]

    def rename_grapheme(self, grapheme: Grapheme, name: str):
        """:raises KeyError: If the Grapheme isn't in this Script.
        :raises ValueError: If the name is blank.
        """
        self._check(grapheme)
        grapheme._name = self._check_name(name, grapheme.code_point, required=True)

    def set_code_point(self, grapheme: Grapheme, code_point: int | str | None):
        """Give a Grapheme a new code point by hand. Its name stays the same.

        None means you don't want to manage it: a Private Use Area code point is kept as it is,
        and any other gives way to the next automatic one.

        :raises KeyError: If the Grapheme isn't in this Script.
        :raises ValueError: If the code point isn't valid or another Grapheme in the Script has it,
            or there are no Private Use Area code points left.
        """
        self._check(grapheme)
        code_point = self._check_code_point(code_point, grapheme)
        if code_point is None:
            if grapheme.is_private_use:
                return
            code_point = self._assigner.next()
        grapheme._code_point = code_point

    def remove_grapheme(self, grapheme: Grapheme) -> list[Grapheme]:
        """Remove a Grapheme. Its ID is never handed out again, and the keys that typed it are unmapped.

        Graphemes that use it as a Component lose that Component. Ask graphemes_using first to warn about them.

        :returns: The Graphemes that lost it as a Component.
        :raises KeyError: If the Grapheme isn't in this Script.
        """
        self._check(grapheme)
        users = self.graphemes_using(grapheme)
        self._take(grapheme)
        for user in users:
            user._components = [c for c in user._components if c.grapheme_id != grapheme.id]
        self._keyboard_layout._forget(grapheme)
        return users

    def move_grapheme(self, grapheme: Grapheme, index: int):
        """Move a Grapheme to a new place in the Script's order.

        :raises KeyError: If the Grapheme isn't in this Script.
        """
        self._check(grapheme)
        self._graphemes.remove(grapheme)
        self._graphemes.insert(max(0, min(index, len(self._graphemes))), grapheme)

    def add_component(self, grapheme: Grapheme, part: Grapheme, role: ComponentRole = ComponentRole.SHAPE,
                      placement: ComponentPlacement | None = None, index: int | None = None) -> Component:
        """Build a Grapheme from one more Component, another Grapheme in this Script.

        It goes at the end unless you give an index.
        Without a placement, one that goes first is on the left and any other is on the right.

        :raises KeyError: If either Grapheme isn't in this Script.
        :raises ValueError: If the Grapheme would contain itself, directly or through other Components.
        """
        self._check(grapheme)
        index = len(grapheme._components) if index is None else max(0, min(index, len(grapheme._components)))
        if placement is None:
            placement = ComponentPlacement.LEFT if index == 0 else ComponentPlacement.RIGHT
        component = Component(part.id, role, placement)
        self._check_component(grapheme, component)
        grapheme._components.insert(index, component)
        return component

    def set_components(self, grapheme: Grapheme, components: Iterable[Component]):
        """Replace all of a Grapheme's Components at once. An empty list makes it a plain Grapheme again.

        :raises KeyError: If the Grapheme or a Component's Grapheme isn't in this Script.
        :raises ValueError: If the Grapheme would contain itself. Nothing changes then.
        """
        self._check(grapheme)
        components = list(components)
        for component in components:
            self._check_component(grapheme, component)
        grapheme._components = components

    def change_component(self, grapheme: Grapheme, index: int, role: ComponentRole | None = None,
                         placement: ComponentPlacement | None = None, offset: tuple[int, int] | None = None,
                         scale: tuple[int, int] | None = None) -> Component:
        """Give one of a Grapheme's Components a new role, placement, offset, or scale. Leave any out to keep it.

        The offset and scale move and size it in the composed Glyph, from where its placement puts it (see Component).

        :raises KeyError: If the Grapheme isn't in this Script.
        :raises IndexError: If it doesn't have a Component at that index.
        :raises ValueError: If the offset or scale isn't valid. Nothing changes then.
        """
        self._check(grapheme)
        old = grapheme._components[self._check_index(grapheme, index)]
        changes = {name: value for name, value in (("role", role), ("placement", placement), ("offset", offset), ("scale", scale))
                   if value is not None}
        component = replace(old, **changes)
        grapheme._components[index] = component
        return component

    def move_component(self, grapheme: Grapheme, index: int, new_index: int):
        """Move one of a Grapheme's Components to a new place in its order.

        :raises KeyError: If the Grapheme isn't in this Script.
        :raises IndexError: If it doesn't have a Component at that index.
        """
        self._check(grapheme)
        component = grapheme._components.pop(self._check_index(grapheme, index))
        grapheme._components.insert(max(0, min(new_index, len(grapheme._components))), component)

    def remove_component(self, grapheme: Grapheme, index: int) -> Component:
        """Take one Component off a Grapheme. The Grapheme it pointed at stays in the Script.

        :raises KeyError: If the Grapheme isn't in this Script.
        :raises IndexError: If it doesn't have a Component at that index.
        """
        self._check(grapheme)
        return grapheme._components.pop(self._check_index(grapheme, index))

    def component_graphemes(self, grapheme: Grapheme) -> list[Grapheme]:
        """The Graphemes a Grapheme is built from, in its Components' order."""
        found = (self.get_grapheme(component.grapheme_id) for component in grapheme._components)
        return [g for g in found if g is not None]

    def graphemes_using(self, part: Grapheme) -> list[Grapheme]:
        """Every Grapheme that uses a Grapheme as one of its Components, in the Script's order. This is its family."""
        return [g for g in self._graphemes if any(c.grapheme_id == part.id for c in g._components)]

    def contains(self, grapheme: Grapheme, part: Grapheme) -> bool:
        """Whether a Grapheme is built from another, directly or through other Components."""
        seen = set()
        waiting = [c.grapheme_id for c in grapheme._components]
        while waiting:
            id = waiting.pop()
            if id == part.id:
                return True
            if id in seen:
                continue
            seen.add(id)
            inner = self.get_grapheme(id)
            if inner is not None:
                waiting.extend(c.grapheme_id for c in inner._components)
        return False

    def get_grapheme(self, id: int) -> Grapheme | None:
        return self._by_id.get(id)

    def grapheme_for(self, code_point: int) -> Grapheme | None:
        """Find the Grapheme with a code point."""
        return next((g for g in self._graphemes if g.code_point == code_point), None)

    def text(self, graphemes: list[Grapheme] | None = None) -> str:
        """Join Graphemes into a string to show, leaving out the ones that aren't displayable. It's all of them by default."""
        graphemes = self._graphemes if graphemes is None else graphemes
        return "".join(g.text for g in graphemes if g.text is not None)

    def _check(self, grapheme: Grapheme):
        if self.get_grapheme(grapheme.id) is not grapheme:
            raise KeyError(f"Grapheme {grapheme.id} isn't in {self.name}")

    def _check_component(self, grapheme: Grapheme, component: Component):
        part = self.get_grapheme(component.grapheme_id)
        if part is None:
            raise KeyError(f"Grapheme {component.grapheme_id} isn't in {self.name}, and Components come from the same Script")
        # Containing itself would make it endlessly big, so it couldn't be drawn or spelled.
        if part is grapheme:
            raise ValueError(f"{grapheme.name} can't be one of its own Components")
        if self.contains(part, grapheme):
            raise ValueError(f"{grapheme.name} can't be built from {part.name}, since {part.name} is built from {grapheme.name}")

    @staticmethod
    def _check_index(grapheme: Grapheme, index: int) -> int:
        # Negative indexes would quietly pick from the end, so they're refused like any other bad index.
        if not 0 <= index < len(grapheme._components):
            raise IndexError(f"{grapheme.name} doesn't have a Component {index}")
        return index

    def _check_code_point(self, code_point: int | str | None, grapheme: Grapheme | None = None) -> int | None:
        if code_point is None:
            return None
        code_point = parse_code_point(code_point) if isinstance(code_point, str) else check_code_point(code_point)
        # Two Graphemes with one code point would look the same, so Spelling Rules couldn't be read back.
        other = self.grapheme_for(code_point)
        if other is not None and other is not grapheme:
            raise ValueError(f"{other.name} already has {code_point_notation(code_point)} in {self.name}")
        return code_point

    @staticmethod
    def _check_name(name: str | None, code_point: int | None, required: bool = False) -> str:
        name = (name or "").strip()
        if name:
            return name
        if code_point is None or required:
            raise ValueError("A Grapheme without a code point needs a name" if code_point is None else "A Grapheme needs a name")
        return default_grapheme_name(code_point)

    def _restore(self, grapheme: Grapheme):
        # Put back a Grapheme loaded from a file, keeping its ID. They come back in their saved order.
        self._append(grapheme)

    def _append(self, grapheme: Grapheme):
        # Put a Grapheme at the end of this Script, as its own.
        grapheme._script = self
        grapheme._script_id = self.id
        self._graphemes.append(grapheme)
        self._by_id[grapheme.id] = grapheme

    def _take(self, grapheme: Grapheme):
        # Take a Grapheme out of this Script. Its Glyph stays with it, for a move to another Script.
        self._graphemes.remove(grapheme)
        del self._by_id[grapheme.id]
        grapheme._script = None

    def _assign_missing_code_points(self):
        # Files from before automatic code points can have Graphemes without one, so they get theirs on load.
        for grapheme in self._graphemes:
            if grapheme._code_point is None:
                grapheme._code_point = self._assigner.next()

    def __iter__(self) -> Iterator[Grapheme]:
        return iter(list(self._graphemes))

    def __len__(self) -> int:
        return len(self._graphemes)

    def __repr__(self) -> str:
        return f"<Script {self.id} {self.name!r}: {len(self._graphemes)} Graphemes>"

class Scripts:
    """The Project's Scripts. Languages share them, so they live on the Project, not on a Language."""

    def __init__(self, new_id: Callable[[], int], on_remove: Callable[[Script], None] | None = None):
        """
        :param new_id: Callable[[], int]: Gives out a new record ID each time it's called, so IDs are unique in the Project.
        :param on_remove: Called with a Script just before it's removed, so the Orthographies writing with it can let go.
        """
        self._new_id = new_id
        self._on_remove = on_remove
        self._scripts: list[Script] = []
        # One for the whole Project, so two Scripts' fonts and Keyboard Layouts can be installed side by side.
        self._assigner = PrivateUseAssigner(self._code_points_in_use)

    @property
    def last_private_use(self) -> int | None:
        """The last automatic Private Use Area code point handed out in the Project, or None if none has been yet."""
        return self._assigner.last

    def add(self, name: str, direction: WritingDirection = WritingDirection.LEFT_TO_RIGHT, font: str = "") -> Script:
        """Make a new, empty Script.

        :raises ValueError: If the name is blank or another Script already has it.
        """
        script = Script(self._new_id(), self._check_name(name), self._new_id, direction, font, self._assigner)
        self._scripts.append(script)
        return script

    def add_from_preset(self, preset: str | ScriptPreset, name: str | None = None) -> Script:
        """Make a new Script filled in from an existing Unicode script, like "Latin" or "Cyrillic" (see PRESETS).

        It's named after the preset unless you give it a name, and takes the preset's writing direction.

        :raises KeyError: If there's no preset with that name.
        :raises ValueError: If the name is blank or another Script already has it.
        """
        if isinstance(preset, str):
            preset = PRESETS[preset]
        script = self.add(preset.name if name is None else name, preset.direction)
        script.add_graphemes(list(preset.code_points))
        return script

    def rename(self, script: Script, name: str):
        """:raises KeyError: If the Script isn't in this Project.
        :raises ValueError: If the name is blank or another Script already has it.
        """
        self._check(script)
        script._name = self._check_name(name, script)

    def remove(self, script: Script):
        """Remove a Script and its Graphemes, and every Orthography that writes with it. Their IDs are never handed out again.

        :raises KeyError: If the Script isn't in this Project.
        """
        self._check(script)
        # The Orthographies that write with it go first, since they can't spell without it.
        if self._on_remove is not None:
            self._on_remove(script)
        self._scripts.remove(script)

    def get(self, id: int) -> Script | None:
        return next((s for s in self._scripts if s.id == id), None)

    def find(self, name: str) -> Script | None:
        """Find a Script by name, ignoring case and spaces around it."""
        key = name.strip().casefold()
        return next((s for s in self._scripts if s.name.casefold() == key), None)

    def grapheme(self, id: int) -> Grapheme | None:
        """Find a Grapheme by ID in any Script."""
        return next((g for s in self._scripts if (g := s._by_id.get(id)) is not None), None)

    def script_of(self, grapheme: Grapheme) -> Script | None:
        """The Script a Grapheme is in, or None if it isn't in this Project."""
        script = self.get(grapheme.script_id)
        return script if script is not None and script.get_grapheme(grapheme.id) is grapheme else None

    def describe(self, grapheme: Grapheme) -> str:
        """A Grapheme's name and its Script's, like "ka (Runes)", for saying where a Source Grapheme is."""
        script = self.script_of(grapheme)
        return f"{grapheme.name} ({script.name})" if script is not None else grapheme.name

    def source_of(self, grapheme: Grapheme) -> Grapheme | None:
        """The Source Grapheme a Grapheme evolved from, in any Script, or None if it has none or its source was removed."""
        return self.grapheme(grapheme._source_id) if grapheme._source_id is not None else None

    def set_source(self, grapheme: Grapheme, source: Grapheme | None):
        """Say which Grapheme a Grapheme evolved from. It can be in any Script. None takes the source away.

        :raises KeyError: If either Grapheme isn't in this Project.
        :raises ValueError: If the source is the Grapheme itself, or evolved from it, which would make a loop.
        """
        if self.script_of(grapheme) is None:
            raise KeyError(f"Grapheme {grapheme.id} isn't in this Project")
        if source is None:
            grapheme._source_id = None
            return
        if self.script_of(source) is None:
            raise KeyError(f"Grapheme {source.id} isn't in this Project")
        if source is grapheme or grapheme in self.source_chain(source):
            raise ValueError(f"{grapheme.name} can't evolve from {source.name}, since {source.name} evolved from it")
        grapheme._source_id = source.id

    def source_chain(self, grapheme: Grapheme) -> list[Grapheme]:
        """The Graphemes a Grapheme evolved from, its source first and back to the oldest. Empty if it has no source."""
        chain: list[Grapheme] = []
        seen = {grapheme.id}
        source = self.source_of(grapheme)
        # set_source doesn't allow loops, but `seen` makes sure a broken file can't loop forever anyway.
        while source is not None and source.id not in seen:
            chain.append(source)
            seen.add(source.id)
            source = self.source_of(source)
        return chain

    def evolved_into(self, source: Grapheme) -> list[Grapheme]:
        """The Graphemes that evolved from this one, which name it as their source, in Script order."""
        return [g for script in self._scripts for g in script if g._source_id == source.id]

    def _check(self, script: Script):
        if self.get(script.id) is not script:
            raise KeyError(f"Script {script.id} isn't in this Project")

    def _check_name(self, name: str, script: Script | None = None) -> str:
        # Script names have to be unique, so an Orthography's Script picker can tell them apart.
        name = name.strip()
        if not name:
            raise ValueError("A Script needs a name")
        other = self.find(name)
        if other is not None and other is not script:
            raise ValueError(f"There's already a Script called {other.name!r}")
        return name

    def _code_points_in_use(self) -> set[int]:
        return {g.code_point for s in self._scripts for g in s._graphemes if g.code_point is not None}

    def _restore(self, script: Script):
        # Put back a Script loaded from a file, keeping its ID. It shares the Project's automatic code points.
        script._assigner = self._assigner
        self._scripts.append(script)

    def _restore_private_use(self, last: int | None):
        # Carry on after the last automatic code point the file had, then give the Graphemes that have none theirs.
        self._assigner.last = last
        for script in self._scripts:
            script._assign_missing_code_points()

    def __iter__(self) -> Iterator[Script]:
        return iter(list(self._scripts))

    def __len__(self) -> int:
        return len(self._scripts)

    def __contains__(self, script: Script) -> bool:
        return self.get(script.id) is script

__all__ = ["Component", "DEFAULT_FONT_VERSION", "FontVersion", "MAX_FONT_NAME_LENGTH", "MAX_FONT_VERSION_MAJOR", "FULL_SCALE", "MAX_OFFSET", "MAX_SCALE", "MIN_SCALE", "ComponentPlacement", "ComponentRole", "Grapheme", "MAX_CODE_POINT", "PRESETS", "PRIVATE_USE_AREAS", "PrivateUseAssigner", "Script", "ScriptPreset", "Scripts", "WritingDirection",
           "check_code_point", "check_font_name", "code_point_notation", "default_grapheme_name", "is_private_use", "parse_code_point"]
