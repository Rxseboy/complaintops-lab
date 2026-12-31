# Build Report — ComplaintOps Lab

| Field | Value |
|---|---|
| Status | Historical build-phase record: build complete locally on `main`; final independent QA round 3 PASS and SHIP publication are recorded in Appendix C, [`qa-report.md`](qa-report.md), and [`ship-report.md`](ship-report.md) |
| Date | 2026-12-31 |
| Branch / commit | `main` — final commit recorded in coordinator `worker_done`; prior baseline `cd39048` |
| Environment | Windows 11 x64 (10.0.26200); Python 3.11.15; uv 0.12.12; Node 26.9.0 / npm 12.2.1; Docker 29.9.3 / Compose 5.7.0; CPU-only local runtime (no GPU) |
| Data | Pinned CFPB FOIA Nov–Dec 2025 export, 63,867,562 bytes, SHA-256 `44fd05c01c9e90ae1abd6e0659898ec7362e7a6a53740e6b18a8d0a0ff3749e7` |
| Gate summary | **G1 PASS · G2 PASS · G3 PASS · G4 FAIL (negative) · G5 PASS · G6 FAIL · G7 PASS · G8 PARTIAL · G9 PASS** |

Machine-readable ledger: [`artifacts/gates.json`](../artifacts/gates.json). Reproduce commands use Git Bash with `export PATH="$PWD/.venv/Scripts:$PATH" PYTHONNOUSERSITE=1 COMPLAINTOPS_DATA_DIR="C:/Users/rizqy/AppData/Local/complaintops/data"`.

## 1. What Was Built

- **Pipeline (`src/complaintops/`, `scripts/`)**: allowlisted fetch + SHA-256 manifest; audit/PII/slice checks; chronological duplicate-group-disjoint splits; feature builders (no post-outcome fields); prevalence/rule/exact-hash/logistic/TF-IDF/GBDT/fusion baselines; calibration/selective curves; paired group bootstrap + Holm; MiniLM embeddings; near-duplicate hybrid clustering; local Qwen2.5-1.5B GGUF schema-constrained extraction with schema + exact-span verification; regex extraction baseline; ablation runner; gate evaluator; redacted demo exporter; Docker asset staging.
- **API (`src/complaintops/api/app.py`)**: FastAPI CPU service, strict Pydantic request models (`extra="forbid"`), 64 KB body cap, IP-keyed rate limits (`score` 60/min, `similar` 30/min, `extract` 5/min), bounded `/extract` (≤1,500 tokens, 45 s internal timeout check, single-flight queue ≤2), narrative cap 8,000 chars, metadata-only JSON logs, CORS limited to local web origins, `/health` verifying artifact hashes (including GGUF), `/model-info`, `/metrics`, `/audit`, `/complaints`, `/complaint/{id}`, `/score`, `/similar`, `/extract`.
- **Static workbench (`web/`)**: Vite 8 + React 19 + TypeScript 5.9; six hash-routed views (Triage Workbench, Evidence Card, Duplicate/Template Inspector, Metrics & Calibration, Error Gallery, Data & Model Card); bundled redacted demo data in `web/public/data/{cases,aggregate}.json`; zero backend/external requests; responsive 375 px layout; keyboard/skip-link/focus/ARIA basics; vintage/disclaimer banner.
- **Docker CPU stack**: `docker/Dockerfile.api` (multi-stage, CPU-only torch wheel, `llama-cpp-python` 0.3.2 compiled from the pinned sdist in a glibc `llamabuild` stage, non-root uid 10001, read-only rootfs/tmpfs, cap drop, mem limit 6 GB), `docker/Dockerfile.web` (Nginx unprivileged uid 101, SPA + `/api/` proxy with IPv4 resolver), `docker-compose.yml`, `/health.txt`, verified assets staged to ignored `artifacts/docker_assets/` and mounted read-only.
- **Repo automation/docs**: `.github/workflows/ci.yml` (python ruff/format/mypy/pytest; web lint/typecheck/build/bundle/Playwright; compose config/build), `.github/workflows/pages.yml` (`web/dist` Pages upload), `NOTICE.md`, `licenses/ledger.json` + license texts, model/data cards, responsible-use, build report, README.

## 2. Reproducibility and Artifact Checksums

| Item | Bytes | SHA-256 |
|---|---:|---|
| Raw ZIP (`CCDB_Export_14_November_2025_through_December_2025.zip`) | 63,867,562 | `44fd05c01c9e90ae1abd6e0659898ec7362e7a6a53740e6b18a8d0a0ff3749e7` |
| Fixture `data/fixtures/cfpb_complaints_fixture_redacted.csv` | 107,023 | `8c81b9c0` prefix recorded in `data/manifests/fixture_manifest.json` |
| MiniLM embeddings (`artifacts/models/embedding_minilm_embeddings.npy`, 75,193 × 384 float32) | 115,496,576 | `ede7aea66117aa439b22633da312201e066c7f7f33b9fcd6f4b55009b145658f` |
| Qwen2.5-1.5B-Instruct GGUF Q4_K_M | 1,117,320,736 | `6a1a2eb6d15622bf3c96857206351ba97e1af16c30d7a74ee38970e434e9407e` |
| MiniLM model `model.safetensors` revision `1110a243fdf4706b3f48f1d95db1a4f5529b4d41` | 90,868,376 | `53aa51172d142c89d9012cce15ae4d6cc0ca6895895114379cacb4fab128d9db` |

Raw data, full snapshot parquet, full embedding matrix, and model binaries (GGUF/safetensors/LightGBM booster) are **ignored and never tracked**. Frozen fetch manifest `data/manifests/novdec2025.json` records rows 1,009,132, raw bytes, uncompressed bytes 462,623,262, and `all_audit_checks_pass=true`; `data/manifests/split_manifest.json` records split counts, hash schemes, and zero group overlap.

