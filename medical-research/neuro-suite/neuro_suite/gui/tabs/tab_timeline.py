"""Tab 2 (Eliza 0,1): Zero-Cloud Headache/Migraine & Med Timeline + 1-Page PDF."""

from __future__ import annotations

import os
import subprocess
import tempfile
from pathlib import Path
from typing import Any

from pypdf import PdfReader
from PyQt6.QtCore import Qt
from PyQt6.QtGui import QColor, QFont, QImage, QPainter, QPixmap
from PyQt6.QtWidgets import (
    QCheckBox,
    QFileDialog,
    QGridLayout,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QProgressBar,
    QPushButton,
    QSizePolicy,
    QSpinBox,
    QTableWidget,
    QTableWidgetItem,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from neuro_suite.builds.timeline import (
    _format_taper_summary,
    export_pdf,
    import_json_file,
    init_db,
    log_headache,
    log_med,
    summarize_timeline,
)
from neuro_suite.core.formatting import clean_str
from neuro_suite.gui.tabs.base import BaseSisterTab
from neuro_suite.gui.themes import SISTER_COLORS, ThemeMode
from neuro_suite.gui.widgets import StatusBadge, make_card
from neuro_suite.gui.workers import (
    MATPLOTLIB_LOCK,
    CancellationToken,
    ProgressCallback,
    WorkerHandle,
    run_in_thread,
)

_HEADLESS_PLATFORMS = frozenset({"offscreen", "minimal", "minimalegl", "vnc", "linuxfb"})


def _is_headless_platform() -> bool:
    return os.environ.get("QT_QPA_PLATFORM", "").strip().lower() in _HEADLESS_PLATFORMS


def _render_pdf_preview_image(pdf_path: Path) -> QImage:
    """Rasterize 1-page Letter PDF via /usr/bin/pdftoppm, falling back to pypdf summary."""
    pdftoppm_bin = "/usr/bin/pdftoppm"
    if Path(pdftoppm_bin).is_file():
        with tempfile.TemporaryDirectory() as tmpdir:
            out_prefix = Path(tmpdir) / "page"
            proc = subprocess.run(
                [pdftoppm_bin, "-png", "-r", "150", "-singlefile", str(pdf_path), str(out_prefix)],
                capture_output=True,
                text=True,
                timeout=20,
                check=False,
            )
            png_path = Path(tmpdir) / "page.png"
            if proc.returncode == 0 and png_path.is_file():
                img = QImage(str(png_path))
                if not img.isNull() and img.width() >= 150 and img.height() > img.width():
                    return img

    # pypdf fallback: verify page count & extract text into portrait QImage
    extracted = ""
    page_count = 0
    try:
        reader = PdfReader(str(pdf_path))
        page_count = len(reader.pages)
        if page_count > 0:
            extracted = clean_str(reader.pages[0].extract_text() or "", collapse_whitespace=False)
    except Exception as exc:
        extracted = f"PDF preview fallback error: {clean_str(exc)}"

    img = QImage(340, 440, QImage.Format.Format_RGB32)
    img.fill(QColor("#ffffff"))
    painter = QPainter(img)
    painter.setPen(QColor("#0f172a"))
    title_font = QFont("DejaVu Sans", 10)
    title_font.setBold(True)
    painter.setFont(title_font)
    painter.drawText(14, 24, f"Eliza 1-Page Clinician Brief (Pages: {page_count})")
    body_font = QFont("DejaVu Sans", 8)
    painter.setFont(body_font)
    snippet = extracted[:900] if extracted else "(No extractable text)"
    painter.drawText(14, 42, 312, 384, Qt.TextFlag.TextWordWrap, snippet)
    painter.end()
    return img


class TimelineTab(BaseSisterTab):
    """Build 2 (Eliza 0,1): Zero-cloud local SQLite headache/med timeline & 1-page PDF."""

    build_id: int = 2
    sister: str = "Eliza"
    slug: str = "eliza"
    coords: tuple[int, int] = (0, 1)
    subcommand: str = "timeline"
    title: str = "Privacy-First Headache/Migraine & Med Timeline"

    def __init__(
        self,
        *,
        dry_run_shield: bool = False,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(dry_run_shield=dry_run_shield, parent=parent)
        self._theme: ThemeMode = ThemeMode.DARK_OBSERVATORY
        self._active_handle: WorkerHandle | None = None
        self._last_summary: dict[str, Any] | None = None
        self._last_preview_image: QImage | None = None

        root = QVBoxLayout(self)
        root.setContentsMargins(14, 12, 14, 12)
        root.setSpacing(10)

        header_card, header_layout = make_card(
            "Build #2 - Eliza (0,1): Zero-Cloud Headache & Med Timeline",
            self,
        )
        top_row = QHBoxLayout()
        top_row.setContentsMargins(0, 0, 0, 0)
        top_row.setSpacing(8)
        self._sister_badge = StatusBadge(
            "Eliza (0,1) | rose",
            "custom",
            custom_hex=SISTER_COLORS["eliza"]["accent"],
            parent=header_card,
        )
        top_row.addWidget(self._sister_badge)
        self._state_badge = StatusBadge("Zero-Cloud Ready", "neutral", parent=header_card)
        top_row.addWidget(self._state_badge)
        top_row.addStretch(1)
        header_layout.addLayout(top_row)

        intro_lbl = QLabel(
            "Strictly local SQLite diary and Letter-size 1-page clinician visit-prep PDF generator. "
            "No network calls. Rejects personal PII and U+2014 em dashes.",
            header_card,
        )
        intro_lbl.setWordWrap(True)
        intro_lbl.setProperty("secondary", True)
        header_layout.addWidget(intro_lbl)
        root.addWidget(header_card)

        db_card, db_layout = make_card("Local SQLite Database & JSON Import", self)
        db_grid = QGridLayout()
        db_grid.setContentsMargins(0, 0, 0, 0)
        db_grid.setHorizontalSpacing(10)
        db_grid.setVerticalSpacing(8)

        db_grid.addWidget(QLabel("SQLite DB Path:", db_card), 0, 0)
        self.db_input = QLineEdit(db_card)
        self.db_input.setObjectName("eliza_db_input")
        self.db_input.setPlaceholderText("/path/to/timeline.db")
        db_grid.addWidget(self.db_input, 0, 1)
        self.init_btn = QPushButton("Init DB", db_card)
        self.init_btn.setObjectName("eliza_init_btn")
        self.init_btn.clicked.connect(self._on_init_db)
        db_grid.addWidget(self.init_btn, 0, 2)

        db_grid.addWidget(QLabel("Import JSON Path:", db_card), 1, 0)
        self.import_path_input = QLineEdit(db_card)
        self.import_path_input.setObjectName("eliza_import_path_input")
        self.import_path_input.setPlaceholderText("/path/to/events.json")
        db_grid.addWidget(self.import_path_input, 1, 1)
        self.import_btn = QPushButton("Import JSON", db_card)
        self.import_btn.setObjectName("eliza_import_btn")
        self.import_btn.clicked.connect(self._on_import_json)
        db_grid.addWidget(self.import_btn, 1, 2)

        db_grid.addWidget(QLabel("Output PDF Path:", db_card), 2, 0)
        self.out_pdf_input = QLineEdit(db_card)
        self.out_pdf_input.setObjectName("eliza_out_pdf_input")
        self.out_pdf_input.setPlaceholderText("/path/to/visit_brief.pdf")
        db_grid.addWidget(self.out_pdf_input, 2, 1)

        pdf_btn_row = QHBoxLayout()
        pdf_btn_row.setContentsMargins(0, 0, 0, 0)
        pdf_btn_row.setSpacing(6)
        self.summary_btn = QPushButton("Refresh Summary", db_card)
        self.summary_btn.setObjectName("eliza_summary_btn")
        self.summary_btn.clicked.connect(self._on_refresh_summary)
        pdf_btn_row.addWidget(self.summary_btn)
        self.export_pdf_btn = QPushButton("Export PDF", db_card)
        self.export_pdf_btn.setObjectName("eliza_export_pdf_btn")
        self.export_pdf_btn.setProperty("primary", True)
        self.export_pdf_btn.clicked.connect(self._on_export_pdf)
        pdf_btn_row.addWidget(self.export_pdf_btn)
        db_grid.addLayout(pdf_btn_row, 2, 2)

        db_grid.setColumnStretch(1, 1)
        db_layout.addLayout(db_grid)

        self.progress_bar = QProgressBar(db_card)
        self.progress_bar.setObjectName("eliza_progress_bar")
        self.progress_bar.setRange(0, 100)
        self.progress_bar.setValue(0)
        self.progress_bar.setVisible(False)
        db_layout.addWidget(self.progress_bar)

        self.status_label = QLabel(
            "Zero-cloud local SQLite diary ready. Initialize or select a database path.",
            db_card,
        )
        self.status_label.setObjectName("eliza_status_label")
        self.status_label.setWordWrap(True)
        self.status_label.setProperty("secondary", True)
        db_layout.addWidget(self.status_label)
        root.addWidget(db_card)

        entry_row = QHBoxLayout()
        entry_row.setContentsMargins(0, 0, 0, 0)
        entry_row.setSpacing(10)

        hd_card, hd_layout = make_card("Log Headache Event", self)
        hd_grid = QGridLayout()
        hd_grid.setContentsMargins(0, 0, 0, 0)
        hd_grid.setHorizontalSpacing(8)
        hd_grid.setVerticalSpacing(6)

        hd_grid.addWidget(QLabel("Date / ISO:", hd_card), 0, 0)
        self.hd_date_input = QLineEdit(hd_card)
        self.hd_date_input.setObjectName("eliza_hd_date_input")
        self.hd_date_input.setPlaceholderText("YYYY-MM-DD or ISO-8601")
        hd_grid.addWidget(self.hd_date_input, 0, 1)

        hd_grid.addWidget(QLabel("Severity (0-10):", hd_card), 1, 0)
        self.hd_severity_input = QSpinBox(hd_card)
        self.hd_severity_input.setObjectName("eliza_hd_severity_input")
        self.hd_severity_input.setRange(0, 10)
        self.hd_severity_input.setValue(5)
        hd_grid.addWidget(self.hd_severity_input, 1, 1)

        hd_grid.addWidget(QLabel("Triggers:", hd_card), 2, 0)
        self.hd_triggers_input = QLineEdit(hd_card)
        self.hd_triggers_input.setObjectName("eliza_hd_triggers_input")
        self.hd_triggers_input.setPlaceholderText("Comma-separated (e.g. bright_light)")
        hd_grid.addWidget(self.hd_triggers_input, 2, 1)

        self.hd_aura_checkbox = QCheckBox("Visual / Sensory Aura", hd_card)
        self.hd_aura_checkbox.setObjectName("eliza_hd_aura_checkbox")
        hd_grid.addWidget(self.hd_aura_checkbox, 3, 0, 1, 2)

        hd_grid.addWidget(QLabel("Notes:", hd_card), 4, 0)
        self.hd_notes_input = QLineEdit(hd_card)
        self.hd_notes_input.setObjectName("eliza_hd_notes_input")
        self.hd_notes_input.setPlaceholderText("Non-PII notes only")
        hd_grid.addWidget(self.hd_notes_input, 4, 1)

        hd_grid.setColumnStretch(1, 1)
        hd_layout.addLayout(hd_grid)

        hd_btn_row = QHBoxLayout()
        hd_btn_row.setContentsMargins(0, 2, 0, 0)
        self.add_headache_btn = QPushButton("Add Headache", hd_card)
        self.add_headache_btn.setObjectName("eliza_add_headache_btn")
        self.add_headache_btn.clicked.connect(self._on_add_headache)
        hd_btn_row.addWidget(self.add_headache_btn)
        hd_btn_row.addStretch(1)
        hd_layout.addLayout(hd_btn_row)
        entry_row.addWidget(hd_card, 1)

        med_card, med_layout = make_card("Log Medication / Taper Event", self)
        med_grid = QGridLayout()
        med_grid.setContentsMargins(0, 0, 0, 0)
        med_grid.setHorizontalSpacing(8)
        med_grid.setVerticalSpacing(6)

        med_grid.addWidget(QLabel("Date / ISO:", med_card), 0, 0)
        self.med_date_input = QLineEdit(med_card)
        self.med_date_input.setObjectName("eliza_med_date_input")
        self.med_date_input.setPlaceholderText("YYYY-MM-DD or ISO-8601")
        med_grid.addWidget(self.med_date_input, 0, 1)

        med_grid.addWidget(QLabel("Medication:", med_card), 1, 0)
        self.med_name_input = QLineEdit(med_card)
        self.med_name_input.setObjectName("eliza_med_name_input")
        self.med_name_input.setPlaceholderText("e.g. dexamethasone, rimegepant")
        med_grid.addWidget(self.med_name_input, 1, 1)

        med_grid.addWidget(QLabel("Dose:", med_card), 2, 0)
        self.med_dose_input = QLineEdit(med_card)
        self.med_dose_input.setObjectName("eliza_med_dose_input")
        self.med_dose_input.setPlaceholderText("e.g. 4 mg, 75 mg")
        med_grid.addWidget(self.med_dose_input, 2, 1)

        med_grid.addWidget(QLabel("Taper Day:", med_card), 3, 0)
        self.med_taper_input = QSpinBox(med_card)
        self.med_taper_input.setObjectName("eliza_med_taper_input")
        self.med_taper_input.setRange(0, 3650)
        self.med_taper_input.setSpecialValueText("None")
        self.med_taper_input.setValue(0)
        med_grid.addWidget(self.med_taper_input, 3, 1)

        med_grid.setColumnStretch(1, 1)
        med_layout.addLayout(med_grid)
        med_layout.addStretch(1)

        med_btn_row = QHBoxLayout()
        med_btn_row.setContentsMargins(0, 2, 0, 0)
        self.add_med_btn = QPushButton("Add Med", med_card)
        self.add_med_btn.setObjectName("eliza_add_med_btn")
        self.add_med_btn.clicked.connect(self._on_add_med)
        med_btn_row.addWidget(self.add_med_btn)
        med_btn_row.addStretch(1)
        med_layout.addLayout(med_btn_row)
        entry_row.addWidget(med_card, 1)

        root.addLayout(entry_row)

        view_row = QHBoxLayout()
        view_row.setContentsMargins(0, 0, 0, 0)
        view_row.setSpacing(10)

        sum_card, sum_layout = make_card("Medication & Trigger Summary", self)
        self.summary_table = QTableWidget(0, 6, sum_card)
        self.summary_table.setObjectName("eliza_summary_table")
        self.summary_table.setHorizontalHeaderLabels(
            ["Drug", "Dose(s)", "Entries", "Days", "Role / Taper", "Date Range"]
        )
        self.summary_table.setAlternatingRowColors(True)
        self.summary_table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.summary_table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.summary_table.setWordWrap(True)
        v_hdr = self.summary_table.verticalHeader()
        if v_hdr is not None:
            v_hdr.setVisible(False)
        h_hdr = self.summary_table.horizontalHeader()
        if h_hdr is not None:
            h_hdr.setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
            h_hdr.setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
            h_hdr.setSectionResizeMode(2, QHeaderView.ResizeMode.ResizeToContents)
            h_hdr.setSectionResizeMode(3, QHeaderView.ResizeMode.ResizeToContents)
            h_hdr.setSectionResizeMode(4, QHeaderView.ResizeMode.ResizeToContents)
            h_hdr.setSectionResizeMode(5, QHeaderView.ResizeMode.ResizeToContents)
        self.summary_table.setMinimumHeight(165)
        sum_layout.addWidget(self.summary_table)

        self.summary_view = QTextEdit(sum_card)
        self.summary_view.setObjectName("eliza_summary_view")
        self.summary_view.setReadOnly(True)
        self.summary_view.setMinimumHeight(165)
        self.summary_view.setPlainText(
            "Initialize or open a local timeline SQLite database to inspect headache metrics, "
            "top triggers, and steroid taper schedule."
        )
        sum_layout.addWidget(self.summary_view)

        gov_lbl = QLabel(
            "Governance: advisory_only=True | clinical_action_authorized=False | sentience_claimed=False",
            sum_card,
        )
        gov_lbl.setWordWrap(True)
        gov_lbl.setProperty("muted", True)
        sum_layout.addWidget(gov_lbl)
        view_row.addWidget(sum_card, 3)

        pdf_card, pdf_layout = make_card("1-Page PDF Preview", self)
        self.pdf_preview_label = QLabel(
            "1-page clinician PDF preview appears after Export PDF.",
            pdf_card,
        )
        self.pdf_preview_label.setObjectName("eliza_pdf_preview_label")
        self.pdf_preview_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.pdf_preview_label.setWordWrap(True)
        self.pdf_preview_label.setMinimumSize(220, 290)
        self.pdf_preview_label.setSizePolicy(
            QSizePolicy.Policy.Preferred,
            QSizePolicy.Policy.Expanding,
        )
        pdf_layout.addWidget(self.pdf_preview_label, 1)
        view_row.addWidget(pdf_card, 2)

        root.addLayout(view_row, 1)

    def apply_theme(self, mode: ThemeMode) -> None:
        self._theme = mode
        self._sister_badge.apply_theme(mode)
        self._state_badge.apply_theme(mode)

    def _set_status(self, message: str, kind: str = "neutral", badge_text: str | None = None) -> None:
        cleaned = clean_str(message)
        self.status_label.setText(cleaned)
        if badge_text is not None:
            self._state_badge.set_status(badge_text, kind)
        elif kind == "ok":
            self._state_badge.set_status("Complete", "ok")
        elif kind == "err":
            self._state_badge.set_status("Error", "err")
        elif kind == "warn":
            self._state_badge.set_status("Cancelled", "warn")
        elif kind == "info":
            self._state_badge.set_status("Running", "info")
        else:
            self._state_badge.set_status("Zero-Cloud Ready", "neutral")

    def _set_busy(self, busy: bool) -> None:
        for btn in (
            self.init_btn,
            self.import_btn,
            self.add_headache_btn,
            self.add_med_btn,
            self.summary_btn,
            self.export_pdf_btn,
        ):
            btn.setEnabled(not busy)
        self.progress_bar.setVisible(busy)
        if busy:
            self.progress_bar.setRange(0, 0)
        else:
            self.progress_bar.setRange(0, 100)
            self.progress_bar.setValue(0)

    def _resolve_pdf_export_path(self) -> Path | None:
        raw = self.out_pdf_input.text().strip()
        if raw:
            target = Path(raw)
            if target.exists() and target.is_dir():
                self._set_status(
                    f"ValidationError: PDF export path points to an existing directory: {target}",
                    kind="err",
                )
                return None
            return target
        if _is_headless_platform() or self.dry_run_shield:
            self._set_status(
                "ValidationError: PDF export path must not be empty in headless or dry-run mode.",
                kind="err",
            )
            return None
        chosen, _ = QFileDialog.getSaveFileName(
            self,
            "Save 1-Page Clinician PDF",
            "",
            "PDF Files (*.pdf);;All Files (*)",
        )
        if not chosen.strip():
            return None
        target = Path(chosen.strip())
        self.out_pdf_input.setText(str(target))
        return target

    def _run_db_worker(
        self,
        *,
        label: str,
        task_fn: Any,
        on_done: Any,
    ) -> None:
        if self._active_handle is not None and self._active_handle.is_running():
            return
        self._set_busy(True)
        self._set_status(f"{label}...", kind="info", badge_text="Working")

        def _on_progress(pct: int, msg: str) -> None:
            if self.progress_bar.maximum() == 0:
                self.progress_bar.setRange(0, 100)
            self.progress_bar.setValue(pct)
            self.status_label.setText(clean_str(msg))

        def _on_failed(err: str) -> None:
            self._set_status(f"Error: {err}", kind="err")

        def _on_cancelled() -> None:
            self._set_status(f"{label} cancelled.", kind="warn")

        def _on_finished() -> None:
            self._active_handle = None
            self._set_busy(False)

        self._active_handle = run_in_thread(
            task_fn,
            label=label,
            tracker=self.worker_tracker,
            parent=self,
            on_progress=_on_progress,
            on_succeeded=on_done,
            on_failed=_on_failed,
            on_cancelled=_on_cancelled,
            on_finished=_on_finished,
        )

    def _on_init_db(self) -> None:
        db_raw = self.db_input.text().strip()

        def _task(token: CancellationToken, progress_cb: ProgressCallback) -> dict[str, Any]:
            token.raise_if_cancelled()
            progress_cb(30, "Initializing local SQLite timeline database...")
            res = init_db(db_raw)
            token.raise_if_cancelled()
            progress_cb(90, "Database ready.")
            return res

        def _done(res: Any) -> None:
            if isinstance(res, dict):
                self._set_status(
                    f"Initialized zero-cloud SQLite timeline DB: {res.get('db_path', db_raw)}",
                    kind="ok",
                    badge_text="DB Ready",
                )

        self._run_db_worker(label="Eliza Init DB", task_fn=_task, on_done=_done)

    def _on_import_json(self) -> None:
        db_raw = self.db_input.text().strip()
        import_raw = self.import_path_input.text().strip()

        def _task(
            token: CancellationToken,
            progress_cb: ProgressCallback,
        ) -> tuple[dict[str, Any], dict[str, Any]]:
            token.raise_if_cancelled()
            progress_cb(35, "Importing events JSON into SQLite...")
            imp_res = import_json_file(db_raw, import_raw)
            token.raise_if_cancelled()
            progress_cb(75, "Summarizing timeline...")
            summary = summarize_timeline(db_raw)
            return imp_res, summary

        def _done(payload: Any) -> None:
            if isinstance(payload, tuple) and len(payload) == 2:
                imp_res, summary = payload
                if isinstance(summary, dict):
                    self._apply_summary(summary)
                hd_n = imp_res.get("imported_headache_events", 0)
                med_n = imp_res.get("imported_medication_events", 0)
                self._set_status(
                    f"Imported {hd_n} headache and {med_n} medication event(s).",
                    kind="ok",
                    badge_text="Imported",
                )

        self._run_db_worker(label="Eliza Import JSON", task_fn=_task, on_done=_done)

    def _on_add_headache(self) -> None:
        db_raw = self.db_input.text().strip()
        ts_raw = self.hd_date_input.text().strip()
        severity = int(self.hd_severity_input.value())
        aura = bool(self.hd_aura_checkbox.isChecked())
        # Pass raw triggers and notes directly so backend validates PII and U+2014 em dashes.
        triggers_raw = self.hd_triggers_input.text()
        notes_raw = self.hd_notes_input.text()

        def _task(
            token: CancellationToken,
            progress_cb: ProgressCallback,
        ) -> tuple[dict[str, Any], dict[str, Any]]:
            token.raise_if_cancelled()
            progress_cb(40, "Recording headache event...")
            log_res = log_headache(
                db_raw,
                timestamp=ts_raw,
                severity=severity,
                aura=aura,
                triggers=triggers_raw,
                notes=notes_raw,
            )
            token.raise_if_cancelled()
            summary = summarize_timeline(db_raw)
            return log_res, summary

        def _done(payload: Any) -> None:
            if isinstance(payload, tuple) and len(payload) == 2:
                log_res, summary = payload
                if isinstance(summary, dict):
                    self._apply_summary(summary)
                self._set_status(
                    f"Logged headache #{log_res.get('id', '?')} on {log_res.get('event_date', ts_raw)} "
                    f"(severity {log_res.get('severity', severity)}).",
                    kind="ok",
                    badge_text="Headache Logged",
                )

        self._run_db_worker(label="Eliza Log Headache", task_fn=_task, on_done=_done)

    def _on_add_med(self) -> None:
        db_raw = self.db_input.text().strip()
        ts_raw = self.med_date_input.text().strip()
        # Pass raw medication name and dose directly for backend PII and U+2014 validation.
        drug_raw = self.med_name_input.text()
        dose_raw = self.med_dose_input.text()
        taper_val = int(self.med_taper_input.value())
        taper_day: int | None = None if taper_val <= 0 else taper_val

        def _task(
            token: CancellationToken,
            progress_cb: ProgressCallback,
        ) -> tuple[dict[str, Any], dict[str, Any]]:
            token.raise_if_cancelled()
            progress_cb(40, "Recording medication event...")
            log_res = log_med(
                db_raw,
                timestamp=ts_raw,
                drug=drug_raw,
                dose=dose_raw,
                taper_day=taper_day,
            )
            token.raise_if_cancelled()
            summary = summarize_timeline(db_raw)
            return log_res, summary

        def _done(payload: Any) -> None:
            if isinstance(payload, tuple) and len(payload) == 2:
                log_res, summary = payload
                if isinstance(summary, dict):
                    self._apply_summary(summary)
                self._set_status(
                    f"Logged medication #{log_res.get('id', '?')}: {log_res.get('drug', '')} "
                    f"{log_res.get('dose', '')}.",
                    kind="ok",
                    badge_text="Med Logged",
                )

        self._run_db_worker(label="Eliza Log Med", task_fn=_task, on_done=_done)

    def _on_refresh_summary(self) -> None:
        db_raw = self.db_input.text().strip()

        def _task(token: CancellationToken, progress_cb: ProgressCallback) -> dict[str, Any]:
            token.raise_if_cancelled()
            progress_cb(50, "Computing local timeline summary...")
            summary = summarize_timeline(db_raw)
            token.raise_if_cancelled()
            return summary

        def _done(summary: Any) -> None:
            if isinstance(summary, dict):
                self._apply_summary(summary)
                self._set_status(
                    f"Summary refreshed: {summary.get('headache_count', 0)} headache(s), "
                    f"{summary.get('med_event_count', 0)} medication event(s).",
                    kind="ok",
                    badge_text="Summary Ready",
                )

        self._run_db_worker(label="Eliza Refresh Summary", task_fn=_task, on_done=_done)

    def _on_export_pdf(self) -> None:
        db_raw = self.db_input.text().strip()
        target_pdf = self._resolve_pdf_export_path()
        if target_pdf is None:
            return

        def _task(
            token: CancellationToken,
            progress_cb: ProgressCallback,
        ) -> tuple[dict[str, Any], QImage]:
            token.raise_if_cancelled()
            progress_cb(30, "Rendering 1-page Letter clinician PDF...")
            with MATPLOTLIB_LOCK:
                token.raise_if_cancelled()
                res = export_pdf(db_raw, target_pdf, label="DEMO_CASE_01")
            token.raise_if_cancelled()
            progress_cb(75, "Rasterizing inline PDF preview via pdftoppm...")
            img = _render_pdf_preview_image(target_pdf)
            token.raise_if_cancelled()
            return res, img

        def _done(payload: Any) -> None:
            if isinstance(payload, tuple) and len(payload) == 2:
                res, img = payload
                if isinstance(res, dict) and isinstance(res.get("summary"), dict):
                    self._apply_summary(res["summary"])
                if isinstance(img, QImage) and not img.isNull():
                    self._last_preview_image = img
                    pm = QPixmap.fromImage(img)
                    if not pm.isNull():
                        scaled_w = max(240, min(360, pm.width()))
                        pm_scaled = pm.scaledToWidth(
                            scaled_w,
                            Qt.TransformationMode.SmoothTransformation,
                        )
                        self.pdf_preview_label.setPixmap(pm_scaled)
                self._set_status(
                    f"Exported 1-page PDF to {target_pdf} and rendered inline preview.",
                    kind="ok",
                    badge_text="PDF Preview Ready",
                )

        self._run_db_worker(label="Eliza Export PDF", task_fn=_task, on_done=_done)

    def _apply_summary(self, summary: dict[str, Any]) -> None:
        self._last_summary = summary
        med_metrics = summary.get("medication_metrics", {})
        by_drug = med_metrics.get("by_drug", []) if isinstance(med_metrics, dict) else []

        self.summary_table.setRowCount(0)
        for row_idx, item in enumerate(by_drug):
            if not isinstance(item, dict):
                continue
            self.summary_table.insertRow(row_idx)
            doses_str = ", ".join(clean_str(d) for d in item.get("doses", []))
            taper_days = item.get("taper_days", [])
            role_str = clean_str(item.get("role", ""))
            if taper_days:
                role_str = f"{role_str} (Days {','.join(str(d) for d in taper_days)})"
            date_rng = f"{clean_str(item.get('first_date', ''))} to {clean_str(item.get('last_date', ''))}"
            cells = [
                clean_str(item.get("drug", "")),
                doses_str,
                str(item.get("entries", 0)),
                str(item.get("distinct_days", 0)),
                role_str,
                date_rng,
            ]
            for col_idx, val in enumerate(cells):
                tbl_item = QTableWidgetItem(val)
                if col_idx in (2, 3):
                    tbl_item.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
                self.summary_table.setItem(row_idx, col_idx, tbl_item)

        hm = summary.get("headache_metrics", {})
        dw = summary.get("date_window", {})
        triggers = hm.get("top_triggers", []) if isinstance(hm, dict) else []
        trig_str = (
            ", ".join(f"{clean_str(t.get('trigger'))} ({t.get('count')})" for t in triggers[:6])
            if triggers
            else "None recorded"
        )
        taper_sched = (
            med_metrics.get("steroid_taper_schedule", [])
            if isinstance(med_metrics, dict)
            else []
        )
        taper_lines = _format_taper_summary(taper_sched if isinstance(taper_sched, list) else [])

        med_lines = [
            f"  - {clean_str(d.get('drug'))} ({', '.join(clean_str(x) for x in d.get('doses', []))}, "
            f"{d.get('entries', 0)}x, {clean_str(d.get('role'))})"
            for d in by_drug
            if isinstance(d, dict)
        ] or ["  - None recorded"]

        lines = [
            f"Date Window: {clean_str(dw.get('start', 'N/A'))} to {clean_str(dw.get('end', 'N/A'))} "
            f"(span {dw.get('span_days', 0)} day(s))",
            f"Headache Entries: {hm.get('total_entries', 0)} | Attack Days: {hm.get('attack_days', 0)} | "
            f"Severe Days (>=7): {hm.get('severe_days', 0)}",
            f"Peak Severity: {hm.get('peak_severity', 'N/A')} | Mean Severity: {hm.get('mean_severity', 'N/A')} | "
            f"Aura Events: {hm.get('aura_count', 0)}",
            f"Top Triggers: {trig_str}",
            f"Medication Events: {med_metrics.get('total_entries', 0)} | Med Days: {med_metrics.get('total_med_days', 0)} | "
            f"Acute Rescue Days: {med_metrics.get('acute_med_days', 0)}",
            "Active Medications:",
            *med_lines,
            "Steroid Taper Summary:",
            *[f"  - {clean_str(tl)}" for tl in taper_lines],
            "Boundary: advisory_only=True | clinical_action_authorized=False | sentience_claimed=False",
        ]
        self.summary_view.setPlainText("\n".join(lines))


__all__ = ["TimelineTab"]
