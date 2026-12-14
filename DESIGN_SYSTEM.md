# MAD Trader design system

Visual specification v1 · English · Desktop first · Design only

**Brand**

MAD Trader

Mitch' Automatic Day Trader

The product owner approved the Mission Control mockup as the primary reference. The image was unavailable for inspection or copying in this workspace. The intended location is `docs/design/mission-control-reference.png`. No substitute was created. The values and arrangements below interpret the written brief. Verify them against the approved image when available. Any numbers in that image are illustrative and carry no performance expectation.

See [UI specification](UI_SPEC.md) for screen behavior and metric definitions.

## Visual hierarchy

Use charcoal surfaces, clear system typography and generous alignment. Give combined simulated equity the strongest typographic emphasis. Keep the simulation label, data age and emergency stop visible even when the user scrolls. Use electric blue to express selection and direct attention to evidence. Reserve saturated red for losses, errors and emergency actions. Avoid background decoration, glowing borders, large gradients and animated prices.

## Color tokens

| Token | Hex | Role |
|---|---|---|
| canvas | #101216 | Page background and navigation rail |
| surface | #191D24 | Cards, chart and table body |
| raised | #222833 | Menus, drawers, hover rows and chart tooltip |
| divider | #343D4B | Decorative separators and subtle 1 px card edges |
| control | #8593A8 | Necessary control outlines and chart reference lines |
| text | #F4F7FC | Headings, primary values and labels |
| secondary | #B9C4D5 | Body copy, neutral results and axis ticks |
| muted | #9DAAC0 | Metadata and unavailable values |
| accent | #54A5FF | Selected navigation, primary buttons, combined equity series |
| focus | #9CD6FF | Keyboard outline on charcoal |
| gain | #48DBA3 | Positive change, explicitly confirmed pass |
| loss | #FF808B | Negative change, errors, critical alerts and stop button |
| caution | #FFCC70 | Delayed, stale, unconfirmed or degraded states |
| comparison | #C3ABFF | Consensus comparison series |
| ink | #0B111B | Text and icons on solid accent or loss buttons |

Use text tokens directly on canvas, surface or raised. Keep neutral labels legible without reducing parent opacity. Use ink on bright fills. Use an outline, text and a symbol together for selected, blocked and warning states. Decorative borders never serve as the only indication of control boundaries.

## Typography and numbers

Use the native system sans stack (system-ui, -apple-system, BlinkMacSystemFont, Segoe UI, sans-serif). No font download. Use tabular lining figures for values, times, ticks and percentages. Align numeric columns right and keep currency codes adjacent to amounts.

| Role | Size / line height in px | Weight |
|---|---|---:|
| Combined equity | 36 / 44, compact 28 / 36 | 600 |
| Page title | 26 / 34 | 600 |
| Portfolio value | 22 / 28 | 600 |
| Section or dialog title | 17 / 24 | 600 |
| Body, controls and navigation | 14 / 20 | 400 or 500 |
| Metadata, chart ticks and badges | 12 / 18 | 500 |

Use sentence case for actions, the exact product name and title case for named destinations. Use relative text sizing in implementation. Allow zoom and wrapping. Never truncate a risk state, currency, amount or stop action. Shorten labels before reducing type size.

## Layout tokens

- Spacing scale in px: 4, 8, 12, 16, 20, 24, 32, 48. Use 8 between related items, 16 between cards, 20 inside desktop cards, 24 at the page edge and 32 between major sections.
- Rounded corners in px: 6 for controls, 12 for cards, 16 for dialogs. Use pill shapes only for short state badges. Use a single 1 px separator and no card shadow. Floating layers may use a soft black shadow.
- At 1280 px and above use a 224 px left rail, 72 px sticky header and 12 fluid content columns, capped at 1680 px. At 1024-1279 use a 72 px icon rail with accessible names and tooltips, 16 px gutters and 12 columns.
- At 768-1023 use a menu drawer, eight columns and 16 px page padding. Below 768 use one column, 12 px page padding and a two-row sticky header. Keep simulation and stop controls in the first row. Keep stop feedback above any overlay.
- At 320 px width or 200% zoom, allow content to grow vertically. Only bounded data tables may scroll horizontally. Reflow key figures and preserve full text alternatives to charts.

## Component rules

| Component | Appearance and behavior |
|---|---|
| Navigation item | 44 px minimum height, 20 px outline icon, label, active blue edge and selected text. Announce current page. |
| Metric card | Label, value, signed change, comparison period, source time and one named detail link. Show currency once per independent value group. |
| Primary and secondary buttons | Blue fill with ink text for primary. Outlined neutral secondary. Distinguish hover, pressed, focus, pending and disabled visually and in accessible state. Give disabled actions a reason. |
| Emergency stop | Solid loss color, ink stop-square icon and visible “Emergency stop” label. Keep separated from ordinary actions. Never hide in a menu or rely on a tooltip. |
| State badge | Icon, concise state and adjacent timestamp. Pair shape and wording with color. Keep controller, connection and market states independent. |
| Tables and feeds | 44 px minimum actionable rows, stable headers, numeric alignment, restrained dividers and named drill-down links. No row reordering while focused. |
| Evidence drawer | 440 px preferred width, full screen on compact displays. Show context and source identifiers before raw details. Preserve filter and focus on close. |
| Empty, loading and error panels | Retain card title and dimensions. Show “Loading”, “No records”, “Unavailable” or a specific error with recovery action. Never seed a placeholder with an apparent balance or healthy status. |

## Chart grammar

Use horizontal grid lines, short time ticks with an explicit zone, a labeled vertical axis and a visible zero line for returns. Keep time spacing proportional. Draw combined equity in solid blue, Consensus in dashed lavender and the benchmark in dotted secondary gray. For an individual comparison use solid blue for the selected portfolio and remove combined equity. Label every series directly or in a matching keyed legend. Use 2 px strokes and distinct point shapes at the cursor. Preserve series identity across gains and losses.

Do not smooth lines across missing observations. Mark gaps, stale tails and delayed points with text and a distinct pattern. Never extrapolate. Include unit, time, value and data condition in the tooltip and equivalent table. Avoid dual axes, decorative 3D and color-only distinctions.

## Accessibility and motion

Target WCAG 2.2 AA. Require contrast of at least 4.5:1 for normal text, 3:1 for large text and 3:1 for essential graphics and controls. Use a 2 px focus outline with a 2 px dark separation on bright fills. Maintain 44 by 44 px interaction targets and keep focus clear of sticky regions.

Provide a skip link, semantic headings, visible labels and logical tab order. Enter or Space activates buttons. Escape closes a drawer and restores focus. Announce critical changes immediately and batch routine updates politely. No flashing or auto-scrolling. Use 120-180 ms transitions for ordinary state changes and disable motion under reduced-motion preferences. Stop feedback is immediate.

Validate the future interface with keyboard-only navigation, a screen reader, reduced motion, narrow screens and enlarged text. Token contrast checks alone cannot certify the rendered interface.