Commands run (exit 0 unless noted):

| Step | Command | Result |
|---|---|---|
| Fetch/verify | `python scripts/fetch_assets.py --profile novdec2025` | cached offline verify passed; manifest saved |
| Audit | `python scripts/audit_dataset.py` | 1,009,132 rows audited; all checks true; slices/audit CSVs saved |
| ML train/eval | `python scripts/train_ml.py` | 3,179.3 s; all baselines/variants/calibration/bootstrap/curves saved |
| Embeddings | `python scripts/build_embeddings.py` | 9,881 s; 75,193 vectors saved |
| AI train/eval | `python scripts/train_ai.py` | 23.6 s; MiniLM+logistic head saved; G4a computed |
| Duplicate clusters | `python scripts/duplicate_clusters.py` | 100.3 s; pairs/clusters saved; G5 computed |
| LLM gold extraction | `python scripts/run_llm_extraction.py --n 150 --threads 10 --max-new-tokens 300` | 150/150 calls completed; 14,085.4 s; `artifacts/metrics/gold.json`, `data/gold/gold_annotations.jsonl`, `artifacts/models/llm_gold_outputs.json` saved |
| Evaluation | `python scripts/evaluate.py` | gates written: see §11 |
| Demo export | `python scripts/export_demo_data.py` | 100 cases + aggregate saved |
| Docker assets | `python scripts/prepare_docker_assets.py` | ignored `artifacts/docker_assets/` staged (1.3 GB) |

## 3. Data Audit (G1, G2)

Verified counts in [`artifacts/metrics/audit.json`](../artifacts/metrics/audit.json):

| Metric | Value |
|---|---:|
| Rows × fields | 1,009,132 × 16 |
| Date range | 2025-11-01 to 2025-12-31 |
| Narratives | 134,641 (13.34%) |
| Exact distinct narratives / excess share | 76,524 / 58,117 (43.2%) |
| Max exact repeat | 3,452 |
| Normalized distinct / excess | 75,193 / 59,448 |
| `XXXX`-redacted narratives | 76,878 (57.1%) |
| Products / companies / states | 11 / 2,345 / 61 |
| All-complaint relief cohort | 1,006,550 (366,985 relief / 639,565 explanation) |
| Narrative relief cohort | 133,948 (45,102 / 88,846) |
| Narrative coverage range by product | 10.66% credit reporting → **56.53%** debt or credit management (money transfer 55.13%, prepaid card 56.00%) |
| Top-3 company share | 86.4% (no ranking produced) |
| Duplicate/normalized hash group overlap | train/val/test: 0 / 0 / 0 |

- **Splits** (chronological with normalized-hash group disjointness): train 272,532 rows / 67,860 narratives; validation 242,240 / 28,385; test 494,360 / 38,396. All `group_overlap_*` checks zero; no future chronology leakage; no post-outcome features. Split provenance is `Validation` (chronological) with deterministic refresh; test never used for fitting/calibration/thresholds.
- **PII/redaction**: audit records `XXXX` stats and regex category counts without raw excerpts; demo exporter redacts/truncates; fixture 300 rows / 150 narratives ≤300 chars with attribution header; raw Complaint IDs omitted from demo/fixture.
- **Selection bias/limitations**: narrative coverage non-uniform; Web-submitted shares overrepresented; company/product/state skew documented in `docs/data-card.md`.

## 4. Evaluation Protocol

- **Primary target**: `relief` binary label = monetary or non-monetary relief vs explanation-only in company-reported response (historical proxy, not merit/legal judgment).
- **Cohorts**: all-complaint binary (n test 492,916; prevalence 0.3522); narrative binary (narrative rows only; n test 38,035; prevalence 0.2900).
- **Metrics**: PR-AUC (primary under class imbalance), ROC-AUC, recall/precision/F1/lift@top 10%, thresholded precision/recall/F1, Brier score/skill, ECE equal-width and equal-mass, reliability/risk-coverage curves, selective error at 80% coverage.
- **Statistics**: 1,000-resample paired group bootstrap (group = company group / normalized-hash cluster as applicable), seed 20251231, percentile 95% CIs, Holm correction across G3a/G3b (and G4 pairs). No test-set tuning: calibrators, thresholds, hyperparameters, duplicate threshold, and model selection use validation only; test scored once.
- **Ablations**: A1/A2 AI paths, A6 LLM fields, A7 duplicate detector, A8 removals (no ZIP, no Tags, narrative fusion, structured variants); all reported including negative outcomes.

## 5. Structured ML and AI Results

### Structured (test all-complaint binary, n=492,916; prevalence 0.3522)

| Model | Variant | PR-AUC | ROC-AUC | Recall@top10% | Precision@top10% | Brier skill | ECE (eq-width) |
|---|---|---:|---:|---:|---:|---:|---:|
| B0 Prevalence | — | 0.3522 | 0.500 | 9.9% | 34.9% | −0.002 | 0.0213 |
| B1 Empirical rule | — | 0.3745 | 0.545 | 10.7% | 37.5% | 0.018 | 0.0178 |
| B3 Logistic | agnostic | 0.4024 | 0.570 | 12.2% | 43.0% | 0.020 | 0.0220 |
| B3 Logistic | company-aware | 0.5786 | 0.790 | 16.8% | 59.1% | 0.264 | 0.0332 |
| **M1 GBDT (primary)** | **company-aware** | **0.5995** | **0.799** | **17.6%** | **62.1%** | **0.258** | **0.0516** |
| M1 GBDT | agnostic / no ZIP / no Tags | 0.3959 / 0.5941 / 0.5981 | 0.563 / 0.796 / 0.798 | 11.9% / 17.3% / 17.5% | 41.9% / 60.9% / 61.7% | 0.006 / 0.255 / 0.255 | 0.0425 / 0.0470 / 0.0536 |
| M2 Fusion | structured + TF-IDF (narr n=38,035) | 0.6386 | 0.853 | 23.6% | 68.6% | 0.315 | 0.0287 |

