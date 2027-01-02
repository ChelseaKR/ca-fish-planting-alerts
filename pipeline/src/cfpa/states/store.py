"""One state's append-only history: ``pipeline/data/states/<code>.json``.

The same rules as California's ``history.json`` (docs/DECISIONS.md 0005):
a record, once written, is never deleted, and its identity and
``first_observed_at`` never change. Only ``status``, ``count`` and
``last_observed_at`` may. A failed or refused fetch writes the attempt to
``checks`` and nothing else, so the last good data stays published and the
app can say when it was last checked.

Identity is ``(water_id, period start, precision, species)``. A Tennessee
"TBD 12/2026" month that later becomes "12/9/2026" is two records: the month
(which then reads as removed from the schedule) and the day.

A Michigan row the DNR revises can change its identity too: adding a site
changes the water id. The old record stays in history, marked ``withdrawn``
(see ``merge``), and the snapshot leaves it out, so one stocking is not
shown twice.
"""

from __future__ import annotations

import dataclasses
import datetime as dt
import json
from pathlib import Path
from typing import Any

from .base import ParsedFeed, Period, StateSource, WaterMeta

RecordKey = tuple[str, str, str, str]

# More newly withdrawn records than this in one whole-file fetch looks like a
# truncated or reshaped file, not the DNR's routine revisions (2 rows on
# 2026-10-30, out of about 3,400), and the fetch is refused: the last good
# data stays published and the failure is logged in ``checks``.
MAX_NEWLY_WITHDRAWN = 25


class StateHistoryError(RuntimeError):
    """A write would drop or alter a recorded observation. Nothing written."""


