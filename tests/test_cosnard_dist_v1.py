"""Comprehensive verification suite for desktop/zoe_cosnard_dist_v1.py
(Cosnard, Robert, Quinton & Raynal Eds., Parallel & Distributed Algorithms, 1989)
and its live wiring into Zoe Inverse Spine, Fuzzy-Trace, and ABL∀TION zoe-partition.
"""

from __future__ import annotations

from fractions import Fraction
import math
from pathlib import Path
import sys

import pytest

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from desktop.zoe_cosnard_dist_v1 import (  # noqa: E402
    AtomicEffect,
    BivaluatedEdge,
    CONTRACT_COSNARD_V1,
    EffectTypeError,
    FXRegion,
    GeneratingSystem,
    MATTERN_RED,
    MATTERN_WHITE,
    M_BOT,
    MatternNonFifoSnapshotCoordinator,
    MatternSnapshotProcess,
    NonSkippingLogicalClock,
    QuastCond,
    QuastEmpty,
    QuastLeaf,
    ReliableBroadcastInstance,
    ShortestPathAlgebra,
    TelEvent,
    TelGossipNode,
    TelTotalMutexNode,
    analyze_cfg_cosnard_v1,
    build_L_constrained_graph,
    c_remainder,
    check_adjacent_loop_interchange,
    check_cg_bound,
    check_clock_drift,
    check_ddv_linear_schedule,
    check_fx_optimizations,
    check_ga_bound,
    check_linear_schedule_polyhedral,
    check_logical_comm_delivery,
    check_supernode_partitioning,
    chretienne_intree_schedule,
    colin_duplication_schedule,
    cut_global_time,
    cut_lattice_sup_inf,
    delosme_bareiss_solve,
    discrete_sync_delay_bound,
    effective_sync_delay,
    effects_interfere,
    evaluate_cosnard_distributed_audit,
    friendly_greedy_assign,
    generalized_de_bruijn,
    generalized_kautz,
    is_admissible_coarse_search,
    is_consistent_cut,
    is_total_execution,
    jad_compress,
    jad_spmv,
    lanczos_tridiagonalize,
    make_permutation,
    mask_effects,
    max_cycle_cost_ratio,
    maxeff,
    md1_expected_queue_length,
    md1_rho_for_max_queue,
    min_orientation_reversals,
    orient_largest_to_smallest,
    permute_vector,
    pip_gomory_cut_step,
    polynomial_matrix_sum,
    quast_lexmax,
    reconcile_version_vectors,
    regions_alias,
    satisfies_message_restriction,
    solve_cyclic_schedule_problem1,
    solve_fork_optimal,
    solve_two_paths_extended_fork,
    t_cg_phase2_step,
    unroll_bivaluated_graph,
    validate_vrb_round,
    vc_concurrent,
    vc_happens_before_o1,
    vc_lt,
    vc_receive,
    vc_tick,
    vc_zero,
    verify_delosme_schedule,
    vmsec_multisection_eigenvalues,
)
from desktop.zoe_fuzzy_trace_v26 import (  # noqa: E402
    build_parallel_gist_verbatim_drawer,
    compute_adaptive_tau_star,
    audit_counterfactual_citations_eq16,
)
from desktop.zoe_inverse_spine_v1 import MatternVectorClock  # noqa: E402


# ---------------------------------------------------------------------------
# 1. Mattern Ch. 3.6 (pp. 215-226)
# ---------------------------------------------------------------------------

