# keyboard.py
#
# Keyboard Layouts: which Grapheme each physical key types on each modifier layer.
# The keys come from one physical model, ISO/ANSI scan positions, which every export writer shares.
# The writers themselves live in keyboard_export.py, so this module knows nothing about any file format.

from collections.abc import Iterator
from dataclasses import dataclass
from enum import IntEnum
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from writing import Grapheme, Script

class Layer(IntEnum):
    """A modifier layer: which modifier keys are held down. AltGr is the Option key on a Mac."""
    # The values match KeyboardLayer in the .proto, so they can be saved as is.
    BASE = 0
    SHIFT = 1
    ALTGR = 2
    SHIFT_ALTGR = 3

    def __str__(self) -> str:
        return LAYER_NAMES[self]

    @property
    def has_shift(self) -> bool:
        return self in (Layer.SHIFT, Layer.SHIFT_ALTGR)

    @property
    def has_altgr(self) -> bool:
        return self in (Layer.ALTGR, Layer.SHIFT_ALTGR)

LAYER_NAMES = {Layer.BASE: "Base", Layer.SHIFT: "Shift", Layer.ALTGR: "AltGr", Layer.SHIFT_ALTGR: "Shift+AltGr"}

@dataclass(frozen=True)
class Key:
    """One physical key that can type a Grapheme, at its ISO/ANSI scan position.

    The name is the position's standard name, like "AD01" for the key US keyboards label Q. XKB uses the same names.
    Each export format has its own number for the position, so they're all kept here, side by side.
    """
    name: str
    # What a US QWERTY keyboard types on it, without and with Shift. An unmapped key keeps typing these.
    us: str
    us_shift: str
    # macOS virtual key code (kVK_ANSI_* in Carbon's Events.h).
    mac_code: int
    # Windows (PC/AT set 1) scan code.
    scan_code: int
    # Only ISO keyboards have it: the extra key between left Shift and Z.
    iso_only: bool = False

    @property
    def label(self) -> str:
        """What the key says on a US keyboard, like "Q" or "1"."""
        if self.name == "SPCE":
            return "Space"
        if self.name == "LSGT":
            return "ISO"
        return self.us.upper() if self.us.isalpha() else self.us

    def us_output(self, layer: Layer) -> str | None:
        """What the key types on a US QWERTY keyboard on a layer. Nothing on the AltGr layers."""
        if layer.has_altgr:
            return None
        return self.us_shift if layer.has_shift else self.us

def _row(prefix: str, us: str, us_shift: str, mac_codes: tuple[int, ...], first_scan_code: int) -> tuple[Key, ...]:
    return tuple(Key(f"{prefix}{n + 1:02d}", us[n], us_shift[n], mac_codes[n], first_scan_code + n) for n in range(len(us)))

TILDE = Key("TLDE", "`", "~", 50, 0x29)
# On ANSI keyboards it's above Enter, and on ISO keyboards it's left of Enter. Both are the same position.
BACKSLASH = Key("BKSL", "\\", "|", 42, 0x2B)
# NOTE: Apple's own ISO keyboards swap this key's code (10) with TILDE's (50). Other ISO keyboards don't.
LESS_GREATER = Key("LSGT", "<", ">", 10, 0x56, iso_only=True)
SPACE = Key("SPCE", " ", " ", 49, 0x39)

# The rows from the top, as they're drawn: numbers, then QWERTY, ASDF, and ZXCV, then the space bar.
KEY_ROWS: tuple[tuple[Key, ...], ...] = (
    (TILDE,) + _row("AE", "1234567890-=", "!@#$%^&*()_+", (18, 19, 20, 21, 23, 22, 26, 28, 25, 29, 27, 24), 0x02),
    _row("AD", "qwertyuiop[]", "QWERTYUIOP{}", (12, 13, 14, 15, 17, 16, 32, 34, 31, 35, 33, 30), 0x10) + (BACKSLASH,),
    _row("AC", "asdfghjkl;'", 'ASDFGHJKL:"', (0, 1, 2, 3, 5, 4, 38, 40, 37, 41, 39), 0x1E),
    (LESS_GREATER,) + _row("AB", "zxcvbnm,./", "ZXCVBNM<>?", (6, 7, 8, 9, 11, 45, 46, 43, 47, 44), 0x2C),
    (SPACE,),
)
KEYS: tuple[Key, ...] = tuple(key for row in KEY_ROWS for key in row)
_KEYS_BY_NAME = {key.name: key for key in KEYS}

