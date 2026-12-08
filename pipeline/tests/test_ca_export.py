"""California from the page's Export button, and what happens when that read
is refused (ADR 0077).

The fixtures are CDFW's real answers of 2026-12-07: the schedule page (its
request token replaced with "removed") and the file its Export button gave.
Every refusal below is a sabotaged copy of them.
"""

from __future__ import annotations

import datetime as dt
import json
import re
import shutil
from pathlib import Path

import httpx
import pytest

from cfpa import ca_last_good, cli, fetch, parse
from cfpa.aliases import AliasTable
from cfpa.history import HistoryStore

HERE = Path(__file__).parent
FIXTURES = HERE / "fixtures"
PAGE = FIXTURES / "schedule-page-2026-12-07.html"
EXPORT = FIXTURES / "schedule-export-2026-12-07.csv"
STALE = FIXTURES / "schedule-stale-2025-cache.html"
FETCHED = dt.datetime(2026, 12, 8, 3, 11, 8, tzinfo=dt.UTC)
RUN_TODAY = dt.date(2026, 12, 8)
WINDOW = (dt.date(2025, 12, 6), dt.date(2026, 12, 20))


def _export_lines() -> list[str]:
    return EXPORT.read_bytes().decode("utf-8-sig").splitlines()


def _run(root: Path, **kwargs: object) -> dict:
    args: dict = {
        "fixture_path": str(PAGE),
        "fixture_export_path": str(EXPORT),
        "fixture_fetched_at": FETCHED,
        "run_today": RUN_TODAY,
        "history_path": root / "history.json",
        "aliases_path": root / "aliases.json",
        "schema_path": cli.DEFAULT_SCHEMA_PATH,
        "site_out": root / "site",
        "base_url": "https://trouttruck.com",
        "ca_last_good_path": root / "ca_last_good.json",
        "states_dir": root / "states",
        "states_fetch": ("MI",),
        "states_fixtures": FIXTURES / "states",
    }
    args.update(kwargs)
    return cli.run(**args)


def _stale(root: Path, **kwargs: object) -> dict:
    return _run(root, fixture_path=str(STALE), fixture_export_path=None, **kwargs)


@pytest.fixture(scope="module")
def good_root(tmp_path_factory: pytest.TempPathFactory) -> Path:
    root = tmp_path_factory.mktemp("good")
    _run(root)
    return root


@pytest.fixture
def root(good_root: Path, tmp_path: Path) -> Path:
    """A private copy of one good run."""
    shutil.copytree(good_root, tmp_path / "run")
    return tmp_path / "run"


def _json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


# ---- the new page and the Export file


def test_the_new_page_states_its_week_and_the_window_stays_one_year() -> None:
    page = fetch.load_fixture(str(PAGE), export_path=str(EXPORT))
    assert page.stated_today == dt.date(2026, 12, 6)
    assert (page.stated_period_start, page.stated_period_end) == WINDOW
    # CDFW's own "All Plants" is five years now, and is not what is used.
    assert fetch.extract_stated_period(page.html)[0] == dt.date(2021, 12, 6)


def test_export_parses_every_row() -> None:
    rows = parse.parse_export_csv("\n".join(_export_lines()))
    assert len(rows) == 1917
    assert {r.species for r in rows} == {"Rainbow Trout", "Catfish"}
    assert parse.rows_in_window(rows, *WINDOW) == rows


@pytest.mark.parametrize(
    "sabotage",
    [
        lambda ls: [ls[0].replace("FishType", "Fish"), *ls[1:]],
        lambda ls: [*ls[:-1], ls[-1].rsplit(",", 1)[0]],
        lambda ls: [*ls[:-1], ls[-1][:-4]],  # cut inside a quoted field
        lambda ls: [*ls[:-1], ls[-1].replace("Rainbow Trout", "")],
        lambda ls: [ls[0], ls[1].replace("3/22/2026", "3/23/2026")],
        lambda ls: [],
    ],
)
def test_a_changed_or_damaged_export_is_refused(sabotage) -> None:
    lines = _export_lines()
    damaged = "\n".join(sabotage(lines))
    assert damaged != "\n".join(lines)
    with pytest.raises(parse.ParseError):
        parse.parse_export_csv(damaged)


