# KopizinaHub Product Specification

**Status:** Approved implementation scope; current progress is recorded in [`TASKS.md`](TASKS.md). This file describes the target behavior, not a claim that every feature is already implemented.

## Purpose

Build a Django and SQLite web platform for Kopizina coworking café customers and staff. Guests can learn about the space and membership passes. Customers can create accounts, reserve seats, and track access credits and loyalty activity. Staff can manage reservations and business operations; floor managers assign seats and coordinate the floor.

## User roles and access

| Role | Allowed access |
| --- | --- |
| Guest | Landing page, public pass information, sign up, and sign in. |
| Customer | Own profile, reservations, flexible-pass ledger, and loyalty ledger; create and cancel own eligible reservations. |
| Staff | Staff dashboard, reservation/customer search, reservation CRUD and status, own profile and attendance, inventory operations, and reports. |
| Floor manager | Staff access plus seat availability and assignment operations. Role is assigned by a superuser. |
| Administrator | Application-native `/admin/` workspace for active superusers; manages customer/staff accounts, reservations, seats, inventory, reports, and business records. |

Unauthenticated visitors cannot see customer or staff records. A customer cannot view or alter another customer’s records. Staff roles do not grant access to the administrator workspace. Public signup cannot grant staff, floor-manager, or administrator privileges. The built-in Django admin interface is not part of the product.

## Required pages and behavior

- `/`: responsive landing page following the supplied prototype and `docs/DESIGN.md`, including the user-provided Google Maps embed for Kopizina Learning Hub.
- Shared customer/staff pages must remain usable from 320px mobile widths upward: keep desktop navigation visible, collapse it behind an accessible menu at 760px and below, let data tables scroll within their own region, and reflow forms, filters, and content grids without page-level horizontal overflow.
- Shared site header and footer and the application administrator workspace: use the supplied `resources/logo.jpg` brand mark, cropped as transparent light/dark variants so it remains legible with either theme.
- `/accounts/signup/`, `/accounts/login/`, `/accounts/logout/`: customer-only registration and Django session authentication.
- `/reservations/`, `/reservations/new/`: customer reservation list and booking form; customers choose an eligible rate, visit date/time, and available seat from the floor plan. The server validates availability and holds a selection temporarily before saving a pending request.
- `/profile/`: editable customer profile, reservations, remaining flexible-pass visits and history, and loyalty balance/history.
- `/staff/`: staff business dashboard with database-backed counts and navigation.
- `/staff/reservations/`, `/staff/inventory/`, `/staff/employees/`, `/staff/reports/`: staff search, filtering, CRUD, attendance and report workflows.
- `/staff/floor/`: floor-manager-only view to assign seats and update availability.
- `/admin/`: custom dashboard for active superusers, with record totals, business statistics, quick links, reservation monitoring, and business overview.
- `/admin/customers/`, `/admin/employees/`, `/admin/seats/`: searchable account and seat management with create, view, update, and safe archive/deactivation actions.
- `/admin/reports/`, `/admin/transactions/`: date-filtered sales, inventory, employee, and customer summaries plus recorded pass, loyalty, and inventory transaction history.

## Core functions

1. Authentication: unique email sign-in, strong password validation and hashing, login/logout, and server-side access checks.
2. Reservations: customers select a visit rate, date/time, party size, and physical seat from a live floor plan; staff search, filter, update status, and cancel. The server rejects overlapping active reservations and holds selected seats temporarily during checkout.
3. Customer profile: customers update their own contact/profile fields and see their own activity only.
4. Flexible access and loyalty: staff-recorded credits, redemptions, and points are stored as auditable ledger entries; customers can only view their own balances and history.
5. Staff: superusers create/assign staff roles; staff maintain their own profile and clock in/out; authorized staff can search employees and review attendance.
6. Floor operations: floor managers assign an active seat to an eligible reservation and update seat availability. Assignment must reject occupied or inactive seats.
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

The booking flow uses a clear progress indicator, calendar, rate-appropriate time choices, and a selectable floor plan showing open, held, occupied, and out-of-service seats. Use 8 AM–9 PM Monday–Saturday as the reservation window; Sunday is closed. The Student Bundle is available weekdays from 9 AM–5 PM. Show a persistent ticket summary with the saved price before confirmation. Validate date, time, party size, rate eligibility, and seat capacity inline and again on the server. A short seat hold must be visible with a countdown and must expire server-side. On confirmation, show a modal/ticket summary with the saved booking reference, amount, status, calendar option, and modify/cancel links. A customer-selected seat is held as a pending request until a floor manager or administrator confirms or changes it.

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
- Guest signup creates a customer only, even if a crafted request includes a staff/admin role.
- Customers cannot reach staff workflows, `/admin/`, or another customer’s records.
- Staff can use staff workflows but cannot use `/admin/`; only an active superuser can.
- Customer, staff, and floor-manager operations enforce permissions on the server and on each state-changing request.
- Reservations, profiles, passes, loyalty events, attendance, inventory, and reports use persisted data.
- Seat assignment rejects conflicts and inactive seats; cancellation releases the seat.
- Dashboard/report values reflect saved data, search/filter controls change displayed results, and all forms include CSRF protection.
- The custom `/admin/` workspace provides record totals, business statistics, quick navigation, reservation monitoring, CRUD access, filtered reports, and transaction history; only active superusers can open it.
- Reservation cancellations, inventory/seat archives, and account deactivations preserve related operational history.
- Reservation form prices match the supplied rate sheets; date/time/seat availability, temporary holds, inline validation, ticket summary, confirmation reference, and calendar action are server-validated and owner-protected.
- `python manage.py check`, migrations, and the automated Django tests pass.
