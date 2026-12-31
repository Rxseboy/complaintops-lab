"""API contract tests: envelopes, middleware, limits, scoring, similarity, extraction."""

from __future__ import annotations

import io
import json
import logging
from typing import Any

import pytest
from fastapi.testclient import TestClient

VALID_EXTRACTION = {
    "alleged_issue_summary": "fee dispute",
    "alleged_issue_category": "other",
    "dates": [],
    "amounts": [],
    "companies_mentioned": [],
    "relief_requested": [],
    "chronology": [],
}


class FakeLlama:
    def __init__(self, n_tokens: int = 3, content: str = "not json") -> None:
        self.n_tokens = n_tokens
        self.content = content
        self.calls = 0

    def tokenize(self, text: bytes, add_bos: bool = False) -> list[int]:
        return [1] * self.n_tokens

    def create_chat_completion(self, **kwargs: Any) -> dict[str, Any]:
        self.calls += 1
        return {"choices": [{"message": {"content": self.content}}]}


def test_degraded_health_and_error_envelope(api_app: Any):
    with TestClient(api_app, raise_server_exceptions=False) as client:
        r = client.get("/health")
        assert r.status_code == 503
        assert r.json()["status"] == "degraded"
        assert r.headers["x-request-id"].startswith("req-")
        assert r.headers["x-content-type-options"] == "nosniff"
        assert r.headers["x-frame-options"] == "DENY"
        assert r.headers["referrer-policy"] == "no-referrer"
        assert str(api_app.state.lab.root) not in r.text

        r2 = client.get("/complaints")
        assert r2.status_code == 503
        body = r2.json()
        assert body["error"]["code"] == "artifacts_unavailable"
        assert body["error"]["request_id"] == r2.headers["x-request-id"]

        r3 = client.get("/does-not-exist")
        assert r3.status_code == 404
        assert r3.json()["error"]["code"] == "not_found"
        assert r3.json()["error"]["request_id"]

        r4 = client.post("/health")
        assert r4.status_code == 405
        assert "error" in r4.json()


def test_validation_json_body_cap_forbidden_and_cors(api_app: Any):
    with TestClient(api_app, raise_server_exceptions=False) as client:
        r = client.post("/score", content="{", headers={"Content-Type": "application/json"})
        assert r.status_code == 400
        assert r.json()["error"]["code"] == "invalid_json"

        r2 = client.post(
            "/score", json={"product": "x", "issue": "y", "submitted_via": "Web", "outcome": "bad"}
        )
        assert r2.status_code == 422
        assert r2.json()["error"]["code"] == "forbidden_field"

        r3 = client.post(
            "/score", json={"product": "x", "issue": "y", "submitted_via": "Web", "zip_code": "123-45"}
        )
        assert r3.status_code == 422
        assert r3.json()["error"]["code"] == "validation_error"

        r4 = client.post(
            "/score",
            json={"product": "x", "issue": "y", "submitted_via": "Web", "date_received": "2025-13-40"},
        )
        assert r4.status_code == 422

        r5 = client.post("/score", content="x" * 70_000, headers={"Content-Type": "application/json"})
        assert r5.status_code == 413
        assert r5.json()["error"]["code"] == "request_too_large"

        r6 = client.post(
            "/score", json={"product": "x", "issue": "y", "submitted_via": "Web", "narrative": "a" * 8001}
        )
        assert r6.status_code == 422

        c_ok = client.options(
            "/score",
            headers={
                "Origin": "http://localhost:8080",
                "Access-Control-Request-Method": "POST",
                "Access-Control-Request-Headers": "Content-Type",
            },
        )
        assert c_ok.status_code == 200
        assert c_ok.headers.get("access-control-allow-origin") == "http://localhost:8080"
        c_bad = client.get("/health", headers={"Origin": "http://evil.example"})
        assert "access-control-allow-origin" not in c_bad.headers


def test_rate_limit_returns_429_with_retry_after(api_app: Any):
    with TestClient(api_app, raise_server_exceptions=False) as client:
        statuses = []
        for _ in range(6):
            rr = client.post("/extract", json={"narrative": "A short complaint narrative about a fee."})
            statuses.append(rr.status_code)
        assert statuses[:5] == [503] * 5
        assert statuses[5] == 429
        rr6 = client.post("/extract", json={"narrative": "A short complaint narrative about a fee."})
        assert rr6.status_code == 429
        assert rr6.json()["error"]["code"] == "rate_limit_exceeded"
        assert int(rr6.headers["retry-after"]) >= 1


