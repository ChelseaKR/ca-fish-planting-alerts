"""County and state titles within what a result shows, a species description
that prints no zero, and the Lake Notice link on a water page.

The titles follow Search Console's US rows for the 90 days to 2026-12-17:
county pages were shown for "fresno trout plant" and "trout stocking fresno"
under titles of 74 to 91 characters. The Lake Notice link appears only on a
water in ``cfpa.lake_notice.MATCHES``; every other page says nothing about
algae, because having no link is not the same as having no advisory.

Each negative control doctors the checker's input, asserts the doctoring
changed it, and then asserts the checker flagged it.
"""

from __future__ import annotations

import datetime as dt
import html as htmllib
import re
from pathlib import Path
from typing import Any

import pytest

from cfpa import cli, lake_notice, site

FIXTURES = Path(__file__).parent / "fixtures"
FRESH = FIXTURES / "schedule-fresh-2026-09-13.html"
REPO = Path(__file__).resolve().parents[2]
BRAND = f" | {site.SITE_NAME}"


@pytest.fixture(scope="module")
def built(tmp_path_factory: pytest.TempPathFactory) -> tuple[Path, dict[str, Any]]:
    root = tmp_path_factory.mktemp("search-titles")
    snap = cli.run(
        fixture_path=str(FRESH),
        history_path=root / "history.json",
        aliases_path=root / "aliases.json",
        schema_path=REPO / "schema" / "snapshot.v1.json",
        site_out=root / "site",
        base_url="https://example.invalid/ca-fish-planting-alerts",
        fixture_fetched_at=dt.datetime(2026, 9, 13, 12, 0, tzinfo=dt.UTC),
        run_today=dt.date(2026, 9, 13),
        states_dir=root / "states",
        states_fetch=("TN", "MA", "MI", "NY"),
        states_fixtures=FIXTURES / "states",
    )
    return root / "site", snap


def _page(out: Path, rel: str) -> str:
    return (out / rel / "index.html").read_text(encoding="utf-8")


def _title(page: str) -> str:
    return htmllib.unescape(re.search(r"<title>([^<]+)</title>", page).group(1))


def _description(page: str) -> str:
    found = re.search(r'<meta name="description" content="([^"]+)">', page)
    return htmllib.unescape(found.group(1))


# ---- county titles


@pytest.mark.parametrize(
    ("county", "species", "expected"),
    [
        ("Fresno", "trout", "Fresno County trout plants & stocking schedule"),
        ("San Bernardino", "trout", "San Bernardino County trout stocking schedule"),
        ("San Luis Obispo", "trout", "San Luis Obispo County trout stocking schedule"),
        (
            "Los Angeles",
            "trout and catfish",
            "Los Angeles County fish stocking schedule",
        ),
    ],
)
def test_county_title_keeps_the_search_words_within_the_limit(
    county: str, species: str, expected: str
):
    title = site._county_title(county, species)
    assert title == expected + BRAND
    assert len(title) <= site.WATER_TITLE_MAX


def test_every_built_county_title_fits_and_is_unique(built):
    out, snap = built
    counties = sorted({c for w in snap["waters"] for c in w["counties"]})
    assert len(counties) > 10
    titles = [_title(_page(out, f"county/{site.county_slug(c)}")) for c in counties]
    assert problems_with(titles, site.WATER_TITLE_MAX) == []


def problems_with(titles: list[str], limit: int) -> list[str]:
    too_long = [t for t in titles if len(t) > limit]
    repeated = [t for t in set(titles) if titles.count(t) > 1]
    return too_long + repeated


def test_negative_control_the_title_check_rejects_a_long_and_a_repeated_title():
    good = ["Fresno County trout stocking schedule | Trout Truck"]
    assert problems_with(good, site.WATER_TITLE_MAX) == []
    long_one = [good[0].replace("trout", "trout and catfish planting and")]
    assert long_one != good
    assert problems_with(long_one, site.WATER_TITLE_MAX) == long_one
    assert problems_with(good * 2, site.WATER_TITLE_MAX) == good


# ---- state hubs


