#!/usr/bin/env python3
"""
Trace variable flags and timeline-relevant events in a single FLM file.
"""

from __future__ import annotations

import argparse
from pathlib import Path

from flm_extract import default_sires_names_path, load_sires_names, parse_film_file_with_names


INTERESTING = {
    "var_set",
    "view_obj",
    "credits_set",
    "credits_clear",
    "sound",
    "max_obj",
    "before",
}


def main() -> int:
    ap = argparse.ArgumentParser(description="Trace flag and event timeline in a .FLM file")
    ap.add_argument("film", type=Path, help="Path to .FLM file")
    ap.add_argument("--non-strict", action="store_true", help="Continue through parser anomalies")
    ap.add_argument("--limit", type=int, default=400, help="Max timeline lines to print")
    ap.add_argument("--all-var-writes", action="store_true", help="Show redundant var writes too")
    ap.add_argument(
        "--sires-names",
        type=Path,
        default=default_sires_names_path(),
        help="Path to SIResNames.h",
    )
    ap.add_argument("--no-shape-names", action="store_true", help="Disable shape names")
    args = ap.parse_args()

    shape_names = {} if args.no_shape_names else load_sires_names(args.sires_names)
    parsed = parse_film_file_with_names(args.film, shape_names, strict=not args.non_strict)

    var_state = [None] * 16
    printed = 0

    print(f"File: {args.film}")
    print(f"Slices: {parsed['slice_count']}  MaxObj: {parsed['max_obj']}  ViewObj: {parsed['view_obj']}")
    print("Timeline:")

    for sl in parsed["slices"]:
        sid = sl["index"]
        for ev in sl["events"]:
            kind = ev["kind"]
            if kind not in INTERESTING:
                continue

            show = True
            if kind == "var_set":
                idx = ev["detail"]["var_index"]
                val = ev["detail"]["value"]
                prev = var_state[idx]
                if prev == val and not args.all_var_writes:
                    show = False
                var_state[idx] = val
                if show:
                    print(
                        f"  slice={sid:5d} off=0x{ev['pos']:04X} "
                        f"var[{idx}] {prev if prev is not None else 'None'} -> {val}"
                    )
            elif show:
                print(
                    f"  slice={sid:5d} off=0x{ev['pos']:04X} {kind:12s} {ev['detail']}"
                )

            if show:
                printed += 1
                if printed >= args.limit:
                    print(f"  ... truncated after {args.limit} lines")
                    print(f"Anomalies: {len(parsed.get('anomalies', []))}")
                    return 0

    print(f"Anomalies: {len(parsed.get('anomalies', []))}")
    for row in parsed.get("anomalies", [])[:20]:
        print(
            f"  off=0x{row['offset']:04X} op=0x{row['opcode']:02X} "
            f"{row['kind']} {row['message']}"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
