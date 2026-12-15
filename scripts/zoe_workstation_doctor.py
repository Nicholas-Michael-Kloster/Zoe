#!/usr/bin/env python3
"""Nuclide Research - 0-Token Linux Desktop, Mount, USB & Portal Responsiveness Doctor.

Sister Tosi (1, -1) [Lead] | Sister Eliza (0, 1) [Support] | Sister Mono (2, -1) [Verifier]
Coordinated by Zoe (0, 0) on the 9-Sister Honeycomb Grid.

Audits 8 non-destructive host workstation domains in < 1 second at 0 cloud tokens:
  1. storage_space_inodes       - Root/home free space & inode exhaustion checks
  2. systemd_mounts             - Failed mount/automount units & fstab timeout guardrails
  3. usb_uas_bridges            - Problematic USB-SATA UAS bridges (e.g. JMicron 152d:0578) & quirks
  4. fuse_cloud_mounts          - rclone FUSE dir-cache-time TTL, live latency & GOA FilesEnabled conflict
  5. file_manager_portals       - Nautilus fts-enabled vs masked localsearch-3, zoom, FileManager1 D-Bus ping & fallback tools
  6. recent_bookmarks_symlinks  - Stale/unmounted recently-used.xbel URIs, GTK bookmarks & dangling ~ symlinks
  7. memory_swap_psi            - Available RAM, zram/disk swap balance & Linux /proc/pressure/{io,memory,cpu}
  8. block_device_health        - Kernel sysfs block states (live/running) & diagnostic binary readiness

Constitutional Invariants:
  advisory_only=True | clinical_action_authorized=False | cure_claim=False |
  wet_lab_validation_required=True | sentience_claimed=False |
  zoe_clone_claimed=False | l5_agi_qualified=False
"""

from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import time
import urllib.parse
import xml.etree.ElementTree as ET
from typing import Any


CONSTITUTIONAL_INVARIANTS: dict[str, Any] = {
    "advisory_only": True,
    "clinical_action_authorized": False,
    "cure_claim": False,
    "wet_lab_validation_required": True,
    "sentience_claimed": False,
    "zoe_clone_claimed": False,
    "l5_agi_qualified": False,
    "tokens_used": 0,
    "external_actions": 0,
}

COUNCIL_ATTRIBUTION: dict[str, Any] = {
    "coordinator": {"sister": "zoe", "coords": [0, 0], "signet": "ruby"},
    "lead": {"sister": "tosi", "coords": [1, -1], "signet": "atari"},
    "support": {"sister": "eliza", "coords": [0, 1], "signet": "dos"},
    "verifier": {"sister": "mono", "coords": [2, -1], "signet": "sm124"},
}

KNOWN_BUGGY_UAS_IDS: tuple[tuple[str, str], ...] = (
    ("152d:0578", "JMicron JMS578 USB 3.0 to SATA bridge"),
    ("152d:0567", "JMicron JMS567 USB 3.0 to SATA bridge"),
    ("174c:55aa", "ASMedia ASM1051E/ASM1053E UAS bridge"),
)

REQUIRED_DIAG_TOOLS: tuple[str, ...] = (
    "smartctl",
    "nvme",
    "ntfsfix",
    "fatrace",
    "thunar",
    "iotop",
    "strace",
    "gdbus",
    "gio",
)


def _run_cmd(args: list[str], timeout: float = 4.0) -> tuple[int, str, str]:
    try:
        proc = subprocess.run(
            args,
            capture_output=True,
            text=True,
            timeout=timeout,
            check=False,
        )
        return proc.returncode, proc.stdout.strip(), proc.stderr.strip()
    except (OSError, subprocess.TimeoutExpired) as exc:
        return 124, "", str(exc)


def parse_duration_seconds(raw: str) -> float | None:
    m = re.fullmatch(r"(\d+(?:\.\d+)?)(ms|s|m|h|d)?", raw.strip().lower())
    if not m:
        return None
    val = float(m.group(1))
    unit = m.group(2) or "s"
    factors = {"ms": 0.001, "s": 1.0, "m": 60.0, "h": 3600.0, "d": 86400.0}
    return val * factors[unit]


