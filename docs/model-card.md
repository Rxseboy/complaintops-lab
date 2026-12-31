# ComplaintOps Lab — Model Card

| Field | Value |
|---|---|
| Status | **Built and evaluated on the pinned Nov–Dec 2025 CFPB snapshot**; measured results below match saved artifacts (`artifacts/metrics/*.json`, `artifacts/curves/*.json`, `artifacts/slices/*.csv`, `artifacts/gates.json`). Negative results are reported as measured. |
| Version | 1.0 |
| Date | 2026-12-31 |
| Owners | Build worker (measured evidence), QA/coordinator (independent verification) |
| Companion docs | [`evaluation-plan.md`](evaluation-plan.md), [`data-card.md`](data-card.md), [`responsible-use.md`](responsible-use.md), [`build-report.md`](build-report.md) |

> **Honesty rule:** Every number in this card was read from saved build artifacts. No result was copied from expectations or another model. Test was scored once after validation-only selection. Gate failures and negative ablations are shown alongside positive results.

## 1. Model Overview

ComplaintOps Lab is a benchmark suite of baselines, classical ML models, and modern AI components on one pinned CFPB snapshot — not a single model:

| Component | Implemented model | License | Role / outcome |
|---|---|---|---|
| B0 | Prevalence / majority | Project code MIT | Lower-bound baseline |
| B1 | Structured empirical rule (`Product + Issue` smoothed train rates) | Project code MIT | Strong naive lookup baseline |
| B2 | Exact narrative-hash lookup | Project code MIT | Duplicate/template lookup baseline; 0 known hashes on primary test by group-disjoint design |
| B3 | Structured logistic regression (company-aware and company-agnostic) | scikit-learn BSD-3 | Interpretable linear baseline |
| B4 | TF-IDF (word-only) + logistic regression | scikit-learn BSD-3 | Narrative text baseline; char_wb not used |
| B5 | TF-IDF cosine near-duplicate | scikit-learn BSD-3 | Near-duplicate baseline for G5 |
| M1 | LightGBM structured GBDT (company-aware primary; agnostic, no-ZIP, no-Tags variants) | LightGBM MIT | Main structured tabular risk model |
| M2 | Structured + TF-IDF fusion (logistic) | scikit-learn BSD-3 | Narrative-cohort fusion comparison |
| A1 | Frozen MiniLM embeddings + logistic head (C=0.1 selected on validation) | `sentence-transformers/all-MiniLM-L6-v2`, Apache-2.0 | Near-duplicate/template clustering, `/similar`, narrative representation, G4a fallback head |
| A2 | DistilBERT fine-tune **not run** (CPU timebox); registered fallback A1 used | `distilbert/distilbert-base-uncased`, Apache-2.0 | Narrative risk model (G4a); fallback explicitly disclosed |
| A3 | Local quantized Qwen2.5-1.5B-Instruct GGUF Q4_K_M via llama.cpp | `Qwen/Qwen2.5-1.5B-Instruct`, Apache-2.0 | Schema-constrained evidence extraction with exact-span verification; gold eval G6; `/extract`; G4b ablation not evaluated (underpowered) |
| Baseline | Regex/keyword evidence extractor | Project code MIT | Comparison baseline on the same gold set |
| Optional A4 / fallback | `BAAI/bge-small-en-v1.5` / `google/flan-t5-base` | MIT / Apache-2.0 | **Not used / not downloaded** |

All components run locally on CPU. Pinned revisions/checksums and the full license ledger are in `NOTICE.md`, `licenses/ledger.json`, and `data/manifests/models.json`.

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

