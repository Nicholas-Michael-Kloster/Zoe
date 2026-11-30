"""Tier 1: Opaque-box feature coverage tests (52 tests across Features 1-10)."""

from __future__ import annotations

import json
import re
import sqlite3
import subprocess
import sys
import time
from pathlib import Path
from typing import Any

import pytest

from .conftest import (
    ALL_10_SUBCOMMANDS,
    BUILD_8_SUBCOMMANDS,
    DOSSIER_DIR,
    OUTER_8_SISTERS,
    REAL_TOOLS_DIR,
    TIMELINE_DEMO_E2E,
    _base_env,
    assert_1page_pdf,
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
    terminate_pid_if_alive,
)

MIDWEST_STATES = {
    "Missouri", "MO", "Minnesota", "MN", "Illinois", "IL", "Ohio", "OH",
    "Michigan", "MI", "Wisconsin", "WI", "Indiana", "IN", "Iowa", "IA",
    "Kansas", "KS", "Nebraska", "NE", "North Dakota", "ND", "South Dakota", "SD",
}


def _populate_demo_db(tmp_path: Path) -> Path:
    db_path = tmp_path / "diary.sqlite"
    r1 = run_neuro_suite(["timeline", "init", "--db", str(db_path)], cwd=tmp_path, env_overrides=offline_env())
    assert r1.returncode == 0, r1.stderr
    r2 = run_neuro_suite(
        ["timeline", "import-json", "--db", str(db_path), "--input", str(TIMELINE_DEMO_E2E)],
        cwd=tmp_path,
        env_overrides=offline_env(),
    )
    assert r2.returncode == 0, r2.stderr
    return db_path


# ---------------------------------------------------------------------------
# Feature 1: Unified CLI & Core Infrastructure (6 tests)
# ---------------------------------------------------------------------------


@pytest.mark.tier1
@pytest.mark.offline
def test_t1_f01_01_cli_help_and_subcommands(tmp_path: Path) -> None:
    res_mod = run_neuro_suite(["--help"], cwd=tmp_path, env_overrides=offline_env())
    assert res_mod.returncode == 0, res_mod.stderr
    assert_no_em_dash(res_mod.stdout + res_mod.stderr)
    for sub in ALL_10_SUBCOMMANDS:
        assert sub in res_mod.stdout, f"Subcommand {sub!r} missing from --help"

    res_bin = run_neuro_suite(["--help"], cwd=tmp_path, env_overrides=offline_env(), use_console_script=True)
    assert res_bin.returncode == 0, res_bin.stderr
    assert_no_em_dash(res_bin.stdout + res_bin.stderr)
    for sub in ALL_10_SUBCOMMANDS:
        assert sub in res_bin.stdout, f"Subcommand {sub!r} missing from neuro-suite --help"


@pytest.mark.tier1
@pytest.mark.offline
def test_t1_f01_02_info_json_envelope_and_sisters_mapping(tmp_path: Path) -> None:
    res = run_neuro_suite(["info", "--json"], cwd=tmp_path, env_overrides=offline_env())
    assert res.returncode == 0, res.stderr
    data = parse_json_output(res)
    assert_envelope(data)
    raw = json.dumps(data)
    assert "Zoe" in raw
    for sister in OUTER_8_SISTERS:
        assert sister in raw, f"Expected sister {sister!r} in info --json"


@pytest.mark.tier1
@pytest.mark.offline
def test_t1_f01_03_info_human_text_mode(tmp_path: Path) -> None:
    res = run_neuro_suite(["info"], cwd=tmp_path, env_overrides=offline_env())
    assert res.returncode == 0, res.stderr
    assert_no_em_dash(res.stdout + res.stderr)
    assert_no_sentience(res.stdout)
    assert "not medical advice" in res.stdout.lower()
    for sub in BUILD_8_SUBCOMMANDS:
        assert sub in res.stdout, f"Build subcommand {sub!r} missing from info text output"


@pytest.mark.tier1
@pytest.mark.offline
def test_t1_f01_04_doctor_json_local_probes(tmp_path: Path) -> None:
    res = run_neuro_suite(["doctor", "--json"], cwd=tmp_path, env_overrides=offline_env())
    assert res.returncode == 0, res.stderr
    data = parse_json_output(res)
    assert_envelope(data)
    raw = json.dumps(data).lower()
    for token in ("python", "bio_bert", "pdf", "wpctl", "gsettings", "matplotlib", "numpy", "scipy"):
        assert token in raw or token.replace("_", "-") in raw, f"Doctor missing probe for {token!r}"


@pytest.mark.tier1
@pytest.mark.live_api
def test_t1_f01_05_doctor_json_ping_apis(tmp_path: Path) -> None:
    res = run_neuro_suite(["doctor", "--json", "--ping-apis"], cwd=tmp_path, timeout=60)
    assert res.returncode == 0, res.stderr
    data = parse_json_output(res)
    assert_envelope(data)
    raw = json.dumps(data).lower()
    for api_name in ("clinicaltrials", "chembl", "openfda", "uniprot"):
        assert api_name in raw, f"API reachability probe missing {api_name!r}"
    assert "ncbi" in raw or "rxnorm" in raw, "API reachability probe missing NCBI/RxNorm endpoint"


@pytest.mark.tier1
@pytest.mark.offline
def test_t1_f01_06_all_8_build_subcommands_help(tmp_path: Path) -> None:
    for sub in BUILD_8_SUBCOMMANDS:
        res = run_neuro_suite([sub, "--help"], cwd=tmp_path, env_overrides=offline_env())
        assert res.returncode == 0, f"{sub} --help failed: {res.stderr}"
        assert res.stdout.strip(), f"{sub} --help produced empty stdout"
        assert "Traceback (most recent call last):" not in res.stderr
        assert_no_em_dash(res.stdout + res.stderr, context=f"{sub} --help")


# ---------------------------------------------------------------------------
# Feature 2: Build 1 (Gemma 0,-1) Clinical Trial & Biomarker Matcher (5 tests)
# ---------------------------------------------------------------------------


@pytest.mark.tier1
@pytest.mark.live_api
def test_t1_f02_01_trials_meningioma_live_json_and_md(tmp_path: Path) -> None:
    out_json = tmp_path / "trials.json"
    out_md = tmp_path / "trials.md"
    res = run_neuro_suite(
        ["trials", "--tumor", "meningioma", "--limit", "5", "--out-json", str(out_json), "--out-md", str(out_md)],
        cwd=tmp_path,
        timeout=60,
    )
    assert res.returncode == 0, res.stderr
    data = parse_json_output(res, out_json)
    assert_envelope(data)
    assert data.get("match_count", 0) >= 1
    trials = data.get("trials", [])
    assert 1 <= len(trials) <= 5
    for tr in trials:
        assert re.match(r"^NCT\d{8}$", tr["nct_id"])
        assert tr.get("status") == "RECRUITING"
        assert tr.get("us_site_count", 0) >= 1
    assert out_md.exists() and out_md.read_text(encoding="utf-8").strip()
    assert_no_em_dash(out_md.read_text(encoding="utf-8"), context="trials.md")


