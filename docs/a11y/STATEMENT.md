# Trout Truck website: accessibility statement

> **DRAFT, not approved and not published.** This is proposed public wording.
> Chelsea must approve it before it is linked from the site or quoted
> anywhere. Nothing on the site links to this file yet. Every claim below is
> limited to what `docs/a11y/ACR.md` (2026-11-19) and the automated site
> checks show; check it against them again before approving.

- **Draft date:** 2026-12-19.
- **Covers:** the Trout Truck website, <https://trouttruck.com>.
- **Does not cover:** the iOS and Android apps, which would each need their
  own review, and other sites the website links to (see "Content from other
  sites").

## Our target

We aim for the website to meet the Web Content Accessibility Guidelines
(WCAG) 2.2 at Level AA.

## Where things stand

**This is not a claim that the website conforms to WCAG 2.2 AA.** No one
using a screen reader has tested the site yet. What has been done:

- **An audit on 2026-11-19**, written up as an Accessibility Conformance
  Report ([`ACR.md`](ACR.md)). It used automated tools, keyboard-only runs of
  every interactive control, checks at 320 CSS px width, at
  200% text size, with forced colors and with wider text spacing, and a
  reading of the site's templates, stylesheet and scripts. No
  assistive-technology user took part. It found one defect, the "Skip to
  main content" link not moving keyboard focus, which has since been fixed.
- **Automated checks on every change to the site.** Each change is checked
  with axe-core, pa11y-ci, Lighthouse and a 320 CSS px reflow check. The run
  on 2026-12-19 (commit `7659e4b`) checked 136 pages and found no axe
  problems, no reflow problems, 136 of 136 pages passing pa11y-ci, and every
  Lighthouse accessibility assertion passing.

## Known limitations

- **No screen-reader testing yet.** The report's conclusions about what a
  screen reader announces rest on code and accessibility-tree evidence only.
  Five criteria still need a person with a screen reader to confirm them:
  1.3.1 Info and Relationships, 1.3.2 Meaningful Sequence, 2.4.3 Focus
  Order, 4.1.2 Name, Role, Value, and 4.1.3 Status Messages. The planned
  walkthrough is Appendix A of the report.
- **Browser notifications were only partly tested.** The keyboard run of
  "Alert me about this water" reached "Setting it up" and no further, so its
  success and failure messages were not heard or seen in a test, and "Stop
  these notifications" was not reached in a run.
- **The automated checks cover a sample of pages.** They cover every
  California page and a sample of the other states' pages, not every page
  the site builds.
- **The apps are not covered** by this statement.

## Content from other sites

Links to state agencies' pages, Google Calendar, OpenStreetMap, Amazon,
Ko-fi and Lake Notice leave this site, and those pages are not covered here.
Apple Calendar's subscription sheet and the browser's own location and
notification prompts belong to the operating system or the browser. Google
Analytics has no visible part on the site except the footer's "Opt out of
analytics" button, which the report covers.

## Tell us about a problem

If something on the site is hard or impossible to use, please tell us
through the support page, <https://trouttruck.com/support/>, or open an
issue in this repository. Say which page and what happened.
