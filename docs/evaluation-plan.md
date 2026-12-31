# ComplaintOps Lab — Evaluation Plan

| Field | Value |
|---|---|
| Status | **Frozen pre-registration (2026-12-30) preserved as historical record; superseded status 2026-12-31:** build measured (G1 PASS, G2 PASS, G3 PASS, G4 FAIL, G5 PASS, G6 FAIL, G7 PASS, G8 PARTIAL, G9 PASS). See amendments D-002–D-007 in `program-plan.md` and `build-report.md`. |
| Version | 1.0 (frozen 2026-12-30) |
| Primary snapshot | CFPB FOIA Nov–Dec 2025 ZIP `[S7]`, SHA-256 `44fd05c01c9e90ae1abd6e0659898ec7362e7a6a53740e6b18a8d0a0ff3749e7` |
| Companion docs | [`data-card.md`](data-card.md), [`model-card.md`](model-card.md), [`acceptance.md`](acceptance.md) |

> **Rule of record.** This plan is frozen before modeling. Changing any threshold, metric definition, split rule, or slice requires a dated amendment in the decision log (`program-plan.md`) explaining why, and failed/prior results stay reported. Gates are evaluated as `PASS`, `FAIL`, or `PARTIAL` with exact measured values and evidence paths. Negative results are published; no test-set tuning, no cherry-picking, no silent gate weakening.

## 1. Primary Target and Cohorts

**Primary binary target `relief`:**

- `y = 1` if `Company response to consumer` ∈ {`Closed with monetary relief`, `Closed with non-monetary relief`}.
- `y = 0` if `Company response to consumer` = `Closed with explanation`.
- Excluded from the primary binary: `Untimely response` (2,581 rows) and `In progress` (1 row), reported separately as auxiliary rare-event/quality categories.

**Cohorts:**

| Cohort | Rows | Relief | Explanation | Use |
|---|---:|---:|---:|---|
| All-complaint binary cohort | **1,006,550** | 366,985 (36.46%) | 639,565 (63.54%) | Structured track (company-aware and company-agnostic) |
| Narrative binary cohort | **133,948** (134,641 narrative rows − 693 untimely) | 45,102 (33.67%) | 88,846 (66.33%) | Narrative text/AI track |
| Auxiliary rare events | Monetary relief 5,013; Untimely 2,581; In progress 1 | — | — | Diagnostic only, not headline |

The target is a **proxy label** from company-reported response categories. It does **not** measure complaint validity, legal merit, wrongdoing, or future company behavior.

## 2. Split Protocol (Frozen)

### 2.1 Grouping

1. Normalize narrative: Unicode **NFKC** → lowercase → collapse all whitespace runs to a single space → strip.
2. For non-empty narratives: `narrative_hash = sha256(normalized_text.encode("utf-8"))`; `group_key = "narr:" + narrative_hash`.
3. For empty-narrative rows: `group_key = "id:" + Complaint ID` (singleton group; Complaint ID is never a feature).
4. `first_date(group) = min(Date received)` over rows in the group.

### 2.2 Chronological group-disjoint assignment

- `2025-11-01` through `2025-11-15` → **train**
- `2025-11-16` through `2025-11-30` → **validation**
- `2025-12-01` through `2025-12-31` → **test**
- Every row in a group inherits the split of its group's `first_date`; **no narrative-hash group may span splits** (asserted in pipeline and tests).
- Non-narrative rows follow their own `Date received` bucket (singletons).
- **Recorded for cross-check, not assigned directly:** raw date buckets — Nov 1–15 = **244,131** rows; Nov 16–30 = **252,527**; Dec 1–31 = **512,474**. Final group-disjoint split counts (rows and groups per split) are **to be measured in W1** and saved in `data/manifests/split_manifest.json`.
- Primary evaluation uses the **group-disjoint test split** (rows in test groups; narrative cohorts include only narrative rows in test groups; structured cohorts include all binary-labeled rows in test groups).

### 2.3 Secondary temporal-all evaluation

- **Temporal-all December:** score all December 2025 rows, including groups first seen in November (simulating deployment with an existing duplicate library). Reported separately; never mixed with primary group-disjoint results. Raw Dec bucket = 512,474 rows (narrative rows Dec = 56,510; primary binary subset after exclusions measured in W1).

### 2.4 Test-once and calibration policy

