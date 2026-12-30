# ComplaintOps Lab — Model Card (Planned Skeleton)

| Field | Value |
|---|---|
| Status | **Specification phase — no model trained, no metric measured**; every numeric cell is `PENDING (build)` until saved artifacts exist |
| Version | 1.0 |
| Date | 2026-12-30 |
| Owners | Build worker (fills measured evidence), QA worker (verifies against artifacts) |
| Companion docs | [`evaluation-plan.md`](evaluation-plan.md), [`data-card.md`](data-card.md), [`responsible-use.md`](responsible-use.md) |

> **Honesty rule:** Do not fill any result from memory, expectation, or another model. Measured values must match `artifacts/metrics/*.json`, `artifacts/slices/*`, `artifacts/curves/*`, and `artifacts/gates.json`. Failures/negative ablations are reported as measured.

## 1. Model Overview

ComplaintOps Lab is not a single model; it is a benchmark suite of baselines, classical ML models, and modern AI components on one pinned CFPB snapshot:

| Component | Family / model | License | Role |
|---|---|---|---|
| B0 | Prevalence / majority | — (code MIT) | Lower-bound baseline |
| B1 | Structured empirical rule (`Product + Issue` smoothed train rates) | — | Strong naive lookup baseline |
| B2 | Exact narrative-hash lookup | — | Duplicate/template lookup baseline |
| B3 | Structured logistic regression | sklearn (BSD-3) | Interpretable linear baseline |
| B4 | TF-IDF + logistic regression | sklearn (BSD-3) | Narrative text baseline |
| B5 | TF-IDF cosine near-duplicate | sklearn (BSD-3) | Near-duplicate baseline (G5) |
| M1 | Structured GBDT (LightGBM MIT or sklearn HistGradientBoosting) | MIT / BSD-3 | Main structured tabular risk model |
| M2 | Structured + TF-IDF/SVD features | sklearn | Fusion comparison |
| A1 | MiniLM embeddings + logistic/MLP or GBDT | `sentence-transformers/all-MiniLM-L6-v2`, Apache-2.0 (model) | Near-duplicate/template clustering, narrative representation, `/similar` |
| A2 | Fine-tuned DistilBERT (or MiniLM + head fallback) | `distilbert/distilbert-base-uncased`, Apache-2.0 | Narrative risk model (G4a) |
| A3 | Local quantized Qwen2.5-1.5B-Instruct extraction | `Qwen/Qwen2.5-1.5B-Instruct`, Apache-2.0 | Schema-constrained evidence extraction with exact spans; gold eval G6; `/extract`; optional ablation G4b |
| A4 (optional) | Second embedding stability check | `BAAI/bge-small-en-v1.5`, MIT | Optional only; not required for core build |
| Baseline | Regex/keyword evidence extractor | — | Comparison baseline for A3 |
| Fallback (optional) | `google/flan-t5-base` (Apache-2.0) | Apache-2.0 | Only if Qwen extraction is infeasible; record quality if used |

All core components run locally on CPU. Pinned revisions/checksums and final license ledger live in `NOTICE.md` and `data/manifests/models.json` (created at build).

## 2. Intended Use and Users

**Intended use**

- Offline historical-benchmark workbench for complaint-operations analysis: triage prioritization research, duplicate/template diagnostics, evidence-extraction evaluation, and education/portfolio demonstration.
- Decision support for trained human reviewers: calibrated historical relief association, duplicate warnings, and cited evidence spans, all labeled as assistive.
- Reproducible evaluation of DS/ML/AI methods under selection bias, duplicate/template noise, temporal drift, and heavy company/product skew.

**Users:** complaint-operations leads (workload triage evaluation), intake/QA analysts (duplicate/template and evidence checks), compliance/model-risk reviewers (audit of limits and calibration), product/ops engineers (bounded offline API), portfolio reviewers.

**Out-of-scope uses (prohibited)**

