# pipeline

Fetches CDFW's Fish Planting Schedule, keeps an append-only per-water
history, and builds `schema/snapshot.v1.json` + the static `site/`. Python
3.12, [uv](https://docs.astral.sh/uv/), pytest.

Read `docs/LICENSES-AND-ATTRIBUTION.md` (crawl budget, license terms) and
`schema/README.md` (the published snapshot contract) before touching this.

## Run it

```sh
cd pipeline
uv sync
uv run cfpa                      # live fetch -> history -> snapshot -> site/
uv run cfpa --no-site            # skip site generation
uv run cfpa --fixture tests/fixtures/schedule-fresh-2026-09-13.html \
            --run-today 2026-09-13   # offline / dry run, no network
uv run pytest                    # full test suite, no network
```

A refused California read (fetch failure, stale page, format drift, a
history-integrity violation, a schema violation) writes nothing to
`data/history.json` or `data/aliases.json`. When `data/ca_last_good.json` is
there (a live run), California is published from its last good read, marked as
not updating, and the other states publish as usual (ADR 0077). Without it the
run writes nothing and exits non-zero. See `.github/workflows/publish.yml` for
how CI relies on that: the commit, Pages-artifact-upload, and deploy steps
only run after a clean exit.

## Shape

- `src/cfpa/fetch.py` — CDFW's schedule page and the file its "Export"
  button returns (ADR 0077), robots.txt
  check, and freshness detection (`assert_fresh`): the page states its own
  current week in a Time Period widget (the Sunday that starts it -- not the
  fetch day), and a page whose week is not the run date's week (+/- 1 day of
  skew at the boundary) is refused rather than treated as "no plants this
  week". It also reads which Time Period option the page is showing
  (`extract_time_period_view`) and refuses "Current-Future Plants" and "Past
  Plants": a partial table cannot show that CDFW dropped a plant
  (DECISIONS 0016).
- `src/cfpa/parse.py` — turns the Export file into rows (and the table of a
  page saved before 2026-12-07, for tests). Fails loudly (`ParseError`) on any
  structural surprise (changed headers, wrong field count, a file that does
  not span the year asked for) rather than emitting a partial table.
- `src/cfpa/ca_last_good.py`, `src/cfpa/ca_notice.py` — the fallback when
  California cannot be read, and the notice its pages carry (ADR 0077).
- `src/cfpa/aliases.py` — `data/aliases.json`: CDFW's own numeric `stockid`
  is the stable identity; this keeps every spelling ever seen per id, a
  curated canonical name, and a slug that never changes once assigned.
  Prints every newly-seen (id, spelling) pair as `UNMATCHED` on every run.
- `src/cfpa/history.py` — `data/history.json`: append-only. A listed plant
  missing from a later page flips to `removed` only if its week is past the
  page window's oldest week: CDFW ages rows off day by day while still
  stating the same window, so absence in that week means "aged off". `HistoryStore.save`
  loads whatever is on disk first and raises `HistoryIntegrityError` (writing
  nothing) if the new write would drop or mutate an already-recorded
  observation. Only `status` (listed/removed) and `last_observed_at` may
  change after a record is first written.
- `src/cfpa/snapshot.py` — builds the schema-validated snapshot dict from
  history + aliases + the fetched page, plus the coverage report. A water with
  history that neither the table nor the picker names has no county, so it is
  left out of that run's snapshot (never dropped from history) and the run
  warns; see DECISIONS 0017.
- `src/cfpa/site.py` + `templates/` — the static site (Jinja2). Its only
  JavaScript is the Google Analytics 4 tag (`templates/_ga4.html.jinja`),
  and only when a measurement ID is configured; see "Site configuration".
- `src/cfpa/cli.py` — orchestrates the above; `cfpa` console script.

## Data files (committed)

- `data/history.json` — every `(cdfw_stock_id, week_start, species)` ever
  observed. This is the asset (DECISIONS 0005): CDFW's page only shows a
  rolling ~1-year window, so this file is the only place keeping all of it.
  Chosen over a Release asset because it's small (well under a megabyte for
  years of data) and a committed JSON file means every change is a
  reviewable `git diff` / `git blame`, not an opaque binary upload.
