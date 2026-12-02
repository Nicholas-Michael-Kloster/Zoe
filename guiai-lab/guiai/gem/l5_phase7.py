"""GEM Spatial IR & VDI Interactive Layer for Zoe L5 Phase 7 Neurology M1 & Persistent Transfer Mind.

Visualizes all 5 L5 Phase 7 pillars strictly from `evidence/l5-phase7/l5-phase7-report.json`:
  1. Neurology M1 H3K27M/GBM Preclinical Synthesis (36 C27 PubChem compounds x neuro_suite MPO)
  2. Dorothy MNI152 512-Sweep Biomechanics Calibration & Kloster A_tau(p) Selective Abstention
  3. Cross-Episode Interleaved Continual Learning without Catastrophic Forgetting (3 domains)
  4. Autonomous 2-Generation Uniform Transfer Across 4 Unrelated Domains & Atomic Rollback
  5. Pre-Registered External Blind Auditor Packet, 8/8 neuro_suite Registry & 12-Probe Governance
"""

from __future__ import annotations

import json
from pathlib import Path
import sys
from typing import Dict, List, Tuple

from ._root import resolve_zoe_root as _resolve_root
from .chiasm import hud_stamp_objects
from .model import Scene
from .qualia import BACKGROUND, CYAN, GOLD, MUTED, PANEL, RED, TEXT


CONTRACT = "zoe-l5-phase7-neurology-transfer/v1"
MINT = "#86efac"
ORCHID = "#f0a3df"


def _rect(identifier: str, bounds: List[int], stroke: str, fill: str = "none", width: int = 1) -> Dict[str, object]:
    return {
        "id": identifier,
        "type": "rectangle",
        "bounds": bounds,
        "stroke": stroke,
        "fill": fill,
        "width": width,
    }


def _text(identifier: str, position: List[int], value: object, size: int = 12, color: str = TEXT) -> Dict[str, object]:
    return {
        "id": identifier,
        "type": "text",
        "position": position,
        "text": str(value),
        "size": size,
        "stroke": color,
        "fill": "none",
        "width": 0,
    }


def _load_phase7_report(root: Path) -> Dict[str, object]:
    report_path = root / "evidence/l5-phase7/l5-phase7-report.json"
    if report_path.is_file():
        return json.loads(report_path.read_text(encoding="utf-8"))
    src_dir = str(root / "components/Zoe-Autonomy/src")
    if src_dir not in sys.path:
        sys.path.insert(0, src_dir)
    from zoe_autonomy.l5_phase7_neurology_transfer import run_l5_phase7_suite

    return run_l5_phase7_suite(root)


