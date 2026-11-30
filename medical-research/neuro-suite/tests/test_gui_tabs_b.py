"""Unit, Tier-5 adversarial, and layout audit tests for M3 Sister Tabs Group B (Builds 5-8)."""

from __future__ import annotations

import gzip
import json
import os
import re
import struct
import time
from pathlib import Path
from typing import Any

import numpy as np
import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PyQt6.QtCore import QEventLoop
from PyQt6.QtWidgets import (
    QApplication,
    QCheckBox,
    QFileDialog,
    QGroupBox,
    QLabel,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QRadioButton,
    QTableWidget,
    QTextEdit,
    QWidget,
)

from neuro_suite.core.http import HttpClient
from neuro_suite.gui.main_window import NeuroWorkbenchWindow, audit_window_layout
from neuro_suite.gui.tabs import create_tab
from neuro_suite.gui.tabs.base import BaseSisterTab, PlaceholderSisterTab
from neuro_suite.gui.tabs.tab_bbb import DEFAULT_TARGETS_CSV, BbbMinerTab
from neuro_suite.gui.tabs.tab_clash import ClashAuditorTab
from neuro_suite.gui.tabs.tab_mri import MriDiffTab
from neuro_suite.gui.tabs.tab_shield import ShieldTab
from neuro_suite.gui.themes import ThemeMode


@pytest.fixture(scope="module")
def qapp() -> QApplication:
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    inst = QApplication.instance()
    if isinstance(inst, QApplication):
        return inst
    return QApplication(["pytest-gui-tabs-b"])


def _pump_until(
    app: QApplication,
    predicate: Any,
    *,
    timeout_ms: int = 10000,
) -> bool:
    deadline = time.monotonic() + timeout_ms / 1000.0
    while time.monotonic() < deadline:
        app.processEvents(QEventLoop.ProcessEventsFlag.AllEvents, 25)
        if predicate():
            return True
        time.sleep(0.01)
    app.processEvents(QEventLoop.ProcessEventsFlag.AllEvents, 25)
    return bool(predicate())


def _collect_non_input_texts(root: QWidget) -> str:
    parts: list[str] = []
    for w in root.findChildren(QWidget):
        if isinstance(w, QLabel) and w.text():
            parts.append(w.text())
        elif isinstance(w, QGroupBox) and w.title():
            parts.append(w.title())
        elif isinstance(w, (QPushButton, QCheckBox, QRadioButton)) and w.text():
            parts.append(w.text())
        elif isinstance(w, (QTextEdit, QPlainTextEdit)) and w.isReadOnly() and w.toPlainText():
            parts.append(w.toPlainText())
        elif isinstance(w, QTableWidget):
            for c in range(w.columnCount()):
                hi = w.horizontalHeaderItem(c)
                if hi and hi.text():
                    parts.append(hi.text())
            for r in range(w.rowCount()):
                for c in range(w.columnCount()):
                    it = w.item(r, c)
                    if it and it.text():
                        parts.append(it.text())
    return "\n".join(parts)


def _write_nifti_gz(
    path: Path,
    arr_3d: np.ndarray,
    voxel_mm: tuple[float, float, float] = (2.0, 2.0, 2.0),
) -> Path:
    arr = np.asarray(arr_3d, dtype="<f4")
    nx, ny, nz = arr.shape
    vx, vy, vz = voxel_mm
    hdr = bytearray(348)
    struct.pack_into("<i", hdr, 0, 348)
    struct.pack_into("<8h", hdr, 40, 3, nx, ny, nz, 1, 1, 1, 1)
    struct.pack_into("<2h", hdr, 70, 16, 32)
    struct.pack_into("<8f", hdr, 76, 1.0, vx, vy, vz, 1.0, 1.0, 1.0, 1.0)
    struct.pack_into("<f", hdr, 108, 352.0)
    struct.pack_into("<2f", hdr, 112, 1.0, 0.0)
    hdr[123] = 2
    hdr[344:348] = b"n+1\x00"
    raw = bytes(hdr) + b"\x00\x00\x00\x00" + arr.tobytes(order="F")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(gzip.compress(raw))
    return path


