# ComplaintOps Lab — Independent QA Report (Round 2)

| Field | Value |
|---|---|
| Verdict | **FAIL** |
| QA date | 2026-12-31 |
| Branch / HEAD | `main` / `cc1ad35eec088944d023327c63cb80be926f339d` |
| QA round 1 baseline | `c54db9bee91ce672013366bccb1c3583da0ec947` |
| Remediation commit | `d52d6f36cd4f0933d08fa5d19995251320b8a992` (`fix: resolve QA R1-R8 ...`) |
| Build parent | `7045a1fc3bdf985022794df5364d4f4ca00b9c38` |
| Specification parent | `cd39048c1bdd5155234015b3a6cae3e883a3c3c3` |
| Scope | Fresh independent re-verification of R1–R8 remediation, gates G1–G9, raw-data recomputation, static/Docker/API/offline live smoke, security headers, secret/PII scans, license ledger, docs/UI claims, and Definition of Done |
| QA changes | Only `docs/qa-report.md`; no implementation, config, data, test, or other docs edited |

## 1. Verdict summary

**FAIL.** R1, R2, R3, R4 (as narrowed/disclosed), R5, R7, and R8 are resolved. All nine gates reproduce their committed statuses (`evaluate.py` recomputation matched all G1–G9 statuses and check booleans). **R6 is not fully resolved:** stale or contradictory user-facing numbers/copy remain in the API, embedded static aggregate, and UI:

1. **Stale `/model-info` p95 (introduced in `d52d6f3`):** live `/model-info` returns `availability_note` saying `measured p95 214.42 s` (`src/complaintops/api/app.py:793`). Committed artifacts/docs/README/build report consistently say `178.39 s` (`artifacts/metrics/verification.json`, `docker_smoke.json`, `docs/build-report.md`, `README.md`). Verified live over HTTP.
2. **Embedded aggregate bundle disclosure contradicts the final build:** `npm run test:bundle-size` on the rebuilt workspace gives **190,834 gzip bytes** (0.91%), matching `artifacts/gates.json` / `verification.json` / README / build report. But `artifacts/demo/aggregate.json` and `web/public/data/aggregate.json` embed G8 fields `bundle_authoritative_final_bytes: 190822`, `bundle_embedded_prewrite_bytes: 190720`, `bundle_total_gzip_bytes: 190822`, with disclosure “pre-write 190720 / authoritative final 190822”. `docs/build-report.md:167,234` instead claims the embedded aggregate pre-write value is `190,822` (matching top-level gates, not the actual aggregate fields).
3. **Node copy inconsistency:** `web/src/views/CardsView.tsx:303` still says `# Setup (Python 3.11 + Node 22+)`, while `.nvmrc`, Dockerfile, CI, NOTICE and docs use Node 26.
4. **Embedded score-latency artifact inconsistency:** `artifacts/metrics/verification.json`, `artifacts/gates.json`, and both aggregates contain nested `score_latency_seconds.p95 = 0.0293`, while top-level `score_p95_seconds`, `docker_smoke.json` `latencies.score_seconds.p95`, README and build report use `0.0102` (10.2 ms). Both satisfy ≤2 s, but the committed evidence is internally inconsistent.

The observed live `/extract` degradation is consistent with the documented experimental/unreliable status and G8 PARTIAL, not a reopened gate claim: QA made 3 valid calls and all 3 returned 503 `extract_timeout` (139.01 s / 203.41 s / 205.85 s; p50 203.41 s, p95 205.85 s). Build's recorded run (1/3 503 at 192.10 s, 2/3 late 200 at 38.60/32.47 s, p95 178.39 s) was not reproduced in this QA run; no live 200 was observed.

## 2. Gate summary (QA independent check)

`scripts/evaluate.py` was executed against a temporary copy of saved artifacts (via `COMPLAINTOPS_ARTIFACT_DIR`, no tracked writes) and reproduced every gate status and every per-gate check boolean exactly.

