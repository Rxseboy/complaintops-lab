# ComplaintOps Lab — Program Plan

| Field | Value |
|---|---|
| Status | Historical pre-registration plan (2026-12-30); build outcomes measured 2026-12-31 — see decision log amendments D-002–D-007 and `docs/build-report.md`. Original estimates are not measured results. |
| Version | 1.0 |
| Date | 2026-12-30 |
| Source | Round-005 research brief §4.9, §4.8, §4.11 |
| Total estimate | **9.5 builder-days** (range 9–11 days); QA/coordinator overhead separate |

## 1. Operating Principles

- Build in thin, verifiable slices: each milestone has an exit criterion backed by an artifact or command output, not prose.
- Gates G1–G9 stay **OPEN** until measured in build/QA; failed or partial gates are reported with exact shortfall, never weakened silently.
- Raw data and model binaries stay outside git; snapshot/model versions are pinned and checksummed.
- AI scope is bounded (MiniLM embeddings over narratives, bounded CPU DistilBERT fine-tune or MiniLM+head fallback, Qwen extraction on gold/demo/API limits); timeboxes trigger documented fallbacks, not silent scope cuts.
- Privacy and honesty are release blockers (G9).

## 2. Milestones and Estimates

| Milestone | Scope / deliverables | Exit criteria | Estimate |
|---|---|---|---:|
| **W0 — Scaffold & CI** | Repo skeleton (docs done in spec; `pyproject.toml`, `uv.lock`, `web/` scaffold, `src/complaintops/`, `tests/`, `.github/workflows/ci.yml`, Docker skeletons, `config/default.yaml`); MIT license; NOTICE; lint/typecheck/unit tests on redacted fixture. | CI green on fixture; `uv sync --frozen`/`npm ci` work from clean checkout; directory layout matches architecture. | 0.5 day |
| **W1 — Fetch, audit, DS** | `fetch_assets.py` allowlist + size/SHA-256 + manifest; `audit_dataset.py` exact counts, selection-bias EDA, exact/normalized duplicate analysis, PII/redaction scan; split manifest (group-disjoint); 200–500-row redacted fixture; data-card build evidence. | **G1 + G2 PASS** (or blocker reported): manifest matches S7, all counts match data card, zero group overlap, no post-outcome features, fixture redacted; W1 audit tables saved. | 1.5 days |
| **W2 — Baselines & ML** | Feature builder (intake-only, train-only encodings); prevalence, empirical-rule, exact-hash, structured logistic, TF-IDF+logistic, GBDT; company-aware/agnostic; validation-only calibration + threshold; primary test + temporal-all Dec; slice tables, bootstrap CIs, Holm; error sampling; metrics artifacts. | **G3 + G7 evaluated** with measured PASS/FAIL/PARTIAL; test-once respected; metrics/slices/calibration artifacts saved; error sample (50 FP/50 FN) ready. | 1.5 days |
| **W3 — AI models & gold evaluation** | MiniLM embeddings over all narratives (cached); near-duplicate clustering + reviewed pair sets + threshold; DistilBERT fine-tune or MiniLM+head fallback; Qwen extraction schema/pipeline/span verification; 150–200 narrative gold annotation + regex baseline; ablations A1–A9; duplicate/LLM evaluation artifacts; model card evidence. | **G4, G5, G6 evaluated** with measured PASS/FAIL/PARTIAL; all ablations reported; gold-sample provenance saved; fallbacks recorded if used. | 2.5 days |
| **W4 — Static demo** | `export_demo_data.py`; Vite + TS + React six-view workbench; 80–120 redacted precomputed cases; aggregate metrics/curves/slices; error gallery; model/data card views; accessibility/responsive; bundle < 20 MB gz; Playwright static smoke; screenshots. | **G8 (static half) PASS**; Playwright static green; no external requests; bundle budget met; screenshots saved. | 1.5 days |
| **W5 — Docker API/UI** | FastAPI app + schemas/limits/timeouts/logging; `/health`, `/model-info`, `/complaints`, `/complaint/{id}`, `/score`, `/similar`, `/extract`, `/metrics`, `/audit`; Nginx web service + proxy; Dockerfiles + Compose (`web` 8080, `api` 8000, optional `builder`); offline flags, read-only mounts, non-root, healthchecks; contract tests, Docker/offline smoke, Playwright Docker; latency measurement. | **G8 (Docker half) PASS**; compose healthy; `/score` p95 ≤ 2 s; `/extract` p95 ≤ 30 s; offline smoke passes; non-root/no secrets verified. | 1.0 day |
| **W6 — QA, docs, release** | Docs finalized (`model-card.md` measured, build/ship reports, QA report); independent QA; license/notice/PII/secret audits; README results/screenshots/demo links; release `v1.0.0`; Pages deployed; repo metadata; final cleanup. | **G9 PASS**; QA verdict PASS; DoD checklist complete; release + Pages URL verified; tree clean. | 1.0 day |
| **Total** | Single-builder estimate. | — | **9.5 days** (range 9–11) |

