# KopizinaHub Project Constitution

These rules apply to every implementation and documentation change. If a proposal conflicts with this file, update the constitution only after agreeing on the new rule and documenting the reason in `SPEC.md`.

## Security and roles

1. Public registration creates a customer account only. Never accept a role, `is_staff`, or `is_superuser` value from public form data.
2. `/admin/` is an application-native business dashboard available only to active superusers. Do not expose or use Django’s built-in admin interface; staff and floor managers use the application’s staff pages.
3. Every customer-facing query and mutation must enforce ownership on the server. Hiding a link or button is not authorization.
4. Use Django password hashing, CSRF protection, form validation, and safe HTTP methods. State-changing actions use POST and validate role and ownership on every request.
5. Do not commit credentials, real customer data, demo accounts, or fabricated business records.

## Product truth

1. `SPEC.md` defines intended behavior, `PLAN.md` describes the architecture, and `TASKS.md` records implementation status. Keep them aligned as work progresses.
2. Persist operational data in Django models backed by SQLite. Dashboard metrics and reports must be calculated from those records, not hard-coded examples.
3. Payments are recorded manually by authorized staff for this school project; do not imply that online payment processing exists.
4. Distinguish working features from planned features in the README.

## Implementation and design

1. Keep the Django project runnable from the repository root and separate public, account, reservation, operations, and administration responsibilities into apps.
2. Use `docs/DESIGN.md` as the visual authority and `docs/kopizina_web_platform_prototype.html` as a layout reference. Do not copy its fake authentication, role selector, demo credentials, or in-memory records.
3. Prefer Django templates, semantic HTML, and plain CSS/JavaScript. Add dependencies or external services only after recording a clear requirement in `SPEC.md`.
4. Treat `school_docs/` as a separate school deliverable. Do not create or update it during ordinary application work unless the user explicitly requests school-facing documents or screenshots.