def _iso_z(d: dt.datetime) -> str:
    return d.astimezone(dt.UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def _parse_dt(s: str) -> dt.datetime:
    return dt.datetime.fromisoformat(s.replace("Z", "+00:00"))


@dataclasses.dataclass(frozen=True, slots=True)
class StateRecord:
    water_id: str
    period: Period
    species: str
    status: str  # "listed" | "removed" | "reported" | "withdrawn"
    count: int | None
    first_observed_at: dt.datetime
    last_observed_at: dt.datetime

    def key(self) -> RecordKey:
        return (
            self.water_id,
            self.period.start.isoformat(),
            self.period.precision,
            self.species,
        )

    def to_json(self) -> dict[str, Any]:
        return {
            "water_id": self.water_id,
            "period": {
                "precision": self.period.precision,
                "start": self.period.start.isoformat(),
                "end": self.period.end.isoformat(),
                **({"text": self.period.text} if self.period.text else {}),
            },
            "species": self.species,
            "status": self.status,
            "count": self.count,
            "first_observed_at": _iso_z(self.first_observed_at),
            "last_observed_at": _iso_z(self.last_observed_at),
        }

    @classmethod
    def from_json(cls, d: dict[str, Any]) -> StateRecord:
        return cls(
            water_id=d["water_id"],
            period=Period.from_json(d["period"]),
            species=d["species"],
            status=d["status"],
            count=d.get("count"),
            first_observed_at=_parse_dt(d["first_observed_at"]),
            last_observed_at=_parse_dt(d["last_observed_at"]),
        )


@dataclasses.dataclass(frozen=True, slots=True)
class ManualFile:
    """The agency file a person downloaded and loaded by hand
    (``cfpa.import_tn_csv``, DECISIONS 0061), when the newest data came from
    one. ``downloaded_at`` is also ``Checks.last_success_at``."""

    source: str  # what the file is, for example "TWRA's downloadable CSV"
    source_url: str  # the agency page it was downloaded from
    file_name: str
    sha256: str
    rows: int
    downloaded_at: dt.datetime
    imported_at: dt.datetime

    def to_json(self) -> dict[str, Any]:
        return {
            "source": self.source,
            "source_url": self.source_url,
            "file_name": self.file_name,
            "sha256": self.sha256,
            "rows": self.rows,
            "downloaded_at": _iso_z(self.downloaded_at),
            "imported_at": _iso_z(self.imported_at),
        }

    @classmethod
    def from_json(cls, d: dict[str, Any]) -> ManualFile:
        return cls(
            source=d["source"],
            source_url=d["source_url"],
            file_name=d["file_name"],
            sha256=d["sha256"],
            rows=int(d["rows"]),
            downloaded_at=_parse_dt(d["downloaded_at"]),
            imported_at=_parse_dt(d["imported_at"]),
        )


@dataclasses.dataclass(frozen=True, slots=True)
class StaleCopy:
    """The latest attempt failed because the host flagged its own copy of
    the agency's data stale (Hub, Massachusetts: DECISIONS 0063), and what
    the host's metadata said about the agency's layer on that attempt
    (DECISIONS 0071). ``checked_at`` is that attempt's time; a later attempt
    of any other outcome clears the whole object. ``copy_record_count`` is
    how many records the last good read had: the copy the site still shows.
    """

    checked_at: dt.datetime
    source_last_edit_at: dt.datetime | None
    source_record_count: int | None
    copy_record_count: int
    metadata_retired: bool = False

    def to_json(self) -> dict[str, Any]:
        out: dict[str, Any] = {
            "checked_at": _iso_z(self.checked_at),
            "source_last_edit_at": _iso_z(self.source_last_edit_at)
            if self.source_last_edit_at
            else None,
            "source_record_count": self.source_record_count,
            "copy_record_count": self.copy_record_count,
        }
        if self.metadata_retired:
            out["metadata_retired"] = True
        return out

    @classmethod
    def from_json(cls, d: dict[str, Any]) -> StaleCopy:
        edited = d.get("source_last_edit_at")
        count = d.get("source_record_count")
        retired = d.get("metadata_retired")
        return cls(
            checked_at=_parse_dt(d["checked_at"]),
            source_last_edit_at=_parse_dt(edited) if edited else None,
            source_record_count=int(count) if count is not None else None,
            copy_record_count=int(d["copy_record_count"]),
            metadata_retired=retired is True,
        )


@dataclasses.dataclass(frozen=True, slots=True)
class Checks:
    """How the last attempts went. Not data; written on failure too.

    ``last_attempt_*`` and ``last_error`` are always the pipeline's own
    automated reads. ``last_success_at`` is the newest good data, which a
    manual import (``manual_file``) can supply: a failed automated read keeps
    both, so it never relabels the imported data, and the next good
    automated read clears ``manual_file``.
    """

    last_attempt_at: dt.datetime | None = None
    last_success_at: dt.datetime | None = None
    last_attempt_ok: bool = False
    last_error: str | None = None
    content_sha256: str | None = None
    last_modified: str | None = None
    etag: str | None = None
    manual_file: ManualFile | None = None
    stale_copy: StaleCopy | None = None

    @property
    def read_method(self) -> str:
        """How the newest good data was read: "manual" or "automated"."""
        return "manual" if self.manual_file is not None else "automated"

    def to_json(self) -> dict[str, Any]:
        return {
            "last_attempt_at": _iso_z(self.last_attempt_at)
            if self.last_attempt_at
            else None,
            "last_success_at": _iso_z(self.last_success_at)
            if self.last_success_at
            else None,
            "last_attempt_ok": self.last_attempt_ok,
            "last_error": self.last_error,
            "content_sha256": self.content_sha256,
            "last_modified": self.last_modified,
            **({"etag": self.etag} if self.etag else {}),
            **(
                {"read_method": "manual", "manual_file": self.manual_file.to_json()}
                if self.manual_file is not None
                else {}
            ),
            **(
                {"stale_copy": self.stale_copy.to_json()}
                if self.stale_copy is not None
                else {}
            ),
        }

    @classmethod
    def from_json(cls, d: dict[str, Any]) -> Checks:
        def when(key: str) -> dt.datetime | None:
            v = d.get(key)
            return _parse_dt(v) if v else None

        return cls(
            last_attempt_at=when("last_attempt_at"),
            last_success_at=when("last_success_at"),
            last_attempt_ok=bool(d.get("last_attempt_ok")),
            last_error=d.get("last_error"),
            content_sha256=d.get("content_sha256"),
            last_modified=d.get("last_modified"),
            etag=d.get("etag"),
            manual_file=ManualFile.from_json(d["manual_file"])
            if d.get("manual_file")
            else None,
            stale_copy=StaleCopy.from_json(d["stale_copy"])
            if d.get("stale_copy")
            else None,
        )


def _water_to_json(w: WaterMeta) -> dict[str, Any]:
    return {
        "id": w.id,
        "slug": w.slug,
        "name": w.name,
        "counties": list(w.counties),
        "towns": list(w.towns),
        "region": w.region,
        "source_id": w.source_id,
        "source_url": w.source_url,
        "months_note": w.months_note,
    }


def _water_from_json(d: dict[str, Any]) -> WaterMeta:
    return WaterMeta(
        id=d["id"],
        slug=d["slug"],
        name=d["name"],
        counties=tuple(d.get("counties", ())),
        towns=tuple(d.get("towns", ())),
        region=d.get("region"),
        source_id=d.get("source_id"),
        source_url=d.get("source_url", ""),
        months_note=d.get("months_note"),
    )


@dataclasses.dataclass(slots=True)
class StateHistory:
    state: str
    waters: dict[str, WaterMeta]
    records: list[StateRecord]
    checks: Checks
    # Every spelling the agency has used for a water id, oldest first.
    aliases: dict[str, list[str]] = dataclasses.field(default_factory=dict)

    @classmethod
    def empty(cls, state: str) -> StateHistory:
        return cls(state=state, waters={}, records=[], checks=Checks())

    @classmethod
    def load(cls, path: Path, state: str) -> StateHistory:
        if not path.exists():
            return cls.empty(state)
        data = json.loads(path.read_text(encoding="utf-8"))
        if data.get("state") != state:
            raise StateHistoryError(f"{path} is not {state}'s history")
        return cls(
            state=state,
            waters={w["id"]: _water_from_json(w) for w in data.get("waters", [])},
            records=[StateRecord.from_json(r) for r in data.get("records", [])],
            checks=Checks.from_json(data.get("checks", {})),
            aliases={k: list(v) for k, v in data.get("aliases", {}).items()},
        )

    def save(self, path: Path) -> None:
        old = StateHistory.load(path, self.state)
        assert_append_only(old, self)
        payload = {
            "schema": "cfpa-state-history-v1",
            "state": self.state,
            "checks": self.checks.to_json(),
            "waters": [_water_to_json(self.waters[k]) for k in sorted(self.waters)],
            "aliases": {k: self.aliases[k] for k in sorted(self.aliases)},
            "records": [r.to_json() for r in sorted(self.records, key=StateRecord.key)],
        }
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(
            json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
        )

    @property
    def newest_period_start(self) -> dt.date | None:
        return max((r.period.start for r in self.records), default=None)


def assert_append_only(old: StateHistory, new: StateHistory) -> None:
    old_by_key = {r.key(): r for r in old.records}
    new_by_key = {r.key(): r for r in new.records}
    missing = set(old_by_key) - set(new_by_key)
    if missing:
        raise StateHistoryError(
            f"{len(missing)} {old.state} record(s) on disk are missing from the new "
            f"write, for example {sorted(missing)[:3]} -- refusing to overwrite history"
        )
    for key, rec in old_by_key.items():
        now = new_by_key[key]
        if rec.period != now.period or rec.first_observed_at != now.first_observed_at:
            raise StateHistoryError(
                f"{old.state} record {key} changed its period or first_observed_at "
                "-- refusing to overwrite history"
            )
    for wid, w in old.waters.items():
        if wid not in new.waters:
            raise StateHistoryError(f"{old.state} water {wid} would be dropped")
        if new.waters[wid].slug != w.slug:
            raise StateHistoryError(
                f"{old.state} water {wid} would change its slug {w.slug!r} -> "
                f"{new.waters[wid].slug!r}; a slug is a URL and never changes"
            )


def merge(
    history: StateHistory,
    feed: ParsedFeed,
    source: StateSource,
    *,
    as_of: dt.date,
) -> StateHistory:
    """Fold one fresh, parsed fetch into the state's history.

    - Every parsed record is (re)written: ``listed`` for a schedule source,
      ``reported`` for a report; ``first_observed_at`` kept if known.
    - Schedule sources only (docs/DECISIONS.md 0016): a ``listed`` record
      the fetch no longer has flips to ``removed``, but only while its period
      has not ended (``period.end >= as_of``). A past record that drops out
      of the agency's file aged off; that is not a removal.
    - Report sources never infer a removal. Nothing is ever deleted.
    - Whole-file report sources only (``source.whole_file``, Michigan): a
      ``reported`` record the fetch no longer has was revised or deleted by
      the agency. It is marked ``withdrawn``, keeps its ``last_observed_at``
      (the last time the agency had it), and is left out of the snapshot. If
      the agency puts the row back, the next fetch marks it ``reported``
      again. More than ``MAX_NEWLY_WITHDRAWN`` at once raises
      ``StateHistoryError`` instead.
    - A water keeps the slug it was first given. Its name, counties and notes
      follow the agency's newest spelling, and old names are kept as aliases.
    """
    fetched_at = feed.fetched_at
    status = "reported" if source.semantics == "report" else "listed"
    by_key = {r.key(): r for r in history.records}
    seen: set[RecordKey] = set()
    for rec in feed.records:
        key = rec.key()
        seen.add(key)
        prior = by_key.get(key)
        by_key[key] = StateRecord(
            water_id=rec.water_id,
            period=rec.period,
            species=rec.species,
            status=status,
            count=rec.count,
            first_observed_at=prior.first_observed_at if prior else fetched_at,
            last_observed_at=fetched_at,
        )
    if source.removal_inference:
        for key, old in list(by_key.items()):
            if key in seen or old.status != "listed" or old.period.end < as_of:
                continue
            by_key[key] = dataclasses.replace(
                old, status="removed", last_observed_at=fetched_at
            )
    _withdraw_unseen_reports(by_key, seen, source)

    waters = dict(history.waters)
    aliases = {k: list(v) for k, v in history.aliases.items()}
    for wid, meta in feed.waters.items():
        prior_meta = waters.get(wid)
        if prior_meta is not None:
            if prior_meta.name != meta.name:
                names = aliases.setdefault(wid, [prior_meta.name])
                if meta.name not in names:
                    names.append(meta.name)
            meta = dataclasses.replace(meta, slug=prior_meta.slug)
        else:
            taken = {w.slug for w in waters.values()}
            if meta.slug in taken:
                meta = dataclasses.replace(
                    meta, slug=f"{meta.slug}-{wid.split('-', 1)[1]}"
                )
        waters[wid] = meta

    return StateHistory(
        state=history.state,
        waters=waters,
        records=sorted(by_key.values(), key=StateRecord.key),
        checks=Checks(
            last_attempt_at=fetched_at,
            last_success_at=fetched_at,
            last_attempt_ok=True,
            last_error=None,
            content_sha256=feed.content_sha256,
            last_modified=feed.last_modified,
            etag=feed.etag,
        ),
        aliases=aliases,
    )


def _whole_file_report(source: StateSource) -> bool:
    return source.semantics == "report" and source.whole_file


def _withdraw_unseen_reports(
    by_key: dict[RecordKey, StateRecord], seen: set[RecordKey], source: StateSource
) -> None:
    """``merge``'s whole-file rule: a report the fetch no longer has."""
    if _whole_file_report(source):
        gone = [
            k for k, r in by_key.items() if k not in seen and r.status == "reported"
        ]
        _withdraw(by_key, gone, source)


def _withdraw(
    by_key: dict[RecordKey, StateRecord], gone: list[RecordKey], source: StateSource
) -> None:
    if len(gone) > MAX_NEWLY_WITHDRAWN:
        raise StateHistoryError(
            f"{source.agency_short_name}'s file no longer has {len(gone)} "
            f"recorded stockings (more than {MAX_NEWLY_WITHDRAWN}), for "
            f"example {sorted(gone)[:3]}; a file that drops this many is "
            "not read as revisions"
        )
    for key in gone:
        by_key[key] = dataclasses.replace(by_key[key], status="withdrawn")


def withdraw_unseen(history: StateHistory, source: StateSource) -> StateHistory:
    """The same withdrawal ``merge`` makes, for a run whose fetch was a 304.

    In a whole-file source's history, every record the newest full fetch had
    carries that fetch's time as ``last_observed_at``, so a ``reported``
    record with an older one is a row that file no longer has. This applies
    the rule to history written before it existed (Michigan's two Manistee
    River ghosts, last seen 2026-10-26) without waiting for the DNR to change
    its file. A no-op for any other source, and when nothing is unseen.
    """
    if not _whole_file_report(source):
        return history
    reported = [r for r in history.records if r.status == "reported"]
    if not reported:
        return history
    newest = max(r.last_observed_at for r in reported)
    gone = [r.key() for r in reported if r.last_observed_at < newest]
    if not gone:
        return history
    by_key = {r.key(): r for r in history.records}
    _withdraw(by_key, gone, source)
    return dataclasses.replace(
        history, records=sorted(by_key.values(), key=StateRecord.key)
    )


def record_unchanged(history: StateHistory, *, checked_at: dt.datetime) -> StateHistory:
    """The server said the file has not changed (304): the data on file is
    current as of now. Nothing but the checks changes.

    After a manual import the validators are cleared, so a 304 should not
    happen; if one does, it describes the file the validators came from, not
    the imported one, so the import's date is kept as the data's date."""
    return dataclasses.replace(
        history,
        checks=dataclasses.replace(
            history.checks,
            last_attempt_at=checked_at,
            last_success_at=checked_at
            if history.checks.manual_file is None
            else history.checks.last_success_at,
            last_attempt_ok=True,
            last_error=None,
            stale_copy=None,
        ),
    )


def records_in_last_good_read(history: StateHistory) -> int:
    """How many records the last good automated read saw: the ones whose
    ``last_observed_at`` is that read's time."""
    when = history.checks.last_success_at
    return sum(1 for r in history.records if r.last_observed_at == when)


def record_failure(
    history: StateHistory,
    *,
    attempted_at: dt.datetime,
    error: str,
    source_last_edit_at: dt.datetime | None = None,
    source_record_count: int | None = None,
    stale_copy: bool = False,
    metadata_retired: bool = False,
) -> StateHistory:
    """The fetch failed or was refused: say so, change no data. With
    ``stale_copy``, the failure was the host's own stale flag, and what its
    metadata said about the agency's layer is kept with it (DECISIONS 0071);
    any other failure clears that."""
    return dataclasses.replace(
        history,
        checks=dataclasses.replace(
            history.checks,
            last_attempt_at=attempted_at,
            last_attempt_ok=False,
            last_error=error[:500],
            stale_copy=StaleCopy(
                checked_at=attempted_at,
                source_last_edit_at=source_last_edit_at,
                source_record_count=source_record_count,
                copy_record_count=records_in_last_good_read(history),
                metadata_retired=metadata_retired,
            )
            if stale_copy
            else None,
        ),
    )
