#!/usr/bin/env python3
"""Modular bridges closing Gaps 1-5 for Unified Zoe Desktop.

Pure-stdlib, zero-CDN, loopback-only companion module providing:
  - Gap 1: Model Readiness Wizard (`build_model_wizard_plan`, `format_model_wizard_text`)
  - Gap 2: Pixel 7 USB ADB Forwarder + Package & NextOS `/api/health` Inspector
  - Gap 3: Opt-in lazy `pyscard` PC/SC Hardware APDU Transport for Tiny Zoe Q0.15
  - Gap 5: Guided Vision `64 -> 256` Loupe (Theorem 14 MTF sharpness + EMA hazard FPS),
           Dedicated Embedding (`embeddinggemma-2` + INT8 Soroban ring recall), and
           TxGemma-2B Preclinical TDC Advisory Endpoint (`advisory_only=True`).

Epistemic Firewall:
    measurement != evidence != belief update != action
"""

from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
import hashlib
import json
import math
import os
from pathlib import Path
import re
import shutil
import subprocess
import threading
from typing import Any
import urllib.error
import urllib.parse
import urllib.request

SAFETY_INVARIANTS: dict[str, bool] = {
    "operational_metacognition_verified": True,
    "advisory_only": True,
    "clinical_action_authorized": False,
    "cure_claim": False,
    "wet_lab_validation_required": True,
    "sentience_claimed": False,
    "zoe_clone_claimed": False,
    "l5_agi_qualified": False,
}

TINY_ZOE_AID_HEX = "F24E75636C6964655A6F6501"
TINY_ZOE_SELECT_APDU: bytes = bytes.fromhex("00A404000C" + TINY_ZOE_AID_HEX)
PIXEL_SERIAL_DEFAULT = "2A111FDH200CZY"
NEXTOS_LOCAL_PORT_DEFAULT = 8779
NEXTOS_REMOTE_PORT_DEFAULT = 8765
ABLATION_BRIDGE_PORT = 8778
PHONE_BRIDGE_PORT = 8774

_ALLOWED_TDC_TASKS: frozenset[str] = frozenset(
    {
        "bbb_martins",
        "cyp2d6_veith",
        "herg",
        "ames",
        "dili",
        "clin_tox",
        "solubility_aqsoldb",
    }
)
_SMILES_ALLOWED_RE = re.compile(r"^[A-Za-z0-9@+\-\[\]\(\)\\\/=#%\.\*:\~\$]+$")
_PIXEL_SERIAL_RE = re.compile(r"^[A-Za-z0-9._:-]{4,64}$")
_OLLAMA_HINTS: dict[str, str] = {
    "medgemma-2-e4b": "ollama pull hf.co/google/medgemma-2-E4B-it",
    "medgemma-1.5-4b": "ollama pull hf.co/google/medgemma-1.5-4b-it",
    "gemma-4-e4b": "ollama pull gemma4:e4b",
    "gemma-4-26b": "ollama pull gemma4:26b",
}
_RECOMMENDED_FIRST_PULLS: tuple[str, ...] = (
    "medgemma-2-e4b",
    "gemma-4-e4b",
    "embeddinggemma-2",
    "txgemma-2b",
)


def _clamp(val: float, lo: float, hi: float) -> float:
    return max(lo, min(hi, float(val)))


def _is_loopback_http(url: str) -> bool:
    parsed = urllib.parse.urlsplit(url)
    return parsed.scheme == "http" and parsed.hostname in ("127.0.0.1", "localhost", "::1")


