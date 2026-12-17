"""Comprehensive verification suite for Clean-Room CRC Handbook of Parallel Computing
Engines (Rajasekaran & Reif):
  - Chapter 18 (Kliemann & Srivastav): zoe_crc_prob_method_v1.py
  - Chapter 3 (Ibarra & Paun, Membrane Systems) & Chapter 4 (Wang & Sahni, OTIS):
    zoe_crc_membrane_otis_v1.py

Tests every theorem, lemma, algorithm, audited erratum fix, exact BFS/exhaustive enumeration
oracle, and live Zoe/ABLATION operational bridge. Zero U+2014 em dashes.
"""
from __future__ import annotations

from collections import deque
from fractions import Fraction
import math
from pathlib import Path
import random
import sys

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from desktop import zoe_crc_prob_method_v1 as ch18
from desktop import zoe_crc_membrane_otis_v1 as ch34


# =============================================================================
# CHAPTER 18 TESTS: PROBABILISTIC METHOD & PARALLEL DERANDOMIZATION
# =============================================================================


class TestCRCChapter18ConcentrationAndSampleSpaces:
    def test_theorems_18_1_to_18_6_against_exact_pmf_and_errata(self):
        # Exact binomial(n=20, p=0.5) tail vs Thms 18.1, 18.2, 18.3, 18.4, 18.5
        n = 20
        mu = 10.0
        lam = 4.0
        beta = lam / mu  # 0.4
        exact_upper = sum(math.comb(n, k) for k in range(14, n + 1)) / (2 ** n)
        assert exact_upper <= ch18.hoeffding_unit_sum(n, lam)
        g_val, h_val = ch18.chernoff_gh(mu, beta)
        av_up, av_lo = ch18.angluin_valiant(mu, beta)
        assert exact_upper <= g_val <= av_up + 1e-12
        assert h_val is not None and exact_upper <= h_val <= av_lo + 1e-12
        # Boundary beta = 1 -> H(mu, 1) = exp(-mu)
        _, h_one = ch18.chernoff_gh(mu, 1.0)
        assert abs(h_one - math.exp(-mu)) < 1e-12

        # Theorem 18.4 zero-mean erratum guard: rejects p != 0.5, accepts p == 0.5
        with pytest.raises(ValueError):
            ch18.hoeffding_rademacher(4, 2.0, probs=[1.0, 1.0, 1.0, 1.0])
        assert abs(ch18.hoeffding_rademacher(10, 4.0, probs=[0.5] * 10) - math.exp(-0.8)) < 1e-12

        # Theorem 18.5 weighted centered & Theorem 18.6 Alon-Spencer small-p
        w1, w2 = ch18.hoeffding_weighted_centered([0.5, 0.5, 1.0, 1.0], 1.5)
        assert abs(w1 - math.exp(-2.0 * 2.25 / 2.5)) < 1e-12
        assert abs(w2 - min(1.0, 2.0 * w1)) < 1e-12
        as_up, as_lo = ch18.alon_spencer_small_p([0.1] * 20, 2.0)
        assert 0.0 < as_lo <= as_up <= 1.0

    def test_fixed_condprob_and_condexp_max_min(self):
        # F(x) = x0 + 2*x1 - x2 on {0,1}^3, E[F] = 1
        def f_val(x):
            return Fraction(x[0] + 2 * x[1] - x[2])

        def cond_e(prefix):
            k = len(prefix)
            rem = 3 - k
            tot = Fraction(0)
            for mask in range(1 << rem):
                tail = tuple((mask >> b) & 1 for b in range(rem))
                tot += f_val(prefix + tail)
            return tot / (1 << rem)

        x_max, v_max, _ = ch18.cond_exp_solve([[0, 1]] * 3, cond_e, objective="max")
        x_min, v_min, _ = ch18.cond_exp_solve([[0, 1]] * 3, cond_e, objective="min")
        assert x_max == (1, 1, 0) and v_max == Fraction(3) >= cond_e(())
        assert x_min == (0, 0, 1) and v_min == Fraction(-1) <= cond_e(())

        # CONDPROB: event E = {sum(x) >= 2} has P[E] = 1/2 > 0
        def fail_prob(prefix):
            rem = 3 - len(prefix)
            fails = sum(
                1 for mask in range(1 << rem)
                if sum(prefix) + mask.bit_count() < 2
            )
            return fails / float(1 << rem)

        x_ok, trace = ch18.cond_prob_solve([[0, 1]] * 3, fail_prob)
        assert sum(x_ok) >= 2 and trace[-1] == 0.0
        assert all(trace[i + 1] <= trace[i] + 1e-12 for i in range(len(trace) - 1))

    def test_abi_kwise_prop18_2_thm18_7_and_luby_thm18_8_exhaustive(self):
        # Exhaustive check for (n=7, k=3): every triple hits all 8 patterns with exact prob 1/8
        abi = ch18.ABIKWiseSpace(7, 3)
        assert abi.seed_bits == 4 and abi.sample_space_size == 16
        assert abi.verify_gf2_row_independence([0, 3, 6]) is True
        all_rows = [abi.sample(s) for s in range(abi.sample_space_size)]
        for i in range(7):
            for j in range(i + 1, 7):
                for r in range(j + 1, 7):
                    fc = ch18.verify_fourier_closeness(all_rows, [i, j, r])
                    assert fc["l1_distance"] < 1e-12
                    assert fc["max_nonempty_bias"] < 1e-12
                    assert fc["parseval_exact_match"] is True

        # Exhaustive Luby Thm. 18.8: exact marginals floor(p_j * q) / q & zero pairwise covariance
        probs = [0.2, 0.45, 0.75, 0.9, 0.1]
        luby = ch18.LubyPairwiseSpace(probs)
        samples = [luby.sample(s) for s in range(luby.sample_space_size)]
        tot = len(samples)
        for j in range(len(probs)):
            emp = Fraction(sum(row[j] for row in samples), tot)
            assert emp == luby.exact_marginals[j]
        for i in range(len(probs)):
            for j in range(i + 1, len(probs)):
                joint = Fraction(sum(row[i] * row[j] for row in samples), tot)
                assert joint == luby.exact_marginals[i] * luby.exact_marginals[j]

    def test_aghp_eps_bias_and_corrected_diaconis_shahshahani(self):
        aghp = ch18.AGHPEpsBiasSpace(n=8, eps=0.25, symmetrize_uniform=True)
        samples = [aghp.sample(s) for s in range(aghp.sample_space_size)]
        fc = ch18.verify_fourier_closeness(samples, [0, 2, 5, 7])
        assert fc["max_nonempty_bias"] <= 0.25 + 1e-12
        assert fc["parseval_exact_match"] is True
        assert fc["diaconis_shahshahani_holds"] is True
        assert fc["sharp_linf_holds"] is True
        assert fc["l1_distance"] <= fc["vazirani_cor18_2_l1_bound"] + 1e-12

        # Naor-Naor Thm. 18.9(ii) almost k-wise space
        nn = ch18.NaorNaorAlmostKWiseSpace(n=7, k=2, eps=0.5)
        assert nn.seed_bits > 0 and len(nn.sample(0)) == 7


