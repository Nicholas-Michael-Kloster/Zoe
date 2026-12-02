"""Unit, Tier-5 adversarial, and layout audit tests for M2 Sister Tabs Group A."""

from __future__ import annotations

import json
import os
import re
import threading
import time
import urllib.error
import urllib.request
from email.message import Message
from pathlib import Path
from typing import Any

import pytest
from pypdf import PdfReader

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PyQt6.QtCore import QEventLoop, Qt
from PyQt6.QtGui import QImage
from PyQt6.QtWidgets import QApplication, QFileDialog, QLabel, QMessageBox, QWidget

from neuro_suite.builds.dossier_filter import DEFAULT_DATA_DIR
from neuro_suite.builds.trials import VALID_PHASES
from neuro_suite.gui.main_window import NeuroWorkbenchWindow, audit_window_layout
from neuro_suite.gui.tabs import create_tab
from neuro_suite.gui.tabs.base import BaseSisterTab, PlaceholderSisterTab
from neuro_suite.gui.tabs.tab_biobert import BiobertTab
from neuro_suite.gui.tabs.tab_dossier import DossierTab
from neuro_suite.gui.tabs.tab_timeline import TimelineTab, _render_pdf_preview_image
from neuro_suite.gui.tabs.tab_trials import TrialsTab
from neuro_suite.gui.themes import ThemeMode
from neuro_suite.gui.workers import MATPLOTLIB_LOCK

REPO_ROOT = Path(__file__).resolve().parent.parent
DOSSIER_DIR = Path("/home/cowboy/medical_research/neuro_oncology_live")
TIMELINE_DEMO_FIXTURE = REPO_ROOT / "tests_e2e" / "fixtures" / "timeline_demo_e2e.json"


@pytest.fixture(scope="module")
def qapp() -> QApplication:
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    inst = QApplication.instance()
    if isinstance(inst, QApplication):
        return inst
    return QApplication(["pytest-gui-tabs-a"])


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


def _seed_biobert_cache(cache_dir: Path) -> Path:
    cache_dir.mkdir(parents=True, exist_ok=True)
    cds_wt = "ATGCGTTCTGCTGCCGACGAATTCGGCCATATCAAGTTGATGAACCCACAGCGTAGCACTGTTTGGTAC"
    cds_alt = "ATGCGTTCTGCTGCCGACGAATTCGGCCATATCAAGTTGATGAACCCACAGCGTAGCACTGTTTGGTAG"
    uniprot = {
        "schema_version": 1,
        "retrieved_utc": "2026-11-28T00:00:00Z",
        "sequences": {
            "O75874:protein": {
                "accession": "O75874",
                "gene": "IDH1",
                "organism": "human",
                "seq_type": "protein",
                "header": "O75874",
                "sequence": "MRSAADEFGHIKLMNPQRSTVWY",
            },
            "O88844:protein": {
                "accession": "O88844",
                "gene": "IDH1",
                "organism": "mouse",
                "seq_type": "protein",
                "header": "O88844",
                "sequence": "MRSAADEFGHIKLMNPQRSTVWY",
            },
            "P48735:protein": {
                "accession": "P48735",
                "gene": "IDH2",
                "organism": "human",
                "seq_type": "protein",
                "header": "P48735",
                "sequence": "MRSAADEFGHIKLMNPQRSTVWF",
            },
            "P16455:protein": {
                "accession": "P16455",
                "gene": "MGMT",
                "organism": "human",
                "seq_type": "protein",
                "header": "P16455",
                "sequence": "MDKDCEMKRTTLDSPLGKLELSGCEQGLHEIKLLGKGTSAADAVEVPAPAAV",
            },
            "O75874:dna": {
                "accession": "O75874",
                "gene": "IDH1",
                "organism": "human",
                "seq_type": "dna",
                "header": "NM_005896.4",
                "sequence": cds_wt,
            },
            "P48735:dna": {
                "accession": "P48735",
                "gene": "IDH2",
                "organism": "human",
                "seq_type": "dna",
                "header": "NM_002168",
                "sequence": cds_alt,
            },
        },
        "resolved_accessions": {},
    }
    clinvar = {
        "schema_version": 1,
        "retrieved_utc": "2026-11-28T00:00:00Z",
        "genes": {
            "IDH1": {
                "pathogenic": [
                    {
                        "uid": "1",
                        "gene": "IDH1",
                        "title": "NM_005896.4(IDH1):c.4G>A (p.Arg2His)",
                        "protein_change": "R2H",
                        "cdna_change": "c.4G>A",
                        "germline_classification": "Pathogenic",
                        "label": 1,
                    }
                ],
                "benign": [
                    {
                        "uid": "2",
                        "gene": "IDH1",
                        "title": "NM_005896.4(IDH1):c.8G>A (p.Ser3Asn)",
                        "protein_change": "S3N",
                        "cdna_change": "c.8G>A",
                        "germline_classification": "Benign",
                        "label": 0,
                    }
                ],
            }
        },
    }
    (cache_dir / "uniprot_sequences.json").write_text(
        json.dumps(uniprot, indent=2),
        encoding="utf-8",
    )
    (cache_dir / "clinvar_variants.json").write_text(
        json.dumps(clinvar, indent=2),
        encoding="utf-8",
    )
    return cache_dir


