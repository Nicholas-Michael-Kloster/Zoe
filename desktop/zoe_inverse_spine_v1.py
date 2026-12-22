#!/usr/bin/env python3
"""
bootstrap_zoe_inverse_spine_v1.py
Unified Phase-1 Bootstrap, Verification Suite, and Antigravity CLI (agy) Handoff
for Zoe + ABL∀TION Inverse-Reasoning Spine.

Single-command usage:
    python3 desktop/zoe_inverse_spine_v1.py

Auto-detects local paths (~/research/Zoe, ~/ablation),
live :8088 zoe-qwen4.service telemetry, and Antigravity CLI (`agy`), runs the
built-in 8-book mathematical verification suite, stages the self-contained
`zoe_inverse_spine_v1.py` kernel and `ZOE_INVERSE_SPINE_AGY_TASK_v1.md` mission
file, and optionally dispatches directly to `agy` when `ZOE_LAUNCH_AGY=1`.
"""

from __future__ import annotations

import hashlib
import json
import math
import os
import re
import shutil
import subprocess
import sys
import unittest
import urllib.error
import urllib.request
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable, Dict, FrozenSet, List, Optional, Sequence, Set, Tuple


# ============================================================================
# 1. ZUSE (1991): Ratio-Scale MCC-V2, Dominators/Postdominators, Prime Subgraphs
#    & Range-Overlap Unstructuredness (Ch. 4, 5.2-5.7, 8.15, 8.17, 8.18)
# ============================================================================

@dataclass(frozen=True)
class PrimeSubgraph:
    entry: str
    exit_node: str
    nodes: Tuple[str, ...]
    edges: Tuple[Tuple[str, str], ...]
    mcc_v2: int
    unstructured_violations: int
    is_irreducible_crux: bool


class ZuseFlowgraphAnalyzer:
    """Implements Horst Zuse's flowgraph measurement & prime decomposition."""

    def __init__(self, nodes: Sequence[str], edges: Sequence[Tuple[str, str]], entry: str, exit_node: str):
        self.nodes: Tuple[str, ...] = tuple(dict.fromkeys(nodes))
        self.node_set: Set[str] = set(self.nodes)
        self.edges: Tuple[Tuple[str, str], ...] = tuple(
            (u, v) for u, v in edges if u in self.node_set and v in self.node_set
        )
        self.entry = entry
        self.exit_node = exit_node
        self.succ: Dict[str, List[str]] = {n: [] for n in self.nodes}
        self.pred: Dict[str, List[str]] = {n: [] for n in self.nodes}
        for u, v in self.edges:
            self.succ[u].append(v)
            self.pred[v].append(u)

    def mcc_v(self) -> int:
        """Original McCabe MCC-V = |E| - |N| + 2 (ordinal only; non-additive under BSEQ)."""
        return len(self.edges) - len(self.nodes) + 2

    def mcc_v2(self) -> int:
        """Zuse additive ratio-scale MCC-V2 = |E| - |N| + 1 (Extensive Structure under BSEQ)."""
        return len(self.edges) - len(self.nodes) + 1

    @staticmethod
    def compose_bseq(g1: "ZuseFlowgraphAnalyzer", g2: "ZuseFlowgraphAnalyzer") -> "ZuseFlowgraphAnalyzer":
        """Sequential flowgraph concatenation BSEQ (merges g1.exit_node with g2.entry)."""
        remap = {n: (g1.exit_node if n == g2.entry else f"g2_{n}") for n in g2.nodes}
        merged_nodes = list(g1.nodes) + [remap[n] for n in g2.nodes if n != g2.entry]
        merged_edges = list(g1.edges) + [(remap[u], remap[v]) for u, v in g2.edges]
        return ZuseFlowgraphAnalyzer(merged_nodes, merged_edges, g1.entry, remap[g2.exit_node])

    def dominators(self) -> Dict[str, Set[str]]:
        return self._fixed_point_dom(start=self.entry, neighbors=self.pred)

    def postdominators(self) -> Dict[str, Set[str]]:
        return self._fixed_point_dom(start=self.exit_node, neighbors=self.succ)

    def _fixed_point_dom(self, start: str, neighbors: Dict[str, List[str]]) -> Dict[str, Set[str]]:
        dom: Dict[str, Set[str]] = {
            n: ({start} if n == start else set(self.nodes)) for n in self.nodes
        }
        changed = True
        while changed:
            changed = False
            for n in self.nodes:
                if n == start:
                    continue
                preds = neighbors[n]
                if not preds:
                    new_dom = {n}
                else:
                    common = set.intersection(*(dom[p] for p in preds))
                    new_dom = {n} | common
                if new_dom != dom[n]:
                    dom[n] = new_dom
                    changed = True
        return dom

    def immediate_postdominator(self) -> Dict[str, Optional[str]]:
        pdom = self.postdominators()
        ipdom: Dict[str, Optional[str]] = {self.exit_node: None}
        for n in self.nodes:
            if n == self.exit_node:
                continue
            strict = pdom[n] - {n}
            chosen: Optional[str] = None
            for cand in strict:
                if all(cand in pdom[other] for other in strict if other != cand):
                    chosen = cand
                    break
            ipdom[n] = chosen
        return ipdom

    def decision_ranges(self) -> Dict[str, Set[str]]:
        """Harrison-Magel / Zuse Ch. 8.17 range of each decision node d up to ipdom(d)."""
        ipdom = self.immediate_postdominator()
        ranges: Dict[str, Set[str]] = {}
        for d in self.nodes:
            if len(self.succ[d]) <= 1:
                continue
            glb = ipdom.get(d)
            visited: Set[str] = set()
            stack = [s for s in self.succ[d] if s != glb]
            while stack:
                curr = stack.pop()
                if curr in visited or curr == glb:
                    continue
                visited.add(curr)
                for nxt in self.succ[curr]:
                    if nxt != glb and nxt not in visited:
                        stack.append(nxt)
            ranges[d] = visited | ({d} if any(d in self.succ[v] for v in visited) else set())
        return ranges

    def piwowarski_unstructured_violations(self) -> int:
        """
        Zuse Ch. 8.18.2 (pp. 469-471) Piwowarski unstructuredness count:
        1. Partial range overlap between distinct decisions d1, d2 (neither nested nor disjoint).
        2. Abnormal entry into Range(d): a node v in Range(d) is not dominated by d.
        """
        dom = self.dominators()
        rng_map = self.decision_ranges()
        rng = list(rng_map.items())
        violations = 0

        for d, r_nodes in rng:
            if any(d not in dom[v] for v in r_nodes):
                violations += 1

        for i in range(len(rng)):
            _, r1 = rng[i]
            for j in range(i + 1, len(rng)):
                _, r2 = rng[j]
                inter = r1 & r2
                if inter and not (r1 <= r2 or r2 <= r1):
                    violations += 1
        return violations

    def extract_sese_regions_and_primes(self) -> List[PrimeSubgraph]:
        """Extracts canonical 1-entry/1-exit subflowgraphs and flags irreducible cruxes."""
        dom = self.dominators()
        pdom = self.postdominators()
        candidates: List[Tuple[int, str, str, Set[str]]] = []

        for e in self.nodes:
            for x in self.nodes:
                if e == x:
                    continue
                if x not in pdom[e] or e not in dom[x]:
                    continue
                region = {n for n in self.nodes if e in dom[n] and x in pdom[n]}
                if len(region) < 2:
                    continue
                valid = True
                for u, v in self.edges:
                    if u not in region and v in region and v != e:
                        valid = False
                        break
                    if u in region and v not in region and u != x:
                        valid = False
                        break
                if valid:
                    candidates.append((len(region), e, x, region))

        candidates.sort(key=lambda item: item[0])
        primes: List[PrimeSubgraph] = []
        covered_pairs: Set[Tuple[str, str]] = set()

        for _, e, x, region in candidates:
            if (e, x) in covered_pairs:
                continue
            sub_nodes = tuple(n for n in self.nodes if n in region)
            sub_edges = tuple((u, v) for u, v in self.edges if u in region and v in region)
            sub = ZuseFlowgraphAnalyzer(sub_nodes, sub_edges, e, x)
            violations = sub.piwowarski_unstructured_violations()
            mcc2 = sub.mcc_v2()
            is_crux = violations > 0 or mcc2 >= 3
            primes.append(
                PrimeSubgraph(
                    entry=e,
                    exit_node=x,
                    nodes=sub_nodes,
                    edges=sub_edges,
                    mcc_v2=mcc2,
                    unstructured_violations=violations,
                    is_irreducible_crux=is_crux,
                )
            )
            covered_pairs.add((e, x))
        return primes


