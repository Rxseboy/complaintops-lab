# ComplaintOps Lab — Data Card

| Field | Value |
|---|---|
| Status | Specification phase; all counts below are **verified** from the round-005 download on 2026-12-30 unless marked planned |
| Version | 1.0 |
| Dataset | CFPB Consumer Complaint Database + FOIA Consumer Complaint Database Narratives Archive |
| Primary snapshot | `CCDB_Export_14_November_2025_through_December_2025.zip` |
| Collection/verification date | 2026-12-30 |
| Intended use | Offline historical benchmark, complaint-operations triage research, duplicate/template analysis, grounded evidence extraction |
| License (data) | Public U.S. government data; CFPB public-data statement + data-use terms; **no standard SPDX license** |
| License (project code) | MIT (see `../LICENSE`) |

## 1. Source Inventory

| Ref | Source | URL | Verified facts | Role |
|---|---|---|---|---|
| S1 | CFPB Consumer Complaint Database page | https://www.consumerfinance.gov/data-research/consumer-complaints/ | Live; states "All complaint data we publish is freely available for anyone to use, analyze, and build on"; daily updates; complaints published after company response or 15 days. | Public-data statement |
| S2 | CFPB "How we share complaint data" | https://www.consumerfinance.gov/complaint/data-use/ | Page last modified 2026-09-14; 15 live fields; no personal information published (names, contact info, account numbers, SSNs, supporting documents); ZIP may be ZIP5, ZIP3, or blank. | Terms, field definitions, privacy |
| S3 | CFPB live bulk CSV ZIP | https://files.consumerfinance.gov/ccdb/complaints.csv.zip | HEAD 200; `Content-Length: 383223738`; `Last-Modified: Wed, 30 Dec 2026 10:16:52 GMT`; 15 fields; **no narrative**. | Optional structured-only track |
| S4 | CFPB API field reference | https://cfpb.github.io/api/ccdb/fields.html | Lists 15 live fields; no narrative. | Schema contract |
| S5 | CFPB API release notes | https://cfpb.github.io/api/ccdb/release-notes.html | Release 24 (Sep 2026): narratives and visualizations removed; Release 23 (Jul 2026): filtered CSV exports capped at 100,000, JSON retired; Release 22 (Jun 2026): removed Consumer disputed and Consumer consent provided. | Data-vintage constraints |
| S6 | CFPB FOIA narrative archive page | https://www.consumerfinance.gov/foia-requests/foia-electronic-reading-room/cfpb-consumer-complaint-database-narratives-archive/ | Modified 2026-09-14; archive covers complaints received 2011-12-01 through 2026-08-14; ZIP downloads. | Historical narrative source |
| S7 | **Pinned Nov–Dec 2025 export** | https://files.consumerfinance.gov/f/documents/CCDB_Export_14_November_2025_through_December_2025.zip | HEAD 200; `Last-Modified: Mon, 28 Dec 2026 17:18:33 GMT`; downloaded and inspected 2026-12-30; **63,867,562 bytes**; SHA-256 `44fd05c01c9e90ae1abd6e0659898ec7362e7a6a53740e6b18a8d0a0ff3749e7`; uncompressed **462,623,262 bytes**; **1,009,132 rows**; **16 fields**. | **Primary evaluation snapshot** |
| S8 | Aug 2026 FOIA export | https://files.consumerfinance.gov/f/documents/CCDB_Export_21_August_2026.zip | HEAD 200; downloaded and inspected 2026-12-30; 10,501,839 bytes; SHA-256 `c64b8147b499d6236d7d591bfdbe8db45af80694a1afb6bd6a739f2789b8b2b1`; uncompressed 177,212,547 bytes; **667,140 rows**; **1 non-empty narrative**. | Archive-thinning evidence only; not primary |
| S9 | Jan–Feb 2026 FOIA export | https://files.consumerfinance.gov/f/documents/CCDB_Export_15_January_2026_through_February_2026.zip | HEAD 200; 36,832,036 bytes. | Documented fallback only after re-audit + relabel |
| S10 | CFPB 2025 Consumer Response Annual Report | https://files.consumerfinance.gov/f/documents/cfpb_2025-cr-annual-report_2026-03.pdf | PDF 6,508,962 bytes, March 2026; 6,635,400 complaints in 2025; 5,984,100 (90%) sent; 4,000+ companies; 5,806,800 (88%) credit/consumer reporting; 99.6% timely; 2024 = 3,187,900; LLM/AI intake discussion. | Context/scale only, not training data |

