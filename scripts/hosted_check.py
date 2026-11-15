"""Read-only checks against the real 1B HTTPS origin; never accepts credentials."""

import argparse
import json
import re
import ssl
import time
import urllib.error
import urllib.request
from urllib.parse import urlsplit

HEALTH_PATH = "/api/health/"


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, request, response, code, message, headers, new_url):
        return None


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("origin", help="Actual HTTPS origin, with no path or credentials")
    args = parser.parse_args()
    origin = urlsplit(args.origin)
    if (
        origin.scheme != "https"
        or not origin.hostname
        or origin.username
        or origin.password
        or origin.path not in {"", "/"}
        or origin.query
        or origin.fragment
    ):
        parser.error("Use an HTTPS origin without credentials, query strings or a path")
    base = f"https://{origin.netloc}"
    context = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
    context.load_default_certs()
    context.verify_mode = ssl.CERT_REQUIRED
    context.check_hostname = True
    opener = urllib.request.build_opener(NoRedirect(), urllib.request.HTTPSHandler(context=context))

    def request(path, status=200, headers=None, https=True):
        # Deliberately probe HTTP only to assert that the real edge redirects to HTTPS.
        url = (
            base if https else f"http://{origin.netloc}"  # NOSONAR: deliberate HTTP-to-HTTPS test
        ) + path
        started = time.monotonic()
        try:
            response = opener.open(urllib.request.Request(url, headers=headers or {}), timeout=120)
        except urllib.error.HTTPError as error:
            response = error
        with response:
            body = response.read().decode()
            assert response.status == status, f"Unexpected status for {path}: {response.status}"
            result_headers = response.headers
        print(f"PASS {path}: {status}; {time.monotonic() - started:.2f}s", flush=True)
        return result_headers, body

    def secure_headers(headers):
        assert "max-age=" in headers.get("Strict-Transport-Security", ""), "Missing HSTS"
        assert headers.get("X-Content-Type-Options") == "nosniff"
        assert headers.get("X-Frame-Options") == "DENY"
        assert headers.get("Referrer-Policy") == "no-referrer"
        csp = headers.get("Content-Security-Policy", "")
        assert "script-src 'self'" in csp and "frame-ancestors 'none'" in csp
        assert "unsafe-inline" not in csp and "unsafe-eval" not in csp

    headers, body = request(HEALTH_PATH)
    assert json.loads(body) == {"status": "ok"}
    assert headers.get("Cache-Control") == "no-store"
    secure_headers(headers)
    headers, body = request("/workspace/notes")
    assert 'id="root"' in body
    secure_headers(headers)
    assets = re.findall(r'(?:src|href)="(/assets/[^\"]+)"', body)
    assert assets, "No compiled shell assets"
    for asset in assets:
        headers, _ = request(asset)
        secure_headers(headers)
    headers, body = request("/api/missing/", 404)
    assert json.loads(body) == {"detail": "Not found."}
    assert headers.get("Cache-Control") == "no-store"
    secure_headers(headers)
    headers, _ = request("/assets/missing.js", 404)
    secure_headers(headers)
    request("/admin/", 404)
    for proto in ["http", "https,http", "nonsense"]:
        request(
            HEALTH_PATH,
            headers={
                "X-Forwarded-Proto": proto,
                "X-Forwarded-Host": "untrusted.invalid",
                "X-Forwarded-For": "192.0.2.1",
            },
        )
    # The edge must redirect HTTP even when the caller claims forwarded HTTPS.
    headers, _ = request(HEALTH_PATH, 301, {"X-Forwarded-Proto": "https"}, https=False)
    assert headers.get("Location") == base + HEALTH_PATH
    print("PASS real-origin HTTP checks (certificate validation enabled)", flush=True)
    print(
        "Still verify provider billing, database TLS, redeploy persistence "
        "and an observed cold start.",
        flush=True,
    )


if __name__ == "__main__":
    main()
