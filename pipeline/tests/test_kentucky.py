"""Kentucky (KDFWR): built and tested, OFF and not yet registered
(docs/adr/0082), the same way Pennsylvania, Virginia and Maryland wait (0055).

The tests prove three things: the reader reads KDFWR's hand-edited page
honestly (refusing a changed, cut-off or inconsistent page, with each
sabotage checked to have landed), nothing about it reaches a default run (the
registry, the daily run, the publish workflow), and its copy follows its
``COPY_RULES``.

Offline only. ``tests/fixtures/states-invented/ky.html`` is written by hand
in KDFWR's layout as read on 2026-12-19, and every water, date and number in
it is invented. No agency data is committed here.
"""

from __future__ import annotations

import datetime as dt
import json
import os
import subprocess
import sys
from pathlib import Path

import httpx
import pytest
import respx

from cfpa import states
from cfpa.states import kentucky, store
from cfpa.states.base import (
    USER_AGENT_TEMPLATE,
    FetchedBody,
    RobotsDisallowedError,
    RobotsUnreadableError,
    StateFormatError,
)

ROOT = Path(__file__).resolve().parents[2]
FIXTURE = Path(__file__).parent / "fixtures" / "states-invented" / "ky.html"
UA = USER_AGENT_TEMPLATE.format(version="0.1.0")
NOW = dt.datetime(2026, 12, 19, 19, 0, 0, tzinfo=dt.UTC)


def _page() -> str:
    return FIXTURE.read_text(encoding="utf-8")


def _body(text: str) -> FetchedBody:
    return FetchedBody(
        url=kentucky.PAGE_URL, text=text, fetched_at=NOW, last_modified=None
    )


def _sabotage(old: str, new: str, *, count: int = 1) -> str:
    page = _page()
    out = page.replace(old, new, count)
    assert out != page, f"the sabotage {old!r} -> {new!r} did not apply"
    return out


# ---- the flag, and staying out of a default run


def test_kentucky_is_off_unless_its_flag_is_exactly_one():
    flag = kentucky.ENV_FLAG
    assert flag == "CFPA_ENABLE_KENTUCKY"
    assert kentucky.kentucky_enabled({}) is False
    assert kentucky.kentucky_enabled({flag: ""}) is False
    assert kentucky.kentucky_enabled({flag: " 0 "}) is False
    assert kentucky.kentucky_enabled({flag: "1"}) is True
    for value in ("yes", "true", "2", "on"):
        with pytest.raises(ValueError, match="must be 1 or 0"):
            kentucky.kentucky_enabled({flag: value})


def test_kentucky_is_not_registered_or_fetched_even_with_its_flag_set():
    assert "KY" not in states.SOURCES
    assert "KY" not in states.FETCHED_STATES
    assert "KY" not in states.ENABLED_STATES
    on = {kentucky.ENV_FLAG: "1"}
    assert "KY" not in states.registered_sources(on)
    assert "KY" not in states.enabled_states(on)


def test_a_fresh_process_does_not_even_import_the_reader():
    code = (
        "import json, sys\n"
        "import cfpa.states as s\n"
        "print(json.dumps({'loaded': 'cfpa.states.kentucky' in sys.modules,"
        " 'sources': sorted(s.SOURCES)}))\n"
    )
    for env in ({}, {kentucky.ENV_FLAG: "1"}):
        out = subprocess.run(
            [sys.executable, "-c", code],
            env={**os.environ, **env},
            capture_output=True,
            text=True,
            check=True,
        )
        got = json.loads(out.stdout)
        assert got["loaded"] is False
        assert "KY" not in got["sources"]
        assert "TN" in got["sources"]  # the control: the check sees a state


def test_the_publish_workflow_does_not_mention_kentucky():
    text = (ROOT / ".github" / "workflows" / "publish.yml").read_text(encoding="utf-8")
    assert "states/ky.json" not in text
    assert kentucky.ENV_FLAG not in text
    assert "states/tn.json" in text  # the control: the check can see a state


# ---- parsing


