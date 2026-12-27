# VERDICT

[Run the interactive demo](FRONTEND.md) · [Desktop review](screenshots/review.png) · [Mobile review](screenshots/mobile-review.png)

An open-source AI contract review and evaluation engine in development. The local backend supports guest workspaces, private operator imports and evidence-linked retrieval. See [Document intelligence](DOCUMENTS.md) for API examples, limits and offline search. See [PLAN.md](PLAN.md) for the six-phase roadmap and [REVIEWS.md](REVIEWS.md) for playbook changes, Gemini controls and the Custom Clause Playground.

VERDICT is an experimental review assistant. It does not provide legal advice.

See [Evaluation and feedback](EVALUATION.md) for the benchmark CLI, metric definitions, reviewer history and Gemini preflight.

## Start locally

Install Docker with Compose v2. From the repository root, run the following commands. The first build downloads images and Python packages. Run the Python 3 helper once to generate an ignored .env file. Keep it with the database volume. No cloud account is needed.

```sh
python3 local_env.py
docker compose build api
docker compose up -d --wait api
curl -fsS http://127.0.0.1:8000/health/
docker compose exec -T api python tests/smoke.py
docker compose exec -T api python tests/document_smoke.py
docker compose exec -T api python tests/review_smoke.py
```

The smoke test creates two short-lived local guest workspaces. There is no frontend yet. If port 8000 is busy, set VERDICT_PORT in .env and adjust the host URL. The API binds only to loopback. PostgreSQL stays inside Compose. Local credentials and the development server must never be used in production.

```sh
docker compose run --rm migrate python manage.py check
docker compose run --rm migrate python manage.py makemigrations --check --dry-run
docker compose run --rm migrate pytest -q
docker compose run --rm migrate python manage.py cleanup_guests
docker compose down
```

Stopping preserves the database volume. Restart the API after Python edits. Rebuild after changing requirements. Django migrations run automatically when the stack starts. The database image initializes the restricted role on first creation only. Tests create a separate temporary PostgreSQL database.

## HTTP contract

| Method | Route | Behavior |
| --- | --- | --- |
| GET | /health/ | Checks PostgreSQL connectivity and vector extension version. |
| GET | /api/v1/workspaces/current/ | Sets a CSRF cookie. Returns 401 without a valid guest or 200 with workspace ID and expiry. |
| POST | /api/v1/demo/sessions/ | Send the CSRF cookie and its value as X-CSRFToken. Creates a guest with 201 or returns the active guest with 200. |

The browser retains the HttpOnly verdict_guest cookie. The response never contains its token. Session duration is two hours from creation. Expiry blocks access immediately. Run cleanup_guests to remove expired rows. No background worker is required.

## Architecture and interview notes

Django handles workspace and document JSON endpoints. Plain Django avoids an extra API framework for this limited surface. One PostgreSQL instance stores workspaces and guest credentials. A health check confirms vector support, and a real vector distance test verifies the extension works. Document builds and clause vectors use the same database.

| Table | Fields and constraints |
| --- | --- |
| workspaces_workspace | UUID primary key, creation time |
| workspaces_guestsession | Workspace primary key and foreign key, unique SHA-256 digest of a random 32-byte token, indexed expiry |
| documents_document | UUID, workspace FK, name, sample, SHA-256, parser, model, dimensions, status, error, timestamps, raw and normalized text, JSON blocks |
| documents_clause | Document FK, unique position per build, number, heading, start, end, normalized text, vector |

The UUID identifies the workspace. Possessing that UUID grants no access. An unpredictable browser cookie authenticates a guest. Hashing it keeps the raw bearer credential out of the database. The digest is appropriate for a random high-entropy token. User passwords would require a password hashing algorithm.

Django opens a transaction, hashes the cookie, and sets a transaction-local PostgreSQL setting. A row-level security policy exposes only the matching unexpired session. Django derives the workspace ID from that row and sets a second local value. Reading a workspace requires both its ID and a visible session. Insert policies check scope. The API role cannot update or delete guest identities. Document updates are limited to processing fields. Workspace creation and guest creation commit together.

PostgreSQL clears local settings on transaction completion. Reusing a connection cannot carry the previous visitor's scope into another transaction. The tests alternate two guests on one connection and deliberately mismatch the workspace and digest. Future tenant-owned tables need their own policies and explicit workspace filters.

The migration service uses the local database administrator. The API connects as verdict_app, which cannot bypass RLS. The API has read-only access to Django's migration ledger because runserver checks migration status. The policy protects against accidental unscoped ORM queries. Arbitrary SQL execution or compromise of the trusted backend is outside that guarantee. Authenticated memberships, role management and production hardening are future work.

## Supabase handoff

Local settings always use the Compose host db and database verdict. The optional Supabase placeholders in .env.example are intentionally inactive. No remote startup or migration path is enabled. No service keys belong in Git or a browser.

Before any authorized remote work, confirm the target via Supabase MCP and compare schemas, migration history, vector version, grants and Auth configuration. The local vector extension reported 1.0.0 while the development inspection reported 0.8.2 available. Both versions passed the 41-test local suite. Remote configuration remains unverified. Keep Django migrations authoritative.

Use a dedicated private application schema or explicitly restrict exposed schemas and default grants. Provision separate migration and runtime identities, review role names and search paths, and test RLS under the actual non-owner runtime account. The local init.sql and its passwords are exclusively for Compose. Never copy them to a managed instance. Validate signed Supabase tokens against the configured issuer, audience and public keys, then check membership before setting workspace scope. PostgreSQL connections do not inherit browser identity automatically. Configure private storage and signed reads only when needed.