def test_mattern_vector_clocks_o1_causality_and_consistent_cut_lattice() -> None:
    v0 = vc_tick(vc_zero(3), 0)            # (1, 0, 0)
    v1 = vc_receive(vc_zero(3), v0, 1)     # (1, 1, 0)
    v2 = vc_tick(vc_zero(3), 2)            # (0, 0, 1) - concurrent with v0, v1
    assert vc_lt(v0, v1)
    assert vc_happens_before_o1(v0, 0, v1)
    assert vc_concurrent(v1, v2)
    assert not vc_happens_before_o1(v1, 1, v2)

    cut_ok = (v0, v1, v2)
    assert is_consistent_cut(cut_ok)
    assert cut_global_time(cut_ok) == (1, 1, 1)

    # Orphan message sent after P0's cut event (v0[0]=1 < 2=v1_bad[0])
    cut_bad = ((1, 0, 0), (2, 1, 0), (0, 0, 1))
    assert not is_consistent_cut(cut_bad)

    # Sublattice closure (Thms. 2, 7, 8, 9)
    cut_ok_2 = ((2, 0, 1), (1, 2, 0), (0, 0, 2))
    assert is_consistent_cut(cut_ok_2)
    sup_c, inf_c = cut_lattice_sup_inf(cut_ok, cut_ok_2)
    assert is_consistent_cut(sup_c)
    assert is_consistent_cut(inf_c)

    # Sec. 8 Figs. 15-16 message half-space exclusion: msg a (P2@2 -> P1@4)
    assert not satisfies_message_restriction((4, 1), src=1, send_t=2, dst=0, recv_t=4)
    assert satisfies_message_restriction((4, 2), src=1, send_t=2, dst=0, recv_t=4)

    # Sec. 10 Parker Version Vector conflict detection
    conflict, rec = reconcile_version_vectors((2, 1, 0), (1, 2, 0))
    assert conflict is True and rec is None
    conflict2, rec2 = reconcile_version_vectors((2, 1, 0), (2, 3, 0))
    assert conflict2 is False and rec2 == (2, 3, 0)


def test_mattern_non_fifo_white_red_snapshot_and_mod2_toggle() -> None:
    coord = MatternNonFifoSnapshotCoordinator(n_procs=3)
    p0 = MatternSnapshotProcess(0, 3)
    p1 = MatternSnapshotProcess(1, 3)
    p2 = MatternSnapshotProcess(2, 3)

    # P0 sends a WHITE message to P2 that will be delayed (non-FIFO in transit!)
    m_white = p0.send_basic("white_payload_in_flight")
    assert p0.deficiency_counter == 1

    # P0 initiates snapshot (turns RED, records deficiency=1)
    s0 = p0.initiate_snapshot({"x": 10}, active_post_color=coord.active_post_color)
    coord.record_snapshot(s0)

    # P0 sends a RED message to P1 and a RED control warning to P2 BEFORE m_white arrives
    m_red = p0.send_basic("red_post_snapshot_msg")
    s1, in_t1 = p1.receive_basic(*m_red, local_state={"y": 20}, active_post_color=coord.active_post_color)
    assert s1 is not None and in_t1 is None
    assert s1["deficiency"] == 0  # snapshot taken BEFORE decrementing for triggering RED msg
    coord.record_snapshot(s1)

    s2 = p2.receive_control_warning(MATTERN_RED, local_state={"z": 30}, active_post_color=coord.active_post_color)
    assert s2 is not None and s2["deficiency"] == 0
    coord.record_snapshot(s2)

    # Incomplete until the 1 WHITE in-transit message arrives at RED P2
    assert coord.expected_in_transit == 1
    assert not coord.is_complete()

    s2_dup, in_t2 = p2.receive_basic(*m_white, local_state={"z": 31}, active_post_color=coord.active_post_color)
    assert s2_dup is None and in_t2 == "white_payload_in_flight"
    coord.record_in_transit(in_t2)
    assert coord.is_complete()

    report1 = coord.finalize_and_advance_color()
    assert report1["post_color"] == "RED"
    assert report1["total_deficiency"] == 1
    assert report1["in_transit_messages"] == ["white_payload_in_flight"]
    assert report1["consistent_cut_valid"] is True
    assert len(report1["receipt_sha384"]) == 96
    # Modulo-2 zero-reinit flip for Run 2
    assert coord.active_post_color == MATTERN_WHITE


