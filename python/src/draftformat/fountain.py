# SPDX-License-Identifier: Apache-2.0
"""The Fountain rendition (§9): writing ``script.fountain``, and reading one back for recovery.

``render`` writes the script and its notes as Fountain (https://fountain.io/syntax/), faithful to
``script.json`` within what Fountain can express ([FTN-1]): text, element types Fountain has,
scene numbers, dual dialogue, section depth, and bold, italic and underline. Ids, highlights,
other styles, production data and the exact words a note is on have no Fountain spelling.

``parse`` reads Fountain into a ``script.json`` value with new ids, for a reader that rebuilds a
damaged script from its rendition ([FTN-3]). Notes and boneyard in the text are left out: a
document's notes come from ``notes.json``.
"""

from __future__ import annotations

import re
from typing import Any

from .text import Units, utf16_length

__all__ = ["render", "parse"]

_EMPHASIS = (("Bold", "**"), ("Italic", "*"), ("Underline", "_"))
_EMPHASIS_STYLES = tuple(style for style, _ in _EMPHASIS)
_MARK = dict(_EMPHASIS)
_SCENE = re.compile(r"(?i)(INT|EXT|EST|INT\.?/EXT|I/E)[. ]")
_TITLE_KEY = re.compile(r"([A-Za-z][A-Za-z0-9 _-]*):(.*)")
_SCENE_NUMBER = re.compile(r"\s*#([^#\s]+)#\s*$")
_SPECIAL_START = ("!", "@", "#", "~", "=", ">", ".", "[[", "/*")


# Writing


def _escape(text: str) -> str:
    return text.replace("*", "\\*").replace("_", "\\_")


def _inline(text: str, runs: list[dict[str, Any]] | None) -> str:
    """``text`` with Fountain emphasis for the bold, italic and underline in ``runs``."""
    if not runs:
        return _escape(text)
    units = Units(text)
    spans = [
        (run["start"], run["end"], frozenset(s for s in run["styles"] if s in _EMPHASIS_STYLES))
        for run in runs
    ]
    bounds = sorted({0, len(units)} | {b for start, end, _ in spans for b in (start, end)})
    out: list[str] = []
    open_styles: list[str] = []
    for a, b in zip(bounds, bounds[1:]):
        styles: frozenset[str] = frozenset()
        for start, end, run_styles in spans:
            if start <= a and b <= end:
                styles = run_styles
                break
        while open_styles and not set(open_styles) <= styles:
            out.append(_MARK[open_styles.pop()])
        for style in _EMPHASIS_STYLES:
            if style in styles and style not in open_styles:
                open_styles.append(style)
                out.append(_MARK[style])
        out.append(_escape(units.slice(a, b)))
    while open_styles:
        out.append(_MARK[open_styles.pop()])
    return "".join(out)


def _is_upper(line: str) -> bool:
    return any(c.isalpha() for c in line) and line == line.upper()


def _action(text: str, runs: Any) -> str:
    body = _inline(text, runs)
    first = body.split("\n", 1)[0].strip()
    if (
        not first
        or first.startswith(_SPECIAL_START)
        or _SCENE.match(first)
        or _is_upper(first)
        or re.fullmatch(r"={3,}", first)
    ):
        body = "!" + body
    return body


def _render_element(element: dict[str, Any]) -> str:
    kind = element["type"]
    text = element["text"]
    runs = element.get("runs")
    if kind == "scene":
        body = _inline(text, runs)
        if not _SCENE.match(body) or "\n" in body:
            body = "." + body.replace("\n", " ")
        if isinstance(element.get("sceneNumber"), str) and element["sceneNumber"]:
            body += f" #{element['sceneNumber']}#"
        return body
    if kind == "transition":
        body = _inline(text, runs)
        if _is_upper(body) and body.endswith("TO:") and "\n" not in body:
            return body
        return "> " + body.replace("\n", " ")
    if kind in ("centered", "actbreak"):
        return "\n".join(f"> {line} <" for line in _inline(text, runs).split("\n"))
    if kind == "lyrics":
        return "\n".join("~" + line for line in _inline(text, runs).split("\n"))
    if kind == "section":
        depth = element.get("depth", 1)
        depth = depth if type(depth) is int and 1 <= depth <= 10 else 1
        return "#" * depth + " " + _inline(text, runs).replace("\n", " ")
    if kind == "synopsis":
        return "= " + _inline(text, runs).replace("\n", " ")
    if kind == "pagebreak":
        return "==="
    return _action(text, runs)


def _render_speech(group: list[dict[str, Any]]) -> str:
    cue = group[0]
    name = _inline(cue["text"], cue.get("runs")).replace("\n", " ")
    plain = re.sub(r"\(.*?\)", "", name)
    if not _is_upper(plain) or name.startswith(_SPECIAL_START) or _SCENE.match(name):
        name = "@" + name
    if cue.get("dual") is True:
        name += " ^"
    lines = [name]
    for element in group[1:]:
        body = _inline(element["text"], element.get("runs"))
        for line in body.split("\n"):
            lines.append(line if line.strip() else "  ")
    return "\n".join(lines)


