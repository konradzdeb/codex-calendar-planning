from __future__ import annotations

import calendar as calendar_module
import json
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta
from pathlib import Path
from typing import Iterable

WEEKDAY_MAP = {
    "MON": calendar_module.MONDAY,
    "TUE": calendar_module.TUESDAY,
    "WED": calendar_module.WEDNESDAY,
    "THU": calendar_module.THURSDAY,
    "FRI": calendar_module.FRIDAY,
    "SAT": calendar_module.SATURDAY,
    "SUN": calendar_module.SUNDAY,
}
DEFAULT_EVENT_DURATION = timedelta(minutes=15)


@dataclass(frozen=True)
class RecurrenceRule:
    frequency: str
    interval: int
    byweekday: tuple[int, ...]
    until: date | None
    exceptions: frozenset[date]


@dataclass(frozen=True)
class Event:
    title: str
    start_date: date
    start_time: time | None
    duration: timedelta | None
    recurrence: RecurrenceRule | None


@dataclass(frozen=True)
class Block:
    title: str
    color: str
    start_date: date
    end_date: date
    recurrence: RecurrenceRule | None
    exceptions: frozenset[date]


@dataclass(frozen=True)
class Occurrence:
    title: str
    date: date
    time: time | None
    duration: timedelta | None

    def label(self) -> str:
        if self.time is None:
            return self.title
        return f"{self.time.strftime('%H:%M')} {self.title}"


def parse_date(value: str) -> date:
    try:
        return datetime.strptime(value, "%Y-%m-%d").date()
    except ValueError as exc:
        raise ValueError(f"Invalid date '{value}'. Use YYYY-MM-DD.") from exc


def parse_time(value: str) -> time:
    for fmt in ("%H:%M", "%H:%M:%S"):
        try:
            return datetime.strptime(value, fmt).time()
        except ValueError:
            continue
    raise ValueError(f"Invalid time '{value}'. Use HH:MM or HH:MM:SS.")


def parse_duration(raw: object, *, context: str) -> timedelta:
    if not isinstance(raw, dict):
        raise ValueError(f"{context} 'duration' must be an object.")

    def parse_part(value: object, label: str) -> int:
        if isinstance(value, bool) or not isinstance(value, int):
            raise ValueError(f"{context} 'duration.{label}' must be an integer.")
        if value < 0:
            raise ValueError(f"{context} 'duration.{label}' must be >= 0.")
        return value

    hours = parse_part(raw.get("hours", 0), "hours")
    minutes = parse_part(raw.get("minutes", 0), "minutes")
    duration = timedelta(hours=hours, minutes=minutes)
    if duration <= timedelta(0):
        raise ValueError(f"{context} 'duration' must be at least 1 minute.")
    return duration


def parse_color(value: str) -> str:
    if not isinstance(value, str):
        raise ValueError("Block 'color' must be a string.")
    raw = value.strip()
    if raw.startswith("#"):
        raw = raw[1:]
    if len(raw) != 6 or any(ch not in "0123456789abcdefABCDEF" for ch in raw):
        raise ValueError("Block 'color' must be a 6-digit hex value (e.g. #E8F2FF).")
    return f"#{raw.upper()}"


def parse_weekday(value: str | int) -> int:
    if isinstance(value, int):
        if 0 <= value <= 6:
            return value
        raise ValueError(f"Invalid weekday index '{value}'. Use 0-6.")
    key = value.strip().upper()
    if key in WEEKDAY_MAP:
        return WEEKDAY_MAP[key]
    raise ValueError(f"Invalid weekday '{value}'. Use MON-SUN.")


def week_start_date(value: date, week_start: int) -> date:
    offset = (value.weekday() - week_start) % 7
    return value - timedelta(days=offset)


def next_weekday_on_or_after(start_date: date, weekday: int) -> date:
    days_ahead = (weekday - start_date.weekday()) % 7
    return start_date + timedelta(days=days_ahead)


def block_anchor_week_start(
    start_date: date,
    byweekday: tuple[int, ...],
    week_start: int,
) -> date:
    anchor_weekday = min(byweekday, key=lambda day: (day - week_start) % 7)
    anchor_date = next_weekday_on_or_after(start_date, anchor_weekday)
    return week_start_date(anchor_date, week_start)


