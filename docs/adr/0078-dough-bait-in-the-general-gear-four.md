# 0078. Dough bait replaces waders in the general gear four

- Status: accepted
- Date: 2026-12-09
- Approved by: Chelsea Kelly-Reif

## Context

DECISIONS 0045 gave water pages four Amazon searches that fit the water, and
left a general four for every other page: the home page, `/county/`, county
pages and waters whose name does not say whether they are still or moving.
Two of the general four are costly items (a rod and reel combo and waders),
and waders fit poorly at a pond fished from shore.

## Decision

In `GEAR_CATEGORIES`, "Fishing waders" becomes "Trout dough bait", a search
for `trout dough bait` with the same associate tag. Still and moving water
sets, `/gear/`, `/gifts/`, link count and disclosure do not change.

## Consequences

- The general four apply in every state that carries the block.
- No page's `lastmod` moves: water and county dates come from their data.
- No effect on clicks or orders is claimed. To undo it, restore the one line.
