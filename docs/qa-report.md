# ComplaintOps Lab — Independent QA Report (Round 1)

| Field | Value |
|---|---|
| Verdict | **FAIL** |
| QA date | 2026-12-31 |
| Branch / HEAD | `main` / `7045a1fc3bdf985022794df5364d4f4ca00b9c38` |
| Specification parent | `cd39048c1bdd5155234015b3a6cae3e883a3c3c3` |
| Scope | Independent verification of build commit, artifacts, docs, live static/Docker smoke, raw-data recomputation, secret/history/license checks, and Definition of Done mapping |
| QA changes | Only `docs/qa-report.md`; no implementation, config, data, test, or other docs edited |

## 1. Verdict summary

**FAIL.** The data pipeline, split invariants, structured metrics, static workbench, and Docker hardening are largely reproducible and honestly disclose the negative G4/G6 results and the G8 `/extract` shortfall. However, required fixes remain before QA can pass:

1. **Missing security headers on the main UI and JS/CSS assets in the live Nginx container** (configured at server level but wiped by location-level `add_header` inheritance).
2. **Specification/provenance contradictions:** frozen spec docs still claim manual/human annotation and human-adjudicated unsupported rate, while gold and duplicate-pair labels are rule-assisted single-annotator; no dated decision-log amendments exist.
3. **`mypy src scripts` fails** with 29 errors across 5 scripts versus the acceptance-plan exit-0 criterion.
4. **Valid `/extract` calls never return HTTP 200 in the live Docker stack**; all valid calls return 503 `extract_timeout` (QA observed 100.89 s on a 699-char sample), and unit tests only exercise a mocked `FakeLlama`.
5. **G4 comparator is mislabeled:** `artifacts/gates.json` shows calibrated PR-AUCs beside a raw delta, while docs call TF-IDF `0.4880` the raw comparator (raw TF-IDF is `0.4883915`; calibrated is `0.4880176`).
6. **Stale user-facing numbers/versions:** README diagram says `0.82%` of budget while README/results say `0.91%`; demo aggregate embeds `188,963` gzip bytes versus final `190,240`; docs still say Node 22 while `.nvmrc`, Dockerfile, CI, and NOTICE use Node 26.
7. **Gold-summary scrubbing is not enforced by the current writing path:** the committed file is clean by independent PII scan, but `scripts/run_llm_extraction.py` writes the gold summary without calling `scrub_text` (only demo output does).

### Gate summary (QA independent check)

| Gate | QA status | Evidence / QA notes |
|---|---|---|
| G1 — Reproducibility/data | **PASS** | Cached ZIP `63,867,562` bytes, SHA-256 `44fd05c01c9e90ae1abd6e0659898ec7362e7a6a53740e6b18a8d0a0ff3749e7`; independent pandas recompute: 1,009,132 rows, 134,641 narratives, 16 fields, date range 2025-11-01..2025-12-31; split rows test 494,360 / train 272,532 / validation 242,240; group overlaps `0/0/0`; no post-outcome features in `features.py`; raw/model binaries not tracked |
| G2 — DS audit | **PASS** | Independent recompute: exact distinct narratives 76,524; excess 58,117 (0.4316); normalized distinct 75,193; excess 59,448; `XXXX` 76,878; products 11; companies 2,345; 61 nonempty states + blank (1,243 blank rows); coverage 0.106593–0.565345; audit `all_checks_pass=true`; top-3 rows 871,909; tags any=21,795; fixture/demo PII scans clean |
| G3 — ML advantage | **PASS** | Independent arithmetic from `ml.json`/bootstrap: M1 aware 0.5995215 vs B0 0.3521533 (+0.2473682) and B1 0.3745159 (+0.2250056); bootstrap mean +0.2473899 CI [0.2453028,0.2493934] / +0.2250190 CI [0.2229637,0.2270789]; p 0.001998; Holm 0.007992; recall@top10% 0.1763316 vs 0.0991693/0.1065606 (+77.8%/+65.5%) |
| G4 — AI contribution | **FAIL** | Conclusion FAIL is honest and unchanged; `ai.json` raw 0.4521727 vs bootstrap-resample raw MiniLM 0.4522764 and raw TF-IDF 0.4883915, delta −0.0361151 (CI [−0.0433029, −0.0288710]); calibrated MiniLM 0.4442559, calibrated TF-IDF 0.4880176. `gates.json` G4 measured fields mix calibrated values with the raw bootstrap delta (fix R5). G4b not evaluated; DistilBERT not run |
| G5 — Duplicate AI | **PASS** (provenance caveat) | Saved duplicate artifact values: exact F1 0.6667; hybrid F1 0.9971, precision 0.9942, recall 1.0, delta +0.3304 CI [+0.2690,+0.4035]; validation 230 pairs / test 360; threshold 0.86; ARI 0.4065; labels are rule-assisted single-annotator (`reviewed_pairs.json:4`), not human-reviewed as spec text says (fix R2) |
| G6 — LLM extraction | **FAIL** | Independent recompute from `gold.json`: n=150; schema valid 107/150 = 0.7133; grounding 242/476 = 0.5084; unsupported 234/476 = 0.4916; latency mean 93.70 s, p50 68.93 s, p95 223.21 s, max 333.30 s; category tp/fp/fn 65/85/85; relief 31/1/186; annotation method all `builder_rule_assisted_single_annotator` |
| G7 — Calibration/selective | **PASS** | Stored artifacts/docs agree: ECE 0.02167 (uncalibrated 0.05157, −58.0% relative); Brier skill 0.27968; selective error 0.23868 vs 0.28668 full (+16.74% at 80% coverage); curves exist; unit tests cover metric formulas |
| G8 — Demo & Docker | **PARTIAL** | Static bundle `190,240` gzip bytes (0.91% of 20 MB); static Playwright 10/10 (30.9 s QA); live Docker UI inline Playwright pass (6 views, 1 h1, aria-current, banner/footer, no console errors, no external requests); compose healthy, non-root/read-only/cap-drop/offline pass; score p95 0.0114 s (QA n=10); **valid `/extract` 503 after 100.89 s** (build n=3: 51.6–67.2 s, all 503); G8 remains PARTIAL |
| G9 — Governance/honesty | **PASS** (with documentation defects) | Cards/NOTICE/licenses/PII scans/secret scans/raw-data checks pass; G4/G6/G8 negative/shortfall and data vintage are disclosed in build artifacts/UI; however stale spec/manual-annotation claims and numeric/Node inconsistencies are DoD documentation failures (R2/R5/R6) |

