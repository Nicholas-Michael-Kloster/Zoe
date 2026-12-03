"""Zoe Collaborative Research Partner: CellGemma, MechGemma, Kloster Metacognition & Amazon Ergo.

Combines Google DeepMind's CellGemma (google/cellgemma-e4b, Apache 2.0, Dec 1, 2026) with:
  1. Nicholas Michael Kloster's Operational Metacognition A_tau(p), Spectral Filtration Moments
     Phi_4(p) = M_4(p)^(1/4), Master Generating Functional K_phi(p) (Theorem 11), Cross-Vocabulary
     Spectral Distance D_K(p, q), Multi-Agent Consensus (Theorem 15), and Residual Perturbation
     Logit Filtration (Theorem 17) applied externally to output logits with zero prompt drift.
  2. Half A -- Mechano-Mimetic Pascals-to-CellGemma Transducer & Ocular/Dermal Anti-Scarring Engine
     grounded in Y. Li & X.-Q. Dai, Biomechanical Engineering of Textiles and Clothing (Woodhead, 2006).
  3. Half B -- MechGemma Fast Residual CBED Biomechanical Surrogate & Unilateral Contact Decoder
     auditing Maison Zoe Carbon v5.0 wearables in < 5 ms.
  4. 9-Sister Honeycomb KV-Prefix Sharding + Companion Bio Stack (C2S-Scale, TxGemma, AlphaFold 3,
     AlphaProteo, MedGemma) + Amazon Ergo (Amazon-FMR/Ergo 1.1T MoE, 1M context) synthesis.

Constitutional Invariants (docs/CONSTITUTION.md):
  advisory_only = True
  executed = False
  clinical_action_authorized = False
  cure_claim = False
  wet_lab_validation_required = True
  sentience_claimed = False
  zoe_clone_claimed = False
  l5_agi_qualified = False
"""

from .kloster_cellgemma_bridge import (
    ASSAY_DECODER_HEADS,
    CELLGEMMA_MODEL_ID,
    CONSTITUTIONAL_FLAGS,
    CellGemmaPromptSpec,
    KlosterCellGemmaCalibrator,
    compile_cellgemma_prompt,
    prove_theorem17_sympy,
    validate_cellgemma_prompt,
)
from .material_testing_templates import (
    MATERIAL_TESTING_INSTRUMENTS,
    build_material_testing_baseline_json,
    build_material_testing_baseline_markdown,
)
from .mechgemma_surrogate import (
    EDDBMSTuple,
    LiDaiBiomechanicsPhysics,
    MechGemmaSurrogate,
    MechanoMimeticTransducer,
)
from .collaborative_research_partner import (
    AMAZON_ERGO_SPEC,
    NINE_SISTER_CELLGEMMA_SHARDS,
    ZoeCollaborativeResearchPartner,
    run_full_partner_verification_suite,
)

__all__ = [
    "AMAZON_ERGO_SPEC",
    "ASSAY_DECODER_HEADS",
    "CELLGEMMA_MODEL_ID",
    "CONSTITUTIONAL_FLAGS",
    "CellGemmaPromptSpec",
    "EDDBMSTuple",
    "KlosterCellGemmaCalibrator",
    "LiDaiBiomechanicsPhysics",
    "MATERIAL_TESTING_INSTRUMENTS",
    "MechGemmaSurrogate",
    "MechanoMimeticTransducer",
    "NINE_SISTER_CELLGEMMA_SHARDS",
    "ZoeCollaborativeResearchPartner",
    "build_material_testing_baseline_json",
    "build_material_testing_baseline_markdown",
    "compile_cellgemma_prompt",
    "prove_theorem17_sympy",
    "run_full_partner_verification_suite",
    "validate_cellgemma_prompt",
]
