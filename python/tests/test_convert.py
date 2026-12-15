# SPDX-License-Identifier: Apache-2.0
"""The FDX and Fountain converters (docs/conversions.md): what each direction keeps, what it
reports as lost, and how it treats untrusted input. Every script here is invented."""

from __future__ import annotations

import contextlib
import io
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from draftformat import Document, convert, read_draft, read_file, write_draft
from draftformat.__main__ import main
from draftformat.convert import _common

HERE = Path(__file__).resolve().parent
FIXTURES = HERE / "fixtures"
EXAMPLES = HERE.parent.parent / "examples"


def codes(losses: list[convert.Loss]) -> set[str]:
    return {loss.code for loss in losses}


def texts(document: Document) -> list[tuple[str, str]]:
    return [(e["type"], e["text"]) for e in document.script["elements"]]


def rich() -> Document:
    """A document using every element type, style and note detail."""
    elements = [
        {"id": "1", "type": "section", "text": "Act one", "depth": 2},
        {"id": "2", "type": "synopsis", "text": "A storm."},
        {"id": "3", "type": "scene", "text": "INT. CELLAR - NIGHT", "sceneNumber": "7B"},
        {"id": "4", "type": "action", "text": "Rain. Wind. 🌧 Then quiet.",
         "runs": [{"start": 0, "end": 5, "styles": ["Bold", "Italic"]},
                  {"start": 6, "end": 11, "styles": ["Strikeout", "AllCaps"], "highlight": "yellow"},
                  {"start": 15, "end": 19, "styles": ["HiddenText"]}]},
        {"id": "5", "type": "character", "text": "IRIS"},
        {"id": "6", "type": "parenthetical", "text": "(low)"},
        {"id": "7", "type": "dialogue", "text": "Listen.\nThere."},
        {"id": "8", "type": "character", "text": "JUNE", "dual": True},
        {"id": "9", "type": "dialogue", "text": "Nothing."},
        {"id": "a", "type": "transition", "text": "CUT TO:"},
        {"id": "b", "type": "pagebreak", "text": ""},
        {"id": "c", "type": "actbreak", "text": "ACT TWO"},
        {"id": "d", "type": "shot", "text": "CLOSE ON THE HATCH"},
        {"id": "e", "type": "general", "text": "Plain words."},
        {"id": "f", "type": "centered", "text": "THE END OF THE STORM"},
        {"id": "g", "type": "lyrics", "text": "Wind, carry me home"},
    ]
    threads = [
        {"id": "1", "anchor": {"element": "4", "start": 6, "end": 11}, "label": "Producer",
         "messages": [{"id": "2", "text": "Louder?", "by": "Pat", "role": "Producer", "colour": "blue",
                       "at": "2026-12-01T09:00:00Z"},
                      {"id": "3", "text": "Agreed.", "by": "Sam"}],
         "status": [{"state": "resolved"}]},
        {"id": "4", "anchor": {"element": "3"}, "messages": [{"id": "5", "text": "Whole heading."}]},
        {"id": "6", "anchor": {"element": "7"}, "messages": [{"id": "7", "text": "On a line of a speech."}]},
        {"id": "8", "messages": [{"id": "9", "text": "Detached."}]},
    ]
    script = {
        "titlePage": [
            {"text": "STORM CELLAR", "key": "Title", "runs": [{"start": 0, "end": 12, "styles": ["Underline"]}]},
            {"text": ""},
            {"text": "by A. N. Example", "key": "Author"},
            {"text": "Draft 3", "key": "Draft date", "alignment": "right"},
            {"text": "writer@example.com", "alignment": "left"},
        ],
        "elements": elements,
        "nextId": "h",
    }
    return Document(script=script, notes={"threads": threads, "nextId": "a"})


