# Verdict

[Live demo](https://verdict-web-884842791445.europe-west1.run.app) · [Screenshots](screenshots/README.md) · [Five-minute walkthrough](FRONTEND.md) · [Health](https://verdict-web-884842791445.europe-west1.run.app/health/)

Review synthetic agreements against a versioned playbook, trace findings to exact quotations and compare two Gemini prompts. Verdict is experimental and does not provide legal advice.

![A SaaS agreement with its payment finding and evidence](screenshots/review.png)

Try changing the payment limit from 30 to 60 days. The 45-day clause becomes compliant using previously verified facts. Inspect the first-invoice exception and record a reviewer decision. Corrections can become evaluation candidates pending human verification.

## Architecture

```text
Browser → Next.js on Cloud Run → IAM-protected Django API
                                  ├─ Supabase PostgreSQL + pgvector
                                  └─ Gemini API for consented Playground requests
```

The public service renders the interface and forwards same-origin requests using its runtime identity. Django checks CSRF, resolves a temporary guest and scopes database access inside each transaction. Only the backend identity reads the three application secrets. The database role has no RLS bypass. Both services scale from zero to two instances.

The three samples are seeded separately for each workspace. Their saved interpretations and offline retrieval keep browsing independent of Gemini. The Playground accepts fictional clauses only. It reserves spend before inference and reconciles known successful usage. A prompt pair consumes two of four session calls and ten hourly calls per IP. Daily and monthly generation estimates are capped at $0.60 and $5 respectively. Do not submit private documents or personal information.

## Prompt comparison

Provisional agreement with synthetic labels awaiting human verification. The [saved Gemini benchmark](benchmarks/standard-gemini-v1-v2.json) uses gemini-3.1-flash-lite.

| Measure | v1 | v2 |
|---|---:|---:|
| Raw interpretation accuracy, 24 cases | 83.3% | 91.7% |
| Pipeline accuracy, 40 cases including 16 deterministic | 95% | 100% |
| Binary alert F1 | 1.00 | 1.00 |
| Exact citation match | 100% | 100% |

Binary F1 excludes uncertain reference labels. A matching quote alone does not establish semantic support. See [evaluation methods](EVALUATION.md), [document ingestion](DOCUMENTS.md) and [review policies](REVIEWS.md).

![Saved benchmark comparison](screenshots/evaluations.png)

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

The smoke test creates two short-lived local guest workspaces. In a second terminal, use Node 22 and run `cd frontend && npm ci && npm run dev`. Open http://127.0.0.1:3000. Leave REVIEW_LIVE=false for offline use. The local UI assumes port 8000. Reserve VERDICT_API for Cloud Run. The API binds only to loopback. PostgreSQL stays inside Compose. Local credentials and the development server must never be used in production.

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

## Deployment notes

Build the API with the backend directory as context. Build the web image from the repository root using frontend/Dockerfile so the saved benchmark is included. Target linux/amd64. Use separate service accounts and grant the web identity invocation access to the private API. Set VERDICT_API to the API HTTPS origin. The Next.js route uses a Google identity token and forwards only selected browser headers. Keep the generated Cloud Run URL as the direct ingress. Revisit the trusted IP boundary before adding a CDN or another proxy.

Django reads API_HOST, WEB_ORIGIN, PGUSER and PGHOST at runtime. The restricted login uses Supabase session pooling and a private schema search path. Inject PGPASSWORD, LOCAL_DJANGO_KEY and GEMINI_API_KEY from Secret Manager. The production Django key is independent of local development. Set REVIEW_LIVE=false on the API to disable new Gemini requests. Use the same pricing units as .env.example and verify rates before switching models.

Guest authorization expires after two hours. Expiry prevents further access. Physical cleanup of expired rows requires a separate maintenance role and is not scheduled on the hosted database.

The default Playwright suite uses the offline localhost demo. Set DEMO_URL to override the origin. LIVE_TEST=1 explicitly selects live assertions and can incur generation charges when used with a live deployment.