| Gate | QA status | Evidence / QA notes |
|---|---|---|
| G1 — Reproducibility/data | **PASS** | ZIP `63,867,562` bytes, SHA-256 `44fd05c01c9e90ae1abd6e0659898ec7362e7a6a53740e6b18a8d0a0ff3749e7`, `1,009,132 × 16`, date range 2025-11-01..2025-12-31; independent recompute matched split row counts 272,532 / 242,240 / 494,360 and narrative rows 67,860 / 28,385 / 38,396; manifest `group_overlap_checks` all 0; no post-outcome features; no raw/model binaries tracked |
| G2 — DS audit | **PASS** | Independent recompute: narratives 134,641 (13.3423%); exact distinct 76,524, excess 58,117, max repeat 3,452; normalized distinct 75,193, excess 59,448; `XXXX` 76,878; products 11; companies 2,345; top-3 share 86.4%; max coverage 56.53% (debt/credit management), money transfer 55.13%, prepaid 56.00%; audit `all_checks_pass=true` |
| G3 — ML advantage | **PASS** | `ml.json`/bootstrap: M1 aware 0.5995215 vs prevalence 0.3521533 and rule 0.3745159; bootstrap Δ 0.2473899 CI [0.2453028, 0.2493934] and Δ 0.2250190 CI [0.2229637, 0.2270789]; Holm p 0.007992; recall@top10% 0.1763316 vs 0.0991693/0.1065606 |
| G4 — AI contribution | **FAIL** | Honest negative result. Raw `ai.json`: MiniLM 0.4521727, bootstrap-resample raw MiniLM 0.4522764, raw TF-IDF 0.4883915; delta −0.0361151 CI [−0.0433029, −0.0288710], estimator `paired_bootstrap_resample_mean_raw_uncalibrated`; calibrated MiniLM 0.4442559; calibrated TF-IDF reference 0.4880 (no calibrated TF-IDF artifact stored; recomputed 0.4809 noted). G4b not evaluated; DistilBERT not run |
| G5 — Duplicate AI | **PASS** (provenance caveat) | Precision 0.99415; delta F1 0.33040; threshold 0.86 selected on validation; pairs val 230 / test 360; ARI 0.4065; labels are `builder_rule_assisted_single_annotator` (disclosed D-002), not independent human review |
| G6 — LLM extraction | **FAIL** | n=150; schema-valid 107/150 = 0.71333; field micro-F1 0.320733; grounding 242/476 = 0.508404; unsupported 234/476 = 0.491597; latency p50 68.93 s / p95 223.21 s / max 333.30 s; per-field F1 matches docs; 2/6 checks met |
| G7 — Calibration/selective | **PASS** | ECE 0.02167, relative reduction 0.57984; Brier skill 0.27968; selective improvement +16.74% at 80% coverage; curves saved |
| G8 — Demo & Docker | **PARTIAL** | Static bundle 190,834 gz (0.91%); static Playwright 10/10; compose healthy; headers exactly once; `/score` structured p95 43.7 ms (QA n=10); offline network-none PASS; non-root 10001/101; headers/offline/contract checks pass; only `/extract` p95 205.85 s > 30 s in QA run (3/3 503); 8/9 gate checks true |
| G9 — Governance/honesty | **PASS** (with R6 documentation defects) | Cards/NOTICE/license ledger/PII scans/secret scans/raw-data checks pass; negative G4/G6 and G8 partial honestly documented; stale `/model-info` p95, aggregate bundle disclosure, and Node UI copy are recorded as R6 required fixes |

## 3. R1–R8 resolution table

