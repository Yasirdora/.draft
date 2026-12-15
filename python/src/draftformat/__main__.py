# SPDX-License-Identifier: Apache-2.0
"""Command line: check, show and write ``.draft`` files.

    draftformat check FILE ...        report what a reader finds in each file
    draftformat show FILE             print the document a reader opens, as JSON
    draftformat fountain FILE         print the script as Fountain
    draftformat write INPUT OUTPUT    write a .draft file from a JSON document
    draftformat recognise FILE ...    tell .draft files from other files by their bytes
    draftformat import FILE OUTPUT    convert an .fdx or .fountain file to a .draft file
    draftformat export FILE OUTPUT    convert a .draft file to an .fdx or .fountain file

``check`` exits with 0 when every file opens with nothing to report, 1 when a file opens with
diagnostics, and 2 when a file is refused. ``import`` and ``export`` print what the conversion
left out (docs/conversions.md), and exit with 0 when it left nothing out, 1 when it did, and 2
when the file cannot be converted.
"""

from __future__ import annotations

import argparse
import os
import sys
from typing import Any

from . import __version__, convert, fountain, ijson
from .conformance import document_from_input, document_view
from .reader import read_file
from .recognise import is_draft
from .writer import WriteError, write_file


def _check(paths: list[str]) -> int:
    status = 0
    for path in paths:
        result = read_file(path)
        if result.refusal is not None:
            print(f"{path}: refused: {result.refusal}")
            status = 2
            continue
        if not result.diagnostics:
            print(f"{path}: ok" + (" (read-only)" if result.read_only else ""))
            continue
        status = max(status, 1)
        print(f"{path}: opens" + (" read-only" if result.read_only else "") + " with:")
        for diagnostic in result.diagnostics:
            print(f"  {diagnostic.kind}: {diagnostic}")
    return status


def _show(path: str) -> int:
    result = read_file(path)
    out: dict[str, Any] = {"outcome": "open" if result.opened else "refuse"}
    if result.refusal is not None:
        out["refusal"] = result.refusal.code
    else:
        out["readOnly"] = result.read_only
        out["diagnostics"] = [
            {k: v for k, v in (("code", d.code), ("path", d.path), ("thread", d.thread)) if v is not None}
            for d in result.diagnostics
        ]
        assert result.document is not None
        out["document"] = document_view(result.document)
    sys.stdout.write(ijson.canonical(out))
    return 0 if result.opened else 2


def _fountain(path: str) -> int:
    result = read_file(path)
    if result.document is None:
        print(f"{path}: refused: {result.refusal}", file=sys.stderr)
        return 2
    sys.stdout.write(fountain.render(result.document.script, result.document.notes))
    return 0


def _write(source: str, target: str) -> int:
    with open(source, "rb") as file:
        given = ijson.parse(file.read())
    document = document_from_input(given.get("document", given))
    try:
        write_file(target, document, given.get("writer"), rendition=given.get("rendition"))
    except WriteError as error:
        print(f"{source}: cannot write: {error}", file=sys.stderr)
        return 1
    return 0


def _same_file(a: str, b: str) -> bool:
    return os.path.exists(b) and os.path.samefile(a, b)


def _losses(source: str, target: str, losses: list[convert.Loss]) -> int:
    if not losses:
        print(f"{source}: converted to {target}, nothing left out")
        return 0
    print(f"{source}: converted to {target}, leaving out:")
    for loss in losses:
        print(f"  {loss.code}: {loss}")
    return 1


def _import(source: str, target: str, origin: bool) -> int:
    if not target.lower().endswith(".draft"):
        print(f"{target}: the output of import must be a .draft file", file=sys.stderr)
        return 2
    try:
        if _same_file(source, target):
            raise convert.ConversionError("the output is the input")
        imported = convert.import_file(source, origin=origin)
        write_file(target, imported.document)
    except (OSError, convert.ConversionError, WriteError) as error:
        print(f"{source}: cannot import: {error}", file=sys.stderr)
        return 2
    return _losses(source, target, imported.losses)


def _export(source: str, target: str) -> int:
    try:
        convert.format_of(target)
        if _same_file(source, target):
            raise convert.ConversionError("the output is the input")
    except convert.ConversionError as error:
        print(f"{source}: cannot export: {error}", file=sys.stderr)
        return 2
    result = read_file(source)
    if result.document is None:
        print(f"{source}: refused: {result.refusal}", file=sys.stderr)
        return 2
    for diagnostic in result.diagnostics:
        print(f"{source}: {diagnostic.kind}: {diagnostic}", file=sys.stderr)
    try:
        losses = convert.export_file(result.document, target)
    except OSError as error:
        print(f"{source}: cannot export: {error}", file=sys.stderr)
        return 2
    return _losses(source, target, losses)


def _recognise(paths: list[str]) -> int:
    for path in paths:
        with open(path, "rb") as file:
            print(f"{path}: {'a .draft file' if is_draft(file.read()) else 'not a .draft file'}")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="draftformat", description="Read and write Draft Screenplay Format (.draft) files.")
    parser.add_argument("--version", action="version", version=f"draftformat {__version__} (format 1.1)")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("check", help="report what a reader finds").add_argument("files", nargs="+")
    commands.add_parser("show", help="print the document as JSON").add_argument("file")
    commands.add_parser("fountain", help="print the script as Fountain").add_argument("file")
    write = commands.add_parser("write", help="write a .draft file from a JSON document")
    write.add_argument("input", help='JSON: {"document": ..., "writer": ..., "rendition": ...} or a document')
    write.add_argument("output")
    commands.add_parser("recognise", help="tell .draft files by their bytes").add_argument("files", nargs="+")
    to_draft = commands.add_parser("import", help="convert an .fdx or .fountain file to a .draft file")
    to_draft.add_argument("input", help="an .fdx or .fountain file")
    to_draft.add_argument("output", help="the .draft file to write")
    to_draft.add_argument("--no-origin", action="store_true",
                          help="do not keep the original file in origin/ (it can hold text you delete later)")
    from_draft = commands.add_parser("export", help="convert a .draft file to an .fdx or .fountain file")
    from_draft.add_argument("input", help="a .draft file")
    from_draft.add_argument("output", help="the .fdx or .fountain file to write")
    args = parser.parse_args(argv)
    if args.command == "check":
        return _check(args.files)
    if args.command == "show":
        return _show(args.file)
    if args.command == "fountain":
        return _fountain(args.file)
    if args.command == "write":
        return _write(args.input, args.output)
    if args.command == "import":
        return _import(args.input, args.output, not args.no_origin)
    if args.command == "export":
        return _export(args.input, args.output)
    return _recognise(args.files)


if __name__ == "__main__":
    sys.exit(main())
