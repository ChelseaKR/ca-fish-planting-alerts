"""Fetch the CDFW Fish Planting Schedule page and its Export file.

Two requests per scheduled run (see
``docs/LICENSES-AND-ATTRIBUTION.md`` for the declared crawl budget): the
public page, which states the current week and holds the water and county
pickers, and the file its own "Export" button returns, which holds the rows
(ADR 0077; since the week of 2026-12-06 the page's table is empty
until its script fills it). The request token on the page is never sent. This
module is deliberately paranoid about staleness: the research behind this
product ("the 2026-09-13 research notes", idea 1, biggest risk) hit a *stale
2025 cache* on the very first fetch. A stale or failed fetch must never be
treated as "no plants this week" -- it must abort the whole run before any
snapshot is written.
"""

from __future__ import annotations

import dataclasses
import datetime as dt
import enum
import hashlib
import re
import urllib.robotparser

import httpx

SCHEDULE_URL = "https://nrm.dfg.ca.gov/FishPlants/PublicPlantSearch"
ROBOTS_URL = "https://nrm.dfg.ca.gov/robots.txt"
# The action of the page's own search form, a GET form whose "Export" button
# answers with a CSV file (ADR 0077).
EXPORT_URL = "https://nrm.dfg.ca.gov/fishplants/publicplantsearch"
USER_AGENT_TEMPLATE = (
    "ca-fish-planting-alerts/{version} "
    "(+https://github.com/ChelseaKR/ca-fish-planting-alerts)"
)

# The page states its own current week via the Time Period radio widget, e.g.:
#   text="Current-Future Plants (9/13/2026 - 9/27/2026)"
# The start of that range is the SUNDAY that begins CDFW's current week as
# the page computed it when rendered -- NOT the day it was rendered. The
# original code read it as "today", which only ever held on a Sunday: every
# scheduled publish run from 2026-09-15 to 2026-09-17 was refused as "2, 3,
# 4 day(s) stale" while the page was in fact live. The evidence that it is a
# week start, all real CDFW responses:
#   - tests/fixtures/schedule-empty-week-2026-09-14.html, fetched Monday
#     2026-09-14, states 9/13/2026;
#   - publish.yml's scheduled runs on Tue 09-15, Wed 09-16 and Thu 09-17
#     each logged "schedule page says today is 2026-09-13";
#   - a one-off diagnostic fetch on Thu 2026-09-17 (03:10 UTC 09-18,
#     `Cache-Control: private`, so not an intermediary cache) also stated
#     9/13/2026 while listing 29 plants (weeks of 9/13 and 9/20) that the
#     2026-09-13 fetch did not have -- a live page, not a stale copy;
#   - the stale-cache reproduction states 9/14/2025, also a Sunday.
# This is a content-derived signal, independent of (and a check on top of)
# HTTP cache headers -- a cached response still carries this text, so a
# stale cache is still caught; see ``assert_fresh``.
# Since the week of 2026-12-06 the option reads "Current Plants (12/06/26 -
# 12/20/26)": a new name and two-digit years. Both spellings are accepted.
_DATE = r"\d{1,2}/\d{1,2}/(?:\d{4}|\d{2})"
_TIME_PERIOD_RE = re.compile(
    rf'text="Current(?:-Future)? Plants \(({_DATE}) - ({_DATE})\)"'
)

# The "All Plants (<start> - <end>)" radio option states the page's full
# rolling window -- used to tell whether an existing "listed" history record
# was inside the window CDFW could have shown this run (and so its absence
# means CDFW removed it) or outside it (ages off naturally, not a removal).
_ALL_PLANTS_RE = re.compile(rf'text="All Plants \(({_DATE}) - ({_DATE})\)"')

