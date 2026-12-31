"""The bring list on a scheduled California water page (ADR 0081).

A water that CDFW's schedule lists this week or later swaps the fixed four
gear searches for four matched to that week: the species listed, still or
moving water, and the season the week starts in. The page's first screen
gains one in-page link to the list. Nothing else changes: same pages, same
count, same disclosure, same rel values, category searches and no product.

The unit tests read the tables; the page tests build the real site and a
winter and a catfish variant of its snapshot. Each negative control asserts
that its sabotage changed the page before it asserts the checker noticed.
"""

from __future__ import annotations

import copy
import datetime as dt
import json
import re
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, urlsplit

import pytest

from cfpa import cli, site
from cfpa.thin import is_thin

FIXTURES = Path(__file__).parent / "fixtures"
FRESH = FIXTURES / "schedule-fresh-2026-09-13.html"
SCHEMA_PATH = Path(__file__).resolve().parents[2] / "schema" / "snapshot.v1.json"
BASE_URL = "https://example.invalid/ca-fish-planting-alerts"
DISCLOSURE = "As an Amazon Associate I earn from qualifying purchases."
# The /gear/ guide's copy rules (test_site_gear_guide.py), plus claims of
# having tried an item, which this list never makes.
FORBIDDEN = re.compile(
    r"\b(only|first|best|top|cheap\w*|deal\w*|rated|unique\w*|stocked|"
    r"planted on|guarantee\w*|tested|tried|reviewed|recommend\w*|we use)\b|[$%★]",
    re.I,
)
BRITISH = re.compile(
    r"\b(colour|favour|flavour|neighbour|grey|metre|litre|centre)\w*", re.I
)
ALL_SETS: list[tuple[site.BringItem, ...]] = [
    *site.BRING_TROUT.values(),
    site.BRING_CATFISH,
    tuple(site.BRING_SEASON_ITEM.values()),
]


# ---- the tables


def test_every_entry_keeps_the_copy_rules() -> None:
    for entries in ALL_SETS:
        for label, terms, why in entries:
            text = f"{label} {terms} {why}"
            assert not FORBIDDEN.search(text), FORBIDDEN.search(text)
            assert not BRITISH.search(text), text
            assert why.endswith("."), why


def test_every_base_set_has_four_and_ends_with_the_net() -> None:
    for entries in (*site.BRING_TROUT.values(), site.BRING_CATFISH):
        assert len(entries) == len(site.GEAR_CATEGORIES)
        assert "landing net" in entries[-1][0].lower()


@pytest.mark.parametrize(
    ("week", "season"),
    [
        ("2026-11-01", "winter"),
        ("2026-12-13", "winter"),
        ("2027-02-28", "winter"),
        ("2027-03-07", "spring"),
        ("2027-05-30", "spring"),
        ("2026-06-07", "summer"),
        ("2026-09-27", "summer"),
        ("2026-10-04", ""),
    ],
)
def test_the_season_comes_from_the_month_the_week_starts_in(
    week: str, season: str
) -> None:
    found = site.bring_list(species={"Trout"}, kind="still", week_start=week)
    assert found is not None
    assert found["season"] == season
    labels = [g["label"] for g in found["links"]]
    base = [label for label, _, _ in site.BRING_TROUT["still"]]
    assert len(labels) == len(site.GEAR_CATEGORIES)
    if season:
        assert labels == [*base[:-1], site.BRING_SEASON_ITEM[season][0]]
        assert found["fits"].endswith(f" in {season}")
    else:
        # October: no season is guessed, and the fourth item stays.
        assert labels == base
        assert found["fits"] == "fishing for trout at a lake or pond"


def test_the_list_follows_the_species_and_the_kind_of_water() -> None:
    def first(species: set[str], kind: Any) -> tuple[str, str]:
        found = site.bring_list(species=species, kind=kind, week_start="2026-12-13")
        assert found is not None
        return found["links"][0]["label"], found["fits"]

    assert first({"Trout"}, "still") == (
        "Trout dough bait",
        "fishing for trout at a lake or pond in winter",
    )
    assert first({"Trout"}, "moving") == (
        "Trout spinners and spoons",
        "fishing for trout on a river or creek in winter",
    )
    assert first({"Trout"}, None) == ("Trout dough bait", "fishing for trout in winter")
    assert first({"Catfish"}, "still") == (
        "Catfish bait",
        "fishing for catfish at a lake or pond in winter",
    )
    # Trout decides when both are listed for the week.
    assert first({"Trout", "Catfish"}, "still")[0] == "Trout dough bait"


def test_a_species_with_no_entry_gets_no_list() -> None:
    for species in ({"Kokanee"}, {"Catfish", "Kokanee"}, set()):
        assert (
            site.bring_list(species=species, kind="still", week_start="2026-12-13")
            is None
        )


