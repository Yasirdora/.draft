# SPDX-License-Identifier: Apache-2.0
"""Final Draft (``.fdx``) import and export (docs/conversions.md).

FDX has no published specification. This module reads and writes the part of its structure that
is widely known: the ``FinalDraft`` root, its ``Content`` and ``TitlePage``, ``Paragraph``
elements with a ``Type``, ``Text`` runs with a ``Style``, ``DualDialogue`` and ``ScriptNote``.
Everything else in a file it reports by name instead of interpreting. It was written from public
knowledge of the format and the specification alone.
"""

from __future__ import annotations

import re
from typing import Any
from xml.etree.ElementTree import Element, TreeBuilder
from xml.parsers import expat

from .. import anchors
from ..model import Document, Part
from ..text import Units, utf16_length
from ._common import (
    MAX_INPUT,
    ConversionError,
    Exported,
    Imported,
    Losses,
    base36,
    check_limits,
    document_losses,
    runs_from_segments,
)

__all__ = ["export_fdx", "import_fdx"]

MAX_DEPTH = 64
"""The deepest nesting of XML elements an import accepts."""

# Paragraph types (Appendix C), and back.
_TYPE_OUT = {
    "scene": "Scene Heading",
    "action": "Action",
    "character": "Character",
    "dialogue": "Dialogue",
    "parenthetical": "Parenthetical",
    "transition": "Transition",
    "shot": "Shot",
    "general": "General",
    "centered": "General",
    "lyrics": "General",
    "actbreak": "New Act",
    "synopsis": "Summary",
}
_TYPE_IN = {
    "scene heading": "scene",
    "action": "action",
    "character": "character",
    "dialogue": "dialogue",
    "parenthetical": "parenthetical",
    "transition": "transition",
    "shot": "shot",
    "general": "general",
    "new act": "actbreak",
    "summary": "synopsis",
}
_OUTLINE = re.compile(r"(?i)outline\s+([1-9][0-9]*)(?:\s*\(.*\))?")
_STYLE_IN = {
    "bold": "Bold",
    "italic": "Italic",
    "underline": "Underline",
    "strikeout": "Strikeout",
    "strikethrough": "Strikeout",
    "allcaps": "AllCaps",
}
_STYLE_OUT = ("Bold", "Italic", "Underline", "Strikeout", "AllCaps")
_YELLOW = "#FFFFFFFF0000"
_ALIGN_OUT = {None: "Center", "center": "Center", "left": "Left", "right": "Right"}
_LAYOUT = {"FirstIndent", "LeftIndent", "RightIndent", "SpaceBefore", "Spacing", "Leading"}
_PRODUCTION = {
    "Revisions", "LockedPages", "SceneNumberOptions", "MoresAndContinueds", "TagData",
    "TagCategories", "Tags", "Cast", "CastList", "Actors", "Locations", "OmittedScene",
}
_TITLE_PAGE: dict[str, Any] = {}
"""Stands for the title page as the place of a note: it is imported detached."""
_NOTE_LOSSES = {"Color": "note colours", "DateTime": "note times", "Name": "note names"}
_SPEECH = ("parenthetical", "dialogue")
# Characters XML 1.0 cannot hold, even as references.
_NOT_XML = re.compile("[\x00-\x08\x0b\x0c\x0e-\x1f￾￿\ud800-\udfff]")


# Reading XML


def _parse_xml(data: bytes) -> Element:
    """The root of an XML document, refusing document types, entities and deep nesting."""
    builder = TreeBuilder()
    parser = expat.ParserCreate()
    depth = 0

    def refuse(*_: Any) -> None:
        raise ConversionError("the file declares a document type or an entity, which FDX does not use")

    def start(name: str, attributes: dict[str, str]) -> None:
        nonlocal depth
        depth += 1
        if depth > MAX_DEPTH:
            raise ConversionError(f"the XML is nested more than {MAX_DEPTH} deep")
        builder.start(name, attributes)

    def end(name: str) -> None:
        nonlocal depth
        depth -= 1
        builder.end(name)

    parser.StartDoctypeDeclHandler = refuse
    parser.EntityDeclHandler = refuse
    parser.UnparsedEntityDeclHandler = refuse
    parser.ExternalEntityRefHandler = refuse
    parser.SetParamEntityParsing(expat.XML_PARAM_ENTITY_PARSING_NEVER)
    parser.buffer_text = True
    parser.StartElementHandler = start
    parser.EndElementHandler = end
    parser.CharacterDataHandler = builder.data
    try:
        parser.Parse(data, True)
    except expat.ExpatError as error:
        raise ConversionError(f"the file is not well-formed XML: {error}") from None
    return builder.close()


