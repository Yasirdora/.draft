# SPDX-License-Identifier: CC0-1.0
"""A complete Writer of .draft files in the Python standard library, and nothing else.

    python examples/minimal_writer.py out.draft

It writes a valid file — container, manifest, script.json — and no more: no notes, no Fountain
rendition (a Writer that is not canonical may leave script.fountain out, [FTN-1]). Copy it as the
starting point of an exporter. The implementer's guide (docs/implementers-guide.md) explains
each step.
"""

import hashlib
import io
import json
import sys
import zipfile

MEDIA_TYPE = b"application/vnd.edraft.draft+zip"


def canonical(value):
    """The canonical form of [JSON-3], for values whose members are already in Appendix B order."""
    return (json.dumps(value, indent=2, ensure_ascii=False) + "\n").encode("utf-8")


def fingerprint(value):
    """SHA-256 of the fingerprint form of [JSON-4] (RFC 8785, for integers and strings)."""
    def jcs(v):
        if isinstance(v, dict):
            names = sorted(v, key=lambda name: name.encode("utf-16-be"))  # UTF-16 order, not code points
            return "{" + ",".join(json.dumps(n, ensure_ascii=False) + ":" + jcs(v[n]) for n in names) + "}"
        if isinstance(v, list):
            return "[" + ",".join(jcs(item) for item in v) + "]"
        return json.dumps(v, ensure_ascii=False)
    return hashlib.sha256(jcs(value).encode("utf-8")).hexdigest()


def write_draft(title, elements, writer_name, writer_version):
    """``elements`` is a list of (type, text) pairs, such as ("scene", "INT. KITCHEN - NIGHT")."""
    script = {
        "titlePage": [{"key": "Title", "text": title}],
        "elements": [{"id": str(n + 1), "type": t, "text": text} for n, (t, text) in enumerate(elements)],
        "nextId": str(len(elements) + 1),  # ids 1..9 are already base-36 numerals; see §12.2 for more
    }
    parts = [("script.json", canonical(script))]
    manifest = {
        "format": "draft",
        "version": "1.0",
        "minReader": "1.0",
        "writer": {"name": writer_name, "version": writer_version},
        "title": title,
        "parts": [{"path": p, "sha256": hashlib.sha256(d).hexdigest(), "size": len(d)} for p, d in parts],
        "fingerprints": {"script": fingerprint(script)},
    }

    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_STORED) as archive:
        for name, data in [("mimetype", MEDIA_TYPE), ("manifest.json", canonical(manifest))] + parts:
            info = zipfile.ZipInfo(name, date_time=(1980, 1, 1, 0, 0, 0))  # no clock in the file
            info.create_system = 0
            archive.writestr(info, data)
    return buffer.getvalue()


if __name__ == "__main__":
    data = write_draft(
        "The Kettle",
        [("scene", "INT. KITCHEN - NIGHT"), ("action", "The kettle screams. Mara doesn’t move."),
         ("character", "MARA"), ("dialogue", "Not yet.")],
        "minimal_writer.py", "1",
    )
    with open(sys.argv[1] if len(sys.argv) > 1 else "minimal.draft", "wb") as file:
        file.write(data)