# ---------------------------------------------------------------------------
# 2. Neiger & Toueg Ch. 3.7 (pp. 227-242)
# ---------------------------------------------------------------------------

def test_neiger_toueg_fault_translation_rb_validate_and_clocks() -> None:
    peers = [0, 1, 2]
    # T_cg n > 2t check
    with pytest.raises(ValueError):
        check_cg_bound(2, 1)
    # Active round passes with 2/3 matching echoes (n - t = 2)
    halted, rcvd = t_cg_phase2_step(
        0, 3, 1, "vote_A",
        {0: {0: "vote_A", 1: "vote_B"}, 1: {0: "vote_A", 1: "vote_B"}},
        peers,
    )
    assert not halted and rcvd[1] == "vote_B" and rcvd[2] is M_BOT

    # Silent round (own_msg is M_BOT) still halts if < n-t echoes received (receive omission!)
    halted_silent, _ = t_cg_phase2_step(0, 3, 1, M_BOT, {0: {0: M_BOT}}, peers)
    assert halted_silent is True

    # 3-phase RB (n=4, t=1): equivocation filter + ECHO->RDY + amplification + accept
    with pytest.raises(ValueError):
        check_ga_bound(3, 1, phases=3)
    rb = ReliableBroadcastInstance(round_i=1, sender_p=0, n=4, t=1)
    assert rb.filter_phase_3i_minus_1(["m1", "m2"]) is None
    assert rb.filter_phase_3i_minus_1(["m1", "m1"]) == "m1"
    for q in (0, 1, 2):
        rb.record_echo(q, "m1")
    assert rb.phase_3i_rdy_to_send() == ["m1"]
    rb2 = ReliableBroadcastInstance(round_i=1, sender_p=0, n=4, t=1)
    rb2.record_rdy(0, "m1")
    rb2.record_rdy(1, "m1")  # n - 2t = 2 -> amplification triggers
    assert rb2.later_phase_rdy_to_send() == ["m1"]
    assert rb2.check_accepts() == []
    rb2.record_rdy(2, "m1")  # n - t = 3 -> accept triggers
    assert rb2.check_accepts() == ["m1"]

    # Cascading Validate (Fig. 4)
    mu_g = lambda r, q, s: f"msg_{r}_{q}_{s}"
    delta_g = lambda r, q, v: f"st_{r}_{q}_{len([x for x in v.values() if x is not M_BOT])}"
    accepted = [
        (1, 0, ("msg_1_0_init0", "init0")),
        (2, 1, ("msg_2_1_st_1_1_1", "st_1_1_1", {0: "msg_1_0_init0", 1: M_BOT})),
    ]
    valid_set = set()
    validate_vrb_round(2, [0, 1], accepted, valid_set, mu_g, delta_g)
    assert (1, 0, "msg_1_0_init0") in valid_set
    assert (2, 1, "msg_2_1_st_1_1_1") in valid_set

    # Non-skipping delayed-delivery clock S(A, L)
    clk = NonSkippingLogicalClock(clock=2)
    clk.buffer_incoming(2, "equal_ts_must_wait")
    clk.buffer_incoming(1, "older_ts_ready")
    assert clk.deliverable_messages() == [(1, "older_ts_ready")]
    clk.tick_action()  # clock=3
    assert clk.deliverable_messages() == [(2, "equal_ts_must_wait")]

    # Partially-synchronous Delta' = eps + (1 + rho)*Delta & exact (1+rho)^-1 drift
    assert math.isclose(effective_sync_delay(2.0, 0.1, 0.5), 2.7)
    assert discrete_sync_delay_bound(2.0, 0.1, 0.5) == 3
    assert check_clock_drift(1.0, 2.0, 1.0, 2.1, rho=0.1) is True
    assert check_logical_comm_delivery(10.0, 11.0, 2.0, 0.1, 0.5) is True
    assert check_logical_comm_delivery(10.0, 10.0, 2.0, 0.1, 0.5) is False


