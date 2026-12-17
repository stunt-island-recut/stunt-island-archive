#!/usr/bin/env python3
"""
Parse Stunt Island .FLM film files using the decoding approach from Freeflight/sifilm.cpp.
"""

from __future__ import annotations

import argparse
import json
import re
from collections import Counter
from dataclasses import dataclass, field, asdict
from pathlib import Path
from typing import Any


SIF_EXISTS = 0x01
SIF_DRAW = 0x02
SIF_SHADOW = 0x04
SIF_MOVES = 0x08
SIF_ROTATES = 0x10
SIF_ANIMATES = 0x20

SIFILM_MAX_OBJ = 100
POS_SCALE = 0x10000
ROT_SCALE = 0x10000 / 360.0

OPCODE_MEANING = {
    "create": "Create/update object slot definition",
    "interp": "Per-slice interpolated update (move/rotate/animate)",
    "var_set": "Set variable/flag slot (0-15)",
    "view_obj": "Select active view/camera object",
    "credits_clear": "Clear credit text",
    "credits_set": "Set two-line credit text",
    "max_obj": "Set highest active object slot index",
    "sound": "Attach/start sound event marker",
    "before": "Timing/control opcode (exact semantics still under investigation)",
    "slice_end": "End of current slice",
}


class ParseError(RuntimeError):
    pass


@dataclass
class FilmObject:
    flags: int = 0
    obj_type: int = 0
    shape: int = 0
    x: int = 0
    y: int = 0
    z: int = 0
    rx: int = 0
    ry: int = 0
    rz: int = 0
    animate: int = 0
    data1: list[int] = field(default_factory=lambda: [0] * 9)
    data2: list[int] = field(default_factory=lambda: [0] * 9)

    def flags_text(self) -> str:
        return "".join(
            [
                "E" if self.obj_type & SIF_EXISTS else "-",
                "D" if self.obj_type & SIF_DRAW else "-",
                "S" if self.obj_type & SIF_SHADOW else "-",
                "M" if self.obj_type & SIF_MOVES else "-",
                "R" if self.obj_type & SIF_ROTATES else "-",
                "A" if self.obj_type & SIF_ANIMATES else "-",
            ]
        )

    def position_raw(self) -> tuple[int, int, int]:
        if self.obj_type & SIF_MOVES:
            return self.data1[0], self.data1[1], self.data1[2]
        return self.x, self.y, self.z

    def rotation_raw(self) -> tuple[int, int, int]:
        if self.obj_type & SIF_ROTATES:
            return self.data1[3], self.data1[4], self.data1[5]
        return self.rx, self.ry, self.rz

    def to_summary(self, obj_index: int) -> dict[str, Any]:
        px, py, pz = self.position_raw()
        rx, ry, rz = self.rotation_raw()
        summary: dict[str, Any] = {
            "object_index": obj_index,
            "type_flags": self.obj_type,
            "type_text": self.flags_text(),
            "position_raw": [px, py, pz],
            "position_float": [px / POS_SCALE, py / POS_SCALE, pz / POS_SCALE],
            "rotation_raw": [rx, ry, rz],
            "rotation_degrees": [rx / ROT_SCALE, ry / ROT_SCALE, rz / ROT_SCALE],
        }
        if self.obj_type & SIF_DRAW:
            summary["shape"] = self.shape
        if self.obj_type & SIF_ANIMATES:
            summary["animate"] = self.animate
        return summary


@dataclass
class SliceEvent:
    pos: int
    opcode: int
    kind: str
    detail: dict[str, Any]


@dataclass
class SliceSummary:
    index: int
    start_pos: int
    inctime: int
    declared_len_word: int
    end_pos: int
    events: list[SliceEvent] = field(default_factory=list)


