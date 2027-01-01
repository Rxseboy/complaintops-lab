# Ship Report — ComplaintOps Lab

| Field | Value |
|---|---|
| Status | **SHIPPED (2026-12-31): public repo, CI, GitHub Pages demo, and release `v1.0.0` verified** |
| Repo | <https://github.com/Rxseboy/complaintops-lab> (public; default branch `main`; description + 9 topics set under owner `Rxseboy`) |
| Public demo | <https://rxseboy.github.io/complaintops-lab/> (GitHub Pages static workbench; HTTP 200 verified; precomputed offline tier only) |
| Release | <https://github.com/Rxseboy/complaintops-lab/releases/tag/v1.0.0> (`v1.0.0`; annotated tag on SHIP release commit `94c950da52973b43e173e557090480d17abf52c6` on `main`) |
| QA | **PASS** — independent QA round 3 at QA HEAD `73efe47`; report commit `cbb7d60fe4f18d96184da261188941175a8962cd` ([`qa-report.md`](qa-report.md); byte-identical) |
| Tag / release commit | Annotated tag `v1.0.0` → `94c950da52973b43e173e557090480d17abf52c6` (SHIP release commit on `main`); QA baseline `cbb7d60fe4f18d96184da261188941175a8962cd` |
| CI run (QA baseline `cbb7d60`) | <https://github.com/Rxseboy/complaintops-lab/actions/runs/52928280941> — **success**; jobs: Web build and Playwright (Node 26) success, Python checks (3.11) success, Docker Compose config and build success |
| Pages workflow run (QA baseline `cbb7d60`) | <https://github.com/Rxseboy/complaintops-lab/actions/runs/52928280836> — **success** (build + deploy) |
| CI run (SHIP release commit `94c950d`) | <https://github.com/Rxseboy/complaintops-lab/actions/runs/52931042319> — **success**; Python checks (3.11), Web build and Playwright (Node 26), Docker Compose config and build all success |
| Pages workflow run (SHIP release commit `94c950d`) | <https://github.com/Rxseboy/complaintops-lab/actions/runs/52931042315> — **success** (build + deploy) |
| Gate summary | G1 PASS · G2 PASS · G3 PASS · G4 **FAIL** (honest negative) · G5 PASS · G6 **FAIL** (honest negative) · G7 PASS · G8 **PARTIAL** (only `/extract` latency check fails; 8/9 checks true) · G9 PASS |
| Local final checks | pytest 37 passed; ruff check/format passed; mypy src scripts passed; web lint/typecheck/build passed; bundle 190,803 gzip bytes (0.91% of 20 MB) PASS; Playwright static 10/10; Docker compose config exit 0; local Docker smoke 22/22 checks true (`--skip-extract`) |
| Ship report | This file; QA report unchanged (`git diff --exit-code cbb7d60 -- docs/qa-report.md` exit 0) |

## 1. Publication Verification

