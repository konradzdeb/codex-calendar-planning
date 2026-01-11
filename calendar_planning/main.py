from __future__ import annotations

from datetime import date
from pathlib import Path

import click

from . import calendar as calendar_module
from . import events as events_module


@click.command(context_settings={"help_option_names": ["-h", "--help"]})
@click.argument("year", type=int, required=False)
@click.argument("month", type=click.IntRange(1, 12), required=False)
@click.option(
    "--output",
    "-o",
    type=click.Path(dir_okay=False, path_type=Path),
    help="Output PDF path (defaults to calendar-YYYY-MM.pdf).",
)
@click.option(
    "--page-size",
    type=click.Choice(sorted(calendar_module.PAGE_SIZES.keys()), case_sensitive=False),
    default="A4",
    show_default=True,
    help="Page size to use.",
)
@click.option(
    "--week-start",
    type=click.Choice(sorted(calendar_module.WEEK_STARTS.keys()), case_sensitive=False),
    default="SUN",
    show_default=True,
    help="Weekday to start the calendar grid.",
)
@click.option(
    "--events",
    "-e",
    type=click.Path(exists=True, dir_okay=False, path_type=Path),
    help="JSON file with events and block definitions.",
)
@click.option(
    "--header",
    type=str,
    help="Header text printed above the calendar.",
)
@click.option(
    "--footer",
    type=str,
    help="Footer text printed below the calendar.",
)
def main(
    year: int | None,
    month: int | None,
    output: Path | None,
    page_size: str,
    week_start: str,
    events: Path | None,
    header: str | None,
    footer: str | None,
) -> None:
    today = date.today()
    if year is None:
        year = today.year
    if month is None:
        month = today.month

    page_size_key = page_size.upper()
    week_start_key = week_start.upper()

    if output is None:
        output_dir = Path("out")
        output_dir.mkdir(parents=True, exist_ok=True)
        output = output_dir / calendar_module.default_output_path(year, month)

    events_by_date = None
    block_occurrences_by_date = None
    legend_items = None
    if events is not None:
        loaded_events, loaded_blocks = events_module.load_calendar_data(events)
        events_by_date = events_module.events_for_month(loaded_events, year, month)
        block_occurrences_by_date = events_module.blocks_for_month(
            loaded_blocks, year, month
        )
        legend_items = events_module.block_legend_items(loaded_blocks)

    calendar_module.generate_month_pdf(
        year=year,
        month=month,
        output_path=output,
        page_size=calendar_module.PAGE_SIZES[page_size_key],
        firstweekday=calendar_module.WEEK_STARTS[week_start_key],
        block_occurrences_by_date=block_occurrences_by_date,
        legend_items=legend_items,
        events_by_date=events_by_date,
        header_text=header,
        footer_text=footer,
    )


if __name__ == "__main__":
    main()
