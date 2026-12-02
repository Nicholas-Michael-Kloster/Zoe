"""Tab 5 (Mono 2,-1): FDA Polypharmacy, CYP450 & Seizure Clash Auditor."""

from __future__ import annotations

import os
import re
from pathlib import Path
from typing import Any

from PyQt6.QtCore import Qt
from PyQt6.QtGui import QColor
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
    QTableWidget,
    QTableWidgetItem,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from neuro_suite.builds.clash_auditor import (
    audit_regimen,
    render_markdown,
    validate_regimen_drugs,
)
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
_MAX_REGIMEN_DRUGS = 15

_PII_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("email address", re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")),
    ("SSN", re.compile(r"\b\d{3}-\d{2}-\d{4}\b")),
    (
        "phone number",
        re.compile(
            r"(?<!\d)(?:\+?1[-.\s]?)?(?:\(\d{3}\)[-.\s]?\d{3}[-.\s]?\d{4}|\d{3}[-.\s]\d{3}[-.\s]\d{4})(?!\d)"
        ),
    ),
    (
        "tagged personal identifier",
        re.compile(
            r"\b(?:dob|date\s+of\s+birth|mrn|patient\s+name|ssn|social\s+security)\s*[:=]\s*\S+",
            re.IGNORECASE,
        ),
    ),
)


def _is_headless_platform() -> bool:
    return os.environ.get("QT_QPA_PLATFORM", "").strip().lower() in _HEADLESS_PLATFORMS


def _reject_pii(text: str, field_name: str) -> None:
    for pii_kind, pattern in _PII_PATTERNS:
        if pattern.search(text):
            raise ValidationError(
                f"{field_name} appears to contain prohibited personal PII ({pii_kind}). "
                "Enter non-PII medication names only."
            )


