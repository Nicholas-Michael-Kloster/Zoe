"""Tier 2: Opaque-box boundary, invalid arg, corrupt input, and isolation tests (54 tests)."""

from __future__ import annotations

import json
import os
import subprocess
from pathlib import Path

import pytest

from .conftest import (
    DOSSIER_DIR,
    TIMELINE_DEMO_E2E,
    assert_1page_pdf,
    assert_clean_error,
    assert_desktop_unchanged,
    assert_envelope,
    assert_no_em_dash,
    assert_no_pii,
    assert_no_sentience,
    assert_valid_png,
    offline_env,
    parse_json_output,
    run_legacy_shim,
    run_neuro_suite,
    snapshot_live_desktop,
)


# ---------------------------------------------------------------------------
# Feature 1: Unified CLI & Core Infrastructure (5 tests)
# ---------------------------------------------------------------------------


@pytest.mark.tier2
@pytest.mark.offline
def test_t2_f01_01_unknown_subcommand_exits_2(tmp_path: Path) -> None:
    res = run_neuro_suite(["unknown-subcommand"], cwd=tmp_path, env_overrides=offline_env())
    assert_clean_error(res, allowed_codes=(2,))


@pytest.mark.tier2
@pytest.mark.offline
def test_t2_f01_02_no_subcommand_clean_handling(tmp_path: Path) -> None:
    res = run_neuro_suite([], cwd=tmp_path, env_overrides=offline_env())
    assert res.returncode in (0, 2)
    assert "Traceback (most recent call last):" not in res.stderr
    assert_no_em_dash(res.stdout + "\n" + res.stderr)


@pytest.mark.tier2
@pytest.mark.offline
def test_t2_f01_03_doctor_unknown_flag_exits_2(tmp_path: Path) -> None:
    res = run_neuro_suite(["doctor", "--unknown-flag"], cwd=tmp_path, env_overrides=offline_env())
    assert_clean_error(res, allowed_codes=(2,))


@pytest.mark.tier2
@pytest.mark.offline
def test_t2_f01_04_info_extra_positional_arg_exits_2(tmp_path: Path) -> None:
    res = run_neuro_suite(["info", "--json", "extraarg"], cwd=tmp_path, env_overrides=offline_env())
    assert_clean_error(res, allowed_codes=(2,))


@pytest.mark.tier2
@pytest.mark.offline
def test_t2_f01_05_unwritable_out_json_path_clean_error(tmp_path: Path) -> None:
    res = run_neuro_suite(
        [
            "trials",
            "--tumor",
            "glioma",
            "--cache",
            str(DOSSIER_DIR / "clinical_trials_live.json"),
            "--out-json",
            "/proc/invalid_ro_dir/x.json",
        ],
        cwd=tmp_path,
        env_overrides=offline_env(),
    )
    assert_clean_error(res, allowed_codes=(1, 2))


# ---------------------------------------------------------------------------
# Feature 2: Build 1 Clinical Trial & Biomarker Matcher (6 tests)
# ---------------------------------------------------------------------------


@pytest.mark.tier2
@pytest.mark.offline
def test_t2_f02_01_trials_missing_required_tumor_exits_2(tmp_path: Path) -> None:
    res = run_neuro_suite(["trials"], cwd=tmp_path, env_overrides=offline_env())
    assert_clean_error(res, allowed_codes=(2,))
    assert "--tumor" in res.stderr


@pytest.mark.tier2
@pytest.mark.offline
@pytest.mark.parametrize("bad_limit", ["0", "51", "-3"])
def test_t2_f02_02_trials_invalid_limit_exits_2(tmp_path: Path, bad_limit: str) -> None:
    res = run_neuro_suite(
        ["trials", "--tumor", "glioma", "--limit", bad_limit],
        cwd=tmp_path,
        env_overrides=offline_env(),
    )
    assert_clean_error(res, allowed_codes=(2,))


@pytest.mark.tier2
@pytest.mark.offline
def test_t2_f02_03_trials_invalid_state_exits_2(tmp_path: Path) -> None:
    res = run_neuro_suite(
        ["trials", "--tumor", "glioma", "--state", "XX"],
        cwd=tmp_path,
        env_overrides=offline_env(),
    )
    assert_clean_error(res, allowed_codes=(2,))


@pytest.mark.tier2
@pytest.mark.live_api
def test_t2_f02_04_trials_zero_matches_clean_empty_envelope(tmp_path: Path) -> None:
    out_json = tmp_path / "empty_trials.json"
    res = run_neuro_suite(
        ["trials", "--tumor", "zzzznonexistent999", "--limit", "5", "--out-json", str(out_json)],
        cwd=tmp_path,
        timeout=60,
    )
    assert res.returncode == 0, res.stderr
    data = parse_json_output(res, out_json)
    assert_envelope(data)
    assert int(data["match_count"]) == 0
    assert data["trials"] == []


