#!/usr/bin/env python3
"""Comprehensive verification suite for desktop/zoe_leighton_par_v1.py (Leighton 1992)."""

from __future__ import annotations

from fractions import Fraction
import math
import random
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from desktop import zoe_leighton_par_v1 as lei
from desktop.zoe_fuzzy_trace_v26 import evaluate_inverse_spine_v1_audit
from desktop.zoe_inverse_spine_v1 import segmented_prefix_scan


def test_prefix_carry_lookahead_wallace_and_bitplane_mul() -> None:
    # Non-commutative 2x2 matrix prefix + Prob. 1.33 sparse active mask
    mats = [((1, 2), (0, 1)), ((2, 1), (1, 1)), ((3, 0), (1, 2)), ((1, 1), (2, 3))]

    def mm(a, b):
        return (
            (a[0][0] * b[0][0] + a[0][1] * b[1][0], a[0][0] * b[0][1] + a[0][1] * b[1][1]),
            (a[1][0] * b[0][0] + a[1][1] * b[1][0], a[1][0] * b[0][1] + a[1][1] * b[1][1]),
        )

    out, steps = lei.parallel_prefix_tree(mats, mm)
    assert steps == 5
    acc = mats[0]
    for i, got in enumerate(out):
        if i > 0:
            acc = mm(acc, mats[i])
        assert got == acc

    sparse_out, _ = lei.parallel_prefix_tree([10, 99, 20, 30], lambda a, b: a + b, active_mask=[True, False, True, True])
    assert sparse_out == [10, None, 30, 60]

    # Segmented prefix wired through zoe_inverse_spine_v1
    seg = segmented_prefix_scan([2, 3, 5, 7, 11], [True, False, True, False, False])
    assert seg == [2, 5, 5, 12, 23]

    # Carry-lookahead 16-bit addition
    s, c_steps = lei.carry_lookahead_add(0xBEEF, 0xCAFE, 16)
    assert s == 0xBEEF + 0xCAFE
    assert c_steps == 2 * 4 + 1

    # Wallace 3-to-2 CSA reduction
    nums = [12345, 67890, 11111, 22222, 33333, 44444, 55555]
    w = lei.wallace_tree_reduce(nums)
    assert w["sum"] == sum(nums)
    assert w["csa_blocks"] == len(nums) - 2

    # Bit-plane CSA multiply matching Fig. 2-12 (14 * 13 = 182) + p. 301 floor invariant
    bm = lei.bitplane_csa_mul(14, 13, 4)
    assert bm["product"] == 182
    assert bm["exact_floor_invariant_ok"] is True
    bm2 = lei.bitplane_csa_mul(255, 251, 8)
    assert bm2["product"] == 255 * 251
    assert bm2["exact_floor_invariant_ok"] is True


def test_tridiag_lu_prefix_newton_and_crt() -> None:
    # Irreducible diagonally dominant tridiagonal system
    lower = [1, -1, 2, 1]
    diag = [4, 5, 6, 5, 4]
    upper = [-1, 2, -1, 1]
    x_true = [Fraction(1), Fraction(-2), Fraction(3), Fraction(0), Fraction(5)]
    rhs = [
        diag[0] * x_true[0] + upper[0] * x_true[1],
        lower[0] * x_true[0] + diag[1] * x_true[1] + upper[1] * x_true[2],
        lower[1] * x_true[1] + diag[2] * x_true[2] + upper[2] * x_true[3],
        lower[2] * x_true[2] + diag[3] * x_true[3] + upper[3] * x_true[4],
        lower[3] * x_true[3] + diag[4] * x_true[4],
    ]
    assert lei.tridiag_lu_prefix_solve(lower, diag, upper, rhs) == x_true

    # Prob. 1.80 barrier case with upper[1] == 0
    upper_bar = [-1, 0, -1, 1]
    rhs_bar = [
        diag[0] * x_true[0] + upper_bar[0] * x_true[1],
        lower[0] * x_true[0] + diag[1] * x_true[1] + upper_bar[1] * x_true[2],
        lower[1] * x_true[1] + diag[2] * x_true[2] + upper_bar[2] * x_true[3],
        lower[2] * x_true[2] + diag[3] * x_true[3] + upper_bar[3] * x_true[4],
        lower[3] * x_true[3] + diag[4] * x_true[4],
    ]
    assert lei.tridiag_lu_prefix_solve(lower, diag, upper_bar, rhs_bar) == x_true

    # Adaptive Newton reciprocal with p. 58 fix (2^(i+1) + 4)
    nr = lei.newton_reciprocal_leighton(13.75, n_bits=48)
    assert nr["rel_error"] < 1e-12
    assert nr["precision_schedule_bits"][:3] == [6, 8, 12]

    # CRT powering (Thm. 2.1) and primitive-root discrete-log product (Thm. 2.3)
    cp = lei.crt_power(13, 5)
    assert cp["value"] == 13**5
    assert lei.primitive_root_mod_prime(7) == 3
    assert lei.iterated_product_mod_prime([2, 3, 5, 6], 7) == (2 * 3 * 5 * 6) % 7
    assert lei.iterated_product_mod_prime([2, 7, 5], 7) == 0