- Model selection, hyperparameters, calibration fitting, calibration-method choice, triage threshold, and near-duplicate similarity threshold are chosen on **validation only**.
- The test split is scored **once** for final reporting with the frozen model/threshold/calibration artifacts.
- Any post-test change is a new, documented exploratory analysis; the original pre-registered result remains the gate result.
- Calibrators: Platt/sigmoid, isotonic, or temperature scaling selected on validation; calibrated model is pre-registered before test scoring. Uncalibrated test metrics are also reported for comparison/ablation only.

## 3. Features and Leakage Controls

**Allowed intake features:** `Date received` (calendar features), `Product`, `Sub-product`, `Issue`, `Sub-issue`, `Company` (company-aware mode only), `State`, `ZIP code` (sensitivity ablation only; masked), `Tags`, `Submitted via`, narrative text/derived text features, exact/near-duplicate flags and cluster-size features (fit/tuned without test leakage).

**Excluded post-outcome fields (hard):** `Company response to consumer` (label source), `Timely response?`, `Date sent to company`, `Company public response`, `Complaint ID` (no ID features/encodings).

**Rules:**

- All fitted statistics (empirical rule rates, target encodings, frequencies, vectorizers, calibrators, thresholds, duplicate thresholds) use **train** (fits) and **validation** (selection) only.
- Feature config is asserted by tests; any feature derived from excluded fields fails the leakage guard (G1).
- Two model variants for every track: **company-aware** (uses `Company`) and **company-agnostic** (drops company identity). Report both; primary headline for G3 is the best non-AI model across tracks/variants, with both variants shown. Company-aware results are not a company-ranking artifact.

## 4. Baselines and Models

### 4.1 Baselines

| ID | Baseline | Definition |
|---|---|---|
| B0 | Prevalence / majority | Predict constant train prevalence (ranking ties broken deterministically for top-decile reporting). |
| B1 | Structured empirical rule | Smoothed historical relief rate by `Product + Issue` fitted on train only; backoff to `Product`, then train prevalence; smoothing (e.g., Laplace/Dirichlet) chosen on validation. |
| B2 | Exact-hash lookup (narrative) | Train narrative hash → train relief rate; unknown hash → fallback prevalence/rule. |
| B3 | Structured logistic regression | Regularized one-hot/low-cardinality intake fields + missing indicators. |
| B4 | TF-IDF + logistic regression (narrative) | Word and char n-grams; `min_df` and regularization tuned on validation. |
| B5 | TF-IDF cosine near-duplicate | Cosine similarity over TF-IDF vectors; threshold tuned on validation pairs; duplicate baseline for G5. |

### 4.2 Models to evaluate

| Track | Model | Role |
|---|---|---|
| Structured | GBDT: LightGBM (MIT) or sklearn HistGradientBoosting | Main structured tabular model; company-aware & company-agnostic. |
| Structured | Structured + LLM-extracted fields | G4(b) ablation; bounded sample defined in §7.3; only if extraction runs on a cohort large enough to evaluate (else reported underpowered). |
| Narrative | Structured GBDT on narrative cohort | Baseline comparison for narrative cohort. |
| Narrative | Structured + TF-IDF/SVD features | Fusion baseline. |
| Narrative | MiniLM embeddings + logistic/MLP or GBDT | Frozen `all-MiniLM-L6-v2` (Apache-2.0). |
| Narrative | DistilBERT fine-tune | `distilbert/distilbert-base-uncased` (Apache-2.0), CPU timeboxed; fallback MiniLM + head recorded if budget fails. |
| Narrative | Best available model + LLM-extracted fields | G4 ablation. |

Class weighting and thresholds are chosen on validation. Monetary-relief-only and untimely rare events are diagnostic and reported separately (no headline).

## 5. Metrics (Exact Definitions)

All metrics computed on the evaluation cohort at the stated split (primary group-disjoint test unless labeled validation or secondary). Ties in ranking are broken deterministically by ascending stable hash of the row key. Top-10% queue size `k = max(1, ceil(0.10 * n))`.

