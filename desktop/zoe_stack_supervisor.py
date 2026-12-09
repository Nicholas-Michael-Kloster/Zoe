#!/usr/bin/env python3
"""Unified Local Stack Supervisor for the All-in-One Zoe Desktop Program.

Pure Python standard library (zero third-party dependencies, 100% loopback-only,
$0.00 cloud tokens). Probes, reports, and safely starts or toggles Zoe's local
offline services, wake-word daemon, and native companion tools from one place:
  - Talk & Voice: Whisper Bridge (:8767), Kokoro Voice Studio (:8766), Live Video Call (:8769)
  - Workspaces:   Zoe-ELIZA Atelier (:8765), Dual-Peer Clara (:8768), GEM/Rome (:8774), Frontier OS (:8780)
  - Local Engine: Qwen2.5 LLM (:8080), Browser Pilot Relay (:8781), Mindful FaceTime (:8088)
  - Hands-Free:   Always-on local wake-word daemon ("Hi Zoe, it's Nick")
  - Native Tools: Zoe Ears + Mouth + Sign Language, Zoe-GEM OS (UEFI KVM)

Strict Constitutional & Safety Invariants:
  advisory_only=True | clinical_action_authorized=False | cure_claim=False |
  wet_lab_validation_required=True | sentience_claimed=False |
  zoe_clone_claimed=False | l5_agi_qualified=False | loopback_only=True |
  external_actions=0 | tokens_used=0
"""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
import platform
import shutil
import subprocess
import threading
import time
from typing import Any
import urllib.error
import urllib.parse
import urllib.request

CONTRACT = "zoe-unified-app/v1"
WAKE_STATE_FILE = Path("/tmp/zoe_wake_state.json")
WAKE_PHRASE = "Hi Zoe, it's Nick"
SLEEP_PHRASE = "bye zoe / sleep zoe"
_MAX_STATE_BYTES = 65536
_ACTION_LOCK = threading.Lock()

SAFETY_INVARIANTS: dict[str, Any] = {
    "advisory_only": True,
    "clinical_action_authorized": False,
    "flight_control_authorized": False,
    "cure_claim": False,
    "sentience_claimed": False,
    "l5_agi_qualified": False,
    "zoe_clone_claimed": False,
    "auto_flash_allowed": False,
    "wet_lab_validation_required": True,
    "external_actions": 0,
    "loopback_only": True,
    "tokens_used": 0,
    "cloud_cost_usd": 0.0,
}

CONSTITUTIONAL_FIELDS: dict[str, Any] = {
    "advisory_only": True,
    "clinical_action_authorized": False,
    "cure_claim": False,
    "wet_lab_validation_required": True,
    "sentience_claimed": False,
    "zoe_clone_claimed": False,
    "l5_agi_qualified": False,
    "loopback_only": True,
    "external_actions": 0,
    "tokens_used": 0,
    "cloud_cost_usd": 0.0,
}

_LOOPBACK_HOSTS: frozenset[str] = frozenset({"127.0.0.1", "localhost", "::1"})