# The page's Time Period control has three radio options: "All Plants",
# "Current-Future Plants" and "Past Plants". They are three different queries
# with three different tables, and only the first covers the whole window the
# page states. ``history.merge_observations`` infers "CDFW dropped this plant"
# from a plant's absence inside the stated window, which is only sound when the
# table is the whole window. So the pipeline reads which option the response
# is showing and refuses one that is not the full window (DECISIONS 0016).
#
# What real responses look like, all captured from nrm.dfg.ca.gov:
#   - a plain GET (the daily run) has NO radio checked and carries the whole
#     year (2,039 rows on 2026-09-13; the 2026-09-17 capture is likewise
#     unchecked);
#   - the 2026-09-14 capture was a probe that asked for Params.PlantTimeFrame=2
#     with a water that matched nothing: "Current-Future Plants" is checked
#     and the table has zero rows (see DECISIONS 0008).
_TIME_FRAME_INPUT_NAME = "Params.PlantTimeFrame"
_INPUT_TAG_RE = re.compile(r"<input\b[^>]*>", re.IGNORECASE)
_ATTRIBUTE_RE = re.compile(
    r"""([^\s=/>"']+)(?:\s*=\s*(?:"([^"]*)"|'([^']*)'|([^\s"'>]+)))?"""
)
_VIEW_LABEL_PREFIXES: tuple[tuple[str, str], ...] = (
    ("All Plants", "all"),
    ("Current-Future Plants", "current-future"),
    ("Current Plants", "current-future"),
    ("Past Plants", "past"),
)


class TimePeriodView(enum.StrEnum):
    """Which Time Period option a fetched page is showing."""

    # "All Plants" is checked: the whole stated window.
    ALL = "all"
    # No option checked: what a plain GET returns today, and it carries the
    # whole window. Treated as ALL, on the evidence of the 2026-09-13 and
    # 2026-09-17 captures; a test pins it against those fixtures.
    NONE_CHECKED = "none-checked"
    CURRENT_FUTURE = "current-future"
    PAST = "past"
    # A checked option whose label is none of the three above, or more than
    # one option checked. Not a view this code has seen, so not trusted.
    UNRECOGNIZED = "unrecognized"
    AMBIGUOUS = "ambiguous"

    @property
    def covers_full_window(self) -> bool:
        return self in (TimePeriodView.ALL, TimePeriodView.NONE_CHECKED)


# Allow a little slack at the week boundary: CDFW's server may compute its
# date a few hours off from ours around midnight, and a scheduled run may lag
# its trigger time. So the page's week is accepted if it is the week
# containing the run date, or the day before it, or the day after it. In
# practice: any day of the week accepts that week's Sunday; a Sunday run
# also accepts the previous week (CDFW not yet rolled over), and a Saturday
# run also accepts the next week (CDFW already rolled over). Anything else
# is a cache, not "yesterday's data center".
MAX_STALENESS_DAYS = 1


def week_start_containing(day: dt.date) -> dt.date:
    """The Sunday that begins the CDFW week (Sunday..Saturday) containing ``day``."""
    # date.weekday(): Monday=0 .. Sunday=6, so Sunday -> 0 days back.
    return day - dt.timedelta(days=(day.weekday() + 1) % 7)


def acceptable_week_starts(run_today: dt.date) -> set[dt.date]:
    """Every current-week start the freshness check accepts for ``run_today``."""
    return {
        week_start_containing(run_today + dt.timedelta(days=offset))
        for offset in range(-MAX_STALENESS_DAYS, MAX_STALENESS_DAYS + 1)
    }


class FetchError(RuntimeError):
    """The page could not be retrieved at all. Never treat as 'no plants'."""


class StalePageError(RuntimeError):
    """The page was retrieved but its own stated week is too old to trust."""

    def __init__(self, page_today: dt.date, run_today: dt.date):
        # ``page_today`` keeps its historical name (it is ``stated_today`` in
        # the snapshot contract); it is the page's current-week start.
        self.page_today = page_today
        self.run_today = run_today
        run_week = week_start_containing(run_today)
        weeks_off = (run_week - page_today).days / 7
        super().__init__(
            f"schedule page says its current week starts {page_today.isoformat()}, "
            f"but the run date {run_today.isoformat()} is in the week starting "
            f"{run_week.isoformat()} ({weeks_off:+g} week(s) off, allowed: the week "
            f"of the run date +/- {MAX_STALENESS_DAYS} day) -- refusing to use this page"
        )


class PageFormatError(ValueError):
    """The page's own date markers are missing or no longer mean what they did.

    A ValueError subclass so callers that already expected ValueError from
    the extractors keep working; ``cli`` reports it as a refused run.
    """


