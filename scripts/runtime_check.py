"""Local production-runtime preflight. Does not provision or deploy anything remotely."""

import json
import secrets
import subprocess
import tempfile
import time
import uuid
from pathlib import Path

CONTAINER_PYTHON = ".venv/bin/python"


def command(*args, check=True, quiet=False):
    return subprocess.run(
        args,
        check=check,
        text=True,
        stdout=subprocess.PIPE if quiet else None,
        stderr=subprocess.STDOUT if quiet else None,
    )


def wait_for_database(db_name):
    for _ in range(60):
        result = command(
            "docker",
            "exec",
            db_name,
            "pg_isready",
            "-h",
            "127.0.0.1",
            "-U",
            "notes",
            "-d",
            "notes",
            check=False,
            quiet=True,
        )
        if result.returncode == 0:
            return
        time.sleep(1)
    raise RuntimeError("Disposable TLS database did not become ready")


def main():
    name = f"notes-runtime-{uuid.uuid4().hex[:8]}"
    image = f"{name}:check"
    db_name, app_name = f"{name}-db", f"{name}-app"
    # Use exactly the pinned database image used by Compose and CI.
    compose = json.loads(
        command("docker", "compose", "config", "--format", "json", quiet=True).stdout
    )
    database_image = compose["services"]["db"]["image"]
    with tempfile.TemporaryDirectory(prefix="notes-runtime-") as directory:
        certs = Path(directory)
        certs.chmod(0o755)
        (certs / "server.ext").write_text("subjectAltName=DNS:db\nextendedKeyUsage=serverAuth\n")
        command(
            "openssl",
            "req",
            "-x509",
            "-newkey",
            "rsa:2048",
            "-nodes",
            "-days",
            "1",
            "-keyout",
            str(certs / "ca.key"),
            "-out",
            str(certs / "ca.crt"),
            "-subj",
            "/CN=Disposable runtime check CA",
            quiet=True,
        )
        command(
            "openssl",
            "req",
            "-newkey",
            "rsa:2048",
            "-nodes",
            "-keyout",
            str(certs / "server.key"),
            "-out",
            str(certs / "server.csr"),
            "-subj",
            "/CN=db",
            quiet=True,
        )
        command(
            "openssl",
            "x509",
            "-req",
            "-in",
            str(certs / "server.csr"),
            "-CA",
            str(certs / "ca.crt"),
            "-CAkey",
            str(certs / "ca.key"),
            "-CAcreateserial",
            "-out",
            str(certs / "server.crt"),
            "-days",
            "1",
            "-extfile",
            str(certs / "server.ext"),
            quiet=True,
        )
        for key in certs.glob("*.key"):
            key.chmod(0o600)
        password = secrets.token_hex(20)
        env = {
            "DJANGO_ENV": "production",
            "DJANGO_SECRET_KEY": secrets.token_urlsafe(64),
            "DJANGO_ALLOWED_HOSTS": "notes.example.test",
            "DJANGO_CSRF_TRUSTED_ORIGINS": "https://notes.example.test",
            "DJANGO_TRUSTED_PROXY_CIDRS": "127.0.0.1/32",
            "DATABASE_URL": f"postgresql://notes:{password}@db/notes?sslmode=verify-full"
            "&sslrootcert=/tls/ca.crt&channel_binding=require",
        }
        env_file = certs / "runtime.env"
        env_file.write_text("".join(f"{key}={value}\n" for key, value in env.items()))
        env_file.chmod(0o600)
        command("docker", "build", "--target", "checks", "-t", image, ".")
        network_created = False
        try:
            command("docker", "network", "create", name, quiet=True)
            network_created = True
            # The root entrypoint copies private key material to postgres-owned files;
            # the unprivileged database process never reads the source private key.
            command(
                "docker",
                "run",
                "--detach",
                "--name",
                db_name,
                "--network",
                name,
                "--network-alias",
                "db",
                "-v",
                f"{certs}:/tls:ro",
                "-e",
                "POSTGRES_USER=notes",
                "-e",
                "POSTGRES_DB=notes",
                "-e",
                f"POSTGRES_PASSWORD={password}",
                database_image,
                "sh",
                "-c",
                "install -o postgres -g postgres -m 600 /tls/server.key /tmp/server.key && "
                "cp /tls/server.crt /tmp/server.crt && "
                "exec docker-entrypoint.sh postgres -c ssl=on "
                "-c ssl_cert_file=/tmp/server.crt -c ssl_key_file=/tmp/server.key",
                quiet=True,
            )
            wait_for_database(db_name)
            run = [
                "docker",
                "run",
                "--rm",
                "--network",
                name,
                "--env-file",
                str(env_file),
                "-v",
                f"{certs / 'ca.crt'}:/tls/ca.crt:ro",
            ]
            command(
                *run,
                image,
                CONTAINER_PYTHON,
                "backend/manage.py",
                "check",
                "--deploy",
                "--fail-level",
                "WARNING",
            )
            print("PASS production deployment checks", flush=True)
            # Certificate failures must stop startup before migrations or serving.
            for suffix, message in [
                ("&sslrootcert=system", "untrusted CA"),
                ("&host=wrong-db-name", "hostname mismatch"),
            ]:
                # A second network alias reaches the same server with a mismatched identity.
                if "wrong-db-name" in suffix:
                    command("docker", "network", "disconnect", name, db_name)
                    command(
                        "docker",
                        "network",
                        "connect",
                        "--alias",
                        "db",
                        "--alias",
                        "wrong-db-name",
                        name,
                        db_name,
                    )
                result = command(
                    *run,
                    "-e",
                    f"DATABASE_URL={env['DATABASE_URL']}{suffix}",
                    image,
                    check=False,
                    quiet=True,
                )
                assert result.returncode != 0 and "startup migration failed" in result.stdout
                assert (
                    password not in result.stdout and env["DJANGO_SECRET_KEY"] not in result.stdout
                )
                print(f"PASS {message} rejected; startup errors redacted", flush=True)
            result = command(*run, "-e", "DJANGO_SECRET_KEY=", image, check=False, quiet=True)
            assert result.returncode != 0 and "configuration invalid" in result.stdout
            print("PASS missing production setting prevents startup", flush=True)
            command(
                "docker",
                "run",
                "--detach",
                "--name",
                app_name,
                "--network",
                name,
                "--env-file",
                str(env_file),
                "-v",
                f"{certs / 'ca.crt'}:/tls/ca.crt:ro",
                image,
                quiet=True,
            )
            probe = """import json, urllib.request
req = urllib.request.Request('http://127.0.0.1:8000/api/health/',
    headers={'Host': 'notes.example.test', 'X-Forwarded-Proto': 'https'})
response = urllib.request.urlopen(req, timeout=5)
assert json.load(response) == {'status': 'ok'}
assert response.headers['Cache-Control'] == 'no-store'
assert "script-src 'self'" in response.headers['Content-Security-Policy']
assert 'max-age=31536000' in response.headers['Strict-Transport-Security']
"""
            for _ in range(60):
                result = command(
                    "docker",
                    "exec",
                    app_name,
                    CONTAINER_PYTHON,
                    "-c",
                    probe,
                    check=False,
                    quiet=True,
                )
                if result.returncode == 0:
                    break
                time.sleep(1)
            else:
                raise RuntimeError("Production-mode local app did not become ready")
            ssl_probe = """from django.db import connection
with connection.cursor() as cursor:
    cursor.execute('SELECT ssl FROM pg_stat_ssl WHERE pid = pg_backend_pid()')
    assert cursor.fetchone() == (True,)
print('PASS real verified-TLS database connection')
"""
            command(
                "docker",
                "exec",
                app_name,
                CONTAINER_PYTHON,
                "backend/manage.py",
                "shell",
                "-c",
                ssl_probe,
            )
            log_marker = "fictional-log-check-" + secrets.token_hex(8)
            log_probe = f"""import urllib.error, urllib.request
request = urllib.request.Request(
    'http://127.0.0.1:8000/api/missing/?sample={log_marker}',
    headers={{'Host': 'notes.example.test', 'X-Forwarded-Proto': 'https'}})
try:
    urllib.request.urlopen(request, timeout=5)
except urllib.error.HTTPError as error:
    assert error.code == 404
else:
    raise AssertionError('Expected a missing-route event')
"""
            command("docker", "exec", app_name, CONTAINER_PYTHON, "-c", log_probe, quiet=True)
            output = command("docker", "logs", app_name, quiet=True).stdout
            assert "startup migrations completed" in output
            assert "django.request: event details suppressed" in output
            assert all(
                value not in output for value in (log_marker, password, env["DJANGO_SECRET_KEY"])
            )
            print("PASS production process logs suppressed request details and secrets", flush=True)
            print("PASS production startup, health and HTTPS-proxy response headers", flush=True)
            print(
                "LOCAL PREFLIGHT ONLY: no real HTTPS origin, provider, "
                "redeploy or cold-start proof",
                flush=True,
            )
        finally:
            command(
                "docker", "rm", "--force", "--volumes", app_name, db_name, check=False, quiet=True
            )
            if network_created:
                command("docker", "network", "rm", name, check=False, quiet=True)
            command("docker", "image", "rm", image, check=False, quiet=True)


if __name__ == "__main__":
    main()
