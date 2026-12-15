# SPDX-License-Identifier: Apache-2.0
"""Converting ``.draft`` documents to and from Final Draft (``.fdx``) and Fountain.

Every conversion returns what it left out, as a list of :class:`Loss` ([CONF-1], [REC-5]).
docs/conversions.md describes each direction and every loss.

    >>> from draftformat import convert, read_file, write_file
    >>> imported = convert.import_file("The Kettle.fdx")
    >>> write_file("The Kettle.draft", imported.document)
    >>> [str(loss) for loss in imported.losses]
    []
    >>> losses = convert.export_file(read_file("The Kettle.draft").document, "The Kettle.fountain")
"""

from __future__ import annotations

import os

from ..model import Document
from ._common import ConversionError, Exported, Imported, Loss
from .fdx import export_fdx, import_fdx
from .fountain import export_fountain, import_fountain

__all__ = [
    "ConversionError",
    "Exported",
    "Imported",
    "Loss",
    "export_fdx",
    "export_file",
    "export_fountain",
    "format_of",
    "import_fdx",
    "import_file",
    "import_fountain",
]

_FORMATS = {".fdx": "fdx", ".fountain": "fountain"}


def format_of(path: str | os.PathLike[str]) -> str:
    """``"fdx"`` or ``"fountain"``, by the file's extension."""
    extension = os.path.splitext(os.fspath(path))[1].lower()
    if extension not in _FORMATS:
        raise ConversionError(f"{os.fspath(path)}: the extension must be .fdx or .fountain")
    return _FORMATS[extension]


def import_file(path: str | os.PathLike[str], *, origin: bool = True) -> Imported:
    """A document from an ``.fdx`` or ``.fountain`` file, and what the conversion left out."""
    kind = format_of(path)
    with open(path, "rb") as file:
        data = file.read(64 * 1024 * 1024 + 1)
    return import_fdx(data, origin=origin) if kind == "fdx" else import_fountain(data, origin=origin)


def export_file(document: Document, path: str | os.PathLike[str]) -> list[Loss]:
    """Write the document as an ``.fdx`` or ``.fountain`` file; return what it left out."""
    kind = format_of(path)
    exported = export_fdx(document) if kind == "fdx" else export_fountain(document)
    with open(path, "wb") as file:
        file.write(exported.data)
    return exported.losses
