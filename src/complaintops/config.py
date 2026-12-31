"""Configuration loading and path resolution for ComplaintOps Lab."""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any

import yaml

REPO_ROOT = Path(__file__).resolve().parents[2]

EXCLUDED_POST_OUTCOME_FIELDS: tuple[str, ...] = (
    "Company response to consumer",
    "Timely response?",
    "Date sent to company",
    "Company public response",
    "Complaint ID",
)

ALLOWED_INTAKE_FIELDS: tuple[str, ...] = (
    "Date received",
    "Product",
    "Sub-product",
    "Issue",
    "Sub-issue",
    "Company",
    "State",
    "ZIP code",
    "Tags",
    "Submitted via",
    "Consumer complaint narrative",
)

TARGET_RESPONSE_COLUMN = "Company response to consumer"
NARRATIVE_COLUMN = "Consumer complaint narrative"

POSITIVE_RESPONSES = ("Closed with monetary relief", "Closed with non-monetary relief")
NEGATIVE_RESPONSE = "Closed with explanation"
EXCLUDED_RESPONSES = ("Untimely response", "In progress")


def load_config(path: Path | None = None) -> dict[str, Any]:
    cfg_path = path or (REPO_ROOT / "config" / "default.yaml")
    with cfg_path.open(encoding="utf-8") as fh:
        raw: dict[str, Any] = yaml.safe_load(fh)
    return raw


def data_dir() -> Path:
    env = os.environ.get("COMPLAINTOPS_DATA_DIR")
    p = Path(env) if env else (REPO_ROOT / ".cache" / "complaintops" / "data")
    p.mkdir(parents=True, exist_ok=True)
    return p


def artifact_dir() -> Path:
    env = os.environ.get("COMPLAINTOPS_ARTIFACT_DIR")
    p = Path(env) if env else (REPO_ROOT / "artifacts")
    p.mkdir(parents=True, exist_ok=True)
    return p


def cache_dir() -> Path:
    p = artifact_dir() / "cache"
    p.mkdir(parents=True, exist_ok=True)
    return p


def manifest_dir() -> Path:
    p = REPO_ROOT / "data" / "manifests"
    p.mkdir(parents=True, exist_ok=True)
    return p


def fixture_dir() -> Path:
    p = REPO_ROOT / "data" / "fixtures"
    p.mkdir(parents=True, exist_ok=True)
    return p


def seed() -> int:
    env = os.environ.get("COMPLAINTOPS_SEED")
    return int(env) if env else int(load_config()["seed"])
