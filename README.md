# calendar-planning

A small CLI to print monthly calendars to PDF from JSON schedules, plus optional `.ics` export. This is a vibe-coding experiment built with Codex: prompt-led development, minimal polish, useful output.

## Quick start

```bash
uv sync
uv run calendar-planning 2025 1 --events data/sample_events.json
```

## What it does

- Single month or range (e.g. `1-3`) as a multi-page PDF.
- Events with weekly recurrence and exceptions; optional durations.
- Colored schedule blocks with a legend.
- Optional header/footer text and custom fonts.
- Optional `.ics` export (`--out-ics`, `--no-ics`).

## Input

See `data/sample_events.json` for the expected structure (events + blocks with weekly recurrence).

## Notes

- Default output: `out/calendar-YYYY-MM.pdf` (range: `out/calendar-YYYY-START-END.pdf`).
- Week start defaults to Monday (`--week-start MON`).
