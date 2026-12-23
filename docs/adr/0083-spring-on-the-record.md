# 0083. Spring on the record, on county pages and the home page

- Status: proposed
- Date: 2026-12-19
- Approved by: Chelsea Kelly-Reif (search review decision D6, 2026-11-17:
  build with the approved copy, merge by 2027-02-15, shown March through
  June). This record awaits her approval of the merged form.

## Context

DECISIONS 0040 gave county pages and the home page a "Winter on the record"
section: which waters CDFW's schedule listed in the last whole November to
February, from the record alone and never as a forecast. County pages are
the one California group that kept its Google position after the 2026-10-23
drop. Spring searchers arrive before CDFW posts its two-week window, and the
record now holds a whole spring (March to June 2026, starting 2025-09-14).

## Decision

- A "Spring plants in <County> County" section on each county page, after
  the winter section, and a statewide spring block on the home page, after
  the winter block. The county copy is D6's approved wording; the home copy
  mirrors the winter block's.
- "Spring" is March through June, calendar months, not a CDFW term. The
  counting is the winter sections' own (`_county_winter`, `_home_winter`)
  over the most recent whole March to June (`latest_complete_spring`).
- Shown only while the current CDFW week starts in March through June
  (`spring_block_season`). A spring the record does not cover from its
  March 1 is never shown, so an empty county is a fact about the record.
- A county page's lastmod counts the week the section appears (the first
  CDFW week starting on or after March 1) and the week it goes away (on or
  after July 1), from `spring_block_changed`.

## Consequences

- First shown in the CDFW week of 2027-03-07, over March through June 2026.
  Nothing changes on any page before then.
- No new URL, page family, link surface or affiliate link. The section links
  only to existing water pages; the home block links to county anchors.
- No effect on clicks is claimed. To undo it, remove the two template
  sections; the functions are then unused.
