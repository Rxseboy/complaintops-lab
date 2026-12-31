"""Validation-only probability calibrators (Platt, isotonic, temperature)."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

import numpy as np
from scipy.optimize import minimize

from .metrics import ece_equal_width, logit, sigmoid


@dataclass
class Calibrator:
    kind: str
    params: dict[str, Any] = field(default_factory=dict)

    def transform(self, p: np.ndarray | list[float]) -> np.ndarray:
        pa = np.clip(np.asarray(p, dtype=np.float64), 1e-6, 1 - 1e-6)
        if self.kind == "identity":
            return pa
        if self.kind == "platt":
            return sigmoid(self.params["a"] * logit(pa) + self.params["b"])
        if self.kind == "temperature":
            return sigmoid(self.params["a"] * logit(pa) + self.params.get("b", 0.0))
        if self.kind == "isotonic":
            x = np.asarray(self.params["x"], dtype=np.float64)
            y = np.asarray(self.params["y"], dtype=np.float64)
            return np.interp(pa, x, y)
        raise ValueError(f"Unknown calibrator {self.kind}")

    def to_dict(self) -> dict[str, Any]:
        return {"kind": self.kind, "params": self.params}

    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> Calibrator:
        return cls(kind=str(d["kind"]), params=dict(d.get("params", {})))


def fit_platt(y: np.ndarray, p: np.ndarray) -> Calibrator:
    """Fit sigmoid(a*logit(p)+b) by minimizing log loss (L2-stabilized)."""
    ya = np.asarray(y, dtype=np.float64)
    z = logit(np.asarray(p, dtype=np.float64))

    def nll(theta: np.ndarray) -> float:
        a, b = float(theta[0]), float(theta[1])
        mu = np.clip(sigmoid(a * z + b), 1e-9, 1 - 1e-9)
        loss = -np.mean(ya * np.log(mu) + (1 - ya) * np.log(1 - mu))
        return float(loss + 1e-6 * (a - 1.0) ** 2)

    res = minimize(nll, np.array([1.0, 0.0]), method="L-BFGS-B", bounds=[(0.01, 20.0), (-10.0, 10.0)])
    a, b = float(res.x[0]), float(res.x[1])
    return Calibrator("platt", {"a": a, "b": b})


def fit_temperature(y: np.ndarray, p: np.ndarray) -> Calibrator:
    ya = np.asarray(y, dtype=np.float64)
    z = logit(np.asarray(p, dtype=np.float64))

    def nll(a: float) -> float:
        mu = np.clip(sigmoid(a * z), 1e-9, 1 - 1e-9)
        return float(-np.mean(ya * np.log(mu) + (1 - ya) * np.log(1 - mu)))

    res = minimize(lambda v: nll(float(v[0])), np.array([1.0]), method="L-BFGS-B", bounds=[(0.01, 20.0)])
    return Calibrator("temperature", {"a": float(res.x[0]), "b": 0.0})


def fit_isotonic(y: np.ndarray, p: np.ndarray) -> Calibrator:
    from sklearn.isotonic import IsotonicRegression

    iso = IsotonicRegression(out_of_bounds="clip", y_min=0.0, y_max=1.0)
    iso.fit(np.asarray(p, dtype=np.float64), np.asarray(y, dtype=np.float64))
    return Calibrator(
        "isotonic",
        {"x": [float(v) for v in iso.X_thresholds_], "y": [float(v) for v in iso.y_thresholds_]},
    )


def fit_calibrators_on_validation(y_val: np.ndarray, p_val: np.ndarray) -> tuple[Calibrator, dict[str, Any]]:
    """Fit candidate calibrators on validation and select by validation equal-width ECE."""
    candidates = {
        "identity": Calibrator("identity", {}),
        "platt": fit_platt(y_val, p_val),
        "temperature": fit_temperature(y_val, p_val),
        "isotonic": fit_isotonic(y_val, p_val),
    }
    report: dict[str, Any] = {}
    best_name = "identity"
    best_ece = float(ece_equal_width(y_val, p_val, 10))
    for name, cal in candidates.items():
        pv = cal.transform(p_val)
        e = float(ece_equal_width(y_val, pv, 10))
        report[name] = {"ece_equal_width_val": e, "params": cal.params if name != "isotonic" else "piecewise"}
        if e < best_ece - 1e-12:
            best_ece = e
            best_name = name
    return candidates[best_name], {
        "selected": best_name,
        "candidates": report,
        "selection_metric": "equal_width_ece_on_validation",
    }
