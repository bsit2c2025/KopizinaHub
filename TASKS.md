# KopizinaHub Build Tasks

Update this checklist as work lands. `[x]` means implemented and checked, `[~]` means in progress, and `[ ]` means not done. Read [`SPEC.md`](SPEC.md) and [`PLAN.md`](PLAN.md) before changing order or scope.

## Discovery and project memory

- [x] Confirm the old `kopizina-django-export/` project and `docs/specs/` files are deleted in the working tree.
- [x] Review the supplied prototype, design guide, and stale repository instructions.
- [x] Record prototype security/data flaws and the intended corrections in `SPEC.md`.
- [x] Establish the constitution, specification, plan, and task checklist.
- [x] Replace stale project paths and setup instructions in `README.md`.

## Django foundation

- [x] Create the root-level Django project and `core`, `accounts`, `reservations`, and `operations` apps.
- [x] Configure SQLite, static/template paths, environment settings, and initial migrations.
- [x] Create the custom email-based user model before the first migration.
- [x] Implement customer-only signup, login/logout, profile, and superuser-only application administration access.

## Customer and staff features

- [x] Implement reservation creation/list/cancellation and customer ownership rules.
- [x] Implement seat inventory and floor-manager assignment with conflict checks.
- [x] Implement flexible-pass and loyalty ledgers in customer profiles.
- [x] Implement staff profiles and attendance check-in/out.
- [x] Implement inventory CRUD, staff search/filtering, dashboard, and reports.

## Frontend and custom administration

- [x] Build landing, authentication, reservation, customer profile, staff, floor, and administrator pages using the prototype and `docs/DESIGN.md`.
- [x] Add public Terms and Privacy pages with factual policy copy, pending-confirmation notices for unverified practices, and shared-footer links.
- [x] Add a landing-page Contact us link and a shared footer Contact us section with the supplied contact details and circular Facebook/TikTok links; retain the footer logo.
- [x] Highlight the current destination across public, customer, staff/floor-manager, administrator, and footer legal navigation.
- [x] Add a branded 404 recovery page with working home and pass-catalog links.
- [x] Use the supplied Kopizina logo in the shared site and custom administrator workspace, with legible light- and dark-theme variants.
- [~] Add accessible collapsed mobile navigation, responsive filter layouts, and reduced-motion support; confirm the changed layouts in a browser when available.
- [x] Replace Django's built-in admin UI with an active-superuser-only business dashboard and account/seat management.
- [x] Add reservation monitoring, persisted business summaries, date-filtered reports, and transaction history to the custom administrator workspace.
- [x] Verify route rendering, form workflows, ownership, and role access through Django tests; visually review acceptance-critical customer, staff, floor, report, inventory, and admin pages at desktop/mobile widths.
- [x] Add and run Django security/ownership tests; run `manage.py check` and migration checks.

## Reservation rates, availability, and ticketing

- [x] Add the supplied regular, special, all-day, unlimited, and Literati rates to one server-side catalog; preserve historical prices and legacy reservations.
- [x] Add start/end time persistence, rate-specific duration/party rules, and active Literati membership pricing.
- [x] Build a visual date calendar and time-slot availability that reflects saved reservations and open seat capacity.
- [x] Let customers choose a physical seat from an area-grouped picker with live availability/capacity, expiring holds, and a visible countdown.
- [x] Add early inline validation, safe draft autosave, progress feedback, and a live sticky ticket summary.
- [x] Add the pre-submit summary modal and post-save confirmation ticket with reference, calendar action, and clear status/home navigation.
- [x] Keep staff/superuser reservation tools aligned with the rate catalog and protect manual status, payment, and seat overrides.
- [x] Test rate calculations, availability, expired/conflicting holds, booking confirmation, ownership, and edit/cancel permissions.
- [x] Review the booking flow at mobile, tablet, and desktop widths in light and dark themes with synthetic accounts.

## Reservation workflow improvements

- [x] Add customer rate/date-time/seat/review stages with Back/Continue and completed-step navigation, preserved valid choices, and server-validated ticket submission.
- [x] Keep the active progress indicator visible after phase changes and hide seat-hold status until a hold succeeds.
- [x] Make “View full ticket” dismiss the saved-ticket confirmation modal.
- [x] Add clear saved-ticket navigation to reservation status and the landing page.
- [x] Remove direct modify/cancel actions from the saved confirmation ticket.
- [x] Require a cancellation reason in the customer cancellation flow and show it to authorized staff.
- [x] Route floor-manager and superuser bookings through the shared stages after selecting an active customer.
- [x] Attribute staff-created seat holds separately from customer holds and retain customer-created pending status.
- [x] Give the floor-manager board 60-second and manual refresh, ending-soon indicators, and manual checked-in visit completion.
- [x] Make the floor-manager board prioritize live seat counts, next-hour arrivals, and reservations needing action.
- [x] Add fast floor-manager ticket details, seat reassignment, confirmed-guest check-in, and manual completion actions.
- [x] Enforce a four-record future reservation quota for pending and confirmed bookings and release temporary holds on cancellation.
- [x] Add explicit seat cleaning after completed visits and a 15-minute no-show grace-period action for pending or confirmed arrivals.
- [x] Add regression coverage for all seat zones, staff-on-behalf booking and hold isolation, manager permissions, and visit completion.
- [x] Reproduce and fix the customer seat-selection HTTP 500: an empty `exclude_reservation_id` reached `.exclude(pk="")` and raised `ValueError`; blank optional IDs are ignored, with regression coverage for Student Bundle calendar/slot/seat availability and seat holds.
- [x] Review the member/staff booking flow and floor board at 320, 390, 768, 1024, and 1440px in light and dark themes; stack the five-step staff progress labels at 320px to keep every step visible.
