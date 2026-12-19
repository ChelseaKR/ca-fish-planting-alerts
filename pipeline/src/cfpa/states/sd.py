"""South Dakota: Game, Fish and Parks' annual fish stocking report, a report
of stockings done. Built and tested, but OFF unless ``CFPA_ENABLE_SOUTH_DAKOTA``
is ``1`` (docs/adr/0080), the same way Oregon waits (0032).

Terms: the State's website terms (https://gfp.sd.gov/disclaimer/, read
2026-12-19) let anyone "view, copy or distribute information found on the
State's website for personal or informational use". The owner accepted them
on 2026-12-19 for the free website only, not for any app (docs/adr/0080). The
flag stays off until one read from a GitHub-hosted runner has worked.

Source. GFP's Fishery Reports page, https://apps.sd.gov/GF56FisheriesReports/,
lists every report it serves in one script array (``var reports = [...]``).
The "Stocking Report by Year" entry for a year is a PDF, "<year> ANNUAL FISH
STOCKING REPORT", one row per stocking: County, Waterbody, Species, Date,
Number Stocked (with "*Y" when a federal hatchery supplied the fish), Size,
Fish per Pound, Purpose. The 2026 report read on 2026-12-19 was "Report
Created: 12/6/2026", 20 pages, 640 rows, 233 of them rainbow trout. There is no
CSV, API or open-data copy. apps.sd.gov answers robots.txt with 404, which is
"no rules" (DECISIONS 0025). The PDF carries no ETag or Last-Modified, so each
run is two plain GETs (the list, then the report) per year read, five seconds
apart.

How it is read. ``fetch`` turns the PDF into CSV text (``pdf_to_csv``) by the
position of each piece of text: the column bounds come from the page's own
header row, and a line with no date continues the name above it, as the
report wraps long water names. Anything else refuses the whole report
(``StateFormatError``): a missing header, a date or count that does not look
like one, or a line that is neither a row nor a continuation. ``parse`` then
reads that CSV, so the tests can pin both halves separately.

What is kept:

- **Trout only** (every species whose name contains "trout"), as Michigan.
- **The county section only.** The report ends with the Missouri River
  reservoirs, laid out by reservoir and access area, where one reservoir's
  name wraps across several stockings' rows. Its rows are kept in the CSV but
  not read; ``parse`` names how many trout rows it left out.
- **This year and last year**, but never a year before 2026: the 2025 report
  has a different layout (``FIRST_LAYOUT_YEAR``), and history keeps what was
  read before.

Records are "stocked on <day>", never "this week" (a report, 0016: no removal
is ever inferred).
"""

from __future__ import annotations

import collections
import csv
import dataclasses
import datetime as dt
import io
import itertools
import json
import re
from collections.abc import Callable, Iterable, Mapping
from zoneinfo import ZoneInfo

import httpx

from .base import (
    FetchContext,
    FetchedBody,
    LicenseSource,
    ParsedFeed,
    ParsedRecord,
    Period,
    StateFetchError,
    StateFormatError,
    StateSource,
    WaterMeta,
    check_robots_strict,
    combined_sha256,
    get_text,
    polite_delay,
    slugify,
)

ENV_FLAG = "CFPA_ENABLE_SOUTH_DAKOTA"
TIME_ZONE = "America/Chicago"
INDEX_URL = "https://apps.sd.gov/GF56FisheriesReports/"
PDF_URL = "https://apps.sd.gov/GF56FisheriesReports/ExportPDF.ashx?ReportID={id}"
TERMS_URL = "https://gfp.sd.gov/disclaimer/"
REPORT_TYPE = "Stocking Report by Year"
# The first year whose report has the layout ``pdf_to_csv`` reads.
FIRST_LAYOUT_YEAR = 2026
# A report bigger than this is not a stocking report.
MAX_PDF_BYTES = 20 * 1024 * 1024

# The county section's header, left to right, and the CSV column each feeds.
COUNTY_HEADER = (
    ("County", "county"),
    ("Waterbody", "water"),
    ("Species", "species"),
    ("Date", "date"),
    ("Stocked", "number"),
    ("Size", "size"),
    ("Pound", "per_pound"),
    ("Purpose", "purpose"),
)
# The Missouri River section's header has these instead of "County".
RIVER_HEADER_WORDS = ("Waterbody", "Access Area")
FEDERAL_MARK = "*Y"
# A line with no date may only carry these: the wrapped rest of a name.
CONTINUES = frozenset({"county", "water", "species"})

