"""Inference helpers shared by demo exporter and API (JSON/LightGBM text artifacts only)."""

from __future__ import annotations

import datetime as dt
import json
import math
from pathlib import Path
from typing import Any

import numpy as np

from .calibration import Calibrator
from .features import classify_tag, feature_column_names

MODEL_VERSION = "complaintops-structured-gbdt-1.0.0"
NARRATIVE_MODEL_VERSION = "complaintops-minilm-head-1.0.0"
TEXT_MODEL_VERSION = MODEL_VERSION + "+narrative-minilm-head"
DATA_VINTAGE = "CFPB Consumer Complaint Database public snapshot 2025-11-01..2025-12-31"
DISCLAIMER = (
    "Historical, redacted, assistive research association only. Not a legal, credit, or merit judgment, "
    "not a prediction about any specific person or company, and not evidence of wrongdoing. No company ranking."
)
RISK_LOW_MAX = 0.33
RISK_HIGH_MIN = 0.66
ABSTAIN_LOW = 0.45
ABSTAIN_HIGH = 0.55
LOW_CONF_LOW = 0.35
LOW_CONF_HIGH = 0.65
DEFAULT_DATE = dt.date(2025, 12, 15)

BOOSTER_FEATURES: dict[str, list[str]] = {
    "M1_gbdt_company_aware": [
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
        "day_of_month",
        "weekday",
        "month",
    ],
    "M1_gbdt_company_agnostic": [
        "Product",
        "Sub-product",
        "Issue",
        "Sub-issue",
        "State",
        "Tags",
        "Submitted via",
        "tag_class",
        "zip3",
        "day_of_month",
        "weekday",
        "month",
    ],
    "M1_gbdt_nozip": [
        "Product",
        "Sub-product",
        "Issue",
        "Sub-issue",
        "State",
        "Tags",
        "Submitted via",
        "tag_class",
        "Company",
        "day_of_month",
        "weekday",
        "month",
    ],
    "M1_gbdt_notags": [
        "Product",
        "Sub-product",
        "Issue",
        "Sub-issue",
        "State",
        "Submitted via",
        "Company",
        "zip3",
        "day_of_month",
        "weekday",
        "month",
    ],
}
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


def sigmoid(x: float) -> float:
    if x >= 0:
        z = math.exp(-x)
        return 1.0 / (1.0 + z)
    z = math.exp(x)
    return z / (1.0 + z)


def risk_band(p: float) -> str:
    if p < RISK_LOW_MAX:
        return "low"
    if p < RISK_HIGH_MIN:
        return "medium"
    return "high"


def confidence_band(p: float) -> tuple[str, list[str]]:
    if ABSTAIN_LOW <= p <= ABSTAIN_HIGH:
        return "abstain", ["near_decision_boundary"]
    if p < LOW_CONF_LOW:
        return "low", ["low_risk_low_confidence"]
    if p > LOW_CONF_HIGH:
        return "low", ["high_risk_low_confidence"]
    return "normal", []


def calibration_bin(
    p: float, empirical_rates: dict[Any, float] | list[float] | None = None
) -> dict[str, Any]:
    idx = min(9, max(0, int(p * 10)))
    rate: float | None = None
    if isinstance(empirical_rates, dict):
        v = empirical_rates.get(idx, empirical_rates.get(str(idx)))
        if v is not None:
            rate = float(v)
    elif empirical_rates is not None and idx < len(empirical_rates):
        rate = float(empirical_rates[idx])
    out: dict[str, Any] = {
        "index": idx,
        "lower": idx / 10,
        "upper": (idx + 1) / 10,
        "label": f"[{idx / 10:.1f}, {(idx + 1) / 10:.1f})",
    }
    if rate is not None:
        out["empirical_rate"] = rate
    return out


def _missing(v: Any) -> str:
    if v is None:
        return "__MISSING__"
    s = str(v).strip()
    return s if s else "__MISSING__"


def normalize_tags(tags: list[str] | None) -> str:
    vals = {str(t).strip().lower() for t in (tags or []) if str(t).strip()}
    sm = any("service" in t for t in vals)
    oa = any("older" in t for t in vals)
    if sm and oa:
        return "Older American, Servicemember"
    if sm:
        return "Servicemember"
    if oa:
        return "Older American"
    return ""


def zip3_of(zip_code: str | None) -> str:
    z = str(zip_code or "").strip()
    return z[:3] if len(z) >= 3 and z[:3].isdigit() else "__MISSING__"


def intake_feature_row(payload: dict[str, Any], columns: list[str]) -> dict[str, Any]:
    """Map API/demo request fields to raw intake feature values (before encoding)."""
    tags_raw = payload.get("tags")
    tags_str = normalize_tags(tags_raw) if isinstance(tags_raw, list) else _missing(payload.get("tags"))
    d = payload.get("date_received") or payload.get("date")
    if isinstance(d, str):
        try:
            d = dt.date.fromisoformat(d[:10])
        except ValueError:
            d = None
    if not isinstance(d, dt.date):
        d = DEFAULT_DATE
    comp = payload.get("company")
    values: dict[str, Any] = {
        "Product": _missing(payload.get("product")),
        "Sub-product": _missing(payload.get("sub_product")),
        "Issue": _missing(payload.get("issue")),
        "Sub-issue": _missing(payload.get("sub_issue")),
        "State": _missing(payload.get("state")).upper() if payload.get("state") else "__MISSING__",
        "Tags": tags_str if tags_str else "__MISSING__",
        "Submitted via": _missing(payload.get("submitted_via") or payload.get("channel")),
        "tag_class": classify_tag(tags_str),
        "Company": _missing(comp),
        "zip3": zip3_of(payload.get("zip_code") or payload.get("zip3")),
        "day_of_month": float(d.day),
        "weekday": float(d.weekday()),
        "month": float(d.month),
    }
    return {c: values[c] for c in columns}


