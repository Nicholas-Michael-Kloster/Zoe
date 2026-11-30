"""Safe, shell-free launch target registry and execution planner.

Enumerates and plans dry-run / local launches for all 6 Honeycomb rooms,
workstream desktop/OS apps, 10 GitHub Pages local checkouts, and 4 Artline HTML
studios without shell interpolation, directory creation, or bytecode pollution.
"""

from __future__ import annotations

import os
import re
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any

from .catalog import ARTLINE_STUDIOS, GITHUB_PAGES_REPOS, ROOMS_CATALOG
from .constitution import get_constitutional_metadata

sys.dont_write_bytecode = True

DEFAULT_PYTHON_BIN = Path("/home/cowboy/security-tools/bin/python3")
HONEYCOMB_SCRIPT = Path("/home/cowboy/.gemini/config/plugins/honeycomb-rooms/scripts/honeycomb.py")

# Strict allowlist pattern for target IDs (blocks all shell metacharacters).
_FORBIDDEN_META_RE = re.compile(r"[;&|`$<>()\n\r\x00]")


class LaunchValidationError(ValueError):
    """Raised when launch input fails validation or contains unsafe characters."""


class UnknownLaunchTargetError(KeyError):
    """Raised when a clean target identifier is not in the launch catalog."""


def _python_exe() -> str:
    if DEFAULT_PYTHON_BIN.is_file() and os.access(DEFAULT_PYTHON_BIN, os.X_OK):
        return str(DEFAULT_PYTHON_BIN)
    return sys.executable or "python3"