class FountainExport(unittest.TestCase):
    def test_export_is_the_rendition(self) -> None:
        for name in ("the-kettle", "the-kettle-issued"):
            document = read_file(EXAMPLES / f"{name}.draft").document
            exported = convert.export_fountain(document)
            self.assertEqual(exported.data, (EXAMPLES / name / "script.fountain").read_bytes())

    def test_losses(self) -> None:
        losses = convert.export_fountain(rich()).losses
        words = {str(loss) for loss in losses}
        self.assertIn("shot elements written as action", words)
        self.assertIn("general elements written as action", words)
        self.assertIn("act breaks written as centred text", words)
        self.assertIn("hidden text written as visible text", words)
        self.assertIn("highlights not converted", words)
        self.assertIn("note status (open or resolved) not converted", words)
        self.assertIn("note labels not converted", words)
        self.assertIn("notes on a line of a speech placed before the whole speech", words)
        self.assertIn("blank title-page lines not converted", words)
        self.assertEqual(codes(losses), {"type", "style", "highlight", "title-page", "note"})

    def test_production_and_extensions_reported(self) -> None:
        document = read_file(EXAMPLES / "the-kettle-issued.draft").document
        found = codes(convert.export_fountain(document).losses)
        self.assertTrue({"production", "revision-mark", "tag", "extension"} <= found)

    def test_one_line_elements_and_markup(self) -> None:
        document = Document(script={"titlePage": [], "elements": [
            {"id": "1", "type": "scene", "text": "INT. HALL\nNIGHT"},
            {"id": "2", "type": "action", "text": "She types [[ and stops."},
        ], "nextId": "3"})
        self.assertEqual(codes(convert.export_fountain(document).losses), {"line-break", "markup"})


class FountainImport(unittest.TestCase):
    def setUp(self) -> None:
        self.data = (FIXTURES / "storm-cellar.fountain").read_bytes()
        self.imported = convert.import_fountain(self.data)
        self.document = self.imported.document

    def test_elements(self) -> None:
        self.assertEqual([t for t, _ in texts(self.document)], [
            "section", "synopsis", "scene", "action", "character", "dialogue", "character", "dialogue",
            "character", "parenthetical", "dialogue", "centered", "transition", "pagebreak", "scene",
            "action", "lyrics", "character", "dialogue", "transition",
        ])
        elements = self.document.script["elements"]
        self.assertEqual([e["id"] for e in elements[:3]], ["1", "2", "3"])
        self.assertEqual(self.document.script["nextId"], "l")
        self.assertEqual(elements[2]["sceneNumber"], "1")
        self.assertEqual(elements[3]["text"], "A lantern swings. Wind rattles the hatch.")
        self.assertEqual(elements[3]["runs"], [
            {"start": 18, "end": 22, "styles": ["Bold"]},
            {"start": 35, "end": 40, "styles": ["Underline"]},
        ])
        self.assertTrue(elements[6]["dual"])
        self.assertEqual(elements[10]["text"], "One. Two.\nThree.")
        self.assertEqual(elements[17]["text"], "McCLOUD")

    def test_title_page(self) -> None:
        self.assertEqual(self.document.title, "STORM CELLAR")
        self.assertEqual(self.document.script["titlePage"][-1], {"key": "Contact", "text": "writer@example.com"})

    def test_notes(self) -> None:
        threads = self.document.notes["threads"]
        self.assertEqual([t["messages"][0]["text"] for t in threads],
                         ["Louder wind?", "Producer: is this cellar too big?", "A note at the very end."])
        self.assertEqual(threads[0]["anchor"], {"element": "4"})
        self.assertEqual(threads[1]["anchor"], {"element": "5"})
        self.assertNotIn("anchor", threads[2])
        self.assertEqual([t["id"] for t in threads], ["1", "3", "5"])
        self.assertEqual(self.document.notes["nextId"], "7")

    def test_losses_and_origin(self) -> None:
        words = {str(loss) for loss in self.imported.losses}
        self.assertEqual(words, {"boneyard passages (/* … */) left out",
                                 "notes inside a paragraph kept on the paragraph, not on words"})
        self.assertEqual([(p.path, p.data) for p in self.document.parts], [("origin/source.fountain", self.data)])
        self.assertEqual(convert.import_fountain(self.data, origin=False).document.parts, [])

    def test_writes_and_reads_back_clean(self) -> None:
        data = write_draft(self.document)
        self.assertEqual(data, write_draft(convert.import_fountain(self.data).document))
        result = read_draft(data)
        self.assertEqual(result.diagnostics, [])

    def test_round_trip(self) -> None:
        document = read_file(EXAMPLES / "the-kettle.draft").document
        again = convert.import_fountain(convert.export_fountain(document).data).document
        expected = [({"shot": "action", "general": "action", "actbreak": "centered"}.get(t, t), x)
                    for t, x in texts(document)]
        self.assertEqual(texts(again), expected)

    def test_not_utf8(self) -> None:
        with self.assertRaises(convert.ConversionError):
            convert.import_fountain(b"INT. HALL - DAY\n\n\xff\xfe")

    def test_size_limit(self) -> None:
        with mock.patch.object(convert.fountain, "MAX_INPUT", 10):
            with self.assertRaises(convert.ConversionError):
                convert.import_fountain(b"INT. HALL - DAY\n")

    def test_limits(self) -> None:
        with mock.patch.object(_common, "MAX_ELEMENTS", 3):
            with self.assertRaises(convert.ConversionError):
                convert.import_fountain(b"One.\n\nTwo.\n\nThree.\n\nFour.\n")

    def test_crlf_and_bom(self) -> None:
        document = convert.import_fountain(b"\xef\xbb\xbfINT. HALL - DAY\r\n\r\nShe waits.\r\n").document
        self.assertEqual(texts(document), [("scene", "INT. HALL - DAY"), ("action", "She waits.")])