# ---------------------------------------------------------------------------
# 3. Jouvelot & Gifford FX-87 / FX-88 Ch. 4.2 (pp. 257-267)
# ---------------------------------------------------------------------------

def test_fx88_type_effect_masking_channels_and_cobegin() -> None:
    r_imm = FXRegion.immutable()
    with pytest.raises(EffectTypeError):
        AtomicEffect("write", r_imm)

    # read/alloc on @= discard to pure
    assert maxeff([AtomicEffect("read", r_imm), AtomicEffect("alloc", r_imm)]) == frozenset()

    r_a = FXRegion.abstract("r_a")
    r_b = FXRegion.abstract("r_b")
    assert not regions_alias(r_a, r_b)
    r_ab = FXRegion.runion(r_a, r_b)
    assert regions_alias(r_a, r_ab)

    # Order-sensitive (in r) channel conflict under implicit mode, but cobegin allows shared channels
    r_ch = FXRegion.concrete("@sort_chan")
    e_in1 = [AtomicEffect("in", r_ch)]
    e_in2 = [AtomicEffect("in", r_ch)]
    e_out = [AtomicEffect("out", r_ch)]
    assert effects_interfere(e_in1, e_in2, mode="implicit") is True
    assert effects_interfere(e_in1, e_out, mode="cobegin") is False

    # cobegin forbids shared-region write
    r_shared = FXRegion.concrete("@heap")
    assert effects_interfere(
        [AtomicEffect("write", r_shared)], [AtomicEffect("read", r_shared)], mode="cobegin"
    ) is True

    # Effect Masking hides local scratch writes/allocs/channels -> pure externally
    r_local = FXRegion.concrete("@local_buf")
    raw = [
        AtomicEffect("alloc", r_local),
        AtomicEffect("write", r_local),
        AtomicEffect("in", r_local),
        AtomicEffect("out", r_local),
    ]
    masked = mask_effects(raw, return_type_regions=[r_imm], free_var_regions=[r_a])
    assert masked == frozenset()
    opts = check_fx_optimizations(masked, masked_alloc_regions=[r_local])
    assert opts["is_pure"] and opts["memoize_safe"] and opts["vector_op_safe"]
    assert opts["stack_alloc_regions"] == ["@local_buf"]

    # Pure bijective vector permutation
    perm = make_permutation(0, 3, lambda i: (i + 1) % 4)
    assert permute_vector(["a", "b", "c", "d"], perm) == ["b", "c", "d", "a"]
    with pytest.raises(ValueError):
        make_permutation(0, 3, lambda i: 0)


# ---------------------------------------------------------------------------
# 4. Delosme Ch. 1.6 + Philippe & Saad Ch. 1.4
# ---------------------------------------------------------------------------

