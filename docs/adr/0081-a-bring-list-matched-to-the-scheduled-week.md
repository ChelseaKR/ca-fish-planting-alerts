# 0081. A bring list matched to the scheduled week

- Status: proposed
- Date: 2026-12-19
- Approved by: not yet (the wording is a draft until the owner approves it)

## Context

The Amazon Associates account (`trouttruck-20`) is closed if its links have
not referred qualifying sales by about 2027-04-17 (DECISIONS 0029). Associates
Central showed 10 clicks and 2 shipped items for 2026-11-09 to 2026-12-08;
whether both count as qualifying sales is not confirmed. GA4 recorded 7 to 8
`gear_click` events in each 28-day window read in December, against about
170 to 180 engaged sessions.

The gear block already sits on the pages people land on (0039, 0040), fits
the kind of water (0045), and offers bait in the general four (ADR 0078).
What it does not do is answer the visit. A person reading a water page the
week CDFW schedules it is the reader most likely to be going, and the block
they see is headed "Gear for this water", about three phone screens down,
with the same four links whatever the week or the species.

On 2026-12-19, 38 of the 318 California water pages that carry the block
were for waters on the current week's schedule. From March through April of
2026 the schedule listed 100 to 135 waters a month.

## Decision

A California water page that is not thin (0041), and whose water CDFW's
schedule lists this week or later, changes in three ways. Every other page,
and the same page once the week has passed, is as before.

1. **Matched four.** `site.water_bring_list` takes the soonest listed week
   from the current one on. The four searches follow the species listed for
   that week (trout, or catfish when catfish alone is listed), the kind of
   water (`cfpa.water_kind`), and the season the week starts in: November to
   February winter, March to May spring, June to September summer. The
   season's item takes the place of the landing net, so the count stays
   four. October has no season item, and a species with no entry keeps the
   fixed four: nothing is guessed.
2. **Why, in a sentence.** Each link is followed by one sentence of general
   fishing know-how, as on `/gifts/` (0047). The bait entries say to check
   the water's rules before buying.
3. **One in-page link.** The status block gains a line after the calendar
   box that jumps to the list and says its links are affiliate links to
   Amazon before anyone follows it (the pattern of 0072). It is not an
   affiliate link and carries no click event.

The heading becomes "What to bring to" the water, and the sentence before
the fixed text names the scheduled week, repeats that plants are subject to
change, and says what the list is for.

## What does not change

- The pages that carry links, the number of links on each, the tag, Amazon's
  disclosure sentence, the non-endorsement sentence, the "Affiliate links"
  label before the links, and `rel="sponsored nofollow noopener"`.
- Category searches, never a product: no brand, price, rating or image, and
  no sentence says an item was tried.
- The click event and its `water` placement label. No new event.
- Other states' water pages, county pages, the home page, `/gear/` and
  `/gifts/`.
- Where the block sits. Moving it above the planting history is a separate
  branch (`feat/gear-above-history`).

## Consequences

- The words depend on the water's own listings and the current week, which
  the page's `lastmod` already counts (`_rollover_sensitive`), so no page
  changes while its `lastmod` says it did not (0040). A test holds this.
- The privacy page describes "a short list of gear links" instead of
  quoting the old heading, which a scheduled water's page no longer shows.
- `STILL_WATER_GEAR` and `MOVING_WATER_GEAR` are untouched. The branches
  that reorder the still-water four (ADR 0079) and move the block above the
  planting history each conflict with this one in one hunk (a test helper,
  and the block's include in `water.html.jinja`); whichever merges second
  needs that hunk resolved by hand.
- No effect on clicks or orders is claimed. GA4 cannot tell the two block
  states apart, because the placement label is shared; that was chosen over
  adding a label. To undo it, have `water_bring_list` return `None`.
