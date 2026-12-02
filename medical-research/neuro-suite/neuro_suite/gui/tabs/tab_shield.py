"""Tab 8 (Lumen -1,0): FL-41 Optical + Acoustic Migraine Shield OS Daemon."""

from __future__ import annotations

import os
import re
from pathlib import Path
from typing import Any

from PyQt6.QtCore import QRectF, Qt
from PyQt6.QtGui import QColor, QFont, QPaintEvent, QPainter, QPen
from PyQt6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QFileDialog,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QProgressBar,
    QPushButton,
    QSizePolicy,
    QSlider,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from neuro_suite.builds.migraine_shield import (
    LEVEL_PRESETS,
    apply_shield_off,
    apply_shield_on,
    detect_display_server,
    get_gnome_color_state,
    get_sink_volume,
    get_status,
    render_systemd_unit,
    validate_level,
    validate_max_vol,
)
from neuro_suite.core.formatting import clean_str
from neuro_suite.core.validation import ValidationError
from neuro_suite.gui.tabs.base import BaseSisterTab
from neuro_suite.gui.themes import SISTER_COLORS, ThemeMode, get_palette_tokens
from neuro_suite.gui.widgets import JsonMarkdownExportBar, StatusBadge, make_card
from neuro_suite.gui.workers import (
    CancellationToken,
    ProgressCallback,
    WorkerHandle,
    run_in_thread,
)

_HEADLESS_PLATFORMS = frozenset({"offscreen", "minimal", "minimalegl", "vnc", "linuxfb"})


def _is_headless_platform() -> bool:
    return os.environ.get("QT_QPA_PLATFORM", "").strip().lower() in _HEADLESS_PLATFORMS