@pytest.mark.tier1
@pytest.mark.live_api
def test_t1_f02_02_trials_glioma_idh1_phase2_pagination_fix(tmp_path: Path) -> None:
    out_json = tmp_path / "trials_p2.json"
    res = run_neuro_suite(
        ["trials", "--tumor", "glioma", "--marker", "IDH1", "--phase", "PHASE2", "--limit", "5", "--out-json", str(out_json)],
        cwd=tmp_path,
        timeout=60,
    )
    assert res.returncode == 0, res.stderr
    data = parse_json_output(res, out_json)
    assert_envelope(data)
    trials = data.get("trials", [])
    assert len(trials) >= 1, "Expected PHASE2 IDH1 glioma trials after pagination/API filter fix"
    for tr in trials:
        assert "PHASE2" in tr.get("phases", [])


@pytest.mark.tier1
@pytest.mark.live_api
def test_t1_f02_03_trials_state_normalization_mo(tmp_path: Path) -> None:
    out_json = tmp_path / "trials_mo.json"
    res = run_neuro_suite(
        ["trials", "--tumor", "meningioma", "--state", "MO", "--limit", "5", "--out-json", str(out_json)],
        cwd=tmp_path,
        timeout=60,
    )
    assert res.returncode == 0, res.stderr
    data = parse_json_output(res, out_json)
    assert_envelope(data)
    assert data.get("query", {}).get("state") == "Missouri"
    for tr in data.get("trials", []):
        sites_joined = " | ".join(tr.get("matching_sites", []))
        assert "Missouri" in sites_joined


@pytest.mark.tier1
@pytest.mark.offline
def test_t1_f02_04_trials_offline_cache_and_1page_pdf(tmp_path: Path) -> None:
    out_json = tmp_path / "trials_cached.json"
    out_pdf = tmp_path / "trials_brief.pdf"
    cache_path = DOSSIER_DIR / "clinical_trials_live.json"
    res = run_neuro_suite(
        [
            "trials",
            "--tumor",
            "glioma",
            "--cache",
            str(cache_path),
            "--limit",
            "5",
            "--out-json",
            str(out_json),
            "--out-pdf",
            str(out_pdf),
        ],
        cwd=tmp_path,
        env_overrides=offline_env(),
    )
    assert res.returncode == 0, res.stderr
    data = parse_json_output(res, out_json)
    assert_envelope(data)
    assert data.get("match_count", 0) >= 1
    pdf_text = assert_1page_pdf(out_pdf)
    assert "NCT" in pdf_text


@pytest.mark.tier1
@pytest.mark.live_api
def test_t1_f02_05_find_trials_standalone_shim(tmp_path: Path) -> None:
    out_json = tmp_path / "shim_trials.json"
    out_md = tmp_path / "shim_trials.md"
    res = run_legacy_shim(
        "find_trials.py",
        ["--tumor", "glioblastoma", "--limit", "3", "--out-json", str(out_json), "--out-md", str(out_md)],
        cwd=tmp_path,
        timeout=60,
    )
    assert res.returncode == 0, res.stderr
    data = parse_json_output(res, out_json)
    assert_envelope(data)
    assert len(data.get("trials", [])) <= 3
    assert out_md.exists() and out_md.read_text(encoding="utf-8").strip()
    assert_no_em_dash(out_md.read_text(encoding="utf-8"))


# ---------------------------------------------------------------------------
# Feature 3: Build 4 (Tosi 1,-1) Filter Live Dossier (5 tests)
# ---------------------------------------------------------------------------


@pytest.mark.tier1
@pytest.mark.offline
def test_t1_f03_01_dossier_subtype_meningioma(tmp_path: Path) -> None:
    out_json = tmp_path / "dos_men.json"
    out_md = tmp_path / "dos_men.md"
    res = run_neuro_suite(
        ["dossier", "--subtype", "meningioma", "--out-json", str(out_json), "--out-md", str(out_md)],
        cwd=tmp_path,
        env_overrides=offline_env(),
    )
    assert res.returncode == 0, res.stderr
    data = parse_json_output(res, out_json)
    assert_envelope(data)
    raw = json.dumps(data).lower()
    assert "meningioma" in raw
    assert out_md.exists() and out_md.read_text(encoding="utf-8").strip()
    assert_no_em_dash(out_md.read_text(encoding="utf-8"))


@pytest.mark.tier1
@pytest.mark.offline
def test_t1_f03_02_dossier_idh_glioma_and_gene_idh1(tmp_path: Path) -> None:
    out_json = tmp_path / "dos_idh.json"
    res = run_neuro_suite(
        ["dossier", "--subtype", "idh_glioma", "--gene", "IDH1", "--out-json", str(out_json)],
        cwd=tmp_path,
        env_overrides=offline_env(),
    )
    assert res.returncode == 0, res.stderr
    data = parse_json_output(res, out_json)
    assert_envelope(data)
    raw = json.dumps(data)
    assert "IDH1" in raw
    assert "O75874" in raw or "NCT" in raw


@pytest.mark.tier1
@pytest.mark.offline
def test_t1_f03_03_dossier_region_midwest_min_sites(tmp_path: Path) -> None:
    out_json = tmp_path / "dos_midwest.json"
    res = run_neuro_suite(
        ["dossier", "--region", "Midwest", "--min-sites", "1", "--out-json", str(out_json)],
        cwd=tmp_path,
        env_overrides=offline_env(),
    )
    assert res.returncode == 0, res.stderr
    data = parse_json_output(res, out_json)
    assert_envelope(data)
    trials = data.get("trials") or data.get("matched_trials") or []
    assert len(trials) >= 1
    for tr in trials:
        assert tr.get("us_site_count", tr.get("us_sites", 0)) >= 1
        states = set(tr.get("us_states_sample", [])) | set(tr.get("us_states", []))
        if states:
            assert states & MIDWEST_STATES


@pytest.mark.tier1
@pytest.mark.offline
def test_t1_f03_04_dossier_state_california_min_mpo(tmp_path: Path) -> None:
    out_json = tmp_path / "dos_ca.json"
    res = run_neuro_suite(
        ["dossier", "--state", "California", "--min-mpo", "4.0", "--out-json", str(out_json)],
        cwd=tmp_path,
        env_overrides=offline_env(),
    )
    assert res.returncode == 0, res.stderr
    data = parse_json_output(res, out_json)
    assert_envelope(data)
    drugs = data.get("drugs") or data.get("matched_drugs") or []
    assert len(drugs) >= 1
    for drug in drugs:
        assert float(drug["cns_mpo"]) >= 4.0


@pytest.mark.tier1
@pytest.mark.offline
def test_t1_f03_05_dossier_explicit_data_dir_and_out_dir(tmp_path: Path) -> None:
    out_dir = tmp_path / "dossier_out"
    res = run_neuro_suite(
        [
            "dossier",
            "--data-dir",
            str(DOSSIER_DIR),
            "--subtype",
            "edema_headache",
            "--out-dir",
            str(out_dir),
        ],
        cwd=tmp_path,
        env_overrides=offline_env(),
    )
    assert res.returncode == 0, res.stderr
    json_files = list(out_dir.glob("*.json"))
    md_files = list(out_dir.glob("*.md"))
    assert json_files, f"Expected JSON output inside {out_dir}"
    assert md_files, f"Expected MD output inside {out_dir}"
    data = json.loads(json_files[0].read_text(encoding="utf-8"))
    assert_envelope(data)
    assert_no_em_dash(md_files[0].read_text(encoding="utf-8"))