def _make_phantom(
    shape: tuple[int, int, int] = (28, 28, 20),
    lesion_radius: float = 3.2,
    lesion_intensity: float = 225.0,
) -> np.ndarray:
    nx, ny, nz = shape
    x, y, z = np.ogrid[:nx, :ny, :nz]
    cx, cy, cz = nx / 2.0, ny / 2.0, nz / 2.0
    brain = (
        ((x - cx) / (nx * 0.36)) ** 2
        + ((y - cy) / (ny * 0.40)) ** 2
        + ((z - cz) / (nz * 0.36)) ** 2
    ) <= 1.0
    vol = np.zeros(shape, dtype=np.float32)
    bg = np.broadcast_to(70.0 + 8.0 * np.sin(x / 3.0), shape)
    vol[brain] = bg[brain]
    lx, ly, lz = cx + 3.0, cy, cz
    lesion = ((x - lx) ** 2 + (y - ly) ** 2 + (z - lz) ** 2) <= (lesion_radius**2)
    vol[lesion & brain] = lesion_intensity
    return vol


def test_group_b_tabs_registry_object_names_and_governance(qapp: QApplication) -> None:
    expected: dict[str, tuple[type[BaseSisterTab], int, str, tuple[int, int], list[str]]] = {
        "mono": (
            ClashAuditorTab,
            5,
            "Mono",
            (2, -1),
            [
                "mono_drugs_input",
                "mono_rxnorm_checkbox",
                "mono_dailymed_checkbox",
                "mono_run_btn",
                "mono_cancel_btn",
                "mono_out_json_input",
                "mono_export_json_btn",
                "mono_out_md_input",
                "mono_export_md_btn",
                "mono_results_table",
                "mono_detail_view",
                "mono_review_summary",
                "mono_status_label",
            ],
        ),
        "flora": (
            BbbMinerTab,
            6,
            "Flora",
            (-2, 1),
            [
                "flora_targets_input",
                "flora_min_mpo_input",
                "flora_max_nm_input",
                "flora_top_check_input",
                "flora_run_btn",
                "flora_cancel_btn",
                "flora_out_json_input",
                "flora_export_json_btn",
                "flora_out_md_input",
                "flora_export_md_btn",
                "flora_results_table",
                "flora_detail_view",
                "flora_highlight_summary",
                "flora_status_label",
            ],
        ),
        "tetra": (
            MriDiffTab,
            7,
            "Tetra",
            (1, 0),
            [
                "tetra_baseline_input",
                "tetra_followup_input",
                "tetra_public_dataset_combo",
                "tetra_threshold_z_input",
                "tetra_report_input",
                "tetra_out_png_input",
                "tetra_run_btn",
                "tetra_cancel_btn",
                "tetra_export_png_btn",
                "tetra_out_json_input",
                "tetra_export_json_btn",
                "tetra_out_md_input",
                "tetra_export_md_btn",
                "tetra_metrics_table",
                "tetra_preview_label",
                "tetra_summary_view",
                "tetra_status_label",
            ],
        ),
        "lumen": (
            ShieldTab,
            8,
            "Lumen",
            (-1, 0),
            [
                "lumen_preset_combo",
                "lumen_tint_slider",
                "lumen_vol_slider",
                "lumen_dry_run_checkbox",
                "lumen_chime_checkbox",
                "lumen_state_path",
                "lumen_pid_path",
                "lumen_apply_btn",
                "lumen_restore_btn",
                "lumen_status_btn",
                "lumen_systemd_btn",
                "lumen_out_json_input",
                "lumen_export_json_btn",
                "lumen_detail_view",
                "lumen_status_label",
            ],
        ),
    }

    for slug, (cls, build_id, sister, coords, names) in expected.items():
        tab = create_tab(slug, dry_run_shield=True)
        assert isinstance(tab, cls)
        assert not isinstance(tab, PlaceholderSisterTab)
        assert tab.build_id == build_id
        assert tab.sister == sister
        assert tab.coords == coords
        assert tab.advisory_only is True
        assert tab.clinical_action_authorized is False
        assert tab.sentience_claimed is False

        for obj_name in names:
            found = tab.findChild(QWidget, obj_name)
            assert found is not None, f"Missing widget {obj_name!r} on {slug}"

        for lbl in tab.findChildren(QLabel):
            txt = lbl.text()
            assert "Module Pending Plug-In" not in txt
            assert "\u2014" not in txt

        tab.cleanup()
        tab.close()


