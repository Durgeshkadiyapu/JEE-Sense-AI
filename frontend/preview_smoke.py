"""Run the public exercise preview on loopback with disposable student storage."""

import argparse
import os
import socket
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path
from urllib.parse import urlsplit

import uvicorn

WEB = Path(__file__).resolve().parent
ROOT = WEB.parent
CHECKS = (
    "google-login",
    "loading-accessibility",
    "sidebar",
    "workspace",
    "save-recovery",
    "interrupted-requests",
    "themes",
    "original-525",
)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("checks", nargs="*", help=", ".join(CHECKS))
    checks = parser.parse_args().checks or CHECKS
    if any(check not in CHECKS for check in checks):
        parser.error("Unknown preview check")
    if not (WEB / "dist/index.html").is_file():
        parser.error("Build the frontend first")

    os.environ.pop("GROQ_API_KEY", None)
    sys.path[:0] = [str(ROOT), str(ROOT / "tests")]
    from app.core.config import settings

    url = urlsplit(settings.DATABASE_URL)
    if url.hostname not in ("localhost", "127.0.0.1", "::1") or url.query:
        parser.error("Use a local PostgreSQL development database without query parameters")
    from student_fixture import temporary_schema

    from app.preview import app

    with temporary_schema(), tempfile.TemporaryDirectory() as tmp, socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        origin = f"http://127.0.0.1:{sock.getsockname()[1]}"
        config = uvicorn.Config(app, access_log=False, proxy_headers=False, log_level="warning")
        server = uvicorn.Server(config)
        worker = threading.Thread(target=server.run, kwargs={"sockets": [sock]}, daemon=True)
        worker.start()
        try:
            for _ in range(400):
                if server.started:
                    break
                if not worker.is_alive():
                    raise RuntimeError("Preview failed during startup")
                time.sleep(0.1)
            else:
                raise TimeoutError("Preview startup timed out")
            # Keep backend credentials out of the browser process.
            keep = {
                "PATH",
                "SYSTEMROOT",
                "TEMP",
                "TMP",
                "HOME",
                "USERPROFILE",
                "LOCALAPPDATA",
                "PROGRAMFILES",
                "PROGRAMFILES(X86)",
                "SYSTEMDRIVE",
                "COMSPEC",
                "APPDATA",
                "CHROMIUM_PATH",
                "LANG",
                "XDG_RUNTIME_DIR",
            }
            env = {k: v for k, v in os.environ.items() if k.upper() in keep}
            env.update(TEST_HOST=origin, JEE_ISOLATED="1", CAPTURE=tmp)
            for check in checks:
                print("Running", check, flush=True)
                subprocess.run(
                    ["node", f"checks/{check}.mjs"],
                    cwd=WEB,
                    env=env,
                    timeout=300,
                    check=True,
                )
        finally:
            server.should_exit = True
            worker.join(15)


if __name__ == "__main__":
    main()
