#!/usr/bin/env python3
# SPDX-FileCopyrightText: Ingo Ruhnke <grumbel@gmail.com>
"""Write catalog.json and thumbs/ for the film player's gallery.

Durations and pictures come from stunt-film. Titles, directors, years and
descriptions come from Doug Armknecht's film list. Entries are keyed by the
film's SHA-256, so copies share one and the player can also recognize films
in a local ZIP. Existing pictures are kept. Needs Pillow.
"""

import argparse
import base64
from concurrent.futures import ThreadPoolExecutor
import hashlib
import io
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile
import xml.etree.ElementTree as ET
import zipfile

from PIL import Image

SHEET = "Films/SI_Films_Feb_2026.xlsx"
NS = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"
TICKS = 50
CANDIDATES = 12
# LaborDay holds three films that the list tells apart by title only.
TRILOGY = {"LD2-FNL": "Labor Day", "ARBOR1": "Arbor Day", "ARBOR2": "Arbor Day",
           "FLAGDAY1": "Flag Day", "FLAGDAY2": "Flag Day"}


def film_list(path):
    with zipfile.ZipFile(path) as book:
        strings = ["".join(t.text or "" for t in item.iter(NS + "t"))
                   for item in ET.fromstring(book.read("xl/sharedStrings.xml"))]
        sheet = ET.fromstring(book.read("xl/worksheets/sheet1.xml"))
    rows = []
    for row in sheet.iter(NS + "row"):
        cells = {}
        for cell in row:
            value = cell.find(NS + "v")
            if value is not None:
                column = re.sub(r"\d", "", cell.get("r"))
                cells[column] = strings[int(value.text)] if cell.get("t") == "s" else value.text
        rows.append(cells)
    header = rows[0]
    return [{header[k]: v.strip() for k, v in row.items() if k in header}
            for row in rows[1:] if row]


def number(text):
    # Excel stores the film titled 747 and the years as floats.
    return re.sub(r"^(\d+)\.0$", r"\1", text)


def describe(name, rows):
    """Return the film list's fields for an archive path."""
    match = re.fullmatch(r"Films/(\w+)/(?:Vault/)?(?:(.+)/)?([^/]+)", name)
    if not match:
        return {}
    section, folder, filename = match.groups()
    if section == "OldPLAY" and folder:  # A second copy of Boz
        section = "MultiFLM"
    location = "\\".join(filter(None, (section, folder))).upper()
    stem = filename.rsplit(".", 1)[0]
    for row in rows:
        listed = row.get("Location", "").rstrip("\\").upper()
        title = number(row.get("Title", ""))
        if title == "Truck Wars 2":
            listed += "2"
        multiple = row.get("File Name") == "Multiple"
        # RAID.FLM has no location in the list.
        if listed not in (location, "") or not title:
            continue
        if not multiple and row.get("File Name", "").upper() != filename.upper():
            continue
        if folder == "LaborDay" and TRILOGY.get(stem.upper()) != title:
            continue
        entry = {"title": title}
        if multiple:
            entry["part"] = stem.upper()
        for key, column in (("director", "Director"), ("year", "Year"),
                            ("description", "Description")):
            if row.get(column):
                entry[key] = number(row[column])
        return entry
    return {}


def film_frames(player, path, game):
    """Return the frame count and evenly spread frames, untitled if possible."""
    dump = subprocess.run([player, "--dump", path, *game], check=True, text=True,
                          errors="replace", stdout=subprocess.PIPE,
                          stderr=subprocess.DEVNULL).stdout
    count = int(re.search(r"^(?:film|take) .*?(\d+) frames", dump, re.M)[1])
    cards = [(int(frame), state != " off") for frame, state in
             re.findall(r"^  frame (\d+)  title( off)?", dump, re.M)]
    spread = sorted({count * (2 * i + 1) // (2 * CANDIDATES) for i in range(CANDIDATES)})

    def titled(frame):
        shown = False
        for start, state in cards:
            if start <= frame:
                shown = state
        return shown
    return count, [f for f in spread if not titled(f)] or spread


def thumbnail(player, path, game, frames):
    """Return the busiest of the frames as WebP."""
    with tempfile.TemporaryDirectory() as tmp:
        shots = [Path(tmp, f"{frame}.bmp") for frame in frames]
        args = [arg for frame, shot in zip(frames, shots)
                for arg in ("--frame", str(frame), str(shot))]
        # Ground speckles would make empty grass look like a busy picture.
        subprocess.run([player, "--speckles", "0", *args, path, *game], check=True,
                       stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
        best = b""
        for shot in shots:
            with Image.open(shot) as image:
                small = image.convert("RGB").resize((320, 240), Image.Resampling.LANCZOS)
            data = io.BytesIO()
            small.save(data, "WEBP", quality=80, method=6)
            best = max(best, data.getvalue(), key=len)
        return best


def main():
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("game", type=Path, help="extracted game, for films without an ALL pack")
    parser.add_argument("--film-player", default="stunt-film", help="stunt-film program")
    parser.add_argument("--redraw", action="store_true", help="replace existing pictures")
    args = parser.parse_args()
    root = Path(__file__).resolve().parent
    source = root / "archive"
    rows = film_list(source / SHEET)
    films = {}
    for path in sorted(source.rglob("*")):
        if path.suffix.upper() not in {".FLM", ".TKE"}:
            continue
        digest = hashlib.sha256(path.read_bytes()).digest()
        info = describe(path.relative_to(source).as_posix(), rows)
        known = films.get(digest)
        if not known or info and not known[1]:
            films[digest] = (path, info)

    thumbs = root / "thumbs"
    thumbs.mkdir(exist_ok=True)
    output = root / "catalog.json"
    previous = json.loads(output.read_text()) if output.exists() and not args.redraw else {}

    def build(item):
        digest, (path, info) = item
        key = "sha256-" + base64.b64encode(digest).decode("ascii")
        thumb = digest.hex()[:16] + ".webp"
        if key in previous and (thumbs / thumb).is_file():
            return key, {"seconds": previous[key]["seconds"], **info, "thumb": thumb}
        packed = any(p.name.upper() == path.stem.upper() + ".ALL" for p in path.parent.iterdir())
        game = [] if packed else [str(args.game.resolve())]
        try:
            count, frames = film_frames(args.film_player, str(path), game)
            entry = {"seconds": round(count / TICKS, 1), **info, "thumb": thumb}
            picture = thumbnail(args.film_player, str(path), game, frames)
        except (subprocess.CalledProcessError, OSError, TypeError) as error:
            print(f"{path.relative_to(source)}: {error} {getattr(error, 'stderr', '')}")
            return key, info
        (thumbs / thumb).write_bytes(picture)
        return key, entry

    # The player spends most of its time waiting for the graphics driver.
    with ThreadPoolExecutor(2 * (os.cpu_count() or 1)) as pool:
        catalog = dict(pool.map(build, films.items()))
    output.write_text(
        json.dumps(catalog, indent=1, sort_keys=True, ensure_ascii=False) + "\n")
    drawn = {entry["thumb"] for entry in catalog.values() if "thumb" in entry}
    for path in thumbs.iterdir():
        if path.name not in drawn:
            path.unlink()
    print(f"{len(drawn)} of {len(films)} distinct films have pictures")


if __name__ == "__main__":
    main()
