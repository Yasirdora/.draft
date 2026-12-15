# draftformat — Python reference implementation

A reader and a canonical writer of Draft Screenplay Format (`.draft`) files, version 1.1, with
converters to and from Final Draft (`.fdx`) and Fountain. It was written from the
[specification](../spec/draft-1.1.md) alone, with no code from eDraft, and uses only the Python
standard library. Python 3.10 or later.

It is here to show that the specification is enough to build a conforming implementation, and to
give other implementers working code to compare with. It is small and plain on purpose: each
module follows one part of the specification, and the requirement ids (`[ANC-4]`, `[ENT-1]`, …)
appear in the code where it meets them.

## Conformance

| | |
|---|---|
| Classes claimed ([§2.3](../spec/draft-1.1.md#23-conformance-classes)) | **Reader**, and **Writer** with the **Canonical** profile |
| Conformance suite | Edition `1.1-review.1`: all 58 cases pass, the optional recovery cases both with and without the recovery |
| Optional behaviour | Reads archives with a damaged central directory from their local headers; rebuilds a damaged script from `script.fountain` ([FTN-3]). Both can be turned off. |

It is not an **Editor**: it has no editing operations, so it cannot promise to keep ids and
anchors through edits ([ID-2], [ANC-3]). Reading a file and writing the document back does keep
everything the file holds — unknown members, unknown and damaged parts ([§16](../spec/draft-1.1.md#16-preservation)) —
and an application can build an Editor on it.

Choices where the specification leaves room:

- A run that starts or ends inside a surrogate pair is kept as it is, not widened ([RUN-2] is a
  SHOULD).
- A damaged entry is carried as its bytes as they are stored in the archive, compressed or not, so
  that nothing is lost and nothing is decompressed past a limit.

## Install

```sh
python -m pip install ./python
```

## Use

```python
import draftformat

result = draftformat.read_file("The Kettle.draft")
if not result.opened:
    print("refused:", result.refusal)          # not-a-draft, over-limits, newer-major or no-script
else:
    for diagnostic in result.diagnostics:      # every condition the reader met (§14.2)
        print(diagnostic.kind, diagnostic)
    document = result.document                 # script, notes, title, parts it carries, …
    document.script["elements"][1]["text"] = "The kettle sings."
    draftformat.write_file("The Kettle.draft", document)   # canonical bytes, replaced in one step
```

`read_draft` and `write_draft` work on bytes. `Document` holds each part as the JSON value the file
holds, so nothing this version does not define is lost between reading and writing.
`draftformat.fountain.render` writes the script as Fountain; `draftformat.is_draft` recognises a
file by its bytes (§18).

`draftformat.convert` converts to and from FDX and Fountain. Every conversion returns what it left
out, as a list of losses with a code, a count and words for the person ([CONF-1], [REC-5]);
[docs/conversions.md](../docs/conversions.md) describes each direction.

```python
from draftformat import convert

imported = convert.import_file("The Kettle.fdx")           # or .fountain
draftformat.write_file("The Kettle.draft", imported.document)
for loss in imported.losses:
    print(loss.code, loss)                                 # e.g. layout: paragraph layout … (×12)

losses = convert.export_file(document, "The Kettle.fountain")
```

From the command line:

```sh
draftformat check "The Kettle.draft"      # what a reader finds; exit 0 clean, 1 diagnostics, 2 refused
draftformat show "The Kettle.draft"       # the document as JSON
draftformat fountain "The Kettle.draft"   # the script as Fountain
draftformat write kettle.json "The Kettle.draft"
draftformat import "The Kettle.fdx" "The Kettle.draft"      # prints what the conversion left out
draftformat export "The Kettle.draft" "The Kettle.fountain" # exit 0 nothing left out, 1 some, 2 failed
```

## Run the conformance suite and the tests

From the repository root:

```sh
python -m draftformat.conformance conformance        # add -v to list every case
python -m unittest discover -s python/tests
```

## Modules

| Module | Specification |
|---|---|
| `zipfmt` | The container and its limits (§4) |
| `ijson` | Strict I-JSON, the canonical form and the fingerprint form (§5) |
| `checks` | The rules of each JSON part (§6 to §11) |
| `text` | UTF-16 offsets (§12.3) |
| `anchors` | The words around a note, and finding them again (§13) |
| `reader` | Reading, integrity and recovery (§14, §15) |
| `writer` | Deterministic, canonical writing (§4.6, §5.2, §16) |
| `fountain` | The `script.fountain` rendition, and reading it back for recovery (§9) |
| `recognise` | Recognising a `.draft` file (§18) |
| `convert` | Converting to and from FDX and Fountain, with what each conversion leaves out (§2.3, §14.5, Appendix C) |
| `conformance` | The suite runner |

## Licence

[Apache License 2.0](../LICENSES/Apache-2.0.txt).
