"""Export 80-120 redacted, precomputed demo cases + aggregate metrics JSON from saved artifacts."""

from __future__ import annotations

import csv
import datetime as dt
import json
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from complaintops.config import artifact_dir, load_config, seed
from complaintops.data import load_base
from complaintops.features import classify_tag
from complaintops.inference import (
    DATA_VINTAGE,
    DISCLAIMER,
    MODEL_VERSION,
    NarrativeHeadScorer,
    StructuredScorer,
    calibration_bin,
    confidence_band,
)
from complaintops.redaction import redact_for_demo

MODELS_DIR = artifact_dir() / "models"
METRICS_DIR = artifact_dir() / "metrics"
SLICES_DIR = artifact_dir() / "slices"
CURVES_DIR = artifact_dir() / "curves"
DEMO_DIR = artifact_dir() / "demo"


def _load_json(p: Path) -> Any:
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else None


def _encode_matrix(df: pd.DataFrame, columns: list[str], mappings: dict[str, dict[str, int]]) -> np.ndarray:
    n = len(df)
    X = np.empty((n, len(columns)), dtype=np.float32)
    dates = pd.to_datetime(df["Date received"], format="%Y-%m-%d", errors="coerce")
    tags_raw = df["Tags"].fillna("").astype(str).str.strip()
    zip_raw = df["ZIP code"].fillna("").astype(str).str.strip()
    zip3 = np.where(zip_raw.str.len() >= 3, zip_raw.str[:3], "__MISSING__")
    zip3 = np.where(pd.Series(zip3).str.isdigit().to_numpy(), zip3, "__MISSING__")
    cat_values: dict[str, Any] = {
        "Product": df["Product"].fillna("").astype(str).str.strip().replace("", "__MISSING__"),
        "Sub-product": df["Sub-product"].fillna("").astype(str).str.strip().replace("", "__MISSING__"),
        "Issue": df["Issue"].fillna("").astype(str).str.strip().replace("", "__MISSING__"),
        "Sub-issue": df["Sub-issue"].fillna("").astype(str).str.strip().replace("", "__MISSING__"),
        "State": df["State"].fillna("").astype(str).str.strip().replace("", "__MISSING__"),
        "Tags": tags_raw.replace("", "__MISSING__"),
        "Submitted via": df["Submitted via"].fillna("").astype(str).str.strip().replace("", "__MISSING__"),
        "tag_class": tags_raw.map(classify_tag),
        "Company": df["Company"].fillna("").astype(str).str.strip().replace("", "__MISSING__"),
        "zip3": pd.Series(zip3, index=df.index),
    }
    numeric_values = {
        "day_of_month": dates.dt.day.astype("float32").to_numpy(),
        "weekday": dates.dt.weekday.astype("float32").to_numpy(),
        "month": dates.dt.month.astype("float32").to_numpy(),
    }
    for j, col in enumerate(columns):
        if col in mappings:
            X[:, j] = cat_values[col].map(mappings[col]).fillna(-1).to_numpy(dtype=np.float32)
        else:
            X[:, j] = numeric_values[col]
    return X


def _load_gold() -> tuple[list[dict[str, Any]], dict[str, Any]]:
    keys = _load_json(MODELS_DIR / "gold_sample_keys.json")
    outs = _load_json(MODELS_DIR / "llm_gold_outputs.json")
    if not keys or not outs:
        return [], {}
    return keys.get("cases", []), outs.get("outputs", {})