# ============================================================================
# 2. LEIGHTON (1992): Log-Depth Semiring Straight-Line Folding & Segmented Scan
#    (Sec. 1.2.2, 1.3.2, 2.6 pp. 354-372)
# ============================================================================

def segmented_prefix_scan(
    values: Sequence[float],
    segment_heads: Sequence[bool],
    op: Callable[[float, float], float] = lambda a, b: a + b,
) -> List[float]:
    """Leighton Sec. 1.2.2 ragged-window segmented associative scan using flag pairs."""
    try:
        from desktop.zoe_leighton_par_v1 import segmented_prefix as _leighton_seg
    except ImportError:
        try:
            from zoe_leighton_par_v1 import segmented_prefix as _leighton_seg  # type: ignore[no-redef]
        except ImportError:
            _leighton_seg = None
    if _leighton_seg is not None:
        out, _ = _leighton_seg(values, segment_heads, op)
        return list(out)
    if len(values) != len(segment_heads):
        raise ValueError("values and segment_heads must match in length")
    n = len(values)
    if n == 0:
        return []
    vals = list(values)
    flags = [bool(f) for f in segment_heads]
    flags[0] = True

    steps = math.ceil(math.log2(n)) if n > 1 else 0
    for d in range(steps):
        stride = 1 << d
        next_vals = list(vals)
        next_flags = list(flags)
        for i in range(stride, n):
            if not flags[i]:
                next_vals[i] = op(vals[i - stride], vals[i])
            next_flags[i] = flags[i - stride] or flags[i]
        vals, flags = next_vals, next_flags
    return vals


def semiring_fold_straight_line(
    affine_steps: Sequence[Tuple[int, int]],
    modulus: Optional[int] = (1 << 64),
) -> Tuple[int, int, int]:
    """
    Leighton Sec. 1.3.2 & 2.6: Collapses an N-instruction straight-line chain
        x_{t} = (a_t * x_{t-1} + b_t) mod M
    into a single closed-form affine summary X_N = (A * x_0 + B) mod M
    in ceil(log2(N)) parallel doubling passes. Returns (A, B, parallel_depth).
    """
    if not affine_steps:
        return (1, 0, 0)

    def compose(left: Tuple[int, int], right: Tuple[int, int]) -> Tuple[int, int]:
        a1, b1 = left
        a2, b2 = right
        a = a2 * a1
        b = a2 * b1 + b2
        if modulus is not None:
            a %= modulus
            b %= modulus
        return (a, b)

    layer = list(affine_steps)
    depth = 0
    while len(layer) > 1:
        nxt: List[Tuple[int, int]] = []
        for i in range(0, len(layer), 2):
            if i + 1 < len(layer):
                nxt.append(compose(layer[i], layer[i + 1]))
            else:
                nxt.append(layer[i])
        layer = nxt
        depth += 1
    return (layer[0][0], layer[0][1], depth)


