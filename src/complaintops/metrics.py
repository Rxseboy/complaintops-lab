"""Binary classification, ranking, calibration, and selective-prediction metrics.

Definitions follow docs/evaluation-plan.md section 5.
"""

from __future__ import annotations

from typing import Any

import numpy as np
from scipy.optimize import minimize_scalar
from sklearn.metrics import average_precision_score, roc_auc_score


def _as_arrays(y: Any, p: Any) -> tuple[np.ndarray, np.ndarray]:
    ya = np.asarray(y, dtype=np.int8)
    pa = np.asarray(p, dtype=np.float64)
    if ya.shape != pa.shape:
        raise ValueError("y and p must have the same shape")
    return ya, pa


def logit(p: np.ndarray | float) -> np.ndarray:
    a = np.asarray(p, dtype=np.float64)
    a = np.clip(a, 1e-6, 1 - 1e-6)
    return np.log(a / (1.0 - a))


def sigmoid(z: np.ndarray | float) -> np.ndarray:
    z = np.asarray(z, dtype=np.float64)
    out = np.where(z >= 0, 1.0 / (1.0 + np.exp(-z)), np.exp(z) / (1.0 + np.exp(z)))
    return out  # type: ignore[no-any-return]


def pr_auc(y: Any, p: Any) -> float:
    ya, pa = _as_arrays(y, p)
    return float(average_precision_score(ya, pa))


def roc_auc(y: Any, p: Any) -> float:
    ya, pa = _as_arrays(y, p)
    if len(np.unique(ya)) < 2:
        return float("nan")
    return float(roc_auc_score(ya, pa))


def stable_order(p: np.ndarray, tiebreak: np.ndarray) -> np.ndarray:
    """Indices sorted by descending score; ties broken by ascending stable hash string."""
    order = np.lexsort((tiebreak, -p))
    return order


def top_k_metrics(y: Any, p: Any, tiebreak: np.ndarray, fraction: float = 0.10) -> dict[str, float]:
    ya, pa = _as_arrays(y, p)
    n = len(ya)
    k = max(1, int(np.ceil(fraction * n)))
    order = stable_order(pa, tiebreak)
    top = ya[order[:k]]
    tp = int(top.sum())
    precision = tp / k
    total_pos = int(ya.sum())
    recall = tp / total_pos if total_pos else float("nan")
    prevalence = total_pos / n if n else float("nan")
    lift = precision / prevalence if prevalence else float("nan")
    return {
        "k": float(k),
        "top_k_fraction": fraction,
        "precision": float(precision),
        "recall": float(recall),
        "lift": float(lift),
        "tp": float(tp),
    }


def f1_at_threshold(y: Any, p: Any, threshold: float) -> dict[str, float]:
    ya, pa = _as_arrays(y, p)
    pred = (pa >= threshold).astype(np.int8)
    tp = int(((pred == 1) & (ya == 1)).sum())
    fp = int(((pred == 1) & (ya == 0)).sum())
    fn = int(((pred == 0) & (ya == 1)).sum())
    prec = tp / (tp + fp) if tp + fp else 0.0
    rec = tp / (tp + fn) if tp + fn else 0.0
    f1 = 2 * prec * rec / (prec + rec) if prec + rec else 0.0
    return {"precision": prec, "recall": rec, "f1": f1, "tp": float(tp), "fp": float(fp), "fn": float(fn)}


def ece_equal_width(y: Any, p: Any, bins: int = 10) -> float:
    ya, pa = _as_arrays(y, p)
    edges = np.linspace(0.0, 1.0, bins + 1)
    idx = np.clip(np.digitize(pa, edges[1:-1], right=False), 0, bins - 1)
    total = 0.0
    n = len(ya)
    for b in range(bins):
        m = idx == b
        nb = int(m.sum())
        if nb == 0:
            continue
        total += (nb / n) * abs(float(ya[m].mean()) - float(pa[m].mean()))
    return float(total)


def ece_equal_mass(y: Any, p: Any, bins: int = 10) -> float:
    ya, pa = _as_arrays(y, p)
    n = len(ya)
    order = np.argsort(pa, kind="mergesort")
    total = 0.0
    for b in range(bins):
        lo = int(np.floor(b * n / bins))
        hi = int(np.floor((b + 1) * n / bins))
        if hi <= lo:
            continue
        idx = order[lo:hi]
        nb = hi - lo
        total += (nb / n) * abs(float(ya[idx].mean()) - float(pa[idx].mean()))
    return float(total)