def check_storage_space_inodes(paths: tuple[str, ...] = ("/",)) -> dict[str, Any]:
    checked: list[dict[str, Any]] = []
    status = "PASS"
    notes: list[str] = []

    seen_devs: set[int] = set()
    candidates = list(paths)
    home_str = str(Path.home())
    if home_str not in candidates:
        candidates.append(home_str)

    for p in candidates:
        try:
            st_dev = os.stat(p).st_dev
            if st_dev in seen_devs:
                continue
            seen_devs.add(st_dev)
            vfs = os.statvfs(p)
        except OSError as exc:
            status = "WARN"
            notes.append(f"Unable to statvfs {p}: {exc}")
            continue

        total_bytes = vfs.f_frsize * vfs.f_blocks
        avail_bytes = vfs.f_frsize * vfs.f_bavail
        used_pct = 0.0 if total_bytes == 0 else ((total_bytes - avail_bytes) / total_bytes) * 100.0

        inode_total = vfs.f_files
        inode_free = vfs.f_ffree
        inode_used_pct = 0.0 if inode_total == 0 else ((inode_total - inode_free) / inode_total) * 100.0

        checked.append(
            {
                "path": p,
                "total_gib": round(total_bytes / (1024**3), 2),
                "avail_gib": round(avail_bytes / (1024**3), 2),
                "used_pct": round(used_pct, 2),
                "inode_used_pct": round(inode_used_pct, 2),
            }
        )
        if used_pct >= 95.0 or inode_used_pct >= 95.0:
            status = "FAIL"
            notes.append(f"{p} critically full (space={used_pct:.1f}%, inodes={inode_used_pct:.1f}%)")
        elif (used_pct >= 90.0 or inode_used_pct >= 85.0) and status == "PASS":
            status = "WARN"
            notes.append(f"{p} high utilization (space={used_pct:.1f}%, inodes={inode_used_pct:.1f}%)")

    return {
        "domain": "storage_space_inodes",
        "status": status,
        "filesystems": checked,
        "notes": notes,
    }


def check_systemd_mounts(fstab_path: Path = Path("/etc/fstab")) -> dict[str, Any]:
    status = "PASS"
    notes: list[str] = []
    automount_entries: list[dict[str, Any]] = []

    if fstab_path.is_file():
        for raw_line in fstab_path.read_text(encoding="utf-8", errors="replace").splitlines():
            line = raw_line.strip()
            if not line or line.startswith("#"):
                continue
            parts = line.split()
            if len(parts) < 4:
                continue
            spec, mountpoint, fstype, opts = parts[0], parts[1], parts[2], parts[3]
            if "x-systemd.automount" in opts:
                has_mount_to = "x-systemd.mount-timeout=" in opts
                has_dev_to = "x-systemd.device-timeout=" in opts
                automount_entries.append(
                    {
                        "mountpoint": mountpoint,
                        "fstype": fstype,
                        "has_mount_timeout": has_mount_to,
                        "has_device_timeout": has_dev_to,
                    }
                )
                if not (has_mount_to and has_dev_to):
                    if status == "PASS":
                        status = "WARN"
                    notes.append(
                        f"Automount {mountpoint} ({spec}) lacks explicit x-systemd.mount-timeout / device-timeout guardrails"
                    )

    rc, out, _ = _run_cmd(
        ["systemctl", "list-units", "--type=mount,automount", "--failed", "--no-legend", "--plain"]
    )
    failed_units: list[str] = []
    if rc == 0 and out:
        for line in out.splitlines():
            tokens = line.split()
            if tokens:
                failed_units.append(tokens[0])
    if failed_units:
        status = "FAIL"
        notes.append(f"Failed systemd mount/automount units detected: {', '.join(failed_units)}")

    return {
        "domain": "systemd_mounts",
        "status": status,
        "automount_entries": automount_entries,
        "failed_units": failed_units,
        "notes": notes,
    }


