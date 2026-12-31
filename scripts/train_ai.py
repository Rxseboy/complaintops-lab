"""Narrative AI track: MiniLM embeddings + logistic head (registered fallback for CPU-bounded transformer)."""

from __future__ import annotations

import argparse
import json
import os
import time
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression

from complaintops.bootstrap import bootstrap_ap_pair
from complaintops.calibration import fit_calibrators_on_validation
from complaintops.config import artifact_dir, load_config, seed
from complaintops.data import load_base
from complaintops.metrics import (
    choose_threshold_on_validation,
    compute_metrics,
    pr_curve_points,
    reliability_curve,
    risk_coverage_curve,
    roc_curve_points,
)
from complaintops.slicing import compute_slice_table, make_slice_meta

MODELS_DIR = artifact_dir() / "models"
METRICS_DIR = artifact_dir() / "metrics"
CURVES_DIR = artifact_dir() / "curves"
SLICES_DIR = artifact_dir() / "slices"
os.environ.setdefault("HF_HOME", str(MODELS_DIR / "hf_cache"))
EMBED_REPO = "sentence-transformers/all-MiniLM-L6-v2"
EMBED_REV = "1110a243fdf4706b3f48f1d95db1a4f5529b4d41"
TRANSFORMER_REPO = "distilbert/distilbert-base-uncased"
TRANSFORMER_REV = "12040accade4e8a0f71eabdb258fecc2e7e948be"


