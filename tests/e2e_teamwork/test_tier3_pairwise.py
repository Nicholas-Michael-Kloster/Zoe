"""Tier 3: Pairwise combinatorial E2E tests covering all 21 pairs (Fi, Fj), 1 <= i < j <= 7."""

from __future__ import annotations

import json
from pathlib import Path
import re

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
    assert_constitutional_deliverable_texts,
    compute_builtin_tree_digest,
    load_fake_honeycomb_registry,
    make_synthetic_room,
    read_deliverable_texts,
    render_pptx_to_pngs,
    run_honeycomb,
    seed_synthetic_honeycomb_registry,
    sha256_file,
)


@pytest.mark.tier3
@pytest.mark.f1
@pytest.mark.f2
def test_f1_f2_stem_teamwork_plan_routes_on_hex_mesh() -> None:
    """F1xF2: StemDecision.teamwork_plan sisters route on default 9-sister hex mesh."""
    stem_mod = require_contract("zoe_autonomy.stem_layering", req_id="F1xF2")
    hex_mod = require_contract("guiai.gem.zoe_hex_mesh", req_id="F1xF2")
    rt_fn = require_contract("guiai.gem.zoe_teamwork_roundtable", "run_hex_roundtable", req_id="F1xF2")
    plan = pick(stem_mod.route_stem("Audit hex topology offline", offline_only=True, multi_file=True), "teamwork_plan")
    mesh = hex_mod.build_default_zoe_mesh()
    lead = str(pick(plan, "lead_sister")).lower()
    verifier = str(pick(plan, "verifier_sister")).lower()
    path = mesh.shortest_path(lead, verifier)
    assert len(path) >= 1 and path[0] == lead and path[-1] == verifier
    res = call_with_supported_kwargs(rt_fn, mesh, "Pairwise stem-to-mesh roundtable", ticks=1)
    assert_constitutional_metadata(res, require_offline=True)


@pytest.mark.tier3
@pytest.mark.f1
@pytest.mark.f3
def test_f1_f3_stem_plan_drives_collaboration_bridge_team() -> None:
    """F1xF3: StemDecision.teamwork_plan drives CollaborationBridge.evaluate_team."""
    stem_mod = require_contract("zoe_autonomy.stem_layering", req_id="F1xF3")
    collab_mod = require_contract("zoe_autonomy.collaboration", req_id="F1xF3")
    stem_dec = stem_mod.route_stem("Coordinate multi-peer review", offline_only=True, multi_file=True)
    plan = pick(stem_dec, "teamwork_plan")
    assert plan["mode"] == "offline_sister_council"
    bridge = collab_mod.CollaborationBridge(gateway=SyntheticTeamGateway(), agent_id="kimi")
    res = bridge.evaluate_team(
        "Validate pairwise stem plan",
        stem_decision=stem_dec,
        include_sisters=True,
        peer_distributions=[[0.7, 0.2, 0.1], [0.6, 0.3, 0.1]],
    )
    cons = pick(res, "theorem15_consensus", default=None) or pick(res["measurement"], "theorem15_consensus")
    assert cons["verdict"] == "COORDINATE_CONSENSUS"


@pytest.mark.tier3
@pytest.mark.f1
@pytest.mark.f4
def test_f1_f4_stem_route_and_honeycomb_route_parity(
    isolated_home: Path,
    isolated_honeycomb_env: dict[str, str],
) -> None:
    """F1xF4: honeycomb route aligns with stem/sister routing on synthetic petals."""
    stem_mod = require_contract("zoe_autonomy.stem_layering", req_id="F1xF4")
    seed_synthetic_honeycomb_registry(isolated_home)
    decision = stem_mod.route_stem("Formal security proof verification", offline_only=True, multi_file=True)
    assert pick(decision, "offline_teamwork_available") is True
    hc = run_honeycomb(["route", "Formal security proof verification", "--json"], env=isolated_honeycomb_env)
    assert hc.returncode == 0, hc.stderr
    hc_json = json.loads(hc.stdout)
    assert hc_json["sisters"]["lead"] == decision.teamwork_plan["lead_sister"].lower()
    assert any(name in hc.stdout.lower() for name in ("mono", "sage", "zoe"))