def _channels(colour: str) -> tuple[float, ...] | None:
    """An FDX colour, ``#RRGGBB`` or ``#RRRRGGGGBBBB``, as three fractions."""
    match = re.fullmatch(r"#([0-9A-Fa-f]{6}|[0-9A-Fa-f]{12})", colour.strip())
    if not match:
        return None
    digits = match.group(1)
    width = len(digits) // 3
    top = 16**width - 1
    return tuple(int(digits[i * width : (i + 1) * width], 16) / top for i in range(3))


def _clean(text: str) -> str:
    return text.replace("\r\n", "\n").replace("\r", "\n")


class _Importer:
    def __init__(self) -> None:
        self.losses = Losses()
        self.elements: list[dict[str, Any]] = []
        self.threads: list[tuple[dict[str, Any] | None, Element]] = []
        # Where each paragraph's text begins in the text of the whole script, in UTF-16 units,
        # one unit between paragraphs: what a top-level ScriptNote's Range counts.
        self.spans: list[tuple[int, int, dict[str, Any]]] = []
        self.position = 0

    # Text runs

    def text_of(self, holder: Element) -> tuple[str, list[dict[str, Any]]]:
        segments = []
        for child in holder:
            if child.tag != "Text":
                continue
            segments.append((_clean(child.text or ""), *self.style_of(child)))
        return runs_from_segments(segments)

    def style_of(self, text: Element) -> tuple[list[str], str | None]:
        styles: list[str] = []
        for token in (text.get("Style") or "").split("+"):
            token = token.strip()
            if not token:
                continue
            style = _STYLE_IN.get(token.lower())
            if style is None:
                self.losses.add("style", f"the text style {token!r} not converted")
            elif style not in styles:
                styles.append(style)
        highlight = None
        for name, value in text.attrib.items():
            if name == "Style":
                continue
            if name == "Background":
                channels = _channels(value)
                if channels == (1.0, 1.0, 0.0):
                    highlight = "yellow"
                elif channels != (1.0, 1.0, 1.0):
                    self.losses.add("highlight", "background colours other than yellow not converted")
            elif name == "Color":
                if _channels(value) != (0.0, 0.0, 0.0):
                    self.losses.add("style", "text colours not converted")
            elif name == "Font":
                if not value.strip().lower().startswith("courier"):
                    self.losses.add("style", "fonts other than Courier not converted")
            elif name == "Size":
                if value.strip() != "12":
                    self.losses.add("style", "text sizes other than 12 not converted")
            elif name == "AdornmentStyle":
                if value.strip() not in ("", "0"):
                    self.losses.add("style", "text adornments not converted")
            elif name == "RevisionID":
                if value.strip() not in ("", "0"):
                    self.losses.add("revision-mark", "revision marks on text not converted")
            elif name == "TagNumber":
                if value.strip() not in ("", "0"):
                    self.losses.add("tag", "breakdown tags on text not converted")
            else:
                self.losses.add("fdx-content", f"the Text attribute {name} not converted")
        return styles, highlight

    # Paragraphs

    def paragraph(self, paragraph: Element) -> None:
        if paragraph.find("DualDialogue") is not None:
            for child in paragraph:
                if child.tag == "DualDialogue":
                    self.dual(child)
                elif child.tag == "ScriptNote":
                    self.threads.append((None, child))
                elif child.tag != "Text":
                    self.other_child(child)
            return
        self.element(paragraph)

    def dual(self, group: Element) -> None:
        cues = 0
        for child in group:
            if child.tag != "Paragraph":
                self.other_child(child)
                continue
            element = self.element(child)
            if element is not None and element["type"] == "character":
                cues += 1
                if cues == 2:
                    element["dual"] = True
                elif cues > 2:
                    self.losses.add("dual", "a third speaker in dual dialogue imported as an ordinary speech")

    def other_child(self, child: Element) -> None:
        if child.tag in _PRODUCTION:
            self.losses.add("fdx-production", f"Final Draft {child.tag} (production data) not converted")
        elif child.tag in ("SceneProperties", "DynamicLabel", "Alts", "Picture"):
            self.losses.add("fdx-content", f"Final Draft {child.tag} not converted")
        else:
            self.losses.add("fdx-content", f"the paragraph content {child.tag} not converted")

    def element(self, paragraph: Element) -> dict[str, Any] | None:
        given = paragraph.get("Type")
        name = (given or "").strip()
        kind = _TYPE_IN.get(name.lower())
        extra: dict[str, Any] = {}
        outline = _OUTLINE.fullmatch(name)
        if outline:
            kind = "section"
            depth = int(outline.group(1))
            if depth > 10:
                self.losses.add("type", "outline levels deeper than 10 imported as level 10")
            extra["depth"] = min(depth, 10)
        alignment = (paragraph.get("Alignment") or "").strip().lower()
        if kind == "general" and alignment == "center":
            kind = "centered"
        elif kind == "general" and alignment in ("right", "full"):
            self.losses.add("layout", "the alignment of General paragraphs other than centred not converted")
        if kind is None:
            kind = "general"
            if given is None:
                self.losses.add("type", "paragraphs with no type imported as general")
            else:
                self.losses.add("type", f"{name!r} paragraphs imported as general")
        if kind == "scene":
            number = (paragraph.get("Number") or "").strip()
            if number:
                extra["sceneNumber"] = number

        if any(attribute in _LAYOUT for attribute in paragraph.attrib):
            self.losses.add("layout", "paragraph layout (indents and spacing) not converted")
        for attribute in paragraph.attrib:
            if attribute not in _LAYOUT and attribute not in ("Type", "Alignment", "Number", "StartsNewPage", "id"):
                self.losses.add("fdx-content", f"the Paragraph attribute {attribute} not converted")

        starts_page = (paragraph.get("StartsNewPage") or "").strip().lower() == "yes"
        if starts_page and self.elements and kind != "actbreak" and self.elements[-1]["type"] != "pagebreak":
            self.elements.append({"id": "", "type": "pagebreak", "text": ""})

        text, runs = self.text_of(paragraph)
        element: dict[str, Any] = {"id": "", "type": kind, "text": text}
        if runs:
            element["runs"] = runs
        element.update(extra)
        self.elements.append(element)
        length = utf16_length(text)
        self.spans.append((self.position, self.position + length, element))
        self.position += length + 1
        for child in paragraph:
            if child.tag == "ScriptNote":
                self.threads.append((element, child))
            elif child.tag != "Text":
                self.other_child(child)
        return element

    # Notes

    def place(self, note: Element) -> dict[str, Any] | None:
        """The anchor of a top-level ScriptNote, from its Range over the whole script."""
        where = re.fullmatch(r"\s*(\d+)\s*,\s*(\d+)\s*", note.get("Range", ""))
        if not where or int(where.group(1)) > int(where.group(2)):
            self.losses.add("note", "notes with no usable range imported detached")
            return None
        a, b = int(where.group(1)), int(where.group(2))
        for n, (start, end, element) in enumerate(self.spans):
            if not start <= a <= end:
                continue
            if a == end and b > a and n + 1 < len(self.spans):
                continue  # on the line break between paragraphs: the note begins in the next one
            if n + 1 < len(self.spans) and b > self.spans[n + 1][0]:
                self.losses.add("note", "notes over several paragraphs kept on the first of them")
            local_start, local_end = a - start, min(b, end) - start
            units = Units(element["text"])
            anchor: dict[str, Any] = {"element": element["id"]}
            if (local_start, local_end) == (0, len(units)) or local_end <= local_start:
                return anchor
            if units.splits_pair(local_start) or units.splits_pair(local_end):
                self.losses.add("note", "note ranges inside a character kept on the whole paragraph")
                return anchor
            anchor.update(start=local_start, end=local_end)
            anchors.refresh(anchor, element["text"])
            return anchor
        self.losses.add("note", "notes beyond the end of the script imported detached")
        return None

    def thread(self, element: dict[str, Any] | None, note: Element, thread_id: str,
               message_id: str) -> dict[str, Any]:
        lines = []
        for child in note:
            if child.tag == "Paragraph":
                lines.append("".join(_clean(t.text or "") for t in child if t.tag == "Text"))
            elif child.tag == "Text":
                lines.append(_clean(child.text or ""))
        message: dict[str, Any] = {"id": message_id, "text": "\n".join(lines)}
        by = (note.get("WriterName") or "").strip()
        if by:
            message["by"] = by
        number = (note.get("Id") or note.get("ID") or "").strip()
        if number:
            message["source"] = {"fdx": number}
        thread: dict[str, Any] = {"id": thread_id}
        if element is _TITLE_PAGE:
            self.losses.add("note", "notes on the title page imported detached")
        elif element is not None:
            thread["anchor"] = {"element": element["id"]}
            if note.get("Range") is not None:
                self.losses.add("note", "the words of notes inside a paragraph not converted: kept on the paragraph")
        else:
            anchor = self.place(note)
            if anchor is not None:
                thread["anchor"] = anchor
        label = (note.get("Type") or "").strip()
        if label:
            thread["label"] = label
        thread["messages"] = [message]
        others = []
        for name, value in note.attrib.items():
            if name in ("Id", "ID", "Range", "Type", "WriterName") or not value.strip():
                continue
            if name in _NOTE_LOSSES:
                self.losses.add("note", f"{_NOTE_LOSSES[name]} not converted")
            else:
                others.append(name)
        if others:
            self.losses.add("note", f"other note attributes not converted: {', '.join(sorted(others))}")
        return thread