class FL41SwatchPreview(QFrame):
    """Inline calibrated FL-41 rose-amber optical notch preview panel."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("lumen_swatch_preview")
        self._alpha: int = int(LEVEL_PRESETS["standard"]["overlay_alpha"])
        self._temp_k: int = int(LEVEL_PRESETS["standard"]["temp"])
        self._vol_pct: int = int(round(float(LEVEL_PRESETS["standard"]["max_vol"]) * 100))
        self._active: bool = False
        self._dry_run: bool = True
        self._theme: ThemeMode = ThemeMode.DARK_OBSERVATORY
        self.setMinimumSize(250, 145)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)

    def set_parameters(
        self,
        *,
        alpha: int,
        temp_k: int,
        vol_pct: int,
        active: bool,
        dry_run: bool,
    ) -> None:
        self._alpha = max(0, min(115, int(alpha)))
        self._temp_k = int(temp_k)
        self._vol_pct = max(5, min(100, int(vol_pct)))
        self._active = bool(active)
        self._dry_run = bool(dry_run)
        self.update()

    def apply_theme(self, mode: ThemeMode) -> None:
        self._theme = mode
        self.update()

    def paintEvent(self, a0: QPaintEvent | None) -> None:
        _ = a0
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)

        t = get_palette_tokens(self._theme)
        rect = QRectF(1.0, 1.0, float(self.width() - 2), float(self.height() - 2))

        painter.setPen(QPen(QColor(t["border_subtle"]), 1.2))
        painter.setBrush(QColor(t["bg_input"]))
        painter.drawRoundedRect(rect, 8.0, 8.0)

        # Calibrated FL-41 rose-amber optical notch wash (480-520 nm attenuation preview)
        wash_alpha = max(18, min(160, int(self._alpha * 1.45)))
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(228, 128, 124, wash_alpha))
        painter.drawRoundedRect(rect.adjusted(3.0, 3.0, -3.0, -3.0), 6.0, 6.0)

        title_font = QFont(self.font())
        title_font.setPointSize(10)
        title_font.setBold(True)
        painter.setFont(title_font)
        painter.setPen(QColor(t["text_primary"]))

        state_word = "ACTIVE" if self._active else "STANDBY"
        mode_word = "DRY-RUN" if self._dry_run else "LIVE"
        painter.drawText(
            rect.adjusted(12.0, 12.0, -12.0, -12.0),
            Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignLeft,
            f"FL-41 Optical + Acoustic Preview [{state_word} | {mode_word}]",
        )

        body_font = QFont(self.font())
        body_font.setPointSize(9)
        painter.setFont(body_font)
        painter.setPen(QColor(t["text_secondary"]))
        pct_notch = int(round(self._alpha / 255.0 * 100.0))
        painter.drawText(
            rect.adjusted(12.0, 42.0, -12.0, -12.0),
            Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignLeft,
            f"Night Light Target: {self._temp_k}K\n"
            f"Rose-Amber Overlay Alpha: {self._alpha}/255 ({pct_notch}%)\n"
            f"PipeWire Audio Ceiling: {self._vol_pct}%",
        )
        painter.end()


class ShieldTab(BaseSisterTab):
    """Build 8 (Lumen -1,0): Offline FL-41 optical + PipeWire acoustic migraine shield tab."""

    build_id: int = 8
    sister: str = "Lumen"
    slug: str = "lumen"
    coords: tuple[int, int] = (-1, 0)
    subcommand: str = "shield"
    title: str = "FL-41 Optical + Acoustic Migraine Shield OS Daemon"

    def __init__(
        self,
        *,
        dry_run_shield: bool = False,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(dry_run_shield=dry_run_shield, parent=parent)
        self._theme: ThemeMode = ThemeMode.DARK_OBSERVATORY
        self._active_handle: WorkerHandle | None = None
        self._last_result: dict[str, Any] | None = None

        self._session_shield_active: bool = False
        self._session_state_file: str | None = None
        self._session_pid_file: str | None = None
        self._session_dry_run: bool = bool(dry_run_shield or _is_headless_platform())
        self._pending_apply: tuple[bool, str | None, str | None] | None = None

        root = QVBoxLayout(self)
        root.setContentsMargins(14, 12, 14, 12)
        root.setSpacing(10)

        header_card, header_layout = make_card(
            "Build #8 - Lumen (-1,0): FL-41 Optical + Acoustic Migraine Shield",
            self,
        )
        top_row = QHBoxLayout()
        top_row.setContentsMargins(0, 0, 0, 0)
        top_row.setSpacing(8)

        accent = SISTER_COLORS["lumen"]["accent"]
        self._sister_badge = StatusBadge(
            "Lumen (-1,0) | pearl",
            "custom",
            custom_hex=accent,
            parent=header_card,
        )
        top_row.addWidget(self._sister_badge)

        self._state_badge = StatusBadge("Shield: Inactive", "neutral", parent=header_card)
        top_row.addWidget(self._state_badge)

        forced_dry = bool(self.dry_run_shield or _is_headless_platform())
        self._mode_badge = StatusBadge(
            "Mode: Dry-Run Isolated" if forced_dry else "Mode: Ready",
            "info" if forced_dry else "neutral",
            parent=header_card,
        )
        top_row.addWidget(self._mode_badge)

        top_row.addStretch(1)
        header_layout.addLayout(top_row)

        intro_lbl = QLabel(
            "100% local GNOME Night Light warm color temperature + calibrated FL-41 rose-amber "
            "optical notch + PipeWire volume ceiling for photophobia and phonophobia comfort. "
            "Personal workflow comfort utility only; NOT medical advice.",
            header_card,
        )
        intro_lbl.setWordWrap(True)
        intro_lbl.setProperty("secondary", True)
        header_layout.addWidget(intro_lbl)
        root.addWidget(header_card)

        ctrl_row = QHBoxLayout()
        ctrl_row.setContentsMargins(0, 0, 0, 0)
        ctrl_row.setSpacing(10)

        preset_card, preset_layout = make_card("Attenuation Presets & Optical / Acoustic Sliders", self)
        p_grid = QGridLayout()
        p_grid.setContentsMargins(0, 0, 0, 0)
        p_grid.setHorizontalSpacing(10)
        p_grid.setVerticalSpacing(8)

        p_grid.addWidget(QLabel("Shield Preset:", preset_card), 0, 0)
        self.preset_combo = QComboBox(preset_card)
        self.preset_combo.setObjectName("lumen_preset_combo")
        self.preset_combo.addItem("Mild (2900K | Alpha 32 | Cap 55%)", "mild")
        self.preset_combo.addItem("Standard (2350K | Alpha 54 | Cap 45%)", "standard")
        self.preset_combo.addItem("Deep (1850K | Alpha 78 | Cap 35%)", "deep")
        self.preset_combo.setCurrentIndex(1)
        self.preset_combo.currentIndexChanged.connect(self._on_preset_changed)
        p_grid.addWidget(self.preset_combo, 0, 1)

        self.tint_label = QLabel(
            "FL-41 Optical Notch Alpha: 54 / 255 (21%)",
            preset_card,
        )
        self.tint_label.setObjectName("lumen_tint_label")
        self.tint_label.setWordWrap(True)
        p_grid.addWidget(self.tint_label, 1, 0, 1, 2)

        self.tint_slider = QSlider(Qt.Orientation.Horizontal, preset_card)
        self.tint_slider.setObjectName("lumen_alpha_slider")
        self.alpha_slider = self.tint_slider
        self.tint_slider.setRange(0, 95)
        self.tint_slider.setValue(int(LEVEL_PRESETS["standard"]["overlay_alpha"]))
        self.tint_slider.valueChanged.connect(self._on_sliders_changed)
        p_grid.addWidget(self.tint_slider, 2, 0, 1, 2)

        self.vol_label = QLabel(
            "PipeWire Acoustic Volume Ceiling: 45% (0.45)",
            preset_card,
        )
        self.vol_label.setObjectName("lumen_vol_label")
        self.vol_label.setWordWrap(True)
        p_grid.addWidget(self.vol_label, 3, 0, 1, 2)

        self.vol_slider = QSlider(Qt.Orientation.Horizontal, preset_card)
        self.vol_slider.setObjectName("lumen_vol_slider")
        self.vol_slider.setRange(5, 100)
        self.vol_slider.setValue(int(round(float(LEVEL_PRESETS["standard"]["max_vol"]) * 100)))
        self.vol_slider.valueChanged.connect(self._on_sliders_changed)
        p_grid.addWidget(self.vol_slider, 4, 0, 1, 2)

        cb_row = QHBoxLayout()
        cb_row.setContentsMargins(0, 2, 0, 0)
        cb_row.setSpacing(14)

        self.dry_run_checkbox = QCheckBox("Dry-Run Isolation", preset_card)
        self.dry_run_checkbox.setObjectName("lumen_dry_run_checkbox")
        self.dry_run_checkbox.setChecked(forced_dry)
        if forced_dry:
            self.dry_run_checkbox.setEnabled(False)
            self.dry_run_checkbox.setToolTip(
                "Locked to Dry-Run mode via --dry-run-shield or headless offscreen display"
            )
        self.dry_run_checkbox.toggled.connect(self._on_sliders_changed)
        cb_row.addWidget(self.dry_run_checkbox)

        self.chime_checkbox = QCheckBox("Play Gentle Chime", preset_card)
        self.chime_checkbox.setObjectName("lumen_chime_checkbox")
        cb_row.addWidget(self.chime_checkbox)
        cb_row.addStretch(1)
        p_grid.addLayout(cb_row, 5, 0, 1, 2)

        p_grid.setColumnStretch(1, 1)
        preset_layout.addLayout(p_grid)
        ctrl_row.addWidget(preset_card, 6)

        swatch_card, swatch_layout = make_card("Live FL-41 Rose-Amber Calibration", self)
        self.swatch_preview = FL41SwatchPreview(swatch_card)
        swatch_layout.addWidget(self.swatch_preview, 1)
        ctrl_row.addWidget(swatch_card, 5)

        root.addLayout(ctrl_row)

        state_card, state_layout = make_card("Shield State Paths & Daemon Controls", self)
        s_grid = QGridLayout()
        s_grid.setContentsMargins(0, 0, 0, 0)
        s_grid.setHorizontalSpacing(10)
        s_grid.setVerticalSpacing(8)

        s_grid.addWidget(QLabel("State File:", state_card), 0, 0)
        self.state_path_input = QLineEdit(state_card)
        self.state_path_input.setObjectName("lumen_state_path")
        self.state_path_input.setPlaceholderText(
            "Optional state JSON override (blank uses <dry-run:memory> in dry-run)"
        )
        s_grid.addWidget(self.state_path_input, 0, 1)

        s_grid.addWidget(QLabel("PID File:", state_card), 0, 2)
        self.pid_path_input = QLineEdit(state_card)
        self.pid_path_input.setObjectName("lumen_pid_path")
        self.pid_path_input.setPlaceholderText("Optional daemon PID lockfile override")
        s_grid.addWidget(self.pid_path_input, 0, 3)

        s_grid.setColumnStretch(1, 1)
        s_grid.setColumnStretch(3, 1)
        state_layout.addLayout(s_grid)

        action_row = QHBoxLayout()
        action_row.setContentsMargins(0, 4, 0, 0)
        action_row.setSpacing(8)

        self.apply_btn = QPushButton("Apply Shield", state_card)
        self.apply_btn.setObjectName("lumen_apply_btn")
        self.apply_btn.setProperty("primary", True)
        self.apply_btn.clicked.connect(self._on_apply_clicked)
        action_row.addWidget(self.apply_btn)

        self.restore_btn = QPushButton("Restore / Off", state_card)
        self.restore_btn.setObjectName("lumen_restore_btn")
        self.restore_btn.setProperty("danger", True)
        self.restore_btn.clicked.connect(self._on_restore_clicked)
        action_row.addWidget(self.restore_btn)

        self.status_btn = QPushButton("Refresh Status", state_card)
        self.status_btn.setObjectName("lumen_status_btn")
        self.status_btn.clicked.connect(self._on_status_clicked)
        action_row.addWidget(self.status_btn)

        self.systemd_btn = QPushButton("Systemd Unit", state_card)
        self.systemd_btn.setObjectName("lumen_systemd_btn")
        self.systemd_btn.clicked.connect(self._on_systemd_clicked)
        action_row.addWidget(self.systemd_btn)

        action_row.addStretch(1)
        state_layout.addLayout(action_row)

        self.progress_bar = QProgressBar(state_card)
        self.progress_bar.setObjectName("lumen_progress_bar")
        self.progress_bar.setRange(0, 100)
        self.progress_bar.setValue(0)
        self.progress_bar.setVisible(False)
        state_layout.addWidget(self.progress_bar)

        init_mode_note = "dry-run isolated" if forced_dry else "ready"
        self.status_label = QLabel(
            f"Shield inactive ({init_mode_note}). Select a preset or adjust sliders and click Apply Shield.",
            state_card,
        )
        self.status_label.setObjectName("lumen_status_label")
        self.status_label.setWordWrap(True)
        self.status_label.setProperty("secondary", True)
        state_layout.addWidget(self.status_label)

        self.hardware_label = QLabel("", state_card)
        self.hardware_label.setObjectName("lumen_hardware_label")
        self.hardware_label.setWordWrap(True)
        self.hardware_label.setProperty("secondary", True)
        state_layout.addWidget(self.hardware_label)
        root.addWidget(state_card)

        out_card, out_layout = make_card("Shield Telemetry & Systemd Service Inspector", self)
        self.detail_view = QTextEdit(out_card)
        self.detail_view.setObjectName("lumen_detail_view")
        self.detail_view.setReadOnly(True)
        self.detail_view.setMinimumHeight(165)
        self.detail_view.setPlainText(
            "FL-41 Optical + Acoustic Migraine Shield Status: INACTIVE\n"
            f"Dry-Run Isolation: {forced_dry}\n"
            "Presets:\n"
            "  - mild: 2900K Night Light | Overlay Alpha 32 | Max Volume 55%\n"
            "  - standard: 2350K Night Light | Overlay Alpha 54 | Max Volume 45%\n"
            "  - deep: 1850K Night Light | Overlay Alpha 78 | Max Volume 35%\n"
            "Boundary: advisory_only=True | clinical_action_authorized=False | sentience_claimed=False"
        )
        out_layout.addWidget(self.detail_view)

        exp_row = QHBoxLayout()
        exp_row.setContentsMargins(0, 4, 0, 0)
        exp_row.setSpacing(8)
        exp_row.addWidget(QLabel("JSON Path:", out_card))
        self.out_json_input = QLineEdit(out_card)
        self.out_json_input.setObjectName("lumen_out_json_input")
        self.out_json_input.setPlaceholderText("Optional JSON status envelope export path")
        exp_row.addWidget(self.out_json_input, 1)
        self.export_json_btn = QPushButton("Export JSON", out_card)
        self.export_json_btn.setObjectName("lumen_export_json_btn")
        self.export_json_btn.clicked.connect(self._on_export_json)
        exp_row.addWidget(self.export_json_btn)
        out_layout.addLayout(exp_row)

        gov_lbl = QLabel(
            "Governance: advisory_only=True | clinical_action_authorized=False | sentience_claimed=False",
            out_card,
        )
        gov_lbl.setWordWrap(True)
        gov_lbl.setProperty("muted", True)
        out_layout.addWidget(gov_lbl)
        root.addWidget(out_card, 1)

        self._last_hardware_snapshot: tuple[Any, Any, Any] = self._read_live_hardware_snapshot()
        self._update_hardware_label(*self._last_hardware_snapshot, dry_run=forced_dry)
        self._sync_swatch()

    def apply_theme(self, mode: ThemeMode) -> None:
        self._theme = mode
        self._sister_badge.apply_theme(mode)
        self._state_badge.apply_theme(mode)
        self._mode_badge.apply_theme(mode)
        self.swatch_preview.apply_theme(mode)

    def _effective_dry_run(self) -> bool:
        return bool(
            self.dry_run_shield
            or _is_headless_platform()
            or self.dry_run_checkbox.isChecked()
        )

    def _selected_level(self) -> str:
        raw = str(self.preset_combo.currentData() or "standard").strip().lower()
        return validate_level(raw)

    def _on_preset_changed(self, _idx: int = 0) -> None:
        lvl = self._selected_level()
        preset = LEVEL_PRESETS[lvl]
        self.tint_slider.setValue(int(preset["overlay_alpha"]))
        self.vol_slider.setValue(int(round(float(preset["max_vol"]) * 100)))
        self._sync_swatch()

    def _on_sliders_changed(self, _val: Any = None) -> None:
        alpha = int(self.tint_slider.value())
        pct_notch = int(round(alpha / 255.0 * 100.0))
        self.tint_label.setText(f"FL-41 Optical Notch Alpha: {alpha} / 255 ({pct_notch}%)")

        vol_pct = int(self.vol_slider.value())
        self.vol_label.setText(
            f"PipeWire Acoustic Volume Ceiling: {vol_pct}% ({vol_pct / 100.0:.2f})"
        )
        eff_dry = self._effective_dry_run()
        self._mode_badge.set_status(
            "Mode: Dry-Run Isolated" if eff_dry else "Mode: Live Desktop",
            "info" if eff_dry else "warn",
        )
        self._update_hardware_label(*self._last_hardware_snapshot, dry_run=eff_dry)
        self._sync_swatch()

    @staticmethod
    def _read_live_hardware_snapshot() -> tuple[dict[str, Any], float | None, dict[str, Any]]:
        """Read-only inspection of GNOME Night Light, PipeWire sink, and display server."""
        try:
            live_gnome = get_gnome_color_state()
        except Exception:
            live_gnome = {}
        try:
            live_sink_vol = get_sink_volume()
        except Exception:
            live_sink_vol = None
        try:
            display_srv = detect_display_server()
        except Exception:
            display_srv = {}
        return live_gnome, live_sink_vol, display_srv

    def _update_hardware_label(
        self,
        live_gnome: Any,
        live_sink_volume: Any,
        display_server: Any,
        *,
        dry_run: bool,
    ) -> None:
        if isinstance(live_gnome, dict) and live_gnome:
            nl_enabled = clean_str(live_gnome.get("night-light-enabled", "unknown")) or "unknown"
            nl_temp_raw = clean_str(live_gnome.get("night-light-temperature", ""))
            nl_temp_clean = re.sub(r"^uint32\s+", "", nl_temp_raw).strip()
            nl_temp = f"{nl_temp_clean}K" if nl_temp_clean else "n/a"
            gnome_str = f"enabled={nl_enabled}, temp={nl_temp}"
        else:
            gnome_str = "unavailable"

        if isinstance(live_sink_volume, (int, float)):
            sink_pct = int(round(float(live_sink_volume) * 100.0))
            sink_str = f"{float(live_sink_volume):.2f} ({sink_pct}%)"
        else:
            sink_str = "unavailable"

        if isinstance(display_server, dict) and display_server:
            sess = clean_str(display_server.get("session_type", "unknown")) or "unknown"
            plat = clean_str(display_server.get("recommended_qt_platform", "") or "none")
            disp_str = f"{sess} (qt={plat})"
        else:
            disp_str = "unknown"

        mode_str = "dry-run" if dry_run else "live"
        self.hardware_label.setText(
            clean_str(
                f"Hardware Status [{mode_str}]: GNOME Night Light ({gnome_str}) | "
                f"PipeWire Sink: {sink_str} | Display: {disp_str}"
            )
        )

    def _sync_swatch(self) -> None:
        lvl = self._selected_level()
        temp_k = int(LEVEL_PRESETS[lvl]["temp"])
        self.swatch_preview.set_parameters(
            alpha=int(self.tint_slider.value()),
            temp_k=temp_k,
            vol_pct=int(self.vol_slider.value()),
            active=self._session_shield_active,
            dry_run=self._effective_dry_run(),
        )

    def _set_status(self, message: str, kind: str = "neutral", badge_text: str | None = None) -> None:
        cleaned = clean_str(message)
        self.status_label.setText(cleaned)
        if badge_text is not None:
            self._state_badge.set_status(badge_text, kind)
        elif kind == "ok":
            self._state_badge.set_status("Shield: Active", "ok")
        elif kind == "err":
            self._state_badge.set_status("Error", "err")
        elif kind == "info":
            self._state_badge.set_status("Working", "info")
        else:
            self._state_badge.set_status("Shield: Inactive", "neutral")

    def _set_busy(self, busy: bool) -> None:
        for btn in (self.apply_btn, self.restore_btn, self.status_btn, self.systemd_btn):
            btn.setEnabled(not busy)
        self.progress_bar.setVisible(busy)
        if busy:
            self.progress_bar.setRange(0, 0)
        else:
            self.progress_bar.setRange(0, 100)
            self.progress_bar.setValue(0)

    def _read_optional_path(self, line_edit: QLineEdit, label: str) -> str | None:
        raw = line_edit.text()
        if not raw.strip():
            return None
        if "\u2014" in raw:
            raise ValidationError(f"{label} must not contain U+2014 em dashes.")
        p = Path(raw.strip()).expanduser()
        if p.exists() and p.is_dir():
            raise ValidationError(f"{label} points to an existing directory: {p}")
        return str(p)

    def _run_shield_worker(
        self,
        *,
        label: str,
        task_fn: Any,
        on_done: Any,
        on_failed_hook: Any = None,
    ) -> None:
        if self._active_handle is not None and self._active_handle.is_running():
            return
        self._set_busy(True)
        self._set_status(f"{label}...", kind="info", badge_text="Working")

        def _on_failed(err: str) -> None:
            if on_failed_hook is not None:
                on_failed_hook()
            self._set_status(f"Shield error: {err}", kind="err")

        def _on_cancelled() -> None:
            self._set_status(f"{label} cancelled.", kind="warn", badge_text="Cancelled")

        def _on_finished() -> None:
            self._active_handle = None
            self._set_busy(False)

        self._active_handle = run_in_thread(
            task_fn,
            label=label,
            tracker=self.worker_tracker,
            parent=self,
            on_succeeded=on_done,
            on_failed=_on_failed,
            on_cancelled=_on_cancelled,
            on_finished=_on_finished,
        )

    def _on_apply_clicked(self) -> None:
        if self._active_handle is not None and self._active_handle.is_running():
            return
        try:
            lvl = self._selected_level()
            max_vol = validate_max_vol(round(int(self.vol_slider.value()) / 100.0, 2))
            state_opt = self._read_optional_path(self.state_path_input, "state_file")
            pid_opt = self._read_optional_path(self.pid_path_input, "pid_file")
        except ValidationError as exc:
            self._set_status(f"ValidationError: {exc}", kind="err")
            return

        eff_dry = self._effective_dry_run()
        chime = bool(self.chime_checkbox.isChecked())
        self._pending_apply = (eff_dry, state_opt, pid_opt)

        def _task(token: CancellationToken, progress_cb: ProgressCallback) -> dict[str, Any]:
            token.raise_if_cancelled()
            progress_cb(40, f"Applying FL-41 shield preset '{lvl}'...")
            res = apply_shield_on(
                lvl,
                max_vol,
                dry_run=eff_dry,
                chime=chime,
                state_file=state_opt,
                pid_file=pid_opt,
            )
            token.raise_if_cancelled()
            return res

        def _done(res: Any) -> None:
            self._pending_apply = None
            if not isinstance(res, dict):
                self._set_status("Error: Unexpected shield status payload.", kind="err")
                return
            self._last_result = res
            self._session_shield_active = True
            self._session_state_file = state_opt
            self._session_pid_file = pid_opt
            self._session_dry_run = eff_dry
            self._sync_swatch()
            self._render_status_detail(res)

            temp_k = res.get("target_temp_k", LEVEL_PRESETS[lvl]["temp"])
            vol_v = res.get("target_max_vol", max_vol)
            vol_pct = int(round(float(vol_v) * 100)) if isinstance(vol_v, (int, float)) else 45
            dry_tag = " [DRY-RUN]" if eff_dry else ""
            self._set_status(
                f"Shield ACTIVE: {lvl.upper()} ({temp_k}K | Max Vol {vol_pct}%){dry_tag}.",
                kind="ok",
                badge_text=f"ACTIVE ({temp_k}K)",
            )

        def _clear_pending() -> None:
            self._pending_apply = None

        self._run_shield_worker(
            label="Lumen Apply Shield",
            task_fn=_task,
            on_done=_done,
            on_failed_hook=_clear_pending,
        )

    def _on_restore_clicked(self) -> None:
        if self._active_handle is not None and self._active_handle.is_running():
            return
        try:
            state_opt = self._read_optional_path(self.state_path_input, "state_file")
            pid_opt = self._read_optional_path(self.pid_path_input, "pid_file")
        except ValidationError as exc:
            self._set_status(f"ValidationError: {exc}", kind="err")
            return

        if self._pending_apply is not None:
            pend_dry, pend_state, pend_pid = self._pending_apply
            eff_state = (
                state_opt
                if state_opt is not None
                else (pend_state if pend_state is not None else self._session_state_file)
            )
            eff_pid = (
                pid_opt
                if pid_opt is not None
                else (pend_pid if pend_pid is not None else self._session_pid_file)
            )
            eff_dry = pend_dry
        elif self._session_shield_active:
            eff_state = state_opt if state_opt is not None else self._session_state_file
            eff_pid = pid_opt if pid_opt is not None else self._session_pid_file
            eff_dry = self._session_dry_run
        else:
            eff_state = state_opt
            eff_pid = pid_opt
            eff_dry = self._effective_dry_run()
        chime = bool(self.chime_checkbox.isChecked())

        def _task(token: CancellationToken, progress_cb: ProgressCallback) -> dict[str, Any]:
            token.raise_if_cancelled()
            progress_cb(40, "Restoring prior display and audio settings...")
            res = apply_shield_off(
                dry_run=eff_dry,
                chime=chime,
                state_file=eff_state,
                pid_file=eff_pid,
            )
            token.raise_if_cancelled()
            return res

        def _done(res: Any) -> None:
            if not isinstance(res, dict):
                self._set_status("Error: Unexpected shield restore payload.", kind="err")
                return
            self._last_result = res
            self._pending_apply = None
            self._session_shield_active = False
            self._session_state_file = None
            self._session_pid_file = None
            self._sync_swatch()
            self._render_status_detail(res)

            dry_tag = " [DRY-RUN]" if eff_dry else ""
            self._set_status(
                f"Shield OFF (Restored prior display & audio state){dry_tag}.",
                kind="neutral",
                badge_text="Shield: OFF (Restored)",
            )

        self._run_shield_worker(label="Lumen Restore Shield", task_fn=_task, on_done=_done)

    def _on_status_clicked(self) -> None:
        try:
            state_opt = self._read_optional_path(self.state_path_input, "state_file")
            pid_opt = self._read_optional_path(self.pid_path_input, "pid_file")
        except ValidationError as exc:
            self._set_status(f"ValidationError: {exc}", kind="err")
            return

        eff_dry = self._effective_dry_run()

        def _task(token: CancellationToken, progress_cb: ProgressCallback) -> dict[str, Any]:
            token.raise_if_cancelled()
            progress_cb(40, "Querying local GNOME, PipeWire, and shield state...")
            res = get_status(
                dry_run=eff_dry,
                state_file=state_opt,
                pid_file=pid_opt,
            )
            token.raise_if_cancelled()
            return res

        def _done(res: Any) -> None:
            if not isinstance(res, dict):
                self._set_status("Error: Unexpected shield status payload.", kind="err")
                return
            self._last_result = res
            is_act = bool(res.get("shield_active", False))
            self._render_status_detail(res)
            dry_tag = " [DRY-RUN]" if eff_dry else ""
            if is_act:
                temp_k = res.get("target_temp_k", "?")
                self._set_status(
                    f"Status refreshed: Shield ACTIVE ({res.get('level', 'standard')} {temp_k}K){dry_tag}.",
                    kind="ok",
                    badge_text=f"ACTIVE ({temp_k}K)",
                )
            else:
                self._set_status(
                    f"Status refreshed: Shield OFF / Inactive{dry_tag}.",
                    kind="neutral",
                    badge_text="Shield: Inactive",
                )

        self._run_shield_worker(label="Lumen Status Check", task_fn=_task, on_done=_done)

    def _on_systemd_clicked(self) -> None:
        try:
            lvl = self._selected_level()
            max_vol = validate_max_vol(round(int(self.vol_slider.value()) / 100.0, 2))
            unit_text = render_systemd_unit(level=lvl, max_vol=max_vol)
        except ValidationError as exc:
            self._set_status(f"ValidationError: {exc}", kind="err")
            return
        self.detail_view.setPlainText(unit_text)
        self._set_status(
            f"Generated systemd --user service unit for level={lvl}, max_vol={max_vol:.2f}.",
            kind="info",
            badge_text="Systemd Unit Ready",
        )

    def _render_status_detail(self, res: dict[str, Any]) -> None:
        live_gnome = res.get("live_gnome")
        live_sink = res.get("live_sink_volume")
        disp_srv = res.get("display_server")
        self._last_hardware_snapshot = (live_gnome, live_sink, disp_srv)
        self._update_hardware_label(
            live_gnome,
            live_sink,
            disp_srv,
            dry_run=bool(res.get("dry_run", self._effective_dry_run())),
        )

        is_act = bool(res.get("shield_active", False))
        state_word = "ACTIVE" if is_act else "OFF / INACTIVE (Restored)"
        alpha = int(self.tint_slider.value())
        lines = [
            f"FL-41 Shield State: {state_word}",
            f"Preset Level: {clean_str(res.get('level', 'off'))} | "
            f"Target Night Light: {res.get('target_temp_k', 'None')}K | "
            f"Overlay Notch Alpha: {alpha}/255",
            f"Target PipeWire Max Volume: {res.get('target_max_vol', 'None')} | "
            f"Live Sink Volume: {res.get('live_sink_volume', 'n/a')}",
            f"Dry-Run Mode: {res.get('dry_run', False)} | "
            f"State File: {clean_str(res.get('state_file', ''))} "
            f"(persisted={res.get('state_persisted', False)})",
            f"Daemon Running: {res.get('daemon_running', False)} | "
            f"PID File: {clean_str(res.get('pid_file', ''))}",
        ]
        actions = res.get("display_actions") or []
        if actions:
            lines.append("Display Backend Actions:")
            for act in actions:
                lines.append(f"  - {clean_str(act)}")
        warnings = res.get("warnings") or []
        if warnings:
            lines.append("Warnings:")
            for w in warnings:
                lines.append(f"  - {clean_str(w)}")
        lines.append(
            "Boundary: advisory_only=True | clinical_action_authorized=False | sentience_claimed=False"
        )
        self.detail_view.setPlainText("\n".join(lines))

    def _on_export_json(self) -> None:
        if self._last_result is None:
            self._set_status(
                "ValidationError: Apply, restore, or refresh shield status before exporting JSON.",
                kind="err",
            )
            return
        raw = self.out_json_input.text().strip()
        if raw:
            target = Path(raw)
            if target.exists() and target.is_dir():
                self._set_status(
                    f"ValidationError: JSON export path points to an existing directory: {target}",
                    kind="err",
                )
                return
        elif _is_headless_platform() or self.dry_run_shield:
            self._set_status(
                "ValidationError: JSON export path must not be empty in headless or dry-run mode.",
                kind="err",
            )
            return
        else:
            chosen, _ = QFileDialog.getSaveFileName(
                self,
                "Save Shield Status JSON",
                "",
                "JSON Files (*.json);;All Files (*)",
            )
            if not chosen.strip():
                return
            target = Path(chosen.strip())
            self.out_json_input.setText(str(target))

        try:
            written = JsonMarkdownExportBar.write_json_file(target, self._last_result)
        except (ValidationError, ValueError, OSError) as exc:
            self._set_status(f"JSON export error: {exc}", kind="err")
            return
        self._set_status(f"Exported shield JSON to {written}", kind="ok", badge_text="JSON Saved")

    def cleanup(self) -> None:
        """Cancel active workers and cleanly restore any session-applied shield state on close."""
        super().cleanup()
        restore_targets: list[tuple[bool, str | None, str | None]] = []
        if self._session_shield_active:
            restore_targets.append(
                (self._session_dry_run, self._session_state_file, self._session_pid_file)
            )
        if self._pending_apply is not None and self._pending_apply not in restore_targets:
            restore_targets.append(self._pending_apply)
        for eff_dry, state_file, pid_file in restore_targets:
            try:
                apply_shield_off(
                    dry_run=eff_dry,
                    chime=False,
                    state_file=state_file,
                    pid_file=pid_file,
                )
            except Exception:
                pass
        self._session_shield_active = False
        self._session_state_file = None
        self._session_pid_file = None
        self._pending_apply = None


__all__ = ["FL41SwatchPreview", "ShieldTab"]
