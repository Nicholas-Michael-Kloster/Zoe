"""Unit, Tier-5 adversarial, and layout audit tests for M3 Sister Tabs Group B (Builds 5-8)."""

from __future__ import annotations

import gzip
import json
import os
import re
import struct
import threading
import time
import urllib.error
import urllib.request
from email.message import Message
from pathlib import Path
from typing import Any

import numpy as np
import pytest
from pypdf import PdfReader

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PyQt6.QtCore import QEventLoop
from PyQt6.QtGui import QImage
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

from neuro_suite.builds import migraine_shield, mri_diff
from neuro_suite.core.http import HttpClient
from neuro_suite.gui.main_window import NeuroWorkbenchWindow, audit_window_layout
from neuro_suite.gui.tabs import create_tab
from neuro_suite.gui.tabs.base import BaseSisterTab, PlaceholderSisterTab
from neuro_suite.gui.tabs.tab_bbb import DEFAULT_TARGETS_CSV, BbbMinerTab
from neuro_suite.gui.tabs.tab_clash import ClashAuditorTab
from neuro_suite.gui.tabs.tab_mri import MriDiffTab
from neuro_suite.gui.tabs.tab_shield import ShieldTab
from neuro_suite.gui.tabs.tab_timeline import TimelineTab
from neuro_suite.gui.tabs.tab_trials import TrialsTab
from neuro_suite.gui.themes import ThemeMode
from neuro_suite.gui.workers import MATPLOTLIB_LOCK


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
                "mono_badges_summary",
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
                "tetra_glossary_view",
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
                "lumen_alpha_slider",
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
                "lumen_hardware_label",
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

        expected_btn_texts = {
            "mono": [("mono_run_btn", "Audit Regimen")],
            "flora": [("flora_run_btn", "Run BBB Miner")],
            "tetra": [("tetra_run_btn", "Compute Diff")],
            "lumen": [("lumen_apply_btn", "Apply Shield"), ("lumen_restore_btn", "Restore / Off")],
        }
        for btn_name, btn_text in expected_btn_texts[slug]:
            btn = tab.findChild(QPushButton, btn_name)
            assert btn is not None and btn.text() == btn_text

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


