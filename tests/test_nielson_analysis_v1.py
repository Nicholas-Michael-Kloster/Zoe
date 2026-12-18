"""Comprehensive unit & erratum-regression suite for Book #6:
Flemming Nielson, Hanne Riis Nielson & Chris Hankin (1999),
"Principles of Program Analysis" (Ch. 1-6 + Appendices A, B, C).

Tests every canonical worked example, theorem, and audited textbook erratum fix.
Zero cloud tokens, zero U+2014 em dashes.
"""
from __future__ import annotations

import pytest

from desktop.zoe_nielson_analysis_v1 import (
    CONTRACT,
    CP_BOT,
    CP_TOP,
    NEG_INF,
    POS_INF,
    Behaviour,
    FunApp,
    FunBinOp,
    FunConst,
    FunFn,
    FunIf,
    FunLet,
    FunRec,
    FunVar,
    Interval,
    SIPValue,
    ShapeGraph,
    TArrow,
    TBase,
    TVar,
    TypeInferenceError,
    UnitQuantity,
    WhileBlock,
    WorklistConstraint,
    alpha_rename_fun,
    analyze_cfg_nielson_v1,
    analyze_constant_propagation_mfp_vs_mop,
    analyze_exception_handle,
    analyze_strongly_live_variables,
    check_cfg_reducibility_and_loop_connectedness,
    check_polymorphic_channel_generalization,
    compute_dfsf_and_rpostorder,
    compute_dominators_gfp,
    compute_ex439_sign_range_reduced_partition,
    compute_srpostorder,
    evaluate_dual_galois_safety_guard,
    evaluate_nielson_program_analysis_audit,
    induced_narrowing_repaired,
    infer_w_cfa,
    interval_narrow_n,
    interval_narrow_standard,
    interval_widen_k,
    observe_region_effects,
    solve_0cfa_cubic_worklist,
    solve_0cfa_with_signs,
    solve_cpa_m_ary_call,
    solve_fixpoint_widen_narrow,
    solve_interprocedural_call_strings,
    solve_uniform_kcfa,
    solve_worklist_ch6,
    tarjan_scc_condensation,
    truncate_contour,
    unify_cfa,
    verify_0cfa_acceptability,
    verify_complete_multiplicativity_finite,
    verify_eq15_dual_trace_galois,
    verify_galois_connection_finite,
    verify_tarski_certificate,
    verify_zoe_kernel_causal_behaviour,
)


# ---------------------------------------------------------------------------
# PART I: Chapter 6 Algorithms & Appendices A, B, C
# ---------------------------------------------------------------------------


def test_app_c_dfsf_rpostorder_reducibility_and_fig_c3_irreducible() -> None:
    # Structured Ex. 6.1 WHILE CFG -> reducible, d(G) = 1
    nodes = ["1", "2", "3", "4", "5", "6"]
    edges = [
        ("1", "2"), ("2", "3"), ("3", "2"), ("2", "6"),
        ("1", "4"), ("4", "5"), ("5", "4"), ("4", "6"),
    ]
    res = check_cfg_reducibility_and_loop_connectedness(nodes, edges, ["1"])
    assert res["reducible"] is True
    assert res["lemma_c9_rpostorder_verified"] is True
    assert res["loop_connectedness_d"] == 1
    assert res["kam_ullman_rr_max_while_passes"] == 3
    assert set(tuple(e) for e in res["dfst_back_edges"]) == {("3", "2"), ("5", "4")}

    # Canonical minimal irreducible graph Fig. C.3 (p. 423): A_db = empty, A_back != empty
    irr_nodes = ["r", "n1", "n2"]
    irr_edges = [("r", "n1"), ("r", "n2"), ("n1", "n2"), ("n2", "n1")]
    irr = check_cfg_reducibility_and_loop_connectedness(irr_nodes, irr_edges, ["r"])
    assert irr["reducible"] is False
    assert irr["dominator_back_edges"] == []
    assert len(irr["dfst_back_edges"]) == 1
    assert len(irr["irreducible_witness_edges"]) == 1

    # p. 419 erratum regression: duplicate/visited handles & unreachable nodes
    dfsf = compute_dfsf_and_rpostorder(["r", "a", "dead"], [("r", "a")], ["r", "r", "a"])
    assert dfsf.reachable == ("r", "a")
    assert dfsf.unreachable == ("dead",)
    assert dfsf.rpostorder == {"r": 1, "a": 2}


