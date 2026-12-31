"""Allowlisted snapshot fetch, byte/SHA-256 verification, and provenance manifest."""

from __future__ import annotations

import argparse
import datetime as dt
import json
import platform
import shutil
import sys
import urllib.parse
import urllib.request
import zipfile
from pathlib import Path
from typing import Any

from complaintops import __version__
from complaintops.config import load_config, manifest_dir, seed
from complaintops.data import raw_zip_path, verify_snapshot, write_manifest

ALLOWLISTED_HOSTS = {"files.consumerfinance.gov"}


def _download(url: str, dest: Path) -> int:
    req = urllib.request.Request(
        url, headers={"User-Agent": "complaintops-lab/1.0 (offline benchmark build)"}
    )
    with urllib.request.urlopen(req, timeout=120) as resp:  # noqa: S310 - allowlisted host checked by caller
        status = int(resp.status)
        if status != 200:
            raise RuntimeError(f"Unexpected HTTP status {status} for {url}")
        tmp = dest.with_suffix(".part")
        with tmp.open("wb") as out:
            shutil.copyfileobj(resp, out, length=1 << 20)
        tmp.replace(dest)
    return status


def fetch(profile: str = "novdec2025", allow_fallback: bool = False) -> dict[str, Any]:
    cfg = load_config()["data"]
    if profile != "novdec2025":
        raise ValueError(f"Unsupported profile {profile}")
    url = str(cfg["source_url"])
    host = urllib.parse.urlparse(url).hostname or ""
    if host not in ALLOWLISTED_HOSTS:
        raise ValueError(f"URL host not allowlisted: {host}")
    dest = raw_zip_path()
    expected_bytes = int(cfg["expected_bytes"])
    expected_sha = str(cfg["expected_sha256"])
    http_status: int | None = None
    downloaded = False
    if dest.exists():
        try:
            verify_snapshot(dest)
        except ValueError:
            dest.unlink()
    if not dest.exists():
        http_status = _download(url, dest)
        downloaded = True
    try:
        info = verify_snapshot(dest)
    except Exception as exc:  # fail closed
        if dest.exists():
            dest.unlink()
        print(f"FAIL: snapshot verification failed: {exc}", file=sys.stderr)
        if allow_fallback:
            raise RuntimeError(
                "Fallback S9 requires explicit re-audit and relabel; not auto-applied"
            ) from exc
        raise
    with zipfile.ZipFile(dest) as zf:
        members = [i for i in zf.infolist() if i.filename.lower().endswith(".csv")]
        if len(members) != 1:
            raise RuntimeError(f"Expected exactly one CSV member; got {[m.filename for m in members]}")
        uncompressed = int(members[0].file_size)
        member_name = members[0].filename
    if uncompressed != int(cfg["expected_uncompressed_bytes"]):
        raise RuntimeError(f"Uncompressed bytes mismatch: {uncompressed}")
    manifest: dict[str, Any] = {
        "schema_version": "1.0",
        "snapshot_id": profile,
        "source_url": url,
        "source_host": host,
        "file_name": dest.name,
        "http_status": http_status,
        "downloaded_this_run": downloaded,
        "bytes": info["bytes"],
        "expected_bytes": expected_bytes,
        "sha256": info["sha256"],
        "expected_sha256": expected_sha,
        "uncompressed_bytes": uncompressed,
        "zip_member": member_name,
        "verified": True,
        "fallback_used": False,
        "fallback_policy": cfg["fallback_policy"],
        "fetched_at": dt.datetime.now(dt.UTC).isoformat(),
        "tool_versions": {
            "python": platform.python_version(),
            "complaintops": __version__,
            "platform": platform.platform(),
        },
        "seed": seed(),
        "cache_dir_env": "COMPLAINTOPS_DATA_DIR",
        "raw_data_committed": False,
    }
    out = write_manifest(manifest, "novdec2025.json")
    manifest["manifest_path"] = str(out.relative_to(manifest_dir().parents[1]))
    return manifest


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--profile", default="novdec2025")
    parser.add_argument("--allow-fallback", action="store_true")
    args = parser.parse_args()
    manifest = fetch(args.profile, args.allow_fallback)
    print(
        json.dumps(
            {"verified": manifest["verified"], "bytes": manifest["bytes"], "sha256": manifest["sha256"]},
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
