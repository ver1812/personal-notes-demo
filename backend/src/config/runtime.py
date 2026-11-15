"""Validated runtime configuration; errors deliberately omit environment values."""

import ipaddress
import re
import ssl
from urllib.parse import urlsplit

from django.core.exceptions import ImproperlyConfigured
from psycopg.conninfo import conninfo_to_dict


def required(env, name):
    value = env.get(name, "").strip()
    if not value:
        raise ImproperlyConfigured(f"Missing required setting: {name}")
    return value


def local_database(env):
    return {
        "ENGINE": "django.db.backends.postgresql",
        "NAME": required(env, "POSTGRES_DB"),
        "USER": required(env, "POSTGRES_USER"),
        "PASSWORD": required(env, "POSTGRES_PASSWORD"),
        "HOST": env.get("POSTGRES_HOST", "db"),
        "PORT": env.get("POSTGRES_PORT", "5432"),
    }


def proxy_identity(env):
    mode = env.get("DJANGO_PROXY_MODE", "cidr")
    if mode not in {"cidr", "render"}:
        raise ImproperlyConfigured("DJANGO_PROXY_MODE must be cidr or render")
    host = env.get("RENDER_EXTERNAL_HOSTNAME", "")
    if mode == "render":
        valid = (
            env.get("RENDER") == "true"
            and env.get("RENDER_SERVICE_TYPE") == "web"
            and re.fullmatch(r"[a-z0-9-]+\.onrender\.com", host)
        )
        if not valid:
            raise ImproperlyConfigured("Render HTTPS mode requires the Render web-service boundary")
    return mode, host


def allowed_hosts(env, mode, render_host):
    value = env.get("DJANGO_ALLOWED_HOSTS") or (render_host if mode == "render" else "")
    hosts = required({"DJANGO_ALLOWED_HOSTS": value}, "DJANGO_ALLOWED_HOSTS").split(",")
    for host in hosts:
        if not re.fullmatch(r"[a-zA-Z0-9](?:[a-zA-Z0-9.-]*[a-zA-Z0-9])?", host) or ".." in host:
            raise ImproperlyConfigured("DJANGO_ALLOWED_HOSTS requires exact hostnames")
    if mode == "render" and render_host not in hosts:
        raise ImproperlyConfigured("Allowed hosts must include the Render service hostname")
    return hosts


def valid_origin(origin, hosts):
    try:
        parsed = urlsplit(origin)
        return (
            parsed.scheme == "https"
            and parsed.hostname in hosts
            and parsed.netloc == parsed.hostname
            and not parsed.path
            and not parsed.query
            and not parsed.fragment
        )
    except ValueError:
        return False


def trusted_origins(env, mode, render_host, hosts):
    value = env.get("DJANGO_CSRF_TRUSTED_ORIGINS") or (
        f"https://{render_host}" if mode == "render" else ""
    )
    origins = required({"DJANGO_CSRF_TRUSTED_ORIGINS": value}, "DJANGO_CSRF_TRUSTED_ORIGINS").split(
        ","
    )
    if not all(valid_origin(origin, hosts) for origin in origins):
        raise ImproperlyConfigured("CSRF origins must be explicit HTTPS allowed-host origins")
    return origins


def trusted_networks(env):
    try:
        networks = tuple(
            ipaddress.ip_network(v.strip())
            for v in required(env, "DJANGO_TRUSTED_PROXY_CIDRS").split(",")
        )
        if any(n.prefixlen == 0 for n in networks):
            raise ValueError
    except ValueError:
        raise ImproperlyConfigured("Proxy trust requires explicit, verified CIDR ranges") from None
    return networks


def validate_database_parameters(db):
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
    if set(db) - allowed or any(not db.get(k) for k in ("dbname", "user", "password", "host")):
        raise ValueError
    if db.get("sslmode") != "verify-full" or "," in db["host"] or "/" in db["host"]:
        raise ValueError
    if db.get("channel_binding", "require") != "require":
        raise ValueError
    if db.get("connect_timeout", "10") != "10":
        raise ValueError


def production_database(env):
    url = required(env, "DATABASE_URL")
    try:
        if not url.startswith(("postgresql://", "postgres://")):
            raise ValueError
        db = conninfo_to_dict(url)
        validate_database_parameters(db)
    except Exception:
        raise ImproperlyConfigured(
            "DATABASE_URL requires PostgreSQL with verify-full TLS"
        ) from None
    root = db.get("sslrootcert", "system")
    if root == "system":
        # The binary libpq wheel's OpenSSL defaults can differ from the image's OS store.
        root = ssl.get_default_verify_paths().cafile
        if not root:
            raise ImproperlyConfigured("Production requires an available trusted CA bundle")
    return {
        "ENGINE": "django.db.backends.postgresql",
        "NAME": db["dbname"],
        "USER": db["user"],
        "PASSWORD": db["password"],
        "HOST": db["host"],
        "PORT": db.get("port", "5432"),
        "CONN_MAX_AGE": 0,
        "OPTIONS": {
            "sslmode": "verify-full",
            "sslrootcert": root,
            "channel_binding": "require",
            "connect_timeout": 10,
        },
    }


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
        result["DATABASES"] = {"default": local_database(env)}
        return result
    if len(secret) < 50 or len(set(secret)) < 5 or secret.startswith(("local-", "build-")):
        raise ImproperlyConfigured("Production requires a strong generated DJANGO_SECRET_KEY")
    proxy_mode, render_host = proxy_identity(env)
    result["RENDER_HTTPS_ONLY"] = proxy_mode == "render"
    hosts = allowed_hosts(env, proxy_mode, render_host)
    result["ALLOWED_HOSTS"] = hosts
    result["CSRF_TRUSTED_ORIGINS"] = trusted_origins(env, proxy_mode, render_host, hosts)
    if proxy_mode == "cidr":
        result["TRUSTED_PROXY_NETWORKS"] = trusted_networks(env)
    result["DATABASES"] = {"default": production_database(env)}
    return result