def test_rows_outside_the_year_never_enter_history() -> None:
    old = _export_lines()[1].replace("3/22/2026", "3/20/2022")
    old = old.replace("3/28/2026", "3/26/2022")
    rows = parse.parse_export_csv("\n".join([_export_lines()[0], old]))
    assert len(rows) == 1
    assert parse.rows_in_window(rows, *WINDOW) == []


def test_an_export_of_only_recent_weeks_is_a_partial_table() -> None:
    rows = parse.parse_export_csv("\n".join(_export_lines()))
    recent = [r for r in rows if r.week_start >= dt.date(2026, 6, 1)]
    with pytest.raises(parse.ParseError, match="partial"):
        parse.assert_export_spans_window(recent, WINDOW[0], dt.date(2026, 12, 6))
    parse.assert_export_spans_window(rows, WINDOW[0], dt.date(2026, 12, 6))


# ---- the live requests


def _mock(respx_mock, export: httpx.Response):
    respx_mock.get(fetch.ROBOTS_URL).mock(return_value=httpx.Response(200, text=""))
    respx_mock.get(fetch.SCHEDULE_URL).mock(
        return_value=httpx.Response(200, text=PAGE.read_text(encoding="utf-8"))
    )
    return respx_mock.get(url__startswith=fetch.EXPORT_URL).mock(return_value=export)


def test_live_fetch_presses_export_without_the_page_token(respx_mock) -> None:
    route = _mock(
        respx_mock,
        httpx.Response(
            200, content=EXPORT.read_bytes(), headers={"content-type": "text/csv"}
        ),
    )
    with httpx.Client() as client:
        page = fetch.fetch_schedule(version="0.1.0", run_today=RUN_TODAY, client=client)
    assert page.export_csv is not None and page.export_csv.startswith("WeekOf")
    sent = route.calls.last.request
    assert dict(sent.url.params) == {
        "Params.StockingWaterID": "",
        "RegionCountyMappings": "",
        "Params.StartDate": "2025-12-06",
        "Params.EndDate": "2026-12-20",
        "submit": "Export",
    }
    assert sent.headers["user-agent"].startswith("ca-fish-planting-alerts/0.1.0 (+")
    assert "cookie" not in sent.headers or "Token" not in sent.headers["cookie"]
    assert len(respx_mock.calls) == 3  # robots, page, export: nothing else


@pytest.mark.parametrize(
    ("answer", "error"),
    [
        (httpx.Response(500), fetch.FetchError),
        (httpx.Response(403), fetch.FetchError),
        (httpx.Response(200, text="<html></html>"), fetch.PageFormatError),
    ],
)
def test_a_refused_export_is_a_refused_read(respx_mock, answer, error) -> None:
    _mock(respx_mock, answer)
    with httpx.Client() as client, pytest.raises(error):
        fetch.fetch_schedule(version="0.1.0", run_today=RUN_TODAY, client=client)


# ---- a good run


def test_good_run_keeps_the_species_name_history_already_uses(good_root: Path) -> None:
    history = _json(good_root / "history.json")["plants"]
    assert {r["species"] for r in history} == {"Trout", "Catfish"}
    snap = _json(good_root / "site/snapshot/v1.json")
    assert snap["coverage"]["rows_parsed"] == 1917
    assert "update_status" not in snap
    assert _json(good_root / "ca_last_good.json")["checks"]["last_attempt_ok"]
    assert "data-ca-not-updating" not in (good_root / "site/index.html").read_text()


# ---- the fallback