@pytest.mark.tier2
@pytest.mark.offline
def test_t2_f02_05_trials_invalid_phase_exits_2(tmp_path: Path) -> None:
    res = run_neuro_suite(
        ["trials", "--tumor", "glioma", "--phase", "PHASE99"],
        cwd=tmp_path,
        env_overrides=offline_env(),
    )
    assert_clean_error(res, allowed_codes=(2,))


@pytest.mark.tier2
@pytest.mark.offline
def test_t2_f02_06_trials_network_blocked_and_corrupt_cache(tmp_path: Path) -> None:
    r_net = run_neuro_suite(
        ["trials", "--tumor", "glioma"],
        cwd=tmp_path,
        env_overrides=offline_env(),
        timeout=30,
    )
    assert_clean_error(r_net, allowed_codes=(1,))

    corrupt_cache = tmp_path / "corrupt_trials.json"
    corrupt_cache.write_text("{not valid json", encoding="utf-8")
    r_corrupt = run_neuro_suite(
        ["trials", "--tumor", "glioma", "--cache", str(corrupt_cache)],
        cwd=tmp_path,
        env_overrides=offline_env(),
    )
    assert_clean_error(r_corrupt, allowed_codes=(1, 2))


# ---------------------------------------------------------------------------
# Feature 3: Build 4 Dossier Filter (6 tests)
# ---------------------------------------------------------------------------


@pytest.mark.tier2
@pytest.mark.offline
def test_t2_f03_01_dossier_invalid_region_exits_2(tmp_path: Path) -> None:
    res = run_neuro_suite(["dossier", "--region", "Atlantis"], cwd=tmp_path, env_overrides=offline_env())
    assert_clean_error(res, allowed_codes=(2,))


@pytest.mark.tier2
@pytest.mark.offline
def test_t2_f03_02_dossier_invalid_state_exits_2(tmp_path: Path) -> None:
    res = run_neuro_suite(["dossier", "--state", "ZZ"], cwd=tmp_path, env_overrides=offline_env())
    assert_clean_error(res, allowed_codes=(2,))


@pytest.mark.tier2
@pytest.mark.offline
def test_t2_f03_03_dossier_negative_min_sites_exits_2(tmp_path: Path) -> None:
    res = run_neuro_suite(["dossier", "--min-sites", "-1"], cwd=tmp_path, env_overrides=offline_env())
    assert_clean_error(res, allowed_codes=(2,))


@pytest.mark.tier2
@pytest.mark.offline
@pytest.mark.parametrize("bad_mpo", ["-0.1", "6.5"])
def test_t2_f03_04_dossier_out_of_range_min_mpo_exits_2(tmp_path: Path, bad_mpo: str) -> None:
    res = run_neuro_suite(["dossier", "--min-mpo", bad_mpo], cwd=tmp_path, env_overrides=offline_env())
    assert_clean_error(res, allowed_codes=(2,))


@pytest.mark.tier2
@pytest.mark.offline
def test_t2_f03_05_dossier_missing_or_corrupt_data_dir(tmp_path: Path) -> None:
    r_missing = run_neuro_suite(
        ["dossier", "--data-dir", str(tmp_path / "nonexistent_dossier_dir")],
        cwd=tmp_path,
        env_overrides=offline_env(),
    )
    assert_clean_error(r_missing, allowed_codes=(1, 2))

    bad_dir = tmp_path / "corrupt_dossier"
    bad_dir.mkdir()
    (bad_dir / "clinical_trials_live.json").write_text("{corrupt", encoding="utf-8")
    r_corrupt = run_neuro_suite(
        ["dossier", "--data-dir", str(bad_dir)],
        cwd=tmp_path,
        env_overrides=offline_env(),
    )
    assert_clean_error(r_corrupt, allowed_codes=(1, 2))


@pytest.mark.tier2
@pytest.mark.offline
def test_t2_f03_06_dossier_nonexistent_subtype_never_fabricates(tmp_path: Path) -> None:
    out_json = tmp_path / "empty_sub.json"
    res = run_neuro_suite(
        ["dossier", "--subtype", "zzzznosubtype999", "--out-json", str(out_json)],
        cwd=tmp_path,
        env_overrides=offline_env(),
    )
    assert "Traceback (most recent call last):" not in res.stderr
    assert_no_em_dash(res.stdout + "\n" + res.stderr)
    if res.returncode == 0:
        data = parse_json_output(res, out_json)
        assert_envelope(data)
        trials = data.get("trials") or data.get("matched_trials") or []
        assert len(trials) == 0
    else:
        assert_clean_error(res, allowed_codes=(2,))


# ---------------------------------------------------------------------------
# Feature 4: Build 5 FDA Clash Auditor (5 tests)
# ---------------------------------------------------------------------------


