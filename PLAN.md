# VERDICT · focused MVP

Demonstrate evidence-grounded contract review in five minutes. This checklist supersedes the original effort estimates. One developer with Codex, one phase per approval. The remaining 9–15 development days are a planning target, excluding manual adjudication and account approvals. Re-estimate after Phase 2.

## Phase 1 · Foundation and infrastructure

- [x] Initialize Git, Django 5.2, Python 3.13 and Compose with PostgreSQL 17 and pgvector.
- [x] Separate privileged migration and cleanup commands from restricted API connections.
- [x] Migrate workspace and guest session tables. Force row-level security and deny queries without context.
- [x] Create or reuse a temporary guest, verify expiry and isolate two clients over HTTP.
- [x] Add reproducible tests, local startup, CI workflow and Supabase handoff documentation.
- [x] Run Django checks, migration drift detection, 12 tests and the HTTP smoke check locally.
- [ ] Owner review before Phase 2. No remote database changes, paid resources or deployment.

## Phase 2 · Document intelligence · 1–2 days

- [ ] Import the synthetic NDA, SaaS and service agreement. Preserve raw text, headings, offsets and page references. Prefer deterministic clause lookup on the small corpus.
- [ ] Test repeated quotes, Unicode, missing text and reconstruction. Support local digital PDF, DOCX and TXT via simple import paths. Keep uploads disabled on the public deployment.
- [ ] Verify one retrieval example with Gemini embeddings when authorized. Keep lexical fallback and defer vector indexing until needed.

## Phase 3 · Review engine · 2–3 days

- [ ] Implement parameterized playbooks, severity and deterministic thresholds. Use google-genai and Pydantic for interpretation. Validate statuses, quote spans and ambiguity. Separate quote presence from semantic support.
- [ ] Add one bounded custom clause path using the same review service. Pin prompts v1 and v2 and record model, latency, tokens and estimated costs. Use saved, explicitly labeled results for demo templates.
- [ ] Test limits and provider failures before enabling live calls. Keep synchronous requests with deadlines unless measured latency justifies a queue.

## Phase 4 · Feedback and evaluation · 2–3 days plus human review

- [ ] Preserve original findings and append decisions and reasons. Create candidate cases in the temporary workspace. Never promote visitor text to the benchmark.
- [ ] Evaluate two prompts with one CLI and a versioned set of 30 manually reviewed synthetic cases, separate from development fixtures. Report precision, recall, F1, false positive rate, citation match, human support, validity, coverage, latency and cost. Persist paired diffs.
- [ ] Verify hand-calculated metrics and expose genuine saved runs. Keep replay fixtures separate from measured performance.

## Phase 5 · Product experience · 2–4 days

- [ ] Build one polished Next.js journey with a two-panel review, accessible highlights, policy edits, decision history and comparison. Use panels or tabs instead of separate administration dashboards.
- [ ] Restore the Custom Clause Playground. Visitors select a playbook and compare two live Gemini prompts on a short fictional clause. Apply the safeguards below.
- [ ] Time first use. Aim for 30 seconds to select a sample, 90 seconds to inspect evidence and edit policy, 60 seconds to correct a finding, 60 seconds to compare saved runs and 60 seconds to try the playground. Test keyboard, mobile and provider outage.

## Phase 6 · Release and open source · 2–3 days plus approvals

- [ ] Recheck model availability, prices, credits, project access and Supabase compatibility. Require explicit approval before paid activation or remote changes.
- [ ] Deploy Next.js and Django on Cloud Run with zero minimum instances. Use Artifact Registry, Secret Manager, Cloud Logging and GitHub Actions federation. Add Cloud Tasks only for slow interactive operations and Cloud Run Jobs only for finite workloads that need them.
- [ ] Run end-to-end checks for tenancy, abuse limits, prompt injection, expiration and cold starts. Finish license review, setup guide, screenshots, recording and release notes.

## Custom Clause Playground safeguards · proposed defaults

- Accept one plain-text synthetic clause only, maximum 600 Unicode characters and 4 KiB request body. Restrict playbooks and model IDs server-side. No uploads, URL fetching, tools or arbitrary prompt fields.
- Explain before submission that the clause will be sent to Google Gemini. Require explicit confirmation that the text is fictional and contains no confidential or personal data. Reject likely identifiers, secrets and multi-clause pastes. Automated checks cannot prove fictional origin.
- Limit to two prompt pairs per workspace and five pairs per IP per hour using a short-lived keyed digest. Limit concurrency, reserve the maximum cost of both calls atomically and enforce input and output token ceilings. Start with a shared $10 monthly AI ceiling pending approval. Fail closed if limits, pricing or identity are unavailable.
- Avoid raw input in logs, URLs, shared caches and analytics. Bind any saved result to its expiring workspace. Never use guest input as training or benchmark data. Show a timeout or partial comparison honestly. Never substitute saved results for custom input.
- Test bypass attempts, concurrent submissions, budget exhaustion, expiration, leakage between visitors and duplicate requests before release. Display the experimental assistant and no-legal-advice disclaimer.
