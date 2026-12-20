"""Kentucky: KDFWR's monthly trout stocking schedule (a forward schedule).

**Off, and not yet registered.** This module is built and tested on its own
(docs/adr/0082). It is not imported by ``cfpa.states``, so nothing in the
daily run, the publish workflow, the sitemap or the site changes. When it is
wired in, it joins only behind ``CFPA_ENABLE_KENTUCKY=1`` (``kentucky_enabled``),
the same way Oregon (0032), Pennsylvania, Virginia and Maryland (0055) and
South Dakota (0080) wait. It stays off until KDFWR says yes in writing: the
page carries only "All Rights Reserved", kentucky.gov's disclaimer grants
nothing, and under DECISIONS 0004 the license is ``unknown``.

The source is https://fw.ky.gov/Fish/Pages/Monthly-Trout-Stocking.aspx, read
on 2026-12-19 (robots.txt 200 ``text/plain``, which disallows only
``/FWNET/``). It is a hand-edited SharePoint page, not a table:

    December Trout Stocking 2026            (a heading, in <strong>)
    Tuesday, December 1st                   (a day, in <strong>)
      - Nolin Lake Tailwaters, Edmonson County - 2000
      - Floyd's Fork Creek, Jefferson County - 2000

On 2026-12-19 it held one month (December 2026), two days and four rows.
KDFWR keeps past months on a separate archive page that its HTML does not
carry, so only the monthly page is read.

What this reader does with it:

- A month heading ("<Month> Trout Stocking <Year>") sets the year. A day
  line names its weekday, month and day; the weekday must agree with the
  date, and the month must be the heading's month or the one after it.
  Anything else is a changed page and refused whole.
- A row is "<water>, <county> County - <number>". The number is KDFWR's
  count of trout for that stocking. A row in any other form is refused, and
  so is a row before the first day line.
- KDFWR gives no species, so each record is "Trout".
- A water is a name plus its county.
- KDFWR's "Public Notice" says stocking dates for streams on federal
  property and the Cumberland Tailwaters are not announced in advance. Those
  waters are simply absent from the page, which never means "not stocked";
  the disclaimer says so.

Copy rules (``COPY_RULES``): "scheduled", never "stocked on" or "planted";
a day, as KDFWR gives it; "trout", never a species KDFWR did not name.
"""

from __future__ import annotations

import dataclasses
import datetime as dt
import html
import os
import re
from collections.abc import Callable, Mapping
from html.parser import HTMLParser

import httpx

from .base import (
    FetchContext,
    FetchedBody,
    LicenseSource,
    ParsedFeed,
    ParsedRecord,
    Period,
    StateFormatError,
    StateSource,
    WaterMeta,
    check_robots_strict,
    combined_sha256,
    get_text,
    slugify,
)

PAGE_URL = "https://fw.ky.gov/Fish/Pages/Monthly-Trout-Stocking.aspx"
DATA_URL = PAGE_URL
ARCHIVE_URL = "https://fw.ky.gov/Fish/Pages/trout_archive.aspx"
TERMS_URL = "https://www.kentucky.gov/policies/Pages/disclaimer.aspx"
ENV_FLAG = "CFPA_ENABLE_KENTUCKY"
TIME_ZONE = "America/New_York"
SPECIES = "Trout"
# The schedule sits in this block; the page's navigation and footer are
# outside it.
SECTION_CLASS = "schedule-section"

_MONTHS = (
    "January",
    "February",
    "March",
    "April",
    "May",
    "June",
    "July",
    "August",
    "September",
    "October",
    "November",
    "December",
)
_WEEKDAYS = (
    "Monday",
    "Tuesday",
    "Wednesday",
    "Thursday",
    "Friday",
    "Saturday",
    "Sunday",
)
_HEADING = re.compile(r"^([A-Z][a-z]+) Trout Stocking (\d{4})$")
_DAY = re.compile(r"^([A-Z][a-z]+), ([A-Z][a-z]+) (\d{1,2})(?:st|nd|rd|th)?$")
_ROW = re.compile(
    r"^(?P<name>.+?), (?P<county>[A-Z][A-Za-z.' ]*?) County - (?P<n>\d[\d,]*)$"
)

COPY_RULES = (
    "Say 'scheduled', never 'stocked on' a date and never 'planted'.",
    "KDFWR gives a day; show the day, and say KDFWR may change it.",
    "Say 'trout': KDFWR's monthly schedule names no species.",
)

