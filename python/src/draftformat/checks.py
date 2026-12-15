# SPDX-License-Identifier: Apache-2.0
"""The rules of each JSON part (§6 to §11), as a reader applies them.

Each ``check_*`` function takes a parsed JSON value and raises :class:`Invalid`, naming where and
why, when the value breaks a rule of its part. Members this version does not define are allowed
everywhere: an editor keeps them ([PRE-2]). Where the specification tells a reader not to reject a
value ([NOTE-3], [NOTE-4]), these checks accept it.
"""

from __future__ import annotations

import re
from typing import Any

from .text import utf16_length

__all__ = [
    "Invalid",
    "ELEMENT_TYPES",
    "STYLES",
    "ID_PATTERN",
    "is_id",
    "is_uuid",
    "parse_version",
    "check_manifest",
    "check_script",
    "check_runs",
    "check_notes",
    "check_anchor",
    "check_revisions",
    "check_production",
    "check_snapshot",
]

ELEMENT_LIMIT = 100_000
TEXT_LIMIT = 1_000_000
TITLE_PAGE_LIMIT = 100

ELEMENT_TYPES = (
    "scene", "action", "character", "dialogue", "parenthetical", "transition", "shot", "general",
    "centered", "lyrics", "actbreak", "section", "synopsis", "pagebreak",
)
STYLES = ("Bold", "Italic", "Underline", "Strikeout", "AllCaps", "HiddenText")
HIGHLIGHTS = ("yellow",)
ALIGNMENTS = ("left", "center", "right")
THREAD_STATES = ("open", "resolved")
PRODUCTION_STATES = ("development", "prepared", "issued", "archived")

ID_PATTERN = re.compile(r"[A-Za-z0-9_-]{1,64}")
_VERSION = re.compile(r"(0|[1-9][0-9]{0,8})\.(0|[1-9][0-9]{0,8})")
_SHA256 = re.compile(r"[0-9a-f]{64}")
_UUID = re.compile(r"[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}")
_COLOURS = "White|Blue|Pink|Yellow|Green|Goldenrod|Buff|Salmon|Cherry"
_REVISION_COLOUR = re.compile(
    rf"((Double|Triple) )?({_COLOURS})|({_COLOURS}) \(pass ([4-9]|[1-9][0-9]+)\)"
)


class Invalid(ValueError):
    """A JSON value breaks a rule of its part."""


def is_id(value: Any) -> bool:
    """Whether ``value`` is an id (§3)."""
    return isinstance(value, str) and ID_PATTERN.fullmatch(value) is not None


def is_uuid(value: Any) -> bool:
    """Whether ``value`` is a UUID in its canonical textual form (§6.4)."""
    return isinstance(value, str) and _UUID.fullmatch(value) is not None


def parse_version(value: str) -> tuple[int, int]:
    """``"1.1"`` as ``(1, 1)``. The value must already match the version pattern."""
    major, minor = value.split(".")
    return int(major), int(minor)


def _is_int(value: Any) -> bool:
    return type(value) is int


def _object(value: Any, where: str) -> dict[str, Any]:
    if not isinstance(value, dict):
        raise Invalid(f"{where} is not an object")
    return value


def _array(value: Any, where: str) -> list[Any]:
    if not isinstance(value, list):
        raise Invalid(f"{where} is not an array")
    return value


def _required(obj: dict[str, Any], name: str, where: str) -> Any:
    if name not in obj:
        raise Invalid(f"{where} has no {name!r}")
    return obj[name]


def _string(obj: dict[str, Any], name: str, where: str, *, required: bool = False) -> None:
    if name in obj:
        if not isinstance(obj[name], str):
            raise Invalid(f"{where}.{name} is not a string")
    elif required:
        raise Invalid(f"{where} has no {name!r}")


def _boolean(obj: dict[str, Any], name: str, where: str) -> None:
    if name in obj and not isinstance(obj[name], bool):
        raise Invalid(f"{where}.{name} is not a boolean")


def _id(obj: dict[str, Any], name: str, where: str, *, required: bool = True) -> None:
    if name in obj:
        if not is_id(obj[name]):
            raise Invalid(f"{where}.{name} is not an id")
    elif required:
        raise Invalid(f"{where} has no {name!r}")