## 2. Commands run and observed results

All commands run at HEAD `7045a1fc3bdf985022794df5364d4f4ca00b9c38` from the project root unless noted. Working tree was clean before this report.

### Python / repository checks

| Command | Actual result |
|---|---|
| `git status --porcelain=v1` | empty before QA report; no tracked changes made by QA |
| `git diff --stat cd39048..HEAD` | 144 files changed, 86,933 insertions(+), 357 deletions(-); `config/default.yaml` unchanged; spec docs/.nvmrc/.gitignore/NOTICE modified in build commit |
| `uv lock --check` | exit 0; `Resolved 90 packages in 196ms` |
| `uv sync --frozen --extra dev` | exit 0; `Uninstalled 2 packages in 155ms` (`diskcache==5.6.4`, `llama-cpp-python==0.3.2`; optional LLM runtime is not in the dev extra; no tracked files changed; tests below were run before this sync) |
| `.venv/Scripts/python.exe -m pytest tests -q` | exit 0; `31 passed, 1 warning in 99.57s`; warning is Starlette TestClient deprecation; `/extract` tests monkeypatch `FakeLlama` (`tests/test_api_contract.py:133`) |
| `ruff check .` | exit 0; `All checks passed!` |
| `ruff format --check .` | exit 0; `48 files already formatted` |
| `mypy src` | exit 0; `Success: no issues found in 19 source files` |
| `mypy src scripts` | **exit 1; `Found 29 errors in 5 files (checked 29 source files)`**: `run_llm_extraction.py`, `train_ml.py`, `duplicate_clusters.py`, `build_embeddings.py`, `audit_dataset.py` (disclosed in `docs/build-report.md:218`; CI runs only `mypy src`) |
| Secret scan | `git ls-files` danger-path scan: no tracked `.env`/keys/raw/model binaries (only `.env.example`); `git grep` and `git log -p --all` patterns for AWS/GitHub/OpenAI/Google/Slack keys/private keys: zero hits; largest tracked files are screenshots/JSON (max 2,722,761 bytes screenshot); `.gitignore` covers raw/cache/models/env/secrets |
| Raw snapshot recompute | cached ZIP bytes `63,867,562`, SHA-256 matches manifest/NOTICE; pandas ZIP load 23.32 s; split/overlap recompute job completed in 188.44 s; counts above; split recompute independent: rows train/val/test 272,532/242,240/494,360; narrative rows 67,860/28,385/38,396; overlap groups 0; manifest `group_overlap_checks` all 0 |
| Fixture check | `data/fixtures/` CSV 107,023 bytes, SHA-256 `8c81b9c0af1c3b075c9c5e5b1636d08ac86c6d2ae4e12c55cc50537309963d76`; 300 rows; no email/url/ssn/phone/long-digit matches; `XXXX` 365; `[REDACTED]` 58 |
| Demo/fixture safety | `artifacts/demo/{cases,aggregate}.json` byte-identical to `web/public/data/` copies; 100 cases; 46 narrative excerpts ≤699 chars; 24 LLM evidence entries; no `complaint_id`; PII scan 0 hits; `aggregate.json` G8 measured `static_bundle_gzip_bytes=188963` stale vs final `190240` (`artifacts/metrics/verification.json:103` documents pre-final export; README/docs do not) |
| Gold artifact check | 150 JSONL rows; all `annotation_method=builder_rule_assisted_single_annotator`; summary max 160 chars, excerpt max 199; PII scan over summary/excerpt/gold fields: 0 email/url/ssn/phone/long-digit/account hits; `[REDACTED]` in 26 summaries and 30 excerpts; `XXXX` in 70/77; summaries are not passed through `scrub_text` by current script path (R7) |
| Model artifacts | GGUF `artifacts/models/gguf/qwen2.5-1.5b-instruct-q4_k_m.gguf`: 1,117,320,736 bytes, SHA-256 `6a1a2eb6d15622bf3c96857206351ba97e1af16c30d7a74ee38970e434e9407e`; embeddings `.npy`: 115,496,576 bytes, SHA-256 `ede7aea66117aa439b22633da312201e066c7f7f33b9fcd6f4b55009b145658f`; both match manifests/NOTICE |
| License/NOTICE check | NOTICE has CFPB attribution, public-data/data-use links, FOIA archive, no-SPDX caveat, no-endorsement, pinned size/SHA, model licenses/checksums; `licenses/Apache-2.0.txt`, `MIT.txt`, `BSD-3-Clause.txt`, `BSD-2-Clause.txt` present; `licenses/ledger.json` entries permissive; **ledger omits `uv` and several package.json dev entries (`@eslint/js`, `@types/node`, `@types/react`, `@types/react-dom`)** (R8) |