CSV_COLUMNS = (
    "section",
    "county",
    "water",
    "species",
    "date",
    "number",
    "federal",
    "size",
    "per_pound",
    "purpose",
)

_DATE = re.compile(r"\d{1,2}/\d{1,2}/\d{4}")
_NUMBER = re.compile(r"\d{1,3}(,\d{3})*")
# A curly apostrophe (U+2019) the report sets apart from its letters.
CURLY_APOSTROPHE = "\u2019"
_APOSTROPHE = re.compile(r"\s*\u2019\s*(?=s\b)")
_REPORTS = re.compile(r"var reports = (\[.*?\]);", re.DOTALL)

LICENSE = LicenseSource(
    name="State of South Dakota website disclaimer (GFP footer link)",
    url=INDEX_URL,
    terms_url=TERMS_URL,
    terms_read_on="2026-12-19",
    commercial_reuse="unknown",
    attribution_required=False,
    terms_quote=(
        "\"Anyone may view, copy or distribute information found on the State's "
        "website for personal or informational use without owing an obligation "
        "to the State. The State makes no warranty that the materials contained "
        "within this information are free from copyright claims or other "
        'restrictions or limitations on free use or display." ... "Neither the '
        "State, its employees, nor its agents shall be liable for any damages a "
        "user incurs because of viewing, distributing, or copying materials "
        'made available to the public."'
    ),
)


@dataclasses.dataclass(frozen=True, slots=True)
class Fragment:
    """One piece of text on a PDF page, at its left edge and baseline."""

    x: float
    y: float
    text: str


# ---- the list of reports


def report_ids(index_html: str, today: dt.date) -> list[tuple[int, int]]:
    """(year, report id) for this year and last year, oldest first, from the
    Fishery Reports page's own list. A year before ``FIRST_LAYOUT_YEAR`` is
    never read; a year GFP has not posted yet is left out."""
    found = _REPORTS.search(index_html)
    if found is None:
        raise StateFormatError("the Fishery Reports page has no list of reports")
    try:
        reports = json.loads(found.group(1))
    except ValueError as exc:
        raise StateFormatError("the Fishery Reports list is not JSON") from exc
    by_year: dict[int, int] = {}
    for r in reports:
        if not isinstance(r, dict) or r.get("ReportType") != REPORT_TYPE:
            continue
        year, rid = r.get("Year"), r.get("ID")
        if isinstance(year, int) and isinstance(rid, int):
            by_year[year] = max(rid, by_year.get(year, rid))
    wanted = [y for y in (today.year - 1, today.year) if y >= FIRST_LAYOUT_YEAR]
    picked = [(y, by_year[y]) for y in wanted if y in by_year]
    if not picked:
        raise StateFormatError(
            f"the Fishery Reports list has no {REPORT_TYPE!r} for {wanted}"
        )
    return picked


# ---- the PDF, as positioned text


def page_fragments(data: bytes) -> list[list[Fragment]]:
    """Every page's text pieces, with their positions on the page."""
    from pypdf import PdfReader
    from pypdf.errors import PyPdfError

    try:
        reader = PdfReader(io.BytesIO(data))
        pages: list[list[Fragment]] = []
        for page in reader.pages:
            found: list[Fragment] = []

            def visit(
                text: str,
                cm: list[float],
                tm: list[float],
                _font: object,
                _size: object,
                found: list[Fragment] = found,
            ) -> None:
                if text.strip():
                    x = tm[4] * cm[0] + tm[5] * cm[2] + cm[4]
                    y = tm[4] * cm[1] + tm[5] * cm[3] + cm[5]
                    found.append(Fragment(x, y, _tidy(text)))

            page.extract_text(visitor_text=visit)
            pages.append(found)
    except (PyPdfError, ValueError) as exc:
        raise StateFormatError(
            f"the stocking report is not a readable PDF: {exc}"
        ) from exc
    return pages