- Automated complaint decisions, denial/approval, routing without human review, or auto-rejection of duplicate/templated complaints.
- Legal, merit, liability, or company-wrongdoing conclusions; company ranking/leaderboards; regulatory findings; public shaming.
- Live complaint monitoring, full-archive crawling, or claims of current narrative coverage.
- Predictions used on individuals for credit, employment, housing, or other consequential eligibility decisions.
- Sending narrative text to external/paid APIs; re-identification; linking complaints to individuals.
- Production deployment or policy decisions without independent validation and governance.

## 3. Data and Target

| Item | Value |
|---|---|
| Training/evaluation source | CFPB FOIA Nov–Dec 2025 export `[S7]` (1,009,132 rows, 16 fields, received 2025-11-01..2025-12-31; SHA-256 `44fd05c01c9e90ae1abd6e0659898ec7362e7a6a53740e6b18a8d0a0ff3749e7`) |
| Data vintage | Historical frozen snapshot; live DB narratives removed Sep 2026 (`[S5]`); archive tail thin (`[S8]`: 667,140 rows / 1 narrative); no live coverage claim |
| Primary target `relief` | 1 = `Closed with monetary relief` or `Closed with non-monetary relief`; 0 = `Closed with explanation`; untimely (2,581) and in-progress (1) excluded and reported separately |
| All-complaint binary cohort | 1,006,550 rows: 366,985 relief (36.46%) / 639,565 explanation (63.54%) |
| Narrative binary cohort | 133,948 rows: 45,102 relief (33.67%) / 88,846 explanation (66.33%) |
| Label meaning | Company-reported response category (proxy), **not** merit, validity, wrongdoing, or future behavior |
| Selection bias | Narratives 13.34% of rows; 10.66% credit reporting → 55.13% money transfer; all Web-submitted; credit reporting 89.5%; top-3 companies 86.4%; exact duplicate excess 43.2% |

### 3.1 Features

- **Structured intake:** `Date received` calendar features, `Product`, `Sub-product`, `Issue`, `Sub-issue`, `Company` (company-aware only), `State`, `ZIP code` (sensitivity ablation only), `Tags`, `Submitted via`, missingness indicators.
- **Narrative:** normalized text, exact hash, TF-IDF, MiniLM embeddings (frozen), fine-tuned DistilBERT/MiniLM+head scores, near-duplicate cluster features (train-fold-safe), optional LLM-extracted fields (only as pre-registered ablation).
- **Excluded (post-outcome/ID):** `Company response to consumer`, `Timely response?`, `Date sent to company`, `Company public response`, `Complaint ID`.
- **Variants:** company-aware and company-agnostic; both reported. All encodings/rates fit on train only.

## 4. Training, Sampling, and Timebox

| Item | Plan |
|---|---|
| Splits | Chronological group-disjoint by normalized narrative SHA-256 group assigned by earliest `Date received`: **train Nov 1–15**, **validation Nov 16–30**, **test Dec 1–31**; zero group overlap asserted; raw date buckets 244,131 / 252,527 / 512,474; final split counts measured in W1 |
| Secondary evaluation | Temporal-all December (all Dec rows, including earlier-seen groups); reported separately, never mixed |
| Test policy | Test scored once with frozen models/calibration/threshold; all tuning on validation only |
| Seeds | Fixed seed `20251231` (plus derived per-stage seeds) in `config/default.yaml` |
| Structured models | Trained on all-complaint binary cohort within split; ground-truth labels only from eligible rows |
| TF-IDF/logistic | Narrative cohort; vocabulary/min_df/regularization selected on validation |
| GBDT | LightGBM or HistGradientBoosting; validation-tuned; class weighting/threshold on validation; CPU |
| MiniLM embeddings | Frozen `all-MiniLM-L6-v2`, normalized embeddings, CPU batch encode of all 134,641 narratives; cached; used for clustering and representation |
| DistilBERT fine-tune | `distilbert-base-uncased`, max seq length 256, CPU; bounded stratified/time-safe training subset + epoch budget chosen by validation/timebox; record actual subset/epochs/timings; **fallback:** MiniLM embeddings + logistic/MLP head if CPU budget exceeded |
| Qwen extraction | `Qwen2.5-1.5B-Instruct` quantized local (GGUF/llama.cpp or CPU transformers); **bounded scope:** gold set 150–200 narratives + demo cases + `/extract` (≤1,500 tokens); not all 134,641 rows |
| Gold sampling | 150–200 narratives from test cohort, stratified by product, length, duplicate flag, sampled before tuning; manual builder annotation; single-annotator limit documented |
| Near-duplicate pairs | Threshold on validation pairs (≥200 pairs, ≥80 pos); evaluated on separate reviewed test pairs (≥300 pairs, ≥100 pos); exact-hash baseline compared |
| Timebox / resources | CPU-only, 4–8 cores, 8–16 GB RAM; build 8–12 GB disk; if DistilBERT/Qwen budgets fail, documented fallbacks and gate outcomes recorded |