def test_mono_clash_tab_validation_mocked_audit_exports_and_cancel(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    qapp: QApplication,
) -> None:
    def _no_modal(*_args: Any, **_kwargs: Any) -> Any:
        raise AssertionError("Modal dialog must never be called")

    monkeypatch.setattr(QFileDialog, "getSaveFileName", _no_modal)
    monkeypatch.setattr(QMessageBox, "exec", _no_modal)

    tab = ClashAuditorTab(dry_run_shield=True)
    tab.show()
    qapp.processEvents()

    for bad_input in ("   ", "dexamethasone", "ibuprofen, IBUPROFEN", "drugA \u2014 drugB"):
        tab.drugs_input.setText(bad_input)
        tab.run_btn.click()
        assert _pump_until(qapp, lambda: tab.worker_tracker.active_count() == 0)
        assert "ValidationError" in tab.status_label.text()
        assert "\u2014" not in tab.status_label.text()

    class _MockClashClient(HttpClient):
        def fetch_json(self, url: str, *, timeout: float | None = None, headers: Any = None) -> Any:
            if "rxcui.json" in url:
                return {"idGroup": {"rxnormId": ["3264"]}}
            if "properties.json" in url:
                return {"properties": {"tty": "IN", "name": "dexamethasone"}}
            if "dailymed" in url:
                return {
                    "data": [
                        {
                            "setid": "set-dex-001",
                            "title": "DEXAMETHASONE TABLET",
                            "published_date": "2025-01-01",
                        }
                    ]
                }
            if "api.fda.gov" in url:
                if "carbamazepine" in url.lower():
                    return {
                        "results": [
                            {
                                "set_id": "set-cbz-1",
                                "effective_time": "20250101",
                                "openfda": {
                                    "generic_name": ["CARBAMAZEPINE"],
                                    "brand_name": ["TEGRETOL"],
                                },
                                "boxed_warning": ["APLASTIC ANEMIA \u2014 SERIOUS DERMATOLOGIC REACTIONS."],
                                "drug_interactions": [
                                    "Carbamazepine is a potent CYP3A4 inducer and may decrease dexamethasone concentrations."
                                ],
                                "clinical_pharmacology": ["Carbamazepine induces CYP3A4 metabolism."],
                                "warnings": ["May affect seizure control on abrupt withdrawal."],
                            }
                        ]
                    }
                return {
                    "results": [
                        {
                            "set_id": "set-dex-1",
                            "effective_time": "20250201",
                            "openfda": {
                                "generic_name": ["DEXAMETHASONE"],
                                "brand_name": ["DECADRON"],
                            },
                            "drug_interactions": [
                                "Dexamethasone is a CYP3A4 substrate; CYP3A4 inducers such as carbamazepine increase clearance."
                            ],
                            "clinical_pharmacology": ["Dexamethasone is metabolized via CYP3A4."],
                            "warnings": ["Gastrointestinal ulceration and peptic ulcer risk."],
                        }
                    ]
                }
            if "chembl" in url:
                return {
                    "molecules": [
                        {
                            "molecule_chembl_id": "CHEMBL384467",
                            "molecule_properties": {
                                "full_mwt": 392.47,
                                "alogp": 1.68,
                                "psa": 94.83,
                                "hbd": 3,
                            },
                        }
                    ]
                }
            return {}

    monkeypatch.setattr(
        "neuro_suite.gui.tabs.tab_clash.make_cancellable_http_client",
        lambda *_a, **_kw: _MockClashClient(),
    )

    tab.rxnorm_checkbox.setChecked(True)
    tab.dailymed_checkbox.setChecked(True)
    tab.drugs_input.setText("carbamazepine, dexamethasone")
    tab.run_btn.click()
    assert _pump_until(
        qapp,
        lambda: tab.results_table.rowCount() >= 3 and tab.worker_tracker.active_count() == 0,
    )

    all_txt = _collect_non_input_texts(tab)
    assert "HIGH_REVIEW" in all_txt
    assert "carbamazepine" in all_txt.lower()
    assert "\u2014" not in all_txt

    tab.results_table.selectRow(0)
    tab._on_cell_clicked(0, 0)
    qapp.processEvents()
    assert "Selected Pairwise Clash" in tab.detail_view.toPlainText()

    tab.results_table.selectRow(1)
    tab._on_cell_clicked(1, 0)
    qapp.processEvents()
    assert "Selected Drug Profile" in tab.detail_view.toPlainText()

    tab.full_summary_btn.click()
    assert "Regimen Audited" in tab.detail_view.toPlainText()

    tab.apply_theme(ThemeMode.FL41_ROSE_AMBER)
    tab.apply_theme(ThemeMode.DARK_OBSERVATORY)

    tab.out_json_input.setText("")
    tab.export_bar.json_button.click()
    assert "ValidationError" in tab.status_label.text()

    out_json = tmp_path / "mono.json"
    out_md = tmp_path / "mono.md"
    tab.out_json_input.setText(str(out_json))
    tab.out_md_input.setText(str(out_md))
    tab.export_bar.json_button.click()
    tab.export_bar.markdown_button.click()

    assert out_json.is_file() and out_md.is_file()
    payload = json.loads(out_json.read_text(encoding="utf-8"))
    assert payload["advisory_only"] is True
    assert payload["clinical_action_authorized"] is False
    assert payload["sentience_claimed"] is False
    assert "\u2014" not in out_md.read_text(encoding="utf-8")

    tab.cleanup()
    tab.close()


