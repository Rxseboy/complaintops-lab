"""Chronological, narrative-hash-group-disjoint split assignment."""

from __future__ import annotations

import pandas as pd

from .normalize import narrative_hash

TRAIN_RANGE = ("2025-11-01", "2025-11-15")
VAL_RANGE = ("2025-11-16", "2025-11-30")
TEST_RANGE = ("2025-12-01", "2025-12-31")

EXPECTED_RAW_BUCKETS = {
    "2025-11-01..2025-11-15": 244131,
    "2025-11-16..2025-11-30": 252527,
    "2025-12-01..2025-12-31": 512474,
}


def raw_bucket(dates: pd.Series) -> pd.Series:
    bucket = pd.Series("invalid", index=dates.index, dtype="object")
    bucket[(dates >= TRAIN_RANGE[0]) & (dates <= TRAIN_RANGE[1])] = "train"
    bucket[(dates >= VAL_RANGE[0]) & (dates <= VAL_RANGE[1])] = "validation"
    bucket[(dates >= TEST_RANGE[0]) & (dates <= TEST_RANGE[1])] = "test"
    return bucket


def compute_group_keys(df: pd.DataFrame) -> pd.Series:
    """Group key: narrative normalized-hash group, or Complaint-ID singleton for empty narratives."""
    narrative = df["Consumer complaint narrative"].astype(str)
    has = narrative.str.strip() != ""
    keys = pd.Series("", index=df.index, dtype="object")
    if has.any():
        uniq = narrative[has].drop_duplicates()
        mapping = {text: "narr:" + narrative_hash(text) for text in uniq.tolist()}
        mapped = narrative[has].map(mapping)
        mapped = mapped.where(mapped != "narr:", "id:" + df.loc[has, "Complaint ID"].astype(str))
        keys[has] = mapped
    if (~has).any():
        keys[~has] = "id:" + df.loc[~has, "Complaint ID"].astype(str)
    return keys


def assign_splits(df: pd.DataFrame) -> pd.DataFrame:
    """Assign split by group's earliest receive date; assert zero group overlap."""
    gk = compute_group_keys(df)
    dates = df["Date received"]
    first_date = dates.groupby(gk).transform("min")
    split = raw_bucket(first_date)
    out = df.assign(group_key=gk, group_first_date=first_date, split=split)
    assert_zero_group_overlap(out)
    return out


def assert_zero_group_overlap(df: pd.DataFrame) -> dict[str, int]:
    """Assert no narrative/group key spans splits. Returns counts of overlapping groups (all zero)."""
    if not (df["split"] == "invalid").sum() == 0:
        raise AssertionError("Rows outside the frozen date ranges present")
    n_splits = df.groupby("group_key")["split"].nunique()
    overlap = int((n_splits > 1).sum())
    if overlap != 0:
        raise AssertionError(f"{overlap} groups span multiple splits")
    sets = {s: set(df.loc[df["split"] == s, "group_key"].unique()) for s in ("train", "validation", "test")}
    checks = {
        "train_validation": len(sets["train"] & sets["validation"]),
        "train_test": len(sets["train"] & sets["test"]),
        "validation_test": len(sets["validation"] & sets["test"]),
    }
    if any(checks.values()):
        raise AssertionError(f"Group overlap detected: {checks}")
    return checks


def measured_split_counts(df: pd.DataFrame) -> dict[str, dict[str, int]]:
    out: dict[str, dict[str, int]] = {}
    for s in ("train", "validation", "test"):
        sub = df[df["split"] == s]
        narr = sub[sub["has_narrative"]]
        out[s] = {
            "rows": int(len(sub)),
            "groups": int(sub["group_key"].nunique()),
            "narrative_rows": int(len(narr)),
            "narrative_groups": int(narr["group_key"].nunique()),
            "binary_labeled_rows": int((sub["y"] >= 0).sum()),
        }
    return out