SERVICE_SPECS: tuple[dict[str, Any], ...] = (
    {
        "key": "whisper",
        "label": "Talk with Zoe (Whisper STT)",
        "short_label": "Talk :8767",
        "role": "Hands-free local faster-whisper mic bridge + multimodal voice conversation",
        "category": "talk",
        "port": 8767,
        "env_var": "ZOE_WHISPER_URL",
        "default_base": "http://127.0.0.1:8767",
        "probe_path": "/api/status",
        "embed_path": "/",
        "core": True,
        "systemd_unit": "zoe-247-stack.service",
    },
    {
        "key": "kokoro",
        "label": "Zoe-Voice Studio (Kokoro + MIDI)",
        "short_label": "Voice :8766",
        "role": "Offline Kokoro-82M expressive speech, 5-knob mood synth, and vocal anatomy",
        "category": "talk",
        "port": 8766,
        "env_var": "ZOE_KOKORO_URL",
        "default_base": "http://127.0.0.1:8766",
        "probe_path": "/api/status",
        "embed_path": "/",
        "core": True,
        "systemd_unit": "zoe-247-stack.service",
    },
    {
        "key": "video",
        "label": "Zoe Live Video Call",
        "short_label": "Video :8769",
        "role": "Local hands-free webcam, microphone, and animated avatar conversation",
        "category": "talk",
        "port": 8769,
        "env_var": "ZOE_VIDEO_URL",
        "default_base": "http://127.0.0.1:8769",
        "probe_path": "/api/status",
        "embed_path": "/",
        "core": True,
        "systemd_unit": "zoe-247-stack.service",
    },
    {
        "key": "eliza",
        "label": "Zoe-ELIZA x GEM Atelier",
        "short_label": "ELIZA :8765",
        "role": "Two-gear offline conversational mind plus Orbit, Proof, Artline, and Forge routes",
        "category": "workspace",
        "port": 8765,
        "env_var": "ZOE_ELIZA_URL",
        "default_base": "http://127.0.0.1:8765",
        "probe_path": "/api/status",
        "embed_path": "/",
        "core": True,
        "systemd_unit": "zoe-247-stack.service",
    },
    {
        "key": "clara",
        "label": "Dual-Peer Zoe & Clara",
        "short_label": "Clara :8768",
        "role": "Equal L1-L5 epistemic balance peer (Theorem 15 anti-echo-chamber check)",
        "category": "workspace",
        "port": 8768,
        "env_var": "ZOE_CLARA_URL",
        "default_base": "http://127.0.0.1:8768",
        "probe_path": "/api/status",
        "embed_path": "/",
        "core": True,
        "systemd_unit": "zoe-247-stack.service",
    },
    {
        "key": "rome",
        "label": "Zoe GEM / Atari TOS / Rome OS",
        "short_label": "Rome :8774",
        "role": "Digital Research GEM, NeoDesk 4, 4 sister worlds, and Browser Rome desktop",
        "category": "workspace",
        "port": 8774,
        "env_var": "ZOE_ROME_URL",
        "default_base": "http://127.0.0.1:8774",
        "probe_path": "/api/health",
        "embed_path": "/",
        "core": True,
        "systemd_unit": "zoe-247-stack.service",
    },
    {
        "key": "frontier",
        "label": "Zoe Frontier OS Workbench",
        "short_label": "Frontier :8780",
        "role": "12-tab Creative Intelligence Frontier OS local workbench",
        "category": "workspace",
        "port": 8780,
        "env_var": "ZOE_FRONTIER_URL",
        "default_base": "http://127.0.0.1:8780",
        "probe_path": "/",
        "embed_path": "/",
        "core": True,
        "systemd_unit": "zoe-frontier-os.service",
    },
    {
        "key": "llm",
        "label": "Local Qwen2.5 LLM Engine",
        "short_label": "Qwen :8080",
        "role": "Offline OpenAI-compatible loopback language model powering local Zoe replies",
        "category": "engine",
        "port": 8080,
        "env_var": "ZOE_LLM_URL",
        "default_base": "http://127.0.0.1:8080",
        "probe_path": "/v1/models",
        "embed_path": None,
        "core": True,
        "systemd_unit": "zoe-247-stack.service",
    },
    {
        "key": "browser_pilot",
        "label": "Native Browser Pilot Relay",
        "short_label": "Pilot :8781",
        "role": "Loopback Brave MV3 relay with anti-CAPTCHA and password guardrails",
        "category": "engine",
        "port": 8781,
        "env_var": "ZOE_PILOT_URL",
        "default_base": "http://127.0.0.1:8781",
        "probe_path": "/",
        "embed_path": None,
        "core": False,
        "accept_auth_401": True,
        "systemd_unit": "zoe-browser-pilot.service",
    },
    {
        "key": "facetime",
        "label": "Mindful FaceTime + SIMA-Genie 4",
        "short_label": "FaceTime :8088",
        "role": "On-demand Guided Vision 64->256 and multimodal studio ($0.00 mock default)",
        "category": "optional",
        "port": 8088,
        "env_var": "ZOE_FACETIME_URL",
        "default_base": "http://127.0.0.1:8088",
        "probe_path": "/api/health",
        "embed_path": "/",
        "core": False,
        "systemd_unit": None,
    },
)

SERVICE_SPEC_BY_KEY: dict[str, dict[str, Any]] = {spec["key"]: spec for spec in SERVICE_SPECS}

EXTENDED_BRIDGE_SPECS: tuple[dict[str, Any], ...] = (
    {
        "key": "aza_terminal",
        "label": "Zoe AZA Terminal Bridge",
        "short_label": "AZA :18765",
        "role": "Read-only loopback probe for Zoe AZA terminal and unified metacognition bridge",
        "category": "bridge",
        "port": 18765,
        "env_var": "ZOE_AZA_URL",
        "default_base": "http://127.0.0.1:18765",
        "probe_path": "/api/health",
        "embed_path": "/",
        "core": False,
        "read_only": True,
        "systemd_unit": None,
    },
    {
        "key": "zoe_trinity",
        "label": "Zoe Trinity Companion",
        "short_label": "Trinity :18767",
        "role": "Read-only loopback probe for three-plane Tiny Zoe Q0.15 bridge (alt port avoiding zoe-voice :8767)",
        "category": "bridge",
        "port": 18767,
        "env_var": "ZOE_TRINITY_URL",
        "default_base": "http://127.0.0.1:18767",
        "probe_path": "/api/health",
        "embed_path": "/",
        "core": False,
        "read_only": True,
        "collides_with_default_port": 8767,
        "systemd_unit": None,
    },
)

EXTENDED_BRIDGE_BY_KEY: dict[str, dict[str, Any]] = {spec["key"]: spec for spec in EXTENDED_BRIDGE_SPECS}

COMPANION_SPECS: tuple[dict[str, Any], ...] = (
    {
        "key": "ears_mouth_sign",
        "label": "Zoe Ears + Mouth + Sign Language",
        "description": "Native 24-band tonotopic acoustic ear canal, animated viseme mouth, and ASL studio",
        "proc_pattern": "zoe_ears_mouth_sign_app.py",
    },
    {
        "key": "zoe_gem_os",
        "label": "Zoe-GEM OS v2.0 (UEFI KVM)",
        "description": "Bare-metal UEFI x86_64 QEMU/KVM desktop with /dev/fb0 GEM framebuffer and UMA airlock",
        "proc_pattern": "qemu-system-x86_64",
    },
)

COMPANION_BY_KEY: dict[str, dict[str, Any]] = {spec["key"]: spec for spec in COMPANION_SPECS}

ALLOWED_ACTIONS: frozenset[str] = frozenset(
    {
        "status",
        "start_all",
        "start_service",
        "wake_start",
        "wake_stop",
        "wake_toggle",
        "launch_companion",
    }
)


def _is_no_spawn() -> bool:
    return os.environ.get("ZOE_STACK_NO_SPAWN", "").strip().lower() in ("1", "true", "yes")


