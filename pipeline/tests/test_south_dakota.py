"""South Dakota (SD GFP), built and tested but OFF by default (docs/adr/0080).

Three things are proved here: the PDF reader places every piece of text in
its column and refuses anything it cannot place; ``parse`` keeps trout from
the county section and says what it left out; and the flag keeps South Dakota
out of a default run (the registry, the pages, the sitemap and the publish
workflow), while with it on the pages appear.

Offline only. ``tests/fixtures/states/sd.csv`` is ``sd.pdf_to_csv`` of GFP's
real "2026 ANNUAL FISH STOCKING REPORT" (ReportID 50017, "Report Created:
12/6/2026"), read 2026-12-19 from
https://apps.sd.gov/GF56FisheriesReports/ExportPDF.ashx?ReportID=50017. The
PDFs in these tests are small ones built here with the same positions as that
report's text; the report itself (about 1 MB) is not committed.
"""

from __future__ import annotations

import datetime as dt
import hashlib
import io
import types
from collections.abc import Callable
from pathlib import Path

import httpx
import pytest
import respx
from pypdf import PdfWriter
from pypdf.generic import DecodedStreamObject, DictionaryObject, NameObject

from cfpa import cli, states
from cfpa.states import SOURCES, sd
from cfpa.states.base import (
    USER_AGENT_TEMPLATE,
    FetchedBody,
    RobotsUnreadableError,
    StateFetchError,
    StateFormatError,
)

ROOT = Path(__file__).resolve().parents[2]
FIXTURES = Path(__file__).parent / "fixtures"
STATE_FIXTURES = FIXTURES / "states"
FRESH = FIXTURES / "schedule-fresh-2026-09-13.html"
SCHEMA_PATH = ROOT / "schema" / "snapshot.v1.json"
BASE_URL = "https://example.invalid/ca-fish-planting-alerts"
UA = USER_AGENT_TEMPLATE.format(version="0.1.0")
NOW = dt.datetime(2026, 12, 19, 15, 0, 0, tzinfo=dt.UTC)
FLAG_ON = {sd.ENV_FLAG: "1"}

Frag = tuple[float, float, str]

# The 2026 report's header and footer, at their measured positions.
TITLE: Frag = (130, 732, "2026 ANNUAL FISH STOCKING REPORT")
HEADER: list[Frag] = [
    (30, 658, "County"),
    (108, 658, "Waterbody"),
    (218, 658, "Species"),
    (297, 658, "Date"),
    (360, 658, "Stocked"),
    (439, 658, "Size"),
    (482, 658, "Pound"),
    (536, 658, "Purpose"),
]
FOOTER: list[Frag] = [
    (39, 31, "*Y = Federal Hatchery or other Federal Source"),
    (487, 29, "Report Created:"),
    (543, 29, "12/6/2026"),
    (285, 28, "1 of 1"),
]


def _row(
    y: float, county: str, water: str, species: str, day: str, n: str
) -> list[Frag]:
    cells: list[Frag] = [
        (87, y, water),
        (207, y, species),
        (287, y, day),
        (372, y, n),
        (437, y, "Adult"),
        (493, y, "0.6"),
        (529, y, "Maintenance"),
    ]
    return ([(33, y, county)] if county else []) + cells


ROWS: list[Frag] = [
    *_row(640, "Bennett", "Allen Dam", "Rainbow Trout", "3/4/2026", "250"),
    *_row(620, "", "Cedar Creek Dam #1", "Rainbow Trout", "2/26/2026", "390"),
    *_row(
        600, "Brookings", "Indian Hills Urban", "Rainbow Trout", "5/11/2026", "736 *Y"
    ),
    (110, 587, "Fishing Pond"),
    *_row(570, "", "Nelson", "Walleye", "5/11/2026", "175,000"),
    (30, 550, "Grand Total"),
    (360, 549, "176,376"),
]
RIVER: list[Frag] = [
    (30, 500, "Waterbody"),
    (110, 500, "Access Area"),
    (218, 500, "Species"),
    (297, 500, "Date"),
    (360, 500, "Stocked"),
    (439, 500, "Size"),
    (482, 500, "Pound"),
    (536, 500, "Purpose"),
    (30, 480, "Lewis and"),
    (100, 480, "Randall Creek"),
    (207, 480, "Rainbow Trout"),
    (287, 480, "3/5/2026"),
    (372, 480, "2,200"),
    (30, 467, "Clark - Fort"),
]


