from __future__ import annotations

import calendar
from datetime import date
from pathlib import Path
from typing import Mapping, Sequence, TYPE_CHECKING

from reportlab.lib.pagesizes import A4, LETTER
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen import canvas

if TYPE_CHECKING:
    from .events import Block, Occurrence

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


def default_range_output_path(year: int, start_month: int, end_month: int) -> Path:
    return Path(f"calendar-{year:04d}-{start_month:02d}-{end_month:02d}.pdf")


def month_title(year: int, month: int) -> str:
    return f"{calendar.month_name[month]} {year}"


def draw_calendar(
    pdf: canvas.Canvas,
    year: int,
    month: int,
    page_size: tuple[float, float],
    firstweekday: int,
    block_occurrences_by_date: Mapping[date, list["Block"]] | None = None,
    legend_items: Sequence["Block"] | None = None,
    events_by_date: Mapping[date, list["Occurrence"]] | None = None,
    header_text: str | None = None,
    footer_text: str | None = None,
    font_regular: str = "Helvetica",
    font_bold: str = "Helvetica-Bold",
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

    header_text = header_text.strip() if header_text else ""
    footer_text = footer_text.strip() if footer_text else ""
    if header_text:
        header_font = font_regular
        header_font_size = 9
        header_y = height - margin + 12
        draw_centered_text(
            pdf,
            header_text,
            (left + right) / 2,
            header_y,
            right - left,
            header_font,
            header_font_size,
        )

    pdf.setFont(font_bold, 18)
    pdf.drawCentredString(width / 2, top - 18, month_title(year, month))

    legend_items = list(legend_items or [])
    legend_height = legend_block_height(
        pdf,
        legend_items,
        right - left,
        font_name=font_regular,
        font_size=9,
        swatch_size=10,
        text_gap=4,
        item_gap=12,
    )

    grid_top = top - title_height - legend_height - weekday_height
    grid_height = height - margin - (margin + title_height + legend_height + weekday_height)
    grid_bottom = grid_top - grid_height
    col_width = (right - left) / 7
    row_height = grid_height / rows

    if legend_items:
        draw_legend(
            pdf,
            legend_items,
            left,
            top - title_height,
            right,
            font_name=font_regular,
            font_size=9,
            swatch_size=10,
            text_gap=4,
            item_gap=12,
        )

    if footer_text:
        footer_font = font_regular
        footer_font_size = 9
        footer_y = max(10, margin - 18)
        draw_centered_text(
            pdf,
            footer_text,
            (left + right) / 2,
            footer_y,
            right - left,
            footer_font,
            footer_font_size,
        )

    if block_occurrences_by_date:
        pdf.saveState()
        for week_index, week in enumerate(weeks):
            for day_index, day in enumerate(week):
                if day == 0:
                    continue
                current_date = date(year, month, day)
                blocks = block_occurrences_by_date.get(current_date, [])
                if not blocks:
                    continue
                pdf.setFillColor(get_block_color(blocks[0].color))
                x = left + day_index * col_width
                y = grid_top - (week_index + 1) * row_height
                pdf.rect(x, y, col_width, row_height, stroke=0, fill=1)
        pdf.restoreState()

    pdf.setFont(font_bold, 10)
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

    pdf.setFont(font_regular, 9)
    event_font = font_bold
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
            event_lines = build_event_lines(
                pdf,
                occurrences,
                max_event_lines,
                col_width - 4,
                event_font,
                event_font_size,
            )
            event_y = y - 10
            for line in event_lines:
                pdf.drawString(x, event_y, line)
                event_y -= event_line_height
            pdf.setFont(font_regular, 9)


def generate_month_pdf(
    year: int,
    month: int,
    output_path: Path,
    page_size: tuple[float, float],
    firstweekday: int,
    block_occurrences_by_date: Mapping[date, list["Block"]] | None = None,
    legend_items: Sequence["Block"] | None = None,
    events_by_date: Mapping[date, list["Occurrence"]] | None = None,
    header_text: str | None = None,
    footer_text: str | None = None,
    font_regular: str = "Helvetica",
    font_bold: str = "Helvetica-Bold",
) -> None:
    pdf = canvas.Canvas(str(output_path), pagesize=page_size)
    draw_calendar(
        pdf,
        year,
        month,
        page_size,
        firstweekday,
        block_occurrences_by_date,
        legend_items,
        events_by_date,
        header_text,
        footer_text,
        font_regular,
        font_bold,
    )
    pdf.showPage()
    pdf.save()


def generate_calendar_pdf(
    year: int,
    months: Sequence[int],
    output_path: Path,
    page_size: tuple[float, float],
    firstweekday: int,
    block_occurrences_by_month: Mapping[int, Mapping[date, list["Block"]]] | None = None,
    legend_items: Sequence["Block"] | None = None,
    events_by_month: Mapping[int, Mapping[date, list["Occurrence"]]] | None = None,
    header_text: str | None = None,
    footer_text: str | None = None,
    font_regular: str = "Helvetica",
    font_bold: str = "Helvetica-Bold",
) -> None:
    pdf = canvas.Canvas(str(output_path), pagesize=page_size)
    total_pages = len(months)
    for page_index, month in enumerate(months, start=1):
        draw_calendar(
            pdf,
            year,
            month,
            page_size,
            firstweekday,
            block_occurrences_by_month.get(month) if block_occurrences_by_month else None,
            legend_items,
            events_by_month.get(month) if events_by_month else None,
            header_text,
            footer_text,
            font_regular,
            font_bold,
        )
        if total_pages > 1:
            draw_page_number(pdf, page_index, total_pages, page_size, font_regular)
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


def draw_centered_text(
    pdf: canvas.Canvas,
    text: str,
    center_x: float,
    y: float,
    max_width: float,
    font_name: str,
    font_size: int,
) -> None:
    pdf.saveState()
    pdf.setFont(font_name, font_size)
    trimmed = fit_text(pdf, text, max_width, font_name, font_size)
    pdf.drawCentredString(center_x, y, trimmed)
    pdf.restoreState()


def wrap_text(
    pdf: canvas.Canvas,
    text: str,
    max_width: float,
    font_name: str,
    font_size: int,
) -> list[str]:
    if not text:
        return [""]

    lines: list[str] = []
    for raw_line in text.splitlines():
        words = raw_line.split()
        if not words:
            lines.append("")
            continue
        current = ""
        for word in words:
            candidate = f"{current} {word}".strip()
            if pdf.stringWidth(candidate, font_name, font_size) <= max_width:
                current = candidate
                continue
            if current:
                lines.append(current)
            if pdf.stringWidth(word, font_name, font_size) <= max_width:
                current = word
                continue
            chunk = ""
            for ch in word:
                if pdf.stringWidth(chunk + ch, font_name, font_size) <= max_width:
                    chunk += ch
                else:
                    if chunk:
                        lines.append(chunk)
                    chunk = ch
            current = chunk
        if current:
            lines.append(current)
    return lines


def build_event_lines(
    pdf: canvas.Canvas,
    occurrences: Sequence["Occurrence"],
    max_lines: int,
    max_width: float,
    font_name: str,
    font_size: int,
) -> list[str]:
    if max_lines <= 0:
        return []
    lines: list[str] = []
    shown = 0
    for occurrence in occurrences:
        wrapped = wrap_text(
            pdf,
            occurrence.label(),
            max_width,
            font_name,
            font_size,
        )
        if len(lines) + len(wrapped) > max_lines:
            break
        lines.extend(wrapped)
        shown += 1

    remaining = len(occurrences) - shown
    if remaining > 0:
        if not lines:
            return [f"+{remaining} more"]
        if len(lines) < max_lines:
            lines.append(f"+{remaining} more")
        else:
            lines[-1] = f"+{remaining} more"
    return lines


def legend_block_height(
    pdf: canvas.Canvas,
    items: Sequence["Block"],
    max_width: float,
    *,
    font_name: str,
    font_size: int,
    swatch_size: float,
    text_gap: float,
    item_gap: float,
) -> float:
    if not items:
        return 0
    lines = 1
    line_width = 0.0
    for item in items:
        label_width = pdf.stringWidth(item.title, font_name, font_size)
        item_width = swatch_size + text_gap + label_width + item_gap
        if line_width + item_width > max_width and line_width > 0:
            lines += 1
            line_width = item_width
        else:
            line_width += item_width
    line_height = max(swatch_size, font_size) + 4
    return lines * line_height


def draw_legend(
    pdf: canvas.Canvas,
    items: Sequence["Block"],
    left: float,
    top: float,
    right: float,
    *,
    font_name: str,
    font_size: int,
    swatch_size: float,
    text_gap: float,
    item_gap: float,
) -> None:
    if not items:
        return
    pdf.saveState()
    pdf.setFont(font_name, font_size)
    max_width = right - left
    line_height = max(swatch_size, font_size) + 4
    line_top = top - 2
    x = left
    for item in items:
        label_width = pdf.stringWidth(item.title, font_name, font_size)
        item_width = swatch_size + text_gap + label_width + item_gap
        if x + item_width > left + max_width and x > left:
            x = left
            line_top -= line_height
        pdf.setFillColor(get_block_color(item.color))
        pdf.rect(x, line_top - swatch_size, swatch_size, swatch_size, stroke=0, fill=1)
        pdf.setFillColorRGB(0, 0, 0)
        pdf.drawString(x + swatch_size + text_gap, line_top - font_size, item.title)
        x += item_width
    pdf.restoreState()


def get_block_color(value: str) -> "colors.Color":
    from reportlab.lib import colors

    if not hasattr(get_block_color, "_cache"):
        setattr(get_block_color, "_cache", {})
    cache = getattr(get_block_color, "_cache")
    if value not in cache:
        cache[value] = colors.HexColor(value)
    return cache[value]


def draw_page_number(
    pdf: canvas.Canvas,
    page_number: int,
    total_pages: int,
    page_size: tuple[float, float],
    font_name: str,
) -> None:
    width, _ = page_size
    margin = 36
    pdf.saveState()
    pdf.setFont(font_name, 9)
    pdf.drawRightString(width - margin, 10, f"Page {page_number} of {total_pages}")
    pdf.restoreState()


def register_fonts(
    font_regular_path: Path | None,
    font_bold_path: Path | None,
) -> tuple[str, str]:
    font_regular = "Helvetica"
    font_bold = "Helvetica-Bold"

    if font_regular_path is not None:
        font_regular = f"{sanitize_font_name(font_regular_path.stem)}-Regular"
        pdfmetrics.registerFont(TTFont(font_regular, str(font_regular_path)))

    if font_bold_path is not None:
        font_bold = f"{sanitize_font_name(font_bold_path.stem)}-Bold"
        pdfmetrics.registerFont(TTFont(font_bold, str(font_bold_path)))
    elif font_regular_path is not None:
        font_bold = font_regular

    if font_regular_path is None and font_bold_path is not None:
        font_regular = font_bold

    return font_regular, font_bold


def sanitize_font_name(value: str) -> str:
    sanitized = "".join(ch if ch.isalnum() else "_" for ch in value.strip())
    return sanitized or "CustomFont"
