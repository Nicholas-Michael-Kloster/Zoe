"""Non-blocking loopback service, systemd unit, and ADB device prober.

Strictly loopback-only for HTTP probes (``127.0.0.1`` / ``localhost`` / ``::1``)
with bounded timeouts and concurrent execution so offline or unavailable
services degrade gracefully without hanging or raising uncaught exceptions.
"""

from __future__ import annotations

import http.client
import json
import os
import shutil
import signal
import subprocess
import sys
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from typing import Any

sys.dont_write_bytecode = True

_ORIG_SUBPROCESS_RUN = subprocess.run

MONITORED_PORTS: list[int] = [8080, 8765, 8766, 8767, 8768, 8774, 8780]
MONITORED_SYSTEMD_UNITS: list[str] = [
    "zoe-247-stack.service",
    "zoe-wake-word.service",
]

ALLOWED_LOOPBACK_HOSTS: frozenset[str] = frozenset({"127.0.0.1", "localhost", "::1"})

PORT_SPECS: dict[int, dict[str, Any]] = {
    8080: {
        "name": "Local Qwen LLM",
        "endpoints": ("/health", "/v1/models"),
        "workstream": "ws2-voice-247",
    },
    8765: {
        "name": "Zoe-ELIZA x GEM",
        "endpoints": ("/api/status",),
        "workstream": "ws1-monorepo",
    },
    8766: {
        "name": "Zoe-Voice Studio",
        "endpoints": ("/api/status",),
        "workstream": "ws2-voice-247",
    },
    8767: {
        "name": "Talk-with-Zoe Mic Bridge",
        "endpoints": ("/api/status",),
        "workstream": "ws2-voice-247",
    },
    8768: {
        "name": "Zoe & Clara Dual-Peer",
        "endpoints": ("/api/status",),
        "workstream": "ws1-monorepo",
    },
    8769: {
        "name": "Zoe Acoustic & Aux Telemetry Bridge",
        "endpoints": ("/api/status", "/api/health"),
        "workstream": "ws2-voice-247",
    },
    8774: {
        "name": "Zoe-GEM Desktop (Rome) & Phone",
        "endpoints": ("/api/health",),
        "workstream": "ws4-rome-phone-artline",
    },
    8780: {
        "name": "Zoe Frontier OS",
        "endpoints": ("/api/health",),
        "workstream": "ws3-frontier-pages",
    },
}

_SUMMARY_KEYS = (
    "contract",
    "status",
    "ok",
    "os",
    "version",
    "model",
    "policy",
    "voice",
    "default_gear",
    "default_stem",
    "whisper_model",
    "loopback_only",
    "external_actions",
    "cloud_tokens_used",
    "indexed_sources",
    "indexed_chunks",
    "rule_count",
)


def _extract_safe_summary(payload: Any) -> dict[str, Any]:
    """Extract a bounded, structured subset of fields from a JSON probe body."""
    if not isinstance(payload, dict):
        return {}
    summary: dict[str, Any] = {}
    for key in _SUMMARY_KEYS:
        if key in payload:
            summary[key] = payload[key]
    if "data" in payload and isinstance(payload["data"], list):
        summary["model_count"] = len(payload["data"])
        if payload["data"] and isinstance(payload["data"][0], dict):
            model_id = payload["data"][0].get("id")
            if model_id is not None and "model" not in summary:
                summary["model"] = model_id
    if "frontier_probe" in payload and isinstance(payload["frontier_probe"], dict):
        fp = payload["frontier_probe"]
        if "cloud_tokens_used" in fp:
            summary["cloud_tokens_used"] = fp["cloud_tokens_used"]
    return summary