def test_ch6_ex61_worklist_strategies_exact_parity_and_scc_speedup() -> None:
    # Ex. 6.1 (pp. 363-382) 6-variable Reaching Definitions system
    X_q = frozenset({("x", "?")})
    X_3 = frozenset({("x", "3")})
    X_5 = frozenset({("x", "5")})
    X_kill = frozenset({("x", "3"), ("x", "5"), ("x", "6"), ("x", "?")})

    cs = [
        WorklistConstraint("x1", "x1", (), lambda a: X_q),
        WorklistConstraint("x2", "x2", ("x1", "x3"), lambda a: a["x1"] | (a["x3"] - X_kill) | X_3),
        WorklistConstraint("x3", "x3", ("x2",), lambda a: a["x2"]),
        WorklistConstraint("x4", "x4", ("x1", "x5"), lambda a: a["x1"] | (a["x5"] - X_kill) | X_5),
        WorklistConstraint("x5", "x5", ("x4",), lambda a: a["x4"]),
        WorklistConstraint("x6", "x6", ("x2", "x4"), lambda a: a["x2"] | a["x4"]),
    ]
    expected = {
        "x1": X_q,
        "x2": X_q | X_3,
        "x3": X_q | X_3,
        "x4": X_q | X_5,
        "x5": X_q | X_5,
        "x6": X_q | X_3 | X_5,
    }
    lifo_naive = solve_worklist_ch6(cs, bottom=frozenset(), leq=lambda a, b: a <= b, join=lambda a, b: a | b, strategy="lifo", handles=["x1"], dedup=False)
    rpo = solve_worklist_ch6(cs, bottom=frozenset(), leq=lambda a, b: a <= b, join=lambda a, b: a | b, strategy="rpostorder", handles=["x1"])
    rr = solve_worklist_ch6(cs, bottom=frozenset(), leq=lambda a, b: a <= b, join=lambda a, b: a | b, strategy="round_robin", handles=["x1"])
    scc = solve_worklist_ch6(cs, bottom=frozenset(), leq=lambda a, b: a <= b, join=lambda a, b: a | b, strategy="scc_3queue", handles=["x1"])

    for sol in (lifo_naive, rpo, rr, scc):
        assert sol.analysis == expected
    # Textbook Fig. 6.1 (14) > Fig. 6.3 (11) >= Fig. 6.6 / 3-queue SCC (<= 10)
    assert lifo_naive.iterations > rpo.iterations
    assert scc.iterations <= rpo.iterations
    # Lemma 6.12: d=1 => <= d+3 = 4 total iterations (Fig. 6.4 hits 3)
    assert rr.passes <= 4


def test_app_a_lemma_a4_and_tarski_certificate() -> None:
    # Ex. 4.25 broken gamma_IS caught by Lemma A.4 incomparable-pair meet check
    all_signs = [
        frozenset(),
        frozenset({"-"}),
        frozenset({"0"}),
        frozenset({"+"}),
        frozenset({"-", "0"}),
        frozenset({"0", "+"}),
        frozenset({"-", "+"}),
        frozenset({"-", "0", "+"}),
    ]

    def gamma_is(s: frozenset[str]) -> Interval:
        if not s:
            return Interval.bot()
        if s == frozenset({"-"}):
            return Interval(NEG_INF, -1)
        if s == frozenset({"0"}):
            return Interval(0, 0)
        if s == frozenset({"+"}):
            return Interval(1, POS_INF)
        if s == frozenset({"-", "0"}):
            return Interval(NEG_INF, 0)
        if s == frozenset({"0", "+"}):
            return Interval(0, POS_INF)
        return Interval.top()

    chk = verify_complete_multiplicativity_finite(
        all_signs,
        top_m=frozenset({"-", "0", "+"}),
        top_l=Interval.top(),
        leq_m=lambda a, b: a <= b,
        meet_m=lambda a, b: a & b,
        leq_l=lambda a, b: a.leq(b),
        meet_l=lambda a, b: a.meet(b),
        gamma=gamma_is,
    )
    assert chk["monotone"] is True
    assert chk["preserves_top"] is True
    assert chk["incomparable_meets_ok"] is False
    assert chk["completely_multiplicative"] is False

    # Prop. A.10 Tarski O(1) Red(f)/Ext(f) check
    f_loop = lambda iv: Interval.const(0).join(iv.add(Interval.const(1)).meet(Interval(NEG_INF, 10)))
    assert verify_tarski_certificate(f_loop, Interval(0, POS_INF), leq=lambda a, b: a.leq(b))["in_red_upper_bound_of_lfp"] is True
    assert verify_tarski_certificate(f_loop, Interval(0, 10), leq=lambda a, b: a.leq(b))["is_exact_fixpoint"] is True