def check_usb_uas_bridges(modprobe_dir: Path = Path("/etc/modprobe.d")) -> dict[str, Any]:
    status = "PASS"
    notes: list[str] = []
    detected_bridges: list[dict[str, Any]] = []

    modprobe_corpus = ""
    if modprobe_dir.is_dir():
        for conf in sorted(modprobe_dir.glob("*.conf")):
            try:
                modprobe_corpus += "\n" + conf.read_text(encoding="utf-8", errors="replace")
            except OSError:
                continue

    rc, lsusb_out, _ = _run_cmd(["lsusb"])
    if rc == 0 and lsusb_out:
        lower_usb = lsusb_out.lower()
        for usb_id, desc in KNOWN_BUGGY_UAS_IDS:
            if usb_id in lower_usb:
                quirk_present = f"{usb_id}:u" in modprobe_corpus.lower()
                detected_bridges.append(
                    {
                        "usb_id": usb_id,
                        "description": desc,
                        "uas_quirk_configured": quirk_present,
                    }
                )
                if not quirk_present:
                    status = "WARN"
                    notes.append(
                        f"{desc} ({usb_id}) attached without 'options usb-storage quirks={usb_id}:u' in /etc/modprobe.d/"
                    )

    return {
        "domain": "usb_uas_bridges",
        "status": status,
        "detected_bridges": detected_bridges,
        "notes": notes,
    }


def check_fuse_cloud_mounts(home_dir: Path | None = None) -> dict[str, Any]:
    home = home_dir or Path.home()
    status = "PASS"
    notes: list[str] = []
    rclone_mounts: list[dict[str, Any]] = []

    mounts_text = ""
    proc_mounts = Path("/proc/mounts")
    if proc_mounts.is_file():
        mounts_text = proc_mounts.read_text(encoding="utf-8", errors="replace")

    for line in mounts_text.splitlines():
        parts = line.split()
        if len(parts) >= 3 and parts[2] == "fuse.rclone":
            mp = parts[1]
            t0 = time.monotonic()
            ok = False
            item_count = -1
            try:
                item_count = len(os.listdir(mp))
                ok = True
            except OSError as exc:
                notes.append(f"rclone mount {mp} listdir error: {exc}")
                status = "FAIL"
            elapsed_ms = round((time.monotonic() - t0) * 1000.0, 2)
            if ok and elapsed_ms > 1500.0 and status == "PASS":
                status = "WARN"
                notes.append(f"rclone mount {mp} slow directory listing ({elapsed_ms} ms)")
            rclone_mounts.append(
                {
                    "mountpoint": mp,
                    "reachable": ok,
                    "listdir_ms": elapsed_ms,
                    "root_entries": item_count,
                }
            )

    rclone_unit = home / ".config" / "systemd" / "user" / "rclone-gdrive.service"
    dir_cache_seconds: float | None = None
    if rclone_unit.is_file():
        unit_txt = rclone_unit.read_text(encoding="utf-8", errors="replace")
        m = re.search(r"--dir-cache-time\s+([^\s\\]+)", unit_txt)
        if m:
            dir_cache_seconds = parse_duration_seconds(m.group(1))
            if dir_cache_seconds is not None and dir_cache_seconds < 1800.0:
                if status == "PASS":
                    status = "WARN"
                notes.append(
                    f"rclone-gdrive.service --dir-cache-time is short ({m.group(1)}); >= 1h/72h recommended with --poll-interval"
                )

    goa_conf = home / ".config" / "goa-1.0" / "accounts.conf"
    goa_files_enabled = False
    if goa_conf.is_file():
        for line in goa_conf.read_text(encoding="utf-8", errors="replace").splitlines():
            if line.strip().lower() == "filesenabled=true":
                goa_files_enabled = True
                break
    if goa_files_enabled and rclone_mounts:
        if status == "PASS":
            status = "WARN"
        notes.append(
            "Duplicate Google Drive mount layers: GNOME Online Accounts FilesEnabled=true while fuse.rclone is mounted"
        )

    return {
        "domain": "fuse_cloud_mounts",
        "status": status,
        "rclone_mounts": rclone_mounts,
        "rclone_dir_cache_seconds": dir_cache_seconds,
        "goa_files_enabled": goa_files_enabled,
        "notes": notes,
    }