def parse_start(raw: dict) -> tuple[date, time | None]:
    if "start" in raw:
        value = raw["start"]
        if not isinstance(value, str):
            raise ValueError("Event 'start' must be a string.")
        for fmt in (
            "%Y-%m-%d %H:%M",
            "%Y-%m-%dT%H:%M",
            "%Y-%m-%d %H:%M:%S",
            "%Y-%m-%dT%H:%M:%S",
        ):
            try:
                parsed = datetime.strptime(value, fmt)
                return parsed.date(), parsed.time()
            except ValueError:
                continue
        return parse_date(value), None

    date_value = raw.get("date")
    if date_value is None:
        raise ValueError("Event must include 'start' or 'date'.")
    if not isinstance(date_value, str):
        raise ValueError("Event 'date' must be a string.")
    start_date = parse_date(date_value)

    time_value = raw.get("time")
    if time_value is None:
        return start_date, None
    if not isinstance(time_value, str):
        raise ValueError("Event 'time' must be a string.")
    return start_date, parse_time(time_value)


def parse_recurrence(raw: dict, start_date: date, *, context: str) -> RecurrenceRule:
    if not isinstance(raw, dict):
        raise ValueError(f"{context} 'recurrence' must be an object.")
    frequency = str(raw.get("frequency", "weekly")).lower()
    if frequency != "weekly":
        raise ValueError(f"Unsupported recurrence frequency '{frequency}'.")

    interval = int(raw.get("interval", 1))
    if interval < 1:
        raise ValueError("Recurrence interval must be >= 1.")

    byweekday_raw = raw.get("byweekday") or raw.get("weekday") or raw.get("weekdays")
    if byweekday_raw is None:
        byweekday = (start_date.weekday(),)
    else:
        if isinstance(byweekday_raw, (str, int)):
            byweekday_raw = [byweekday_raw]
        byweekday = tuple(parse_weekday(item) for item in byweekday_raw)
        if not byweekday:
            byweekday = (start_date.weekday(),)

    until_raw = raw.get("until")
    until = parse_date(until_raw) if until_raw else None

    exceptions_raw = raw.get("except") or raw.get("exceptions") or []
    if isinstance(exceptions_raw, str):
        exceptions_raw = [exceptions_raw]
    exceptions = frozenset(parse_date(item) for item in exceptions_raw)

    return RecurrenceRule(
        frequency=frequency,
        interval=interval,
        byweekday=byweekday,
        until=until,
        exceptions=exceptions,
    )


def parse_block_range(raw: dict) -> tuple[date, date]:
    start_raw = raw.get("start_date") or raw.get("start")
    end_raw = raw.get("end_date") or raw.get("end") or raw.get("until")
    if start_raw is None or end_raw is None:
        raise ValueError("Block must include 'start_date' and 'end_date'.")
    if not isinstance(start_raw, str) or not isinstance(end_raw, str):
        raise ValueError("Block 'start_date' and 'end_date' must be strings.")
    start_date = parse_date(start_raw)
    end_date = parse_date(end_raw)
    if end_date < start_date:
        raise ValueError("Block 'end_date' must be on or after 'start_date'.")
    return start_date, end_date


def parse_events(items: list[object]) -> list[Event]:
    events: list[Event] = []
    for index, raw in enumerate(items):
        if not isinstance(raw, dict):
            raise ValueError(f"Event #{index + 1} must be an object.")
        title = raw.get("title")
        if not isinstance(title, str) or not title.strip():
            raise ValueError(f"Event #{index + 1} requires a non-empty title.")
        start_date, start_time = parse_start(raw)
        if "duration" in raw and start_time is None:
            raise ValueError(f"Event #{index + 1} 'duration' requires a start time.")
        duration = None
        if start_time is not None:
            duration = (
                parse_duration(raw.get("duration"), context=f"Event #{index + 1}")
                if "duration" in raw
                else DEFAULT_EVENT_DURATION
            )
        recurrence_raw = raw.get("recurrence")
        recurrence = (
            parse_recurrence(recurrence_raw, start_date, context="Event")
            if recurrence_raw is not None
            else None
        )
        events.append(
            Event(
                title=title.strip(),
                start_date=start_date,
                start_time=start_time,
                duration=duration,
                recurrence=recurrence,
            )
        )
    return events


def parse_blocks(items: list[object]) -> list[Block]:
    blocks: list[Block] = []
    for index, raw in enumerate(items):
        if not isinstance(raw, dict):
            raise ValueError(f"Block #{index + 1} must be an object.")
        title_raw = raw.get("title")
        if not isinstance(title_raw, str) or not title_raw.strip():
            raise ValueError(f"Block #{index + 1} title must be a non-empty string.")
        title = title_raw.strip()

        color_raw = raw.get("color")
        color = parse_color(color_raw)

        start_date, end_date = parse_block_range(raw)
        recurrence_raw = raw.get("recurrence")
        recurrence = (
            parse_recurrence(recurrence_raw, start_date, context="Block")
            if recurrence_raw is not None
            else None
        )

        exceptions_raw = raw.get("except") or raw.get("exceptions") or []
        if isinstance(exceptions_raw, str):
            exceptions_raw = [exceptions_raw]
        if not isinstance(exceptions_raw, list):
            raise ValueError(f"Block #{index + 1} exceptions must be a list.")
        exceptions = frozenset(parse_date(item) for item in exceptions_raw)

        blocks.append(
            Block(
                title=title,
                color=color,
                start_date=start_date,
                end_date=end_date,
                recurrence=recurrence,
                exceptions=exceptions,
            )
        )
    return blocks