# ---------------------------------------------------------------------------
# PART II: Chapter 2 Data Flow, Interprocedural & Shape Analysis
# ---------------------------------------------------------------------------


def test_ch2_strongly_live_faint_variables_ex24() -> None:
    # Ex. 2.4 (p. 133): [x:=1]^1; [x:=x-1]^2; [x:=2]^3 -> x faint at exits 1, 2, 3
    blocks = [
        WhileBlock(1, "assign", var="x", expr_const=1),
        WhileBlock(2, "assign", var="x", expr_vars=frozenset({"x"})),
        WhileBlock(3, "assign", var="x", expr_const=2),
    ]
    entry, exit_m = analyze_strongly_live_variables(blocks, [(1, 2), (2, 3)], [3])
    assert exit_m[1] == frozenset()
    assert exit_m[2] == frozenset()
    assert entry[2] == frozenset()  # Faint self-assignment does NOT make x live!


def test_ch2_constant_propagation_mfp_vs_mop_ex210() -> None:
    # Ex. 2.10 (p. 135): (if []^1 then [x:=-1]^2;[y:=1]^3 else [x:=1]^4;[y:=-1]^5); [z:=x*y]^6
    blocks = [
        WhileBlock(1, "cond"),
        WhileBlock(2, "assign", var="x", expr_const=-1),
        WhileBlock(3, "assign", var="y", expr_const=1),
        WhileBlock(4, "assign", var="x", expr_const=1),
        WhileBlock(5, "assign", var="y", expr_const=-1),
        WhileBlock(6, "assign", var="z", expr_op=("*", "x", "y")),
    ]
    flow = [(1, 2), (2, 3), (3, 6), (1, 4), (4, 5), (5, 6)]
    res = analyze_constant_propagation_mfp_vs_mop(blocks, flow, 1, ["x", "y", "z"])
    assert res["kam_ullman_mfp_geq_mop"] is True
    assert res["mop_exit"][6]["z"] == -1
    assert res["mfp_exit"][6]["z"] == CP_TOP
    assert 6 in res["non_distributive_gap_labels"]


def test_ch2_interprocedural_call_strings_valid_paths() -> None:
    # Two calls to identity procedure (entry=10, exit=11): call1 (1->10, 11->2) vs call2 (3->10, 11->4)
    intra = [(10, 11)]
    inter = [(1, 10, 11, 2), (3, 10, 11, 4)]

    def tf(lbl: int, facts: frozenset[str]) -> frozenset[str]:
        if lbl == 1:
            return frozenset({"from_call1"})
        if lbl == 3:
            return frozenset({"from_call2"})
        return facts

    # Seed both call sites from an entry dispatcher 0
    res_k1 = solve_interprocedural_call_strings(
        [(0, 1), (0, 3)] + intra,
        inter,
        entry_label=0,
        k_bound=1,
        initial_fact=frozenset(),
        transfer_node=tf,
    )
    # Under k=1 call strings, return at 2 gets ONLY from_call1 (no cross-contamination from call2!)
    assert res_k1[2][()] == frozenset({"from_call1"})
    assert res_k1[4][()] == frozenset({"from_call2"})


