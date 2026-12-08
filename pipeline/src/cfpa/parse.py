"""Parse the CDFW schedule table into rows.

The table format will drift eventually (it's someone else's ASP.NET app).
Every assumption here is checked; on drift we raise ParseError rather than
emit a partial table as if it were complete. A silent partial parse would be
worse than no data: it would look like a real (low) week.

Zero rows is NOT automatically drift. Confirmed live against production on
2026-09-14 (see ``tests/fixtures/schedule-empty-week-2026-09-14.html``, a
real captured response): a query CDFW's own server can answer with nothing
still renders the full ``#fishPlantsExternal`` table -- exact ``<thead>``,
a present ``<tbody>`` -- with zero ``<tr>``. It does not omit the table, and
it does not swap in an error page. So by the time every structural check
below has passed (table found, headers match exactly, tbody found), a
tbody with zero rows is CDFW's real "nothing matched" shape, not a broken
fetch -- a broken fetch fails one of the *earlier* checks instead. See
``parse_schedule_table``.

Zero rows is also not proof of an empty week. It says only that the query the
page ran matched nothing; which query that was is stated by the page's Time
Period option (``fetch.extract_time_period_view``). The 2026-09-14 capture is
the "Current-Future Plants" view answering nothing for a probe, which says
nothing about the rest of the year. ``cli.run`` refuses a page that is not
showing the full window before this parser's output is used for anything.
"""

from __future__ import annotations

import csv
import dataclasses
import datetime as dt
import html
import io
import re

STOCKID_RE = re.compile(r"stockid=(\d+)")
WEEK_RANGE_RE = re.compile(
    r"(\d{1,2})/(\d{1,2})/(\d{4})\s*-\s*(\d{1,2})/(\d{1,2})/(\d{4})"
)
TAG_RE = re.compile(r"<[^>]+>")
WS_RE = re.compile(r"\s+")


# The fewest rows a LIVE full-window fetch may parse before the run is refused.
#
# Evidence: the full window (a rolling year) has held 1,942 to 2,046 plant
# records seen per run across the 42 committed history commits from 2026-09-13
# to 2026-10-21 (records whose last_observed_at is that run's), and the live
# feed parsed 1,958 rows on 2026-10-20. 1,000 is about
# half of the lowest of those, so a normal day (or a quiet season, because the
# window spans all four) never trips it, while a truncated, empty or
# error-page-sized table does. Without a floor a valid but tiny table would
# pass every other check, and the history merge would mark each in-window
# plant missing from it as removed by CDFW.
#
# It applies to live fetches only. ``--fixture`` pages are small by design (the
# committed one-week fixture parses 41 rows), and the zero-row table stays a
# valid parse (see the module docstring).
MIN_LIVE_FULL_WINDOW_ROWS = 1000


class ParseError(RuntimeError):
    """The table did not match the expected shape. Fail loudly."""


class TooFewRowsError(ParseError):
    """A live full-window fetch parsed fewer rows than any real one has."""

    def __init__(self, rows: int, floor: int) -> None:
        self.rows = rows
        self.floor = floor
        super().__init__(
            f"the live full-window schedule parsed {rows} "
            f"{'row' if rows == 1 else 'rows'}, below the floor of {floor} "
            "(every real fetch so far parsed about 2,000). Refusing the run so "
            "a truncated or emptied table cannot mark plants as removed; the "
            "previous snapshot stays"
        )


def assert_live_row_floor(row_count: int) -> None:
    """Refuse a live full-window fetch with fewer than
    ``MIN_LIVE_FULL_WINDOW_ROWS`` rows. Never silently pass."""
    if row_count < MIN_LIVE_FULL_WINDOW_ROWS:
        raise TooFewRowsError(row_count, MIN_LIVE_FULL_WINDOW_ROWS)


@dataclasses.dataclass(frozen=True, slots=True)
class RawRow:
    week_start: dt.date
    week_end: dt.date
    cdfw_stock_id: int
    water_name: str
    counties: tuple[str, ...]
    species: str


def _strip_tags(fragment: str) -> str:
    return WS_RE.sub(" ", html.unescape(TAG_RE.sub(" ", fragment))).strip()


def _parse_week(cell_html: str) -> tuple[dt.date, dt.date]:
    m = WEEK_RANGE_RE.search(cell_html)
    if not m:
        raise ParseError(
            f"'Week of Plant' cell did not match <m>/<d>/<y>-<m>/<d>/<y>: {cell_html!r}"
        )
    m1, d1, y1, m2, d2, y2 = (int(g) for g in m.groups())
    start = dt.date(y1, m1, d1)
    end = dt.date(y2, m2, d2)
    if end != start + dt.timedelta(days=6):
        raise ParseError(
            f"week range is not exactly 7 days (Sunday..Saturday): {start} - {end}"
        )
    if start.weekday() != 6:  # Python: Monday=0 .. Sunday=6
        raise ParseError(f"week start {start} is not a Sunday (CDFW's own week shape)")
    return start, end