### Web / UI / Docker / API checks

Node `v26.9.0`, npm `12.2.1`:

| Command / probe | Actual result |
|---|---|
| `npm run lint` | exit 0 |
| `npm run typecheck` | exit 0 |
| `npm run build` | exit 0; Vite 8.4.6; index 856 raw/469 gzip; CSS 29,705/6,842 gzip; JS 304,929/91,268 gzip |
| `npm run test:bundle-size` | exit 0; `TOTAL 1,053,767 raw / 190,240 gzip bytes`; 0.91% of 20,971,520 budget; matches `verification.json` |
| `npx playwright test --project=static` | exit 0; `10 passed (30.9s)`; covers six views, filters, evidence spans, duplicates, calibration, error gallery, keyboard, mobile 375 px, retry, no external requests/console errors |
| Live Docker UI inline Playwright (`http://[::1]:8080/`, 1280×900) | HTTP 200, `server: nginx/1.29.8`; vintage banner and footer visible; all six views `h1` count 1 and `aria-current=page`; console errors `[]`; external requests `[]` (3.94 s) |
| Screenshots | 7 PNGs in `docs/screenshots/`: 6 views + mobile triage; valid PNG signatures/dimensions (e.g., 01 1440×2012, 07 375×812); max 2,722,761 bytes; no dedicated Docker-UI screenshot; visual pixel comparison not performed |
| Compose containers | `complaintops-lab-api-1` healthy, image 1.83 GB, ports 0.0.0.0:8000/[::]:8000; `complaintops-lab-web-1` healthy, image 64.4 MB, 0.0.0.0:8080/[::]:8080; API uid 10001, web uid 101; `ReadonlyRootfs=true`, cap_drop ALL, no-new-privileges, `/tmp` tmpfs 256m/32m, API assets mount read-only, memory limit 6,442,450,944 bytes |
| Host port note | `http://localhost:8080/` and `http://127.0.0.1:8080/` return 404 (unrelated wslrelay shadow); `http://[::1]:8080/` returns 200; README/build report disclose the shadowing; acceptance §8 `BASE_URL=http://localhost:8080` command would fail on this host as written |
| API live smoke | `/health` 200 `offline:true`; `/model-info`, `/audit`, `/metrics`, `/complaints?limit=5`, `/complaint/demo-001` 200; unknown case 404 `case_not_found`; `/score` valid 200 (relief_probability 0.011386, risk_band low; no narrative echo), forbidden field 422 `forbidden_field`, malformed JSON 400 `invalid_json`, >64 KB body 413 `request_too_large`, narrative 8001 chars 422; `/similar` narrative 200, narrative+case_id 422, case_id-only 200, narrative-less case 422, malformed case_id 422 |
| `/score` latency | QA n=10: p50 0.0095 s, p95 0.0114 s, max 0.0122 s; build n=30 p95 28.9 ms; both under 2 s target |
| `/extract` live | 8001 chars 422; `"a "*4000` token cap 422 `token_limit_exceeded`; valid `demo-002` (699 chars) took **100.89 s → HTTP 503 `extract_timeout`**, `Retry-After: 5`, request id `req-1c97a44860be4e82`; build report n=3 valid calls 51.6–67.2 s all 503; **no live 200/schema metadata observed** |
| Offline proof | `docker run --rm --network none --read-only --tmpfs /tmp:size=256m,mode=1777 --cap-drop ALL --security-opt no-new-privileges:true ...` offline proof PASS: `network_blocked:true`, `OSError: [Errno 101] Network is unreachable`, `/health` 200 (cold 28,707 ms), `/model-info` 200 (65 ms), `/score` 200 (29 ms), score no-echo true |
| Logs | `docker logs complaintops-lab-api-1` metadata-only request events; unique narrative marker sent to `/score` had 0 hits; no raw narrative found |
| **Nginx security headers** | `/` response has only `content-type: text/html`, `cache-control: no-cache`; `/assets/index-ru5g0U5I.js` has only `content-type: application/javascript`, `cache-control: max-age=31536000, public, immutable`; **missing CSP, X-Content-Type-Options, X-Frame-Options, Referrer-Policy, Permissions-Policy on main UI/assets**; `/health.txt` and `/api/*` do receive them; `/api/*` duplicates them (`nosniff, nosniff`) — cause: `docker/nginx.conf:18-22` server-level `add_header` is overridden by `location /assets/` (`:30-34`, line 33 `add_header Cache-Control`) and `location /` (`:50-53`, line 52 `add_header Cache-Control`) |