def make_pdf(pages: list[list[Frag]]) -> bytes:
    """A PDF whose pages carry these texts at these positions (Helvetica)."""
    writer = PdfWriter()
    for frags in pages:
        page = writer.add_blank_page(612, 792)
        font = DictionaryObject(
            {
                NameObject("/Type"): NameObject("/Font"),
                NameObject("/Subtype"): NameObject("/Type1"),
                NameObject("/BaseFont"): NameObject("/Helvetica"),
            }
        )
        fonts = DictionaryObject({NameObject("/F1"): writer._add_object(font)})
        page[NameObject("/Resources")] = DictionaryObject({NameObject("/Font"): fonts})
        ops = "".join(
            f"BT /F1 8 Tf 1 0 0 1 {x} {y} Tm ({t}) Tj ET\n" for x, y, t in frags
        )
        stream = DecodedStreamObject()
        stream.set_data(ops.encode("latin-1"))
        page[NameObject("/Contents")] = writer._add_object(stream)
    out = io.BytesIO()
    writer.write(out)
    return out.getvalue()


def _report(*extra: Frag, title: Frag = TITLE, river: bool = True) -> bytes:
    body = [title, *HEADER, *ROWS, *(RIVER if river else []), *extra, *FOOTER]
    return make_pdf([body])


def _body(text: str, url: str = "file://fixture") -> FetchedBody:
    return FetchedBody(url=url, text=text, fetched_at=NOW, last_modified=None)


def _fixture() -> FetchedBody:
    return _body((STATE_FIXTURES / "sd.csv").read_text(encoding="utf-8"))


# ---- the flag


def test_south_dakota_is_off_unless_the_flag_is_exactly_one():
    assert states.south_dakota_enabled({}) is False
    assert states.south_dakota_enabled({sd.ENV_FLAG: "0"}) is False
    assert states.south_dakota_enabled(FLAG_ON) is True
    with pytest.raises(ValueError, match="must be 1 or 0"):
        states.south_dakota_enabled({sd.ENV_FLAG: "yes"})


def test_the_registry_and_the_daily_run_only_know_south_dakota_behind_the_flag():
    assert "SD" not in states.registered_sources({})
    assert states.enabled_states({}) == ("TN", "MI", "MA", "NY")
    assert set(states.registered_sources(FLAG_ON)) == {"TN", "MA", "MI", "NY", "SD"}
    assert states.enabled_states(FLAG_ON) == ("TN", "MI", "MA", "NY", "SD")
    both = {**FLAG_ON, "CFPA_ENABLE_OREGON": "1"}
    assert states.enabled_states(both) == ("TN", "MI", "MA", "NY", "OR", "SD")


def test_the_publish_workflow_turns_south_dakota_on_and_commits_its_history():
    text = (ROOT / ".github" / "workflows" / "publish.yml").read_text(encoding="utf-8")
    # Workflow-level, so the build fetches it and the freshness job checks it.
    assert f'\nenv:\n  {sd.ENV_FLAG}: "1"\n' in text
    assert "pipeline/data/states/sd.json" in text
    assert "states/tn.json" in text  # the control: the check can see a state
    assert "CFPA_ENABLE_OREGON" not in text  # Oregon stays off


def test_the_committed_south_dakota_history_reads_as_south_dakota():
    from cfpa.states.store import StateHistory

    path = ROOT / "pipeline" / "data" / "states" / "sd.json"
    history = StateHistory.load(path, "SD")
    assert len(history.records) >= sd.SOURCE.min_rows
    assert history.checks.last_success_at is not None


# ---- builds


class _Clock(dt.datetime):
    @classmethod
    def now(cls, tz: dt.tzinfo | None = None) -> _Clock:
        return cls(2026, 12, 19, 15, 0, 0, tzinfo=tz or dt.UTC)


@pytest.fixture
def fixed_clock(monkeypatch: pytest.MonkeyPatch) -> None:
    ns = types.SimpleNamespace(**vars(dt))
    ns.datetime = _Clock
    monkeypatch.setattr(cli, "dt", ns)


