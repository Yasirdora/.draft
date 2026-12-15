# SPDX-License-Identifier: Apache-2.0
"""Recognising a ``.draft`` file by its bytes (§18, [RCG-1])."""

from __future__ import annotations

from .model import MEDIA_TYPE
from .zipfmt import entry_names

__all__ = ["is_draft", "has_draft_magic"]

_MARKERS = ("mimetype", "manifest.json", "script.json")


def is_draft(data: bytes) -> bool:
    """Whether ``data`` is a ``.draft`` file: a ZIP archive that holds an entry named ``mimetype``,
    ``manifest.json`` or ``script.json``. Never by its name: other software uses ``.draft`` too."""
    if not data.startswith(b"PK\x03\x04"):
        return False
    return any(name in _MARKERS for name in entry_names(data))


def has_draft_magic(head: bytes) -> bool:
    """Whether the first 70 bytes are those a conforming writer writes (the ``file(1)`` rule of §18).

    A file can be a ``.draft`` file without them; use :func:`is_draft` to decide.
    """
    return head[:4] == b"PK\x03\x04" and head[30:38] == b"mimetype" and head[38:70] == MEDIA_TYPE