def test_flora_bbb_tab_validation_mocked_miner_and_exports(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    qapp: QApplication,
) -> None:
    tab = BbbMinerTab(dry_run_shield=True)
    tab.show()
    qapp.processEvents()

    assert tab.targets_input.text() == DEFAULT_TARGETS_CSV

    for bad_targets in ("   ", "KDR, ", "UNKNOWN_GENE_99", "KDR \u2014 EGFR"):
        tab.targets_input.setText(bad_targets)
        tab.run_btn.click()
        assert _pump_until(qapp, lambda: tab.worker_tracker.active_count() == 0)
        assert "ValidationError" in tab.status_label.text()

    tab.reset_targets_btn.click()
    assert tab.targets_input.text() == DEFAULT_TARGETS_CSV

    class _MockBbbClient(HttpClient):
        def fetch_json(self, url: str, *, timeout: float | None = None, headers: Any = None) -> Any:
            if "molecule.json" in url:
                return {
                    "molecules": [
                        {
                            "molecule_chembl_id": "CHEMBL2403108",
                            "pref_name": "FRUQUINTINIB",
                            "oral": True,
                            "first_approval": 2018,
                            "atc_classifications": ["L01EK04"],
                            "molecule_properties": {
                                "full_mwt": 393.39,
                                "alogp": 3.25,
                                "psa": 87.3,
                                "hbd": 1,
                            },
                        },
                        {
                            "molecule_chembl_id": "CHEMBL553",
                            "pref_name": "ERLOTINIB",
                            "oral": True,
                            "first_approval": 2004,
                            "atc_classifications": ["L01EB02"],
                            "molecule_properties": {
                                "full_mwt": 393.44,
                                "alogp": 3.20,
                                "psa": 74.73,
                                "hbd": 1,
                            },
                        },
                    ],
                    "page_meta": {"next": None},
                }
            if "activity.json" in url:
                return {
                    "activities": [
                        {
                            "molecule_chembl_id": "CHEMBL2403108",
                            "target_chembl_id": "CHEMBL279",
                            "standard_type": "IC50",
                            "standard_value": "35.0",
                            "assay_chembl_id": "CHEMBL_ASSAY_1",
                            "document_chembl_id": "CHEMBL_DOC_1",
                            "document_journal": "J Med Chem",
                        },
                        {
                            "molecule_chembl_id": "CHEMBL553",
                            "target_chembl_id": "CHEMBL203",
                            "standard_type": "IC50",
                            "standard_value": "2.0",
                            "assay_chembl_id": "CHEMBL_ASSAY_2",
                            "document_chembl_id": "CHEMBL_DOC_2",
                            "document_journal": "Cancer Res",
                        },
                    ],
                    "page_meta": {"next": None},
                }
            if "clinicaltrials.gov" in url:
                if "ERLOTINIB" in url.upper():
                    return {
                        "studies": [
                            {
                                "protocolSection": {
                                    "identificationModule": {"nctId": "NCT03732352"},
                                    "statusModule": {"overallStatus": "RECRUITING"},
                                }
                            }
                        ]
                    }
                return {"studies": []}
            return {}

    monkeypatch.setattr(
        "neuro_suite.gui.tabs.tab_bbb.make_cancellable_http_client",
        lambda *_a, **_kw: _MockBbbClient(),
    )

    tab.targets_input.setText("KDR,EGFR")
    tab.min_mpo_spin.setValue(4.0)
    tab.max_nm_spin.setValue(500.0)
    tab.top_check_spin.setValue(5)
    tab.run_btn.click()
    assert _pump_until(
        qapp,
        lambda: tab.results_table.rowCount() >= 2 and tab.worker_tracker.active_count() == 0,
    )

    all_txt = _collect_non_input_texts(tab)
    assert "fruquintinib" in all_txt.lower()
    assert "OVERLOOKED_REPURPOSING_CANDIDATE" in all_txt
    assert "VALIDATED_IN_BRAIN_TRIALS" in all_txt
    assert "\u2014" not in all_txt

    tab.apply_theme(ThemeMode.FL41_ROSE_AMBER)
    tab.apply_theme(ThemeMode.DARK_OBSERVATORY)

    out_json = tmp_path / "flora.json"
    out_md = tmp_path / "flora.md"
    tab.out_json_input.setText(str(out_json))
    tab.out_md_input.setText(str(out_md))
    tab.export_bar.json_button.click()
    tab.export_bar.markdown_button.click()
    assert out_json.is_file() and out_md.is_file()
    payload = json.loads(out_json.read_text(encoding="utf-8"))
    assert payload["advisory_only"] is True
    assert payload["clinical_action_authorized"] is False
    assert payload["sentience_claimed"] is False
    assert "fruquintinib" in out_md.read_text(encoding="utf-8").lower()

    tab.cleanup()
    tab.close()


