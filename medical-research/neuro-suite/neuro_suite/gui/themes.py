"""Dark-Observatory and FL-41 Rose-Amber theme tokens and QSS stylesheets."""

from __future__ import annotations

from enum import Enum

from neuro_suite.core.formatting import assert_no_em_dashes
from neuro_suite.core.validation import ValidationError


class ThemeMode(str, Enum):
    """Supported visual themes for the Neuro-Suite Workbench."""

    DARK_OBSERVATORY = "dark_observatory"
    FL41_ROSE_AMBER = "fl41_rose_amber"


def parse_theme_mode(raw: str | ThemeMode) -> ThemeMode:
    """Parse a theme string or ThemeMode enum into a canonical ThemeMode."""
    if isinstance(raw, ThemeMode):
        return raw
    if not isinstance(raw, str):
        raise ValidationError(f"Theme must be a string, got {type(raw).__name__}.")
    norm = raw.strip().lower().replace("-", "_")
    mapping: dict[str, ThemeMode] = {
        "dark": ThemeMode.DARK_OBSERVATORY,
        "dark_observatory": ThemeMode.DARK_OBSERVATORY,
        "observatory": ThemeMode.DARK_OBSERVATORY,
        "fl41": ThemeMode.FL41_ROSE_AMBER,
        "fl41_rose_amber": ThemeMode.FL41_ROSE_AMBER,
        "rose_amber": ThemeMode.FL41_ROSE_AMBER,
    }
    if norm not in mapping:
        raise ValidationError(
            f"Unknown theme {raw!r}. Choose 'dark' (dark_observatory) or 'fl41' (fl41_rose_amber)."
        )
    return mapping[norm]


SISTER_COLORS: dict[str, dict[str, str]] = {
    "zoe": {
        "sister": "Zoe",
        "signet": "ruby",
        "coords": "(0,0)",
        "accent": "#e11d48",
        "soft_bg": "#36121f",
        "border": "#fb7185",
        "text_on_accent": "#ffffff",
    },
    "gemma": {
        "sister": "Gemma",
        "signet": "amber",
        "coords": "(0,-1)",
        "accent": "#f59e0b",
        "soft_bg": "#33220d",
        "border": "#fbbf24",
        "text_on_accent": "#0b0f17",
    },
    "eliza": {
        "sister": "Eliza",
        "signet": "rose",
        "coords": "(0,1)",
        "accent": "#f472b6",
        "soft_bg": "#361629",
        "border": "#f9a8d4",
        "text_on_accent": "#0b0f17",
    },
    "sage": {
        "sister": "Sage",
        "signet": "emerald",
        "coords": "(-1,1)",
        "accent": "#10b981",
        "soft_bg": "#0e2b22",
        "border": "#34d399",
        "text_on_accent": "#0b0f17",
    },
    "tosi": {
        "sister": "Tosi",
        "signet": "sapphire",
        "coords": "(1,-1)",
        "accent": "#3b82f6",
        "soft_bg": "#12243d",
        "border": "#60a5fa",
        "text_on_accent": "#ffffff",
    },
    "mono": {
        "sister": "Mono",
        "signet": "obsidian",
        "coords": "(2,-1)",
        "accent": "#94a3b8",
        "soft_bg": "#1e2736",
        "border": "#cbd5e1",
        "text_on_accent": "#0b0f17",
    },
    "flora": {
        "sister": "Flora",
        "signet": "jade",
        "coords": "(-2,1)",
        "accent": "#14b8a6",
        "soft_bg": "#0e2928",
        "border": "#2dd4bf",
        "text_on_accent": "#0b0f17",
    },
    "tetra": {
        "sister": "Tetra",
        "signet": "quartz",
        "coords": "(1,0)",
        "accent": "#a78bfa",
        "soft_bg": "#231b3d",
        "border": "#c4b5fd",
        "text_on_accent": "#0b0f17",
    },
    "lumen": {
        "sister": "Lumen",
        "signet": "pearl",
        "coords": "(-1,0)",
        "accent": "#f4a498",
        "soft_bg": "#381e1b",
        "border": "#fecdd3",
        "text_on_accent": "#170d0c",
    },
}