| Item | Verified value |
|---|---|
| Training/evaluation source | CFPB FOIA Nov–Dec 2025 export `[S7]` (1,009,132 rows, 16 fields, received 2025-11-01..2025-12-31; 63,867,562 bytes; SHA-256 `44fd05c01c9e90ae1abd6e0659898ec7362e7a6a53740e6b18a8d0a0ff3749e7`) |
| Data vintage | Historical frozen snapshot; live DB narratives removed Sep 2026 (`[S5]`); archive tail thin (`[S8]`: 667,140 rows / 1 narrative); no live coverage claim |
| Primary target `relief` | 1 = `Closed with monetary relief` or `Closed with non-monetary relief`; 0 = `Closed with explanation`; untimely (2,581) and in-progress (1) excluded and reported separately |
| All-complaint binary cohort | 1,006,550 rows: 366,985 relief (36.46%) / 639,565 explanation (63.54%) |
| Narrative binary cohort | 133,948 rows: 45,102 relief (33.67%) / 88,846 explanation (66.33%) |
| Label meaning | Company-reported response category (proxy), **not** merit, validity, wrongdoing, or future behavior |
| Selection bias | Narratives 13.34% of rows; 10.66% credit reporting → **56.53%** debt or credit management (money transfer 55.13%, prepaid card 56.00%); all Web-submitted; credit reporting 89.5%; top-3 companies 86.4%; exact duplicate excess 43.2% |
| Verified counts | 134,641 narratives; 76,524 distinct exact strings; 58,117 exact duplicate excess; 75,193 distinct normalized strings; 59,448 normalized duplicate excess; 76,878 narratives with `XXXX` (57.1%); 2,345 companies; 61 states; 11 products |
| Splits | Chronological duplicate-group-disjoint by normalized narrative SHA-256 group assigned by earliest received date: train Nov 1–15 (272,532 rows; 67,860 narratives), validation Nov 16–30 (242,240; 28,385), test Dec 1–31 (494,360; 38,396); raw date buckets 244,131 / 252,527 / 512,474; zero group overlap |

### 3.1 Features

- **Structured intake:** received-date calendar features, `Product`, `Sub-product`, `Issue`, `Sub-issue`, `Company` (company-aware variants only), `State`, `ZIP code` (sensitivity ablation only), `Tags`, `Submitted via`, missingness indicators.
- **Narrative:** normalized text, exact hash, word-only TF-IDF, frozen MiniLM embeddings, MiniLM+logistic scores, near-duplicate cluster features (train-fold-safe). LLM-extracted fields were not trained into the primary model (G4b not evaluated).
- **Excluded (post-outcome/ID):** `Company response to consumer`, `Timely response?`, `Date sent to company`, `Company public response`, `Complaint ID`.
- **Variants:** company-aware and company-agnostic; both reported. All encodings/rates fit on train only. Test was scored once with frozen models/calibration/thresholds.

## 4. Training, Calibration, and Selection

| Item | Measured implementation |
|---|---|
| Seeds / environment | Seed `20251231`; Python 3.11.15; LightGBM 4.7.0; scikit-learn 1.9.1; CPU only |
| Structured GBDT | LightGBM on all-complaint binary cohort; validation-selected iteration/regularization; company-aware primary (`M1_gbdt_company_aware`); company-agnostic, no-ZIP, and no-Tags ablations |
| TF-IDF/logistic | Word-only TF-IDF + logistic regression on narrative cohort; vocabulary/regularization selected on validation; char_wb omitted for CPU/memory budget |
| MiniLM embeddings | Frozen `all-MiniLM-L6-v2` (revision `1110a243fdf4706b3f48f1d95db1a4f5529b4d41`), normalized 384-d vectors for all 75,193 distinct normalized narratives (matrix SHA-256 `ede7aea66117aa439b22633da312201e066c7f7f33b9fcd6f4b55009b145658f`), CPU batch encode; cached; no fine-tuning |
| Narrative fallback head | Logistic regression on MiniLM embeddings; C selected on validation from `{0.1, 1.0, 10.0}` → **0.1** (validation PR-AUC 0.4847); isotonic calibrator and threshold 0.26 selected on validation |
| DistilBERT | **Not downloaded, not fine-tuned, not evaluated** (CPU timebox); MiniLM+head fallback used and disclosed; G4b/G4 negative outcomes reported |
| Qwen extraction | Local `Qwen2.5-1.5B-Instruct` GGUF Q4_K_M (base revision `989aa7980e4cf806f80c7fef2b1adb7bc71aa306`; GGUF revision `91cad51170dc346986eccefdc2dd33a9da36ead9`; SHA-256 `6a1a2eb6d15622bf3c96857206351ba97e1af16c30d7a74ee38970e434e9407e`); llama.cpp CPU, 10 threads; bounded to gold set + demo + `/extract`; deterministic decoding (`temperature=0.0`, `top_p=0.9`, max 300 new tokens) |
| Gold sampling | 150 test-cohort narratives stratified by product, length, duplicate flag, sampled before evaluation; single-annotator deterministic rule-assisted reference labels; no second independent annotator |
| Calibration | Isotonic selected on validation equal-width ECE from identity/Platt/isotonic/temperature; primary triage threshold 0.34 selected on validation; frozen before test |
| Near-duplicate pairs | Validation 230 pairs (110 positive), test 360 pairs (170 positive); thresholds selected on validation only; hybrid threshold 0.86, TF-IDF cosine threshold 0.58 |