def test_delosme_bareiss_fig2_and_philippe_saad_jad_vmsec() -> None:
    # Delosme Fig. 2 (p. 71, 74-75): exact golden vector [12, 8, 9, 0]
    inf = math.inf
    A = [
        [inf, inf, 3.0, inf],
        [1.0, inf, inf, 8.0],
        [3.0, 1.0, inf, inf],
        [inf, 2.0, 7.0, inf],
    ]
    B = [[inf], [inf], [inf], [0.0]]
    sol = delosme_bareiss_solve(ShortestPathAlgebra(), A, B)
    assert [row[0] for row in sol] == [12.0, 8.0, 9.0, 0.0]

    sched = verify_delosme_schedule()
    assert sched["valid"] is True
    assert sched["latency_coeff_n"] == 2
    assert sched["compression_factor"] == 4

    # Philippe & Saad JAD SpMV + Lanczos + VMSEC divided-Sturm eigensolver
    sym_mat = [
        [4.0, 1.0, 0.0, 0.0],
        [1.0, 3.0, 1.0, 0.0],
        [0.0, 1.0, 2.0, 1.0],
        [0.0, 0.0, 1.0, 1.0],
    ]
    jad = jad_compress(sym_mat)
    x_vec = [1.0, -2.0, 3.0, -1.0]
    dense_y = [sum(row[j] * x_vec[j] for j in range(4)) for row in sym_mat]
    jad_y = jad_spmv(jad, x_vec)
    assert all(math.isclose(a, b, rel_tol=1e-12) for a, b in zip(dense_y, jad_y))

    # Tridiagonal matrix eigenvalues directly via VMSEC & via Lanczos+VMSEC
    alphas_direct = [4.0, 3.0, 2.0, 1.0]
    betas_direct = [1.0, 1.0, 1.0]
    eigs_direct = vmsec_multisection_eigenvalues(alphas_direct, betas_direct, tol=1e-10)
    assert math.isclose(sum(eigs_direct), 10.0, abs_tol=1e-7)  # trace == 4+3+2+1 = 10

    alphas_l, betas_l = lanczos_tridiagonalize(lambda v: jad_spmv(jad, v), 4, 4, v0=[1.0, 0.0, 0.0, 0.0])
    eigs_lanczos = vmsec_multisection_eigenvalues(alphas_l, betas_l, tol=1e-9)
    for e1, e2 in zip(eigs_direct, eigs_lanczos):
        assert math.isclose(e1, e2, abs_tol=1e-6)


# ---------------------------------------------------------------------------
# 5. Chretienne Ch. 2.6 + Tel Ch. 3.2 + Bermond-Konig Ch. 3.3 + Akl-Dehne Ch. 2.2
# ---------------------------------------------------------------------------

def test_chretienne_schedulers_exact_book_benchmarks() -> None:
    # Fig. 2-4 (p. 168): Colin duplication exact makespan=21, 5 procs (fixes caption erratum 20/4)
    topo = [1, 2, 3, 4, 5, 6, 7, 8, 9]
    preds = {1: [], 2: [], 3: [], 4: [1], 5: [1, 2, 3], 6: [3], 7: [4, 5], 8: [5, 6], 9: [7, 8]}
    p_dur = {1: 7, 2: 4, 3: 5, 4: 5, 5: 7, 6: 6, 7: 4, 8: 2, 9: 1}
    nu = {
        (1, 4): 2, (1, 5): 2, (2, 5): 2, (3, 5): 3, (3, 6): 2,
        (4, 7): 3, (5, 7): 5, (5, 8): 4, (6, 8): 6, (7, 9): 1, (8, 9): 2,
    }
    res_colin = colin_duplication_schedule(topo, preds, p_dur, nu)
    assert res_colin["makespan"] == 21.0
    assert res_colin["processors_used"] == 5
    assert res_colin["start_times"][9] == 20.0

    # Fig. 5-6 (p. 169): Chretienne in-tree exact makespan=14, 6 procs
    in_preds = {
        1: [9, 3, 5], 9: [4, 7], 3: [8], 8: [11, 2], 5: [10, 6],
        4: [], 7: [], 11: [], 2: [], 10: [], 6: [],
    }
    in_p = {1: 3, 2: 3, 3: 4, 4: 3, 5: 4, 6: 4, 7: 2, 8: 3, 9: 4, 10: 4, 11: 4}
    in_nu = {
        (4, 9): 1, (7, 9): 1, (11, 8): 1, (2, 8): 1, (8, 3): 1,
        (10, 5): 1, (6, 5): 1, (9, 1): 2, (3, 1): 2, (5, 1): 1,
    }
    res_tree = chretienne_intree_schedule(1, in_preds, in_p, in_nu)
    assert res_tree["makespan"] == 14.0
    assert res_tree["processors_used"] == 6

    # Fig. 14-15 (pp. 174-175): FORK exact M*=6, local set K=[2, 3, 4] (1-indexed tasks 3,4,5)
    m_star, local_k = solve_fork_optimal(
        1, [3, 2, 2, 2, 1, 2, 2, 4], [2, 1, 4, 5, 6, 2, 3, 1]
    )
    assert m_star == 6.0
    assert local_k == [2, 3, 4]

    # TWO PATHS EXTENDED FORK (p. 176): zero-delay splits cleanly to p0 + max(A, B)
    m_two, kind, cut_idx = solve_two_paths_extended_fork(1, [4, 4], [0, 0], [3, 5], [0, 0])
    assert m_two == 9.0 and kind in ("A", "B") and cut_idx == 0