def _note(thread: dict[str, Any]) -> str:
    parts = []
    for message in thread.get("messages", []):
        by = message.get("by")
        text = message.get("text", "")
        parts.append(f"{by}: {text}" if isinstance(by, str) and by else text)
    body = "\n".join(parts).replace("]]", "] ]")
    body = re.sub(r"\n[ \t]*(?=\n)", "\n  ", body)
    return f"[[{body}]]"


def _title_page(lines: list[dict[str, Any]]) -> str:
    out: list[str] = []
    for line in lines:
        text = _inline(line["text"], line.get("runs"))
        key = line.get("key")
        if not text and key is None:
            continue
        values = text.split("\n")
        if isinstance(key, str) and re.fullmatch(r"[A-Za-z][A-Za-z0-9 _-]*", key):
            if len(values) == 1:
                out.append(f"{key}: {values[0]}".rstrip())
                continue
            out.append(f"{key}:")
        elif not out:
            out.append("Notes:")
        out.extend("   " + value for value in values)
    return "\n".join(out)


def render(script: dict[str, Any], notes: dict[str, Any] | None = None) -> str:
    """The Fountain rendition of a script and its notes."""
    blocks: list[str] = []
    title = _title_page(script.get("titlePage", []))
    if title:
        blocks.append(title)
    elements = script.get("elements", [])
    ids = {element["id"] for element in elements}
    on_element: dict[str, list[dict[str, Any]]] = {}
    unplaced: list[dict[str, Any]] = []
    for thread in (notes or {}).get("threads", []):
        anchor = thread.get("anchor")
        if anchor is not None and anchor.get("element") in ids:
            on_element.setdefault(anchor["element"], []).append(thread)
        else:
            unplaced.append(thread)

    i = 0
    while i < len(elements):
        j = i + 1
        if elements[i]["type"] == "character":
            while j < len(elements) and elements[j]["type"] in ("parenthetical", "dialogue"):
                j += 1
        group = elements[i:j]
        for element in group:
            blocks.extend(_note(t) for t in on_element.get(element["id"], []))
        blocks.append(_render_speech(group) if group[0]["type"] == "character" else _render_element(group[0]))
        i = j
    blocks.extend(_note(t) for t in unplaced)
    return "\n\n".join(blocks) + ("\n" if blocks else "")


# Reading


def _parse_inline(source: str) -> tuple[str, list[dict[str, Any]]]:
    """Plain text and style runs from Fountain emphasis."""
    tokens: list[tuple[str, Any]] = []
    i = 0
    plain: list[str] = []
    while i < len(source):
        c = source[i]
        if c == "\\" and source[i + 1 : i + 2] in ("*", "_"):
            plain.append(source[i + 1])
            i += 2
        elif c == "*":
            n = 1
            while n < 3 and source[i + n : i + n + 1] == "*":
                n += 1
            if plain:
                tokens.append(("text", "".join(plain)))
                plain = []
            tokens.append(("mark", {3: ("Bold", "Italic"), 2: ("Bold",), 1: ("Italic",)}[n]))
            i += n
        elif c == "_":
            if plain:
                tokens.append(("text", "".join(plain)))
                plain = []
            tokens.append(("mark", ("Underline",)))
            i += 1
        else:
            plain.append(c)
            i += 1
    if plain:
        tokens.append(("text", "".join(plain)))

    # A style whose markers do not pair is literal at its last marker.
    literal: set[tuple[int, str]] = set()
    for style in _EMPHASIS_STYLES:
        marks = [n for n, (kind, value) in enumerate(tokens) if kind == "mark" and style in value]
        if len(marks) % 2:
            literal.add((marks[-1], style))

    text: list[str] = []
    length = 0
    active: set[str] = set()
    spans: list[tuple[int, int, frozenset[str]]] = []
    for n, (kind, value) in enumerate(tokens):
        if kind == "mark":
            chunk = ""
            for style in value:
                if (n, style) in literal:
                    chunk += _MARK[style]
                else:
                    active ^= {style}
            if not chunk:
                continue
            value = chunk
        size = utf16_length(value)
        if active and size:
            spans.append((length, length + size, frozenset(active)))
        text.append(value)
        length += size

    runs: list[dict[str, Any]] = []
    for start, end, styles in spans:
        ordered = [s for s in _EMPHASIS_STYLES if s in styles]
        if runs and runs[-1]["end"] == start and runs[-1]["styles"] == ordered:
            runs[-1]["end"] = end
        else:
            runs.append({"start": start, "end": end, "styles": ordered})
    return "".join(text), runs


def _base36(n: int) -> str:
    digits = "0123456789abcdefghijklmnopqrstuvwxyz"
    out = ""
    while True:
        n, r = divmod(n, 36)
        out = digits[r] + out
        if n == 0:
            return out