def _build(root: Path, fetch: tuple[str, ...]) -> Path:
    root.mkdir()
    out = root / "site"
    cli.run(
        fixture_path=str(FRESH),
        history_path=root / "history.json",
        aliases_path=root / "aliases.json",
        schema_path=SCHEMA_PATH,
        site_out=out,
        base_url=BASE_URL,
        fixture_fetched_at=dt.datetime(2026, 9, 13, 12, 0, tzinfo=dt.UTC),
        run_today=dt.date(2026, 9, 13),
        states_dir=root / "states",
        states_fetch=fetch,
        states_fixtures=STATE_FIXTURES,
        source_log_path=root / "source_log.json",
    )
    return out


def _digests(root: Path) -> dict[str, str]:
    return {
        str(p.relative_to(root)): hashlib.sha256(p.read_bytes()).hexdigest()
        for p in sorted(root.rglob("*"))
        if p.is_file()
    }


def test_a_default_build_is_byte_identical_whether_or_not_south_dakota_is_registered(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, fixed_clock: None
):
    default = _digests(_build(tmp_path / "default", ("TN",)))
    monkeypatch.setitem(SOURCES, "SD", sd.SOURCE)
    registered = _digests(_build(tmp_path / "registered", ("TN",)))
    assert default == registered
    assert not [p for p in default if p.startswith("sd/")]
    assert "/sd/" not in (tmp_path / "default" / "site" / "sitemap.xml").read_text()


def test_with_the_flag_on_and_a_fetch_the_pages_say_stocked_and_credit_gfp(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, fixed_clock: None
):
    monkeypatch.setitem(SOURCES, "SD", sd.SOURCE)
    out = _build(tmp_path / "on", ("SD",))
    hub = (out / "sd" / "index.html").read_text(encoding="utf-8")
    assert "South Dakota" in hub
    assert "South Dakota Game, Fish and Parks" in hub
    assert "Missouri River reservoir section is not shown" in hub
    assert (out / "sd" / "water" / "rapid-creek-section-6-pennington-county").is_dir()
    assert f"{BASE_URL}/sd/" in (out / "sitemap.xml").read_text()
    assert (tmp_path / "on" / "states" / "sd.json").is_file()
    # Website only (docs/adr/0080): the snapshot the apps read leaves it out,
    # and keeps the other states.
    import json

    app = json.loads((out / "snapshot" / "v2.json").read_text(encoding="utf-8"))
    assert "SD" not in {s["code"] for s in app["states"]}
    assert not [w for w in app["waters"] if w["state"] == "SD"]
    assert not [e for e in app["this_week"] if e["water_id"].startswith("sd-")]
    assert "CA" in {s["code"] for s in app["states"]}
    # The control: the same build without the fetch has none of it.
    monkeypatch.delitem(SOURCES, "SD")
    assert not (_build(tmp_path / "off", ("TN",)) / "sd").exists()


# ---- the PDF reader


def test_the_reader_places_wrapped_names_the_federal_mark_and_carried_counties():
    rows = sd.rows_from_pages(sd.page_fragments(_report()), 2026)
    county = [r for r in rows if r["section"] == "county"]
    assert [(r["county"], r["water"], r["date"], r["number"]) for r in county] == [
        ("Bennett", "Allen Dam", "3/4/2026", "250"),
        ("Bennett", "Cedar Creek Dam #1", "2/26/2026", "390"),
        ("Brookings", "Indian Hills Urban Fishing Pond", "5/11/2026", "736"),
        ("Brookings", "Nelson", "5/11/2026", "175,000"),
    ]
    assert [r["federal"] for r in county] == ["", "", "Y", ""]
    assert county[0]["purpose"] == "Maintenance"
    river = [r for r in rows if r["section"] == "missouri-river"]
    assert [(r["species"], r["date"], r["water"]) for r in river] == [
        ("Rainbow Trout", "3/5/2026", "")
    ]


def test_the_csv_round_trips_through_parse():
    text = sd.pdf_to_csv(_report(), 2026)
    feed = sd.parse([_body(text)])
    assert [(r.water_id, r.period.label, r.count) for r in feed.records] == [
        ("sd-bennett-allen-dam", "2026-03-04", 250),
        ("sd-bennett-cedar-creek-dam-1", "2026-02-26", 390),
        ("sd-brookings-indian-hills-urban-fishing-pond", "2026-05-11", 736),
    ]
    assert feed.skipped == 0  # a note, not "no usable date"
    assert feed.skipped_notes == (
        "1 trout row in the Missouri River reservoir section not read (its "
        "layout spans rows)",
    )


