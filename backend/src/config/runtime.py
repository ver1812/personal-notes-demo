"""Validated runtime configuration; errors deliberately omit environment values."""

import ipaddress
import re
from urllib.parse import urlsplit

from django.core.exceptions import ImproperlyConfigured
from psycopg.conninfo import conninfo_to_dict


def required(env, name):
    value = env.get(name, "").strip()
    if not value:
        raise ImproperlyConfigured(f"Missing required setting: {name}")
    return value


def configuration(env):
    mode = env.get("DJANGO_ENV", "local")
    if mode not in {"local", "production"}:
        raise ImproperlyConfigured("DJANGO_ENV must be local or production")
    if env.get("RENDER") and mode != "production":
        raise ImproperlyConfigured("Hosted runtime requires DJANGO_ENV=production")
    production = mode == "production"
    secret = required(env, "DJANGO_SECRET_KEY")
    result = {
        "PRODUCTION": production,
        "SECRET_KEY": secret,
        "DEBUG": False,
        "ALLOWED_HOSTS": ["localhost", "127.0.0.1", "testserver"],
        "CSRF_TRUSTED_ORIGINS": [],
        "TRUSTED_PROXY_NETWORKS": (),
        "RENDER_HTTPS_ONLY": False,
        "SECURE_PROXY_SSL_HEADER": None,
        "SECURE_SSL_REDIRECT": production,
        "SECURE_HSTS_SECONDS": 31536000 if production else 0,
        "SECURE_HSTS_INCLUDE_SUBDOMAINS": production,
        "SECURE_HSTS_PRELOAD": production,
        "SESSION_COOKIE_SECURE": production,
        "SESSION_COOKIE_HTTPONLY": True,
        "SESSION_COOKIE_SAMESITE": "Lax",
        "CSRF_COOKIE_SECURE": production,
        "SECURE_CONTENT_TYPE_NOSNIFF": True,
        "SECURE_REFERRER_POLICY": "no-referrer",
        "X_FRAME_OPTIONS": "DENY",
    }
    if not production:
        result["DATABASES"] = {
            "default": {
                "ENGINE": "django.db.backends.postgresql",
                "NAME": required(env, "POSTGRES_DB"),
                "USER": required(env, "POSTGRES_USER"),
                "PASSWORD": required(env, "POSTGRES_PASSWORD"),
                "HOST": env.get("POSTGRES_HOST", "db"),
                "PORT": env.get("POSTGRES_PORT", "5432"),
            }
        }
        return result
    if len(secret) < 50 or len(set(secret)) < 5 or secret.startswith(("local-", "build-")):
        raise ImproperlyConfigured("Production requires a strong generated DJANGO_SECRET_KEY")
    proxy_mode = env.get("DJANGO_PROXY_MODE", "cidr")
    if proxy_mode not in {"cidr", "render"}:
        raise ImproperlyConfigured("DJANGO_PROXY_MODE must be cidr or render")
    render_host = env.get("RENDER_EXTERNAL_HOSTNAME", "")
    if proxy_mode == "render":
        if (
            env.get("RENDER") != "true"
            or env.get("RENDER_SERVICE_TYPE") != "web"
            or not re.fullmatch(r"[a-z0-9-]+\.onrender\.com", render_host)
        ):
            raise ImproperlyConfigured("Render HTTPS mode requires the Render web-service boundary")
        result["RENDER_HTTPS_ONLY"] = True
    host_value = env.get("DJANGO_ALLOWED_HOSTS") or (render_host if proxy_mode == "render" else "")
    hosts = required({"DJANGO_ALLOWED_HOSTS": host_value}, "DJANGO_ALLOWED_HOSTS").split(",")
    if any(
        not re.fullmatch(r"[a-zA-Z0-9](?:[a-zA-Z0-9.-]*[a-zA-Z0-9])?", h.strip())
        or ".." in h
        or h.strip() != h
        for h in hosts
    ):
        raise ImproperlyConfigured("DJANGO_ALLOWED_HOSTS requires exact hostnames")
    result["ALLOWED_HOSTS"] = hosts
    if proxy_mode == "render" and render_host not in hosts:
        raise ImproperlyConfigured("Allowed hosts must include the Render service hostname")
    origin_value = env.get("DJANGO_CSRF_TRUSTED_ORIGINS") or (
        f"https://{render_host}" if proxy_mode == "render" else ""
    )
    origins = required(
        {"DJANGO_CSRF_TRUSTED_ORIGINS": origin_value}, "DJANGO_CSRF_TRUSTED_ORIGINS"
    ).split(",")
    for origin in origins:
        try:
            parsed = urlsplit(origin)
            valid = (
                parsed.scheme == "https"
                and parsed.hostname in hosts
                and parsed.netloc == parsed.hostname
                and not parsed.path
                and not parsed.query
                and not parsed.fragment
            )
        except ValueError:
            valid = False
        if not valid:
            raise ImproperlyConfigured("CSRF origins must be explicit HTTPS allowed-host origins")
    result["CSRF_TRUSTED_ORIGINS"] = origins
    if proxy_mode == "cidr":
        try:
            networks = tuple(
                ipaddress.ip_network(v.strip())
                for v in required(env, "DJANGO_TRUSTED_PROXY_CIDRS").split(",")
            )
            if any(n.prefixlen == 0 for n in networks):
                raise ValueError
        except ValueError:
            raise ImproperlyConfigured(
                "Proxy trust requires explicit, verified CIDR ranges"
            ) from None
        result["TRUSTED_PROXY_NETWORKS"] = networks
    try:
        url = required(env, "DATABASE_URL")
        if not url.startswith(("postgresql://", "postgres://")):
            raise ValueError
        db = conninfo_to_dict(url)
        if any(not db.get(k) for k in ("dbname", "user", "password", "host")):
            raise ValueError
        if db.get("sslmode") != "verify-full":
            raise ValueError
        allowed = {
            "dbname",
            "user",
            "password",
            "host",
            "port",
            "sslmode",
            "sslrootcert",
            "channel_binding",
            "connect_timeout",
        }
        if set(db) - allowed or "," in db["host"] or "/" in db["host"]:
            raise ValueError
        if db.get("channel_binding", "require") != "require":
            raise ValueError
        if db.get("connect_timeout", "10") != "10":
            raise ValueError
    except ImproperlyConfigured:
        raise
    except Exception:
        raise ImproperlyConfigured(
            "DATABASE_URL requires PostgreSQL with verify-full TLS"
        ) from None
    result["DATABASES"] = {
        "default": {
            "ENGINE": "django.db.backends.postgresql",
            "NAME": db["dbname"],
            "USER": db["user"],
            "PASSWORD": db["password"],
            "HOST": db["host"],
            "PORT": db.get("port", "5432"),
            "CONN_MAX_AGE": 0,
            "OPTIONS": {
                "sslmode": "verify-full",
                "sslrootcert": db.get("sslrootcert", "system"),
                "channel_binding": "require",
                "connect_timeout": 10,
            },
        }
    }
    return result