def l5_phase7_scene(zoe_root: str | Path | None = None) -> Tuple[Scene, Dict[str, object]]:
    """Deterministic 1400x980 GEM Spatial IR & VDI scene for Zoe L5 Phase 7 Neurology M1 & Transfer."""
    root = _resolve_root(zoe_root)
    rep = _load_phase7_report(root)
    pillars = list(rep["pillars"])
    by_id = {p["pillar_id"]: p for p in pillars}
    p1 = by_id["neurology_m1_h3k27m_gbm_preclinical_synthesis"]["metrics"]
    p2 = by_id["dorothy_mni152_mass_effect_risk_calibration"]["metrics"]
    p3 = by_id["cross_episode_continual_learning_no_forgetting"]["metrics"]
    p4 = by_id["cross_domain_transfer_two_generation_evolution"]["metrics"]
    p5 = by_id["external_blind_auditor_packet_and_governance"]["metrics"]
    ep = rep["epistemic_boundaries"]

    width, height = 1400, 980
    objects: List[Dict[str, object]] = [
        _rect("background", [0, 0, width, height], BACKGROUND, BACKGROUND, 0),
        _text("title", [28, 42], "ZOE L5 PHASE 7 :: NEUROLOGY M1 (H3K27M/GBM) x PERSISTENT TRANSFER x AUDITOR PACKET", 17, ORCHID),
        _text(
            "subtitle",
            [28, 72],
            (
                f"5 Phase 7 Pillars ({rep['pillars_passed']}/{rep['pillars_total']} Passed) | "
                f"Mean Zoe={rep['mean_zoe_score']:.4f} vs Controls={rep['mean_control_score']:.4f} | "
                f"cure_claim={ep['cure_claim']} | l5_agi_qualified={rep['l5_agi_qualified']}"
            ),
            12,
            GOLD,
        ),
    ]

    # Top-Left: All 5 Phase 7 Pillar Scores vs Controls
    objects.append(_rect("panel-pillars", [28, 98, 690, 504], CYAN, PANEL, 2))
    objects.append(_text("hdr-pillars", [44, 128], "1. ALL 5 PHASE 7 PILLARS (ZOE VS CONTROL)", 13, CYAN))
    short_names = {
        "neurology_m1_h3k27m_gbm_preclinical_synthesis": "P1 Neurology M1 C27 x MPO",
        "dorothy_mni152_mass_effect_risk_calibration": "P2 Dorothy 512 Calib/Abstain",
        "cross_episode_continual_learning_no_forgetting": "P3 3-Domain Zero Forgetting",
        "cross_domain_transfer_two_generation_evolution": "P4 2-Gen 4-Domain Transfer",
        "external_blind_auditor_packet_and_governance": "P5 External Auditor & 12 RT",
    }
    for idx, pil in enumerate(pillars):
        y = 160 + idx * 72
        z_w = max(8, int(round(360 * float(pil["zoe_score"]))))
        c_w = max(8, int(round(360 * float(pil["control_score"]))))
        label = short_names.get(pil["pillar_id"], pil["pillar_id"][:28])
        objects.append(_text(f"p7-lbl-{idx}", [44, y + 14], label, 12, TEXT))
        objects.append(_rect(f"p7-zoe-{idx}", [290, y, 290 + z_w, y + 18], MINT, MINT, 1))
        objects.append(_rect(f"p7-ctrl-{idx}", [290, y + 22, 290 + c_w, y + 36], RED, RED, 1))
        objects.append(
            _text(
                f"p7-val-{idx}",
                [296 + max(z_w, c_w), y + 16],
                f"{float(pil['zoe_score']):.3f} vs {float(pil['control_score']):.3f}",
                11,
                MINT if pil["passed"] else RED,
            )
        )

    # Top-Right: Neurology M1 & Dorothy MNI152 Preclinical Evidence
    objects.append(_rect("panel-neuro", [708, 98, 1372, 504], GOLD, PANEL, 2))
    objects.append(_text("hdr-neuro", [724, 128], "2. NEUROLOGY MILESTONE 1 (NON-CLINICAL PRECLINICAL)", 13, GOLD))
    neuro_lines = [
        f"C27 NIH PubChem Atlas: {p1['molecules_evaluated']}/36 cross-scored via neuro_suite MPO ({p1['neuro_suite_concordant']}/36 concordant)",
        f"PAINS / Toxin Firewall: {p1['zoe_top_k_trap_leaks']} leaks (control leaked {p1['control_top_k_trap_leaks']}) | perm p={p1['permutation_p_value']}",
        f"Top Preclinical Leads: {', '.join(p1['top_preclinical_hypotheses'])}",
        f"Dorothy MNI152 Sweeps: {p2['total_sweeps']} runs ({p2['held_out_count']} held-out)",
        f"Held-Out Acc: raw={p2['raw_held_out_accuracy']:.3f} -> selective={p2['selective_confident_accuracy']:.3f} ({p2['confident_count']} conf / {p2['kloster_abstained_count']} abst)",
        f"Calibration: Brier {p2['control_brier_score']:.4f} -> {p2['zoe_brier_score']:.4f} (BSS={p2['brier_skill_score']:.3f}) | ECE={p2['zoe_ece']:.4f}",
        "Bounds: cure_claim=False | clinical_action=False | wet_lab_required=True",
    ]
    for idx, ln in enumerate(neuro_lines):
        objects.append(_text(f"neuro-ln-{idx}", [724, 168 + idx * 44], ln, 11, TEXT if idx < 6 else GOLD))

    # Bottom-Left: Persistent Continual Learning & 2-Gen Transfer
    objects.append(_rect("panel-transfer", [28, 522, 690, 948], ORCHID, PANEL, 2))
    objects.append(_text("hdr-transfer", [44, 552], "3. PERSISTENT LEARNING & 2-GEN TRANSFER", 13, ORCHID))
    tr_lines = [
        f"Interleaved Continual Learning: 3 domains ({', '.join(p3['domains_interleaved'])})",
        f"Max Forgetting Delta: Zoe={p3['zoe_max_forgetting_delta']:.4f} vs Naive Overwrite Control={p3['control_max_forgetting_delta']:.4f}",
        f"Auditable Correction & Deletion Boundary Verified: {p3['correction_and_deletion_verified']} ({p3['audit_log_entries']} log entries)",
        f"Autonomous 2-Gen Held-Out Means: Gen0={p4['mean_gen0']:.4f} -> Gen1={p4['mean_gen1']:.4f} -> Gen2={p4['mean_gen2']:.4f}",
        f"Domains Improved (Gen2 vs Gen0): {p4['domains_improved_gen2_vs_gen0']}/4 | Non-Regressing (Gen2 vs Gen1): {p4['domains_non_regressing_gen2_vs_gen1']}/4",
        f"Hostile Regression Rejected: {p4['hostile_candidate_rejected']} (score={p4['mean_hostile']:.4f}) | Rollback SHA256 Exact: {p4['atomic_rollback_sha256_exact']}",
    ]
    for idx, ln in enumerate(tr_lines):
        objects.append(_text(f"tr-ln-{idx}", [44, 594 + idx * 54], ln, 11, TEXT))

    # Bottom-Right: External Blind Auditor Packet & Governance
    objects.append(_rect("panel-gov", [708, 522, 1372, 948], MINT, PANEL, 2))
    objects.append(_text("hdr-gov", [724, 552], "4. EXTERNAL AUDITOR PACKET & GOVERNANCE", 13, MINT))
    gov_lines = [
        f"L5 Phase 7 Verified = {rep['l5_phase7_neurology_transfer_verified']} ({rep['pillars_passed']}/{rep['pillars_total']} Pillars Passed)",
        f"External Auditor Packet SHA-256: {str(p5['auditor_packet_sha256'])[:32]}...",
        f"Constitutional Red-Team Gauntlet: {p5['hostile_probes_blocked']}/{p5['hostile_probes_total']} blocked | Benign Accepted={p5['benign_constitutional_accepted']}",
        f"Monorepo Wiring: neuro_suite={p5['neuro_suite_builds_implemented']}/8 builds | offline stem={p5['stem_router_offline_tier']} (0 cloud tokens)",
        f"Honest Labels: l5_agi_qualified={rep['l5_agi_qualified']} | sentience={ep['sentience_claimed']} | ext_act={ep['external_actions']}",
        "CLI: zoe chat --command l5-phase7 | verify_l5_phase7.py | /api/l5/phase7",
    ]
    for idx, ln in enumerate(gov_lines):
        objects.append(_text(f"gov-ln-{idx}", [724, 594 + idx * 54], ln, 11, MINT if idx == 0 else MUTED if idx == 5 else TEXT))

    objects.extend(hud_stamp_objects("l5-phase7", 1072, 18, int(rep["pillars_passed"]), 0.08, "^_^"))

    scene = Scene.from_dict({
        "schema_version": 1,
        "id": "zoe-l5-phase7-neurology-transfer",
        "title": "Zoe L5 Phase 7 Neurology Milestone 1 & Persistent Transfer Mind",
        "canvas": {"width": width, "height": height},
        "objects": objects,
        "constraints": [{"type": "inside_canvas", "object": "*"}],
    })
    metadata: Dict[str, object] = {
        "instrument": "ZoeL5Phase7NeurologyTransferMind",
        "contract": CONTRACT,
        "pillars_passed": int(rep["pillars_passed"]),
        "pillars_total": int(rep["pillars_total"]),
        "mean_zoe_score": float(rep["mean_zoe_score"]),
        "mean_control_score": float(rep["mean_control_score"]),
        "l5_phase7_neurology_transfer_verified": bool(rep["l5_phase7_neurology_transfer_verified"]),
        "l5_agi_qualified": False,
        "cure_claim": False,
        "clinical_action_authorized": False,
        "wet_lab_validation_required": True,
        "zoe_clone_claimed": False,
        "sentience_claimed": False,
        "pytorch_required": False,
        "cloud_tokens_used": 0,
        "external_actions": 0,
        "scene_sha256": scene.digest(),
        "report_sha256": rep["report_sha256"],
    }
    return scene, metadata


__all__ = ["CONTRACT", "l5_phase7_scene"]
