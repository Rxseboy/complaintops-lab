# ComplaintOps Lab — Acceptance Checklist

| Field | Value |
|---|---|
| Status | Specification phase — all gates **OPEN**; items below become checkable evidence during build/QA/ship |
| Version | 1.0 |
| Date | 2026-12-30 |
| Sources | Definition of Done (project-factory) + round-005 gates G1–G9 |

## 1. Evidence Rules

1. **Artifacts over prose.** A requirement is satisfied only by a repo artifact, command output/log, CI run, screenshot, or verified URL that a fresh QA worker can reproduce. Worker prose ("tested", "works") is never evidence.
2. **Exact evidence pointers.** Each checked item records: command run, exit code/output path, artifact path, and commit SHA. Logs live in `docs/evidence/` or `docs/build-report.md` / `docs/ship-report.md` / `docs/qa-report.md`.
3. **No invented numbers.** Measured values come from saved artifacts (`artifacts/**`). Planned gates stay labeled OPEN until measured; failures reported as FAIL/PARTIAL with exact shortfall.
4. **QA independence.** QA runs checks fresh, not by reading builder summaries. QA writes `docs/qa-report.md` with verdict `PASS`/`FAIL`, evidence, and required fixes. Coordinator verifies PASS artifacts before ship.
5. **Status vocabulary:** `OPEN` (not yet verified), `PASS`, `FAIL`, `PARTIAL` (part met, exact gap stated), `N/A` (with reason).

## 2. Frozen Gates G1–G9 (All OPEN)