@pytest.mark.tier2
@pytest.mark.offline
def test_t2_f04_01_clash_audit_single_drug_exits_2(tmp_path: Path) -> None:
    res = run_neuro_suite(["clash-audit", "vorasidenib"], cwd=tmp_path, env_overrides=offline_env())
    assert_clean_error(res, allowed_codes=(2,))


@pytest.mark.tier2
@pytest.mark.offline
def test_t2_f04_02_clash_audit_duplicate_or_empty_drugs_exits_2(tmp_path: Path) -> None:
    r_dup = run_neuro_suite(
        ["clash-audit", "vorasidenib", "VORASIDENIB"],
        cwd=tmp_path,
        env_overrides=offline_env(),
    )
    assert_clean_error(r_dup, allowed_codes=(2,))

    r_empty = run_neuro_suite(["clash-audit", "", ""], cwd=tmp_path, env_overrides=offline_env())
    assert_clean_error(r_empty, allowed_codes=(2,))


@pytest.mark.tier2
@pytest.mark.live_api
def test_t2_f04_03_clash_audit_unknown_drug_graceful_partial_result(tmp_path: Path) -> None:
    out_json = tmp_path / "partial_clash.json"
    res = run_neuro_suite(
        ["clash-audit", "zzzznonexistentdrug999", "vorasidenib", "--out-json", str(out_json)],
        cwd=tmp_path,
        timeout=60,
    )
    assert res.returncode == 0, res.stderr
    data = parse_json_output(res, out_json)
    assert_envelope(data)
    profiles = {str(p.get("query", "")).lower(): p for p in data.get("drug_profiles", [])}
    assert profiles["zzzznonexistentdrug999"].get("fda_found") is False
    assert profiles["vorasidenib"].get("fda_found") is True


@pytest.mark.tier2
@pytest.mark.offline
def test_t2_f04_04_clash_audit_network_blocked_clean_error(tmp_path: Path) -> None:
    out_json = tmp_path / "blocked_clash.json"
    res = run_neuro_suite(
        ["clash-audit", "vorasidenib", "dexamethasone", "--out-json", str(out_json)],
        cwd=tmp_path,
        env_overrides=offline_env(),
        timeout=30,
    )
    assert "Traceback (most recent call last):" not in res.stderr
    assert_no_em_dash(res.stdout + "\n" + res.stderr)
    if res.returncode != 0:
        assert_clean_error(res, allowed_codes=(1,))
    else:
        data = parse_json_output(res, out_json)
        assert_envelope(data)
        profiles = data.get("drug_profiles", [])
        assert profiles and all(not p.get("fda_found") for p in profiles), (
            f"Expected all fda_found=False when network is blocked, got: {profiles}"
        )


@pytest.mark.tier2
@pytest.mark.offline
def test_t2_f04_05_fda_clash_shim_no_args_exits_2(tmp_path: Path) -> None:
    res = run_legacy_shim("fda_clash_auditor.py", [], cwd=tmp_path, env_overrides=offline_env())
    assert_clean_error(res, allowed_codes=(2,))


# ---------------------------------------------------------------------------
# Feature 5: Build 6 BBB Miner (5 tests)
# ---------------------------------------------------------------------------


@pytest.mark.tier2
@pytest.mark.offline
@pytest.mark.parametrize("bad_mpo", ["-0.1", "6.5"])
def test_t2_f05_01_bbb_miner_out_of_range_min_mpo_exits_2(tmp_path: Path, bad_mpo: str) -> None:
    res = run_neuro_suite(
        ["bbb-miner", "--min-mpo", bad_mpo],
        cwd=tmp_path,
        env_overrides=offline_env(),
    )
    assert_clean_error(res, allowed_codes=(2,))


@pytest.mark.tier2
@pytest.mark.offline
@pytest.mark.parametrize("bad_nm", ["0", "-5"])
def test_t2_f05_02_bbb_miner_nonpositive_max_nm_exits_2(tmp_path: Path, bad_nm: str) -> None:
    res = run_neuro_suite(
        ["bbb-miner", "--max-nm", bad_nm],
        cwd=tmp_path,
        env_overrides=offline_env(),
    )
    assert_clean_error(res, allowed_codes=(2,))


@pytest.mark.tier2
@pytest.mark.offline
def test_t2_f05_03_bbb_miner_negative_top_check_exits_2(tmp_path: Path) -> None:
    res = run_neuro_suite(
        ["bbb-miner", "--top-check", "-1"],
        cwd=tmp_path,
        env_overrides=offline_env(),
    )
    assert_clean_error(res, allowed_codes=(2,))


