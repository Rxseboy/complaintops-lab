# ComplaintOps Lab — Deployment and Operations Plan

| Field | Value |
|---|---|
| Status | Specification phase; commands/flags marked **planned** are implemented at build |
| Version | 1.0 |
| Date | 2026-12-30 |
| Companion docs | [`architecture.md`](architecture.md), [`evaluation-plan.md`](evaluation-plan.md), [`acceptance.md`](acceptance.md) |

## 1. Environment and Toolchain

| Layer | Choice | Pin policy |
|---|---|---|
| Python | **3.11** (`.python-version` = `3.11`) | Managed with **uv**; `pyproject.toml` + committed `uv.lock`; CI uses `uv sync --frozen` |
| Node / frontend | **Node 26** (`.nvmrc` = `26`; verified Node 26.9.0 / npm 12.2.1; D-004) | npm with committed `package-lock.json`; Vite + TypeScript + React; `npm ci` in CI/Docker |
| Containers | Docker + Compose | Base images pinned by tag/digest at build; CPU-only; no GPU |
| Models | Hugging Face snapshots pinned by revision | Recorded in `data/manifests/models.json` + license ledger; baked at build; **no runtime downloads** |
| Data | Pinned CFPB `[S7]` snapshot | Verified size + SHA-256 in `data/manifests/novdec2025.json`; raw data cached outside repo |

**Lockfile policy:** both lockfiles committed; no unbounded version ranges; dependency licenses recorded in `NOTICE.md` ledger; any new package/model must pass license audit before addition. `.env.example` contains non-secret configuration only; no API keys are required anywhere.

## 2. Deployment Topology

```mermaid
flowchart LR
    subgraph DEV["Build / CI (network allowed only at fetch/build)"]
        B1["uv sync + tests + lint/typecheck"]
        B2["W1 fetch/audit (allowlisted CFPB)"]
        B3["W2/W3 train + evaluate + Qwen extraction"]
        B4["W4 export redacted demo JSON + Vite build"]
        B5["Docker build: api image (baked models/artifacts), web image"]
        B1 --> B2 --> B3 --> B4 --> B5
    end

    subgraph PAGES["GitHub Pages (public static tier, no backend)"]
        P1["Indexed static SPA<br/>80-120 precomputed redacted cases<br/>&lt;20 MB gzipped"]
        P2["No network requests<br/>No API keys / no inference at runtime"]
        P1 --- P2
    end

    subgraph LOCAL["Local CPU-only Docker Compose (offline runtime)"]
        W["web: nginx:alpine<br/>port 8080<br/>static SPA + /api proxy"]
        A["api: python:3.11-slim + FastAPI/Uvicorn<br/>port 8000<br/>baked models, read-only, non-root<br/>HF_HUB_OFFLINE=1<br/>TRANSFORMERS_OFFLINE=1<br/>TOKENIZERS_PARALLELISM=false"]
        M[("Read-only artifacts<br/>demo cases, metrics, audit,<br/>calibrated GBDT/logistic,<br/>MiniLM, DistilBERT/MiniLM+head,<br/>quantized Qwen GGUF")]
        W -->|"/api/* proxied to api:8000"| A
        A --> M
    end

    B4 --> P1
    B5 --> W
    B5 --> A
    USER1["Reviewer browser"] --> P1
    USER2["Local reviewer browser"] --> W
```

## 3. Static Tier — GitHub Pages Workbench

- **Source:** `web/` (Vite + TypeScript + React). Build output `web/dist/` deployed to GitHub Pages (Pages workflow or `gh-pages` branch; exact mechanism recorded in `docs/ship-report.md`).
- **Data:** committed precomputed, redacted JSON from `artifacts/demo/` (copied into the build): **80–120 fixed demo cases** stratified across product, company group, state, narrative availability, duplicate flag, risk band, and error cases; aggregate metrics, reliability/risk–coverage series, slice tables, audit counts, cards, limitations.
- **No backend, no network:** no external fonts, scripts, trackers, analytics, or API calls; all inference is precomputed and labeled "precomputed historical snapshot"; data-vintage banner and non-claim disclaimer persistent.
- **Size budget:** target **< 20 MB gzipped** for the entire built site + JSON/assets. CI/build script asserts budget; check recorded in build report.
- **Redaction:** narratives truncated/redacted (≤700 chars), no direct identifiers, no raw Complaint IDs (demo `case_id` only), no ZIP/state fine-grained identifiers beyond public state, no re-identification. Attribution and license page linked.
- **Optional stretch (not required, not baseline):** precomputed ONNX inference in browser only if it stays within the size budget and does not break offline/no-network; otherwise omitted and documented.
- **Accessibility:** semantic landmarks/headings, keyboard-navigable filters/list/detail, visible focus, text-labeled risk badges (not color-only), contrast AA target, mobile layout, reduced-motion support, no hover-only interaction.

