# ComplaintOps Lab — Independent QA Report (Round 3)

| Field | Value |
|---|---|
| Verdict | **PASS** |
| QA date | 2026-12-31 |
| Branch / HEAD | `main` / `73efe47dd930f8d5d0e0295cda8c42cf7f6bcf22` (`fix: reconcile QA round 2 R6 residuals`) |
| Parent / QA2 report commit | `d83e4630f8fb9a22538b785f28c55326acfda917` |
| Build baseline | `7045a1fc3bdf985022794df5364d4f4ca00b9c38` |
| Specification baseline | `cd39048c1bdd5155234015b3a6cae3e883a3c3c3` |
| QA1 / QA2 history | QA1 **FAIL** at `c54db9bee91ce672013366bccb1c3583da0ec947`; QA2 **FAIL** at `d83e463` (HEAD `cc1ad35`) for R6 residuals only |
| Scope | Fresh independent re-verification of R6-a–d, R1–R5/R7/R8 non-regression, gates G1–G9, raw-data recompute, tests/lint/typecheck, static workbench and bundle, Docker rebuild/live API/web/headers/offline/logs, secret/PII scans, license ledger, docs/UI claims, and Definition of Done |
| QA changes | Only `docs/qa-report.md`; no implementation, config, data, test, artifacts, or other docs edited |

## 1. Verdict summary

**PASS.** HEAD `73efe47` resolves all four QA2 R6 findings, with no regression found in R1–R5, R7, or R8. `scripts/evaluate.py` recomputation against a temporary artifact copy reproduced every gate status and check (`G1 PASS, G2 PASS, G3 PASS, G4 FAIL, G5 PASS, G6 FAIL, G7 PASS, G8 PARTIAL, G9 PASS`), and the generated gate ledger matched the committed ledger except `generated_at`. Negative results G4 and G6 remain honestly reported; G8 remains **PARTIAL** because `/extract` exceeds the frozen 30 s target and is disclosed as experimental/unavailable on the current CPU Docker environment. No gate threshold, split rule, or negative status was weakened or changed.

Live `/extract` on this QA host was worse than the committed smoke, not better: all three valid calls returned HTTP 503 `extract_timeout` (server-observed 540.46 s, 291.82 s, 136.88 s; the first client timed out at 420 s). This is consistent with the experimental/unavailable disclosure and G8 PARTIAL, not a re-opened gate claim. The committed `docker_smoke.json` remains the recorded build measurement (1×503, 2×200, p95 178.39 s) and was not overwritten by QA.

Operational observation: cold-starting the API container requires hashing ~1.2 GB of read-only assets through the Docker Desktop bind mount, and a cold `/health` took 255.4 s in one QA run. The first `docker compose down --remove-orphans && docker compose up -d --build --wait` returned unhealthy after 5m38s; a clean retry succeeded in 5m01.95s, and a later exact `--build --wait` run succeeded in 3m19.20s with both services healthy. No application defect or changed requirement was found; this is recorded as a residual cold-start risk below.

## 2. Gate summary (QA independent check)

`scripts/evaluate.py` was run with `COMPLAINTOPS_ARTIFACT_DIR` pointing at a temporary copy of `artifacts/` (no tracked writes). Output summary was exactly `G1 PASS, G2 PASS, G3 PASS, G4 FAIL, G5 PASS, G6 FAIL, G7 PASS, G8 PARTIAL, G9 PASS`; `gates.json` was equal to committed except `generated_at`.