## 3. Definition of Done checklist

Status vocabulary: PASS / PARTIAL / FAIL / N/A (with reason). SHIP-phase items are marked N/A pending SHIP, not defects unless falsely claimed.

### 3.1 Business and program

| DoD item | Status | Evidence / QA note |
|---|---|---|
| Problem statement, target user/persona, workflow, enterprise use case explicit | PASS | `docs/prd.md` §§1–4, personas/workflow/business case; README overview |
| Business value, KPI/ROI, success metrics, scope, non-goals, assumptions, risks documented | PASS | `docs/prd.md`, `docs/program-plan.md` risk register; no invented achieved ROI; no unsupported production claim |
| Market/trend claims cite real sources with dates/links in research/README | PASS | README/data-card/prd/NOTICE cite CFPB Release 24, FOIA archive, data-use page, HF model cards/URLs; external URLs not fetched live by QA, pinned snapshot facts verified from cache/manifests |
| Architecture diagram and component responsibilities documented | PASS | `docs/architecture.md` Mermaid + repo layout; minor stale `.nvmrc # 22` line (R6) |
| Data card: source, URL, license/terms, size, schema, collection date, limitations, PII/compliance | PASS | `docs/data-card.md` cross-checked against cached ZIP manifest/audit: size/SHA/rows/fields/date range/counts match; no-SPDX caveat and PII notes present |
| Evaluation plan compares naive baseline with metrics, slices, thresholds | PARTIAL | Baselines B0–B5, metrics, slices, G1–G9 present and thresholds defined; frozen header/status and manual-annotation claims contradict measured build (R2) |
| Deployment/operations plan covers environment, cost, monitoring, rollback, secrets handling | PARTIAL | Topics covered in `docs/deployment-plan.md`; Node 22 pin is wrong (R6) and Nginx security-header configuration is ineffective in production (R1) |

### 3.2 Engineering quality