## 4. Local Docker Tier — CPU-Only Offline Stack

### 4.1 Services

| Service | Build | Runtime | Port | Role |
|---|---|---|---|---|
| `web` | Multi-stage: `node:26-bookworm-slim` build → `nginx:1.29-alpine` | Nginx static SPA; serves built `web/dist`; proxies `/api/*` to `api:8000`; can serve demo without API | **8080** | UI |
| `api` | Multi-stage: builder downloads pinned model snapshots/artifacts → `python:3.11-slim` runtime | FastAPI + Uvicorn, CPU-only; loads calibrated models, MiniLM, DistilBERT (or MiniLM+head), quantized Qwen; offline flags | **8000** | Bounded inference API |
| `builder` (optional profile) | Python build image | Fetch (allowlist), audit, train, evaluate, export; **never runs at demo runtime**; writes artifacts via volume | none (not exposed) | Reproducibility |

### 4.2 Runtime hardening

- **Offline flags:** `HF_HUB_OFFLINE=1`, `TRANSFORMERS_OFFLINE=1`, `TOKENIZERS_PARALLELISM=false`; `HF_HOME` and cache paths point to baked/read-only locations; no runtime downloads; runtime tested with network disabled.
- **Non-root:** api runs as unprivileged user (e.g., UID 10001 `app`); web Nginx runs unprivileged/non-root configuration; no privileged ports in container beyond binding as configured.
- **Read-only:** model/artifact/data directories mounted `:ro`; container root filesystem read-only where practical (tmpfs for `/tmp`); no writes to model cache.
- **Resources:** CPU-only (no GPU reservation); api memory limit target 6 GB (16 GB host recommended for build; 8 GB minimum); web 128–256 MB; API image target **< 6 GB** with quantized LLM (actual measured and recorded); build disk budget 8–12 GB free.
- **Healthchecks:** api `GET /health` every 15 s (timeout 5 s, retries 5, start period 30–60 s for model load); web `GET /` every 15 s; Compose `depends_on: api: condition: service_healthy`.
- **Ports:** host `8080:80` (web), `8000:8000` (api); internal API not required to be exposed publicly but mapped for local verification.
- **Secrets:** none; `.env.example` only; no build args carrying secrets; no API keys.
- **Volumes:** optional read-only mount of `artifacts/`/model snapshot dir for local iteration; no writable volumes for user narratives.

### 4.3 Planned Compose shape

```yaml
services:
  api:
    build: { context: ., dockerfile: docker/Dockerfile.api }
    ports: ["8000:8000"]
    environment:
      HF_HUB_OFFLINE: "1"
      TRANSFORMERS_OFFLINE: "1"
      TOKENIZERS_PARALLELISM: "false"
      COMPLAINTOPS_OFFLINE: "1"
    read_only: true
    tmpfs: ["/tmp"]
    security_opt: ["no-new-privileges:true"]
    healthcheck: { test: ["CMD", "curl", "-fsS", "http://localhost:8000/health"], interval: 15s, timeout: 5s, retries: 5, start_period: 60s }
    mem_limit: 6g
  web:
    build: { context: ., dockerfile: docker/Dockerfile.web }
    ports: ["8080:80"]
    depends_on:
      api: { condition: service_healthy }
    healthcheck: { test: ["CMD", "wget", "-qO-", "http://localhost/"], interval: 15s, timeout: 5s, retries: 5 }
  builder:
    profiles: ["builder"]
    build: { context: ., dockerfile: docker/Dockerfile.api, target: builder }
    volumes: ["./artifacts:/artifacts", "./data/manifests:/data/manifests"]
```

(Exact image tags/digests, UIDs, healthcheck binaries, and memory values finalized at build and recorded in `docs/build-report.md`.)

## 5. API Contract (Docker `api`, base path `/`; web proxies `/api`)