_DISASM_PREFIX_RE = re.compile(
    r"^\s*(?:\+0x[0-9a-fA-F]+|\+[0-9a-fA-F]+|0x[0-9a-fA-F]+|[0-9a-fA-F]{4,16}):?\s*"
    r"(?:(?:[0-9a-fA-F]{2}\s+){1,12})?"
)
_IMM_TOKEN_RE = re.compile(r"(?<![A-Za-z0-9_.])[$#]?([+-]?(?:0x[0-9a-fA-F]+|\d+))\b")
_LEA_SCALE_RE = re.compile(r"[*]\s*(1|2|4|8)\b")
_LEA_DISP_RE = re.compile(r"([+-])\s*(0x[0-9a-fA-F]+|\d+)\b")
_ATT_LEA_RE = re.compile(
    r"^\s*([+-]?(?:0x[0-9a-fA-F]+|\d+))?\s*\(\s*([^,)]*)\s*(?:,\s*([^,)]*)\s*(?:,\s*(\d+)\s*)?)?\)"
)
_REG_TOKEN_RE = re.compile(r"%?\b(?:[er]?[abcd]x|[er]?(?:si|di|bp|sp)|r\d+[dwb]?|[wx]\d+|a\d+|t\d+|s\d+)\b", re.IGNORECASE)


def _parse_int_lit(tok: str) -> int:
    s = tok.strip().lstrip("$#")
    return int(s, 0)


def extract_disasm_affine_steps(
    disasm_text: str,
    modulus: Optional[int] = (1 << 64),
) -> List[Tuple[int, int]]:
    """
    Extracts real straight-line affine steps (a_t, b_t) modeling x_t = (a_t * x_{t-1} + b_t) mod M
    from disassembly lines containing add/sub/inc/dec/neg/not/shl/imul/lea/xor instructions.
    """
    steps: List[Tuple[int, int]] = []
    mod = modulus

    def _norm(a: int, b: int) -> Tuple[int, int]:
        if mod is not None:
            return (a % mod, b % mod)
        return (a, b)

    for raw_line in (disasm_text or "").splitlines():
        line = raw_line.split(";", 1)[0].split("//", 1)[0].strip()
        if not line or line.endswith(":"):
            continue
        body = _DISASM_PREFIX_RE.sub("", line).strip()
        if not body or body.endswith(":"):
            continue
        parts = body.split(None, 1)
        mnem = parts[0].lower()
        ops = parts[1].strip() if len(parts) > 1 else ""

        if mnem in {"inc", "incq", "incl", "incw", "incb"}:
            steps.append(_norm(1, 1))
            continue
        if mnem in {"dec", "decq", "decl", "decw", "decb"}:
            steps.append(_norm(1, -1))
            continue
        if mnem in {"neg", "negq", "negl"}:
            steps.append(_norm(-1, 0))
            continue
        if mnem in {"not", "notq", "notl"}:
            steps.append(_norm(-1, -1))
            continue

        if mnem in {"lea", "leaq", "leal"}:
            if "[" in ops and "]" in ops:
                inner = ops[ops.index("[") + 1 : ops.rindex("]")]
                scale_m = _LEA_SCALE_RE.search(inner)
                scale = int(scale_m.group(1)) if scale_m else 0
                regs = _REG_TOKEN_RE.findall(inner)
                if scale > 0:
                    a_val = (1 + scale) if len(regs) >= 2 else scale
                else:
                    a_val = len(regs)
                disp = 0
                for sgn, lit in _LEA_DISP_RE.findall(inner):
                    val = _parse_int_lit(lit)
                    disp += -val if sgn == "-" else val
                if a_val == 0 and disp == 0:
                    imm_m = _IMM_TOKEN_RE.search(inner)
                    if imm_m:
                        disp = _parse_int_lit(imm_m.group(1))
                steps.append(_norm(a_val, disp))
                continue
            att_m = _ATT_LEA_RE.search(ops)
            if att_m:
                disp = _parse_int_lit(att_m.group(1)) if att_m.group(1) else 0
                base_reg = (att_m.group(2) or "").strip()
                idx_reg = (att_m.group(3) or "").strip()
                scale = int(att_m.group(4)) if att_m.group(4) else (1 if idx_reg else 0)
                a_val = (1 if base_reg else 0) + (scale if idx_reg else 0)
                steps.append(_norm(a_val, disp))
                continue

        op_tokens = [o.strip() for o in ops.split(",") if o.strip()]
        imms = [_parse_int_lit(m.group(1)) for tok in op_tokens if not tok.startswith("[") for m in [_IMM_TOKEN_RE.fullmatch(tok)] if m]
        if not imms:
            # Also scan trailing immediate tokens like `#0x10` or `$16`
            raw_imms = _IMM_TOKEN_RE.findall(re.sub(r"\[[^\]]*\]", " ", ops))
            if raw_imms:
                imms = [_parse_int_lit(raw_imms[-1])]

        if mnem in {"add", "addi", "addiu", "addq", "addl", "addw", "addb"} and imms:
            steps.append(_norm(1, imms[-1]))
        elif mnem in {"sub", "subi", "subq", "subl", "subw", "subb"} and imms:
            steps.append(_norm(1, -imms[-1]))
        elif mnem in {"shl", "sal", "shlq", "shll", "sll", "slli", "lsl"}:
            shift = imms[-1] if imms else 1
            if 0 <= shift < 128:
                steps.append(_norm(1 << shift, 0))
        elif mnem in {"imul", "imull", "imulq", "mul"} and imms:
            steps.append(_norm(imms[-1], 0))
        elif mnem in {"xor", "xori", "xorq", "xorl", "eor"}:
            if len(op_tokens) >= 2 and op_tokens[0].lower() == op_tokens[1].lower() and not imms:
                steps.append(_norm(0, 0))
            elif imms:
                imm = imms[-1]
                if imm == 0:
                    steps.append(_norm(1, 0))
                elif imm in (-1, 0xFFFFFFFF, 0xFFFFFFFFFFFFFFFF):
                    steps.append(_norm(-1, -1))
                else:
                    steps.append(_norm(1, imm))

    return steps


