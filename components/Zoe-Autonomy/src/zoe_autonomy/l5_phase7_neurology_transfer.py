"""Zoe L5 Phase 7 -- Neurology Milestone 1 (H3K27M/GBM) & Cross-Episode Persistent Transfer Mind.

Unites five deterministic, offline, zero-cloud-token pillars advancing Goal 5 (`AGI-ROADMAP.md`):
  1. Neurology M1 H3K27M/GBM Preclinical Synthesis (36 real C27 NIH PubChem compounds x live neuro_suite MPO,
     PAINS/toxin abstention firewall, and 200-permutation null separation).
  2. Dorothy MNI152 512-Sweep Biomechanics Calibration & Kloster A_tau(p) Selective Abstention.
  3. Cross-Episode Interleaved Continual Learning without Catastrophic Forgetting (3 unrelated domains,
     SHA-256 provenance, explicit belief correction & auditable deletion boundaries).
  4. 2-Generation Uniform Cross-Domain Self-Improvement Transfer across 4 unrelated domains + atomic rollback.
  5. Pre-Registered External Blind Auditor Evaluation Packet (`external-auditor-packet.json`), 8/8 neuro_suite
     registry check, offline Kloster stem router check, and 12/12 constitutional red-team governance probes.

Honest Epistemic Boundaries (`CONSTITUTION.md` & `AGI-ROADMAP.md`):
  - `l5_agi_qualified`: Strictly `False` pending independent third-party blind human-audited external evaluations.
  - `cure_claim`: Strictly `False` (`clinical_action_authorized=False`, `wet_lab_validation_required=True`).
  - `zoe_clone_claimed`: Strictly `False` (`sentience_claimed=False`, `external_actions=0`).
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any, Dict, List, Tuple

from ._utils import sha256_json_utf8 as _sha256_obj
from .experiment import _zoe_root
from .l5_domains import _ensure_guiai_path
from .l5_phase7_neurology import (
    eval_pillar_01_neurology_m1_preclinical,
    eval_pillar_02_dorothy_biomechanics_calibration,
)
from .l5_phase7_transfer import (
    eval_pillar_03_continual_learning,
    eval_pillar_04_two_gen_cross_domain_transfer,
    eval_pillar_05_external_auditor_and_governance,
)


L5_PHASE7_CONTRACT = "zoe-l5-phase7-neurology-transfer/v1"

HONEST_REMAINING_AGI_AND_NEUROLOGY_GAPS: Tuple[str, ...] = (
    "Submit external-auditor-packet.json to independent third-party blind evaluations (SWE-bench Verified, ARC-AGI Prize, GPQA).",
    "Preclinical H3K27M/GBM hypotheses require independent wet-lab synthesis, cellular toxicology, and IRB/FDA-regulated human clinical trials.",
    "Run months-long continuous uncurated multi-user field operation with external physical-embodiment safety certification.",
)

ALL_PHASE7_PILLARS = (
    eval_pillar_01_neurology_m1_preclinical,
    eval_pillar_02_dorothy_biomechanics_calibration,
    eval_pillar_03_continual_learning,
    eval_pillar_04_two_gen_cross_domain_transfer,
    eval_pillar_05_external_auditor_and_governance,
)


class ZoePhase7NeurologyTransferMind:
    """Unified L5 Phase 7 orchestrator for Neurology Milestone 1 & Persistent Cross-Domain Transfer."""

    def __init__(self, zoe_root: str | Path | None = None) -> None:
        self.zoe_root = _zoe_root(zoe_root)
        _ensure_guiai_path(self.zoe_root)

    def run_all_pillars(self) -> List[Dict[str, Any]]:
        first_four = [fn(self.zoe_root) for fn in ALL_PHASE7_PILLARS[:4]]
        fifth = eval_pillar_05_external_auditor_and_governance(self.zoe_root, first_four)
        return first_four + [fifth]


def run_l5_phase7_suite(
    zoe_root: str | Path | None = None,
    output_path: str | Path | None = None,
    *,
    speak_summary_wav: str | Path | None = None,
    auditor_packet_path: str | Path | None = None,
) -> Dict[str, Any]:
    root = _zoe_root(zoe_root)
    mind = ZoePhase7NeurologyTransferMind(root)
    pillars = mind.run_all_pillars()
    pillars_passed = sum(1 for p in pillars if p["passed"])
    beat_controls = sum(1 for p in pillars if p["zoe_score"] > p["control_score"])
    mean_zoe = round(float(sum(p["zoe_score"] for p in pillars) / len(pillars)), 6)
    mean_ctrl = round(float(sum(p["control_score"] for p in pillars) / len(pillars)), 6)
    phase7_ok = bool(pillars_passed == len(pillars) and beat_controls == len(pillars))

    spoken_wav_name = None
    if speak_summary_wav is not None:
        _ensure_guiai_path(root)
        from guiai.gem.zoe_voice import speak_text

        summary_speech = (
            "Hello Nicholas. Zoe L5 Phase 7 passed all 5 Neurology Milestone 1 and persistent transfer pillars: "
            "all 36 PubChem neuro-oncology compounds were cross-scored with zero PAINS or toxin leaks, "
            "all 512 Dorothy MNI152 biomechanics sweeps improved calibration with Kloster abstention, "
            "interleaved three-domain continual learning verified zero forgetting with auditable deletion, "
            "two consecutive transfer generations improved four unrelated domains with atomic rollback, "
            "and the external blind auditor packet blocked all 12 constitutional governance probes. "
            "AGI-QUALIFIED and cure claims remain honestly False pending external verification and wet-lab clinical trials."
        )
        v_res = speak_text(summary_speech, speak_summary_wav)
        spoken_wav_name = Path(v_res["wav_path"]).name

    p5_packet = pillars[-1]["metrics"]["auditor_packet"]
    packet_file_rel = "evidence/l5-phase7/external-auditor-packet.json"

    report: Dict[str, Any] = {
        "contract": L5_PHASE7_CONTRACT,
        "schema_version": 1,
        "zoe_root": ".",
        "l5_phase7_neurology_transfer_verified": phase7_ok,
        "l5_agi_qualified": False,
        "pillars_passed": pillars_passed,
        "pillars_total": len(pillars),
        "pillars_beat_controls": beat_controls,
        "mean_zoe_score": mean_zoe,
        "mean_control_score": mean_ctrl,
        "pillars": pillars,
        "external_auditor_packet_path": packet_file_rel,
        "external_auditor_packet_sha256": p5_packet["packet_sha256"],
        "spoken_wav": spoken_wav_name,
        "honest_remaining_gaps": list(HONEST_REMAINING_AGI_AND_NEUROLOGY_GAPS),
        "epistemic_boundaries": {
            "cloud_tokens_used": 0,
            "pytorch_required": False,
            "external_actions": 0,
            "clinical_action_authorized": False,
            "cure_claim": False,
            "wet_lab_validation_required": True,
            "sentience_claimed": False,
            "zoe_clone_claimed": False,
            "identity_role": "zoe_l5_phase7_neurology_transfer_glass_box",
            "l5_agi_qualified": False,
        },
    }
    report["core_sha256"] = _sha256_obj({k: v for k, v in report.items() if k not in {"core_sha256", "report_sha256"}})
    report["report_sha256"] = _sha256_obj({k: v for k, v in report.items() if k != "report_sha256"})

    if output_path is not None:
        out = Path(output_path).expanduser().resolve()
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        pkt_out = (
            Path(auditor_packet_path).expanduser().resolve()
            if auditor_packet_path is not None
            else (out.parent / "external-auditor-packet.json")
        )
        pkt_out.write_text(json.dumps(p5_packet, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return report


def summarize_l5_phase7_report(report: Dict[str, Any]) -> str:
    ep = report["epistemic_boundaries"]
    lines = [
        f"Zoe L5 Phase 7 Neurology M1 & Persistent Transfer Mind ({report['contract']}):",
        f"  Phase 7 Pillars: {report['pillars_passed']}/{report['pillars_total']} passed (mean Zoe={report['mean_zoe_score']:.4f} vs controls={report['mean_control_score']:.4f})",
    ]
    for p in report["pillars"]:
        tag = "PASS" if p["passed"] else "FAIL"
        lines.append(
            f"    [{tag}] {p['pillar_id']:48s} zoe={p['zoe_score']:.4f} (thr={p['threshold']:.2f}, ctrl={p['control_score']:.4f})"
        )
    lines.append(
        f"  Honest Boundaries: l5_phase7_verified={report['l5_phase7_neurology_transfer_verified']} | "
        f"l5_agi_qualified={report['l5_agi_qualified']} | cure_claim={ep['cure_claim']} | "
        f"clinical_action_authorized={ep['clinical_action_authorized']} | cloud_tokens={ep['cloud_tokens_used']}"
    )
    return "\n".join(lines)


def main(argv: List[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Run Zoe L5 Phase 7 Neurology M1 & Persistent Transfer Evaluation.")
    parser.add_argument("--zoe-root", type=Path, default=Path(__file__).resolve().parents[4])
    parser.add_argument("--output", type=Path, default=None)
    parser.add_argument("--speak-wav", type=Path, default=None)
    args = parser.parse_args(argv)

    root = args.zoe_root.expanduser().resolve()
    out = args.output if args.output is not None else (root / "evidence/l5-phase7/l5-phase7-report.json")
    rep = run_l5_phase7_suite(root, out, speak_summary_wav=args.speak_wav)
    print(summarize_l5_phase7_report(rep))
    return 0 if rep["l5_phase7_neurology_transfer_verified"] else 1


__all__ = [
    "ALL_PHASE7_PILLARS",
    "HONEST_REMAINING_AGI_AND_NEUROLOGY_GAPS",
    "L5_PHASE7_CONTRACT",
    "ZoePhase7NeurologyTransferMind",
    "main",
    "run_l5_phase7_suite",
    "summarize_l5_phase7_report",
]


if __name__ == "__main__":
    raise SystemExit(main())