# manifest.json (§6)


def check_manifest(value: Any) -> None:
    """The rules of §6.1 to §6.3. ``script`` and ``pageWords`` are judged by the reader ([SID-3], [PW-2])."""
    m = _object(value, "the manifest")
    if _required(m, "format", "the manifest") != "draft":
        raise Invalid('the manifest\'s format is not "draft"')
    for name in ("version", "minReader"):
        v = _required(m, name, "the manifest")
        if not isinstance(v, str) or _VERSION.fullmatch(v) is None:
            raise Invalid(f"the manifest's {name} is not a version")
    writer = _object(_required(m, "writer", "the manifest"), "the manifest's writer")
    _string(writer, "name", "writer", required=True)
    _string(writer, "version", "writer", required=True)
    _string(m, "title", "the manifest")
    for n, part in enumerate(_array(_required(m, "parts", "the manifest"), "parts")):
        where = f"parts[{n}]"
        part = _object(part, where)
        _string(part, "path", where, required=True)
        sha = _required(part, "sha256", where)
        if not isinstance(sha, str) or _SHA256.fullmatch(sha) is None:
            raise Invalid(f"{where}.sha256 is not 64 lowercase hexadecimal digits")
        size = _required(part, "size", where)
        if not _is_int(size) or size < 0:
            raise Invalid(f"{where}.size is not an integer of 0 or more")
    fingerprints = _object(_required(m, "fingerprints", "the manifest"), "fingerprints")
    for name in ("script", "notes"):
        if name in fingerprints or name == "script":
            v = _required(fingerprints, name, "fingerprints")
            if not isinstance(v, str) or _SHA256.fullmatch(v) is None:
                raise Invalid(f"fingerprints.{name} is not 64 lowercase hexadecimal digits")


# script.json (§7)


def check_runs(runs: Any, text: str, where: str) -> None:
    """The rules of §7.4 for a ``runs`` array over ``text`` ([RUN-1])."""
    length = utf16_length(text)
    previous_end = 0
    for n, run in enumerate(_array(runs, where)):
        at = f"{where}[{n}]"
        run = _object(run, at)
        start = _required(run, "start", at)
        end = _required(run, "end", at)
        if not _is_int(start) or not _is_int(end):
            raise Invalid(f"{at} has a start or end that is not an integer")
        if not 0 <= start < end <= length:
            raise Invalid(f"{at} does not satisfy 0 <= start < end <= {length}")
        if start < previous_end:
            raise Invalid(f"{at} starts before the run before it ends")
        previous_end = end
        styles = _array(_required(run, "styles", at), f"{at}.styles")
        for style in styles:
            if style not in STYLES:
                raise Invalid(f"{at} has an unknown style {style!r}")
        if len(set(styles)) != len(styles):
            raise Invalid(f"{at} names a style twice")
        if "highlight" in run and run["highlight"] not in HIGHLIGHTS:
            raise Invalid(f"{at} has an unknown highlight")
        if "revisionID" in run and not _is_int(run["revisionID"]):
            raise Invalid(f"{at}.revisionID is not an integer")
        if "tagNumbers" in run:
            tags = _array(run["tagNumbers"], f"{at}.tagNumbers")
            if not all(_is_int(t) for t in tags):
                raise Invalid(f"{at}.tagNumbers holds something other than integers")


