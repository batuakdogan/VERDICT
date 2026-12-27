# Contract review API

Run the [local stack](README.md#start-locally), then execute the offline example.

```sh
docker compose exec -T api python tests/review_smoke.py
```

The [example](backend/tests/review_smoke.py) obtains CSRF and guest cookies, imports the SaaS sample, runs the standard policy, changes its payment limit and checks both outcomes. It refuses to run when live inference is enabled.

## HTTP contract

Use the existing [guest session](README.md#http-contract). Paths below start with `/api/v1/`. Send JSON and an X-CSRFToken header on writes. All reads are scoped to the guest. Cross-workspace IDs return 404. Invalid fields return 400, expired sessions 401 and exhausted quotas 429. The synchronous creation endpoints return 201 with an ID, policy snapshot, provenance and status.

| Method | Path | Behavior |
| --- | --- | --- |
| GET | playbooks/ | List presets, policy versions, prompt IDs, processing notice and effective live availability |
| POST | reviews/ | Review a ready catalog document using its UUID |
| GET | reviews/{id}/status/ | Inspect complete or degraded status and generation metadata |
| GET | reviews/{id}/findings/ | Return all five findings |
| GET | reviews/{id}/evidence/{rule}/ | Inspect the extracted value, rationale, verification state and citations |
| POST | reviews/{id}/recalculate/ | Validate changes and append a new immutable snapshot linked to the parent |
| POST | playground/ | Analyze one synthetic clause with the selected preset and prompt |

Request bodies in order for sample review, recalculation and playground.

```json
{"document":"<id returned by documents/samples/saas/>","playbook":"standard","prompt":"v1"}
```

```json
{"changes":{"payment":{"days":60,"severity":"medium"},"renewal":{"required":true},"law":{"jurisdiction":"england_wales"}}}
```

```json
{"clause":"The customer shall pay within 45 days.","synthetic":true,"external_consent":true,"playbook":"flexible","prompt":"v2"}
```

Both presets support payment maximum and termination minimum in days (1–365). Severity accepts low, medium, high and critical. Required controls whether the rule imposes a requirement. Liability seeks a cap and renewal requires express consent or no automatic renewal. Supported governing law identifiers are england_wales, new_york and delaware. Ambiguity and insufficient evidence remain visible even when a requirement is optional. Changes apply to the child review only. Recalculate from that child to keep its edits. Canonical policy JSON is hashed with SHA-256. There is no shared mutable preset.

## Source and scoring

A full scan of the short, approved sample is intentional. Match issued clause positions and verbatim raw text against [Phase 2 references](DOCUMENTS.md). Reject mismatched quotes without retaining the fabricated text. A deterministic check can flag contradictions or a model claim lacking supporting language even when the quote exists. Semantic support still needs a human. Full missing-clause conclusions require a complete known sample. A partial excerpt can only demonstrate insufficient evidence for an absent topic.

Numeric checks extract unambiguous deadlines from source, separate breach cure periods from notice and flag competing terms. The SaaS schedule explicitly overrides the first invoice, so the payment ceiling is checked against the longer ordinary deadline. Business days, qualifiers and party-specific deadlines can require human review. This English-language ruleset is intentionally conservative and incomplete. It is not legal advice.

Each Review row contains the workspace, optional document, parent ID, timestamp, versioned rules, extracted facts and citations, findings and provenance. PostgreSQL forces RLS and the API role can only select and insert. Findings are addressed by review UUID and rule. Recalculation copies verified facts and records zero new calls. Expired guest cleanup deletes snapshots and expired meter rows with the privileged cleanup command.

## Provider and limits

- Default **fixture** mode uses hand-authored categorical interpretations keyed to the exact SHA-256 of the three samples. Numeric checks are deterministic. Offline custom text uses rules only. There is no simulated prompt improvement.
- **Gemini** uses the official google-genai SDK, server-selected generation model, [v1](backend/reviews/prompts/v1.txt) or [v2](backend/reviews/prompts/v2.txt), strict Pydantic JSON validation and no tools. The model interprets liability, renewal and law. Django applies policies. Documents are JSON data, never system instructions. Results are constrained to known labels and citations. Do not render evidence as HTML.
- Load server values through the ignored .env file. Enabling live generation requires explicit authorization, REVIEW_LIVE=true, a GEMINI_API_KEY, a positive REVIEW_MONTHLY_CENTS limit and positive REVIEW_INPUT_RATE and REVIEW_OUTPUT_RATE. Rates are integer microdollars per million tokens. Verify current pricing and model eligibility before enabling. Never store secrets in the example file. Embedding configuration remains separate.
- Maximum two generation attempts, 12 seconds per SDK request. Only selected transient HTTP failures retry. A timeout does not retry. Provider failure leaves a degraded result with labeled fixture or deterministic fallback. Usage and cost may be unknown. Recorded provider latency includes retries. Estimated cost uses reported prompt, candidate and thinking counts for the returned response. Unknown failed-attempt charges are not measured.
- Reserve both attempts before network I/O, using a conservative input byte check plus schema allowance against 8,192 tokens and 2,048 output tokens per attempt. Daily and monthly meters release unused capacity once after a successful single attempt with reliable token counts. Unknown usage, failures and retried calls keep their full reservation. It does not replace provider-side account limits. No database transaction spans network calls.
- Require one printable fictional clause, at most 600 characters, 4 KiB JSON, no file attachments and both affirmative flags. Warn before submission that live processing sends text to Google Gemini. Reject common secret, personal identifier, link, multi-clause and injection patterns. These checks cannot prove synthetic origin or detect every hostile input. Evidence may contain the submitted clause until session cleanup. No guest content goes to shared fixtures.
- Allow four custom calls per workspace and ten per IP per UTC hour, enough for two and five prompt pairs respectively. Sample reviews and policy edits share a separate 20-per-session and 60-per-IP hourly allowance. PostgreSQL atomically increments HMAC-keyed counters. Run cleanup_guests regularly. Only trust the direct peer address locally. Configure trusted proxy handling and concurrency limits before deployment.
- Use the [paired comparison endpoint](EVALUATION.md#feedback-and-comparison-api) to reserve and run both prompt versions. Compare only successful live responses. No feedback system, benchmark dashboard or public uploads are enabled.

Run the full suite with `docker compose run --rm migrate pytest -q`. The tests stub all model calls. SDK compatibility with the selected live model, actual token billing, real latency and interpretation quality remain unverified.
