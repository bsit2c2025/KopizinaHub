# KopizinaHub Product Specification

**Status:** Approved implementation scope; current progress is recorded in [`TASKS.md`](TASKS.md). This file describes the target behavior, not a claim that every feature is already implemented.

## Purpose

Build a Django and SQLite web platform for Kopizina coworking café customers and staff. Guests can learn about the space and membership passes. Customers can create accounts, reserve seats, and track access credits and loyalty activity. Staff can manage reservations and business operations; floor managers assign seats and coordinate the floor.

## User roles and access

| Role | Allowed access |
| --- | --- |
| Guest | Landing page, public pass information, sign up, and sign in. |
| Customer | Own profile, reservations, flexible-pass ledger, and loyalty ledger; create and cancel own eligible reservations with a required cancellation reason. |
| Staff | Staff dashboard, reservation/customer search, reservation CRUD and status, own profile and attendance, inventory operations, and reports. |
| Floor manager | Staff access plus seat availability, assignment, on-behalf reservation, and visit-completion operations. Role is assigned by a superuser. |
| Administrator | Application-native `/admin/` workspace for active superusers; manages customer/staff accounts, reservations, seats, inventory, reports, and business records. |

Unauthenticated visitors cannot see customer or staff records. A customer cannot view or alter another customer’s records. Staff roles do not grant access to the administrator workspace. Public signup cannot grant staff, floor-manager, or administrator privileges. The built-in Django admin interface is not part of the product.

## Required pages and behavior

- `/`: responsive landing page following the supplied prototype and `docs/DESIGN.md`, including the user-provided Google Maps embed for Kopizina Learning Hub.
- `/terms/` and `/privacy/`: public informational pages for visitors and customers, linked from the shared footer. Do not require policy acceptance at signup or checkout.
- The landing page includes a Contact us link to the shared footer. The footer retains the Kopizina logo and provides the supplied address, contact channels, and labeled circular Facebook and TikTok links.
- Mark the current destination in each shared, role-specific, and legal navigation landmark with `aria-current="page"` and a visible active state. Landing-page section navigation follows the URL fragment.
- Unknown URLs render a branded 404 page in non-debug mode with a correct 404 response and clear links back home and to spaces and passes.
- Shared customer/staff pages must remain usable from 320px mobile widths upward: keep desktop navigation visible, collapse it behind an accessible menu at 760px and below, let data tables scroll within their own region, and reflow forms, filters, and content grids without page-level horizontal overflow.
- Shared site header and footer and the application administrator workspace: use the supplied `resources/logo.jpg` brand mark, cropped as transparent light/dark variants so it remains legible with either theme.
- `/accounts/signup/`, `/accounts/login/`, `/accounts/logout/`: customer-only registration and Django session authentication.
- `/reservations/`, `/reservations/new/`: customer reservation list and staged booking form; customers choose a rate, date/time, seat, and review their ticket. The server validates availability and holds a selection temporarily before saving a pending request.
- `/profile/`: editable customer profile, reservations, remaining flexible-pass visits and history, and loyalty balance/history.
- `/staff/`: staff business dashboard with database-backed counts and navigation.
- `/staff/reservations/`, `/staff/inventory/`, `/staff/employees/`, `/staff/reports/`: staff search, filtering, CRUD, attendance and report workflows.
- `/staff/floor/`: floor-manager-only command board showing seat counts at the selected time, upcoming arrivals, reservations needing action, seat assignments, customer ticket details, visits nearing their end, cleaned/cleaning seats, and no-show actions. Managers can assign or reassign seats, confirm pending requests, check in confirmed reservations only after seat assignment, mark eligible arrivals no-show after 15 minutes, update seat availability, release cleaned seats, and manually complete checked-in visits.
- `/admin/`: custom dashboard for active superusers, with record totals, business statistics, quick links, reservation monitoring, and business overview.
- `/admin/customers/`, `/admin/employees/`, `/admin/seats/`: searchable account and seat management with create, view, update, and safe archive/deactivation actions.
- `/admin/reports/`, `/admin/transactions/`: date-filtered sales, inventory, employee, and customer summaries plus recorded pass, loyalty, and inventory transaction history.

## Core functions