def test_kentucky_reads_days_counties_and_counts():
    feed = kentucky.parse([_body(_page())])
    got = [
        (r.water_id, r.period.start.isoformat(), r.period.precision, r.species, r.count)
        for r in feed.records
    ]
    assert got == [
        ("ky-example-lake-tailwaters-adair", "2026-12-01", "day", "Trout", 2000),
        ("ky-example-lake-tailwaters-adair", "2027-01-04", "day", "Trout", 1200),
        ("ky-invented-pond-fayette", "2026-12-15", "day", "Trout", 750),
        ("ky-omadeup-branch-mc-lean", "2026-12-29", "day", "Trout", 300),
        # The same water twice on one day is one stocking, counts added.
        ("ky-placeholder-creek-clark", "2026-12-15", "day", "Trout", 500),
        # "1,500" is a number with a thousands comma.
        ("ky-sample-fork-creek-boyle", "2026-12-01", "day", "Trout", 1500),
    ]
    assert feed.skipped == 0
    w = feed.waters["ky-omadeup-branch-mc-lean"]
    assert (w.name, w.counties, w.slug) == (
        "O'Madeup Branch",
        ("Mc Lean",),
        "omadeup-branch-mc-lean-county",
    )
    assert w.source_url == kentucky.PAGE_URL


def test_only_the_schedule_block_is_read():
    rows = kentucky.parse_body(_page())
    names = {r.name for r in rows}
    # A list item in the side navigation and one in the footer are outside
    # the schedule block.
    assert "Not A Stocking" not in names
    assert "Privacy Statement" not in names
    assert "Not A Stocking, Nowhere County - 99" in _page()  # the control


def test_a_day_in_the_month_after_a_december_heading_is_next_year():
    rows = kentucky.parse_body(_page())
    assert dt.date(2027, 1, 4) in {r.day for r in rows}


def test_kentucky_is_a_schedule_of_days_with_no_species_named():
    s = kentucky.SOURCE
    assert (s.code, s.semantics, s.date_precisions) == ("KY", "schedule", ("day",))
    assert s.removal_inference is True
    assert s.data_urls == (kentucky.PAGE_URL,)
    assert kentucky.SPECIES == "Trout"


def test_a_date_that_vanishes_before_it_passes_is_removed_and_a_past_one_ages_off():
    first = kentucky.parse([_body(_page())])
    history = store.merge(
        store.StateHistory.empty("KY"),
        first,
        kentucky.SOURCE,
        as_of=dt.date(2026, 12, 10),
    )
    # KDFWR drops the December 15 Placeholder Creek row.
    later_page = _sabotage(
        "<li>&#8203;Placeholder Creek, Clark County - 400</li><li>Placeholder Creek, Clark County - 100</li>",
        "",
    )
    later = kentucky.parse([_body(later_page)])
    merged = store.merge(history, later, kentucky.SOURCE, as_of=dt.date(2026, 12, 10))
    status = {
        (r.water_id, r.period.start.isoformat()): r.status for r in merged.records
    }
    assert status[("ky-placeholder-creek-clark", "2026-12-15")] == "removed"
    assert status[("ky-example-lake-tailwaters-adair", "2026-12-01")] == "listed"


@pytest.mark.parametrize(
    ("old", "new", "message"),
    [
        ("Tuesday, December 15th", "Monday, December 15th", "is a Tuesday"),
        ("Tuesday, December 15th", "Tuesday, February 15th", "outside its heading"),
        ("Tuesday, December 15th", "Tuesday, Decembre 15th", "not a month"),
        ("Tuesday, December 15th", "Tues, December 15th", "weekday"),
        ("Tuesday, December 15th", "Tuesday, December 32nd", "day is out of range"),
        ("Tuesday, December 15th", "Week of December 13", "neither a month nor a day"),
        (
            "Invented Pond, Fayette County - 750",
            "Invented Pond, Fayette - 750",
            "is not",
        ),
        (
            "Invented Pond, Fayette County - 750",
            "Invented Pond, Fayette County - TBD",
            "is not",
        ),
        (
            "Invented Pond, Fayette County - 750",
            "Invented Pond, Fayette County - 0",
            "no trout",
        ),
        ("Invented Pond, Fayette County - 750", "Invented Pond", "is not"),
        (
            "December&#160;Trout Stocking 2026",
            "December Trout Stockings 2026",
            "before any month",
        ),
        (
            'class="row schedule-section"',
            'class="row other-section"',
            "no schedule block",
        ),
    ],
)
def test_a_changed_page_is_refused_and_each_sabotage_really_landed(old, new, message):
    with pytest.raises(StateFormatError, match=message):
        kentucky.parse([_body(_sabotage(old, new))])


