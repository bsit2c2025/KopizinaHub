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

## Reservation ticketing phases

- [x] **Phase 1 · Frontend implementation:** Apply the prototype's numbered booking steps and draft ticket preview to customer and staff/superuser reservation forms; keep customer seat choice as a preference and use only existing form fields.
- [~] **Phase 1 · Visual review:** Inspect the live booking pages and ticket updates at mobile, tablet, and desktop widths when a browser is available.
- [ ] **Phase 2 · Workflow:** After frontend review, wire submission, ticket reference/status, and staff handling to the existing server-validated reservation lifecycle.
- [ ] **Phase 3 · Database extensions:** Only add approved ticket, time, add-on, or voucher fields after requirements are confirmed and the specification is updated.
