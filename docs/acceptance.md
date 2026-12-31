# ComplaintOps Lab — Acceptance Checklist

| Field | Value |
|---|---|
| Status | **SHIPPED (2026-12-31): public repo, CI, GitHub Pages demo, and release `v1.0.0` verified; independent QA round 3 PASS at `cbb7d60` (QA HEAD `73efe47`).** Measured gates: G1 PASS, G2 PASS, G3 PASS, G4 **FAIL (honest negative; raw vs calibrated labeled)**, G5 PASS, G6 **FAIL (honest negative)**, G7 PASS, G8 **PARTIAL** (only `/extract` latency fails: committed smoke p95 178.39 s; QA3 live 3/3 503 `extract_timeout` at 136.88–540.46 s; experimental/unreliable on current CPU Docker, D-006), G9 **PASS**. See [`qa-report.md`](qa-report.md), [`ship-report.md`](ship-report.md), `artifacts/gates.json`, and [`build-report.md`](build-report.md). |
| Version | 1.0 |
| Date | 2026-12-31 |
| Sources | Definition of Done (project-factory) + round-005 gates G1–G9 |

## 1. Evidence Rules

1. **Artifacts over prose.** A requirement is satisfied only by a repo artifact, command output/log, CI run, screenshot, or verified URL that a fresh QA worker can reproduce. Worker prose ("tested", "works") is never evidence.
2. **Exact evidence pointers.** Each checked item records: command run, exit code/output path, artifact path, and commit SHA. Logs live in `docs/evidence/` or `docs/build-report.md` / `docs/ship-report.md` / `docs/qa-report.md`.
3. **No invented numbers.** Measured values come from saved artifacts (`artifacts/**`). Planned gates stay labeled OPEN until measured; failures reported as FAIL/PARTIAL with exact shortfall.
4. **QA independence.** QA runs checks fresh, not by reading builder summaries. QA writes `docs/qa-report.md` with verdict `PASS`/`FAIL`, evidence, and required fixes. Coordinator verifies PASS artifacts before ship.
5. **Status vocabulary:** `OPEN` (not yet verified), `PASS`, `FAIL`, `PARTIAL` (part met, exact gap stated), `N/A` (with reason).

## 2. Frozen Gates G1–G9 (Build Evidence Recorded)