class FilmParser:
    def __init__(
        self,
        data: bytes,
        shape_names: dict[int, str] | None = None,
        strict: bool = True,
    ):
        self.data = data
        self.pos = 0
        self.len = len(data)
        self.max_obj = 0
        self.view_obj = 0
        self.prevvar = [0] * 16
        self.nextvar = [0] * 16
        self.credits_lines = ["", ""]
        self.objs = [FilmObject() for _ in range(SIFILM_MAX_OBJ)]
        self.shape_names = shape_names or {}
        self.strict = strict
        self.opcode_counter: Counter[int] = Counter()
        self.event_kind_counter: Counter[str] = Counter()
        self.shape_use_counter: Counter[int] = Counter()
        self.anomalies: list[dict[str, Any]] = []

    def remaining(self) -> int:
        return self.len - self.pos

    def require(self, n: int, why: str) -> None:
        if self.pos + n > self.len:
            raise ParseError(f"Unexpected EOF while reading {why} at offset 0x{self.pos:04X}")

    def get_byte(self) -> int:
        self.require(1, "byte")
        b = self.data[self.pos]
        self.pos += 1
        return b

    def get_word(self) -> int:
        self.require(2, "word")
        w = self.data[self.pos] | (self.data[self.pos + 1] << 8)
        self.pos += 2
        return w

    def get_large_signed(self) -> int:
        lo = self.get_word()
        hi = self.get_word()
        val = (hi << 16) | lo
        if val >= 0x80000000:
            val -= 0x100000000
        return val

    def get_cstr(self) -> str:
        chars: list[int] = []
        while True:
            ch = self.get_byte()
            if ch == 0:
                break
            chars.append(ch)
        return bytes(chars).decode("latin-1", errors="replace")

    def parse_slice(self, slice_index: int) -> SliceSummary | None:
        if self.pos >= self.len:
            return None

        start_pos = self.pos
        inctime = self.get_byte()
        declared_len = self.get_word()
        summary = SliceSummary(
            index=slice_index,
            start_pos=start_pos,
            inctime=inctime,
            declared_len_word=declared_len,
            end_pos=self.pos,
        )

        while self.pos < self.len:
            op_pos = self.pos
            c = self.get_byte()
            self.opcode_counter[c] += 1
            if c == 0xFF:
                self.event_kind_counter["slice_end"] += 1
                summary.events.append(
                    SliceEvent(pos=op_pos, opcode=c, kind="slice_end", detail={})
                )
                summary.end_pos = self.pos
                return summary

            top = c >> 6
            obj_index = c & 0x3F

            if top == 0:
                obj = self.objs[obj_index]
                obj.obj_type = self.get_byte()
                detail: dict[str, Any] = {"object_index": obj_index, "type_flags": obj.obj_type}
                if obj.obj_type & SIF_EXISTS:
                    if obj.obj_type & SIF_DRAW:
                        obj.shape = self.get_word()
                        detail["shape"] = obj.shape
                        shape_name = self.shape_names.get(obj.shape)
                        if shape_name:
                            detail["shape_name"] = shape_name
                        self.shape_use_counter[obj.shape] += 1
                    if not (obj.obj_type & SIF_MOVES):
                        obj.x = self.get_large_signed()
                        obj.y = self.get_large_signed()
                        obj.z = self.get_large_signed()
                        detail["static_position"] = [obj.x, obj.y, obj.z]
                    if not (obj.obj_type & SIF_ROTATES):
                        obj.rz = self.get_word()
                        obj.rx = self.get_word()
                        obj.ry = self.get_word()
                        detail["static_rotation"] = [obj.rx, obj.ry, obj.rz]
                    for i in range(6):
                        obj.data1[i] = 0
                summary.events.append(SliceEvent(pos=op_pos, opcode=c, kind="create", detail=detail))
                self.event_kind_counter["create"] += 1

            elif top == 1:
                obj = self.objs[obj_index]
                if not (obj.obj_type & SIF_EXISTS):
                    msg = f"INTERP for non-existing object #{obj_index}"
                    if self.strict:
                        raise ParseError(f"{msg} at offset 0x{op_pos:04X}")
                    self.anomalies.append(
                        {"offset": op_pos, "opcode": c, "kind": "interp_non_existing", "message": msg}
                    )
                detail = {"object_index": obj_index}
                if obj.obj_type & SIF_MOVES:
                    obj.data1[0] = self.get_large_signed()
                    obj.data1[1] = self.get_large_signed()
                    obj.data1[2] = self.get_large_signed()
                    detail["move"] = [obj.data1[0], obj.data1[1], obj.data1[2]]
                if obj.obj_type & SIF_ROTATES:
                    obj.data1[3] = self.get_word()
                    obj.data1[4] = self.get_word()
                    obj.data1[5] = self.get_word()
                    detail["rotate"] = [obj.data1[3], obj.data1[4], obj.data1[5]]
                if obj.obj_type & SIF_ANIMATES:
                    obj.animate = self.get_word()
                    detail["animate"] = obj.animate
                summary.events.append(SliceEvent(pos=op_pos, opcode=c, kind="interp", detail=detail))
                self.event_kind_counter["interp"] += 1

            elif top == 2:
                if c < 0x90:
                    var_idx = c & 0x0F
                    val = self.get_word()
                    self.nextvar[var_idx] = val
                    summary.events.append(
                        SliceEvent(
                            pos=op_pos,
                            opcode=c,
                            kind="var_set",
                            detail={"var_index": var_idx, "value": val},
                        )
                    )
                    self.event_kind_counter["var_set"] += 1
                elif c < 0x98:
                    self.view_obj = c & 0x0F
                    summary.events.append(
                        SliceEvent(
                            pos=op_pos,
                            opcode=c,
                            kind="view_obj",
                            detail={"view_obj": self.view_obj},
                        )
                    )
                    self.event_kind_counter["view_obj"] += 1
                elif c == 0x98:
                    self.credits_lines = ["", ""]
                    summary.events.append(
                        SliceEvent(pos=op_pos, opcode=c, kind="credits_clear", detail={})
                    )
                    self.event_kind_counter["credits_clear"] += 1
                elif c == 0x99:
                    line1 = self.get_cstr()
                    line2 = self.get_cstr()
                    self.credits_lines = [line1, line2]
                    summary.events.append(
                        SliceEvent(
                            pos=op_pos,
                            opcode=c,
                            kind="credits_set",
                            detail={"line1": line1, "line2": line2},
                        )
                    )
                    self.event_kind_counter["credits_set"] += 1
                elif c == 0x9B:
                    self.max_obj = self.get_byte()
                    summary.events.append(
                        SliceEvent(
                            pos=op_pos,
                            opcode=c,
                            kind="max_obj",
                            detail={"max_obj": self.max_obj},
                        )
                    )
                    self.event_kind_counter["max_obj"] += 1
                elif c == 0x9C:
                    sound_a = self.get_byte()
                    sound_b = self.get_word()
                    summary.events.append(
                        SliceEvent(
                            pos=op_pos,
                            opcode=c,
                            kind="sound",
                            detail={"arg1": sound_a, "arg2": sound_b},
                        )
                    )
                    self.event_kind_counter["sound"] += 1
                elif c >= 0xA0:
                    before = self.get_word()
                    summary.events.append(
                        SliceEvent(
                            pos=op_pos,
                            opcode=c,
                            kind="before",
                            detail={"id": c & 0x1F, "value": before},
                        )
                    )
                    self.event_kind_counter["before"] += 1
                else:
                    msg = f"Unknown misc opcode 0x{c:02X}"
                    if self.strict:
                        raise ParseError(f"{msg} at offset 0x{op_pos:04X}")
                    self.anomalies.append(
                        {"offset": op_pos, "opcode": c, "kind": "unknown_misc_opcode", "message": msg}
                    )

            else:
                msg = f"Unknown opcode class 0x{c:02X}"
                if self.strict:
                    raise ParseError(f"{msg} at offset 0x{op_pos:04X}")
                self.anomalies.append(
                    {"offset": op_pos, "opcode": c, "kind": "unknown_opcode_class", "message": msg}
                )

        summary.end_pos = self.pos
        return summary

    def parse_all(self) -> dict[str, Any]:
        slices: list[SliceSummary] = []
        idx = 0
        while self.pos < self.len:
            sl = self.parse_slice(idx)
            if sl is None:
                break
            slices.append(sl)
            idx += 1

        max_scan = max(0, min(self.max_obj, SIFILM_MAX_OBJ))
        object_summaries = [
            self.objs[i].to_summary(i)
            for i in range(max_scan)
            if self.objs[i].obj_type & SIF_EXISTS
        ]
        for obj in object_summaries:
            if "shape" in obj and obj["shape"] in self.shape_names:
                obj["shape_name"] = self.shape_names[obj["shape"]]

        key_timeline: list[dict[str, Any]] = []
        for s in slices:
            for ev in s.events:
                if ev.kind in {"view_obj", "credits_set", "credits_clear", "sound", "max_obj"}:
                    key_timeline.append(
                        {
                            "slice": s.index,
                            "offset": ev.pos,
                            "kind": ev.kind,
                            "detail": ev.detail,
                        }
                    )

        shape_usage = []
        for sid, count in self.shape_use_counter.most_common():
            shape_usage.append(
                {
                    "shape_id": sid,
                    "shape_name": self.shape_names.get(sid),
                    "create_count": count,
                }
            )

        return {
            "byte_len": self.len,
            "slice_count": len(slices),
            "max_obj": self.max_obj,
            "view_obj": self.view_obj,
            "credits": self.credits_lines,
            "nextvar": self.nextvar,
            "objects": object_summaries,
            "shape_usage": shape_usage,
            "opcode_counts": {f"0x{k:02X}": v for k, v in sorted(self.opcode_counter.items())},
            "event_kind_counts": dict(self.event_kind_counter),
            "key_timeline": key_timeline,
            "anomalies": self.anomalies,
            "slices": [
                {
                    "index": s.index,
                    "start_pos": s.start_pos,
                    "inctime": s.inctime,
                    "declared_len_word": s.declared_len_word,
                    "end_pos": s.end_pos,
                    "events": [asdict(e) for e in s.events],
                }
                for s in slices
            ],
        }


