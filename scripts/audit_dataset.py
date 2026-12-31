"""Full-snapshot DS audit: exact verified counts, selection bias, duplicates, PII, splits, fixture."""

from __future__ import annotations

import argparse
import csv
import datetime as dt
import hashlib
import json
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from complaintops import __version__
from complaintops.config import (
    EXCLUDED_RESPONSES,
    NARRATIVE_COLUMN,
    TARGET_RESPONSE_COLUMN,
    artifact_dir,
    fixture_dir,
    load_config,
    manifest_dir,
    seed,
)
from complaintops.data import (
    EXPECTED_COLUMNS,
    build_base_cache,
    load_base,
    raw_zip_path,
    verify_snapshot,
    write_manifest,
)
from complaintops.duplicates import exact_duplicate_stats, normalized_duplicate_stats
from complaintops.redaction import pii_counts, redact_for_demo
from complaintops.splits import (
    EXPECTED_RAW_BUCKETS,
    TEST_RANGE,
    TRAIN_RANGE,
    VAL_RANGE,
    assert_zero_group_overlap,
    measured_split_counts,
    raw_bucket,
)

EXPECTED = {
    "rows": 1009132,
    "fields": 16,
    "nov_rows": 496658,
    "dec_rows": 512474,
    "narrative_rows": 134641,
    "nov_narrative_rows": 78131,
    "dec_narrative_rows": 56510,
    "distinct_exact": 76524,
    "exact_duplicate_excess": 58117,
    "exact_ge2": 10078,
    "exact_max_repeat": 3452,
    "distinct_normalized": 75193,
    "normalized_duplicate_excess": 59448,
    "xxxx_narratives": 76878,
    "products": 11,
    "companies": 2345,
    "states": 61,
    "web_rows": 1003570,
    "referral_rows": 2302,
    "phone_rows": 2199,
    "postal_rows": 1061,
    "timely_yes": 1004652,
    "timely_no": 4480,
    "resp_explanation": 639565,
    "resp_nonmonetary": 361972,
    "resp_monetary": 5013,
    "resp_untimely": 2581,
    "resp_in_progress": 1,
    "binary_rows": 1006550,
    "binary_relief": 366985,
    "binary_explanation": 639565,
    "narrative_binary_rows": 133948,
    "narrative_relief": 45102,
    "narrative_explanation": 88846,
    "length_min": 34,
    "length_median": 773,
    "length_mean": 1117,
    "length_max": 31435,
}