def probe_port(
    port: int,
    timeout: float = 1.0,
    host: str = "127.0.0.1",
    endpoint: str | None = None,
) -> dict[str, Any]:
    """Probe a single loopback TCP/HTTP port using its configured endpoint spec."""
    if host not in ALLOWED_LOOPBACK_HOSTS:
        raise ValueError(f"Non-loopback host is forbidden: {host!r}")
    port_num = int(port)
    if not (1 <= port_num <= 65535):
        raise ValueError(f"Port out of range: {port!r}")

    clamped_timeout = min(max(float(timeout), 0.05), 1.0)
    spec = PORT_SPECS.get(
        port_num,
        {
            "name": f"Local Port {port_num}",
            "endpoints": ("/api/health", "/health", "/api/status"),
            "workstream": "unknown",
        },
    )
    endpoints: tuple[str, ...] = (endpoint,) if endpoint else tuple(spec["endpoints"])
    url_host = f"[{host}]" if ":" in host else host
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))

    start = time.monotonic()
    last_http_status: int | None = None
    last_error: str | None = None
    last_endpoint = endpoints[0]

    for path in endpoints:
        last_endpoint = path
        req = urllib.request.Request(
            f"http://{url_host}:{port_num}{path}",
            headers={"Accept": "application/json", "User-Agent": "zoe-singularity-prober/1.0"},
            method="GET",
        )
        try:
            with opener.open(req, timeout=clamped_timeout) as resp:
                http_status = int(getattr(resp, "status", 200))
                raw_bytes = resp.read(65536)
                latency_ms = round((time.monotonic() - start) * 1000.0, 2)
                summary: dict[str, Any] = {}
                error: str | None = None
                try:
                    decoded = json.loads(raw_bytes.decode("utf-8", errors="replace"))
                    summary = _extract_safe_summary(decoded)
                except (ValueError, json.JSONDecodeError) as exc:
                    error = f"invalid json: {exc}"
                return {
                    "port": port_num,
                    "host": host,
                    "name": spec["name"],
                    "workstream": spec["workstream"],
                    "endpoint": path,
                    "url": f"http://{url_host}:{port_num}/",
                    "status": "online" if 200 <= http_status < 300 else "degraded",
                    "http_status": http_status,
                    "latency_ms": latency_ms,
                    "summary": summary,
                    "error": error,
                }
        except urllib.error.HTTPError as exc:
            last_http_status = int(exc.code)
            last_error = f"HTTP {exc.code}: {exc.reason}"
            continue
        except (urllib.error.URLError, http.client.HTTPException, TimeoutError, OSError) as exc:
            latency_ms = round((time.monotonic() - start) * 1000.0, 2)
            return {
                "port": port_num,
                "host": host,
                "name": spec["name"],
                "workstream": spec["workstream"],
                "endpoint": path,
                "url": f"http://{url_host}:{port_num}/",
                "status": "degraded" if isinstance(exc, http.client.HTTPException) else "offline",
                "http_status": None,
                "latency_ms": latency_ms,
                "summary": {},
                "error": str(getattr(exc, "reason", exc)),
            }

    latency_ms = round((time.monotonic() - start) * 1000.0, 2)
    return {
        "port": port_num,
        "host": host,
        "name": spec["name"],
        "workstream": spec["workstream"],
        "endpoint": last_endpoint,
        "url": f"http://{url_host}:{port_num}/",
        "status": "degraded" if last_http_status is not None else "offline",
        "http_status": last_http_status,
        "latency_ms": latency_ms,
        "summary": {},
        "error": last_error,
    }


def probe_all_ports(
    ports: list[int] | None = None,
    timeout: float = 1.0,
) -> list[dict[str, Any]]:
    """Concurrently probe all requested loopback ports, preserving order."""
    target_ports = list(MONITORED_PORTS if ports is None else ports)
    if not target_ports:
        return []

    max_workers = min(8, len(target_ports))
    with ThreadPoolExecutor(max_workers=max_workers) as pool:
        results = list(pool.map(lambda p: probe_port(p, timeout=timeout), target_ports))
    return results


def _run_bounded_subprocess(cmd: list[str], timeout: float) -> subprocess.CompletedProcess[str]:
    """Run a read-only external command in its own session, killing process group on timeout."""
    if subprocess.run is not _ORIG_SUBPROCESS_RUN:
        return subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=timeout,
            check=False,
        )
    proc = subprocess.Popen(
        cmd,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        start_new_session=True,
    )
    try:
        out, err = proc.communicate(timeout=timeout)
        return subprocess.CompletedProcess(args=cmd, returncode=proc.returncode, stdout=out, stderr=err)
    except subprocess.TimeoutExpired:
        try:
            os.killpg(proc.pid, signal.SIGKILL)
        except OSError:
            proc.kill()
        proc.communicate()
        raise


