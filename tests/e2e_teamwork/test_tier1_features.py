"""Tier 1: Isolated happy-path E2E tests across Features F1-F7 (37 tests)."""

from __future__ import annotations

import json
from pathlib import Path
import uuid

import pytest

from .conftest import (
    CANONICAL_SISTER_COORDS,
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
    extract_pptx_slide_texts,
    load_fake_honeycomb_registry,
    load_honeycomb_module_isolated,
    make_synthetic_room,
    render_pptx_to_pngs,
    run_honeycomb,
    run_stem_router,
    run_title_sh,
    run_unified_cli,
    seed_synthetic_honeycomb_registry,
    seed_synthetic_transcript,
    sha256_file,
)


# ---------------------------------------------------------------------------
# F1: Canonical 9-Sister Parity & Offline Stem-Layering Teamwork Routing (5)
# ---------------------------------------------------------------------------


@pytest.mark.tier1
@pytest.mark.f1
def test_f1_nine_sisters_canonical_parity(isolated_home: Path) -> None:
    """All 9 sisters match canonical names, slots, coords, and honeycomb role parity."""
    sisters_mod = require_contract("guiai.gem.zoe_sisters", req_id="F1")
    sisters = sisters_mod.list_sisters()
    assert len(sisters) == 9
    assert [s.slot for s in sisters] == list(range(1, 10))
    names = [s.name.lower() for s in sisters]
    assert set(names) == set(CANONICAL_SISTER_COORDS.keys())
    honeycomb_mod = load_honeycomb_module_isolated(isolated_home)
    hc_sisters = honeycomb_mod.SISTERS
    assert set(hc_sisters.keys()) == set(CANONICAL_SISTER_COORDS.keys())
    for key, coord in CANONICAL_SISTER_COORDS.items():
        assert tuple(pick(hc_sisters[key], "coords", "coord")) == coord
    assert "safe-mode" in hc_sisters["eliza"]["role"].lower() or "gear-1" in hc_sisters["eliza"]["role"].lower()


@pytest.mark.tier1
@pytest.mark.f1
def test_f1_route_prompt_to_sister_offline_zero_cost() -> None:
    """route_prompt_to_sister returns lead/support/verifier and zero cloud cost."""
    sisters_mod = require_contract("guiai.gem.zoe_sisters", req_id="F1")
    res = sisters_mod.route_prompt_to_sister("Audit formal proof invariants and hex mesh layout")
    assert res["lead"].name and res["support"].name and res["verifier"].name
    assert len(res["route_sha256"]) in (16, 64)
    assert res["tokens_used"] == 0
    assert float(res["cloud_cost_usd"]) == 0.0
    assert_constitutional_metadata(res, require_offline=True)


@pytest.mark.tier1
@pytest.mark.f1
def test_f1_stem_layering_offline_teamwork_plan() -> None:
    """Offline route_stem exposes offline_teamwork_available and Contract #4 teamwork_plan."""
    stem_mod = require_contract("zoe_autonomy.stem_layering", req_id="F1")
    decision = stem_mod.route_stem(
        "Coordinate multi-file formal audit and hex mesh layout offline",
        offline_only=True,
        local_qwen_available=False,
        multi_file=True,
        files_count=4,
    )
    assert decision.selected_tier == "gear1_eliza"
    assert pick(decision, "offline_teamwork_available") is True
    plan = pick(decision, "teamwork_plan")
    assert isinstance(plan, dict)
    assert pick(plan, "mode") in ("offline_sister_council", "hybrid_team", "solo")
    assert pick(plan, "lead_sister") and pick(plan, "support_sister") and pick(plan, "verifier_sister")
    assert pick(plan, "hex_route") and pick(plan, "recommended_chairs")
    assert_constitutional_metadata(decision.to_dict(), require_offline=True)


@pytest.mark.tier1
@pytest.mark.f1
def test_f1_stem_layering_online_hybrid_plan() -> None:
    """Non-offline multi-file route_stem builds hybrid teamwork_plan preserving teamwork_recommended."""
    stem_mod = require_contract("zoe_autonomy.stem_layering", req_id="F1")
    decision = stem_mod.route_stem(
        "Refactor shared reasoning orchestrator and workbench panes across 6 files",
        offline_only=False,
        privacy_sensitive=False,
        local_qwen_available=True,
        multi_file=True,
        files_count=6,
    )
    assert hasattr(decision, "teamwork_recommended")
    plan = pick(decision, "teamwork_plan")
    assert isinstance(plan, dict) and pick(plan, "mode") in ("offline_sister_council", "hybrid_team")
    data = decision.to_dict()
    assert "teamwork_plan" in data and "offline_teamwork_available" in data


