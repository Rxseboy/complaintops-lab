"""Group-level paired bootstrap CIs and Holm correction (evaluation-plan section 5)."""

from __future__ import annotations

from typing import Any

import numpy as np


def _encode_groups(groups: np.ndarray) -> tuple[np.ndarray, int]:
    _uniq, codes = np.unique(groups, return_inverse=True)
    return codes.astype(np.int64), int(codes.max()) + 1


def _sorted_ap_segments(p: np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Precompute score-descending order and unique-score segment starts for tie-aware AP."""
    order = np.argsort(-p, kind="mergesort")
    ps = p[order]
    starts = np.flatnonzero(np.r_[True, ps[1:] != ps[:-1]])
    return order, starts, ps


def _weighted_ap(y_sorted: np.ndarray, w_sorted: np.ndarray, seg_starts: np.ndarray) -> float:
    """Average precision with tie aggregation on weights."""
    w_seg = np.add.reduceat(w_sorted, seg_starts)
    tp_seg = np.add.reduceat(w_sorted * y_sorted, seg_starts)
    total_pos = float(tp_seg.sum())
    if total_pos <= 0:
        return float("nan")
    cum_tp = np.cumsum(tp_seg)
    cum_w = np.cumsum(w_seg)
    precision = cum_tp / np.maximum(cum_w, 1e-12)
    recall = cum_tp / total_pos
    prev = np.r_[0.0, recall[:-1]]
    return float(np.sum((recall - prev) * precision))


def bootstrap_ap_pair(
    y: np.ndarray,
    p_a: np.ndarray,
    p_b: np.ndarray,
    groups: np.ndarray,
    n_resamples: int = 1000,
    seed: int = 20251231,
    alpha: float = 0.05,
) -> dict[str, Any]:
    """Paired group-level bootstrap for PR-AUC of two models and their delta (a - b)."""
    ya = np.asarray(y, dtype=np.float64)
    pa = np.asarray(p_a, dtype=np.float64)
    pb = np.asarray(p_b, dtype=np.float64)
    codes, n_groups = _encode_groups(np.asarray(groups))
    order_a, starts_a, _ = _sorted_ap_segments(pa)
    order_b, starts_b, _ = _sorted_ap_segments(pb)
    y_a = ya[order_a]
    y_b = ya[order_b]
    codes_a = codes[order_a]
    codes_b = codes[order_b]
    rng = np.random.default_rng(seed)
    aps_a = np.empty(n_resamples, dtype=np.float64)
    aps_b = np.empty(n_resamples, dtype=np.float64)
    deltas = np.empty(n_resamples, dtype=np.float64)
    for i in range(n_resamples):
        counts = np.bincount(rng.integers(0, n_groups, size=n_groups), minlength=n_groups).astype(np.float64)
        w_a = counts[codes_a]
        w_b = counts[codes_b]
        aps_a[i] = _weighted_ap(y_a, w_a, starts_a)
        aps_b[i] = _weighted_ap(y_b, w_b, starts_b)
        deltas[i] = aps_a[i] - aps_b[i]
    deltas = deltas[np.isfinite(deltas)]
    aps_a = aps_a[np.isfinite(aps_a)]
    aps_b = aps_b[np.isfinite(aps_b)]
    lo_q, hi_q = 100 * (alpha / 2), 100 * (1 - alpha / 2)
    p_le = float((np.sum(deltas <= 0) + 1) / (len(deltas) + 1))
    p_ge = float((np.sum(deltas >= 0) + 1) / (len(deltas) + 1))
    p_value = min(1.0, 2.0 * min(p_le, p_ge))
    return {
        "n_resamples": int(n_resamples),
        "seed": int(seed),
        "n_groups": int(n_groups),
        "a": {
            "pr_auc": float(np.mean(aps_a)),
            "ci_low": float(np.percentile(aps_a, lo_q)),
            "ci_high": float(np.percentile(aps_a, hi_q)),
        },
        "b": {
            "pr_auc": float(np.mean(aps_b)),
            "ci_low": float(np.percentile(aps_b, lo_q)),
            "ci_high": float(np.percentile(aps_b, hi_q)),
        },
        "delta": {
            "mean": float(np.mean(deltas)),
            "ci_low": float(np.percentile(deltas, lo_q)),
            "ci_high": float(np.percentile(deltas, hi_q)),
            "ci_excludes_zero": bool(np.percentile(deltas, lo_q) > 0 or np.percentile(deltas, hi_q) < 0),
            "p_value_two_sided": p_value,
            "share_gt_zero": float(np.mean(deltas > 0)),
        },
    }


def bootstrap_metric_ci(
    y: np.ndarray,
    p: np.ndarray,
    groups: np.ndarray,
    n_resamples: int = 1000,
    seed: int = 20251231,
    alpha: float = 0.05,
) -> dict[str, Any]:
    """Bootstrap CI for PR-AUC of one model (tie-aware weighted AP)."""
    ya = np.asarray(y, dtype=np.float64)
    pa = np.asarray(p, dtype=np.float64)
    codes, n_groups = _encode_groups(np.asarray(groups))
    order, starts, _ = _sorted_ap_segments(pa)
    y_s = ya[order]
    codes_s = codes[order]
    rng = np.random.default_rng(seed)
    vals = np.empty(n_resamples, dtype=np.float64)
    for i in range(n_resamples):
        counts = np.bincount(rng.integers(0, n_groups, size=n_groups), minlength=n_groups).astype(np.float64)
        vals[i] = _weighted_ap(y_s, counts[codes_s], starts)
    vals = vals[np.isfinite(vals)]
    lo_q, hi_q = 100 * (alpha / 2), 100 * (1 - alpha / 2)
    return {
        "n_resamples": int(n_resamples),
        "seed": int(seed),
        "ci_low": float(np.percentile(vals, lo_q)),
        "ci_high": float(np.percentile(vals, hi_q)),
        "boot_mean": float(np.mean(vals)),
    }


def holm_adjust(p_values: dict[str, float], alpha: float = 0.05) -> dict[str, dict[str, Any]]:
    """Holm-Bonferroni step-down adjustment across a named family."""
    m = len(p_values)
    items = sorted(p_values.items(), key=lambda kv: kv[1])
    out: dict[str, dict[str, Any]] = {}
    running = 0.0
    for i, (name, p) in enumerate(items):
        adj = min(1.0, (m - i) * float(p))
        running = max(running, adj)
        out[name] = {
            "p_value": float(p),
            "p_holm": float(running),
            "rank": i,
            "family_size": m,
            "alpha": alpha,
            "significant": bool(running < alpha),
        }
    return out
