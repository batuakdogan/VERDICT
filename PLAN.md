# VERDICT · focused MVP

Demonstrate evidence-grounded contract review in five minutes. This checklist supersedes the original effort estimates. One developer with Codex, one phase per approval. The remaining four phases target 8–13 development days, excluding manual adjudication and account approvals.

## Phase 1 · Foundation and infrastructure

- [x] Initialize Git, Django 5.2, Python 3.13 and Compose with PostgreSQL 17 and pgvector.
- [x] Separate privileged migration and cleanup commands from restricted API connections.
- [x] Migrate workspace and guest session tables. Force row-level security and deny queries without context.
- [x] Create or reuse a temporary guest, verify expiry and isolate two clients over HTTP.
- [x] Add reproducible tests, local startup, CI workflow and Supabase handoff documentation.
- [x] Run Django checks, migration drift detection, 12 tests and the HTTP smoke check locally.
- [x] Owner approved Phase 1. No remote database changes, paid resources or deployment.

## Phase 2 · Document intelligence

- [x] Commit Phase 1 locally after removing inline development credentials and reviewing the staged files.
- [x] Add original synthetic NDA, SaaS and service contracts. Restrict public imports to the approved catalog. Accept private PDF, DOCX and TXT through the operator command.
- [x] Validate, fingerprint and deduplicate builds. Preserve raw source, normalized text, block metadata and half-open character ranges.
- [x] Segment clauses and return full or partial quotations across pages. Test repeated strings, Unicode, tabs and CRLF.
- [x] Add exact scoped pgvector retrieval, configurable dimensions, deterministic offline mock and an opt-in Gemini adapter. The SDK was tested with a stub only. Live semantic quality remains unverified.
- [x] Run 41 tests on PostgreSQL 17 with pgvector 1.0.0 and 0.8.2. Verify both HTTP walkthroughs and document the [API](DOCUMENTS.md). No remote database or cloud operations.
- [ ] Owner review before Phase 3. Keep live calls off until explicitly authorized.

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