| DoD item | Status | Evidence / QA note |
|---|---|---|
| Reproducible environment (lockfile, pins, `.python-version`/equivalent) + clean-checkout setup | PARTIAL | `.python-version=3.11`, `.nvmrc=26` matches code/CI/Docker, `uv.lock`/`web/package-lock.json` present; `uv lock --check` + `uv sync --frozen --extra dev` exit 0; QA did not rerun clean `npm ci` (existing `web/node_modules` used; build report records prior install); docs still say Node 22 (R6) |
| Code modular, typed, formatted, linted, free dead code/secrets | PARTIAL | ruff check/format, eslint, `tsc`, `mypy src` pass; **`mypy src scripts` fails 29 errors/5 files** (R3); secret scan clean; code modules organized |
| Automated tests cover critical data/model/eval/API/UI; pass locally and CI | PASS (local; CI N/A) | 31 pytest + 10 Playwright pass locally; `/extract` tests mock `FakeLlama`; CI result is SHIP-phase N/A (workflow file exists) |
| CI workflow runs install, lint, typecheck/tests, build on push/PR; result verified | N/A (SHIP) | `.github/workflows/ci.yml` has Python/web/docker jobs (install/lint/typecheck/tests/build); no remote CI run in build phase; result verification belongs to SHIP; note workflow typecheck uses `mypy src` while acceptance plan says `mypy src scripts` (R3) |
| Input validation/error handling at trust boundaries; no hardcoded credentials; `.env.example` only | PASS | Live API 422/400/413/429 contract checks; Pydantic `extra="forbid"`; body/narrative/token caps; `.env.example` contains only non-secret config; secret scans clean |
| Logging/observability/health; sensible performance/cost documented | PASS | `/health`, `/model-info`, `/audit`, `/metrics`; structured metadata-only logs; unique narrative marker absent from logs; score latency documented and measured; `/extract` latency shortfall disclosed |
| Dockerfile + compose build; local smoke passes (`docker compose up` + endpoint/UI check) | PASS | Containers healthy; API/proxy/UI smoke verified; non-root/read-only/cap-drop/offline proof; static Docker UI inline Playwright 6 views pass; `/extract` 503 is tracked under G8/R4 |
| Sample/demo data included/reproducible; no paid/private API for core demo | PASS | 300-row redacted fixture, 100 redacted demo cases generated by `export_demo_data.py`, precomputed LLM evidence, offline runtime; no paid/API-key dependency |
| Accessibility and security basics: no secrets/injection/unsafe deserialization/unvalidated inputs | FAIL | Security scans, input validation, non-root containers, keyboard/heading Playwright pass; but deployed UI/assets lack CSP/X-Content-Type-Options/X-Frame-Options/Referrer-Policy/Permissions-Policy because inherited Nginx headers are suppressed (R1) |

### 3.3 AI/DS solution quality

| DoD item | Status | Evidence / QA note |
|---|---|---|
| Reproducible pipeline data → features → train/fit → eval → inference/dashboard/API | PASS (with R7 caveat) | Scripts/package/config/seeds/manifests present; raw/split independent recompute matches; saved artifacts/checkpoints/embeddings/GGUF verified; current gold-writing code lacks summary scrub enforcement (R7) |
| Baseline implemented; final approach beats or clearly explains vs baseline on held-out | PASS (with R5 caveat) | B0–B5 implemented; G3 PASS independently checked; G4 negative and G6 failure explained honestly; G4 numeric/label misalignment is a reporting defect (R5), conclusion unchanged |
| Model/analysis card with assumptions, metrics, error analysis, limitations, bias/fairness/robustness, intended use | PASS | `docs/model-card.md` has measured metrics, slices, error taxonomy/failures, single-annotator limitation, fairness/robustness, non-claims |
| Evaluation artifacts saved and reproducible by one command | PASS (artifacts verified) | `artifacts/metrics/*.json`, curves/slices/demo/gates saved; `evaluate.py` documented; QA did not re-execute it to avoid overwriting tracked artifacts; stored G3/G6/G4 values independently checked where computed |
| Inference/demo works end-to-end on sample; outputs validated/explained | PARTIAL | Static workbench + `/score` + `/similar` + demo evidence work and are explained; **live Docker `/extract` returned 503 on the only valid QA call (100.89 s) and all build calls; no successful live `/extract` 200 observed** (G8 PARTIAL, R4) |

### 3.4 Product and UX

| DoD item | Status | Evidence / QA note |
|---|---|---|
| Usable interface: dashboard/API/CLI with labels, empty/error/loading states, instructions | PASS | Six-view static workbench; 10 Playwright tests cover views/filters/errors/retry/keyboard/mobile; live Docker UI smoke passes; API error envelopes verified |
| README quickstart, architecture, results, demo link/screenshots, limitations, license | PARTIAL | README complete overall; stale diagram `0.82%` vs `0.91%` (R6); G4 comparator `0.4880` mislabeled raw (R5); public demo link is SHIP-phase pending and not claimed |
| Screenshots/static demo assets demonstrate working product (not just diagrams) | PASS (minor gap) | 7 valid screenshots incl. all six views + mobile; static demo and live Docker UI verified via Playwright; no dedicated Docker-UI screenshot and no visual pixel review by QA |
| User-facing copy/documentation clear, accurate, free unsupported claims | FAIL | Spec docs still claim manual/human annotation and human-adjudicated unsupported rate; evaluation plan says all gates OPEN/no model trained; Node 22 stale; README/aggregate bundle-size inconsistency; G4 comparator mislabeled (R2/R5/R6). Disclaimers/no-ranking/no-adverse-decision copy is good |

### 3.5 Deploy and publish

