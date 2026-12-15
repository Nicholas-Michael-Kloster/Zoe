"""Verification tests for zoe_hromkovic_cc_v1.py (Hromkovic 1997, Chapters 2-5).

Tests exact theorems, inequalities, benchmark constructions, and verified erratum
fixes across all 5 chapters of Juraj Hromkovic's Communication Complexity and
Parallel Computing (Springer EATCS, 1997).
"""
from __future__ import annotations

import math
from pathlib import Path
import sys

ZOE_ROOT = Path(__file__).resolve().parents[1]
DESKTOP_DIR = ZOE_ROOT / "desktop"
if str(DESKTOP_DIR) not in sys.path:
    sys.path.insert(0, str(DESKTOP_DIR))

import zoe_hromkovic_cc_v1 as hcc  # noqa: E402
import zoe_inverse_spine_v1 as spine  # noqa: E402


def test_ch2_dual_field_rank_and_hadamard_ip2_exponential_separation() -> None:
    """Ex. 2.1.5.18, Ex. 2.1.5.21 & Thm. 2.2.2.34: IP_n has rank_GF2 == n vs rank_Q == 2^n - 1."""
    for n in (2, 3, 4):
        ip_mat = hcc.build_inner_product_mod2_matrix(n)
        res = hcc.rank_lower_bound_bits(ip_mat)
        assert res["rank_gf2"] == n
        assert res["rank_q"] == (1 << n) - 1
        assert res["bits_q"] == n
        if n >= 3:
            assert res["exponential_field_gap"] is True
            assert res["bits_q"] > res["bits_gf2"]
        # Upgraded spine.yao_cut_lower_bound_bits must use rank_Q (giving n, not ceil(log2 n))
        assert spine.yao_cut_lower_bound_bits(ip_mat) == n


def test_ch2_kronecker_fooling_gadget_and_sigma_regularity() -> None:
    """Fig. 2.3, Lem. 2.2.2.27, Thm. 2.2.2.28, Def. 2.2.2.25 & Thm. 2.2.2.31."""
    m1 = hcc.build_kronecker_fooling_gadget(1)
    assert len(m1) == 4
    assert hcc.rank_gf2(m1) == 3
    assert hcc.rank_q(m1) == 3
    diag4 = [(i, i) for i in range(4)]
    assert hcc.is_delta_fooling_submatrix(m1, diag4, 1) is True
    # Cyclic 4-node directed graph in M1 is NOT sigma-regular (has 4-cycle 0->1->2->3->0)
    assert hcc.is_sigma_regular_fooling_set(m1, diag4, 1) is False

    m2 = hcc.build_kronecker_fooling_gadget(2)
    assert len(m2) == 16
    assert hcc.rank_gf2(m2) == 9
    assert hcc.rank_q(m2) == 9
    assert hcc.is_delta_fooling_submatrix(m2, [(i, i) for i in range(16)], 1) is True

    # Upper triangular matrix IS 1-regular (acyclic DAG)
    tri4 = [[1 if i <= j else 0 for j in range(4)] for i in range(4)]
    assert hcc.is_sigma_regular_fooling_set(tri4, diag4, 1) is True
    fl = hcc.max_fooling_set_size(tri4)
    assert fl["fool"] == 4
    assert fl["fool"] <= (hcc.rank_gf2(tri4) + 2) ** 2