| Metric | Definition |
|---|---|
| PR-AUC | Average precision: `Σ_n (R_n − R_{n−1}) · P_n` over ranked thresholds, where `P_n`, `R_n` are precision/recall at the first `n` ranked rows. |
| ROC-AUC | Area under TPR vs FPR curve. |
| Precision@top 10% | `TP in top-k / k`. |
| Recall@top 10% | `TP in top-k / total positives`. |
| Lift@top 10% | `precision@top10% / test prevalence`. |
| F1 at threshold | F1 of binary predictions at threshold selected on validation (majority class at 0.5 for reference). |
| ECE (equal-width) | 10 equal-width probability bins on [0,1]; `Σ_b (n_b/N) · |acc_b − conf_b|`; primary ECE. |
| ECE (equal-mass) | 10 quantile bins; same formula; also reported. |
| Brier score | `(1/N) Σ (p_i − y_i)^2`. |
| Brier skill | `1 − Brier_model / Brier_ref`, where `Brier_ref` is the constant train-prevalence predictor. |
| Calibration slope / intercept | Logistic regression of `y` on `logit(p)`: ideal slope = 1, intercept = 0 (report both). |
| Selective error @ 80% coverage | Error rate (`pred = 1[p ≥ 0.5]`) on the 80% most-confident rows (`confidence = max(p, 1−p)`), coverage exactly `ceil(0.8N)` by confidence rank. |
| Full-coverage error | Error rate at 0.5 threshold on all rows. |
| Relative selective-error improvement | `(full_error − selective_error_80) / full_error`. |
| Risk–coverage curve | Selective error at coverage grid 5%..100% (step 5%). |
| Review-budget curve | Recall/precision at top 5%, 10%, 20%. |
| Paired bootstrap CI | Group-level paired bootstrap: resample groups with replacement `B = 1,000` times (seed `20251231`), compute metric/delta on each resample, 95% percentile CI. |
| Bootstrap p-value | Two-sided: `p = 2 · min((#{δ* ≤ 0} + 1)/(B+1), (#{δ* ≥ 0} + 1)/(B+1))`, clipped to 1; Holm–Bonferroni adjusted across the pre-registered family (m = 4, α = 0.05). |
| Duplicate pair precision/recall/F1 | Against rule-assisted single-annotator pair labels on the held-out reviewed test pairs (D-002: no independent human review). |
| LLM field micro-F1 | Micro-averaged TP/FP/FN across category, dates, amounts, companies_mentioned, relief_requested (normalized match, §7.1); per-field P/R/F1 also reported. |
| Span grounding rate | Fraction of non-empty extracted field values whose `span_text` is an exact substring of the input after whitespace normalization only. |
| Unsupported rate | Fraction of non-empty extracted fields that are ungrounded or contradicted by the cited span, computed by the deterministic span verifier on the gold set (D-002; not human-adjudicated). |
| Schema validity | Fraction of gold/demo responses that parse as JSON and satisfy the fixed schema types/enums. |
| Latency | Wall-clock p50/p95 per request on the recorded 4-core CPU target machine. |

### 5.1 Pre-registered primary comparisons and Holm family

Holm correction (`m = 4`, α = 0.05) applies to the four primary PR-AUC difference tests:

1. **G3a:** Best non-AI ML model (structured/narrative, best of logistic, TF-IDF+logistic, GBDT, across reported variants) minus **prevalence** baseline, primary group-disjoint test PR-AUC.
2. **G3b:** Best non-AI ML model minus **structured empirical-rule** baseline, primary group-disjoint test PR-AUC.
3. **G4a:** Best narrative AI model (MiniLM embeddings + head or DistilBERT fine-tune) minus TF-IDF + logistic, primary group-disjoint narrative test PR-AUC.
4. **G4b:** Structured model + LLM-extracted fields minus same structured model without LLM fields, on the LLM-evaluated cohort (G4 alternative path).

Additional comparisons (e.g., B2, ablation removal deltas) are reported with paired-bootstrap CIs but are not part of the gate-critical Holm family; any p-values are labeled exploratory.

### 5.2 Slices and sample-size rules

Required slices (primary test and, where meaningful, secondary temporal-all):

| Dimension | Slices |
|---|---|
| Product | Credit reporting vs all others; Debt collection, Credit card, Checking/savings, Money transfer separately when n ≥ 30 |
| Company | Top-3 credit bureaus; other top-10 companies; all other companies (company-aware model); leave-one-major-company-out diagnostic |
| State | Top states (TX, FL, CA, GA, NY, IL, NC, PA) vs others |
| Channel | Submitted via (Web vs non-Web; narrative cohort is Web-only) |
| Tags | Servicemember; Older American; none |
| Narrative length | <200; 200–500; 500–1,000; >1,000 characters (narrative cohort) |
| Redaction | Contains `XXXX` vs not |
| Duplicate | Exact duplicate vs unique; near-duplicate cluster member vs not |
| Month | Nov vs Dec |
| Split | Train / validation / test counts (not metric slices for test tuning) |