| DoD item | Status | Evidence / QA note |
|---|---|---|
| Local full-stack deployment verified with commands/evidence in build/report | PASS (G8 partial) | Live containers healthy; endpoint/UI/offline smoke verified; build report has commands/output; `/extract` 503 honestly recorded |
| Public GitHub repository exists under configured owner, default branch pushed, no secrets in history | N/A (SHIP) | No remote push in QA scope; local history secret scan clean; build README explicitly says public deployment not claimed |
| Public demo: GitHub Pages/public URL HTTP 200 or documented fallback | N/A (SHIP) | Public Pages not deployed/claimed; local static demo verified; fallback static tier described |
| Release `v1.0.0` with notes; repo description/topics; README badges | N/A (SHIP) | Not created/claimed in build phase |
| `docs/ship-report.md` records repo URL, demo URL, CI status, commands, residual risks | N/A (SHIP) | `ship-report.md` belongs to SHIP phase; not present in build scope |

### 3.6 Independent QA

| DoD item | Status | Evidence / QA note |
|---|---|---|
| Fresh QA worker ran tests, lint/typecheck, Docker smoke, secret scan, reviewed docs/claims | PASS | This report; commands/results above; note npm clean install not rerun and optional LLM runtime packages removed from ignored `.venv` by `uv sync` (Docker unaffected) |
| `docs/qa-report.md` has verdict PASS/FAIL, evidence, required fixes | PASS | This file committed alone |
| Coordinator verified PASS artifacts before advancing to ship; failures fixed and re-reviewed | N/A (coordinator) | Verdict FAIL: fix R1–R8 then rerun fresh QA |

### 3.7 Program hygiene (coordinator/factory-owned)

| DoD item | Status | Evidence / QA note |
|---|---|---|
| Project item updated through phases and marked done after retro; program item commented | N/A (coordinator) | Outside repo/QA scope; `factory/state.json` not modified |
| `factory/state.json` completed entry recorded; retro lessons captured | N/A (coordinator) | Not modified per instructions |
| Next research round starts automatically after completion | N/A (coordinator) | Outside QA scope |

## 4. Required fixes (prioritized)

### R1 [P0] Restore security headers on all Nginx-served UI and asset responses

- **Evidence:** `docker/nginx.conf:18-22` defines `X-Content-Type-Options`, `X-Frame-Options`, `Referrer-Policy`, `Permissions-Policy`, and CSP at server level, but `location /assets/` (`:30-34`, line 33 `add_header Cache-Control`) and `location /` (`:50-53`, line 52 `add_header Cache-Control`) define their own `add_header`, suppressing inheritance. Live responses from `complaintops-lab-web-1` at `http://[::1]:8080/` and `/assets/index-ru5g0U5I.js` have **none** of those five headers; `/health.txt` and `/api/*` have them, and `/api/*` has duplicated security headers.
- **Fix:** Repeat the security headers inside each `location` (preferred: an included snippet/`include` in every location) or otherwise preserve them when setting cache policy; deduplicate headers on proxied `/api/*`. Add a smoke assertion checking `/`, an asset, `/health.txt`, and `/api/model-info` for all required headers and absence of duplicates.

### R2 [P1] Reconcile annotation provenance and frozen-spec status; add dated decision-log amendments

- **Evidence:** Actual provenance is `builder_rule_assisted_single_annotator` for all 150 gold rows (`data/gold/gold_annotations.jsonl`, `artifacts/metrics/gold.json` description says deterministic rule annotator over token-truncated input, builder spot-check only, no second independent annotator). `data/gold/reviewed_pairs.json:4` says builder rule-assisted single-annotator pair adjudication. Yet frozen spec docs still claim:
  - `docs/architecture.md:285` "manually annotated by the builder"; `:271` "human-reviewed pair validation set ... manually confirmed"
  - `docs/prd.md:32` "manually annotated gold set"; `:137` "human-reviewed pairs"
  - `docs/evaluation-plan.md:5` "Frozen pre-registration, all gates OPEN — no model has been trained, no metric achieved"; `:202` "(All OPEN)"; `:123,126,183,185,192` human-reviewed/manual annotation/human-adjudicated unsupported rate/manually confirmed
  - `docs/program-plan.md:173-179` decision log contains only D-001; no dated amendment for rule-assisted annotation/pair labeling, G2 coverage correction 55.13→56.53, Node 26 bump, or mypy scope.
- **Fix:** Add dated decision-log amendments recording each deviation with evidence and impact (do not silently rewrite freeze history); update/replace stale spec claims with actual rule-assisted reference-label method and disclose builder spot-check/no second annotator (and unsupported-rate computation by span verifier, not human adjudication). Update evaluation-plan headers/status and add a note that the original pre-registration can be retained as historical text only if clearly marked superseded. Do not demand unavailable human labor if the limitation is honestly documented.

### R3 [P1] Resolve `mypy src scripts` failure or formally narrow the checked scope