class WrongViewError(RuntimeError):
    """The page is showing a Time Period view that is not the full window.

    A table from the "Current-Future Plants" or "Past Plants" view does not
    list every plant in the window the page states, so a plant missing from it
    says nothing about whether CDFW dropped it. Refused before anything is
    parsed or merged, so history and the last published snapshot stay as they
    were.
    """

    def __init__(self, view: TimePeriodView, checked_labels: tuple[str, ...]):
        self.view = view
        self.checked_labels = checked_labels
        shown = ", ".join(repr(label) for label in checked_labels) or "none"
        if view is TimePeriodView.CURRENT_FUTURE or view is TimePeriodView.PAST:
            cause = (
                f"the schedule page is showing its {shown} Time Period view, "
                "not the full 'All Plants' window"
            )
        elif view is TimePeriodView.AMBIGUOUS:
            cause = (
                "the schedule page has more than one Time Period option "
                f"checked ({shown}), so which table it holds is unknown"
            )
        else:
            cause = (
                f"the schedule page has a Time Period option checked ({shown}) "
                "that this pipeline does not recognize, so which table it holds "
                "is unknown"
            )
        super().__init__(
            f"{cause}. A plant missing from a partial table is not evidence "
            "that CDFW dropped it, so no removals can be worked out from this "
            "page -- refusing to use it. History and the last published "
            "snapshot are unchanged. The daily run asks for the default view, "
            "which has no option checked; if this keeps happening, CDFW may "
            "have changed what the page shows by default"
        )


class RobotsDisallowedError(RuntimeError):
    """robots.txt disallows the schedule path for our user agent."""


@dataclasses.dataclass(frozen=True, slots=True)
class FetchedPage:
    html: str
    fetched_at: dt.datetime  # UTC
    stated_today: dt.date
    stated_period_start: dt.date
    stated_period_end: dt.date
    content_sha256: str
    url: str
    # Which Time Period option the response is showing, and the label of each
    # checked option. Required, with no default, so a new way of building a
    # FetchedPage cannot forget to read it.
    view: TimePeriodView
    view_labels: tuple[str, ...]
    # The Export file's text, which holds the rows. None only for a saved
    # fixture from before 2026-12-06, whose rows are in the page's own table.
    export_csv: str | None = None


def _page_date(text: str) -> dt.date:
    month, day, year = (int(x) for x in text.split("/"))
    return dt.date(year + 2000 if year < 100 else year, month, day)


def _current_range(html: str) -> tuple[dt.date, dt.date]:
    """The page's "Current Plants (<start> - <end>)" range."""
    m = _TIME_PERIOD_RE.search(html)
    if not m:
        raise PageFormatError(
            "could not find the 'Current Plants (<date> - ...)' marker "
            "in the schedule page -- page format may have changed"
        )
    return _page_date(m.group(1)), _page_date(m.group(2))


def one_year_window(html: str) -> tuple[dt.date, dt.date]:
    """The range asked of the Export button, and the window removals are
    inferred in: the same one as before 2026-12-06, from one year before the
    page's current week to the end of its current-and-future range. The
    page's own "All Plants" option now spans five years, which would change
    what "first observed" and "removed" mean, so it is not used."""
    start = extract_stated_today(html)
    _, current_end = _current_range(html)
    # replace() fails only for February 29, which becomes February 28.
    try:
        year_before = start.replace(year=start.year - 1)
    except ValueError:
        year_before = dt.date(start.year - 1, 2, 28)
    return year_before, current_end


def check_robots(user_agent: str, client: httpx.Client) -> None:
    """Raise RobotsDisallowedError if robots.txt disallows the schedule path.

    A fetch failure of robots.txt itself is treated as "allowed" per the
    conventional interpretation (a missing/unreachable robots.txt implies no
    restriction) -- nrm.dfg.ca.gov's robots.txt was confirmed reachable and
    permissive on 2026-09-13 (see docs/LICENSES-AND-ATTRIBUTION.md).
    """
    parser = urllib.robotparser.RobotFileParser()
    try:
        resp = client.get(ROBOTS_URL, headers={"User-Agent": user_agent}, timeout=30)
        if resp.status_code >= 400:
            return
        parser.parse(resp.text.splitlines())
    except httpx.HTTPError:
        return
    for url in (SCHEDULE_URL, EXPORT_URL):
        if not parser.can_fetch(user_agent, url):
            raise RobotsDisallowedError(
                f"robots.txt at {ROBOTS_URL} disallows {url} for {user_agent!r}"
            )


