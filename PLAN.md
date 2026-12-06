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
- Booking uses the user-provided rate catalog, lets customers choose a date/time and seat from the floor plan, and saves a pending request for staff review. The database and validation prevent overlapping active seat bookings.
- Sales summaries use manually recorded reservation payment status. Pass and loyalty changes have append-only transaction history.
- Keep JavaScript for progressive enhancement; authentication, authorization, validation, and persistence remain server-side.

## Footer contact and social links

- Keep the existing light/dark Kopizina logo in the shared footer.
- Add a Contact us section with the supplied Lucena address, telephone, email, WhatsApp, and Messenger links.
- Add a Social Media section with accessible circular icon links to the Kopizina Facebook and TikTok pages.
- Link the landing-page Contact us action to the shared footer and keep the footer responsive with the established design tokens.

## Terms and Privacy pages

- Add public `/terms/` and `/privacy/` pages in the `core` app and link them from a Legal group within the existing Social Media footer column, preserving the three-column footer.
- Keep the pages informational with no signup or checkout acceptance gates.
- Identify Kopizina Learning Hub as the service name, use the publication date, and state the Philippines as the service jurisdiction without asserting legal compliance or inventing an age rule.
- Describe only confirmed application data and behavior; clearly mark unverified retention, deletion, third-party handling, and privacy-request practices as pending confirmation.

## Current navigation highlighting

- Mark the active destination with `aria-current="page"` in shared, customer, staff/floor-manager, administrator, and footer legal navigation.
- Use the established warm-ochre selected state and keep landing-page section links synchronized with the URL fragment.
- Preserve navigation destinations, access rules, labels, keyboard focus, and mobile menu behavior.

## Reservation rate and ticketing work

1. **Rate catalog and records:** Add the prices supplied by the user as a single server-side catalog. Persist reservation start/end times and the selected seat; snapshot the amount so later rate changes do not rewrite history. Keep multi-day passes and annual membership as distinct access products.
2. **Live availability:** Build a date calendar, rate-aware time slots, floor plan, seat-capacity checks, and short server-side seat holds. Availability must include active reservations and unexpired holds.
3. **Validation and confirmation:** Add inline errors, progress state, safe local draft restoration, sticky ticket summary, confirmation modal, saved booking reference, calendar action, and owner-protected modify/cancel links. Recalculate the total and recheck the hold on POST.

4. **Staff on-behalf booking:** Floor managers and superusers use the same staged form after selecting an active customer. Attribute staff holds to the acting manager separately from customer holds so booking for a customer cannot overwrite that customer's active hold. Customer submissions remain pending; staff-selected status/payment apply only to authorized staff bookings.
5. **Floor operations:** Give floor managers a date-filtered occupancy board with manual and 60-second refresh, a 30-minute ending-soon indicator for checked-in visits, and an explicit manual completion action. Refreshing never changes reservation status.

Keep customer and staff/superuser booking pages visually consistent while showing each role only its permitted controls. Only staff or superusers may change reservation status/payment or override customer seat choices. Synthetic Firefox smoke tests complete member and floor-manager bookings, and automated requests pass for all three seat zones. The reported HTTP 500 was traced to an empty `exclude_reservation_id` reaching `.exclude(pk="")`; the shared availability functions now ignore blank optional IDs, with a Student Bundle regression test covering calendar, slot, seat, and hold requests.

## Definition of done

A phase is complete only when its implementation exists, the affected routes and permission rules are exercised, documentation accurately marks its state, and the corresponding `[ ]` items in `TASKS.md` are updated.
