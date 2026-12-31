"""Fixture hygiene, fetch fail-closed, and feature/inference helper tests."""

from __future__ import annotations

import json
from pathlib import Path

import pandas as pd
import pytest

from complaintops.data import verify_snapshot
from complaintops.features import (
    assert_no_forbidden_feature_columns,
    build_structured_features,
    classify_tag,
    feature_column_names,
)
from complaintops.inference import (
    calibration_bin,
    confidence_band,
    encode_features,
    intake_feature_row,
    normalize_tags,
    risk_band,
    zip3_of,
)
from complaintops.redaction import scan_excerpt_for_pii


def test_snapshot_verification_fails_closed_on_tamper_and_missing(tmp_path: Path):
    bad = tmp_path / "bad.zip"
    bad.write_bytes(b"not the pinned snapshot")
    with pytest.raises(ValueError):
        verify_snapshot(bad)
    with pytest.raises(FileNotFoundError):
        verify_snapshot(tmp_path / "missing.zip")


def test_fixture_redacted_and_hygienic():
    path = Path("data/fixtures/cfpb_complaints_fixture_redacted.csv")
    assert path.exists()
    df = pd.read_csv(path, dtype=str, keep_default_na=False)
    assert len(df) == 300
    assert "narrative_excerpt" in df.columns
    assert "Complaint ID" not in df.columns and "Consumer complaint narrative" not in df.columns
    narr = df[df["narrative_excerpt"].str.strip() != ""]
    assert len(narr) == 150
    assert int(narr["narrative_excerpt"].str.len().max()) <= 700
    for col in ("response_category", "relief"):
        assert col in df.columns
    for text in narr["narrative_excerpt"].head(60):
        counts = scan_excerpt_for_pii(text)
        assert counts["email"] == 0 and counts["ssn"] == 0 and counts["long_digit"] == 0
    assert set(df["relief"].unique()) <= {"", "0", "1"}


def test_tag_zip_and_risk_helpers():
    assert normalize_tags(["Servicemember"]) == "Servicemember"
    assert normalize_tags(["Older American", "Servicemember"]) == "Older American, Servicemember"
    assert normalize_tags([]) == ""
    assert classify_tag("Servicemember") == "servicemember"
    assert classify_tag("Older American") == "older_american"
    assert classify_tag("Older American, Servicemember") == "both"
    assert zip3_of("90210") == "902"
    assert zip3_of("12") == "__MISSING__"
    assert risk_band(0.1) == "low" and risk_band(0.5) == "medium" and risk_band(0.9) == "high"
    assert confidence_band(0.5)[0] == "abstain"
    assert confidence_band(0.2)[0] == "low"
    assert confidence_band(0.4)[0] == "normal"
    assert confidence_band(0.7)[0] == "low"
    b = calibration_bin(0.42, {4: 0.43})
    assert b["index"] == 4 and b["empirical_rate"] == 0.43
    assert "empirical_rate" not in calibration_bin(0.42)


def test_intake_features_and_encoding_no_leakage():
    df = pd.DataFrame(
        {
            "Date received": ["2025-12-05"],
            "Product": ["Credit reporting"],
            "Sub-product": [""],
            "Issue": ["Incorrect info"],
            "Sub-issue": [""],
            "State": ["tx"],
            "Tags": ["Servicemember"],
            "Submitted via": ["Web"],
            "Company": ["Example"],
            "ZIP code": ["90210"],
        }
    )
    feats = build_structured_features(df, company_aware=True, include_zip=True, include_tags=True)
    cols = list(
        build_structured_features(df, company_aware=True, include_zip=True, include_tags=True).columns
    )
    assert cols == feature_column_names(company_aware=True, include_zip=True, include_tags=True)
    assert list(feats.columns) == cols
    assert "Company response to consumer" not in cols
    assert_no_forbidden_feature_columns(cols)
    with pytest.raises(AssertionError):
        assert_no_forbidden_feature_columns(["Company response to consumer"])
    raw = intake_feature_row(
        {
            "date_received": "2025-12-05",
            "product": "Credit reporting",
            "issue": "Incorrect info",
            "state": "tx",
            "company": "Example",
            "zip_code": "90210",
            "tags": ["Servicemember"],
            "submitted_via": "Web",
        },
        ["Product", "State", "tag_class", "zip3", "month"],
    )
    assert raw == {
        "Product": "Credit reporting",
        "State": "TX",
        "tag_class": "servicemember",
        "zip3": "902",
        "month": 12.0,
    }
    mappings = {"Product": {"Credit reporting": 3}, "State": {"TX": 4}}
    enc = encode_features(raw, ["Product", "State", "month"], mappings)
    assert enc.tolist() == [[3.0, 4.0, 12.0]]
    missing = intake_feature_row(
        {"product": "Unknown", "issue": "x", "submitted_via": "Web"}, ["Product", "State", "month"]
    )
    assert missing["State"] == "__MISSING__"
    assert json.dumps(missing)  # serializable
