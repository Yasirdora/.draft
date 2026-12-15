# SPDX-License-Identifier: Apache-2.0
"""What docs/implementers-guide.md tells implementers, checked."""

import hashlib
import importlib.util
import io
import json
import unittest
import zipfile
from pathlib import Path

from draftformat import ijson, read_draft, zipfmt

ROOT = Path(__file__).resolve().parents[2]


def load_minimal_writer():
    spec = importlib.util.spec_from_file_location("minimal_writer", ROOT / "examples" / "minimal_writer.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def json_vectors():
    return ijson.parse((ROOT / "conformance" / "vectors" / "json.json").read_bytes())["valid"]


class GuideTests(unittest.TestCase):
    def test_json_dumps_writes_the_canonical_form(self):
        for vector in json_vectors():
            value = ijson.parse(bytes.fromhex(vector["utf8Hex"]))
            self.assertEqual(json.dumps(value, indent=2, ensure_ascii=False) + "\n", vector["canonical"])

    def test_sort_keys_differs_from_jcs_only_by_utf16_order(self):
        value = {"\uffff": 1, "\U0001F600": 2}
        by_code_point = json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
        self.assertNotEqual(by_code_point.encode(), ijson.fingerprint_form(value))
        for vector in json_vectors():
            value = ijson.parse(bytes.fromhex(vector["utf8Hex"]))
            self.assertEqual(load_minimal_writer().fingerprint(value),
                             hashlib.sha256(ijson.fingerprint_form(value)).hexdigest())

    def test_zipfile_differs_from_det1_only_in_external_attributes(self):
        entries = [("mimetype", b"application/vnd.edraft.draft+zip"), ("ext/x/\u00e9t\u00e9", b"x"), ("b", b"")]
        buffer = io.BytesIO()
        with zipfile.ZipFile(buffer, "w", zipfile.ZIP_STORED) as archive:
            for name, data in entries:
                info = zipfile.ZipInfo(name, date_time=(1980, 1, 1, 0, 0, 0))
                info.create_system = 0
                archive.writestr(info, data)
        ours = zipfmt.write_archive(entries)
        theirs = bytearray(buffer.getvalue())
        self.assertNotEqual(bytes(theirs), ours)  # zipfile records Unix permissions; [DET-1] wants 0
        at = theirs.find(b"PK\x01\x02")
        while at >= 0:
            theirs[at + 38 : at + 42] = b"\0\0\0\0"  # external file attributes
            at = theirs.find(b"PK\x01\x02", at + 46)
        self.assertEqual(bytes(theirs), ours)

    def test_python_json_accepts_what_json1_forbids(self):
        for data in [b'{"a": 1, "a": 2}', b'"\\ud800"', b"1.0", b"1e2", b"9007199254740993", b"NaN",
                     b'\xef\xbb\xbf{"a": 1}']:
            json.loads(data)  # the general parser takes it ...
            with self.assertRaises(ijson.JSONError, msg=data):
                ijson.parse(data)  # ... a strict one does not
        self.assertEqual(json.loads(b'{"a": 1, "a": 2}'), {"a": 2})
        with self.assertRaises(RecursionError):
            json.loads("[" * 100_000 + "]" * 100_000)

    def test_space_is_not_isspace(self):
        from draftformat.text import is_space_unit
        for ch in "\x1c\x1d\x1e\x1f\x85﻿":
            self.assertNotEqual(ch.isspace(), is_space_unit(ord(ch)), hex(ord(ch)))
        self.assertEqual("aaa".count("aa"), 1)  # str.count does not count overlapping occurrences

    def test_zipfile_names_without_bit_11_read_back_as_utf8(self):
        name = "scène.json"
        buffer = io.BytesIO()
        with zipfile.ZipFile(buffer, "w") as archive:
            archive.writestr(zipfile.ZipInfo(name, date_time=(1980, 1, 1, 0, 0, 0)), b"x")
        raw = bytearray(buffer.getvalue())
        for signature, flags_at in ((b"PK\x03\x04", 6), (b"PK\x01\x02", 8)):  # clear bit 11, as some tools write
            at = raw.find(signature)
            raw[at + flags_at + 1] &= 0xF7  # bit 11 of the little-endian flags is 0x08 in the high byte
        with zipfile.ZipFile(io.BytesIO(bytes(raw))) as archive:
            info = archive.infolist()[0]
            self.assertFalse(info.flag_bits & 0x800)
            self.assertNotEqual(info.filename, name)  # read as code page 437
            self.assertEqual(info.filename.encode("cp437").decode("utf-8"), name)

    def test_minimal_writer_writes_a_clean_file(self):
        data = load_minimal_writer().write_draft("T", [("scene", "INT. A - DAY"), ("action", "\U0001F3AC")], "w", "1")
        result = read_draft(data)
        self.assertTrue(result.opened)
        self.assertEqual(result.diagnostics, [])


if __name__ == "__main__":
    unittest.main()