# ---------------------------------------------------------------------------
# Feature 4: Build 5 (Mono 2,-1) FDA Polypharmacy & Seizure Clash Auditor (5 tests)
# ---------------------------------------------------------------------------


@pytest.mark.tier1
@pytest.mark.live_api
def test_t1_f04_01_clash_audit_vorasidenib_dexamethasone_rimegepant(tmp_path: Path) -> None:
    out_json = tmp_path / "clash.json"
    out_md = tmp_path / "clash.md"
    res = run_neuro_suite(
        [
            "clash-audit",
            "vorasidenib",
            "dexamethasone",
            "rimegepant",
            "--out-json",
            str(out_json),
            "--out-md",
            str(out_md),
        ],
        cwd=tmp_path,
        timeout=60,
    )
    assert res.returncode == 0, res.stderr
    data = parse_json_output(res, out_json)
    assert_envelope(data)
    profiles = data.get("drug_profiles", [])
    assert len(profiles) == 3
    vora = next(p for p in profiles if "vorasidenib" in str(p.get("query", "")).lower())
    assert vora.get("fda_set_id")
    mpo = vora.get("chembl", {}).get("cns_mpo")
    if mpo is not None:
        assert 2.5 <= float(mpo) <= 4.5
    assert len(data.get("pairwise_clashes", [])) >= 1
    assert out_md.exists() and out_md.read_text(encoding="utf-8").strip()
    assert_no_em_dash(out_md.read_text(encoding="utf-8"))


@pytest.mark.tier1
@pytest.mark.live_api
def test_t1_f04_02_clash_audit_carbamazepine_rimegepant_dailymed(tmp_path: Path) -> None:
    out_json = tmp_path / "clash_dm.json"
    res = run_neuro_suite(
        ["clash-audit", "carbamazepine", "rimegepant", "--use-dailymed", "--out-json", str(out_json)],
        cwd=tmp_path,
        timeout=60,
    )
    assert res.returncode == 0, res.stderr
    data = parse_json_output(res, out_json)
    assert_envelope(data)
    clashes = data.get("pairwise_clashes", [])
    assert clashes, "Expected CYP3A4 inducer/substrate clash between carbamazepine and rimegepant"
    assert any("HIGH" in str(c.get("severity", "")).upper() for c in clashes)


@pytest.mark.tier1
@pytest.mark.live_api
def test_t1_f04_03_clash_audit_rxnorm_levetiracetam_topiramate(tmp_path: Path) -> None:
    out_json = tmp_path / "clash_rx.json"
    res = run_neuro_suite(
        ["clash-audit", "levetiracetam", "topiramate", "--use-rxnorm", "--out-json", str(out_json)],
        cwd=tmp_path,
        timeout=60,
    )
    assert res.returncode == 0, res.stderr
    data = parse_json_output(res, out_json)
    assert_envelope(data)
    raw = json.dumps(data)
    assert "rxcui" in raw.lower()
    assert len(data.get("drug_profiles", [])) == 2


@pytest.mark.tier1
@pytest.mark.live_api
def test_t1_f04_04_clash_audit_sumatriptan_ibuprofen_dexamethasone(tmp_path: Path) -> None:
    out_json = tmp_path / "clash_gi.json"
    res = run_neuro_suite(
        ["clash-audit", "sumatriptan", "ibuprofen", "dexamethasone", "--out-json", str(out_json)],
        cwd=tmp_path,
        timeout=60,
    )
    assert res.returncode == 0, res.stderr
    data = parse_json_output(res, out_json)
    assert_envelope(data)
    raw = json.dumps(data).lower()
    assert any(k in raw for k in ("ulcer", "bleed", "gastrointestinal", "gi"))


@pytest.mark.tier1
@pytest.mark.live_api
def test_t1_f04_05_fda_clash_auditor_standalone_shim(tmp_path: Path) -> None:
    out_json = tmp_path / "shim_clash.json"
    out_md = tmp_path / "shim_clash.md"
    res = run_legacy_shim(
        "fda_clash_auditor.py",
        ["vorasidenib", "carbamazepine", "--out-json", str(out_json), "--out-md", str(out_md)],
        cwd=tmp_path,
        timeout=60,
    )
    assert res.returncode == 0, res.stderr
    data = parse_json_output(res, out_json)
    assert_envelope(data)
    assert len(data.get("pairwise_clashes", [])) >= 1
    md_text = out_md.read_text(encoding="utf-8")
    assert "set_id" in md_text.lower() or "set id" in md_text.lower() or "fda" in md_text.lower()
    assert_no_em_dash(md_text)


# ---------------------------------------------------------------------------
# Feature 5: Build 6 (Flora -2,1) FDA-Approved Drug-Repurposing & BBB Miner (5 tests)
# ---------------------------------------------------------------------------


@pytest.mark.tier1
@pytest.mark.live_api
@pytest.mark.slow
def test_t1_f05_01_bbb_miner_kdr_egfr(tmp_path: Path) -> None:
    out_json = tmp_path / "bbb.json"
    out_md = tmp_path / "bbb.md"
    res = run_neuro_suite(
        [
            "bbb-miner",
            "--targets",
            "KDR,EGFR",
            "--min-mpo",
            "4.0",
            "--max-nm",
            "500",
            "--top-check",
            "3",
            "--out-json",
            str(out_json),
            "--out-md",
            str(out_md),
        ],
        cwd=tmp_path,
        timeout=180,
    )
    assert res.returncode == 0, res.stderr
    data = parse_json_output(res, out_json)
    assert_envelope(data)
    assert float(data["min_mpo"]) == 4.0
    assert float(data["max_nm"]) == 500.0
    hits = data.get("hits", [])
    assert len(hits) >= 1
    for h in hits:
        assert float(h["cns_mpo"]) >= 4.0
        assert float(h["median_nm"]) <= 500.0
        assert h["target_gene"] in {"KDR", "EGFR"}
    assert out_md.exists()
    assert_no_em_dash(out_md.read_text(encoding="utf-8"))


@pytest.mark.tier1
@pytest.mark.live_api
@pytest.mark.slow
def test_t1_f05_02_bbb_miner_smo_akt1_stricter_bounds(tmp_path: Path) -> None:
    out_json = tmp_path / "bbb_smo.json"
    res = run_neuro_suite(
        [
            "bbb-miner",
            "--targets",
            "SMO,AKT1",
            "--min-mpo",
            "4.5",
            "--max-nm",
            "250",
            "--top-check",
            "2",
            "--out-json",
            str(out_json),
        ],
        cwd=tmp_path,
        timeout=180,
    )
    assert res.returncode == 0, res.stderr
    data = parse_json_output(res, out_json)
    assert_envelope(data)
    valid_statuses = {"VALIDATED_IN_BRAIN_TRIALS", "OVERLOOKED_REPURPOSING_CANDIDATE", "CHECK_FAILED"}
    for h in data.get("hits", []):
        assert float(h["cns_mpo"]) >= 4.5
        assert float(h["median_nm"]) <= 250.0
        if h.get("clinical_trial_check"):
            assert h["clinical_trial_check"].get("repurposing_status") in valid_statuses


