"""Reviewed search names on water pages.

``pipeline/data/water_search_names.json`` ties a name people search with
("Lake Skinner") to one CDFW stock id. These tests pin that the committed
table loads and still matches CDFW's names, that a page says "also known as"
exactly the table's names and nothing else, that the title and h1 keep
CDFW's name, and that a CDFW rename drops the claim.

Each negative control builds a doctored input, asserts the doctoring changed
it, and then asserts the check caught it.
"""

from __future__ import annotations

import datetime as dt
import html as htmllib
import json
import re
from pathlib import Path
from typing import Any

import pytest

from cfpa import cli, site
from cfpa import search_names as sn

FIXTURES = Path(__file__).parent / "fixtures"
FRESH = FIXTURES / "schedule-fresh-2026-09-13.html"
SCHEMA_PATH = Path(__file__).resolve().parents[2] / "schema" / "snapshot.v1.json"
ALIASES_PATH = cli.PIPELINE_DIR / "data" / "aliases.json"


# ---- the committed table


def test_committed_table_loads_and_holds_the_eight_reviewed_waters():
    table = sn.load_search_names(cli.DEFAULT_SEARCH_NAMES_PATH)
    assert {k: v.names for k, v in table.items()} == {
        7564: ("Lake Skinner",),
        6967: ("Mojave Narrows",),
        7379: ("Rancho Jurupa Park",),
        7115: ("Hansen Dam",),
        6898: ("Apollo Park",),
        28309: ("Elk Grove Pond",),
        27449: ("Prado Park", "Prado Regional Park"),
        501475: ("North Fork Middle Fork Tule River",),
    }


def test_committed_table_matches_cdfws_current_names():
    """Every entry's cdfw_name is the canonical name the pipeline holds for
    that stock id today; a mismatch would silently hide the names."""
    table = sn.load_search_names(cli.DEFAULT_SEARCH_NAMES_PATH)
    canonical = {
        w["cdfw_stock_id"]: w["canonical_name"]
        for w in json.loads(ALIASES_PATH.read_text(encoding="utf-8"))["waters"]
    }
    for stock_id, entry in table.items():
        assert canonical.get(stock_id) == entry.cdfw_name, stock_id


def _write(tmp_path: Path, waters: list[dict[str, Any]], schema: str = sn.SCHEMA):
    p = tmp_path / "names.json"
    p.write_text(json.dumps({"schema": schema, "waters": waters}), encoding="utf-8")
    return p


GOOD = {"cdfw_stock_id": 1, "cdfw_name": "X Lake", "search_names": ["Lake X"]}


def test_loader_accepts_a_good_entry(tmp_path):
    assert sn.load_search_names(_write(tmp_path, [GOOD])) == {
        1: sn.SearchNames("X Lake", ("Lake X",))
    }


@pytest.mark.parametrize(
    ("waters", "schema", "message"),
    [
        ([GOOD], "cfpa-water-search-names-v0", "schema"),
        ([GOOD, GOOD], sn.SCHEMA, "twice"),
        ([{**GOOD, "search_names": []}], sn.SCHEMA, "empty"),
        ([{**GOOD, "search_names": [" "]}], sn.SCHEMA, "empty"),
        ([{**GOOD, "search_names": ["Lake X", "lake x"]}], sn.SCHEMA, "repeats"),
        ([{**GOOD, "search_names": ["x lake"]}], sn.SCHEMA, "CDFW name"),
        ([{**GOOD, "cdfw_stock_id": "1"}], sn.SCHEMA, "integer"),
    ],
)
def test_loader_refuses_a_bad_table(tmp_path, waters, schema, message):
    assert waters != [GOOD] or schema != sn.SCHEMA
    with pytest.raises(ValueError, match=message):
        sn.load_search_names(_write(tmp_path, waters, schema))


def test_names_for_needs_the_reviewed_cdfw_name():
    table = {1: sn.SearchNames("X Lake", ("Lake X",))}
    assert sn.names_for(table, 1, "X Lake") == ("Lake X",)
    assert sn.names_for(table, 1, "X Reservoir") == ()
    assert sn.names_for(table, 2, "X Lake") == ()
    assert sn.names_for(None, 1, "X Lake") == ()


@pytest.mark.parametrize(
    ("names", "expected"),
    [
        ((), ""),
        (("A",), "A"),
        (("A", "B"), "A or B"),
        (("A", "B", "C"), "A, B, or C"),
    ],
)
def test_joined(names, expected):
    assert sn.joined(names) == expected