def build_launch_catalog() -> tuple[list[dict[str, Any]], dict[str, dict[str, Any]]]:
    """Return ``(ordered_targets, alias_lookup)`` across all 27 launch targets."""
    py_exe = _python_exe()
    targets: list[dict[str, Any]] = []
    lookup: dict[str, dict[str, Any]] = {}

    def _register(spec: dict[str, Any], aliases: list[str]) -> None:
        targets.append(spec)
        lookup[spec["target_id"]] = spec
        for alias in aliases:
            if alias not in lookup:
                lookup[alias] = spec

    # 1. All 6 Canonical Honeycomb Rooms
    for room_key, room in ROOMS_CATALOG.items():
        default_wd = str(room.get("workspace") or "/home/cowboy")
        spec = {
            "target_id": room_key,
            "id": room_key,
            "category": "room",
            "title": room["title"],
            "sister": room["sister"],
            "color": room["color"],
            "emoji": room["emoji"],
            "workdir": default_wd,
            "requires_ptyxis": True,
            "command": [
                py_exe,
                "-B",
                str(HONEYCOMB_SCRIPT),
                "launch",
                room_key,
                "--workdir",
                default_wd,
            ],
            "env": {"PYTHONDONTWRITEBYTECODE": "1"},
            "description": f"Launch Honeycomb room {room_key} in color-tinted Ptyxis terminal.",
        }
        _register(spec, [f"room:{room_key}"])

    # 2. Workstream & Desktop Launchers
    app_specs: list[tuple[dict[str, Any], list[str]]] = [
        (
            {
                "target_id": "app:zoe-os",
                "id": "app:zoe-os",
                "category": "workstream_app",
                "title": "Zoe-GEM OS Bare-Metal UEFI KVM Launcher",
                "sister": "tosi",
                "workdir": "/home/cowboy",
                "requires_ptyxis": False,
                "command": ["/home/cowboy/zoe-os"],
                "env": {"PYTHONDONTWRITEBYTECODE": "1"},
                "description": "Launch /home/cowboy/zoe-os desktop environment.",
            },
            ["workstream:zoe-os", "zoe-os-app"],
        ),
        (
            {
                "target_id": "zoe-ears-mouth-sign",
                "id": "zoe-ears-mouth-sign",
                "category": "workstream_app",
                "title": "Zoe Ears + Mouth + Sign Language Desktop App",
                "sister": "lumen",
                "workdir": "/home/cowboy",
                "requires_ptyxis": False,
                "command": ["/home/cowboy/zoe-ears-mouth-sign"],
                "env": {"PYTHONDONTWRITEBYTECODE": "1"},
                "description": "Launch 24/7 voice, mouth, and sign desktop companion.",
            },
            ["app:zoe-ears-mouth-sign"],
        ),
        (
            {
                "target_id": "zoe-frontier",
                "id": "zoe-frontier",
                "category": "workstream_app",
                "title": "Zoe Frontier OS Launcher (:8780)",
                "sister": "flora",
                "workdir": "/home/cowboy/zoe_frontier_os",
                "requires_ptyxis": False,
                "command": ["/home/cowboy/zoe-frontier"],
                "env": {"PYTHONDONTWRITEBYTECODE": "1"},
                "description": "Launch local Zoe Frontier OS runtime.",
            },
            ["app:zoe-frontier"],
        ),
        (
            {
                "target_id": "zoe-phone",
                "id": "zoe-phone",
                "category": "workstream_app",
                "title": "Pixel 7 /phone USB Loopback Relay (:8774)",
                "sister": "gemma",
                "workdir": "/home/cowboy",
                "requires_ptyxis": False,
                "command": ["/home/cowboy/zoe-phone"],
                "env": {"PYTHONDONTWRITEBYTECODE": "1"},
                "description": "Launch Pixel 7 <-> Zoe Rome loopback USB sync (:8774).",
            },
            ["app:zoe-phone"],
        ),
        (
            {
                "target_id": "browser-rome",
                "id": "browser-rome",
                "category": "workstream_app",
                "title": "Browser Rome Desktop Relay (127.0.0.1:8774)",
                "sister": "gemma",
                "workdir": "/home/cowboy",
                "requires_ptyxis": False,
                "command": [py_exe, "-B", "/home/cowboy/zoe_gem_desktop.py", "--port", "8774"],
                "env": {"PYTHONDONTWRITEBYTECODE": "1"},
                "description": "Launch local Browser Rome desktop relay on 127.0.0.1:8774.",
            },
            ["app:browser-rome", "rome"],
        ),
        (
            {
                "target_id": "pixel-phone",
                "id": "pixel-phone",
                "category": "workstream_app",
                "title": "Pixel 7 Phone App Tunnel (:8774)",
                "sister": "gemma",
                "workdir": "/home/cowboy",
                "requires_ptyxis": False,
                "command": ["/home/cowboy/zoe-phone", "--port", "8774"],
                "env": {"PYTHONDONTWRITEBYTECODE": "1"},
                "description": "Open Pixel 7 USB tunnel to local Rome port 8774.",
            },
            ["app:pixel-phone"],
        ),
        (
            {
                "target_id": "neuro-suite",
                "id": "neuro-suite",
                "category": "workstream_app",
                "title": "neuro_suite Non-Invasive CLI/Workbench (Bytecode-Suppressed)",
                "sister": "mono",
                "workdir": "/home/cowboy/medical_research/real_tools/neuro_suite",
                "requires_ptyxis": False,
                "command": [
                    py_exe,
                    "-B",
                    "/home/cowboy/medical_research/real_tools/neuro_suite/cli.py",
                ],
                "env": {"PYTHONDONTWRITEBYTECODE": "1"},
                "description": "Launch neuro_suite strictly with Python -B and PYTHONDONTWRITEBYTECODE=1.",
            },
            ["app:neuro-suite", "neuro_suite"],
        ),
    ]
    for app_spec, app_aliases in app_specs:
        _register(app_spec, app_aliases)

    # 3. All 10 GitHub Pages Offline Checkouts
    for repo in GITHUB_PAGES_REPOS:
        slug = repo["slug"]
        tid = f"page:{slug}" if slug in lookup else slug
        entry_abs = repo["primary_entry"]
        spec = {
            "target_id": tid,
            "id": tid,
            "slug": slug,
            "category": "github_page",
            "title": repo["title"],
            "sister": repo["sister"],
            "workdir": repo["local_path"],
            "local_path": repo["local_path"],
            "entry_html": entry_abs,
            "pages_url": repo["pages_url"],
            "requires_ptyxis": False,
            "command": ["xdg-open", entry_abs],
            "env": {"PYTHONDONTWRITEBYTECODE": "1"},
            "description": f"Open local offline checkout of {repo['title']} ({entry_abs}).",
        }
        _register(spec, [slug, f"page:{slug}", f"ghpage:{slug}"])

    # 4. All 4 Artline HTML Studios
    for studio in ARTLINE_STUDIOS:
        html_path = studio["local_path"]
        stem = Path(html_path).stem
        short_slug = studio["slug"]
        spec = {
            "target_id": stem,
            "id": stem,
            "slug": short_slug,
            "category": "artline_studio",
            "title": studio["title"],
            "sister": studio["sister"],
            "workdir": "/home/cowboy",
            "local_path": html_path,
            "requires_ptyxis": False,
            "command": ["xdg-open", html_path],
            "env": {"PYTHONDONTWRITEBYTECODE": "1"},
            "description": f"Open local Artline studio {stem}.html.",
        }
        _register(
            spec,
            [
                stem.lower(),
                f"artline:{stem}",
                f"artline:{stem.lower()}",
                f"artline-{short_slug}",
                short_slug,
                html_path,
            ],
        )

    return targets, lookup


def list_launch_targets() -> dict[str, Any]:
    """Return structured launch target catalog with constitutional metadata."""
    targets, _ = build_launch_catalog()
    return {
        "count": len(targets),
        "targets": targets,
        "constitutional_metadata": get_constitutional_metadata(read_only=True, external_actions=0),
    }


