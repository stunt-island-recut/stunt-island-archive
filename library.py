#!/usr/bin/env python3
# SPDX-FileCopyrightText: Ingo Ruhnke <grumbel@gmail.com>
"""Build a static playback library from the complete archive mirror."""

import argparse
import base64
import hashlib
import json
from pathlib import Path
import shutil


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--symlink", action="store_true", help="link files for local preview")
    args = parser.parse_args()
    root = Path(__file__).resolve().parent
    source = root / "archive"
    output = root / "public"
    files = output / "files"
    if not (source / "SI_Archive_Readme.txt").is_file():
        parser.error("Missing extracted archive")
    if output.exists():
        parser.error("Use a fresh checkout or move the existing public directory first.")
    files.mkdir(parents=True)
    shutil.copyfile(root / "index.html", output / "index.html")
    shutil.copyfile(source / "SI_Archive_Readme.txt", files / "SI_Archive_Readme.txt")
    shutil.copyfile(root / "catalog.json", files / "catalog.json")
    shutil.copytree(root / "thumbs", files / "thumbs")
    index = {}
    paths = [(path, path.relative_to(source).as_posix()) for path in source.rglob("*")]
    # Packs for films without one, see packs.py.
    packs = root / "packs"
    paths += [(path, path.relative_to(packs).as_posix()) for path in packs.rglob("*.ALL")]
    for path, name in paths:
        if (path.suffix.upper() not in {".FLM", ".TKE", ".ALL", ".SET"}
                and path.name.upper() not in {"PLAYONE.EXE", "PFONT.BIN"}):
            continue
        if not path.is_file() or path.is_symlink():
            raise ValueError(f"Unexpected file: {path}")
        if name in index:
            raise ValueError(f"The archive already has {name}")
        dest = files / name
        dest.parent.mkdir(parents=True, exist_ok=True)
        if args.symlink:
            dest.symlink_to(path)
        else:
            shutil.copyfile(path, dest)
        with dest.open("rb") as f:
            digest = hashlib.file_digest(f, "sha256").digest()
        index[name] = "sha256-" + base64.b64encode(digest).decode("ascii")
    (files / "index.json").write_text(json.dumps(index, indent=2, sort_keys=True) + "\n")


if __name__ == "__main__":
    main()