def test_mono_clash_tab_rejects_pii_and_over_15_drugs_inline(
    monkeypatch: pytest.MonkeyPatch,
    qapp: QApplication,
) -> None:
    def _no_modal(*_args: Any, **_kwargs: Any) -> Any:
        raise AssertionError("Modal dialog must never be called")

    def _no_worker_http(*_args: Any, **_kwargs: Any) -> Any:
        raise AssertionError("HTTP client must never be constructed for rejected inputs")

    def _no_worker_launch(*_args: Any, **_kwargs: Any) -> Any:
        raise AssertionError("QThread worker must never be launched for rejected inputs")

    monkeypatch.setattr(QFileDialog, "getSaveFileName", _no_modal)
    monkeypatch.setattr(QMessageBox, "exec", _no_modal)
    monkeypatch.setattr(
        "neuro_suite.gui.tabs.tab_clash.make_cancellable_http_client",
        _no_worker_http,
    )
    monkeypatch.setattr(
        "neuro_suite.gui.tabs.tab_clash.run_in_thread",
        _no_worker_launch,
    )

    tab = ClashAuditorTab(dry_run_shield=True)
    tab.show()
    qapp.processEvents()

    synthetic_ssn = "-".join(["123", "45", "6789"])
    pii_cases: list[tuple[str, tuple[str, ...]]] = [
        (f"{synthetic_ssn}, patient.zero@example.invalid", (synthetic_ssn, "patient.zero@example.invalid")),
        ("patient.zero@example.invalid, vorasidenib", ("patient.zero@example.invalid",)),
        ("(555) 123-4567, vorasidenib", ("555", "123-4567")),
        ("MRN: 998877, vorasidenib", ("998877",)),
        ("dob=1980-01-01, dexamethasone", ("1980-01-01",)),
    ]
    for pii_text, raw_fragments in pii_cases:
        tab.drugs_input.setText(pii_text)
        tab.run_btn.click()
        assert tab.worker_tracker.active_count() == 0
        qapp.processEvents()
        assert tab.worker_tracker.active_count() == 0
        status = tab.status_label.text()
        assert "ValidationError" in status
        assert "PII" in status
        assert "\u2014" not in status
        for frag in raw_fragments:
            assert frag not in status

    sixteen_drugs = ", ".join(f"testdrug{i:02d}" for i in range(1, 17))
    tab.drugs_input.setText(sixteen_drugs)
    tab.run_btn.click()
    assert tab.worker_tracker.active_count() == 0
    qapp.processEvents()
    assert tab.worker_tracker.active_count() == 0
    status_16 = tab.status_label.text()
    assert "ValidationError" in status_16
    assert "15" in status_16
    assert "\u2014" not in status_16

    fifteen_drugs = ", ".join(f"testdrug{i:02d}" for i in range(1, 16))
    tab.drugs_input.setText(fifteen_drugs)
    parsed_15 = tab._parse_drugs_input()
    assert len(parsed_15) == 15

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
    from neuro_suite.builds.migraine_shield import get_gnome_color_state, get_sink_volume

    gnome_before = get_gnome_color_state()
    sink_before = get_sink_volume()

    tab = ShieldTab(dry_run_shield=True)
    tab.show()
    qapp.processEvents()

    assert tab.dry_run_checkbox.isChecked() is True
    assert tab.dry_run_checkbox.isEnabled() is False
    assert tab.hardware_label.objectName() == "lumen_hardware_label"
    init_hw_txt = tab.hardware_label.text()
    assert "Hardware Status" in init_hw_txt
    assert "GNOME Night Light" in init_hw_txt
    assert "PipeWire Sink" in init_hw_txt
    assert "Display:" in init_hw_txt
    assert "\u2014" not in init_hw_txt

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
    hw_after_apply = tab.hardware_label.text()
    assert "Hardware Status [dry-run]:" in hw_after_apply
    assert "GNOME Night Light" in hw_after_apply
    assert "PipeWire Sink:" in hw_after_apply
    assert "\u2014" not in hw_after_apply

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
    hw_after_status = tab.hardware_label.text()
    assert "Hardware Status [dry-run]:" in hw_after_status
    assert "Display:" in hw_after_status

    tab.systemd_btn.click()
    assert "[Service]" in tab.detail_view.toPlainText()

    tab.restore_btn.click()
    assert _pump_until(qapp, lambda: tab.worker_tracker.active_count() == 0 and not state_file.exists())
    assert re.search(r"off|restore", tab.status_label.text(), re.IGNORECASE)
    hw_after_restore = tab.hardware_label.text()
    assert "Hardware Status [dry-run]:" in hw_after_restore
    assert "GNOME Night Light" in hw_after_restore

    assert get_gnome_color_state() == gnome_before
    assert get_sink_volume() == sink_before

    # Re-apply and verify cleanup() on close restores and removes state_file
    state_close = tmp_path / "lumen_close_unit.json"
    tab.state_path_input.setText(str(state_close))
    tab.apply_btn.click()
    assert _pump_until(qapp, lambda: tab.worker_tracker.active_count() == 0 and state_close.is_file())
    tab.cleanup()
    tab.close()
    assert not state_close.exists()
    assert get_gnome_color_state() == gnome_before
    assert get_sink_volume() == sink_before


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


def test_tier5_p3a_shield_mid_apply_cancel_close_cleans_up_state_file(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    qapp: QApplication,
) -> None:
    """ISSUE-01 / P3A: Mid-apply cancel/close after apply_shield_on writes state_file removes it."""
    state_file = tmp_path / "lumen_race_orphan.json"
    wrote_event = threading.Event()
    real_apply_on = migraine_shield.apply_shield_on
    tab_ref: list[ShieldTab] = []

    def _blocking_apply_on(*args: Any, **kwargs: Any) -> dict[str, Any]:
        res = real_apply_on(*args, **kwargs)
        wrote_event.set()
        deadline = time.monotonic() + 2.0
        while time.monotonic() < deadline:
            handle = tab_ref[0]._active_handle if tab_ref else None
            if handle is not None and handle.token.is_cancelled():
                break
            time.sleep(0.005)
        return res

    monkeypatch.setattr("neuro_suite.gui.tabs.tab_shield.apply_shield_on", _blocking_apply_on)

    tab = ShieldTab(dry_run_shield=True)
    tab_ref.append(tab)
    tab.show()
    qapp.processEvents()

    tab.state_path_input.setText(str(state_file))
    tab.apply_btn.click()
    assert wrote_event.wait(timeout=3.0)
    assert state_file.is_file()
    assert tab._session_shield_active is False
    assert tab._pending_apply is not None

    tab.cleanup()
    tab.close()
    qapp.processEvents()
    assert not state_file.exists()
    assert tab._pending_apply is None
    assert tab._session_shield_active is False