def test_leiserson_saxe_retiming_and_fig1_126() -> None:
    # Build Fig. 1-126 (4x4 diagonal-broadcast network): k*=1 decoupled vs k*=3 merged
    n = 4
    grid_nodes = [f"c_{r}_{c}" for r in range(n) for c in range(n)]
    base_edges = []
    for r in range(n):
        for c in range(n):
            if r + 1 < n:
                base_edges.append(lei.RetimingEdge(f"c_{r}_{c}", f"c_{r+1}_{c}", 1))
        # Cyclic row broadcast originating at diagonal (r, r) with weight 0
        order = [(r + k) % n for k in range(n)]
        for a, b in zip(order, order[1:]):
            base_edges.append(lei.RetimingEdge(f"c_{r}_{a}", f"c_{r}_{b}", 0))

    # Decoupled hosts: DAG -> k* == 1
    dec_edges = list(base_edges)
    for c in range(n):
        dec_edges.append(lei.RetimingEdge("in_host", f"c_0_{c}", 1))
        dec_edges.append(lei.RetimingEdge(f"c_{n-1}_{c}", "out_host", 0))
    g_dec = lei.RetimingGraph(tuple(["in_host", "out_host"] + grid_nodes), tuple(dec_edges), host="in_host")
    res_dec = lei.min_slowdown_factor(g_dec)
    assert res_dec["feasible"] is True
    assert res_dec["min_slowdown_k"] == 1
    assert g_dec.apply_lag(res_dec["lags_kG"]).is_systolic() is True

    # Merged host -> k* == 3 (Leighton Prob. 1.111-1.112)
    mrg_edges = list(base_edges)
    for c in range(n):
        mrg_edges.append(lei.RetimingEdge("host", f"c_0_{c}", 1))
        mrg_edges.append(lei.RetimingEdge(f"c_{n-1}_{c}", "host", 0))
    g_mrg = lei.RetimingGraph(tuple(["host"] + grid_nodes), tuple(mrg_edges), host="host")
    res_mrg = lei.min_slowdown_factor(g_mrg)
    assert res_mrg["feasible"] is True
    assert res_mrg["min_slowdown_k"] == 3
    assert g_mrg.scale_weights(3).apply_lag(res_mrg["lags_kG"]).is_systolic() is True
    # Prob. 1.133: q(v) = floor(r_k(v) / k) keeps G semisystolic
    assert g_mrg.apply_lag(res_mrg["prob133_q_G"]).is_semisystolic() is True
    assert len(lei.decompose_unit_retimings(res_mrg["lags_kG"])) >= 1

    # Zero-weight cycle rejected
    g_bad = lei.RetimingGraph(
        ("a", "b"),
        (lei.RetimingEdge("a", "b", 0), lei.RetimingEdge("b", "a", 0)),
    )
    assert lei.min_slowdown_factor(g_bad)["feasible"] is False


