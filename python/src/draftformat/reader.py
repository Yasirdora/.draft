# SPDX-License-Identifier: Apache-2.0
"""Reading a ``.draft`` file (§14): checks in the order of §14.1, recovery as §14.2 allows.

A reader never opens a file silently wrong ([REC-1]): every condition it meets is a
:class:`~draftformat.model.Diagnostic` in the result. It refuses a file only for the four reasons
of §14.3. Reading never changes the file ([REC-6]) and never creates anything on disk from an entry
name ([NAME-4]).
"""

from __future__ import annotations

import hashlib
import os
import re
import unicodedata
from typing import Any, Callable

from . import anchors, checks, fountain, ijson, zipfmt
from .model import MEDIA_TYPE, SPEC_VERSION, Diagnostic, Document, Part, ReadResult

__all__ = ["read_draft", "read_file", "name_error", "fold_name", "KNOWN_MANIFEST_MEMBERS"]

KNOWN_MANIFEST_MEMBERS = (
    "format", "version", "minReader", "writer", "title", "parts", "fingerprints", "script", "pageWords",
)
_CORE = ("mimetype", "manifest.json", "script.json", "script.fountain")
_DRIVE = re.compile(r"[A-Za-z]:")


def name_error(name: str) -> str | None:
    """Why ``name`` breaks [NAME-1], or None when it is a valid entry name."""
    if not name:
        return "it is empty"
    if name.startswith("/") or name.endswith("/"):
        return "it begins or ends with /"
    if "\\" in name:
        return "it contains a backslash"
    if any(ord(c) < 0x20 or ord(c) == 0x7F for c in name):
        return "it contains a control character"
    if _DRIVE.match(name):
        return "it begins with a drive letter"
    if any(segment in ("", ".", "..") for segment in name.split("/")):
        return "it has an empty, . or .. segment"
    return None


def fold_name(name: str) -> str:
    """A name after Unicode normalization form C and default lowercase mapping ([NAME-2])."""
    return unicodedata.normalize("NFC", name).lower()


class _Refused(Exception):
    def __init__(self, code: str, detail: str = "") -> None:
        super().__init__(code)
        self.code = code
        self.detail = detail


def read_draft(data: bytes, *, rendition_recovery: bool = True,
               local_header_recovery: bool = True) -> ReadResult:
    """Read the bytes of a ``.draft`` file.

    ``rendition_recovery`` rebuilds a damaged script from ``script.fountain`` ([FTN-3]);
    ``local_header_recovery`` reads an archive whose central directory is damaged from its local
    headers (§14.2). Both are optional behaviour of a Reader; both are on by default.
    """
    try:
        return _Reader(data, rendition_recovery, local_header_recovery).read()
    except _Refused as refusal:
        return ReadResult(None, [], refusal=Diagnostic(refusal.code, detail=refusal.detail))


def read_file(path: str | os.PathLike[str], **options: Any) -> ReadResult:
    """Read a ``.draft`` file from disk. Takes the options of :func:`read_draft`."""
    if os.path.getsize(path) > zipfmt.FILE_LIMIT:
        return ReadResult(None, [], refusal=Diagnostic("over-limits", detail="the file is larger than 128 MiB"))
    with open(path, "rb") as file:
        return read_draft(file.read(), **options)


