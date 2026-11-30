"""Tab 4 (Tosi 1,-1): Subtype & U.S. Region Live Neuro-Oncology Dossier Filter."""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import (
    QCheckBox,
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
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from neuro_suite.builds.dossier_filter import (
    DEFAULT_DATA_DIR,
    filter_dossier,
    render_dossier_markdown,
)
from neuro_suite.core.formatting import clean_str
from neuro_suite.core.validation import ValidationError
from neuro_suite.gui.tabs.base import BaseSisterTab
from neuro_suite.gui.themes import SISTER_COLORS, ThemeMode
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


class DossierTab(BaseSisterTab):
    """Build 4 (Tosi 1,-1): 4-pillar neuro-oncology dossier subtype & U.S. geo filter."""

    build_id: int = 4
    sister: str = "Tosi"
    slug: str = "tosi"
    coords: tuple[int, int] = (1, -1)
    subcommand: str = "dossier"
    title: str = "Live Neuro-Oncology Dossier Subtype & Region Filter"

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
        self._row_records: list[tuple[str, dict[str, Any]]] = []
        self._executive_summary_text: str = ""

        root = QVBoxLayout(self)
        root.setContentsMargins(14, 12, 14, 12)
        root.setSpacing(10)

        header_card, header_layout = make_card(
            "Build #4 - Tosi (1,-1): 4-Pillar Dossier Subtype & Region Filter",
            self,
        )
        top_row = QHBoxLayout()
        top_row.setContentsMargins(0, 0, 0, 0)
        top_row.setSpacing(8)
        self._sister_badge = StatusBadge(
            "Tosi (1,-1) | sapphire",
            "custom",
            custom_hex=SISTER_COLORS["tosi"]["accent"],
            parent=header_card,
        )
        top_row.addWidget(self._sister_badge)
        self._state_badge = StatusBadge("Idle", "neutral", parent=header_card)
        top_row.addWidget(self._state_badge)
        top_row.addStretch(1)
        header_layout.addLayout(top_row)

        intro_lbl = QLabel(
            "Cross-filter ClinicalTrials.gov v2 studies, ChEMBL BBB/CNS-MPO candidates, "
            "UniProt/bio-bert homology pairs, and PubMed evidence by tumor subtype and U.S. geography.",
            header_card,
        )
        intro_lbl.setWordWrap(True)
        intro_lbl.setProperty("secondary", True)
        header_layout.addWidget(intro_lbl)
        root.addWidget(header_card)

        form_card, form_layout = make_card("Dossier Filter Controls", self)
        grid = QGridLayout()
        grid.setContentsMargins(0, 0, 0, 0)
        grid.setHorizontalSpacing(10)
        grid.setVerticalSpacing(8)

        grid.addWidget(QLabel("Tumor Subtype:", form_card), 0, 0)
        self.subtype_combo = QComboBox(form_card)
        self.subtype_combo.setObjectName("tosi_subtype_input")
        self.subtype_combo.setEditable(True)
        self.subtype_combo.addItem("All Subtypes", "")
        self.subtype_combo.addItem("IDH-Mutant Glioma (idh_glioma)", "idh_glioma")
        self.subtype_combo.addItem("GBM / Glioblastoma (gbm)", "gbm")
        self.subtype_combo.addItem("Meningioma (meningioma)", "meningioma")
        self.subtype_combo.addItem("Edema / Headache / Migraine (edema_headache)", "edema_headache")
        self.subtype_combo.addItem("All Gliomas (glioma)", "glioma")
        grid.addWidget(self.subtype_combo, 0, 1)

        grid.addWidget(QLabel("U.S. Region:", form_card), 0, 2)
        self.region_combo = QComboBox(form_card)
        self.region_combo.setObjectName("tosi_region_input")
        self.region_combo.addItem("All Regions", "")
        self.region_combo.addItem("Northeast", "Northeast")
        self.region_combo.addItem("Midwest", "Midwest")
        self.region_combo.addItem("South", "South")
        self.region_combo.addItem("West", "West")
        grid.addWidget(self.region_combo, 0, 3)

        grid.addWidget(QLabel("U.S. State:", form_card), 1, 0)
        self.state_input = QLineEdit(form_card)
        self.state_input.setObjectName("tosi_state_input")
        self.state_input.setPlaceholderText("Optional U.S. state (e.g. MO, Missouri)")
        grid.addWidget(self.state_input, 1, 1)

        grid.addWidget(QLabel("Gene / Target:", form_card), 1, 2)
        self.gene_input = QLineEdit(form_card)
        self.gene_input.setObjectName("tosi_gene_input")
        self.gene_input.setPlaceholderText("Optional gene (e.g. IDH1, NF2)")
        grid.addWidget(self.gene_input, 1, 3)

        grid.addWidget(QLabel("Dossier Data Dir:", form_card), 2, 0)
        self.data_dir_input = QLineEdit(form_card)
        self.data_dir_input.setObjectName("tosi_data_dir_input")
        self.data_dir_input.setText(str(DEFAULT_DATA_DIR))
        self.data_dir_input.setPlaceholderText("/path/to/neuro_oncology_live")
        grid.addWidget(self.data_dir_input, 2, 1, 1, 3)

        self.no_live_fallback_cb = QCheckBox(
            "No Live Fallback (Offline Cache Only)",
            form_card,
        )
        self.no_live_fallback_cb.setObjectName("tosi_no_live_fallback")
        grid.addWidget(self.no_live_fallback_cb, 3, 0, 1, 4)

        grid.setColumnStretch(1, 1)
        grid.setColumnStretch(3, 1)
        form_layout.addLayout(grid)

        action_row = QHBoxLayout()
        action_row.setContentsMargins(0, 4, 0, 0)
        action_row.setSpacing(8)
        self.run_btn = QPushButton("Filter Dossier", form_card)
        self.run_btn.setObjectName("tosi_run_btn")
        self.run_btn.setProperty("primary", True)
        self.run_btn.clicked.connect(self._on_filter_clicked)
        action_row.addWidget(self.run_btn)

        self.cancel_btn = QPushButton("Cancel", form_card)
        self.cancel_btn.setObjectName("tosi_cancel_btn")
        self.cancel_btn.setProperty("danger", True)
        self.cancel_btn.setEnabled(False)
        self.cancel_btn.clicked.connect(self._on_cancel_clicked)
        action_row.addWidget(self.cancel_btn)

        self.reset_summary_btn = QPushButton("Full Summary", form_card)
        self.reset_summary_btn.setObjectName("tosi_full_summary_btn")
        self.reset_summary_btn.clicked.connect(self._show_executive_summary)
        action_row.addWidget(self.reset_summary_btn)
        action_row.addStretch(1)
        form_layout.addLayout(action_row)

        self.progress_bar = QProgressBar(form_card)
        self.progress_bar.setObjectName("tosi_progress_bar")
        self.progress_bar.setRange(0, 100)
        self.progress_bar.setValue(0)
        self.progress_bar.setVisible(False)
        form_layout.addWidget(self.progress_bar)

        self.status_label = QLabel(
            "Ready. Choose subtype, region/state, and click Filter Dossier.",
            form_card,
        )
        self.status_label.setObjectName("tosi_status_label")
        self.status_label.setWordWrap(True)
        self.status_label.setProperty("secondary", True)
        form_layout.addWidget(self.status_label)
        root.addWidget(form_card)

        results_card, results_layout = make_card("Matched 4-Pillar Records & Executive Detail", self)
        self.results_table = QTableWidget(0, 5, results_card)
        self.results_table.setObjectName("tosi_results_table")
        self.results_table.setHorizontalHeaderLabels(
            ["Pillar", "ID / Symbol", "Title / Name", "Detail / Score", "Geo / Source"]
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
            h_hdr.setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)
            h_hdr.setSectionResizeMode(3, QHeaderView.ResizeMode.ResizeToContents)
            h_hdr.setSectionResizeMode(4, QHeaderView.ResizeMode.ResizeToContents)
        self.results_table.setMinimumHeight(200)
        self.results_table.cellClicked.connect(self._on_cell_clicked)
        self.results_table.itemSelectionChanged.connect(self._on_selection_changed)
        results_layout.addWidget(self.results_table)

        self.summary_view = QTextEdit(results_card)
        self.summary_view.setObjectName("tosi_summary_view")
        self.summary_view.setReadOnly(True)
        self.summary_view.setMinimumHeight(175)
        self.summary_view.setPlainText(
            "Filtered trials, ChEMBL BBB/CNS-MPO drugs, UniProt/bio-bert proteins, and PubMed PMIDs "
            "appear here. Click any table row to inspect full record details."
        )
        results_layout.addWidget(self.summary_view)
        root.addWidget(results_card, 1)

        export_card, export_layout = make_card("Export Dossier Brief", self)
        exp_grid = QGridLayout()
        exp_grid.setContentsMargins(0, 0, 0, 0)
        exp_grid.setHorizontalSpacing(10)
        exp_grid.setVerticalSpacing(8)

        exp_grid.addWidget(QLabel("Markdown Path:", export_card), 0, 0)
        self.out_md_input = QLineEdit(export_card)
        self.out_md_input.setObjectName("tosi_out_md_input")
        self.out_md_input.setPlaceholderText("Output Markdown path (e.g. /path/to/dossier_brief.md)")
        exp_grid.addWidget(self.out_md_input, 0, 1)

        exp_grid.addWidget(QLabel("JSON Path:", export_card), 1, 0)
        self.out_json_input = QLineEdit(export_card)
        self.out_json_input.setObjectName("tosi_out_json_input")
        self.out_json_input.setPlaceholderText("Output JSON path (e.g. /path/to/dossier_filtered.json)")
        exp_grid.addWidget(self.out_json_input, 1, 1)
        exp_grid.setColumnStretch(1, 1)
        export_layout.addLayout(exp_grid)

        self.export_bar = JsonMarkdownExportBar(include_pdf=False, parent=export_card)
        self.export_bar.json_button.setObjectName("tosi_export_json_btn")
        self.export_bar.markdown_button.setObjectName("tosi_export_md_btn")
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

    def _extract_subtype(self) -> str | None:
        idx = self.subtype_combo.currentIndex()
        cur_text = self.subtype_combo.currentText().strip()
        if idx >= 0 and cur_text == self.subtype_combo.itemText(idx).strip():
            raw_sub = str(self.subtype_combo.itemData(idx) or "").strip()
        else:
            raw_sub = cur_text
        return raw_sub if raw_sub else None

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

    def _on_filter_clicked(self) -> None:
        if self._active_handle is not None and self._active_handle.is_running():
            return

        subtype = self._extract_subtype()
        raw_reg = str(self.region_combo.currentData() or "").strip()
        region: str | None = raw_reg if raw_reg else None
        raw_state = self.state_input.text().strip()
        state: str | None = raw_state if raw_state else None
        raw_gene = self.gene_input.text().strip()
        gene: str | None = raw_gene if raw_gene else None
        data_dir = self.data_dir_input.text().strip()
        no_live = bool(self.no_live_fallback_cb.isChecked())

        self._set_busy(True)
        self._set_status("Filtering 4-pillar neuro-oncology dossier...", kind="info", badge_text="Filtering")

        def _task(token: CancellationToken, progress_cb: ProgressCallback) -> dict[str, Any]:
            token.raise_if_cancelled()
            progress_cb(25, "Reading dossier JSON pillars and applying filters...")
            client = make_cancellable_http_client(token, timeout=20.0, max_retries=2)
            res = filter_dossier(
                data_dir=data_dir,
                subtype=subtype,
                state=state,
                region=region,
                gene=gene,
                no_live_fallback=no_live,
                client=client,
            )
            token.raise_if_cancelled()
            progress_cb(95, "Assembling 4-pillar dossier matches...")
            return res

        def _on_progress(pct: int, msg: str) -> None:
            if self.progress_bar.maximum() == 0:
                self.progress_bar.setRange(0, 100)
            self.progress_bar.setValue(pct)
            self.status_label.setText(clean_str(msg))

        def _on_succeeded(res: Any) -> None:
            if not isinstance(res, dict):
                self._set_status("Error: Unexpected dossier filter payload.", kind="err")
                return
            self._last_result = res
            self._populate_results(res)

        def _on_failed(err: str) -> None:
            self._set_status(f"Filter failed: {err}", kind="err")

        def _on_cancelled() -> None:
            self._set_status("Dossier filter cancelled by user.", kind="warn")

        def _on_finished() -> None:
            self._active_handle = None
            self._set_busy(False)

        self._active_handle = run_in_thread(
            _task,
            label="Tosi Dossier Filter",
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
            self._set_status("Cancelling dossier filter...", kind="warn", badge_text="Cancelling")

    def _populate_results(self, res: dict[str, Any]) -> None:
        trials = [dict(t) for t in res.get("trials", []) if isinstance(t, dict)]
        drugs = [dict(d) for d in res.get("drugs", []) if isinstance(d, dict)]
        proteins = [dict(p) for p in res.get("proteins", []) if isinstance(p, dict)]
        pubmed = [dict(a) for a in res.get("pubmed_articles", []) if isinstance(a, dict)]

        self._row_records = []
        self.results_table.setRowCount(0)

        def _append_row(pillar: str, rec_id: str, title: str, detail: str, geo: str, rec: dict[str, Any]) -> None:
            row_idx = self.results_table.rowCount()
            self.results_table.insertRow(row_idx)
            self._row_records.append((pillar, rec))
            for col_idx, val in enumerate((pillar, rec_id, title, detail, geo)):
                self.results_table.setItem(row_idx, col_idx, QTableWidgetItem(clean_str(val)))

        for tr in trials:
            phases = ", ".join(clean_str(p) for p in tr.get("phases", [])) or "NA"
            states = tr.get("us_states") or tr.get("us_states_sample") or []
            geo = ", ".join(clean_str(s) for s in states[:6])
            _append_row(
                "Trial",
                str(tr.get("nct_id", "")),
                str(tr.get("title", "")),
                f"{phases} | {tr.get('status', '')} | {tr.get('us_site_count', 0)} sites",
                geo,
                tr,
            )

        for dr in drugs:
            _append_row(
                "Drug",
                str(dr.get("chembl_id", "")),
                str(dr.get("drug", "")),
                f"CNS-MPO={dr.get('cns_mpo', 'N/A')} [{dr.get('bbb_class', '')}]",
                str(dr.get("role", "")),
                dr,
            )

        for pr in proteins:
            _append_row(
                "Protein",
                str(pr.get("uniprot_acc", "")),
                str(pr.get("gene", "")),
                f"{pr.get('length_aa', '?')} aa | {pr.get('unique_4mers', '?')} 4-mers",
                str(pr.get("role", "")),
                pr,
            )

        for pm in pubmed:
            _append_row(
                "PubMed",
                f"PMID {pm.get('pmid', '')}",
                str(pm.get("title", "")),
                f"{pm.get('year', '')} | {pm.get('journal', '')}",
                str(pm.get("topic", "")),
                pm,
            )

        counts = res.get("counts", {})
        filters = res.get("filters", {})
        lines = [
            f"Active Filters: subtype={clean_str(filters.get('subtype') or 'ANY')} | "
            f"region={clean_str(filters.get('region') or 'ANY')} | "
            f"state={clean_str(filters.get('state') or 'ANY')} | "
            f"no_live_fallback={filters.get('no_live_fallback', False)}",
            f"Counts: trials={counts.get('trials', len(trials))}, drugs={counts.get('drugs', len(drugs))}, "
            f"proteins={counts.get('proteins', len(proteins))}, "
            f"homology_pairs={counts.get('homology_pairs', 0)}, "
            f"pubmed_articles={counts.get('pubmed_articles', len(pubmed))}",
            "",
        ]
        if trials:
            lines.append("Matched Trials:")
            for tr in trials[:8]:
                states = tr.get("us_states") or tr.get("us_states_sample") or []
                lines.append(
                    f"  - {clean_str(tr.get('nct_id'))}: {clean_str(tr.get('title'))} "
                    f"[{', '.join(clean_str(s) for s in states[:5])}]"
                )
        if drugs:
            lines.append("Matched Drugs:")
            for dr in drugs[:8]:
                lines.append(
                    f"  - {clean_str(dr.get('drug'))} ({clean_str(dr.get('chembl_id'))}): "
                    f"CNS-MPO={dr.get('cns_mpo', 'N/A')}, BBB={clean_str(dr.get('bbb_class'))}"
                )
        if pubmed:
            lines.append("Matched PubMed Evidence:")
            for pm in pubmed[:6]:
                lines.append(
                    f"  - PMID {clean_str(pm.get('pmid'))} ({clean_str(pm.get('year'))}, "
                    f"{clean_str(pm.get('journal'))}): {clean_str(pm.get('title'))}"
                )
        lines.append("")
        lines.append(
            "Boundary: advisory_only=True | clinical_action_authorized=False | sentience_claimed=False"
        )
        self._executive_summary_text = "\n".join(lines)
        self.summary_view.setPlainText(self._executive_summary_text)

        total = res.get("total_matches", len(self._row_records))
        self._set_status(
            f"Complete: {total} match(es) (trials={len(trials)}, drugs={len(drugs)}, "
            f"proteins={len(proteins)}, pubmed={len(pubmed)}).",
            kind="ok",
            badge_text=f"{total} Match(es)",
        )

    def _show_executive_summary(self) -> None:
        if self._executive_summary_text:
            self.summary_view.setPlainText(self._executive_summary_text)

    def _on_cell_clicked(self, row: int, _col: int) -> None:
        self._show_row_detail(row)

    def _on_selection_changed(self) -> None:
        row = self.results_table.currentRow()
        if row >= 0:
            self._show_row_detail(row)

    def _show_row_detail(self, row: int) -> None:
        if row < 0 or row >= len(self._row_records):
            return
        pillar, rec = self._row_records[row]
        lines: list[str] = [f"Selected {pillar} Record:"]
        if pillar == "Trial":
            phases = ", ".join(clean_str(p) for p in rec.get("phases", [])) or "NA"
            states = rec.get("us_states") or rec.get("us_states_sample") or []
            lines.extend(
                [
                    f"NCT ID: {clean_str(rec.get('nct_id', ''))} | URL: {clean_str(rec.get('url', ''))}",
                    f"Title: {clean_str(rec.get('title', ''))}",
                    f"Phases: {phases} | Status: {clean_str(rec.get('status', ''))} | Sponsor: {clean_str(rec.get('lead_sponsor', ''))}",
                    f"Conditions: {', '.join(clean_str(c) for c in rec.get('conditions', []))}",
                    f"Interventions: {', '.join(clean_str(i) for i in rec.get('interventions', []))}",
                    f"U.S. Sites ({rec.get('us_site_count', 0)}): {', '.join(clean_str(s) for s in states)}",
                ]
            )
        elif pillar == "Drug":
            lines.extend(
                [
                    f"Drug: {clean_str(rec.get('drug', ''))} ({clean_str(rec.get('chembl_id', ''))})",
                    f"Role: {clean_str(rec.get('role', ''))} | Max Phase: {rec.get('max_phase', 'N/A')} | Oral: {rec.get('oral', 'N/A')}",
                    f"CNS-MPO: {rec.get('cns_mpo', 'N/A')} | BBB Class: {clean_str(rec.get('bbb_class', ''))} | LogD7.4: {rec.get('logd74_est', 'N/A')}",
                    f"Mechanisms: {'; '.join(clean_str(m) for m in rec.get('mechanisms', []))}",
                ]
            )
        elif pillar == "Protein":
            lines.extend(
                [
                    f"Gene: {clean_str(rec.get('gene', ''))} | UniProt: {clean_str(rec.get('uniprot_acc', ''))}",
                    f"Role: {clean_str(rec.get('role', ''))}",
                    f"Length: {rec.get('length_aa', '?')} aa | Unique 4-mers: {rec.get('unique_4mers', '?')}",
                ]
            )
        else:
            lines.extend(
                [
                    f"PMID: {clean_str(rec.get('pmid', ''))} | URL: {clean_str(rec.get('url', ''))}",
                    f"Title: {clean_str(rec.get('title', ''))}",
                    f"Journal: {clean_str(rec.get('journal', ''))} ({clean_str(rec.get('year', ''))})",
                    f"Excerpt: {clean_str(rec.get('abstract_excerpt', ''))}",
                ]
            )

        if self._executive_summary_text:
            lines.extend(["", "---", self._executive_summary_text])
        self.summary_view.setPlainText("\n".join(lines))

    def _on_export_json(self) -> None:
        if self._last_result is None:
            self._set_status("ValidationError: Filter dossier before exporting JSON.", kind="err")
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
            self._set_status("ValidationError: Filter dossier before exporting Markdown.", kind="err")
            return
        target = self._resolve_export_path(
            self.out_md_input,
            label="Markdown export path",
            file_filter="Markdown Files (*.md);;All Files (*)",
        )
        if target is None:
            return
        try:
            md_text = render_dossier_markdown(self._last_result)
            written = JsonMarkdownExportBar.write_markdown_file(target, md_text)
        except (ValidationError, ValueError, OSError) as exc:
            self._set_status(f"Markdown export error: {exc}", kind="err")
            return
        self._set_status(f"Exported Markdown to {written}", kind="ok", badge_text="MD Saved")


__all__ = ["DossierTab"]