def _is_cue(line: str) -> bool:
    plain = re.sub(r"\(.*?\)", "", line).rstrip(" ^")
    return _is_upper(plain) and not line.endswith("TO:")


def parse(source: str) -> dict[str, Any]:
    """A ``script.json`` value from Fountain text, with new ids counted from ``1``."""
    source = source.lstrip("﻿").replace("\r\n", "\n").replace("\r", "\n")
    source = re.sub(r"/\*.*?\*/", "", source, flags=re.S)
    source = re.sub(r"\[\[.*?\]\]", "", source, flags=re.S)
    lines = source.split("\n")

    title_page: list[dict[str, Any]] = []
    i = 0
    if lines and _TITLE_KEY.fullmatch(lines[0]):
        pending: str | None = None
        while i < len(lines) and lines[i].strip():
            line = lines[i]
            match = _TITLE_KEY.fullmatch(line)
            if match and not line[:1].isspace():
                if pending is not None:
                    title_page.append({"key": pending, "text": ""})
                value = match.group(2).strip()
                if value:
                    text, runs = _parse_inline(value)
                    title_page.append({"key": match.group(1), "text": text, **({"runs": runs} if runs else {})})
                    pending = None
                else:
                    pending = match.group(1)
            else:
                text, runs = _parse_inline(line.strip())
                entry: dict[str, Any] = {"text": text}
                if pending is not None:
                    entry = {"key": pending, "text": text}
                    pending = None
                if runs:
                    entry["runs"] = runs
                title_page.append(entry)
            i += 1
        if pending is not None:
            title_page.append({"key": pending, "text": ""})

    elements: list[dict[str, Any]] = []

    def add(kind: str, source_text: str, **extra: Any) -> None:
        text, runs = _parse_inline(source_text)
        element: dict[str, Any] = {"id": _base36(len(elements) + 1), "type": kind, "text": text}
        if runs:
            element["runs"] = runs
        element.update(extra)
        elements.append(element)

    def block(start: int) -> tuple[list[str], int]:
        end = start
        while end < len(lines) and lines[end].strip():
            end += 1
        return lines[start:end], end

    previous_blank = True
    while i < len(lines):
        line = lines[i]
        stripped = line.strip()
        if not stripped:
            previous_blank = True
            i += 1
            continue
        following = lines[i + 1] if i + 1 < len(lines) else ""
        if re.fullmatch(r"={3,}", stripped):
            add("pagebreak", "")
            i += 1
        elif stripped.startswith("#"):
            depth = len(stripped) - len(stripped.lstrip("#"))
            add("section", stripped[depth:].strip(), depth=min(depth, 10))
            i += 1
        elif stripped.startswith("="):
            add("synopsis", stripped[1:].strip())
            i += 1
        elif stripped.startswith("~"):
            found, i = block(i)
            add("lyrics", "\n".join(l.strip()[1:] if l.strip().startswith("~") else l for l in found))
        elif stripped.startswith("!"):
            found, i = block(i)
            found[0] = found[0].lstrip()[1:]
            add("action", "\n".join(found))
        elif stripped.startswith(".") and stripped[1:2].isalnum():
            number = _SCENE_NUMBER.search(stripped)
            heading = stripped[1 : number.start()] if number else stripped[1:]
            add("scene", heading.strip(), **({"sceneNumber": number.group(1)} if number else {}))
            i += 1
        elif previous_blank and _SCENE.match(stripped) and not following.strip():
            number = _SCENE_NUMBER.search(stripped)
            heading = stripped[: number.start()] if number else stripped
            add("scene", heading.strip(), **({"sceneNumber": number.group(1)} if number else {}))
            i += 1
        elif stripped.startswith(">") and stripped.endswith("<"):
            found, i = block(i)
            texts = [l.strip()[1:-1].strip() if l.strip().startswith(">") and l.strip().endswith("<") else l.strip()
                     for l in found]
            add("centered", "\n".join(texts))
        elif stripped.startswith(">"):
            add("transition", stripped[1:].strip())
            i += 1
        elif previous_blank and _is_upper(stripped) and stripped.endswith("TO:") and not following.strip():
            add("transition", stripped)
            i += 1
        elif previous_blank and following.strip() and (stripped.startswith("@") or _is_cue(stripped)):
            name = stripped[1:] if stripped.startswith("@") else stripped
            dual = name.endswith("^")
            add("character", name.rstrip("^").rstrip(), **({"dual": True} if dual else {}))
            i += 1
            speech: list[str] = []
            while i < len(lines) and (lines[i].strip() or lines[i] == "  "):
                part = lines[i].strip()
                if part.startswith("(") and part.endswith(")"):
                    if speech:
                        add("dialogue", "\n".join(speech))
                        speech = []
                    add("parenthetical", part)
                else:
                    speech.append(part)
                i += 1
            if speech:
                add("dialogue", "\n".join(speech))
        else:
            found, i = block(i)
            add("action", "\n".join(found))
        previous_blank = False

    return {"titlePage": title_page, "elements": elements, "nextId": _base36(len(elements) + 1)}
