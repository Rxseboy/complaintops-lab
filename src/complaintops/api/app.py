"""FastAPI service for ComplaintOps Lab (offline historical snapshot demo)."""

from __future__ import annotations

import collections
import hashlib
import json
import logging
import os
import re
import sys
import threading
import time
import uuid
from collections.abc import AsyncIterator, Mapping
from contextlib import asynccontextmanager, suppress
from pathlib import Path
from typing import Any

import numpy as np
from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from complaintops.config import artifact_dir, manifest_dir
from complaintops.extraction import (
    build_messages,
    canonicalize_extraction,
    extract_json_object,
    validate_extraction_obj,
)
from complaintops.inference import (
    DATA_VINTAGE,
    DISCLAIMER,
    MODEL_VERSION,
    NARRATIVE_MODEL_VERSION,
    TEXT_MODEL_VERSION,
    NarrativeHeadScorer,
    StructuredScorer,
    calibration_bin,
    confidence_band,
    intake_feature_row,
    risk_band,
)
from complaintops.normalize import normalize_narrative, sha256_text
from complaintops.schemas import ExtractRequest, ScoreRequest, SimilarRequest

MAX_BODY_BYTES = 64 * 1024
MAX_NARRATIVE_CHARS = int(os.environ.get("COMPLAINTOPS_MAX_NARRATIVE_CHARS", "8000"))
MAX_EXTRACT_TOKENS = int(os.environ.get("COMPLAINTOPS_MAX_EXTRACT_TOKENS", "1500"))
EXTRACT_TIMEOUT_S = 45.0
EXTRACT_MAX_TOKENS = 520
DEFAULT_ORIGINS = "http://localhost:8080"
QMODEL_ID = "Qwen/Qwen2.5-1.5B-Instruct"
QMODEL_REV = "91cad51170dc346986eccefdc2dd33a9da36ead9"
QBASE_REV = "989aa7980e4cf806f80c7fef2b1adb7bc71aa306"
QGGUF_NAME = "qwen2.5-1.5b-instruct-q4_k_m.gguf"
EMBED_ID = "sentence-transformers/all-MiniLM-L6-v2"
EMBED_REV = "1110a243fdf4706b3f48f1d95db1a4f5529b4d41"


logger = logging.getLogger("complaintops.api")
if not logger.handlers:
    _handler = logging.StreamHandler(sys.stdout)
    _handler.setFormatter(logging.Formatter("%(message)s"))
    logger.addHandler(_handler)
    logger.setLevel(logging.INFO)
    logger.propagate = False


def _json_response(
    status: int, payload: dict[str, Any], request_id: str, headers: Mapping[str, str] | None = None
) -> JSONResponse:
    hdrs = {
        "X-Request-ID": request_id,
        "X-Content-Type-Options": "nosniff",
        "X-Frame-Options": "DENY",
        "Referrer-Policy": "no-referrer",
        "Cache-Control": "no-store",
    }
    if headers:
        hdrs.update(headers)
    return JSONResponse(status_code=status, content=payload, headers=hdrs)


def _rid(request: Request) -> str:
    return str(getattr(request.state, "request_id", "req-unknown"))


def _error(
    request: Request, status: int, code: str, message: str, headers: Mapping[str, str] | None = None
) -> JSONResponse:
    return _json_response(
        status,
        {"error": {"code": code, "message": message, "request_id": _rid(request)}},
        _rid(request),
        headers,
    )


def _emit_log(
    rid: str,
    route: str,
    status: int,
    latency_ms: float,
    input_length: int,
    sha_prefix: str,
    model_version: str,
) -> None:
    logger.info(
        json.dumps(
            {
                "timestamp": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
                "level": "INFO",
                "event": "request",
                "request_id": rid,
                "route": route,
                "status": status,
                "latency_ms": latency_ms,
                "input_length": input_length,
                "input_sha256_prefix": sha_prefix,
                "model_version": model_version,
            },
            separators=(",", ":"),
        )
    )


class GuardMiddleware:
    """ASGI middleware: request id, body cap, security headers, structured metadata-only logging."""

    def __init__(self, app: Any) -> None:
        self.app = app

    async def __call__(self, scope: dict[str, Any], receive: Any, send: Any) -> None:
        if scope.get("type") != "http":
            await self.app(scope, receive, send)
            return
        t0 = time.perf_counter()
        rid = "req-" + uuid.uuid4().hex[:16]
        state = scope.setdefault("state", {})
        state["request_id"] = rid
        state["model_version"] = MODEL_VERSION
        method = str(scope.get("method", "GET"))
        path = str(scope.get("path", "/"))
        headers = {k.decode("latin1").lower(): v.decode("latin1") for k, v in scope.get("headers", [])}
        body = b""

        async def finish_short(status: int, payload: dict[str, Any]) -> None:
            resp = _json_response(status, payload, rid)
            await resp(scope, receive, send)
            _emit_log(
                rid,
                path,
                status,
                round((time.perf_counter() - t0) * 1000, 2),
                len(body),
                "",
                str(state.get("model_version", MODEL_VERSION)),
            )

        if method in ("POST", "PUT", "PATCH"):
            cl = headers.get("content-length")
            if cl is not None and cl.isdigit() and int(cl) > MAX_BODY_BYTES:
                await finish_short(
                    413,
                    {
                        "error": {
                            "code": "request_too_large",
                            "message": "Request body exceeds 64 KB limit",
                            "request_id": rid,
                        }
                    },
                )
                return
            chunks: list[bytes] = []
            size = 0
            while True:
                msg = await receive()
                if msg.get("type") == "http.disconnect":
                    return
                chunk = msg.get("body", b"")
                size += len(chunk)
                if size > MAX_BODY_BYTES:
                    await finish_short(
                        413,
                        {
                            "error": {
                                "code": "request_too_large",
                                "message": "Request body exceeds 64 KB limit",
                                "request_id": rid,
                            }
                        },
                    )
                    return
                chunks.append(chunk)
                if not msg.get("more_body", False):
                    break
            body = b"".join(chunks)
            sent_body = False

            async def replay_receive() -> dict[str, Any]:
                nonlocal sent_body
                if not sent_body:
                    sent_body = True
                    return {"type": "http.request", "body": body, "more_body": False}
                return {"type": "http.disconnect"}

            receive = replay_receive
        state["input_length"] = len(body) if method in ("POST", "PUT", "PATCH") else 0
        state["input_sha256_prefix"] = hashlib.sha256(body).hexdigest()[:12] if body else ""
        status_box = {"status": 500}

        async def send_wrapper(message: dict[str, Any]) -> None:
            if message.get("type") == "http.response.start":
                status_box["status"] = int(message.get("status", 500))
                hdrs = list(message.get("headers", []))
                present = {k.decode("latin1").lower() for k, _ in hdrs}
                extra = {
                    "x-request-id": rid,
                    "x-content-type-options": "nosniff",
                    "x-frame-options": "DENY",
                    "referrer-policy": "no-referrer",
                    "cache-control": "no-store",
                }
                for k, v in extra.items():
                    if k not in present:
                        hdrs.append((k.encode("latin1"), v.encode("latin1")))
                message["headers"] = hdrs
            await send(message)

        try:
            await self.app(scope, receive, send_wrapper)
        finally:
            _emit_log(
                rid,
                path,
                status_box["status"],
                round((time.perf_counter() - t0) * 1000, 2),
                int(state.get("input_length", 0)),
                str(state.get("input_sha256_prefix", "")),
                str(state.get("model_version", MODEL_VERSION)),
            )


