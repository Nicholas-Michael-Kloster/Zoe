"""Tab 7 (Tetra 1,0): Zero-Cloud 3D Brain MRI Diff & Plain-English Translator."""

from __future__ import annotations

import os
import tempfile
from pathlib import Path
from typing import Any

from PyQt6.QtCore import Qt
from PyQt6.QtGui import QImage, QPixmap
from PyQt6.QtWidgets import (
    QComboBox,
    QDoubleSpinBox,
    QFileDialog,
    QGridLayout,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QProgressBar,
    QPushButton,
    QSizePolicy,
    QTableWidget,
    QTableWidgetItem,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from neuro_suite.builds.mri_diff import (
    PUBLIC_DATASETS,
    RADIOLOGY_GLOSSARY,
    compute_mri_diff,
    fetch_public_dataset,
    render_markdown_report,
)
from neuro_suite.core.formatting import clean_str
from neuro_suite.core.validation import ValidationError, validate_positive_float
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


def _default_glossary_text() -> str:
    lines = [
        "Plain-English MRI Summary & Neuro-Oncology Radiology Glossary:",
        "Run a local 3D NIfTI-1 / DICOM diff above to compute volumetric ROI changes, "
        "Dice similarity, centroid shift, and midline asymmetry proxy.",
        "",
        "Radiology Glossary (Plain English):",
    ]
    for term, desc in RADIOLOGY_GLOSSARY.items():
        lines.append(f"  - {clean_str(term)}: {clean_str(desc)}")
    lines.extend(
        [
            "",
            "Boundary: advisory_only=True | clinical_action_authorized=False | sentience_claimed=False",
        ]
    )
    return "\n".join(lines)


class MriDiffTab(BaseSisterTab):
    """Build 7 (Tetra 1,0): Zero-cloud 3D NIfTI-1 / DICOM longitudinal MRI diff & glossary."""

    build_id: int = 7
    sister: str = "Tetra"
    slug: str = "tetra"
    coords: tuple[int, int] = (1, 0)
    subcommand: str = "mri-diff"
    title: str = "Zero-Cloud 3D Brain MRI Diff & Plain-English Translator"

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
        self._last_png_image: QImage | None = None

        root = QVBoxLayout(self)
        root.setContentsMargins(14, 12, 14, 12)
        root.setSpacing(10)

        header_card, header_layout = make_card(
            "Build #7 - Tetra (1,0): Zero-Cloud 3D Brain MRI Diff & Glossary",
            self,
        )
        top_row = QHBoxLayout()
        top_row.setContentsMargins(0, 0, 0, 0)
        top_row.setSpacing(8)

        accent = SISTER_COLORS["tetra"]["accent"]
        self._sister_badge = StatusBadge(
            "Tetra (1,0) | quartz",
            "custom",
            custom_hex=accent,
            parent=header_card,
        )
        top_row.addWidget(self._sister_badge)

        self._state_badge = StatusBadge("Zero-Cloud Ready", "neutral", parent=header_card)
        top_row.addWidget(self._state_badge)
        top_row.addStretch(1)
        header_layout.addLayout(top_row)

        intro_lbl = QLabel(
            "Compute strictly zero-cloud 3D longitudinal NIfTI-1 and DICOM volumetric diffs, "
            "Dice overlap, centroid shift, midline shift proxy, 3-plane axial/coronal/sagittal "
            "overlays, and plain-English radiology glossary translations. Research only; NOT medical advice.",
            header_card,
        )
        intro_lbl.setWordWrap(True)
        intro_lbl.setProperty("secondary", True)
        header_layout.addWidget(intro_lbl)
        root.addWidget(header_card)

        form_card, form_layout = make_card("MRI Volume Paths & Segmentation Parameters", self)
        grid = QGridLayout()
        grid.setContentsMargins(0, 0, 0, 0)
        grid.setHorizontalSpacing(10)
        grid.setVerticalSpacing(8)

        grid.addWidget(QLabel("Baseline MRI:", form_card), 0, 0)
        self.baseline_input = QLineEdit(form_card)
        self.baseline_input.setObjectName("tetra_baseline_input")
        self.baseline_input.setPlaceholderText("Local baseline .nii, .nii.gz, .dcm, or DICOM folder")
        grid.addWidget(self.baseline_input, 0, 1)

        grid.addWidget(QLabel("Follow-up MRI:", form_card), 0, 2)
        self.followup_input = QLineEdit(form_card)
        self.followup_input.setObjectName("tetra_followup_input")
        self.followup_input.setPlaceholderText("Local follow-up .nii, .nii.gz, .dcm, or DICOM folder")
        grid.addWidget(self.followup_input, 0, 3)

        grid.addWidget(QLabel("Public Dataset:", form_card), 1, 0)
        self.public_dataset_combo = QComboBox(form_card)
        self.public_dataset_combo.setObjectName("tetra_public_dataset_combo")
        self.public_dataset_combo.addItem("Local Paths Only (Zero-Cloud)", "")
        for ds_name in PUBLIC_DATASETS:
            self.public_dataset_combo.addItem(ds_name, ds_name)
        grid.addWidget(self.public_dataset_combo, 1, 1)

        grid.addWidget(QLabel("Z Threshold:", form_card), 1, 2)
        self.threshold_z_spin = QDoubleSpinBox(form_card)
        self.threshold_z_spin.setObjectName("tetra_threshold_z_input")
        self.threshold_z_spin.setRange(0.1, 15.0)
        self.threshold_z_spin.setDecimals(2)
        self.threshold_z_spin.setSingleStep(0.25)
        self.threshold_z_spin.setValue(2.0)
        grid.addWidget(self.threshold_z_spin, 1, 3)

        grid.addWidget(QLabel("Radiology Text:", form_card), 2, 0)
        self.report_input = QLineEdit(form_card)
        self.report_input.setObjectName("tetra_report_input")
        self.report_input.setPlaceholderText(
            "Optional report text or file path (e.g. FLAIR hyperintensity with vasogenic edema)"
        )
        grid.addWidget(self.report_input, 2, 1, 1, 3)

        grid.addWidget(QLabel("3-Plane PNG:", form_card), 3, 0)
        self.out_png_input = QLineEdit(form_card)
        self.out_png_input.setObjectName("tetra_out_png_input")
        self.out_png_input.setPlaceholderText("Optional 3-plane overlay PNG output path")
        grid.addWidget(self.out_png_input, 3, 1)

        grid.addWidget(QLabel("Cache Dir:", form_card), 3, 2)
        self.cache_dir_input = QLineEdit(form_card)
        self.cache_dir_input.setObjectName("tetra_cache_dir_input")
        self.cache_dir_input.setPlaceholderText("Optional cache dir for public dataset")
        grid.addWidget(self.cache_dir_input, 3, 3)

        grid.setColumnStretch(1, 1)
        grid.setColumnStretch(3, 1)
        form_layout.addLayout(grid)

        action_row = QHBoxLayout()
        action_row.setContentsMargins(0, 4, 0, 0)
        action_row.setSpacing(8)

        self.run_btn = QPushButton("Compute Diff", form_card)
        self.run_btn.setObjectName("tetra_run_btn")
        self.run_btn.setProperty("primary", True)
        self.run_btn.clicked.connect(self._on_run_clicked)
        action_row.addWidget(self.run_btn)

        self.cancel_btn = QPushButton("Cancel", form_card)
        self.cancel_btn.setObjectName("tetra_cancel_btn")
        self.cancel_btn.setProperty("danger", True)
        self.cancel_btn.setEnabled(False)
        self.cancel_btn.clicked.connect(self._on_cancel_clicked)
        action_row.addWidget(self.cancel_btn)

        self.export_png_btn = QPushButton("Export PNG", form_card)
        self.export_png_btn.setObjectName("tetra_export_png_btn")
        self.export_png_btn.clicked.connect(self._on_export_png)
        action_row.addWidget(self.export_png_btn)

        action_row.addStretch(1)
        form_layout.addLayout(action_row)

        self.progress_bar = QProgressBar(form_card)
        self.progress_bar.setObjectName("tetra_progress_bar")
        self.progress_bar.setRange(0, 100)
        self.progress_bar.setValue(0)
        self.progress_bar.setVisible(False)
        form_layout.addWidget(self.progress_bar)

        self.status_label = QLabel(
            "Zero-cloud 3D MRI reader ready. Provide baseline and follow-up paths and click Compute Diff.",
            form_card,
        )
        self.status_label.setObjectName("tetra_status_label")
        self.status_label.setWordWrap(True)
        self.status_label.setProperty("secondary", True)
        form_layout.addWidget(self.status_label)
        root.addWidget(form_card)

        mid_row = QHBoxLayout()
        mid_row.setContentsMargins(0, 0, 0, 0)
        mid_row.setSpacing(10)

        metrics_card, metrics_layout = make_card("Quantitative Volumetric & Spatial Metrics", self)
        self.metrics_table = QTableWidget(0, 3, metrics_card)
        self.metrics_table.setObjectName("tetra_metrics_table")
        self.metrics_table.setHorizontalHeaderLabels(["Metric", "Value", "Units / Context"])
        self.metrics_table.setAlternatingRowColors(True)
        self.metrics_table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.metrics_table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.metrics_table.setWordWrap(True)
        v_hdr = self.metrics_table.verticalHeader()
        if v_hdr is not None:
            v_hdr.setVisible(False)
        h_hdr = self.metrics_table.horizontalHeader()
        if h_hdr is not None:
            h_hdr.setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
            h_hdr.setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
            h_hdr.setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)
        self.metrics_table.setMinimumHeight(210)
        metrics_layout.addWidget(self.metrics_table, 1)
        mid_row.addWidget(metrics_card, 5)

        preview_card, preview_layout = make_card("3-Plane Axial / Coronal / Sagittal Overlay", self)
        self.preview_label = QLabel(
            "3-plane MRI longitudinal diff overlay preview appears here after computation.",
            preview_card,
        )
        self.preview_label.setObjectName("tetra_preview_label")
        self.preview_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.preview_label.setWordWrap(True)
        self.preview_label.setMinimumSize(320, 210)
        self.preview_label.setSizePolicy(
            QSizePolicy.Policy.Expanding,
            QSizePolicy.Policy.Expanding,
        )
        preview_layout.addWidget(self.preview_label, 1)
        mid_row.addWidget(preview_card, 6)

        root.addLayout(mid_row, 1)

        glossary_card, glossary_layout = make_card(
            "Plain-English Summary & Neuro-Oncology MRI Glossary",
            self,
        )
        self.summary_view = QTextEdit(glossary_card)
        self.summary_view.setObjectName("tetra_glossary_view")
        self.glossary_view = self.summary_view
        self.summary_view.setReadOnly(True)
        self.summary_view.setMinimumHeight(165)
        self.summary_view.setPlainText(_default_glossary_text())
        glossary_layout.addWidget(self.summary_view)
        root.addWidget(glossary_card, 1)

        export_card, export_layout = make_card("Export MRI Diff Report", self)
        exp_grid = QGridLayout()
        exp_grid.setContentsMargins(0, 0, 0, 0)
        exp_grid.setHorizontalSpacing(10)
        exp_grid.setVerticalSpacing(8)

        exp_grid.addWidget(QLabel("JSON Path:", export_card), 0, 0)
        self.out_json_input = QLineEdit(export_card)
        self.out_json_input.setObjectName("tetra_out_json_input")
        self.out_json_input.setPlaceholderText("Output JSON path (e.g. /path/to/mri_diff.json)")
        exp_grid.addWidget(self.out_json_input, 0, 1)

        exp_grid.addWidget(QLabel("Markdown Path:", export_card), 1, 0)
        self.out_md_input = QLineEdit(export_card)
        self.out_md_input.setObjectName("tetra_out_md_input")
        self.out_md_input.setPlaceholderText("Output Markdown path (e.g. /path/to/mri_diff.md)")
        exp_grid.addWidget(self.out_md_input, 1, 1)
        exp_grid.setColumnStretch(1, 1)
        export_layout.addLayout(exp_grid)

        self.export_bar = JsonMarkdownExportBar(include_pdf=False, parent=export_card)
        self.export_bar.json_button.setObjectName("tetra_export_json_btn")
        self.export_bar.markdown_button.setObjectName("tetra_export_md_btn")
        self.export_bar.export_json_requested.connect(self._on_export_json)
        self.export_bar.export_markdown_requested.connect(self._on_export_markdown)
        export_layout.addWidget(self.export_bar)

        boundary_lbl = QLabel(
            "Boundary: advisory_only=True | clinical_action_authorized=False | sentience_claimed=False",
            export_card,
        )
        boundary_lbl.setWordWrap(True)
        boundary_lbl.setProperty("muted", True)
        export_layout.addWidget(boundary_lbl)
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
            self._state_badge.set_status("Zero-Cloud Ready", "neutral")

    def _set_busy(self, busy: bool) -> None:
        self.run_btn.setEnabled(not busy)
        self.export_png_btn.setEnabled(not busy)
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

        baseline_raw = self.baseline_input.text().strip()
        followup_raw = self.followup_input.text().strip()
        pub_ds = str(self.public_dataset_combo.currentData() or "").strip()
        cache_dir_raw = self.cache_dir_input.text().strip()
        thr_z_raw = float(self.threshold_z_spin.value())
        report_raw = self.report_input.text()
        out_png_raw = self.out_png_input.text().strip()

        try:
            if "\u2014" in report_raw:
                raise ValidationError("Radiology report input must not contain U+2014 em dashes.")
            thr_z = validate_positive_float(thr_z_raw, name="threshold-z", allow_zero=False)
            if pub_ds and (baseline_raw or followup_raw):
                raise ValidationError(
                    "Specify either local baseline and follow-up paths OR a public dataset, not both."
                )
            if not pub_ds and (not baseline_raw or not followup_raw):
                raise ValidationError(
                    "Both baseline and follow-up MRI paths are required unless a public dataset is selected."
                )
            out_png_path: Path | None = None
            if out_png_raw:
                out_png_path = Path(out_png_raw)
                if out_png_path.exists() and out_png_path.is_dir():
                    raise ValidationError(
                        f"PNG output path points to an existing directory: {out_png_path}"
                    )
            cache_dir_path: Path | None = None
            if cache_dir_raw:
                cache_dir_path = Path(cache_dir_raw)
                if cache_dir_path.exists() and cache_dir_path.is_file():
                    raise ValidationError(
                        f"Cache dir points to an existing regular file: {cache_dir_path}"
                    )
        except ValidationError as exc:
            self._set_status(f"ValidationError: {exc}", kind="err")
            return

        report_opt: str | None = report_raw.strip() if report_raw.strip() else None

        self._set_busy(True)
        mode_lbl = f"public dataset {pub_ds}" if pub_ds else "local zero-cloud volumes"
        self._set_status(
            f"Computing 3D MRI longitudinal diff ({mode_lbl})...",
            kind="info",
            badge_text="Computing",
        )

        def _task(
            token: CancellationToken,
            progress_cb: ProgressCallback,
        ) -> tuple[dict[str, Any], QImage]:
            token.raise_if_cancelled()
            if pub_ds:
                progress_cb(20, f"Resolving open-access MRI dataset {pub_ds}...")
                client = make_cancellable_http_client(token, timeout=45.0, max_retries=2)
                base_p, fu_p, ds_info = fetch_public_dataset(
                    pub_ds,
                    cache_dir=cache_dir_path,
                    http_client=client,
                )
            else:
                base_p = Path(baseline_raw)
                fu_p = Path(followup_raw)
                ds_info = {"dataset_id": "local", "zero_cloud": True}

            token.raise_if_cancelled()
            progress_cb(55, "Running 3D MAD z-score segmentation and 3-plane overlay...")

            if out_png_path is not None:
                with MATPLOTLIB_LOCK:
                    token.raise_if_cancelled()
                    res = compute_mri_diff(
                        base_p,
                        fu_p,
                        threshold_z=thr_z,
                        report_text=report_opt,
                        out_png=out_png_path,
                        dataset_info=ds_info,
                    )
                img = QImage(str(out_png_path)).copy()
            else:
                with tempfile.TemporaryDirectory(prefix="tetra_mri_preview_") as tmpdir:
                    tmp_png = Path(tmpdir) / "preview_overlay.png"
                    with MATPLOTLIB_LOCK:
                        token.raise_if_cancelled()
                        res = compute_mri_diff(
                            base_p,
                            fu_p,
                            threshold_z=thr_z,
                            report_text=report_opt,
                            out_png=tmp_png,
                            dataset_info=ds_info,
                        )
                    img = QImage(str(tmp_png)).copy()
                    res["out_png"] = None

            token.raise_if_cancelled()
            progress_cb(95, "Finalizing MRI metrics and glossary translations...")
            return res, img

        def _on_progress(pct: int, msg: str) -> None:
            if self.progress_bar.maximum() == 0:
                self.progress_bar.setRange(0, 100)
            self.progress_bar.setValue(pct)
            self.status_label.setText(clean_str(msg))

        def _on_succeeded(payload: Any) -> None:
            if not isinstance(payload, tuple) or len(payload) != 2:
                self._set_status("Error: Unexpected MRI diff output payload.", kind="err")
                return
            res, img = payload
            if not isinstance(res, dict):
                self._set_status("Error: Invalid MRI diff result dictionary.", kind="err")
                return
            self._last_result = res
            if isinstance(img, QImage) and not img.isNull():
                self._last_png_image = img
                pm = QPixmap.fromImage(img)
                if not pm.isNull():
                    scaled_w = max(320, min(560, pm.width()))
                    pm_scaled = pm.scaledToWidth(
                        scaled_w,
                        Qt.TransformationMode.SmoothTransformation,
                    )
                    self.preview_label.setPixmap(pm_scaled)
            self._populate_results(res)

        def _on_failed(err: str) -> None:
            self._set_status(f"MRI diff failed: {err}", kind="err")

        def _on_cancelled() -> None:
            self._set_status("MRI diff cancelled by user.", kind="warn")

        def _on_finished() -> None:
            self._active_handle = None
            self._set_busy(False)

        self._active_handle = run_in_thread(
            _task,
            label="Tetra 3D MRI Diff",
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
            self._set_status("Cancelling MRI diff...", kind="warn", badge_text="Cancelling")

    def _populate_results(self, res: dict[str, Any]) -> None:
        base_info = res.get("baseline", {}) if isinstance(res.get("baseline"), dict) else {}
        fu_info = res.get("followup", {}) if isinstance(res.get("followup"), dict) else {}
        resampled = bool(fu_info.get("resampled_to_baseline", False))
        zero_var = bool(res.get("zero_variance", False))

        rows = [
            ("Baseline ROI Volume", f"{float(res.get('baseline_roi_ml', 0.0)):.4f}", "mL"),
            ("Follow-up ROI Volume", f"{float(res.get('followup_roi_ml', 0.0)):.4f}", "mL"),
            (
                "Volume Delta",
                f"{float(res.get('volume_delta_ml', 0.0)):+.4f}",
                f"{float(res.get('volume_delta_pct', 0.0)):+.2f}%",
            ),
            ("Dice Similarity", f"{float(res.get('dice', 0.0)):.4f}", "0.0 to 1.0 spatial overlap"),
            ("Jaccard Overlap", f"{float(res.get('jaccard', 0.0)):.4f}", "0.0 to 1.0 IoU"),
            ("ROI Centroid Shift", f"{float(res.get('centroid_shift_mm', 0.0)):.3f}", "mm"),
            ("Midline Shift Proxy", f"{float(res.get('midline_shift_proxy_mm', 0.0)):.3f}", "mm lateral asymmetry"),
            ("Voxel Spacing", clean_str(res.get("voxel_spacing_mm", [])), "mm (X, Y, Z)"),
            (
                "Grid Shapes",
                f"{base_info.get('shape', [])} -> {fu_info.get('shape', [])}",
                "Resampled to baseline" if resampled else "Matched native grid",
            ),
            (
                "Zero-Variance Guard",
                "Active (0.0 fallback)" if zero_var else "Normal signal variance",
                f"Reader: {clean_str(base_info.get('reader_backend', 'pure_python'))}",
            ),
        ]

        self.metrics_table.setRowCount(len(rows))
        for r_idx, (m_name, m_val, m_ctx) in enumerate(rows):
            it_name = QTableWidgetItem(clean_str(m_name))
            it_val = QTableWidgetItem(clean_str(m_val))
            it_val.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
            it_ctx = QTableWidgetItem(clean_str(m_ctx))
            self.metrics_table.setItem(r_idx, 0, it_name)
            self.metrics_table.setItem(r_idx, 1, it_val)
            self.metrics_table.setItem(r_idx, 2, it_ctx)

        lines: list[str] = [
            "Plain-English Longitudinal Summary:",
            f"  {clean_str(res.get('plain_english_summary', ''))}",
            "",
        ]
        warnings = res.get("warnings") or []
        if warnings:
            lines.append("Notes & Caveats:")
            for w in warnings:
                lines.append(f"  - {clean_str(w)}")
            lines.append("")

        detected = res.get("detected_terms") or []
        explanations = res.get("report_text_explanations") or {}
        if res.get("report_text_provided"):
            lines.append("Detected Radiology Report Terms:")
            if detected:
                for term in detected:
                    lines.append(f"  - {clean_str(term)}: {clean_str(explanations.get(term, ''))}")
            else:
                lines.append("  - No glossary keywords matched in the supplied report snippet.")
            lines.append("")

        lines.append("Radiology Glossary (Plain English):")
        raw_gloss = res.get("glossary")
        glossary_map: dict[str, Any] = (
            dict(raw_gloss) if isinstance(raw_gloss, dict) else dict(RADIOLOGY_GLOSSARY)
        )
        for term, desc in glossary_map.items():
            lines.append(f"  - {clean_str(term)}: {clean_str(desc)}")
        lines.extend(
            [
                "",
                "Boundary: advisory_only=True | clinical_action_authorized=False | sentience_claimed=False",
            ]
        )
        self.summary_view.setPlainText("\n".join(lines))

        badge_lbl = (
            "Zero-Variance (0.0 mL)"
            if zero_var
            else f"Dice {float(res.get('dice', 0.0)):.3f} | Delta {float(res.get('volume_delta_ml', 0.0)):+.2f} mL"
        )
        self._set_status(
            f"MRI diff complete: Base {float(res.get('baseline_roi_ml', 0.0)):.2f} mL -> "
            f"Follow-up {float(res.get('followup_roi_ml', 0.0)):.2f} mL "
            f"(Dice {float(res.get('dice', 0.0)):.3f}, Midline proxy {float(res.get('midline_shift_proxy_mm', 0.0)):.2f} mm).",
            kind="ok",
            badge_text=badge_lbl,
        )

    def _on_export_png(self) -> None:
        if self._last_png_image is None or self._last_png_image.isNull():
            self._set_status("ValidationError: Compute MRI diff before exporting PNG.", kind="err")
            return
        target = self._resolve_export_path(
            self.out_png_input,
            label="PNG export path",
            file_filter="PNG Images (*.png);;All Files (*)",
        )
        if target is None:
            return
        try:
            target.parent.mkdir(parents=True, exist_ok=True)
            ok = self._last_png_image.save(str(target), "PNG")
            if not ok:
                raise OSError(f"Failed to save PNG image to {target}")
        except OSError as exc:
            self._set_status(f"PNG export error: {exc}", kind="err")
            return
        self._set_status(f"Exported 3-plane PNG overlay to {target}", kind="ok", badge_text="PNG Saved")

    def _on_export_json(self) -> None:
        if self._last_result is None:
            self._set_status("ValidationError: Compute MRI diff before exporting JSON.", kind="err")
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
                "ValidationError: Compute MRI diff before exporting Markdown.",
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
            md_text = render_markdown_report(self._last_result)
            written = JsonMarkdownExportBar.write_markdown_file(target, md_text)
        except (ValidationError, ValueError, OSError) as exc:
            self._set_status(f"Markdown export error: {exc}", kind="err")
            return
        self._set_status(f"Exported Markdown to {written}", kind="ok", badge_text="MD Saved")


__all__ = ["MriDiffTab"]