# ============================================================================
# 3. NIELSON-NIELSON-HANKIN (1999) + FX (Cosnard Ch. 4.2):
#    Galois Connection Soundness & Polymorphic Region-Effect Gate
# ============================================================================

@dataclass(frozen=True)
class RegionEffect:
    stage: str  # "MEASUREMENT" | "EVIDENCE" | "BELIEF_UPDATE" | "ACTION"
    reads: FrozenSet[str] = field(default_factory=frozenset)
    writes: FrozenSet[str] = field(default_factory=frozenset)
    masked_scratch: FrozenSet[str] = field(default_factory=frozenset)


class RegionEffectGate:
    """Static enforcement of measurement != evidence != belief update != action."""

    PROTECTED_REGIONS = {
        "MEASUREMENT": frozenset({"belief_state", "external_actuator"}),
        "EVIDENCE": frozenset({"belief_state", "external_actuator"}),
        "BELIEF_UPDATE": frozenset({"external_actuator"}),
        "ACTION": frozenset(),
    }

    @classmethod
    def verify_stage_isolation(cls, eff: RegionEffect) -> bool:
        observable_writes = eff.writes - eff.masked_scratch
        forbidden = cls.PROTECTED_REGIONS.get(eff.stage)
        if forbidden is None:
            raise ValueError(f"Unknown stage: {eff.stage}")
        return observable_writes.isdisjoint(forbidden)

    @staticmethod
    def can_parallelize_safely(e1: RegionEffect, e2: RegionEffect) -> bool:
        """FX non-interference theorem: observable read/write regions must not collide."""
        w1 = e1.writes - e1.masked_scratch
        w2 = e2.writes - e2.masked_scratch
        r1 = e1.reads - e1.masked_scratch
        r2 = e2.reads - e2.masked_scratch
        return w1.isdisjoint(w2) and w1.isdisjoint(r2) and w2.isdisjoint(r1)

    @staticmethod
    def verify_galois_gist_soundness(
        verbatim_support: Set[str],
        alpha_gist: Callable[[Set[str]], str],
        gamma_concretize: Callable[[str], Set[str]],
    ) -> bool:
        """Nielson Ch. 4 soundness condition: c <= gamma(alpha(c))."""
        gist_label = alpha_gist(verbatim_support)
        return verbatim_support.issubset(gamma_concretize(gist_label))


# ============================================================================
# 4. HROMKOVIČ (1997) + SHAPIRO (1983):
#    Yao Cut Communication Lower Bounds & Divide-and-Query Fault Localization
# ============================================================================

def gf2_rank(matrix: Sequence[Sequence[int]]) -> int:
    rows = [sum((1 << j) for j, val in enumerate(row) if (val & 1)) for row in matrix]
    basis: Dict[int, int] = {}
    rank = 0
    for row in rows:
        x = row
        while x:
            msb = x.bit_length() - 1
            if msb in basis:
                x ^= basis[msb]
            else:
                basis[msb] = x
                rank += 1
                break
    return rank


def yao_cut_lower_bound_bits(communication_matrix: Sequence[Sequence[int]]) -> int:
    """
    Hromkovic Ch. 2 (Thm. 2.2.2.7 Mehlhorn-Schmidt rankfix + Ex. 2.1.5.18):
    Deterministic communication complexity across a partition cut is lower-bounded
    by ceil(log2(Rank(M_f))) where Rank(M_f) = rank_Q(M_f) = rank_R(M_f) >= rank_GF2(M_f).
    """
    try:
        from desktop.zoe_hromkovic_cc_v1 import rank_q as _hrom_rank_q
    except ImportError:
        try:
            from zoe_hromkovic_cc_v1 import rank_q as _hrom_rank_q  # type: ignore[no-redef]
        except ImportError:
            _hrom_rank_q = None
    r = max(gf2_rank(communication_matrix), _hrom_rank_q(communication_matrix) if _hrom_rank_q else 0)
    return math.ceil(math.log2(r)) if r > 1 else r


@dataclass
class ComputationTreeNode:
    node_id: str
    claim: str
    children: List["ComputationTreeNode"] = field(default_factory=list)

    def weight(self) -> int:
        return 1 + sum(c.weight() for c in self.children)


def shapiro_divide_and_query(
    root: ComputationTreeNode,
    oracle_is_valid: Callable[[ComputationTreeNode], bool],
) -> Tuple[str, int]:
    """
    Ehud Shapiro (1982/1983) Ch. 2 Divide-and-Query diagnosis:
    Given a root whose computation fails the oracle, finds the exact minimal
    faulty node (invalid node whose children are all valid) in O(log N) queries.
    Returns (faulty_node_id, queries_used).
    """
    queries = 0

    def all_subnodes(node: ComputationTreeNode) -> List[ComputationTreeNode]:
        out = [node]
        for ch in node.children:
            out.extend(all_subnodes(ch))
        return out

    def prune_subtree(tree: ComputationTreeNode, target_id: str) -> Optional[ComputationTreeNode]:
        if tree.node_id == target_id:
            return None
        kept: List[ComputationTreeNode] = []
        for ch in tree.children:
            pruned = prune_subtree(ch, target_id)
            if pruned is not None:
                kept.append(pruned)
        return ComputationTreeNode(tree.node_id, tree.claim, kept)

    curr = root
    while True:
        w_total = curr.weight()
        if w_total <= 1 or not curr.children:
            return (curr.node_id, queries)
        candidates = [n for n in all_subnodes(curr) if n.node_id != curr.node_id]
        mid = min(candidates, key=lambda n: abs(2 * n.weight() - w_total))
        queries += 1
        if not oracle_is_valid(mid):
            curr = mid
        else:
            pruned = prune_subtree(curr, mid.node_id)
            assert pruned is not None
            curr = pruned


