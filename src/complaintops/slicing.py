"""Shared slice table computation with group-bootstrap CIs."""

from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd

from .bootstrap import bootstrap_metric_ci
from .metrics import compute_metrics

SLICE_DIMENSIONS = (
    "product",
    "product_group",
    "company_group",
    "state",
    "channel",
    "tag",
    "length",
    "redaction",
    "duplicate",
    "month",
)


def make_slice_meta(
    df: pd.DataFrame,
    *,
    company_groups: dict[str, list[str]],
) -> pd.DataFrame:
    """Derive slice labels from intake columns (no labels/post-outcome fields)."""
    meta = pd.DataFrame(index=df.index)
    meta["product"] = df["Product"].astype(str)
    meta["product_group"] = np.where(
        df["Product"].str.startswith("Credit reporting"), "credit_reporting", "other"
    )
    top3 = set(company_groups.get("top3_bureaus", []))
    other10 = set(company_groups.get("other_top10", []))
    comp = df["Company"].astype(str)
    meta["company_group"] = np.where(
        comp.isin(top3), "top3_bureaus", np.where(comp.isin(other10), "other_top10", "other")
    )
    top_states = ["TX", "FL", "CA", "GA", "NY", "IL", "NC", "PA"]
    meta["state"] = np.where(df["State"].isin(top_states), df["State"], "other")
    meta["channel"] = np.where(df["Submitted via"] == "Web", "Web", "non-Web")
    tags = df["Tags"].astype(str)
    sm = tags.str.contains("Servicemember")
    oa = tags.str.contains("Older American")
    meta["tag"] = np.where(
        sm & oa, "both", np.where(sm, "servicemember", np.where(oa, "older_american", "none"))
    )
    length = df["Consumer complaint narrative"].astype(str).str.len()
    meta["length"] = np.where(
        length < 200, "<200", np.where(length < 500, "200-500", np.where(length < 1000, "500-1000", ">1000"))
    )
    meta["redaction"] = np.where(
        df["Consumer complaint narrative"].str.contains("XXXX", regex=False), "has_xxxx", "no_xxxx"
    )
    meta["month"] = df["Date received"].str[:7]
    return meta


def compute_slice_table(
    meta: pd.DataFrame,
    y: np.ndarray,
    p: np.ndarray,
    groups: np.ndarray,
    tiebreak: np.ndarray,
    *,
    model: str,
    dimensions: tuple[str, ...] = SLICE_DIMENSIONS,
    n_resamples: int = 1000,
    seed: int = 20251231,
    min_n: int = 30,
) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for dim in dimensions:
        if dim not in meta.columns:
            continue
        values = meta[dim].astype(str).to_numpy()
        for val in sorted(set(values.tolist())):
            m = values == val
            n = int(m.sum())
            if n == 0:
                continue
            ys = np.asarray(y)[m]
            ps = np.asarray(p)[m]
            base = {
                "model": model,
                "dimension": dim,
                "slice": val,
                "n": n,
                "prevalence": round(float(ys.mean()), 6),
                "suppressed": bool(n < min_n),
                "pr_auc": None,
                "ci_low": None,
                "ci_high": None,
                "precision_at_top10": None,
                "recall_at_top10": None,
                "worst_gap_note": "",
            }
            if n >= min_n and 0 < float(ys.mean()) < 1.0:
                met = compute_metrics(ys, ps, np.asarray(tiebreak)[m], threshold=None)
                ci = bootstrap_metric_ci(ys, ps, np.asarray(groups)[m], n_resamples=n_resamples, seed=seed)
                base.update(
                    {
                        "pr_auc": round(met["pr_auc"], 6),
                        "ci_low": round(ci["ci_low"], 6),
                        "ci_high": round(ci["ci_high"], 6),
                        "precision_at_top10": round(met["precision_at_top10"], 6),
                        "recall_at_top10": round(met["recall_at_top10"], 6),
                    }
                )
            rows.append(base)
    return rows
