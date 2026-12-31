"""Regression test: G4 gate labels raw vs calibrated metrics consistently."""

from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def _load(rel: str) -> dict:
    return json.loads((ROOT / rel).read_text(encoding="utf-8"))


def test_g4_gate_reports_raw_and_calibrated_without_mixing():
    gates = _load("artifacts/gates.json")["gates"]["G4"]
    metrics = gates["measured"]["g4a"]
    ai = _load("artifacts/metrics/ai.json")["narrative_ai"]["minilm_head"]
    b4 = _load("artifacts/metrics/ml.json")["models"]["B4_tfidf_logistic"]["test"]["pr_auc"]
    boot = _load("artifacts/metrics/bootstrap.json")["ai"]["g4a_minilm_head_vs_tfidf"]
    raw = metrics["raw_uncalibrated"]
    assert abs(raw["minilm_test_pr_auc_point"] - ai["test_raw_uncalibrated"]["pr_auc"]) < 1e-12
    assert abs(raw["tfidf_test_pr_auc_point"] - b4) < 1e-12
    assert abs(raw["minilm_bootstrap_resample_mean_pr_auc"] - boot["a"]["pr_auc"]) < 1e-12
    assert abs(raw["tfidf_bootstrap_resample_mean_pr_auc"] - boot["b"]["pr_auc"]) < 1e-12
    assert abs(metrics["delta_pr_auc"] - boot["delta"]["mean"]) < 1e-12
    assert metrics["delta_pr_auc_estimator"].endswith("raw_uncalibrated")
    assert abs(metrics["calibrated"]["minilm_test_pr_auc"] - ai["test_calibrated"]["pr_auc"]) < 1e-12
    assert gates["status"] == "FAIL"