def _bounded_probe_timeout(timeout: float) -> float:
    return max(0.05, min(0.35, float(timeout)))


def validate_loopback_base_url(raw_url: str, fallback: str) -> str:
    """Return a normalized loopback-only HTTP(S) base URL, falling back on invalid or remote URLs."""
    candidate = (raw_url or "").strip().rstrip("/")
    if not candidate:
        return fallback.rstrip("/")
    parsed = urllib.parse.urlsplit(candidate)
    host = (parsed.hostname or "").strip().lower()
    if parsed.scheme not in ("http", "https") or host not in _LOOPBACK_HOSTS:
        return fallback.rstrip("/")
    return f"{parsed.scheme}://{parsed.netloc}"


def resolve_service_base_url(spec: dict[str, Any]) -> str:
    """Resolve a service base URL from its env override while enforcing strict loopback confinement."""
    fallback = str(spec["default_base"]).rstrip("/")
    env_val = os.environ.get(str(spec["env_var"]), "")
    resolved = validate_loopback_base_url(env_val, fallback)
    blocked_port = spec.get("collides_with_default_port")
    if blocked_port is not None:
        parsed = urllib.parse.urlsplit(resolved)
        if parsed.port == int(blocked_port):
            return fallback
    return resolved


def _probe_http_url(url: str, timeout: float = 0.35, *, accept_auth_401: bool = False) -> dict[str, Any]:
    """Perform a bounded loopback HTTP GET probe using urllib.request.urlopen(url, timeout=...)."""
    t0 = time.monotonic()
    try:
        with urllib.request.urlopen(url, timeout=timeout) as resp:
            return {
                "url": url,
                "reachable": True,
                "status_code": int(getattr(resp, "status", 200)),
                "latency_ms": round((time.monotonic() - t0) * 1000.0, 2),
                "error": None,
            }
    except urllib.error.HTTPError as exc:
        code = int(getattr(exc, "code", 0))
        if accept_auth_401 and code in (401, 403):
            return {
                "url": url,
                "reachable": True,
                "status_code": code,
                "latency_ms": round((time.monotonic() - t0) * 1000.0, 2),
                "error": None,
            }
        return {
            "url": url,
            "reachable": False,
            "status_code": code or None,
            "latency_ms": round((time.monotonic() - t0) * 1000.0, 2),
            "error": str(exc)[:120],
        }
    except Exception as exc:
        return {
            "url": url,
            "reachable": False,
            "status_code": None,
            "latency_ms": round((time.monotonic() - t0) * 1000.0, 2),
            "error": str(exc)[:120],
        }


def _gui_env() -> dict[str, str]:
    """Assemble safe local desktop/systemd environment variables."""
    env = dict(os.environ)
    if platform.system() != "Linux":
        return env
    uid = os.getuid()
    rt = env.get("XDG_RUNTIME_DIR", "").strip() or f"/run/user/{uid}"
    env["XDG_RUNTIME_DIR"] = rt
    if not env.get("DBUS_SESSION_BUS_ADDRESS", "").strip():
        env["DBUS_SESSION_BUS_ADDRESS"] = f"unix:path={rt}/bus"
    if not env.get("WAYLAND_DISPLAY", "").strip() and (Path(rt) / "wayland-0").exists():
        env["WAYLAND_DISPLAY"] = "wayland-0"
    if not env.get("DISPLAY", "").strip() and Path("/tmp/.X11-unix/X0").exists():
        env["DISPLAY"] = ":0"
    if not env.get("XAUTHORITY", "").strip():
        rt_path = Path(rt)
        if rt_path.is_dir():
            auths = sorted(
                rt_path.glob(".mutter-Xwaylandauth.*"),
                key=lambda p: p.stat().st_mtime,
                reverse=True,
            )
            if auths:
                env["XAUTHORITY"] = str(auths[0])
    return env


def _systemd_user_unit_exists(unit: str) -> bool:
    """Return True if the given systemd user unit file is installed on disk."""
    if platform.system() != "Linux" or not shutil.which("systemctl"):
        return False
    unit_path = Path.home() / ".config" / "systemd" / "user" / unit
    return unit_path.is_file()


def _systemd_user_is_active(unit: str) -> bool | None:
    """Return True/False for systemd --user unit active state, or None if unavailable."""
    if not _systemd_user_unit_exists(unit):
        return None
    try:
        proc = subprocess.run(
            ["systemctl", "--user", "is-active", unit],
            env=_gui_env(),
            capture_output=True,
            text=True,
            timeout=1.2,
            check=False,
        )
        return proc.stdout.strip() == "active"
    except Exception:
        return None


def _proc_running(pattern: str) -> bool:
    """Return True if a matching local process is running (Linux pgrep)."""
    if platform.system() != "Linux" or not shutil.which("pgrep"):
        return False
    try:
        proc = subprocess.run(
            ["pgrep", "-f", pattern],
            capture_output=True,
            text=True,
            timeout=1.0,
            check=False,
        )
        return proc.returncode == 0 and bool(proc.stdout.strip())
    except Exception:
        return False


