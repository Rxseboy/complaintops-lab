"""Train and evaluate pre-registered structured/text baselines and ML models."""

from __future__ import annotations

import argparse
import csv
import datetime as dt
import hashlib
import json
import time
from pathlib import Path
from typing import Any

import lightgbm as lgb
import numpy as np
import pandas as pd
from scipy import sparse
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.preprocessing import OneHotEncoder

from complaintops.bootstrap import bootstrap_ap_pair
from complaintops.calibration import fit_calibrators_on_validation
from complaintops.config import artifact_dir, load_config, seed
from complaintops.data import load_base
from complaintops.features import build_structured_features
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
CACHE_DIR = artifact_dir() / "cache"

CAT_COLS = [
    "Product",
    "Sub-product",
    "Issue",
    "Sub-issue",
    "State",
    "Tags",
    "Submitted via",
    "tag_class",
    "Company",
    "zip3",
]
NUM_COLS = ["day_of_month", "weekday", "month"]
FULL_COLS = CAT_COLS + NUM_COLS


def _update_json(path: Path, section: str, data: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    cur: dict[str, Any] = {}
    if path.exists():
        cur = json.loads(path.read_text(encoding="utf-8"))
    cur[section] = data
    path.write_text(json.dumps(cur, indent=2, sort_keys=True, default=str) + "\n", encoding="utf-8")


def _tiebreak(keys: pd.Series) -> np.ndarray:
    cache: dict[str, int] = {}
    out = np.empty(len(keys), dtype=np.uint64)
    for i, k in enumerate(keys.tolist()):
        v = cache.get(k)
        if v is None:
            v = int.from_bytes(hashlib.blake2b(str(k).encode("utf-8"), digest_size=8).digest(), "big")
            cache[k] = v
        out[i] = v
    return out


def _encode_all(
    feat: pd.DataFrame, train_mask: np.ndarray
) -> tuple[np.ndarray, dict[str, dict[str, int]], list[int]]:
    X = np.empty((len(feat), len(FULL_COLS)), dtype=np.float32)
    mappings: dict[str, dict[str, int]] = {}
    cat_idx: list[int] = []
    for j, col in enumerate(FULL_COLS):
        if col in CAT_COLS:
            cat_idx.append(j)
            values = feat[col].astype(str)
            train_vals = values[train_mask]
            uniq = sorted(train_vals.unique().tolist())
            mapping = {v: i for i, v in enumerate(uniq)}
            mappings[col] = mapping
            X[:, j] = values.map(mapping).fillna(-1).to_numpy(dtype=np.float32)
        else:
            X[:, j] = feat[col].to_numpy(dtype=np.float32)
    return X, mappings, cat_idx


def _lgb_model() -> lgb.LGBMClassifier:
    return lgb.LGBMClassifier(
        objective="binary",
        n_estimators=300,
        learning_rate=0.05,
        num_leaves=63,
        min_child_samples=50,
        subsample=0.9,
        subsample_freq=1,
        colsample_bytree=0.9,
        reg_lambda=1.0,
        random_state=seed(),
        n_jobs=10,
        verbose=-1,
        deterministic=True,
        force_col_wise=True,
    )


def _fit_gbdt(
    X: np.ndarray,
    cat_idx: list[int],
    y: np.ndarray,
    train_mask: np.ndarray,
    val_mask: np.ndarray,
    cols_idx: list[int],
) -> tuple[lgb.LGBMClassifier, float]:
    t0 = time.time()
    cat_here = [i for i, j in enumerate(cols_idx) if j in cat_idx]
    model = _lgb_model()
    model.fit(
        X[train_mask][:, cols_idx],
        y[train_mask],
        eval_set=[(X[val_mask][:, cols_idx], y[val_mask])],
        eval_metric="binary_logloss",
        categorical_feature=cat_here,
    )
    return model, time.time() - t0


def _fit_logistic_sparse(
    X: np.ndarray,
    cat_cols_present: list[int],
    numeric_idx: list[int],
    y: np.ndarray,
    train_mask: np.ndarray,
    val_mask: np.ndarray,
    c_grid: list[float] | None = None,
) -> tuple[LogisticRegression, OneHotEncoder, float, dict[str, Any]]:
    c_grid = c_grid or [1.0]
    ohe = OneHotEncoder(handle_unknown="ignore", min_frequency=20, sparse_output=True, dtype=np.float32)
    ohe.fit(X[train_mask][:, cat_cols_present].astype(str))
    parts_tr = [ohe.transform(X[train_mask][:, cat_cols_present].astype(str))]
    parts_val = [ohe.transform(X[val_mask][:, cat_cols_present].astype(str))]
    if numeric_idx:
        parts_tr.append(X[train_mask][:, numeric_idx])
        parts_val.append(X[val_mask][:, numeric_idx])
    A_tr = sparse.hstack(parts_tr, format="csr", dtype=np.float32)
    A_val = sparse.hstack(parts_val, format="csr", dtype=np.float32)
    best: dict[str, Any] = {"c": None, "val_pr_auc": -1.0}
    best_model: LogisticRegression | None = None
    for c in c_grid:
        t0 = time.time()
        clf = LogisticRegression(C=c, max_iter=200, solver="lbfgs", n_jobs=-1)
        clf.fit(A_tr, y[train_mask])
        pv = clf.predict_proba(A_val)[:, 1]
        ap = float(compute_metrics(y[val_mask], pv, np.arange(len(pv)), None)["pr_auc"])
        if ap > best["val_pr_auc"]:
            best = {"c": c, "val_pr_auc": ap, "fit_seconds": round(time.time() - t0, 2)}
            best_model = clf
    assert best_model is not None
    return best_model, ohe, best["val_pr_auc"], best


def _rule_predict(
    train_df: pd.DataFrame,
    target_df: pd.DataFrame,
    y_train: np.ndarray,
    alpha: float,
) -> np.ndarray:
    prior = float(y_train.mean())
    tr = pd.DataFrame(
        {"p": train_df["Product"].astype(str), "i": train_df["Issue"].astype(str), "y": y_train}
    )
    prod = tr.groupby("p", observed=True)["y"].agg(["sum", "count"])
    prod_rate = ((prod["sum"] + alpha * prior) / (prod["count"] + alpha)).to_dict()
    pi = tr.groupby(["p", "i"], observed=True)["y"].agg(["sum", "count"])
    pi_rate = ((pi["sum"] + alpha * prior) / (pi["count"] + alpha)).to_dict()
    td = pd.DataFrame({"p": target_df["Product"].astype(str), "i": target_df["Issue"].astype(str)})
    base = td["p"].map(prod_rate).fillna(prior).to_numpy(dtype=np.float64)
    pair = [pi_rate.get((p, i), np.nan) for p, i in zip(td["p"], td["i"], strict=True)]
    pair_arr = np.asarray(pair, dtype=np.float64)
    return np.where(np.isnan(pair_arr), base, pair_arr)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--skip-tfidf", action="store_true")
    parser.add_argument("--skip-gbdt", action="store_true")
    args = parser.parse_args()
    t_start = time.time()
    cfg = load_config()
    n_boot = int(cfg["evaluation"]["bootstrap_resamples"])
    b_seed = int(cfg["evaluation"]["bootstrap_seed"])
    seed_val = seed()

    audit = json.loads((METRICS_DIR / "audit.json").read_text(encoding="utf-8"))
    company_groups = audit["concentration"]["company_groups"]

    cols_needed = [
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
    df = load_base(columns=cols_needed)
    df.index = np.arange(len(df))
    tie = _tiebreak(df["group_key"])
    has_n = df["has_narrative"].to_numpy()
    y = df["y"].to_numpy()
    split = df["split"].to_numpy()
    split_tr = split == "train"
    split_va = split == "validation"
    split_te = split == "test"
    binary = y >= 0

    struct_tr = binary & split_tr
    struct_va = binary & split_va
    struct_te = binary & split_te
    narr = binary & has_n
    narr_tr = narr & split_tr
    narr_va = narr & split_va
    narr_te = narr & split_te
    print(
        f"cohorts structured tr/va/te={struct_tr.sum()}/{struct_va.sum()}/{struct_te.sum()} "
        f"narrative={narr_tr.sum()}/{narr_va.sum()}/{narr_te.sum()}",
        flush=True,
    )

    feat = build_structured_features(df, company_aware=True, include_zip=True, include_tags=True)
    X, mappings, cat_idx = _encode_all(feat, struct_tr)
    col_index = {c: i for i, c in enumerate(FULL_COLS)}
    aware_cols = list(range(len(FULL_COLS)))
    agnostic_cols = [i for i, c in enumerate(FULL_COLS) if c != "Company"]
    nozip_cols = [i for i, c in enumerate(FULL_COLS) if c != "zip3"]
    notags_cols = [i for i, c in enumerate(FULL_COLS) if c not in ("Tags", "tag_class")]

    all_metrics: dict[str, Any] = {}
    scores: dict[str, Any] = {}

    def record(
        name: str, cohort: str, p_val: np.ndarray, p_test: np.ndarray, threshold: float | None = None
    ) -> dict[str, Any]:
        vm = compute_metrics(y[val_mask_coh[cohort]], p_val, tie[val_mask_coh[cohort]], None)
        tm = compute_metrics(y[test_mask_coh[cohort]], p_test, tie[test_mask_coh[cohort]], threshold)
        scores[name] = {
            "cohort": cohort,
            "val": p_val.astype(np.float64),
            "test": p_test.astype(np.float64),
        }
        return {
            "cohort": cohort,
            "n_val": int(len(p_val)),
            "n_test": int(len(p_test)),
            "validation": vm,
            "test": tm,
        }

    val_mask_coh = {"structured": struct_va, "narrative": narr_va}
    test_mask_coh = {"structured": struct_te, "narrative": narr_te}

    # ---------------- B0 prevalence ----------------
    prev = float(y[struct_tr].mean())
    p0_val = np.full(int(struct_va.sum()), prev)
    p0_test = np.full(int(struct_te.sum()), prev)
    all_metrics["B0_prevalence"] = record("B0_prevalence", "structured", p0_val, p0_test)

    # ---------------- B1 empirical rule ----------------
    best_alpha = 10.0
    best_alpha_ap = -1.0
    for alpha in (1.0, 5.0, 10.0, 20.0, 50.0):
        pv = _rule_predict(df[struct_tr], df[struct_va], y[struct_tr], alpha)
        ap = float(compute_metrics(y[struct_va], pv, tie[struct_va], None)["pr_auc"])
        if ap > best_alpha_ap:
            best_alpha_ap = ap
            best_alpha = alpha
    p1_val = _rule_predict(df[struct_tr], df[struct_va], y[struct_tr], best_alpha)
    p1_test = _rule_predict(df[struct_tr], df[struct_te], y[struct_tr], best_alpha)
    all_metrics["B1_empirical_rule"] = record("B1_empirical_rule", "structured", p1_val, p1_test)
    all_metrics["B1_empirical_rule"]["alpha_selected_on_validation"] = best_alpha
    all_metrics["B1_empirical_rule"]["alpha_grid"] = [1.0, 5.0, 10.0, 20.0, 50.0]
    print(f"B1 alpha={best_alpha} val_ap={best_alpha_ap:.4f}", flush=True)

    # ---------------- B3 structured logistic ----------------
    numeric_idx = [col_index[c] for c in NUM_COLS]
    cat_aware_cols = [col_index[c] for c in CAT_COLS]
    cat_agnostic_cols = [col_index[c] for c in CAT_COLS if c != "Company"]
    for label, cidx, cols_list in (
        ("B3_logistic_company_aware", cat_aware_cols, aware_cols),
        ("B3_logistic_company_agnostic", cat_agnostic_cols, agnostic_cols),
    ):
        clf, ohe, val_ap, sel = _fit_logistic_sparse(
            X, cidx, numeric_idx, y, struct_tr, struct_va, c_grid=[1.0]
        )
        pv = clf.predict_proba(_transform_ohe(ohe, X[struct_va], cols_list, cidx, numeric_idx))[:, 1]
        pt = clf.predict_proba(_transform_ohe(ohe, X[struct_te], cols_list, cidx, numeric_idx))[:, 1]
        th = choose_threshold_on_validation(y[struct_va], pv)
        all_metrics[label] = record(label, "structured", pv, pt, th)
        all_metrics[label]["selection"] = sel
        print(f"{label} c={sel['c']} val_ap={val_ap:.4f}", flush=True)
        if label == "B3_logistic_company_aware":
            _update_json(METRICS_DIR / "baselines.json", label, all_metrics[label])

    # ---------------- B2 exact-hash lookup (narrative) ----------------
    tr_groups = df.loc[narr_tr, "group_key"]
    ytr_n = y[narr_tr]
    prev_n = float(ytr_n.mean())
    grp = pd.DataFrame({"g": tr_groups.to_numpy(), "y": ytr_n}).groupby("g")["y"].agg(["sum", "count"])
    hash_rate = (grp["sum"] / grp["count"]).to_dict()
    rule_va = _rule_predict(df[narr_tr], df[narr_va], ytr_n, 10.0)
    rule_te = _rule_predict(df[narr_tr], df[narr_te], ytr_n, 10.0)
    gva = df.loc[narr_va, "group_key"].map(hash_rate).to_numpy(dtype=np.float64)
    gte = df.loc[narr_te, "group_key"].map(hash_rate).to_numpy(dtype=np.float64)
    p2_val = np.where(np.isnan(gva), rule_va, gva)
    p2_test = np.where(np.isnan(gte), rule_te, gte)
    all_metrics["B2_exact_hash_lookup"] = record("B2_exact_hash_lookup", "narrative", p2_val, p2_test)
    all_metrics["B2_exact_hash_lookup"]["known_hash_share_val"] = float((~np.isnan(gva)).mean())
    all_metrics["B2_exact_hash_lookup"]["known_hash_share_test"] = float((~np.isnan(gte)).mean())
    print(
        f"B2 known hash share val/test={1 - np.isnan(gva).mean():.4f}/{1 - np.isnan(gte).mean():.4f}",
        flush=True,
    )

    # ---------------- B0/B1 narrative prevalence & rule for comparisons ----------------
    nr0_val = np.full(int(narr_va.sum()), prev_n)
    nr0_test = np.full(int(narr_te.sum()), prev_n)
    all_metrics["B0_prevalence_narrative"] = record("B0_prevalence_narrative", "narrative", nr0_val, nr0_test)
    all_metrics["B1_empirical_rule_narrative"] = record(
        "B1_empirical_rule_narrative", "narrative", rule_va, rule_te
    )

    # ---------------- M1 GBDT variants ----------------
    gbdt_models: dict[str, lgb.LGBMClassifier] = {}
    variant_specs = [
        ("M1_gbdt_company_aware", aware_cols, "structured"),
        ("M1_gbdt_company_agnostic", agnostic_cols, "structured"),
        ("M1_gbdt_nozip", nozip_cols, "structured"),
        ("M1_gbdt_notags", notags_cols, "structured"),
    ]
    for name, cols_idx, cohort in variant_specs:
        if args.skip_gbdt:
            continue
        model, secs = _fit_gbdt(X, cat_idx, y, struct_tr, struct_va, cols_idx)
        pv = np.asarray(model.predict_proba(np.asarray(X[struct_va])[:, cols_idx]))[:, 1]
        pt = np.asarray(model.predict_proba(np.asarray(X[struct_te])[:, cols_idx]))[:, 1]
        th = choose_threshold_on_validation(y[struct_va], pv)
        all_metrics[name] = record(name, cohort, pv, pt, th)
        all_metrics[name]["fit_seconds"] = round(secs, 2)
        all_metrics[name]["features"] = [FULL_COLS[i] for i in cols_idx]
        gbdt_models[name] = model
        print(f"{name} fit={secs:.1f}s val_ap={all_metrics[name]['validation']['pr_auc']:.4f}", flush=True)

    # ---------------- narrative structured GBDT (aware/agnostic) ----------------
    gbdt_narr: dict[str, lgb.LGBMClassifier] = {}
    if not args.skip_gbdt:
        for name, cols_idx in (
            ("narrative_gbdt_company_aware", aware_cols),
            ("narrative_gbdt_company_agnostic", agnostic_cols),
        ):
            model, secs = _fit_gbdt(X, cat_idx, y, narr_tr, narr_va, cols_idx)
            pv = np.asarray(model.predict_proba(np.asarray(X[narr_va])[:, cols_idx]))[:, 1]
            pt = np.asarray(model.predict_proba(np.asarray(X[narr_te])[:, cols_idx]))[:, 1]
            th = choose_threshold_on_validation(y[narr_va], pv)
            all_metrics[name] = record(name, "narrative", pv, pt, th)
            all_metrics[name]["fit_seconds"] = round(secs, 2)
            gbdt_narr[name] = model
            print(
                f"{name} fit={secs:.1f}s val_ap={all_metrics[name]['validation']['pr_auc']:.4f}", flush=True
            )

    # ---------------- B4 TF-IDF + logistic narrative + fusion ----------------
    if not args.skip_tfidf:
        narr_texts = df["Consumer complaint narrative"].astype(str)
        t0 = time.time()
        word = TfidfVectorizer(
            ngram_range=(1, 2),
            min_df=10,
            max_features=50000,
            sublinear_tf=True,
            strip_accents="unicode",
            lowercase=True,
            dtype=np.float32,
        )
        word.fit(narr_texts[narr_tr])
        X_tfidf_tr = word.transform(narr_texts[narr_tr]).astype(np.float32)
        X_tfidf_va = word.transform(narr_texts[narr_va]).astype(np.float32)
        X_tfidf_te = word.transform(narr_texts[narr_te]).astype(np.float32)
        print(
            f"tfidf shapes tr={X_tfidf_tr.shape} va={X_tfidf_va.shape} te={X_tfidf_te.shape} in {time.time() - t0:.1f}s",
            flush=True,
        )
        best_c, best_ap, best_clf = None, -1.0, None
        for c in (1.0,):
            clf = LogisticRegression(C=c, max_iter=300, solver="liblinear", dual=True)
            clf.fit(X_tfidf_tr, y[narr_tr])
            pv = clf.predict_proba(X_tfidf_va)[:, 1]
            ap = float(compute_metrics(y[narr_va], pv, tie[narr_va], None)["pr_auc"])
            if ap > best_ap:
                best_c, best_ap, best_clf = c, ap, clf
        assert best_clf is not None
        p4_val = best_clf.predict_proba(X_tfidf_va)[:, 1]
        p4_test = best_clf.predict_proba(X_tfidf_te)[:, 1]
        th4 = choose_threshold_on_validation(y[narr_va], p4_val)
        all_metrics["B4_tfidf_logistic"] = record("B4_tfidf_logistic", "narrative", p4_val, p4_test, th4)
        all_metrics["B4_tfidf_logistic"]["selection"] = {"c": best_c, "val_pr_auc": best_ap}
        all_metrics["B4_tfidf_logistic"]["features"] = {
            "word": {"ngram_range": "1-2", "min_df": 10, "max_features": 50000},
            "char_omitted_reason": "CPU timebox: char_wb(3-5) exceeded 25 min on single core; reported as deviation",
        }
        print(f"B4 tfidf+logreg c={best_c} val_ap={best_ap:.4f}", flush=True)

        # Fusion: narrative one-hot structured + TF-IDF
        ohe_n = OneHotEncoder(handle_unknown="ignore", min_frequency=20, sparse_output=True, dtype=np.float32)
        ohe_n.fit(X[narr_tr][:, cat_aware_cols].astype(str))
        S_tr = ohe_n.transform(X[narr_tr][:, cat_aware_cols].astype(str))
        S_va = ohe_n.transform(X[narr_va][:, cat_aware_cols].astype(str))
        S_te = ohe_n.transform(X[narr_te][:, cat_aware_cols].astype(str))
        num_tr = X[narr_tr][:, numeric_idx]
        num_va = X[narr_va][:, numeric_idx]
        num_te = X[narr_te][:, numeric_idx]
        F_tr = sparse.hstack([X_tfidf_tr, S_tr, num_tr], format="csr", dtype=np.float32)
        F_va = sparse.hstack([X_tfidf_va, S_va, num_va], format="csr", dtype=np.float32)
        F_te = sparse.hstack([X_tfidf_te, S_te, num_te], format="csr", dtype=np.float32)
        best_c, best_ap, best_clf = None, -1.0, None
        for c in (1.0,):
            clf = LogisticRegression(C=c, max_iter=300, solver="liblinear", dual=True)
            clf.fit(F_tr, y[narr_tr])
            pv = clf.predict_proba(F_va)[:, 1]
            ap = float(compute_metrics(y[narr_va], pv, tie[narr_va], None)["pr_auc"])
            if ap > best_ap:
                best_c, best_ap, best_clf = c, ap, clf
        assert best_clf is not None
        pf_val = best_clf.predict_proba(F_va)[:, 1]
        pf_test = best_clf.predict_proba(F_te)[:, 1]
        thf = choose_threshold_on_validation(y[narr_va], pf_val)
        all_metrics["M2_fusion_tfidf_structured_logistic"] = record(
            "M2_fusion_tfidf_structured_logistic", "narrative", pf_val, pf_test, thf
        )
        all_metrics["M2_fusion_tfidf_structured_logistic"]["selection"] = {"c": best_c, "val_pr_auc": best_ap}
        print(f"fusion c={best_c} val_ap={best_ap:.4f}", flush=True)
    else:
        best_c = None

    # ---------------- Model selection on validation only ----------------
    candidates = {
        k: v for k, v in all_metrics.items() if k.startswith(("M1_gbdt_company", "B3_logistic_company"))
    }
    best_struct_name = max(candidates, key=lambda k: candidates[k]["validation"]["pr_auc"])
    print(f"best structured (validation PR-AUC): {best_struct_name}", flush=True)
    best_struct = scores[best_struct_name]
    y_val_s = y[struct_va]
    y_test_s = y[struct_te]

    # ---------------- Calibration on validation only (G7) ----------------
    calibrator, cal_report = fit_calibrators_on_validation(y_val_s, best_struct["val"])
    p_val_cal = calibrator.transform(best_struct["val"])
    p_test_cal = calibrator.transform(best_struct["test"])
    threshold = choose_threshold_on_validation(y_val_s, p_val_cal)
    m_val_uncal = compute_metrics(y_val_s, best_struct["val"], tie[struct_va], None)
    m_val_cal = compute_metrics(y_val_s, p_val_cal, tie[struct_va], threshold)
    m_test_uncal = compute_metrics(y_test_s, best_struct["test"], tie[struct_te], None)
    m_test_cal = compute_metrics(y_test_s, p_test_cal, tie[struct_te], threshold)
    cal_report["model"] = best_struct_name
    cal_report["threshold_on_validation"] = threshold
    cal_report["validation_uncalibrated"] = m_val_uncal
    cal_report["validation_calibrated"] = m_val_cal
    cal_report["test_uncalibrated"] = m_test_uncal
    cal_report["test_calibrated"] = m_test_cal
    ece_uncal = m_test_uncal["ece_equal_width"]
    ece_cal = m_test_cal["ece_equal_width"]
    cal_report["ece_relative_reduction_vs_uncalibrated"] = (
        (ece_uncal - ece_cal) / ece_uncal if ece_uncal else None
    )
    cal_report["gate_g7"] = {
        "primary_model": best_struct_name,
        "test_ece_equal_width_calibrated": ece_cal,
        "test_ece_equal_width_uncalibrated": ece_uncal,
        "brier_skill_calibrated": m_test_cal["brier_skill"],
        "relative_selective_error_improvement_80": m_test_cal["relative_selective_error_improvement_80"],
    }

    # ---------------- bootstrap comparisons (raw p; Holm in evaluate) ----------------
    def apeval(a_name: str, b_name: str, cohort: str) -> dict[str, Any]:
        sa = scores[a_name]["test"] if isinstance(scores[a_name], dict) and "test" in scores[a_name] else None
        assert sa is not None
        tm = test_mask_coh[cohort]
        sb = scores[b_name]["test"]
        res = bootstrap_ap_pair(
            y[tm], sa, sb, df.loc[tm, "group_key"].to_numpy(), n_resamples=n_boot, seed=b_seed
        )
        res.update({"model_a": a_name, "model_b": b_name, "cohort": cohort})
        return res

    best_gbdt_name = max(
        [k for k in all_metrics if k.startswith("M1_gbdt_company")],
        key=lambda k: all_metrics[k]["validation"]["pr_auc"],
    )
    boot: dict[str, Any] = {}
    boot["g3a_best_ml_vs_prevalence"] = apeval(best_struct_name, "B0_prevalence", "structured")
    boot["g3b_best_ml_vs_rule"] = apeval(best_struct_name, "B1_empirical_rule", "structured")
    boot["exploratory_best_gbdt_vs_best_logistic"] = apeval(
        best_gbdt_name, "B3_logistic_company_aware", "structured"
    )
    if "B4_tfidf_logistic" in scores:
        boot["exploratory_tfidf_vs_prev"] = apeval(
            "B4_tfidf_logistic", "B0_prevalence_narrative", "narrative"
        )
        boot["exploratory_fusion_vs_tfidf"] = apeval(
            "M2_fusion_tfidf_structured_logistic", "B4_tfidf_logistic", "narrative"
        )
    _update_json(METRICS_DIR / "bootstrap.json", "ml", boot)

    # ---------------- curves ----------------
    curves = {
        "reliability_calibrated": reliability_curve(y_test_s, p_test_cal, 10, "equal_width"),
        "reliability_uncalibrated": reliability_curve(y_test_s, best_struct["test"], 10, "equal_width"),
        "risk_coverage_calibrated": risk_coverage_curve(y_test_s, p_test_cal),
        "pr_calibrated": pr_curve_points(y_test_s, p_test_cal),
        "roc_calibrated": roc_curve_points(y_test_s, p_test_cal),
        "pr_tfidf": pr_curve_points(y[narr_te], scores["B4_tfidf_logistic"]["test"])
        if "B4_tfidf_logistic" in scores
        else [],
    }
    _update_json(CURVES_DIR / "ml_curves.json", "primary", curves)

    # ---------------- slices primary structured model ----------------
    meta_all = make_slice_meta(df[struct_te], company_groups=company_groups)
    vc = df.loc[struct_te, "group_key"].value_counts()
    dup_flags = np.where(
        df.loc[struct_te, "group_key"].map(vc).to_numpy() > 1,
        "duplicate_share",
        "unique",
    )
    meta_all["duplicate"] = dup_flags
    slice_rows = compute_slice_table(
        meta_all,
        y_test_s,
        p_test_cal,
        df.loc[struct_te, "group_key"].to_numpy(),
        tie[struct_te],
        model=best_struct_name + "_calibrated",
        n_resamples=n_boot,
        seed=b_seed,
        min_n=int(cfg["evaluation"]["slice_min_n"]),
    )
    _write_csv(SLICES_DIR / "slices_structured_test.csv", slice_rows)

    # Narrative TF-IDF slices (best narrative non-AI available)
    if "B4_tfidf_logistic" in scores:
        meta_n = make_slice_meta(df[narr_te], company_groups=company_groups)
        vcn = df.loc[narr_te, "group_key"].value_counts()
        meta_n["duplicate"] = np.where(
            df.loc[narr_te, "group_key"].map(vcn).to_numpy() > 1, "duplicate_share", "unique"
        )
        n_rows = compute_slice_table(
            meta_n,
            y[narr_te],
            scores["B4_tfidf_logistic"]["test"],
            df.loc[narr_te, "group_key"].to_numpy(),
            tie[narr_te],
            model="B4_tfidf_logistic",
            n_resamples=n_boot,
            seed=b_seed,
            min_n=int(cfg["evaluation"]["slice_min_n"]),
        )
        _write_csv(SLICES_DIR / "slices_narrative_nonai_test.csv", n_rows)
    else:
        n_rows = []

    # Split counts CSV
    split_rows = []
    for s in ("train", "validation", "test"):
        mask_s = df["split"].to_numpy() == s
        split_rows.append(
            {
                "split": s,
                "rows": int(mask_s.sum()),
                "binary_relief_cohort": int((binary & mask_s).sum()),
                "narrative_binary_cohort": int((narr & mask_s).sum()),
                "prevalence": round(float(y[binary & mask_s].mean()), 6),
            }
        )
    _write_csv(SLICES_DIR / "split.csv", split_rows)

    # ---------------- save metrics + bundles ----------------
    for k in list(all_metrics):
        if k not in ("B0_prevalence", "B1_empirical_rule"):
            pass
    if "B0_prevalence" in all_metrics:
        all_metrics["B0_prevalence"]["narrative_companion"] = all_metrics.get("B0_prevalence_narrative")
    _update_json(METRICS_DIR / "ml.json", "models", all_metrics)
    _update_json(METRICS_DIR / "ml.json", "primary_model", best_struct_name)
    _update_json(METRICS_DIR / "ml.json", "best_gbdt", best_gbdt_name)
    _update_json(METRICS_DIR / "calibration.json", "primary", cal_report)

    # Ablations A1-A3, A8, A9 (ML-side; AI/LLM parts added by other scripts)
    abl: dict[str, Any] = {
        "A1_company_aware_vs_agnostic": {},
        "A2_ml_vs_baselines": {},
        "A3_text_vs_structured": {},
        "A8_removal": {},
        "A9_zip_tags_sensitivity": {},
    }
    for prefix in ("M1_gbdt", "B3_logistic"):
        a = all_metrics.get(f"{prefix}_company_aware", {}).get("test", {})
        g = all_metrics.get(f"{prefix}_company_agnostic", {}).get("test", {})
        if a and g:
            abl["A1_company_aware_vs_agnostic"][prefix] = {
                "aware_pr_auc": a.get("pr_auc"),
                "agnostic_pr_auc": g.get("pr_auc"),
                "delta_aware_minus_agnostic": (a.get("pr_auc") or 0) - (g.get("pr_auc") or 0),
            }
    abl["A2_ml_vs_baselines"] = {
        "prevalence_pr_auc": all_metrics["B0_prevalence"]["test"]["pr_auc"],
        "rule_pr_auc": all_metrics["B1_empirical_rule"]["test"]["pr_auc"],
        "logistic_aware_pr_auc": all_metrics.get("B3_logistic_company_aware", {})
        .get("test", {})
        .get("pr_auc"),
        "gbdt_aware_pr_auc": all_metrics.get("M1_gbdt_company_aware", {}).get("test", {}).get("pr_auc"),
        "gbdt_agnostic_pr_auc": all_metrics.get("M1_gbdt_company_agnostic", {}).get("test", {}).get("pr_auc"),
        "best_structured_validation_selected": best_struct_name,
    }
    abl["A3_text_vs_structured"] = {
        "narrative_gbdt_aware_pr_auc": all_metrics.get("narrative_gbdt_company_aware", {})
        .get("test", {})
        .get("pr_auc"),
        "narrative_gbdt_agnostic_pr_auc": all_metrics.get("narrative_gbdt_company_agnostic", {})
        .get("test", {})
        .get("pr_auc"),
        "tfidf_logistic_pr_auc": all_metrics.get("B4_tfidf_logistic", {}).get("test", {}).get("pr_auc"),
        "fusion_pr_auc": all_metrics.get("M2_fusion_tfidf_structured_logistic", {})
        .get("test", {})
        .get("pr_auc"),
    }
    for drop_name, base_name in (
        ("M1_gbdt_nozip", "M1_gbdt_company_aware"),
        ("M1_gbdt_notags", "M1_gbdt_company_aware"),
    ):
        if drop_name in all_metrics and base_name in all_metrics:
            abl["A9_zip_tags_sensitivity"][drop_name] = {
                "full_pr_auc": all_metrics[base_name]["test"]["pr_auc"],
                "variant_pr_auc": all_metrics[drop_name]["test"]["pr_auc"],
                "delta": all_metrics[drop_name]["test"]["pr_auc"] - all_metrics[base_name]["test"]["pr_auc"],
            }
    abl["A8_removal"] = {
        "structured_drop_company_delta": (
            all_metrics.get("M1_gbdt_company_agnostic", {}).get("test", {}).get("pr_auc", 0)
            - all_metrics.get("M1_gbdt_company_aware", {}).get("test", {}).get("pr_auc", 0)
        ),
        "note": "AI component removals completed by AI/LLM scripts",
    }
    _update_json(METRICS_DIR / "ablations.json", "ml", abl)

    # ---------------- save model artifacts for API / reproducibility ----------------
    MODELS_DIR.mkdir(parents=True, exist_ok=True)
    bundle: dict[str, Any] = {
        "schema_version": "1.0",
        "trained_at": dt.datetime.now(dt.UTC).isoformat(),
        "seed": seed_val,
        "primary_model": best_struct_name,
        "best_gbdt_name": best_gbdt_name,
        "feature_columns": FULL_COLS,
        "category_mappings": mappings,
        "cat_cols": CAT_COLS,
        "numeric_cols": NUM_COLS,
        "calibrator": calibrator.to_dict(),
        "threshold": threshold,
        "train_prevalence": prev,
        "rule_alpha": best_alpha,
        "company_groups": company_groups,
        "top_states": ["TX", "FL", "CA", "GA", "NY", "IL", "NC", "PA"],
        "booster_files": sorted(gbdt_models.keys()),
    }
    (MODELS_DIR / "structured_bundle.json").write_text(
        json.dumps(bundle, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    for name, model in gbdt_models.items():
        model.booster_.save_model(str(MODELS_DIR / f"{name}.txt"))
    _update_json(
        METRICS_DIR / "baselines.json",
        "all",
        {k: v for k, v in all_metrics.items() if k.startswith(("B0_", "B1_", "B2_", "B3_", "B4_"))},
    )
    print("saved structured_bundle.json + LightGBM boosters", flush=True)

    # score caches for AI script (only row indices + scores; no raw text)
    if "B4_tfidf_logistic" in scores:
        np.save(MODELS_DIR / "tfidf_val_scores.npy", scores["B4_tfidf_logistic"]["val"])
        np.save(MODELS_DIR / "tfidf_test_scores.npy", scores["B4_tfidf_logistic"]["test"])
    summary = {
        "best_structured_model": best_struct_name,
        "best_structured_val_pr_auc": all_metrics[best_struct_name]["validation"]["pr_auc"],
        "best_structured_test_pr_auc": all_metrics[best_struct_name]["test"]["pr_auc"],
        "calibrator": calibrator.kind,
        "threshold": threshold,
        "total_seconds": round(time.time() - t_start, 1),
        "scores_cached": list(scores.keys()),
    }
    (METRICS_DIR / "ml_run_summary.json").write_text(
        json.dumps(summary, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    print(json.dumps(summary, indent=2), flush=True)
    return 0


def _transform_ohe(
    ohe: OneHotEncoder,
    X: np.ndarray,
    cols_list: list[int],
    cat_cols_idx: list[int],
    numeric_idx: list[int],
) -> sparse.csr_matrix:
    cats = ohe.transform(X[:, cat_cols_idx].astype(str))
    if numeric_idx:
        return sparse.hstack([cats, X[:, numeric_idx]], format="csr", dtype=np.float32)
    return cats


def _write_csv(path: Path, rows: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if not rows:
        path.write_text("", encoding="utf-8")
        return
    with path.open("w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)


if __name__ == "__main__":
    raise SystemExit(main())