**Estimates are planning values, not commitments or measured durations.** If W3 approaches timebox limits, fallbacks are: MiniLM + head instead of DistilBERT; N=150 gold size; Qwen extraction limited to gold + demo + API (never full 134,641 rows). Any fallback is recorded in model card/gate report.

## 3. Dependencies and Sequencing

```mermaid
flowchart LR
    W0["W0 Scaffold & CI<br/>0.5 d"] --> W1["W1 Fetch + audit + DS<br/>1.5 d"]
    W1 --> W2["W2 Baselines & ML<br/>1.5 d"]
    W1 --> W3["W3 Embeddings + transformer<br/>+ LLM gold + ablations<br/>2.5 d"]
    W2 --> W3
    W2 --> W4["W4 Static demo<br/>1.5 d"]
    W3 --> W4
    W2 --> W5["W5 Docker API/UI<br/>1.0 d"]
    W3 --> W5
    W4 --> W6["W6 QA + release<br/>1.0 d"]
    W5 --> W6
    W1 -. early G1/G2 gate .-> G1["G1/G2 must PASS<br/>before modeling claims"]
```

- **Critical path:** W0 → W1 → W2 → W3 → W4/W5 → W6 (≈ 9.5 d). W4 (UI shell/layout) can start against fixture-shaped demo JSON while W3 finishes, then rebind to final artifacts; W5 API skeleton can start after W2 artifacts exist.
- **Hard dependencies:** W2/W3 require W1 split manifest and audit pass; G3–G7 require saved predictions/artifacts; W4/W5 require export/evaluation artifacts; W6 requires W4+W5 smoke evidence and G9 audit.
- **Stop condition:** if W1 snapshot SHA/size/counts mismatch cannot be resolved via allowlisted fallback, stop and report a blocker rather than modeling on wrong data.

## 4. Workstreams and Work Packages

### 4.1 Workstreams

| Workstream | Scope | Primary outputs |
|---|---|---|
| A — Data & reproducibility | Allowlist fetch, manifest, schema, audit exact counts, selection bias, duplicates, PII, split manifest, fixture | G1/G2 artifacts; DS audit report; split manifest; data card evidence |
| B — ML modeling & evaluation | Features, baselines, logistic/TF-IDF/GBDT, calibration, triage threshold, slices, bootstrap/Holm, ablations | G3/G7 artifacts; model comparison; calibration/risk–coverage; error sample |
| C — AI evaluation | MiniLM embeddings/near-dup pairs, DistilBERT/MiniLM+head, Qwen extraction pipeline, gold annotation, regex baseline, ablations | G4/G5/G6 artifacts; gold/pair labels; failure taxonomy; model card evidence |
| D — Static workbench | Data export, React/Vite UI six views, accessibility, offline build, bundle budget, Playwright static | G8 static evidence; screenshots |
| E — Docker API/UI | FastAPI contract/limits/logging, Nginx web, Compose, offline/non-root, perf, Playwright Docker | G8 Docker evidence; latency log; smoke logs |
| F — Governance & release | Docs, NOTICE/license ledger, responsible use, QA, release, Pages, ship report | G9 evidence; QA/ship reports; tag/Pages URL |

