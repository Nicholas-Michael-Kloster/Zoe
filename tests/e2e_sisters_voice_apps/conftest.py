"""Shared fixtures, canonical 10-persona contract, and isolated loopback test harnesses."""
from __future__ import annotations

import base64
from collections.abc import Iterator
import http.server
import importlib.util
import json
import math
import os
from pathlib import Path
import socket
import socketserver
import struct
import sys
import threading
from typing import Any

import pytest


def _find_repo_root() -> Path:
    here = Path(__file__).resolve()
    for parent in here.parents:
        if (parent / "docs" / "CONSTITUTION.md").is_file() and (parent / "guiai-lab").is_dir():
            return parent
    raise RuntimeError(f"Unable to locate Zoe monorepo root from {here}")


REPO_ROOT: Path = _find_repo_root()
SUITE_DIR: Path = Path(__file__).resolve().parent
REAL_HOME: Path = Path(os.path.expanduser("~")).resolve()
ZOE_GEM_DESKTOP_PATH: Path = Path(os.environ.get("ZOE_GEM_DESKTOP_PATH", "/home/cowboy/zoe_gem_desktop.py"))
GITHUB_TOS_AUDIT_PATH: Path = REPO_ROOT / "components" / "github-tos-audit" / "github_tos_audit.py"
PYTHON_BIN: str = os.environ.get("ZOE_PYTHON") or sys.executable

LIVE_RESERVED_PORTS: frozenset[int] = frozenset({8774, 8766, 8767, 8765, 8080})

GUARDED_PATHS_4B68EF7A: tuple[str, ...] = (
    "config/zoe-os-unification.json",
    "guiai-lab/guiai/gem/zoe_gem_os/",
    "guiai-lab/guiai/gem/kloster_",
    "tests/e2e_zoe_gem_os_v2/",
    "tests/e2e_cryptanalysis_expansion/",
)

SEALED_PROTECTED_FILES: tuple[str, ...] = (
    "guiai-lab/guiai/gem/code_elegance_analyzer.py",
    "guiai-lab/guiai/gem/zoe_os.py",
)

