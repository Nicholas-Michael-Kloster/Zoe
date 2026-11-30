"""Unit, zero-cloud, validation, and 1-page PDF tests for Build 2 (timeline)."""

from __future__ import annotations

import ast
import json
import re
import shutil
import socket
import sqlite3
import subprocess
from pathlib import Path
from typing import Any

import pytest
from pypdf import PdfReader

from neuro_suite import cli
from neuro_suite.builds import timeline
from neuro_suite.core.formatting import EM_DASH
from neuro_suite.core.validation import ValidationError

WORKSPACE_ROOT = Path(__file__).resolve().parents[1]
DEMO_FIXTURE = WORKSPACE_ROOT / "fixtures" / "timeline_demo.json"
TIMELINE_MODULE_PATH = WORKSPACE_ROOT / "neuro_suite" / "builds" / "timeline.py"


def test_timeline_module_exports_and_cli_missing_action(
    capsys: pytest.CaptureFixture[str],
) -> None:
    assert timeline.BUILD_ID == "2"
    assert timeline.SISTER == "Eliza"
    assert timeline.COORDS == (0, 1)
    assert timeline.SUBCOMMAND == "timeline"

    # Missing sub-action -> exit 2 without traceback
    assert cli.main(["timeline"]) == 2
    captured = capsys.readouterr()
    assert "Traceback" not in captured.err
    assert EM_DASH not in captured.err

    # Invalid sub-action -> exit 2
    assert cli.main(["timeline", "not-a-real-action"]) == 2
    captured = capsys.readouterr()
    assert "Traceback" not in captured.err