- **Repository:** created with `gh repo create Rxseboy/complaintops-lab --public --source . --remote origin --push ...`; verified `PUBLIC`, default branch `main`, description set, 9 topics set (`consumer-finance`, `cfpb`, `complaint-triage`, `narrative-evidence`, `calibrated-risk`, `static-workbench`, `docker`, `machine-learning`, `nlp`). `main` tracks `origin/main`.
- **GitHub Pages:** enabled with `gh api -X POST repos/Rxseboy/complaintops-lab/pages -f build_type=workflow`; settings verified `html_url=https://rxseboy.github.io/complaintops-lab/`, `build_type=workflow`, `public=true`, `https_enforced=true`.
- **Public URL checks:** HTTP 200 on Pages root, built JS/CSS assets, `/data/cases.json`, and `/data/aggregate.json` (both fetched JSON deep-equal to tracked `web/public/data/*`; byte sizes differ only due to Pages JSON whitespace/minification; `generated_at` matches). `/health.txt` is 404 on Pages by design: Pages serves the static precomputed workbench only; `/health`, `/score`, `/similar`, `/extract` are local Docker API endpoints and are not claimed on Pages.
- **Public Playwright smoke:** root HTTP 200; banner and disclaimer visible; all six views rendered with `h1`; `rows=100`; risk filter `high` gives `highRows=38` (matches `artifacts/demo/cases.json`); Node 26 copy true; `/data/cases.json` HTTP 200 (230,015 bytes) and `/data/aggregate.json` HTTP 200 (468,491 bytes); zero external network requests; zero console errors; case detail includes redacted narrative excerpt. The detail label is present in the DOM for narrative-less cases by UI contract.
- **Badges:** verified HTTP 200 for `https://github.com/Rxseboy/complaintops-lab/actions/workflows/ci.yml/badge.svg` and `.../pages.yml/badge.svg`; both are linked in README.
- **Release:** `v1.0.0` annotated tag pushed and GitHub release created with notes from a temporary local file (not committed). `gh release view v1.0.0 --json url,tagName,isDraft,isPrerelease,publishedAt,targetCommitish,name` verified `{"isDraft":false,"isPrerelease":false,"name":"ComplaintOps Lab v1.0.0","publishedAt":"2026-12-31T08:28:03Z","tagName":"v1.0.0","targetCommitish":"main","url":"https://github.com/Rxseboy/complaintops-lab/releases/tag/v1.0.0"}`; annotated tag `v1.0.0` resolves to commit `94c950da52973b43e173e557090480d17abf52c6`. Release notes include data/model provenance, license/no-SPDX/no-endorsement statements, pinned snapshot/model checksums, honest gate statuses, `/extract` and cold-start risks, non-claims, and local CPU Docker quickstart.
- **Final docs commits:** pushed to `main`; CI and Pages workflow runs created for the SHIP release commit `94c950d` and subsequent post-release docs commits were verified green after push (see §3 and repository Actions history).

## 2. QA Round 3, Gates, and Residual Risks

- **Independent QA round 3 verdict: PASS** ([`docs/qa-report.md`](docs/qa-report.md), QA HEAD `73efe47`, report commit `cbb7d60fe4f18d96184da261188941175a8962cd`). QA report was preserved byte-identical (`git diff --exit-code cbb7d60 -- docs/qa-report.md` exit 0).
- **Frozen gate statuses (no thresholds, config, splits, tests, or artifacts changed in SHIP):** G1 PASS, G2 PASS, G3 PASS, G4 FAIL (raw MiniLM+head 0.4522 vs raw TF-IDF 0.4880; negative result; raw vs calibrated labeled), G5 PASS, G6 FAIL (schema 0.7133, field F1 0.3207, grounding 0.5084, unsupported 0.4916), G7 PASS, G8 PARTIAL (only `/extract` p95 178.39 s > 30 s in committed smoke; 8/9 checks true), G9 PASS.
- **QA residual risks carried into README/release notes/this report:**
  - `/extract` is experimental/unreliable on the current CPU Docker host: QA live valid calls returned **3/3 HTTP 503 `extract_timeout`** at server 540.46 s, 291.82 s, and 136.88 s (first client timed out at 420 s; other clients ~291.88 s and 136.85 s). The committed build smoke was 1×503 / 2×200 (192.10 s, 55.01 s, 32.50 s; p95 178.39 s) and was **not reproduced** in QA. G8 remains PARTIAL; disclosure is accurate; no fake output was added.
  - Docker cold start hashes ~1.2 GB of bind-mounted assets: QA first `/health` took 255.4 s; first `compose up --build --wait` went unhealthy at 5m38s; clean retry succeeded at 5m01.95 s and a later exact run at 3m19.20 s; healthcheck timeout is 12 s and parallel cold scans can overlap.
  - `/score` host latency variance: QA p50 63.7 ms / p95 110.4 ms vs committed 7.6/10.2 ms, both ≤ 2 s. Cold narrative `/score` took 86.22 s and `/similar` 23.54 s on the QA host.
  - QA did **not** rerun: clean `npm ci`/fresh venv, mock/LLM unit paths beyond pytest, live token-over-cap `/extract`, live-browser Playwright on Docker, screenshot pixel review, or live external URL fetches. CI does run clean `npm ci --ignore-scripts` and fresh Python install.