def test_ch2_tiling_one_way_cc1_and_auy_rectangle_halving() -> None:
    """Thms. 2.2.2.17(i), 2.4.3.8, 2.5.3.5 & 2.5.4.6 (Aho-Ullman-Yannakakis halving)."""
    eye4 = [[1 if i == j else 0 for j in range(4)] for i in range(4)]
    comp4 = [[1 - v for v in row] for row in eye4]

    tiling = hcc.constructive_row_dedup_tiling(eye4)
    assert tiling["distinct_rows"] == 4
    assert tiling["one_way_cc1_bits"] == 2
    assert tiling["tile_count"] <= (1 << (hcc.rank_gf2(eye4) + 1))

    cov1 = hcc.exact_one_monochromatic_cover(eye4)
    cov0 = hcc.exact_one_monochromatic_cover(comp4)
    assert cov1["cov"] == 4
    assert cov1["ncc_bits"] == 2
    assert cov0["cov"] <= 4

    # Verify AUY rectangle-halving protocol computes EVERY entry of eye4 accurately
    max_allowed = cov1["ncc_bits"] * (cov0["ncc_bits"] + 2) + 2
    for r in range(4):
        for c in range(4):
            res = hcc.aho_ullman_yannakakis_halving_eval(eye4, r, c, cov1["cover"], cov0["cover"])
            assert res["exact_match"] is True
            assert res["output"] == eye4[r][c]
            assert res["bits_used"] <= max_allowed


def test_ch2_prime_modulo_fingerprints_and_las_vegas_primorial_pool() -> None:
    """Ex. 2.5.5.6, Lem. 2.5.5.8 & Lem. 2.5.5.9 (with finite-m primorial pool fix)."""
    # 1-sided MC (>= 1/2) holds for n >= 2; strict 2-sided MC (< 1/3) holds for n >= 6
    fp_n2 = hcc.prime_modulo_fingerprint_analysis(3, 1, bit_len=2)
    assert fp_n2["meets_1mc_bound"] is True

    fp_n6 = hcc.prime_modulo_fingerprint_analysis(30, 0, bit_len=6)
    assert fp_n6["meets_1mc_bound"] is True
    assert fp_n6["meets_2mc_strict_bound"] is True
    assert fp_n6["comm_bits"] == math.ceil(2 * math.log2(6))

    # Las Vegas primorial pool for m=8: product of smallest ceil(|S|/2) primes must exceed 2^8
    pool = hcc.las_vegas_primorial_pool(8)
    half = (len(pool) + 1) // 2
    prod = 1
    for p in pool[:half]:
        prod *= p
    assert prod > (1 << 8)
    # Worst-case adversarial difference 2*3*5*7 = 210 < 256 must still differ mod >= |S|/2 primes
    diff_count = sum(1 for p in pool if 210 % p != 0)
    assert diff_count * 2 >= len(pool)


def test_ch26_s_communication_and_ch3_khrapchenko_kw_parity() -> None:
    """Ch. 2.6 Bal_Z/Abal_Z + Ch. 3 Lem. 3.6.4.6, Thm. 3.6.4.7, Ex. 3.6.3.3 & separators."""
    z = {"a", "b", "c", "d", "e", "f"}
    assert hcc.is_z_balanced({"a", "b", "c", "dummy1", "dummy2"}, z, almost=False) is True
    assert hcc.is_z_balanced({"a", "b", "dummy1"}, z, almost=False) is False
    assert hcc.is_z_balanced({"a", "b", "dummy1"}, z, almost=True) is True
    assert hcc.essential_variable_scc1_upper(9) == 4

    # Parity on n = 4 bits: exact Khrapchenko depth lower bound == 2 * log2(4) == 4.0
    n = 4
    tt_par4 = [x.bit_count() & 1 for x in range(1 << n)]
    kw = hcc.khrapchenko_kw_depth_lower_bound(tt_par4, n)
    assert kw["n1"] == 8 and kw["n0"] == 8 and kw["neig"] == 32
    assert kw["depth_lb"] == 4.0
    assert kw["depth_lb_int"] == 4

    idx, bits = hcc.kw_parity_protocol([1, 0, 1, 1], [1, 0, 0, 1])
    assert idx == 2
    assert bits == 4  # 2 * log2(4)

    # Separator bounds
    assert hcc.gamma_s_strong_separator(1, lambda m: math.sqrt(m)) == 0.0
    assert hcc.gamma_s_strong_separator(64, lambda m: math.sqrt(m)) > math.sqrt(64)
    zs = hcc.z_s_poly_separator_cut(64, 8, 1.0, 0.5)
    assert zs <= (2.0 / 0.5) * math.sqrt(64)