## 5. Measured Test Results — Structured Track (all-complaint binary cohort, n=492,916)

Test prevalence = 0.3522. All values are from `artifacts/metrics/ml.json`; test scored once.

| Model | Variant | PR-AUC | ROC-AUC | Recall@top10% | Precision@top10% | Lift@top10% | Brier | Brier skill | ECE (eq-width) | Val threshold |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| B0 Prevalence | — | 0.3522 | 0.500 | 9.9% | 34.9% | 0.99× | 0.2286 | −0.002 | 0.0213 | — |
| B1 Empirical rule | — | 0.3745 | 0.545 | 10.7% | 37.5% | 1.07× | 0.2240 | 0.018 | 0.0178 | — |
| B3 Logistic | company-agnostic | 0.4024 | 0.570 | 12.2% | 43.0% | 1.22× | 0.2236 | 0.020 | 0.0220 | 0.245 |
| B3 Logistic | company-aware | 0.5786 | 0.790 | 16.8% | 59.1% | 1.68× | 0.1678 | 0.264 | 0.0332 | 0.250 |
| **M1 GBDT (primary)** | **company-aware** | **0.5995** | **0.799** | **17.6%** | **62.1%** | **1.76×** | **0.1694** | **0.258** | **0.0516** | **0.285** |
| M1 GBDT | company-agnostic | 0.3959 | 0.563 | 11.9% | 41.9% | 1.19× | 0.2267 | 0.006 | 0.0425 | 0.215 |
| M1 GBDT | no ZIP | 0.5941 | 0.796 | 17.3% | 60.9% | 1.73× | 0.1700 | 0.255 | 0.0470 | 0.280 |
| M1 GBDT | no Tags | 0.5981 | 0.798 | 17.5% | 61.7% | 1.75× | 0.1700 | 0.255 | 0.0536 | 0.295 |
| M2 Fusion | structured + TF-IDF (narrative cohort) | 0.6386 | 0.853 | 23.6% | 68.6% | 2.36× | 0.1409 | 0.315 | 0.0287 | 0.415 |

Primary calibrated model (`M1_gbdt_company_aware` + isotonic): test PR-AUC **0.5957**, ROC-AUC **0.7985**, ECE equal-width **0.0217**, ECE equal-mass **0.0229**, Brier **0.1643**, Brier skill **0.2797**, threshold 0.34, precision/recall/F1 at threshold **0.550 / 0.920 / 0.688**. Uncalibrated test ECE was 0.0516; isotonic reduced equal-width ECE by **58.0%** relative.

### 5.1 G3 ML advantage (validation-only selection, paired group bootstrap, 1,000 resamples, seed 20251231)

| Gate | Comparison | Δ PR-AUC | 95% CI | Two-sided p | Holm p (m=4) | Result |
|---|---|---:|---|---:|---:|---|
| G3a | M1 aware vs B0 prevalence | **+0.2474** | [+0.2453, +0.2494] | 0.001998 | 0.007992 | **PASS** |
| G3b | M1 aware vs B1 empirical rule | **+0.2250** | [+0.2230, +0.2271] | 0.001998 | 0.007992 | **PASS** |
| G3 recall | Recall@top10% relative gain vs prevalence / rule | **+77.8% / +65.5%** | — | — | — | **PASS** |