- **G3a** M1 aware vs prevalence: Δ PR-AUC **+0.2474**, 95% CI **[+0.2453, +0.2494]**, p 0.001998, Holm p 0.007992 → **PASS**.
- **G3b** M1 aware vs empirical rule: Δ **+0.2250**, 95% CI **[+0.2230, +0.2271]**, p 0.001998, Holm p 0.007992 → **PASS**.
- Recall@top10% relative improvement: **+77.8% vs prevalence**, **+65.5% vs rule** (≥10% required) → **PASS**.
- Calibrated primary (isotonic, validation-only threshold 0.34): PR-AUC 0.5957, ROC-AUC 0.7985, ECE 0.02167 (uncalibrated 0.05157; −58.0% relative), Brier 0.16433, Brier skill 0.27968, F1 0.6883, precision 0.55 / recall 0.9195; selective error at 80% coverage 0.23868 vs 0.28673 full → +16.74% relative → **G7 PASS**. Reliability/risk-coverage curves saved in `artifacts/curves/ml_curves.json` and `artifacts/metrics/calibration_bins.json`; rendered in the static workbench Metrics view.
- Company-agnostic M1 PR-AUC 0.3959 vs company-aware 0.5995 shows company base-rate association dominates; no company ranking/sanction/wrongdoing inference.

### Narrative / AI track (test narrative cohort, n=38,035; prevalence 0.2900)

| Model | PR-AUC | ROC-AUC | Recall@top10% | Precision@top10% | Brier skill | ECE (eq-width) |
|---|---:|---:|---:|---:|---:|---:|
| B0 prevalence / B1 rule | 0.2900 / 0.3706 | 0.500 / 0.639 | 9.8% / 13.1% | 28.4% / 37.9% | −0.030 / 0.054 | 0.0789 / 0.0302 |
| B4 TF-IDF + logistic (raw; calibrated model not stored) | **0.4880 raw** | 0.721 | 19.9% | 57.7% | 0.120 | 0.0188 |
| M1 structured GBDT (narrative cohort) | 0.6386 | 0.846 | 23.7% | 68.7% | 0.288 | 0.0547 |
| A1 MiniLM + logistic fallback (raw / calibrated) | 0.4522 / **0.4443** | **0.684** | 18.8% | 54.5% | 0.081 | 0.0194 |
| A2 DistilBERT fine-tune | **not run** | — | — | — | — | — |

- **G4 FAIL (negative result, honestly reported)**: G4a compares **raw/uncalibrated** scores: MiniLM+logistic raw test PR-AUC **0.4521727** (bootstrap resample mean 0.4522764) vs TF-IDF+logistic raw 0.4880176 (resample mean 0.4883915) → raw Δ **−0.0361**, 95% CI **[−0.0433, −0.0289]**, p 0.001998. Calibrated MiniLM test PR-AUC is **0.4442559**; no calibrated TF-IDF artifact is stored (same validation-selected isotonic calibration recomputed from saved scores gives 0.4808980, not used for the gate). G4b (structured LLM-field gain) **not evaluated**: full-cohort LLM extraction infeasible on CPU within budget and 150-row gold set is below the pre-registered n≥1,000; no test tuning was attempted to force a win. DistilBERT not downloaded/run (CPU timebox). Consequence: predictive AI advantage is **not** claimed; AI features are assistive duplicate/evidence tooling only.
- A6 ablations for LLM fields and A7/A8 duplicates/feature removals are recorded in `artifacts/metrics/ablations.json`.

### Duplicate/template detection (G5 PASS)

| Detector (test) | Precision | Recall | F1 | Threshold (validation-only) |
|---|---:|---:|---:|---:|
| Exact-hash only | 1.0000 | 0.5000 | 0.6667 | equality |
| **Exact-hash + MiniLM hybrid** | **0.9942** | **1.0000** | **0.9971** | 0.86 |
| TF-IDF cosine baseline B5 | 1.0000 | 1.0000 | 1.0000 | 0.58 |

F1 delta hybrid − exact = **+0.3304** (bootstrap CI **[+0.2690, +0.4035]**, p 0.001998). Reviewed pairs: validation 230 (110 positive), test 360 (170 positive); labels sampled deterministically; threshold selected only on validation. Clusters: 27,314 total; 1,629 with ≥2 members; largest cluster 61; 7,944 clustered rows; 31,063 normalized hashes; ARI vs reviewed pairs **0.4065** (moderate agreement; advisory only, never auto-reject). TF-IDF B5 also achieves 1.0 F1, disclosed; hybrid retains the intended exact+MiniLM design.

### Slice tables (worst/best examples; full CSVs in `artifacts/slices/`)

| Slice | Structured M1 test PR-AUC (n) | Narrative AI test PR-AUC (n) |
|---|---|---|
| Product | Worst: Mortgage **0.1736** CI [0.1283, 0.2459] (2,630); Best: Debt collection **0.7155** (27,776) | Worst: Student loan **0.0368** CI [0.0190, 0.0695] (372); Best: Credit reporting **0.4859** (21,833) |
| Channel | Worst: non-Web **0.4465** (3,013); Web 0.5960 (489,903) | — |
| Company group | Worst: other top-10 **0.5411** (15,919); other 0.5992 (55,620) | Worst: other **0.1648** (14,645); top-3 **0.5004** (19,967) |
| Narrative length | <200 chars 0.5931 (458,439); >1000 chars 0.6409 (18,512) | <200 chars 0.4128 (3,558); >1000 chars 0.4585 (18,512) |
| State | Worst: NY **0.5772** (25,358); PA **0.6099** (15,886) | Worst: PA **0.3834** (1,340); TX **0.4720** (5,654) |
| Tag | Both servicemember+older_american **0.4363** (667); servicemember 0.6413 (8,012) | Older American **0.2781** (998); none 0.4515 (34,266) |
| Duplicate | Unique 0.5944 (482,667); duplicate_share 0.6513 (10,249) | — |
| Redaction | No `XXXX` 0.5935 (463,544); has `XXXX` 0.6350 (29,372) | — |