| Gate | QA status | Evidence / QA notes |
|---|---|---|
| G1 — Reproducibility/data | **PASS** | Raw ZIP `63,867,562` B, SHA-256 `44fd05c01c9e90ae1abd6e0659898ec7362e7a6a53740e6b18a8d0a0ff3749e7`, `(1,009,132, 16)`, range `2025-11-01..2025-12-31`; independent split recompute matched manifest exactly (see §4.1); zero narrative-group overlap; no post-outcome features; no raw/model binaries tracked |
| G2 — DS audit | **PASS** | Independent recompute matched `audit.json`: narratives 134,641; exact distinct 76,524, excess 58,117, max repeat 3,452; normalized distinct 75,193, excess 59,448; `XXXX` 76,878; products 11; companies 2,345; non-empty states 61; top-3 share 0.864019; narrative coverage min 0.106593 / max 0.565345 |
| G3 — ML advantage | **PASS** | Committed `ml.json`/`bootstrap.json` unchanged from QA2; M1 aware test PR-AUC 0.5995215 vs prevalence 0.3521533 and rule 0.3745159; Holm-significant CIs above zero; recall@top10% 0.1763316 vs 0.0991693/0.1065606 |
| G4 — AI contribution | **FAIL** | Honest negative result unchanged: raw MiniLM 0.4521727 (bootstrap resample mean 0.4522764) vs raw TF-IDF 0.4880176 (bootstrap mean 0.4883915); delta −0.0361151, CI `[−0.0433029, −0.0288710]`; calibrated MiniLM 0.4442559; G4b not evaluated (underpowered extraction sample); labels now explicit in `gates.json` raw/calibrated blocks |
| G5 — Duplicate AI | **PASS** (provenance caveat) | Committed `duplicates.json` unchanged; precision 0.99415; F1 delta 0.33040; threshold 0.86 validation-only; pairs val 230 / test 360; label annotation `builder rule-assisted adjudication, single annotator` disclosed D-002 |
| G6 — LLM extraction | **FAIL** | Committed `gold.json` unchanged: n=150; schema-valid 0.7133; field micro-F1 0.3207; grounding 0.5084; unsupported 0.4916; latency p50 68.93 s / p95 223.21 s / max 333.30 s; 2/6 checks met |
| G7 — Calibration/selective | **PASS** | Committed calibration artifacts unchanged; ECE 0.02167, relative reduction 0.57984; Brier skill 0.27968; selective improvement +16.74% at 80% coverage |
| G8 — Demo & Docker | **PARTIAL** | Static bundle independently rebuilt at **190,803 gz bytes** (0.91% of 20 MB; composition sums exactly); static Playwright 10/10; rebuilt Compose stack healthy (final exact run 3m19.20s; cold-start caveat in §1/§6); headers exactly once on `/`, JS/CSS assets, `/health.txt`, `/api/model-info`, `/api/health`; live API contract pass; `/score` structured QA n=10 p50 63.7 ms / p95 110.4 ms (committed 7.6/10.2 ms, both ≤2 s); offline `--network none` proof pass; non-root 10001/101; only `/extract` latency fails (live 3/3 503; committed smoke p95 178.39 s); 8/9 checks true |
| G9 — Governance/honesty | **PASS** | Cards/NOTICE/ledger/license files present; independent secret scan 157 tracked files + history 0 hits; no risky raw/model paths; demo/gold/fixture direct PII categories 0 hits; negative G4/G6 and G8 partial honestly documented; no ranking/adverse-decision claims |

## 3. R6-a–d and prior remediation status

### 3.1 QA2 required fixes

| Item | Status | Evidence in round 3 |
|---|---|---|
| R6-a dynamic `/model-info` extract p95 | **PASS** | Live `GET http://127.0.0.1:8000/model-info` and web proxy `http://[::1]:8080/api/model-info` return `availability: experimental_unavailable_current_cpu_docker`, `availability_note` containing `measured p95 178.39 s` and `G8 remains PARTIAL (D-006)`, and no stale QA2 placeholder value. `src/complaintops/api/app.py:756` reads `extract_p95_seconds` from `verification.json` and uses it in the note at `:802`; `tests/test_api_contract.py` asserts the dynamic note and disclosure; contract test passes |
| R6-b coherent bundle disclosure | **PASS** | Actual independent `cd web && npm run test:bundle-size`: total **190,803 gzip bytes** (0.91% of 20 MB). Composition: JS 91,306; aggregate 70,874; cases 20,879; CSS 6,842; index 468; attribution 434; sum exactly 190,803. `verification.json`, `gates.json`, `artifacts/demo/aggregate.json`, `web/public/data/aggregate.json` all carry final 190,803 and disclosed pre-write 190,800 with the same disclosure text; `artifacts/demo/{aggregate,cases}.json` are byte-identical to `web/public/data/`; README/build-report Appendix B agree; no stale prior-round bundle totals in active code/artifacts/README/build-report/acceptance docs |
| R6-c Node 26 UI copy | **PASS** | `web/src/views/CardsView.tsx:303` says `Python 3.11 + Node 26`; rebuilt `web/dist` JS contains `Node 26` and no stale Node 22 copy; Playwright static suite 10/10 includes `Node 26` assertion; `docs/screenshots/06-data-model-cards.png` updated (valid PNG, 1440×3810, 776,892 B) |
| R6-d single-source score/extract latency evidence | **PASS** | `verification.json` and `gates.json` nested `score_latency_seconds` = `{n:30,p50:0.0076,p95:0.0102,max:0.0109}` matching `docker_smoke.json`; top-level `score_p95_seconds=0.0102`; nested `extract_latency_seconds` = `{n:3,p50:55.0143,p95:178.3939,max:192.1028}` matching smoke; aggregate nested copies equal; `tests/test_artifact_consistency.py` passes; no stale nested score value in active artifacts/docs |