def test_the_curly_apostrophe_the_report_sets_apart_is_joined():
    assert sd._tidy("Hunter \u2019 s  Quarry") == "Hunter\u2019s Quarry"
    assert sd._tidy("Lake Ole \u2013 Harrisburg") == "Lake Ole \u2013 Harrisburg"


@pytest.mark.parametrize(
    ("bad", "message"),
    [
        (
            lambda: _report(title=(130, 732, "2025 ANNUAL FISH STOCKING REPORT")),
            "not titled",
        ),
        (lambda: _report((437, 590, "Adult")), "neither a row nor a name"),
        (lambda: _report((300, 640, "x")), "date or count is unreadable"),
    ],
)
def test_a_changed_report_is_refused_and_each_control_really_changed_it(
    bad: Callable[[], bytes], message: str
):
    assert sd.rows_from_pages(sd.page_fragments(_report()), 2026)  # unchanged reads
    changed = bad()
    assert changed != _report()  # the sabotage applied
    with pytest.raises(StateFormatError, match=message):
        sd.rows_from_pages(sd.page_fragments(changed), 2026)


def test_a_page_without_its_footer_or_header_is_refused():
    no_footer = make_pdf([[TITLE, *HEADER, *ROWS]])
    with pytest.raises(StateFormatError, match="Report Created"):
        sd.rows_from_pages(sd.page_fragments(no_footer), 2026)
    no_header = make_pdf([[TITLE, *HEADER[1:], *ROWS, *FOOTER]])
    # Without its header nothing on the page is read, so there are no rows.
    with pytest.raises(StateFormatError, match="no rows"):
        sd.rows_from_pages(sd.page_fragments(no_header), 2026)


def test_a_file_that_is_not_a_pdf_is_refused():
    with pytest.raises(StateFormatError, match="not a readable PDF"):
        sd.page_fragments(b"<html>Service unavailable</html>")


# ---- parse, on the real 2026 report


def test_parse_keeps_trout_from_the_county_section_of_the_real_report():
    feed = sd.parse([_fixture()])
    assert len(feed.records) == 213
    assert len(feed.waters) == 85
    assert {r.species for r in feed.records} == {"Rainbow Trout"}
    assert feed.skipped_notes[0].startswith("3 trout rows")  # Randall Creek
    rapid = feed.waters["sd-pennington-rapid-creek-section-6"]
    assert (rapid.name, rapid.counties) == ("Rapid Creek - Section 6", ("Pennington",))
    assert all(w.id.startswith("sd-") for w in feed.waters.values())
    assert "Hunter\u2019s Quarry" in {w.name for w in feed.waters.values()}
    assert len(feed.records) >= sd.SOURCE.min_rows


def test_two_lots_on_one_day_at_one_water_are_added():
    head = ",".join(sd.CSV_COLUMNS)
    line = "county,Custer,Sylvan,Rainbow Trout,4/2/2026,{n},,Adult,1.0,Maintenance"
    feed = sd.parse(
        [_body("\n".join([head, line.format(n="300"), line.format(n='"1,200"')]))]
    )
    (rec,) = feed.records
    assert rec.count == 1500


def test_a_csv_with_other_columns_or_a_ragged_row_is_refused():
    with pytest.raises(StateFormatError, match="columns"):
        sd.parse([_body("County,Water\nCuster,Sylvan\n")])
    head = ",".join(sd.CSV_COLUMNS)
    ragged = "county,Custer,Sylvan,Rainbow Trout,4/2/2026,1,200,,Adult,1.0,Maintenance"
    with pytest.raises(StateFormatError, match="ragged"):
        sd.parse([_body(f"{head}\n{ragged}\n")])


# ---- the list of reports


def _index(*reports: dict[str, object]) -> str:
    import json

    return f"<script> var reports = {json.dumps(list(reports))};</script>"


def _entry(year: int, rid: int, kind: str = sd.REPORT_TYPE) -> dict[str, object]:
    return {"ID": rid, "ReportType": kind, "Year": year, "Waterbody": "", "County": ""}