# ---- the built pages


def _build(root: Path, names_path: Path | None) -> dict[str, dict[str, str]]:
    root.mkdir(parents=True, exist_ok=True)
    snap = cli.run(
        fixture_path=str(FRESH),
        history_path=root / "history.json",
        aliases_path=root / "aliases.json",
        schema_path=SCHEMA_PATH,
        site_out=root / "site",
        base_url="https://example.invalid/ca-fish-planting-alerts",
        fixture_fetched_at=dt.datetime(2026, 9, 13, 12, 0, tzinfo=dt.UTC),
        run_today=dt.date(2026, 9, 13),
        search_names_path=names_path,
    )
    pages: dict[str, dict[str, str]] = {}
    for w in snap["waters"]:
        page = (root / "site" / "water" / w["slug"] / "index.html").read_text(
            encoding="utf-8"
        )
        lede = re.search(r'<p class="lede">(.*?)</p>', page, re.S).group(1)
        pages[w["slug"]] = {
            "stock_id": str(w["cdfw_stock_id"]),
            "name": w["name"],
            "title": htmllib.unescape(re.search(r"<title>([^<]+)</title>", page)[1]),
            "h1": htmllib.unescape(re.search(r"<h1>([^<]+)</h1>", page)[1]),
            "description": htmllib.unescape(
                re.search(r'<meta name="description" content="([^"]+)">', page)[1]
            ),
            "lede": " ".join(htmllib.unescape(lede).split()),
        }
    return pages


AKA = re.compile(r"[Aa]lso known as ([^.]+)\.")


def _claims(pages: dict[str, dict[str, str]]) -> dict[str, set[str]]:
    """slug -> every "also known as" name its lede or description states."""
    out: dict[str, set[str]] = {}
    for slug, p in pages.items():
        found = AKA.findall(p["lede"]) + AKA.findall(p["description"])
        if found:
            out[slug] = set(found)
    return out


@pytest.fixture(scope="module")
def fixture_names(tmp_path_factory: pytest.TempPathFactory):
    """The fixture has none of the eight reviewed waters, so the build test
    names two waters it does have, by their real stock ids and names."""
    root = tmp_path_factory.mktemp("search-names")
    plain = _build(root / "plain", None)
    first, second = sorted(plain.values(), key=lambda p: int(p["stock_id"]))[:2]
    waters = [
        {
            "cdfw_stock_id": int(first["stock_id"]),
            "cdfw_name": first["name"],
            "search_names": ["Test Name One"],
        },
        {
            "cdfw_stock_id": int(second["stock_id"]),
            # Reviewed against a name CDFW no longer uses: must not show.
            "cdfw_name": second["name"] + " Renamed",
            "search_names": ["Test Name Two"],
        },
    ]
    path = root / "names.json"
    path.write_text(json.dumps({"schema": sn.SCHEMA, "waters": waters}))
    named = _build(root / "named", path)
    return plain, named, first["stock_id"], second["stock_id"]


def test_without_a_table_no_page_claims_another_name(fixture_names):
    plain, _, _, _ = fixture_names
    assert _claims(plain) == {}


def test_a_page_claims_exactly_the_tables_names(fixture_names):
    plain, named, first, _ = fixture_names
    claims = _claims(named)
    assert set(claims) == {s for s, p in named.items() if p["stock_id"] == first}
    for slug in claims:
        p = named[slug]
        assert claims[slug] == {"Test Name One"}
        assert "It is also known as Test Name One." in p["lede"]
        assert "Also known as Test Name One." in p["description"]
        assert len(p["description"]) <= site.WATER_DESCRIPTION_MAX
        # CDFW's name stays the page's name.
        assert p["title"] == plain[slug]["title"]
        assert p["h1"] == plain[slug]["h1"]
        assert "Test Name One" not in p["title"] + p["h1"]


def test_a_renamed_water_drops_the_claim(fixture_names):
    _, named, _, second = fixture_names
    for p in named.values():
        if p["stock_id"] == second:
            assert "Test Name Two" not in p["lede"] + p["description"]


def test_claim_checker_catches_a_doctored_page(fixture_names):
    """Negative control: a page that states a name the table lacks is seen."""
    plain, _, _, _ = fixture_names
    slug = next(iter(plain))
    doctored = {
        slug: {**plain[slug], "lede": plain[slug]["lede"] + " Also known as Nope."}
    }
    assert doctored[slug] != plain[slug]
    assert _claims(doctored) == {slug: {"Nope"}}