### 3.2 Prior QA fixes (non-regression)

| Item | Status | Evidence in round 3 |
|---|---|---|
| R1 security headers | **PASS** | Live web responses on `/`, `/assets/index-n-O3tBsF.js`, `/assets/index-Cokgtjts.css`, `/health.txt`, `/api/model-info`, `/api/health`: each of `X-Content-Type-Options`, `X-Frame-Options`, `Referrer-Policy`, `Permissions-Policy`, `Content-Security-Policy` appears exactly once; API responses carry one copy of X-Content-Type-Options/X-Frame-Options/Referrer-Policy; `tests/test_nginx_headers.py` included in 37 passing tests |
| R2 provenance/frozen spec | **PASS** | D-002–D-007 decision log intact; config `default.yaml` SHA-256 still `998e93319aa1ff73558e7255a3b70d7e9875254c9a1ff385c8f9d70f6b0d20c2`; `data/manifests` unchanged vs `7045a1f`; gold rows all carry `builder_rule_assisted_single_annotator`; Node 26 aligned |
| R3 mypy scope | **PASS** | `.venv/Scripts/python.exe -m mypy src scripts` → `Success: no issues found in 29 source files`; CI keeps `mypy src scripts`; ruff check/format pass |
| R4 `/extract` narrowing/disclosure | **PASS** (disclosed limitation) | Availability flag and experimental note present live and in docs; `/extract` 8001-char request returns 422 in 19.4 ms; timeout logic remains active; 3 valid calls all returned 503 `extract_timeout`; no fake data; G8 remains PARTIAL |
| R5 G4 labels/values | **PASS** | `gates.json` G4 exposes raw/uncalibrated point and bootstrap values, estimator `paired_bootstrap_resample_mean_raw_uncalibrated`, calibrated MiniLM, and calibrated TF-IDF reference note; README/model-card/UI/aggregate aligned; `tests/test_gates_labels.py` passes; G4 remains FAIL |
| R7 gold PII scrubbing | **PASS** | `scrub_gold`/`annotate_reference` wired; `tests/test_gold_scrub.py` passes; committed gold SHA-256 `0f8f387d747d7d4649c2cd9c82957efde17914eb59531e2764e42a6211104478` unchanged; targeted direct PII categories (email/url/ssn/phone/long_digit/account) = 0; remaining `zip5` regex matches are amount/date/legal-number substrings, not ZIP evidence |
| R8 license ledger | **PASS** | `licenses/ledger.json` valid JSON and includes `uv 0.12.12`, `@eslint/js`, `@types/node`, `@types/react`, `@types/react-dom`; `NOTICE.md` present; license texts `Apache-2.0.txt`, `BSD-2-Clause.txt`, `BSD-3-Clause.txt`, `MIT.txt` present |

## 4. Commands run and observed results

All runs at HEAD `73efe47dd930f8d5d0e0295cda8c42cf7f6bcf22` unless noted. Working tree was clean before this report; no tracked artifacts were written by QA.

### 4.1 Repository, raw data, tests, gates