| Gate | Frozen requirement | Status | Required evidence / artifact | Verification | Owner phase |
|---|---|---|---|---|---|
| **G1 — Reproducibility/data** | `[S7]` pinned by size 63,867,562 and SHA-256 `44fd05c0…49e7`; audit counts match data card exactly; manifest + offline fetch test; zero duplicate-hash group overlap; no post-outcome features; raw full data never committed. | **OPEN** | `data/manifests/novdec2025.json`, `data/manifests/split_manifest.json`, `artifacts/metrics/audit.json`, fetch/leakage test logs | `uv run pytest tests/test_fetch.py tests/test_splits.py tests/test_features.py`; manifest diff vs data card; `git ls-files` check for raw data; offline fetch test with cache | Build (evidence), QA (re-run) |
| **G2 — DS audit** | Saved selection-bias, duplicate, PII/redaction, EDA/slice artifacts; reproduce duplicate excess 58,117 (43.2%), product narrative coverage 10.66%–55.13%, top-3 company share 86.4%, state/tag counts; redaction/PII scan report; data-card limits. | **OPEN** | `artifacts/metrics/audit.json`, `artifacts/slices/audit_*.csv`, `docs/build-report.md` audit tables, `docs/data-card.md` | Inspect audit JSON vs verified counts; re-run `scripts/audit_dataset.py`; QA spot-check counts | Build, QA |
| **G3 — ML advantage** | Best non-AI structured/text ML beats prevalence and structured empirical-rule baselines by ≥ +0.03 PR-AUC on primary group-disjoint test, 95% paired-bootstrap CI > 0, Holm p < 0.05; recall@top 10% improves ≥ 10% relative vs prevalence/rule where defined. | **OPEN** | `artifacts/metrics/baselines.json`, `ml.json`, `bootstrap.json`, `gates.json`, gate section in build report | Inspect metrics JSON: n, PR-AUC deltas, CIs, Holm p, recall@top10%; verify threshold/calibration from validation only | Build, QA |
| **G4 — AI contribution** | Narrative PR-AUC ≥ +0.02 over TF-IDF+logistic (CI > 0) via MiniLM/transformer, OR structured PR-AUC ≥ +0.01 with LLM-extracted fields (CI > 0); removal ablations show measurable delta; all ablations reported. | **OPEN** | `artifacts/metrics/ai.json`, `ablations.json`, `bootstrap.json`, gold/ablation tables in build report | Verify ablation deltas/CIs, report both paths whether pass or fail; confirm no test tuning | Build, QA |
| **G5 — Duplicate AI** | Hybrid exact-hash + MiniLM improves reviewed-pair F1 by ≥ +0.10 over exact-hash-only with precision ≥ 0.85 (threshold on validation pairs); exact-hash group split verified. | **OPEN** | `artifacts/metrics/duplicates.json`, reviewed-pair label file, cluster artifact, split manifest check | Compute precision/recall/F1 from saved pair predictions; check threshold provenance validation-only; check split overlap = 0 | Build, QA |
| **G6 — LLM extraction** | On 150–200 narrative gold set: JSON schema validity ≥ 99%; field micro-F1 ≥ 0.80 (per-field dates/amounts/companies/relief/category); span grounding ≥ 95%; unsupported ≤ 5%; latency recorded. | **OPEN** | `artifacts/metrics/gold.json`, gold annotations, regex baseline results, latency log, failure taxonomy | Recompute metrics from saved predictions + gold labels; verify spans exact-substring; check sample size 150–200 and sampling provenance | Build, QA |
| **G7 — Calibration/selective** | Validation-calibrated primary model: ECE ≤ 0.05 OR ≥ 30% relative ECE reduction vs uncalibrated; Brier skill > 0; relative selective-error improvement ≥ 15% at 80% coverage; reliability plot saved. | **OPEN** | `artifacts/metrics/calibration.json`, `curves/*.json`, reliability plot, calibration section of build report | Recompute ECE (equal-width & equal-mass), Brier skill, selective error from saved test predictions; verify calibrator fit on validation only | Build, QA |
| **G8 — Demo & Docker** | Static build < 20 MB gzipped, no backend/network, Playwright smoke (navigation, filters, evidence card, duplicate view, calibration view, accessibility basics); Docker Compose healthy; `/health`, `/model-info`, `/audit`, `/metrics` pass; `/score` p95 ≤ 2 s on 4-core CPU; `/extract` p95 ≤ 30 s ≤1,500-token narrative; offline/no network verified; no secrets; non-root. | **OPEN** | Bundle-size report, Playwright logs/screenshots, compose smoke log, curl outputs, latency log, offline run log, container user check, secret scan | Run commands in §7; inspect timings on recorded 4-core CPU; verify `docker exec api id` non-root; offline smoke | Build, QA |
| **G9 — Governance/honesty** | Model/data cards, license/attribution audit, no secrets, no raw full data in repo, no re-identification, no company wrongdoing/ranking claims, no automated adverse decisions, PII-redacted fixtures/demo, negative results and data vintage documented. | **OPEN** | `NOTICE.md`, `docs/model-card.md`, `docs/data-card.md`, `docs/responsible-use.md`, PII/secret/license audit logs, QA doc review | QA checklist in §8–§10; secret scan; `git ls-files` review; manual claims review of README/docs/demo copy | Build, QA, Ship |

## 3. Definition of Done Mapping

Status column starts `OPEN`; QA/ship fill measured status and evidence path.

### 3.1 Business and program

