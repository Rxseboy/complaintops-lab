# ComplaintOps Lab — Architecture

| Field | Value |
|---|---|
| Status | Specification phase (build-ready); components below are planned unless marked verified |
| Version | 1.0 |
| Date | 2026-12-30 |
| Companion docs | [`prd.md`](prd.md), [`data-card.md`](data-card.md), [`evaluation-plan.md`](evaluation-plan.md), [`deployment-plan.md`](deployment-plan.md) |

## 1. Design Goals and Principles

1. **Offline historical benchmark first.** The pinned CFPB FOIA snapshot `[S7]` is the only primary data source; every downstream artifact traces to its size, SHA-256, and manifest.
2. **Leakage-safe by construction.** Chronological duplicate-group-disjoint splits, intake-only features, train-fold-only encodings, validation-only calibration/thresholds, test-once evaluation.
3. **Skew and noise are first-class.** Narrative selection bias (13.34% overall, 10.66%–56.53% by product; money transfer 55.13%, prepaid card 56.00%), company concentration (top three = 86.4%), and 43.2% exact duplicate excess are modeled, sliced, and surfaced — not averaged away.
4. **AI must be evaluated and grounded.** Embeddings, transformer, and LLM components each have a measured job with ablations, a gold set, and exact-span verification; none is decorative and none is allowed to output legal/merit decisions.
5. **Two delivery tiers from one evaluation pack.** A static, precomputed, redacted browser workbench for GitHub Pages; a CPU-only, offline Docker stack for bounded scoring/similarity/extraction.
6. **Honest failure.** Gates G1–G9 start OPEN; failures and negative ablations are recorded, not hidden. No raw data, no raw narrative logs, no secrets.

## 2. System Architecture

```mermaid
flowchart TB
    subgraph FETCH["W1 Offline Build / Fetch Layer (build-only, allowlisted)"]
        F1["scripts/fetch_assets.py<br/>allowlist + size + SHA-256"]
        F2["scripts/audit_dataset.py<br/>schema, exact counts, selection bias,<br/>duplicates, PII/redaction, split manifest"]
        F1 --> F2
    end

    subgraph SOURCES["Verified public sources"]
        S7["CFPB FOIA Nov-Dec 2025 ZIP [S7]<br/>63,867,562 bytes<br/>SHA-256 44fd05c0...49e7<br/>1,009,132 rows, 16 fields"]
        S3["CFPB live bulk CSV [S3]<br/>optional structured-only track"]
        S8["Aug 2026 ZIP [S8]<br/>archive-thinning evidence only"]
        S9["Jan-Feb 2026 ZIP [S9]<br/>fallback after re-audit"]
    end
    S7 --> F1
    S3 -. optional .-> F1
    S8 -. evidence only .-> F2
    S9 -. fallback .-> F1

    F2 --> CACHE[("Cache outside repo<br/>COMPLAINTOPS_DATA_DIR")]
    F2 --> MAN["data/manifests/<br/>snapshot.json, split_manifest, audit"]
    F2 --> FIX["data/fixtures/<br/>200-500 redacted rows"]

    subgraph ML["W2 ML Layer"]
        BASE["Baselines<br/>prevalence, empirical rule, exact-hash"]
        FEAT["Feature builder<br/>intake fields only"]
        STRUCT["Structured models<br/>logistic regression, GBDT<br/>(company-aware / agnostic)"]
        TEXT["Narrative models<br/>TF-IDF + logistic"]
        CAL["Validation-only calibration<br/>Platt / isotonic / temperature<br/>thresholds + risk bands"]
        BASE --> FEAT --> STRUCT --> CAL
        FEAT --> TEXT --> CAL
    end

    subgraph AI["W3 AI Layer"]
        EMB["MiniLM embeddings<br/>all-MiniLM-L6-v2"]
        NEAR["Near-duplicate / template<br/>exact hash + cosine clusters"]
        TRANS["DistilBERT fine-tune<br/>or MiniLM + head fallback"]
        LLM["Local Qwen2.5-1.5B-Instruct<br/>quantized JSON extraction<br/>+ exact span verification"]
        GOLD["150-200 narrative gold set<br/>+ regex baseline"]
        EMB --> NEAR
        EMB --> TRANS
        LLM --> GOLD
    end

    MAN --> FEAT
    MAN --> EMB
    MAN --> LLM
    MAN --> GOLD

    subgraph EVAL["Evaluation Layer"]
        EV["scripts/evaluate.py<br/>PR-AUC/ROC-AUC, recall@top10%, ECE/Brier,<br/>risk-coverage, slices, bootstrap CIs, Holm,<br/>ablations, gate report"]
    end
    CAL --> EV
    NEAR --> EV
    TRANS --> EV
    GOLD --> EV
    STRUCT --> EV
    TEXT --> EV

    EV --> ART["artifacts/<br/>metrics/*.json, slices/*.csv,<br/>curves/*.json, gates.json, demo/*.json"]
    ART --> STATIC["W4 Static GitHub Pages workbench<br/>Vite + TS/React, precomputed JSON<br/>no backend, no network, &lt;20 MB gz"]
    ART --> API["W5 Docker CPU API<br/>FastAPI + Uvicorn, port 8000<br/>baked offline models/artifacts"]
    ART --> WEB["W5 Nginx static UI<br/>port 8080"]
    API --> WEB
    STATIC --> PAGES["GitHub Pages"]
```