def _service_command(key: str, home: Path, repo_root: Path | None = None) -> list[str] | None:
    """Resolve the allowlisted local launch argv for one service key, or None if not installed."""
    sec_py = home / "security-tools" / "bin" / "python3"
    sec_zoe = home / "security-tools" / "bin" / "zoe"
    voice_py = home / "zoe-voice" / ".venv" / "bin" / "python"
    voice_cli = home / "zoe-voice" / ".venv" / "bin" / "zoe-voice"

    if key == "llm":
        srv = home / "zoe-voice" / "zoe_local_llm_server.py"
        if sec_py.is_file() and srv.is_file():
            return [str(sec_py), str(srv), "--host", "127.0.0.1", "--port", "8080"]
    elif key == "eliza":
        if sec_zoe.is_file():
            return [str(sec_zoe), "eliza", "serve", "--host", "127.0.0.1", "--port", "8765", "--no-open"]
    elif key == "kokoro":
        if voice_cli.is_file():
            return [str(voice_cli), "studio", "--host", "127.0.0.1", "--port", "8766", "--no-browser"]
    elif key == "whisper":
        bridge = home / "zoe-voice" / "zoe_talk_bridge.py"
        if voice_py.is_file() and bridge.is_file():
            return [str(voice_py), str(bridge), "--host", "127.0.0.1", "--port", "8767", "--whisper", "base.en"]
    elif key == "clara":
        if sec_zoe.is_file():
            return [str(sec_zoe), "clara", "--serve", "--port", "8768"]
    elif key == "video":
        vid = home / "zoe-voice" / "zoe_video_call.py"
        if voice_py.is_file() and vid.is_file():
            return [str(voice_py), str(vid), "--host", "127.0.0.1", "--port", "8769"]
    elif key == "rome":
        rome = home / "zoe_gem_desktop.py"
        if sec_py.is_file() and rome.is_file():
            return [str(sec_py), str(rome), "--port", "8774"]
    elif key == "frontier":
        fr = home / "zoe-frontier-os" / "zoe-frontier"
        if fr.is_file():
            return [str(fr), "serve", "--host", "127.0.0.1", "--port", "8780"]
    elif key == "browser_pilot":
        bp_root = home / "zoe-frontier-os"
        if sec_py.is_file() and bp_root.is_dir():
            return [str(sec_py), "-m", "zoe_frontier_os.desktop.browser_pilot", "--port", "8781", "serve"]
    elif key == "facetime":
        roots = [repo_root] if repo_root else []
        roots.append(Path("/media/cowboy/research/zoe-monorepo"))
        for root in roots:
            if root is None:
                continue
            orch = root / "components" / "zoe-sima-facetime" / "zoe_sima_orchestrator.py"
            if sec_py.is_file() and orch.is_file():
                return [str(sec_py), str(orch), "--host", "127.0.0.1", "--port", "8088"]
    return None


def _companion_command(key: str, home: Path) -> list[str] | None:
    """Resolve the allowlisted launch argv for a native companion app, or None if unavailable."""
    if key == "ears_mouth_sign":
        wrapper = home / "zoe-ears-mouth-sign"
        if wrapper.is_file() and os.access(wrapper, os.X_OK):
            return [str(wrapper)]
        script = home / "zoe-acoustic-bridge" / "zoe_ears_mouth_sign_app.py"
        if script.is_file():
            return ["/usr/bin/python3", "-B", str(script)]
    elif key == "zoe_gem_os":
        launcher = home / "zoe-os"
        if launcher.is_file() and os.access(launcher, os.X_OK):
            return [str(launcher)]
    return None


def get_wake_word_status(home: Path | None = None) -> dict[str, Any]:
    """Inspect the local hands-free wake-word daemon status without mutating anything."""
    resolved_home = home or Path.home()
    script = resolved_home / "zoe-acoustic-bridge" / "zoe_wake_word.py"
    unit_installed = _systemd_user_unit_exists("zoe-wake-word.service")
    unit_active = _systemd_user_is_active("zoe-wake-word.service") if unit_installed else None
    proc_active = _proc_running("[z]oe_wake_word.py")
    active = bool(unit_active) or proc_active

    state_mode = "stopped"
    last_heard = ""
    updated_at: Any = None
    if active:
        state_mode = "standby"
        if WAKE_STATE_FILE.is_file() and not WAKE_STATE_FILE.is_symlink():
            try:
                with WAKE_STATE_FILE.open("rb") as fh:
                    raw_bytes = fh.read(_MAX_STATE_BYTES + 1)
                if len(raw_bytes) <= _MAX_STATE_BYTES:
                    raw = json.loads(raw_bytes.decode("utf-8", errors="replace"))
                    if isinstance(raw, dict):
                        mode_val = str(raw.get("mode") or raw.get("state") or "").strip().lower()
                        if mode_val:
                            state_mode = mode_val
                        last_heard = str(raw.get("last_heard") or raw.get("transcript") or "")[:120]
                        updated_at = raw.get("updated_at") or raw.get("ts")
            except Exception:
                pass

    return {
        "available": script.is_file() or unit_installed,
        "active": active,
        "systemd_unit": "zoe-wake-word.service" if unit_installed else None,
        "mode": state_mode,
        "wake_phrase": WAKE_PHRASE,
        "sleep_phrase": SLEEP_PHRASE,
        "last_heard": last_heard,
        "updated_at": updated_at,
        "loopback_only": True,
    }


def get_companions_status(home: Path | None = None) -> list[dict[str, Any]]:
    """Return availability and live running status for native companion tools."""
    resolved_home = home or Path.home()
    items: list[dict[str, Any]] = []
    for spec in COMPANION_SPECS:
        cmd = _companion_command(spec["key"], resolved_home)
        items.append(
            {
                "key": spec["key"],
                "label": spec["label"],
                "description": spec["description"],
                "available": cmd is not None,
                "running": _proc_running(str(spec["proc_pattern"])) if cmd is not None else False,
            }
        )
    return items