def test_tel_bermond_konig_and_akl_dehne() -> None:
    # Tel Total execution check on 2-node ring token
    evs = [
        TelEvent(1, "p0", "send", 0, msg_id=10),
        TelEvent(2, "p1", "recv", 0, msg_id=10),
        TelEvent(3, "p1", "send", 1, msg_id=11),
        TelEvent(4, "p0", "recv", 1, msg_id=11),
        TelEvent(5, "p0", "decide", 2),
    ]
    assert is_total_execution({"p0", "p1"}, evs) is True

    # Tel Algorithm E GOSSIP on directed 3-cycle within <= 2NE = 18 messages
    nodes = {
        i: TelGossipNode(i, frozenset({(i - 1) % 3}), frozenset({(i + 1) % 3}))
        for i in range(3)
    }
    sent_count = 0
    while not all(n.decided for n in nodes.values()):
        progressed = False
        for i, node in nodes.items():
            for q, ho_s, ok_s in node.enabled_sends():
                node.mark_sent(q, ho_s, ok_s)
                nodes[q].on_receive(i, set(ho_s), set(ok_s))
                sent_count += 1
                progressed = True
            node.step_internal()
        assert progressed and sent_count <= 2 * 3 * 3
    assert all(n.decided for n in nodes.values())

    # Tel Mutex strict '<' deferral + Resynch recovery priority
    m0 = TelTotalMutexNode(pid=0)
    tag0 = m0.request_cs()  # (1, 0)
    assert not m0.should_defer(tag0)
    assert m0.should_defer((1, 1))
    assert m0.on_decide(tag0) is True
    rec_tag = m0.on_resynch_normal()
    assert rec_tag == (1, 0)  # interrupted CS holder recovers with priority seq=1

    # Bermond-Konig de Bruijn B(2, 3) (A^3=J) & Kautz K(2, 2) (A^2+A=J) sum
    db = generalized_de_bruijn(2, 8)
    vals_db = {i: float(i + 1) for i in range(8)}
    res_db = polynomial_matrix_sum(db, vals_db, {3: 1.0})
    assert all(math.isclose(v, 36.0) for v in res_db.values())

    kz = generalized_kautz(2, 6)  # d=2, D=2 -> n = 2^2 + 2^1 = 6
    vals_kz = {i: float(i + 1) for i in range(6)}
    res_kz = polynomial_matrix_sum(kz, vals_kz, {1: 1.0, 2: 1.0})
    assert all(math.isclose(v, 21.0) for v in res_kz.values())

    # 3D hypercube lexicographic orientation has D* == 1
    q3_edges = [(u, u ^ (1 << b)) for u in range(8) for b in range(3) if u < (u ^ (1 << b))]
    out_a, in_a = orient_largest_to_smallest(q3_edges)
    d_star = max(max(min_orientation_reversals(out_a, in_a, u).values()) for u in range(8))
    assert d_star == 1

    # Akl-Dehne M/D/1 Table 1 exact values (fixing p. 135 print errata at L=7, 9)
    assert math.isclose(md1_rho_for_max_queue(1), 0.5857864, abs_tol=1e-5)
    assert math.isclose(md1_rho_for_max_queue(7), 0.9289322, abs_tol=1e-5)
    assert math.isclose(md1_rho_for_max_queue(9), 0.9446154, abs_tol=1e-5)
    assert math.isclose(md1_expected_queue_length(md1_rho_for_max_queue(5)), 5.0, abs_tol=1e-9)
    assert is_admissible_coarse_search(n=512 * 24, N=512, T=0.01, xi=1.0, L=5.0) is True
    assert is_admissible_coarse_search(n=512 * 25, N=512, T=0.01, xi=1.0, L=5.0) is False


