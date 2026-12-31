"""Stage the exact, ignored runtime artifacts for the API Docker image.

Run before ``docker compose build``. Model weights are never copied into Git;
only the pinned MiniLM snapshot is dereferenced into a portable HF cache layout.
"""

from __future__ import annotations

import hashlib
import json
import shutil
from pathlib import Path

from complaintops.config import artifact_dir

EMBED_REV = "1110a243fdf4706b3f48f1d95db1a4f5529b4d41"
MINILM = "models--sentence-transformers--all-MiniLM-L6-v2"
SNAPSHOT_REL = Path("hf_cache") / "hub" / MINILM / "snapshots" / EMBED_REV
GGUF = "qwen2.5-1.5b-instruct-q4_k_m.gguf"
MODEL_FILES = (
    "structured_bundle.json",
    "M1_gbdt_company_aware.txt",
    "ai_bundle.json",
    "embedding_minilm_keys.json",
    "embedding_minilm_embeddings.npy",
)
SKIP_SNAPSHOT = {"pytorch_model.bin", "tf_model.h5", "rust_model.ot"}
SKIP_DIRS = {"onnx", "openvino", ".cache"}


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def copy_verified(src: Path, dst: Path) -> dict[str, object]:
    if not src.is_file():
        raise FileNotFoundError(f"Required Docker asset missing: {src}")
    dst.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(src, dst)
    if src.stat().st_size != dst.stat().st_size or sha256(src) != sha256(dst):
        raise RuntimeError(f"Docker asset copy verification failed: {src}")
    return {"path": dst.name, "bytes": dst.stat().st_size, "sha256": sha256(dst)}


def copy_tree(src: Path, dst: Path) -> int:
    count = 0
    for p in sorted(src.rglob("*")):
        rel = p.relative_to(src)
        if any(part in SKIP_DIRS for part in rel.parts):
            continue
        if p.is_file():
            copy_verified(p, dst / rel)
            count += 1
    return count


def main() -> int:
    root = artifact_dir()
    out = root / "docker_assets"
    if out.exists():
        shutil.rmtree(out)
    checks: list[dict[str, object]] = []
    for name in MODEL_FILES:
        checks.append(copy_verified(root / "models" / name, out / "models" / name))
    checks.append(copy_verified(root / "models" / "gguf" / GGUF, out / "models" / "gguf" / GGUF))
    checks.append(copy_verified(root / "gates.json", out / "gates.json"))
    n_dirs = 0
    for dirname in ("metrics", "curves", "slices", "demo"):
        n_dirs += copy_tree(root / dirname, out / dirname)
    snapshot = root / "models" / SNAPSHOT_REL
    if not snapshot.is_dir():
        raise FileNotFoundError(f"Pinned MiniLM snapshot missing: {snapshot}")
    n_snapshot = 0
    for src in sorted(snapshot.rglob("*")):
        rel = src.relative_to(snapshot)
        if any(part in SKIP_DIRS for part in rel.parts) or src.name in SKIP_SNAPSHOT:
            continue
        if src.is_file():
            checks.append(copy_verified(src, out / "models" / SNAPSHOT_REL / rel))
            n_snapshot += 1
    total_bytes = sum(p.stat().st_size for p in out.rglob("*") if p.is_file())
    manifest = {
        "source_artifact_dir": str(root),
        "embedding_revision": EMBED_REV,
        "core_asset_hashes": checks,
        "directory_files": n_dirs,
        "minilm_snapshot_files": n_snapshot,
        "total_bytes": total_bytes,
    }
    (root / "tmp").mkdir(parents=True, exist_ok=True)
    (root / "tmp" / "docker_assets_manifest.json").write_text(
        json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    print(json.dumps({"output": str(out), "total_bytes": total_bytes, "minilm_files": n_snapshot}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