def test_ch2_shape_graph_invariants_unsharing_and_materialization() -> None:
    g0 = ShapeGraph(frozenset(), frozenset(), frozenset())
    g1 = g0.transfer_malloc("x")
    assert g1.check_invariants()["compatible"] is True
    g2 = g1.transfer_assign_var("y", "x")
    assert g2.check_invariants()["compatible"] is True
    assert ("x", frozenset({"x", "y"})) in g2.S
    assert ("y", frozenset({"x", "y"})) in g2.S

    # p. 124 missing-edge guard on kill_{x.next}: must be exact no-op
    assert g2.kill_selector("x", "next") == g2

    # Omitted Inv. 2 converse violation caught: H references n_{z} without (z, n_{z}) in S
    bad = ShapeGraph(
        frozenset({("x", frozenset({"x"}))}),
        frozenset({(frozenset({"x"}), "next", frozenset({"z"}))}),
        frozenset(),
    )
    bad_chk = bad.check_invariants()
    assert bad_chk["inv2_converse_fixed"] is False
    assert bad_chk["compatible"] is False

    # Materialization from summary node n_empty on [y := x.next]
    g_sum = ShapeGraph(
        frozenset({("x", frozenset({"x"}))}),
        frozenset({
            (frozenset({"x"}), "next", frozenset()),
            (frozenset(), "next", frozenset()),
        }),
        frozenset(),
    )
    assert g_sum.check_invariants()["compatible"] is True
    mats = g_sum.transfer_assign_field_read("y", "x", "next")
    assert len(mats) == 1
    assert ("y", frozenset({"y"})) in mats[0].S
    assert (frozenset({"x"}), "next", frozenset({"y"})) in mats[0].H
    assert mats[0].check_invariants()["compatible"] is True


# ---------------------------------------------------------------------------
# PART III: Chapter 3 Control Flow Analysis (0-CFA, k-CFA, CPA)
# ---------------------------------------------------------------------------


def test_ch3_0cfa_coinductive_loop_and_omega_prop316() -> None:
    # Ex. 3.1 / 3.20 / 3.23: ((fn x => x^1)^2 (fn y => y^3)^4)^5
    fx = FunFn("x", FunVar("x", 1), 2, "X")
    fy = FunFn("y", FunVar("y", 3), 4, "Y")
    e1 = FunApp(fx, fy, 5)
    sol1 = solve_0cfa_cubic_worklist(e1)
    assert sol1["coinductive_verified"] is True
    assert sol1["cache"][5] == frozenset({fy})
    assert sol1["cache"][3] == frozenset()
    assert sol1["env"]["x"] == frozenset({fy})
    assert sol1["env"]["y"] == frozenset()

    # Ex. 3.2 / 3.6 / 3.17: loop = let g = (fun f x => (f^1 (fn y => y^2)^3)^4)^5 in (g^6 (fn z => z^7)^8)^9
    id_y = FunFn("y", FunVar("y", 2), 3, "Y")
    id_z = FunFn("z", FunVar("z", 7), 8, "Z")
    rec_f = FunRec("f", "x", FunApp(FunVar("f", 1), id_y, 4), 5, "F")
    loop = FunLet("g", rec_f, FunApp(FunVar("g", 6), id_z, 9), 10)
    sol_lp = solve_0cfa_cubic_worklist(loop)
    assert sol_lp["cache"][10] == frozenset()
    assert sol_lp["env"]["x"] == frozenset({id_y, id_z})
    assert verify_0cfa_acceptability(loop, sol_lp["cache"], sol_lp["env"], coinductive=True) is True
    # Prop. 3.16: inductive lfp(Q) rejects cyclic self-application Omega / loop!
    assert verify_0cfa_acceptability(loop, sol_lp["cache"], sol_lp["env"], coinductive=False) is False

    # Standing assumption f != x enforced in FunRec
    with pytest.raises(ValueError):
        FunRec("f", "f", FunVar("f", 1), 2)