@pytest.mark.tier1
@pytest.mark.live_api
@pytest.mark.slow
def test_t1_f05_03_bbb_miner_calcrl_trpv1_top_check_zero(tmp_path: Path) -> None:
    out_json = tmp_path / "bbb_zero_check.json"
    res = run_neuro_suite(
        [
            "bbb-miner",
            "--targets",
            "CALCRL,TRPV1",
            "--min-mpo",
            "4.0",
            "--max-nm",
            "500",
            "--top-check",
            "0",
            "--out-json",
            str(out_json),
        ],
        cwd=tmp_path,
        timeout=180,
    )
    assert res.returncode == 0, res.stderr
    data = parse_json_output(res, out_json)
    assert_envelope(data)
    assert int(data["approved_bbb_pool_size"]) > 100
    for h in data.get("hits", []):
        assert not h.get("clinical_trial_check")


@pytest.mark.tier1
@pytest.mark.live_api
@pytest.mark.slow
def test_t1_f05_04_bbb_miner_ranking_order(tmp_path: Path) -> None:
    out_json = tmp_path / "bbb_rank.json"
    res = run_neuro_suite(
        [
            "bbb-miner",
            "--targets",
            "PTK2,AURKA,SSTR2",
            "--min-mpo",
            "3.5",
            "--max-nm",
            "500",
            "--top-check",
            "1",
            "--out-json",
            str(out_json),
        ],
        cwd=tmp_path,
        timeout=180,
    )
    assert res.returncode == 0, res.stderr
    data = parse_json_output(res, out_json)
    assert_envelope(data)
    hits = data.get("hits", [])
    keys = [(float(h["median_nm"]), -float(h["cns_mpo"])) for h in hits]
    assert keys == sorted(keys), "Hits must be sorted ascending by median_nm (tie-broken by -cns_mpo)"


@pytest.mark.tier1
@pytest.mark.live_api
@pytest.mark.slow
def test_t1_f05_05_flora_bbb_standalone_shim(tmp_path: Path) -> None:
    out_json = tmp_path / "shim_bbb.json"
    out_md = tmp_path / "shim_bbb.md"
    res = run_legacy_shim(
        "flora_bbb_drug_miner.py",
        [
            "--targets",
            "KDR",
            "--min-mpo",
            "4.0",
            "--max-nm",
            "100",
            "--top-check",
            "2",
            "--out-json",
            str(out_json),
            "--out-md",
            str(out_md),
        ],
        cwd=tmp_path,
        timeout=180,
    )
    assert res.returncode == 0, res.stderr
    data = parse_json_output(res, out_json)
    assert_envelope(data)
    assert int(data["approved_bbb_pool_size"]) > 100
    hits = data.get("hits", [])
    assert len(hits) >= 1
    for h in hits:
        assert float(h["cns_mpo"]) >= 4.0
        assert float(h["median_nm"]) <= 100.0
    assert out_md.exists() and out_md.read_text(encoding="utf-8").strip()
    assert_no_em_dash(out_md.read_text(encoding="utf-8"))


# ---------------------------------------------------------------------------
# Feature 6: Build 3 (Sage -1,1) bio-bert UniProt/ClinVar Benchmarks (5 tests)
# ---------------------------------------------------------------------------


@pytest.mark.tier1
@pytest.mark.live_api
def test_t1_f06_01_biobert_bench_protein_jaccard_and_clinvar(
    tmp_path: Path, session_biobert_cache: Path
) -> None:
    out_json = tmp_path / "biobert.json"
    out_md = tmp_path / "biobert.md"
    res = run_neuro_suite(
        [
            "biobert-bench",
            "--genes",
            "IDH1,IDH2,BRAF,RAF1",
            "--mode",
            "jaccard",
            "--seq-type",
            "protein",
            "--cache-dir",
            str(session_biobert_cache),
            "--out-json",
            str(out_json),
            "--out-md",
            str(out_md),
        ],
        cwd=tmp_path,
        timeout=90,
    )
    assert res.returncode == 0, res.stderr
    data = parse_json_output(res, out_json)
    assert_envelope(data)
    raw = json.dumps(data)
    assert "IDH1" in raw and "IDH2" in raw and "BRAF" in raw and "RAF1" in raw
    for metric in ("precision", "recall", "f1", "roc_auc", "pr_auc"):
        assert metric in raw.lower(), f"Missing benchmark metric {metric!r}"
    assert out_md.exists() and out_md.read_text(encoding="utf-8").strip()
    assert_no_em_dash(out_md.read_text(encoding="utf-8"))


@pytest.mark.tier1
@pytest.mark.live_api
def test_t1_f06_02_biobert_bench_egfr_nf2_with_cache(
    tmp_path: Path, session_biobert_cache: Path
) -> None:
    out_json = tmp_path / "biobert_egfr.json"
    res = run_neuro_suite(
        [
            "biobert-bench",
            "--genes",
            "EGFR,NF2",
            "--mode",
            "jaccard",
            "--seq-type",
            "protein",
            "--cache-dir",
            str(session_biobert_cache),
            "--out-json",
            str(out_json),
        ],
        cwd=tmp_path,
        timeout=90,
    )
    assert res.returncode == 0, res.stderr
    data = parse_json_output(res, out_json)
    assert_envelope(data)
    raw = json.dumps(data).lower()
    assert "pathogenic" in raw and "benign" in raw


@pytest.mark.tier1
@pytest.mark.live_api
def test_t1_f06_03_biobert_bench_dna_k6(tmp_path: Path, session_biobert_cache: Path) -> None:
    out_json = tmp_path / "biobert_dna.json"
    res = run_neuro_suite(
        [
            "biobert-bench",
            "--genes",
            "IDH1,TP53",
            "--mode",
            "jaccard",
            "--seq-type",
            "dna",
            "--cache-dir",
            str(session_biobert_cache),
            "--out-json",
            str(out_json),
        ],
        cwd=tmp_path,
        timeout=90,
    )
    assert res.returncode == 0, res.stderr
    data = parse_json_output(res, out_json)
    assert_envelope(data)
    assert data.get("seq_type") == "dna"
    assert int(data.get("k", 6)) == 6


@pytest.mark.tier1
@pytest.mark.live_api
def test_t1_f06_04_biobert_bench_rna_k6(tmp_path: Path, session_biobert_cache: Path) -> None:
    out_json = tmp_path / "biobert_rna.json"
    res = run_neuro_suite(
        [
            "biobert-bench",
            "--genes",
            "IDH1,BRAF",
            "--mode",
            "jaccard",
            "--seq-type",
            "rna",
            "--cache-dir",
            str(session_biobert_cache),
            "--out-json",
            str(out_json),
        ],
        cwd=tmp_path,
        timeout=90,
    )
    assert res.returncode == 0, res.stderr
    data = parse_json_output(res, out_json)
    assert_envelope(data)
    assert data.get("seq_type") == "rna"
    assert int(data.get("k", 6)) == 6


