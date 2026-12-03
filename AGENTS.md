# Repository Guidelines

## Project Structure

The Django project runs from the repository root. `config/` contains settings and URL configuration; `core/`, `accounts/`, `reservations/`, `operations/`, and `administration/` contain public, identity, booking, staff, and superuser workflows. Each app keeps its models, migrations, URLs, and tests together. Shared templates and assets live in `templates/` and `static/`. Read [CONSTITUTION.md](CONSTITUTION.md), [SPEC.md](SPEC.md), [PLAN.md](PLAN.md), and [TASKS.md](TASKS.md) before changing scope or architecture. [docs/DESIGN.md](docs/DESIGN.md) is the visual authority; [the HTML prototype](docs/kopizina_web_platform_prototype.html) guides layout and content but does not define authentication logic.

## Development Commands

From the repository root, create and activate a virtual environment, install `requirements.txt`, then run `python manage.py migrate` and `python manage.py runserver`. Create the first administrator with `python manage.py createsuperuser`; public signup must never grant staff or administrator access.

Before submitting changes, run `python manage.py check` and `python manage.py test` from the repository root. For model changes, also run `python manage.py makemigrations --check`. Commit generated migrations with their model changes.

## Coding and Change Guidelines

Follow Django boundaries: models and migrations for persisted data, forms for validation, views for request handling and access checks, and templates for rendered pages. Customer signup creates customers only. Protect customer-owned records by owner, internal operations by role, and the custom application dashboard at `/admin/` by active superuser. Do not use Django's built-in admin interface. Use four spaces in Python and descriptive lowercase template/static filenames. Add tests to each app's `tests.py` or `test_*.py` modules. Update `SPEC.md` before behavior changes and keep `TASKS.md` and `README.md` aligned with implementation status. Treat `school_docs/` as separate school work; do not edit it unless the user explicitly requests school-facing documentation or screenshots.

## Frontend Design and Responsive Review

Before UI work, read `docs/DESIGN.md` and inspect the relevant prototype/page. Treat the design system as a requirement: use its tokens and reusable component classes, create a clear content hierarchy and focal point, and avoid generic add-on cards or inline styles. Check layouts at 320, 390, 768, 1024, and 1440px, in light and dark themes. Look for horizontal overflow, awkward text wrapping, adequate contrast, keyboard focus, and 44px touch targets. Inspect the rendered page when a browser is available; otherwise report that visual review was unavailable and make source-level checks. When the user accepts a design pattern, preserve it in `docs/DESIGN.md` and reuse it on later pages.

## Commits and Pull Requests

The history is small; its latest commit uses a `docs:` prefix. Use concise, imperative commit subjects, with a lowercase type prefix where useful (for example, `docs: clarify reservation flow`). Keep changes focused, link the relevant SDD file, list migrations or configuration changes, and report checks and relevant browser verification. For explicitly requested school screenshots, use synthetic data and verify that no real customer information is visible.

## Security and Configuration

Keep credentials, `.env` files, private reservation data, local databases, and generated archives out of commits. Use `.env.example` as the safe configuration reference. Reports must be based on persisted records; never add demo credentials, fake reservations, or personal data to templates or fixtures.