| Command / probe | Actual result |
|---|---|
| `git status --porcelain=v1` | empty before QA report |
| `git diff --stat 7045a1f..HEAD -- config/default.yaml data/manifests src/complaintops/splits.py src/complaintops/duplicates.py` | empty; `git diff 7045a1f..HEAD -- scripts/evaluate.py` shows only G4 label/estimator fields (+13/−2), no gate threshold logic change; frozen config hash matches spec |
| Raw ZIP recompute (direct `zipfile` + pandas + `complaintops` helpers; no tracked writes) | ZIP `63,867,562` B, SHA-256 match, uncompressed `462,623,262` B; shape `(1,009,132, 16)` with columns matching spec; date range `2025-11-01..2025-12-31`; narratives 134,641; `XXXX` 76,878; exact distinct 76,524 / excess 58,117 / strings≥2 10,078 / max repeat 3,452; normalized distinct 75,193 / excess 59,448; products 11; companies 2,345; non-empty states 61; top-3 share 0.864019; max narrative coverage 0.565345 (Debt or credit management), credit-reporting coverage 0.106593; binary rows 1,006,550 (366,985 relief / 639,565 explanation); narrative-binary rows 133,948 (45,102 / 88,846); raw buckets 244,131 / 252,527 / 512,474 |
| Split recompute | train rows 272,532, binary 271,922, groups 227,023, narrative groups 22,351, narrative rows 67,860; validation 242,240 / 241,712 / 235,286 / 21,431 / 28,385; test 494,360 / 492,916 / 487,375 / 31,411 / 38,396; `assert_zero_group_overlap` passed; matches `data/manifests/split_manifest.json` |
| `.venv/Scripts/python.exe -m pytest tests -q` | exit 0; **37 passed, 1 warning in 76.95s** (Starlette TestClient deprecation warning; real wall 1m31s) |
| `.venv/Scripts/python.exe -m ruff check .` | exit 0; `All checks passed!` |
| `.venv/Scripts/python.exe -m ruff format --check .` | exit 0; `53 files already formatted` |
| `.venv/Scripts/python.exe -m mypy src scripts` | exit 0; `Success: no issues found in 29 source files` |
| Gate recomputation | temporary artifact copy; exit 0; summary exactly `G1 PASS, G2 PASS, G3 PASS, G4 FAIL, G5 PASS, G6 FAIL, G7 PASS, G8 PARTIAL, G9 PASS`; generated `gates.json` equals committed except `generated_at`; no tracked writes |
| Tool versions | Python 3.11.15; Node v26.9.0; npm 12.2.1; Docker 29.9.3; Compose v5.7.0 |

### 4.2 Web and static workbench

| Command / probe | Actual result |
|---|---|
| `cd web && npm run lint` | exit 0 |
| `cd web && npm run typecheck` | exit 0 |
| `cd web && npm run build` | exit 0; Vite 8.4.6; build 1.00s; JS 305,005 B raw / 91,306 B gzip; CSS 29,705 / 6,842; aggregate 483,337 / 70,874; cases 237,062 / 20,879; index 856 / 468; attribution 676 / 434 |
| `cd web && npm run test:bundle-size` | exit 0; `TOTAL 1,056,641 raw / 190,803 gzip`; budget 0.91% of 20 MB; PASS |
| `cd web && npx playwright test --project=static` | exit 0; **10 passed (47.0s)** (real wall 54.8s); six views, filters, evidence card, duplicate inspector, calibration, error gallery, keyboard, mobile, no external requests, retry, Node 26 copy assertion |
| `web/public/data` consistency | `cases.json` and `aggregate.json` byte-identical to `artifacts/demo/` copies (SHA-256 prefixes `fc38f81404f42dde` and `dc9baac814da4d60`) |

### 4.3 Docker, live API/UI, headers, offline

