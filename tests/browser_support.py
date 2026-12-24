"""Run browser checks on a disposable copy with sample records and photos."""
import os
import shutil
import socket
import subprocess
import sys
import time
from contextlib import contextmanager
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.request import urlopen

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]


@contextmanager
def kitchen():
    with TemporaryDirectory() as temp, sync_playwright() as pw:
        project = Path(temp)
        for name in ("backend", "ui", "static"):
            shutil.copytree(ROOT / name, project / name)
        shutil.copytree(ROOT / "data/sample", project / "data/sample")
        shutil.copy(ROOT / "app.py", project)
        (project / ".streamlit").mkdir()
        shutil.copy(ROOT / ".streamlit/config.toml", project / ".streamlit")
        with socket.socket() as sock:
            sock.bind(("127.0.0.1", 0))
            port = sock.getsockname()[1]
        url = f"http://127.0.0.1:{port}"
        server = subprocess.Popen(
            [sys.executable, "-m", "streamlit", "run", "app.py", "--server.headless=true",
             "--server.address=127.0.0.1", f"--server.port={port}", "--server.fileWatcherType=none"],
            cwd=project, env=dict(os.environ, KITCHEN_MANAGER_PIN="2468")
        )
        try:
            for _ in range(40):
                try:
                    with urlopen(url + "/_stcore/health", timeout=1):
                        break
                except OSError:
                    time.sleep(.25)
            browser = pw.chromium.launch(channel=os.getenv("BROWSER_CHANNEL", "chrome") or None)
            page = browser.new_page(viewport={"width": 1440, "height": 900})
            errors = []
            page.on("pageerror", lambda error: errors.append(str(error)))
            page.on("console", lambda msg: errors.append(msg.text) if msg.type == "error" else None)
            page.goto(url)
            page.locator(".st-key-nav_manager_portal button").wait_for()
            yield page, project
            browser.close()
            assert not errors, errors
        finally:
            server.terminate()
            server.wait()


def shot(page, name):
    folder = ROOT / "docs/screens"
    folder.mkdir(exist_ok=True)
    page.wait_for_timeout(450)
    assert not page.locator('[data-testid="stException"]').count()
    page.wait_for_function("""() => [...document.images].every(img => {
        const box = img.getBoundingClientRect()
        return box.top >= innerHeight || box.bottom <= 0 || (img.complete && img.naturalWidth > 0)
    })""", timeout=8000)
    assert page.evaluate("""() => document.documentElement.scrollWidth <= innerWidth &&
        [...document.images].every(img => !img.complete || img.naturalWidth > 0)"""), name
    page.screenshot(path=folder / f"{name}.jpg", quality=88)