1. Authentication: unique email sign-in, strong password validation and hashing, login/logout, and server-side access checks.
2. Reservations: customers complete a guided rate → date/time → seat → review flow; floor managers and superusers use the same flow after selecting an active customer. Other staff retain their existing reservation permissions. The server rejects overlapping active reservations and holds selected seats temporarily during checkout. Customers may maintain four pending or confirmed future reservations; the limit is checked when holding and saving. A staff hold is attributed to its staff creator and cannot replace the customer's own hold. Customer submissions remain pending for staff confirmation. Eligible customer cancellations require a reason, which is retained for staff review and releases temporary holds; duplicate cancellation is a no-op.
3. Customer profile: customers update their own contact/profile fields and see their own activity only.
4. Flexible access and loyalty: staff-recorded credits, redemptions, and points are stored as auditable ledger entries; customers can only view their own balances and history.
5. Staff: superusers create/assign staff roles; staff maintain their own profile and clock in/out; authorized staff can search employees and review attendance.
6. Floor operations: floor managers use a date-filtered command board to see open, reserved (including unexpired holds), occupied, cleaning, and out-of-service seats at the selected time, the next-hour arrival queue, and reservations needing action. Priority queue links open the ticket details for guest contact, visit window, seat, payment, and notes. Managers assign or reassign an active seat, confirm pending reservations, check in only confirmed reservations that have a seat, mark pending or confirmed arrivals no-show after a 15-minute grace period, update seat availability, and manually mark checked-in visits completed. Completing a visit marks its seat for cleaning until a manager releases it as cleaned. The board updates automatically every 60 seconds and supports manual refresh; visits ending within 30 minutes are highlighted. Refreshes do not change reservation status. Assignment and check-in must reject occupied, inactive, or invalid lifecycle states.
7. Dashboard, CRUD, search, and reports: show current records and provide reservation, inventory, employee, customer, and sales summaries. Sales are derived from reservations manually marked paid by staff; there is no payment gateway.

## Reservation rates and ticketing

The rate sheets supplied by the user are the source of truth for prices. Show prices in Philippine pesos and keep them in one server-side catalog used for both form choices and ticket totals:

| Rate | Price | Booking rule |
| --- | ---: | --- |
| 1-hour stay | ₱50 | One-hour seat visit |
| 3-hour bundle | ₱140 | Three-hour seat visit |
| 5-hour bundle | ₱200 | Five-hour seat visit |
| Student bundle | ₱100 | Three hours, Monday–Friday, 9 AM–5 PM; student eligibility checked by staff |
| Barkada bundle | ₱490 | Three hours, group of up to five |
| Flexible all-day access | ₱350 | Valid for the day; no guaranteed seat |
| Guaranteed all-day seat | ₱450 | Valid for the day with a selected seat |
| Weekly unlimited access | ₱999 | Seven consecutive days |
| Monthly unlimited access | ₱2,499 | 30 consecutive days |
| 2–5 month unlimited access | ₱4,699 / ₱6,699 / ₱8,499 / ₱9,999 | Validity follows the purchased number of months |
| Kopizina Literati membership | ₱500 / year | 10% off regular, all-day, and unlimited rates while active |

The booking flow uses a clear progress indicator, calendar, rate-appropriate time choices, and a seat picker grouped by area. Show each seat's live availability and capacity, with selected, held/reserved, and unavailable states distinguished by text as well as color. Keep the active progress indicator visible beneath the sticky site header after each phase transition. Use 8 AM–9 PM Monday–Saturday as the reservation window; Sunday is closed. The Student Bundle is available weekdays from 9 AM–5 PM. Show a persistent ticket summary with the saved price before confirmation. Validate date, time, party size, rate eligibility, and seat capacity inline and again on the server. Show the seat-hold status and countdown only after a hold is successfully created; the hold must expire server-side. After saving, show the full reservation ticket with reference, amount, status, calendar option, and clear links to reservation status and the landing page behind a confirmation modal. Do not expose direct modify/cancel actions on the confirmation ticket. The modal's “View full ticket” action dismisses the modal and leaves the saved ticket visible. A customer-selected seat is held as a pending request until a floor manager or administrator confirms or changes it. Back/Continue navigation preserves valid choices and invalidates dependent selections when their inputs change; completed progress steps can be selected to return directly, while future steps remain unavailable until reached.