def test_ch4_multilective_peeling_and_vlsi_bounds() -> None:
    """Ch. 4 Lem. 4.5.3.1, Thms. 4.3.2.1, 4.3.3.4-5, 4.5.3.4-5."""
    # n = 9 >= 3^(2*1) = 9 for r = 1, |W_i| <= 1
    u0 = {f"u{i}" for i in range(9)}
    v0 = {f"v{i}" for i in range(9)}
    w_seq = [{f"u{i}"} for i in range(9)] + [{f"v{i}"} for i in range(9)]
    peeled = hcc.peel_multilective_sets(w_seq, u0, v0, r=1)
    assert peeled["rounds_b"] <= 2
    assert len(peeled["U"]) >= 1
    assert len(peeled["V"]) >= 1

    hw = hcc.circuit_and_vlsi_lower_bounds(cc_bits=8, one_way_cc1_bits=10, n_inputs=64)
    assert hw["circuit_2d_area_lb"] == 49
    assert hw["vlsi_area_and_processors_lb"] == 10
    assert hw["vlsi_at2_lb"] == 16.0
    assert hw["online_space_bits_lb"] == 9
    assert hw["min_dfa_states_lb"] == 513


def test_ch5_uniform_dfa_nfa_crossing_seq_and_wigderson_primality() -> None:
    """Ch. 5 Thm. 5.2.4.8, Thm. 5.2.4.10, Thms. 5.3.2.3/5.3.3.3 & Wigderson Primality (p. 314)."""
    # L_k = {w in {0,1}* : |w| mod 5 == 0}: exact s(L_5) = ns(L_5) = 5
    k = 5
    l_k = lambda w: (len(w) % k) == 0
    rows = ["0" * i for i in range(1, k + 1)]
    cols = ["0" * j for j in range(k)]
    fool_pairs = [("0" * (k - j), "0" * j) for j in range(k)]
    dfa_res = hcc.uniform_dfa_and_nfa_bounds(l_k, rows, cols, fool_pairs)
    assert dfa_res["min_dfa_states_lb"] == k
    assert dfa_res["uniform_one_way_bits_lb"] == 3  # ceil(log2(5))
    assert dfa_res["generalized_1_fooling_valid"] is True
    assert dfa_res["min_nfa_states_lb_from_fooling"] == k

    # TM crossing sequences (4x pigeonhole fix; guard c_n < 5)
    assert hcc.ntm_crossing_sequence_bounds(4, 8)["ntm_time_lb"] == 0.0
    tm = hcc.ntm_crossing_sequence_bounds(16, 8, space_bits=3)
    assert tm["state_bits_q"] == 3
    assert tm["offline_ts_lb"] == 32.0  # 16 * (16 - 8) / 4
    assert tm["offline_time_given_space_lb"] == 8.0

    # Wigderson primality distinguishing prime p < 2n for n = 2..16
    for n_bits, x_p, y_c in [(2, 3, 2), (4, 13, 15), (8, 251, 221), (12, 4093, 3999)]:
        p = hcc.find_wigderson_distinguishing_prime(x_p, y_c, n_bits)
        assert p < 2 * n_bits
        assert (x_p - y_c) % p != 0


def test_unified_hromkovic_partition_cut_analyzer_integration() -> None:
    """Verify full Ch. 2-5 analyzer and integration in ablation PartitionedAgentWrapper."""
    ip3 = hcc.build_inner_product_mod2_matrix(3)
    report = hcc.analyze_partition_cut_hromkovic(ip3, n_inputs=6, essential_crux_vars=6, observer_states=3)
    assert report["contract"] == hcc.CONTRACT_HROMKOVIC_V1
    assert report["rank_gf2"] == 3
    assert report["rank_q"] == 7
    assert report["exponential_field_gap"] is True
    assert report["best_deterministic_lb_bits"] >= 3
    assert report["tiling_upper_bound_check"] is True
    assert report["fooling_rank_cap_check"] is True
    assert report["observer_dfa_cut_bits"] == 2
    assert report["constitutional"]["advisory_only"] is True
