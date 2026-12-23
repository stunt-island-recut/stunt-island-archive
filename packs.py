#!/usr/bin/env python3
# SPDX-FileCopyrightText: Ingo Ruhnke <grumbel@gmail.com>
"""Write packs/ for the films that the archive has without an ALL pack.

They share packs/GAME.ALL, which also covers the films that come with
stunt-island-recut's web player. A film with sound banks of its own beside it
gets a pack of its own, at the film's path below packs/.
"""

import argparse
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import subprocess
import sys


def main():
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("game", type=Path, help="extracted game directory")
    parser.add_argument("--make-pack", type=Path, help="make-pack.py of stunt-island-recut",
                        default="../stunt-island-recut/tools/make-pack.py")
    args = parser.parse_args()
    root = Path(__file__).resolve().parent
    source = root / "archive"
    output = root / "packs"

    def build(name, films):
        path = output / name
        path.parent.mkdir(parents=True, exist_ok=True)
        subprocess.run([sys.executable, args.make_pack, args.game, *films, "-o", path],
                       check=True)

    shared = []
    jobs = []
    for path in sorted(source.rglob("*")):
        if path.suffix.upper() not in {".FLM", ".TKE"}:
            continue
        beside = [p.name.upper() for p in path.parent.iterdir()]
        if path.stem.upper() + ".ALL" in beside:
            continue
        if any(name.endswith(".SMP") for name in beside):
            jobs.append((path.relative_to(source).with_suffix(".ALL"), [path]))
        else:
            shared.append(path)
    films = sorted((args.make_pack.resolve().parent.parent / "films").glob("*.FLM"))
    if not films:
        parser.error(f"{args.make_pack} has no films/ beside its directory")
    jobs.append(("GAME.ALL", shared + films))
    with ThreadPoolExecutor(4) as pool:
        list(pool.map(lambda job: build(*job), jobs))


if __name__ == "__main__":
    main()