### 4.2 Build work packages (for build worker)

| WP | Description | Depends on | Done when |
|---|---|---|---|
| B0.1 | Scaffold package, pyproject/uv, web Vite app, tests, CI, Docker skeletons, config | — | CI green on fixture |
| B1.1 | `fetch_assets.py` allowlist + checksum + manifest + failure tests | B0.1 | Manifest matches S7; offline fetch test passes |
| B1.2 | `audit_dataset.py` exact counts, duplicates, selection bias, PII, slices | B1.1 | G1+G2 artifacts saved and matching data card |
| B1.3 | Split manifest (normalized hash groups, chronological) + leakage tests | B1.2 | Zero group overlap; counts recorded |
| B1.4 | Redacted fixture export + scans | B1.2 | 200–500 rows, no direct identifiers, attribution |
| B2.1 | Feature builder intake-only, train-only encodings, company modes | B1.3 | Feature tests + exclusion guard pass |
| B2.2 | Baselines B0–B5 + metrics module + unit tests | B2.1 | Baseline metrics artifacts saved |
| B2.3 | Logistic/TF-IDF/GBDT + calibration + threshold on validation | B2.2 | Calibration artifacts; test-once log |
| B2.4 | Slices, bootstrap/Holm, ablations A1–A3/A8, error sampling | B2.3 | Metrics/slices/curves/bootstrap saved; G3/G7 evaluated |
| B3.1 | MiniLM embeddings cache + duplicate clustering + pair sets | B1.3 | Embeddings cached; near-dup artifacts; G5 evaluated |
| B3.2 | DistilBERT fine-tune or MiniLM+head fallback + calibration | B2.3 | Transformer metrics + mode recorded; G4a evaluated |
| B3.3 | Qwen extraction pipeline, schema, span verifier, regex baseline | B1.3 | Unit tests pass; extraction runs on sample |
| B3.4 | 150–200 gold sample + annotation + LLM eval + failure taxonomy | B3.3 | Gold artifacts; G6 evaluated |
| B3.5 | LLM feature ablation (if cohort feasible) + full ablation table A1–A9 | B3.2, B3.4 | G4 evaluated; all ablations reported |
| B4.1 | `export_demo_data.py` redacted demo JSON (80–120 cases) + aggregate | B2.4, B3.5 | Demo JSON saved, PII scan clean, size check |
| B4.2 | Six-view static UI + accessibility + states + charts | B4.1 | Static build <20 MB gz; Playwright static green; screenshots |
| B5.1 | FastAPI app endpoints + schemas/limits/timeouts/logging | B2.3, B3.4 | Contract tests pass; no raw narrative in logs |
| B5.2 | Dockerfiles, nginx proxy, Compose (builder profile), offline/non-root | B5.1 | Compose healthy; offline smoke; latency recorded |
| B5.3 | Playwright Docker + API smoke scripts + build report | B5.2, B4.2 | G8 evaluated; build report complete |
| B6.1 | Fill model-card/metrics, README results/screenshots, build report | B4.2, B5.3 | Docs consistent with artifacts |
| B6.2 | Final cleanup, license/notice/PII/secret audit, tag v1.0.0 | B6.1 | Tree clean; release artifacts ready for QA (QA may run pre-release) |

### 4.3 QA work packages (fresh QA worker)

| WP | Description | Done when |
|---|---|---|
| Q1 | Clean-checkout install/tests (`uv sync --frozen`, ruff, mypy, pytest, npm ci/lint/typecheck/build, bundle size) | Commands run; logs recorded; failures reported |
| Q2 | Re-run audit/evaluation verification and inspect `artifacts/**` vs data card, model card, gates | G1–G7 evidence cross-checked; numbers match artifacts |
| Q3 | Independent Docker build/up, endpoint contract checks, offline check, non-root, logs no-narrative check, timing verification | G8 re-verified; evidence in `qa-report.md` |
| Q4 | Playwright static + Docker UI smoke, keyboard/accessibility basics, screenshots vs running app | UI evidence confirmed |
| Q5 | Secret scan (full history), license/notice audit, PII/redaction review of fixture/demo, docs/claims review, negative-result honesty check | G9 verified; required fixes listed |
| Q6 | Write `docs/qa-report.md` verdict PASS/FAIL + gate/DoD tables + required fixes; re-review fixes | Verdict and evidence complete; coordinator confirms |