# ---- the builders on their own


def _view(**kw: Any) -> dict[str, Any]:
    base: dict[str, Any] = {
        "name": "Skinner Lake",
        "place": "Skinner Lake (Riverside County)",
        "search_place": "Skinner Lake (Riverside County)",
        "shared_name": False,
        "species": "trout",
        "this_week": False,
        "next_listed_label": "",
        "last_listed_label": "week of 2026-04-05",
        "listed_week_count": 5,
        "usgs_name": "",
        "also_known_as": "Lake Skinner",
    }
    base.update(kw)
    return base


def test_description_puts_the_search_name_after_the_schedule():
    assert site._water_description(_view(), source_week_label="week of 2026-10-18") == (
        "Skinner Lake (Riverside County) trout stocking schedule: last scheduled "
        "the week of 2026-04-05. Also known as Lake Skinner. CDFW planting "
        "history."
    )


def test_description_leaves_out_a_search_name_that_does_not_fit():
    long_aka = "A Very Long Name " * 6
    desc = site._water_description(
        _view(also_known_as=long_aka.strip()), source_week_label="week of 2026-10-18"
    )
    assert "Also known as" not in desc
    assert len(desc) <= site.WATER_DESCRIPTION_MAX


def test_title_keeps_cdfws_name():
    assert site._water_title(_view()) == site._water_title(_view(also_known_as=""))


# ---- the committed table on the 2026-12-07 schedule, which lists all eight

EXPORT_PAGE = FIXTURES / "schedule-page-2026-12-07.html"
EXPORT = FIXTURES / "schedule-export-2026-12-07.csv"


@pytest.fixture(scope="module")
def december(tmp_path_factory: pytest.TempPathFactory) -> dict[str, dict[str, str]]:
    root = tmp_path_factory.mktemp("search-names-december")
    snap = cli.run(
        fixture_path=str(EXPORT_PAGE),
        fixture_export_path=str(EXPORT),
        fixture_fetched_at=dt.datetime(2026, 12, 8, 3, 11, 8, tzinfo=dt.UTC),
        run_today=dt.date(2026, 12, 8),
        history_path=root / "history.json",
        aliases_path=root / "aliases.json",
        schema_path=cli.DEFAULT_SCHEMA_PATH,
        site_out=root / "site",
        base_url="https://trouttruck.com",
        ca_last_good_path=root / "ca_last_good.json",
    )
    pages: dict[str, dict[str, str]] = {}
    for w in snap["waters"]:
        page = (root / "site" / "water" / w["slug"] / "index.html").read_text(
            encoding="utf-8"
        )
        lede = re.search(r'<p class="lede">(.*?)</p>', page, re.S).group(1)
        pages[w["slug"]] = {
            "stock_id": str(w["cdfw_stock_id"]),
            "name": w["name"],
            "title": htmllib.unescape(re.search(r"<title>([^<]+)</title>", page)[1]),
            "h1": htmllib.unescape(re.search(r"<h1>([^<]+)</h1>", page)[1]),
            "description": htmllib.unescape(
                re.search(r'<meta name="description" content="([^"]+)">', page)[1]
            ),
            "lede": " ".join(htmllib.unescape(lede).split()),
        }
    return pages


def test_the_eight_pages_state_their_reviewed_names_and_no_other_page_does(
    december,
):
    table = sn.load_search_names(cli.DEFAULT_SEARCH_NAMES_PATH)
    expected = {
        slug: {sn.joined(table[int(p["stock_id"])].names)}
        for slug, p in december.items()
        if int(p["stock_id"]) in table
    }
    assert len(expected) == len(table) == 8
    assert _claims(december) == expected
    for slug in expected:
        p = december[slug]
        aka = sn.joined(table[int(p["stock_id"])].names)
        assert f"It is also known as {aka}." in p["lede"], slug
        # The description carries the name when it fits within the limit;
        # the Tule River reach's long CDFW name leaves no room on this date.
        sentence = f" Also known as {aka}."
        if sentence not in p["description"]:
            head = p["description"].split(" CDFW planting history")[0]
            assert len(head) + len(sentence) > site.WATER_DESCRIPTION_MAX, slug
        assert p["title"].startswith(p["name"]), slug