def probe_extended_bridges(timeout: float = 0.35) -> list[dict[str, Any]]:
    """Read-only parallel loopback probes for extended ecosystem bridges (AZA :18765, Trinity :18767)."""
    probe_timeout = max(0.05, min(5.0, float(timeout)))

    def _probe_bridge(spec: dict[str, Any]) -> dict[str, Any]:
        base_url = resolve_service_base_url(spec)
        probe_url = base_url + str(spec["probe_path"])
        probe = _probe_http_url(probe_url, timeout=probe_timeout)
        embed_path = spec.get("embed_path")
        return {
            "key": spec["key"],
            "label": spec["label"],
            "short_label": spec["short_label"],
            "role": spec["role"],
            "category": spec["category"],
            "port": int(spec["port"]),
            "base_url": base_url,
            "probe_url": probe_url,
            "embed_url": (base_url + str(embed_path)) if embed_path else None,
            "read_only": True,
            "reachable": bool(probe["reachable"]),
            "status_code": probe["status_code"],
            "latency_ms": probe["latency_ms"],
            "error": probe["error"],
        }

    with ThreadPoolExecutor(max_workers=max(1, len(EXTENDED_BRIDGE_SPECS))) as pool:
        return list(pool.map(_probe_bridge, EXTENDED_BRIDGE_SPECS))


def get_xray_status(timeout: float = 0.35, *, probe: bool = True) -> dict[str, Any]:
    """Read-only loopback status helper for :8080/xray respecting ZOE_STACK_NO_SPAWN=1 and 0.35s timeout."""
    base_url = resolve_service_base_url(SERVICE_SPEC_BY_KEY["llm"])
    xray_url = f"{base_url}/xray"
    models_url = f"{base_url}/v1/models"
    no_spawn = _is_no_spawn()
    if not probe:
        return {
            "contract": CONTRACT,
            "key": "xray",
            "base_url": base_url,
            "xray_url": xray_url,
            "models_url": models_url,
            "probed": False,
            "llm_reachable": False,
            "xray_reachable": False,
            "status_code": None,
            "latency_ms": 0.0,
            "no_spawn": no_spawn,
            "error": None,
            **CONSTITUTIONAL_FIELDS,
            "safety_invariants": dict(SAFETY_INVARIANTS),
        }
    probe_timeout = _bounded_probe_timeout(timeout)
    with ThreadPoolExecutor(max_workers=2) as pool:
        m_fut = pool.submit(_probe_http_url, models_url, probe_timeout)
        x_fut = pool.submit(_probe_http_url, xray_url, probe_timeout)
        models_probe = m_fut.result()
        xray_probe = x_fut.result()
    return {
        "contract": CONTRACT,
        "key": "xray",
        "base_url": base_url,
        "xray_url": xray_url,
        "models_url": models_url,
        "probed": True,
        "llm_reachable": bool(models_probe["reachable"]),
        "xray_reachable": bool(xray_probe["reachable"]),
        "status_code": xray_probe["status_code"],
        "latency_ms": xray_probe["latency_ms"],
        "no_spawn": no_spawn,
        "error": xray_probe["error"],
        **CONSTITUTIONAL_FIELDS,
        "safety_invariants": dict(SAFETY_INVARIANTS),
    }


def get_frontier_status(
    timeout: float = 0.35,
    *,
    probe: bool = True,
    home: Path | None = None,
) -> dict[str, Any]:
    """Read-only loopback status helper for :8780 zoe-frontier-os respecting ZOE_STACK_NO_SPAWN=1 and 0.35s timeout."""
    resolved_home = home or Path.home()
    spec = SERVICE_SPEC_BY_KEY["frontier"]
    base_url = resolve_service_base_url(spec)
    health_url = f"{base_url}/api/health"
    no_spawn = _is_no_spawn()
    available_locally = _service_command("frontier", resolved_home) is not None
    if not probe:
        return {
            "contract": CONTRACT,
            "key": "frontier",
            "port": int(spec["port"]),
            "base_url": base_url,
            "health_url": health_url,
            "probed": False,
            "reachable": False,
            "status_code": None,
            "latency_ms": 0.0,
            "available_locally": available_locally,
            "no_spawn": no_spawn,
            "error": None,
            **CONSTITUTIONAL_FIELDS,
            "safety_invariants": dict(SAFETY_INVARIANTS),
        }
    probe_timeout = _bounded_probe_timeout(timeout)
    health_probe = _probe_http_url(health_url, timeout=probe_timeout)
    return {
        "contract": CONTRACT,
        "key": "frontier",
        "port": int(spec["port"]),
        "base_url": base_url,
        "health_url": health_url,
        "probed": True,
        "reachable": bool(health_probe["reachable"]),
        "status_code": health_probe["status_code"],
        "latency_ms": health_probe["latency_ms"],
        "available_locally": available_locally,
        "no_spawn": no_spawn,
        "error": health_probe["error"],
        **CONSTITUTIONAL_FIELDS,
        "safety_invariants": dict(SAFETY_INVARIANTS),
    }