### 4.4 Ship work packages (coordinator/ship worker)

| WP | Description | Done when |
|---|---|---|
| S1 | Confirm QA PASS artifacts and gate statuses; fix/ re-review any failures | Coordinator verification recorded |
| S2 | Push public GitHub repo under configured owner, default branch; verify no secrets in history | Repo reachable; scan clean |
| S3 | Deploy static GitHub Pages build; verify HTTP 200 and working demo | Pages URL verified |
| S4 | Tag release `v1.0.0` with notes; set repo description/topics; finalize README links/badges | `gh release view v1.0.0`; README links live |
| S5 | Write `docs/ship-report.md`: exact repo/demo URLs, CI run/status, verification commands, residual risks | Ship report complete and accurate |
| S6 | Program hygiene: update project/program items, `factory/state.json` completed entry, retro lessons, trigger next round | Coordinator/factory records updated |

## 5. Resource and Environment Budget (Estimates)

| Resource | Budget |
|---|---|
| CPU | 4–8 modern cores; CPU-only; no GPU. Target hardware for latency: 4 CPU cores. |
| RAM | 8 GB minimum; 16 GB recommended for build/Docker LLM; record actual peak. |
| Disk | 8–12 GB free cache: S7 64 MB ZIP / ~463 MB uncompressed; optional live CSV 383 MB; features/embeddings ~0.5–1 GB; models ~2–5 GB; Docker images ~3–6 GB. |
| Runtime image | API target < 6 GB with quantized LLM (measure actual); static demo < 20 MB gzipped. |
| Network | Only at fetch/build stage via allowlist; runtime offline. |
| Credentials / paid APIs | None. |
| Time | 9.5 builder-days (range 9–11); QA/coordinator overhead separate. |

## 6. Risk Register

