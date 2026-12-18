#!/usr/bin/env python3
"""Extended A/B Improvement Benchmark for Book #6 (Nielson, Nielson & Hankin 1999) + 7/7 Spine.

Measures and cryptographically seals (SHA-384) concrete engineering improvements:
  A. CFG Dominator Tree Speedup (`ablation.analyzers.cfg_builder.CFG.dominator_tree`):
     Legacy BFS + O(N) list.index() vs. Nielson Table C.1 rPostorder + O(1) rank lookup
     on 50-, 150-, and 300-block nested-loop + diamond binary CFGs (asserting 100% parity).
  B. Ch. 6 Worklist Solver Scaling (Naive LIFO vs. rPostorder vs. Round-Robin vs. 3-Queue SCC)
     on 60-block and 120-block multi-loop CFGs (asserting 100% exact fixpoint parity).
  C. Cross-ISA RuntimePrimeCruxCache 0-Token Proof (`x86_64` -> `aarch64`) with 7/7 engines
     active and live SHA-384 SQLite + JSONL logging verified.
  D. Precision & Soundness Regression Audit (1-CFA vs 0-CFA callee pruning, Coupled vs Staged
     dead-branch pruning, rho_SIP impossible-branch elimination, Table 5.5 if-clause fix).

Constitutional invariants: advisory_only=True, clinical_action_authorized=False,
cure_claim=False, wet_lab_validation_required=True, sentience_claimed=False,
zoe_clone_claimed=False, l5_agi_qualified=False.
"""
from __future__ import annotations

import datetime as _dt
import hashlib
import json
import sys
import tempfile
import time
from collections import deque
from pathlib import Path
from typing import Any, Dict, List, Mapping, Optional, Sequence, Set, Tuple

REPO_ROOT = Path(__file__).resolve().parents[1]
ABLATION_ROOT = REPO_ROOT.parent / "ablation"
OUT_DIR = REPO_ROOT / "evidence" / "nielson-ch1-6-improvements"