def test_tier5_p5b_shield_restore_honors_session_dry_run_over_toggled_checkbox(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    qapp: QApplication,
) -> None:
    """ISSUE-02 / P5B: Restore / Off uses _session_dry_run (and pending dry_run) when checkbox toggles."""
    calls: list[tuple[str, bool]] = []

    def _mock_on(
        level: str,
        max_vol: float,
        *,
        dry_run: bool = False,
        chime: bool = False,
        state_file: Any = None,
        pid_file: Any = None,
    ) -> dict[str, Any]:
        _ = (chime, state_file, pid_file)
        calls.append(("on", bool(dry_run)))
        return {
            "shield_active": True,
            "level": level,
            "target_temp_k": 2350,
            "target_max_vol": max_vol,
            "dry_run": dry_run,
            "state_file": str(state_file or ""),
            "state_persisted": True,
            "daemon_running": False,
            "pid_file": str(pid_file or ""),
            "live_gnome": {},
            "live_sink_volume": 0.45,
            "display_server": {"session_type": "x11", "recommended_qt_platform": "xcb"},
        }

    def _mock_off(
        *,
        dry_run: bool = False,
        chime: bool = False,
        state_file: Any = None,
        pid_file: Any = None,
    ) -> dict[str, Any]:
        _ = (chime, state_file, pid_file)
        calls.append(("off", bool(dry_run)))
        return {
            "shield_active": False,
            "level": "off",
            "target_temp_k": None,
            "target_max_vol": None,
            "dry_run": dry_run,
            "state_file": str(state_file or ""),
            "state_persisted": False,
            "daemon_running": False,
            "pid_file": str(pid_file or ""),
            "live_gnome": {},
            "live_sink_volume": 0.60,
            "display_server": {"session_type": "x11", "recommended_qt_platform": "xcb"},
        }

    monkeypatch.setattr("neuro_suite.gui.tabs.tab_shield._is_headless_platform", lambda: False)
    monkeypatch.setattr("neuro_suite.gui.tabs.tab_shield.apply_shield_on", _mock_on)
    monkeypatch.setattr("neuro_suite.gui.tabs.tab_shield.apply_shield_off", _mock_off)

    tab = ShieldTab(dry_run_shield=False)
    tab.show()
    qapp.processEvents()

    assert tab.dry_run_checkbox.isEnabled() is True
    assert tab.dry_run_checkbox.isChecked() is False

    state_file = tmp_path / "p5b_live_state.json"
    tab.state_path_input.setText(str(state_file))
    tab.apply_btn.click()
    assert _pump_until(qapp, lambda: tab.worker_tracker.active_count() == 0 and tab._session_shield_active)
    assert calls == [("on", False)]

    # Toggle dry_run_checkbox ON after live Apply, then click Restore / Off
    tab.dry_run_checkbox.setChecked(True)
    qapp.processEvents()
    tab.restore_btn.click()
    assert _pump_until(qapp, lambda: tab.worker_tracker.active_count() == 0 and not tab._session_shield_active)
    assert calls == [("on", False), ("off", False)]

    tab.cleanup()
    tab.close()