### 2.1 Architectural decisions

| Decision | Choice | Rationale |
|---|---|---|
| Snapshot policy | Pin historical FOIA archive `[S7]`; live CSV optional and separate | Live DB narratives removed Sep 2026; reproducibility needs fixed bytes/hash. |
| Narrative scope | Narrative model evaluated on narrative-bearing cohort (134,641; primary binary 133,948); structured track on 1,006,550 binary-labeled rows | Narrative availability is 13.34% and product-dependent; avoids misleading generalization. |
| Target | `relief` binary vs explanation; untimely/in-progress excluded and reported separately | 36.46% positive all-complaint, 33.67% narrative; operationally meaningful; rare classes not hidden. |
| Leakage control | Chronological split by earliest group date with narrative-hash groups; test once | 43.2% exact duplicate excess would leak across random splits. |
| Feature boundary | Intake fields only; exclude post-outcome fields | Prevents trivial leakage from response/timeliness/public-response/date-sent/ID. |
| Company feature | Two modes (company-aware, company-agnostic), report both + slices; no public ranking | Company policy affects responses; leave-company-out shows transfer limits. |
| AI integration | MiniLM + DistilBERT/MiniLM+head + Qwen extraction, each in ablations | Avoid cosmetic AI; each component measured. |
| LLM constraint | Fixed JSON schema + exact span verification + gold set; no free-form decisions | Regulated context needs auditability; no hallucinated evidence. |
| Static demo | Precomputed redacted JSON; no backend, no external requests | GitHub Pages; deterministic; works offline; no data leakage. |
| Docker runtime | Baked pinned model snapshots, CPU-only, offline env flags, non-root, read-only mounts | Reproducible local deployment; no paid APIs/credentials. |
| Persistence | None; no user narrative stored; optional demo case index only | Reduces privacy/scope; no external data egress. |
| Frontend location | `web/` (Vite + TS + React); Python package in `src/complaintops/` | Clear separation; lockfiles per ecosystem. |

### 2.2 Differentiation from excluded projects

ComplaintOps Lab is **not** `queryscope-lab` (e-commerce search relevance/ESCI), `freshshelf-lab` (fresh-food demand forecasting), `protein-effect-lab` (health/bio), or `prompt-firewall-lab` (prompt-injection/LLM security). It has no query-document ranking, no forecasting target, no bio data, and no adversarial/safety-classifier task. Its LLM performs schema-constrained evidence extraction on consumer-finance complaints with exact narrative spans; evaluation centers on calibrated relief-risk, duplicate/template detection, selection bias, and grounded extraction.

## 3. Repository Layout and Modules

