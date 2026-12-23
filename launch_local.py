from __future__ import annotations

import os
import shutil
import subprocess
import sys
import time
import urllib.request
import webbrowser
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent
BACKEND_DIR = ROOT_DIR / "backend"
VENV_PYTHON = BACKEND_DIR / ".venv" / "Scripts" / "python.exe"
APP_URL = "http://127.0.0.1:8000"
HEALTH_URL = f"{APP_URL}/api/health"


def is_server_running(timeout: float = 1.0) -> bool:
    try:
        with urllib.request.urlopen(HEALTH_URL, timeout=timeout) as resp:
            return resp.status == 200
    except Exception:
        return False


def open_app_window() -> None:
    """Open Full Converter in a clean desktop app window (Edge/Chrome --app) or default browser."""
    browser_candidates = [
        shutil.which("msedge"),
        shutil.which("chrome"),
        r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
        r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
        r"C:\Program Files\Google\Chrome\Application\chrome.exe",
    ]
    for candidate in browser_candidates:
        if candidate and Path(candidate).exists():
            subprocess.Popen([candidate, f"--app={APP_URL}"], close_fds=True)
            return
    webbrowser.open(APP_URL)


def main() -> None:
    python_exe = str(VENV_PYTHON if VENV_PYTHON.exists() else Path(sys.executable))

    server_proc: subprocess.Popen | None = None
    if not is_server_running():
        env = os.environ.copy()
        env["PYTHONPATH"] = str(BACKEND_DIR)
        server_proc = subprocess.Popen(
            [
                python_exe,
                "-m",
                "uvicorn",
                "app.main:app",
                "--host",
                "127.0.0.1",
                "--port",
                "8000",
            ],
            cwd=str(BACKEND_DIR),
            env=env,
        )

        # Wait up to 15 seconds for uvicorn to start
        for _ in range(30):
            if is_server_running(timeout=0.5):
                break
            time.sleep(0.5)

    open_app_window()

    if server_proc is not None:
        print(f"Full Converter actif sur {APP_URL} (fermez cette fenetre pour arreter le serveur).")
        try:
            server_proc.wait()
        except KeyboardInterrupt:
            server_proc.terminate()


if __name__ == "__main__":
    main()
