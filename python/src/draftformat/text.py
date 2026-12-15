# SPDX-License-Identifier: Apache-2.0
"""Strings as UTF-16 code units.

Every offset and length in a ``.draft`` file counts UTF-16 code units (§12.3, [OFF-1]). Python
strings count code points, so this module converts at the boundary. A character outside the Basic
Multilingual Plane is two units; every other character is one.
"""

from __future__ import annotations

__all__ = [
    "Units",
    "utf16_length",
    "to_utf16",
    "from_utf16",
    "is_space_unit",
    "utf16_sort_key",
]


def _encode(text: str) -> bytes:
    return text.encode("utf-16-le", "surrogatepass")


def _decode(data: bytes) -> str:
    return data.decode("utf-16-le", "surrogatepass")


def utf16_length(text: str) -> int:
    """The length of ``text`` in UTF-16 units."""
    return len(_encode(text)) // 2


def to_utf16(text: str, index: int) -> int:
    """The UTF-16 offset of the code point at ``index``."""
    return utf16_length(text[:index])


def from_utf16(text: str, offset: int) -> int:
    """The code point index of the UTF-16 ``offset``.

    An offset between the two halves of a surrogate pair maps to the character after the pair.
    """
    units = 0
    for i, ch in enumerate(text):
        if units >= offset:
            return i
        units += 2 if ord(ch) > 0xFFFF else 1
    return len(text)


def utf16_sort_key(text: str) -> bytes:
    """A key that orders strings by their UTF-16 units, compared unit by unit ([ENT-1], [JSON-4])."""
    return text.encode("utf-16-be", "surrogatepass")


# The units ECMAScript's \s matches (§13.2).
_SPACE_UNITS = frozenset(
    [0x09, 0x0A, 0x0B, 0x0C, 0x0D, 0x20, 0xA0, 0x1680]
    + list(range(0x2000, 0x200B))
    + [0x2028, 0x2029, 0x202F, 0x205F, 0x3000, 0xFEFF]
)


def is_space_unit(unit: int) -> bool:
    """Whether a UTF-16 unit is a space unit of §13.2."""
    return unit in _SPACE_UNITS


class Units:
    """A string seen as a sequence of UTF-16 code units."""

    __slots__ = ("text", "_data")

    def __init__(self, text: str) -> None:
        self.text = text
        self._data = _encode(text)

    def __len__(self) -> int:
        return len(self._data) // 2

    def unit(self, index: int) -> int:
        """The unit at ``index``."""
        return self._data[2 * index] | (self._data[2 * index + 1] << 8)

    def slice(self, start: int, end: int) -> str:
        """The text from unit ``start`` to unit ``end``, exclusive."""
        return _decode(self._data[2 * start : 2 * end])

    def equals(self, start: int, end: int, other: str) -> bool:
        """Whether the units from ``start`` to ``end`` are exactly the units of ``other``."""
        if not 0 <= start <= end <= len(self):
            return False
        return self._data[2 * start : 2 * end] == _encode(other)

    def splits_pair(self, offset: int) -> bool:
        """Whether ``offset`` falls between the two halves of a surrogate pair."""
        if not 0 < offset < len(self):
            return False
        return 0xD800 <= self.unit(offset - 1) <= 0xDBFF and 0xDC00 <= self.unit(offset) <= 0xDFFF

    def occurrences(self, needle: str, limit: int) -> list[int]:
        """Where ``needle`` begins in the text, in units, overlapping, at most ``limit`` of them."""
        data = _encode(needle)
        found: list[int] = []
        position = 0
        while len(found) < limit:
            at = self._data.find(data, position)
            if at < 0:
                break
            if at % 2 == 0:
                found.append(at // 2)
                position = at + 2
            else:
                position = at + 1
        return found