class FdxExport(unittest.TestCase):
    def setUp(self) -> None:
        self.exported = convert.export_fdx(rich())
        self.xml = self.exported.data.decode("utf-8")

    def test_deterministic(self) -> None:
        self.assertEqual(self.exported.data, convert.export_fdx(rich()).data)

    def test_structure(self) -> None:
        self.assertTrue(self.xml.startswith('<?xml version="1.0" encoding="UTF-8" standalone="no" ?>\n<FinalDraft '))
        self.assertIn('<Paragraph Number="7B" Type="Scene Heading">', self.xml)
        self.assertIn('<Paragraph Type="Outline 2">', self.xml)
        self.assertIn('<Paragraph Alignment="Center" Type="General">', self.xml)
        self.assertIn('<Paragraph Type="New Act">', self.xml)
        self.assertIn("<DualDialogue>", self.xml)
        self.assertIn('<Text Background="#FFFFFFFF0000" Style="Strikeout+AllCaps">Wind.</Text>', self.xml)
        self.assertIn('<Text Style="Bold+Italic">Rain.</Text>', self.xml)

    def test_losses(self) -> None:
        words = {str(loss) for loss in self.exported.losses}
        self.assertIn("lyrics written as General paragraphs", words)
        self.assertIn("page breaks before an act break left out: an act break starts a page itself", words)
        self.assertIn("hidden text written as visible text", words)
        self.assertIn("detached notes placed on the first paragraph", words)
        self.assertIn("replies written as paragraphs of one note", words)
        self.assertIn("note status (open or resolved) not converted", words)
        self.assertIn("title-page line labels (keys) not converted (×3)", words)
        self.assertNotIn("type", {loss.code for loss in self.exported.losses if "shot" in str(loss)})

    def test_round_trip(self) -> None:
        document = rich()
        again = convert.import_fdx(self.exported.data, origin=False)
        self.assertEqual(again.losses, [])
        expected = [("general" if t == "lyrics" else t, x) for t, x in texts(document) if t != "pagebreak"]
        self.assertEqual(texts(again.document), expected)
        elements = again.document.script["elements"]
        self.assertEqual(elements[2]["sceneNumber"], "7B")
        self.assertEqual(elements[0]["depth"], 2)
        self.assertTrue(elements[7]["dual"])
        self.assertEqual(elements[3]["runs"], [
            {"start": 0, "end": 5, "styles": ["Bold", "Italic"]},
            {"start": 6, "end": 11, "styles": ["Strikeout", "AllCaps"], "highlight": "yellow"},
        ])
        title = again.document.script["titlePage"]
        self.assertEqual([line.get("alignment") for line in title], [None, None, None, "right", "left"])
        self.assertEqual(title[0]["runs"], [{"start": 0, "end": 12, "styles": ["Underline"]}])

    def test_notes_round_trip(self) -> None:
        threads = convert.import_fdx(self.exported.data).document.notes["threads"]
        first = threads[0]
        self.assertEqual(first["anchor"], {"element": "4", "start": 6, "end": 11,
                                           "quote": "Wind.", "prefix": "Rain. ", "suffix": " 🌧 Then quiet."})
        self.assertEqual(first["label"], "Producer")
        self.assertEqual(first["messages"], [{"id": "2", "text": "Louder?\nSam: Agreed.", "by": "Pat",
                                              "source": {"fdx": "1"}}])
        self.assertEqual(threads[1]["anchor"], {"element": "3"})
        self.assertEqual(threads[2]["anchor"], {"element": "7"})
        self.assertEqual(threads[3]["anchor"], {"element": "1"})

    def test_characters_xml_cannot_hold(self) -> None:
        document = Document(
            script={"titlePage": [], "elements": [
                {"id": "1", "type": "action", "text": "Bell\x07 rings twice."}], "nextId": "2"},
            notes={"threads": [{"id": "1", "anchor": {"element": "1", "start": 6, "end": 11},
                                "messages": [{"id": "2", "text": "Which bell?"}]}], "nextId": "3"})
        exported = convert.export_fdx(document)
        self.assertEqual(codes(exported.losses), {"character"})
        again = convert.import_fdx(exported.data).document
        self.assertEqual(again.script["elements"][0]["text"], "Bell rings twice.")
        self.assertEqual(again.notes["threads"][0]["anchor"]["quote"], "rings")

    def test_page_breaks_that_cannot_be_placed(self) -> None:
        document = Document(script={"titlePage": [], "elements": [
            {"id": "1", "type": "pagebreak", "text": ""},
            {"id": "2", "type": "action", "text": "Rain."},
            {"id": "3", "type": "pagebreak", "text": ""},
            {"id": "4", "type": "pagebreak", "text": ""},
            {"id": "5", "type": "action", "text": "Sun."},
            {"id": "6", "type": "pagebreak", "text": ""},
        ], "nextId": "7"})
        exported = convert.export_fdx(document)
        self.assertEqual(sum(loss.count for loss in exported.losses if loss.code == "page-break"), 3)
        again = convert.import_fdx(exported.data).document
        self.assertEqual([t for t, _ in texts(again)], ["action", "pagebreak", "action"])

    def test_dual_with_nothing_before(self) -> None:
        document = Document(script={"titlePage": [], "elements": [
            {"id": "1", "type": "character", "text": "JUNE", "dual": True},
            {"id": "2", "type": "dialogue", "text": "Alone."},
        ], "nextId": "3"})
        self.assertEqual(codes(convert.export_fdx(document).losses), {"dual"})

    def test_examples_export(self) -> None:
        for name in ("the-kettle", "the-kettle-issued"):
            document = read_file(EXAMPLES / f"{name}.draft").document
            again = convert.import_fdx(convert.export_fdx(document).data).document
            expected = [("general" if t == "lyrics" else t, x) for t, x in texts(document)]
            self.assertEqual(texts(again), expected)
            self.assertEqual(read_draft(write_draft(again)).diagnostics, [])


