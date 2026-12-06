# KopizinaHub

KopizinaHub is a root-level Django project for customer reservations and coworking café operations. It uses SQLite, Django templates, and plain CSS/JavaScript. The former `kopizina-django-export/` project was removed; run all Django commands from this repository root.

## Start here

The project memory and requirements live in [`CONSTITUTION.md`](CONSTITUTION.md), [`SPEC.md`](SPEC.md), [`PLAN.md`](PLAN.md), and [`TASKS.md`](TASKS.md). The visual authority and HTML reference are indexed in [`docs/README.md`](docs/README.md).

## Run locally

Python 3.10 or newer is required. From the repository root:

```bash
python -m venv .venv
source .venv/bin/activate  # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python manage.py migrate
python manage.py createsuperuser
python manage.py runserver
```

Open `http://127.0.0.1:8000/`. SQLite is created as `db.sqlite3`; a data migration loads the initial seat map. The development settings work without a `.env` file. For deployment, set `DJANGO_SECRET_KEY`, `DJANGO_DEBUG=0`, `DJANGO_ALLOWED_HOSTS`, and `DJANGO_CSRF_TRUSTED_ORIGINS` in the process environment. Use [`.env.example`](.env.example) as a variable reference and never commit secrets.

## Pages and access

- `/` — public landing page.
- `/terms/` and `/privacy/` — public Terms of Service and Privacy Policy pages.
- Unknown URLs — branded 404 recovery page when `DJANGO_DEBUG=0`; debug mode keeps Django's diagnostic page.
- `/accounts/signup/` and `/accounts/login/` — customer registration and sign-in.
- `/reservations/` and `/reservations/new/` — a customer’s own booking list and booking form.
- `/profile/` — customer contact details, reservations, pass credits, and loyalty history.
- `/staff/` — staff dashboard; `/staff/floor/` is floor-manager-only.
- `/admin/` — custom Kopizina business dashboard for active superusers, with reservation monitoring, account and seat management, reports, and transaction history.

Public signup always creates a customer. A superuser assigns staff and floor-manager roles from the custom administrator workspace. Staff use the `/staff/` workspace and cannot open `/admin/`. The built-in Django admin interface is not used. Reservations, profiles, balances, attendance, and inventory are stored in SQLite and checked on the server.

## Features and limits

The customer booking flow guides members through rate, date/time, seat, and review stages with back navigation, an area-grouped seat picker with live availability/capacity, a five-minute seat hold, review modal, and saved ticket with a calendar download. Customer seat requests remain pending until a floor manager confirms them. Floor managers and superusers use the same staged flow after choosing an active customer; their temporary holds are tracked separately and do not replace a customer's own hold. Regular rates, student and Barkada bundles, all-day access, unlimited passes, and Literati membership are listed on the landing page. Active Literati membership discounts eligible reservations by 10%; staff record the membership expiry. Student ID eligibility is checked by staff. Multi-day passes and membership purchases are handled by the Kopizina team rather than single-day seat reservations. Flexible All-Day access does not guarantee a seat.

The floor-manager board shows seat counts at the selected time, temporary holds, arrivals in the next 60 minutes, and reservations needing action. Priority queues open the complete ticket detail, which includes guest contact details, visit window, seat, payment status, and notes. Managers can assign or reassign an active seat, confirm pending requests, check in confirmed guests, mark an eligible guest no-show after a 15-minute grace period, and manually complete checked-in visits. Completing a visit marks the seat as needing cleaning until staff release it as cleaned. The board refreshes every 60 seconds (or on request), highlights checked-in visits ending within 30 minutes, and never changes status automatically. Customers may hold up to four pending or confirmed future reservations; cancellation releases the held inventory and retains the cancelled record and reason. The project also includes staff reservation management and search, pass and loyalty ledgers, staff profiles and attendance, inventory CRUD, and reports for sales, inventory, customers, employees, and recorded transactions. Reported sales come from reservations staff marked paid; there is no payment gateway. The user supplied hours of 8:00 AM–9:00 PM Monday–Saturday; Sunday is closed. Synthetic Firefox smoke tests completed member and floor-manager bookings; the reported customer-facing HTTP 500 was not reproduced, and automated hold requests pass for window, focus, and group seats.

## Development checks

```bash
python manage.py check
python manage.py test
python manage.py makemigrations --check
```

Commit migrations with model changes. Keep implementation status in `TASKS.md` accurate.