- **Non-claims:** not production-ready; no automated adverse decisions; no legal/merit judgment; no company ranking or wrongdoing claims; no ROI/savings claims; no CFPB endorsement; historical Nov–Dec 2025 snapshot; company responses are company-reported proxies; complaint narratives are unverified allegations.

## 3. CI and Pages Verification

- **CI (QA baseline `cbb7d60`):** <https://github.com/Rxseboy/complaintops-lab/actions/runs/52928280941> — `status=completed`, `conclusion=success`.
  - Web build and Playwright (Node 26): <https://github.com/Rxseboy/complaintops-lab/actions/runs/52928280941/job/163864588259> — success.
  - Python checks (3.11): <https://github.com/Rxseboy/complaintops-lab/actions/runs/52928280941/job/163864588533> — success.
  - Docker Compose config and build: <https://github.com/Rxseboy/complaintops-lab/actions/runs/52928280941/job/163864588704> — success.
- **Pages (QA baseline `cbb7d60`):** <https://github.com/Rxseboy/complaintops-lab/actions/runs/52928280836> — `status=completed`, `conclusion=success`; build + deploy jobs success. Public Pages URL returned HTTP 200 after deployment.
- **SHIP release commit (`94c950da52973b43e173e557090480d17abf52c6`):** CI run <https://github.com/Rxseboy/complaintops-lab/actions/runs/52931042319> — **success**; jobs: Python checks (3.11) <https://github.com/Rxseboy/complaintops-lab/actions/runs/52931042319/job/163873666337>, Web build and Playwright (Node 26) <https://github.com/Rxseboy/complaintops-lab/actions/runs/52931042319/job/163873666695>, Docker Compose config and build <https://github.com/Rxseboy/complaintops-lab/actions/runs/52931042319/job/163873666987>. Pages workflow run <https://github.com/Rxseboy/complaintops-lab/actions/runs/52931042315> — **success**; build job <https://github.com/Rxseboy/complaintops-lab/actions/runs/52931042315/job/163873666553>, deploy job <https://github.com/Rxseboy/complaintops-lab/actions/runs/52931042315/job/163873840282>. Post-release docs commits on `main` are re-verified green after push.
- Badge endpoints verified HTTP 200; public Pages smoke verified as above.

## 4. Final Local Verification (SHIP Phase)

Commands were run from the repo root with the existing `.venv` and Node 26 toolchain (no dependency, config, test, gate, or artifact changes):

| Check | Command | Result |
|---|---|---|
| Offline unit/contract/artifact tests | `.venv/Scripts/python.exe -m pytest tests -q` | **37 passed**, 1 warning in 70.50 s (Starlette/httpx deprecation warning) |
| Ruff lint | `.venv/Scripts/python.exe -m ruff check .` | `All checks passed!` |
| Ruff format | `.venv/Scripts/python.exe -m ruff format --check .` | `54 files already formatted` |
| Mypy | `.venv/Scripts/python.exe -m mypy src scripts` | `Success: no issues found in 29 source files` |
| Web lint | `cd web && npm run lint` | exit 0 |
| Web typecheck | `cd web && npm run typecheck` | exit 0 |
| Web build | `cd web && npm run build` | exit 0; Vite 8.4.6 built in 1.14 s |
| Bundle size | `cd web && npm run test:bundle-size` | `TOTAL 1056641 raw / 190803 gzip (0.91% of 20 MB) PASS` |
| Static Playwright | `cd web && npx playwright test --project=static` | **10 passed** (45.8 s) |
| Compose config | `docker compose config -q` | exit 0 |
| QA report integrity | `git diff --exit-code cbb7d60 -- docs/qa-report.md` | exit 0 (byte-identical) |
| Raw/model history scan | `git log --all --name-only --pretty=format: \| sort -u \| rg -i ...` | clean; 158 tracked files; no raw/model/binary/secret paths |
| Secret scan | `gitleaks detect --source .` | 5,885 `generic-api-key` hits, all in `data/gold/reviewed_pairs.json` (`key_a`/`key_b` SHA-256 narrative hashes; false positives; no other file hit) — see §6 |

