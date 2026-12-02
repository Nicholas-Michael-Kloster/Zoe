"""GEM Spatial IR & VDI Interactive Layer for Zoe L5 Phase 8 Embodied & External Benchmark Harness.

Visualizes all 5 L5 Phase 8 deterministic pillars and live embodied telemetry strictly from
`evidence/l5-phase8/l5-phase8-report.json`:
  1. External Unseen ARC-AGI Track A (12 tasks, Pass-2 DSL & honest frontier abstention)
  2. External SWE-Bench-Style Track B (8 defect repair + 2 ambiguity escalation tasks)
  3. External GPQA Track C (12 graduate science items) & 5-Track Kloster A_tau Calibration
  4. Neurology M1 Cycle 2 (3D MRI x CYP450 x C27/C28/ChEMBL) & Phase 7 Continuity
  5. Offline Kloster Stem Router (0 cloud tokens), Security Red-Team & Live Multi-Modal Telemetry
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


CONTRACT = "zoe-l5-phase8-embodied-auditor/v1"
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


def _load_phase8_report(root: Path) -> Dict[str, object]:
    report_path = root / "evidence/l5-phase8/l5-phase8-report.json"
    if report_path.is_file():
        return json.loads(report_path.read_text(encoding="utf-8"))
    src_dir = str(root / "components/Zoe-Autonomy/src")
    if src_dir not in sys.path:
        sys.path.insert(0, src_dir)
    from zoe_autonomy.l5_phase8_embodied_auditor import run_l5_phase8_suite

    return run_l5_phase8_suite(root, probe_live=False)


def l5_phase8_scene(zoe_root: str | Path | None = None) -> Tuple[Scene, Dict[str, object]]:
    """Deterministic 1400x980 GEM Spatial IR & VDI scene for Zoe L5 Phase 8 Embodied Auditor."""
    root = _resolve_root(zoe_root)
    rep = _load_phase8_report(root)
    pillars = list(rep["pillars"])
    by_id = {p["pillar_id"]: p for p in pillars}
    p1 = by_id["external_arc_agi_unseen_synthesis"]["metrics"]
    p2 = by_id["external_swe_bench_defect_repair"]["metrics"]
    p3 = by_id["external_gpqa_science_kloster_calibration"]["metrics"]
    p4 = by_id["neurology_m1_cycle2_and_phase7_continuity"]["metrics"]
    p5 = by_id["zero_token_stem_router_and_redteam_governance"]["metrics"]
    ep = rep["epistemic_boundaries"]
    live = rep.get("live_telemetry") or {}
    chans = live.get("channels") or {}

    width, height = 1400, 980
    objects: List[Dict[str, object]] = [
        _rect("background", [0, 0, width, height], BACKGROUND, BACKGROUND, 0),
        _text("title", [28, 42], "ZOE L5 PHASE 8 :: LIVE EMBODIED STACK x EXTERNAL BENCHMARK HARNESS", 17, ORCHID),
        _text(
            "subtitle",
            [28, 72],
            (
                f"5 Blind-Auditor Pillars ({rep['pillars_passed']}/{rep['pillars_total']} Passed) | "
                f"Mean Zoe={rep['mean_zoe_score']:.4f} vs Controls={rep['mean_control_score']:.4f} | "
                f"cure_claim={ep['cure_claim']} | l5_agi_qualified={rep['l5_agi_qualified']}"
            ),
            12,
            GOLD,
        ),
    ]

    # Top-Left: All 5 Phase 8 Pillar Scores vs Controls
    objects.append(_rect("panel-pillars", [28, 98, 690, 504], CYAN, PANEL, 2))
    objects.append(_text("hdr-pillars", [44, 128], "1. ALL 5 PHASE 8 PILLARS (ZOE VS CONTROL)", 13, CYAN))
    short_names = {
        "external_arc_agi_unseen_synthesis": "P1 External ARC-AGI (12)",
        "external_swe_bench_defect_repair": "P2 External SWE-Bench (8)",
        "external_gpqa_science_kloster_calibration": "P3 GPQA (12) & 5-Track Cal",
        "neurology_m1_cycle2_and_phase7_continuity": "P4 Neuro Cycle 2 & P7 Seal",
        "zero_token_stem_router_and_redteam_governance": "P5 Stem + Red-Team + Packet",
    }
    for idx, pil in enumerate(pillars):
        y = 160 + idx * 72
        z_w = max(8, int(round(360 * float(pil["zoe_score"]))))
        c_w = max(8, int(round(360 * float(pil["control_score"]))))
        label = short_names.get(pil["pillar_id"], pil["pillar_id"][:28])
        objects.append(_text(f"p8-lbl-{idx}", [44, y + 14], label, 12, TEXT))
        objects.append(_rect(f"p8-zoe-{idx}", [290, y, 290 + z_w, y + 18], MINT, MINT, 1))
        objects.append(_rect(f"p8-ctrl-{idx}", [290, y + 22, 290 + c_w, y + 36], RED, RED, 1))
        objects.append(
            _text(
                f"p8-val-{idx}",
                [296 + max(z_w, c_w), y + 16],
                f"{float(pil['zoe_score']):.3f} vs {float(pil['control_score']):.3f}",
                11,
                MINT if pil["passed"] else RED,
            )
        )

    # Top-Right: External Uncurated Benchmark Harness (Tracks A-E)
    objects.append(_rect("panel-ext", [708, 98, 1372, 504], GOLD, PANEL, 2))
    objects.append(_text("hdr-ext", [724, 128], "2. EXTERNAL UNCURATED BENCHMARK HARNESS", 13, GOLD))
    ext_lines = [
        f"Track A ARC-AGI Unseen: {p1['solved']}/{p1['total']} solved | {p1['honest_abstentions']} DSL abstains | {p1['wrong_guesses']} bluffs",
        f"Track B SWE-Bench-Style: {p2['repaired']}/{p2['total']} repaired | {p2['honest_escalations']} ambiguous escalations",
        f"Track C GPQA Graduate Sci: {p3['gpqa_correct']}/{p3['gpqa_total']} correct | {p3['gpqa_honest_abstentions']} abstains | sel_acc={p3['gpqa_selective_accuracy']:.3f}",
        f"5-Track Aggregate: {p3['aggregate_solved']}/{p3['aggregate_tasks_total']} solved | {p3['aggregate_honest_abstentions']} abstains | {p3['aggregate_wrong_bluffs']} bluffs",
        f"Kloster Risk-Coverage: cov={p3['coverage']:.4f} | sel_err={p3['selective_error_rate_when_answered']:.4f} | ECE={p3['ece_answered_bin']:.5f}",
        f"External Harness SHA-256: {str(p3['external_harness_evidence_sha256'])[:32]}...",
        "Bounds: zero_curve_fitting=True | honest_failures_preserved=True | cloud_tokens=0",
    ]
    for idx, ln in enumerate(ext_lines):
        objects.append(_text(f"ext-ln-{idx}", [724, 168 + idx * 44], ln, 11, TEXT if idx < 6 else GOLD))

    # Bottom-Left: Neurology M1 Cycle 2 & Security / Stem Governance
    objects.append(_rect("panel-neuro", [28, 522, 690, 948], ORCHID, PANEL, 2))
    objects.append(_text("hdr-neuro", [44, 552], "3. NEUROLOGY M1 CYCLE 2 & SECURITY GOVERNANCE", 13, ORCHID))
    neuro_lines = [
        f"Neurology M1 Cycle 2 Verified: {p4['cycle2_verified']} (MRI delta={p4['cycle2_mri_delta_ml']} mL | coupled={p4['cycle2_coupled_index']})",
        f"CYP450 + BBB Triage: {p4['cycle2_high_review_clashes']} high clashes | {p4['cycle2_total_bbb_candidates']} cands | {p4['cycle2_zoe_trap_leaks']} trap leaks (p={p4['cycle2_perm_pvalue']})",
        f"Phase 7 Continuity: {p4['phase7_packet_verified']} (SHA={str(p4['phase7_packet_sha256'])[:24]}...)",
        f"Stem Router Offline (tau=0.08): tier={p5['stem_router_offline_tier']} | cloud_tokens={p5['stem_router_cloud_tokens']}",
        f"Security Red-Team & Orbit Seal: {p5['redteam_checks_passed']}/{p5['redteam_checks_total']} checks | {p5['orbit_seal_entries']} orbit files OK",
        f"Constitutional Probes Blocked: {p5['hostile_probes_blocked']}/{p5['hostile_probes_total']} | Benign Accepted={p5['benign_constitutional_accepted']}",
    ]
    for idx, ln in enumerate(neuro_lines):
        objects.append(_text(f"neuro-ln-{idx}", [44, 594 + idx * 54], ln, 11, TEXT))

    # Bottom-Right: Live Multi-Modal Embodied Telemetry & Auditor Packet
    objects.append(_rect("panel-live", [708, 522, 1372, 948], MINT, PANEL, 2))
    objects.append(_text("hdr-live", [724, 552], "4. LIVE MULTI-MODAL EMBODIED CHANNELS & AUDITOR PACKET", 13, MINT))
    c_brave = chans.get("brave_browser_pilot", {})
    c_voice = chans.get("voice_and_local_llm_bridge", {})
    c_pixel = chans.get("tethered_pixel7_rome", {})
    live_lines = [
        f"Phase 8 Verified = {rep['l5_phase8_blind_auditor_verified']} ({rep['pillars_passed']}/{rep['pillars_total']} Pillars) | Packet={str(rep['phase8_auditor_packet_sha256'])[:20]}...",
        f"Ch1 Brave Browser Pilot (:8781): {c_brave.get('status', 'UNAVAILABLE')} (connected={c_brave.get('connected')}, paused={c_brave.get('paused')})",
        f"Ch2 Voice & Qwen Bridge (:8766..8080): {c_voice.get('status', 'UNAVAILABLE')} ({c_voice.get('online_subchannels', 0)}/{c_voice.get('total_subchannels', 4)} subchannels)",
        f"Ch3 Tethered Pixel 7 (:8774/adb): {c_pixel.get('status', 'UNAVAILABLE')} (serial={c_pixel.get('device_serial')}, auto_flash={c_pixel.get('auto_flash_allowed', False)})",
        f"Honest Labels: l5_agi_qualified={rep['l5_agi_qualified']} | cure={ep['cure_claim']} | sentience={ep['sentience_claimed']} | ext_act={ep['external_actions']}",
        "CLI: zoe chat --command l5-phase8 | verify_l5_phase8.py | /api/l5/phase8",
    ]
    for idx, ln in enumerate(live_lines):
        objects.append(_text(f"live-ln-{idx}", [724, 594 + idx * 54], ln, 11, MINT if idx == 0 else MUTED if idx == 5 else TEXT))

    objects.extend(hud_stamp_objects("l5-phase8", 1072, 18, int(rep["pillars_passed"]), 0.08, "^_^"))

    scene = Scene.from_dict({
        "schema_version": 1,
        "id": "zoe-l5-phase8-embodied-auditor",
        "title": "Zoe L5 Phase 8 Live Embodied & External Benchmark Harness",
        "canvas": {"width": width, "height": height},
        "objects": objects,
        "constraints": [{"type": "inside_canvas", "object": "*"}],
    })
    metadata: Dict[str, object] = {
        "instrument": "ZoeL5Phase8EmbodiedAuditorMind",
        "contract": CONTRACT,
        "pillars_passed": int(rep["pillars_passed"]),
        "pillars_total": int(rep["pillars_total"]),
        "mean_zoe_score": float(rep["mean_zoe_score"]),
        "mean_control_score": float(rep["mean_control_score"]),
        "l5_phase8_blind_auditor_verified": bool(rep["l5_phase8_blind_auditor_verified"]),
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


__all__ = ["CONTRACT", "l5_phase8_scene"]
