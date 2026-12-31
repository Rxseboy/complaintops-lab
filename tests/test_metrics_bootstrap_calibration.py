"""Metrics, calibration, and bootstrap tests."""

from __future__ import annotations

import numpy as np
import pytest

from complaintops.bootstrap import bootstrap_ap_pair, bootstrap_metric_ci, holm_adjust
from complaintops.calibration import Calibrator, fit_calibrators_on_validation, fit_isotonic, fit_platt
from complaintops.metrics import (
    brier,
    choose_threshold_on_validation,
    ece_equal_width,
    pr_auc,
    reliability_curve,
    selective_error_at_coverage,
    top_k_metrics,
)


def test_pr_auc_and_ece_known_values():
    y = np.array([0, 0, 1, 1])
    p = np.array([0.1, 0.4, 0.35, 0.8])
    assert pr_auc(y, p) == 0.8333333333333333
    assert ece_equal_width(y, np.array([0.5, 0.5, 0.5, 0.5])) == 0.0
    assert brier(y, p) == pytest.approx(0.158125)


def test_top_k_and_selective():
    y = np.array([0, 1, 0, 1, 1])
    p = np.array([0.9, 0.8, 0.7, 0.2, 0.1])
    top = top_k_metrics(y, p, np.array(["a", "b", "c", "d", "e"]), fraction=0.4)
    assert top["k"] == 2.0 and top["recall"] == pytest.approx(1 / 3)
    sel = selective_error_at_coverage(y, p, coverage=0.6)
    assert sel["k"] == 3.0 and sel["selective_error"] == pytest.approx(2 / 3)


def test_reliability_curve_monotone_counts():
    y = np.array([0, 1, 0, 1] * 10)
    p = np.linspace(0.05, 0.95, 40)
    rows = reliability_curve(y, p, bins=10)
    assert len(rows) == 10
    assert sum(int(r["n"]) for r in rows) == 40


def test_calibration_fit_and_roundtrip_validation_only():
    rng = np.random.default_rng(20251231)
    logits = rng.normal(0, 2, 2000)
    p_raw = 1 / (1 + np.exp(-logits))
    y = (rng.random(2000) < p_raw).astype(np.int8)
    cal, diag = fit_calibrators_on_validation(y, p_raw)
    assert cal.kind in ("isotonic", "platt", "temperature")
    assert diag["selected"] == cal.kind and "candidates" in diag
    fitted = cal.transform(np.clip(p_raw, 1e-6, 1 - 1e-6))
    sel_ece = diag["candidates"][cal.kind]["ece_equal_width_val"]
    assert (
        ece_equal_width(y, fitted)
        <= max(sel_ece, diag["candidates"]["identity"]["ece_equal_width_val"]) + 1e-12
    )
    d = cal.to_dict()
    again = Calibrator.from_dict(d)
    assert np.allclose(again.transform(p_raw), cal.transform(p_raw))
    platt = fit_platt(y, p_raw)
    assert platt.kind == "platt" and set(platt.params) == {"a", "b"}
    iso = fit_isotonic(y, p_raw)
    assert iso.kind == "isotonic" and len(iso.params.get("x", [])) > 0
    assert len(iso.params.get("y", [])) == len(iso.params["x"])


def test_threshold_choice_on_validation():
    y = np.array([0, 0, 1, 1])
    p = np.array([0.2, 0.4, 0.6, 0.8])
    t = choose_threshold_on_validation(y, p)
    assert 0 < t < 1


def test_bootstrap_group_weighted_ap_and_ci():
    rng = np.random.default_rng(20251231)
    n = 400
    y = (rng.random(n) < 0.3).astype(np.int8)
    p_a = np.clip(y * 0.5 + rng.normal(0.5, 0.2, n), 0, 1)
    p_b = np.clip(y * 0.2 + rng.normal(0.5, 0.2, n), 0, 1)
    groups = rng.integers(0, 50, size=n)
    res = bootstrap_ap_pair(y, p_a, p_b, groups, n_resamples=100, seed=20251231)
    assert res["n_groups"] == 50 and res["n_resamples"] == 100
    assert np.isfinite(res["delta"]["mean"])
    assert res["delta"]["ci_low"] <= res["delta"]["mean"] <= res["delta"]["ci_high"]
    single = bootstrap_metric_ci(y, p_a, groups, n_resamples=100, seed=20251231)
    assert single["seed"] == 20251231 and np.isfinite(single["boot_mean"])


def test_holm_adjust_ordered_p_values():
    out = holm_adjust({"g3a": 0.001, "g3b": 0.01, "g4a": 0.04, "g4b": 1.0}, alpha=0.05)
    assert out["g3a"]["significant"] is True
    assert out["g3b"]["significant"] is True
    assert out["g4a"]["significant"] is False
    assert out["g4b"]["significant"] is False
    assert out["g3a"]["p_holm"] <= out["g3b"]["p_holm"] <= out["g4a"]["p_holm"]