Wide slice CIs and severe subgroup drops (e.g., Mortgage 0.1736, Student loan 0.0368) prohibit per-slice fairness claims; see model card for mitigation/human-in-the-loop rules.

## 6. LLM Extraction (G6) — FAIL

Full extraction completed on the 150-narrative held-out gold sample (Qwen2.5-1.5B-Instruct GGUF Q4_K_M, `llama-cpp-python` 0.3.2, JSON-mode, max input 1,500 tokens, max new 300, n_ctx 4096, temperature 0.0; 10 CPU threads; log `artifacts/tmp/llm.log` records 150 calls and `total seconds=14085.4`). Gold labels use a deterministic high-recall **rule reference annotator** over the same token-truncated input with builder spot-check only; **no second independent annotator** (material limitation). Source: `artifacts/metrics/gold.json`, `data/gold/gold_annotations.jsonl`, `artifacts/models/llm_gold_outputs.json`, A6 in `artifacts/metrics/ablations.json`. The committed 150-row annotation file has its unscored `alleged_issue_summary` fields scrubbed with the demo PII redaction helper; scored fields (category, dates, amounts, companies, relief, spans) are unchanged and the metrics are computed from the local pre-scrub summaries (summaries are not among the five scored fields).

| Criterion | Target | Measured (n=150) | Result |
|---|---|---:|---|
| Gold size | 150–200 | 150 | PASS |
| Schema valid rate | ≥ 0.99 | **0.7133** (107/150; 43 invalid) | FAIL |
| Field micro-F1 | ≥ 0.80 | **0.3207** (P 0.4430 / R 0.2513) | FAIL |
| Span grounding | ≥ 0.95 | **0.5084** | FAIL |
| Unsupported rate | ≤ 0.05 | **0.4916** | FAIL |
| Latency recorded | recorded | mean **93.70 s**, p50 **68.93 s**, p95 **223.21 s**, max **333.30 s** | PASS |

**Per-field:** category F1 0.4333 (P/R 0.4333, support 150); amounts 0.3714 (P 0.9630 / R 0.2301, support 113); companies 0.2353 (P 0.2368 / R 0.2338, support 77); dates 0.0000 (support 0, 31 model false positives); relief 0.2490 (P 0.9688 / R 0.1429, support 217). **Regex baseline** (different simpler keyword/regex extractor; not independent gold): micro-F1 **0.7609**, P 0.9642, R 0.6284; per-field F1 category 0.9133, amounts 0.5786, companies 0.8676, dates 0.0000, relief 0.6646. **Failure taxonomy (multi-label):** `missing_field` 107, `value_contradicts_span` 140, `ungrounded_span` 94, `extra_or_misread_value` 61, `invalid_json_or_schema` 43, `wrong_enum` 0, `timeout_or_refusal` 0; redacted examples in `gold.json` (`failure_taxonomy.examples_redacted`). **G6 = FAIL** (2/6 checks; PARTIAL requires ≥4); no test-set tuning; LLM fields excluded from decision features and A6 stays `not_evaluated_underpowered`.

## 7. Calibration and Selective Triage (G7 PASS)

- Equal-width ECE 0.02167 (uncalibrated 0.05157; relative reduction 58.0%), equal-mass ECE recorded in `artifacts/metrics/calibration.json`; Brier score 0.16433; Brier skill 0.27968 > 0.
- Reliability bins and risk-coverage curve: `artifacts/curves/ml_curves.json`, `artifacts/metrics/calibration_bins.json`; UI view 4 renders them.
- Selective triage at 80% coverage: error 0.23868 vs 0.28673 full coverage = **+16.74% relative** improvement (≥15% required); threshold from validation only.
- Narrative AI fallback calibration: ECE 0.0194, Brier skill 0.0815, F1 0.5099 — diagnostic only, not deployed as decision logic.

## 8. Static Workbench and Playwright

| Check | Command | Result |
|---|---|---|
| Lint / typecheck | `cd web && npm run lint && npm run typecheck` | passed (combined lint/typecheck/build/bundle exit 0 in 53.5 s; log `artifacts/tmp/web_check_final.log`) |
| Build | `cd web && npm run build` | passed; `web/dist` generated (1.01 s build; Vite 8.4.6) |
| Bundle size | `cd web && npm run test:bundle-size` | **190,803 bytes gzip total** (0.91% of 20 MB; JS 91.31 kB + CSS 6.84 kB + aggregate 70.87 kB + cases 20.88 kB + index/attribution 0.90 kB; authoritative final build; embedded aggregate fields match final 190,803, with disclosed pre-write 190,800) |
| Playwright static | `cd web && npx playwright test --project=static` | **10/10 passed** (36.8 s; log `artifacts/tmp/playwright_final_r2.log`); all six views, filters, evidence card, duplicate inspector, calibration charts, error gallery, keyboard/mobile, no console errors, no external requests, retry route |

Demo data: 100 fixed test-cohort cases (risk high 38 / medium 34 / low 28), precomputed labels, LLM evidence 24 (23 schema-valid, 1 schema-failure example), narrative examples 46 (max excerpt 699 chars), error-gallery cases 47, duplicate/template-related cases 46 (near-duplicate 8, exact 6 selected cases; inclusion reasons: risk-band 42, LLM evidence 23, schema failure 1, false negatives 10, false positives 10, near-duplicate 8, exact duplicate 6); all narratives redacted (≤700 chars), no raw Complaint IDs/PII, no post-outcome fields. Exported from artifacts by `scripts/export_demo_data.py`; committed to `artifacts/demo/{cases,aggregate}.json` and `web/public/data/`.

