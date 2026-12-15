# SPDX-License-Identifier: Apache-2.0
"""Writing a ``.draft`` file as a canonical writer (§4.6, §5.2).

The same document and the same writer give the same bytes on every platform. Every entry is stored
([DET-3]), every JSON part is in canonical form ([JSON-3]), runs are canonical ([RUN-3]), the words
around every anchor are computed afresh ([ANC-2]), and parts the document carries are written back
byte for byte ([PRE-1], [PRE-4]).
"""

from __future__ import annotations

import copy
import hashlib
import os
import tempfile
from typing import Any, Mapping

from . import __version__, anchors, checks, fountain, ijson, zipfmt
from .model import MEDIA_TYPE, Document
from .reader import KNOWN_MANIFEST_MEMBERS, fold_name, name_error
from .text import utf16_sort_key

__all__ = ["WriteError", "write_draft", "write_file", "DEFAULT_WRITER"]

DEFAULT_WRITER = {"name": "draftformat (Python reference)", "version": __version__}

_ORDER = {
    "manifest": ("format", "version", "minReader", "writer", "title", "parts", "fingerprints", "script",
                 "pageWords"),
    "writer": ("name", "version"),
    "part": ("path", "sha256", "size"),
    "fingerprints": ("script", "notes"),
    "script": ("titlePage", "elements", "nextId"),
    "titleLine": ("key", "text", "alignment", "runs"),
    "element": ("id", "type", "text", "runs", "dual", "sceneNumber", "depth"),
    "run": ("start", "end", "styles", "highlight", "revisionID", "tagNumbers"),
    "notes": ("threads", "nextId"),
    "thread": ("id", "anchor", "label", "messages", "status"),
    "anchor": ("element", "start", "end", "quote", "prefix", "suffix"),
    "message": ("id", "by", "role", "colour", "at", "text", "source"),
    "status": ("state", "by", "at"),
    "revisions": ("sets", "nextId"),
    "set": ("id", "colour", "mark", "name", "at", "snapshot"),
    "production": ("state", "sceneNumbers", "pages", "omissions", "tags", "delivery"),
    "sceneNumbers": ("locked",),
    "pages": ("fingerprint", "locks"),
    "layout": ("paginator", "paper", "sha256"),
    "lock": ("label", "start", "end"),
    "position": ("element", "offset"),
    "omission": ("id", "number", "elements", "issued"),
    "tag": ("id", "label"),
    "delivery": ("moreAndContinueds", "sceneNumbersOnRight"),
}
_FIXED = ("mimetype", "manifest.json", "script.json", "notes.json", "script.fountain")
_PRODUCTION = ("revisions.json", "production.json")


class WriteError(ValueError):
    """The document cannot be written as a valid file."""


def _ordered(value: dict[str, Any], kind: str) -> dict[str, Any]:
    """Members of Appendix B first, in its order; then every other member in the order it was read."""
    known = _ORDER[kind]
    out = {name: value[name] for name in known if name in value}
    out.update((name, member) for name, member in value.items() if name not in known)
    return out


def _each(value: dict[str, Any], name: str, kind: str) -> None:
    if isinstance(value.get(name), list):
        value[name] = [_ordered(item, kind) if isinstance(item, dict) else item for item in value[name]]


def _order_runs(holder: dict[str, Any]) -> None:
    _each(holder, "runs", "run")


def _order_script(script: dict[str, Any]) -> dict[str, Any]:
    script = _ordered(script, "script")
    _each(script, "titlePage", "titleLine")
    _each(script, "elements", "element")
    for item in script["titlePage"] + script["elements"]:
        _order_runs(item)
    return script


def _order_notes(notes: dict[str, Any]) -> dict[str, Any]:
    notes = _ordered(notes, "notes")
    _each(notes, "threads", "thread")
    for thread in notes["threads"]:
        if isinstance(thread.get("anchor"), dict):
            thread["anchor"] = _ordered(thread["anchor"], "anchor")
        _each(thread, "messages", "message")
        _each(thread, "status", "status")
    return notes


def _order_revisions(revisions: dict[str, Any]) -> dict[str, Any]:
    revisions = _ordered(revisions, "revisions")
    _each(revisions, "sets", "set")
    return revisions


