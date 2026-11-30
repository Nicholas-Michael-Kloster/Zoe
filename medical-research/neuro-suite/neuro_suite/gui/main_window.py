"""Main Neuro-Suite Dark-Observatory PyQt6 Desktop Workbench window and layout audit."""

from __future__ import annotations

from typing import Any

from PyQt6.QtCore import QRect, Qt
from PyQt6.QtGui import QCloseEvent, QColor, QFontMetrics, QPalette
from PyQt6.QtWidgets import (
    QApplication,
    QFrame,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QPushButton,
    QScrollArea,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from neuro_suite.core.formatting import clean_str
from neuro_suite.gui.tabs import TAB_SPECS, create_tab, resolve_tab_slug
from neuro_suite.gui.tabs.base import BaseSisterTab
from neuro_suite.gui.themes import (
    SISTER_COLORS,
    ThemeMode,
    get_palette_tokens,
    get_stylesheet,
    parse_theme_mode,
)
from neuro_suite.gui.widgets import AdvisoryBanner, StatusBadge, make_scroll_page
from neuro_suite.gui.workers import WorkerTracker
from neuro_suite.gui.zoe_center import HoneycombWidget, ZoeCenterTab


def audit_window_layout(window: QWidget) -> dict[str, Any]:
    """Audit visible widget geometry, sibling overlap, label clipping, and Honeycomb bounds."""
    zero_size_widgets: list[str] = []
    overlaps: list[dict[str, Any]] = []
    clipped_labels: list[dict[str, Any]] = []
    honeycomb_issues: list[str] = []
    checked = 0

    def _widget_label(w: QWidget) -> str:
        name = w.objectName() or type(w).__name__
        if isinstance(w, (QLabel, QPushButton)) and w.text():
            return f"{name}({w.text()[:24]})"
        return name

    def _walk(parent: QWidget) -> None:
        nonlocal checked
        children = [
            ch
            for ch in parent.children()
            if isinstance(ch, QWidget)
            and ch.isVisibleTo(window)
        ]

        direct_layout_children: list[QWidget] = []
        if parent.layout() is not None:
            for ch in children:
                if ch.geometry().isValid() and not isinstance(ch, QScrollArea):
                    direct_layout_children.append(ch)
                elif ch.geometry().isValid() and isinstance(ch, QScrollArea):
                    direct_layout_children.append(ch)

        for i in range(len(direct_layout_children)):
            w1 = direct_layout_children[i]
            r1 = w1.geometry()
            for j in range(i + 1, len(direct_layout_children)):
                w2 = direct_layout_children[j]
                r2 = w2.geometry()
                inter = r1.intersected(r2)
                if inter.width() > 2 and inter.height() > 2:
                    overlaps.append(
                        {
                            "parent": _widget_label(parent),
                            "a": _widget_label(w1),
                            "b": _widget_label(w2),
                            "intersection": [
                                inter.x(),
                                inter.y(),
                                inter.width(),
                                inter.height(),
                            ],
                        }
                    )

        for ch in children:
            if isinstance(ch, QScrollArea):
                inner = ch.widget()
                if inner is not None and inner.isVisibleTo(window):
                    checked += 1
                    _walk(inner)
                continue
            checked += 1
            if ch.width() <= 0 or ch.height() <= 0:
                zero_size_widgets.append(_widget_label(ch))

            if isinstance(ch, QLabel) and not ch.wordWrap():
                txt = ch.text().strip()
                if txt and "\n" not in txt:
                    fm = QFontMetrics(ch.font())
                    text_w = fm.horizontalAdvance(txt)
                    avail_w = ch.contentsRect().width()
                    if avail_w > 0 and text_w > avail_w + 4:
                        clipped_labels.append(
                            {
                                "widget": _widget_label(ch),
                                "text_width": text_w,
                                "avail_width": avail_w,
                            }
                        )
            elif isinstance(ch, QPushButton):
                txt = ch.text().strip()
                if txt and "\n" not in txt:
                    fm = QFontMetrics(ch.font())
                    text_w = fm.horizontalAdvance(txt)
                    avail_w = ch.contentsRect().width() - 8
                    if avail_w > 0 and text_w > avail_w + 4:
                        clipped_labels.append(
                            {
                                "widget": _widget_label(ch),
                                "text_width": text_w,
                                "avail_width": avail_w,
                            }
                        )

            if isinstance(ch, HoneycombWidget):
                polys = ch.seat_polygons()
                if len(polys) != 9:
                    honeycomb_issues.append(f"Expected 9 honeycomb seats, got {len(polys)}")
                rect = QRect(0, 0, ch.width(), ch.height())
                slugs = list(polys.keys())
                for idx_a, slug_a in enumerate(slugs):
                    poly_a = polys[slug_a]
                    br = poly_a.boundingRect().toAlignedRect()
                    if not rect.contains(br):
                        honeycomb_issues.append(
                            f"Seat {slug_a} polygon {br.getRect()} outside widget {rect.getRect()}"
                        )
                    for slug_b in slugs[idx_a + 1 :]:
                        poly_b = polys[slug_b]
                        inter_poly = poly_a.intersected(poly_b)
                        if not inter_poly.isEmpty():
                            honeycomb_issues.append(
                                f"Seats {slug_a} and {slug_b} overlap"
                            )

            _walk(ch)

    _walk(window)
    ok = (
        not zero_size_widgets
        and not overlaps
        and not clipped_labels
        and not honeycomb_issues
    )
    return {
        "ok": ok,
        "window_size": [window.width(), window.height()],
        "checked_widgets": checked,
        "zero_size_widgets": zero_size_widgets,
        "overlaps": overlaps,
        "clipped_labels": clipped_labels,
        "honeycomb_issues": honeycomb_issues,
    }


class NeuroWorkbenchWindow(QMainWindow):
    """Main Neuro-Suite Dark-Observatory & FL-41 Desktop Workbench window."""

    def __init__(
        self,
        *,
        theme: ThemeMode | str = ThemeMode.DARK_OBSERVATORY,
        initial_tab: str = "zoe",
        dry_run_shield: bool = False,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._theme: ThemeMode = parse_theme_mode(theme)
        self._dry_run_shield: bool = bool(dry_run_shield)
        self._current_slug: str = "zoe"
        self._shared_tracker = WorkerTracker(self)

        self.setWindowTitle(
            "Neuro-Suite Workbench - Zoe (0,0) Command Center (Non-Clinical Research)"
        )
        self.setMinimumSize(1024, 680)
        self.resize(1440, 900)

        central = QWidget(self)
        self.setCentralWidget(central)
        root = QVBoxLayout(central)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        top_bar = QFrame(central)
        top_bar.setObjectName("topCommandBar")
        top_layout = QHBoxLayout(top_bar)
        top_layout.setContentsMargins(14, 8, 14, 8)
        top_layout.setSpacing(10)

        self._brand_label = QLabel("Neuro-Suite Workbench", top_bar)
        self._brand_label.setStyleSheet("font-size: 12pt; font-weight: bold;")
        top_layout.addWidget(self._brand_label)

        self._active_sister_badge = StatusBadge(
            "Zoe (0,0) | HQ",
            "custom",
            custom_hex=SISTER_COLORS["zoe"]["accent"],
            parent=top_bar,
        )
        top_layout.addWidget(self._active_sister_badge)

        top_layout.addStretch(1)

        self._worker_status_label = QLabel("Workers: Idle", top_bar)
        self._worker_status_label.setProperty("muted", True)
        top_layout.addWidget(self._worker_status_label)

        self.cancel_all_btn = QPushButton("Cancel Active", top_bar)
        self.cancel_all_btn.setProperty("danger", True)
        self.cancel_all_btn.setEnabled(False)
        self.cancel_all_btn.clicked.connect(self.cancel_active_workers)
        top_layout.addWidget(self.cancel_all_btn)

        self.theme_toggle_btn = QPushButton("FL-41 Mode: OFF", top_bar)
        self.theme_toggle_btn.setProperty("primary", True)
        self.theme_toggle_btn.setToolTip(
            "1-click toggle between Dark-Observatory and warm FL-41 Rose-Amber palette"
        )
        self.theme_toggle_btn.clicked.connect(self.toggle_theme)
        top_layout.addWidget(self.theme_toggle_btn)

        root.addWidget(top_bar)

        banner_wrap = QWidget(central)
        banner_layout = QVBoxLayout(banner_wrap)
        banner_layout.setContentsMargins(12, 8, 12, 4)
        banner_layout.setSpacing(0)
        self.advisory_banner = AdvisoryBanner(banner_wrap)
        banner_layout.addWidget(self.advisory_banner)
        root.addWidget(banner_wrap)

        body = QWidget(central)
        body_layout = QHBoxLayout(body)
        body_layout.setContentsMargins(0, 0, 0, 0)
        body_layout.setSpacing(0)

        nav_frame = QFrame(body)
        nav_frame.setObjectName("navRail")
        nav_frame.setFixedWidth(212)
        nav_outer = QVBoxLayout(nav_frame)
        nav_outer.setContentsMargins(8, 10, 8, 10)
        nav_outer.setSpacing(6)

        nav_header = QLabel("9-Sisters Honeycomb", nav_frame)
        nav_header.setProperty("muted", True)
        nav_header.setStyleSheet("font-size: 8.5pt; font-weight: bold; padding-left: 4px;")
        nav_outer.addWidget(nav_header)

        nav_content = QWidget(nav_frame)
        nav_content.setObjectName("navScrollContent")
        nav_list_layout = QVBoxLayout(nav_content)
        nav_list_layout.setContentsMargins(0, 0, 0, 0)
        nav_list_layout.setSpacing(5)

        self._nav_buttons: dict[str, QPushButton] = {}
        self._stack = QStackedWidget(body)
        self._page_indices: dict[str, int] = {}
        self._tabs_by_slug: dict[str, QWidget] = {}
        self._sister_tabs: list[BaseSisterTab] = []

        zoe_btn = QPushButton("Zoe (0,0) - HQ", nav_content)
        zoe_btn.setProperty("nav", True)
        zoe_btn.clicked.connect(lambda _checked=False: self.switch_tab("zoe"))
        nav_list_layout.addWidget(zoe_btn)
        self._nav_buttons["zoe"] = zoe_btn

        self.zoe_center = ZoeCenterTab(tracker=self._shared_tracker, parent=self._stack)
        self.zoe_center.open_tab_requested.connect(self.switch_tab)
        zoe_idx = self._stack.addWidget(make_scroll_page(self.zoe_center, self._stack))
        self._page_indices["zoe"] = zoe_idx
        self._tabs_by_slug["zoe"] = self.zoe_center

        _nav_short: dict[str, str] = {
            "gemma": "1. Gemma - Trials",
            "eliza": "2. Eliza - Timeline",
            "sage": "3. Sage - Bio-BERT",
            "tosi": "4. Tosi - Dossier",
            "mono": "5. Mono - Clash",
            "flora": "6. Flora - BBB Miner",
            "tetra": "7. Tetra - MRI Diff",
            "lumen": "8. Lumen - Shield",
        }

        for spec in TAB_SPECS:
            btn_text = _nav_short.get(
                spec.slug,
                f"{spec.build_id}. {spec.sister}",
            )
            btn = QPushButton(btn_text, nav_content)
            btn.setProperty("nav", True)
            btn.setToolTip(clean_str(f"{spec.sister} {spec.coords} - {spec.title}"))
            btn.clicked.connect(lambda _checked=False, s=spec.slug: self.switch_tab(s))
            nav_list_layout.addWidget(btn)
            self._nav_buttons[spec.slug] = btn

            tab_widget = create_tab(
                spec.slug,
                dry_run_shield=self._dry_run_shield,
                parent=self._stack,
            )
            tab_widget.worker_tracker.active_count_changed.connect(
                self._refresh_worker_status
            )
            idx = self._stack.addWidget(make_scroll_page(tab_widget, self._stack))
            self._page_indices[spec.slug] = idx
            self._tabs_by_slug[spec.slug] = tab_widget
            self._sister_tabs.append(tab_widget)

        nav_list_layout.addStretch(1)
        nav_outer.addWidget(make_scroll_page(nav_content, nav_frame), 1)

        body_layout.addWidget(nav_frame)
        body_layout.addWidget(self._stack, 1)
        root.addWidget(body, 1)

        self._shared_tracker.active_count_changed.connect(self._refresh_worker_status)
        self.set_theme(self._theme)
        self.switch_tab(initial_tab)

    def current_slug(self) -> str:
        return self._current_slug

    def current_theme(self) -> ThemeMode:
        return self._theme

    def dry_run_shield_enabled(self) -> bool:
        return self._dry_run_shield

    def all_tab_slugs(self) -> tuple[str, ...]:
        return ("zoe",) + tuple(spec.slug for spec in TAB_SPECS)

    def get_tab(self, slug: str) -> QWidget:
        resolved = resolve_tab_slug(slug)
        return self._tabs_by_slug[resolved]

    def switch_tab(self, slug: str) -> str:
        """Switch the active stacked page to the given Sister slug or CLI subcommand."""
        resolved = resolve_tab_slug(slug)
        idx = self._page_indices[resolved]
        self._stack.setCurrentIndex(idx)
        self._current_slug = resolved

        for key, btn in self._nav_buttons.items():
            btn.setProperty("active", key == resolved)
            style = btn.style()
            if style is not None:
                style.unpolish(btn)
                style.polish(btn)

        meta = SISTER_COLORS[resolved]
        self._active_sister_badge.set_status(
            f"{meta['sister']} {meta['coords']} | {meta['signet']}",
            "custom",
            custom_hex=meta["accent"],
        )
        return resolved

    def set_theme(self, mode: ThemeMode | str) -> None:
        """Apply Dark-Observatory or FL-41 Rose-Amber QSS across the window."""
        resolved = parse_theme_mode(mode)
        self._theme = resolved
        qss = get_stylesheet(resolved)

        t = get_palette_tokens(resolved)
        pal = QPalette()
        pal.setColor(QPalette.ColorRole.Window, QColor(t["bg_window"]))
        pal.setColor(QPalette.ColorRole.WindowText, QColor(t["text_primary"]))
        pal.setColor(QPalette.ColorRole.Base, QColor(t["bg_input"]))
        pal.setColor(QPalette.ColorRole.AlternateBase, QColor(t["bg_panel"]))
        pal.setColor(QPalette.ColorRole.Text, QColor(t["text_primary"]))
        pal.setColor(QPalette.ColorRole.Button, QColor(t["bg_hover"]))
        pal.setColor(QPalette.ColorRole.ButtonText, QColor(t["text_primary"]))
        pal.setColor(QPalette.ColorRole.Highlight, QColor(t["bg_selected"]))
        pal.setColor(QPalette.ColorRole.HighlightedText, QColor(t["text_primary"]))

        app = QApplication.instance()
        if isinstance(app, QApplication):
            app.setPalette(pal)
            app.setStyleSheet(qss)
        else:
            self.setPalette(pal)
            self.setStyleSheet(qss)

        if resolved == ThemeMode.FL41_ROSE_AMBER:
            self.theme_toggle_btn.setText("FL-41 Mode: ON")
        else:
            self.theme_toggle_btn.setText("FL-41 Mode: OFF")

        self.advisory_banner.apply_theme(resolved)
        self._active_sister_badge.apply_theme(resolved)
        self.zoe_center.apply_theme(resolved)
        for tab in self._sister_tabs:
            tab.apply_theme(resolved)

    def toggle_theme(self) -> ThemeMode:
        """1-click toggle between Dark-Observatory and FL-41 Rose-Amber."""
        next_mode = (
            ThemeMode.FL41_ROSE_AMBER
            if self._theme == ThemeMode.DARK_OBSERVATORY
            else ThemeMode.DARK_OBSERVATORY
        )
        self.set_theme(next_mode)
        return next_mode

    def _refresh_worker_status(self, _count: int = 0) -> None:
        total = self._shared_tracker.active_count() + sum(
            tab.worker_tracker.active_count() for tab in self._sister_tabs
        )
        if total > 0:
            self._worker_status_label.setText(f"Workers: {total} active")
            self.cancel_all_btn.setEnabled(True)
        else:
            self._worker_status_label.setText("Workers: Idle")
            self.cancel_all_btn.setEnabled(False)

    def cancel_active_workers(self) -> None:
        """Request cooperative cancellation across all active Workbench workers."""
        self._shared_tracker.cancel_all()
        for tab in self._sister_tabs:
            tab.worker_tracker.cancel_all()

    def cleanup(self) -> None:
        """Cancel and wait for all worker threads and tab resources on shutdown."""
        self.zoe_center.cleanup()
        self._shared_tracker.cancel_all()
        self._shared_tracker.wait_all(5000)
        for tab in self._sister_tabs:
            tab.cleanup()

    def closeEvent(self, a0: QCloseEvent | None) -> None:
        self.cleanup()
        if a0 is not None:
            a0.accept()


__all__ = [
    "NeuroWorkbenchWindow",
    "audit_window_layout",
]