| Item | Status | Evidence in round 2 |
|---|---|---|
| R1 security headers | **PASS** | `docker/security-headers.conf` included in `/health.txt`, `/assets/`, `/api/`, `/`; live rebuilt container returns each of X-Content-Type-Options, X-Frame-Options, Referrer-Policy, Permissions-Policy, Content-Security-Policy **exactly once** on `/`, JS asset, CSS asset, `/health.txt`, `/api/model-info`, `/api/health`; `tests/test_nginx_headers.py` included in 35 passing tests |
| R2 provenance/frozen spec | **PASS** | Dated D-002–D-007 decision-log amendments; README/acceptance/evaluation-plan/model-card/prd/architecture aligned to `builder_rule_assisted_single_annotator`, builder spot-check only, no independent human annotator/adjudication, deterministic span verifier for grounding/unsupported, G2 56.53%, Node 26, mypy `src scripts`, `/extract` experimental/unreliable; gold rows all carry exact method label |
| R3 mypy scope | **PASS** | `mypy src scripts`: `Success: no issues found in 29 source files`; `.github/workflows/ci.yml` runs `mypy src scripts`; ruff and pytest pass |
| R4 `/extract` narrowing | **PASS** (disclosed limitation) | `/model-info` exposes `availability: experimental_unavailable_current_cpu_docker`; docs mark `/extract` experimental/unreliable on this CPU Docker environment; G8 remains PARTIAL; timeout code and tests remain active. Live QA 3/3 valid calls returned 503 `extract_timeout`; no live 200 observed. Stale p95 inside the note is tracked under R6 |
| R5 G4 labels/values | **PASS** | `gates.json` G4 stores `raw_uncalibrated` point and bootstrap-resample values, explicitly labeled delta estimator, calibrated block, and TF-IDF calibration note; README/model-card/build-report/acceptance/UI/aggregate aligned; G4 remains FAIL |
| R6 stale numbers/docs/Node | **FAIL** | Fixed: README 0.91%, final 190,834 gz, Node 26 in repo pins/CI/Docker/docs, evaluation-plan historical/measured statuses, `web/public/data` byte-identical to `artifacts/demo`. Remaining: stale `/model-info` p95 214.42 vs 178.39 (`app.py:793`, added by `d52d6f3`); aggregate embedded bundle values/disclosure 190,822/190,720 vs final 190,834 and build-report claim of 190,822 pre-write; `CardsView.tsx:303` still says Node 22+; nested score p95 0.0293 vs top-level/docs 0.0102 |
| R7 gold scrubbing | **PASS** | `scrub_gold` scrubs summary, item strings, and evidence spans; `annotate_reference` scrubs summary; `run_llm_extraction.py` writes `"gold": scrub_gold(gold_canon)`; `tests/test_gold_scrub.py` passes; committed gold PII scan 0 hits, SHA-256 `0f8f387d747d7d4649c2cd9c82957efde17914eb59531e2764e42a6211104478` |
| R8 license ledger | **PASS** | `licenses/ledger.json` valid JSON and now includes `uv 0.12.12` plus `@eslint/js`, `@types/node`, `@types/react`, `@types/react-dom`; NOTICE updated; license texts present |

## 4. Commands run and observed results

All commands run at HEAD `cc1ad35eec088944d023327c63cb80be926f339d` from the project root unless noted. Working tree was clean before this report.

### 4.1 Repository, Python, data, artifacts