| Command / probe | Actual result |
|---|---|
| `docker compose down --remove-orphans && time docker compose up -d --build --wait` (first run, cold cache) | Image builds completed (API build context 65.87 MB, 27.4s); command returned exit 1 after **5m38.33s** because API became `unhealthy` before first `/health` scan finished. No code/build error. |
| Clean `docker compose down --remove-orphans && time docker compose up -d --wait` | exit 0; **5m01.95s**; both `complaintops-lab-api-1` and `complaintops-lab-web-1` healthy. First API `/health` request logged **255,449.46 ms** (cold bind-mount artifact hash); subsequent health calls ~2–9 ms |
| Later exact `time docker compose down --remove-orphans && time docker compose up -d --build --wait` | exit 0; build + up **3m19.20s**; both services healthy; `model-info` 200; clean `docker compose down --remove-orphans` completed |
| Images / hardening | API image `complaintops-lab-api:local` 1.83 GB, web `complaintops-lab-web:local` 64.4 MB; API user `10001`, web `101`; `ReadonlyRootfs=true` both; `CapDrop=[ALL]`; `no-new-privileges:true`; tmpfs `/tmp` 256m API / 32m web; API assets mount read-only (`rw=false`); API memory limit 6,442,450,944 B; ports 8000/8080 published |
| Live headers (`http://[::1]:8080`) | `/`, `/assets/index-n-O3tBsF.js`, `/assets/index-Cokgtjts.css`, `/health.txt`, `/api/model-info`, `/api/health`: all HTTP 200; all five required security headers exactly once on every path; cache controls: HTML `no-cache`, assets `public, immutable` with max-age 31536000, API `no-store`; `/health.txt` body `ok` |
| Live API contract (`http://127.0.0.1:8000`) | `/health` 200 `status=ok`, `offline=true`; `/model-info` 200; `/audit` 200 (24,874 B); `/metrics` 200 (272,392 B); `/complaints?limit=5` 200; `/complaints?limit=5&risk_band=high` 200; `/complaint/demo-001` 200; `/complaint/nope` 404; malformed JSON 400 `invalid_json`; 65,537-byte body 413 `request_too_large`; forbidden `complaint_id` 422 `forbidden_field`; empty score 422 `validation_error`; 8001-char narrative 422; API `/health`/`/model-info`/`/audit` each emit X-Content-Type-Options/X-Frame-Options/Referrer-Policy once and `Cache-Control: no-store` |
| `/score` structured latency | QA n=10: latencies `[0.1104, 0.0596, 0.0499, 0.0677, 0.0643, 0.0422, 0.0535, 0.0632, 0.0993, 0.0642]` s; p50 **0.0637 s**, p95 **0.1104 s** (max); response has no `narrative` field |
| `/score` narrative + `/similar` | Cold narrative-bearing `/score` 200 in **86.22 s** (MiniLM load), unique QA marker absent from response; `/similar` narrative k=5 200 in **23.54 s** (5 results); `/similar` case_id `demo-001` 200 in **0.46 s**; both narrative+case_id 422; narrative-less `demo-003` 422 `Case has no narrative excerpt` |
| `/extract` caps and valid calls | 8001-char `/extract` 422 in **19.37 ms** (`validation_error`); three valid `demo-002` calls (699 chars) sequentially: call 1 client `ReadTimeout` at **420.03 s**, server logged **503 `extract_timeout`** at **540,460.16 ms**; call 2 **503 `extract_timeout`** client **291.88 s** / server **291,821.72 ms**; call 3 **503 `extract_timeout`** client **136.85 s** / server **136,878.79 ms**. No live 200; no raw narrative echo in completed responses; server p50 291.82 s / max 540.46 s; timeout checks remain active; G8 PARTIAL |
| Logs / privacy | API logs 121 lines / 116 request events; fields only `timestamp, level, event, request_id, route, status, latency_ms, input_length, input_sha256_prefix, model_version`; unique `/score` marker `UNIQUE_QA_MARKER_9f3c2a1b7d` absent; `demo-002` narrative first 80 chars and full narrative absent from logs; no raw excerpts |
| Offline proof | `docker run --rm --network none --read-only --tmpfs /tmp:size=256m,mode=1777 --cap-drop ALL --security-opt no-new-privileges:true --memory 6g -v <repo>/artifacts/docker_assets:/app/artifacts:ro -v <repo>/artifacts/tmp/offline_proof.py:/proof.py:ro --entrypoint python complaintops-lab-api:local /proof.py` → exit 0; **75.16 s**; `network_blocked=true` (`OSError: [Errno 101] Network is unreachable`), health 200 ok (cold 57,019.36 ms), model-info 200, score 200, `score_no_echo=true`, `pass=true` |