Rules: report `n`, prevalence, metric, and 95% CI per slice; **suppress slices with n < 30** (mark `suppressed=true`, show n). Report worst-slice gaps vs overall and missing/insufficient slices. Company slices are aggregate diagnostics only — no company ranking. All slices saved to `artifacts/slices/`.

## 6. Ablations (Pre-Registered)

All on the same split protocol with validation-only selection; paired group bootstrap deltas reported (CI, and gate-critical Holm where listed):

| ID | Comparison | Purpose |
|---|---|---|
| A1 | Structured: company-aware vs company-agnostic | Company dependence and transfer limit. |
| A2 | Structured GBDT vs structured logistic vs rule vs prevalence | ML advantage on structured track. |
| A3 | Narrative: TF-IDF+logistic vs structured GBDT vs structured+TF-IDF/SVD | Text feature contribution. |
| A4 | + MiniLM embeddings (frozen) added to best narrative/structured model | Embedding contribution. |
| A5 | + DistilBERT fine-tune (or MiniLM+head fallback) vs TF-IDF+logistic | Transformer contribution (G4a). |
| A6 | + LLM-extracted fields vs base structured model | LLM field contribution (G4b). |
| A7 | Exact-hash-only vs hybrid exact+MiniLM near-duplicate detector | Duplicate AI contribution (G5). |
| A8 | Removal ablations: drop each AI component from best pipeline | Show measurable per-component delta. |
| A9 | ZIP and Tags sensitivity (with/without ZIP; with/without Tags) | Privacy/fairness feature sensitivity (reported, not gated). |

Negative or null deltas are reported verbatim; no ablation is dropped for being unfavorable.

## 7. AI Evaluation Protocols

### 7.1 LLM gold set (G6)

- **Sampling:** 150–200 narratives sampled from the **test cohort** before any extraction tuning, stratified across the dominant product groups (credit reporting, debt collection, credit card, checking/savings, money transfer + other where available), narrative length bins, and exact/near-duplicate flags; fixed seed recorded. Sample IDs and selection script saved.
- **Annotation (superseded by D-002):** original pre-registration said manual builder annotation; actual method is `builder_rule_assisted_single_annotator`: a deterministic high-recall rule reference annotator over the same token-truncated narrative input against the fixed schema (`alleged_issue_summary`, `alleged_issue_category`, `dates[]`, `amounts[]`, `companies_mentioned[]`, `relief_requested[]`, optional `chronology[]`, `evidence_spans[]`), with builder spot-check only. No second independent or human annotator and no human adjudication occurred; single-annotator limitation documented.
- **Normalized match rules:** category = exact enum or `other`; dates = canonical date at annotated granularity (YYYY-MM-DD, else YYYY-MM, else YYYY); amounts = numeric value + currency; companies = case/punctuation-normalized name; relief_requested = enum/normalized phrase; values must be supported by a verified span. Each gold item carries `{value, span_text}`.
- **Metrics:** JSON schema-valid rate; overall field micro-F1 across category, dates, amounts, companies_mentioned, relief_requested; per-field micro precision/recall/F1; span-grounding rate (exact substring after whitespace normalization); unsupported rate (computed by the deterministic span verifier; D-002); latency p50/p95 on recorded CPU; regex/keyword baseline comparison on the same gold set.
- **Span verification (runtime and eval):** parse JSON → schema validate → verify every non-empty field's `span_text` is an exact substring of the input after whitespace normalization only (no fuzzy matching) → reject/repair ungrounded fields and count them → enforce timeout. Schema-invalid and unsupported counts are persisted; raw text is not logged.
- **Failure taxonomy (minimum):** invalid JSON/schema; missing required field; wrong enum/category; missed field (date/amount/company/relief); misread value; ungrounded span; over-extraction/hallucinated claim; truncated/timeout; refusal/non-JSON prose. Counts and redacted examples saved.
- **G4(b) LLM feature ablation scope:** if extraction runs only on the 150–200 gold set, a model trained on that sample is underpowered and G4b is reported as `PARTIAL/not evaluated`; if the timebox permits, run extraction on a larger stratified test sample (target ≥1,000 narratives, exact n recorded) and evaluate the structured+LLM ablation with paired bootstrap. Never use gold labels as features.