def test_a_row_before_any_day_is_refused():
    page = _sabotage(
        "<p>&#160;</p><p><strong>Tuesday, December 1st",
        "<ul><li>Stray Creek, Adair County - 10</li></ul><p><strong>Tuesday, December 1st",
    )
    with pytest.raises(StateFormatError, match="before any day"):
        kentucky.parse([_body(page)])


def test_a_page_with_a_heading_and_no_rows_parses_to_nothing_and_min_rows_refuses_it():
    page = '<div class="schedule-section"><p><strong>January Trout Stocking 2027</strong></p></div>'
    assert kentucky.parse([_body(page)]).records == []
    assert kentucky.SOURCE.min_rows == 1


def test_a_page_with_no_heading_is_refused():
    with pytest.raises(StateFormatError, match="no month heading"):
        kentucky.parse(
            [_body('<div class="schedule-section"><p>Nothing yet</p></div>')]
        )


def test_parse_wants_exactly_one_page():
    with pytest.raises(StateFormatError, match="one KDFWR page"):
        kentucky.parse([_body(_page()), _body(_page())])


# ---- fetching


def _robots(text: str = "User-agent: *\nDisallow: /FWNET/\n") -> respx.Route:
    return respx.get("https://fw.ky.gov/robots.txt").respond(
        200, text=text, headers={"content-type": "text/plain"}
    )


@respx.mock
def test_fetch_reads_robots_then_the_monthly_page_once_honestly():
    robots = _robots()
    data = respx.get(kentucky.DATA_URL).respond(
        200, text=_page(), headers={"content-type": "text/html"}
    )
    archive = respx.get(kentucky.ARCHIVE_URL)
    with httpx.Client() as client:
        bodies = kentucky.fetch(client, UA, lambda _s: None)
    assert (robots.call_count, data.call_count, archive.call_count) == (1, 1, 0)
    assert data.calls[0].request.headers["user-agent"] == UA
    assert kentucky.parse(bodies).records


@respx.mock
def test_fetch_stops_at_a_disallowing_robots_txt_and_requests_nothing_else():
    _robots("User-agent: *\nDisallow: /Fish/\n")
    data = respx.get(kentucky.DATA_URL)
    with httpx.Client() as client, pytest.raises(RobotsDisallowedError):
        kentucky.fetch(client, UA, lambda _s: None)
    assert data.call_count == 0


@respx.mock
def test_fetch_stops_at_an_unreadable_robots_txt():
    respx.get("https://fw.ky.gov/robots.txt").respond(403)
    data = respx.get(kentucky.DATA_URL)
    with httpx.Client() as client, pytest.raises(RobotsUnreadableError):
        kentucky.fetch(client, UA, lambda _s: None)
    assert data.call_count == 0


# ---- the license and the copy rules


def test_the_license_is_unknown_with_the_evidence_quoted():
    s = kentucky.SOURCE
    (lic,) = s.license_sources
    assert lic.commercial_reuse == "unknown"
    assert lic.terms_read_on == "2026-12-19"
    assert lic.terms_url == kentucky.TERMS_URL
    assert "All Rights" in lic.terms_quote
    assert "unknown" in s.license_summary


def test_the_copy_obeys_the_copy_rules():
    s = kentucky.SOURCE
    for text in (s.disclaimer, s.license_summary, s.attribution_text, s.source_name):
        assert not kentucky.FORBIDDEN.search(text), text
    assert "not endorsed" in s.disclaimer
    assert "not confirmed stockings" in s.disclaimer
    # An absent water is never read as "not stocked" (KDFWR's public notice).
    assert "may still be stocked" in s.disclaimer


def test_the_copy_check_catches_a_banned_word():
    for word in ("planted", "stocked on", "rainbow"):
        bad = kentucky.SOURCE.disclaimer + f" {word} "
        assert kentucky.FORBIDDEN.search(bad)
