---
name: Stratus County Site Browser
description: A calm, phone-first lookup page for active cleanup cases by California county.
colors:
  accent: "#6b46c1"
  accent-soft: "rgba(107, 70, 193, 0.1)"
  background: "#fbfbfd"
  surface: "#ffffff"
  text: "#1d1d1f"
  text-secondary: "#6e6e73"
  hairline: "rgba(0, 0, 0, 0.1)"
  control-border: "#8e8e93"
  accent-dark: "#b69cff"
  accent-soft-dark: "rgba(182, 156, 255, 0.16)"
  background-dark: "#111113"
  surface-dark: "#1c1c1e"
  text-dark: "#f5f5f7"
  text-secondary-dark: "#a1a1a6"
  hairline-dark: "rgba(255, 255, 255, 0.12)"
  control-border-dark: "#6e6e73"
typography:
  title:
    fontFamily: "-apple-system, BlinkMacSystemFont, Segoe UI, Roboto, sans-serif"
    fontSize: "1.647rem"
    fontWeight: 700
    lineHeight: 1.15
    letterSpacing: "-0.02em"
  site-name:
    fontSize: "1rem"
    fontWeight: 600
    lineHeight: 1.3
  body:
    fontSize: "1rem"
    fontWeight: 400
    lineHeight: 1.45
  support:
    fontSize: "0.882rem"
    fontWeight: 400
    lineHeight: 1.35
  detail:
    fontSize: "0.824rem"
    fontWeight: 400
    lineHeight: 1.35
  caption:
    fontSize: "0.765rem"
    fontWeight: 600
    lineHeight: 1.45
rounded:
  control: "10px"
  card: "14px"
  pill: "999px"
spacing:
  card-gap: "10px"
  gutter: "16px"
  column-gap: "24px"
components:
  field:
    backgroundColor: "{colors.surface}"
    textColor: "{colors.text}"
    rounded: "{rounded.control}"
    padding: "0 14px"
    height: "44px"
  button:
    backgroundColor: "{colors.surface}"
    textColor: "{colors.accent}"
    rounded: "{rounded.control}"
    padding: "0 18px"
    height: "44px"
  button-hover:
    backgroundColor: "{colors.accent-soft}"
  badge:
    backgroundColor: "{colors.accent-soft}"
    textColor: "{colors.accent}"
    typography: "{typography.caption}"
    rounded: "{rounded.pill}"
    padding: "1px 10px"
  site-card:
    backgroundColor: "{colors.surface}"
    textColor: "{colors.text}"
    rounded: "{rounded.card}"
    padding: "12px 36px 12px 14px"
---

# Design System: Stratus County Site Browser

How the finished page looks and why. Written from the code on 2026-12-13. The
values live in `web/style.css`; if the two disagree, the stylesheet is right
and this file needs updating. Who the page is for is in `PRODUCT.md`.

## Overview

The page follows the principles of Apple's Human Interface Guidelines,
translated to the web. It uses no Apple branding, imagery or copy. The list of
sites is the content, and everything else stays quiet around it.

**Key characteristics:**

- One column, designed for a phone first.
- Hierarchy from size and weight, not color.
- One accent color, which means "you can tap this" or "this is new".
- Light and dark modes follow the device.

## Colors

Near-white, near-black, grays, and one purple.

### Primary

