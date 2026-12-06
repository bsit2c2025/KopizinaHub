# Kopizina Design System

This is the visual source of truth for the rebuild. Its palette and component rules take precedence over early CSS values in the HTML prototype; use the prototype for composition and responsive behavior. See [`AGENTS.md`](../AGENTS.md) for repository and security guidance.

## Token map

```text
project:
name: "Kopizina Web Platform"
description: "Design system for Kopizina's customer-facing landing site, coworking/café reservation portal, and admin sales & analytics dashboard built with plain HTML5, CSS3 custom properties, and Django templates."
stack: "Django Templates + Semantic HTML5 + Vanilla CSS3 (No JS/CSS Frameworks)"
version: "1.0.0"

tokens:
colors:
light:
primary: "#3D5A45"          # Forest Sage (Primary CTAs, active reservation slots, main brand actions)
primary_hover: "#2E4534"    # Deep Pine Hover
primary_foreground: "#FAF4EC"
secondary: "#F2C94C"        # Warm Ochre Gold (Promos, vouchers, highlight tags, active accents)
secondary_hover: "#C48A28"  # Roasted Amber Hover
secondary_foreground: "#4A2511"
accent_sage: "#7D9B7E"      # Soft Muted Sage (Schedule advisory bars, secondary badges)
brand_espresso: "#4A2511"   # Roasted Espresso (Headings, high-contrast borders, brand wordmark)
background: "#FAF4EC"       # Warm Oatmeal Cream (Main page canvas)
surface: "#FFFFFF"          # Pure Paper White (Cards, reservation tickets, admin data tables)
surface_alt: "#F3EAE0"      # Warm Linen (Table headers, subtle wells, input backgrounds)
text_primary: "#2C1810"     # Dark Roast Ink
text_secondary: "#6E584B"   # Warm Mocha Muted Text
border: "#4A2511"           # Crisp Espresso Structural Border
border_subtle: "#DFD3C3"    # Soft Kraft Divider
success: "#3D5A45"          # Open / Confirmed / Paid
warning: "#C48A28"          # Pending / Limited Seats
error: "#B83A2D"            # Closed / Cancelled / Overdue
info: "#4E6E81"             # Virtual Office / Informational
dark:
primary: "#7D9B7E"          # Illuminated Sage (Primary CTAs in dark mode for >= 4.5:1 contrast)
primary_hover: "#94B395"
primary_foreground: "#1C130E"
secondary: "#F2C94C"        # Warm Lamp Glow Gold
secondary_hover: "#FFD966"
secondary_foreground: "#1C130E"
accent_sage: "#3D5A45"      # Deep Forest Surface Accent
brand_espresso: "#FAF4EC"   # Warm Cream Inverted Ink
background: "#1C130E"       # Late-Night Espresso Roast (Main dark canvas)
surface: "#281C15"          # Warm Dark Walnut (Cards, modals, dashboard panels)
surface_alt: "#34251C"      # Elevated Roast Surface (Table headers, inputs)
text_primary: "#FAF4EC"     # Warm Oatmeal Ink
text_secondary: "#C9B9AC"   # Steamed Milk Muted Text
border: "#7D9B7E"           # Crisp Sage Structural Border
border_subtle: "#453328"    # Subtle Dark Wood Divider
success: "#7D9B7E"
warning: "#F2C94C"
error: "#E06C5E"
info: "#7FA6BD"

typography:
families:
display: "'Fraunces', 'Cooper Black', Georgia, serif"
heading: "'Plus Jakarta Sans', 'Outfit', system-ui, -apple-system, sans-serif"
body: "'Plus Jakarta Sans', system-ui, -apple-system, sans-serif"
script: "'Caveat', cursive"
mono: "'JetBrains Mono', monospace"
roles:
hero_display:
family: "{typography.families.heading}"
size: "clamp(2.25rem, 5vw, 3.75rem)"
weight: "800"
line_height: "1.08"
letter_spacing: "-0.03em"
transform: "uppercase"
brand_editorial:
family: "{typography.families.display}"
size: "clamp(1.75rem, 3.5vw, 2.5rem)"
weight: "700"
line_height: "1.15"
letter_spacing: "-0.01em"
h1:
family: "{typography.families.heading}"
size: "2rem"
weight: "800"
line_height: "1.2"
letter_spacing: "-0.02em"
h2:
family: "{typography.families.heading}"
size: "1.5rem"
weight: "700"
line_height: "1.25"
letter_spacing: "-0.015em"
h3:
family: "{typography.families.heading}"
size: "1.125rem"
weight: "700"
line_height: "1.35"
body:
family: "{typography.families.body}"
size: "1rem"
weight: "400"
line_height: "1.6"
body_small:
family: "{typography.families.body}"
size: "0.875rem"
weight: "500"
line_height: "1.5"
label_badge:
family: "{typography.families.heading}"
size: "0.75rem"
weight: "800"
line_height: "1.2"
letter_spacing: "0.06em"
transform: "uppercase"
script_tagline:
family: "{typography.families.script}"
size: "1.375rem"
weight: "600"
line_height: "1.2"
metric_value:
family: "{typography.families.mono}"
size: "1.75rem"
weight: "700"
line_height: "1.1"

radii:
none: "0px"
sm: "6px"      # Inputs, inner table cells, small status pills
md: "12px"     # Standard cards, buttons, schedule strips, reservation vouchers
lg: "18px"     # Feature containers, hero promo panels, modal dialogs
full: "9999px" # Avatars, circular badge stamps, toggle switches

spacing:
xs: "0.25rem"  # 4px
sm: "0.5rem"   # 8px
md: "1rem"     # 16px
lg: "1.5rem"   # 24px
xl: "2.5rem"   # 40px
2xl: "4rem"    # 64px

elevation:
flat: "none"
tactile_sm: "3px 3px 0px {colors.light.border}"
tactile_md: "5px 5px 0px {colors.light.border}"
tactile_hover: "2px 2px 0px {colors.light.border}"
dark_tactile_sm: "3px 3px 0px #0F0906"
dark_tactile_md: "5px 5px 0px #0F0906"

components:
button_primary:
bg: "{colors.light.primary}"
bg_hover: "{colors.light.primary_hover}"
text: "{colors.light.primary_foreground}"
border: "2px solid {colors.light.border}"
radius: "{radii.md}"
shadow: "{elevation.tactile_sm}"
padding: "0.75rem 1.5rem"
button_secondary:
bg: "{colors.light.secondary}"
bg_hover: "{colors.light.secondary_hover}"
text: "{colors.light.secondary_foreground}"
border: "2px solid {colors.light.border}"
radius: "{radii.md}"
shadow: "{elevation.tactile_sm}"
padding: "0.75rem 1.5rem"
card:
bg: "{colors.light.surface}"
border: "2px solid {colors.light.border}"
radius: "{radii.md}"
shadow: "{elevation.tactile_md}"
padding: "{spacing.lg}"
input:
bg: "{colors.light.surface}"
border: "2px solid {colors.light.border}"
focus_ring: "0 0 0 3px {colors.light.secondary}"
radius: "{radii.sm}"
padding: "0.625rem 0.875rem"
voucher_ticket:
bg: "{colors.light.surface}"
header_bg: "{colors.light.secondary_hover}"
footer_badge_bg: "{colors.light.primary}"
border: "2px solid {colors.light.border}"
radius: "{radii.md}"

```

