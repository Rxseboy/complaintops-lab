# ComplaintOps Lab — Product Requirements Document

| Field | Value |
|---|---|
| Product | ComplaintOps Lab (`complaintops-lab`) |
| Document status | Specification phase — build-ready; no implementation, training, or measured metrics yet |
| Version | 1.0 |
| Date | 2026-12-30 |
| Source | Factory research round 005 (`round-005.md`); weighted score 4.55 / 5.00 |
| Primary data | CFPB FOIA Consumer Complaint Database Narratives Archive, Nov–Dec 2025 export `[S7]` |
| License (code) | MIT |

> **Evidence labels used in this document.** *Verified* means confirmed in the round-005 research on 2026-12-30. *Planned* or *hypothesis* means a build-phase intention, never an achieved result. Every gate in [`evaluation-plan.md`](evaluation-plan.md) starts **OPEN**.

## 1. Problem

Consumer-finance complaint operations teams must read, classify, route, investigate, and respond to large volumes of complaints under regulatory and reputational scrutiny. The verified scale and context:

- The CFPB 2025 Consumer Response Annual Report reports **6,635,400 complaints in 2025**, **5,984,100 (90%) sent to companies**, **4,000+ companies**, **5,806,800 (88%) in credit/consumer reporting**, **99.6% timely responses**, and **3,187,900 complaints in 2024**; it also discusses LLM/AI agents complicating complaint intake `[S10]`.
- The UK Financial Ombudsman Service reported (27 March 2026) that consumers use generative AI to draft complaints, and that in a small sample up to a third of responses to initial assessments appeared generated or heavily AI-assisted; firms are beginning to use AI for triage, routing, and sentiment analysis `[S11]`.
- The CFPB live public database removed complaint narratives in **Release 24 (September 2026)** `[S5]`. Narrative access today is a **frozen FOIA archive** covering complaints received 2011-12-01 through 2026-08-14 `[S6]`, and its late tail is thin: the August 2026 export has 667,140 rows but only **1 non-empty narrative** `[S8]`.
- The pinned Nov–Dec 2025 FOIA export `[S7]` contains **1,009,132 rows**, **134,641 published narratives (13.34%)**, **76,524 distinct exact narratives**, **58,117 duplicate excess occurrences (43.2%)**, a single template repeated **3,452 times**, and **2,345 companies**; credit reporting is **89.5%** of rows and the three national credit bureaus are **86.4%**.

The operational question is **not** "write a chatbot that answers complaints." It is:

> Given limited human review capacity, which complaints should be reviewed first, which narratives repeat known templates or clusters, what structured evidence does each narrative contain, and how reliable is the model's probability under heavy skew, duplicate noise, and temporal drift?

ComplaintOps Lab is an **offline historical-benchmark workbench** that answers that question with three load-bearing pillars:

1. **Data Science (DS):** reproducible audit of a pinned CFPB snapshot — exact counts, narrative-coverage selection bias, skew/concentration, exact/normalized duplicate analysis, PII/redaction scan, and leakage-safe chronological duplicate-group-disjoint splits.
2. **Machine Learning (ML):** prevalence, rule, exact-hash, logistic, TF-IDF + logistic, and GBDT baselines/models for calibrated **relief-risk** triage, evaluated with PR-AUC/ROC-AUC, recall/precision at top 10% review capacity, calibration, selective error, slices, bootstrap CIs, and ablations.
3. **Modern AI:** MiniLM embeddings for near-duplicate/template clustering and representation; a fine-tuned DistilBERT narrative risk model (or a MiniLM + head fallback if the CPU budget fails); and a bounded local quantized Qwen2.5-1.5B-Instruct extractor that emits schema-constrained structured evidence with **exact narrative spans**, evaluated against a rule-assisted single-annotator gold set (`builder_rule_assisted_single_annotator`, builder spot-check only; no independent human annotation — D-002) and a regex baseline. `/extract` is experimental/unreliable for real-model requests in the current CPU Docker environment (D-006).

### 1.1 Non-claims

ComplaintOps Lab does **not** determine complaint merit, legal liability, company wrongdoing, or future company behavior. `Company response to consumer` is a company-reported outcome label. A high predicted probability means "historically associated with a relief-type response in this snapshot," not "meritorious" or "legally valid." All outputs are decision-support artifacts for human review.