| ID | Risk | Severity | Evidence / mechanism | Mitigation | Verification |
|---|---|---|---|---|---|
| R1 | Data vintage/archive thinning | High | Live narratives removed Release 24 (Sep 2026); archive ends 2026-08-14; Aug 2026 export 1 narrative in 667,140 rows `[S5][S6][S8]`. | Pin Nov–Dec 2025 S7 with size/SHA; label historical benchmark everywhere; never claim live narrative coverage; separate optional structured track; checksum in API/UI. | G1, G9; data-vintage banner check |
| R2 | Narrative selection bias | High | Narratives 13.34% overall; 10.66% credit reporting vs 56.53% debt or credit management (money transfer 55.13%, prepaid card 56.00%); all Web-submitted. | Evaluate narrative models on narrative cohort only; structured track separate; report coverage by product; UI/API warnings; no generalization. | G2; data card + demo banner |
| R3 | Duplicate/template and AI-generated noise | High | 43.2% exact duplicate excess; max repeat 3,452; FOS AI-drafted complaint context `[S7][S11]`. | Exact+MiniLM near-dup flags; group-disjoint split; cluster-size feature with caution; never auto-reject; reviewed-pair eval. | G1, G5; cluster artifacts |
| R4 | Unverified allegations / legal/defamation risk | High | Narratives are consumer allegations; response labels company-reported; company names public. | Disclaimers ("unverified allegation", "historical association"); no merit/legal/wrongdoing claims; no company ranking; human review; responsible-use doc. | G9; QA copy review |
| R5 | Class imbalance and company concentration | High | Relief 36.5% overall but monetary 0.5%, untimely 0.26%; credit reporting 89.5%; top-3 companies 86.4%. | PR-AUC, recall@top10%, calibration, selective metrics; product/company/state/tag/length slices; company-aware vs agnostic; rare events separate; no overall accuracy claims. | G3, G7; slice tables |
| R6 | Label leakage / optimistic evaluation | High | Response/timely/public response/date sent are post-outcome; templates leak across random splits. | Exclude post-outcome fields; chronological group split; train-only encodings; validation-only calibration/threshold; test-once; leakage assertions. | G1 tests; QA check |
| R7 | LLM hallucination / ungrounded spans | High | Small local LLM can misread dates/amounts/companies or invent claims. | Constrained JSON schema; exact-substring span verification; gold set 150–200; field F1/grounding/unsupported gates; regex baseline; human-review-only; failure taxonomy. | G6; gold artifacts |
| R8 | PII exposure in narratives/demo/logs | High | CFPB publishes no direct PII but narratives can hold identifiers; 57.1% have XXXX; archive public. | PII regex audit; fixture/demo scrub + truncation ≤700 chars; no raw narrative logs; no persistence; demo PII scan; QA review. | G9; PII audit logs |
| R9 | Data terms/licensing ambiguity | Medium | CFPB data freely available but no SPDX license; model/package licenses must be traced. | Cite data-use page; attribute CFPB/no endorsement; no full dataset redistribution; verified Apache-2.0/MIT models; license ledger in NOTICE. | G9; license audit |
| R10 | CPU/time constraints and model footprint | Med–High | 134,641 narratives; DistilBERT training and 1.5B LLM on CPU; Docker image size. | MiniLM embeddings cached; bounded DistilBERT subset/epochs; Qwen only gold/demo/API; quantized GGUF; measured timings; MiniLM+head fallback; image size report. | G8 timings; fallback recorded |
| R11 | Fairness / slice disparate performance | Medium | Tags Servicemember/Older American; state skew; company policy differences. | Slice metrics/calibration by tag/state/company; report gaps; abstention/low-confidence; no discriminatory use; no automated adverse decisions. | Slice report; QA review |
| R12 | Misleading demo / overclaiming | Medium | Precomputed demo may look live; probabilities may be read as merit. | Persistent historical-snapshot banner; precomputed vs live labels; metrics with CIs and limitations; human-review badge; no "decision" output. | G8/G9; Playwright/copy review |
| R13 | Scope creep / operational misuse | Medium | Temptation to crawl all complaints, add live monitoring, rank companies, automate responses. | Explicit non-goals in PRD/README/responsible use; bounded API/demo scope; code review rejects ranking/live features. | QA scope review |
| R14 | Build stalls on heavy AI/data | Medium | Large files/LLM can consume build time. | Staged W0–W6 with early G1/G2 gate; bounded gold set/epochs/tokens; fallbacks defined; blockers reported with evidence. | Milestone exit checks |
| R15 | Gold-set small/single-annotator bias | Medium | 150–200 narratives, one annotator; limited per-field statistical power. | Stratified sampling; document single-annotator limitation; report CIs and n; optional second annotator agreement; failure taxonomy + error examples; no overclaiming generality. | G6 reporting; model card limits |
| R16 | Duplicate pair review bias | Medium | Rule-assisted single-annotator pairs may not represent full near-duplicate distribution. | Separate validation/test pair sets; positives from cluster/exact seeds + rule-assisted adjudication (builder spot-check only; no independent human review — D-002); random/blocked negatives; report sample sizes; threshold on validation only. | G5 artifacts |

## 7. Artifact and Deliverable Links

**Specification (committed):** [`prd.md`](prd.md), [`architecture.md`](architecture.md), [`data-card.md`](data-card.md), [`evaluation-plan.md`](evaluation-plan.md), [`deployment-plan.md`](deployment-plan.md), [`acceptance.md`](acceptance.md), [`program-plan.md`](program-plan.md), [`model-card.md`](model-card.md), [`responsible-use.md`](responsible-use.md), [`README.md`](../README.md), [`NOTICE.md`](../NOTICE.md), `config/default.yaml`, `.env.example`, `.python-version`, `.nvmrc`, `.gitignore`, `LICENSE`.

