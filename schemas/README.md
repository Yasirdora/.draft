# JSON Schemas

JSON Schema (draft 2020-12) for every JSON part of a version 1.1 `.draft` file.

| Part | Schema | Specification |
|---|---|---|
| `manifest.json` | [manifest.schema.json](1.1/manifest.schema.json) | §6 |
| `script.json` | [script.schema.json](1.1/script.schema.json) | §7 |
| `notes.json` | [notes.schema.json](1.1/notes.schema.json) | §8, §13 |
| `revisions.json` | [revisions.schema.json](1.1/revisions.schema.json) | §11.1 |
| `production.json` | [production.schema.json](1.1/production.schema.json) | §11.2 |
| `history/*.json` | [snapshot.schema.json](1.1/snapshot.schema.json) | §11.3 |

## What they check

A schema describes a part as a **writer** must produce it. A **reader** is more forgiving in the
places the specification names: it opens a file whose script identity, page words, note colour or
note label is malformed, and says so (§6.4, §6.5, §8.3). A part that fails its schema is therefore
not a valid part, but it is not always a file a reader refuses.

Some rules cannot be written as a schema, and a conforming reader checks them itself: ids that are
unique, style runs that are sorted and inside their text, every length counted in UTF-16 units,
digests that match, and anchors that point at existing elements. The
[conformance suite](../conformance/) tests those.

Every schema allows members it does not name. That is deliberate: an editor keeps data it does not
understand (§16), and a later minor version may add members.

## Identifiers

Each schema's `$id` is a permanent identifier under `https://edraft.xyz/schemas/draft/1.1/`. A
published schema never changes at its address: a correction is published under a new one. Until
those addresses serve the files, use the copies in this folder; validators resolve the references
between them by `$id`.

## Checking them

```sh
python -m pip install "jsonschema>=4.18"
python schemas/check_schemas.py
```

The check confirms that each schema is valid draft 2020-12, that every part written in the
conformance suite's write cases and the examples matches its schema, and that the parts the read
cases break on purpose fail it.