## 2. Target Users and Personas

| Persona | Primary job to be done | What ComplaintOps provides | Success signal for this user |
|---|---|---|---|
| **Complaint-operations lead** | Allocate limited reviewers to the highest-priority cases; monitor service quality and backlog shape. | Calibrated relief-risk queue, risk-coverage and review-budget curves, risk bands, slice metrics, workload/coverage summaries. | Can pick a top-10% review queue and see measured recall, precision, lift, and calibration with CIs. |
| **Complaint intake / QA analyst** | Detect template, duplicate, or malformed narratives; check whether taxonomy fields match narrative content. | Exact/near-duplicate flags, template cluster views, evidence cards with highlighted spans, schema/grounding badges. | Can inspect duplicate/excess stats and evidence citations in a redacted demo without auto-rejecting anything. |
| **Compliance / model-risk reviewer** | Understand data vintage, selection bias, label meaning, calibration, privacy controls, and failure modes before any pilot. | Data card, model card, audit manifest, calibration report, responsible-use statement, license ledger, explicit non-claims. | Can verify every claim against artifacts and see negative results and slice gaps. |
| **Product / ops engineer** | Evaluate a bounded offline API and static workbench for local, private deployment. | FastAPI endpoints with schema validation and caps, Docker Compose CPU stack, static GitHub Pages demo, acceptance evidence. | Can run `docker compose` offline, call `/score` and `/extract` within latency budgets, and inspect `/audit`. |
| **Portfolio reviewers** (Data Analyst, Data Scientist, AI Engineer, Data Engineer) | Assess end-to-end DS + ML + AI engineering skill on public-sector/fintech operations data. | Reproducible pipeline, leakage-safe evaluation, calibrated models, transformer + local LLM evaluation, static UI, Docker stack, docs. | Can read the docs, rerun the pipeline, and inspect evidence without trusting prose. |

## 3. End-to-End Workflow

```mermaid
flowchart TD
    A["CFPB FOIA Nov-Dec 2025 ZIP (S7)<br/>+ optional live structured CSV (S3)"] --> B["W1 Fetch + verify<br/>allowlist, byte size, SHA-256, manifest"]
    B --> C["W1 Audit<br/>schema, exact counts, selection bias,<br/>duplicates, PII/redaction"]
    C --> D["W1 Split manifest<br/>chronological + narrative-hash group<br/>(no group crosses splits)"]
    D --> E["W2 Structured ML<br/>prevalence, rule, logistic, GBDT,<br/>calibration, slices"]
    D --> F["W2/W3 Narrative ML + AI<br/>TF-IDF, MiniLM, DistilBERT<br/>or MiniLM+head"]
    D --> G["W3 Local LLM extraction<br/>schema JSON + exact spans<br/>+ 150-200 gold set"]
    E --> H["W3 Evaluation pack<br/>metrics, CIs, calibration,<br/>risk-coverage, ablations, errors"]
    F --> H
    G --> H
    H --> I["W4 Static Pages workbench<br/>precomputed redacted JSON"]
    H --> J["W5 Docker CPU API + Nginx UI<br/>bounded /score /similar /extract"]
    I --> K["W6 QA, license/PII audit,<br/>offline + Playwright smoke, release"]
    J --> K
```

Operational workflow in words:

