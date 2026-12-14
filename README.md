# Draft Screenplay Format

An open file format for screenplays: the `.draft` file.

A `.draft` file holds one screenplay — its text, a stable identity for every paragraph, notes
anchored to the exact words they are about, and optional production data such as revision sets,
locked pages and omitted scenes. It is a ZIP archive of JSON parts with a plain-text Fountain copy
inside, so any programming language can read it and a person with only an unzip tool can read the
script.

The format comes from [eDraft](https://edraft.xyz), which writes it today. This repository is where
it is specified in the open, so that any application can read and write it.

**Status:** the specification of version 1.1 is being published here for public review.

## Licences

The specification is under the [Community Specification License 1.0](LICENSES/Community-Specification-License-1.0.md),
code and schemas under the [Apache License 2.0](LICENSES/Apache-2.0.txt), and example and test files
under [CC0 1.0](LICENSES/CC0-1.0.txt). See [LICENSE.md](LICENSE.md).
