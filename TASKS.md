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
- [x] Let customers choose a physical seat on the floor plan; add server-side expiring holds and a visible countdown.
- [x] Add early inline validation, safe draft autosave, progress feedback, and a live sticky ticket summary.
- [x] Add the pre-submit summary modal and post-save confirmation ticket with reference, calendar action, and modify/cancel links.
- [x] Keep staff/superuser reservation tools aligned with the rate catalog and protect manual status, payment, and seat overrides.
- [x] Test rate calculations, availability, expired/conflicting holds, booking confirmation, ownership, and edit/cancel permissions.
- [ ] Review the booking flow at mobile, tablet, and desktop widths when a browser is available.