| Command / probe | Actual result |
|---|---|
| `git status --porcelain=v1` | empty before QA report |
| `git diff --stat 7045a1f..HEAD` | 40 files changed, 1045 insertions(+), 331 deletions(-); `config/default.yaml` unchanged vs `cd39048`; no data/manifest changes vs `7045a1f` |
| `.venv/Scripts/python.exe -m pytest tests -q` | exit 0; **35 passed, 1 warning in 56.40s** (Starlette TestClient deprecation warning) |
| `ruff check .` | exit 0; `All checks passed!` |
| `ruff format --check .` | exit 0; `52 files already formatted` |
| `.venv/Scripts/python.exe -m mypy src scripts` | exit 0; `Success: no issues found in 29 source files` |
| Versions | Python 3.11.15, Node v26.9.0, npm 12.2.1, Docker 29.9.3, Compose v5.7.0 |
| Secret/raw scan | `git ls-files` dangerous-path scan: only `.env.example`; no zip/parquet/safetensors/gguf/bin/env keys tracked; `git grep` and full `git log -p --all` key-pattern scan clean; largest tracked files are screenshots/JSON (max 2,722,761 B) |
| Raw snapshot recompute | cached ZIP `C:/Users/rizqy/AppData/Local/complaintops/data/CCDB_Export_14_November_2025_through_December_2025.zip`: 63,867,562 bytes, SHA-256 match; `(1009132, 16)`; date range 2025-11-01..2025-12-31; narratives 134,641; distinct/excess/normalized/top3/coverage values in §2; split counts 272,532/242,240/494,360 rows, narratives 67,860/28,385/38,396, manifest group overlaps 0/0/0 |
| Gate recomputation | `scripts/evaluate.py` with temporary `COMPLAINTOPS_ARTIFACT_DIR` copy: exit 0; summary exactly G1 PASS, G2 PASS, G3 PASS, G4 FAIL, G5 PASS, G6 FAIL, G7 PASS, G8 PARTIAL, G9 PASS; all per-gate check booleans identical to committed `artifacts/gates.json` |
| Artifact spot checks | G3/G4/G5/G6/G7 values match docs; gold 150 rows all `builder_rule_assisted_single_annotator`, PII 0 hits; demo 100 cases / 46 narratives, max excerpt 699, 24 LLM evidence / 23 schema-valid, no `complaint_id`, PII 0 hits; fixture 107,023 B SHA-256 `8c81b9c0af1c3b075c9c5e5b1636d08ac86c6d2ae4e12c55cc50537309963d76`; `artifacts/demo/{cases,aggregate}.json` byte-identical to `web/public/data/` copies |
| License/NOTICE | ledger valid JSON with entries above; NOTICE updated; license texts present |

### 4.2 Web and static workbench

| Command / probe | Actual result |
|---|---|
| `cd web && npm run lint` | exit 0 |
| `cd web && npm run typecheck` | exit 0 |
| `cd web && npm run build` | exit 0; Vite 8.4.6; built in 597 ms; CSS 6.92 kB gz, JS 92.38 kB gz, index 0.47 kB gz |
| `cd web && npm run test:bundle-size` | exit 0; `TOTAL 1,056,714 raw / 190,834 gzip bytes`; 0.91% of 20 MB budget; **authoritative final** |
| `cd web && npx playwright test --project=static` | exit 0; **10 passed (45.8s)**; six views/filters/evidence/duplicates/calibration/error gallery/keyboard/mobile/no external requests/retry |

### 4.3 Docker compose rebuild, live API/UI, headers, offline