## 5. Calibration

- Fit calibrator on validation only: Platt/sigmoid, isotonic, or temperature scaling selected on validation; frozen before test scoring.
- Metrics: ECE (10 equal-width primary, 10 equal-mass also), Brier score, Brier skill vs train-prevalence predictor, calibration slope/intercept (ideal 1 / 0), reliability diagram/table.
- Triage threshold and risk bands selected on validation (top 10% primary; 5%/20% also reported).
- Selective prediction: selective error at 80% coverage and risk–coverage curve; low-confidence/abstention flag for weak-evidence contexts.
- Calibration gate G7: ECE ≤ 0.05 **or** ≥30% relative ECE reduction vs uncalibrated; Brier skill > 0; ≥15% relative selective-error improvement at 80% coverage. Status **OPEN**.

## 6. Metrics to Fill (Measured Only at Build)

> All cells below are intentionally blank/`PENDING`. Fill from saved artifacts, report 95% paired-bootstrap CIs (1,000 group resamples, seed 20251231), Holm-adjusted p for the four pre-registered PR-AUC comparisons, and test split n.

### 6.1 Primary test — structured track (all-complaint binary cohort)

| Model | Variant | n | PR-AUC (CI) | ROC-AUC | Recall@top10% | Precision@top10% | Lift@top10% | F1@val-thr | ECE (eq-width) | Brier | Status |
|---|---|---:|---|---|---|---|---|---|---|---|---|
| B0 Prevalence | — | PENDING | PENDING | PENDING | PENDING | PENDING | PENDING | PENDING | PENDING | PENDING | OPEN |
| B1 Empirical rule | — | PENDING | PENDING | PENDING | PENDING | PENDING | PENDING | PENDING | PENDING | PENDING | OPEN |
| B3 Structured logistic | company-aware | PENDING | PENDING | PENDING | PENDING | PENDING | PENDING | PENDING | PENDING | PENDING | OPEN |
| B3 Structured logistic | company-agnostic | PENDING | PENDING | PENDING | PENDING | PENDING | PENDING | PENDING | PENDING | PENDING | OPEN |
| M1 GBDT | company-aware | PENDING | PENDING | PENDING | PENDING | PENDING | PENDING | PENDING | PENDING | PENDING | OPEN |
| M1 GBDT | company-agnostic | PENDING | PENDING | PENDING | PENDING | PENDING | PENDING | PENDING | PENDING | PENDING | OPEN |
| M2 Structured + TF-IDF/SVD | both | PENDING | PENDING | PENDING | PENDING | PENDING | PENDING | PENDING | PENDING | PENDING | OPEN |
| G4b + LLM fields (if cohort feasible) | company-aware/agnostic | PENDING | PENDING | PENDING | PENDING | PENDING | PENDING | PENDING | PENDING | PENDING | OPEN |

### 6.2 Primary test — narrative track (narrative binary cohort)