def ecosystem_ports(
    timeout: float = 0.35,
    *,
    home: Path | None = None,
    repo_root: Path | None = None,
    probe: bool = True,
) -> dict[str, Any]:
    """Return a combined read-only loopback snapshot of the 10 core services plus extended bridges."""
    probe_timeout = _bounded_probe_timeout(timeout)
    if probe:
        core_doc = probe_all_services(
            timeout=probe_timeout,
            home=home,
            repo_root=repo_root,
            include_system_checks=False,
            include_extended_bridges=True,
        )
        whisper_up = bool(core_doc["endpoints"].get("whisper", {}).get("reachable"))
        core_services = core_doc["services"]
        extended_bridges = core_doc["extended_bridges"]
    else:
        whisper_up = False
        core_services = []
        extended_bridges = [
            {
                "key": spec["key"],
                "label": spec["label"],
                "short_label": spec["short_label"],
                "role": spec["role"],
                "category": spec["category"],
                "port": int(spec["port"]),
                "base_url": resolve_service_base_url(spec),
                "probe_url": resolve_service_base_url(spec) + str(spec["probe_path"]),
                "embed_url": (resolve_service_base_url(spec) + str(spec["embed_path"])) if spec.get("embed_path") else None,
                "read_only": True,
                "reachable": False,
                "status_code": None,
                "latency_ms": 0.0,
                "error": None,
            }
            for spec in EXTENDED_BRIDGE_SPECS
        ]

    port_advisories: list[dict[str, Any]] = []
    if whisper_up:
        port_advisories.append(
            {
                "port": 8767,
                "holder": "whisper (zoe-voice Talk Bridge)",
                "affected": "zoe_trinity",
                "recommended_port": 18767,
                "guidance": "127.0.0.1:8767 is occupied by zoe-voice; launch zoe_trinity.py with --port 18767 or --auto-port.",
            }
        )
    return {
        "contract": CONTRACT,
        "core_services": core_services,
        "extended_bridges": extended_bridges,
        "port_advisories": port_advisories,
        "xray": get_xray_status(timeout=probe_timeout, probe=probe),
        "frontier_status": get_frontier_status(timeout=probe_timeout, probe=probe, home=home),
        "no_spawn": _is_no_spawn(),
        **CONSTITUTIONAL_FIELDS,
        "safety_invariants": dict(SAFETY_INVARIANTS),
    }


def probe_all_services(
    timeout: float = 0.35,
    *,
    home: Path | None = None,
    repo_root: Path | None = None,
    include_system_checks: bool = True,
    include_extended_bridges: bool = True,
) -> dict[str, Any]:
    """Probe all unified Zoe loopback services in parallel and build a complete stack snapshot."""
    resolved_home = home or Path.home()
    probe_timeout = max(0.05, min(5.0, float(timeout)))

    def _probe_spec(spec: dict[str, Any]) -> tuple[dict[str, Any], dict[str, Any]]:
        base_url = resolve_service_base_url(spec)
        probe_url = base_url + str(spec["probe_path"])
        probe = _probe_http_url(
            probe_url,
            timeout=probe_timeout,
            accept_auth_401=bool(spec.get("accept_auth_401", False)),
        )
        embed_path = spec.get("embed_path")
        embed_url = (base_url + str(embed_path)) if embed_path else None
        available_locally = _service_command(spec["key"], resolved_home, repo_root=repo_root) is not None
        row = {
            "key": spec["key"],
            "label": spec["label"],
            "short_label": spec["short_label"],
            "role": spec["role"],
            "category": spec["category"],
            "port": int(spec["port"]),
            "base_url": base_url,
            "probe_url": probe_url,
            "embed_url": embed_url,
            "core": bool(spec["core"]),
            "available_locally": available_locally,
            "reachable": bool(probe["reachable"]),
            "status_code": probe["status_code"],
            "latency_ms": probe["latency_ms"],
            "error": probe["error"],
        }
        return row, probe

    services: list[dict[str, Any]] = []
    endpoints: dict[str, dict[str, Any]] = {}
    with ThreadPoolExecutor(max_workers=min(14, len(SERVICE_SPECS) + 4)) as pool:
        wake_fut = pool.submit(get_wake_word_status, resolved_home) if include_system_checks else None
        comp_fut = pool.submit(get_companions_status, resolved_home) if include_system_checks else None
        ext_fut = pool.submit(probe_extended_bridges, probe_timeout) if include_extended_bridges else None
        results = list(pool.map(_probe_spec, SERVICE_SPECS))
        wake_status = wake_fut.result() if wake_fut is not None else None
        companions_status = comp_fut.result() if comp_fut is not None else []
        extended_bridges = ext_fut.result() if ext_fut is not None else []
    for row, probe in results:
        services.append(row)
        endpoints[row["key"]] = probe

    core_rows = [r for r in services if r["core"]]
    core_online = sum(1 for r in core_rows if r["reachable"])
    total_online = sum(1 for r in services if r["reachable"])

    doc: dict[str, Any] = {
        "contract": CONTRACT,
        "services": services,
        "endpoints": endpoints,
        "summary": {
            "core_online": core_online,
            "core_total": len(core_rows),
            "total_online": total_online,
            "total_services": len(services),
            "all_core_ready": core_online == len(core_rows),
        },
        **CONSTITUTIONAL_FIELDS,
        "safety_invariants": dict(SAFETY_INVARIANTS),
    }
    if include_extended_bridges:
        doc["extended_bridges"] = extended_bridges
    if wake_status is not None:
        doc["wake_word"] = wake_status
    if include_system_checks:
        doc["companions"] = companions_status
    return doc