def _update_json(path: Path, section: str, data: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    cur: dict[str, Any] = {}
    if path.exists():
        cur = json.loads(path.read_text(encoding="utf-8"))
    if isinstance(data, dict) and section in cur and isinstance(cur[section], dict):
        cur[section].update(data)
    else:
        cur[section] = data
    path.write_text(json.dumps(cur, indent=2, sort_keys=True, default=str) + "\n", encoding="utf-8")


def _write_csv(path: Path, rows: list[dict[str, Any]]) -> None:
    import csv

    path.parent.mkdir(parents=True, exist_ok=True)
    if not rows:
        path.write_text("", encoding="utf-8")
        return
    with path.open("w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)


def _tiebreak(keys: pd.Series) -> np.ndarray:
    import hashlib

    cache: dict[str, int] = {}
    out = np.empty(len(keys), dtype=np.uint64)
    for i, k in enumerate(keys.tolist()):
        v = cache.get(k)
        if v is None:
            v = int.from_bytes(hashlib.blake2b(str(k).encode("utf-8"), digest_size=8).digest(), "big")
            cache[k] = v
        out[i] = v
    return out


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    args = parser.parse_args()
    _ = args
    cfg = load_config()
    n_boot = int(cfg["evaluation"]["bootstrap_resamples"])
    b_seed = int(cfg["evaluation"]["bootstrap_seed"])
    t0 = time.time()
    audit = json.loads((METRICS_DIR / "audit.json").read_text(encoding="utf-8"))
    company_groups = audit["concentration"]["company_groups"]

    keys = json.loads((MODELS_DIR / "embedding_minilm_keys.json").read_text(encoding="utf-8"))
    emb = np.load(MODELS_DIR / "embedding_minilm_embeddings.npy").astype(np.float32)
    key_to_idx = {k: i for i, k in enumerate(keys)}

    cols = [
        "Date received",
        "Product",
        "Issue",
        "Company",
        "State",
        "Tags",
        "Submitted via",
        "Consumer complaint narrative",
        "y",
        "has_narrative",
        "split",
        "group_key",
    ]
    df = load_base(columns=cols)
    df = df[(df["y"] >= 0) & df["has_narrative"]].reset_index(drop=True)
    y = df["y"].to_numpy()
    split = df["split"].to_numpy()
    tr = split == "train"
    va = split == "validation"
    te = split == "test"
    emb_idx = df["group_key"].map(key_to_idx).to_numpy()
    if np.isnan(emb_idx.astype(float)).any():
        raise AssertionError("missing embedding for narrative group key")
    emb_idx = emb_idx.astype(np.int64)
    tie = _tiebreak(df["group_key"])

    best_c, best_ap, head = None, -1.0, None
    selection: dict[str, Any] = {}
    for c in (0.1, 1.0, 10.0):
        clf = LogisticRegression(C=c, max_iter=500, solver="lbfgs", random_state=seed())
        clf.fit(emb[emb_idx[tr]], y[tr])
        pv = clf.predict_proba(emb[emb_idx[va]])[:, 1]
        ap = float(compute_metrics(y[va], pv, tie[va], None)["pr_auc"])
        selection[str(c)] = ap
        if ap > best_ap:
            best_c, best_ap, head = c, ap, clf
    assert head is not None
    p_val_raw = head.predict_proba(emb[emb_idx[va]])[:, 1]
    p_test_raw = head.predict_proba(emb[emb_idx[te]])[:, 1]
    calibrator, cal_report = fit_calibrators_on_validation(y[va], p_val_raw)
    p_val_cal = calibrator.transform(p_val_raw)
    p_test_cal = calibrator.transform(p_test_raw)
    threshold = choose_threshold_on_validation(y[va], p_val_cal)
    m_val = compute_metrics(y[va], p_val_cal, tie[va], threshold)
    m_test = compute_metrics(y[te], p_test_cal, tie[te], threshold)
    m_test_raw = compute_metrics(y[te], p_test_raw, tie[te], None)
    print(f"MiniLM head c={best_c} val_ap={best_ap:.4f} test_ap={m_test['pr_auc']:.4f}", flush=True)

    # G4a paired bootstrap vs TF-IDF + logistic
    tfidf_test_path = MODELS_DIR / "tfidf_test_scores.npy"
    tfidf_val_path = MODELS_DIR / "tfidf_val_scores.npy"
    boot_ai: dict[str, Any] = {}
    tfidf_metrics: dict[str, Any] = {}
    if tfidf_test_path.exists():
        p_tfidf_test = np.load(tfidf_test_path)
        p_tfidf_val = np.load(tfidf_val_path)
        tfidf_metrics = {
            "validation_pr_auc": compute_metrics(y[va], p_tfidf_val, tie[va], None)["pr_auc"],
            "test_pr_auc": compute_metrics(y[te], p_tfidf_test, tie[te], None)["pr_auc"],
        }
        res = bootstrap_ap_pair(
            y[te],
            p_test_raw,
            p_tfidf_test,
            df.loc[te, "group_key"].to_numpy(),
            n_resamples=n_boot,
            seed=b_seed,
        )
        res.update(
            {"model_a": "minilm_embeddings_plus_head", "model_b": "B4_tfidf_logistic", "cohort": "narrative"}
        )
        boot_ai["g4a_minilm_head_vs_tfidf"] = res
        print(
            f"G4a delta AP={res['delta']['mean']:.4f} CI=[{res['delta']['ci_low']:.4f},{res['delta']['ci_high']:.4f}]",
            flush=True,
        )

    # Slices narrative AI
    meta = make_slice_meta(df[te], company_groups=company_groups)
    vc = df.loc[te, "group_key"].value_counts()
    meta["duplicate"] = np.where(df.loc[te, "group_key"].map(vc).to_numpy() > 1, "duplicate_share", "unique")
    slice_rows = compute_slice_table(
        meta,
        y[te],
        p_test_cal,
        df.loc[te, "group_key"].to_numpy(),
        tie[te],
        model="minilm_embeddings_plus_head_calibrated",
        n_resamples=n_boot,
        seed=b_seed,
        min_n=int(cfg["evaluation"]["slice_min_n"]),
    )
    _write_csv(SLICES_DIR / "slices_narrative_ai_test.csv", slice_rows)

    # Secondary temporal-all December (all narrative binary rows in Dec, incl earlier-seen groups)
    dec_mask = df["Date received"].str[:7].to_numpy() == "2025-12"
    p_dec = calibrator.transform(head.predict_proba(emb[emb_idx[dec_mask]])[:, 1])
    dec_metrics = compute_metrics(y[dec_mask], p_dec, tie[dec_mask], threshold)
    dec_metrics["definition"] = "temporal_all_december narrative binary rows"
    dec_metrics["rows"] = int(dec_mask.sum())
    dec_metrics["rows_from_earlier_seen_groups"] = int((df.loc[dec_mask, "split"] != "test").sum())

    ai_report = {
        "transformer_mode": "minilm_embeddings_plus_head_fallback",
        "distilbert": {
            "id": TRANSFORMER_REPO,
            "revision": TRANSFORMER_REV,
            "license": "Apache-2.0",
            "fine_tuned": False,
            "reason": "CPU timebox; registered fallback minilm_embeddings_plus_head used; DistilBERT fine-tune not run",
        },
        "minilm_head": {
            "embedding_id": EMBED_REPO,
            "embedding_revision": EMBED_REV,
            "head": "LogisticRegression (lbfgs)",
            "c_selected_on_validation": best_c,
            "selection_val_pr_auc": selection,
            "calibrator": calibrator.to_dict(),
            "threshold_on_validation": threshold,
            "validation": m_val,
            "test_raw_uncalibrated": m_test_raw,
            "test_calibrated": m_test,
            "n_train": int(tr.sum()),
            "n_val": int(va.sum()),
            "n_test": int(te.sum()),
            "narrative_embedding_coverage": 1.0,
        },
        "tfidf_reference": tfidf_metrics,
        "secondary_temporal_all_december": dec_metrics,
    }
    _update_json(METRICS_DIR / "ai.json", "narrative_ai", ai_report)
    _update_json(METRICS_DIR / "bootstrap.json", "ai", boot_ai)

    curves = {
        "reliability_calibrated": reliability_curve(y[te], p_test_cal, 10, "equal_width"),
        "reliability_uncalibrated": reliability_curve(y[te], p_test_raw, 10, "equal_width"),
        "risk_coverage_calibrated": risk_coverage_curve(y[te], p_test_cal),
        "pr_calibrated": pr_curve_points(y[te], p_test_cal),
        "roc_calibrated": roc_curve_points(y[te], p_test_cal),
    }
    _update_json(CURVES_DIR / "ai_curves.json", "minilm_head", curves)

    abl = {
        "A4_minilm_added": {
            "minilm_head_pr_auc": m_test["pr_auc"],
            "tfidf_logistic_pr_auc": tfidf_metrics.get("test_pr_auc"),
            "narrative_structured_gbdt_pr_auc": None,
            "note": "MiniLM added on narrative cohort; comparison to TF-IDF is G4a",
        },
        "A5_transformer_contribution": {
            "mode": "minilm_embeddings_plus_head_fallback",
            "delta_vs_tfidf": (
                (m_test["pr_auc"] - tfidf_metrics["test_pr_auc"])
                if tfidf_metrics.get("test_pr_auc")
                else None
            ),
        },
        "A8_removal": {
            "remove_minilm_embedding_use_tfidf": (
                (tfidf_metrics.get("test_pr_auc") - m_test["pr_auc"])
                if tfidf_metrics.get("test_pr_auc")
                else None
            )
        },
    }
    _update_json(METRICS_DIR / "ablations.json", "ai", abl)

    bundle = {
        "schema_version": "1.0",
        "embedding_id": EMBED_REPO,
        "embedding_revision": EMBED_REV,
        "head_type": "logistic_regression",
        "head_c": best_c,
        "head_classes": [int(v) for v in head.classes_.tolist()],
        "head_coef": [float(v) for v in head.coef_[0].tolist()],
        "head_intercept": [float(v) for v in head.intercept_.tolist()],
        "n_features": int(head.n_features_in_),
        "calibrator": calibrator.to_dict(),
        "threshold": threshold,
        "train_prevalence": float(y[tr].mean()),
    }
    (MODELS_DIR / "ai_bundle.json").write_text(
        json.dumps(bundle, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    print(
        json.dumps(
            {
                "test_pr_auc": m_test["pr_auc"],
                "calibrator": calibrator.kind,
                "seconds": round(time.time() - t0, 1),
            }
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