class TestCRCChapter18DerandomizationAndOptimization:
    def test_thm18_10_exact_bucketed_z2_parity_sum(self):
        # MAX-CUT + 3-XOR + repeated index (b == 0 degenerate term)
        terms = [
            (Fraction(3, 2), (0, 1)),
            (Fraction(-2, 1), (1, 2, 3)),
            (Fraction(5, 4), (2, 4, 5)),
            (Fraction(7, 3), (0, 3, 5)),
            (Fraction(1, 2), (1, 1)),  # Degenerate b == 0 constant term!
        ]
        r_min = ch18.derandomize_z2_parity_sum(6, 3, terms, objective="min")
        r_max = ch18.derandomize_z2_parity_sum(6, 3, terms, objective="max")
        assert r_min["initial_expectation"] == Fraction(1, 2)
        assert r_min["achieved_value"] <= r_min["initial_expectation"]
        assert r_max["achieved_value"] >= r_max["initial_expectation"]
        assert r_min["achieved_value"] < r_max["achieved_value"]

    def test_prop18_3_gf2_cond_prob_and_thm18_11_multivalued(self):
        abi = ch18.ABIKWiseSpace(5, 2)
        rows = [abi.row_masks[0], abi.row_masks[2]]
        # Sum of P[X_I = x | Y_1..Y_t = y] over all x in {0,1}^2 must equal 1.0 identically
        for t in range(abi.seed_bits + 1):
            total_p = sum(
                ch18.gf2_conditional_prob(rows, [x0, x1], 0b101, t, abi.seed_bits)
                for x0 in (0, 1)
                for x1 in (0, 1)
            )
            assert abs(total_p - 1.0) < 1e-12

        # Theorem 18.11 multivalued derandomization on Omega = {0, 1, 2, 3}
        pairs = [(0, 1), (1, 2), (2, 0)]
        res = ch18.derandomize_multivalued_kwise(
            n=3,
            d=4,
            k=2,
            f_eval=lambda a, vals: 1.0 if vals[0] == vals[1] else 0.0,
            active_tuples=pairs,
            objective="min",
        )
        assert res["achieved_value"] <= res["initial_expectation"] + 1e-12

    def test_lfmis_and_luby_mis_derandomized(self):
        # 10-vertex Petersen-like graph with equal-degree vertices testing tie-breaking
        edges = [
            (0, 1), (1, 2), (2, 3), (3, 4), (4, 0),
            (5, 7), (7, 9), (9, 6), (6, 8), (8, 5),
            (0, 5), (1, 6), (2, 7), (3, 8), (4, 9),
        ]
        lf = ch18.lfmis(10, edges)
        assert len(lf) >= 3
        for u in lf:
            for v in lf:
                assert (u, v) not in edges and (v, u) not in edges

        luby = ch18.luby_mis_derandomized(10, edges)
        assert luby["size"] >= 3 and luby["rounds"] >= 1
        assert all(rd["good_edge_ratio"] >= 0.5 for rd in luby["round_trace"])

    def test_low_discrepancy_coloring_half_lap_and_derand_bit_lap(self):
        A_bin = [
            [1, 1, 1, 1, 0, 0, 0, 0],
            [0, 0, 1, 1, 1, 1, 0, 0],
            [0, 0, 0, 0, 1, 1, 1, 1],
            [1, 0, 1, 0, 1, 0, 1, 0],
            [0, 1, 0, 1, 0, 1, 0, 1],
        ]
        sp = ch18.spencer_sequential_coloring(A_bin)
        assert sp["within_spencer_bound"] is True

        kth = ch18.derand_kth_moment_coloring(A_bin, eps=0.35)
        assert kth["all_within_lambda"] is True
        assert kth["discrepancy"] <= 4

        A_real = [
            [0.8, 0.2, 0.6, 0.4, 0.9, 0.1],
            [0.3, 0.7, 0.5, 0.5, 0.2, 0.8],
            [0.6, 0.6, 0.2, 0.9, 0.4, 0.3],
        ]
        p_vec = [0.5, 0.25, 0.75, 0.5, 0.125, 0.875]
        lap = ch18.derand_bit_lap(A_real, p_vec, eps=0.25, L=4)
        assert all(q in (0, 1) for q in lap["q"])
        assert lap["max_error"] < 2.0

        slap = ch18.scaled_lattice_approximation(A_real, p_vec, delta=0.25, eta=0.25)
        assert all(q in (0, 1) for q in slap["q"])
        assert slap["support_error"] <= 3.0

    def test_basis_crashing_automata_fooling_bin_pack_and_pip(self):
        # Exact & Relative Basis Crashing (Thm. 18.17 + heavy-element pinning Erratum #3)
        weights = [0.35, 0.05, 0.08, 0.07, 0.06, 0.09, 0.04, 0.06, 0.11, 0.09]
        constraints = [
            [1, 0, 1, 0, 1, 0, 1, 0, 1, 0],
            [0, 1, 1, 0, 0, 1, 1, 0, 0, 1],
        ]
        ex = ch18.basis_crash_exact(weights, constraints)
        assert ex["support_size"] <= 3 and ex["max_abs_error"] < 1e-10
        rel = ch18.basis_crash_relative(weights, constraints, eps=0.15)
        assert rel["relative_fooling_verified"] is True
        assert rel["pinned_heavy_count"] >= 1

        # Fixed Algorithm 8: FOOL (Thm. 18.18) on mod-3 counter automaton over 4 binary vars
        aut = ch18.RegularAutomaton(
            num_states=3,
            alphabet_size=2,
            start_state=0,
            transitions=((0, 1), (1, 2), (2, 0)),
            state_values=(0.0, 1.0, 2.0),
        )
        var_dists = [[0.4, 0.6], [0.7, 0.3], [0.5, 0.5], [0.2, 0.8]]
        fooled = ch18.fool_automata(var_dists, [aut], eps=0.1)
        assert fooled["relative_fooling_verified"] is True
        assert fooled["support_size"] <= fooled["full_product_size"]
        assert fooled["max_relative_expectation_error"] <= 0.1 + 1e-9

        # Multidimensional Bin Packing (Sec. 18.5.1, Thm. 18.19)
        vecs = [[0.4, 0.3], [0.5, 0.4], [0.3, 0.6], [0.6, 0.2], [0.2, 0.5], [0.4, 0.4]]
        bp = ch18.derandomized_multidim_bin_pack(vecs, [1.5, 1.5], alpha=1.5, tau=0.25)
        assert bp["potential_monotone_ok"] is True
        assert bp["feasible"] is True

        # Srinivasan Derandomized PIP (Sec. 18.5.2, Thms. 18.21-18.22)
        A_pip = [
            [0.6, 0.4, 0.3, 0.7, 0.5, 0.2],
            [0.2, 0.5, 0.8, 0.3, 0.4, 0.6],
        ]
        b_pip = [1.6, 1.7]
        w_pip = [1.0, 0.8, 0.9, 0.7, 0.6, 0.5]
        pip = ch18.srinivasan_derandomized_pip(A_pip, b_pip, w_pip, precision_d=4)
        assert pip["feasible_original_A"] is True
        assert pip["objective"] > 0.0
        assert pip["alteration_exponent_exact"] == 2  # floor(1.6) + 1 = 2 (Erratum #5 fix!)


