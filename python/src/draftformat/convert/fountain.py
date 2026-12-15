# SPDX-License-Identifier: Apache-2.0
"""Fountain import and export (docs/conversions.md).

Export writes exactly the rendition a canonical writer stores as ``script.fountain`` (§9), and
reports what Fountain cannot hold. Import reads Fountain (https://fountain.io/syntax/) with the
same parser a reader uses to rebuild a script from its rendition, and adds what a conversion
needs: notes become threads, boneyard is left out and counted, and the file can travel in
``origin/source.fountain``.
"""

from __future__ import annotations

import re
from typing import Any

from .. import fountain as rendition
from ..model import Document, Part
from ..text import to_utf16
from ._common import (
    MAX_INPUT,
    ConversionError,
    Exported,
    Imported,
    Losses,
    base36,
    check_limits,
    document_losses,
)

__all__ = ["export_fountain", "import_fountain"]

_NOTE = re.compile(r"\[\[(.*?)\]\]", re.S)
_BONEYARD = re.compile(r"/\*.*?\*/", re.S)
_KEY = re.compile(r"[A-Za-z][A-Za-z0-9 _-]*")
_ONE_LINE = {
    "scene": "scene headings",
    "transition": "transitions",
    "section": "sections",
    "synopsis": "synopses",
    "character": "cues",
}
_SPEECH_PARTS = ("dialogue", "parenthetical")


# Export


def _run_losses(runs: Any, losses: Losses) -> None:
    for run in runs or []:
        styles = run.get("styles", [])
        if "Strikeout" in styles:
            losses.add("style", "struck-out text written without the strikeout")
        if "AllCaps" in styles:
            losses.add("style", "all-caps styling not converted: the text is written as typed")
        if "HiddenText" in styles:
            losses.add("style", "hidden text written as visible text")
        if "highlight" in run:
            losses.add("highlight", "highlights not converted")


def export_fountain(document: Document) -> Exported:
    """The document as Fountain, and what Fountain cannot hold."""
    script = document.script
    losses = Losses()

    for line in script.get("titlePage", []):
        _run_losses(line.get("runs"), losses)
        key = line.get("key")
        if line.get("alignment") in ("left", "right"):
            losses.add("title-page", "title-page alignment not converted: Fountain places each value itself")
        if not line["text"] and key is None:
            losses.add("title-page", "blank title-page lines not converted")
        elif not (isinstance(key, str) and _KEY.fullmatch(key)):
            losses.add("title-page", "title-page lines with no Fountain key written as part of the value above them")

    types = {element["id"]: element["type"] for element in script["elements"]}
    for element in script["elements"]:
        kind, text = element["type"], element["text"]
        if kind in ("shot", "general"):
            losses.add("type", f"{kind} elements written as action")
        elif kind == "actbreak":
            losses.add("type", "act breaks written as centred text")
        if kind in _ONE_LINE and "\n" in text:
            losses.add("line-break", f"line breaks in {_ONE_LINE[kind]} written as spaces")
        if "[[" in text or "]]" in text:
            losses.add("markup", "text holding [[ or ]], which Fountain reads as a note")
        _run_losses(element.get("runs"), losses)

    for thread in (document.notes or {}).get("threads", []):
        anchor = thread.get("anchor")
        if anchor is not None and anchor.get("element") in types:
            if "start" in anchor:
                losses.add("note", "the words notes are on not converted: each note stands before its paragraph")
            elif types[anchor["element"]] in _SPEECH_PARTS:
                losses.add("note", "notes on a line of a speech placed before the whole speech")
        messages = thread.get("messages", [])
        if len(messages) > 1:
            losses.add("note", "replies written as lines of one note")
        if thread.get("status"):
            losses.add("note", "note status (open or resolved) not converted")
        if "label" in thread:
            losses.add("note", "note labels not converted")
        for message in messages:
            if isinstance(message.get("by"), str) and message["by"]:
                losses.add("note", "note authors written into the note text")
            if "role" in message:
                losses.add("note", "note authors' roles not converted")
            if "colour" in message:
                losses.add("note", "note colours not converted")
            if "at" in message:
                losses.add("note", "note times not converted")
            if "]]" in message.get("text", ""):
                losses.add("markup", "]] in a note written as ] ]")

    document_losses(document, losses)
    data = rendition.render(script, document.notes).encode("utf-8")
    return Exported(data, losses.result())


# Import


def _sentinel_base(source: str) -> int:
    """The first of a range of private-use characters the text does not use, to stand for notes."""
    for base in (0xF0000, 0x100000):
        if not any(base <= ord(c) < base + 0xFFFE for c in source):
            return base
    raise ConversionError("the file uses every private-use character a note could stand for")


def _note_text(body: str) -> str:
    lines = [line.strip() for line in body.strip().split("\n")]
    return "\n".join(lines)


def _delete(holder: dict[str, Any], ranges: list[tuple[int, int]]) -> None:
    """Delete code-point ranges from ``holder["text"]``, moving its runs with the text."""
    if not ranges:
        return
    text = holder["text"]
    ranges = sorted(set(ranges))
    units = [(to_utf16(text, a), to_utf16(text, b)) for a, b in ranges]

    def moved(offset: int) -> int:
        return offset - sum(max(0, min(b, offset) - a) for a, b in units)

    kept, at = [], 0
    for a, b in ranges:
        kept.append(text[at:a])
        at = max(at, b)
    kept.append(text[at:])
    holder["text"] = "".join(kept)
    runs = []
    for run in holder.get("runs") or []:
        start, end = moved(run["start"]), moved(run["end"])
        if start < end:
            runs.append({**run, "start": start, "end": end})
    if runs:
        holder["runs"] = runs
    else:
        holder.pop("runs", None)