@pytest.mark.tier1
@pytest.mark.f1
def test_f1_zoe_stem_router_cli_offline_json(isolated_honeycomb_env: dict[str, str]) -> None:
    """zoe_stem_router.py --offline-only --multi-file --json emits valid JSON teamwork plan."""
    res = run_stem_router(
        ["--prompt", "Verify hex mesh and stem routing", "--offline-only", "--multi-file", "--json"],
        env=isolated_honeycomb_env,
    )
    assert res.returncode == 0, res.stderr
    payload = json.loads(res.stdout)
    assert payload["offline_teamwork_available"] is True
    assert isinstance(payload["teamwork_plan"], dict)
    assert payload["constitutional"]["external_actions"] == 0


# ---------------------------------------------------------------------------
# F2: Hex-Mesh Roundtable, Coupling, Theorem 15 & Art. IX.3 Dissent (5)
# ---------------------------------------------------------------------------


@pytest.mark.tier1
@pytest.mark.f2
def test_f2_default_hex_mesh_topology_and_shared_walls() -> None:
    """Default 9-sister mesh has 9 canonical coordinates, 16 shared walls, and intact hash chain."""
    hex_mod = require_contract("guiai.gem.zoe_hex_mesh", req_id="F2")
    mesh = hex_mod.build_default_zoe_mesh()
    assert len(mesh.cell_ids()) == 9
    assert len(mesh.shared_walls()) == 16
    for sister_id, expected_coord in CANONICAL_SISTER_COORDS.items():
        cell = mesh.cell(sister_id)
        assert (cell.coord.q, cell.coord.r) == expected_coord
    assert mesh.verify_integrity(raise_on_error=True)["ok"] is True


@pytest.mark.tier1
@pytest.mark.f2
def test_f2_typed_hex_handoff_and_dissent_ledger() -> None:
    """zoe_teamwork_roundtable provides HexHandoffPacket and HexDissentRecord with SHA-256."""
    pkt_cls = require_contract("guiai.gem.zoe_teamwork_roundtable", "HexHandoffPacket", req_id="F2")
    dissent_cls = require_contract("guiai.gem.zoe_teamwork_roundtable", "HexDissentRecord", req_id="F2")
    dissent = call_with_supported_kwargs(
        dissent_cls,
        agent_or_sister="mono",
        sister="mono",
        position="Hold release until Theorem 15 coherence >= 0.50",
        confidence=0.82,
        reason="Residual Brier variance",
    )
    pkt = call_with_supported_kwargs(
        pkt_cls,
        packet_id="pkt-f2-001",
        sender_sister="zoe",
        receiver_sister="mono",
        role="verifier",
        topic="Audit round 1",
        summary="Advisory synthesis packet",
        epistemic_lane="advisory_proposal",
        dissent=[dissent],
        confidence_vector=[0.6, 0.25, 0.15],
    )
    sha_val = pick(pkt, "sha256", "packet_sha256", default="")
    assert len(sha_val) == 64
    assert pick(pkt, "epistemic_lane") == "advisory_proposal"
    assert len(pick(pkt, "dissent")) >= 1


@pytest.mark.tier1
@pytest.mark.f2
def test_f2_coupled_tick_semantic_synthesis() -> None:
    """Neighbor message routing and step_coupled_tick yield semantic synthesis and valid trace."""
    hex_mod = require_contract("guiai.gem.zoe_hex_mesh", req_id="F2")
    mesh = hex_mod.build_default_zoe_mesh()
    msg = mesh.send_neighbor_message(
        "zoe",
        "gemma",
        "layout-review",
        {"epistemic_lane": "measurement", "note": "Check 16:9 canvas bounds"},
        epistemic_lane="measurement",
    )
    assert msg.sender_id == "zoe" and msg.receiver_id == "gemma"
    tick = mesh.step_coupled_tick()
    assert hex_mod.verify_trace_digest(tick, raise_on_error=True) is True
    assert len(tick.delivered_messages) >= 1


@pytest.mark.tier1
@pytest.mark.f2
def test_f2_run_hex_roundtable_and_theorem15_consensus() -> None:
    """run_hex_roundtable synthesizes sister council with Theorem 15 metrics and dissent ledger."""
    rt_fn = require_contract("guiai.gem.zoe_teamwork_roundtable", "run_hex_roundtable", req_id="F2")
    hex_mod = require_contract("guiai.gem.zoe_hex_mesh", req_id="F2")
    mesh = hex_mod.build_default_zoe_mesh()
    result = call_with_supported_kwargs(
        rt_fn,
        mesh,
        "Evaluate offline sister coupling and dissent preservation",
        ticks=2,
    )
    consensus = pick(result, "theorem15_consensus", "consensus")
    assert pick(consensus, "verdict") in ("COORDINATE_CONSENSUS", "ECHO_CHAMBER_WARNING", "ABSTAIN")
    assert float(pick(consensus, "d_k_disagreement", "d_k")) >= 0.0
    assert 0.0 <= float(pick(consensus, "coherence_c_k", "c_k")) <= 1.0
    assert "dissent" in result or hasattr(result, "dissent")
    assert_constitutional_metadata(result, require_offline=True)


