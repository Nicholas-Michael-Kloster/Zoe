"""Tier 3: Opaque-box pairwise cross-feature pipelines and shim parity tests (12 tests)."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

import pytest

from .conftest import (
    DOSSIER_DIR,
    OUTER_8_SISTERS,
    TIMELINE_DEMO_E2E,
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
)


def _extract_trial_drugs(trials_data: dict[str, Any]) -> list[str]:
    candidates: list[str] = []
    skip_words = {"placebo", "observation", "surgery", "radiation", "biopsy", "standard of care"}
    for tr in trials_data.get("trials", []):
        for raw in tr.get("interventions", []):
            name = re.sub(r"^(?:Drug|Biological|Other|Procedure)\s*:\s*", "", str(raw), flags=re.I).strip()
            token = re.split(r"[\s,;/()]+", name)[0].strip()
            if len(token) >= 4 and token.lower() not in skip_words and token.isalpha():
                if token.lower() not in {c.lower() for c in candidates}:
                    candidates.append(token)
    return candidates


@pytest.mark.tier3
@pytest.mark.live_api
def test_t3_01_trials_to_clash_audit(tmp_path: Path) -> None:
    trials_json = tmp_path / "t3_trials.json"
    r_tr = run_neuro_suite(
        ["trials", "--tumor", "glioma", "--marker", "IDH1", "--limit", "5", "--out-json", str(trials_json)],
        cwd=tmp_path,
        timeout=60,
    )
    assert r_tr.returncode == 0, r_tr.stderr
    t_data = parse_json_output(r_tr, trials_json)
    assert_envelope(t_data)

    extracted = _extract_trial_drugs(t_data)
    drugs = extracted[:3] if len(extracted) >= 2 else (extracted + ["vorasidenib", "temozolomide"])[:2]

    clash_json = tmp_path / "t3_clash.json"
    r_cl = run_neuro_suite(
        ["clash-audit", *drugs, "--out-json", str(clash_json)],
        cwd=tmp_path,
        timeout=60,
    )
    assert r_cl.returncode == 0, r_cl.stderr
    c_data = parse_json_output(r_cl, clash_json)
    assert_envelope(c_data)
    profile_queries = {str(p.get("query", "")).lower() for p in c_data.get("drug_profiles", [])}
    for d in drugs:
        assert d.lower() in profile_queries


@pytest.mark.tier3
@pytest.mark.live_api
@pytest.mark.slow
def test_t3_02_dossier_to_bbb_miner(tmp_path: Path) -> None:
    dos_json = tmp_path / "t3_dos.json"
    r_dos = run_neuro_suite(
        ["dossier", "--min-mpo", "4.0", "--out-json", str(dos_json)],
        cwd=tmp_path,
        env_overrides=offline_env(),
    )
    assert r_dos.returncode == 0, r_dos.stderr
    d_data = parse_json_output(r_dos, dos_json)
    assert_envelope(d_data)
    dos_drugs = d_data.get("drugs") or d_data.get("matched_drugs") or []
    assert dos_drugs
    for dr in dos_drugs:
        assert float(dr["cns_mpo"]) >= 4.0

    bbb_json = tmp_path / "t3_bbb.json"
    r_bbb = run_neuro_suite(
        ["bbb-miner", "--targets", "KDR,EGFR,SMO,AKT1", "--min-mpo", "4.0", "--top-check", "3", "--out-json", str(bbb_json)],
        cwd=tmp_path,
        timeout=180,
    )
    assert r_bbb.returncode == 0, r_bbb.stderr
    b_data = parse_json_output(r_bbb, bbb_json)
    assert_envelope(b_data)
    for hit in b_data.get("hits", []):
        assert float(hit["cns_mpo"]) >= 4.0


@pytest.mark.tier3
@pytest.mark.live_api
def test_t3_03_timeline_to_clash_audit(tmp_path: Path) -> None:
    db_path = tmp_path / "t3_tl.sqlite"
    assert run_neuro_suite(["timeline", "init", "--db", str(db_path)], cwd=tmp_path, env_overrides=offline_env()).returncode == 0
    assert run_neuro_suite(
        ["timeline", "import-json", "--db", str(db_path), "--input", str(TIMELINE_DEMO_E2E)],
        cwd=tmp_path,
        env_overrides=offline_env(),
    ).returncode == 0
    sum_json = tmp_path / "t3_sum.json"
    r_sum = run_neuro_suite(
        ["timeline", "summary", "--db", str(db_path), "--days", "30", "--out-json", str(sum_json)],
        cwd=tmp_path,
        env_overrides=offline_env(),
    )
    assert r_sum.returncode == 0, r_sum.stderr
    s_data = parse_json_output(r_sum, sum_json)
    assert_envelope(s_data)

    raw_meds = s_data.get("active_medications", [])
    meds: list[str] = []
    for m in raw_meds:
        name = m.get("drug") if isinstance(m, dict) else str(m)
        if name and name.lower() not in {x.lower() for x in meds}:
            meds.append(name)
    assert len(meds) >= 2

    clash_json = tmp_path / "t3_tl_clash.json"
    r_cl = run_neuro_suite(["clash-audit", *meds, "--out-json", str(clash_json)], cwd=tmp_path, timeout=60)
    assert r_cl.returncode == 0, r_cl.stderr
    c_data = parse_json_output(r_cl, clash_json)
    assert_envelope(c_data)
    audited = {str(p.get("query", "")).lower() for p in c_data.get("drug_profiles", [])}
    for med in meds:
        assert med.lower() in audited


@pytest.mark.tier3
@pytest.mark.live_api
@pytest.mark.slow
def test_t3_04_biobert_bench_to_bbb_miner(
    tmp_path: Path, session_biobert_cache: Path
) -> None:
    bio_json = tmp_path / "t3_bio.json"
    r_bio = run_neuro_suite(
        [
            "biobert-bench",
            "--genes",
            "EGFR,SMO,AKT1",
            "--mode",
            "jaccard",
            "--cache-dir",
            str(session_biobert_cache),
            "--out-json",
            str(bio_json),
        ],
        cwd=tmp_path,
        timeout=90,
    )
    assert r_bio.returncode == 0, r_bio.stderr
    b_data = parse_json_output(r_bio, bio_json)
    assert_envelope(b_data)

    bbb_json = tmp_path / "t3_bbb_targets.json"
    r_bbb = run_neuro_suite(
        ["bbb-miner", "--targets", "EGFR,SMO,AKT1", "--min-mpo", "4.0", "--top-check", "2", "--out-json", str(bbb_json)],
        cwd=tmp_path,
        timeout=180,
    )
    assert r_bbb.returncode == 0, r_bbb.stderr
    m_data = parse_json_output(r_bbb, bbb_json)
    assert_envelope(m_data)
    bio_raw = json.dumps(b_data)
    for g in ("EGFR", "SMO", "AKT1"):
        assert g in bio_raw


@pytest.mark.tier3
@pytest.mark.offline
@pytest.mark.desktop_dry_run
def test_t3_05_timeline_severity_triggers_shield_dry_run(tmp_path: Path) -> None:
    before = snapshot_live_desktop()
    db_path = tmp_path / "t3_mig.sqlite"
    sf = tmp_path / "t3_shield.json"
    pf = tmp_path / "t3_shield.pid"
    assert run_neuro_suite(["timeline", "init", "--db", str(db_path)], cwd=tmp_path, env_overrides=offline_env()).returncode == 0
    assert run_neuro_suite(
        [
            "timeline",
            "log-headache",
            "--db",
            str(db_path),
            "--timestamp",
            "2026-11-26T10:00:00Z",
            "--severity",
            "9",
            "--aura",
            "--triggers",
            "photophobia",
            "--notes",
            "Severe aura trigger check",
        ],
        cwd=tmp_path,
        env_overrides=offline_env(),
    ).returncode == 0
    sum_json = tmp_path / "t3_mig_sum.json"
    r_sum = run_neuro_suite(
        ["timeline", "summary", "--db", str(db_path), "--days", "30", "--out-json", str(sum_json)],
        cwd=tmp_path,
        env_overrides=offline_env(),
    )
    assert r_sum.returncode == 0, r_sum.stderr
    s_data = parse_json_output(r_sum, sum_json)
    assert_envelope(s_data)
    assert float(s_data["peak_severity"]) == 9.0
    assert int(s_data["aura_count"]) >= 1

    if float(s_data["peak_severity"]) >= 7.0:
        r_on = run_neuro_suite(
            ["shield", "--on", "--level", "deep", "--dry-run", "--state-file", str(sf), "--pid-file", str(pf)],
            cwd=tmp_path,
            env_overrides=offline_env(),
        )
        assert r_on.returncode == 0, r_on.stderr
        assert_envelope(parse_json_output(r_on))
        r_st = run_neuro_suite(
            ["shield", "--status", "--dry-run", "--state-file", str(sf), "--pid-file", str(pf)],
            cwd=tmp_path,
            env_overrides=offline_env(),
        )
        assert r_st.returncode == 0, r_st.stderr
        st_data = parse_json_output(r_st)
        assert_envelope(st_data)
        assert st_data.get("shield_active") is True
        assert st_data.get("level") == "deep"
        assert int(st_data.get("target_temp_k")) == 1850

        r_off = run_neuro_suite(
            ["shield", "--off", "--dry-run", "--state-file", str(sf), "--pid-file", str(pf)],
            cwd=tmp_path,
            env_overrides=offline_env(),
        )
        assert r_off.returncode == 0, r_off.stderr
        off_data = parse_json_output(r_off)
        assert_envelope(off_data)
        assert off_data.get("shield_active") is False

    assert_desktop_unchanged(before)


@pytest.mark.tier3
@pytest.mark.offline
def test_t3_06_mri_diff_to_dossier_edema_headache(
    tmp_path: Path, session_mri_cache: dict[str, Path]
) -> None:
    mri_json = tmp_path / "t3_mri.json"
    mri_md = tmp_path / "t3_mri.md"
    r_mri = run_neuro_suite(
        [
            "mri-diff",
            "--baseline",
            str(session_mri_cache["baseline"]),
            "--followup",
            str(session_mri_cache["followup"]),
            "--report-text",
            "Perilesional vasogenic edema in glioblastoma",
            "--out-json",
            str(mri_json),
            "--out-md",
            str(mri_md),
        ],
        cwd=tmp_path,
        env_overrides=offline_env(),
    )
    assert r_mri.returncode == 0, r_mri.stderr
    m_data = parse_json_output(r_mri, mri_json)
    assert_envelope(m_data)
    assert "vasogenic edema" in (json.dumps(m_data) + mri_md.read_text(encoding="utf-8")).lower()

    dos_json = tmp_path / "t3_edema_dos.json"
    r_dos = run_neuro_suite(
        ["dossier", "--subtype", "edema_headache", "--out-json", str(dos_json)],
        cwd=tmp_path,
        env_overrides=offline_env(),
    )
    assert r_dos.returncode == 0, r_dos.stderr
    d_data = parse_json_output(r_dos, dos_json)
    assert_envelope(d_data)
    assert "pmid" in json.dumps(d_data).lower() or "trials" in json.dumps(d_data).lower()


@pytest.mark.tier3
@pytest.mark.live_api
def test_t3_07_trials_and_dossier_meningioma_mo_consistency(tmp_path: Path) -> None:
    t_json = tmp_path / "t3_t1.json"
    d_json = tmp_path / "t3_d4.json"
    r_t = run_neuro_suite(
        ["trials", "--tumor", "meningioma", "--state", "MO", "--limit", "10", "--out-json", str(t_json)],
        cwd=tmp_path,
        timeout=60,
    )
    assert r_t.returncode == 0, r_t.stderr
    r_d = run_neuro_suite(
        ["dossier", "--subtype", "meningioma", "--state", "MO", "--out-json", str(d_json)],
        cwd=tmp_path,
        env_overrides=offline_env(),
    )
    assert r_d.returncode == 0, r_d.stderr
    t_data = parse_json_output(r_t, t_json)
    d_data = parse_json_output(r_d, d_json)
    assert_envelope(t_data)
    assert_envelope(d_data)
    assert t_data.get("query", {}).get("state") in ("Missouri", "MO")
    t_raw = json.dumps(t_data).lower()
    d_raw = json.dumps(d_data).lower()
    assert "meningioma" in t_raw
    assert "meningioma" in d_raw
    assert "missouri" in d_raw
    for tr in t_data.get("trials", []):
        sites_joined = " | ".join(tr.get("matching_sites", []))
        assert "Missouri" in sites_joined
    d_trials = d_data.get("trials") or d_data.get("matched_trials") or []
    assert len(d_trials) >= 1, "Expected at least 1 Missouri meningioma trial in dossier"
    for tr in d_trials:
        states = (
            set(tr.get("us_states_sample", []))
            | set(tr.get("us_states", []))
            | set(tr.get("matching_sites", []))
        )
        if states:
            assert any("missouri" in str(s).lower() or str(s).upper() == "MO" for s in states)


@pytest.mark.tier3
@pytest.mark.offline
def test_t3_08_info_doctor_and_dynamic_all_builds_help(tmp_path: Path) -> None:
    r_info = run_neuro_suite(["info", "--json"], cwd=tmp_path, env_overrides=offline_env())
    assert r_info.returncode == 0, r_info.stderr
    info_data = parse_json_output(r_info)
    assert_envelope(info_data)

    r_doc = run_neuro_suite(["doctor", "--json"], cwd=tmp_path, env_overrides=offline_env())
    assert r_doc.returncode == 0, r_doc.stderr
    assert_envelope(parse_json_output(r_doc))

    builds = info_data.get("builds", [])
    assert len(builds) == 8
    sisters_seen = {b.get("sister") for b in builds}
    assert sisters_seen == set(OUTER_8_SISTERS)
    for b in builds:
        sub = b["subcommand"]
        r_h = run_neuro_suite([sub, "--help"], cwd=tmp_path, env_overrides=offline_env())
        assert r_h.returncode == 0, f"{sub} --help failed: {r_h.stderr}"
        assert_no_em_dash(r_h.stdout + r_h.stderr)


@pytest.mark.tier3
@pytest.mark.live_api
@pytest.mark.slow
def test_t3_09_standalone_shims_vs_unified_cli_parity(tmp_path: Path) -> None:
    before = snapshot_live_desktop()

    # Pair 1: find_trials.py vs neuro-suite trials (live small query)
    u_tr = tmp_path / "u_trials.json"
    s_tr = tmp_path / "s_trials.json"
    r_ut = run_neuro_suite(
        ["trials", "--tumor", "meningioma", "--limit", "3", "--out-json", str(u_tr)],
        cwd=tmp_path,
        timeout=60,
    )
    r_st = run_legacy_shim(
        "find_trials.py",
        ["--tumor", "meningioma", "--limit", "3", "--out-json", str(s_tr)],
        cwd=tmp_path,
        timeout=60,
    )
    assert r_ut.returncode == 0 and r_st.returncode == 0
    du_t, ds_t = parse_json_output(r_ut, u_tr), parse_json_output(r_st, s_tr)
    assert_envelope(du_t)
    assert_envelope(ds_t)
    assert set(du_t.keys()) == set(ds_t.keys())
    assert du_t["match_count"] == ds_t["match_count"]

    # Pair 2: fda_clash_auditor.py vs neuro-suite clash-audit
    u_cl = tmp_path / "u_clash.json"
    s_cl = tmp_path / "s_clash.json"
    r_uc = run_neuro_suite(
        ["clash-audit", "vorasidenib", "carbamazepine", "--out-json", str(u_cl)],
        cwd=tmp_path,
        timeout=60,
    )
    r_sc = run_legacy_shim(
        "fda_clash_auditor.py",
        ["vorasidenib", "carbamazepine", "--out-json", str(s_cl)],
        cwd=tmp_path,
        timeout=60,
    )
    assert r_uc.returncode == 0 and r_sc.returncode == 0
    du_c, ds_c = parse_json_output(r_uc, u_cl), parse_json_output(r_sc, s_cl)
    assert_envelope(du_c)
    assert_envelope(ds_c)
    assert set(du_c.keys()) == set(ds_c.keys())
    assert len(du_c["pairwise_clashes"]) == len(ds_c["pairwise_clashes"])

    # Pair 3: flora_bbb_drug_miner.py vs neuro-suite bbb-miner
    u_bb = tmp_path / "u_bbb.json"
    s_bb = tmp_path / "s_bbb.json"
    args_bb = ["--targets", "KDR", "--min-mpo", "4.0", "--max-nm", "100", "--top-check", "1"]
    r_ub = run_neuro_suite(["bbb-miner", *args_bb, "--out-json", str(u_bb)], cwd=tmp_path, timeout=180)
    r_sb = run_legacy_shim("flora_bbb_drug_miner.py", [*args_bb, "--out-json", str(s_bb)], cwd=tmp_path, timeout=180)
    assert r_ub.returncode == 0 and r_sb.returncode == 0
    du_b, ds_b = parse_json_output(r_ub, u_bb), parse_json_output(r_sb, s_bb)
    assert_envelope(du_b)
    assert_envelope(ds_b)
    assert set(du_b.keys()) == set(ds_b.keys())
    assert du_b["hit_count"] == ds_b["hit_count"]

    # Pair 4: fl41_migraine_shield.py vs neuro-suite shield --status --dry-run
    sf1 = tmp_path / "sf1.json"
    sf2 = tmp_path / "sf2.json"
    r_us = run_neuro_suite(
        ["shield", "--status", "--dry-run", "--state-file", str(sf1)],
        cwd=tmp_path,
        env_overrides=offline_env(),
    )
    r_ss = run_legacy_shim(
        "fl41_migraine_shield.py",
        ["--status", "--dry-run", "--state-file", str(sf2)],
        cwd=tmp_path,
        env_overrides=offline_env(),
    )
    assert r_us.returncode == 0 and r_ss.returncode == 0
    du_s, ds_s = parse_json_output(r_us), parse_json_output(r_ss)
    assert_envelope(du_s)
    assert_envelope(ds_s)
    assert set(du_s.keys()) == set(ds_s.keys())
    assert du_s["shield_active"] == ds_s["shield_active"]
    assert_desktop_unchanged(before)


@pytest.mark.tier3
@pytest.mark.offline
@pytest.mark.desktop_dry_run
def test_t3_09b_offline_shim_parity(tmp_path: Path) -> None:
    before = snapshot_live_desktop()
    cache_path = DOSSIER_DIR / "clinical_trials_live.json"
    u_tr = tmp_path / "u_trials_offline.json"
    s_tr = tmp_path / "s_trials_offline.json"
    r_ut = run_neuro_suite(
        ["trials", "--tumor", "glioma", "--cache", str(cache_path), "--limit", "3", "--out-json", str(u_tr)],
        cwd=tmp_path,
        env_overrides=offline_env(),
    )
    r_st = run_legacy_shim(
        "find_trials.py",
        ["--tumor", "glioma", "--cache", str(cache_path), "--limit", "3", "--out-json", str(s_tr)],
        cwd=tmp_path,
        env_overrides=offline_env(),
    )
    assert r_ut.returncode == 0, r_ut.stderr
    assert r_st.returncode == 0, r_st.stderr
    du_t, ds_t = parse_json_output(r_ut, u_tr), parse_json_output(r_st, s_tr)
    assert_envelope(du_t)
    assert_envelope(ds_t)
    assert set(du_t.keys()) == set(ds_t.keys())
    assert du_t["match_count"] == ds_t["match_count"]

    sf1 = tmp_path / "sf1_offline.json"
    sf2 = tmp_path / "sf2_offline.json"
    r_us = run_neuro_suite(
        ["shield", "--status", "--dry-run", "--state-file", str(sf1)],
        cwd=tmp_path,
        env_overrides=offline_env(),
    )
    r_ss = run_legacy_shim(
        "fl41_migraine_shield.py",
        ["--status", "--dry-run", "--state-file", str(sf2)],
        cwd=tmp_path,
        env_overrides=offline_env(),
    )
    assert r_us.returncode == 0, r_us.stderr
    assert r_ss.returncode == 0, r_ss.stderr
    du_s, ds_s = parse_json_output(r_us), parse_json_output(r_ss)
    assert_envelope(du_s)
    assert_envelope(ds_s)
    assert set(du_s.keys()) == set(ds_s.keys())
    assert du_s["shield_active"] == ds_s["shield_active"]
    assert_desktop_unchanged(before)


@pytest.mark.tier3
@pytest.mark.offline
def test_t3_10_cross_build_hygiene_audit_on_temp_tree(
    tmp_path: Path, session_mri_cache: dict[str, Path]
) -> None:
    out_dir = tmp_path / "audit_tree"
    out_dir.mkdir()

    (out_dir / "info.json").write_text(
        run_neuro_suite(["info", "--json"], cwd=tmp_path, env_overrides=offline_env()).stdout,
        encoding="utf-8",
    )
    (out_dir / "doctor.json").write_text(
        run_neuro_suite(["doctor", "--json"], cwd=tmp_path, env_overrides=offline_env()).stdout,
        encoding="utf-8",
    )
    assert run_neuro_suite(
        ["dossier", "--subtype", "idh_glioma", "--out-json", str(out_dir / "dos.json"), "--out-md", str(out_dir / "dos.md")],
        cwd=tmp_path,
        env_overrides=offline_env(),
    ).returncode == 0

    db_path = out_dir / "tl.sqlite"
    assert run_neuro_suite(["timeline", "init", "--db", str(db_path)], cwd=tmp_path, env_overrides=offline_env()).returncode == 0
    assert run_neuro_suite(["timeline", "import-json", "--db", str(db_path), "--input", str(TIMELINE_DEMO_E2E)], cwd=tmp_path, env_overrides=offline_env()).returncode == 0
    assert run_neuro_suite(["timeline", "summary", "--db", str(db_path), "--out-json", str(out_dir / "tl.json")], cwd=tmp_path, env_overrides=offline_env()).returncode == 0
    assert run_neuro_suite(["timeline", "export-pdf", "--db", str(db_path), "--out-pdf", str(out_dir / "tl.pdf"), "--label", "DEMO_CASE_01"], cwd=tmp_path, env_overrides=offline_env()).returncode == 0

    assert run_neuro_suite(
        [
            "mri-diff",
            "--baseline",
            str(session_mri_cache["baseline"]),
            "--followup",
            str(session_mri_cache["followup"]),
            "--out-json",
            str(out_dir / "mri.json"),
            "--out-md",
            str(out_dir / "mri.md"),
            "--out-png",
            str(out_dir / "mri.png"),
        ],
        cwd=tmp_path,
        env_overrides=offline_env(),
    ).returncode == 0

    for jp in out_dir.glob("*.json"):
        data = json.loads(jp.read_text(encoding="utf-8"))
        assert_envelope(data)
        assert_no_pii(jp.read_text(encoding="utf-8"))
    for mp in out_dir.glob("*.md"):
        txt = mp.read_text(encoding="utf-8")
        assert_no_em_dash(txt, context=mp.name)
        assert_no_sentience(txt, context=mp.name)
    assert_1page_pdf(out_dir / "tl.pdf")
    assert_valid_png(out_dir / "mri.png")


@pytest.mark.tier3
@pytest.mark.live_api
def test_t3_11_dossier_vs_biobert_bench_jaccard_consistency(
    tmp_path: Path, session_biobert_cache: Path
) -> None:
    dos_json = tmp_path / "t3_dos_idh.json"
    r_dos = run_neuro_suite(
        ["dossier", "--gene", "IDH1", "--out-json", str(dos_json)],
        cwd=tmp_path,
        env_overrides=offline_env(),
    )
    assert r_dos.returncode == 0, r_dos.stderr
    assert_envelope(parse_json_output(r_dos, dos_json))

    bio_json = tmp_path / "t3_bio_4.json"
    r_bio = run_neuro_suite(
        [
            "biobert-bench",
            "--genes",
            "IDH1,IDH2,BRAF,RAF1",
            "--mode",
            "jaccard",
            "--cache-dir",
            str(session_biobert_cache),
            "--out-json",
            str(bio_json),
        ],
        cwd=tmp_path,
        timeout=90,
    )
    assert r_bio.returncode == 0, r_bio.stderr
    b_data = parse_json_output(r_bio, bio_json)
    assert_envelope(b_data)

    # Verify IDH1<->IDH2 (~0.1797) and BRAF<->RAF1 (~0.1465) Jaccard values in live output
    floats = [float(m) for m in re.findall(r"\b0\.\d+\b", json.dumps(b_data))]
    assert any(abs(v - 0.1797) < 0.02 for v in floats), f"Expected IDH1<->IDH2 Jaccard near 0.1797 in {floats[:20]}"
    assert any(abs(v - 0.1465) < 0.02 for v in floats), f"Expected BRAF<->RAF1 Jaccard near 0.1465 in {floats[:20]}"


@pytest.mark.tier3
@pytest.mark.offline
def test_t3_12_dual_1page_pdfs_trials_and_timeline(tmp_path: Path) -> None:
    trials_pdf = tmp_path / "trials_1p.pdf"
    r_t = run_neuro_suite(
        [
            "trials",
            "--tumor",
            "glioma",
            "--cache",
            str(DOSSIER_DIR / "clinical_trials_live.json"),
            "--limit",
            "5",
            "--out-pdf",
            str(trials_pdf),
        ],
        cwd=tmp_path,
        env_overrides=offline_env(),
    )
    assert r_t.returncode == 0, r_t.stderr
    assert_1page_pdf(trials_pdf)

    db_path = tmp_path / "tl_pdf.sqlite"
    assert run_neuro_suite(["timeline", "init", "--db", str(db_path)], cwd=tmp_path, env_overrides=offline_env()).returncode == 0
    assert run_neuro_suite(["timeline", "import-json", "--db", str(db_path), "--input", str(TIMELINE_DEMO_E2E)], cwd=tmp_path, env_overrides=offline_env()).returncode == 0
    tl_pdf = tmp_path / "timeline_1p.pdf"
    r_tl = run_neuro_suite(
        ["timeline", "export-pdf", "--db", str(db_path), "--out-pdf", str(tl_pdf), "--label", "DEMO_CASE_01"],
        cwd=tmp_path,
        env_overrides=offline_env(),
    )
    assert r_tl.returncode == 0, r_tl.stderr
    assert_1page_pdf(tl_pdf)