def validate_target_id(target_id: Any) -> str:
    """Validate target_id type and reject shell metacharacters."""
    if not isinstance(target_id, str) or not target_id.strip():
        raise LaunchValidationError("target_id must be a non-empty string")
    cleaned = target_id.strip()
    if len(cleaned) > 256 or _FORBIDDEN_META_RE.search(cleaned):
        raise LaunchValidationError(f"Unsafe or malformed target_id rejected: {cleaned!r}")
    return cleaned


def validate_workdir(workdir: str | None) -> str | None:
    """Validate optional workdir without creating or mutating directories."""
    if workdir is None:
        return None
    if not isinstance(workdir, str) or not workdir.strip():
        raise LaunchValidationError("workdir must be a non-empty string when provided")
    if "\x00" in workdir or "\n" in workdir or "\r" in workdir:
        raise LaunchValidationError("Unsafe characters in workdir")
    return workdir.strip()


def execute_launch(
    target_id: Any,
    *,
    dry_run: bool = True,
    workdir: str | None = None,
) -> dict[str, Any]:
    """Plan or execute a safe shell-free local launch."""
    cleaned_id = validate_target_id(target_id)
    cleaned_wd = validate_workdir(workdir)
    _, lookup = build_launch_catalog()

    spec = lookup.get(cleaned_id)
    if spec is None:
        raise UnknownLaunchTargetError(f"Unknown launch target: {cleaned_id!r}")

    eff_workdir = cleaned_wd if cleaned_wd is not None else str(spec["workdir"])
    cmd = list(spec["command"])
    if spec["category"] == "room" and "--workdir" in cmd:
        idx = cmd.index("--workdir")
        if idx + 1 < len(cmd):
            cmd[idx + 1] = eff_workdir

    env_overrides = dict(spec.get("env") or {"PYTHONDONTWRITEBYTECODE": "1"})
    meta = get_constitutional_metadata(read_only=True, external_actions=0)

    if dry_run:
        return {
            "ok": True,
            "dry_run": True,
            "spawned": False,
            "target_id": spec["target_id"],
            "requested_target_id": cleaned_id,
            "category": spec["category"],
            "title": spec["title"],
            "sister": spec["sister"],
            "workdir": eff_workdir,
            "command": cmd,
            "env": env_overrides,
            "constitutional_metadata": meta,
        }

    # Non-dry-run preflight checks (never raise uncaught FileNotFoundError)
    if spec.get("requires_ptyxis") and not shutil.which("ptyxis"):
        return {
            "ok": False,
            "dry_run": False,
            "spawned": False,
            "target_id": spec["target_id"],
            "category": spec["category"],
            "workdir": eff_workdir,
            "command": cmd,
            "error": "ptyxis binary not found on PATH; cannot open graphical terminal room.",
            "constitutional_metadata": meta,
        }

    exe = cmd[0]
    exe_resolved = exe if (os.path.isabs(exe) and os.access(exe, os.X_OK)) else shutil.which(exe)
    if not exe_resolved:
        return {
            "ok": False,
            "dry_run": False,
            "spawned": False,
            "target_id": spec["target_id"],
            "category": spec["category"],
            "workdir": eff_workdir,
            "command": cmd,
            "error": f"Executable not found or not executable: {exe}",
            "constitutional_metadata": meta,
        }

    wd_path = Path(eff_workdir)
    if not wd_path.is_dir():
        return {
            "ok": False,
            "dry_run": False,
            "spawned": False,
            "target_id": spec["target_id"],
            "category": spec["category"],
            "workdir": eff_workdir,
            "command": cmd,
            "error": f"Working directory does not exist: {eff_workdir}",
            "constitutional_metadata": meta,
        }

    proc_env = os.environ.copy()
    proc_env.update(env_overrides)
    proc_env["PYTHONDONTWRITEBYTECODE"] = "1"

    try:
        proc = subprocess.Popen(
            [exe_resolved, *cmd[1:]],
            cwd=str(wd_path),
            env=proc_env,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            start_new_session=True,
        )
    except OSError as exc:
        return {
            "ok": False,
            "dry_run": False,
            "spawned": False,
            "target_id": spec["target_id"],
            "category": spec["category"],
            "workdir": eff_workdir,
            "command": cmd,
            "error": str(exc),
            "constitutional_metadata": meta,
        }

    return {
        "ok": True,
        "dry_run": False,
        "spawned": True,
        "pid": proc.pid,
        "target_id": spec["target_id"],
        "category": spec["category"],
        "title": spec["title"],
        "workdir": eff_workdir,
        "command": cmd,
        "env": env_overrides,
        "constitutional_metadata": meta,
    }


__all__ = [
    "LaunchValidationError",
    "UnknownLaunchTargetError",
    "build_launch_catalog",
    "execute_launch",
    "list_launch_targets",
    "validate_target_id",
    "validate_workdir",
]
