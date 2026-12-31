"""Normalization, hashing, and zero-overlap split tests."""

from __future__ import annotations

import pandas as pd
import pytest

from complaintops.normalize import narrative_hash, normalize_narrative, normalize_ws, sha256_text
from complaintops.splits import (
    EXPECTED_RAW_BUCKETS,
    TEST_RANGE,
    TRAIN_RANGE,
    VAL_RANGE,
    assert_zero_group_overlap,
    assign_splits,
    compute_group_keys,
    raw_bucket,
)


def test_normalize_narrative_nfkc_case_whitespace():
    assert normalize_narrative("  I DISPUTED   a report. ") == "i disputed a report."
    assert normalize_narrative("ＣＡＦＥ café") == "cafe café"
    assert normalize_ws("\n\tX  Y\n") == "X Y"


def test_narrative_hash_stable_and_normalized():
    h1 = narrative_hash("I DISPUTED a report.")
    h2 = narrative_hash(" i disputed  a report. ")
    assert h1 == h2 == sha256_text("i disputed a report.")
    assert narrative_hash("") == ""


def test_raw_bucket_frozen_ranges(sample_df: pd.DataFrame):
    dates = pd.Series(
        ["2025-11-01", "2025-11-15", "2025-11-16", "2025-11-30", "2025-12-01", "2025-12-31", "2025-10-31"]
    )
    b = raw_bucket(dates).tolist()
    assert b == ["train", "train", "validation", "validation", "test", "test", "invalid"]
    assert EXPECTED_RAW_BUCKETS["2025-11-01..2025-11-15"] > 0
    assert TRAIN_RANGE == ("2025-11-01", "2025-11-15")
    assert VAL_RANGE == ("2025-11-16", "2025-11-30")
    assert TEST_RANGE == ("2025-12-01", "2025-12-31")


def test_group_keys_and_zero_overlap(sample_df: pd.DataFrame):
    df = assign_splits(sample_df)
    keys = compute_group_keys(sample_df)
    assert keys[0] == keys[1]
    assert keys[2].startswith("narr:")
    assert keys[3].startswith("id:")
    checks = assert_zero_group_overlap(df)
    assert checks == {"train_validation": 0, "train_test": 0, "validation_test": 0}
    counts = df.groupby("split").size().to_dict()
    assert counts["train"] == 3 and counts.get("validation", 0) == 0 and counts["test"] == 1


def test_group_spanning_dates_stays_in_earliest_split():
    rows = [
        {
            "Complaint ID": "9",
            "Date received": "2025-11-10",
            "Consumer complaint narrative": "same text",
            "y": 1,
            "has_narrative": True,
        },
        {
            "Complaint ID": "10",
            "Date received": "2025-12-05",
            "Consumer complaint narrative": "same text",
            "y": 1,
            "has_narrative": True,
        },
    ]
    df = assign_splits(pd.DataFrame(rows))
    assert set(df["split"]) == {"train"}
    assert df["group_key"].nunique() == 1


def test_zero_overlap_assertion_detects_forced_overlap():
    df = pd.DataFrame(
        {
            "group_key": ["g1", "g1"],
            "split": ["train", "test"],
            "has_narrative": [True, True],
            "y": [1, 1],
        }
    )
    with pytest.raises(AssertionError):
        assert_zero_group_overlap(df)