@pytest.mark.tier1
@pytest.mark.live_api
@pytest.mark.slow
def test_t1_f06_05_biobert_bench_semantic_mode(
    tmp_path: Path, session_biobert_cache: Path
) -> None:
    out_json = tmp_path / "biobert_sem.json"
    res = run_neuro_suite(
        [
            "biobert-bench",
            "--genes",
            "IDH1,IDH2",
            "--mode",
            "semantic",
            "--seq-type",
            "protein",
            "--cache-dir",
            str(session_biobert_cache),
            "--out-json",
            str(out_json),
        ],
        cwd=tmp_path,
        timeout=180,
    )
    assert res.returncode == 0, res.stderr
    data = parse_json_output(res, out_json)
    assert_envelope(data)
    assert data.get("mode") == "semantic"
    raw = json.dumps(data)
    assert "IDH1" in raw and "IDH2" in raw
    metric_keys = ("precision", "recall", "f1", "roc_auc", "pr_auc")
    low = raw.lower()
    assert any(k in low for k in metric_keys), f"Missing benchmark metric key in {list(data.keys())}"

    found_scores: list[float] = []

    def _collect_scores(obj: Any) -> None:
        if isinstance(obj, dict):
            for k, v in obj.items():
                if str(k).lower() in metric_keys and isinstance(v, (int, float)) and not isinstance(v, bool):
                    assert 0.0 <= float(v) <= 1.0, f"Metric {k}={v} outside [0.0, 1.0]"
                    found_scores.append(float(v))
                else:
                    _collect_scores(v)
        elif isinstance(obj, list):
            for item in obj:
                _collect_scores(item)

    _collect_scores(data)
    assert found_scores, "Expected numeric ClinVar/benchmark metric scores in [0.0, 1.0]"


# ---------------------------------------------------------------------------
# Feature 7: Build 2 (Eliza 0,1) Privacy-First Headache/Migraine & Med Timeline (6 tests)
# ---------------------------------------------------------------------------


