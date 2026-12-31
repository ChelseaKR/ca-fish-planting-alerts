# 0079. Still water gear lists bait and bobbers first

- Status: accepted
- Date: 2026-12-18
- Approved by: Chelsea Kelly-Reif

## Context

DECISIONS 0045 gave lake, pond and reservoir pages four Amazon searches:
a rod and reel combo, dough bait, bobbers and a landing net, in that order.
Most visitors to those pages are checking when a park lake is stocked and
likely own a rod already, yet the first link, the one most likely to be
tapped, was the costliest item.

## Decision

`STILL_WATER_GEAR` lists "Trout dough bait" and "Fishing bobbers" first,
then "Trout rod and reel combo", then "Landing net for trout". No link,
label, search term, wording, tag or disclosure changes. River, creek and
general sets do not change.

## Consequences

- Every still water page that carries the gear block changes, in every
  state, without its `lastmod` moving (that date comes from the water's
  data).
- No effect on clicks or orders is claimed; at about 8 clicks a month GA4
  cannot show one. To undo it, restore the old order.
