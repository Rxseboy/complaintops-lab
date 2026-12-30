# ComplaintOps Lab

**Consumer-finance complaint triage, duplicate/template detection, calibrated relief-risk modeling, and grounded local-LLM evidence extraction on CFPB public data.**

An offline, auditable **Data Science + Machine Learning + AI** historical-benchmark workbench built on a pinned CFPB complaint snapshot. It is a portfolio-grade demonstration of leakage-safe evaluation under real public-sector data skew — not a live complaint monitor, not a company ranking tool, and not a legal or merit judgment system.

> **Status:** specification phase (build-ready docs and repo skeleton). No models trained, no metrics achieved; all acceptance gates G1–G9 are **OPEN** until build/QA evidence exists. Demo URLs, results tables, screenshots, and release `v1.0.0` will be added during build/ship.

## The Problem

Complaint operations teams must triage large volumes of consumer-finance complaints under regulatory scrutiny, while 2026 brought rising template/AI-assisted submissions and shrinking public narrative access:

- **Scale:** CFPB's 2025 Consumer Response Annual Report (March 2026) reports **6,635,400 complaints in 2025**, **5,984,100 (90%) sent to companies**, **4,000+ companies**, **5,806,800 (88%)** in credit/consumer reporting, **99.6% timely responses**, up from **3,187,900** in 2024 ([CFPB 2025 annual report](https://files.consumerfinance.gov/f/documents/cfpb_2025-cr-annual-report_2026-03.pdf)).
- **Noise:** The pinned Nov–Dec 2025 snapshot has **1,009,132 rows** and **134,641 narratives**, with **58,117 exact duplicate excess occurrences (43.2%)** and one template repeated **3,452 times**. The UK Financial Ombudsman Service (27 March 2026) reports AI-drafted complaints and AI-assisted complaint handling ([FOS insight](https://www.financial-ombudsman.org.uk/businesses/resolving-complaint/our-insight/embracing-ais-transformational-impact-consumer-complaints)).
- **Data vintage:** The CFPB live database removed complaint narratives in **Release 24 (September 2026)** ([release notes](https://cfpb.github.io/api/ccdb/release-notes.html)); the FOIA narrative archive covers 2011-12-01 through 2026-08-14 ([archive page](https://www.consumerfinance.gov/foia-requests/foia-electronic-reading-room/cfpb-consumer-complaint-database-narratives-archive/)), and the August 2026 export has **667,140 rows but only 1 non-empty narrative**.

The operational question: *Given limited reviewer capacity, which complaints should be reviewed first, which narratives repeat templates/clusters, what evidence does each narrative contain, and how reliable is the probability under skew, duplicates, and drift?*

## Architecture — Three Load-Bearing Pillars

```mermaid
flowchart LR
    D["Pinned CFPB FOIA Nov-Dec 2025 ZIP<br/>1,009,132 rows · 134,641 narratives<br/>SHA-256 pinned"] --> DS["DS Layer<br/>audit · selection bias · duplicates<br/>PII/redaction · chronological<br/>duplicate-group-disjoint splits"]
    DS --> ML["ML Layer<br/>prevalence · rule · exact-hash<br/>logistic · TF-IDF · GBDT<br/>calibration · top-decile triage"]
    DS --> AI["AI Layer<br/>MiniLM embeddings + near-dup clusters<br/>DistilBERT or MiniLM+head risk<br/>local quantized Qwen2.5-1.5B extraction<br/>schema + exact-span verification"]
    ML --> EV["Evaluation<br/>PR-AUC/ROC-AUC · recall@top10%<br/>ECE/Brier · risk-coverage · slices<br/>group bootstrap + Holm · ablations"]
    AI --> EV
    EV --> S["Static GitHub Pages workbench<br/>80-120 redacted precomputed cases<br/>no backend/network · &lt;20 MB gz"]
    EV --> K["Docker Compose CPU stack<br/>web Nginx :8080 · api FastAPI :8000<br/>offline · baked models · bounded API"]
```

- **Data Science:** reproducible allowlisted fetch + SHA-256 manifest; exact audit counts; narrative-coverage selection bias (10.66% credit reporting → 55.13% money transfer); company/product concentration (top 3 companies 86.4%); exact/normalized duplicate analysis; PII/redaction scan; chronological splits that keep each normalized narrative-hash group in one split; slice and calibration diagnostics.
- **Machine Learning:** prevalence, structured empirical-rule, and exact-hash lookup baselines; structured logistic regression; TF-IDF + logistic; GBDT (LightGBM or HistGradientBoosting); company-aware and company-agnostic variants; validation-only calibration and triage threshold; risk-coverage/selective-error evaluation; group-level paired bootstrap CIs; Holm correction; pre-registered ablations.
- **AI:** `all-MiniLM-L6-v2` embeddings for near-duplicate/template clustering and representation; fine-tuned `distilbert-base-uncased` narrative risk model (or MiniLM + head fallback if CPU budget fails); local quantized `Qwen2.5-1.5B-Instruct` schema-constrained evidence extraction with exact narrative-span verification, evaluated on a 150–200 narrative gold set against a regex baseline. Each component is ablated; none is decorative.

## What It Does

Planned workbench (build phase):

1. **Triage Workbench** — filter by product, company group (top-3 bureaus vs other; no ranking), state, duplicate status, risk band; sort by calibrated historical relief probability; per-case detail with data-vintage and non-claim disclaimer.
2. **Evidence Card** — LLM-extracted dates, amounts, companies, relief requested, category, and summary with highlighted exact spans, schema-valid/grounding badges, and regex baseline comparison.
3. **Duplicate/Template Inspector** — exact-hash and near-duplicate clusters, template previews (redacted), duplicate-excess stats, cohort-level dates/companies aggregates, group-disjoint split explanation.
4. **Metrics & Calibration** — PR-AUC/ROC-AUC, recall/precision/lift@top 10%, ECE/Brier, reliability and risk-coverage curves, slice tables with CIs, negative/neutral results included.
5. **Error Gallery** — curated redacted false positives/negatives, short-narrative/low-confidence cases, extraction failures, duplicate/template edge cases.
6. **Data & Model Card** — verified snapshot counts, coverage bias, licenses/attribution, limitations, reproducibility manifest, non-claims.

**Two delivery tiers:**

- **Static GitHub Pages workbench** — Vite + TypeScript + React; committed precomputed redacted JSON; **80–120 fixed demo cases**; no backend, no network requests, no API keys; target **< 20 MB gzipped**; all inference labeled precomputed historical snapshot.
- **Local Docker CPU stack** — Nginx `web` on `:8080`, FastAPI `api` on `:8000`, optional `builder` profile; offline flags (`HF_HUB_OFFLINE=1`, `TRANSFORMERS_OFFLINE=1`, `TOKENIZERS_PARALLELISM=false`), baked pinned models, read-only mounts, non-root; endpoints `/health`, `/model-info`, `/complaints`, `/complaint/{id}`, `/score`, `/similar`, `/extract`, `/metrics`, `/audit`; `/score` p95 ≤ 2 s and `/extract` p95 ≤ 30 s on 4 CPU cores; narrative cap 8,000 chars, `/extract` ≤1,500 tokens.

## Benchmark Limits and Non-Goals

- **Historical snapshot only:** Nov–Dec 2025 received complaints; live narratives removed Sep 2026; archive tail thins; no live monitoring, no claim of current narrative coverage, no forecasting.
- **Narrative cohort bias:** only 13.34% of rows have narratives; all narratives are Web-submitted; narrative models are evaluated on that cohort and do not generalize to all complaints.
- **Label proxy:** `relief` = monetary or non-monetary relief vs explanation in company-reported response; **not** complaint merit, legal validity, wrongdoing, or future behavior.
- **No company ranking/wrongdoing/legal conclusions; no automated adverse decisions**; duplicate flags never auto-reject; human-in-the-loop only.
- **No production PII:** redacted/truncated demo excerpts, no direct identifiers, no raw narrative logs, no re-identification, no full raw data in repo.
- **No paid APIs, hosted LLMs, external inference, or API keys**; no sending complaint text off-machine.
- **No prompt-injection/LLM-security/guardrail topic, no health/bio/clinical content, no e-commerce search relevance**, no repeat of `prompt-firewall-lab`, `freshshelf-lab`, `protein-effect-lab`, or `queryscope-lab`.
- **No generic chatbot/RAG wrapper**; the LLM is a bounded evaluated extractor.
- **No production-readiness or regulatory-compliance claim; no CFPB endorsement.**

## Dataset Attribution and Verified Snapshot

**Source:** U.S. Consumer Financial Protection Bureau, Consumer Complaint Database and FOIA Consumer Complaint Database Narratives Archive. CFPB states complaint data is "freely available for anyone to use, analyze, and build on"; its data-use page describes published fields and privacy. There is **no standard SPDX license** on the data; attribute CFPB and link the data-use page — no CFPB endorsement implied.

**Pinned primary snapshot (`CCDB_Export_14_November_2025_through_December_2025.zip`):**

| Property | Verified value |
|---|---|
| URL | `https://files.consumerfinance.gov/f/documents/CCDB_Export_14_November_2025_through_December_2025.zip` |
| Compressed bytes | 63,867,562 |
| SHA-256 | `44fd05c01c9e90ae1abd6e0659898ec7362e7a6a53740e6b18a8d0a0ff3749e7` |
| Uncompressed bytes | 462,623,262 |
| Rows × fields | 1,009,132 × 16 |
| Date range | 2025-11-01 to 2025-12-31 |
| Narratives | 134,641 (13.34%) |
| Distinct exact narratives / duplicate excess | 76,524 / 58,117 (43.2%) |
| Companies / states / products | 2,345 / 61 / 11 |
| Binary relief cohort | 1,006,550 rows (366,985 relief / 639,565 explanation) |
| Narrative binary cohort | 133,948 rows (45,102 relief / 88,846 explanation) |

Raw data and model binaries are **never committed**; only manifests, a small redacted fixture (200–500 rows), and curated artifacts are tracked. See [`docs/data-card.md`](docs/data-card.md) for the full profile, terms, PII policy, and selection-bias analysis.

## Models and Licenses

| Model | License | Planned role |
|---|---|---|
| `sentence-transformers/all-MiniLM-L6-v2` | Apache-2.0 | Embeddings, near-duplicate/template clustering, similarity |
| `distilbert/distilbert-base-uncased` | Apache-2.0 | Fine-tuned narrative risk model (MiniLM+head fallback) |
| `Qwen/Qwen2.5-1.5B-Instruct` | Apache-2.0 | Local quantized schema-constrained evidence extraction |
| `BAAI/bge-small-en-v1.5` (optional) | MIT | Optional embedding stability check only |
| LightGBM (or sklearn HistGradientBoosting) | MIT / BSD-3 | Structured GBDT |

Pinned revisions, checksums, and full notices will be recorded at build in [`NOTICE.md`](NOTICE.md). Project code: MIT.

## Planned Quickstart (Available After Build)

```bash
# Build phase only — commands are implemented during W0-W5
uv sync --frozen
uv run pytest -q

# Full pipeline (fetch/build profile; network allowed only here)
uv run python scripts/fetch_assets.py --profile novdec2025
uv run python scripts/audit_dataset.py
# ... feature/model/evaluation scripts ...

# Static workbench
cd web && npm ci && npm run build

# Docker CPU stack (offline runtime)
docker compose up -d --build
# UI: http://localhost:8080   API: http://localhost:8000/health
```

No secrets or API keys are required. Exact verified commands, environment versions (Python 3.11 / Node 22), and timings will be recorded in `docs/build-report.md` and `docs/ship-report.md`.

## Results (Pending — No Numbers Yet)

All gates **G1–G9 are OPEN**. The build will report measured values only from saved artifacts, including failures and negative ablations:

- G3 ML advantage: ≥ +0.03 PR-AUC over prevalence/rule baselines, CI > 0, Holm p < 0.05, ≥10% relative recall@top10% gain.
- G4 AI contribution: ≥ +0.02 narrative PR-AUC over TF-IDF+logistic (CI > 0) or ≥ +0.01 structured PR-AUC with LLM fields (CI > 0).
- G5 duplicate AI: F1 ≥ +0.10 over exact-hash with precision ≥ 0.85.
- G6 LLM extraction: schema validity ≥ 99%, field micro-F1 ≥ 0.80, span grounding ≥ 95%, unsupported ≤ 5% on 150–200 gold narratives.
- G7 calibration: ECE ≤ 0.05 or ≥30% relative ECE reduction, Brier skill > 0, ≥15% relative selective-error improvement at 80% coverage.
- G8 demo/Docker: < 20 MB gz static, offline, Playwright, `/score` p95 ≤ 2 s, `/extract` p95 ≤ 30 s.
- G9 governance: cards, licenses, PII/redaction, no secrets/raw data, non-claims, negative results, data vintage.

Results tables will be filled from `artifacts/metrics/*.json` and `artifacts/gates.json`; see [`docs/evaluation-plan.md`](docs/evaluation-plan.md) and [`docs/acceptance.md`](docs/acceptance.md).

## Demo (Pending)

- GitHub Pages static workbench: **to be added at ship** (HTTP 200 verified in `docs/ship-report.md`).
- Local Docker API/UI: `docker compose up` (details in [`docs/deployment-plan.md`](docs/deployment-plan.md)).
- Screenshots of all six views: to be added in `docs/screenshots/` at build.

## Documentation

- [`docs/prd.md`](docs/prd.md) — problem, personas, workflow, requirements, scope/non-goals, KPIs, risks, owner-directive compliance
- [`docs/architecture.md`](docs/architecture.md) — system design, modules, layers, artifacts, leakage/offline controls
- [`docs/data-card.md`](docs/data-card.md) — sources, verified snapshot facts, schema, terms, PII/redaction, limitations
- [`docs/evaluation-plan.md`](docs/evaluation-plan.md) — frozen splits, target, baselines, metrics, ablations, G1–G9 (OPEN)
- [`docs/deployment-plan.md`](docs/deployment-plan.md) — static Pages + Docker CPU stack, API contract, offline/security/performance
- [`docs/acceptance.md`](docs/acceptance.md) — DoD + gate verification checklist and QA evidence rules
- [`docs/program-plan.md`](docs/program-plan.md) — W0–W6 milestones, work packages, estimates, risk register, decision log
- [`docs/model-card.md`](docs/model-card.md) — planned model card skeleton with measured-results tables to fill
- [`docs/responsible-use.md`](docs/responsible-use.md) — binding governance, privacy, human-in-the-loop rules
- [`NOTICE.md`](NOTICE.md) — CFPB attribution/terms and model notices
- [`LICENSE`](LICENSE) — MIT

## Owner-Directive Compliance Summary

| Directive | Compliance |
|---|---|
| Real business/enterprise/public-sector operations data | CFPB public complaint database + FOIA narratives: 1,009,132 rows, 134,641 narratives, 2,345 companies |
| DS + ML + AI all load-bearing | DS audit/splits/duplicates/selection bias; ML baselines + calibrated GBDT triage; AI embeddings/near-dup, transformer risk, local Qwen extraction — all ablated and gated |
| Distinct from QueryScope and skipped projects | No search relevance/ESCI, no forecasting, no health/bio, no prompt-security/guardrails, no repeats |
| No live monitoring / company wrongdoing-ranking / legal-merit claims / automated adverse decisions | Explicit non-goals and responsible-use policy; human-in-the-loop labeling; historical snapshot banner |
| Public data, no paid APIs/keys, CPU-only, Docker + static Pages | CFPB direct downloads; Apache-2.0/MIT models; CPU pipeline; Compose + Pages plan |
| No fabricated results | Verified snapshot counts only; all model metrics/gates OPEN until measured and saved |

## License

Project code is licensed under the [MIT License](LICENSE). CFPB data and third-party models are attributed in [`NOTICE.md`](NOTICE.md) under their own terms; no CFPB endorsement is implied.
