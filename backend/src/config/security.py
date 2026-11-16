"""Headers and proxy trust, applied outside WhiteNoise and redirect middleware."""

import ipaddress
import logging

from django.conf import settings

CSP = (
    "default-src 'none'; script-src 'self'; style-src 'self'; style-src-attr 'none'; "
    "connect-src 'self'; font-src 'self'; img-src 'none'; object-src 'none'; "
    "base-uri 'none'; form-action 'self'; frame-ancestors 'none'"
)


class TrustedProxyMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        try:
            peer = ipaddress.ip_address(request.META.get("REMOTE_ADDR", ""))
            trusted = any(peer in network for network in settings.TRUSTED_PROXY_NETWORKS)
        except ValueError:
            trusted = False
        proto = request.META.pop("HTTP_X_FORWARDED_PROTO", "")
        # Render's public edge overwrites CF-Connecting-IP. Never parse the
        # caller-controlled left side of X-Forwarded-For.
        edge_ip = request.META.pop("HTTP_CF_CONNECTING_IP", "")
        request.META.pop("HTTP_X_FORWARDED_HOST", None)
        request.META.pop("HTTP_X_FORWARDED_FOR", None)
        request.client_ip = str(peer) if trusted else "0.0.0.0"
        if not settings.PRODUCTION:
            request.client_ip = request.META.get("REMOTE_ADDR", "0.0.0.0")
        if settings.RENDER_HTTPS_ONLY:
            try:
                request.client_ip = str(ipaddress.ip_address(edge_ip))
            except ValueError:
                # Missing/ambiguous edge identity shares a restrictive bucket.
                request.client_ip = "0.0.0.0"
        if settings.RENDER_HTTPS_ONLY:
            # Render Free forces public HTTPS and rejects private-network ingress.
            # Do not consult client-supplied forwarding headers in this mode.
            request.META["wsgi.url_scheme"] = "https"
        elif trusted and proto in {"https", "http"}:
            request.META["wsgi.url_scheme"] = proto
        return self.get_response(request)


class SecurityHeadersMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        response = self.get_response(request)
        response["Content-Security-Policy"] = CSP
        response["Permissions-Policy"] = "camera=(), microphone=(), geolocation=()"
        response["X-Frame-Options"] = "DENY"
        response["X-Content-Type-Options"] = "nosniff"
        response["Referrer-Policy"] = "no-referrer"
        if request.path == "/api" or request.path.startswith("/api/"):
            response["Cache-Control"] = "no-store"
            if request.path.startswith("/api/notes/"):
                # Preserve strong revision ETags through transforming reverse proxies.
                response["Cache-Control"] += ", no-transform"
        return response


class SafeFormatter(logging.Formatter):
    """Never format request text, query strings, credentials or exception values."""

    def format(self, record):
        return f"{record.levelname} {record.name}: event details suppressed"
