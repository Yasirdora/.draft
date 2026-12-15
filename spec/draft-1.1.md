# Draft Screenplay Format 1.1

**Public review draft 1 — 15 December 2026**

| | |
|---|---|
| Format version | 1.1 (the value `"1.1"` in a file) |
| This edition | `spec-1.1-review.1` |
| Editor | Yasir Dora |
| Review period | 15 December 2026 to 13 February 2027 |
| Comments | [Issues](https://github.com/Yasirdora/.draft/issues) in this repository |
| Licence | [Community Specification License 1.0](../LICENSES/Community-Specification-License-1.0.md) ([LICENSE.md](../LICENSE.md)) |

## Abstract

A `.draft` file holds one screenplay: its text, a stable identity for every
paragraph, notes anchored to the exact words they are about, and optional
production data — revision sets, locked pages, omitted scenes. The file is a
ZIP archive of JSON parts with a plain-text Fountain copy inside, so any
programming language can read it and a person with only an unzip tool can
read the script. A damaged file opens as far as it can and says what it
lost. A conforming editor keeps everything it does not understand.

This document specifies version 1.1 of the format. It is written so that an
application can read, write and edit `.draft` files without any code from
eDraft, the application the format comes from.

## Status of this document

This is the first public edition of the specification of a format that is
already in use: eDraft writes version 1.0 and 1.1 files. The review can
clarify the text and fix errors in it. It cannot change what a version 1.1
file already means; a change of that kind is recorded for a later version
of the format ([§15](#15-versions-and-compatibility)).

During the review period, comments are welcome as issues. The editor
answers each one in public and records the decision. After the period ends
and every substantive issue is resolved, this text is published as the
final edition of 1.1, together with a report on implementations.

Sections marked *informative* explain; every other section is normative.

## Contents

1. [Introduction](#1-introduction) *(informative)*
2. [Conformance](#2-conformance)
3. [Terms and notation](#3-terms-and-notation)
4. [The container](#4-the-container)
5. [JSON parts](#5-json-parts)
6. [`manifest.json`](#6-manifestjson)
7. [`script.json`](#7-scriptjson)
8. [`notes.json`](#8-notesjson)
9. [`script.fountain`](#9-scriptfountain)
10. [`origin/`](#10-origin)
11. [Production parts](#11-production-parts)
12. [Identity](#12-identity)
13. [Anchors](#13-anchors)
14. [Reading, integrity and recovery](#14-reading-integrity-and-recovery)
15. [Versions and compatibility](#15-versions-and-compatibility)
16. [Preservation](#16-preservation)
17. [Extensions](#17-extensions)
18. [Recognising a `.draft` file](#18-recognising-a-draft-file)
19. [Security considerations](#19-security-considerations)
20. [Privacy considerations](#20-privacy-considerations)
21. [Media type](#21-media-type)
22. [References](#22-references)

Appendices: [A. Diagnostic codes](#appendix-a-diagnostic-codes) ·
[B. Canonical member order](#appendix-b-canonical-member-order) ·
[C. Element types](#appendix-c-element-types) ·
[D. Changes from 1.0](#appendix-d-changes-from-10) ·
[E. Requirement index](#appendix-e-requirement-index)

---

## 1. Introduction

*Informative.*

### 1.1 Why this format exists

Screenplays move between many hands: writers, producers, directors,
assistants, actors, production offices. The files they move in were not
designed for that journey.

- **Final Draft's `.fdx`** is the de facto exchange format. It is one
  vendor's XML schema, with no published specification. A note is attached
  by a bare character offset, so any edit made without recounting moves
  every note after it, and a note has no replies and no resolved state. In
  eDraft's tests, Final Draft removed attributes it does not define when it
  saved a file, so other tools cannot rely on keeping their own data there.
- **Fountain** is an open plain-text markup and an excellent way to write.
  But plain text has nowhere to keep an identity for a line, a highlight,
  the exact words a note is about, a thread of replies, or production data.
  A note in Fountain sits between paragraphs, not on words.

`.draft` keeps what each does well — Fountain's openness and readability,
FDX's production depth — and adds what neither has: stable identity,
notes on words that are found again after edits, defined behaviour for
damaged files, and a rule that no conforming tool loses another tool's data.

### 1.2 Design goals

| # | Goal | Where |
|---|---|---|
| G1 | **Open.** Built only on open standards — ZIP, JSON, UTF-8, SHA-256 — and fully specified here. | §4, §5 |
| G2 | **Marks stay on their words.** A note, a highlight or any mark stays on its words through every edit. When its words are gone it is flagged, never silently moved. | §12, §13 |
| G3 | **Damage stays small.** A damaged file never crashes a conforming reader and never opens silently wrong. The script comes back whenever any copy of it is intact. | §14 |
| G4 | **Deterministic.** The same document written by the same writer is the same bytes on every platform. | §4.6, §5.2 |
| G5 | **Nothing is lost.** Opening and saving in a conforming editor keeps every part and member it does not understand. | §16 |
| G6 | **Readable without software.** An unzip tool and a text editor are enough to read the script. | §9 |
| G7 | **Opening never writes.** Opening a file never changes it. | §14.6 |

### 1.3 A file at a glance

A short script with notes, unzipped:

```
mimetype            application/vnd.edraft.draft+zip
manifest.json       what is inside, with a SHA-256 for every part
script.json         the title page and the script, element by element
notes.json          note threads, each anchored to words in the script
script.fountain     the same script as plain Fountain text
```

A script element:

```json
{
  "id": "2",
  "type": "action",
  "text": "The kettle screams. Mara doesn't move.",
  "runs": [
    {
      "start": 4,
      "end": 10,
      "styles": [],
      "highlight": "yellow"
    }
  ]
}
```

A note on the words "doesn't move":

```json
{
  "element": "2",
  "start": 25,
  "end": 37,
  "quote": "doesn't move",
  "prefix": "screams. Mara ",
  "suffix": "."
}
```

The examples folder of this repository holds complete files.

---

## 2. Conformance

### 2.1 Requirement language

The key words "MUST", "MUST NOT", "REQUIRED", "SHALL", "SHALL NOT",
"SHOULD", "SHOULD NOT", "RECOMMENDED", "NOT RECOMMENDED", "MAY" and
"OPTIONAL" in this document are to be interpreted as described in BCP 14
[RFC 2119] [RFC 8174] when, and only when, they appear in all capitals.

### 2.2 Requirement identifiers

Each normative requirement carries an identifier in brackets, such as
`[ZIP-1]`. Identifiers are stable across editions of this version: a
requirement that is removed leaves its identifier unused. The conformance
suite names the requirements each test case exercises.
[Appendix E](#appendix-e-requirement-index) lists them all.

### 2.3 Conformance classes

An implementation conforms to one or more of these classes. Each class is
useful on its own: an application that only imports `.draft` files needs to
be a Reader, and one that only exports them needs to be a Writer. The
classes are deliberately small, so that the cheapest useful implementation
is cheap.

| Class | Does | In short |
|---|---|---|
| **Reader** | Opens files to show, import or convert them. | Applies the limits, checks every part, uses what is valid, reports what is not, and never opens a file silently wrong. |
| **Writer** | Creates files from its own data, for example as an export. | Writes a valid container, manifest and `script.json`, and any other part it writes valid. |
| **Editor** | Opens a file, lets a person change it, and saves it back. | Reader and Writer, plus: keeps ids, keeps anchors on their words, and keeps everything it does not understand. |

**Canonical** is a profile that a Writer or an Editor may claim in
addition. A canonical writer produces the same bytes for the same document
every time ([§4.6](#46-deterministic-writing), [§5.2](#52-canonical-form)).
eDraft is a canonical Editor.

Every requirement in this document says which classes it binds: "a reader",
"a writer", "an editor", or "a canonical writer". A requirement on "a
writer" binds Writers, Editors and canonical writers alike.

**[CONF-1]** A Reader that converts a `.draft` file into another format
SHOULD tell the person what the other format cannot hold, as
[§14.5](#145-what-a-reader-tells-the-person) describes.

**[CONF-2]** An implementation MUST NOT claim a class unless it meets every
requirement that binds that class. It SHOULD publish which classes it
claims and the edition of the conformance suite it passes.

### 2.4 Diagnostics

A reader *reports* a condition when it makes it known to the person or to
the program that called it. This document names each condition with a
diagnostic code ([Appendix A](#appendix-a-diagnostic-codes)). The codes are
the shared vocabulary of the conformance suite. An implementation is not
required to show the codes themselves; how it words a condition is its own
choice.

### 2.5 The conformance suite

The `conformance/` folder of this repository holds files and the results a
conforming implementation produces from them. Where the suite and this text
disagree, this text governs, and the disagreement is a bug in the suite.

---

## 3. Terms and notation

**Document.** One screenplay and everything that belongs to it, as held in
memory by an implementation.

**File.** The bytes of a `.draft` archive.

**Entry.** One member of the ZIP archive, named by its path.

**Part.** An entry other than `mimetype` and `manifest.json`.

**Member.** A name–value pair of a JSON object.

**Element.** One paragraph of the script: a scene heading, a line of
action, a character cue, and so on ([§7](#7-scriptjson)).

**Thread.** One note: an anchor, one or more messages, and a status
history ([§8](#8-notesjson)).

**Anchor.** Where a thread is: an element, and optionally the words in it
([§13](#13-anchors)).

**Id.** A string of 1 to 64 characters, each one of `A`–`Z`, `a`–`z`,
`0`–`9`, `_` and `-` — the pattern `^[A-Za-z0-9_-]{1,64}$`.

**UTF-16 unit.** One 16-bit code unit of a string's UTF-16 encoding. Every
offset and length in a `.draft` file counts UTF-16 units
([§12.3](#123-offsets)).

**Integer.** A JSON number with no fraction and no exponent, in the range
−(2⁵³−1) to 2⁵³−1.

**Timestamp.** A string in the RFC 3339 `date-time` form, in UTC, for
example `2026-09-18T10:02:00Z`.

**Writer, Reader, Editor.** The conformance classes of
[§2.3](#23-conformance-classes). Where the text says "a writer", it means
any implementation while it writes a file; likewise for "a reader".

In member tables, *Type* names the JSON type, and *Required* says whether
the member must be present. A member that is not required is *optional*:
absent means "not set", and a writer omits it rather than writing `null`.
No member of this version takes the value `null`.

---

## 4. The container

### 4.1 ZIP profile

A `.draft` file is a ZIP archive [APPNOTE] within the profile of ISO/IEC
21320-1 [ISO21320]:

- **[ZIP-1]** Every entry is stored (method 0) or deflated (method 8). A
  reader MUST NOT decompress any other method; such an entry is damaged
  ([§14.2](#142-the-recovery-ladder)).
- **[ZIP-2]** No entry is encrypted (general-purpose bit 0). A reader MUST
  treat an encrypted entry as damaged.
- **[ZIP-3]** The archive is on a single disk and does not use ZIP64. A
  writer MUST NOT write ZIP64 records; a reader MAY refuse a ZIP64 archive.
  The limits of [§4.5](#45-limits) keep every valid file far below the
  sizes that need ZIP64.
- **[ZIP-4]** Entry names are UTF-8. A writer MUST set general-purpose bit
  11 on every entry whose name contains a byte above `0x7F`, and only on
  those. A reader MUST decode names as UTF-8 whether bit 11 is set or not;
  a name that is not valid UTF-8 is an invalid name ([§4.3](#43-entry-names)).
- **[ZIP-5]** A writer MUST NOT write directory entries, data descriptors
  (general-purpose bit 3), extra fields, entry comments or an archive
  comment. A reader SHOULD read an archive that has data descriptors or
  extra fields when its central directory is intact, because general ZIP
  tools write them.

### 4.2 Entries

| Path | Present | Content |
|---|---|---|
| `mimetype` | always | The media type, [§4.4](#44-the-mimetype-entry) |
| `manifest.json` | always | [§6](#6-manifestjson) |
| `script.json` | always | [§7](#7-scriptjson) |
| `notes.json` | when the document has threads | [§8](#8-notesjson) |
| `script.fountain` | always | [§9](#9-scriptfountain) |
| `revisions.json` | when the document has production data | [§11.1](#111-revisionsjson) |
| `production.json` | when the document has production data | [§11.2](#112-productionjson) |
| `history/…` | optional | [§11.3](#113-history) |
| `origin/…` | when the document has an origin | [§10](#10-origin) |
| `damaged/…` | when an editor carries a damaged entry | [§16.3](#163-damaged-entries) |
| `ext/<reverse-domain>/…` | optional | [§17](#17-extensions) |

**[ENT-1]** A canonical writer MUST write entries in this order:
`mimetype`, `manifest.json`, `script.json`, `notes.json`, `script.fountain`,
`revisions.json`, `production.json`; then every entry under `history/`,
then under `origin/`, then every other entry that is not under `ext/`,
then every entry under `ext/`. Within each of these four groups, entries
are sorted by the UTF-16 units of their names, compared unit by unit.
`revisions.json` and `production.json` take their places in the first list
only when the writer writes them from production data it uses. A production
part that it carries without using — one it does not understand ([PRD-6])
or a damaged one ([§16.3](#163-damaged-entries)) — is one of the other
entries. `notes.json` takes its place whether the writer writes it or
carries it damaged. Every other writer SHOULD write the same order, and MUST write `mimetype`
first ([MIME-1]) and `script.json` before any part other than
`manifest.json`.

Writing the script before anything else of size means that a file cut
short in transit still holds the script ([§14.2](#142-the-recovery-ladder)).

**[ENT-2]** All other names at the top level, and all names under
`history/`, `origin/` and `damaged/`, are reserved for this specification.
A writer MUST NOT create an entry with a reserved name except as this
specification defines it. A reader MUST carry an entry it does not know
([§16](#16-preservation)).

### 4.3 Entry names

**[NAME-1]** An entry name MUST be a relative path that:

- is not empty, and neither begins nor ends with `/`;
- contains no `\`, and no character in the ranges U+0000–U+001F or U+007F;
- does not begin with a drive letter (a letter followed by `:`);
- has no empty segment, and no segment that is `.` or `..`, where segments
  are the parts between `/` characters.

**[NAME-2]** No two entries may have names that are equal after Unicode
normalization form C [UAX15] followed by the Unicode default lowercase
mapping [Unicode, §3.13]. A reader uses the first such entry in archive
order; it MUST report each later one (`duplicate-entry`) and carry it as a
damaged entry ([§16.3](#163-damaged-entries)).

**[NAME-3]** A reader MUST report an entry whose name breaks [NAME-1] or is
not valid UTF-8 (`invalid-entry-name`), MUST NOT use it as a part, and
carries it as a damaged entry.

**[NAME-4]** A reader MUST NOT create a file or folder on disk from an
entry name.

### 4.4 The `mimetype` entry

**[MIME-1]** A writer MUST write `mimetype` as the first entry, stored
(method 0), containing exactly the 32 ASCII bytes
`application/vnd.edraft.draft+zip`, with no line ending.

With a name of 8 bytes and no extra field, the media type then begins at
byte 38 of the file, so a file names its own type in its first bytes. This
is the rule EPUB and OpenDocument use.

**[MIME-2]** A reader that finds no `mimetype` entry reports
`mimetype-missing`. A reader that finds one that is not first, is damaged,
or holds anything else reports `mimetype-wrong`. In both cases the reader
MUST go on reading the file: the media type identifies the file, it does
not hold the script.

### 4.5 Limits

**[LIM-1]** A reader MUST apply these limits before it decompresses or
parses the data they guard, and MAY apply lower ones:

| Limit | Value | What happens when it is exceeded |
|---|---|---|
| Size of the file | 128 MiB | The file is refused (`over-limits`). |
| Entries in the archive | 512 | The file is refused (`over-limits`). |
| Uncompressed size of one entry | 64 MiB | The entry is damaged. |
| Uncompressed size of all entries | 128 MiB | Each entry that would pass the total is damaged. |
| Compression ratio of a deflated entry | 200 : 1 (uncompressed to compressed) | The entry is damaged. |
| JSON nesting depth | 64 | The JSON part is invalid ([§5.1](#51-i-json)). |
| Elements in `script.json` | 100,000 | `script.json` is invalid. |
| UTF-16 units in one element's `text` | 1,000,000 | `script.json` is invalid. |
| Title-page lines | 100 | `script.json` is invalid. |

**[LIM-2]** A reader MUST enforce the size limits on the bytes it actually
produces while decompressing, not only on the sizes an entry declares. An
entry that declares one size and inflates to another is damaged.

**[LIM-3]** A writer MUST NOT write a file that exceeds any of these limits.

### 4.6 Deterministic writing

A canonical writer follows these rules, and so writes the same bytes for
the same document every time, on every platform. That is what lets a test
pin a file byte for byte. Other writers SHOULD follow them: they cost
little, and they keep a writer's own clock and platform out of the file.

**[DET-1]** In a file written by a canonical writer, every local file
header and central directory record MUST have:
version needed to extract 20; general-purpose flags 0, or `0x0800` under
[ZIP-4]; last-modified time `0x0000` and date `0x0021` (1980-01-01, the
earliest DOS date, so that no clock is recorded); extra field length 0.
Every central directory record MUST also have: version made by 20; file
comment length 0; disk number 0; internal and external attributes 0.

**[DET-2]** In a file written by a canonical writer, the end of central
directory record MUST have disk numbers 0, both entry counts equal to the
number of entries, and comment length 0.

**[DET-3]** A writer SHOULD store every entry (method 0). Stored files are
readable by every unzip tool ever shipped, and the output of deflate is not
promised to be the same across versions of a compression library. A
canonical writer that deflates MUST still produce the same bytes for the
same document every time.

**[DET-4]** A canonical writer MUST write every JSON part in the canonical
form of [§5.2](#52-canonical-form), in the entry order of [ENT-1], and
MUST write `script.fountain` ([§9](#9-scriptfountain)).

Determinism holds for one writer. Two different writers of the same
document produce different bytes: their `writer` member differs, and so
may their Fountain renditions ([§9](#9-scriptfountain)). To ask whether two
files hold the same script, compare their script fingerprints
([§6.3](#63-fingerprints)).

---

## 5. JSON parts

### 5.1 I-JSON

**[JSON-1]** Every part whose name ends in `.json` MUST be I-JSON [RFC 7493]
in this profile:

- UTF-8 with no byte-order mark;
- no object with two members of the same name;
- every number an integer ([§3](#3-terms-and-notation)): no fraction, no
  exponent, and no leading zeros;
- every string well-formed: no unpaired surrogate, before or after
  escapes are decoded; no unescaped character below U+0020;
- whitespace only from space, tab, line feed and carriage return;
- nested at most 64 levels deep. The outermost value is at level 1, and
  every value in an array or object, scalars included, is one level deeper
  than the array or object: in `[[1]]` the `1` is at level 3.

**[JSON-2]** A reader MUST treat a part that breaks [JSON-1] as invalid. A
reader MUST accept any I-JSON that meets [JSON-1], whatever its whitespace,
escapes or member order.

### 5.2 Canonical form

**[JSON-3]** A canonical writer MUST write each JSON part in this
canonical form, and every other writer SHOULD:

1. An object with no members is `{}`; an array with no items is `[]`.
2. Otherwise each member, or each item, is on its own line, indented two
   spaces more than the line that opened it. A member is written as its
   quoted name, `: ` (a colon and a space), and its value. Members and items
   are separated by `,` at the end of the line. The closing `}` or `]` is on
   its own line at the indentation of the line that opened it.
3. Lines end with a line feed (U+000A), and the part ends with one.
4. A string is written as ECMAScript's `JSON.stringify` writes it
   [ECMA-262]: `"` and `\` are escaped as `\"` and `\\`; U+0008, U+000C,
   U+000A, U+000D and U+0009 as `\b`, `\f`, `\n`, `\r` and `\t`; every other
   character below U+0020 as `\u` and four lowercase hexadecimal digits;
   every other character as itself, unescaped.
5. An integer is written in decimal with no leading zeros, `-` for a
   negative value, and `0` for zero.
6. In every object, the members this specification defines come first, in
   the order [Appendix B](#appendix-b-canonical-member-order) gives; then
   every other member, in the order it was read.

An example of the form, the start of a `script.json`:

```json
{
  "titlePage": [],
  "elements": [
    {
      "id": "1",
      "type": "scene",
      "text": "INT. KITCHEN - NIGHT"
    }
  ],
  "nextId": "2"
}
```

### 5.3 The fingerprint form

**[JSON-4]** Where this specification takes the SHA-256 of a JSON value's
*fingerprint form*, the value is serialised by the JSON Canonicalization
Scheme [RFC 8785]: no whitespace, object members sorted by the UTF-16 units
of their names, strings and integers as in [JSON-3], then encoded as UTF-8.

---

## 6. `manifest.json`

The manifest says what the file is and what is inside it, so a program can
list, check and identify a file without reading the script.

### 6.1 Members

| Member | Type | Required | Rule |
|---|---|---|---|
| `format` | string | yes | Exactly `"draft"`. |
| `version` | string | yes | The version of this specification the file follows ([§15](#15-versions-and-compatibility)). |
| `minReader` | string | yes | The lowest version an editor must implement to edit the file without loss ([§15.1](#151-version-and-minreader)). |
| `writer` | object | yes | The application that wrote the file: `name` and `version`, both strings, both required. |
| `title` | string | no | The document's title, so a list of files can show it without reading the script. |
| `parts` | array | yes | One object for every part ([§6.2](#62-parts)). |
| `fingerprints` | object | yes | [§6.3](#63-fingerprints). |
| `script` | string | no | The script's identity ([§6.4](#64-script-identity)). *Since 1.1.* |
| `pageWords` | string | no | The language of the page furniture ([§6.5](#65-page-words)). *Since 1.1.* |

`version` and `minReader` have the form `major.minor`: two decimal numbers
with no leading zeros, each of at most nine digits, separated by a full
stop — the pattern `^(0|[1-9][0-9]{0,8})\.(0|[1-9][0-9]{0,8})$`.

**[MAN-1]** A writer MUST write a `manifest.json` that satisfies this
table.

**[MAN-2]** A writer MUST write `version` `"1.1"` when the manifest holds
`script` or `pageWords`, and `"1.0"` otherwise, and MUST write `minReader`
`"1.0"`. A file that uses no member added in 1.1 is then exactly a 1.0
file, and every 1.0 reader reads it as one.

**[MAN-3]** The manifest holds no timestamps. The dates of a file are the
file system's; a date inside the bytes would make two saves of the same
document differ.

`writer` is information for people and for bug reports. **[MAN-4]** A
reader SHOULD NOT change how it reads a file because of the `writer` it
names.

### 6.2 Parts

Each item of `parts` is an object:

| Member | Type | Required | Rule |
|---|---|---|---|
| `path` | string | yes | The entry's name. |
| `sha256` | string | yes | The SHA-256 [FIPS 180-4] of the entry's uncompressed bytes, as 64 lowercase hexadecimal digits. |
| `size` | integer | yes | The number of the entry's uncompressed bytes. |

**[MAN-5]** A writer MUST list every entry except `mimetype` and
`manifest.json` exactly once, in archive order. The manifest does not list
itself: its own digest could not be inside it.

**[MAN-6]** A reader MUST report each listed path that has no entry
(`missing-part`) and each entry other than `mimetype` and `manifest.json`
that is not listed (`unlisted-part`).

**[MAN-7]** A reader MUST compare the SHA-256 of each part it uses with the
digest the manifest lists for it. When the part is otherwise valid and the
digests differ, the reader MUST report `outside-edit` and use the part. The
mismatch shows that the part and its manifest disagree — most often because
a tool that does not update the manifest changed the part. It does not
prove who changed it: no checksum in this format authenticates an author.

**[MAN-8]** When `manifest.json` is missing, is not valid I-JSON, or does
not satisfy [§6.1](#61-members), a reader MUST report
`manifest-unreadable` and go on reading the parts as this version of the
specification describes them, without the manifest's digests and title.
The manifest describes the script; it does not hold it.

### 6.3 Fingerprints

`fingerprints` is an object:

| Member | Type | Required | Rule |
|---|---|---|---|
| `script` | string | yes | The SHA-256 of the fingerprint form ([§5.3](#53-the-fingerprint-form)) of the `script.json` value, as 64 lowercase hexadecimal digits. |
| `notes` | string | when `notes.json` is written | The same for the `notes.json` value. |

**[FP-1]** A writer MUST compute each fingerprint from the value it writes
in the part, and MUST write `notes` exactly when it writes `notes.json`.

A fingerprint names a script independently of its notes, its compression,
its JSON layout and the application that wrote it. Two files with the same
script fingerprint hold the same `script.json` value — the same elements,
the same text and marks, the same ids and the same `nextId`. It is a test
of identical content, not of similar content: two scripts that read the
same on the page but carry different ids have different fingerprints.

**[FP-2]** A reader is not required to verify fingerprints; the part
digests ([MAN-7]) are the integrity check. A program that compares two
files by fingerprint SHOULD recompute the fingerprints from the parts when
either file has reported `outside-edit` for `script.json` or `notes.json`.

### 6.4 Script identity

*Since 1.1.* `script` is a UUID [RFC 9562] in its canonical textual form —
32 hexadecimal digits in groups of 8, 4, 4, 4 and 12 separated by hyphens,
in either case. It names the script across devices and copies: two files
with the same identity are versions of the same script, whatever their
content. It lets an application that keeps material outside the file — a
voice note recorded on a phone, say — find the script it belongs to.

**[SID-1]** An editor MUST keep a valid identity when it saves the same
document. A writer MAY give an identity to a document that has none. A
writer MUST NOT give one document's identity to an unrelated document.

**[SID-2]** A writer MUST NOT write the identity into any part, and MUST
NOT export it to any other format. It lives in the manifest and nowhere
else.

**[SID-3]** When `script` is present but is not a UUID, a reader MUST
report `script-identity-malformed`, MUST open the document, and treats it
as having no identity. An editor drops the malformed value on its next
save. A broken link is never a reason to keep a writer from their script.

### 6.5 Page words

*Since 1.1.* `pageWords` names the language of the words a paginated
script prints for its own page furniture. Its only value in this version is
`"de"`, German. Its absence means English.

| | English (absent) | German (`"de"`) |
|---|---|---|
| A speech continued on the next page | `(MORE)` | `(MEHR)` |
| The cue of a continued speech | `NAME (CONT'D)` | `NAME (FORTS.)` |
| An omitted scene | `OMITTED` | `ENTFÄLLT` |

**[PW-1]** A writer MUST write `pageWords` only for German, and MUST NOT
write `"en"`: English is the member's absence.

**[PW-2]** When `pageWords` holds any other value, a reader MUST report
`page-words-malformed`, MUST open the document, and uses English. An editor
drops the value on its next save.

**[PW-3]** The words are produced when the script is paginated. A writer
MUST NOT write them into a part or export them as part of the text.

---

## 7. `script.json`

`script.json` is the script: its title page and its elements, in order. It
is the authoritative copy of the text whenever it is valid.

### 7.1 The script object

| Member | Type | Required | Rule |
|---|---|---|---|
| `titlePage` | array | yes | Title-page lines ([§7.2](#72-title-page-lines)), at most 100. May be empty. |
| `elements` | array | yes | Elements ([§7.3](#73-elements)), in script order, at most 100,000. May be empty. |
| `nextId` | string | yes | An id ([§12.2](#122-nextid)). |

### 7.2 Title-page lines

The title page is a list of lines, top to bottom. A blank line is a line
with empty text: the blank lines carry the page's vertical rhythm, so they
are kept as lines, not recomputed.

| Member | Type | Required | Rule |
|---|---|---|---|
| `text` | string | yes | The line's text. May be empty. |
| `key` | string | no | A label an editor may give a line it created, such as `"Title"` or `"Contact"`. It has no meaning a reader must act on. |
| `alignment` | string | no | `"left"`, `"center"` or `"right"`. Absent means centred. |
| `runs` | array | no | Style runs over `text` ([§7.4](#74-style-runs)). |

### 7.3 Elements

| Member | Type | Required | Rule |
|---|---|---|---|
| `id` | string | yes | An id ([§12.1](#121-element-ids)), unique among the elements. |
| `type` | string | yes | One of the fourteen types of [Appendix C](#appendix-c-element-types). |
| `text` | string | yes | The element's text, without markup. At most 1,000,000 UTF-16 units. May be empty. |
| `runs` | array | no | Style runs over `text` ([§7.4](#74-style-runs)). Absent means no styling. |
| `dual` | boolean | no | On a `character` element: `true` marks the second speaker of a dual-dialogue pair. That cue and the speech after it print beside the speech before it. |
| `sceneNumber` | string | no | On a `scene` element: the scene's number as printed, such as `"12"`, `"12A"` or `"A12"`. |
| `depth` | integer | no | On a `section` element: the outline level, 1 to 10. |

**[SCR-1]** A reader MUST treat `script.json` as invalid when it breaks any
rule of [§7.1](#71-the-script-object) to [§7.4](#74-style-runs), including
an element whose `type` is not one of the fourteen. In version 1.x the set
of element types is closed.

**[SCR-2]** `dual`, `sceneNumber` and `depth` have meaning only on the
types named above. A writer SHOULD NOT write them on other types; a reader
ignores them there, and an editor keeps them.

**[SCR-3]** A writer SHOULD write `depth` on every `section` element. A
reader treats a `section` with no `depth` as level 1.

**[SCR-4]** Text is stored as the writer typed it. A writer and an editor
MUST NOT change the Unicode normalization of text they did not change: a
change of normalization moves every offset after it. Inside an element, a
line break is U+000A; a writer SHOULD NOT write U+000D.

**[SCR-5]** Text holds no Fountain or other markup. Emphasis and marks are
style runs; capitals that are only displayed, such as a title the writer
typed in lower case, are an `AllCaps` run over text kept as typed.

### 7.4 Style runs

A run gives a span of text its styles and marks.

| Member | Type | Required | Rule |
|---|---|---|---|
| `start` | integer | yes | Where the span begins, in UTF-16 units of the text. |
| `end` | integer | yes | Where it ends, exclusive. |
| `styles` | array | yes | Style names, each at most once: `Bold`, `Italic`, `Underline`, `Strikeout`, `AllCaps`, `HiddenText`. May be empty, for a run that only marks. |
| `highlight` | string | no | The highlight colour. Its only value in this version is `"yellow"`. |
| `revisionID` | integer | no | The revision set that changed this text ([§11.1](#111-revisionsjson)). |
| `tagNumbers` | array of integers | no | The breakdown tags on this text ([§11.2](#112-productionjson)). |

`AllCaps` displays the text in capitals without changing it. `HiddenText`
is text that does not print.

**[RUN-1]** In each `runs` array: every run has `0 ≤ start < end ≤` the
length of the text in UTF-16 units; and every run starts at or after the
end of the run before it. A reader MUST treat a `runs` array that breaks
this rule, or holds an unknown style or highlight, as invalid, and so the
object that holds it.

**[RUN-2]** A writer MUST NOT write a run whose `start` or `end` falls
between the two halves of a surrogate pair. A reader that meets one SHOULD
widen the run to the whole character.

**[RUN-3]** A canonical writer MUST write runs in canonical form, and every
other writer SHOULD: styles in the order of the table above; no run that
carries nothing (no style, highlight, `revisionID` or `tagNumbers`); and no
two adjacent runs (one's `end` equal to the next one's `start`) with equal
styles, `highlight`, `revisionID` and `tagNumbers` — such runs are merged
into one. A reader MUST accept runs that are not merged.

---

## 8. `notes.json`

`notes.json` holds the document's notes as threads. It is present when the
document has at least one thread.

### 8.1 The notes object

| Member | Type | Required | Rule |
|---|---|---|---|
| `threads` | array | yes | Threads, in the order the document keeps them. |
| `nextId` | string | yes | An id ([§12.2](#122-nextid)). |

**[NOTE-1]** Every thread id and every message id MUST be unique across the
whole of `notes.json`: threads and messages share one set of ids.

### 8.2 Threads

| Member | Type | Required | Rule |
|---|---|---|---|
| `id` | string | yes | An id. |
| `anchor` | object | no | Where the thread is ([§13](#13-anchors)). Absent means the thread is *detached*: kept and listed, but on no line. |
| `label` | string | no | The note's category in words, such as `"Alt Scenes"`. Not empty. |
| `messages` | array | yes | At least one message ([§8.3](#83-messages)), in the order they were written. |
| `status` | array | no | The thread's status history ([§8.4](#84-status)). |

### 8.3 Messages

| Member | Type | Required | Rule |
|---|---|---|---|
| `id` | string | yes | An id. |
| `text` | string | yes | What the message says. |
| `by` | string | no | The author's name as the author gave it. Absent when unknown. |
| `role` | string | no | The author's role, such as `"Director"`. |
| `colour` | string | no | One of `blue`, `orange`, `green`, `purple`, `pink`, `teal`, `indigo`, `mint`, `cyan`, `brown`. |
| `at` | string | no | When it was written: a timestamp ([§3](#3-terms-and-notation)). |
| `source` | object | no | Where an imported message came from ([§8.5](#85-imported-messages)). |

A thread's colour is the colour of its first message.

**[NOTE-2]** A writer SHOULD NOT fill `by` from the name of an operating
system account or other system identity. The author is the name the person
gives; a note carries it because they chose to sign it.

**[NOTE-3]** A writer MUST write `at` as a timestamp. A reader MUST NOT
reject a message whose `at` is another string.

**[NOTE-4]** A reader MUST NOT reject a file, or open it read-only, because
of a `colour` that is not one of the ten or a `label` that is empty or not
a string. It does not show that value. An editor that keeps the thread
keeps the value as it was, unless the person sets a new one.

### 8.4 Status

Each item of `status` is an object:

| Member | Type | Required | Rule |
|---|---|---|---|
| `state` | string | yes | `"open"` or `"resolved"`. |
| `by` | string | no | Who changed the state. |
| `at` | string | no | When: a timestamp. |

A thread's state is the `state` of the last item of `status`, or `"open"`
when there is none. **[NOTE-5]** Resolving a thread appends to `status`; an
editor MUST NOT delete a thread because it is resolved.

### 8.5 Imported messages

`source` names where an imported message came from, so that importing the
same material twice adds nothing. Its members are strings:

| Member | Meaning |
|---|---|
| `fdx` | The Final Draft ScriptNote the message came from. |
| `pdf` | The PDF annotation the message came from: its `/NM`, or a stable key computed from it. |

**[NOTE-6]** An importer that finds a message whose `source` matches what
it is importing SHOULD NOT import it again. Other members of `source` are
reserved for later versions of this specification; tools use
[§17](#17-extensions) for their own.

---

## 9. `script.fountain`

`script.fountain` is a Fountain [Fountain] rendition of the script and its
notes, in UTF-8 with no byte-order mark and with U+000A line ends. It
exists for three readers: a person with only an unzip tool and a text
editor; system previews and search indexes; and recovery, when
`script.json` is damaged.

**[FTN-1]** A canonical writer MUST write `script.fountain` with every
save. Every other writer SHOULD write it, and MUST write it only if the
rendition is faithful to `script.json` within what Fountain can express. A
wrong rendition is worse than none: it is the copy recovery would use.

**[FTN-2]** The rendition is never authoritative. A reader MUST use
`script.json` whenever it is valid, and MUST NOT treat a change made only
to the rendition as a change to the document.

**[FTN-3]** When `script.json` is unusable and the rendition is valid
UTF-8, a reader MAY rebuild the script from the rendition. A reader that
does so MUST report `script-from-rendition`, gives every element a new id,
and re-finds every anchor by its words alone ([§13.3](#133-re-finding-an-anchor)).

Fountain cannot hold element ids, highlights, the exact words a note is
on, thread status, or production data, so a script rebuilt from its
rendition has none of them.

---

## 10. `origin/`

When a document was converted from another file, the original's bytes may
travel with it, so that exporting back to that format can change only what
the writer changed and keep everything else the original held.

| Path | Holds |
|---|---|
| `origin/source.fdx` | The Final Draft file the document came from. |
| `origin/source.fountain` | The Fountain file, or the text-only `.draft` of an earlier eDraft, the document came from. |

**[ORG-1]** A writer MUST NOT change an origin part. An editor MUST carry
every origin part byte for byte, unless the person chooses to remove it.

**[ORG-2]** Other names under `origin/` are reserved for later versions of
this specification.

An origin can hold what the writer has since deleted from the script
([§20](#20-privacy-considerations)).

---

## 11. Production parts

When a script goes into production, its pages and scene numbers are locked
and its changes go out as coloured revision sets. These parts record that.
They are optional: a document in development has none of them.

### 11.1 `revisions.json`

| Member | Type | Required | Rule |
|---|---|---|---|
| `sets` | array | yes | Revision sets, oldest first ([§11.1.1](#1111-revision-sets)). The last is the current issue. May be empty. |
| `nextId` | string | yes | An id. |

#### 11.1.1 Revision sets

| Member | Type | Required | Rule |
|---|---|---|---|
| `id` | string | yes | An id, unique in `sets`. |
| `colour` | string | yes | The set's colour ([§11.1.2](#1112-revision-colours)). |
| `mark` | string | no | The mark printed in the margin beside changed lines, usually `"*"`. |
| `name` | string | no | A display name, such as `"Blue Revisions"`. |
| `at` | string | no | When the set was issued: a timestamp. |
| `snapshot` | string | yes | The path of the script as issued ([§11.3](#113-history)). |

**[REV-1]** A set is immutable once written: an editor MUST NOT change or
remove it. A new issue appends a new set.

**[REV-2]** A run's `revisionID` names the set whose `id` is that integer
written in decimal with no leading zeros. A writer that creates sets which
runs refer to MUST give them such ids.

#### 11.1.2 Revision colours

The colours follow the industry's standard sequence: `White`, `Blue`,
`Pink`, `Yellow`, `Green`, `Goldenrod`, `Buff`, `Salmon`, `Cherry`. After
`Cherry` the sequence starts again as `Double White`, `Double Blue`, …,
then `Triple White`, …, and after that `White (pass 4)`, `Blue (pass 4)`,
and so on. A production may skip colours.

**[REV-3]** `colour` MUST be one of the nine names, the same preceded by
`Double ` or `Triple `, or one of the nine followed by ` (pass N)` where N
is a decimal number of 4 or more with no leading zeros.

### 11.2 `production.json`

| Member | Type | Required | Rule |
|---|---|---|---|
| `state` | string | yes | `"development"`, `"prepared"`, `"issued"` or `"archived"` ([§11.2.1](#1121-states)). |
| `sceneNumbers` | object | no | `locked`, a boolean: whether scene numbers are locked. |
| `pages` | object | no | Locked pages ([§11.2.2](#1122-locked-pages)). |
| `omissions` | array | no | Omitted scenes ([§11.2.3](#1123-omissions)). |
| `tags` | array | no | Breakdown tag definitions: each an object with `id` (a non-empty string) and `label` (a string). |
| `delivery` | object | no | Print options: `moreAndContinueds` and `sceneNumbersOnRight`, both booleans, both optional. |

A run's `tagNumbers` holds integers; each names the tag whose `id` is that
integer written in decimal.

#### 11.2.1 States

| State | Means |
|---|---|
| `development` | The script is being written. Scene numbers, if any, may change. |
| `prepared` | Scene numbers are locked and pages are mapped; nothing has been issued. |
| `issued` | At least one revision set has gone out. `revisions.json` has at least one set. |
| `archived` | The production is over. The file is a record. |

**[PRD-1]** A file's parts MUST agree with its state. A reader that sees
`"issued"` with no `revisions.json`, or with an empty `sets`, MUST report
`state-contradiction`; a reader SHOULD report any other disagreement it
detects the same way. A reader MUST NOT silently choose one side of a
contradiction.

**[PRD-2]** While `sceneNumbers.locked` is `true`, an editor MUST NOT change
an existing scene's `sceneNumber`. A new scene takes a number with a letter
next to its neighbour's, such as `12A`.

#### 11.2.2 Locked pages

`pages` has two optional members. `fingerprint` names the layout the page
map was made with: `paginator` and `paper` (strings) and `sha256` (64
lowercase hexadecimal digits), all required. `locks` is the page map: an
array of pages in reading order, each with:

| Member | Type | Required | Rule |
|---|---|---|---|
| `label` | string | yes | What the page says in its corner, such as `"12"` or `"12A"`. |
| `start` | object | yes | Where the page begins: `element` (an element id) and `offset` (an integer ≥ 0, in UTF-16 units). |
| `end` | object | yes | Where it ends, exclusive, in the same form. |

**[PRD-3]** An editor MUST NOT silently rebuild a page map. When the
current script no longer matches the layout fingerprint, it keeps the map
and tells the person that pages may not match the issued script.

#### 11.2.3 Omissions

An omitted scene keeps its number and prints as a card, while its text
stays in the script so that the omission can be undone.

| Member | Type | Required | Rule |
|---|---|---|---|
| `id` | string | yes | An id, unique in `omissions`. |
| `number` | string | yes | The scene number the omitted scene had. |
| `elements` | array | yes | The ids of the omitted elements, in script order, at least one. They start with the scene heading and form one unbroken span. |
| `issued` | string | no | The id of the revision set that omitted them. |

**[PRD-4]** The omitted elements stay in `script.json`. A paginator prints
the omission as one card carrying `number` (in English `OMITTED`), and MUST
NOT print the omitted elements.

**[PRD-5]** An editor MUST keep an omission or a page lock that names an
element id the script no longer has, and SHOULD tell the person. The record
belongs to the production, not to the current text.

#### 11.2.4 Unknown production data

**[PRD-6]** A reader that finds `revisions.json` or `production.json` as
valid I-JSON that does not satisfy this section MUST NOT use it, and MUST
carry it unchanged as it carries any part it does not understand
([§16](#16-preservation)). Only a part that is not valid I-JSON, or fails
its checksum, is damaged.

### 11.3 `history/`

`history/` holds snapshots of the script: the script as it was issued in
each revision set, and named drafts the writer marked. Each snapshot is a
JSON part:

| Member | Type | Required | Rule |
|---|---|---|---|
| `kind` | string | yes | `"snapshot"`. |
| `of` | string | yes | `"script"`: the snapshot holds the script only. |
| `set` | string | yes | The id of the revision set; `"prepared"` for the script as prepared; `"draft"` for a named draft. |
| `name` | string | for a named draft | What the writer called the draft: one line, not empty, at most 200 UTF-16 units. |
| `at` | string | for a named draft | When the draft was marked: a timestamp, to the second. |
| `script` | object | yes | A complete `script.json` value ([§7](#7-scriptjson)), ids and `nextId` included. |

| Path | Holds |
|---|---|
| `history/prepared.json` | The script as prepared for production. |
| `history/<set id>.json` | The script as issued in that set. |
| `history/draft-<stamp>.json` | A named draft. `<stamp>` is its `at` in the form `YYYYMMDDTHHMMSSZ`, so named drafts sort in the order they were marked. |

**[HIS-1]** Snapshots are immutable. A writer MUST NOT write over an
existing snapshot, and an editor MUST carry every snapshot byte for byte.

**[HIS-2]** A new named draft's `at` MUST be later than that of the newest
named draft in the file. When the clock has not moved on, the writer uses
the newest draft's `at` plus one second, and one second more until the path
is free.

**[HIS-3]** A reader that cannot use a snapshot carries it as an unknown
part and does not offer it to the person.

---

## 12. Identity

### 12.1 Element ids

Every element has an id that stays with it. A note, a page lock or an
omission points at an element by its id, and that is what lets them stay
put while the text around them changes.

**[ID-1]** An id carries no meaning. A reader MUST NOT interpret one: not
as a number, a position, or a scene. Ids are compared as strings, case
included.

**[ID-2]** An editor MUST keep an element's id through every change that
leaves the element in place:

| Change | Ids |
|---|---|
| Typing, deleting text, changing styles | The element keeps its id. |
| Splitting an element in two | The first part keeps the id; the second takes a new one. |
| Joining two elements | The joined element keeps the first one's id; the second id is retired. |
| Pasting or duplicating | Every pasted or duplicated element takes a new id. |
| Undo and redo | Restore the ids the change removed. |
| Changing an element's type | The element keeps its id. |

**[ID-3]** A writer MUST NOT give a new element an id that an element of
the document has ever had, as far as the writer can know — in particular,
never an id below `nextId` in a counter ([§12.2](#122-nextid)). A retired
id is never reused, so a detached note can never attach itself to a newer
line.

Two copies of a script edited apart can each create an element with the
same new id. Equal ids in two files therefore do not prove that two
elements are the same line; a tool that merges copies renumbers one side's
new elements.

### 12.2 `nextId`

`script.json`, `notes.json` and `revisions.json` each carry a `nextId`: an
id that no item in that part has. eDraft mints ids by counting in base 36
— the digits `0`–`9`, then `a`–`z`, so `1`, `2`, …, `9`, `a`, …, `z`, `10`,
`11`, … — starting at `1`, and stores the next unused value as `nextId`.
Counter ids are small, and they compress well.

**[ID-4]** `nextId` MUST be an id. A writer that mints ids by a counter
MUST write the next unused value. A writer that mints ids another way — any
string that matches the id pattern will do — MUST write an id that no item
in the part has.

**[ID-5]** An editor that mints ids MUST choose ids that no item in the
part has. When `nextId` is a lowercase base-36 numeral, the editor SHOULD
continue the count from it, and MUST continue from above every id of the
part that is itself such a numeral. An editor MUST NOT move the counter
back, not even on undo.

### 12.3 Offsets

**[OFF-1]** Every offset and length in a `.draft` file counts UTF-16 code
units of the string it refers to: run boundaries, anchor positions, page
positions, and the limits of [§4.5](#45-limits).

UTF-16 units are the native string unit of JavaScript, Java, C#, Kotlin on
the JVM, Objective-C and Swift's `NSString` APIs, and they are what Final
Draft counts in a note's `Range`. Languages that count code points or bytes
convert at the boundary. In Python, for example:

```python
def to_utf16(text: str, index: int) -> int:
    """UTF-16 offset of the code point at `index`."""
    return len(text[:index].encode("utf-16-le")) // 2

def from_utf16(text: str, offset: int) -> int:
    """Code point index of the UTF-16 `offset` (never inside a pair)."""
    units = 0
    for i, ch in enumerate(text):
        if units >= offset:
            return i
        units += 2 if ord(ch) > 0xFFFF else 1
    return len(text)
```

A character outside the Basic Multilingual Plane — many emoji, some CJK
ideographs — is two units; every other character is one.

---

## 13. Anchors

### 13.1 The anchor object

An anchor says where a thread is. It names an element, and may name words
in it.

| Member | Type | Required | Rule |
|---|---|---|---|
| `element` | string | yes | The id of the element. |
| `start` | integer | with `end` | Where the words begin, in UTF-16 units of the element's text. |
| `end` | integer | with `start` | Where they end, exclusive. `start ≤ end`. |
| `quote` | string | no | The words. |
| `prefix` | string | no | Words just before them, from the same element. |
| `suffix` | string | no | Words just after them, from the same element. |

An anchor with only `element` is on the whole element. An anchor on words
carries all five other members. It combines the two selectors of the W3C
Web Annotation model [WebAnnotation]: a position (`start`, `end`) and a
quote with its context (`quote`, `prefix`, `suffix`). Unlike that model,
positions count UTF-16 units ([§12.3](#123-offsets)), and they count within
one element, not within the whole document.

**[ANC-1]** `start` and `end` MUST be both present or both absent, and when
present MUST satisfy `0 ≤ start ≤ end`.

### 13.2 Writing an anchor

**[ANC-2]** When a writer writes an anchor on words, `quote` MUST be
exactly the element's text from `start` to `end`. `prefix` and `suffix`
SHOULD be computed as below, and a canonical writer MUST compute them so.
Each SHOULD be at most 32 UTF-16 units.

*Context.* With `text` the element's text and `W` = 16:

1. Let `from` be `max(0, start − W)`. If `from > 0` and the unit before
   `from` is not a space unit, move `from` forward while `from < start` and
   the unit at `from` is not a space unit; then, if `from < start`, move it
   forward one more. `prefix` is `text[from, start)`.
2. Let `to` be `min(length, end + W)`. If `to < length` and the unit at `to`
   is not a space unit, move `to` back while `to > end` and the unit before
   `to` is not a space unit; then, if `to > end`, move it back one more.
   `suffix` is `text[end, to)`.

The *space units* are U+0009 to U+000D, U+0020, U+00A0, U+1680, U+2000 to
U+200A, U+2028, U+2029, U+202F, U+205F, U+3000 and U+FEFF — the units
ECMAScript's `\s` matches. The effect is the whole words that fit within
16 units on each side, never part of a word.

**[ANC-3]** While a document is being edited, an editor MUST move every
anchor with its words, as it moves style runs, and MUST refresh `quote`,
`prefix` and `suffix` from the text when it saves. A file on disk is then
always self-consistent.

### 13.3 Re-finding an anchor

A file can change outside a conforming editor: a script converted by
another tool, a part edited by hand, a script rebuilt from its rendition.
On opening, an anchor is therefore checked against the text, and re-found
by its words when it no longer fits. The rule is: never guess. A note is
never deleted, and never moved to other words without saying so.

**[ANC-4]** An editor MUST, and a reader SHOULD, apply these steps to every
thread with an anchor, in thread order, after the script is read. Let
`needle` be `prefix + quote + suffix`, with an absent `prefix` or `suffix`
taken as empty; let an *occurrence* of a string in a text be any position
where it begins, occurrences being allowed to overlap.

1. **The element exists** — its id is in the script, and the ids are
   trusted (the script was not rebuilt from its rendition):
   1. If the anchor has no `quote`, it holds.
   2. If `start` and `end` are present and the text from `start` to `end`
      is `quote`, it holds.
   3. Otherwise, if `needle` occurs exactly once in the element's text, the
      anchor moves to the `quote` inside that occurrence. The words and
      their context were found exactly, in their own element, so this is
      the same anchor: nothing is reported.
   4. Otherwise the anchor keeps its position, clamped to the text: `start`
      becomes `min(start, length)` and `end` becomes
      `max(start, min(end, length))`. The reader reports
      `anchor-words-changed` for the thread.
2. **The element does not exist**, or the ids are not trusted:
   1. If the anchor has a `quote` and `needle` occurs exactly once in the
      whole script, counting occurrences in every element's text, the
      anchor moves there — its `element`, `start` and `end` are set to
      that occurrence's quote — and the reader reports `anchor-moved` for
      the thread.
   2. Otherwise the thread is detached: its anchor is removed, the thread
      is kept, and the reader reports `anchor-detached` for the thread.

**[ANC-5]** An editor MUST NOT delete a thread because its anchor could not
be re-found, and MUST NOT move a thread to other words or another element
except by these steps.

Page locks and omissions also point into the script. They are not re-found
by words: an editor keeps them as they are and says when an element they
name is gone ([PRD-5]).

---

## 14. Reading, integrity and recovery

### 14.1 What a reader checks

A reader checks, in this order:

1. the size of the file, and the structure of the archive, with the limits
   of [§4.5](#45-limits);
2. each entry's name ([§4.3](#43-entry-names));
3. the `mimetype` entry ([§4.4](#44-the-mimetype-entry));
4. the manifest, the version, and the list of parts ([§6](#6-manifestjson),
   [§15](#15-versions-and-compatibility));
5. each part it uses: its CRC-32, its JSON ([§5.1](#51-i-json)), its rules
   ([§7](#7-scriptjson) to [§11](#11-production-parts)), and its digest
   ([MAN-7]);
6. the agreement of the production parts ([PRD-1]);
7. every anchor ([§13.3](#133-re-finding-an-anchor)).

### 14.2 The recovery ladder

A reader reports every condition below the first row, and goes on as the
row says. **[REC-1]** A reader MUST NOT open a file silently wrong: every
condition in this table that it meets, it reports.

| What the reader finds | What it does | Code |
|---|---|---|
| Everything is valid. | Opens the file. | — |
| The central directory is missing or damaged, as when a file was cut short. | MAY read the entries from their local headers, in order, and use those that are whole; the script comes first ([ENT-1]) and survives a cut after it. An editor SHOULD do so. A reader that does not, refuses the file (`not-a-draft`). | `directory-damaged` |
| An entry fails its CRC-32, is encrypted, uses another compression method, or passes a limit of [§4.5](#45-limits). | Treats the entry as damaged: does not use it. | `part-damaged` |
| A JSON part is not I-JSON, or breaks its rules. | Treats the part as damaged ([PRD-6] for the production parts). | `part-damaged` |
| `notes.json` is damaged. | Opens the script without notes, and says that notes are unavailable. | `part-damaged` |
| `script.json` is damaged or missing. | MAY rebuild the script from `script.fountain` ([FTN-3]). Otherwise refuses the file. | `script-from-rendition`, or the refusal `no-script` |
| Neither `script.json` nor its rendition can be read. | Refuses the file. It never opens an empty document in place of a damaged one. | refusal `no-script` |

**[REC-2]** An editor MUST keep the bytes of every damaged entry and write
them back when it saves ([§16.3](#163-damaged-entries)).

**[REC-3]** After reporting any condition of this table, an editor MUST NOT
save the document over the file it came from unless the person chooses to.
It SHOULD offer to save a repaired copy.

### 14.3 Refusals

A reader refuses a file — opens nothing — only for these reasons, and says
which:

| Code | Reason |
|---|---|
| `not-a-draft` | The file is not a ZIP archive the reader can read, or the archive holds none of `mimetype`, `manifest.json`, `script.json` and `script.fountain`. |
| `over-limits` | The file, or its number of entries, passes a limit of [§4.5](#45-limits). |
| `newer-major` | The file needs a reader of a higher major version ([§15.1](#151-version-and-minreader)). |
| `no-script` | No copy of the script can be read. |

### 14.4 Read-only documents

**[REC-4]** When the file needs a newer minor version to be edited without
loss ([§15.1](#151-version-and-minreader)), a reader MUST report
`read-only-newer-minor`. It MAY show, print, import or convert the
document. An editor MUST NOT save it as a `.draft` — over the file or as a
new one — because the save would lose what the editor does not
understand.

### 14.5 What a reader tells the person

**[REC-5]** A reader SHOULD tell the person, in words, every condition it
reported that changes what they see: notes that are unavailable, a script
rebuilt from its rendition, notes that were moved or detached, a document
that is read-only. A Reader that converts a file to a format that cannot
hold everything in it SHOULD say what the conversion leaves out.

### 14.6 Opening never writes

**[REC-6]** Opening a file MUST NOT change it. A reader MUST NOT rewrite,
upgrade or repair a file as a side effect of reading it. An editor writes a
file only when the person saves it.

### 14.7 Atomic saves

**[REC-7]** A writer that replaces an existing file MUST write the complete
new file first and then replace the old one in a single step — for
example, a temporary file in the same folder followed by a rename. A save
never leaves a half-written file in the old one's place.

---

## 15. Versions and compatibility

### 15.1 `version` and `minReader`

`version` is the version of this specification a file follows, as
`major.minor`. A minor version adds optional members or parts. A major
version may change the meaning of what earlier versions defined.

`minReader` is the lowest version an editor must implement to edit the
file without losing anything. It rises only when ignoring something a file
holds would make editing unsafe. A member or part that an older editor can
carry unchanged ([§16](#16-preservation)) does not raise it.

**[VER-1]** A reader that implements version *M.n* of this specification
reads a file whose `version` and `minReader` have majors *V* and *R* and
whose `minReader` has minor *r*, as follows:

| Condition | The reader |
|---|---|
| *V* > *M* or *R* > *M* | Refuses the file: `newer-major`. |
| *R* = *M* and *r* > *n* | Opens the file read-only ([§14.4](#144-read-only-documents)): `read-only-newer-minor`. |
| Otherwise | Opens the file, and an editor may edit and save it. |

A file of a higher minor version than the reader's opens normally when its
`minReader` allows: the reader carries what that version added without
understanding it.

### 15.2 What version 1.1 added

Version 1.1 added two optional members of the manifest: `script`
([§6.4](#64-script-identity)) and `pageWords` ([§6.5](#65-page-words)). A
file that has neither is a 1.0 file ([MAN-2]). Both versions have
`minReader` `"1.0"`: a 1.0 editor carries the two members unchanged and
loses nothing. [Appendix D](#appendix-d-changes-from-10) lists every
difference.

### 15.3 The stability promise

Throughout version 1.x:

- The meaning of every member, part, element type, style, code and
  identifier defined in 1.0 or 1.1 stays as it is.
- Offsets stay in UTF-16 units. The limits of [§4.5](#45-limits) do not
  shrink.
- What a later minor version adds is optional, and an editor that does not
  know it carries it unchanged and loses nothing — or the file says
  otherwise in its `minReader`.
- A rule that a 1.1 file meets is never tightened so that the file stops
  meeting it.
- Every edition of this specification, its schemas and its conformance
  suite stays published at its own address. An erratum corrects the text;
  it never changes what a file already written means.

---

## 16. Preservation

A file can hold data from tools other than the one that has it open:
newer versions of this specification, extensions ([§17](#17-extensions)),
production data a simple editor does not use. This section is the rule
that keeps it.

### 16.1 Parts

**[PRE-1]** An editor MUST write back every part it does not understand,
with the same name and the same uncompressed bytes. It MAY store a part
that was deflated.

### 16.2 Members

**[PRE-2]** In every object an editor keeps, it MUST write back every
member it does not understand, with the same name and the same JSON value.
A canonical editor writes them after the members it knows, in the order it
read them ([JSON-3]); every other editor SHOULD.

**[PRE-3]** An editor drops an unknown member only with the object that
holds it: an element the person deletes takes its unknown members with it.

What is kept is the JSON value, not its spelling: whitespace, escapes and
the layout of numbers follow the canonical form when the part is written
again. A part the editor does not understand at all is kept byte for byte
([PRE-1]).

An editor that keeps an unknown member does not know what it means, and
cannot update it when the text around it changes. An extension whose data
depends on the text SHOULD carry what it needs to notice that the text has
changed — the words it was about, for instance — as anchors do.

### 16.3 Damaged entries

**[PRE-4]** An editor MUST write back the bytes of every damaged entry
([§14.2](#142-the-recovery-ladder)). An entry whose name was invalid or a
duplicate ([§4.3](#43-entry-names)) is written as `damaged/entry-<n>`,
where `<n>` is its zero-based position in the archive. A damaged entry
whose name the editor writes afresh — such as a damaged `script.json` after
the script was rebuilt from its rendition — is written as
`damaged/<name>`. Every other damaged entry keeps its name. When the new
name is taken, `damaged/` is put in front again until it is free.

Nothing a reader could not read is thrown away. A later tool, or a person,
may still recover it.

---

## 17. Extensions

Applications may store their own data in a `.draft` file, in two places.

**[EXT-1]** *Parts.* An application's own parts MUST be under
`ext/<name>/`, where `<name>` is a reverse domain name the application's
maker controls, such as `ext/com.example.writer/settings.json`.

**[EXT-2]** *Members.* An application's own members MUST be inside a member
named `ext`, whose value is an object; each of its members is named by such
a reverse domain name, and its value is an object of the application's
choosing:

```json
{
  "id": "7",
  "type": "action",
  "text": "Rain on the window.",
  "ext": {
    "com.example.writer": { "mood": "quiet" }
  }
}
```

`ext` is allowed on the manifest, the script object, title-page lines,
elements, the notes object, threads and messages.

**[EXT-3]** An extension MUST NOT change the meaning of anything this
specification defines. A reader that does not know an extension ignores
it; an editor keeps it ([§16](#16-preservation)).

**[EXT-4]** A reverse domain name matches
`^[a-z0-9-]+(\.[a-z0-9-]+)+$`. The names `xyz.edraft` and `xyz.edraft.*`
are reserved for this specification. What this specification adds in later
versions it adds as standard members and parts, never as extensions.

---

## 18. Recognising a `.draft` file

**[RCG-1]** A program MUST recognise a `.draft` file by its bytes, not by
its name. Other software uses `.draft` for unrelated files. A file is a
`.draft` file when it begins with the four bytes `50 4B 03 04` (`PK` and
two control bytes, the start of a ZIP local file header), and the archive
holds an entry named `mimetype`, `manifest.json` or `script.json`.

A file written by a conforming writer can be recognised from its first 70
bytes: `PK\x03\x04` at offset 0, `mimetype` at offset 30, and
`application/vnd.edraft.draft+zip` at offset 38. As a `file(1)` magic
rule:

```
0	string	PK\003\004
>30	string	mimetype
>>38	string	application/vnd.edraft.draft+zip	Draft Screenplay Format
!:mime	application/vnd.edraft.draft+zip
!:ext	draft
```

On Apple platforms the file's type is the uniform type identifier
`xyz.edraft.screenplay`.

---

## 19. Security considerations

A `.draft` file comes from outside the program that opens it, and may have
been made to do harm.

- **Resource exhaustion.** ZIP archives can declare small sizes and inflate
  to huge ones, and JSON can nest deeply. [§4.5](#45-limits) bounds the
  file, the number of entries, each entry, the total, the compression
  ratio, the JSON depth, the number of elements and the length of text.
  [LIM-2] requires the limits to hold for the bytes actually produced, not
  only for declared sizes, including when entries are recovered from local
  headers.
- **Paths.** Entry names are never used as paths on disk ([NAME-4]). The
  rules of [§4.3](#43-entry-names) refuse absolute paths, `..` segments,
  backslashes, drive letters and control characters, so that a tool which
  does unpack a file cannot be led outside its folder.
- **No active content.** The format has no scripts, macros or executable
  content, and no external references. **[SEC-1]** A reader MUST NOT fetch,
  open or run anything a file names, and MUST treat every string as text
  to show, never as markup to interpret.
- **Parsing.** Every JSON part is parsed strictly ([§5.1](#51-i-json)):
  duplicate member names, which different parsers resolve differently, make
  a part invalid.
- **Integrity is not authenticity.** CRC-32 and SHA-256 detect damage and
  outside edits. They do not show who wrote a file: anyone who can change a
  part can update its digest. This version has no signatures.
- **Recovery.** Every rung of the recovery ladder is bounded by the same
  limits. A damaged entry that is carried is carried as bytes; it is never
  parsed again as if it were valid.

## 20. Privacy considerations

A screenplay is often confidential, and a `.draft` file can hold more than
the script its reader sees.

- **Origins** ([§10](#10-origin)) keep the original file byte for byte,
  including scenes, notes and metadata deleted from the script since.
- **History** ([§11.3](#113-history)) keeps earlier drafts.
- **Hidden text** (`HiddenText` runs) is in the file though it does not
  print. **Damaged entries** ([§16.3](#163-damaged-entries)) are kept.
- **Notes** name people and carry times.
- **The script identity** ([§6.4](#64-script-identity)) is the same in
  every copy of a script, so copies can be linked to each other.

**[PRV-1]** An application that shares or exports a `.draft` file for
someone else SHOULD tell the person which of these the file holds, and
SHOULD offer to leave out origins, history, notes and hidden text. A
writer MUST NOT write the name of an operating-system account, a device
name, a file-system path or a location into a file, except where the
person typed it.

The manifest holds no timestamps ([MAN-3]); the times in a file are those
of notes, revision sets and named drafts.

## 21. Media type

The media type of a `.draft` file is `application/vnd.edraft.draft+zip`
in the vendor tree [RFC 6838], with the `+zip` structured syntax suffix
[RFC 6839]. This section is the registration template.

| | |
|---|---|
| Type name | application |
| Subtype name | vnd.edraft.draft+zip |
| Required parameters | none |
| Optional parameters | none |
| Encoding considerations | binary |
| Security considerations | [§19](#19-security-considerations) of this specification. |
| Interoperability considerations | A ZIP archive in the ISO/IEC 21320-1 profile whose first entry, `mimetype`, holds the media type ([§4](#4-the-container)). |
| Published specification | This document. |
| Applications that use this media type | Screenwriting applications; eDraft. |
| Fragment identifier considerations | None defined. |
| Magic number(s) | `50 4B 03 04` at offset 0, `mimetype` at offset 30, and the media type at offset 38 ([§18](#18-recognising-a-draft-file)). |
| File extension(s) | `.draft` |
| Macintosh file type code(s) | none; the uniform type identifier is `xyz.edraft.screenplay` |
| Intended usage | COMMON |
| Restrictions on usage | none |
| Author and change controller | Yasir Dora, editor of this specification. |

---

## 22. References

### 22.1 Normative

- **[APPNOTE]** PKWARE Inc., *.ZIP File Format Specification*
  (APPNOTE.TXT), version 6.3.10, 2022.
  <https://pkware.cachefly.net/webdocs/casestudies/APPNOTE.TXT>
- **[ECMA-262]** Ecma International, *ECMAScript Language Specification*,
  section "JSON.stringify". <https://tc39.es/ecma262/>
- **[FIPS 180-4]** NIST, *Secure Hash Standard (SHS)*, 2015.
  <https://doi.org/10.6028/NIST.FIPS.180-4>
- **[ISO21320]** ISO/IEC 21320-1:2015, *Information technology — Document
  Container File — Part 1: Core*. <https://www.iso.org/standard/60101.html>
- **[RFC 2119]** S. Bradner, *Key words for use in RFCs to Indicate
  Requirement Levels*, BCP 14. <https://www.rfc-editor.org/rfc/rfc2119>
- **[RFC 3339]** G. Klyne, C. Newman, *Date and Time on the Internet:
  Timestamps*. <https://www.rfc-editor.org/rfc/rfc3339>
- **[RFC 6838]** N. Freed, J. Klensin, T. Hansen, *Media Type
  Specifications and Registration Procedures*, BCP 13.
  <https://www.rfc-editor.org/rfc/rfc6838>
- **[RFC 6839]** T. Hansen, A. Melnikov, *Additional Media Type Structured
  Syntax Suffixes*. <https://www.rfc-editor.org/rfc/rfc6839>
- **[RFC 7493]** T. Bray, *The I-JSON Message Format*.
  <https://www.rfc-editor.org/rfc/rfc7493>
- **[RFC 8174]** B. Leiba, *Ambiguity of Uppercase vs Lowercase in RFC
  2119 Key Words*, BCP 14. <https://www.rfc-editor.org/rfc/rfc8174>
- **[RFC 8259]** T. Bray, *The JavaScript Object Notation (JSON) Data
  Interchange Format*, STD 90. <https://www.rfc-editor.org/rfc/rfc8259>
- **[RFC 8785]** A. Rundgren, B. Jordan, S. Erdtman, *JSON Canonicalization
  Scheme (JCS)*. <https://www.rfc-editor.org/rfc/rfc8785>
- **[RFC 9562]** K. Davis, B. Peabody, P. Leach, *Universally Unique
  IDentifiers (UUIDs)*. <https://www.rfc-editor.org/rfc/rfc9562>
- **[UAX15]** Unicode Standard Annex #15, *Unicode Normalization Forms*.
  <https://www.unicode.org/reports/tr15/>
- **[Unicode]** The Unicode Consortium, *The Unicode Standard*, section
  3.13 "Default Case Algorithms". <https://www.unicode.org/versions/latest/>

### 22.2 Informative

- **[Fountain]** *Fountain*, a plain text markup language for screenwriting.
  <https://fountain.io/syntax/>
- **[WebAnnotation]** W3C, *Web Annotation Data Model*, 2017.
  <https://www.w3.org/TR/annotation-model/>
- **[EPUB-OCF]** W3C, *EPUB Open Container Format 3.3*.
  <https://www.w3.org/TR/epub-33/#sec-ocf>
- **[LoC]** Library of Congress, *Sustainability of Digital Formats:
  Sustainability Factors*.
  <https://www.loc.gov/preservation/digital/formats/sustain/sustain.shtml>

---

## Appendix A. Diagnostic codes

*Warning*: the document opens. *Damage*: the document opens without what
is damaged. *Refusal*: nothing opens.

| Code | Kind | Meaning | Section |
|---|---|---|---|
| `mimetype-missing` | warning | The archive has no `mimetype` entry. | §4.4 |
| `mimetype-wrong` | warning | `mimetype` is not first, is damaged, or holds another type. | §4.4 |
| `directory-damaged` | warning | The central directory could not be read; entries were read from local headers. | §14.2 |
| `invalid-entry-name` | damage | An entry's name breaks the path rules or is not UTF-8. | §4.3 |
| `duplicate-entry` | damage | An entry's name equals an earlier one's after normalization and case mapping. | §4.3 |
| `manifest-unreadable` | warning | `manifest.json` is missing or invalid. | §6.1 |
| `missing-part` | warning | The manifest lists a part the archive does not have. | §6.2 |
| `unlisted-part` | warning | The archive has a part the manifest does not list. | §6.2 |
| `outside-edit` | warning | A valid part's digest differs from the manifest's. | §6.2 |
| `part-damaged` | damage | An entry or part cannot be used. | §14.2 |
| `script-from-rendition` | damage | The script was rebuilt from `script.fountain`. | §9 |
| `script-identity-malformed` | warning | The manifest's `script` is not a UUID. | §6.4 |
| `page-words-malformed` | warning | The manifest's `pageWords` is not `"de"`. | §6.5 |
| `read-only-newer-minor` | warning | The file needs a newer minor version to be edited. | §14.4 |
| `state-contradiction` | warning | The production parts disagree with the state. | §11.2 |
| `anchor-words-changed` | warning | A thread's words are no longer where its anchor says. | §13.3 |
| `anchor-moved` | warning | A thread was moved to its words in another element. | §13.3 |
| `anchor-detached` | warning | A thread's words could not be found; it is on no line. | §13.3 |
| `not-a-draft` | refusal | The file is not a `.draft` file the reader can read. | §14.3 |
| `over-limits` | refusal | The file passes a limit. | §14.3 |
| `newer-major` | refusal | The file needs a newer major version. | §14.3 |
| `no-script` | refusal | No copy of the script can be read. | §14.3 |

## Appendix B. Canonical member order

The order in which a canonical writer writes the members this
specification defines ([JSON-3]). Members not listed follow, in the order
they were read.

| Object | Members, in order |
|---|---|
| manifest | `format`, `version`, `minReader`, `writer`, `title`, `parts`, `fingerprints`, `script`, `pageWords` |
| `writer` | `name`, `version` |
| part | `path`, `sha256`, `size` |
| `fingerprints` | `script`, `notes` |
| script | `titlePage`, `elements`, `nextId` |
| title-page line | `key`, `text`, `alignment`, `runs` |
| element | `id`, `type`, `text`, `runs`, `dual`, `sceneNumber`, `depth` |
| run | `start`, `end`, `styles`, `highlight`, `revisionID`, `tagNumbers` |
| notes | `threads`, `nextId` |
| thread | `id`, `anchor`, `label`, `messages`, `status` |
| anchor | `element`, `start`, `end`, `quote`, `prefix`, `suffix` |
| message | `id`, `by`, `role`, `colour`, `at`, `text`, `source` |
| status item | `state`, `by`, `at` |
| revisions | `sets`, `nextId` |
| revision set | `id`, `colour`, `mark`, `name`, `at`, `snapshot` |
| production | `state`, `sceneNumbers`, `pages`, `omissions`, `tags`, `delivery` |
| `sceneNumbers` | `locked` |
| `pages` | `fingerprint`, `locks` |
| layout fingerprint | `paginator`, `paper`, `sha256` |
| page lock | `label`, `start`, `end` |
| page position | `element`, `offset` |
| omission | `id`, `number`, `elements`, `issued` |
| tag | `id`, `label` |
| `delivery` | `moreAndContinueds`, `sceneNumbersOnRight` |
| snapshot | `kind`, `of`, `set`, `name`, `at`, `script` |

## Appendix C. Element types

| Type | What it is | Prints | Fountain | Final Draft paragraph type |
|---|---|---|---|---|
| `scene` | A scene heading: `INT. KITCHEN - NIGHT`. | yes | A heading line, or `.` forced | Scene Heading |
| `action` | Description of what is seen and heard. | yes | A paragraph, or `!` forced | Action |
| `character` | The name of who speaks next. | yes | A cue line, or `@` forced; `^` for `dual` | Character |
| `dialogue` | What they say. | yes | Lines after a cue | Dialogue |
| `parenthetical` | A direction inside a speech: `(quietly)`. | yes | `(…)` inside a speech | Parenthetical |
| `transition` | `CUT TO:` and the like. | yes | A `TO:` line, or `>` forced | Transition |
| `shot` | A camera shot: `CLOSE ON THE KETTLE`. | yes | — (written as an action line) | Shot |
| `general` | Text with no screenplay formatting. | yes | — (written as an action line) | General |
| `centered` | Centred text. | yes | `> … <` | General, centred |
| `lyrics` | Sung words. | yes | `~` | General |
| `actbreak` | The card that opens an act: `ACT TWO`. It starts a new page. | yes | `> … <` | New Act |
| `section` | An outline heading, at a `depth`. | no | `#`, `##`, … | Outline 1, Outline 2, … |
| `synopsis` | An outline summary. | no | `=` | Summary |
| `pagebreak` | A forced page break. Its text is empty. | no | `===` | — (the next paragraph starts a new page) |

The Fountain and Final Draft columns are informative: they show the
closest spelling in each format, which is how eDraft converts. Where a
format has no spelling, a conversion keeps the text and loses the type.

## Appendix D. Changes from 1.0

| Change | Where |
|---|---|
| The manifest may carry `script`, the script's identity. | §6.4 |
| The manifest may carry `pageWords`, the language of the page furniture. | §6.5 |
| A file with either is version `"1.1"`; `minReader` stays `"1.0"`. | §6.1, §15.2 |

### Notes on this edition

This is the first public edition. Compared with the text that eDraft's
engines were built from, it changes no rule that a 1.0 or 1.1 file
written by eDraft relies on. It does:

- define the Reader, Writer and Editor classes and the Canonical profile,
  so that the byte-for-byte rules ([§4.6](#46-deterministic-writing),
  [§5.2](#52-canonical-form)) bind canonical writers only, and the
  Fountain rendition is required of canonical writers only ([FTN-1]);
- state that a run's `revisionID` names the revision set whose id is that
  integer in decimal ([REV-2]). No application had written a revision set
  before this edition, so no file is affected;
- make recovery from local headers optional for Readers
  ([§14.2](#142-the-recovery-ladder));
- say where a canonical writer puts a production part it carries without
  using it ([ENT-1]), as eDraft and the conformance suite already do;
- say that every value, scalars included, counts toward the nesting limit
  of [JSON-1], as eDraft already does;
- add the privacy considerations of [§20](#20-privacy-considerations).

## Appendix E. Requirement index

| Id | Section | Binds |
|---|---|---|
| CONF-1, CONF-2 | §2.3 | all |
| ZIP-1 to ZIP-5 | §4.1 | readers, writers |
| ENT-1, ENT-2 | §4.2 | writers, readers |
| NAME-1 to NAME-4 | §4.3 | readers, writers |
| MIME-1, MIME-2 | §4.4 | writers, readers |
| LIM-1 to LIM-3 | §4.5 | readers, writers |
| DET-1 to DET-4 | §4.6 | canonical writers |
| JSON-1 to JSON-4 | §5 | readers, writers |
| MAN-1 to MAN-8 | §6.1, §6.2 | writers, readers |
| FP-1, FP-2 | §6.3 | writers, readers |
| SID-1 to SID-3 | §6.4 | editors, writers, readers |
| PW-1 to PW-3 | §6.5 | writers, readers |
| SCR-1 to SCR-5 | §7 | readers, writers, editors |
| RUN-1 to RUN-3 | §7.4 | readers, writers |
| NOTE-1 to NOTE-6 | §8 | writers, readers, editors |
| FTN-1 to FTN-3 | §9 | writers, readers |
| ORG-1, ORG-2 | §10 | writers, editors |
| REV-1 to REV-3 | §11.1 | editors, writers |
| PRD-1 to PRD-6 | §11.2 | readers, editors |
| HIS-1 to HIS-3 | §11.3 | writers, editors, readers |
| ID-1 to ID-5 | §12 | readers, editors, writers |
| OFF-1 | §12.3 | all |
| ANC-1 to ANC-5 | §13 | writers, editors, readers |
| REC-1 to REC-7 | §14 | readers, editors, writers |
| VER-1 | §15.1 | readers |
| PRE-1 to PRE-4 | §16 | editors |
| EXT-1 to EXT-4 | §17 | writers, readers, editors |
| RCG-1 | §18 | readers |
| SEC-1 | §19 | readers |
| PRV-1 | §20 | writers |
