# Davis family tree

A public family-tree wiki for the Davis, Combest, and related families. The home person is Thomas Edward Davis.

The published site is [https://trak3r.github.io/family-tree/](https://trak3r.github.io/family-tree/).

## Public data rules

This repository and the public site keep names, dates, relationships, and research notes.

Person notes record the public records that were checked, any date or place conflicts, and why a line stops when no record names the next generation. Chart dates stay on the page when a later record disagrees.

They do not include:

- source photographs
- DNA match names or shared-DNA percentages
- Ancestry or other account identifiers

## View the wiki locally

This repository holds the wiki content and design files. The preview script clones Quartz into `.quartz/` on the first run.

Generate the person pages:

```bash
python3 scripts/build_wiki.py
```

Preview the wiki:

```bash
./scripts/serve_wiki.sh
```

Then open the URL the command prints. The first run installs Quartz and its plugins, so it needs network access.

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

Readable notes from the family documents are in `sources/transcriptions.md`. Person pages keep chart placements that a public record has not confirmed. Verified research and the reason a line cannot yet be extended belong in that person's notes.