```text
complaintops-lab/
├── README.md
├── LICENSE                     # MIT
├── NOTICE.md                   # CFPB data + model attribution / license ledger
├── .env.example                # no secrets; non-secret runtime config only
├── .python-version             # 3.11
├── .nvmrc                      # 26
├── .gitignore
├── pyproject.toml              # build phase: package + deps + lint/type/test config
├── uv.lock                     # build phase
├── config/
│   └── default.yaml            # paths, seeds, split dates, timeboxes, gate thresholds (OPEN)
├── docs/
│   ├── prd.md
│   ├── architecture.md
│   ├── data-card.md
│   ├── evaluation-plan.md
│   ├── deployment-plan.md
│   ├── acceptance.md
│   ├── program-plan.md
│   ├── model-card.md
│   ├── responsible-use.md
│   ├── build-report.md         # build phase
│   ├── ship-report.md          # ship phase
│   └── qa-report.md            # independent QA phase
├── scripts/
│   ├── fetch_assets.py         # allowlist fetch + byte/SHA-256 verify + manifest
│   ├── audit_dataset.py        # schema + exact counts + PII/duplicates + split manifest
│   ├── build_features.py       # intake-only features; train-only encodings
│   ├── duplicate_clusters.py   # exact-hash + MiniLM near-duplicate clustering
│   ├── train_baselines.py      # prevalence, empirical rule, exact-hash lookup
│   ├── train_risk.py           # logistic, TF-IDF+logistic, GBDT, calibration, thresholds
│   ├── build_embeddings.py     # MiniLM embeddings over all narratives (cached)
│   ├── train_transformer.py    # DistilBERT fine-tune or MiniLM+head fallback
│   ├── run_llm_extraction.py   # bounded local Qwen extraction + span verification
│   ├── evaluate.py             # metrics, slices, bootstrap, Holm, ablations, gate report
│   └── export_demo_data.py     # redacted precomputed static demo JSON
├── data/
│   ├── .gitignore              # raw/interim/cache/processed ignored
│   ├── manifests/              # committed small JSON manifests (no raw text)
│   └── fixtures/               # 200-500-row redacted fixture (unit/smoke only)
├── src/
│   └── complaintops/           # shared Python package: schemas, metrics,
│                               # redaction, hashing/normalization, splits,
│                               # span verification, calibration, bootstrap
├── web/                        # Vite + TypeScript + React static workbench
│   ├── src/                    # views, components, filters, charts, data loaders
│   ├── public/                 # static demo JSON (build copy), attribution
│   ├── tests/                  # Playwright smoke specs
│   ├── package.json
│   └── package-lock.json
├── artifacts/                  # small curated JSON/CSV metrics, demo JSON, cards
│   ├── metrics/                # baseline/model/ai/calibration JSON
│   ├── slices/                 # per-slice CSV/JSON
│   ├── curves/                 # reliability/risk-coverage series
│   ├── demo/                   # 80-120 redacted case JSON + aggregate JSON
│   └── gates.json              # gate status + evidence pointers
├── docker/
│   ├── Dockerfile.api          # python:3.11-slim, multi-stage, non-root
│   ├── Dockerfile.web          # node build -> nginx:alpine
│   └── nginx.conf              # SPA + security headers + /api proxy
├── docker-compose.yml          # web (8080), api (8000), builder (profile)
├── tests/                      # Python unit/contract/integration tests
└── .github/workflows/ci.yml    # lint, typecheck, tests, static build, smoke checks
```

Large/raw data and model binaries are never committed. `artifacts/` holds only small curated JSON/CSV; its cache/model/large subfolders are gitignored. Demo narratives are truncated/redacted excerpts (≤700 chars) with attribution.

### 3.1 Package responsibilities (`src/complaintops/`)

| Module (planned) | Responsibility |
|---|---|
| `schemas.py` | Pydantic models for CFPB rows, intake requests, API responses, LLM extraction JSON, gate report entries; strict unknown-field rejection at API boundary. |
| `normalize.py` | Unicode NFKC, lowercase/whitespace normalization for hashing/span checks; narrative hash; ZIP masking helpers. |
| `splits.py` | Group assignment by earliest `Date received`; raw date buckets; leakage assertions (no group across splits; no post-outcome features). |
| `duplicates.py` | Exact/normalized duplicate counts, excess, top repeats, cluster union-find over cosine edges. |
| `redaction.py` | Conservative PII regex/scrub pass, `XXXX` detection, excerpt truncation, allowlist approval for demo/fixture text. |
| `metrics.py` | PR-AUC, ROC-AUC, precision/recall/lift@k, F1, ECE (equal-width/equal-mass), Brier/Brier skill, calibration slope/intercept, selective error/risk-coverage. |
| `calibration.py` | Validation-only Platt/isotonic/temperature calibrators; reliability bins; no test fitting API. |
| `bootstrap.py` | Group-level paired bootstrap (1,000 resamples, fixed seed), percentile CIs, Holm adjustment. |
| `spaneval.py` | Exact span verification (whitespace-normalized substring), field-level match normalization, schema validity, unsupported-field accounting. |
| `gates.py` | Gate definitions/status loader; compares measured artifacts to thresholds; emits PASS/FAIL/PARTIAL with evidence paths. |
| `api/` | FastAPI app, routers, dependency wiring, limits/timeouts, safe logging (build phase). |