def test_tier5_p2c_prelock_cancel_tetra_does_not_write_png(
    tmp_path: Path,
    qapp: QApplication,
) -> None:
    """ISSUE-03 / P2C: Cancelling MriDiffTab while MATPLOTLIB_LOCK is held skips PNG write."""
    base_nii = _write_nifti_gz(tmp_path / "p2c_base.nii.gz", _make_phantom((24, 24, 16)))
    fup_nii = _write_nifti_gz(tmp_path / "p2c_fup.nii.gz", _make_phantom((24, 24, 16)))
    out_png = tmp_path / "cancelled_tetra.png"

    tab = MriDiffTab(dry_run_shield=True)
    tab.show()
    qapp.processEvents()

    tab.baseline_input.setText(str(base_nii))
    tab.followup_input.setText(str(fup_nii))
    tab.out_png_input.setText(str(out_png))

    assert MATPLOTLIB_LOCK.acquire(timeout=2.0)
    try:
        tab.run_btn.click()
        assert _pump_until(
            qapp,
            lambda: tab.worker_tracker.active_count() == 1
            and "3d mad z-score" in tab.status_label.text().lower(),
            timeout_ms=3000,
        )
        tab.cancel_btn.click()
    finally:
        MATPLOTLIB_LOCK.release()

    assert _pump_until(qapp, lambda: tab.worker_tracker.active_count() == 0, timeout_ms=4000)
    assert not out_png.exists()
    assert "cancel" in tab.status_label.text().lower()
    tab.cleanup()
    tab.close()


def test_tier5_p2b_concurrent_matplotlib_lock_across_gemma_eliza_tetra(
    tmp_path: Path,
    qapp: QApplication,
) -> None:
    """P2B regression: Concurrent Matplotlib PDF/PNG jobs serialize cleanly into nested dirs."""
    dossier_dir = Path("/home/cowboy/medical_research/neuro_oncology_live")

    gemma = TrialsTab(dry_run_shield=True)
    eliza = TimelineTab(dry_run_shield=True)
    tetra = MriDiffTab(dry_run_shield=True)
    gemma.show()
    eliza.show()
    tetra.show()
    qapp.processEvents()

    # Prepare Gemma cached result
    gemma.tumor_input.setText("glioma")
    gemma.cache_input.setText(str(dossier_dir / "clinical_trials_live.json"))
    gemma.run_btn.click()
    assert _pump_until(qapp, lambda: gemma.worker_tracker.active_count() == 0 and gemma._last_result is not None)

    # Prepare Eliza initialized DB
    eliza_db = tmp_path / "p2b_eliza.db"
    eliza.db_input.setText(str(eliza_db))
    eliza.init_btn.click()
    assert _pump_until(qapp, lambda: eliza.worker_tracker.active_count() == 0 and eliza_db.is_file())

    # Prepare Tetra local NIfTI volumes
    base_nii = _write_nifti_gz(tmp_path / "p2b_base.nii.gz", _make_phantom((24, 24, 16)))
    fup_nii = _write_nifti_gz(tmp_path / "p2b_fup.nii.gz", _make_phantom((24, 24, 16), lesion_radius=3.5))

    g_pdf = tmp_path / "nested_g" / "sub" / "gemma.pdf"
    e_pdf = tmp_path / "nested_e" / "sub" / "eliza.pdf"
    t_png = tmp_path / "nested_t" / "sub" / "tetra.png"

    gemma.out_pdf_input.setText(str(g_pdf))
    eliza.out_pdf_input.setText(str(e_pdf))
    tetra.baseline_input.setText(str(base_nii))
    tetra.followup_input.setText(str(fup_nii))
    tetra.out_png_input.setText(str(t_png))

    # Fire all 3 Matplotlib jobs concurrently
    gemma.export_pdf_btn.click()
    eliza.export_pdf_btn.click()
    tetra.run_btn.click()

    assert _pump_until(
        qapp,
        lambda: (
            gemma.worker_tracker.active_count() == 0
            and eliza.worker_tracker.active_count() == 0
            and tetra.worker_tracker.active_count() == 0
            and g_pdf.is_file()
            and e_pdf.is_file()
            and t_png.is_file()
        ),
        timeout_ms=20000,
    )

    assert len(PdfReader(str(g_pdf)).pages) == 1
    assert len(PdfReader(str(e_pdf)).pages) == 1
    img = QImage(str(t_png))
    assert not img.isNull() and img.width() >= 200

    for tab in (gemma, eliza, tetra):
        tab.cleanup()
        tab.close()