def test_refused_read_publishes_the_last_good_data_marked(root: Path) -> None:
    history = (root / "history.json").read_bytes()
    aliases = (root / "aliases.json").read_bytes()
    before = _json(root / "site/snapshot/v1.json")
    shutil.rmtree(root / "site")

    snap = _stale(root, run_today=dt.date(2026, 12, 15))

    assert (root / "history.json").read_bytes() == history
    assert (root / "aliases.json").read_bytes() == aliases
    for key in ("source", "source_week", "waters", "this_week"):
        assert snap[key] == before[key], key
    assert snap["update_status"]["updating"] is False
    assert snap["update_status"]["last_good_fetch_at"] == "2026-12-08T03:11:08Z"
    v2 = _json(root / "site/snapshot/v2.json")
    states = {s["code"]: s for s in v2["states"]}
    assert states["CA"]["checks"]["last_attempt_ok"] is False
    assert states["CA"]["checks"]["last_success_at"] == "2026-12-08T03:11:08Z"
    assert "not updating" in states["CA"]["recency_note"]
    assert states["MI"]["checks"]["last_attempt_ok"] is True
    saved = _json(root / "ca_last_good.json")
    assert saved["checks"]["last_attempt_ok"] is False

    # Every California page says so, and none claims a "this week".
    site = root / "site"
    california = [
        p
        for p in site.rglob("*")
        if p.suffix in (".html", ".atom", ".js", ".txt")
        and p.relative_to(site).parts[0] not in ("mi", "states", "snapshot")
    ]
    assert len(california) > 400
    for path in california:
        text = path.read_text(encoding="utf-8")
        assert not re.search(r"\b(this|next)\s+week\b", text, re.I), path
        if path.suffix == ".html":
            assert "data-ca-not-updating" in text, path
    home = (site / "index.html").read_text(encoding="utf-8")
    assert "December 7, 2026" in home  # the Pacific day of the last good read
    assert "not updating: week of 2026-12-06" in home
    assert 'content="Not updating since December 7, 2026. ' in home
    assert "data-ca-not-updating" in (site / "states/index.html").read_text()
    feed = next(site.glob("water/*/feed.ics")).read_bytes()
    assert b"not updating" in feed.replace(b"\r\n ", b"")
    assert all(len(line) <= 75 for line in feed.split(b"\r\n"))

    # Another state's pages are current and untouched.
    michigan = (site / "mi/index.html").read_text(encoding="utf-8")
    assert "data-ca-not-updating" not in michigan


def test_a_second_refusal_and_then_a_good_read(root: Path) -> None:
    _stale(root, write_site=False)
    assert _stale(root, write_site=False)["update_status"]["updating"] is False
    snap = _run(root, write_site=False)
    assert "update_status" not in snap
    assert _json(root / "ca_last_good.json")["checks"]["last_attempt_ok"]


def test_a_partial_export_falls_back_and_removes_nothing(
    root: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    short = tmp_path / "short.csv"
    short.write_text("\n".join(_export_lines()[:1000]), encoding="utf-8", newline="")
    history = (root / "history.json").read_bytes()
    snap = _run(root, fixture_export_path=str(short), write_site=False)
    assert "below the floor of 1000" in capsys.readouterr().err
    assert snap["update_status"]["updating"] is False
    assert (root / "history.json").read_bytes() == history


def test_without_a_last_good_read_the_run_is_still_refused(tmp_path: Path) -> None:
    """The negative control: the same stale page, no saved read."""
    with pytest.raises(fetch.StalePageError):
        _stale(tmp_path)
    assert list(tmp_path.iterdir()) == []


def test_a_saved_read_history_cannot_back_is_not_used(root: Path) -> None:
    saved = root / "ca_last_good.json"
    data = _json(saved)
    data["plant_count"] += 1
    saved.write_text(json.dumps(data), encoding="utf-8")
    with pytest.raises(ca_last_good.LastGoodError):
        _stale(root, write_site=False)


def test_the_committed_last_good_read_matches_the_committed_history() -> None:
    """The first publish after this lands falls back to this file if CDFW
    refuses, so it has to load."""
    last = ca_last_good.load(
        cli.DEFAULT_CA_LAST_GOOD_PATH,
        history=HistoryStore.load(cli.DEFAULT_HISTORY_PATH),
        aliases=AliasTable.load(cli.DEFAULT_ALIASES_PATH),
    )
    assert len(last.rows) >= parse.MIN_LIVE_FULL_WINDOW_ROWS
