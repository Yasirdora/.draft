# SPDX-License-Identifier: Apache-2.0
"""Run the conformance suite against this implementation.

    python -m draftformat.conformance [SUITE] [--case ID ...] [--verbose]

``SUITE`` is the suite's folder (default ``conformance``). Each case is compared by the rules of the
suite's README. A read case that needs optional recovery (``requires``) runs twice: with the
recovery, against its main result, and without it, against its ``otherwise`` result. The exit
status is 0 when every case passes.
"""

from __future__ import annotations

import argparse
import base64
import sys
from collections import Counter
from pathlib import Path
from typing import Any

from . import __version__, anchors, ijson, zipfmt
from .model import Document, Part, ReadResult
from .reader import read_draft
from .recognise import is_draft
from .writer import WriteError, write_draft

__all__ = ["run_case", "run_suite", "main"]

_CAPABILITIES = {"rendition-recovery": "rendition_recovery", "local-header-recovery": "local_header_recovery"}


def _load(path: Path) -> Any:
    return ijson.parse(path.read_bytes())


def _same(a: Any, b: Any) -> bool:
    """JSON equality: member order aside, types strict (``true`` is not ``1``)."""
    return ijson.fingerprint_form(a) == ijson.fingerprint_form(b)


def document_view(document: Document) -> dict[str, Any]:
    """A read document in the shape of the suite's ``document`` results."""
    view: dict[str, Any] = {}
    if document.title is not None:
        view["title"] = document.title
    if document.script_identity is not None:
        view["scriptIdentity"] = document.script_identity
    if document.page_words is not None:
        view["pageWords"] = document.page_words
    view["script"] = document.script
    for name in ("notes", "revisions", "production"):
        value = getattr(document, name)
        if value is not None:
            view[name] = value
    if document.manifest_extra:
        view["manifestExtra"] = document.manifest_extra
    view["parts"] = [
        {"path": p.path, "sha256": p.sha256, "size": p.size, "damaged": p.damaged} for p in document.parts
    ]
    return view


def _diagnostic_key(d: dict[str, Any]) -> tuple[str, str | None, str | None]:
    return (d["code"], d.get("path"), d.get("thread"))


def _compare_read(expected: dict[str, Any], result: ReadResult, *, parts_only: bool) -> list[str]:
    problems: list[str] = []
    if expected["outcome"] == "refuse":
        if result.refusal is None:
            problems.append(f"opened the file; expected the refusal {expected['refusal']}")
        elif result.refusal.code != expected["refusal"]:
            problems.append(f"refused with {result.refusal.code}; expected {expected['refusal']}")
        return problems
    if result.refusal is not None:
        return [f"refused the file ({result.refusal}); expected it to open"]
    if result.read_only != expected["readOnly"]:
        problems.append(f"readOnly is {result.read_only}; expected {expected['readOnly']}")
    mine = Counter((d.code, d.path, d.thread) for d in result.diagnostics)
    theirs = Counter(_diagnostic_key(d) for d in expected["diagnostics"])
    if mine != theirs:
        problems.append(
            f"diagnostics differ: extra {sorted((mine - theirs).elements(), key=str)}, "
            f"missing {sorted((theirs - mine).elements(), key=str)}"
        )
    want = expected.get("document")
    if want is None:
        return problems
    assert result.document is not None
    view = document_view(result.document)
    names = ["parts"] if parts_only else ["title", "scriptIdentity", "pageWords", "script", "notes",
                                           "revisions", "production", "manifestExtra", "parts"]
    for name in names:
        if name == "parts":
            a = Counter((p["path"], p["sha256"], p["size"], p["damaged"]) for p in view["parts"])
            b = Counter((p["path"], p["sha256"], p["size"], p["damaged"]) for p in want.get("parts", []))
            if a != b:
                problems.append(f"parts differ: extra {sorted((a - b).elements())}, missing {sorted((b - a).elements())}")
            continue
        default: Any = {} if name == "manifestExtra" else None
        got, wanted = view.get(name, default), want.get(name, default)
        if (got is None) != (wanted is None) or (got is not None and not _same(got, wanted)):
            problems.append(f"document.{name} differs")
    return problems


def _first_difference(ours: bytes, theirs: bytes) -> str:
    try:
        a = {e.name: e.data for e in zipfmt.read_archive(ours).entries}
        b = {e.name: e.data for e in zipfmt.read_archive(theirs).entries}
    except zipfmt.Refusal:
        a = b = {}
    if list(a) != list(b):
        return f"entries are {list(a)}; expected {list(b)}"
    for name in a:
        if a[name] != b[name]:
            x, y = a[name] or b"", b[name] or b""
            at = next((i for i in range(min(len(x), len(y))) if x[i] != y[i]), min(len(x), len(y)))
            return f"{name} differs at byte {at}: {x[max(0, at - 40):at + 40]!r} vs {y[max(0, at - 40):at + 40]!r}"
    at = next((i for i in range(min(len(ours), len(theirs))) if ours[i] != theirs[i]), min(len(ours), len(theirs)))
    return f"the archives differ at byte {at}"


