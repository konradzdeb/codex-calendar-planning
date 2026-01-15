from __future__ import annotations

from datetime import date
from pathlib import Path

import click

from . import calendar as calendar_module
from . import events as events_module
from . import ics as ics_module


def parse_months(value: str | None, default_month: int) -> list[int]:
    if value is None:
        return [default_month]
    raw = value.strip()
    if not raw:
        raise click.BadParameter("Month is required.")
    if "-" in raw:
        start_raw, end_raw = (part.strip() for part in raw.split("-", 1))
        if not start_raw or not end_raw:
            raise click.BadParameter(
                "Month range must look like 1-3.",
                param_hint="month",
            )
        try:
            start = int(start_raw)
            end = int(end_raw)
        except ValueError as exc:
            raise click.BadParameter(
                "Month range must be numeric (e.g. 1-3).",
                param_hint="month",
            ) from exc
        if not 1 <= start <= 12 or not 1 <= end <= 12:
            raise click.BadParameter(
                "Month range must be within 1-12.",
                param_hint="month",
            )
        if start > end:
            raise click.BadParameter(
                "Month range start must be <= end.",
                param_hint="month",
            )
        return list(range(start, end + 1))
    try:
        month = int(raw)
    except ValueError as exc:
        raise click.BadParameter(
            "Month must be a number or a range like 1-3.",
            param_hint="month",
        ) from exc
    if not 1 <= month <= 12:
        raise click.BadParameter("Month must be between 1 and 12.", param_hint="month")
    return [month]


def resolve_output_path(
    output: Path | None,
    year: int,
    months: list[int],
) -> Path:
    if not months:
        raise click.BadParameter("Month is required.")

    if len(months) == 1:
        default_name = calendar_module.default_output_path(year, months[0])
    else:
        default_name = calendar_module.default_range_output_path(
            year, months[0], months[-1]
        )

    if output is None:
        output_dir = Path("out")
        output_dir.mkdir(parents=True, exist_ok=True)
        return output_dir / default_name

    if output.exists() and output.is_dir():
        output.mkdir(parents=True, exist_ok=True)
        return output / default_name

    if len(months) > 1 and output.suffix.lower() != ".pdf":
        output.mkdir(parents=True, exist_ok=True)
        return output / default_name

    output.parent.mkdir(parents=True, exist_ok=True)
    return output


def resolve_ics_output_path(output: Path | None, pdf_output: Path) -> Path:
    if output is None:
        return pdf_output.with_suffix(".ics")
    if output.exists() and output.is_dir():
        raise click.BadParameter("ICS output must be a file path.", param_hint="out-ics")
    return output


@click.command(context_settings={"help_option_names": ["-h", "--help"]})
@click.argument("year", type=int, required=False)
@click.argument("month", required=False, metavar="MONTH|START-END")
@click.option(
    "--output",
    "-o",
    type=click.Path(dir_okay=True, path_type=Path),
    help=(
        "Output PDF path (defaults to out/calendar-YYYY-MM.pdf). "
        "For month ranges, outputs a single multi-page PDF."
    ),
)
@click.option(
    "--out-ics",
    type=click.Path(dir_okay=False, path_type=Path),
    help="Output ICS path (defaults to the PDF path with a .ics extension).",
)
@click.option(
    "--no-ics",
    is_flag=True,
    help="Skip generating the ICS file.",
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
    default="MON",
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
    "--font-regular",
    type=click.Path(exists=True, dir_okay=False, path_type=Path),
    help="Path to a TTF/OTF font file for regular text.",
)
@click.option(
    "--font-bold",
    type=click.Path(exists=True, dir_okay=False, path_type=Path),
    help="Path to a TTF/OTF font file for bold text.",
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
    month: str | None,
    output: Path | None,
    out_ics: Path | None,
    no_ics: bool,
    page_size: str,
    week_start: str,
    events: Path | None,
    font_regular: Path | None,
    font_bold: Path | None,
    header: str | None,
    footer: str | None,
) -> None:
    today = date.today()
    if year is None:
        year = today.year

    months = parse_months(month, today.month)

    page_size_key = page_size.upper()
    week_start_key = week_start.upper()
    font_regular_name, font_bold_name = calendar_module.register_fonts(
        font_regular, font_bold
    )

    loaded_events = None
    loaded_blocks = None
    legend_items = None
    if events is not None:
        loaded_events, loaded_blocks = events_module.load_calendar_data(events)
        legend_items = events_module.block_legend_items(loaded_blocks)

    output_path = resolve_output_path(output, year, months)
    ics_output_path = None
    if not no_ics:
        ics_output_path = resolve_ics_output_path(out_ics, output_path)

    if len(months) == 1:
        month_value = months[0]
        events_by_date = None
        block_occurrences_by_date = None
        if loaded_events is not None and loaded_blocks is not None:
            events_by_date = events_module.events_for_month(
                loaded_events, year, month_value
            )
            block_occurrences_by_date = events_module.blocks_for_month(
                loaded_blocks,
                year,
                month_value,
                calendar_module.WEEK_STARTS[week_start_key],
            )
        calendar_module.generate_month_pdf(
            year=year,
            month=month_value,
            output_path=output_path,
            page_size=calendar_module.PAGE_SIZES[page_size_key],
            firstweekday=calendar_module.WEEK_STARTS[week_start_key],
            block_occurrences_by_date=block_occurrences_by_date,
            legend_items=legend_items,
            events_by_date=events_by_date,
            header_text=header,
            footer_text=footer,
            font_regular=font_regular_name,
            font_bold=font_bold_name,
        )
    else:
        events_by_month = None
        block_occurrences_by_month = None
        if loaded_events is not None and loaded_blocks is not None:
            events_by_month = {}
            block_occurrences_by_month = {}
            for month_value in months:
                events_by_month[month_value] = events_module.events_for_month(
                    loaded_events, year, month_value
                )
                block_occurrences_by_month[month_value] = (
                    events_module.blocks_for_month(
                        loaded_blocks,
                        year,
                        month_value,
                        calendar_module.WEEK_STARTS[week_start_key],
                    )
                )

        calendar_module.generate_calendar_pdf(
            year=year,
            months=months,
            output_path=output_path,
            page_size=calendar_module.PAGE_SIZES[page_size_key],
            firstweekday=calendar_module.WEEK_STARTS[week_start_key],
            block_occurrences_by_month=block_occurrences_by_month,
            legend_items=legend_items,
            events_by_month=events_by_month,
            header_text=header,
            footer_text=footer,
            font_regular=font_regular_name,
            font_bold=font_bold_name,
        )

    if ics_output_path is not None:
        ics_module.write_calendar_ics(
            ics_output_path,
            events=loaded_events or [],
            blocks=loaded_blocks or [],
            year=year,
            months=months,
            week_start=calendar_module.WEEK_STARTS[week_start_key],
        )


if __name__ == "__main__":
    main()
