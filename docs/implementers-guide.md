# Implementer's guide

*Informative. The [specification](../spec/draft-1.1.md) is the normative text; where this guide and
the specification differ, the specification is right, and the difference is a bug in this guide.*

This guide is for people writing a program that reads or writes `.draft` files. It follows the
specification's order, and at each step says what is easy to get wrong. The
[primer](primer.md) explains what the format is for; read it first if you have not.

The claims in this guide that can be checked by a program are checked by
[python/tests/test_guide.py](../python/tests/test_guide.py) on every change.

## 1. Choose your class

The specification defines three classes ([§2.3](../spec/draft-1.1.md#23-conformance-classes)).
Claim the smallest one that does what your program needs.

| You are writing | Claim | What it costs |
|---|---|---|
| An exporter: your application's script out as a `.draft` file | **Writer** | A ZIP writer, a JSON writer, SHA-256. An afternoon; see [§2](#2-a-minimal-writer). |
| An importer, a viewer, a converter, a search indexer | **Reader** | Limits, strict JSON, the checks of [§14.1](../spec/draft-1.1.md#141-what-a-reader-checks), anchors. |
| An application that opens a file, lets a person change it and saves it | **Editor** | Reader and Writer, plus ids kept through edits, anchors moved with their words, and everything you do not understand written back. |

**Canonical** is a profile on top of Writer or Editor: the same document gives the same bytes,
every time, on every platform. It costs a little more care in the ZIP and JSON writers, and it
lets you test your output byte for byte against the conformance suite.

Whatever you claim, publish it with the edition of the conformance suite you pass ([CONF-2]).

## 2. A minimal Writer

[examples/minimal_writer.py](../examples/minimal_writer.py) is a complete Writer in about 70 lines
of standard-library Python. A file it writes opens in a conforming reader with no diagnostics.
Its steps are the steps of any Writer.

1. **Build `script.json`.** A title page, the elements in order, and `nextId`
   ([§7](../spec/draft-1.1.md#7-scriptjson)). Give every element an id. A counter in base 36 is
   the simplest way: `1` … `9`, `a` … `z`, `10`, … ([§12.2](../spec/draft-1.1.md#122-nextid)).
   `nextId` is the next value you would have used. The text holds no markup: bold and italic are
   runs ([§7.4](../spec/draft-1.1.md#74-style-runs)).
2. **Serialise it** in the canonical form ([§5.2](../spec/draft-1.1.md#52-canonical-form)), or
   any strict JSON — the canonical form is a SHOULD for a plain Writer. See [§6](#6-writing-json).
3. **Compute the fingerprint**: the SHA-256 of the value's fingerprint form
   ([§5.3](../spec/draft-1.1.md#53-the-fingerprint-form)). See [§7](#7-fingerprints).
4. **Build the manifest** ([§6](../spec/draft-1.1.md#6-manifestjson)): `format`, `version`
   `"1.0"` (or `"1.1"` only if you write `script` or `pageWords`, [MAN-2]), `minReader` `"1.0"`,
   your `writer`, the `title`, one `parts` item per entry after the manifest, in archive order,
   with the SHA-256 and size of its uncompressed bytes, and the `fingerprints`.
5. **Write the archive**: `mimetype` first and stored, holding exactly
   `application/vnd.edraft.draft+zip` with no line ending ([MIME-1]); then `manifest.json`; then
   `script.json`; then anything else. See [§8](#8-the-zip-container).
6. **Save atomically**: write the whole file to a temporary file in the same folder, then rename
   it over the old one ([REC-7]).

A plain Writer may leave out `notes.json` and `script.fountain`. If you write `script.fountain`,
it must be faithful to `script.json` ([FTN-1]): recovery reads it when `script.json` is damaged, so
a wrong rendition is worse than none.

## 3. Reading, step by step

A reader checks a file in the order of [§14.1](../spec/draft-1.1.md#141-what-a-reader-checks).
The order matters: each step guards the next.

1. **The file and the archive.** Check the file's size (128 MiB) and the number of entries (512)
   before reading any entry ([LIM-1]). Read the central directory. For each entry, check the
   method (stored or deflated), the encryption bit, the declared sizes and the compression ratio
   (200 : 1) *before* inflating it, and count the bytes you actually produce while inflating:
   stop as soon as they pass the declared size or the limits ([LIM-2]). A deflate stream can claim
   one size and produce another; the bytes you produce are the ones that cost memory.
2. **Names.** Decode every name as UTF-8, whatever general-purpose bit 11 says ([ZIP-4]). Check
   each against [NAME-1], and look for duplicates after NFC and default lowercase mapping
   ([NAME-2]): `Script.json` and `script.json` are the same name. Never create a file on disk
   from an entry name ([NAME-4]) — that is how archives escape their folder.
3. **`mimetype`.** Report it when it is missing or wrong, and go on ([MIME-2]). The media type
   identifies a file; it does not hold the script.
4. **The manifest.** Check `version` and `minReader` against the table of [VER-1]: refuse a newer
   major, open read-only a file whose `minReader` is a newer minor. A missing or unreadable
   manifest is reported (`manifest-unreadable`), and reading goes on without it ([MAN-8]).
5. **Each part you use.** Its CRC-32, then strict JSON ([§4](#4-strict-json)), then the rules of
   its section, then its SHA-256 against the manifest. A valid part whose digest differs is
   *used*, and reported as `outside-edit` ([MAN-7]).
6. **The production parts agree** with each other and with the script ([PRD-1]).
7. **Every anchor**, re-found by its words when it no longer fits ([§9](#9-anchors)).

What to do with each problem is in the recovery ladder
([§14.2](../spec/draft-1.1.md#142-the-recovery-ladder)). Two rules hold throughout:

- **Never open a file silently wrong** ([REC-1]). Every condition of the ladder that you meet,
  you report — to the person, or to the program that called you.
- **Never open an empty document in place of a damaged one.** If no copy of the script can be
  read, refuse the file with `no-script`.

And opening a file never changes it ([REC-6]): no upgrade, repair or rewrite on read.

## 4. Strict JSON

Every `.json` part is I-JSON in a strict profile ([JSON-1]). General-purpose JSON parsers accept
things this profile forbids, so a reader that uses one as it comes will accept files it must
treat as invalid — and an editor will then write the damage back as if it were data.

| The input | Python `json.loads` | JavaScript `JSON.parse` | [JSON-1] |
|---|---|---|---|
| `{"a": 1, "a": 2}` | `{"a": 2}` | `{a: 2}` | invalid: duplicate name |
| `"\ud800"` (a lone surrogate, escaped) | accepted | accepted | invalid |
| `1.0`, `1e2` | floats | numbers | invalid: not integers |
| `9007199254740993` (2⁵³ + 1) | accepted, exact | accepted, rounded | invalid: out of range |
| `NaN`, `Infinity` | accepted | rejected | invalid |
| A byte-order mark before the value | accepted from `bytes` | rejected — but `TextDecoder` removes it first by default | invalid |
| Bytes that are not UTF-8 | rejected by `bytes.decode` | replaced with U+FFFD by `TextDecoder` unless `fatal: true` | invalid |
| 100,000 nested arrays | `RecursionError` | depends on the engine | invalid past 64 levels |

Use a parser that rejects all of these, or check for them yourself. The reference
implementation's [ijson.py](../python/src/draftformat/ijson.py) is a strict parser in about 300
lines of plain Python; it is meant to be read and ported. Apply the depth limit while parsing,
not after: a recursive parser can run out of stack before it finishes.

[conformance/vectors/json.json](../conformance/vectors/json.json) has valid inputs with their
canonical and fingerprint forms, and invalid inputs that a reader must reject. Run your parser
against all of them.

## 5. Text and offsets

Every offset in a `.draft` file counts **UTF-16 code units** ([OFF-1]): run boundaries, anchor
positions, page positions, and the length limits. A character outside the Basic Multilingual
Plane, such as most emoji, is two units; every other character is one.

| Language | Its strings count | What to do |
|---|---|---|
| JavaScript, TypeScript, Java, C#, Kotlin on the JVM | UTF-16 units | Nothing: `length`, `substring` and indexes are already in units. |
| Swift | grapheme clusters | Work on `text.utf16`; convert with `String.Index(utf16Offset:in:)`. `NSString` and `NSRange` already count units. |
| Python | code points | Convert at the boundary: [§12.3](../spec/draft-1.1.md#123-offsets) gives the two functions. |
| Rust, Go, C | UTF-8 bytes | Convert at the boundary: in Rust, `encode_utf16` and `char::len_utf16`; in Go, `unicode/utf16`. |

Convert once, where the file meets your program, and keep your own unit inside. Never let a run
or an anchor end between the two halves of a surrogate pair ([RUN-2]).

Keep text as it was typed: do not normalise it to NFC or NFD on reading or writing ([SCR-4]). A
change of normalization changes lengths, and so moves every offset after it.

## 6. Writing JSON

The canonical form ([§5.2](../spec/draft-1.1.md#52-canonical-form)) is two-space indentation,
`": "` between a name and its value, strings escaped as ECMAScript's `JSON.stringify` escapes
them, a line feed at the end — and members in a fixed order: first those the specification
defines, in the order of [Appendix B](../spec/draft-1.1.md#appendix-b-canonical-member-order),
then every other member in the order it was read.

When your objects already hold their members in that order, a standard library can write the
rest:

```python
# Python: the canonical form of a value whose members are in Appendix B order.
text = json.dumps(value, indent=2, ensure_ascii=False) + "\n"
```

```javascript
// JavaScript: the same.
const text = JSON.stringify(value, null, 2) + "\n";
```

The Python line is checked against every valid vector of the suite. Three things to watch:

- **`ensure_ascii=False` in Python.** Without it every non-ASCII character is escaped, which is
  valid JSON but not the canonical form.
- **Member order in JavaScript.** A plain object puts names that look like array indexes (`"1"`,
  `"20"`) before all others, whatever order they were added in. Keep unknown members in a `Map`
  or a list of pairs, and write them yourself, if they may have such names.
- **Other languages' pretty-printers.** Do not assume one matches the canonical form: libraries
  differ in the space around the colon, in escaping `/` or non-ASCII characters, and in how they
  write empty objects. Check yours against [vectors/json.json](../conformance/vectors/json.json).

## 7. Fingerprints

A fingerprint is the SHA-256 of a value's *fingerprint form*: the JSON Canonicalization Scheme
([RFC 8785]) — no whitespace, and object members sorted by the **UTF-16 units** of their names
([JSON-4]). Sorting by code points, or by UTF-8 bytes, gives the same order for almost every name,
and a different one when a name holds a character above U+FFFF and another holds a character from
U+E000 to U+FFFF. That is rare, so a mistake here passes simple tests and fails in the field.

| Language | Its default string order | For UTF-16 order |
|---|---|---|
| JavaScript, Java, C# (ordinal) | UTF-16 units | the default (`sort()`, `compareTo`, `string.CompareOrdinal`) |
| Python | code points | `sorted(names, key=lambda name: name.encode("utf-16-be"))` |
| Rust, Go | UTF-8 bytes, which is code points | compare the UTF-16 encodings |
| Swift | Unicode canonical equivalence | compare `Array(name.utf16)` |

Python's `json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False)` is
therefore *not* the fingerprint form: it sorts by code points. The `fingerprint` function of
[minimal_writer.py](../examples/minimal_writer.py) shows the whole fingerprint in ten lines.

The same UTF-16 order sorts the entries in each group of [ENT-1].

## 8. The ZIP container

**Writing.** Store every entry (method 0) unless you have a reason to deflate: stored files read
in every unzip tool, and deflate output differs between library versions ([DET-3]). Write no
directory entries, data descriptors, extra fields or comments ([ZIP-5]). Many ZIP libraries add
some of these by default — a timestamp extra field, a data descriptor when the size is not known
in advance — so check the bytes you produce. Set bit 11 on names with non-ASCII characters, and
only on those ([ZIP-4]).

A canonical writer also fixes every field that could carry a clock or a platform: the date is
1980-01-01 00:00, the version fields are 20, and the attributes are 0 ([DET-1]).

**Python's `zipfile`** is enough for a Writer. It writes stored entries with no extra fields, and
sets bit 11 itself. Give each entry a `ZipInfo` with `date_time=(1980, 1, 1, 0, 0, 0)` and
`create_system = 0`, as minimal_writer.py does. It cannot write a canonical file: it records Unix
permissions in the external attributes of every entry, where [DET-1] wants 0. That is the only
difference, and the tests check it. A canonical writer in Python writes the ZIP records itself, as
the reference implementation's [zipfmt.py](../python/src/draftformat/zipfmt.py) does.

**Reading.** Read entries through the central directory, and apply the limits of
[§3](#3-reading-step-by-step) before you inflate anything. Two library traps:

- Python's `zipfile` decodes a name without bit 11 as code page 437. To read it as UTF-8, as
  [ZIP-4] requires, take `info.filename.encode("cp437").decode("utf-8")` for those entries.
- Libraries differ in what they do with duplicate names, `..` segments and absolute paths. Look
  at every name yourself ([§4.3](../spec/draft-1.1.md#43-entry-names)), and never extract an
  archive to disk to read it.

## 9. Anchors

An anchor says which words a note is about: the element, the position, the words (`quote`), and a
few words of context on each side (`prefix`, `suffix`) ([§13](../spec/draft-1.1.md#13-anchors)).

**Writing.** `quote` is exactly the element's text from `start` to `end`, in UTF-16 units
([ANC-2]). The context is the whole words that fit within 16 units on each side, by the steps of
[§13.2](../spec/draft-1.1.md#132-writing-an-anchor). "Space" there means the characters
ECMAScript's `\s` matches, listed in the specification — not your language's idea of white space.
Python's `str.isspace()`, for example, is true for U+001C to U+001F and U+0085, and false for
U+FEFF; Java's `Character.isWhitespace` is false for U+00A0. Use the list.
[conformance/vectors/anchor-context.json](../conformance/vectors/anchor-context.json) has five
cases.

**Re-finding.** On opening, check every anchor against the text, by the steps of
[ANC-4](../spec/draft-1.1.md#133-re-finding-an-anchor):

- Search for `prefix + quote + suffix`, not for `quote` alone: the context is what tells two
  occurrences of "Mara" apart.
- **Occurrences may overlap.** Python's `str.count` counts non-overlapping occurrences: `"aaa"`
  holds `"aa"` twice, and `"aaa".count("aa")` is 1. Count by searching again from one position
  after each match.
- **Exactly once, or not at all.** When the words occur more than once, do not pick the nearest
  one. Keep the anchor where it was and report it, or detach it and report that. *Never guess.*
- Search the whole script only when the element is gone, or when the ids cannot be trusted
  because the script was rebuilt from `script.fountain`.
- Never delete a thread because its words are gone ([ANC-5]). A detached thread stays in the
  file, without an anchor.

An editor also moves every anchor with its words while the person types, as it moves style runs,
and refreshes `quote`, `prefix` and `suffix` when it saves ([ANC-3]).

## 10. Keeping what you do not understand

An Editor writes back everything it read and did not understand ([§16](../spec/draft-1.1.md#16-preservation)):

- **Unknown members**, in every object it keeps, with the same JSON value, after the members it
  knows, in the order it read them ([PRE-2]). Your JSON parser must therefore keep member order.
  Python's `dict` does. A JavaScript object does except for index-like names (see
  [§6](#6-writing-json)). Swift's `Dictionary`, Go's `map` and most hash maps do not: parse into
  an ordered structure.
- **Unknown parts**, byte for byte ([PRE-1]): newer versions' parts, other applications'
  `ext/` parts, `origin/` parts, production parts you do not use.
- **Damaged entries**, as their bytes, under the names of [PRE-4]. Nothing a reader could not read
  is thrown away.

Your own data goes under `ext/<your.reverse.domain>/` as a part, or in an `ext` member as an
object ([§17](../spec/draft-1.1.md#17-extensions)). Never add your own members or parts anywhere
else: the next version of the specification may define the same name.

## 11. Versions

Write `version` `"1.0"` unless you write a member that 1.1 added (`script` or `pageWords` in the
manifest); then write `"1.1"`. Always write `minReader` `"1.0"` ([MAN-2]). A file that uses
nothing new is then a 1.0 file, and every 1.0 reader reads it.

On reading, follow the table of [VER-1]. A file of a newer *minor* version opens normally: carry
what you do not understand. A file whose `minReader` is a newer minor opens read-only — show it,
convert it, but do not save it as a `.draft` ([REC-4]). A newer *major* version is refused.

## 12. Recovery

Two recoveries are optional ([§14.2](../spec/draft-1.1.md#142-the-recovery-ladder)), and an
editor should do both:

- **A damaged central directory**, as when a download was cut short: read the entries from their
  local headers, in order, and use those that are whole. Because `script.json` comes early
  ([ENT-1]), the script usually survives.
- **A damaged `script.json`**: rebuild the script from `script.fountain` ([FTN-3]). Give every
  element a new id, re-find every anchor by its words alone, and report `script-from-rendition`.

After any recovery, do not save over the original file unless the person chooses to ([REC-3]);
offer to save a repaired copy.

## 13. Recognising a file

Recognise a `.draft` file by its bytes, never by its name ([RCG-1]): other programs use `.draft`
for other things. A file from a conforming writer starts with `PK\x03\x04`, has `mimetype` at
offset 30 and `application/vnd.edraft.draft+zip` at offset 38, so 70 bytes decide it. For a file
from a careless writer, look in the archive for `mimetype`, `manifest.json` or `script.json`.
[conformance/vectors/recognise.json](../conformance/vectors/recognise.json) has twelve cases.

## 14. Testing with the conformance suite

The [conformance suite](../conformance/) is data: no code of ours to run. Its index,
[cases.json](../conformance/cases.json), lists every case with its `kind`, its `input`, its
`expected` result, and the `requirements` it tests.

- **Read cases.** Read the input; compare the outcome, the read-only flag, the diagnostics (as an
  unordered set of `code`, `path` and `thread`) and the document. The
  [suite's README](../conformance/README.md) says exactly what is compared. A case that needs an
  optional recovery names it in `requires`, and gives the result without it in `otherwise`.
- **Write cases.** Write the input document as a canonical writer would, and compare the bytes.
  The Fountain rendition is given as an input, because each writer renders Fountain its own way.
  A writer that is not canonical passes when a reader opens its output with no diagnostics and
  reads back the same document.
- **Vectors.** JSON, anchor context and recognition, each a list of inputs and expected outputs.

The Python [runner](../python/src/draftformat/conformance.py) is a working example of every
comparison:

```sh
python -m pip install ./python
python -m draftformat.conformance conformance -v
```

When your implementation and a case disagree, read the requirement the case names. If you are
sure the case is wrong, [open an issue](https://github.com/Yasirdora/.draft/issues): where the
suite and the specification disagree, the specification governs, and the case is fixed.