def extract_stated_today(html: str) -> dt.date:
    """Pull CDFW's own current-week start out of the page's Time Period widget.

    The name is historical (the snapshot contract calls the value
    ``source.stated_today``); the value is the Sunday that begins CDFW's
    current week as the page computed it, not the day it was rendered.

    Raises ValueError if the marker is missing, or if the date is not a
    Sunday -- either is itself a signal the page format drifted (the caller
    should treat this like a parse failure: fail loudly, never emit
    partial/assumed data). The Sunday check matters because ``assert_fresh``
    compares week starts: a page that started stating a real "today" again
    must be noticed, not silently accepted on its own Sundays only.
    """
    stated, _ = _current_range(html)
    if stated.weekday() != 6:
        raise PageFormatError(
            f"the 'Current-Future Plants' range starts {stated.isoformat()}, a "
            f"{stated.strftime('%A')} -- CDFW's weeks start on a Sunday, so the "
            "page format may have changed"
        )
    return stated


def extract_stated_period(html: str) -> tuple[dt.date, dt.date]:
    """Pull the 'All Plants (<start> - <end>)' rolling window out of the page."""
    m = _ALL_PLANTS_RE.search(html)
    if not m:
        raise PageFormatError(
            "could not find the 'All Plants (<date> - <date>)' marker "
            "in the schedule page -- page format may have changed"
        )
    return _page_date(m.group(1)), _page_date(m.group(2))


def extract_time_period_view(html: str) -> tuple[TimePeriodView, tuple[str, ...]]:
    """Read which Time Period option the page has checked.

    Returns the view and the label text of every checked option (empty when
    none is checked). Raises PageFormatError when the page has no Time Period
    options at all, which is the same drift ``extract_stated_period`` reports.
    """
    options = 0
    checked: list[str] = []
    for tag in _INPUT_TAG_RE.findall(html):
        attrs: dict[str, str] = {}
        for m in _ATTRIBUTE_RE.finditer(tag[len("<input") : -1]):
            value = next((g for g in m.groups()[1:] if g is not None), "")
            attrs.setdefault(m.group(1).lower(), value)
        if attrs.get("name", "").lower() != _TIME_FRAME_INPUT_NAME.lower():
            continue
        options += 1
        if "checked" in attrs:
            checked.append(attrs.get("text", ""))
    if not options:
        raise PageFormatError(
            f"could not find the '{_TIME_FRAME_INPUT_NAME}' Time Period options "
            "in the schedule page -- page format may have changed"
        )
    if not checked:
        return TimePeriodView.NONE_CHECKED, ()
    if len(checked) > 1:
        return TimePeriodView.AMBIGUOUS, tuple(checked)
    label = checked[0]
    for prefix, name in _VIEW_LABEL_PREFIXES:
        if label.startswith(prefix):
            return TimePeriodView(name), (label,)
    return TimePeriodView.UNRECOGNIZED, (label,)


def assert_full_window_view(page: FetchedPage) -> None:
    """Refuse a page that is not showing the full window. Never silently pass.

    Called uniformly by ``cli.run`` for the live and ``--fixture`` paths, and
    again inside ``fetch_schedule``, like ``assert_fresh``.
    """
    if not page.view.covers_full_window:
        raise WrongViewError(page.view, page.view_labels)


def assert_fresh(stated_today: dt.date, run_today: dt.date) -> None:
    """Refuse a page whose own current week is not the run's week. Never
    silently pass.

    ``stated_today`` is the page's current-week start (a Sunday; see
    ``extract_stated_today``). It must be the start of the week containing
    ``run_today``, allowing ``MAX_STALENESS_DAYS`` of clock skew either side
    of a week boundary. A page from any earlier week -- the 2025 cache the
    research hit, or last week's copy -- is refused.
    """
    if stated_today not in acceptable_week_starts(run_today):
        raise StalePageError(stated_today, run_today)