def import_fdx(data: bytes, *, origin: bool = True) -> Imported:
    """A document from a Final Draft file, and what the conversion left out.

    ``origin`` keeps the file, byte for byte, as ``origin/source.fdx`` (§10).
    """
    if len(data) > MAX_INPUT:
        raise ConversionError(f"the file is larger than {MAX_INPUT // (1024 * 1024)} MiB")
    root = _parse_xml(data)
    if root.tag != "FinalDraft":
        raise ConversionError(f"the file is not a Final Draft file: its root element is {root.tag}")
    importer = _Importer()
    losses = importer.losses

    title_page: list[dict[str, Any]] = []
    for section in root:
        if section.tag == "Content":
            for child in section:
                if child.tag == "Paragraph":
                    importer.paragraph(child)
                elif child.tag == "DualDialogue":
                    importer.dual(child)
                else:
                    losses.add("fdx-content", f"the script content {child.tag} not converted")
        elif section.tag == "TitlePage":
            for part in section:
                if part.tag != "Content":
                    losses.add("fdx-settings", f"Final Draft TitlePage {part.tag} not converted")
                    continue
                for paragraph in part:
                    if paragraph.tag != "Paragraph":
                        losses.add("fdx-content", f"the title-page content {paragraph.tag} not converted")
                        continue
                    text, runs = importer.text_of(paragraph)
                    line: dict[str, Any] = {"text": text}
                    alignment = (paragraph.get("Alignment") or "left").strip().lower()
                    if alignment in ("left", "right"):
                        line["alignment"] = alignment
                    elif alignment != "center":
                        line["alignment"] = "left"
                        losses.add("title-page", f"title-page alignment {paragraph.get('Alignment')!r} imported as left")
                    if runs:
                        line["runs"] = runs
                    if any(name in _LAYOUT for name in paragraph.attrib):
                        losses.add("layout", "paragraph layout (indents and spacing) not converted")
                    for child in paragraph:
                        if child.tag == "ScriptNote":
                            importer.threads.append((_TITLE_PAGE, child))
                        elif child.tag != "Text":
                            importer.other_child(child)
                    title_page.append(line)
        elif section.tag == "ScriptNotes":
            for note in section:
                if note.tag == "ScriptNote":
                    importer.threads.append((None, note))
                else:
                    losses.add("fdx-settings", f"Final Draft ScriptNotes {note.tag} not converted")
        elif section.tag in _PRODUCTION:
            losses.add("fdx-production", f"Final Draft {section.tag} (production data) not converted")
        else:
            losses.add("fdx-settings", f"Final Draft {section.tag} not converted")

    elements = importer.elements
    for number, element in enumerate(elements, start=1):
        element["id"] = base36(number)
    script = {"titlePage": title_page, "elements": elements, "nextId": base36(len(elements) + 1)}
    check_limits(script, "the file")

    notes = None
    if importer.threads:
        threads = [
            importer.thread(element, note, base36(2 * n + 1), base36(2 * n + 2))
            for n, (element, note) in enumerate(importer.threads)
        ]
        notes = {"threads": threads, "nextId": base36(2 * len(threads) + 1)}

    parts = [Part("origin/source.fdx", data)] if origin else []
    return Imported(Document(script=script, notes=notes, parts=parts), losses.result())


