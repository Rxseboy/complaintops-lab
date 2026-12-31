"""Intake-only feature engineering for structured ML tracks."""

from __future__ import annotations

from typing import Any

import pandas as pd

from .config import EXCLUDED_POST_OUTCOME_FIELDS, TARGET_RESPONSE_COLUMN

STRUCTURED_CATEGORICAL = (
    "Product",
    "Sub-product",
    "Issue",
    "Sub-issue",
    "State",
    "Tags",
    "Submitted via",
)
COMPANY_COLUMN = "Company"
DATE_COLUMN = "Date received"


def classify_tag(tag_value: str) -> str:
    t = (tag_value or "").lower()
    sm = "servicemember" in t
    oa = "older american" in t
    if sm and oa:
        return "both"
    if sm:
        return "servicemember"
    if oa:
        return "older_american"
    return "none"


def _zip3(zip_value: str) -> str:
    z = str(zip_value or "").strip()
    if len(z) >= 3 and z[:3].isdigit():
        return z[:3]
    return "__MISSING__"


def build_structured_features(
    df: pd.DataFrame,
    *,
    company_aware: bool = True,
    include_zip: bool = False,
    include_tags: bool = True,
) -> pd.DataFrame:
    """Build intake-only features. Post-outcome fields are never read here."""
    forbidden = set(EXCLUDED_POST_OUTCOME_FIELDS) | {TARGET_RESPONSE_COLUMN}
    used = {DATE_COLUMN, *STRUCTURED_CATEGORICAL, "ZIP code", "Consumer opinion narrative"}
    _ = used - forbidden
    feats: dict[str, Any] = {}
    for col in STRUCTURED_CATEGORICAL:
        if col == "Tags" and not include_tags:
            continue
        s = df[col].fillna("").astype(str).str.strip().replace("", "__MISSING__")
        feats[col] = s.astype("category")
    if include_tags:
        feats["tag_class"] = df["Tags"].map(classify_tag).astype("category")
    if company_aware:
        feats[COMPANY_COLUMN] = (
            df[COMPANY_COLUMN]
            .fillna("")
            .astype(str)
            .str.strip()
            .replace("", "__MISSING__")
            .astype("category")
        )
    if include_zip:
        feats["zip3"] = df["ZIP code"].map(_zip3).astype("category")
    dates = pd.to_datetime(df[DATE_COLUMN], format="%Y-%m-%d", errors="coerce")
    feats["day_of_month"] = dates.dt.day.astype("float32")
    feats["weekday"] = dates.dt.weekday.astype("float32")
    feats["month"] = dates.dt.month.astype("float32")
    return pd.DataFrame(feats, index=df.index)


def feature_column_names(
    *, company_aware: bool, include_zip: bool = False, include_tags: bool = True
) -> list[str]:
    cols: list[str] = []
    for c in STRUCTURED_CATEGORICAL:
        if c == "Tags" and not include_tags:
            continue
        cols.append(c)
    if include_tags:
        cols.append("tag_class")
    if company_aware:
        cols.append(COMPANY_COLUMN)
    if include_zip:
        cols.append("zip3")
    cols.extend(["day_of_month", "weekday", "month"])
    return cols


def assert_no_forbidden_feature_columns(columns: list[str] | set[str]) -> None:
    lowered = {c.lower() for c in columns}
    for bad in EXCLUDED_POST_OUTCOME_FIELDS:
        if bad.lower() in lowered:
            raise AssertionError(f"Post-outcome field leaked into features: {bad}")
