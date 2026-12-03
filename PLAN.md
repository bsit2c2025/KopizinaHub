# KopizinaHub Implementation Plan

## Target repository structure

```text
manage.py
config/                 # Django settings, root URLs, WSGI/ASGI
core/                   # Landing page and public content
accounts/               # Custom user, profile, customer signup/auth
reservations/            # Seat, pass/loyalty ledgers, reservation lifecycle
operations/              # Staff profile, attendance, inventory, reporting
administration/          # Active-superuser dashboard, account/seat tools, reports
templates/               # Shared shell and app templates
static/css/              # Design tokens, base, components, staff views
static/js/               # Small progressive enhancements
static/img/              # Approved brand and promotional assets
docs/                    # Design guide and supplied prototype
```

## Build sequence

1. **Reset the project skeleton.** Create the root Django project and apps, pin Django, configure SQLite, environment-based secret/debug settings, static assets, and shared templates.
2. **Establish identity first.** Add the custom email-based user model before the first migration. Implement customer-only signup, login/logout, profile editing, staff role assignment, and the application-native superuser workspace.
3. **Implement booking and customer ledgers.** Add seats, reservations, flexible-pass credits, and loyalty events with ownership checks, conflict validation, status transitions, and migrations.
4. **Implement operations.** Add staff profiles, attendance, inventory CRUD, floor-manager seat assignment, staff search/filtering, and record-backed reports.
5. **Build the interface.** Translate prototype sections into Django pages and shared CSS using `docs/DESIGN.md` tokens; use semantic links/forms, responsive layouts, accessible labels, and CSRF tokens.
6. **Verify security and role criteria.** Exercise role/ownership behavior, run Django checks, and validate navigation and workflows. Do not take on school-facing documentation unless requested.

## Key design decisions

- The customer role is the safe default. Staff and floor-manager roles are granted only by a superuser.
- Staff use custom application pages. The built-in Django admin interface is not exposed; only active superusers can access the application-native `/admin/` workspace.
- The administrator dashboard links to existing reservation/inventory workflows and provides superuser-only customer, employee, seat, report, and transaction-history pages.
- Booking asks the customer for date and preference; floor managers assign a seat. The database and validation prevent conflicting active bookings.
- Sales summaries use manually recorded reservation payment status. Pass and loyalty changes have append-only transaction history.
- Keep JavaScript for progressive enhancement; authentication, authorization, validation, and persistence remain server-side.

## Phased reservation ticketing work

Complete and review each phase before starting the next:

1. **Frontend (current phase):** Rebuild customer and staff/superuser reservation forms in the prototype's numbered-step layout with a responsive ticket preview. Use existing form fields and named routes only; keep the preview clearly marked as a draft. Add small progressive-enhancement JavaScript to reflect current selections. Do not change views, models, migrations, or SQLite in this phase.
2. **Reservation workflow:** After the frontend is reviewed, connect ticket submission and staff/admin handling to the existing reservation lifecycle. Confirm that displayed status, amount, seat assignment, and ticket reference always come from server-validated saved data.
3. **Data extensions (only if approved):** Compare any requested time slot, café add-on, voucher, or ticket-delivery fields against the model. Amend `SPEC.md` and add SQLite migrations only for approved, persisted requirements; never imply unsupported fields were saved.

The customer form must request a seating preference; only an authorized floor manager or superuser may assign a physical seat. Keep customer and staff/superuser booking pages visually consistent while showing each role only its permitted controls.

## Definition of done

A phase is complete only when its implementation exists, the affected routes and permission rules are exercised, documentation accurately marks its state, and the corresponding `[ ]` items in `TASKS.md` are updated.