@pytest.mark.tier1
@pytest.mark.f2
def test_f2_kloster_consensus_coordinate_verdict() -> None:
    """Diverse valid simplex vectors produce COORDINATE_CONSENSUS with zero abstention."""
    cons_mod = require_contract("guiai.gem.kloster_multi_agent_consensus", req_id="F2")
    res = cons_mod.evaluate_consensus_arbitration(
        [
            [0.72, 0.18, 0.10],
            [0.64, 0.26, 0.10],
            [0.58, 0.30, 0.12],
        ]
    )
    assert res["verdict"] == "COORDINATE_CONSENSUS"
    assert res["abstained"] is False
    assert res["echo_chamber_detected"] is False
    assert res["d_k_disagreement"] > 0.0


# ---------------------------------------------------------------------------
# F3: Multi-Peer CollaborationBridge & Pre-Quorum SharedReasoningOrchestrator (5)
# ---------------------------------------------------------------------------


@pytest.mark.tier1
@pytest.mark.f3
def test_f3_collaboration_bridge_evaluate_team_consensus() -> None:
    """CollaborationBridge.evaluate_team evaluates diverse peer distributions with Theorem 15."""
    collab_mod = require_contract("zoe_autonomy.collaboration", req_id="F3")
    gw = SyntheticTeamGateway()
    bridge = collab_mod.CollaborationBridge(gateway=gw, agent_id="kimi")
    assert hasattr(bridge, "evaluate_team"), "Missing CollaborationBridge.evaluate_team"
    res = bridge.evaluate_team(
        "Compare hex mesh and stem routing tradeoffs",
        evidence=[{"citation": "docs/CONSTITUTION.md", "content": "Advisory only", "coverage": 0.6, "score": 1.2}],
        peer_distributions=[[0.70, 0.20, 0.10], [0.60, 0.30, 0.10], [0.55, 0.35, 0.10]],
        include_sisters=True,
    )
    assert any(p.get("kind") == "sister" for p in res["peers"])
    cons = pick(res, "theorem15_consensus", default=None) or pick(pick(res, "measurement", default={}), "theorem15_consensus")
    assert pick(cons, "verdict") == "COORDINATE_CONSENSUS"


@pytest.mark.tier1
@pytest.mark.f3
def test_f3_collaboration_bridge_consult_team_synthetic_gateway() -> None:
    """CollaborationBridge.consult_team coordinates multi-peer consult via local synthetic gateway."""
    collab_mod = require_contract("zoe_autonomy.collaboration", req_id="F3")
    gw = SyntheticTeamGateway()
    bridge = collab_mod.CollaborationBridge(gateway=gw, agent_id="kimi")
    assert hasattr(bridge, "consult_team"), "Missing CollaborationBridge.consult_team"
    res = bridge.consult_team(
        "Review teamwork consensus handoff",
        evidence=[{"citation": "PROJECT.md", "content": "Contract 2", "coverage": 0.5, "score": 1.1}],
        peer_distributions=[[0.75, 0.15, 0.10], [0.65, 0.25, 0.10]],
        peer_agents=["kimi", "sage"],
    )
    assert res["status"] == "OK"
    assert {"kimi", "sage"} <= {r["peer_id"] for r in res["responses"]}
    assert pick(res, "persistent_transcript", default=False) is False
    assert len(gw.invocations) >= 1


@pytest.mark.tier1
@pytest.mark.f3
def test_f3_collaboration_bridge_save_and_verify_proof(tmp_path: Path) -> None:
    """CollaborationBridge.consult + save_proof produces verifiable SHA-256 collaboration proof."""
    collab_mod = require_contract("zoe_autonomy.collaboration", req_id="F3")
    bridge = collab_mod.CollaborationBridge(gateway=SyntheticTeamGateway(), agent_id="kimi")
    bridge.consult(
        "Summarize sister coordination",
        evidence=[{"citation": "README.md", "content": "Overview", "coverage": 0.5, "score": 1.1}],
    )
    saved = bridge.save_proof(tmp_path / "collab_proof.json")
    doc = json.loads(Path(saved["path"]).read_text(encoding="utf-8"))
    verified = collab_mod.verify_collaboration_proof(doc)
    assert verified["verified"] is True


@pytest.mark.tier1
@pytest.mark.f3
def test_f3_orchestrator_offline_pre_quorum_sister_routing(tmp_path: Path) -> None:
    """SharedReasoningOrchestrator runs offline with pre-quorum sister routing logged on blackboard."""
    orch_mod = require_contract("zoe_autonomy.shared_reasoning.orchestrator", req_id="F3")
    orch = orch_mod.SharedReasoningOrchestrator(
        mode="offline",
        offline_only=True,
        probe_local=False,
        state_dir=tmp_path / "sr_state",
    )
    spec = orch_mod.SharedReasoningTaskSpec(
        prompt="Verify offline pre-quorum sister routing and blackboard integrity",
        evolve_generations=1,
        counterpoint_rounds=1,
        enable_gem_desktop=False,
    )
    report = orch.run(spec)
    rep_dict = report.to_dict() if hasattr(report, "to_dict") else vars(report)
    pre_quorum = pick(
        rep_dict,
        "sister_council_metadata",
        "pre_quorum_sister_routing",
        "sister_routing",
        "sister_council",
        default=None,
    )
    assert pre_quorum is not None, "Missing pre-quorum sister routing trace on SharedReasoningRunReport"
    bb_integrity = pick(rep_dict, "blackboard_integrity", default={})
    assert bb_integrity.get("valid") is True or bb_integrity.get("ok") is True
    assert_constitutional_metadata(rep_dict, require_offline=True)


