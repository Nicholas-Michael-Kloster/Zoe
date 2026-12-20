#!/usr/bin/env python3
"""Self-healing Cloudflare Quick-Tunnel + Permanent Public Gist Beacon for Zoe Web Chat.

Runs `/home/cowboy/.local/bin/cloudflared tunnel --url http://127.0.0.1:8789 --no-autoupdate`
(or publishes a fixed custom HTTPS origin when `ZOE_PUBLIC_FIXED_URL` is configured),
verifies `/api/public/health` over live HTTPS, and updates a permanent public GitHub Gist
(`zoe-live-beacon.json`) via the active `Ablation-Tool` `gh` keyring so
`https://www.nuclide-research.com/` automatically discovers the live Zoe endpoint
across workstation reboots with zero manual re-publishing and zero repo history churn.
"""

from __future__ import annotations

import argparse
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import re
import signal
import subprocess
import sys
import time
from urllib import request as urlrequest

CLOUDFLARED_BIN = os.environ.get("CLOUDFLARED_BIN", "/home/cowboy/.local/bin/cloudflared")
LOCAL_GATEWAY_URL = os.environ.get("ZOE_PUBLIC_LOCAL_URL", "http://127.0.0.1:8789")
STATE_PATH = Path(os.environ.get("ZOE_PUBLIC_BEACON_STATE", str(Path.home() / ".config/zoe-public-beacon.json")))
TRYCLOUDFLARE_RE = re.compile(r"https://[a-z0-9-]+\.trycloudflare\.com", re.I)


def load_state() -> dict[str, str]:
    if STATE_PATH.is_file():
        try:
            data = json.loads(STATE_PATH.read_text(encoding="utf-8"))
            if isinstance(data, dict):
                return {str(k): str(v) for k, v in data.items()}
        except Exception:
            pass
    return {}


def save_state(state: dict[str, str]) -> None:
    STATE_PATH.parent.mkdir(parents=True, exist_ok=True)
    STATE_PATH.write_text(json.dumps(state, indent=2) + "\n", encoding="utf-8")


def wait_for_health(url: str, timeout_s: float = 35.0) -> bool:
    deadline = time.monotonic() + timeout_s
    health_url = url.rstrip("/") + "/api/public/health"
    while time.monotonic() < deadline:
        try:
            req = urlrequest.Request(health_url, headers={"User-Agent": "ZoePublicBeacon/1.0"})
            with urlrequest.urlopen(req, timeout=5) as resp:
                if resp.status == 200:
                    data = json.loads(resp.read().decode("utf-8"))
                    if isinstance(data, dict) and data.get("service") == "zoe-public-web-gateway":
                        return True
        except Exception:
            pass
        time.sleep(1.5)
    return False


def publish_gist_beacon(gist_id: str, live_url: str, online: bool = True) -> str:
    payload_content = json.dumps(
        {
            "service": "zoe-public-web-gateway",
            "live_url": live_url.rstrip("/"),
            "voice_url": live_url.rstrip("/") + "/voice",
            "online": bool(online),
            "updated_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "constitutional": {
                "advisory_only": True,
                "clinical_action_authorized": False,
                "cure_claim": False,
                "wet_lab_validation_required": True,
                "sentience_claimed": False,
                "zoe_clone_claimed": False,
                "l5_agi_qualified": False,
            },
        },
        indent=2,
    )
    api_body = json.dumps(
        {
            "description": "Nuclide Research Live Zoe Public Chat & Voice Beacon (read-only)",
            "public": True,
            "files": {"zoe-live-beacon.json": {"content": payload_content}},
        }
    )

    if gist_id:
        cmd = ["gh", "api", "-X", "PATCH", f"/gists/{gist_id}", "--input", "-"]
    else:
        cmd = ["gh", "api", "-X", "POST", "/gists", "--input", "-"]

    proc = subprocess.run(cmd, input=api_body, text=True, capture_output=True, check=False, timeout=25)
    if proc.returncode != 0:
        raise RuntimeError(f"gh api gist publish failed ({proc.returncode}): {proc.stderr.strip()}")
    resp = json.loads(proc.stdout)
    new_id = str(resp.get("id") or gist_id)
    if not new_id:
        raise RuntimeError("GitHub Gist response missing id")
    return new_id


