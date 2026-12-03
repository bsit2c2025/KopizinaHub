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
- `/accounts/signup/` and `/accounts/login/` — customer registration and sign-in.
- `/reservations/` and `/reservations/new/` — a customer’s own booking list and booking form.
- `/profile/` — customer contact details, reservations, pass credits, and loyalty history.
- `/staff/` — staff dashboard; `/staff/floor/` is floor-manager-only.
- `/admin/` — custom Kopizina business dashboard for active superusers, with reservation monitoring, account and seat management, reports, and transaction history.

Public signup always creates a customer. A superuser assigns staff and floor-manager roles from the custom administrator workspace. Staff use the `/staff/` workspace and cannot open `/admin/`. The built-in Django admin interface is not used. Reservations, profiles, balances, attendance, and inventory are stored in SQLite and checked on the server.

## Features and limits

The customer booking flow uses the supplied rate catalog, date and time availability, a selectable floor plan, a five-minute seat hold, a review modal, and a saved ticket with a calendar download. Customer seat requests remain pending until a floor manager confirms them. Regular rates, student and Barkada bundles, all-day access, unlimited passes, and Literati membership are listed on the landing page. Active Literati membership discounts eligible reservations by 10%; staff record the membership expiry. Student ID eligibility is checked by staff. Multi-day passes and membership purchases are handled by the Kopizina team rather than single-day seat reservations. Flexible All-Day access does not guarantee a seat.

The project also includes staff reservation management and search, floor-manager seat assignment, pass and loyalty ledgers, staff profiles and attendance, inventory CRUD, and reports for sales, inventory, customers, employees, and recorded transactions. Reported sales come from reservations staff marked paid; there is no payment gateway. The user supplied hours of 8:00 AM–9:00 PM Monday–Saturday; Sunday is closed.

## Development checks

```bash
python manage.py check
python manage.py test
python manage.py makemigrations --check
```

Commit migrations with model changes. Keep implementation status in `TASKS.md` accurate.