Screenshots in `docs/screenshots/` (7): `01-triage-workbench.png`, `02-evidence-card.png`, `03-duplicate-inspector.png`, `04-metrics-calibration.png`, `05-error-gallery.png`, `06-data-model-cards.png`, `07-mobile-triage-375.png`.

## 9. API, Docker, Offline, Security, and Performance (G8 PARTIAL)

- **Docker Compose result (local Windows Docker Desktop, final run)**: both `complaintops-lab-api-1` (API image `complaintops-lab-api:local`, 1.83 GB) and `complaintops-lab-web-1` (web image `complaintops-lab-web:local`, 64.4 MB) healthy. API `http://127.0.0.1:8000/health` status `ok`, `offline=true`; `/model-info`, `/audit`, `/metrics`, `/complaints?limit=5`, `/complaint/demo-001` 200; unknown id 404; `/score` 200 with no echo; forbidden field 422, bad JSON 400, >64 KB body 413, narrative 8001 chars 422; `/similar` narrative 200, both narrative+case_id 422, case_id-only 200, narrative-less case 422; `/extract` narrative 8001 422 and token-over-cap 422. Web root/health.txt/proxy `/api/model-info` and `/api/score` 200 via `http://[::1]:8080` (host `127.0.0.1:8080` shadowed by an unrelated wslrelay listener on this Windows host; published mapping verified over IPv6). Smoke checks 25/26 true (`artifacts/metrics/docker_smoke.json`); the only false check is `extract_schema_flag_present` because the first valid `/extract` call (699-char `demo-002`) returned HTTP 503 `extract_timeout` (internal 45 s cap is checked after generation); 1/3 calls returned 503 after 192.10 s and 2/3 returned HTTP 200 schema-valid metadata (grounding 0.6) at 55.01 s and 32.50 s, so all 3 exceed the 30 s target; `/extract` p50 55.01 s, p95 178.39 s, max 192.10 s → **G8 PARTIAL (8/9 checks true; only `extract_p95_le_30s` false)**. `/score` n=30: p50 7.6 ms, p95 10.2 ms, max 10.9 ms.
- **Offline proof**: `docker run --rm --network none --read-only --tmpfs /tmp:size=256m,mode=1777 --cap-drop ALL --security-opt no-new-privileges:true --memory 6g -v <repo>/artifacts/docker_assets:/app/artifacts:ro ... --entrypoint python complaintops-lab-api:local /proof.py` passed (`artifacts/metrics/offline_proof.json`): external socket raised `OSError: [Errno 101] Network is unreachable`, while in-container `/health` 200, `/model-info` 200, `/score` 200, score no-echo true. Compose containers also run with offline env flags and no network downloads.

- **Host contract tests**: `pytest tests/test_api_contract.py` 7/7 passed (103 s); `tests/test_metrics_bootstrap_calibration.py` 7/7 passed; all API edge cases (forbidden extra fields 422, empty body 422, oversized body 413, unknown ID 404, `/similar` requires narrative for narrative-less case, invalid JSON 400, rate-limit 429, no narrative echoed in `/score`, metadata-only logs).
- **Offline**: runtime containers set `COMPLAINTOPS_OFFLINE=1`, `HF_HUB_OFFLINE=1`, `TRANSFORMERS_OFFLINE=1`; no model/network downloads at runtime; verified with network-disabled container smoke (see above).
- **Security/non-root**: API uid 10001, web Nginx uid 101; read-only rootfs, `no-new-privileges`, `cap_drop: ALL`, tmpfs `/tmp`; assets mounted read-only; body/token caps; no secrets/API keys; secret scan and raw-data tracked scan results in final verification. Nginx serves the five required security headers (**X-Content-Type-Options, X-Frame-Options, Referrer-Policy, Permissions-Policy, Content-Security-Policy**) exactly once via `docker/security-headers.conf` included in every location (`/`, `/assets/`, `/health.txt`, `/api/`), verified live on rebuilt Docker web + contract tests (`tests/test_nginx_headers.py`).
- **Performance**: measured on this Windows Docker Desktop host (not representative 4-core CI hardware; stated transparently). `/score` p50/p95: 7.6 ms / 10.2 ms (n=30, max 10.9 ms); `/extract` p50/p95: 55.01 s / 178.39 s (n=3, max 192.10 s): 1/3 valid calls returned HTTP 503 `extract_timeout` after 192.10 s and 2/3 returned HTTP 200 schema-valid metadata (grounding 0.6) at 55.01 s and 32.50 s; all 3 exceed the 30 s target. Image sizes: API 1.83 GB, web 64.4 MB. `/extract` exceeds 30 s on CPU, so G8 is **PARTIAL** (8/9 checks; only `extract_p95_le_30s` false), reported honestly; see ledger.

## 10. Tests and Static Checks

| Check | Result |
|---|---|
| `ruff check .` | passed |
| `ruff format --check .` | 53 files already formatted |
| `mypy src scripts` | Success: no issues found in 29 source files (fixed 29 legacy script diagnostics, D-005) |
| `pytest tests -q` | **37 passed, 1 warning in 82.97 s** (warning: StarletteDeprecationWarning in testclient) |
| Web lint/typecheck/build/bundle | passed; **190,803 gz bytes** (post-fix; final build) |
| Playwright static | 10/10 passed (post-fix) |
| CI/Pages workflows | syntax-valid YAML created; **not executed remotely** (no GitHub repo/push in worker scope) |
| Secret scan | 143 candidate files scanned; **0 hits** (`artifacts/metrics/secret_scan.json`) |
| Raw/model tracked scan | **0** raw/model binary paths tracked (`git ls-files`; gold annotation JSONL exception only; raw/cache/docker assets ignored) |
| Demo redaction scan | **0 violations**: 100 cases, 46 narratives, max excerpt 699, risk 38/34/28, LLM evidence 24 (23 schema-valid); `pii_counts` zip5 flagged `14000` inside `$14000.00` amount in demo-001 (amount false positive, not a ZIP; documented in scan JSON) (`artifacts/metrics/demo_redaction_scan.json`) |

