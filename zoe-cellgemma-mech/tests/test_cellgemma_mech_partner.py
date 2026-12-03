"""Comprehensive unit & integration tests for zoe-cellgemma-mech."""

from __future__ import annotations

import importlib.util
from pathlib import Path
import sys

import numpy as np
import pytest

PKG_ROOT = Path(__file__).resolve().parents[1]
if str(PKG_ROOT) not in sys.path:
    sys.path.insert(0, str(PKG_ROOT))
import zoe_cellgemma_mech as zcm


def test_cellgemma_prompt_purity_and_rejection_guards() -> None:
    sentence = ("ACTB", "GAPDH", "PIEZO1", "YAP1", "COL1A1")
    spec = zcm.CellGemmaPromptSpec(
        assay_head="tahoe",
        cell_type="dermal_fibroblast",
        tissue="human_skin",
        ranked_cell_sentence=sentence,
        modality="small_molecule",
        perturbation_name="Yoda1",
        dose_um=2.66,
        smiles="Clc1ccc(cc1Cl)c2nnc(s2)SCC(=O)Nc3cnc(cn3)N",
        kg_context_genes=("PIEZO1", "YAP1"),
    )
    compiled = zcm.compile_cellgemma_prompt(spec)
    assert compiled["tokenizer_kwargs"] == {"add_special_tokens": False}
    assert compiled["validation"]["valid"] is True
    assert "<|think|>" not in compiled["raw_prompt"]
    assert "\u2014" not in compiled["raw_prompt"]
    assert compiled["constitutional"]["executed"] is False
    assert compiled["constitutional"]["advisory_only"] is True
    assert compiled["constitutional"]["clinical_action_authorized"] is False

    # Reject <|think|>, system turns, and U+2014 em dashes
    bad_think = compiled["raw_prompt"].replace("<|turn>model\n", "<|turn>model\n<|think|>")
    assert zcm.validate_cellgemma_prompt(bad_think)["valid"] is False
    bad_sys = "<|turn>system\nYou are helpful<turn|>\n" + compiled["raw_prompt"]
    assert zcm.validate_cellgemma_prompt(bad_sys)["valid"] is False
    bad_dash = compiled["raw_prompt"].replace("Yoda1", "Yoda1 \u2014 agonist")
    assert zcm.validate_cellgemma_prompt(bad_dash)["valid"] is False


def test_kloster_master_kernels_and_theorem17_symbolic_proof() -> None:
    thm17 = zcm.prove_theorem17_sympy()
    assert thm17["all_symbolic_checks_passed"] is True
    assert thm17["quartic_knot_identity_residual"] == 0
    assert thm17["fb_active_contact_residual"] == 0
    assert thm17["fb_open_gap_residual"] == 0

    # Uniform distribution negative control: Gini == 0, Fisher-Rao == 0, conservation == 1
    u_n = np.ones(64, dtype=np.float64) / 64.0
    k_unif = zcm.KlosterCellGemmaCalibrator.master_generating_kernels(u_n)
    assert abs(k_unif["conservation_mass"] - 1.0) < 1e-12
    assert abs(k_unif["gini_persistence_G"]) < 1e-12
    assert abs(k_unif["fisher_rao_distance_to_uniform"]) < 1e-7
    assert abs(k_unif["M4_quartic"] - float(np.sum(u_n ** 4))) < 1e-15

    # Concentrated distribution vs uniform: cross-vocabulary D_K & Pinsker lower bound
    peaked = np.array([0.75, 0.15, 0.05, 0.05] + [0.0] * 12)
    dk = zcm.KlosterCellGemmaCalibrator.spectral_distance_dk(peaked, u_n)
    assert dk["D_K"] > 0.5
    assert dk["n_max_support"] == 64


