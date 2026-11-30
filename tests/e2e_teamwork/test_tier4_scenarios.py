"""Tier 4: Realistic multi-feature end-to-end workload scenarios (6 scenarios)."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from .conftest import (
    PPTX_DELIVERABLE_PATH,
    PROTECTED_BASELINE_DIGESTS,
    REAL_HOME,
    REPO_ROOT,
    TEAMWORK_DOC_PATH,
    assert_constitutional_metadata,
    assert_contract_constitutional_block,
    call_with_supported_kwargs,
    pick,
    require_contract,
)
from .helpers_teamwork import (
    SyntheticTeamGateway,
    compute_builtin_tree_digest,
    load_fake_honeycomb_registry,
    make_synthetic_room,
    render_pptx_to_pngs,
    run_honeycomb,
    run_stem_router,
    seed_synthetic_honeycomb_registry,
    seed_synthetic_transcript,
    sha256_file,
)


@pytest.mark.tier4
@pytest.mark.f1
@pytest.mark.f2
@pytest.mark.f4
@pytest.mark.f7
def test_t4_scenario1_offline_security_audit_workflow(
    isolated_home: Path,
    isolated_honeycomb_env: dict[str, str],
) -> None:
    """Scenario 1: zoe_stem_router -> HexCollaborationMesh roundtable -> Honeycomb brief."""
    stem_res = run_stem_router(
        ["--prompt", "Run offline security audit across hex mesh", "--offline-only", "--multi-file", "--json"],
        env=isolated_honeycomb_env,
    )
    assert stem_res.returncode == 0, stem_res.stderr
    stem_json = json.loads(stem_res.stdout)
    assert stem_json["offline_teamwork_available"] is True

    hex_mod = require_contract("guiai.gem.zoe_hex_mesh", req_id="T4-S1")
    rt_fn = require_contract("guiai.gem.zoe_teamwork_roundtable", "run_hex_roundtable", req_id="T4-S1")
    mesh = hex_mod.build_default_zoe_mesh()
    rt_res = call_with_supported_kwargs(rt_fn, mesh, "Offline security audit council", ticks=2)
    assert_constitutional_metadata(rt_res, require_offline=True)

    seed_synthetic_honeycomb_registry(isolated_home)
    hc_res = run_honeycomb(
        ["roundtable", "create", "sec-audit-rt", "--petals", "alpha_zoe", "beta_mono"],
        env=isolated_honeycomb_env,
    )
    assert hc_res.returncode == 0, hc_res.stderr
    reg = load_fake_honeycomb_registry(isolated_home)
    assert Path(reg["roundtables"]["sec-audit-rt"]["brief_path"]).is_file()


@pytest.mark.tier4
@pytest.mark.f1
@pytest.mark.f2
@pytest.mark.f3
@pytest.mark.f7
def test_t4_scenario2_multi_peer_bridge_and_pre_quorum_dissent(tmp_path: Path) -> None:
    """Scenario 2: Stem plan -> CollaborationBridge dissent -> SharedReasoningOrchestrator pre-quorum."""
    stem_mod = require_contract("zoe_autonomy.stem_layering", req_id="T4-S2")
    collab_mod = require_contract("zoe_autonomy.collaboration", req_id="T4-S2")
    orch_mod = require_contract("zoe_autonomy.shared_reasoning.orchestrator", req_id="T4-S2")
    dissent_cls = require_contract("guiai.gem.zoe_teamwork_roundtable", "HexDissentRecord", req_id="T4-S2")

    decision = stem_mod.route_stem("Audit multi-peer quorum dissent", offline_only=True, multi_file=True)
    assert pick(decision, "offline_teamwork_available") is True

    bridge = collab_mod.CollaborationBridge(gateway=SyntheticTeamGateway(), agent_id="kimi")
    ev = bridge.evaluate_team(
        "Assess peer disagreement",
        peer_distributions=[[0.75, 0.15, 0.10], [0.55, 0.35, 0.10]],
    )
    assert pick(ev, "theorem15_consensus", default=None) or pick(ev["measurement"], "theorem15_consensus")

    dissent = call_with_supported_kwargs(
        dissent_cls, agent_or_sister="mono", sister="mono", position="Preserve minority risk", confidence=0.7, reason="Tail risk"
    )
    assert pick(dissent, "position")

    orch = orch_mod.SharedReasoningOrchestrator(mode="offline", offline_only=True, probe_local=False, state_dir=tmp_path / "sr_s2")
    rep = orch.run(orch_mod.SharedReasoningTaskSpec(prompt="Synthesize pre-quorum consensus", evolve_generations=1, counterpoint_rounds=1, enable_gem_desktop=False))
    assert rep.blackboard_integrity.get("valid") is True or rep.blackboard_integrity.get("ok") is True
    assert_constitutional_metadata(rep.to_dict() if hasattr(rep, "to_dict") else vars(rep), require_offline=True)


@pytest.mark.tier4
@pytest.mark.f4
@pytest.mark.f5
@pytest.mark.f7
def test_t4_scenario3_honeycomb_conflict_to_workbench_seventh_pane(
    isolated_home: Path,
    isolated_honeycomb_env: dict[str, str],
    tmp_path: Path,
) -> None:
    """Scenario 3: Overlapping petal files -> roundtable conflict -> Workbench 7th pane export."""
    r1 = make_synthetic_room("PETAL ONE", sister="zoe", color="amber")
    r2 = make_synthetic_room("PETAL TWO", sister="gemma", color="pink")
    seed_synthetic_honeycomb_registry(isolated_home, {"petal_1": r1, "petal_2": r2})
    seed_synthetic_transcript(isolated_home, r1["conversation_id"], "Edit shared mesh", "Touched guiai-lab/guiai/gem/zoe_hex_mesh.py")
    seed_synthetic_transcript(isolated_home, r2["conversation_id"], "Audit shared mesh", "Touched guiai-lab/guiai/gem/zoe_hex_mesh.py")

    for key in ("petal_1", "petal_2"):
        c_res = run_honeycomb(
            ["capsule", key, "--from-transcript", "--file", "guiai-lab/guiai/gem/zoe_hex_mesh.py"],
            env=isolated_honeycomb_env,
        )
        assert c_res.returncode == 0, c_res.stderr

    rt_res = run_honeycomb(["roundtable", "create", "overlap-rt", "--petals", "petal_1", "petal_2"], env=isolated_honeycomb_env)
    assert rt_res.returncode == 0, rt_res.stderr
    reg = load_fake_honeycomb_registry(isolated_home)
    assert reg["roundtables"]["overlap-rt"].get("conflicts")

    wb_mod = require_contract("guiai.gem.zoe_gem_workbench", req_id="T4-S3")
    aes_mod = require_contract("guiai.gem.seasip_gem", req_id="T4-S3")
    wb = wb_mod.create_workbench()
    wb.import_petal_capsules(isolated_home / ".gemini" / "config" / "honeycomb_rooms.json")
    assert "overlap-rt" in wb.snapshot_state()["honeycomb_roundtables"]
    raw_gem = wb.export_gem_metafile(tmp_path / "s3.gem")
    assert aes_mod.verify_seasip_gem_metafile(raw_gem)["valid"] is True
    assert "<svg" in wb.render_svg()


@pytest.mark.tier4
@pytest.mark.f1
@pytest.mark.f2
@pytest.mark.f3
@pytest.mark.f4
def test_t4_scenario4_echo_chamber_and_rogue_peer_defense(
    isolated_home: Path,
    isolated_honeycomb_env: dict[str, str],
) -> None:
    """Scenario 4: Echo-chamber and rogue vectors trigger warnings/abstentions across layers."""
    cons_mod = require_contract("guiai.gem.kloster_multi_agent_consensus", req_id="T4-S4")
    collab_mod = require_contract("zoe_autonomy.collaboration", req_id="T4-S4")
    stem_mod = require_contract("zoe_autonomy.stem_layering", req_id="T4-S4")

    echo = cons_mod.evaluate_consensus_arbitration([[0.85, 0.15], [0.85, 0.15], [0.85, 0.15]])
    assert echo["verdict"] == "ECHO_CHAMBER_WARNING"

    bridge = collab_mod.CollaborationBridge(gateway=SyntheticTeamGateway(), agent_id="kimi")
    rogue_res = bridge.evaluate_team("Rogue test", peer_distributions=[[0.99, 0.01, 0.0], [0.0, 0.01, 0.99]])
    cons = pick(rogue_res, "theorem15_consensus", default=None) or pick(rogue_res["measurement"], "theorem15_consensus")
    assert cons["verdict"] == "ABSTAIN" and rogue_res["consult_team"] is False and rogue_res["abstained"] is True

    dec = stem_mod.route_stem("Defense check", offline_only=True, quorum_distributions=[[0.99, 0.01], [0.01, 0.99]])
    assert dec.quorum_arbitration is not None

    seed_synthetic_honeycomb_registry(isolated_home)
    hc_res = run_honeycomb(["roundtable", "create", "defense-rt", "--petals", "alpha_zoe", "beta_mono"], env=isolated_honeycomb_env)
    assert hc_res.returncode == 0


@pytest.mark.tier4
@pytest.mark.f6
@pytest.mark.f7
def test_t4_scenario5_deliverables_render_and_invariant_pipeline(tmp_path: Path) -> None:
    """Scenario 5: Full doc + .pptx LibreOffice/pdftoppm render + invariant & elegance audit."""
    from PIL import Image, ImageStat

    assert TEAMWORK_DOC_PATH.is_file() and PPTX_DELIVERABLE_PATH.is_file()
    pngs = render_pptx_to_pngs(PPTX_DELIVERABLE_PATH, tmp_path / "s5_slides", dpi=100)
    assert len(pngs) >= 6
    for png in pngs:
        with Image.open(png) as img:
            assert max(ImageStat.Stat(img.convert("RGB")).stddev) > 1.0

    elegance = require_contract("guiai.gem.code_elegance_analyzer", req_id="T4-S5")
    rep = elegance.audit_zoe_monorepo_elegance(REPO_ROOT)
    assert rep["all_verified"] is True
    assert sha256_file(REAL_HOME / ".gemini" / "antigravity-cli" / "settings.json") == PROTECTED_BASELINE_DIGESTS["settings_json"]
    assert compute_builtin_tree_digest(REAL_HOME / ".gemini" / "antigravity-cli" / "builtin") == PROTECTED_BASELINE_DIGESTS["builtin_tree"]


@pytest.mark.tier4
@pytest.mark.f1
@pytest.mark.f2
@pytest.mark.f3
@pytest.mark.f4
@pytest.mark.f5
@pytest.mark.f6
@pytest.mark.f7
def test_t4_scenario6_full_cross_ecosystem_teamwork_loop(
    isolated_home: Path,
    isolated_honeycomb_env: dict[str, str],
    tmp_path: Path,
) -> None:
    """Scenario 6: Closed loop from Honeycomb route -> Stem -> Mesh -> Bridge -> Orchestrator -> Workbench -> Close."""
    seed_synthetic_honeycomb_registry(isolated_home)
    r_route = run_honeycomb(["route", "Cross-ecosystem teamwork synthesis", "--json"], env=isolated_honeycomb_env)
    assert r_route.returncode == 0, r_route.stderr

    stem_mod = require_contract("zoe_autonomy.stem_layering", req_id="T4-S6")
    stem_dec = stem_mod.route_stem("Cross-ecosystem teamwork synthesis", offline_only=True, multi_file=True)
    assert pick(stem_dec, "offline_teamwork_available") is True

    hex_mod = require_contract("guiai.gem.zoe_hex_mesh", req_id="T4-S6")
    rt_fn = require_contract("guiai.gem.zoe_teamwork_roundtable", "run_hex_roundtable", req_id="T4-S6")
    rt_res = call_with_supported_kwargs(rt_fn, hex_mod.build_default_zoe_mesh(), "Closed-loop synthesis", ticks=2)
    assert_constitutional_metadata(rt_res, require_offline=True)

    collab_mod = require_contract("zoe_autonomy.collaboration", req_id="T4-S6")
    bridge = collab_mod.CollaborationBridge(gateway=SyntheticTeamGateway(), agent_id="kimi")
    ev = bridge.evaluate_team("Closed-loop quorum", peer_distributions=[[0.72, 0.18, 0.10], [0.62, 0.28, 0.10]])
    cons = pick(ev, "theorem15_consensus", default=None) or pick(ev["measurement"], "theorem15_consensus")

    orch_mod = require_contract("zoe_autonomy.shared_reasoning.orchestrator", req_id="T4-S6")
    orch = orch_mod.SharedReasoningOrchestrator(mode="offline", offline_only=True, probe_local=False, state_dir=tmp_path / "sr_s6")
    rep = orch.run(orch_mod.SharedReasoningTaskSpec(prompt="Closed-loop orchestrator", evolve_generations=1, counterpoint_rounds=1, enable_gem_desktop=False))
    assert rep.blackboard_integrity.get("valid") is True or rep.blackboard_integrity.get("ok") is True

    wb_mod = require_contract("guiai.gem.zoe_gem_workbench", req_id="T4-S6")
    wb = wb_mod.create_workbench()
    assert wb.snapshot_state()["window_count"] == 7

    run_honeycomb(["roundtable", "create", "loop-rt", "--petals", "alpha_zoe", "beta_mono"], env=isolated_honeycomb_env)
    close_res = run_honeycomb(["roundtable", "close", "loop-rt", "--decision", f"Verdict={cons['verdict']}"], env=isolated_honeycomb_env)
    assert close_res.returncode == 0
    cap_res = run_honeycomb(["capsule", "alpha_zoe", "--summary", "Closed loop completed"], env=isolated_honeycomb_env)
    assert cap_res.returncode == 0
    cap = load_fake_honeycomb_registry(isolated_home)["rooms"]["alpha_zoe"]["capsule"]
    assert_contract_constitutional_block(cap["constitutional"])
    assert TEAMWORK_DOC_PATH.is_file() and PPTX_DELIVERABLE_PATH.is_file()