def _spawn_detached(
    cmd: list[str],
    *,
    cwd: Path | None = None,
    extra_env: dict[str, str] | None = None,
) -> bool:
    """Spawn an allowlisted local program cleanly without shell interpolation."""
    env = _gui_env()
    if extra_env:
        env.update(extra_env)
    try:
        subprocess.Popen(
            cmd,
            cwd=str(cwd) if cwd and cwd.is_dir() else None,
            env=env,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            start_new_session=True,
        )
        return True
    except OSError:
        return False


def _run_systemctl_user(verb: str, *units: str) -> bool:
    """Run a strict allowlisted systemctl --user verb (start/stop/restart) on known Zoe units."""
    if verb not in ("start", "stop", "restart") or not units:
        return False
    if platform.system() != "Linux" or not shutil.which("systemctl"):
        return False
    installed = [u for u in units if _systemd_user_unit_exists(u)]
    if not installed:
        return False
    try:
        proc = subprocess.run(
            ["systemctl", "--user", verb, *installed],
            env=_gui_env(),
            capture_output=True,
            text=True,
            timeout=5.0,
            check=False,
        )
        return proc.returncode == 0
    except Exception:
        return False


def _start_single_service(
    key: str,
    *,
    home: Path,
    repo_root: Path | None,
    no_spawn: bool,
) -> dict[str, Any]:
    """Ensure one allowlisted loopback service is running."""
    spec = SERVICE_SPEC_BY_KEY[key]
    base_url = resolve_service_base_url(spec)
    probe_url = base_url + str(spec["probe_path"])
    if _probe_http_url(
        probe_url,
        timeout=0.35,
        accept_auth_401=bool(spec.get("accept_auth_401", False)),
    )["reachable"]:
        return {"ok": True, "key": key, "started": False, "already_running": True, "message": f"{spec['label']} already online."}

    cmd = _service_command(key, home, repo_root=repo_root)
    unit = spec.get("systemd_unit")
    if no_spawn:
        return {
            "ok": True,
            "key": key,
            "started": False,
            "dry_run": True,
            "available_locally": cmd is not None or bool(unit and _systemd_user_unit_exists(str(unit))),
            "message": f"Dry-run: would start {spec['label']}.",
        }

    if unit and _systemd_user_unit_exists(str(unit)) and key in ("frontier", "browser_pilot"):
        if _run_systemctl_user("start", str(unit)):
            return {"ok": True, "key": key, "started": True, "message": f"Started {unit} for {spec['label']}."}

    if cmd is None:
        return {
            "ok": False,
            "key": key,
            "started": False,
            "message": f"{spec['label']} is not installed in this environment.",
        }

    extra_env: dict[str, str] = {}
    cwd: Path | None = None
    if key == "frontier":
        cwd = home / "zoe-frontier-os"
        extra_env["PYTHONPATH"] = str(cwd)
    elif key == "browser_pilot":
        cwd = home / "zoe-frontier-os"
        extra_env["PYTHONPATH"] = str(cwd)
    elif key == "facetime":
        extra_env["ZOE_STUDIO_MOCK"] = os.environ.get("ZOE_STUDIO_MOCK", "1")

    launched = _spawn_detached(cmd, cwd=cwd, extra_env=extra_env)
    return {
        "ok": launched,
        "key": key,
        "started": launched,
        "message": f"Launched {spec['label']} on loopback :{spec['port']}." if launched else f"Failed to launch {spec['label']}.",
    }


def _control_wake_word(mode: str, *, home: Path, no_spawn: bool) -> dict[str, Any]:
    """Start, stop, or toggle the local wake-word daemon."""
    current = get_wake_word_status(home)
    want_on = (not current["active"]) if mode == "wake_toggle" else (mode == "wake_start")

    if no_spawn:
        return {
            "ok": True,
            "action": mode,
            "desired_active": want_on,
            "dry_run": True,
            "message": f"Dry-run: wake-word would be {'enabled' if want_on else 'paused'}.",
        }

    unit_exists = _systemd_user_unit_exists("zoe-wake-word.service")
    if want_on:
        if current["active"]:
            return {"ok": True, "action": mode, "active": True, "message": f"Wake-word already listening for \"{WAKE_PHRASE}\"."}
        if unit_exists and _run_systemctl_user("start", "zoe-wake-word.service"):
            return {"ok": True, "action": mode, "active": True, "message": f"Wake-word started. Say \"{WAKE_PHRASE}\"."}
        script = home / "zoe-acoustic-bridge" / "zoe_wake_word.py"
        if script.is_file():
            ok = _spawn_detached(["/usr/bin/python3", "-B", str(script), "--voice", "zoe", "--gear", "frontier"])
            return {"ok": ok, "action": mode, "active": ok, "message": f"Wake-word started. Say \"{WAKE_PHRASE}\"." if ok else "Failed to start wake-word daemon."}
        return {"ok": False, "action": mode, "active": False, "message": "Wake-word daemon is not installed in this environment."}

    # Turn off wake-word cleanly
    if not current["active"]:
        return {"ok": True, "action": mode, "active": False, "message": "Wake-word already paused."}
    if unit_exists and _run_systemctl_user("stop", "zoe-wake-word.service"):
        return {"ok": True, "action": mode, "active": False, "message": "Wake-word paused."}
    if platform.system() == "Linux" and shutil.which("pkill"):
        try:
            subprocess.run(
                ["pkill", "-f", "[z]oe_wake_word.py"],
                check=False,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                timeout=2.0,
            )
            return {"ok": True, "action": mode, "active": False, "message": "Wake-word stopped."}
        except subprocess.TimeoutExpired:
            return {"ok": False, "action": mode, "active": current["active"], "message": "Timed out stopping wake-word daemon."}
    return {"ok": False, "action": mode, "active": current["active"], "message": "Could not stop wake-word daemon."}