def _write_csv(path: Path, rows: list[dict[str, Any]], fieldnames: list[str] | None = None) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if not rows:
        path.write_text("", encoding="utf-8")
        return
    keys = fieldnames or list(rows[0].keys())
    with path.open("w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=keys)
        w.writeheader()
        for r in rows:
            w.writerow(r)


def _pii_scan_series(texts: pd.Series) -> dict[str, int]:
    totals = {k: 0 for k in ("email", "url", "ssn", "phone", "long_digit", "account", "zip5", "xxxx")}
    for t in texts.tolist():
        c = pii_counts(t)
        for k, v in c.items():
            totals[k] += v
    return totals


def export_fixture(df: pd.DataFrame, out_dir: Path, n_rows: int = 300) -> dict[str, Any]:
    """Deterministic redacted fixture (300 rows) for tests/CI smoke only."""
    rng = np.random.default_rng(seed())
    eligible = df[df[TARGET_RESPONSE_COLUMN] != "In progress"]
    narr = eligible[eligible["has_narrative"]]
    non_narr = eligible[~eligible["has_narrative"]]
    n_narr = n_rows // 2
    n_non = n_rows - n_narr

    def _stratified(frame: pd.DataFrame, n: int) -> pd.DataFrame:
        picks: list[int] = []
        products = sorted(frame["Product"].unique().tolist())
        per = max(1, n // max(1, len(products)))
        for p in products:
            sub = frame[frame["Product"] == p]
            k = min(per, len(sub))
            if k:
                picks.extend(rng.choice(sub.index.to_numpy(), size=k, replace=False).tolist())
        remaining = n - len(picks)
        pool = frame.loc[~frame.index.isin(picks)]
        if remaining > 0 and len(pool):
            k = min(remaining, len(pool))
            picks.extend(rng.choice(pool.index.to_numpy(), size=k, replace=False).tolist())
        return frame.loc[picks].head(n)

    sample = pd.concat([_stratified(narr, n_narr), _stratified(non_narr, n_non)], axis=0)
    sample = sample.sample(frac=1.0, random_state=seed()).reset_index(drop=True)
    rows: list[dict[str, Any]] = []
    for pos, (_, r) in enumerate(sample.iterrows()):
        narrative = str(r[NARRATIVE_COLUMN])
        excerpt = redact_for_demo(narrative, 300) if r["has_narrative"] else ""
        zip_raw = str(r["ZIP code"]).strip()
        zip3 = zip_raw[:3] if len(zip_raw) >= 3 and zip_raw[:3].isdigit() else ""
        relief_val = int(r["y"]) if int(r["y"]) >= 0 else ""
        rows.append(
            {
                "row_id": f"fx-{pos + 1:04d}",
                "date_received": r["Date received"],
                "product": r["Product"],
                "sub_product": r["Sub-product"],
                "issue": r["Issue"],
                "sub_issue": r["Sub-issue"],
                "company": r["Company"],
                "state": r["State"],
                "zip3": zip3,
                "tags": r["Tags"],
                "submitted_via": r["Submitted via"],
                "narrative_available": bool(r["has_narrative"]),
                "narrative_excerpt": excerpt,
                "response_category": r[TARGET_RESPONSE_COLUMN],
                "relief": relief_val,
            }
        )
    out_dir.mkdir(parents=True, exist_ok=True)
    csv_path = out_dir / "cfpb_complaints_fixture_redacted.csv"
    with csv_path.open("w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)
    # PII hygiene scan on redacted excerpts
    residual = {k: 0 for k in ("email", "url", "ssn", "phone", "long_digit", "account")}
    for row in rows:
        c = pii_counts(row["narrative_excerpt"])
        for k in residual:
            residual[k] += c[k]
    fixture_sha = hashlib.sha256(csv_path.read_bytes()).hexdigest()
    meta = {
        "schema_version": "1.0",
        "file": csv_path.name,
        "rows": len(rows),
        "narrative_rows": int(sum(1 for r in rows if r["narrative_available"])),
        "seed": seed(),
        "sha256": fixture_sha,
        "bytes": csv_path.stat().st_size,
        "purpose": "offline unit/contract/CI smoke only; never used for headline metrics",
        "redaction": {
            "narrative_excerpt_max_chars": 300,
            "pii_patterns_scrubbed": ["email", "url", "ssn", "phone", "long_digit", "account"],
            "complaint_id": "removed; opaque row_id only",
            "zip": "ZIP3 only",
            "residual_pattern_counts_in_excerpts": residual,
        },
        "attribution": "U.S. Consumer Financial Protection Bureau public complaint data; no CFPB endorsement implied.",
    }
    (out_dir / "fixture_manifest.json").write_text(
        json.dumps(meta, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    (out_dir / "NOTICE.md").write_text(
        "# Redacted Fixture Notice\n\n"
        "This fixture contains 300 rows sampled deterministically from the CFPB FOIA Consumer Complaint Database\n"
        "Narratives Archive Nov-Dec 2025 export (`CCDB_Export_14_November_2025_through_December_2025.zip`,\n"
        "SHA-256 `44fd05c01c9e90ae1abd6e0659898ec7362e7a6a53740e6b18a8d0a0ff3749e7`). Narratives are truncated and\n"
        "PII-pattern scrubbed; Complaint IDs are removed; only ZIP3 is retained. It is for offline tests and\n"
        "CI smoke only and is never used for headline metrics. CFPB data is public data without a standard SPDX\n"
        "license; attribute the Consumer Financial Protection Bureau (https://www.consumerfinance.gov/complaint/data-use/).\n"
        "No CFPB endorsement is implied. Narratives are unverified consumer allegations.\n",
        encoding="utf-8",
    )
    return meta


def run_audit(export_fixture_rows: int = 300) -> dict[str, Any]:
    load_config()
    build_base_cache()
    df = load_base()
    snap = verify_snapshot()
    checks: dict[str, dict[str, Any]] = {}

    def check(name: str, actual: Any, expected: Any) -> None:
        ok = actual == expected
        checks[name] = {"actual": actual, "expected": expected, "pass": bool(ok)}

    check("rows", int(len(df)), EXPECTED["rows"])
    check("fields", int(len(df.columns) - 6), EXPECTED["fields"])  # 6 derived cols added by cache
    raw_cols = [c for c in EXPECTED_COLUMNS if c in df.columns]
    check("raw_columns_present", len(raw_cols), EXPECTED["fields"])
    dates = df["Date received"]
    check("date_min", str(dates.min()), "2025-11-01")
    check("date_max", str(dates.max()), "2025-12-31")
    check("nov_rows", int((dates.str[:7] == "2025-11").sum()), EXPECTED["nov_rows"])
    check("dec_rows", int((dates.str[:7] == "2025-12").sum()), EXPECTED["dec_rows"])
    narr = df.loc[df["has_narrative"], NARRATIVE_COLUMN]
    n_narr = int(len(narr))
    check("narrative_rows", n_narr, EXPECTED["narrative_rows"])
    check(
        "nov_narrative_rows",
        int((dates[df["has_narrative"]].str[:7] == "2025-11").sum()),
        EXPECTED["nov_narrative_rows"],
    )
    check(
        "dec_narrative_rows",
        int((dates[df["has_narrative"]].str[:7] == "2025-12").sum()),
        EXPECTED["dec_narrative_rows"],
    )
    ex = exact_duplicate_stats(narr.astype(str))
    nrm = normalized_duplicate_stats(narr.astype(str))
    check("distinct_exact", ex["distinct_exact"], EXPECTED["distinct_exact"])
    check("exact_duplicate_excess", ex["duplicate_excess"], EXPECTED["exact_duplicate_excess"])
    check("exact_ge2", ex["strings_ge2"], EXPECTED["exact_ge2"])
    check("exact_max_repeat", ex["max_repeat"], EXPECTED["exact_max_repeat"])
    check("distinct_normalized", nrm["distinct_normalized"], EXPECTED["distinct_normalized"])
    check("normalized_duplicate_excess", nrm["duplicate_excess"], EXPECTED["normalized_duplicate_excess"])
    xxxx_mask = narr.str.contains("XXXX", regex=False)
    check("xxxx_narratives", int(xxxx_mask.sum()), EXPECTED["xxxx_narratives"])
    check("products", int(df["Product"].nunique()), EXPECTED["products"])
    check("companies", int(df["Company"].nunique()), EXPECTED["companies"])
    state_nonempty = df["State"].astype(str).str.strip() != ""
    check("states", int(df.loc[state_nonempty, "State"].nunique()), EXPECTED["states"])
    via = df["Submitted via"].value_counts()
    check("web_rows", int(via.get("Web", 0)), EXPECTED["web_rows"])
    check("referral_rows", int(via.get("Referral", 0)), EXPECTED["referral_rows"])
    check("phone_rows", int(via.get("Phone", 0)), EXPECTED["phone_rows"])
    check("postal_rows", int(via.get("Postal mail", 0)), EXPECTED["postal_rows"])
    timely = df["Timely response?"].value_counts()
    check("timely_yes", int(timely.get("Yes", 0)), EXPECTED["timely_yes"])
    check("timely_no", int(timely.get("No", 0)), EXPECTED["timely_no"])
    resp = df[TARGET_RESPONSE_COLUMN].value_counts()
    check("resp_explanation", int(resp.get("Closed with explanation", 0)), EXPECTED["resp_explanation"])
    check(
        "resp_nonmonetary", int(resp.get("Closed with non-monetary relief", 0)), EXPECTED["resp_nonmonetary"]
    )
    check("resp_monetary", int(resp.get("Closed with monetary relief", 0)), EXPECTED["resp_monetary"])
    check("resp_untimely", int(resp.get("Untimely response", 0)), EXPECTED["resp_untimely"])
    check("resp_in_progress", int(resp.get("In progress", 0)), EXPECTED["resp_in_progress"])
    binary = df[df["y"] >= 0]
    check("binary_rows", int(len(binary)), EXPECTED["binary_rows"])
    check("binary_relief", int((binary["y"] == 1).sum()), EXPECTED["binary_relief"])
    check("binary_explanation", int((binary["y"] == 0).sum()), EXPECTED["binary_explanation"])
    nb = binary[binary["has_narrative"]]
    check("narrative_binary_rows", int(len(nb)), EXPECTED["narrative_binary_rows"])
    check("narrative_relief", int((nb["y"] == 1).sum()), EXPECTED["narrative_relief"])
    check("narrative_explanation", int((nb["y"] == 0).sum()), EXPECTED["narrative_explanation"])
    lengths = narr.str.len()
    check("length_min", int(lengths.min()), EXPECTED["length_min"])
    check("length_median", int(round(float(lengths.median()))), EXPECTED["length_median"])
    check("length_mean", int(round(float(lengths.mean()))), EXPECTED["length_mean"])
    check("length_max", int(lengths.max()), EXPECTED["length_max"])

    raw_b = raw_bucket(dates)
    raw_bucket_counts = {
        "2025-11-01..2025-11-15": int((raw_b == "train").sum()),
        "2025-11-16..2025-11-30": int((raw_b == "validation").sum()),
        "2025-12-01..2025-12-31": int((raw_b == "test").sum()),
    }
    for k, v in EXPECTED_RAW_BUCKETS.items():
        check(f"raw_bucket_{k}", raw_bucket_counts[k], v)
    overlap = assert_zero_group_overlap(df)
    split_counts = measured_split_counts(df)

    # Selection bias / concentration tables
    prod = (
        df.groupby("Product")
        .agg(
            rows=("Product", "size"),
            narrative_rows=("has_narrative", "sum"),
        )
        .reset_index()
    )
    prod["share"] = prod["rows"] / len(df)
    prod["narrative_coverage"] = prod["narrative_rows"] / prod["rows"]
    rel = df.groupby("Product")["y"].apply(lambda s: float((s == 1).sum() / max(1, (s >= 0).sum())))
    prod["relief_rate_binary"] = prod["Product"].map(rel)
    prod = prod.sort_values("rows", ascending=False)
    product_rows = [
        {
            "product": r["Product"],
            "rows": int(r["rows"]),
            "share": round(float(r["share"]), 6),
            "narrative_rows": int(r["narrative_rows"]),
            "narrative_coverage": round(float(r["narrative_coverage"]), 6),
            "relief_rate_binary": round(float(r["relief_rate_binary"]), 6),
        }
        for _, r in prod.iterrows()
    ]
    comp_counts = df["Company"].value_counts()
    top10 = comp_counts.head(10)
    top3_share = float(top10.head(3).sum() / len(df))
    company_rows = [
        {
            "company": str(name),
            "rows": int(cnt),
            "share": round(float(cnt / len(df)), 6),
            "rank_by_volume": i + 1,
        }
        for i, (name, cnt) in enumerate(top10.items())
    ]
    top3_names = list(top10.head(3).index)
    other_top10_names = list(top10.iloc[3:10].index)
    state_counts = df["State"].value_counts().head(15)
    state_rows = [
        {"state": str(s), "rows": int(c), "share": round(float(c / len(df)), 6)}
        for s, c in state_counts.items()
    ]
    # Tags reconciliation: tag entries vs distinct rows
    tags_raw = df["Tags"].astype(str)
    tag_values = tags_raw.str.strip().value_counts()
    has_sm = tags_raw.str.contains("Servicemember")
    has_oa = tags_raw.str.contains("Older American")
    tag_rows = [
        {"tag_value": str(k) if str(k) else "(blank)", "rows": int(v), "share": round(float(v / len(df)), 6)}
        for k, v in tag_values.head(10).items()
    ]
    tag_reconciliation = {
        "rows_with_any_tag": int((tags_raw.str.strip() != "").sum()),
        "servicemember_rows": int(has_sm.sum()),
        "older_american_rows": int(has_oa.sum()),
        "both_rows": int((has_sm & has_oa).sum()),
        "servicemember_only_rows": int((has_sm & ~has_oa).sum()),
        "older_american_only_rows": int((has_oa & ~has_sm).sum()),
        "distinct_tag_values": int(tag_values.size),
        "explanation": (
            "Data-card '21,795 tagged' is the count of distinct rows with >=1 tag: 15,430 Servicemember-only + "
            "5,098 Older American-only + 1,267 both = 21,795. Inclusive tag-entry counts (counting both-tag rows "
            "once per tag) are 16,697 Servicemember and 6,365 Older American; exact measured values recorded here."
        ),
    }
    month_rows = []
    for m in ("2025-11", "2025-12"):
        msub = df[dates.str[:7] == m]
        month_rows.append(
            {
                "month": m,
                "rows": int(len(msub)),
                "narrative_rows": int(msub["has_narrative"].sum()),
                "narrative_coverage": round(float(msub["has_narrative"].mean()), 6),
                "relief_rate_binary": round(
                    float((msub["y"] == 1).sum() / max(1, (msub["y"] >= 0).sum())), 6
                ),
            }
        )
    channel_rows = []
    for ch, cnt in via.items():
        chsub = df["Submitted via"] == ch
        channel_rows.append(
            {
                "channel": str(ch),
                "rows": int(cnt),
                "narrative_rows": int(df.loc[chsub, "has_narrative"].sum()),
                "narrative_coverage": round(float(df.loc[chsub, "has_narrative"].mean()), 6),
            }
        )
    # Response mix table
    response_rows = [
        {
            "response": str(k),
            "rows": int(v),
            "share": round(float(v / len(df)), 6),
            "narrative_rows": int((df.loc[df[TARGET_RESPONSE_COLUMN] == k, "has_narrative"]).sum()),
        }
        for k, v in resp.items()
    ]
    # Narrative vs non-narrative response mix
    narr_vs_non = []
    for label, mask in (("narrative", df["has_narrative"]), ("non_narrative", ~df["has_narrative"])):
        sub = df[mask]
        narr_vs_non.append(
            {
                "cohort": label,
                "rows": int(len(sub)),
                "explanation": int((sub[TARGET_RESPONSE_COLUMN] == "Closed with explanation").sum()),
                "non_monetary_relief": int(
                    (sub[TARGET_RESPONSE_COLUMN] == "Closed with non-monetary relief").sum()
                ),
                "monetary_relief": int((sub[TARGET_RESPONSE_COLUMN] == "Closed with monetary relief").sum()),
                "untimely": int((sub[TARGET_RESPONSE_COLUMN] == "Untimely response").sum()),
                "in_progress": int((sub[TARGET_RESPONSE_COLUMN] == "In progress").sum()),
                "relief_rate_binary": round(float((sub["y"] == 1).sum() / max(1, (sub["y"] >= 0).sum())), 6),
            }
        )
    # PII scan
    pii = _pii_scan_series(narr.astype(str))
    pii_rows = [{"category": k, "matches": int(v)} for k, v in pii.items()]
    # XXXX by month/product
    xxxx_by_month = {
        m: int(xxxx_mask[dates[df["has_narrative"]].str[:7] == m].sum()) for m in ("2025-11", "2025-12")
    }
    # Split secondary temporal-all December
    dec = df[dates.str[:7] == "2025-12"]
    dec_narr = dec[dec["has_narrative"]]
    dec_binary = dec[dec["y"] >= 0]
    dec_narr_binary = dec_narr[dec_narr["y"] >= 0]
    dec_in_primary_test = int((dec["split"] == "test").sum())
    secondary = {
        "definition": "temporal_all_december: all December 2025 rows regardless of first-seen group split",
        "dec_rows": int(len(dec)),
        "dec_narrative_rows": int(len(dec_narr)),
        "dec_binary_rows": int(len(dec_binary)),
        "dec_narrative_binary_rows": int(len(dec_narr_binary)),
        "dec_narrative_binary_relief": int((dec_narr_binary["y"] == 1).sum()),
        "dec_rows_assigned_primary_test": dec_in_primary_test,
        "dec_rows_from_earlier_seen_groups": int(len(dec) - dec_in_primary_test),
        "dec_narrative_rows_from_earlier_seen_groups": int(
            len(dec_narr) - (dec_narr["split"] == "test").sum()
        ),
    }

    audit: dict[str, Any] = {
        "schema_version": "1.0",
        "generated_at": dt.datetime.now(dt.UTC).isoformat(),
        "package_version": __version__,
        "snapshot": {
            "file": raw_zip_path().name,
            "bytes": snap["bytes"],
            "sha256": snap["sha256"],
            "rows": int(len(df)),
            "fields": EXPECTED["fields"],
            "schema": list(EXPECTED_COLUMNS),
            "date_min": str(dates.min()),
            "date_max": str(dates.max()),
        },
        "checks": checks,
        "all_checks_pass": bool(all(c["pass"] for c in checks.values())),
        "verified_counts": {k: v["actual"] for k, v in checks.items()},
        "duplicate_analysis": {
            "exact": ex,
            "normalized": nrm,
            "normalization": "Unicode NFKC -> lowercase -> collapse whitespace -> strip; SHA-256",
        },
        "redaction": {
            "narratives_with_xxxx": int(xxxx_mask.sum()),
            "share_with_xxxx": round(float(xxxx_mask.mean()), 6),
            "xxxx_by_month": xxxx_by_month,
            "pii_pattern_counts": pii,
            "policy": "Aggregate counts only; no raw excerpts in logs/artifacts. Residual PII risk acknowledged (redaction imperfect).",
        },
        "length_stats": {
            "min": int(lengths.min()),
            "p25": int(lengths.quantile(0.25)),
            "median": int(lengths.median()),
            "mean": round(float(lengths.mean()), 2),
            "p75": int(lengths.quantile(0.75)),
            "max": int(lengths.max()),
            "bins": {
                "<200": int((lengths < 200).sum()),
                "200-500": int(((lengths >= 200) & (lengths < 500)).sum()),
                "500-1000": int(((lengths >= 500) & (lengths < 1000)).sum()),
                ">=1000": int((lengths >= 1000).sum()),
            },
        },
        "selection_bias": {
            "by_product": product_rows,
            "by_month": month_rows,
            "by_channel": channel_rows,
            "narrative_vs_non_narrative": narr_vs_non,
            "all_narratives_web": bool((df.loc[df["has_narrative"], "Submitted via"] == "Web").all()),
            "tags_reconciliation": tag_reconciliation,
        },
        "concentration": {
            "top_products": product_rows[:5],
            "top_companies_by_volume": company_rows,
            "top3_bureaus": top3_names,
            "other_top10_companies": other_top10_names,
            "company_groups": {
                "top3_bureaus": top3_names,
                "other_top10": other_top10_names,
            },
            "top3_share_of_rows": round(top3_share, 6),
            "top3_rows": int(top10.head(3).sum()),
            "top_states": state_rows,
            "state_count": int(df.loc[state_nonempty, "State"].nunique()),
            "state_blank_rows": int((~state_nonempty).sum()),
        },
        "label_audit": {
            "response_mix": response_rows,
            "narrative_vs_non_narrative": narr_vs_non,
            "binary_cohort": {
                "rows": int(len(binary)),
                "relief": int((binary["y"] == 1).sum()),
                "explanation": int((binary["y"] == 0).sum()),
                "prevalence": round(float((binary["y"] == 1).mean()), 6),
            },
            "narrative_binary_cohort": {
                "rows": int(len(nb)),
                "relief": int((nb["y"] == 1).sum()),
                "explanation": int((nb["y"] == 0).sum()),
                "prevalence": round(float((nb["y"] == 1).mean()), 6),
            },
            "excluded_reported_separately": {
                "untimely": int(resp.get("Untimely response", 0)),
                "in_progress": int(resp.get("In progress", 0)),
                "excluded_values": list(EXCLUDED_RESPONSES),
            },
            "monetary_relief_only_rows": int(resp.get("Closed with monetary relief", 0)),
        },
        "split_audit": {
            "raw_date_buckets": raw_bucket_counts,
            "final_group_disjoint_counts": split_counts,
            "group_overlap_checks": overlap,
            "secondary_temporal_all_december": secondary,
        },
    }
    audit["all_checks_pass"] = bool(all(c["pass"] for c in checks.values()))

    # Write slices
    slices_dir = artifact_dir() / "slices"
    _write_csv(slices_dir / "audit_products.csv", product_rows)
    _write_csv(slices_dir / "audit_companies_top_volume.csv", company_rows)
    _write_csv(slices_dir / "audit_states.csv", state_rows)
    _write_csv(slices_dir / "audit_tags.csv", tag_rows)
    _write_csv(slices_dir / "audit_months.csv", month_rows)
    _write_csv(slices_dir / "audit_channels.csv", channel_rows)
    _write_csv(slices_dir / "audit_response_mix.csv", response_rows)
    _write_csv(slices_dir / "audit_pii.csv", pii_rows)
    _write_csv(
        slices_dir / "audit_duplicates_top.csv",
        [
            {"count": t["count"], "chars": t["chars"], "preview_redacted": t["preview_redacted"]}
            for t in ex["top_repeats"]
        ],
    )
    split_rows = [{"split": k, **v} for k, v in split_counts.items()]
    _write_csv(slices_dir / "audit_split.csv", split_rows)

    # Split manifest
    split_manifest = {
        "schema_version": "1.0",
        "snapshot_sha256": snap["sha256"],
        "normalization": "Unicode NFKC -> lowercase -> collapse whitespace -> strip; SHA-256 for narrative group key",
        "group_key": "narr:<sha256(normalized narrative)> for non-empty; id:<Complaint ID> singleton for empty",
        "assign_by": "earliest Date received in group",
        "split_ranges": {
            "train": list(TRAIN_RANGE),
            "validation": list(VAL_RANGE),
            "test": list(TEST_RANGE),
        },
        "expected_raw_date_buckets": EXPECTED_RAW_BUCKETS,
        "measured_raw_date_buckets": raw_bucket_counts,
        "split_counts": split_counts,
        "group_overlap_checks": overlap,
        "assert_no_group_overlap": True,
        "secondary_temporal_all_december": secondary,
        "seed": seed(),
        "leakage_guards": [
            "zero narrative-hash group overlap across splits (asserted)",
            "post-outcome fields excluded from all features",
            "calibration and thresholds fit on validation only; test scored once",
        ],
    }
    write_manifest(split_manifest, "split_manifest.json")

    # Merge provenance into snapshot manifest
    mpath = manifest_dir() / "novdec2025.json"
    manifest = json.loads(mpath.read_text(encoding="utf-8")) if mpath.exists() else {}
    manifest.update(
        {
            "rows": int(len(df)),
            "fields": EXPECTED["fields"],
            "date_min": str(dates.min()),
            "date_max": str(dates.max()),
            "verified_counts": audit["verified_counts"],
            "schema": list(EXPECTED_COLUMNS),
            "all_audit_checks_pass": audit["all_checks_pass"],
            "audit_generated_at": audit["generated_at"],
            "historical_notes": {
                "cfpb_release_24_removed_narratives": "September 2026 (data vintage context; no live claim)",
                "archive_tail": "Aug 2026 export: 667,140 rows, 1 non-empty narrative (archive-thinning evidence only)",
            },
        }
    )
    write_manifest(manifest, "novdec2025.json")

    # Fixture
    fixture_meta = export_fixture(df, fixture_dir(), export_fixture_rows)
    audit["fixture"] = fixture_meta

    out = artifact_dir() / "metrics" / "audit.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(audit, indent=2, sort_keys=True, default=str) + "\n", encoding="utf-8")
    audit["_output_path"] = str(out)
    return audit


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fixture-rows", type=int, default=300)
    args = parser.parse_args()
    audit = run_audit(args.fixture_rows)
    failed = [k for k, v in audit["checks"].items() if not v["pass"]]
    summary = {
        "all_checks_pass": audit["all_checks_pass"],
        "failed_checks": failed,
        "rows": audit["snapshot"]["rows"],
        "narrative_rows": audit["verified_counts"]["narrative_rows"],
        "distinct_exact": audit["verified_counts"]["distinct_exact"],
        "duplicate_excess": audit["verified_counts"]["exact_duplicate_excess"],
        "splits": audit["split_audit"]["final_group_disjoint_counts"],
        "fixture_rows": audit["fixture"]["rows"],
        "fixture_bytes": audit["fixture"]["bytes"],
        "output": audit["_output_path"],
    }
    print(json.dumps(summary, indent=2, default=str))
    return 0 if audit["all_checks_pass"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
