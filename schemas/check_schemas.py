"""Check the JSON Schemas: each is a valid 2020-12 schema; every part of every file in examples/ and
in the conformance suite's write cases matches its schema; and the parts that read cases break on
purpose fail it, so that a schema which accepts anything cannot pass.

Run from the repository root:  python schemas/check_schemas.py
Needs the `jsonschema` package (https://pypi.org/project/jsonschema/), version 4.18 or later.
"""

import io
import json
import sys
import zipfile
from pathlib import Path

from jsonschema import Draft202012Validator
from referencing import Registry, Resource

ROOT = Path(__file__).resolve().parent.parent
SCHEMAS = ROOT / "schemas" / "1.1"
# Read cases whose named parts are broken on purpose, in ways a schema can see.
MUST_FAIL = {
    "damaged-script-and-notes": ["script.json", "notes.json"],
    "script-identity-malformed": ["manifest.json"],
    "page-words-malformed": ["manifest.json"],
}
PART_SCHEMA = {
    "manifest.json": "manifest",
    "script.json": "script",
    "notes.json": "notes",
    "revisions.json": "revisions",
    "production.json": "production",
}


def load_schemas():
    schemas = {}
    for path in sorted(SCHEMAS.glob("*.schema.json")):
        schema = json.loads(path.read_text(encoding="utf-8"))
        Draft202012Validator.check_schema(schema)
        schemas[path.name.split(".")[0]] = schema
    registry = Registry().with_resources(
        (schema["$id"], Resource.from_contents(schema)) for schema in schemas.values()
    )
    return {name: Draft202012Validator(schema, registry=registry) for name, schema in schemas.items()}


def schema_for(path: str):
    if path in PART_SCHEMA:
        return PART_SCHEMA[path]
    if path.startswith("history/") and path.endswith(".json"):
        return "snapshot"
    return None


def check_archive(validators, data: bytes, label: str, typed: set[str] | None) -> list[str]:
    """Check each part of an archive against its schema. ``typed`` names the parts the writer
    produced; a part it only carried, unread, is not checked (§16.1). None checks every part."""
    problems = []
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        for name in archive.namelist():
            kind = schema_for(name)
            if kind is None or (typed is not None and name not in typed):
                continue
            value = json.loads(archive.read(name))
            for error in validators[kind].iter_errors(value):
                problems.append(f"{label} {name}: {error.json_path}: {error.message}")
    return problems


def main() -> int:
    validators = load_schemas()
    print(f"{len(validators)} schemas are valid JSON Schema 2020-12")
    problems = []
    checked = 0
    for path in sorted((ROOT / "conformance" / "write").glob("*.draft")):
        case = json.loads(path.with_name(path.stem + ".input.json").read_text(encoding="utf-8"))
        typed = {"manifest.json", "script.json"} | {
            f"{part}.json" for part in ("notes", "revisions", "production") if part in case["document"]
        }
        problems += check_archive(validators, path.read_bytes(), f"conformance/write/{path.name}", typed)
        checked += 1
    for path in sorted((ROOT / "examples").glob("**/*.draft")) if (ROOT / "examples").exists() else []:
        problems += check_archive(validators, path.read_bytes(), str(path.relative_to(ROOT)), None)
        checked += 1
    for case, parts in MUST_FAIL.items():
        data = (ROOT / "conformance" / "read" / f"{case}.draft").read_bytes()
        with zipfile.ZipFile(io.BytesIO(data)) as archive:
            for name in parts:
                value = json.loads(archive.read(name))
                if validators[schema_for(name)].is_valid(value):
                    problems.append(f"conformance/read/{case}.draft {name}: broken on purpose, but the schema accepts it")
                checked += 1
    for problem in problems:
        print("FAIL", problem)
    print(f"{checked} files and broken parts checked, {len(problems)} problems")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
