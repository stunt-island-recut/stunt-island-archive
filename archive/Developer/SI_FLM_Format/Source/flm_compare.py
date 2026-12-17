#!/usr/bin/env python3
"""
Compare two Stunt Island FLM files using parsed metadata from flm_extract.py.
"""

from __future__ import annotations

import argparse
from pathlib import Path

from flm_extract import (
    default_sires_names_path,
    load_sires_names,
    parse_film_file_with_names,
)


def _int_keys(opmap: dict[str, int]) -> dict[int, int]:
    return {int(k, 16): v for k, v in opmap.items()}


def main() -> int:
    ap = argparse.ArgumentParser(description="Compare two .FLM files")
    ap.add_argument("film_a", type=Path, help="First .FLM file")
    ap.add_argument("film_b", type=Path, help="Second .FLM file")
    ap.add_argument(
        "--sires-names",
        type=Path,
        default=default_sires_names_path(),
        help="Path to SIResNames.h for shape ID names",
    )
    ap.add_argument("--no-shape-names", action="store_true", help="Disable shape-name lookup")
    ap.add_argument("--non-strict", action="store_true", help="Continue through parser anomalies")
    args = ap.parse_args()

    shape_names = {} if args.no_shape_names else load_sires_names(args.sires_names)
    a = parse_film_file_with_names(args.film_a, shape_names, strict=not args.non_strict)
    b = parse_film_file_with_names(args.film_b, shape_names, strict=not args.non_strict)

    print(f"A: {args.film_a}")
    print(f"B: {args.film_b}")
    print("Core stats:")
    print(f"  slices:      {a['slice_count']} vs {b['slice_count']}")
    print(f"  max_obj:     {a['max_obj']} vs {b['max_obj']}")
    print(f"  view_obj:    {a['view_obj']} vs {b['view_obj']}")
    print(f"  payload_len: {a['byte_len']} vs {b['byte_len']}")

    print("Event kinds (A vs B, delta=B-A):")
    kinds = sorted(set(a.get("event_kind_counts", {})) | set(b.get("event_kind_counts", {})))
    for kind in kinds:
        va = a.get("event_kind_counts", {}).get(kind, 0)
        vb = b.get("event_kind_counts", {}).get(kind, 0)
        print(f"  {kind:12s} {va:8d} vs {vb:8d}  delta={vb - va:+8d}")

    print("Top opcode deltas (hex opcode):")
    opa = _int_keys(a.get("opcode_counts", {}))
    opb = _int_keys(b.get("opcode_counts", {}))
    rows = []
    for code in sorted(set(opa) | set(opb)):
        va = opa.get(code, 0)
        vb = opb.get(code, 0)
        if va != vb:
            rows.append((abs(vb - va), code, va, vb))
    for _, code, va, vb in sorted(rows, reverse=True)[:30]:
        print(f"  0x{code:02X}: {va:8d} vs {vb:8d}  delta={vb - va:+8d}")
    if not rows:
        print("  (no opcode count differences)")

    ashapes = {row["shape_id"] for row in a.get("shape_usage", [])}
    bshapes = {row["shape_id"] for row in b.get("shape_usage", [])}
    only_a = sorted(ashapes - bshapes)
    only_b = sorted(bshapes - ashapes)
    print(f"Shape IDs only in A ({len(only_a)}): {only_a[:40]}")
    print(f"Shape IDs only in B ({len(only_b)}): {only_b[:40]}")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