- `data/aliases.json` — the id -> canonical name / slug / known-spellings
  table. Also committed, also `git diff`-reviewable; a fresh water starts
  `"reviewed": false` and keeps CDFW's own spelling until someone curates it.

Both are written only through their module's `save()`, which is where the
append-only guarantee (history) and the ever-growing spelling list (aliases)
actually live -- there's no other write path.

- `data/water_locations.json` — one point per water, or none, written by
  `cfpa-geocode` (below) and read by snapshot v2 through
  `cfpa.locations`. Never written by the daily run.
- `data/water_location_overrides.json` — the owner's picks for ambiguous
  or wrong matches: a GNIS feature id (or `null` for no location), who
  decided, when, and why.

### Water locations (`cfpa-geocode`, by hand)

Download the three public-domain inputs once (URLs and terms in
`docs/LICENSES-AND-ATTRIBUTION.md`), unzip each into its own empty
directory, then:

    uv run cfpa-geocode --snapshot v1.json --gnis DomesticNames_CA.txt \
      --nhd NHD_H_California_State_GPKG.gpkg --counties tl_2024_us_county.shp \
      --overrides data/water_location_overrides.json \
      --out data/water_locations.json --report MATCH-REPORT.md \
      --generated-on YYYY-MM-DD --terms-read-on YYYY-MM-DD --downloaded-on YYYY-MM-DD

It scans the 2 GB NHD file once (a few minutes) and prints the counts per
status. The report lists every ambiguous water with its candidates; to
settle one, add an override and run it again.

### Tennessee from TWRA's CSV (`import-tn-csv`, by hand)

tn.gov refuses the pipeline's automated read (HTTP 403, issue #97), and the
pipeline does not work around a site's security settings (DECISIONS 0061).
TWRA's page (https://www.tn.gov/twra/fishing/trout-information-stockings.html)
offers the same schedule as a CSV download. To load it, download the CSV in
a browser, then from the repository root:

    make import-tn-csv CSV="$HOME/Downloads/Trout Fishing and Stockings in Tennessee.csv"

The download time defaults to the file's modification time; pass
`DOWNLOADED_AT=2026-11-07` (noon Central) or
`DOWNLOADED_AT=2026-11-07T11:23-08:00` to set it. The import refuses, and
writes nothing, when the header is not TWRA's eight columns exactly, a row
is short or long, the file parses to fewer than 100 records, or the file is
not newer than the data on file. The same file downloaded again later is a
re-confirmation (a quiet week at TWRA is not stale data): the records stay
as they are, the download date moves, and the output says "same data as
the <date> file; window renewed" instead of counts. It
writes `data/states/tn.json` with the file's provenance in
`checks.manual_file`, and the pages then say the data is "from TWRA's
published schedule file, downloaded <date>". The daily run keeps trying
tn.gov; a failed run changes only its own attempt fields, and a good one
clears the manual label. The imported `tn.json` goes straight to `main` as
one data-only commit (0061 addendum 2026-11-10), because the twice-daily
publish run rewrites `tn.json` and a pull request would conflict with the
next run. From the repository root, on an up-to-date `main`:

    make import-tn-csv CSV="$HOME/Downloads/Trout Fishing and Stockings in Tennessee.csv"
    make lint test
    git add pipeline/data/states/tn.json
    git commit -m "data(tn): TWRA's schedule file, downloaded YYYY-MM-DD (0061)"
    git push origin HEAD:main

The import is the gate for the file; `make lint test` (the importer's own
tests included) checks that the code still passes before the push, and CI's
`verify` job runs on the push to `main`. A push that is not a fast-forward
is refused: pull and run the import again. Any change to code, tests,
workflows or docs still goes through a pull request; only the data file
goes straight to `main`.

## Coverage report

Every run prints one line, always as paired numbers:

```
coverage: waters this week 7/895 known  |  names matched 385/385 seen  |  rows parsed 2039  |  weeks of history per water: min 1, median 4
```