def test_tetra_mri_tab_zero_cloud_diff_zero_variance_multigrid_and_exports(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    qapp: QApplication,
) -> None:
    monkeypatch.setenv("HTTP_PROXY", "http://127.0.0.1:1")
    monkeypatch.setenv("HTTPS_PROXY", "http://127.0.0.1:1")

    tab = MriDiffTab(dry_run_shield=True)
    tab.show()
    qapp.processEvents()

    # Empty baseline triggers inline ValidationError
    tab.baseline_input.setText("")
    tab.followup_input.setText("")
    tab.run_btn.click()
    assert _pump_until(qapp, lambda: tab.worker_tracker.active_count() == 0)
    assert "ValidationError" in tab.status_label.text()

    # Corrupt NIfTI surfaces clean worker error
    corrupt_path = tmp_path / "corrupt.nii.gz"
    corrupt_path.write_bytes(b"NOT_A_NIFTI_STREAM")
    tab.baseline_input.setText(str(corrupt_path))
    tab.followup_input.setText(str(corrupt_path))
    tab.run_btn.click()
    assert _pump_until(qapp, lambda: tab.worker_tracker.active_count() == 0)
    assert re.search(r"failed|corrupt|invalid", tab.status_label.text(), re.IGNORECASE)

    # Zero-variance volume diff: zero NaN strings in visible UI text
    zv_path = _write_nifti_gz(
        tmp_path / "zero_var.nii.gz",
        np.full((16, 16, 12), 42.0, dtype=np.float32),
    )
    zv_json = tmp_path / "zv.json"
    tab.baseline_input.setText(str(zv_path))
    tab.followup_input.setText(str(zv_path))
    tab.out_json_input.setText(str(zv_json))
    tab.run_btn.click()
    assert _pump_until(
        qapp,
        lambda: tab.metrics_table.rowCount() >= 5 and tab.worker_tracker.active_count() == 0,
    )

    zv_texts = _collect_non_input_texts(tab)
    assert "nan" not in zv_texts.lower(), f"Unexpected 'nan' substring in Tetra UI: {zv_texts}"
    assert "0.0" in zv_texts or "zero" in zv_texts.lower()
    tab.export_bar.json_button.click()
    zv_payload = json.loads(zv_json.read_text(encoding="utf-8"))
    assert float(zv_payload["dice"]) == 0.0
    assert float(zv_payload["baseline_roi_ml"]) == 0.0
    assert float(zv_payload["followup_roi_ml"]) == 0.0

    # Synthetic multi-grid phantom diff + report glossary + 3-plane PNG + MD export
    base_nii = _write_nifti_gz(
        tmp_path / "base_32.nii.gz",
        _make_phantom((32, 32, 20), lesion_radius=2.8, lesion_intensity=210.0),
    )
    fup_nii = _write_nifti_gz(
        tmp_path / "fup_16.nii.gz",
        _make_phantom((16, 16, 10), lesion_radius=2.2, lesion_intensity=245.0),
        voxel_mm=(4.0, 4.0, 4.0),
    )
    out_png = tmp_path / "mri_overlay.png"
    out_png2 = tmp_path / "mri_exported.png"
    out_md = tmp_path / "mri_report.md"

    tab.baseline_input.setText(str(base_nii))
    tab.followup_input.setText(str(fup_nii))
    tab.report_input.setText("FLAIR hyperintensity with vasogenic edema and midline shift")
    tab.out_png_input.setText(str(out_png))
    tab.out_md_input.setText(str(out_md))
    tab.run_btn.click()
    assert _pump_until(qapp, lambda: tab.worker_tracker.active_count() == 0 and out_png.is_file())

    pm = tab.preview_label.pixmap()
    assert pm is not None and not pm.isNull() and pm.width() >= 200
    summary_low = tab.summary_view.toPlainText().lower()
    for term in ("flair", "vasogenic edema", "midline shift"):
        assert term in summary_low

    tab.out_png_input.setText(str(out_png2))
    tab.export_png_btn.click()
    assert out_png2.is_file() and out_png2.stat().st_size > 1000

    tab.export_bar.markdown_button.click()
    assert out_md.is_file()
    md_txt = out_md.read_text(encoding="utf-8")
    assert "not medical advice" in md_txt.lower()
    assert "\u2014" not in md_txt

    tab.cleanup()
    tab.close()


