# descriptors.py

"""Descriptors: named values the user adds to a Language or a Script, like Era or Region, in their own order."""

from collections.abc import Iterable, Iterator
from dataclasses import dataclass

@dataclass(frozen=True)
class Descriptor:
    """One Descriptor: a name, like "Era", and its value, like "Bronze Age". The value can be blank."""
    name: str
    value: str = ""

class Descriptors:
    """A Language's or Script's Descriptors, in the user's order. Names are unique, ignoring case, and can't be blank.

    They're only descriptions: nothing in the model reads them, but exports and the generated docs show them.
    """

    def __init__(self, descriptors: Iterable[Descriptor | tuple[str, str]] = ()):
        self._items: list[Descriptor] = []
        self.replace(descriptors)

    def __iter__(self) -> Iterator[Descriptor]:
        return iter(list(self._items))

    def __len__(self) -> int:
        return len(self._items)

    def __getitem__(self, index: int) -> Descriptor:
        return self._items[index]

    def __bool__(self) -> bool:
        return bool(self._items)

    @property
    def names(self) -> list[str]:
        return [descriptor.name for descriptor in self._items]

    def value(self, name: str) -> str | None:
        """The value of the Descriptor with this name, ignoring case, or None if there isn't one."""
        index = self._find(name)
        return self._items[index].value if index is not None else None

    def add(self, name: str, value: str = "", index: int | None = None) -> Descriptor:
        """Add a Descriptor, at the end unless you give an index.

        :raises ValueError: If the name is blank or another Descriptor has it.
        """
        descriptor = Descriptor(self._check_name(name), value.strip())
        self._items.insert(len(self._items) if index is None else max(0, min(index, len(self._items))), descriptor)
        return descriptor

    def set(self, index: int, name: str | None = None, value: str | None = None) -> Descriptor:
        """Rename a Descriptor, or change its value, or both.

        :raises IndexError: If there's no Descriptor there.
        :raises ValueError: If the new name is blank or another Descriptor has it.
        """
        old = self._items[index]
        descriptor = Descriptor(old.name if name is None else self._check_name(name, index), old.value if value is None else value.strip())
        self._items[index] = descriptor
        return descriptor

    def move(self, index: int, to: int):
        """Move a Descriptor to another place in the order.

        :raises IndexError: If there's no Descriptor at `index`.
        """
        descriptor = self._items.pop(index)
        self._items.insert(max(0, min(to, len(self._items))), descriptor)

    def remove(self, index: int) -> Descriptor:
        """:raises IndexError: If there's no Descriptor there."""
        return self._items.pop(index)

    def replace(self, descriptors: Iterable[Descriptor | tuple[str, str]]):
        """Put these Descriptors in place of all of them, in this order. If one isn't valid, nothing changes.

        :raises ValueError: If a name is blank or two have the same name.
        """
        new = Descriptors.__new__(Descriptors)
        new._items = []
        for item in descriptors:
            name, value = (item.name, item.value) if isinstance(item, Descriptor) else item
            new.add(name, value)
        self._items = new._items

    def _find(self, name: str) -> int | None:
        key = name.strip().casefold()
        return next((i for i, descriptor in enumerate(self._items) if descriptor.name.casefold() == key), None)

    def _check_name(self, name: str, index: int | None = None) -> str:
        name = name.strip()
        if not name:
            raise ValueError("A Descriptor needs a name")
        found = self._find(name)
        if found is not None and found != index:
            raise ValueError(f"There's already a Descriptor named {self._items[found].name}")
        return name

__all__ = ["Descriptor", "Descriptors"]