def brier(y: Any, p: Any) -> float:
    ya, pa = _as_arrays(y, p)
    return float(np.mean((pa - ya) ** 2))


def brier_skill(y: Any, p: Any, ref_prevalence: float | None = None) -> float:
    ya, pa = _as_arrays(y, p)
    ref = float(ya.mean()) if ref_prevalence is None else float(ref_prevalence)
    ref_brier = float(np.mean((ref - ya) ** 2))
    if ref_brier == 0:
        return float("nan")
    return float(1.0 - brier(ya, pa) / ref_brier)


def calibration_slope_intercept(y: Any, p: Any) -> dict[str, float]:
    """Logistic regression of y on logit(p): ideal slope=1, intercept=0."""
    ya, pa = _as_arrays(y, p)
    x = logit(pa)
    X = np.column_stack([np.ones_like(x), x])
    beta = np.array([0.0, 1.0])
    for _ in range(50):
        eta = X @ beta
        mu = sigmoid(eta)
        w = np.clip(mu * (1 - mu), 1e-9, None)
        grad = X.T @ (mu - ya)
        hess = X.T @ (X * w[:, None]) + 1e-8 * np.eye(2)
        step = np.linalg.solve(hess, grad)
        beta -= step
        if float(np.max(np.abs(step))) < 1e-8:
            break
    return {"intercept": float(beta[0]), "slope": float(beta[1])}


def selective_error_at_coverage(y: Any, p: Any, coverage: float = 0.80) -> dict[str, float]:
    """Error rate on the most-confident ceil(coverage*n) rows at threshold 0.5."""
    ya, pa = _as_arrays(y, p)
    n = len(ya)
    k = max(1, int(np.ceil(coverage * n)))
    conf = np.maximum(pa, 1.0 - pa)
    order = np.argsort(-conf, kind="mergesort")
    idx = order[:k]
    pred = (pa[idx] >= 0.5).astype(np.int8)
    err = float(np.mean(pred != ya[idx]))
    return {"coverage": float(coverage), "k": float(k), "selective_error": err}


def risk_coverage_curve(y: Any, p: Any, grid: list[float] | None = None) -> list[dict[str, float]]:
    ya, pa = _as_arrays(y, p)
    if grid is None:
        grid = [round(0.05 * i, 2) for i in range(1, 21)]
    full_pred = (pa >= 0.5).astype(np.int8)
    full_error = float(np.mean(full_pred != ya))
    out: list[dict[str, float]] = []
    for cov in grid:
        se = selective_error_at_coverage(ya, pa, cov)["selective_error"]
        out.append(
            {
                "coverage": float(cov),
                "selective_error": se,
                "relative_improvement": (full_error - se) / full_error if full_error else 0.0,
            }
        )
    return out


def reliability_curve(y: Any, p: Any, bins: int = 10, mode: str = "equal_width") -> list[dict[str, float]]:
    ya, pa = _as_arrays(y, p)
    rows: list[dict[str, float]] = []
    if mode == "equal_width":
        edges = np.linspace(0.0, 1.0, bins + 1)
        idx = np.clip(np.digitize(pa, edges[1:-1], right=False), 0, bins - 1)
        for b in range(bins):
            m = idx == b
            nb = int(m.sum())
            rows.append(
                {
                    "bin": float(b),
                    "lower": float(edges[b]),
                    "upper": float(edges[b + 1]),
                    "n": float(nb),
                    "mean_pred": float(pa[m].mean()) if nb else 0.0,
                    "frac_pos": float(ya[m].mean()) if nb else 0.0,
                }
            )
    else:
        n = len(ya)
        order = np.argsort(pa, kind="mergesort")
        for b in range(bins):
            lo = int(np.floor(b * n / bins))
            hi = int(np.floor((b + 1) * n / bins))
            nb = hi - lo
            idx = order[lo:hi]
            rows.append(
                {
                    "bin": float(b),
                    "lower": float(pa[idx].min()) if nb else 0.0,
                    "upper": float(pa[idx].max()) if nb else 0.0,
                    "n": float(nb),
                    "mean_pred": float(pa[idx].mean()) if nb else 0.0,
                    "frac_pos": float(ya[idx].mean()) if nb else 0.0,
                }
            )
    return rows