def parse_film_file(path: Path) -> dict[str, Any]:
    shape_names = load_sires_names(default_sires_names_path())
    return parse_film_file_with_names(path, shape_names)


def parse_film_file_with_names(
    path: Path, shape_names: dict[int, str] | None, strict: bool = True
) -> dict[str, Any]:
    raw = path.read_bytes()
    if len(raw) < 4:
        raise ParseError("File too short to contain FILM header")
    if raw[:4] != b"FILM":
        raise ParseError("Missing FILM signature")
    parser = FilmParser(raw[4:], shape_names=shape_names, strict=strict)
    return parser.parse_all()


def default_sires_names_path() -> Path:
    return Path(__file__).resolve().parent.parent / "SiRes" / "SIResNames.h"


def load_sires_names(path: Path | None) -> dict[int, str]:
    if path is None or not path.exists():
        return {}
    names: dict[int, str] = {}
    base_id = 0
    define_re = re.compile(
        r"^\s*#define\s+SIRES_BASE_ID\s*\(\s*(0x[0-9A-Fa-f]+)\s*([+-]\s*\d+)?\s*\)"
    )
    entry_re = re.compile(
        r'^\s*\{\s*"([^"]+)"\s*,\s*\(SIRES_BASE_ID\+0x([0-9A-Fa-f]+)\)\s*\}\s*,?'
    )

    for line in path.read_text(encoding="latin-1", errors="replace").splitlines():
        md = define_re.search(line)
        if md:
            base = int(md.group(1), 16)
            adjust = md.group(2)
            if adjust:
                base += int(adjust.replace(" ", ""))
            base_id = base
            continue
        me = entry_re.search(line)
        if me:
            name = me.group(1)
            offset = int(me.group(2), 16)
            names[base_id + offset] = name
    return names