| Command / probe | Actual result |
|---|---|
| `docker compose down --remove-orphans && time docker compose up -d --build --wait` | exit 0; rebuilt images; **2m20.332s**; `complaintops-lab-api-1` and `complaintops-lab-web-1` both healthy |
| Container/hardening inspection | API image `complaintops-lab-api:local` 1.83 GB, web `complaintops-lab-web:local` 64.4 MB; API uid 10001(lab), web uid 101(nginx); `ReadonlyRootfs=true` both; `CapDrop=[ALL]`; `no-new-privileges:true`; tmpfs `/tmp` 256m API / 32m web; API assets mount read-only; API memory limit 6,442,450,944 bytes; ports 8000/8080 published |
| Headers (`/`, JS asset `index-BY5-dL7Y.js`, CSS `index-Cokgtjts.css`, `/health.txt`, `/api/model-info`, `/api/health`) | HTTP 200 on all; each of X-Content-Type-Options, X-Frame-Options, Referrer-Policy, Permissions-Policy, Content-Security-Policy present **exactly once** on every path; cache-control expected (`no-cache` / immutable assets / `no-store` API) |
| API contract smoke | `/health` 200 `status=ok`, `offline=true`; `/model-info`, `/audit`, `/metrics`, `/complaints?limit=5`, `/complaints?limit=5&risk_band=high`, `/complaint/demo-001` 200; `/complaint/nope` 404; malformed JSON 400 `invalid_json`; >64 KB body 413 `request_too_large`; forbidden field 422 `forbidden_field`; empty body 422 `validation_error`; narrative 8001 chars 422; `/similar` narrative `k=5` 200 (1.79 s warm), default narrative 200 (0.087 s), both narrative+case_id 422, case_id-only 200 (7.07 s cold embedding load), narrative-less case 422 |
| `/score` latency | QA n=10 structured requests: p50 0.0102 s, p95 0.0437 s, max 0.0437 s; response has no narrative field; narrative marker present in request absent from response. Cold first narrative-bearing `/score` took 68.06 s (MiniLM lazy load; health delayed ~41 s); subsequent narrative calls 0.16 s / 0.05 s |
| `/extract` live | 8001 chars 422; token-over-cap (`"a "*4000`) returned 422 `validation_error` after **140.68 s** (LLM model lazy load held API lock; health checks delayed up to 139.5 s); 3 valid demo narratives (699, 351, 698 chars) → **3× HTTP 503 `extract_timeout`** at **205.85 s, 203.41 s, 139.01 s**; p50 203.41 s, p95 205.85 s; no live 200 observed. Timeout remains enabled; G8 PARTIAL |
| Logs | unique narrative marker sent to `/score`: **0** hits in `docker logs complaintops-lab-api-1`; narrative substring `Money transfer`: 0 hits; request events contain route/status/latency/input length/hash prefix/model version only |
| Offline proof | `docker run --rm --network none --read-only --tmpfs /tmp:size=256m,mode=1777 --cap-drop ALL --security-opt no-new-privileges:true --memory 6g -v <repo>/artifacts/docker_assets:/app/artifacts:ro -v <repo>/artifacts/tmp/offline_proof.py:/proof.py:ro --entrypoint python complaintops-lab-api:local /proof.py` → pass: `network_blocked=true`, `OSError: [Errno 101] Network is unreachable`; `/health` 200, `/model-info` 200, `/score` 200, `score_no_echo=true`; cold health 37.07 s (artifact hashing) |
| Web live (`http://[::1]:8080`) | `/` 200 with expected HTML assets; `/health.txt` 200; `/api/model-info` 200; `/api/health` 200; static workspace matching rebuilt `web/dist`; IPv4 `127.0.0.1:8080` remains shadowed by unrelated host listener; tested `[::1]:8080` |

## 5. Definition of Done checklist

Status vocabulary: PASS / PARTIAL / FAIL / N/A (with reason). SHIP-phase items are N/A pending SHIP, not defects unless falsely claimed.

### 5.1 Business and program

| DoD item | Status | Evidence / QA note |
|---|---|---|
| Problem statement, target user/persona, workflow, enterprise use case explicit | PASS | `docs/prd.md`; README overview |
| Business value, KPI/ROI, success metrics, scope, non-goals, assumptions, risks documented | PASS | PRD/program plan; no fabricated ROI/production claims |
| Market/trend claims cite real sources with dates/links in research/README | PASS | CFPB/FOIA/HF citations present; cached manifest facts verified; URLs not fetched live |
| Architecture diagram and component responsibilities documented | PASS | `docs/architecture.md` |
| Data card: source, URL, license/terms, size, schema, collection date, limitations, PII/compliance | PASS | `docs/data-card.md` matches cached archive/manifests |
| Evaluation plan compares naive baseline with metrics, slices, thresholds | PASS | Baselines, metrics, slices, G1–G9 thresholds; historical pre-registration clearly marked superseded; measured statuses present |
| Deployment/operations plan covers environment, cost, monitoring, rollback, secrets handling | PASS | `docs/deployment-plan.md`; Node 26 aligned; `/extract` limitation disclosed |

### 5.2 Engineering quality

