# Davis family tree

A public family-tree wiki for the Davis, Combest, and related families. The home person is Thomas Edward Davis.

The published site is [https://trak3r.github.io/family-tree/](https://trak3r.github.io/family-tree/).

## Public data rules

This repository and the public site keep names, dates, relationships, and research notes.

They do not include:

- source photographs
- DNA match names or shared-DNA percentages
- Ancestry or other account identifiers

## View the wiki locally

Generate the person pages:

```bash
python3 scripts/build_wiki.py
```

From a Quartz 5 checkout, copy this repository’s `content/` folder, `quartz.config.yaml`, `quartz/styles/custom.scss`, and `quartz/static/` into that checkout, then build and serve:

```bash
npx quartz build --serve
```

Then open [http://localhost:8080](http://localhost:8080).

The original local viewer is still in this repository. Serve the folder so the browser can load `data/family.json`:

```bash
python3 -m http.server 8765
```

Then open [http://127.0.0.1:8765](http://127.0.0.1:8765).

## Rebuild the tree files

After editing `data/family.json`, regenerate the interchange file:

```bash
python3 scripts/build_gedcom.py
```

Then regenerate the wiki pages:

```bash
python3 scripts/build_wiki.py
```

`data/family.ged` can be imported into other genealogy apps.

## Sources

Readable notes from the family documents are in `sources/transcriptions.md`. Uncertain readings are listed in `data/family.json` under `openQuestions`.