def test_tier5_p5c_midflight_cancel_mono_flora_and_tetra_public(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    qapp: QApplication,
) -> None:
    """P5C regression: local cancel_btn cancels mid-flight HTTP workers on Mono, Flora, and Tetra."""
    def _retry_429_urlopen(req: Any, timeout: float | None = None) -> Any:
        _ = timeout
        hdrs = Message()
        hdrs["Retry-After"] = "3"
        raise urllib.error.HTTPError(req.full_url, 429, "Too Many Requests", hdrs, None)

    monkeypatch.setattr(urllib.request, "urlopen", _retry_429_urlopen)

    mono = ClashAuditorTab(dry_run_shield=True)
    mono.show()
    qapp.processEvents()
    mono.drugs_input.setText("vorasidenib, dexamethasone")
    mono.run_btn.click()
    assert _pump_until(
        qapp,
        lambda: mono.worker_tracker.active_count() == 1 and mono.cancel_btn.isEnabled(),
        timeout_ms=2000,
    )
    mono.cancel_btn.click()
    assert _pump_until(qapp, lambda: mono.worker_tracker.active_count() == 0, timeout_ms=4000)
    assert "cancel" in mono.status_label.text().lower()
    mono.cleanup()
    mono.close()

    flora = BbbMinerTab(dry_run_shield=True)
    flora.show()
    qapp.processEvents()
    flora.targets_input.setText("KDR")
    flora.run_btn.click()
    assert _pump_until(
        qapp,
        lambda: flora.worker_tracker.active_count() == 1 and flora.cancel_btn.isEnabled(),
        timeout_ms=2000,
    )
    flora.cancel_btn.click()
    assert _pump_until(qapp, lambda: flora.worker_tracker.active_count() == 0, timeout_ms=4000)
    assert "cancel" in flora.status_label.text().lower()
    flora.cleanup()
    flora.close()

    tetra = MriDiffTab(dry_run_shield=True)
    tetra.show()
    qapp.processEvents()
    assert tetra.public_dataset_combo.count() >= 2
    tetra.public_dataset_combo.setCurrentIndex(1)
    tetra.cache_dir_input.setText(str(tmp_path / "tetra_pub_cache"))
    tetra.run_btn.click()
    assert _pump_until(
        qapp,
        lambda: tetra.worker_tracker.active_count() == 1 and tetra.cancel_btn.isEnabled(),
        timeout_ms=2000,
    )
    tetra.cancel_btn.click()
    assert _pump_until(qapp, lambda: tetra.worker_tracker.active_count() == 0, timeout_ms=4000)
    assert "cancel" in tetra.status_label.text().lower()
    tetra.cleanup()
    tetra.close()


def _dicom_elem(grp: int, elem: int, vr: str, val: bytes) -> bytes:
    if len(val) % 2 == 1:
        val = val + (b"\x00" if vr in ("OB", "OW", "UI", "UN") else b" ")
    vr_b = vr.encode("ascii")
    if vr in mri_diff._DICOM_LONG_VRS:
        return struct.pack("<HH", grp, elem) + vr_b + b"\x00\x00" + struct.pack("<I", len(val)) + val
    return struct.pack("<HH", grp, elem) + vr_b + struct.pack("<H", len(val)) + val


