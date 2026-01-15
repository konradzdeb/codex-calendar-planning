from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, time, timedelta, timezone
from pathlib import Path
from typing import Iterable, Sequence
import uuid

from . import events as events_module


@dataclass(frozen=True)
class IcsEntry:
    summary: str
    start_date: date
    start_time: time | None
    duration: timedelta | None
    category: str | None


def escape_ics_text(value: str) -> str:
    return (
        value.replace("\\", "\\\\")
        .replace(";", "\\;")
        .replace(",", "\\,")
        .replace("\r\n", "\\n")
        .replace("\n", "\\n")
        .replace("\r", "\\n")
    )


def build_ics_entries(
    events: Iterable[events_module.Event],
    blocks: Iterable[events_module.Block],
    year: int,
    months: Sequence[int],
    week_start: int,
) -> list[IcsEntry]:
    entries: list[IcsEntry] = []
    for event in events:
        for month in months:
            for occurrence in events_module.event_occurrences_for_month(
                event, year, month
            ):
                entries.append(
                    IcsEntry(
                        summary=occurrence.title,
                        start_date=occurrence.date,
                        start_time=occurrence.time,
                        duration=occurrence.duration,
                        category="EVENT",
                    )
                )

    for block in blocks:
        for month in months:
            for blocked_date in events_module.block_dates_for_month(
                block,
                year,
                month,
                week_start,
            ):
                entries.append(
                    IcsEntry(
                        summary=block.title,
                        start_date=blocked_date,
                        start_time=None,
                        duration=None,
                        category="BLOCK",
                    )
                )

    entries.sort(
        key=lambda item: (
            item.start_date,
            item.start_time is None,
            item.start_time or time(0, 0),
            item.summary,
        )
    )
    return entries


def format_date(value: date) -> str:
    return value.strftime("%Y%m%d")


def format_datetime(value: datetime) -> str:
    return value.strftime("%Y%m%dT%H%M%S")


def render_ics(entries: Sequence[IcsEntry]) -> str:
    dtstamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    lines = [
        "BEGIN:VCALENDAR",
        "VERSION:2.0",
        "PRODID:-//calendar-planning//EN",
        "CALSCALE:GREGORIAN",
    ]

    for entry in entries:
        lines.append("BEGIN:VEVENT")
        lines.append(f"UID:{uuid.uuid4()}@calendar-planning")
        lines.append(f"DTSTAMP:{dtstamp}")
        lines.append(f"SUMMARY:{escape_ics_text(entry.summary)}")
        if entry.category:
            lines.append(f"CATEGORIES:{escape_ics_text(entry.category)}")
        if entry.start_time is None:
            start_value = format_date(entry.start_date)
            end_value = format_date(entry.start_date + timedelta(days=1))
            lines.append(f"DTSTART;VALUE=DATE:{start_value}")
            lines.append(f"DTEND;VALUE=DATE:{end_value}")
        else:
            start_dt = datetime.combine(entry.start_date, entry.start_time)
            lines.append(f"DTSTART:{format_datetime(start_dt)}")
            if entry.duration is not None:
                end_dt = start_dt + entry.duration
                lines.append(f"DTEND:{format_datetime(end_dt)}")
        lines.append("END:VEVENT")

    lines.append("END:VCALENDAR")
    return "\r\n".join(lines) + "\r\n"


def write_calendar_ics(
    output_path: Path,
    *,
    events: Iterable[events_module.Event],
    blocks: Iterable[events_module.Block],
    year: int,
    months: Sequence[int],
    week_start: int,
) -> None:
    entries = build_ics_entries(events, blocks, year, months, week_start)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(render_ics(entries))
