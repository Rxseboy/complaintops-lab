# NOTICE — Attribution, Terms, and License Ledger

ComplaintOps Lab is an independent project. It is **not affiliated with, endorsed by, or approved by** the U.S. Consumer Financial Protection Bureau (CFPB) or any company named in the public complaint data. Project code is licensed under the MIT License (see `LICENSE`).

## 1. Data Attribution and Terms

### CFPB Consumer Complaint Database + FOIA Narrative Archive

- **Source:** U.S. Consumer Financial Protection Bureau (CFPB), Consumer Complaint Database (<https://www.consumerfinance.gov/data-research/consumer-complaints/>) and FOIA Consumer Complaint Database Narratives Archive (<https://www.consumerfinance.gov/foia-requests/foia-electronic-reading-room/cfpb-consumer-complaint-database-narratives-archive/>).
- **Public-data statement:** CFPB states: "All complaint data we publish is freely available for anyone to use, analyze, and build on." See also the CFPB complaint data-use page: <https://www.consumerfinance.gov/complaint/data-use/>.
- **Privacy statement (CFPB data-use page):** CFPB states it does not publish personal information such as names, contact information, account numbers, SSNs, or supporting documents; ZIP codes may be ZIP5, ZIP3, or blank. Complaint narratives are consumer-provided, **unverified allegations**; company responses are **company-reported** outcomes.
- **License caveat:** There is **no standard SPDX license identifier** stamped on the complaint database or FOIA narrative exports. This project therefore does not label the data as MIT/Apache/CC; it attributes CFPB, links the data-use page, states that no CFPB endorsement is implied, and does not redistribute the full raw dataset.
- **Pinned primary snapshot (verified 2026-12-30):**
  - File: `CCDB_Export_14_November_2025_through_December_2025.zip`
  - URL: `https://files.consumerfinance.gov/f/documents/CCDB_Export_14_November_2025_through_December_2025.zip`
  - Compressed size: **63,867,562 bytes**
  - SHA-256: **`44fd05c01c9e90ae1abd6e0659898ec7362e7a6a53740e6b18a8d0a0ff3749e7`**
  - Uncompressed size: **462,623,262 bytes**; **1,009,132 rows**; **16 fields**; received-date range **2025-11-01..2025-12-31**
- **Archive-thinning caveat:** CFPB Release 24 (September 2026) removed complaint narratives and visualizations from the live database (<https://cfpb.github.io/api/ccdb/release-notes.html>); the FOIA archive covers complaints received 2011-12-01 through 2026-08-14; the August 2026 export has 667,140 rows but only 1 non-empty narrative. This project uses only the pinned historical snapshot and makes no live-narrative coverage claim.
- **Redistribution:** Raw full data is not committed to this repository. Only fetch scripts, manifests/checksums, aggregate audit counts, a small redacted fixture (200–500 rows), and redacted/truncated demo excerpts (≤700 chars) are included, with CFPB attribution and a no-endorsement statement. Users fetching the raw data are responsible for complying with CFPB terms and applicable law; do not attempt re-identification.

## 2. Model Notices

License metadata verified via the Hugging Face model API on **2026-12-30** (all ungated at verification). **Pin exact revisions/commit hashes and artifact SHA-256 checksums in `data/manifests/models.json` at build**; record quantization details for Qwen and any optional model used. Model weights are not redistributed in this repository; they are fetched/pinned at build or baked into the Docker image.

| Model ID | License | Verified metadata (2026-12-30) | Planned use in ComplaintOps Lab | Model card |
|---|---|---|---|---|
| `sentence-transformers/all-MiniLM-L6-v2` | Apache-2.0 | ungated; last modified 2026-06-01 | Frozen sentence embeddings; near-duplicate/template clustering; `/similar`; embedding features (G4a, G5) | <https://huggingface.co/sentence-transformers/all-MiniLM-L6-v2> |
| `distilbert/distilbert-base-uncased` | Apache-2.0 | ungated; last modified 2024-05-06 | Fine-tuned narrative risk model (G4a); CPU timeboxed; MiniLM + head fallback if budget exceeded | <https://huggingface.co/distilbert/distilbert-base-uncased> |
| `Qwen/Qwen2.5-1.5B-Instruct` | Apache-2.0 | ungated; last modified 2024-09-25 | Local quantized schema-constrained evidence extraction with exact spans (G6); gold set/demo/API bounded | <https://huggingface.co/Qwen/Qwen2.5-1.5B-Instruct> |
| `BAAI/bge-small-en-v1.5` (optional) | MIT | ungated | Optional second embedding stability check only; not required for core build | <https://huggingface.co/BAAI/bge-small-en-v1.5> |
| `google/flan-t5-base` (optional fallback) | Apache-2.0 | ungated | Not required; only a fallback if Qwen extraction is infeasible; record quality if used | <https://huggingface.co/google/flan-t5-base> |

**Model license obligations:** Apache-2.0 requires preserving copyright/license notices and providing a copy of the license when redistributing the model or derivatives; MIT requires preserving copyright/permission notice. This NOTICE, the model manifest, and license files copied at build satisfy the record-keeping requirement; if model weights are baked into a distributed image, include the upstream license files in the image and repository (`docker/licenses/` or equivalent at build). No model with an unverified or non-permissive license may be added.

## 3. Dependency License Ledger (Planned — Finalize With Lockfiles at Build)

Expected core dependencies and licenses (audit against `uv.lock` and `web/package-lock.json` at build; update this ledger for every added package):

| Dependency | Expected license | Role |
|---|---|---|
| Python 3.11 | PSF License | Runtime |
| uv | Apache-2.0 / MIT (verify) | Python package manager |
| pandas | BSD-3-Clause | Data processing |
| NumPy | BSD-3-Clause | Numerics |
| scikit-learn | BSD-3-Clause | TF-IDF, logistic, HistGradientBoosting, metrics |
| LightGBM | MIT | GBDT option |
| PyTorch | BSD-3-Clause | DistilBERT / transformers runtime |
| Transformers | Apache-2.0 | Tokenizer/model runtime |
| sentence-transformers | Apache-2.0 | MiniLM embeddings |
| llama-cpp-python (if GGUF path) | MIT | Local quantized Qwen runtime |
| FastAPI | MIT | API framework |
| Uvicorn | BSD-3-Clause | ASGI server |
| Pydantic | MIT | Schemas/validation |
| pytest, ruff, mypy (dev) | MIT / MIT / MIT (verify) | Tests/lint/typecheck |
| Node.js 22 LTS | MIT-style (Node license) | Frontend build |
| Vite / React / TypeScript | MIT / MIT / Apache-2.0 | Static workbench |
| Nginx (`nginx:alpine`) | BSD-2-Clause | Static web server |
| Playwright (dev) | Apache-2.0 | Browser smoke tests |

No package or model may be introduced without adding it to this ledger after license verification.

## 4. Source Provenance and Verification Caveat

- All verified facts in this repository's specification docs (snapshot size/hash/counts, model license metadata, CFPB release/archive facts) were checked on **2026-12-30** in the project-factory research round 005 (`round-005.md`). URLs and external pages can change; the committed manifests and checksums are the reproducibility anchor, and fetch scripts fail closed on mismatch.
- Planned metrics, gates G1–G9, timings, and estimates are hypotheses and are labeled OPEN/pending until measured from saved artifacts. No fabricated results are included.
- Screened-out datasets from the research (e.g., NHTSA complaint flat file, PatentsView/USPTO, DocLayNet, MAVE, DocILE, Criteo Attribution, Amazon Last Mile, Fashionpedia, Earnings-22, UCI Online Retail II, Amazon-M2/KDD Cup 2023, BIRD, Inside Airbnb, ABO) are **not** included in this project.

## 5. Attribution Text (Use in Demo, Reports, and Derived Artifacts)

> Data source: U.S. Consumer Financial Protection Bureau, Consumer Complaint Database and FOIA Consumer Complaint Database Narratives Archive (public data; CFPB data-use page). Snapshot: Nov–Dec 2025 FOIA export, 63,867,562 bytes, SHA-256 `44fd05c01c9e90ae1abd6e0659898ec7362e7a6a53740e6b18a8d0a0ff3749e7`. Complaint narratives are unverified consumer allegations; company responses are company-reported outcomes. This independent project does not imply CFPB endorsement. Models: `sentence-transformers/all-MiniLM-L6-v2` (Apache-2.0), `distilbert/distilbert-base-uncased` (Apache-2.0), `Qwen/Qwen2.5-1.5B-Instruct` (Apache-2.0); optional `BAAI/bge-small-en-v1.5` (MIT). Project code: MIT.