def test_extract_rejects_overlong_characters(real_app: Any):
    with TestClient(real_app, raise_server_exceptions=False) as client:
        r = client.post("/extract", json={"narrative": "a" * 8001})
        assert r.status_code == 422
        assert r.json()["error"]["code"] == "validation_error"


def test_extract_token_cap_schema_invalid_and_valid(real_app: Any, monkeypatch: pytest.MonkeyPatch):
    state = real_app.state.lab
    with TestClient(real_app, raise_server_exceptions=False) as client:
        fake = FakeLlama(n_tokens=1600)
        monkeypatch.setattr(state, "_llm", fake)
        r = client.post("/extract", json={"narrative": "I was charged an unexpected fee."})
        assert r.status_code == 422
        assert r.json()["error"]["code"] == "token_limit_exceeded"

        invalid = FakeLlama(n_tokens=5, content="not json at all")
        monkeypatch.setattr(state, "_llm", invalid)
        r2 = client.post("/extract", json={"narrative": "I was charged an unexpected fee."})
        assert r2.status_code == 200
        b2 = r2.json()
        assert b2["schema_valid"] is False and b2["error_code"] == "schema_invalid"
        assert b2["extraction"] is None and b2["unsupported_fields"] == []
        assert b2["experimental"] is True and b2["model"]["id"] == "Qwen/Qwen2.5-1.5B-Instruct"
        assert invalid.calls == 2

        good = FakeLlama(n_tokens=5, content=json.dumps(VALID_EXTRACTION))
        monkeypatch.setattr(state, "_llm", good)
        r3 = client.post("/extract", json={"narrative": "I was charged an unexpected fee."})
        assert r3.status_code == 200
        b3 = r3.json()
        assert b3["schema_valid"] is True and b3["extraction"]["alleged_issue_summary"] == "fee dispute"
        assert b3["grounding"] == {
            "fields_total": 0,
            "grounded": 0,
            "ungrounded": 0,
            "span_grounding_rate": 1.0,
        }
        assert b3["latency_ms"] >= 0 and b3["request_id"].startswith("req-")


