"""Links from a California water's page to the same water on Lake Notice.

Lake Notice (lakenotice.com) is the owner's site for toxic-algae advisories,
built from the State Water Resources Control Board's public reports. A water
page carries one plain link to it, and only when the two sites mean the same
place. The table below is every water that passes all four tests, read on
2026-12-19 from Lake Notice's live sitemap and snapshot (its robots.txt
allows both) and from its repository:

- the water is a lake, reservoir or pond, never a creek or river, because a
  stream's name covers many reaches and an advisory is for one of them;
- Lake Notice has exactly one water of that name in one of this water's
  counties, and the name is CDFW's name, or CDFW's name with "Lake" moved to
  the front ("Ralphine Lake" and "Lake Ralphine", the form USGS uses);
- the Lake Notice page is in its sitemap, which lists a water when the state
  recorded an advisory there in the last 24 months or has five or more
  records for it, so the link never leads to a thin page;
- Lake Notice's own reviewed table (its DECISIONS 0026,
  pipeline/data/trout_truck_pairs.json) already pairs the two, so its page
  links back to this one.

Of 391 California waters, 38 pass. Left out on purpose: Folsom Lake, Tulloch
Lake and New Melones Reservoir, which Lake Notice keeps as one page per
county, so no single page is the lake; Eagle Lake and Shasta Lake, which wait
in Lake Notice's needs_review list; Scottsdale Pond, which that table has not
reviewed; and near-matches such as "Shadow Cliff Lake" and "Shadow Cliffs
Lake".

A link is built only while the water still has the name and county recorded
here, so a renamed water loses its link instead of pointing at the wrong
place. A Lake Notice address is "ca-", the county and the name; it builds a
page for every water in the state's data, in the sitemap or not.
"""

from __future__ import annotations

import re
from typing import Any

BASE_URL = "https://lakenotice.com"

# (CDFW stock id, CDFW's name, the shared county, Lake Notice's name).
MATCHES: tuple[tuple[int, str, str, str], ...] = (
    (7101, "Big Bear Lake", "San Bernardino", "Big Bear Lake"),
    (3070, "Bridgeport Reservoir", "Mono", "Bridgeport Reservoir"),
    (12092, "Bucks Lake", "Plumas", "Bucks Lake"),
    (17884, "Crowley Lake", "Mono", "Crowley Lake"),
    (5970, "Diaz Lake", "Inyo", "Diaz Lake"),
    (755, "Dodge Reservoir", "Lassen", "Dodge Reservoir"),
    (5928, "El Estero Lake", "Monterey", "El Estero Lake"),
    (17387, "Grant Lake", "Mono", "Grant Lake"),
    (7116, "Gregory Lake", "San Bernardino", "Lake Gregory"),
    (17467, "Gull Lake", "Mono", "Gull Lake"),
    (4899, "Hensley Lake", "Madera", "Hensley Lake"),
    (21425, "Hume Lake", "Fresno", "Hume Lake"),
    (2439, "Indian Creek Reservoir", "Alpine", "Indian Creek Reservoir"),
    (28305, "John Anson Ford Park Lake", "Los Angeles", "John Anson Ford Park Lake"),
    (17431, "June Lake", "Mono", "June Lake"),
    (7410, "La Mirada Lake", "Los Angeles", "La Mirada Lake"),
    (1116, "Lake Almanor", "Plumas", "Lake Almanor"),
    (2455, "Lake Berryessa", "Napa", "Lake Berryessa"),
    (12078, "Lake Davis", "Plumas", "Lake Davis"),
    (4320, "Lake Del Valle", "Alameda", "Lake Del Valle"),
    (7515, "Lake Hemet", "Riverside", "Lake Hemet"),
    (21584, "Lake Isabella", "Kern", "Lake Isabella"),
    (6342, "Lake San Antonio", "Monterey", "Lake San Antonio"),
    (298, "Lake Shastina", "Siskiyou", "Lake Shastina"),
    (859, "Lewiston Lake", "Trinity", "Lewiston Lake"),
    (6664, "Lopez Lake", "San Luis Obispo", "Lopez Lake"),
    (2753, "Mather Lake", "Sacramento", "Mather Lake"),
    (6540, "Ming Lake", "Kern", "Lake Ming"),
    (1134, "Mountain Meadows Reservoir", "Lassen", "Mountain Meadows Reservoir"),
    (4507, "Pleasant Valley Reservoir", "Inyo", "Pleasant Valley Reservoir"),
    (2848, "Ralphine Lake", "Sonoma", "Lake Ralphine"),
    (14544, "Red Lake", "Alpine", "Red Lake"),
    (27441, "Santa Fe Reservoir", "Los Angeles", "Santa Fe Reservoir"),
    (6595, "Santa Margarita Lake", "San Luis Obispo", "Santa Margarita Lake"),
    (17432, "Silver Lake", "Mono", "Silver Lake"),
    (4018, "Temescal Lake", "Alameda", "Lake Temescal"),
    (580, "West Valley Reservoir", "Modoc", "West Valley Reservoir"),
    (934, "Whiskeytown Lake", "Shasta", "Whiskeytown Lake"),
)

_BY_STOCK_ID = {m[0]: m for m in MATCHES}


def _segment(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")


def link_for(water: dict[str, Any]) -> dict[str, str] | None:
    """``{"name", "url"}`` for a snapshot water with a Lake Notice match, the
    name being Lake Notice's; None for every other water, and for a matched
    water whose name or county has changed since the match was read."""
    match = _BY_STOCK_ID.get(water["cdfw_stock_id"])
    if match is None:
        return None
    _, name, county, their_name = match
    if water["name"] != name or county not in water["counties"]:
        return None
    return {
        "name": their_name,
        "url": f"{BASE_URL}/water/ca-{_segment(county)}-{_segment(their_name)}/",
    }