**Build/QA/ship to create:** `docs/build-report.md`, `docs/ship-report.md`, `docs/qa-report.md`, `docs/screenshots/`, `data/manifests/novdec2025.json`, `data/manifests/split_manifest.json`, `data/fixtures/*`, `artifacts/metrics/*`, `artifacts/slices/*`, `artifacts/curves/*`, `artifacts/demo/*`, `artifacts/gates.json`, `scripts/*`, `src/complaintops/*`, `web/*`, `docker/*`, `docker-compose.yml`, `tests/*`, `.github/workflows/ci.yml`, release `v1.0.0`, GitHub Pages demo.

**External references:** CFPB data-use/DB/FOIA pages and pinned snapshot `[S1]–[S11]` (see [`data-card.md`](data-card.md)); model cards/licenses `[S20]` (see [`NOTICE.md`](../NOTICE.md)).

## 8. Gate Tracking (Initial state — historical; final measured statuses in `artifacts/gates.json` and `docs/acceptance.md`)

| Gate | Owner | Initial status | Evidence target |
|---|---|---|---|
| G1 | W1 build | OPEN | manifests, audit, leakage tests |
| G2 | W1 build | OPEN | audit artifacts |
| G3 | W2 build | OPEN | baseline/ML metrics + bootstrap |
| G4 | W3 build | OPEN | AI/ablation metrics |
| G5 | W3 build | OPEN | duplicate pair metrics |
| G6 | W3 build | OPEN | gold metrics + latency |
| G7 | W2/W3 build | OPEN | calibration/selective metrics |
| G8 | W4/W5 build | OPEN | bundle/Playwright/Compose/latency/offline logs |
| G9 | W6/QA | OPEN | cards/licenses/PII/claims audit |

Gate status is updated only with saved evidence and is re-verified by QA in `docs/qa-report.md`.

## 9. Decision Log Template

Use for every material deviation (gate threshold changes, fallback model, scope change, data substitute, added dependency/model):