# =============================================================================
# CHAPTER 3 TESTS: MEMBRANE SYSTEMS / P SYSTEMS (Ibarra & Paun)
# =============================================================================


class TestCRCChapter3MembraneSystems:
    def test_fig3_1_bracket_tree_dissolution_and_p3_4_worked_example(self):
        spec = "[_1 [_2 ]_2 [_3 ]_3 [_4 [_5 ]_5 [_6 [_8 ]_8 [_9 ]_9 ]_6 [_7 ]_7 ]_4 ]_1"
        tree = ch34.MembraneTree.from_brackets(spec)
        assert tree.to_brackets() == spec
        assert tree.is_skin(1) is True
        assert tree.is_elementary(8) is True and tree.is_elementary(6) is False
        tree.nodes[6].objects = ch34.Multiset({"a": 2})
        tree.nodes[8].objects = ch34.Multiset({"b": 3})
        # Simultaneous dissolution of 4 and 6 routes objects & surviving children (5, 7, 8, 9) to skin 1!
        tree.dissolve_membranes([4, 6, 1])  # Skin 1 is protected!
        assert 1 in tree.nodes and 4 not in tree.nodes and 6 not in tree.nodes
        assert tree.nodes[1].objects == ch34.Multiset({"a": 2})
        assert set(tree.nodes[1].children) == {2, 3, 5, 7, 8, 9}

        # Exact p. 3-4 worked example: w = a^5 b^2 c^6, r1: aab -> abcc, r2: bb -> aac
        w0 = ch34.Multiset({"a": 5, "b": 2, "c": 6})
        r1 = ch34.EvolutionRule("r1", ch34.Multiset({"a": 2, "b": 1}), (("a", "here"), ("b", "here"), ("c", "here"), ("c", "here")))
        r2 = ch34.EvolutionRule("r2", ch34.Multiset({"b": 2}), (("a", "here"), ("a", "here"), ("c", "here")))
        vecs = ch34.enumerate_maximal_multisets(w0, [r1, r2])
        assert set(vecs) == {(2, 0), (0, 1)}
        out1 = ch34.apply_single_region_rule_vector(w0, [r1, r2], (2, 0))
        out2 = ch34.apply_single_region_rule_vector(w0, [r1, r2], (0, 1))
        assert out1 == ch34.Multiset({"a": 3, "b": 2, "c": 10})
        assert out2 == ch34.Multiset({"a": 7, "c": 7})

    def test_determinism_confluence_bounded_parallelism_and_sco(self):
        # Confluent nondeterministic system: both branches converge to same terminal multiset {"z": 2}
        w0 = ch34.Multiset({"a": 1, "b": 1})
        rules = [
            ch34.EvolutionRule("r1", ch34.Multiset({"a": 1}), (("x", "here"),)),
            ch34.EvolutionRule("r2", ch34.Multiset({"a": 1}), (("y", "here"),)),
            ch34.EvolutionRule("r3", ch34.Multiset({"x": 1}), (("z", "here"),)),
            ch34.EvolutionRule("r4", ch34.Multiset({"y": 1}), (("z", "here"),)),
            ch34.EvolutionRule("r5", ch34.Multiset({"b": 1}), (("z", "here"),)),
        ]
        audit = ch34.audit_determinism_and_confluence(w0, rules)
        assert audit["deterministic"] is False
        assert audit["confluent"] is True
        assert audit["distinct_halting_multisets"] == ["z^2"]

        # Bounded parallelism Errata 3.2 & 3.3 fixes: 3 applicable rules, n_bound = 2
        w_bp = ch34.Multiset({"a": 1, "b": 1, "c": 1})
        r_bp = [
            ch34.EvolutionRule("ra", ch34.Multiset({"a": 1}), (("x", "here"),)),
            ch34.EvolutionRule("rb", ch34.Multiset({"b": 1}), (("y", "here"),)),
            ch34.EvolutionRule("rc", ch34.Multiset({"c": 1}), (("z", "here"),)),
        ]
        nmax = ch34.select_bounded_parallel_subsets(w_bp, r_bp, "n_max_parallel", n_bound=2)
        assert set(nmax) == {(0, 1), (0, 2), (1, 2)}  # Fixes broken parenthetical!
        leqn = ch34.select_bounded_parallel_subsets(w_bp, r_bp, "leq_n_parallel", n_bound=1)
        assert set(leqn) == {(0,), (1,), (2,)}  # Nonempty -> reduces cleanly to sequential!

        sco_ok = ch34.validate_sco_rules(r_bp)
        assert sco_ok["valid_sco"] is True
        bad_sco = ch34.validate_sco_rules([ch34.EvolutionRule("bad", ch34.Multiset({"a": 1}), (("a", "here"), ("b", "here")))])
        assert bad_sco["valid_sco"] is False

    def test_symport_guard_active_membranes_milano_proteins_and_snp(self):
        tree = ch34.MembraneTree.from_brackets("[_1 [_2 [_3 ]_3 ]_2 ]_1")
        bad_rule = ch34.SymportAntiportRule(membrane_id=1, in_ms=ch34.Multiset({"e": 2}))
        bad_audit = ch34.audit_symport_antiport_system(tree, env_infinite={"e"}, rules=[bad_rule])
        assert bad_audit["well_formed_no_infinite_import"] is False  # Erratum #1 caught!
        with pytest.raises(ValueError):
            ch34.SymportAntiportRule(membrane_id=1)  # Erratum #2 empty multiset rejected!

        # Exact p. 3-14 2^n truth-assignment active membrane system
        am = ch34.build_truth_assignment_p_system(4)
        assert am["steps_taken"] == 5
        assert am["label2_membrane_count"] == 16
        assert am["skin_check_count"] == 16
        assert am["all_polarizations_positive"] is True
        assert am["exact_2n_bijection"] is True

        # Milano theorem: exact 2^1000 in O(n) steps without materializing objects
        mil = ch34.milano_deterministic_counter_sim({"a": 1}, {"a": {"a": 2}}, steps=1000)
        assert mil["counts"]["a"] == (1 << 1000)
        assert mil["bit_length"] == 1001

        # Eq. (3.1) Protein-membrane conservation
        pr = ch34.step_protein_membrane(
            ext_ms=ch34.Multiset({"a": 5}),
            proteins=ch34.Multiset({"p": 2}),
            int_ms=ch34.Multiset({"b": 4}),
            rules=[ch34.ProteinRule("a", "p", "b", "c", "p_prime", "d")],
        )
        assert pr["firings"] == 2 and pr["protein_count_conserved"] is True
        assert pr["proteins"] == ch34.Multiset({"p_prime": 2})

        # Spiking Neural P System (Errata 3.5 n >= c & 3.6 forgetting rule a^s -> lambda)
        n1 = ch34.SNPNeuron(
            neuron_id=1,
            spikes=2,
            firing_rules=(ch34.SNPFiringRule("a*", consume_c=2, delay_d=0),),
            forgetting_rules=(ch34.SNPForgettingRule(exact_s=1),),
        )
        assert n1.firing_rules[0].matches(1) is False  # Erratum 3.5 guard: 1 < c=2!
        assert n1.forgetting_rules[0].matches(1) is True
        n2 = ch34.SNPNeuron(
            neuron_id=2,
            spikes=0,
            firing_rules=(ch34.SNPFiringRule("a", consume_c=1, delay_d=1),),
            is_output=True,
        )
        snp = ch34.simulate_spiking_neural_p([n1, n2], [(1, 2)], steps=4)
        assert snp["total_output_spikes"] == 1