class FdxImport(unittest.TestCase):
    def setUp(self) -> None:
        self.data = (FIXTURES / "storm-cellar.fdx").read_bytes()
        self.imported = convert.import_fdx(self.data)
        self.document = self.imported.document
        self.elements = self.document.script["elements"]

    def test_elements(self) -> None:
        self.assertEqual([t for t, _ in texts(self.document)], [
            "section", "synopsis", "scene", "action", "character", "dialogue", "character", "dialogue",
            "character", "parenthetical", "dialogue", "centered", "shot", "transition", "actbreak",
            "pagebreak", "scene", "action", "general",
        ])
        self.assertEqual(self.elements[0]["depth"], 1)
        self.assertEqual(self.elements[2]["sceneNumber"], "1")
        self.assertEqual(self.elements[16]["sceneNumber"], "2A")
        self.assertTrue(self.elements[6]["dual"])
        self.assertNotIn("dual", self.elements[4])
        self.assertEqual(self.elements[10]["text"], "One. Two.\nThree.")

    def test_styles(self) -> None:
        self.assertEqual(self.elements[3]["runs"], [{"start": 18, "end": 22, "styles": ["Bold", "Underline"]}])
        self.assertEqual(self.elements[12]["runs"], [{"start": 0, "end": 20, "styles": ["Strikeout", "AllCaps"]}])
        self.assertEqual(self.elements[17]["runs"], [
            {"start": 0, "end": 18, "styles": [], "highlight": "yellow"},
            {"start": 18, "end": 47, "styles": ["Italic"]},
        ])

    def test_title_page(self) -> None:
        self.assertEqual(self.document.script["titlePage"], [
            {"text": "STORM CELLAR", "runs": [{"start": 0, "end": 12, "styles": ["Underline"]}]},
            {"text": ""},
            {"text": "by A. N. Example"},
            {"text": "Draft 3", "alignment": "right"},
            {"text": "writer@example.com", "alignment": "left"},
        ])
        self.assertIsNone(self.document.title)

    def test_notes(self) -> None:
        threads = self.document.notes["threads"]
        self.assertEqual(threads[0], {
            "id": "1",
            "anchor": {"element": "4", "start": 18, "end": 22, "quote": "Wind",
                       "prefix": "lantern swings. ", "suffix": " rattles the"},
            "label": "Producer",
            "messages": [{"id": "2", "text": "Can the wind be louder?\nOr closer?", "by": "Pat Example",
                          "source": {"fdx": "1"}}],
        })
        self.assertEqual(threads[1]["anchor"], {"element": "3"})
        self.assertNotIn("label", threads[1])
        self.assertEqual(threads[2]["anchor"], {"element": "5"})
        self.assertNotIn("anchor", threads[3])

    def test_losses(self) -> None:
        words = {str(loss) for loss in self.imported.losses}
        for expected in (
            "'End of Act' paragraphs imported as general",
            "paragraph layout (indents and spacing) not converted",
            "Final Draft SceneProperties not converted",
            "the text style 'Shadow' not converted",
            "revision marks on text not converted",
            "breakdown tags on text not converted",
            "title-page alignment 'Full' imported as left",
            "Final Draft TitlePage HeaderAndFooter not converted",
            "Final Draft ElementSettings not converted",
            "Final Draft Revisions (production data) not converted",
            "Final Draft ScriptNotes TableColumnSettings not converted",
            "note colours not converted",
            "note times not converted",
            "other note attributes not converted: RefId",
            "notes over several paragraphs kept on the first of them",
            "notes beyond the end of the script imported detached",
        ):
            self.assertIn(expected, words)

    def test_writes_and_reads_back_clean(self) -> None:
        data = write_draft(self.document)
        self.assertEqual(data, write_draft(convert.import_fdx(self.data).document))
        result = read_draft(data)
        self.assertEqual(result.diagnostics, [])
        self.assertEqual(result.document.parts[0].path, "origin/source.fdx")
        self.assertEqual(result.document.parts[0].data, self.data)

    def test_refuses_doctype_and_entities(self) -> None:
        for data in (
            b'<?xml version="1.0"?><!DOCTYPE FinalDraft [<!ENTITY a "aaaa">]><FinalDraft>&a;</FinalDraft>',
            b'<?xml version="1.0"?><!DOCTYPE FinalDraft SYSTEM "http://example.com/x.dtd"><FinalDraft/>',
        ):
            with self.assertRaisesRegex(convert.ConversionError, "document type"):
                convert.import_fdx(data)

    def test_refuses_what_is_not_fdx(self) -> None:
        for data in (b"", b"INT. HALL - DAY", b"<FinalDraft>", b"<Screenplay/>", b"<a>" * 100 + b"</a>" * 100):
            with self.assertRaises(convert.ConversionError):
                convert.import_fdx(data)

    def test_other_encodings(self) -> None:
        xml = ('<?xml version="1.0" encoding="UTF-16"?><FinalDraft><Content><Paragraph Type="Action">'
               "<Text>Café 🌧</Text></Paragraph></Content></FinalDraft>")
        document = convert.import_fdx(xml.encode("utf-16")).document
        self.assertEqual(texts(document), [("action", "Café 🌧")])


