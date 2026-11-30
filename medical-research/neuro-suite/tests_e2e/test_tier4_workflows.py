"""Tier 4: Opaque-box real-world multi-step end-to-end workflows (6 tests)."""

from __future__ import annotations

import json
import os
import re
from pathlib import Path

import pytest

from .conftest import (
    BUILD_8_SUBCOMMANDS,
    DOSSIER_DIR,
    REAL_TOOLS_DIR,
    STANDALONE_SHIMS,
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


@pytest.mark.tier4
@pytest.mark.live_api
@pytest.mark.slow
def test_t4_01_idh1_glioma_translational_research_dossier(
    tmp_path: Path, session_biobert_cache: Path
) -> None:
    out = tmp_path / "t4_01"
    out.mkdir()

    r1 = run_neuro_suite(
        [
            "dossier",
            "--subtype",
            "idh_glioma",
            "--gene",
            "IDH1",
            "--out-json",
            str(out / "dossier.json"),
            "--out-md",
            str(out / "dossier.md"),
        ],
        cwd=tmp_path,
        env_overrides=offline_env(),
    )
    assert r1.returncode == 0, r1.stderr

    r2 = run_neuro_suite(
        [
            "trials",
            "--tumor",
            "glioma",
            "--marker",
            "IDH1",
            "--limit",
            "5",
            "--out-json",
            str(out / "trials.json"),
            "--out-pdf",
            str(out / "trials.pdf"),
        ],
        cwd=tmp_path,
        timeout=60,
    )
    assert r2.returncode == 0, r2.stderr

    r3 = run_neuro_suite(
        [
            "biobert-bench",
            "--genes",
            "IDH1,IDH2",
            "--mode",
            "jaccard",
            "--cache-dir",
            str(session_biobert_cache),
            "--out-json",
            str(out / "biobert.json"),
        ],
        cwd=tmp_path,
        timeout=90,
    )
    assert r3.returncode == 0, r3.stderr

    r4 = run_neuro_suite(
        [
            "clash-audit",
            "vorasidenib",
            "dexamethasone",
            "levetiracetam",
            "--out-json",
            str(out / "clash.json"),
        ],
        cwd=tmp_path,
        timeout=60,
    )
    assert r4.returncode == 0, r4.stderr

    r5 = run_neuro_suite(
        [
            "bbb-miner",
            "--targets",
            "KDR,EGFR",
            "--min-mpo",
            "4.0",
            "--top-check",
            "2",
            "--out-json",
            str(out / "bbb.json"),
        ],
        cwd=tmp_path,
        timeout=180,
    )
    assert r5.returncode == 0, r5.stderr

    for jf in ("dossier.json", "trials.json", "biobert.json", "clash.json", "bbb.json"):
        assert_envelope(json.loads((out / jf).read_text(encoding="utf-8")))
    assert_1page_pdf(out / "trials.pdf")
    assert "vorasidenib" in (out / "dossier.json").read_text(encoding="utf-8").lower()
    assert "vorasidenib" in (out / "clash.json").read_text(encoding="utf-8").lower()
    assert_no_em_dash((out / "dossier.md").read_text(encoding="utf-8"))


@pytest.mark.tier4
@pytest.mark.live_api
@pytest.mark.slow
def test_t4_02_meningioma_missouri_midwest_repurposing_workflow(tmp_path: Path) -> None:
    out = tmp_path / "t4_02"
    out.mkdir()

    r1 = run_neuro_suite(
        [
            "dossier",
            "--subtype",
            "meningioma",
            "--region",
            "Midwest",
            "--state",
            "MO",
            "--out-json",
            str(out / "mo_dossier.json"),
        ],
        cwd=tmp_path,
        env_overrides=offline_env(),
    )
    assert r1.returncode == 0, r1.stderr

    r2 = run_neuro_suite(
        [
            "trials",
            "--tumor",
            "meningioma",
            "--state",
            "MO",
            "--limit",
            "10",
            "--out-json",
            str(out / "mo_trials.json"),
        ],
        cwd=tmp_path,
        timeout=60,
    )
    assert r2.returncode == 0, r2.stderr

    r3 = run_neuro_suite(
        [
            "bbb-miner",
            "--targets",
            "PTK2,SMO,AKT1,SSTR2",
            "--min-mpo",
            "4.0",
            "--top-check",
            "3",
            "--out-json",
            str(out / "meningioma_bbb.json"),
        ],
        cwd=tmp_path,
        timeout=180,
    )
    assert r3.returncode == 0, r3.stderr

    r4 = run_neuro_suite(
        [
            "clash-audit",
            "dexamethasone",
            "topiramate",
            "sumatriptan",
            "--out-json",
            str(out / "med_clash.json"),
        ],
        cwd=tmp_path,
        timeout=60,
    )
    assert r4.returncode == 0, r4.stderr

    mo_trials = json.loads((out / "mo_trials.json").read_text(encoding="utf-8"))
    assert int(mo_trials["match_count"]) >= 0
    bbb_data = json.loads((out / "meningioma_bbb.json").read_text(encoding="utf-8"))
    for h in bbb_data.get("hits", []):
        assert float(h["cns_mpo"]) >= 4.0
    clash_data = json.loads((out / "med_clash.json").read_text(encoding="utf-8"))
    assert any(p.get("fda_set_id") for p in clash_data.get("drug_profiles", []))
    for jf in ("mo_dossier.json", "mo_trials.json", "meningioma_bbb.json", "med_clash.json"):
        assert_envelope(json.loads((out / jf).read_text(encoding="utf-8")))


@pytest.mark.tier4
@pytest.mark.live_api
@pytest.mark.desktop_dry_run
def test_t4_03_migraine_acute_relief_and_1page_clinician_visit_prep(tmp_path: Path) -> None:
    before = snapshot_live_desktop()
    out = tmp_path / "t4_03"
    out.mkdir()
    db_path = out / "diary.sqlite"
    sf = out / "shield.json"

    assert run_neuro_suite(["timeline", "init", "--db", str(db_path)], cwd=tmp_path, env_overrides=offline_env()).returncode == 0
    assert run_neuro_suite(["timeline", "import-json", "--db", str(db_path), "--input", str(TIMELINE_DEMO_E2E)], cwd=tmp_path, env_overrides=offline_env()).returncode == 0
    assert run_neuro_suite(
        [
            "timeline",
            "log-headache",
            "--db",
            str(db_path),
            "--timestamp",
            "2026-11-27T14:00:00Z",
            "--severity",
            "8",
            "--aura",
            "--triggers",
            "screen_glare",
        ],
        cwd=tmp_path,
        env_overrides=offline_env(),
    ).returncode == 0

    r_sum = run_neuro_suite(
        ["timeline", "summary", "--db", str(db_path), "--days", "30", "--out-json", str(out / "summary.json")],
        cwd=tmp_path,
        env_overrides=offline_env(),
    )
    assert r_sum.returncode == 0, r_sum.stderr
    s_data = json.loads((out / "summary.json").read_text(encoding="utf-8"))
    assert_envelope(s_data)
    assert int(s_data["headache_count"]) == 5

    r_pdf = run_neuro_suite(
        ["timeline", "export-pdf", "--db", str(db_path), "--out-pdf", str(out / "clinician_visit.pdf"), "--label", "DEMO_CASE_01"],
        cwd=tmp_path,
        env_overrides=offline_env(),
    )
    assert r_pdf.returncode == 0, r_pdf.stderr
    pdf_txt = assert_1page_pdf(out / "clinician_visit.pdf")
    assert "DEMO_CASE_01" in pdf_txt
    assert_no_pii(pdf_txt)

    r_cl = run_neuro_suite(
        [
            "clash-audit",
            "rimegepant",
            "sumatriptan",
            "topiramate",
            "dexamethasone",
            "--out-json",
            str(out / "clash.json"),
        ],
        cwd=tmp_path,
        timeout=60,
    )
    assert r_cl.returncode == 0, r_cl.stderr
    assert_envelope(json.loads((out / "clash.json").read_text(encoding="utf-8")))

    r_on = run_neuro_suite(
        ["shield", "--on", "--level", "deep", "--max-vol", "0.35", "--dry-run", "--state-file", str(sf)],
        cwd=tmp_path,
        env_overrides=offline_env(),
    )
    assert r_on.returncode == 0, r_on.stderr
    assert_envelope(parse_json_output(r_on))
    r_st = run_neuro_suite(
        ["shield", "--status", "--dry-run", "--state-file", str(sf)],
        cwd=tmp_path,
        env_overrides=offline_env(),
    )
    assert r_st.returncode == 0, r_st.stderr
    st_data = parse_json_output(r_st)
    assert_envelope(st_data)
    assert int(st_data["target_temp_k"]) == 1850
    assert abs(float(st_data["target_max_vol"]) - 0.35) < 1e-6
    r_off = run_neuro_suite(
        ["shield", "--off", "--dry-run", "--state-file", str(sf)],
        cwd=tmp_path,
        env_overrides=offline_env(),
    )
    assert r_off.returncode == 0, r_off.stderr
    assert_envelope(parse_json_output(r_off))
    assert_desktop_unchanged(before)


@pytest.mark.tier4
@pytest.mark.live_api
def test_t4_04_zero_cloud_longitudinal_mri_diff_and_edema_workflow(
    tmp_path: Path, session_public_mri_dir: Path
) -> None:
    out = tmp_path / "t4_04"
    out.mkdir()

    r_fetch = run_neuro_suite(
        [
            "mri-diff",
            "--fetch-public",
            "niivue-t1-gd",
            "--cache-dir",
            str(session_public_mri_dir),
            "--out-json",
            str(out / "fetch.json"),
        ],
        cwd=tmp_path,
        timeout=120,
    )
    assert r_fetch.returncode == 0, r_fetch.stderr
    fetch_data = parse_json_output(r_fetch, out / "fetch.json")
    assert_envelope(fetch_data)

    b_path = fetch_data.get("baseline_path")
    f_path = fetch_data.get("followup_path")
    if not (b_path and f_path and Path(b_path).exists() and Path(f_path).exists()):
        niftis = sorted(session_public_mri_dir.rglob("*.nii*"))
        assert len(niftis) >= 2, f"Expected >=2 cached NIfTI files in {session_public_mri_dir}"
        b_path, f_path = str(niftis[0]), str(niftis[1])

    r_diff = run_neuro_suite(
        [
            "mri-diff",
            "--baseline",
            str(b_path),
            "--followup",
            str(f_path),
            "--report-text",
            "Vasogenic edema with minimal mass effect and no midline shift.",
            "--out-json",
            str(out / "diff.json"),
            "--out-md",
            str(out / "diff.md"),
            "--out-png",
            str(out / "diff.png"),
        ],
        cwd=tmp_path,
        env_overrides=offline_env(),
    )
    assert r_diff.returncode == 0, r_diff.stderr
    assert_envelope(parse_json_output(r_diff, out / "diff.json"))
    assert_valid_png(out / "diff.png")
    md_text = (out / "diff.md").read_text(encoding="utf-8")
    assert_no_em_dash(md_text)
    for term in ("vasogenic edema", "mass effect", "midline shift"):
        assert term in md_text.lower()
    assert "not a clinical" in md_text.lower() or "not medical advice" in md_text.lower()

    r_dos = run_neuro_suite(
        ["dossier", "--subtype", "edema_headache", "--out-json", str(out / "edema_dossier.json")],
        cwd=tmp_path,
        env_overrides=offline_env(),
    )
    assert r_dos.returncode == 0, r_dos.stderr
    assert_envelope(parse_json_output(r_dos, out / "edema_dossier.json"))

    db_path = out / "tl.sqlite"
    assert run_neuro_suite(["timeline", "init", "--db", str(db_path)], cwd=tmp_path, env_overrides=offline_env()).returncode == 0
    assert run_neuro_suite(["timeline", "import-json", "--db", str(db_path), "--input", str(TIMELINE_DEMO_E2E)], cwd=tmp_path, env_overrides=offline_env()).returncode == 0
    assert run_neuro_suite(["timeline", "summary", "--db", str(db_path), "--out-json", str(out / "tl_sum.json")], cwd=tmp_path, env_overrides=offline_env()).returncode == 0


@pytest.mark.tier4
@pytest.mark.live_api
def test_t4_05_release_compliance_diagnostics_and_r2_r3_audit(tmp_path: Path) -> None:
    r_info = run_neuro_suite(["info", "--json"], cwd=tmp_path, env_overrides=offline_env())
    assert r_info.returncode == 0, r_info.stderr
    assert_envelope(parse_json_output(r_info))

    r_doc = run_neuro_suite(["doctor", "--json", "--ping-apis"], cwd=tmp_path, timeout=60)
    assert r_doc.returncode == 0, r_doc.stderr
    assert_envelope(parse_json_output(r_doc))

    for shim in STANDALONE_SHIMS:
        r_sh = run_legacy_shim(shim, ["--help"], cwd=tmp_path, env_overrides=offline_env())
        assert r_sh.returncode == 0, f"{shim} --help failed: {r_sh.stderr}"
        assert_no_em_dash(r_sh.stdout + r_sh.stderr, context=shim)

    readme = REAL_TOOLS_DIR / "README.md"
    assert readme.exists(), "README.md missing"
    readme_txt = readme.read_text(encoding="utf-8")
    plain_readme = re.sub(r"[*_`]+", "", readme_txt.lower())
    assert (
        "not medical advice" in plain_readme
        or "does not provide medical advice" in plain_readme
        or bool(re.search(r"\bnot\b(?:\s+\w+){0,3}\s+medical\s+advice\b", plain_readme))
    ), "README.md missing explicit non-clinical 'not medical advice' disclaimer"
    for sub in BUILD_8_SUBCOMMANDS:
        assert sub in readme_txt

    forbidden_refs = (
        "db7253a0-be67-4b37-9657-d0490f0a4425/scratch/" + "zoe" + "_docs",
        "renaissance" + "-orbit",
        "SHA256SUMS" + ".orbit",
    )
    sealed_dir = Path("/home/cowboy/.gemini/antigravity-cli/brain/db7253a0-be67-4b37-9657-d0490f0a4425/scratch") / ("zoe" + "_docs")
    mtime_before = os.stat(sealed_dir).st_mtime_ns if sealed_dir.exists() else None

    for ext in ("*.py", "*.md", "*.json"):
        for path in REAL_TOOLS_DIR.rglob(ext):
            rel_parts = path.relative_to(REAL_TOOLS_DIR).parts
            if any(
                part in {"tests_e2e", "__pycache__", ".pytest_cache"} or part.endswith(".egg-info")
                for part in rel_parts
            ):
                continue
            txt = path.read_text(encoding="utf-8")
            assert_no_em_dash(txt, context=str(path))
            if "tests" in rel_parts:
                continue
            assert_no_sentience(txt, context=str(path))
            for needle in forbidden_refs:
                assert needle not in txt, f"Forbidden R3 reference {needle!r} in {path}"

    if mtime_before is not None:
        assert os.stat(sealed_dir).st_mtime_ns == mtime_before


@pytest.mark.tier4
@pytest.mark.offline
@pytest.mark.desktop_dry_run
def test_t4_06_air_gapped_offline_continuity_workflow(
    tmp_path: Path, session_mri_cache: dict[str, Path]
) -> None:
    before = snapshot_live_desktop()
    out = tmp_path / "t4_06"
    out.mkdir()
    env = offline_env()

    assert_envelope(parse_json_output(run_neuro_suite(["info", "--json"], cwd=tmp_path, env_overrides=env)))
    assert_envelope(parse_json_output(run_neuro_suite(["doctor", "--json"], cwd=tmp_path, env_overrides=env)))

    r_tr = run_neuro_suite(
        [
            "trials",
            "--tumor",
            "glioma",
            "--cache",
            str(DOSSIER_DIR / "clinical_trials_live.json"),
            "--out-json",
            str(out / "trials_cached.json"),
        ],
        cwd=tmp_path,
        env_overrides=env,
    )
    assert r_tr.returncode == 0, r_tr.stderr
    assert_envelope(parse_json_output(r_tr, out / "trials_cached.json"))

    r_dos = run_neuro_suite(
        ["dossier", "--subtype", "gbm", "--out-json", str(out / "gbm_dossier.json")],
        cwd=tmp_path,
        env_overrides=env,
    )
    assert r_dos.returncode == 0, r_dos.stderr
    assert_envelope(parse_json_output(r_dos, out / "gbm_dossier.json"))

    db_path = out / "airgap.sqlite"
    assert run_neuro_suite(["timeline", "init", "--db", str(db_path)], cwd=tmp_path, env_overrides=env).returncode == 0
    assert run_neuro_suite(["timeline", "import-json", "--db", str(db_path), "--input", str(TIMELINE_DEMO_E2E)], cwd=tmp_path, env_overrides=env).returncode == 0
    assert run_neuro_suite(["timeline", "export-pdf", "--db", str(db_path), "--out-pdf", str(out / "tl.pdf"), "--label", "DEMO_CASE_01"], cwd=tmp_path, env_overrides=env).returncode == 0
    assert_1page_pdf(out / "tl.pdf")

    r_mri = run_neuro_suite(
        [
            "mri-diff",
            "--baseline",
            str(session_mri_cache["baseline"]),
            "--followup",
            str(session_mri_cache["followup"]),
            "--out-json",
            str(out / "mri.json"),
            "--out-png",
            str(out / "mri.png"),
        ],
        cwd=tmp_path,
        env_overrides=env,
    )
    assert r_mri.returncode == 0, r_mri.stderr
    assert_envelope(parse_json_output(r_mri, out / "mri.json"))
    assert_valid_png(out / "mri.png")

    sf = out / "shield.json"
    r_on = run_neuro_suite(["shield", "--on", "--dry-run", "--state-file", str(sf)], cwd=tmp_path, env_overrides=env)
    assert r_on.returncode == 0, r_on.stderr
    assert_envelope(parse_json_output(r_on))
    r_st = run_neuro_suite(["shield", "--status", "--dry-run", "--state-file", str(sf)], cwd=tmp_path, env_overrides=env)
    assert r_st.returncode == 0, r_st.stderr
    assert_envelope(parse_json_output(r_st))
    r_off = run_neuro_suite(["shield", "--off", "--dry-run", "--state-file", str(sf)], cwd=tmp_path, env_overrides=env)
    assert r_off.returncode == 0, r_off.stderr
    assert_envelope(parse_json_output(r_off))
    assert_desktop_unchanged(before)