### 7.2 Near-duplicate pair validation (G5)

- Build a rule-assisted single-annotator reviewed pair set from validation data for threshold selection (D-002; no independent human review): minimum 200 pairs (≥80 positives); test pair set for final evaluation: minimum 300 pairs (≥100 positives), clearly separated by group/date so the same pairs are not used for tuning and test. Positives = deterministic normalized-hash/template/Jaccard rule labels; negatives = random and blocked non-duplicate pairs.
- Threshold selected on **validation pairs only**; exact-hash baseline vs exact+MiniLM hybrid compared on the reviewed test pairs with precision, recall, F1, and paired bootstrap CI.
- Cluster diagnostics: cluster count, size distribution, purity/ARI on labeled pairs/sample. No auto-rejection; cluster IDs are advisory warnings.

### 7.3 Error analysis and gallery

- Sample 50 false positives and 50 false negatives (or all if fewer) from the primary test split of the best model; stratify/categorize by product, company group, issue, narrative length, duplicate flag, redaction count, LLM extraction success/failure, and slice.
- Manually review with short neutral notes; publish de-identified/redacted examples (≤700-char excerpts, no direct identifiers) in the static Error Gallery.
- Also include short-narrative/low-confidence/abstention cases and duplicate/template edge cases.

## 8. Pre-Registered Acceptance Gates (Status measured 2026-12-31; pre-registration preserved)

| Gate | Requirement (frozen threshold) | Status | Failure handling |
|---|---|---|---|
| **G1 — Reproducibility/data** | `[S7]` pinned by size (63,867,562) + SHA-256; audit counts match [`data-card.md`](data-card.md) exactly; manifest + offline fetch test; zero duplicate-hash group overlap across splits; no post-outcome features; raw full data never committed. | **PASS** | Block build; fix ingest/split before modeling. |
| **G2 — DS audit** | Saved EDA/selection-bias/duplicate/PII/slice artifacts; duplicate excess (58,117; 43.2%), product narrative coverage (10.66%–56.53%; money transfer 55.13%, prepaid card 56.00%), company concentration (top 3 = 86.4%), state/tag counts reproduced; redaction/PII scan report; data-card limits. | **PASS** | Measured in `artifacts/metrics/audit.json`; max product coverage corrected from stale 55.13% to measured 56.53% (debt or credit management). |
| **G3 — ML advantage** | Best non-AI structured/text ML beats prevalence baseline **and** structured empirical-rule baseline by **≥ +0.03 PR-AUC** on primary group-disjoint test, with 95% paired-bootstrap CI > 0 and Holm p < 0.05; recall@top 10% improves **≥ 10% relative** vs prevalence/rule where defined. | **PASS** | Report measured result and shortfall; do not claim superiority; retune only on validation and re-report honestly. |
| **G4 — AI contribution** | Adding MiniLM embeddings and/or transformer model improves narrative PR-AUC by **≥ +0.02** over TF-IDF+logistic with CI > 0, **or** adding LLM-extracted fields improves structured model PR-AUC by **≥ +0.01** with CI > 0; removal ablations show measurable delta; all ablations reported. | **FAIL** | If neither holds, report negative AI ablation; AI remains assistive evidence/duplicate tooling only; do not claim predictive AI advantage. |
| **G5 — Duplicate/near-duplicate AI** | Hybrid exact-hash + MiniLM detector improves reviewed-pair F1 by **≥ +0.10** over exact-hash-only baseline with precision **≥ 0.85** (threshold selected on validation pairs); exact-hash group split verified. | **PASS** | Report failure; keep exact-hash duplicate warning only. |
| **G6 — LLM evidence extraction** | On 150–200 narrative gold set: JSON schema validity **≥ 99%**; overall field micro-F1 **≥ 0.80** (per-field reported for dates/amounts/companies/relief/category); span-grounding rate **≥ 95%**; unsupported rate **≤ 5%**; latency recorded. | **FAIL** | Measured 2/6 checks: n 150 PASS and latency recorded PASS; schema 0.7133, field micro-F1 0.3207, grounding 0.5084, unsupported 0.4916 fail; LLM fields excluded from decision features; error gallery/experimental labels present. |
| **G7 — Calibration/selective** | Validation-calibrated primary model achieves ECE **≤ 0.05** **or** **≥ 30% relative** ECE reduction vs uncalibrated, Brier skill **> 0**, and relative selective error at 80% coverage improves **≥ 15%** over full-coverage error; reliability plot saved. | **PASS** | Report failure; add abstention/confidence warnings; do not claim calibrated risk without evidence. |
| **G8 — Demo & Docker** | Static workbench builds to **< 20 MB gzipped** JSON/assets, runs without backend/network, passes Playwright smoke (navigation, filters, evidence card, duplicate view, calibration view, accessibility basics); Docker Compose healthy; `/health`, `/model-info`, `/audit`, `/metrics` pass; `/score` (structured+embedding) **p95 ≤ 2 s** on target 4-core CPU; `/extract` **p95 ≤ 30 s** for ≤1,500-token narrative; offline/no network verified; no secrets; non-root. | **PARTIAL** | 8/9 checks true: static bundle 190,803 gz (<20 MB), static Playwright 10/10, compose healthy, endpoint contract 25/25, score p95 10.2 ms, offline network-none pass, secret scan 0 hits, non-root uid 10001/101; only `/extract` p95 178.39 s > 30 s (1/3 call 503 extract_timeout at 192.10 s, 2/3 200 schema-valid metadata at 55.01 s and 32.50 s with grounding 0.6; all >30 s), documented honestly. |
| **G9 — Governance/honesty** | Model/data cards, license/attribution audit, no secrets, no raw full data in repo, no re-identification, no company wrongdoing/ranking claims, no automated adverse decisions, PII redaction in fixtures/demo, negative results and data vintage documented. | **PASS** | Build evidence complete: cards/ledger/NOTICE, demo redaction 0 violations, secret scan 143 files/0 hits, 0 raw/model tracked paths, negative G4/G6 + vintage documented; independent QA remains coordinator phase. |

