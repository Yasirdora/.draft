# IANA media type registration: `application/vnd.edraft.draft+zip`

*A draft for the editor to submit. Not submitted.*

The registration of the media type of [§21] in the vendor tree, as [RFC 6838] §5.6 lays out the
template, with the answers in the order IANA's media-type form asks for them. The `+zip`
structured syntax suffix is registered by [RFC 6839] §3.6, which is also what `application/epub+zip`
uses.

---

**Type name:** application

**Subtype name:** vnd.edraft.draft+zip

**Required parameters:** None.

**Optional parameters:** None.

**Encoding considerations:** binary.

**Security considerations:**

A `.draft` file is a ZIP archive holding JSON parts and a plain-text Fountain rendition. It contains
no active content: no scripts, macros or executable code, and no references to external
resources. The specification requires a reader not to fetch, open or run anything a file names,
and to treat every string as text to show, never as markup to interpret.

A file may have been made to do harm, so a reader applies limits before it decompresses or parses
anything: on the size of the file (128 MiB), the number of entries (512), the uncompressed size of
each entry (64 MiB) and of all entries (128 MiB), the compression ratio of a deflated entry
(200:1), the depth of JSON nesting (64), the number of script elements (100,000) and the length of
one element's text (1,000,000 UTF-16 code units). The limits hold for the bytes actually produced
while decompressing, not only for the sizes an entry declares, which defeats archives that declare
small sizes and inflate to large ones.

Entry names are never used as paths on disk. The specification refuses absolute paths, `..`
segments, backslashes, drive letters and control characters in entry names, so a tool that unpacks
a file cannot be led outside its folder. JSON parts are parsed strictly: duplicate member names,
which different parsers resolve differently, make a part invalid.

Each part carries a CRC-32 and a SHA-256 digest. These detect damage and edits made outside a
conforming application; they do not authenticate the author, since anyone who can change a part
can update its digest. The format has no signatures and no encryption.

A file can hold more than its reader sees: the original file a document was converted from,
earlier drafts, hidden text, damaged entries kept for recovery, the names in notes, and an
identifier that is the same in every copy of a script. The specification asks an application that
shares a file to say which of these it holds and to offer to leave them out, and forbids a writer
to record account names, device names, file-system paths or locations the person did not type.

Section 19 (security) and section 20 (privacy) of the published specification give these in full.

**Interoperability considerations:**

A `.draft` file is a ZIP archive in the profile of ISO/IEC 21320-1: every entry stored or
deflated, none encrypted, on a single disk, without ZIP64. Its first entry is named `mimetype`, is stored uncompressed,
and holds exactly the 32 ASCII bytes `application/vnd.edraft.draft+zip`, so the media type appears
at byte 38 of every file a conforming writer produces, as with EPUB and OpenDocument. The other
parts are UTF-8 JSON in the I-JSON profile ([RFC 7493]) and a UTF-8 Fountain rendition.

A file names the version of the specification it follows as `major.minor`. A reader opens a file
of a newer minor version, read-only, and refuses a file of a newer major version. An editor keeps
every part and every member it does not understand, so files pass between applications without
loss. A public conformance suite and an independent reference implementation accompany the
specification.

The extension `.draft` is also used by unrelated software. The specification therefore requires
programs to recognise a `.draft` file by its bytes, not by its name.

**Published specification:**

Draft Screenplay Format 1.1, public review edition 1 (15 December 2026):
<https://github.com/Yasirdora/.draft/blob/spec-1.1-review.1/spec/draft-1.1.md>

The current text, and the final edition when it is published:
<https://github.com/Yasirdora/.draft/blob/main/spec/draft-1.1.md>

**Applications that use this media type:**

Screenwriting applications, to save, exchange and archive screenplays with their notes and
production records: eDraft, and the open-source reference implementation `draftformat`
(<https://github.com/Yasirdora/.draft/tree/main/python>).

**Fragment identifier considerations:** None defined.

**Restrictions on usage:** None.

**Additional information:**

1. Deprecated alias names for this type: None.
2. Magic number(s): `50 4B 03 04` at offset 0; the bytes `mimetype` at offset 30; the bytes
   `application/vnd.edraft.draft+zip` at offset 38.
3. File extension(s): `.draft`
4. Macintosh file type code(s): None. The Apple uniform type identifier is `xyz.edraft.screenplay`.
5. Object Identifier(s) or OID(s): None.

**Person and email address to contact for further information:**

Yasir Dora, editor of the specification — the email address is given on the form.

**Intended usage:** COMMON

**Author:** Yasir Dora

**Change controller:** Yasir Dora

**Provisional registration?** No.

---

[§21]: ../../spec/draft-1.1.md#21-media-type
[RFC 6838]: https://www.rfc-editor.org/rfc/rfc6838
[RFC 6839]: https://www.rfc-editor.org/rfc/rfc6839
[RFC 7493]: https://www.rfc-editor.org/rfc/rfc7493
