# SPDX-License-Identifier: Apache-2.0
"""The ZIP layer and the reader's handling of damaged and unusual archives."""

import hashlib
import io
import struct
import unittest
import zipfile

import draftformat
from draftformat import ijson, zipfmt
from draftformat.model import MEDIA_TYPE

SCRIPT = {"titlePage": [], "elements": [{"id": "1", "type": "action", "text": "Quiet."}], "nextId": "2"}


def manifest_for(parts):
    return {
        "format": "draft", "version": "1.0", "minReader": "1.0",
        "writer": {"name": "test", "version": "1"},
        "parts": [{"path": n, "sha256": hashlib.sha256(d).hexdigest(), "size": len(d)} for n, d in parts],
        "fingerprints": {"script": "0" * 64},
    }


def archive(entries, *, compression=zipfile.ZIP_STORED, with_manifest=True, listed=None):
    """A ZIP made with Python's zipfile module: an independent writer.

    ``listed`` replaces the bytes the manifest describes for some parts, to fake an outside edit.
    """
    parts = [(n, d) for n, d in entries if n not in ("mimetype", "manifest.json")]
    described = [(n, (listed or {}).get(n, d)) for n, d in parts]
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", compression) as z:
        z.writestr(zipfile.ZipInfo("mimetype"), MEDIA_TYPE)
        if with_manifest:
            z.writestr("manifest.json", ijson.canonical_bytes(manifest_for(described)))
        for name, data in parts:
            z.writestr(name, data)
    return buffer.getvalue()


def codes(result):
    return sorted((d.code, d.path) for d in result.diagnostics)


class WriteArchiveTests(unittest.TestCase):
    def test_deterministic_headers(self):
        data = zipfmt.write_archive([("mimetype", MEDIA_TYPE), ("été.txt", b"x"), ("a", b"")])
        self.assertTrue(draftformat.has_draft_magic(data[:70]))
        signature, needed, flags, method, time, date = struct.unpack_from("<IHHHHH", data, 0)
        self.assertEqual((needed, flags, method, time, date), (20, 0, 0, 0, 0x21))
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            self.assertIsNone(z.testzip())
            infos = z.infolist()
            self.assertEqual([i.filename for i in infos], ["mimetype", "été.txt", "a"])
            self.assertEqual([i.flag_bits for i in infos], [0, 0x0800, 0])
            self.assertEqual([i.date_time for i in infos], [(1980, 1, 1, 0, 0, 0)] * 3)
            self.assertEqual({(i.create_version, i.extract_version, i.external_attr) for i in infos}, {(20, 20, 0)})
            self.assertEqual(z.comment, b"")


class ReadArchiveTests(unittest.TestCase):
    def test_damage_kinds(self):
        buffer = io.BytesIO()
        with zipfile.ZipFile(buffer, "w") as z:
            z.writestr("stored", b"hello")
            z.writestr("bomb", b"\0" * 1_000_000, compress_type=zipfile.ZIP_DEFLATED)
            z.writestr("bzip2", b"hello", compress_type=zipfile.ZIP_BZIP2)
            z.writestr("bad-crc", b"hello")
        data = bytearray(buffer.getvalue())
        at = data.rfind(b"hello")  # the last entry's stored data
        data[at] ^= 0xFF
        entries = zipfmt.read_archive(bytes(data)).entries
        self.assertEqual(entries[0].data, b"hello")
        self.assertIn("ratio", entries[1].damage)
        self.assertIn("method", entries[2].damage)
        self.assertIn("CRC", entries[3].damage)
        self.assertEqual(entries[3].bytes_to_keep, bytes(data[at:at + 5]))

    def test_declared_size_is_not_trusted(self):
        buffer = io.BytesIO()
        with zipfile.ZipFile(buffer, "w") as z:
            z.writestr("x", b"a" * 1000, compress_type=zipfile.ZIP_DEFLATED)
        data = bytearray(buffer.getvalue())
        directory = data.find(b"PK\x01\x02")
        struct.pack_into("<I", data, directory + 24, 10)  # declare 10 bytes; it inflates to 1000
        entry = zipfmt.read_archive(bytes(data)).entries[0]
        self.assertIsNotNone(entry.damage)

    def test_local_header_recovery_with_data_descriptors(self):
        class Stream(io.BytesIO):
            def seekable(self):
                return False

        stream = Stream()
        with zipfile.ZipFile(stream, "w", zipfile.ZIP_DEFLATED) as z:
            z.writestr("script.json", b'{"a": 1}')
            z.writestr("notes.json", b"{}")
        whole = stream.getvalue()
        cut = whole[: whole.find(b"PK\x01\x02")]
        result = zipfmt.read_archive(cut)
        self.assertTrue(result.directory_damaged)
        self.assertEqual([(e.name, e.data) for e in result.entries], [("script.json", b'{"a": 1}'), ("notes.json", b"{}")])
        with self.assertRaises(zipfmt.Refusal):
            zipfmt.read_archive(cut, local_header_recovery=False)

    def test_entry_count_limit(self):
        data = zipfmt.write_archive([(f"ext/x/{n}", b"") for n in range(513)])
        with self.assertRaises(zipfmt.Refusal) as caught:
            zipfmt.read_archive(data)
        self.assertEqual(caught.exception.code, "over-limits")

    def test_zip64_is_refused(self):
        data = bytearray(zipfmt.write_archive([("mimetype", MEDIA_TYPE)]))
        struct.pack_into("<HH", data, len(data) - 22 + 8, 0xFFFF, 0xFFFF)
        with self.assertRaises(zipfmt.Refusal) as caught:
            zipfmt.read_archive(bytes(data))
        self.assertEqual(caught.exception.code, "not-a-draft")