def _tidy(text: str) -> str:
    """One piece of text with its spaces collapsed. The report sets a curly
    apostrophe apart ("Hunter \u2019 s Quarry"), so it is joined back."""
    return _APOSTROPHE.sub(CURLY_APOSTROPHE, " ".join(text.split()))


def _lines(fragments: Iterable[Fragment]) -> list[tuple[float, list[Fragment]]]:
    """Fragments grouped by baseline (to the nearest point), top line first."""
    by_y: dict[int, list[Fragment]] = collections.defaultdict(list)
    for f in fragments:
        by_y[round(f.y)].append(f)
    return [
        (float(y), sorted(by_y[y], key=lambda f: f.x))
        for y in sorted(by_y, reverse=True)
    ]


def _bounds(header: list[Fragment]) -> list[tuple[str, float]]:
    """(column, left bound) from a county header line: each bound is halfway
    between two header words, so a centered cell lands in its own column."""
    xs: dict[str, float] = {}
    for word, column in COUNTY_HEADER:
        hits = [f.x for f in header if f.text == word]
        if len(hits) != 1:
            raise StateFormatError(f"the report's header has no single {word!r}")
        xs[column] = hits[0]
    columns = [c for _, c in COUNTY_HEADER]
    if [xs[c] for c in columns] != sorted(xs[c] for c in columns):
        raise StateFormatError("the report's header columns are out of order")
    bounds = [(columns[0], float("-inf"))]
    for left, right in itertools.pairwise(columns):
        bounds.append((right, (xs[left] + xs[right]) / 2))
    return bounds


def _column(bounds: list[tuple[str, float]], x: float) -> str:
    name = bounds[0][0]
    for column, left in bounds:
        if x >= left:
            name = column
    return name


def _is_county_header(texts: set[str]) -> bool:
    return all(word in texts for word, _ in COUNTY_HEADER)


def _is_river_header(texts: set[str]) -> bool:
    return all(word in texts for word in RIVER_HEADER_WORDS) and "County" not in texts


def _cells(
    bounds: list[tuple[str, float]], line: list[Fragment]
) -> tuple[dict[str, str], bool]:
    """A line's text by column, and whether it carried the federal mark."""
    cells: dict[str, list[str]] = collections.defaultdict(list)
    federal = False
    for f in line:
        text = f.text
        if text == FEDERAL_MARK or text.endswith(" " + FEDERAL_MARK):
            federal = True
            text = text.removesuffix(FEDERAL_MARK).strip()
            if not text:
                continue
        cells[_column(bounds, f.x)].append(text)
    return {k: _tidy(" ".join(v)) for k, v in cells.items()}, federal


class _Reader:
    """Walks the pages' lines in order, carrying the county and the open row
    from one line (and one page) to the next."""

    def __init__(self) -> None:
        self.rows: list[dict[str, str]] = []
        self.section = ""
        self.county = ""
        self.bounds: list[tuple[str, float]] = []
        self.open: dict[str, str] | None = None

    def header(self, texts: set[str], line: list[Fragment]) -> bool:
        if _is_county_header(texts):
            self.section, self.bounds = "county", _bounds(line)
            return True
        if _is_river_header(texts):
            # Rows from here on are kept raw, not read (see the module doc).
            self.section, self.open = "missouri-river", None
            return True
        return False

    def line(self, line: list[Fragment]) -> None:
        if self.section == "missouri-river":
            self._river(line)
            return
        if self.section != "county":
            raise StateFormatError("a stocking row comes before the report's header")
        cells, federal = _cells(self.bounds, line)
        if "date" in cells:
            self._row(cells, federal)
        elif set(cells) == {"number"} or cells.get("county") == "Grand Total":
            # A section's "Grand Total" line; its label and its number can sit
            # on baselines a point apart. Nothing continues past it.
            self.open = None
        elif self.open is not None and set(cells) <= CONTINUES:
            for column, text in cells.items():
                self.open[column] = f"{self.open[column]} {text}".strip()
            if "county" in cells:
                self.county = self.open["county"]
        else:
            raise StateFormatError(
                f"a report line is neither a row nor a name: {cells}"
            )

    def _row(self, cells: Mapping[str, str], federal: bool) -> None:
        self.county = cells.get("county", "") or self.county
        row = {c: cells.get(c, "") for c in CSV_COLUMNS}
        row.update(section="county", county=self.county, federal="Y" if federal else "")
        if not (row["county"] and row["water"] and row["species"]):
            raise StateFormatError(
                f"a report row is missing its county, water or species: {row}"
            )
        if not _DATE.fullmatch(row["date"]) or not _NUMBER.fullmatch(row["number"]):
            raise StateFormatError(f"a report row's date or count is unreadable: {row}")
        self.rows.append(row)
        self.open = row

    def _river(self, line: list[Fragment]) -> None:
        texts = [f.text.removesuffix(FEDERAL_MARK).strip() for f in line]
        day = next((t for t in texts if _DATE.fullmatch(t)), None)
        if day is None:
            return
        species = " ".join(
            t for t in texts if "trout" in t.lower() or "salmon" in t.lower()
        )
        row = dict.fromkeys(CSV_COLUMNS, "")
        row.update(section="missouri-river", species=species, date=day)
        self.rows.append(row)