def test_every_link_is_a_tagged_amazon_search() -> None:
    for kind in ("still", "moving", None):
        for species in ({"Trout"}, {"Catfish"}):
            for week in ("2026-12-13", "2027-04-04", "2026-07-05", "2026-10-04"):
                found = site.bring_list(species=species, kind=kind, week_start=week)
                assert found is not None
                for g in found["links"]:
                    parts = urlsplit(g["url"])
                    assert (parts.scheme, parts.hostname, parts.path) == (
                        "https",
                        "www.amazon.com",
                        "/s",
                    )
                    query = parse_qs(parts.query)
                    assert set(query) == {"k", "tag"}
                    assert query["tag"] == [site.AMAZON_ASSOCIATE_TAG]


def _water(*plants: tuple[str, str, str]) -> dict[str, Any]:
    return {
        "name": "Example Lake",
        "plants": [
            {"week": {"start": start}, "species": species, "status": status}
            for start, species, status in plants
        ],
    }


def test_the_week_is_the_soonest_listed_one_from_this_week_on() -> None:
    def pick(*plants: tuple[str, str, str]) -> dict[str, Any] | None:
        return site.water_bring_list(_water(*plants), source_week_start="2026-12-13")

    this_week = pick(
        ("2026-12-06", "Trout", "listed"),
        ("2026-12-13", "Trout", "listed"),
        ("2027-03-07", "Trout", "listed"),
    )
    assert this_week and this_week["week"] == "2026-12-13" and this_week["this_week"]
    later = pick(("2026-12-06", "Trout", "listed"), ("2027-03-07", "Trout", "listed"))
    assert later and later["week"] == "2027-03-07" and not later["this_week"]
    assert later["season"] == "spring"
    # A past week alone, or a week CDFW took off its schedule, is no trip.
    assert pick(("2026-12-06", "Trout", "listed")) is None
    assert pick(("2026-12-13", "Trout", "removed")) is None
    # The species is the one listed for that week, not the water's record.
    mixed = pick(("2026-06-07", "Catfish", "listed"), ("2026-12-13", "Trout", "listed"))
    assert mixed and mixed["fish"] == "trout"


# ---- the pages


def _build(root: Path) -> Path:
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
    )
    return out


@pytest.fixture(scope="module")
def built(tmp_path_factory: pytest.TempPathFactory) -> Path:
    return _build(tmp_path_factory.mktemp("bring"))


def _snapshot(out: Path) -> dict[str, Any]:
    snap: dict[str, Any] = json.loads(
        (out / "snapshot" / "v1.json").read_text(encoding="utf-8")
    )
    return snap


def _page(out: Path, w: dict[str, Any]) -> str:
    return (out / "water" / w["slug"] / "index.html").read_text(encoding="utf-8")


def _block(html: str) -> str:
    m = re.search(r'<section class="gear".*?</section>', html, re.S)
    assert m
    return m.group(0)


def _labels(html: str) -> list[str]:
    return re.findall(r'data-ga-type="amazon_search">([^<]+)</a>', _block(html))


def _text(html: str) -> str:
    plain = re.sub(r"<[^>]+>", " ", html).replace("&#39;", "'")
    return re.sub(r"\s+", " ", plain)


def _jump_problems(html: str) -> list[str]:
    """What is wrong with a page's in-page link to its bring list."""
    m = re.search(r'<p class="bring-jump" id="bring-jump">(.*?)</p>', html, re.S)
    if not m:
        return ["no jump link"]
    problems = []
    href = re.search(r'<a href="([^"]+)"', m.group(1))
    if not href or href.group(1) != "#gear-heading":
        problems.append("the jump link does not point at the list")
    if html.count('id="gear-heading"') != 1:
        problems.append("the jump link's target is missing or repeated")
    if "affiliate links to Amazon" not in m.group(1):
        problems.append("the jump link does not say the links are affiliate links")
    if (
        re.search(r"https?://", m.group(1), re.I)
        or "amazon" in m.group(1).lower()
        or "rel=" in m.group(1)
    ):
        problems.append("the jump link is itself an outside link")
    calendar = html.find('class="calendar-subscribe')
    if not 0 <= calendar < m.start() < html.find('<section class="gear"'):
        problems.append("the jump link is not between the calendar box and the list")
    return problems


def test_the_fixture_site_has_both_kinds_of_water_page(built: Path) -> None:
    """The page checks below can fail only if both kinds exist."""
    snap = _snapshot(built)
    week = snap["source_week"]["start"]
    kinds = {
        bool(site.water_bring_list(w, source_week_start=week))
        for w in snap["waters"]
        if not is_thin(w["plants"], f"/water/{w['slug']}/")
    }
    assert kinds == {True, False}