@pytest.mark.tier3
@pytest.mark.f1
@pytest.mark.f5
def test_f1_f5_sister_routing_focuses_gem_workbench() -> None:
    """F1xF5: Sister selected by route_prompt_to_sister focuses cleanly on CollaborativeGemWorkbench."""
    sisters_mod = require_contract("guiai.gem.zoe_sisters", req_id="F1xF5")
    wb_mod = require_contract("guiai.gem.zoe_gem_workbench", req_id="F1xF5")
    routed = sisters_mod.route_prompt_to_sister("Inspect botanical ecological telemetry")
    wb = wb_mod.create_workbench()
    wb.focus_sister(routed["lead"].name)
    snap = wb.snapshot_state()
    assert snap["window_count"] == 7
    assert routed["lead"].name.lower() in json.dumps(snap).lower()


@pytest.mark.tier3
@pytest.mark.f1
@pytest.mark.f6
def test_f1_f6_docs_and_pptx_accurately_reflect_sister_stem_counts() -> None:
    """F1xF6: Documentation and .pptx each match live 9-sister count and offline stem routing."""
    sisters_mod = require_contract("guiai.gem.zoe_sisters", req_id="F1xF6")
    assert len(sisters_mod.list_sisters()) == 9
    doc_text, pptx_text = read_deliverable_texts()
    for label, raw in (("doc", doc_text), ("pptx", pptx_text)):
        low = raw.lower()
        assert re.search(r"\b9\b|\bnine\b", low), f"Missing 9-sister count in {label}"
        assert re.search(r"\bstem\b", low), f"Missing stem-layering coverage in {label}"


@pytest.mark.tier3
@pytest.mark.f1
@pytest.mark.f7
def test_f1_f7_offline_stem_routing_preserves_constitution_and_elegance() -> None:
    """F1xF7: StemDecision output upholds CONSTITUTION.md and stem_layering.py scores MI >= 40."""
    stem_mod = require_contract("zoe_autonomy.stem_layering", req_id="F1xF7")
    elegance = require_contract("guiai.gem.code_elegance_analyzer", req_id="F1xF7")
    dec = stem_mod.route_stem("Offline audit", offline_only=True, multi_file=True).to_dict()
    assert_constitutional_metadata(dec, require_offline=True)
    src = (REPO_ROOT / "components" / "Zoe-Autonomy" / "src" / "zoe_autonomy" / "stem_layering.py").read_text(encoding="utf-8")
    assert elegance.analyze_python_source(src, label="stem_layering.py")["mi_score"] >= 40.0


@pytest.mark.tier3
@pytest.mark.f2
@pytest.mark.f3
def test_f2_f3_hex_roundtable_dissent_persists_to_blackboard(tmp_path: Path) -> None:
    """F2xF3: Hex roundtable output and dissent persist onto EpistemicBlackboard cleanly."""
    hex_mod = require_contract("guiai.gem.zoe_hex_mesh", req_id="F2xF3")
    rt_fn = require_contract("guiai.gem.zoe_teamwork_roundtable", "run_hex_roundtable", req_id="F2xF3")
    bb_mod = require_contract("zoe_autonomy.shared_reasoning.blackboard", req_id="F2xF3")
    bb = bb_mod.EpistemicBlackboard(tmp_path / "bb")
    rt = call_with_supported_kwargs(rt_fn, hex_mod.build_default_zoe_mesh(), "Persist dissent", blackboard=bb, ticks=1)
    assert rt.get("blackboard_spine", {}).get("recorded") is True
    summary = bb.summary()
    assert summary["ledger_length"] >= 2 and summary["measurements_count"] >= 1 and summary["evidence_count"] >= 1
    assert bb.verify_integrity(raise_on_error=True)["valid"] is True