G3 is **PASS** (n=492,916; 485,944 groups in bootstrap; all CIs exclude zero). Company identity is an intake feature only and never a public ranking; the company-agnostic M1 (PR-AUC 0.3959) is far weaker, showing how much of the structured signal is company/base-rate association.

## 6. Measured Test Results — Narrative Track (narrative binary cohort, n=38,035)

Test prevalence = 0.2900. Structured GBDT rows are the narrative cohort; TF-IDF and MiniLM are narrative-only models.

| Model | PR-AUC | ROC-AUC | Recall@top10% | Precision@top10% | Lift@top10% | Brier skill | ECE (eq-width) |
|---|---:|---:|---:|---:|---:|---:|---:|
| B0 prevalence (narrative) | 0.2900 | 0.500 | 9.8% | 28.4% | 0.98× | −0.030 | 0.0789 |
| B1 empirical rule (narrative) | 0.3706 | 0.639 | 13.1% | 37.9% | 1.31× | 0.054 | 0.0302 |
| B2 exact-hash lookup | 0.3706 | 0.639 | 13.1% | 37.9% | 1.31× | 0.054 | 0.0302 |
| B4 TF-IDF + logistic | **0.4880** | 0.721 | 19.9% | 57.7% | 1.99× | 0.120 | 0.0188 |
| M1 structured GBDT (company-agnostic) | 0.3732 | 0.636 | 13.3% | 38.5% | 1.33× | 0.031 | 0.0510 |
| M1 structured GBDT (company-aware) | 0.6386 | 0.846 | 23.7% | 68.7% | 2.37× | 0.288 | 0.0547 |
| **A1 MiniLM+logistic head (AI fallback)** | **0.4443 calibrated / 0.4522 raw** | **0.684** | **18.8%** | **54.5%** | **1.88×** | **0.081** | **0.0194** |
| A2 DistilBERT fine-tune | Not run (CPU timebox) | — | — | — | — | — | — |

B2 exact-hash has 0 known hashes on primary test by group-disjoint split design, so it collapses to the empirical rule baseline. TF-IDF used word-only features; char_wb was omitted for CPU/memory budget.

### 6.1 G4 AI contribution — **FAIL**

| Gate | Comparison | Δ PR-AUC | 95% CI | Two-sided p | Holm p (m=4) | Result |
|---|---|---:|---|---:|---:|---|
| G4a | MiniLM+head raw vs B4 TF-IDF (narrative) | **−0.0361** | [−0.0433, −0.0289] | 0.001998 | 0.007992 | **FAIL** (negative) |
| G4b | +LLM-extracted fields vs structured base | Not evaluated | — | — | 1.0 (placeholder, not significant) | **NOT EVALUATED** (underpowered; 150-row gold set << 1,000 required; no full-cohort LLM extraction) |

The MiniLM+logistic fallback is **worse than TF-IDF+logistic on the held-out narrative test** (MiniLM raw/uncalibrated PR-AUC 0.4521727, bootstrap resample mean 0.4522764; TF-IDF raw/uncalibrated 0.4880176, bootstrap resample mean 0.4883915; raw paired Δ −0.0361; calibrated MiniLM 0.4442559; no calibrated TF-IDF artifact is stored — same validation-selected isotonic calibration recomputed from saved scores gives 0.4808980, not used for the gate; paired delta CI entirely below zero). DistilBERT was not downloaded or run. G4 is reported **FAIL**; no narrative predictive AI advantage is claimed. The AI components remain assistive/experimental tooling (embeddings for similarity/clustering, MiniLM head as a disclosed fallback, local LLM extraction for cited evidence only; `/extract` is experimental/unreliable for real-model requests in the current CPU Docker environment — D-006: latest smoke 1/3 503 after 192.10 s, 2/3 slow 200 at 55.01 s and 32.50 s, p95 178.39 s, all above 30 s; G8 PARTIAL). G4b removal ablation is **not evaluated** and no structured+LLM model is claimed.