class ReaderTests(unittest.TestCase):
    def test_invalid_names_are_carried_under_damaged(self):
        # Built with this package's writer: zipfile on Windows would turn the backslash into a slash.
        parts = [("script.json", ijson.canonical_bytes(SCRIPT)), ("a\\b", b"1"), ("C:x", b"2"),
                 ("ext/./x", b"3"), ("ext/x\x01", b"4"), ("damaged/entry-6", b"5")]
        data = zipfmt.write_archive([("mimetype", MEDIA_TYPE),
                                     ("manifest.json", ijson.canonical_bytes(manifest_for(parts)))] + parts)
        result = draftformat.read_draft(data)
        self.assertTrue(result.opened)
        self.assertEqual(codes(result), [
            ("invalid-entry-name", "damaged/damaged/entry-6"),  # damaged/entry-6 is taken
            ("invalid-entry-name", "damaged/entry-3"),
            ("invalid-entry-name", "damaged/entry-4"),
            ("invalid-entry-name", "damaged/entry-5"),
        ])
        names = {p.path: (p.data, p.damaged) for p in result.document.parts}
        self.assertEqual(names["damaged/entry-6"], (b"5", False))
        self.assertEqual(names["damaged/damaged/entry-6"], (b"4", True))
        self.assertEqual(names["damaged/entry-3"], (b"1", True))

    def test_mimetype_not_first(self):
        script = ijson.canonical_bytes(SCRIPT)
        buffer = io.BytesIO()
        with zipfile.ZipFile(buffer, "w") as z:
            z.writestr("script.json", script)
            z.writestr("mimetype", MEDIA_TYPE)
        result = draftformat.read_draft(buffer.getvalue())
        self.assertEqual(codes(result), [("manifest-unreadable", None), ("mimetype-wrong", None)])
        self.assertEqual(result.document.parts, [])

    def test_unknown_production_data_is_carried(self):
        script = ijson.canonical_bytes(SCRIPT)
        production = b'{"state": "shooting"}'
        result = draftformat.read_draft(archive([("script.json", script), ("production.json", production)]))
        self.assertEqual(codes(result), [])
        self.assertIsNone(result.document.production)
        self.assertEqual([(p.path, p.data, p.damaged) for p in result.document.parts],
                         [("production.json", production, False)])

    def test_issued_without_revisions(self):
        script = ijson.canonical_bytes(SCRIPT)
        result = draftformat.read_draft(archive([("script.json", script), ("production.json", b'{"state": "issued"}')]))
        self.assertEqual(codes(result), [("state-contradiction", "production.json")])

    def test_missing_script_rebuilt_from_rendition(self):
        data = archive([("script.fountain", b"INT. HALL - DAY\n\nQuiet.\n")])
        result = draftformat.read_draft(data)
        self.assertEqual(codes(result), [("script-from-rendition", None)])
        self.assertEqual([e["type"] for e in result.document.script["elements"]], ["scene", "action"])
        refused = draftformat.read_draft(data, rendition_recovery=False)
        self.assertEqual(refused.refusal.code, "no-script")

    def test_outside_edit_on_notes(self):
        script = ijson.canonical_bytes(SCRIPT)
        notes = b'{"threads": [{"id": "1", "messages": [{"id": "2", "text": "x"}]}], "nextId": "3"}'
        data = archive([("script.json", script), ("notes.json", notes)],
                       listed={"notes.json": notes.replace(b'"x"', b'"y"')})
        result = draftformat.read_draft(data)
        self.assertEqual(codes(result), [("outside-edit", "notes.json")])
        self.assertEqual(result.document.notes["threads"][0]["messages"][0]["text"], "x")
        # Bytes changed inside the archive fail their CRC instead: the part is damaged.
        damaged = draftformat.read_draft(data.replace(b'"text": "x"', b'"text": "y"'))
        self.assertEqual(codes(damaged), [("part-damaged", "notes.json")])

    def test_lenient_note_values(self):
        script = ijson.canonical_bytes(SCRIPT)
        notes = (b'{"threads": [{"id": "1", "label": "", "messages": [{"id": "2", "text": "x", '
                 b'"colour": "magenta", "at": "yesterday"}]}], "nextId": "3"}')
        result = draftformat.read_draft(archive([("script.json", script), ("notes.json", notes)]))
        self.assertEqual(codes(result), [])
        self.assertEqual(result.document.notes["threads"][0]["messages"][0]["colour"], "magenta")

    def test_not_a_draft(self):
        for data in (b"", b"PK\x03\x04", b"%PDF-1.7\n", zipfmt.write_archive([("word/document.xml", b"<w/>")])):
            with self.subTest(data=data[:10]):
                self.assertEqual(draftformat.read_draft(data).refusal.code, "not-a-draft")


if __name__ == "__main__":
    unittest.main()