# ---------------------------------------------------------------------------
# 6. Irigoin-Triolet + Feautrier + Eisenbeis-Jalby + Pazat
# ---------------------------------------------------------------------------

def test_polyhedral_feautrier_eisenbeis_and_pazat() -> None:
    # Irigoin & Triolet Program 2 (p. 305-306): D = {(1, 0), (1, 1)}
    gs_prog2 = GeneratingSystem(vertices=((1, 0), (1, 1)))
    ok_poly, tag = check_linear_schedule_polyhedral(gs_prog2, (2, -1))
    assert ok_poly is True and tag == "CASE1_EQ6"
    assert check_ddv_linear_schedule(("<", "<"), (2, -1)) is False  # DDV falsely rejects!

    # Supernode partitioning Theorem 3: h1=(1,0), h2=(1,-1) valid full-rank tiling
    gs_cone2 = GeneratingSystem(rays=((1, 0), (1, 1)))
    tile = check_supernode_partitioning(gs_cone2, ((1, 0), (1, -1)))
    assert tile["valid_supernode_tiling"] is True and tile["rank"] == 2

    # Feautrier loop interchange, Quast lexmax, C remainder, PIP Gomory cut
    assert check_adjacent_loop_interchange([((0, 2), (1, 1))], level_0based=0) is False
    assert check_adjacent_loop_interchange([((0, 1), (1, 2))], level_0based=0) is True
    assert c_remainder(-7, 3) == -1
    q_merged = quast_lexmax(
        QuastCond("p >= 0", QuastLeaf("S1", (1, 0)), QuastEmpty()),
        QuastLeaf("S2", (2, 0)),
    )
    assert q_merged == QuastLeaf("S2", (2, 0))  # sibling collapse if(p>=0) S2 else S2 => S2

    cut = pip_gomory_cut_step(s_row_num=[5, 3], t_row_num=[-1, 4], D=3)
    assert cut["already_integral"] is False
    assert cut["s_cut_num"] == [2, 0]
    assert cut["r_z_coeffs"] == [1, 2]  # (-(-1))%3=1, (-4)%3=2

    # Eisenbeis & Jalby Sec. 6.2 8-node recurrence (pp. 338-339)
    nodes8 = ["A", "B", "C", "D", "E", "F", "G", "H"]
    edges8 = [
        BivaluatedEdge("A", "B", 1, 0), BivaluatedEdge("C", "B", 1, 0),
        BivaluatedEdge("B", "D", 1, 0), BivaluatedEdge("D", "E", 1, 1),
        BivaluatedEdge("E", "F", 1, 0), BivaluatedEdge("G", "F", 1, 0),
        BivaluatedEdge("F", "H", 1, 0), BivaluatedEdge("H", "C", 1, 2),
    ]
    l0 = max_cycle_cost_ratio(nodes8, edges8)
    assert l0 == Fraction(2, 1)
    _, extra_pairs = build_L_constrained_graph(nodes8, edges8, L=Fraction(2))
    # Verify errata fix: (E, D) and (G, D) have path cost 5/2 > 2 and MUST appear!
    assert ("E", "D") in extra_pairs
    assert ("G", "D") in extra_pairs
    omega = solve_cyclic_schedule_problem1(nodes8, edges8, L=2)
    for e in edges8:
        assert omega[e.src] + e.v <= omega[e.dst] + e.h * 2

    # Lemma 4.2 unrolling L_0 = 2/3 by k = 3 eliminates integer ceiling loss (L_0(G^3) == 2)
    nodes2 = ["S1", "S2"]
    edges2 = [BivaluatedEdge("S1", "S2", 1, 2), BivaluatedEdge("S2", "S1", 1, 1)]
    l0_2 = max_cycle_cost_ratio(nodes2, edges2)
    assert l0_2 == Fraction(2, 3)
    u_nodes, u_edges = unroll_bivaluated_graph(nodes2, edges2, k=l0_2.denominator)
    assert max_cycle_cost_ratio(u_nodes, u_edges) == Fraction(2, 1)
    # Non-constant distance G' self-loop preservation preserves L_0(G'^k) = k * L_0
    u_nodes_nc, u_edges_nc = unroll_bivaluated_graph(nodes2, edges2, k=3, non_constant_distances=True)
    assert max_cycle_cost_ratio(u_nodes_nc, u_edges_nc) == Fraction(2, 1)

    # Pazat Friendly-Greedy exact direct embedding on 4-cycle
    C4 = [[0, 1, 0, 1], [1, 0, 1, 0], [0, 1, 0, 1], [1, 0, 1, 0]]
    D4 = [[0, 1, 2, 1], [1, 0, 1, 2], [2, 1, 0, 1], [1, 2, 1, 0]]
    fg = friendly_greedy_assign(C4, D4, seed_proc=0, seed_node=0, tie_mode="min")
    assert fg["optimal_direct_embedding"] is True
    assert fg["direct_link_efficiency"] == 1.0


