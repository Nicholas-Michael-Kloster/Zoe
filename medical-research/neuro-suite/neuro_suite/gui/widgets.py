"""Shared publication-grade widgets for the Neuro-Suite Desktop Workbench."""

from __future__ import annotations

from collections.abc import Mapping
from pathlib import Path
from typing import Any, ClassVar

from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtWidgets import (
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from neuro_suite.core.formatting import (
    NON_CLINICAL_DISCLAIMER,
    assert_no_em_dashes,
    clean_str,
    dumps_json,
)
from neuro_suite.core.validation import ValidationError
from neuro_suite.gui.themes import ThemeMode, get_palette_tokens


class AdvisoryBanner(QFrame):
    """Prominent non-clinical advisory banner enforcing constitutional flags."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("advisoryBanner")
        self.advisory_only: bool = True
        self.clinical_action_authorized: bool = False
        self.sentience_claimed: bool = False
        self.disclaimer_text: str = clean_str(NON_CLINICAL_DISCLAIMER)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(12, 8, 12, 8)
        layout.setSpacing(3)

        header_row = QHBoxLayout()
        header_row.setContentsMargins(0, 0, 0, 0)
        header_row.setSpacing(8)

        self._title_label = QLabel("NON-CLINICAL RESEARCH ADVISORY", self)
        self._title_label.setStyleSheet("font-weight: bold; font-size: 9pt;")
        header_row.addWidget(self._title_label)

        self._flags_label = QLabel(
            "advisory_only=True | clinical_action_authorized=False | sentience_claimed=False",
            self,
        )
        self._flags_label.setStyleSheet("font-size: 8.5pt; font-weight: 600;")
        header_row.addStretch(1)
        header_row.addWidget(self._flags_label)
        layout.addLayout(header_row)

        self._body_label = QLabel(self.disclaimer_text, self)
        self._body_label.setWordWrap(True)
        self._body_label.setStyleSheet("font-size: 8.5pt;")
        layout.addWidget(self._body_label)

        self.apply_theme(ThemeMode.DARK_OBSERVATORY)

    def apply_theme(self, mode: ThemeMode) -> None:
        """Apply theme-appropriate contrast colors to the advisory banner."""
        t = get_palette_tokens(mode)
        self.setStyleSheet(
            f"QFrame#advisoryBanner {{ "
            f"background-color: {t['banner_bg']}; "
            f"border: 1px solid {t['banner_border']}; "
            f"border-radius: 6px; }} "
            f"QFrame#advisoryBanner QLabel {{ color: {t['banner_text']}; background: transparent; }}"
        )


class StatusBadge(QLabel):
    """Compact status pill label with theme-aware semantic styling."""

    def __init__(
        self,
        text: str = "",
        kind: str = "neutral",
        *,
        custom_hex: str | None = None,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(clean_str(text), parent)
        self._kind = kind
        self._custom_hex = custom_hex
        self._theme = ThemeMode.DARK_OBSERVATORY
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Fixed)
        self.setMinimumHeight(24)
        self._refresh_style()

    def set_status(
        self,
        text: str,
        kind: str = "neutral",
        custom_hex: str | None = None,
    ) -> None:
        """Update badge text and semantic kind ('ok', 'warn', 'err', 'info', 'neutral', 'custom')."""
        self.setText(clean_str(text))
        self._kind = kind
        self._custom_hex = custom_hex
        self._refresh_style()

    def apply_theme(self, mode: ThemeMode) -> None:
        """Update badge colors when application theme changes."""
        self._theme = mode
        self._refresh_style()

    def _refresh_style(self) -> None:
        t = get_palette_tokens(self._theme)
        if self._kind == "ok":
            fg, bg, border = t["status_ok"], t["status_ok_bg"], t["status_ok"]
        elif self._kind == "warn":
            fg, bg, border = t["status_warn"], t["status_warn_bg"], t["status_warn"]
        elif self._kind == "err":
            fg, bg, border = t["status_err"], t["status_err_bg"], t["status_err"]
        elif self._kind == "info":
            fg, bg, border = t["status_info"], t["status_info_bg"], t["status_info"]
        elif self._kind == "custom" and self._custom_hex:
            fg, bg, border = self._custom_hex, t["bg_panel"], self._custom_hex
        else:
            fg, bg, border = t["text_secondary"], t["bg_panel"], t["border_subtle"]

        self.setStyleSheet(
            f"QLabel {{ "
            f"color: {fg}; background-color: {bg}; "
            f"border: 1px solid {border}; border-radius: 10px; "
            f"padding: 2px 9px; font-size: 8.5pt; font-weight: 600; }}"
        )


class DoctorBadgeBar(QWidget):
    """Multi-pill health badge summary populated from collect_doctor_report()."""

    BADGE_KEYS: ClassVar[tuple[tuple[str, str], ...]] = (
        ("python", "Python"),
        ("pyqt6", "PyQt6"),
        ("bio_bert", "bio-bert"),
        ("live_data", "Live Data"),
        ("pdf", "PDF"),
        ("builds", "Builds"),
        ("apis", "APIs"),
    )

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._badges: dict[str, StatusBadge] = {}
        grid = QGridLayout(self)
        grid.setContentsMargins(0, 0, 0, 0)
        grid.setHorizontalSpacing(8)
        grid.setVerticalSpacing(6)

        for idx, (key, title) in enumerate(self.BADGE_KEYS):
            badge = StatusBadge(f"{title}: ...", "neutral", parent=self)
            self._badges[key] = badge
            row = idx // 4
            col = idx % 4
            grid.addWidget(badge, row, col)

        grid.setColumnStretch(4, 1)

    def update_from_report(self, report: Mapping[str, Any]) -> None:
        """Update all status pills from a collect_doctor_report() dictionary."""
        py_info = report.get("python", {})
        py_ok = bool(isinstance(py_info, Mapping) and py_info.get("ok"))
        py_ver = str(py_info.get("version", "?")) if isinstance(py_info, Mapping) else "?"
        self._badges["python"].set_status(
            f"Python {py_ver}",
            "ok" if py_ok else "err",
        )

        pkgs = report.get("packages", {})
        pyqt_info = pkgs.get("PyQt6", {}) if isinstance(pkgs, Mapping) else {}
        pyqt_ok = bool(isinstance(pyqt_info, Mapping) and pyqt_info.get("installed"))
        self._badges["pyqt6"].set_status(
            "PyQt6: Ready" if pyqt_ok else "PyQt6: Missing",
            "ok" if pyqt_ok else "err",
        )

        bio = report.get("bio_bert", {})
        bio_ok = bool(
            isinstance(bio, Mapping)
            and (bio.get("sys_path_importable") or bio.get("env_installed"))
        )
        self._badges["bio_bert"].set_status(
            "bio-bert: Ready" if bio_ok else "bio-bert: Local Fallback",
            "ok" if bio_ok else "warn",
        )

        live_dir = report.get("neuro_oncology_live", {})
        live_ok = bool(isinstance(live_dir, Mapping) and live_dir.get("exists"))
        self._badges["live_data"].set_status(
            "Live Data: Ready" if live_ok else "Live Data: Missing",
            "ok" if live_ok else "warn",
        )

        pdf = report.get("pdf_backend", {})
        pdf_ok = bool(
            isinstance(pdf, Mapping)
            and pdf.get("matplotlib_pdf_pages")
            and pdf.get("pypdf")
        )
        self._badges["pdf"].set_status(
            "PDF: Ready" if pdf_ok else "PDF: Partial",
            "ok" if pdf_ok else "warn",
        )

        builds = report.get("builds", {})
        impl = int(builds.get("implemented", 0)) if isinstance(builds, Mapping) else 0
        total = int(builds.get("total", 8)) if isinstance(builds, Mapping) else 8
        self._badges["builds"].set_status(
            f"Builds: {impl}/{total}",
            "ok" if impl == total and total > 0 else "warn",
        )

        apis = report.get("apis", {})
        requested = bool(isinstance(apis, Mapping) and apis.get("requested"))
        if not requested:
            self._badges["apis"].set_status("APIs: Local Mode", "info")
        elif bool(apis.get("all_ok")):
            self._badges["apis"].set_status("APIs: 5/5 Online", "ok")
        else:
            self._badges["apis"].set_status("APIs: Degraded", "err")

    def apply_theme(self, mode: ThemeMode) -> None:
        """Apply theme colors to all badges."""
        for badge in self._badges.values():
            badge.apply_theme(mode)


class JsonMarkdownExportBar(QWidget):
    """Standardized export action bar for JSON, Markdown, and optional PDF outputs."""

    export_json_requested: ClassVar[pyqtSignal] = pyqtSignal()
    export_markdown_requested: ClassVar[pyqtSignal] = pyqtSignal()
    export_pdf_requested: ClassVar[pyqtSignal] = pyqtSignal()

    def __init__(
        self,
        *,
        include_pdf: bool = False,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(8)

        self.json_button = QPushButton("Export JSON", self)
        self.json_button.clicked.connect(self.export_json_requested.emit)
        layout.addWidget(self.json_button)

        self.markdown_button = QPushButton("Export Markdown", self)
        self.markdown_button.clicked.connect(self.export_markdown_requested.emit)
        layout.addWidget(self.markdown_button)

        self.pdf_button: QPushButton | None = None
        if include_pdf:
            self.pdf_button = QPushButton("Export PDF", self)
            self.pdf_button.clicked.connect(self.export_pdf_requested.emit)
            layout.addWidget(self.pdf_button)

        layout.addStretch(1)

    @staticmethod
    def _validate_target_path(path: str | Path, label: str) -> Path:
        if isinstance(path, str):
            stripped = path.strip()
            if not stripped:
                raise ValidationError(f"{label} must not be empty.")
            target = Path(stripped)
        else:
            target = path
        if not str(target).strip():
            raise ValidationError(f"{label} must not be empty.")
        if target.exists() and target.is_dir():
            raise ValidationError(f"{label} points to an existing directory: {target}")
        return target

    @staticmethod
    def write_json_file(path: str | Path, data: Any) -> Path:
        """Write sanitized JSON envelope data with zero U+2014 em dashes."""
        target = JsonMarkdownExportBar._validate_target_path(path, "JSON export path")
        rendered = dumps_json(data)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(rendered + "\n", encoding="utf-8")
        return target

    @staticmethod
    def write_markdown_file(path: str | Path, text: str) -> Path:
        """Write Markdown report verifying zero U+2014 em dashes."""
        target = JsonMarkdownExportBar._validate_target_path(path, "Markdown export path")
        cleaned = assert_no_em_dashes(text, context="Markdown export")
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(cleaned if cleaned.endswith("\n") else cleaned + "\n", encoding="utf-8")
        return target


def make_scroll_page(content: QWidget, parent: QWidget | None = None) -> QScrollArea:
    """Wrap content widget in a frameless, resizable QScrollArea."""
    scroll = QScrollArea(parent)
    scroll.setWidgetResizable(True)
    scroll.setFrameShape(QFrame.Shape.NoFrame)
    scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
    scroll.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
    vp = scroll.viewport()
    if vp is not None:
        vp.setObjectName("scrollViewport")
        vp.setAutoFillBackground(False)
    scroll.setWidget(content)
    return scroll


def make_card(
    title: str | None = None,
    parent: QWidget | None = None,
) -> tuple[QFrame, QVBoxLayout]:
    """Create a styled card QFrame with an inner QVBoxLayout."""
    frame = QFrame(parent)
    frame.setProperty("card", True)
    layout = QVBoxLayout(frame)
    layout.setContentsMargins(12, 10, 12, 10)
    layout.setSpacing(8)
    if title:
        title_label = QLabel(clean_str(title), frame)
        title_label.setProperty("cardTitle", True)
        layout.addWidget(title_label)
    return frame, layout


__all__ = [
    "AdvisoryBanner",
    "DoctorBadgeBar",
    "JsonMarkdownExportBar",
    "StatusBadge",
    "make_card",
    "make_scroll_page",
]