def main() -> int:
    rng = np.random.default_rng(seed())
    cfg = load_config()
    t0 = dt.datetime.now(dt.UTC)
    sc = StructuredScorer(MODELS_DIR)
    nh = NarrativeHeadScorer(MODELS_DIR)
    audit = _load_json(METRICS_DIR / "audit.json") or {}
    gates = _load_json(artifact_dir() / "gates.json")
    company_groups = audit["concentration"]["company_groups"]
    top3 = set(company_groups["top3_bureaus"])
    other10 = set(company_groups["other_top10"])

    cols = [
        "Date received",
        "Product",
        "Sub-product",
        "Issue",
        "Sub-issue",
        "Company",
        "State",
        "ZIP code",
        "Tags",
        "Submitted via",
        "Consumer complaint narrative",
        "y",
        "has_narrative",
        "split",
        "group_key",
    ]
    base = load_base(columns=cols)
    test = base[(base["y"] >= 0) & (base["split"] == "test")].reset_index(drop=True)
    test["length"] = test["Consumer complaint narrative"].fillna("").astype(str).str.len()
    print(f"test binary rows={len(test)} narrative test rows={int(test['has_narrative'].sum())}", flush=True)

    X = _encode_matrix(test, sc.columns, sc.mappings)
    p_cal = sc.calibrator.transform(sc.predict_raw(X))
    test["p"] = p_cal
    test["risk_band"] = np.where(p_cal < 0.33, "low", np.where(p_cal < 0.66, "medium", "high"))
    y_all = test["y"].to_numpy(dtype=np.int8)
    bins = []
    for bi in range(10):
        mask = (p_cal >= bi / 10) & ((p_cal < (bi + 1) / 10) if bi < 9 else (p_cal <= 1.0))
        cnt = int(mask.sum())
        mean_p = float(p_cal[mask].mean()) if cnt else None
        emp = float(y_all[mask].mean()) if cnt else None
        bins.append(
            {
                "index": bi,
                "lower": bi / 10,
                "upper": (bi + 1) / 10,
                "n": cnt,
                "mean_predicted": round(mean_p, 6) if mean_p is not None else None,
                "empirical_rate": round(emp, 6) if emp is not None else None,
            }
        )
    (METRICS_DIR / "calibration_bins.json").write_text(
        json.dumps(
            {"model": sc.primary_model, "cohort": f"structured test binary (n={len(test)})", "bins": bins},
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )
    empirical_rates = {b["index"]: b["empirical_rate"] for b in bins if b["empirical_rate"] is not None}
    test["tag_class"] = test["Tags"].fillna("").astype(str).map(classify_tag)
    test["product_group"] = np.where(
        test["Product"].astype(str).str.startswith("Credit reporting"), "credit_reporting", "other"
    )
    test["state_group"] = np.where(
        test["State"].isin(["TX", "FL", "CA", "GA", "NY", "IL", "NC", "PA"]), test["State"], "other"
    )
    test["company_group"] = np.where(
        test["Company"].isin(top3),
        "top3_bureaus",
        np.where(test["Company"].isin(other10), "other_top10", "other"),
    )
    test["length_bin"] = np.where(
        test["length"] < 200,
        "<200",
        np.where(test["length"] < 500, "200-500", np.where(test["length"] < 1000, "500-1000", ">1000")),
    )
    test["month"] = test["Date received"].str[:7]
    test["redaction_flag"] = np.where(
        test["Consumer complaint narrative"].fillna("").str.contains("XXXX", regex=False),
        "has_xxxx",
        "no_xxxx",
    )
    test["exact_dup"] = test["group_key"].map(test["group_key"].value_counts()) > 1

    clusters = _load_json(MODELS_DIR / "near_dup_clusters.json") or {}
    emb_keys = _load_json(MODELS_DIR / "embedding_minilm_keys.json")
    key_to_idx = {k: i for i, k in enumerate(emb_keys)} if emb_keys else {}
    emb = None
    if emb_keys and (MODELS_DIR / "embedding_minilm_embeddings.npy").exists():
        emb = np.load(MODELS_DIR / "embedding_minilm_embeddings.npy", mmap_mode="r")

    gold_keys, gold_outputs = _load_gold()
    gold_by_idx: dict[int, dict[str, Any]] = {}
    chosen: list[tuple[int, str]] = []
    chosen_idx: set[int] = set()

    def add_row(idx: int, reason: str) -> bool:
        idx = int(idx)
        if idx in chosen_idx or len(chosen) >= 100:
            return False
        chosen_idx.add(idx)
        chosen.append((idx, reason))
        return True

    # 1) gold set cases with LLM evidence (up to 24)
    if gold_keys:
        narr_full_idx = test.index[test["has_narrative"]].to_numpy()
        test_narr = test.loc[narr_full_idx].reset_index(drop=True)
        # Same ordering as run_llm_extraction test reset; align by row_index & verify group key
        gold_candidates = []
        for g in gold_keys:
            out = gold_outputs.get(g["case_id"])
            if not out:
                continue
            ri = int(g["row_index"])
            if ri >= len(test_narr):
                continue
            if str(test_narr.loc[ri, "group_key"]) != str(g.get("group_key")):
                # fallback: locate by group key & date
                m = test.index[
                    (test["group_key"] == g.get("group_key"))
                    & (test["Date received"] == g.get("date_received"))
                ]
                if len(m) == 0:
                    continue
                ri2 = int(m[0])
            else:
                ri2 = int(narr_full_idx[ri])
            gold_candidates.append((g["case_id"], ri2, out))

        def _has_excerpt_span(out: dict[str, Any], row_idx: int) -> bool:
            if not out.get("schema_valid"):
                return False
            text = str(test.loc[row_idx, "Consumer complaint narrative"])
            excerpt = redact_for_demo(text, 700)
            ext = out.get("extraction")
            if not isinstance(ext, dict):
                return False

            def _walk(v: Any) -> bool:
                if isinstance(v, dict):
                    span = v.get("span_text")
                    if isinstance(span, str) and span and span in excerpt:
                        return True
                    return any(_walk(x) for x in v.values())
                if isinstance(v, list):
                    return any(_walk(x) for x in v)
                return False

            return _walk(ext)

        # Prefer schema-valid cases with at least one span inside the 700-char
        # redacted excerpt, plus one schema-failure example for the error gallery.
        valid_candidates = [t for t in gold_candidates if t[2].get("schema_valid", True)]
        invalid_candidates = sorted(
            (t for t in gold_candidates if not t[2].get("schema_valid", True)), key=lambda t: t[0]
        )
        preferred = sorted((t for t in valid_candidates if _has_excerpt_span(t[2], t[1])), key=lambda t: t[0])
        fallback = sorted(
            (t for t in valid_candidates if not _has_excerpt_span(t[2], t[1])), key=lambda t: t[0]
        )
        ordered_gold = preferred[:23] + fallback[:1]
        if len(ordered_gold) < 23:
            ordered_gold = preferred + fallback
        ordered_gold = (ordered_gold + invalid_candidates)[:24]
        if invalid_candidates and not any(not t[2].get("schema_valid", True) for t in ordered_gold):
            ordered_gold = ordered_gold[:23] + invalid_candidates[:1]
        for _cid, ri2, out in ordered_gold[:24]:
            if add_row(
                ri2, "llm_gold_evidence" if out.get("schema_valid", True) else "llm_gold_schema_failure"
            ):
                gold_by_idx[int(ri2)] = out

    # 2) error cases: false positives (high p, y=0) and false negatives (low-ish p, y=1)
    th = sc.threshold
    fp_pool = test[(test["y"] == 0) & (test["p"] >= th)].index.to_numpy()
    fn_pool = test[(test["y"] == 1) & (test["p"] < th)].index.to_numpy()
    rng.shuffle(fp_pool)
    rng.shuffle(fn_pool)
    for idx in fp_pool[:10]:
        add_row(idx, "error_false_positive")
    for idx in fn_pool[:10]:
        add_row(idx, "error_false_negative")

    # 3) duplicate/template cases
    narr_idx = test.index[test["has_narrative"]].to_numpy()
    rng.shuffle(narr_idx)
    n_dup = 0
    for idx in narr_idx:
        gk = str(test.loc[idx, "group_key"])
        cinfo = clusters.get(gk)
        if cinfo and cinfo.get("cluster_size", 1) >= 2 and add_row(idx, "near_duplicate_cluster"):
            n_dup += 1
        if n_dup >= 8:
            break
    n_exact = 0
    for idx in narr_idx:
        if bool(test.loc[idx, "exact_dup"]) and add_row(idx, "exact_duplicate"):
            n_exact += 1
        if n_exact >= 6:
            break

    # 4) risk-band quotas for the remainder
    targets = {"low": 28, "medium": 34, "high": 38}
    current = {
        b: int((test.loc[list(chosen_idx), "risk_band"] == b).sum()) if chosen_idx else 0 for b in targets
    }
    remaining = 100 - len(chosen)
    deficits = {b: max(0, min(targets[b] - current[b], remaining)) for b in targets}
    while sum(deficits.values()) < remaining:
        # add to band with largest available pool deficit
        for b in ("high", "medium", "low"):
            if sum(deficits.values()) >= remaining:
                break
            deficits[b] += 1
    pools: dict[str, list[int]] = {}
    for b in ("low", "medium", "high"):
        band_idx = test.index[test["risk_band"] == b].to_numpy()
        rng.shuffle(band_idx)
        pools[b] = band_idx.tolist()
    narr_quota_remaining = 14 - sum(
        1
        for i, r in chosen
        if r in ("near_duplicate_cluster", "exact_duplicate") and bool(test.loc[i, "has_narrative"])
    )
    while any(deficits[b] > 0 for b in deficits):
        progressed = False
        for b in ("low", "medium", "high"):
            if deficits[b] <= 0:
                continue
            pool = pools[b]
            pick = None
            while pool:
                cand = pool.pop()
                if cand in chosen_idx:
                    continue
                if narr_quota_remaining > 0 and not bool(test.loc[cand, "has_narrative"]):
                    continue
                pick = cand
                break
            if pick is None and pool:
                while pool:
                    cand = pool.pop()
                    if cand not in chosen_idx:
                        pick = cand
                        break
            if pick is not None:
                add_row(pick, "risk_band_stratified")
                deficits[b] -= 1
                if bool(test.loc[pick, "has_narrative"]):
                    narr_quota_remaining -= 1
                progressed = True
            if len(chosen) >= 100:
                break
        if not progressed:
            break
    # top up if still short
    if len(chosen) < 100:
        for idx in rng.permutation(test.index.to_numpy()):
            add_row(int(idx), "risk_band_stratified")
            if len(chosen) >= 100:
                break

    rng.shuffle(chosen)
    cases: list[dict[str, Any]] = []
    for pos, (idx, reason) in enumerate(chosen):
        r = test.loc[idx]
        cid = f"demo-{pos + 1:03d}"
        text = str(r["Consumer complaint narrative"]) if bool(r["has_narrative"]) else ""
        excerpt = redact_for_demo(text, 700) if text else ""
        gk = str(r["group_key"])
        cinfo = clusters.get(gk) if bool(r["has_narrative"]) else None
        conf, reasons = confidence_band(float(r["p"]))
        y = int(r["y"])
        err = None
        if float(r["p"]) >= th and y == 0:
            err = "false_positive"
        elif float(r["p"]) < th and y == 1:
            err = "false_negative"
        tags_val = str(r["Tags"]).strip()
        tags_list = [t.strip() for t in tags_val.split(",") if t.strip()] if tags_val else []
        narr_prob = None
        if bool(r["has_narrative"]) and emb is not None:
            ei = key_to_idx.get(gk)
            if ei is not None:
                narr_prob = round(float(nh.predict_embeddings(emb[ei])[0]), 6)
        llm = None
        gold_out = gold_by_idx.get(int(idx))
        if gold_out is not None:
            llm = {
                "model": "Qwen2.5-1.5B-Instruct GGUF Q4_K_M",
                "experimental": True,
                "schema_valid": bool(gold_out.get("schema_valid")),
                "grounding": gold_out.get("grounding"),
                "extraction": gold_out.get("extraction") if gold_out.get("schema_valid") else None,
                "unsupported_fields": gold_out.get("unsupported_fields", []),
                "note": "Single-annotator rule-assisted gold protocol; spans verified exact in source text. Spans outside the 700-char demo excerpt are marked in UI.",
            }
        row = {
            "case_id": cid,
            "month": str(r["Date received"])[:7],
            "day_of_month": int(str(r["Date received"])[8:10]),
            "product": str(r["Product"]),
            "sub_product": str(r["Sub-product"]) if str(r["Sub-product"]).strip() else None,
            "issue": str(r["Issue"]),
            "sub_issue": str(r["Sub-issue"]) if str(r["Sub-issue"]).strip() else None,
            "company_group": str(r["company_group"]),
            "state": str(r["State"]) if str(r["State"]).strip() else None,
            "channel": str(r["Submitted via"]),
            "tags": tags_list,
            "narrative_available": bool(r["has_narrative"]),
            "narrative_excerpt": excerpt,
            "excerpt_redaction": {
                "max_chars": 700,
                "pii_patterns_scrubbed": ["email", "url", "ssn", "phone", "long_digit", "account"],
                "XXXX_preserved": True,
            },
            "relief_probability": round(float(r["p"]), 6),
            "risk_band": str(r["risk_band"]),
            "calibration_bin": calibration_bin(float(r["p"]), empirical_rates),
            "confidence": conf,
            "abstain_reasons": reasons,
            "threshold": round(th, 6),
            "narrative_probability": narr_prob,
            "historical_relief": y,
            "error_type": err,
            "exact_dup": bool(r["exact_dup"]),
            "near_dup_cluster_id": cinfo.get("cluster_id") if cinfo else None,
            "near_dup_cluster_size": cinfo.get("cluster_size") if cinfo else 1,
            "llm_evidence": llm,
            "inclusion_reason": reason,
            "slice_attrs": {
                "product_group": str(r["product_group"]),
                "company_group": str(r["company_group"]),
                "state_group": str(r["state_group"]),
                "tag": str(r["tag_class"]),
                "length_bin": str(r["length_bin"]),
                "redaction": str(r["redaction_flag"]),
                "month": str(r["month"]),
                "duplicate_flag": "exact_duplicate" if bool(r["exact_dup"]) else "unique",
            },
            "model_version": MODEL_VERSION,
        }
        cases.append(row)

    vintage = {
        "label": DATA_VINTAGE,
        "snapshot_bytes": 63867562,
        "snapshot_sha256": cfg["data"]["expected_sha256"],
        "rows": audit.get("snapshot", {}).get("rows"),
        "narrative_rows": audit.get("verified_counts", {}).get("narrative_rows"),
    }
    demo_cases = {
        "schema_version": "1.0",
        "generated_at": t0.isoformat(),
        "data_vintage": vintage,
        "disclaimer": DISCLAIMER,
        "model_version": MODEL_VERSION,
        "risk_band_rules": {"low": "<0.33", "medium": "[0.33, 0.66)", "high": ">=0.66"},
        "abstention_policy": {
            "abstain": "0.45 <= p <= 0.55",
            "low_confidence": "0.35 <= p < 0.45 or 0.55 < p <= 0.65",
        },
        "sample_seed": seed(),
        "n_cases": len(cases),
        "cases": cases,
    }

    def read_csv_rows(p: Path) -> list[dict[str, Any]]:
        out = []
        with p.open(encoding="utf-8", newline="") as fh:
            for row in csv.DictReader(fh):
                conv: dict[str, Any] = {}
                for k, v in row.items():
                    if v is None or v == "":
                        conv[k] = None
                    else:
                        try:
                            conv[k] = int(v)
                        except ValueError:
                            try:
                                conv[k] = float(v)
                            except ValueError:
                                if v in ("True", "False"):
                                    conv[k] = v == "True"
                                else:
                                    conv[k] = v
                out.append(conv)
        return out

    slices = {p.stem: read_csv_rows(p) for p in sorted(SLICES_DIR.glob("*.csv"))}
    curves = {p.stem: _load_json(p) for p in sorted(CURVES_DIR.glob("*.json"))}
    metrics_names = ["ml", "ai", "calibration", "bootstrap", "ablations", "gold", "duplicates"]
    metrics = {name: _load_json(METRICS_DIR / f"{name}.json") for name in metrics_names}
    ledger = _load_json(Path("licenses/ledger.json"))
    licenses_summary = (
        ledger
        if ledger
        else {
            "note": "See NOTICE.md and licenses/ledger.json (generated during docs finalization).",
        }
    )
    aggregate = {
        "schema_version": "1.0",
        "generated_at": t0.isoformat(),
        "title": "ComplaintOps Lab",
        "data_vintage": vintage,
        "disclaimer": DISCLAIMER,
        "demo_cases": len(cases),
        "demo_counts": {
            "risk_band": pd.Series([c["risk_band"] for c in cases]).value_counts().to_dict(),
            "product": pd.Series([c["product"] for c in cases]).value_counts().to_dict(),
            "narrative": int(sum(c["narrative_available"] for c in cases)),
            "llm_evidence": int(sum(c["llm_evidence"] is not None for c in cases)),
            "error_cases": int(sum(c["error_type"] is not None for c in cases)),
            "duplicate_cases": int(
                sum(c["exact_dup"] or (c["near_dup_cluster_id"] is not None) for c in cases)
            ),
        },
        "inclusion_note": "Demo is a deterministic stratified sample of held-out test-cohort rows plus gold-evidence, duplicate, and error examples; it is not a representative prevalence sample and includes redacted excerpts only.",
        "audit": {
            "snapshot": audit.get("snapshot"),
            "verified_counts": audit.get("verified_counts"),
            "length_stats": audit.get("length_stats"),
            "duplicate_analysis": audit.get("duplicate_analysis"),
            "selection_bias": audit.get("selection_bias"),
            "concentration": audit.get("concentration"),
            "redaction": audit.get("redaction"),
            "split_audit": audit.get("split_audit"),
            "all_checks_pass": audit.get("all_checks_pass"),
        },
        "metrics": metrics,
        "gates": gates,
        "slices": slices,
        "curves": curves,
        "limitations": [
            "Historical public CFPB snapshot Nov-Dec 2025; not live monitoring; no causal or legal claims.",
            "Narrative availability is non-random (13.34% overall; 10.66%-56.53% by product; money transfer 55.13%, prepaid card 56.00%); narrative models apply only to narrative-bearing cohort.",
            "G4a raw vs calibrated: MiniLM+head raw PR-AUC 0.4522 (bootstrap resample mean 0.4523), calibrated 0.4443; TF-IDF+logistic reference raw PR-AUC 0.4880 (bootstrap resample mean 0.4884; no calibrated TF-IDF artifact stored). Delta -0.0361 is the paired bootstrap resample mean on raw/uncalibrated scores.",
            "Exact duplicate excess 43.2%; chronological duplicate-group-disjoint split avoids cross-split leakage; B2 exact-hash lookup has 0% known hashes on primary test by construction.",
            "Company-aware models use company identity as an intake feature, not a public ranking; company-agnostic ablations reported.",
            "DistilBERT fine-tune not run (CPU timebox); registered fallback MiniLM embeddings + logistic head used.",
            "LLM extraction fields evaluated on a 150-200 narrative gold set with rule-assisted single-annotator labels; not used as production features (G4b not evaluated).",
            "TF-IDF baseline uses word n-grams only (char_wb omitted due CPU timebox); disclosed deviation.",
            "Demo probabilities are precomputed for redacted excerpts and should not be treated as individual predictions.",
        ],
        "non_claims": [
            "No finding or inference of company wrongdoing, unlawful discrimination, or merit of any complaint.",
            "No legal, financial, credit, or consumer advice; no automated adverse decision-making.",
            "No ranking of companies or individuals; company slices are aggregate diagnostics only.",
            "No representativeness claims for the redacted demo sample.",
        ],
        "licenses": licenses_summary,
        "attribution": "U.S. Consumer Financial Protection Bureau public complaint data (FOIA snapshot); no CFPB endorsement implied.",
    }
    DEMO_DIR.mkdir(parents=True, exist_ok=True)
    (DEMO_DIR / "cases.json").write_text(
        json.dumps(demo_cases, indent=2, ensure_ascii=True) + "\n", encoding="utf-8"
    )
    (DEMO_DIR / "aggregate.json").write_text(
        json.dumps(aggregate, indent=2, ensure_ascii=True) + "\n", encoding="utf-8"
    )
    print(
        json.dumps(
            {
                "cases": len(cases),
                "files": ["artifacts/demo/cases.json", "artifacts/demo/aggregate.json"],
                "seconds": round((dt.datetime.now(dt.UTC) - t0).total_seconds(), 1),
            },
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