# =============================================================================
# CHAPTER 4 TESTS: OPTICAL TRANSPOSE INTERCONNECTION SYSTEMS (Wang & Sahni)
# =============================================================================


class TestCRCChapter4OTIS:
    def test_optical_model_4d_ray_trace_and_thm4_1_2otis_routing(self):
        opt = ch34.OTISOpticalModel(M=4, N=16)
        assert opt.L == 64 and opt.total_lenslets == 20
        ray = opt.trace_ray(1, 7)
        assert ray["output_2d"] == (7, 1)
        assert ray["lenslet_array1_logical"] == (0, 1)
        assert ray["lenslet_array2_logical"] == (1, 3)
        # Corrected Fig. 4.2 180-deg physical rotation on Plane 3 (2nd lenslet array)
        assert ray["lenslet_array2_physical_rotated180"] == (2, 0)

        # Theorem 4.1 constructive 2-OTIS permutation routing on random & adversarial bijections
        rng = random.Random(2026)
        for N in (4, 9):
            perm = list(range(N * N))
            rng.shuffle(perm)
            res = ch34.route_permutation_2otis(N, perm)
            assert res["verified_exact"] is True and res["otis_moves_used"] <= 2

    def test_otis_mesh_bfs_oracle_4d_grm_gsm_and_thm4_4(self):
        mesh = ch34.OTISMesh(4)  # 16 processors, s=2
        diam, witness = mesh.diameter()
        assert diam == 5 and witness == ((0, 0), (3, 3))
        assert ch34.OTISMesh(1).diameter()[0] == 0  # Degenerate N=1 guard

        # Exhaustive BFS oracle verifying Theorem 4.2 & 4.3 on all 16 x 16 pairs!
        def _bfs_mesh(src):
            dist = {src: 0}
            q = deque([src])
            while q:
                g, p = q.popleft()
                r, c = divmod(p, 2)
                nbrs = []
                for dr, dc in ((-1, 0), (1, 0), (0, -1), (0, 1)):
                    if 0 <= r + dr < 2 and 0 <= c + dc < 2:
                        nbrs.append((g, (r + dr) * 2 + (c + dc)))
                if g != p:
                    nbrs.append((p, g))
                for nb in nbrs:
                    if nb not in dist:
                        dist[nb] = dist[(g, p)] + 1
                        q.append(nb)
            return dist

        max_bfs = 0
        for g1 in range(4):
            for p1 in range(4):
                bf = _bfs_mesh((g1, p1))
                for (g2, p2), d_true in bf.items():
                    max_bfs = max(max_bfs, d_true)
                    assert mesh.shortest_distance((g1, p1), (g2, p2)) == d_true
                    path, cost = mesh.shortest_path((g1, p1), (g2, p2))
                    assert len(path) == d_true and cost.electronic + cost.otis == d_true
        assert max_bfs == diam

        # 4D Mesh simulation (Sec. 4.3.2.2): slowdown <= 3
        grid4 = {(i, j, k, l): (i, j, k, l) for i in range(2) for j in range(2) for k in range(2) for l in range(2)}
        s_local, c_local = mesh.simulate_4d_shift(grid4, axis=3, delta=1)
        assert c_local == ch34.DualMoveCost(1, 0) and s_local[(0, 0, 0, 1)] == (0, 0, 0, 0)
        s_inter, c_inter = mesh.simulate_4d_shift(grid4, axis=1, delta=1)
        assert c_inter == ch34.DualMoveCost(1, 2) and s_inter[(0, 1, 1, 0)] == (0, 0, 1, 0)

        # GRM 1-OTIS 0-E transpose & Theorem 4.4 GSM 4-phase transpose + 5-step GSM row shift
        mat = [[r * 4 + c for c in range(4)] for r in range(4)]
        expected_T = [[mat[c][r] for c in range(4)] for r in range(4)]
        grm_T, c_grm = mesh.transpose_grm(mat)
        assert grm_T == expected_T and c_grm == ch34.DualMoveCost(0, 1)

        gsm_T, c_gsm = mesh.transpose_gsm(mat, mode="SIMD")
        assert gsm_T == expected_T and c_gsm == ch34.DualMoveCost(8, 2)  # 8*(sqrt(4)-1) = 8 E + 2 O!

        shifted, c_sh = mesh.gsm_row_shift_plus_one(mat, fill=-1)
        assert c_sh == ch34.DualMoveCost(3, 2)  # sqrt(4) + 1 = 3 E + 2 O
        for r in range(4):
            assert shifted[r][0] == -1
            assert shifted[r][1:] == mat[r][:3]

    def test_otis_hypercube_bfs_oracle_zane_sim_bpc_and_atlas_errata(self):
        hc = ch34.OTISHypercube(d=2)  # 16 processors, N=4
        diam, witness = hc.diameter()
        assert diam == 5 and witness == ((0, 0), (3, 3))
        assert ch34.OTISHypercube(0).diameter()[0] == 0

        # Exhaustive BFS oracle for Theorem 4.5 & 4.6
        def _bfs_hc(src):
            dist = {src: 0}
            q = deque([src])
            while q:
                g, p = q.popleft()
                nbrs = [(g, p ^ (1 << b)) for b in range(2)]
                if g != p:
                    nbrs.append((p, g))
                for nb in nbrs:
                    if nb not in dist:
                        dist[nb] = dist[(g, p)] + 1
                        q.append(nb)
            return dist

        for g1 in range(4):
            for p1 in range(4):
                bf = _bfs_hc((g1, p1))
                for dst, d_true in bf.items():
                    assert hc.shortest_distance((g1, p1), dst) == d_true
                    path, cost = hc.shortest_path((g1, p1), dst)
                    assert len(path) == d_true and cost.electronic + cost.otis == d_true

        # Zane et al. (2000) 2d-cube simulation across all 4 dimensions
        init = list(range(16))
        for k in range(4):
            nxt, cost = hc.simulate_hypercube_step(init, k)
            expected = [init[q ^ (1 << k)] for q in range(16)]
            assert nxt == expected
            assert cost == (ch34.DualMoveCost(1, 0) if k < 2 else ch34.DualMoveCost(1, 2))

        # BPC bit reversal on 4 bits
        bpc = hc.route_bpc_permutation([3, 2, 1, 0], comp_mask=0b0101)
        assert bpc["verified_exact"] is True and bpc["constructive_2otis_used"] <= 2

        # Atlas errata fixes: Broadcast MIMD OTIS=1, M=0 raises ValueError, ceil on K
        assert ch34.OTISAnalyticalAtlas.mesh_basic_op_cost("broadcast", 16, mode="MIMD") == ch34.DualMoveCost(12, 1)
        with pytest.raises(ValueError):
            ch34.OTISAnalyticalAtlas.mesh_basic_op_cost("consecutive_sum", 16, M=0)
        assert ch34.OTISAnalyticalAtlas.mesh_matmul_cost("M_X_M", 16, mapping="GSM", mem="O(N)", K=3) == ch34.DualMoveCost(60, 4)