class RateLimiter:
    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._hits: dict[str, collections.deque[float]] = {}

    def check(self, key: str, limit: int, window: float = 60.0) -> int:
        now = time.monotonic()
        with self._lock:
            dq = self._hits.setdefault(key, collections.deque())
            while dq and now - dq[0] > window:
                dq.popleft()
            if len(dq) >= limit:
                return max(1, int(window - (now - dq[0])) + 1)
            dq.append(now)
            return 0


class ExtractGate:
    """Single-flight with bounded wait queue of 2."""

    def __init__(self, max_waiters: int = 2) -> None:
        self._sem = threading.BoundedSemaphore(1)
        self._lock = threading.Lock()
        self._active = False
        self._waiting = 0
        self._max_waiters = max_waiters

    def try_acquire(self) -> bool:
        with self._lock:
            if self._active and self._waiting >= self._max_waiters:
                return False
            self._waiting += 1
        self._sem.acquire()
        with self._lock:
            self._waiting -= 1
            self._active = True
        return True

    def release(self) -> None:
        with self._lock:
            self._active = False
        self._sem.release()


class AppState:
    def __init__(self) -> None:
        self.root = artifact_dir()
        self.models = self.root / "models"
        self.metrics = self.root / "metrics"
        self.demo_dir = self.root / "demo"
        self.manifests = manifest_dir()
        self._lock = threading.RLock()
        self._health: dict[str, Any] | None = None
        self._health_ok: bool = False
        self._structured: StructuredScorer | None = None
        self._narrative: NarrativeHeadScorer | None = None
        self._cases: list[dict[str, Any]] | None = None
        self._case_by_id: dict[str, dict[str, Any]] | None = None
        self._aggregate: dict[str, Any] | None = None
        self._embedder: Any = None
        self._llm: Any = None
        self._similar_ready = False
        self._sim_emb: np.ndarray | None = None
        self._sim_cases: list[dict[str, Any]] = []
        self._sim_hashes: list[str] = []
        self._cal_rates: dict[int, float] = {}
        self._core_error: str | None = None

    def _file_info(self, p: Path) -> dict[str, Any]:
        if not p.exists() or not p.is_file():
            return {"present": False, "bytes": 0, "sha256": None}
        h = hashlib.sha256()
        with p.open("rb") as fh:
            for chunk in iter(lambda: fh.read(1 << 20), b""):
                h.update(chunk)
        return {"present": True, "bytes": p.stat().st_size, "sha256": h.hexdigest()}

    def _expected_hashes(self) -> dict[str, str]:
        exp: dict[str, str] = {}
        mp = self.manifests / "models.json"
        if not mp.exists():
            return exp
        try:
            m = json.loads(mp.read_text(encoding="utf-8"))
        except Exception:
            return exp
        emb = m.get("embedding") if isinstance(m, dict) else None
        if isinstance(emb, dict):
            out = emb.get("output")
            if isinstance(out, dict) and isinstance(out.get("sha256"), str):
                exp["embedding_minilm_embeddings.npy"] = out["sha256"]
        ext = m.get("extractor") if isinstance(m, dict) else None
        if isinstance(ext, dict):
            for k in ("sha256", "gguf_sha256"):
                if isinstance(ext.get(k), str):
                    exp["gguf/" + QGGUF_NAME] = ext[k]
            for sub in ("file", "artifact", "gguf", "model"):
                v = ext.get(sub)
                if isinstance(v, dict) and isinstance(v.get("sha256"), str):
                    exp["gguf/" + QGGUF_NAME] = v["sha256"]
        return exp

    def health(self) -> tuple[bool, dict[str, Any]]:
        with self._lock:
            if self._health is not None:
                return self._health_ok, self._health
        required: dict[str, Path] = {
            "structured_bundle.json": self.models / "structured_bundle.json",
            "M1_gbdt_company_aware.txt": self.models / "M1_gbdt_company_aware.txt",
            "ai_bundle.json": self.models / "ai_bundle.json",
            "embedding_minilm_keys.json": self.models / "embedding_minilm_keys.json",
            "embedding_minilm_embeddings.npy": self.models / "embedding_minilm_embeddings.npy",
            "gguf/" + QGGUF_NAME: self.models / "gguf" / QGGUF_NAME,
            "demo/cases.json": self.demo_dir / "cases.json",
            "demo/aggregate.json": self.demo_dir / "aggregate.json",
            "metrics/ml.json": self.metrics / "ml.json",
            "metrics/ai.json": self.metrics / "ai.json",
            "metrics/calibration.json": self.metrics / "calibration.json",
            "metrics/audit.json": self.metrics / "audit.json",
            "metrics/duplicates.json": self.metrics / "duplicates.json",
            "metrics/gold.json": self.metrics / "gold.json",
            "gates.json": self.root / "gates.json",
        }
        infos: dict[str, Any] = {}
        missing: list[str] = []
        mismatched: list[str] = []
        exp = self._expected_hashes()
        for name, p in required.items():
            info = self._file_info(p)
            infos[name] = info
            if not info["present"] or int(info["bytes"]) <= 0:
                missing.append(name)
            elif name in exp and info["sha256"] != exp[name]:
                mismatched.append(name)
        ok = not missing and not mismatched
        degraded: list[str] = []
        if missing:
            degraded.append("missing_artifacts")
        if mismatched:
            degraded.append("hash_mismatch")
        if ok:
            try:
                if self._structured is None:
                    self._structured = StructuredScorer(self.models)
                if self._narrative is None:
                    self._narrative = NarrativeHeadScorer(self.models)
                if self._cases is None:
                    self._load_demo()
                if self._aggregate is None:
                    self._aggregate = json.loads(
                        (self.demo_dir / "aggregate.json").read_text(encoding="utf-8")
                    )
                cb = self.metrics / "calibration_bins.json"
                if cb.exists():
                    bins = json.loads(cb.read_text(encoding="utf-8")).get("bins", [])
                    self._cal_rates = {
                        int(b["index"]): float(b["empirical_rate"])
                        for b in bins
                        if b.get("empirical_rate") is not None
                    }
            except Exception as exc:
                ok = False
                self._core_error = type(exc).__name__
                degraded.append("core_load_error")
        payload: dict[str, Any] = {
            "status": "ok" if ok else "degraded",
            "service": "complaintops-api",
            "offline": os.environ.get("COMPLAINTOPS_OFFLINE", "1") == "1",
            "data_vintage": DATA_VINTAGE,
            "model_versions": {
                "structured": MODEL_VERSION,
                "narrative": NARRATIVE_MODEL_VERSION,
                "text_fusion": TEXT_MODEL_VERSION,
                "extractor": QMODEL_ID,
            },
            "models": {
                "structured": {
                    "id": MODEL_VERSION,
                    "primary_model": self._structured.primary_model
                    if self._structured
                    else "M1_gbdt_company_aware",
                    "company_aware": bool(self._structured.company_aware) if self._structured else True,
                    "format": "JSON bundle + LightGBM text booster",
                },
                "narrative": {
                    "id": NARRATIVE_MODEL_VERSION,
                    "embedding_id": EMBED_ID,
                    "embedding_revision": EMBED_REV,
                    "head": "logistic_regression",
                    "format": "JSON bundle + frozen MiniLM safetensors cache",
                },
                "extractor": {
                    "id": QMODEL_ID,
                    "revision": QMODEL_REV,
                    "base_model_revision": QBASE_REV,
                    "quantization": "GGUF Q4_K_M",
                    "file": QGGUF_NAME,
                    "format": "llama.cpp GGUF",
                },
            },
            "artifacts": {
                k: {"bytes": v["bytes"], "sha256": v["sha256"]} for k, v in infos.items() if v["present"]
            },
            "checks": {
                "artifacts_present": not missing,
                "hashes_verified": not mismatched and bool(exp),
                "models_loaded": ok,
                "offline_flags": {
                    "COMPLAINTOPS_OFFLINE": os.environ.get("COMPLAINTOPS_OFFLINE", "1"),
                    "HF_HUB_OFFLINE": os.environ.get("HF_HUB_OFFLINE", ""),
                    "TRANSFORMERS_OFFLINE": os.environ.get("TRANSFORMERS_OFFLINE", ""),
                },
            },
            "degraded_reasons": degraded,
        }
        if not ok:
            payload["missing_artifacts"] = missing
            payload["hash_mismatches"] = mismatched
        with self._lock:
            self._health = payload
            self._health_ok = ok
        return ok, payload

    def _load_demo(self) -> None:
        data = json.loads((self.demo_dir / "cases.json").read_text(encoding="utf-8"))
        cases = data.get("cases", [])
        if not isinstance(cases, list) or not cases:
            raise ValueError("demo cases missing")
        self._cases = cases
        self._case_by_id = {str(c["case_id"]): c for c in cases}

    def ensure_core(self) -> None:
        ok, payload = self.health()
        if not ok:
            raise HTTPException(
                status_code=503,
                detail={
                    "code": "artifacts_unavailable",
                    "message": "Service artifacts unavailable or degraded: "
                    + ",".join(payload.get("degraded_reasons", [])),
                },
            )
        if (
            self._structured is None
            or self._narrative is None
            or self._case_by_id is None
            or self._aggregate is None
        ):
            self.health()
        if (
            self._structured is None
            or self._narrative is None
            or self._case_by_id is None
            or self._aggregate is None
        ):
            raise HTTPException(
                status_code=503,
                detail={"code": "artifacts_unavailable", "message": "Service artifacts unavailable"},
            )

    @property
    def structured(self) -> StructuredScorer:
        self.ensure_core()
        assert self._structured is not None
        return self._structured

    @property
    def narrative(self) -> NarrativeHeadScorer:
        self.ensure_core()
        assert self._narrative is not None
        return self._narrative

    @property
    def cases(self) -> list[dict[str, Any]]:
        self.ensure_core()
        assert self._cases is not None
        return self._cases

    @property
    def case_by_id(self) -> dict[str, dict[str, Any]]:
        self.ensure_core()
        assert self._case_by_id is not None
        return self._case_by_id

    @property
    def aggregate(self) -> dict[str, Any]:
        self.ensure_core()
        assert self._aggregate is not None
        return self._aggregate

    def cal_rates(self) -> dict[int, float]:
        self.ensure_core()
        return self._cal_rates

    def _snapshot_dir(self) -> Path:
        base = (
            self.models / "hf_cache" / "hub" / "models--sentence-transformers--all-MiniLM-L6-v2" / "snapshots"
        )
        if base.exists():
            for d in sorted(base.iterdir()):
                if d.is_dir():
                    return d
        raise FileNotFoundError("MiniLM snapshot missing")

    def embedder(self) -> Any:
        with self._lock:
            if self._embedder is not None:
                return self._embedder
            os.environ.setdefault("HF_HOME", str(self.models / "hf_cache"))
            os.environ.setdefault("HF_HUB_OFFLINE", "1")
            os.environ.setdefault("TRANSFORMERS_OFFLINE", "1")
            os.environ.setdefault("TOKENIZERS_PARALLELISM", "false")
            from sentence_transformers import SentenceTransformer

            path = self._snapshot_dir()
            model = SentenceTransformer(str(path), device="cpu", local_files_only=True)
            model.max_seq_length = 256
            self._embedder = model
            return model

    def embed_texts(self, texts: list[str]) -> np.ndarray:
        model = self.embedder()
        arr = model.encode(
            texts, batch_size=16, normalize_embeddings=True, convert_to_numpy=True, show_progress_bar=False
        )
        return np.asarray(arr, dtype=np.float32)

    def ensure_similar(self) -> None:
        if self._similar_ready:
            return
        with self._lock:
            if self._similar_ready:
                return
            sim_cases = [
                c
                for c in self.cases
                if c.get("narrative_available") and str(c.get("narrative_excerpt") or "").strip()
            ]
            texts = [str(c["narrative_excerpt"]) for c in sim_cases]
            emb = self.embed_texts(texts)
            self._sim_cases = sim_cases
            self._sim_emb = emb
            self._sim_hashes = [sha256_text(normalize_narrative(t)) for t in texts]
            self._similar_ready = True

    def llm(self) -> Any:
        with self._lock:
            if self._llm is not None:
                return self._llm
            path = self.models / "gguf" / QGGUF_NAME
            if not path.exists():
                raise HTTPException(
                    status_code=503,
                    detail={"code": "model_unavailable", "message": "Extractor model unavailable"},
                )
            from llama_cpp import Llama

            threads = int(os.environ.get("COMPLAINTOPS_LLM_THREADS", "4"))
            self._llm = Llama(
                model_path=str(path), n_ctx=4096, n_threads=threads, seed=20251231, verbose=False
            )
            return self._llm