def key(name: str) -> Key:
    """Find a key by its position name, like "AD01".

    :raises KeyError: If there's no key with that name.
    """
    return _KEYS_BY_NAME[name]

@dataclass(frozen=True)
class KeyMapping:
    """One key on one layer typing one Grapheme."""
    key: Key
    layer: Layer
    grapheme: "Grapheme"

@dataclass(frozen=True)
class DeadKeyResult:
    """What one following key, on one layer, types instead when it's pressed right after a dead key."""
    key: Key
    layer: Layer
    grapheme: "Grapheme"

@dataclass(frozen=True)
class DeadKey:
    """A key on a layer that types nothing at first, and waits to see which key comes next.

    If the next key has a result, that's typed instead of either key. Otherwise the dead key's own text is typed,
    then the next key's. Its own text, what output() gives for it, is also what it types followed by space.
    """
    key: Key
    layer: Layer
    results: tuple[DeadKeyResult, ...]

    def result(self, key: Key | str, layer: Layer) -> "Grapheme | None":
        """The Grapheme a following key types after this dead key, or None if it has no result."""
        name = key if isinstance(key, str) else key.name
        return next((r.grapheme for r in self.results if r.key.name == name and r.layer == layer), None)

class KeyboardLayout:
    """A mapping from physical keys to Graphemes, so a Script can be typed outside the app.

    Each Script has one. Every key has four layers (see Layer), and each can type one of the Script's Graphemes.
    Keys that aren't mapped keep typing what they do on a US QWERTY keyboard, so digits, punctuation, and space
    still work, and type nothing on the AltGr layers.

    A key on a layer can also be a dead key (see DeadKey), as long as it types something.
    """

    def __init__(self, script: "Script"):
        # Made by its Script, and saved under the Script's ID.
        self._script = script
        self._name = ""
        self._keys: dict[tuple[Key, Layer], "Grapheme"] = {}
        # Each dead key, with the Grapheme each following key and layer types after it.
        self._dead: dict[tuple[Key, Layer], dict[tuple[Key, Layer], "Grapheme"]] = {}

    @property
    def script(self) -> "Script":
        return self._script

    @property
    def name(self) -> str:
        """The name it's installed under, which is its Script's name unless it's been given its own."""
        return self._name or self._script.name

    @name.setter
    def name(self, name: str):
        # A blank name, or the Script's own, means it follows the Script's name.
        name = name.strip()
        self._name = "" if name == self._script.name else name

    @property
    def custom_name(self) -> str:
        """The name it was given, or "" if it follows its Script's name."""
        return self._name

    def map(self, key: Key | str, layer: Layer, grapheme: "Grapheme"):
        """Make a key type a Grapheme on a layer, replacing what it typed before.

        :raises KeyError: If there's no such key, or the Grapheme isn't in this layout's Script.
        """
        key = self._key(key)
        if self._script.get_grapheme(grapheme.id) is not grapheme:
            raise KeyError(f"{grapheme.name} isn't in {self._script.name}")
        self._keys[(key, Layer(layer))] = grapheme

    def unmap(self, key: Key | str, layer: Layer):
        """Make a key on a layer go back to what it types on a US keyboard, and stop it being a dead key.
        Nothing happens if it wasn't mapped.

        :raises KeyError: If there's no such key.
        """
        spot = (self._key(key), Layer(layer))
        self._keys.pop(spot, None)
        self._dead.pop(spot, None)

    def clear(self):
        """Unmap every key on every layer, and remove every dead key."""
        self._keys.clear()
        self._dead.clear()

    def set_dead(self, key: Key | str, layer: Layer, dead: bool = True):
        """Make a key on a layer a dead key, or a normal one again. A normal one forgets its results.
        A dead key's own text is what it types now, whether that's a Grapheme or what a US keyboard types.

        :raises KeyError: If there's no such key.
        :raises ValueError: If it should be dead but types nothing, since then it has nothing to type on its own.
        """
        spot = (self._key(key), Layer(layer))
        if not dead:
            self._dead.pop(spot, None)
        elif spot not in self._dead:
            if not self.output(*spot):
                raise ValueError(f"{spot[0].label} types nothing on {spot[1]}, so it can't be a dead key")
            self._dead[spot] = {}

    def is_dead(self, key: Key | str, layer: Layer) -> bool:
        """Whether a key on a layer is a dead key.

        :raises KeyError: If there's no such key.
        """
        return (self._key(key), Layer(layer)) in self._dead

    def set_dead_result(self, dead_key: Key | str, dead_layer: Layer, key: Key | str, layer: Layer, grapheme: "Grapheme | None"):
        """Make a key on a layer type a Grapheme when it's pressed right after a dead key, replacing what it typed
        after it before. None takes the result away, so the dead key's own text and then the key's are typed.

        :raises KeyError: If there's no such key, or the Grapheme isn't in this layout's Script.
        :raises ValueError: If the dead key isn't one.
        """
        dead = (self._key(dead_key), Layer(dead_layer))
        follower = (self._key(key), Layer(layer))
        if dead not in self._dead:
            raise ValueError(f"{dead[0].label} on {dead[1]} isn't a dead key")
        if grapheme is None:
            self._dead[dead].pop(follower, None)
            return
        if self._script.get_grapheme(grapheme.id) is not grapheme:
            raise KeyError(f"{grapheme.name} isn't in {self._script.name}")
        self._dead[dead][follower] = grapheme

    def dead_key(self, key: Key | str, layer: Layer) -> DeadKey | None:
        """A dead key with its results, in key then layer order, or None if the key isn't a dead key on that layer.

        :raises KeyError: If there's no such key.
        """
        spot = (self._key(key), Layer(layer))
        results = self._dead.get(spot)
        if results is None:
            return None
        order = {k: n for n, k in enumerate(KEYS)}
        ordered = sorted(results.items(), key=lambda item: (order[item[0][0]], item[0][1]))
        return DeadKey(spot[0], spot[1], tuple(DeadKeyResult(k, l, g) for (k, l), g in ordered))

    def dead_keys(self) -> list[DeadKey]:
        """Every dead key, in key then layer order."""
        order = {k: n for n, k in enumerate(KEYS)}
        spots = sorted(self._dead, key=lambda spot: (order[spot[0]], spot[1]))
        return [dead for spot in spots if (dead := self.dead_key(*spot)) is not None]

    def grapheme_at(self, key: Key | str, layer: Layer) -> "Grapheme | None":
        """The Grapheme a key types on a layer, or None if it isn't mapped.

        :raises KeyError: If there's no such key.
        """
        return self._keys.get((self._key(key), Layer(layer)))

    def output(self, key: Key | str, layer: Layer) -> str | None:
        """The text a key types on a layer: its Grapheme, or what a US keyboard types if it isn't mapped,
        or None if it types nothing. Every export writer uses this, so they all agree.

        :raises KeyError: If there's no such key.
        """
        key = self._key(key)
        grapheme = self._keys.get((key, Layer(layer)))
        if grapheme is not None:
            return grapheme.text
        return key.us_output(Layer(layer))

    def mappings(self, layer: Layer | None = None) -> list[KeyMapping]:
        """Every mapped key, in key then layer order, or only those on one layer."""
        result = [KeyMapping(k, l, g) for (k, l), g in self._keys.items() if layer is None or l == layer]
        order = {k: n for n, k in enumerate(KEYS)}
        return sorted(result, key=lambda m: (order[m.key], m.layer))

    def keys_for(self, grapheme: "Grapheme") -> list[KeyMapping]:
        """Every key and layer that types a Grapheme."""
        return [m for m in self.mappings() if m.grapheme is grapheme]

    @property
    def is_empty(self) -> bool:
        """Whether nothing is mapped and it has no name of its own, so there's nothing to save."""
        return not self._keys and not self._dead and not self._name

    @staticmethod
    def _key(key: Key | str) -> Key:
        return _KEYS_BY_NAME[key] if isinstance(key, str) else _KEYS_BY_NAME[key.name]

    def _forget(self, grapheme: "Grapheme"):
        # A removed Grapheme can't be typed anymore, so its keys go back to what they typed before.
        for spot in [spot for spot, g in self._keys.items() if g is grapheme]:
            del self._keys[spot]
        # It can't be typed after a dead key either, and a dead key that now types nothing stops being one.
        for spot, results in list(self._dead.items()):
            for follower in [follower for follower, g in results.items() if g is grapheme]:
                del results[follower]
            if not self.output(*spot):
                del self._dead[spot]

    def __iter__(self) -> Iterator[KeyMapping]:
        return iter(self.mappings())

    def __len__(self) -> int:
        return len(self._keys)

    def __repr__(self) -> str:
        return f"<KeyboardLayout {self.name!r}: {len(self._keys)} keys mapped, {len(self._dead)} dead keys>"

__all__ = ["KEYS", "KEY_ROWS", "LAYER_NAMES", "DeadKey", "DeadKeyResult", "Key", "KeyMapping", "KeyboardLayout", "Layer", "key"]
