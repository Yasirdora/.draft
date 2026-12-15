# SPDX-License-Identifier: Apache-2.0
"""The canonical writer, the Fountain rendition, and reading back what was written."""

import io
import os
import tempfile
import unittest
import zipfile
from pathlib import Path

import draftformat
from draftformat import Document, Part, WriteError, fountain, ijson, write_draft

KETTLE = "The kettle screams. Mara doesn’t move."
CONFORMANCE = Path(__file__).resolve().parents[2] / "conformance"


def document(**changes):
    script = {
        "titlePage": [{"key": "Title", "text": "The Kettle"}],
        "elements": [
            {"id": "1", "type": "scene", "text": "INT. KITCHEN - NIGHT", "sceneNumber": "1"},
            {"id": "2", "type": "action", "text": KETTLE},
        ],
        "nextId": "3",
    }
    notes = {
        "threads": [{"id": "1", "anchor": {"element": "2", "start": 20, "end": 37},
                     "messages": [{"id": "2", "text": "Too still?"}]}],
        "nextId": "3",
    }
    fields = {"script": script, "notes": notes, "title": "The Kettle"}
    fields.update(changes)
    return Document(**fields)


def entries(data):
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        return {i.filename: z.read(i) for i in z.infolist()}


class WriterTests(unittest.TestCase):
    def test_deterministic_and_readable(self):
        first = write_draft(document())
        self.assertEqual(first, write_draft(document()))
        self.assertTrue(draftformat.has_draft_magic(first[:70]))
        self.assertTrue(draftformat.is_draft(first))
        result = draftformat.read_draft(first)
        self.assertEqual(result.diagnostics, [])
        anchor = result.document.notes["threads"][0]["anchor"]
        self.assertEqual(anchor["quote"], "Mara doesn’t move")
        self.assertEqual(list(anchor), ["element", "start", "end", "quote", "prefix", "suffix"])

    def test_version_follows_the_members_it_uses(self):
        def version(doc):
            return ijson.parse(entries(write_draft(doc))["manifest.json"])["version"]

        self.assertEqual(version(document()), "1.0")
        self.assertEqual(version(document(page_words="de")), "1.1")
        self.assertEqual(version(document(script_identity="1f5b3e7a-2c4d-4e6f-8a9b-0c1d2e3f4a5b")), "1.1")
        for bad in (dict(page_words="en"), dict(script_identity="not-a-uuid")):
            with self.subTest(bad=bad), self.assertRaises(WriteError):
                write_draft(document(**bad))

    def test_runs_are_canonical(self):
        doc = document()
        doc.script["elements"][1]["runs"] = [
            {"start": 0, "end": 3, "styles": ["Italic", "Bold"]},
            {"start": 3, "end": 10, "styles": ["Bold", "Italic"]},
            {"start": 11, "end": 12, "styles": []},
            {"start": 12, "end": 14, "styles": [], "highlight": "yellow"},
        ]
        script = ijson.parse(entries(write_draft(doc))["script.json"])
        self.assertEqual(script["elements"][1]["runs"], [
            {"start": 0, "end": 10, "styles": ["Bold", "Italic"]},
            {"start": 12, "end": 14, "styles": [], "highlight": "yellow"},
        ])

    def test_unknown_members_follow_known_ones_in_read_order(self):
        doc = document()
        doc.script["elements"][1] = {"z": 1, "text": KETTLE, "id": "2", "a": 2, "type": "action"}
        text = entries(write_draft(doc))["script.json"].decode()
        self.assertLess(text.index('"type"'), text.index('"z"'))
        self.assertLess(text.index('"z"'), text.index('"a"'))

    def test_carried_parts(self):
        doc = document(parts=[
            Part("script.json", b"not json", damaged=True),
            Part("damaged/script.json", b"older", damaged=False),
            Part("ext/com.example/b", b"b"),
            Part("origin/source.fdx", b"<FinalDraft/>"),
            Part("history/prepared.json", b"{}"),
            Part("Zeta", b"z"),
        ])
        names = list(entries(write_draft(doc)))
        self.assertEqual(names, [
            "mimetype", "manifest.json", "script.json", "notes.json", "script.fountain",
            "history/prepared.json", "origin/source.fdx", "Zeta", "damaged/damaged/script.json",
            "damaged/script.json", "ext/com.example/b",
        ])

    def test_refuses_what_it_cannot_write(self):
        for parts in ([Part("../x", b"")], [Part("ext/a", b""), Part("EXT/A", b"")], [Part("script.json", b"{}")]):
            with self.subTest(parts=parts), self.assertRaises(WriteError):
                write_draft(document(parts=parts))
        doc = document()
        doc.script["nextId"] = "2"
        with self.assertRaises(WriteError):
            write_draft(doc)
        doc = document()
        doc.notes["threads"][0]["anchor"]["end"] = 99
        with self.assertRaises(WriteError):
            write_draft(doc)

    def test_write_file_replaces_in_one_step(self):
        with tempfile.TemporaryDirectory() as folder:
            path = os.path.join(folder, "The Kettle.draft")
            Path(path).write_bytes(b"old")
            draftformat.write_file(path, document())
            self.assertEqual(os.listdir(folder), ["The Kettle.draft"])
            self.assertTrue(draftformat.read_file(path).opened)


