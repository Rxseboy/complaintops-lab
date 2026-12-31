"""Shared pytest fixtures for ComplaintOps Lab tests."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pandas as pd
import pytest


@pytest.fixture
def sample_df() -> pd.DataFrame:
    rows = [
        {
            "Complaint ID": "1",
            "Date received": "2025-11-10",
            "Consumer complaint narrative": "I disputed a credit report error with the bureau.",
            "y": 1,
            "has_narrative": True,
        },
        {
            "Complaint ID": "2",
            "Date received": "2025-11-20",
            "Consumer complaint narrative": "  I DISPUTED a CREDIT report error with the bureau.  ",
            "y": 1,
            "has_narrative": True,
        },
        {
            "Complaint ID": "3",
            "Date received": "2025-12-05",
            "Consumer complaint narrative": "Bank refused to reverse an overdraft fee.",
            "y": 0,
            "has_narrative": True,
        },
        {
            "Complaint ID": "4",
            "Date received": "2025-11-12",
            "Consumer complaint narrative": "",
            "y": 0,
            "has_narrative": False,
        },
    ]
    return pd.DataFrame(rows)


@pytest.fixture
def api_app(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setenv("COMPLAINTOPS_ARTIFACT_DIR", str(tmp_path))
    monkeypatch.delenv("COMPLAINTOPS_PRELOAD", raising=False)
    from complaintops.api.app import create_app

    return create_app()


@pytest.fixture(scope="session")
def real_artifacts_ready() -> dict[str, Any]:
    root = Path("artifacts/models")
    required = [
        root / "structured_bundle.json",
        root / "ai_bundle.json",
        root / "embedding_minilm_embeddings.npy",
        root / "embedding_minilm_keys.json",
        root / "gguf/qwen2.5-1.5b-instruct-q4_k_m.gguf",
        Path("artifacts/demo/cases.json"),
        Path("artifacts/demo/aggregate.json"),
    ]
    missing = [str(p) for p in required if not p.exists() or p.stat().st_size <= 0]
    if missing:
        pytest.skip("artifacts not built yet: " + ",".join(missing))
    return {"root": root, "missing": []}


@pytest.fixture(scope="session")
def real_app(real_artifacts_ready):
    from complaintops.api.app import create_app

    return create_app()