### 4.4 Security/PII/hygiene

| Probe | Actual result |
|---|---|
| Secret/raw tracked scan | 157 tracked files; only `.env.example` matches env names; no `data/raw`, `artifacts/cache|models|tmp|docker_assets`, zip/parquet/safetensors/gguf/bin/pkl/private-key paths; independent credential-pattern scan working tree 0 hits; `git log --all -p` credential pattern scan 0 hits; committed `secret_scan.json` 143 files / 0 hits |
| Demo redaction | 100 cases, 46 narrative excerpts, max excerpt 699 chars, no `complaint_id`; committed `demo_redaction_scan.json` pass with 24 LLM evidence / 23 schema-valid, 0 violations, and one documented `zip5` false positive (`14000` inside `$14000.00` in `demo-001`); targeted direct PII categories on excerpts+evidence: email/url/ssn/phone/long_digit/account = 0; independent `zip5` regex returned 2 amount-like matches, no raw ZIP stored |
| Gold/fixture PII | Gold 150 rows, all `builder_rule_assisted_single_annotator`, SHA-256 unchanged; direct PII categories = 0; `zip5` matches (9) are amount/date/legal-number substrings; fixture 300 rows / 150 narratives / 107,023 B, SHA-256 `8c81b9c0af1c3b075c9c5e5b1636d08ac86c6d2ae4e12c55cc50537309963d76`, direct PII categories = 0 |
| License/NOTICE | ledger valid JSON; required `uv`/ESLint/type packages present; NOTICE and required license texts present |
| Screenshots | 7 valid PNGs in `docs/screenshots/` (all six views + mobile); updated `06-data-model-cards.png` 1440×3810; not pixel-reviewed |

## 5. Definition of Done checklist

### 5.1 Business and program

| DoD item | Status | Evidence / QA note |
|---|---|---|
| Problem statement, target user/persona, workflow, enterprise use case explicit | PASS | `docs/prd.md`, README overview |
| Business value, KPI/ROI, success metrics, scope, non-goals, assumptions, risks documented | PASS | PRD/program plan; no fabricated ROI/production claims |
| Market/trend claims cite real sources with dates/links | PASS | CFPB/FOIA/HF citations present; external URLs not fetched live |
| Architecture diagram and component responsibilities documented | PASS | `docs/architecture.md` |
| Data card: source, URL, license/terms, size, schema, collection date, limitations, PII/compliance | PASS | `docs/data-card.md` matches verified snapshot/manifests |
| Evaluation plan compares naive baseline with metrics, slices, thresholds | PASS | Historical pre-registration clearly marked superseded; G1–G9 measured statuses present; frozen thresholds unchanged |
| Deployment/operations plan covers environment, cost, monitoring, rollback, secrets | PASS | `docs/deployment-plan.md`; Node 26 aligned; `/extract` current CPU Docker limitation disclosed |

### 5.2 Engineering quality

| DoD item | Status | Evidence / QA note |
|---|---|---|
| Reproducible environment + clean-checkout setup | PASS (local; clean install not rerun) | `.python-version=3.11`, `.nvmrc=26`, `uv.lock`, `web/package-lock.json`; tests/build used existing venv/node_modules |
| Code modular, typed, formatted, linted, free of dead code/secrets | PASS | ruff check/format, mypy src scripts, eslint, tsc, independent secret scan pass |
| Automated tests cover critical data/model/eval/API/UI; pass locally and CI | PASS (local; CI result N/A/SHIP) | 37 pytest + 10 Playwright pass; CI workflow configured; no remote run in QA scope |
| CI workflow runs install/lint/typecheck/tests/build on push/PR; result verified | N/A (SHIP) | `.github/workflows/ci.yml` present; remote result not verified in QA |
| Input validation/error handling at trust boundaries; no hardcoded credentials; `.env.example` only | PASS | Live 400/413/422 contract verified; `.env.example` only; scans clean |
| Logging/observability/health; sensible performance/cost characteristics documented | PASS (cold-start risk noted) | metadata-only logs, unique marker absent; health/model-info/audit/metrics; cold-start `/health` 255 s risk in §6; score/extract limitations documented |
| Dockerfile + compose build; local smoke passes | PASS (G8 PARTIAL) | final exact `--build --wait` healthy in 3m19.20s; live API/UI/headers/offline pass; `/extract` unreliable as disclosed |
| Sample/demo data included/reproducible; no paid/private API for core demo | PASS | 100 demo cases / 46 narratives; fixture 300 rows; precomputed demo, offline runtime |
| Accessibility/security basics: no secrets, injection, unsafe deserialization, unvalidated input | PASS | headers exactly once, input limits, no pickle/URL fetch, non-root/read-only/cap-drop; Playwright keyboard/a11y/mobile pass |