def test_li_dai_biomechanics_laws_and_ptfe_shear_reduction() -> None:
    phys = zcm.LiDaiBiomechanicsPhysics
    p_lap = phys.laplace_contact_pressure(10.0, 120.0, 5.0, 80.0)
    assert abs(p_lap - 1600.0) < 1e-9

    # Fung QLV relaxation decays monotonically in time
    s0 = phys.fung_qlv_relaxed_stress(1.12, time_s=0.0)["relaxed_stress_Pa"]
    s30 = phys.fung_qlv_relaxed_stress(1.12, time_s=30.0)["relaxed_stress_Pa"]
    assert s0 > s30 > 0.0

    # Dual-sided PTFE inner (0.04) vs cotton outer (0.54) cuts interfacial skin shear by > 90%
    shear = phys.asymmetric_coulomb_shear(2000.0, mu_skin_inner=0.04, mu_env_outer=0.54)
    assert shear["shear_reduction_percent"] > 90.0
    assert shear["internal_glide_active"] is True

    # Radon/Abel projection & Gamma surface abrasion reference R^2 = 0.9481
    radii = np.linspace(0.01, 1.0, 200)
    packing = 0.62 * (1.0 - 0.35 * radii ** 2)
    proj = phys.abel_radon_yarn_packing_projection(radii, packing, chord_x_norm=0.25)
    assert proj > 0.2
    gamma_info = phys.gamma_surface_abrasion_cycles()
    assert gamma_info["reference_model_r2"] == 0.9481
    assert gamma_info["predicted_shirley_cycles"] > 500.0


def test_mechano_mimetic_transducer_and_ocular_screens() -> None:
    high_load = zcm.MechanoMimeticTransducer.run_mechano_cellgemma_screen(
        tissue_key="dermal_fibroblast",
        normal_pressure_pa=4950.0,
        mu_skin_inner=0.48,
        mu_env_outer=0.48,
        protruding_fiber_mm=0.9,
        fiber_diameter_um=28.0,
        fiber_modulus_gpa=3.8,
    )
    assert high_load["mechano_transduction"]["hypoxia_gate_triggered"] is True
    assert high_load["mechano_transduction"]["nociceptor_prickle_triggered"] is True
    log2fc_high = high_load["kloster_calibrated_output"]["predicted_log2fc"]
    assert log2fc_high["COL1A1"] > 0.0
    assert log2fc_high["HIF1A"] > 0.0

    shielded = zcm.MechanoMimeticTransducer.run_mechano_cellgemma_screen(
        tissue_key="dermal_fibroblast",
        normal_pressure_pa=1940.0,
        mu_skin_inner=0.04,
        mu_env_outer=0.54,
        counter_perturbation="anti_fibrotic_yap_shield",
    )
    assert shielded["kloster_calibrated_output"]["predicted_log2fc"]["COL1A1"] < 0.0
    assert shielded["kloster_calibrated_output"]["predicted_log2fc"]["ACTA2"] < 0.0

    ocular = zcm.MechanoMimeticTransducer.run_mechano_cellgemma_screen(
        tissue_key="retinal_muller_glia",
        normal_pressure_pa=920.0,
        counter_perturbation="ocular_neurogenic_reprogramming",
    )
    assert ocular["kloster_calibrated_output"]["predicted_log2fc"]["ASCL1"] > 1.0
    assert ocular["kloster_calibrated_output"]["predicted_log2fc"]["GFAP"] < 0.0
    assert ocular["ocular_epigenetic_boundaries"]["chromatin_atac_seq_validation_required"] is True


def test_mechgemma_wearable_catalog_and_partner_suite(tmp_path: Path) -> None:
    audits = zcm.MechGemmaSurrogate.audit_maison_zoe_carbon_catalog()
    assert len(audits) == 4
    for audit in audits:
        assert audit["passes_all_safety_gates"] is True
        assert audit["capillary_perfusion_safe"] is True
        assert audit["mechanics_decoder"]["fischer_burmeister_residual"] < 1e-12
        assert audit["mechanics_decoder"]["complementarity_product"] == 0.0
        assert audit["inference_latency_ms"] < 25.0

    out_json = tmp_path / "partner-report.json"
    report = zcm.run_full_partner_verification_suite(out_json)
    assert out_json.exists()
    assert len(report["nine_sister_shards"]) == 9
    assert report["sharding_speedup"]["prefill_compute_reduction_x"] > 8.0
    assert report["sharding_speedup"]["end_to_end_wall_speedup_x"] > 5.0
    assert report["ergo_multi_model_consensus"]["theorem15_decomposition_residual"] < 1e-12
    assert report["ergo_multi_model_consensus"]["echo_chamber_warning"] is False

    # Echo-chamber positive detection control when 3 models emit identical distributions
    ident = np.array([0.5, 0.3, 0.15, 0.05])
    echo = zcm.ZoeCollaborativeResearchPartner.compute_multi_model_ergo_consensus(ident, ident, ident)
    assert echo["echo_chamber_warning"] is True

    # Material testing templates zero U+2014 em dashes
    md = zcm.build_material_testing_baseline_markdown()
    assert "\u2014" not in md
    assert "KES-FB1" in md and "FAST-1-4" in md and "SKIN-IN-VIVO-SUITE" in md