**Global rules**

- Content type `application/json`; UTF-8; request body limit **64 KB** (narrative field ≤ **8,000 characters**).
- Strict Pydantic models; **unknown fields rejected** (422 `validation_error`); post-outcome fields (`Company response to consumer`, `Timely response?`, `Date sent to company`, `Company public response`, `Complaint ID`) explicitly forbidden (422 `forbidden_field`).
- No arbitrary URL/file fetch; no dataset-wide search; no shell/eval/exec; no pickle/torch.load of untrusted files; models loaded from baked safetensors/GGUF/JSON paths only; no `trust_remote_code`.
- No persistence of submitted narratives; **no raw narrative logs** (logs: request id, length, truncated hash, status, latency only).
- CORS allowed origin: `http://localhost:8080` only (configurable via `COMPLAINTOPS_CORS_ORIGINS`, default local); no wildcard.
- Error envelope: `{"error": {"code": "...", "message": "...", "request_id": "..."}}`, no stack traces or internals.
- Status codes: 400 malformed JSON; 404 unknown case/route; 413 body too large; 422 validation/token/limit errors; 429 rate/concurrency saturated; 500/503 internal/timeout (503 includes `Retry-After`).
- All responses involving predictions include model version, data vintage, and disclaimer. All list/case data come from the redacted precomputed demo index only.

### 5.1 `GET /health`

200 response:

```json
{
  "status": "ok",
  "offline": true,
  "version": "1.0.0",
  "data_vintage": "CFPB FOIA Nov-Dec 2025; received 2025-11-01..2025-12-31",
  "models": {
    "risk": {"id": "...", "revision": "...", "format": "json|safetensors"},
    "embedding": {"id": "sentence-transformers/all-MiniLM-L6-v2", "revision": "..."},
    "transformer": {"id": "distilbert/distilbert-base-uncased", "revision": "...", "mode": "distilbert|minilm_head_fallback"},
    "extractor": {"id": "Qwen/Qwen2.5-1.5B-Instruct", "revision": "...", "format": "gguf|safetensors"}
  },
  "artifact_sha256": {"risk_model": "...", "demo_cases": "...", "metrics": "...", "models_manifest": "..."},
  "demo_case_count": 100
}
```

Returns 503 with `status: "degraded"` if required artifact fails integrity check. No secret/path disclosure.

### 5.2 `GET /model-info`

200 response: `{model_card: {...}, data_card_summary: {...}, licenses: [...], training_split_summary: {...}, evaluation_summary: {...}, limitations: [...], non_claims: [...], feature_exclusions: [...], data_vintage: "..."}`. Content mirrors [`model-card.md`](model-card.md) and [`data-card.md`](data-card.md); metrics summary is read from saved artifacts (no live recomputation).

### 5.3 `GET /complaints`

Query parameters (all optional): `limit` (int 1–50, default 20), `offset` (int ≥0, default 0), `product` (string exact match), `company_group` (`top3_bureaus|other_top10|other`), `state` (2-letter code), `duplicate` (`exact|near|none|any`), `risk_band` (`low|medium|high`), `narrative_available` (bool), `split` (fixed to primary test/demo; optional echo).

200 response:

```json
{
  "total": 100,
  "limit": 20,
  "offset": 0,
  "data_vintage": "...",
  "disclaimer": "Precomputed historical snapshot sample; assistive only; not legal or merit judgment.",
  "items": [
    {
      "case_id": "demo-001",
      "month": "2025-12",
      "product": "Credit reporting or other personal consumer reports",
      "company_group": "top3_bureaus",
      "state": "TX",
      "narrative_available": true,
      "duplicate_flag": "exact|near|none",
      "risk_band": "high",
      "relief_probability": 0.78,
      "inclusion_reason": "high-risk test case"
    }
  ]
}
```

400/422 on invalid params. Pagination bounded (offset+limit ≤ demo count).

### 5.4 `GET /complaint/{id}`

`id` must match demo case id pattern (e.g., `demo-001`); unknown id → 404 `case_not_found`. Response: full redacted case — metadata, model outputs (probability, risk band, calibration bin, confidence/abstention), duplicate/cluster info, slice labels, redacted narrative excerpt (≤700 chars), LLM evidence fields with spans and schema/grounding badges, inclusion reason, disclaimer. No raw identifiers, no decision output.

### 5.5 `POST /score`