def test_sec26_mrk_fig237_tropical_and_division_elimination() -> None:
    # Exact Fig. 2-32 & Fig. 2-37 7-node worked trace
    dag = lei.ArithmeticDAG(
        [
            lei.ArithmeticNode(0, "leaf", value=6),
            lei.ArithmeticNode(1, "leaf", value=2),
            lei.ArithmeticNode(2, "add", add_weights={0: 1, 1: 1}),
            lei.ArithmeticNode(3, "add", add_weights={1: 1, 2: 1}),
            lei.ArithmeticNode(4, "mul", mul_inputs=(2, 3)),
            lei.ArithmeticNode(5, "add", add_weights={2: 1, 4: 1}),
            lei.ArithmeticNode(6, "mul", mul_inputs=(3, 4)),
        ]
    )
    res = lei.eval_straight_line_mrk(dag, lei.STANDARD_RING, preprocess_skip_add=False)
    assert res["values"] == [6, 2, 8, 10, 80, 88, 800]
    assert res["initial_degree"] == 3
    assert res["initial_height"] == 8
    assert res["height_trace"][:3] == [8, 4, 2]
    assert res["lemma216_bound_ok"] is True
    assert res["corollary217_bound_ok"] is True
    assert res["lemma218_contraction_ok"] is True
    assert res["within_log32_phase_bound"] is True

    # Offline Skip-Add preprocessing lowers initial height to <= 2*d
    res_pre = lei.eval_straight_line_mrk(dag, lei.STANDARD_RING, preprocess_skip_add=True)
    assert res_pre["values"] == [6, 2, 8, 10, 80, 88, 800]
    assert res_pre["post_preprocess_height"] <= 2 * res_pre["initial_degree"]

    # Sec. 2.6.3 Prob. 2.77 tropical (max, +) self-measurement matches exact inductive values
    trop = lei.compute_circuit_degree_and_height_tropical(dag)
    ind = lei.compute_dag_degrees_and_heights(dag)
    assert trop["degrees"] == ind["degrees"]
    assert trop["heights"] == ind["heights"]

    # Self-squaring & zero-weight absorption edge case
    sq_dag = lei.ArithmeticDAG(
        [
            lei.ArithmeticNode(0, "leaf", value=0),
            lei.ArithmeticNode(1, "leaf", value=5),
            lei.ArithmeticNode(2, "add", add_weights={0: 1, 1: 1}),
            lei.ArithmeticNode(3, "mul", mul_inputs=(2, 2)),  # 5 * 5 = 25
            lei.ArithmeticNode(4, "mul", mul_inputs=(0, 3)),  # 0 * 25 = 0
        ]
    )
    assert lei.eval_straight_line_mrk(sq_dag)["values"] == [0, 5, 5, 25, 0]

    # Sec. 2.6.2 p. 370 counterexample: w_2 = x^2 * (1 - x) / (1 - x) == x^2 even at x == 1!
    prog = [
        ("const", "one", 1),
        ("var", "x", "x"),
        ("sub", "denom", "one", "x"),
        ("recip", "w1", "denom"),
        ("mul", "x2", "x", "x"),
        ("mul", "t", "x2", "denom"),
        ("mul", "w2", "t", "w1"),
    ]
    div_res = lei.eliminate_divisions_homogeneous(
        prog, inputs={"x": 1}, shift_point={"x": 0}, degree_d=2, output_var="w2"
    )
    assert div_res["value"] == Fraction(1)
    assert div_res["reciprocals_eliminated"] == 1
    div_res3 = lei.eliminate_divisions_homogeneous(
        prog, inputs={"x": 7}, shift_point={"x": 0}, degree_d=2, output_var="w2"
    )
    assert div_res3["value"] == Fraction(49)


