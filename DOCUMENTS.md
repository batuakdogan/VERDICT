# Document intelligence

Run the [local setup](README.md#start-locally), then run the complete HTTP example from the repository root.

```sh
docker compose exec -T api python tests/document_smoke.py
```

The [example client](backend/tests/document_smoke.py) gets a CSRF cookie, creates a fresh guest session, selects all three samples, lists clauses, searches each document and checks every returned quotation against the extracted source. Guest retrieval always uses deterministic **mock** token features. Results show similarity in that representation, never legal risk, confidence or verified semantic relevance.

## API

All paths below start with `/api/v1/documents/`. Use the guest and CSRF cookies described in the [HTTP contract](README.md#http-contract). POST requests need X-CSRFToken. An absent or expired session yields 401 after CSRF validation. An inaccessible document or clause yields 404. Invalid query parameters return 400.

| Method | Relative path | Behavior |
| --- | --- | --- |
| GET | catalog/ | Available samples and this workspace’s imported documents |
| POST | samples/saas/ | Empty body. Import nda, saas or service. New builds return 201, identical builds 200. |
| GET | {id}/ | Metadata, immutable extracted raw text, normalized text and source blocks |
| GET | {id}/status/ | Processing status and sanitized error |
| GET | {id}/clauses/ | Ordered positions, numbers, headings, normalized text and raw offsets |
| GET | {id}/clauses/{position}/source/?start=0&end=3 | Exact raw quote, version, page and paragraph spans. Omit both bounds for the entire clause. |
| POST | {id}/search/ | URL-encoded q and optional k. Query length 1–500, k 1–20, default 3. Maximum 8 KiB body. Returns mode, model, results and cosine scores. |

Example using the Python standard library inside the running container.

```sh
docker compose exec -T api sh -c 'cd tests && python -' <<'PY'
from document_smoke import get, post, HTTPError
try:
    get("workspaces/current/")
except HTTPError as error:
    assert error.code == 401
post("demo/sessions/")
print(get("documents/catalog/"))
doc = post("documents/samples/saas/")
base = "documents/" + doc["id"] + "/"
print(get(base + "status/"))
hit = post(base + "search/", q="quarterly subscription invoice 45 days", k=1)["results"][0]
a = hit["text"].index("45 days")
print(get(base + f"clauses/{hit['position']}/source/?start={a}&end={a+7}"))
PY
```

## Private files

Use the operator command only on a trusted local or self-hosted machine. There is no HTTP upload endpoint. The operator has privileged local database access. Keep private files **outside the repository and image build context**. Mount one file read-only, preserving its extension.

```sh
docker compose run --rm migrate python manage.py import_contract documents/samples/nda.txt --query "signed consent"
# Replace the absolute path below with your local file.
docker compose run --rm -v /absolute/path/agreement.pdf:/input.pdf:ro migrate python manage.py import_contract /input.pdf
```

A new private workspace is created unless you supply `--workspace UUID` from a previous import. Reuse it to deduplicate or query a previous build. The command rejects guest workspaces. Add `--retry` to retry a failed build. Search prints quotations to your terminal. Private workspaces persist in the local database volume. There is no private file deletion UI or automatic private retention period. Guest expiry and cleanup are separate.

Validation checks the extension, magic bytes, declared MIME when provided, UTF-8 decoding and format structure. A local file has no client-declared MIME. Limits are 5 MiB per file, 100 PDF pages, 25 MiB expanded DOCX, 1,000 archive members, 300,000 extracted characters, 5,000 nonempty source blocks and 1,000 segments. Rejected envelopes do not create document rows. Processing records transition from processing to ready or failed. The guest request is synchronous, so clients typically observe only the final state. A process killed mid-import can leave a private build in processing. There is no worker or lease recovery yet.

## Evidence contract

The document version is SHA-256 of the original bytes. Keep both document ID and parser revision with each reference. The immutable reference text is the decoded TXT without BOM, the text returned by pypdf joined by form feeds, or Word body paragraphs and table rows joined by newlines. The input binary stays with the operator. Preserve the original file if you need to reparse it.

Positions and paragraph references are one-based. Paragraph references identify nonempty extracted blocks, including individual PDF lines. Pages are one-based for PDFs and null otherwise. Offsets are zero-based, end-exclusive Unicode code points. Browser clients must convert to UTF-16 indices or slice an array of code points before rendering.

The source endpoint accepts offsets **relative to normalized clause text** and returns **absolute raw document offsets**. Whitespace runs collapse to one space. During lookup the server walks the raw clause again and maps each normalized position to its raw character or complete whitespace run. It never searches globally for a matching string. Use the returned spans to highlight multiple blocks and the outer interval to reproduce the entire quote, including separators.

The segmenter uses numbered lines, nested labels, Word heading styles, paragraph boundaries and punctuation. A standalone parent heading provides context for child embeddings. Long segments prefer paragraph, sentence and word boundaries before a hard cut at 1,400 characters. Split pieces retain their number and heading. This heuristic can misread irregular numbering or complex layout. Word auto-numbering, headers, text boxes, PDF coordinates, OCR and reliable multi-column layout recovery are outside the current parser. Blank or image-only PDF pages fail explicitly. Files are bounded but parsing is not sandboxed for hostile uploads.

## Retrieval and isolation

Every build is unique by workspace, checksum, parser, model and dimensions. A database constraint protects concurrent duplicate creation. One transaction stores all clause vectors and marks the document ready. Exact cosine distance is calculated in PostgreSQL with document, workspace and embedding configuration filters. There is no approximate index. Clause access also requires a visible parent document through forced row-level security.

The offline mock hashes case-folded word counts into 768 dimensions by default. Word overlap and hash collisions can produce misleading scores. A score of zero means no matching features. Set EMBEDDING_DIMENSIONS between 128 and 3072 for operator runs. The unbounded vector column supports multiple dimensions in separate builds. Changing dimensions or models requires reimport.

The optional live adapter uses google-genai and gemini-embedding-2 by default. Only an operator explicitly providing EMBEDDING_MODE=gemini, GEMINI_API_KEY and --allow-external can activate it through the CLI. Pass variables by name with Compose run -e. GEMINI_EMBEDDING_MODEL can select another compatible model. Confirm model availability, data permissions and pricing first. Each new clause and query can incur a separate request. Text leaves the machine. No live call is required for tests. The SDK test substitutes a fake response. No live quality measurements are claimed.

## Compatibility check

Run these optional checks after building the API image. Use Compose 2.24.4 or newer for the override. The separate project uses a temporary in-memory database and no host database port.

```sh
docker compose -p verdict-vector082 -f compose.yaml -f compose.compat.yaml up -d --wait db
docker compose -p verdict-vector082 -f compose.yaml -f compose.compat.yaml run --rm migrate
docker compose -p verdict-vector082 -f compose.yaml -f compose.compat.yaml run --rm migrate pytest -q
docker compose -p verdict-vector082 -f compose.yaml -f compose.compat.yaml down
```