@pytest.mark.tier2
@pytest.mark.offline
def test_t2_f05_04_bbb_miner_unknown_target_gene_clean_error(tmp_path: Path) -> None:
    res = run_neuro_suite(
        ["bbb-miner", "--targets", "FAKEGENE99"],
        cwd=tmp_path,
        env_overrides=offline_env(),
    )
    assert_clean_error(res, allowed_codes=(1, 2))


@pytest.mark.tier2
@pytest.mark.offline
def test_t2_f05_05_bbb_miner_network_blocked_clean_error(tmp_path: Path) -> None:
    res = run_neuro_suite(
        ["bbb-miner", "--targets", "KDR"],
        cwd=tmp_path,
        env_overrides=offline_env(),
        timeout=30,
    )
    assert_clean_error(res, allowed_codes=(1,))


# ---------------------------------------------------------------------------
# Feature 6: Build 3 bio-bert Benchmark (5 tests)
# ---------------------------------------------------------------------------


@pytest.mark.tier2
@pytest.mark.offline
def test_t2_f06_01_biobert_invalid_mode_exits_2(tmp_path: Path) -> None:
    res = run_neuro_suite(
        ["biobert-bench", "--mode", "invalid_mode"],
        cwd=tmp_path,
        env_overrides=offline_env(),
    )
    assert_clean_error(res, allowed_codes=(2,))


@pytest.mark.tier2
@pytest.mark.offline
def test_t2_f06_02_biobert_invalid_seq_type_exits_2(tmp_path: Path) -> None:
    res = run_neuro_suite(
        ["biobert-bench", "--seq-type", "invalid_seq"],
        cwd=tmp_path,
        env_overrides=offline_env(),
    )
    assert_clean_error(res, allowed_codes=(2,))


@pytest.mark.tier2
@pytest.mark.live_api
def test_t2_f06_03_biobert_empty_or_unknown_genes(tmp_path: Path) -> None:
    r_empty = run_neuro_suite(
        ["biobert-bench", "--genes", "", "--cache-dir", str(tmp_path / "c1")],
        cwd=tmp_path,
        env_overrides=offline_env(),
    )
    assert_clean_error(r_empty, allowed_codes=(1, 2))

    r_fake = run_neuro_suite(
        ["biobert-bench", "--genes", "ZZZFAKEGENE999", "--cache-dir", str(tmp_path / "c2")],
        cwd=tmp_path,
        timeout=60,
    )
    assert_clean_error(r_fake, allowed_codes=(1, 2))


@pytest.mark.tier2
@pytest.mark.offline
def test_t2_f06_04_biobert_corrupt_cache_handled_cleanly(tmp_path: Path) -> None:
    bad_cache = tmp_path / "corrupt_biobert_cache"
    bad_cache.mkdir()
    (bad_cache / "IDH1.json").write_text("{bad json", encoding="utf-8")
    (bad_cache / "uniprot_IDH1.fasta").write_text("NOT_FASTA_DATA", encoding="utf-8")
    res = run_neuro_suite(
        ["biobert-bench", "--cache-dir", str(bad_cache), "--genes", "IDH1"],
        cwd=tmp_path,
        env_overrides=offline_env(),
        timeout=30,
    )
    assert_clean_error(res, allowed_codes=(1, 2))


@pytest.mark.tier2
@pytest.mark.offline
def test_t2_f06_05_biobert_network_blocked_empty_cache_exits_1(tmp_path: Path) -> None:
    empty_cache = tmp_path / "empty_bio_cache"
    empty_cache.mkdir()
    res = run_neuro_suite(
        ["biobert-bench", "--genes", "IDH1,IDH2", "--cache-dir", str(empty_cache)],
        cwd=tmp_path,
        env_overrides=offline_env(),
        timeout=30,
    )
    assert_clean_error(res, allowed_codes=(1,))


# ---------------------------------------------------------------------------
# Feature 7: Build 2 Privacy-First Timeline (6 tests)
# ---------------------------------------------------------------------------


@pytest.mark.tier2
@pytest.mark.offline
@pytest.mark.parametrize("bad_sev", ["-1", "11"])
def test_t2_f07_01_timeline_invalid_severity_exits_2(tmp_path: Path, bad_sev: str) -> None:
    db_path = tmp_path / "tl.sqlite"
    assert run_neuro_suite(["timeline", "init", "--db", str(db_path)], cwd=tmp_path, env_overrides=offline_env()).returncode == 0
    res = run_neuro_suite(
        [
            "timeline",
            "log-headache",
            "--db",
            str(db_path),
            "--timestamp",
            "2026-11-20T08:00:00Z",
            "--severity",
            bad_sev,
        ],
        cwd=tmp_path,
        env_overrides=offline_env(),
    )
    assert_clean_error(res, allowed_codes=(2,))