The same local checks were re-run after the final SHIP docs edits before commit/push; outcomes and counts were unchanged (docs-only changes).

## 5. Local Docker Smoke (SHIP Phase)

Host note: on this Windows host `127.0.0.1:8080` is shadowed by an unrelated listener, so the verified compose run used an **ignored temporary override** mapping API `18000:8000` and web `18090:8080` (`ports: !override`). No tracked compose/Docker/nginx/config file was changed. The override and smoke logs were deleted after use.

- **Cold start/build/wait:** `docker compose -f docker-compose.yml -f artifacts/tmp/compose.override.smoke.yml up -d --build --wait` → exit 0, **199 s (3m19s)**, both `complaintops-lab-api-1` and `complaintops-lab-web-1` Healthy. Cold-start hashing remains a real operational risk (see §2); this SHIP run succeeded without the QA first-run timeout.
- **Security headers:** exactly once for each of `X-Content-Type-Options`, `X-Frame-Options`, `Referrer-Policy`, `Permissions-Policy`, `Content-Security-Policy` on `/`, `/health.txt`, `/api/model-info`, JS asset, and CSS asset (all HTTP 200; `all_ok True`).
- **Container hardening inspected:** API uid `10001`, web uid `101`; both rootfs read-only, `cap_drop=[ALL]`, `no-new-privileges:true`; API memory `6442450944` bytes; assets bind mount read-only to `/app/artifacts`.
- **API/UI smoke:** `.venv/Scripts/python.exe artifacts/tmp/docker_smoke.py --api http://127.0.0.1:18000 --web http://127.0.0.1:18090 --skip-extract --score-n 10 --out artifacts/tmp/ship_docker_smoke.json` → exit 0, 116 s; **all 22 checks true**: health, `/model-info`, `/audit`, `/metrics`, `/complaints?limit=5`, `/complaint/demo-001`, unknown-id 404, `/score` 200 + no echo, forbidden field 422, bad JSON 400, >64 KB body 413, 8001-char narrative 422, 10× `/score` 200 (p50 **70.5 ms**, p95 **87.5 ms**, max 95.4 ms), `/similar` narrative 200, both narrative+case_id 422, case_id 200, narrative-less case 422, web root 200, web `/health.txt` 200, web `/api/model-info` 200, web `/api/score` 200.
- **`/extract` was not rerun in SHIP local smoke** (`--skip-extract`): QA3 live timeouts (3/3 503, 136.88–540.46 s) and committed smoke (1×503/2×200, p95 178.39 s) remain the measured evidence; `/extract` stays experimental/unreliable and G8 PARTIAL.
- **Containers torn down** with `docker compose ... down --remove-orphans` (exit 0); no containers left running.

## 6. Secret, PII, and Raw-Data Hygiene

- `gitleaks detect --source .` scanned the repository history and reported 5,885 `generic-api-key` findings; `jq -r '.[].File' <report> | sort -u` returns only `data/gold/reviewed_pairs.json`. Those are SHA-256 narrative hashes under `key_a`/`key_b` in the reviewed-pair gold file, not credentials; no other file produced a finding. This is a false-positive classification, not a suppressed failure.
- Repo's committed secret scan (`artifacts/metrics/secret_scan.json`) remains 143 files / 0 hits; QA demo redaction scan remains 0 violations.
- `git ls-files` = 158 tracked files; history/tracked raw/model/binary/secret path scan is clean; raw CFPB data and model binaries are not committed. No data, artifact, test, threshold, or gate file was modified by SHIP.