## 4. DS Layer (W1)

### 4.1 Fetch, manifest, and snapshot verification

- Allowlist contains only the pinned CFPB URLs (`[S7]` primary; `[S9]` fallback; `[S8]` optional evidence-only; `[S3]` optional structured track) and pinned Hugging Face model revisions.
- `fetch_assets.py --profile novdec2025` downloads to `COMPLAINTOPS_DATA_DIR` (outside repo). It computes size and SHA-256; exits non-zero on any mismatch with `63,867,562` bytes / `44fd05c01c9e90ae1abd6e0659898ec7362e7a6a53740e6b18a8d0a0ff3749e7`.
- Manifest `data/manifests/novdec2025.json` records: URL, HTTP status/headers, byte size, SHA-256, uncompressed bytes (462,623,262 verified; re-measured), row/column count (1,009,132 × 16), fetch timestamp, tool versions, pipeline git commit.
- No silent substitution: a failed primary fetch either triggers explicit fallback `[S9]` with re-audit and a new manifest, or stops with a blocker.

### 4.2 Schema validation and exact audit

`audit_dataset.py` asserts every verified count against the pinned snapshot (full table in [`data-card.md`](data-card.md)): rows, month rows, narrative rows, distinct exact/normalized narratives, duplicate excess, strings with ≥2 occurrences, max repeat, `XXXX` count, length stats, products, companies, states, channels, tags, response mix, cohort counts. Any mismatch is a hard G1 failure.

### 4.3 Selection-bias, duplicate, PII/redaction analysis

- **Selection bias:** narrative coverage by product (10.66% credit reporting → 56.53% debt or credit management; money transfer 55.13%, prepaid card 56.00%), channel confinement (all narratives Web in this snapshot), month drift (Nov 15.73% vs Dec 11.03%), company concentration (top three bureaus 86.4%).
- **Duplicates:** exact hash (`sha256(text)`) counts; normalized hash (`NFKC + lowercase + whitespace collapse`) counts; duplicate excess = `narrative_rows − distinct_strings`; repeated-template table (redacted previews, aggregate dates/companies); 10,078 strings with ≥2 occurrences; max 3,452.
- **PII/redaction:** count `XXXX` markers (76,878; 57.1%); regex scan for emails, URLs, phone numbers, long digit strings, SSN-like, account-like patterns, ZIPs; report category counts and residual risk; produce scrub/truncate policy results for fixtures/demo. Raw narratives are never logged or committed.

### 4.4 Split algorithm (frozen)

1. Normalize narrative (NFKC → lowercase → collapse whitespace → strip) and compute `narrative_hash = sha256(normalized)` for non-empty narratives. Empty-narrative rows use `group_key = "id:" + Complaint ID` (never a feature).
2. For each group, `first_date = min(Date received)`.
3. Assign: `first_date` in 2025-11-01..2025-11-15 → **train**; 2025-11-16..2025-11-30 → **validation**; 2025-12-01..2025-12-31 → **test**. Every row in a group inherits the split. Non-narrative rows are chronological singletons.
4. Assert zero group overlap (`train ∩ val = train ∩ test = val ∩ test = ∅`), and record raw date-bucket counts as a cross-check (Nov 1–15 = 244,131; Nov 16–30 = 252,527; Dec 1–31 = 512,474). Final group-disjoint split counts are measured in W1 and written to `data/manifests/split_manifest.json`.
5. Secondary temporal-all evaluation: score all December rows (including groups whose first occurrence was earlier) to simulate an existing duplicate library; reported separately, never mixed with primary.

### 4.5 Redacted fixture

A deterministic 200–500-row fixture extracted from the public snapshot (stratified across products, narrative availability, duplicate flags) with narratives truncated/redacted, direct identifiers removed, Complaint IDs replaced/omitted, and CFPB attribution included. Used only for unit/contract tests and Docker smoke — never headline metrics. Committed under `data/fixtures/` (small, <1 MB target).