def run_beacon_daemon(gist_id_arg: str = "") -> int:
    state = load_state()
    gist_id = gist_id_arg or os.environ.get("ZOE_PUBLIC_GIST_ID", "").strip() or state.get("gist_id", "")
    fixed_url = os.environ.get("ZOE_PUBLIC_FIXED_URL", "").strip()

    if fixed_url:
        print(f"[zoe-public-tunnel] using fixed URL {fixed_url}", flush=True)
        wait_for_health(fixed_url, timeout_s=20.0)
        gist_id = publish_gist_beacon(gist_id, fixed_url, online=True)
        state.update({"gist_id": gist_id, "live_url": fixed_url, "beacon_api": f"https://api.github.com/gists/{gist_id}"})
        save_state(state)
        print(f"[zoe-public-tunnel] beacon published: https://api.github.com/gists/{gist_id}", flush=True)
        return 0

    cmd = [CLOUDFLARED_BIN, "tunnel", "--url", LOCAL_GATEWAY_URL, "--no-autoupdate"]
    print(f"[zoe-public-tunnel] starting {' '.join(cmd)}", flush=True)
    proc = subprocess.Popen(
        cmd,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        bufsize=1,
    )

    current_url = ""
    stopping = False

    def handle_sig(signum: int, _frame: object) -> None:
        nonlocal stopping
        stopping = True
        print(f"[zoe-public-tunnel] caught signal {signum}, shutting down...", flush=True)
        if proc.poll() is None:
            proc.terminate()

    signal.signal(signal.SIGTERM, handle_sig)
    signal.signal(signal.SIGINT, handle_sig)

    try:
        assert proc.stdout is not None
        published = False
        for line in proc.stdout:
            line_s = line.strip()
            if not current_url:
                m = TRYCLOUDFLARE_RE.search(line_s)
                if m:
                    current_url = m.group(0)
                    print(f"[zoe-public-tunnel] tunnel assigned: {current_url}", flush=True)
            if current_url and not published and ("Registered tunnel connection" in line_s or "Connection " in line_s):
                # Allow Cloudflare edge DNS A-record propagation before probing to avoid local NXDOMAIN negative caching
                time.sleep(8.0)
                healthy = wait_for_health(current_url, timeout_s=35.0)
                print(f"[zoe-public-tunnel] live HTTPS health check: {healthy}", flush=True)
                try:
                    gist_id = publish_gist_beacon(gist_id, current_url, online=True)
                    state.update(
                        {
                            "gist_id": gist_id,
                            "live_url": current_url,
                            "voice_url": current_url + "/voice",
                            "beacon_api": f"https://api.github.com/gists/{gist_id}",
                        }
                    )
                    save_state(state)
                    published = True
                    print(f"[zoe-public-tunnel] beacon updated: https://api.github.com/gists/{gist_id}", flush=True)
                except Exception as exc:
                    print(f"[zoe-public-tunnel] WARN beacon publish failed: {exc}", file=sys.stderr, flush=True)
            if stopping:
                break
        rc = proc.wait(timeout=10)
    except Exception:
        if proc.poll() is None:
            proc.kill()
        rc = 1
    finally:
        if stopping and gist_id and current_url:
            try:
                publish_gist_beacon(gist_id, current_url, online=False)
            except Exception:
                pass
    return 0 if stopping else rc


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Run Cloudflare quick tunnel and update permanent Zoe public beacon.")
    parser.add_argument("--gist-id", default="", help="Existing GitHub Gist ID to update")
    args = parser.parse_args(argv)
    return run_beacon_daemon(gist_id_arg=args.gist_id)


if __name__ == "__main__":
    raise SystemExit(main())