## 7. Provenance and Release Notes Summary

- **Data:** CFPB Consumer Complaint Database / FOIA Consumer Complaint Database Narratives Archive (public data; pinned Nov–Dec 2025 export, 1,009,132 rows · 134,641 narratives, **63,867,562 bytes**, SHA-256 `44fd05c01c9e90ae1abd6e0659898ec7362e7a6a53740e6b18a8d0a0ff3749e7`). CFPB public data has **no SPDX license identifier**; attribution and no-endorsement statement are in `NOTICE.md` and README. Complaint narratives are unverified consumer allegations; company responses are company-reported outcomes. Raw data is not redistributed.
- **Models:** `sentence-transformers/all-MiniLM-L6-v2` (Apache-2.0; revision `1110a243fdf4706b3f48f1d95db1a4f5529b4d41`; safetensors SHA-256 `53aa51172d142c89d9012cce15ae4d6cc0ca6895895114379cacb4fab128d9db`; embedding matrix SHA-256 `ede7aea66117aa439b22633da312201e066c7f7f33b9fcd6f4b55009b145658f`), `Qwen/Qwen2.5-1.5B-Instruct` GGUF Q4_K_M (Apache-2.0; base `989aa7980e4cf806f80c7fef2b1adb7bc71aa306`, GGUF `91cad51170dc346986eccefdc2dd33a9da36ead9`; SHA-256 `6a1a2eb6d15622bf3c96857206351ba97e1af16c30d7a74ee38970e434e9407e`), DistilBERT not downloaded/run. Model binaries are not redistributed in the repo.
- **Quickstart:** static demo via GitHub Pages or `cd web && npm ci && npm run build && npm run preview`; local CPU Docker stack via `docker compose up -d --build` (API `localhost:8000`, UI `localhost:8080`; this Windows host shadows 127.0.0.1:8080, so use IPv6 `[::1]:8080`). Full quickstart and residual-risk notes are in README.
- **Release notes:** cover provenance/license/no endorsement, model revisions/checksums, honest gates G1–G9, `/extract` experimental/unreliable disclosure, Docker cold-start risk, no production/adverse-decision/ROI claims, local CPU Docker quickstart, and QA round 3 PASS at `cbb7d60`.

## 8. Remaining Blockers and Unverified Items

- No publication blockers remain: repo, CI, Pages demo, release, tag, README/acceptance/build-report/ship-report, and QA report integrity are verified.
- Known product/model limitations remain intentionally unaddressed and disclosed: **G4 FAIL**, **G6 FAIL**, **G8 PARTIAL**, `/extract` 3/3 live 503 `extract_timeout` in QA, cold-start health-hash delay, `/score` host latency variance, and the QA-not-rerun items listed in §2. These are honest residual risks, not hidden failures; no thresholds, tests, or gates were weakened.
- SHIP local smoke intentionally skipped live `/extract`; QA3 live `/extract` evidence and the committed build smoke remain authoritative until the CPU extraction path meets the frozen 30 s p95 bound.

## Ownership migration (2027-01-01)

Repository ownership was transferred from `apipidata/complaintops-lab` to `Rxseboy/complaintops-lab` on 2027-01-01; the old repository URL redirects to `https://github.com/Rxseboy/complaintops-lab`, the legacy Pages URL is retired, and the new Pages URL is `https://rxseboy.github.io/complaintops-lab/`. Tag/release `v1.0.0` was preserved at `94c950da52973b43e173e557090480d17abf52c6` with its original publication timestamp; `docs/qa-report.md`, site outputs, metrics, raw-data policy, and frozen thresholds were not changed by the migration.