### 5.3 AI/DS solution quality

| DoD item | Status | Evidence / QA note |
|---|---|---|
| Reproducible pipeline data → features → train/fit → eval → dashboard/API | PASS | scripts/package/config/seeds/manifests; raw/split recompute; artifacts verified; gold scrub wired |
| Baseline implemented; final approach beats or explains performance vs baseline on held-out data | PASS | G3 verified; G4 negative result honestly reported; G6 failure honestly reported |
| Model/analysis card with assumptions, metrics, error analysis, limitations, bias/fairness/robustness, intended use | PASS | `docs/model-card.md` |
| Evaluation artifacts saved and reproducible by one command | PASS | `evaluate.py` temp-copy recompute reproduced statuses/checks; no tracked writes |
| Inference/demo works end-to-end on a sample; outputs validated and explained | PASS (G8 PARTIAL caveat) | Static workbench with precomputed validated demo evidence, `/score` and `/similar` work end-to-end; live `/extract` is explicitly experimental/unavailable (3×503) and G8 is honestly PARTIAL; no fake output or hidden claim |

### 5.4 Product and UX

| DoD item | Status | Evidence / QA note |
|---|---|---|
| Usable interface: web dashboard/API/CLI with labels, error/loading states, instructions | PASS | six-view workbench; Playwright 10/10; live HTTP/header/API smoke |
| README quickstart, architecture, results, demo link/screenshots, limitations, license | PASS | README has 190,803/0.91%, G4/G6/G8, Node 26, limitations, attribution; public links SHIP-pending |
| Screenshots/static demo assets demonstrate working product | PASS | 7 valid PNGs, all views + mobile; rebuilt live static UI verified via HTTP/Playwright |
| User-facing copy/docs clear, accurate, free of unsupported claims | PASS | R6-a–d verified live/in artifacts; stale values absent from active code/docs |

### 5.5 Deploy and publish

| DoD item | Status | Evidence / QA note |
|---|---|---|
| Local full-stack deployment verified with commands/evidence in build/report | PASS | final exact Compose build/up healthy; API/UI/headers/offline verified; cold-start risk noted |
| Public GitHub repository exists, pushed, no secrets in history | N/A (SHIP) | no remote push in QA scope; local history secret scan clean |
| Public demo URL returns HTTP 200 or fallback documented | N/A (SHIP) | not deployed/claimed; local static demo verified |
| Release `v1.0.0`, topic/description, README links/badges | N/A (SHIP) | not created/claimed in build phase |
| `docs/ship-report.md` records repo/demo URLs, CI status, commands, risks | N/A (SHIP) | ship phase not in QA scope |

### 5.6 Independent QA

| DoD item | Status | Evidence / QA note |
|---|---|---|
| Fresh QA worker ran tests, lint/typecheck, Docker smoke, secret scan, reviewed docs/claims | PASS | this report; commands/results above |
| `docs/qa-report.md` has verdict PASS/FAIL, evidence, required fixes | PASS | this file committed alone |
| Coordinator verified PASS artifacts before advancing to ship; failures re-reviewed | N/A (coordinator) | QA1/QA2 fixed and QA3 PASS; coordinator to advance/verify |

### 5.7 Program hygiene (coordinator/factory-owned)

| DoD item | Status | Evidence / QA note |
|---|---|---|
| Project updated through phases and marked done after retro; program item commented | N/A (coordinator) | outside repo/QA scope |
| `factory/state.json` completed entry recorded; retro lessons captured | N/A (coordinator) | not modified |
| Next research round starts automatically after completion | N/A (coordinator) | outside QA scope |