## 5. ML Layer (W2)

### 5.1 Features and exclusions

- **Allowed intake fields:** `Date received` (calendar features: day, weekday, month, day-of-month, days-to-month-end as applicable), `Product`, `Sub-product`, `Issue`, `Sub-issue`, `Company` (company-aware mode only), `State`, ZIP3/ZIP5 (sensitivity ablation; treated as categorical with missingness indicator), `Tags`, `Submitted via`, and narrative text/hash/duplicate/embedding features.
- **Excluded post-outcome fields:** `Company response to consumer` (label source), `Timely response?`, `Date sent to company`, `Company public response`, `Complaint ID` (no ID features or derived encodings).
- **Train-only encodings:** empirical-rule lookup rates, target encodings, vocabulary/vectorizers, frequency tables, and any historical rates are computed on training folds only; validation selects hyperparameters/calibration/threshold; test is scored once.
- **Variants:** company-aware (includes `Company` identity/frequency from train) vs company-agnostic (removes company identity; keeps only non-company intake fields). Both reported for structured and narrative tracks; per-company slices broken into top-3 bureaus, other top-10 companies (from verified top-company list), all others; no company ranking output.

### 5.2 Models

| Track | Model | Notes |
|---|---|---|
| Structured | Prevalence (majority) | Predicts train prevalence; lower bound. |
| Structured | Empirical rule | Smoothed train-only relief rate by `Product + Issue` (fallback backoff to `Product`, then train prevalence for sparse cells). |
| Structured | Logistic regression | One-hot/low-cardinality intake fields + missingness indicators; regularized; calibrated. |
| Structured | GBDT | LightGBM (MIT) or sklearn HistGradientBoosting; categorical/missing handling; class weighting/threshold tuning on validation. |
| Narrative | Exact-hash lookup | Train narrative hash → train relief rate; unknown hash falls back to prevalence/rule/structured model. |
| Narrative | TF-IDF + logistic | Word and char n-grams, min_df, regularization tuned on validation. |
| Narrative | TF-IDF cosine near-duplicate | Cosine threshold tuned on validation pairs; baseline for G5. |
| Narrative (AI) | MiniLM embeddings + head/logistic (or GBDT on embeddings) | `sentence-transformers/all-MiniLM-L6-v2`, frozen; CPU batch encode; cached. |
| Narrative (AI) | DistilBERT fine-tune | `distilbert/distilbert-base-uncased`, seq len 256; bounded CPU subset/epochs; fallback MiniLM+head if budget fails. |
| Narrative (AI) | Best model + LLM-extracted fields | Tests G4 structured-interaction path with bounded Qwen fields from gold/demo-adjacent slice or full-sample feasibility (exact scope recorded). |
| Combined | Structured + TF-IDF/SVD and structured + MiniLM embeddings | Fusion ablations for G4. |

### 5.3 Calibration, threshold, and triage

- Calibrate on validation only (Platt/sigmoid, isotonic, or temperature scaling as appropriate per model); compare uncalibrated vs calibrated on validation and report both test outcomes (the pre-registered primary calibrated model is fixed before test).
- Check ECE ≤0.05 or ≥30% relative ECE reduction vs uncalibrated, Brier skill >0, and ≥15% relative selective-error improvement at 80% coverage (G7).
- Choose triage threshold/risk bands on validation to target review capacity (primary report at top 10%; also 5%/20% curves); report recall/precision/lift/F1 at validation-selected threshold.
- Abstention/low-confidence flag for weak-calibration contexts (e.g., short narratives, rare product/company slots).

### 5.4 Statistics and slices

- 1,000 group-level paired bootstrap resamples (fixed seed), 95% percentile CIs; groups = narrative hash group for narrative comparisons, complaint row for structured comparisons.
- Holm correction across pre-registered primary comparisons (specified in [`evaluation-plan.md`](evaluation-plan.md)); unadjusted and adjusted p reported.
- Slice table: product group (credit reporting vs others; debt collection, credit card, checking/savings, money transfer where n≥30), company group (top 3 bureaus, other top-10, rest), state (top states vs others), channel, tag (Servicemember, Older American, none), narrative length bins (<200, 200–500, 500–1,000, >1,000 chars), redaction flag, exact/near duplicate flag, month (Nov/Dec), split. Report n and CI; suppress n<30 with note.