Request (intake fields only; `product`, `issue`, `submitted_via` required; narrative optional; reject post-outcome fields):

```json
{
  "date_received": "2025-12-05",
  "product": "Credit reporting or other personal consumer reports",
  "sub_product": null,
  "issue": "Incorrect information on your report",
  "sub_issue": null,
  "company": "Example Company",
  "state": "TX",
  "zip_code": null,
  "tags": ["Servicemember"],
  "submitted_via": "Web",
  "narrative": "consumer narrative text, <= 8000 chars, optional"
}
```

- `narrative` ≤ 8,000 chars; `zip_code` accepted as ZIP5/ZIP3 only and never stored/echoed; company used only by company-aware model (both variants precomputed at build; response states which).
- If narrative provided, embeddings computed on CPU; total budget p95 ≤ **2 s** on 4 CPU cores.

200 response:

```json
{
  "request_id": "req-...",
  "model_version": "...",
  "data_vintage": "...",
  "relief_probability": 0.42,
  "risk_band": "medium",
  "calibration_bin": {"index": 4, "lower": 0.4, "upper": 0.5, "empirical_rate": 0.43},
  "confidence": "normal|low|abstain",
  "abstain_reasons": [],
  "threshold": 0.47,
  "model_variants": {"company_aware": true, "narrative_used": true},
  "disclaimer": "Assistive historical association, not a legal or merit judgment."
}
```

Errors: 422 validation (narrative too long, unknown/forbidden field, invalid date), 400 malformed JSON, 429 concurrency limit, 503 timeout/model unavailable. No narrative echoed or logged.

### 5.6 `POST /similar`

Request (exactly one of `narrative` or `case_id`; `k` 1–10 default 5):

```json
{"narrative": "... <= 8000 chars", "k": 5}
```
or
```json
{"case_id": "demo-012", "k": 5}
```

200 response:

```json
{
  "query": {"type": "narrative|case_id", "exact_hash_known": true},
  "k": 5,
  "model_version": "...",
  "results": [
    {
      "case_id": "demo-003",
      "cosine": 0.91,
      "cluster_id": "cluster-0042",
      "exact_hash_match": true,
      "product": "...",
      "risk_band": "high",
      "narrative_excerpt": "redacted excerpt <= 300 chars"
    }
  ],
  "note": "Nearest redacted demo cases only; advisory duplicate/template signal; no auto-rejection."
}
```

Search corpus is limited to the redacted demo cases (+ precomputed cluster representatives), never the full raw dataset. Unknown `case_id` → 404; invalid `k` → 422.

### 5.7 `POST /extract`

Request: `{"narrative": "..."}` — required; ≤ 8,000 chars and **≤ 1,500 tokens** under the pinned tokenizer; exceeding tokens → 422 `token_limit_exceeded`. Single-flight concurrency (1; small bounded queue, additional requests 429/503 with `Retry-After`); internal timeout 45 s; target p95 ≤ **30 s** for ≤1,500 tokens on 4 CPU cores.

200 response:

```json
{
  "request_id": "req-...",
  "model": {"id": "Qwen/Qwen2.5-1.5B-Instruct", "revision": "...", "quantization": "..."},
  "schema_valid": true,
  "grounding": {"fields_total": 6, "grounded": 6, "ungrounded": 0, "span_grounding_rate": 1.0},
  "extraction": {
    "alleged_issue_summary": "neutral short phrase",
    "alleged_issue_category": "credit_reporting|debt_collection|credit_card|checking_savings|money_transfer|other",
    "dates": [{"value": "2025-10-01", "span_text": "exact substring"}],
    "amounts": [{"value": 123.45, "currency": "USD", "span_text": "exact substring"}],
    "companies_mentioned": [{"value": "Example", "span_text": "exact substring"}],
    "relief_requested": [{"value": "correction", "span_text": "exact substring"}],
    "chronology": [{"value": "neutral event phrase", "span_text": "exact substring"}]
  },
  "evidence_spans": ["exact substring", "..."],
  "unsupported_fields": [],
  "latency_ms": 12345,
  "experimental": true,
  "disclaimer": "Model-extracted evidence for human review only; not a legal or merit judgment."
}
```

