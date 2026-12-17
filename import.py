#!/usr/bin/env python3
# SPDX-FileCopyrightText: Ingo Ruhnke <grumbel@gmail.com>
"""Extract a verified Stunt Island Archive without modifying its files."""

import argparse
import hashlib
from pathlib import Path
import tempfile
import zipfile


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("zip", type=Path)
    parser.add_argument("output", type=Path, help="new directory, normally archive")
    args = parser.parse_args()
    expected, name = Path(__file__).with_name("SHA256SUMS").read_text().split()
    if args.output.exists():
        parser.error(f"{args.output} already exists. Choose a new directory.")
    with args.zip.open("rb") as source:
        if hashlib.file_digest(source, "sha256").hexdigest() != expected:
            parser.error(f"SHA-256 mismatch for {name}")
        with tempfile.TemporaryDirectory(dir=args.output.parent) as tmp:
            root = Path(tmp) / "archive"
            with zipfile.ZipFile(source) as archive:
                seen = set()
                for entry in archive.infolist():
                    name = entry.filename.rstrip("/")
                    path = Path(name)
                    if (path.is_absolute() or ".." in path.parts or path.as_posix() != name
                            or any(p.lower() == ".git" for p in path.parts)):
                        raise ValueError(f"Unsafe archive path: {name}")
                    if name.casefold() in seen:
                        raise ValueError(f"Duplicate path: {name}")
                    seen.add(name.casefold())
                    archive.extract(entry, root)
            root.rename(args.output)


if __name__ == "__main__":
    main()