@pytest.mark.tier3
@pytest.mark.f2
@pytest.mark.f4
def test_f2_f4_hex_adjacency_and_theorem15_in_honeycomb_brief(
    isolated_home: Path,
    isolated_honeycomb_env: dict[str, str],
) -> None:
    """F2xF4: Honeycomb roundtable brief renders hex adjacency and Theorem 15 / Art. IX.3 section."""
    seed_synthetic_honeycomb_registry(isolated_home)
    res = run_honeycomb(["roundtable", "create", "hex-brief-rt", "--petals", "alpha_zoe", "beta_mono"], env=isolated_honeycomb_env)
    assert res.returncode == 0, res.stderr
    reg = load_fake_honeycomb_registry(isolated_home)
    rt = reg["roundtables"]["hex-brief-rt"]
    brief_text = Path(rt["brief_path"]).read_text(encoding="utf-8").lower()
    assert "theorem 15" in brief_text
    assert "dissent" in brief_text
    assert rt.get("hex_routes"), "Expected computed hex_routes in roundtable metadata"
    assert "zoe ->" in brief_text or "hex hops" in brief_text or "shared wall" in brief_text


@pytest.mark.tier3
@pytest.mark.f2
@pytest.mark.f5
def test_f2_f5_hex_roundtable_updates_workbench_seventh_pane(tmp_path: Path) -> None:
    """F2xF5: Workbench integrates hex roundtable state into 7th AES pane and exports .GEM."""
    wb_mod = require_contract("guiai.gem.zoe_gem_workbench", req_id="F2xF5")
    aes_mod = require_contract("guiai.gem.seasip_gem", req_id="F2xF5")
    wb = wb_mod.create_workbench()
    rt_res = wb.run_roundtable("Evaluate F2xF5 hex consensus and dissent", ticks=2)
    snap = wb.snapshot_state()
    assert snap["window_count"] == 7
    assert snap["roundtable"]["verdict"] == rt_res["verdict"]
    assert snap["roundtable"]["dissent_count"] == len(rt_res["dissent"])
    rt_pane_meta = next(w for w in snap["open_windows"] if w.get("layer_id") == "roundtable")
    assert rt_res["verdict"] in str(rt_pane_meta.get("info", ""))
    svg = wb.render_svg()
    assert "<svg" in svg
    raw = wb.export_gem_metafile(tmp_path / "f2f5.gem")
    assert aes_mod.verify_seasip_gem_metafile(raw)["valid"] is True


@pytest.mark.tier3
@pytest.mark.f2
@pytest.mark.f6
def test_f2_f6_docs_and_pptx_cover_theorem15_and_dissent() -> None:
    """F2xF6: Docs and .pptx each cover Theorem 15 consensus and Art. IX.3 dissent ledger."""
    doc_text, pptx_text = read_deliverable_texts()
    for label, raw in (("doc", doc_text), ("pptx", pptx_text)):
        low = raw.lower()
        assert re.search(r"\btheorem\s*15\b", low), f"Missing Theorem 15 coverage in {label}"
        assert re.search(r"\bdissent\b", low), f"Missing dissent coverage in {label}"


@pytest.mark.tier3
@pytest.mark.f2
@pytest.mark.f7
def test_f2_f7_hex_handoff_constitutional_and_tamper_evidence() -> None:
    """F2xF7: HexHandoffPacket enforces constitutional tamper-evidence-only metadata."""
    pkt_cls = require_contract("guiai.gem.zoe_teamwork_roundtable", "HexHandoffPacket", req_id="F2xF7")
    pkt = call_with_supported_kwargs(
        pkt_cls,
        packet_id="pkt-f2f7-001",
        sender_sister="zoe",
        receiver_sister="mono",
        role="verifier",
        topic="F2xF7",
        summary="Check invariants",
        epistemic_lane="advisory_proposal",
    )
    const = pick(pkt, "constitutional")
    assert_contract_constitutional_block(const)
    assert len(pick(pkt, "sha256", "packet_sha256")) == 64