## 2. Pinned Snapshot Identity

| Property | Value |
|---|---|
| File | `CCDB_Export_14_November_2025_through_December_2025.zip` |
| URL | `https://files.consumerfinance.gov/f/documents/CCDB_Export_14_November_2025_through_December_2025.zip` |
| HTTP status | 200 (HEAD verified 2026-12-30) |
| `Last-Modified` | Mon, 28 Dec 2026 17:18:33 GMT |
| Compressed bytes | **63,867,562** |
| SHA-256 | **`44fd05c01c9e90ae1abd6e0659898ec7362e7a6a53740e6b18a8d0a0ff3749e7`** |
| Uncompressed bytes | **462,623,262** |
| Rows | **1,009,132** |
| Fields | **16** (15 live fields + `Consumer complaint narrative`) |
| Received-date range | **2025-11-01 through 2025-12-31** |
| Fetch policy | Allowlisted URL only; byte size and SHA-256 must both match; fail closed otherwise |
| Storage | Cached outside repo via `COMPLAINTOPS_DATA_DIR`; never committed |

### 2.1 Data-use terms and attribution

- CFPB states: "All complaint data we publish is freely available for anyone to use, analyze, and build on" `[S1]`. The data-use page explains that no personal information (names, contact information, account numbers, SSNs, supporting documents) is published, and describes ZIP5/ZIP3/blank handling `[S2]`.
- FOIA narrative exports are public records from the CFPB FOIA electronic reading room `[S6]`.
- **No standard SPDX license** is stamped on the data. Therefore: cite CFPB, link the data-use page, attribute the Consumer Financial Protection Bureau, state that no CFPB endorsement is implied, and document the exact snapshot vintage/URL/hash. Do not describe the data as "MIT" or "Apache-2.0".
- Complaint narratives are **unverified consumer allegations**, not findings of fact. Company responses are **company-reported outcomes**, not merit determinations.

## 3. Schema

The live 15-field schema `[S2][S4]` is:

`Date received, Product, Sub-product, Issue, Sub-issue, Company public response, Company, State, ZIP code, Tags, Submitted via, Date sent to company, Company response to consumer, Timely response?, Complaint ID`

The FOIA narrative export adds a 16th field immediately after `Sub-issue` `[S7]`:

`Date received, Product, Sub-product, Issue, Sub-issue, Consumer complaint narrative, Company public response, Company, State, ZIP code, Tags, Submitted via, Date sent to company, Company response to consumer, Timely response?, Complaint ID`

| # | Field | Type / values | Feature status | Description / notes |
|---:|---|---|---|---|
| 1 | `Date received` | date (YYYY-MM-DD) | **Intake feature** (calendar features only) | Date CFPB received complaint; used for split assignment as well. |
| 2 | `Product` | categorical (11 values in snapshot) | **Intake feature** | Top-level financial product. |
| 3 | `Sub-product` | categorical, may be blank | **Intake feature** + missing indicator | More specific product. |
| 4 | `Issue` | categorical | **Intake feature** | Issue category. |
| 5 | `Sub-issue` | categorical, may be blank | **Intake feature** + missing indicator | More specific issue. |
| 6 | `Consumer complaint narrative` | text, may be empty; 134,641 non-empty | **Intake content**; label text; redacted/truncated in demo | Consumer-provided, unverified allegation. `XXXX` redaction markers appear in 57.1%. |
| 7 | `Company public response` | categorical/text, may be blank | **EXCLUDED** (post-outcome / company statement) | Not available at intake; excluded from all features. |
| 8 | `Company` | categorical (2,345 values) | **Intake feature only in company-aware mode**; excluded in company-agnostic mode | Company identity is known at intake in a single-firm deployment; not used for public ranking. |
| 9 | `State` | categorical (61 values incl. blanks/territories) | **Intake feature** | Consumer state/territory code. |
| 10 | `ZIP code` | ZIP5/ZIP3/blank (sensitive) | **Intake feature in sensitivity ablation only** | Treat as categorical; aggregated/masked; never shown raw in demo. |
| 11 | `Tags` | categorical (e.g., Servicemember, Older American, blank) | **Intake feature** | Optional tags; fairness slices. |
| 12 | `Submitted via` | categorical (Web, Referral, Phone, Postal mail) | **Intake feature** | Channel; all narratives in snapshot are Web. |
| 13 | `Date sent to company` | date | **EXCLUDED** (post-intake / operational timing) | Excluded from features. |
| 14 | `Company response to consumer` | categorical: Closed with explanation / Closed with non-monetary relief / Closed with monetary relief / Untimely response / In progress | **EXCLUDED from features; label source** | Company-reported outcome. Defines primary target; untimely/in-progress excluded from primary binary. |
| 15 | `Timely response?` | Yes/No | **EXCLUDED** (post-outcome) | Excluded from features; reported separately as quality/rare event. |
| 16 | `Complaint ID` | numeric identifier | **EXCLUDED from features**; used only as singleton grouping key for empty narratives and for split bookkeeping | No ID features or ID-derived encodings; omitted or hashed in demo. |