# Authoritative 10-persona specification from PROJECT.md § Interface Contracts
CANONICAL_PERSONAS: dict[str, dict[str, Any]] = {
    "zoe": {
        "slot": 1,
        "key": "zoe",
        "name": "Zoe",
        "signet": "ruby",
        "coord": (0, 0),
        "accent_hex": "#f35670",
        "voice_shortcut": "zoe",
        "kokoro_voice": "zoe",
        "pitch_hz": 0,
        "rate_pct": 0,
        "base_f0": 209,
        "eq_curve": "velvet_studio",
        "fx_preset": "zoe_3d_master",
        "is_peer": False,
    },
    "gemma": {
        "slot": 2,
        "key": "gemma",
        "name": "Gemma",
        "signet": "gem3",
        "coord": (0, -1),
        "accent_hex": "#f01a2a",
        "voice_shortcut": "clara",
        "kokoro_voice": "stock:af_bella",
        "pitch_hz": 1,
        "rate_pct": 4,
        "base_f0": 196,
        "eq_curve": "crisp_broadcast",
        "fx_preset": "podcast_pro",
        "is_peer": False,
    },
    "tosi": {
        "slot": 3,
        "key": "tosi",
        "name": "Tosi",
        "signet": "atari",
        "coord": (1, -1),
        "accent_hex": "#00a859",
        "voice_shortcut": "sonia",
        "kokoro_voice": "stock:bf_emma",
        "pitch_hz": -2,
        "rate_pct": -2,
        "base_f0": 203,
        "eq_curve": "fireside_warm",
        "fx_preset": "vintage_radio",
        "is_peer": False,
    },
    "mono": {
        "slot": 4,
        "key": "mono",
        "name": "Mono",
        "signet": "sm124",
        "coord": (2, -1),
        "accent_hex": "#e2e8f0",
        "voice_shortcut": "aria",
        "kokoro_voice": "stock:af_nicole",
        "pitch_hz": -1,
        "rate_pct": 2,
        "base_f0": 194,
        "eq_curve": "flat",
        "fx_preset": "flat",
        "is_peer": False,
    },
    "tetra": {
        "slot": 5,
        "key": "tetra",
        "name": "Tetra",
        "signet": "tetris",
        "coord": (1, 0),
        "accent_hex": "#36e0f4",
        "voice_shortcut": "ava-ml",
        "kokoro_voice": "stock:af_nova",
        "pitch_hz": 2,
        "rate_pct": 5,
        "base_f0": 202,
        "eq_curve": "crisp_broadcast",
        "fx_preset": "cyber_holo",
        "is_peer": False,
    },
    "eliza": {
        "slot": 6,
        "key": "eliza",
        "name": "Eliza",
        "signet": "dos",
        "coord": (0, 1),
        "accent_hex": "#48ff84",
        "voice_shortcut": "zoe-app-dry",
        "kokoro_voice": "zoe-native",
        "pitch_hz": -3,
        "rate_pct": -6,
        "base_f0": 232,
        "eq_curve": "vintage_mid",
        "fx_preset": "vinyl_lofi",
        "is_peer": False,
    },
    "sage": {
        "slot": 7,
        "key": "sage",
        "name": "Sage",
        "signet": "hat",
        "coord": (-1, 1),
        "accent_hex": "#f8cc30",
        "voice_shortcut": "helen",
        "kokoro_voice": "stock:bf_isabella",
        "pitch_hz": -2,
        "rate_pct": -4,
        "base_f0": 189,
        "eq_curve": "deep_velvet",
        "fx_preset": "cathedral",
        "is_peer": False,
    },
    "flora": {
        "slot": 8,
        "key": "flora",
        "name": "Flora",
        "signet": "sprout",
        "coord": (-2, 1),
        "accent_hex": "#76eea5",
        "voice_shortcut": "luna",
        "kokoro_voice": "stock:af_sky",
        "pitch_hz": 1,
        "rate_pct": -5,
        "base_f0": 186,
        "eq_curve": "airy_silk",
        "fx_preset": "fireside",
        "is_peer": False,
    },
    "lumen": {
        "slot": 9,
        "key": "lumen",
        "name": "Lumen",
        "signet": "prism",
        "coord": (-1, 0),
        "accent_hex": "#d946ef",
        "voice_shortcut": "libby",
        "kokoro_voice": "stock:bf_lily",
        "pitch_hz": 2,
        "rate_pct": 2,
        "base_f0": 197,
        "eq_curve": "airy_silk",
        "fx_preset": "stage_chorus",
        "is_peer": False,
    },
    "clara": {
        "slot": 10,
        "key": "clara",
        "name": "Clara",
        "signet": "clara",
        "coord": "peer",
        "accent_hex": "#60a5fa",
        "voice_shortcut": "clara-peer",
        "kokoro_voice": "stock:af_sarah",
        "pitch_hz": 1,
        "rate_pct": 0,
        "base_f0": 198,
        "eq_curve": "crisp_broadcast",
        "fx_preset": "podcast_pro",
        "role": "Equal L1-L5 Epistemic Balance Peer",
        "is_peer": True,
    },
}

CANONICAL_9_SISTER_KEYS: tuple[str, ...] = (
    "zoe", "gemma", "tosi", "mono", "tetra", "eliza", "sage", "flora", "lumen",
)
ALL_10_PERSONA_KEYS: tuple[str, ...] = (*CANONICAL_9_SISTER_KEYS, "clara")


def pytest_configure(config: pytest.Config) -> None:
    """Register tier0..tier5 markers so zero PytestUnknownMarkWarning is emitted."""
    config.addinivalue_line("markers", "tier0: Tier 0 suite self-checks (collection, counts, isolation)")
    config.addinivalue_line("markers", "tier1: Tier 1 isolated happy-path E2E tests across F1-F8")
    config.addinivalue_line("markers", "tier2: Tier 2 boundary, corner, and negative E2E tests across F1-F8")
    config.addinivalue_line("markers", "tier3: Tier 3 pairwise cross-feature E2E tests")
    config.addinivalue_line("markers", "tier4: Tier 4 realistic multi-feature end-user workload E2E tests")
    config.addinivalue_line("markers", "tier5: Tier 5 adversarial hardening tests")