## Visual guidance

## 1. Overview

Kopizina's visual language merges the cozy warmth of a neighborhood specialty café with the structured clarity of a productive coworking studio. Anchored by deep espresso brown (`#4A2511`), forest sage green (`#3D5A45`), warm lamp-glow ochre (`#F2C94C`), and oatmeal cream (`#FAF4EC`), the interface translates Kopizina's physical print artifacts—stamped day-pass vouchers, schedule advisory strips, and offset-shadowed promo posters—into a tactile, high-contrast web experience. Built strictly for plain HTML5, CSS3 custom properties, and Django server-rendered templates, the system prioritizes crisp 2px borders, hard offset shadows, unmistakable status signaling, and dual light/dark polarity so customers can effortlessly book seats while staff monitor real-time sales and occupancy.

### Brand logo

Use the supplied `resources/logo.jpg` wordmark in the shared site header, footer, and application administrator workspace. The application crops its blank square margins into transparent wordmark assets in `static/img/`; show the espresso version on light surfaces and the cream version on dark surfaces. Keep the image at its natural wide aspect ratio and retain the accessible home-link label. Do not replace the supplied mark with emoji or typed text.

## 2. Colors

All color tokens must be mapped to CSS custom properties under `:root` (Light Mode) and `[data-theme="dark"]` (Dark Mode) in a single base stylesheet (`static/css/tokens.css`).