# ---------------------------------------------------------------------------
# 7. Live Wiring Into Zoe Inverse Spine, Fuzzy-Trace, & ABL∀TION CFG Bridge
# ---------------------------------------------------------------------------

def test_live_wiring_fuzzy_trace_spine_and_cfg_bridge() -> None:
    assert MatternVectorClock.happens_before_o1((1, 0, 0), 0, (1, 1, 0)) is True
    assert MatternVectorClock.global_time_sup(((1, 0, 0), (1, 2, 0), (0, 1, 3))) == (1, 2, 3)

    audit = evaluate_cosnard_distributed_audit(cut_vectors=((1, 0, 0), (1, 1, 0), (1, 1, 1)))
    assert audit["contract"] == CONTRACT_COSNARD_V1
    assert audit["mattern_ch3_6"]["consistent_cut_valid"] is True
    assert audit["neiger_toueg_ch3_7"]["t_cg_quorum_met"] is True
    assert audit["fx88_ch4_2"]["cobegin_parallel_drawers_safe"] is True
    assert audit["fx88_ch4_2"]["belief_state_unmutated_by_observation"] is True
    assert audit["constitutional"]["advisory_only"] is True
    assert audit["constitutional"]["clinical_action_authorized"] is False

    tau_prof = compute_adaptive_tau_star("Verify causal cut and FX masking.", top_probs=[0.95, 0.03, 0.02])
    cite_aud = audit_counterfactual_citations_eq16(
        prompt="Verify causal cut.", reply="The cut is consistent.", sources=[]
    )
    drawer = build_parallel_gist_verbatim_drawer(
        prompt="Verify causal cut.",
        reply="The cut is consistent.",
        tau_profile=tau_prof,
        citation_audit=cite_aud,
        top_probs=[0.95, 0.03, 0.02],
    )
    cos = drawer["verbatim_drawer"]["inverse_spine_v1"]["cosnard_dist_v1"]
    assert cos["contract"] == CONTRACT_COSNARD_V1
    assert cos["mattern_ch3_6"]["consistent_cut_valid"] is True
    assert cos["fx88_ch4_2"]["cobegin_parallel_drawers_safe"] is True

    cfg_info = analyze_cfg_cosnard_v1(
        ["b0", "b1", "b2", "b3"],
        [("b0", "b1"), ("b1", "b2"), ("b2", "b1"), ("b2", "b3")],
        entry="b0",
        exit_node="b3",
    )
    assert cfg_info["available"] is True
    assert cfg_info["entry_to_exit_shortest_hops"] == 3
    assert cfg_info["eisenbeis_jalby_L0"] == "2"
    assert cfg_info["optimal_unroll_k"] == 1