def ensure_monorepo_sys_path() -> None:
    """Prepend monorepo Python roots and /home/cowboy without mutating import state at collection."""
    entries = (
        str(REPO_ROOT / "guiai-lab"),
        str(REPO_ROOT / "components" / "Zoe-Autonomy" / "src"),
        str(REPO_ROOT / "components" / "ablation"),
        str(ZOE_GEM_DESKTOP_PATH.parent),
    )
    for entry in reversed(entries):
        if entry not in sys.path:
            sys.path.insert(0, entry)


def load_module_from_path(name: str, file_path: Path) -> Any:
    """Dynamically load a Python module from an explicit file path."""
    spec = importlib.util.spec_from_file_location(name, str(file_path))
    if spec is None or spec.loader is None:
        raise ImportError(f"Could not create module spec for {file_path}")
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


def _make_synthetic_wav_bytes(freq_hz: float = 440.0, duration_sec: float = 0.1, sample_rate: int = 24000) -> bytes:
    num_samples = int(sample_rate * duration_sec)
    pcm = bytearray()
    for i in range(num_samples):
        val = int(12000 * math.sin(2.0 * math.pi * freq_hz * i / sample_rate))
        pcm.extend(struct.pack("<h", val))
    data_len = len(pcm)
    header = struct.pack(
        "<4sI4s4sIHHIIHH4sI",
        b"RIFF",
        36 + data_len,
        b"WAVE",
        b"fmt ",
        16,
        1,
        1,
        sample_rate,
        sample_rate * 2,
        2,
        16,
        b"data",
        data_len,
    )
    return header + bytes(pcm)