def _parse_water_cell(cell_html: str) -> tuple[int, str]:
    m = STOCKID_RE.search(cell_html)
    if not m:
        raise ParseError(
            f"'Water Name' cell has no stockid= map link -- id source lost: {cell_html!r}"
        )
    stock_id = int(m.group(1))
    name = _strip_tags(cell_html)
    name = re.sub(r"\s*View Water Body in Map\s*$", "", name).strip()
    if not name:
        raise ParseError(f"water name is empty after stripping markup: {cell_html!r}")
    return stock_id, name


def parse_schedule_table(html_doc: str) -> list[RawRow]:
    """Parse every row of the '#fishPlantsExternal' table.

    Raises ParseError on any structural surprise: missing table, wrong
    header shape, missing tbody, wrong column count, unparseable cell.
    Never returns a partial list silently -- either every row parses, or
    the function raises.

    The one case that does NOT raise: the table, headers, and tbody are all
    present and well-formed, but the tbody has zero <tr> rows. That is a
    real "nothing matched" result (confirmed against production -- see the
    module docstring), not a parse failure, and returns an empty list.
    """
    table_m = re.search(
        r'(?s)<table[^>]*id="fishPlantsExternal"[^>]*>(.*?)</table>', html_doc
    )
    if not table_m:
        raise ParseError('no <table id="fishPlantsExternal"> found in the page')
    table_html = table_m.group(1)

    thead_m = re.search(r"(?s)<thead>(.*?)</thead>", table_html)
    if not thead_m:
        raise ParseError("schedule table has no <thead>")
    headers = [
        _strip_tags(h) for h in re.findall(r"(?s)<th[^>]*>(.*?)</th>", thead_m.group(1))
    ]
    expected_headers = ["Week of Plant", "Water Name", "Counties", "Species"]
    if headers != expected_headers:
        raise ParseError(
            f"table headers changed: expected {expected_headers}, got {headers}"
        )

    tbody_m = re.search(r"(?s)<tbody>(.*?)</tbody>", table_html)
    if not tbody_m:
        raise ParseError("schedule table has no <tbody>")

    row_htmls = re.findall(r"(?s)<tr[^>]*>(.*?)</tr>", tbody_m.group(1))
    # Reaching here means the table exists, its headers matched exactly, and
    # its tbody exists -- every structural gate above has already passed.
    # Zero <tr> at this point is CDFW's real "nothing matched" shape (see
    # the module docstring), not a parse failure, so it returns [] rather
    # than raising.

    rows: list[RawRow] = []
    for i, row_html in enumerate(row_htmls):
        cells = re.findall(r"(?s)<td[^>]*>(.*?)</td>", row_html)
        if len(cells) != len(expected_headers):
            raise ParseError(
                f"row {i} has {len(cells)} <td> cells, expected {len(expected_headers)}: "
                f"{row_html!r}"
            )
        week_start, week_end = _parse_week(cells[0])
        stock_id, name = _parse_water_cell(cells[1])
        counties_text = _strip_tags(cells[2])
        if not counties_text:
            raise ParseError(f"row {i} has an empty Counties cell for {name!r}")
        counties = tuple(c.strip() for c in counties_text.split(",") if c.strip())
        species = _strip_tags(cells[3])
        if not species:
            raise ParseError(f"row {i} has an empty Species cell for {name!r}")

        rows.append(
            RawRow(
                week_start=week_start,
                week_end=week_end,
                cdfw_stock_id=stock_id,
                water_name=name,
                counties=counties,
                species=species,
            )
        )
    return rows


# The Export file's header row, as captured 2026-12-07
# (tests/fixtures/schedule-export-2026-12-07.csv).
EXPORT_HEADERS = [
    "WeekOfPlantStart",
    "WeekOfPlantEnd",
    "WeekOfPlant",
    "Counties",
    "DfgWaterId",
    "Lat",
    "Lon",
    "WaterName",
    "StockingWaterID",
    "FishType",
    "CountyName",
    "FishSize",
    "Program",
]

# How far inside each end of the asked-for range the rows must reach. CDFW
# plants somewhere in California every week (all 53 weeks of the 2026-12-07
# export had rows), and rows age off the old end a day at a time.
EXPORT_OLD_END_SLACK = dt.timedelta(days=21)
EXPORT_NEW_END_SLACK = dt.timedelta(days=14)


def _export_day(text: str) -> dt.date:
    """ "3/22/2026 12:00:00 AM" -> 2026-03-22."""
    return dt.datetime.strptime(text, "%m/%d/%Y %I:%M:%S %p").date()