def rows_from_pages(pages: list[list[Fragment]], year: int) -> list[dict[str, str]]:
    """The report's rows, from its pages' positioned text. Refuses a report
    for another year, a page with no footer, and any line it cannot place."""
    if not pages:
        raise StateFormatError("the stocking report has no pages")
    title = f"{year} ANNUAL FISH STOCKING REPORT"
    if not any(f.text == title for f in pages[0]):
        raise StateFormatError(
            f"the stocking report's first page is not titled {title!r}"
        )
    reader = _Reader()
    for page in pages:
        footer = [f.y for f in page if f.text.startswith("Report Created")]
        if len(footer) != 1:
            raise StateFormatError(
                "a report page has no single 'Report Created' footer"
            )
        in_table = False
        for _y, line in _lines(f for f in page if f.y > footer[0] + 5):
            texts = {f.text for f in line}
            if reader.header(texts, line):
                in_table = True
                continue
            if in_table:
                reader.line(line)
    if not reader.rows:
        raise StateFormatError("the stocking report has no rows")
    return reader.rows


def pdf_to_csv(data: bytes, year: int) -> str:
    """The report as CSV text, one row per stocking (``CSV_COLUMNS``)."""
    out = io.StringIO()
    writer = csv.DictWriter(out, fieldnames=CSV_COLUMNS, lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows_from_pages(page_fragments(data), year))
    return out.getvalue()


# ---- parse


def water_id(county: str, water: str) -> str:
    return "sd-" + slugify(county, water)


def _day(text: str) -> dt.date:
    try:
        return dt.datetime.strptime(text.strip(), "%m/%d/%Y").date()
    except ValueError as exc:
        raise StateFormatError(f"a report date is not M/D/YYYY: {text!r}") from exc


def _rows(bodies: list[FetchedBody]) -> Iterable[dict[str, str]]:
    if not bodies:
        raise StateFormatError("no South Dakota report was read")
    for body in bodies:
        reader = csv.DictReader(io.StringIO(body.text))
        if tuple(reader.fieldnames or ()) != CSV_COLUMNS:
            raise StateFormatError(
                f"the South Dakota CSV has columns {reader.fieldnames}"
            )
        for row in reader:
            if None in row or None in row.values():
                raise StateFormatError(f"a South Dakota CSV row is ragged: {row}")
            yield row


def parse(bodies: list[FetchedBody]) -> ParsedFeed:
    waters: dict[str, WaterMeta] = {}
    records: dict[tuple[str, str, str, str], ParsedRecord] = {}
    river_trout = 0
    for row in _rows(bodies):
        species = " ".join(row["species"].split())
        if "trout" not in species.lower():
            continue
        if row["section"] != "county":
            river_trout += 1
            continue
        county, water = row["county"].strip(), " ".join(row["water"].split())
        wid = water_id(county, water)
        waters[wid] = WaterMeta(
            id=wid,
            slug=slugify(water, county, "county"),
            name=water,
            counties=(county,),
            source_url=INDEX_URL,
        )
        rec = ParsedRecord(
            water_id=wid,
            period=Period.day(_day(row["date"])),
            species=species,
            count=int(row["number"].replace(",", "")),
        )
        prior = records.get(rec.key())
        if prior is not None:
            # Two lots of one species on one day at one water: one stocking.
            rec = dataclasses.replace(rec, count=(prior.count or 0) + (rec.count or 0))
        records[rec.key()] = rec
    notes = (
        (
            f"{river_trout} trout {'row' if river_trout == 1 else 'rows'} in the "
            "Missouri River reservoir section not read (its layout spans rows)",
        )
        if river_trout
        else ()
    )
    return ParsedFeed(
        waters=waters,
        records=sorted(records.values(), key=lambda r: r.key()),
        fetched_at=bodies[0].fetched_at,
        content_sha256=combined_sha256(bodies),
        last_modified=None,
        skipped_notes=notes,
    )