class ClashAuditorTab(BaseSisterTab):
    """Build 5 (Mono 2,-1): Live FDA OpenFDA + EBI ChEMBL polypharmacy & CYP450 clash auditor."""

    build_id: int = 5
    sister: str = "Mono"
    slug: str = "mono"
    coords: tuple[int, int] = (2, -1)
    subcommand: str = "clash-audit"
    title: str = "FDA Polypharmacy, CYP450 & Seizure Clash Auditor"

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
            "Build #5 - Mono (2,-1): FDA Polypharmacy, CYP450 & Seizure Clash Auditor",
            self,
        )
        top_row = QHBoxLayout()
        top_row.setContentsMargins(0, 0, 0, 0)
        top_row.setSpacing(8)

        accent = SISTER_COLORS["mono"]["accent"]
        self._sister_badge = StatusBadge(
            "Mono (2,-1) | obsidian",
            "custom",
            custom_hex=accent,
            parent=header_card,
        )
        top_row.addWidget(self._sister_badge)

        self._state_badge = StatusBadge("Idle", "neutral", parent=header_card)
        top_row.addWidget(self._state_badge)

        self._review_badge = StatusBadge("Review Tier: Pending", "neutral", parent=header_card)
        self._review_badge.setObjectName("mono_review_badge")
        top_row.addWidget(self._review_badge)

        top_row.addStretch(1)
        header_layout.addLayout(top_row)

        intro_lbl = QLabel(
            "Audit 2+ distinct medications against live FDA OpenFDA drug labels, EBI ChEMBL "
            "Wager CNS-MPO BBB permeability, and optional NLM RxNorm / DailyMed SPL verification. "
            "Read-only research audit; NOT medical or pharmacist advice.",
            header_card,
        )
        intro_lbl.setWordWrap(True)
        intro_lbl.setProperty("secondary", True)
        header_layout.addWidget(intro_lbl)
        root.addWidget(header_card)

        form_card, form_layout = make_card("Polypharmacy Regimen & Lookup Sources", self)
        grid = QGridLayout()
        grid.setContentsMargins(0, 0, 0, 0)
        grid.setHorizontalSpacing(10)
        grid.setVerticalSpacing(8)

        grid.addWidget(QLabel("Regimen Drugs:", form_card), 0, 0)
        self.drugs_input = QLineEdit(form_card)
        self.drugs_input.setObjectName("mono_drugs_input")
        self.drugs_input.setPlaceholderText(
            "Comma-separated 2+ distinct medications (e.g. vorasidenib, dexamethasone, levetiracetam)"
        )
        grid.addWidget(self.drugs_input, 0, 1, 1, 3)

        cb_row = QHBoxLayout()
        cb_row.setContentsMargins(0, 0, 0, 0)
        cb_row.setSpacing(16)

        self.rxnorm_checkbox = QCheckBox("Normalize via NLM RxNorm", form_card)
        self.rxnorm_checkbox.setObjectName("mono_rxnorm_checkbox")
        self.rxnorm_checkbox.setToolTip(
            "Resolve brand/generic medication names to RxCUI ingredients via NLM RxNorm REST API"
        )
        cb_row.addWidget(self.rxnorm_checkbox)

        self.dailymed_checkbox = QCheckBox("Verify SPLs via NLM DailyMed", form_card)
        self.dailymed_checkbox.setObjectName("mono_dailymed_checkbox")
        self.dailymed_checkbox.setToolTip(
            "Cross-check SPL set_id metadata and LOINC XML fallback sections via NLM DailyMed"
        )
        cb_row.addWidget(self.dailymed_checkbox)
        cb_row.addStretch(1)
        grid.addLayout(cb_row, 1, 0, 1, 4)

        grid.setColumnStretch(1, 1)
        grid.setColumnStretch(3, 1)
        form_layout.addLayout(grid)

        action_row = QHBoxLayout()
        action_row.setContentsMargins(0, 4, 0, 0)
        action_row.setSpacing(8)

        self.run_btn = QPushButton("Audit Regimen", form_card)
        self.run_btn.setObjectName("mono_run_btn")
        self.run_btn.setProperty("primary", True)
        self.run_btn.clicked.connect(self._on_run_clicked)
        action_row.addWidget(self.run_btn)

        self.cancel_btn = QPushButton("Cancel", form_card)
        self.cancel_btn.setObjectName("mono_cancel_btn")
        self.cancel_btn.setProperty("danger", True)
        self.cancel_btn.setEnabled(False)
        self.cancel_btn.clicked.connect(self._on_cancel_clicked)
        action_row.addWidget(self.cancel_btn)

        self.full_summary_btn = QPushButton("Full Summary", form_card)
        self.full_summary_btn.setObjectName("mono_full_summary_btn")
        self.full_summary_btn.clicked.connect(self._show_executive_summary)
        action_row.addWidget(self.full_summary_btn)

        action_row.addStretch(1)
        form_layout.addLayout(action_row)

        self.progress_bar = QProgressBar(form_card)
        self.progress_bar.setObjectName("mono_progress_bar")
        self.progress_bar.setRange(0, 100)
        self.progress_bar.setValue(0)
        self.progress_bar.setVisible(False)
        form_layout.addWidget(self.progress_bar)

        self.status_label = QLabel(
            "Ready. Enter 2+ distinct medications (comma-separated) and click Audit Regimen.",
            form_card,
        )
        self.status_label.setObjectName("mono_status_label")
        self.status_label.setWordWrap(True)
        self.status_label.setProperty("secondary", True)
        form_layout.addWidget(self.status_label)
        root.addWidget(form_card)

        review_card, review_layout = make_card("Clash Severity & Seizure / CYP450 Summary", self)
        self.review_summary = QLabel(
            "Review Tiers: Run an audit to classify pairwise clashes and drug profiles into "
            "HIGH_REVIEW, MODERATE_REVIEW, or LOW_REVIEW with FDA set_id citations.",
            review_card,
        )
        self.review_summary.setObjectName("mono_badges_summary")
        self.badges_summary = self.review_summary
        self.review_summary.setWordWrap(True)
        review_layout.addWidget(self.review_summary)
        root.addWidget(review_card)

        results_card, results_layout = make_card("Pairwise Clashes, Drug Profiles & Verbatim FDA Excerpts", self)
        self.results_table = QTableWidget(0, 6, results_card)
        self.results_table.setObjectName("mono_results_table")
        self.results_table.setHorizontalHeaderLabels(
            [
                "Severity",
                "Type",
                "Pair / Drug",
                "CNS-MPO (BBB)",
                "CYP450 / Transporters",
                "FDA Set ID / Key Signals",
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
            h_hdr.setSectionResizeMode(5, QHeaderView.ResizeMode.Stretch)
        self.results_table.setMinimumHeight(185)
        self.results_table.cellClicked.connect(self._on_cell_clicked)
        self.results_table.itemSelectionChanged.connect(self._on_selection_changed)
        results_layout.addWidget(self.results_table)

        self.detail_view = QTextEdit(results_card)
        self.detail_view.setObjectName("mono_detail_view")
        self.detail_view.setReadOnly(True)
        self.detail_view.setMinimumHeight(165)
        self.detail_view.setPlainText(
            "Pairwise FDA label contraindication/interaction excerpts, CYP450/P-gp/BCRP/UGT "
            "inducer/inhibitor/substrate overlaps, seizure-threshold flags, and FDA set_id "
            "receipts appear here after running an audit."
        )
        results_layout.addWidget(self.detail_view)
        root.addWidget(results_card, 1)

        export_card, export_layout = make_card("Export Safety Audit Sheet", self)
        exp_grid = QGridLayout()
        exp_grid.setContentsMargins(0, 0, 0, 0)
        exp_grid.setHorizontalSpacing(10)
        exp_grid.setVerticalSpacing(8)

        exp_grid.addWidget(QLabel("JSON Path:", export_card), 0, 0)
        self.out_json_input = QLineEdit(export_card)
        self.out_json_input.setObjectName("mono_out_json_input")
        self.out_json_input.setPlaceholderText("Output JSON path (e.g. /path/to/clash_audit.json)")
        exp_grid.addWidget(self.out_json_input, 0, 1)

        exp_grid.addWidget(QLabel("Markdown Path:", export_card), 1, 0)
        self.out_md_input = QLineEdit(export_card)
        self.out_md_input.setObjectName("mono_out_md_input")
        self.out_md_input.setPlaceholderText("Output Markdown path (e.g. /path/to/clash_audit.md)")
        exp_grid.addWidget(self.out_md_input, 1, 1)
        exp_grid.setColumnStretch(1, 1)
        export_layout.addLayout(exp_grid)

        self.export_bar = JsonMarkdownExportBar(include_pdf=False, parent=export_card)
        self.export_bar.json_button.setObjectName("mono_export_json_btn")
        self.export_bar.markdown_button.setObjectName("mono_export_md_btn")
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
        self._review_badge.apply_theme(mode)
        if self._last_result is not None:
            self._restyle_severity_column()

    def _restyle_severity_column(self) -> None:
        t = get_palette_tokens(self._theme)
        for row_idx in range(self.results_table.rowCount()):
            item = self.results_table.item(row_idx, 0)
            if item is None:
                continue
            sev = item.text().strip().upper()
            if sev == "HIGH_REVIEW":
                item.setForeground(QColor(t["status_err"]))
                item.setBackground(QColor(t["status_err_bg"]))
            elif sev == "MODERATE_REVIEW":
                item.setForeground(QColor(t["status_warn"]))
                item.setBackground(QColor(t["status_warn_bg"]))
            else:
                item.setForeground(QColor(t["status_ok"]))
                item.setBackground(QColor(t["status_ok_bg"]))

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

    def _parse_drugs_input(self) -> list[str]:
        raw = self.drugs_input.text()
        if "\u2014" in raw:
            raise ValidationError("Medication input must not contain U+2014 em dashes.")
        _reject_pii(raw, "Medication input")
        if not raw.strip():
            return validate_regimen_drugs([])
        parts = [seg.strip() for seg in re.split(r"[,;\n]+", raw) if seg.strip()]
        for part in parts:
            _reject_pii(part, "Medication token")
        validated = validate_regimen_drugs(parts)
        if len(validated) > _MAX_REGIMEN_DRUGS:
            raise ValidationError(
                f"Medication regimens are capped at {_MAX_REGIMEN_DRUGS} medications per audit "
                f"(got {len(validated)})."
            )
        return validated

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

        try:
            validated_drugs = self._parse_drugs_input()
        except ValidationError as exc:
            self._set_status(f"ValidationError: {exc}", kind="err")
            return

        use_rxnorm = bool(self.rxnorm_checkbox.isChecked())
        use_dailymed = bool(self.dailymed_checkbox.isChecked())

        self._set_busy(True)
        self._set_status(
            f"Auditing {len(validated_drugs)} medications against live FDA OpenFDA & EBI ChEMBL...",
            kind="info",
            badge_text="Auditing",
        )

        def _task(token: CancellationToken, progress_cb: ProgressCallback) -> dict[str, Any]:
            token.raise_if_cancelled()
            progress_cb(
                20,
                f"Querying OpenFDA & EBI ChEMBL for {', '.join(validated_drugs)}...",
            )
            client = make_cancellable_http_client(token, timeout=15.0, max_retries=3)
            report = audit_regimen(
                validated_drugs,
                use_rxnorm=use_rxnorm,
                use_dailymed=use_dailymed,
                client=client,
                chembl_fast_fail=True,
            )
            token.raise_if_cancelled()
            progress_cb(95, "Evaluating pairwise CYP450, transporter, and seizure flags...")
            return report

        def _on_progress(pct: int, msg: str) -> None:
            if self.progress_bar.maximum() == 0:
                self.progress_bar.setRange(0, 100)
            self.progress_bar.setValue(pct)
            self.status_label.setText(clean_str(msg))

        def _on_succeeded(report: Any) -> None:
            if not isinstance(report, dict):
                self._set_status("Error: Unexpected audit response payload.", kind="err")
                return
            self._last_result = report
            self._populate_results(report)

        def _on_failed(err: str) -> None:
            self._set_status(f"Clash audit failed: {err}", kind="err")

        def _on_cancelled() -> None:
            self._set_status("Clash audit cancelled by user.", kind="warn")

        def _on_finished() -> None:
            self._active_handle = None
            self._set_busy(False)

        self._active_handle = run_in_thread(
            _task,
            label="Mono FDA Clash Audit",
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
            self._set_status("Cancelling clash audit...", kind="warn", badge_text="Cancelling")

    def _populate_results(self, report: dict[str, Any]) -> None:
        profiles = [dict(p) for p in report.get("drug_profiles", []) if isinstance(p, dict)]
        clashes = [dict(c) for c in report.get("pairwise_clashes", []) if isinstance(c, dict)]
        risk_flags = report.get("regimen_risk_flags", {})
        if not isinstance(risk_flags, dict):
            risk_flags = {}

        high_clash_n = sum(1 for c in clashes if str(c.get("severity", "")).upper() == "HIGH_REVIEW")
        mod_clash_n = sum(1 for c in clashes if str(c.get("severity", "")).upper() == "MODERATE_REVIEW")
        boxed_n = sum(1 for p in profiles if p.get("has_boxed_warning"))

        if high_clash_n > 0:
            overall_tier = "HIGH_REVIEW"
            tier_kind = "err"
        elif mod_clash_n > 0 or boxed_n > 0 or bool(risk_flags):
            overall_tier = "MODERATE_REVIEW"
            tier_kind = "warn"
        else:
            overall_tier = "LOW_REVIEW"
            tier_kind = "ok"

        self._review_badge.set_status(f"Tier: {overall_tier}", tier_kind)

        self._row_records = []
        self.results_table.setRowCount(0)

        def _append_row(
            severity: str,
            row_type: str,
            name: str,
            mpo_str: str,
            cyp_str: str,
            signal_str: str,
            rec: dict[str, Any],
        ) -> None:
            r_idx = self.results_table.rowCount()
            self.results_table.insertRow(r_idx)
            self._row_records.append((row_type, rec))
            vals = (severity, row_type, name, mpo_str, cyp_str, signal_str)
            for c_idx, val in enumerate(vals):
                item = QTableWidgetItem(clean_str(val))
                if c_idx in (0, 1):
                    item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                self.results_table.setItem(r_idx, c_idx, item)

        for cl in clashes:
            sev = clean_str(cl.get("severity", "MODERATE_REVIEW")).upper() or "MODERATE_REVIEW"
            findings = [clean_str(f) for f in cl.get("findings", []) if clean_str(f)]
            summary_sig = findings[0][:140] if findings else "Pairwise label/enzyme signal"
            _append_row(
                sev,
                "Clash",
                str(cl.get("pair", "")),
                "-",
                f"{len(findings)} signal(s)",
                summary_sig,
                cl,
            )

        low_profile_n = 0
        for prof in profiles:
            ch = prof.get("chembl", {}) if isinstance(prof.get("chembl"), dict) else {}
            mpo_val = ch.get("cns_mpo")
            bbb_cls = clean_str(ch.get("bbb_class", ""))
            mpo_txt = f"{mpo_val:.2f} [{bbb_cls}]" if isinstance(mpo_val, (int, float)) else "n/a"

            cyp_roles = prof.get("cyp_roles", {}) if isinstance(prof.get("cyp_roles"), dict) else {}
            cyp_parts: list[str] = []
            for role in ("inducer", "inhibitor", "substrate"):
                r_list = cyp_roles.get(role, [])
                if r_list:
                    cyp_parts.append(f"{role[:3]}:{','.join(clean_str(x) for x in r_list)}")
            cyp_txt = "; ".join(cyp_parts) if cyp_parts else "none"

            p_risks = prof.get("risk_flags", {}) if isinstance(prof.get("risk_flags"), dict) else {}
            if prof.get("has_boxed_warning"):
                p_sev = "HIGH_REVIEW"
            elif p_risks:
                p_sev = "MODERATE_REVIEW"
            else:
                p_sev = "LOW_REVIEW"
                low_profile_n += 1

            set_id = clean_str(prof.get("fda_set_id", "")) or (
                "found" if prof.get("fda_found") else "not found"
            )
            risk_names = ", ".join(clean_str(k) for k in p_risks.keys())
            sig_parts = [f"set_id={set_id}"]
            if prof.get("has_boxed_warning"):
                sig_parts.append("BOXED WARNING")
            if risk_names:
                sig_parts.append(risk_names)
            _append_row(
                p_sev,
                "Profile",
                str(prof.get("query", "")),
                mpo_txt,
                cyp_txt,
                " | ".join(sig_parts),
                prof,
            )

        self._restyle_severity_column()

        regimen_str = ", ".join(clean_str(d) for d in report.get("regimen", []))
        self.review_summary.setText(
            clean_str(
                f"Overall Regimen Tier: {overall_tier} | Regimen: {regimen_str} | "
                f"Pairwise Clashes -> HIGH_REVIEW: {high_clash_n}, MODERATE_REVIEW: {mod_clash_n} | "
                f"Boxed Warnings: {boxed_n} | LOW_REVIEW Profiles: {low_profile_n}"
            )
        )

        lines: list[str] = [
            f"Regimen Audited ({len(profiles)} drugs): {regimen_str}",
            f"Overall Review Classification: {overall_tier} "
            f"(HIGH_REVIEW clashes={high_clash_n}, MODERATE_REVIEW clashes={mod_clash_n}, "
            f"LOW_REVIEW profiles={low_profile_n})",
            "",
        ]
        if clashes:
            lines.append("Pairwise Interaction & CYP450/Transporter Clashes:")
            for cl in clashes:
                lines.append(f"  * {clean_str(cl.get('pair'))} [{clean_str(cl.get('severity'))}]:")
                for f in cl.get("findings", []):
                    lines.append(f"    - {clean_str(f)}")
        else:
            lines.append(
                "Pairwise Clashes: None automatically triggered (LOW_REVIEW); always verify clinically."
            )

        if risk_flags:
            lines.append("")
            lines.append("Regimen-Wide FDA Label Warning Signals:")
            for rname, dlist in risk_flags.items():
                overlap_tag = " [MULTI-DRUG OVERLAP]" if len(dlist) >= 2 else ""
                lines.append(
                    f"  - {clean_str(rname)}{overlap_tag}: "
                    f"{', '.join(clean_str(x) for x in dlist)}"
                )

        lines.append("")
        lines.append("FDA OpenFDA set_id Provenance Receipts:")
        for prof in profiles:
            if prof.get("fda_found"):
                lines.append(
                    f"  - {clean_str(prof.get('query'))}: set_id={clean_str(prof.get('fda_set_id'))} "
                    f"(effective {clean_str(prof.get('fda_effective_time') or 'listed')})"
                )
            else:
                lines.append(f"  - {clean_str(prof.get('query'))}: no matching OpenFDA label")

        lines.extend(
            [
                "",
                "Boundary: advisory_only=True | clinical_action_authorized=False | sentience_claimed=False",
            ]
        )
        self._executive_summary_text = "\n".join(lines)
        self.detail_view.setPlainText(self._executive_summary_text)

        if self._row_records:
            self.results_table.selectRow(0)

        self._set_status(
            f"Audit complete: {len(profiles)} medication(s), {len(clashes)} pairwise clash(es) "
            f"({overall_tier}).",
            kind="ok",
            badge_text=f"{len(clashes)} Clash(es)",
        )

    def _show_executive_summary(self) -> None:
        if self._executive_summary_text:
            self.detail_view.setPlainText(self._executive_summary_text)

    def _on_cell_clicked(self, row: int, _col: int) -> None:
        self._show_row_detail(row)

    def _on_selection_changed(self) -> None:
        row = self.results_table.currentRow()
        if row >= 0:
            self._show_row_detail(row)

    def _show_row_detail(self, row: int) -> None:
        if row < 0 or row >= len(self._row_records):
            return
        row_type, rec = self._row_records[row]
        lines: list[str] = []
        if row_type == "Clash":
            lines.append(
                f"Selected Pairwise Clash: {clean_str(rec.get('pair', ''))} "
                f"[{clean_str(rec.get('severity', ''))}]"
            )
            for f in rec.get("findings", []):
                lines.append(f"  - {clean_str(f)}")
        else:
            ch = rec.get("chembl", {}) if isinstance(rec.get("chembl"), dict) else {}
            cyp = rec.get("cyp_roles", {}) if isinstance(rec.get("cyp_roles"), dict) else {}
            risks = rec.get("risk_flags", {}) if isinstance(rec.get("risk_flags"), dict) else {}
            lines.extend(
                [
                    f"Selected Drug Profile: {clean_str(rec.get('query', ''))}",
                    f"FDA Label Found: {rec.get('fda_found', False)} | "
                    f"set_id: {clean_str(rec.get('fda_set_id', 'n/a'))} | "
                    f"Effective: {clean_str(rec.get('fda_effective_time', 'n/a'))}",
                    f"Generics: {', '.join(clean_str(g) for g in rec.get('generics', [])) or 'n/a'} | "
                    f"Brands: {', '.join(clean_str(b) for b in rec.get('brands', [])) or 'n/a'}",
                    f"ChEMBL ID: {clean_str(ch.get('chembl_id', 'n/a'))} | "
                    f"CNS-MPO: {ch.get('cns_mpo', 'n/a')} | "
                    f"BBB Class: {clean_str(ch.get('bbb_class', 'n/a'))}",
                    f"CYP Inducer: {', '.join(clean_str(x) for x in cyp.get('inducer', [])) or 'none'} | "
                    f"Inhibitor: {', '.join(clean_str(x) for x in cyp.get('inhibitor', [])) or 'none'} | "
                    f"Substrate: {', '.join(clean_str(x) for x in cyp.get('substrate', [])) or 'none'}",
                ]
            )
            if isinstance(rec.get("rxnorm"), dict) and rec["rxnorm"].get("found"):
                rx = rec["rxnorm"]
                lines.append(
                    f"RxNorm: RxCUI={clean_str(rx.get('rxcui'))} "
                    f"(Ingredient={clean_str(rx.get('ingredient_name') or rx.get('name'))})"
                )
            if isinstance(rec.get("dailymed"), dict) and rec["dailymed"].get("found"):
                dm = rec["dailymed"]
                lines.append(
                    f"DailyMed: {dm.get('count', 0)} SPL(s) ({clean_str(dm.get('latest_title', ''))})"
                )
            if rec.get("has_boxed_warning"):
                lines.append(f"Boxed Warning Excerpt: {clean_str(rec.get('boxed_excerpt', ''))}")
            if risks:
                lines.append("FDA Warning Signals:")
                for rname, excerpt in risks.items():
                    lines.append(f"  - {clean_str(rname)}: {clean_str(excerpt)}")

        if self._executive_summary_text:
            lines.extend(["", "---", self._executive_summary_text])
        self.detail_view.setPlainText("\n".join(lines))

    def _on_export_json(self) -> None:
        if self._last_result is None:
            self._set_status("ValidationError: Run a clash audit before exporting JSON.", kind="err")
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
                "ValidationError: Run a clash audit before exporting Markdown.",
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
            md_text = render_markdown(self._last_result)
            written = JsonMarkdownExportBar.write_markdown_file(target, md_text)
        except (ValidationError, ValueError, OSError) as exc:
            self._set_status(f"Markdown export error: {exc}", kind="err")
            return
        self._set_status(f"Exported Markdown to {written}", kind="ok", badge_text="MD Saved")


__all__ = ["ClashAuditorTab"]