def test_report_ids_reads_this_year_and_last_but_never_the_old_layout():
    page = _index(
        _entry(2026, 50017), _entry(2025, 45907), _entry(2026, 1, "Lake Maps")
    )
    assert sd.report_ids(page, dt.date(2026, 12, 19)) == [(2026, 50017)]
    later = _index(_entry(2027, 60000), _entry(2026, 50017), _entry(2025, 45907))
    assert sd.report_ids(later, dt.date(2027, 6, 1)) == [(2026, 50017), (2027, 60000)]
    # Early January, before GFP posts the new year: last year alone.
    assert sd.report_ids(page, dt.date(2027, 1, 3)) == [(2026, 50017)]


def test_report_ids_refuses_a_page_with_no_list_or_no_report():
    with pytest.raises(StateFormatError, match="no list"):
        sd.report_ids("<html></html>", dt.date(2026, 12, 19))
    with pytest.raises(StateFormatError, match="has no"):
        sd.report_ids(_index(_entry(2025, 45907)), dt.date(2026, 12, 19))


# ---- fetch


ROBOTS = "https://apps.sd.gov/robots.txt"


@respx.mock
def test_fetch_reads_robots_the_list_and_the_report_politely():
    robots = respx.get(ROBOTS).respond(404, text="not found")
    index = respx.get(sd.INDEX_URL).respond(200, text=_index(_entry(2026, 50017)))
    pdf = respx.get(sd.PDF_URL.format(id=50017)).respond(
        200, content=_report(), headers={"content-type": "application/pdf"}
    )
    sleeps: list[float] = []
    with httpx.Client() as client:
        bodies = sd.fetch(client, UA, sleeps.append, today=dt.date(2026, 12, 19))
    assert (robots.call_count, index.call_count, pdf.call_count) == (1, 1, 1)
    assert sleeps == [5.0]
    assert {c.request.headers["user-agent"] for c in respx.calls} == {UA}
    assert len(sd.parse(bodies).records) == 3


@respx.mock
def test_fetch_stops_at_an_unreadable_robots_txt_and_requests_nothing_else():
    respx.get(ROBOTS).respond(302, headers={"location": "https://sd.gov/"})
    index = respx.get(sd.INDEX_URL)
    with httpx.Client() as client, pytest.raises(RobotsUnreadableError):
        sd.fetch(client, UA, lambda _s: None, today=dt.date(2026, 12, 19))
    assert index.call_count == 0


@respx.mock
def test_fetch_refuses_a_report_that_is_not_a_pdf():
    respx.get(ROBOTS).respond(404)
    respx.get(sd.INDEX_URL).respond(200, text=_index(_entry(2026, 50017)))
    respx.get(sd.PDF_URL.format(id=50017)).respond(
        200, text="<html>busy</html>", headers={"content-type": "text/html"}
    )
    with httpx.Client() as client, pytest.raises(StateFetchError, match="not a PDF"):
        sd.fetch(client, UA, lambda _s: None, today=dt.date(2026, 12, 19))


# ---- the licence


def test_the_licence_is_recorded_as_unknown_with_the_evidence_quoted():
    (lic,) = sd.SOURCE.license_sources
    assert lic.commercial_reuse == "unknown"
    assert lic.terms_url == "https://gfp.sd.gov/disclaimer/"
    assert "for personal or informational use" in lic.terms_quote
    assert "personal or informational use" in sd.SOURCE.license_summary
    assert sd.SOURCE.semantics == "report"
    assert sd.SOURCE.in_apps is False  # accepted for the website only


def test_for_apps_is_the_same_object_when_no_state_is_website_only(
    monkeypatch: pytest.MonkeyPatch,
):
    from cfpa import snapshot_v2

    snap = {"states": [{"code": "CA"}], "waters": [], "this_week": []}
    monkeypatch.delitem(SOURCES, "SD", raising=False)
    assert snapshot_v2.for_apps(snap) is snap
    monkeypatch.setitem(SOURCES, "SD", sd.SOURCE)
    sd_snap = {
        "states": [{"code": "CA"}, {"code": "SD"}],
        "waters": [{"id": "sd-x", "state": "SD"}, {"id": "cdfw-1", "state": "CA"}],
        "this_week": [{"water_id": "sd-x"}, {"water_id": "cdfw-1"}],
    }
    assert snapshot_v2.for_apps(sd_snap) == {
        "states": [{"code": "CA"}],
        "waters": [{"id": "cdfw-1", "state": "CA"}],
        "this_week": [{"water_id": "cdfw-1"}],
    }