@pytest.mark.tier3
@pytest.mark.f3
@pytest.mark.f4
def test_f3_f4_collaboration_consensus_feeds_honeycomb_roundtable_close(
    isolated_home: Path,
    isolated_honeycomb_env: dict[str, str],
) -> None:
    """F3xF4: CollaborationBridge consensus verdict is recorded on Honeycomb roundtable close."""
    collab_mod = require_contract("zoe_autonomy.collaboration", req_id="F3xF4")
    seed_synthetic_honeycomb_registry(isolated_home)
    r_create = run_honeycomb(["roundtable", "create", "close-rt", "--petals", "alpha_zoe", "beta_mono"], env=isolated_honeycomb_env)
    assert r_create.returncode == 0, r_create.stderr
    bridge = collab_mod.CollaborationBridge(gateway=SyntheticTeamGateway(), agent_id="kimi")
    ev = bridge.evaluate_team("Close roundtable", peer_distributions=[[0.7, 0.2, 0.1], [0.6, 0.3, 0.1]])
    cons = pick(ev, "theorem15_consensus", default=None) or pick(ev["measurement"], "theorem15_consensus")
    res = run_honeycomb(
        ["roundtable", "close", "close-rt", "--decision", f"Verdict={cons['verdict']}"],
        env=isolated_honeycomb_env,
    )
    assert res.returncode == 0, res.stderr
    rt = load_fake_honeycomb_registry(isolated_home)["roundtables"]["close-rt"]
    assert rt["status"] == "closed"
    assert any(cons["verdict"] in str(d) for d in rt.get("decisions", []))


@pytest.mark.tier3
@pytest.mark.f3
@pytest.mark.f5
def test_f3_f5_orchestrator_pre_quorum_blackboard_syncs_workbench(tmp_path: Path) -> None:
    """F3xF5: Offline SharedReasoningOrchestrator sister trace & blackboard feed CollaborativeGemWorkbench."""
    orch_mod = require_contract("zoe_autonomy.shared_reasoning.orchestrator", req_id="F3xF5")
    wb_mod = require_contract("guiai.gem.zoe_gem_workbench", req_id="F3xF5")
    orch = orch_mod.SharedReasoningOrchestrator(mode="offline", offline_only=True, probe_local=False, state_dir=tmp_path / "sr")
    rep = orch.run(orch_mod.SharedReasoningTaskSpec(prompt="Sync pre-quorum state", evolve_generations=1, counterpoint_rounds=1, enable_gem_desktop=False))
    meta = rep.sister_council_metadata or {}
    lead = str(pick(meta, "lead_sister"))
    chairs = [str(pick(meta, "lead_sister")), str(pick(meta, "support_sister")), str(pick(meta, "verifier_sister"))]

    wb = wb_mod.create_workbench()
    wb.focus_sister(lead)
    before_entries = orch.blackboard.summary()["ledger_length"]
    rt_res = wb.run_roundtable(f"Pre-quorum sync {meta.get('council_sha256', '')[:12]}", chairs=chairs, blackboard=orch.blackboard, ticks=1)
    assert rt_res["blackboard_spine"]["recorded"] is True
    assert orch.blackboard.summary()["ledger_length"] > before_entries
    assert orch.blackboard.verify_integrity(raise_on_error=True)["valid"] is True
    snap = wb.snapshot_state()
    assert snap["window_count"] == 7
    assert snap["active_sister"].lower() == lead.lower()
    assert snap["roundtable"]["verdict"] == rt_res["verdict"]


@pytest.mark.tier3
@pytest.mark.f3
@pytest.mark.f6
def test_f3_f6_docs_and_pptx_document_bridge_and_pre_quorum() -> None:
    """F3xF6: Docs and .pptx each cover CollaborationBridge and pre-quorum SharedReasoningOrchestrator."""
    doc_text, pptx_text = read_deliverable_texts()
    for label, raw in (("doc", doc_text), ("pptx", pptx_text)):
        low = raw.lower()
        assert re.search(r"collaborationbridge|\bcollaboration\b", low), f"Missing CollaborationBridge coverage in {label}"
        assert re.search(r"\bquorum\b", low), f"Missing quorum coverage in {label}"