_DARK_OBSERVATORY_TOKENS: dict[str, str] = {
    "bg_window": "#0b0f17",
    "bg_panel": "#111827",
    "bg_card": "#161f30",
    "bg_input": "#0e1420",
    "bg_hover": "#1e293b",
    "bg_selected": "#1f2d45",
    "text_primary": "#e5ecf6",
    "text_secondary": "#b6c2d4",
    "text_muted": "#8b9ab0",
    "border_subtle": "#283548",
    "border_focus": "#38bdf8",
    "accent_primary": "#38bdf8",
    "accent_text": "#07131f",
    "banner_bg": "#261c10",
    "banner_border": "#d97706",
    "banner_text": "#fef3c7",
    "status_ok": "#34d399",
    "status_ok_bg": "#0d2b22",
    "status_warn": "#fbbf24",
    "status_warn_bg": "#2b210d",
    "status_err": "#fb7185",
    "status_err_bg": "#33131b",
    "status_info": "#38bdf8",
    "status_info_bg": "#0f2738",
    "hex_bg": "#131c2e",
    "hex_stroke": "#334155",
    "danger_bg": "#7f1d1d",
    "danger_border": "#fb7185",
    "danger_text": "#ffe4e6",
}

_FL41_ROSE_AMBER_TOKENS: dict[str, str] = {
    "bg_window": "#170d0c",
    "bg_panel": "#211312",
    "bg_card": "#291716",
    "bg_input": "#140a09",
    "bg_hover": "#361f1d",
    "bg_selected": "#452523",
    "text_primary": "#f7e7e0",
    "text_secondary": "#dec2b8",
    "text_muted": "#b89388",
    "border_subtle": "#5c3531",
    "border_focus": "#f4a498",
    "accent_primary": "#f4a498",
    "accent_text": "#1a0c0b",
    "banner_bg": "#331a17",
    "banner_border": "#e17c73",
    "banner_text": "#ffe4df",
    "status_ok": "#6ee7b7",
    "status_ok_bg": "#182c24",
    "status_warn": "#fcd34d",
    "status_warn_bg": "#382414",
    "status_err": "#fda4af",
    "status_err_bg": "#3d181e",
    "status_info": "#f4a498",
    "status_info_bg": "#3b201e",
    "hex_bg": "#251514",
    "hex_stroke": "#6d3e39",
    "danger_bg": "#6b1c22",
    "danger_border": "#fda4af",
    "danger_text": "#ffe4e6",
}


def get_palette_tokens(mode: ThemeMode) -> dict[str, str]:
    """Return a copy of the color token mapping for the requested theme mode."""
    if mode == ThemeMode.FL41_ROSE_AMBER:
        return dict(_FL41_ROSE_AMBER_TOKENS)
    return dict(_DARK_OBSERVATORY_TOKENS)