def _order_production(production: dict[str, Any]) -> dict[str, Any]:
    p = _ordered(production, "production")
    for name, kind in (("sceneNumbers", "sceneNumbers"), ("pages", "pages"), ("delivery", "delivery")):
        if isinstance(p.get(name), dict):
            p[name] = _ordered(p[name], kind)
    pages = p.get("pages")
    if isinstance(pages, dict):
        if isinstance(pages.get("fingerprint"), dict):
            pages["fingerprint"] = _ordered(pages["fingerprint"], "layout")
        _each(pages, "locks", "lock")
        for lock in pages.get("locks", []):
            for end in ("start", "end"):
                if isinstance(lock.get(end), dict):
                    lock[end] = _ordered(lock[end], "position")
    _each(p, "omissions", "omission")
    _each(p, "tags", "tag")
    return p


def _same(a: Any, b: Any) -> bool:
    return ijson.fingerprint_form(a) == ijson.fingerprint_form(b)


def _canonical_runs(holder: dict[str, Any]) -> None:
    """[RUN-3]: styles in table order, no run that carries nothing, adjacent equal runs merged."""
    if "runs" not in holder:
        return
    runs: list[dict[str, Any]] = []
    for run in holder["runs"]:
        run = dict(run)
        run["styles"] = [style for style in checks.STYLES if style in run["styles"]]
        marks = {name: v for name, v in run.items() if name not in ("start", "end", "styles")}
        if not run["styles"] and not marks:
            continue
        if runs and runs[-1]["end"] == run["start"]:
            last = {name: v for name, v in runs[-1].items() if name not in ("start", "end")}
            this = {name: v for name, v in run.items() if name not in ("start", "end")}
            if _same(last, this):
                runs[-1]["end"] = run["end"]
                continue
        runs.append(run)
    if runs:
        holder["runs"] = runs
    else:
        del holder["runs"]


def _check(check: Any, value: Any) -> None:
    try:
        check(value)
    except checks.Invalid as error:
        raise WriteError(str(error)) from None


def _next_id_free(part: str, next_id: str, ids: list[str]) -> None:
    if next_id in ids:
        raise WriteError(f"{part}: nextId {next_id!r} is already the id of an item ([ID-4])")


