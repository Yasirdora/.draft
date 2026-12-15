# SPDX-License-Identifier: Apache-2.0
"""Anchors (§13): the words around a note, and finding a note's words again after the text changed."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from .text import Units, is_space_unit, utf16_length

__all__ = ["CONTEXT_WIDTH", "context", "refresh", "refind", "AnchorChange"]

CONTEXT_WIDTH = 16


def context(text: str, start: int, end: int) -> tuple[str, str]:
    """The ``prefix`` and ``suffix`` of an anchor on ``text[start:end]`` in UTF-16 units (§13.2).

    The result is the whole words that fit within 16 units on each side, never part of a word.
    """
    units = Units(text)
    length = len(units)
    if not 0 <= start <= end <= length:
        raise ValueError(f"the anchor {start}..{end} is outside a text of {length} units")

    begin = max(0, start - CONTEXT_WIDTH)
    if begin > 0 and not is_space_unit(units.unit(begin - 1)):
        while begin < start and not is_space_unit(units.unit(begin)):
            begin += 1
        if begin < start:
            begin += 1

    finish = min(length, end + CONTEXT_WIDTH)
    if finish < length and not is_space_unit(units.unit(finish)):
        while finish > end and not is_space_unit(units.unit(finish - 1)):
            finish -= 1
        if finish > end:
            finish -= 1

    return units.slice(begin, start), units.slice(end, finish)


def refresh(anchor: dict[str, Any], text: str) -> None:
    """Set ``quote``, ``prefix`` and ``suffix`` of an anchor on words from the text ([ANC-2], [ANC-3])."""
    if "start" not in anchor:
        return
    start, end = anchor["start"], anchor["end"]
    units = Units(text)
    if not 0 <= start <= end <= len(units):
        raise ValueError(
            f"the anchor on element {anchor['element']!r} ({start}..{end}) is outside its text"
        )
    anchor["quote"] = units.slice(start, end)
    anchor["prefix"], anchor["suffix"] = context(text, start, end)


@dataclass
class AnchorChange:
    """What re-finding did to one thread: ``code`` is a diagnostic code of §13.3."""

    code: str
    thread: str


def refind(elements: list[dict[str, Any]], threads: list[dict[str, Any]], *,
           ids_trusted: bool = True) -> list[AnchorChange]:
    """Check every anchor against the text, and re-find it by its words when it no longer fits.

    Follows the steps of [ANC-4] in thread order, changing the threads in place. A thread is never
    removed: when its words cannot be found it loses its anchor and is reported as detached.
    """
    by_id: dict[str, dict[str, Any]] = {}
    for element in elements:
        by_id.setdefault(element["id"], element)
    units_of: dict[int, Units] = {}

    def units(element: dict[str, Any]) -> Units:
        key = id(element)
        if key not in units_of:
            units_of[key] = Units(element["text"])
        return units_of[key]

    changes: list[AnchorChange] = []
    for thread in threads:
        anchor = thread.get("anchor")
        if anchor is None:
            continue
        quote = anchor.get("quote")
        prefix = anchor.get("prefix", "")
        needle = prefix + (quote or "") + anchor.get("suffix", "")
        element = by_id.get(anchor["element"]) if ids_trusted else None

        if element is not None:
            if quote is None:
                continue
            text = units(element)
            start, end = anchor.get("start"), anchor.get("end")
            if start is not None and text.equals(start, end, quote):
                continue
            found = text.occurrences(needle, 2)
            if len(found) == 1:
                anchor["start"] = found[0] + utf16_length(prefix)
                anchor["end"] = anchor["start"] + utf16_length(quote)
                continue
            if start is not None:
                length = len(text)
                anchor["start"] = min(start, length)
                anchor["end"] = max(anchor["start"], min(end, length))
            changes.append(AnchorChange("anchor-words-changed", thread["id"]))
            continue

        if quote is not None:
            hits: list[tuple[dict[str, Any], int]] = []
            for candidate in elements:
                for at in units(candidate).occurrences(needle, 2 - len(hits)):
                    hits.append((candidate, at))
                if len(hits) > 1:
                    break
            if len(hits) == 1:
                candidate, at = hits[0]
                anchor["element"] = candidate["id"]
                anchor["start"] = at + utf16_length(prefix)
                anchor["end"] = anchor["start"] + utf16_length(quote)
                changes.append(AnchorChange("anchor-moved", thread["id"]))
                continue
        del thread["anchor"]
        changes.append(AnchorChange("anchor-detached", thread["id"]))
    return changes