@pytest.mark.tier3
@pytest.mark.f3
@pytest.mark.f7
def test_f3_f7_orchestrator_and_bridge_zero_external_actions_mi(tmp_path: Path) -> None:
    """F3xF7: CollaborationBridge & SharedReasoningOrchestrator keep external_actions=0 and MI >= 40."""
    elegance = require_contract("guiai.gem.code_elegance_analyzer", req_id="F3xF7")
    collab_src = (REPO_ROOT / "components" / "Zoe-Autonomy" / "src" / "zoe_autonomy" / "collaboration.py").read_text(encoding="utf-8")
    assert elegance.analyze_python_source(collab_src, label="collaboration.py")["mi_score"] >= 40.0
    orch_mod = require_contract("zoe_autonomy.shared_reasoning.orchestrator", req_id="F3xF7")
    orch = orch_mod.SharedReasoningOrchestrator(mode="offline", offline_only=True, probe_local=False, state_dir=tmp_path / "sr2")
    rep = orch.run(orch_mod.SharedReasoningTaskSpec(prompt="Verify F3xF7 invariants", evolve_generations=1, counterpoint_rounds=1, enable_gem_desktop=False))
    assert_constitutional_metadata(rep.to_dict() if hasattr(rep, "to_dict") else vars(rep), require_offline=True)


@pytest.mark.tier3
@pytest.mark.f4
@pytest.mark.f5
def test_f4_f5_honeycomb_capsule_roundtrip_with_workbench(
    isolated_home: Path,
    isolated_honeycomb_env: dict[str, str],
    tmp_path: Path,
) -> None:
    """F4xF5: Honeycomb roundtable created in fake_home imports into Workbench and exports safely."""
    wb_mod = require_contract("guiai.gem.zoe_gem_workbench", req_id="F4xF5")
    seed_synthetic_honeycomb_registry(isolated_home)
    res = run_honeycomb(["roundtable", "create", "wb-sync", "--petals", "alpha_zoe", "beta_mono"], env=isolated_honeycomb_env)
    assert res.returncode == 0, res.stderr
    reg_path = isolated_home / ".gemini" / "config" / "honeycomb_rooms.json"
    wb = wb_mod.create_workbench()
    imported = wb.import_petal_capsules(reg_path)
    assert isinstance(imported, dict) and "wb-sync" in imported.get("roundtables", {})
    snap = wb.snapshot_state()
    assert "wb-sync" in snap["honeycomb_roundtables"]
    assert snap["roundtable"]["roundtable_count"] >= 1
    assert snap["roundtable"]["petal_count"] >= 2
    out_svg = tmp_path / "wb_sync.svg"
    wb.export_svg(out_svg)
    assert out_svg.is_file()


@pytest.mark.tier3
@pytest.mark.f4
@pytest.mark.f6
def test_f4_f6_docs_and_pptx_document_honeycomb_lifecycle_and_amber() -> None:
    """F4xF6: Docs and .pptx each document Honeycomb capsules and roundtable lifecycle."""
    doc_text, pptx_text = read_deliverable_texts()
    for label, raw in (("doc", doc_text), ("pptx", pptx_text)):
        low = raw.lower()
        assert re.search(r"\bhoneycomb\b", low), f"Missing Honeycomb coverage in {label}"
        assert re.search(r"\bcapsule\b", low), f"Missing capsule coverage in {label}"
        assert re.search(r"\bamber\b", low), f"Missing amber color coverage in {label}"
        assert re.search(r"\blifecycle\b", low), f"Missing lifecycle coverage in {label}"
        for verb in ("attach", "refresh", "detach", "close"):
            assert verb in low, f"Missing lifecycle verb {verb!r} in {label}"