@pytest.mark.tier2
@pytest.mark.offline
def test_t2_f07_02_timeline_malformed_timestamp_exits_2(tmp_path: Path) -> None:
    db_path = tmp_path / "tl_ts.sqlite"
    assert run_neuro_suite(["timeline", "init", "--db", str(db_path)], cwd=tmp_path, env_overrides=offline_env()).returncode == 0
    res = run_neuro_suite(
        [
            "timeline",
            "log-headache",
            "--db",
            str(db_path),
            "--timestamp",
            "not-an-iso-date",
            "--severity",
            "5",
        ],
        cwd=tmp_path,
        env_overrides=offline_env(),
    )
    assert_clean_error(res, allowed_codes=(2,))


@pytest.mark.tier2
@pytest.mark.offline
def test_t2_f07_03_timeline_empty_drug_or_negative_taper_exits_2(tmp_path: Path) -> None:
    db_path = tmp_path / "tl_med.sqlite"
    assert run_neuro_suite(["timeline", "init", "--db", str(db_path)], cwd=tmp_path, env_overrides=offline_env()).returncode == 0

    r_empty = run_neuro_suite(
        [
            "timeline",
            "log-med",
            "--db",
            str(db_path),
            "--timestamp",
            "2026-11-20T08:00:00Z",
            "--drug",
            "",
            "--dose",
            "4 mg",
        ],
        cwd=tmp_path,
        env_overrides=offline_env(),
    )
    assert_clean_error(r_empty, allowed_codes=(2,))

    r_taper = run_neuro_suite(
        [
            "timeline",
            "log-med",
            "--db",
            str(db_path),
            "--timestamp",
            "2026-11-20T08:00:00Z",
            "--drug",
            "dexamethasone",
            "--dose",
            "4 mg",
            "--taper-day",
            "-1",
        ],
        cwd=tmp_path,
        env_overrides=offline_env(),
    )
    assert_clean_error(r_taper, allowed_codes=(2,))


@pytest.mark.tier2
@pytest.mark.offline
def test_t2_f07_04_timeline_import_corrupt_or_missing_json(tmp_path: Path) -> None:
    db_path = tmp_path / "tl_imp.sqlite"
    assert run_neuro_suite(["timeline", "init", "--db", str(db_path)], cwd=tmp_path, env_overrides=offline_env()).returncode == 0

    r_missing = run_neuro_suite(
        ["timeline", "import-json", "--db", str(db_path), "--input", str(tmp_path / "missing.json")],
        cwd=tmp_path,
        env_overrides=offline_env(),
    )
    assert_clean_error(r_missing, allowed_codes=(1, 2))

    bad_json = tmp_path / "corrupt.json"
    bad_json.write_text("{corrupt json", encoding="utf-8")
    r_bad = run_neuro_suite(
        ["timeline", "import-json", "--db", str(db_path), "--input", str(bad_json)],
        cwd=tmp_path,
        env_overrides=offline_env(),
    )
    assert_clean_error(r_bad, allowed_codes=(1, 2))


@pytest.mark.tier2
@pytest.mark.offline
def test_t2_f07_05_timeline_summary_invalid_days_or_corrupt_db(tmp_path: Path) -> None:
    db_path = tmp_path / "valid.sqlite"
    assert run_neuro_suite(["timeline", "init", "--db", str(db_path)], cwd=tmp_path, env_overrides=offline_env()).returncode == 0
    r_days = run_neuro_suite(
        ["timeline", "summary", "--db", str(db_path), "--days", "0"],
        cwd=tmp_path,
        env_overrides=offline_env(),
    )
    assert_clean_error(r_days, allowed_codes=(2,))

    corrupt_db = tmp_path / "corrupt.sqlite"
    corrupt_db.write_bytes(b"NOT_A_SQLITE_DATABASE_FILE")
    r_db = run_neuro_suite(
        ["timeline", "summary", "--db", str(corrupt_db), "--days", "30"],
        cwd=tmp_path,
        env_overrides=offline_env(),
    )
    assert_clean_error(r_db, allowed_codes=(1, 2))


@pytest.mark.tier2
@pytest.mark.offline
def test_t2_f07_06_timeline_export_pdf_empty_db_and_pii_label_guard(tmp_path: Path) -> None:
    db_path = tmp_path / "empty_tl.sqlite"
    assert run_neuro_suite(["timeline", "init", "--db", str(db_path)], cwd=tmp_path, env_overrides=offline_env()).returncode == 0

    pdf_empty = tmp_path / "empty.pdf"
    r_empty = run_neuro_suite(
        ["timeline", "export-pdf", "--db", str(db_path), "--out-pdf", str(pdf_empty), "--label", "DEMO_EMPTY"],
        cwd=tmp_path,
        env_overrides=offline_env(),
    )
    assert r_empty.returncode == 0, r_empty.stderr
    assert_1page_pdf(pdf_empty)

    pdf_pii = tmp_path / "pii_label.pdf"
    r_pii = run_neuro_suite(
        ["timeline", "export-pdf", "--db", str(db_path), "--out-pdf", str(pdf_pii), "--label", "bad@pii.email"],
        cwd=tmp_path,
        env_overrides=offline_env(),
    )
    assert "Traceback (most recent call last):" not in r_pii.stderr
    assert r_pii.returncode in (0, 2)
    if r_pii.returncode == 0:
        pdf_text = assert_1page_pdf(pdf_pii)
        assert_no_pii(pdf_text)
        assert "bad@pii.email" not in pdf_text
    else:
        assert_clean_error(r_pii, allowed_codes=(2,))