| Gate | Frozen requirement | Status | Required evidence / artifact | Verification | Owner phase |
|---|---|---|---|---|---|
| **G1 — Reproducibility/data** | `[S7]` pinned by size 63,867,562 and SHA-256 `44fd05c0…49e7`; audit counts match data card exactly; manifest + offline fetch test; zero duplicate-hash group overlap; no post-outcome features; raw full data never committed. | **PASS** | `data/manifests/novdec2025.json`, `data/manifests/split_manifest.json`, `artifacts/metrics/audit.json` (`all_checks_pass=true`), `tests/test_normalize_splits.py`, `tests/test_fixture_features.py`, build report §3–§4 | Checks in `audit.json` all true; overlap checks train/val/test all 0; tests pass; `git ls-files` raw scan | Build evidence; QA re-run |
| **G2 — DS audit** | Saved selection-bias, duplicate, PII/redaction, EDA/slice artifacts; reproduce duplicate excess 58,117 (43.2%), product narrative coverage 10.66%–56.53%, top-3 company share 86.4%, state/tag counts; redaction/PII scan report; data-card limits. | **PASS** | `artifacts/metrics/audit.json`, `artifacts/slices/audit_*.csv`, build report audit tables, `docs/data-card.md` | Measured max product coverage **56.53%** (debt or credit management); money transfer 55.13%, prepaid card 56.00%; corrected stale 55.13% in `evaluate.py` and docs | Build evidence; QA re-run |
| **G3 — ML advantage** | Best non-AI structured/text ML beats prevalence and structured empirical-rule baselines by ≥ +0.03 PR-AUC on primary group-disjoint test, 95% paired-bootstrap CI > 0, Holm p < 0.05; recall@top 10% improves ≥ 10% relative vs prevalence/rule where defined. | **PASS** | `artifacts/metrics/ml.json`, `bootstrap.json`, `gates.json`, build report §5 | G3a Δ +0.2474 CI [+0.2453,+0.2494]; G3b Δ +0.2250 CI [+0.2230,+0.2271]; Holm p 0.007992; recall@top10% +77.8% / +65.5%; n=492,916 | Build evidence; QA re-run |
| **G4 — AI contribution** | Narrative PR-AUC ≥ +0.02 over TF-IDF+logistic (CI > 0) via MiniLM/transformer, OR structured PR-AUC ≥ +0.01 with LLM-extracted fields (CI > 0); removal ablations show measurable delta; all ablations reported. | **FAIL** | `artifacts/metrics/ai.json`, `ablations.json`, `bootstrap.json`, build report §5–§7 | G4a raw/uncalibrated MiniLM+head 0.4521727 (resample mean 0.4522764) vs raw TF-IDF 0.4880176 (resample mean 0.4883915), raw Δ **−0.0361** CI [−0.0433,−0.0289] (significant negative); calibrated MiniLM 0.4442559; no calibrated TF-IDF artifact stored (recomputed 0.4808980); G4b **not evaluated** (underpowered, n=150<1,000); DistilBERT not run; negative result disclosed | Build evidence; QA re-run |
| **G5 — Duplicate AI** | Hybrid exact-hash + MiniLM improves reviewed-pair F1 by ≥ +0.10 over exact-hash-only with precision ≥ 0.85 (threshold on validation pairs); exact-hash group split verified. | **PASS** | `artifacts/metrics/duplicates.json`, `data/gold/reviewed_pairs.json`, `artifacts/models/near_dup_clusters.json`, split manifest | Exact F1 0.6667; hybrid F1 0.9971, precision 0.9942, recall 1.0; Δ +0.3304 CI [+0.2690,+0.4035]; threshold 0.86 validation-only; pairs val 230/test 360; ARI 0.4065; TF-IDF cosine also 1.0 F1 disclosed | Build evidence; QA re-run |
| **G6 — LLM extraction** | On 150–200 narrative gold set: JSON schema validity ≥ 99%; field micro-F1 ≥ 0.80 (per-field dates/amounts/companies/relief/category); span grounding ≥ 95%; unsupported ≤ 5%; latency recorded. | **FAIL** | `artifacts/metrics/gold.json`, `data/gold/gold_annotations.jsonl`, `artifacts/gates.json`, `artifacts/models/llm_gold_outputs.json`, build report §6 | Full 150-case extraction completed (14,085.4 s CPU): gold size 150 PASS, latency recorded PASS (mean 93.70 s, p50 68.93 s, p95 223.21 s, max 333.30 s), but schema 0.7133 (<0.99), field micro-F1 0.3207 (<0.80), grounding 0.5084 (<0.95), unsupported 0.4916 (>0.05) → 2/6 checks, **FAIL**; regex baseline micro-F1 0.7609; failure taxonomy/report in gold.json; single-annotator rule-assisted gold limitation disclosed; no test tuning | Build evidence; QA re-run |
| **G7 — Calibration/selective** | Validation-calibrated primary model: ECE ≤ 0.05 OR ≥ 30% relative ECE reduction vs uncalibrated; Brier skill > 0; relative selective-error improvement ≥ 15% at 80% coverage; reliability plot saved. | **PASS** | `artifacts/metrics/calibration.json`, `curves/ml_curves.json`, `calibration_bins.json`, build report §5 | ECE 0.02167 (uncalibrated 0.05157; −58.0% relative); Brier skill 0.27968; selective error 0.23868 vs 0.28668 full, +16.74% relative at 80% coverage; curves saved | Build evidence; QA re-run |
| **G8 — Demo & Docker** | Static build < 20 MB gzipped, no backend/network, Playwright smoke (navigation, filters, evidence card, duplicate view, calibration view, accessibility basics); Docker Compose healthy; `/health`, `/model-info`, `/audit`, `/metrics` pass; `/score` p95 ≤ 2 s on 4-core CPU; `/extract` p95 ≤ 30 s ≤1,500-token narrative; offline/no network verified; no secrets; non-root. | **PARTIAL** | `artifacts/metrics/verification.json`, `docker_smoke.json`, `offline_proof.json`, `docker_meta.json`; Playwright/static logs; screenshots | Static build **190,803 gzip bytes** (0.91% of 20 MB) and **10/10** Playwright static tests passed; Docker Compose healthy (API uid 10001, web uid 101, read-only/cap-drop); headers exactly once on `/`, assets, `/health.txt`, `/api/*`; `/extract` experimental/unreliable for real-model requests in current CPU Docker (D-006; only `extract_p95_le_30s` false; 8/9 checks true); `/score` p95 10.2 ms (n=30); extract p95 178.39 s (1/3 503 extract_timeout at 192.10 s; 2/3 200 schema-valid metadata at 55.01 s and 32.50 s, grounding 0.6; all >30 s); offline network-none proof pass; secret scan 143 files/0 hits; raw scan 0 paths | Build evidence; QA re-run |
| **G9 — Governance/honesty** | Model/data cards, license/attribution audit, no secrets, no raw full data in repo, no re-identification, no company wrongdoing/ranking claims, no automated adverse decisions, PII-redacted fixtures/demo, negative results and data vintage documented. | **PASS** | `NOTICE.md`, `licenses/ledger.json`, `docs/model-card.md`, `docs/data-card.md`, `docs/responsible-use.md`, PII/secret scan logs, QA doc review | Build evidence: cards/licenses/NOTICE present; demo redaction scan 0 violations; secret scan 143 files/0 hits; 0 raw/model paths tracked; G4/G6 failures and data vintage documented; no company ranking/automated adverse-decision claims; QA round 3 PASS (verdict PASS at QA HEAD `73efe47`, report `cbb7d60`) | Build, QA, Ship |

## 3. Definition of Done Mapping