### Light Mode (Default — Morning Brew & Daylight Studio)

* **`--color-primary` (`#3D5A45` — Forest Sage):** Reserved for primary interactive actions ("Reserve a Seat", "Confirm Booking", "Export Sales CSV") and available desk slots.

* **`--color-secondary` (`#F2C94C` — Lamp-Glow Ochre):** Used for promotional callouts ("7 Days in 1 Month"), current navigation states, active focus rings, voucher highlights, and celebratory badges. Never use as body text on white surfaces.

* **`--color-accent-sage` (`#7D9B7E` — Muted Advisory Sage):** Used for schedule status banners, subtle card headers, and secondary data series in admin charts.

* **`--color-brand-espresso` (`#4A2511` — Roasted Espresso):** The structural backbone of the light theme. Used for primary headings, 2px component borders, hard offset shadows, and the Kopizina wordmark.

* **`--color-background` (`#FAF4EC` — Warm Oatmeal Cream):** The default viewport background across both the public landing site and the admin workspace.

* **`--color-surface` (`#FFFFFF` — Paper White):** Used for elevated cards, reservation pass previews, form containers, and admin KPI panels to create crisp separation against `#FAF4EC`.

* **`--color-surface-alt` (`#F3EAE0` — Warm Linen):** Used for table header rows, zebra striping, disabled input wells, and sidebar backgrounds.

### Dark Mode (`[data-theme="dark"]` — Late-Night Study Lamp)

* **`--color-background` (`#1C130E` — Deep Espresso Roast):** Replaces oatmeal cream with a warm, low-glare dark roast canvas that evokes studying under a desk lamp at night.

* **`--color-surface` (`#281C15` — Warm Dark Walnut):** Used for cards, modals, and dashboard widgets.

* **`--color-primary` (`#7D9B7E` — Illuminated Sage):** Lightened sage green ensures WCAG AA contrast ($\ge 4.5:1$) against `#1C130E` text while preserving brand continuity.

* **`--color-secondary` (`#F2C94C` — Warm Lamp Glow):** Retains its golden warmth against dark walnut surfaces for badges, active focus rings, and chart highlights.

* **`--color-border` (`#7D9B7E` / `#453328`):** Structural borders shift from dark espresso to muted sage (`#7D9B7E`) on interactive cards and dark wood (`#453328`) on dense admin table dividers.

### Semantic Status Colors

* **`--color-success` (`#3D5A45` Light / `#7D9B7E` Dark):** "OPEN", "Checked-In", "Paid", "Seat Available".

* **`--color-warning` (`#C48A28` Light / `#F2C94C` Dark):** "Pending Payment", "Expiring Voucher", "80%+ Capacity".

* **`--color-error` (`#B83A2D` Light / `#E06C5E` Dark):** "CLOSED", "Cancelled", "No-Show", form validation errors.

## 3. Typography

Load Google Fonts (`Fraunces`, `Plus Jakarta Sans`, `Caveat`, and `JetBrains Mono`) in `base.html` with `font-display: swap`.

* **Hero & Promotional Display (`Plus Jakarta Sans` 800 ExtraBold, Uppercase):** Used for high-impact landing headlines (`SCHEDULE ADVISORY`, `7 DAYS IN 1 MONTH`, `RESERVE YOUR DESK`). Tighten tracking to `-0.03em` with tight line height (`1.08`).

* **Brand & Editorial Serif (`Fraunces` 700 Bold):** Echoes the rounded, friendly slab-serif letterforms of the `kopizina` logo. Use for section titles on the landing page ("Our Space", "Flexible Passes") and the wordmark fallback.