def test_ch3_coupled_vs_staged_signs_ex327_ex331() -> None:
    # Ex. 3.27 / 3.30 / 3.31 (pp. 181-187): coupled prunes dead else branch (z, label 6, label 7)
    f_y = FunFn("y", FunVar("y", 4), 5, "Y")
    f_z = FunFn("z", FunConst(25, 6), 7, "Z")
    f_x = FunFn(
        "x",
        FunIf(FunBinOp(">", FunVar("x", 1), FunConst(0, 2), 3), f_y, f_z, 8),
        9,
        "F",
    )
    prog = FunLet(
        "f",
        f_x,
        FunApp(FunApp(FunVar("f", 10), FunConst(3, 11), 12), FunConst(0, 13), 14),
        15,
    )
    coupled = solve_0cfa_with_signs(prog, coupled=True)
    staged = solve_0cfa_with_signs(prog, coupled=False)

    assert coupled["dcache"][15] == frozenset({"0"})
    assert coupled["cache"][12] == frozenset({f_y})
    assert coupled["dcache"][6] == frozenset()  # dead else pruned!
    # Staged loses precision: merges f_z and yields {0, +} at label 15
    assert staged["cache"][12] == frozenset({f_y, f_z})
    assert staged["dcache"][15] == frozenset({"0", "+"})


def test_ch3_uniform_1cfa_ex334_stutter_and_cpa_p195_fix() -> None:
    # Ex. 3.32 vs Ex. 3.34: let f = (fn x => x^1)^2 in ((f^3 f^4)^5 (fn y => y^6)^7)^8)^9
    id_x = FunFn("x", FunVar("x", 1), 2, "X")
    id_y = FunFn("y", FunVar("y", 6), 7, "Y")
    e_id = FunLet("f", id_x, FunApp(FunApp(FunVar("f", 3), FunVar("f", 4), 5), id_y, 8), 9)

    cfa0 = solve_0cfa_cubic_worklist(e_id)
    assert cfa0["cache"][9] == frozenset({id_x, id_y})  # 0-CFA conflates id_x and id_y

    cfa1 = solve_uniform_kcfa(e_id, k=1)
    assert {cl for cl, _ in cfa1["cache"][(9, ())]} == {id_y}  # 1-CFA exact!
    assert {cl for cl, _ in cfa1["cache"][(1, (5,))]} == {id_x}
    assert {cl for cl, _ in cfa1["cache"][(1, (8,))]} == {id_y}

    # Ex. 3.15 stutter-compressed k-CFA: trace [1,2,2,1,1] -> std 2-CFA=(1,1), stutter=(2,1)
    d_std: tuple[int, ...] = ()
    d_stut: tuple[int, ...] = ()
    for call_l in (1, 2, 2, 1, 1):
        d_std = truncate_contour(d_std, call_l, 2, stutter_compress=False)
        d_stut = truncate_contour(d_stut, call_l, 2, stutter_compress=True)
    assert d_std == (1, 1)
    assert d_stut == (2, 1)

    # Ch. 3.6.2 CPA with p. 195 rho(x_i, delta_b) fix + empty-factor strictness + megamorphic cap
    cpa = solve_cpa_m_ary_call(
        ["x1", "x2"],
        [["t1", "t2"], ["t3"]],
        lambda env: {env["x1"]},
    )
    assert len(cpa["templates"]) == 2
    assert cpa["env_per_template"][("x1", ("t1", "t3"))] == frozenset({"t1"})
    assert cpa["env_per_template"][("x1", ("t2", "t3"))] == frozenset({"t2"})
    assert cpa["result_values"] == frozenset({"t1", "t2"})

    cpa_empty = solve_cpa_m_ary_call(["x1", "x2"], [["t1"], []], lambda env: {"bad"})
    assert cpa_empty["templates"] == []
    assert cpa_empty["result_values"] == frozenset()

    cpa_mega = solve_cpa_m_ary_call(
        ["x1", "x2"],
        [[f"a{i}" for i in range(10)], [f"b{i}" for i in range(10)]],
        lambda env: {env["x1"]},
        megamorphic_budget=16,
    )
    assert cpa_mega["megamorphic_widened"] is True


# ---------------------------------------------------------------------------
# PART IV: Chapter 4 Abstract Interpretation
# ---------------------------------------------------------------------------


