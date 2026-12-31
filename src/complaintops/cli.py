"""Command-line entry point for ComplaintOps Lab."""

from __future__ import annotations

import argparse
import json
import os
import sys


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="complaintops", description="ComplaintOps Lab offline historical benchmark"
    )
    sub = parser.add_subparsers(dest="command", required=True)
    serve = sub.add_parser("serve", help="Run the local FastAPI service")
    serve.add_argument("--host", default=os.environ.get("COMPLAINTOPS_API_HOST", "0.0.0.0"))
    serve.add_argument("--port", type=int, default=int(os.environ.get("COMPLAINTOPS_API_PORT", "8000")))
    sub.add_parser("doctor", help="Check artifact integrity and model loading")
    sub.add_parser("version", help="Print package version")
    args = parser.parse_args(argv)

    if args.command == "version":
        print("complaintops 1.0.0")
        return 0
    if args.command == "doctor":
        from complaintops.api.app import AppState

        ok, payload = AppState().health()
        print(
            json.dumps(
                {
                    "ok": ok,
                    "status": payload.get("status"),
                    "degraded_reasons": payload.get("degraded_reasons", []),
                },
                indent=2,
            )
        )
        return 0 if ok else 1
    if args.command == "serve":
        import uvicorn

        uvicorn.run("complaintops.api.app:app", host=args.host, port=args.port, access_log=False)
        return 0
    return 2


if __name__ == "__main__":
    sys.exit(main())