1. **Ingest and prove provenance (W1).** Fetch the allowlisted ZIP to a cache outside the repo; verify byte size 63,867,562 and SHA-256 `44fd05c01c9e90ae1abd6e0659898ec7362e7a6a53740e6b18a8d0a0ff3749e7`; fail closed on mismatch; record URL, headers, hash, timestamp, and pipeline commit in the manifest.
2. **Audit the data (W1).** Reproduce every verified snapshot count, quantify narrative coverage by product, company/product/state/tag skew, exact and normalized duplicate excess, redaction/PII markers, and cohort label counts. Emit audit JSON and charts.
3. **Build leakage-safe splits (W1).** Normalize narrative text (NFKC, lowercase, whitespace collapse), hash with SHA-256, group rows by hash, assign each group to train/validation/test by the group's earliest `Date received` (Nov 1–15 / Nov 16–30 / Dec 1–31), and assert zero group overlap. Calibration and thresholds use validation only; test is scored once.
4. **Model relief risk (W2).** Fit baselines and models on structured intake fields and narrative text, in company-aware and company-agnostic variants. Exclude post-outcome fields. Calibrate on validation, choose triage threshold on validation, evaluate on primary group-disjoint test and secondary temporal-all December cohort.
5. **Apply AI components (W2/W3).** Compute MiniLM embeddings for narrative clustering/representation; validate a hybrid exact-hash + MiniLM near-duplicate detector on reviewed pairs; fine-tune DistilBERT (or use MiniLM + head fallback) for narrative risk; run Qwen extraction on the gold set and demo slice; verify spans and schema; run ablations.
6. **Evaluate and report honestly (W3).** Save metrics, CIs, slice tables, calibration and risk-coverage curves, error gallery, ablation table, and gate status (PASS/FAIL/PARTIAL) with negative results reported.
7. **Deliver two surfaces (W4/W5).** Static GitHub Pages workbench with precomputed redacted cases (80–120) and no backend/network; local CPU-only Docker stack (`web` Nginx port 8080, `api` FastAPI port 8000, optional `builder` profile).
8. **Verify and release (W6).** QA runs tests, lint/typecheck, offline smoke, Playwright, PII/license audits, and gate verification; release `v1.0.0` with reports.

## 4. Enterprise Business Case (Cited, No Invented ROI)

Business value rests on documented volume, noise, audit, and privacy signals — not on fabricated savings percentages:

| Driver | Verified evidence | Product implication |
|---|---|---|
| Volume and SLA pressure | 6,635,400 complaints in 2025; 5,984,100 (90%) sent to companies; 4,000+ companies; 99.6% timely responses; volume roughly doubled from 3,187,900 in 2024 `[S10]`. | Triage must prioritize limited human reviewers and report workload/recall tradeoffs, not just accuracy. |
| Duplicate/template and AI-assisted noise | 58,117 exact duplicate excess narrative occurrences (43.2%); one template repeated 3,452 times; FOS (2026) reports AI-drafted complaints and AI-assisted responses `[S7][S11]`. | Duplicate/template detection and group-disjoint evaluation are first-class features; never auto-reject templated complaints. |
| Provenance and auditability | Live DB narratives removed Sep 2026 `[S5]`; FOIA archive ends 2026-08-14 `[S6]`; Aug 2026 export has 1 narrative in 667,140 rows `[S8]`. | Pin snapshots with checksums; show data-vintage banners; never claim live narrative coverage. |
| Local/private evaluation | Complaint narratives are sensitive consumer text; collected models and data are public and run locally on CPU; no paid APIs or cloud keys required. | Offline CPU Docker stack and static Pages demo demonstrate deployment without external egress. |
| Evidence-grounded automation | Small local LLMs can hallucinate; regulated complaint handling needs citations and human review. | Constrained JSON schema, exact span verification, gold-set evaluation, human-in-the-loop labels, no automated decisions. |

**What is not claimed:** cost savings, FTE reductions, revenue lift, regulatory approval, or production readiness. Any ROI claim is out of scope until an organization runs its own controlled pilot; this project delivers a benchmark workbench and measured technical evidence only.

## 5. Scope

### 5.1 In scope