### 6.2 Calibration and selective prediction — G7 **PASS**

| Metric | Target (G7) | Measured (primary calibrated test) | Result |
|---|---|---|---|
| ECE equal-width (10 bins) | ≤ 0.05 or ≥30% relative reduction | **0.02167**; uncalibrated 0.05157; relative reduction **58.0%** | **PASS** |
| ECE equal-mass (10 bins) | Report | 0.02294 | Reported |
| Brier score / Brier skill | Skill > 0 | 0.16433 / **0.27968** | **PASS** |
| Calibration slope / intercept | Report (ideal 1 / 0) | 0.8732 / −0.0460 | Reported |
| Full-coverage error | Report | 0.28668 | Reported |
| Selective error @ 80% coverage | Report | 0.23868 | Reported |
| Relative selective-error improvement @ 80% | ≥ 15% | **16.74%** | **PASS** |
| Recall / precision / lift @ top 5% | Report | 0.0899 / 0.6334 / 1.80× | Reported |
| Recall / precision / lift @ top 10% | Report | 0.1763 / 0.6208 / 1.76× | Reported |
| Recall / precision / lift @ top 20% | Report | 0.3455 / 0.6083 / 1.73× | Reported |
| Reliability plot / risk–coverage curve | Saved | `web/public/data/aggregate.json` (curves embedded), `artifacts/curves/ml_curves.json`, `artifacts/metrics/calibration_bins.json` | Saved |

G7 is **PASS** on all four conditions (ECE, Brier skill, selective improvement, saved plots). Calibration remains validation-fitted only; slice-level calibration is not guaranteed.

### 6.3 Secondary temporal-all-December evaluation (reported separately; not primary)

MiniLM+head fallback on all December narrative rows including earlier-seen groups (n=56,138; prevalence 0.3170): PR-AUC **0.4560**, ROC-AUC 0.6737, recall@top10% 17.16%, precision@top10% 54.40%, lift 1.72×, Brier skill 0.0783, ECE equal-width 0.0120, threshold 0.26. This secondary cohort is not mixed with primary test metrics.

## 7. Ablations (all reported, including negative)

| ID | Comparison | Measured result | Status |
|---|---|---|---|
| A1 | Company-aware vs agnostic (M1 GBDT) | +0.2037 PR-AUC (0.5995 vs 0.3959); logistic +0.1761 | Reported; large company/base-rate association |
| A2 | M1 vs logistic / rule / prevalence (structured) | 0.5995 vs 0.5786 / 0.3745 / 0.3522; M1 vs logistic exploratory delta +0.0210 CI [+0.0189, +0.0231] | Reported |
| A3 | TF-IDF vs structured vs structured+text (narrative) | M2 fusion 0.6386 vs narrative GBDT aware 0.6386 vs narrative GBDT agnostic 0.3732 vs TF-IDF 0.4880 | Reported |
| A4 | MiniLM head added on narrative cohort | 0.4443 calibrated / 0.4522 raw vs TF-IDF 0.4880; delta −0.0361 (G4a) | **Negative** |
| A5 | Transformer contribution vs TF-IDF | Mode: `minilm_embeddings_plus_head_fallback`; delta vs TF-IDF −0.0438 (calibrated comparison); DistilBERT not run | **Negative / not run** |
| A6 | +LLM-extracted fields vs base structured | Not evaluated underpowered: 150 gold rows; required minimum 1,000; G4b not evaluated | **Not evaluated** |
| A7 | Exact-hash vs exact+MiniLM duplicate | F1 0.6667 → 0.9971; delta +0.3304; precision 0.9942 | **PASS** (G5) |
| A8 | Removal ablations of AI components | MiniLM removal delta vs TF-IDF +0.0438 in favor of TF-IDF; structured company removal delta −0.2037; LLM-field removal not evaluated | Reported with G4b gap |
| A9 | ZIP / Tags sensitivity | Remove ZIP −0.0054 PR-AUC; remove Tags −0.0014 PR-AUC | Reported |

## 8. Near-Duplicate Detection — G5 **PASS**

