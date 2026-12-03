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
- Shared customer/staff pages must remain usable from 320px mobile widths upward: collapse navigation behind an accessible menu, let data tables scroll within their own region, and reflow forms, filters, and content grids without page-level horizontal overflow.
- Shared site header and footer and the application administrator workspace: use the supplied `resources/logo.jpg` brand mark, cropped as transparent light/dark variants so it remains legible with either theme.
- `/accounts/signup/`, `/accounts/login/`, `/accounts/logout/`: customer-only registration and Django session authentication.
- `/reservations/`, `/reservations/new/`: customer reservation list and booking form; customer requests a date and seating preference, while a floor manager assigns the physical seat.
- `/profile/`: editable customer profile, reservations, remaining flexible-pass visits and history, and loyalty balance/history.
- `/staff/`: staff business dashboard with database-backed counts and navigation.
- `/staff/reservations/`, `/staff/inventory/`, `/staff/employees/`, `/staff/reports/`: staff search, filtering, CRUD, attendance and report workflows.
- `/staff/floor/`: floor-manager-only view to assign seats and update availability.
- `/admin/`: custom dashboard for active superusers, with record totals, business statistics, quick links, reservation monitoring, and business overview.
- `/admin/customers/`, `/admin/employees/`, `/admin/seats/`: searchable account and seat management with create, view, update, and safe archive/deactivation actions.
- `/admin/reports/`, `/admin/transactions/`: date-filtered sales, inventory, employee, and customer summaries plus recorded pass, loyalty, and inventory transaction history.

## Core functions

1. Authentication: unique email sign-in, strong password validation and hashing, login/logout, and server-side access checks.
2. Reservations: customers create and view their own bookings; staff search, filter, update status, and cancel; a seat cannot have two active reservations on the same date.
3. Customer profile: customers update their own contact/profile fields and see their own activity only.
4. Flexible access and loyalty: staff-recorded credits, redemptions, and points are stored as auditable ledger entries; customers can only view their own balances and history.
5. Staff: superusers create/assign staff roles; staff maintain their own profile and clock in/out; authorized staff can search employees and review attendance.
6. Floor operations: floor managers assign an active seat to an eligible reservation and update seat availability. Assignment must reject occupied or inactive seats.
7. Dashboard, CRUD, search, and reports: show current records and provide reservation, inventory, employee, customer, and sales summaries. Sales are derived from reservations manually marked paid by staff; there is no payment gateway.

## Reservation ticketing frontend scope

The customer booking page and staff/superuser reservation form use the prototype's numbered booking steps and side ticket-summary composition. This frontend phase only presents and previews fields already supported by the reservation forms: customer, pass type, visit date, party size, seating preference, notes, and, when authorized, assigned seat, status, and payment status. The preview is not a confirmed reservation or issued ticket. Customer requests remain pending until staff review, and floor managers assign customer seats. Do not show selectable time slots, café add-ons, virtual-office plans, voucher packs, or per-date seat availability as if they were saved or validated; these are not part of the current reservation data model. Keep sample amounts clearly identified as examples and due at the café.

## Prototype review and implementation decisions

The prototype is a useful reference for the warm café palette, pass cards, weekly advisory, floor plan, dashboard, and mobile layout. It is not production logic: its role selector lets a registrant choose admin, its demo credentials are public, its reservations and reports are hard-coded in JavaScript, and its booking form chooses a seat before the requested floor-manager workflow. The Django implementation must remove those behaviors, persist records in SQLite, derive reports from saved data, and let floor managers make final seat assignments. `docs/DESIGN.md` takes precedence if its tokens differ from prototype CSS.

## Administrator interface correction

The earlier implementation exposed Django's stock admin site. That provided model tables but did not meet the requirement for a business dashboard, quick navigation, administrator account workflows, or transaction history. Replace it with application-native pages at `/admin/`, reuse the existing persisted operations for reservation and inventory work, and keep all administrator routes restricted to active superusers. Use cancellation, archiving, or deactivation for destructive actions so reservation and ledger history remains auditable.

The local business-data extraction identifies the business as Kopizina Learning Hub and a coworking/study space in Lucena City. It warns that its Facebook source was not fully accessible, the listed schedule has a conflicting 8:00 AM vs. 9:00 AM start time, Sunday hours are unknown, current coworking rates are unconfirmed, and reward/promotion rules need verification. Therefore prototype prices (₱350, ₱1,499, and ₱220), Sunday closure, speed claims, and promotion terms are sample design content only. Keep such values visibly marked as examples or ask the business to confirm before treating them as current facts. Do not publish the extracted phone number without verification.

## Scope limits

SQLite is the required database. Payment is recorded manually by staff; no online payment, email/SMS delivery, QR scanning, or production deployment is included. Reservation amounts are prototype sample rates until verified; sales reports must be described as records based on those configured amounts, not audited accounting. Loyalty balances are generic staff-recorded points; do not encode unverified reward thresholds. Virtual-office services and real sales/financial accounting are out of scope unless this specification is amended.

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
- `python manage.py check`, migrations, and the automated Django tests pass.