def _write_dicom_slice(path: Path, slice_xy: np.ndarray, *, ipp_z: float, inst: int) -> None:
    meta = _dicom_elem(0x0002, 0x0010, "UI", b"1.2.840.10008.1.2.1")
    cols, rows = slice_xy.shape
    pix_bytes = slice_xy.T.astype("<u2").tobytes()
    body = bytearray()
    body += _dicom_elem(0x0008, 0x0060, "CS", b"MR")
    body += _dicom_elem(0x0018, 0x0050, "DS", b"2.0")
    body += _dicom_elem(0x0018, 0x0088, "DS", b"2.0")
    body += _dicom_elem(0x0020, 0x0013, "IS", str(inst).encode("ascii"))
    body += _dicom_elem(0x0020, 0x0032, "DS", f"0\\0\\{ipp_z:.3f}".encode("ascii"))
    body += _dicom_elem(0x0020, 0x0037, "DS", b"1\\0\\0\\0\\1\\0")
    body += _dicom_elem(0x0028, 0x0002, "US", struct.pack("<H", 1))
    body += _dicom_elem(0x0028, 0x0010, "US", struct.pack("<H", rows))
    body += _dicom_elem(0x0028, 0x0011, "US", struct.pack("<H", cols))
    body += _dicom_elem(0x0028, 0x0030, "DS", b"2.0\\2.0")
    body += _dicom_elem(0x0028, 0x0100, "US", struct.pack("<H", 16))
    body += _dicom_elem(0x0028, 0x0103, "US", struct.pack("<H", 0))
    body += _dicom_elem(0x7FE0, 0x0010, "OW", pix_bytes)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(b"\x00" * 128 + b"DICM" + meta + bytes(body))


def test_tier5_p4e_tetra_zero_variance_vs_lesion_and_dicom_folder_diff(
    tmp_path: Path,
    qapp: QApplication,
) -> None:
    """P4E regression: zero-variance baseline vs lesion follow-up and pure-Python DICOM folder diff."""
    tab = MriDiffTab(dry_run_shield=True)
    tab.show()
    qapp.processEvents()

    # Zero-variance baseline vs active lesion follow-up
    zv_base = _write_nifti_gz(
        tmp_path / "zv_base.nii.gz",
        np.full((24, 24, 16), 42.0, dtype=np.float32),
    )
    lesion_fu = _write_nifti_gz(
        tmp_path / "lesion_fu.nii.gz",
        _make_phantom((24, 24, 16), lesion_radius=3.0, lesion_intensity=230.0),
    )
    zvl_png = tmp_path / "zvl_overlay.png"
    tab.baseline_input.setText(str(zv_base))
    tab.followup_input.setText(str(lesion_fu))
    tab.out_png_input.setText(str(zvl_png))
    tab.run_btn.click()
    assert _pump_until(
        qapp,
        lambda: tab.worker_tracker.active_count() == 0 and zvl_png.is_file(),
        timeout_ms=15000,
    )
    texts = _collect_non_input_texts(tab)
    assert "nan" not in texts.lower()
    assert tab._last_result is not None
    assert tab._last_result["zero_variance"] is True
    assert float(tab._last_result["baseline_roi_ml"]) == 0.0
    assert float(tab._last_result["followup_roi_ml"]) == 0.0
    assert float(tab._last_result["dice"]) == 0.0
    assert QImage(str(zvl_png)).width() >= 200

    # Pure-Python DICOM folder diff
    dcm_base_dir = tmp_path / "dcm_base"
    dcm_fu_dir = tmp_path / "dcm_fu"
    base_vol = _make_phantom((20, 20, 6), lesion_radius=2.2, lesion_intensity=210.0)
    fu_vol = _make_phantom((20, 20, 6), lesion_radius=3.0, lesion_intensity=240.0)
    for z_idx in range(6):
        _write_dicom_slice(
            dcm_base_dir / f"slice_{z_idx:03d}.dcm",
            base_vol[:, :, z_idx],
            ipp_z=float(z_idx * 2),
            inst=z_idx + 1,
        )
        _write_dicom_slice(
            dcm_fu_dir / f"slice_{z_idx:03d}.dcm",
            fu_vol[:, :, z_idx],
            ipp_z=float(z_idx * 2),
            inst=z_idx + 1,
        )

    dcm_png = tmp_path / "dcm_overlay.png"
    tab.baseline_input.setText(str(dcm_base_dir))
    tab.followup_input.setText(str(dcm_fu_dir))
    tab.out_png_input.setText(str(dcm_png))
    tab.run_btn.click()
    assert _pump_until(
        qapp,
        lambda: tab.worker_tracker.active_count() == 0 and dcm_png.is_file(),
        timeout_ms=15000,
    )
    assert tab._last_result is not None
    assert "dicom" in str(tab._last_result["baseline"]["format"]).lower()
    assert QImage(str(dcm_png)).width() >= 200

    tab.cleanup()
    tab.close()