# ============================================================================
# 5. HALBWACHS (1993) + MATTERN (Cosnard Ch. 3.6) + CRC Ch. 18:
#    Accessible Volume Preimage Gate, Synchronous Safety Observer & Vector Cuts
# ============================================================================

def accessible_volume_bounds(top_k_probs: Sequence[float], tau: float) -> Tuple[int, int, float]:
    """
    Computes exact white-box Accessible Volume A_tau(p) bounds [A_min, A_max]
    and residual mass eps_k = max(0, 1 - sum(top_k_probs)) over truncated Top-K probs.
    """
    if tau <= 0.0:
        raise ValueError("tau must be positive")
    clean = [float(p) for p in top_k_probs if math.isfinite(float(p)) and float(p) > 0.0]
    mass = math.fsum(clean)
    if mass > 1.0 + 1e-12:
        clean = [p / mass for p in clean]
        mass = 1.0
    eps_k = max(0.0, 1.0 - mass)
    a_min = sum(1 for p in clean if p > tau)
    p_k = min(clean) if clean else 0.0
    if min(p_k, eps_k) <= tau + 1e-12:
        extra_max = 0
    else:
        extra_max = max(0, math.ceil(eps_k / tau - 1e-12) - 1)
    return (a_min, a_min + extra_max, eps_k)


class SynchronousSafetyObserver:
    """Halbwachs Lustre-style deterministic lockstep safety & assumption observer."""

    def __init__(self, max_residual_eps: float = 0.05):
        self.max_residual_eps = max_residual_eps
        self.tick_index = 0
        self.alarm_latched = False

    def step(
        self,
        top_k_probs: Sequence[float],
        tau: float,
        env_sensor_ok: bool,
        cross_family_agree: bool,
    ) -> Dict[str, object]:
        self.tick_index += 1
        a_min, a_max, eps_k = accessible_volume_bounds(top_k_probs, tau)
        if not env_sensor_ok:
            self.alarm_latched = True
            gate = "ABSTAIN"
        elif not cross_family_agree or eps_k > self.max_residual_eps or a_max >= 2:
            gate = "ASK" if env_sensor_ok else "ABSTAIN"
        else:
            gate = "ANSWER"
        return {
            "tick": self.tick_index,
            "gate": gate,
            "a_tau_bounds": [a_min, a_max],
            "residual_mass_eps_k": round(eps_k, 6),
            "alarm_latched": self.alarm_latched,
        }


class MatternVectorClock:
    """Mattern (1989) pp. 215-226 Vector Time & Consistent Global Snapshot Cut."""

    @staticmethod
    def tick(vec: Sequence[int], proc_idx: int) -> Tuple[int, ...]:
        out = list(vec)
        out[proc_idx] += 1
        return tuple(out)

    @staticmethod
    def merge_on_receive(local_vec: Sequence[int], msg_vec: Sequence[int], proc_idx: int) -> Tuple[int, ...]:
        merged = [max(a, b) for a, b in zip(local_vec, msg_vec)]
        merged[proc_idx] += 1
        return tuple(merged)

    @staticmethod
    def is_consistent_cut(cut_vectors: Sequence[Sequence[int]]) -> bool:
        """
        Mattern consistent-cut criterion:
        For all i, j: cut_vectors[i][i] >= cut_vectors[j][i].
        """
        n = len(cut_vectors)
        for i in range(n):
            for j in range(n):
                if cut_vectors[j][i] > cut_vectors[i][i]:
                    return False
        return True

    @staticmethod
    def cut_lattice_sup_inf(
        cut_a: Sequence[Sequence[int]], cut_b: Sequence[Sequence[int]]
    ) -> Tuple[Tuple[Tuple[int, ...], ...], Tuple[Tuple[int, ...], ...]]:
        """Mattern lattice theorem: sup and inf of two consistent cuts remain consistent."""
        sup_cut = tuple(
            tuple(max(va[k], vb[k]) for k in range(len(va))) for va, vb in zip(cut_a, cut_b)
        )
        inf_cut = tuple(
            tuple(min(va[k], vb[k]) for k in range(len(va))) for va, vb in zip(cut_a, cut_b)
        )
        return (sup_cut, inf_cut)

    @staticmethod
    def happens_before_o1(
        c_e: Sequence[int], proc_e: int, c_e_prime: Sequence[int]
    ) -> bool:
        """Mattern Thm. 11 (Cosnard p. 223): O(1) single-coordinate causality test for e != e'."""
        try:
            from desktop.zoe_cosnard_dist_v1 import vc_happens_before_o1 as _o1
        except ImportError:
            try:
                from zoe_cosnard_dist_v1 import vc_happens_before_o1 as _o1  # type: ignore[no-redef]
            except ImportError:
                _o1 = None
        if _o1 is not None:
            return bool(_o1(c_e, proc_e, c_e_prime, distinct_events=True))
        return c_e[proc_e] <= c_e_prime[proc_e]

    @staticmethod
    def global_time_sup(cut_vectors: Sequence[Sequence[int]]) -> Tuple[int, ...]:
        """Mattern Def. 5 (Cosnard p. 222): t_X = sup(C(c_1), ..., C(c_n))."""
        try:
            from desktop.zoe_cosnard_dist_v1 import cut_global_time as _sup
        except ImportError:
            try:
                from zoe_cosnard_dist_v1 import cut_global_time as _sup  # type: ignore[no-redef]
            except ImportError:
                _sup = None
        if _sup is not None:
            return tuple(_sup(cut_vectors))
        n = len(cut_vectors[0])
        return tuple(max(v[k] for v in cut_vectors) for k in range(n))


