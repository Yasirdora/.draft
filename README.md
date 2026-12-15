# Draft Screenplay Format

An open file format for screenplays: the `.draft` file.

A `.draft` file holds one screenplay — its text, a stable identity for every paragraph, notes
anchored to the exact words they are about, and optional production data such as revision sets,
locked pages and omitted scenes. It is a ZIP archive of JSON parts with a plain-text Fountain copy
inside, so any programming language can read it and a person with only an unzip tool can read the
script.

The format comes from [eDraft](https://edraft.xyz), which writes it today. This repository is where
it is specified in the open, so that any application can read and write it without any code from
eDraft.

## Status

**Version 1.1, public review draft 1** (`spec-1.1-review.1`), 15 December 2026. The review runs to
13 February 2027; comments are welcome as [issues](https://github.com/Yasirdora/.draft/issues).

The format is already in use: eDraft writes version 1.0 and 1.1 files. The review can clarify the
text and fix errors in it; it cannot change what a 1.1 file already means. After the review, the
text is published as the final edition of 1.1.

## Why another format

Two formats carry most screenplays between applications today. Final Draft's `.fdx` has production
depth but no published specification, and ties notes to bare character offsets that any other
tool's edit moves. Fountain is open and pleasant to write, but as plain text it has nowhere to keep
a stable identity for a line, the exact words a note is about, a thread of replies, or revision
sets.

A `.draft` file keeps Fountain's openness and FDX's production depth, and adds what neither has:

- **an identity for every paragraph**, kept through edits and never reused;
- **notes that stay on their words** — anchored by position *and* by quote and context, re-found
  after outside edits, and never silently moved or deleted;
- **defined behaviour for damaged files** — a file cut short or edited by hand opens as far as it
  can and says what it lost;
- **nothing lost between tools** — a conforming editor writes back everything it does not
  understand, including other applications' data;
- **deterministic bytes** — a canonical writer produces the same file for the same document on
  every platform, which suits version control and tests;
- **only open technology** — ZIP, JSON, UTF-8, SHA-256 and Fountain.

The [primer](docs/primer.md) explains the design in about ten minutes.

## A quick look

```
$ unzip -l examples/the-kettle.draft
  Length      Date    Time    Name
---------  ---------- -----   ----
       32  01-01-1980 00:00   mimetype
      872  01-01-1980 00:00   manifest.json
     3154  01-01-1980 00:00   script.json
     1354  01-01-1980 00:00   notes.json
      884  01-01-1980 00:00   script.fountain
---------                     -------
     6296                     5 files
```

One element of `script.json` — a paragraph of action, with a bold word and a highlight. Its `id`
stays with it through every edit; styles are runs over the text, counted in UTF-16 units:

```json
{
  "id": "9",
  "type": "action",
  "text": "The kettle screams. Mara doesn’t move.",
  "runs": [
    { "start": 11, "end": 18, "styles": ["Bold"] },
    { "start": 25, "end": 37, "styles": [], "highlight": "yellow" }
  ]
}
```

The [examples](examples/) folder has two complete files, each unpacked beside it: one script in
development, the same script in production after its Blue revisions.

## What is here

| | |
|---|---|
| [spec/draft-1.1.md](spec/draft-1.1.md) | **The specification**, version 1.1. Every requirement is numbered (`[ANC-4]`, `[ENT-1]`, …). |
| [docs/primer.md](docs/primer.md) | What the format is and why it is built this way. |
| [docs/implementers-guide.md](docs/implementers-guide.md) | How to build a reader or a writer, and what is easy to get wrong. |
| [docs/conversions.md](docs/conversions.md) | How the reference implementation converts to and from Final Draft and Fountain, and what each direction loses. |
| [docs/registrations/](docs/registrations/) | Drafts of the IANA media-type registration, a Library of Congress format description and a `file(1)` magic rule. Not yet submitted. |
| [schemas/1.1/](schemas/1.1/) | JSON Schemas (draft 2020-12) for every JSON part. |
| [conformance/](conformance/) | The conformance suite: 58 cases and vectors, as plain data. |
| [python/](python/) | A reference reader and canonical writer in standard-library Python, written from the specification alone, with converters to and from FDX and Fountain. It passes the whole suite. |
| [examples/](examples/) | *The Kettle*, an invented script, in development and in production, and a complete Writer in about 70 lines. |

## Implementing it

Pick the smallest class that does what you need ([§2.3](spec/draft-1.1.md#23-conformance-classes)):

| Class | For | |
|---|---|---|
| **Reader** | importers, viewers, converters, indexers | applies the limits, checks every part, reports what is wrong, never opens a file silently wrong |
| **Writer** | exporters | writes a valid container, manifest and `script.json` |
| **Editor** | applications that open, change and save | Reader and Writer, plus: keeps ids, keeps notes on their words, keeps what it does not understand |

**Canonical** is an extra profile for a Writer or an Editor that writes the same bytes for the same
document every time.

Start with the [implementer's guide](docs/implementers-guide.md), then test against the
[conformance suite](conformance/). To run the reference implementation and the suite:

```sh
python -m pip install ./python
python -m draftformat.conformance conformance
draftformat check examples/the-kettle.draft
```

If you implement the format, please say which classes you claim and which edition of the suite you
pass ([CONF-2]), and tell us in an issue: the final edition of 1.1 comes with a report on
implementations.

## Recognising a file

Recognise a `.draft` file by its bytes, not its name, because other programs use the extension for
other things. A conforming file starts with `PK\x03\x04`, has `mimetype` at offset 30 and
`application/vnd.edraft.draft+zip` at offset 38
([§18](spec/draft-1.1.md#18-recognising-a-draft-file)). The media type is
`application/vnd.edraft.draft+zip`; on Apple platforms the uniform type identifier is
`xyz.edraft.screenplay`.

## Taking part

Comments on the specification, bug reports and conformance cases are welcome as
[issues](https://github.com/Yasirdora/.draft/issues) and pull requests. See
[CONTRIBUTING.md](CONTRIBUTING.md) for how changes are made, [GOVERNANCE.md](GOVERNANCE.md) for how
decisions are made, and [SCOPE.md](SCOPE.md) for what the format covers. Report security problems
privately, as [SECURITY.md](SECURITY.md) describes. Everyone taking part follows the
[code of conduct](CODE_OF_CONDUCT.md).

## Licences

The specification and documents are under the
[Community Specification License 1.0](LICENSES/Community-Specification-License-1.0.md), which gives
every implementer a royalty-free patent licence. Code and schemas are under the
[Apache License 2.0](LICENSES/Apache-2.0.txt), and example and test files under
[CC0 1.0](LICENSES/CC0-1.0.txt). See [LICENSE.md](LICENSE.md). The name of the format and its
extension are free to use; see [TRADEMARKS.md](TRADEMARKS.md).