def test_behavioral_literature_index_and_sindy_symbolic_regression() -> None:
    idx = zcm.BehavioralLiteratureIndex.build_reference_cross_disciplinary_corpus()
    matches = idx.search_by_behavior(
        {"HSPA1A": 1.60, "SOD2": 1.75, "CAT": 1.35, "BCL2": 1.18, "SLC4A4": 0.92, "DDIT3": -1.50, "CASP3": -1.55},
        query_keywords=("scleractinian", "zooxanthellae", "mesocosm"),
        top_k=3,
    )
    assert matches[0]["record_id"] == "LIT-MARINE-01"
    # Second match is Human Mitochondrial Neuroprotection with ZERO shared keywords but >0.95 behavioral cosine!
    assert matches[1]["record_id"] == "LIT-NEURO-02"
    assert matches[1]["keyword_overlap_count"] == 0
    assert matches[1]["cross_disciplinary_zero_keyword_match"] is True
    assert matches[1]["behavioral_cosine_similarity"] > 0.95

    # Glioblastoma GPNMB + BBB transport PDE lesson (low BBB escapes vs high BBB clears)
    low_bbb = zcm.GlioblastomaPlasticityAndCoralEngines.simulate_glioblastoma_gpnmb_bbb_pde(0.08, 2.4)
    high_bbb = zcm.GlioblastomaPlasticityAndCoralEngines.simulate_glioblastoma_gpnmb_bbb_pde(0.78, 2.8)
    assert low_bbb["in_silico_clearance_achieved"] is False
    assert high_bbb["in_silico_clearance_achieved"] is True

    # Coral 1:1 ortholog bridge + STLSQ sparse symbolic regression (R^2 > 0.9999)
    coral = zcm.GlioblastomaPlasticityAndCoralEngines.discover_coral_bleaching_bifurcation_ode()
    assert coral["algal_psii_kept_explicit_outside_cellgemma"] is True
    assert coral["thermal_resilience_gain_C"] > 0.45
    assert coral["sindy_untreated_ode"]["r2_score"] > 0.9999
    assert coral["sindy_untreated_ode"]["num_active_terms"] == 3


def test_cbsi_mz01_wetware_cmos_loop_and_hydrogel_prescreen() -> None:
    sim = zcm.run_cbsi_mz01_closed_loop(duration_ms=2000)
    assert sim["liner_audit"]["ischemia_safe"] is True
    assert sim["liner_audit"]["stick_locked"] is True
    assert sim["auth_pulses_accepted"] == 4
    assert sim["corrupted_hmac_spoof_dropped"] is True
    assert sim["replayed_nonce_dropped"] is True
    assert sim["spad_blanking_zero_optical_bleed"] is True
    assert sim["electrolysis_margin_V"] > 1.20

    hydrogels = zcm.screen_anti_gliotic_cleft_hydrogels()
    assert hydrogels[0]["id"] == "HYD-01"
    assert hydrogels[0]["seal_resistance_preserved_above_5MOhm"] is True
    assert hydrogels[-1]["id"] == "HYD-03"
    assert hydrogels[-1]["seal_resistance_preserved_above_5MOhm"] is False