**Excluded post-outcome fields (hard rule):** `Company response to consumer`, `Timely response?`, `Date sent to company`, `Company public response`, `Complaint ID`. Any engineered feature derived from these is prohibited.

### 3.1 Target definition (pre-registered)

- **Primary binary target `relief`:** `1` when `Company response to consumer` is `Closed with monetary relief` **or** `Closed with non-monetary relief`; `0` when `Closed with explanation`. `Untimely response` (2,581 rows) and `In progress` (1 row) are excluded from the primary binary and reported separately as an auxiliary rare-event/quality category.
- **All-complaint binary cohort:** **1,006,550** rows — relief **366,985 (36.46%)**, explanation **639,565 (63.54%)**.
- **Narrative binary cohort:** **133,948** rows after excluding 693 untimely — relief **45,102 (33.67%)**, explanation **88,846 (66.33%)**.
- **Secondary targets (pre-registered, not headline):** three-class closed response (`relief` / `explanation` / `untimely`); monetary relief only (5,013 rows; rare-event diagnostic).
- **Meaning:** a proxy outcome label for historical response category, **not** complaint validity, legal merit, wrongdoing, or future company behavior.

## 4. Verified Snapshot Profile (2026-12-30)

### 4.1 Core counts

| Check | Verified value |
|---|---:|
| Rows | 1,009,132 |
| Date range | 2025-11-01 to 2025-12-31 |
| Columns | 16 (including narrative) |
| Rows in Nov 2025 | 496,658 |
| Rows in Dec 2025 | 512,474 |
| Narrative rows (non-empty) | 134,641 (13.34% of all rows) |
| Nov narrative rows | 78,131 (15.73% of Nov rows) |
| Dec narrative rows | 56,510 (11.03% of Dec rows) |
| Distinct non-empty exact narratives | 76,524 |
| Exact duplicate excess | 58,117 occurrences (43.2% of narrative rows) |
| Narrative strings appearing ≥2 times | 10,078 |
| Largest exact narrative repeat | 3,452 occurrences (credit-repair-style FCRA template) |
| Distinct narratives after whitespace/case normalization | 75,193 |
| Normalized duplicate excess | 59,448 occurrences (44.2%) |
| Narratives containing `XXXX` | 76,878 (57.1% of narrative rows) |
| Narrative length | min 34; median 773; mean 1,117; max 31,435 chars |
| Products represented | 11 |
| Companies represented | 2,345 |
| State/territory codes | 61 distinct values including blanks/territories |
| Submitted via | Web 1,003,570; Referral 2,302; Phone 2,199; Postal mail 1,061 |
| Timely response? | Yes 1,004,652; No 4,480 (0.44%) |
| Tags | 21,795 tagged: Servicemember 15,430; Older American 5,098; both 1,267 (as reported; exact tag-entry vs distinct-row reconciliation is a W1 audit item) |
| Company response mix | Closed with explanation 639,565 (63.4%); Closed with non-monetary relief 361,972 (35.9%); Closed with monetary relief 5,013 (0.5%); Untimely response 2,581 (0.26%); In progress 1 |
| Binary relief rate (all labeled rows) | 36.46% (366,985 / 1,006,550) |

### 4.2 Concentration and selection-bias profile