- Pinned CFPB FOIA Nov–Dec 2025 narrative snapshot `[S7]` with allowlisted fetch, byte/SHA-256 verification, manifest, and fail-closed behavior.
- DS audit: exact verified counts, schema validation, narrative coverage and selection-bias analysis, company/product/state/tag concentration, exact/normalized duplicate analysis, PII/redaction scan, narrative length statistics, cohort/label counts.
- Chronological duplicate-group-disjoint split manifest (train Nov 1–15, validation Nov 16–30, test Dec 1–31) plus secondary temporal-all December evaluation.
- Structured and narrative ML: prevalence, structured empirical-rule, exact-hash lookup, logistic regression, TF-IDF + logistic, GBDT (LightGBM or HistGradientBoosting); company-aware and company-agnostic variants; validation-only calibration; top-decile / risk-coverage triage; slices; paired group bootstrap CIs; Holm correction; ablations.
- AI: MiniLM embeddings and near-duplicate/template clustering; fine-tuned DistilBERT narrative classifier or MiniLM + head fallback; local quantized Qwen2.5-1.5B-Instruct schema-constrained evidence extraction with exact spans, gold-set annotation/evaluation (150–200 narratives), regex baseline, failure taxonomy, and ablation.
- Evaluation artifacts: metrics, slice tables, calibration/reliability, risk-coverage, ablations, error gallery, gold-set results, gate report.
- Static GitHub Pages workbench (precomputed redacted JSON, 80–120 demo cases, <20 MB gzipped, no backend/network) with six views: Triage Workbench, Evidence Card, Duplicate/Template Inspector, Metrics & Calibration, Error Gallery, Data & Model Card.
- Local CPU-only Docker Compose stack (`web` Nginx 8080, `api` FastAPI 8000, optional `builder` profile) with offline flags, baked pinned model snapshots, read-only mounts, non-root runtime, endpoints and limits defined in [`deployment-plan.md`](deployment-plan.md).
- Docs: PRD, architecture, data card, evaluation plan, deployment plan, acceptance checklist, program plan, model card, responsible use, build/ship reports, NOTICE/license ledger.

### 5.2 Non-goals

- **No live complaint monitoring, streaming, alerting, or full historical crawl** of the CFPB database or archive beyond the pinned snapshot (plus optional separately labeled fallback/structured track).
- **No company wrongdoing, merit, liability, or legal conclusions; no company ranking or public shaming.** Company names appear only as historical public fields and aggregate slices; no per-company rank leaderboard.
- **No automated adverse decisions**, no auto-rejection of complaints (including duplicate/template flags), no automated responses, no "decision" output.
- **No hosted LLM, paid APIs, external inference, or required credentials/API keys**; no sending complaint text to external services.
- **No production PII**; no direct identifiers in demo/fixtures; no re-identification; no raw narrative logs; no committing full raw data or model binaries.
- **No prompt-injection/LLM-security/guardrail/red-team/safety-classifier work.**
- **No health, biomedical, clinical, or protein content.**
- **No e-commerce search relevance, query-product ranking, or reranking.**
- **No forecasting or time-series prediction as the task.**
- **No generic chatbot/RAG wrapper**; LLM is a bounded evaluated extractor, not the product.
- **No mobile app, user accounts, persistence of user-submitted narratives, or multi-tenant service.**
- **No claims of production readiness, regulatory compliance certification, or CFPB endorsement.**

## 6. Functional Requirements

