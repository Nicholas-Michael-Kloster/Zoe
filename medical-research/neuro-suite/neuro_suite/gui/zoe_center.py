"""Zoe (0,0) Command Center tab and interactive 9-Sisters flat-topped Honeycomb dashboard."""

from __future__ import annotations

import math
from collections.abc import Mapping
from typing import Any, ClassVar

from PyQt6.QtCore import QPointF, QRectF, Qt, pyqtSignal
from PyQt6.QtGui import (
    QColor,
    QFont,
    QFontMetrics,
    QMouseEvent,
    QPaintEvent,
    QPainter,
    QPen,
    QPolygonF,
)
from PyQt6.QtWidgets import (
    QGridLayout,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QProgressBar,
    QPushButton,
    QSizePolicy,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from neuro_suite.builds import SISTERS_BUILD_REGISTRY, ZOE_COORDINATOR, list_builds
from neuro_suite.cli import collect_doctor_report
from neuro_suite.core.formatting import clean_str
from neuro_suite.gui.themes import SISTER_COLORS, ThemeMode, get_palette_tokens
from neuro_suite.gui.widgets import DoctorBadgeBar, StatusBadge, make_card
from neuro_suite.gui.workers import (
    CancellationToken,
    ProgressCallback,
    WorkerHandle,
    WorkerTracker,
    make_cancellable_http_client,
    run_in_thread,
)

HEX_SEATS: tuple[tuple[str, str, tuple[int, int]], ...] = (
    ("zoe", "Zoe", (0, 0)),
    ("gemma", "Gemma", (0, -1)),
    ("tosi", "Tosi", (1, -1)),
    ("mono", "Mono", (2, -1)),
    ("tetra", "Tetra", (1, 0)),
    ("eliza", "Eliza", (0, 1)),
    ("sage", "Sage", (-1, 1)),
    ("flora", "Flora", (-2, 1)),
    ("lumen", "Lumen", (-1, 0)),
)


def axial_to_pixel(
    q: int,
    r: int,
    radius: float,
    origin: QPointF,
) -> QPointF:
    """Project canonical flat-topped axial (q, r) coordinates to pixel center."""
    x = origin.x() + radius * 1.5 * float(q)
    y = origin.y() + radius * math.sqrt(3.0) * (float(r) + float(q) / 2.0)
    return QPointF(x, y)


def hex_polygon(center: QPointF, draw_radius: float) -> QPolygonF:
    """Return a 6-vertex flat-topped QPolygonF centered at center."""
    points = [
        QPointF(
            center.x() + draw_radius * math.cos(math.radians(60 * idx)),
            center.y() + draw_radius * math.sin(math.radians(60 * idx)),
        )
        for idx in range(6)
    ]
    return QPolygonF(points)


class HoneycombWidget(QWidget):
    """Interactive flat-topped 9-Sister hexagonal dashboard centered on Zoe (0,0)."""

    sister_selected: ClassVar[pyqtSignal] = pyqtSignal(str)
    sister_activated: ClassVar[pyqtSignal] = pyqtSignal(str)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._selected_slug: str = "zoe"
        self._theme: ThemeMode = ThemeMode.DARK_OBSERVATORY
        self._availability: dict[str, bool] = {"zoe": True}
        for spec in SISTERS_BUILD_REGISTRY:
            self._availability[str(spec["sister"]).lower()] = True

        self.setMinimumSize(420, 290)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.setMouseTracking(True)

    def selected_slug(self) -> str:
        return self._selected_slug

    def set_selected_slug(self, slug: str) -> None:
        norm = slug.strip().lower()
        if norm in SISTER_COLORS and norm != self._selected_slug:
            self._selected_slug = norm
            self.update()

    def set_availability(self, status_map: Mapping[str, bool]) -> None:
        for slug, avail in status_map.items():
            self._availability[slug.lower()] = bool(avail)
        self.update()

    def apply_theme(self, mode: ThemeMode) -> None:
        self._theme = mode
        self.update()

    def compute_layout(
        self,
        width: int | None = None,
        height: int | None = None,
    ) -> tuple[float, dict[str, QPointF], dict[str, QPolygonF]]:
        """Compute flat-topped layout radius, seat centers, and seat polygons."""
        w = float(self.width() if width is None else width)
        h = float(self.height() if height is None else height)
        avail_w = max(320.0, w - 28.0)
        avail_h = max(220.0, h - 24.0)
        radius = max(
            38.0,
            min(68.0, min(avail_w / 8.0, avail_h / (3.0 * math.sqrt(3.0)))),
        )
        origin = QPointF(w / 2.0, h / 2.0)
        draw_radius = radius * 0.91

        centers: dict[str, QPointF] = {}
        polygons: dict[str, QPolygonF] = {}
        for slug, _name, (q, r) in HEX_SEATS:
            center = axial_to_pixel(q, r, radius, origin)
            centers[slug] = center
            polygons[slug] = hex_polygon(center, draw_radius)
        return radius, centers, polygons

    def seat_centers(self) -> dict[str, QPointF]:
        _, centers, _ = self.compute_layout()
        return centers

    def seat_polygons(self) -> dict[str, QPolygonF]:
        _, _, polygons = self.compute_layout()
        return polygons

    def seat_at_point(self, pos: QPointF) -> str | None:
        """Return the Sister slug whose hexagon contains pos, or None."""
        polygons = self.seat_polygons()
        for slug, poly in polygons.items():
            if poly.containsPoint(pos, Qt.FillRule.OddEvenFill):
                return slug
        return None

    def paintEvent(self, a0: QPaintEvent | None) -> None:
        _ = a0
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)

        t = get_palette_tokens(self._theme)
        radius, centers, polygons = self.compute_layout()
        zoe_center = centers["zoe"]

        spoke_pen = QPen(QColor(t["hex_stroke"]), 1.4, Qt.PenStyle.DotLine)
        painter.setPen(spoke_pen)
        for slug, _name, _coords in HEX_SEATS:
            if slug != "zoe":
                painter.drawLine(zoe_center, centers[slug])

        title_font = QFont(self.font())
        title_font.setPointSize(9)
        title_font.setBold(True)

        sub_font = QFont(self.font())
        sub_font.setPointSize(8)
        sub_font.setBold(False)

        badge_font = QFont(self.font())
        badge_font.setPointSize(7)
        badge_font.setBold(True)

        title_fm = QFontMetrics(title_font)

        for slug, name, (q, r) in HEX_SEATS:
            poly = polygons[slug]
            center = centers[slug]
            meta = SISTER_COLORS[slug]
            accent = QColor(meta["accent"])
            is_selected = slug == self._selected_slug
            is_avail = self._availability.get(slug, True)

            fill_color = QColor(t["bg_selected"] if is_selected else t["hex_bg"])
            if is_selected:
                border_color = QColor(meta["border"])
                border_width = 2.6
            else:
                border_color = accent
                border_width = 1.6

            painter.setPen(QPen(border_color, border_width))
            painter.setBrush(fill_color)
            painter.drawPolygon(poly)

            inner_w = radius * 1.45
            painter.setFont(title_font)
            painter.setPen(QColor(t["text_primary"]))
            elided_name = title_fm.elidedText(
                name,
                Qt.TextElideMode.ElideRight,
                int(inner_w),
            )
            painter.drawText(
                QRectF(center.x() - inner_w / 2.0, center.y() - 24.0, inner_w, 18.0),
                Qt.AlignmentFlag.AlignCenter,
                elided_name,
            )

            painter.setFont(sub_font)
            painter.setPen(QColor(t["text_secondary"]))
            painter.drawText(
                QRectF(center.x() - inner_w / 2.0, center.y() - 7.0, inner_w, 16.0),
                Qt.AlignmentFlag.AlignCenter,
                f"({q},{r})",
            )

            painter.setFont(badge_font)
            if slug == "zoe":
                status_text = "HQ"
                status_color = accent
            elif is_avail:
                status_text = "READY"
                status_color = QColor(t["status_ok"])
            else:
                status_text = "PENDING"
                status_color = QColor(t["status_warn"])
            painter.setPen(status_color)
            painter.drawText(
                QRectF(center.x() - inner_w / 2.0, center.y() + 10.0, inner_w, 15.0),
                Qt.AlignmentFlag.AlignCenter,
                status_text,
            )

        painter.end()

    def mousePressEvent(self, a0: QMouseEvent | None) -> None:
        if a0 is None:
            return
        if a0.button() == Qt.MouseButton.LeftButton:
            hit = self.seat_at_point(a0.position())
            if hit is not None:
                self._selected_slug = hit
                self.update()
                self.sister_selected.emit(hit)
                a0.accept()
                return
        super().mousePressEvent(a0)

    def mouseDoubleClickEvent(self, a0: QMouseEvent | None) -> None:
        if a0 is None:
            return
        if a0.button() == Qt.MouseButton.LeftButton:
            hit = self.seat_at_point(a0.position())
            if hit is not None:
                self._selected_slug = hit
                self.update()
                self.sister_selected.emit(hit)
                if hit != "zoe":
                    self.sister_activated.emit(hit)
                a0.accept()
                return
        super().mouseDoubleClickEvent(a0)


