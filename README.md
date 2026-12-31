# ComplaintOps Lab

[![CI](https://github.com/apipidata/complaintops-lab/actions/workflows/ci.yml/badge.svg)](https://github.com/apipidata/complaintops-lab/actions/runs/52928280941)
[![Pages](https://github.com/apipidata/complaintops-lab/actions/workflows/pages.yml/badge.svg)](https://apipidata.github.io/complaintops-lab/)

**Offline historical CFPB complaint triage, duplicate/template detection, calibrated relief-risk modeling, and grounded local-LLM evidence extraction.**

ComplaintOps Lab is an auditable **Data Science + Machine Learning + AI** historical-benchmark workbench on a pinned CFPB public-complaint snapshot. It demonstrates leakage-safe evaluation under real public-sector data skew and ships two deliverables from one evaluation pack: a static, redacted six-view React workbench and a local CPU-only FastAPI + Nginx Docker stack. It is **not** a live complaint monitor, a company ranking/leaderboard tool, a legal/merit judgment system, or an automated adverse-decision system.

> **Status (2026-12-31):** Shipped as `v1.0.0` on public `main`; independent QA round 3 **PASS** at `cbb7d60` ([`docs/qa-report.md`](docs/qa-report.md)). Measured gate summary: **G1 PASS, G2 PASS, G3 PASS, G4 FAIL (honest negative result disclosed), G5 PASS, G6 FAIL (honest negative result disclosed), G7 PASS, G8 PARTIAL (only `/extract` latency check fails; experimental/unreliable on the current CPU Docker host; 8/9 checks true), G9 PASS.** Exact measured values, QA residual risks, CI/Pages/release verification, and local smoke results are in [`artifacts/gates.json`](artifacts/gates.json), [`docs/build-report.md`](docs/build-report.md), and [`docs/ship-report.md`](docs/ship-report.md). Repo: <https://github.com/apipidata/complaintops-lab> · Public static demo (GitHub Pages, precomputed offline workbench only): <https://apipidata.github.io/complaintops-lab/> · Release: <https://github.com/apipidata/complaintops-lab/releases/tag/v1.0.0> · CI run (QA commit `cbb7d60`): <https://github.com/apipidata/complaintops-lab/actions/runs/52928280941> (success).

## The Problem

Complaint operations teams triage large volumes of consumer-finance complaints under scrutiny, while 2026 brought rising template/AI-assisted submissions and shrinking public narrative access:

- **Scale:** CFPB's 2025 Consumer Response Annual Report (March 2026) reports **6,635,400 complaints in 2025**, **5,984,100 (90%) sent to companies**, **4,000+ companies**, **5,806,800 (88%)** in credit/consumer reporting, **99.6% timely responses**, up from **3,187,900** in 2024 ([CFPB 2025 annual report](https://files.consumerfinance.gov/f/documents/cfpb_2025-cr-annual-report_2026-03.pdf)).
- **Noise:** the pinned Nov–Dec 2025 snapshot has **1,009,132 rows** and **134,641 narratives**, with **58,117 exact duplicate excess (43.2%)** and one template repeated **3,452 times**. The UK Financial Ombudsman Service (27 March 2026) reports AI-drafted complaints and AI-assisted complaint handling ([FOS insight](https://www.financial-ombudsman.org.uk/businesses/resolving-complaint/our-insight/embracing-ais-transformational-impact-consumer-complaints)).
- **Data vintage:** the CFPB live database removed complaint narratives in **Release 24 (September 2026)** ([release notes](https://cfpb.github.io/api/ccdb/release-notes.html)); the FOIA narrative archive covers 2011-12-01 through 2026-08-14 ([archive page](https://www.consumerfinance.gov/foia-requests/foia-electronic-reading-room/cfpb-consumer-complaint-database-narratives-archive/)), and the August 2026 export has **667,140 rows but only 1 non-empty narrative**.

Operational question: *given limited reviewer capacity, which complaints should be reviewed first, which narratives repeat templates/clusters, what evidence does each narrative contain, and how reliable is the probability under skew, duplicates, and drift?*

## Architecture

```mermaid
flowchart LR
    D["Pinned CFPB FOIA Nov-Dec 2025 ZIP<br/>1,009,132 rows · 134,641 narratives<br/>63,867,562 bytes · SHA-256 pinned"] --> DS["DS Layer<br/>audit · selection bias · duplicates<br/>PII/redaction · chronological<br/>duplicate-group-disjoint splits"]
    DS --> ML["ML Layer<br/>prevalence · rule · exact-hash<br/>logistic · TF-IDF · GBDT<br/>calibration · top-decile triage"]
    DS --> AI["AI Layer<br/>MiniLM embeddings + near-dup clusters<br/>MiniLM+logistic fallback risk head<br/>local quantized Qwen2.5-1.5B extraction<br/>schema + exact-span verification"]
    ML --> EV["Evaluation<br/>PR-AUC/ROC-AUC · recall@top10%<br/>ECE/Brier · risk-coverage · slices<br/>group bootstrap + Holm · ablations"]
    AI --> EV
    EV --> S["Static workbench<br/>100 redacted precomputed cases<br/>no backend/network · 0.91% of 20 MB gz budget"]
    EV --> K["Docker Compose CPU stack<br/>web Nginx :8080 · api FastAPI :8000<br/>offline · mounted verified assets · bounded API"]
```

- **Data Science:** allowlisted fetch + SHA-256 manifest; exact audit; selection-bias analysis (**10.66% credit reporting → 56.53% debt or credit management**; money transfer 55.13%, prepaid card 56.00%); top-3 company concentration 86.4%; exact/normalized duplicate analysis; PII/redaction scan; chronological splits keeping each normalized narrative-hash group in one split; slice and calibration diagnostics.
- **Machine Learning:** prevalence, empirical-rule, exact-hash, logistic, TF-IDF+logistic, LightGBM GBDT (company-aware primary plus agnostic/no-ZIP/no-Tags variants), and structured+text fusion; validation-only calibration/threshold; risk-coverage/selective error; paired group bootstrap with Holm correction; pre-registered ablations.
- **AI:** `all-MiniLM-L6-v2` embeddings for near-duplicate clustering, `/similar`, and a disclosed MiniLM+logistic fallback risk head (DistilBERT fine-tune was not run — CPU timebox); local quantized `Qwen2.5-1.5B-Instruct` GGUF Q4_K_M schema-constrained evidence extraction with exact-span verification, evaluated on a 150-narrative gold set against a regex baseline and exposed via bounded `/extract`. **`/extract` is experimental/unreliable for real-model requests in the current CPU Docker environment** (valid requests can exceed the 30 s bound, returning structured 503 `extract_timeout` or a late 200 (latest smoke: 1/3 503 at 192.10 s, 2/3 200 schema-valid metadata at 55.01 s and 32.50 s (grounding 0.6)); D-006). No component makes automated decisions.

## What It Does

Six-view static workbench (hash-routed, bundled `web/public/data/*.json`, zero external requests):

1. **Triage Workbench** — filter by product, company group (top-3 bureaus / other top-10 / other — no ranking), state, duplicate status, risk band; sort by calibrated historical relief probability; per-case detail with vintage/non-claim disclaimer.
2. **Evidence Card** — model-extracted dates, amounts, companies, relief requested, category, and summary with exact spans highlighted, schema-valid/grounding badges, unsupported-field warnings, and regex baseline comparison.
3. **Duplicate/Template Inspector** — exact-hash and near-duplicate clusters, redacted template previews, duplicate-excess stats, aggregate cohort/date summaries, and group-disjoint split explanation; advisory only, never auto-reject.
4. **Metrics & Calibration** — PR-AUC/ROC-AUC, recall/precision/lift@top 10%, ECE/Brier, reliability and risk-coverage curves, slice tables with CIs, and negative/neutral results side by side.
5. **Error Gallery** — redacted false positives/false negatives, short/low-confidence cases, extraction failures, and duplicate/template edge cases.
6. **Data & Model Card** — verified snapshot counts, coverage bias, licenses/attribution, limitations, reproducibility manifest, non-claims.

**Two delivery tiers:**

- **Static workbench** — Vite + TypeScript + React; committed precomputed redacted JSON; **100** fixed test-cohort demo cases; no backend, no network requests, no API keys; **190,803 bytes gzipped total (0.91% of the 20 MB budget)**; all inference labeled precomputed historical snapshot.
- **Local Docker CPU stack** — Nginx `web` on `:8080`, FastAPI `api` on `:8000`; offline flags (`HF_HUB_OFFLINE=1`, `TRANSFORMERS_OFFLINE=1`, `TOKENIZERS_PARALLELISM=false`), verified local assets mounted read-only, non-root/read-only containers, 64 KB body cap; endpoints `/health`, `/model-info`, `/complaints`, `/complaint/{id}`, `/score`, `/similar`, `/extract`, `/metrics`, `/audit`; narrative cap 8,000 chars, `/extract` ≤1,500 tokens and 45 s internal timeout.

## Dataset and Pinned Snapshot

**Source:** U.S. Consumer Financial Protection Bureau, Consumer Complaint Database and FOIA Consumer Complaint Database Narratives Archive. CFPB states complaint data is "freely available for anyone to use, analyze, and build on"; the data-use page describes published fields and privacy. There is **no standard SPDX license** on the data; attribute CFPB and link the data-use page — no CFPB endorsement implied. Complaint narratives are **unverified consumer allegations**; company responses are **company-reported** outcomes.

| Property | Verified value |
|---|---|
| URL | `https://files.consumerfinance.gov/f/documents/CCDB_Export_14_November_2025_through_December_2025.zip` |
| Compressed bytes | 63,867,562 |
| SHA-256 | `44fd05c01c9e90ae1abd6e0659898ec7362e7a6a53740e6b18a8d0a0ff3749e7` |
| Uncompressed bytes | 462,623,262 |
| Rows × fields | 1,009,132 × 16 |
| Date range | 2025-11-01 to 2025-12-31 |
| Narratives | 134,641 (13.34%) |
| Distinct exact narratives / duplicate excess | 76,524 / 58,117 (43.2%); max repeat 3,452 |
| Distinct normalized narratives / excess | 75,193 / 59,448 |
| `XXXX`-redacted narratives | 76,878 (57.1%) |
| Products / companies / states | 11 / 2,345 / 61 |
| Binary relief cohort | 1,006,550 rows (366,985 relief / 639,565 explanation) |
| Narrative binary cohort | 133,948 rows (45,102 relief / 88,846 explanation) |
| Splits (rows / narrative rows) | train 272,532 / 67,860; validation 242,240 / 28,385; test 494,360 / 38,396; zero duplicate-group overlap |
| Selection bias | Narrative coverage 10.66% credit reporting → **56.53%** debt or credit management; all narratives Web-submitted; credit reporting 89.5%; top-3 companies 86.4% |

Raw data and model binaries are **never committed**; only manifests/checksums, a small redacted fixture (300 rows; 150 narratives; 107,023 bytes), aggregate artifacts, redacted demo JSON, and curated metrics are tracked. See [`docs/data-card.md`](docs/data-card.md) and [`NOTICE.md`](NOTICE.md).

## Models, Licenses, and Measured Results

All models run locally on CPU. Pinned revisions, SHA-256 checksums, and the full dependency/model ledger are in [`NOTICE.md`](NOTICE.md) and [`licenses/ledger.json`](licenses/ledger.json).

| Model | License | Actual use |
|---|---|---|
| `sentence-transformers/all-MiniLM-L6-v2` (rev `1110a243fdf4706b3f48f1d95db1a4f5529b4d41`) | Apache-2.0 | Frozen narrative embeddings (75,193 × 384; 115,496,576 bytes; SHA-256 `ede7aea66117aa439b22633da312201e066c7f7f33b9fcd6f4b55009b145658f`); clustering, `/similar`; MiniLM+logistic fallback head |
| `Qwen/Qwen2.5-1.5B-Instruct` GGUF Q4_K_M (base `989aa7980e4cf806f80c7fef2b1adb7bc71aa306`; GGUF `91cad51170dc346986eccefdc2dd33a9da36ead9`) | Apache-2.0 | Local CPU schema-constrained evidence extraction (`/extract`, G6 gold evaluation); 1,117,320,736 bytes; SHA-256 `6a1a2eb6d15622bf3c96857206351ba97e1af16c30d7a74ee38970e434e9407e` |
| `distilbert/distilbert-base-uncased` (rev `12040accade4e8a0f71eabdb258fecc2e7e948be`) | Apache-2.0 | **Not downloaded, not run** (CPU timebox); fallback disclosed |
| LightGBM 4.7.0 / scikit-learn 1.9.1 | MIT / BSD-3-Clause | Structured GBDT; logistic/TF-IDF/HistGradientBoosting baselines |
| `BAAI/bge-small-en-v1.5` / `google/flan-t5-base` (optional) | MIT / Apache-2.0 | Not downloaded / not used |

Project code: MIT. DistilBERT was not run; no narrative predictive AI advantage is claimed (G4 FAIL below).

### Structured track — test (all-complaint binary cohort, n=492,916; prevalence 0.3522)

| Model | Variant | PR-AUC | ROC-AUC | Recall@top10% | Precision@top10% | Brier skill | ECE (eq-width) |
|---|---|---:|---:|---:|---:|---:|---:|
| B0 Prevalence | — | 0.3522 | 0.500 | 9.9% | 34.9% | −0.002 | 0.0213 |
| B1 Empirical rule | — | 0.3745 | 0.545 | 10.7% | 37.5% | 0.018 | 0.0178 |
| B3 Logistic | company-agnostic | 0.4024 | 0.570 | 12.2% | 43.0% | 0.020 | 0.0220 |
| B3 Logistic | company-aware | 0.5786 | 0.790 | 16.8% | 59.1% | 0.264 | 0.0332 |
| **M1 GBDT (primary)** | **company-aware** | **0.5995** | **0.799** | **17.6%** | **62.1%** | **0.258** | **0.0516** |
| M1 GBDT | company-agnostic | 0.3959 | 0.563 | 11.9% | 41.9% | 0.006 | 0.0425 |
| M1 GBDT | no ZIP / no Tags | 0.5941 / 0.5981 | 0.796 / 0.798 | 17.3% / 17.5% | 60.9% / 61.7% | 0.255 / 0.255 | 0.0470 / 0.0536 |
| M2 Fusion | structured + TF-IDF (narrative n=38,035) | 0.6386 | 0.853 | 23.6% | 68.6% | 0.315 | 0.0287 |

Primary calibrated (`M1_gbdt_company_aware` + isotonic, validation-only threshold 0.34): test PR-AUC **0.5957**, ROC-AUC **0.7985**, ECE **0.02167**, Brier **0.16433**, Brier skill **0.27968**, precision/recall/F1 at threshold **0.550 / 0.920 / 0.688**; ECE reduced **58.0%** vs uncalibrated 0.05157; selective error at 80% coverage 0.23868 vs 0.28668 full-coverage (**+16.74%** relative improvement). **G7 PASS**.

**G3 PASS** (1,000-resample paired group bootstrap, seed 20251231):
- G3a M1 aware vs prevalence: Δ PR-AUC **+0.2474**, 95% CI **[+0.2453, +0.2494]**, p 0.001998, Holm p 0.007992.
- G3b M1 aware vs empirical rule: Δ **+0.2250**, 95% CI **[+0.2230, +0.2271]**, p 0.001998, Holm p 0.007992.
- Recall@top10% relative gain: **+77.8% vs prevalence / +65.5% vs rule**.

### Narrative track — test (narrative binary cohort, n=38,035; prevalence 0.2900)

| Model | PR-AUC | ROC-AUC | Recall@top10% | Precision@top10% | Brier skill | ECE (eq-width) |
|---|---:|---:|---:|---:|---:|---:|
| B0 prevalence / B1 rule (narrative) | 0.2900 / 0.3706 | 0.500 / 0.639 | 9.8% / 13.1% | 28.4% / 37.9% | −0.030 / 0.054 | 0.0789 / 0.0302 |
| B4 TF-IDF + logistic (raw; calibrated model not stored) | **0.4880 raw** | 0.721 | 19.9% | 57.7% | 0.120 | 0.0188 |
| M1 structured GBDT (company-aware, narrative) | 0.6386 | 0.846 | 23.7% | 68.7% | 0.288 | 0.0547 |
| **A1 MiniLM + logistic head (AI fallback)** | **0.4443 calibrated / 0.4522 raw** | **0.684** | **18.8%** | **54.5%** | **0.081** | **0.0194** |
| A2 DistilBERT fine-tune | not run | — | — | — | — | — |

**G4 FAIL (negative result):** G4a MiniLM+head **raw/uncalibrated** PR-AUC 0.4521727 (paired-bootstrap resample mean 0.4522764) vs TF-IDF+logistic **raw/uncalibrated** 0.4880176 (resample mean 0.4883915) → raw Δ **−0.0361**, 95% CI **[−0.0433, −0.0289]**, p 0.001998 (significant negative). Calibrated MiniLM PR-AUC is 0.4442559; no calibrated TF-IDF artifact is stored (same validation-selected isotonic calibration recomputed from saved scores gives 0.4808980; not used for the gate). G4b (+LLM fields) **not evaluated** (150-row gold set underpowered vs 1,000 required; no full-cohort LLM extraction). DistilBERT was not downloaded/run. AI remains assistive/experimental tooling only; no narrative predictive AI advantage is claimed.

### Duplicate/template detection — G5 PASS

| Detector (test) | Precision | Recall | F1 | Threshold (validation-only) |
|---|---:|---:|---:|---:|
| Exact-hash only | 1.0000 | 0.5000 | 0.6667 | hash equality |
| **Exact-hash + MiniLM hybrid** | **0.9942** | **1.0000** | **0.9971** | 0.86 |
| TF-IDF cosine baseline B5 | 1.0000 | 1.0000 | 1.0000 | 0.58 |

F1 delta hybrid − exact = **+0.3304** (CI [+0.2690, +0.4035], p 0.001998). Pairs: validation 230 (110 positive), test 360 (170 positive). Clusters: 27,314 total; 1,629 with ≥2; largest 61; 7,944 clustered rows; ARI vs reviewed pairs **0.4065** (moderate). Duplicate/template flags are advisory and never auto-reject.

### LLM evidence extraction — G6 FAIL

Full gold extraction completed on 150 held-out narratives (`Qwen2.5-1.5B-Instruct` GGUF Q4_K_M, local CPU, JSON-mode, 10 threads, wall time 14,085.4 s). **G6 = FAIL** (2/6 checks met): gold size 150 PASS and latency recorded PASS (mean 93.70 s, p50 68.93 s, p95 223.21 s, max 333.30 s), but schema validity **0.7133** vs ≥0.99, field micro-F1 **0.3207** vs ≥0.80, span grounding **0.5084** vs ≥0.95, and unsupported rate **0.4916** vs ≤0.05 all fail. Per-field F1: category 0.4333, amounts 0.3714, companies 0.2353, dates 0.0000 (31 false positives, 0 gold support), relief 0.2490. A different simpler regex baseline scores field micro-F1 0.7609 (P 0.9642 / R 0.6284; not independent gold). Failure taxonomy: `missing_field` 107, `value_contradicts_span` 140, `ungrounded_span` 94, `extra_or_misread_value` 61, `invalid_json_or_schema` 43, `wrong_enum` 0, `timeout_or_refusal` 0. **Material limitation:** gold labels are from a deterministic rule-assisted **single annotator** (no second independent annotator; builder spot-check only). No test-set tuning; LLM fields are excluded from decision models (G4b not evaluated, n=150<1,000); evidence cards are marked experimental. Details: [`docs/model-card.md`](docs/model-card.md), [`artifacts/metrics/gold.json`](artifacts/metrics/gold.json), `data/gold/gold_annotations.jsonl`.

## Demo and Deployment

- **Static workbench (verified locally):** `cd web && npm ci && npm run build && npm run preview` (port 4174); Playwright static suite **10/10 passed** including all six views, filters, evidence card, duplicate inspector, metrics/calibration, error gallery, keyboard navigation, mobile 375 px, no console errors, no external requests, and route-failure retry. Bundled gzip total **190,803 bytes** (0.91% of 20 MB; JS 91.31 kB + CSS 6.84 kB + aggregate 70.87 kB + cases 20.88 kB + index/attribution 0.90 kB; final build). Screenshots: [`01-triage`](docs/screenshots/01-triage-workbench.png), [`02-evidence`](docs/screenshots/02-evidence-card.png), [`03-duplicates`](docs/screenshots/03-duplicate-inspector.png), [`04-metrics`](docs/screenshots/04-metrics-calibration.png), [`05-errors`](docs/screenshots/05-error-gallery.png), [`06-cards`](docs/screenshots/06-data-model-cards.png), [`07-mobile-375`](docs/screenshots/07-mobile-triage-375.png).
- **GitHub Pages (public static tier, verified):** <https://apipidata.github.io/complaintops-lab/> — workflow `.github/workflows/pages.yml` builds and uploads `web/dist` on push to `main`/manual dispatch; run <https://github.com/apipidata/complaintops-lab/actions/runs/52928280836> succeeded for `cbb7d60` and run <https://github.com/apipidata/complaintops-lab/actions/runs/52931042315> succeeded for SHIP release commit `94c950d`. Public URL returned HTTP 200; public Playwright smoke verified all six views, banner/disclaimer, 100 demo cases, risk filter (38 high; matches `artifacts/demo/cases.json`), detail panel, bundled `data/cases.json` and `data/aggregate.json` HTTP 200, Node 26 copy, zero external requests, and zero console errors. The public tier is the precomputed static workbench only — `/score`, `/similar`, and `/extract` are local Docker API endpoints, not available on Pages. CI run <https://github.com/apipidata/complaintops-lab/actions/runs/52928280941> succeeded for `cbb7d60` and run <https://github.com/apipidata/complaintops-lab/actions/runs/52931042319> succeeded for SHIP release commit `94c950d` (Python checks, web build/Playwright, Docker compose config/build all success).
- **Docker CPU stack (verified locally):** `docker compose up -d --build`; API <http://localhost:8000>, UI <http://localhost:8080> (on this Windows host 127.0.0.1:8080 is shadowed by an unrelated wslrelay listener; the published compose mapping was verified via `http://[::1]:8080`). Final local verification: both containers healthy; API image 1.83 GB, web 64.4 MB; uid 10001 API / uid 101 web; read-only rootfs, cap_drop ALL, no-new-privileges, read-only assets; 25/26 smoke checks true (only `extract_schema_flag_present` false because the first valid `/extract` call returned 503 `extract_timeout`; 1/3 calls 503 at 192.10 s and 2/3 returned slow 200 schema-valid metadata at 55.01 s and 32.50 s, all above the 30 s target → **G8 PARTIAL**, 8/9 gate checks true); `/score` p95 10.2 ms (n=30, Windows host); offline `--network none` container proof passed (`Network is unreachable` while `/health`, `/model-info`, `/score` succeeded); secret scan 143 files/0 hits; demo redaction 0 violations; 37 pytest tests pass (including artifact-consistency and R1/R5/R7 regression tests); Playwright static 10/10; bundle 190,803 gzip bytes (authoritative final; embedded aggregate fields agree with final 190,803 and disclosed pre-write 190,800). See `artifacts/metrics/verification.json` and `docs/build-report.md` §9–§10.
- **Operational residual risks (QA round 3 / SHIP):** `/extract` is experimental/unreliable on the current CPU Docker host — QA3 live valid calls were 3/3 HTTP 503 `extract_timeout` at 136.88–540.46 s (committed build smoke 1×503 / 2×200, p95 178.39 s, not reproduced in QA); G8 remains PARTIAL. Docker cold start hashes ~1.2 GB of bind-mounted assets: QA saw first `/health` 255.4 s and first `compose up --build --wait` unhealthy at 5m38 s before clean retries succeeded at 5m01.95 s and 3m19.20 s (SHIP local `--build --wait` run succeeded in 199 s with both services healthy). QA `/score` p95 was 110.4 ms vs committed 10.2 ms (both ≤2 s). QA3 did not rerun clean `npm ci`/fresh venv, mock LLM paths beyond pytest, live token-over-cap `/extract`, live-browser Playwright, screenshot pixel review, or live external URL fetches.
- **Offline / security:** runtime assets are staged locally into ignored `artifacts/docker_assets/` and mounted read-only; no runtime downloads; no secrets/API keys; non-root containers with read-only root filesystem and dropped capabilities; metadata-only request logs. See [`docs/deployment-plan.md`](docs/deployment-plan.md).

## Quickstart

```bash
# Python environment (Python 3.11; CPU only)
export PATH="$PWD/.venv/Scripts:$PATH"       # Windows Git Bash; adjust on Linux/macOS
uv sync --frozen --extra dev
uv pip install -e .                          # editable package
# Runtime LLM (needed only for run_llm_extraction.py and /extract):
uv pip install "llama-cpp-python==0.3.2"     # or a platform CPU wheel matching your Python

# Raw data is cached outside the repo; network allowed only for fetch
export COMPLAINTOPS_DATA_DIR="C:/Users/rizqy/AppData/Local/complaintops/data"
python scripts/fetch_assets.py --profile novdec2025
python scripts/audit_dataset.py
python scripts/train_ml.py
python scripts/build_embeddings.py
python scripts/train_ai.py
python scripts/duplicate_clusters.py
python scripts/run_llm_extraction.py --n 150 --threads 10 --max-new-tokens 300   # CPU-only; measured timing in build report
python scripts/evaluate.py
python scripts/export_demo_data.py
cp artifacts/demo/cases.json artifacts/demo/aggregate.json web/public/data/
python scripts/prepare_docker_assets.py

# Tests and static workbench
python -m pytest tests -q
ruff check . && ruff format --check . && mypy src scripts
cd web && npm ci && npm run lint && npm run typecheck && npm run build && npm run test:bundle-size
npx playwright test --project=static

# Docker CPU stack (offline runtime)
cd .. && docker compose up -d --build
# UI: http://localhost:8080   API: http://localhost:8000/health
```

The pinned raw ZIP is verified by size (63,867,562) and SHA-256 before use; `fetch_assets.py` launches the local extraction only from the cached/allowlisted URL. Model weights are downloaded during setup/fetch into ignored caches and pinned by revision/checksum; runtime containers make no downloads. No secrets or API keys are required.

## Benchmark Limits and Non-Goals

- **Historical snapshot only:** Nov–Dec 2025 received complaints; live narratives removed Sep 2026; archive tail thins; no live monitoring, no claim of current narrative coverage, no forecasting.
- **Narrative cohort bias:** only 13.34% of rows have narratives (10.66%–56.53% by product); all narratives are Web-submitted; narrative models are evaluated on that cohort and do not generalize to all complaints.
- **Label proxy:** `relief` = monetary or non-monetary relief vs explanation in company-reported response; **not** complaint merit, legal validity, wrongdoing, or future behavior.
- **Company base-rate association:** company-aware M1 uses company identity as an intake feature; company-agnostic PR-AUC is 0.3959 vs 0.5995. No company ranking, wrongdoing, or legal conclusion is produced; duplicate flags never auto-reject; human-in-the-loop only.
- **Negative/unevaluated AI results:** G4 FAIL; DistilBERT fine-tune not run; MiniLM+head fallback below TF-IDF; G4b not evaluated; G6 measured shortfalls reported in §LLM above. AI is assistive/experimental evidence/duplicate tooling only.
- **Calibration/slice limits:** aggregate calibration passes G7; slice calibration varies widely (worst structured product slice Mortgage PR-AUC 0.1736; worst narrative AI product slice Student loan 0.0368; company-group `other` 0.1648) with wide CIs; no per-slice fairness guarantee.
- **LLM limits:** Qwen2.5-1.5B Q4_K_M can hallucinate/miss fields/invalid JSON; span verification reduces unsupported claims but does not eliminate them; gold labels are single-annotator rule-assisted; latency on CPU measured honestly in build report.
- **Privacy/no production PII:** redacted/truncated demo excerpts (≤700 chars), no direct identifiers, no raw narrative logs, no re-identification, no full raw data in repo; redaction is imperfect and residual risk acknowledged.
- **No paid APIs, hosted LLMs, external inference, or API keys**; no sending complaint text off-machine.
- **No production-readiness or regulatory-compliance claim; no CFPB endorsement; not legal/credit/consumer advice.**

## Documentation

- [`docs/prd.md`](docs/prd.md) — problem, personas, workflow, requirements, scope/non-goals, KPIs, risks
- [`docs/architecture.md`](docs/architecture.md) — system design, modules, artifacts, leakage/offline controls
- [`docs/data-card.md`](docs/data-card.md) — source, verified snapshot facts, schema, terms, PII/redaction, limitations
- [`docs/evaluation-plan.md`](docs/evaluation-plan.md) — splits, target, baselines, metrics, ablations, G1–G9
- [`docs/deployment-plan.md`](docs/deployment-plan.md) — static + Docker CPU stack, API contract, offline/security/performance
- [`docs/model-card.md`](docs/model-card.md) — measured model card, failure modes, non-claims, limitations
- [`docs/build-report.md`](docs/build-report.md) — build evidence: commands, results, timings, sizes, gate ledger, limitations (historical build phase; SHIP addendum in Appendix C)
- [`docs/qa-report.md`](docs/qa-report.md) — independent QA round 3 report (PASS at `cbb7d60`)
- [`docs/ship-report.md`](docs/ship-report.md) — publication, CI/Pages/release verification, final checks, residual risks
- [`docs/acceptance.md`](docs/acceptance.md) — DoD + gate acceptance checklist with final QA/ship status
- [`docs/program-plan.md`](docs/program-plan.md) — milestones, work packages, risk register, decision log
- [`docs/responsible-use.md`](docs/responsible-use.md) — binding governance, privacy, human-in-the-loop rules
- [`NOTICE.md`](NOTICE.md), [`licenses/ledger.json`](licenses/ledger.json), [`licenses/`](licenses/) — attribution, terms, model/dependency notices
- [`LICENSE`](LICENSE) — MIT

## Attribution

> Data source: U.S. Consumer Financial Protection Bureau, Consumer Complaint Database and FOIA Consumer Complaint Database Narratives Archive (public data; see CFPB data-use page). Snapshot: Nov–Dec 2025 FOIA export, 63,867,562 bytes, SHA-256 `44fd05c01c9e90ae1abd6e0659898ec7362e7a6a53740e6b18a8d0a0ff3749e7`. Complaint narratives are unverified consumer allegations; company responses are company-reported outcomes. This independent project does not imply CFPB endorsement. Models: `sentence-transformers/all-MiniLM-L6-v2` (Apache-2.0; revision `1110a243fdf4706b3f48f1d95db1a4f5529b4d41`), `Qwen/Qwen2.5-1.5B-Instruct` GGUF Q4_K_M (Apache-2.0; base `989aa7980e4cf806f80c7fef2b1adb7bc71aa306`, GGUF `91cad51170dc346986eccefdc2dd33a9da36ead9`); DistilBERT not downloaded/run. See [`NOTICE.md`](NOTICE.md) for full notices/checksums.

Project code is licensed under the [MIT License](LICENSE). CFPB data and third-party models are attributed in [`NOTICE.md`](NOTICE.md) under their own terms; no CFPB endorsement is implied.
