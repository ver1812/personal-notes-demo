"""Fail closed before serving; print only fixed, non-sensitive startup events."""

import os
import subprocess
import sys
from pathlib import Path

BASE = Path(__file__).resolve().parent
sys.path.insert(0, str(BASE / "src"))


def main():
    from config.runtime import configuration

    try:
        runtime = configuration(os.environ)
        port = int(os.environ.get("PORT", "8000"))
        if not 1 <= port <= 65535:
            raise ValueError
    except Exception:
        print("ERROR startup configuration invalid; check required runtime settings", flush=True)
        return 1
    if runtime["PRODUCTION"]:
        command = [
            sys.executable,
            str(BASE / "manage.py"),
            "check",
            "--deploy",
            "--fail-level",
            "WARNING",
        ]
        if subprocess.run(command, capture_output=True).returncode:
            print("ERROR startup deployment checks failed; inspect settings locally", flush=True)
            return 1
    result = subprocess.run(
        [sys.executable, str(BASE / "manage.py"), "migrate", "--noinput"], capture_output=True
    )
    if result.returncode:
        print(
            "ERROR startup migration failed; check database connectivity and migrations", flush=True
        )
        return 1
    if subprocess.run(
        [sys.executable, str(BASE / "manage.py"), "cleanup_expired"], capture_output=True
    ).returncode:
        print("ERROR startup cleanup failed; inspect database locally", flush=True)
        return 1
    print("INFO startup migrations completed; starting HTTP worker", flush=True)
    os.execv(
        str(Path(sys.executable).parent / "gunicorn"),
        [
            "gunicorn",
            "--chdir",
            str(BASE / "src"),
            "config.wsgi:application",
            "--config",
            str(BASE / "gunicorn.conf.py"),
            "--bind",
            f"0.0.0.0:{port}",
        ],
    )


if __name__ == "__main__":
    sys.exit(main())
