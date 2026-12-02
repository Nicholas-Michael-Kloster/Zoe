"""Application entrypoint, display-server guard, and offscreen capture for Neuro-Suite GUI."""

from __future__ import annotations

import argparse
import os
import re
import sys
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from neuro_suite.builds.migraine_shield import detect_display_server
from neuro_suite.core.formatting import build_json_envelope, dumps_json, strip_em_dashes
from neuro_suite.core.validation import ValidationError, validate_nonempty_str
from neuro_suite.gui.tabs import resolve_tab_slug
from neuro_suite.gui.themes import parse_theme_mode

_SIZE_RE = re.compile(r"^\s*(\d+)\s*[xX]\s*(\d+)\s*$")


def parse_window_size(raw: str) -> tuple[int, int]:
    """Parse WxH window size string and enforce safe desktop dimensions."""
    if not isinstance(raw, str):
        raise ValidationError(f"Window size must be a string, got {type(raw).__name__}.")
    m = _SIZE_RE.match(raw)
    if not m:
        raise ValidationError(
            f"Invalid window size {raw!r}. Expected WxH format such as 1440x900 or 1280x800."
        )
    width = int(m.group(1))
    height = int(m.group(2))
    if width < 1024 or height < 680 or width > 8192 or height > 8192:
        raise ValidationError(
            f"Window size {width}x{height} out of supported range (1024x680 .. 8192x8192)."
        )
    return width, height


def add_gui_arguments(parser: argparse.ArgumentParser) -> argparse.ArgumentParser:
    """Attach standard Neuro-Suite GUI workbench arguments to an ArgumentParser."""
    parser.add_argument(
        "--theme",
        choices=("dark", "fl41", "dark_observatory", "fl41_rose_amber"),
        default="dark",
        help="Initial visual theme: dark (default) or fl41 (warm rose-amber).",
    )
    parser.add_argument(
        "--tab",
        default="zoe",
        help="Initial tab slug or subcommand (e.g. zoe, gemma, trials, shield).",
    )
    parser.add_argument(
        "--dry-run-shield",
        dest="dry_run_shield",
        action="store_true",
        help="Force dry-run mode on Lumen Migraine Shield (never mutate desktop state).",
    )
    parser.add_argument(
        "--screenshot-dir",
        dest="screenshot_dir",
        default=None,
        help="Capture PNG screenshots and layout_audit.json for all 9 tabs, then exit.",
    )
    parser.add_argument(
        "--size",
        default="1440x900",
        help="Initial window dimensions WxH (e.g. 1440x900 or 1280x800).",
    )
    return parser


def build_gui_parser() -> argparse.ArgumentParser:
    """Build standalone ArgumentParser for neuro_workbench.py and launch_workbench()."""
    parser = argparse.ArgumentParser(
        prog="neuro-workbench",
        description=(
            "Neuro-Suite Dark-Observatory PyQt6 Desktop Workbench "
            "(open research tooling; NOT medical advice)."
        ),
    )
    return add_gui_arguments(parser)


def _validate_screenshot_dir(raw: str | Path | None) -> Path | None:
    if raw is None:
        return None
    if isinstance(raw, str):
        cleaned = validate_nonempty_str(raw, name="screenshot-dir")
        target = Path(cleaned)
    else:
        if not str(raw).strip():
            raise ValidationError("screenshot-dir must not be empty.")
        target = raw
    if target.exists() and not target.is_dir():
        raise ValidationError(
            f"screenshot-dir points to an existing non-directory path: {target}"
        )
    return target


def launch_workbench(
    argv: Sequence[str] | None = None,
    *,
    dry_run_shield: bool | None = None,
    offscreen_capture_dir: Path | None = None,
) -> int:
    """Validate flags, check display server, and launch the PyQt6 Desktop Workbench."""
    parser = build_gui_parser()
    try:
        args = parser.parse_args(list(argv) if argv is not None else [])
    except SystemExit as exc:
        code = exc.code
        if code is None:
            return 0
        return int(code) if isinstance(code, int) else 2

    theme_mode = parse_theme_mode(str(args.theme))
    tab_slug = resolve_tab_slug(str(args.tab))
    width, height = parse_window_size(str(args.size))
    capture_dir = (
        _validate_screenshot_dir(offscreen_capture_dir)
        if offscreen_capture_dir is not None
        else _validate_screenshot_dir(args.screenshot_dir)
    )

    disp_info = detect_display_server()
    if not disp_info["has_display"]:
        sys.stderr.write(
            strip_em_dashes(
                "Error: No X11, Wayland, or offscreen Qt display server detected "
                "(DISPLAY, WAYLAND_DISPLAY, and QT_QPA_PLATFORM are unset).\n"
            )
        )
        return 1

    rec_platform = disp_info.get("recommended_qt_platform")
    if rec_platform and not os.environ.get("QT_QPA_PLATFORM"):
        os.environ["QT_QPA_PLATFORM"] = str(rec_platform)

    effective_dry_run = (
        bool(dry_run_shield)
        if dry_run_shield is not None
        else (
            bool(args.dry_run_shield)
            or str(disp_info.get("session_type", "")).startswith("qt-")
        )
    )

    from PyQt6.QtWidgets import QApplication

    from neuro_suite.gui.main_window import NeuroWorkbenchWindow, audit_window_layout

    inst = QApplication.instance()
    app = inst if isinstance(inst, QApplication) else QApplication(["neuro-workbench"])

    window = NeuroWorkbenchWindow(
        theme=theme_mode,
        initial_tab=tab_slug,
        dry_run_shield=effective_dry_run,
    )
    window.resize(width, height)
    window.show()
    app.processEvents()

    if capture_dir is not None:
        try:
            capture_dir.mkdir(parents=True, exist_ok=True)
            tab_audits: dict[str, Any] = {}
            all_ok = True
            for slug in window.all_tab_slugs():
                window.switch_tab(slug)
                app.processEvents()
                app.processEvents()
                pixmap = window.grab()
                png_path = capture_dir / f"{slug}.png"
                saved = pixmap.save(str(png_path), "PNG")
                audit = audit_window_layout(window)
                audit["png_path"] = str(png_path)
                audit["png_saved"] = bool(saved)
                audit["png_size"] = [pixmap.width(), pixmap.height()]
                tab_audits[slug] = audit
                if not audit["ok"] or not saved:
                    all_ok = False

            envelope = build_json_envelope(
                source="neuro_suite.gui.offscreen_audit",
                payload={
                    "theme": theme_mode.value,
                    "requested_size": [width, height],
                    "dry_run_shield": effective_dry_run,
                    "all_ok": all_ok,
                    "tabs": tab_audits,
                },
            )
            audit_file = capture_dir / "layout_audit.json"
            audit_file.write_text(dumps_json(envelope) + "\n", encoding="utf-8")
            return 0 if all_ok else 1
        finally:
            window.cleanup()
            window.close()
            app.processEvents()

    try:
        return int(app.exec())
    finally:
        window.cleanup()
        window.close()


__all__ = [
    "add_gui_arguments",
    "build_gui_parser",
    "launch_workbench",
    "parse_window_size",
]