## 11. Gate Ledger (final machine-readable: `artifacts/gates.json`)

| Gate | Threshold | Measured | Status | Evidence |
|---|---|---|---|---|
| G1 Reproducibility/data | pinned size/SHA; audit counts; zero overlap; no post-outcome; no raw data committed | bytes 63,867,562/SHA match; 1,009,132 rows; overlap 0/0/0; manifest audit true; raw scan clean | **PASS** | `data/manifests/*.json`, `artifacts/metrics/audit.json` |
| G2 DS audit | artifacts saved; duplicate excess 58,117 (43.2%); coverage range; top-3 86.4%; PII report | verified counts match; coverage 10.66%–56.53% (money transfer 55.13%, prepaid 56.00%); audit CSVs/PII saved | **PASS** | `artifacts/metrics/audit.json`, `artifacts/slices/audit_*.csv` |
| G3 ML advantage | ≥ +0.03 PR-AUC vs prevalence & rule; CI>0; Holm p<0.05; recall@top10% +10% rel | Δ +0.2474 CI [+0.2453,+0.2494]; Δ +0.2250 CI [+0.2230,+0.2271]; Holm p 0.007992; recall +77.8%/+65.5% | **PASS** | `ml.json`, `bootstrap.json`, `gates.json` |
| G4 AI contribution | narrative ≥+0.02 vs TF-IDF (CI>0) OR structured ≥+0.01 with LLM fields (CI>0); ablations | Raw MiniLM+head 0.4521727 (bootstrap mean 0.4522764) vs raw TF-IDF 0.4880176 (mean 0.4883915): Δ **−0.0361** CI [−0.0433,−0.0289]; calibrated MiniLM 0.4442559; calibrated TF-IDF not stored (recomputed 0.4808980); G4b not evaluated; DistilBERT not run | **FAIL** | `ai.json`, `ablations.json`, `bootstrap.json` |
| G5 Duplicate AI | hybrid F1 ≥+0.10 vs exact; precision ≥0.85; threshold validation-only | Δ +0.3304 CI [+0.2690,+0.4035]; precision 0.9942; recall 1.0; F1 0.9971; thr 0.86; ARI 0.4065 | **PASS** | `duplicates.json`, `data/gold/reviewed_pairs.json`, clusters |
| G6 LLM extraction | n 150–200; schema ≥99%; field micro-F1 ≥0.80; grounding ≥95%; unsupported ≤5%; latency recorded | 150 gold; schema 0.7133; field micro-F1 0.3207; grounding 0.5084; unsupported 0.4916; latency p50 68.93 s / p95 223.21 s (2/6 checks) | **FAIL** | `gold.json`, `gold_annotations.jsonl`, `llm_gold_outputs.json` |
| G7 Calibration/selective | ECE ≤0.05 or ≥30% rel reduction; Brier skill >0; ≥15% rel selective improvement @80% | ECE 0.02167 (−58.0%); Brier skill 0.27968; selective +16.74% @80%; curves saved | **PASS** | `calibration.json`, `curves/ml_curves.json` |
| G8 Demo & Docker | static <20 MB gz; Playwright; compose healthy; endpoints; `/score` p95 ≤2 s; `/extract` p95 ≤30 s; offline; no secrets; non-root | 190,803 gz (0.91%); static Playwright 10/10; compose healthy; 25/26 smoke checks (endpoint contract 25/25); score p95 0.0102 s; extract p95 178.39 s (1/3 503 extract_timeout at 192.10 s, 2/3 late 200 schema-valid at 55.01 s and 32.50 s, grounding 0.6; only `extract_p95_le_30s` false); offline network-none pass; non-root uid 10001/101; 8/9 checks true | **PARTIAL** | `artifacts/metrics/verification.json`, `docker_smoke.json`, `offline_proof.json`, `docker_meta.json`, Playwright logs, screenshots |
| G9 Governance/honesty | cards, licenses, no secrets/raw data/claims; PII redacted; negative results/vintage documented | cards + license ledger + NOTICE present; demo redaction 0 violations; secret scan 143 files/0 hits; 0 raw/model paths tracked; negative G4/G6 + vintage documented; no ranking/adverse-decision claims | **PASS** | NOTICE, ledger, cards, scans, docs |

## 12. Limitations, Non-Claims, and Open Items

- **Not run / not deployed in worker scope**: GitHub remote push, GitHub Actions/Pages execution, public Pages URL, release/tag, independent QA, ship report, production monitoring, real users, legal/regulatory review. Workflows are committed and locally syntax-checked; no CI or Pages URL is claimed.
- **G4 negative**: no narrative predictive AI advantage; DistilBERT/LoRA not run; G4b LLM-field gain not evaluated at full cohort; AI remains assistive only.
- **G6** exact measured shortfalls and failure taxonomy: see §6 and `artifacts/metrics/gold.json`; single-annotator rule-assisted gold; local 1.5B Q4 model limitations; no test-set tuning.
- **Typecheck scope**: fixed, not narrowed — `mypy src scripts` passes with 0 issues in 29 source files; CI and README use the same scope (D-005). No suppressions/ignores added.
- **Docker host performance** on Windows Docker Desktop differs from 4-core Linux CI; latency reported as measured; `/extract` is experimental/unreliable for real-model requests in the current CPU Docker environment (D-006: valid calls exceed the 30 s target, returning structured 503 `extract_timeout` after the 45 s internal cap or a late 200; measured p95 178.39 s; G8 remains PARTIAL, never PASS; no fake data or disabled timeout checks).
- **Data vintage and legal/proxy limits**: Nov–Dec 2025 snapshot; narratives removed from live CFPB database Sep 2026; archive tail thinning; labels are company-reported response proxies, not merit/legal findings; selection/duplicate/company skew; no re-identification.
- **Redaction/demo**: redaction heuristics imperfect; demo is precomputed historical snapshot, not live monitoring; no CFPB logo/endorsement; no company ranking/leaderboard claims.
- **Residual risks**: calibration drift over time; subgroup performance gaps; LLM hallucination/span leakage; API DoS/misuse beyond local bounded scope; model/dependency supply chain pinned by lockfiles/hashes but not independently audited.

