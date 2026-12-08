"""California's last good read, kept so that a failed one stops nothing else
(ADR 0077).

A good run writes ``pipeline/data/ca_last_good.json``: what the page said
about itself and its pickers. The plant rows are not copied, because history
already holds them: the rows of that read are exactly the records still
``listed`` whose ``last_observed_at`` is its fetch time. A run whose
California read is refused rebuilds the same snapshot from those, marks it as
not updating, and writes nothing to history or the alias table.

Anything that does not add up raises ``LastGoodError`` and the run publishes
nothing, as before: a wrong "last good" copy is worse than an old site.
"""

from __future__ import annotations

import dataclasses
import datetime as dt
import json
from pathlib import Path
from typing import Any

from . import aliases as aliases_mod
from . import fetch as fetch_mod
from . import history as history_mod
from . import parse as parse_mod

SCHEMA = "cfpa-ca-last-good-v1"


class LastGoodError(RuntimeError):
    """The saved last good read cannot be used."""


def _iso_z(d: dt.datetime) -> str:
    return d.astimezone(dt.UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def _options(values: list[parse_mod.SelectOption]) -> list[list[str]]:
    return [[o.value, o.label] for o in values]


@dataclasses.dataclass(frozen=True, slots=True)
class LastGood:
    page: fetch_mod.FetchedPage
    rows: list[parse_mod.RawRow]
    water_options: list[parse_mod.SelectOption]
    county_options: list[parse_mod.SelectOption]
    region_county_options: list[parse_mod.SelectOption]
    # The whole file, to rewrite with the failed attempt on it.
    data: dict[str, Any]


def save(
    path: Path,
    *,
    page: fetch_mod.FetchedPage,
    observed: set[history_mod.RecordKey],
    rows: list[parse_mod.RawRow],
    water_options: list[parse_mod.SelectOption],
    county_options: list[parse_mod.SelectOption],
    region_county_options: list[parse_mod.SelectOption],
) -> None:
    fetched = _iso_z(page.fetched_at)
    counties = {r.cdfw_stock_id: list(r.counties) for r in rows}
    data = {
        "schema": SCHEMA,
        "source": {
            "url": page.url,
            "fetched_at": fetched,
            "stated_today": page.stated_today.isoformat(),
            "stated_period": {
                "start": page.stated_period_start.isoformat(),
                "end": page.stated_period_end.isoformat(),
            },
            "content_sha256": page.content_sha256,
        },
        "checks": {"last_attempt_at": fetched, "last_attempt_ok": True},
        "plant_count": len(observed),
        "water_counties": {str(k): counties[k] for k in sorted(counties)},
        "water_options": _options(water_options),
        "county_options": _options(county_options),
        "region_county_options": _options(region_county_options),
    }
    _write(path, data)


def _write(path: Path, data: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(data, indent=1, ensure_ascii=False) + "\n", encoding="utf-8"
    )


def mark_failed(path: Path, last_good: LastGood, attempted_at: dt.datetime) -> None:
    data = {
        **last_good.data,
        "checks": {
            "last_attempt_at": _iso_z(attempted_at),
            "last_attempt_ok": False,
        },
    }
    _write(path, data)


def load(
    path: Path,
    *,
    history: history_mod.HistoryStore,
    aliases: aliases_mod.AliasTable,
) -> LastGood:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        if data["schema"] != SCHEMA:
            raise LastGoodError(f"{path.name} has schema {data['schema']!r}")
        source = data["source"]
        fetched_at = dt.datetime.fromisoformat(
            source["fetched_at"].replace("Z", "+00:00")
        )
        page = fetch_mod.FetchedPage(
            html="",
            fetched_at=fetched_at,
            stated_today=dt.date.fromisoformat(source["stated_today"]),
            stated_period_start=dt.date.fromisoformat(source["stated_period"]["start"]),
            stated_period_end=dt.date.fromisoformat(source["stated_period"]["end"]),
            content_sha256=source["content_sha256"],
            url=source["url"],
            view=fetch_mod.TimePeriodView.NONE_CHECKED,
            view_labels=(),
        )
        names = {i: w.canonical_name for i, w in aliases.by_id.items()}
        counties = data["water_counties"]
        wanted = _iso_z(fetched_at)
        rows = [
            parse_mod.RawRow(
                week_start=r.week_start,
                week_end=r.week_end,
                cdfw_stock_id=r.cdfw_stock_id,
                water_name=names[r.cdfw_stock_id],
                counties=tuple(counties[str(r.cdfw_stock_id)]),
                species=r.species,
            )
            for r in sorted(history.records, key=lambda r: r.key())
            if r.status == "listed" and _iso_z(r.last_observed_at) == wanted
        ]
        if len(rows) != data["plant_count"]:
            raise LastGoodError(
                f"history holds {len(rows)} plants from the read of {wanted}, but "
                f"{path.name} recorded {data['plant_count']}"
            )

        def options(key: str) -> list[parse_mod.SelectOption]:
            return [parse_mod.SelectOption(value=v, label=lb) for v, lb in data[key]]

        return LastGood(
            page=page,
            rows=rows,
            water_options=options("water_options"),
            county_options=options("county_options"),
            region_county_options=options("region_county_options"),
            data=data,
        )
    except (OSError, ValueError, KeyError, TypeError) as exc:
        raise LastGoodError(f"{path.name} could not be used: {exc!r}") from exc
