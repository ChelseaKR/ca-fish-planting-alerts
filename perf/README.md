# perf/

The performance gate for the built site (`docs/standards/PERFORMANCE-STANDARD.md`).
`tools/site-checks/run.sh` runs it, locally and in `.github/workflows/site-checks.yml`.

| File | What it is |
|---|---|
| `lighthouserc.json` | Lighthouse CI assertions. The URLs are passed in by `run.sh`, because the port is chosen at run time. |
| `baseline.json` | The committed comparand for the >10% regression rule (PERF-03), with the commit, date, environment and tool versions it was measured with. |

## Budgets

| Budget | Value | Why |
|---|---|---|
| Lighthouse performance | ≥ 0.90, median of 3 runs | PERF-02 |
| Lighthouse accessibility | ≥ 0.90, median of 3 runs | A11Y-02 |
| Largest Contentful Paint | ≤ 2,500 ms | OBS-23 |
| Cumulative Layout Shift | ≤ 0.1 | OBS-25 |
| Total Blocking Time | ≤ 200 ms | The lab stand-in for INP (OBS-24). INP needs a real user's input, so it can't be measured in a lab run. |
| Script transfer, first-party | ≤ 45,056 B | See below |

**The script budget accounts for Google Analytics without contacting it.**
PERFORMANCE-STANDARD caps critical-path script at 204,800 B. Every page
carries the GA4 tag (`docs/DECISIONS.md` 0011). For a visitor who does not
send Global Privacy Control or Do Not Track, the tag loads `gtag.js`, which
measured 154,391 B over brotli on 2026-09-17. The gate run blocks Google
Analytics, so CI never sends page views to the real property. The
first-party budget is therefore what's left of the 204,800 B, rounded down
with some headroom for `gtag.js` growing: 45,056 B. Today the site loads
no first-party script file at all. Its only script is the small inline GA4
guard in each page's HTML.

**The baseline's `js_kb_gzip` is 0.** The regression rule allows 10% worse
than the baseline, and 10% of 0 is 0. So a pull request that adds any
script file fails PERF-03 until the same PR updates `baseline.json`, which
is the baseline-update ritual in PERFORMANCE-STANDARD §2. That is
deliberate: a script file on this site is a decision.

## The checkers' own dependencies