- **Evidence:** `mypy src scripts` exits 1 with 29 errors across 5 scripts (`run_llm_extraction.py`, `train_ml.py`, `duplicate_clusters.py`, `build_embeddings.py`, `audit_dataset.py`); `docs/acceptance.md:155` requires `uv run mypy src scripts` exit 0; build report line 218 discloses the shortfall; CI/README run only `mypy src`.
- **Fix:** Either fix the 29 typing errors so the acceptance command passes, or record a dated decision changing the acceptance/deployment/CI/README typecheck scope to `mypy src` (with rationale that scripts are not typed), ensuring CI and docs agree. Do not silently ignore the failed command.

### R4 [P1] Make `/extract` work end-to-end or formally narrow the advertised feature/DoD claim

- **Evidence:** Live valid `POST /extract` on 699-char `demo-002` took 100.89 s and returned HTTP 503 `extract_timeout`; build recorded 3/3 valid calls 503 after 51.6–67.2 s; no 200/schema metadata observed in Docker; unit tests pass only because `FakeLlama` is injected (`tests/test_api_contract.py:133`). README advertises `/extract` and acceptance §9 expects valid `/extract` schema/grounding metadata; G8 is PARTIAL and DoD inference end-to-end is only partial.
- **Fix:** Either obtain a successful real-model `/extract` 200 within the advertised bound on target CPU (optimize prompt/token budget/threads/timeout or hardware; any threshold change requires decision-log amendment) and add a non-mocked live integration smoke, or explicitly mark `/extract` experimental/unavailable in this CPU environment in README/acceptance/API/docs and record the narrowed DoD claim. Keep G8 PARTIAL until evidence changes.

### R5 [P1] Align G4 raw-vs-calibrated PR-AUC values and labels

- **Evidence:** Raw values: final `artifacts/metrics/ai.json` MiniLM raw `0.4521727` (`test_raw_uncalibrated`), while bootstrap/aggregate resample raw values are MiniLM `0.4522764` and TF-IDF `0.4883915`; delta −0.0361151 uses the resample values. Calibrated values: MiniLM 0.4442559, TF-IDF 0.4880176. `artifacts/gates.json` G4 measured lists `minilm_test_pr_auc: 0.4442559` and `tfidf_test_pr_auc: 0.4880176` beside `delta_pr_auc: -0.0361151` (raw delta). Docs call TF-IDF `0.4880` the raw comparator: `README.md:115,120`, `docs/model-card.md:127,142,173`, `docs/build-report.md:106,111,206`, `docs/acceptance.md:25,209`.
- **Fix:** Store/report raw and calibrated values explicitly with labels; make `delta_pr_auc` reference the same raw estimator (or label estimator); update all docs/UI/aggregate text to report raw TF-IDF `0.4884` vs raw MiniLM `0.4522` (`ai.json`; bootstrap resample `0.4523`) alongside calibrated `0.4880`/`0.4443`. G4 remains FAIL.

### R6 [P2] Reconcile stale numeric, bundle, and Node-version documentation

- **Evidence:** `README.md:28` says `0.82%` of 20 MB while README `:49,138` and `verification.json` say `190,240` bytes = `0.91%`; `artifacts/demo/aggregate.json` and `web/public/data/aggregate.json` embed G8 measured `static_bundle_gzip_bytes=188963` versus final `190240` (only `artifacts/metrics/verification.json:103` notes the pre-final export); docs say Node 22 (`docs/deployment-plan.md:15,72`, `docs/architecture.md:118`, `docs/acceptance.md:52`) while `.nvmrc=26`, `docker/Dockerfile.web:1` `node:26-bookworm-slim`, CI Node 26, NOTICE Node 26.9.0, build-report Node 26.9.0; `docs/evaluation-plan.md:5,202` still says all gates OPEN.
- **Fix:** Correct README diagram to 0.91%; regenerate/copy demo aggregate after final evaluate or annotate the embedded value and disclose in build/demo docs; update Node pins/docs to 26 (or add decision if reverting); update evaluation-plan status headers to measured statuses/historical-spec wording.

### R7 [P2] Enforce gold-summary scrubbing in the writing path

- **Evidence:** Committed `data/gold/gold_annotations.jsonl` is independently clean (0 email/url/ssn/phone/long-digit/account hits in summary/excerpt/gold fields; 26 summaries contain `[REDACTED]`), but `scripts/run_llm_extraction.py:189-205` builds `gold = annotate_reference(text)` and writes `gold_canon` without applying `scrub_text`; only demo output at `:386` applies `scrub_text`. `docs/build-report.md:141` claims the committed summaries are scrubbed with the demo helper; regeneration from the current script would not guarantee this.
- **Fix:** Apply `scrub_text` to `alleged_issue_summary` before writing gold annotations (or make `annotate_reference`/post-processing scrub it), add a regression test asserting no PII patterns survive, and keep the report claim accurate.

