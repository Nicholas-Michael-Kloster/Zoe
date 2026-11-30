"""Base class and placeholder fallback for 9-Sisters Workbench tool tabs."""

from __future__ import annotations

from PyQt6.QtWidgets import QLabel, QVBoxLayout, QWidget

from neuro_suite.core.formatting import clean_str
from neuro_suite.gui.themes import SISTER_COLORS, ThemeMode
from neuro_suite.gui.widgets import StatusBadge, make_card
from neuro_suite.gui.workers import WorkerTracker


class BaseSisterTab(QWidget):
    """Common base class for all 8 Sister tool tabs plugged into the Workbench."""

    build_id: int = 0
    sister: str = ""
    slug: str = ""
    coords: tuple[int, int] = (0, 0)
    subcommand: str = ""
    title: str = ""

    def __init__(
        self,
        *,
        dry_run_shield: bool = False,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.dry_run_shield: bool = bool(dry_run_shield)
        self._worker_tracker = WorkerTracker(self)
        self.advisory_only: bool = True
        self.clinical_action_authorized: bool = False
        self.sentience_claimed: bool = False

    @property
    def worker_tracker(self) -> WorkerTracker:
        """Return the per-tab WorkerTracker instance."""
        return self._worker_tracker

    def run_smoke_action(self) -> None:
        """Optional lightweight smoke action triggered by tests/diagnostics."""
        return None

    def cleanup(self) -> None:
        """Cancel and wait for any background QThread workers owned by this tab."""
        self._worker_tracker.cancel_all()
        self._worker_tracker.wait_all(5000)

    def apply_theme(self, mode: ThemeMode) -> None:
        """Hook called whenever the Workbench switches between Dark-Observatory and FL-41."""
        _ = mode


class PlaceholderSisterTab(BaseSisterTab):
    """Clean fallback widget shown when a Sister tab module is not yet plugged in."""

    def __init__(
        self,
        *,
        build_id: int = 0,
        sister: str = "Sister",
        slug: str = "placeholder",
        coords: tuple[int, int] = (0, 0),
        subcommand: str = "",
        title: str = "",
        role: str = "",
        privacy_profile: str = "",
        dry_run_shield: bool = False,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(dry_run_shield=dry_run_shield, parent=parent)
        self.build_id = build_id
        self.sister = sister
        self.slug = slug
        self.coords = coords
        self.subcommand = subcommand
        self.title = title or f"{sister} Workbench Tool"

        root = QVBoxLayout(self)
        root.setContentsMargins(16, 16, 16, 16)
        root.setSpacing(12)

        card, card_layout = make_card(
            f"Build #{build_id} - {sister} {coords} ({subcommand or slug})",
            self,
        )
        accent = SISTER_COLORS.get(slug, {}).get("accent")
        self._badge = StatusBadge(
            f"{sister} Seat {coords} | Module Pending Plug-In",
            "custom" if accent else "info",
            custom_hex=accent,
            parent=card,
        )
        card_layout.addWidget(self._badge)

        title_lbl = QLabel(clean_str(self.title), card)
        title_lbl.setWordWrap(True)
        title_lbl.setStyleSheet("font-weight: 600; font-size: 10.5pt;")
        card_layout.addWidget(title_lbl)

        if role:
            role_lbl = QLabel(f"Role: {clean_str(role)}", card)
            role_lbl.setWordWrap(True)
            role_lbl.setProperty("secondary", True)
            card_layout.addWidget(role_lbl)

        if privacy_profile:
            priv_lbl = QLabel(f"Privacy profile: {clean_str(privacy_profile)}", card)
            priv_lbl.setWordWrap(True)
            priv_lbl.setProperty("muted", True)
            card_layout.addWidget(priv_lbl)

        gov_lbl = QLabel(
            "Governance: advisory_only=True | clinical_action_authorized=False | "
            "sentience_claimed=False",
            card,
        )
        gov_lbl.setWordWrap(True)
        gov_lbl.setProperty("muted", True)
        card_layout.addWidget(gov_lbl)

        root.addWidget(card)
        root.addStretch(1)

    def apply_theme(self, mode: ThemeMode) -> None:
        self._badge.apply_theme(mode)


__all__ = [
    "BaseSisterTab",
    "PlaceholderSisterTab",
]