`waters this week` / `waters known` (from CDFW's own water picker on the
page), `names matched` / `names seen` (this run's distinct spellings against
the alias table), `rows parsed` (this run's table rows), and
`weeks of history per water: min, median` (across every water this pipeline
has ever recorded).

## Site configuration

`publish.yml` passes three optional repository variables (Settings ->
Secrets and variables -> Actions -> Variables) to `cfpa`:

- `SITE_BASE_URL` -- canonical URLs, `og:url`, structured data,
  `sitemap.xml`, `robots.txt` and the calendar feeds. Unset keeps
  `https://chelseakr.github.io/ca-fish-planting-alerts`, and the build is
  byte for byte what it was. Set to a custom domain (`https://<host>`, at the
  host root, not github.io), the build also writes a `CNAME` file naming it.
  `cfpa --legacy-site-out DIR` then also writes the github.io site that keeps
  the app's snapshot and the calendar feeds and redirects every page to the
  domain (DECISIONS 0019). `publish.yml` pushes the domain build to the
  repository named by `DOMAIN_SITE_REPO` with the `DOMAIN_SITE_DEPLOY_KEY`
  secret, waits until the domain serves the run's snapshot, and only then
  deploys the github.io site.
- `APP_STORE_URL` -- until set, the site says the app is not in the App Store
  yet instead of linking to it.
- `SUPPORT_EMAIL` -- the contact line on `/support/` and `/privacy/`. Unset
  renders no contact line (App Store Connect's Support URL needs one).

The Google Analytics 4 measurement ID is not one of these variables. It is
public, so it is committed: `GA4_MEASUREMENT_ID` in `src/cfpa/site.py`
(currently `G-ZYL3RMXCZF`, property 554849409; DECISIONS 0011). `cfpa` reads
it on every run and refuses the run, writing nothing, if it is not of the
form `G-XXXXXXXXXX`. With an ID, every page gets the tag and a footer
"Opt out of analytics" button. The tag loads nothing when the browser sends
Global Privacy Control or Do Not Track, or when this browser has opted out
(the localStorage key `trout-truck:analytics-opt-out`, read before the tag
loads). With `""`, no page gets any script, and the about, privacy and
support pages say nothing is collected. `build_site()` and `cli.run()` default to no analytics;
only `cfpa`'s `main()` passes the committed ID.

Two more values are committed in `src/cfpa/site.py`, both empty today
(`docs/adr/0013-search-pages-and-truthful-structured-data.md`):

- `GOOGLE_SITE_VERIFICATION` -- the `content` value of Search Console's HTML
  tag. When set, the home page (only) gets
  `<meta name="google-site-verification">`. `cfpa` refuses the run if it is
  not a bare token. The owner's steps are in `docs/SEARCH-CONSOLE.md`.
- `DATASET_LICENSE_URL` -- the license for the compiled history, stated in the
  Dataset structured data on `/about/`. Empty means no license is claimed.

Pages built besides the per-water ones: `/` (this week), `/county/` and a
page per county at `/county/<county>/`, `/about/`, `/privacy/` and
`/support/` (the Privacy Policy and Support URLs App Store Connect asks for),
and `/404.html`. Every water page's title and `<h1>` carry its county,
because five CDFW names belong to two or three different waters each. Each
water page links its county pages and every other water in those counties.
Pages carry one schema.org JSON-LD block (ADR 0013): data for search engines,
never executed. `sitemap.xml`'s `<lastmod>` is when a page's data last
changed, not the build date (`site.py::_water_lastmod`, ADR 0013).
`robots.txt` is written, but crawlers only read it at a host's root, so on
the `github.io` URL the sitemap is submitted in Search Console instead.

## Tests

`uv run pytest` runs entirely offline against two committed fixtures in
`tests/fixtures/`: a trimmed-but-real CDFW page (`schedule-fresh-2026-09-13.html`,
41 of the 2,039 rows CDFW served on 2026-09-13, plus its full ~895-water
picker) and a synthetic stale-cache reproduction of the exact bug class
the 2026-09-13 research notes hit on first fetch
(`schedule-stale-2025-cache.html` -- same page, only its stated week
rewritten back a year), plus a real Monday response
(`schedule-empty-week-2026-09-14.html`) and a real Thursday response
(`schedule-midweek-2026-09-17.html`, trimmed to the 2026-09-13 fixture's
waters plus the 29 plants CDFW added in between). Run in sequence, the
2026-09-13 and 2026-09-17 fixtures pin the mid-week freshness check, the
no-false-removal rule for the aging-off oldest week, and the county
fallback for a water whose rows have all aged off.