def parse_export_csv(text: str) -> list[RawRow]:
    """Parse every row of the page's Export file. Like the table parser it
    returns every row or raises: never a partial list.

    ``StockingWaterID`` is the id the old table carried in its map link
    (``stockid=``), so history carries on under the same keys. ``DfgWaterId``
    is a different number and is not used.
    """
    try:
        records = list(csv.reader(io.StringIO(text, newline=""), strict=True))
    except csv.Error as exc:
        raise ParseError(f"the Export file is not readable CSV: {exc}") from exc
    if not records or records[0] != EXPORT_HEADERS:
        raise ParseError(
            f"Export headers changed: expected {EXPORT_HEADERS}, got "
            f"{records[0] if records else 'an empty file'}"
        )
    rows: list[RawRow] = []
    for number, record in enumerate(records[1:], start=2):
        if len(record) != len(EXPORT_HEADERS):
            raise ParseError(
                f"Export line {number} has {len(record)} fields, expected "
                f"{len(EXPORT_HEADERS)}"
            )
        cell = dict(zip(EXPORT_HEADERS, record, strict=True))
        try:
            week_start = _export_day(cell["WeekOfPlantStart"])
            week_end = _export_day(cell["WeekOfPlantEnd"])
            stock_id = int(cell["StockingWaterID"])
        except ValueError as exc:
            raise ParseError(f"Export line {number} did not parse: {exc}") from exc
        if week_end != week_start + dt.timedelta(days=6) or week_start.weekday() != 6:
            raise ParseError(
                f"Export line {number} is not a Sunday..Saturday week: "
                f"{week_start} - {week_end}"
            )
        name = WS_RE.sub(" ", cell["WaterName"]).strip()
        counties = tuple(c.strip() for c in cell["Counties"].split(",") if c.strip())
        species = WS_RE.sub(" ", cell["FishType"]).strip()
        if stock_id <= 0 or not name or not counties or not species:
            raise ParseError(
                f"Export line {number} has an empty or bad water, county or species"
            )
        rows.append(
            RawRow(
                week_start=week_start,
                week_end=week_end,
                cdfw_stock_id=stock_id,
                water_name=name,
                counties=counties,
                species=species,
            )
        )
    return rows


def rows_in_window(rows: list[RawRow], start: dt.date, end: dt.date) -> list[RawRow]:
    """Only the weeks inside the asked-for range, so an answer wider than
    that (the page's "All Plants" is five years) never enters history."""
    return [r for r in rows if start <= r.week_start <= end]


def assert_export_spans_window(
    rows: list[RawRow], window_start: dt.date, current_week: dt.date
) -> None:
    """Refuse an export that does not reach both ends of the range: a table
    of only recent or only old weeks is partial, and the merge would read the
    missing plants as removed."""
    oldest = min((r.week_start for r in rows), default=None)
    newest = max((r.week_start for r in rows), default=None)
    if (
        oldest is None
        or newest is None
        or oldest > window_start + EXPORT_OLD_END_SLACK
        or newest < current_week - EXPORT_NEW_END_SLACK
    ):
        raise ParseError(
            f"the Export file's weeks run from {oldest} to {newest}, short of the "
            f"range asked for ({window_start} to the week of {current_week}) -- "
            "refusing a partial table"
        )


@dataclasses.dataclass(frozen=True, slots=True)
class SelectOption:
    value: str
    label: str


def parse_select_options(html_doc: str, select_id: str) -> list[SelectOption]:
    """Parse a <select id="..."> element's <option>s (used for coverage: how
    many waters CDFW's own picker knows about, region and county lists).

    These are static reference catalogs (every CA county, every water CDFW
    tracks), not week-dependent data -- unlike a schedule week, there is no
    legitimate reason for one to come back with zero real options. A
    well-formed <select> with zero non-blank <option>s is therefore treated
    the same as a missing <select>: a signal the markup drifted (attribute
    quoting, added wrapper markup), not a real empty catalog. Silently
    passing an empty list through here would surface as a quietly-wrong
    published number (e.g. "waters_known": 0) rather than a refused run --
    only ``counties`` happens to be caught downstream today, by the schema's
    ``minItems: 58``; the water-picker and region-mapping selects have no
    such backstop.
    """
    sel_m = re.search(
        rf'(?s)<select[^>]*id="{re.escape(select_id)}"[^>]*>(.*?)</select>', html_doc
    )
    if not sel_m:
        raise ParseError(f'no <select id="{select_id}"> found in the page')
    opts = re.findall(
        r'<option[^>]*value="([^"]*)"[^>]*>\s*([^<]*?)\s*</option>', sel_m.group(1)
    )
    options = [SelectOption(value=v, label=html.unescape(lbl)) for v, lbl in opts if v]
    if not options:
        raise ParseError(
            f'<select id="{select_id}"> was found but has zero non-blank <option>s -- '
            "refusing to treat a reference catalog as empty; this is a parse/format "
            "problem, not a real empty list"
        )
    return options