@pytest.mark.tier1
@pytest.mark.f3
def test_f3_epistemic_blackboard_four_lane_integrity(tmp_path: Path) -> None:
    """EpistemicBlackboard enforces 4-lane provenance and passes verify_integrity."""
    bb_mod = require_contract("zoe_autonomy.shared_reasoning.blackboard", req_id="F3")
    bb = bb_mod.EpistemicBlackboard(tmp_path / "bb_state")
    entry = bb.post_measurement(
        "hex_roundtable",
        "sister-consensus input",
        "theorem15",
        "roundtable",
        "offline measurement only",
        value={"d_k": 0.12, "c_k": 0.88},
    )
    bb.promote_to_evidence(entry.record_id, "mono_verifier", True, "Cross-checked by Mono and Sage independently")
    assert bb.verify_integrity(raise_on_error=True)["valid"] is True
    summary = bb.export_lane_summary()
    assert set(summary["lanes"].keys()) >= {"measurement", "evidence", "belief_update", "action_proposal"}


# ---------------------------------------------------------------------------
# F4: Honeycomb Rooms Capsules, Roundtable Lifecycle, Conflicts & Launch (6)
# ---------------------------------------------------------------------------


@pytest.mark.tier1
@pytest.mark.f4
def test_f4_honeycomb_amber_color_and_sister_parity(
    isolated_home: Path,
    isolated_honeycomb_env: dict[str, str],
) -> None:
    """honeycomb.py supports amber color/palette and aligns SISTERS roles with zoe_sisters."""
    hc = load_honeycomb_module_isolated(isolated_home)
    assert "amber" in hc.COLORS
    res = run_honeycomb(["setup-ptyxis"], env=isolated_honeycomb_env)
    assert res.returncode == 0, res.stderr
    amber_pal = isolated_home / ".local" / "share" / "org.gnome.Ptyxis" / "palettes" / "honeycomb-amber.palette"
    assert amber_pal.is_file()


@pytest.mark.tier1
@pytest.mark.f4
def test_f4_honeycomb_route_bridges_stem_to_petals(
    isolated_home: Path,
    isolated_honeycomb_env: dict[str, str],
) -> None:
    """honeycomb route maps a prompt onto registered synthetic petals in fake_home."""
    seed_synthetic_honeycomb_registry(isolated_home)
    res = run_honeycomb(
        ["route", "Formal audit of Theorem 15 proofs", "--json"],
        env=isolated_honeycomb_env,
    )
    assert res.returncode == 0, res.stderr
    assert "mono" in res.stdout.lower() or "sage" in res.stdout.lower() or "zoe" in res.stdout.lower()


@pytest.mark.tier1
@pytest.mark.f4
def test_f4_honeycomb_capsule_rich_constitutional_fields(
    isolated_home: Path,
    isolated_honeycomb_env: dict[str, str],
) -> None:
    """honeycomb capsule extracts files, decisions, epistemic_lane, sha256, and constitutional."""
    room = make_synthetic_room("PETAL ALPHA", sister="zoe", color="amber")
    seed_synthetic_honeycomb_registry(isolated_home, {"petal_alpha": room})
    seed_synthetic_transcript(
        isolated_home,
        room["conversation_id"],
        "Review guiai-lab/guiai/gem/zoe_hex_mesh.py and decide on Theorem 15 quorum.",
        "Decision: enforce advisory_proposal lane. Reference: https://example.org/spec/very/long/path/stays/intact",
    )
    res = run_honeycomb(
        [
            "capsule",
            "petal_alpha",
            "--from-transcript",
            "--file",
            "guiai-lab/guiai/gem/zoe_hex_mesh.py",
            "--idea",
            "Enforce Theorem 15 quorum",
        ],
        env=isolated_honeycomb_env,
    )
    assert res.returncode == 0, res.stderr
    reg = load_fake_honeycomb_registry(isolated_home)
    cap = reg["rooms"]["petal_alpha"]["capsule"]
    assert isinstance(cap, dict)
    assert "guiai-lab/guiai/gem/zoe_hex_mesh.py" in cap["files"]
    assert cap["epistemic_lane"] in ("advisory_proposal", "measurement", "evidence", "belief_update")
    assert len(cap["sha256"]) == 64
    assert_contract_constitutional_block(cap["constitutional"])