| DoD item | Status | Evidence / QA note |
|---|---|---|
| Reproducible environment (lockfile, pins, `.python-version`/equivalent) + clean-checkout setup | PASS (local) | `.python-version=3.11`, `.nvmrc=26`, `uv.lock`, `web/package-lock.json`; QA used existing venv/node_modules (clean `npm ci` not rerun) |
| Code modular, typed, formatted, linted, free dead code/secrets | PASS | ruff check/format, eslint, tsc, `mypy src scripts` pass; secret scan clean |
| Automated tests cover critical data/model/eval/API/UI; pass locally and CI | PASS (local; CI N/A) | 35 pytest + 10 Playwright pass locally; `/extract` unit path uses mocked LLM; remote CI result pending SHIP |
| CI workflow runs install, lint, typecheck/tests, build on push/PR; result verified | N/A (SHIP) | `.github/workflows/ci.yml` runs ruff/format, `mypy src scripts`, pytest, npm ci/lint/typecheck/build/bundle/Playwright, compose config/build; no remote run in QA scope |
| Input validation/error handling at trust boundaries; no hardcoded credentials; `.env.example` only | PASS | live 400/413/422/429 contract behavior verified; `.env.example` only; secret scan clean |
| Logging/observability/health; sensible performance/cost documented | PASS (with residual `/extract`/cold-start note) | metadata-only structured logs; unique marker absent; health/model-info/audit/metrics; latency and limitations documented |
| Dockerfile + compose build; local smoke passes | PASS (G8 PARTIAL) | rebuilt compose stack healthy; API/UI/headers/offline smoke pass; `/extract` unreliable as documented |
| Sample/demo data included/reproducible; no paid/private API for core demo | PASS | 100 demo cases, 46 narratives, fixture 107,023 B, precomputed evidence, offline runtime |
| Accessibility and security basics: no secrets/injection/unsafe deserialization/unvalidated inputs | PASS | headers exactly once, input limits, no pickle/URL fetch, non-root/read-only/cap-drop; Playwright keyboard/a11y/mobile pass |

### 5.3 AI/DS solution quality

| DoD item | Status | Evidence / QA note |
|---|---|---|
| Reproducible pipeline data → features → train/fit → eval → inference/dashboard/API | PASS | scripts/package/config/seeds/manifests; raw/split recompute; artifacts verified; gold scrub wired |
| Baseline implemented; final approach beats or clearly explains performance vs baseline on held-out data | PASS | B0–B5; G3 PASS verified; G4 negative honest; G6 failure honest; G4b not evaluated |
| Model/analysis card with assumptions, metrics, error analysis, limitations, bias/fairness/robustness, intended use | PASS | `docs/model-card.md` |
| Evaluation artifacts saved and reproducible by one command | PASS | artifacts saved; `evaluate.py` temp-copy recomputation matched all statuses/checks; no tracked writes |
| Inference/demo works end-to-end on sample; outputs validated and explained | PARTIAL | static UI, `/score`, `/similar`, demo evidence work; live `/extract` 3/3 503; G8 PARTIAL and `/extract` experimental/unreliable disclosed |

### 5.4 Product and UX

| DoD item | Status | Evidence / QA note |
|---|---|---|
| Usable interface: web dashboard/API/CLI with clear labels, empty/error/loading states, instructions | PASS | six-view workbench; Playwright 10/10; live HTTP/header/API smoke |
| README quickstart, architecture, results, demo link/screenshots, limitations, license | PASS (stale item literals tracked under R6) | README numbers 190,834/0.91%, G4/G6/G8, Node 26, limitations, attribution present; public demo links are SHIP-phase pending |
| Screenshots/static demo assets demonstrate working product | PASS (not pixel-reviewed) | 7 valid PNGs, all six views + mobile; static Playwright verified running UI |
| User-facing copy and documentation clear, accurate, free of unsupported claims | **FAIL** | Stale `/model-info` p95 214.42 vs 178.39; aggregate bundle disclosure 190,822/190,720 vs final 190,834; UI Node 22+ vs pinned Node 26; nested score p95 0.0293 vs 0.0102 |

### 5.5 Deploy and publish

| DoD item | Status | Evidence / QA note |
|---|---|---|
| Local full-stack deployment verified with commands/evidence in build/report | PASS | rebuilt compose stack, endpoint/header/offline smoke; `/extract` limitation documented |
| Public GitHub repository exists under configured owner, default branch pushed, no secrets in history | N/A (SHIP) | no remote push in QA scope; local history secret scan clean |
| Public demo: GitHub Pages/public URL HTTP 200 or documented fallback | N/A (SHIP) | not deployed/claimed; local static demo verified |
| Release `v1.0.0` with notes; repo description/topics; README badges | N/A (SHIP) | not created/claimed in build phase |
| `docs/ship-report.md` records repo/demo URL, CI status, commands, residual risks | N/A (SHIP) | ship phase not in QA scope |