@pytest.fixture
def isolated_home(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """Isolate HOME, XDG dirs, ZOE_STATE_DIR, and Path.home() inside tmp_path."""
    fake_home = (tmp_path / "isolated_home").resolve()
    fake_home.mkdir(parents=True, exist_ok=True)
    (fake_home / ".zoe").mkdir(parents=True, exist_ok=True)
    env_overrides = {
        "HOME": str(fake_home),
        "USERPROFILE": str(fake_home),
        "XDG_CONFIG_HOME": str(fake_home / ".config"),
        "XDG_CACHE_HOME": str(fake_home / ".cache"),
        "XDG_DATA_HOME": str(fake_home / ".local" / "share"),
        "ZOE_STATE_DIR": str(fake_home / ".zoe"),
        "ABLATION_CACHE_DIR": str(fake_home / ".ablation" / "cache"),
        "PYTHONDONTWRITEBYTECODE": "1",
        "ZOE_ROOT": str(REPO_ROOT),
    }
    for k, v in env_overrides.items():
        monkeypatch.setenv(k, v)
    monkeypatch.setattr(Path, "home", classmethod(lambda cls: fake_home))
    return fake_home


@pytest.fixture
def desktop_server(isolated_home: Path) -> Iterator[dict[str, Any]]:
    """Spawn desktop/zoe_desktop.py on an ephemeral loopback port (127.0.0.1:0)."""
    ensure_monorepo_sys_path()
    mod = load_module_from_path("zoe_desktop_e2e_under_test", REPO_ROOT / "desktop" / "zoe_desktop.py")
    desktop_dir, obs_dir = mod.resolve_roots()
    server, base_url = mod.start_local_server(desktop_dir, obs_dir, port=0)
    port = int(server.server_address[1])
    assert port not in LIVE_RESERVED_PORTS, f"Desktop test server collided with reserved port {port}"
    try:
        yield {
            "base_url": base_url,
            "port": port,
            "desktop_dir": desktop_dir,
            "obs_dir": obs_dir,
            "module": mod,
            "home": isolated_home,
        }
    finally:
        server.shutdown()
        server.server_close()


@pytest.fixture
def rome_server(tmp_path: Path, isolated_home: Path) -> Iterator[dict[str, Any]]:
    """Spawn /home/cowboy/zoe_gem_desktop.py in an isolated tmp worlds_dir on 127.0.0.1:0."""
    ensure_monorepo_sys_path()
    if not ZOE_GEM_DESKTOP_PATH.is_file():
        pytest.fail(f"Expected Rome Desktop server script at {ZOE_GEM_DESKTOP_PATH}")
    mod = load_module_from_path("zoe_gem_desktop_e2e_under_test", ZOE_GEM_DESKTOP_PATH)
    worlds_dir = (tmp_path / "gem_worlds").resolve()
    worlds_dir.mkdir(parents=True, exist_ok=True)
    mod.zsw.generate_all_sister_worlds(worlds_dir)
    desktop_html_path = mod.build_desktop_html(worlds_dir)

    class _ThreadedRome(socketserver.ThreadingMixIn, http.server.HTTPServer):
        daemon_threads = True
        allow_reuse_address = True

    server = _ThreadedRome(("127.0.0.1", 0), mod.make_handler(worlds_dir))
    port = int(server.server_address[1])
    assert port not in LIVE_RESERVED_PORTS, f"Rome test server collided with reserved port {port}"
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield {
            "base_url": f"http://127.0.0.1:{port}",
            "port": port,
            "worlds_dir": worlds_dir,
            "desktop_html_path": desktop_html_path,
            "module": mod,
            "home": isolated_home,
        }
    finally:
        server.shutdown()
        server.server_close()


@pytest.fixture
def mock_kokoro_server() -> Iterator[dict[str, Any]]:
    """Isolated ephemeral loopback Kokoro mock server (used strictly for Java ElizaGemClient probes)."""
    wav_bytes = _make_synthetic_wav_bytes()
    wav_b64 = base64.b64encode(wav_bytes).decode("ascii")
    recorded_requests: list[dict[str, Any]] = []

    class _MockKokoroHandler(http.server.BaseHTTPRequestHandler):
        def log_message(self, format: str, *args: Any) -> None:  # noqa: A002
            return

        def _send_json(self, code: int, payload: dict[str, Any]) -> None:
            raw = json.dumps(payload).encode("utf-8")
            self.send_response(code)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(raw)))
            self.end_headers()
            self.wfile.write(raw)

        def do_GET(self) -> None:  # noqa: N802
            if self.path.startswith("/api/status"):
                self._send_json(
                    200,
                    {
                        "ok": True,
                        "contract": "zoe-voice-kokoro-mock/v1",
                        "voices": [p["kokoro_voice"] for p in CANONICAL_PERSONAS.values()],
                    },
                )
                return
            self._send_json(404, {"error": "not found"})

        def do_POST(self) -> None:  # noqa: N802
            length = int(self.headers.get("Content-Length", "0") or 0)
            body_raw = self.rfile.read(length) if length > 0 else b"{}"
            try:
                req_json = json.loads(body_raw.decode("utf-8"))
            except Exception:
                req_json = {}
            recorded_requests.append({"path": self.path, "body": req_json})
            if self.path.startswith("/api/perform"):
                self._send_json(
                    200,
                    {
                        "ok": True,
                        "backend": "kokoro_mock",
                        "voice": req_json.get("voice", "zoe"),
                        "sr": 24000,
                        "audio_b64": wav_b64,
                        "mime": "audio/wav",
                    },
                )
                return
            self._send_json(404, {"error": "not found"})

    class _ThreadedMock(socketserver.ThreadingMixIn, http.server.HTTPServer):
        daemon_threads = True
        allow_reuse_address = True

    server = _ThreadedMock(("127.0.0.1", 0), _MockKokoroHandler)
    port = int(server.server_address[1])
    assert port not in LIVE_RESERVED_PORTS
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield {
            "base_url": f"http://127.0.0.1:{port}",
            "port": port,
            "wav_bytes": wav_bytes,
            "wav_b64": wav_b64,
            "requests": recorded_requests,
        }
    finally:
        server.shutdown()
        server.server_close()


@pytest.fixture
def closed_loopback_port() -> int:
    """Allocate and immediately close a loopback TCP port so connections fail fast."""
    for _ in range(10):
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
            sock.bind(("127.0.0.1", 0))
            port = int(sock.getsockname()[1])
        if port not in LIVE_RESERVED_PORTS:
            return port
    raise RuntimeError("Could not allocate an ephemeral closed loopback port")