FORBIDDEN = re.compile(
    r"\b(only|first|best|top|unique|planted|stocked on|rainbow|brown|brook)\b",
    re.IGNORECASE,
)

LICENSE = LicenseSource(
    name="Kentucky.gov Disclaimer Statement; KDFWR page footer",
    url=PAGE_URL,
    terms_url=TERMS_URL,
    terms_read_on="2026-12-19",
    commercial_reuse="unknown",
    attribution_required=False,
    terms_quote=(
        'The KDFWR page footer says "Commonwealth of Kentucky All Rights '
        'Reserved". The Kentucky.gov Disclaimer Statement, which the footer '
        "links, is a no-endorsement and no-warranty notice: it says that "
        '"All critical information should be independently verified". '
        "Neither grants or denies reuse."
    ),
)


def kentucky_enabled(env: Mapping[str, str] | None = None) -> bool:
    """Kentucky is off unless ``CFPA_ENABLE_KENTUCKY`` is exactly ``1``. Unset,
    empty and ``0`` are off; any other value refuses the run rather than being
    guessed at (a typo must not silently turn a state on or leave it off)."""
    value = (os.environ if env is None else env).get(ENV_FLAG, "").strip()
    if value in ("", "0"):
        return False
    if value == "1":
        return True
    raise ValueError(f"{ENV_FLAG} must be 1 or 0 (or unset), not {value!r}")


def _clean(s: str) -> str:
    # The page is full of no-break spaces and zero-width spaces.
    s = html.unescape(s).replace("\u200b", "").replace("\ufeff", "")
    return re.sub(r"\s+", " ", s).strip()


class _Lines(HTMLParser):
    """The schedule block as a list of (kind, text): ``strong`` for a bold
    line (a month heading or a day) and ``li`` for a row."""

    def __init__(self) -> None:
        super().__init__()
        self.lines: list[tuple[str, str]] = []
        self.found = False
        self._depth = 0  # <div> depth inside the schedule block, 0 = outside
        self._kind: str | None = None
        self._buf: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag == "div":
            if self._depth:
                self._depth += 1
            elif SECTION_CLASS in (dict(attrs).get("class") or "").split():
                self._depth = 1
                self.found = True
            return
        if not self._depth:
            return
        if tag in ("strong", "li") and self._kind is None:
            self._kind = tag
            self._buf = []

    def handle_endtag(self, tag: str) -> None:
        if tag == "div" and self._depth:
            self._depth -= 1
            return
        if self._depth and tag == self._kind:
            text = _clean("".join(self._buf))
            if text:
                self.lines.append((tag, text))
            self._kind = None

    def handle_data(self, data: str) -> None:
        if self._kind is not None:
            self._buf.append(data)


@dataclasses.dataclass(frozen=True)
class Row:
    day: dt.date
    name: str
    county: str
    count: int


def _month(name: str, what: str) -> int:
    if name not in _MONTHS:
        raise StateFormatError(f"KDFWR {what} month {name!r} is not a month")
    return _MONTHS.index(name) + 1


def _day(text: str, year: int, month: int) -> dt.date:
    m = _DAY.match(text)
    if not m:
        raise StateFormatError(f"KDFWR line {text!r} is neither a month nor a day")
    weekday, month_name, day_text = m.groups()
    if weekday not in _WEEKDAYS:
        raise StateFormatError(f"KDFWR day {text!r} does not start with a weekday")
    day_month = _month(month_name, "day")
    # A heading's month, or the first days of the month after it (December's
    # page may run into January of the next year).
    if day_month == month:
        day_year = year
    elif day_month == month % 12 + 1:
        day_year = year + (month == 12)
    else:
        raise StateFormatError(
            f"KDFWR day {text!r} is outside its heading's month ({_MONTHS[month - 1]})"
        )
    try:
        day = dt.date(day_year, day_month, int(day_text))
    except ValueError as exc:
        raise StateFormatError(f"KDFWR day {text!r}: {exc}") from exc
    if _WEEKDAYS[day.weekday()] != weekday:
        raise StateFormatError(
            f"KDFWR day {text!r} says {weekday}, but {day.isoformat()} is a "
            f"{_WEEKDAYS[day.weekday()]}"
        )
    return day


def _row(text: str, day: dt.date) -> Row:
    m = _ROW.match(text)
    if not m:
        raise StateFormatError(
            f"KDFWR row {text!r} is not '<water>, <county> County - <number>'"
        )
    count = int(m.group("n").replace(",", ""))
    if count <= 0:
        raise StateFormatError(f"KDFWR row {text!r} has no trout")
    return Row(day, m.group("name").strip(), m.group("county").strip(), count)


