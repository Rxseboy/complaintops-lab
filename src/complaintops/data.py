"""Snapshot fetching verification and cached loading of the CFPB export."""

from __future__ import annotations

import hashlib
import json
import zipfile
from pathlib import Path
from typing import Any

import pandas as pd

from .config import (
    EXCLUDED_RESPONSES,
    NARRATIVE_COLUMN,
    NEGATIVE_RESPONSE,
    POSITIVE_RESPONSES,
    TARGET_RESPONSE_COLUMN,
    cache_dir,
    data_dir,
    load_config,
    manifest_dir,
)

ZIP_NAME = "CCDB_Export_14_November_2025_through_December_2025.zip"
CSV_NAME = "CCDB_Export_14_November_2025_through_December_2025.csv"
BASE_PARQUET = "base.parquet"

EXPECTED_COLUMNS: tuple[str, ...] = (
    "Date received",
    "Product",
    "Sub-product",
    "Issue",
    "Sub-issue",
    "Consumer complaint narrative",
    "Company public response",
    "Company",
    "State",
    "ZIP code",
    "Tags",
    "Submitted via",
    "Date sent to company",
    "Company response to consumer",
    "Timely response?",
    "Complaint ID",
)


def sha256_file(path: Path, chunk_size: int = 1 << 20) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        while True:
            chunk = fh.read(chunk_size)
            if not chunk:
                break
            h.update(chunk)
    return h.hexdigest()


def raw_zip_path() -> Path:
    return data_dir() / ZIP_NAME


def verify_snapshot(zip_path: Path | None = None) -> dict[str, Any]:
    """Verify byte size and SHA-256 against the pinned snapshot. Fail closed."""
    cfg = load_config()["data"]
    p = zip_path or raw_zip_path()
    if not p.exists():
        raise FileNotFoundError(f"Pinned snapshot missing at {p}; run scripts/fetch_assets.py")
    size = p.stat().st_size
    digest = sha256_file(p)
    if size != cfg["expected_bytes"] or digest != cfg["expected_sha256"]:
        raise ValueError(
            f"Snapshot verification failed: bytes={size} sha256={digest} "
            f"(expected bytes={cfg['expected_bytes']} sha256={cfg['expected_sha256']})"
        )
    return {"path": str(p), "bytes": size, "sha256": digest}


def ensure_csv_cached(zip_path: Path | None = None) -> Path:
    """Extract the single CSV from the pinned ZIP into the cache (not the repo)."""
    verify_snapshot(zip_path)
    p = zip_path or raw_zip_path()
    out = cache_dir() / CSV_NAME
    cfg = load_config()["data"]
    if out.exists() and out.stat().st_size == int(cfg["expected_uncompressed_bytes"]):
        return out
    with zipfile.ZipFile(p) as zf:
        names = [n for n in zf.namelist() if n.lower().endswith(".csv")]
        if len(names) != 1:
            raise ValueError(f"Expected exactly one CSV member in snapshot, found {names}")
        info = zf.getinfo(names[0])
        if info.file_size != int(cfg["expected_uncompressed_bytes"]):
            raise ValueError(
                f"Uncompressed size mismatch: {info.file_size} != {cfg['expected_uncompressed_bytes']}"
            )
        tmp = out.with_suffix(".csv.tmp")
        with zf.open(names[0]) as src, tmp.open("wb") as dst:
            while True:
                chunk = src.read(1 << 20)
                if not chunk:
                    break
                dst.write(chunk)
        tmp.replace(out)
    return out


def load_raw(columns: list[str] | None = None) -> pd.DataFrame:
    """Load the full raw snapshot as strings (no NA coercion; blanks are empty strings)."""
    csv_path = ensure_csv_cached()
    usecols: list[str] | None = columns
    df = pd.read_csv(
        csv_path,
        dtype=str,
        keep_default_na=False,
        na_filter=False,
        usecols=usecols,
        low_memory=False,
    )
    return df


def add_target(df: pd.DataFrame) -> pd.DataFrame:
    """Add target columns derived from company response (label source, never a feature)."""
    resp = df[TARGET_RESPONSE_COLUMN]
    y = pd.Series(-1, index=df.index, dtype="int8")
    y[resp == NEGATIVE_RESPONSE] = 0
    y[resp.isin(POSITIVE_RESPONSES)] = 1
    df = df.assign(y=y)
    df["excluded_response"] = resp.isin(EXCLUDED_RESPONSES)
    df["has_narrative"] = df[NARRATIVE_COLUMN].str.strip() != ""
    return df


def build_base_cache() -> Path:
    """Build the cached analysis frame (raw columns + derived split/target)."""
    from .splits import assign_splits

    cache_path = cache_dir() / BASE_PARQUET
    if cache_path.exists():
        return cache_path
    df = load_raw()
    if tuple(df.columns) != EXPECTED_COLUMNS:
        raise ValueError(f"Unexpected schema: {tuple(df.columns)}")
    df = add_target(df)
    df = assign_splits(df)
    df.to_parquet(cache_path, index=False, compression="zstd")
    return cache_path


def load_base(columns: list[str] | None = None) -> pd.DataFrame:
    """Load cached analysis frame (building it from raw snapshot if absent)."""
    p = cache_dir() / BASE_PARQUET
    if not p.exists():
        build_base_cache()
    return pd.read_parquet(p, columns=columns)


def write_manifest(payload: dict[str, Any], name: str = "novdec2025.json") -> Path:
    out = manifest_dir() / name
    with out.open("w", encoding="utf-8") as fh:
        json.dump(payload, fh, indent=2, sort_keys=True)
        fh.write("\n")
    return out