Build-phase evidence is recorded in §2, §11, [`build-report.md`](build-report.md), and `artifacts/gates.json`. Status column below records **final QA/ship sign-off**: QA round 3 PASS at QA HEAD `73efe47` (report commit `cbb7d60`, [`qa-report.md`](qa-report.md)) and SHIP verification in [`ship-report.md`](ship-report.md) (public repo, CI, Pages, release `v1.0.0`). Program-hygiene rows are coordinator-owned (`N/A`).

### 3.1 Business and program

| DoD item | Evidence required | Verification / path | Phase | Status |
|---|---|---|---|---|
| Problem statement, target user/persona, workflow, enterprise use case explicit | [`prd.md`](prd.md) §§1–4; personas, workflow, business case (cited; no invented ROI) | QA doc review; verify citations resolve | Build | PASS |
| Business value, KPI/ROI hypothesis, success metrics, scope, non-goals, assumptions, risks documented | `prd.md` §§4–5, 8–9; [`program-plan.md`](program-plan.md) risks; no achieved metric claimed pre-build | QA doc review; grep for unsupported ROI/achieved claims | Build | PASS |
| Market/trend claims cite real sources with dates/links in research report and README | [`README.md`](../README.md) citations + [`data-card.md`](data-card.md) sources + [`prd.md`](prd.md) sources; `NOTICE.md` provenance | Check each claim (6,635,400 2025 complaints [S10], FOS 2026 [S11], Release 24 [S5], archive [S6]/[S8]) has date+URL | Build | PASS |
| Architecture diagram and component responsibilities documented | [`architecture.md`](architecture.md) Mermaid diagrams, repo layout, module responsibilities, layers | QA diagram reflects actual repo/tree and artifacts | Build | PASS |
| Data card: source, URL, license/terms, size, schema, collection date, limitations, PII/compliance handling | [`data-card.md`](data-card.md): S7 URL/bytes/hash, 16-field schema, 2026-12-30 verification, verified counts, license/no-SPDX caveat, PII/redaction, non-claims | QA cross-check against manifest/audit artifacts after W1 | Build, QA | PASS |
| Evaluation plan compares naive baseline with metrics, slices, acceptance thresholds | [`evaluation-plan.md`](evaluation-plan.md): baselines B0–B5, metrics, slices, ablation list, G1–G9 frozen | QA checks metric definitions match code and gate table matches artifacts | Build, QA | PASS |
| Deployment/operations plan covers environment, cost, monitoring, rollback, secrets handling | [`deployment-plan.md`](deployment-plan.md): toolchain pins, static + Docker, resource/latency budgets, `/health`/logs, rollback via tag, `.env.example` no secrets | QA doc review + Docker/offline smoke | Build, QA | PASS |

### 3.2 Engineering quality

| DoD item | Evidence required | Verification / path | Phase | Status |
|---|---|---|---|---|
| Reproducible environment (lockfile, pinned versions, `.python-version` or equivalent) + clean-checkout setup commands | `.python-version` (`3.11`), `.nvmrc` (`26`; Node 26.9.0 / npm 12.2.1; D-004), `pyproject.toml` + `uv.lock`, `web/package.json` + `web/package-lock.json`, README quickstart; pinned model/data manifests | Clean-checkout run documented in build report (`uv sync --frozen`, `npm ci`); CI clean `npm ci` + pip install passed; fresh local venv not rerun in QA3 | Build, QA | PASS (CI fresh install; local clean venv not rerun) |
| Code modular, typed, formatted, linted, free of dead code/secrets | `src/complaintops/`, `scripts/`, `web/src/`; ruff/format/mypy/eslint/tsc logs; secret scan clean | Commands in §8; review diffs for dead code; `detect-secrets`/gitleaks or equivalent | Build, QA | PASS |
| Automated tests cover critical data, model/evaluation, API/UI logic; pass locally and CI | `tests/` (data/splits/metrics/calibration/span/redaction/API), `web/tests/` Playwright; pytest + Playwright output; CI run link/status | Run §8 commands; CI check on push/PR | Build, QA | PASS |
| CI workflow runs install, lint, typecheck/tests, build on push/PR; result verified | `.github/workflows/ci.yml`; CI run URL/status in ship report; no skipped required jobs without note | Inspect workflow file + recent CI run | Build, QA, Ship | PASS (CI run 52928280941 success; see ship-report) |
| Input validation/error handling at trust boundaries; no hardcoded credentials; `.env.example` only | Pydantic schemas + caps + tests (`422`/`413`/`429`); secret scan; `.env.example` no secret values | API contract tests; `git grep` secret patterns; review `.env.example` | Build, QA | PASS |
| Logging/observability and health check exist; performance/cost characteristics documented | `/health` endpoint + Compose healthcheck; logging spec (length/hash/status only) with test; latency/size/memory evidence in build report | Run `curl /health`; inspect logs for raw narrative absence; read build report | Build, QA | PASS |
| Dockerfile + docker-compose (or equivalent one-command runtime) build; local smoke passes (`docker compose up` + endpoint/UI check) | `docker/Dockerfile.api`, `docker/Dockerfile.web`, `docker-compose.yml`, `docker/nginx.conf`; compose smoke log + UI screenshot | Run compose smoke (§7); QA re-runs | Build, QA | PASS (G8 PARTIAL; `/extract` unreliable; see ship-report) |
| Sample/demo data included or reproducibly generated; no paid/private API for core demo | `data/fixtures/` redacted fixture; `artifacts/demo/*.json`; `scripts/export_demo_data.py`; static build contains demo; offline smoke works | Inspect fixture/demo provenance + script; run demo with network disabled | Build, QA | PASS |
| Accessibility and security basics: no secrets, injection, unsafe deserialization, unvalidated model inputs | Playwright keyboard/a11y smoke + contrast/text risk badges; secret scan; API rejects unknown/forbidden fields, caps, no pickle/eval/URL fetch; non-root container | QA runs smoke + code review of input/model loading paths | Build, QA | PASS |