def test_real_health_model_info_complaints_score_similar_metrics_audit(real_app: Any):
    state = real_app.state.lab
    with TestClient(real_app, raise_server_exceptions=False) as client:
        h = client.get("/health")
        assert h.status_code == 200, h.text
        hb = h.json()
        assert hb["status"] == "ok" and hb["offline"] is True
        assert hb["model_versions"]["structured"] == "complaintops-structured-gbdt-1.0.0"
        assert hb["models"]["extractor"]["revision"] == "91cad51170dc346986eccefdc2dd33a9da36ead9"
        assert "structured_bundle.json" in hb["artifacts"]
        assert "gguf/qwen2.5-1.5b-instruct-q4_k_m.gguf" in hb["artifacts"]

        mi = client.get("/model-info")
        assert mi.status_code == 200
        mb = mi.json()
        verif = json.loads((state.metrics / "verification.json").read_text(encoding="utf-8"))
        extractor = mb["model_card"]["extractor"]
        assert extractor["availability"] == "experimental_unavailable_current_cpu_docker"
        assert f"measured p95 {verif['extract_p95_seconds']:.2f} s" in extractor["availability_note"]
        assert "G8 remains PARTIAL" in extractor["availability_note"]
        for k in (
            "model_card",
            "data_card_summary",
            "licenses",
            "training_split_summary",
            "evaluation_summary",
            "limitations",
            "non_claims",
            "feature_exclusions",
            "data_vintage",
        ):
            assert k in mb

        c = client.get("/complaints", params={"limit": 1})
        assert c.status_code == 200
        cb = c.json()
        assert 80 <= cb["total"] <= 120 and len(cb["items"]) == 1
        assert cb["items"][0]["duplicate_flag"] in ("exact", "near", "none")
        first = cb["items"][0]
        cid = first["case_id"]
        d = client.get(f"/complaint/{cid}")
        assert d.status_code == 200
        db = d.json()
        assert db["case_id"] == cid and "disclaimer" in db and "data_vintage" in db
        assert client.get("/complaint/demo-999").status_code == 404
        assert client.get("/complaint/not-an-id").status_code == 404

        assert client.get("/complaints", params={"limit": 51}).status_code == 422
        assert client.get("/complaints", params={"offset": 120, "limit": 1}).status_code == 422
        assert client.get("/complaints", params={"duplicate": "weird"}).status_code == 422
        f = client.get("/complaints", params={"product": first["product"], "limit": 5})
        assert f.status_code == 200
        assert all(i["product"] == first["product"] for i in f.json()["items"])

        bundle = json.loads((state.models / "structured_bundle.json").read_text(encoding="utf-8"))
        maps = bundle["category_mappings"]

        def pick(col: str) -> str:
            vals = [k for k in maps.get(col, {}) if k != "__MISSING__"]
            return vals[0] if vals else "Other"

        payload = {
            "date_received": "2025-12-05",
            "product": pick("Product"),
            "issue": pick("Issue"),
            "company": pick("Company"),
            "state": "CA",
            "zip_code": "90210",
            "tags": ["Servicemember"],
            "submitted_via": pick("Submitted via"),
        }
        sc = client.post("/score", json=payload)
        assert sc.status_code == 200, sc.text
        sb = sc.json()
        assert 0 <= sb["relief_probability"] <= 1
        assert sb["risk_band"] in ("low", "medium", "high")
        assert "empirical_rate" in sb["calibration_bin"]
        assert "90210" not in sc.text and "narrative" not in sb
        assert sb["model_variants"] == {
            "company_aware": True,
            "narrative_used": False,
            "structured_model": bundle.get("primary_model", "M1_gbdt_company_aware"),
            "narrative_model": None,
        }

        unique_narr = (
            "My bank charged me an overdraft fee of $35.00 on December 5, 2025 and refused to refund it."
        )
        stream = io.StringIO()
        handler = logging.StreamHandler(stream)
        handler.setFormatter(logging.Formatter("%(message)s"))
        api_logger = logging.getLogger("complaintops.api")
        api_logger.addHandler(handler)
        try:
            scn = client.post("/score", json={**payload, "narrative": unique_narr})
        finally:
            api_logger.removeHandler(handler)
        assert scn.status_code == 200, scn.text
        snb = scn.json()
        assert snb["model_variants"]["narrative_used"] is True
        assert "narrative_probability" in snb and snb["model_version"].endswith("narrative-minilm-head")
        assert unique_narr not in scn.text
        logs = stream.getvalue()
        assert unique_narr not in logs
        assert '"input_sha256_prefix":"' in logs
        assert snb["request_id"] in logs

        case_with_narr = client.get("/complaints", params={"narrative_available": "true", "limit": 1}).json()[
            "items"
        ][0]["case_id"]
        sim = client.post("/similar", json={"case_id": case_with_narr, "k": 3})
        assert sim.status_code == 200, sim.text
        simb = sim.json()
        assert simb["query"]["type"] == "case_id" and len(simb["results"]) == 3
        assert all(r["case_id"] != case_with_narr for r in simb["results"])
        assert all(len(r["narrative_excerpt"]) <= 300 for r in simb["results"])
        assert "no auto-rejection" in simb["note"]
        assert (
            client.post(
                "/similar", json={"narrative": "charged a fee", "case_id": case_with_narr}
            ).status_code
            == 422
        )
        assert client.post("/similar", json={}).status_code == 422
        assert client.post("/similar", json={"narrative": "x" * 8001}).status_code == 422
        assert client.post("/similar", json={"case_id": "demo-999"}).status_code == 404

        met = client.get("/metrics")
        assert met.status_code == 200
        assert "gates" in met.json() and "metrics" in met.json()
        au = client.get("/audit")
        assert au.status_code == 200
        assert "data_manifest" in au.json() and "pii_policy" in au.json()


def test_cors_allowed_origin_on_real_app(real_app: Any):
    with TestClient(real_app, raise_server_exceptions=False) as client:
        r = client.get("/health", headers={"Origin": "http://localhost:8080"})
        assert r.headers.get("access-control-allow-origin") == "http://localhost:8080"
