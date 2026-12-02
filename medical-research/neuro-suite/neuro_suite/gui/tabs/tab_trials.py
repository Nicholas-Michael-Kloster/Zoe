"""Tab 1 (Gemma 0,-1): U.S. Brain Tumor Clinical Trial & Biomarker Matcher."""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import (
    QComboBox,
    QFileDialog,
    QGridLayout,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QProgressBar,
    QPushButton,
    QSpinBox,
    QTableWidget,
    QTableWidgetItem,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from neuro_suite.builds.trials import (
    VALID_PHASES,
    render_brief,
    render_pdf_brief,
    search_trials,
    validate_search_params,
)
from neuro_suite.core.formatting import clean_str
from neuro_suite.core.validation import ValidationError
from neuro_suite.gui.tabs.base import BaseSisterTab
from neuro_suite.gui.themes import SISTER_COLORS, ThemeMode
from neuro_suite.gui.widgets import JsonMarkdownExportBar, StatusBadge, make_card
from neuro_suite.gui.workers import (
    MATPLOTLIB_LOCK,
    CancellationToken,
    ProgressCallback,
    WorkerHandle,
    make_cancellable_http_client,
    run_in_thread,
)

_HEADLESS_PLATFORMS = frozenset({"offscreen", "minimal", "minimalegl", "vnc", "linuxfb"})


def _is_headless_platform() -> bool:
    return os.environ.get("QT_QPA_PLATFORM", "").strip().lower() in _HEADLESS_PLATFORMS


class TrialsTab(BaseSisterTab):
    """Build 1 (Gemma 0,-1): ClinicalTrials.gov v2 & cached U.S. brain tumor trial matcher."""

    build_id: int = 1
    sister: str = "Gemma"
    slug: str = "gemma"
    coords: tuple[int, int] = (0, -1)
    subcommand: str = "trials"
    title: str = "U.S. Brain Tumor Clinical Trial & Biomarker Matcher"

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
        self._trials: list[dict[str, Any]] = []

        root = QVBoxLayout(self)
        root.setContentsMargins(14, 12, 14, 12)
        root.setSpacing(10)

        header_card, header_layout = make_card(
            "Build #1 - Gemma (0,-1): Clinical Trial & Biomarker Matcher",
            self,
        )
        top_row = QHBoxLayout()
        top_row.setContentsMargins(0, 0, 0, 0)
        top_row.setSpacing(8)

        accent = SISTER_COLORS["gemma"]["accent"]
        self._sister_badge = StatusBadge(
            "Gemma (0,-1) | amber",
            "custom",
            custom_hex=accent,
            parent=header_card,
        )
        top_row.addWidget(self._sister_badge)

        self._state_badge = StatusBadge("Idle", "neutral", parent=header_card)
        top_row.addWidget(self._state_badge)
        top_row.addStretch(1)
        header_layout.addLayout(top_row)

        intro_lbl = QLabel(
            "Query actively recruiting U.S. brain tumor trials from NIH ClinicalTrials.gov v2 "
            "or a local JSON cache. Non-clinical research discovery only.",
            header_card,
        )
        intro_lbl.setWordWrap(True)
        intro_lbl.setProperty("secondary", True)
        header_layout.addWidget(intro_lbl)
        root.addWidget(header_card)

        form_card, form_layout = make_card("Search Parameters", self)
        grid = QGridLayout()
        grid.setContentsMargins(0, 0, 0, 0)
        grid.setHorizontalSpacing(10)
        grid.setVerticalSpacing(8)

        lbl_tumor = QLabel("Tumor / Condition:", form_card)
        self.tumor_input = QLineEdit(form_card)
        self.tumor_input.setObjectName("gemma_tumor_input")
        self.tumor_input.setPlaceholderText("e.g. glioma, meningioma, glioblastoma")
        grid.addWidget(lbl_tumor, 0, 0)
        grid.addWidget(self.tumor_input, 0, 1)

        lbl_marker = QLabel("Biomarker / Therapy:", form_card)
        self.marker_input = QLineEdit(form_card)
        self.marker_input.setObjectName("gemma_marker_input")
        self.marker_input.setPlaceholderText("Optional (e.g. IDH1, NF2, vorasidenib)")
        grid.addWidget(lbl_marker, 0, 2)
        grid.addWidget(self.marker_input, 0, 3)

        lbl_state = QLabel("U.S. State:", form_card)
        self.state_input = QLineEdit(form_card)
        self.state_input.setObjectName("gemma_state_input")
        self.state_input.setPlaceholderText("Optional (e.g. CA, MO, Massachusetts)")
        grid.addWidget(lbl_state, 1, 0)
        grid.addWidget(self.state_input, 1, 1)

        lbl_phase = QLabel("Phase:", form_card)
        self.phase_combo = QComboBox(form_card)
        self.phase_combo.setObjectName("gemma_phase_input")
        self.phase_combo.addItem("Any Phase", "")
        for phase_name in VALID_PHASES:
            self.phase_combo.addItem(phase_name, phase_name)
        grid.addWidget(lbl_phase, 1, 2)
        grid.addWidget(self.phase_combo, 1, 3)

        lbl_limit = QLabel("Max Results:", form_card)
        self.limit_spin = QSpinBox(form_card)
        self.limit_spin.setObjectName("gemma_limit_input")
        self.limit_spin.setRange(1, 50)
        self.limit_spin.setValue(15)
        grid.addWidget(lbl_limit, 2, 0)
        grid.addWidget(self.limit_spin, 2, 1)

        lbl_cache = QLabel("Local Cache JSON:", form_card)
        self.cache_input = QLineEdit(form_card)
        self.cache_input.setObjectName("gemma_cache_input")
        self.cache_input.setPlaceholderText("Optional local JSON cache path (live API if blank)")
        grid.addWidget(lbl_cache, 2, 2)
        grid.addWidget(self.cache_input, 2, 3)

        grid.setColumnStretch(1, 1)
        grid.setColumnStretch(3, 1)
        form_layout.addLayout(grid)

        action_row = QHBoxLayout()
        action_row.setContentsMargins(0, 4, 0, 0)
        action_row.setSpacing(8)

        self.run_btn = QPushButton("Search Trials", form_card)
        self.run_btn.setObjectName("gemma_run_btn")
        self.run_btn.setProperty("primary", True)
        self.run_btn.clicked.connect(self._on_search_clicked)
        action_row.addWidget(self.run_btn)

        self.cancel_btn = QPushButton("Cancel", form_card)
        self.cancel_btn.setObjectName("gemma_cancel_btn")
        self.cancel_btn.setProperty("danger", True)
        self.cancel_btn.setEnabled(False)
        self.cancel_btn.clicked.connect(self._on_cancel_clicked)
        action_row.addWidget(self.cancel_btn)

        action_row.addStretch(1)
        form_layout.addLayout(action_row)

        self.progress_bar = QProgressBar(form_card)
        self.progress_bar.setObjectName("gemma_progress_bar")
        self.progress_bar.setRange(0, 100)
        self.progress_bar.setValue(0)
        self.progress_bar.setVisible(False)
        form_layout.addWidget(self.progress_bar)

        self.status_label = QLabel(
            "Ready. Enter a tumor condition (and optional local cache) and click Search Trials.",
            form_card,
        )
        self.status_label.setObjectName("gemma_status_label")
        self.status_label.setWordWrap(True)
        self.status_label.setProperty("secondary", True)
        form_layout.addWidget(self.status_label)
        root.addWidget(form_card)

        results_card, results_layout = make_card("Matched Trials & Selected Study Detail", self)
        self.results_table = QTableWidget(0, 6, results_card)
        self.results_table.setObjectName("gemma_results_table")
        self.results_table.setHorizontalHeaderLabels(
            ["NCT ID", "Phase(s)", "Status", "Title", "Sponsor", "U.S. Sites"]
        )
        self.results_table.setAlternatingRowColors(True)
        self.results_table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.results_table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.results_table.setSelectionMode(QTableWidget.SelectionMode.SingleSelection)
        self.results_table.setWordWrap(True)
        v_hdr = self.results_table.verticalHeader()
        if v_hdr is not None:
            v_hdr.setVisible(False)
        h_hdr = self.results_table.horizontalHeader()
        if h_hdr is not None:
            h_hdr.setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
            h_hdr.setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
            h_hdr.setSectionResizeMode(2, QHeaderView.ResizeMode.ResizeToContents)
            h_hdr.setSectionResizeMode(3, QHeaderView.ResizeMode.Stretch)
            h_hdr.setSectionResizeMode(4, QHeaderView.ResizeMode.ResizeToContents)
            h_hdr.setSectionResizeMode(5, QHeaderView.ResizeMode.ResizeToContents)
        self.results_table.setMinimumHeight(200)
        self.results_table.cellClicked.connect(self._on_cell_clicked)
        self.results_table.itemSelectionChanged.connect(self._on_selection_changed)
        results_layout.addWidget(self.results_table)

        detail_hdr = QLabel("Selected Trial Inspector:", results_card)
        detail_hdr.setProperty("secondary", True)
        results_layout.addWidget(detail_hdr)

        self.detail_view = QTextEdit(results_card)
        self.detail_view.setObjectName("gemma_detail_view")
        self.detail_view.setReadOnly(True)
        self.detail_view.setMinimumHeight(165)
        self.detail_view.setPlainText(
            "Select a trial row above to inspect NCT ID, recruiting U.S. sites, "
            "interventions, contacts, and eligibility excerpt."
        )
        results_layout.addWidget(self.detail_view)
        root.addWidget(results_card, 1)

        export_card, export_layout = make_card("Export Trial Brief (JSON, Markdown, 1-Page PDF)", self)
        exp_grid = QGridLayout()
        exp_grid.setContentsMargins(0, 0, 0, 0)
        exp_grid.setHorizontalSpacing(10)
        exp_grid.setVerticalSpacing(8)

        exp_grid.addWidget(QLabel("JSON Path:", export_card), 0, 0)
        self.out_json_input = QLineEdit(export_card)
        self.out_json_input.setObjectName("gemma_out_json_input")
        self.out_json_input.setPlaceholderText("Output JSON path (e.g. /path/to/trials.json)")
        exp_grid.addWidget(self.out_json_input, 0, 1)
        self.export_json_btn = QPushButton("Export JSON", export_card)
        self.export_json_btn.setObjectName("gemma_export_json_btn")
        self.export_json_btn.clicked.connect(self._on_export_json)
        exp_grid.addWidget(self.export_json_btn, 0, 2)

        exp_grid.addWidget(QLabel("Markdown Path:", export_card), 1, 0)
        self.out_md_input = QLineEdit(export_card)
        self.out_md_input.setObjectName("gemma_out_md_input")
        self.out_md_input.setPlaceholderText("Output Markdown path (e.g. /path/to/trials.md)")
        exp_grid.addWidget(self.out_md_input, 1, 1)
        self.export_md_btn = QPushButton("Export Markdown", export_card)
        self.export_md_btn.setObjectName("gemma_export_md_btn")
        self.export_md_btn.clicked.connect(self._on_export_markdown)
        exp_grid.addWidget(self.export_md_btn, 1, 2)

        exp_grid.addWidget(QLabel("1-Page PDF Path:", export_card), 2, 0)
        self.out_pdf_input = QLineEdit(export_card)
        self.out_pdf_input.setObjectName("gemma_out_pdf_input")
        self.out_pdf_input.setPlaceholderText("Output 1-page PDF path (e.g. /path/to/trials.pdf)")
        exp_grid.addWidget(self.out_pdf_input, 2, 1)
        self.export_pdf_btn = QPushButton("Export PDF", export_card)
        self.export_pdf_btn.setObjectName("gemma_export_pdf_btn")
        self.export_pdf_btn.clicked.connect(self._on_export_pdf)
        exp_grid.addWidget(self.export_pdf_btn, 2, 2)

        exp_grid.setColumnStretch(1, 1)
        export_layout.addLayout(exp_grid)

        gov_lbl = QLabel(
            "Governance: advisory_only=True | clinical_action_authorized=False | sentience_claimed=False",
            export_card,
        )
        gov_lbl.setWordWrap(True)
        gov_lbl.setProperty("muted", True)
        export_layout.addWidget(gov_lbl)
        root.addWidget(export_card)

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
            self._state_badge.set_status("Idle", "neutral")

    def _set_busy(self, busy: bool) -> None:
        self.run_btn.setEnabled(not busy)
        self.export_pdf_btn.setEnabled(not busy)
        self.cancel_btn.setEnabled(busy)
        self.progress_bar.setVisible(busy)
        if not busy:
            self.progress_bar.setRange(0, 100)
            self.progress_bar.setValue(0)
        else:
            self.progress_bar.setRange(0, 0)

    def _resolve_export_path(
        self,
        line_edit: QLineEdit,
        *,
        label: str,
        file_filter: str,
    ) -> Path | None:
        raw = line_edit.text().strip()
        if raw:
            target = Path(raw)
            if target.exists() and target.is_dir():
                self._set_status(
                    f"ValidationError: {label} points to an existing directory: {target}",
                    kind="err",
                )
                return None
            return target
        if _is_headless_platform() or self.dry_run_shield:
            self._set_status(
                f"ValidationError: {label} must not be empty in headless or dry-run mode.",
                kind="err",
            )
            return None
        chosen, _ = QFileDialog.getSaveFileName(self, f"Save {label}", "", file_filter)
        if not chosen.strip():
            return None
        target = Path(chosen.strip())
        line_edit.setText(str(target))
        return target

    def _on_search_clicked(self) -> None:
        if self._active_handle is not None and self._active_handle.is_running():
            return

        tumor_raw = self.tumor_input.text()
        marker_raw = self.marker_input.text().strip() or None
        state_raw = self.state_input.text().strip() or None
        phase_data = str(self.phase_combo.currentData() or "").strip()
        phase_raw: str | None = phase_data if phase_data else None
        limit_val = int(self.limit_spin.value())
        cache_raw = self.cache_input.text().strip() or None

        try:
            tumor_clean, marker_clean, state_clean, phase_clean, limit_int = (
                validate_search_params(tumor_raw, marker_raw, state_raw, phase_raw, limit_val)
            )
        except ValidationError as exc:
            self._set_status(f"ValidationError: {exc}", kind="err")
            return

        if cache_raw is not None:
            cp = Path(cache_raw)
            if cp.exists() and cp.is_dir():
                self._set_status(
                    f"ValidationError: Cache path points to a directory: {cp}",
                    kind="err",
                )
                return

        self._set_busy(True)
        mode_lbl = "cached JSON" if cache_raw is not None else "live ClinicalTrials.gov v2"
        self._set_status(f"Searching trials ({mode_lbl})...", kind="info", badge_text="Searching")

        def _task(token: CancellationToken, progress_cb: ProgressCallback) -> dict[str, Any]:
            token.raise_if_cancelled()
            progress_cb(15, f"Querying {mode_lbl}...")
            client = (
                make_cancellable_http_client(token, timeout=10.0, max_retries=1)
                if cache_raw is None
                else None
            )
            res = search_trials(
                tumor_clean,
                marker=marker_clean,
                state=state_clean,
                phase=phase_clean,
                limit=limit_int,
                cache_path=cache_raw,
                client=client,
            )
            token.raise_if_cancelled()
            progress_cb(95, "Formatting trial results...")
            return res

        def _on_progress(pct: int, msg: str) -> None:
            if self.progress_bar.maximum() == 0:
                self.progress_bar.setRange(0, 100)
            self.progress_bar.setValue(pct)
            self.status_label.setText(clean_str(msg))

        def _on_succeeded(res: Any) -> None:
            if not isinstance(res, dict):
                self._set_status("Error: Unexpected response payload from trial search.", kind="err")
                return
            self._last_result = res
            trials_raw = res.get("trials", [])
            self._trials = [dict(t) for t in trials_raw if isinstance(t, dict)]
            self._populate_results_table()
            src = "cached" if res.get("cache_used") else "live API"
            self._set_status(
                f"Found {len(self._trials)} matching U.S. trial(s) ({src}).",
                kind="ok",
                badge_text=f"{len(self._trials)} Match(es)",
            )

        def _on_failed(err: str) -> None:
            self._set_status(f"Search failed: {err}", kind="err")

        def _on_cancelled() -> None:
            self._set_status("Trial search cancelled by user.", kind="warn")

        def _on_finished() -> None:
            self._active_handle = None
            self._set_busy(False)

        self._active_handle = run_in_thread(
            _task,
            label="Gemma Trial Search",
            tracker=self.worker_tracker,
            parent=self,
            on_progress=_on_progress,
            on_succeeded=_on_succeeded,
            on_failed=_on_failed,
            on_cancelled=_on_cancelled,
            on_finished=_on_finished,
        )

    def _on_cancel_clicked(self) -> None:
        if self._active_handle is not None and self._active_handle.is_running():
            self._active_handle.cancel()
            self._set_status("Cancelling trial search...", kind="warn", badge_text="Cancelling")

    def _populate_results_table(self) -> None:
        self.results_table.setRowCount(0)
        for row_idx, trial in enumerate(self._trials):
            self.results_table.insertRow(row_idx)
            nct_id = clean_str(trial.get("nct_id", ""))
            phases = ", ".join(clean_str(p) for p in trial.get("phases", [])) or "NA"
            status = clean_str(trial.get("status", ""))
            title = clean_str(trial.get("title", ""))
            sponsor = clean_str(trial.get("sponsor", ""))
            us_sites = str(trial.get("us_site_count", 0))
            cells = [nct_id, phases, status, title, sponsor, us_sites]
            for col_idx, val in enumerate(cells):
                item = QTableWidgetItem(val)
                if col_idx == 5:
                    item.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
                self.results_table.setItem(row_idx, col_idx, item)

        if self._trials:
            self.results_table.selectRow(0)
            self._populate_detail_for_row(0)
        else:
            self.detail_view.setPlainText(
                "No actively recruiting U.S. trials matched all filters. "
                "Try broadening marker, phase, or state."
            )

    def _on_cell_clicked(self, row: int, _col: int) -> None:
        self._populate_detail_for_row(row)

    def _on_selection_changed(self) -> None:
        row = self.results_table.currentRow()
        if row >= 0:
            self._populate_detail_for_row(row)

    def _populate_detail_for_row(self, row: int) -> None:
        if row < 0 or row >= len(self._trials):
            return
        t = self._trials[row]
        phases = ", ".join(clean_str(p) for p in t.get("phases", [])) or "NA"
        states = ", ".join(clean_str(s) for s in t.get("us_states", [])) or "N/A"
        sites = [clean_str(s) for s in t.get("matching_sites", []) if clean_str(s)]
        interventions = [clean_str(iv) for iv in t.get("interventions", []) if clean_str(iv)]
        conditions = [clean_str(c) for c in t.get("conditions", []) if clean_str(c)]
        contacts = [clean_str(c) for c in t.get("central_contacts", []) if clean_str(c)]
        enrollment = t.get("enrollment")
        enrollment_str = str(enrollment) if enrollment is not None else "N/A"

        lines = [
            f"NCT ID: {clean_str(t.get('nct_id', ''))}",
            f"URL: {clean_str(t.get('url', ''))}",
            f"Title: {clean_str(t.get('title', ''))}",
            f"Phases: {phases} | Status: {clean_str(t.get('status', ''))} | Target Enrollment: {enrollment_str}",
            f"Sponsor: {clean_str(t.get('sponsor', 'Unspecified'))}",
            f"U.S. Sites ({t.get('us_site_count', 0)}): {states}",
        ]
        if sites:
            lines.append(f"Matching Sites: {'; '.join(sites[:5])}")
        if interventions:
            lines.append(f"Interventions: {'; '.join(interventions)}")
        if conditions:
            lines.append(f"Conditions: {'; '.join(conditions)}")
        if contacts:
            lines.append(f"Central Contacts: {'; '.join(contacts[:2])}")
        if t.get("min_age"):
            lines.append(f"Minimum Age: {clean_str(t.get('min_age'))}")
        if t.get("primary_completion"):
            lines.append(f"Primary Completion: {clean_str(t.get('primary_completion'))}")
        if t.get("eligibility_excerpt"):
            lines.append(f"Eligibility Excerpt: {clean_str(t.get('eligibility_excerpt'))}")
        lines.append(
            "Boundary: advisory_only=True | clinical_action_authorized=False | sentience_claimed=False"
        )
        self.detail_view.setPlainText("\n".join(lines))

    def _on_export_json(self) -> None:
        if self._last_result is None:
            self._set_status("ValidationError: Run a trial search before exporting JSON.", kind="err")
            return
        target = self._resolve_export_path(
            self.out_json_input,
            label="JSON export path",
            file_filter="JSON Files (*.json);;All Files (*)",
        )
        if target is None:
            return
        try:
            written = JsonMarkdownExportBar.write_json_file(target, self._last_result)
        except (ValidationError, ValueError, OSError) as exc:
            self._set_status(f"JSON export error: {exc}", kind="err")
            return
        self._set_status(f"Exported JSON to {written}", kind="ok", badge_text="JSON Saved")

    def _on_export_markdown(self) -> None:
        if self._last_result is None:
            self._set_status(
                "ValidationError: Run a trial search before exporting Markdown.",
                kind="err",
            )
            return
        target = self._resolve_export_path(
            self.out_md_input,
            label="Markdown export path",
            file_filter="Markdown Files (*.md);;All Files (*)",
        )
        if target is None:
            return
        try:
            md_text = render_brief(self._last_result)
            written = JsonMarkdownExportBar.write_markdown_file(target, md_text)
        except (ValidationError, ValueError, OSError) as exc:
            self._set_status(f"Markdown export error: {exc}", kind="err")
            return
        self._set_status(f"Exported Markdown to {written}", kind="ok", badge_text="MD Saved")

    def _on_export_pdf(self) -> None:
        if self._active_handle is not None and self._active_handle.is_running():
            return
        if self._last_result is None:
            self._set_status("ValidationError: Run a trial search before exporting PDF.", kind="err")
            return
        target = self._resolve_export_path(
            self.out_pdf_input,
            label="PDF export path",
            file_filter="PDF Files (*.pdf);;All Files (*)",
        )
        if target is None:
            return

        payload_snapshot = dict(self._last_result)
        self._set_busy(True)
        self._set_status("Rendering 1-page Letter PDF brief...", kind="info", badge_text="Rendering PDF")

        def _pdf_task(token: CancellationToken, progress_cb: ProgressCallback) -> Path:
            token.raise_if_cancelled()
            progress_cb(30, "Acquiring Matplotlib lock for 1-page PDF...")
            with MATPLOTLIB_LOCK:
                token.raise_if_cancelled()
                out_path = render_pdf_brief(payload_snapshot, target)
            token.raise_if_cancelled()
            progress_cb(95, "1-page PDF written.")
            return out_path

        def _on_succeeded(written: Any) -> None:
            self._set_status(
                f"Exported 1-page PDF brief to {written}",
                kind="ok",
                badge_text="PDF Saved",
            )

        def _on_failed(err: str) -> None:
            self._set_status(f"PDF export failed: {err}", kind="err")

        def _on_cancelled() -> None:
            self._set_status("PDF export cancelled.", kind="warn")

        def _on_finished() -> None:
            self._active_handle = None
            self._set_busy(False)

        self._active_handle = run_in_thread(
            _pdf_task,
            label="Gemma PDF Export",
            tracker=self.worker_tracker,
            parent=self,
            on_succeeded=_on_succeeded,
            on_failed=_on_failed,
            on_cancelled=_on_cancelled,
            on_finished=_on_finished,
        )


__all__ = ["TrialsTab"]
