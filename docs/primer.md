# A primer on the Draft Screenplay Format

*Informative. The [specification](../spec/draft-1.1.md) is the normative text; where this primer
and the specification differ, the specification is right.*

This primer explains what a `.draft` file is and why it is built the way it is, in about ten
minutes of reading. For the details of building a reader or a writer, see the
[implementer's guide](implementers-guide.md).

## The problem

A screenplay passes through many hands: writers, producers, directors, assistants, actors and
production offices, often in different applications. Two formats carry most of that traffic today,
and each leaves something out.

- **Final Draft's `.fdx`** carries production detail, but it is one vendor's XML with no published
  specification. A note is tied to a bare character offset, so an edit made by any other tool moves
  every note after it.
- **Fountain** is open and pleasant to write, but it is plain text. It has nowhere to keep a stable
  identity for a line, a highlight, the exact words a note is about, a thread of replies, or
  revision sets.

A `.draft` file keeps Fountain's openness and FDX's production depth, and adds what neither has:
an identity for every paragraph, notes that stay on their words through edits, defined behaviour
for damaged files, and a rule that no conforming tool loses another tool's data.

## A file at a glance

A `.draft` file is a ZIP archive. Unzip one and you find:

```
mimetype            application/vnd.edraft.draft+zip
manifest.json       what is inside, with a SHA-256 for every part
script.json         the title page and the script, element by element
notes.json          note threads, each anchored to words in the script
script.fountain     the same script as plain Fountain text
```

A file in production also has `revisions.json`, `production.json` and snapshots under `history/`.
The [examples](../examples/) folder has two complete files, unpacked beside them.

Every part is open technology: ZIP, JSON, UTF-8 and SHA-256. Any programming language can read
the format, and a person with only an unzip tool and a text editor can read the script in
`script.fountain`.

## The script

`script.json` holds the title page and a list of *elements* — one per paragraph — in order:

```json
{
  "id": "9",
  "type": "action",
  "text": "The kettle screams. Mara doesn’t move.",
  "runs": [
    {
      "start": 11,
      "end": 18,
      "styles": [
        "Bold"
      ]
    }
  ]
}
```

There are fourteen element types (scene, action, character, dialogue, parenthetical, transition,
and so on). The text holds no markup: bold, italic, highlights, revision marks and breakdown tags
are *runs* over the text, counted in UTF-16 units.

## Identity: every paragraph has a name

Every element has an `id` that stays with it while the text around it changes. Typing into a
paragraph, changing its type, or moving it keeps its id; splitting one keeps the id on the first
half. An id is never reused, so a note on a deleted line can never attach itself to a newer one.

That is what lets everything else point into the script safely: notes, locked pages and omitted
scenes all name elements by id.

## Notes stay on their words

A note in `notes.json` is a *thread*: one or more messages, a status history (open, resolved), and
an *anchor* saying where it is:

```json
{
  "element": "9",
  "start": 25,
  "end": 37,
  "quote": "doesn’t move",
  "prefix": "screams. Mara ",
  "suffix": "."
}
```

The anchor names the element, the position of the words, the words themselves, and a few words of
context on each side — the same idea as the W3C Web Annotation model. When a file has been changed
by a tool that did not move the note, a reader checks the anchor against the text and finds the
words again: in the same element, or, if that element is gone, anywhere in the script — but only
when they occur exactly once. The rule is *never guess*: a note is never deleted, and never moved
to other words without saying so. A note whose words cannot be found stays in the file, detached.

## Damage stays small

A file can be cut short in transit, edited by hand, or written by a buggy tool. The format defines
what a reader does in each case, in a *recovery ladder* (§14.2 of the specification):

- `script.json` comes early in the archive, so a file cut short after it still holds the script.
- Each part has a SHA-256 in the manifest; a part changed by a tool that did not update the
  manifest opens, and is reported as an *outside edit*.
- Damaged notes do not stop the script from opening.
- If `script.json` itself is damaged, a reader may rebuild the script from `script.fountain`.
- A reader never opens a file *silently* wrong: every condition it meets is reported, with a
  shared vocabulary of diagnostic codes. And it never opens an empty document in place of a
  damaged one.

Strict limits on sizes, compression ratio and JSON nesting mean that a file made to do harm cannot
exhaust a reader.

## Nothing is lost

A file can hold data from tools other than the one that has it open: a newer version of the
format, another application's extension, production data a simple editor does not use. A
conforming editor writes all of it back — every member it does not understand, every part it does
not understand, and the bytes of every damaged entry. Applications keep their own data in
namespaced extensions (`ext/com.example.app/…` for parts, an `ext` member for objects), so two
tools never collide.

## Deterministic files

A *canonical* writer writes the same bytes for the same document on every platform: entries in a
fixed order, JSON in a fixed layout, no timestamps in the archive. That makes `.draft` files
friendly to version control and lets a test pin a file byte for byte. To ask whether two files hold
the same script, compare the *fingerprints* in their manifests: a SHA-256 of the script's content,
independent of layout and of the application that wrote it.

## Versions

A file says which version of the specification it follows, and the lowest version an editor needs
to edit it without loss. A reader opens a newer minor version and carries what it does not know;
it opens read-only a file that says editing it needs a newer reader; and it refuses a newer major
version rather than guess. Within version 1.x, nothing a 1.x file means ever changes.

## Production

When a script goes into production its scene numbers and pages are locked and its changes go out
as coloured revision sets: White, Blue, Pink, Yellow and onwards. `revisions.json` records the
sets, `production.json` records the state, the locked pages and omitted scenes, and `history/`
keeps a snapshot of the script as issued in each set. A run's `revisionID` marks text changed in a
set. These parts are optional: a script in development has none of them.

## What a `.draft` file is not

It is not a page layout: pagination is the application's, except where production locks pages. It
is not a signed document: the checksums detect damage and outside edits, not authorship. And it has
no active content of any kind — no scripts, macros or links to fetch.

## Where to go next

- The [specification](../spec/draft-1.1.md), with every requirement numbered.
- The [implementer's guide](implementers-guide.md): practical advice and a minimal writer.
- The [JSON Schemas](../schemas/) and the [conformance suite](../conformance/).
- The [Python reference implementation](../python/).
