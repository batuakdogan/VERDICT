# VERDICT · focused MVP

Demonstrate evidence-grounded contract review in five minutes. Work autonomously within each approved phase. Run all tests, fix failures, update technical documentation and commit locally. Stop for review after each phase. No publication without approval. Keep completion reports under 250 words and omit time estimates.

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
- [x] Phase 2 approved. Keep live calls off until explicitly authorized.

## Phase 3 · Review engine

- [x] Add versioned presets, five policy rules, structured Gemini interpretation and verified evidence with immutable guest review snapshots.
- [x] Implement the [review and playground APIs](REVIEWS.md), prompt versions, deterministic rescoring, labeled offline fixtures, rate and cost reservations and provider failure handling.
- [x] Run 68 local tests and all three HTTP walkthroughs. Live Gemini remains unverified. No paid calls, deployment, remote database changes or publication.
- [x] Phase 3 approved.

## Phase 4 · Feedback and evaluation

- [x] Preserve original findings and append reviewer decisions and reasons. Keep explicitly nominated corrections isolated from the benchmark.
- [x] Create 40 held-out synthetic cases and 10 development cases across five rules. All labels are pending human verification.
- [x] Implement [evaluation, export and regression comparison](EVALUATION.md), human support ratings, independent playground results, spend preflight and an opt-in Gemini smoke test.
- [x] Verify 85 automated tests and two persisted offline runs. Both matched 38 of 40 provisional labels. No live inference or claim about prompt quality.
- [x] Saved provisional live Gemini runs 3 and 4 after separate authorization. Verified atomic cost settlement.
- [ ] Adjudicate labels before publication.
- [x] Owner approved Phase 4 and the live benchmark.

## Phase 5 · Product experience

- [x] Implement the [local Next.js experience](FRONTEND.md), two-way source navigation, policy recalculation, reviewer history and pending candidates.
- [x] Connect the synthetic Playground and show the saved Gemini benchmark with separate model and pipeline metrics.
- [x] Verify the production build, TypeScript, 90 Django tests and desktop/mobile Playwright journeys including isolation and simulated provider failure. Inspect [screenshots](screenshots/).
## Phase 5.1 · Editorial redesign

- [x] Replace the landing workspace with a live policy annotation, extend the editorial identity throughout the app and inspect [three viewport sizes](screenshots/README.md).
- [ ] Owner review before Phase 6.

## Phase 6 · Release and open source

- [ ] Recheck model availability, prices, credits, project access and Supabase compatibility. Require explicit approval before paid activation or remote changes.
- [ ] Deploy Next.js and Django on Cloud Run with zero minimum instances. Use Artifact Registry, Secret Manager, Cloud Logging and GitHub Actions federation. Add Cloud Tasks only for slow interactive operations and Cloud Run Jobs only for finite workloads that need them.
- [ ] Run end-to-end checks for tenancy, abuse limits, prompt injection, expiration and cold starts. Finish license review, setup guide, screenshots, recording and release notes.

## Custom Clause Playground release checks

- Accept one plain-text synthetic clause only, maximum 600 Unicode characters and 4 KiB request body. Restrict playbooks and model IDs server-side. No uploads, URL fetching, tools or arbitrary prompt fields.
- Explain before submission that the clause will be sent to Google Gemini. Require explicit confirmation that the text is fictional and contains no confidential or personal data. Reject likely identifiers, secrets and multi-clause pastes. Automated checks cannot prove fictional origin.
- Limit to two prompt pairs per workspace and five pairs per IP per hour using a short-lived keyed digest. Limit concurrency, reserve the maximum cost of both calls atomically and enforce input and output token ceilings. Start with a shared $10 monthly AI ceiling pending approval. Fail closed if limits, pricing or identity are unavailable.
- Avoid raw input in logs, URLs, shared caches and analytics. Bind any saved result to its expiring workspace. Never use guest input as training or benchmark data. Show a timeout or partial comparison honestly. Never substitute saved results for custom input.
- Test bypass attempts, concurrent submissions, budget exhaustion, expiration, leakage between visitors and duplicate requests before release. Display the experimental assistant and no-legal-advice disclaimer.
