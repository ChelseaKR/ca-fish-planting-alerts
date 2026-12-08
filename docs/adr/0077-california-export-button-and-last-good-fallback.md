# 0077. California reads the page's Export button, and a refused read publishes the last good data

Status: Accepted
Date: 2026-12-07
Deciders: Chelsea Kelly-Reif

## Context

From 2026-12-04 01:37 UTC every publish was refused (#56, #189). CDFW's
schedule page had changed: the option is now "Current Plants (12/06/26 -
12/20/26)", the table in the page is empty until the page's script fills it
from another endpoint using the page's request token, and "All Plants" now
spans five years. The refusal also stopped every other state, because a
California refusal ended the whole run.

Asked on 2026-12-07 how to get California's data, the owner chose: "Try the
state page's own public Export button, with the pipeline's honest User-Agent.
If it fails or is blocked, publish the other states with a notice that
California is not updating."

Tried the same day: robots.txt (200, no `Disallow`), the page, then one GET
of the search form's own address with its date fields and `submit=Export`.
It answered 200, `text/csv`, `FspResults.csv`, 1,917 rows covering the weeks
of 2025-12-14 to 2026-12-13. The page's request token was not sent. Against
the committed history, every plant listed for the weeks of 2025-12-14 to
2026-11-29 was in the file, under the same water ids.

CDFW's Conditions of Use were read again on 2026-12-07: the Ownership clause
is unchanged, and no clause restricts automated or commercial use.

## Decision

**The read.** Two requests per run: the page (current week, water and county
pickers) and its Export button. The token is never sent, and the endpoint the
page's script calls is never called. If CDFW makes Export require the token,
that is a refusal, not something to work around.

- The range asked for is the one used before: one year before the current
  week to the end of the current range. Rows outside it are dropped, so five
  years can never enter history by accident.
- The 1,000-row floor stays. The file must have the exact header, every row
  must parse, and its weeks must reach both ends of the range.
- "Rainbow Trout" in the file is recorded as "Trout", the name the old table
  gave the same rows (`pipeline/data/species_aliases.json`), so history keys
  carry on.

**The fallback.** A good run saves `pipeline/data/ca_last_good.json` (what the
page said about itself and its pickers; the plants are already in history). A
refused California read then:

- changes no history and no alias;
- publishes the snapshot rebuilt from that file, with `update_status` in
  `snapshot/v1.json` and `checks.last_attempt_ok: false` and a
  `recency_note` for California in `snapshot/v2.json`;
- puts a dated notice on every California page, calendar and feed, and
  replaces "this week" and "next week" with the dated week;
- logs a `::warning`, and `publish-health` fails with `ca-not-updating`.

The other states publish as usual. With no saved read, or one that history
cannot back, the run is refused as before.

The first saved read is the 2026-12-03 13:28 UTC one: its source facts were
taken from the snapshot the site was serving, its pickers from the
2026-12-07 page. The snapshot rebuilt from it equals the served one except
for `generated_at` and `update_status`.

## Consequences

- A refused California read no longer turns the publish run red. The signal
  is the daily `publish-health` run and its issue.
- The apps ignore `update_status`. The Android reader already shows a
  state's `recency_note`, so it shows the notice; the iPhone app, which is not
  released, was not checked.
- The HTML table parser stays only for the saved pages the tests and `make
  smoke` use.
- Whether CDFW honors the date fields is not known: one request was made, and
  its rows were already inside the range. The filter holds either way.
- Using CDFW's five years to say when a water is usually planted is not
  decided here.
