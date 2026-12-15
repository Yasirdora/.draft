# SPDX-License-Identifier: CC0-1.0
"""Write the example files with the Python reference implementation.

    python examples/make_examples.py            write every example and its unpacked folder
    python examples/make_examples.py --check    exit 1 unless the files on disk are exactly what
                                                the writer produces (a canonical writer writes the
                                                same bytes on every platform)

All script text, names and notes here are invented.
"""

from __future__ import annotations

import copy
import io
import sys
import zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "python" / "src"))

import draftformat  # noqa: E402
from draftformat import Document, Part, ijson  # noqa: E402

KETTLE = "The kettle screams. Mara doesn\u2019t move."
TURNS = "She turns the letter over instead. Steam fogs the window."
IDENTITY = "6f1c2a9e-3b47-4d5a-9e21-7c0d8b4f5a13"
WRITER = {"name": "draftformat (Python reference)", "version": draftformat.__version__}


def element(id_, type_, text, **more):
    return {"id": id_, "type": type_, "text": text, **more}


def run(text, words, **marks):
    """A run over the first occurrence of ``words`` in ``text`` (all text here is in the BMP)."""
    start = text.index(words)
    return {"start": start, "end": start + len(words), "styles": marks.pop("styles", []), **marks}


def white_script():
    """The Kettle as first written."""
    return {
        "titlePage": [
            {"key": "Title", "text": "The Kettle", "runs": [{"start": 0, "end": 10, "styles": ["AllCaps"]}]},
            {"text": ""},
            {"key": "Credit", "text": "written by"},
            {"key": "Author", "text": "Sam Okafor"},
            {"text": ""},
            {"key": "Contact", "text": "sam@example.com", "alignment": "left"},
        ],
        "elements": [
            element("1", "section", "Act one", depth=1),
            element("2", "synopsis", "A letter nobody wants to open."),
            element("3", "scene", "INT. KITCHEN - NIGHT", sceneNumber="1"),
            element("4", "action", "A narrow kitchen. One window, black with rain. The kettle on the stove "
                                   "begins to tick as it heats.",
                    ext={"com.example.writer": {"mood": "quiet"}}),
            element("5", "action", "MARA (40s), coat still on, sits at the table with an unopened letter."),
            element("6", "character", "MARA"),
            element("7", "parenthetical", "(to the letter)"),
            element("8", "dialogue", "Not yet."),
            element("9", "action", "The kettle screams. Mara doesn’t move.",
                    runs=[{"start": 11, "end": 18, "styles": ["Bold"]},
                          {"start": 25, "end": 37, "styles": [], "highlight": "yellow"}]),
            element("a", "character", "JONAH (O.S.)"),
            element("b", "dialogue", "Mara? It’s boiling."),
            element("c", "character", "MARA"),
            element("d", "dialogue", "I know."),
            element("e", "character", "JONAH (O.S.)", dual=True),
            element("f", "dialogue", "Then turn it off."),
            element("g", "action", TURNS, runs=[run(TURNS, "instead", styles=["Italic"])]),
            element("h", "transition", "CUT TO:"),
            element("i", "scene", "EXT. GARDEN - CONTINUOUS", sceneNumber="2"),
            element("j", "action", "Rain on the cabbages. JONAH (40s) stands under the eaves with two cups, "
                                   "waiting for the kettle to stop."),
            element("k", "centered", "THE END"),
        ],
        "nextId": "l",
    }


def notes():
    return {
        "threads": [
            {
                "id": "1",
                "anchor": {"element": "9", **{k: v for k, v in run(KETTLE, "doesn\u2019t move").items()
                                              if k in ("start", "end")}},
                "label": "Performance",
                "messages": [
                    {"id": "2", "by": "Dana Reyes", "role": "Director", "colour": "orange",
                     "at": "2026-09-18T10:02:00Z", "text": "Too still? She should flinch."},
                    {"id": "3", "by": "Sam Okafor", "role": "Writer", "colour": "blue",
                     "at": "2026-09-18T11:40:00Z", "text": "She’s frozen. That’s the beat."},
                ],
                "status": [{"state": "resolved", "by": "Dana Reyes", "at": "2026-09-18T12:15:00Z"}],
            },
            {
                "id": "4",
                "anchor": {"element": "5"},
                "messages": [{"id": "5", "by": "Sam Okafor", "colour": "blue", "at": "2026-09-19T09:00:00Z",
                              "text": "Could we open on the letter instead?"}],
            },
            {
                "id": "6",
                "messages": [{"id": "7", "text": "Does Jonah ever come inside?"}],
            },
        ],
        "nextId": "8",
    }