def emit_causal_sha384_receipt(
    cut_vectors: Sequence[Sequence[int]],
    observer_decision: Dict[str, object],
    folded_affine: Tuple[int, int, int],
) -> Dict[str, object]:
    if not MatternVectorClock.is_consistent_cut(cut_vectors):
        raise ValueError("Refusing to sign causally inconsistent cut!")
    payload = {
        "consistent_cut": [list(v) for v in cut_vectors],
        "observer": observer_decision,
        "semiring_fold": {
            "A_hex": hex(folded_affine[0]),
            "B_hex": hex(folded_affine[1]),
            "log_depth": folded_affine[2],
        },
    }
    canonical = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")
    digest = hashlib.sha384(canonical).hexdigest()
    return {"payload": payload, "sha384": digest}


# ============================================================================
# 6. BUILT-IN SELF-VERIFICATION SUITE (8 TESTS COVERING ALL 8 MONOGRAPHS)
# ============================================================================

class ZoeInverseSpineTests(unittest.TestCase):
    def test_01_zuse_ratio_scale_bseq_additivity(self) -> None:
        g1 = ZuseFlowgraphAnalyzer(
            ["s", "b1", "b2", "t"],
            [("s", "b1"), ("s", "b2"), ("b1", "t"), ("b2", "t")],
            "s",
            "t",
        )
        g2 = ZuseFlowgraphAnalyzer(
            ["s", "c1", "c2", "t"],
            [("s", "c1"), ("s", "c2"), ("c1", "t"), ("c2", "t")],
            "s",
            "t",
        )
        g_seq = ZuseFlowgraphAnalyzer.compose_bseq(g1, g2)
        self.assertEqual(g_seq.mcc_v2(), g1.mcc_v2() + g2.mcc_v2())
        self.assertNotEqual(g_seq.mcc_v(), g1.mcc_v() + g2.mcc_v())

    def test_02_zuse_unstructured_prime_detection(self) -> None:
        structured = ZuseFlowgraphAnalyzer(
            ["e", "l", "r", "x"],
            [("e", "l"), ("e", "r"), ("l", "x"), ("r", "x")],
            "e",
            "x",
        )
        unstructured = ZuseFlowgraphAnalyzer(
            ["e", "d1", "d2", "m1", "m2", "x"],
            [
                ("e", "d1"),
                ("e", "d2"),
                ("d1", "m1"),
                ("d1", "d2"),
                ("d2", "m1"),
                ("d2", "m2"),
                ("m1", "x"),
                ("m2", "x"),
            ],
            "e",
            "x",
        )
        self.assertEqual(structured.piwowarski_unstructured_violations(), 0)
        self.assertGreaterEqual(unstructured.piwowarski_unstructured_violations(), 1)
        primes = unstructured.extract_sese_regions_and_primes()
        self.assertTrue(any(p.is_irreducible_crux for p in primes))

    def test_03_leighton_log_depth_straight_line_fold(self) -> None:
        steps = [((3 * i + 5) | 1, 7 * i + 11) for i in range(64)]
        x0 = 0x1337CAFE
        seq_val = x0
        for a, b in steps:
            seq_val = (a * seq_val + b) % (1 << 64)
        a_tot, b_tot, depth = semiring_fold_straight_line(steps)
        folded_val = (a_tot * x0 + b_tot) % (1 << 64)
        self.assertEqual(depth, 6)
        self.assertEqual(folded_val, seq_val)

    def test_04_leighton_segmented_prefix_scan(self) -> None:
        vals = [0.6, 0.3, 0.08, 0.5, 0.25, 0.15, 0.9]
        heads = [True, False, False, True, False, False, True]
        out = segmented_prefix_scan(vals, heads)
        expected = [0.6, 0.9, 0.98, 0.5, 0.75, 0.90, 0.9]
        for got, exp in zip(out, expected):
            self.assertAlmostEqual(got, exp, places=9)

    def test_05_nielson_fx_region_effects_and_galois(self) -> None:
        tomography = RegionEffect(
            stage="MEASUREMENT",
            reads=frozenset({"qwen4_logprobs"}),
            writes=frozenset({"local_scratch"}),
            masked_scratch=frozenset({"local_scratch"}),
        )
        citation_audit = RegionEffect(
            stage="EVIDENCE",
            reads=frozenset({"qwen4_logprobs", "source_chunks"}),
            writes=frozenset({"audit_scratch"}),
            masked_scratch=frozenset({"audit_scratch"}),
        )
        illegal_probe = RegionEffect(
            stage="MEASUREMENT",
            reads=frozenset({"qwen4_logprobs"}),
            writes=frozenset({"belief_state"}),
        )
        self.assertTrue(RegionEffectGate.verify_stage_isolation(tomography))
        self.assertFalse(RegionEffectGate.verify_stage_isolation(illegal_probe))
        self.assertTrue(RegionEffectGate.can_parallelize_safely(tomography, citation_audit))
        self.assertTrue(
            RegionEffectGate.verify_galois_gist_soundness(
                {"overflow_add", "carry_wrap"},
                alpha_gist=lambda s: "ARITH_WRAP",
                gamma_concretize=lambda g: {"overflow_add", "carry_wrap", "sub_underflow"}
                if g == "ARITH_WRAP"
                else set(),
            )
        )

    def test_06_hromkovic_yao_cut_bound_and_shapiro_divide_and_query(self) -> None:
        eye8 = [[1 if i == j else 0 for j in range(8)] for i in range(8)]
        self.assertEqual(yao_cut_lower_bound_bits(eye8), 3)

        nodes: Dict[int, ComputationTreeNode] = {}
        for idx in range(31, 0, -1):
            children = [nodes[c] for c in (2 * idx, 2 * idx + 1) if c <= 31]
            nodes[idx] = ComputationTreeNode(f"n{idx}", f"step_{idx}", children)
        invalid_set = {"n11", "n5", "n2", "n1"}
        faulty, q_count = shapiro_divide_and_query(
            nodes[1], oracle_is_valid=lambda n: n.node_id not in invalid_set
        )
        self.assertEqual(faulty, "n11")
        self.assertLessEqual(q_count, 6)

    def test_07_halbwachs_synchronous_observer(self) -> None:
        obs = SynchronousSafetyObserver(max_residual_eps=0.03)
        r1 = obs.step([0.96, 0.015, 0.01, 0.005], tau=0.05, env_sensor_ok=True, cross_family_agree=True)
        self.assertEqual(r1["gate"], "ANSWER")
        self.assertEqual(r1["a_tau_bounds"], [1, 1])
        r2 = obs.step([0.49, 0.48, 0.01, 0.01], tau=0.05, env_sensor_ok=True, cross_family_agree=True)
        self.assertEqual(r2["gate"], "ASK")
        self.assertEqual(r2["a_tau_bounds"], [2, 2])

    def test_08_mattern_consistent_cut_and_sha384_receipt(self) -> None:
        c_valid = ((3, 1, 2), (2, 4, 1), (1, 2, 3))
        c_orphan_msg = ((1, 0, 0), (2, 1, 0), (0, 0, 1))
        self.assertTrue(MatternVectorClock.is_consistent_cut(c_valid))
        self.assertFalse(MatternVectorClock.is_consistent_cut(c_orphan_msg))
        c_valid_2 = ((4, 2, 2), (2, 3, 2), (2, 2, 4))
        sup_c, inf_c = MatternVectorClock.cut_lattice_sup_inf(c_valid, c_valid_2)
        self.assertTrue(MatternVectorClock.is_consistent_cut(sup_c))
        self.assertTrue(MatternVectorClock.is_consistent_cut(inf_c))
        obs = SynchronousSafetyObserver().step([0.97, 0.01, 0.01], 0.05, True, True)
        receipt = emit_causal_sha384_receipt(c_valid, obs, (5, 11, 6))
        self.assertEqual(len(str(receipt["sha384"])), 96)


