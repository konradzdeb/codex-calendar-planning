from __future__ import annotations

import calendar
from datetime import date
from pathlib import Path
from typing import Mapping, TYPE_CHECKING

from reportlab.lib.pagesizes import A4, LETTER
from reportlab.pdfgen import canvas

if TYPE_CHECKING:
    from .events import Occurrence

PAGE_SIZES = {
    "A4": A4,
    "LETTER": LETTER,
}
WEEK_STARTS = {
    "MON": calendar.MONDAY,
    "SUN": calendar.SUNDAY,
}


def default_output_path(year: int, month: int) -> Path:
    return Path(f"calendar-{year:04d}-{month:02d}.pdf")


def month_title(year: int, month: int) -> str:
    return f"{calendar.month_name[month]} {year}"


def draw_calendar(
    pdf: canvas.Canvas,
    year: int,
    month: int,
    page_size: tuple[float, float],
    firstweekday: int,
    events_by_date: Mapping[date, list["Occurrence"]] | None = None,
) -> None:
    width, height = page_size
    margin = 36
    title_height = 30
    weekday_height = 18

    weeks = calendar.Calendar(firstweekday=firstweekday).monthdayscalendar(year, month)
    rows = len(weeks)

    left = margin
    right = width - margin
    top = height - margin

    pdf.setFont("Helvetica-Bold", 18)
    pdf.drawCentredString(width / 2, top - 18, month_title(year, month))

    grid_top = top - title_height - weekday_height
    grid_height = height - margin - (margin + title_height + weekday_height)
    grid_bottom = grid_top - grid_height
    col_width = (right - left) / 7
    row_height = grid_height / rows

    pdf.setFont("Helvetica-Bold", 10)
    weekday_y = grid_top + 4
    day_labels = [
        calendar.day_abbr[(firstweekday + offset) % 7] for offset in range(7)
    ]
    for index, label in enumerate(day_labels):
        x = left + index * col_width + 2
        pdf.drawString(x, weekday_y, label)

    pdf.setLineWidth(0.7)
    for col in range(8):
        x = left + col * col_width
        pdf.line(x, grid_top, x, grid_bottom)
    for row in range(rows + 1):
        y = grid_top - row * row_height
        pdf.line(left, y, right, y)

    pdf.setFont("Helvetica", 9)
    event_font = "Helvetica"
    event_font_size = 7
    event_line_height = event_font_size + 2
    max_event_lines = max(0, int((row_height - 18) // event_line_height))
    for week_index, week in enumerate(weeks):
        for day_index, day in enumerate(week):
            if day == 0:
                continue
            x = left + day_index * col_width + 2
            y = grid_top - week_index * row_height - 12
            pdf.drawString(x, y, str(day))
            if not events_by_date:
                continue
            current_date = date(year, month, day)
            occurrences = events_by_date.get(current_date, [])
            if not occurrences or max_event_lines == 0:
                continue

            pdf.setFont(event_font, event_font_size)
            available_lines = max_event_lines
            if len(occurrences) > max_event_lines:
                available_lines = max_event_lines - 1
            event_y = y - 10
            for occurrence in occurrences[:available_lines]:
                label = fit_text(
                    pdf,
                    occurrence.label(),
                    col_width - 4,
                    event_font,
                    event_font_size,
                )
                pdf.drawString(x, event_y, label)
                event_y -= event_line_height
            if len(occurrences) > max_event_lines:
                remaining = len(occurrences) - available_lines
                pdf.drawString(x, event_y, f"+{remaining} more")
            pdf.setFont("Helvetica", 9)


def generate_month_pdf(
    year: int,
    month: int,
    output_path: Path,
    page_size: tuple[float, float],
    firstweekday: int,
    events_by_date: Mapping[date, list["Occurrence"]] | None = None,
) -> None:
    pdf = canvas.Canvas(str(output_path), pagesize=page_size)
    draw_calendar(pdf, year, month, page_size, firstweekday, events_by_date)
    pdf.showPage()
    pdf.save()


def fit_text(
    pdf: canvas.Canvas,
    text: str,
    max_width: float,
    font_name: str,
    font_size: int,
) -> str:
    if pdf.stringWidth(text, font_name, font_size) <= max_width:
        return text
    suffix = "..."
    trimmed = text
    while trimmed and pdf.stringWidth(trimmed + suffix, font_name, font_size) > max_width:
        trimmed = trimmed[:-1]
    return f"{trimmed}{suffix}" if trimmed else suffix