def blue_script():
    """The Kettle after the Blue revisions: a new scene 1A, a changed line, a breakdown tag."""
    script = white_script()
    elements = script["elements"]
    for e in elements:
        if e["id"] == "b":
            e["text"] = "Mara? It’s been boiling for a minute."
            e["runs"] = [run(e["text"], "been boiling for a minute", revisionID=2)]
        if e["id"] == "4":
            e["runs"] = [run(e["text"], "kettle", tagNumbers=[1])]
    at = next(n for n, e in enumerate(elements) if e["id"] == "h")
    hallway, pauses = "INT. HALLWAY - NIGHT", "Jonah pauses at the door, listening to the kettle."
    elements[at:at] = [
        element("l", "scene", hallway, sceneNumber="1A", runs=[run(hallway, hallway, revisionID=2)]),
        element("m", "action", pauses, runs=[run(pauses, pauses, revisionID=2)]),
    ]
    script["nextId"] = "n"
    return script


def snapshot(set_id, script):
    return {"kind": "snapshot", "of": "script", "set": set_id, "script": script}


def documents():
    white = white_script()
    yield "the-kettle", Document(script=white, notes=notes(), title="The Kettle", script_identity=IDENTITY)

    blue = blue_script()
    last = blue["elements"][-1]
    revisions = {
        "sets": [
            {"id": "1", "colour": "White", "mark": "*", "name": "White draft", "at": "2026-09-01T12:00:00Z",
             "snapshot": "history/1.json"},
            {"id": "2", "colour": "Blue", "mark": "*", "name": "Blue revisions", "at": "2026-09-20T10:00:00Z",
             "snapshot": "history/2.json"},
        ],
        "nextId": "3",
    }
    production = {
        "state": "issued",
        "sceneNumbers": {"locked": True},
        "pages": {
            "fingerprint": {"paginator": "example-paginator 1", "paper": "us-letter",
                            "sha256": "0f8e7d6c5b4a39281706f5e4d3c2b1a09f8e7d6c5b4a39281706f5e4d3c2b1a0"},
            "locks": [
                {"label": "1", "start": {"element": "1", "offset": 0},
                 "end": {"element": last["id"], "offset": len(last["text"])}},
            ],
        },
        "tags": [{"id": "1", "label": "Kettle"}],
        "delivery": {"moreAndContinueds": True, "sceneNumbersOnRight": True},
    }
    history = [
        Part("history/prepared.json", ijson.canonical_bytes(snapshot("prepared", copy.deepcopy(white)))),
        Part("history/1.json", ijson.canonical_bytes(snapshot("1", copy.deepcopy(white)))),
        Part("history/2.json", ijson.canonical_bytes(snapshot("2", copy.deepcopy(blue)))),
    ]
    yield "the-kettle-issued", Document(script=blue, notes=notes(), title="The Kettle", script_identity=IDENTITY,
                                        revisions=revisions, production=production, parts=history)


def outputs():
    """Every file the examples consist of, by path relative to this folder."""
    files: dict[str, bytes] = {}
    for name, document in documents():
        data = draftformat.write_draft(document, WRITER)
        result = draftformat.read_draft(data)
        if result.diagnostics or not result.opened:
            raise SystemExit(f"{name}: the example does not read back cleanly: {result.diagnostics}")
        files[f"{name}.draft"] = data
        with zipfile.ZipFile(io.BytesIO(data)) as archive:
            for info in archive.infolist():
                files[f"{name}/{info.filename}"] = archive.read(info)
    return files


def main(argv: list[str]) -> int:
    files = outputs()
    if "--check" in argv:
        stale = [path for path, data in files.items()
                 if not (HERE / path).is_file() or (HERE / path).read_bytes() != data]
        for path in stale:
            print(f"differs from what the writer produces: examples/{path}")
        print(f"{len(files) - len(stale)} of {len(files)} example files are exactly what the writer produces.")
        return 1 if stale else 0
    for path, data in files.items():
        target = HERE / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)
    print(f"wrote {len(files)} files")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