### 5.6 Independent QA

| DoD item | Status | Evidence / QA note |
|---|---|---|
| Fresh QA worker ran tests, lint/typecheck, Docker smoke, secret scan, reviewed docs/claims | PASS | this report; commands/results above |
| `docs/qa-report.md` has verdict PASS/FAIL, evidence, required fixes | PASS | this file committed alone |
| Coordinator verified PASS artifacts before advancing to ship; failures fixed and re-reviewed | N/A (coordinator) | Verdict FAIL: fix R6 residuals and re-run fresh QA |

### 5.7 Program hygiene (coordinator/factory-owned)

| DoD item | Status | Evidence / QA note |
|---|---|---|
| Project item updated through phases and marked done after retro; program item commented | N/A (coordinator) | outside repo/QA scope |
| `factory/state.json` completed entry recorded; retro lessons captured | N/A (coordinator) | `factory/state.json` not modified |
| Next research round starts automatically after completion | N/A (coordinator) | outside QA scope |

## 6. Required fixes (prioritized)

### R6-a [P1] Correct stale `/model-info` `/extract` p95 note
- **Evidence:** `src/complaintops/api/app.py:793` returns `measured p95 214.42 s`; live `GET http://127.0.0.1:8000/model-info` confirms it. Committed artifacts/docs report `178.39 s` everywhere else (`artifacts/metrics/verification.json`, `docker_smoke.json`, README, build report). Introduced in `d52d6f3`.
- **Fix:** Replace with the committed measured value (or remove the hardcoded numeric p95 and refer to `docs/build-report.md`), and add a contract assertion or generation step so API copy cannot drift from `artifacts/metrics/verification.json`. Rebuild API image and re-run smoke.

### R6-b [P1] Reconcile embedded aggregate bundle disclosure and build-report wording
- **Evidence:** actual rebuilt `npm run test:bundle-size` = 190,834 gz; `artifacts/gates.json`/`verification.json` final = 190,834, embedded prewrite = 190,822; `artifacts/demo/aggregate.json` and `web/public/data/aggregate.json` have `bundle_authoritative_final_bytes: 190822`, `bundle_embedded_prewrite_bytes: 190720`, `bundle_total_gzip_bytes: 190822`, and disclosure “pre-write 190720 / authoritative final 190822”. `docs/build-report.md:167,234` says embedded aggregate pre-write is 190,822. This is internally contradictory.
- **Fix:** Choose one coherent self-referential measurement convention, regenerate the aggregate and copy to `web/public/data`, update the disclosure and build-report lines to match the actual embedded fields, and re-run `npm run build` + `npm run test:bundle-size`; ensure README/build/gates/aggregate agree on final 190,834 and the disclosed pre-write value.

### R6-c [P2] Update UI Node copy
- **Evidence:** `web/src/views/CardsView.tsx:303` says `Setup (Python 3.11 + Node 22+)`; `.nvmrc`, Dockerfile, CI, NOTICE and docs use Node 26.
- **Fix:** Change UI copy to Node 26 (or explicitly state verified Node 26), rebuild static assets, and refresh affected screenshots if the text is visible.

### R6-d [P2] Reconcile embedded score-latency evidence
- **Evidence:** nested `score_latency_seconds.p95` is `0.0293` in `verification.json`, `gates.json`, `artifacts/demo/aggregate.json`, and `web/public/data/aggregate.json`; top-level `score_p95_seconds`, `docker_smoke.json` `latencies.score_seconds.p95`, README and build report use `0.0102` (10.2 ms).
- **Fix:** Regenerate verification/gates/aggregate from the single final `docker_smoke.json` run so top-level and nested score latency values agree (or label/nest the alternate measurement with its source and run). G8 remains PARTIAL either way.