| ID | Requirement | Priority | Verification |
|---|---|---|---|
| FR-01 | Fetch the pinned snapshot from an allowlist only; verify exact byte size and SHA-256; fail closed on mismatch; write manifest with URL, size, hash, timestamp, commit, tool versions. | Must | G1; fetch test with tampered/missing inputs |
| FR-02 | Parse the 16-field FOIA CSV schema; validate required columns, row count 1,009,132, date range 2025-11-01..2025-12-31; normalize types and missing values. | Must | G1; schema unit tests |
| FR-03 | Run DS audit reproducing all verified counts in [`data-card.md`](data-card.md): rows, month rows, narratives, distinct/excess duplicates, max repeat, `XXXX` count, length stats, products/companies/states/tags/channels/responses. | Must | G2; audit JSON diff against pinned expected values |
| FR-04 | Analyze and report selection bias (narrative coverage by product 10.66%–56.53%; money transfer 55.13%, prepaid card 56.00%; all narratives Web), concentration (top products/companies/states), and redaction/PII markers. | Must | G2; saved tables/plots |
| FR-05 | Generate chronological duplicate-group-disjoint split assignments and assert zero narrative-hash group overlap; also record raw date buckets (244,131 / 252,527 / 512,474) and final split counts. | Must | G1; leakage assertion tests |
| FR-06 | Build feature sets strictly from intake fields; exclude `Company response to consumer`, `Timely response?`, `Date sent to company`, `Company public response`, `Complaint ID`; compute any historical encodings from train folds only. | Must | G1/G3; feature-list test and leakage guard |
| FR-07 | Implement baselines: majority/prevalence, structured empirical-rule (smoothed train-only Product+Issue historical relief rate), exact-hash lookup, structured logistic regression, TF-IDF + logistic, TF-IDF cosine near-duplicate baseline. | Must | G3; baseline artifacts |
| FR-08 | Train structured GBDT (LightGBM or HistGradientBoosting) in company-aware and company-agnostic variants; tune on validation only; produce calibrated relief probabilities, risk bands, and triage queue. | Must | G3/G7; metric artifacts |
| FR-09 | Calibrate probabilities on validation only (Platt/isotonic/temperature as appropriate); compute ECE (equal-width and equal-mass), Brier, Brier skill, calibration slope/intercept, reliability curves; choose triage threshold on validation only. | Must | G7; calibration artifacts |
| FR-10 | Evaluate primary test once; report PR-AUC, ROC-AUC, precision/recall/lift@top 10%, F1 at validation-selected threshold, ECE/Brier, risk-coverage, selective error at 80% coverage, and secondary temporal-all Dec results separately. | Must | G3/G7; metrics JSON and report |
| FR-11 | Compute group-level paired bootstrap 95% CIs (1,000 resamples, fixed seed) and Holm-adjusted p-values for pre-registered primary comparisons; report slice tables with n and CIs, suppressing n<30 with a note. | Must | Evaluation artifact checks |
| FR-12 | Run pre-registered ablations (structured-only, structured+TF-IDF, +MiniLM embeddings, +DistilBERT/MiniLM+head, +LLM fields, with/without company) and report deltas including negatives. | Must | G4; ablation table |
| FR-13 | Compute MiniLM embeddings for narrative clustering/representation; build near-duplicate detector combining exact hash + cosine similarity; tune threshold on validation pairs; evaluate on rule-assisted single-annotator reviewed pairs, not independent human-reviewed pairs (D-002; precision ≥0.85 target, F1 +0.10 target). | Must | G5; pair dataset and cluster artifacts |
| FR-14 | Fine-tune DistilBERT base-uncased on CPU with bounded subset/epochs for narrative risk, or use MiniLM + head fallback if CPU budget exceeded; record which path ran and why. | Must | G4; model card entry |
| FR-15 | Implement local quantized Qwen2.5-1.5B-Instruct extraction with fixed JSON schema fields (`alleged_issue_summary`, `alleged_issue_category`, `dates`, `amounts`, `companies_mentioned`, `relief_requested`, optional `chronology`, `evidence_spans`); validate schema and reject/repair any span not an exact substring (whitespace-normalized only). | Must | G6; unit tests and gold evaluation |
| FR-16 | Annotate a 150–200 narrative gold set sampled from the test cohort across products/lengths/duplicate flags; evaluate field-level micro-F1 (per-field reported), schema validity, span grounding, unsupported rate, latency p50/p95 against regex baseline; publish failure taxonomy. | Must | G6; gold JSON + metrics |
| FR-17 | Build static workbench (Vite + TS/React) exporting precomputed redacted JSON for 80–120 demo cases and aggregate metrics; six views; no backend, external network, fonts, trackers, or analytics; bundle <20 MB gzipped; offline and keyboard accessible. | Must | G8; build size check + Playwright |
| FR-18 | Build CPU-only Docker Compose stack (`web` Nginx 8080, `api` FastAPI 8000, optional `builder` profile) with offline flags, baked pinned models/artifacts, read-only mounts, non-root; endpoints `/health`, `/model-info`, `/complaints`, `/complaint/{id}`, `/score`, `/similar`, `/extract`, `/metrics`, `/audit` per contract. | Must | G8; compose smoke + endpoint tests |
| FR-19 | Enforce API input validation and cap leaks: narrative ≤8,000 chars, `/extract` bounded ≤1,500 tokens, `/similar` k ≤10, reject unknown/post-outcome fields, 4xx errors without stack traces, timeouts, concurrency limits, CORS limited to local web origin, no raw narrative logs, no persistence. | Must | G8/G9; contract and security tests |
| FR-20 | Provide governance artifacts: README, NOTICE/license ledger, data/model cards, responsible-use rules, acceptance evidence, program plan, build/ship/QA reports; PII-redaction and license audits; data-vintage and non-claim banners in UI/API/docs. | Must | G9 |

## 7. Non-Functional Requirements

