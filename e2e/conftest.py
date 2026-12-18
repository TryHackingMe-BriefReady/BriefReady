"""Starts the real backend and the real frontend once, then gives every test a clean browser.

Nothing here touches your real database or your AI key: the backend runs with the mock AI
provider and a throw-away SQLite file.
"""

from __future__ import annotations

import itertools
import os
import shutil
import signal
import socket
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path
from types import SimpleNamespace

import pytest
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
WINDOWS = sys.platform.startswith("win")
HEADLESS = os.getenv("E2E_HEADED", "") == ""
_counter = itertools.count(1)


def _free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def _wait(url: str, name: str, seconds: int, proc: subprocess.Popen) -> None:
    end = time.time() + seconds
    while time.time() < end:
        if proc.poll() is not None:
            raise RuntimeError(f"The {name} stopped while starting (exit code {proc.returncode}).")
        try:
            urllib.request.urlopen(url, timeout=2)
            return
        except Exception:
            time.sleep(0.5)
    raise RuntimeError(f"The {name} did not start within {seconds}s ({url}).")


def _stop(proc: subprocess.Popen) -> None:
    if proc.poll() is not None:
        return
    try:
        if WINDOWS:
            subprocess.run(["taskkill", "/PID", str(proc.pid), "/T", "/F"], capture_output=True)
        else:
            os.killpg(proc.pid, signal.SIGTERM)
    except Exception:
        proc.kill()


@pytest.fixture(scope="session")
def stack():
    if not (ROOT / "frontend" / "node_modules").exists():
        pytest.exit("Run `npm ci` inside the frontend folder first.", returncode=2)
    api_port, web_port = _free_port(), _free_port()
    web, api = f"http://localhost:{web_port}", f"http://localhost:{api_port}"
    tmp = Path(tempfile.mkdtemp(prefix="briefready-e2e-"))

    env = {
        **os.environ,
        "LLM_PROVIDER": "mock",
        "DATABASE_URL": f"sqlite:///{(tmp / 'e2e.db').as_posix()}",
        "CORS_ORIGINS": f"{web},http://127.0.0.1:{web_port}",
        "MAX_DAILY_ANALYSES": "0",
        "RATE_LIMIT_PER_10MIN": "0",
        "CACHE_TTL_DAYS": "0",
        "AUTH_SECRET": "e2e-secret-not-for-production-0123456789",
        "FRONTEND_URL": web,
        "BACKEND_URL": api,
        "GOOGLE_CLIENT_ID": "e2e-google-id",
        "GOOGLE_CLIENT_SECRET": "e2e-google-secret",
        "GITHUB_CLIENT_ID": "e2e-github-id",
        "GITHUB_CLIENT_SECRET": "e2e-github-secret",
    }
    kw = {"stdout": subprocess.DEVNULL, "stderr": subprocess.DEVNULL}
    kw["creationflags" if WINDOWS else "start_new_session"] = (
        subprocess.CREATE_NEW_PROCESS_GROUP if WINDOWS else True
    )
    backend = subprocess.Popen(
        [sys.executable, "-m", "uvicorn", "app.main:app", "--port", str(api_port)],
        cwd=ROOT / "backend", env=env, **kw,
    )
    frontend = subprocess.Popen(
        f"npm run dev -- --port {web_port} --strictPort --host localhost",
        shell=True, cwd=ROOT / "frontend", env={**env, "VITE_API_BASE_URL": api}, **kw,
    )
    try:
        _wait(f"{api}/api/health", "backend", 60, backend)
        _wait(web, "frontend", 120, frontend)
        yield SimpleNamespace(web=web, api=api)
    finally:
        _stop(frontend)
        _stop(backend)
        shutil.rmtree(tmp, ignore_errors=True)


@pytest.fixture(scope="session")
def browser():
    with sync_playwright() as p:
        b = p.chromium.launch(headless=HEADLESS)
        yield b
        b.close()


@pytest.fixture()
def make_page(browser, stack, request):
    """Factory: a fresh browser profile (its own storage and its own 'IP' for rate limits).

    Any uncaught JavaScript error fails the test, so silent crashes cannot hide.
    """
    contexts, errors = [], []

    def factory(width=1280, height=900, seen_welcome=True, seen_tour=True, mobile=False):
        n = next(_counter)
        ctx = browser.new_context(
            viewport={"width": width, "height": height},
            is_mobile=mobile, has_touch=mobile, accept_downloads=True,
            extra_http_headers={"X-Forwarded-For": f"10.{n // 250}.{n % 250}.7"},
        )
        ctx.set_default_timeout(15000)
        flags = []
        if seen_welcome:
            flags.append("localStorage.setItem('briefready:welcomeSeen','1')")
        if seen_tour:
            flags.append("localStorage.setItem('briefready:tourDone','1')")
        if flags:
            ctx.add_init_script(";".join(flags))
        page = ctx.new_page()
        page.on("pageerror", lambda e: errors.append(str(e)))
        contexts.append(ctx)
        page.stack = stack
        return page

    yield factory
    for c in contexts:
        c.close()
    assert not errors, "Uncaught JavaScript errors:\n" + "\n".join(errors)


@pytest.fixture()
def page(make_page):
    return make_page()