def test_ablation_cellgemma_bidirectional_fusion_and_theorem18() -> None:
    thm18 = zcm.prove_theorem18_bio_binary_duality_sympy()
    assert thm18["all_symbolic_checks_passed"] is True

    # Direction 1: Ablation -> CellGemma min-cut breaks parallel EGFR + MET escape (>98M x search reduction)
    escape = zcm.RegulatoryDominatorMinCutEngine.audit_glioblastoma_escape_network()
    assert escape["single_gene_dominator_exists"] is False
    assert escape["min_cut_solution"]["search_space_reduction_x"] > 50_000_000
    assert escape["dead_gatekeeper_findings"][0]["gene"] == "PTEN"

    # Direction 2: CellGemma -> Ablation runtime mean-shift subtraction boosts Phi_4 concentration > 2.0x
    fw = zcm.ResidualBinarySentenceAnalyzer.analyze_stripped_firmware_residual(
        observed_primitive_counts={
            "CRT_INIT_PROLOGUE": 80.0, "LIBC_MEMCPY_SAFE": 95.0, "LIBC_MALLOC_ARENA": 70.0,
            "RTOS_IDLE_TICK": 65.0, "STACK_CANARY_PROLOGUE": 74.0, "PRINTF_FORMAT_CONST": 60.0,
            "ELF_PLT_RESOLVE": 55.0, "PTHREAD_MUTEX_LOCK": 50.0,
            "HMAC_SHA512_VERIFY": 0.0, "UNAUTH_CMD_DISPATCH": 15.0,
        },
        runtime_baseline_counts={
            "CRT_INIT_PROLOGUE": 80.0, "LIBC_MEMCPY_SAFE": 95.0, "LIBC_MALLOC_ARENA": 70.0,
            "RTOS_IDLE_TICK": 65.0, "STACK_CANARY_PROLOGUE": 74.0, "PRINTF_FORMAT_CONST": 60.0,
            "ELF_PLT_RESOLVE": 55.0, "PTHREAD_MUTEX_LOCK": 50.0,
            "HMAC_SHA512_VERIFY": 12.0, "UNAUTH_CMD_DISPATCH": 0.0,
        },
    )
    assert fw["signal_concentration_gain_x"] > 2.0

    # In-silico CBSI-01 firmware knock-out audit proves necessity of every single gate
    ko = {r["knockout_id"]: r for r in zcm.ResidualBinarySentenceAnalyzer.run_in_silico_cbsi_firmware_knockout_audit()}
    assert ko["WILDTYPE_INTACT"]["all_invariants_intact"] is True
    assert ko["KO_HMAC_SHA512_GATE"]["spoof_blocked"] is False
    assert ko["KO_NONCE_REPLAY_GATE"]["replay_blocked"] is False
    assert ko["KO_SPAD_420NM_BLANKING"]["spad_optical_self_blinding_prevented"] is False
    assert ko["KO_REDOX_660NM_THROTTLE"]["all_invariants_intact"] is False


def test_theorem19_temporal_receptor_signaling_and_zoe_core_merge() -> None:
    thm19 = zcm.prove_theorem19_bce_hill_cascade_sympy()
    assert thm19["all_symbolic_checks_passed"] is True

    sec5 = zcm.AuditedEngagementSignalingModel.verify_section5_worked_example()
    assert abs(sec5["unscaled_linear_sum"] - 11.14) < 1e-9
    assert abs(sec5["log_scaled_logit_z"] - 1.98) < 0.005
    assert abs(sec5["calibrated_probability"] - 0.87868) < 0.001
    assert sec5["quiescent_zero_input_probability"] < 0.02
    assert sec5["bce_vs_mse_gradient_rescue_x"] > 60000.0

    priming = zcm.TemporalReceptorCellGemmaEngine.evaluate_temporal_pulse_sequence(
        [
            {"HDAC1_INHIB": 2.0, "PIEZO1": 0.0},
            {"HDAC1_INHIB": 2.0, "PIEZO1": 1.2},
            {"HDAC1_INHIB": 1.5, "PIEZO1": 3.5},
        ]
    )
    assert priming["priming_lift_at_final_step"] > 0.15

    rng = np.random.default_rng(7)
    x_train = rng.uniform(0.0, 1.0, size=(80, 3))
    y_train = ((1.8 * x_train[:, 0] + 2.2 * x_train[:, 1] - 1.6) > 0.0).astype(np.float64)
    fit = zcm.TemporalReceptorCellGemmaEngine.fit_weights_online_bce(x_train, y_train, lr=0.4, epochs=300)
    assert fit["loss_monotonically_reduced"] is True
    assert fit["training_accuracy"] >= 0.90

    # Verify Theorem 20 recurrent state-space decay (lambda = exp(-dt/tau)), 1.658 vector sum, & 85.0% vs 17.7% topic specificity
    thm20 = zcm.prove_theorem20_recurrent_topic_specificity_sympy()
    assert thm20["all_symbolic_checks_passed"] is True

    rec_ex = zcm.AuditedEngagementSignalingModel.verify_recurrent_topic_worked_example()
    assert rec_ex["global_unprojected_h3"] == [1.71, 0.9, 0.9, 1.658]
    assert abs(rec_ex["logit_biology"] - 1.735) < 1e-6
    assert abs(rec_ex["logit_gaming"] - (-1.54)) < 1e-6
    assert abs(rec_ex["prob_biology"] - 0.850) < 0.001
    assert abs(rec_ex["prob_gaming"] - 0.177) < 0.001
    assert rec_ex["topic_specificity_separation"] > 0.67

    gated = zcm.TemporalReceptorCellGemmaEngine.evaluate_attention_gated_pathway_state(
        pulse_events=[
            {"doses_um": {"HDAC1_INHIB": 3.0, "PIEZO1": 2.8}, "pathway_embedding": [1.0, 0.0], "washout_shock": 0.0},
            {"doses_um": {"HDAC1_INHIB": 3.0, "PIEZO1": 3.2}, "pathway_embedding": [1.0, 0.0], "washout_shock": 0.0},
            {"doses_um": {"EGFR": 0.6}, "pathway_embedding": [0.0, 1.0], "washout_shock": 0.0},
        ],
        candidate_pathway_embedding=[1.0, 0.0],
    )
    assert gated["trace"][0]["selective_lambda_t"] > gated["base_lambda"]
    assert gated["final_conditioned_prob"] > 0.60

    # Verify direct merge into Zoe's core guiai.gem package
    guiai_root = PKG_ROOT.parent / "guiai-lab"
    if str(guiai_root) not in sys.path:
        sys.path.insert(0, str(guiai_root))
    from guiai.gem.zoe_collaborative_partner import ZoePartnerCore
    health = ZoePartnerCore.run_partner_health_check()
    assert health["all_theorems_verified"] is True
    assert health["audited_recurrent_topic_example"]["global_unprojected_h3"][3] == 1.658
    assert health["mission"] == "Zoe: A Collaborative Research Partner"


