# SPDX-License-Identifier: Apache-2.0
import unittest

from draftformat.anchors import context, refind, refresh
from draftformat.text import Units, from_utf16, to_utf16, utf16_length

KETTLE = "The kettle screams. Mara doesn’t move."


class TextTests(unittest.TestCase):
    def test_lengths(self):
        self.assertEqual(utf16_length("abc"), 3)
        self.assertEqual(utf16_length("\U0001F3AC"), 2)
        self.assertEqual(utf16_length("a\U0001F3ACb"), 4)

    def test_conversions(self):
        text = "a\U0001F3ACb"
        self.assertEqual([to_utf16(text, i) for i in range(4)], [0, 1, 3, 4])
        self.assertEqual([from_utf16(text, o) for o in range(5)], [0, 1, 2, 2, 3])

    def test_units(self):
        units = Units("a\U0001F3ACb")
        self.assertEqual(len(units), 4)
        self.assertTrue(units.splits_pair(2))
        self.assertFalse(units.splits_pair(1))
        self.assertEqual(units.slice(1, 3), "\U0001F3AC")
        self.assertTrue(units.equals(3, 4, "b"))
        self.assertFalse(units.equals(3, 9, "b"))

    def test_occurrences_overlap(self):
        self.assertEqual(Units("aaaa").occurrences("aa", 5), [0, 1, 2])
        self.assertEqual(Units("aaaa").occurrences("aa", 2), [0, 1])
        # A match at an odd byte offset is not a match of units.
        self.assertEqual(Units("Ā\u0001").occurrences("\u0001", 5), [1])


class ContextTests(unittest.TestCase):
    def test_whole_words_within_sixteen_units(self):
        self.assertEqual(context(KETTLE, 20, 37), ("kettle screams. ", "."))
        self.assertEqual(context("The quick brown foxes jump over it", 22, 26), ("brown foxes ", " over it"))
        self.assertEqual(context("Unbroken", 2, 4), ("Un", "oken"))

    def test_counts_utf16_units(self):
        text = "\U0001F3AC" * 10 + " go"
        # 16 units back is the middle of the emoji run: that part-word and the space are left out.
        self.assertEqual(context(text, 21, 23), ("", ""))
        self.assertEqual(context(text, 20, 23), ("", ""))
        self.assertEqual(context("ab " + text, 23, 26), ("", ""))

    def test_rejects_out_of_range(self):
        with self.assertRaises(ValueError):
            context("abc", 2, 9)

    def test_refresh(self):
        anchor = {"element": "2", "start": 20, "end": 37}
        refresh(anchor, KETTLE)
        self.assertEqual(anchor["quote"], "Mara doesn’t move")
        self.assertEqual((anchor["prefix"], anchor["suffix"]), ("kettle screams. ", "."))


def _thread(**anchor):
    return {"id": "1", "anchor": {"element": "2", **anchor}, "messages": [{"id": "2", "text": "note"}]}


WORDS = {"start": 20, "end": 37, "quote": "Mara doesn’t move", "prefix": "kettle screams. ", "suffix": "."}


class RefindTests(unittest.TestCase):
    def run_refind(self, elements, thread, trusted=True):
        changes = refind(elements, [thread], ids_trusted=trusted)
        return [(c.code, c.thread) for c in changes], thread.get("anchor")

    def test_holds(self):
        changes, anchor = self.run_refind([{"id": "2", "text": KETTLE}], _thread(**WORDS))
        self.assertEqual(changes, [])
        self.assertEqual(anchor["start"], 20)

    def test_whole_element_anchor_holds(self):
        changes, anchor = self.run_refind([{"id": "2", "text": "anything"}], _thread())
        self.assertEqual(changes, [])
        self.assertEqual(anchor, {"element": "2"})

    def test_moves_within_its_element_silently(self):
        changes, anchor = self.run_refind([{"id": "2", "text": "Steam. " + KETTLE}], _thread(**WORDS))
        self.assertEqual(changes, [])
        self.assertEqual((anchor["start"], anchor["end"]), (27, 44))

    def test_words_changed_keeps_position_clamped(self):
        changes, anchor = self.run_refind([{"id": "2", "text": "The kettle screams. Mara runs."}], _thread(**WORDS))
        self.assertEqual(changes, [("anchor-words-changed", "1")])
        self.assertEqual((anchor["start"], anchor["end"]), (20, 30))

    def test_twice_in_its_element_is_not_found(self):
        changes, _ = self.run_refind([{"id": "2", "text": "X " + KETTLE + " " + KETTLE}], _thread(**WORDS))
        self.assertEqual(changes, [("anchor-words-changed", "1")])

    def test_moves_to_another_element(self):
        elements = [{"id": "1", "text": "INT. KITCHEN"}, {"id": "z9", "text": "Later. " + KETTLE}]
        changes, anchor = self.run_refind(elements, _thread(**WORDS))
        self.assertEqual(changes, [("anchor-moved", "1")])
        self.assertEqual((anchor["element"], anchor["start"], anchor["end"]), ("z9", 27, 44))

    def test_detaches_when_not_found_once(self):
        elements = [{"id": "1", "text": KETTLE}, {"id": "3", "text": KETTLE}]
        thread = _thread(**WORDS)
        changes, anchor = self.run_refind(elements, thread)
        self.assertEqual(changes, [("anchor-detached", "1")])
        self.assertIsNone(anchor)
        self.assertEqual(thread["messages"][0]["text"], "note")

    def test_untrusted_ids_search_the_whole_script(self):
        changes, anchor = self.run_refind([{"id": "2", "text": "Other words."}, {"id": "5", "text": KETTLE}],
                                          _thread(**WORDS), trusted=False)
        self.assertEqual(changes, [("anchor-moved", "1")])
        self.assertEqual(anchor["element"], "5")
        changes, anchor = self.run_refind([{"id": "2", "text": KETTLE}], _thread(), trusted=False)
        self.assertEqual(changes, [("anchor-detached", "1")])


if __name__ == "__main__":
    unittest.main()