| Detector | Precision | Recall | F1 | Threshold (source) | Pairs n |
|---|---:|---:|---:|---|---:|
| Exact-hash only (test) | 1.0000 | 0.5000 | 0.6667 | hash equality | 360 (170 pos) |
| **Exact-hash + MiniLM hybrid (test)** | **0.9942** | **1.0000** | **0.9971** | 0.86 (validation-selected) | 360 (170 pos) |
| TF-IDF cosine baseline B5 (test) | 1.0000 | 1.0000 | 1.0000 | 0.58 (validation-selected) | 360 (170 pos) |
| **Delta hybrid − exact** | — | — | **+0.3304** (CI [+0.2690, +0.4035], p 0.001998) | — | — |

Validation: 230 pairs (110 positive); exact F1 0.6667; hybrid F1 at threshold 0.86 = 1.0000. Pair labels: 140 exact-normalized-hash-group positives, 140 template-equal-distinct-hash positives, 155 random-different-hash negatives, 155 same-product-issue-different-hash negatives per test/validation construction. Hybrid precision 0.9942 ≥ 0.85 and F1 delta +0.3304 ≥ +0.10 → **G5 PASS**. Note: TF-IDF cosine also achieved test F1 1.0000 on this pair set; hybrid remains advisory.

**Clusters (test narrative cohort, n=38,035):** 27,314 clusters; 1,629 clusters with ≥2 rows; largest 61; 25,685 singletons; 7,944 clustered rows; 31,063 unique hashes. Cluster agreement ARI vs reviewed test pairs = **0.4065** (moderate). Duplicate/template signals are advisory and **never auto-reject** a complaint.

## 9. LLM Evidence Extraction — G6 (gold set 150 narratives) — FAIL

Measured status: **FAIL** (2/6 gate checks met; `evaluate.py` requires all checks for PASS and ≥4 for PARTIAL). Full gold extraction completed on the held-out sample: 150/150 cases processed locally with Qwen2.5-1.5B-Instruct GGUF Q4_K_M (repo `Qwen/Qwen2.5-1.5B-Instruct-GGUF`, revision `91cad51170dc346986eccefdc2dd33a9da36ead9`, 1,117,320,736 bytes, SHA-256 `6a1a2eb6d15622bf3c96857206351ba97e1af16c30d7a74ee38970e434e9407e`; `llama-cpp-python` 0.3.2; JSON-mode, max input 1,500 tokens, max new 300, n_ctx 4096, temperature 0.0; 150 calls, wall time 14,085.4 s with 10 CPU threads). Source: `artifacts/metrics/gold.json`, `data/gold/gold_annotations.jsonl`, `artifacts/models/llm_gold_outputs.json`. The tracked annotation file's unscored `alleged_issue_summary` text is scrubbed with the demo PII redaction helper; the five scored fields (category, dates, amounts, companies, relief) and span fields are unchanged; no test-set tuning followed redaction.

| Criterion | Target | Measured (n=150) | Result |
|---|---|---:|---|
| Gold set size | 150–200 | 150 | PASS |
| JSON schema validity | ≥ 0.99 | **0.7133** (107/150 valid; 43 invalid) | **FAIL** |
| Field micro-F1 | ≥ 0.80 | **0.3207** (P 0.4430 / R 0.2513) | **FAIL** |
| Span grounding | ≥ 0.95 | **0.5084** | **FAIL** |
| Unsupported rate | ≤ 0.05 | **0.4916** | **FAIL** |
| Latency recorded | recorded | mean **93.70 s**, p50 **68.93 s**, p95 **223.21 s**, max **333.30 s** | PASS (recorded; slow on CPU) |

| Field (gold support) | Precision | Recall | F1 |
|---|---:|---:|---:|
| `alleged_issue_category` (150) | 0.4333 | 0.4333 | 0.4333 |
| `amounts` (113) | 0.9630 | 0.2301 | 0.3714 |
| `companies_mentioned` (77) | 0.2368 | 0.2338 | 0.2353 |
| `dates` (0; 31 model false positives) | 0.0000 | 0.0000 | 0.0000 |
| `relief_requested` (217) | 0.9688 | 0.1429 | 0.2490 |