def test_matrix_inverses_mst_and_mvv_matching() -> None:
    # Sec. 2.4.3 lower-triangular exact block inverse (4x4)
    lt = [[2, 0, 0, 0], [4, 1, 0, 0], [-2, 3, 5, 0], [1, -1, 2, 3]]
    lt_inv = lei.invert_lower_triangular_block_exact(lt)
    for i in range(4):
        for j in range(4):
            val = sum(Fraction(lt[i][k]) * lt_inv[k][j] for k in range(4))
            assert val == (1 if i == j else 0)

    # Sec. 2.4.4 Csanky exact inverse (verifying p. 317 c_{N-1} I fix) & real rank
    mat = [[2, 1, 0], [1, 3, 1], [0, 1, 2]]
    cs = lei.csanky_inverse_exact(mat)
    assert cs["invertible"] is True
    assert cs["det"] == Fraction(8)
    assert cs["real_rank"] == 3
    inv = cs["inverse"]
    for i in range(3):
        for j in range(3):
            val = sum(Fraction(mat[i][k]) * inv[k][j] for k in range(3))
            assert val == (1 if i == j else 0)

    # Singular rank-2 matrix
    sing = [[1, 2, 3], [2, 4, 6], [1, 0, 1]]
    cs_s = lei.csanky_inverse_exact(sing)
    assert cs_s["invertible"] is False
    assert cs_s["real_rank"] == 2

    # Newton-Schulz trace-initialized inverse (Eq. 2.8)
    ns = lei.newton_schulz_inverse(mat, tol=1e-11)
    assert ns["converged"] is True
    for i in range(3):
        for j in range(3):
            assert abs(ns["inverse"][i][j] - float(inv[i][j])) < 1e-10

    # Sec. 2.5.1 Interleaved MST on Figs. 2-17..2-21 9-node textbook graph
    # Nodes 0..8 (1-based 1..9 shifted by -1)
    fig_edges = [
        (0, 1, 0.14), (1, 2, 0.24), (2, 3, 0.12), (3, 4, 0.11),
        (4, 5, 0.25), (5, 6, 0.21), (5, 8, 0.23), (7, 8, 0.19),
        (8, 0, 0.31), (0, 5, 0.37), (0, 3, 0.21), (3, 5, 0.27),
    ]
    mst = lei.interleaved_pointer_jumping_mst(9, fig_edges)
    assert mst["components"] == 1
    assert len(mst["mst_edges"]) == 8
    assert abs(mst["total_weight"] - (0.11 + 0.12 + 0.14 + 0.19 + 0.21 + 0.21 + 0.23 + 0.25)) < 1e-9

    # p. 338 6-node asymmetric-weight deadlock regression check (connected components)
    cc6 = lei.connected_components_leighton(6, [(1, 3), (4, 0), (2, 5), (0, 5), (1, 4), (2, 3)])
    assert cc6["components"] == 1

    # Sec. 2.5.5 MVV RNC Perfect Matching + Theorem 2.10 Tutte-Berge certification
    prism_edges = [(0, 1), (1, 2), (2, 0), (3, 4), (4, 5), (5, 3), (0, 3), (1, 4), (2, 5)]
    pm = lei.mvv_rnc_perfect_matching(6, prism_edges, seed=7)
    assert pm["found"] is True
    assert len(pm["matching"]) == 3
    assert pm["certified_optimal"] is True


def test_hypercube_benes_shuffle_exchange_debruijn_and_hamming() -> None:
    # Eq. (3.1) Fig. 3-3: map (000, 001) to (110, 100) via pi = [1, 3, 2]
    assert lei.hypercube_automorphism_eq31(0b000, 0b000, 0b110, [1, 3, 2], 3) == 0b110
    assert lei.hypercube_automorphism_eq31(0b001, 0b000, 0b110, [1, 3, 2], 3) == 0b100

    # Gray-code array embedding dilation == 1
    for i in range(4):
        for j in range(4):
            u = lei.gray_code_array_embed((i, j), (4, 4))
            if i + 1 < 4:
                v = lei.gray_code_array_embed((i + 1, j), (4, 4))
                assert (u ^ v).bit_count() == 1
            if j + 1 < 4:
                v = lei.gray_code_array_embed((i, j + 1), (4, 4))
                assert (u ^ v).bit_count() == 1

    # DRCB dilation-1 subgraph in H_r (r = 2, 3, 4)
    for r in (2, 3, 4):
        drcb = lei.drcb_tree_embed(r)
        assert len(drcb["edges"]) == (1 << r) - 1
        assert all((u ^ v).bit_count() == 1 for u, v in drcb["edges"])
        cc = lei.connected_components_leighton(1 << r, drcb["edges"])
        assert cc["components"] == 1

    # Normal hypercube wraparound (p. 410)
    sched = [4, 3, 2, 1, 2, 1, 4]
    assert lei.is_normal_hypercube_schedule(sched, 4) is True
    assert lei.is_normal_hypercube_schedule(sched, 5) is False

    # Flip-Bit dynamic tree embedding (Thm. 3.4)
    tree_edges = [(i, 2 * i + 1) for i in range(7)] + [(i, 2 * i + 2) for i in range(7)]
    fb = lei.flip_bit_dynamic_tree_embed(16, tree_edges, root=0, seed=11)
    assert fb["max_dilation"] <= 1

    # Bounded height/width Hamming basis (k=5 -> n=31, dim=26 exercises Lemma 3.8!)
    hb = lei.hamming_bounded_basis(5)
    assert hb["within_leighton_bounds"] is True
    assert hb["width"] <= 13 and hb["height"] <= 6

    # Benes Thm. 3.10 edge-disjoint (Fig. 3-28/3-29 exact 8-port perm & r=0 base case)
    b0 = lei.benes_route_edge_disjoint([1, 0])
    assert b0["edge_disjoint"] is True and b0["exact_match"] is True
    fig328_perm = [5, 3, 4, 7, 0, 1, 2, 6]
    b2 = lei.benes_route_edge_disjoint(fig328_perm)
    assert b2["edge_disjoint"] is True and b2["exact_match"] is True

    # Benes Thm. 3.11 node-disjoint + Shuffle-Exchange Thm. 3.16 (4*log N - 3 steps)
    rng = random.Random(19)
    perm16 = list(range(16))
    rng.shuffle(perm16)
    bn = lei.benes_route_node_disjoint(perm16)
    assert bn["node_disjoint"] is True and bn["exact_match"] is True
    se = lei.shuffle_exchange_route_thm316(perm16)
    assert se["exact_match"] is True and se["steps"] == 4 * 4 - 3

    # Hierholzer de Bruijn sequences (r = 1..5)
    for r in range(1, 6):
        seq = lei.debruijn_sequence_hierholzer(r)
        assert len(seq) == (1 << r)
        doubled = seq + seq
        windows = {doubled[i : i + r] for i in range(1 << r)}
        assert len(windows) == (1 << r)

    # Omega & Baseline butterfly isomorphisms (Figs. 3-105 & 3-108)
    assert lei.omega_to_butterfly_map(0b100, 2, 3) == (0b001, 2)
    assert lei.baseline_to_butterfly_map(0b010, 1, 3) == (0b001, 1)