| ID | Requirement | Target / verification |
|---|---|---|
| NFR-01 Reproducibility | Deterministic seeds, pinned dependency lockfiles (`uv.lock`, `package-lock.json`), pinned model revisions and data checksums; one-command offline pipeline from fetch to evaluation artifacts. | Clean-checkout setup and pipeline rerun produce matching checksums/metrics within documented nondeterminism (none expected on CPU). |
| NFR-02 Offline runtime | API/web/image runtime needs no outbound network; `HF_HUB_OFFLINE=1`, `TRANSFORMERS_OFFLINE=1`, `TOKENIZERS_PARALLELISM=false`; no runtime downloads. | Offline smoke with network disabled passes (G8). |
| NFR-03 Performance | `/score` p95 ≤ 2 s on 4 CPU cores; `/extract` p95 ≤ 30 s for ≤1,500-token narrative (CPU). | Recorded in build report with hardware class (G8). |
| NFR-04 Footprint | Static demo <20 MB gzipped; Docker API image target <6 GB with quantized LLM (measure actual); build disk budget 8–12 GB free; RAM 8 GB min / 16 GB recommended. | Measured sizes recorded in build report. |
| NFR-05 Privacy | No direct identifiers in demo/fixtures; narratives truncated/redacted in demo (≤700 chars); no raw narrative logs; no re-identification; no user-submitted narrative persistence; full raw data never committed. | PII/redaction audit and QA review (G9). |
| NFR-06 Security | Non-root containers; read-only model/artifact mounts; strict Pydantic schemas; no arbitrary URL/file fetch; no pickle/untrusted deserialization; safe model formats (`safetensors`, GGUF, JSON); no secrets in repo; CORS restricted; standard error envelopes. | Secret scan + contract/security tests + QA (G8/G9). |
| NFR-07 Licensing | Verified permissive licenses only (CFPB public data terms; Apache-2.0/MIT models); NOTICE/license ledger complete; no unverified datasets/models. | License audit (G9). |
| NFR-08 Accessibility | WCAG 2.2 AA target: semantic landmarks/headings, keyboard-navigable filters/list/detail, visible focus, color-independent risk badges (text labels), contrast, mobile layout, reduced-motion support, no hover-only interaction. | Playwright + manual keyboard smoke + accessibility checks (G8). |
| NFR-09 Maintainability | Typed Python and TypeScript, lint/format/typecheck, modular boundaries, no dead code; docs match implementation and artifacts. | CI lint/typecheck/tests; QA review. |
| NFR-10 Honesty | Every measured claim traceable to saved artifacts/logs; planned items labeled; negative results and gate failures published; no company ranking/merit claims. | Gate report + acceptance evidence (G9). |

## 8. KPIs and Success Metrics

All metrics below are **planned**; gates are **OPEN** until build/QA evidence exists.

| Area | KPI | Planned target / gate |
|---|---|---|
| Data/reproducibility | Snapshot integrity; exact audit match; zero group leakage; no post-outcome features | G1 pass |
| DS audit | Audit artifacts for selection bias, duplicates, PII/redaction, slices, concentration | G2 pass |
| Triage ML | Test PR-AUC ≥ +0.03 over prevalence and rule baselines with CI > 0 and Holm p <0.05; recall@top 10% ≥ +10% relative vs baseline where defined | G3 |
| AI contribution | Narrative PR-AUC ≥ +0.02 over TF-IDF+logistic (CI > 0) OR structured PR-AUC ≥ +0.01 with LLM fields (CI > 0); removal ablations reported | G4 |
| Near-duplicate AI | Hybrid exact+MiniLM pair F1 ≥ +0.10 over exact-hash-only with precision ≥0.85 | G5 |
| LLM extraction | Schema validity ≥99%; field micro-F1 ≥0.80; span grounding ≥95%; unsupported ≤5% on 150–200 gold set; latency recorded | G6 |
| Calibration/selective | ECE ≤0.05 or ≥30% relative ECE reduction; Brier skill >0; ≥15% relative selective-error improvement at 80% coverage | G7 |
| Demo/Docker | Static <20 MB gz, offline, Playwright pass; Compose healthy; `/score` p95 ≤2 s; `/extract` p95 ≤30 s on 4 CPU cores | G8 |
| Governance | Cards, licenses, PII audit, no secrets, non-claims, negative results, data vintage documented | G9 |
| Slice robustness | Per-product/company/state/tag/length/duplicate/month/split tables with n and CIs; worst-slice reported; n<30 suppressed with note | Evaluation report |