| Model | Variant | n | PR-AUC (CI) | ROC-AUC | Recall@top10% | Precision@top10% | Lift@top10% | F1@val-thr | ECE (eq-width) | Brier | Status |
|---|---|---:|---|---|---|---|---|---|---|---|---|
| B2 Exact-hash lookup | — | PENDING | PENDING | PENDING | PENDING | PENDING | PENDING | PENDING | PENDING | PENDING | OPEN |
| B4 TF-IDF + logistic | company-aware | PENDING | PENDING | PENDING | PENDING | PENDING | PENDING | PENDING | PENDING | PENDING | OPEN |
| B4 TF-IDF + logistic | company-agnostic | PENDING | PENDING | PENDING | PENDING | PENDING | PENDING | PENDING | PENDING | PENDING | OPEN |
| Structured GBDT (narrative cohort) | both | PENDING | PENDING | PENDING | PENDING | PENDING | PENDING | PENDING | PENDING | PENDING | OPEN |
| A1 MiniLM embeddings + head/logit | both | PENDING | PENDING | PENDING | PENDING | PENDING | PENDING | PENDING | PENDING | PENDING | OPEN |
| A2 DistilBERT fine-tune **or** MiniLM+head fallback (record which) | both | PENDING | PENDING | PENDING | PENDING | PENDING | PENDING | PENDING | PENDING | PENDING | OPEN |

### 6.3 Secondary temporal-all December evaluation

| Track / model | n | PR-AUC (CI) | Recall@top10% | ECE | Note |
|---|---:|---|---|---|---|
| Best structured | PENDING | PENDING | PENDING | PENDING | Reported separately from primary; includes earlier-seen duplicate groups |
| Best narrative/AI | PENDING | PENDING | PENDING | PENDING | Reported separately; no mixing with primary |

### 6.4 Calibration, selective, and risk–coverage (primary model)

| Metric | Target (G7) | Measured | Status |
|---|---|---|---|
| ECE equal-width (10 bins) | ≤ 0.05 or ≥30% relative reduction vs uncalibrated | PENDING | OPEN |
| ECE equal-mass (10 bins) | Report | PENDING | OPEN |
| Brier score / Brier skill | Skill > 0 | PENDING | OPEN |
| Calibration slope / intercept | Report (ideal 1 / 0) | PENDING | OPEN |
| Full-coverage error | Report | PENDING | OPEN |
| Selective error @ 80% coverage | Report | PENDING | OPEN |
| Relative selective-error improvement @ 80% | ≥ 15% | PENDING | OPEN |
| Recall/precision/lift @ top 5% / 10% / 20% | Report | PENDING | OPEN |
| Reliability plot path | Saved | PENDING | OPEN |
| Risk–coverage curve path | Saved | PENDING | OPEN |

### 6.5 Ablations (all reported, including negative)

| ID | Comparison | Δ PR-AUC (CI) | Δ Recall@top10% | Δ ECE | Holm p (if gate-critical) | Status |
|---|---|---|---|---|---|---|
| A1 | Company-aware vs agnostic | PENDING | PENDING | PENDING | n/a | OPEN |
| A2 | GBDT vs logistic vs rule vs prevalence | PENDING | PENDING | PENDING | PENDING | OPEN |
| A3 | TF-IDF vs structured vs structured+text | PENDING | PENDING | PENDING | n/a | OPEN |
| A4 | +MiniLM embeddings | PENDING | PENDING | PENDING | PENDING (G4a) | OPEN |
| A5 | +DistilBERT (or MiniLM+head) vs TF-IDF | PENDING | PENDING | PENDING | PENDING (G4a) | OPEN |
| A6 | +LLM-extracted fields vs base structured | PENDING | PENDING | PENDING | PENDING (G4b) | OPEN |
| A7 | Exact-hash vs exact+MiniLM duplicate | (F1 delta PENDING) | — | — | n/a | OPEN |
| A8 | Removal ablations of AI components | PENDING | PENDING | PENDING | n/a | OPEN |
| A9 | ZIP / Tags sensitivity | PENDING | PENDING | PENDING | n/a | OPEN |

### 6.6 G3 / G4 gate summary (fill with measured values)