# ============================================================================
# 7. ENVIRONMENT AUTO-DETECTION & ANTIGRAVITY CLI (`agy`) MISSION HANDOFF
# ============================================================================

def detect_environment() -> Dict[str, object]:
    home = Path.home()
    zoe_candidates = [home / "research" / "Zoe", Path.cwd() / "Zoe"]
    ablation_candidates = [
        home / "ablation",
        home / "research" / "ablation",
        Path.cwd() / "ablation",
    ]
    zoe_root = next((p for p in zoe_candidates if p.is_dir()), None)
    ablation_root = next((p for p in ablation_candidates if p.is_dir()), None)
    agy_bin = shutil.which("agy")

    qwen4_live = False
    qwen4_models: List[str] = []
    try:
        req = urllib.request.Request(
            "http://127.0.0.1:8088/v1/models",
            headers={"Accept": "application/json"},
        )
        with urllib.request.urlopen(req, timeout=1.5) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            qwen4_models = [m.get("id", "") for m in data.get("data", [])]
            qwen4_live = True
    except (urllib.error.URLError, TimeoutError, OSError, ValueError):
        qwen4_live = False

    return {
        "zoe_root": str(zoe_root) if zoe_root else None,
        "ablation_root": str(ablation_root) if ablation_root else None,
        "agy_path": agy_bin,
        "qwen4_8088_live": qwen4_live,
        "qwen4_models": qwen4_models,
    }