### R8 [P2] Complete the dependency license ledger coverage

- **Evidence:** `licenses/ledger.json` has 25 Python dependency entries (no `uv`) and 11 frontend entries; `web/package.json` also declares `@eslint/js`, `@types/node`, `@types/react`, `@types/react-dom`; `NOTICE.md` §3 lists `uv 0.12.12`, and acceptance §6 requires the finalized ledger from lockfiles with no unlisted dependency.
- **Fix:** Add the missing build/dev entries (or explicitly document deliberate exclusion/scope in the ledger and NOTICE) with versions/licenses, or update the acceptance rule consistently.

## 5. Residual risks and unverified items

- **Clean `npm ci` not independently rerun**; web commands ran from existing `web/node_modules` (build report records prior install). `uv sync --frozen --extra dev` ran and exited 0 but removed optional `llama-cpp-python`/`diskcache` from the ignored host `.venv` (not in dev extra; no tracked changes; Docker stack unaffected).
- **Docker images were not rebuilt during QA**; live containers built at HEAD were inspected/smoked. Public GitHub repo/CI result/Pages/v1.0.0/`ship-report.md` are SHIP-phase N/A and not claimed anywhere as complete.
- **`evaluate.py` was not re-executed** to avoid rewriting tracked artifacts; key stored metrics/raw counts were recomputed independently where feasible (G1, G2, G3, G4 arithmetic, G6), while G5/G7 artifact values were checked against saved JSONs/tests.
- **`/extract` latency is severe:** live QA call 100.89 s → 503; build calls 51.6–67.2 s → 503. Offline proof demonstrates health/model-info/score without network, but did not demonstrate a successful `/extract`; LLM extraction remains unusable in the Docker runtime as tested.
- **Docker UI Playwright documented command** `BASE_URL=http://localhost:8080 npx playwright test --project=docker` (acceptance §8 line 160) was not run because this host's IPv4 `localhost`/`127.0.0.1` port 8080 is shadowed by unrelated `wslrelay`; QA ran an equivalent inline Playwright smoke against `http://[::1]:8080` and verified API proxy/UI. Use `[::1]` or a free host port when reproducing on this machine.
- **Screenshots** were validated by PNG signatures/dimensions and existence, not visually compared pixel-by-pixel; no dedicated Docker-UI screenshot exists. Live static and Docker-UI Playwright cover the six views.
- **External URLs** (CFPB/data-use/FOIA/HF pages) were not fetched live during QA; citation presence and pinned snapshot/manifests were verified from cached files and repo artifacts.
- **Pair-label provenance:** G5 metric values are from saved artifacts; pair labels are rule-assisted single-annotator, not independently human-reviewed. Combined with G6 single-annotator reference labels, the evaluation carries the disclosed annotation subjectivity limitation.

## 6. Files and endpoints verified

- **Docs/artifacts:** `README.md`, `docs/*.md`, `NOTICE.md`, `licenses/ledger.json` + license texts, `docs/screenshots/*.png` (7 valid PNGs), `data/manifests/novdec2025.json`, `data/manifests/split_manifest.json`, `data/fixtures/`, `data/gold/gold_annotations.jsonl`, `data/gold/reviewed_pairs.json`, `artifacts/metrics/{audit,ml,ai,bootstrap,gold,duplicates,calibration,verification,secret_scan,docker_smoke,offline_proof,docker_meta}.json`, `artifacts/gates.json`, `artifacts/demo/{cases,aggregate}.json`, `web/public/data/` copies, `artifacts/models/gguf/qwen2.5-1.5b-instruct-q4_k_m.gguf`, `artifacts/models/embedding_minilm_embeddings.npy`.
- **Local endpoints verified:** API `http://127.0.0.1:8000` (`/health`, `/model-info`, `/audit`, `/metrics`, `/complaints`, `/complaint/{id}`, `/score`, `/similar`, `/extract` caps/error/timeout), UI `http://[::1]:8080/` + `/health.txt` + `/api/model-info` + `/api/score`, Docker Compose services `complaintops-lab-api-1` and `complaintops-lab-web-1`, `docker logs` metadata-only behavior.
- **Not verified/not applicable here:** public GitHub repository, CI run status, GitHub Pages URL, release `v1.0.0`, `docs/ship-report.md`, coordinator/factory state updates (SHIP/coordinator phase; not claimed by build).

## 7. QA verdict

**FAIL** — required fixes R1–R8 (P0: R1; P1: R2–R5; P2: R6–R8). Re-run fresh QA after fixes; do not advance to SHIP on the current build.