# ---- fetch


def get_pdf(client: httpx.Client, url: str, user_agent: str) -> bytes:
    """One honest GET of a report PDF: no redirects, a PDF or nothing."""
    try:
        resp = client.get(
            url,
            headers={"User-Agent": user_agent, "Accept": "application/pdf"},
            timeout=120,
            follow_redirects=False,
        )
        resp.raise_for_status()
    except httpx.HTTPError as exc:
        raise StateFetchError(f"fetch of {url} failed: {exc}") from exc
    kind = resp.headers.get("content-type", "")
    if not kind.lower().startswith("application/pdf"):
        raise StateFetchError(f"{url} answered {kind or 'untyped'}, not a PDF")
    if len(resp.content) > MAX_PDF_BYTES:
        raise StateFetchError(
            f"{url} is {len(resp.content)} bytes, too big for a report"
        )
    return resp.content


def fetch(
    client: httpx.Client,
    user_agent: str,
    sleep: Callable[[float], None],
    context: FetchContext | None = None,
    *,
    today: dt.date | None = None,
) -> list[FetchedBody]:
    """robots.txt, the list of reports, then each year's report, politely."""
    delay = polite_delay(check_robots_strict(client, INDEX_URL, user_agent))
    index = get_text(client, INDEX_URL, user_agent, accept="text/html")
    day = today or dt.datetime.now(ZoneInfo(TIME_ZONE)).date()
    bodies: list[FetchedBody] = []
    for year, rid in report_ids(index.text, day):
        sleep(delay)
        url = PDF_URL.format(id=rid)
        text = pdf_to_csv(get_pdf(client, url, user_agent), year)
        bodies.append(
            FetchedBody(
                url=url,
                text=text,
                fetched_at=dt.datetime.now(dt.UTC),
                last_modified=None,
            )
        )
    return bodies


SOURCE = StateSource(
    code="SD",
    name="South Dakota",
    time_zone=TIME_ZONE,
    agency_name="South Dakota Game, Fish and Parks",
    agency_short_name="SD GFP",
    agency_url="https://gfp.sd.gov/",
    source_name="South Dakota GFP annual fish stocking report",
    source_url=INDEX_URL,
    data_urls=(INDEX_URL,),
    semantics="report",
    date_precisions=("day",),
    attribution_text=(
        "Data: South Dakota Game, Fish and Parks, annual fish stocking report "
        f"({INDEX_URL})."
    ),
    attribution_url=INDEX_URL,
    disclaimer=(
        "Trout Truck is independent and is not affiliated with or endorsed by "
        "South Dakota Game, Fish and Parks or the State of South Dakota. The "
        "State makes no warranty about this information. Trout stockings from "
        "the report's county section only; its Missouri River reservoir "
        "section is not shown."
    ),
    # Shown on the pages once South Dakota is on, so it says only what the
    # terms say; the owner's website-only acceptance is in docs/adr/0080.
    license_summary=(
        "The State of South Dakota's website terms let anyone view, copy or "
        "distribute its information for personal or informational use."
    ),
    license_sources=(LICENSE,),
    regions=(),
    recency_note=(
        "SD GFP rebuilds this report from time to time, so the newest stockings "
        "may not be listed yet."
    ),
    # 233 trout stockings in the 2026 report; fewer than this looks like a cut
    # or reshaped report, not a quiet year. From 2027 last year is read too.
    min_rows=150,
    publish_since=None,
    # The owner accepted GFP's terms for the website only (docs/adr/0080), so
    # South Dakota is left out of the snapshot the apps read.
    in_apps=False,
    fetch=fetch,
    parse=parse,
)