| Gate | Requirement | Measured | 95% CI | Holm p | Status |
|---|---|---|---|---|---|
| G3a | Best non-AI ML vs prevalence: ≥ +0.03 PR-AUC | PENDING | PENDING | PENDING | OPEN |
| G3b | Best non-AI ML vs empirical rule: ≥ +0.03 PR-AUC | PENDING | PENDING | PENDING | OPEN |
| G3 recall | Recall@top10% ≥ +10% relative vs baseline where defined | PENDING | PENDING | — | OPEN |
| G4a | Best narrative AI vs TF-IDF+logistic: ≥ +0.02 PR-AUC | PENDING | PENDING | PENDING | OPEN |
| G4b | Structured + LLM fields vs structured: ≥ +0.01 PR-AUC | PENDING | PENDING | PENDING | OPEN |
| G4 ablation | Removal ablations show measurable delta; all reported | PENDING | — | — | OPEN |

### 6.7 Near-duplicate detection (G5)

| Detector | Precision | Recall | F1 | Threshold (source) | Pairs n | Status |
|---|---|---|---|---|---|---|
| Exact-hash only | PENDING | PENDING | PENDING | hash equality | PENDING | OPEN |
| Exact-hash + MiniLM hybrid | PENDING | PENDING | PENDING | validation-picked | PENDING | OPEN |
| Delta (hybrid − exact) | — | — | ≥ +0.10 (target), precision ≥ 0.85 | — | — | OPEN |

Cluster diagnostics: cluster count PENDING, size distribution PENDING, purity/ARI PENDING. Split overlap check: PENDING (must be zero).

### 6.8 LLM evidence extraction (G6, gold set 150–200 narratives)

| Field | Precision | Recall | F1 | Support n | Status |
|---|---|---|---|---|---|
| `alleged_issue_category` | PENDING | PENDING | PENDING | PENDING | OPEN |
| `dates` | PENDING | PENDING | PENDING | PENDING | OPEN |
| `amounts` | PENDING | PENDING | PENDING | PENDING | OPEN |
| `companies_mentioned` | PENDING | PENDING | PENDING | PENDING | OPEN |
| `relief_requested` | PENDING | PENDING | PENDING | PENDING | OPEN |
| **Micro-F1 (all fields)** | PENDING | PENDING | PENDING | PENDING | OPEN |
| `alleged_issue_summary` / optional `chronology` | evaluated for validity/grounding (not in micro-F1) | PENDING | PENDING | PENDING | OPEN |

| Metric | Target (G6) | Measured | Status |
|---|---|---|---|
| JSON schema validity | ≥ 99% | PENDING | OPEN |
| Overall field micro-F1 | ≥ 0.80 | PENDING | OPEN |
| Span grounding rate (exact substring) | ≥ 95% | PENDING | OPEN |
| Unsupported rate | ≤ 5% | PENDING | OPEN |
| Latency p50 / p95 (CPU, 4 cores) | Recorded; `/extract` p95 ≤ 30 s | PENDING | OPEN |
| Regex/keyword baseline comparison | Reported on same gold set | PENDING | OPEN |
| Failure taxonomy counts | Reported | PENDING | OPEN |
| Gold n / sampling | 150–200, stratified test cohort | PENDING | OPEN |

### 6.9 Per-slice evaluation requirements (fill tables; n<30 suppressed with note)

Required for primary models: product groups (credit reporting vs others; specific products n≥30), company groups (top-3 bureaus, other top-10, rest; leave-one-major-company-out diagnostic), states (top states vs others), channel, tags (Servicemember/Older American/none), narrative length bins (<200; 200–500; 500–1,000; >1,000), redaction flag, duplicate flag (exact/near/none), month (Nov/Dec), split. Each slice row: n, positive rate, metric, 95% CI. Worst-slice gap and fairness/robustness notes required; no company ranking interpretation.

## 7. Known Failure Modes and Limitations