@pytest.mark.tier1
@pytest.mark.f4
def test_f4_honeycomb_roundtable_full_lifecycle(
    isolated_home: Path,
    isolated_honeycomb_env: dict[str, str],
) -> None:
    """Roundtable create -> attach -> refresh -> show -> detach -> close lifecycle completes cleanly."""
    seed_synthetic_honeycomb_registry(isolated_home)
    r1 = run_honeycomb(["roundtable", "create", "sync-rt", "--petals", "alpha_zoe", "beta_mono"], env=isolated_honeycomb_env)
    assert r1.returncode == 0, r1.stderr
    r2 = run_honeycomb(["roundtable", "attach", "sync-rt", "--petals", "gamma_sage"], env=isolated_honeycomb_env)
    assert r2.returncode == 0, r2.stderr
    r3 = run_honeycomb(["roundtable", "refresh", "sync-rt"], env=isolated_honeycomb_env)
    assert r3.returncode == 0, r3.stderr
    r4 = run_honeycomb(["roundtable", "show", "sync-rt"], env=isolated_honeycomb_env)
    assert r4.returncode == 0, r4.stderr
    r5 = run_honeycomb(["roundtable", "detach", "sync-rt", "--petal", "gamma_sage"], env=isolated_honeycomb_env)
    assert r5.returncode == 0, r5.stderr
    r6 = run_honeycomb(["roundtable", "close", "sync-rt", "--decision", "Ship M1-M3 contracts"], env=isolated_honeycomb_env)
    assert r6.returncode == 0, r6.stderr
    reg = load_fake_honeycomb_registry(isolated_home)
    rt = reg["roundtables"]["sync-rt"]
    assert rt["status"] == "closed" and rt.get("closed_at")
    assert any(
        item == "gamma_sage" or (isinstance(item, dict) and item.get("petal") == "gamma_sage")
        for item in rt.get("detached_petals", [])
    )


@pytest.mark.tier1
@pytest.mark.f4
def test_f4_honeycomb_map_multi_room_and_launch_dry_run(
    isolated_home: Path,
    isolated_honeycomb_env: dict[str, str],
) -> None:
    """map displays multiple rooms per hex cell and launch --dry-run uses safe quoting + palette."""
    rooms = {
        "zoe_main": make_synthetic_room("ZOE MAIN", sister="zoe", color="pink"),
        "zoe_side": make_synthetic_room("ZOE SIDE", sister="zoe", color="amber"),
    }
    seed_synthetic_honeycomb_registry(isolated_home, rooms)
    res_setup = run_honeycomb(["setup-ptyxis"], env=isolated_honeycomb_env)
    assert res_setup.returncode == 0, res_setup.stderr
    res_map = run_honeycomb(["map"], env=isolated_honeycomb_env)
    assert res_map.returncode == 0, res_map.stderr
    assert "zoe_main" in res_map.stdout and "zoe_side" in res_map.stdout
    res_launch = run_honeycomb(["launch", "zoe_side", "--dry-run"], env=isolated_honeycomb_env)
    assert res_launch.returncode == 0, res_launch.stderr
    assert "--import-palette" in res_launch.stdout and "honeycomb-amber.palette" in res_launch.stdout
    res_no_pal = run_honeycomb(["launch", "zoe_side", "--no-palette", "--dry-run"], env=isolated_honeycomb_env)
    assert res_no_pal.returncode == 0, res_no_pal.stderr
    assert "--import-palette" not in res_no_pal.stdout


@pytest.mark.tier1
@pytest.mark.f4
def test_f4_title_sh_amber_and_roundtable_awareness(
    isolated_home: Path,
    isolated_honeycomb_env: dict[str, str],
) -> None:
    """title.sh keeps solo amber petal isolated and renders roundtable badge for roundtable CIDs."""
    room = make_synthetic_room("AMBER FORGE", sister="tosi", color="amber", emoji="⚒️")
    rt_cid = str(uuid.uuid4())
    seed_synthetic_honeycomb_registry(
        isolated_home,
        {"amber_forge": room},
        roundtables={
            "rt1": {
                "slug": "rt1",
                "name": "RT1",
                "title": "RT1",
                "conversation_id": rt_cid,
                "petals": ["amber_forge"],
                "status": "active",
            }
        },
    )
    res_solo = run_title_sh(
        {"agent_state": "idle", "conversation_id": room["conversation_id"]},
        env=isolated_honeycomb_env,
    )
    assert res_solo.returncode == 0, res_solo.stderr
    assert "AMBER FORGE" in res_solo.stdout and "🍯" in res_solo.stdout
    assert "\033[" not in res_solo.stdout
    assert "RT:" not in res_solo.stdout

    res_rt = run_title_sh(
        {"agent_state": "working", "conversation_id": rt_cid, "conversation_title": "RT1"},
        env=isolated_honeycomb_env,
    )
    assert res_rt.returncode == 0, res_rt.stderr
    assert "🌹" in res_rt.stdout and "RT:" in res_rt.stdout and "RT1" in res_rt.stdout
    assert "\033[" not in res_rt.stdout