- **Purple** (#6b46c1 light, #b69cff dark): the card arrow, the "GeoTracker
  profile" text, the Clear search button, focus rings, and the new or reopened
  badge. Syon chose the color.
- **Soft purple** (the same purple at 10% light, 16% dark): the badge
  background, and the tint on a card or button when pressed or hovered.

### Neutral

- **Background** (#fbfbfd / #111113): the page.
- **Surface** (#ffffff / #1c1c1e): cards, the table, fields and buttons.
- **Text** (#1d1d1f / #f5f5f7): title, site name, address, typed text.
- **Secondary text** (#6e6e73 / #a1a1a6): data date, labels, result count, case
  type, status, footer.
- **Hairline** (10% black / 12% white): card edges, table lines, and the line
  under the pinned bar.
- **Control border** (#8e8e93 / #6e6e73): fields and buttons only. At least 3:1
  against its surroundings, so a field can be found in bright light.

### Named Rules

**The One Accent Rule.** If it is purple, it is tappable, focused, or new.
Nothing else is purple.

## Typography

**Font:** the device's own system font (`-apple-system, BlinkMacSystemFont,
"Segoe UI", Roboto, sans-serif`). Nothing to download, and it looks native.

### Hierarchy

Pixel sizes are at the default text setting.

- **Title** (700, 28px): the page title only.
- **Site name** (600, 17px): the strongest text in each card.
- **Body** (400, 17px): typed text and messages. On phones, fields use 16px.
- **Support** (400, 15px): address and result count.
- **Detail** (400, 14px): case type, status, and the data date on wide screens.
- **Caption** (13px): field labels and badge at 600; footer, and the data date
  on phones, at 400.

### Named Rules

**The Body Size Rule.** 1rem is the body text size, 17px by default. Every font
size is in rem, so all text grows together when the user asks for larger text.
On touch devices, Safari's `-apple-system-body` sets it, which is meant to
follow the iPhone Text Size setting. **Not yet confirmed on a real iPhone.**

**The 16px Field Rule.** Text in a field never goes below 16px on a phone.
Below that, iPhone Safari zooms the page when the field is tapped.

## Layout

- **Column:** centered, at most 960px wide, with a 16px gutter on phones.
- **Under 900px:** each site is a card, 10px apart.
- **900px and up:** the cards become rows of one table: name and address, case
  type, status, link. The case type column is at least 9rem so "Cleanup Program
  Site" stays on one line.
- **Pinned bar:** only the county picker and search stay on screen while
  scrolling, about 88px tall. The title and data date scroll away.
- **New results:** changing county or searching moves to the top of the list,
  stopping just below the title.
- **Safe areas:** the page uses Safari's default insets. Do not add
  `viewport-fit=cover` without also adding `env(safe-area-inset-*)` padding.

## Elevation & Depth

Nearly flat.

- **Cards and table, light mode:** a barely visible shadow (`0 1px 2px` and
  `0 2px 8px`, both black at 4%) plus a hairline.
- **Dark mode:** no shadow. The lighter surface and hairline do the work.
- **Pinned bar:** a translucent background (80% light, 75% dark) with a 20px
  blur, so the list is faintly visible passing under it. Solid where blur is not
  supported.

## Shapes

- **Fields and buttons:** gently rounded (10px).
- **Cards and the table:** slightly rounder (14px).
- **Badge:** a full pill.
- **Borders:** always 1px.
- **Drawn marks:** two thin chevrons, one for the picker and one for the card.
  Both show what a control does; neither is decoration.

## Components

### County picker and search

Side by side at every width, with visible labels above. At least 44px tall.
Focus adds a 2px purple outline and border. Faded to 50% until the data loads.

### Site card

The whole card is one link to the GeoTracker profile, opened in a new tab. The
name is the real link and is stretched over the card, so a screen reader and the
keyboard get one link per site. Order: badge if any, name, address, case type,
status with its date, and a note if the county was inferred.

- **Phone:** a purple chevron on the right says it opens.
- **Wide:** the words "GeoTracker profile" replace the chevron.
- **Hover or press:** soft purple tint. **Focus:** 2px purple outline inside the
  card edge.

### Badge

"New case · Oct 16, 2026" or "Reopened · …". It always carries the words and the
date, so it never relies on color alone.

### Button

One exists: "Clear search", shown when a search finds nothing. White or dark
surface, purple text, 44px tall.

### Messages

- **No results:** names the county searched, says closed cases are not listed,
  and says what to try next.
- **Load failure:** "Couldn’t load site data. Try reloading the page."

### Motion

Only 0.15s fades on borders and tints. Turned off when the device asks for
reduced motion.

## Do's and Don'ts

### Do:

- **Do** cut anything that does not help the owner find a site.
- **Do** keep tap targets at least 44px tall.
- **Do** keep text at 4.5:1 contrast or better, and field borders at 3:1 or
  better, in both modes.
- **Do** set font sizes with the named roles in `web/style.css`.
- **Do** check changes at 390px and 1280px wide, in light and dark.

### Don't:

- **Don't** use purple for anything that is not tappable, focused, or new.
- **Don't** add decorative icons, gradients, charts, or heavy outlines.
- **Don't** pin anything beyond the picker and search.
- **Don't** size text in px, except the 16px floor for fields on phones.
- **Don't** change what data is shown, the active-case definition, or the 90-day
  badge window as part of design work. Those are Syon's decisions.