# ---------------------------------------------------------------------------
# Feature 8: Build 7 MRI Diff & Translator (6 tests)
# ---------------------------------------------------------------------------


@pytest.mark.tier2
@pytest.mark.offline
def test_t2_f08_01_mri_diff_missing_files_clean_error(tmp_path: Path) -> None:
    res = run_neuro_suite(
        ["mri-diff", "--baseline", "/nonexistent/a.nii.gz", "--followup", "/nonexistent/b.nii.gz"],
        cwd=tmp_path,
        env_overrides=offline_env(),
    )
    assert_clean_error(res, allowed_codes=(1, 2))


@pytest.mark.tier2
@pytest.mark.offline
def test_t2_f08_02_mri_diff_incomplete_or_missing_args_exits_2(
    tmp_path: Path, session_mri_cache: dict[str, Path]
) -> None:
    r_half = run_neuro_suite(
        ["mri-diff", "--baseline", str(session_mri_cache["baseline"])],
        cwd=tmp_path,
        env_overrides=offline_env(),
    )
    assert_clean_error(r_half, allowed_codes=(2,))

    r_none = run_neuro_suite(["mri-diff"], cwd=tmp_path, env_overrides=offline_env())
    assert_clean_error(r_none, allowed_codes=(2,))


@pytest.mark.tier2
@pytest.mark.offline
def test_t2_f08_03_mri_diff_corrupt_nifti_bytes_clean_error(tmp_path: Path) -> None:
    bad_a = tmp_path / "corrupt_a.nii.gz"
    bad_b = tmp_path / "corrupt_b.nii.gz"
    bad_a.write_bytes(os.urandom(256))
    bad_b.write_bytes(os.urandom(256))
    res = run_neuro_suite(
        ["mri-diff", "--baseline", str(bad_a), "--followup", str(bad_b)],
        cwd=tmp_path,
        env_overrides=offline_env(),
    )
    assert_clean_error(res, allowed_codes=(1, 2))


@pytest.mark.tier2
@pytest.mark.offline
def test_t2_f08_04_mri_diff_zero_variance_no_nan_or_zerodiv(
    tmp_path: Path, session_mri_cache: dict[str, Path]
) -> None:
    out_json = tmp_path / "zero_var.json"
    res = run_neuro_suite(
        [
            "mri-diff",
            "--baseline",
            str(session_mri_cache["zero_var"]),
            "--followup",
            str(session_mri_cache["zero_var"]),
            "--out-json",
            str(out_json),
        ],
        cwd=tmp_path,
        env_overrides=offline_env(),
    )
    assert "Traceback (most recent call last):" not in res.stderr
    assert_no_em_dash(res.stdout + "\n" + res.stderr)
    if res.returncode == 0:
        raw = out_json.read_text(encoding="utf-8")
        assert "NaN" not in raw and "Infinity" not in raw
        data = json.loads(raw)
        assert_envelope(data)
    else:
        assert_clean_error(res, allowed_codes=(1, 2))


@pytest.mark.tier2
@pytest.mark.offline
def test_t2_f08_05_mri_diff_invalid_dataset_and_threshold_exits_2(
    tmp_path: Path, session_mri_cache: dict[str, Path]
) -> None:
    r_ds = run_neuro_suite(
        ["mri-diff", "--fetch-public", "invalid-dataset-id"],
        cwd=tmp_path,
        env_overrides=offline_env(),
    )
    assert_clean_error(r_ds, allowed_codes=(2,))

    for bad_z in ("0", "-2"):
        r_z = run_neuro_suite(
            [
                "mri-diff",
                "--baseline",
                str(session_mri_cache["baseline"]),
                "--followup",
                str(session_mri_cache["followup"]),
                "--threshold-z",
                bad_z,
            ],
            cwd=tmp_path,
            env_overrides=offline_env(),
        )
        assert_clean_error(r_z, allowed_codes=(2,))