# ---------------------------------------------------------------------------
# F5: GEM Workbench 7th AES Pane (roundtable) & No-Clobber Bridge (5)
# ---------------------------------------------------------------------------


@pytest.mark.tier1
@pytest.mark.f5
def test_f5_workbench_seventh_aes_roundtable_pane() -> None:
    """CollaborativeGemWorkbench exposes 7 panes including roundtable within MAX_AES_APP_WINDOWS."""
    wb_mod = require_contract("guiai.gem.zoe_gem_workbench", req_id="F5")
    aes_mod = require_contract("guiai.gem.seasip_gem", req_id="F5")
    wb = wb_mod.create_workbench()
    snap = wb.snapshot_state()
    assert snap["window_count"] == 7
    assert snap["window_count"] <= aes_mod.MAX_AES_APP_WINDOWS
    pane_keys = {w.get("key") or w.get("pane_id") or w.get("title", "").lower() for w in snap["open_windows"]}
    assert any("roundtable" in str(k).lower() for k in pane_keys)


@pytest.mark.tier1
@pytest.mark.f5
def test_f5_workbench_tick_and_vdi_svg_gem_export(tmp_path: Path) -> None:
    """Workbench ticks, renders SVG, and exports valid SEASIP .GEM metafile."""
    wb_mod = require_contract("guiai.gem.zoe_gem_workbench", req_id="F5")
    aes_mod = require_contract("guiai.gem.seasip_gem", req_id="F5")
    wb = wb_mod.create_workbench()
    wb.tick_collaboration(ticks=1)
    svg = wb.render_svg()
    assert "<svg" in svg and "</svg>" in svg
    gem_path = tmp_path / "workbench.gem"
    raw = wb.export_gem_metafile(gem_path)
    assert gem_path.is_file()
    report = aes_mod.verify_seasip_gem_metafile(raw)
    assert report["valid"] is True


@pytest.mark.tier1
@pytest.mark.f5
def test_f5_workbench_import_petal_capsule_and_roundtable(isolated_home: Path) -> None:
    """Workbench imports synthetic Honeycomb Petal Capsule & Roundtable read-safely."""
    wb_mod = require_contract("guiai.gem.zoe_gem_workbench", req_id="F5")
    room = make_synthetic_room("ZOE SYNTH", sister="zoe", color="pink")
    room["capsule"] = {
        "summary": "Synthesized capsule",
        "title": "ZOE SYNTH",
        "sister": "zoe",
        "ideas": ["Theorem 15 consensus"],
        "files": ["guiai-lab/guiai/gem/zoe_hex_mesh.py"],
        "decisions": ["Advisory only"],
        "epistemic_lane": "advisory_proposal",
    }
    reg_path = seed_synthetic_honeycomb_registry(
        isolated_home,
        {"zoe_synth": room},
        roundtables={"rt-synth": {"slug": "rt-synth", "title": "RT Synth", "petals": ["zoe_synth"], "status": "active"}},
    )
    wb = wb_mod.create_workbench()
    imported = wb.import_petal_capsules(reg_path)
    assert isinstance(imported, dict)
    assert "zoe_synth" in imported.get("capsules", {})
    assert imported["capsules"]["zoe_synth"].get("title") == "ZOE SYNTH"
    assert "rt-synth" in imported.get("roundtables", {})
    snap = wb.snapshot_state()
    assert "zoe_synth" in snap["petal_capsules"]
    assert "rt-synth" in snap["honeycomb_roundtables"]
    assert snap["roundtable"]["petal_count"] >= 1
    assert snap["roundtable"]["roundtable_count"] >= 1
    assert_constitutional_metadata(snap, require_offline=True)


@pytest.mark.tier1
@pytest.mark.f5
def test_f5_workbench_export_roundtable_no_clobber(tmp_path: Path) -> None:
    """Workbench exports roundtable/capsule state to tmp_path without touching REAL_HOME."""
    wb_mod = require_contract("guiai.gem.zoe_gem_workbench", req_id="F5")
    wb = wb_mod.create_workbench()
    wb.tick_collaboration(ticks=1)
    export_fn = (
        getattr(wb, "export_petal_capsules", None)
        or getattr(wb, "export_roundtable_packet", None)
        or getattr(wb, "export_honeycomb_capsule", None)
    )
    assert callable(export_fn), "Missing Honeycomb/roundtable export method on CollaborativeGemWorkbench"
    dest = tmp_path / "roundtable_export.json"
    call_with_supported_kwargs(export_fn, dest, path=dest, destination=dest, overwrite=False)
    assert dest.is_file()
    payload = json.loads(dest.read_text(encoding="utf-8"))
    assert_constitutional_metadata(payload, require_offline=True)


