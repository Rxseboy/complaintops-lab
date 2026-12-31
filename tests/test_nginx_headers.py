"""Contract tests for Nginx security headers: one copy on every served location."""

from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
NGINX = (ROOT / "docker/nginx.conf").read_text(encoding="utf-8")
SNIPPET = (ROOT / "docker/security-headers.conf").read_text(encoding="utf-8")

REQUIRED_HEADERS = {
    "X-Content-Type-Options",
    "X-Frame-Options",
    "Referrer-Policy",
    "Permissions-Policy",
    "Content-Security-Policy",
}


def test_security_snippet_has_each_required_header_exactly_once():
    names = re.findall(r"^add_header\s+([^\s]+)", SNIPPET, flags=re.MULTILINE)
    assert set(names) == REQUIRED_HEADERS
    assert len(names) == len(REQUIRED_HEADERS)
    assert "always;" in SNIPPET


def test_every_location_includes_snippet_once_and_no_inline_security_headers():
    locations = re.findall(r"location\s+[^{]+\{([^}]*)\}", NGINX, flags=re.DOTALL)
    assert locations, "no nginx locations found"
    for body in locations:
        includes = body.count("include /etc/nginx/snippets/security-headers.conf;")
        assert includes == 1, body
    assert "add_header X-Frame-Options" not in NGINX
    assert "add_header Content-Security-Policy" not in NGINX
    api = NGINX.split("location /api/", 1)[1].split("location / ", 1)[0]
    for upstream_header in (
        "X-Content-Type-Options",
        "X-Frame-Options",
        "Referrer-Policy",
    ):
        assert f"proxy_hide_header {upstream_header};" in api