def test_lumen_shield_tab_presets_sliders_dry_run_and_close_restore(
    tmp_path: Path,
    qapp: QApplication,
) -> None:
    tab = ShieldTab(dry_run_shield=True)
    tab.show()
    qapp.processEvents()

    assert tab.dry_run_checkbox.isChecked() is True
    assert tab.dry_run_checkbox.isEnabled() is False

    state_file = tmp_path / "lumen_unit_state.json"
    tab.state_path_input.setText(str(state_file))

    for idx in range(tab.preset_combo.count()):
        tab.preset_combo.setCurrentIndex(idx)
        qapp.processEvents()
    assert tab.preset_combo.currentData() == "deep"

    tab.tint_slider.setValue(48)
    tab.vol_slider.setValue(50)
    qapp.processEvents()
    assert tab.preset_combo.currentData() == "deep"

    tab.apply_btn.click()
    assert _pump_until(qapp, lambda: tab.worker_tracker.active_count() == 0 and state_file.is_file())
    saved_on = json.loads(state_file.read_text(encoding="utf-8"))
    assert saved_on["active"] is True
    assert saved_on["level"] == "deep"
    assert int(saved_on["target_temp"]) == 1850
    assert "1850" in _collect_non_input_texts(tab)

    out_json = tmp_path / "lumen_status.json"
    tab.out_json_input.setText(str(out_json))
    tab.export_json_btn.click()
    assert out_json.is_file()
    env_json = json.loads(out_json.read_text(encoding="utf-8"))
    assert env_json["advisory_only"] is True
    assert env_json["clinical_action_authorized"] is False
    assert env_json["sentience_claimed"] is False

    tab.status_btn.click()
    assert _pump_until(qapp, lambda: tab.worker_tracker.active_count() == 0)

    tab.systemd_btn.click()
    assert "[Service]" in tab.detail_view.toPlainText()

    tab.restore_btn.click()
    assert _pump_until(qapp, lambda: tab.worker_tracker.active_count() == 0 and not state_file.exists())
    assert re.search(r"off|restore", tab.status_label.text(), re.IGNORECASE)

    # Re-apply and verify cleanup() on close restores and removes state_file
    state_close = tmp_path / "lumen_close_unit.json"
    tab.state_path_input.setText(str(state_close))
    tab.apply_btn.click()
    assert _pump_until(qapp, lambda: tab.worker_tracker.active_count() == 0 and state_close.is_file())
    tab.cleanup()
    tab.close()
    assert not state_close.exists()


@pytest.mark.parametrize("size", [(1440, 900), (1280, 800), (1100, 720)])
@pytest.mark.parametrize("theme", [ThemeMode.DARK_OBSERVATORY, ThemeMode.FL41_ROSE_AMBER])
def test_group_b_and_all_tabs_layout_audit_across_resolutions_and_themes(
    size: tuple[int, int],
    theme: ThemeMode,
    qapp: QApplication,
) -> None:
    win = NeuroWorkbenchWindow(theme=theme, initial_tab="mono", dry_run_shield=True)
    win.resize(size[0], size[1])
    win.show()
    qapp.processEvents()

    for slug in win.all_tab_slugs():
        win.switch_tab(slug)
        qapp.processEvents()
        audit = audit_window_layout(win)
        assert audit["ok"] is True, f"Layout audit failed for {slug} @ {size} / {theme}: {audit}"

    win.close()
    qapp.processEvents()