def test_ch4_widen_k_p227_fix_narrow_n_and_loop_convergence() -> None:
    # CRITICAL p. 227 erratum fix: bot nabla_K [0, 1] MUST be [0, 1], NOT [-inf, +inf]!
    assert interval_widen_k(Interval.bot(), Interval(0, 1), thresholds=()) == Interval(0, 1)
    assert interval_widen_k(Interval.bot(), Interval(0, 1), thresholds=(3, 5)) == Interval(0, 1)

    # Ex. 4.15 (pp. 226-227) threshold widening chain with K = {3, 5}
    chain = [Interval(0, n) for n in range(1, 8)]
    folded = [chain[0]]
    for iv in chain[1:]:
        folded.append(interval_widen_k(folded[-1], iv, thresholds=(3, 5)))
    assert folded == [
        Interval(0, 1), Interval(0, 3), Interval(0, 3), Interval(0, 5),
        Interval(0, 5), Interval(0, POS_INF), Interval(0, POS_INF),
    ]

    # Ex. 4.18 (p. 231) Interval narrowing Delta_3 stabilizes ([n, +inf]) at [3, +inf]
    desc = [Interval(n, POS_INF) for n in range(6)]
    narr = [desc[0]]
    for iv in desc[1:]:
        narr.append(interval_narrow_n(narr[-1], iv, N=3))
    assert narr == [
        Interval(0, POS_INF), Interval(1, POS_INF), Interval(2, POS_INF),
        Interval(3, POS_INF), Interval(3, POS_INF), Interval(3, POS_INF),
    ]

    # Full Widening + Narrowing loop i=0; while (i<10) i++ recovers exact [0, 10]
    f_loop = lambda iv: Interval.const(0).join(iv.add(Interval.const(1)).meet(Interval(NEG_INF, 10)))
    res = solve_fixpoint_widen_narrow(f_loop, thresholds=(), narrow_op=interval_narrow_standard)
    assert res["widened_post_fixpoint"] == Interval(0, POS_INF)
    assert res["narrowed_result"] == Interval(0, 10)
    assert res["lemma_4_16_eq47_verified"] is True


def test_ch4_galois_reduction_ex439_ex424_repair_and_sip() -> None:
    # Ex. 4.28 / 4.32 & Ex. 4.24 counterexample vs repaired narrowing
    # Minimal 3-element L={0, 1, 2}, 2-element M={0, 1}: alpha(0)=0, alpha(1)=alpha(2)=1; gamma(0)=0, gamma(1)=2
    L = [0, 1, 2]
    M = [0, 1]
    alpha = lambda l: 0 if l == 0 else 1
    gamma = lambda m: 0 if m == 0 else 2
    gc = verify_galois_connection_finite(
        L, M, leq_L=lambda a, b: a <= b, leq_M=lambda a, b: a <= b, alpha=alpha, gamma=gamma
    )
    assert gc["is_galois_connection"] is True
    assert gc["is_galois_insertion"] is True
    assert gc["fact_4_24_idempotent"] is True

    # Ex. 4.24: naive gamma(alpha(1) meet alpha(1)) = 2 > 1 (FAILS narrowing upper bound!),
    # while repaired l1 meet_L gamma(...) = 1 <= 1 (PASSES!)
    naive_narrow = gamma(min(alpha(1), alpha(1)))
    assert naive_narrow == 2 and not (naive_narrow <= 1)
    repaired = induced_narrowing_repaired(1, 1, alpha=alpha, gamma=gamma, delta_M=min, meet_L=min)
    assert repaired == 1

    # Ex. 4.39: 45 = 29 feasible + 16 impossible atoms
    ex439 = compute_ex439_sign_range_reduced_partition()
    assert ex439["total_atoms"] == 45
    assert ex439["feasible_AB_count"] == 29
    assert ex439["impossible_pruned_count"] == 16

    # Reduced product Sign x Interval x Parity (rho_SIP)
    assert SIPValue(frozenset({"0", "+"}), Interval.const(0), frozenset({"odd"})).reduce().is_bot is True
    synth = SIPValue(frozenset({"+"}), Interval(2, 4), frozenset({"odd"})).reduce()
    assert synth.interval == Interval(3, 3)
    assert SIPValue(frozenset({"-", "+"}), Interval(-1, 1), frozenset({"even"})).reduce().is_bot is True

    # Dual Galois safety guard (p. 271) & EQ-15 contradiction alarm
    assert evaluate_dual_galois_safety_guard(frozenset({"a"}), frozenset({"a", "b"}))["safe"] is True
    assert evaluate_dual_galois_safety_guard(frozenset({"a", "clinical"}), frozenset({"a", "b"}))["safe"] is False
    assert verify_eq15_dual_trace_galois(frozenset({"u0"}), frozenset({"u1"}), frozenset({"u0", "u1"}))["dual_trace_contradiction"] is True