@pytest.mark.tier1
@pytest.mark.offline
def test_t1_f07_01_timeline_init_sqlite(tmp_path: Path) -> None:
    db_path = tmp_path / "init_diary.sqlite"
    res = run_neuro_suite(["timeline", "init", "--db", str(db_path)], cwd=tmp_path, env_overrides=offline_env())
    assert res.returncode == 0, res.stderr
    assert db_path.exists()
    with sqlite3.connect(db_path) as conn:
        tables = {row[0] for row in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    assert "headache_events" in tables
    assert "medication_events" in tables


@pytest.mark.tier1
@pytest.mark.offline
def test_t1_f07_02_timeline_log_headache(tmp_path: Path) -> None:
    db_path = tmp_path / "headache.sqlite"
    assert run_neuro_suite(["timeline", "init", "--db", str(db_path)], cwd=tmp_path, env_overrides=offline_env()).returncode == 0
    res = run_neuro_suite(
        [
            "timeline",
            "log-headache",
            "--db",
            str(db_path),
            "--timestamp",
            "2026-11-20T08:30:00Z",
            "--severity",
            "7",
            "--aura",
            "--triggers",
            "bright_light,dehydration",
            "--notes",
            "Visual scintillating scotoma",
        ],
        cwd=tmp_path,
        env_overrides=offline_env(),
    )
    assert res.returncode == 0, res.stderr
    out_json = tmp_path / "summary.json"
    sres = run_neuro_suite(
        ["timeline", "summary", "--db", str(db_path), "--days", "30", "--out-json", str(out_json)],
        cwd=tmp_path,
        env_overrides=offline_env(),
    )
    assert sres.returncode == 0, sres.stderr
    sdata = parse_json_output(sres, out_json)
    assert_envelope(sdata)
    assert int(sdata["headache_count"]) == 1
    assert float(sdata["peak_severity"]) == 7.0
    assert int(sdata["aura_count"]) == 1


@pytest.mark.tier1
@pytest.mark.offline
def test_t1_f07_03_timeline_log_med(tmp_path: Path) -> None:
    db_path = tmp_path / "med.sqlite"
    assert run_neuro_suite(["timeline", "init", "--db", str(db_path)], cwd=tmp_path, env_overrides=offline_env()).returncode == 0
    res = run_neuro_suite(
        [
            "timeline",
            "log-med",
            "--db",
            str(db_path),
            "--timestamp",
            "2026-11-20T09:00:00Z",
            "--drug",
            "dexamethasone",
            "--dose",
            "4 mg",
            "--taper-day",
            "3",
            "--notes",
            "Morning taper dose",
        ],
        cwd=tmp_path,
        env_overrides=offline_env(),
    )
    assert res.returncode == 0, res.stderr
    out_json = tmp_path / "med_sum.json"
    sres = run_neuro_suite(
        ["timeline", "summary", "--db", str(db_path), "--days", "30", "--out-json", str(out_json)],
        cwd=tmp_path,
        env_overrides=offline_env(),
    )
    assert sres.returncode == 0, sres.stderr
    sdata = parse_json_output(sres, out_json)
    assert int(sdata["med_event_count"]) == 1
    assert "dexamethasone" in json.dumps(sdata["active_medications"]).lower()


@pytest.mark.tier1
@pytest.mark.offline
def test_t1_f07_04_timeline_import_json_non_pii(tmp_path: Path) -> None:
    db_path = _populate_demo_db(tmp_path)
    out_json = tmp_path / "import_sum.json"
    sres = run_neuro_suite(
        ["timeline", "summary", "--db", str(db_path), "--days", "30", "--out-json", str(out_json)],
        cwd=tmp_path,
        env_overrides=offline_env(),
    )
    assert sres.returncode == 0, sres.stderr
    sdata = parse_json_output(sres, out_json)
    assert int(sdata["headache_count"]) == 4
    assert int(sdata["med_event_count"]) == 5
    assert_no_pii(json.dumps(sdata))


@pytest.mark.tier1
@pytest.mark.offline
def test_t1_f07_05_timeline_summary_zero_cloud(tmp_path: Path) -> None:
    db_path = _populate_demo_db(tmp_path)
    out_json = tmp_path / "summary.json"
    res = run_neuro_suite(
        ["timeline", "summary", "--db", str(db_path), "--days", "30", "--out-json", str(out_json)],
        cwd=tmp_path,
        env_overrides=offline_env(),
    )
    assert res.returncode == 0, res.stderr
    data = parse_json_output(res, out_json)
    assert_envelope(data)
    for k in ("headache_count", "peak_severity", "mean_severity", "aura_count", "med_event_count", "active_medications"):
        assert k in data, f"Missing summary key {k!r}"
    assert float(data["peak_severity"]) == 8.0
    assert int(data["aura_count"]) == 2


@pytest.mark.tier1
@pytest.mark.offline
def test_t1_f07_06_timeline_export_1page_pdf(tmp_path: Path) -> None:
    db_path = _populate_demo_db(tmp_path)
    out_pdf = tmp_path / "clinician_summary.pdf"
    res = run_neuro_suite(
        ["timeline", "export-pdf", "--db", str(db_path), "--out-pdf", str(out_pdf), "--days", "30", "--label", "DEMO_CASE_01"],
        cwd=tmp_path,
        env_overrides=offline_env(),
    )
    assert res.returncode == 0, res.stderr
    pdf_text = assert_1page_pdf(out_pdf)
    assert "DEMO_CASE_01" in pdf_text
    assert "dexamethasone" in pdf_text.lower()
    assert_no_pii(pdf_text)


# ---------------------------------------------------------------------------
# Feature 8: Build 7 (Tetra 1,0) Zero-Cloud 3D Brain MRI Diff & Translator (5 tests)
# ---------------------------------------------------------------------------


@pytest.mark.tier1
@pytest.mark.live_api
def test_t1_f08_01_mri_diff_fetch_niivue_t1_gd(tmp_path: Path, session_public_mri_dir: Path) -> None:
    out_json = tmp_path / "mri_gd.json"
    out_md = tmp_path / "mri_gd.md"
    out_png = tmp_path / "mri_gd.png"
    res = run_neuro_suite(
        [
            "mri-diff",
            "--fetch-public",
            "niivue-t1-gd",
            "--cache-dir",
            str(session_public_mri_dir),
            "--out-json",
            str(out_json),
            "--out-md",
            str(out_md),
            "--out-png",
            str(out_png),
        ],
        cwd=tmp_path,
        timeout=120,
    )
    assert res.returncode == 0, res.stderr
    data = parse_json_output(res, out_json)
    assert_envelope(data)
    assert_valid_png(out_png)
    for key in (
        "voxel_spacing_mm",
        "baseline_roi_ml",
        "followup_roi_ml",
        "volume_delta_ml",
        "volume_delta_pct",
        "dice",
        "jaccard",
        "centroid_shift_mm",
        "midline_shift_proxy_mm",
        "plain_english_summary",
        "glossary",
    ):
        assert key in data, f"Missing MRI diff metric key {key!r}"
    assert 0.0 <= float(data["dice"]) <= 1.0
    assert out_md.exists()
    assert_no_em_dash(out_md.read_text(encoding="utf-8"))


@pytest.mark.tier1
@pytest.mark.live_api
def test_t1_f08_02_mri_diff_fetch_niivue_t1_t2(tmp_path: Path, session_public_mri_dir: Path) -> None:
    out_json = tmp_path / "mri_t1t2.json"
    out_png = tmp_path / "mri_t1t2.png"
    res = run_neuro_suite(
        [
            "mri-diff",
            "--fetch-public",
            "niivue-t1-t2",
            "--cache-dir",
            str(session_public_mri_dir),
            "--out-json",
            str(out_json),
            "--out-png",
            str(out_png),
        ],
        cwd=tmp_path,
        timeout=120,
    )
    assert res.returncode == 0, res.stderr
    data = parse_json_output(res, out_json)
    assert_envelope(data)
    assert_valid_png(out_png)
    assert 0.0 <= float(data["dice"]) <= 1.0


@pytest.mark.tier1
@pytest.mark.live_api
@pytest.mark.slow
def test_t1_f08_03_mri_diff_fetch_tcia_upenn_gbm(tmp_path: Path, session_public_mri_dir: Path) -> None:
    out_json = tmp_path / "mri_tcia.json"
    out_md = tmp_path / "mri_tcia.md"
    out_png = tmp_path / "mri_tcia.png"
    res = run_neuro_suite(
        [
            "mri-diff",
            "--fetch-public",
            "tcia-upenn-gbm",
            "--cache-dir",
            str(session_public_mri_dir),
            "--out-json",
            str(out_json),
            "--out-md",
            str(out_md),
            "--out-png",
            str(out_png),
        ],
        cwd=tmp_path,
        timeout=180,
    )
    assert res.returncode == 0, res.stderr
    data = parse_json_output(res, out_json)
    assert_envelope(data)
    assert_valid_png(out_png)
    md_text = out_md.read_text(encoding="utf-8")
    assert "not a clinical" in md_text.lower() or "not medical advice" in md_text.lower()
    assert_no_em_dash(md_text)


@pytest.mark.tier1
@pytest.mark.offline
def test_t1_f08_04_mri_diff_local_nifti_strictly_offline(
    tmp_path: Path, session_mri_cache: dict[str, Path]
) -> None:
    out_json = tmp_path / "mri_local.json"
    out_md = tmp_path / "mri_local.md"
    out_png = tmp_path / "mri_local.png"
    res = run_neuro_suite(
        [
            "mri-diff",
            "--baseline",
            str(session_mri_cache["baseline"]),
            "--followup",
            str(session_mri_cache["followup"]),
            "--threshold-z",
            "2.0",
            "--out-json",
            str(out_json),
            "--out-md",
            str(out_md),
            "--out-png",
            str(out_png),
        ],
        cwd=tmp_path,
        env_overrides=offline_env(),
    )
    assert res.returncode == 0, res.stderr
    data = parse_json_output(res, out_json)
    assert_envelope(data)
    assert_valid_png(out_png)
    assert float(data["followup_roi_ml"]) >= float(data["baseline_roi_ml"])
    assert 0.0 <= float(data["dice"]) <= 1.0
    assert_no_em_dash(out_md.read_text(encoding="utf-8"))


@pytest.mark.tier1
@pytest.mark.offline
def test_t1_f08_05_mri_diff_report_text_radiology_glossary(
    tmp_path: Path, session_mri_cache: dict[str, Path]
) -> None:
    out_json = tmp_path / "mri_gloss.json"
    out_md = tmp_path / "mri_gloss.md"
    report_text = (
        "Mild perilesional FLAIR hyperintensity and vasogenic edema "
        "without significant midline shift or mass effect."
    )
    res = run_neuro_suite(
        [
            "mri-diff",
            "--baseline",
            str(session_mri_cache["baseline"]),
            "--followup",
            str(session_mri_cache["followup"]),
            "--report-text",
            report_text,
            "--out-json",
            str(out_json),
            "--out-md",
            str(out_md),
        ],
        cwd=tmp_path,
        env_overrides=offline_env(),
    )
    assert res.returncode == 0, res.stderr
    data = parse_json_output(res, out_json)
    assert_envelope(data)
    combined = (json.dumps(data.get("glossary", {})) + "\n" + out_md.read_text(encoding="utf-8")).lower()
    for term in ("flair", "vasogenic edema", "midline shift", "mass effect"):
        assert term in combined, f"Plain-English glossary missing {term!r}"
    assert_no_em_dash(out_md.read_text(encoding="utf-8"))


# ---------------------------------------------------------------------------
# Feature 9: Build 8 (Lumen -1,0) FL-41 Optical + Acoustic Migraine Shield (5 tests)
# ---------------------------------------------------------------------------


@pytest.mark.tier1
@pytest.mark.offline
@pytest.mark.desktop_dry_run
def test_t1_f09_01_shield_status_dry_run_isolated(tmp_path: Path) -> None:
    before = snapshot_live_desktop()
    sf = tmp_path / "shield_state.json"
    pf = tmp_path / "shield.pid"
    res = run_neuro_suite(
        ["shield", "--status", "--dry-run", "--state-file", str(sf), "--pid-file", str(pf)],
        cwd=tmp_path,
        env_overrides=offline_env(),
    )
    assert res.returncode == 0, res.stderr
    data = parse_json_output(res)
    assert_envelope(data)
    assert_no_em_dash(res.stdout)
    assert data.get("dry_run") is True
    assert "shield_active" in data
    assert "level" in data
    assert_desktop_unchanged(before)


@pytest.mark.tier1
@pytest.mark.offline
@pytest.mark.desktop_dry_run
def test_t1_f09_02_shield_on_deep_dry_run(tmp_path: Path) -> None:
    before = snapshot_live_desktop()
    sf = tmp_path / "shield_state.json"
    pf = tmp_path / "shield.pid"
    res = run_neuro_suite(
        [
            "shield",
            "--on",
            "--level",
            "deep",
            "--max-vol",
            "0.35",
            "--dry-run",
            "--chime",
            "--state-file",
            str(sf),
            "--pid-file",
            str(pf),
        ],
        cwd=tmp_path,
        env_overrides=offline_env(),
    )
    assert res.returncode == 0, res.stderr
    data = parse_json_output(res)
    assert_envelope(data)
    assert data.get("shield_active") is True
    assert data.get("level") == "deep"
    assert int(data.get("target_temp_k")) == 1850
    assert abs(float(data.get("target_max_vol")) - 0.35) < 1e-6
    assert sf.exists()
    assert_desktop_unchanged(before)


@pytest.mark.tier1
@pytest.mark.offline
@pytest.mark.desktop_dry_run
def test_t1_f09_03_shield_off_dry_run_restores_state(tmp_path: Path) -> None:
    before = snapshot_live_desktop()
    sf = tmp_path / "shield_state.json"
    pf = tmp_path / "shield.pid"
    on_res = run_neuro_suite(
        ["shield", "--on", "--level", "standard", "--dry-run", "--state-file", str(sf), "--pid-file", str(pf)],
        cwd=tmp_path,
        env_overrides=offline_env(),
    )
    assert on_res.returncode == 0, on_res.stderr
    assert_envelope(parse_json_output(on_res))
    assert sf.exists()

    off_res = run_neuro_suite(
        ["shield", "--off", "--dry-run", "--state-file", str(sf), "--pid-file", str(pf)],
        cwd=tmp_path,
        env_overrides=offline_env(),
    )
    assert off_res.returncode == 0, off_res.stderr
    data = parse_json_output(off_res)
    assert_envelope(data)
    assert data.get("shield_active") is False
    assert data.get("level") == "off"
    assert_desktop_unchanged(before)


@pytest.mark.tier1
@pytest.mark.offline
@pytest.mark.desktop_dry_run
def test_t1_f09_04_shield_systemd_unit(tmp_path: Path) -> None:
    res = run_neuro_suite(["shield", "--systemd-unit"], cwd=tmp_path, env_overrides=offline_env())
    assert res.returncode == 0, res.stderr
    assert_no_em_dash(res.stdout + res.stderr)
    assert "[Unit]" in res.stdout
    assert "[Service]" in res.stdout
    assert "[Install]" in res.stdout
    assert "--daemon" in res.stdout


@pytest.mark.tier1
@pytest.mark.offline
@pytest.mark.desktop_dry_run
def test_t1_f09_05_fl41_shim_dry_run_and_daemon_lifecycle(tmp_path: Path) -> None:
    before = snapshot_live_desktop()
    sf = tmp_path / "shim_state.json"
    pf = tmp_path / "shim.pid"
    proc: subprocess.Popen[str] | None = None
    try:
        on_res = run_legacy_shim(
            "fl41_migraine_shield.py",
            ["--on", "--level", "mild", "--dry-run", "--state-file", str(sf)],
            cwd=tmp_path,
            env_overrides=offline_env(),
        )
        assert on_res.returncode == 0, on_res.stderr
        assert_envelope(parse_json_output(on_res))

        shim_path = REAL_TOOLS_DIR / "fl41_migraine_shield.py"
        assert shim_path.exists(), f"Missing standalone shim: {shim_path}"
        proc = subprocess.Popen(
            [
                sys.executable,
                str(shim_path),
                "--daemon",
                "--dry-run",
                "--state-file",
                str(sf),
                "--pid-file",
                str(pf),
            ],
            cwd=str(tmp_path),
            env=_base_env(offline_env()),
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            encoding="utf-8",
            errors="replace",
        )
        for _ in range(50):
            if pf.exists() and pf.read_text(encoding="utf-8").strip():
                break
            if proc.poll() is not None and proc.returncode != 0:
                out_early, err_early = proc.communicate(timeout=5)
                pytest.fail(f"Daemon exited prematurely rc={proc.returncode}: {err_early or out_early}")
            time.sleep(0.1)
        assert pf.exists(), "Daemon did not create PID file"

        stop_res = run_legacy_shim(
            "fl41_migraine_shield.py",
            ["--stop-daemon", "--dry-run", "--state-file", str(sf), "--pid-file", str(pf)],
            cwd=tmp_path,
            env_overrides=offline_env(),
        )
        assert stop_res.returncode == 0, stop_res.stderr
        assert_no_em_dash(stop_res.stdout + stop_res.stderr)

        out_txt, err_txt = proc.communicate(timeout=15)
        assert proc.returncode == 0, f"Daemon exited with rc={proc.returncode}: {err_txt or out_txt}"
        assert "Traceback (most recent call last):" not in err_txt
        assert_no_em_dash(out_txt + err_txt)
    finally:
        if proc is not None and proc.poll() is None:
            proc.terminate()
            try:
                proc.communicate(timeout=5)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.communicate(timeout=5)
        terminate_pid_if_alive(pf)
    assert_desktop_unchanged(before)


# ---------------------------------------------------------------------------
# Feature 10: Automated Hygiene, R3 Isolation & Framing Verification (5 tests)
# ---------------------------------------------------------------------------


@pytest.mark.tier1
@pytest.mark.offline
def test_t1_f10_01_zero_em_dash_across_offline_cli_outputs(tmp_path: Path) -> None:
    db_path = _populate_demo_db(tmp_path)
    out_dos = tmp_path / "dos.json"
    out_sum = tmp_path / "sum.json"
    cmds = [
        ["info", "--json"],
        ["doctor", "--json"],
        ["dossier", "--subtype", "glioma", "--out-json", str(out_dos)],
        ["timeline", "summary", "--db", str(db_path), "--days", "30", "--out-json", str(out_sum)],
    ]
    for args in cmds:
        res = run_neuro_suite(args, cwd=tmp_path, env_overrides=offline_env())
        assert res.returncode == 0, res.stderr
        assert_no_em_dash(res.stdout + "\n" + res.stderr, context=" ".join(args))
    for p in (out_dos, out_sum):
        assert_no_em_dash(p.read_text(encoding="utf-8"), context=p.name)


@pytest.mark.tier1
@pytest.mark.offline
@pytest.mark.desktop_dry_run
def test_t1_f10_02_non_clinical_framing_across_json_outputs(
    tmp_path: Path, session_mri_cache: dict[str, Path]
) -> None:
    before = snapshot_live_desktop()
    db_path = _populate_demo_db(tmp_path)
    outputs = [
        ("info", ["info", "--json"], None),
        ("doctor", ["doctor", "--json"], None),
        ("trials_cached", ["trials", "--tumor", "glioma", "--cache", str(DOSSIER_DIR / "clinical_trials_live.json"), "--out-json", str(tmp_path / "t.json")], tmp_path / "t.json"),
        ("dossier", ["dossier", "--subtype", "meningioma", "--out-json", str(tmp_path / "d.json")], tmp_path / "d.json"),
        ("timeline", ["timeline", "summary", "--db", str(db_path), "--out-json", str(tmp_path / "tl.json")], tmp_path / "tl.json"),
        ("mri", ["mri-diff", "--baseline", str(session_mri_cache["baseline"]), "--followup", str(session_mri_cache["followup"]), "--out-json", str(tmp_path / "m.json")], tmp_path / "m.json"),
        ("shield_status", ["shield", "--status", "--dry-run", "--state-file", str(tmp_path / "shield_env.json")], None),
    ]
    for label, args, out_path in outputs:
        res = run_neuro_suite(args, cwd=tmp_path, env_overrides=offline_env())
        assert res.returncode == 0, f"{label} failed: {res.stderr}"
        data = parse_json_output(res, out_path)
        assert_envelope(data)
    assert_desktop_unchanged(before)


@pytest.mark.tier1
@pytest.mark.offline
def test_t1_f10_03_zero_pii_in_fixtures_pdf_and_source(tmp_path: Path) -> None:
    assert_no_pii(TIMELINE_DEMO_E2E.read_text(encoding="utf-8"))
    prod_fixture = REAL_TOOLS_DIR / "fixtures" / "timeline_demo.json"
    if prod_fixture.exists():
        assert_no_pii(prod_fixture.read_text(encoding="utf-8"))

    db_path = _populate_demo_db(tmp_path)
    pdf_path = tmp_path / "pii_check.pdf"
    res = run_neuro_suite(
        ["timeline", "export-pdf", "--db", str(db_path), "--out-pdf", str(pdf_path), "--label", "DEMO_CASE_01"],
        cwd=tmp_path,
        env_overrides=offline_env(),
    )
    assert res.returncode == 0, res.stderr
    pdf_text = assert_1page_pdf(pdf_path)
    assert "DEMO_CASE_01" in pdf_text
    assert_no_pii(pdf_text)

    ns_dir = REAL_TOOLS_DIR / "neuro_suite"
    if ns_dir.exists():
        for py in ns_dir.rglob("*.py"):
            assert_no_pii(py.read_text(encoding="utf-8"))


@pytest.mark.tier1
@pytest.mark.offline
def test_t1_f10_04_r3_workspace_isolation_and_opaque_box_boundary() -> None:
    import ast

    forbidden_refs = (
        "db7253a0-be67-4b37-9657-d0490f0a4425/scratch/" + "zoe" + "_docs",
        "renaissance" + "-orbit",
        "SHA256SUMS" + ".orbit",
    )
    ns_dir = REAL_TOOLS_DIR / "neuro_suite"
    if ns_dir.exists():
        for py in ns_dir.rglob("*.py"):
            txt = py.read_text(encoding="utf-8")
            for needle in forbidden_refs:
                assert needle not in txt, f"Forbidden R3 reference {needle!r} in {py}"

    tests_e2e_dir = REAL_TOOLS_DIR / "tests_e2e"
    for py in tests_e2e_dir.rglob("*.py"):
        txt = py.read_text(encoding="utf-8")
        tree = ast.parse(txt, filename=str(py))
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    assert not alias.name.startswith("neuro_suite"), f"Opaque-box violation in {py}"
                    assert "unittest" + ".mock" not in alias.name, f"Zero-mock violation in {py}"
            elif isinstance(node, ast.ImportFrom):
                mod = node.module or ""
                assert not mod.startswith("neuro_suite"), f"Opaque-box violation in {py}"
                assert "unittest" + ".mock" not in mod, f"Zero-mock violation in {py}"
            elif isinstance(node, ast.FunctionDef):
                arg_names = [a.arg for a in node.args.args]
                assert "monkey" + "patch" not in arg_names, f"Zero-mock monkeypatch fixture in {py}"
        for needle in forbidden_refs:
            assert needle not in txt, f"Literal sealed path {needle!r} found in {py}"


@pytest.mark.tier1
@pytest.mark.offline
def test_t1_f10_05_readme_and_artifacts_hygiene(
    tmp_path: Path, session_mri_cache: dict[str, Path]
) -> None:
    readme = REAL_TOOLS_DIR / "README.md"
    assert readme.exists(), "README.md missing at /home/cowboy/medical_research/real_tools/README.md"
    readme_txt = readme.read_text(encoding="utf-8")
    assert_no_em_dash(readme_txt, context="README.md")
    assert_no_sentience(readme_txt, context="README.md")
    plain_readme = re.sub(r"[*_`]+", "", readme_txt.lower())
    assert (
        "not medical advice" in plain_readme
        or "does not provide medical advice" in plain_readme
        or bool(re.search(r"\bnot\b(?:\s+\w+){0,3}\s+medical\s+advice\b", plain_readme))
    ), "README.md missing explicit non-clinical 'not medical advice' disclaimer"
    for sub in BUILD_8_SUBCOMMANDS:
        assert sub in readme_txt, f"README.md missing documentation for {sub!r}"

    db_path = _populate_demo_db(tmp_path)
    pdf_path = tmp_path / "visit.pdf"
    r_pdf = run_neuro_suite(
        ["timeline", "export-pdf", "--db", str(db_path), "--out-pdf", str(pdf_path), "--label", "DEMO_CASE_01"],
        cwd=tmp_path,
        env_overrides=offline_env(),
    )
    assert r_pdf.returncode == 0, r_pdf.stderr
    assert_1page_pdf(pdf_path)

    mri_md = tmp_path / "mri.md"
    mri_png = tmp_path / "mri.png"
    r_mri = run_neuro_suite(
        [
            "mri-diff",
            "--baseline",
            str(session_mri_cache["baseline"]),
            "--followup",
            str(session_mri_cache["followup"]),
            "--out-md",
            str(mri_md),
            "--out-png",
            str(mri_png),
        ],
        cwd=tmp_path,
        env_overrides=offline_env(),
    )
    assert r_mri.returncode == 0, r_mri.stderr
    assert_valid_png(mri_png)
    assert_no_em_dash(mri_md.read_text(encoding="utf-8"))