| DoD item | Evidence required | Verification / path | Phase | Status |
|---|---|---|---|---|
| Problem statement, target user/persona, workflow, enterprise use case explicit | [`prd.md`](prd.md) §§1–4; personas, workflow, business case (cited; no invented ROI) | QA doc review; verify citations resolve | Build | OPEN |
| Business value, KPI/ROI hypothesis, success metrics, scope, non-goals, assumptions, risks documented | `prd.md` §§4–5, 8–9; [`program-plan.md`](program-plan.md) risks; no achieved metric claimed pre-build | QA doc review; grep for unsupported ROI/achieved claims | Build | OPEN |
| Market/trend claims cite real sources with dates/links in research report and README | [`README.md`](../README.md) citations + [`data-card.md`](data-card.md) sources + [`prd.md`](prd.md) sources; `NOTICE.md` provenance | Check each claim (6,635,400 2025 complaints [S10], FOS 2026 [S11], Release 24 [S5], archive [S6]/[S8]) has date+URL | Build | OPEN |
| Architecture diagram and component responsibilities documented | [`architecture.md`](architecture.md) Mermaid diagrams, repo layout, module responsibilities, layers | QA diagram reflects actual repo/tree and artifacts | Build | OPEN |
| Data card: source, URL, license/terms, size, schema, collection date, limitations, PII/compliance handling | [`data-card.md`](data-card.md): S7 URL/bytes/hash, 16-field schema, 2026-12-30 verification, verified counts, license/no-SPDX caveat, PII/redaction, non-claims | QA cross-check against manifest/audit artifacts after W1 | Build, QA | OPEN |
| Evaluation plan compares naive baseline with metrics, slices, acceptance thresholds | [`evaluation-plan.md`](evaluation-plan.md): baselines B0–B5, metrics, slices, ablation list, G1–G9 frozen | QA checks metric definitions match code and gate table matches artifacts | Build, QA | OPEN |
| Deployment/operations plan covers environment, cost, monitoring, rollback, secrets handling | [`deployment-plan.md`](deployment-plan.md): toolchain pins, static + Docker, resource/latency budgets, `/health`/logs, rollback via tag, `.env.example` no secrets | QA doc review + Docker/offline smoke | Build, QA | OPEN |

### 3.2 Engineering quality

| DoD item | Evidence required | Verification / path | Phase | Status |
|---|---|---|---|---|
| Reproducible environment (lockfile, pinned versions, `.python-version` or equivalent) + clean-checkout setup commands | `.python-version` (`3.11`), `.nvmrc` (`22`), `pyproject.toml` + `uv.lock`, `web/package.json` + `web/package-lock.json`, README quickstart; pinned model/data manifests | Clean-checkout run documented in build report (`uv sync --frozen`, `npm ci`) | Build, QA | OPEN |
| Code modular, typed, formatted, linted, free of dead code/secrets | `src/complaintops/`, `scripts/`, `web/src/`; ruff/format/mypy/eslint/tsc logs; secret scan clean | Commands in §8; review diffs for dead code; `detect-secrets`/gitleaks or equivalent | Build, QA | OPEN |
| Automated tests cover critical data, model/evaluation, API/UI logic; pass locally and CI | `tests/` (data/splits/metrics/calibration/span/redaction/API), `web/tests/` Playwright; pytest + Playwright output; CI run link/status | Run §8 commands; CI check on push/PR | Build, QA | OPEN |
| CI workflow runs install, lint, typecheck/tests, build on push/PR; result verified | `.github/workflows/ci.yml`; CI run URL/status in ship report; no skipped required jobs without note | Inspect workflow file + recent CI run | Build, QA, Ship | OPEN |
| Input validation/error handling at trust boundaries; no hardcoded credentials; `.env.example` only | Pydantic schemas + caps + tests (`422`/`413`/`429`); secret scan; `.env.example` no secret values | API contract tests; `git grep` secret patterns; review `.env.example` | Build, QA | OPEN |
| Logging/observability and health check exist; performance/cost characteristics documented | `/health` endpoint + Compose healthcheck; logging spec (length/hash/status only) with test; latency/size/memory evidence in build report | Run `curl /health`; inspect logs for raw narrative absence; read build report | Build, QA | OPEN |
| Dockerfile + docker-compose (or equivalent one-command runtime) build; local smoke passes (`docker compose up` + endpoint/UI check) | `docker/Dockerfile.api`, `docker/Dockerfile.web`, `docker-compose.yml`, `docker/nginx.conf`; compose smoke log + UI screenshot | Run compose smoke (§7); QA re-runs | Build, QA | OPEN |
| Sample/demo data included or reproducibly generated; no paid/private API for core demo | `data/fixtures/` redacted fixture; `artifacts/demo/*.json`; `scripts/export_demo_data.py`; static build contains demo; offline smoke works | Inspect fixture/demo provenance + script; run demo with network disabled | Build, QA | OPEN |
| Accessibility and security basics: no secrets, injection, unsafe deserialization, unvalidated model inputs | Playwright keyboard/a11y smoke + contrast/text risk badges; secret scan; API rejects unknown/forbidden fields, caps, no pickle/eval/URL fetch; non-root container | QA runs smoke + code review of input/model loading paths | Build, QA | OPEN |