class _Reader:
    def __init__(self, data: bytes, rendition_recovery: bool, local_header_recovery: bool) -> None:
        self.data = data
        self.rendition_recovery = rendition_recovery
        self.local_header_recovery = local_header_recovery
        self.diagnostics: list[Diagnostic] = []
        self.carried: list[tuple[int, Part]] = []
        self.used: dict[str, zipfmt.Entry] = {}
        self.handled: set[str] = set()
        self.listed: dict[str, str] = {}
        self.entries: list[zipfmt.Entry] = []

    def report(self, code: str, path: str | None = None, *, thread: str | None = None,
               detail: str = "") -> None:
        self.diagnostics.append(Diagnostic(code, path, thread, detail))

    def carry(self, path: str, entry: zipfmt.Entry, damaged: bool) -> None:
        self.carried.append((entry.index, Part(path, entry.bytes_to_keep, damaged)))

    def read(self) -> ReadResult:
        # 1. The file and the archive, under the limits.
        try:
            archive = zipfmt.read_archive(self.data, local_header_recovery=self.local_header_recovery)
        except zipfmt.Refusal as refusal:
            raise _Refused(refusal.code, refusal.reason) from None
        if archive.directory_damaged:
            self.report("directory-damaged", detail="entries were read from their local headers")

        # 2. Entry names.
        self.entries = archive.entries
        self.check_names(archive.entries)
        if not any(name in self.used for name in _CORE):
            raise _Refused("not-a-draft", "the archive holds none of the entries of a .draft file")
        for name, entry in self.used.items():
            if entry.damage is not None:
                self.report("part-damaged", name, detail=entry.damage)

        # 3. The mimetype entry.
        self.check_mimetype()

        # 4. The manifest, the version and the list of parts.
        manifest = self.read_manifest()
        read_only = False
        document = Document(script={})
        if manifest is not None:
            version = checks.parse_version(manifest["version"])
            min_reader = checks.parse_version(manifest["minReader"])
            major, minor = SPEC_VERSION
            if version[0] > major or min_reader[0] > major:
                raise _Refused("newer-major", f"the file is version {manifest['version']}, "
                                              f"minReader {manifest['minReader']}")
            if min_reader[0] == major and min_reader[1] > minor:
                read_only = True
                self.report("read-only-newer-minor",
                            detail=f"editing needs a reader of version {manifest['minReader']}")
            self.read_manifest_members(manifest, document)

        # 5. Each part.
        script, ids_trusted = self.read_script()
        document.script = script
        document.notes = self.load("notes.json", checks.check_notes)
        document.revisions = self.load("revisions.json", checks.check_revisions, unknown_if_invalid=True)
        document.production = self.load("production.json", checks.check_production, unknown_if_invalid=True)
        for name, entry in self.used.items():
            if name in self.handled:
                continue
            if name == "script.fountain" and entry.damage is None:
                continue  # A writer renders it afresh (§9).
            self.carry(name, entry, entry.damage is not None)
        document.parts = [part for _, part in sorted(self.carried, key=lambda item: item[0])]

        # 6. The production parts agree with the state.
        production = document.production
        if production is not None and production["state"] == "issued":
            if "revisions.json" not in self.used or (
                document.revisions is not None and not document.revisions["sets"]
            ):
                self.report("state-contradiction", "production.json",
                            detail='the state is "issued" but no revision set was issued')

        # 7. Every anchor.
        if document.notes is not None:
            for change in anchors.refind(script["elements"], document.notes["threads"],
                                         ids_trusted=ids_trusted):
                self.report(change.code, thread=change.thread)

        return ReadResult(document, self.diagnostics, read_only=read_only)

    def check_names(self, entries: list[zipfmt.Entry]) -> None:
        taken = {fold_name(e.name) for e in entries if e.name is not None}
        seen: set[str] = set()
        for entry in entries:
            if entry.name is None:
                code, detail = "invalid-entry-name", "its name is not UTF-8"
            elif (reason := name_error(entry.name)) is not None:
                code, detail = "invalid-entry-name", reason
            elif fold_name(entry.name) in seen:
                code, detail = "duplicate-entry", f"its name repeats an earlier entry's: {entry.name!r}"
            else:
                seen.add(fold_name(entry.name))
                self.used[entry.name] = entry
                continue
            path = f"damaged/entry-{entry.index}"
            while fold_name(path) in taken:
                path = "damaged/" + path
            taken.add(fold_name(path))
            self.report(code, path, detail=detail)
            if entry.damage is not None:
                self.report("part-damaged", path, detail=entry.damage)
            self.carry(path, entry, True)

    def check_mimetype(self) -> None:
        self.handled.add("mimetype")
        entry = self.used.get("mimetype")
        if entry is None:
            self.report("mimetype-missing")
            return
        wrong = entry.damage is not None or entry.data != MEDIA_TYPE
        if wrong or entry.index != 0:
            self.report("mimetype-wrong", detail="it is not first" if not wrong else "it does not hold the media type")
        if wrong:
            self.carry("mimetype", entry, True)

    def read_manifest(self) -> dict[str, Any] | None:
        self.handled.add("manifest.json")
        entry = self.used.get("manifest.json")
        if entry is None:
            self.report("manifest-unreadable", detail="there is no manifest.json")
            return None
        detail = entry.damage or ""
        if entry.damage is None:
            try:
                value = ijson.parse(entry.data)
                checks.check_manifest(value)
                return value
            except (ijson.JSONError, checks.Invalid) as error:
                detail = str(error)
        self.report("manifest-unreadable", detail=detail)
        self.carry("manifest.json", entry, True)
        return None

    def read_manifest_members(self, manifest: dict[str, Any], document: Document) -> None:
        document.title = manifest.get("title")
        if "script" in manifest:
            if checks.is_uuid(manifest["script"]):
                document.script_identity = manifest["script"]
            else:
                self.report("script-identity-malformed")
        if "pageWords" in manifest:
            if manifest["pageWords"] == "de":
                document.page_words = "de"
            else:
                self.report("page-words-malformed")
        document.manifest_extra = {k: v for k, v in manifest.items() if k not in KNOWN_MANIFEST_MEMBERS}
        for part in manifest["parts"]:
            self.listed.setdefault(part["path"], part["sha256"])
        present = {entry.name for entry in self.entries if entry.name is not None}
        for path in self.listed:
            if path not in present:
                self.report("missing-part", path)
        for name in self.used:
            if name not in ("mimetype", "manifest.json") and name not in self.listed:
                self.report("unlisted-part", name)

    def check_digest(self, name: str, entry: zipfmt.Entry) -> None:
        assert entry.data is not None
        expected = self.listed.get(name)
        if expected is not None and hashlib.sha256(entry.data).hexdigest() != expected:
            self.report("outside-edit", name, detail="its SHA-256 differs from the manifest's")

    def load(self, name: str, check: Callable[[Any], None], *,
             unknown_if_invalid: bool = False) -> Any:
        """A JSON part's value when it is valid; otherwise None, with the part carried."""
        self.handled.add(name)
        entry = self.used.get(name)
        if entry is None:
            return None
        if entry.damage is not None:
            self.carry(name, entry, True)
            return None
        assert entry.data is not None
        try:
            value = ijson.parse(entry.data)
        except ijson.JSONError as error:
            self.report("part-damaged", name, detail=str(error))
            self.carry(name, entry, True)
            return None
        try:
            check(value)
        except checks.Invalid as error:
            if unknown_if_invalid:
                # [PRD-6]: valid I-JSON this version cannot use is carried as an unknown part.
                self.carry(name, entry, False)
            else:
                self.report("part-damaged", name, detail=str(error))
                self.carry(name, entry, True)
            return None
        self.check_digest(name, entry)
        return value

    def read_script(self) -> tuple[dict[str, Any], bool]:
        script = self.load("script.json", checks.check_script)
        if script is not None:
            return script, True
        if self.rendition_recovery:
            entry = self.used.get("script.fountain")
            if entry is not None and entry.data is not None:
                try:
                    text = entry.data.decode("utf-8")
                except UnicodeDecodeError:
                    text = None
                if text is not None:
                    rebuilt = fountain.parse(text)
                    try:
                        checks.check_script(rebuilt)
                    except checks.Invalid:
                        rebuilt = None
                    if rebuilt is not None:
                        self.report("script-from-rendition", detail="every element has a new id")
                        self.check_digest("script.fountain", entry)
                        return rebuilt, False
        raise _Refused("no-script", "no copy of the script can be read")