def _take_notes(holder: dict[str, Any], is_note: Any) -> tuple[list[int], bool]:
    """Remove the note characters from a line or element; return the notes, and whether the text
    held nothing else."""
    text = holder["text"]
    found = [i for i, c in enumerate(text) if is_note(c)]
    if not found:
        return [], False
    only_notes = all(is_note(c) or c.isspace() for c in text)
    ranges: list[tuple[int, int]] = []
    start = 0
    for line in text.split("\n"):
        end = start + len(line)
        if line.strip() and all(is_note(c) or c in " \t" for c in line):
            # A line holding only notes goes, with one of its line breaks.
            if end < len(text):
                ranges.append((start, end + 1))
            elif start > 0:
                ranges.append((start - 1, end))
            else:
                ranges.append((start, end))
        else:
            for p in range(start, end):
                if not is_note(text[p]):
                    continue
                ranges.append((p, p + 1))
                after = p + 1
                while after < end and is_note(text[after]):
                    after += 1
                if p > start and text[p - 1] == " " and (after == end or text[after] == " "):
                    ranges.append((p - 1, p))
                elif p == start and after < end and text[after] == " ":
                    ranges.append((after, after + 1))
        start = end + 1
    _delete(holder, ranges)
    return [ord(text[p]) for p in found], only_notes


def import_fountain(data: bytes, *, origin: bool = True) -> Imported:
    """A document from a Fountain file, and what the conversion left out.

    ``origin`` keeps the file, byte for byte, as ``origin/source.fountain`` (§10).
    """
    if len(data) > MAX_INPUT:
        raise ConversionError(f"the file is larger than {MAX_INPUT // (1024 * 1024)} MiB")
    try:
        source = data.decode("utf-8")
    except UnicodeDecodeError as error:
        raise ConversionError(f"the file is not UTF-8 (byte {error.start})") from None
    if source.startswith("﻿"):
        source = source[1:]
    source = source.replace("\r\n", "\n").replace("\r", "\n")
    losses = Losses()

    boneyard = len(_BONEYARD.findall(source))
    losses.add("boneyard", "boneyard passages (/* … */) left out", boneyard)
    source = _BONEYARD.sub("", source)

    base = _sentinel_base(source)
    note_texts: list[str] = []

    def stand_in(match: re.Match[str]) -> str:
        if len(note_texts) >= 0xFFFE:
            raise ConversionError("the file has more notes than a conversion can hold")
        note_texts.append(_note_text(match.group(1)))
        return chr(base + len(note_texts) - 1)

    source = _NOTE.sub(stand_in, source)

    def is_note(c: str) -> bool:
        return base <= ord(c) < base + len(note_texts)

    # A note alone on its lines, after a blank line, is on the next paragraph: split the text
    # there, and parse each piece with what comes before it ending a paragraph.
    chunks: list[list[str]] = [[]]
    waiting: dict[int, list[int]] = {}
    previous_blank = True
    for line in source.split("\n"):
        notes_only = line.strip() and all(is_note(c) or c in " \t" for c in line)
        if notes_only and previous_blank:
            if any(l.strip() for l in chunks[-1]):
                chunks.append([])
            waiting.setdefault(len(chunks) - 1, []).extend(ord(c) - base for c in line if is_note(c))
            continue
        chunks[-1].append(line)
        previous_blank = not line.strip() and line != "  "

    title_page: list[dict[str, Any]] = []
    pieces: list[list[dict[str, Any]]] = []
    for index, lines in enumerate(chunks):
        parsed = rendition.parse("\n".join(lines) if index == 0 else "\n" + "\n".join(lines))
        if index == 0:
            title_page = parsed["titlePage"]
        pieces.append(parsed["elements"])

    on: dict[int, int] = {}  # note -> index of the element it is on
    detached: list[int] = []
    for line in title_page:
        notes, _ = _take_notes(line, is_note)
        detached.extend(n - base for n in notes)
        losses.add("note", "notes on the title page imported detached", len(notes))

    elements: list[dict[str, Any]] = []
    carried: list[int] = []
    for index, piece in enumerate(pieces):
        carried.extend(waiting.get(index, []))
        for element in piece:
            notes, only_notes = _take_notes(element, is_note)
            notes = [n - base for n in notes]
            if only_notes and not element["text"]:
                if elements:
                    on.update((n, len(elements) - 1) for n in notes)
                else:
                    carried.extend(notes)
                losses.add("note", "notes inside a paragraph kept on the paragraph, not on words", len(notes))
                continue
            losses.add("note", "notes inside a paragraph kept on the paragraph, not on words", len(notes))
            on.update((n, len(elements)) for n in notes)
            on.update((n, len(elements)) for n in carried)
            carried = []
            elements.append(element)
    detached.extend(carried)

    for number, element in enumerate(elements, start=1):
        element["id"] = base36(number)
    script = {"titlePage": title_page, "elements": elements, "nextId": base36(len(elements) + 1)}
    check_limits(script, "the file")

    notes_value = None
    if note_texts:
        threads = []
        for n, text in enumerate(note_texts):
            thread: dict[str, Any] = {"id": base36(2 * n + 1)}
            if n in on:
                thread["anchor"] = {"element": elements[on[n]]["id"]}
            thread["messages"] = [{"id": base36(2 * n + 2), "text": text}]
            threads.append(thread)
        notes_value = {"threads": threads, "nextId": base36(2 * len(note_texts) + 1)}

    title = next(
        (line["text"] for line in title_page if str(line.get("key", "")).lower() == "title" and line["text"]),
        None,
    )
    parts = [Part("origin/source.fountain", data)] if origin else []
    return Imported(Document(script=script, notes=notes_value, title=title, parts=parts), losses.result())