@pytest.mark.tier2
@pytest.mark.offline
def test_t2_f08_06_mri_diff_mismatched_voxel_grids_handled_cleanly(
    tmp_path: Path, session_mri_cache: dict[str, Path]
) -> None:
    out_json = tmp_path / "mismatch.json"
    out_png = tmp_path / "mismatch.png"
    res = run_neuro_suite(
        [
            "mri-diff",
            "--baseline",
            str(session_mri_cache["grid_64"]),
            "--followup",
            str(session_mri_cache["grid_32"]),
            "--out-json",
            str(out_json),
            "--out-png",
            str(out_png),
        ],
        cwd=tmp_path,
        env_overrides=offline_env(),
    )
    assert "Traceback (most recent call last):" not in res.stderr
    assert_no_em_dash(res.stdout + "\n" + res.stderr)
    if res.returncode == 0:
        data = parse_json_output(res, out_json)
        assert_envelope(data)
        assert_valid_png(out_png)
    else:
        assert_clean_error(res, allowed_codes=(1, 2))


# ---------------------------------------------------------------------------
# Feature 9: Build 8 Migraine Shield (5 tests)
# ---------------------------------------------------------------------------


@pytest.mark.tier2
@pytest.mark.offline
@pytest.mark.desktop_dry_run
@pytest.mark.parametrize("bad_vol", ["0.01", "1.5"])
def test_t2_f09_01_shield_out_of_range_max_vol_exits_2(tmp_path: Path, bad_vol: str) -> None:
    sf = tmp_path / "s.json"
    res = run_neuro_suite(
        ["shield", "--on", "--max-vol", bad_vol, "--dry-run", "--state-file", str(sf)],
        cwd=tmp_path,
        env_overrides=offline_env(),
    )
    assert_clean_error(res, allowed_codes=(2,))


@pytest.mark.tier2
@pytest.mark.offline
@pytest.mark.desktop_dry_run
def test_t2_f09_02_shield_invalid_level_exits_2(tmp_path: Path) -> None:
    sf = tmp_path / "s.json"
    res = run_neuro_suite(
        ["shield", "--on", "--level", "extreme", "--dry-run", "--state-file", str(sf)],
        cwd=tmp_path,
        env_overrides=offline_env(),
    )
    assert_clean_error(res, allowed_codes=(2,))


@pytest.mark.tier2
@pytest.mark.offline
@pytest.mark.desktop_dry_run
def test_t2_f09_03_shield_mutually_exclusive_and_missing_action_exits_2(tmp_path: Path) -> None:
    r_both = run_neuro_suite(
        ["shield", "--on", "--off", "--dry-run"],
        cwd=tmp_path,
        env_overrides=offline_env(),
    )
    assert_clean_error(r_both, allowed_codes=(2,))

    r_none = run_neuro_suite(["shield"], cwd=tmp_path, env_overrides=offline_env())
    assert_clean_error(r_none, allowed_codes=(2,))


@pytest.mark.tier2
@pytest.mark.offline
@pytest.mark.desktop_dry_run
def test_t2_f09_04_shield_gui_headless_clean_error(tmp_path: Path) -> None:
    before = snapshot_live_desktop()
    env: dict[str, str | None] = dict(offline_env())
    env["DISPLAY"] = ""
    env["WAYLAND_DISPLAY"] = ""
    env["QT_QPA_PLATFORM"] = None
    res = run_neuro_suite(
        ["shield", "--gui", "--state-file", str(tmp_path / "gui_state.json")],
        cwd=tmp_path,
        env_overrides=env,
        timeout=15,
    )
    assert_clean_error(res, allowed_codes=(1, 2))
    assert_desktop_unchanged(before)


@pytest.mark.tier2
@pytest.mark.offline
@pytest.mark.desktop_dry_run
def test_t2_f09_05_shield_corrupt_state_and_missing_pid(tmp_path: Path) -> None:
    before = snapshot_live_desktop()
    corrupt_sf = tmp_path / "corrupt_state.json"
    corrupt_sf.write_text("{bad json", encoding="utf-8")
    r_state = run_neuro_suite(
        ["shield", "--status", "--dry-run", "--state-file", str(corrupt_sf)],
        cwd=tmp_path,
        env_overrides=offline_env(),
    )
    assert_clean_error(r_state, allowed_codes=(1, 2))

    missing_pf = tmp_path / "nonexistent.pid"
    missing_sf = tmp_path / "missing_pid_state.json"
    r_pid = run_neuro_suite(
        [
            "shield",
            "--stop-daemon",
            "--dry-run",
            "--state-file",
            str(missing_sf),
            "--pid-file",
            str(missing_pf),
        ],
        cwd=tmp_path,
        env_overrides=offline_env(),
    )
    assert r_pid.returncode in (0, 1)
    assert "Traceback (most recent call last):" not in r_pid.stderr
    assert_no_em_dash(r_pid.stdout + "\n" + r_pid.stderr)
    assert_desktop_unchanged(before)


