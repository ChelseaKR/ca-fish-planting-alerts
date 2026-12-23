"""A hand-loaded file past the freshness allowance says so on its pages.

Tennessee's automated read has been refused since 2026-10-15, so its pages
show TWRA's published file, downloaded and loaded by hand (DECISIONS 0061).
On 2026-12-19 that file was 23 days old, and the hub and every water page
still listed next month's dates under only "downloaded 2026-11-25": the
download date read as current. Past the allowance the freshness job uses
(DECISIONS 0065, 7 days unless the state sets its own), the pages and
llms.txt now say plainly that the agency may have changed its schedule
since. The age is measured from the data (download time to the latest
check), never from the build's clock.
"""

from __future__ import annotations

import copy
import dataclasses
import datetime as dt
from pathlib import Path
from typing import Any

import pytest

from cfpa import site, site_states, snapshot_v2
from cfpa.freshness import DEFAULT_MAX_READ_AGE_DAYS
from cfpa.states import SOURCES
from cfpa.states.store import Checks, ManualFile, StateHistory

from .test_display_fixes import BASE, COMMITTED_TN, _text, _v1

OLD = "That file is more than 7 days old, so TWRA may have changed its schedule since then."

STATE: dict[str, Any] = {
    "code": "TN",
    "semantics": "schedule",
    "agency": {"short_name": "TWRA"},
    "source": {"read_method": "manual", "fetched_at": "2026-11-25T20:27:18Z"},
    "checks": {"last_attempt_at": "2026-12-19T01:19:41Z", "last_attempt_ok": False},
}


def _state(**changes: Any) -> dict[str, Any]:
    state = copy.deepcopy(STATE)
    for key, value in changes.items():
        part, field = key.split("__")
        state[part][field] = value
    return state


def test_tennessee_as_published_on_2026_12_19_says_its_file_is_old():
    assert SOURCES["TN"].max_read_age_days is None
    assert DEFAULT_MAX_READ_AGE_DAYS == 7
    assert site_states.manual_old_sentence(STATE) == OLD


@pytest.mark.parametrize(
    "checked",
    [
        "2026-11-26T20:27:18Z",  # a day after the download
        "2026-12-02T20:27:18Z",  # exactly the allowance: not yet past it
    ],
)
def test_no_sentence_while_the_file_is_within_the_allowance(checked: str):
    assert (
        site_states.manual_old_sentence(_state(checks__last_attempt_at=checked)) == ""
    )


def test_one_second_past_the_allowance_is_past_it():
    state = _state(checks__last_attempt_at="2026-12-02T20:27:19Z")
    assert site_states.manual_old_sentence(state) == OLD


def test_an_automated_read_never_gets_the_sentence():
    """An automated state's own failed-check words cover it (0063, 0071)."""
    state = _state(source__read_method="automated")
    assert site_states.manual_old_sentence(state) == ""


def test_a_report_state_says_report():
    state = copy.deepcopy(STATE)
    state["semantics"] = "report"
    assert site_states.manual_old_sentence(state) == (
        "That file is more than 7 days old, so TWRA may have changed its report "
        "since then."
    )


# ---- the built pages


DOWNLOADED = dt.datetime(2026, 11, 25, 20, 27, 18, tzinfo=dt.UTC)
CHECKED = dt.datetime(2026, 12, 19, 1, 19, 41, tzinfo=dt.UTC)


def _manual_history(checked: dt.datetime) -> StateHistory:
    """The frozen 2026-10-21 Tennessee history with a hand-loaded file on top,
    as `make import-tn-csv` leaves it, then a refused automated read."""
    history = StateHistory.load(COMMITTED_TN, "TN")
    checks: Checks = dataclasses.replace(
        history.checks,
        last_success_at=DOWNLOADED,
        last_attempt_at=checked,
        last_attempt_ok=False,
        manual_file=ManualFile(
            source="TWRA's downloadable CSV",
            source_url="https://www.tn.gov/twra/fishing/trout-information-stockings.html",
            file_name="Trout Fishing and Stockings in Tennessee.csv",
            sha256="0" * 64,
            rows=712,
            downloaded_at=DOWNLOADED,
            imported_at=DOWNLOADED,
        ),
    )
    return dataclasses.replace(history, checks=checks)


def _build(tmp_path: Path, checked: dt.datetime) -> Path:
    v1 = _v1(tmp_path)
    v2 = snapshot_v2.build_snapshot_v2(
        v1, [(SOURCES["TN"], _manual_history(checked))], generated_at=checked
    )
    state = next(s for s in v2["states"] if s["code"] == "TN")
    assert state["source"]["read_method"] == "manual"
    out = tmp_path / "site"
    site.build_site(v1, out, base_url=BASE, snapshot_v2=v2)
    return out


def _pages(out: Path) -> tuple[str, str, str]:
    hub = _text((out / "tn" / "index.html").read_text("utf-8"))
    water_path = sorted((out / "tn" / "water").glob("*/index.html"))[0]
    water = _text(water_path.read_text("utf-8"))
    llms = (out / "llms.txt").read_text("utf-8")
    return hub, water, llms


def test_the_hub_water_pages_and_llms_txt_say_the_file_is_old(tmp_path: Path):
    hub, water, llms = _pages(_build(tmp_path, CHECKED))
    for text in (hub, water, llms):
        assert "downloaded 2026-11-25" in text
        assert OLD in text
    # Said once per page, next to the download date, in bold on the pages.
    assert hub.count(OLD) == 1
    raw = (tmp_path / "site" / "tn" / "index.html").read_text("utf-8")
    assert f"<strong>{OLD}</strong>" in raw


def test_negative_control_a_file_inside_the_allowance_does_not(tmp_path: Path):
    hub, water, llms = _pages(_build(tmp_path, DOWNLOADED + dt.timedelta(days=3)))
    for text in (hub, water, llms):
        assert "downloaded 2026-11-25" in text
        assert "more than 7 days old" not in text
