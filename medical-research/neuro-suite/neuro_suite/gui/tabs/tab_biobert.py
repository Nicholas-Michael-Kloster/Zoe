"""Tab 3 (Sage -1,1): bio-bert UniProtKB & NCBI ClinVar Homology & Variant Bench."""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any

from PyQt6.QtCore import Qt
from PyQt6.QtGui import QColor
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
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from neuro_suite.builds.biobert_bench import render_benchmark_markdown, run_benchmark
from neuro_suite.core.formatting import clean_str
from neuro_suite.core.validation import ValidationError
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


def _is_headless_platform() -> bool:
    return os.environ.get("QT_QPA_PLATFORM", "").strip().lower() in _HEADLESS_PLATFORMS


def _fmt_metric(value: Any) -> str:
    if isinstance(value, (int, float)):
        return f"{float(value):.4f}"
    return "N/A"


class BiobertTab(BaseSisterTab):
    """Build 3 (Sage -1,1): bio-bert UniProt homology & ClinVar variant benchmark UI."""

    build_id: int = 3
    sister: str = "Sage"
    slug: str = "sage"
    coords: tuple[int, int] = (-1, 1)
    subcommand: str = "biobert-bench"
    title: str = "bio-bert UniProtKB & ClinVar Benchmark Suite"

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

        root = QVBoxLayout(self)
        root.setContentsMargins(14, 12, 14, 12)
        root.setSpacing(10)

        header_card, header_layout = make_card(
            "Build #3 - Sage (-1,1): bio-bert Homology & Variant Bench",
            self,
        )
        top_row = QHBoxLayout()
        top_row.setContentsMargins(0, 0, 0, 0)
        top_row.setSpacing(8)
        self._sister_badge = StatusBadge(
            "Sage (-1,1) | emerald",
            "custom",
            custom_hex=SISTER_COLORS["sage"]["accent"],
            parent=header_card,
        )
        top_row.addWidget(self._sister_badge)
        self._state_badge = StatusBadge("Idle", "neutral", parent=header_card)
        top_row.addWidget(self._state_badge)
        top_row.addStretch(1)
        header_layout.addLayout(top_row)

        intro_lbl = QLabel(
            "Evaluate unsealed bio-bert k-mer Jaccard and optional semantic encoders on "
            "UniProtKB ortholog/paralog/decoy pairs and NCBI ClinVar missense variants.",
            header_card,
        )
        intro_lbl.setWordWrap(True)
        intro_lbl.setProperty("secondary", True)
        header_layout.addWidget(intro_lbl)
        root.addWidget(header_card)

        form_card, form_layout = make_card("Benchmark Configuration", self)
        grid = QGridLayout()
        grid.setContentsMargins(0, 0, 0, 0)
        grid.setHorizontalSpacing(10)
        grid.setVerticalSpacing(8)

        grid.addWidget(QLabel("Genes (CSV):", form_card), 0, 0)
        self.genes_input = QLineEdit(form_card)
        self.genes_input.setObjectName("sage_genes_input")
        self.genes_input.setPlaceholderText("Optional CSV (e.g. IDH1,BRAF,TP53); blank = default panel")
        grid.addWidget(self.genes_input, 0, 1)

        grid.addWidget(QLabel("Cache Dir:", form_card), 0, 2)
        self.cache_input = QLineEdit(form_card)
        self.cache_input.setObjectName("sage_cache_input")
        self.cache_input.setPlaceholderText("Optional local cache dir (uniprot_sequences.json / clinvar_variants.json)")
        grid.addWidget(self.cache_input, 0, 3)

        grid.addWidget(QLabel("Scoring Mode:", form_card), 1, 0)
        self.mode_combo = QComboBox(form_card)
        self.mode_combo.setObjectName("sage_mode_combo")
        self.mode_combo.addItem("Jaccard (k-mer structural)", "jaccard")
        self.mode_combo.addItem("Semantic (ESM2 / DNABERT-2)", "semantic")
        grid.addWidget(self.mode_combo, 1, 1)

        grid.addWidget(QLabel("Sequence Type:", form_card), 1, 2)
        self.seq_type_combo = QComboBox(form_card)
        self.seq_type_combo.setObjectName("sage_seq_type_combo")
        self.seq_type_combo.addItem("protein", "protein")
        self.seq_type_combo.addItem("dna", "dna")
        self.seq_type_combo.addItem("rna", "rna")
        grid.addWidget(self.seq_type_combo, 1, 3)

        grid.setColumnStretch(1, 1)
        grid.setColumnStretch(3, 1)
        form_layout.addLayout(grid)

        action_row = QHBoxLayout()
        action_row.setContentsMargins(0, 4, 0, 0)
        action_row.setSpacing(8)
        self.run_btn = QPushButton("Run Benchmark", form_card)
        self.run_btn.setObjectName("sage_run_btn")
        self.run_btn.setProperty("primary", True)
        self.run_btn.clicked.connect(self._on_run_clicked)
        action_row.addWidget(self.run_btn)

        self.cancel_btn = QPushButton("Cancel", form_card)
        self.cancel_btn.setObjectName("sage_cancel_btn")
        self.cancel_btn.setProperty("danger", True)
        self.cancel_btn.setEnabled(False)
        self.cancel_btn.clicked.connect(self._on_cancel_clicked)
        action_row.addWidget(self.cancel_btn)
        action_row.addStretch(1)
        form_layout.addLayout(action_row)

        self.progress_bar = QProgressBar(form_card)
        self.progress_bar.setObjectName("sage_progress_bar")
        self.progress_bar.setRange(0, 100)
        self.progress_bar.setValue(0)
        self.progress_bar.setVisible(False)
        form_layout.addWidget(self.progress_bar)

        self.status_label = QLabel(
            "Ready. Specify genes and local cache directory (or live fetch) and click Run Benchmark.",
            form_card,
        )
        self.status_label.setObjectName("sage_status_label")
        self.status_label.setWordWrap(True)
        self.status_label.setProperty("secondary", True)
        form_layout.addWidget(self.status_label)
        root.addWidget(form_card)

        gate_card, gate_layout = make_card("False-Positive Gate & AUC Summary", self)
        self.gate_summary = QLabel(
            "False-Positive Gate Summary: Run benchmark to compute HIGH / MEDIUM / LOW tiers "
            "and UniProt / ClinVar ROC-AUC and PR-AUC.",
            gate_card,
        )
        self.gate_summary.setObjectName("sage_gate_summary")
        self.gate_summary.setWordWrap(True)
        gate_layout.addWidget(self.gate_summary)
        root.addWidget(gate_card)

        b1_card, b1_layout = make_card("Benchmark 1: UniProtKB Homology Screen", self)
        self.results_table = QTableWidget(0, 7, b1_card)
        self.results_table.setObjectName("sage_results_table")
        self.results_table.setHorizontalHeaderLabels(
            ["Pair A", "Pair B", "Category", "Label", "Jaccard", "Semantic", "Gate Tier"]
        )
        self.results_table.setAlternatingRowColors(True)
        self.results_table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.results_table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.results_table.setWordWrap(True)
        v_hdr = self.results_table.verticalHeader()
        if v_hdr is not None:
            v_hdr.setVisible(False)
        h_hdr = self.results_table.horizontalHeader()
        if h_hdr is not None:
            h_hdr.setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
            h_hdr.setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
            h_hdr.setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)
            h_hdr.setSectionResizeMode(3, QHeaderView.ResizeMode.ResizeToContents)
            h_hdr.setSectionResizeMode(4, QHeaderView.ResizeMode.ResizeToContents)
            h_hdr.setSectionResizeMode(5, QHeaderView.ResizeMode.ResizeToContents)
            h_hdr.setSectionResizeMode(6, QHeaderView.ResizeMode.ResizeToContents)
        self.results_table.setMinimumHeight(185)
        b1_layout.addWidget(self.results_table)
        root.addWidget(b1_card, 1)

        b2_card, b2_layout = make_card("Benchmark 2: NCBI ClinVar Missense Variants", self)
        self.variants_table = QTableWidget(0, 6, b2_card)
        self.variants_table.setObjectName("sage_variants_table")
        self.variants_table.setHorizontalHeaderLabels(
            ["UID", "Gene", "Variant", "ClinVar Class", "1-J (Full)", "1-J (Local)"]
        )
        self.variants_table.setAlternatingRowColors(True)
        self.variants_table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.variants_table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.variants_table.setWordWrap(True)
        v_hdr2 = self.variants_table.verticalHeader()
        if v_hdr2 is not None:
            v_hdr2.setVisible(False)
        h_hdr2 = self.variants_table.horizontalHeader()
        if h_hdr2 is not None:
            h_hdr2.setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
            h_hdr2.setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
            h_hdr2.setSectionResizeMode(2, QHeaderView.ResizeMode.ResizeToContents)
            h_hdr2.setSectionResizeMode(3, QHeaderView.ResizeMode.Stretch)
            h_hdr2.setSectionResizeMode(4, QHeaderView.ResizeMode.ResizeToContents)
            h_hdr2.setSectionResizeMode(5, QHeaderView.ResizeMode.ResizeToContents)
        self.variants_table.setMinimumHeight(150)
        b2_layout.addWidget(self.variants_table)
        root.addWidget(b2_card, 1)

        export_card, export_layout = make_card("Export Benchmark Report", self)
        exp_grid = QGridLayout()
        exp_grid.setContentsMargins(0, 0, 0, 0)
        exp_grid.setHorizontalSpacing(10)
        exp_grid.setVerticalSpacing(8)

        exp_grid.addWidget(QLabel("JSON Path:", export_card), 0, 0)
        self.out_json_input = QLineEdit(export_card)
        self.out_json_input.setObjectName("sage_out_json_input")
        self.out_json_input.setPlaceholderText("Output JSON path (e.g. /path/to/biobert_bench.json)")
        exp_grid.addWidget(self.out_json_input, 0, 1)

        exp_grid.addWidget(QLabel("Markdown Path:", export_card), 1, 0)
        self.out_md_input = QLineEdit(export_card)
        self.out_md_input.setObjectName("sage_out_md_input")
        self.out_md_input.setPlaceholderText("Output Markdown path (e.g. /path/to/biobert_bench.md)")
        exp_grid.addWidget(self.out_md_input, 1, 1)
        exp_grid.setColumnStretch(1, 1)
        export_layout.addLayout(exp_grid)

        self.export_bar = JsonMarkdownExportBar(include_pdf=False, parent=export_card)
        self.export_bar.json_button.setObjectName("sage_export_json_btn")
        self.export_bar.markdown_button.setObjectName("sage_export_md_btn")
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
            self._restyle_gate_column()

    def _restyle_gate_column(self) -> None:
        t = get_palette_tokens(self._theme)
        for row_idx in range(self.results_table.rowCount()):
            item = self.results_table.item(row_idx, 6)
            if item is None:
                continue
            tier = item.text().strip().upper()
            if tier == "HIGH":
                item.setForeground(QColor(t["status_ok"]))
                item.setBackground(QColor(t["status_ok_bg"]))
            elif tier == "MEDIUM":
                item.setForeground(QColor(t["status_warn"]))
                item.setBackground(QColor(t["status_warn_bg"]))
            else:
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
        self.cancel_btn.setEnabled(busy)
        self.progress_bar.setVisible(busy)
        if busy:
            self.progress_bar.setRange(0, 0)
        else:
            self.progress_bar.setRange(0, 100)
            self.progress_bar.setValue(0)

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

        genes_raw = self.genes_input.text().strip()
        genes: str | None = genes_raw if genes_raw else None
        cache_raw = self.cache_input.text().strip()
        cache_dir: str | None = cache_raw if cache_raw else None
        mode = str(self.mode_combo.currentData() or "jaccard")
        seq_type = str(self.seq_type_combo.currentData() or "protein")

        self._set_busy(True)
        self._set_status(
            f"Running bio-bert benchmark (mode={mode}, seq_type={seq_type})...",
            kind="info",
            badge_text="Running",
        )

        def _task(token: CancellationToken, progress_cb: ProgressCallback) -> dict[str, Any]:
            token.raise_if_cancelled()
            progress_cb(20, "Loading bio-bert & resolving UniProt/ClinVar inputs...")
            client = make_cancellable_http_client(token, timeout=20.0, max_retries=2)
            res = run_benchmark(
                genes=genes,
                mode=mode,
                seq_type=seq_type,
                cache_dir=cache_dir,
                http_client=client,
            )
            token.raise_if_cancelled()
            progress_cb(95, "Computing ROC-AUC and PR-AUC...")
            return res

        def _on_progress(pct: int, msg: str) -> None:
            if self.progress_bar.maximum() == 0:
                self.progress_bar.setRange(0, 100)
            self.progress_bar.setValue(pct)
            self.status_label.setText(clean_str(msg))

        def _on_succeeded(res: Any) -> None:
            if not isinstance(res, dict):
                self._set_status("Error: Unexpected benchmark output payload.", kind="err")
                return
            self._last_result = res
            self._populate_results(res)

        def _on_failed(err: str) -> None:
            self._set_status(f"Benchmark failed: {err}", kind="err")

        def _on_cancelled() -> None:
            self._set_status("Benchmark cancelled by user.", kind="warn")

        def _on_finished() -> None:
            self._active_handle = None
            self._set_busy(False)

        self._active_handle = run_in_thread(
            _task,
            label="Sage bio-bert Benchmark",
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
            self._set_status("Cancelling benchmark...", kind="warn", badge_text="Cancelling")

    def _populate_results(self, res: dict[str, Any]) -> None:
        b1 = res.get("benchmark1_uniprot", {})
        b2 = res.get("benchmark2_clinvar", {})
        pairs = b1.get("pairs", []) if isinstance(b1, dict) else []
        variants = b2.get("variants", []) if isinstance(b2, dict) else []

        high_n = 0
        med_n = 0
        low_n = 0

        self.results_table.setRowCount(0)
        for row_idx, pair in enumerate(pairs):
            if not isinstance(pair, dict):
                continue
            self.results_table.insertRow(row_idx)
            tier = clean_str(pair.get("confidence", "LOW")).upper() or "LOW"
            if tier == "HIGH":
                high_n += 1
            elif tier == "MEDIUM":
                med_n += 1
            else:
                low_n += 1

            cells = [
                clean_str(pair.get("pair_a", "")),
                clean_str(pair.get("pair_b", "")),
                clean_str(pair.get("category", "")),
                str(pair.get("label", "")),
                _fmt_metric(pair.get("jaccard")),
                _fmt_metric(pair.get("semantic_score")),
                tier,
            ]
            for col_idx, val in enumerate(cells):
                item = QTableWidgetItem(val)
                if col_idx in (3, 4, 5):
                    item.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
                elif col_idx == 6:
                    item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                self.results_table.setItem(row_idx, col_idx, item)
        self._restyle_gate_column()

        self.variants_table.setRowCount(0)
        for row_idx, var in enumerate(variants):
            if not isinstance(var, dict):
                continue
            self.variants_table.insertRow(row_idx)
            cells = [
                clean_str(var.get("uid", "")),
                clean_str(var.get("gene", "")),
                clean_str(var.get("variant_scored", var.get("protein_variant", ""))),
                clean_str(var.get("germline_classification", "")),
                _fmt_metric(var.get("delta_jaccard")),
                _fmt_metric(var.get("delta_local_jaccard")),
            ]
            for col_idx, val in enumerate(cells):
                item = QTableWidgetItem(val)
                if col_idx in (4, 5):
                    item.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
                self.variants_table.setItem(row_idx, col_idx, item)

        b1_roc = _fmt_metric(b1.get("roc_auc") if isinstance(b1, dict) else None)
        b1_pr = _fmt_metric(b1.get("pr_auc") if isinstance(b1, dict) else None)
        b1_f1 = _fmt_metric(b1.get("best_f1") if isinstance(b1, dict) else None)
        b1_thr = _fmt_metric(b1.get("best_f1_threshold") if isinstance(b1, dict) else None)
        b2_roc = _fmt_metric(b2.get("roc_auc") if isinstance(b2, dict) else None)
        b2_pr = _fmt_metric(b2.get("pr_auc") if isinstance(b2, dict) else None)

        self.gate_summary.setText(
            clean_str(
                f"Gate Tiers -> HIGH: {high_n} | MEDIUM: {med_n} | LOW: {low_n}\n"
                f"Benchmark 1 (UniProt): ROC-AUC={b1_roc} | PR-AUC={b1_pr} | "
                f"Best F1={b1_f1} (thr={b1_thr})\n"
                f"Benchmark 2 (ClinVar): ROC-AUC={b2_roc} | PR-AUC={b2_pr} | "
                f"Variants={len(variants)}"
            )
        )

        warnings = res.get("warnings", [])
        warn_suffix = f" ({len(warnings)} warning(s))" if warnings else ""
        self._set_status(
            f"Complete: {len(pairs)} UniProt pair(s), {len(variants)} ClinVar variant(s) "
            f"(cache_hit={res.get('cache_hit', False)}){warn_suffix}.",
            kind="ok",
            badge_text=f"{len(pairs)} Pairs",
        )

    def _on_export_json(self) -> None:
        if self._last_result is None:
            self._set_status("ValidationError: Run benchmark before exporting JSON.", kind="err")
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
            self._set_status("ValidationError: Run benchmark before exporting Markdown.", kind="err")
            return
        target = self._resolve_export_path(
            self.out_md_input,
            label="Markdown export path",
            file_filter="Markdown Files (*.md);;All Files (*)",
        )
        if target is None:
            return
        try:
            md_text = render_benchmark_markdown(self._last_result)
            written = JsonMarkdownExportBar.write_markdown_file(target, md_text)
        except (ValidationError, ValueError, OSError) as exc:
            self._set_status(f"Markdown export error: {exc}", kind="err")
            return
        self._set_status(f"Exported Markdown to {written}", kind="ok", badge_text="MD Saved")


__all__ = ["BiobertTab"]
