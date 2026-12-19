"""Reviewed search names for California waters.

``pipeline/data/water_search_names.json`` holds, per CDFW stock id, the
names people type into a search engine for a water when that is not CDFW's
name ("Lake Skinner" for CDFW's "Skinner Lake"). Every entry was reviewed by
hand; nothing in the pipeline writes this file.

Each entry also records the CDFW name it was reviewed against. A page shows
the search names only while CDFW still calls that stock id by that name, so
a CDFW rename never leaves a page claiming a name nobody checked against the
new one. A page never shows a name this table does not hold.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

SCHEMA = "cfpa-water-search-names-v1"


@dataclass(frozen=True, slots=True)
class SearchNames:
    cdfw_name: str
    names: tuple[str, ...]


def load_search_names(path: Path) -> dict[int, SearchNames]:
    """CDFW stock id -> the reviewed names, checked. Raises ValueError on a
    wrong schema, a repeated stock id, an empty or repeated name, or a name
    that is the CDFW name itself."""
    doc = json.loads(path.read_text(encoding="utf-8"))
    if doc.get("schema") != SCHEMA:
        raise ValueError(f"{path}: schema is not {SCHEMA}")
    out: dict[int, SearchNames] = {}
    for w in doc["waters"]:
        stock_id = w["cdfw_stock_id"]
        if not isinstance(stock_id, int) or isinstance(stock_id, bool):
            raise ValueError(f"{path}: stock id {stock_id!r} is not an integer")
        if stock_id in out:
            raise ValueError(f"{path}: cdfw-{stock_id} is listed twice")
        cdfw_name = str(w["cdfw_name"]).strip()
        names = tuple(str(n).strip() for n in w["search_names"])
        if not cdfw_name or not names or any(not n for n in names):
            raise ValueError(f"{path}: cdfw-{stock_id} has an empty name")
        folded = [n.casefold() for n in names]
        if len(set(folded)) != len(folded):
            raise ValueError(f"{path}: cdfw-{stock_id} repeats a search name")
        if cdfw_name.casefold() in folded:
            raise ValueError(f"{path}: cdfw-{stock_id} lists its CDFW name")
        out[stock_id] = SearchNames(cdfw_name=cdfw_name, names=names)
    return out


def names_for(
    table: dict[int, SearchNames] | None, stock_id: int, cdfw_name: str
) -> tuple[str, ...]:
    """The reviewed names for one water, or () when the table has none for
    it or CDFW's current name is not the one the entry was reviewed against."""
    entry = (table or {}).get(stock_id)
    if entry is None or entry.cdfw_name != cdfw_name:
        return ()
    return entry.names


def joined(names: tuple[str, ...] | list[str]) -> str:
    """ "A", "A or B", "A, B, or C"."""
    if len(names) <= 2:
        return " or ".join(names)
    return f"{', '.join(names[:-1])}, or {names[-1]}"