def probe_systemd_unit(unit: str, timeout: float = 1.5) -> dict[str, Any]:
    """Probe a single ``systemctl --user`` unit cleanly without raising."""
    clamped_timeout = min(max(float(timeout), 0.1), 1.5)
    cmd = [
        "systemctl",
        "--user",
        "show",
        unit,
        "--no-pager",
        "-p",
        "Id,LoadState,ActiveState,SubState,UnitFileState,MainPID,Description",
    ]
    try:
        proc = _run_bounded_subprocess(cmd, clamped_timeout)
    except (FileNotFoundError, subprocess.TimeoutExpired, OSError) as exc:
        return {
            "unit": unit,
            "status": "unavailable",
            "active_state": "unavailable",
            "sub_state": "unavailable",
            "load_state": "unavailable",
            "unit_file_state": "unavailable",
            "main_pid": None,
            "description": "",
            "error": str(exc),
        }

    if proc.returncode != 0 and not proc.stdout.strip():
        return {
            "unit": unit,
            "status": "unavailable",
            "active_state": "unavailable",
            "sub_state": "unavailable",
            "load_state": "unavailable",
            "unit_file_state": "unavailable",
            "main_pid": None,
            "description": "",
            "error": proc.stderr.strip() or f"systemctl exited with code {proc.returncode}",
        }

    fields: dict[str, str] = {}
    for line in proc.stdout.splitlines():
        if "=" in line:
            key, val = line.split("=", 1)
            fields[key.strip()] = val.strip()

    active_state = fields.get("ActiveState", "unknown")
    sub_state = fields.get("SubState", "unknown")
    load_state = fields.get("LoadState", "unknown")
    unit_file_state = fields.get("UnitFileState", "unknown")
    raw_pid = fields.get("MainPID", "0")
    try:
        pid_int = int(raw_pid)
        main_pid: int | None = pid_int if pid_int > 0 else None
    except ValueError:
        main_pid = None

    if active_state == "active":
        status = "online"
    elif load_state == "not-found":
        status = "unavailable"
    elif active_state in {"inactive", "failed", "deactivating", "activating", "reloading"}:
        status = "offline"
    else:
        status = "unavailable"

    return {
        "unit": unit,
        "status": status,
        "active_state": active_state,
        "sub_state": sub_state,
        "load_state": load_state,
        "unit_file_state": unit_file_state,
        "main_pid": main_pid,
        "description": fields.get("Description", ""),
        "error": None if proc.returncode == 0 else (proc.stderr.strip() or None),
    }


def probe_systemd_units(
    units: list[str] | None = None,
    timeout: float = 1.5,
) -> list[dict[str, Any]]:
    """Concurrently probe all monitored ``systemctl --user`` units."""
    target_units = list(MONITORED_SYSTEMD_UNITS if units is None else units)
    if not target_units:
        return []

    max_workers = min(4, len(target_units))
    with ThreadPoolExecutor(max_workers=max_workers) as pool:
        results = list(
            pool.map(lambda u: probe_systemd_unit(u, timeout=timeout), target_units)
        )
    return results


def probe_adb_devices(timeout: float = 1.0) -> dict[str, Any]:
    """Run a read-only ``adb devices -l`` check with bounded timeout."""
    clamped_timeout = min(max(float(timeout), 0.1), 1.5)
    adb_bin = shutil.which("adb")
    if not adb_bin:
        return {
            "status": "unavailable",
            "available": False,
            "devices": [],
            "count": 0,
            "error": "adb binary not found",
        }

    try:
        proc = _run_bounded_subprocess([adb_bin, "devices", "-l"], clamped_timeout)
    except (FileNotFoundError, subprocess.TimeoutExpired, OSError) as exc:
        return {
            "status": "unavailable",
            "available": False,
            "devices": [],
            "count": 0,
            "error": str(exc),
        }

    if proc.returncode != 0:
        return {
            "status": "unavailable",
            "available": False,
            "devices": [],
            "count": 0,
            "error": proc.stderr.strip() or f"adb exited with code {proc.returncode}",
        }

    devices: list[dict[str, str]] = []
    in_list = False
    for raw_line in proc.stdout.splitlines():
        line = raw_line.strip()
        if not line:
            continue
        if line.startswith("List of devices attached"):
            in_list = True
            continue
        if not in_list:
            continue
        parts = line.split()
        if len(parts) < 2:
            continue
        entry: dict[str, str] = {
            "serial": parts[0],
            "state": parts[1],
        }
        for token in parts[2:]:
            if ":" in token:
                k, v = token.split(":", 1)
                entry[k] = v
        devices.append(entry)

    return {
        "status": "online" if devices else "offline",
        "available": True,
        "devices": devices,
        "count": len(devices),
        "error": None,
    }


__all__ = [
    "ALLOWED_LOOPBACK_HOSTS",
    "MONITORED_PORTS",
    "MONITORED_SYSTEMD_UNITS",
    "PORT_SPECS",
    "probe_adb_devices",
    "probe_all_ports",
    "probe_port",
    "probe_systemd_unit",
    "probe_systemd_units",
]
