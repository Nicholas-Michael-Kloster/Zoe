"""Tier-5 white-box adversarial tests for neuro_suite and standalone shims."""

from __future__ import annotations

import gzip
import http.client
import importlib
import io
import json
import struct
import subprocess
import sys
import urllib.request
import zipfile
from pathlib import Path
from typing import Any

import numpy as np
import pytest

WORKSPACE_ROOT = Path(__file__).resolve().parents[1]
if str(WORKSPACE_ROOT) not in sys.path:
    sys.path.insert(0, str(WORKSPACE_ROOT))

import fl41_migraine_shield
from neuro_suite import cli
from neuro_suite.builds import (
    bbb_miner,
    biobert_bench,
    clash_auditor,
    migraine_shield,
    mri_diff,
    timeline,
    trials,
)
from neuro_suite.core.cns_mpo import logd74_est
from neuro_suite.core.formatting import dumps_json
from neuro_suite.core.http import ApiError, HttpClient
from neuro_suite.core.validation import ValidationError


def _write_minimal_nifti(path: Path, arr: np.ndarray) -> None:
    hdr = bytearray(348)
    struct.pack_into("<i", hdr, 0, 348)
    dims = [3, arr.shape[0], arr.shape[1], arr.shape[2], 1, 1, 1, 1]
    struct.pack_into("<8h", hdr, 40, *dims)
    struct.pack_into("<2h", hdr, 70, 16, 32)
    struct.pack_into("<8f", hdr, 76, 0.0, 1.0, 1.0, 1.0, 0.0, 0.0, 0.0, 0.0)
    struct.pack_into("<f", hdr, 108, 352.0)
    struct.pack_into("<2f", hdr, 112, 1.0, 0.0)
    hdr[344:348] = b"n+1\x00"
    raw = bytes(hdr) + b"\x00\x00\x00\x00" + arr.astype("<f4").tobytes(order="F")
    if path.name.endswith(".gz"):
        path.write_bytes(gzip.compress(raw))
    else:
        path.write_bytes(raw)


# ---------------------------------------------------------------------------
# Bugs discovered during Tier-5 White-Box Adversarial Hunt
# ---------------------------------------------------------------------------