## 13. Boundary and Next Phase

Build artifacts, tests, docs, screenshots, and local verification are complete on `main`. This was the historical build-phase status at handoff; it is superseded by Appendix C, [`qa-report.md`](qa-report.md), and [`ship-report.md`](ship-report.md). No external URL, CI run, or production status is fabricated.

## Appendix A — QA Round 1 Remediation (2026-12-31)

- **R1 headers:** `docker/security-headers.conf` is included once in every Nginx location (`/`, `/assets/`, `/health.txt`, `/api/`); `/api/` hides only upstream copies. Rebuilt Docker web and live headers on `/`, `/health.txt`, `/api/model-info`, JS/CSS assets show all five headers exactly once (`artifacts/metrics/nginx_headers.json`); `tests/test_nginx_headers.py` covers snippet uniqueness and dedupe.
- **R2/R4 provenance and `/extract` scope:** dated decision-log amendments D-002/D-006 in `docs/program-plan.md` record `builder_rule_assisted_single_annotator`, builder spot-check only, no second independent/human annotator, span-verifier unsupported/grounding computation, pair-label adjudication method, G2 coverage 55.13→56.53 correction, Node 26, mypy scope, and `/extract` experimental/unreliable status on this CPU Docker host. G8 remains PARTIAL (only `/extract` p95 > 30 s; latest smoke 1/3 503 `extract_timeout` at 192.10 s, 2/3 schema-valid 200 at 55.01 s and 32.50 s, grounding 0.6; p95 178.39 s). No fake data or disabled timeout checks.
- **R3 mypy:** fixed 29 errors in 5 scripts; `uv run --no-sync mypy src scripts` → `Success: no issues found in 29 source files`; CI and docs keep `mypy src scripts`.
- **R5 G4 labels:** `artifacts/gates.json`, model-card, README, UI, acceptance and aggregate now explicitly separate raw/uncalibrated from calibrated values and state the paired-bootstrap raw estimator; G4 remains **FAIL** (raw MiniLM 0.4521727, bootstrap resample mean 0.4522764; raw TF-IDF 0.4883915, point 0.4880176; calibrated MiniLM 0.4442559; delta estimator `paired_bootstrap_resample_mean_raw_uncalibrated`). Regression test `tests/test_gates_labels.py`.
- **R6 stale numbers/docs (Round 1):** README diagram 0.82%→0.91%; Node 26 aligned in `.nvmrc`, Dockerfile, CI, NOTICE, build report; evaluation-plan pre-registration statuses labeled historical/measured; `web/public/data` matches `artifacts/demo`. Final Round 2 consistency values and evidence are recorded in Appendix B (bundle 190,803 gz final / 190,800 disclosed pre-write).
- **R7 gold scrubbing:** `scrub_gold` scrubs `alleged_issue_summary`, item string fields, and `evidence_spans` before `data/gold/gold_annotations.jsonl` writes; regression test `tests/test_gold_scrub.py`; committed gold labels unchanged.
- **R8 license ledger:** added `@eslint/js`, `@types/node`, `@types/react`, `@types/react-dom`, and `uv` entries with versions/licenses in `licenses/ledger.json` and NOTICE.
- **Post-fix verification (Round 1):** pytest 35 passed at Round 1; ruff check/format passed; mypy src scripts passed; web lint/typecheck/build/bundle passed; Playwright static 10/10; Docker compose rebuild/up healthy with live headers deduped; secret scan 143 files/0 hits; raw/model tracked paths 0; demo redaction scan 0 violations. Round 2 post-fix checks and bundle 190,803 gz are recorded in Appendix B; G3/G4/G5/G6 remain honest measured results (G4/G6 FAIL; no thresholds changed).

## Appendix B — QA Round 2 R6 Remediation (2026-12-31)