# Writing XML


def _escape(text: str, attribute: bool = False) -> str:
    text = text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace("\r", "&#13;")
    if attribute:
        text = text.replace('"', "&quot;").replace("\n", "&#10;").replace("\t", "&#9;")
    return text


class _Exporter:
    def __init__(self, document: Document) -> None:
        self.document = document
        self.losses = Losses()
        self.out: list[str] = []
        self.spans: dict[str, tuple[int, Any]] = {}
        """Where each written element's text begins in the whole script, and its offset map."""
        self.position = 0

    def clean(self, text: str, count: bool = True) -> tuple[str, Any]:
        """Text without the characters XML cannot hold, and a map of offsets into it."""
        removed = [utf16_length(text[: m.start()]) for m in _NOT_XML.finditer(text)]
        if not removed:
            return text, lambda offset: offset
        if count:
            self.losses.add("character", "characters XML cannot hold left out", len(removed))

        def moved(offset: int) -> int:
            return offset - sum(1 for at in removed if at < offset)

        return _NOT_XML.sub("", text), moved

    def texts(self, holder: dict[str, Any], indent: str) -> None:
        text = holder["text"]
        units = Units(text)
        runs = holder.get("runs") or []
        bounds = sorted({0, len(units)} | {b for run in runs for b in (run["start"], run["end"])})
        pieces = []
        for a, b in zip(bounds, bounds[1:]):
            run = next((r for r in runs if r["start"] <= a and b <= r["end"]), None)
            pieces.append((units.slice(a, b), run))
        for run in runs:
            if "HiddenText" in run.get("styles", []):
                self.losses.add("style", "hidden text written as visible text")
        if not pieces:
            pieces = [("", None)]
        for piece, run in pieces:
            piece, _ = self.clean(piece)
            attributes = ""
            if run is not None:
                if run.get("highlight") == "yellow":
                    attributes += f' Background="{_YELLOW}"'
                styles = [s for s in _STYLE_OUT if s in run.get("styles", [])]
                if styles:
                    attributes += f' Style="{"+".join(styles)}"'
            self.out.append(f"{indent}<Text{attributes}>{_escape(piece)}</Text>")

    def note(self, number: int, thread: dict[str, Any], element: dict[str, Any] | None) -> None:
        attributes = f' Id="{number}"'
        if element is not None:
            begin, moved = self.spans[element["id"]]
            anchor = thread.get("anchor") or {}
            if "start" in anchor and anchor["end"] > anchor["start"]:
                start, end = moved(anchor["start"]), moved(anchor["end"])
            else:
                start, end = 0, moved(utf16_length(element["text"]))
            attributes += f' Range="{begin + start},{begin + end}"'
        label = thread.get("label") if isinstance(thread.get("label"), str) else ""
        attributes += f' Type="{_escape(self.clean(label)[0], True)}"'
        messages = thread.get("messages", [])
        first = messages[0].get("by") if messages else None
        first = first if isinstance(first, str) else ""
        attributes += f' WriterName="{_escape(self.clean(first)[0], True)}"'
        lines: list[str] = []
        for n, message in enumerate(messages):
            body = message.get("text", "")
            by = message.get("by")
            if isinstance(by, str) and by:
                if n > 0:
                    body = f"{by}: {body}"
                    self.losses.add("note", "the authors of replies written into the note text")
            lines.extend(body.split("\n"))
            for member, what in (("role", "note authors' roles"), ("colour", "note colours"), ("at", "note times")):
                if member in message:
                    self.losses.add("note", f"{what} not converted")
        self.out.append(f"    <ScriptNote{attributes}>")
        for line in lines:
            self.out.append("      <Paragraph>")
            self.out.append(f"        <Text>{_escape(self.clean(line)[0])}</Text>")
            self.out.append("      </Paragraph>")
        self.out.append("    </ScriptNote>")
        if len(messages) > 1:
            self.losses.add("note", "replies written as paragraphs of one note")
        if thread.get("status"):
            self.losses.add("note", "note status (open or resolved) not converted")

    def paragraph(self, element: dict[str, Any], indent: str, new_page: bool) -> None:
        kind = element["type"]
        attributes = []
        if kind == "centered":
            attributes.append('Alignment="Center"')
        if kind == "scene" and isinstance(element.get("sceneNumber"), str) and element["sceneNumber"]:
            attributes.append(f'Number="{_escape(element["sceneNumber"], True)}"')
        if new_page:
            attributes.append('StartsNewPage="Yes"')
        if kind == "section":
            depth = element.get("depth", 1)
            depth = depth if type(depth) is int and 1 <= depth <= 10 else 1
            attributes.append(f'Type="Outline {depth}"')
        else:
            attributes.append(f'Type="{_TYPE_OUT[kind]}"')
        if kind == "lyrics":
            self.losses.add("type", "lyrics written as General paragraphs")
        self.out.append(f"{indent}<Paragraph {' '.join(attributes)}>")
        self.texts(element, indent + "  ")
        self.out.append(f"{indent}</Paragraph>")
        text, moved = self.clean(element["text"], count=False)
        self.spans[element["id"]] = (self.position, moved)
        self.position += utf16_length(text) + 1

    def run(self) -> bytes:
        document = self.document
        script = document.script
        elements = script["elements"]
        by_id = {}
        for element in elements:
            by_id.setdefault(element["id"], element)
        written = [e for e in elements if e["type"] != "pagebreak"]

        # Items: a paragraph, a speech (a cue and its lines), or a page break.
        items: list[tuple[str, list[dict[str, Any]]]] = []
        i = 0
        while i < len(elements):
            element = elements[i]
            if element["type"] == "character":
                j = i + 1
                while j < len(elements) and elements[j]["type"] in _SPEECH:
                    j += 1
                speech = elements[i:j]
                if element.get("dual") is True:
                    if items and items[-1][0] == "speech":
                        items[-1] = ("dual", items[-1][1] + speech)
                    else:
                        self.losses.add("dual", "dual cues with no speech before them written as ordinary speech")
                        items.append(("single", speech))
                else:
                    items.append(("speech", speech))
                i = j
            else:
                items.append(("break" if element["type"] == "pagebreak" else "single", [element]))
                i += 1

        self.out += [
            '<?xml version="1.0" encoding="UTF-8" standalone="no" ?>',
            '<FinalDraft DocumentType="Script" Template="No" Version="3">',
        ]
        if elements:
            self.out.append("  <Content>")
            new_page = False
            seen = False
            for kind, group in items:
                if kind == "break":
                    if new_page or not seen:
                        self.losses.add("page-break", "page breaks at the start of the script or after another page break not converted")
                    new_page = True
                    continue
                if new_page and group[0]["type"] == "actbreak":
                    self.losses.add("page-break", "page breaks before an act break left out: an act break starts a page itself")
                    new_page = False
                indent = "    "
                if kind == "dual":
                    self.out.append("    <Paragraph>")
                    self.out.append("      <DualDialogue>")
                    indent = "        "
                for n, element in enumerate(group):
                    self.paragraph(element, indent, new_page and n == 0)
                if kind == "dual":
                    self.out.append("      </DualDialogue>")
                    self.out.append("    </Paragraph>")
                new_page = False
                seen = True
            if new_page:
                self.losses.add("page-break", "a page break at the end of the script not converted")
            self.out.append("  </Content>")

        title_page = script.get("titlePage", [])
        if title_page:
            self.out.append("  <TitlePage>")
            self.out.append("    <Content>")
            for line in title_page:
                if "key" in line:
                    self.losses.add("title-page", "title-page line labels (keys) not converted")
                alignment = _ALIGN_OUT.get(line.get("alignment"), "Center")
                self.out.append(f'      <Paragraph Alignment="{alignment}">')
                self.texts(line, "        ")
                self.out.append("      </Paragraph>")
            self.out.append("    </Content>")
            self.out.append("  </TitlePage>")

        threads = (document.notes or {}).get("threads", [])
        if threads:
            placed = []
            for thread in threads:
                anchor = thread.get("anchor")
                element = by_id.get(anchor.get("element")) if anchor is not None else None
                if element is not None and element["type"] == "pagebreak":
                    element = None
                if element is None:
                    if not written:
                        self.losses.add("note", "notes not converted: the script has no paragraph to hold them")
                        continue
                    element = written[0]
                    self.losses.add("note", "detached notes placed on the first paragraph")
                placed.append((thread, element))
            if placed:
                self.out.append("  <ScriptNotes>")
                for number, (thread, element) in enumerate(placed, start=1):
                    self.note(number, thread, element)
                self.out.append("  </ScriptNotes>")
        self.out.append("</FinalDraft>")
        document_losses(document, self.losses)
        return ("\n".join(self.out) + "\n").encode("utf-8")


def export_fdx(document: Document) -> Exported:
    """The document as a Final Draft file, and what FDX cannot hold."""
    exporter = _Exporter(document)
    data = exporter.run()
    return Exported(data, exporter.losses.result())