def check_script(value: Any, where: str = "the script") -> None:
    """The rules of §7.1 to §7.4 ([SCR-1])."""
    s = _object(value, where)
    title_page = _array(_required(s, "titlePage", where), "titlePage")
    if len(title_page) > TITLE_PAGE_LIMIT:
        raise Invalid(f"the title page has more than {TITLE_PAGE_LIMIT} lines")
    for n, line in enumerate(title_page):
        at = f"titlePage[{n}]"
        line = _object(line, at)
        _string(line, "text", at, required=True)
        _string(line, "key", at)
        if "alignment" in line and line["alignment"] not in ALIGNMENTS:
            raise Invalid(f"{at}.alignment is not left, center or right")
        if "runs" in line:
            check_runs(line["runs"], line["text"], f"{at}.runs")
    elements = _array(_required(s, "elements", where), "elements")
    if len(elements) > ELEMENT_LIMIT:
        raise Invalid(f"the script has more than {ELEMENT_LIMIT} elements")
    ids: set[str] = set()
    for n, element in enumerate(elements):
        at = f"elements[{n}]"
        element = _object(element, at)
        _id(element, "id", at)
        if element["id"] in ids:
            raise Invalid(f"{at} repeats the id {element['id']!r}")
        ids.add(element["id"])
        if _required(element, "type", at) not in ELEMENT_TYPES:
            raise Invalid(f"{at} has an unknown type {element['type']!r}")
        _string(element, "text", at, required=True)
        if utf16_length(element["text"]) > TEXT_LIMIT:
            raise Invalid(f"{at}.text is longer than {TEXT_LIMIT} UTF-16 units")
        if "runs" in element:
            check_runs(element["runs"], element["text"], f"{at}.runs")
        _boolean(element, "dual", at)
        _string(element, "sceneNumber", at)
        if "depth" in element and (not _is_int(element["depth"]) or not 1 <= element["depth"] <= 10):
            raise Invalid(f"{at}.depth is not an integer from 1 to 10")
    _id(s, "nextId", where)


# notes.json (§8, §13.1)


def check_anchor(value: Any, where: str) -> None:
    """The rules of §13.1 ([ANC-1])."""
    a = _object(value, where)
    _id(a, "element", where)
    has_start, has_end = "start" in a, "end" in a
    if has_start != has_end:
        raise Invalid(f"{where} has one of start and end without the other")
    if has_start:
        start, end = a["start"], a["end"]
        if not _is_int(start) or not _is_int(end) or not 0 <= start <= end:
            raise Invalid(f"{where} does not satisfy 0 <= start <= end")
    for name in ("quote", "prefix", "suffix"):
        _string(a, name, where)


def check_notes(value: Any) -> None:
    """The rules of §8 ([NOTE-1])."""
    notes = _object(value, "the notes")
    ids: set[str] = set()

    def unique(obj: dict[str, Any], where: str) -> None:
        _id(obj, "id", where)
        if obj["id"] in ids:
            raise Invalid(f"{where} repeats the id {obj['id']!r}")
        ids.add(obj["id"])

    for n, thread in enumerate(_array(_required(notes, "threads", "the notes"), "threads")):
        at = f"threads[{n}]"
        thread = _object(thread, at)
        unique(thread, at)
        if "anchor" in thread:
            check_anchor(thread["anchor"], f"{at}.anchor")
        # [NOTE-4]: a label of any value is kept, not judged.
        messages = _array(_required(thread, "messages", at), f"{at}.messages")
        if not messages:
            raise Invalid(f"{at} has no messages")
        for k, message in enumerate(messages):
            where = f"{at}.messages[{k}]"
            message = _object(message, where)
            unique(message, where)
            _string(message, "text", where, required=True)
            _string(message, "by", where)
            _string(message, "role", where)
            # [NOTE-4]: a colour of any value is kept, not judged.
            _string(message, "at", where)  # [NOTE-3]: any string
            if "source" in message:
                source = _object(message["source"], f"{where}.source")
                _string(source, "fdx", f"{where}.source")
                _string(source, "pdf", f"{where}.source")
        if "status" in thread:
            for k, item in enumerate(_array(thread["status"], f"{at}.status")):
                where = f"{at}.status[{k}]"
                item = _object(item, where)
                if _required(item, "state", where) not in THREAD_STATES:
                    raise Invalid(f"{where}.state is not open or resolved")
                _string(item, "by", where)
                _string(item, "at", where)
    _id(notes, "nextId", "the notes")


# revisions.json and production.json (§11)