def test_timeline_zero_cloud_ast_and_runtime_socket_block(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    source_text = TIMELINE_MODULE_PATH.read_text(encoding="utf-8")
    tree = ast.parse(source_text, filename=str(TIMELINE_MODULE_PATH))
    forbidden = {
        "urllib",
        "requests",
        "httpx",
        "aiohttp",
        "http",
        "socket",
        "neuro_suite.core.http",
    }
    imported: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                imported.add(alias.name.split(".")[0])
                imported.add(alias.name)
        elif isinstance(node, ast.ImportFrom) and node.module:
            imported.add(node.module.split(".")[0])
            imported.add(node.module)
    assert not (imported & forbidden), f"Prohibited network imports in timeline.py: {imported & forbidden}"
    assert "pyplot" not in imported and "matplotlib.pyplot" not in imported

    # Block sockets at runtime across full lifecycle
    def _deny_socket(*args: Any, **kwargs: Any) -> Any:
        raise AssertionError("Zero-cloud violation: socket.socket called during timeline execution")

    monkeypatch.setattr(socket, "socket", _deny_socket)

    db_path = tmp_path / "zero_cloud.db"
    pdf_path = tmp_path / "zero_cloud.pdf"
    assert cli.main(["timeline", "init", "--db", str(db_path)]) == 0
    assert cli.main(["timeline", "import-json", "--db", str(db_path), "--input", str(DEMO_FIXTURE)]) == 0
    assert cli.main(["timeline", "summary", "--db", str(db_path)]) == 0
    assert cli.main(["timeline", "export-pdf", "--db", str(db_path), "--out-pdf", str(pdf_path)]) == 0
    assert pdf_path.is_file()


def test_timeline_validation_errors_and_pii_rejection(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    db_path = tmp_path / "val.db"

    # Uninitialized DB fails cleanly with exit 2
    assert cli.main(["timeline", "summary", "--db", str(db_path)]) == 2
    assert "Traceback" not in capsys.readouterr().err
    assert cli.main(["timeline", "export-pdf", "--db", str(db_path), "--out-pdf", str(tmp_path / "x.pdf")]) == 2
    assert cli.main([
        "timeline", "log-headache", "--db", str(db_path),
        "--timestamp", "2026-11-01T08:00:00Z", "--severity", "5",
    ]) == 2

    assert cli.main(["timeline", "init", "--db", str(db_path)]) == 0

    # Bad severity
    for bad_sev in ("-0.1", "10.1", "high", "nan"):
        assert cli.main([
            "timeline", "log-headache", "--db", str(db_path),
            "--timestamp", "2026-11-01T08:00:00Z", "--severity", bad_sev,
        ]) == 2

    # Bad timestamps
    for bad_ts in ("11/27/2026", "2026-02-30", "not-a-date"):
        assert cli.main([
            "timeline", "log-headache", "--db", str(db_path),
            "--timestamp", bad_ts, "--severity", "4",
        ]) == 2

    # Bad medication fields
    assert cli.main([
        "timeline", "log-med", "--db", str(db_path),
        "--timestamp", "2026-11-01T08:00:00Z", "--drug", " ", "--dose", "4 mg",
    ]) == 2
    assert cli.main([
        "timeline", "log-med", "--db", str(db_path),
        "--timestamp", "2026-11-01T08:00:00Z", "--drug", "dexamethasone",
        "--dose", "4 mg", "--taper-day", "0",
    ]) == 2
    assert cli.main(["timeline", "summary", "--db", str(db_path), "--days", "0"]) == 2

    # PII rejection across fields
    assert cli.main([
        "timeline", "log-headache", "--db", str(db_path),
        "--timestamp", "2026-11-01T08:00:00Z", "--severity", "5",
        "--notes", "Contact user@example.com",
    ]) == 2
    fake_ssn = "-".join(["123", "45", "6789"])
    assert cli.main([
        "timeline", "log-headache", "--db", str(db_path),
        "--timestamp", "2026-11-01T08:00:00Z", "--severity", "5",
        "--notes", f"ID {fake_ssn}",
    ]) == 2
    assert cli.main([
        "timeline", "log-med", "--db", str(db_path),
        "--timestamp", "2026-11-01T08:00:00Z", "--drug", "dexamethasone",
        "--dose", "4 mg", "--notes", "DOB: 1980-01-01",
    ]) == 2
    assert cli.main([
        "timeline", "export-pdf", "--db", str(db_path),
        "--out-pdf", str(tmp_path / "bad.pdf"), "--label", "555-123-4567",
    ]) == 2

    # Verify bool severity rejected at library layer
    with pytest.raises(ValidationError):
        timeline.log_headache(db_path, timestamp="2026-11-01", severity=True)


def test_timeline_atomic_import_json_rollback_and_crud(tmp_path: Path) -> None:
    db_path = tmp_path / "atomic.db"
    timeline.init_db(db_path)

    bad_json = tmp_path / "bad_import.json"
    bad_json.write_text(
        json.dumps(
            {
                "case_id": "TEST_CASE",
                "headache_events": [
                    {"timestamp": "2026-11-01T09:00:00Z", "severity": 4.0, "aura": False},
                    {"timestamp": "2026-11-02T09:00:00Z", "severity": 99.0, "aura": False},
                ],
                "medication_events": [
                    {"timestamp": "2026-11-01T08:00:00Z", "drug": "dexamethasone", "dose": "4 mg"}
                ],
            }
        ),
        encoding="utf-8",
    )

    with pytest.raises(ValidationError):
        timeline.import_json_file(db_path, bad_json)

    # Confirm zero partial inserts occurred
    summary = timeline.summarize_timeline(db_path)
    assert summary["headache_metrics"]["total_entries"] == 0
    assert summary["medication_metrics"]["total_entries"] == 0

    # Empty initialized DB produces valid 1-page PDF gracefully
    empty_pdf = tmp_path / "empty.pdf"
    res = timeline.export_pdf(db_path, empty_pdf, label="EMPTY_CASE_01")
    assert res["pages"] == 1
    assert len(PdfReader(str(empty_pdf)).pages) == 1

    # Direct log-headache & log-med CLI
    assert cli.main([
        "timeline", "log-headache", "--db", str(db_path),
        "--timestamp", "2026-11-10T10:00:00Z", "--severity", "7.5", "--aura",
        "--triggers", "bright_light,dehydration", "--notes", "Single test attack",
    ]) == 0
    assert cli.main([
        "timeline", "log-med", "--db", str(db_path),
        "--timestamp", "2026-11-10T10:15:00Z", "--drug", "rimegepant",
        "--dose", "75 mg ODT", "--notes", "Acute rescue",
    ]) == 0

    s2 = timeline.summarize_timeline(db_path)
    assert s2["headache_metrics"]["total_entries"] == 1
    assert s2["headache_metrics"]["attack_days"] == 1
    assert s2["headache_metrics"]["severe_days"] == 1
    assert s2["headache_metrics"]["aura_count"] == 1
    assert s2["medication_metrics"]["acute_med_days"] == 1


def test_timeline_demo_fixture_metrics_windowing_and_1page_pdf(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    fixture_text = DEMO_FIXTURE.read_text(encoding="utf-8")
    assert "\u2014" not in fixture_text
    fixture_data = json.loads(fixture_text)
    assert fixture_data["case_id"] == "DEMO_CASE_01"
    assert fixture_data["advisory_only"] is True
    assert fixture_data["clinical_action_authorized"] is False
    assert fixture_data["sentience_claimed"] is False

    db_path = tmp_path / "demo.db"
    summary_json_path = tmp_path / "summary.json"
    pdf_path = tmp_path / "clinician_brief.pdf"

    assert cli.main(["timeline", "init", "--db", str(db_path)]) == 0
    # Idempotent init
    assert cli.main(["timeline", "init", "--db", str(db_path)]) == 0
    assert cli.main(["timeline", "import-json", "--db", str(db_path), "--input", str(DEMO_FIXTURE)]) == 0
    capsys.readouterr()

    assert cli.main([
        "timeline", "summary", "--db", str(db_path), "--out-json", str(summary_json_path)
    ]) == 0
    out_raw = capsys.readouterr().out
    assert "\u2014" not in out_raw
    summary = json.loads(summary_json_path.read_text(encoding="utf-8"))

    assert summary["source"] == "neuro_suite.builds.timeline"
    assert summary["advisory_only"] is True
    assert summary["clinical_action_authorized"] is False
    assert summary["sentience_claimed"] is False
    assert summary["date_window"] == {
        "start": "2026-11-01",
        "end": "2026-11-28",
        "requested_days": None,
        "span_days": 28,
    }

    hm = summary["headache_metrics"]
    mm = summary["medication_metrics"]
    assert hm["total_entries"] == len(fixture_data["headache_events"]) == 16
    assert hm["attack_days"] == 15
    assert hm["severe_days"] == 4
    assert hm["peak_severity"] == 8.5
    assert hm["mean_severity"] == 5.12
    assert hm["aura_count"] == 5
    assert hm["aura_days"] == 5
    assert mm["total_entries"] == len(fixture_data["medication_events"]) == 55
    assert mm["total_med_days"] == 28
    assert mm["acute_med_days"] == 6
    assert len(mm["steroid_taper_schedule"]) == 21
    assert {d["drug"] for d in mm["by_drug"]} == {
        "dexamethasone",
        "levetiracetam",
        "rimegepant",
        "sumatriptan",
    }
    assert summary["headache_count"] == 16
    assert summary["peak_severity"] == 8.5
    assert summary["mean_severity"] == 5.12
    assert summary["aura_count"] == 5
    assert summary["med_event_count"] == 55
    assert isinstance(summary["active_medications"], list)
    assert {d["drug"] for d in summary["active_medications"]} == {
        "dexamethasone",
        "levetiracetam",
        "rimegepant",
        "sumatriptan",
    }

    # Event-anchored 7-day window (2026-11-22 .. 2026-11-28)
    s7 = timeline.summarize_timeline(db_path, days=7)
    assert s7["date_window"]["start"] == "2026-11-22"
    assert s7["date_window"]["end"] == "2026-11-28"
    assert s7["date_window"]["span_days"] == 7
    assert s7["headache_metrics"]["attack_days"] == 4
    assert s7["headache_metrics"]["peak_severity"] == 8.5
    assert s7["medication_metrics"]["acute_med_days"] == 2

    # Export 1-page Letter PDF and verify geometry, text, and rendering
    assert cli.main([
        "timeline", "export-pdf", "--db", str(db_path),
        "--out-pdf", str(pdf_path), "--label", "DEMO_CASE_01",
    ]) == 0
    assert pdf_path.is_file()

    reader = PdfReader(str(pdf_path))
    assert len(reader.pages) == 1
    mbox = reader.pages[0].mediabox
    assert float(mbox.width) == pytest.approx(612.0, abs=1.0)
    assert float(mbox.height) == pytest.approx(792.0, abs=1.0)

    pypdf_text = reader.pages[0].extract_text() or ""
    assert "\u2014" not in pypdf_text

    if shutil.which("pdftotext"):
        proc_txt = subprocess.run(
            ["pdftotext", str(pdf_path), "-"],
            capture_output=True,
            text=True,
            check=True,
        )
        extracted = proc_txt.stdout
    else:
        extracted = re.sub(r"\s+", " ", pypdf_text)

    assert "\u2014" not in extracted
    for expected in (
        "DEMO_CASE_01",
        "2026-11-01 to 2026-11-28",
        "advisory_only=True",
        "clinical_action_authorized=False",
        "sentience_claimed=False",
        "dexamethasone",
        "levetiracetam",
        "rimegepant",
        "sumatriptan",
        "8.5 / 5.1",
        "15",
    ):
        assert expected in extracted

    if shutil.which("pdftoppm"):
        png_prefix = tmp_path / "page"
        subprocess.run(
            ["pdftoppm", "-png", "-r", "150", str(pdf_path), str(png_prefix)],
            check=True,
        )
        pngs = sorted(tmp_path.glob("page-*.png"))
        assert len(pngs) == 1
        data = pngs[0].read_bytes()
        assert data[:8] == b"\x89PNG\r\n\x1a\n"
        assert len(data) > 10_000


def test_timeline_corrupt_sqlite_returns_exit_1(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    bad_db = tmp_path / "corrupt.db"
    bad_db.write_bytes(b"not a valid sqlite database header")
    rc = cli.main(["timeline", "summary", "--db", str(bad_db)])
    assert rc == 1
    err = capsys.readouterr().err
    assert "Traceback" not in err
    assert "Error:" in err


def test_timeline_rejects_em_dash_in_cli_inputs(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    db_path = tmp_path / "emdash.db"
    assert cli.main(["timeline", "init", "--db", str(db_path)]) == 0
    bad_txt = f"headache {EM_DASH} severe"

    assert cli.main([
        "timeline", "log-headache", "--db", str(db_path),
        "--timestamp", "2026-11-01", "--severity", "5", "--notes", bad_txt,
    ]) == 2
    assert cli.main([
        "timeline", "log-headache", "--db", str(db_path),
        "--timestamp", "2026-11-01", "--severity", "5", "--triggers", bad_txt,
    ]) == 2
    assert cli.main([
        "timeline", "log-med", "--db", str(db_path),
        "--timestamp", "2026-11-01", "--drug", bad_txt, "--dose", "4 mg",
    ]) == 2
    assert cli.main([
        "timeline", "log-med", "--db", str(db_path),
        "--timestamp", "2026-11-01", "--drug", "dexamethasone", "--dose", bad_txt,
    ]) == 2
    pdf_path = tmp_path / "emdash_label.pdf"
    assert cli.main([
        "timeline", "export-pdf", "--db", str(db_path),
        "--out-pdf", str(pdf_path), "--label", bad_txt,
    ]) == 2
    assert not pdf_path.exists()
    err = capsys.readouterr().err
    assert "Traceback" not in err


def test_timeline_rejects_empty_and_whitespace_out_json_days_taper_day(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    monkeypatch.chdir(tmp_path)
    db_path = tmp_path / "empty_flags.db"
    assert cli.main(["timeline", "init", "--db", str(db_path)]) == 0

    for bad_out in ("", " "):
        assert cli.main([
            "timeline", "summary", "--db", str(db_path), "--out-json", bad_out,
        ]) == 2
    assert not (tmp_path / " ").exists()

    for bad_days in ("", " "):
        assert cli.main([
            "timeline", "summary", "--db", str(db_path), "--days", bad_days,
        ]) == 2
        assert cli.main([
            "timeline", "export-pdf", "--db", str(db_path),
            "--out-pdf", str(tmp_path / "bad_days.pdf"), "--days", bad_days,
        ]) == 2

    for bad_taper in ("", " "):
        assert cli.main([
            "timeline", "log-med", "--db", str(db_path),
            "--timestamp", "2026-11-01", "--drug", "dexamethasone",
            "--dose", "4 mg", "--taper-day", bad_taper,
        ]) == 2

    for bad_input in ("", " "):
        assert cli.main([
            "timeline", "import-json", "--db", str(db_path), "--input", bad_input,
        ]) == 2

    err = capsys.readouterr().err
    assert "Traceback" not in err


def test_timeline_rejects_compact_parenthesized_phone_pii(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    db_path = tmp_path / "phone_pii.db"
    assert cli.main(["timeline", "init", "--db", str(db_path)]) == 0
    phone = "(555)867-5309"

    assert cli.main([
        "timeline", "log-headache", "--db", str(db_path),
        "--timestamp", "2026-11-01", "--severity", "5", "--notes", phone,
    ]) == 2
    assert cli.main([
        "timeline", "log-headache", "--db", str(db_path),
        "--timestamp", "2026-11-01", "--severity", "5", "--triggers", f"call {phone}",
    ]) == 2
    assert cli.main([
        "timeline", "log-med", "--db", str(db_path),
        "--timestamp", "2026-11-01", "--drug", phone, "--dose", "50 mg",
    ]) == 2

    bad_json = tmp_path / "phone_import.json"
    bad_json.write_text(
        json.dumps(
            {
                "case_id": "PHONE_TEST",
                "headache_events": [
                    {"timestamp": "2026-11-01T09:00:00Z", "severity": 4.0, "aura": False, "notes": phone},
                ],
                "medication_events": [],
            }
        ),
        encoding="utf-8",
    )
    assert cli.main([
        "timeline", "import-json", "--db", str(db_path), "--input", str(bad_json),
    ]) == 2
    summary = timeline.summarize_timeline(db_path)
    assert summary["headache_metrics"]["total_entries"] == 0
    assert "Traceback" not in capsys.readouterr().err


def test_timeline_dynamic_acute_med_pdf_legend(tmp_path: Path) -> None:
    db_path = tmp_path / "custom_acute.db"
    assert cli.main(["timeline", "init", "--db", str(db_path)]) == 0
    assert cli.main([
        "timeline", "log-headache", "--db", str(db_path),
        "--timestamp", "2026-11-05T10:00:00Z", "--severity", "7.0", "--notes", "Migraine onset",
    ]) == 0
    assert cli.main([
        "timeline", "log-med", "--db", str(db_path),
        "--timestamp", "2026-11-05T10:15:00Z", "--drug", "ubrogepant",
        "--dose", "100 mg", "--notes", "Acute CGRP rescue",
    ]) == 0

    pdf_path = tmp_path / "custom_acute.pdf"
    assert cli.main([
        "timeline", "export-pdf", "--db", str(db_path),
        "--out-pdf", str(pdf_path), "--label", "CUSTOM_ACUTE_01",
    ]) == 0

    reader = PdfReader(str(pdf_path))
    assert len(reader.pages) == 1
    if shutil.which("pdftotext"):
        extracted = subprocess.run(
            ["pdftotext", str(pdf_path), "-"],
            capture_output=True,
            text=True,
            check=True,
        ).stdout
    else:
        extracted = re.sub(r"\s+", " ", reader.pages[0].extract_text() or "")

    assert "\u2014" not in extracted
    assert "U=Ubrogepant" in extracted
    assert "ubrogepant" in extracted
    assert "R=Rimegepant" not in extracted
    assert "S=Sumatriptan" not in extracted

    # Also verify maintenance-only DB omits hardcoded R/S legend tokens
    maint_db = tmp_path / "maint_only.db"
    assert cli.main(["timeline", "init", "--db", str(maint_db)]) == 0
    assert cli.main([
        "timeline", "log-med", "--db", str(maint_db),
        "--timestamp", "2026-11-05T08:00:00Z", "--drug", "levetiracetam",
        "--dose", "500 mg BID", "--notes", "Maintenance antiseizure prophylaxis",
    ]) == 0
    maint_pdf = tmp_path / "maint_only.pdf"
    assert cli.main([
        "timeline", "export-pdf", "--db", str(maint_db),
        "--out-pdf", str(maint_pdf), "--label", "MAINT_ONLY_01",
    ]) == 0
    if shutil.which("pdftotext"):
        maint_text = subprocess.run(
            ["pdftotext", str(maint_pdf), "-"],
            capture_output=True,
            text=True,
            check=True,
        ).stdout
    else:
        maint_text = re.sub(r"\s+", " ", PdfReader(str(maint_pdf)).pages[0].extract_text() or "")
    assert "Red Tag: Acute Rescue Med" in maint_text
    assert "R=Rimegepant" not in maint_text


def test_timeline_summary_empty_and_whitespace_trimmed_paths(tmp_path: Path) -> None:
    raw_db = tmp_path / "padded.db"
    padded_db_str = f"  {raw_db}  "
    timeline.init_db(padded_db_str)
    assert raw_db.is_file()

    empty_sum = timeline.summarize_timeline(padded_db_str)
    assert empty_sum["headache_count"] == 0
    assert empty_sum["peak_severity"] is None
    assert empty_sum["mean_severity"] is None
    assert empty_sum["aura_count"] == 0
    assert empty_sum["med_event_count"] == 0
    assert empty_sum["active_medications"] == []

    raw_pdf = tmp_path / "padded.pdf"
    res = timeline.export_pdf(padded_db_str, f"  {raw_pdf}  ", label="EMPTY_CASE_01")
    assert res["pages"] == 1
    assert raw_pdf.is_file()
    assert not (tmp_path / f"{raw_pdf.name}  ").exists()

    imported = timeline.import_json_file(padded_db_str, f"  {DEMO_FIXTURE}  ")
    assert imported["input_path"] == str(DEMO_FIXTURE)
    assert imported["imported_headache_events"] >= 1
    after_sum = timeline.summarize_timeline(padded_db_str, days=3650)
    assert after_sum["headache_count"] == imported["imported_headache_events"]
