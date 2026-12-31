# NOTICE — Attribution, Terms, and License Ledger

ComplaintOps Lab is an independent project. It is **not affiliated with, endorsed by, or approved by** the U.S. Consumer Financial Protection Bureau (CFPB) or any company named in the public complaint data. Project code is licensed under the MIT License (see `LICENSE`). The machine-readable license inventory is in `licenses/ledger.json`; canonical license texts are in `licenses/`.

## 1. Data Attribution and Terms

### CFPB Consumer Complaint Database + FOIA Narrative Archive

- **Source:** U.S. Consumer Financial Protection Bureau (CFPB), Consumer Complaint Database (<https://www.consumerfinance.gov/data-research/consumer-complaints/>) and FOIA Consumer Complaint Database Narratives Archive (<https://www.consumerfinance.gov/foia-requests/foia-electronic-reading-room/cfpb-consumer-complaint-database-narratives-archive/>).
- **Public-data statement:** CFPB states: "All complaint data we publish is freely available for anyone to use, analyze, and build on." See also the CFPB complaint data-use page: <https://www.consumerfinance.gov/complaint/data-use/>.
- **Privacy statement (CFPB data-use page):** CFPB states it does not publish personal information such as names, contact information, account numbers, SSNs, or supporting documents; ZIP codes may be ZIP5, ZIP3, or blank. Complaint narratives are consumer-provided, **unverified allegations**; company responses are **company-reported** outcomes.
- **License caveat:** There is **no standard SPDX license identifier** stamped on the complaint database or FOIA narrative exports. This project therefore does not label the data as MIT/Apache/CC; it attributes CFPB, links the data-use page, states that no CFPB endorsement is implied, and does not redistribute the full raw dataset.
- **Pinned primary snapshot (verified 2026-12-31 from the cached archive and manifests):**
  - File: `CCDB_Export_14_November_2025_through_December_2025.zip`
  - URL: `https://files.consumerfinance.gov/f/documents/CCDB_Export_14_November_2025_through_December_2025.zip`
  - Compressed size: **63,867,562 bytes**
  - SHA-256: **`44fd05c01c9e90ae1abd6e0659898ec7362e7a6a53740e6b18a8d0a0ff3749e7`**
  - Uncompressed size: **462,623,262 bytes**; **1,009,132 rows**; **16 fields**; received-date range **2025-11-01..2025-12-31**
- **Archive-thinning caveat:** CFPB Release 24 (September 2026) removed complaint narratives and visualizations from the live database (<https://cfpb.github.io/api/ccdb/release-notes.html>); the FOIA archive covers complaints received 2011-12-01 through 2026-08-14; the August 2026 export has 667,140 rows but only 1 non-empty narrative. This project uses only the pinned historical snapshot and makes no live-narrative coverage claim.
- **Redistribution:** Raw full data is not committed to this repository. Only fetch scripts, manifests/checksums, aggregate audit counts, a small redacted fixture (200–500 rows), and redacted/truncated demo excerpts (≤700 chars) are included, with CFPB attribution and a no-endorsement statement. Users fetching the raw data are responsible for complying with CFPB terms and applicable law; do not attempt re-identification.

## 2. Model Notices and Pinned Artifacts

Model license metadata was verified via the Hugging Face model API in research round 005 (2026-12-30); revisions, files, sizes, and SHA-256 checksums below were recorded from the downloaded snapshots/manifests during build (2026-12-31). **Model weights are not redistributed in this Git repository**; they are fetched/pinned by the fetch scripts into the ignored local cache/artifact directories. The Docker Compose stack stages the verified local artifacts read-only into the API container (see `docs/build-report.md`); no model is downloaded at runtime.

| Model ID | License | Pinned revision / checksum | Actual use in ComplaintOps Lab | Model card |
|---|---|---|---|---|
| `sentence-transformers/all-MiniLM-L6-v2` | Apache-2.0 | revision `1110a243fdf4706b3f48f1d95db1a4f5529b4d41`; safetensors SHA-256 `53aa51172d142c89d9012cce15ae4d6cc0ca6895895114379cacb4fab128d9db`; embedding matrix `embedding_minilm_embeddings.npy` (75,193 × 384, 115,496,576 bytes) SHA-256 `ede7aea66117aa439b22633da312201e066c7f7f33b9fcd6f4b55009b145658f` | Frozen narrative embeddings; near-duplicate/template clustering; `/similar`; MiniLM+logistic fallback head (G4a, G5) | <https://huggingface.co/sentence-transformers/all-MiniLM-L6-v2> |
| `Qwen/Qwen2.5-1.5B-Instruct` | Apache-2.0 | base revision `989aa7980e4cf806f80c7fef2b1adb7bc71aa306`; GGUF repo `Qwen/Qwen2.5-1.5B-Instruct-GGUF` revision `91cad51170dc346986eccefdc2dd33a9da36ead9`; `qwen2.5-1.5b-instruct-q4_k_m.gguf` (Q4_K_M, 1,117,320,736 bytes) SHA-256 `6a1a2eb6d15622bf3c96857206351ba97e1af16c30d7a74ee38970e434e9407e` | Local CPU schema-constrained evidence extraction with exact-span verification (G6); bounded demo/API use | <https://huggingface.co/Qwen/Qwen2.5-1.5B-Instruct> |
| `distilbert/distilbert-base-uncased` | Apache-2.0 | revision `12040accade4e8a0f71eabdb258fecc2e7e948be` (metadata only) | **Not downloaded and not run** (CPU timebox). Registered fallback MiniLM embeddings + logistic head used for narrative risk. | <https://huggingface.co/distilbert/distilbert-base-uncased> |
| `BAAI/bge-small-en-v1.5` (optional) | MIT | not downloaded | Not used; optional second-embedding stability check omitted | <https://huggingface.co/BAAI/bge-small-en-v1.5> |
| `google/flan-t5-base` (optional fallback) | Apache-2.0 | not downloaded | Not used; Qwen GGUF extraction ran instead | <https://huggingface.co/google/flan-t5-base> |

**Model license obligations:** Apache-2.0 requires preserving copyright/license notices and providing a copy of the license when redistributing the model or derivatives; MIT requires preserving copyright/permission notice. `licenses/Apache-2.0.txt`, `licenses/MIT.txt`, `licenses/BSD-3-Clause.txt`, `licenses/BSD-2-Clause.txt`, and `licenses/ledger.json` record the required notices. Model weights are not committed; the local Docker stack mounts the staged verified artifacts into the API container and includes `NOTICE.md` and `licenses/` in the image.

## 3. Dependency License Ledger (Final — Verified 2026-12-31)

Versions were verified from the host virtual environment, `pyproject.toml`, `uv.lock`, and `web/package-lock.json`; full entries are in `licenses/ledger.json`. No package or model was introduced without license verification.

| Dependency | Verified version | License | Role |
|---|---|---|---|
| Python | 3.11.15 (host); 3.11-slim (image) | PSF-2.0 | Runtime |
| uv | 0.12.12 | Apache-2.0 / MIT | Python package manager (build only) |
| pandas | 2.3.3 | BSD-3-Clause | Data processing |
| NumPy | 2.4.6 | BSD-3-Clause (composite) | Numerics |
| SciPy | 1.17.1 | BSD-3-Clause (composite) | Numerics/bootstrap |
| scikit-learn | 1.9.1 | BSD-3-Clause | TF-IDF, logistic, HistGradientBoosting, metrics |
| LightGBM | 4.7.0 | MIT | GBDT (primary structured model) |
| PyTorch | 2.16.0 CPU wheel | Apache-2.0 (composite third-party notices in wheel) | MiniLM runtime (image installs CPU wheel) |
| Transformers | 4.57.6 | Apache-2.0 | Tokenizer/model runtime |
| sentence-transformers | 4.1.0 | Apache-2.0 | MiniLM embeddings |
| huggingface-hub / safetensors / tokenizers | 0.36.2 / 0.8.0 / 0.22.2 | Apache-2.0 | Model loading/cache |
| PyArrow | 21.0.0 | Apache-2.0 | Parquet/artifact IO |
| llama-cpp-python | 0.3.2 | MIT | Local quantized Qwen runtime |
| FastAPI | 0.170.6 | MIT | API framework |
| Starlette / Uvicorn | 1.11.2 / 0.58.0 | BSD-3-Clause | ASGI stack |
| Pydantic | 2.14.4 | MIT | Schemas/validation |
| HTTPX | 0.29.0 | BSD-3-Clause | API tests/healthcheck |
| pytest / ruff / mypy | 8.4.2 / 0.17.8 / 1.20.2 | MIT | Dev/test tooling |
| Node.js / npm | 26.9.0 / 12.2.1 | MIT-style Node license | Frontend build (image uses `node:26-bookworm-slim`) |
| React / React DOM | 19.3.1 | MIT | Static workbench |
| Vite / TypeScript | 8.4.6 / 5.9.3 | MIT / Apache-2.0 | Static build |
| ESLint / typescript-eslint | 10.17.0 / 8.79.0 | MIT | Frontend lint |
| `@eslint/js` / `@types/node` / `@types/react` / `@types/react-dom` | 10.0.1 / 24.19.5 / 19.3.4 / 19.3.0 | MIT | Frontend lint/type dev dependencies (ledger updated 2026-12-31) |
| Playwright (`@playwright/test`) | 1.66.1 | Apache-2.0 | Browser smoke tests (dev) |
| Nginx (`nginx:1.29-alpine`) | 1.29-alpine | BSD-2-Clause | Static web server |

The host environment also contains transitive packages (SciPy/NumPy/SciPy/OpenBLAS notices, Torch third-party notices, and the remaining locked transitive dependencies). Their upstream license files remain in `.venv/Lib/site-packages/*.dist-info/licenses/` and in the container's `/opt/venv`; the ledger lists the direct and load-bearing packages and records composite-license caveats.

## 4. Source Provenance and Verification Caveat

- All verified facts in this repository's specification docs (snapshot size/hash/counts, model license metadata, CFPB release/archive facts) were checked on **2026-12-30** in the project-factory research round 005 (`round-005.md`) and re-verified against the cached archive and saved manifests on **2026-12-31**. URLs and external pages can change; the committed manifests and checksums are the reproducibility anchor, and fetch scripts fail closed on mismatch.
- Measured metrics, gate statuses G1–G9, timings, and checksums are recorded from saved artifacts in `artifacts/gates.json`, `artifacts/metrics/*.json`, and `docs/build-report.md`. Failures and negative results (G4, G6, and G8 latency/shortfalls as measured) are reported as measured. No fabricated results are included.
- Screened-out datasets from the research (e.g., NHTSA complaint flat file, PatentsView/USPTO, DocLayNet, MAVE, DocILE, Criteo Attribution, Amazon Last Mile, Fashionpedia, Earnings-22, UCI Online Retail II, Amazon-M2/KDD Cup 2023, BIRD, Inside Airbnb, ABO) are **not** included in this project.

## 5. Attribution Text (Use in Demo, Reports, and Derived Artifacts)

> Data source: U.S. Consumer Financial Protection Bureau, Consumer Complaint Database and FOIA Consumer Complaint Database Narratives Archive (public data; CFPB data-use page). Snapshot: Nov–Dec 2025 FOIA export, 63,867,562 bytes, SHA-256 `44fd05c01c9e90ae1abd6e0659898ec7362e7a6a53740e6b18a8d0a0ff3749e7`. Complaint narratives are unverified consumer allegations; company responses are company-reported outcomes. This independent project does not imply CFPB endorsement. Models: `sentence-transformers/all-MiniLM-L6-v2` (Apache-2.0, revision `1110a243fdf4706b3f48f1d95db1a4f5529b4d41`), `Qwen/Qwen2.5-1.5B-Instruct` via GGUF Q4_K_M (Apache-2.0, base revision `989aa7980e4cf806f80c7fef2b1adb7bc71aa306`, GGUF revision `91cad51170dc346986eccefdc2dd33a9da36ead9`). DistilBERT fine-tune was not run; MiniLM+logistic fallback used. Project code: MIT.