class CommandLine(unittest.TestCase):
    def run_main(self, *args: str) -> tuple[int, str, str]:
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            status = main(list(args))
        return status, out.getvalue(), err.getvalue()

    def test_import_and_export(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            target = os.path.join(folder, "storm.draft")
            status, out, _ = self.run_main("import", str(FIXTURES / "storm-cellar.fountain"), target)
            self.assertEqual(status, 1)
            self.assertIn("boneyard: boneyard passages (/* … */) left out", out)
            self.assertEqual(read_file(target).diagnostics, [])

            status, out, _ = self.run_main("import", str(FIXTURES / "storm-cellar.fountain"), target, "--no-origin")
            self.assertEqual(read_file(target).document.parts, [])

            fdx = os.path.join(folder, "storm.fdx")
            status, out, _ = self.run_main("export", target, fdx)
            self.assertEqual(status, 1)
            self.assertIn("title-page: title-page line labels (keys) not converted", out)

            plain = os.path.join(folder, "plain.fountain")
            Path(plain).write_bytes(b"INT. HALL - DAY\n\nShe waits.\n")
            self.run_main("import", plain, target, "--no-origin")
            status, out, _ = self.run_main("export", target, fdx)
            self.assertEqual((status, out.endswith("nothing left out\n")), (0, True))

            fountain = os.path.join(folder, "kettle.fountain")
            status, out, _ = self.run_main("export", str(EXAMPLES / "the-kettle.draft"), fountain)
            self.assertEqual(status, 1)
            self.assertEqual(Path(fountain).read_bytes(), (EXAMPLES / "the-kettle" / "script.fountain").read_bytes())

    def test_refusals(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            bad = os.path.join(folder, "bad.fdx")
            Path(bad).write_bytes(b"<Screenplay/>")
            status, _, err = self.run_main("import", bad, os.path.join(folder, "bad.draft"))
            self.assertEqual(status, 2)
            self.assertIn("not a Final Draft file", err)
            status, _, err = self.run_main("import", str(FIXTURES / "storm-cellar.fdx"), os.path.join(folder, "x.fdx"))
            self.assertEqual(status, 2)
            status, _, err = self.run_main("export", str(EXAMPLES / "the-kettle.draft"), os.path.join(folder, "x.pdf"))
            self.assertEqual(status, 2)
            self.assertIn(".fdx or .fountain", err)


if __name__ == "__main__":
    unittest.main()
