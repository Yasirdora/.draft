# SPDX-License-Identifier: Apache-2.0
import unittest

from draftformat import ijson


class ParseTests(unittest.TestCase):
    def test_values_and_member_order(self):
        value = ijson.parse(b'{"b": 1, "a": [true, false, null, "x"], "": {}}')
        self.assertEqual(list(value), ["b", "a", ""])
        self.assertEqual(value["a"], [True, False, None, "x"])

    def test_minus_zero_is_zero(self):
        self.assertEqual(ijson.parse(b"-0"), 0)

    def test_escapes_and_pairs(self):
        self.assertEqual(ijson.parse(b'"\\ud83c\\udfac \\u00e9 \\/"'), "\U0001F3AC \u00e9 /")

    def test_rejects(self):
        for bad in (
            b'{"a": 1, "a": 2}',
            b"1.5",
            b"1e3",
            b"9007199254740992",
            b"-9007199254740992",
            b'"\\ud800"',
            b'"\\udc00"',
            b'"\\ud800\\u0041"',
            b"\xef\xbb\xbf{}",
            b"{} x",
            b'"a\x01b"',
            b"[1,]",
            b"01",
            b"-",
            b"",
            b"\xc0\xaf",
            b"\xed\xa0\x80",
            b"\x0c1",
        ):
            with self.subTest(bad=bad), self.assertRaises(ijson.JSONError):
                ijson.parse(bad)

    def test_depth(self):
        ijson.parse(b"[" * 64 + b"]" * 64)
        with self.assertRaises(ijson.JSONError):
            ijson.parse(b"[" * 65 + b"]" * 65)
        with self.assertRaises(ijson.JSONError):
            ijson.parse(b"[" * 64 + b"1" + b"]" * 64)

    def test_largest_integers(self):
        self.assertEqual(ijson.parse(b"[9007199254740991, -9007199254740991]"), [2**53 - 1, -(2**53 - 1)])


class WriteTests(unittest.TestCase):
    def test_canonical_layout(self):
        value = {"b": 1, "a": [True, None, {}], "c": {"d": []}}
        self.assertEqual(
            ijson.canonical(value),
            '{\n  "b": 1,\n  "a": [\n    true,\n    null,\n    {}\n  ],\n  "c": {\n    "d": []\n  }\n}\n',
        )

    def test_string_escapes_follow_json_stringify(self):
        self.assertEqual(ijson.quote('q"\\\b\f\n\r\t\x01\x1f\u2028\u00e9/'), '"q\\"\\\\\\b\\f\\n\\r\\t\\u0001\\u001f\u2028\u00e9/"')

    def test_booleans_are_not_integers(self):
        self.assertEqual(ijson.canonical([True, 1]), "[\n  true,\n  1\n]\n")
        self.assertNotEqual(ijson.fingerprint_form([True]), ijson.fingerprint_form([1]))

    def test_fingerprint_sorts_by_utf16_units(self):
        # By code point U+FFFF would come after U+1F600; by UTF-16 units D83D comes before FFFF.
        value = {"\uffff": 1, "\U0001F600": 2, "a": 3}
        self.assertEqual(ijson.fingerprint_form(value).decode(), '{"a":3,"\U0001F600":2,"\uffff":1}')

    def test_rejects_what_the_format_cannot_hold(self):
        for bad in (1.5, 2**53, object()):
            with self.subTest(bad=bad), self.assertRaises((TypeError, ValueError)):
                ijson.canonical(bad)
        with self.assertRaises(UnicodeEncodeError):
            ijson.canonical_bytes("\ud800")

    def test_round_trip(self):
        source = '{\n  "x": [\n    "\\u0000",\n    -5\n  ]\n}\n'
        self.assertEqual(ijson.canonical(ijson.parse(source.encode())), source)


if __name__ == "__main__":
    unittest.main()