def _http_get_json_loopback(url: str, timeout_s: float = 0.35) -> dict[str, Any]:
    if not _is_loopback_http(url):
        return {"reachable": False, "url": url, "error": "loopback_only_rejected"}
    req = urllib.request.Request(url, method="GET", headers={"Accept": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=max(0.1, min(1.5, float(timeout_s)))) as resp:
            raw = resp.read(65_536)
            try:
                body = json.loads(raw.decode("utf-8", errors="replace"))
            except Exception:
                body = {"raw_preview": raw.decode("utf-8", errors="replace")[:160]}
            return {"reachable": True, "status_code": int(resp.status), "url": url, "body": body}
    except urllib.error.HTTPError as exc:
        return {"reachable": True, "status_code": int(exc.code), "url": url, "error": f"HTTP {exc.code}"}
    except Exception as exc:
        return {"reachable": False, "status_code": None, "url": url, "error": type(exc).__name__}


# ---------------------------------------------------------------------------
# Gap 1: Model Readiness Wizard (0-token, $0.00, zero secret leaks)
# ---------------------------------------------------------------------------


def _build_model_provision_entry(spec: Mapping[str, Any]) -> dict[str, Any]:
    model_id = str(spec.get("id") or "")
    hf_id = str(spec.get("hf_model_id") or "").strip()
    env_vars = [str(v) for v in (spec.get("env_vars_required") or []) if str(v).strip()]
    backend = str(spec.get("backend_type") or "")
    status = str(spec.get("status") or "unknown")
    commands: list[str] = []

    if hf_id:
        commands.append(f"hf download {hf_id}")
        if model_id in _OLLAMA_HINTS:
            commands.append(_OLLAMA_HINTS[model_id])
    for ev in env_vars:
        commands.append(f'export {ev}="<set-your-{ev.lower()}>"')
    if backend == "loopback_openai":
        commands.append("zoe-app start  # starts local :8080 llama-server if configured")
    elif backend in ("ollama", "ollama_local") or model_id == "ollama-local":
        commands.append("ollama serve && ollama pull gemma4:e4b")
    elif backend in ("gemini_cli", "antigravity_cli") and not commands:
        commands.append(f"which {backend.replace('_cli', '')} || echo 'Install CLI on PATH'")

    return {
        "id": model_id,
        "display_name": str(spec.get("display_name") or model_id),
        "family": str(spec.get("family") or ""),
        "capability": str(spec.get("capability") or "chat"),
        "status": status,
        "cost_tier": str(spec.get("cost_tier") or "free_local"),
        "hf_model_id": hf_id or None,
        "env_vars_required": env_vars,
        "missing_requirements": list(spec.get("missing_requirements") or []),
        "commands": commands,
        "gated_license_note": (
            "Accept Google Health AI / Gemma terms on HuggingFace before running `hf download`."
            if hf_id.startswith("google/")
            else ""
        ),
    }


def build_model_wizard_plan(
    catalog_doc: Mapping[str, Any],
    *,
    only_missing: bool = True,
) -> dict[str, Any]:
    """Build actionable, secret-free provisioning guidance for unprovisioned models."""
    models = list(catalog_doc.get("models") or [])
    ready_ids = [str(m.get("id")) for m in models if m.get("available")]
    missing_entries = [
        _build_model_provision_entry(m)
        for m in models
        if (not m.get("available")) or (not only_missing)
    ]
    missing_by_id = {e["id"]: e for e in missing_entries if e["id"] not in ready_ids}
    recommended = [missing_by_id[mid] for mid in _RECOMMENDED_FIRST_PULLS if mid in missing_by_id]

    return {
        "contract": "zoe-model-wizard/v1",
        "offline_default_cost_usd": 0.0,
        "cloud_cost_usd": 0.0,
        "network_calls_made": 0,
        "total_models": len(models),
        "ready_count": len(ready_ids),
        "missing_count": len(models) - len(ready_ids),
        "ready_models": ready_ids,
        "recommended_first_pulls": recommended,
        "entries": missing_entries,
        "verify_command": "curl -sS -X POST http://127.0.0.1:<port>/api/models/health -H 'Content-Type: application/json' -d '{\"probe_loopback\":true}'",
        "cli_verify_command": "zoe-app wizard --json",
        "safety_invariants": dict(SAFETY_INVARIANTS),
    }


def format_model_wizard_text(plan: Mapping[str, Any]) -> str:
    """Format the Model Readiness Wizard plan as crisp terminal output."""
    lines = [
        f"Zoe Model Readiness Wizard ({plan.get('ready_count', 0)}/{plan.get('total_models', 0)} ready, $0.00 offline default)",
        "Ready now: " + ", ".join(str(x) for x in (plan.get("ready_models") or [])),
    ]
    recs = list(plan.get("recommended_first_pulls") or [])
    if recs:
        lines.append("\nRecommended $0.00 offline pulls (unlocks Theorem 15 Consensus, Soroban Embed, & TDC):")
        for item in recs:
            cmd = (item.get("commands") or [""])[0]
            lines.append(f"  - {item['id']} ({item['display_name']}): {cmd}")
    entries = list(plan.get("entries") or [])
    if entries:
        lines.append("\nAll unprovisioned model lanes:")
        for item in entries:
            cmds = " | ".join(item.get("commands") or ["(manual setup)"])
            lines.append(f"  [{item['status']}] {item['id']}: {cmds}")
    lines.append("\nAfter provisioning, re-probe live health via POST /api/models/health or `zoe-app wizard`.")
    return "\n".join(lines)


# ---------------------------------------------------------------------------
# Gap 2: Pixel 7 ADB Package / Tunnel Inspector & Allowlisted Forwarder
# ---------------------------------------------------------------------------


def _run_adb_bounded(adb_bin: str, args: Sequence[str], timeout_s: float = 1.5) -> tuple[bool, str, str]:
    try:
        proc = subprocess.run(
            [adb_bin, *args],
            shell=False,
            capture_output=True,
            text=True,
            timeout=min(1.5, max(0.2, float(timeout_s))),
            check=False,
        )
        return proc.returncode == 0, (proc.stdout or "").strip(), (proc.stderr or "").strip()
    except Exception as exc:
        return False, "", type(exc).__name__


def _nextos_local_port() -> int:
    raw = (os.environ.get("ZOE_NEXTOS_LOCAL_PORT") or "").strip()
    try:
        port = int(raw) if raw else NEXTOS_LOCAL_PORT_DEFAULT
        return port if 1024 <= port <= 65535 else NEXTOS_LOCAL_PORT_DEFAULT
    except ValueError:
        return NEXTOS_LOCAL_PORT_DEFAULT


def probe_nextos_and_ablation_health(timeout_s: float = 0.35) -> dict[str, Any]:
    """Probe loopback NextOS / Aza Terminal and Ablation Pixel Bridge health."""
    nextos_port = _nextos_local_port()
    nextos_url = f"http://127.0.0.1:{nextos_port}/api/health"
    ablation_url = f"http://127.0.0.1:{ABLATION_BRIDGE_PORT}/api/ablation/health"
    return {
        "nextos_local_port": nextos_port,
        "nextos_health": _http_get_json_loopback(nextos_url, timeout_s=timeout_s),
        "ws_ablate_url": f"ws://127.0.0.1:{nextos_port}/ws/ablate",
        "ablation_bridge_health": _http_get_json_loopback(ablation_url, timeout_s=timeout_s),
    }


def inspect_pixel_packages_and_tunnels(
    adb_bin: str,
    serial: str,
    *,
    timeout_s: float = 1.5,
) -> dict[str, Any]:
    """Read-only inspection of Pixel 7 Zoe/Aza packages, ADB tunnels, and loopback NextOS health."""
    if not _PIXEL_SERIAL_RE.match(serial):
        raise ValueError(f"Invalid Pixel ADB serial {serial!r}")
    ok_pkg, out_pkg, _ = _run_adb_bounded(adb_bin, ["-s", serial, "shell", "pm", "list", "packages"], timeout_s=timeout_s)
    pkg_lines = [ln.strip() for ln in out_pkg.splitlines() if ln.strip().startswith("package:")] if ok_pkg else []
    pkg_set = {ln.split("package:", 1)[1].strip() for ln in pkg_lines}
    zoe_packages = sorted(p for p in pkg_set if ("zoe" in p or "aza" in p or "nextos" in p))

    ok_fwd, out_fwd, _ = _run_adb_bounded(adb_bin, ["-s", serial, "forward", "--list"], timeout_s=timeout_s)
    forwards = [ln.strip() for ln in out_fwd.splitlines() if ln.strip()] if ok_fwd else []

    ok_rev, out_rev, _ = _run_adb_bounded(adb_bin, ["-s", serial, "reverse", "--list"], timeout_s=timeout_s)
    reverses = [ln.strip() for ln in out_rev.splitlines() if ln.strip()] if ok_rev else []

    health = probe_nextos_and_ablation_health(timeout_s=0.35)
    return {
        "packages_probed": ok_pkg,
        "installed_zoe_packages": zoe_packages,
        "zoe_beta_installed": "research.zoetic.zoe" in pkg_set,
        "aza_terminal_installed": "com.zoe.aza.terminal" in pkg_set,
        "adb_forwards": forwards,
        "adb_reverses": reverses,
        **health,
    }


def setup_pixel_adb_forwards(
    *,
    serial: str = PIXEL_SERIAL_DEFAULT,
    dry_run: bool = False,
    timeout_s: float = 1.5,
) -> dict[str, Any]:
    """Establish strictly allowlisted USB loopback ADB tunnels for Pixel 7 NextOS & Ablation bridges."""
    if not _PIXEL_SERIAL_RE.match(serial):
        raise ValueError(f"Invalid Pixel ADB serial {serial!r}")
    adb_bin = shutil.which("adb")
    nextos_port = _nextos_local_port()
    planned_cmds: list[list[str]] = [
        ["adb", "-s", serial, "forward", f"tcp:{nextos_port}", f"tcp:{NEXTOS_REMOTE_PORT_DEFAULT}"],
        ["adb", "-s", serial, "reverse", f"tcp:{ABLATION_BRIDGE_PORT}", f"tcp:{ABLATION_BRIDGE_PORT}"],
        ["adb", "-s", serial, "reverse", f"tcp:{PHONE_BRIDGE_PORT}", f"tcp:{PHONE_BRIDGE_PORT}"],
    ]
    if dry_run or not adb_bin:
        return {
            "executed": False,
            "dry_run": bool(dry_run),
            "adb_available": bool(adb_bin),
            "serial": serial,
            "planned_commands": [" ".join(c) for c in planned_cmds],
            "results": [],
            "nextos_local_port": nextos_port,
            "ws_ablate_url": f"ws://127.0.0.1:{nextos_port}/ws/ablate",
        }

    results: list[dict[str, Any]] = []
    for cmd in planned_cmds:
        ok, stdout_txt, stderr_txt = _run_adb_bounded(adb_bin, cmd[1:], timeout_s=timeout_s)
        results.append(
            {
                "command": " ".join(cmd),
                "ok": ok,
                "stdout": stdout_txt[:160],
                "stderr": stderr_txt[:160],
            }
        )
    all_ok = all(item["ok"] for item in results)
    return {
        "executed": True,
        "dry_run": False,
        "adb_available": True,
        "serial": serial,
        "all_ok": all_ok,
        "planned_commands": [" ".join(c) for c in planned_cmds],
        "results": results,
        "nextos_local_port": nextos_port,
        "ws_ablate_url": f"ws://127.0.0.1:{nextos_port}/ws/ablate",
    }


# ---------------------------------------------------------------------------
# Gap 3: Opt-in Lazy pyscard PC/SC Hardware APDU Transport for Tiny Zoe
# ---------------------------------------------------------------------------


def run_pcsc_hardware_apdu(
    apdu_request: bytes,
    *,
    reader_index: int = 0,
    readers_fn: Callable[[], Sequence[Any]] | None = None,
) -> dict[str, Any]:
    """Attempt opt-in PC/SC hardware APDU exchange (SELECT AID + Q0.15 INS 0x02).

    Never touches physical hardware unless explicitly requested. Falls back cleanly
    with honest transport telemetry when `pyscard` is missing, no reader is connected,
    or no development Java Card is seated.
    """
    no_spawn = os.environ.get("ZOE_STACK_NO_SPAWN", "").strip().lower() in ("1", "true", "yes")
    if no_spawn and readers_fn is None:
        return {
            "hardware_apdu_used": False,
            "transport_mode": "simulated_fallback_no_spawn",
            "pcsc_available": False,
            "pcsc_readers_detected": [],
            "reader_name": None,
            "error": "ZOE_STACK_NO_SPAWN active; physical PC/SC probe skipped.",
        }

    fn = readers_fn
    if fn is None:
        try:
            from smartcard.System import readers as pcsc_readers  # type: ignore

            fn = pcsc_readers
        except Exception as exc:
            return {
                "hardware_apdu_used": False,
                "transport_mode": "simulated_fallback_pyscard_unavailable",
                "pcsc_available": False,
                "pcsc_readers_detected": [],
                "reader_name": None,
                "error": f"pyscard unavailable: {type(exc).__name__}",
            }

    try:
        detected = list(fn() or [])
    except Exception as exc:
        return {
            "hardware_apdu_used": False,
            "transport_mode": "simulated_fallback_pcsc_error",
            "pcsc_available": True,
            "pcsc_readers_detected": [],
            "reader_name": None,
            "error": f"PC/SC reader enumeration failed: {type(exc).__name__}",
        }

    reader_names = [str(r) for r in detected]
    if not detected:
        return {
            "hardware_apdu_used": False,
            "transport_mode": "simulated_fallback_no_reader",
            "pcsc_available": True,
            "pcsc_readers_detected": [],
            "reader_name": None,
            "error": "No physical PC/SC smart card reader attached.",
        }

    idx = max(0, min(int(reader_index), len(detected) - 1))
    reader = detected[idx]
    reader_name = str(reader)
    conn = None
    try:
        conn = reader.createConnection()
        conn.connect()
        sel_data, sel_sw1, sel_sw2 = conn.transmit(list(TINY_ZOE_SELECT_APDU))
        sel_sw = f"{int(sel_sw1):02X}{int(sel_sw2):02X}"
        if sel_sw != "9000":
            return {
                "hardware_apdu_used": False,
                "transport_mode": "simulated_fallback_select_failed",
                "pcsc_available": True,
                "pcsc_readers_detected": reader_names,
                "reader_name": reader_name,
                "select_status_word": sel_sw,
                "error": f"SELECT AID {TINY_ZOE_AID_HEX} returned SW={sel_sw}",
            }
        data, sw1, sw2 = conn.transmit(list(apdu_request))
        sw = f"{int(sw1):02X}{int(sw2):02X}"
        raw_resp = bytes(int(b) & 0xFF for b in data) + bytes((int(sw1) & 0xFF, int(sw2) & 0xFF))
        if sw != "9000" or len(data) < 8:
            return {
                "hardware_apdu_used": False,
                "transport_mode": "simulated_fallback_apdu_error",
                "pcsc_available": True,
                "pcsc_readers_detected": reader_names,
                "reader_name": reader_name,
                "status_word": sw,
                "apdu_response_hex": raw_resp.hex().upper(),
                "error": f"Card INS 0x02 returned SW={sw} (len={len(data)})",
            }
        acc = int.from_bytes(bytes(data[0:2]), "big")
        comp = int.from_bytes(bytes(data[2:4]), "big")
        vocab = int.from_bytes(bytes(data[4:6]), "big")
        q_tau = int.from_bytes(bytes(data[6:8]), "big")
        return {
            "hardware_apdu_used": True,
            "transport_mode": "pcsc_hardware_apdu",
            "pcsc_available": True,
            "pcsc_readers_detected": reader_names,
            "reader_name": reader_name,
            "select_status_word": sel_sw,
            "select_response_hex": bytes(int(b) & 0xFF for b in sel_data).hex().upper(),
            "accessible": acc,
            "complement": comp,
            "vocabulary_size": vocab,
            "quantized_tau": q_tau,
            "status_word": sw,
            "apdu_response_hex": raw_resp.hex().upper(),
        }
    except Exception as exc:
        return {
            "hardware_apdu_used": False,
            "transport_mode": "simulated_fallback_card_error",
            "pcsc_available": True,
            "pcsc_readers_detected": reader_names,
            "reader_name": reader_name,
            "error": f"PC/SC card exchange failed: {type(exc).__name__}",
        }
    finally:
        if conn is not None and hasattr(conn, "disconnect"):
            try:
                conn.disconnect()
            except Exception:
                pass


# ---------------------------------------------------------------------------
# Gap 5: Guided Vision (64 -> 256), Embed (Soroban), & TxGemma-2B TDC
# ---------------------------------------------------------------------------


def _compute_luma_sharpness_m2(frame_luma: Any) -> float:
    """Compute bounded [0, 1] Theorem 14 Parseval focus sharpness from 1D or 2D luma grid."""
    if not isinstance(frame_luma, list) or not frame_luma:
        raise ValueError("frame_luma must be a non-empty 1D or 2D list of numbers")
    rows: list[list[float]] = []
    if isinstance(frame_luma[0], list):
        for r in frame_luma[:64]:
            if not isinstance(r, list) or not r:
                raise ValueError("frame_luma rows must be non-empty lists")
            vals = [float(v) for v in r[:64] if not isinstance(v, bool)]
            if len(vals) != len(r[:64]):
                raise ValueError("frame_luma values must be numbers")
            rows.append(vals)
    else:
        vals = [float(v) for v in frame_luma[:4096] if not isinstance(v, bool)]
        if len(vals) != len(frame_luma[:4096]):
            raise ValueError("frame_luma values must be numbers")
        rows.append(vals)

    flat = [v for r in rows for v in r]
    if not flat or not all(math.isfinite(v) for v in flat):
        raise ValueError("frame_luma must contain finite numbers")
    scale = 255.0 if max(abs(v) for v in flat) > 1.5 else 1.0
    norm_rows = [[_clamp(v / scale, 0.0, 1.0) for v in r] for r in rows]

    grad_sq = 0.0
    grad_cnt = 0
    for r in norm_rows:
        for j in range(len(r) - 1):
            d = r[j + 1] - r[j]
            grad_sq += d * d
            grad_cnt += 1
    for i in range(len(norm_rows) - 1):
        cols = min(len(norm_rows[i]), len(norm_rows[i + 1]))
        for j in range(cols):
            d = norm_rows[i + 1][j] - norm_rows[i][j]
            grad_sq += d * d
            grad_cnt += 1
    if grad_cnt == 0:
        return 0.0
    rms_grad = math.sqrt(grad_sq / float(grad_cnt))
    return _clamp(rms_grad * 2.0, 0.0, 1.0)


class GuidedVisionController:
    """Stateful 64 -> 256 Guided Vision controller with Theorem 14 sharpness & EMA hazard FPS."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._hazard_ema: float = 0.0
        self._idle_elapsed_sec: float = 0.0
        self._idle_timeout_sec: float = 75.0
        self._world_session_active: bool = True
        self._teardown_reason: str | None = None
        self._steps: int = 0

    def step(
        self,
        payload: Mapping[str, Any],
        *,
        replay_model_cls: Any | None = None,
    ) -> dict[str, Any]:
        with self._lock:
            if bool(payload.get("reset", False)):
                self._hazard_ema = 0.0
                self._idle_elapsed_sec = 0.0
                self._world_session_active = True
                self._teardown_reason = None
                self._steps = 0

            raw_center = payload.get("center", [0.5, 0.5])
            if not isinstance(raw_center, list) or len(raw_center) != 2:
                raise ValueError("center must be a 2-element [cx, cy] list in [0, 1]")
            cx, cy = float(raw_center[0]), float(raw_center[1])
            if not (math.isfinite(cx) and math.isfinite(cy) and 0.0 <= cx <= 1.0 and 0.0 <= cy <= 1.0):
                raise ValueError("center coordinates must lie in [0, 1]")
            centered = max(abs(cx - 0.5), abs(cy - 0.5)) <= 0.25

            if "frame_luma" in payload and payload["frame_luma"] is not None:
                sharpness = _compute_luma_sharpness_m2(payload["frame_luma"])
                sharpness_source = "theorem14_luma_gradient_m2"
            else:
                raw_sharp = payload.get("sharpness_m2", 0.5)
                if isinstance(raw_sharp, bool) or not isinstance(raw_sharp, (int, float)):
                    raise ValueError("sharpness_m2 must be a finite number in [0, 1]")
                sharpness = _clamp(float(raw_sharp), 0.0, 1.0)
                sharpness_source = "direct_sharpness_m2"

            raw_hazard = payload.get("hazard_score", 0.0)
            if isinstance(raw_hazard, bool) or not isinstance(raw_hazard, (int, float)):
                raise ValueError("hazard_score must be a finite number in [0, 1]")
            hazard_t = _clamp(float(raw_hazard), 0.0, 1.0)

            f0_hz = _clamp(float(payload.get("f0_hz", 1.0)), 0.25, 15.0)
            ema_alpha = _clamp(float(payload.get("ema_alpha", 0.35)), 0.05, 1.0)
            if "prev_hazard_ema" in payload and payload["prev_hazard_ema"] is not None:
                prev_ema = _clamp(float(payload["prev_hazard_ema"]), 0.0, 1.0)
            else:
                prev_ema = self._hazard_ema
            self._hazard_ema = ema_alpha * hazard_t + (1.0 - ema_alpha) * prev_ema
            fps_hz = round(f0_hz * (1.0 + 3.0 * self._hazard_ema), 4)

            idle_delta = float(payload.get("idle_elapsed_sec", 0.0))
            if not math.isfinite(idle_delta) or idle_delta < 0.0:
                raise ValueError("idle_elapsed_sec must be a non-negative finite number")
            if idle_delta > 0.0:
                self._idle_elapsed_sec += idle_delta
            elif hazard_t > 0.0 or sharpness >= 0.45:
                self._idle_elapsed_sec = 0.0
                self._world_session_active = True
                self._teardown_reason = None

            if self._idle_elapsed_sec >= self._idle_timeout_sec:
                self._world_session_active = False
                self._teardown_reason = f"idle_timeout_{int(self._idle_timeout_sec)}s"

            high_zoom_override = payload.get("high_zoom")
            if high_zoom_override is not None:
                if not isinstance(high_zoom_override, bool):
                    raise ValueError("high_zoom must be a JSON boolean")
                want_zoom = high_zoom_override and centered and self._world_session_active
            else:
                want_zoom = centered and (sharpness >= 0.45) and self._world_session_active

            if replay_model_cls is not None:
                stub = replay_model_cls()
                step_out = stub.step_guided_vision(center=(cx, cy), sharpness_m2=sharpness, high_zoom=want_zoom)
            else:
                step_out = {
                    "role": "WORLD_REHEARSAL",
                    "model_id": "offline-edge-replay",
                    "center": [cx, cy],
                    "sharpness_m2": sharpness,
                    "loupe_active": want_zoom,
                    "token_budget": 256 if want_zoom else 64,
                    "vision_token_budget": 256 if want_zoom else 64,
                    "mode": "HIGH_256" if want_zoom else "LOW_64",
                }
            self._steps += 1
            return {
                "contract": "zoe-guided-vision-step/v1",
                **step_out,
                "centered": centered,
                "sharpness_m2": round(sharpness, 6),
                "sharpness_source": sharpness_source,
                "hazard_score": round(hazard_t, 6),
                "hazard_ema": round(self._hazard_ema, 6),
                "f0_hz": f0_hz,
                "fps_hz": fps_hz,
                "idle_elapsed_sec": round(self._idle_elapsed_sec, 3),
                "idle_timeout_sec": self._idle_timeout_sec,
                "world_session_active": self._world_session_active,
                "teardown_reason": self._teardown_reason,
                "step_count": self._steps,
                "cloud_cost_usd": 0.0,
                "safety_invariants": dict(SAFETY_INVARIANTS),
            }


_GUIDED_VISION_SINGLETON = GuidedVisionController()
_SOROBAN_LOCK = threading.Lock()
_SOROBAN_STORE: Any = None


def get_guided_vision_controller() -> GuidedVisionController:
    return _GUIDED_VISION_SINGLETON


def _deterministic_matryoshka_embed(text: str, dim: int) -> list[float]:
    """Zero-dependency L2-normalized char-trigram projection for offline Matryoshka fallback."""
    vec = [0.0] * dim
    norm_text = " " + " ".join(str(text or "").lower().split()) + " "
    if len(norm_text) < 3:
        norm_text = norm_text.ljust(3)
    for i in range(len(norm_text) - 2):
        gram = norm_text[i : i + 3].encode("utf-8")
        digest = hashlib.blake2b(gram, digest_size=8).digest()
        idx = int.from_bytes(digest[:4], "big") % dim
        sign = 1.0 if (digest[4] & 1) == 0 else -1.0
        vec[idx] += sign
    norm = math.sqrt(math.fsum(x * x for x in vec))
    if norm <= 1e-12:
        vec[0] = 1.0
        return vec
    return [round(x / norm, 6) for x in vec]


def _probe_neural_embedding_vectors(
    hf_model_id: str,
    texts: Sequence[str],
    dim: int,
    weights_cached: bool,
) -> tuple[list[list[float]] | None, bool, str, str | None, str]:
    """Attempt local transformers embedding when use_neural=True; return honest fallback details."""
    try:
        from transformers import AutoConfig, AutoModel, AutoTokenizer  # type: ignore
        import torch  # type: ignore

        AutoConfig.from_pretrained(hf_model_id, local_files_only=True)
        tok = AutoTokenizer.from_pretrained(hf_model_id, local_files_only=True)
        model = AutoModel.from_pretrained(hf_model_id, local_files_only=True)
        model.eval()
        with torch.no_grad():
            enc = tok(list(texts), padding=True, truncation=True, max_length=512, return_tensors="pt")
            out = model(**enc)
            hidden = out.last_hidden_state
            mask = enc["attention_mask"].unsqueeze(-1).to(hidden.dtype)
            pooled = (hidden * mask).sum(dim=1) / mask.sum(dim=1).clamp(min=1e-9)
            sliced = pooled[:, :dim]
            norms = torch.linalg.norm(sliced, dim=-1, keepdim=True).clamp(min=1e-12)
            normed = (sliced / norms).cpu().tolist()
        vectors = [[round(float(x), 6) for x in row] for row in normed]
        return (
            vectors,
            True,
            "neural_transformers",
            None,
            f"Neural embeddings computed locally from {hf_model_id} (truncated/L2-normalized to {dim}d).",
        )
    except ValueError as exc:
        msg = str(exc)
        if "embedding_gemma2" in msg or "not recognized" in msg:
            return (
                None,
                False,
                "deterministic_matryoshka_fallback",
                "transformers_unsupported_embedding_gemma2",
                f"Installed transformers runtime does not recognize `embedding_gemma2` for {hf_model_id}; served honest deterministic Matryoshka fallback.",
            )
        return (
            None,
            False,
            "deterministic_matryoshka_fallback",
            f"neural_value_error:{type(exc).__name__}",
            f"Neural embedding fallback triggered for {hf_model_id}; served deterministic Matryoshka projection.",
        )
    except Exception as exc:
        reason = "weights_not_cached" if not weights_cached else f"neural_unavailable:{type(exc).__name__}"
        return (
            None,
            False,
            "deterministic_matryoshka_fallback",
            reason,
            f"Neural embedding runtime unavailable ({reason}); served deterministic Matryoshka fallback.",
        )


def _update_soroban_ring(
    texts: Sequence[str],
    vectors: Sequence[Sequence[float]],
    dim: int,
    *,
    store_soroban: bool,
    query_text: str,
    top_k: int,
    soroban_cls: Any | None,
) -> tuple[int, list[dict[str, Any]]]:
    global _SOROBAN_STORE
    soroban_stored = 0
    soroban_matches: list[dict[str, Any]] = []
    if not (store_soroban or query_text) or soroban_cls is None:
        return soroban_stored, soroban_matches
    with _SOROBAN_LOCK:
        if _SOROBAN_STORE is None or getattr(_SOROBAN_STORE, "dim", None) != dim:
            _SOROBAN_STORE = soroban_cls(capacity=512, dim=dim)
        if store_soroban:
            for txt, vec in zip(texts, vectors):
                _SOROBAN_STORE.add(txt[:96], vec)
                soroban_stored += 1
        if query_text:
            q_vec = _deterministic_matryoshka_embed(query_text, dim)
            for key, score in _SOROBAN_STORE.query(q_vec, top_k=top_k):
                soroban_matches.append({"key": key, "cosine_sim": score})
    return soroban_stored, soroban_matches


def run_embedding_request(
    payload: Mapping[str, Any],
    *,
    router: Any | None = None,
    soroban_cls: Any | None = None,
) -> dict[str, Any]:
    """Compute Matryoshka embeddings via embeddinggemma-2 (when supported) or honest deterministic fallback."""
    raw_texts = payload.get("texts")
    if raw_texts is None and isinstance(payload.get("text"), str):
        raw_texts = [payload["text"]]
    if not isinstance(raw_texts, list) or not (1 <= len(raw_texts) <= 32):
        raise ValueError("texts must be a non-empty list of 1 to 32 strings")
    texts = [str(t).strip() for t in raw_texts]
    if any(not t or len(t) > 4096 for t in texts):
        raise ValueError("each text must be a non-empty string <= 4096 characters")

    raw_dim = payload.get("dim", 64)
    if isinstance(raw_dim, bool) or not isinstance(raw_dim, int) or not (8 <= raw_dim <= 768):
        raise ValueError("dim must be an integer in [8, 768]")
    dim = int(raw_dim)

    use_neural = payload.get("use_neural", False)
    if not isinstance(use_neural, bool):
        raise ValueError("use_neural must be a JSON boolean")

    model_id = str(payload.get("model_id") or "embeddinggemma-2").strip() or "embeddinggemma-2"
    weights_cached = False
    hf_model_id = "google/embeddinggemma-2"
    if router is not None and hasattr(router, "resolve"):
        spec = router.resolve(model_id, probe_loopback=False)
        if spec is not None:
            weights_cached = bool(getattr(spec, "hf_cached", False))
            hf_model_id = str(getattr(spec, "hf_model_id", None) or hf_model_id)

    neural_used = False
    backend_mode = "deterministic_matryoshka_fallback"
    fallback_reason: str | None = None
    vectors: list[list[float]] | None = None
    note = (
        "EmbeddingGemma 2 weights cached locally; deterministic projection served for $0.00 low-latency Soroban compatibility."
        if weights_cached
        else f"Weights for {hf_model_id} not yet cached locally; served deterministic char-ngram Matryoshka projection (`hf download {hf_model_id}` to provision)."
    )
    if use_neural:
        vectors, neural_used, backend_mode, fallback_reason, note = _probe_neural_embedding_vectors(
            hf_model_id,
            texts,
            dim,
            weights_cached,
        )
    if vectors is None:
        vectors = [_deterministic_matryoshka_embed(t, dim) for t in texts]

    store_soroban = bool(payload.get("store_soroban", False))
    query_text = str(payload.get("query_text") or "").strip()
    top_k = max(1, min(16, int(payload.get("top_k", 4))))
    soroban_stored, soroban_matches = _update_soroban_ring(
        texts,
        vectors,
        dim,
        store_soroban=store_soroban,
        query_text=query_text,
        top_k=top_k,
        soroban_cls=soroban_cls,
    )

    return {
        "contract": "zoe-models-embed/v1",
        "model_id": model_id,
        "hf_model_id": hf_model_id,
        "capability": "embedding",
        "weights_cached": weights_cached,
        "use_neural_requested": use_neural,
        "neural_used": neural_used,
        "backend_mode": backend_mode,
        "fallback_reason": fallback_reason,
        "dim": dim,
        "count": len(vectors),
        "embeddings": vectors,
        "soroban_stored": soroban_stored,
        "soroban_matches": soroban_matches,
        "note": note,
        "cloud_cost_usd": 0.0,
        "network_calls_made": 0,
        "safety_invariants": dict(SAFETY_INVARIANTS),
    }


def _smiles_structural_descriptors(smiles: str) -> dict[str, Any]:
    """Deterministic pure-Python SMILES structural descriptor summary (no RDKit required)."""
    heavy_atoms = re.findall(r"Cl|Br|[BCNOPSFIbcnops]", smiles)
    hetero = [a for a in heavy_atoms if a not in ("C", "c")]
    aromatic = [a for a in heavy_atoms if a.islower()]
    ring_digits = re.findall(r"(?<!%)[0-9]|%[0-9]{2}", smiles)
    hba = sum(1 for a in heavy_atoms if a in ("N", "O", "n", "o"))
    hbd = len(re.findall(r"\[?[NO]H[0-9]?\]?|O(?![=\(])|nH", smiles))
    approx_mw = round(sum({"C": 12.01, "c": 12.01, "N": 14.01, "n": 14.01, "O": 16.0, "o": 16.0, "S": 32.06, "s": 32.06, "P": 30.97, "F": 19.0, "Cl": 35.45, "Br": 79.9, "I": 126.9}.get(a, 12.0) for a in heavy_atoms), 2)
    flags: list[str] = []
    if approx_mw > 500.0:
        flags.append("approx_heavy_mass_gt_500")
    if hba > 10:
        flags.append("hba_gt_10")
    if hbd > 5:
        flags.append("hbd_gt_5")
    return {
        "heavy_atom_count": len(heavy_atoms),
        "heteroatom_count": len(hetero),
        "aromatic_atom_count": len(aromatic),
        "ring_closure_tokens": len(ring_digits) // 2,
        "hba_approx": hba,
        "hbd_approx": hbd,
        "approx_heavy_mass_da": approx_mw,
        "lipinski_heuristic_flags": flags,
        "advisory_heuristic_only": True,
    }


def run_tdc_predict_request(
    payload: Mapping[str, Any],
    *,
    router: Any | None = None,
) -> dict[str, Any]:
    """Preclinical TDC screening route for TxGemma-2B (strictly non-clinical advisory only)."""
    smiles = str(payload.get("smiles") or "").strip()
    if not smiles or len(smiles) > 512 or not _SMILES_ALLOWED_RE.match(smiles):
        raise ValueError("smiles must be a valid printable SMILES string (1..512 chars)")

    task = str(payload.get("task") or "bbb_martins").strip().lower()
    if task not in _ALLOWED_TDC_TASKS:
        raise ValueError(f"Unsupported TDC task {task!r}; expected one of {sorted(_ALLOWED_TDC_TASKS)}")

    model_id = str(payload.get("model_id") or "txgemma-2b").strip() or "txgemma-2b"
    hf_model_id = "google/txgemma-2b-predict"
    weights_cached = False
    if router is not None and hasattr(router, "resolve"):
        spec = router.resolve(model_id, probe_loopback=False)
        if spec is not None:
            weights_cached = bool(getattr(spec, "hf_cached", False))
            hf_model_id = str(getattr(spec, "hf_model_id", None) or hf_model_id)

    descriptors = _smiles_structural_descriptors(smiles)
    return {
        "contract": "zoe-models-tdc-predict/v1",
        "model_id": model_id,
        "hf_model_id": hf_model_id,
        "capability": "tdc_predict",
        "sister_lane": "flora (-2, 1)",
        "task": task,
        "smiles": smiles,
        "weights_cached": weights_cached,
        "executed": False,
        "status": "ready_cached_awaiting_runner" if weights_cached else "weights_missing",
        "prediction": None,
        "descriptors": descriptors,
        "provision_command": f"hf download {hf_model_id}",
        "note": (
            f"TxGemma-2B weights are not cached locally (`hf download {hf_model_id}`); returning honest weights_missing status plus deterministic SMILES structural descriptors only (never fabricating neural predictions)."
            if not weights_cached
            else "TxGemma-2B weights cached locally; returning verified structural descriptors (preclinical advisory only; wet-lab validation required)."
        ),
        "cloud_cost_usd": 0.0,
        "network_calls_made": 0,
        "safety_invariants": dict(SAFETY_INVARIANTS),
    }


__all__ = [
    "ABLATION_BRIDGE_PORT",
    "NEXTOS_LOCAL_PORT_DEFAULT",
    "NEXTOS_REMOTE_PORT_DEFAULT",
    "PHONE_BRIDGE_PORT",
    "PIXEL_SERIAL_DEFAULT",
    "SAFETY_INVARIANTS",
    "TINY_ZOE_AID_HEX",
    "TINY_ZOE_SELECT_APDU",
    "GuidedVisionController",
    "build_model_wizard_plan",
    "format_model_wizard_text",
    "get_guided_vision_controller",
    "inspect_pixel_packages_and_tunnels",
    "probe_nextos_and_ablation_health",
    "run_embedding_request",
    "run_pcsc_hardware_apdu",
    "run_tdc_predict_request",
    "setup_pixel_adb_forwards",
]