def build_agy_mission_markdown(env: Dict[str, object], installed_spine_path: Path) -> str:
    zoe_dir = env["zoe_root"] or str(Path.home() / "research" / "Zoe")
    ablation_dir = env["ablation_root"] or str(Path.home() / "ablation")
    return f"""# Antigravity CLI (`agy`) Execution Spec: Zoe + ABL∀TION Inverse-Reasoning Spine (`v1`)

## Detected Environment Grounding
- **Zoe Repository**: `{zoe_dir}`
- **ABL∀TION + GEM Repository**: `{ablation_dir}`
- **Verified Phase-1 Mathematical Spine**: `{installed_spine_path}` (`8/8` unit tests passing)
- **Local `:8088` White-Box Endpoint (`zoe-qwen4.service`)**: `http://127.0.0.1:8088/v1` (live detected: `{env["qwen4_8088_live"]}`)

## Guardrails (Non-Negotiable)
1. Preserve all existing passing tests in `{zoe_dir}/tests/` and `{ablation_dir}/tests/` (`test_fuzzy_trace_v26.py`, `test_cli.py`, etc.).
2. In `{ablation_dir}/README.md`, NEVER remove or alter the `## Capabilities` section (keep all 11 collapsible drawers 100% intact) and use exact `ABL∀TION` / `ABL∀TION + GEM` naming.
3. Keep `:8088` requests trace-free (`chat_template_kwargs={{"enable_thinking": False}}`, `top_logprobs=16`, `120s` timeout).

## Unified 3-Phase Execution Plan for `agy`

### Phase 1: Zero-Token Prime-CFG & Semiring Pre-Compression in `zoe-partition`
- Import `ZuseFlowgraphAnalyzer` and `semiring_fold_straight_line` from `{installed_spine_path}` into the `zoe-partition` preprocessing path (`PartitionedAgentWrapper`).
- Before constructing crux prompts for `:8088` (`qwen4-35b-a3b`) or escalated verifiers:
  1. Decompose each function CFG into 1-entry/1-exit Zuse primes (`extract_sese_regions_and_primes`) and compute additive ratio-scale `MCC-V2` + `piwowarski_unstructured_violations`.
  2. Fold deterministic straight-line basic-block chains in logarithmic depth (`semiring_fold_straight_line`) and auto-collapse structured low-complexity primes (`is_irreducible_crux == False`) locally at `$0` token cost.
  3. Record `yao_cut_lower_bound_bits` alongside Edmonds-Karp min-cut weights in the benchmark telemetry JSON.
- Re-run the 30-task `qwen4-partition-benchmark` harness and emit an updated SHA-384 Merkle receipt comparing net token usage against the `1,217`-token baseline.

### Phase 2: Galois/Region-Effect Gate, `Divide-and-Query` Referee, & Causal Vector Cuts in `Zoe`
- Integrate `RegionEffectGate`, `shapiro_divide_and_query`, `SynchronousSafetyObserver`, and `MatternVectorClock` into `{zoe_dir}/desktop/zoe_fuzzy_trace_v26.py`:
  1. Enforce `RegionEffectGate.verify_stage_isolation` across `MEASUREMENT` (`top_logprobs=16`), `EVIDENCE` (`EQ-16` counterfactual citation-collapse), `BELIEF_UPDATE`, and `ACTION`, and verify `can_parallelize_safely` across `EQ-15` Parallel Gist + Verbatim drawers.
  2. When `THM-15` cross-family referee (`qwen4-35b-a3b` vs `smollm2-135m`) detects divergence on a multi-step derivation tree, invoke `shapiro_divide_and_query` to localize the exact faulty node in `ceil(log2(N))` referee checks instead of re-running the full trace.
  3. Attach `MatternVectorClock` consistent-cut timestamps and `SynchronousSafetyObserver` (`ANSWER / ASK / ABSTAIN`) status into the `/api/fuzzy-trace/evaluate` SHA-384 receipt.
- Add pytest coverage (`tests/test_inverse_spine_v1.py`) and verify 100% of existing + new tests pass.

### Phase 3: `ABL∀TION` Multi-ISA Synthetic Inverse-Training Trace Generator
- Create `{zoe_dir}/tools/generate_ablation_inverse_traces_v1.py` pairing `ABL∀TION`'s deterministic static analyzers with `ZuseFlowgraphAnalyzer`:
  - Takes compiled test binaries across target ISAs, lifts each function's CFG and deterministic analyzer invariants via `ABL∀TION`, decomposes into Zuse primes, and writes verified JSONL records `{{prime_cfg, semiring_summary, a_tau_target, ground_truth_invariant, sha384}}` into `{zoe_dir}/evidence/ablation-inverse-corpus/` for zero-training local episodic crux lookup and future single-GPU QLoRA/GRPO post-training.
"""


def main() -> int:
    suite = unittest.defaultTestLoader.loadTestsFromTestCase(ZoeInverseSpineTests)
    buf_stream = open(os.devnull, "w", encoding="utf-8")
    try:
        result = unittest.TextTestRunner(stream=buf_stream, verbosity=0).run(suite)
    finally:
        buf_stream.close()

    if not result.wasSuccessful():
        sys.stderr.write(f"[FAIL] Verification suite failed: {result.failures} {result.errors}\n")
        return 1

    env = detect_environment()
    src_self = Path(__file__).resolve()

    if env["zoe_root"]:
        stage_dir = Path(str(env["zoe_root"])) / "desktop"
        mission_path = Path(str(env["zoe_root"])) / "ZOE_INVERSE_SPINE_AGY_TASK_v1.md"
    else:
        stage_dir = Path.cwd() / "zoe_inverse_stage_v1"
        stage_dir.mkdir(parents=True, exist_ok=True)
        mission_path = stage_dir / "ZOE_INVERSE_SPINE_AGY_TASK_v1.md"

    installed_spine = stage_dir / "zoe_inverse_spine_v1.py"
    if src_self != installed_spine:
        shutil.copyfile(src_self, installed_spine)

    mission_md = build_agy_mission_markdown(env, installed_spine)
    mission_path.write_text(mission_md, encoding="utf-8")

    sample_obs = SynchronousSafetyObserver().step([0.975, 0.01, 0.005], 0.05, True, True)
    sample_fold = semiring_fold_straight_line([((3 * i + 5) | 1, 7 * i + 11) for i in range(64)])
    receipt = emit_causal_sha384_receipt(
        ((3, 1, 2), (2, 4, 1), (1, 2, 3)), sample_obs, sample_fold
    )

    summary = {
        "status": "VERIFIED_AND_STAGED",
        "unit_tests_passed": f"{result.testsRun}/{result.testsRun}",
        "detected_environment": env,
        "staged_spine_module": str(installed_spine),
        "staged_agy_mission": str(mission_path),
        "sample_sha384_receipt": receipt["sha384"],
    }
    print(json.dumps(summary, indent=2))

    if os.environ.get("ZOE_LAUNCH_AGY") == "1" and env["agy_path"]:
        workdir = str(env["zoe_root"]) if env["zoe_root"] else str(stage_dir)
        print(f"\n[AGY] Dispatching mission {mission_path} to {env['agy_path']} in {workdir}...")
        proc = subprocess.run([str(env["agy_path"]), str(mission_path)], cwd=workdir, check=False)
        return proc.returncode

    return 0


if __name__ == "__main__":
    raise SystemExit(main())