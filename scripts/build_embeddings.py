"""Compute frozen MiniLM embeddings for unique normalized narrative hashes."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import time
from pathlib import Path
from typing import Any

import numpy as np

from complaintops.config import artifact_dir, manifest_dir

MODELS_DIR = artifact_dir() / "models"
os.environ.setdefault("HF_HOME", str(MODELS_DIR / "hf_cache"))
EMBED_REPO = "sentence-transformers/all-MiniLM-L6-v2"
EMBED_REV = "1110a243fdf4706b3f48f1d95db1a4f5529b4d41"


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def _update_models_manifest(section: str, data: dict[str, Any]) -> None:
    p = manifest_dir() / "models.json"
    cur = json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}
    cur[section] = data
    p.write_text(json.dumps(cur, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--batch-size", type=int, default=128)
    parser.add_argument("--limit", type=int, default=0)
    args = parser.parse_args()
    from sentence_transformers import SentenceTransformer

    from complaintops.data import load_base

    t0 = time.time()
    df = load_base(columns=["group_key", "Consumer complaint narrative", "has_narrative", "split", "y"])
    narr = (
        df[df["has_narrative"]].drop_duplicates("group_key").sort_values("group_key").reset_index(drop=True)
    )
    if args.limit:
        narr = narr.head(args.limit)
    keys = narr["group_key"].tolist()
    texts = narr["Consumer complaint narrative"].astype(str).tolist()
    print(f"unique normalized narrative hashes to embed: {len(keys)}", flush=True)

    model_path = MODELS_DIR / "embedding_minilm_embeddings.npy"
    keys_path = MODELS_DIR / "embedding_minilm_keys.json"
    if model_path.exists() and keys_path.exists():
        existing_keys = json.loads(keys_path.read_text(encoding="utf-8"))
        if existing_keys == keys:
            print("cached embeddings match keys; reusing", flush=True)
            _register(model_path, keys_path, len(keys), 0.0)
            return 0

    model = SentenceTransformer(EMBED_REPO, revision=EMBED_REV, device="cpu")
    model.max_seq_length = 256
    t1 = time.time()
    emb = model.encode(
        texts,
        batch_size=args.batch_size,
        normalize_embeddings=True,
        convert_to_numpy=True,
        show_progress_bar=False,
    ).astype(np.float32)
    secs = time.time() - t1
    MODELS_DIR.mkdir(parents=True, exist_ok=True)
    np.save(model_path, emb)
    keys_path.write_text(json.dumps(keys), encoding="utf-8")
    _register(model_path, keys_path, len(keys), secs)
    print(
        json.dumps(
            {
                "n": len(keys),
                "dim": int(emb.shape[1]),
                "seconds": round(secs, 1),
                "total_seconds": round(time.time() - t0, 1),
            }
        )
    )
    return 0


def _register(model_path: Path, keys_path: Path, n: int, secs: float) -> None:
    # locate cached snapshot files for hash provenance
    hf_home = Path(os.environ["HF_HOME"])
    snap_dirs = sorted(hf_home.glob("hub/models--sentence-transformers--all-MiniLM-L6-v2/snapshots/*"))
    files: dict[str, dict[str, Any]] = {}
    if snap_dirs:
        for f in sorted(snap_dirs[-1].iterdir()):
            if f.is_file():
                files[f.name] = {"bytes": f.stat().st_size, "sha256": sha256_file(f)}
    _update_models_manifest(
        "embedding",
        {
            "id": EMBED_REPO,
            "revision": EMBED_REV,
            "license": "Apache-2.0",
            "role": "frozen narrative embeddings; MiniLM+logistic head; near-duplicate similarity",
            "max_seq_length": 256,
            "output": {
                "path": str(model_path.name),
                "bytes": model_path.stat().st_size,
                "sha256": sha256_file(model_path),
                "n_vectors": n,
            },
            "keys_path": keys_path.name,
            "snapshot_files": files,
            "encode_seconds": round(secs, 2),
            "hf_home": str(hf_home),
        },
    )


if __name__ == "__main__":
    raise SystemExit(main())