class ZoeCenterTab(QWidget):
    """Zoe (0,0) Command Center: Honeycomb grid, Sister inspector, and Doctor health panel."""

    open_tab_requested: ClassVar[pyqtSignal] = pyqtSignal(str)

    def __init__(
        self,
        *,
        tracker: WorkerTracker | None = None,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.slug = "zoe"
        self.sister = "Zoe"
        self.coords = (0, 0)
        self._theme = ThemeMode.DARK_OBSERVATORY
        self._tracker = tracker if tracker is not None else WorkerTracker(self)
        self._ping_handle: WorkerHandle | None = None
        self._sister_meta: dict[str, dict[str, Any]] = self._build_sister_meta()
        self._last_report: dict[str, Any] = {}

        root = QHBoxLayout(self)
        root.setContentsMargins(14, 12, 14, 12)
        root.setSpacing(14)

        left_col = QWidget(self)
        left_layout = QVBoxLayout(left_col)
        left_layout.setContentsMargins(0, 0, 0, 0)
        left_layout.setSpacing(12)

        hex_card, hex_card_layout = make_card(
            "9-Sisters Flat-Topped Honeycomb Observatory",
            left_col,
        )
        hex_hint = QLabel(
            "Click any hexagon to inspect Sister status; double-click or press Quick-Launch to open tab.",
            hex_card,
        )
        hex_hint.setWordWrap(True)
        hex_hint.setProperty("secondary", True)
        hex_card_layout.addWidget(hex_hint)

        self.honeycomb = HoneycombWidget(hex_card)
        self.honeycomb.sister_selected.connect(self._on_sister_selected)
        self.honeycomb.sister_activated.connect(self.open_tab_requested.emit)
        hex_card_layout.addWidget(self.honeycomb, 1)
        left_layout.addWidget(hex_card, 3)

        launch_card, launch_layout = make_card("Sister Quick-Launch Grid", left_col)
        grid = QGridLayout()
        grid.setContentsMargins(0, 0, 0, 0)
        grid.setHorizontalSpacing(8)
        grid.setVerticalSpacing(8)

        self._quick_buttons: dict[str, QPushButton] = {}
        for idx, (slug, name, coords) in enumerate(HEX_SEATS):
            btn = QPushButton(f"{name} ({coords[0]},{coords[1]})", launch_card)
            meta = self._sister_meta[slug]
            btn.setToolTip(clean_str(f"{meta['title']} - {meta['role']}"))
            if slug == "zoe":
                btn.clicked.connect(lambda _checked=False, s=slug: self._on_sister_selected(s))
            else:
                btn.clicked.connect(
                    lambda _checked=False, s=slug: self._launch_sister_tab(s)
                )
            self._quick_buttons[slug] = btn
            grid.addWidget(btn, idx // 3, idx % 3)

        launch_layout.addLayout(grid)
        left_layout.addWidget(launch_card, 1)

        right_col = QWidget(self)
        right_layout = QVBoxLayout(right_col)
        right_layout.setContentsMargins(0, 0, 0, 0)
        right_layout.setSpacing(12)

        insp_card, insp_layout = make_card("Selected Sister Inspector", right_col)
        insp_top = QHBoxLayout()
        insp_top.setContentsMargins(0, 0, 0, 0)
        insp_top.setSpacing(8)

        self._insp_name = QLabel("Zoe (0,0)", insp_card)
        self._insp_name.setStyleSheet("font-size: 11.5pt; font-weight: bold;")
        insp_top.addWidget(self._insp_name)

        self._insp_badge = StatusBadge("ruby | master-hq", "custom", custom_hex=SISTER_COLORS["zoe"]["accent"], parent=insp_card)
        insp_top.addWidget(self._insp_badge)
        insp_top.addStretch(1)
        insp_layout.addLayout(insp_top)

        self._insp_title = QLabel("", insp_card)
        self._insp_title.setWordWrap(True)
        self._insp_title.setStyleSheet("font-weight: 600;")
        insp_layout.addWidget(self._insp_title)

        self._insp_role = QLabel("", insp_card)
        self._insp_role.setWordWrap(True)
        self._insp_role.setProperty("secondary", True)
        insp_layout.addWidget(self._insp_role)

        self._insp_privacy = QLabel("", insp_card)
        self._insp_privacy.setWordWrap(True)
        self._insp_privacy.setProperty("muted", True)
        insp_layout.addWidget(self._insp_privacy)

        self._insp_council = QLabel("", insp_card)
        self._insp_council.setWordWrap(True)
        self._insp_council.setProperty("muted", True)
        insp_layout.addWidget(self._insp_council)

        insp_actions = QHBoxLayout()
        insp_actions.setContentsMargins(0, 2, 0, 0)
        self._open_tab_btn = QPushButton("Current HQ (Zoe)", insp_card)
        self._open_tab_btn.setProperty("primary", True)
        self._open_tab_btn.clicked.connect(self._open_selected_tab)
        insp_actions.addWidget(self._open_tab_btn)
        insp_actions.addStretch(1)
        insp_layout.addLayout(insp_actions)
        right_layout.addWidget(insp_card)

        doc_card, doc_layout = make_card("System Doctor Health Status", right_col)
        self.doctor_badges = DoctorBadgeBar(doc_card)
        doc_layout.addWidget(self.doctor_badges)

        doc_btn_row = QHBoxLayout()
        doc_btn_row.setContentsMargins(0, 2, 0, 0)
        doc_btn_row.setSpacing(8)

        self.refresh_doctor_btn = QPushButton("Refresh Local", doc_card)
        self.refresh_doctor_btn.clicked.connect(self.refresh_local_doctor)
        doc_btn_row.addWidget(self.refresh_doctor_btn)

        self.ping_apis_btn = QPushButton("Ping Live APIs", doc_card)
        self.ping_apis_btn.setProperty("primary", True)
        self.ping_apis_btn.clicked.connect(self.start_api_ping)
        doc_btn_row.addWidget(self.ping_apis_btn)

        self.cancel_ping_btn = QPushButton("Cancel Ping", doc_card)
        self.cancel_ping_btn.setProperty("danger", True)
        self.cancel_ping_btn.setEnabled(False)
        self.cancel_ping_btn.clicked.connect(self.cancel_api_ping)
        doc_btn_row.addWidget(self.cancel_ping_btn)
        doc_btn_row.addStretch(1)
        doc_layout.addLayout(doc_btn_row)

        self._ping_status = QLabel("Local diagnostics ready (offline mode).", doc_card)
        self._ping_status.setWordWrap(True)
        self._ping_status.setProperty("muted", True)
        doc_layout.addWidget(self._ping_status)

        self._ping_progress = QProgressBar(doc_card)
        self._ping_progress.setRange(0, 100)
        self._ping_progress.setValue(0)
        self._ping_progress.setVisible(False)
        doc_layout.addWidget(self._ping_progress)

        self.doctor_table = QTableWidget(0, 3, doc_card)
        self.doctor_table.setHorizontalHeaderLabels(["Component", "Status", "Detail"])
        self.doctor_table.setAlternatingRowColors(True)
        self.doctor_table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.doctor_table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        v_hdr = self.doctor_table.verticalHeader()
        if v_hdr is not None:
            v_hdr.setVisible(False)
        h_hdr = self.doctor_table.horizontalHeader()
        if h_hdr is not None:
            h_hdr.setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
            h_hdr.setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
            h_hdr.setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)
        self.doctor_table.setMinimumHeight(210)
        doc_layout.addWidget(self.doctor_table, 1)

        right_layout.addWidget(doc_card, 1)

        root.addWidget(left_col, 11)
        root.addWidget(right_col, 13)

        self._on_sister_selected("zoe")
        self.refresh_local_doctor()

    @staticmethod
    def _build_sister_meta() -> dict[str, dict[str, Any]]:
        meta: dict[str, dict[str, Any]] = {
            "zoe": {
                "slug": "zoe",
                "sister": "Zoe",
                "coords": (0, 0),
                "signet": "ruby",
                "title": "Central Command Center & Constitutional Lead",
                "role": str(ZOE_COORDINATOR["role"]),
                "privacy_profile": "local coordinator, advisory_only=True, zero sentience claims",
                "council": {"lead": "Zoe", "support": "All 8 Sisters", "verifier": "Constitutional Audit"},
                "implemented": True,
                "subcommand": "zoe",
            }
        }
        for b in list_builds():
            slug = str(b["sister"]).lower()
            meta[slug] = {
                "slug": slug,
                "sister": str(b["sister"]),
                "coords": tuple(b["coords"]),
                "signet": str(b["signet"]),
                "title": str(b["title"]),
                "role": str(b["role"]),
                "privacy_profile": str(b["privacy_profile"]),
                "council": dict(b["council"]),
                "implemented": bool(b["implemented"]),
                "subcommand": str(b["subcommand"]),
            }
        return meta

    def _on_sister_selected(self, slug: str) -> None:
        norm = slug.strip().lower()
        info = self._sister_meta.get(norm, self._sister_meta["zoe"])
        self.honeycomb.set_selected_slug(norm)

        coords = info["coords"]
        self._insp_name.setText(f"{info['sister']} ({coords[0]},{coords[1]})")
        accent = SISTER_COLORS.get(norm, SISTER_COLORS["zoe"])["accent"]
        status_word = "HQ" if norm == "zoe" else ("READY" if info["implemented"] else "PENDING")
        self._insp_badge.set_status(
            f"{info['signet']} | {status_word}",
            "custom",
            custom_hex=accent,
        )
        self._insp_title.setText(clean_str(info["title"]))
        self._insp_role.setText(f"Role: {clean_str(info['role'])}")
        self._insp_privacy.setText(f"Privacy: {clean_str(info['privacy_profile'])}")
        c = info["council"]
        self._insp_council.setText(
            f"Council: Lead={c.get('lead', '?')} | Support={c.get('support', '?')} | "
            f"Verifier={c.get('verifier', '?')}"
        )

        if norm == "zoe":
            self._open_tab_btn.setText("Active HQ View")
            self._open_tab_btn.setEnabled(False)
        else:
            self._open_tab_btn.setText(f"Open {info['sister']} Tab")
            self._open_tab_btn.setEnabled(True)

    def _open_selected_tab(self) -> None:
        slug = self.honeycomb.selected_slug()
        if slug != "zoe":
            self.open_tab_requested.emit(slug)

    def _launch_sister_tab(self, slug: str) -> None:
        self._on_sister_selected(slug)
        self.open_tab_requested.emit(slug)

    def refresh_local_doctor(self) -> None:
        """Run fast offline collect_doctor_report(ping_apis=False) and update UI."""
        report, _exit_code = collect_doctor_report(ping_apis=False)
        self._apply_doctor_report(report)
        self._ping_status.setText("Local diagnostics refreshed (zero network calls).")

    def start_api_ping(self) -> None:
        """Launch asynchronous cancellable live API diagnostics in a background QThread."""
        if self._ping_handle is not None and self._ping_handle.is_running():
            return

        self.ping_apis_btn.setEnabled(False)
        self.refresh_doctor_btn.setEnabled(False)
        self.cancel_ping_btn.setEnabled(True)
        self._ping_progress.setVisible(True)
        self._ping_progress.setRange(0, 0)
        self._ping_status.setText("Probing 5 public scientific/regulatory API endpoints...")

        def _task(token: CancellationToken, progress_cb: ProgressCallback) -> dict[str, Any]:
            progress_cb(15, "Initializing cancellable HTTP client...")
            client = make_cancellable_http_client(token, timeout=4.5, max_retries=1)
            token.raise_if_cancelled()
            progress_cb(40, "Pinging ClinicalTrials, ChEMBL, OpenFDA, RxNorm, UniProt...")
            report, _rc = collect_doctor_report(ping_apis=True, client=client)
            token.raise_if_cancelled()
            progress_cb(100, "API probe complete.")
            return report

        def _on_progress(pct: int, msg: str) -> None:
            if self._ping_progress.maximum() == 0 and pct > 0:
                self._ping_progress.setRange(0, 100)
            self._ping_progress.setValue(pct)
            self._ping_status.setText(clean_str(msg))

        def _on_succeeded(result: Any) -> None:
            if isinstance(result, dict):
                self._apply_doctor_report(result)
                all_ok = bool(result.get("apis", {}).get("all_ok"))
                self._ping_status.setText(
                    "Live API probes complete: 5/5 reachable."
                    if all_ok
                    else "Live API probes complete: one or more endpoints failed."
                )

        def _on_failed(err: str) -> None:
            self._ping_status.setText(clean_str(f"API probe failed: {err}"))

        def _on_cancelled() -> None:
            self._ping_status.setText("Live API probe cancelled by user.")

        def _on_finished() -> None:
            self.ping_apis_btn.setEnabled(True)
            self.refresh_doctor_btn.setEnabled(True)
            self.cancel_ping_btn.setEnabled(False)
            self._ping_progress.setRange(0, 100)
            self._ping_progress.setValue(0)
            self._ping_progress.setVisible(False)
            self._ping_handle = None

        self._ping_handle = run_in_thread(
            _task,
            label="Doctor API Ping",
            tracker=self._tracker,
            parent=self,
            on_progress=_on_progress,
            on_succeeded=_on_succeeded,
            on_failed=_on_failed,
            on_cancelled=_on_cancelled,
            on_finished=_on_finished,
        )

    def cancel_api_ping(self) -> None:
        """Cancel active live API probe cooperatively."""
        if self._ping_handle is not None:
            self._ping_handle.cancel()

    def _apply_doctor_report(self, report: dict[str, Any]) -> None:
        self._last_report = report
        self.doctor_badges.update_from_report(report)

        avail_map: dict[str, bool] = {"zoe": True}
        builds_items = report.get("builds", {}).get("items", [])
        for item in builds_items:
            slug = str(item.get("sister", "")).lower()
            impl = bool(item.get("implemented", False))
            avail_map[slug] = impl
            if slug in self._sister_meta:
                self._sister_meta[slug]["implemented"] = impl
        self.honeycomb.set_availability(avail_map)

        rows: list[tuple[str, str, str]] = [
            (
                "Python",
                "OK" if report.get("python", {}).get("ok") else "FAIL",
                clean_str(report.get("python", {}).get("version", "")),
            ),
        ]
        pkgs = report.get("packages", {})
        for pkg_name in ("PyQt6", "numpy", "scipy", "matplotlib", "pypdf", "torch"):
            info = pkgs.get(pkg_name, {})
            rows.append((pkg_name, clean_str(info.get("status", "?")), ""))

        bio = report.get("bio_bert", {})
        bio_status = "ready" if (bio.get("sys_path_importable") or bio.get("env_installed")) else "fallback"
        rows.append(("bio-bert", bio_status, clean_str(bio.get("path", ""))))

        live = report.get("neuro_oncology_live", {})
        rows.append(
            (
                "neuro_oncology_live",
                "ready" if live.get("exists") else "missing",
                clean_str(live.get("path", "")),
            )
        )

        apis = report.get("apis", {})
        if apis.get("requested"):
            for api_name, api_info in apis.get("endpoints", {}).items():
                st = "OK" if api_info.get("ok") else "FAIL"
                detail = (
                    f"{api_info.get('elapsed_ms', '?')} ms"
                    if api_info.get("ok")
                    else clean_str(api_info.get("error", "error"))
                )
                rows.append((f"API: {api_name}", st, detail))

        self.doctor_table.setRowCount(len(rows))
        for r_idx, (comp, status, detail) in enumerate(rows):
            self.doctor_table.setItem(r_idx, 0, QTableWidgetItem(comp))
            self.doctor_table.setItem(r_idx, 1, QTableWidgetItem(status))
            self.doctor_table.setItem(r_idx, 2, QTableWidgetItem(detail))

    def apply_theme(self, mode: ThemeMode) -> None:
        self._theme = mode
        self.honeycomb.apply_theme(mode)
        self.doctor_badges.apply_theme(mode)
        self._insp_badge.apply_theme(mode)

    def cleanup(self) -> None:
        self.cancel_api_ping()
        if self._ping_handle is not None:
            self._ping_handle.wait(5000)


__all__ = [
    "HEX_SEATS",
    "HoneycombWidget",
    "ZoeCenterTab",
    "axial_to_pixel",
    "hex_polygon",
]
