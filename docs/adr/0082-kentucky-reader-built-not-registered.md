# 0082. A Kentucky reader is built and tested, not registered, behind a flag

- Status: proposed (flag off; the reader is not wired into `cfpa.states`)
- Date: 2026-12-19

## Context

Trout Truck is a national site (DECISIONS 0049), and more states are how it
grows. The states whose terms clearly allow reuse are used up:

- Tennessee, Massachusetts, Michigan and New York are on main; South Dakota
  is in review (0080).
- **North Dakota**, listed as "attribution required" in the 2026-10-11
  research, is not usable. Its stocking layer's own item license, read on
  2026-12-19 at
  https://www.arcgis.com/sharing/rest/content/items/71ca9cd7dc014815835dd79009370d49?f=json,
  says: "Commercial use of these services without consent form the NDGF is
  prohibited." Its data host's robots.txt
  (https://ndgishub.nd.gov/robots.txt) also answers 302 to another site,
  which 0025 counts as off-limits.
- **New Jersey's** schedule tables (mapsdep.nj.gov, robots.txt 404) still
  hold only fall 2025 (last row 2025-11-18) on 2026-12-19.
- Oklahoma publishes no dates. Idaho, Alaska, North Carolina, Texas,
  Minnesota, Indiana, Missouri and Washington forbid or restrict reuse.

So the next state comes from the "unclear" group, built the way
Pennsylvania, Virginia and Maryland were (0055): read honestly, tested on
invented fixtures, and off until the agency says yes in writing.

Kentucky is the pick: about 528,000 license holders, a published forward
schedule (alert-shaped, like California and Virginia), one small page, and a
host that allows our reader.

- Source: KDFWR's monthly trout stocking schedule,
  https://fw.ky.gov/Fish/Pages/Monthly-Trout-Stocking.aspx. A hand-edited
  page: a month heading, then day lines ("Tuesday, December 1st"), then rows
  ("Nolin Lake Tailwaters, Edmonson County - 2000"). On 2026-12-19 it held
  December 2026: two days, four rows. No species is named.
- robots.txt (https://fw.ky.gov/robots.txt, read 2026-12-19): 200
  `text/plain`, `User-agent: *`, `Disallow: /FWNET/` only.
- Terms, read 2026-12-19: the page footer says "Commonwealth of Kentucky All
  Rights Reserved". The footer's Disclaimer link,
  https://www.kentucky.gov/policies/Pages/disclaimer.aspx, is a
  no-endorsement, no-warranty notice ("All critical information should be
  independently verified") and grants nothing. KDFWR's privacy page,
  https://fw.ky.gov/Pages/Privacy.aspx, covers personal data only. Under
  DECISIONS 0004 the license is `unknown`.

## Decision

`pipeline/src/cfpa/states/kentucky.py` reads the page. It is **not imported
by `cfpa.states`**, so a default build, the daily run, the publish workflow,
the sitemap and v2 are unchanged. Registering it later is a three-line change
to `cfpa/states/__init__.py` (after #195 lands, which reshapes that file),
and it then joins only when `CFPA_ENABLE_KENTUCKY=1` (`kentucky_enabled`).
Unset, empty and `0` are off; any other value refuses the run.

- One robots.txt read, then one plain GET of the page with the pipeline's
  own User-Agent. The archive page is not read (its rows are loaded by
  script, not in the HTML).
- Only the page's schedule block is read. A day line's weekday must agree
  with its date, and its month must be the heading's month or the next one
  (a December page may run into January). A row must be
  "<water>, <county> County - <number>". Anything else refuses the whole
  page, and the last good data stays.
- A record is a day, "scheduled", species "Trout", with KDFWR's count. Two
  rows for one water on one day are one stocking, counts added.
- KDFWR's public notice says dates for streams on federal property and the
  Cumberland Tailwaters are not announced in advance. The disclaimer says a
  water missing from the page may still be stocked.

## Open before the flag goes on

- KDFWR's written yes, covering the free site with gear links and the paid
  app, and the credit line it wants.
- How KDFWR turns the month over. The page shows one month. If it switches
  to the next month before the current one ends, the current month's later
  dates would read as "removed" (0016). Watch one month boundary before
  turning the flag on.
- Off-season: a month with a heading and no rows parses to nothing and is
  refused by `min_rows`, so the last good data stays.

## Consequences

Nothing visible changes. The test file pins the reader, the refusals (each
sabotage checked to have landed), that the flag cannot reach a default run,
and the copy rules.