def check_file_manager_portals() -> dict[str, Any]:
    status = "PASS"
    notes: list[str] = []

    _, localsearch_state, _ = _run_cmd(["systemctl", "--user", "is-enabled", "localsearch-3.service"])
    _, fts_val, _ = _run_cmd(["gsettings", "get", "org.gnome.nautilus.preferences", "fts-enabled"])
    _, zoom_val, _ = _run_cmd(["gsettings", "get", "org.gnome.nautilus.icon-view", "default-zoom-level"])

    localsearch_masked = "masked" in localsearch_state.lower()
    fts_enabled = fts_val.strip().lower() == "true"
    zoom_clean = zoom_val.strip().strip("'")

    if localsearch_masked and fts_enabled:
        status = "WARN"
        notes.append(
            "Nautilus fts-enabled=true while localsearch-3.service is masked (causes failed D-Bus activation on cold start)"
        )
    if zoom_clean == "extra-large":
        if status == "PASS":
            status = "WARN"
        notes.append("Nautilus icon-view default-zoom-level='extra-large' amplifies cold-open thumbnail load")

    dbus_ping_ms: float | None = None
    if os.environ.get("DBUS_SESSION_BUS_ADDRESS"):
        t0 = time.monotonic()
        rc, _, err = _run_cmd(
            [
                "gdbus",
                "introspect",
                "--session",
                "--dest",
                "org.freedesktop.FileManager1",
                "--object-path",
                "/org/freedesktop/FileManager1",
            ],
            timeout=6.0,
        )
        dbus_ping_ms = round((time.monotonic() - t0) * 1000.0, 2)
        if rc != 0:
            status = "FAIL"
            notes.append(f"org.freedesktop.FileManager1 D-Bus introspection failed: {err}")
        elif dbus_ping_ms >= 4500.0:
            status = "FAIL"
            notes.append(f"FileManager1 D-Bus response ({dbus_ping_ms} ms) approaches 5000 ms Mutter ANR threshold")
        elif dbus_ping_ms >= 1500.0 and status == "PASS":
            status = "WARN"
            notes.append(f"FileManager1 D-Bus response elevated ({dbus_ping_ms} ms)")

    missing_tools = [tool for tool in REQUIRED_DIAG_TOOLS if shutil.which(tool) is None]
    if missing_tools:
        if status == "PASS":
            status = "WARN"
        notes.append(f"Missing diagnostic/fallback binaries: {', '.join(missing_tools)}")

    return {
        "domain": "file_manager_portals",
        "status": status,
        "localsearch_masked": localsearch_masked,
        "nautilus_fts_enabled": fts_enabled,
        "nautilus_icon_zoom": zoom_clean,
        "filemanager1_dbus_ms": dbus_ping_ms,
        "missing_tools": missing_tools,
        "notes": notes,
    }