* **UI & Admin Body (`Plus Jakarta Sans` 400 / 500 / 700):** Used across all booking forms, schedule tables, sidebar navigation, and dashboard labels for high legibility at small sizes (`0.875rem`–`1rem`).

* **Handwritten Accent (`Caveat` 600):** Used sparingly for warm, human sub-captions matching the logo's *"a coworking space"* tagline and celebratory promo notes (*"...everyday, yay!"*). Never use in the admin dashboard.

* **Tabular Metrics & Codes (`JetBrains Mono` 700):** Mandatory for admin revenue figures (`₱14,990.00`), booking reference codes (`KPZ-2026-084`), timestamps (`09:00 AM – 09:00 PM`), and voucher serials (`font-variant-numeric: tabular-nums`).

## 4. Layout

Use native CSS Grid and Flexbox without external grid libraries.

### Responsive behavior

- Keep the shared customer/staff shell usable at 320px and wider. Keep navigation links visible on desktop and wider tablet layouts; wrap them below the header between 761px and 1000px. Use a keyboard-accessible menu button only at 760px and below; expose its expanded state and let Escape close it. Without JavaScript, leave navigation links visible.
- Keep the landing hero close to the shared header with modest top padding; reserve more space below the hero than above it so the first screen feels connected and intentional.
- Render Django action messages as fixed toasts at the lower edge of the viewport, outside document flow so feedback never pushes the page content down. Use distinct token-based status accents and accessible status/alert roles, a 44px dismiss control, and pause timed success/info notices while hovered or focused. Keep warnings and errors until dismissed.
- At phone widths, stack form fields and report grids, keep filter controls within the viewport, and allow wide data tables to scroll inside their own wrapper. Avoid page-level horizontal scrolling.
- Preserve 44px minimum touch targets for mobile header controls and respect `prefers-reduced-motion`.
- Keep the landing-page location map in a responsive 4:3 frame and provide an accessible iframe title.
- Pair the desktop map with a clear address and directions card; below 760px, stack the full-width map before the address card for touch use.
- Use the prototype's numbered booking steps and perforated access-ticket summary. Keep the customer summary sticky beside the form on desktop and place it after the steps on mobile. Staff entry forms retain the same typography, surfaces, and input patterns while exposing only role-authorized fields.
- Customer bookings use the supplied rate catalog, then an availability-aware calendar, rate-specific time slots, a visible seat floor plan, and a five-minute seat hold. Date, duration, guest count, seat capacity, and current holds must validate in the browser and again on the server.
- Group available start times under Morning (before noon), Afternoon (noon to 5 PM), and Evening (5 PM onward), omitting empty groups. Each slot shows open-seat count; keep a selected-time summary visible with the rate-calculated start and end times. Use the same grouped choices for regular staff reservation entry without exposing manager-only seat assignment or hold controls.
- Show seats with a text label and color: available, selected/held by this customer, held by another customer, reserved, or unavailable. Do not rely on color alone. Barkada bookings use group tables that fit the guest count; other single-visit rates are one guest.
- Make the booking summary transparent before the customer confirms: rate, date/time, requested seat, guest count, Literati discount where active, and total due at the café. Do not add unspecified taxes or fees. Flexible All-Day remains explicitly labeled as not guaranteeing a seat.
- Use a native `<dialog>` for the pre-submit ticket review and a second saved-ticket confirmation modal after successful booking. The saved ticket shows its reference, pending staff-review state, amount, calendar download, and owner-protected modify/cancel actions.
- Persist only non-sensitive booking selections in session storage. Never store customer names, email addresses, payment details, passwords, or authentication tokens in browser storage.
- Render only supported reservation fields: customers choose an eligible rate, date, time, party size, seat request, and optional notes; authorized staff may also select the customer, status, payment state, and seat assignment.

### Design quality gate

Before handing off a UI change:

- Make the page's purpose and main action obvious. Use a deliberate heading hierarchy, readable supporting copy, one clear visual focus, and enough spacing; avoid piling generic cards onto a page.
- Use the color, spacing, type, radius, and shadow tokens with reusable component classes. Do not add one-off inline styling. Check foreground contrast in both light and dark themes.
- Review at 320, 390, 768, 1024, and 1440px. Confirm there is no page-level horizontal scroll, clipped text or controls, cramped map, or broken navigation. Check keyboard focus and 44px touch targets.
- Inspect the rendered page when a browser is available. If it is unavailable, say so and make source-level checks without claiming a visual review.
- Carry approved patterns forward. The landing location panel is the reference for map-and-address layouts; update this guide when the user approves a reusable design change.

* **Public Landing & Reservation Shell:**

  * Centered container (`max-width: 1200px`, horizontal padding `1.5rem`).

  * **Split-Screen Hero / Booking Layout:** Inspired by Kopizina's promotional posters, pair a `1fr : 1fr` desktop grid (50% warm studio photography or interactive seat map, 50% solid `#F2C94C` or `#FAF4EC` booking card) that stacks vertically below `900px`.

  * **Authentication Pages:** Use a two-panel member portal: a forest-sage brand panel with a concise promise, desk-lamp illustration, and implemented member benefits; a paper-surface panel with the account form and a segmented link between sign-in and customer registration. Stack the panels at tablet/mobile widths. Keep signup customer-only, use functional route links for the tabs, and never include demo credentials, autofill controls, or unimplemented feature claims.

* **Custom Administrator Workspace:**

  * Use a `220px minmax(0, 1fr)` grid for the administrator navigation and content at desktop widths; collapse the sidebar into a horizontally scrollable navigation row below `960px`.

  * Lead with record totals and saved-data statistics, then provide quick links to reservation monitoring, account/seat management, inventory, reports, and transaction history.

  * Use responsive metric cards and semantic tables for reservation status, low stock, sales, attendance, and customer summaries. Do not add charts that imply data the database does not store.

## 5. Elevation & Depth

Kopizina rejects blurry, ambient drop shadows in favor of **Neo-Tactile Print Elevation**:

* **Hard Offset Shadows:** Cards, buttons, and modal dialogs use crisp `2px solid var(--color-border)` outlines paired with solid, zero-blur offset shadows (`box-shadow: 5px 5px 0px var(--color-border)` in light mode; `5px 5px 0px #0F0906` in dark mode).

* **Tactile Press Interaction:** Hovering an interactive card or button shifts the element slightly (`transform: translate(2px, 2px)`) while reducing the shadow to `3px 3px 0px`, physically mimicking pressing a rubber stamp or mechanical key. Active (`:active`) states flatten completely to `transform: translate(5px, 5px)` and `box-shadow: none`.

* **Flat Admin Tables:** Inside high-density admin data tables, disable offset shadows (`box-shadow: none`) and rely on `1px solid var(--color-border-subtle)` row dividers to prevent visual clutter.

## 6. Shapes

* **Rounded Rectangles (`12px` / `--radius-md`):** Standard corner radius for buttons, schedule advisory rows, KPI cards, and reservation summary boxes.

* **Ticket & Voucher Cutouts (`12px` + notched divider):** Digital day-pass confirmations and promo cards emulate Kopizina's physical *"Flexible All-Day Access"* punch cards using a two-tone header/body split separated by a `2px dashed var(--color-border)` perforation line and circular side notches.

* **Pill Badges (`9999px` / `--radius-full`):** Used exclusively for live operational status pills (`OPEN`, `CLOSED`, `CHECKED IN`, `PAID`) and theme-toggle switches.

* **Circular Photo Frames:** Team portraits or café spotlight thumbnails on the landing page may use `border-radius: 50%` with a `3px solid var(--color-surface)` ring, echoing the circular outdoor signage.

## 7. Components

All interactive components must be built with native HTML elements (`<button>`, `<input>`, `<select>`, `<dialog>`, `<table>`) styled via semantic BEM-like classes (`.btn`, `.card`, `.voucher`, `.badge`).

### Buttons (`.btn`, `.btn--primary`, `.btn--secondary`)