def print_text_report(
    parsed: dict[str, Any],
    source: Path,
    show_events: bool,
    show_timeline: bool,
    limit_events: int,
) -> None:
    print(f"File: {source}")
    print(f"Byte length (payload): {parsed['byte_len']}")
    print(f"Slices: {parsed['slice_count']}")
    print(f"Max objects: {parsed['max_obj']}")
    print(f"View object: {parsed['view_obj']}")
    print(f"Credits: {parsed['credits'][0]!r} | {parsed['credits'][1]!r}")
    print("Event kinds:")
    for k, v in sorted(parsed.get("event_kind_counts", {}).items()):
        print(f"  {k:12s} {v:8d}  {OPCODE_MEANING.get(k, '')}")
    print("Opcodes:")
    for k, v in parsed.get("opcode_counts", {}).items():
        print(f"  {k:>6} {v:8d}")
    anomalies = parsed.get("anomalies", [])
    print(f"Anomalies: {len(anomalies)}")
    for row in anomalies[:20]:
        print(
            f"  off=0x{row['offset']:04X} op=0x{row['opcode']:02X} "
            f"{row['kind']} {row['message']}"
        )
    if len(anomalies) > 20:
        print(f"  ... {len(anomalies) - 20} more")

    print("Objects:")
    if not parsed["objects"]:
        print("  (none)")
    for obj in parsed["objects"]:
        shape_txt = obj.get("shape", "-")
        if "shape_name" in obj:
            shape_txt = f"{shape_txt} ({obj['shape_name']})"
        print(
            "  #{object_index:02d} {type_text} shape={shape} pos={position_raw} rot={rotation_raw}".format(
                object_index=obj["object_index"],
                type_text=obj["type_text"],
                shape=shape_txt,
                position_raw=obj["position_raw"],
                rotation_raw=obj["rotation_raw"],
            )
        )
    if parsed.get("shape_usage"):
        print("Shape usage (create events):")
        for row in parsed["shape_usage"][:20]:
            label = row["shape_name"] if row.get("shape_name") else "(unknown)"
            print(f"  {row['shape_id']:5d} x{row['create_count']:4d}  {label}")

    if show_timeline:
        print("Timeline (camera/credit/sound/max-object events):")
        for row in parsed.get("key_timeline", [])[:limit_events]:
            print(
                f"  slice={row['slice']:5d} off=0x{row['offset']:04X} "
                f"{row['kind']}: {row['detail']}"
            )

    if show_events:
        print("Slices detail:")
        shown = 0
        for sl in parsed["slices"]:
            print(
                f"  slice {sl['index']:03d} start=0x{sl['start_pos']:04X} "
                f"inctime={sl['inctime']} len_word=0x{sl['declared_len_word']:04X} "
                f"end=0x{sl['end_pos']:04X}"
            )
            for ev in sl["events"]:
                print(
                    f"    @0x{ev['pos']:04X} op=0x{ev['opcode']:02X} "
                    f"{ev['kind']} {ev['detail']}"
                )
                shown += 1
                if shown >= limit_events:
                    print(f"    ... truncated after {limit_events} events")
                    return


