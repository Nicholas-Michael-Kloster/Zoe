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
