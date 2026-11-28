"""Run Chromium writing and guest checks on a disposable stack or HTTPS origin."""

import argparse
import os
import subprocess
import uuid
from pathlib import Path
from urllib.parse import urlsplit


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "origin", nargs="?", help="Optional hosted HTTPS origin; default: fresh local stack"
    )
    parser.add_argument(
        "--rehearsal-only", action="store_true", help="Run the keyboard demo using one guest"
    )
    options = parser.parse_args()
    if options.origin:
        parsed = urlsplit(options.origin)
        if (
            parsed.scheme != "https"
            or not parsed.hostname
            or parsed.username
            or parsed.password
            or parsed.path
            or parsed.query
            or parsed.fragment
        ):
            parser.error("Use an HTTPS origin without path, credentials or query")
    root = Path(__file__).resolve().parent.parent
    project = f"notes-writing-{uuid.uuid4().hex[:8]}"
    image = f"{project}-browser"
    env = {**os.environ, "APP_PORT": os.environ.get("WRITING_PORT", "18003")}
    compose = ["docker", "compose", "--project-name", project]

    def run(*args, capture=False):
        print("+", " ".join(args), flush=True)
        return subprocess.run(
            args,
            cwd=root,
            env=env,
            check=True,
            text=True,
            stdout=subprocess.PIPE if capture else None,
        ).stdout

    artifacts = root / "artifacts"
    artifacts.mkdir(exist_ok=True)
    local = not options.origin
    try:
        if local:
            run(*compose, "build")
            run(*compose, "up", "--detach", "--wait", "--wait-timeout", "180")
        run("docker", "build", "--target", "browser-checks", "-t", image, ".")
        network = []
        if local:
            container = run(*compose, "ps", "-q", "app", capture=True).strip()
            network = ["--network", f"container:{container}"]
        browser_args = []
        if options.rehearsal_only:
            browser_args = ["npm", "run", "test:browser", "--", "--grep", "keyboard demo rehearsal"]
        run(
            "docker",
            "run",
            "--rm",
            "--shm-size=256m",
            *network,
            "-v",
            f"{artifacts}:/artifacts",
            "-e",
            f"NOTES_ORIGIN={options.origin or 'http://127.0.0.1:8000'}",
            "-e",
            f"NOTES_REHEARSAL_ONLY={int(options.rehearsal_only)}",
            image,
            *browser_args,
        )
        print(
            "PASS writing, organisation and guest checks; disposable account cleanup verified",
            flush=True,
        )
    finally:
        if local:
            # Only this invocation's explicitly disposable database is removed.
            run(*compose, "down", "--volumes")


if __name__ == "__main__":
    main()
