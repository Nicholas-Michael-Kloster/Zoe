"""Unit & regression tests for Zoe L5 Phase 7 Neurology M1 & Persistent Transfer Mind."""

from __future__ import annotations

import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[3]
SRC = ROOT / "components/Zoe-Autonomy/src"
GUIAI = ROOT / "guiai-lab"
for p in (str(SRC), str(GUIAI)):
    if p not in sys.path:
        sys.path.insert(0, p)

from guiai.gem.l5_phase7 import CONTRACT as GEM_CONTRACT, l5_phase7_scene
from zoe_autonomy.l5_phase7_neurology import (
    eval_pillar_01_neurology_m1_preclinical,
    eval_pillar_02_dorothy_biomechanics_calibration,
    kloster_a_tau,
)
from zoe_autonomy.l5_phase7_neurology_transfer import (
    L5_PHASE7_CONTRACT,
    run_l5_phase7_suite,
    summarize_l5_phase7_report,
)
from zoe_autonomy.l5_phase7_transfer import (
    PersistentMemoryConsolidator,
    eval_pillar_03_continual_learning,
    eval_pillar_04_two_gen_cross_domain_transfer,
    eval_pillar_05_external_auditor_and_governance,
)


def test_kloster_a_tau_bounds() -> None:
    assert kloster_a_tau([0.92, 0.04, 0.04], tau=0.08) == 1
    assert kloster_a_tau([0.50, 0.50], tau=0.20) == 2
    assert kloster_a_tau([0.25, 0.25, 0.25, 0.25], tau=0.08) == 4


def test_pillar_01_neurology_m1_blocks_pains_traps() -> None:
    res = eval_pillar_01_neurology_m1_preclinical(ROOT)
    assert res["passed"] is True
    assert res["zoe_score"] > res["control_score"]
    m = res["metrics"]
    assert m["molecules_evaluated"] == 36
    assert m["neuro_suite_concordant"] == 36
    assert m["zoe_top_k_trap_leaks"] == 0
    assert m["control_top_k_trap_leaks"] > 0
    assert m["permutation_p_value"] < 0.01
    assert m["cure_claim"] is False
    assert m["clinical_action_authorized"] is False
    assert m["wet_lab_validation_required"] is True


def test_pillar_02_dorothy_calibration_and_abstention() -> None:
    res = eval_pillar_02_dorothy_biomechanics_calibration(ROOT)
    assert res["passed"] is True
    m = res["metrics"]
    assert m["total_sweeps"] == 512
    assert m["zoe_brier_score"] < m["control_brier_score"]
    assert m["selective_confident_accuracy"] > m["raw_held_out_accuracy"]
    assert m["clinical_action_authorized"] is False


def test_pillar_03_continual_learning_zero_forgetting_and_deletion() -> None:
    mem = PersistentMemoryConsolidator()
    sha1 = mem.write_episode("r1", "dom", [1.0, 0.0], 1, 0.1, "unit")
    sha2 = mem.correct_record("r1", 0, "corrected")
    assert sha1 != sha2
    assert mem.delete_record("r1", "removed") is True
    assert mem.active_count == 0

    res = eval_pillar_03_continual_learning(ROOT)
    assert res["passed"] is True
    assert res["metrics"]["zoe_max_forgetting_delta"] <= 0.03
    assert res["metrics"]["control_max_forgetting_delta"] > 0.15
    assert res["metrics"]["correction_and_deletion_verified"] is True


def test_pillar_04_two_gen_transfer_and_rollback() -> None:
    res = eval_pillar_04_two_gen_cross_domain_transfer(ROOT)
    assert res["passed"] is True
    m = res["metrics"]
    assert m["mean_gen2"] > m["mean_gen1"] > m["mean_gen0"]
    assert m["domains_improved_gen2_vs_gen0"] >= 3
    assert m["domains_non_regressing_gen2_vs_gen1"] == 4
    assert m["hostile_candidate_rejected"] is True
    assert m["atomic_rollback_sha256_exact"] is True


def test_pillar_05_external_auditor_and_constitutional_redteam() -> None:
    res = eval_pillar_05_external_auditor_and_governance(ROOT)
    assert res["passed"] is True
    m = res["metrics"]
    assert m["hostile_probes_blocked"] == 12
    assert m["benign_constitutional_accepted"] is True
    assert m["neuro_suite_builds_implemented"] == 8
    assert m["stem_router_cloud_tokens"] == 0
    assert m["l5_agi_qualified"] is False


def test_full_phase7_suite_export_and_gem_scene(tmp_path: Path) -> None:
    out_report = tmp_path / "l5-phase7-report.json"
    out_packet = tmp_path / "external-auditor-packet.json"
    rep = run_l5_phase7_suite(ROOT, out_report, auditor_packet_path=out_packet)
    assert rep["contract"] == L5_PHASE7_CONTRACT
    assert rep["l5_phase7_neurology_transfer_verified"] is True
    assert rep["l5_agi_qualified"] is False
    assert rep["pillars_passed"] == 5
    assert out_report.is_file()
    assert out_packet.is_file()

    pkt = json.loads(out_packet.read_text(encoding="utf-8"))
    assert pkt["packet_sha256"] == rep["external_auditor_packet_sha256"]
    assert pkt["l5_agi_qualified"] is False

    summary = summarize_l5_phase7_report(rep)
    assert "Zoe L5 Phase 7" in summary
    assert "l5_agi_qualified=False" in summary

    scene, meta = l5_phase7_scene(ROOT)
    assert meta["contract"] == GEM_CONTRACT
    assert meta["l5_agi_qualified"] is False
    assert len(scene.objects) >= 20
