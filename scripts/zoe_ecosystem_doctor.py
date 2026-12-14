#!/usr/bin/env python3
"""Zero-Token Zoe Ecosystem Doctor CLI (pure Python stdlib, < 1s, read-only).

Audits the full Nuclide Research local Zoe ecosystem in one fast read-only pass:
  1. Loopback services & port-collision detection (:8080, :8765, :8766, :8767, :8774,
     :8778, :8781, :18765, :18767), flagging when :8767 is occupied by zoe-voice so
     Zoe Trinity should use --port 18767.
  2. Native C99 libzoe_edge.so availability & pure-Python ELF architecture inspection
     (x86_64 host + aarch64 Pixel pack).
  3. Connected Pixel 7 ADB status (read-only `adb devices`, installed package versions
     for research.zoetic.zoe, com.zoe.aza.terminal, research.zoetic.safeconvert vs
     desktop mirrors, and staged /sdcard/Download/zoe-unified-metacog-pack.tar.gz).
  4. SafeConvert AndroidManifest.xml zero-INTERNET permission verification.
  5. Sealed SHA-256 checksum manifests (SHA256SUMS.orbit, SHA256SUMS.tomography7,
     aza_core/metacog_bundle_manifest.sha256).
  6. Constitutional invariants & Epistemic Firewall banner.

Organization: Nuclide Research
Epistemic Firewall: measurement != evidence != belief update != action
"""

from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
from pathlib import Path
import platform
import re
import shutil
import socket
import struct
import subprocess
import sys
import tarfile
import time
from typing import Any, Sequence
import urllib.error
import urllib.request
import xml.etree.ElementTree as ET

CONTRACT = "zoe-ecosystem-doctor/v1"
ORGANIZATION = "Nuclide Research"
EPISTEMIC_FIREWALL = "measurement != evidence != belief update != action"