def test_theorem21_kloster_nmk_master_equation_and_carbon_desktop_os() -> None:
    thm21 = zcm.prove_theorem21_nmk_master_equation_sympy()
    assert thm21["all_symbolic_checks_passed"] is True
    assert thm21["credited_author"] == "Nicholas Michael Kloster"

    cohort = zcm.KlosterPanCNSMasterEquation.evaluate_pan_cns_cohort()
    assert cohort["total_cells_evaluated"] == 4 * 8 * 16
    assert cohort["max_fubini_quadrature_discrepancy"] < 1e-10
    assert 0.25 < cohort["pan_cns_exceedance_fraction"] < 0.99

    # Verify Global AI Partner Registry includes Claude, TikTok, YouTube, O'Reilly, Cisco, Fortinet, CellGemma & Ergo
    reg_ids = {r["id"] for r in zcm.GLOBAL_AI_PARTNER_REGISTRY}
    for req in ("anthropic_claude", "google_cellgemma", "tiktok_monolith", "youtube_dnn_ranking", "oreilly_ai", "cisco_ai_defense", "fortinet_fortiai", "amazon_ergo"):
        assert req in reg_ids

    # Verify ZoeCarbonModel, ZoeCarbonOS, and ZoeCarbonDesktopApp ('Talk to Zoe' Desktop Studio)
    guiai_root = PKG_ROOT.parent / "guiai-lab"
    if str(guiai_root) not in sys.path:
        sys.path.insert(0, str(guiai_root))
    from guiai.gem.zoe_carbon_partner_os import ZoeCarbonDesktopApp

    app = ZoeCarbonDesktopApp()
    snap0 = app.os.status_snapshot()
    assert snap0["total_unified_units"] == 55
    assert snap0["orphan_units"] == 0

    t1 = app.send_user_message("Evaluate the Nicholas Michael Kloster Master Equation K_NMK(phi; t)")
    assert t1["council"]["domain"] == "kloster_master_equation"
    assert len(t1["os_receipt"]["receipt_sha384"]) == 96

    t2 = app.send_user_message("How do TikTok and YouTube sequence predictors pair with CellGemma?")
    assert t2["council"]["domain"] == "cellgemma_perturbation"

    md_export = app.export_markdown_session()
    assert "Zoe Carbon OS v5.0" in md_export
    assert "$" not in md_export
