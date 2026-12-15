# Registrations

*Informative. These are drafts, prepared for the editor to submit. None has been sent.*

A format is easier to adopt when the registries that tools consult know it: a mail client or a web
server looks up its media type, an archive identifies files by their description, and `file(1)`
names a file by its bytes. This folder holds the text of three registrations, ready to submit.

| Registry | What it records | Draft | How it is submitted | Status |
|---|---|---|---|---|
| IANA Media Types | `application/vnd.edraft.draft+zip`, in the vendor tree ([RFC 6838], [RFC 6839] for `+zip`) | [iana-media-type.md](iana-media-type.md) | IANA's online application form for media types | Planned after the review: submitted with the final 1.1 edition |
| Library of Congress, *Sustainability of Digital Formats* | A format description for archives and collecting institutions | [loc-format-description.md](loc-format-description.md) | Proposed to the format-description editors through the contact details on the site | Not submitted |
| `file(1)` / libmagic | A magic rule, so that `file` names a `.draft` file by its bytes ([§18]) | [libmagic.md](libmagic.md), [draft.magic](draft.magic) | A patch to `magic/Magdir/archive`, sent to the maintainer through the project's bug tracker | Not submitted |

## Before submitting

Each submission carries the editor's name and an email address for questions. The drafts name the
editor and leave the address to be filled in on the form itself: no address is published here.

- **The media type waits for the final edition.** The specification is in public review until
  13 February 2027. The editor decided (15 December 2026) to register the media type once the
  final 1.1 edition is published, so that the registry cites a finished specification. Before
  submitting, replace the review-edition link in [iana-media-type.md](iana-media-type.md) with the
  final edition's.
- **The other two need not wait.** The magic rule and the format description name the media type
  as the specification defines it, and say that its registration is planned.

## After submitting

Record each submission here: the date, the registry's reference or ticket, and its outcome. When
the media type is registered, update [§21] of the next edition to say so.

[RFC 6838]: https://www.rfc-editor.org/rfc/rfc6838
[RFC 6839]: https://www.rfc-editor.org/rfc/rfc6839
[§18]: ../../spec/draft-1.1.md#18-recognising-a-draft-file
[§21]: ../../spec/draft-1.1.md#21-media-type