| Slice | Verified values |
|---|---|
| Top products | Credit reporting or other personal consumer reports: 903,508 (89.5%); Debt collection: 54,989 (5.4%); Credit card: 14,720 (1.5%); Checking or savings: 13,769 (1.4%); Money transfer/virtual currency/money service: 5,752 (0.6%). Top five = 98.4% of rows; remaining six categories = 16,394 rows. |
| Narrative coverage by product | Credit reporting: 96,308 / 903,508 = **10.66%**; Debt collection: 13,499 / 54,989 = **24.55%**; Credit card: 6,836 / 14,720 = **46.44%**; Checking/savings: 6,829 / 13,769 = **49.60%**; Money transfer: 3,171 / 5,752 = **55.13%**; Prepaid card: 630 / 1,125 = **56.00%**; Debt or credit management: 385 / 681 = **56.53%** (highest product). |
| Top companies | Equifax 317,059 (31.4%); TransUnion 300,571 (29.8%); Experian 254,279 (25.2%); Capital One 5,204 (0.5%); Resurgent 4,652; CBC Companies 4,635; JPMorgan Chase 4,470; LexisNexis 4,240; Citibank 3,948; Bank of America 3,807. **Top three = 871,909 (86.4%)**. |
| Top states | TX 156,674; FL 144,463; CA 96,358; GA 76,470; NY 50,844; IL 43,362; NC 35,898; PA 32,133. |
| Narrative subset response mix | Explanation 88,846 (66.0%); non-monetary relief 42,563 (31.6%); monetary relief 2,539 (1.9%); untimely 693 (0.5%). Relief subtotal 45,102 (33.5%); binary labeled subtotal (excl. untimely) = 133,948. |
| Channel selection | All 134,641 narratives in this snapshot were submitted via **Web**, while the full slice includes Referral, Phone, and Postal mail. |

**Interpretation constraints**

- Narrative availability is **non-random** (10.66% for credit reporting to **56.53%** for debt or credit management; money transfer is 55.13% and prepaid card is 56.00%; monthly 15.73% → 11.03%). Narrative models are evaluated on the narrative cohort; structured models on the broader binary-labeled cohort. Do not generalize narrative findings to complaints without narratives.
- The slice is dominated by credit reporting (89.5%) and three credit bureaus (86.4%). Aggregate metrics can be driven by these slices; report credit-reporting vs non-credit-reporting results, per-product/company slices, n and CIs, and never turn company error rates into public rankings.
- Exact duplicate excess (58,117; 43.2%) is a data property and modeling signal, not evidence a specific complaint is illegitimate. Duplicate/template flags require human review and must never auto-reject.

### 4.3 Frozen-vintage and archive-thinning facts

- CFPB **Release 24 (Sep 2026)** removed complaint narratives and visualizations from the live database `[S5]`; **Release 23 (Jul 2026)** capped filtered CSV exports at 100,000 rows and retired JSON; **Release 22 (Jun 2026)** removed "Consumer disputed" and "Consumer consent provided" `[S5]`.
- The FOIA narrative archive covers complaints received **2011-12-01 through 2026-08-14** `[S6]`.
- The **Aug 2026 export `[S8]`** has **667,140 rows but only 1 non-empty narrative**, proving archive-tail thinning. It is not a primary evaluation file; do not use late-2026 archive rows for narrative modeling or claim current narrative coverage.
- The live bulk CSV `[S3]` (383,223,738 bytes) has 15 fields and **no narrative**; it can power a separately labeled structured-only track if counts are regenerated and pinned.
- Fallback `[S9]` (Jan–Feb 2026, 36,832,036 bytes) is usable only after re-audit and explicit relabeling; never silently substitute another dataset.
- All analysis is **historical benchmark analysis** of frozen snapshots; there is no live monitoring.

## 5. PII, Redaction, and Privacy Policy

- CFPB states it does not publish direct personal information `[S2]`, but narratives are consumer-provided text that can contain names, account fragments, phone numbers, addresses, or other identifiers; 57.1% carry `XXXX` redaction markers. Redaction is imperfect and must be treated as residual risk.
- **PII/redaction audit (W1):** regex/category scan over narratives for email addresses, URLs, phone numbers, long digit strings, SSN-like patterns, account-like numbers, ZIP codes; count `XXXX` occurrences; record findings in audit artifacts (aggregate counts only, no raw excerpts in logs).
- **Redaction/scrub pass (W1):** normalize/scrub residual patterns; replace with `[REDACTED]`; QA reviews fixture and demo excerpts.
- **Fixtures:** 200–500 rows, narratives truncated/redacted, Complaint IDs omitted/replaced, no direct identifiers, CFPB attribution included. Used only for tests/smoke.
- **Demo data:** 80–120 cases; narrative excerpts ≤700 characters, redacted/truncated; no raw Complaint IDs (omit or opaque demo id); company shown as name/group only where public, no wrongdoing; explicit redaction notice and data-vintage banner.
- **API:** no raw narrative logs; logs contain only request id, length, hash, status, latency; submitted narratives are processed in memory and not persisted; CORS restricted; `/extract` bounded; no external calls.
- **Repo:** no full raw data, no raw narrative dumps, no re-identification attempts, no linking narratives to individuals.