## 9. Assumptions and Risks

**Assumptions**

- The pinned snapshot remains downloadable at its allowlisted URL with the verified size/hash; if not, the documented fallback `[S9]` (Jan–Feb 2026, 36,832,036 bytes) is used only after re-audit and explicit relabeling, or the build stops with a blocker.
- Models remain available at pinned revisions with Apache-2.0/MIT licenses (`all-MiniLM-L6-v2`, `distilbert-base-uncased`, `Qwen2.5-1.5B-Instruct`; optional `bge-small-en-v1.5`).
- A 4–8 core CPU machine with 8–16 GB RAM can complete bounded DistilBERT training and Qwen extraction on the gold/demo slices within the W3 timebox.
- `Company response to consumer` remains a usable proxy label for historical relief response, not for merit.
- A single builder-annotated gold set of 150–200 narratives is sufficient for field-level evaluation with documented single-annotator limits.

**Top risks** (full register and mitigations in [`program-plan.md`](program-plan.md)): data vintage/archive thinning; narrative selection bias; duplicate/template and AI-generated noise; class/company imbalance; label leakage; LLM hallucination/ungrounded spans; PII in narratives; unclear SPDX status of CFPB data; CPU/model footprint; unfair slice performance; misleading demo; scope creep; build stall on heavy AI.

## 10. Measurable Acceptance Criteria

The project is accepted only when evidence in the repo proves each item in [`acceptance.md`](acceptance.md):

- **G1–G9** have explicit measured status (`PASS`, `FAIL`, or `PARTIAL` with exact shortfall) in the gate report; all begin **OPEN** and no threshold is silently weakened.
- Every Definition of Done item (business/program, engineering quality, AI/DS quality, product/UX, deploy/publish, independent QA, program hygiene) maps to commands, artifacts, or verified URLs; QA writes `docs/qa-report.md` with verdict and evidence.
- `pytest`/lint/typecheck/CI pass; Docker Compose CPU stack and static Pages workbench pass offline and Playwright smoke; license/PII/secret audits pass.
- Known failures and negative ablations are published; no invented metrics, no company wrongdoing/ranking/merit claims, no automated decisions.

## 11. Owner-Directive Compliance

| Directive | ComplaintOps Lab compliance | Status |
|---|---|---|
| Real business/enterprise/public-sector operations data | CFPB Consumer Complaint Database + FOIA narrative archive: verified 1,009,132 rows, 134,641 narratives, 2,345 companies; CFPB 2025 annual report scale context `[S7][S10]`. | PASS (verified snapshot facts) |
| Genuinely combine Data Science + Machine Learning + AI as load-bearing pillars | DS: audit, selection bias, duplicates, PII, leakage-safe splits, slices. ML: baselines + logistic + GBDT + calibration + triage. AI: MiniLM embeddings/clustering, DistilBERT/MiniLM+head risk model, local Qwen extraction; each evaluated with ablations and gates (G3–G6). | PASS (design); empirically verified at build gates |
| Distinct from QueryScope and all skipped projects | Complaint triage/evidence on CFPB; no search relevance/ESCI, no forecasting, no protein/health, no prompt-security/guardrails. | PASS |
| No prompt/LLM-security or guardrail topic | LLM is a schema-constrained evidence extractor with span verification; no attack/defense or safety-classifier task. | PASS |
| No health/bio/clinical content | Consumer-finance complaints only. | PASS |
| No e-commerce search relevance repeat | No query-product ranking or reranking. | PASS |
| No repeats of `prompt-firewall-lab`, `freshshelf-lab`, `protein-effect-lab`, `queryscope-lab` | Distinct problem, dataset, labels, and evaluation; documented in [`architecture.md`](architecture.md) and data card. | PASS |
| Offline historical-benchmark workbench; no live monitoring/company claims/legal conclusions/automated adverse decisions | Explicit scope/non-goals above; responsible-use rules; human-in-the-loop labeling; static precomputed demo; bounded API. | PASS (design); verified at build/QA |
| Public data, no login/paid keys; CPU-only; Docker + static Pages | CFPB direct downloads; Apache-2.0/MIT models; CPU pipeline; Compose + GitHub Pages plan. | PASS (planned); verified at G8 |
| No fabricated results | All verified counts trace to round-005 download; all model metrics/gates labeled planned/OPEN. | PASS |