def test_chernoff_packing_ranade_ida_circuit_switching_sort_eta_and_fft() -> None:
    # Prob. 1.204 p. 262 lower-tail Chernoff counterexample (n=2, P=1.8, gamma=0.5)
    cb = lei.chernoff_lower_tail_fixed(2, 1.8, 0.5)
    assert cb >= 0.01 and abs(cb - 0.3771) < 1e-3

    # Sec. 3.4.3 Packing, Spreading, Monotone routing (Fig. 3-49)
    pk = lei.butterfly_pack_reverse(8, [1, 3, 4, 6, 7])
    assert pk["node_disjoint"] is True and pk["steps"] == 3
    mr = lei.butterfly_monotone_route(8, [(1, 2), (4, 3), (5, 4), (7, 6)])
    assert mr["node_disjoint"] is True and mr["steps"] == 6

    # Sec. 3.4.6 Ranade exact Fig. 3-63..3-68 8-packet Q=1 fixture
    fig_pkts = [
        lei.RanadePacket(0, 0, 1, 2, "A"),
        lei.RanadePacket(1, 0, 2, 3, "B"),
        lei.RanadePacket(2, 1, 1, 5, "C"),
        lei.RanadePacket(3, 1, 3, 6, "D"),
        lei.RanadePacket(4, 2, 2, 8, "E"),
        lei.RanadePacket(5, 2, 3, 9, "F"),
        lei.RanadePacket(6, 3, 0, 1, "G"),
        lei.RanadePacket(7, 3, 0, 5, "H"),
    ]
    ran = lei.ranade_butterfly_route(4, fig_pkts, queue_cap=1, combining=False)
    assert ran["steps"] == 6
    by_label = {payload: st for st, _pid, _dst, payload in ran["deliveries"]}
    assert by_label == {"G": 2, "A": 2, "C": 3, "B": 3, "H": 4, "E": 4, "D": 5, "F": 6}

    # Sec. 3.4.7 Ranade combining at Q=2 verifies Lemma 3.37 (zero real+ghost collisions)
    comb_pkts = [
        lei.RanadePacket(0, 0, 1, 2, 10),
        lei.RanadePacket(1, 1, 1, 2, 20),
        lei.RanadePacket(2, 2, 1, 2, 30),
        lei.RanadePacket(3, 3, 1, 2, 40),
    ]
    r_comb = lei.ranade_butterfly_route(4, comb_pkts, queue_cap=2, combining=True)
    assert r_comb["delivered_count"] == 1
    assert r_comb["deliveries"][0][3] == 100
    assert r_comb["lemma337_real_ghost_collisions"] == 0

    # Sec. 3.4.8 Rabin IDA over GF(2^8) + Sec. 3.6.4 deterministic 2k/3 PRAM quorum
    msg = b"Zoe + ABLATION deterministic inverse-reasoning payload!"
    shares = lei.ida_encode_gf256(msg, m=8, k=4)
    assert lei.ida_decode_gf256([shares[0], shares[2], shares[5], shares[7]], len(msg), k=4) == msg
    assert lei.ida_decode_gf256([shares[1], shares[3], shares[4], shares[6]], len(msg), k=4) == msg
    pram_q = lei.pram_ida_quorum_round(msg, k_copies=6, write_drop_indices=(0, 5), read_drop_indices=(1, 2))
    assert pram_q["lossless_recovery"] is True

    # Sec. 3.4.9 Circuit switching Fig. 3-75 exact verification (p0 = 1, 1/3, 0.1)
    cs1 = lei.circuit_switching_survival_exact(1.0, 10)
    assert cs1["within_sandwich_bounds"] is True
    assert round(cs1["p_final"], 2) == 0.26
    cs3 = lei.circuit_switching_survival_exact(1.0 / 3.0, 10)
    assert round(cs3["throughput_fraction"], 2) == 0.53

    # Sec. 3.5.1 Odd-Even Merge Sort circuit (Fig. 3-82 + exhaustive 2^8 0-1 check!)
    f82 = lei.odd_even_merge_sort_circuit([7, 3, 8, 6, 4, 1, 5, 2])
    assert f82["sorted"] == [1, 2, 3, 4, 5, 6, 7, 8]
    assert f82["depth"] == 6
    for mask in range(256):
        bits = [(mask >> i) & 1 for i in range(8)]
        assert lei.odd_even_merge_sort_circuit(bits)["sorted"] == sorted(bits)

    # Sec. 3.5.4 Butterfly tournament exact eta(lambda) & pitchfork bifurcation fix
    e3 = lei.butterfly_tournament_eta(3.0)
    assert e3["bifurcated"] is False
    assert abs(e3["eta"] - (10.0 + 7.0 * math.sqrt(2.0)) / 16.0) < 1e-12
    g3609 = lei.butterfly_tournament_gamma_bound(3.609, eps=0.0)
    assert g3609["eta"] > 1.133  # Fixes p. 689 downward truncation erratum!
    assert abs(g3609["eta"] - 1.1334751528) < 1e-6
    assert abs(g3609["gamma0"] - 0.8222505458) < 1e-6

    # Sec. 3.7.3 Exact Fermat-ring FFT signed integer convolution
    a_poly = [3, -2, 5, 7, -11]
    b_poly = [-4, 6, 0, -9, 2]
    conv = lei.convolve_exact_fermat_ring(a_poly, b_poly)
    expected = [0] * (len(a_poly) + len(b_poly) - 1)
    for i, av in enumerate(a_poly):
        for j, bv in enumerate(b_poly):
            expected[i + j] += av * bv
    assert conv["coeffs"] == expected

    # Sec. 3.7.4 Parallel Schonhage-Strassen exact integer multiplication
    big_a = (1 << 400) + 0xDEADBEEFCAFEBABE123456789ABCDEF
    big_b = (1 << 380) + 0x1337C0DEFEDCBA9876543210ABCDEF1
    assert lei.schonhage_strassen_mul(big_a, big_b) == big_a * big_b