def get_stylesheet(mode: ThemeMode) -> str:
    """Build the full application QSS stylesheet for the given ThemeMode."""
    t = get_palette_tokens(mode)
    qss = f"""
QMainWindow, QDialog {{
    background-color: {t['bg_window']};
    color: {t['text_primary']};
    font-family: "DejaVu Sans", "Liberation Sans", sans-serif;
    font-size: 10pt;
}}

QWidget {{
    color: {t['text_primary']};
    font-family: "DejaVu Sans", "Liberation Sans", sans-serif;
}}

QFrame#topCommandBar {{
    background-color: {t['bg_panel']};
    border-bottom: 1px solid {t['border_subtle']};
}}

QFrame#advisoryBanner {{
    background-color: {t['banner_bg']};
    border: 1px solid {t['banner_border']};
    border-radius: 6px;
}}

QFrame#advisoryBanner QLabel {{
    color: {t['banner_text']};
    background: transparent;
}}

QFrame#navRail {{
    background-color: {t['bg_panel']};
    border-right: 1px solid {t['border_subtle']};
}}

QFrame[card="true"] {{
    background-color: {t['bg_card']};
    border: 1px solid {t['border_subtle']};
    border-radius: 8px;
}}

QLabel[cardTitle="true"] {{
    color: {t['text_primary']};
    font-size: 11pt;
    font-weight: bold;
    background: transparent;
}}

QLabel[muted="true"] {{
    color: {t['text_muted']};
    background: transparent;
}}

QLabel[secondary="true"] {{
    color: {t['text_secondary']};
    background: transparent;
}}

QPushButton {{
    background-color: {t['bg_hover']};
    color: {t['text_primary']};
    border: 1px solid {t['border_subtle']};
    border-radius: 6px;
    padding: 6px 12px;
    font-weight: 600;
}}

QPushButton:hover {{
    background-color: {t['bg_selected']};
    border-color: {t['border_focus']};
}}

QPushButton:pressed {{
    background-color: {t['bg_panel']};
}}

QPushButton:disabled {{
    color: {t['text_muted']};
    background-color: {t['bg_panel']};
    border-color: {t['border_subtle']};
}}

QPushButton[primary="true"] {{
    background-color: {t['accent_primary']};
    color: {t['accent_text']};
    border: 1px solid {t['accent_primary']};
}}

QPushButton[primary="true"]:hover {{
    border-color: {t['text_primary']};
}}

QPushButton[primary="true"]:disabled {{
    background-color: {t['bg_panel']};
    color: {t['text_muted']};
    border: 1px solid {t['border_subtle']};
}}

QPushButton[danger="true"] {{
    background-color: {t['danger_bg']};
    color: {t['danger_text']};
    border: 1px solid {t['danger_border']};
}}

QPushButton[danger="true"]:disabled {{
    background-color: {t['bg_panel']};
    color: {t['text_muted']};
    border: 1px solid {t['border_subtle']};
}}

QPushButton[nav="true"] {{
    background-color: transparent;
    color: {t['text_secondary']};
    border: 1px solid transparent;
    border-radius: 6px;
    padding: 8px 10px;
    text-align: left;
    font-weight: 600;
}}

QPushButton[nav="true"]:hover {{
    background-color: {t['bg_hover']};
    color: {t['text_primary']};
}}

QPushButton[nav="true"][active="true"] {{
    background-color: {t['bg_selected']};
    color: {t['text_primary']};
    border: 1px solid {t['border_focus']};
}}

QLineEdit, QPlainTextEdit, QTextEdit, QComboBox, QSpinBox, QDoubleSpinBox {{
    background-color: {t['bg_input']};
    color: {t['text_primary']};
    border: 1px solid {t['border_subtle']};
    border-radius: 5px;
    padding: 5px 8px;
    selection-background-color: {t['accent_primary']};
    selection-color: {t['accent_text']};
}}

QLineEdit:focus, QPlainTextEdit:focus, QTextEdit:focus,
QComboBox:focus, QSpinBox:focus, QDoubleSpinBox:focus {{
    border-color: {t['border_focus']};
}}

QComboBox QAbstractItemView {{
    background-color: {t['bg_card']};
    color: {t['text_primary']};
    border: 1px solid {t['border_subtle']};
    selection-background-color: {t['bg_selected']};
}}

QTableWidget, QTableView {{
    background-color: {t['bg_input']};
    alternate-background-color: {t['bg_panel']};
    color: {t['text_primary']};
    gridline-color: {t['border_subtle']};
    border: 1px solid {t['border_subtle']};
    border-radius: 5px;
    selection-background-color: {t['bg_selected']};
    selection-color: {t['text_primary']};
}}

QHeaderView::section {{
    background-color: {t['bg_panel']};
    color: {t['text_secondary']};
    border: none;
    border-right: 1px solid {t['border_subtle']};
    border-bottom: 1px solid {t['border_subtle']};
    padding: 6px 8px;
    font-weight: bold;
}}

QProgressBar {{
    background-color: {t['bg_input']};
    border: 1px solid {t['border_subtle']};
    border-radius: 4px;
    text-align: center;
    color: {t['text_primary']};
    min-height: 14px;
}}

QProgressBar::chunk {{
    background-color: {t['accent_primary']};
    border-radius: 3px;
}}

QScrollArea {{
    background-color: transparent;
    border: none;
}}

QWidget#scrollViewport {{
    background-color: transparent;
}}

QFrame#navRail QWidget#scrollViewport,
QFrame#navRail QWidget#navScrollContent {{
    background-color: {t['bg_panel']};
}}

QAbstractScrollArea::corner {{
    background-color: transparent;
}}

QScrollBar:vertical {{
    background-color: {t['bg_window']};
    width: 10px;
    margin: 0px;
}}

QScrollBar::handle:vertical {{
    background-color: {t['border_subtle']};
    border-radius: 5px;
    min-height: 24px;
}}

QScrollBar::handle:vertical:hover {{
    background-color: {t['text_muted']};
}}

QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{
    height: 0px;
}}

QScrollBar:horizontal {{
    background-color: {t['bg_window']};
    height: 10px;
    margin: 0px;
}}

QScrollBar::handle:horizontal {{
    background-color: {t['border_subtle']};
    border-radius: 5px;
    min-width: 24px;
}}

QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal {{
    width: 0px;
}}

QGroupBox {{
    border: 1px solid {t['border_subtle']};
    border-radius: 6px;
    margin-top: 10px;
    padding-top: 8px;
    font-weight: bold;
}}

QGroupBox::title {{
    subcontrol-origin: margin;
    left: 10px;
    padding: 0 4px;
    color: {t['text_secondary']};
}}

QCheckBox {{
    spacing: 6px;
    color: {t['text_primary']};
}}

QSplitter::handle {{
    background-color: {t['border_subtle']};
}}
"""
    return assert_no_em_dashes(qss, context="GUI stylesheet")


__all__ = [
    "SISTER_COLORS",
    "ThemeMode",
    "get_palette_tokens",
    "get_stylesheet",
    "parse_theme_mode",
]