class TestCRCOperationalBridgesAndHygiene:
    def test_bridges_and_zero_em_dashes(self):
        s_audit = ch18.evaluate_crc_ch18_support_audit(top_probs=[0.62, 0.21, 0.11, 0.06], tau_used=0.05)
        assert s_audit["contract"] == ch18.CONTRACT
        assert s_audit["basis_crashing_thm18_17"]["relative_fooling_verified"] is True
        assert s_audit["constitutional"] == ch18.CONSTITUTIONAL_FLAGS
        assert len(s_audit["audit_sha384"]) == 96

        mo_audit = ch34.evaluate_crc_membrane_otis_audit(n_compartments=9, otis_d=2)
        assert mo_audit["contract"] == ch34.CONTRACT
        assert mo_audit["membrane_ch3"]["symport_antiport_well_formed"] is True
        assert mo_audit["membrane_ch3"]["active_membrane_2n_verified"] is True
        assert mo_audit["otis_ch4"]["thm4_1_2otis_permutation_verified"] is True
        assert mo_audit["constitutional"] == ch34.CONSTITUTIONAL_FLAGS
        assert len(mo_audit["audit_sha384"]) == 96

        nodes = ["b0", "b1", "b2", "b3", "b4", "b5"]
        edges = [("b0", "b1"), ("b0", "b2"), ("b1", "b3"), ("b2", "b3"), ("b3", "b4"), ("b4", "b5")]
        c18_cfg = ch18.analyze_cfg_crc_ch18_v1(nodes, edges, "b0", "b5")
        assert c18_cfg["pip_crux_packing_thm18_22"]["feasible_original_A"] is True
        assert c18_cfg["discrepancy_coloring_thm18_13"]["all_within_lambda"] is True

        c34_cfg = ch34.analyze_cfg_crc_membrane_otis_v1(nodes, edges, "b0", "b5")
        assert c34_cfg["otis_mesh_ch4"]["diameter_thm4_3"] == 5

        for p in (
            REPO_ROOT / "desktop" / "zoe_crc_prob_method_v1.py",
            REPO_ROOT / "desktop" / "zoe_crc_membrane_otis_v1.py",
            Path(__file__),
        ):
            assert "\u2014" not in p.read_text(encoding="utf-8"), f"U+2014 em dash in {p}"

    def test_live_wiring_in_fuzzy_trace_and_ablation_partition(self):
        from desktop.zoe_fuzzy_trace_v26 import evaluate_inverse_spine_v1_audit

        ft = evaluate_inverse_spine_v1_audit(
            prompt="Audit sparse support and compartment routing",
            reply="Verified.",
            gist_summary="Basis crashing and OTIS 2-move routing passed.",
            verbatim_units=["thm18_17", "thm4_1"],
            top_probs=[0.70, 0.16, 0.09, 0.05],
            tau_used=0.05,
        )
        assert ft["crc_prob_method_v1"]["contract"] == ch18.CONTRACT
        assert ft["crc_prob_method_v1"]["basis_crashing_thm18_17"]["relative_fooling_verified"] is True
        assert ft["crc_membrane_otis_v1"]["contract"] == ch34.CONTRACT
        assert ft["crc_membrane_otis_v1"]["membrane_ch3"]["symport_antiport_well_formed"] is True
        assert ft["crc_membrane_otis_v1"]["otis_ch4"]["thm4_1_2otis_permutation_verified"] is True

        ablation_root = Path("/home/cowboy/ablation")
        if ablation_root.is_dir():
            if str(ablation_root) not in sys.path:
                sys.path.insert(0, str(ablation_root))
            from ablation.zoe_stem.partition_wrapper import preprocess_cfg_inverse_spine

            spine = preprocess_cfg_inverse_spine(
                {
                    "cfg_edges": [["b0", "b1"], ["b0", "b2"], ["b1", "b3"], ["b2", "b3"]],
                    "entry_block": "b0",
                    "sink_block": "b3",
                }
            )
            assert spine["crc_prob_method_v1"]["contract"] == ch18.CONTRACT
            assert spine["crc_prob_method_v1"]["pip_crux_packing_thm18_22"]["feasible_original_A"] is True
            assert spine["crc_membrane_otis_v1"]["contract"] == ch34.CONTRACT
            assert spine["crc_membrane_otis_v1"]["otis_mesh_ch4"]["diameter_thm4_3"] == 5