# ---------------------------------------------------------------------------
# Feature 10: Hygiene, R3 Isolation & Framing Boundaries (5 tests)
# ---------------------------------------------------------------------------


@pytest.mark.tier2
@pytest.mark.offline
def test_t2_f10_01_negative_em_dash_detector_catches_violation() -> None:
    tainted_md = "Research report " + chr(0x2014) + " synthetic injected em dash"
    with pytest.raises(AssertionError):
        assert_no_em_dash(tainted_md, context="negative probe")


@pytest.mark.tier2
@pytest.mark.offline
def test_t2_f10_02_negative_pii_and_sentience_detectors_catch_violations() -> None:
    with pytest.raises(AssertionError):
        assert_no_pii("Synthetic SSN 123-45-6789")
    with pytest.raises(AssertionError):
        assert_no_sentience("I am sentient and I feel emotions.")


@pytest.mark.tier2
@pytest.mark.offline
def test_t2_f10_03_zero_cloud_builds_succeed_under_proxy_trap(
    tmp_path: Path, session_mri_cache: dict[str, Path]
) -> None:
    db_path = tmp_path / "airgap.sqlite"
    assert run_neuro_suite(["timeline", "init", "--db", str(db_path)], cwd=tmp_path, env_overrides=offline_env()).returncode == 0
    assert run_neuro_suite(
        ["timeline", "import-json", "--db", str(db_path), "--input", str(TIMELINE_DEMO_E2E)],
        cwd=tmp_path,
        env_overrides=offline_env(),
    ).returncode == 0
    pdf_path = tmp_path / "airgap.pdf"
    assert run_neuro_suite(
        ["timeline", "export-pdf", "--db", str(db_path), "--out-pdf", str(pdf_path), "--label", "DEMO_CASE_01"],
        cwd=tmp_path,
        env_overrides=offline_env(),
    ).returncode == 0
    assert_1page_pdf(pdf_path)

    mri_json = tmp_path / "airgap_mri.json"
    mri_png = tmp_path / "airgap_mri.png"
    r_mri = run_neuro_suite(
        [
            "mri-diff",
            "--baseline",
            str(session_mri_cache["baseline"]),
            "--followup",
            str(session_mri_cache["followup"]),
            "--out-json",
            str(mri_json),
            "--out-png",
            str(mri_png),
        ],
        cwd=tmp_path,
        env_overrides=offline_env(),
    )
    assert r_mri.returncode == 0, r_mri.stderr
    assert_envelope(parse_json_output(r_mri, mri_json))
    assert_valid_png(mri_png)


@pytest.mark.tier2
@pytest.mark.offline
def test_t2_f10_04_r3_stat_only_non_access_boundary(tmp_path: Path) -> None:
    sealed_dir = Path("/home/cowboy/.gemini/antigravity-cli/brain/db7253a0-be67-4b37-9657-d0490f0a4425/scratch") / ("zoe" + "_docs")
    mtime_before = os.stat(sealed_dir).st_mtime_ns if sealed_dir.exists() else None

    res = run_neuro_suite(["info", "--json"], cwd=tmp_path, env_overrides=offline_env())
    assert res.returncode == 0, res.stderr
    data = parse_json_output(res)
    raw = json.dumps(data)
    assert ("zoe" + "_docs") not in raw
    assert ("SHA256SUMS" + ".orbit") not in raw

    if mtime_before is not None:
        mtime_after = os.stat(sealed_dir).st_mtime_ns
        assert mtime_after == mtime_before


@pytest.mark.tier2
@pytest.mark.offline
def test_t2_f10_05_envelope_compliance_and_negative_mutation_check(
    tmp_path: Path, session_mri_cache: dict[str, Path]
) -> None:
    r_info = run_neuro_suite(["info", "--json"], cwd=tmp_path, env_overrides=offline_env())
    assert r_info.returncode == 0, r_info.stderr
    valid_env = parse_json_output(r_info)
    assert_envelope(valid_env)

    missing_disc = dict(valid_env)
    missing_disc.pop("disclaimer", None)
    with pytest.raises(AssertionError):
        assert_envelope(missing_disc)

    bad_adv = dict(valid_env)
    bad_adv["advisory_only"] = False
    with pytest.raises(AssertionError):
        assert_envelope(bad_adv)

    mri_json = tmp_path / "env_mri.json"
    r_mri = run_neuro_suite(
        [
            "mri-diff",
            "--baseline",
            str(session_mri_cache["baseline"]),
            "--followup",
            str(session_mri_cache["followup"]),
            "--out-json",
            str(mri_json),
        ],
        cwd=tmp_path,
        env_overrides=offline_env(),
    )
    assert r_mri.returncode == 0, r_mri.stderr
    assert_envelope(parse_json_output(r_mri, mri_json))
