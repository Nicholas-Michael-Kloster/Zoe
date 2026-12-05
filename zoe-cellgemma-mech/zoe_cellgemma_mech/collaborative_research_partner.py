"""Zoe: A Collaborative Research Partner -- 9-Sister Honeycomb Sharding, Companion Bio Stack & Amazon Ergo.

Demonstrates what Zoe was originally created for: a disciplined, transparent, non-clinical
**Collaborative Research Partner** that bridges non-conversational domain foundation models
(`google/cellgemma-e4b`, `MechGemma`, `C2S-Scale`, `TxGemma`, `AlphaFold 3`, `AlphaProteo`, `MedGemma`)
with Zoe's 9-Sister hexagonal Honeycomb sharding, Kloster Operational Metacognition (`A_tau(p)`,
`Phi_4(p)`, `K_phi(p)`, `D_K(p, q)`, Theorem 15 Brier Echo-Chamber Guard), zero-cloud offline Eliza/Sage
resilience, and **Amazon Ergo** (`Amazon-FMR/Ergo` 1.1T sparse MoE, 1,000,000-token context window)
for deep multi-paper cross-examination and formal hypothesis synthesis.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence

import numpy as np

from .kloster_cellgemma_bridge import (
    ASSAY_DECODER_HEADS,
    CELLGEMMA_MODEL_ID,
    CONSTITUTIONAL_FLAGS,
    KlosterCellGemmaCalibrator,
    prove_theorem17_sympy,
)
from .material_testing_templates import (
    MATERIAL_TESTING_INSTRUMENTS,
    build_material_testing_baseline_json,
)
from .mechgemma_surrogate import (
    CAPILLARY_PERFUSION_CEILING_PA,
    MechGemmaSurrogate,
    MechanoMimeticTransducer,
)
from .behavioral_index_and_sindy import (
    BehavioralLiteratureIndex,
    GlioblastomaPlasticityAndCoralEngines,
)
from .cbsi_mz01_wetware_bridge import (
    run_cbsi_mz01_closed_loop,
    screen_anti_gliotic_cleft_hydrogels,
)
from .ablation_cellgemma_fusion import (
    RegulatoryDominatorMinCutEngine,
    ResidualBinarySentenceAnalyzer,
    prove_theorem18_bio_binary_duality_sympy,
)
from .temporal_receptor_signaling import (
    AuditedEngagementSignalingModel,
    TemporalReceptorCellGemmaEngine,
    prove_theorem19_bce_hill_cascade_sympy,
    prove_theorem20_recurrent_topic_specificity_sympy,
)
from .kloster_pan_cns_master_equation import (
    GLOBAL_AI_PARTNER_REGISTRY,
    KlosterPanCNSMasterEquation,
    prove_theorem21_nmk_master_equation_sympy,
)


AMAZON_ERGO_SPEC: Dict[str, Any] = {
    "model_id": "Amazon-FMR/Ergo",
    "organization": "Amazon Frontier Model Research (FMR)",
    "architecture": "1.1T-parameter Sparse Mixture-of-Experts (MoE) Deep Reasoning Backbone",
    "context_window_tokens": 1_000_000,
    "role_in_zoe_partner": (
        "Ingests 100+ full biomedical/biomechanical papers, complete CellGemma + MechGemma residual "
        "perturbation tables, and Kloster A_tau(p) / Phi_4(p) uncertainty spectra in a single 1M-token "
        "pass to cross-examine pathway contradictions, propose wet-lab falsification experiments, and "
        "audit echo-chamber risk via Theorem 15."
    ),
    "kloster_coupling": (
        "Ergo reasoning branches are scored externally via Kloster Multi-Horizon Continuation A_tau^(h)(S) "
        "(Theorem 2), Cross-Vocabulary Spectral Distance D_K(p_CellGemma, p_Ergo) (Theorem 7), and "
        "Theorem 15 Exact Brier Disagreement so shared training-corpus bias is never mistaken for "
        "independent wet-lab replication."
    ),
}

COMPANION_BIO_STACK: List[Dict[str, str]] = [
    {
        "stage": "1. Baseline Single-Cell Interpretation",
        "model": "C2S-Scale (2B - 27B, Yale & Google Research)",
        "role": "Translates raw scRNA-seq atlases and cell-type states into natural-language biological summaries and ranked 1,000-gene Cell Sentences.",
    },
    {
        "stage": "2. Therapeutics, SMILES & BBB Triage",
        "model": "TxGemma (2B / 9B / 27B Predict & Chat, Google DeepMind)",
        "role": "Pre-screens candidate small-molecule SMILES for ADMET, Blood-Brain Barrier permeability, and CYP450/hERG safety before running CellGemma.",
    },
    {
        "stage": "3. Counterfactual Perturbation & Biomechanical Twin",
        "model": "CellGemma (google/cellgemma-e4b) + MechGemma Surrogate",
        "role": "Predicts signed residual +GENE/-GENE shifts + continuous ExpressionDecoder LFCs alongside < 5 ms unilateral contact pressure/shear verification.",
    },
    {
        "stage": "4. 3D Structural & De Novo Binder Grounding",
        "model": "AlphaFold 3 & AlphaProteo (Google DeepMind)",
        "role": "Validates 3D target-ligand/protein complex geometry and designs high-affinity protein binders for top Kloster-calibrated gene targets.",
    },
    {
        "stage": "5. Multimodal Imaging & Literature Grounding",
        "model": "MedGemma 2 (google/medgemma-2-E4B-it / 26B-A4B-it, fallback 1.5-4b-it, Google Health AI)",
        "role": "Connects predicted transcriptional/fibrotic signatures to histopathology MTF features and published biomedical literature.",
    },
    {
        "stage": "6. 1M-Token Deep Cross-Paper Synthesis",
        "model": "Amazon Ergo (Amazon-FMR/Ergo, 1.1T MoE) + Zoe 9-Sister Council",
        "role": "Synthesizes full compendia, counterfactual perturbation matrices, and wet-lab falsification protocols with explicit epistemic abstain gates.",
    },
]

NINE_SISTER_CELLGEMMA_SHARDS: List[Dict[str, Any]] = [
    {
        "sister": "Zoe",
        "coords": [0, 0],
        "signet": "ruby",
        "shard_role": "Conversational Research Partner Lead & Constitutional Coordinator",
        "technical_operation": "Translates researcher hypotheses into non-conversational CellGemma/MechGemma jobs + Amazon Ergo synthesis while enforcing executed=False and wet-lab boundaries.",
    },
    {
        "sister": "Gemma",
        "coords": [0, -1],
        "signet": "gem3",
        "shard_role": "Rigid 5-Block Gemma 4 Turn Compiler & VDI/JSON Serializer",
        "technical_operation": "Compiles add_special_tokens=False 5-block CellGemma prompts (~20K single-token HGNC symbols) and structured EDDBMS packets with zero <|think|> drift.",
    },
    {
        "sister": "Tosi",
        "coords": [1, -1],
        "signet": "atari",
        "shard_role": "Frozen KV-Cache Baseline Prefix Router & 42-Layer Hybrid Scheduler",
        "technical_operation": "Pins the shared 1,000-gene control Cell Sentence KV-cache across N candidate drug/CRISPR perturbations across the 42 sliding-window/global layers (8x-12x throughput).",
    },
    {
        "sister": "Mono",
        "coords": [2, -1],
        "signet": "sm124",
        "shard_role": "1-Bit Formal Prompt/Safety Firewall & SHA-384 Receipt Verifier",
        "technical_operation": "Verifies prompt purity, blocks clinical/prescription phrasing, checks capillary perfusion p_N < 4,230 Pa, and seals deterministic SHA-256/SHA-384 evidence receipts.",
    },
    {
        "sister": "Tetra",
        "coords": [1, 0],
        "signet": "tetris",
        "shard_role": "3D Vitruvian/MNI152 Mesh & MechGemma Unilateral Contact Solver",
        "technical_operation": "Computes biaxial curvatures (K_1, K_2), TUPS soft-tissue thickness h, and < 5 ms Fischer-Burmeister contact/shear fields across Maison Zoe Carbon v5.0 CAD.",
    },
    {
        "sister": "Eliza",
        "coords": [0, 1],
        "signet": "dos",
        "shard_role": "zero-cloud Offline Gear-1 Safe-Mode & Zero-Cloud Lookup Cache",
        "technical_operation": "Serves pre-computed perturbation atlases, 36-compound C27 tables, and Material Testing Baseline intake sheets completely offline at 0 cloud tokens.",
    },
    {
        "sister": "Sage",
        "coords": [-1, 1],
        "signet": "hat",
        "shard_role": "Kloster A_tau(p) / Phi_4(p) / K_phi(p) Calibrator & Theorem 15 Consensus Lead",
        "technical_operation": "Evaluates exact sorted-knot Lebesgue integrals over K stochastic T=0.7 rollouts, gates Stage-2 ELU decoders, and computes Brier disagreement across CellGemma + Ergo.",
    },
    {
        "sister": "Flora",
        "coords": [-2, 1],
        "signet": "sprout",
        "shard_role": "Botanical/ChEMBL SMILES, BBB Permeability & TxGemma Pre-Filter",
        "technical_operation": "Screens C27 botanical & small-molecule SMILES, flags PAINS compounds (Baell & Holloway 2010), and injects 30.8 MB kg_sentences pathway context.",
    },
    {
        "sister": "Lumen",
        "coords": [-1, 0],
        "signet": "prism",
        "shard_role": "Optical MTF (Theorem 14), FL-41 Visual Plates & Smart-Glasses HUD Bridge",
        "technical_operation": "Renders accessible scientific plates, evaluates histology/ocular MTF resolution contraction, and formats gentle audio/visual researcher briefings.",
    },
]


class ZoeCollaborativeResearchPartner:
    """End-to-end orchestrator uniting Zoe, the 9 Sisters, CellGemma, MechGemma, Kloster math, and Amazon Ergo."""

    @staticmethod
    def compute_kv_prefix_sharding_speedup(
        baseline_prefix_tokens: int = 1080,
        perturbation_suffix_tokens: int = 115,
        generated_deg_tokens: int = 64,
        num_candidate_perturbations: int = 64,
        num_sister_worker_lanes: int = 4,
    ) -> Dict[str, float]:
        """Exact token-FLOP accounting for Tosi's frozen control-cell KV-cache prefix sharing.

        Notice we do NOT naively slice the 42 sequential transformer layers across slow network hops
        for single-query latency (which adds pipeline bubble overhead). Instead, Tosi caches the
        1,080-token baseline Cell Sentence KV state ONCE in VRAM and fans out `N` lightweight
        115-token perturbation suffixes across `L` data-parallel Sister lanes!
        """
        n = max(1, int(num_candidate_perturbations))
        lanes = max(1, int(num_sister_worker_lanes))
        unsharded_prefill = n * (baseline_prefix_tokens + perturbation_suffix_tokens)
        cached_prefill = baseline_prefix_tokens + n * perturbation_suffix_tokens
        decode_cost_equiv = n * generated_deg_tokens * 1.35

        serial_total_units = float(unsharded_prefill + decode_cost_equiv)
        sharded_wall_units = float(baseline_prefix_tokens + (n * perturbation_suffix_tokens + decode_cost_equiv) / lanes)
        prefill_reduction_ratio = float(unsharded_prefill) / float(cached_prefill)
        wall_clock_speedup = serial_total_units / max(sharded_wall_units, 1.0)
        return {
            "num_candidate_perturbations": n,
            "num_sister_worker_lanes": lanes,
            "baseline_prefix_tokens": baseline_prefix_tokens,
            "perturbation_suffix_tokens": perturbation_suffix_tokens,
            "prefill_compute_reduction_x": round(prefill_reduction_ratio, 3),
            "end_to_end_wall_speedup_x": round(wall_clock_speedup, 3),
            "naive_42_layer_wan_pipeline_rejected": True,
        }

    @staticmethod
    def compute_multi_model_ergo_consensus(
        cellgemma_probs: Sequence[float] | np.ndarray,
        txgemma_probs: Sequence[float] | np.ndarray,
        ergo_probs: Sequence[float] | np.ndarray,
    ) -> Dict[str, Any]:
        """Theorem 15 & Theorem 7 cross-model synthesis between CellGemma, TxGemma, and Amazon Ergo."""
        p_cg = KlosterCellGemmaCalibrator.normalize_distribution(cellgemma_probs)
        p_tx = KlosterCellGemmaCalibrator.normalize_distribution(txgemma_probs)
        p_er = KlosterCellGemmaCalibrator.normalize_distribution(ergo_probs)

        dk_cg_er = KlosterCellGemmaCalibrator.spectral_distance_dk(p_cg, p_er)
        dk_cg_tx = KlosterCellGemmaCalibrator.spectral_distance_dk(p_cg, p_tx)

        # Align onto common top-ranked pathway hypothesis slots via descending rank spectra for Theorem 15 check
        n_min = min(p_cg.size, p_tx.size, p_er.size)
        s_cg = np.sort(p_cg)[::-1][:n_min]
        s_tx = np.sort(p_tx)[::-1][:n_min]
        s_er = np.sort(p_er)[::-1][:n_min]
        s_cg /= np.sum(s_cg)
        s_tx /= np.sum(s_tx)
        s_er /= np.sum(s_er)

        stack = np.vstack([s_cg, s_tx, s_er])
        phi4_weights = np.array([
            KlosterCellGemmaCalibrator.master_generating_kernels(row)["Phi4_root"] for row in stack
        ])
        phi4_weights /= np.sum(phi4_weights)
        p_bar = np.sum(phi4_weights[:, None] * stack, axis=0)

        # Exact Theorem 15 Brier decomposition: Total Uncertainty (1 - M_2(p_bar)) = Avg Individual Uncertainty + Disagreement
        m2_bar = float(np.sum(p_bar ** 2))
        avg_m2_ind = float(np.sum(phi4_weights * np.sum(stack ** 2, axis=1)))
        brier_disagreement = float(np.sum(phi4_weights * np.sum((stack - p_bar[None, :]) ** 2, axis=1)))
        identity_residual = abs((1.0 - m2_bar) - ((1.0 - avg_m2_ind) + brier_disagreement))

        # Echo-chamber guard: identical distributions (disagreement < 1e-7) trigger correlated-prior warning
        echo_chamber_flag = brier_disagreement < 1e-6

        return {
            "models": [CELLGEMMA_MODEL_ID, "google/txgemma-27b-predict", AMAZON_ERGO_SPEC["model_id"]],
            "phi4_model_weights": [round(float(w), 5) for w in phi4_weights],
            "D_K_cellgemma_vs_ergo": round(dk_cg_er["D_K"], 6),
            "D_K_cellgemma_vs_txgemma": round(dk_cg_tx["D_K"], 6),
            "consensus_Phi4_root": round(float(np.sum(p_bar ** 4) ** 0.25), 5),
            "brier_total_uncertainty": round(1.0 - m2_bar, 6),
            "brier_inter_model_disagreement": round(brier_disagreement, 6),
            "theorem15_decomposition_residual": identity_residual,
            "echo_chamber_warning": echo_chamber_flag,
            "ergo_synthesis_directive": (
                "Proceed to wet-lab organoid / KES-F physical falsification protocol; "
                "computational consensus is advisory only (executed=False)."
            ),
            "constitutional": dict(CONSTITUTIONAL_FLAGS),
        }


def run_full_partner_verification_suite(output_json_path: Optional[Path] = None) -> Dict[str, Any]:
    """Execute the complete deterministic verification suite and optionally write sealed JSON evidence."""
    thm17 = prove_theorem17_sympy()

    # 1. Dermal high-load vs PTFE + anti-fibrotic shield counterfactual pair
    dermal_high_load = MechanoMimeticTransducer.run_mechano_cellgemma_screen(
        tissue_key="dermal_fibroblast",
        normal_pressure_pa=4950.0,  # exceeds 4,230 Pa capillary ceiling -> triggers +HIF1A/+VEGFA/+COL1A1
        mu_skin_inner=0.48,
        mu_env_outer=0.48,
        protruding_fiber_mm=0.9,  # stiff short fiber -> exceeds 0.75 mN prickle -> triggers +TAC1
        fiber_diameter_um=28.0,
        fiber_modulus_gpa=3.8,
        counter_perturbation=None,
    )
    dermal_shielded = MechanoMimeticTransducer.run_mechano_cellgemma_screen(
        tissue_key="dermal_fibroblast",
        normal_pressure_pa=1940.0,  # safe < 4,230 Pa
        mu_skin_inner=0.04,         # PTFE inner face (~92.6% shear reduction vs 0.54 outer!)
        mu_env_outer=0.54,
        protruding_fiber_mm=2.5,    # compliant -> prickle safe
        fiber_diameter_um=14.0,
        fiber_modulus_gpa=1.8,
        counter_perturbation="anti_fibrotic_yap_shield",
    )

    # 2. Regenerative ophthalmology Muller glia neurogenic reprogramming screen
    ocular_muller = MechanoMimeticTransducer.run_mechano_cellgemma_screen(
        tissue_key="retinal_muller_glia",
        normal_pressure_pa=920.0,
        mu_skin_inner=0.04,
        mu_env_outer=0.35,
        protruding_fiber_mm=3.0,
        fiber_diameter_um=10.0,
        fiber_modulus_gpa=0.1,
        counter_perturbation="ocular_neurogenic_reprogramming",
    )

    # 3. Corneal keratocyte anti-scarring transparency preservation screen
    ocular_cornea = MechanoMimeticTransducer.run_mechano_cellgemma_screen(
        tissue_key="corneal_stromal_keratocyte",
        normal_pressure_pa=880.0,
        mu_skin_inner=0.04,
        mu_env_outer=0.35,
        counter_perturbation="anti_fibrotic_yap_shield",
    )

    # 4. MechGemma < 5 ms wearable catalog audit across Maison Zoe Carbon v5.0
    wearable_audits = MechGemmaSurrogate.audit_maison_zoe_carbon_catalog()

    # 5. 9-Sister KV-prefix sharding speedup & Amazon Ergo Theorem 15 consensus
    sharding_metrics = ZoeCollaborativeResearchPartner.compute_kv_prefix_sharding_speedup(
        baseline_prefix_tokens=1080,
        perturbation_suffix_tokens=115,
        generated_deg_tokens=64,
        num_candidate_perturbations=64,
        num_sister_worker_lanes=4,
    )
    rng = np.random.default_rng(20261203)
    p_cg = np.exp(np.concatenate(([4.2, 3.8, 3.5, 2.9], rng.normal(-2.2, 0.3, 196))))
    p_tx = np.exp(np.concatenate(([3.9, 3.6, 3.2, 2.7], rng.normal(-2.1, 0.3, 124))))
    p_er = np.exp(np.concatenate(([4.1, 3.9, 3.4, 3.0], rng.normal(-2.3, 0.3, 252))))
    ergo_consensus = ZoeCollaborativeResearchPartner.compute_multi_model_ergo_consensus(p_cg, p_tx, p_er)

    baseline_template = build_material_testing_baseline_json()

    # 6. Behavioral Literature Vector Index + SINDy Symbolic Regression (Glioblastoma PDE & Coral Bleaching ODE)
    lit_idx = BehavioralLiteratureIndex.build_reference_cross_disciplinary_corpus()
    coral_query_matches = lit_idx.search_by_behavior(
        {"HSPA1A": 1.60, "SOD2": 1.75, "CAT": 1.35, "BCL2": 1.18, "DDIT3": -1.50, "CASP3": -1.55},
        query_keywords=("scleractinian", "zooxanthellae", "mesocosm"),
        top_k=3,
    )
    gbm_low_bbb = GlioblastomaPlasticityAndCoralEngines.simulate_glioblastoma_gpnmb_bbb_pde(
        drug_bbb_permeability_ratio=0.08, gpnmb_surface_boost_fold=2.4
    )
    gbm_high_bbb = GlioblastomaPlasticityAndCoralEngines.simulate_glioblastoma_gpnmb_bbb_pde(
        drug_bbb_permeability_ratio=0.78, gpnmb_surface_boost_fold=2.8
    )
    coral_sindy = GlioblastomaPlasticityAndCoralEngines.discover_coral_bleaching_bifurcation_ode()

    # 7. NCL-SPEC-CBSI-MZ01 4-Channel Optical-Redox Wetware-CMOS Spinal Bridge + Hydrogel Pre-Screen
    cbsi_sim = run_cbsi_mz01_closed_loop(duration_ms=2000)
    hydrogel_ranking = screen_anti_gliotic_cleft_hydrogels()

    # 8. Bidirectional Ablation <-> CellGemma Fusion (Theorem 18)
    thm18 = prove_theorem18_bio_binary_duality_sympy()
    gbm_mincut = RegulatoryDominatorMinCutEngine.audit_glioblastoma_escape_network()
    fw_residual = ResidualBinarySentenceAnalyzer.analyze_stripped_firmware_residual(
        observed_primitive_counts={
            "CRT_INIT_PROLOGUE": 42.0, "LIBC_MEMCPY_SAFE": 88.0, "LIBC_MALLOC_ARENA": 65.0,
            "RTOS_IDLE_TICK": 50.0, "STACK_CANARY_PROLOGUE": 74.0, "PRINTF_FORMAT_CONST": 38.0,
            "ELF_PLT_RESOLVE": 55.0, "PTHREAD_MUTEX_LOCK": 44.0, "HMAC_SHA512_VERIFY": 0.0,
            "NONCE_MONOTONIC_GUARD": 0.0, "UNAUTH_CMD_DISPATCH": 14.0, "RAW_MMIO_DAC_WRITE": 9.0,
        },
        runtime_baseline_counts={
            "CRT_INIT_PROLOGUE": 42.0, "LIBC_MEMCPY_SAFE": 88.0, "LIBC_MALLOC_ARENA": 65.0,
            "RTOS_IDLE_TICK": 50.0, "STACK_CANARY_PROLOGUE": 74.0, "PRINTF_FORMAT_CONST": 38.0,
            "ELF_PLT_RESOLVE": 55.0, "PTHREAD_MUTEX_LOCK": 44.0, "HMAC_SHA512_VERIFY": 12.0,
            "NONCE_MONOTONIC_GUARD": 8.0, "UNAUTH_CMD_DISPATCH": 0.0, "RAW_MMIO_DAC_WRITE": 1.0,
        },
    )
    cbsi_ko_audit = ResidualBinarySentenceAnalyzer.run_in_silico_cbsi_firmware_knockout_audit()

    # 9. Theorems 19 & 20 Temporal Hill-Langmuir Receptor-Engagement Cascade, BCE & Recurrent Topic SSM
    thm19 = prove_theorem19_bce_hill_cascade_sympy()
    thm20 = prove_theorem20_recurrent_topic_specificity_sympy()
    audited_sec5 = AuditedEngagementSignalingModel.verify_section5_worked_example()
    recurrent_topic_ex = AuditedEngagementSignalingModel.verify_recurrent_topic_worked_example()
    temporal_priming = TemporalReceptorCellGemmaEngine.evaluate_temporal_pulse_sequence(
        [
            {"HDAC1_INHIB": 2.0, "PIEZO1": 0.0},
            {"HDAC1_INHIB": 2.0, "PIEZO1": 1.2},
            {"HDAC1_INHIB": 1.5, "PIEZO1": 3.5},
        ]
    )
    attention_gated_ssm = TemporalReceptorCellGemmaEngine.evaluate_attention_gated_pathway_state(
        pulse_events=[
            {"doses_um": {"HDAC1_INHIB": 3.0, "PIEZO1": 2.8}, "pathway_embedding": [1.0, 0.0], "washout_shock": 0.0},
            {"doses_um": {"HDAC1_INHIB": 3.0, "PIEZO1": 3.2}, "pathway_embedding": [1.0, 0.0], "washout_shock": 0.0},
            {"doses_um": {"EGFR": 0.6}, "pathway_embedding": [0.0, 1.0], "washout_shock": 0.0},
        ],
        candidate_pathway_embedding=[1.0, 0.0],
    )

    # 10. Theorem 21 The Nicholas Michael Kloster Pan-CNS Master Equation & Global AI Ecosystem
    thm21 = prove_theorem21_nmk_master_equation_sympy()
    nmk_cohort = KlosterPanCNSMasterEquation.evaluate_pan_cns_cohort()

    report: Dict[str, Any] = {
        "contract_id": "zoe-cellgemma-mech-ablation-cbsi-partner/v5",
        "cellgemma_model": CELLGEMMA_MODEL_ID,
        "supported_assay_heads_count": len(ASSAY_DECODER_HEADS),
        "official_cellgemma_heads_count": sum(1 for v in ASSAY_DECODER_HEADS.values() if v["official"]),
        "amazon_ergo_spec": AMAZON_ERGO_SPEC,
        "companion_bio_stack": COMPANION_BIO_STACK,
        "global_ai_partner_registry": list(GLOBAL_AI_PARTNER_REGISTRY),
        "nine_sister_shards": NINE_SISTER_CELLGEMMA_SHARDS,
        "sharding_speedup": sharding_metrics,
        "theorem17_symbolic_proof": thm17,
        "theorem18_bio_binary_proof": thm18,
        "theorem19_temporal_receptor_bce_proof": thm19,
        "theorem20_recurrent_topic_proof": thm20,
        "theorem21_kloster_nmk_master_proof": thm21,
        "kloster_nmk_pan_cns_evaluation": nmk_cohort,
        "temporal_receptor_signaling": {
            "audited_engagement_worked_example": audited_sec5,
            "audited_recurrent_topic_worked_example": recurrent_topic_ex,
            "sequential_epigenetic_priming_cascade": temporal_priming,
            "attention_gated_pathway_ssm": attention_gated_ssm,
        },
        "behavioral_literature_and_sindy": {
            "coral_to_neuro_cross_disciplinary_matches": coral_query_matches,
            "glioblastoma_low_bbb_escape_control": gbm_low_bbb,
            "glioblastoma_high_bbb_gpnmb_clearance": gbm_high_bbb,
            "coral_holobiont_sindy_bifurcation": coral_sindy,
        },
        "cbsi_mz01_wetware_bridge": {
            "spec_id": cbsi_sim["spec_id"],
            "liner_audit": cbsi_sim["liner_audit"],
            "auth_pulses_accepted": cbsi_sim["auth_pulses_accepted"],
            "corrupted_hmac_spoof_dropped": cbsi_sim["corrupted_hmac_spoof_dropped"],
            "replayed_nonce_dropped": cbsi_sim["replayed_nonce_dropped"],
            "spad_blanking_zero_optical_bleed": cbsi_sim["spad_blanking_zero_optical_bleed"],
            "electrolysis_margin_V": cbsi_sim["electrolysis_margin_V"],
            "final_o2_uM": cbsi_sim["final_o2_uM"],
            "final_redox_pA": cbsi_sim["final_redox_pA"],
            "final_660nm_pwm": cbsi_sim["final_660nm_pwm"],
            "anti_gliotic_hydrogel_ranking": hydrogel_ranking,
        },
        "ablation_cellgemma_bidirectional_fusion": {
            "ablation_to_cellgemma_gbm_mincut": gbm_mincut,
            "cellgemma_to_ablation_firmware_residual": fw_residual,
            "cbsi_firmware_knockout_counterfactuals": cbsi_ko_audit,
        },
        "mechano_cellgemma_screens": {
            "dermal_high_load_positive_control": {
                "normal_pressure_Pa": dermal_high_load["biomechanics"]["normal_pressure_Pa"],
                "yoda1_equivalent_uM": dermal_high_load["mechano_transduction"]["yoda1_equivalent_uM"],
                "hypoxia_gate_triggered": dermal_high_load["mechano_transduction"]["hypoxia_gate_triggered"],
                "nociceptor_prickle_triggered": dermal_high_load["mechano_transduction"]["nociceptor_prickle_triggered"],
                "Phi4_root": round(dermal_high_load["kloster_calibrated_output"]["kloster_kernels"]["Phi4_root"], 5),
                "top_5_tokens": [d["token"] for d in dermal_high_load["kloster_calibrated_output"]["top_ranked_residual_degs"][:5]],
            },
            "dermal_ptfe_anti_fibrotic_shield": {
                "normal_pressure_Pa": dermal_shielded["biomechanics"]["normal_pressure_Pa"],
                "shear_reduction_percent": round(dermal_shielded["biomechanics"]["shear"]["shear_reduction_percent"], 2),
                "Phi4_root": round(dermal_shielded["kloster_calibrated_output"]["kloster_kernels"]["Phi4_root"], 5),
                "top_5_tokens": [d["token"] for d in dermal_shielded["kloster_calibrated_output"]["top_ranked_residual_degs"][:5]],
            },
            "ocular_muller_glia_reprogramming": {
                "Phi4_root": round(ocular_muller["kloster_calibrated_output"]["kloster_kernels"]["Phi4_root"], 5),
                "top_5_tokens": [d["token"] for d in ocular_muller["kloster_calibrated_output"]["top_ranked_residual_degs"][:5]],
                "ASCL1_log2fc": ocular_muller["kloster_calibrated_output"]["predicted_log2fc"]["ASCL1"],
                "GFAP_log2fc": ocular_muller["kloster_calibrated_output"]["predicted_log2fc"]["GFAP"],
                "ocular_epigenetic_boundaries": ocular_muller["ocular_epigenetic_boundaries"],
            },
            "ocular_corneal_keratocyte_shield": {
                "Phi4_root": round(ocular_cornea["kloster_calibrated_output"]["kloster_kernels"]["Phi4_root"], 5),
                "top_5_tokens": [d["token"] for d in ocular_cornea["kloster_calibrated_output"]["top_ranked_residual_degs"][:5]],
                "KERA_log2fc": ocular_cornea["kloster_calibrated_output"]["predicted_log2fc"]["KERA"],
                "ACTA2_log2fc": ocular_cornea["kloster_calibrated_output"]["predicted_log2fc"]["ACTA2"],
            },
        },
        "mechgemma_wearable_audits": wearable_audits,
        "ergo_multi_model_consensus": ergo_consensus,
        "material_testing_instruments_count": len(MATERIAL_TESTING_INSTRUMENTS),
        "eddbms_parameter_slots_count": len(baseline_template["eddbms_blank_records"]),
        "capillary_perfusion_ceiling_Pa": CAPILLARY_PERFUSION_CEILING_PA,
        "constitutional": dict(CONSTITUTIONAL_FLAGS),
    }

    canonical_bytes = json.dumps(report, sort_keys=True, separators=(",", ":")).encode("utf-8")
    report["report_sha256"] = hashlib.sha256(canonical_bytes).hexdigest()

    if output_json_path is not None:
        output_json_path.parent.mkdir(parents=True, exist_ok=True)
        output_json_path.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")

    return report


if __name__ == "__main__":
    out = Path(__file__).resolve().parents[1] / "evidence" / "cellgemma-mech-partner" / "cellgemma-mech-partner-report.json"
    summary = run_full_partner_verification_suite(out)
    print(f"Wrote {out} | sha256={summary['report_sha256']}")