**Current CPU Docker status (D-006):** `/extract` is **experimental/unreliable for real-model requests in the current CPU Docker environment** — valid requests can exceed the 45 s internal cap and return structured 503 `extract_timeout`, or a late 200 response (measured p95 178.39 s; 1/3 call 503 after 192.10 s, 2/3 returned 200 schema-valid metadata at 55.01 s and 32.50 s with grounding 0.6; all > frozen 30 s target; G8 remains PARTIAL, never PASS). Endpoint/contract and timeout behavior remain implemented and tested; no fake data is returned.

Every non-empty field value must carry a `span_text` that is an exact substring of the input (whitespace-normalized only); ungrounded fields are moved to `unsupported_fields` / removed and counted. Schema-invalid generations are repaired once or returned as 422/503? Per contract: pipeline validates; unrepairable invalid output returns 200 with `schema_valid: false` and empty extraction plus counts for demo? Better API should return an error? The research says record schema-invalid counts; `/extract` returns metadata. I'll define: invalid JSON/schema after one bounded repair attempt → 200 with `schema_valid:false`, `extraction: null`, `error_code: "schema_invalid"` (evaluation records it; API clients get structured failure) — or 422? Since it's a model failure, 200 with `schema_valid:false` is auditable; include. Good.

Errors: 400 malformed JSON, 413 body too large, 422 validation/token limit, 429 busy/rate limit, 503 timeout/LM unavailable. No raw narrative in errors/logs.

### 5.8 `GET /metrics`

200: saved evaluation summaries read from artifacts: metrics tables (baseline/ML/AI with CIs), calibration and risk–coverage series, slice tables, ablation table, gold-set results, gate statuses with `OPEN|PASS|FAIL|PARTIAL` and measured values, n/caveats. No live computation.

### 5.9 `GET /audit`

200: data manifest (URL, bytes, SHA-256, rows, fields, fetch timestamp), verified counts, split manifest summary (raw buckets, measured split counts, zero-overlap checks), license/attribution summary, middleware/limit config summary, last smoke/test summary record, data-vintage and PII policy notes.

## 6. Performance, Timeouts, and Limits

| Endpoint | Timeout (server) | Concurrency | Body/field caps | Target |
|---|---|---|---|---|
| `GET /health`, `/model-info`, `/metrics`, `/audit` | 5 s | normal | — | fast, cached |
| `GET /complaints`, `/complaint/{id}` | 5 s | normal | limit ≤50 | trivial |
| `POST /score` | 10 s | 4 | body ≤64 KB; narrative ≤8,000 chars | p95 ≤ **2 s** on 4 CPU cores |
| `POST /similar` | 10 s | 2 | narrative ≤8,000 chars; k ≤10 | advisory target recorded |
| `POST /extract` | 45 s | 1 (queue ≤2) | narrative ≤8,000 chars and ≤1,500 tokens | p95 ≤ **30 s** on 4 CPU cores |

Rate limits for the single-user local service (defaults, configurable via non-secret env): `/score` 60 req/min, `/similar` 30 req/min, `/extract` 5 req/min; excess → 429 with `Retry-After`. Latency measured on recorded CPU class (4 cores) in `docs/build-report.md`; if p95 targets fail, results are reported as a G8 failure/limit, not hidden.

## 7. Observability and Operations

- Structured JSON logs to stdout: timestamp, request_id, route, status, latency_ms, input_length, input_sha256_prefix (truncated), model_version; **never raw narrative/JSON bodies**. No external telemetry.
- `/health` exposes offline flag, model ids/revisions, artifact SHA-256, data vintage; used by Compose healthcheck and smoke tests.
- Build/report artifacts: pipeline timings, peak memory (RSS), Docker image sizes, static bundle gzipped size, embed/latency measurements recorded in `docs/build-report.md`.
- Rollback: release images/static builds by git tag (`v1.0.0`); GitHub Pages deploy from tagged commit; data/model snapshots pinned in manifest, so rollback = redeploy previous tag with its baked artifacts; no database state to migrate.
- Monitoring scope: local workbench only; no production SLO claims; no live complaint data ingestion.

## 8. Tests, CI, Offline, and Playwright Smoke (Planned Commands)

**Local/CI commands (implemented at build):**