def load_calendar_data(path: Path) -> tuple[list[Event], list[Block]]:
    data = json.loads(path.read_text())
    if isinstance(data, dict):
        events_raw = data.get("events", [])
        blocks_raw = data.get("blocks", [])
        if "events" not in data and "blocks" not in data:
            raise ValueError("Expected a JSON object with 'events' or 'blocks'.")
    elif isinstance(data, list):
        events_raw = data
        blocks_raw = []
    else:
        raise ValueError("Expected a JSON list or an object with 'events'/'blocks'.")

    if not isinstance(events_raw, list):
        raise ValueError("'events' must be a list.")
    if not isinstance(blocks_raw, list):
        raise ValueError("'blocks' must be a list.")

    events = parse_events(events_raw)
    blocks = parse_blocks(blocks_raw)
    return events, blocks


def load_events(path: Path) -> list[Event]:
    events, _ = load_calendar_data(path)
    return events


def event_occurrences_for_month(
    event: Event,
    year: int,
    month: int,
) -> list[Occurrence]:
    days_in_month = calendar_module.monthrange(year, month)[1]
    occurrences: list[Occurrence] = []
    for day in range(1, days_in_month + 1):
        current_date = date(year, month, day)
        if current_date < event.start_date:
            continue
        if event.recurrence is None:
            if current_date == event.start_date:
                occurrences.append(
                    Occurrence(
                        event.title,
                        current_date,
                        event.start_time,
                        event.duration,
                    )
                )
            continue

        rule = event.recurrence
        if rule.until is not None and current_date > rule.until:
            continue
        if current_date in rule.exceptions:
            continue
        if rule.frequency == "weekly":
            weeks_since_start = (current_date - event.start_date).days // 7
            if weeks_since_start % rule.interval != 0:
                continue
            if current_date.weekday() not in rule.byweekday:
                continue
            occurrences.append(
                Occurrence(
                    event.title,
                    current_date,
                    event.start_time,
                    event.duration,
                )
            )
    return occurrences


def events_for_month(
    events: Iterable[Event],
    year: int,
    month: int,
) -> dict[date, list[Occurrence]]:
    events_by_date: dict[date, list[Occurrence]] = {}
    for event in events:
        for occurrence in event_occurrences_for_month(event, year, month):
            events_by_date.setdefault(occurrence.date, []).append(occurrence)

    for occurrences in events_by_date.values():
        occurrences.sort(
            key=lambda item: (item.time is None, item.time or time(0, 0), item.title)
        )
    return events_by_date


def block_legend_items(blocks: Iterable[Block]) -> list[Block]:
    seen: set[tuple[str, str]] = set()
    legend_items: list[Block] = []
    for block in blocks:
        key = (block.title, block.color)
        if key in seen:
            continue
        seen.add(key)
        legend_items.append(block)
    return legend_items


def block_dates_for_month(
    block: Block,
    year: int,
    month: int,
    week_start: int,
) -> set[date]:
    days_in_month = calendar_module.monthrange(year, month)[1]
    blocked_dates: set[date] = set()
    rule = block.recurrence
    anchor_week_start = (
        block_anchor_week_start(block.start_date, rule.byweekday, week_start)
        if rule is not None
        else week_start_date(block.start_date, week_start)
    )

    effective_end = block.end_date
    if rule is not None and rule.until is not None and rule.until < effective_end:
        effective_end = rule.until

    skip_dates = set(block.exceptions)
    if rule is not None:
        skip_dates.update(rule.exceptions)

    for day in range(1, days_in_month + 1):
        current_date = date(year, month, day)
        if current_date < block.start_date or current_date > effective_end:
            continue
        if rule is not None and current_date < anchor_week_start:
            continue
        if current_date in skip_dates:
            continue
        if rule is None:
            blocked_dates.add(current_date)
            continue

        weeks_since_anchor = (current_date - anchor_week_start).days // 7
        if weeks_since_anchor % rule.interval != 0:
            continue
        if current_date.weekday() not in rule.byweekday:
            continue
        blocked_dates.add(current_date)
    return blocked_dates


def blocks_for_month(
    blocks: Iterable[Block],
    year: int,
    month: int,
    week_start: int,
) -> dict[date, list[Block]]:
    blocked_dates: dict[date, list[Block]] = {}
    for block in blocks:
        for blocked_date in block_dates_for_month(block, year, month, week_start):
            blocked_dates.setdefault(blocked_date, []).append(block)
    return blocked_dates