## 6. AI Layer (W3)

### 6.1 MiniLM embeddings and near-duplicate clustering

- Model `sentence-transformers/all-MiniLM-L6-v2` (Apache-2.0), pinned revision, normalized embeddings, CPU batch encode over all 134,641 narratives; embeddings cached outside repo (or regenerated deterministically).
- Clustering: exact hash groups first; candidate cosine-similarity edges via deterministic blocking/nearest-neighbor search; union-find at threshold tuned on validation pairs. Cluster IDs are stable and never used to auto-reject.
- Evaluation: rule-assisted single-annotator pair validation set (D-002; positives = deterministic normalized-hash/template/Jaccard rule labels; negatives = random/blocked non-duplicates; no independent human review); compare exact-hash-only vs exact+MiniLM precision/recall/F1; gate G5 requires F1 ≥ +0.10 and precision ≥0.85.
- Downstream uses: duplicate/template warning UI, cluster-size/duplicate features for ML (train-fold-safe), `/similar` retrieval over redacted demo cases.

### 6.2 Small transformer risk model

- Primary: `distilbert/distilbert-base-uncased` (Apache-2.0), fine-tuned on CPU, max sequence length 256, bounded training subset and epochs set by validation/timebox; record actual budget and timings.
- Fallback (if CPU budget exceeded): MiniLM embeddings + logistic/MLP head (frozen embeddings); recorded explicitly in model card and gate report.
- Compare on the same narrative test cohort against TF-IDF + logistic and structured GBDT; calibrate on validation; report removal ablations (structured-only vs +MiniLM vs +transformer) with paired group bootstrap.

### 6.3 Local LLM evidence extraction

- Model: `Qwen/Qwen2.5-1.5B-Instruct` (Apache-2.0), quantized local GGUF/llama.cpp or CPU transformers path (chosen and recorded); no runtime downloads; bounded to gold set, demo cases, and `/extract` requests. Optional smaller fallback only after license verification and explicit recording.
- Fixed output schema: `alleged_issue_summary`, `alleged_issue_category` (intake-compatible enum or `other`), `dates[] {value, span_text}`, `amounts[] {value, currency, span_text}`, `companies_mentioned[] {value, span_text}`, `relief_requested[] {value, span_text}`, optional `chronology[]` with spans, and `evidence_spans[]` verbatim substrings.
- Verification pipeline: JSON parse → schema validation → span check (exact substring after whitespace normalization only; no fuzzy matching) → reject/repair ungrounded fields and record counts → timeout/error handling → no free-form decision/legal text. Schema-invalid and unsupported-span counts are logged for evaluation, never raw narrative content.
- Gold set: 150–200 narratives sampled from the test cohort stratified by product, length, and duplicate flag; labels produced by a deterministic rule reference annotator (`builder_rule_assisted_single_annotator`) with builder spot-check only — no second independent/human annotator and no human adjudication (D-002); single-annotator limitation documented. Field-level micro-F1 (per-field reporting), schema-valid rate ≥99%, span grounding ≥95%, unsupported ≤5% (computed by the deterministic span verifier), latency p50/p95 recorded; regex/keyword baseline compared. `/extract` is experimental/unreliable for real-model requests in the current CPU Docker environment (D-006); G8 remains PARTIAL.
- Ablation: add LLM-extracted fields to structured/narrative risk model; if G6 fails, LLM evidence remains experimental and is excluded from decision features; if G4 fails, AI remains assistive duplicate/evidence tooling only.

### 6.4 Offline model snapshot policy

- Pin each model by Hugging Face revision/commit; record model card/license URLs and file SHA-256s in the manifest/license ledger at build.
- Builder stage downloads/quantizes and bakes snapshots into the API image or read-only mount; runtime sets `HF_HUB_OFFLINE=1`, `TRANSFORMERS_OFFLINE=1`, `TOKENIZERS_PARALLELISM=false`; no network fetch.
- Allowed model formats: safetensors, GGUF, JSON/tokenizer files; no pickled model artifacts from untrusted sources; no runtime `trust_remote_code`.

## 7. Evaluation Layer

`evaluate.py` reads saved predictions (never re-trains on test) and produces:

- `artifacts/metrics/{baselines,ml,ai}.json`: PR-AUC, ROC-AUC, precision/recall/lift@top 10% (and 5%/20%), F1 at validation threshold, ECE (equal-width/equal-mass), Brier, Brier skill, calibration slope/intercept, selective error at 80% coverage, n, positive rate.
- `artifacts/slices/`: per-slice tables with n, metric, CI; suppressed slices marked.
- `artifacts/curves/`: reliability curves, risk-coverage curves, PR/ROC series (bounded size).
- `artifacts/metrics/gold.json`: LLM gold-set field-level metrics, schema validity, grounding, unsupported, latency, failure taxonomy; duplicate pair metrics; ablations table.
- `artifacts/metrics/bootstrap.json`: paired group-bootstrap CIs, Holm-adjusted p-values for pre-registered comparisons.
- `artifacts/gates.json`: G1–G9 status (PASS/FAIL/PARTIAL/OPEN), measured values, thresholds, evidence paths.
- `artifacts/demo/`: redacted demo cases + aggregate metrics for static build.

## 8. Data and Artifact Flows

1. **Fetch → cache outside repo** (raw ZIP/CSV; never committed).
2. **Audit → manifests + fixtures + split manifest** (committed small JSON; fixture committed redacted).
3. **Features/model artifacts → cache** (`artifacts/cache/` or `COMPLAINTOPS_ARTIFACT_DIR`; ignored).
4. **Curated metrics/demo JSON → `artifacts/`** (committed small JSON/CSV).
5. **Static build copies redacted demo JSON into `web/public/data/`** at build time; bundle <20 MB gzipped.
6. **API image bakes** calibrated models, MiniLM/DistilBERT/Qwen snapshots, curated artifacts, and the redacted demo case index; runtime reads read-only.
7. **UI** loads precomputed JSON (static mode) or calls same-origin `/api` proxy to FastAPI (Docker mode).

### 8.1 Artifact schemas (planned, versioned)

| Artifact | Path | Key fields |
|---|---|---|
| Snapshot manifest | `data/manifests/novdec2025.json` | `schema_version`, `source_url`, `http_status`, `bytes`, `sha256`, `uncompressed_bytes`, `rows`, `fields`, `fetched_at`, `pipeline_commit`, `tool_versions`, `verified_counts` |
| Split manifest | `data/manifests/split_manifest.json` | `schema_version`, `snapshot_sha256`, `normalization`, `split_rules`, `raw_date_buckets`, `split_counts` (measured), `group_overlap_checks` (all zero), `seed` |
| Audit report | `artifacts/metrics/audit.json` | `schema_version`, `verified_counts`, `duplicate_analysis`, `redaction_scan`, `concentration`, `selection_bias`, `pii_scan`, `checksums` |
| Metrics file | `artifacts/metrics/<model>.json` | `schema_version`, `model_id`, `track`, `cohort`, `split`, `n`, `positive_rate`, `threshold`, `metrics`, `calibration`, `confidence_intervals`, `config_hash` |
| Slice table | `artifacts/slices/<model>_<slice>.csv` | `slice`, `value`, `n`, `positive_rate`, `pr_auc`, `recall_at_top10`, `precision_at_top10`, `ece`, `ci_low`, `ci_high`, `suppressed` |
| Curves | `artifacts/curves/<model>.json` | `reliability` (bins, mean_pred, frac_pos, n), `risk_coverage` (coverage, selective_error), `pr`, `roc` |
| Gold eval | `artifacts/metrics/gold.json` | `schema_valid_rate`, `field_micro_f1`, `per_field`, `span_grounding_rate`, `unsupported_rate`, `latency_ms`, `baseline_comparison`, `failure_taxonomy`, `n` |
| Duplicate eval | `artifacts/metrics/duplicates.json` | `exact_hash_excess`, `near_dup_pairs`, `precision`, `recall`, `f1`, `threshold`, `cluster_count`, `cluster_purity` |
| Demo data | `artifacts/demo/cases.json` | `schema_version`, `data_vintage`, `disclaimer`, `cases[]` (case_id, month/day only, product/sub-product/issue/sub-issue, company_group not ranking, state, channel, tags, narrative_excerpt ≤700 chars redacted, predicted probability, risk band, calibration bin, confidence/abstention, exact_dup, cluster_id, llm_fields+spans+schema/grounding badges, slice attrs, inclusion_reason) |
| Demo aggregate | `artifacts/demo/aggregate.json` | audit counts, metrics, curves, slices, ablations, limitations, licenses, non-claims |
| Gate report | `artifacts/gates.json` | `schema_version`, `generated_at`, `gates[] {id, name, status, threshold, measured, evidence[], notes}` |