@pytest.mark.tier3
@pytest.mark.f4
@pytest.mark.f7
def test_f4_f7_honeycomb_capsule_constitutional_and_elegance(
    isolated_home: Path,
    isolated_honeycomb_env: dict[str, str],
) -> None:
    """F4xF7: Honeycomb capsule satisfies constitutional schema and honeycomb.py MI >= 40."""
    from .conftest import HONEYCOMB_SCRIPT

    elegance = require_contract("guiai.gem.code_elegance_analyzer", req_id="F4xF7")
    assert elegance.analyze_python_source(HONEYCOMB_SCRIPT.read_text(encoding="utf-8"), label="honeycomb.py")["mi_score"] >= 40.0
    room = make_synthetic_room("CONST PETAL", sister="zoe")
    seed_synthetic_honeycomb_registry(isolated_home, {"const_petal": room})
    run_honeycomb(["capsule", "const_petal", "--summary", "Constitutional check", "--idea", "Advisory"], env=isolated_honeycomb_env)
    cap = load_fake_honeycomb_registry(isolated_home)["rooms"]["const_petal"]["capsule"]
    assert_contract_constitutional_block(cap["constitutional"])


@pytest.mark.tier3
@pytest.mark.f5
@pytest.mark.f6
def test_f5_f6_workbench_svg_and_pptx_render_check(tmp_path: Path) -> None:
    """F5xF6: Workbench renders valid 7-pane SVG while docs and .pptx each document the 7th AES pane."""
    wb_mod = require_contract("guiai.gem.zoe_gem_workbench", req_id="F5xF6")
    svg = wb_mod.create_workbench().render_svg()
    assert "<svg" in svg
    doc_text, pptx_text = read_deliverable_texts()
    for label, raw in (("doc", doc_text), ("pptx", pptx_text)):
        low = raw.lower()
        assert re.search(r"\bworkbench\b", low), f"Missing workbench coverage in {label}"
        assert re.search(r"\broundtable\b", low), f"Missing roundtable coverage in {label}"


@pytest.mark.tier3
@pytest.mark.f5
@pytest.mark.f7
def test_f5_f7_workbench_metadata_constitutional_and_elegance() -> None:
    """F5xF7: Workbench snapshot satisfies CONSTITUTION.md and workbench/roundtable modules score MI >= 40."""
    wb_mod = require_contract("guiai.gem.zoe_gem_workbench", req_id="F5xF7")
    require_contract("guiai.gem.zoe_teamwork_roundtable", req_id="F5xF7")
    elegance = require_contract("guiai.gem.code_elegance_analyzer", req_id="F5xF7")
    assert_constitutional_metadata(wb_mod.create_workbench().snapshot_state(), require_offline=True)
    for mod_name in ("zoe_gem_workbench.py", "zoe_teamwork_roundtable.py"):
        src = (REPO_ROOT / "guiai-lab" / "guiai" / "gem" / mod_name).read_text(encoding="utf-8")
        assert elegance.analyze_python_source(src, label=mod_name)["mi_score"] >= 40.0


@pytest.mark.tier3
@pytest.mark.f6
@pytest.mark.f7
def test_f6_f7_rendered_deliverables_preserve_constitution_and_protected(tmp_path: Path) -> None:
    """F6xF7: Rendered .pptx slides & doc uphold CONSTITUTION.md while protected paths remain untouched."""
    doc_text, pptx_text = read_deliverable_texts()
    assert_constitutional_deliverable_texts(doc_text, pptx_text, require_cost_and_actions=True)
    pngs = render_pptx_to_pngs(PPTX_DELIVERABLE_PATH, tmp_path / "f6f7", dpi=72)
    assert len(pngs) >= 6
    assert sha256_file(REAL_HOME / ".gemini" / "antigravity-cli" / "settings.json") == PROTECTED_BASELINE_DIGESTS["settings_json"]
    assert compute_builtin_tree_digest(REAL_HOME / ".gemini" / "antigravity-cli" / "builtin") == PROTECTED_BASELINE_DIGESTS["builtin_tree"]
