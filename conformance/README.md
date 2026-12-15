# Conformance suite

Files, and the results a conforming implementation produces from them, for version 1.1 of the
[specification](../spec/draft-1.1.md). Edition `1.1-review.1`. Every case names the requirements it
tests (such as `ANC-4`); [cases.json](cases.json) is the index.

| Kind | Cases | What an implementation does |
|---|---|---|
| `read` | 42 | Reads a `.draft` file and reports what it found. |
| `write` | 13 | Writes a document as a canonical writer, byte for byte. |
| `json` | 25 vectors | Parses JSON strictly, and writes the canonical and fingerprint forms. |
| `anchor-context` | 5 vectors | Computes the words around a note's anchor. |
| `recognise` | 12 vectors | Tells a `.draft` file from other files by its bytes. |

The [Python reference implementation](../python/) runs the whole suite:

```sh
python -m pip install ./python
python -m draftformat.conformance conformance
```

## Read cases

`read/<name>.draft` is the input; `read/<name>.expected.json` the result:

```json
{
  "case": "read/outside-edit",
  "requirements": ["MAN-7"],
  "outcome": "open",
  "readOnly": false,
  "diagnostics": [{ "code": "outside-edit", "path": "script.json" }],
  "document": { "title": "…", "script": { … }, "notes": { … }, "parts": [ … ] }
}
```

An implementation passes a read case when:

- **`outcome`** is the same: `"open"`, or `"refuse"` with the same **`refusal`** code (§14.3);
- **`readOnly`** is the same (§14.4);
- **`diagnostics`** are the same as an unordered collection of `code`, `path` and `thread`
  (Appendix A). How an implementation words a diagnostic is its own choice and is not compared;
- **`document`**, where present, is the same: `script`, `notes`, `revisions` and `production` as JSON
  values, with anchors as re-found (§13.3); `title`, `scriptIdentity`, `pageWords`; the manifest's
  unknown members as `manifestExtra`; and `parts`, every part the reader keeps without
  interpreting it — origins, extensions, unknown and damaged entries — as an unordered collection of
  `path`, `sha256`, `size` and `damaged`.

Some recovery is optional (§9, §14.2). A case that needs it says so in **`requires`** —
`rendition-recovery` (rebuilding the script from `script.fountain`) or `local-header-recovery`
(reading a file whose central directory is missing) — and gives the result for an implementation
without it in **`otherwise`**. The script rebuilt from a rendition depends on the reader's Fountain
parser, so for those cases only the diagnostics and parts are compared.

## Write cases

`write/<name>.input.json` holds the `document`, the `writer` to name in the manifest, and the
`rendition` to store as `script.fountain`; `write/<name>.draft` is the file a canonical writer
produces from them (§4.6, §5.2). Each part to carry is given as base64, with `damaged: true` when the
reader found it damaged. Objects list their members in the order the writer must keep for members it
does not know (§16.2).

The rendition is an input because each writer renders Fountain its own way (§9): the case tests
everything else byte for byte. A writer that does not claim the Canonical profile passes a write
case when a reader opens its output with no diagnostics and reads back the same document.

## Vectors

- [vectors/json.json](vectors/json.json): `valid` inputs, as UTF-8 in hexadecimal, with their
  `canonical` form (§5.2) and `fingerprintForm` (§5.3); `invalid` inputs a reader rejects (§5.1).
- [vectors/anchor-context.json](vectors/anchor-context.json): a text, a `start` and an `end` in UTF-16
  units, and the `prefix` and `suffix` of §13.2.
- [vectors/recognise.json](vectors/recognise.json): the first bytes of a file in hexadecimal, and
  whether it is a `.draft` file (§18).

## Where the cases come from

The cases were first written for eDraft's two engines, one in TypeScript and one in Swift, which
both pass them, and are published here as plain data. The [Python implementation](../python/) was
written from the specification alone, and passes all of them: that is the evidence that the
specification, not eDraft's code, defines the behaviour. Two JSON vectors were added for the public
edition — a value at the nesting limit, and one past it — and are checked against eDraft's
TypeScript engine and the Python implementation. Cases for behaviour the suite does not test
yet are welcome ([CONTRIBUTING.md](../CONTRIBUTING.md)); every change to a rule comes with one.

All script text and names in these files are invented. The files are dedicated to the public domain
under [CC0 1.0](../LICENSES/CC0-1.0.txt), so any project can copy them into its own tests.
