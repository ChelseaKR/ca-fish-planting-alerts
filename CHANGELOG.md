# Changelog

All notable changes to Trout Truck (repository `ca-fish-planting-alerts`) are
recorded here. Format: [Keep a Changelog 1.1.0](https://keepachangelog.com/en/1.1.0/).
Versions will follow [Semantic Versioning 2.0.0](https://semver.org/spec/v2.0.0.html)
once releases exist. No release has been tagged yet (#3).

"PR N" is a pull request in the original repository, which stays private.
This repository was republished with a new history on 2026-09-18
(`docs/adr/0014-republished-as-a-new-public-repository.md`).

## [Unreleased]

### Added

- Site: eight California water pages say the name people search for them
  by, from a reviewed table (`pipeline/data/water_search_names.json`), for
  example "It is also known as Lake Skinner." on Skinner Lake's page. The
  lede always carries it and the description does when it fits; the title
  and heading keep CDFW's name. A page drops the name if CDFW renames the
  water. Wording is a draft pending review.

### Changed

- Site: a California water page whose water is on CDFW's schedule this week
  or later heads its gear block "What to bring to" the water and matches its
  four Amazon searches to that week: the species listed, lake or river, and
  the season (ADR 0081). Each link gains a sentence of why it helps, and the
  status block gains one in-page link to the list. Same pages, same count of
  links, same tag, disclosure and rel values; every other page is unchanged.
  The privacy page says "a short list of gear links" in place of naming the
  old heading.
- Site: the general four gear searches offer "Trout dough bait" in place of
  "Fishing waders" (ADR 0078). They show on the home page, `/county/`, county
  pages and water pages whose name says neither still nor moving water,
  in every state that carries the block. River and creek pages keep waders.
  Tag and disclosure are unchanged.

### Fixed

- California reads again after CDFW changed its schedule page: the rows now
  come from the page's own "Export" button (ADR 0077).
- A California read that is refused no longer stops the other states. The
  site publishes California's last good data, dated and marked as not
  updating, and `publish-health` fails until it reads again.

### Added

- Site: "Spring on the record" on California county pages and the home page
  (ADR 0083, search review D6). From the CDFW week of 2027-03-07 through
  June, each county page lists the waters CDFW's schedule listed from March
  through June 2026, and the home page names the counties with the most.
  A record of what was scheduled, never a forecast; hidden the rest of the
  year and whenever the record does not cover that spring.
- Site: California water pages answer the visit in the first screen
  (DECISIONS 0054). The status block opens with one sentence saying whether
  the water is on CDFW's schedule this week, when it is next, or when it was
  last, and the calendar subscribe action now sits right under it. Each
  same-county water link says where that water stands, with this week's
  waters first. URLs, titles and H1s are unchanged.
- Docs: an Accessibility Conformance Report for the website against WCAG
  2.2 Level A and AA (`docs/a11y/ACR.md`), based on the VPAT 2.5 Rev WCAG
  edition, with the evidence for each criterion, a third-party content
  note, and the screen-reader walkthrough still to do (#5). The apps are
  out of its scope. README and `docs/RESPONSIBLE-TECH-AUDITS.md` link it.
- Site: California water pages put their sitemap `lastmod` in their
  structured data as `dateModified`, as every other dated page family
  already does. The dates under "Last on the schedule" and after "as of" in
  the status block are now in `<time datetime>` elements. The words a reader
  sees are unchanged. Tennessee's pages are unchanged.
- Tests: what a search or AI-answer crawler may do with every sitemap page
  (`pipeline/tests/test_crawler_access.py`). ChatGPT sent 59 of the site's
  122 engaged visits in the 28 days to 2026-11-17, and the only crawler a
  test named was Bingbot, at the site root. Now robots.txt must let
  Bingbot, OAI-SearchBot, ChatGPT-User, GPTBot, PerplexityBot and ClaudeBot
  fetch every sitemap page (longest rule wins, as the engines read it); no
  sitemap page may carry noarchive, nocache, nosnippet or max-snippet:0;
  and every page with no robots noindex must be in the sitemap, the only
  list IndexNow picks from. No page, robots.txt or sitemap changes.
- Site and calendar feeds: a Ko-fi tip line (DECISIONS 0073). Every water
  page ends with "Trout Truck is free and made by one person. You can leave
  a tip on Ko-fi.", the second sentence a plain link, and every event in
  California's and Tennessee's calendar feeds ends its description with
  "Free calendar from Trout Truck, made by one person. Tips:" and the full
  https address. No Ko-fi script, image or widget, no GA4 click label, and
  nothing in the snapshots the apps read. The owner lifted the 2026-11-27
  freeze (0042) on 2026-11-17 for this line only. California's feed now
  escapes and folds its lines with `cfpa.ics`, so no line passes 75 octets
  or cuts a multi-byte character.
- Site: California water pages end their gear block with one line to the
  gift guide (DECISIONS 0072), "Shopping for someone who fishes? Gift ideas
  for a trout angler, a short list of practical items. That page's links are
  affiliate links to Amazon.", shown only by builds dated 2026-11-27 through
  2026-12-26 and only while /gifts/ is built. No other page changes.
- Massachusetts (DECISIONS 0071): when ArcGIS Hub flags its copy of
  MassWildlife's layer stale, the reader also reads Hub's metadata once
  (after the Crawl-delay), and the failed check keeps the layer's last edit
  and record count. The freshness job calls the state "waiting", a warning
  and not a red job, while that edit is older than the allowance too. The
  MA hub and water pages say why the read fails, in the approved words.
- Site: a "Gifts for trout anglers" page at /gifts/ (DECISIONS 0047), built
  only by daily publishes dated on or after 2026-11-27, when the 0042 freeze
  ends. Eleven practical items with a sentence each on
  why it helps at a lake or pond, Amazon search links under the /gear/ rules,
  and, once on, a short disclosed link from the home page.
- Site: each schedule or plan state's hub lists its own winter (DECISIONS
  0070): every water the agency's data dates from November through February,
  with each date at the agency's precision, after "Coming up". Tennessee's
  shows 98 waters from TWRA's file. The hub's description and its llms.txt
  line name the winter. A state whose data has no winter date gets no
  section, and report states get none.
- Site: county, region, species and state pages put their data date in
  their structured data as `dateModified`, the same date as the page's
  sitemap `lastmod` (the day its data last changed, never the build date).
  Answer engines such as ChatGPT, which sends the site most of its engaged
  visits, read both. California water pages get the same one line after
  the water-convert branch (0054) merges. Pages with no data date (about,
  gear, privacy) still carry none.
- Site: a free web push test (DECISIONS 0069). The calendar box of every
  California and Tennessee water page gets a third option, "Alert me about
  this water", which subscribes that browser to one water. After each
  publish, `cfpa.push` compares the live snapshot with the new one on the
  same records the calendar feed carries (listed days and weeks, this week
  or later) and sends one message per changed water, in the pages' words:
  "scheduled, not confirmed", the agency named, a link to the water page;
  a TBD month, a past week, a cold start and a water CDFW no longer lists
  never send. The store and sender are Terraform under `infra/web-push`
  (Trout Truck's own AWS account, not applied here); the privacy page gains
  a section; an iPhone in a Safari tab gets the Home Screen two-step
  instruction instead of a button, with the manifest that needs. Off, and
  byte for byte as before, until the `PUSH_API_URL` and
  `PUSH_VAPID_PUBLIC_KEY` variables are set. The 60-day read and the kill
  rule are in 0069. `make pushlambda` (in `verify`) tests the service;
  `make pushinfra` validates the Terraform.

- Publish: a freshness watchdog job (DECISIONS 0065). After the data commit,
  `make freshness` reads each live state's committed history and the job
  goes red when a state's last successful read is older than 7 days (a
  state module may declare its own allowance; a manual import counts from
  its download time; a state behind an off flag is not checked). The job
  summary names the state, its last good read and the age. The data commit
  and the deploy never wait on it, and it opens no issue. Before, a state
  whose feed was refused was one warning in a green run: Tennessee's was,
  for 23 days.

- Site: /llms.txt now lists the other states' hub pages with each agency's
  last read time and whether the latest check failed, every California
  county page with its Atom feed, the calendar-feed address pattern, the
  time California's schedule was read in this build, and a short note on how
  to read a page's status words. Before, an assistant reading the file found
  the sources and the Atom feeds but no state or county page, no calendar
  feed and no read time. The pages and robots.txt are unchanged. GA4 shows
  AI assistants (all chatgpt.com) as the site's largest engaged channel.

- Site: a Tennessee water page has the same calendar box as a California
  one and a calendar feed of its own, `/tn/water/<slug>/feed.ics`
  (DECISIONS 0064). A TWRA day is a one-day all-day event, a "week of"
  Sunday is a seven-day event, and a "TBD <month>" is never an event, only
  words in the calendar's description. Every event credits TWRA, says the
  date is scheduled and not confirmed, gives the data's source and date,
  and links the water page. Massachusetts, Michigan and New York pages are
  unchanged; the decision says what each would need.

- Site: a California water page has a calendar box right after the status
  badge, with one button for Apple Calendar and one for Google Calendar,
  which is the way in on Android phones (DECISIONS 0062). Before, the only
  subscribe link was an inline webcal:// link more than a phone screen down,
  which Android does not open without an extra app. The privacy page says
  how the Google Calendar link works.

- Tennessee can be loaded from TWRA's downloadable CSV by hand,
  `make import-tn-csv CSV=...`, while tn.gov refuses the automated read
  (DECISIONS 0061). The header must match TWRA's columns exactly. Pages then
  say the data is from TWRA's published schedule file and its download
  date, and a later failed automated check doesn't relabel it.

- Android: About has a "Write to the developer" row that opens your email
  app addressed to chelsea@chelseakr.com, with the app version in the
  subject (DECISIONS 0057). Alerts keep their one button, "Mute this water".

- Android: the introduction asks which state you fish, from the snapshot's
  list, with none chosen (DECISIONS 0053). Skipping opens Browse on the list
  of states instead of California. A state whose updates have stopped says
  "Updates paused since <date>" there, on the States sheet and in Browse's
  state menu. iOS is unchanged until the App Review Board answers.

- Site: gear that fits the water (DECISIONS 0045). A water page whose name
  says lake, pond or reservoir offers dough bait and bobbers; one that says
  river or creek offers spinners and spoons and waders; any other keeps the
  general four. On California water pages the gear block now follows the
  planting history table instead of "About this water". Five thin water pages
  that earned a Search click stay indexed (`KEEP_INDEXED_PATHS`), Eagle Lake
  among them.

- Site: a plain-language terms of use page at /terms/, linked from every
  page's footer next to privacy and listed in the sitemap. It names who runs
  the site, says the stocking data can be wrong or late and is not fishing
  regulations, repeats the Amazon Associates disclosure, and sets California
  law. Not reviewed by an attorney.
- Site: winter on the record (DECISIONS 0040). Each county page lists the
  waters CDFW's schedule listed there from November through February of the
  most recent whole winter, with the weeks each was listed, and the home
  page gives the statewide count and the counties with the most listed
  waters. Shown only when the record covers that winter from November 1, and
  worded as a record, not a forecast. The home page and `/county/` carry the
  disclosed gear block (placements `home`, `counties`); from November
  through February the home page's block adds one cold-weather search. County
  h1s say "stocking and planting schedule", and `/county/` says CDFW was the
  Department of Fish and Game (DFG) before 2013.

- Android: New York, as on iOS. The app reads New York's `plan` semantics
  and `approximate` periods (NYS DEC's own words, such as "April - third
  week, 2026", never shown as a date), sells it as `state_ny`, and for a
  bought, unmuted New York favorite shows a reminder at 9 a.m. on the first
  day of each planned period of 31 days or less (`ReminderPlanner`,
  `ReminderWorker`). The purchase sheet uses the iOS sheet's words
  (`PaywallCopy`): no "forever", one payment per state, how Restore
  purchases works, and when that state's data was last read, said plainly
  before the buy button when the newest check failed. The widget digest is
  version 3. `docs/ANDROID-RELEASE.md` and `android/README.md` list all
  five Play products to create.

- App: each state's purchase sheet says when that state's data was last
  read, and says plainly before the buy button when the newest check of the
  agency's page failed (`PaywallCopy`). Its footnote no longer says
  "forever"; it says one payment per state, no subscription, and that
  Restore purchases brings it back on a new device. New York's product
  description now says "Reminders", which is what its purchase adds.
  `docs/app-store/LISTING-MULTISTATE.md` is the listing for the multistate
  version, checked against App Store Connect's limits and the StoreKit file
  by `StateProductListingTests`, and `docs/app-store/OWNER-STEPS.md` lists
  the four products to create. More StoreKit Test cases cover New York, a
  refund, a failed purchase and Ask to Buy for a state.

- The Amazon gear block now appears on each California county page and on
  each other state's water page whose data terms permit commercial reuse
  (Tennessee on the live site; Massachusetts, Michigan and New York also
  pass), with the same four search links, Amazon's disclosure, and a
  non-endorsement sentence naming that page's own agency. One template,
  `_gear_block.html.jinja`, serves every page kind; California water pages
  are unchanged. Clicks carry placement `county` or `state_water`
  (`docs/DECISIONS.md` 0039; `pipeline/tests/test_site_affiliate.py`).

- County pages answer "<county> trout planting schedule" from the data. The
  meta description names this week's waters, or the soonest later week and its
  waters, or the last week a county water was listed (each county's own, so no
  two are alike). A "Recently on the schedule" table lists the county's latest
  four earlier weeks with a listed water, each linked to its `/week/` page,
  and says so in words when there is none. A list links the other counties of
  the same CDFW region, and the iOS app line now appears on county pages too
  (placement `county`). Water pages link each past listed week in their
  history table to its `/week/` page. A county's sitemap `lastmod` also counts
  the day another county in its region first appeared, since it now links to
  it (`docs/adr/0013`, addendum 2026-10-23;
  `pipeline/tests/test_site_county_search.py`).

- `make verify` runs Greenlight, a third-party App Store and Google Play
  preflight scanner, on the iOS app, the widget extension and the Android
  project (`scripts/check_greenlight.py`, `make greenlight`). It fails on any
  critical or high finding. The scanner is built from a pinned commit
  (v0.2.0) into `build/tools/bin` and its module hash is checked after the
  build; CI installs Go for it, and a skipped scan fails in CI. Locally, with
  no Go, the gate prints `SKIPPED: greenlight not installed` and the last line
  of `make verify` says the run is not a full pass. Negative controls seed a
  missing privacy manifest and a restricted SMS permission in copies of the
  targets (`pipeline/tests/test_check_greenlight.py`). The widget extension's
  Info.plist now declares `ITSAppUsesNonExemptEncryption` false, as the app's
  already does.

- After each production deploy, the pages that are new or changed since the
  previous deploy are announced to IndexNow (https://www.indexnow.org/documentation)
  so search engines can crawl them sooner. The list comes from comparing the new `sitemap.xml` with the live one. Only https URLs on this site's own
  host, only built pages without a robots noindex, at most 10,000 a request. A
  failed or refused announcement logs a notice and never fails the deploy. No
  secret is involved; the key file served at the site root is public by design.

### Security

- Web push service (DECISIONS 0074): limits on the two routes that take no
  token. One network gets 20 calls a day (counted under a keyed code of the
  address that changes daily and expires, never the address); the service
  takes 100 new subscriptions a day, 100 live on one water and 2,000 in
  all; over a limit it answers 429 with `Retry-After`. A subscription must
  hold only the fields a browser gives, with keys of the exact length and
  encoding and a `p256dh` on the curve; a browser's call is at most 4 KB.
  One address spelled two ways is one row. A subscription a push service
  refuses three sends in a row is removed, unless every delivery to that
  service was refused. A send call stops starting deliveries after 90
  seconds and reports how many it skipped. The table has a ceiling on its
  request units a second. The privacy page's push section says what the
  per-network count keeps. Applying it is an owner step
  (`infra/web-push/README.md`).

### Changed

- Site: on a California water page the gear block, with its affiliate links
  and disclosure unchanged, now sits above the "Planting history" table
  instead of below it (DECISIONS 0045, addendum 2026-11-24). No other page
  changes.
- Site: Google Analytics loads only on trouttruck.com and never in an
  automated browser (`navigator.webdriver`, as Playwright, Puppeteer and
  headless Chrome set it), so local builds and scripted checks are not
  counted as visits, and neither are their link and App Store clicks.
  Nothing on any page, the opt-out or the privacy policy changes.
- Site: on lake, pond and reservoir pages the four gear searches now list
  "Trout dough bait" and "Fishing bobbers" before "Trout rod and reel combo"
  (ADR 0079). Same four links, words, tag and disclosure; only the order
  changes.
- CI: `publish-health` fails its run when the live site is unhealthy (ADR
  0076). It still opens or updates its issue, and still closes it on
  recovery; until now the run stayed green and the issue (#168) was the
  only signal. A state is unhealthy when its last good read is older than
  the freshness job's allowance (7 days, DECISIONS 0065), not after 3 days
  of failed reads, so Tennessee's weekly hand-loaded file (0061) is not red
  most days. Massachusetts, waiting on MassWildlife (0071), is listed
  apart and does not fail the run. Ages are measured from the snapshot's
  build, so a publish that did not deploy is one finding. The issue gets a
  comment only when the failing findings change (a hidden marker line in its
  body records them), and is found by listing open issues, not by search.
  Tennessee's runner block (connection reset, only from the runner) and
  Massachusetts' stale Hub copy are upstream; no reader changed.
- Site: the Ko-fi tip link at the end of a water page opens in the same tab
  (DECISIONS 0073, addendum 2026-11-17). It was the only link on the site
  that opened a new tab, and it did not say so. `target="_blank"` and the
  `rel="noopener"` that went with it are gone; the sentence is unchanged, and
  so is the plain-text tip line in the calendar feeds.
- Site: the `/states/` page title no longer says "all 50 states"; it lists
  the states the site carries. README states how Tennessee is loaded
  (hand import of the 2026-11-07 CSV, DECISIONS 0061).
- Site: the privacy and about pages and the privacy page's search description
  no longer say "no tracking", alone or in a list, with analytics or web push
  on or off. A test holds this in every build. The wording matches PR #144. The privacy page's "Last updated" date is now 2026-11-08.

- Apps: national wording (DECISIONS 0049). The introduction (now version 2)
  opens with trout stocking schedules from state wildlife agencies instead of
  California's schedule, and its last page is "Never more precise than the
  agency". About names every unlocked state from the snapshot, says the app
  is not affiliated with any state wildlife agency, and states California's
  week-only rule as California's. The widget, Watch complication and
  Shortcuts descriptions no longer name CDFW. Android's alert channel is
  "Stocking alerts". No state picker yet.

- iOS and Android: honest wording from the 2026-11-05 Android audit
  (findings 2, 3 and 5). A water CDFW added for an upcoming week now leads
  with it ("Next scheduled: the week of 2026-11-08. Last scheduled for the
  week of 2026-10-04"), on the water page and in the share text. A week that
  isn't over and lists no waters says "No waters are listed for that week
  yet. CDFW often adds waters after a week begins.", the site's words; an
  ended week keeps the definite line. The widget never shows "0 favorites":
  it says "No favorites scheduled yet this week", the Lock Screen circle shows
  the fish alone, the watch corner reads "None yet this week", and the
  locked widget and watch say "No waters are listed yet" for an empty week. The
  introduction says "No account needed." instead of claiming no tracking.
- Pipeline: the publish workflow runs twice a day, at 13:17 and 01:17 UTC
  (06:17 and 18:17 Pacific Daylight), instead of once. Waters CDFW adds to a
  week during the day now reach the site that evening instead of the next
  morning. The support FAQ, the how-to-read guide, `llms.txt` and the
  declared crawl budget in `docs/LICENSES-AND-ATTRIBUTION.md` say "twice a
  day". Owner decision D1, 2026-11-05.
- Android: launches free, with nothing for sale (DECISIONS 0044). Alerts,
  New York's reminders and the Favorite waters widget are free in every
  state, and no screen shows a price, a purchase or Restore purchases. The
  build carries no Play Billing library and no BILLING permission. One
  Gradle property, `troutTruck.androidFreeTier`, brings the per-state
  purchases back; CI builds both.
- Site: the privacy page describes the Android app as free, with nothing
  for sale. It names one Google library on Android (Play In-App Review), says
  the current build has no Play Billing, and says purchases are handled by
  Apple on iPhone only. The terms page no longer says every app is sold: it
  says the iPhone app is sold through the App Store. The iPhone wording is
  otherwise unchanged. Both pages are dated 2026-11-04.
- Site: thin water pages (DECISIONS 0041). A water page in any state with
  fewer than two dated stocking rows is `noindex,follow`, left out of
  `sitemap.xml`, and carries no Amazon gear block; it stays built and linked.
  Pages with two or more rows keep all three. On the 2026-10-30 data that is
  701 of 1,836 water pages. One page Search Console shows people find is kept
  indexed. No new page families until 2026-11-27 (DECISIONS 0042).

- The privacy page no longer says the iPhone app has an Apple Watch app or
  watch complications; the 1.0.0 binary has neither (the watch target is
  unreleased). `docs/APP-STORE.md` and the Android README now say that
  only California and Tennessee are sold today, because the published
  `snapshot/v2.json` lists only those two. `tests/test_site_privacy_accuracy.py`.
- Three claims from the 2026-10-21 structured-data audit now match what the
  site does. /about/ says in visible text the license stated for the snapshot,
  from the same constant that already feeds the Dataset and the /data/ page
  (`DATASET_LICENSE_URL`); the default is still none, because the license
  choice is the owner's. The "Water locations" paragraph on /about/ says the
  pages show no map or coordinates today, instead of describing map
  locations. While the App Store switch is off, the support FAQ's two app
  answers say the iPhone app is not in the App Store yet; the launch flip
  restores the earlier wording from the same `APP_STORE_LIVE_DEFAULT`.
  `tests/test_site_audit_fixes.py`.

### Added

- States wave 2 (DECISIONS 0034), each its own one-time purchase in the
  app: Michigan (the DNR's stocking data, trout stocked into public water
  since 2021, with the DNR's reporting lag said beside it), Massachusetts
  (MassWildlife's report of stockings done, read through ArcGIS Hub), and
  New York (DEC's spring stocking plan in DEC's own words, such as "April -
  third week", never turned into dates). New York favorites get a reminder
  when a planned period begins. The app's v2 reader now leaves out a state,
  a semantics, a status or a precision it does not know instead of refusing
  the file, so an install keeps refreshing when the pipeline adds one first;
  a malformed file still keeps the last good snapshot.
- A page for each past week on record at `/week/YYYY-MM-DD/` (the waters CDFW's schedule listed that week, by county, each linked to its water page) and an index at `/week/`, with canonical URLs, structured data and sitemap entries whose `lastmod` comes from the data. The current week stays the home page; removed entries and empty weeks are left out, and a week with fewer than 8 listed waters is noindex,follow and out of the sitemap (DECISIONS 0038). `tests/test_site_weeks.py`.
- An open-data page at `/data/` and CSV and JSON files under `/data/v1/` (current schedule and weekly history for California, and for Tennessee in its own files), with a data dictionary, written by the site build from `snapshot/v2.json`. Linked from the footer and the about page. The page states the source and terms (CDFW Conditions of Use) and adds no license of its own; choosing one is the owner's call (`DATASET_LICENSE_URL`).

- Region pages at `/region/<slug>/` for each CDFW region that has a water
  (Northern, North Central, Bay Delta, Central, South Coast, Inland Deserts),
  named with CDFW's own labels: the waters scheduled this week and the week
  after, the region's counties, per-water calendar feeds, a breadcrumb, a
  sitemap entry, and links from the home page, the county index and each
  county page. `tests/test_site_region.py`.
- Species pages at `/species/trout/` and `/species/catfish/`, one for each
  species with a listed plant in the data: the waters CDFW has scheduled for
  this week and for next week, by CDFW region with county and water links, a
  unique title and description, a canonical URL, a breadcrumb, `CollectionPage`
  structured data (no new schema.org type) and sitemap entries. Linked from the
  home page and `/county/`. `tests/test_site_species.py` pins each rule with
  negative controls.
- Share cards: link previews now show a 1200x630 card (`og:image`,
  `twitter:card=summary_large_image`, alt text) drawn at build time by
  `pipeline/src/cfpa/share_cards.py`, one per kind of page (home, county,
  water, region, species, and state when other states are built). Each carries the site name, a title that says "scheduled",
  never "stocked", and the date CDFW's schedule was last checked. Five to six PNGs
  of about 28 KB, not one per page. Pillow is the new dependency; its bundled
  font is the only font used and none is fetched. Replaces the 600x600 icon
  as the preview image (`assets/social-card.png` is no longer published).
- Amazon Associates gear links on California water pages (DECISIONS 0029):
  four generic Amazon search links per water under "Gear for this water", each
  `rel="sponsored nofollow noopener"` and tagged `trouttruck-20` from one
  constant, with Amazon's disclosure, a plain affiliate sentence and a note that
  the links are Trout Truck's and CDFW does not endorse them or Amazon beside
  them; a "Gear links" section on the privacy page. On the website alone: none in the
  iOS app, the other pages, the data or the feeds, and no added tracking.
  `tests/test_site_affiliate.py` pins each rule with negative controls.
- A "What to bring" guide at `/gear/` (DECISIONS 0030): a seasonal packing
  list for anglers, with a link to CDFW's license page and Amazon search links
  per category (tagged, `rel="sponsored nofollow noopener"`, disclosed before
  the first link and after the last). Linked from each water page's gear block
  and the footer. Website only; `tests/test_site_gear_guide.py` pins the rules.
- Launch readiness for the App Store (DECISIONS 0028): the website's App
  Store surfaces follow one committed value, `APP_STORE_LIVE_DEFAULT`, which
  stays `False` until launch day; a test fails if the banner, badge, links,
  `MobileApplication` data and click event ever disagree; the event
  `app_store_click` (placement, link type) replaces `app_store_badge_click`
  and obeys the same privacy rules; `scripts/preflight_app_store_live.py`
  checks the listing before the flip; `docs/LAUNCH-CHECKLIST.md` lists the
  steps.
- Search and sharing markup from a 2026-10-19 audit: every page carries
  `og:image`, `twitter:image`, `twitter:title` and `twitter:description`; the
  support page carries a `FAQPage` that matches its visible questions and
  answers; and, once `APP_STORE_LIVE` is on, the home and support pages carry
  a `MobileApplication`. The home title is shorter (docs/adr/0013, addendum).

- Water locations for maps, from public-domain USGS data (GNIS and the
  National Hydrography Dataset), matched by name and county and never
  guessed: a water with several same-name candidates, or none, has no
  location. `cfpa-geocode` builds `pipeline/data/water_locations.json`
  offline; the owner can settle ambiguous waters in
  `pipeline/data/water_location_overrides.json`. Snapshot v1 is unchanged.
  The about page credits the USGS and the Census Bureau (DECISIONS 0024).
- "View on map" (OpenStreetMap), printed coordinates and, for a point inside
  the water, structured-data `geo` on each California water page that has a
  location; a "Sort by closest to me" button on the home page that runs in the
  browser after a press and sends nothing; a "Your location and map links"
  section in the privacy policy (DECISIONS 0024, addendum 2026-10-20).
- More states, each a one-time purchase in the one app (DECISIONS 0025).
  Tennessee's trout stocking schedule from TWRA is on the site and in the
  app, with each date as precise as TWRA gives it: a day, the week of a
  Sunday, or a month with the day not set. Browsing and history are free in
  every state; alerts and the widget are a purchase per state. California's
  Full Access is unchanged, so buyers keep everything they have.
  Massachusetts and Michigan are built but not fetched: their data hosts'
  robots.txt files could not be read.
- `snapshot/v2.json` and `schema/snapshot.v2.json`: every state, what its
  records mean (a schedule or a report) and their precision.
  `snapshot/v1.json` is unchanged for installed 1.0 builds.
- Site: `/states/`, a hub page per state and a page per water under
  `/<state>/water/<slug>/`. Every California URL is unchanged.
- App: a state picker in Browse, a States screen with each state's
  purchase, restore, and per-state alerts and widget.

- A four-page introduction on first launch: what the app is, finding
  waters, favorites and what full access adds, and why it says a week and
  "scheduled". Swipe or tap Continue, or skip it. About can show it again.
- "Mute this water" on a planting alert turns that water's alerts off
  without opening the app. The water stays a favorite. Turn its alerts back
  on with the Alerts switch on its page or a swipe in Favorites.
- Opening a water clears its alerts from Notification Center.
- Haptics when a pull to refresh finishes (a warning if the check failed)
  and when full access unlocks.
- iPad. At full width, Browse and Favorites show the list beside the
  water's page, with the search field always at the top of the list, and a
  Refresh button (Command-R). The iPhone layout is used in Slide Over,
  narrow splits and at the accessibility text sizes. The full-access sheet
  opens at full height. The iPad turns to every orientation.
- Trout Truck on Apple Watch, part of full access: your favorite waters
  with a "This week" tag or their next scheduled week, each water's next
  and last scheduled weeks, and a "Next favorite" complication for watch
  faces and the Smart Stack. It shows what the iPhone app sends, so it
  needs the iPhone app and makes no network request. "Mute this water"
  works from an alert on the watch too.
- The app may ask for an App Store rating with iOS's own prompt, and only
  when someone goes back from a water's page: after opening a planting
  alert, or from the third launch on with at least one favorite. Never on
  the first launch, never over another screen, at most once per app
  version, 120 days apart and three times a year. Nothing is offered for a
  rating. Any state's alerts and favorites count; nothing depends on which
  state was bought. About has a "Rate Trout Truck" row that opens the App
  Store's review page (DECISIONS 0035).
- A round Lock Screen size for the Favorite waters widget: how many of
  your favorites are scheduled this week.
- A California water page with nothing on CDFW's schedule this week or later
  now lists the other waters in its counties that are scheduled, each with
  its week, and links the county page. It is built from the snapshot alone,
  and the page's sitemap `lastmod` moves when one of those waters changes.
- Website: Tennessee water page titles follow the same 60-character rule as
  California's (brand included), with "TN" in place of "Tennessee" when the
  name would not fit. The h1 and the page keep "Tennessee".
- Website: when CDFW's schedule lists nothing for the current week, the home
  page leads with "Next scheduled" and "Most recently scheduled" tables, each
  row with its own week, and its meta description says the week lists no
  plants. It says that is not that there are no fish. A failed or stale fetch
  is still refused before any page is built.

### Fixed

- Site: no page names an app any more while the launch switch is off, the
  leftovers of the fix below. The about page loses "The iOS app has no
  analytics of any kind" and its privacy heading's "the app collects
  nothing". The privacy page covers the website only ("Covers this
  website."): its app sentences, its "The apps" section and its iOS gear
  line are gone, never replaced by a "no tracking" claim, and every version
  of it is dated 2026-11-21. The support page asks "What does this site
  know about me?" instead of "What does the app know about me?". The terms
  page loses "The apps" and names no App Store (dated 2026-11-21), and the
  app lines on `/states/` and on every state hub are gone. The about,
  privacy and support meta descriptions name the website only. No URL,
  title, H1, canonical, sitemap lastmod, feed, llms.txt or snapshot changes.
  With the switch on, every one of these pages keeps its app wording. A fix
  to existing pages, which DECISIONS 0042 allows. Guarded by
  `pipeline/tests/test_site_no_app_promise.py`, which now also reads a
  build as production makes it today (analytics on) and one with analytics,
  web push and ads on.

- Site: no page promises an iPhone app any more. Apple's rejection was
  upheld on 2026-11-17 (DECISIONS 0073), so "An iOS app ... is on its way"
  is gone from the calendar box of every California and Tennessee water
  page, from every county page and from the home page. The about page's
  app section is now "Is there an app?" ("No. Trout Truck is a website. To
  follow a water, subscribe to its calendar on the water's page..."), and
  the support page asks "Can I get an alert when a water is scheduled?"
  and answers it with the calendar; its "restoring a purchase" question is
  removed. The FAQPage structured data changes with it. `cfpa.launch_check`
  no longer requires the "not in the App Store yet" sentence while the
  switch is off and now flags it on any page; `APP_STORE_LIVE` itself is
  unchanged and still turns the app wording back on. No URL, title, H1,
  description, sitemap lastmod, feed or snapshot changes. A fix to existing
  pages, which DECISIONS 0042 allows. Guarded by
  `pipeline/tests/test_site_no_app_promise.py`, which reads every file the
  build writes with the switch off and on.

- Site: "Skip to main content" moves keyboard focus into the page (WCAG 2.2
  SC 2.4.1). In Chrome, Enter on it scrolled to the page body but left focus
  behind, so the next Tab went to the header's first link and the link
  skipped nothing. `<main>` can now take focus from the link (it is not a
  Tab stop) and draws no ring of its own. Every page type, one attribute in
  the shared layout; no word or visible style changes. Found by the
  2026-11-19 accessibility conformance audit.

- Site, from the 2026-11-17 accessibility sweep (keyboard, zoom and forced
  colors in Chromium and WebKit; none of these is something axe, pa11y or
  Lighthouse measures). No sentence on any page changes.
  - "Sort by closest to me" keeps keyboard focus after it is pressed. It
    disabled itself while the browser asked about location, which dropped
    focus to the top of the page, where it stayed. It now reports busy with
    `aria-disabled` and ignores a second press while it waits.
  - Each link in the footer's row keeps a 24px-tall target. On a phone the
    row wraps to lines 21px apart, so links sat closer together than WCAG
    2.2 SC 2.5.8 allows.
  - The two calendar buttons, and the push button, keep an edge when the
    browser forces colors (Windows High Contrast). Without a border they
    became bold link text.
  - "Alert me about this water" (off in the live build): focus follows the
    press, to "Setting it up" while the browser works and then to the words
    that say what happened, or back to the button when it can be pressed
    again. Before, focus fell to the top of the page and a screen reader
    heard nothing when the alert was set. The empty status line also stays
    in the page, so what is written to it later is announced.

- Site: a Tennessee water page's calendar box heading is an h2, not an h3
  straight after the h1, so a screen reader's heading list no longer skips
  a level; it looks as before, and California pages are unchanged. A test
  checks every page of a multistate build for a skipped level, which axe's
  WCAG rules do not.
- Site: the 404 page, served at any missing address, names the other
  states' `<state>/water/<name>/` addresses and links each state's page,
  instead of saying only that a water CDFW never scheduled has no page.
  A California-only build keeps the old wording.
- Site: the about page no longer says every date on the site is a week:
  that is California's, and other states' dates are at each agency's own
  precision. It links the other states' pages too.
- Site: the web push control no longer stays on "Setting it up..." for good
  when the browser's notification worker fails to install, or when stopping
  fails before it reaches the service. It shows the box again with what
  went wrong. Tested under node with a stand-in browser.

- Pipeline: Massachusetts no longer calls a stale file a good check
  (DECISIONS 0063). ArcGIS Hub marks its copy of MassWildlife's layer
  stale; the copy was built 2026-10-13 (150 rows; the layer has 155). The check now fails,
  the last good data is kept, and the pages say the check failed.

- Site: a state water page whose latest check failed no longer says
  "Nothing later is on TWRA's schedule right now" when the last good read
  has no later date. It says nothing later was listed when the file was last
  read, on that date, and that the agency may have listed later dates since.
  The meta description drops "nothing later listed" the same way. Tennessee's
  checks have failed since 2026-10-15 while TWRA's file, checked 2026-11-07,
  lists 2027 dates for waters such as Doe River.
- Tennessee reads TWRA's 2027 schedule. "TBD 12/2027" in the STOCKING WEEK
  column is a month ("December 2027"), never a week. A "week of" date that
  isn't a Sunday (four in the 2026-11-05 file) is skipped, never moved to a
  guessed Sunday, and named in the run log; the whole file is refused only
  when more than 10 rows (or 2% of rows) are like that.
- Site: a state hub whose latest check failed no longer says an empty week
  is "not a failed read", or that "nothing else is on the schedule". It says
  what the file last read holds, and that the check failed.
- iOS and Android: a state whose latest check failed (Tennessee since
  2026-10-15) never shows its old weeks as current. The widget and watch rows
  say "Couldn't check TWRA's schedule since 2026-10-15", Favorites and the water
  page say so, the alerts footer says alerts are paused, and Siri answers
  that the schedule couldn't be checked instead of naming an old week.
- Michigan: a stocking the DNR revises is no longer shown twice. The DNR's
  CSV is its whole database, so a row it no longer has is marked
  `withdrawn` in `pipeline/data/states/mi.json` (kept, never deleted) and
  left out of the snapshot and the site. This removes the two ghost
  Manistee River rows (Kalkaska, 10,874 brown trout; Wexford, 14,558) and
  their site-less water pages on the first run. A file that drops more than
  25 rows at once is refused instead.
- Water 501572 (North Fork Willow Creek, Madera) is no longer placed: GNIS
  lists two streams with that name in the county. The geocoder now keeps a
  same-name stream that has no NHD flowlines as a candidate.
- County pages keep past and upcoming scheduled weeks apart: a new "Scheduled
  for later weeks" table lists each water and week after the current one, and
  the history table reports each water's latest week through the current week,
  so a later week no longer hides a current plant.
- Tennessee (and other non-California) pages judge "this week" and the
  upcoming window against the build date, not the date of the last good fetch.
  The freshness line now says when the failed check ran, which read is the last
  good one, and the range of dates in the data.
- The release workflow's preflight no longer fails on the first release.
  With no earlier `v*` tags its list of earlier builds is empty, and the
  macOS runner's bash 3.2 treated that empty list as an unbound variable
  under `set -u`. The workflow checks now reject that pattern in any
  `run:` step.
- Website: an empty current or next week no longer reads as final. CDFW
  posts most of a week's waters after the week begins (47% were listed at
  Sunday's run and 86% by Wednesday over seven weeks), so water, county,
  region, species and home pages now say "Not on CDFW's schedule yet, as of"
  the last check, and the badge says "None scheduled yet". Weeks that are
  over keep the definite wording.
- Website: "Closest to me" now ranks the 14 Los Angeles, Orange and Ventura
  park lakes on the week of 2026-11-01's schedule that no federal feature
  names (Echo Park, Hollenbeck, Kenneth Hahn, Hansen Dam and others). Each
  takes CDFW's own point from its Planting Location dataset (BIOS ds2897,
  CC BY 4.0) as a cited override, credited to CDFW on its page and never
  called a point inside the water. Kings River, Below Pine Flat Dam stays
  unplaced as a stream reach. A test holds every water on that week to a
  location or an explicit unknown.
- Website: a water page's "Subscribe" link is now `webcal://`, so a phone or
  desktop calendar subscribes and keeps polling instead of importing a
  one-time copy. The https `.ics` link stays, labeled "download a one-time
  copy". Feeds now carry `REFRESH-INTERVAL;VALUE=DURATION:PT12H` and
  `X-PUBLISHED-TTL:PT12H` (the site publishes once a day). Event UIDs are
  unchanged.

## [1.0.0] - 2026-10-02

The first App Store release of Trout Truck for iPhone: version 1.0.0,
build 2, free to download in the United States.

Build 2 removes the device name from the Shortcuts description after App Store processing rejected build 1 (ITMS-90626).

Trout Truck shows the California Department of Fish and Wildlife's fish
planting schedule on your iPhone, a week at a time. Browse every water on
the schedule by region and county, or search by name, an earlier name or
county, and see which waters are scheduled for the current week. Each
water has its week-by-week history of scheduled plants. Favorite the
waters you fish; favorites, browsing and history are free. The schedule
lists the week a plant is scheduled for, never a day, and CDFW notes that
plants are subject to change, so the app says "scheduled", not "planted".

An optional one-time purchase, Full Access ($9.99), adds a local
notification when a favorite appears on a new week's schedule, and a Home
Screen and Lock Screen widget for your favorites. The app checks for a
newer schedule on launch and in the background, says which week it is
showing and when it last checked, and keeps the last good schedule on
screen when a check fails. It also has a Shortcuts and Siri action, a way
to share a water, and support for VoiceOver, Dynamic Type and dark mode.
Trout Truck collects no data, has no accounts and shows no ads. It is not
affiliated with or endorsed by CDFW.

The detailed list below covers the app, the website and the data pipeline
behind both.

### Added

- `make appstore` (part of `make verify`): an App Store readiness check
  for the iOS app. It fails on version or build-number drift between the
  app and widget, a target that isn't iPhone-only, the wrong team ID, a
  missing export-compliance flag or launch screen, a privacy manifest that
  declares tracking or collected data, a required-reason API the code calls
  without declaring it, a non-Apple import in shipped code, a push
  entitlement, or an incomplete or translucent app icon (#3).
- `ios-release` workflow: dispatched with a signed `vX.Y.Z` tag on the tip of
  `main`, it verifies the tag against `.github/allowed_signers`, builds only
  the commit it was dispatched from (and refuses a tag on any other), checks
  the tag matches
  `MARKETING_VERSION` with a higher build number and a CHANGELOG section,
  tests and archives the app unsigned, reads the version back out of the
  built app, and drafts a GitHub Release. It never signs or uploads (#3).
- `docs/app-store/OWNER-STEPS.md`: the one ordered list of owner steps to
  App Store submission. The listing file gains the App Privacy reasoning
  per Apple data category and the age-rating answers, and the screenshot
  script can make an optional 6.5" set (`SCREENSHOT_CLASS=6.5`) and
  refuses a bundled snapshot more than 7 days old, because the app now
  refreshes on launch and would show a different week from the one the
  script picked its waters from.
- The iOS app's version is 1.0.0 (build 1) for the first App Store release,
  free to download with the $9.99 in-app purchase as built, United States
  only (DECISIONS 0018). `make appstore` requires a CHANGELOG section for
  the app's version, and the release workflow requires it to be dated.
- A daily pipeline over CDFW's Fish Planting Schedule. It keeps an
  append-only history per water, publishes a schema-validated snapshot
  (`schema/snapshot.v1.json`) for the app, and builds a static site with a
  page and a subscribable `.ics` calendar for every water (PR 1).
- An iOS app (SwiftUI) over the same snapshot: favorite waters, background
  refresh, and a local notification when a favorite appears in a new week
  (PR 2). It also has a one-time StoreKit 2 purchase (PR 7), a first-run welcome
  screen (PR 8), and a way to share a water (PR 9). The app is not yet in the
  App Store.
- App: a Shortcuts and Siri action, "When is <water> scheduled in Trout
  Truck?", answered from the schedule already on the device: the week the
  water is next scheduled for (a week, never a day), or that it isn't on
  the schedule for that week or later and when it last was. It always
  names the schedule's week, says when that week has ended, and makes no
  network request.
- A curated species-name table, so one species is never split across two
  spellings (PR 6).
- Site: page titles and descriptions for search, a privacy page and a
  support page, and copy that says when the schedule was last checked (PR 14).
  The product is named Trout Truck (PR 16).
- Site: Google Analytics 4 on every page. It does not load when the browser
  sends Global Privacy Control or Do Not Track. The app still collects
  nothing (PR 20). An "Opt out of analytics" control in the footer is
  remembered on the device (PR 31).
- App: the About screen says the app is not affiliated with CDFW (PR 19).
- App: tapping an alert opens that water's screen, under Favorites, even
  when the tap launches the app. An alert that arrives while the app is
  open shows as a banner. A `trouttruck://water/<id>` link opens a water
  the same way, for the Home Screen widget. It makes no network request.
- Site: a page for every county with a water on the schedule, and an index
  of them by CDFW region. Water pages link their county pages and the other
  waters in them. Pages carry schema.org structured data: breadcrumbs, the
  water as a place, and the schedule history as a dataset, but no events,
  because a plant is a scheduled week. There is a place for the Search
  Console verification tag, and the owner steps are in
  `docs/SEARCH-CONSOLE.md` (ADR 0013).
- App: a Home Screen and Lock Screen widget, "Favorite waters": which of
  your favorites are on CDFW's schedule this week, a later week, or not
  listed, each with its week. It reads what the app already downloaded,
  through an App Group, and makes no network request. When the week ends
  it stops saying "this week", and a failed check or a missing schedule is
  said plainly. Tapping a water opens it. The widget is part of full
  access (DECISIONS 0015): before the purchase it says so, shows no
  favorites, and a tap opens the purchase screen. A purchase, a restore or
  a refund redraws it at once.
- A root `make verify` that runs every lint, type, test and security gate,
  and runs in CI (PR 18). CodeQL, workflow scanning, and a weekly scan of the
  full history for secrets (PR 21).
- App: Favorites has search (name, a name CDFW used before, or county) and
  a county filter, swipe to remove, pull to refresh, and the schedule's
  week at the top. A favorite the schedule no longer lists is shown as
  such, and can be removed, instead of the list saying there are no
  favorites. Browse has a county filter within the chosen region, and its
  search matches every word typed and earlier names too.

### Changed

- The vendored portfolio standards in `docs/standards/` move from v3.0.0 to
  v3.0.1, replaced as one set from the signed tag. v3.0.1 is a patch release
  (re-verified stamps, text corrections, and tooling fixes) with no control,
  threshold, or gate change.
- The vendored portfolio standards in `docs/standards/` move from v2.0.0 to
  v3.0.0, replaced as one set. v3.0.0 re-verifies the three documents whose
  quarterly recheck had lapsed and adds the advisory Discovery and Adoption
  standard.
- The App Store screenshot script also filters Browse by the chosen
  region's county with the most waters on the week's schedule. Browse
  lists waters alphabetically, and on 2026-10-02 none of Northern Region's
  scheduled waters were on its first screen, so the first screenshot would
  have shown no "This week" badge.
- Site: a water page's planting history says "Scheduled" and "Schedule
  changed" where it printed the raw values "listed" and "removed", the words
  the app uses. A page that shows a changed week explains it in a sentence:
  CDFW listed that week earlier and later removed it from its schedule. The
  snapshot and the history keep their values.
- The pipeline records a well-formed schedule table with no rows as an empty
  week instead of failing the run (PR 4).
- App: the one-time purchase unlocks local notifications. Favorites and
  browsing are free, and there is no longer a cap on favorites (PR 12).
- App: the screen before the notification permission prompt says, point
  by point, what an alert is (one per new week for a favorite, naming the
  week, never a day), that it is made on the device, that no other
  notifications come, and, before purchase, that alerts need full access.
  It scrolls at the largest text sizes. It shows only while iOS hasn't
  asked yet. About offers "Turn on notifications" while iOS hasn't asked,
  and "Open notification settings" once they're off, and re-reads the
  setting on return from Settings.
- Site: water page titles read "<water> (<county> County) <species> planting
  schedule", with the species from the data, so the catfish-only park lakes
  are no longer called trout waters. A water with nothing listed this week
  or later says so plainly, and says that this does not mean there are no
  fish (ADR 0013).
- App: the accent color is the icon's green (a lighter green in dark mode),
  instead of the default blue, and keeps 4.5:1 contrast in both. Adding
  or removing a favorite gives a haptic tap. Pull down on Browse to check
  for a newer schedule now. Launch no longer decodes the bundled 1 MB
  snapshot when the downloaded one is at least as new, which halves the
  decoding at launch once a schedule has been downloaded.
- App, site and docs use American English throughout: the tab and its
  buttons say "Favorites", About says "Data source and license", and the
  site's privacy and about pages use American spellings too. Saved favorites
  and the published snapshot are unaffected: the on-disk file
  (`favourites.json`) and the snapshot's `licence` field keep their original
  spelling. The screenshot `03-favourites.png` is now `03-favorites.png`.

### Fixed

- Site: a catfish-only water's calendar feed is named "<water> catfish
  planting schedule", and a water with both species "trout and catfish
  planting schedule", to match its page. It said "trout" for every water.
  Only the calendar's display name changes: each feed's address and every
  event's ID stay the same, so nothing duplicates in a subscribed calendar.
- App: Product > Archive works. The shared scheme built both test targets
  for archiving, and in the Release configuration their `@testable` imports
  can't resolve, so every archive failed before signing was reached. The
  test targets are still built for testing, running and analysis.
- The daily publish run had never succeeded, because the freshness check
  read CDFW's stated week start as "today". It now compares weeks. The same
  change stops a plant that ages off the page from being recorded as
  canceled, and stops the run from crashing on a water whose rows have
  all aged off (PR 13).
- The daily run refuses a CDFW page that is showing its "Current-Future
  Plants" or "Past Plants" view instead of the full window. Before, a
  Current-Future response (the real 2026-09-14 capture has zero rows) would
  have marked almost every earlier listed plant `removed` and published a
  snapshot saying nothing is scheduled. The run now stops with a
  `run refused -- nothing published` line that names the view, and history,
  the snapshot and the site are untouched. The daily run's own request is
  unaffected. Not seen in production.
- App: the shared Xcode scheme points at the right StoreKit configuration
  file (PR 24).
- App accessibility: at the largest text sizes a water's "This week" tag
  moves under its name instead of squeezing it, and the purchase sheet
  scrolls and wraps its title instead of cutting off. Text that was below
  4.5:1 contrast (the tag, "Schedule changed" in orange, "Unlocked" in
  green, a purchase error in red, the purchase sheet's gray body text over
  its see-through half-height background) now uses the label colors on an
  opaque sheet, with the color kept on the symbol. Gray text (county
  names, species, captions, footnotes, section headers) is darker: iOS's
  own gray measured 3.3:1 to 3.4:1 in light mode, and the app's grays now
  meet 4.5:1 on every background in light and dark mode without Increase
  Contrast, keeping primary, secondary and tertiary as distinct steps. An
  automated accessibility audit (`AccessibilityAuditUITests`) covers every
  main screen and the purchase sheet at the default size in light and
  dark mode and at the largest size, and fails on any contrast finding in
  the app's own text, "nearly passed" included. The smoke test no longer
  taps the Region row by mistake.
- App: it checks for a newer schedule on launch and on return to the
  foreground, at most every 6 hours (30 minutes after a failed check).
  Before, a fresh install showed the schedule bundled at build time until
  iOS ran the background task. Browse now says which week the schedule is
  for and how the last check went. A failed check or an ended week is said
  plainly, and the last good schedule stays on screen, labeled with its
  week (PR 37).
- App: the water screen and the share text say "Last scheduled for the week
  of …", not "Last planted …". CDFW publishes scheduled plants, which are
  subject to change, not confirmed ones (PR 37).
- A water CDFW drops from both its schedule table and its water picker no
  longer stops the daily run for every water. It is left out of that run's
  snapshot and site, its history is kept, and the run prints a warning that
  names it; it returns when CDFW lists it again. More than five at once
  refuses the run as a likely truncated page. Every refusal on the snapshot
  path (a water with no alias entry, a county with no region, a schema
  failure) is now one `run refused -- nothing published` line instead of a
  traceback. Not seen in production.

### Security

- The publish job pins every action to a commit, keeps no dependency cache,
  secret-scans the data it is about to commit, and opens an issue when a run
  fails (PR 21).
