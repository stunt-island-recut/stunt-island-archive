# Stunt Island Archive 2026

This is an extracted mirror of the [February 2026 Stunt Island Archive](https://armknechted.com/sicentral/newpage/SIArchive.html)
collected by Doug Armknecht. His [original readme](archive/SI_Archive_Readme.txt)
asks readers to share the archive widely and lists the contributors.
See also the [archive news](archive/SI_Archive_News.txt) and
[film notes](archive/Films/READMES/). The original creators retain their rights.

The `archive/` tree preserves all 3,705 files with their original names
and contents, including DOS executables, historical websites, and email
collections. Treat the archived software as data. Git does not preserve
timestamps or empty directories. Keep the original ZIP for those.

## Verify the mirror

Run `sha256sum --quiet -c archive.sha256` from the repository root.
`SHA256SUMS` separately records the original ZIP digest. These are local
checksums of the imported copy, not publisher signatures.

To reproduce the import from the original ZIP, use Python 3.11 or newer.
The importer verifies the ZIP digest before extracting to a fresh directory.

```sh
tmp=$(mktemp -d)
python3 import.py ../../Stunt_Island_Archive_2026.zip "$tmp/archive"
(cd "$tmp" && sha256sum --quiet -c -) < archive.sha256
```

For a new edition, review the upstream changes and distribution notes,
update `SHA256SUMS`, and import into a fresh directory. Replace the old
tree as a unit so removed files do not linger. Regenerate the file list
with `find archive -type f -print0 | LC_ALL=C sort -z | xargs -0 sha256sum > archive.sha256`.

## Film player

The [Recut player](https://stunt-island-recut.github.io/film-player/)
loads a small index and requests individual files during playback.
286 of 566 films have matching ALL packs. Two takes share these packs.
The remaining films and takes need a local game folder.

For local playback, run `python3 library.py --symlink` here once, then
`nix run .#film-player-wasm` from a sibling `stunt-island-recut` checkout.
Move the generated `public/` aside and regenerate it after archive changes.

For hosted playback, publish this repository as
`stunt-island-recut/stunt-island-archive` with **Settings → Pages → Source**
set to **GitHub Actions**. The workflow verifies the mirror and runs
`python3 library.py`. Only the generated `public/` directory is uploaded
to Pages. It includes films, takes, sets, ALL packs, PFONT.BIN, both
PLAYONE versions used as data, and the original credits. The index at
`/stunt-island-archive/files/index.json` includes SHA-256 integrity values.
The entire mirror is visible to anyone who can read the Git repository.