**Annotation limitation (material):** gold labels were produced by a deterministic high-recall **rule reference annotator** over the same token-truncated narrative input, with builder spot-check only; there was **no second independent annotator** and no human double-annotation adjudication. Sample: test narrative binary cohort stratified by top-5 product group + other × length bin, seed 20251231; dates/amounts/companies/relief normalized and spans verified exact. This is not an independent human gold standard; the regex baseline below uses a different simpler keyword/regex extractor and is **not** independent gold evidence.

**Regex baseline on the same 150 cases (different extractor):** field micro-F1 **0.7609**, precision 0.9642, recall 0.6284; per-field F1: category 0.9133, amounts 0.5786, companies 0.8676, dates 0.0000, relief 0.6646. The deterministic baseline outperforms the 1.5B Q4 model on this annotation protocol; LLM fields are therefore excluded from decision features and the evidence view is marked experimental.

**Failure taxonomy (multi-label counts across 150 cases):** `missing_field` 107, `value_contradicts_span` 140, `ungrounded_span` 94, `extra_or_misread_value` 61, `invalid_json_or_schema` 43, `wrong_enum` 0, `timeout_or_refusal` 0. Redacted examples are saved in `artifacts/metrics/gold.json` (`failure_taxonomy.examples_redacted`).

**Disposition:** G6 is reported **FAIL** honestly; no test-set tuning was performed. LLM output is shown only as experimental, provenance-labelled evidence with verified-span highlighting and schema-failure examples; it never drives relief probabilities, adverse decisions, rankings, or eligibility. G4b (+LLM fields) remains not evaluated (150 < 1,000 pre-registered minimum; A6 `not_evaluated_underpowered`). API `/extract` is bounded (1,500 tokens, 45 s internal timeout) and may return a timeout on CPU; see build report for measured Docker `/extract` latency.

## 10. Per-Slice Evaluation and Robustness

Per-slice artifacts are saved in `artifacts/slices/`: `audit_*.csv` (audit slices), `slices_structured_test.csv` (structured test), `slices_narrative_ai_test.csv` (narrative AI), `slices_narrative_nonai_test.csv` (non-AI narrative), `split.csv`. The workbench Metrics view renders slice tables by dimension (product, company group, state, channel, tags, narrative length, redaction flag, duplicate flag, month, split), with n and positive rates; rows with n<30 are suppressed with a note. Slice results are reported in `docs/build-report.md`; they show substantial performance variation by company group and product and wide uncertainty for small slices. No company ranking, wrongdoing, or individual prediction is inferred from slice diagnostics.

## 11. Known Failure Modes and Limitations