def _public_case(case: dict[str, Any]) -> dict[str, Any]:
    out = dict(case)
    out["disclaimer"] = DISCLAIMER
    out["data_vintage"] = DATA_VINTAGE
    return out


def _summary_item(c: dict[str, Any]) -> dict[str, Any]:
    dup = "exact" if c.get("exact_dup") else ("near" if c.get("near_dup_cluster_id") is not None else "none")
    return {
        "case_id": c["case_id"],
        "month": c.get("month"),
        "product": c.get("product"),
        "company_group": c.get("company_group"),
        "state": c.get("state"),
        "narrative_available": bool(c.get("narrative_available")),
        "duplicate_flag": dup,
        "risk_band": c.get("risk_band"),
        "relief_probability": c.get("relief_probability"),
        "inclusion_reason": c.get("inclusion_reason"),
    }


def create_app() -> FastAPI:
    os.environ.setdefault("HF_HUB_OFFLINE", "1")
    os.environ.setdefault("TRANSFORMERS_OFFLINE", "1")
    os.environ.setdefault("TOKENIZERS_PARALLELISM", "false")
    state = AppState()
    limiter = RateLimiter()
    gate = ExtractGate(max_waiters=2)

    @asynccontextmanager
    async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
        if os.environ.get("COMPLAINTOPS_PRELOAD", "0") == "1":
            state.health()
            with suppress(Exception):
                state.embedder()
            if os.environ.get("COMPLAINTOPS_PRELOAD_LLM", "0") == "1":
                with suppress(Exception):
                    state.llm()
        yield

    app = FastAPI(
        title="ComplaintOps Lab API",
        version="1.0.0",
        description="Offline historical CFPB complaint research workbench. Assistive, redacted, non-decisional.",
        lifespan=lifespan,
    )
    origins = [
        o.strip()
        for o in os.environ.get("COMPLAINTOPS_CORS_ORIGINS", DEFAULT_ORIGINS).split(",")
        if o.strip()
    ]
    app.add_middleware(
        CORSMiddleware,
        allow_origins=origins,
        allow_credentials=False,
        allow_methods=["GET", "POST", "OPTIONS"],
        allow_headers=["Content-Type", "X-Request-ID"],
        expose_headers=["X-Request-ID"],
        max_age=600,
    )
    app.add_middleware(GuardMiddleware)

    def limit_or_429(request: Request, name: str, limit: int) -> None:
        wait = limiter.check(name, limit)
        if wait:
            raise HTTPException(
                status_code=429,
                detail={
                    "code": "rate_limit_exceeded",
                    "message": f"Rate limit exceeded for {name}; retry after {wait}s",
                },
                headers={"Retry-After": str(wait)},
            )

    @app.exception_handler(StarletteHTTPException)
    async def http_exc_handler(request: Request, exc: StarletteHTTPException) -> JSONResponse:
        detail = exc.detail
        if isinstance(detail, dict):
            code = str(detail.get("code", "http_error"))
            msg = str(detail.get("message", "Request failed"))
        else:
            msg = str(detail)
            code = {
                404: "not_found",
                405: "method_not_allowed",
                413: "request_too_large",
                429: "rate_limit_exceeded",
            }.get(exc.status_code, "http_error")
        return _error(request, exc.status_code, code, msg, exc.headers)

    @app.exception_handler(RequestValidationError)
    async def validation_exc_handler(request: Request, exc: RequestValidationError) -> JSONResponse:
        errs = exc.errors()
        if any(e.get("type") == "json_invalid" for e in errs):
            return _error(request, 400, "invalid_json", "Malformed JSON body")
        for e in errs:
            if e.get("type") == "extra_forbidden":
                loc = [str(x) for x in e.get("loc", []) if x not in ("body", "query", "path")]
                field = ".".join(loc) or "unknown"
                return _error(request, 422, "forbidden_field", f"Unknown or forbidden field: {field}")
        parts: list[str] = []
        for e in errs[:3]:
            field_loc = ".".join(str(x) for x in e.get("loc", []) if x not in ("body", "query", "path"))
            parts.append((field_loc + ": " if field_loc else "") + str(e.get("msg", "invalid")))
        return _error(request, 422, "validation_error", "; ".join(parts) or "Request validation failed")

    @app.exception_handler(Exception)
    async def unhandled_exc_handler(request: Request, exc: Exception) -> JSONResponse:
        logger.error(
            json.dumps(
                {
                    "timestamp": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
                    "level": "ERROR",
                    "event": "unhandled_error",
                    "request_id": _rid(request),
                    "error_type": type(exc).__name__,
                }
            )
        )
        return _error(request, 500, "internal_error", "Internal server error")

    @app.get("/health")
    def health(request: Request) -> JSONResponse:
        ok, payload = state.health()
        return _json_response(200 if ok else 503, payload, _rid(request))

    @app.get("/model-info")
    def model_info(request: Request) -> dict[str, Any]:
        state.ensure_core()
        audit = json.loads((state.metrics / "audit.json").read_text(encoding="utf-8"))
        ml = json.loads((state.metrics / "ml.json").read_text(encoding="utf-8"))
        ai_path = state.metrics / "ai.json"
        ai = json.loads(ai_path.read_text(encoding="utf-8")) if ai_path.exists() else {}
        cal = json.loads((state.metrics / "calibration.json").read_text(encoding="utf-8"))
        gold_path = state.metrics / "gold.json"
        gold = json.loads(gold_path.read_text(encoding="utf-8")) if gold_path.exists() else {}
        dup_path = state.metrics / "duplicates.json"
        dup = json.loads(dup_path.read_text(encoding="utf-8")) if dup_path.exists() else {}
        verif_path = state.metrics / "verification.json"
        extract_p95: Any = None
        if verif_path.exists():
            with suppress(OSError, json.JSONDecodeError, AttributeError):
                extract_p95 = json.loads(verif_path.read_text(encoding="utf-8")).get("extract_p95_seconds")
        if isinstance(extract_p95, (int, float)):
            extract_latency_note = f"measured p95 {extract_p95:.2f} s"
        else:
            extract_latency_note = "measured p95 recorded in artifacts/metrics/verification.json"
        split_path = state.manifests / "split_manifest.json"
        split = json.loads(split_path.read_text(encoding="utf-8")) if split_path.exists() else {}
        ledger_path = Path("licenses/ledger.json")
        ledger = json.loads(ledger_path.read_text(encoding="utf-8")) if ledger_path.exists() else {}
        agg = state.aggregate
        primary = ml.get("primary_model", "M1_gbdt_company_aware")
        return {
            "model_card": {
                "model_version": MODEL_VERSION,
                "narrative_model_version": NARRATIVE_MODEL_VERSION,
                "text_fusion_version": TEXT_MODEL_VERSION,
                "structured": {
                    "primary_model": primary,
                    "type": "LightGBM GBDT on intake-only structured features (company-aware)",
                    "artifact": "structured_bundle.json + M1_gbdt_*.txt",
                    "calibration": cal.get("primary", {}).get("selected"),
                    "threshold": cal.get("primary", {}).get("threshold_on_validation"),
                    "company_aware": True,
                    "variants": [
                        "M1_gbdt_company_aware",
                        "M1_gbdt_company_agnostic",
                        "M1_gbdt_nozip",
                        "M1_gbdt_notags",
                    ],
                },
                "narrative": {
                    "embedding_id": EMBED_ID,
                    "embedding_revision": EMBED_REV,
                    "head": "logistic_regression (JSON coefficients)",
                    "fallback_reason": "DistilBERT fine-tune not run (CPU timebox); registered fallback MiniLM embeddings + logistic head.",
                    "applies_to": "narrative-bearing complaints only",
                },
                "extractor": {
                    "id": QMODEL_ID,
                    "revision": QMODEL_REV,
                    "base_model_revision": QBASE_REV,
                    "quantization": "GGUF Q4_K_M",
                    "runtime": "llama.cpp CPU, offline",
                    "experimental": True,
                    "used_as_feature": False,
                    "availability": "experimental_unavailable_current_cpu_docker",
                    "availability_note": f"Valid /extract requests can exceed the frozen 30 s CPU Docker p95 target, returning structured 503 extract_timeout after the 45 s internal cap or a late 200; {extract_latency_note}; G8 remains PARTIAL (D-006).",
                },
            },
            "data_card_summary": {
                "snapshot": audit.get("snapshot"),
                "verified_counts": audit.get("verified_counts"),
                "selection_bias": audit.get("selection_bias"),
                "duplicate_analysis": audit.get("duplicate_analysis"),
                "all_checks_pass": audit.get("all_checks_pass"),
            },
            "licenses": ledger if ledger else ["See NOTICE.md and licenses/ledger.json"],
            "training_split_summary": {
                "protocol": split.get("protocol"),
                "counts": split.get("counts") or split.get("measured"),
                "overlap_checks": split.get("group_overlap_checks"),
            },
            "evaluation_summary": {
                "primary_model": primary,
                "structured_test": ml.get("models", {}).get(primary, {}).get("test", {}),
                "calibrated_test": cal.get("primary", {}).get("test_calibrated", {}),
                "narrative_ai": ai.get("narrative_ai", {}).get("test_calibrated"),
                "duplicates": dup.get("gate_g5"),
                "gold": gold.get("g6"),
                "gates": agg.get("gates"),
            },
            "limitations": agg.get("limitations", []),
            "non_claims": agg.get("non_claims", []),
            "feature_exclusions": [
                "Post-outcome fields: Company response to consumer, Timely response?, Date sent to company, Company public response, Complaint ID",
                "No company ranking, wrongdoing, legal merit, or individual prediction outputs",
                "Company identity used only as an intake feature in the company-aware variant; company-agnostic ablation reported",
                "ZIP code is accepted only as ZIP5/ZIP3 for intake scoring and never stored or echoed",
            ],
            "data_vintage": DATA_VINTAGE,
        }

    @app.get("/complaints")
    def complaints(
        request: Request,
        limit: int = Query(default=20),
        offset: int = Query(default=0),
        product: str | None = Query(default=None, max_length=200),
        company_group: str | None = Query(default=None),
        state_q: str | None = Query(default=None, alias="state", max_length=2),
        duplicate: str | None = Query(default=None),
        risk_band_q: str | None = Query(default=None, alias="risk_band"),
        narrative_available: bool | None = Query(default=None),
        split: str | None = Query(default=None),
    ) -> dict[str, Any]:
        state.ensure_core()
        if limit < 1 or limit > 50:
            raise HTTPException(
                status_code=422, detail={"code": "validation_error", "message": "limit must be 1..50"}
            )
        if offset < 0:
            raise HTTPException(
                status_code=422, detail={"code": "validation_error", "message": "offset must be >= 0"}
            )
        if company_group is not None and company_group not in ("top3_bureaus", "other_top10", "other"):
            raise HTTPException(
                status_code=422,
                detail={
                    "code": "validation_error",
                    "message": "company_group must be top3_bureaus|other_top10|other",
                },
            )
        if state_q is not None and not re.fullmatch(r"[A-Za-z]{2}", state_q):
            raise HTTPException(
                status_code=422,
                detail={"code": "validation_error", "message": "state must be a 2-letter code"},
            )
        if duplicate is not None and duplicate not in ("exact", "near", "none", "any"):
            raise HTTPException(
                status_code=422,
                detail={"code": "validation_error", "message": "duplicate must be exact|near|none|any"},
            )
        if risk_band_q is not None and risk_band_q not in ("low", "medium", "high"):
            raise HTTPException(
                status_code=422,
                detail={"code": "validation_error", "message": "risk_band must be low|medium|high"},
            )
        if split is not None and split not in ("test", "primary_test", "demo"):
            raise HTTPException(
                status_code=422,
                detail={"code": "validation_error", "message": "split is fixed to primary test/demo"},
            )
        cases = state.cases
        if offset + limit > len(cases):
            raise HTTPException(
                status_code=422,
                detail={"code": "validation_error", "message": f"offset + limit must be <= {len(cases)}"},
            )
        items: list[dict[str, Any]] = []
        for c in cases:
            dup = (
                "exact"
                if c.get("exact_dup")
                else ("near" if c.get("near_dup_cluster_id") is not None else "none")
            )
            if product is not None and c.get("product") != product:
                continue
            if company_group is not None and c.get("company_group") != company_group:
                continue
            if state_q is not None and str(c.get("state") or "").upper() != state_q.upper():
                continue
            if duplicate is not None and duplicate != "any" and dup != duplicate:
                continue
            if risk_band_q is not None and c.get("risk_band") != risk_band_q:
                continue
            if narrative_available is not None and bool(c.get("narrative_available")) != narrative_available:
                continue
            items.append(c)
        page = items[offset : offset + limit]
        return {
            "total": len(items),
            "limit": limit,
            "offset": offset,
            "data_vintage": DATA_VINTAGE,
            "disclaimer": DISCLAIMER,
            "items": [_summary_item(c) for c in page],
        }

    @app.get("/complaint/{case_id}")
    def complaint(case_id: str, request: Request) -> dict[str, Any]:
        state.ensure_core()
        if not re.fullmatch(r"demo-\d{3}", case_id):
            raise HTTPException(
                status_code=404, detail={"code": "case_not_found", "message": "Unknown demo case id"}
            )
        c = state.case_by_id.get(case_id)
        if c is None:
            raise HTTPException(
                status_code=404, detail={"code": "case_not_found", "message": "Unknown demo case id"}
            )
        return _public_case(c)

    @app.post("/score")
    def score(req: ScoreRequest, request: Request) -> dict[str, Any]:
        limit_or_429(request, "score", 60)
        state.ensure_core()
        sc = state.structured
        nh = state.narrative
        raw = intake_feature_row(req.model_dump(exclude_none=True), sc.columns)
        out = sc.score(raw)
        narrative_used = bool(req.narrative and req.narrative.strip())
        narrative_prob: float | None = None
        if narrative_used:
            assert req.narrative is not None
            emb = state.embed_texts([req.narrative])
            np_out = nh.score_embeddings(emb[0])
            narrative_prob = float(np_out["narrative_probability"])
            request.state.model_version = TEXT_MODEL_VERSION
        result: dict[str, Any] = {
            "request_id": _rid(request),
            "model_version": TEXT_MODEL_VERSION if narrative_used else MODEL_VERSION,
            "data_vintage": DATA_VINTAGE,
            "relief_probability": out["relief_probability"],
            "risk_band": out["risk_band"],
            "calibration_bin": calibration_bin(float(out["relief_probability"]), state.cal_rates()),
            "confidence": out["confidence"],
            "abstain_reasons": out["abstain_reasons"],
            "threshold": out["threshold"],
            "model_variants": {
                "company_aware": bool(sc.company_aware),
                "narrative_used": narrative_used,
                "structured_model": sc.primary_model,
                "narrative_model": NARRATIVE_MODEL_VERSION if narrative_used else None,
            },
            "disclaimer": DISCLAIMER,
        }
        if narrative_used and narrative_prob is not None:
            result["narrative_probability"] = narrative_prob
            result["narrative_risk_band"] = risk_band(narrative_prob)
            result["narrative_calibration_bin"] = calibration_bin(narrative_prob, state.cal_rates())
            result["narrative_confidence"] = confidence_band(narrative_prob)[0]
        return result

    @app.post("/similar")
    def similar(req: SimilarRequest, request: Request) -> dict[str, Any]:
        limit_or_429(request, "similar", 30)
        state.ensure_core()
        state.ensure_similar()
        assert state._sim_emb is not None
        sim_cases = state._sim_cases
        sim_emb = state._sim_emb
        sim_hashes = state._sim_hashes
        exclude_id: str | None = None
        q_type: str
        if req.case_id is not None:
            c = state.case_by_id.get(req.case_id)
            if c is None:
                raise HTTPException(
                    status_code=404, detail={"code": "case_not_found", "message": "Unknown demo case id"}
                )
            qtext = str(c.get("narrative_excerpt") or "")
            if not qtext.strip():
                raise HTTPException(
                    status_code=422,
                    detail={"code": "validation_error", "message": "Case has no narrative excerpt"},
                )
            q_type = "case_id"
            exclude_id = req.case_id
        else:
            assert req.narrative is not None
            qtext = req.narrative
            q_type = "narrative"
        qvec = state.embed_texts([qtext])[0]
        qhash = sha256_text(normalize_narrative(qtext))
        exact_known = qhash in sim_hashes
        cos = sim_emb @ qvec
        order = np.argsort(-cos)
        results: list[dict[str, Any]] = []
        for idx in order:
            c = sim_cases[int(idx)]
            if exclude_id is not None and c["case_id"] == exclude_id:
                continue
            results.append(
                {
                    "case_id": c["case_id"],
                    "cosine": round(float(cos[int(idx)]), 6),
                    "cluster_id": c.get("near_dup_cluster_id"),
                    "exact_hash_match": bool(sim_hashes[int(idx)] == qhash),
                    "product": c.get("product"),
                    "risk_band": c.get("risk_band"),
                    "narrative_excerpt": str(c.get("narrative_excerpt") or "")[:300],
                }
            )
            if len(results) >= req.k:
                break
        return {
            "query": {"type": q_type, "exact_hash_known": exact_known},
            "k": req.k,
            "model_version": NARRATIVE_MODEL_VERSION,
            "results": results,
            "note": "Nearest redacted demo cases only; advisory duplicate/template signal; no auto-rejection.",
        }

    @app.post("/extract")
    def extract(req: ExtractRequest, request: Request) -> dict[str, Any]:
        limit_or_429(request, "extract", 5)
        if not gate.try_acquire():
            raise HTTPException(
                status_code=429,
                detail={"code": "extract_busy", "message": "Extractor busy; retry shortly"},
                headers={"Retry-After": "5"},
            )
        t0 = time.time()
        try:
            state.ensure_core()
            llm = state.llm()
            narrative = req.narrative
            try:
                toks = llm.tokenize(narrative.encode("utf-8"), add_bos=False)
            except Exception as exc:
                raise HTTPException(
                    status_code=503, detail={"code": "model_unavailable", "message": "Tokenizer unavailable"}
                ) from exc
            if len(toks) > MAX_EXTRACT_TOKENS:
                raise HTTPException(
                    status_code=422,
                    detail={
                        "code": "token_limit_exceeded",
                        "message": f"Narrative exceeds {MAX_EXTRACT_TOKENS} tokens",
                    },
                )
            raw_text = ""
            parsed: dict[str, Any] | None = None
            valid = False
            err_msg = ""
            for attempt in range(2):
                messages = build_messages(narrative)
                if attempt == 1:
                    messages = messages + [
                        {"role": "assistant", "content": raw_text[:1200]},
                        {
                            "role": "user",
                            "content": "Your previous output failed validation ("
                            + err_msg[:300]
                            + "). Return only the corrected JSON object with exactly the required keys. Every list item needs span_text copied exactly from the narrative.",
                        },
                    ]
                try:
                    try:
                        resp = llm.create_chat_completion(
                            messages=messages,
                            temperature=0.0,
                            top_p=0.9,
                            max_tokens=EXTRACT_MAX_TOKENS,
                            response_format={"type": "json_object"},
                        )
                    except TypeError:
                        resp = llm.create_chat_completion(
                            messages=messages, temperature=0.0, top_p=0.9, max_tokens=EXTRACT_MAX_TOKENS
                        )
                    raw_text = str(resp["choices"][0]["message"]["content"])
                except Exception as exc:
                    raise HTTPException(
                        status_code=503,
                        detail={"code": "extract_failed", "message": "Extractor runtime failure"},
                    ) from exc
                obj = extract_json_object(raw_text)
                if obj is None:
                    err_msg = "invalid_json"
                    valid = False
                    parsed = None
                    continue
                valid, err_msg, parsed = validate_extraction_obj(obj)
                if valid:
                    break
            elapsed = time.time() - t0
            if elapsed > EXTRACT_TIMEOUT_S:
                raise HTTPException(
                    status_code=503,
                    detail={"code": "extract_timeout", "message": "Extraction exceeded internal timeout"},
                    headers={"Retry-After": "5"},
                )
            latency_ms = int(round(elapsed * 1000))
            request.state.model_version = "extractor:" + QMODEL_ID + "@" + QMODEL_REV
            model_obj = {
                "id": QMODEL_ID,
                "revision": QMODEL_REV,
                "base_model_revision": QBASE_REV,
                "quantization": "GGUF Q4_K_M",
                "file": QGGUF_NAME,
            }
            base: dict[str, Any] = {
                "request_id": _rid(request),
                "model": model_obj,
                "latency_ms": latency_ms,
                "experimental": True,
                "disclaimer": "Model-extracted evidence for human review only; not a legal or merit judgment.",
            }
            if not valid or parsed is None:
                base.update(
                    {
                        "schema_valid": False,
                        "error_code": "schema_invalid",
                        "grounding": {
                            "fields_total": 0,
                            "grounded": 0,
                            "ungrounded": 0,
                            "span_grounding_rate": 0.0,
                        },
                        "extraction": None,
                        "evidence_spans": [],
                        "unsupported_fields": [],
                    }
                )
                return base
            verified = canonicalize_extraction(parsed, narrative)
            grounded = verified["extraction"]
            spans: list[str] = []
            seen: set[str] = set()
            for fname in ("dates", "amounts", "companies_mentioned", "relief_requested", "chronology"):
                for item in grounded.get(fname, []):
                    sp = str(item.get("span_text", ""))
                    if sp and sp not in seen:
                        seen.add(sp)
                        spans.append(sp)
            base.update(
                {
                    "schema_valid": True,
                    "grounding": {
                        "fields_total": int(verified["fields_total"]),
                        "grounded": int(verified["grounded"]),
                        "ungrounded": int(verified["ungrounded"]),
                        "span_grounding_rate": float(verified["span_grounding_rate"]),
                    },
                    "extraction": grounded,
                    "evidence_spans": spans,
                    "unsupported_fields": verified["unsupported_fields"],
                }
            )
            return base
        finally:
            gate.release()

    @app.get("/metrics")
    def metrics(request: Request) -> dict[str, Any]:
        state.ensure_core()
        agg = state.aggregate
        cb_path = state.metrics / "calibration_bins.json"
        cb = json.loads(cb_path.read_text(encoding="utf-8")) if cb_path.exists() else {"bins": []}
        return {
            "data_vintage": DATA_VINTAGE,
            "metrics": agg.get("metrics", {}),
            "gates": agg.get("gates", {}),
            "slices": agg.get("slices", {}),
            "curves": agg.get("curves", {}),
            "calibration_bins": cb,
            "demo_counts": agg.get("demo_counts", {}),
            "limitations": agg.get("limitations", []),
            "caveats": "Saved evaluation summaries only; no live recomputation. Test cohort scored once after validation-only selection.",
        }

    @app.get("/audit")
    def audit(request: Request) -> dict[str, Any]:
        state.ensure_core()
        data_manifest = json.loads((state.manifests / "novdec2025.json").read_text(encoding="utf-8"))
        split_manifest = json.loads((state.manifests / "split_manifest.json").read_text(encoding="utf-8"))
        audit_metrics = json.loads((state.metrics / "audit.json").read_text(encoding="utf-8"))
        ver_path = state.metrics / "verification.json"
        verification = (
            json.loads(ver_path.read_text(encoding="utf-8"))
            if ver_path.exists()
            else {"note": "verification.json not yet generated"}
        )
        ledger_path = Path("licenses/ledger.json")
        ledger = json.loads(ledger_path.read_text(encoding="utf-8")) if ledger_path.exists() else {}
        return {
            "data_manifest": data_manifest,
            "verified_counts": audit_metrics.get("verified_counts"),
            "audit_summary": {
                "snapshot": audit_metrics.get("snapshot"),
                "duplicate_analysis": audit_metrics.get("duplicate_analysis"),
                "selection_bias": audit_metrics.get("selection_bias"),
                "concentration": audit_metrics.get("concentration"),
                "redaction": audit_metrics.get("redaction"),
                "all_checks_pass": audit_metrics.get("all_checks_pass"),
            },
            "split_manifest_summary": {
                "protocol": split_manifest.get("protocol"),
                "counts": split_manifest.get("counts") or split_manifest.get("measured"),
                "group_overlap_checks": split_manifest.get("group_overlap_checks"),
            },
            "license_attribution": ledger
            if ledger
            else {"attribution": "CFPB public complaint data; no CFPB endorsement implied."},
            "middleware_limits": {
                "max_body_bytes": MAX_BODY_BYTES,
                "max_narrative_chars": MAX_NARRATIVE_CHARS,
                "max_extract_tokens": MAX_EXTRACT_TOKENS,
                "extract_timeout_s": EXTRACT_TIMEOUT_S,
                "extract_concurrency": "1 single-flight, queue <= 2",
                "rate_limits_per_min": {"score": 60, "similar": 30, "extract": 5},
                "cors_origins": origins,
            },
            "verification": verification,
            "data_vintage": DATA_VINTAGE,
            "pii_policy": "No raw complaint identifiers, raw narratives, or PII in API responses/logs; demo excerpts redacted <=700 chars; narrative inputs hashed for metadata logging only.",
        }

    app.state.lab = state
    return app


app = create_app()
