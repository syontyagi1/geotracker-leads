# Product

<!-- impeccable:product-schema 1 -->

## Platform

web

## Users

**The owner of Stratus Engineering Associates**, a small California groundwater
and soil remediation firm. Not technical. Uses the site mainly on her phone.

Her job on the site: pick a California county, scan the currently open LUST and
Cleanup Program cases, spot the ones newly opened or reopened in the last 90
days (badged), and tap through to the GeoTracker profile.

## Product Purpose

A static web page that answers one question: which cleanup cases are open in
this county right now, and which are new?

**Success:** she finds a site in a few seconds, on a phone, with no
instructions. Any element that does not help her find a site gets cut.

## Operating Context

- Live at https://syontyagi1.github.io/geotracker-leads/. No login, no install.
- The data comes from the California Water Boards' public GeoTracker download,
  rebuilt by a nightly GitHub Actions run. The page shows its "Data as of" date.
- It is a lookup tool. The full case record lives on GeoTracker; this page gets
  her to the right one.

## Capabilities and Constraints

What it does today:

- County picker with a case count per county. The last county is remembered on
  that device.
- Search within the chosen county by name, address or city.
- Per site: business name, address, city, case type, current status, status
  date, and a link to the GeoTracker profile.
- A "New case" or "Reopened" badge with the event date. Badged sites sort
  first, most recent first; the rest sort by name.
- A note when a site's county was inferred from its city.

Fixed, and not open to change in design work:

- **What data is shown**, and the `sites.json` data contract.
- **Active case:** current status starts with `OPEN`, case type LUST Cleanup
  Site or Cleanup Program Site.
- **Badge window:** 90 days from the snapshot date.
- Syon owns these decisions. A design finding that seems to need one changed
  gets flagged, not applied.

Technical limits:

- Plain HTML, CSS and JavaScript. No framework, no build step.
- All styling in `web/style.css`.
- One data file of roughly 6,450 sites, filtered in the browser. The largest
  counties list hundreds of cases.

Out of scope: lead scores or rankings, competitor data, closed cases, email.

Terms: use GeoTracker's own words for case types and statuses. "LUST" is a
leaking underground storage tank case. "Cleanup Program" is the non-tank track.

## Product Principles

1. **Finding a site comes first.** If an element does not help her find one,
   cut it.
2. **The phone is the real product.** Wide screens are supported, not the
   target.
3. **No instructions.** If it needs explaining, redesign it.
4. **Facts, not judgments.** The page filters and sorts; the owner decides what
   matters.
5. **Be honest about the data.** Show its date, and show when something was
   inferred.

## Design Standard

Apple's Human Interface Guidelines, translated to the web. Principles only:
never Apple branding, logos, product imagery or copy.

- **Clarity.** Hierarchy from size and weight, not color. System font stack
  (`-apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif`). Text
  sized in rem so it respects the user's font settings, the web version of
  Dynamic Type.
- **Deference.** Content first, chrome recedes. Near-white background,
  near-black text, grays for secondary information. One accent color, for
  interactive elements and the badge only.
- **Depth.** Sticky header with a subtle translucent blur, holding the county
  picker and search. Hairline borders or soft shadows, rounded corners, no
  heavy outlines.
- **Layout.** Single centered column with a max width, mobile first. Cards on
  phones, a clean table on wide screens. iPhone safe-area insets respected.
- **Motion.** Short fades only.
- **Restraint.** No decorative icons, gradients or charts.

## Accessibility & Inclusion

- Tap targets at least 44px.
- Readable contrast in both light and dark mode (`prefers-color-scheme`).
- Visible focus states.
- `prefers-reduced-motion` respected.
- Text scales with the user's font size setting.