- **R6-a `/model-info` dynamic extract p95:** `model_info()` reads `extract_p95_seconds` from `artifacts/metrics/verification.json` and formats the live `availability_note` from it (`178.39 s` with the committed artifact; no hardcoded stale value). Contract test `tests/test_api_contract.py` checks the note matches verification and keeps `availability: experimental_unavailable_current_cpu_docker` plus G8 PARTIAL. Rebuilt live API `http://127.0.0.1:8000/model-info` and web proxy `http://[::1]:8080/api/model-info` returned 200 with `measured p95 178.39 s` and no stale value.
- **R6-b bundle convention and fixed point:** self-referential aggregation is resolved by measuring the exact final embedded state. `bundle_embedded_prewrite_bytes=190800` is the measured build immediately before final embedded fields (and extract-time text) were written; `bundle_authoritative_final_bytes=bundle_total_gzip_bytes=static_bundle_gzip_bytes=190803` is the measured final build carrying these fields (0.91% of 20 MB). Composition (gzip bytes): JS 91,306; aggregate 70,874; cases 20,879; CSS 6,842; index 468; attribution 434; total 190,803. `verification.json`, `gates.json`, `artifacts/demo/aggregate.json`, and `web/public/data/aggregate.json` all carry the same final/prewrite/composition and disclosure; `npm run build && npm run test:bundle-size` reports `TOTAL 1,056,641 raw / 190,803 gzip` and PASS. Guard: `tests/test_artifact_consistency.py` (bundle evidence/copies and score/extract single-source checks).
- **R6-c Node 26 copy:** `web/src/views/CardsView.tsx` Setup copy now says `Python 3.11 + Node 26`; `web/tests/workbench.spec.ts` cards test asserts `Node 26` and rejects stale Node 22 setup copy.
- **R6-d score evidence single source:** nested `details.docker_smoke.score_latency_seconds` in verification/gates/both aggregates matches `docker_smoke.json`: `{n: 30, p50: 0.0076, p95: 0.0102, max: 0.0109}`; top-level `score_p95_seconds=0.0102`; nested `extract_latency_seconds={n: 3, p50: 55.0143, p95: 178.3939, max: 192.1028}`. Committed full smoke remains 25/26 checks true (`extract_schema_flag_present` false; responses 503/200/200 at 192.10/55.01/32.50 s; G8 PARTIAL).
- **Post-fix Docker verification:** final compose assets restaged and stack rebuilt; both containers healthy; live API/web health `/model-info` checks passed with new note; five security headers exactly once on `/`, `/health.txt`, `/api/model-info`, JS and CSS (`artifacts/metrics/nginx_headers.json`); focused score smoke `--skip-extract` all true. Full three-call `/extract` timing was not rerun on the rebuilt containers; the committed `docker_smoke.json` remains the measured source for extract latency and G8 PARTIAL.
- **Final checks after last edit:** pytest 37 passed; ruff check and format passed; mypy src scripts passed; web lint/typecheck/build passed; bundle 190,803 gz PASS; Playwright static 10/10; no new secrets/raw data, existing `secret_scan.json` (0 hits) and `demo_redaction_scan.json` (0 violations) unchanged; qa-report unchanged.

## Appendix C — SHIP Addendum (2026-12-31)

Historical build-phase sections above are unchanged. Publication and final verification:

- **QA:** independent QA round 3 PASS at QA HEAD `73efe47`, report commit `cbb7d60fe4f18d96184da261188941175a8962cd` ([`qa-report.md`](qa-report.md)); preserved byte-identical.
- **Published:** repo <https://github.com/apipidata/complaintops-lab> (public, default `main`, description + 9 topics); demo <https://apipidata.github.io/complaintops-lab/> (HTTP 200, public Playwright smoke six views/100 cases/filter/toggle/detail/bundled JSON 200/zero external requests/console errors; static precomputed tier only); release <https://github.com/apipidata/complaintops-lab/releases/tag/v1.0.0> (`v1.0.0`).
- **CI/Pages:** CI run <https://github.com/apipidata/complaintops-lab/actions/runs/52928280941> success for `cbb7d60` (jobs: Web build and Playwright (Node 26), Python checks (3.11), Docker Compose config and build); Pages workflow run <https://github.com/apipidata/complaintops-lab/actions/runs/52928280836> success (build + deploy). SHIP release commit `94c950d`: CI run <https://github.com/apipidata/complaintops-lab/actions/runs/52931042319> success and Pages workflow run <https://github.com/apipidata/complaintops-lab/actions/runs/52931042315> success. Post-release docs commits re-verified green after push.
- **Local SHIP checks:** pytest 37 passed (1 warning); ruff check/format passed (54 files formatted); mypy src scripts passed (29 files); web lint/typecheck/build passed (Vite 8.4.6, 1.14 s); bundle 190,803 gzip bytes (0.91% of 20 MB) PASS; Playwright static 10/10; Docker compose config exit 0. Local compose with ignored port override (API 18000, web 18090) `up -d --build --wait` exit 0 in 199 s; both healthy. Smoke `--skip-extract --score-n 10` (116 s): all 22 checks true, including health/model-info/audit/metrics/complaints/complaint, 404, score 200/no echo, forbidden 422, bad JSON 400, >64KB 413, 8000-char 422, 10× score 200 (p50 70.5 ms, p95 87.5 ms, max 95.4 ms), `/similar` narrative 200, both-fields 422, case_id 200, narrative-less case 422, web root/health/API proxy checks 200. Headers exactly once on `/`, `/health.txt`, `/api/model-info`, JS and CSS. Containers: API uid 10001, web uid 101, both read-only rootfs, cap_drop ALL, no-new-privileges; API memory 6,442,450,944 bytes; assets bind mount read-only.
- **Residual risks:** G8 remains PARTIAL; `/extract` experimental/unreliable — QA3 live 3/3 503 `extract_timeout` at 136.88–540.46 s (committed smoke 1×503/2×200 p95 178.39 s, not reproduced in QA); cold start hashes ~1.2 GB assets (QA first `/health` 255.4 s; first `--wait` unhealthy at 5m38 s; clean retries 5m01.95 s and 3m19.20 s; SHIP local 199 s succeeded); QA `/score` p95 110.4 ms vs committed 10.2 ms (both ≤2 s); QA3 did not rerun clean `npm ci`/fresh venv, mock/LLM unit paths beyond pytest, live token-over-cap `/extract`, live-browser Playwright, screenshot pixel review, or live external URL fetches. SHIP local smoke skipped `/extract`; committed + QA evidence remain the source. See [`ship-report.md`](ship-report.md).
- **Secret/PII note:** `gitleaks detect --source .` over the repository history: 5,885 `generic-api-key` hits, all in `data/gold/reviewed_pairs.json` `key_a`/`key_b` SHA-256 narrative hashes (false positives; no hits in any other file); 158 tracked files; raw/model history scan clean; existing `secret_scan.json` 143 files/0 hits and `demo_redaction_scan.json` 0 violations unchanged.
