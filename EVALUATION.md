# Evaluation and reviewer feedback

## Reproduce an offline run

Start with the [local setup](README.md#start-locally). Rebuild the image after upgrading from Phase 3. The operator CLI uses the local migration container. Guest database credentials cannot access benchmark tables.

```sh
docker compose build api
docker compose up -d --wait api
docker compose run --rm migrate verdict cases list --dataset development
docker compose run --rm migrate verdict evaluate --dataset standard --prompt v1
docker compose run --rm migrate verdict evaluate --dataset standard --prompt v2
docker compose run --rm migrate verdict compare --runs 1 2
docker compose run --rm -T migrate verdict compare --runs 1 2 --json > /tmp/verdict-comparison.json
docker compose run --rm -T migrate verdict export 1 > /tmp/verdict-run.json
```

Use the IDs printed by evaluate. Every command supports JSON. Offline execution invokes the production rules on the case passages without any model, fixture replay or prompt execution. Identical offline predictions are a reproducibility check. They give no evidence about comparative model quality.

## Data and run identity

[Standard](backend/evaluations/data/standard.jsonl) contains 40 held-out English synthetic mini-agreements, eight per rule. [Development](backend/evaluations/data/development.jsonl) has two different examples per rule. Use development for tuning. The public standard split is a regression set and may not be unseen by providers. Do not tune against it. The loader checks both files for overlapping normalized inputs, duplicate IDs, malformed labels and quotations absent from the source. Review template similarity manually.

All initial labels are generated and pending human verification. Treat metrics as provisional agreement with proposed labels. Each ordered passage list represents a complete mini-agreement for its target rule. Missing-clause labels rely on that scope. Expected evidence contains full verbatim passages. An empty list means no citation is required. Expected categorical values measure the raw interpretation before policy checks. A maintainer must independently adjudicate labels and evidence before committing a verified dataset revision. No visitor material enters these files.

Each run freezes the ordered manifest, its SHA-256, policy definitions, prompt text and hash, provider model ID, SDK, schema, decoding settings, rates, limits and source hashes. Reproduce code from the matching Git revision and dependency lock. Compare one change at a time. Use the same model for prompt tests or the same prompt for model tests. Provider aliases can change. Pin immutable model IDs when available. Even temperature zero does not guarantee identical live results.

Results persist as each case finishes. A failed model call remains a failure without offline substitution. Process interruption leaves an incomplete run available for export. Comparison rejects incomplete runs, different case sets, modes, dataset versions, policies, schemas or scoring code. Inspect configuration_changes for other differences. Case entries include both predictions, sources, raw model output, errors, changed evidence, latency and cost deltas. A pass requires the expected status and severity, no rejected citation and the complete expected evidence when specified. Comparisons track improvement, regression, unchanged pass and unchanged fail separately from prediction changes.

## Scorecard

The pipeline covers every case. The deterministic policy subset covers payment and termination. Those rules never request inference. The interpretation subset covers liability, renewal and law after verification and policy scoring. During live execution, raw model fact accuracy compares the selected topic value against the expected value before rule overrides, divided by all requested model cases including failures. The model receives only the source positions and text. It never sees labels, reasons or expected evidence.

| Metric | Calculation |
| --- | --- |
| Precision | TP / (TP + FP) |
| Recall | TP / (TP + FN) |
| F1 | 2TP / (2TP + FP + FN) |
| False positive rate | FP / (FP + TN) |
| False negative rate | FN / (FN + TP) |
| Classification accuracy | Exact five-status matches / all cases, including failed executions |
| Coverage | Definitive predictions / definitive reference cases, restricted to that subset |
| Citation match | Cases with at least one citation and every emitted quotation matching the cited source position / cases requiring evidence |
| Expected evidence match | Exact full quotation multiset matches / cases requiring evidence |
| Structured validity | Final schema-valid, completed responses / requested model cases including timeouts |
| Semantic support | Fully supported / human-rated results, with partial and unsupported counts reported separately |

Binary scoring treats violation and missing required clause as alerts. Compliant is negative. Ambiguous and insufficient reference labels do not enter binary denominators. An abstention or failure counts as no alert, which can lower false-positive rates. Read coverage and failure counts alongside the rates. Undefined metrics are null. Exact quotation matching is distinct from the semantic meaning of the passage.

After inspecting a result and its complete sources, record one independent support rating using the following form. Replace the example arguments with actual findings. This does not change a label, case or prediction. The export and comparison compute ratings at read time.

```text
verdict rate RUN_ID CASE_ID supported|partial|unsupported --reviewer ALIAS --reason "Justification"
```

Check exceptions, parties, timing and whether the conclusion follows. For an absence claim, inspect the full mini-agreement. Leave a result unrated if no competent reviewer has examined it.

## Live safeguards and cost preflight

No cloud variables are required offline. Before any authorized live test, verify current model availability, data terms, prices, billing and credit eligibility. Supply the following server environment variables via a private shell or secret manager. Keep them out of Git. The operator container does not automatically inherit host settings. Explicitly forward the named values. Do not put live settings in the web service environment for an isolated operator test.

| Variable | Required value |
| --- | --- |
| REVIEW_LIVE | true |
| GEMINI_API_KEY | Authorized Google AI Studio key |
| GEMINI_GENERATION_MODEL | Approved generation model, default gemini-3.1-flash-lite |
| REVIEW_DAILY_CENTS | UTC daily cap in US cents, default 60 |
| REVIEW_MONTHLY_CENTS | Positive local spending ceiling in US cents |
| REVIEW_INPUT_RATE, REVIEW_OUTPUT_RATE | Current positive integer microdollars per million input and billed output tokens |
| EMBEDDING_MODE | gemini for smoke only |
| GEMINI_EMBEDDING_MODEL | Compatible model, default gemini-embedding-2 |
| EMBEDDING_DIMENSIONS | Supported output size, default 768 |
| EMBEDDING_INPUT_RATE | Positive microdollars per million embedding input tokens for smoke |

For example, USD 0.25 per million corresponds to 250000 microdollars per million. A dry run needs no key. Without configured prices it reports a separate illustrative reservation using USD 0.25 input and USD 1.50 output per million. This is an example, not verified current pricing. The configured maximum stays null until both rates are positive.

```sh
docker compose run --rm -e REVIEW_INPUT_RATE -e REVIEW_OUTPUT_RATE -e GEMINI_GENERATION_MODEL migrate verdict evaluate --dataset standard --prompt v1 --dry-run
```

The standard projection includes 24 categorical requests and at most two attempts per request. Each reserves up to 8192 input and 2048 output tokens, rounding up per attempt. Multiply the per-attempt maximum by 48. Numeric cases cost zero model tokens. Verify the displayed model, dataset and amount before authorizing each run. The daily and monthly counters are shared with interactive generation. Each successful single-attempt generation with reliable usage releases unused capacity against its original UTC buckets. Failures, unknown usage, retried calls and unmetered embeddings keep their full reservations. A unique settlement marker per ticket and request index makes retries idempotent. PostgreSQL commits the marker and both adjustments together. Interrupted jobs can leave conservative holds. Known costs use reported prompt tokens and output including thinking, rounded up to microdollars. Unknowns and retries are counted separately. Provider charges for failed attempts may be unavailable. Mean and nearest-rank p95 latency use measured calls including retries and exclude inter-request pacing. No account-wide billing guarantee is implied.

Only after explicit authorization, use this shell helper with the variables exported. The smoke command sends the same synthetic sentence to three generation calls and one embedding call, checks the returned fact and exact quote, then verifies vector dimensions. It reserves three generation calls plus an allowance for 1024 embedding tokens. The full benchmark uses generation only. Replace APPROVED_AMOUNT with the exact configured maximum from the dry run. Live runs require both flags and valid settings.

```sh
verdict_operator() {
  docker compose run --rm -e REVIEW_LIVE -e GEMINI_API_KEY -e GEMINI_GENERATION_MODEL \
    -e REVIEW_DAILY_CENTS -e REVIEW_MONTHLY_CENTS -e REVIEW_INPUT_RATE -e REVIEW_OUTPUT_RATE \
    -e EMBEDDING_MODE -e GEMINI_EMBEDDING_MODEL -e EMBEDDING_DIMENSIONS -e EMBEDDING_INPUT_RATE \
    migrate verdict "$@"
}
verdict_operator smoke --confirm-live
verdict_operator evaluate --dataset standard --prompt v1 --live --approve-micro-usd APPROVED_AMOUNT
```

## Feedback and comparison API

Use the [existing session and CSRF contract](REVIEWS.md). Feedback belongs to the guest workspace identity, which is a pseudonymous reviewer ID, not a verified person. A finding is identified by its review UUID and rule name. Events are append-only under the API role. The original review, validated model response and resulting findings remain separate. Only the validated model output is retained for successful live calls. Rejected provider payloads are not archived.

- GET or POST `/api/v1/reviews/{uuid}/feedback/{rule}/` returns the original and ordered history or records a decision. Approve accepts an optional reason. Reject requires one. Correct requires a reason and a replacement status, severity and explanation.
- POST `/api/v1/feedback/{event_uuid}/candidate/` nominates a correction once. The candidate references its event, source review and evidence. It stays pending and expires with the workspace. There is no promotion endpoint.
- POST `/api/v1/playground/compare/` uses the existing playground JSON without a prompt field. It reserves both calls atomically and returns independent v1 and v2 review IDs, findings and provider status. Quotas, consent, short-input screening and expiry apply. Show degraded results as such. Neither offline path performs model inference.

Example request bodies in endpoint order.

```json
{"action":"correct","reason":"Schedule overrides the general deadline","correction":{"status":"REQUIRES_HUMAN_REVIEW","severity":"medium","explanation":"Check which schedule governs the invoice."}}
```

```json
{}
```

```json
{"clause":"The equipment lease renews automatically each spring.","playbook":"standard","synthetic":true,"external_consent":true}
```

## Initial local baseline

Offline runs 1 and 2 used the standard split with v1 and v2 selected. Both matched 38 of 40 provisional labels, with no prediction or evidence changes. These deterministic checks do not run either prompt. The two disagreements are retained for independent review.

- **law-05** returned insufficient evidence for a jurisdiction to be chosen later. The provisional label asks for human review.
- **law-08** returned a violation because the text names New York courts. The proposed label is insufficient evidence because a forum clause alone does not select governing law.

No model accuracy or human support rate was measured. Do not tune a prompt against these held-out examples.

## Local Gemini preflight

Enter the key only in the ignored root .env. Keep REVIEW_LIVE=false and EMBEDDING_MODE=mock at rest. For an explicitly authorized smoke test only, the following one-shot command reads .env and overrides these flags for the operator container. Do not enable live generation for the running web API just to test the SDK.

```sh
docker compose run --rm --env-from-file .env -e REVIEW_LIVE=true -e EMBEDDING_MODE=gemini migrate verdict smoke --confirm-live
```

No restart is required for this command. To apply updated settings to the web service use docker compose up -d --force-recreate api. REVIEW_LIVE=false stops new generation calls after recreation. Existing calls may finish. Credentials remain server-side. The smoke test makes one embedding request, one v1 analysis and two independent analyses of the same clause with v1 and v2. Results are compared without declaring a winner.

[Google standard text prices](https://ai.google.dev/gemini-api/docs/pricing) used for planning are $0.25 input and $1.50 output per million Gemini 3.1 Flash-Lite tokens and $0.20 per million Gemini Embedding 2 text tokens. Assuming 1,000 input and 300 billed output tokens per generation and 30 embedding tokens, the smoke estimate is $0.002106. Two standard runs use 48 generations for $0.0336 under the same assumption. Actual bills depend on token usage and retries. Conservative reservations are $0.030925 and $0.49152 respectively, before credits. Both fit the initial $0.60 UTC daily and $5 calendar-month caps on a fresh meter. Atomic reservations cover API generation, operator runs, smoke and private embedding imports sharing this database and local secret. Counters are not provider-side billing caps.

For public testing start with four playground calls per session and ten per IP per UTC hour, two calls per pair. Reduce sample limits from 20/60 to 5/15 before public exposure. Verify trusted proxy configuration first. The input guard estimates token usage using byte lengths and schema allowance. The output cap is 2048 tokens. Generation permits one transient retry. Embedding retries are disabled. Approved samples have labeled hand-authored fixtures, not a cache of live results. Arbitrary clauses use deterministic fallback. Quota denials return 429.

## Provisional live comparison

[Dashboard snapshot](benchmarks/standard-gemini-v1-v2.json) contains local runs 3 and 4, their configurations and 40 paired results. The only configuration differences are prompt ID, template and hash. Requests ran sequentially, v1 first, with 4.2 seconds between model cases. Latency excludes that delay. All 48 live generations succeeded on the first attempt. No raw output or input came from a guest. The 16 numeric checks per run were deterministic.

All labels await human verification. The final pipeline gained two matches (insurance and court venue). On raw model facts v2 gained three and lost one. Both models missed the liability carve-out and v2 treated inferred consent as automatic renewal. Rule checks caught those errors. Check raw model outputs separately from the final evidence. The binary metrics exclude uncertain reference cases, including both corrected classifications. This small single pass cannot establish statistically reliable superiority.

Both counters started with $0.030925 held for a prior smoke test. The benchmark reserved $0.491520, released $0.481562 and retained $0.009958 using rounded-up per-response estimates. No previous reservations were adjusted.