def test_t5_bug01_shield_rejects_empty_whitespace_and_directory_paths(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    monkeypatch.chdir(tmp_path)
    state_dir = tmp_path / "existing_state_dir"
    state_dir.mkdir()
    pid_dir = tmp_path / "existing_pid_dir"
    pid_dir.mkdir()

    # Empty or whitespace --state-file / --pid-file / --out-json must exit 2 without touching CWD
    assert cli.main(["shield", "--status", "--dry-run", "--state-file", ""]) == 2
    assert cli.main(["shield", "--status", "--dry-run", "--state-file", "   "]) == 2
    assert cli.main(["shield", "--status", "--dry-run", "--pid-file", ""]) == 2
    assert cli.main(["shield", "--status", "--dry-run", "--out-json", "   "]) == 2
    assert not (tmp_path / "   ").exists()
    capsys.readouterr()

    # Existing directory passed as state_file/pid_file must never be renamed or raise IsADirectoryError
    with pytest.raises(ValidationError):
        migraine_shield.get_status(dry_run=True, state_file=state_dir)
    assert state_dir.is_dir()
    assert not list(tmp_path.glob("existing_state_dir.corrupt.*"))

    with pytest.raises(ValidationError):
        migraine_shield.apply_shield_on(dry_run=True, state_file=state_dir)
    assert state_dir.is_dir()

    with pytest.raises(ValidationError):
        migraine_shield.apply_shield_off(dry_run=True, state_file=state_dir)
    assert state_dir.is_dir()

    with pytest.raises(ValidationError):
        migraine_shield.run_daemon(dry_run=True, pid_file=pid_dir)
    assert pid_dir.is_dir()

    with pytest.raises(ValidationError):
        migraine_shield.stop_daemon(pid_file=pid_dir, dry_run=True)
    assert pid_dir.is_dir()

    with pytest.raises(ValidationError):
        migraine_shield._load_state_safe(state_dir)
    assert state_dir.is_dir()

    with pytest.raises(ValidationError):
        migraine_shield.acquire_pid_lock(pid_dir)
    assert pid_dir.is_dir()

    # Shim equals-empty flag must also exit 2
    assert fl41_migraine_shield.main(["--status", "--dry-run", "--state-file="]) == 2
    assert fl41_migraine_shield.main(["--status", "--dry-run", "--pid-file="]) == 2


def test_t5_bug02_shield_off_handles_corrupt_gnome_and_volume_schema(
    tmp_path: Path,
) -> None:
    sf = tmp_path / "corrupt_schema_state.json"
    sf.write_text(
        json.dumps({"active": True, "gnome": 123, "sink_volume": "bad_float"}),
        encoding="utf-8",
    )
    res = migraine_shield.apply_shield_off(dry_run=True, state_file=sf)
    assert res["shield_active"] is False
    assert any("gnome" in w.lower() for w in res["warnings"])
    assert any("volume" in w.lower() for w in res["warnings"])


def test_t5_bug03_pdf_exports_do_not_crash_on_paired_dollar_mathtext(
    tmp_path: Path,
) -> None:
    # Build 2 timeline PDF with paired '$' and TeX-special brace syntax
    db = tmp_path / "tl_dollar.db"
    timeline.init_db(db)
    timeline.log_headache(
        db,
        timestamp="2026-11-20",
        severity=6.0,
        triggers="$bad{tex$,ok",
        notes="unclosed math $bad{tex$",
    )
    timeline.log_med(
        db,
        timestamp="2026-11-20",
        drug="Drug$A",
        dose="$50mg$",
        notes="cost $100 vs $200^{test",
    )
    pdf_tl = tmp_path / "tl_dollar.pdf"
    res_tl = timeline.export_pdf(db, pdf_tl)
    assert pdf_tl.is_file() and res_tl["pages"] == 1

    # Build 1 trials PDF with paired '$' and TeX-special syntax
    trial_res: dict[str, Any] = {
        "query": {"tumor": "glioma", "marker": "ANY", "state": "ALL_US", "phase": "ANY"},
        "match_count": 1,
        "trials": [
            {
                "nct_id": "NCT00000001",
                "title": "Trial $bad{tex$ here",
                "phases": ["PHASE2"],
                "sponsor": "Sponsor $bad{tex$",
                "interventions": ["Drug $10 vs $20{"],
            }
        ],
    }
    pdf_tr = tmp_path / "trials_dollar.pdf"
    out_pdf = trials.render_pdf_brief(trial_res, pdf_tr)
    assert out_pdf.is_file() and out_pdf.stat().st_size > 1000


def test_t5_bug04_trials_phase_na_cache_roundtrip(tmp_path: Path) -> None:
    raw_study = {
        "protocolSection": {
            "identificationModule": {"nctId": "NCT00000042", "briefTitle": "Glioma NA Study"},
            "statusModule": {"overallStatus": "RECRUITING"},
            "designModule": {"phases": []},
            "contactsLocationsModule": {
                "locations": [{"country": "United States", "state": "Missouri", "status": "RECRUITING"}]
            },
        }
    }
    parsed = trials._parse_study(raw_study, state_full=None, phase_norm=None)
    assert parsed is not None
    cache_file = tmp_path / "trials_na.json"
    cache_file.write_text(json.dumps({"trials": [parsed]}), encoding="utf-8")

    res = trials.search_trials("glioma", phase="NA", cache_path=cache_file)
    assert res["match_count"] == 1
    assert res["trials"][0]["nct_id"] == "NCT00000042"


def test_t5_bug05_clash_auditor_tolerates_json_null_lists() -> None:
    class _FakeNullClient(HttpClient):
        def fetch_json(self, url: str, *, timeout: float | None = None, headers: Any = None) -> Any:
            if "rxcui.json" in url:
                return {"idGroup": {"rxnormId": ["12345"]}}
            if "properties.json" in url:
                return {"properties": {"tty": "BN", "name": "TestBrand"}}
            if "related.json" in url:
                return {"relatedGroup": {"conceptGroup": None}}
            if "dailymed" in url:
                return {"data": None}
            if "api.fda.gov" in url:
                return {
                    "results": [
                        {
                            "set_id": "set-1",
                            "openfda": {"generic_name": None, "brand_name": None},
                            "drug_interactions": None,
                            "warnings_and_cautions": None,
                            "warnings": None,
                        }
                    ]
                }
            return {}

    fake = _FakeNullClient()
    rx = clash_auditor.fetch_rxnorm_info("TestBrand", client=fake)
    assert rx["found"] is True and rx["ingredient_rxcui"] is None

    dm = clash_auditor.fetch_dailymed_spls("TestBrand", client=fake)
    assert dm["found"] is False

    fda = clash_auditor.fetch_fda_label("TestBrand", client=fake)
    assert fda["found"] is True and fda["drug_interactions"] == ""


def test_t5_bug06_bbb_miner_tolerates_json_null_subobjects() -> None:
    class _FakeNullBbbClient(HttpClient):
        def fetch_json(self, url: str, *, timeout: float | None = None, headers: Any = None) -> Any:
            if "molecule.json" in url:
                return {
                    "molecules": [
                        {
                            "molecule_chembl_id": "CHEMBL1",
                            "pref_name": "TESTDRUG",
                            "molecule_properties": {
                                "full_mwt": 250.0,
                                "alogp": 2.0,
                                "psa": 50.0,
                                "hbd": 1,
                            },
                        }
                    ],
                    "page_meta": None,
                }
            if "activity.json" in url:
                return {"activities": None, "page_meta": None}
            if "clinicaltrials.gov" in url:
                return {"studies": [{"protocolSection": None}]}
            return {}

    fake = _FakeNullBbbClient()
    approved = bbb_miner.fetch_approved_bbb_drugs(client=fake)
    assert "CHEMBL1" in approved

    hits = bbb_miner.mine_wetlab_activities(approved, client=fake)
    assert hits == []

    sample_hits: list[dict[str, Any]] = [{"drug": "TESTDRUG"}]
    bbb_miner.cross_check_clinical_trials(sample_hits, top_n=1, client=fake)
    assert sample_hits[0]["clinical_trial_check"]["repurposing_status"] == "OVERLOOKED_REPURPOSING_CANDIDATE"


def test_t5_bug07_biobert_corrupt_cache_and_null_uniprot(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # Non-UTF8 cache file must exit 1 (runtime cache read failure), not exit 2
    bad_utf8_dir = tmp_path / "bad_utf8"
    bad_utf8_dir.mkdir()
    (bad_utf8_dir / "uniprot_sequences.json").write_bytes(b"\xff\xfe\x00\x01")
    rc = cli.main(["biobert-bench", "--genes", "IDH1", "--cache-dir", str(bad_utf8_dir)])
    assert rc == 1

    # Null sub-fields in cache JSON must not raise raw TypeError
    null_dir = tmp_path / "null_cache"
    null_dir.mkdir()
    (null_dir / "uniprot_sequences.json").write_text(
        json.dumps({"sequences": None, "resolved_accessions": None}), encoding="utf-8"
    )
    (null_dir / "clinvar_variants.json").write_text(
        json.dumps({"genes": None}), encoding="utf-8"
    )

    class _FailFastClient(HttpClient):
        def fetch_json(self, url: str, *, timeout: float | None = None, headers: Any = None) -> Any:
            return {"results": None}

        def fetch_text(
            self,
            url: str,
            *,
            timeout: float | None = None,
            headers: Any = None,
            encoding: str = "utf-8",
        ) -> str:
            raise ApiError("offline test", url=url)

    # _resolve_uniprot_accession with results: null must return (None, False) cleanly
    acc, hit = biobert_bench._resolve_uniprot_accession(_FailFastClient(), "FAKEGENE99", "human", 9606)
    assert acc is None and hit is False

    # Null cache dict fields should degrade cleanly to ApiError (not raw TypeError)
    monkeypatch.setattr(biobert_bench, "get_default_client", lambda: _FailFastClient())
    with pytest.raises(ApiError):
        biobert_bench.run_benchmark(genes=["IDH1"], cache_dir=null_dir, http_client=_FailFastClient())


def test_t5_bug08_http_client_incomplete_read_bad_url_and_port_throttle() -> None:
    # 1. IncompleteRead should be retried and wrapped in ApiError
    attempts = 0

    def _incomplete_opener(req: urllib.request.Request, timeout: float = 20.0) -> Any:
        nonlocal attempts
        attempts += 1
        raise http.client.IncompleteRead(b"part", 10)

    c1 = HttpClient(max_retries=1, opener=_incomplete_opener, sleep_fn=lambda _: None)
    with pytest.raises(ApiError):
        c1.fetch_json("https://example.org/partial.json")
    assert attempts == 2

    # 2. Malformed URL must raise ApiError, not raw ValueError
    c2 = HttpClient(max_retries=0)
    with pytest.raises(ApiError):
        c2.fetch_json("http://[::1/bad")

    # 3. Port in URL must still apply DEFAULT_HOST_INTERVALS for hostname
    sleeps: list[float] = []
    now = [100.0]

    class _Resp:
        def read(self, n: int = -1) -> bytes:
            return b"{}"

        def __enter__(self) -> _Resp:
            return self

        def __exit__(self, *_a: Any) -> None:
            return None

    def _fake_sleep(sec: float) -> None:
        sleeps.append(round(sec, 4))
        now[0] += sec

    c3 = HttpClient(
        opener=lambda _req, timeout=20.0: _Resp(),
        sleep_fn=_fake_sleep,
        clock_fn=lambda: now[0],
    )
    c3.fetch_json("https://api.fda.gov:443/drug/label.json?limit=1")
    c3.fetch_json("https://api.fda.gov:443/drug/label.json?limit=1")
    assert sleeps == [0.25]


def test_t5_bug09_dumps_json_rejects_non_finite_floats() -> None:
    with pytest.raises(ValueError):
        dumps_json({"val": float("nan")})
    with pytest.raises(ValueError):
        dumps_json({"val": float("inf")})


def test_t5_bug10_empty_and_whitespace_cli_paths_exit_2_across_builds(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.chdir(tmp_path)
    tcache = tmp_path / "tcache.json"
    tcache.write_text(json.dumps({"trials": []}), encoding="utf-8")
    out_dir = tmp_path / "existing_dir"
    out_dir.mkdir()

    # Empty --cache / --baseline / --followup must exit 2 (ValidationError)
    assert cli.main(["trials", "--tumor", "glioma", "--cache", ""]) == 2
    assert cli.main(["trials", "--tumor", "glioma", "--cache", "   "]) == 2
    assert cli.main(["mri-diff", "--baseline", "", "--followup", ""]) == 2
    assert cli.main(["mri-diff", "--baseline", "   ", "--followup", "   "]) == 2
    assert cli.main(["mri-diff", "--fetch-public", "niivue-t1-gd", "--cache-dir", "   "]) == 2

    # Whitespace output paths must exit 2 and never create literal "   " files in CWD
    assert cli.main(["trials", "--tumor", "glioma", "--cache", str(tcache), "--out-md", "   "]) == 2
    assert cli.main(["trials", "--tumor", "glioma", "--cache", str(tcache), "--out-pdf", str(out_dir)]) == 2
    assert cli.main(["clash-audit", "ibuprofen", "aspirin", "--out-md", "   "]) == 2
    assert cli.main(["clash-audit", "ibuprofen", "aspirin", "--out-json", str(out_dir)]) == 2
    assert cli.main(["bbb-miner", "--out-json", "   "]) == 2
    assert cli.main(["bbb-miner", "--out-md", str(out_dir)]) == 2
    assert cli.main(["mri-diff", "--baseline", "a.nii", "--followup", "b.nii", "--out-json", "   "]) == 2
    assert cli.main(["mri-diff", "--baseline", "a.nii", "--followup", "b.nii", "--out-png", str(out_dir)]) == 2
    assert not (tmp_path / "   ").exists()


def test_t5_bug11_mri_dicom_zero_frames_and_tcia_non_numeric_imagecount(
    tmp_path: Path,
) -> None:
    # DICOM with NumberOfFrames="0" must be rejected, not silently coerced to 1
    dcm = tmp_path / "zero_frames.dcm"
    buf = bytearray(128) + b"DICM"

    def _add_explicit(grp: int, elem: int, vr: str, val_bytes: bytes) -> None:
        buf.extend(struct.pack("<HH", grp, elem))
        buf.extend(vr.encode("ascii"))
        if vr in ("OB", "OD", "OF", "OL", "OV", "OW", "SQ", "UC", "UN", "UR", "UT"):
            buf.extend(b"\x00\x00")
            buf.extend(struct.pack("<I", len(val_bytes)))
        else:
            buf.extend(struct.pack("<H", len(val_bytes)))
        buf.extend(val_bytes)

    _add_explicit(0x0002, 0x0010, "UI", b"1.2.840.10008.1.2.1\x00")
    _add_explicit(0x0028, 0x0008, "IS", b"0 ")
    _add_explicit(0x0028, 0x0010, "US", struct.pack("<H", 2))
    _add_explicit(0x0028, 0x0011, "US", struct.pack("<H", 2))
    _add_explicit(0x0028, 0x0100, "US", struct.pack("<H", 16))
    _add_explicit(0x7FE0, 0x0010, "OW", b"\x01\x00" * 4)
    dcm.write_bytes(bytes(buf))

    with pytest.raises(RuntimeError, match="NumberOfFrames"):
        mri_diff.load_dicom(dcm)

    # TCIA non-numeric ImageCount must not crash with raw ValueError
    class _BadImgCountClient(HttpClient):
        def fetch_json(self, url: str, *, timeout: float | None = None, headers: Any = None) -> Any:
            return [{"PatientID": "P1", "SeriesInstanceUID": "S1", "SeriesDate": "20200101", "ImageCount": "N/A"}]

    with pytest.raises(RuntimeError, match="TCIA UPENN-GBM"):
        mri_diff.fetch_public_dataset(
            "tcia-upenn-gbm",
            cache_dir=tmp_path / "mri_cache",
            http_client=_BadImgCountClient(),
        )


# ---------------------------------------------------------------------------
# Coverage Gap Hardening Tests
# ---------------------------------------------------------------------------


def test_t5_gap01_cli_import_error_handler_clean_exit_1(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    real_import = importlib.import_module

    def _fake_import_error(name: str, package: str | None = None) -> Any:
        if name == "neuro_suite.builds.trials":
            raise ImportError("broken transitive dependency")
        return real_import(name, package)

    monkeypatch.setattr(importlib, "import_module", _fake_import_error)
    assert cli.main(["trials", "--help"]) == 0
    capsys.readouterr()
    assert cli.main(["trials", "--tumor", "glioma"]) == 1
    err = capsys.readouterr().err
    assert "failed to load" in err
    assert "Traceback" not in err


def test_t5_gap02_cns_mpo_extreme_basic_pka_overflow_guard() -> None:
    # diff > 300.0 branch avoids 10**diff OverflowError
    val = logd74_est(2.0, 400.0)
    assert abs(val - (2.0 - (400.0 - 7.4))) < 1e-6


def test_t5_gap03_mri_ni1_dual_file_zip_slip_and_negative_png(tmp_path: Path) -> None:
    # 1. NIfTI ni1 (.hdr + .img.gz)
    hdr = bytearray(348)
    struct.pack_into("<i", hdr, 0, 348)
    struct.pack_into("<8h", hdr, 40, 3, 4, 4, 4, 1, 1, 1, 1)
    struct.pack_into("<2h", hdr, 70, 16, 32)
    struct.pack_into("<8f", hdr, 76, 0.0, 2.0, 2.0, 2.0, 0.0, 0.0, 0.0, 0.0)
    hdr[344:348] = b"ni1\x00"
    hdr_path = tmp_path / "pair.hdr"
    hdr_path.write_bytes(bytes(hdr))
    arr = np.arange(64, dtype="<f4").reshape((4, 4, 4))
    (tmp_path / "pair.img.gz").write_bytes(gzip.compress(arr.tobytes(order="F")))
    vol = mri_diff.load_mri_volume(hdr_path)
    assert vol.data.shape == (4, 4, 4)
    assert vol.voxel_spacing_mm == (2.0, 2.0, 2.0)

    # Missing sidecar .img raises RuntimeError
    orphan = tmp_path / "orphan.hdr"
    orphan.write_bytes(bytes(hdr))
    with pytest.raises(RuntimeError, match="missing sidecar"):
        mri_diff.load_mri_volume(orphan)

    # 2. Zip-slip member blocked in _extract_zip_safely
    zbuf = io.BytesIO()
    with zipfile.ZipFile(zbuf, "w") as zf:
        zf.writestr("../../escape.dcm", b"DATA")
    with pytest.raises(RuntimeError, match="Unsafe archive member path"):
        mri_diff._extract_zip_safely(zbuf.getvalue(), tmp_path / "zip_dest")

    # 3. All-negative MRI volumes render PNG cleanly
    rng = np.random.default_rng(7)
    a1 = -10.0 - rng.random((10, 10, 10)).astype(np.float32) * 5.0
    a2 = a1.copy()
    a2[3:6, 3:6, 3:6] = -1.0
    p1 = tmp_path / "neg1.nii"
    p2 = tmp_path / "neg2.nii"
    _write_minimal_nifti(p1, a1)
    _write_minimal_nifti(p2, a2)
    out_png = tmp_path / "neg.png"
    res = mri_diff.compute_mri_diff(p1, p2, out_png=out_png)
    assert out_png.is_file() and out_png.stat().st_size > 1000
    assert res["followup_roi_ml"] > 0.0


def test_t5_gap04_biobert_semantic_encoder_init_failure_exits_1(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    fake_bio_dir = tmp_path / "fake_biobert"
    (fake_bio_dir / "biobert").mkdir(parents=True)
    (fake_bio_dir / "biobert" / "__init__.py").write_text("", encoding="utf-8")

    class _FakeEncoder:
        def __init__(self) -> None:
            raise OSError("local HuggingFace cache missing")

    fake_bio = {
        "path": str(fake_bio_dir),
        "SequenceFeatures": object,
        "DEFAULT_K": {"protein": 4},
        "jaccard": lambda a, b: 0.0,
        "HomologFinder": object,
        "THRESHOLDS": {"protein": object},
        "ESM2Encoder": _FakeEncoder,
        "NucleotideEncoder": _FakeEncoder,
    }
    monkeypatch.setattr(biobert_bench, "load_biobert", lambda *_a, **_kw: fake_bio)
    assert cli.main(["biobert-bench", "--mode", "semantic", "--genes", "IDH1"]) == 1
    err = capsys.readouterr().err
    assert "Failed to initialize" in err
    assert "Traceback" not in err


def test_t5_gap05_shield_pid_inspection_and_stop_timeout(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # Non-integer and negative PIDs are flagged stale
    pf_bad = tmp_path / "bad.pid"
    pf_bad.write_text("not-a-pid\n", encoding="utf-8")
    info_bad = migraine_shield.inspect_pid_file(pf_bad)
    assert info_bad["exists"] is True and info_bad["running"] is False and info_bad["stale"] is True

    pf_neg = tmp_path / "neg.pid"
    pf_neg.write_text("-99\n", encoding="utf-8")
    info_neg = migraine_shield.inspect_pid_file(pf_neg)
    assert info_neg["stale"] is True and info_neg["running"] is False

    # stop_daemon timeout raises RuntimeError when process refuses to exit
    proc = subprocess.Popen(
        [sys.executable, "-c", "import signal, time; signal.signal(signal.SIGTERM, lambda *a: None); time.sleep(10)"],
    )
    try:
        pf_stubborn = tmp_path / "stubborn.pid"
        pf_stubborn.write_text(f"{proc.pid}\n", encoding="utf-8")
        monkeypatch.setattr(
            migraine_shield,
            "inspect_pid_file",
            lambda _p=None: {
                "pid_file": str(pf_stubborn),
                "exists": True,
                "pid": proc.pid,
                "running": True,
                "stale": False,
            },
        )
        with pytest.raises(RuntimeError, match="Timed out"):
            migraine_shield.stop_daemon(pid_file=pf_stubborn, dry_run=True, timeout_s=0.25)
    finally:
        proc.kill()
        proc.wait(timeout=5)


def test_t5_gap06_biobert_sibling_dna_rna_cache_reuse(tmp_path: Path) -> None:
    # 1. Direct sibling derivation dna -> rna and rna -> dna with client=None (zero HTTP calls)
    seq_cache: dict[str, Any] = {
        "sequences": {
            "O75874:dna": {
                "accession": "O75874",
                "gene": "IDH1",
                "organism": "human",
                "seq_type": "dna",
                "header": "NM_005896.4",
                "sequence": "ATGGCTTTTTAA",
            },
            "P15056:rna": {
                "accession": "P15056",
                "gene": "BRAF",
                "organism": "human",
                "seq_type": "rna",
                "header": "NM_004333.6",
                "sequence": "AUGCCCUUUUAA",
            },
            "Q00001:dna": {
                "accession": "Q00001",
                "gene": "EMPTY",
                "organism": "human",
                "seq_type": "dna",
                "header": "empty",
                "sequence": "",
            },
            "Q00002:dna": {
                "accession": "Q00002",
                "gene": "WHITESPACE",
                "organism": "human",
                "seq_type": "dna",
                "header": "ws",
                "sequence": "   \t\n ",
            },
            "Q00003:dna": {
                "accession": "Q00003",
                "gene": "PADDED",
                "organism": "human",
                "seq_type": "dna",
                "header": "padded",
                "sequence": "  atgc  ",
            },
        }
    }

    rec_rna, hit_rna = biobert_bench._fetch_or_replay_uniprot_sequence(
        accession="O75874",
        gene="IDH1",
        organism="human",
        seq_type="rna",
        seq_cache=seq_cache,
        client=None,
    )
    assert hit_rna is True
    assert rec_rna["seq_type"] == "rna"
    assert rec_rna["sequence"] == "AUGGCUUUUUAA"
    assert seq_cache["sequences"]["O75874:rna"]["sequence"] == "AUGGCUUUUUAA"

    rec_dna, hit_dna = biobert_bench._fetch_or_replay_uniprot_sequence(
        accession="P15056",
        gene="BRAF",
        organism="human",
        seq_type="dna",
        seq_cache=seq_cache,
        client=None,
    )
    assert hit_dna is True
    assert rec_dna["seq_type"] == "dna"
    assert rec_dna["sequence"] == "ATGCCCTTTTAA"
    assert seq_cache["sequences"]["P15056:dna"]["sequence"] == "ATGCCCTTTTAA"

    # Empty or whitespace-only sibling sequence must not be treated as a valid cache hit
    with pytest.raises(RuntimeError, match="Cache miss"):
        biobert_bench._fetch_or_replay_uniprot_sequence(
            accession="Q00001",
            gene="EMPTY",
            organism="human",
            seq_type="rna",
            seq_cache=seq_cache,
            client=None,
        )
    with pytest.raises(RuntimeError, match="Cache miss"):
        biobert_bench._fetch_or_replay_uniprot_sequence(
            accession="Q00002",
            gene="WHITESPACE",
            organism="human",
            seq_type="rna",
            seq_cache=seq_cache,
            client=None,
        )

    rec_padded, hit_padded = biobert_bench._fetch_or_replay_uniprot_sequence(
        accession="Q00003",
        gene="PADDED",
        organism="human",
        seq_type="rna",
        seq_cache=seq_cache,
        client=None,
    )
    assert hit_padded is True
    assert rec_padded["sequence"] == "AUGC"

    # 2. Full run_benchmark persistence: pre-cached DNA sequences serve RNA benchmark with zero HTTP calls
    cache_dir = tmp_path / "sibling_cache"
    cache_dir.mkdir()
    cds_wt = "ATGCGTTCTGCTGCCGACGAATTCGGCCATATCAAGTTGATGAACCCACAGCGTAGCACTGTTTGGTAC"
    cds_alt = "ATGCGTTCTGCTGCCGACGAATTCGGCCATATCAAGTTGATGAACCCACAGCGTAGCACTGTTTGGTAG"
    (cache_dir / "uniprot_sequences.json").write_text(
        json.dumps(
            {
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
                    "O75874:dna": {
                        "accession": "O75874",
                        "gene": "IDH1",
                        "organism": "human",
                        "seq_type": "dna",
                        "header": "NM_005896.4",
                        "sequence": cds_wt,
                    },
                    "O88844:dna": {
                        "accession": "O88844",
                        "gene": "IDH1",
                        "organism": "mouse",
                        "seq_type": "dna",
                        "header": "NM_001111320",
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
                    "P16455:dna": {
                        "accession": "P16455",
                        "gene": "MGMT",
                        "organism": "human",
                        "seq_type": "dna",
                        "header": "NM_002412",
                        "sequence": "ATGGACAAGGACTGCGAGATGAAGCGCACCACCCTCGATAGCCCTCTGGGCAAGCTGGAGCTG",
                    },
                },
            }
        ),
        encoding="utf-8",
    )
    (cache_dir / "clinvar_variants.json").write_text(
        json.dumps(
            {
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
        ),
        encoding="utf-8",
    )

    class _ZeroHttpClient(HttpClient):
        def fetch_json(self, url: str, *, timeout: float | None = None, headers: Any = None) -> Any:
            raise AssertionError(f"Unexpected fetch_json call: {url}")

        def fetch_text(
            self,
            url: str,
            *,
            timeout: float | None = None,
            headers: Any = None,
            encoding: str = "utf-8",
        ) -> str:
            raise AssertionError(f"Unexpected fetch_text call: {url}")

    res = biobert_bench.run_benchmark(
        genes=["IDH1"],
        seq_type="rna",
        cache_dir=cache_dir,
        http_client=_ZeroHttpClient(),
    )
    assert res["cache_hit"] is True
    assert res["benchmark1_uniprot"]["total_pairs"] >= 2
    persisted = json.loads((cache_dir / "uniprot_sequences.json").read_text(encoding="utf-8"))["sequences"]
    assert "O75874:rna" in persisted
    assert "U" in persisted["O75874:rna"]["sequence"]
    assert "T" not in persisted["O75874:rna"]["sequence"]


def test_t5_gap07_biobert_cds_fetch_refseq_first_and_ena_fallback() -> None:
    calls: list[tuple[str, float | None]] = []

    class _RefSeqFirstClient(HttpClient):
        def fetch_json(self, url: str, *, timeout: float | None = None, headers: Any = None) -> Any:
            return {
                "uniProtKBCrossReferences": [
                    {"database": "EMBL", "properties": [{"key": "ProteinId", "value": "CAA49208.1"}]},
                    {"database": "RefSeq", "properties": [{"key": "NucleotideSequenceId", "value": "NM_004333.6"}]},
                ]
            }

        def fetch_text(
            self,
            url: str,
            *,
            timeout: float | None = None,
            headers: Any = None,
            encoding: str = "utf-8",
        ) -> str:
            calls.append((url, timeout))
            if "eutils.ncbi.nlm.nih.gov" in url:
                return ">lcl|NM_004333.6_cds\nATGGCGGCGCTGAGCGGTGGC\n"
            raise AssertionError(f"ENA should not be called when RefSeq succeeds: {url}")

    hdr, seq = biobert_bench._fetch_cds_sequence(_RefSeqFirstClient(), "P15056")
    assert hdr == "lcl|NM_004333.6_cds"
    assert seq == "ATGGCGGCGCTGAGCGGTGGC"
    assert len(calls) == 1 and "NM_004333.6" in calls[0][0]

    # When RefSeq fails with ApiError, must fall back to ENA with bounded timeout=10.0
    fallback_calls: list[tuple[str, float | None]] = []

    class _FallbackToEnaClient(HttpClient):
        def fetch_json(self, url: str, *, timeout: float | None = None, headers: Any = None) -> Any:
            return {
                "uniProtKBCrossReferences": [
                    {"database": "EMBL", "properties": [{"key": "ProteinId", "value": "CAA49208.1"}]},
                    {"database": "RefSeq", "properties": [{"key": "NucleotideSequenceId", "value": "NM_004333.6"}]},
                ]
            }

        def fetch_text(
            self,
            url: str,
            *,
            timeout: float | None = None,
            headers: Any = None,
            encoding: str = "utf-8",
        ) -> str:
            fallback_calls.append((url, timeout))
            if "eutils.ncbi.nlm.nih.gov" in url:
                raise ApiError("NCBI transient error", url=url)
            if "ebi.ac.uk/ena" in url:
                return ">ENA|CAA49208.1\nATGAAACCCGGGTTT\n"
            raise AssertionError(f"Unexpected URL: {url}")

    hdr_fb, seq_fb = biobert_bench._fetch_cds_sequence(_FallbackToEnaClient(), "P15056")
    assert hdr_fb == "ENA|CAA49208.1"
    assert seq_fb == "ATGAAACCCGGGTTT"
    assert len(fallback_calls) == 2
    assert "eutils.ncbi.nlm.nih.gov" in fallback_calls[0][0]
    assert "ebi.ac.uk/ena" in fallback_calls[1][0]
    assert fallback_calls[1][1] == 10.0

    # When both RefSeq and ENA fail, ApiError is raised cleanly
    class _BothFailClient(_FallbackToEnaClient):
        def fetch_text(
            self,
            url: str,
            *,
            timeout: float | None = None,
            headers: Any = None,
            encoding: str = "utf-8",
        ) -> str:
            raise ApiError("all down", url=url)

    with pytest.raises(ApiError, match="No CDS nucleotide sequence found"):
        biobert_bench._fetch_cds_sequence(_BothFailClient(), "P15056")


def test_t5_gap08_clash_auditor_chembl_fast_fail_and_circuit_breaker(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    # 1. Default fast-fail ChEMBL client bounds timeout=6.0 and max_retries=1 when client=None
    monkeypatch.setattr(clash_auditor, "get_default_client", lambda: HttpClient())
    fast_client = clash_auditor._resolve_chembl_client(None)
    assert fast_client.max_retries == 1
    assert fast_client.timeout == 6.0

    # 2. When client=None and ChEMBL fails on drug 1, circuit breaker skips ChEMBL for remaining drugs
    chembl_urls_live_mode: list[str] = []

    class _MockOpenFdaFailChemblClient(HttpClient):
        def fetch_json(self, url: str, *, timeout: float | None = None, headers: Any = None) -> Any:
            if "api.fda.gov/drug/label.json" in url:
                if "vorasidenib" in url:
                    return {
                        "results": [
                            {
                                "set_id": "set-vora",
                                "effective_time": "20240806",
                                "openfda": {"generic_name": ["VORASIDENIB"]},
                                "drug_interactions": ["Vorasidenib is an inducer of CYP3A."],
                            }
                        ]
                    }
                if "dexamethasone" in url:
                    return {
                        "results": [
                            {
                                "set_id": "set-dex",
                                "effective_time": "20240101",
                                "openfda": {"generic_name": ["DEXAMETHASONE"]},
                                "drug_interactions": ["Dexamethasone is metabolized by CYP3A4."],
                            }
                        ]
                    }
                return {
                    "results": [
                        {
                            "set_id": "set-lev",
                            "effective_time": "20240101",
                            "openfda": {"generic_name": ["LEVETIRACETAM"]},
                            "warnings": ["Somnolence may occur."],
                        }
                    ]
                }
            if "ebi.ac.uk/chembl/api/data/molecule.json" in url:
                chembl_urls_live_mode.append(url)
                raise ApiError("HTTP 500 error for ChEMBL", url=url, status_code=500)
            raise AssertionError(f"Unexpected URL: {url}")

    monkeypatch.setattr(clash_auditor, "get_default_client", lambda: _MockOpenFdaFailChemblClient())
    report = clash_auditor.audit_regimen(["vorasidenib", "dexamethasone", "levetiracetam"])
    err = capsys.readouterr().err
    assert len(chembl_urls_live_mode) == 1
    assert "skipping remaining ChEMBL lookups" in err
    assert all(p["fda_found"] is True for p in report["drug_profiles"])
    assert report["drug_profiles"][0]["chembl"]["found"] is False
    assert "HTTP 500" in report["drug_profiles"][0]["chembl"]["error"]
    assert "Skipped after earlier ChEMBL failure" in report["drug_profiles"][1]["chembl"]["error"]
    assert "Skipped after earlier ChEMBL failure" in report["drug_profiles"][2]["chembl"]["error"]
    assert any(c["severity"] == "HIGH_REVIEW" for c in report["pairwise_clashes"])

    # 3. Injected client still exercises all drugs (no circuit-breaker bypass of unit tests)
    chembl_urls_injected: list[str] = []

    class _InjectedClient(_MockOpenFdaFailChemblClient):
        def fetch_json(self, url: str, *, timeout: float | None = None, headers: Any = None) -> Any:
            if "ebi.ac.uk/chembl/api/data/molecule.json" in url:
                chembl_urls_injected.append(url)
                raise ApiError("HTTP 503", url=url, status_code=503)
            return super().fetch_json(url, timeout=timeout, headers=headers)

    injected_rep = clash_auditor.audit_regimen(
        ["vorasidenib", "dexamethasone", "levetiracetam"],
        client=_InjectedClient(),
    )
    assert len(chembl_urls_injected) == 3
    assert all("HTTP 503" in p["chembl"]["error"] for p in injected_rep["drug_profiles"])

    # 4. Empty ChEMBL match on unknown drug 1 does NOT trip circuit breaker for drug 2
    chembl_urls_empty_first: list[str] = []

    class _UnknownFirstClient(HttpClient):
        def fetch_json(self, url: str, *, timeout: float | None = None, headers: Any = None) -> Any:
            if "api.fda.gov/drug/label.json" in url:
                if "unknownfirst" in url:
                    return {"results": []}
                return {
                    "results": [
                        {
                            "set_id": "set-vora",
                            "openfda": {"generic_name": ["VORASIDENIB"]},
                            "drug_interactions": ["Vorasidenib is an inducer of CYP3A."],
                        }
                    ]
                }
            if "ebi.ac.uk/chembl/api/data/molecule.json" in url:
                chembl_urls_empty_first.append(url)
                if "unknownfirst" in url:
                    return {"molecules": []}
                return {
                    "molecules": [
                        {
                            "molecule_chembl_id": "CHEMBL4594290",
                            "molecule_properties": {
                                "full_mwt": "414.7",
                                "alogp": "4.2",
                                "psa": "51.6",
                                "hbd": "1",
                            },
                        }
                    ]
                }
            raise AssertionError(f"Unexpected URL: {url}")

    monkeypatch.setattr(clash_auditor, "get_default_client", lambda: _UnknownFirstClient())
    rep_unknown = clash_auditor.audit_regimen(["unknownfirst", "vorasidenib"])
    assert len(chembl_urls_empty_first) == 2
    assert rep_unknown["drug_profiles"][0]["chembl"] == {"found": False}
    assert rep_unknown["drug_profiles"][1]["chembl"]["found"] is True


def test_t5_gap09_biobert_lowercase_sibling_dna_rna_cache_conversion() -> None:
    seq_cache: dict[str, Any] = {
        "sequences": {
            "O75874:dna": {
                "accession": "O75874",
                "gene": "IDH1",
                "organism": "human",
                "seq_type": "dna",
                "header": "NM_005896.4",
                "sequence": "atggctttttaa",
            },
            "P15056:rna": {
                "accession": "P15056",
                "gene": "BRAF",
                "organism": "human",
                "seq_type": "rna",
                "header": "NM_004333.6",
                "sequence": "augcccuuuuaa",
            },
        }
    }

    rec_rna, hit_rna = biobert_bench._fetch_or_replay_uniprot_sequence(
        accession="O75874",
        gene="IDH1",
        organism="human",
        seq_type="rna",
        seq_cache=seq_cache,
        client=None,
    )
    assert hit_rna is True
    assert rec_rna["sequence"] == "AUGGCUUUUUAA"

    rec_dna, hit_dna = biobert_bench._fetch_or_replay_uniprot_sequence(
        accession="P15056",
        gene="BRAF",
        organism="human",
        seq_type="dna",
        seq_cache=seq_cache,
        client=None,
    )
    assert hit_dna is True
    assert rec_dna["sequence"] == "ATGCCCTTTTAA"


# ---------------------------------------------------------------------------
# Iteration 2 Bugs (T5-I2-BUG-01 .. T5-I2-BUG-02)
# ---------------------------------------------------------------------------


def test_t5_i2_bug01_mri_ni1_multidot_hdr_img_sidecar(tmp_path: Path) -> None:
    """NIfTI ni1 .hdr/.img sidecar resolution must preserve multi-dot filename stems."""
    hdr = bytearray(348)
    struct.pack_into("<i", hdr, 0, 348)
    struct.pack_into("<8h", hdr, 40, 3, 4, 4, 4, 1, 1, 1, 1)
    struct.pack_into("<2h", hdr, 70, 16, 32)
    struct.pack_into("<8f", hdr, 76, 0.0, 1.5, 1.5, 2.0, 0.0, 0.0, 0.0, 0.0)
    hdr[344:348] = b"ni1\x00"

    hdr_path = tmp_path / "sub01.t1.hdr"
    img_path = tmp_path / "sub01.t1.img"
    hdr_path.write_bytes(bytes(hdr))
    arr = np.arange(64, dtype="<f4").reshape((4, 4, 4))
    img_path.write_bytes(arr.tobytes(order="F"))

    # Distractor file with stripped penultimate suffix must NOT be selected
    wrong_arr = np.full((4, 4, 4), -999.0, dtype="<f4")
    (tmp_path / "sub01.img").write_bytes(wrong_arr.tobytes(order="F"))

    vol = mri_diff.load_mri_volume(hdr_path)
    assert vol.data.shape == (4, 4, 4)
    assert vol.voxel_spacing_mm == pytest.approx((1.5, 1.5, 2.0))
    assert float(vol.data[0, 0, 0]) == pytest.approx(0.0)
    assert np.all(vol.data >= 0.0)


def test_t5_i2_bug02_biobert_clinvar_tolerates_null_and_malformed_subobjects() -> None:
    """ClinVar variant fetcher must tolerate JSON null and non-dict/non-list sub-fields."""

    class _NullRootClinVarClient(HttpClient):
        def fetch_json(
            self,
            url: str,
            *,
            timeout: float | None = None,
            headers: Any = None,
        ) -> Any:
            return None

    res_null = biobert_bench._fetch_clinvar_gene_variants(
        _NullRootClinVarClient(), "IDH1"
    )
    assert res_null == {"pathogenic": [], "benign": []}

    class _MalformedSubfieldsClinVarClient(HttpClient):
        def fetch_json(
            self,
            url: str,
            *,
            timeout: float | None = None,
            headers: Any = None,
        ) -> Any:
            if "esearch.fcgi" in url:
                return {"esearchresult": {"idlist": ["101", "102"]}}
            if "esummary.fcgi" in url:
                return {
                    "result": {
                        "101": {
                            "molecular_consequence_list": ["missense variant"],
                            "germline_classification": {"description": "Pathogenic"},
                            "variation_set": {"unexpected": "dict"},
                            "title": "NM_005896.4(IDH1):c.395G>A (p.Arg132His)",
                            "protein_change": "R132H",
                        },
                        "102": {
                            "molecular_consequence_list": "not_a_list",
                            "germline_classification": "not_a_dict",
                            "variation_set": None,
                        },
                    }
                }
            return {}

    res_malformed = biobert_bench._fetch_clinvar_gene_variants(
        _MalformedSubfieldsClinVarClient(), "IDH1"
    )
    assert len(res_malformed["pathogenic"]) == 1
    assert res_malformed["pathogenic"][0]["uid"] == "101"
    assert res_malformed["pathogenic"][0]["cdna_change"] == ""
    assert res_malformed["benign"] == []


