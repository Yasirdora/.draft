# SPDX-License-Identifier: Apache-2.0
"""Reference implementation of the Draft Screenplay Format, version 1.1.

A Reader and a canonical Writer of ``.draft`` files, with converters to and from Final Draft and
Fountain (:mod:`draftformat.convert`), written from the specification
(https://github.com/Yasirdora/.draft/blob/main/spec/draft-1.1.md) with the Python standard
library only.

    >>> import draftformat
    >>> result = draftformat.read_file("The Kettle.draft")
    >>> result.opened, [str(d) for d in result.diagnostics]
    (True, [])
    >>> data = draftformat.write_draft(result.document)
"""

__version__ = "0.2.0"

from .model import MEDIA_TYPE, SPEC_VERSION, Diagnostic, Document, Part, ReadResult  # noqa: E402
from .reader import read_draft, read_file  # noqa: E402
from .recognise import has_draft_magic, is_draft  # noqa: E402
from .writer import WriteError, write_draft, write_file  # noqa: E402

__all__ = [
    "__version__",
    "MEDIA_TYPE",
    "SPEC_VERSION",
    "Diagnostic",
    "Document",
    "Part",
    "ReadResult",
    "WriteError",
    "read_draft",
    "read_file",
    "write_draft",
    "write_file",
    "is_draft",
    "has_draft_magic",
]