* **Default:** `2px solid var(--color-border)`, `--radius-md`, `3px 3px 0px` offset shadow, `700` bold text. Primary uses `--color-primary` (`#3D5A45`); Secondary uses `--color-secondary` (`#F2C94C`).

* **Hover:** `translate(1px, 1px)`, shadow shrinks to `2px 2px 0px`, background shifts to `--color-primary-hover`.

* **Focus-Visible:** `outline: 3px solid var(--color-secondary); outline-offset: 2px;` (never remove focus outlines).

* **Disabled (`[disabled]`):** Opacity `0.55`, `cursor: not-allowed`, `box-shadow: none`, `transform: none`.

### Current navigation

* Mark the current destination in each navigation landmark with `aria-current="page"`. Use the lamp-glow ochre surface, espresso foreground, border, and offset shadow for a clear active state; keep visible keyboard focus.
* Landing-page section links follow the URL fragment so only the section currently in view is marked current.

### Form Inputs & Date/Seat Pickers (`.form-control`)

* **Default:** `background: var(--color-surface)`, `border: 2px solid var(--color-border)`, `border-radius: var(--radius-sm)`, `min-height: 44px` for touch accessibility.

* **Focus:** Border remains solid espresso/sage with an outer `0 0 0 3px var(--color-secondary)` glow.

* **Error (`.form-control--error` / Django `field.errors`):** Border changes to `2px solid var(--color-error)` with an inline error message below prefixed by a warning icon.

### Schedule & Status Badges (`.badge`)

* **Open / Confirmed (`.badge--open`):** Forest Sage background (`#3D5A45`), cream text (`#FAF4EC`), clock or check icon.

* **Closed / Cancelled (`.badge--closed`):** Espresso or Crimson background (`#B83A2D`), cream text (`#FAF4EC`).

* **Promo / Voucher (`.badge--promo`):** Ochre Gold background (`#F2C94C`), espresso text (`#4A2511`), `1.5px solid #4A2511` border.

### Admin Analytics & Reservation Table (`.data-table`)

* **Header:** Sticky `<thead>` with `--color-surface-alt` background, `2px solid var(--color-border)` bottom rule, uppercase `0.75rem` labels.

* **Rows:** Minimum `48px` row height; hover highlights row with `rgba(125, 155, 126, 0.12)`. Action buttons inside rows ("Check In", "Mark Paid", "Receipt") use compact `.btn--sm` sizing (`padding: 0.35rem 0.75rem`).

## 8. Do's and Don'ts

### Do's

* **Do** use CSS custom properties (`var(--color-*)`) exclusively so toggling `data-theme="dark"` on `<html>` (persisted via `localStorage` and a tiny inline `<script>` in `<head>` to prevent flash-of-unstyled-theme) updates both public and admin views instantaneously.

* **Do** pair Forest Sage (`#3D5A45`) primary CTAs with Warm Ochre (`#F2C94C`) highlights to maintain clear visual hierarchy between primary actions and promotional callouts.

* **Do** render tabular numbers (`font-variant-numeric: tabular-nums`) on all Django-rendered prices, dates, operating hours, and dashboard metrics.

* **Do** preserve semantic HTML landmarks (`<header>`, `<nav>`, `<main>`, `<aside>`, `<footer>`) and Django `{% csrf_token %}` / `{{ form.errors }}` styling hooks in every form template.

### Don'ts

* **Don't** introduce Tailwind CSS, Bootstrap, React, Vue, or external UI component libraries—keep all styles in modular vanilla CSS files (`tokens.css`, `base.css`, `components.css`, `administration.css`).

* **Don't** use soft, blurred drop shadows (`box-shadow: 0 10px 25px rgba(0,0,0,0.15)`), glassmorphism (`backdrop-filter: blur`), or cold corporate blue/slate grays anywhere in the UI.

* **Don't** place pure white (`#FFFFFF`) text on Warm Ochre (`#F2C94C`) backgrounds—always pair `#F2C94C` with Roasted Espresso (`#4A2511`) text for high legibility.

* **Don't** strip keyboard focus rings or rely solely on color to indicate whether a coworking seat/date is `OPEN` or `CLOSED`—always pair color with explicit text labels and icons.