def check_recent_bookmarks_symlinks(home_dir: Path | None = None) -> dict[str, Any]:
    home = home_dir or Path.home()
    status = "PASS"
    notes: list[str] = []

    xbel_path = home / ".local" / "share" / "recently-used.xbel"
    recent_total = 0
    recent_missing_or_usb = 0
    if xbel_path.is_file():
        try:
            root = ET.parse(xbel_path).getroot()
            for bm in root.findall("bookmark"):
                href = bm.get("href", "")
                if href.startswith("file://"):
                    recent_total += 1
                    local_path = urllib.parse.unquote(href[len("file://") :])
                    if local_path.startswith("/media/") or not os.path.exists(local_path):
                        recent_missing_or_usb += 1
        except ET.ParseError as exc:
            status = "WARN"
            notes.append(f"recently-used.xbel XML parse warning: {exc}")

    if recent_missing_or_usb > 25:
        status = "WARN"
        notes.append(
            f"recently-used.xbel contains {recent_missing_or_usb} missing or removable-media (/media/*) file hooks"
        )

    bookmarks_path = home / ".config" / "gtk-3.0" / "bookmarks"
    broken_bookmarks: list[str] = []
    if bookmarks_path.is_file():
        for raw in bookmarks_path.read_text(encoding="utf-8", errors="replace").splitlines():
            line = raw.strip()
            if not line:
                continue
            uri = line.split()[0]
            if uri.startswith("file://"):
                target = urllib.parse.unquote(uri[len("file://") :])
                if not os.path.exists(target):
                    broken_bookmarks.append(target)
    if broken_bookmarks:
        status = "WARN"
        notes.append(f"Broken GTK sidebar bookmarks: {', '.join(broken_bookmarks)}")

    dangling_top_symlinks: list[str] = []
    media_top_symlinks: list[str] = []
    try:
        for entry in os.scandir(home):
            if entry.is_symlink():
                raw_target = os.readlink(entry.path)
                if raw_target.startswith("/media/"):
                    media_top_symlinks.append(entry.path)
                if not os.path.exists(entry.path):
                    dangling_top_symlinks.append(entry.path)
    except OSError:
        pass

    if dangling_top_symlinks or media_top_symlinks:
        if status == "PASS":
            status = "WARN"
        if dangling_top_symlinks:
            notes.append(f"Dangling top-level ~ symlinks: {', '.join(sorted(dangling_top_symlinks))}")
        if media_top_symlinks:
            notes.append(f"Top-level ~ symlinks pointing to removable /media/*: {', '.join(sorted(media_top_symlinks))}")

    return {
        "domain": "recent_bookmarks_symlinks",
        "status": status,
        "recent_total_file_entries": recent_total,
        "recent_missing_or_removable_entries": recent_missing_or_usb,
        "broken_gtk_bookmarks": broken_bookmarks,
        "dangling_home_symlinks": sorted(dangling_top_symlinks),
        "removable_home_symlinks": sorted(media_top_symlinks),
        "notes": notes,
    }


def check_memory_swap_psi() -> dict[str, Any]:
    status = "PASS"
    notes: list[str] = []
    mem_avail_gib = 0.0
    swap_total_gib = 0.0
    swap_used_gib = 0.0

    meminfo = Path("/proc/meminfo")
    if meminfo.is_file():
        vals: dict[str, int] = {}
        for line in meminfo.read_text(encoding="utf-8", errors="replace").splitlines():
            parts = line.split()
            if len(parts) >= 2 and parts[1].isdigit():
                vals[parts[0].rstrip(":")] = int(parts[1])
        mem_avail_gib = round(vals.get("MemAvailable", 0) / (1024**2), 2)
        swap_total_kib = vals.get("SwapTotal", 0)
        swap_free_kib = vals.get("SwapFree", 0)
        swap_total_gib = round(swap_total_kib / (1024**2), 2)
        swap_used_gib = round(max(0, swap_total_kib - swap_free_kib) / (1024**2), 2)

    if mem_avail_gib < 1.0:
        status = "WARN"
        notes.append(f"Low available system memory ({mem_avail_gib} GiB)")

    psi_avg60: dict[str, float] = {}
    for res_name in ("io", "memory", "cpu"):
        p_file = Path(f"/proc/pressure/{res_name}")
        if p_file.is_file():
            for line in p_file.read_text(encoding="utf-8", errors="replace").splitlines():
                if line.startswith("some "):
                    m = re.search(r"avg60=(\d+\.\d+)", line)
                    if m:
                        psi_avg60[res_name] = float(m.group(1))
    if psi_avg60.get("io", 0.0) >= 15.0 or psi_avg60.get("memory", 0.0) >= 15.0:
        status = "WARN"
        notes.append(f"Elevated 60s Linux PSI stall percentage: {psi_avg60}")

    return {
        "domain": "memory_swap_psi",
        "status": status,
        "mem_available_gib": mem_avail_gib,
        "swap_used_gib": swap_used_gib,
        "swap_total_gib": swap_total_gib,
        "psi_some_avg60": psi_avg60,
        "notes": notes,
    }