def check_revisions(value: Any) -> None:
    """The rules of §11.1 ([REV-3])."""
    r = _object(value, "the revisions")
    ids: set[str] = set()
    for n, item in enumerate(_array(_required(r, "sets", "the revisions"), "sets")):
        at = f"sets[{n}]"
        item = _object(item, at)
        _id(item, "id", at)
        if item["id"] in ids:
            raise Invalid(f"{at} repeats the id {item['id']!r}")
        ids.add(item["id"])
        colour = _required(item, "colour", at)
        if not isinstance(colour, str) or _REVISION_COLOUR.fullmatch(colour) is None:
            raise Invalid(f"{at}.colour is not a revision colour")
        for name in ("mark", "name", "at"):
            _string(item, name, at)
        _string(item, "snapshot", at, required=True)
    _id(r, "nextId", "the revisions")


def _position(value: Any, where: str) -> None:
    p = _object(value, where)
    _id(p, "element", where)
    offset = _required(p, "offset", where)
    if not _is_int(offset) or offset < 0:
        raise Invalid(f"{where}.offset is not an integer of 0 or more")


def check_production(value: Any) -> None:
    """The rules of §11.2."""
    p = _object(value, "the production")
    if _required(p, "state", "the production") not in PRODUCTION_STATES:
        raise Invalid("the production's state is not one of the four")
    if "sceneNumbers" in p:
        _boolean(_object(p["sceneNumbers"], "sceneNumbers"), "locked", "sceneNumbers")
    if "pages" in p:
        pages = _object(p["pages"], "pages")
        if "fingerprint" in pages:
            f = _object(pages["fingerprint"], "pages.fingerprint")
            _string(f, "paginator", "pages.fingerprint", required=True)
            _string(f, "paper", "pages.fingerprint", required=True)
            sha = _required(f, "sha256", "pages.fingerprint")
            if not isinstance(sha, str) or _SHA256.fullmatch(sha) is None:
                raise Invalid("pages.fingerprint.sha256 is not 64 lowercase hexadecimal digits")
        if "locks" in pages:
            for n, lock in enumerate(_array(pages["locks"], "pages.locks")):
                at = f"pages.locks[{n}]"
                lock = _object(lock, at)
                _string(lock, "label", at, required=True)
                _position(_required(lock, "start", at), f"{at}.start")
                _position(_required(lock, "end", at), f"{at}.end")
    if "omissions" in p:
        ids: set[str] = set()
        for n, omission in enumerate(_array(p["omissions"], "omissions")):
            at = f"omissions[{n}]"
            omission = _object(omission, at)
            _id(omission, "id", at)
            if omission["id"] in ids:
                raise Invalid(f"{at} repeats the id {omission['id']!r}")
            ids.add(omission["id"])
            _string(omission, "number", at, required=True)
            elements = _array(_required(omission, "elements", at), f"{at}.elements")
            if not elements or not all(is_id(e) for e in elements):
                raise Invalid(f"{at}.elements is not a list of one or more ids")
            _id(omission, "issued", at, required=False)
    if "tags" in p:
        for n, tag in enumerate(_array(p["tags"], "tags")):
            at = f"tags[{n}]"
            tag = _object(tag, at)
            tag_id = _required(tag, "id", at)
            if not isinstance(tag_id, str) or not tag_id:
                raise Invalid(f"{at}.id is not a non-empty string")
            _string(tag, "label", at, required=True)
    if "delivery" in p:
        delivery = _object(p["delivery"], "delivery")
        _boolean(delivery, "moreAndContinueds", "delivery")
        _boolean(delivery, "sceneNumbersOnRight", "delivery")


# history/ (§11.3)


def check_snapshot(value: Any) -> None:
    """The rules of §11.3 for one snapshot."""
    s = _object(value, "the snapshot")
    if _required(s, "kind", "the snapshot") != "snapshot":
        raise Invalid('the snapshot\'s kind is not "snapshot"')
    if _required(s, "of", "the snapshot") != "script":
        raise Invalid('the snapshot\'s of is not "script"')
    _string(s, "set", "the snapshot", required=True)
    if s["set"] == "draft":
        name = _required(s, "name", "the snapshot")
        if not isinstance(name, str) or not name or "\n" in name or utf16_length(name) > 200:
            raise Invalid("the named draft's name is not one line of 1 to 200 units")
        _string(s, "at", "the snapshot", required=True)
    else:
        _string(s, "name", "the snapshot")
        _string(s, "at", "the snapshot")
    check_script(_required(s, "script", "the snapshot"), "the snapshot's script")