def encode_features(
    raw: dict[str, Any], columns: list[str], mappings: dict[str, dict[str, int]]
) -> np.ndarray:
    row = np.empty((1, len(columns)), dtype=np.float32)
    for j, col in enumerate(columns):
        if col in mappings:
            v = str(raw.get(col, "__MISSING__"))
            row[0, j] = float(mappings[col].get(v, -1))
        else:
            row[0, j] = float(raw.get(col, 0.0))
    return row


class StructuredScorer:
    """Primary structured GBDT + validation-only calibrator, loaded from JSON + LightGBM text."""

    def __init__(self, models_dir: Path) -> None:
        import lightgbm as lgb

        bundle_path = models_dir / "structured_bundle.json"
        if not bundle_path.exists():
            raise FileNotFoundError(f"Missing {bundle_path}")
        self.bundle = json.loads(bundle_path.read_text(encoding="utf-8"))
        self.mappings: dict[str, dict[str, int]] = self.bundle["category_mappings"]
        self.calibrator = Calibrator.from_dict(self.bundle["calibrator"])
        self.threshold = float(self.bundle["threshold"])
        primary = str(self.bundle.get("primary_model", "M1_gbdt_company_aware"))
        self.primary_model = primary
        if primary in BOOSTER_FEATURES:
            self.columns = BOOSTER_FEATURES[primary]
        else:
            self.columns = self.bundle["feature_columns"]
        booster_file = models_dir / f"{primary}.txt"
        if not booster_file.exists():
            booster_file = models_dir / "M1_gbdt_company_aware.txt"
            self.primary_model = "M1_gbdt_company_aware"
            self.columns = BOOSTER_FEATURES["M1_gbdt_company_aware"]
        self.booster = lgb.Booster(model_file=str(booster_file))
        if self.booster.num_feature() != len(self.columns):
            raise ValueError(
                f"Booster feature count {self.booster.num_feature()} != {len(self.columns)} for {self.primary_model}"
            )
        self.model_version = MODEL_VERSION
        self.company_aware = "Company" in self.columns

    def predict_raw(self, feature_df_or_rows: Any) -> np.ndarray:
        """Predict on raw matrix (n, len(self.columns)) already encoded in self.columns order."""
        return np.asarray(
            self.booster.predict(np.asarray(feature_df_or_rows, dtype=np.float32)), dtype=np.float64
        )

    def score(self, raw: dict[str, Any]) -> dict[str, Any]:
        enc = encode_features(raw, self.columns, self.mappings)
        p_cal = float(self.calibrator.transform(self.predict_raw(enc))[0])
        conf, reasons = confidence_band(p_cal)
        return {
            "relief_probability": round(p_cal, 6),
            "risk_band": risk_band(p_cal),
            "calibration_bin": calibration_bin(p_cal),
            "confidence": conf,
            "abstain_reasons": reasons,
            "threshold": round(self.threshold, 6),
        }


class NarrativeHeadScorer:
    """MiniLM embedding + logistic head + validation-only calibrator from JSON (no pickle)."""

    def __init__(self, models_dir: Path) -> None:
        path = models_dir / "ai_bundle.json"
        if not path.exists():
            raise FileNotFoundError(f"Missing {path}")
        self.bundle = json.loads(path.read_text(encoding="utf-8"))
        self.coef = np.asarray(self.bundle["head_coef"], dtype=np.float64)
        self.intercept = float(self.bundle["head_intercept"][0])
        self.calibrator = Calibrator.from_dict(self.bundle["calibrator"])
        self.threshold = float(self.bundle["threshold"])
        self.embedding_id = str(self.bundle["embedding_id"])
        self.embedding_revision = str(self.bundle["embedding_revision"])
        self.model_version = NARRATIVE_MODEL_VERSION

    def predict_embeddings(self, embeddings: np.ndarray) -> np.ndarray:
        e = np.asarray(embeddings, dtype=np.float64)
        if e.ndim == 1:
            e = e.reshape(1, -1)
        raw = 1.0 / (1.0 + np.exp(-(e @ self.coef + self.intercept)))
        return np.asarray(self.calibrator.transform(raw), dtype=np.float64)

    def score_embeddings(self, embeddings: np.ndarray) -> dict[str, Any]:
        p = float(self.predict_embeddings(embeddings)[0])
        return {
            "narrative_probability": round(p, 6),
            "narrative_risk_band": risk_band(p),
            "calibration_bin": calibration_bin(p),
            "confidence": confidence_band(p)[0],
            "abstain_reasons": confidence_band(p)[1],
            "threshold": round(self.threshold, 6),
        }


__all__ = [
    "ABSTAIN_HIGH",
    "ABSTAIN_LOW",
    "BOOSTER_FEATURES",
    "DISCLAIMER",
    "DATA_VINTAGE",
    "MODEL_VERSION",
    "NARRATIVE_MODEL_VERSION",
    "NarrativeHeadScorer",
    "StructuredScorer",
    "TEXT_MODEL_VERSION",
    "feature_column_names",
]