- **Unverified allegations:** narratives are consumer claims; no finding of fact; company responses are company-reported; model outputs are associations only.
- **Proxy labels:** `relief` reflects company response categories in this snapshot; company policy, product mix, and reporting practices drive labels; not merit.
- **Selection bias:** narratives only 13.34% and strongly product/channel-skewed; narrative models do not generalize to all complaints; all-Web narrative channel.
- **Duplicate/template noise:** 43.2% exact duplicate excess; templates can be legitimate; near-duplicate detection may false-positive/false-negative; never auto-reject; group-disjoint split avoids leakage but limits generalization to unseen templates.
- **Class/company/product skew:** credit reporting 89.5%, top-3 companies 86.4%; aggregate metrics dominated by these slices; rare classes (monetary 0.5%, untimely 0.26%) underpowered; per-slice CIs wide/suppressed.
- **Temporal staleness:** historical Nov–Dec 2025 snapshot; live narratives removed Sep 2026; archive tail thin; no forecasting or current-period claim; concept drift unknown.
- **Calibration and selective risk:** calibration may degrade on slices/lengths/companies; ECE bin-count sensitive; low-confidence/abstention required where evidence weak; G7 may fail and must be reported.
- **Transformer/embedding limits:** MiniLM/DistilBERT trained on general text; 256-token truncation may lose long-narrative evidence (max narrative 31,435 chars; median 773); bounded CPU training subset/epochs may underfit; MiniLM+head fallback changes model family and must be disclosed.
- **LLM extraction limits:** Qwen 1.5B can hallucinate, miss fields, misread dates/amounts, emit invalid JSON, or over-extract; span verification reduces but does not eliminate unsupported claims; gold set 150–200, single annotator; normalized matching rules introduce subjectivity; regex baseline may beat LLM on structured fields.
- **Duplicate pair evaluation limits:** small human-reviewed pair sets, annotator subjectivity, threshold sensitive; clusters advisory only.
- **CPU latency/footprint:** DistilBERT/Qwen CPU times can exceed budgets; image size target <6 GB; measured actuals must be reported; `/extract` bounded to ≤1,500 tokens.
- **Privacy:** redaction imperfect; residual identifiers possible in source narratives; only redacted/truncated excerpts in demo; no raw narrative logs; no re-identification.
- **Small-sample/statistical limits:** bootstrap reflects sampling uncertainty on available groups; slice/small-cohort comparisons underpowered; no significance claims without CIs/Holm.
- **Benchmark staleness/scope:** this is an offline historical benchmark workbench; not production-ready, not a regulatory tool, not live monitoring.

## 8. Governance, Safety, and Responsible Use

- Human-in-the-loop only: outputs are assistive probabilities, risk bands, duplicate warnings, and evidence spans — never decisions, rankings, legal/merit conclusions, or auto-rejection.
- No company wrongdoing/ranking claims; company slices are aggregate diagnostics only.
- No direct identifiers in demo; narratives truncated/redacted (≤700 chars); no raw data/model binaries committed; no raw narrative logs; no persistence of user narratives.
- No external APIs/paid keys; local offline models; bounded API inputs; strict schema/span verification; failure/negative results reported.
- Data vintage banner + non-claim disclaimer in UI/API/docs; CFPB attribution, no CFPB endorsement implied.
- All gate statuses (G1–G9) and measured results recorded in `artifacts/gates.json`, `docs/build-report.md`, and verified by QA in `docs/qa-report.md`.
- See [`responsible-use.md`](responsible-use.md) for binding rules.

## 9. Non-Claims

- Not legal advice; not a determination of complaint merit, liability, or company wrongdoing.
- Not a company ranking or public shaming tool.
- Not a production complaint-handling system or live monitoring service.
- Not validated for consequential decisions about individuals.
- No claim of current/complete CFPB narrative coverage; snapshot is historical and selectively published.
- No fabricated metrics; all values pending until measured and saved.

## 10. Citation and Attribution

- Data: U.S. Consumer Financial Protection Bureau, Consumer Complaint Database and FOIA Consumer Complaint Database Narratives Archive (public data; see CFPB data-use page). Snapshot: Nov–Dec 2025 FOIA export, SHA-256 `44fd05c01c9e90ae1abd6e0659898ec7362e7a6a53740e6b18a8d0a0ff3749e7`. No CFPB endorsement implied.
- Models: `sentence-transformers/all-MiniLM-L6-v2` (Apache-2.0), `distilbert/distilbert-base-uncased` (Apache-2.0), `Qwen/Qwen2.5-1.5B-Instruct` (Apache-2.0); optional `BAAI/bge-small-en-v1.5` (MIT). See `../NOTICE.md` for notices and pinned revisions/checksums.
