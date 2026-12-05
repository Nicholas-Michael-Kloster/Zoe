"""Zoe Core Collaborative Research Partner Adapter (`guiai.gem.zoe_collaborative_partner`).

Merges Google DeepMind CellGemma (`google/cellgemma-e4b`) and all Zoe partner variants directly
into Zoe's core `guiai.gem` intelligence package so Zoe operates natively as **A Collaborative
Research Partner** across the 9 Canonical Sisters:

  1. `KlosterCellGemmaCalibrator` (Theorems 1-17: external `A_tau(p)`, `Phi_4(p)`, `K_phi(p)`, `D_K`)
  2. `MechGemmaSurrogate` & `MechanoMimeticTransducer` (Li & Dai 2006 biomechanics <-> `PIEZO1`)
  3. `BehavioralLiteratureIndex` & `SequentialThresholdedSINDy` (Coral orthologs & GBM `GPNMB` PDEs)
  4. `WetwareCMOSBridge` (`NCL-SPEC-CBSI-MZ01` 4-channel optical-redox loop & hydrogel pre-screener)
  5. `RegulatoryDominatorMinCutEngine` & `ResidualBinarySentenceAnalyzer` (`Ablation x CellGemma`, Thm 18)
  6. `TemporalReceptorCellGemmaEngine` & `AuditedEngagementSignalingModel` (Hill-Langmuir + BCE, Thm 19)
  7. `ZoeCollaborativeResearchPartner` (9-Sister frozen KV-prefix sharding + Amazon `Ergo` 1.1T consensus)

Constitutional Invariants (`docs/CONSTITUTION.md`):
  advisory_only = True | executed = False | clinical_action_authorized = False | wet_lab_validation_required = True
"""

from __future__ import annotations

from pathlib import Path
import sys
from typing import Any, Dict

_REPO_ROOT = Path(__file__).resolve().parents[3]
_PARTNER_PKG_ROOT = _REPO_ROOT / "zoe-cellgemma-mech"
if _PARTNER_PKG_ROOT.exists() and str(_PARTNER_PKG_ROOT) not in sys.path:
    sys.path.insert(0, str(_PARTNER_PKG_ROOT))

import zoe_cellgemma_mech as _zcm  # noqa: E402


class ZoePartnerCore:
    """Unified entry point inside `guiai.gem` exposing Zoe's full Collaborative Research Partner stack."""

    MISSION = "Zoe: A Collaborative Research Partner"
    CONSTITUTIONAL = dict(_zcm.CONSTITUTIONAL_FLAGS)

    @classmethod
    def capabilities_manifest(cls) -> Dict[str, Any]:
        return {
            "mission": cls.MISSION,
            "cellgemma_backbone": _zcm.CELLGEMMA_MODEL_ID,
            "ergo_backbone": _zcm.AMAZON_ERGO_SPEC["model_id"],
            "medgemma2_ergo_contract": "zoe-medgemma2-ergo/v1",
            "nine_sister_shards": [s["sister"] for s in _zcm.NINE_SISTER_CELLGEMMA_SHARDS],
            "merged_engines": [
                "KlosterCellGemmaCalibrator (Theorems 1-17)",
                "MechanoMimeticTransducer & MechGemmaSurrogate (Li & Dai 2006)",
                "BehavioralLiteratureIndex & SequentialThresholdedSINDy (GBM & Coral Orthologs)",
                "WetwareCMOSBridge & RGD-Hydrogel Pre-Screener (NCL-SPEC-CBSI-MZ01)",
                "RegulatoryDominatorMinCutEngine & ResidualBinarySentenceAnalyzer (Ablation x CellGemma, Theorem 18)",
                "TemporalReceptorCellGemmaEngine & AuditedEngagementSignalingModel (Hill-Langmuir + BCE + Recurrent Topic SSM, Theorems 19-20)",
                "KlosterPanCNSMasterEquation K_NMK(phi; t) (Duhamel-Ito + Green's PDE + LQ-OER + Fubini Duality, Theorem 21)",
                "ZoeCarbonModel, ZoeCarbonOS & ZoeCarbonDesktopApp (55-Unit Carbon OS + Talk to Zoe Desktop Studio)",
            ],
            "constitutional": dict(cls.CONSTITUTIONAL),
        }

    @classmethod
    def run_partner_health_check(cls) -> Dict[str, Any]:
        thm17 = _zcm.prove_theorem17_sympy()
        thm18 = _zcm.prove_theorem18_bio_binary_duality_sympy()
        thm19 = _zcm.prove_theorem19_bce_hill_cascade_sympy()
        thm20 = _zcm.prove_theorem20_recurrent_topic_specificity_sympy()
        thm21 = _zcm.prove_theorem21_nmk_master_equation_sympy()
        sec5 = _zcm.AuditedEngagementSignalingModel.verify_section5_worked_example()
        rec_topic = _zcm.AuditedEngagementSignalingModel.verify_recurrent_topic_worked_example()
        nmk = _zcm.KlosterPanCNSMasterEquation.evaluate_pan_cns_cohort()
        sharding = _zcm.ZoeCollaborativeResearchPartner.compute_kv_prefix_sharding_speedup()
        return {
            "mission": cls.MISSION,
            "all_theorems_verified": (
                thm17["all_symbolic_checks_passed"]
                and thm18["all_symbolic_checks_passed"]
                and thm19["all_symbolic_checks_passed"]
                and thm20["all_symbolic_checks_passed"]
                and thm21["all_symbolic_checks_passed"]
            ),
            "audited_engagement_example": sec5,
            "audited_recurrent_topic_example": rec_topic,
            "kloster_nmk_exceedance_fraction": nmk["pan_cns_exceedance_fraction"],
            "kv_sharding_wall_speedup_x": sharding["end_to_end_wall_speedup_x"],
            "constitutional": dict(cls.CONSTITUTIONAL),
        }

    @classmethod
    def run_medgemma2_ergo_turn(cls, prompt: str, **kwargs: Any) -> Dict[str, Any]:
        """Delegate a merged MedGemma 2 + Amazon Ergo research turn cleanly to medgemma_ergo_bridge."""
        from .medgemma_ergo_bridge import run_medgemma2_ergo_pipeline

        return run_medgemma2_ergo_pipeline(prompt, **kwargs)

    @classmethod
    def run_unified_constellation(cls, prompt: str, **kwargs: Any) -> Dict[str, Any]:
        """Delegate a unified 9-Sister Zoe model constellation turn cleanly to zoe_model_hub."""
        from .zoe_model_hub import run_zoe_unified_constellation

        return run_zoe_unified_constellation(prompt, **kwargs)

    @classmethod
    def constellation_status(cls, *, probe_loopback: bool = False, **kwargs: Any) -> Dict[str, Any]:
        """Return read-only Zoe model constellation status via zoe_model_hub."""
        from .zoe_model_hub import get_constellation_status

        return get_constellation_status(probe_loopback=probe_loopback, **kwargs)


__all__ = ["ZoePartnerCore", "_zcm"]
