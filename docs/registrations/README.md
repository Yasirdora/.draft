# Registrations

*Informative. These are drafts, prepared for the editor to submit. None has been sent.*

A format is easier to adopt when the registries that tools consult know it: a mail client or a web
server looks up its media type, an archive identifies files by their description, and `file(1)`
names a file by its bytes. This folder holds the text of three registrations, ready to submit.

| Registry | What it records | Draft | How it is submitted | Status |
|---|---|---|---|---|
| IANA Media Types | `application/vnd.edraft.draft+zip`, in the vendor tree ([RFC 6838], [RFC 6839] for `+zip`) | [iana-media-type.md](iana-media-type.md) | IANA's online application form for media types | Not submitted |
| Library of Congress, *Sustainability of Digital Formats* | A format description for archives and collecting institutions | [loc-format-description.md](loc-format-description.md) | Proposed to the format-description editors through the contact details on the site | Not submitted |
| `file(1)` / libmagic | A magic rule, so that `file` names a `.draft` file by its bytes ([§18]) | [libmagic.md](libmagic.md), [draft.magic](draft.magic) | A patch to `magic/Magdir/archive`, sent to the maintainer through the project's bug tracker | Not submitted |

## Before submitting

Each submission carries the editor's name and an email address for questions. The drafts name the
editor and leave the address to be filled in on the form itself: no address is published here.

- **Which edition to cite.** The specification is in public review until 13 February 2027. The
  drafts cite the tagged review edition, whose address never changes. A registration can be
  updated to point at the final edition when it is published.
- **One registration first.** The media type is the one the other two refer to. Submitting it
  first lets the format description and the magic rule cite it as registered.

## After submitting

Record each submission here: the date, the registry's reference or ticket, and its outcome. When
the media type is registered, update [§21] of the next edition to say so.

[RFC 6838]: https://www.rfc-editor.org/rfc/rfc6838
[RFC 6839]: https://www.rfc-editor.org/rfc/rfc6839
[§18]: ../../spec/draft-1.1.md#18-recognising-a-draft-file
[§21]: ../../spec/draft-1.1.md#21-media-type
