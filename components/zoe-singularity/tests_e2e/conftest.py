"""Pytest fixtures for the opaque-box Zoe Singularity E2E suite."""

from __future__ import annotations

import subprocess
import threading
import time
from typing import Any, Iterator

import httpx
import pytest

from tests_e2e.helpers import (
    CANONICAL_ARTLINE_HTMLS,
    CANONICAL_PAGES,
    CANONICAL_ROOMS_EXPECTED,
    CANONICAL_SISTERS,
    MONITORED_PORTS,
    MONITORED_SYSTEMD_UNITS,
    PROJECT_ROOT,
    PYTHON_BIN,
    assert_no_cache_pollution,
    clean_subprocess_env,
    free_tcp_port,
    require_sut_present,
)


@pytest.fixture(scope="session")
def live_cockpit_server() -> Iterator[dict[str, Any]]:
    """Start real loopback HTTP cockpit server on an ephemeral free port."""
    require_sut_present()
    port = free_tcp_port()
    env = clean_subprocess_env()
    proc = subprocess.Popen(
        [
            str(PYTHON_BIN),
            "-B",
            "-m",
            "zoe_singularity",
            "serve",
            "--host",
            "127.0.0.1",
            "--port",
            str(port),
        ],
        cwd=str(PROJECT_ROOT),
        env=env,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )
    base_url = f"http://127.0.0.1:{port}"
    deadline = time.monotonic() + 10.0
    ready = False
    last_err = ""
    while time.monotonic() < deadline:
        if proc.poll() is not None:
            out, err = proc.communicate(timeout=2.0)
            raise RuntimeError(
                f"Cockpit server exited prematurely (rc={proc.returncode}):\n{out}\n{err}"
            )
        try:
            resp = httpx.get(f"{base_url}/api/health", timeout=0.5)
            if resp.status_code == 200:
                ready = True
                break
        except Exception as exc:  # noqa: BLE001
            last_err = repr(exc)
        time.sleep(0.1)

    if not ready:
        proc.terminate()
        try:
            proc.wait(timeout=3.0)
        except subprocess.TimeoutExpired:
            proc.kill()
            proc.wait(timeout=2.0)
        raise RuntimeError(f"Cockpit server did not become healthy at {base_url}: {last_err}")

    try:
        yield {"base_url": base_url, "port": port, "pid": proc.pid, "proc": proc}
    finally:
        if proc.poll() is None:
            proc.terminate()
            try:
                proc.wait(timeout=5.0)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait(timeout=3.0)
        assert_no_cache_pollution()


@pytest.fixture
def http_client(live_cockpit_server: dict[str, Any]) -> Iterator[httpx.Client]:
    """Return an httpx.Client pointed at the live loopback cockpit server."""
    with httpx.Client(base_url=live_cockpit_server["base_url"], timeout=8.0) as client:
        yield client


@pytest.fixture
def offline_cockpit_server() -> Iterator[str]:
    """Run real Uvicorn cockpit app on an ephemeral port with offline disaster snapshot."""
    require_sut_present()
    import sys
    import uvicorn

    src_dir = str(PROJECT_ROOT / "src")
    if src_dir not in sys.path:
        sys.path.insert(0, src_dir)

    from zoe_singularity.constitution import get_constitutional_metadata
    from zoe_singularity.server import create_app

    def _offline_snapshot() -> dict[str, Any]:
        meta = get_constitutional_metadata()
        rooms = {
            key: {
                "key": key,
                "title": info["title_fragment"],
                "sister": info["sister"],
                "color": info["color"],
                "emoji": info["emoji"],
                "mood": info["mood"],
                "sound": info["sound"],
                "font_size": info["font_size"],
                "conversation_id": info["conversation_id"],
                "coords": info["coords"],
                "pty_state": "closed",
                "status": "degraded_offline",
                "capsule": None,
            }
            for key, info in CANONICAL_ROOMS_EXPECTED.items()
        }
        ports = [
            {"port": p, "host": "127.0.0.1", "status": "offline", "latency_ms": None, "detail": "ECONNREFUSED"}
            for p in MONITORED_PORTS
        ]
        systemd = [
            {"unit": u, "status": "inactive", "active": False}
            for u in MONITORED_SYSTEMD_UNITS
        ]
        pages = [
            {"slug": slug, **info}
            for slug, info in CANONICAL_PAGES.items()
        ]
        artline = [
            {"name": path.rsplit("/", 1)[-1], "path": path, "exists": True}
            for path in CANONICAL_ARTLINE_HTMLS
        ]
        sisters = [
            {"name": name, **data}
            for name, data in CANONICAL_SISTERS.items()
        ]
        return {
            "rooms": rooms,
            "roundtable": {"slug": "unified-one-hq", "status": "missing", "conflicts_count": 0},
            "sisters": sisters,
            "workstreams": [
                {"id": f"ws-{i}", "name": f"Workstream {i}", "status": "offline"}
                for i in range(1, 7)
            ],
            "ports": ports,
            "systemd": systemd,
            "adb": {"status": "unavailable", "devices": []},
            "pages": pages,
            "artline": artline,
            "decks": {"deck_count": 19, "total_slides": 178, "decks": []},
            "os_units": {"unit_count": 34, "expected_component_count": 42, "units": []},
            "constitutional_metadata": meta,
        }

    app = create_app(snapshot_provider=_offline_snapshot)
    port = free_tcp_port()
    config = uvicorn.Config(app, host="127.0.0.1", port=port, log_level="error")
    server = uvicorn.Server(config)
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()

    base_url = f"http://127.0.0.1:{port}"
    deadline = time.monotonic() + 8.0
    while time.monotonic() < deadline:
        try:
            r = httpx.get(f"{base_url}/api/health", timeout=0.5)
            if r.status_code == 200:
                break
        except Exception:  # noqa: BLE001
            pass
        time.sleep(0.05)
    else:
        server.should_exit = True
        thread.join(timeout=2.0)
        raise RuntimeError(f"Offline cockpit server failed to start on {base_url}")

    try:
        yield base_url
    finally:
        server.should_exit = True
        thread.join(timeout=3.0)
