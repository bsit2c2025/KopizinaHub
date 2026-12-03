# Contributing to KopizinaHub

## Before changing code

1. Read [`CONSTITUTION.md`](CONSTITUTION.md), [`SPEC.md`](SPEC.md), [`PLAN.md`](PLAN.md), and [`TASKS.md`](TASKS.md).
2. Check whether the behavior is accepted scope or still a proposed idea.
3. Update `SPEC.md` first for behavior or architecture changes; include access rules, invalid input, and acceptance criteria.
4. Use [`docs/DESIGN.md`](docs/DESIGN.md) for visual decisions and the HTML prototype for composition only. Do not copy its browser-only authentication, demo credentials, or fake records.

## Development

Run commands from the repository root:

```bash
python -m venv .venv
source .venv/bin/activate  # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python manage.py migrate
python manage.py runserver
```

Keep Django responsibilities in `accounts/`, `reservations/`, and `operations/`; shared templates and assets live in `templates/` and `static/`. Add migrations with model changes. Public signup creates customers only; superusers assign staff roles. Enforce ownership and role checks on the server for every protected request.

## Verification and review

Run `python manage.py check`, `python manage.py test`, and `python manage.py makemigrations --check` when changing models. Verify the relevant browser flows and account roles. Keep changes focused; describe user-visible behavior, migrations, configuration, checks, and school-document updates in the review notes. Never commit secrets, local databases, real customer data, or unverified screenshots.