## 9. API and UI Contracts (Summary)

Full endpoint request/response schemas, limits, errors, and operational controls are in [`deployment-plan.md`](deployment-plan.md).

- **Static tier:** read-only JSON loaded by the SPA; no backend; filters/sorts computed client-side over 80–120 redacted cases; all inference precomputed and labeled "precomputed historical snapshot".
- **Docker tier:** FastAPI endpoints `/health`, `/model-info`, `/complaints`, `/complaint/{id}`, `/score`, `/similar`, `/extract`, `/metrics`, `/audit`; strict Pydantic validation; narrative ≤8,000 chars; `/extract` ≤1,500 tokens; `/similar` k≤10; no arbitrary URL/file fetch; no persistence; no raw narrative logs; CORS limited to local web origin; body/field caps and 4xx error envelope `{error: {code, message, request_id}}` without stack traces.
- **UI views (both tiers):** Triage Workbench, Evidence Card, Duplicate/Template Inspector, Metrics & Calibration, Error Gallery, Data & Model Card; persistent data-vintage banner and "assistive historical association, not a legal or merit judgment" disclaimer; no company ranking view.

## 10. Determinism, Checksums, and Reproducibility

- Snapshot pinned by exact byte size and SHA-256; manifest committed.
- Seeds fixed in `config/default.yaml` (e.g., `seed: 20251231` for splits/bootstrap and sub-seeds for models); CPU-only deterministic operations; record library versions and hashes.
- Model revisions pinned; model artifact SHA-256 exposed via `/health`; evaluation config hash stored with metrics.
- `evaluate.py` consumes saved predictions; test set touched once; calibration/threshold artifacts produced before test scoring.
- Pipeline rerun documented in build report with checksums of key artifacts; demo JSON regenerated from saved predictions.

## 11. Leakage Controls

1. Chronological group split by normalized narrative hash; zero group overlap asserted in code and tests.
2. Excluded post-outcome fields list enforced by schema/feature-builder tests; derived features from excluded fields prohibited.
3. Train-only target/encoding statistics; no validation/test statistics in features.
4. Validation-only model selection, calibration, threshold, and near-duplicate threshold selection; test-once evaluation.
5. Separate reporting of primary group-disjoint test vs secondary temporal-all December evaluation; no mixing.
6. Company-aware/company-agnostic reported separately; company frequency/prior rates fit on train only.
7. LLM fields evaluated on gold set and only used as features in a declared ablation, never silently.

## 12. Security, Privacy, and Offline Controls

- No full raw data or model binaries in repo; `.gitignore` blocks raw/interim/cache/models and large artifacts; fixture only is committed.
- No raw narrative logs; logs contain request id, length, status, latency, hash only; no persistence of submitted narratives.
- No untrusted deserialization: models loaded from baked safetensors/GGUF/JSON paths; no pickle; no `eval`/`exec`; no arbitrary file paths/URLs.
- Non-root containers; read-only model/artifact mounts; `HF_HUB_OFFLINE=1`, `TRANSFORMERS_OFFLINE=1`, `TOKENIZERS_PARALLELISM=false`; no runtime network.
- CORS restricted to local web origin (`http://localhost:8080`); `/extract` bounded tokens/timeouts/concurrency; request size limits; standard 4xx/5xx envelopes.
- Data-vintage banner in UI/API and non-claim disclaimers everywhere; no company ranking/merit/legal output fields.

## 13. Build and Verification Hooks

- CI: Python lint (ruff), format check, typecheck (mypy), pytest on fixtures; web typecheck, lint, build, bundle-size check, Playwright smoke on static build; Docker build + compose smoke + offline check in CI where runner permits, otherwise recorded in build/QA report.
- Acceptance evidence mapped item-by-item in [`acceptance.md`](acceptance.md); gates G1–G9 tracked in `artifacts/gates.json` and `docs/build-report.md` with measured values and honest failures.
