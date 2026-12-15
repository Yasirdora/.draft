# Library of Congress format description: Draft Screenplay Format

*A draft for the editor to propose. Not submitted.*

The Library of Congress describes formats for archives and collecting institutions in its
[Sustainability of Digital Formats](https://www.loc.gov/preservation/digital/formats/) resource.
Its editors write each description themselves; this draft gives them the facts, in the order of
the sections a description has. Sections the Library fills in from its own holdings are left out.

---

## Identification and description

**Full name.** Draft Screenplay Format, version 1.1.

**Description.** A file format for screenplays, with the notes written on them and the records
of a script in production. A `.draft` file is a ZIP archive whose first entry, `mimetype`, names
the format. Its parts are JSON documents: the script as a title page and a sequence of typed
elements (scene heading, action, character, dialogue and eleven others), each with a stable
identifier; notes as threads of messages anchored to words of the script, found again after the
text changes; and, for a script in production, coloured revision sets, locked scene numbers and
pages, omitted scenes and snapshots of each issued script. A plain-text rendition in Fountain
markup travels with every file, so the script can be read with an unzip tool and a text editor,
and can be recovered if the JSON is damaged. Each part carries a CRC-32 and a SHA-256 digest. The
specification defines how a reader treats a damaged file, and requires an application that edits
a file to keep every part and member it does not understand.

**Production phase.** Initial creation and revision of screenplays; exchange between writers,
producers and production offices; and the record of a script as issued for production.

**Relationship to other formats.**

- *Container:* ZIP, in the profile of ISO/IEC 21320-1.
- *Uses:* JSON ([RFC 8259]) in the I-JSON profile ([RFC 7493]), UTF-8 text.
- *Contains a rendition in:* Fountain, a plain-text screenplay markup.
- *Converted to and from:* Final Draft's FDX and Fountain, by the reference implementation.
- *Earlier version:* Draft Screenplay Format 1.0. A 1.1 file that uses none of the members 1.1
  added is exactly a 1.0 file; a 1.0 reader reads every 1.1 file.

## Sustainability factors

**Disclosure.** Fully disclosed. The specification is published in full, with JSON Schemas, a
conformance suite and a reference implementation, in a public repository. It was opened for public
review on 15 December 2026; the review closes on 13 February 2027.

**Documentation.** A normative specification (about 1,700 lines, 105 numbered requirements), a
primer, an implementer's guide, JSON Schemas for every JSON part, a conformance suite of 58 cases,
and an independent reference implementation in Python using only the standard library.

**Adoption.** New. The format is written by eDraft, a screenwriting application, and its public
specification was first published in December 2026. One independent implementation exists, the
reference implementation published with the specification. No other adoption is known at the time
of writing.

**Licensing and patents.** The specification is published under the Community Specification
License 1.0, under which contributors grant implementers a royalty-free licence to patent claims
necessary to implement it. The reference implementation and the JSON Schemas are under the Apache
License 2.0; the example and test files are dedicated to the public domain (CC0 1.0). The name of
the format and the extension `.draft` are not claimed as trademarks.

**Transparency.** High. The container is ZIP. The script, its notes and its production records
are UTF-8 JSON in a canonical layout, and the Fountain rendition of the script is UTF-8 text.
Only the original file a document was converted from, and data an application stores under its
own name, may be in other formats.

**Self-documentation.** Each file holds a manifest naming the format, its version, the application
that wrote it, the document's title, and every part with its size and digests. Notes carry their
authors' names and times as the authors gave them. The manifest holds no timestamps, so that two
saves of the same document are identical.

**External dependencies.** None. The format has no external references, fonts or resources.

**Technical protection considerations.** None. The format has no encryption and no digital rights
management; encrypted ZIP entries are treated as damaged.

## Quality and functionality factors

**Normal rendering.** Each element carries its type, and an application lays out the page
following screenplay conventions for that type. The file holds the text and its styles (bold,
italic, underline, strikeout, capitals, hidden text, highlight), not page geometry; locked page
breaks of a script in production are recorded as positions in the text.

**Integrity of document structure.** The sequence of typed elements, dual dialogue, scene numbers,
outline sections and act breaks are recorded explicitly.

**Integrity of layout and display.** Layout is not recorded beyond the element types, title-page
alignment and page breaks; the format leaves pagination to the application, except for the locked
pages of a script in production.

**Rendering of non-Latin scripts.** Text is Unicode, in UTF-8; offsets count UTF-16 code units.
The words a script prints for its own page furniture (`(MORE)`, `(CONT'D)`, `OMITTED`) may be
English or German.

## File type signifiers

| Tag | Value | Note |
|---|---|---|
| Filename extension | `draft` | Also used by unrelated software; programs recognise the format by its bytes. |
| Internet Media Type | `application/vnd.edraft.draft+zip` | In the IANA vendor tree. Not yet registered: registration is planned when the final 1.1 edition is published, after the review closes on 13 February 2027. |
| Magic numbers | Hex: `50 4B 03 04` at byte 0; ASCII: `mimetype` at byte 30; ASCII: `application/vnd.edraft.draft+zip` at byte 38 | As written by a conforming writer. |
| Apple uniform type identifier | `xyz.edraft.screenplay` | |
| Pronom PUID | None. | |
| Wikidata Title ID | None. | |

## Notes

**History.** The format was created for the screenwriting application eDraft, which writes version
1.0 and 1.1 files. Its specification was published for public review on 15 December 2026, with a
conformance suite and an independent reference implementation, so that other applications can
read and write it without eDraft.

## Format specifications

- Draft Screenplay Format 1.1, public review edition 1 (15 December 2026):
  <https://github.com/Yasirdora/.draft/blob/spec-1.1-review.1/spec/draft-1.1.md>
- Current text and final edition: <https://github.com/Yasirdora/.draft/blob/main/spec/draft-1.1.md>

## Useful references

- The repository, with schemas, conformance suite and reference implementation:
  <https://github.com/Yasirdora/.draft>
- A primer: <https://github.com/Yasirdora/.draft/blob/main/docs/primer.md>
- Conversions to and from FDX and Fountain:
  <https://github.com/Yasirdora/.draft/blob/main/docs/conversions.md>
- Fountain syntax: <https://fountain.io/syntax/>

---

[RFC 7493]: https://www.rfc-editor.org/rfc/rfc7493
[RFC 8259]: https://www.rfc-editor.org/rfc/rfc8259