def parse_body(text: str) -> list[Row]:
    p = _Lines()
    p.feed(text)
    if not p.found:
        raise StateFormatError("KDFWR's page has no schedule block")
    year: int | None = None
    month: int | None = None
    day: dt.date | None = None
    out: list[Row] = []
    for kind, line in p.lines:
        if kind == "strong":
            if heading := _HEADING.match(line):
                month = _month(heading.group(1), "heading")
                year = int(heading.group(2))
                day = None
            elif year is None or month is None:
                raise StateFormatError(f"KDFWR line {line!r} comes before any month")
            else:
                day = _day(line, year, month)
        else:
            if day is None:
                raise StateFormatError(f"KDFWR row {line!r} comes before any day")
            out.append(_row(line, day))
    if year is None:
        raise StateFormatError("KDFWR's page has no month heading")
    return out


def water_id(name: str, county: str) -> str:
    return "ky-" + slugify(name, county)


def parse(bodies: list[FetchedBody]) -> ParsedFeed:
    if len(bodies) != 1:
        raise StateFormatError(f"expected one KDFWR page, got {len(bodies)}")
    waters: dict[str, WaterMeta] = {}
    counts: dict[tuple[str, str, str, str], int] = {}
    records: dict[tuple[str, str, str, str], ParsedRecord] = {}
    for row in parse_body(bodies[0].text):
        wid = water_id(row.name, row.county)
        waters[wid] = WaterMeta(
            id=wid,
            slug=slugify(row.name, row.county, "county"),
            name=row.name,
            counties=(row.county,),
            source_url=PAGE_URL,
        )
        rec = ParsedRecord(wid, Period.day(row.day), SPECIES)
        # The same water twice on one day is one stocking of both counts.
        counts[rec.key()] = counts.get(rec.key(), 0) + row.count
        records[rec.key()] = dataclasses.replace(rec, count=counts[rec.key()])
    first = bodies[0]
    return ParsedFeed(
        waters=waters,
        records=sorted(records.values(), key=lambda r: r.key()),
        fetched_at=first.fetched_at,
        content_sha256=combined_sha256(bodies),
        last_modified=first.last_modified,
        etag=first.etag,
    )


def fetch(
    client: httpx.Client,
    user_agent: str,
    sleep: Callable[[float], None],
    context: FetchContext | None = None,
) -> list[FetchedBody]:
    # One page (about 52 KB on 2026-12-19) holding the month KDFWR lists.
    check_robots_strict(client, DATA_URL, user_agent)
    return [get_text(client, DATA_URL, user_agent, accept="text/html")]


SOURCE = StateSource(
    code="KY",
    name="Kentucky",
    time_zone=TIME_ZONE,
    agency_name="Kentucky Department of Fish and Wildlife Resources",
    agency_short_name="KDFWR",
    agency_url="https://fw.ky.gov/",
    source_name="KDFWR monthly trout stocking schedule",
    source_url=PAGE_URL,
    data_urls=(DATA_URL,),
    semantics="schedule",
    date_precisions=("day",),
    attribution_text=(
        "Data: Kentucky Department of Fish and Wildlife Resources (KDFWR), "
        f"monthly trout stocking schedule ({PAGE_URL})."
    ),
    attribution_url=PAGE_URL,
    disclaimer=(
        "Trout Truck is independent and is not endorsed by KDFWR or the "
        "Commonwealth of Kentucky. These are KDFWR's scheduled dates, not "
        "confirmed stockings, and KDFWR may change them. KDFWR does not "
        "announce stocking dates in advance for streams on federal property "
        "or for the Cumberland Tailwaters, so a water missing here may still "
        "be stocked. KDFWR's monthly schedule names no species."
    ),
    license_summary=(
        "KDFWR's page carries an all-rights-reserved line and no reuse terms, "
        "and Kentucky.gov's disclaimer is a no-warranty notice. Whether reuse "
        "is allowed is unknown."
    ),
    license_sources=(LICENSE,),
    regions=(),
    recency_note=None,
    min_rows=1,
    publish_since=None,
    fetch=fetch,
    parse=parse,
)

__all__ = [
    "DATA_URL",
    "ENV_FLAG",
    "PAGE_URL",
    "SOURCE",
    "kentucky_enabled",
    "parse",
    "parse_body",
]
