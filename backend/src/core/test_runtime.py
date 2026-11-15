import io
import logging
import os
import runpy
import ssl
import subprocess
import sys
import tempfile
from contextlib import redirect_stdout
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from config.runtime import configuration
from config.security import CSP, SafeFormatter
from django.core.exceptions import ImproperlyConfigured
from django.test import Client, SimpleTestCase, override_settings

BASE = Path(__file__).resolve().parents[2]


def production_env():
    return {
        "DJANGO_ENV": "production",
        "DJANGO_SECRET_KEY": "disposable-test-key-0123456789-abcdefghijklmnopqrstuvwxyz-ABCDEF",
        "DJANGO_ALLOWED_HOSTS": "notes.example.test",
        "DJANGO_CSRF_TRUSTED_ORIGINS": "https://notes.example.test",
        "DJANGO_TRUSTED_PROXY_CIDRS": "10.12.0.0/16",
        "DATABASE_URL": "postgresql://notes:sentinel-password@db.example.test/notes?sslmode=verify-full",
    }


class RuntimeConfigurationTests(SimpleTestCase):
    def test_production_requires_explicit_settings(self):
        for key in production_env():
            if key == "DJANGO_ENV":
                continue
            env = production_env()
            del env[key]
            with self.subTest(key=key), self.assertRaises(ImproperlyConfigured):
                configuration(env)

    def test_hosted_runtime_cannot_fall_back_to_local(self):
        env = production_env()
        env.update(RENDER="true", DJANGO_ENV="local")
        with self.assertRaises(ImproperlyConfigured):
            configuration(env)

    def test_insecure_or_ambiguous_configuration_is_rejected_without_values(self):
        cases = [
            ("DJANGO_ENV", "typo"),
            ("DJANGO_SECRET_KEY", "sentinel-password"),
            ("DJANGO_ALLOWED_HOSTS", "*"),
            ("DJANGO_ALLOWED_HOSTS", ".example.test"),
            ("DJANGO_ALLOWED_HOSTS", "https://notes.example.test"),
            ("DJANGO_CSRF_TRUSTED_ORIGINS", "http://notes.example.test"),
            ("DJANGO_CSRF_TRUSTED_ORIGINS", "https://other.example.test"),
            ("DJANGO_TRUSTED_PROXY_CIDRS", "0.0.0.0/0"),
            ("DJANGO_TRUSTED_PROXY_CIDRS", "::/0"),
            ("DATABASE_URL", "postgresql://notes:sentinel-password@db/notes?sslmode=require"),
            ("DATABASE_URL", "postgresql://notes:sentinel-password@db/notes?sslmode=disable"),
            (
                "DATABASE_URL",
                "postgresql://notes:sentinel-password@db/notes?sslmode=verify-full&hostaddr=1.2.3.4",
            ),
            (
                "DATABASE_URL",
                "postgresql://notes:sentinel-password@db/notes?sslmode=verify-full&channel_binding=disable",
            ),
            (
                "DATABASE_URL",
                "postgresql://notes:sentinel-password@db/notes?sslmode=verify-full&connect_timeout=0",
            ),
        ]
        for key, value in cases:
            env = {**production_env(), key: value}
            with self.subTest(key=key, value=value):
                with self.assertRaises(ImproperlyConfigured) as caught:
                    configuration(env)
                self.assertNotIn("sentinel-password", str(caught.exception))

    def test_production_uses_verified_tls_and_secure_defaults(self):
        config = configuration(production_env())
        db = config["DATABASES"]["default"]
        self.assertEqual(
            db["OPTIONS"],
            {
                "sslmode": "verify-full",
                "sslrootcert": ssl.get_default_verify_paths().cafile,
                "channel_binding": "require",
                "connect_timeout": 10,
            },
        )
        self.assertFalse(config["DEBUG"])
        self.assertTrue(config["SECURE_SSL_REDIRECT"])
        self.assertTrue(config["SESSION_COOKIE_SECURE"])
        self.assertTrue(config["SESSION_COOKIE_HTTPONLY"])
        self.assertTrue(config["CSRF_COOKIE_SECURE"])
        self.assertEqual(config["SESSION_COOKIE_SAMESITE"], "Lax")

    def test_missing_system_ca_bundle_fails_closed(self):
        with patch(
            "config.runtime.ssl.get_default_verify_paths", return_value=SimpleNamespace(cafile=None)
        ):
            with self.assertRaises(ImproperlyConfigured):
                configuration(production_env())

    def test_real_django_deployment_checks_pass_without_database_credentials_in_ci(self):
        result = subprocess.run(
            [
                sys.executable,
                str(BASE / "manage.py"),
                "check",
                "--deploy",
                "--fail-level",
                "WARNING",
            ],
            env={**os.environ, **production_env()},
            capture_output=True,
            text=True,
        )
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_startup_aborts_on_config_or_migration_failure_without_printing_errors(self):
        start = runpy.run_path(str(BASE / "start.py"))
        for invalid in [True, False]:
            env = production_env()
            if invalid:
                env.pop("DJANGO_SECRET_KEY")
            result = subprocess.CompletedProcess([], 1, stdout=b"sentinel-password")
            # First subprocess is deploy checks; second is migrations.
            success = subprocess.CompletedProcess([], 0)
            with (
                patch.dict(os.environ, env, clear=True),
                patch("subprocess.run", side_effect=[success, result]) as run,
                patch("os.execv") as execute,
            ):
                output = io.StringIO()
                with redirect_stdout(output):
                    self.assertEqual(start["main"](), 1)
                execute.assert_not_called()
                self.assertNotIn("sentinel-password", output.getvalue())
                self.assertIn(
                    "configuration invalid" if invalid else "migration failed", output.getvalue()
                )
                self.assertEqual(run.call_count, 0 if invalid else 2)

    def test_sensitive_request_and_exception_details_are_never_formatted(self):
        gunicorn = runpy.run_path(str(BASE / "gunicorn.conf.py"))
        self.assertEqual(gunicorn["forwarded_allow_ips"], "")
        self.assertIsNone(gunicorn["accesslog"])
        try:
            raise ValueError("sentinel-password")
        except ValueError:
            record = logging.LogRecord(
                "django.request",
                logging.ERROR,
                "test",
                1,
                "GET /api/?password=sentinel-password",
                (),
                sys.exc_info(),
            )
        for formatter in [SafeFormatter(), gunicorn["WorkerSafeFormatter"]()]:
            self.assertNotIn("sentinel-password", formatter.format(record))
            self.assertNotIn("/api/", formatter.format(record))