def test_group_a_tabs_registry_object_names_and_governance(qapp: QApplication) -> None:
    expected: dict[str, tuple[type[BaseSisterTab], int, str, tuple[int, int], list[str]]] = {
        "gemma": (
            TrialsTab,
            1,
            "Gemma",
            (0, -1),
            [
                "gemma_tumor_input",
                "gemma_marker_input",
                "gemma_state_input",
                "gemma_phase_input",
                "gemma_limit_input",
                "gemma_cache_input",
                "gemma_run_btn",
                "gemma_out_json_input",
                "gemma_export_json_btn",
                "gemma_out_md_input",
                "gemma_export_md_btn",
                "gemma_out_pdf_input",
                "gemma_export_pdf_btn",
                "gemma_results_table",
                "gemma_detail_view",
                "gemma_status_label",
            ],
        ),
        "eliza": (
            TimelineTab,
            2,
            "Eliza",
            (0, 1),
            [
                "eliza_db_input",
                "eliza_init_btn",
                "eliza_import_path_input",
                "eliza_import_btn",
                "eliza_hd_date_input",
                "eliza_hd_severity_input",
                "eliza_hd_triggers_input",
                "eliza_hd_aura_checkbox",
                "eliza_hd_notes_input",
                "eliza_add_headache_btn",
                "eliza_med_date_input",
                "eliza_med_name_input",
                "eliza_med_dose_input",
                "eliza_med_taper_input",
                "eliza_add_med_btn",
                "eliza_summary_btn",
                "eliza_out_pdf_input",
                "eliza_export_pdf_btn",
                "eliza_summary_table",
                "eliza_summary_view",
                "eliza_pdf_preview_label",
                "eliza_status_label",
            ],
        ),
        "sage": (
            BiobertTab,
            3,
            "Sage",
            (-1, 1),
            [
                "sage_genes_input",
                "sage_cache_input",
                "sage_mode_combo",
                "sage_run_btn",
                "sage_out_json_input",
                "sage_export_json_btn",
                "sage_out_md_input",
                "sage_export_md_btn",
                "sage_results_table",
                "sage_gate_summary",
                "sage_status_label",
            ],
        ),
        "tosi": (
            DossierTab,
            4,
            "Tosi",
            (1, -1),
            [
                "tosi_subtype_input",
                "tosi_region_input",
                "tosi_state_input",
                "tosi_data_dir_input",
                "tosi_no_live_fallback",
                "tosi_run_btn",
                "tosi_out_md_input",
                "tosi_export_md_btn",
                "tosi_out_json_input",
                "tosi_export_json_btn",
                "tosi_results_table",
                "tosi_summary_view",
                "tosi_status_label",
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


def test_gemma_trials_tab_cached_search_detail_exports_and_cancel(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    qapp: QApplication,
) -> None:
    def _no_modal(*_args: Any, **_kwargs: Any) -> Any:
        raise AssertionError("Modal dialog must never be called")

    monkeypatch.setattr(QFileDialog, "getSaveFileName", _no_modal)
    monkeypatch.setattr(QMessageBox, "exec", _no_modal)

    tab = TrialsTab(dry_run_shield=True)
    tab.show()
    qapp.processEvents()

    phase_items = [tab.phase_combo.itemText(i) for i in range(tab.phase_combo.count())]
    for phase in VALID_PHASES:
        assert phase in phase_items

    # Empty tumor surfaces inline ValidationError
    tab.tumor_input.setText("   ")
    tab.run_btn.click()
    assert _pump_until(qapp, lambda: tab.worker_tracker.active_count() == 0)
    assert "ValidationError" in tab.status_label.text()

    # Cached search
    cache_path = DOSSIER_DIR / "clinical_trials_live.json"
    tab.tumor_input.setText("glioma")
    tab.state_input.setText("CA")
    idx_p2 = tab.phase_combo.findData("PHASE2")
    assert idx_p2 >= 0
    tab.phase_combo.setCurrentIndex(idx_p2)
    tab.cache_input.setText(str(cache_path))
    tab.run_btn.click()
    assert _pump_until(qapp, lambda: tab.results_table.rowCount() >= 1 and tab.worker_tracker.active_count() == 0)

    tab.results_table.selectRow(0)
    tab._on_cell_clicked(0, 0)
    qapp.processEvents()
    detail_txt = tab.detail_view.toPlainText()
    assert re.search(r"NCT\d{8}", detail_txt)
    assert "advisory_only=True" in detail_txt

    # Empty export paths in dry-run/offscreen must surface inline ValidationError
    tab.out_json_input.setText("")
    tab.export_json_btn.click()
    assert "ValidationError" in tab.status_label.text()

    out_json = tmp_path / "gemma.json"
    out_md = tmp_path / "gemma.md"
    out_pdf = tmp_path / "gemma.pdf"
    tab.out_json_input.setText(str(out_json))
    tab.out_md_input.setText(str(out_md))
    tab.out_pdf_input.setText(str(out_pdf))

    tab.export_json_btn.click()
    assert out_json.is_file()
    payload = json.loads(out_json.read_text(encoding="utf-8"))
    assert payload["advisory_only"] is True
    assert payload["clinical_action_authorized"] is False
    assert payload["sentience_claimed"] is False

    tab.export_md_btn.click()
    assert out_md.is_file()
    assert "\u2014" not in out_md.read_text(encoding="utf-8")

    tab.export_pdf_btn.click()
    assert _pump_until(qapp, lambda: tab.worker_tracker.active_count() == 0 and out_pdf.is_file())
    assert len(PdfReader(str(out_pdf)).pages) == 1

    # Cancellation during offline proxy retry backoff
    monkeypatch.setenv("HTTP_PROXY", "http://127.0.0.1:1")
    monkeypatch.setenv("HTTPS_PROXY", "http://127.0.0.1:1")
    tab.cache_input.setText("")
    tab.tumor_input.setText("glioblastoma")
    tab.run_btn.click()
    assert _pump_until(qapp, lambda: tab.worker_tracker.active_count() >= 1, timeout_ms=2000)
    tab.cancel_btn.click()
    assert _pump_until(qapp, lambda: tab.worker_tracker.active_count() == 0, timeout_ms=4000)
    assert "cancel" in tab.status_label.text().lower()

    tab.cleanup()
    tab.close()


def test_eliza_timeline_tab_crud_validation_pdf_preview_and_fallback(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    qapp: QApplication,
) -> None:
    tab = TimelineTab(dry_run_shield=True)
    tab.show()
    qapp.processEvents()

    assert tab.med_taper_input.specialValueText() == "None"
    assert tab.med_taper_input.value() == 0

    db_path = tmp_path / "eliza_unit.db"
    tab.db_input.setText(str(db_path))
    tab.init_btn.click()
    assert _pump_until(qapp, lambda: tab.worker_tracker.active_count() == 0 and db_path.is_file())

    # PII and U+2014 em dash must be passed raw and rejected by backend
    tab.hd_date_input.setText("2026-11-24")
    tab.hd_notes_input.setText("test.patient@example.invalid")
    tab.add_headache_btn.click()
    assert _pump_until(qapp, lambda: tab.worker_tracker.active_count() == 0)
    assert re.search(r"pii|email|error|invalid", tab.status_label.text(), re.IGNORECASE)

    tab.hd_notes_input.setText("severe \u2014 aura")
    tab.add_headache_btn.click()
    assert _pump_until(qapp, lambda: tab.worker_tracker.active_count() == 0)
    assert re.search(r"u\+2014|em dash|error|invalid", tab.status_label.text(), re.IGNORECASE)

    # Valid headache + med (taper=0 -> None, and taper=2)
    tab.hd_notes_input.setText("clean research note")
    tab.hd_triggers_input.setText("bright_light")
    tab.hd_severity_input.setValue(7)
    tab.hd_aura_checkbox.setChecked(True)
    tab.add_headache_btn.click()
    assert _pump_until(qapp, lambda: tab.worker_tracker.active_count() == 0)
    assert "Logged headache" in tab.status_label.text()

    tab.med_date_input.setText("2026-11-24")
    tab.med_name_input.setText("rimegepant")
    tab.med_dose_input.setText("75 mg")
    tab.med_taper_input.setValue(0)
    tab.add_med_btn.click()
    assert _pump_until(qapp, lambda: tab.worker_tracker.active_count() == 0)
    assert "rimegepant" in tab.summary_view.toPlainText().lower()

    # Import fixture JSON + PDF export + portrait pdftoppm QPixmap
    tab.import_path_input.setText(str(TIMELINE_DEMO_FIXTURE))
    tab.import_btn.click()
    assert _pump_until(qapp, lambda: tab.worker_tracker.active_count() == 0)
    assert "dexamethasone" in tab.summary_view.toPlainText().lower()

    out_pdf = tmp_path / "eliza_visit.pdf"
    tab.out_pdf_input.setText("")
    tab.export_pdf_btn.click()
    assert "ValidationError" in tab.status_label.text()

    tab.out_pdf_input.setText(str(out_pdf))
    tab.export_pdf_btn.click()
    assert _pump_until(qapp, lambda: tab.worker_tracker.active_count() == 0 and out_pdf.is_file())
    assert len(PdfReader(str(out_pdf)).pages) == 1
    pm = tab.pdf_preview_label.pixmap()
    assert pm is not None and not pm.isNull()
    assert pm.width() >= 150
    assert pm.height() > pm.width()

    # Corrupt DB path surfaces error cleanly
    corrupt_db = tmp_path / "corrupt.db"
    corrupt_db.write_bytes(b"NOT_SQLITE")
    tab.db_input.setText(str(corrupt_db))
    tab.summary_btn.click()
    assert _pump_until(qapp, lambda: tab.worker_tracker.active_count() == 0)
    assert re.search(r"error|sqlite|corrupt", tab.status_label.text(), re.IGNORECASE)

    # Test pypdf fallback when pdftoppm is absent/fails
    monkeypatch.setattr(
        "neuro_suite.gui.tabs.tab_timeline.Path.is_file",
        lambda self: False if str(self) == "/usr/bin/pdftoppm" else os.path.isfile(self),
    )
    fallback_img: QImage = _render_pdf_preview_image(out_pdf)
    assert not fallback_img.isNull()
    assert fallback_img.width() >= 150
    assert fallback_img.height() > fallback_img.width()

    tab.cleanup()
    tab.close()


def test_sage_biobert_tab_modes_validation_and_cached_benchmark(
    tmp_path: Path,
    qapp: QApplication,
) -> None:
    tab = BiobertTab(dry_run_shield=True)
    tab.show()
    qapp.processEvents()

    modes = [str(tab.mode_combo.itemData(i)) for i in range(tab.mode_combo.count())]
    assert modes == ["jaccard", "semantic"]
    assert "ensemble" not in " ".join(modes).lower()

    # Invalid gene triggers ValidationError
    tab.genes_input.setText("BAD GENE!")
    tab.run_btn.click()
    assert _pump_until(qapp, lambda: tab.worker_tracker.active_count() == 0)
    assert re.search(r"validation|invalid|error", tab.status_label.text(), re.IGNORECASE)

    cache_dir = _seed_biobert_cache(tmp_path / "sage_cache")
    tab.genes_input.setText("IDH1")
    tab.cache_input.setText(str(cache_dir))
    tab.run_btn.click()
    assert _pump_until(qapp, lambda: tab.results_table.rowCount() >= 1 and tab.worker_tracker.active_count() == 0)

    tiers: set[str] = set()
    for r in range(tab.results_table.rowCount()):
        cell_item = tab.results_table.item(r, 6)
        if cell_item is not None:
            tiers.add(cell_item.text())
    assert tiers.intersection({"HIGH", "MEDIUM", "LOW"})
    summary_txt = tab.gate_summary.text()
    assert "ROC-AUC=" in summary_txt and "PR-AUC=" in summary_txt

    tab.apply_theme(ThemeMode.FL41_ROSE_AMBER)
    tab.apply_theme(ThemeMode.DARK_OBSERVATORY)

    out_json = tmp_path / "sage.json"
    out_md = tmp_path / "sage.md"
    tab.out_json_input.setText(str(out_json))
    tab.out_md_input.setText(str(out_md))
    tab.export_bar.json_button.click()
    tab.export_bar.markdown_button.click()
    assert out_json.is_file() and out_md.is_file()
    assert "\u2014" not in out_md.read_text(encoding="utf-8")

    tab.cleanup()
    tab.close()


def test_tosi_dossier_tab_offline_filter_row_detail_and_exports(
    tmp_path: Path,
    qapp: QApplication,
) -> None:
    tab = DossierTab(dry_run_shield=True)
    tab.show()
    qapp.processEvents()

    assert tab.data_dir_input.text() == str(DEFAULT_DATA_DIR)

    # Invalid state XX surfaces ValidationError
    tab.state_input.setText("XX")
    tab.no_live_fallback_cb.setChecked(True)
    tab.run_btn.click()
    assert _pump_until(qapp, lambda: tab.worker_tracker.active_count() == 0)
    assert re.search(r"unknown|invalid|error", tab.status_label.text(), re.IGNORECASE)

    idx_idh = tab.subtype_combo.findData("idh_glioma")
    assert idx_idh >= 0
    tab.subtype_combo.setCurrentIndex(idx_idh)
    idx_mw = tab.region_combo.findData("Midwest")
    assert idx_mw >= 0
    tab.region_combo.setCurrentIndex(idx_mw)
    tab.state_input.setText("MO")
    tab.no_live_fallback_cb.setChecked(True)
    tab.run_btn.click()
    assert _pump_until(qapp, lambda: tab.results_table.rowCount() >= 1 and tab.worker_tracker.active_count() == 0)

    tab.results_table.selectRow(0)
    tab._on_cell_clicked(0, 0)
    qapp.processEvents()
    assert "Selected" in tab.summary_view.toPlainText()
    tab.reset_summary_btn.click()
    assert "Active Filters:" in tab.summary_view.toPlainText()

    out_md = tmp_path / "tosi.md"
    out_json = tmp_path / "tosi.json"
    tab.out_md_input.setText(str(out_md))
    tab.out_json_input.setText(str(out_json))
    tab.export_bar.markdown_button.click()
    tab.export_bar.json_button.click()
    assert out_md.is_file() and out_json.is_file()
    md_text = out_md.read_text(encoding="utf-8")
    assert "not medical advice" in md_text.lower()
    assert "\u2014" not in md_text

    tab.cleanup()
    tab.close()


@pytest.mark.parametrize("size", [(1440, 900), (1280, 800), (1100, 720)])
@pytest.mark.parametrize("theme", [ThemeMode.DARK_OBSERVATORY, ThemeMode.FL41_ROSE_AMBER])
def test_group_a_tabs_layout_audit_across_resolutions_and_themes(
    size: tuple[int, int],
    theme: ThemeMode,
    qapp: QApplication,
) -> None:
    win = NeuroWorkbenchWindow(theme=theme, initial_tab="gemma", dry_run_shield=True)
    win.resize(size[0], size[1])
    win.show()
    qapp.processEvents()

    for slug in ("gemma", "eliza", "sage", "tosi"):
        win.switch_tab(slug)
        qapp.processEvents()
        audit = audit_window_layout(win)
        assert audit["ok"] is True, f"Layout audit failed for {slug} @ {size} / {theme}: {audit}"

    win.close()
    qapp.processEvents()


def test_tier5_p2c_prelock_cancel_gemma_and_eliza_do_not_write_pdf(
    tmp_path: Path,
    qapp: QApplication,
) -> None:
    """ISSUE-03 / P2C: Cancelling while MATPLOTLIB_LOCK is held skips PDF generation."""
    # Gemma TrialsTab pre-lock cancel
    gemma = TrialsTab(dry_run_shield=True)
    gemma.show()
    qapp.processEvents()

    cache_path = DOSSIER_DIR / "clinical_trials_live.json"
    gemma.tumor_input.setText("glioma")
    gemma.cache_input.setText(str(cache_path))
    gemma.run_btn.click()
    assert _pump_until(qapp, lambda: gemma.worker_tracker.active_count() == 0 and gemma._last_result is not None)

    cancelled_gemma_pdf = tmp_path / "cancelled_gemma.pdf"
    gemma.out_pdf_input.setText(str(cancelled_gemma_pdf))
    assert MATPLOTLIB_LOCK.acquire(timeout=2.0)
    try:
        gemma.export_pdf_btn.click()
        assert _pump_until(
            qapp,
            lambda: gemma.worker_tracker.active_count() == 1,
            timeout_ms=3000,
        )
        # Allow worker thread to enter `with MATPLOTLIB_LOCK:` before cancelling
        deadline = time.monotonic() + 0.08
        while time.monotonic() < deadline:
            qapp.processEvents()
            time.sleep(0.01)
        gemma.cancel_btn.click()
    finally:
        MATPLOTLIB_LOCK.release()

    assert _pump_until(qapp, lambda: gemma.worker_tracker.active_count() == 0, timeout_ms=4000)
    assert not cancelled_gemma_pdf.exists()
    assert "cancel" in gemma.status_label.text().lower()
    gemma.cleanup()
    gemma.close()

    # Eliza TimelineTab pre-lock cancel
    eliza = TimelineTab(dry_run_shield=True)
    eliza.show()
    qapp.processEvents()

    db_path = tmp_path / "p2c_eliza.db"
    eliza.db_input.setText(str(db_path))
    eliza.init_btn.click()
    assert _pump_until(qapp, lambda: eliza.worker_tracker.active_count() == 0 and db_path.is_file())

    cancelled_eliza_pdf = tmp_path / "cancelled_eliza.pdf"
    eliza.out_pdf_input.setText(str(cancelled_eliza_pdf))
    assert MATPLOTLIB_LOCK.acquire(timeout=2.0)
    try:
        eliza.export_pdf_btn.click()
        assert _pump_until(
            qapp,
            lambda: eliza.worker_tracker.active_count() == 1,
            timeout_ms=3000,
        )
        deadline = time.monotonic() + 0.08
        while time.monotonic() < deadline:
            qapp.processEvents()
            time.sleep(0.01)
        eliza.worker_tracker.cancel_all()
    finally:
        MATPLOTLIB_LOCK.release()

    assert _pump_until(qapp, lambda: eliza.worker_tracker.active_count() == 0, timeout_ms=4000)
    assert not cancelled_eliza_pdf.exists()
    assert "cancel" in eliza.status_label.text().lower()
    eliza.cleanup()
    eliza.close()


def test_tier5_p2b_zero_trial_pdf_and_empty_db_mathtext_pdf(
    tmp_path: Path,
    qapp: QApplication,
) -> None:
    """P2B regression: 0-trial Gemma PDF and empty-DB/mathtext Eliza PDF succeed as 1-page PDFs."""
    gemma = TrialsTab(dry_run_shield=True)
    gemma.show()
    qapp.processEvents()

    gemma.tumor_input.setText("zzzznonexistentcondition999")
    gemma.cache_input.setText(str(DOSSIER_DIR / "clinical_trials_live.json"))
    gemma.run_btn.click()
    assert _pump_until(qapp, lambda: gemma.worker_tracker.active_count() == 0 and gemma._last_result is not None)
    assert gemma.results_table.rowCount() == 0

    zero_pdf = tmp_path / "nested_gemma" / "zero_trials.pdf"
    gemma.out_pdf_input.setText(str(zero_pdf))
    gemma.export_pdf_btn.click()
    assert _pump_until(qapp, lambda: gemma.worker_tracker.active_count() == 0 and zero_pdf.is_file())
    assert len(PdfReader(str(zero_pdf)).pages) == 1
    gemma.cleanup()
    gemma.close()

    eliza = TimelineTab(dry_run_shield=True)
    eliza.show()
    qapp.processEvents()

    empty_db = tmp_path / "empty_eliza.db"
    eliza.db_input.setText(str(empty_db))
    eliza.init_btn.click()
    assert _pump_until(qapp, lambda: eliza.worker_tracker.active_count() == 0 and empty_db.is_file())

    empty_pdf = tmp_path / "nested_eliza" / "empty_visit.pdf"
    eliza.out_pdf_input.setText(str(empty_pdf))
    eliza.export_pdf_btn.click()
    assert _pump_until(qapp, lambda: eliza.worker_tracker.active_count() == 0 and empty_pdf.is_file())
    assert len(PdfReader(str(empty_pdf)).pages) == 1

    # Add headache event containing matplotlib mathtext special characters like $bad{tex$
    eliza.hd_date_input.setText("2026-11-25")
    eliza.hd_triggers_input.setText("glare")
    eliza.hd_notes_input.setText("$bad{tex$ photophobia check")
    eliza.add_headache_btn.click()
    assert _pump_until(qapp, lambda: eliza.worker_tracker.active_count() == 0)
    assert "Logged headache" in eliza.status_label.text()

    mathtext_pdf = tmp_path / "nested_eliza" / "mathtext_visit.pdf"
    eliza.out_pdf_input.setText(str(mathtext_pdf))
    eliza.export_pdf_btn.click()
    assert _pump_until(qapp, lambda: eliza.worker_tracker.active_count() == 0 and mathtext_pdf.is_file())
    assert len(PdfReader(str(mathtext_pdf)).pages) == 1
    eliza.cleanup()
    eliza.close()


def test_tier5_p5c_midflight_cancel_sage_and_tosi(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    qapp: QApplication,
) -> None:
    """P5C regression: local cancel_btn cancels mid-flight HTTP backoff in BiobertTab and DossierTab."""
    def _retry_429_urlopen(req: Any, timeout: float | None = None) -> Any:
        _ = timeout
        hdrs = Message()
        hdrs["Retry-After"] = "3"
        raise urllib.error.HTTPError(req.full_url, 429, "Too Many Requests", hdrs, None)

    monkeypatch.setattr(urllib.request, "urlopen", _retry_429_urlopen)

    # BiobertTab mid-flight cancel
    sage = BiobertTab(dry_run_shield=True)
    sage.show()
    qapp.processEvents()
    sage.genes_input.setText("IDH1")
    sage.cache_input.setText("")
    sage.run_btn.click()
    assert _pump_until(
        qapp,
        lambda: sage.worker_tracker.active_count() == 1 and sage.cancel_btn.isEnabled(),
        timeout_ms=2000,
    )
    sage.cancel_btn.click()
    assert _pump_until(qapp, lambda: sage.worker_tracker.active_count() == 0, timeout_ms=4000)
    assert "cancel" in sage.status_label.text().lower()
    sage.cleanup()
    sage.close()

    # DossierTab mid-flight cancel on live NCT fallback
    dossier_dir = tmp_path / "tosi_trunc_dossier"
    dossier_dir.mkdir(parents=True, exist_ok=True)
    (dossier_dir / "clinical_trials_live.json").write_text(
        json.dumps(
            {
                "tracks": {
                    "meningioma": [
                        {
                            "nct_id": "NCT99990001",
                            "title": "Synthetic Meningioma Trial",
                            "conditions": ["meningioma"],
                            "status": "RECRUITING",
                            "phases": ["PHASE2"],
                            "us_states_sample": [
                                "Alabama",
                                "Alaska",
                                "Arizona",
                                "Arkansas",
                                "California",
                                "Colorado",
                                "Connecticut",
                                "Delaware",
                                "Florida",
                                "Georgia",
                            ],
                        }
                    ]
                }
            }
        ),
        encoding="utf-8",
    )
    (dossier_dir / "bbb_repurposing_hits.json").write_text(json.dumps({"hits": []}), encoding="utf-8")
    (dossier_dir / "biobert_bench.json").write_text(
        json.dumps({"benchmark1_uniprot": {"proteins": [], "pairs": []}}),
        encoding="utf-8",
    )
    (dossier_dir / "pubmed_evidence.json").write_text(json.dumps({"articles": []}), encoding="utf-8")

    tosi = DossierTab(dry_run_shield=True)
    tosi.show()
    qapp.processEvents()
    tosi.data_dir_input.setText(str(dossier_dir))
    tosi.state_input.setText("MO")
    tosi.no_live_fallback_cb.setChecked(False)
    tosi.run_btn.click()
    assert _pump_until(
        qapp,
        lambda: tosi.worker_tracker.active_count() == 1 and tosi.cancel_btn.isEnabled(),
        timeout_ms=2000,
    )
    tosi.cancel_btn.click()
    assert _pump_until(qapp, lambda: tosi.worker_tracker.active_count() == 0, timeout_ms=4000)
    assert "cancel" in tosi.status_label.text().lower()
    tosi.cleanup()
    tosi.close()


def test_tier5_p5d_sage_rna_sibling_cache_and_empty_clinvar_na(
    tmp_path: Path,
    qapp: QApplication,
) -> None:
    """P5D regression: BiobertTab derives rna from :dna cache and renders N/A for empty ClinVar."""
    cache_dir = _seed_biobert_cache(tmp_path / "sage_rna_cache")
    # Overwrite ClinVar with empty genes mapping
    (cache_dir / "clinvar_variants.json").write_text(
        json.dumps({"schema_version": 1, "retrieved_utc": "2026-11-28T00:00:00Z", "genes": {}}),
        encoding="utf-8",
    )

    sage = BiobertTab(dry_run_shield=True)
    sage.show()
    qapp.processEvents()

    idx_rna = sage.seq_type_combo.findData("rna")
    assert idx_rna >= 0
    sage.seq_type_combo.setCurrentIndex(idx_rna)
    sage.genes_input.setText("IDH1,IDH2")
    sage.cache_input.setText(str(cache_dir))
    sage.run_btn.click()

    assert _pump_until(
        qapp,
        lambda: sage.worker_tracker.active_count() == 0 and sage._last_result is not None,
    )
    summary_txt = sage.gate_summary.text()
    assert "Benchmark 2 (ClinVar): ROC-AUC=N/A | PR-AUC=N/A | Variants=0" in summary_txt
    assert sage._last_result is not None
    assert sage._last_result.get("seq_type") == "rna"
    assert "U" in json.dumps(sage._last_result)

    sage.cleanup()
    sage.close()