def check_block_device_health(sys_block: Path = Path("/sys/block")) -> dict[str, Any]:
    status = "PASS"
    notes: list[str] = []
    devices: list[dict[str, str]] = []

    if sys_block.is_dir():
        for dev_dir in sorted(sys_block.iterdir()):
            name = dev_dir.name
            if name.startswith(("loop", "ram", "zram", "dm-")):
                continue
            model_file = dev_dir / "device" / "model"
            state_file = dev_dir / "device" / "state"
            rota_file = dev_dir / "queue" / "rotational"
            model = model_file.read_text(encoding="utf-8", errors="replace").strip() if model_file.is_file() else "unknown"
            state = state_file.read_text(encoding="utf-8", errors="replace").strip() if state_file.is_file() else "unknown"
            rota = rota_file.read_text(encoding="utf-8", errors="replace").strip() if rota_file.is_file() else "0"
            devices.append(
                {
                    "device": name,
                    "model": model,
                    "state": state,
                    "media": "hdd" if rota == "1" else "ssd_or_nvme",
                }
            )
            if state not in ("live", "running", "unknown"):
                status = "FAIL"
                notes.append(f"Block device {name} ({model}) in abnormal kernel state: {state}")

    return {
        "domain": "block_device_health",
        "status": status,
        "devices": devices,
        "notes": notes,
    }


def run_workstation_audit(home_dir: Path | None = None) -> dict[str, Any]:
    t0 = time.monotonic()
    checks = [
        check_storage_space_inodes(),
        check_systemd_mounts(),
        check_usb_uas_bridges(),
        check_fuse_cloud_mounts(home_dir=home_dir),
        check_file_manager_portals(),
        check_recent_bookmarks_symlinks(home_dir=home_dir),
        check_memory_swap_psi(),
        check_block_device_health(),
    ]
    elapsed_ms = round((time.monotonic() - t0) * 1000.0, 2)

    counts = {"PASS": 0, "WARN": 0, "FAIL": 0}
    for item in checks:
        counts[item["status"]] = counts.get(item["status"], 0) + 1

    overall = "PASS"
    if counts["FAIL"] > 0:
        overall = "FAIL"
    elif counts["WARN"] > 0:
        overall = "WARN"

    return {
        "tool": "zoe-workstation-doctor",
        "overall_status": overall,
        "elapsed_ms": elapsed_ms,
        "summary_counts": counts,
        "council": COUNCIL_ATTRIBUTION,
        "constitutional": dict(CONSTITUTIONAL_INVARIANTS),
        "checks": checks,
    }


def format_human_report(report: dict[str, Any]) -> str:
    lines = [
        f"zoe-workstation-doctor | overall={report['overall_status']} | elapsed={report['elapsed_ms']} ms | tokens=0",
        "Council: Zoe (0,0) Coordinator | Tosi (1,-1) Lead | Eliza (0,1) Support | Mono (2,-1) Verifier",
        "-" * 86,
    ]
    for chk in report["checks"]:
        badge = chk["status"].ljust(4)
        lines.append(f"[{badge}] {chk['domain']}")
        for note in chk.get("notes", []):
            lines.append(f"       - {note}")
    lines.append("-" * 86)
    c = report["summary_counts"]
    lines.append(f"Summary: PASS={c['PASS']} | WARN={c['WARN']} | FAIL={c['FAIL']} | advisory_only=True")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="zoe-workstation-doctor",
        description="Deterministic 0-token Linux desktop, storage, USB, FUSE, and file-manager responsiveness auditor.",
    )
    parser.add_argument("--json", action="store_true", help="Emit machine-readable JSON output.")
    parser.add_argument(
        "--fail-on",
        choices=("FAIL", "WARN", "NEVER"),
        default="FAIL",
        help="Exit non-zero threshold (default: FAIL).",
    )
    args = parser.parse_args(argv)

    report = run_workstation_audit()
    if args.json:
        print(json.dumps(report, indent=2, sort_keys=False))
    else:
        print(format_human_report(report))

    if args.fail_on == "NEVER":
        return 0
    if args.fail_on == "WARN" and report["overall_status"] in ("WARN", "FAIL"):
        return 1
    if args.fail_on == "FAIL" and report["overall_status"] == "FAIL":
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
