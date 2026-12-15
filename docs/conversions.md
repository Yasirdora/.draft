# Converting between `.draft`, Final Draft and Fountain

*Informative. The [specification](../spec/draft-1.1.md) is the normative text; where this document
and the specification differ, the specification is right.*

This document describes how the reference implementation, [`draftformat`](../python) 0.2.0,
converts a `.draft` document to and from Final Draft's `.fdx` and [Fountain](https://fountain.io/syntax/).
It describes one converter. The specification does not prescribe a conversion: other tools may
convert differently, and [Appendix C](../spec/draft-1.1.md#appendix-c-element-types) gives only
the closest spelling of each element type in each format. What the specification does ask is that
a Reader converting a file into another format tells the person what that format cannot hold
([CONF-1], [REC-5]). Every conversion described here does, in a list of losses.

Final Draft® is a trademark of its owner. This project is not affiliated with Final Draft, and
nothing here is an official description of the `.fdx` format.

## Contents

- [Principles](#principles)
- [The two formats](#the-two-formats)
- [Element types](#element-types)
- [Text and styles](#text-and-styles)
- [Title page](#title-page)
- [Notes](#notes)
- [Dual dialogue](#dual-dialogue)
- [Scene numbers and page breaks](#scene-numbers-and-page-breaks)
- [Production data](#production-data)
- [Everything else in a document](#everything-else-in-a-document)
- [The loss report](#the-loss-report)
- [Reading untrusted input](#reading-untrusted-input)
- [Using the converters](#using-the-converters)
- [Member by member](#member-by-member)

## Principles

1. **Text is never lost.** Where a format has no spelling for an element type, the text is kept
   and the type is lost, as Appendix C says.
2. **Never guess.** What the converter cannot place with certainty it keeps unplaced — a note it
   cannot put on words is kept on its paragraph, or detached — or leaves out, and says so. It
   never invents a record: no revision set, page lock or note position that the source does not
   state.
3. **Every conversion reports what it leaves out.** Import and export each return the converted
   result and a list of losses ([The loss report](#the-loss-report)).
4. **An import is a new document.** Element ids are counted from `1`, thread and message ids
   from `1`, and the document has no script identity ([§6.4]). The original file travels with
   the document in `origin/` ([§10]) unless the caller asks it not to, so an import removes
   nothing from what the person had.
5. **Same input, same output.** A conversion is deterministic: the same document exports to the
   same bytes, and the same file imports to the same `.draft` bytes.

## The two formats

**Fountain** is an open plain-text markup with a published syntax. The converters follow the
syntax at [fountain.io](https://fountain.io/syntax/). The Fountain a `.draft` document exports
to is exactly the rendition a canonical writer stores as `script.fountain` ([§9]).

**FDX** is Final Draft's XML format. It has no published specification. The converters read and
write the part of its structure that is widely known — the root `FinalDraft` element, its
`Content` and `TitlePage`, `Paragraph` elements with a `Type`, `Text` runs with a `Style`,
`DualDialogue` and `ScriptNotes` — and treat everything else as data they do not convert. On
import they name every element and attribute they leave out rather than interpret it; on export
they write only that known part. The converters were written from public knowledge of the format
and the specification alone, are tested on invented files, and were checked by running them,
unchanged, on files saved by Final Draft.

An FDX file as this converter writes it:

```xml
<?xml version="1.0" encoding="UTF-8" standalone="no" ?>
<FinalDraft DocumentType="Script" Template="No" Version="3">
  <Content>
    <Paragraph Number="1" Type="Scene Heading">
      <Text>INT. KITCHEN - NIGHT</Text>
    </Paragraph>
    <Paragraph Type="Action">
      <Text>The kettle </Text>
      <Text Style="Bold">screams</Text>
      <Text>.</Text>
    </Paragraph>
  </Content>
  <TitlePage>
    <Content>
      <Paragraph Alignment="Center">
        <Text>THE KETTLE</Text>
      </Paragraph>
    </Content>
  </TitlePage>
</FinalDraft>
```

## Element types

The fourteen types of [Appendix C], in both directions. **Bold** marks a type that does not come
back: the text is kept and the type is lost, and the loss report says so (code `type`).

| `.draft` type | Exported to FDX | Imported from FDX | Exported to Fountain | Imported from Fountain |
|---|---|---|---|---|
| `scene` | `Scene Heading` | `Scene Heading` | A heading line, or `.` forced | A heading line, or `.` forced |
| `action` | `Action` | `Action` | A paragraph, or `!` forced | A paragraph, or `!` forced |
| `character` | `Character` | `Character` | A cue line, or `@` forced | A cue line, or `@` forced |
| `dialogue` | `Dialogue` | `Dialogue` | Lines after a cue | Lines after a cue |
| `parenthetical` | `Parenthetical` | `Parenthetical` | `(…)` inside a speech | `(…)` inside a speech |
| `transition` | `Transition` | `Transition` | A `TO:` line, or `>` forced | A `TO:` line, or `>` forced |
| `shot` | `Shot` | `Shot` | An action paragraph | **`action`** |
| `general` | `General` | `General`, unless centred | An action paragraph | **`action`** |
| `centered` | `General`, `Alignment="Center"` | `General` with `Alignment="Center"` | `> … <` | `> … <` |
| `lyrics` | `General` | **`general`** | `~` before each line | `~` |
| `actbreak` | `New Act` | `New Act` | `> … <` | **`centered`** |
| `section` | `Outline 1` … `Outline 10`, by `depth` | `Outline N` | `#` repeated `depth` times | `#`, `##`, … |
| `synopsis` | `Summary` | `Summary` | `=` | `=` |
| `pagebreak` | No paragraph: the next paragraph has `StartsNewPage="Yes"` | Before a paragraph with `StartsNewPage="Yes"` | `===` | `===` |

An FDX `Outline` type may carry a name after its level, such as `Outline 1 (Acts)`; the level is
what counts. An FDX paragraph whose `Type` is not in the table — `Cast List` or `End of Act`, for
example, or a paragraph with no `Type` — is imported as `general` with its text, and its type is
reported. A paragraph's own `id` in FDX is not kept: element ids are counted afresh.

## Text and styles

Element text is converted as it is, with its line breaks: a line break inside an element is
U+000A in `.draft` ([SCR-4]), a line feed inside `Text` in FDX, and a new line in Fountain. FDX
and Fountain line ends U+000D U+000A and U+000D are read as U+000A.

Fountain has no way to break the line of a scene heading, a cue, a transition, a section or a
synopsis. On export to Fountain such line breaks become spaces (code `line-break`).

XML 1.0 cannot hold some characters at all: the control characters other than tab and line feed,
and U+FFFE and U+FFFF. An export to FDX leaves them out (code `character`). They are rare, and
the specification's own JSON allows them.

| Style ([§7.4]) | FDX `Style` | Fountain |
|---|---|---|
| `Bold` | `Bold` | `**…**` |
| `Italic` | `Italic` | `*…*` |
| `Underline` | `Underline` | `_…_` |
| `Strikeout` | `Strikeout` (also read as `Strikethrough`) | Lost |
| `AllCaps` | `AllCaps` | Lost: the text is written as typed |
| `HiddenText` | Lost | Lost |
| `highlight` `"yellow"` | `Background="#FFFFFFFF0000"` | Lost |
| `revisionID` | Lost ([Production data](#production-data)) | Lost |
| `tagNumbers` | Lost ([Production data](#production-data)) | Lost |

In FDX, a paragraph's text is a sequence of `Text` elements; the styles of each are its `Style`
attribute, style names joined with `+`, such as `Bold+Underline`. An export splits the text where
its styles change and writes no `Style` on unstyled text. An import reads the five style names
above in any case and order, and reports any other.

An FDX import also reports, and does not convert: a `Background` other than white or yellow; a
`Color` other than black; a `Font` other than Courier or a `Size` other than 12; an
`AdornmentStyle` other than `0`; a `RevisionID` or `TagNumber` other than `0`; and any other
attribute of `Text`.
The layout of a paragraph — `FirstIndent`, `LeftIndent`, `RightIndent`, `SpaceBefore`,
`Spacing`, `Leading` — is not converted either: a `.draft` file holds no layout, and an
application lays out the script by its type.

## Title page

A `.draft` title page is a list of lines ([§7.2]), each with its own alignment; a blank line is a
line with empty text.

**FDX.** The title page is `TitlePage` / `Content`, one `Paragraph` per line. An export writes
every line, blank lines included, with `Alignment` `Center`, `Left` or `Right`, and its styles as
`Text` runs. A line's `key` has no FDX spelling and is lost (code `title-page`). An import reads
each paragraph as one line: `Center` as centred (no `alignment`), `Left` and `Right` as such, and
a paragraph with no `Alignment` as left. `Full` is read as left and reported. An FDX title page
has no keys, so an import gives the lines no `key` and the document no `title`.

**Fountain.** A Fountain title page is `Key: value` pairs. An export writes each line that has a
`key` as `Key: value`; a line with no key continues the value of the key above it, and a first
line with no key is written under `Notes:`. Alignment and blank lines are lost (code
`title-page`): Fountain places each key's value itself. An import gives each value line its key,
and the first `Title` line becomes the manifest's `title`.

## Notes

A `.draft` note is a thread of messages anchored on an element, or on words in it ([§8], [§13]).
A Fountain note is text in the script, `[[…]]` at one place: it has no thread, replies or status,
and is not on particular words. Final Draft's notes carry an author, a time and a colour, and
Final Draft's help describes threaded replies for notes in Final Draft Cloud ([Using
ScriptNotes](https://www.finaldraft.com/learn/final-draft-quick-start/cloud/using-scriptnotes));
how an `.fdx` file keeps a reply is not published.

**Where an FDX note is.** Final Draft keeps notes in a `ScriptNotes` element after the script,
one `ScriptNote` each. Its `Range="start,end"` places it in the text of the whole script: UTF-16
units ([§12.3]) of every paragraph's text in order, with one unit between one paragraph and the
next. This is the "bare character offset" of [§1.1]: an edit made without recounting moves every
note after it, which is why `.draft` anchors notes to an element and to words instead.

**Exported to FDX.** Each thread becomes one `ScriptNote` in `ScriptNotes`, numbered from `1` in
`Id`. `Range` covers the words it is on, or its whole paragraph; a detached thread is placed on
the first paragraph. The thread's `label` is the note's `Type`, and the first message's author its
`WriterName`, both empty when the thread has none. Final Draft's own files give a note more
attributes — a colour, times, identifiers — whose meaning is not published; the converter does not
invent values for them. The messages' text becomes the note's paragraphs, one per line; a reply is written
`by: text`. Lost (code `note`): status, colour, role, times, and replies as separate messages.

**Imported from FDX.** Each `ScriptNote` in `ScriptNotes` becomes a thread; a file that keeps a
reply as a `ScriptNote` of its own therefore gives that reply a separate thread. A note's `Range` puts it on
words of the paragraph where it begins, or on the whole paragraph when it covers exactly that
paragraph or is empty. A `Range` that runs on into later paragraphs keeps only the first of them,
and is reported; one that is missing, backwards or beyond the script leaves the thread detached:
kept and listed, on no line. The note's paragraphs become one message, joined with line feeds,
with `WriterName` as its author and `{"fdx": "<Id>"}` as its `source` ([§8.5]); `Type` becomes
the thread's `label`. Colour, times, `Name` and other attributes are reported, not converted. A
`ScriptNote` inside a script paragraph is kept on that whole paragraph, and one on the title page
is imported detached.

**Exported to Fountain.** Each thread becomes a `[[…]]` note on its own line before the paragraph
it is on — before the whole speech, for a note on a cue, a parenthetical or a line of dialogue.
Each message is one line, `by: text` when it has an author; `]]` inside a message is written
`] ]`. Detached threads follow the script. Lost (code `note`): the words a note is on, status,
colour, role, times, label, and replies as separate messages.

**Imported from Fountain.** A note on its own between paragraphs becomes a thread on the whole of
the next element; one after the last element is detached. A note inside a paragraph becomes a
thread on that element, and its place in the line is reported as lost. A note's text becomes one
message with no author: `Name: text` in a note is text, not a signature.

Boneyard (`/* … */`) is text the writer struck out of the script. An import leaves it out and
reports how many passages it removed (code `boneyard`); the original file in `origin/` still
holds it.

## Dual dialogue

In `.draft`, `"dual": true` on a cue marks the second speaker of a pair ([§7.3]).

**FDX.** The two speeches of a pair are written inside one `Paragraph` holding a `DualDialogue`
element, which holds the cue, parenthetical and dialogue paragraphs of both speeches in order. An
import marks the second cue inside a `DualDialogue` as `dual`. A third speaker in the same group
has no `.draft` spelling and is imported as an ordinary speech (code `dual`).

**Fountain.** A `^` after the second cue, both ways.

A dual cue that does not directly follow another speech has nothing to stand beside. An export
writes it as an ordinary speech and reports it (code `dual`).

## Scene numbers and page breaks

A scene's `sceneNumber` ([§7.3]) is FDX's `Number` on a `Scene Heading` and Fountain's `#12A#`
after a heading, both ways.

A `pagebreak` element is written as Fountain's `===`. FDX has no page-break paragraph: an export
sets `StartsNewPage="Yes"` on the next paragraph, and an import writes a `pagebreak` before every
paragraph that has it, except the first paragraph and a `New Act`, which starts a page anyway. A
page break at the start or the end of the script, directly after another page break, or directly
before an act break cannot be written to FDX, and is reported (code `page-break`); before an act
break it changes nothing on the page.

## Production data

`revisions.json`, `production.json` and `history/` record a script in production: revision sets
and their marks, locked scene numbers and pages, omitted scenes, breakdown tags and issued
snapshots ([§11]).

Final Draft keeps production data of its own, but its spelling is not published, and a `.draft`
revision set must name a snapshot of the script as issued ([§11.1.1]), which an FDX file does not
hold. A converter that guessed would write a wrong production record, which is worse than none
([PRD-1]). The 0.2.0 converters therefore convert no production data:

- **Export.** Each production part the document has is reported (code `production`), as are runs
  with a `revisionID` or `tagNumbers` (codes `revision-mark`, `tag`). Scene numbers are exported.
- **Import from FDX.** The production elements of an FDX file — such as `Revisions`,
  `LockedPages`, `SceneNumberOptions`, `MoresAndContinueds`, `TagData`, `Cast` — are reported by
  name (code `fdx-production`), as are `RevisionID` marks on text. Scene numbers are imported. The
  original file, which holds all of it, travels in `origin/source.fdx`.
- **Fountain** has no production data beyond scene numbers.

## Everything else in a document

| What | Export | Import |
|---|---|---|
| Element ids and `nextId` ([§12]) | Not written: neither format has them. Not reported, since a person does not see them. | Counted from `1`. |
| Thread and message ids | Not written. | Counted from `1`, threads and messages sharing one count ([NOTE-1]). |
| The script's identity ([§6.4]) | Never written ([SID-2]). | None. |
| `pageWords` ([§6.5]) | German page words are lost (code `document`). | Absent: English. |
| The manifest's `title` | Not written: the title page carries it. | Fountain: the first `Title` value. FDX: none. |
| `origin/` ([§10]) | Not written. | The original file, byte for byte, as `origin/source.fdx` or `origin/source.fountain`, unless the caller asks for none. It can hold text the person later deletes ([§20]). |
| `ext/`, unknown and damaged parts ([§16], [§17]) | Not written; each is reported (code `part`). | None. |
| `ext` members and members this version does not define ([§16.2], [§17]) | Not written; reported (code `extension`). | None. |
| FDX settings and application state (`ElementSettings`, `PageLayout`, `HeaderAndFooter`, `SmartType`, `WindowState`, …) | — | Reported by name (code `fdx-settings`), not converted. |
| FDX `SceneProperties` and `DynamicLabel` inside paragraphs | — | Reported (code `fdx-content`), not converted. |

## The loss report

Each conversion returns a list of losses. A loss has a `code`, a `count` and words for the person,
such as `lyrics written as General paragraphs (×3)`. The command line prints them; a
program can act on the codes.

| Code | What was lost |
|---|---|
| `type` | An element type: the text was kept with another type. |
| `style` | A style, or a text attribute an FDX import does not convert. |
| `highlight` | A highlight. |
| `revision-mark` | A run's revision set. |
| `tag` | A run's breakdown tags. |
| `line-break` | Line breaks the other format cannot hold in that element, written as spaces. |
| `character` | Characters the other format cannot hold, left out. |
| `layout` | FDX paragraph layout: indents, spacing, alignment of non-General paragraphs. |
| `title-page` | Title-page keys, alignment or blank lines. |
| `note` | Note detail: the words a note is on, replies, authors, status, colours, times, labels. |
| `dual` | A dual-dialogue pairing that cannot be written or read. |
| `page-break` | A page break that cannot be placed. |
| `boneyard` | Fountain boneyard passages, left out of an import. |
| `markup` | Text that the other format would read as markup, such as `[[` in Fountain. |
| `production` | A production part: `revisions.json`, `production.json`, `history/`. |
| `document` | A member of the manifest with no spelling in the other format. |
| `part` | A part the document carries: `origin/`, `ext/`, unknown or damaged entries. |
| `extension` | Members inside parts: an application's `ext` members ([§17]), and members this version does not define ([§16.2]). |
| `fdx-production` | FDX production data, named. |
| `fdx-settings` | FDX settings and application state, named. |
| `fdx-content` | Other FDX elements and attributes, named. |

## Reading untrusted input

An import reads files from anywhere, so it applies limits before it trusts them:

- An input larger than 64 MiB is refused: it could not travel in `origin/` ([§4.5]).
- An FDX file that declares a document type (`<!DOCTYPE`) or an entity is refused. FDX uses
  neither, and refusing them rules out entity expansion and external resources.
- A result over the limits of [§4.5] — more than 100,000 elements, more than 1,000,000 UTF-16
  units in one element, more than 100 title-page lines — is refused rather than cut short.
- Text is decoded strictly: an FDX file in the encoding its XML declaration names, a Fountain
  file as UTF-8 (a byte-order mark is skipped). A Fountain file that is not UTF-8 is refused.

## Using the converters

From the command line:

```sh
draftformat import "The Kettle.fdx" "The Kettle.draft"
draftformat import "The Kettle.fountain" "The Kettle.draft" --no-origin
draftformat export "The Kettle.draft" "The Kettle.fdx"
draftformat export "The Kettle.draft" "The Kettle.fountain"
```

The format is chosen by the file's extension. Each command prints what the conversion left out,
one line per loss, and exits with 0 when it left nothing out and 1 when it did; a file that cannot
be converted exits with 2.

From Python:

```python
from draftformat import convert, read_file, write_file

imported = convert.import_fdx(open("The Kettle.fdx", "rb").read())
write_file("The Kettle.draft", imported.document)
for loss in imported.losses:
    print(loss)

exported = convert.export_fountain(read_file("The Kettle.draft").document)
open("The Kettle.fountain", "wb").write(exported.data)
```

## Member by member

Every member of [§7]–[§11] and where it goes. "Kept" means the member comes back after a round
trip through that format; "→" names what it becomes.

| Member | FDX | Fountain |
|---|---|---|
| `script.titlePage` | Kept, as `TitlePage` | Kept, as key–value lines |
| `script.elements` | Kept | Kept |
| `script.nextId` | Not written; new on import | Not written; new on import |
| title line `text` | Kept | Kept |
| title line `key` | Lost | Kept for Fountain keys |
| title line `alignment` | Kept | Lost |
| title line `runs` | Kept as far as styles go | Bold, italic, underline kept |
| element `id` | Not written; new on import | Not written; new on import |
| element `type` | Kept, except `lyrics` → `general` | Kept, except `shot`, `general` → `action`; `actbreak` → `centered` |
| element `text` | Kept, less characters XML cannot hold | Kept; line breaks in one-line elements → spaces |
| element `runs` | See [Text and styles](#text-and-styles) | See [Text and styles](#text-and-styles) |
| element `dual` | Kept | Kept |
| element `sceneNumber` | Kept | Kept |
| element `depth` | Kept, 1 to 10 | Kept |
| run `styles` | All but `HiddenText` kept | `Bold`, `Italic`, `Underline` kept |
| run `highlight` | Kept | Lost |
| run `revisionID` | Lost | Lost |
| run `tagNumbers` | Lost | Lost |
| `notes.threads` | Kept as notes | Kept as notes |
| `notes.nextId` | Not written; new on import | Not written; new on import |
| thread `id` | Not written; new on import | Not written; new on import |
| thread `anchor` | Element and words kept, as `Range`; context recomputed on import; a detached thread → the first paragraph | The element, as the note before it; words lost |
| thread `label` | Kept, as the note's `Type` | Lost |
| thread `messages` | Joined into one message | Joined into one message |
| thread `status` | Lost | Lost |
| message `id` | Not written; new on import | Not written; new on import |
| message `text` | Kept | Kept, `]]` → `] ]` |
| message `by` | Kept for the first message (`WriterName`); → text, `by: text`, for replies | → text, `by: text` |
| message `role` | Lost | Lost |
| message `colour` | Lost | Lost |
| message `at` | Lost | Lost |
| message `source` | Not written; an import sets `source.fdx` from `Id` | Lost |
| `script.fountain` ([§9]) | — | Is the export |
| `origin/` ([§10]) | Not written; the import's input | Not written; the import's input |
| `revisions.json` ([§11.1]) | Lost | Lost |
| `production.json` ([§11.2]) | Lost | Lost |
| `history/` ([§11.3]) | Lost | Lost |

[CONF-1]: ../spec/draft-1.1.md#23-conformance-classes
[REC-5]: ../spec/draft-1.1.md#145-what-a-reader-tells-the-person
[SCR-4]: ../spec/draft-1.1.md#73-elements
[SID-2]: ../spec/draft-1.1.md#64-script-identity
[NOTE-1]: ../spec/draft-1.1.md#81-the-notes-object
[PRD-1]: ../spec/draft-1.1.md#1121-states
[Appendix C]: ../spec/draft-1.1.md#appendix-c-element-types
[§4.5]: ../spec/draft-1.1.md#45-limits
[§6.4]: ../spec/draft-1.1.md#64-script-identity
[§6.5]: ../spec/draft-1.1.md#65-page-words
[§7]: ../spec/draft-1.1.md#7-scriptjson
[§7.2]: ../spec/draft-1.1.md#72-title-page-lines
[§7.3]: ../spec/draft-1.1.md#73-elements
[§7.4]: ../spec/draft-1.1.md#74-style-runs
[§8]: ../spec/draft-1.1.md#8-notesjson
[§8.5]: ../spec/draft-1.1.md#85-imported-messages
[§9]: ../spec/draft-1.1.md#9-scriptfountain
[§10]: ../spec/draft-1.1.md#10-origin
[§11]: ../spec/draft-1.1.md#11-production-parts
[§11.1]: ../spec/draft-1.1.md#111-revisionsjson
[§11.1.1]: ../spec/draft-1.1.md#1111-revision-sets
[§11.2]: ../spec/draft-1.1.md#112-productionjson
[§11.3]: ../spec/draft-1.1.md#113-history
[§12]: ../spec/draft-1.1.md#12-identity
[§12.3]: ../spec/draft-1.1.md#123-offsets
[§13]: ../spec/draft-1.1.md#13-anchors
[§1.1]: ../spec/draft-1.1.md#11-why-this-format-exists
[§16]: ../spec/draft-1.1.md#16-preservation
[§16.2]: ../spec/draft-1.1.md#162-members
[§17]: ../spec/draft-1.1.md#17-extensions
[§20]: ../spec/draft-1.1.md#20-privacy-considerations