def document_from_input(data: dict[str, Any]) -> Document:
    """The ``document`` of a write case as a :class:`Document`."""
    return Document(
        script=data["script"],
        notes=data.get("notes"),
        title=data.get("title"),
        script_identity=data.get("scriptIdentity"),
        page_words=data.get("pageWords"),
        revisions=data.get("revisions"),
        production=data.get("production"),
        manifest_extra=data.get("manifestExtra", {}),
        parts=[Part(p["path"], base64.b64decode(p["base64"], validate=True), p.get("damaged", False))
               for p in data.get("parts", [])],
    )


def run_case(suite: Path, case: dict[str, Any]) -> tuple[list[str], str]:
    """Run one case. Returns the problems found (none when it passes) and a note on how it ran."""
    kind = case["kind"]
    note = ""
    problems: list[str] = []
    if kind == "read":
        expected = _load(suite / case["expected"])
        data = (suite / case["input"]).read_bytes()
        requires = case.get("requires", [])
        result = read_draft(data)
        problems += _compare_read(expected, result, parts_only="rendition-recovery" in requires)
        for capability in requires:
            option = _CAPABILITIES[capability]
            without = read_draft(data, **{option: False})
            problems += [f"without {capability}: {p}"
                         for p in _compare_read(expected["otherwise"], without, parts_only=False)]
        if requires:
            note = f"with and without {', '.join(requires)}"
    elif kind == "write":
        given = _load(suite / case["input"])
        expected_bytes = (suite / case["expected"]).read_bytes()
        try:
            ours = write_draft(document_from_input(given["document"]), given["writer"],
                               rendition=given["rendition"])
        except WriteError as error:
            return [f"the writer refused the document: {error}"], note
        if ours != expected_bytes:
            problems.append("bytes differ: " + _first_difference(ours, expected_bytes))
    elif kind == "json":
        vectors = _load(suite / case["input"])
        for n, vector in enumerate(vectors["valid"]):
            try:
                value = ijson.parse(bytes.fromhex(vector["utf8Hex"]))
            except ijson.JSONError as error:
                problems.append(f"valid[{n}] was rejected: {error}")
                continue
            if ijson.canonical(value) != vector["canonical"]:
                problems.append(f"valid[{n}]: the canonical form differs")
            if ijson.fingerprint_form(value).decode("utf-8") != vector["fingerprintForm"]:
                problems.append(f"valid[{n}]: the fingerprint form differs")
        for n, vector in enumerate(vectors["invalid"]):
            try:
                ijson.parse(bytes.fromhex(vector["utf8Hex"]))
                problems.append(f"invalid[{n}] was accepted: {bytes.fromhex(vector['utf8Hex'])[:40]!r}")
            except ijson.JSONError:
                pass
        note = f"{len(vectors['valid'])} valid, {len(vectors['invalid'])} invalid"
    elif kind == "anchor-context":
        vectors = _load(suite / case["input"])["vectors"]
        for n, v in enumerate(vectors):
            got = anchors.context(v["text"], v["start"], v["end"])
            if got != (v["prefix"], v["suffix"]):
                problems.append(f"vector {n}: got {got!r}, expected {(v['prefix'], v['suffix'])!r}")
        note = f"{len(vectors)} vectors"
    elif kind == "recognise":
        vectors = _load(suite / case["input"])["vectors"]
        for v in vectors:
            if is_draft(bytes.fromhex(v["hex"])) != v["isDraft"]:
                problems.append(f"{v['name']}: expected isDraft {v['isDraft']}")
        note = f"{len(vectors)} vectors"
    else:
        problems.append(f"unknown kind of case: {kind}")
    return problems, note


def run_suite(suite: Path, only: list[str] | None = None, *, verbose: bool = False,
              out: Any = sys.stdout) -> bool:
    index = _load(suite / "cases.json")
    cases = [c for c in index["cases"] if not only or c["id"] in only]
    print(f"draftformat {__version__}: conformance suite {index['edition']}, {len(cases)} cases", file=out)
    failed = 0
    for case in cases:
        problems, note = run_case(suite, case)
        status = "pass" if not problems else "FAIL"
        failed += bool(problems)
        if problems or verbose:
            print(f"{status}  {case['id']}" + (f"  ({note})" if note else ""), file=out)
            for problem in problems:
                print(f"      {problem}", file=out)
    print(f"{len(cases) - failed} of {len(cases)} cases pass.", file=out)
    return failed == 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m draftformat.conformance", description=__doc__.split("\n\n")[0])
    parser.add_argument("suite", nargs="?", default="conformance", help="the suite's folder")
    parser.add_argument("--case", action="append", help="run only this case (repeatable)")
    parser.add_argument("-v", "--verbose", action="store_true", help="list every case, not only failures")
    args = parser.parse_args(argv)
    suite = Path(args.suite)
    if not (suite / "cases.json").is_file():
        parser.error(f"no cases.json in {suite}")
    return 0 if run_suite(suite, args.case, verbose=args.verbose) else 1


if __name__ == "__main__":
    sys.exit(main())
