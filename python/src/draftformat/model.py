# SPDX-License-Identifier: Apache-2.0
"""The document as a reader returns it and a writer takes it."""

from __future__ import annotations

import hashlib
from dataclasses import dataclass, field
from typing import Any

__all__ = ["MEDIA_TYPE", "SPEC_VERSION", "DIAGNOSTIC_KINDS", "Part", "Document", "Diagnostic", "ReadResult"]

MEDIA_TYPE = b"application/vnd.edraft.draft+zip"
SPEC_VERSION = (1, 1)
"""The version of the specification this package implements."""

DIAGNOSTIC_KINDS = {
    "mimetype-missing": "warning",
    "mimetype-wrong": "warning",
    "directory-damaged": "warning",
    "invalid-entry-name": "damage",
    "duplicate-entry": "damage",
    "manifest-unreadable": "warning",
    "missing-part": "warning",
    "unlisted-part": "warning",
    "outside-edit": "warning",
    "part-damaged": "damage",
    "script-from-rendition": "damage",
    "script-identity-malformed": "warning",
    "page-words-malformed": "warning",
    "read-only-newer-minor": "warning",
    "state-contradiction": "warning",
    "anchor-words-changed": "warning",
    "anchor-moved": "warning",
    "anchor-detached": "warning",
    "not-a-draft": "refusal",
    "over-limits": "refusal",
    "newer-major": "refusal",
    "no-script": "refusal",
}
"""Every diagnostic code of Appendix A, with its kind."""


@dataclass
class Part:
    """An entry the document carries without interpreting it: an origin, an extension, a snapshot,
    an unknown or a damaged entry (§16)."""

    path: str
    data: bytes
    damaged: bool = False

    @property
    def sha256(self) -> str:
        return hashlib.sha256(self.data).hexdigest()

    @property
    def size(self) -> int:
        return len(self.data)


@dataclass
class Document:
    """One screenplay and everything that belongs to it.

    ``script``, ``notes``, ``revisions`` and ``production`` are JSON values as the parts hold them,
    unknown members included, in the order they were read.
    """

    script: dict[str, Any]
    notes: dict[str, Any] | None = None
    title: str | None = None
    script_identity: str | None = None
    page_words: str | None = None
    revisions: dict[str, Any] | None = None
    production: dict[str, Any] | None = None
    manifest_extra: dict[str, Any] = field(default_factory=dict)
    """Members of the manifest this version does not define, in the order they were read."""
    parts: list[Part] = field(default_factory=list)


@dataclass
class Diagnostic:
    """A condition a reader reports (§2.4)."""

    code: str
    path: str | None = None
    thread: str | None = None
    detail: str = ""

    @property
    def kind(self) -> str:
        return DIAGNOSTIC_KINDS[self.code]

    def __str__(self) -> str:
        where = f" {self.path}" if self.path else ""
        where += f" (thread {self.thread})" if self.thread else ""
        detail = f": {self.detail}" if self.detail else ""
        return f"{self.code}{where}{detail}"


@dataclass
class ReadResult:
    """What reading a file gives: the document, or the refusal, and every condition met."""

    document: Document | None
    diagnostics: list[Diagnostic]
    refusal: Diagnostic | None = None
    read_only: bool = False

    @property
    def opened(self) -> bool:
        return self.refusal is None
