# ComplaintOps Lab — Responsible Use

| Field | Value |
|---|---|
| Status | Binding project policy (specification; applies to build, demo, API, docs, QA) |
| Version | 1.0 |
| Date | 2026-12-30 |

## 1. Scope and Purpose

ComplaintOps Lab is an **offline historical-benchmark workbench** built on a frozen CFPB public complaint snapshot. It exists to study complaint-operations data quality, duplicate/template noise, calibrated relief-risk triage, and evidence-grounded extraction under explicit limitations. It is a portfolio/research artifact, not a production complaint-handling system.

## 2. Prohibited Uses (Non-Negotiable)

- **No legal, merit, or liability conclusions.** Model outputs are historical associations with a company-reported response category; they do not establish that a complaint is valid, meritorious, or legally actionable.
- **No company wrongdoing claims or rankings.** Do not rank, shame, or publicly score companies; company slices are aggregate diagnostics only. Never present per-company error rates as performance judgments.
- **No automated adverse decisions.** No auto-denial, auto-rejection (including duplicate/template flags), automated responses, or decisions without qualified human review.
- **No live complaint monitoring or crawling.** Do not deploy as a live CFPB monitor, stream processor, or full-archive scraper. The snapshot is historical and frozen.
- **No production PII or re-identification.** No direct identifiers in demo/fixtures; no attempts to identify complainants or link narratives to individuals.
- **No external data egress.** Do not send complaint narratives or user submissions to hosted LLMs, paid APIs, or third-party services; models run locally and offline.
- **No production claims.** Do not claim regulatory compliance, CFPB approval, production readiness, or measured business savings not supported by evidence.

## 3. Human-in-the-Loop Requirements

- Every prediction, risk band, duplicate warning, and extracted evidence field is **decision support** for a trained human reviewer.
- UI/API must label outputs as assistive historical associations with data-vintage and non-claim disclaimers.
- Duplicate/template signals must never auto-reject or penalize a complaint; templates can be legitimate.
- Low-confidence/abstention flags must be shown where calibration evidence is weak (short narratives, rare slices).
- No "decision" field may exist in API responses or demo outputs.

## 4. Data Handling and Privacy

- **Snapshot:** pin the CFPB FOIA Nov–Dec 2025 export by byte size and SHA-256; record vintage and URL; never silently substitute another dataset.
- **Raw data:** never commit full raw data or raw narrative dumps; cache outside repo (`COMPLAINTOPS_DATA_DIR`); manifests/fixtures only in repo.
- **Redaction/truncation:** apply PII regex/scrub pass; demo excerpts truncated/redacted (≤700 chars); fixtures 200–500 rows redacted; state/tags kept as public aggregate fields; ZIP not shown raw; Complaint IDs omitted/replaced in demo.
- **No raw narrative logs:** logs contain only request id, length, hash prefix, status, latency. Submitted narratives are processed in memory and not persisted.
- **No re-identification:** do not attempt to infer identities, contact details, account numbers, or link complaints across sources; report residual PII risk honestly.
- **Access:** API bound to local Docker network/CORS local web origin; no multi-tenant or public write endpoints; `/extract` bounded and rate-limited.

## 5. Security and Credentials

- No secrets, API keys, passwords, or paid accounts in repo, images, env, or docs; `.env.example` contains non-secret placeholders only.
- Runtime offline: `HF_HUB_OFFLINE=1`, `TRANSFORMERS_OFFLINE=1`, `TOKENIZERS_PARALLELISM=false`; baked pinned model snapshots; read-only mounts; non-root containers.
- Strict input validation at trust boundaries; reject unknown/post-outcome fields; enforce narrative length (≤8,000 chars) and token caps (≤1,500 tokens for `/extract`); no arbitrary URL/file fetch; no pickle/untrusted deserialization; safe model formats only; standard error envelope without stack traces.
- Secret scanning and dependency/license audits are release blockers (G9).

## 6. Honest Reporting and Evaluation Ethics

- Report measured results only from saved artifacts; label planned items and gates OPEN until measured.
- Report all pre-registered gates G1–G9 as PASS/FAIL/PARTIAL with exact shortfalls; publish negative ablations and failed gates; never weaken thresholds silently.
- No test-set tuning, cherry-picking, or selective omission; validation-only calibration/thresholds; test scored once; primary group-disjoint and secondary temporal-all results never mixed.
- Report selection bias (narratives 13.34%, product/channel-skewed), company/product concentration (credit reporting 89.5%, top-3 companies 86.4%), duplicate excess (43.2%), class imbalance, and slice sample sizes/CIs (suppress n<30 with note).
- Report fairness/robustness gaps by tag/state/company/product/length; do not use group membership for discriminatory treatment; no automated adverse decisions.
- Explain failures (LLM hallucination/ungrounded spans, calibration drift, CPU latency) with failure taxonomy and redacted examples; mark experimental components clearly.
- Distinguish model evidence from legal/merit reality; use neutral language ("unverified consumer allegation", "historical association", "assistive evidence").

## 7. Data Attribution and Terms

- CFPB data: "All complaint data we publish is freely available for anyone to use, analyze, and build on" (CFPB Consumer Complaint Database page); data-use page describes published fields and privacy. FOIA narratives are public records from the CFPB FOIA electronic reading room.
- **No standard SPDX license** on the data: attribute the Consumer Financial Protection Bureau, link the data-use page and snapshot URL, state that **no CFPB endorsement is implied**, and do not redistribute the full raw dataset.
- Models: use only verified permissive licenses (Apache-2.0/MIT) with notices in [`NOTICE.md`](../NOTICE.md); pin revisions/checksums; record any new dependency/model in the license ledger.
- Do not use CFPB branding/logos in a way implying endorsement.

## 8. Known Limitations to Surface

Historical snapshot (Nov–Dec 2025); live narratives removed Sep 2026; archive tail thin (Aug 2026: 1 narrative / 667,140 rows); narrative cohort biased and Web-only; labels are company-reported proxies; duplicate templates can be legitimate; redaction imperfect; gold set 150–200 single-annotator; near-duplicate pair sets small; CPU-only bounded models; calibration/slice gaps possible; benchmark does not generalize to current complaints, production decisions, legal merit, or company behavior.

## 9. Acceptable / Unacceptable Use Examples

| Acceptable | Unacceptable |
|---|---|
| Evaluating calibrated triage on the pinned historical snapshot with slice/CI reporting | Using scores to deny, reject, or deprioritize a real complaint without human review |
| Exploring template/duplicate patterns to warn reviewers | Auto-rejecting templated complaints or claiming they are fraudulent |
| Inspecting redacted evidence cards with cited spans in the demo | Publishing unredacted narratives or attempting re-identification |
| Citing CFPB attribution and data vintage in research/portfolio writeups | Claiming CFPB endorsement or production regulatory compliance |
| Reporting negative AI ablations and component limits | Presenting planned gates as achieved metrics or cherry-picking favorable slices |
| Running local offline Docker/static demo | Sending complaint text to external/paid APIs or deploying live monitoring |

## 10. Reporting Concerns and Changes

- Report suspected PII leakage, ungrounded claims, misleading copy, or policy violations as release blockers (G9) in `docs/qa-report.md`; do not ship until fixed or explicitly removed.
- Any change to scope, model family, data source, or gate thresholds requires a dated decision-log entry in [`program-plan.md`](program-plan.md) with honest impact reporting.