## 6. Raw-Data, Manifest, and Fixture Policy

| Policy | Rule |
|---|---|
| Raw data in repo | **Never.** `${COMPLAINTOPS_DATA_DIR}` cache outside repo; `.gitignore` blocks `data/raw/`, `data/interim/`, `data/cache/`, `data/processed/`, archives, and large data formats. |
| Committed manifests | `data/manifests/novdec2025.json` (URL, headers, bytes, SHA-256, uncompressed bytes, row/column counts, timestamp, commit, tool versions) and `data/manifests/split_manifest.json` (split rules, raw date buckets, measured final counts, zero-overlap assertions). |
| Committed fixture | `data/fixtures/` small redacted fixture (200–500 rows, <1 MB target) with CFPB attribution; tests/smoke only; not headline metrics. |
| Fallback | `[S9]` only after re-audit, new manifest, explicit label in cards/metrics; or stop with blocker. |
| Structured-only track | Optional `[S3]` bulk CSV with its own manifest; never merged with historical narrative claims. |
| Model binaries | Never committed; pinned revisions/checksums recorded; baked at Docker build or cached externally. |
| Full-text leakage into logs | Prohibited; only lengths/hashes/status. |

## 7. Planned DS Audits (W1)

1. **Provenance audit:** recompute ZIP/uncompressed bytes and SHA-256; assert row/column counts and date range; write manifest; test failure on tampered/missing file.
2. **Schema audit:** assert exact 16 columns and order; types/date parse; missingness per field; distinct value counts for Product/State/Tags/Submitted via/response/Issues.
3. **Exact-count audit:** reproduce every §4.1/§4.2 count exactly; emit `artifacts/metrics/audit.json`; mismatch blocks modeling (G1).
4. **Selection-bias audit:** narrative coverage overall/by product/by month/by channel; distributions of products, companies, states, tags; concentration (top-k shares); compare narrative vs non-narrative cohorts.
5. **Duplicate/template audit:** exact hash and normalized hash distinct counts, excess, counts ≥2, max repeat, top templates (redacted previews, aggregate metadata only); normalized rules (`NFKC`, lowercase, whitespace collapse) documented.
6. **PII/redaction audit:** `XXXX` counts by product/month; regex scan category counts; fixture/demo scrub verification; residual-risk notes.
7. **Label audit:** response-mix counts; binary cohort counts; narrative-cohort counts; untimely/in-progress reporting; class/prevalence by slice.
8. **Split audit:** construct chronological group-disjoint split manifest; assert zero group overlap; record raw date buckets (Nov 1–15 = 244,131; Nov 16–30 = 252,527; Dec 1–31 = 512,474) and measured final group-disjoint split counts; verify no post-outcome feature fields in feature config.
9. **Fixture export audit:** deterministic 200–500-row redacted fixture with no direct identifiers; attribution header; checksum recorded.
10. **Archive-thinning evidence:** record `[S8]` facts (667,140 rows / 1 narrative) and `[S5]` release-note changes in the data-vintage section; no modeling on `[S8]`.

## 8. Known Limitations and Non-Claims

- Historical snapshot only: Nov–Dec 2025; no live or current narrative coverage; archive tail is thin.
- Narrative cohort is a biased 13.34% subset (Web-only, product-skewed); no claim of representativeness for all complaints.
- Labels are company-reported response categories, not verified complaint merit or legal outcomes.
- Duplicate/template analysis cannot determine intent or legitimacy; template use can be legitimate.
- Redaction is imperfect (`XXXX` markers; residual PII risk); no re-identification permitted.
- No company wrongdoing, ranking, liability, or legal advice.
- No production deployment or regulatory endorsement; no CFPB endorsement implied.
- No metrics in this data card; all model results are planned gates reported in build/QA artifacts.

## 9. Attribution

> Data source: U.S. Consumer Financial Protection Bureau, Consumer Complaint Database and FOIA Consumer Complaint Database Narratives Archive (public data; see CFPB data-use page). Analysis is independent and does not imply CFPB endorsement. Snapshot: Nov–Dec 2025 FOIA export, 63,867,562 bytes, SHA-256 `44fd05c01c9e90ae1abd6e0659898ec7362e7a6a53740e6b18a8d0a0ff3749e7`. Complaint narratives are unverified consumer allegations; company responses are company-reported outcomes.

See `../NOTICE.md` for full attribution and model notices.