### 3.3 AI/DS solution quality

| DoD item | Evidence required | Verification / path | Phase | Status |
|---|---|---|---|---|
| Reproducible pipeline data → features → train/fit → evaluation → inference/dashboard/API | `scripts/*` + `src/complaintops/` + `config/default.yaml`; one-command/ordered pipeline documented in build report with seeds, manifests, artifact hashes | QA reruns key stages from cache (or full audit if time) and checks deterministic artifacts | Build, QA | OPEN |
| Baseline implemented; final approach beats or clearly explains performance vs baseline on held-out data | B0–B5 artifacts (`artifacts/metrics/baselines.json`), ML/AI results, G3/G4 measured status + honest explanation if shortfall | Inspect gate report + metrics; verify held-out primary split used; no test tuning | Build, QA | OPEN |
| Model/analysis card with assumptions, metrics, error analysis, limitations, bias/fairness/robustness notes, intended use | [`model-card.md`](model-card.md) filled with measured results; error gallery + slice gap notes; [`data-card.md`](data-card.md) audit results | QA compares model-card numbers to artifacts; ensures failure modes/non-claims retained | Build, QA | OPEN |
| Evaluation artifacts (metrics, confusion matrix/plots/reports) saved and reproducible by one command | `artifacts/metrics/*.json`, `artifacts/slices/*.csv`, `artifacts/curves/*.json`, `artifacts/gates.json`, reliability/risk–coverage plots, evaluation report; `evaluate.py` command documented | Re-run `uv run python scripts/evaluate.py` from saved predictions; compare outputs | Build, QA | OPEN |
| Inference/demo works end-to-end on sample; outputs validated and explained for users | Playwright static + Docker smoke; sample `/score`, `/similar`, `/extract` outputs validated; UI evidence card spans/badges; disclaimers/data-vintage visible | QA executes end-to-end on fixture/demo and inspects labels/explanations | Build, QA | OPEN |

### 3.4 Product and UX

| DoD item | Evidence required | Verification / path | Phase | Status |
|---|---|---|---|---|
| Usable interface: web dashboard/API/CLI with clear labels, empty/error/loading states, instructions | Six-view static workbench in `web/`; API contract implemented; screenshots; empty/error/loading states; use instructions in UI/README | Playwright checks empty/error/loading and navigation; QA manual look | Build, QA | OPEN |
| README quickstart, architecture, results, demo link/screenshots, limitations, license | [`README.md`](../README.md): tagline, problem, pillars, quickstart (final commands), results tables (measured only), demo link/screenshot, limitations, attribution, license, docs links | QA checks README against actual artifacts; no invented results | Build, Ship, QA | OPEN |
| Screenshots or static demo assets demonstrate working product (not just diagrams) | Screenshots of all six views + Docker UI saved in repo (`docs/screenshots/` or `web/` assets); referenced in README/build report | QA opens screenshots and compares to running demo | Build, Ship, QA | OPEN |
| User-facing copy and documentation clear, accurate, free of unsupported claims | Claims audit: numbers match artifacts; planned vs measured labels; no company ranking/merit/legal claims; no CFPB endorsement implication; disclaimer present | QA doc/copy review + grep for suspicious claims | QA | OPEN |

### 3.5 Deploy and publish

