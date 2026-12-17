# Stunt Island FLM Tools

`flm_extract.py` parses binary `.FLM` files using the decode logic from `Freeflight/sifilm.cpp`.
`flm_compare.py` compares two `.FLM` files at the opcode/event/shape level.
`flm_trace_flags.py` prints variable/camera/credits/sound timeline.
`flm_corpus_analyze.py` batch-analyzes all films in a directory.

## Usage

Text summary:

```powershell
python Python_Scripts\flm_extract.py Sample_Films\DRAGRACE.FLM
```

Text summary + key timeline:

```powershell
python Python_Scripts\flm_extract.py Sample_Films\HISTOFLY.FLM --timeline --limit-events 120
```

Text summary with per-slice events:

```powershell
python Python_Scripts\flm_extract.py Sample_Films\DRAGRACE.FLM --events
```

Full JSON extraction:

```powershell
python Python_Scripts\flm_extract.py Sample_Films\DRAGRACE.FLM --json --out Python_Scripts\DRAGRACE.json
```

Compare two films:

```powershell
python Python_Scripts\flm_compare.py Sample_Films\DRAGRACE.FLM Sample_Films\HISTOFLY.FLM
```

Trace flags/timeline:

```powershell
python Python_Scripts\flm_trace_flags.py Sample_Films\HISTOFLY.FLM --limit 300
```

Analyze entire sample corpus:

```powershell
python Python_Scripts\flm_corpus_analyze.py Sample_Films --non-strict --out-json Python_Scripts\corpus_report.json
```

## What gets extracted

- Global film state:
  - slice count
  - `max_obj`
  - `view_obj`
  - credits text (two zero-terminated strings)
  - `nextvar[16]`
- Per object:
  - type flags (`E D S M R A`)
  - shape id (if drawable), plus shape name lookup from `SiRes/SIResNames.h` when available
  - position/rotation (raw fixed-point and converted float/degrees)
  - animation value (if present)
- Per slice:
  - inctime byte and declared length word
  - decoded event list (create/interp/vars/view/sound/etc.)
  - key timeline entries (camera/view switches, credits, sound, max object changes)
- File-wide stats:
  - event-kind counts
  - opcode counts
  - shape usage counts based on create events

## Notes

- The script enforces the `FILM` file signature.
- 32-bit "large" values are decoded as little-endian signed integers.
- Unknown opcode patterns raise a parse error with the file offset.
- Use `--non-strict` to continue parsing and collect anomalies (helpful for reverse engineering).
- See `Python_Scripts/FLM_NOTES.md` for inferred meaning of events and manual cross-reference.
- See `Python_Scripts/CORPUS_FINDINGS.md` for cross-film decoding clues.