- **Unverified allegations:** narratives are consumer claims; no finding of fact; company responses are company-reported; model outputs are associations only.
- **Proxy labels:** `relief` reflects company response categories in this snapshot; company policy, product mix, and reporting practices drive labels; not merit.
- **Selection bias:** narratives only 13.34% of rows and strongly product/channel-skewed (10.66% credit reporting → 56.53% debt or credit management; all Web-submitted); narrative models do not generalize to all complaints.
- **Duplicate/template noise:** 43.2% exact duplicate excess; templates can be legitimate; near-duplicate detection may false-positive/false-negative; never auto-reject; group-disjoint split avoids leakage but limits generalization to unseen templates.
- **Class/company/product skew:** credit reporting 89.5%, top-3 companies 86.4%; aggregate metrics are dominated by these slices; rare classes (monetary 0.5%, untimely 0.26%) underpowered; per-slice CIs wide/suppressed. Company-aware M1 relies heavily on company identity (company-agnostic PR-AUC 0.3959 vs 0.5995).
- **Temporal staleness:** historical Nov–Dec 2025 snapshot; live narratives removed Sep 2026; archive tail thin; no forecasting or current-period claim; concept drift unknown.
- **Calibration and selective risk:** calibration may degrade on slices/lengths/companies; ECE bin-count sensitive; low-confidence/abstention required where evidence is weak. Primary test ECE passes, but uncalibrated slice ECE can exceed thresholds.
- **Transformer/embedding limits:** MiniLM trained on general text; 256-token truncation may lose long-narrative evidence (max narrative 31,435 chars; median 773); DistilBERT not run; MiniLM+head fallback underperforms TF-IDF (G4 FAIL).
- **LLM extraction limits:** Qwen 1.5B can hallucinate, miss fields, misread dates/amounts, emit invalid JSON, or over-extract; span verification reduces but does not eliminate unsupported claims; gold set is 150 narratives with single-annotator rule-assisted reference labels; normalized matching rules introduce subjectivity; regex baseline may beat the LLM on structured fields. Measured G6 results and failure taxonomy are in §9.
- **Duplicate pair evaluation limits:** small pair sets (360 test / 230 validation), annotator subjectivity, threshold sensitivity; clusters advisory only; TF-IDF cosine also achieves 1.0 F1 on this pair set.
- **CPU latency/footprint:** local Qwen CPU extraction is slow; `/extract` latency p95 may exceed the 30 s target on 4 CPU cores; `/score` p95 and Docker verification measurements are in `docs/build-report.md` and `artifacts/metrics/verification.json`.
- **Privacy:** redaction imperfect; residual identifiers possible in source narratives; only redacted/truncated excerpts in demo; no raw narrative logs; no re-identification.
- **Small-sample/statistical limits:** bootstrap reflects sampling uncertainty on available groups; slice/small-cohort comparisons underpowered; no significance claims without CIs/Holm; G4b not evaluated.
- **Benchmark staleness/scope:** this is an offline historical benchmark workbench; not production-ready, not a regulatory tool, not live monitoring.

## 12. Governance, Safety, and Responsible Use

- Human-in-the-loop only: outputs are assistive probabilities, risk bands, duplicate warnings, and evidence spans — never decisions, rankings, legal/merit conclusions, or auto-rejection.
- No company wrongdoing/ranking claims; company slices are aggregate diagnostics only.
- No direct identifiers in demo; narratives truncated/redacted (≤700 chars); no raw data/model binaries committed; no raw narrative logs; no persistence of user narratives.
- No external APIs/paid keys; local offline models; bounded API inputs; strict schema/span verification; failure/negative results reported.
- Data vintage banner + non-claim disclaimer in UI/API/docs; CFPB attribution, no CFPB endorsement implied.
- All gate statuses (G1–G9) and measured results are recorded in `artifacts/gates.json`, `docs/build-report.md`, and verified independently by QA in `docs/qa-report.md` (when completed).
- See [`responsible-use.md`](responsible-use.md) for binding rules.

## 13. Non-Claims

- Not legal advice; not a determination of complaint merit, liability, or company wrongdoing.
- Not a company ranking or public shaming tool.
- Not a production complaint-handling system or live monitoring service.
- Not validated for consequential decisions about individuals.
- No claim of current/complete CFPB narrative coverage; snapshot is historical and selectively published.
- No fabricated metrics; all reported values are from saved artifacts, and failed/negative gates are disclosed.

## 14. Citation and Attribution

- Data: U.S. Consumer Financial Protection Bureau, Consumer Complaint Database and FOIA Consumer Complaint Database Narratives Archive (public data; see CFPB data-use page). Snapshot: Nov–Dec 2025 FOIA export, SHA-256 `44fd05c01c9e90ae1abd6e0659898ec7362e7a6a53740e6b18a8d0a0ff3749e7`. No CFPB endorsement implied.
- Models: `sentence-transformers/all-MiniLM-L6-v2` (Apache-2.0, revision `1110a243fdf4706b3f48f1d95db1a4f5529b4d41`), `Qwen/Qwen2.5-1.5B-Instruct` GGUF Q4_K_M (Apache-2.0, base revision `989aa7980e4cf806f80c7fef2b1adb7bc71aa306`, GGUF revision `91cad51170dc346986eccefdc2dd33a9da36ead9`); DistilBERT not downloaded/not run. See `../NOTICE.md` and `../licenses/ledger.json` for notices, pinned checksums, and the full dependency ledger.