def write_draft(document: Document, writer: Mapping[str, str] | None = None, *,
                rendition: str | None = None) -> bytes:
    """The bytes of a ``.draft`` file holding ``document``.

    ``writer`` names the application, as ``{"name": ..., "version": ...}``. ``rendition`` is the
    text of ``script.fountain``; when it is None the script is rendered with
    :func:`draftformat.fountain.render`. Raises :class:`WriteError` when the document breaks a rule.
    """
    writer = dict(writer or DEFAULT_WRITER)
    if set(writer) != {"name", "version"} or not all(isinstance(v, str) for v in writer.values()):
        raise WriteError("writer must have a name and a version, both strings")

    script = copy.deepcopy(document.script)
    _check(checks.check_script, script)
    for item in script["titlePage"] + script["elements"]:
        _canonical_runs(item)
    _next_id_free("script.json", script["nextId"], [e["id"] for e in script["elements"]])
    script = _order_script(script)

    notes = copy.deepcopy(document.notes) if document.notes is not None else None
    if notes is not None:
        _check(checks.check_notes, notes)
        texts = {e["id"]: e["text"] for e in script["elements"]}
        for thread in notes["threads"]:
            anchor = thread.get("anchor")
            if anchor is not None and anchor["element"] in texts:
                try:
                    anchors.refresh(anchor, texts[anchor["element"]])
                except ValueError as error:
                    raise WriteError(str(error)) from None
        ids = [t["id"] for t in notes["threads"]] + [m["id"] for t in notes["threads"] for m in t["messages"]]
        _next_id_free("notes.json", notes["nextId"], ids)
        notes = _order_notes(notes)

    revisions = copy.deepcopy(document.revisions) if document.revisions is not None else None
    if revisions is not None:
        _check(checks.check_revisions, revisions)
        _next_id_free("revisions.json", revisions["nextId"], [s["id"] for s in revisions["sets"]])
        revisions = _order_revisions(revisions)
    production = copy.deepcopy(document.production) if document.production is not None else None
    if production is not None:
        _check(checks.check_production, production)
        production = _order_production(production)

    if document.script_identity is not None and not checks.is_uuid(document.script_identity):
        raise WriteError("the script identity is not a UUID ([SID-3])")
    if document.page_words not in (None, "de"):
        raise WriteError('pageWords may only be "de" ([PW-1])')
    if document.title is not None and not isinstance(document.title, str):
        raise WriteError("the title is not a string")
    for name in document.manifest_extra:
        if name in KNOWN_MANIFEST_MEMBERS:
            raise WriteError(f"manifest_extra names a member this version defines: {name!r}")

    own: dict[str, bytes] = {"script.json": ijson.canonical_bytes(script)}
    if notes is not None:
        own["notes.json"] = ijson.canonical_bytes(notes)
    if rendition is None:
        rendition = fountain.render(script, notes)
    own["script.fountain"] = rendition.encode("utf-8")
    if revisions is not None:
        own["revisions.json"] = ijson.canonical_bytes(revisions)
    if production is not None:
        own["production.json"] = ijson.canonical_bytes(production)

    # Carried parts keep their names; a damaged one whose name is written afresh moves under
    # damaged/ ([PRE-4]).
    afresh = {"mimetype", "manifest.json", *own}
    taken = {fold_name(name) for name in afresh}
    carried: dict[str, bytes] = {}
    to_move = []
    for part in document.parts:
        reason = name_error(part.path)
        if reason is not None:
            raise WriteError(f"cannot carry {part.path!r}: {reason}")
        if part.path in afresh and part.damaged:
            to_move.append(part)
            continue
        if fold_name(part.path) in taken:
            raise WriteError(f"two entries would be named {part.path!r}")
        taken.add(fold_name(part.path))
        carried[part.path] = part.data
    for part in to_move:
        path = "damaged/" + part.path
        while fold_name(path) in taken:
            path = "damaged/" + path
        taken.add(fold_name(path))
        carried[path] = part.data

    # Entry order ([ENT-1]).
    groups: tuple[list[str], ...] = ([], [], [], [])
    for path in carried:
        if path in _FIXED:
            continue
        group = 0 if path.startswith("history/") else 1 if path.startswith("origin/") else \
            3 if path.startswith("ext/") else 2
        groups[group].append(path)
    order = [name for name in _FIXED[2:] if name in own or name in carried]
    order += [name for name in _PRODUCTION if name in own]
    for group in groups:
        order += sorted(group, key=utf16_sort_key)
    content = {**carried, **own}

    manifest: dict[str, Any] = {
        "format": "draft",
        "version": "1.1" if document.script_identity is not None or document.page_words is not None else "1.0",
        "minReader": "1.0",
        "writer": {"name": writer["name"], "version": writer["version"]},
    }
    if document.title is not None:
        manifest["title"] = document.title
    manifest["parts"] = [
        {"path": name, "sha256": hashlib.sha256(content[name]).hexdigest(), "size": len(content[name])}
        for name in order
    ]
    manifest["fingerprints"] = {"script": hashlib.sha256(ijson.fingerprint_form(script)).hexdigest()}
    if notes is not None:
        manifest["fingerprints"]["notes"] = hashlib.sha256(ijson.fingerprint_form(notes)).hexdigest()
    if document.script_identity is not None:
        manifest["script"] = document.script_identity
    if document.page_words is not None:
        manifest["pageWords"] = document.page_words
    manifest.update(document.manifest_extra)

    entries = [("mimetype", MEDIA_TYPE), ("manifest.json", ijson.canonical_bytes(manifest))]
    entries += [(name, content[name]) for name in order]

    # [LIM-3]
    if len(entries) > zipfmt.ENTRY_COUNT_LIMIT:
        raise WriteError(f"more than {zipfmt.ENTRY_COUNT_LIMIT} entries")
    if any(len(data) > zipfmt.ENTRY_SIZE_LIMIT for _, data in entries):
        raise WriteError("an entry is larger than 64 MiB")
    if sum(len(data) for _, data in entries) > zipfmt.TOTAL_SIZE_LIMIT:
        raise WriteError("the entries are larger than 128 MiB in all")
    out = zipfmt.write_archive(entries)
    if len(out) > zipfmt.FILE_LIMIT:
        raise WriteError("the file would be larger than 128 MiB")
    return out


def write_file(path: str | os.PathLike[str], document: Document, writer: Mapping[str, str] | None = None,
               *, rendition: str | None = None) -> None:
    """Write ``document`` to ``path``, replacing any file there in a single step ([REC-7])."""
    data = write_draft(document, writer, rendition=rendition)
    folder = os.path.dirname(os.path.abspath(path))
    handle, temporary = tempfile.mkstemp(dir=folder, prefix=".draft-", suffix=".tmp")
    try:
        with os.fdopen(handle, "wb") as file:
            file.write(data)
            file.flush()
            os.fsync(file.fileno())
        os.replace(temporary, path)
    except BaseException:
        if os.path.exists(temporary):
            os.unlink(temporary)
        raise