| Date (UTC) | Decision ID | Context / trigger | Options considered | Decision | Rationale / evidence | Impact (gates/docs/artifacts) | Owner | Status |
|---|---|---|---|---|---|---|---|---|
| 2026-12-30 | D-001 | Specification frozen | — | Initial plan: S7 snapshot, chronological group split, G1–G9 thresholds frozen | Round-005 research | All docs | Spec worker | Accepted |
| 2026-12-31 | D-002 | Pre-registration said human-reviewed pairs, manually annotated gold, and human-adjudicated unsupported rate; unavailable independent human labor | (a) Block pending second annotator; (b) deterministic rule reference annotation + builder spot-check, disclose limitation | Gold labels use `builder_rule_assisted_single_annotator` (high-recall deterministic rule annotator over same truncated narrative input; builder spot-check only; no second independent/human annotator; no human adjudication). Pair labels use builder rule-assisted single-annotator adjudication (exact normalized hash; template-equal distinct hash/token Jaccard ≥0.8; random/same-product-issue different hash). Unsupported rate 0.4916 is computed by the deterministic span verifier against extracted spans, not human adjudication. | `artifacts/metrics/gold.json` annotation; `data/gold/gold_annotations.jsonl`; `data/gold/reviewed_pairs.json`; `scripts/duplicate_clusters.py:361` | G5/G6 provenance and limitations in model-card, build report, acceptance; thresholds unchanged; G6 remains FAIL, G5 PASS with provenance caveat | Build-fix worker | Accepted |
| 2026-12-31 | D-003 | Stale docs reported max product narrative coverage as 55.13%; artifact shows 56.53% | Keep stale value vs correct to measured artifact | Correct max to 56.53% (debt or credit management, 385/681); money transfer remains 55.13% (3,171/5,752), prepaid card 56.00% (630/1,125) | `artifacts/metrics/audit.json` `selection_bias.by_product`; `evaluate.py` G2 check `abs(max(covs)-0.5653)<0.001` | G2 remains PASS; docs/README/aggregate text corrected | Build-fix worker | Accepted |
| 2026-12-31 | D-004 | Node version drifted from planned Node 22 LTS to Node 26 runtime/toolchain | Install Node 22 vs align docs/CI/Docker to actual Node 26 | Node 26 is the verified build/runtime toolchain: `.nvmrc`=`26`, `node:26-bookworm-slim`, CI `node-version: 26`, local Node 26.9.0/npm 12.2.1; docs updated to 26 | `.nvmrc`; `docker/Dockerfile.web`; `.github/workflows/ci.yml`; `NOTICE.md`; `docs/build-report.md` | No gate change; reproducible-environment docs now agree | Build-fix worker | Accepted |
| 2026-12-31 | D-005 | Documented typecheck scope `mypy src scripts` failed with 29 errors in 5 scripts | Narrow scope to `mypy src` vs fix scripts and keep full scope | Keep acceptance/CI/README scope `mypy src scripts` and fix all errors in `run_llm_extraction.py`, `duplicate_clusters.py`, `audit_dataset.py`, `train_ml.py`, `build_embeddings.py`; `uv run --no-sync mypy src scripts` exits 0; no scope narrowing | `uv run --no-sync mypy src scripts` (Success, 0 errors); `.github/workflows/ci.yml` runs same scope | No gate change; R3 resolved by code fix, not suppression | Build-fix worker | Accepted |
| 2026-12-31 | D-006 | `/extract` valid requests on this CPU Docker host exceed frozen 30 s p95 (measured p95 178.39 s; 1/3 call 503 timeout after 192.10 s and 2/3 200 schema-valid metadata at 55.01 s and 32.50 s in final smoke; all >30 s) | Optimize/change model vs keep frozen threshold and mark `/extract` experimental/unreliable in current CPU Docker environment | Keep frozen G8 threshold and honest G8 PARTIAL (8/9 checks true, only `/extract` latency fails); mark `/extract` **experimental/unreliable for real-model requests in the current CPU Docker environment** in README/acceptance/API/model-card/deployment docs; no fake data, timeout checks remain enabled, `/extract` valid requests return structured 503 `extract_timeout` or a late 200 with real model metadata (never fabricated schema output) | `artifacts/metrics/verification.json`, `artifacts/metrics/docker_smoke.json`, build report G8; live Docker `/extract` timing re-verified 2026-12-31 | G8 remains PARTIAL (never PASS); G6 remains FAIL; UI/docs claims narrowed | Build-fix worker | Accepted |
| 2026-12-31 | D-007 | G4 reporting mixed MiniLM calibrated PR-AUC (0.4443) against uncalibrated TF-IDF (0.4880) while delta used raw bootstrap means | Recompute/replace artifact vs label raw and calibrated values explicitly | Keep G4 FAIL and frozen threshold unchanged. Report raw/uncalibrated MiniLM test PR-AUC 0.4521727 (bootstrap resample mean 0.4522764) vs raw TF-IDF 0.4883915 (bootstrap resample mean; B4 point 0.4880176); calibrated MiniLM 0.4442559; delta −0.0361151 is paired bootstrap resample mean on raw scores. No calibrated TF-IDF artifact is stored; same validation-selected isotonic calibration recomputed from saved scores gives 0.4808980 (not used for gate). | `artifacts/metrics/ai.json`, `bootstrap.json`, `ml.json`; `scripts/evaluate.py` G4 block; regeneration 2026-12-31 | G4 remains FAIL; labels consistent in gates.json/README/model-card/acceptance/UI/aggregate | Build-fix worker | Accepted |
| | | | | | | | | |

**Rules:** no silent gate weakening; threshold changes require evidence that the original is unmeasurable/inapplicable plus honest reporting of both; fallback/distilbert-to-MiniLM-head or Qwen limits recorded as decisions with measured impact; test-set changes never allowed after test evaluation.

## 10. Completion / Retro Hooks

- After QA PASS and ship verification, coordinator records completion in `factory/state.json` (outside this repo; not modified by project workers) and updates program items.
- Retro captures reusable lessons: data-vintage governance pattern, duplicate-group split implementation, gold-set span-verification pattern, CPU model fallback decisions, Docker offline image sizing, and any gate shortfalls/negative results worth reusing.