def export_params(start: dt.date, end: dt.date) -> dict[str, str]:
    """What pressing "Export" sends with only the two date fields filled in,
    minus the page's request token, which is never sent."""
    return {
        "Params.StockingWaterID": "",
        "RegionCountyMappings": "",
        "Params.StartDate": start.isoformat(),
        "Params.EndDate": end.isoformat(),
        "submit": "Export",
    }


def _fetch_export(
    client: httpx.Client, user_agent: str, start: dt.date, end: dt.date
) -> str:
    try:
        resp = client.get(
            EXPORT_URL,
            params=export_params(start, end),
            headers={"User-Agent": user_agent, "Accept": "text/csv"},
            timeout=90,
        )
        resp.raise_for_status()
    except httpx.HTTPError as exc:
        raise FetchError(f"the schedule's Export request failed: {exc}") from exc
    content_type = resp.headers.get("content-type", "")
    if content_type.split(";")[0].strip().lower() != "text/csv":
        raise PageFormatError(
            "the schedule's Export button did not answer with a CSV file "
            f"(content type {content_type!r}) -- page format may have changed"
        )
    return resp.content.decode("utf-8-sig", errors="strict")


def _build_page(
    html: str, export_csv: str | None, *, fetched_at: dt.datetime, url: str
) -> FetchedPage:
    if export_csv is None:
        period_start, period_end = extract_stated_period(html)
    else:
        period_start, period_end = one_year_window(html)
    view, view_labels = extract_time_period_view(html)
    # The hash is of whatever holds the rows. The page itself carries a new
    # request token on every load, so its hash would never repeat.
    data = html if export_csv is None else export_csv
    return FetchedPage(
        html=html,
        fetched_at=fetched_at,
        stated_today=extract_stated_today(html),
        stated_period_start=period_start,
        stated_period_end=period_end,
        content_sha256=hashlib.sha256(data.encode("utf-8")).hexdigest(),
        url=url,
        view=view,
        view_labels=view_labels,
        export_csv=export_csv,
    )


def fetch_schedule(
    *,
    version: str,
    run_today: dt.date | None = None,
    client: httpx.Client | None = None,
) -> FetchedPage:
    """Fetch the page, freshness-check it, then ask its Export button for the
    rows. Raises, never guesses.

    ``run_today`` defaults to the real UTC date; tests pass a fixed date so
    fixtures stay valid regardless of when the suite runs.
    """
    run_today = run_today or dt.datetime.now(dt.UTC).date()
    user_agent = USER_AGENT_TEMPLATE.format(version=version)
    owns_client = client is None
    client = client or httpx.Client(follow_redirects=True)
    try:
        check_robots(user_agent, client)
        try:
            resp = client.get(
                SCHEDULE_URL,
                headers={
                    "User-Agent": user_agent,
                    "Accept": "text/html",
                },
                timeout=60,
            )
            resp.raise_for_status()
        except httpx.HTTPError as exc:
            raise FetchError(f"fetch of {SCHEDULE_URL} failed: {exc}") from exc

        html = resp.text
        # A stale or odd page stops here, before the second request.
        assert_fresh(extract_stated_today(html), run_today)
        view, view_labels = extract_time_period_view(html)
        if not view.covers_full_window:
            raise WrongViewError(view, view_labels)
        start, end = one_year_window(html)
        try:
            export_csv = _fetch_export(client, user_agent, start, end)
        except UnicodeDecodeError as exc:
            raise PageFormatError(f"the Export file is not UTF-8: {exc}") from exc
        return _build_page(
            html, export_csv, fetched_at=dt.datetime.now(dt.UTC), url=str(resp.url)
        )
    finally:
        if owns_client:
            client.close()


def load_fixture(
    path: str,
    *,
    fetched_at: dt.datetime | None = None,
    export_path: str | None = None,
) -> FetchedPage:
    """Build a FetchedPage from a saved HTML page (and, for the page as it is
    since 2026-12-06, its saved Export file), for tests and CI dry-runs."""
    with open(path, encoding="utf-8") as fh:
        html = fh.read()
    export_csv = None
    if export_path is not None:
        with open(export_path, encoding="utf-8-sig", newline="") as fh:
            export_csv = fh.read()
    return _build_page(
        html,
        export_csv,
        fetched_at=fetched_at or dt.datetime.now(dt.UTC),
        url=SCHEDULE_URL,
    )
