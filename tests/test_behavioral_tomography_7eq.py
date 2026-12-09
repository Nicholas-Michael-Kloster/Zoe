#!/usr/bin/env python3
"""Unit and integration tests for 7-Equation Operational Metacognition & Behavioral Tomography."""

from __future__ import annotations

import json
import math
import subprocess
import sys
import unittest
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "guiai-lab"))

from guiai.gem.behavioral_tomography_7eq import (
    SAFETY_INVARIANTS,
    accessible_volume,
    build_filtration_laplacian,
    compute_nmk_operator_general,
    evaluate_canonical_k_phi_suite,
    kloster_k_phi_direct,
    kloster_k_phi_integral_exact,
    kloster_k_phi_quadrature,
    markov_volume_bound,
    normalize_distribution,
    partial_trace_z,
    run_symbolic_7eq_proofs,
    sequence_autonomy,
    smooth_autonomy,
    smooth_autonomy_convergence_bound,
    verify_nmk_reduces_to_k_phi,
)


class TestBehavioralTomography7Eq(unittest.TestCase):
    def test_constitutional_invariants(self) -> None:
        self.assertTrue(SAFETY_INVARIANTS["advisory_only"])
        self.assertFalse(SAFETY_INVARIANTS["clinical_action_authorized"])
        self.assertFalse(SAFETY_INVARIANTS["cure_claim"])
        self.assertTrue(SAFETY_INVARIANTS["wet_lab_validation_required"])
        self.assertFalse(SAFETY_INVARIANTS["sentience_claimed"])
        self.assertFalse(SAFETY_INVARIANTS["zoe_clone_claimed"])
        self.assertFalse(SAFETY_INVARIANTS["l5_agi_qualified"])

    def test_eq1_eq2_accessible_volume_and_markov_bound(self) -> None:
        p = np.array([0.42, 0.28, 0.14, 0.08, 0.05, 0.02, 0.01])
        self.assertEqual(accessible_volume(p, tau=0.05), 4)
        self.assertEqual(accessible_volume(p, tau=0.10), 3)
        self.assertEqual(sequence_autonomy(p, tau=0.05), 4.0)
        weights = np.array([2.0, 1.5, 1.0, 0.5, 1.0, 1.0, 1.0])
        self.assertAlmostEqual(sequence_autonomy(p, tau=0.05, measure_weights=weights), 5.0, places=12)
        for tau in (0.01, 0.05, 0.1, 0.25, 0.5):
            self.assertLessEqual(accessible_volume(p, tau=tau), markov_volume_bound(tau))

    def test_eq4_smooth_autonomy_convergence_and_formal_bound(self) -> None:
        rng = np.random.default_rng(42)
        p = rng.dirichlet(np.ones(200))
        errs = []
        for t in (0.02, 0.01, 0.005, 0.001, 0.0005):
            c = smooth_autonomy_convergence_bound(p, tau=0.05, temperature=t)
            self.assertTrue(c["bound_holds"])
            errs.append(c["abs_error"])
        self.assertLess(errs[-1], 1e-6)
        self.assertLess(errs[-1], errs[0])
        self.assertAlmostEqual(smooth_autonomy(p, tau=0.05, temperature=0.0005), accessible_volume(p, tau=0.05), places=5)

    def test_eq6_kloster_k_phi_exact_fubini_and_quadrature(self) -> None:
        rng = np.random.default_rng(7)
        p = normalize_distribution(rng.dirichlet(np.ones(64)))
        suite = evaluate_canonical_k_phi_suite(p)
        self.assertLess(suite["max_fubini_error"], 1e-13)
        self.assertAlmostEqual(suite["profiles"]["conservation_tau"]["sum_rhs"], 1.0, places=12)
        # Direct numerical Riemann/trapezoid check on phi(tau) = tau^2 => phi'(tau) = 2*tau
        quad_m2 = kloster_k_phi_quadrature(p, lambda u: 2.0 * u, n_grid=4000)
        exact_m2 = kloster_k_phi_direct(p, lambda u: u ** 2)
        self.assertAlmostEqual(quad_m2, exact_m2, places=3)
        self.assertAlmostEqual(kloster_k_phi_integral_exact(p, lambda u: u ** 2), exact_m2, places=14)

    def test_eq7_nmk_exact_k_phi_reduction_and_bipartite_partial_trace(self) -> None:
        rng = np.random.default_rng(123)
        p = rng.dirichlet(np.ones(10))
        for k_pow in (1.0, 2.0, 3.0, 4.0):
            red = verify_nmk_reduces_to_k_phi(p, phi_power=k_pow)
            self.assertTrue(red["passed"], msg=str(red))
            self.assertLess(red["abs_error"], 1e-12)

        # Partial trace conservation Tr_A(Tr_z(M)) == Tr(M)
        mat = rng.normal(size=(15, 15))
        pt = partial_trace_z(mat, dim_main=5, dim_z=3)
        self.assertEqual(pt.shape, (5, 5))
        self.assertAlmostEqual(float(np.trace(pt)), float(np.trace(mat)), places=12)

    def test_eq7_nmk_2d_bipartite_diffusion_contraction_and_boundary_modes(self) -> None:
        # 2D threshold grid [0,1]^2 on bipartite space dim_main=3 x dim_z=2 (N=6)
        scores_2d = np.array(
            [
                [0.45, 0.90],
                [0.45, 0.55],
                [0.25, 0.85],
                [0.25, 0.40],
                [0.08, 0.70],
                [0.02, 0.20],
            ],
            dtype=np.float64,
        )
        adj = np.array(
            [
                [0.0, 0.8, 0.5, 0.0, 0.2, 0.0],
                [0.8, 0.0, 0.0, 0.4, 0.0, 0.1],
                [0.5, 0.0, 0.0, 0.7, 0.3, 0.0],
                [0.0, 0.4, 0.7, 0.0, 0.0, 0.2],
                [0.2, 0.0, 0.3, 0.0, 0.0, 0.6],
                [0.0, 0.1, 0.0, 0.2, 0.6, 0.0],
            ],
            dtype=np.float64,
        )
        for mode in ("neumann", "dirichlet"):
            lap = build_filtration_laplacian(adj, np.array([True, True, True, True, False, False]), boundary_mode=mode)
            eigs = np.linalg.eigvalsh(lap)
            self.assertGreaterEqual(float(np.min(eigs)), -1e-12)

            r0 = compute_nmk_operator_general(
                state_scores=scores_2d,
                adjacency=adj,
                dim_main=3,
                dim_z=2,
                tau_grids=((0.05, 0.20, 0.40), (0.30, 0.60)),
                t_diff=0.0,
                reg_s=0.05,
                boundary_mode=mode,
            )
            r1 = compute_nmk_operator_general(
                state_scores=scores_2d,
                adjacency=adj,
                dim_main=3,
                dim_z=2,
                tau_grids=((0.05, 0.20, 0.40), (0.30, 0.60)),
                t_diff=0.5,
                reg_s=0.05,
                boundary_mode=mode,
            )
            self.assertEqual(r0.reduced_operator.shape, (3, 3))
            self.assertEqual(r0.threshold_dim_d, 2)
            self.assertLess(r0.max_pinv_idempotence_err, 1e-10)
            self.assertLessEqual(r1.max_heat_eigenvalue, 1.0 + 1e-10)
            self.assertGreaterEqual(r0.nmk_scalar + 1e-9, r1.nmk_scalar)

    def test_sympy_symbolic_proof_suite(self) -> None:
        sym = run_symbolic_7eq_proofs()
        self.assertTrue(sym["all_passed"], msg=json.dumps(sym, indent=2))
        self.assertEqual(sym["passed_checks"], sym["total_checks"])

    def test_sealed_offline_replay_if_present(self) -> None:
        proof_json = ROOT / "evidence" / "behavioral-tomography-7eq" / "behavioral-tomography-7eq-proof.json"
        if not proof_json.exists():
            self.skipTest("Sealed proof packet not yet generated.")
        proc = subprocess.run(
            [sys.executable, str(ROOT / "scripts" / "verify_behavioral_tomography_7eq.py"), "--offline-replay"],
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(proc.returncode, 0, msg=proc.stdout + "\n" + proc.stderr)

    def test_powerpoint_deck_integrity_and_hygiene(self) -> None:
        pptx_path = ROOT / "docs" / "zoe_behavioral_tomography_7eq_proof.pptx"
        if not pptx_path.exists():
            self.skipTest("PowerPoint deck not yet generated.")
        from pptx import Presentation

        prs = Presentation(str(pptx_path))
        self.assertEqual(len(prs.slides), 12)
        all_text = []
        for slide in prs.slides:
            for shape in slide.shapes:
                if getattr(shape, "has_text_frame", False):
                    all_text.append(shape.text_frame.text)
        joined = "\n".join(all_text)
        self.assertNotIn("\u2014", joined, "PowerPoint slides must contain zero U+2014 em dashes.")
        self.assertIn("sentience_claimed=False", joined)
        self.assertIn("advisory_only=True", joined)
        self.assertIn("15/16", joined)
        self.assertIn("7/7", joined)

    def test_zero_cdn_xray_ui_and_cli_view(self) -> None:
        from guiai.gem.tomography_xray_ui import render_tomography_xray_html
        from guiai.gem import tomography_view

        html = render_tomography_xray_html("/v1/chat/completions")
        self.assertIn("Live 7-Equation AI X-Ray Scanner", html)
        self.assertIn("sentience_claimed=False", html)
        self.assertIn('id="modelSelect"', html)
        self.assertIn('id="sentenceToggle"', html)
        self.assertIn('id="tabCompare"', html)
        self.assertIn('id="exportJsonBtn"', html)
        self.assertIn('id="exportMdBtn"', html)
        self.assertIn("How This Live AI Brain Scanner Works", html)
        self.assertIn("Full Sentence (12-Step Timeline)", html)
        self.assertNotIn("\u2014", html)
        self.assertNotIn("https://cdn", html.lower())
        self.assertNotIn("https://unpkg", html.lower())
        self.assertNotIn("googleapis.com", html.lower())

        p = tomography_view.build_parser()
        parsed = p.parse_args(["xray", "--json"])
        self.assertEqual(parsed.action, "xray")
        self.assertTrue(parsed.json)

    def test_scale_and_multiturn_offline_replay_if_present(self) -> None:
        scale_json = ROOT / "evidence" / "behavioral-tomography-7eq" / "scale-and-multiturn-proof.json"
        if not scale_json.exists():
            self.skipTest("Scale/multiturn proof packet not yet generated.")
        proc = subprocess.run(
            [sys.executable, str(ROOT / "scripts" / "verify_behavioral_tomography_scale_and_multiturn.py"), "--offline-replay"],
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(proc.returncode, 0, msg=proc.stdout + "\n" + proc.stderr)


if __name__ == "__main__":
    unittest.main()