| DoD item | Evidence required | Verification / path | Phase | Status |
|---|---|---|---|---|
| Local full-stack deployment verified with commands/evidence in `docs/build-report.md` / `docs/ship-report.md` | Build report: compose build/up logs, health/curl outputs, static build log, bundle size, timings, screenshots; ship report: final verification | QA re-runs compose + static smoke locally | Build, Ship, QA | OPEN |
| Public GitHub repository exists under configured owner, default branch pushed, no secrets in history | Repo URL in ship report; `git remote -v`, default branch HEAD; full-history secret scan clean | Ship pushes; QA checks URL reachable + secret scan | Ship, QA | OPEN |
| Public demo: GitHub Pages static demo/landing or verified public URL returns HTTP 200; if compute credentials absent, fallback documented clearly | Pages URL returns 200; demo loads and works; fallback tier (static precomputed) clearly documented in README/ship report | `curl -I`/browser check; QA opens Pages URL | Ship, QA | OPEN |
| Release `v1.0.0` with notes; repo description/topics set; README includes repo/demo links and badges | `gh release view v1.0.0`; repo description/topics metadata; README links/badges | Ship updates metadata/release; QA verifies URLs | Ship, QA | OPEN |
| `docs/ship-report.md` records exact repo URL, demo/deploy URL, CI run/status, verification commands, residual risks | `docs/ship-report.md` complete with exact URLs, CI status, commands/results, residual risks/gate statuses | QA reads report and opens URLs | Ship, QA | OPEN |

### 3.6 Independent QA

| DoD item | Evidence required | Verification / path | Phase | Status |
|---|---|---|---|---|
| Fresh QA worker ran tests, lint/typecheck, Docker smoke, secret scan, and reviewed docs/claims | `docs/qa-report.md` with command logs/paths, timestamps, commit SHA; independent from builder | Coordinator confirms fresh QA session ran commands | QA | OPEN |
| `docs/qa-report.md` has verdict PASS/FAIL, evidence, required fixes | QA report with verdict, gate table G1–G9, DoD table, evidence, findings/required fixes | Coordinator reviews report | QA | OPEN |
| Coordinator verified PASS artifacts before advancing to ship; failures fixed and re-reviewed | Coordinator confirmation/notes in QA/build/ship reports or program log; re-review evidence for fixes | Coordinator checks evidence directly | QA/Coordinator | OPEN |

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

## 11. Gate Ledger Template (Build/QA fills measured values; all OPEN now)

| Gate | Threshold (frozen) | Measured | CI / n | Status | Evidence path |
|---|---|---|---|---|---|
| G1 | size/SHA match; exact audit counts; zero leakage; no post-outcome features; no raw data committed | — | — | OPEN | — |
| G2 | audit artifacts reproduced; PII/selection-bias/duplicate reports saved | — | — | OPEN | — |
| G3 | ≥ +0.03 PR-AUC vs prevalence & rule; CI > 0; Holm p < 0.05; recall@top10% ≥ +10% rel. | — | — | OPEN | — |
| G4 | ≥ +0.02 narrative PR-AUC vs TF-IDF+logit (CI > 0) OR ≥ +0.01 structured PR-AUC with LLM fields (CI > 0); ablations | — | — | OPEN | — |
| G5 | F1 ≥ +0.10 vs exact-hash; precision ≥ 0.85 on reviewed pairs | — | — | OPEN | — |
| G6 | schema ≥ 99%; field micro-F1 ≥ 0.80; grounding ≥ 95%; unsupported ≤ 5%; latency; n = 150–200 | — | — | OPEN | — |
| G7 | ECE ≤ 0.05 or ≥ 30% rel. ECE reduction; Brier skill > 0; ≥ 15% rel. selective-error improvement @80% | — | — | OPEN | — |
| G8 | static < 20 MB gz, offline, Playwright; compose healthy; `/score` p95 ≤ 2 s; `/extract` p95 ≤ 30 s; no secrets; non-root | — | — | OPEN | — |
| G9 | cards, licenses, PII, no secrets/raw data/claims violations, negative results/vintage documented | — | — | OPEN | — |