class FountainTests(unittest.TestCase):
    def test_round_trip_of_what_fountain_can_hold(self):
        script = {
            "titlePage": [{"key": "Title", "text": "The Kettle"}, {"key": "Author", "text": "Sam Okafor"}],
            "elements": [
                {"id": "1", "type": "scene", "text": "INT. KITCHEN - NIGHT", "sceneNumber": "12A"},
                {"id": "2", "type": "action", "text": "The kettle *screams*. Mara_waits.",
                 "runs": [{"start": 4, "end": 10, "styles": ["Bold", "Underline"]}]},
                {"id": "3", "type": "character", "text": "MARA", "dual": True},
                {"id": "4", "type": "parenthetical", "text": "(quietly)"},
                {"id": "5", "type": "dialogue", "text": "Not yet.\n\nNot ever."},
                {"id": "6", "type": "transition", "text": "CUT TO:"},
                {"id": "7", "type": "scene", "text": "the garden"},
                {"id": "8", "type": "action", "text": "BANG."},
                {"id": "9", "type": "centered", "text": "THE END"},
                {"id": "a", "type": "lyrics", "text": "La la"},
                {"id": "b", "type": "section", "text": "Act two", "depth": 2},
                {"id": "c", "type": "synopsis", "text": "Things change."},
                {"id": "d", "type": "pagebreak", "text": ""},
                {"id": "e", "type": "transition", "text": "Smash to black"},
            ],
            "nextId": "f",
        }
        rendition = fountain.render(script)
        back = fountain.parse(rendition)
        self.assertEqual(back["titlePage"], script["titlePage"])
        for original, parsed in zip(script["elements"], back["elements"], strict=True):
            with self.subTest(element=original["id"]):
                self.assertEqual(parsed["type"], original["type"])
                self.assertEqual(parsed["text"], original["text"])
                for name in ("runs", "dual", "sceneNumber", "depth"):
                    self.assertEqual(parsed.get(name), original.get(name))

    def test_notes_are_rendered_and_left_out_when_parsed(self):
        doc = document()
        rendition = fountain.render(doc.script, doc.notes)
        self.assertIn("[[Too still?]]", rendition)
        self.assertNotIn("Too still", ijson.canonical(fountain.parse(rendition)))


class SuiteTests(unittest.TestCase):
    def test_conformance_suite_passes(self):
        from draftformat.conformance import run_suite

        out = io.StringIO()
        self.assertTrue(run_suite(CONFORMANCE, out=out), out.getvalue())

    def test_every_opened_case_survives_write_read_write(self):
        for path in sorted((CONFORMANCE / "read").glob("*.draft")):
            result = draftformat.read_file(path)
            if not result.opened:
                continue
            with self.subTest(case=path.name):
                first = write_draft(result.document)
                again = draftformat.read_draft(first)
                self.assertEqual(ijson.fingerprint_form(again.document.script),
                                 ijson.fingerprint_form(result.document.script))
                self.assertEqual(write_draft(again.document), first)
                damaged = {p.path for p in result.document.parts if p.damaged}
                for d in again.diagnostics:
                    self.assertIn(d.code, ("part-damaged", "state-contradiction"))
                    self.assertTrue(d.code == "state-contradiction" or d.path in damaged)


if __name__ == "__main__":
    unittest.main()
