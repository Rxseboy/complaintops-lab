"""Strict Pydantic schemas for API boundaries and extraction."""

from __future__ import annotations

import datetime as dt
import re
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from .config import EXCLUDED_POST_OUTCOME_FIELDS
from .spaneval import CATEGORIES, RELIEF_TYPES

FORBIDDEN_FIELD_KEYS = {
    "company_response_to_consumer",
    "company_response",
    "timely_response",
    "timely_response_",
    "date_sent_to_company",
    "company_public_response",
    "complaint_id",
}


class SpanItem(BaseModel):
    model_config = ConfigDict(extra="forbid")
    value: str
    span_text: str = Field(min_length=1, max_length=500)


class AmountItem(BaseModel):
    model_config = ConfigDict(extra="forbid")
    value: float
    currency: str = Field(default="USD", min_length=3, max_length=3)
    span_text: str = Field(min_length=1, max_length=500)


class Extraction(BaseModel):
    model_config = ConfigDict(extra="forbid")
    alleged_issue_summary: str = Field(default="", max_length=300)
    alleged_issue_category: Literal[CATEGORIES]  # type: ignore[valid-type]
    dates: list[SpanItem] = Field(default_factory=list, max_length=20)
    amounts: list[AmountItem] = Field(default_factory=list, max_length=20)
    companies_mentioned: list[SpanItem] = Field(default_factory=list, max_length=20)
    relief_requested: list[SpanItem] = Field(default_factory=list, max_length=20)
    chronology: list[SpanItem] = Field(default_factory=list, max_length=20)


class ScoreRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    date_received: dt.date | None = None
    product: str = Field(min_length=1, max_length=200)
    sub_product: str | None = Field(default=None, max_length=200)
    issue: str = Field(min_length=1, max_length=300)
    sub_issue: str | None = Field(default=None, max_length=300)
    company: str | None = Field(default=None, max_length=300)
    state: str | None = Field(default=None, max_length=2)
    zip_code: str | None = Field(default=None, max_length=5)
    tags: list[str] = Field(default_factory=list, max_length=10)
    submitted_via: str = Field(min_length=1, max_length=60)
    narrative: str | None = Field(default=None)

    @field_validator("state")
    @classmethod
    def _state_shape(cls, v: str | None) -> str | None:
        if v is None or v == "":
            return None
        if not re.fullmatch(r"[A-Za-z]{2}", v):
            raise ValueError("state must be a 2-letter code")
        return v.upper()

    @field_validator("zip_code")
    @classmethod
    def _zip_shape(cls, v: str | None) -> str | None:
        if v is None or v == "":
            return None
        if not re.fullmatch(r"\d{3}|\d{5}", v):
            raise ValueError("zip_code must be ZIP5 or ZIP3")
        return v

    @field_validator("narrative")
    @classmethod
    def _narr_len(cls, v: str | None) -> str | None:
        if v is not None and len(v) > 8000:
            raise ValueError("narrative exceeds 8000 characters")
        return v


class SimilarRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    narrative: str | None = Field(default=None)
    case_id: str | None = Field(default=None, pattern=r"^demo-\d{3}$")
    k: int = Field(default=5, ge=1, le=10)

    @field_validator("narrative")
    @classmethod
    def _narr_len(cls, v: str | None) -> str | None:
        if v is not None and len(v) > 8000:
            raise ValueError("narrative exceeds 8000 characters")
        return v

    @model_validator(mode="after")
    def _exactly_one(self) -> SimilarRequest:
        has_n = bool(self.narrative and self.narrative.strip())
        has_c = bool(self.case_id and self.case_id.strip())
        if has_n == has_c:
            raise ValueError("provide exactly one of narrative or case_id")
        return self


class ExtractRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    narrative: str = Field(min_length=1, max_length=8000)


def check_forbidden_keys(payload: dict[str, object]) -> list[str]:
    """Return forbidden post-outcome keys present (camelCase normalized)."""
    found: list[str] = []
    for key in payload:
        norm = key.strip().lower().replace(" ", "_").replace("-", "_")
        if norm in FORBIDDEN_FIELD_KEYS or key in EXCLUDED_POST_OUTCOME_FIELDS:
            found.append(key)
    return found


__all__ = [
    "AmountItem",
    "ExtractRequest",
    "Extraction",
    "FORBIDDEN_FIELD_KEYS",
    "RELIEF_TYPES",
    "ScoreRequest",
    "SimilarRequest",
    "SpanItem",
    "check_forbidden_keys",
]