# ---------------------------------------------------------------------------
# PART V: Chapter 5 Type & Effect Systems, Regions & Causal Behaviours
# ---------------------------------------------------------------------------


def test_ch5_wul_if_erratum_wcfa_ex518_ex519_and_occurs_check() -> None:
    # CRITICAL Table 5.5 p. 301 erratum test: `if (x + 1 <= 0) then 1 else 2` under [x -> 'a]
    # Buggy Table 5.5 dropped `o theta_0`, failing to bind 'a |-> int!
    e_if = FunIf(
        FunBinOp("<=", FunBinOp("+", FunVar("x", 1), FunConst(1, 2), 3), FunConst(0, 4), 5),
        FunConst(1, 6),
        FunConst(2, 7),
        8,
    )
    res_if = infer_w_cfa(e_if, gamma={"x": TVar("'a")}, annotated=False)
    assert res_if["type"] == TBase("int")
    assert res_if["subst"].apply_type(TVar("'a")) == TBase("int")

    # Ex. 5.18: (fn_X x => x) (fn_Y y => y) -> least theta_A keeps {X} and {Y} cleanly separated
    e18 = FunApp(FunFn("x", FunVar("x", 1), 2, "X"), FunFn("y", FunVar("y", 3), 4, "Y"), 5)
    res18 = infer_w_cfa(e18, annotated=True)
    assert isinstance(res18["type"], TArrow)
    assert res18["least_theta_A"][res18["type"].ann] == frozenset({"Y"})
    assert frozenset({"X"}) in res18["least_theta_A"].values()

    # Ex. 5.19: loop merges {Y, Z} on parameter arrow and {F} on g's arrow
    e19 = FunLet(
        "g",
        FunRec("f", "x", FunApp(FunVar("f", 1), FunFn("y", FunVar("y", 2), 3, "Y"), 4), 5, "F"),
        FunApp(FunVar("g", 6), FunFn("z", FunVar("z", 7), 8, "Z"), 9),
        10,
    )
    res19 = infer_w_cfa(e19, annotated=True)
    vals19 = set(res19["least_theta_A"].values())
    assert frozenset({"F"}) in vals19
    assert frozenset({"Y", "Z"}) in vals19

    # Occurs check rejects self-application fn x => x x
    with pytest.raises(TypeInferenceError):
        infer_w_cfa(FunFn("x", FunApp(FunVar("x", 1), FunVar("x", 2), 3), 4, "O"))

    # Repeated beta' propagation in U_CFA (Table 5.7 pitfall)
    t_a = TArrow(TArrow(TVar("a"), "'1", TVar("b")), "'1", TVar("c"))
    t_b = TArrow(TArrow(TVar("d"), "'2", TVar("e")), "'3", TVar("f"))
    sub = unify_cfa(t_a, t_b)
    assert sub.apply_type(t_a) == sub.apply_type(t_b)