for _p in (str(REPO_ROOT), str(ABLATION_ROOT)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from ablation.analyzers.cfg_builder import BasicBlock, CFG  # noqa: E402
from ablation.zoe_stem.partition_wrapper import (  # noqa: E402
    PartitionConfig,
    PartitionedAgentWrapper,
)
from desktop.zoe_nielson_analysis_v1 import (  # noqa: E402
    FunApp,
    FunBinOp,
    FunConst,
    FunFn,
    FunIf,
    FunLet,
    FunVar,
    Interval,
    SIPValue,
    TBase,
    TVar,
    WorklistConstraint,
    check_cfg_reducibility_and_loop_connectedness,
    infer_w_cfa,
    solve_0cfa_cubic_worklist,
    solve_0cfa_with_signs,
    solve_uniform_kcfa,
    solve_worklist_ch6,
)


def _build_synthetic_binary_cfg(n_stages: int) -> Tuple[CFG, List[str], List[Tuple[str, str]]]:
    """Build a realistic structured binary CFG with `n_stages` chained diamond+loop gadgets (5 blocks/stage)."""
    blocks: Dict[int, BasicBlock] = {}
    str_nodes: List[str] = []
    str_edges: List[Tuple[str, str]] = []

    def add_bb(idx: int, succs: List[int]) -> None:
        va = 0x400000 + idx * 0x10
        blocks[va] = BasicBlock(start=va, end=va + 0x10, insns=[], succs=[0x400000 + s * 0x10 for s in succs])
        u = f"b{idx}"
        str_nodes.append(u)
        for s in succs:
            str_edges.append((u, f"b{s}"))

    for s in range(n_stages):
        base = s * 5
        nxt = (s + 1) * 5
        add_bb(base + 0, [base + 1, base + 2])
        add_bb(base + 1, [base + 3])
        add_bb(base + 2, [base + 3])
        # Loop back-edge every other stage
        if s % 2 == 0:
            add_bb(base + 3, [base + 4, base + 0])
        else:
            add_bb(base + 3, [base + 4])
        add_bb(base + 4, [nxt])
    exit_idx = n_stages * 5
    add_bb(exit_idx, [])
    return CFG(func_va=0x400000, blocks=blocks), str_nodes, str_edges


def _legacy_bfs_dominator_tree(cfg: CFG) -> Dict[int, int]:
    """Exact replica of pre-Book-#6 BFS + O(N) list.index() dominator_tree for fair A/B timing."""
    order: List[int] = []
    visited: Set[int] = set()
    q: deque[int] = deque([cfg.func_va])
    while q:
        va = q.popleft()
        if va in visited or va not in cfg.blocks:
            continue
        visited.add(va)
        order.append(va)
        for succ in cfg.blocks[va].succs:
            q.append(succ)
    doms: Dict[int, Optional[int]] = {va: None for va in order}
    doms[cfg.func_va] = cfg.func_va
    changed = True
    while changed:
        changed = False
        for va in order:
            if va == cfg.func_va:
                continue
            preds = [b.start for b in cfg.blocks.values() if va in b.succs]
            if not preds:
                continue
            new_idom = None
            for p in preds:
                if doms.get(p) is not None:
                    new_idom = p
                    break
            if new_idom is None:
                continue
            for p in preds:
                if p == new_idom or doms.get(p) is None:
                    continue
                b1, b2 = order.index(new_idom), order.index(p)
                while b1 != b2:
                    while b1 > b2:
                        new_idom = doms[new_idom]  # type: ignore[index]
                        b1 = order.index(new_idom)  # type: ignore[arg-type]
                    while b2 > b1:
                        p = doms[p]  # type: ignore[assignment]
                        b2 = order.index(p)
                new_idom = order[b1]
            if doms.get(va) != new_idom:
                doms[va] = new_idom
                changed = True
    return {va: idom for va, idom in doms.items() if idom is not None}


def run_benchmarks() -> Dict[str, Any]:
    # A. Dominator tree A/B speedup
    dom_results: List[Dict[str, Any]] = []
    for n_stages in (10, 30, 60):
        cfg, _, _ = _build_synthetic_binary_cfg(n_stages)
        t0 = time.perf_counter()
        old_dom = _legacy_bfs_dominator_tree(cfg)
        old_ms = (time.perf_counter() - t0) * 1000.0
        t1 = time.perf_counter()
        new_dom = cfg.dominator_tree()
        new_ms = (time.perf_counter() - t1) * 1000.0
        dom_results.append({
            "blocks": len(cfg.blocks),
            "legacy_bfs_ms": round(old_ms, 3),
            "nielson_rpo_ms": round(new_ms, 3),
            "speedup_factor": round(old_ms / max(0.001, new_ms), 2),
            "exact_dominator_parity": old_dom == new_dom,
        })

    # B. Chapter 6 worklist strategy scaling
    wl_results: List[Dict[str, Any]] = []
    for n_stages in (12, 24):
        _, nodes, edges = _build_synthetic_binary_cfg(n_stages)
        preds: Dict[str, List[str]] = {n: [] for n in nodes}
        for u, v in edges:
            preds[v].append(u)
        idx_of = {n: i for i, n in enumerate(nodes)}

        def make_ev(node: str) -> Any:
            ps = list(preds[node])
            gen = 1 << idx_of[node]
            return lambda env: gen | (0 if not ps else eval_or(env, ps))

        def eval_or(env: Mapping[str, Any], ps: List[str]) -> int:
            acc = 0
            for p in ps:
                acc |= int(env[p])
            return acc

        cs = [WorklistConstraint(n, n, tuple(preds[n]), make_ev(n)) for n in nodes]
        sol_lifo = solve_worklist_ch6(cs, bottom=0, leq=lambda a, b: (a & ~b) == 0, join=lambda a, b: a | b, strategy="lifo", handles=["b0"], dedup=False)
        sol_rpo = solve_worklist_ch6(cs, bottom=0, leq=lambda a, b: (a & ~b) == 0, join=lambda a, b: a | b, strategy="rpostorder", handles=["b0"])
        sol_rr = solve_worklist_ch6(cs, bottom=0, leq=lambda a, b: (a & ~b) == 0, join=lambda a, b: a | b, strategy="round_robin", handles=["b0"])
        sol_scc = solve_worklist_ch6(cs, bottom=0, leq=lambda a, b: (a & ~b) == 0, join=lambda a, b: a | b, strategy="scc_3queue", handles=["b0"])
        red = check_cfg_reducibility_and_loop_connectedness(nodes, edges, ["b0"])
        wl_results.append({
            "blocks": len(nodes),
            "reducible": red["reducible"],
            "lifo_naive_iters": sol_lifo.iterations,
            "rpostorder_iters": sol_rpo.iterations,
            "round_robin_passes": sol_rr.passes,
            "scc_3queue_iters": sol_scc.iterations,
            "iteration_reduction_pct_vs_lifo": round(100.0 * (1.0 - sol_scc.iterations / max(1, sol_lifo.iterations)), 2),
            "exact_fixpoint_parity": sol_lifo.analysis == sol_rpo.analysis == sol_rr.analysis == sol_scc.analysis,
        })

    # C. Cross-ISA RuntimePrimeCruxCache live 0-token hit with 7/7 engines active
    with tempfile.TemporaryDirectory(prefix="nielson_crux_bench_") as td:
        tdir = Path(td)
        remote_calls = 0

        def _stub_remote(sys_p: str, usr_p: str) -> Tuple[str, int, int, str, str]:
            nonlocal remote_calls
            remote_calls += 1
            return (
                '{"role":"STACK_COPY_SINK","invariant":"bounds_checked_0x100","confidence":0.95}',
                max(1, len(usr_p) // 4),
                24,
                "stub-remote",
                "remote-referee-v1",
            )

        wrapper = PartitionedAgentWrapper(
            PartitionConfig(
                escalate_to="cli",
                offline_only=False,
                probe_local=False,
                inverse_spine_precompress=True,
                enable_prime_crux_cache=True,
                cache_path=tdir / "exact.jsonl",
                ledger_path=str(tdir / "ledger.db"),
                prime_crux_cache_path=tdir / "crux.sqlite3",
                spine_log_path=tdir / "spine.jsonl",
            ),
            remote_Transport=_stub_remote,
        )
        cfg_edges = [("entry", "hdr"), ("hdr", "body"), ("body", "hdr"), ("hdr", "copy"), ("copy", "exit")]
        res_x86, dec_x86 = wrapper.run(
            "Analyze x86_64 memcpy wrapper loop for unchecked length overflow.",
            context={
                "isa": "x86_64",
                "func_addr": "0x401000",
                "imports": ["memcpy", "strlen"],
                "cfg_edges": cfg_edges,
                "entry_block": "entry",
                "sink_block": "exit",
                "disasm": "push rbp\nmov rbp, rsp\ncall strlen\ncmp rax, 0x100\ncall memcpy\nret\n",
            },
        )
        res_arm, dec_arm = wrapper.run(
            "Analyze aarch64 ARM64 firmware copy loop for unchecked length overflow.",
            context={
                "isa": "aarch64",
                "func_addr": "0xffff00001000",
                "imports": ["memcpy", "strlen"],
                "cfg_edges": cfg_edges,
                "entry_block": "entry",
                "sink_block": "exit",
                "disasm": "stp x29, x30, [sp, #-16]!\nbl strlen\ncmp x0, #0x100\nbl memcpy\nret\n",
            },
        )
        ledger_sum = wrapper.ledger.summary()
        jsonl_count = len((tdir / "spine.jsonl").read_text(encoding="utf-8").splitlines()) if (tdir / "spine.jsonl").is_file() else 0
        crux_bench = {
            "x86_active_engines": int((res_x86.stem_decision.get("inverse_spine_v1") or {}).get("active_engines", 0)),
            "x86_action": dec_x86.action,
            "aarch64_action": dec_arm.action,
            "aarch64_prime_crux_cache_hit": bool(res_arm.stem_decision.get("prime_crux_cache_hit")),
            "aarch64_cloud_tokens_used": int(res_arm.cloud_tokens_used),
            "aarch64_savings_ratio": float(dec_arm.savings_ratio),
            "remote_calls_total": remote_calls,
            "ledger_total_runs": int(ledger_sum.get("total_calls", 0)),
            "ledger_jsonl_entries": jsonl_count,
            "ledger_max_active_engines": int(ledger_sum.get("max_active_engines", 0)),
            "latest_receipt_sha384": str(ledger_sum.get("latest_receipt_sha384", "")),
        }

    # D. Precision & Soundness checks
    id_x = FunFn("x", FunVar("x", 1), 2, "X")
    id_y = FunFn("y", FunVar("y", 6), 7, "Y")
    e_id = FunLet("f", id_x, FunApp(FunApp(FunVar("f", 3), FunVar("f", 4), 5), id_y, 8), 9)
    c0_cnt = len(solve_0cfa_cubic_worklist(e_id)["cache"][9])
    c1_cnt = len(solve_uniform_kcfa(e_id, k=1)["cache"][(9, ())])

    f_y = FunFn("y", FunVar("y", 4), 5, "Y")
    f_z = FunFn("z", FunConst(25, 6), 7, "Z")
    f_x = FunFn("x", FunIf(FunBinOp(">", FunVar("x", 1), FunConst(0, 2), 3), f_y, f_z, 8), 9, "F")
    e327 = FunLet("f", f_x, FunApp(FunApp(FunVar("f", 10), FunConst(3, 11), 12), FunConst(0, 13), 14), 15)
    c_signs = solve_0cfa_with_signs(e327, coupled=True)
    s_signs = solve_0cfa_with_signs(e327, coupled=False)

    e_if = FunIf(FunBinOp("<=", FunBinOp("+", FunVar("x", 1), FunConst(1, 2), 3), FunConst(0, 4), 5), FunConst(1, 6), FunConst(2, 7), 8)
    w_if = infer_w_cfa(e_if, gamma={"x": TVar("'a")}, annotated=False)

    precision = {
        "cfa0_result_callees": c0_cnt,
        "cfa1_result_callees": c1_cnt,
        "cfa1_spurious_callee_reduction_pct": round(100.0 * (1.0 - c1_cnt / max(1, c0_cnt)), 2),
        "coupled_signs_pruned_dead_else": len(c_signs["dcache"][6]) == 0 and len(s_signs["dcache"][6]) > 0,
        "sip_pruned_impossible_branch": SIPValue(frozenset({"0", "+"}), Interval.const(0), frozenset({"odd"})).reduce().is_bot,
        "sip_synthesized_const": SIPValue(frozenset({"+"}), Interval(2, 4), frozenset({"odd"})).reduce().interval.lo,
        "table_5_5_if_theta0_sound": w_if["subst"].apply_type(TVar("'a")) == TBase("int"),
    }

    all_passed = (
        all(r["exact_dominator_parity"] and r["speedup_factor"] > 1.0 for r in dom_results)
        and all(r["exact_fixpoint_parity"] and r["iteration_reduction_pct_vs_lifo"] > 0.0 for r in wl_results)
        and crux_bench["x86_active_engines"] == 7
        and crux_bench["aarch64_prime_crux_cache_hit"] is True
        and crux_bench["aarch64_cloud_tokens_used"] == 0
        and crux_bench["ledger_max_active_engines"] == 7
        and precision["cfa1_result_callees"] == 1
        and precision["coupled_signs_pruned_dead_else"] is True
        and precision["sip_pruned_impossible_branch"] is True
        and precision["table_5_5_if_theta0_sound"] is True
    )
    return {
        "contract": "zoe-nielson-improvement-bench/v1",
        "recorded_utc": _dt.datetime.now(_dt.timezone.utc).isoformat(),
        "all_passed": all_passed,
        "benchmark_a_dominator_rpo_speedup": dom_results,
        "benchmark_b_ch6_worklist_scaling": wl_results,
        "benchmark_c_cross_isa_7engine_crux_cache": crux_bench,
        "benchmark_d_precision_and_errata": precision,
        "constitutional": {
            "advisory_only": True,
            "clinical_action_authorized": False,
            "cure_claim": False,
            "wet_lab_validation_required": True,
            "sentience_claimed": False,
            "zoe_clone_claimed": False,
            "l5_agi_qualified": False,
        },
    }


def main() -> int:
    report = run_benchmarks()
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    jp = OUT_DIR / "IMPROVEMENT_BENCHMARK.json"
    mp = OUT_DIR / "IMPROVEMENT_BENCHMARK.md"
    sp = OUT_DIR / "SHA384SUMS.bench"

    jbytes = (json.dumps(report, indent=2, sort_keys=True) + "\n").encode("utf-8")
    md_lines = [
        "# Book #6 (Nielson, Nielson & Hankin 1999) Verified A/B Improvement Benchmark",
        "",
        f"- **Recorded UTC:** `{report['recorded_utc']}`",
        f"- **All Assertions Passed:** `{report['all_passed']}`",
        "",
        "## A. ABLATION CFG Dominator Tree Speedup (Legacy BFS vs. Nielson Table C.1 rPostorder)",
    ]
    for r in report["benchmark_a_dominator_rpo_speedup"]:
        md_lines.append(
            f"- **{r['blocks']} blocks:** legacy `{r['legacy_bfs_ms']} ms` -> Nielson rPO `{r['nielson_rpo_ms']} ms` (**`{r['speedup_factor']}x` faster**, parity=`{r['exact_dominator_parity']}`)"
        )
    md_lines.extend(["", "## B. Chapter 6 Worklist Solver Scaling (Naive LIFO vs. 3-Queue SCC)"])
    for r in report["benchmark_b_ch6_worklist_scaling"]:
        md_lines.append(
            f"- **{r['blocks']} blocks:** LIFO `{r['lifo_naive_iters']}` iters -> 3-Queue SCC `{r['scc_3queue_iters']}` iters (**`{r['iteration_reduction_pct_vs_lifo']}%` fewer evaluations**, RR passes=`{r['round_robin_passes']}`, parity=`{r['exact_fixpoint_parity']}`)"
        )
    c = report["benchmark_c_cross_isa_7engine_crux_cache"]
    d = report["benchmark_d_precision_and_errata"]
    md_lines.extend([
        "",
        "## C. Live 7/7 Engine Cross-ISA RuntimePrimeCruxCache (`x86_64` -> `aarch64`)",
        f"- `x86_64`: `active_engines={c['x86_active_engines']}/7`, `action={c['x86_action']}`",
        f"- `aarch64`: `prime_crux_cache_hit={c['aarch64_prime_crux_cache_hit']}`, `cloud_tokens_used={c['aarch64_cloud_tokens_used']}`, `savings_ratio={c['aarch64_savings_ratio']}`",
        f"- Ledger: `total_runs={c['ledger_total_runs']}`, `jsonl_entries={c['ledger_jsonl_entries']}`, `max_active_engines={c['ledger_max_active_engines']}`, `receipt={c['latest_receipt_sha384'][:24]}...`",
        "",
        "## D. Precision & Errata Regressions",
        f"- `1-CFA vs 0-CFA`: `{d['cfa0_result_callees']} -> {d['cfa1_result_callees']}` callees (`-{d['cfa1_spurious_callee_reduction_pct']}%` spurious targets)",
        f"- `Coupled Signs dead-branch pruning`: `{d['coupled_signs_pruned_dead_else']}`",
        f"- `rho_SIP`: impossible pruned=`{d['sip_pruned_impossible_branch']}`, const synthesized=`{d['sip_synthesized_const']}`",
        f"- `Table 5.5 if-clause o theta_0 fix`: `{d['table_5_5_if_theta0_sound']}`",
        "",
    ])
    mbytes = ("\n".join(md_lines)).encode("utf-8")
    jp.write_bytes(jbytes)
    mp.write_bytes(mbytes)
    sums = [
        f"{hashlib.sha384(jbytes).hexdigest()}  {jp.name}",
        f"{hashlib.sha384(mbytes).hexdigest()}  {mp.name}",
    ]
    sp.write_text("\n".join(sums) + "\n", encoding="utf-8")
    print(mp.read_text(encoding="utf-8"))
    return 0 if report["all_passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