@pytest.mark.tier1
@pytest.mark.f5
def test_f5_unified_cli_workbench_and_sister_json(isolated_honeycomb_env: dict[str, str]) -> None:
    """unified_cli workbench status --json and sister list --json return 7 windows and 9 sisters."""
    res_wb = run_unified_cli(["workbench", "status", "--json"], env=isolated_honeycomb_env)
    assert res_wb.returncode == 0, res_wb.stderr
    wb_data = json.loads(res_wb.stdout)
    assert wb_data["window_count"] == 7
    res_sis = run_unified_cli(["sister", "list", "--json"], env=isolated_honeycomb_env)
    assert res_sis.returncode == 0, res_sis.stderr
    sis_data = json.loads(res_sis.stdout)
    assert len(sis_data if isinstance(sis_data, list) else sis_data["sisters"]) == 9


# ---------------------------------------------------------------------------
# F6: Improvement Summary Doc & Visually Renderable .pptx Deliverable (5)
# ---------------------------------------------------------------------------


@pytest.mark.tier1
@pytest.mark.f6
def test_f6_teamwork_improvements_doc_exists_and_structured() -> None:
    """docs/TEAMWORK-IMPROVEMENTS.md exists and documents M1-M3 changes and invariants."""
    assert TEAMWORK_DOC_PATH.is_file(), f"Missing {TEAMWORK_DOC_PATH}"
    text = TEAMWORK_DOC_PATH.read_text(encoding="utf-8")
    low = text.lower()
    for term in ("hex", "stem", "roundtable", "honeycomb", "workbench", "sentience_claimed"):
        assert term in low, f"Missing expected section/term {term!r} in TEAMWORK-IMPROVEMENTS.md"


@pytest.mark.tier1
@pytest.mark.f6
def test_f6_pptx_deliverable_opens_and_16_9_geometry() -> None:
    """Zoe_Teamwork_Improvements_Nov27_2026.pptx opens in python-pptx with 16:9 layout."""
    from pptx import Presentation

    assert PPTX_DELIVERABLE_PATH.is_file(), f"Missing deliverable {PPTX_DELIVERABLE_PATH}"
    prs = Presentation(str(PPTX_DELIVERABLE_PATH))
    assert len(prs.slides) >= 6
    aspect = prs.slide_width / max(1, prs.slide_height)
    assert abs(aspect - (16.0 / 9.0)) <= 0.05


@pytest.mark.tier1
@pytest.mark.f6
def test_f6_pptx_covers_architecture_gaps_and_verification() -> None:
    """Slides accurately cover teamwork gaps, architecture, honeycomb, and verification."""
    assert PPTX_DELIVERABLE_PATH.is_file(), f"Missing deliverable {PPTX_DELIVERABLE_PATH}"
    joined = "\n".join(extract_pptx_slide_texts(PPTX_DELIVERABLE_PATH)).lower()
    for keyword in ("hex", "stem", "theorem 15", "honeycomb", "workbench", "roundtable"):
        assert keyword in joined, f"Presentation missing coverage of {keyword!r}"


@pytest.mark.tier1
@pytest.mark.f6
def test_f6_pptx_libreoffice_pdf_and_pdftoppm_png_render(tmp_path: Path) -> None:
    """LibreOffice + pdftoppm render every slide to non-empty 16:9 PNGs inside tmp_path."""
    from PIL import Image, ImageStat
    from pptx import Presentation

    assert PPTX_DELIVERABLE_PATH.is_file(), f"Missing deliverable {PPTX_DELIVERABLE_PATH}"
    slide_count = len(Presentation(str(PPTX_DELIVERABLE_PATH)).slides)
    pngs = render_pptx_to_pngs(PPTX_DELIVERABLE_PATH, tmp_path / "render", dpi=96)
    assert len(pngs) == slide_count
    for png in pngs:
        with Image.open(png) as img:
            w, h = img.size
            assert w >= 640 and h >= 360
            assert abs((w / h) - (16.0 / 9.0)) <= 0.05
            assert max(ImageStat.Stat(img.convert("RGB")).stddev) > 1.0


@pytest.mark.tier1
@pytest.mark.f6
def test_f6_pptx_no_clipped_or_empty_slide_frames() -> None:
    """Every slide has non-empty text and shapes within slide canvas bounds."""
    from pptx import Presentation

    assert PPTX_DELIVERABLE_PATH.is_file(), f"Missing deliverable {PPTX_DELIVERABLE_PATH}"
    prs = Presentation(str(PPTX_DELIVERABLE_PATH))
    tol = 200_000  # ~0.22 in tolerance
    for idx, slide in enumerate(prs.slides, start=1):
        texts = [sh.text_frame.text.strip() for sh in slide.shapes if getattr(sh, "has_text_frame", False)]
        assert any(texts), f"Slide {idx} has no text content"
        for sh in slide.shapes:
            assert sh.left >= -tol and sh.top >= -tol, f"Slide {idx} shape off-canvas top/left"
            assert sh.left + sh.width <= prs.slide_width + tol, f"Slide {idx} shape overflows width"
            assert sh.top + sh.height <= prs.slide_height + tol, f"Slide {idx} shape overflows height"


