"""Contract: committed evidence artifacts and their embedded copies agree."""

from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def _load(rel: str) -> dict:
    return json.loads((ROOT / rel).read_text(encoding="utf-8"))


def test_docker_smoke_is_single_source_for_verification_and_gates():
    smoke = _load("artifacts/metrics/docker_smoke.json")
    verif = _load("artifacts/metrics/verification.json")
    gates = _load("artifacts/gates.json")
    lat = smoke["latencies"]
    details = verif["details"]["docker_smoke"]
    assert details["score_latency_seconds"] == lat["score_seconds"]
    assert verif["score_p95_seconds"] == lat["score_seconds"]["p95"]
    assert details["extract_latency_seconds"] == lat["extract_seconds"]
    assert verif["extract_p95_seconds"] == lat["extract_seconds"]["p95"]
    assert gates["gates"]["G8"]["measured"] == verif
    assert gates["gates"]["G8"]["status"] == "PARTIAL"


def test_bundle_evidence_and_embedded_aggregate_agree():
    verif = _load("artifacts/metrics/verification.json")
    gates = _load("artifacts/gates.json")
    agg_path = ROOT / "artifacts/demo/aggregate.json"
    pub_path = ROOT / "web/public/data/aggregate.json"
    assert agg_path.read_bytes() == pub_path.read_bytes()
    assert (ROOT / "artifacts/demo/cases.json").read_bytes() == (
        ROOT / "web/public/data/cases.json"
    ).read_bytes()
    agg = json.loads(agg_path.read_text(encoding="utf-8"))
    assert agg["gates"] == gates
    web = verif["details"]["web_checks"]
    gates_web = gates["gates"]["G8"]["measured"]["details"]["web_checks"]
    embedded_web = agg["gates"]["gates"]["G8"]["measured"]["details"]["web_checks"]
    assert gates_web == web and embedded_web == web
    final = web["bundle_authoritative_final_bytes"]
    prewrite = web["bundle_embedded_prewrite_bytes"]
    assert verif["static_bundle_gzip_bytes"] == web["bundle_total_gzip_bytes"] == final
    assert sum(web["bundle_composition"].values()) == final
    assert str(final) in web["bundle_measurement_disclosure"]
    assert str(prewrite) in web["bundle_measurement_disclosure"]
