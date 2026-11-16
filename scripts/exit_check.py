"""Exercise 1A in an isolated Compose project; never touches the normal local volume."""

import argparse
import json
import os
import re
import subprocess
import sys
import urllib.error
import urllib.request
import uuid

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument(
    "--notes", action="store_true", help="Run the 2A notes journey instead of accounts"
)
options = parser.parse_args()
journey = "notes" if options.notes else "account"
project = f"notes-{journey}-{uuid.uuid4().hex[:8]}"
port = os.environ.get("EXIT_PORT", "18000")
env = {**os.environ, "APP_PORT": port}
compose = ["docker", "compose", "--project-name", project]


def run(*args, capture=False):
    print("+", " ".join(args), flush=True)
    return subprocess.run(
        args, env=env, check=True, text=True, stdout=subprocess.PIPE if capture else None
    ).stdout


def request(path, status=200, content_type=None):
    try:
        response = urllib.request.urlopen(f"http://localhost:{port}{path}", timeout=10)
    except urllib.error.HTTPError as error:
        response = error
    body = response.read().decode()
    assert response.status == status, (path, response.status, body)
    if content_type:
        assert content_type in response.headers["Content-Type"]
    print(f"PASS {path}: {status} {response.headers['Content-Type']}", flush=True)
    return body


try:
    run(*compose, "build", "--no-cache")
    run(*compose, "up", "--detach", "--wait", "--wait-timeout", "180")
    run(*compose, "exec", "-T", "app", ".venv/bin/python", "backend/manage.py", "showmigrations")
    assert json.loads(request("/api/health/", content_type="application/json")) == {"status": "ok"}
    for path in ["/", "/workspace/notes", "/workspace/trash"]:
        assert 'id="root"' in request(path, content_type="text/html")
    entry = request("/workspace/notes", content_type="text/html")
    assets = re.findall(r'(?:src|href)="(/assets/[^\"]+)"', entry)
    assert assets, "No built assets in entry document"
    for asset in assets:
        request(asset)
    assert json.loads(request("/api/missing/", 404, "application/json")) == {"detail": "Not found."}
    request("/assets/missing.js", 404, "text/plain")
    request("/workspace/not-a-view", 404)
    check = "scripts/notes_check.py" if options.notes else "scripts/account_check.py"
    run(sys.executable, check, f"http://localhost:{port}")
    create = """from django.contrib.auth import get_user_model
from django.utils import timezone
from datetime import timedelta
u = get_user_model().objects.create(
    username='persistence_fixture', expires_at=timezone.now()+timedelta(days=1)
)
u.set_unusable_password()
u.save()
print('Fixture stored:', u.pk)
"""
    run(
        *compose,
        "exec",
        "-T",
        "app",
        ".venv/bin/python",
        "backend/manage.py",
        "shell",
        "-c",
        create,
    )
    run(*compose, "down")
    run(*compose, "up", "--detach", "--wait", "--wait-timeout", "180")
    verify = """from django.contrib.auth import get_user_model
u = get_user_model().objects.get(username='persistence_fixture')
assert not u.has_usable_password()
print('PASS: persisted custom-user fixture after complete Compose down/up:', u.pk)
"""
    run(
        *compose,
        "exec",
        "-T",
        "app",
        ".venv/bin/python",
        "backend/manage.py",
        "shell",
        "-c",
        verify,
    )
    request("/api/health/", content_type="application/json")
    print("PASS: 1A exit check", flush=True)
finally:
    # This project and its volume were created by this invocation solely for the check.
    run(*compose, "down", "--volumes")