CONSTITUTIONAL_INVARIANTS: dict[str, Any] = {
    "operational_metacognition_verified": True,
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

DEFAULT_REPO_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_AZA_ROOT = Path("/home/cowboy/zoe-aza/aza-terminal")
DEFAULT_SAFECONVERT_ROOT = (
    Path("/home/cowboy/research/SafeConvert")
    if Path("/home/cowboy/research/SafeConvert").exists()
    else Path("/media/cowboy/research/safeconvert")
)
PIXEL_PACK_REMOTE_PATH = "/sdcard/Download/zoe-unified-metacog-pack.tar.gz"

LOOPBACK_SPECS: tuple[dict[str, Any], ...] = (
    {
        "port": 8080,
        "key": "qwen_llm_xray",
        "label": "Local Qwen2.5 LLM & Live X-Ray",
        "probe_paths": ("/v1/models",),
        "accept_auth_401": False,
    },
    {
        "port": 8765,
        "key": "zoe_eliza",
        "label": "Zoe-ELIZA x GEM Atelier",
        "probe_paths": ("/api/status",),
        "accept_auth_401": False,
    },
    {
        "port": 8766,
        "key": "zoe_voice_kokoro",
        "label": "Zoe-Voice Studio (Kokoro)",
        "probe_paths": ("/api/status",),
        "accept_auth_401": False,
    },
    {
        "port": 8767,
        "key": "whisper_or_trinity_default",
        "label": "Talk with Zoe (zoe-voice) / Trinity Default",
        "probe_paths": ("/api/health", "/api/status"),
        "accept_auth_401": False,
    },
    {
        "port": 8774,
        "key": "zoe_gem_rome",
        "label": "Zoe GEM / Atari TOS / Rome OS",
        "probe_paths": ("/api/health",),
        "accept_auth_401": False,
    },
    {
        "port": 8778,
        "key": "zoe_companion_8778",
        "label": "Zoe Companion / Desktop Bridge",
        "probe_paths": ("/api/health", "/"),
        "accept_auth_401": False,
    },
    {
        "port": 8781,
        "key": "browser_pilot",
        "label": "Native Browser Pilot Relay",
        "probe_paths": ("/",),
        "accept_auth_401": True,
    },
    {
        "port": 18765,
        "key": "aza_terminal",
        "label": "Zoe AZA Terminal Bridge",
        "probe_paths": ("/api/health",),
        "accept_auth_401": False,
    },
    {
        "port": 18767,
        "key": "zoe_trinity_alt",
        "label": "Zoe Trinity Companion (Non-Colliding Port)",
        "probe_paths": ("/api/health",),
        "accept_auth_401": False,
    },
)

_ELF_MACHINE_MAP: dict[int, str] = {
    3: "x86",
    40: "arm",
    62: "x86_64",
    183: "aarch64",
    243: "riscv",
}


# ---------------------------------------------------------------------------
# 1. Pure-Python ELF Architecture Parser & SHA-256 Helper
# ---------------------------------------------------------------------------


def parse_elf_bytes(header: bytes) -> dict[str, Any]:
    """Decode ELF class, endianness, type, and machine architecture from header bytes."""
    if len(header) < 20 or header[:4] != b"\x7fELF":
        return {"valid_elf": False, "arch": None, "bits": None, "endian": None, "elf_type": None}
    ei_class = header[4]
    ei_data = header[5]
    bits = 32 if ei_class == 1 else (64 if ei_class == 2 else None)
    endian_prefix = "<" if ei_data == 1 else (">" if ei_data == 2 else None)
    if endian_prefix is None:
        return {"valid_elf": False, "arch": None, "bits": bits, "endian": None, "elf_type": None}
    e_type, e_machine = struct.unpack(endian_prefix + "HH", header[16:20])
    arch = _ELF_MACHINE_MAP.get(e_machine, f"unknown({e_machine})")
    elf_type = {1: "ET_REL", 2: "ET_EXEC", 3: "ET_DYN", 4: "ET_CORE"}.get(e_type, f"type({e_type})")
    return {
        "valid_elf": True,
        "arch": arch,
        "bits": bits,
        "endian": "little" if ei_data == 1 else "big",
        "elf_type": elf_type,
        "e_machine": e_machine,
    }


def inspect_elf_file(path: Path) -> dict[str, Any]:
    """Inspect a shared library file on disk for existence, size, SHA-256, and ELF arch."""
    if not path.is_file():
        return {"path": str(path), "exists": False, "valid_elf": False, "arch": None}
    raw = path.read_bytes()
    info = parse_elf_bytes(raw[:24])
    return {
        "path": str(path),
        "exists": True,
        "bytes": len(raw),
        "sha256": hashlib.sha256(raw).hexdigest(),
        **info,
    }


def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


# ---------------------------------------------------------------------------
# 2. Loopback Services & Port-Collision Detection
# ---------------------------------------------------------------------------


def _read_listening_process_map() -> dict[int, dict[str, Any]]:
    """Best-effort read-only mapping of loopback TCP listening ports -> {pid, proc, cmdline}."""
    if platform.system() != "Linux" or not shutil.which("ss"):
        return {}
    try:
        proc = subprocess.run(
            ["ss", "-tlnp"],
            capture_output=True,
            text=True,
            timeout=0.8,
            check=False,
        )
        if proc.returncode != 0:
            return {}
    except Exception:
        return {}

    port_map: dict[int, dict[str, Any]] = {}
    for line in proc.stdout.splitlines():
        if "LISTEN" not in line:
            continue
        m_port = re.search(r"(?:127\.0\.0\.1|\[::1\]|\*):(\d+)\s", line)
        if not m_port:
            continue
        port = int(m_port.group(1))
        m_proc = re.search(r'users:\(\("([^"]+)",pid=(\d+)', line)
        if not m_proc:
            continue
        proc_name = m_proc.group(1)
        pid = int(m_proc.group(2))
        cmdline = ""
        cmd_path = Path(f"/proc/{pid}/cmdline")
        try:
            if cmd_path.is_file():
                cmdline = cmd_path.read_bytes().replace(b"\x00", b" ").decode("utf-8", errors="replace").strip()
        except OSError:
            cmdline = ""
        port_map[port] = {"pid": pid, "process": proc_name, "cmdline": cmdline[:220]}
    return port_map


def _probe_loopback_http(port: int, path: str, timeout: float, accept_auth_401: bool = False) -> dict[str, Any]:
    url = f"http://127.0.0.1:{port}{path}"
    t0 = time.monotonic()
    try:
        with urllib.request.urlopen(url, timeout=timeout) as resp:
            status = int(getattr(resp, "status", 200))
            body_bytes = resp.read(2048)
            snippet = body_bytes.decode("utf-8", errors="replace")
            return {
                "url": url,
                "reachable": True,
                "status_code": status,
                "latency_ms": round((time.monotonic() - t0) * 1000.0, 2),
                "body_snippet": snippet[:240],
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
                "body_snippet": "",
                "error": None,
            }
        return {
            "url": url,
            "reachable": False,
            "status_code": code or None,
            "latency_ms": round((time.monotonic() - t0) * 1000.0, 2),
            "body_snippet": "",
            "error": f"HTTP {code}",
        }
    except Exception as exc:
        return {
            "url": url,
            "reachable": False,
            "status_code": None,
            "latency_ms": round((time.monotonic() - t0) * 1000.0, 2),
            "body_snippet": "",
            "error": str(exc)[:100],
        }


def _tcp_port_open(port: int, timeout: float) -> bool:
    try:
        with socket.create_connection(("127.0.0.1", port), timeout=timeout):
            return True
    except OSError:
        return False


def audit_loopback_services(
    *,
    timeout: float = 0.25,
    process_map: dict[int, dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """Probe the 9 ecosystem loopback ports in parallel and flag :8767 zoe-voice collisions."""
    probe_timeout = max(0.05, min(3.0, float(timeout)))
    pmap = _read_listening_process_map() if process_map is None else process_map

    def _probe_one(spec: dict[str, Any]) -> dict[str, Any]:
        port = int(spec["port"])
        tcp_open = _tcp_port_open(port, probe_timeout)
        best_probe: dict[str, Any] = {
            "url": f"http://127.0.0.1:{port}{spec['probe_paths'][0]}",
            "reachable": False,
            "status_code": None,
            "latency_ms": 0.0,
            "body_snippet": "",
            "error": "connection refused" if not tcp_open else None,
        }
        if tcp_open:
            for p_path in spec["probe_paths"]:
                res = _probe_loopback_http(
                    port,
                    str(p_path),
                    probe_timeout,
                    accept_auth_401=bool(spec.get("accept_auth_401", False)),
                )
                best_probe = res
                if res["reachable"]:
                    break
        proc_info = pmap.get(port)
        detected_service: str | None = None
        snippet = str(best_probe.get("body_snippet") or "")
        cmdline = str((proc_info or {}).get("cmdline") or "").lower()
        if "zoe trinity" in snippet.lower() or "zoe_trinity" in cmdline:
            detected_service = "zoe_trinity"
        elif "zoe_local_llm_server" in cmdline or (port == 8080 and '"object": "list"' in snippet.lower()):
            detected_service = "qwen_llm_xray"
        elif "zoe-voice" in cmdline or "zoe_talk_bridge" in cmdline or "whisper" in snippet.lower():
            detected_service = "zoe-voice"
        elif "zoe-aza" in cmdline or "aza-terminal" in cmdline:
            detected_service = "aza_terminal"
        elif tcp_open and proc_info:
            detected_service = str(proc_info.get("process") or "listening")

        return {
            "port": port,
            "key": spec["key"],
            "label": spec["label"],
            "listening": tcp_open,
            "http_reachable": bool(best_probe["reachable"]),
            "status_code": best_probe["status_code"],
            "latency_ms": best_probe["latency_ms"],
            "probe_url": best_probe["url"],
            "detected_service": detected_service,
            "process": proc_info,
            "error": best_probe["error"] if not best_probe["reachable"] else None,
        }

    with ThreadPoolExecutor(max_workers=len(LOOPBACK_SPECS)) as pool:
        rows = list(pool.map(_probe_one, LOOPBACK_SPECS))

    by_port = {r["port"]: r for r in rows}
    collisions: list[dict[str, Any]] = []
    row_8767 = by_port.get(8767)
    if row_8767 and row_8767["listening"] and row_8767["detected_service"] != "zoe_trinity":
        holder = row_8767["detected_service"] or "unknown_listener"
        if row_8767.get("process") and row_8767["process"].get("cmdline"):
            cmd_low = row_8767["process"]["cmdline"].lower()
            if "zoe-voice" in cmd_low or "zoe_talk_bridge" in cmd_low:
                holder = "zoe-voice (zoe_talk_bridge.py)"
        collisions.append(
            {
                "port": 8767,
                "holder": holder,
                "affected_service": "zoe_trinity",
                "recommended_port": 18767,
                "recommended_command": "python3 mobile/tools/zoe_trinity.py --port 18767",
                "message": (
                    f"127.0.0.1:8767 is occupied by {holder}; "
                    "launch Zoe Trinity with --port 18767 (or ZOE_TRINITY_PORT=18767 / --auto-port)."
                ),
            }
        )

    return {
        "services": rows,
        "online_count": sum(1 for r in rows if r["listening"]),
        "total_ports": len(rows),
        "port_collisions": collisions,
        "collision_detected": bool(collisions),
    }


# ---------------------------------------------------------------------------
# 3. Native C99 libzoe_edge.so & ELF Architecture Audit
# ---------------------------------------------------------------------------


def audit_native_edge_libs(
    *,
    repo_root: Path,
    aza_root: Path,
    pixel_pack_entries: Sequence[str] | None = None,
    local_pack_path: Path | None = None,
) -> dict[str, Any]:
    """Check host x86_64 and Pixel aarch64 libzoe_edge.so availability and ELF architectures."""
    host_candidates = [
        aza_root / "aza_core" / "libzoe_edge.so",
        repo_root / "edge_core" / "c" / "libzoe_edge.so",
    ]
    aarch64_candidates = [
        aza_root / "aza_core" / "libzoe_edge_aarch64.so",
        repo_root / "edge_core" / "c" / "libzoe_edge_aarch64.so",
        repo_root / "mobile" / "android" / "app" / "src" / "main" / "jniLibs" / "arm64-v8a" / "libzoe_edge.so",
    ]

    host_results = [inspect_elf_file(p) for p in host_candidates]
    aarch64_results = [inspect_elf_file(p) for p in aarch64_candidates]

    arch_sidecar = aza_root / "aza_core" / "libzoe_edge.arch"
    arch_sidecar_val = arch_sidecar.read_text(encoding="utf-8").strip() if arch_sidecar.is_file() else None

    pack_so_entries: list[str] = []
    pack_native_src: list[str] = []
    pack_aarch64_elf: dict[str, Any] | None = None

    if local_pack_path and local_pack_path.is_file():
        try:
            with tarfile.open(local_pack_path, "r:gz") as tf:
                for member in tf.getmembers():
                    if member.name.endswith(".so") and "zoe_edge" in member.name:
                        pack_so_entries.append(member.name)
                        extracted = tf.extractfile(member)
                        if extracted is not None:
                            pack_aarch64_elf = parse_elf_bytes(extracted.read(24))
                    elif member.name.endswith("zoe_edge_core.c"):
                        pack_native_src.append(member.name)
        except Exception:
            pass
    elif pixel_pack_entries is not None:
        for entry in pixel_pack_entries:
            if entry.endswith(".so") and "zoe_edge" in entry:
                pack_so_entries.append(entry)
            elif entry.endswith("zoe_edge_core.c"):
                pack_native_src.append(entry)

    host_x86_64_ready = any(r["exists"] and r["valid_elf"] and r["arch"] == "x86_64" for r in host_results)
    pixel_aarch64_prebuilt = any(
        r["exists"] and r["valid_elf"] and r["arch"] == "aarch64" for r in aarch64_results
    ) or bool(pack_aarch64_elf and pack_aarch64_elf.get("arch") == "aarch64") or bool(pack_so_entries)
    c_source_present = (repo_root / "edge_core" / "c" / "zoe_edge_core.c").is_file()

    return {
        "host_x86_64_ready": host_x86_64_ready,
        "pixel_aarch64_prebuilt": pixel_aarch64_prebuilt,
        "pixel_pack_native_src_present": bool(pack_native_src),
        "c_source_present": c_source_present,
        "arch_sidecar": arch_sidecar_val,
        "host_candidates": host_results,
        "aarch64_candidates": aarch64_results,
        "pixel_pack_so_entries": pack_so_entries,
        "pixel_pack_native_src_entries": pack_native_src,
        "status": (
            "ok"
            if (host_x86_64_ready and (pixel_aarch64_prebuilt or pack_native_src))
            else ("host_only" if host_x86_64_ready else "missing")
        ),
    }


# ---------------------------------------------------------------------------
# 4. Desktop Mirror Versions & Read-Only Pixel 7 ADB Audit
# ---------------------------------------------------------------------------


def _parse_gradle_version(gradle_path: Path) -> dict[str, Any]:
    if not gradle_path.is_file():
        return {"exists": False, "path": str(gradle_path), "version_code": None, "version_name": None}
    text = gradle_path.read_text(encoding="utf-8", errors="replace")
    m_code = re.search(r"\bversionCode\s*=?\s*(\d+)", text)
    m_name = re.search(r"""\bversionName\s*=?\s*['"]([^'"]+)['"]""", text)
    return {
        "exists": True,
        "path": str(gradle_path),
        "version_code": int(m_code.group(1)) if m_code else None,
        "version_name": m_name.group(1) if m_name else None,
    }


def _parse_manifest_version(manifest_path: Path) -> dict[str, Any]:
    if not manifest_path.is_file():
        return {"exists": False, "path": str(manifest_path), "version_code": None, "version_name": None}
    try:
        root = ET.parse(manifest_path).getroot()
    except ET.ParseError:
        return {"exists": True, "path": str(manifest_path), "version_code": None, "version_name": None}
    ns = "{http://schemas.android.com/apk/res/android}"
    raw_code = root.attrib.get(f"{ns}versionCode")
    raw_name = root.attrib.get(f"{ns}versionName")
    return {
        "exists": True,
        "path": str(manifest_path),
        "version_code": int(raw_code) if (raw_code and raw_code.isdigit()) else None,
        "version_name": raw_name,
    }


def _parse_dumpsys_version(section: str) -> dict[str, Any]:
    if not section or "Unable to find package:" in section:
        return {"installed": False, "version_code": None, "version_name": None}
    m_code = re.search(r"versionCode=(\d+)", section)
    m_name = re.search(r"versionName=([^\s]+)", section)
    if not m_code and not m_name:
        return {"installed": False, "version_code": None, "version_name": None}
    return {
        "installed": True,
        "version_code": int(m_code.group(1)) if m_code else None,
        "version_name": m_name.group(1) if m_name else None,
    }


def audit_adb_pixel(
    *,
    repo_root: Path,
    aza_root: Path,
    safeconvert_root: Path,
    skip_adb: bool = False,
    adb_timeout: float = 2.0,
) -> dict[str, Any]:
    """Read-only Pixel 7 ADB audit comparing installed APKs against desktop mirrors and pack staging."""
    desktop_mirrors: dict[str, dict[str, Any]] = {
        "research.zoetic.zoe": _parse_gradle_version(repo_root / "mobile" / "android" / "app" / "build.gradle"),
        "com.zoe.aza.terminal": _parse_manifest_version(aza_root / "android-app" / "AndroidManifest.xml"),
        "research.zoetic.safeconvert": _parse_gradle_version(safeconvert_root / "android" / "app" / "build.gradle"),
    }

    if skip_adb:
        return {
            "status": "skipped",
            "adb_available": bool(shutil.which("adb")),
            "devices": [],
            "packages": {
                pkg: {"desktop": mirror, "device": None, "sync_status": "adb_skipped"}
                for pkg, mirror in desktop_mirrors.items()
            },
            "staged_pack": {"path": PIXEL_PACK_REMOTE_PATH, "present": None, "entries": []},
        }

    adb_bin = shutil.which("adb")
    if not adb_bin:
        return {
            "status": "adb_missing",
            "adb_available": False,
            "devices": [],
            "packages": {
                pkg: {"desktop": mirror, "device": None, "sync_status": "adb_missing"}
                for pkg, mirror in desktop_mirrors.items()
            },
            "staged_pack": {"path": PIXEL_PACK_REMOTE_PATH, "present": None, "entries": []},
        }

    try:
        dev_proc = subprocess.run(
            [adb_bin, "devices", "-l"],
            capture_output=True,
            text=True,
            timeout=adb_timeout,
            check=False,
        )
    except Exception as exc:
        return {
            "status": "adb_error",
            "adb_available": True,
            "error": str(exc)[:140],
            "devices": [],
            "packages": {
                pkg: {"desktop": mirror, "device": None, "sync_status": "adb_error"}
                for pkg, mirror in desktop_mirrors.items()
            },
            "staged_pack": {"path": PIXEL_PACK_REMOTE_PATH, "present": None, "entries": []},
        }

    devices: list[dict[str, str]] = []
    for line in dev_proc.stdout.splitlines()[1:]:
        parts = line.strip().split()
        if len(parts) >= 2 and parts[1] in ("device", "unauthorized", "offline"):
            kv = dict(p.split(":", 1) for p in parts[2:] if ":" in p)
            devices.append(
                {
                    "serial": parts[0],
                    "state": parts[1],
                    "model": kv.get("model", ""),
                    "product": kv.get("product", ""),
                }
            )

    ready_devices = [d for d in devices if d["state"] == "device"]
    if not ready_devices:
        return {
            "status": "no_device",
            "adb_available": True,
            "devices": devices,
            "packages": {
                pkg: {"desktop": mirror, "device": None, "sync_status": "no_device"}
                for pkg, mirror in desktop_mirrors.items()
            },
            "staged_pack": {"path": PIXEL_PACK_REMOTE_PATH, "present": None, "entries": []},
        }

    serial = ready_devices[0]["serial"]
    shell_cmd = (
        "echo __PKG_ZOE__; dumpsys package research.zoetic.zoe | grep -E 'versionCode|versionName|Unable to find' | head -n 4; "
        "echo __PKG_AZA__; dumpsys package com.zoe.aza.terminal | grep -E 'versionCode|versionName|Unable to find' | head -n 4; "
        "echo __PKG_SAFE__; dumpsys package research.zoetic.safeconvert | grep -E 'versionCode|versionName|Unable to find' | head -n 4; "
        f"echo __PACK_STAT__; ls -l {PIXEL_PACK_REMOTE_PATH} 2>&1; "
        f"echo __PACK_TAR__; tar -tzf {PIXEL_PACK_REMOTE_PATH} 2>/dev/null"
    )
    try:
        sh_proc = subprocess.run(
            [adb_bin, "-s", serial, "shell", shell_cmd],
            capture_output=True,
            text=True,
            timeout=max(adb_timeout, 2.5),
            check=False,
        )
        raw_out = sh_proc.stdout
    except Exception as exc:
        return {
            "status": "adb_shell_error",
            "adb_available": True,
            "devices": devices,
            "error": str(exc)[:140],
            "packages": {
                pkg: {"desktop": mirror, "device": None, "sync_status": "adb_shell_error"}
                for pkg, mirror in desktop_mirrors.items()
            },
            "staged_pack": {"path": PIXEL_PACK_REMOTE_PATH, "present": None, "entries": []},
        }

    def _extract_section(marker: str, next_marker: str | None) -> str:
        start = raw_out.find(marker)
        if start < 0:
            return ""
        start += len(marker)
        end = raw_out.find(next_marker, start) if next_marker else len(raw_out)
        return raw_out[start:(end if end >= 0 else len(raw_out))].strip()

    pkg_sections = {
        "research.zoetic.zoe": _extract_section("__PKG_ZOE__", "__PKG_AZA__"),
        "com.zoe.aza.terminal": _extract_section("__PKG_AZA__", "__PKG_SAFE__"),
        "research.zoetic.safeconvert": _extract_section("__PKG_SAFE__", "__PACK_STAT__"),
    }
    pack_stat_line = _extract_section("__PACK_STAT__", "__PACK_TAR__")
    pack_tar_entries = [ln.strip() for ln in _extract_section("__PACK_TAR__", None).splitlines() if ln.strip()]

    packages_report: dict[str, Any] = {}
    for pkg, mirror in desktop_mirrors.items():
        dev_info = _parse_dumpsys_version(pkg_sections[pkg])
        if not dev_info["installed"]:
            sync_status = "not_installed_on_device"
        elif not mirror["exists"]:
            sync_status = "desktop_mirror_missing"
        elif (
            dev_info["version_code"] == mirror["version_code"]
            and dev_info["version_name"] == mirror["version_name"]
        ):
            sync_status = "in_sync"
        else:
            sync_status = "version_drift"
        packages_report[pkg] = {
            "desktop": mirror,
            "device": dev_info,
            "sync_status": sync_status,
        }

    pack_present = bool(
        pack_stat_line
        and "No such file" not in pack_stat_line
        and PIXEL_PACK_REMOTE_PATH in pack_stat_line
    )
    pack_bytes: int | None = None
    if pack_present:
        parts = pack_stat_line.split()
        if len(parts) >= 5 and parts[4].isdigit():
            pack_bytes = int(parts[4])

    return {
        "status": "connected",
        "adb_available": True,
        "active_device": ready_devices[0],
        "devices": devices,
        "packages": packages_report,
        "staged_pack": {
            "path": PIXEL_PACK_REMOTE_PATH,
            "present": pack_present,
            "bytes": pack_bytes,
            "entry_count": len(pack_tar_entries),
            "has_manifest_sha256": any(e.endswith("PACK_MANIFEST.sha256") for e in pack_tar_entries),
            "entries": pack_tar_entries,
        },
    }


# ---------------------------------------------------------------------------
# 5. SafeConvert Zero-INTERNET Manifest Audit
# ---------------------------------------------------------------------------


def audit_safeconvert_manifest(*, safeconvert_root: Path) -> dict[str, Any]:
    """Parse SafeConvert AndroidManifest.xml and verify zero android.permission.INTERNET."""
    manifest_path = safeconvert_root / "android" / "app" / "src" / "main" / "AndroidManifest.xml"
    if not manifest_path.is_file():
        return {
            "path": str(manifest_path),
            "manifest_exists": False,
            "zero_internet_verified": False,
            "internet_permission_found": None,
            "declared_permissions": [],
        }
    tree = ET.parse(manifest_path)
    root = tree.getroot()
    ns = "{http://schemas.android.com/apk/res/android}"
    perms: list[str] = []
    for elem in root.iter("uses-permission"):
        name = elem.attrib.get(f"{ns}name") or elem.attrib.get("name") or ""
        if name:
            perms.append(name)
    has_internet = any(p.strip().upper().endswith(".INTERNET") or p.strip().upper() == "INTERNET" for p in perms)
    return {
        "path": str(manifest_path),
        "manifest_exists": True,
        "zero_internet_verified": not has_internet,
        "internet_permission_found": has_internet,
        "declared_permissions": perms,
    }


# ---------------------------------------------------------------------------
# 6. Sealed SHA-256 Checksum Manifest Verification (Read-Only Pure Python)
# ---------------------------------------------------------------------------


def verify_sha256_manifest(manifest_path: Path, base_dir: Path) -> dict[str, Any]:
    """Verify every SHA-256 line in a checksum manifest without mutating any files."""
    if not manifest_path.is_file():
        return {
            "manifest": str(manifest_path),
            "base_dir": str(base_dir),
            "exists": False,
            "ok": False,
            "total": 0,
            "verified_ok": 0,
            "mismatched": [],
            "missing": [],
        }

    total = 0
    verified_ok = 0
    mismatched: list[str] = []
    missing: list[str] = []
    for raw_line in manifest_path.read_text(encoding="utf-8", errors="replace").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        m = re.match(r"^([0-9a-fA-F]{64})\s+\*?(.+)$", line)
        if not m:
            continue
        expected_hex, rel_path = m.group(1).lower(), m.group(2).strip()
        total += 1
        target = base_dir / rel_path
        if not target.is_file():
            missing.append(rel_path)
            continue
        actual_hex = _sha256_file(target)
        if actual_hex == expected_hex:
            verified_ok += 1
        else:
            mismatched.append(rel_path)

    return {
        "manifest": str(manifest_path),
        "base_dir": str(base_dir),
        "exists": True,
        "ok": bool(total > 0 and verified_ok == total and not mismatched and not missing),
        "total": total,
        "verified_ok": verified_ok,
        "mismatched": mismatched,
        "missing": missing,
    }


def audit_sealed_checksums(*, repo_root: Path, aza_root: Path) -> dict[str, Any]:
    """Verify SHA256SUMS.orbit, SHA256SUMS.tomography7, and aza_core/metacog_bundle_manifest.sha256."""
    manifests = {
        "SHA256SUMS.orbit": (
            repo_root / "evidence" / "renaissance-orbit" / "SHA256SUMS.orbit",
            repo_root,
        ),
        "SHA256SUMS.tomography7": (
            repo_root / "evidence" / "behavioral-tomography-7eq" / "SHA256SUMS.tomography7",
            repo_root / "evidence" / "behavioral-tomography-7eq",
        ),
        "aza_core/metacog_bundle_manifest.sha256": (
            aza_root / "aza_core" / "metacog_bundle_manifest.sha256",
            aza_root / "aza_core",
        ),
    }
    results = {name: verify_sha256_manifest(path, base) for name, (path, base) in manifests.items()}
    return {
        "all_ok": all(r["ok"] for r in results.values()),
        "manifests": results,
    }


# ---------------------------------------------------------------------------
# 7. Unified Doctor Runner & Human Table Formatter
# ---------------------------------------------------------------------------


def run_ecosystem_doctor(
    *,
    repo_root: Path = DEFAULT_REPO_ROOT,
    aza_root: Path = DEFAULT_AZA_ROOT,
    safeconvert_root: Path = DEFAULT_SAFECONVERT_ROOT,
    skip_adb: bool = False,
    timeout: float = 0.25,
) -> dict[str, Any]:
    """Execute all read-only ecosystem audits concurrently and return structured report."""
    t0 = time.monotonic()
    with ThreadPoolExecutor(max_workers=5) as pool:
        f_loop = pool.submit(audit_loopback_services, timeout=timeout)
        f_adb = pool.submit(
            audit_adb_pixel,
            repo_root=repo_root,
            aza_root=aza_root,
            safeconvert_root=safeconvert_root,
            skip_adb=skip_adb,
        )
        f_sc = pool.submit(audit_safeconvert_manifest, safeconvert_root=safeconvert_root)
        f_sha = pool.submit(audit_sealed_checksums, repo_root=repo_root, aza_root=aza_root)

        loopback = f_loop.result()
        adb_report = f_adb.result()
        safeconvert = f_sc.result()
        checksums = f_sha.result()

    pack_entries = adb_report.get("staged_pack", {}).get("entries") or None
    native_libs = audit_native_edge_libs(
        repo_root=repo_root,
        aza_root=aza_root,
        pixel_pack_entries=pack_entries,
    )

    elapsed_ms = round((time.monotonic() - t0) * 1000.0, 2)
    advisories: list[str] = []
    for col in loopback["port_collisions"]:
        advisories.append(col["message"])
    if not safeconvert["zero_internet_verified"]:
        advisories.append("SafeConvert manifest missing or declares INTERNET permission.")
    if not checksums["all_ok"]:
        advisories.append("One or more sealed SHA-256 checksum manifests failed verification.")
    for pkg, info in adb_report.get("packages", {}).items():
        if info.get("sync_status") == "version_drift":
            advisories.append(
                f"ADB package version drift for {pkg}: device={info['device']} vs desktop={info['desktop']}."
            )
        elif info.get("sync_status") == "not_installed_on_device":
            advisories.append(f"ADB package {pkg} is not installed on connected device.")

    return {
        "contract": CONTRACT,
        "organization": ORGANIZATION,
        "epistemic_firewall": EPISTEMIC_FIREWALL,
        "elapsed_ms": elapsed_ms,
        "loopback": loopback,
        "native_edge_libs": native_libs,
        "adb_pixel": adb_report,
        "safeconvert_manifest": safeconvert,
        "sealed_checksums": checksums,
        "advisories": advisories,
        "summary": {
            "loopback_online": f"{loopback['online_count']}/{loopback['total_ports']}",
            "port_collisions": len(loopback["port_collisions"]),
            "host_libzoe_edge_x86_64": native_libs["host_x86_64_ready"],
            "pixel_libzoe_edge_aarch64_prebuilt": native_libs["pixel_aarch64_prebuilt"],
            "pixel_pack_native_src_present": native_libs["pixel_pack_native_src_present"],
            "adb_status": adb_report["status"],
            "safeconvert_zero_internet": safeconvert["zero_internet_verified"],
            "sealed_checksums_all_ok": checksums["all_ok"],
            "advisory_count": len(advisories),
        },
        "constitutional": dict(CONSTITUTIONAL_INVARIANTS),
    }


def format_human_report(report: dict[str, Any]) -> str:
    """Format doctor JSON report as a clean, zero-em-dash human-readable terminal table."""
    lines: list[str] = [
        f"=== {report['organization']} | Zoe Ecosystem Doctor ({report['contract']}) ===",
        f"Epistemic Firewall : {report['epistemic_firewall']}",
        f"Constitutional     : advisory_only={report['constitutional']['advisory_only']} | "
        f"clinical_action_authorized={report['constitutional']['clinical_action_authorized']} | "
        f"sentience_claimed={report['constitutional']['sentience_claimed']} | "
        f"tokens_used={report['constitutional']['tokens_used']} | elapsed={report['elapsed_ms']} ms",
        "",
        "1. Loopback Services & Port-Collision Audit:",
        f"   {'PORT':<7} {'STATE':<10} {'HTTP':<6} {'SERVICE':<24} {'ROLE'}",
    ]
    for row in report["loopback"]["services"]:
        state = "ONLINE" if row["listening"] else "OFFLINE"
        code = str(row["status_code"] or "-")
        det = str(row["detected_service"] or "-")[:22]
        lines.append(f"   :{row['port']:<6} {state:<10} {code:<6} {det:<24} {row['label']}")
    if report["loopback"]["port_collisions"]:
        for col in report["loopback"]["port_collisions"]:
            lines.append(f"   [COLLISION] {col['message']}")

    nl = report["native_edge_libs"]
    lines.extend(
        [
            "",
            "2. Native C99 libzoe_edge.so & ELF Arch:",
            f"   host_x86_64_ready={nl['host_x86_64_ready']} | "
            f"pixel_aarch64_prebuilt={nl['pixel_aarch64_prebuilt']} | "
            f"pixel_pack_native_src={nl['pixel_pack_native_src_present']} | status={nl['status']}",
        ]
    )
    for cand in nl["host_candidates"] + nl["aarch64_candidates"]:
        if cand["exists"]:
            lines.append(
                f"   - {cand['path']} | arch={cand['arch']} ({cand['bits']}-bit {cand['elf_type']}, {cand['bytes']} bytes)"
            )
    for pack_so in nl.get("pixel_pack_so_entries", []):
        lines.append(f"   - pixel_pack: {pack_so}")

    adb = report["adb_pixel"]
    lines.extend(["", f"3. Connected Pixel 7 ADB Status: {adb['status']}"])
    if adb.get("active_device"):
        dev = adb["active_device"]
        lines.append(f"   device={dev['serial']} model={dev.get('model')} product={dev.get('product')}")
    for pkg, info in adb.get("packages", {}).items():
        d_ver = info.get("device") or {}
        m_ver = info.get("desktop") or {}
        lines.append(
            f"   - {pkg:<28} sync={info['sync_status']:<23} "
            f"device={d_ver.get('version_name')}(vc={d_ver.get('version_code')}) "
            f"desktop={m_ver.get('version_name')}(vc={m_ver.get('version_code')})"
        )
    pack = adb.get("staged_pack", {})
    lines.append(
        f"   - staged_pack: {pack.get('path')} present={pack.get('present')} "
        f"bytes={pack.get('bytes')} entries={pack.get('entry_count', 0)}"
    )

    sc = report["safeconvert_manifest"]
    lines.extend(
        [
            "",
            "4. SafeConvert Zero-INTERNET Manifest:",
            f"   exists={sc['manifest_exists']} | zero_internet_verified={sc['zero_internet_verified']} | "
            f"permissions={len(sc['declared_permissions'])}",
        ]
    )

    sha = report["sealed_checksums"]
    lines.extend(["", f"5. Sealed SHA-256 Checksum Manifests (all_ok={sha['all_ok']}):"])
    for name, res in sha["manifests"].items():
        tag = "OK" if res["ok"] else "FAIL"
        lines.append(
            f"   - [{tag}] {name:<42} {res['verified_ok']}/{res['total']} verified"
            + (f" missing={res['missing']}" if res["missing"] else "")
            + (f" mismatched={res['mismatched']}" if res["mismatched"] else "")
        )

    if report["advisories"]:
        lines.extend(["", "Advisories:"])
        for adv in report["advisories"]:
            lines.append(f"   * {adv}")

    return "\n".join(lines) + "\n"


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="zoe-ecosystem-doctor",
        description="Read-only 0-token Nuclide Research Zoe Ecosystem Doctor CLI (< 1s).",
    )
    parser.add_argument("--json", action="store_true", help="Emit structured JSON report.")
    parser.add_argument("--repo-root", default=str(DEFAULT_REPO_ROOT), help="Path to zoe-monorepo.")
    parser.add_argument("--aza-root", default=str(DEFAULT_AZA_ROOT), help="Path to zoe-aza/aza-terminal.")
    parser.add_argument("--safeconvert-root", default=str(DEFAULT_SAFECONVERT_ROOT), help="Path to safeconvert repo.")
    parser.add_argument("--skip-adb", action="store_true", help="Skip read-only ADB queries.")
    parser.add_argument("--timeout", type=float, default=0.25, help="Loopback probe timeout in seconds.")
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    report = run_ecosystem_doctor(
        repo_root=Path(args.repo_root),
        aza_root=Path(args.aza_root),
        safeconvert_root=Path(args.safeconvert_root),
        skip_adb=bool(args.skip_adb),
        timeout=float(args.timeout),
    )
    if args.json:
        sys.stdout.write(json.dumps(report, indent=2, sort_keys=True) + "\n")
    else:
        sys.stdout.write(format_human_report(report))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
