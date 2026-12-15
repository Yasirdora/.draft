# SPDX-License-Identifier: Apache-2.0
"""What the converters share: the loss report, the limits, and building style runs."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Iterable

from ..model import Document
from ..text import utf16_length

__all__ = [
    "Loss",
    "Losses",
    "Imported",
    "Exported",
    "ConversionError",
    "MAX_INPUT",
    "STYLES",
    "base36",
    "check_limits",
    "runs_from_segments",
    "document_losses",
]

MAX_INPUT = 64 * 1024 * 1024
"""The largest file an import reads: it must fit in ``origin/`` (§4.5)."""

MAX_ELEMENTS = 100_000
MAX_UNITS = 1_000_000
MAX_TITLE_LINES = 100

STYLES = ("Bold", "Italic", "Underline", "Strikeout", "AllCaps", "HiddenText")
"""The styles of §7.4, in their canonical order."""


class ConversionError(ValueError):
    """The input cannot be converted: it is not the format it claims, or it is over the limits."""


@dataclass(frozen=True)
class Loss:
    """Something a conversion left out ([CONF-1], [REC-5]).

    ``code`` names the kind of loss (docs/conversions.md lists them), ``what`` says it in words,
    and ``count`` is how many times it happened.
    """

    code: str
    what: str
    count: int = 1

    def __str__(self) -> str:
        return self.what if self.count == 1 else f"{self.what} (×{self.count})"


class Losses:
    """Collects losses, counting repeats of the same loss."""

    def __init__(self) -> None:
        self._counts: dict[tuple[str, str], int] = {}

    def add(self, code: str, what: str, count: int = 1) -> None:
        if count > 0:
            key = (code, what)
            self._counts[key] = self._counts.get(key, 0) + count

    def result(self) -> list[Loss]:
        return [Loss(code, what, count) for (code, what), count in self._counts.items()]


@dataclass
class Imported:
    """A document converted from another format, and what the conversion left out."""

    document: Document
    losses: list[Loss]


@dataclass
class Exported:
    """The bytes of a document in another format, and what that format could not hold."""

    data: bytes
    losses: list[Loss]


def base36(n: int) -> str:
    """``n`` as a lowercase base-36 numeral, the ids a counter mints (§12.2)."""
    digits = "0123456789abcdefghijklmnopqrstuvwxyz"
    out = ""
    while True:
        n, r = divmod(n, 36)
        out = digits[r] + out
        if n == 0:
            return out


def check_limits(script: dict[str, Any], source: str) -> None:
    """Refuse a converted script that a writer could not write ([LIM-3])."""
    if len(script["elements"]) > MAX_ELEMENTS:
        raise ConversionError(f"{source} has more than {MAX_ELEMENTS:,} paragraphs (§4.5)")
    if len(script["titlePage"]) > MAX_TITLE_LINES:
        raise ConversionError(f"{source} has more than {MAX_TITLE_LINES} title-page lines (§4.5)")
    for element in script["elements"]:
        if utf16_length(element["text"]) > MAX_UNITS:
            raise ConversionError(f"{source} has a paragraph longer than {MAX_UNITS:,} UTF-16 units (§4.5)")


def runs_from_segments(segments: Iterable[tuple[str, Iterable[str], str | None]]) -> tuple[str, list[dict[str, Any]]]:
    """Text and canonical style runs from consecutive pieces of text, each with its styles and
    highlight."""
    text: list[str] = []
    runs: list[dict[str, Any]] = []
    at = 0
    for piece, styles, highlight in segments:
        size = utf16_length(piece)
        if not size:
            continue
        text.append(piece)
        ordered = [style for style in STYLES if style in set(styles)]
        if ordered or highlight:
            if runs and runs[-1]["end"] == at and runs[-1]["styles"] == ordered \
                    and runs[-1].get("highlight") == highlight:
                runs[-1]["end"] = at + size
            else:
                run: dict[str, Any] = {"start": at, "end": at + size, "styles": ordered}
                if highlight:
                    run["highlight"] = highlight
                runs.append(run)
        at += size
    return "".join(text), runs


_KNOWN = {
    "manifest": set(),
    "script": {"titlePage", "elements", "nextId"},
    "line": {"text", "key", "alignment", "runs"},
    "element": {"id", "type", "text", "runs", "dual", "sceneNumber", "depth"},
    "run": {"start", "end", "styles", "highlight", "revisionID", "tagNumbers"},
    "notes": {"threads", "nextId"},
    "thread": {"id", "anchor", "label", "messages", "status"},
    "anchor": {"element", "start", "end", "quote", "prefix", "suffix"},
    "message": {"id", "text", "by", "role", "colour", "at", "source"},
    "status": {"state", "by", "at"},
}


def _members(value: Any, kind: str, losses: Losses) -> None:
    if not isinstance(value, dict):
        return
    for name in value:
        if name == "ext":
            losses.add("extension", "application data (ext members) not converted")
        elif name not in _KNOWN[kind]:
            losses.add("extension", "members this version of the specification does not define not converted")


def document_losses(document: Document, losses: Losses) -> None:
    """The losses every export shares: the parts and manifest members neither format can hold."""
    if document.revisions is not None:
        losses.add("production", "revision sets (revisions.json) not converted")
    if document.production is not None:
        losses.add("production", "production state, locks, omissions and tags (production.json) not converted")
    for part in document.parts:
        if part.path.startswith("history/") and not part.damaged:
            losses.add("production", "snapshots of the script (history/) not converted")
        elif part.path.startswith("origin/") and not part.damaged:
            losses.add("part", "original files the document was converted from (origin/) not converted")
        elif part.path.startswith("ext/") and not part.damaged:
            losses.add("part", "application data (ext/) not converted")
        else:
            losses.add("part", "other parts the document carries not converted")
    if document.page_words == "de":
        losses.add("document", "German page words (MEHR, FORTS., ENTFÄLLT) not converted")
    _members(document.manifest_extra, "manifest", losses)
    script = document.script
    _members(script, "script", losses)
    for kind, items in (("line", script.get("titlePage", [])), ("element", script.get("elements", []))):
        for item in items:
            _members(item, kind, losses)
            for run in item.get("runs") or []:
                _members(run, "run", losses)
    notes = document.notes or {}
    _members(notes, "notes", losses)
    for thread in notes.get("threads", []):
        _members(thread, "thread", losses)
        _members(thread.get("anchor"), "anchor", losses)
        for message in thread.get("messages", []):
            _members(message, "message", losses)
        for status in thread.get("status") or []:
            _members(status, "status", losses)
    for item in script.get("titlePage", []) + script.get("elements", []):
        for run in item.get("runs") or []:
            if "revisionID" in run:
                losses.add("revision-mark", "revision marks on text not converted")
            if run.get("tagNumbers"):
                losses.add("tag", "breakdown tags on text not converted")