### 3.3 AI/DS solution quality

| DoD item | Evidence required | Verification / path | Phase | Status |
|---|---|---|---|---|
| Reproducible pipeline data → features → train/fit → evaluation → inference/dashboard/API | `scripts/*` + `src/complaintops/` + `config/default.yaml`; one-command/ordered pipeline documented in build report with seeds, manifests, artifact hashes | QA reruns key stages from cache (or full audit if time) and checks deterministic artifacts | Build, QA | PASS |
| Baseline implemented; final approach beats or clearly explains performance vs baseline on held-out data | B0–B5 artifacts (`artifacts/metrics/baselines.json`), ML/AI results, G3/G4 measured status + honest explanation if shortfall | Inspect gate report + metrics; verify held-out primary split used; no test tuning | Build, QA | PASS |
| Model/analysis card with assumptions, metrics, error analysis, limitations, bias/fairness/robustness notes, intended use | [`model-card.md`](model-card.md) filled with measured results; error gallery + slice gap notes; [`data-card.md`](data-card.md) audit results | QA compares model-card numbers to artifacts; ensures failure modes/non-claims retained | Build, QA | PASS |
| Evaluation artifacts (metrics, confusion matrix/plots/reports) saved and reproducible by one command | `artifacts/metrics/*.json`, `artifacts/slices/*.csv`, `artifacts/curves/*.json`, `artifacts/gates.json`, reliability/risk–coverage plots, evaluation report; `evaluate.py` command documented | Re-run `uv run python scripts/evaluate.py` from saved predictions; compare outputs | Build, QA | PASS |
| Inference/demo works end-to-end on sample; outputs validated and explained for users | Playwright static + Docker smoke; sample `/score`, `/similar`, `/extract` outputs validated; UI evidence card spans/badges; disclaimers/data-vintage visible | QA executes end-to-end on fixture/demo and inspects labels/explanations | Build, QA | PASS (G8 PARTIAL; `/extract` experimental/unreliable) |

### 3.4 Product and UX

| DoD item | Evidence required | Verification / path | Phase | Status |
|---|---|---|---|---|
| Usable interface: web dashboard/API/CLI with clear labels, empty/error/loading states, instructions | Six-view static workbench in `web/`; API contract implemented; screenshots; empty/error/loading states; use instructions in UI/README | Playwright checks empty/error/loading and navigation; QA manual look | Build, QA | PASS |
| README quickstart, architecture, results, demo link/screenshots, limitations, license | [`README.md`](../README.md): tagline, problem, pillars, quickstart (final commands), results tables (measured only), demo link/screenshot, limitations, attribution, license, docs links | QA checks README against actual artifacts; no invented results | Build, Ship, QA | PASS (final links/badges and QA3 residual risks in README) |
| Screenshots or static demo assets demonstrate working product (not just diagrams) | Screenshots of all six views + Docker UI saved in repo (`docs/screenshots/` or `web/` assets); referenced in README/build report | QA opens screenshots and compares to running demo | Build, Ship, QA | PASS (screenshots present; QA3 did not pixel-review) |
| User-facing copy and documentation clear, accurate, free of unsupported claims | Claims audit: numbers match artifacts; planned vs measured labels; no company ranking/merit/legal claims; no CFPB endorsement implication; disclaimer present | QA doc/copy review + grep for suspicious claims | QA | PASS |

### 3.5 Deploy and publish