No gate thresholds or honest FAIL/PARTIAL statuses should be changed by these fixes. After rebuilding/regenerating artifacts and docs, rerun the focused contract/static/Docker smoke and fresh QA.

## 7. Residual risks and unverified items

- **`/extract` remains unusable for real requests on this CPU Docker host:** QA observed 3/3 valid calls return 503 at 139.01–205.85 s; build's 2/3 late 200 result was not reproduced. G8 remains PARTIAL; `/extract` is disclosed experimental/unreliable.
- **API cold-start locking:** first narrative-bearing `/score` took 68.06 s; first `/extract` (even token-over-cap) took 140.68 s while loading the GGUF and delayed `/health` up to ~139.5 s. After warm-up structured `/score` and `/similar` are fast. Consider preloading or isolating the extractor if operational responsiveness matters; not a gate threshold change.
- **Clean setup not rerun:** QA used existing `.venv` and `web/node_modules`; did not run a fresh `npm ci` or clean-checkout install. `evaluate.py` was run only against a temporary artifact copy, not in place.
- **Live Docker UI Playwright not rerun in round 2:** static Playwright 10/10 passed; live Docker HTTP/header/API smoke and asset serving passed. QA did not repeat the inline live-UI browser walkthrough or compare screenshots pixel-by-pixel.
- **External URLs not fetched live:** CFPB/FOIA/Hugging Face links/citations checked in repo; pinned snapshot/model facts verified from cached files/manifests and hashes.
- **Host port mapping:** IPv4 `localhost:8080`/`127.0.0.1:8080` remains shadowed by an unrelated `wslrelay`; compose was verified via `http://[::1]:8080` as documented.
- **SHIP-phase items not applicable:** public GitHub repo/CI result, GitHub Pages URL, release `v1.0.0`, `docs/ship-report.md`, and coordinator/factory state updates were not claimed and are pending SHIP.

## 8. Files and endpoints verified

- **Docs/artifacts:** `README.md`, `docs/{acceptance,build-report,evaluation-plan,program-plan,model-card,data-card,architecture,prd,deployment-plan}.md`, `NOTICE.md`, `licenses/ledger.json` + license texts, `config/default.yaml`, `.nvmrc`, `.github/workflows/ci.yml`, `docker/{nginx.conf,security-headers.conf,Dockerfile.api,Dockerfile.web}`, `artifacts/gates.json`, `artifacts/metrics/{verification,docker_smoke,offline_proof,docker_meta,ml,ai,bootstrap,duplicates,calibration,gold,audit,secret_scan}.json`, `artifacts/demo/{cases,aggregate}.json`, `web/public/data/{cases,aggregate}.json`, `data/manifests/{novdec2025,split_manifest}.json`, `data/gold/gold_annotations.jsonl`, `data/fixtures/`, `docs/screenshots/*.png`.
- **Local endpoints verified:** API `http://127.0.0.1:8000` (`/health`, `/model-info`, `/audit`, `/metrics`, `/complaints`, `/complaint/{id}`, `/score`, `/similar`, `/extract` caps/timeouts), web `http://[::1]:8080` (`/`, `/assets/*`, `/health.txt`, `/api/model-info`, `/api/health`), compose services `complaintops-lab-api-1` / `complaintops-lab-web-1`, `docker logs` metadata-only behavior, offline `--network none` proof.
- **Not verified / N/A:** public GitHub repo, CI run status, GitHub Pages URL, release `v1.0.0`, `docs/ship-report.md`, coordinator/factory state updates.

## 9. QA verdict

**FAIL** — R6 remains incomplete (stale `/model-info` p95 214.42 vs 178.39; embedded aggregate bundle disclosure 190,822/190,720 vs final 190,834; UI Node 22+ vs Node 26; nested score p95 0.0293 vs 0.0102). R1–R5, R7, R8 and all gate statuses are verified; fix R6 residuals, rebuild/regenerate artifacts, and rerun fresh QA before advancing to SHIP.