def _dispatch_mutating_action(
    clean_action: str,
    clean_target: str | None,
    *,
    resolved_home: Path,
    repo_root: Path | None,
    no_spawn: bool,
) -> dict[str, Any]:
    """Execute a validated mutating supervisor action under _ACTION_LOCK."""
    if clean_action == "start_service":
        if not clean_target or clean_target not in SERVICE_SPEC_BY_KEY:
            raise ValueError(f"Unknown service target: {clean_target!r}. Allowed: {sorted(SERVICE_SPEC_BY_KEY)}")
        res = _start_single_service(clean_target, home=resolved_home, repo_root=repo_root, no_spawn=no_spawn)
        res["action"] = "start_service"
        return res
    if clean_action == "start_all":
        started_keys: list[str] = []
        if not no_spawn:
            _run_systemctl_user("start", "zoe-247-stack.service", "zoe-frontier-os.service")
        per_service: dict[str, Any] = {}
        for spec in SERVICE_SPECS:
            if not spec["core"]:
                continue
            res = _start_single_service(spec["key"], home=resolved_home, repo_root=repo_root, no_spawn=no_spawn)
            per_service[spec["key"]] = res
            if res.get("started"):
                started_keys.append(spec["key"])
        return {
            "ok": True,
            "action": "start_all",
            "dry_run": no_spawn,
            "started": started_keys,
            "details": per_service,
            "message": (
                "Dry-run: evaluated all core Zoe loopback services."
                if no_spawn
                else (
                    f"Started {len(started_keys)} service(s): {', '.join(started_keys)}."
                    if started_keys
                    else "All core Zoe local services are already online."
                )
            ),
        }
    if clean_action in ("wake_start", "wake_stop", "wake_toggle"):
        return _control_wake_word(clean_action, home=resolved_home, no_spawn=no_spawn)
    if clean_action == "launch_companion":
        if not clean_target or clean_target not in COMPANION_BY_KEY:
            raise ValueError(f"Unknown companion target: {clean_target!r}. Allowed: {sorted(COMPANION_BY_KEY)}")
        spec = COMPANION_BY_KEY[clean_target]
        cmd = _companion_command(clean_target, resolved_home)
        if no_spawn:
            return {
                "ok": True,
                "action": "launch_companion",
                "target": clean_target,
                "available": cmd is not None,
                "dry_run": True,
                "message": f"Dry-run: would launch {spec['label']}.",
            }
        if cmd is None:
            return {
                "ok": False,
                "action": "launch_companion",
                "target": clean_target,
                "available": False,
                "message": f"{spec['label']} is not installed locally.",
            }
        launched = _spawn_detached(cmd)
        return {
            "ok": launched,
            "action": "launch_companion",
            "target": clean_target,
            "launched": launched,
            "message": f"Launched {spec['label']}." if launched else f"Failed to launch {spec['label']}.",
        }
    raise ValueError(f"Unsupported stack action: {clean_action!r}")


def perform_stack_action(
    action: str,
    target: str | None = None,
    *,
    home: Path | None = None,
    repo_root: Path | None = None,
    dry_run: bool = False,
) -> dict[str, Any]:
    """Execute one strictly allowlisted local supervisor action and return refreshed stack status."""
    clean_action = str(action or "").strip().lower()
    if clean_action not in ALLOWED_ACTIONS:
        raise ValueError(f"Unsupported stack action: {action!r}. Allowed: {sorted(ALLOWED_ACTIONS)}")

    resolved_home = home or Path.home()
    no_spawn = bool(dry_run or os.environ.get("ZOE_STACK_NO_SPAWN", "").strip().lower() in ("1", "true", "yes"))
    clean_target = (str(target).strip().lower() if target is not None else "") or None

    if clean_action == "status":
        action_result: dict[str, Any] = {"ok": True, "action": "status", "message": "Stack status refreshed."}
    else:
        with _ACTION_LOCK:
            action_result = _dispatch_mutating_action(
                clean_action,
                clean_target,
                resolved_home=resolved_home,
                repo_root=repo_root,
                no_spawn=no_spawn,
            )

    snapshot = probe_all_services(timeout=0.35, home=resolved_home, repo_root=repo_root)
    return {
        "contract": CONTRACT,
        "action_result": action_result,
        "stack": snapshot,
        **CONSTITUTIONAL_FIELDS,
        "safety_invariants": dict(SAFETY_INVARIANTS),
    }


def ensure_core_stack_background(*, home: Path | None = None, repo_root: Path | None = None) -> dict[str, Any]:
    """Non-disruptively ensure core local Zoe services are running if installed on this machine."""
    if os.environ.get("ZOE_STACK_NO_SPAWN", "").strip().lower() in ("1", "true", "yes"):
        return {"skipped": True, "reason": "ZOE_STACK_NO_SPAWN"}
    resolved_home = home or Path.home()
    snap = probe_all_services(timeout=0.25, home=resolved_home, repo_root=repo_root)
    if snap["summary"]["all_core_ready"]:
        return {"skipped": True, "reason": "all_core_ready"}
    # Only auto-start if at least one core service is locally installed
    if not any(row["available_locally"] for row in snap["services"] if row["core"]):
        return {"skipped": True, "reason": "standalone_bundle"}
    return perform_stack_action("start_all", home=resolved_home, repo_root=repo_root, dry_run=False)