| DoD item | Evidence required | Verification / path | Phase | Status |
|---|---|---|---|---|
| Local full-stack deployment verified with commands/evidence in `docs/build-report.md` / `docs/ship-report.md` | Build report: compose build/up logs, health/curl outputs, static build log, bundle size, timings, screenshots; ship report: final verification | QA re-runs compose + static smoke locally | Build, Ship, QA | PASS (QA3 + SHIP smoke; see ship-report) |
| Public GitHub repository exists under configured owner, default branch pushed, no secrets in history | Repo URL in ship report; `git remote -v`, default branch HEAD; full-history secret scan clean | Ship pushes; QA checks URL reachable + secret scan | Ship, QA | PASS (SHIPPED: https://github.com/apipidata/complaintops-lab, public main pushed; history scan reviewed) |
| Public demo: GitHub Pages static demo/landing or verified public URL returns HTTP 200; if compute credentials absent, fallback documented clearly | Pages URL returns 200; demo loads and works; fallback tier (static precomputed) clearly documented in README/ship report | `curl -I`/browser check; QA opens Pages URL | Ship, QA | PASS (SHIPPED: https://apipidata.github.io/complaintops-lab/ HTTP 200; static precomputed tier only) |
| Release `v1.0.0` with notes; repo description/topics set; README includes repo/demo links and badges | `gh release view v1.0.0`; repo description/topics metadata; README links/badges | Ship updates metadata/release; QA verifies URLs | Ship, QA | PASS (SHIPPED: release v1.0.0, description/topics set; see ship-report) |
| `docs/ship-report.md` records exact repo URL, demo/deploy URL, CI run/status, verification commands, residual risks | `docs/ship-report.md` complete with exact URLs, CI status, commands/results, residual risks/gate statuses | QA reads report and opens URLs | Ship, QA | PASS (SHIPPED: docs/ship-report.md with URLs/checks/risks) |

### 3.6 Independent QA

| DoD item | Evidence required | Verification / path | Phase | Status |
|---|---|---|---|---|
| Fresh QA worker ran tests, lint/typecheck, Docker smoke, secret scan, and reviewed docs/claims | `docs/qa-report.md` with command logs/paths, timestamps, commit SHA; independent from builder | Coordinator confirms fresh QA session ran commands | QA | PASS (QA round 3 PASS at cbb7d60) |
| `docs/qa-report.md` has verdict PASS/FAIL, evidence, required fixes | QA report with verdict, gate table G1–G9, DoD table, evidence, findings/required fixes | Coordinator reviews report | QA | PASS (verdict PASS, no required fixes) |
| Coordinator verified PASS artifacts before advancing to ship; failures fixed and re-reviewed | Coordinator confirmation/notes in QA/build/ship reports or program log; re-review evidence for fixes | Coordinator checks evidence directly | QA/Coordinator | PASS (coordinator advanced QA PASS to SHIP per dispatch) |

### 3.7 Program hygiene (coordinator/factory-owned; outside repo)

| DoD item | Evidence required | Verification / path | Phase | Status |
|---|---|---|---|---|
| Project item updated through phases and marked done after retro; program item commented | Factory state/program comments | Coordinator | Program | N/A (coordinator) |
| `factory/state.json` completed entry recorded; retro lessons captured when reusable | `factory/state.json` (read-only to project workers; updated by coordinator) | Coordinator | Program | N/A (coordinator) |
| Next research round starts automatically after completion | Coordinator review round-006 | Coordinator | Program | N/A (coordinator) |

## 4. Slice, Sample-Size, and Reporting Requirements

- [ ] Slices reported for product, company group (top-3 bureaus / other top-10 / rest; leave-one-major-company-out diagnostic), state, channel, tags (Servicemember / Older American / none), narrative length bins, redaction flag, duplicate flag, month, split.
- [ ] Every slice row includes `n`, positive rate, metric, 95% CI; slices with `n < 30` marked suppressed with a note (no metric claim).
- [ ] Worst-slice gap vs overall reported; credit-reporting vs non-credit-reporting reported separately.
- [ ] Primary group-disjoint results and secondary temporal-all December results reported separately; never mixed.
- [ ] Company-aware and company-agnostic variants both reported; no company ranking output.
- [ ] LLM gold set n=150–200, sampling stratified across product/length/duplicate flag, sample provenance saved; single-annotator limitation documented.
- [ ] Duplicate reviewed pairs: ≥200 validation pairs and ≥300 test pairs (≥100 positives), or exact shortfall reported; threshold from validation only.
- [ ] Ablations A1–A9 all reported with deltas and CIs, including null/negative results.
- [ ] Rare events (monetary relief 5,013; untimely 2,581) reported separately, not merged into headline claims.

## 5. Negative-Result and Honesty Checks

- [ ] `artifacts/gates.json` lists each gate with status `PASS|FAIL|PARTIAL`, threshold, measured value, and evidence paths.
- [ ] Any shortfall is stated with numbers/sample size/CIs (e.g., "G4 FAIL: PR-AUC delta +0.01, CI includes 0").
- [ ] No test-set tuning: confirm calibration/threshold/hyperparameters from validation only and test scored once.
- [ ] If G4 fails: docs/UI state predictive AI advantage not demonstrated; AI limited to assistive duplicate/evidence tooling.
- [ ] If G6 fails: LLM fields excluded from decision features; evidence cards marked experimental.
- [ ] No unsupported claims of production readiness, savings, regulatory approval, or company wrongdoing/ranking.
- [ ] Data vintage (Nov–Dec 2025 snapshot; live narratives removed Sep 2026; archive tail thinning) stated in UI/API/docs.
- [ ] Limitations, selection bias, duplicate noise, and class/company skew appear alongside results.

## 6. License, Attribution, and Notice Audit

- [ ] `NOTICE.md` present with CFPB attribution, public-data statement/data-use links, FOIA archive link, **no standard SPDX license caveat**, and no-endorsement statement.
- [ ] Data uses the pinned `[S7]` URL, byte size, and SHA-256 in `NOTICE.md`, data card, and manifest; no unverified dataset substituted.
- [ ] Model notices: MiniLM (`sentence-transformers/all-MiniLM-L6-v2`, Apache-2.0), DistilBERT (`distilbert/distilbert-base-uncased`, Apache-2.0), Qwen (`Qwen/Qwen2.5-1.5B-Instruct`, Apache-2.0); optional BGE (`BAAI/bge-small-en-v1.5`, MIT) only if used; pinned revisions/checksums recorded at build.
- [ ] Dependency license ledger finalized from `uv.lock`/`package-lock.json`; all permissive (MIT/BSD/Apache-2.0); no new unlisted package/model.
- [ ] `LICENSE` unchanged MIT; third-party notices/licenses copied into repo or pointed to with exact versions.
- [ ] No full raw data or model binaries committed; `git ls-files` check for `*.zip`, `*.parquet`, `*.safetensors`, `*.gguf`, `*.bin`, raw CSVs (fixture exception only, small/redacted).
- [ ] Demo/fixtures carry attribution and no-endorsement notice; no CFPB logo implying endorsement.

## 7. PII/Redaction Checks

- [ ] Audit artifact records `XXXX` stats (76,878 / 57.1%) and regex PII-category counts (no raw excerpts in logs/artifacts).
- [ ] Fixture (200–500 rows) scanned: no direct identifiers, Complaint IDs removed/replaced, narratives truncated/redacted, attribution header present.
- [ ] Demo JSON (80–120 cases) scanned: excerpts ≤700 chars, redacted, no raw Complaint IDs, no ZIP/raw account-like identifiers, no names/emails/phones, no re-identification hints.
- [ ] API responses/scored data: narrative not echoed in `/score`; `/extract` returns spans from user input only; no persistence; logs contain no raw narrative (grep log sample).
- [ ] Demo/fixture use only public fields and redacted text; no attempt to link to individuals; state/tags only as public fields.
- [ ] PII scan command/log in build/QA report (e.g., `uv run python scripts/audit_dataset.py --pii-check` + fixture/demo scan test).

## 8. Code, Type, Test, and CI Checks (Planned Commands)

| Check | Command (planned; implemented at build) | Pass criterion | Evidence |
|---|---|---|---|
| Python install | `uv sync --frozen --extra dev` | exit 0 from clean checkout | build/QA log |
| Lint/format | `uv run ruff check . && uv run ruff format --check .` | exit 0, no unexplained ignores | log |
| Typecheck | `uv run mypy src scripts` | exit 0 | log |
| Unit/integration tests | `uv run pytest -q` | all pass (fixture-based in CI; full-snapshot audit in build) | pytest log |
| Web install/build | `cd web && npm ci && npm run lint && npm run typecheck && npm run build` | exit 0 | log |
| Bundle budget | `cd web && npm run test:bundle-size` | gzipped dist < 20 MB | size output |
| Playwright static | `cd web && npx playwright test --project=static` | all smoke tests pass; no console errors; no external network requests | Playwright report + screenshots |
| Playwright Docker | `cd web && BASE_URL=http://localhost:8080 npx playwright test --project=docker` | pass | report |
| Secret scan | `gitleaks detect --no-git` / full-history scan | zero findings (or only documented dummy test values) | scan log |
| Accessibility smoke | Playwright keyboard/focus/heading/contrast checks + manual keyboard pass | no keyboard traps; landmarks/labels present; text risk badges | report notes |
| CI | GitHub Actions on push/PR | required jobs green | CI run URL/status |
| Offline check | runtime with network disabled (`--network none`/internal) hitting `/health`, `/model-info`, `/score`, `/extract` | pass, no download attempts | offline smoke log |
| Docker non-root | `docker compose exec api id -u` (and web) | non-zero UID; read-only mounts verified | smoke log |

## 9. Smoke Test Steps (Static, Docker, Offline)

**Static (GitHub Pages / local `vite preview`):**

1. `cd web && npm ci && npm run build && npm run preview` (or deploy to Pages).
2. Playwright: load page; assert data-vintage banner + disclaimer; navigate all six views (Triage, Evidence Card, Duplicate/Template Inspector, Metrics & Calibration, Error Gallery, Data & Model Card); apply product/company-group/state/duplicate/risk filters; open a case detail; verify evidence span highlight and schema/grounding badge; verify duplicate cluster view; verify calibration/risk–coverage chart renders; verify error gallery entries; verify model/data card content; keyboard-tab through filters/list/detail; assert zero external requests and no console errors.
3. Assert built `dist` gzipped size < 20 MB; verify no raw narrative/PII via scan.
4. Capture screenshots of all views for README/build report.

**Docker Compose:**

1. `docker compose up -d --build`; `docker compose ps` shows api healthy, web up.
2. `curl -fsS http://localhost:8000/health | jq` → `status=ok`, `offline=true`, model ids + artifact hashes.
3. `curl -fsS http://localhost:8000/model-info | jq`; `curl -fsS http://localhost:8000/audit | jq`; `curl -fsS http://localhost:8000/metrics | jq`.
4. `GET /complaints?limit=5&risk_band=high`; `GET /complaint/demo-001`; unknown id → 404.
5. `POST /score` valid sample → probability/band/calibration; post-outcome field → 422; narrative >8,000 chars → 422; body >64 KB → 413.
6. `POST /similar` with demo id and with narrative (`k=5`); unknown id → 404.
7. `POST /extract` with ≤1,500-token sample → schema/grounding metadata; >1,500 tokens → 422; check latency; no raw narrative in api logs (`docker compose logs api`).
8. Open `http://localhost:8080` in Playwright; run docker UI smoke; verify disclaimer/banner.
9. Record timings for `/score` and `/extract` on the 4-core CPU target (multiple requests, p50/p95) and Docker image sizes in build report.

**Offline:**

- Run api container with no network (`docker run --network none ...` or Compose `internal: true` network) and repeat `/health`, `/model-info`, `/audit`, `/score`, `/extract`; assert success and no download logs. Record output.

## 10. Demo, Repo, and Release Checks

- [ ] Static demo deployed; public URL returns HTTP 200 (or documented static fallback tier) and works offline; 80–120 cases present, precomputed labels visible.
- [ ] All six UI views verified with screenshots; responsive/mobile and keyboard basics pass; no color-only encoding.
- [ ] Repo tree clean at release; no raw data/model binaries/secrets in working tree or git history; lockfiles committed; `.gitignore` effective.
- [ ] README final: tagline, problem, architecture, quickstart verified commands, measured results (only from artifacts), demo link/screenshots, limitations, data/model attribution, license, docs links, badges; no placeholder numbers presented as results.
- [ ] `docs/build-report.md`, `docs/ship-report.md`, `docs/qa-report.md` complete with exact URLs, commands, exit codes, CI run/status, gate statuses, residual risks.
- [ ] GitHub repo under configured owner with description/topics; release `v1.0.0` with notes; Pages enabled; links verified.
- [ ] Gate ledger `artifacts/gates.json` matches build report and QA verdict; every FAIL/PARTIAL has exact shortfall and mitigation documented.

## 11. Gate Ledger (measured; machine-readable: `artifacts/gates.json`)

| Gate | Threshold (frozen) | Measured | CI / n | Status | Evidence path |
|---|---|---|---|---|---|
| G1 | size/SHA match; exact audit counts; zero leakage; no post-outcome features; no raw data committed | 63,867,562 bytes/SHA match; 1,009,132 rows; overlap 0/0/0; manifest audit true; raw scan 0 | — | **PASS** | `data/manifests/novdec2025.json`, `split_manifest.json`, `audit.json` |
| G2 | audit artifacts reproduced; PII/selection-bias/duplicate reports saved | counts reproduced; duplicate excess 58,117 (43.2%); coverage 10.66%–56.53%; top-3 86.4%; PII/slices saved | — | **PASS** | `artifacts/metrics/audit.json`, `artifacts/slices/audit_*.csv` |
| G3 | ≥ +0.03 PR-AUC vs prevalence & rule; CI > 0; Holm p < 0.05; recall@top10% ≥ +10% rel. | G3a Δ +0.2474 CI [+0.2453,+0.2494]; G3b Δ +0.2250 CI [+0.2230,+0.2271]; Holm p 0.007992; recall +77.8%/+65.5% | n=492,916 | **PASS** | `ml.json`, `bootstrap.json`, `gates.json` |
| G4 | ≥ +0.02 narrative PR-AUC vs TF-IDF+logit (CI > 0) OR ≥ +0.01 structured PR-AUC with LLM fields (CI > 0); ablations | MiniLM+head 0.4522 vs TF-IDF 0.4880: Δ **−0.0361** CI [−0.0433,−0.0289]; G4b not evaluated; DistilBERT not run | n=38,396 test narratives; G4b n=150 <1,000 | **FAIL** | `ai.json`, `ablations.json`, `bootstrap.json` |
| G5 | F1 ≥ +0.10 vs exact-hash; precision ≥ 0.85 on reviewed pairs | Δ +0.3304 CI [+0.2690,+0.4035]; precision 0.9942; recall 1.0; F1 0.9971; thr 0.86; ARI 0.4065 | pairs val 230/test 360 | **PASS** | `duplicates.json`, `data/gold/reviewed_pairs.json`, clusters |
| G6 | schema ≥ 99%; field micro-F1 ≥ 0.80; grounding ≥ 95%; unsupported ≤ 5%; latency; n = 150–200 | 150 gold; schema 0.7133; field micro-F1 0.3207; grounding 0.5084; unsupported 0.4916; latency p50 68.93 s / p95 223.21 s (2/6 checks) | n=150 | **FAIL** | `artifacts/metrics/gold.json`, `gold_annotations.jsonl`, `llm_gold_outputs.json` |
| G7 | ECE ≤ 0.05 or ≥ 30% rel. ECE reduction; Brier skill > 0; ≥ 15% rel. selective-error improvement @80% | ECE 0.02167 (−58.0%); Brier skill 0.27968; selective +16.74% @80%; curves saved | test n=494,360 (primary) | **PASS** | `calibration.json`, `curves/ml_curves.json` |
| G8 | static < 20 MB gz, offline, Playwright; compose healthy; `/score` p95 ≤ 2 s; `/extract` p95 ≤ 30 s; no secrets; non-root | 190,803 gz (0.91%); static Playwright 10/10; compose healthy; 25/26 smoke (endpoint contract 25/25); score p95 10.2 ms; extract p95 178.39 s (1/3 503 extract_timeout at 192.10 s, 2/3 200 schema-valid metadata at 55.01 s and 32.50 s, grounding 0.6; all >30 s; only latency fail); offline network-none pass; non-root 10001/101; secret scan 0 hits; 8/9 checks | score n=30; extract n=3 | **PARTIAL** | `artifacts/metrics/verification.json`, `docker_smoke.json`, `offline_proof.json`, `docker_meta.json` |
| G9 | cards, licenses, PII, no secrets/raw data/claims violations, negative results/vintage documented | cards + ledger + NOTICE present; demo redaction 0 violations; secret scan 143 files/0 hits; 0 raw/model paths tracked; G4/G6 negative + vintage documented; no ranking/adverse-decision claims | — | **PASS** | NOTICE, ledger, cards, scans, docs |

## 12. SHIP Addendum (2026-12-31)

- **QA round 3:** PASS verdict, report commit `cbb7d60fe4f18d96184da261188941175a8962cd` (QA HEAD `73efe47`), [`qa-report.md`](qa-report.md); preserved byte-identical.
- **Publication (verified):** public repo <https://github.com/apipidata/complaintops-lab> default branch `main`; GitHub Pages demo <https://apipidata.github.io/complaintops-lab/> HTTP 200 with public Playwright smoke (six views, 100 cases, filter/toggle/detail, bundled JSON 200, zero external requests/console errors; static precomputed tier only); release <https://github.com/apipidata/complaintops-lab/releases/tag/v1.0.0> (`v1.0.0`); repo description and topics set.
- **CI/Pages:** CI run <https://github.com/apipidata/complaintops-lab/actions/runs/52928280941> success for `cbb7d60` (Python checks, Web build/Playwright, Docker compose config/build); Pages workflow run <https://github.com/apipidata/complaintops-lab/actions/runs/52928280836> success (build + deploy). SHIP release commit `94c950d`: CI run <https://github.com/apipidata/complaintops-lab/actions/runs/52931042319> success (Python, Web/Playwright, Docker config/build) and Pages workflow run <https://github.com/apipidata/complaintops-lab/actions/runs/52931042315> success (build + deploy). Post-release docs commits re-verified green after push.
- **SHIP local verification:** pytest 37 passed (1 Starlette/httpx deprecation warning); ruff check/format and mypy passed; web lint/typecheck/build/bundle (190,803 gzip bytes = 0.91% of 20 MB) passed; Playwright static 10/10; `docker compose config -q` exit 0; local compose `up -d --build --wait` exit 0 in 199 s (both healthy, ports 18000/18090 override because host 127.0.0.1:8080 is shadowed); smoke `--skip-extract --score-n 10` all 22 checks true (score p50 70.5 ms / p95 87.5 ms; `/similar` 200; web/proxy checks 200); five security headers exactly once on `/`, `/health.txt`, `/api/model-info`, JS and CSS; containers non-root/read-only/cap-drop/no-new-privileges; assets bind mount read-only.
- **Residual risks / unverified items:** `/extract` remains experimental/unreliable (QA3 live 3/3 503 `extract_timeout` at 136.88–540.46 s; committed smoke 1×503/2×200 p95 178.39 s; G8 PARTIAL); Docker cold start hashes ~1.2 GB assets (QA first `/health` 255.4 s; first `--wait` unhealthy at 5m38 s; clean retries 5m01.95 s and 3m19.20 s; SHIP local run 199 s succeeded); QA `/score` p95 110.4 ms vs committed 10.2 ms (both ≤2 s); QA3 did not rerun clean `npm ci`/fresh venv, mock LLM paths beyond pytest, live token-over-cap `/extract`, live-browser Playwright, screenshot pixel review, or live external URL fetches. SHIP local smoke did not rerun `/extract` (committed + QA evidence remain the source).
- **Secret/PII scan note:** `gitleaks detect --source .` over the repository history reported 5,885 `generic-api-key` hits, all in `data/gold/reviewed_pairs.json` `key_a`/`key_b` SHA-256 narrative hashes (false positives; no other file hit); tracked/history raw/model path scan clean; repo committed secret scan 143 files/0 hits and demo redaction 0 violations unchanged.
- **QA report integrity:** `git diff --exit-code cbb7d60 -- docs/qa-report.md` exit 0.
