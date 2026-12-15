# Examples

Two complete `.draft` files of the same short, invented script, *The Kettle*, each unpacked in the
folder beside it so you can read every part without unzipping anything.

| File | What it shows |
|---|---|
| [the-kettle.draft](the-kettle.draft) · [unpacked](the-kettle/) | A script in development: a title page with keys and alignment, section and synopsis, scene numbers, dual dialogue, bold, italic and a highlight, an extension member (`ext`), and three note threads — one on exact words with a reply and a resolved status, one on a whole element, one detached. The manifest carries a script identity, so the file is version 1.1. |
| [the-kettle-issued.draft](the-kettle-issued.draft) · [unpacked](the-kettle-issued/) | The same script in production after its Blue revisions: `revisions.json` with a White and a Blue set, `production.json` with locked scene numbers, a page map, a breakdown tag and print options, a new scene `1A`, text marked with the revision set that changed it (`revisionID`), and snapshots under `history/` of the script as prepared and as issued in each set. |

Both were written by the [Python reference implementation](../python/), a canonical writer, so
the bytes are the same on every platform. [make_examples.py](make_examples.py) holds the documents
and writes them:

```sh
python examples/make_examples.py           # write the files
python examples/make_examples.py --check   # check that the files are exactly what the writer produces
```

[minimal_writer.py](minimal_writer.py) is a complete Writer in about 70 lines of standard-library
Python: the smallest program that writes a valid `.draft` file. The
[implementer's guide](../docs/implementers-guide.md) walks through it.

All script text, names and notes here are invented. The files are dedicated to the public domain
under [CC0 1.0](../LICENSES/CC0-1.0.txt): copy them into your own tests.