**Status values:** `OPEN` (not yet measured), `PASS` (all parts met with evidence), `PARTIAL` (some parts met; exact shortfall listed), `FAIL` (met criterion failed; measured result and evidence listed). Gate results are recorded in `artifacts/gates.json` and `docs/build-report.md`, and independently checked by QA (`docs/qa-report.md`).

## 9. Negative-Result and Reporting Honesty Rules

1. Report every pre-registered metric and ablation, including null/negative outcomes; no selective omission.
2. No test-set threshold/hyperparameter/feature tuning; no repeated test evaluation to pick a favorable run. Fixed seed (`20251231` in `config/default.yaml`) and recorded config hashes.
3. Failures are reported with exact measured values, sample sizes, CIs, and evidence paths; `PARTIAL` cannot be presented as `PASS`.
4. Data vintage, selection bias, duplicate noise, class/company skew, and single-annotator gold-set limits appear alongside results (not buried).
5. No company wrongdoing, ranking, merit, or legal conclusions from model outputs or error rates; no automated decisions.
6. Demo is explicitly labeled precomputed historical snapshot; live API results labeled model-version + data-vintage bound.
7. If G4 fails, AI is described as assistive duplicate/evidence tooling only. If G6 fails, LLM evidence is marked experimental and excluded from decision features. If G3/G7 fails, no calibrated-superiority claim is made.

## 10. Required Evaluation Artifacts

- `artifacts/metrics/audit.json`, `data/manifests/novdec2025.json`, `data/manifests/split_manifest.json`
- `artifacts/metrics/baselines.json`, `ml.json`, `ai.json`, `calibration.json`, `ablations.json`, `bootstrap.json`
- `artifacts/metrics/gold.json`, `duplicates.json`
- `artifacts/slices/*.csv` (product, company, state, channel, tag, length, redaction, duplicate, month, split)
- `artifacts/curves/*.json` (reliability, risk–coverage, PR, ROC)
- `artifacts/demo/cases.json`, `artifacts/demo/aggregate.json`
- `artifacts/gates.json` + gate narrative in `docs/build-report.md`
- Gold-set annotations (`data/gold/` or `artifacts/gold/`), reviewed-pair labels, error gallery notes (all redacted, no direct identifiers)
- Timings log (CPU class, `/score`, `/extract`, pipeline stage times) in `docs/build-report.md`