```bash
# Python
uv sync --frozen
uv run ruff check .
uv run ruff format --check .
uv run mypy src scripts
uv run pytest -q

# Web
cd web && npm ci && npm run lint && npm run typecheck && npm run build
npm run test:bundle-size        # asserts < 20 MB gzipped
npx playwright test             # static build smoke

# Docker
docker compose up -d --build
docker compose ps
curl -fsS http://localhost:8000/health
curl -fsS http://localhost:8000/model-info
curl -fsS http://localhost:8000/audit
curl -fsS http://localhost:8000/metrics
docker compose down
```

**Test coverage required**

- Unit: schema parse/validation, normalization/hash, split grouping + zero-leakage assertions, exact/normalized duplicate counts, redaction/PII regex, metrics (PR-AUC/ROC-AUC/top-k/ECE/Brier/slope/intercept/selective error), calibration fit on validation only, bootstrap CI + Holm, span verification (accept exact, reject fuzzy/ungrounded), report invariants.
- Contract/API: `/health`, `/model-info`, `/complaints` filters/pagination, `/complaint/{id}` 200/404, `/score` valid + unknown field 422 + post-outcome field 422 + narrative >8,000 chars 422, `/similar` k bounds + unknown id, `/extract` token cap + schema/grounding flags, error envelope no stack traces, CORS origin restriction, body limit 413, no narrative in logs.
- Security: secret scan (gitleaks/trufflehog or equivalent), dependency audit, non-root Docker user check, read-only mount check, no network in runtime smoke.
- Data/analysis: snapshot manifest hash/size test (using cached fixture metadata; full fetch only in build profile), audit count assertions on full snapshot in build report, fixture-based unit tests in CI.
- Static UI: Playwright smoke on built static site — load, no console errors, no external network requests, navigation across six views, filters/sort, evidence card spans, duplicate inspector, calibration view, error gallery, model card, keyboard focus, no horizontal overflow at mobile width.
- Docker UI: Playwright smoke against `http://localhost:8080` with API healthy; check `/score` and `/extract` through UI or API smoke script within caps; offline test by running with network disabled and confirming demo/API still work (LLM baked).
- CI workflow (`.github/workflows/ci.yml`, planned): jobs `python` (lint/format/typecheck/pytest on fixture), `web` (npm ci, lint, typecheck, build, bundle-size, Playwright static), `docker` (compose build + health smoke + offline check where runner supports), `audit` (secret/license scan). CI result status recorded in `docs/build-report.md` and `docs/ship-report.md`.

**Offline verification method:** run runtime containers with no outbound network (e.g., `docker run --network none` for api smoke, or Compose internal network + host curl only) and assert `/health`, `/model-info`, `/audit` pass and `/score`/`/extract` work; confirm environment flags set and no download attempts in logs. Exact command/output recorded in build/QA reports.

## 9. Environment Variables (`.env.example`, no secrets)

- `COMPLAINTOPS_DATA_DIR` — external raw-data cache (build/fetch only)
- `COMPLAINTOPS_ARTIFACT_DIR` — artifact cache/output directory
- `COMPLAINTOPS_SEED` — default `20251231`
- `COMPLAINTOPS_LOG_LEVEL` — `INFO`
- `COMPLAINTOPS_API_PORT` — `8000`, `COMPLAINTOPS_WEB_PORT` — `8080`
- `COMPLAINTOPS_CORS_ORIGINS` — `http://localhost:8080`
- `COMPLAINTOPS_OFFLINE` — `1`
- `HF_HUB_OFFLINE=1`, `TRANSFORMERS_OFFLINE=1`, `TOKENIZERS_PARALLELISM=false`
- `COMPLAINTOPS_MAX_NARRATIVE_CHARS=8000`, `COMPLAINTOPS_MAX_EXTRACT_TOKENS=1500`
- No API keys/passwords/tokens; placeholder values only.

## 10. Failure Modes and Operational Limits

- Snapshot hash/size mismatch at fetch: fail closed; fallback only per data card; never silently continue.
- Model file missing/corrupt at startup: `/health` 503 degraded; Compose fails health; no download attempt.
- `/extract` timeout or schema failure: structured error/failure metadata; no retry loop beyond one bounded repair; no raw logs.
- Static Pages demo: precomputed; works even if Docker/API absent; label "precomputed historical snapshot".
- Resource pressure: `/extract` single-flight queue; reject with 429/503 rather than OOM; api memory limit 6 GB; record actual RSS.
- Full raw data is never required at demo runtime (only curated artifacts/models); `builder` profile requires cached snapshot + network at build/fetch only.
