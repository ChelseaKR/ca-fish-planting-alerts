# 0080. South Dakota is built and tested behind a flag that is off

- Status: accepted (terms accepted for the website only; flag still off)
- Date: 2026-12-19
- Approved by: Chelsea Kelly-Reif, 2026-12-19

## Context

Trout Truck is a national site (DECISIONS 0049), and more states are how it
grows. Oregon, Pennsylvania, Virginia and Maryland wait on written permission.
The 2026-10-11 research listed South Dakota as one of the states whose terms
do not forbid reuse, and its data host allows our reader:

- Source: South Dakota Game, Fish and Parks' Fishery Reports page,
  https://apps.sd.gov/GF56FisheriesReports/. Its "Stocking Report by Year"
  is a PDF, one row per stocking (county, water, species, date, number). The
  2026 report read on 2026-12-19 ("Report Created: 12/6/2026") has 640 rows,
  233 of them rainbow trout, in 85 waters, mostly in the Black Hills.
- robots.txt: apps.sd.gov answers 404, which is "no rules" (0025).
- Terms (https://gfp.sd.gov/disclaimer/, read 2026-12-19): "Anyone may view,
  copy or distribute information found on the State's website for personal or
  informational use without owing an obligation to the State." That is the
  phrase that made Utah "ask first". Trout Truck's website is free and
  informational, but it carries gear links and a tip line, so whether the
  phrase covers it is the owner's call. DECISIONS 0004: unknown is not used.

## Owner decision, 2026-12-19

Chelsea accepted GFP's terms for the free Trout Truck website only, and not
for any app. The terms she accepted (https://gfp.sd.gov/disclaimer/, read
2026-12-19): "Anyone may view, copy or distribute information found on the
State's website for personal or informational use without owing an
obligation to the State." The same page says the State "makes no warranty
that the materials contained within this information are free from
copyright claims or other restrictions or limitations on free use or
display." Any app use of South Dakota's data needs a new decision.

The flag goes on only after one successful read of the report list and the
report PDF from a GitHub-hosted runner, in a separate change. This change
keeps the flag off.

## Decision

`pipeline/src/cfpa/states/sd.py` reads the report, and South Dakota joins
the registry and the daily run only when `CFPA_ENABLE_SOUTH_DAKOTA=1`, the
same way Oregon waits (0032). Unset, empty and `0` are off; any other value
refuses the run.

- The PDF is read by the position of its text, with column bounds taken
  from each page's own header. A line with no date continues the name above
  it. Anything else (a missing header or footer, another year's title, a
  date or count that does not read, a line it cannot place) refuses the
  whole report, and the last good data stays.
- Trout only (as Michigan), from the county section only. The Missouri River
  reservoir section wraps one reservoir's name across several rows; its
  trout rows (3 in 2026) are left out and named in the run log.
- This year and last year are read, never a year before 2026 (the 2025
  report has another layout). Records are a report ("stocked on <day>"); no
  removal is inferred.
- `pypdf` is a new runtime dependency, locked at 7.4.0 (released
  2026-12-14, past the 72-hour Renovate age).
- `publish.yml` is not changed. Turning South Dakota on means setting the
  flag there and committing `pipeline/data/states/sd.json`. That is the
  owner's edit, after one live read from a GitHub runner (the host is behind
  Cloudflare; a read from a Mac worked on 2026-12-19).

## Consequences

- A default build is byte-identical to main (a test builds both).
- With the flag on, `/sd/` and 85 water pages appear (the hub and 47 waters in the sitemap;
  the rest are thin and noindex, 0041). Pages say "stocked", credit SD GFP,
  carry its disclaimer and say the reservoir section is not shown.
- GFP's names are kept as written, so a few waters appear twice under two
  spellings ("Jackon Blvd Pond" and "Jackson Blvd Pond", "Major" and "Major
  Lake"). Merging them would be a guess; an alias list could come later.

## Turned on (second change, 2026-12-19)

A temporary branch-only workflow read the report list and the 2026 report
from a GitHub-hosted runner on 2026-12-19 (run 50512715354): robots.txt 404,
the list and the PDF both 200 through Cloudflare with no challenge, 640 rows,
213 trout records in 85 waters. The workflow and its branch were deleted.
`publish.yml` now sets `CFPA_ENABLE_SOUTH_DAKOTA: "1"` for every job, so the
build fetches South Dakota and the freshness job watches it, and it commits
`pipeline/data/states/sd.json`, first written by one read on 2026-12-19.
Merging that change publishes South Dakota on the website.

Website only: `StateSource.in_apps` is False for South Dakota, so
`snapshot/v2.json`, the file the iOS and Android apps read, leaves it out
(`cfpa.snapshot_v2.for_apps`). The site's pages are built from the whole
snapshot. With no website-only state the file is unchanged.