## 6. Required fixes and residual risks

**Required fixes: none.** QA2 R6-a–d are resolved and verified; no regressions found.

Residual risks / unverified items:

1. **`/extract` remains unusable for real requests on this CPU Docker host.** QA observed 3/3 valid calls return 503 `extract_timeout` at 136.88–540.46 s (client timeout on first call at 420 s); the build's committed smoke (1×503, 2×200 at 192.10/55.01/32.50 s, p95 178.39 s) was not reproduced in QA. G8 remains PARTIAL and the experimental/unavailable disclosure is accurate. No fake output was returned.
2. **Docker cold-start health is fragile on this Windows Docker Desktop host.** `health()` hashes ~1.2 GB of bind-mounted assets on first call; observed first `/health` response 255.4 s and first `compose up --build --wait` failed unhealthy after 5m38s. Clean retry succeeded in 5m01.95s and a later exact `--build --wait` succeeded in 3m19.20s. The Docker healthcheck timeout is 12 s, so parallel healthcheck requests can overlap cold scans. Consider preloading/caching hashes or increasing health grace before relying on automated cold restarts; this is operational hardening, not a gate threshold change.
3. **Host-dependent latency variance.** QA structured `/score` p50 63.7 ms / p95 110.4 ms vs committed 7.6/10.2 ms; both are far below the 2 s target. Cold narrative `/score` 86.22 s and `/similar` 23.54 s reflect MiniLM load on this host; recorded without changing artifacts.
4. **Not rerun in QA3:** clean `npm ci` / fresh virtualenv install; mock/LLM unit paths beyond pytest; live token-over-cap `/extract` request (committed smoke and tests cover it); Docker live-browser Playwright (static Playwright 10/10 + live HTTP/header/API checks passed); screenshot pixel review; live external URL fetches. Report/CI/SHIP/coordinator state items remain pending SHIP.

## 7. Files and endpoints verified

- **Docs/artifacts:** `README.md`, `docs/{acceptance,build-report,qa-report,evaluation-plan,program-plan,model-card,data-card,architecture,prd,deployment-plan,responsible-use}.md`, `NOTICE.md`, `licenses/ledger.json` + license texts, `config/default.yaml`, `.nvmrc`, `.python-version`, `.env.example`, `.github/workflows/ci.yml`, `docker/{nginx.conf,security-headers.conf,Dockerfile.api,Dockerfile.web}`, `docker-compose.yml`, `artifacts/gates.json`, `artifacts/metrics/{verification,docker_smoke,offline_proof,docker_meta,ml,ai,bootstrap,duplicates,calibration,gold,audit,secret_scan,demo_redaction_scan,nginx_headers}.json`, `artifacts/demo/{cases,aggregate}.json`, `web/public/data/{cases,aggregate}.json`, `data/manifests/{novdec2025,split_manifest}.json`, `data/gold/gold_annotations.jsonl`, `data/fixtures/`, `docs/screenshots/*.png`.
- **Local endpoints verified:** API `http://127.0.0.1:8000` (`/health`, `/model-info`, `/audit`, `/metrics`, `/complaints`, `/complaint/{id}`, `/score`, `/similar`, `/extract`); web `http://[::1]:8080` (`/`, `/assets/*`, `/health.txt`, `/api/model-info`, `/api/health`, `/api/model-info` via proxy); compose services `complaintops-lab-api-1` / `complaintops-lab-web-1`; `docker logs` metadata-only privacy; offline `--network none` proof.
- **Not verified / N/A:** public GitHub repo, CI run status, GitHub Pages/public URL, release `v1.0.0`, `docs/ship-report.md`, coordinator/factory state updates.

## 8. QA verdict

**PASS** — all QA2 required R6 fixes (R6-a–d) are resolved with no observed regressions; all gate statuses reproduce honestly, with G4/G6 FAIL and G8 PARTIAL explicitly documented; tests, static build/Playwright, raw recompute, Docker build/live smoke, headers, offline proof, secret/PII scans, and documentation consistency pass. Residual `/extract` unreliability and Docker cold-start health latency remain disclosed operational risks, not unresolved QA defects.
