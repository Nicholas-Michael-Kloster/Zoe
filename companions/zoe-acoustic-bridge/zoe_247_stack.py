#!/usr/bin/env python3
"""24/7 Loopback Watchdog for Zoe's 0-Token Offline Voice & Mind Stack.

Keeps all 7 local loopback services alive 24/7 ($0.00 cloud tokens) headlessly:
  - 127.0.0.1:8080  Local Qwen LLM (zoe_local_llm_server.py)
  - 127.0.0.1:8765  Zoe-ELIZA x GEM Gear 2 (zoe eliza serve)
  - 127.0.0.1:8766  Zoe-Voice Kokoro Studio (zoe-voice studio)
  - 127.0.0.1:8767  Talk with Zoe Whisper Bridge (zoe_talk_bridge.py)
  - 127.0.0.1:8768  Zoe & Clara Dual-Peer UI (zoe clara --serve --port 8768)
  - 127.0.0.1:8769  Zoe Live Video Call (zoe_video_call.py --port 8769)
  - 127.0.0.1:8774  Zoe GEM Desktop / Rome (zoe_gem_desktop.py)
"""

from __future__ import annotations

import signal
import sys
import time
from pathlib import Path

APP_DIR = Path(__file__).resolve().parent
if str(APP_DIR) not in sys.path:
    sys.path.insert(0, str(APP_DIR))

import zoe_wake_word as zww  # noqa: E402

SUPERVISED_SERVICES: tuple[tuple[int, str, str, str], ...] = (
    (8080, "http://127.0.0.1:8080/v1/models", "llm", "llm_8080"),
    (8765, "http://127.0.0.1:8765/api/status", "eliza", "eliza_8765"),
    (8766, "http://127.0.0.1:8766/api/status", "voice", "voice_8766"),
    (8767, "http://127.0.0.1:8767/api/status", "bridge", "bridge_8767"),
    (8768, "http://127.0.0.1:8768/api/status", "clara", "clara_8768"),
    (8769, "http://127.0.0.1:8769/api/status", "video", "video_8769"),
    (8774, "http://127.0.0.1:8774/api/health", "rome", "rome_8774"),
)


def supervise_once(timeout: float = 2.5) -> dict[str, bool]:
    """Probe every supervised loopback port independently and start any down backend headlessly."""
    down_services: list[str] = []
    status: dict[str, bool] = {}
    for port, url, launcher, service_key in SUPERVISED_SERVICES:
        ok = zww._http_ok(url, timeout=timeout)
        status[service_key] = ok
        if not ok:
            print(f"[24/7] Port :{port} ({launcher}) down -> starting headlessly...", flush=True)
            down_services.append(service_key)
    if down_services:
        restarted = zww.activate_zoe_computer_stack(launch_gui=False, services=tuple(down_services))
        for service_key in down_services:
            if service_key in restarted:
                status[service_key] = bool(restarted[service_key])
    return status


def main() -> int:
    running = True

    def _stop(_sig: int, _frm: object) -> None:
        nonlocal running
        running = False

    signal.signal(signal.SIGINT, _stop)
    signal.signal(signal.SIGTERM, _stop)

    print("Zoe 24/7 0-Token Stack Watchdog started.", flush=True)
    while running:
        try:
            # Ensure all 7 backend services stay live 24/7 without spawning GUI windows in standby
            supervise_once(timeout=2.5)
        except Exception as exc:
            print(f"[24/7] watchdog error: {exc}", flush=True)
        for _ in range(15):
            if not running:
                break
            time.sleep(1.0)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
