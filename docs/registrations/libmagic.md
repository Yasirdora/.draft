# `file(1)` and libmagic: a magic rule for `.draft` files

*A draft for the editor to submit. Not submitted.*

`file(1)` names a file by its bytes, using the magic database of the
[file project](https://github.com/file/file), which most Unix-like systems ship. Today it reports a
`.draft` file only as `Zip data (MIME type "application/vnd.edraft.draft+zip"?)`, from its generic
rule for ZIP archives that start with a `mimetype` entry. This patch names the format, its media
type and its extension.

## The rule

[`draft.magic`](draft.magic) is the rule on its own, for testing:

```
0	string	PK\003\004
>26	string	\x8\0\0\0mimetypeapplication/
>>50	string	vnd.edraft.draft+zip	Draft Screenplay Format
!:mime	application/vnd.edraft.draft+zip
!:ext	draft
```

A conforming writer puts the `mimetype` entry first, stored, with an 8-byte name and no extra field
([§4.4], [§18]). Its local header then has the name length 8 and extra-field length 0 at byte 26,
the name at byte 30, and the media type at byte 38; after `application/`, the subtype begins at
byte 50. This is the test the magic database already makes for EPUB and OpenDocument.

Try it with the examples in this repository. GNU `file` takes the rule with `-m`; the `file` that
ships with macOS reads it from the `MAGIC` environment variable:

```sh
file -m docs/registrations/draft.magic examples/the-kettle.draft
MAGIC=docs/registrations/draft.magic file examples/the-kettle.draft
# examples/the-kettle.draft: Draft Screenplay Format
```

The unit tests check the rule against the examples and against files that are not `.draft` files
([`test_registrations.py`](../../python/tests/test_registrations.py)).

## The patch

Upstream, the ZIP section of `magic/Magdir/archive` has a block for archives whose first entry is
`mimetype` (revision 1.223, May 2026, begins it with `>26 string \x8\0\0\0mimetypeapplication/`).
Each format in it is one test of the subtype at byte 50. The patch adds one, before the block's
catch-all for other ZIP archives with a `mimetype` entry:

```
#   Draft Screenplay Format screenplays
#   URL:	https://github.com/Yasirdora/.draft
#   From:	Yasir Dora, https://github.com/Yasirdora/.draft/issues
>>50	string	vnd.edraft.draft+zip	Draft Screenplay Format
!:mime	application/vnd.edraft.draft+zip
!:ext	draft
```

The file project's guidelines ask for a match of at least 32 bits that is unique: this one is the
20 bytes `vnd.edraft.draft+zip`, under the 24-byte header test the block already makes.

## Submitting

The maintainer takes new magic through the project's bug tracker, <https://bugs.astron.com/>, or
by mail to the project's list. At submission time:

1. Take `magic/Magdir/archive` from the current upstream source, add the lines above where the
   section says, and make the patch with `diff -u` against it.
2. Check that `file` built with the patched database names both examples as
   `Draft Screenplay Format` and still names an EPUB file as before.
3. Attach the patch and one example file, with a link to the specification ([§18]).

[§4.4]: ../../spec/draft-1.1.md#44-the-mimetype-entry
[§18]: ../../spec/draft-1.1.md#18-recognising-a-draft-file