`tools/site-checks/package.json` pins pa11y-ci 5.0.0, @lhci/cli 0.15.1,
puppeteer 25.16.0 and @axe-core/puppeteer 4.13.0, and `package-lock.json`
locks the rest. As published, that tree carries advisories in three
places. One is `lighthouse`: @lhci/cli 0.15.1 pins 12.6.1, which asks for
puppeteer-core 24, which nests chromium-bidi 14 and zod 3.25.76
(GHSA-mrhx-c7xc-m3w5, HIGH, fixed in zod 4.6.6, published 2026-10-23; zod 3
has no fix). `overrides` moves `lighthouse` to 13.5.0, which uses
puppeteer-core 25 and so the same chromium-bidi and zod 4.6.7 as puppeteer
25.16.0. Another is `tmp`, reached through `@lhci/cli`'s interactive wizard
(HIGH). The third is `uuid`, which `@lhci/cli` 0.15.1 asks for as `^8.3.1`
(medium, GHSA-w5hq-g745-h8pq, "missing buffer bounds check in v3/v5/v6 when
buf is provided"; fixed in 14.0.0). `overrides` moves `tmp` to 0.2.7 and
`uuid` to 14.0.2. puppeteer 25 brings `@puppeteer/browsers` 3.2.6 itself, so
that override is gone. `run.sh` starts with
`npm audit --audit-level=high`, so a HIGH or CRITICAL with a fix fails the
run. Drop the `lighthouse` override when an `@lhci/cli` release asks for
Lighthouse 13 or later.

About the `uuid` override. Dependabot could not raise `uuid` on its own,
because `@lhci/cli` 0.15.1 declares `uuid@^8.3.1`, so its security update
failed on every run (`security_update_not_possible`). The override forces
14.0.2 for the whole tree. The advisory concerns `v3()`, `v5()` and `v6()`
when a caller passes an output buffer. The only caller in this tree is
`@lhci/cli/src/collect/node-runner.js`, which calls `uuid.v4()` with no
arguments, so this tool never reached the affected code. The override is for
the alert and the failing update, not for a live exposure. `uuid` 14 is an
ES module and `@lhci/cli` loads it with `require()`, which Node 22.12 and later
allow. `tools/site-checks/.nvmrc` pins Node 22, and the full gate (`run.sh`:
axe, pa11y-ci and Lighthouse CI, whose `collect` step is the code that loads
`uuid`) passed on Node 22.23.2 with the override in place. Drop the override
when an `@lhci/cli` release asks for `uuid` 14 or later.

About the `basic-ftp` override (raised 2026-12-19). `basic-ftp` comes in
through `get-uri`, which both `@lhci/cli` (via `proxy-agent` 6) and puppeteer
(via `proxy-agent` 8) load. The override first went in at 6.2.1 for
GHSA-c475-qrg2-pj4r (#44). GHSA-5pm8-86m8-9m6r (medium, a `__proto__` fact
name in an MLSD listing crashes `Client.list()`) is fixed in 6.2.4, and the
6.2.1 pin itself was what stopped Dependabot: its security update reported
`security_update_not_possible` because every path resolved to the pinned
6.2.1. The override is now 6.2.6, the newest 6.2 patch, which also meets
puppeteer's own `^6.2.4`. Drop it when `@lhci/cli` stops bringing
`get-uri` 6 and its `basic-ftp@^5` range.

About the `css-what` override (2026-12-19). GHSA-4x64-245j-54h4 (medium,
selectors that carry raw CSS delimiters are accepted and written back out) is
fixed only in 8.1.0. The one path to `css-what` is pa11y-ci 5.0.0, then
cheerio 1.2.0, then cheerio-select 2.1.0 and css-select 5.2.2, which ask for
`^6.1.0`, so Dependabot could not raise it. The override forces 8.1.0.
`css-what` 8 is an ES module, which css-select loads with `require()`; Node
22.12 and later allow that, as for `uuid`. pa11y-ci uses cheerio only to read
a `--sitemap`, which `run.sh` does not pass, so this tool never handed it a
selector from outside. Checked with the override in place: cheerio still
parses a sitemap and a sitemap index and matches child, attribute and `:not`
selectors, and the full `run.sh` passes. Drop the override when pa11y-ci
moves to a cheerio whose css-select asks for `css-what` 8.1 or later.

About the `domutils` and `parse5` overrides (2026-12-22). Six `domutils`
advisories (high; deeply nested documents use too much CPU or overflow the
stack) cover every version through 4.0.2, and GHSA-wp8c-jm64-5g84 (high,
`parse5`) is fixed only in 8.1.1. Both come in through pa11y-ci 5.0.0 and
cheerio 1.2.0, which ask for `domutils` 3 and `parse5` 7, so `npm audit fix`
could not raise them. The overrides force 4.1.2 and 8.1.1.
Known cost: with `domutils` 4, cheerio's selectors throw `adapter.isTag is not
a function`. pa11y-ci loads cheerio at start but selects with it only to read
a `--sitemap`, which `run.sh` does not pass. Passing one now stops with that
error; it does not skip pages and pass. The full `run.sh` passes with both in
place. Drop both overrides when pa11y-ci moves to a cheerio that asks for
`domutils` 4.0.3 or later and `parse5` 8.1.1 or later.

Waiver, `glob` (GHSA-c6wh-w8c3-cv3g, medium; recorded 2026-12-19, expires
2027-03-19). The advisory: an absolute `ignore` pattern is skipped when the
`root` or `cwd` path contains braces. It is fixed only in `glob` 14.0.6.
Two packages here ask for `glob` 7: globby 7.1.1 (pa11y-ci 5.0.0) and rimraf
3.0.2 (chrome-launcher 0.13.4, inside `@lhci/cli` 0.15.1). An override to 14
was tried and rejected, because it breaks both callers. `glob` 9 and later
dropped `nonull`, so globby returns an empty list for a URL given on the
pa11y-ci command line, and a sweep would test no pages and still pass. And
`glob` 14 is no longer a callable function, so rimraf throws `glob is not a
function` (an uncaught error that ends the process) when it is asked to
remove a path with glob characters in it that does not exist. Not
affected: neither caller ever passes an `ignore` pattern. rimraf passes only
`nosort` and `silent`. globby builds `ignore` only from `!`-prefixed
patterns, and `run.sh` gives pa11y-ci no patterns at all (its URLs come from
the generated config), so globby is called with an empty list. This is a
local and CI test tool; none of it ships with the site or the apps. Review
by 2027-03-19: drop the waiver once pa11y-ci and `@lhci/cli` stop asking for
`glob` 7, or renew it with the same check.

Overriding `puppeteer` alone to 25.x, with `lighthouse` left at 12.6.1, was
tried earlier and rejected: `lighthouse` 12.6.1 did not finish its first run.
Moving `lighthouse` to 13.5.0 as well runs clean (2026-10-23, `run.sh` passes).

## N/A

- **k6 latency (PERF-01): N/A.** GitHub Pages serves the site as static
  files. This repository runs no server route whose latency it controls.
- `p95_ms` and the two LLM metrics in `baseline.json` are `null`, which is
  the declared N/A, for the same reason, and because the product has no
  model.

## Updating the baseline

Follow PERFORMANCE-STANDARD §2. When the numbers improve, update the
baseline in the same PR. When a regression is intentional, the owner signs
off in the PR that causes it. When the tools change (Lighthouse or Chrome),
re-baseline in a PR titled as a re-baseline, with the before and after
numbers. `perf/` is routed to the code owner.