def test_state_hub_titles_and_descriptions_fit(built):
    out, _ = built
    titles = {seg: _title(_page(out, seg)) for seg in ("tn", "ma", "mi", "ny")}
    assert problems_with(list(titles.values()), site.WATER_TITLE_MAX) == []
    # The agency stays while it fits, and gives way before the state does.
    assert titles["ny"] == "New York trout stocking plan, from NYS DEC" + BRAND
    assert titles["mi"] == "Michigan trout stocking report, Michigan DNR" + BRAND
    assert titles["ma"] == "Massachusetts trout stocking report" + BRAND
    for seg in titles:
        desc = _description(_page(out, seg))
        assert len(desc) <= site.WATER_DESCRIPTION_MAX, desc
    # New York's full agency name ran the line to 175 characters.
    assert _description(_page(out, "ny")).startswith("Where NYS DEC has planned ")


# ---- species description


def test_species_counts_never_print_a_zero():
    assert site._species_counts(38, 0) == "38 waters scheduled this week"
    assert site._species_counts(1, 2) == "1 water scheduled this week and 2 next week"
    assert site._species_counts(0, 3) == "3 waters scheduled next week"


# ---- Lake Notice links


def _water(stock_id: int, name: str, county: str) -> dict[str, Any]:
    return {"cdfw_stock_id": stock_id, "name": name, "counties": [county]}


def test_link_for_a_matched_water_uses_lake_notices_name_and_address():
    assert lake_notice.link_for(_water(2848, "Ralphine Lake", "Sonoma")) == {
        "name": "Lake Ralphine",
        "url": "https://lakenotice.com/water/ca-sonoma-lake-ralphine/",
    }
    # A water in two counties matches on the one the table names.
    west_valley = {
        "cdfw_stock_id": 580,
        "name": "West Valley Reservoir",
        "counties": ["Lassen", "Modoc"],
    }
    assert lake_notice.link_for(west_valley) == {
        "name": "West Valley Reservoir",
        "url": "https://lakenotice.com/water/ca-modoc-west-valley-reservoir/",
    }


def test_link_for_is_none_without_a_match_or_after_a_rename():
    # Same name, another county: Plumas County's Big Bear Lake is not the
    # San Bernardino County lake the table pairs.
    assert lake_notice.link_for(_water(12247, "Big Bear Lake", "Plumas")) is None
    assert lake_notice.link_for(_water(2848, "Ralphine Reservoir", "Sonoma")) is None
    assert lake_notice.link_for(_water(2848, "Ralphine Lake", "Napa")) is None


def table_problems(matches: tuple[tuple[int, str, str, str], ...]) -> list[str]:
    """What breaks the exact-place rule in a match table."""
    problems = []
    for stock_id, name, _county, theirs in matches:
        swapped = f"Lake {name[: -len(' Lake')]}" if name.endswith(" Lake") else None
        if theirs not in (name, swapped):
            problems.append(f"{stock_id}: {theirs!r} is not {name!r}")
        if re.search(r"\b(Creek|River|Fork)$", name):
            problems.append(f"{stock_id}: {name!r} is a stream")
    ids = [m[0] for m in matches]
    pages = [(m[2], m[3]) for m in matches]
    if len(set(ids)) != len(ids) or len(set(pages)) != len(pages):
        problems.append("a water or a Lake Notice page is listed twice")
    return problems


def test_every_match_is_the_same_name_in_the_same_county():
    assert len(lake_notice.MATCHES) == 38
    assert table_problems(lake_notice.MATCHES) == []


def test_negative_control_the_table_check_rejects_a_near_match_and_a_stream():
    near = ((1, "Shadow Cliff Lake", "Alameda", "Shadow Cliffs Lake"),)
    stream = ((2, "Butte Creek", "Siskiyou", "Butte Creek"),)
    twice = (lake_notice.MATCHES[0], lake_notice.MATCHES[0])
    for doctored in (near, stream, twice):
        assert doctored != lake_notice.MATCHES
        assert table_problems(doctored)


def test_a_matched_water_page_has_one_link_and_others_say_nothing(built):
    out, snap = built
    linked = [w for w in snap["waters"] if lake_notice.link_for(w)]
    plain = [w for w in snap["waters"] if not lake_notice.link_for(w)]
    assert linked and plain
    for w in linked:
        link = lake_notice.link_for(w)
        page = _page(out, f"water/{w['slug']}")
        assert page.count("lakenotice.com") == 1
        assert (
            f'<dt>Toxic algae</dt><dd><a href="{link["url"]}">'
            f"Toxic algae advisories for {link['name']}</a> on Lake Notice, "
            "from the State Water Board's reports.</dd>"
        ) in page
    for w in plain:
        page = _page(out, f"water/{w['slug']}")
        assert "lakenotice.com" not in page
        assert "algae" not in page.lower()