The floor-manager and superuser booking journey begins with an active customer selection and displays the customer's ticket, status, and payment state before saving. Staff holds are separately attributed to the acting manager so on-behalf booking cannot overwrite a customer's active hold. Customer-created reservations remain pending; authorized staff-created reservations follow the status and payment controls they select.

Multi-day unlimited rates and Literati membership must be presented as separate access products, not as single-day seat bookings. Track active Literati expiry before applying its discount; student and Barkada special rates do not receive the Literati discount. Customer and staff forms share the ticket styling but expose only permitted actions. Do not treat prices as taxes-inclusive or add fees because none are specified by the supplied rates.

## Prototype review and implementation decisions

The prototype is a useful reference for the warm café palette, pass cards, weekly advisory, floor plan, dashboard, and mobile layout. It is not production logic: its role selector lets a registrant choose admin, its demo credentials are public, its reservations and reports are hard-coded in JavaScript, and its booking form chooses a seat before the requested floor-manager workflow. The Django implementation must remove those behaviors, persist records in SQLite, derive reports from saved data, and let floor managers make final seat assignments. `docs/DESIGN.md` takes precedence if its tokens differ from prototype CSS.

## Administrator interface correction

The earlier implementation exposed Django's stock admin site. That provided model tables but did not meet the requirement for a business dashboard, quick navigation, administrator account workflows, or transaction history. Replace it with application-native pages at `/admin/`, reuse the existing persisted operations for reservation and inventory work, and keep all administrator routes restricted to active superusers. Use cancellation, archiving, or deactivation for destructive actions so reservation and ledger history remains auditable.

The local business-data extraction identifies Kopizina Learning Hub as a coworking/study space in Lucena City. The user supplied the rate sheets above and confirmed 8 AM–9 PM Monday–Saturday availability, which supersede earlier prototype sample prices and conflicting hours. Student Bundle hours come from its rate sheet. Reward/promotion rules beyond the Literati discount remain unverified. Do not publish the extracted phone number without verification.

## Scope limits

SQLite is the required database. Payment is recorded manually by staff; no online payment, email/SMS delivery, QR scanning, or production deployment is included. Sales reports must be described as reservation records at the configured rates, not audited accounting. Loyalty balances are generic staff-recorded points; do not encode unverified reward thresholds. Virtual-office services and real sales/financial accounting are out of scope unless this specification is amended.

## Acceptance criteria

- All required pages render and internal navigation uses working named routes.
- The landing-page Contact us link reaches footer contact details; the footer logo remains visible and the social links open the supplied Facebook and TikTok pages.
- Terms and Privacy pages render publicly and are linked from the shared footer; policy copy uses confirmed app behavior and marks unverified privacy practices as pending confirmation.
- Unknown URLs return HTTP 404 with the branded recovery page when debug mode is disabled.
- Guest signup creates a customer only, even if a crafted request includes a staff/admin role.
- Customers cannot reach staff workflows, `/admin/`, or another customer’s records.
- Staff can use staff workflows but cannot use `/admin/`; only an active superuser can.
- Customer, staff, and floor-manager operations enforce permissions on the server and on each state-changing request.
- Reservations, profiles, passes, loyalty events, attendance, inventory, and reports use persisted data.
- Seat assignment rejects conflicts and inactive seats; cancellation releases the seat.
- Dashboard/report values reflect saved data, search/filter controls change displayed results, and all forms include CSRF protection.
- The custom `/admin/` workspace provides record totals, business statistics, quick navigation, reservation monitoring, CRUD access, filtered reports, and transaction history; only active superusers can open it.
- Reservation cancellations, inventory/seat archives, and account deactivations preserve related operational history.
- Customer cancellation requires a reason, preserves it on the reservation, and makes it visible to authorized staff.
- Reservation form prices match the supplied rate sheets; date/time/seat availability, temporary holds, inline validation, ticket summary, confirmation reference, and calendar action are server-validated and owner-protected.
- Member and authorized manager booking forms provide guided stages; staff hold ownership is separate from customer holds.
- The floor-manager board refreshes every 60 seconds or on request, highlights checked-in visits ending within 30 minutes, and never changes status automatically. Priority tickets expose complete guest and booking details. Only a manager can assign/reassign seats, check in confirmed reservations, mark eligible arrivals no-show, release cleaned seats, or manually mark checked-in visits completed.
- `python manage.py check`, migrations, and the automated Django tests pass.