def main() -> int:
    ap = argparse.ArgumentParser(description="Extract structure and state from Stunt Island .FLM files")
    ap.add_argument("film", type=Path, help="Path to .FLM file")
    ap.add_argument("--json", action="store_true", help="Emit full JSON output")
    ap.add_argument("--out", type=Path, help="Write output to file instead of stdout")
    ap.add_argument("--events", action="store_true", help="Include per-slice event detail in text mode")
    ap.add_argument("--timeline", action="store_true", help="Include key camera/credit/sound timeline")
    ap.add_argument(
        "--limit-events",
        type=int,
        default=300,
        help="Max events printed in --events/--timeline text output",
    )
    ap.add_argument(
        "--sires-names",
        type=Path,
        default=default_sires_names_path(),
        help="Path to SIResNames.h for shape ID to name mapping",
    )
    ap.add_argument(
        "--no-shape-names",
        action="store_true",
        help="Disable SIResNames.h lookup",
    )
    ap.add_argument(
        "--non-strict",
        action="store_true",
        help="Continue parsing and report anomalies instead of failing hard",
    )
    args = ap.parse_args()

    shape_names = {} if args.no_shape_names else load_sires_names(args.sires_names)
    parsed = parse_film_file_with_names(args.film, shape_names, strict=not args.non_strict)
    if args.json:
        text = json.dumps(parsed, indent=2)
        if args.out:
            args.out.write_text(text, encoding="utf-8")
        else:
            print(text)
    else:
        if args.out:
            # In text mode with --out, write the same report to a file.
            lines_path = args.out
            from io import StringIO
            import contextlib

            buf = StringIO()
            with contextlib.redirect_stdout(buf):
                print_text_report(
                    parsed,
                    args.film,
                    show_events=args.events,
                    show_timeline=args.timeline,
                    limit_events=args.limit_events,
                )
            lines_path.write_text(buf.getvalue(), encoding="utf-8")
        else:
            print_text_report(
                parsed,
                args.film,
                show_events=args.events,
                show_timeline=args.timeline,
                limit_events=args.limit_events,
            )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
