"""California is not updating: say so, and stop saying "this week"
(ADR 0077).

When a run cannot read CDFW, California is published from its last good read.
The pages are built as usual from that data and then marked here, in one place,
so no California page can be missed: a notice on every page, calendar and
feed, and every "this week" and "next week" replaced by the dated week it
meant. Other states' pages are left alone; theirs are current.
"""

from __future__ import annotations

import datetime as dt
import re
from collections.abc import Iterable
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

from . import ics as ics_mod

CDFW_URL = "https://nrm.dfg.ca.gov/FishPlants/PublicPlantSearch"
_MAIN_TAG = re.compile(r"<main\b[^>]*>")
# What a search result or a shared link shows, where the notice is not seen.
_DESCRIPTION_TAG = re.compile(
    r'<meta (?:name|property)="(?:description|og:description|twitter:description)" '
    r'content="'
)


def _long_date(moment: str) -> str:
    """The Pacific date of a UTC timestamp: "December 3, 2026"."""
    when = dt.datetime.fromisoformat(moment.replace("Z", "+00:00"))
    day = when.astimezone(ZoneInfo("America/Los_Angeles")).date()
    return f"{day:%B} {day.day}, {day.year}"


def _iso_z(d: dt.datetime) -> str:
    return d.astimezone(dt.UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def update_status(*, last_good: dt.datetime, attempted: dt.datetime) -> dict[str, Any]:
    """The snapshot's ``update_status``, present only while not updating."""
    good = _iso_z(last_good)
    return {
        "updating": False,
        "last_good_fetch_at": good,
        "last_attempt_at": _iso_z(attempted),
        "notice": (
            "California's schedule is not updating. It was last read from CDFW "
            f"on {_long_date(good)}, and CDFW may have changed it since."
        ),
    }


def _replacements(this_week: str, next_week: str) -> list[tuple[re.Pattern[str], str]]:
    """In order: the special sentences first, then the bare words."""
    this = f"the week of {this_week}"
    after = f"the week of {next_week}"
    both = f"weeks of {this_week}"
    rules: list[tuple[str, str]] = [
        # Here "this week" is the table row's own week.
        (r"listed this week earlier", "listed that week earlier"),
        (r">This week</a>", ">Schedule</a>"),
        (
            r"This week's California trout planting schedule:",
            "California trout planting schedule, not updating:",
        ),
        (r"This week and next\b", f"The {both} and {next_week}"),
        (r"this week and next\b", f"the {both} and {next_week}"),
        (r"this week or next\b", f"the {both} or {next_week}"),
        # "Scheduled this week: week of X" and "this week, the week of X"
        # would otherwise name the week twice.
        (r"(?<=Scheduled) (?:this|next) week: (?=week of )", " the "),
        (r"This week, (?:the )?(?=week of )", "The "),
        (r"this week, (?:the )?(?=week of )", "the "),
        (r"Next week, (?:the )?(?=week of )", "The "),
        (r"next week, (?:the )?(?=week of )", "the "),
        (r"This week\b", this[0].upper() + this[1:]),
        (r"this week\b", this),
        (r"Next week\b", after[0].upper() + after[1:]),
        (r"next week\b", after),
    ]
    # The templates wrap lines, so any run of space matches a space.
    return [(re.compile(p.replace(" ", r"\s+")), r) for p, r in rules]


def _redate(text: str, rules: list[tuple[re.Pattern[str], str]]) -> str:
    for pattern, replacement in rules:
        text = pattern.sub(replacement, text)
    return text


def _banner(notice: str) -> str:
    return (
        '\n<div class="tt-card" role="note" data-ca-not-updating>\n'
        f"  <p><strong>{notice.replace(chr(39), '&#39;')}</strong> "
        f'<a href="{CDFW_URL}">Check CDFW&#39;s own schedule</a> before you go.</p>\n'
        "</div>"
    )


def _mark_ics(text: str, notice: str) -> str:
    """The notice at the front of the calendar's and each event's
    description, refolded."""
    unfolded = text.replace("\r\n ", "")
    lines = []
    for line in unfolded.split("\r\n"):
        name, sep, value = line.partition(":")
        if sep and name in ("X-WR-CALDESC", "DESCRIPTION"):
            line = ics_mod.fold(f"{name}:{ics_mod.escape(notice)} {value}")
        elif line:
            line = ics_mod.fold(line)
        lines.append(line)
    return "\r\n".join(lines)


def _mark(
    relative: Path,
    text: str,
    *,
    notice: str,
    since: str,
    rules: list[tuple[re.Pattern[str], str]],
) -> str:
    """One California file's text, marked."""

    def with_banner(page: str) -> str:
        return _MAIN_TAG.sub(lambda m: m[0] + _banner(notice), page, count=1)

    if relative.suffix == ".ics":
        return _mark_ics(text, notice)
    if relative.parts[0] == "states":
        # The list of states: its words are about all of them.
        return with_banner(text)
    text = _redate(text, rules)
    if relative.suffix == ".html":
        text = _DESCRIPTION_TAG.sub(
            lambda m: f"{m[0]}Not updating since {since}. ", text
        )
        return with_banner(text)
    if relative.suffix == ".atom":
        return text.replace("</title>", f" (not updating since {since})</title>", 1)
    if relative.as_posix() == "llms.txt":
        return f"{text}\n{notice}\n"
    return text


def mark_not_updating(
    out_dir: Path, snapshot: dict[str, Any], *, other_state_dirs: Iterable[str]
) -> None:
    """Mark every California file under ``out_dir``. The snapshot files and
    the open data files carry their own dates and are not touched."""
    status = snapshot["update_status"]
    week = dt.date.fromisoformat(snapshot["source_week"]["start"])
    rules = _replacements(week.isoformat(), (week + dt.timedelta(days=7)).isoformat())
    skip = {*other_state_dirs, "snapshot"}
    since = _long_date(status["last_good_fetch_at"])
    for path in sorted(out_dir.rglob("*")):
        relative = path.relative_to(out_dir)
        if (
            not path.is_file()
            or relative.suffix not in (".html", ".atom", ".ics", ".txt", ".js")
            or relative.parts[0] in skip
            or relative.parts[:2] == ("data", "v1")
        ):
            continue
        text = path.read_bytes().decode("utf-8")
        marked = _mark(
            relative,
            text,
            notice=status["notice"],
            since=since,
            rules=rules,
        )
        if marked != text:
            path.write_bytes(marked.encode("utf-8"))