def test_ch5_exceptions_regions_behaviours_and_units() -> None:
    # Table 5.10 asymmetric [handle] + Ex. 5.14 AV(phi_2) == empty guard
    # Handler's own exception `neg` escapes even when handling `neg`
    assert analyze_exception_handle("neg", frozenset({"neg"}), frozenset({"neg", "pos"})) == frozenset({"neg", "pos"})
    # When s not in body and AV(body) == empty, refined Ex. 5.14 omits handler effect
    assert analyze_exception_handle("neg", frozenset({"fallback"}), frozenset({"pos"})) == frozenset({"pos"})
    # When open effect var beta exists, refined guard MUST keep handler effect!
    assert "fallback" in analyze_exception_handle(
        "neg", frozenset({"fallback"}), frozenset({"pos"}), body_effect_vars=frozenset({"beta"})
    )

    # Table 5.13 Ex. 5.31-5.33 Tofte-Talpin Observe masking
    obs = observe_region_effects(
        visible_regions=frozenset({"r2"}),
        visible_effect_vars=frozenset(),
        raw_effects=[("put", "r1"), ("get", "r1"), ("put", "r3"), ("get", "r3"), ("put", "r4"), ("get", "r4"), ("put", "r2")],
    )
    assert obs["observed_effects"] == (("put", "r2"),)
    assert obs["masked_local_regions"] == frozenset({"r1", "r3", "r4"})

    # Sec. 5.5 Non-commutative Zoe Kernel causal behaviour + Ex. 5.36 [gen] check
    good_beh = Behaviour.seq(
        Behaviour.action("MEASUREMENT"),
        Behaviour.seq(Behaviour.action("EVIDENCE"), Behaviour.seq(Behaviour.action("BELIEF_UPDATE"), Behaviour.action("ACTION"))),
    )
    bad_beh = Behaviour.seq(Behaviour.action("ACTION"), Behaviour.action("EVIDENCE"))
    assert verify_zoe_kernel_causal_behaviour(good_beh)["causal_order_valid"] is True
    assert verify_zoe_kernel_causal_behaviour(bad_beh)["causal_order_valid"] is False

    # Ex. 5.36: alpha in FV(phi) blocks polymorphic channel generalization
    gen_chk = check_polymorphic_channel_generalization(
        quantified_vars=frozenset({"'a"}),
        gamma_free_vars=frozenset(),
        effect_free_vars=frozenset({"'a"}),
    )
    assert gen_chk["generalization_sound"] is False

    # Mini Project 5.5 Affine Units of Measure
    celsius_pt = UnitQuantity.make({"kelvin": 1}, base="freezing")
    delta_k = UnitQuantity.make({"kelvin": 1}, base="none")
    assert celsius_pt.add(delta_k) == celsius_pt
    assert celsius_pt.sub(celsius_pt) == delta_k  # Point - Point = Offset
    with pytest.raises(TypeInferenceError):
        celsius_pt.add(celsius_pt)  # Point + Point forbidden!


# ---------------------------------------------------------------------------
# PART VI: Live Operational Bridges
# ---------------------------------------------------------------------------


def test_operational_bridges_and_constitutional_flags() -> None:
    zoe_audit = evaluate_nielson_program_analysis_audit(
        verbatim_units=("u0", "u1", "u2"),
        gist_summary="bounded_summary",
    )
    assert zoe_audit["contract"] == CONTRACT
    assert zoe_audit["eq15_dual_trace_galois"]["galois_overapprox_sound"] is True
    assert zoe_audit["widen_narrow_ch4"]["narrowed"] == [0, 10]
    assert zoe_audit["causal_behaviour_ch5"]["causal_order_valid"] is True
    assert zoe_audit["kcfa1_ex334_exact"] is True
    assert len(zoe_audit["audit_sha384"]) == 96
    assert zoe_audit["constitutional"]["advisory_only"] is True
    assert zoe_audit["constitutional"]["clinical_action_authorized"] is False

    cfg_audit = analyze_cfg_nielson_v1(
        ["b0", "b1", "b2", "b3"],
        [("b0", "b1"), ("b1", "b2"), ("b2", "b1"), ("b2", "b3")],
        "b0",
        "b3",
    )
    assert cfg_audit["reducible_cfg"] is True
    assert cfg_audit["loop_connectedness_d"] == 1
    assert cfg_audit["ch6_worklist_telemetry"]["exact_fixpoint_parity"] is True
    assert cfg_audit["ch6_worklist_telemetry"]["within_kam_ullman_bound"] is True
    assert cfg_audit["reduced_product_sip"]["impossible_odd_zero_pruned"] is True
    assert cfg_audit["reduced_product_sip"]["synthesized_exact_const"] == 3
    assert len(cfg_audit["audit_sha384"]) == 96