def pr_curve_points(y: Any, p: Any, max_points: int = 200) -> list[dict[str, float]]:
    ya, pa = _as_arrays(y, p)
    order = np.argsort(-pa, kind="mergesort")
    ys = ya[order]
    tp = np.cumsum(ys)
    fp = np.cumsum(1 - ys)
    total_pos = max(1, int(ys.sum()))
    precision = tp / (tp + fp)
    recall = tp / total_pos
    n = len(ys)
    step = max(1, n // max_points)
    idx = list(range(0, n, step))
    return [
        {"recall": float(recall[i]), "precision": float(precision[i]), "threshold": float(pa[order[i]])}
        for i in idx
    ]


def roc_curve_points(y: Any, p: Any, max_points: int = 200) -> list[dict[str, float]]:
    ya, pa = _as_arrays(y, p)
    order = np.argsort(-pa, kind="mergesort")
    ys = ya[order]
    tp = np.cumsum(ys)
    fp = np.cumsum(1 - ys)
    total_pos = max(1, int(ys.sum()))
    total_neg = max(1, int(len(ys) - ys.sum()))
    tpr = tp / total_pos
    fpr = fp / total_neg
    n = len(ys)
    step = max(1, n // max_points)
    idx = list(range(0, n, step))
    return [{"fpr": float(fpr[i]), "tpr": float(tpr[i]), "threshold": float(pa[order[i]])} for i in idx]


def expected_calibration_error(y: Any, p: Any) -> dict[str, float]:
    return {
        "ece_equal_width": ece_equal_width(y, p, 10),
        "ece_equal_mass": ece_equal_mass(y, p, 10),
    }


def compute_metrics(
    y: Any,
    p: Any,
    tiebreak: np.ndarray,
    threshold: float | None,
    ref_prevalence: float | None = None,
) -> dict[str, Any]:
    """Full primary metric bundle for one model on one cohort."""
    ya, pa = _as_arrays(y, p)
    out: dict[str, Any] = {
        "n": int(len(ya)),
        "positive_rate": float(ya.mean()),
        "pr_auc": pr_auc(ya, pa),
        "roc_auc": roc_auc(ya, pa),
        "brier": brier(ya, pa),
        "brier_skill": brier_skill(ya, pa, ref_prevalence),
        "ece_equal_width": ece_equal_width(ya, pa, 10),
        "ece_equal_mass": ece_equal_mass(ya, pa, 10),
        "selective_error_80": selective_error_at_coverage(ya, pa, 0.80)["selective_error"],
        "full_coverage_error": float(np.mean(((pa >= 0.5).astype(np.int8)) != ya)),
    }
    out["relative_selective_error_improvement_80"] = (
        (out["full_coverage_error"] - out["selective_error_80"]) / out["full_coverage_error"]
        if out["full_coverage_error"]
        else 0.0
    )
    out["calibration"] = calibration_slope_intercept(ya, pa)
    for frac in (0.05, 0.10, 0.20):
        tk = top_k_metrics(ya, pa, tiebreak, frac)
        suffix = f"{int(round(frac * 100))}"
        out[f"precision_at_top{suffix}"] = tk["precision"]
        out[f"recall_at_top{suffix}"] = tk["recall"]
        out[f"lift_at_top{suffix}"] = tk["lift"]
    if threshold is not None:
        out["threshold"] = float(threshold)
        out["at_threshold"] = f1_at_threshold(ya, pa, threshold)
    return out


def choose_threshold_on_validation(y: Any, p: Any) -> float:
    """Pick threshold maximizing F1 on validation over a grid (deterministic)."""
    ya, pa = _as_arrays(y, p)
    grid = np.linspace(0.05, 0.95, 181)
    best_f1 = -1.0
    best_t = 0.5
    for t in grid:
        f1 = f1_at_threshold(ya, pa, float(t))["f1"]
        if f1 > best_f1 + 1e-12:
            best_f1 = f1
            best_t = float(t)
    return best_t


def optimize_temperature(y: Any, p: Any) -> float:
    """Fit single temperature scale on logit(p): p' = sigmoid(a * logit(p))."""
    ya, pa = _as_arrays(y, p)
    z = logit(pa)
    eps = 1e-7

    def nll(a: float) -> float:
        if a <= 0.01 or a > 20.0:
            return 1e9
        mu = np.clip(sigmoid(a * z), eps, 1 - eps)
        return float(-np.mean(ya * np.log(mu) + (1 - ya) * np.log(1 - mu)))

    res = minimize_scalar(nll, bounds=(0.05, 5.0), method="bounded")
    return float(res.x)