# ---------------------------------------------------------------------------
# F7: Constitutional Invariants, Monorepo Elegance & Protected Files (6)
# ---------------------------------------------------------------------------


@pytest.mark.tier1
@pytest.mark.f7
def test_f7_monorepo_elegance_audit_all_verified() -> None:
    """Read-only audit_zoe_monorepo_elegance passes with zero Grade C/D modules."""
    elegance = require_contract("guiai.gem.code_elegance_analyzer", req_id="F7")
    rep = elegance.audit_zoe_monorepo_elegance(REPO_ROOT)
    assert rep["all_verified"] is True, rep["checks"]
    assert rep["checks"]["no_grade_c_or_d_modules"] is True
    grades = pick(rep["monorepo_summary"], "grade_distribution", "grade_counts")
    assert grades["C"] == 0 and grades["D"] == 0


@pytest.mark.tier1
@pytest.mark.f7
def test_f7_e2e_teamwork_suite_files_elegance_mi_ge_40() -> None:
    """Every Python file in tests/e2e_teamwork/ scores MI >= 40.0 (Grade A or B)."""
    elegance = require_contract("guiai.gem.code_elegance_analyzer", req_id="F7")
    suite_dir = Path(__file__).resolve().parent
    for py_file in sorted(suite_dir.glob("*.py")):
        res = elegance.analyze_python_source(py_file.read_text(encoding="utf-8"), label=py_file.name)
        assert res["mi_score"] >= 40.0, f"{py_file.name} MI={res['mi_score']} ({res['grade']})"


@pytest.mark.tier1
@pytest.mark.f7
def test_f7_honeycomb_and_router_scripts_elegance_mi_ge_40() -> None:
    """honeycomb.py and zoe_stem_router.py score MI >= 40.0 (Grade A or B)."""
    from .conftest import HONEYCOMB_SCRIPT, STEM_ROUTER_SCRIPT

    elegance = require_contract("guiai.gem.code_elegance_analyzer", req_id="F7")
    for script_path in (HONEYCOMB_SCRIPT, STEM_ROUTER_SCRIPT):
        res = elegance.analyze_python_source(script_path.read_text(encoding="utf-8"), label=script_path.name)
        assert res["mi_score"] >= 40.0, f"{script_path.name} MI={res['mi_score']} ({res['grade']})"


@pytest.mark.tier1
@pytest.mark.f7
def test_f7_protected_builtin_and_settings_untouched() -> None:
    """Protected Antigravity settings.json and builtin/ match baseline SHA-256 digests."""
    settings = REAL_HOME / ".gemini" / "antigravity-cli" / "settings.json"
    builtin_dir = REAL_HOME / ".gemini" / "antigravity-cli" / "builtin"
    assert sha256_file(settings) == PROTECTED_BASELINE_DIGESTS["settings_json"]
    assert compute_builtin_tree_digest(builtin_dir) == PROTECTED_BASELINE_DIGESTS["builtin_tree"]


@pytest.mark.tier1
@pytest.mark.f7
def test_f7_protected_presentations_ledger_untouched() -> None:
    """research/presentations/ passes SHA256SUMS verification and matches baseline hashes."""
    import subprocess

    pres_dir = REPO_ROOT / "research" / "presentations"
    res = subprocess.run(
        ["sha256sum", "-c", "SHA256SUMS.presentations", "--quiet"],
        cwd=str(pres_dir),
        capture_output=True,
        text=True,
        check=False,
    )
    assert res.returncode == 0, res.stderr
    assert sha256_file(pres_dir / "SHA256SUMS.presentations") == PROTECTED_BASELINE_DIGESTS["presentations_sums"]
    assert sha256_file(pres_dir / "README.md") == PROTECTED_BASELINE_DIGESTS["presentations_readme"]
    assert sha256_file(pres_dir / "catalog.json") == PROTECTED_BASELINE_DIGESTS["presentations_catalog"]


@pytest.mark.tier1
@pytest.mark.f7
def test_f7_constitutional_invariants_across_core_outputs() -> None:
    """F1/F2/F5 core outputs uphold CONSTITUTION.md invariants and Nicholas Michael Kloster attribution."""
    sisters_mod = require_contract("guiai.gem.zoe_sisters", req_id="F7")
    hex_mod = require_contract("guiai.gem.zoe_hex_mesh", req_id="F7")
    wb_mod = require_contract("guiai.gem.zoe_gem_workbench", req_id="F7")
    assert_constitutional_metadata(sisters_mod.SAFETY_INVARIANTS, require_offline=True)
    assert "Nicholas Michael Kloster, March 6, 2026" in hex_mod.ATTRIBUTION_TEXT
    snap = wb_mod.create_workbench().snapshot_state()
    assert_constitutional_metadata(snap, require_offline=True)