def test_a_scheduled_water_page_carries_the_list_and_the_jump_link(
    built: Path,
) -> None:
    snap = _snapshot(built)
    week = snap["source_week"]["start"]
    for w in snap["waters"]:
        html = _page(built, w)
        bring = site.water_bring_list(w, source_week_start=week)
        if is_thin(w["plants"], f"/water/{w['slug']}/"):
            # A thin page has no gear block (DECISIONS 0041), so no list.
            assert 'id="bring-jump"' not in html and "gear-heading" not in html
        elif bring:
            assert _jump_problems(html) == [], w["slug"]
            assert _labels(html) == [g["label"] for g in bring["links"]]
            block = _text(_block(html))
            assert f"What to bring to {w['name']}" in block
            assert f"the week of {bring['week']}" in block
            assert "Plants are subject to change." in block
            assert f"This short list is for {bring['fits']}." in block
            for g in bring["links"]:
                assert g["why"] in block
            assert DISCLOSURE in block
            assert not FORBIDDEN.search(block), FORBIDDEN.search(block)
            # The disclosure still comes before the first link.
            raw = _block(html)
            assert raw.find(DISCLOSURE) < raw.find('rel="sponsored')
        else:
            assert 'id="bring-jump"' not in html
            assert "Gear for this water" in html
            assert "What to bring to" not in _block(html)


def test_a_page_with_the_list_changes_at_the_weekly_rollover(built: Path) -> None:
    """The list's words depend on the current week, so the page's lastmod
    must count the rollover (DECISIONS 0040: no page changes while its
    lastmod says it did not)."""
    snap = _snapshot(built)
    week = snap["source_week"]["start"]
    checked = 0
    for w in snap["waters"]:
        if site.water_bring_list(w, source_week_start=week):
            assert site._rollover_sensitive(w, source_week_start=week)
            assert site._water_data_lastmod(w, source_week_start=week) >= week
            checked += 1
    assert checked > 0


def _variant(
    built: Path, out: Path, *, week: str, slug: str, species: str
) -> tuple[dict[str, Any], str]:
    """The fixture snapshot with its current week moved to ``week`` and the
    water ``slug`` listed for that week with ``species``, built into ``out``.
    Returns that water and its page."""
    snap = copy.deepcopy(_snapshot(built))
    start = dt.date.fromisoformat(week)
    end = (start + dt.timedelta(days=6)).isoformat()
    period = {"start": week, "end": end, "label": f"week of {week}"}
    snap["source_week"] = {**snap["source_week"], **period}
    w = next(w for w in snap["waters"] if w["slug"] == slug)
    w["plants"].append({**w["plants"][-1], "week": period, "species": species})
    site.build_site(snap, out, base_url=BASE_URL)
    return w, _page(out, w)


def test_a_still_water_scheduled_in_december_gets_the_winter_four(
    built: Path, tmp_path: Path
) -> None:
    w, html = _variant(
        built, tmp_path / "w", week="2026-12-13", slug="legg-lakes", species="Trout"
    )
    assert _labels(html) == [
        "Trout dough bait",
        "Fishing bobbers",
        "Trout rod and reel combo",
        "Insulated fishing gloves",
    ]
    block = _text(_block(html))
    assert (
        f"{w['name']} is on CDFW's schedule this week, the week of 2026-12-13. "
        "Plants are subject to change. This short list is for fishing for trout "
        "at a lake or pond in winter. These links search Amazon for common trout "
        "gear."
    ) in block
    assert _jump_problems(html) == []


def test_a_catfish_week_gets_the_catfish_four_and_never_says_trout_gear(
    built: Path, tmp_path: Path
) -> None:
    _, html = _variant(
        built, tmp_path / "c", week="2026-07-05", slug="legg-lakes", species="Catfish"
    )
    assert _labels(html) == [
        "Catfish bait",
        "Circle hooks",
        "Catfish rod and reel combos",
        "Polarized sunglasses",
    ]
    block = _text(_block(html))
    assert "for fishing for catfish at a lake or pond in summer." in block
    assert "common catfish gear" in block
    assert "trout gear" not in block


def test_control_a_jump_link_without_the_affiliate_words_is_noticed(
    built: Path, tmp_path: Path
) -> None:
    _, html = _variant(
        built, tmp_path / "s", week="2026-12-13", slug="legg-lakes", species="Trout"
    )
    assert _jump_problems(html) == []
    for old, new in (
        (" Its links are affiliate links to Amazon.", ""),
        ('<a href="#gear-heading">What to bring', '<a href="#gear">What to bring'),
        ('<h2 id="gear-heading">', "<h2>"),
    ):
        sabotaged = html.replace(old, new)
        assert sabotaged != html, old  # the sabotage applied
        assert _jump_problems(sabotaged), old
