#!/usr/bin/env python3
"""
Batch parse and analyze a directory of FLM files.
"""

from __future__ import annotations

import argparse
import json
from collections import Counter
from pathlib import Path
from statistics import median
from typing import Any

from flm_extract import default_sires_names_path, load_sires_names, parse_film_file_with_names


def swap16(v: int) -> int:
    return ((v & 0xFF) << 8) | ((v >> 8) & 0xFF)


def film_summary(parsed: dict[str, Any], name: str) -> dict[str, Any]:
    vals = [s["declared_len_word"] for s in parsed["slices"]]
    nonzero = [v for v in vals if v != 0]
    be_nonzero = [swap16(v) for v in nonzero]
    return {
        "file": name,
        "slice_count": parsed["slice_count"],
        "payload_len": parsed["byte_len"],
        "max_obj": parsed["max_obj"],
        "view_obj": parsed["view_obj"],
        "event_kind_counts": parsed.get("event_kind_counts", {}),
        "anomaly_count": len(parsed.get("anomalies", [])),
        "opcode_count": len(parsed.get("opcode_counts", {})),
        "declared_len_nonzero_count": len(nonzero),
        "declared_len_le_mod256_zero_pct": (
            (sum(1 for v in nonzero if v % 256 == 0) / len(nonzero) * 100.0) if nonzero else 0.0
        ),
        "declared_len_le_top": Counter(nonzero).most_common(12),
        "declared_len_be_top": Counter(be_nonzero).most_common(12),
        "declared_len_be_median": median(be_nonzero) if be_nonzero else None,
    }


def main() -> int:
    ap = argparse.ArgumentParser(description="Analyze all .FLM files in a directory")
    ap.add_argument("directory", type=Path, nargs="?", default=Path("Sample_Films"))
    ap.add_argument("--out-json", type=Path, help="Write full report JSON")
    ap.add_argument("--non-strict", action="store_true", help="Continue parsing on anomalies")
    ap.add_argument(
        "--sires-names",
        type=Path,
        default=default_sires_names_path(),
        help="Path to SIResNames.h",
    )
    ap.add_argument("--no-shape-names", action="store_true", help="Disable shape names")
    args = ap.parse_args()

    films = sorted(args.directory.glob("*.FLM"))
    shape_names = {} if args.no_shape_names else load_sires_names(args.sires_names)

    by_file: list[dict[str, Any]] = []
    failed: list[dict[str, str]] = []

    all_event_kinds = Counter()
    all_opcodes = Counter()
    all_shapes = Counter()
    common_opcode_set: set[str] | None = None

    for film in films:
        try:
            parsed = parse_film_file_with_names(film, shape_names, strict=not args.non_strict)
        except Exception as exc:
            failed.append({"file": film.name, "error": str(exc)})
            continue

        fs = film_summary(parsed, film.name)
        by_file.append(fs)
        all_event_kinds.update(parsed.get("event_kind_counts", {}))
        all_opcodes.update(parsed.get("opcode_counts", {}))
        all_shapes.update({str(x["shape_id"]): x["create_count"] for x in parsed.get("shape_usage", [])})

        opcode_set = set(parsed.get("opcode_counts", {}).keys())
        common_opcode_set = opcode_set if common_opcode_set is None else (common_opcode_set & opcode_set)

    report = {
        "directory": str(args.directory),
        "total_films": len(films),
        "parsed_films": len(by_file),
        "failed_films": failed,
        "aggregate_event_kinds": dict(all_event_kinds),
        "aggregate_opcodes_top": all_opcodes.most_common(80),
        "aggregate_shapes_top": all_shapes.most_common(80),
        "common_opcodes_all_parsed_films": sorted(common_opcode_set or []),
        "files": by_file,
    }

    print(f"Directory: {args.directory}")
    print(f"Films: {len(films)}  Parsed: {len(by_file)}  Failed: {len(failed)}")
    if failed:
        print("Failures:")
        for row in failed:
            print(f"  {row['file']}: {row['error']}")
    print("Aggregate event kinds:")
    for k, v in sorted(all_event_kinds.items()):
        print(f"  {k:12s} {v:8d}")
    print("Common opcodes in every parsed film:")
    print(f"  {' '.join(sorted(common_opcode_set or []))}")
    print("Top shapes by create count:")
    for sid, c in all_shapes.most_common(20):
        print(f"  {sid:>6} x{c}")
    print("Per-file quick view:")
    for row in by_file:
        print(
            f"  {row['file']:<12s} slices={row['slice_count']:5d} "
            f"events={sum(row['event_kind_counts'].values()):7d} anomalies={row['anomaly_count']:4d} "
            f"lenLE%256==0={row['declared_len_le_mod256_zero_pct']:6.1f}%"
        )

    if args.out_json:
        args.out_json.write_text(json.dumps(report, indent=2), encoding="utf-8")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