## 12. Deliverables

- Docs: `prd.md`, `architecture.md`, `data-card.md`, `evaluation-plan.md`, `deployment-plan.md`, `acceptance.md`, `program-plan.md`, `model-card.md`, `responsible-use.md`, plus build/ship/QA reports in build phase.
- Pipeline: `scripts/fetch_assets.py`, `audit_dataset.py`, `build_features.py`, `duplicate_clusters.py`, `train_baselines.py`, `train_risk.py`, `build_embeddings.py`, `train_transformer.py`, `run_llm_extraction.py`, `evaluate.py`, `export_demo_data.py`.
- Package/UI: `src/complaintops/` Python package; `web/` Vite + TypeScript + React static workbench.
- Delivery: `docker/`, `docker-compose.yml`, `.github/workflows/ci.yml`, static Pages build, release `v1.0.0`, redacted fixture, manifest, NOTICE/license ledger, screenshots/evidence.

## 13. Glossary

- **Relief label (`relief`)**: binary target = 1 for `Closed with monetary relief` or `Closed with non-monetary relief`; 0 for `Closed with explanation`; `Untimely response` and `In progress` excluded from the primary binary and reported separately.
- **Narrative cohort**: rows with a non-empty `Consumer complaint narrative` (134,641); primary binary narrative cohort 133,948 after excluding 693 untimely rows.
- **All-complaint cohort**: rows usable for the structured track; primary binary labeled cohort 1,006,550.
- **Narrative hash group**: all rows sharing `sha256` of the normalized narrative (non-empty) or `complaint_id` for empty narratives; used for duplicate-disjoint splitting.
- **Near-duplicate**: distinct narrative hashes whose MiniLM embedding cosine similarity exceeds a threshold tuned on validation pairs; exact duplicates share a hash.
- **Top-10% triage queue**: the highest-risk 10% of a scored cohort, used to compute recall/precision/lift at a fixed review budget.
- **ECE**: expected calibration error over 10 equal-width or 10 equal-mass probability bins.
- **Selective error at 80% coverage**: error rate on the 80% most-confident predictions.
- **Gate G1–G9**: pre-registered acceptance tests in [`evaluation-plan.md`](evaluation-plan.md).

## Sources

- `[S1]` CFPB Consumer Complaint Database: https://www.consumerfinance.gov/data-research/consumer-complaints/
- `[S2]` CFPB complaint data use: https://www.consumerfinance.gov/complaint/data-use/
- `[S3]` CFPB bulk CSV: https://files.consumerfinance.gov/ccdb/complaints.csv.zip
- `[S5]` CFPB release notes: https://cfpb.github.io/api/ccdb/release-notes.html
- `[S6]` CFPB FOIA narrative archive: https://www.consumerfinance.gov/foia-requests/foia-electronic-reading-room/cfpb-consumer-complaint-database-narratives-archive/
- `[S7]` Pinned Nov–Dec 2025 ZIP: https://files.consumerfinance.gov/f/documents/CCDB_Export_14_November_2025_through_December_2025.zip
- `[S8]` Aug 2026 ZIP: https://files.consumerfinance.gov/f/documents/CCDB_Export_21_August_2026.zip
- `[S9]` Jan–Feb 2026 ZIP: https://files.consumerfinance.gov/f/documents/CCDB_Export_15_January_2026_through_February_2026.zip
- `[S10]` CFPB 2025 Consumer Response Annual Report: https://files.consumerfinance.gov/f/documents/cfpb_2025-cr-annual-report_2026-03.pdf
- `[S11]` Financial Ombudsman Service insight (27 Mar 2026): https://www.financial-ombudsman.org.uk/businesses/resolving-complaint/our-insight/embracing-ais-transformational-impact-consumer-complaints
- `[S20]` Model license checks via Hugging Face API on 2026-12-30 (see [`NOTICE.md`](../NOTICE.md)).