@override_settings(
    **{
        k: v
        for k, v in configuration(production_env()).items()
        if k not in {"DATABASES", "SECRET_KEY"}
    }
)
class ProductionHeadersTests(SimpleTestCase):
    def test_trusted_proxy_https_shell_has_headers_and_api_errors_are_json(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "index.html").write_text('<div id="root"></div>')
            with override_settings(SPA_ROOT=root):
                client = Client(
                    REMOTE_ADDR="10.12.0.2",
                    HTTP_HOST="notes.example.test",
                    HTTP_X_FORWARDED_PROTO="https",
                )
                response = client.get("/workspace/notes")
                self.assertEqual(response.status_code, 200)
                self.assertEqual(response["Content-Security-Policy"], CSP)
                self.assertIn("max-age=31536000", response["Strict-Transport-Security"])
                self.assertEqual(response["X-Frame-Options"], "DENY")
                self.assertEqual(response["Referrer-Policy"], "no-referrer")
                self.assertEqual(response["X-Content-Type-Options"], "nosniff")
                response.close()
                for method in [client.get, client.post]:
                    missing = method("/api/missing/")
                    self.assertEqual(missing.status_code, 404)
                    self.assertEqual(missing.json(), {"detail": "Not found."})
                    self.assertEqual(missing["Cache-Control"], "no-store")
                self.assertEqual(client.get("/admin/").status_code, 404)
                self.assertEqual(client.get("/assets/missing.js").status_code, 404)

    def test_untrusted_or_ambiguous_forwarded_headers_do_not_bypass_https_redirect(self):
        for peer, proto in [
            ("192.0.2.1", "https"),
            ("10.12.0.2", "https,http"),
            ("not-an-ip", "https"),
        ]:
            client = Client(
                REMOTE_ADDR=peer, HTTP_HOST="notes.example.test", HTTP_X_FORWARDED_PROTO=proto
            )
            response = client.get("/workspace/notes")
            self.assertEqual(response.status_code, 301)
            self.assertEqual(response["Location"], "https://notes.example.test/workspace/notes")

    def test_host_validation_ignores_forwarded_host(self):
        response = Client(
            REMOTE_ADDR="10.12.0.2",
            HTTP_HOST="evil.example",
            HTTP_X_FORWARDED_HOST="notes.example.test",
            HTTP_X_FORWARDED_PROTO="https",
        ).get("/api/missing/")
        self.assertEqual(response.status_code, 400)


class RenderEdgeTests(SimpleTestCase):
    def render_env(self):
        env = production_env()
        env.update(
            DJANGO_PROXY_MODE="render",
            RENDER="true",
            RENDER_SERVICE_TYPE="web",
            RENDER_EXTERNAL_HOSTNAME="personal-notes-demo.onrender.com",
        )
        for key in [
            "DJANGO_TRUSTED_PROXY_CIDRS",
            "DJANGO_ALLOWED_HOSTS",
            "DJANGO_CSRF_TRUSTED_ORIGINS",
        ]:
            env.pop(key)
        return env

    def test_platform_identity_controls_render_https_mode(self):
        config = configuration(self.render_env())
        self.assertTrue(config["RENDER_HTTPS_ONLY"])
        self.assertEqual(config["ALLOWED_HOSTS"], ["personal-notes-demo.onrender.com"])
        self.assertEqual(
            config["CSRF_TRUSTED_ORIGINS"], ["https://personal-notes-demo.onrender.com"]
        )
        self.assertEqual(config["TRUSTED_PROXY_NETWORKS"], ())
        self.assertIsNone(config["SECURE_PROXY_SSL_HEADER"])
        for key in ["RENDER", "RENDER_SERVICE_TYPE", "RENDER_EXTERNAL_HOSTNAME"]:
            env = self.render_env()
            env.pop(key)
            with self.subTest(key=key), self.assertRaises(ImproperlyConfigured):
                configuration(env)

    def test_render_mode_discards_spoofed_forwarding_headers_without_redirect_loops(self):
        config = {
            k: v
            for k, v in configuration(self.render_env()).items()
            if k not in {"DATABASES", "SECRET_KEY"}
        }
        with override_settings(**config):
            for proto in ["http", "https", "https,http", "nonsense", ""]:
                client = Client(
                    REMOTE_ADDR="192.0.2.1",
                    HTTP_HOST="personal-notes-demo.onrender.com",
                    HTTP_X_FORWARDED_PROTO=proto,
                    HTTP_X_FORWARDED_HOST="evil.invalid",
                )
                response = client.get("/api/missing/")
                self.assertEqual(response.status_code, 404)
                self.assertEqual(response.json(), {"detail": "Not found."})
                self.assertIn("max-age=31536000", response["Strict-Transport-Security"])
                response = client.get("/api/missing/", HTTP_HOST="evil.invalid")
                self.assertEqual(response.status_code, 400)
