"""Tab 6 (Flora -2,1): FDA-Approved Drug-Repurposing & BBB Bioactivity Miner."""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any

from PyQt6.QtCore import Qt
from PyQt6.QtGui import QColor
from PyQt6.QtWidgets import (
    QDoubleSpinBox,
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

from neuro_suite.builds.bbb_miner import (
    TARGETS,
    parse_targets,
    render_markdown,
    run_bbb_miner,
)
from neuro_suite.core.formatting import clean_str
from neuro_suite.core.validation import (
    ValidationError,
    validate_float_range,
    validate_int_range,
    validate_positive_float,
)
from neuro_suite.gui.tabs.base import BaseSisterTab
from neuro_suite.gui.themes import SISTER_COLORS, ThemeMode, get_palette_tokens
from neuro_suite.gui.widgets import JsonMarkdownExportBar, StatusBadge, make_card
from neuro_suite.gui.workers import (
    CancellationToken,
    ProgressCallback,
    WorkerHandle,
    make_cancellable_http_client,
    run_in_thread,
)

_HEADLESS_PLATFORMS = frozenset({"offscreen", "minimal", "minimalegl", "vnc", "linuxfb"})
DEFAULT_TARGETS_CSV: str = ",".join(meta["gene"] for meta in TARGETS.values())


def _is_headless_platform() -> bool:
    return os.environ.get("QT_QPA_PLATFORM", "").strip().lower() in _HEADLESS_PLATFORMS


class BbbMinerTab(BaseSisterTab):
    """Build 6 (Flora -2,1): EBI ChEMBL Phase 4 Wager CNS-MPO + ClinicalTrials.gov v2 miner."""

    build_id: int = 6
    sister: str = "Flora"
    slug: str = "flora"
    coords: tuple[int, int] = (-2, 1)
    subcommand: str = "bbb-miner"
    title: str = "FDA-Approved Drug-Repurposing & BBB Bioactivity Miner"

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
        self._hits: list[dict[str, Any]] = []
        self._executive_summary_text: str = ""

        root = QVBoxLayout(self)
        root.setContentsMargins(14, 12, 14, 12)
        root.setSpacing(10)

        header_card, header_layout = make_card(
            "Build #6 - Flora (-2,1): FDA-Approved BBB Drug-Repurposing Miner",
            self,
        )
        top_row = QHBoxLayout()
        top_row.setContentsMargins(0, 0, 0, 0)
        top_row.setSpacing(8)

        accent = SISTER_COLORS["flora"]["accent"]
        self._sister_badge = StatusBadge(
            "Flora (-2,1) | jade",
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
            "Screen FDA-approved (Phase 4) small molecules in EBI ChEMBL passing Pfizer Wager "
            "CNS-MPO BBB permeability against human neuro-oncology and migraine targets "
            "(IC50 / Ki / Kd), cross-checked live on NIH ClinicalTrials.gov v2.",
            header_card,
        )
        intro_lbl.setWordWrap(True)
        intro_lbl.setProperty("secondary", True)
        header_layout.addWidget(intro_lbl)
        root.addWidget(header_card)

        form_card, form_layout = make_card("Target Panel & Physicochemical / Potency Thresholds", self)
        grid = QGridLayout()
        grid.setContentsMargins(0, 0, 0, 0)
        grid.setHorizontalSpacing(10)
        grid.setVerticalSpacing(8)

        grid.addWidget(QLabel("Targets (CSV):", form_card), 0, 0)
        self.targets_input = QLineEdit(form_card)
        self.targets_input.setObjectName("flora_targets_input")
        self.targets_input.setText(DEFAULT_TARGETS_CSV)
        self.targets_input.setPlaceholderText(
            "Comma-separated target genes or ChEMBL IDs (e.g. KDR,EGFR,SMO or CHEMBL279)"
        )
        grid.addWidget(self.targets_input, 0, 1, 1, 3)

        grid.addWidget(QLabel("Min CNS-MPO:", form_card), 1, 0)
        self.min_mpo_spin = QDoubleSpinBox(form_card)
        self.min_mpo_spin.setObjectName("flora_min_mpo_input")
        self.min_mpo_spin.setRange(0.0, 6.0)
        self.min_mpo_spin.setDecimals(2)
        self.min_mpo_spin.setSingleStep(0.25)
        self.min_mpo_spin.setValue(4.0)
        grid.addWidget(self.min_mpo_spin, 1, 1)

        grid.addWidget(QLabel("Max Potency (nM):", form_card), 1, 2)
        self.max_nm_spin = QDoubleSpinBox(form_card)
        self.max_nm_spin.setObjectName("flora_max_nm_input")
        self.max_nm_spin.setRange(0.1, 100000.0)
        self.max_nm_spin.setDecimals(1)
        self.max_nm_spin.setSingleStep(50.0)
        self.max_nm_spin.setValue(500.0)
        grid.addWidget(self.max_nm_spin, 1, 3)

        grid.addWidget(QLabel("Top Trial Check:", form_card), 2, 0)
        self.top_check_spin = QSpinBox(form_card)
        self.top_check_spin.setObjectName("flora_top_check_input")
        self.top_check_spin.setRange(0, 1000)
        self.top_check_spin.setValue(25)
        grid.addWidget(self.top_check_spin, 2, 1)

        panel_note = QLabel(
            "Canonical 9-target panel: PTK2, AURKA, SMO, KDR, EGFR, AKT1, TRPV1, CALCRL, SSTR2",
            form_card,
        )
        panel_note.setWordWrap(True)
        panel_note.setProperty("muted", True)
        grid.addWidget(panel_note, 2, 2, 1, 2)

        grid.setColumnStretch(1, 1)
        grid.setColumnStretch(3, 1)
        form_layout.addLayout(grid)

        action_row = QHBoxLayout()
        action_row.setContentsMargins(0, 4, 0, 0)
        action_row.setSpacing(8)

        self.run_btn = QPushButton("Run BBB Miner", form_card)
        self.run_btn.setObjectName("flora_run_btn")
        self.run_btn.setProperty("primary", True)
        self.run_btn.clicked.connect(self._on_run_clicked)
        action_row.addWidget(self.run_btn)

        self.cancel_btn = QPushButton("Cancel", form_card)
        self.cancel_btn.setObjectName("flora_cancel_btn")
        self.cancel_btn.setProperty("danger", True)
        self.cancel_btn.setEnabled(False)
        self.cancel_btn.clicked.connect(self._on_cancel_clicked)
        action_row.addWidget(self.cancel_btn)

        self.reset_targets_btn = QPushButton("Reset 9 Targets", form_card)
        self.reset_targets_btn.setObjectName("flora_reset_targets_btn")
        self.reset_targets_btn.clicked.connect(self._on_reset_targets)
        action_row.addWidget(self.reset_targets_btn)

        action_row.addStretch(1)
        form_layout.addLayout(action_row)

        self.progress_bar = QProgressBar(form_card)
        self.progress_bar.setObjectName("flora_progress_bar")
        self.progress_bar.setRange(0, 100)
        self.progress_bar.setValue(0)
        self.progress_bar.setVisible(False)
        form_layout.addWidget(self.progress_bar)

        self.status_label = QLabel(
            "Ready. Choose target genes / ChEMBL IDs and thresholds, then click Run BBB Miner.",
            form_card,
        )
        self.status_label.setObjectName("flora_status_label")
        self.status_label.setWordWrap(True)
        self.status_label.setProperty("secondary", True)
        form_layout.addWidget(self.status_label)
        root.addWidget(form_card)

        hl_card, hl_layout = make_card("Repurposing Pool & Overlooked BBB Candidates", self)
        self.highlight_summary = QLabel(
            "Repurposing Summary: Run BBB Miner to rank nanomolar Phase 4 CNS-MPO hits and "
            "highlight overlooked brain-tumor repurposing candidates (0 brain tumor trials).",
            hl_card,
        )
        self.highlight_summary.setObjectName("flora_highlight_summary")
        self.highlight_summary.setWordWrap(True)
        hl_layout.addWidget(self.highlight_summary)
        root.addWidget(hl_card)

        results_card, results_layout = make_card("Ranked Phase 4 BBB-Penetrant Wet-Lab Hits", self)
        self.results_table = QTableWidget(0, 8, results_card)
        self.results_table.setObjectName("flora_results_table")
        self.results_table.setHorizontalHeaderLabels(
            [
                "Drug",
                "Target",
                "Median nM",
                "CNS-MPO",
                "MW / TPSA",
                "Oral",
                "Brain-Tumor Trial Status",
                "ChEMBL ID",
            ]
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
            h_hdr.setSectionResizeMode(3, QHeaderView.ResizeMode.ResizeToContents)
            h_hdr.setSectionResizeMode(4, QHeaderView.ResizeMode.ResizeToContents)
            h_hdr.setSectionResizeMode(5, QHeaderView.ResizeMode.ResizeToContents)
            h_hdr.setSectionResizeMode(6, QHeaderView.ResizeMode.Stretch)
            h_hdr.setSectionResizeMode(7, QHeaderView.ResizeMode.ResizeToContents)
        self.results_table.setMinimumHeight(195)
        self.results_table.cellClicked.connect(self._on_cell_clicked)
        self.results_table.itemSelectionChanged.connect(self._on_selection_changed)
        results_layout.addWidget(self.results_table)

        self.detail_view = QTextEdit(results_card)
        self.detail_view.setObjectName("flora_detail_view")
        self.detail_view.setReadOnly(True)
        self.detail_view.setMinimumHeight(160)
        self.detail_view.setPlainText(
            "Select a wet-lab hit row above to inspect ChEMBL assay IDs, document references, "
            "Wager CNS-MPO properties, and ClinicalTrials.gov v2 cross-check details."
        )
        results_layout.addWidget(self.detail_view)
        root.addWidget(results_card, 1)

        export_card, export_layout = make_card("Export Repurposing Report", self)
        exp_grid = QGridLayout()
        exp_grid.setContentsMargins(0, 0, 0, 0)
        exp_grid.setHorizontalSpacing(10)
        exp_grid.setVerticalSpacing(8)

        exp_grid.addWidget(QLabel("JSON Path:", export_card), 0, 0)
        self.out_json_input = QLineEdit(export_card)
        self.out_json_input.setObjectName("flora_out_json_input")
        self.out_json_input.setPlaceholderText("Output JSON path (e.g. /path/to/bbb_repurposing.json)")
        exp_grid.addWidget(self.out_json_input, 0, 1)

        exp_grid.addWidget(QLabel("Markdown Path:", export_card), 1, 0)
        self.out_md_input = QLineEdit(export_card)
        self.out_md_input.setObjectName("flora_out_md_input")
        self.out_md_input.setPlaceholderText("Output Markdown path (e.g. /path/to/bbb_repurposing.md)")
        exp_grid.addWidget(self.out_md_input, 1, 1)
        exp_grid.setColumnStretch(1, 1)
        export_layout.addLayout(exp_grid)

        self.export_bar = JsonMarkdownExportBar(include_pdf=False, parent=export_card)
        self.export_bar.json_button.setObjectName("flora_export_json_btn")
        self.export_bar.markdown_button.setObjectName("flora_export_md_btn")
        self.export_bar.export_json_requested.connect(self._on_export_json)
        self.export_bar.export_markdown_requested.connect(self._on_export_markdown)
        export_layout.addWidget(self.export_bar)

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
        if self._last_result is not None:
            self._restyle_trial_status_column()

    def _restyle_trial_status_column(self) -> None:
        t = get_palette_tokens(self._theme)
        for row_idx in range(self.results_table.rowCount()):
            item = self.results_table.item(row_idx, 6)
            if item is None:
                continue
            txt = item.text().upper()
            if "OVERLOOKED_REPURPOSING_CANDIDATE" in txt:
                item.setForeground(QColor(t["status_warn"]))
                item.setBackground(QColor(t["status_warn_bg"]))
            elif "VALIDATED_IN_BRAIN_TRIALS" in txt:
                item.setForeground(QColor(t["status_ok"]))
                item.setBackground(QColor(t["status_ok_bg"]))
            elif "CHECK_FAILED" in txt:
                item.setForeground(QColor(t["status_err"]))
                item.setBackground(QColor(t["status_err_bg"]))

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
        self.reset_targets_btn.setEnabled(not busy)
        self.cancel_btn.setEnabled(busy)
        self.progress_bar.setVisible(busy)
        if busy:
            self.progress_bar.setRange(0, 0)
        else:
            self.progress_bar.setRange(0, 100)
            self.progress_bar.setValue(0)

    def _on_reset_targets(self) -> None:
        self.targets_input.setText(DEFAULT_TARGETS_CSV)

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

    def _on_run_clicked(self) -> None:
        if self._active_handle is not None and self._active_handle.is_running():
            return

        raw_targets = self.targets_input.text()
        min_mpo_raw = float(self.min_mpo_spin.value())
        max_nm_raw = float(self.max_nm_spin.value())
        top_check_raw = int(self.top_check_spin.value())

        try:
            if "\u2014" in raw_targets:
                raise ValidationError("Targets input must not contain U+2014 em dashes.")
            parsed_targets = parse_targets(raw_targets)
            min_mpo = validate_float_range(min_mpo_raw, 0.0, 6.0, "min-mpo")
            max_nm = validate_positive_float(max_nm_raw, "max-nm")
            top_check = validate_int_range(top_check_raw, 0, 100_000, "top-check")
        except ValidationError as exc:
            self._set_status(f"ValidationError: {exc}", kind="err")
            return

        tgt_genes = ", ".join(m["gene"] for m in parsed_targets.values())
        self._set_busy(True)
        self._set_status(
            f"Screening EBI ChEMBL Phase 4 molecules (CNS-MPO >= {min_mpo:.2f}, <= {max_nm:.0f} nM) "
            f"on {tgt_genes}...",
            kind="info",
            badge_text="Mining",
        )

        def _task(token: CancellationToken, progress_cb: ProgressCallback) -> dict[str, Any]:
            token.raise_if_cancelled()
            progress_cb(
                20,
                f"Querying EBI ChEMBL Phase 4 BBB pool & assays for {tgt_genes}...",
            )
            client = make_cancellable_http_client(token, timeout=25.0, max_retries=2)
            out = run_bbb_miner(
                min_mpo=min_mpo,
                max_nm=max_nm,
                top_check=top_check,
                targets=parsed_targets,
                client=client,
            )
            token.raise_if_cancelled()
            progress_cb(95, "Ranking nanomolar BBB hits and trial cross-checks...")
            return out

        def _on_progress(pct: int, msg: str) -> None:
            if self.progress_bar.maximum() == 0:
                self.progress_bar.setRange(0, 100)
            self.progress_bar.setValue(pct)
            self.status_label.setText(clean_str(msg))

        def _on_succeeded(out: Any) -> None:
            if not isinstance(out, dict):
                self._set_status("Error: Unexpected BBB miner output payload.", kind="err")
                return
            self._last_result = out
            self._populate_results(out)

        def _on_failed(err: str) -> None:
            self._set_status(f"BBB miner failed: {err}", kind="err")

        def _on_cancelled() -> None:
            self._set_status("BBB miner cancelled by user.", kind="warn")

        def _on_finished() -> None:
            self._active_handle = None
            self._set_busy(False)

        self._active_handle = run_in_thread(
            _task,
            label="Flora BBB Miner",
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
            self._set_status("Cancelling BBB miner...", kind="warn", badge_text="Cancelling")

    def _populate_results(self, out: dict[str, Any]) -> None:
        hits = [dict(h) for h in out.get("hits", []) if isinstance(h, dict)]
        self._hits = hits
        self.results_table.setRowCount(0)

        overlooked: list[dict[str, Any]] = []
        validated_in_trials = 0

        for r_idx, h in enumerate(hits):
            self.results_table.insertRow(r_idx)
            raw_ct = h.get("clinical_trial_check")
            ct: dict[str, Any] = dict(raw_ct) if isinstance(raw_ct, dict) else {}
            status = clean_str(ct.get("repurposing_status", "UNCHECKED"))
            if status == "OVERLOOKED_REPURPOSING_CANDIDATE":
                overlooked.append(h)
            elif status == "VALIDATED_IN_BRAIN_TRIALS":
                validated_in_trials += 1

            ncts = ", ".join(clean_str(x) for x in ct.get("sample_ncts", [])[:2])
            ct_str = f"{status} ({ncts})" if ncts else status
            mw_val = h.get("mw")
            tpsa_val = h.get("tpsa")
            mw_s = f"{float(mw_val):.0f}" if isinstance(mw_val, (int, float)) else "n/a"
            tpsa_s = f"{float(tpsa_val):.1f}" if isinstance(tpsa_val, (int, float)) else "n/a"
            mpo_val = h.get("cns_mpo")
            mpo_s = f"{float(mpo_val):.2f}" if isinstance(mpo_val, (int, float)) else "n/a"
            med_nm = h.get("median_nm")
            nm_s = (
                f"{float(med_nm):.2f} ({h.get('assay_count', 0)})"
                if isinstance(med_nm, (int, float))
                else "n/a"
            )
            oral_s = "Yes" if h.get("oral") else "No"

            cells = [
                clean_str(h.get("drug", "")),
                clean_str(h.get("target_gene", "")),
                nm_s,
                mpo_s,
                f"{mw_s} / {tpsa_s}",
                oral_s,
                ct_str,
                clean_str(h.get("chembl_id", "")),
            ]
            for c_idx, val in enumerate(cells):
                item = QTableWidgetItem(val)
                if c_idx in (2, 3):
                    item.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
                elif c_idx == 5:
                    item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                self.results_table.setItem(r_idx, c_idx, item)

        self._restyle_trial_status_column()

        pool_n = out.get("approved_bbb_pool_size", 0)
        targets_screened = out.get("targets_screened") or {}
        overlooked_names = ", ".join(
            f"{clean_str(h.get('drug'))} -> {clean_str(h.get('target_gene'))} ({h.get('median_nm')} nM)"
            for h in overlooked[:5]
        ) or "None in top checked subset"

        self.highlight_summary.setText(
            clean_str(
                f"Pool Screened: {pool_n} Phase 4 BBB molecules across {len(targets_screened)} target(s) | "
                f"Wet-Lab Hits: {len(hits)} | Brain-Trial Validated: {validated_in_trials} | "
                f"Overlooked Candidates (0 brain trials): {len(overlooked)} [{overlooked_names}]"
            )
        )

        lines: list[str] = [
            f"Pool Screened: {pool_n} FDA Phase 4 small molecules (CNS-MPO >= {out.get('min_mpo')}, "
            f"IC50/Ki/Kd <= {out.get('max_nm')} nM)",
            f"Verified Wet-Lab Hits: {len(hits)} unique (drug, target) pairs "
            f"(elapsed {out.get('elapsed_s', '?')}s)",
            "",
        ]
        if overlooked:
            lines.append("Highlighted Overlooked BBB-Penetrant Repurposing Candidates (0 Brain Trials):")
            for h in overlooked[:8]:
                lines.append(
                    f"  - {clean_str(h.get('drug'))} ({clean_str(h.get('chembl_id'))}) -> "
                    f"{clean_str(h.get('target_gene'))}: median {h.get('median_nm')} nM, "
                    f"CNS-MPO {h.get('cns_mpo')}"
                )
            lines.append("")
        if hits:
            lines.append("Top Wet-Lab Hits:")
            for h in hits[:10]:
                raw_ct2 = h.get("clinical_trial_check")
                ct2: dict[str, Any] = dict(raw_ct2) if isinstance(raw_ct2, dict) else {}
                lines.append(
                    f"  - {clean_str(h.get('drug'))} -> {clean_str(h.get('target_gene'))}: "
                    f"median {h.get('median_nm')} nM ({h.get('assay_count')} assays), "
                    f"CNS-MPO={h.get('cns_mpo')} [{clean_str(ct2.get('repurposing_status', 'UNCHECKED'))}]"
                )
        lines.extend(
            [
                "",
                "Boundary: advisory_only=True | clinical_action_authorized=False | sentience_claimed=False",
            ]
        )
        self._executive_summary_text = "\n".join(lines)

        if self._hits:
            self.results_table.selectRow(0)
            self._show_row_detail(0)
        else:
            self.detail_view.setPlainText(self._executive_summary_text)

        self._set_status(
            f"Complete: {len(hits)} wet-lab BBB hit(s) from {pool_n} Phase 4 molecules "
            f"({len(overlooked)} overlooked candidate(s)).",
            kind="ok",
            badge_text=f"{len(hits)} Hit(s)",
        )

    def _on_cell_clicked(self, row: int, _col: int) -> None:
        self._show_row_detail(row)

    def _on_selection_changed(self) -> None:
        row = self.results_table.currentRow()
        if row >= 0:
            self._show_row_detail(row)

    def _show_row_detail(self, row: int) -> None:
        if row < 0 or row >= len(self._hits):
            return
        h = self._hits[row]
        raw_ct = h.get("clinical_trial_check")
        ct: dict[str, Any] = dict(raw_ct) if isinstance(raw_ct, dict) else {}
        assays = ", ".join(clean_str(a) for a in h.get("sample_assays", [])) or "n/a"
        docs = ", ".join(clean_str(d) for d in h.get("sample_docs", [])) or "n/a"
        ncts = ", ".join(clean_str(n) for n in ct.get("sample_ncts", [])) or "none"

        lines = [
            f"Selected Hit: {clean_str(h.get('drug', ''))} ({clean_str(h.get('chembl_id', ''))}) -> "
            f"{clean_str(h.get('target_gene', ''))} ({clean_str(h.get('target_chembl_id', ''))})",
            f"Pathway: {clean_str(h.get('target_pathway', ''))}",
            f"Potency: Median {h.get('median_nm', 'n/a')} nM | Best {h.get('best_nm', 'n/a')} nM | "
            f"Assays: {h.get('assay_count', 0)} ({', '.join(clean_str(t) for t in h.get('assay_types', []))})",
            f"Physicochemical BBB: CNS-MPO={h.get('cns_mpo', 'n/a')} | MW={h.get('mw', 'n/a')} | "
            f"TPSA={h.get('tpsa', 'n/a')} | ALogP={h.get('alogp', 'n/a')} | "
            f"Oral={h.get('oral', False)} | First Approval={h.get('first_approval', 'n/a')}",
            f"ChEMBL Sample Assays: {assays} | Sample Docs: {docs}",
            f"Brain-Tumor ClinicalTrials.gov v2 Status: {clean_str(ct.get('repurposing_status', 'UNCHECKED'))} | "
            f"Trials Found: {ct.get('brain_tumor_trials_found', 'n/a')} | Sample NCTs: {ncts}",
        ]
        if self._executive_summary_text:
            lines.extend(["", "---", self._executive_summary_text])
        self.detail_view.setPlainText("\n".join(lines))

    def _on_export_json(self) -> None:
        if self._last_result is None:
            self._set_status("ValidationError: Run BBB Miner before exporting JSON.", kind="err")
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
            self._set_status("ValidationError: Run BBB Miner before exporting Markdown.", kind="err")
            return
        target = self._resolve_export_path(
            self.out_md_input,
            label="Markdown export path",
            file_filter="Markdown Files (*.md);;All Files (*)",
        )
        if target is None:
            return
        try:
            md_text = render_markdown(self._last_result)
            written = JsonMarkdownExportBar.write_markdown_file(target, md_text)
        except (ValidationError, ValueError, OSError) as exc:
            self._set_status(f"Markdown export error: {exc}", kind="err")
            return
        self._set_status(f"Exported Markdown to {written}", kind="ok", badge_text="MD Saved")


__all__ = ["BbbMinerTab", "DEFAULT_TARGETS_CSV"]