def test_zoe_and_ablation_live_bridges() -> None:
    cfg_audit = lei.analyze_cfg_leighton_v1(
        ["entry", "b1", "b2", "merge", "exit"],
        [("entry", "b1"), ("entry", "b2"), ("b1", "merge"), ("b2", "merge"), ("merge", "exit")],
        "entry",
        "exit",
    )
    assert cfg_audit["contract"] == "zoe-leighton-par/v1"
    assert cfg_audit["leiserson_saxe_retiming"]["feasible"] is True
    assert cfg_audit["straight_line_mrk"]["lemma218_contraction_ok"] is True
    assert cfg_audit["constitutional"]["advisory_only"] is True
    assert cfg_audit["constitutional"]["clinical_action_authorized"] is False

    pipe_audit = lei.evaluate_leighton_pipeline_audit()
    assert pipe_audit["leiserson_saxe_retiming"]["feasible"] is True
    assert pipe_audit["rabin_ida_quorum"]["lossless_recovery"] is True
    assert pipe_audit["circuit_switching"]["within_sandwich_bounds"] is True
    assert pipe_audit["ranade_combining_check"]["lemma337_real_ghost_collisions"] == 0
    assert len(pipe_audit["audit_sha384"]) == 96

    ft_audit = evaluate_inverse_spine_v1_audit(
        prompt="Verify Leighton straight-line folding and IDA dispersal",
        reply="Verified.",
        gist_summary="All Leighton invariants verified.",
        verbatim_units=["step 1", "step 2"],
        top_probs=[0.96, 0.02, 0.01],
        tau_used=0.16,
    )
    assert ft_audit["leighton_par_v1"]["contract"] == "zoe-leighton-par/v1"
    assert ft_audit["leighton_par_v1"]["rabin_ida_quorum"]["lossless_recovery"] is True
