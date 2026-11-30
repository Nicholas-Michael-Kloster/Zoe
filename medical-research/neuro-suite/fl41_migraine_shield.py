#!/usr/bin/env python3
"""
Real FL-41 Optical + Acoustic Migraine Shield (GNOME Wayland/X11 + PipeWire).

Thin backward-compatible standalone shim delegating to `neuro_suite.builds.migraine_shield`.
100% offline, zero telemetry, zero em dashes (U+2014).
Open personal workflow tooling only (NOT medical advice).
"""

from __future__ import annotations

import sys
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from neuro_suite.builds import migraine_shield as _impl
from neuro_suite.builds.migraine_shield import (
    GNOME_COLOR_SCHEMA,
    LEVEL_PRESETS,
    AudioBackend,
    DisplayBackend,
    _run,
    detect_display_server,
    get_gnome_color_state,
    get_sink_volume,
    render_systemd_unit,
    set_sink_volume,
)

_DEFAULT_STATE_FILE = _impl.STATE_FILE
_DEFAULT_PID_FILE = _impl.PID_FILE

STATE_FILE = _DEFAULT_STATE_FILE
PID_FILE = _DEFAULT_PID_FILE


def _effective_state_file(
    state_file: Path | str | None,
    *,
    dry_run: bool,
) -> Path | str | None:
    if state_file is not None:
        return state_file
    if STATE_FILE != _DEFAULT_STATE_FILE:
        return STATE_FILE
    if dry_run:
        return None
    return STATE_FILE


def _effective_pid_file(
    pid_file: Path | str | None,
    *,
    dry_run: bool,
) -> Path | str | None:
    if pid_file is not None:
        return pid_file
    if PID_FILE != _DEFAULT_PID_FILE:
        return PID_FILE
    if dry_run:
        return None
    return PID_FILE


def apply_shield_on(
    level: str = "standard",
    max_vol: float | None = None,
    *,
    dry_run: bool = False,
    chime: bool = False,
    state_file: Path | str | None = None,
    pid_file: Path | str | None = None,
) -> dict[str, Any]:
    return _impl.apply_shield_on(
        level=level,
        max_vol=max_vol,
        dry_run=dry_run,
        chime=chime,
        state_file=_effective_state_file(state_file, dry_run=dry_run),
        pid_file=_effective_pid_file(pid_file, dry_run=dry_run),
    )


def apply_shield_off(
    *,
    dry_run: bool = False,
    chime: bool = False,
    state_file: Path | str | None = None,
    pid_file: Path | str | None = None,
) -> dict[str, Any]:
    return _impl.apply_shield_off(
        dry_run=dry_run,
        chime=chime,
        state_file=_effective_state_file(state_file, dry_run=dry_run),
        pid_file=_effective_pid_file(pid_file, dry_run=dry_run),
    )


def get_status(
    *,
    dry_run: bool = False,
    state_file: Path | str | None = None,
    pid_file: Path | str | None = None,
) -> dict[str, Any]:
    return _impl.get_status(
        dry_run=dry_run,
        state_file=_effective_state_file(state_file, dry_run=dry_run),
        pid_file=_effective_pid_file(pid_file, dry_run=dry_run),
    )


def run_daemon(
    level: str = "standard",
    max_vol: float | None = None,
    *,
    dry_run: bool = False,
    chime: bool = False,
    state_file: Path | str | None = None,
    pid_file: Path | str | None = None,
    poll_interval: float = 0.5,
) -> dict[str, Any]:
    return _impl.run_daemon(
        level=level,
        max_vol=max_vol,
        dry_run=dry_run,
        chime=chime,
        state_file=_effective_state_file(state_file, dry_run=dry_run),
        pid_file=_effective_pid_file(pid_file, dry_run=dry_run),
        poll_interval=poll_interval,
    )


def stop_daemon(
    *,
    pid_file: Path | str | None = None,
    dry_run: bool = False,
    state_file: Path | str | None = None,
    timeout_s: float = 5.0,
) -> dict[str, Any]:
    return _impl.stop_daemon(
        pid_file=_effective_pid_file(pid_file, dry_run=dry_run),
        dry_run=dry_run,
        state_file=_effective_state_file(state_file, dry_run=dry_run),
        timeout_s=timeout_s,
    )


def launch_gui(
    level: str = "standard",
    max_vol: float | None = None,
    *,
    dry_run: bool = False,
    state_file: Path | str | None = None,
    pid_file: Path | str | None = None,
) -> int:
    return _impl.launch_gui(
        level=level,
        max_vol=max_vol,
        dry_run=dry_run,
        state_file=_effective_state_file(state_file, dry_run=dry_run),
        pid_file=_effective_pid_file(pid_file, dry_run=dry_run),
    )


def main(argv: Sequence[str] | None = None) -> int:
    """Run standalone FL-41 Optical + Acoustic Migraine Shield CLI."""
    raw = list(argv) if argv is not None else sys.argv[1:]
    if STATE_FILE != _DEFAULT_STATE_FILE and not any(
        a == "--state-file" or a.startswith("--state-file=") for a in raw
    ):
        raw = [*raw, "--state-file", str(STATE_FILE)]
    if PID_FILE != _DEFAULT_PID_FILE and not any(
        a == "--pid-file" or a.startswith("--pid-file=") for a in raw
    ):
        raw = [*raw, "--pid-file", str(PID_FILE)]
    return _impl.main(raw)


__all__ = [
    "STATE_FILE",
    "PID_FILE",
    "GNOME_COLOR_SCHEMA",
    "LEVEL_PRESETS",
    "DisplayBackend",
    "AudioBackend",
    "detect_display_server",
    "_run",
    "get_gnome_color_state",
    "get_sink_volume",
    "set_sink_volume",
    "apply_shield_on",
    "apply_shield_off",
    "get_status",
    "run_daemon",
    "stop_daemon",
    "render_systemd_unit",
    "launch_gui",
    "main",
]

if __name__ == "__main__":
    raise SystemExit(main())
