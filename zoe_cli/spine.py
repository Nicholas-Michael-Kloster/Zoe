"""8-Book Inverse-Reasoning Spine for `zoe_cli` (`zoe spine`).

Self-contained zero-dependency pure-stdlib implementation bundling:
  1. Zuse (1991): Ratio-scale MCC-V2, dominators/postdominators, Fenton-Whitty SESE primes,
                  and Piwowarski range-overlap unstructuredness.
  2. Leighton (1992): O(log N) semiring straight-line affine folding, segmented prefix scan,
                      and disassembly affine instruction extraction.
  3. Nielson-Nielson-Hankin (1999) + FX (Cosnard Ch. 4.2): Region-effect isolation & Galois soundness.
  4. Hromkovic (1997): Exact GF(2) / Q rank Yao cut communication lower bound.
  5. Shapiro (1983): O(log N) Divide-and-Query derivation fault localization.
  6. Halbwachs (1993): Strict p > tau Top-K Pigeonhole bounds & SynchronousSafetyObserver.
  7. Mattern (1989 / Cosnard Ch. 3.6): MatternVectorClock consistent global snapshot cuts & SHA-384 receipts.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from fractions import Fraction
import hashlib
import json
import math
import re
from typing import Any, Callable, Dict, FrozenSet, List, Mapping, Optional, Sequence, Set, Tuple

from . import CONSTITUTIONAL_INVARIANTS


# ---------------------------------------------------------------------------
# 1. Zuse (1991): Ratio-Scale MCC-V2 & Fenton-Whitty Prime Subgraphs
# ---------------------------------------------------------------------------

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
    """Horst Zuse's flowgraph measurement & Fenton-Whitty prime decomposition."""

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
                new_dom = {n} if not preds else ({n} | set.intersection(*(dom[p] for p in preds)))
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
        dom = self.dominators()
        pdom = self.postdominators()
        candidates: List[Tuple[int, str, str, Set[str]]] = []
        for e in self.nodes:
            for x in self.nodes:
                if e == x or x not in pdom[e] or e not in dom[x]:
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
            primes.append(
                PrimeSubgraph(
                    entry=e,
                    exit_node=x,
                    nodes=sub_nodes,
                    edges=sub_edges,
                    mcc_v2=mcc2,
                    unstructured_violations=violations,
                    is_irreducible_crux=(violations > 0 or mcc2 >= 3),
                )
            )
            covered_pairs.add((e, x))
        return primes


# ---------------------------------------------------------------------------
# 2. Leighton (1992): Log-Depth Semiring Folding & Disassembly Affine Steps
# ---------------------------------------------------------------------------

def segmented_prefix_scan(
    values: Sequence[float],
    segment_heads: Sequence[bool],
    op: Callable[[float, float], float] = lambda a, b: a + b,
) -> List[float]:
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
    """Collapse N straight-line affine steps x_t = (a_t * x_{t-1} + b_t) mod M in ceil(log2 N) passes."""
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
_REG_TOKEN_RE = re.compile(
    r"%?\b(?:[er]?[abcd]x|[er]?(?:si|di|bp|sp)|r\d+[dwb]?|[wx]\d+|a\d+|t\d+|s\d+)\b",
    re.IGNORECASE,
)


def extract_disasm_affine_steps(
    disasm_text: str,
    modulus: Optional[int] = (1 << 64),
) -> List[Tuple[int, int]]:
    """Extract real assembly affine steps (a_t, b_t) from add/sub/shl/imul/lea/xor instructions."""
    steps: List[Tuple[int, int]] = []

    def _norm(a: int, b: int) -> Tuple[int, int]:
        return (a % modulus, b % modulus) if modulus is not None else (a, b)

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

        if mnem in {"inc", "incq", "incl"}:
            steps.append(_norm(1, 1))
            continue
        if mnem in {"dec", "decq", "decl"}:
            steps.append(_norm(1, -1))
            continue
        if mnem in {"lea", "leaq", "leal"} and "[" in ops and "]" in ops:
            inner = ops[ops.index("[") + 1 : ops.rindex("]")]
            scale_m = _LEA_SCALE_RE.search(inner)
            scale = int(scale_m.group(1)) if scale_m else 0
            regs = _REG_TOKEN_RE.findall(inner)
            a_val = ((1 + scale) if len(regs) >= 2 else scale) if scale > 0 else len(regs)
            disp = sum((-int(lit, 0) if sgn == "-" else int(lit, 0)) for sgn, lit in _LEA_DISP_RE.findall(inner))
            steps.append(_norm(a_val, disp))
            continue

        op_tokens = [o.strip() for o in ops.split(",") if o.strip()]
        imms = [
            int(m.group(1), 0)
            for tok in op_tokens
            if not tok.startswith("[")
            for m in [_IMM_TOKEN_RE.fullmatch(tok)]
            if m
        ]
        if mnem in {"add", "addi", "addq", "addl"} and imms:
            steps.append(_norm(1, imms[-1]))
        elif mnem in {"sub", "subi", "subq", "subl"} and imms:
            steps.append(_norm(1, -imms[-1]))
        elif mnem in {"shl", "sal", "shlq", "shll", "sll", "slli", "lsl"}:
            shift = imms[-1] if imms else 1
            if 0 <= shift < 128:
                steps.append(_norm(1 << shift, 0))
        elif mnem in {"imul", "imull", "imulq", "mul"} and imms:
            steps.append(_norm(imms[-1], 0))
        elif mnem in {"xor", "xori", "xorq", "xorl"}:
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


# ---------------------------------------------------------------------------
# 3. Nielson-Nielson-Hankin (1999) + FX Region-Effect Gate
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class RegionEffect:
    stage: str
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
        gist_label = alpha_gist(verbatim_support)
        return verbatim_support.issubset(gamma_concretize(gist_label))


# ---------------------------------------------------------------------------
# 4. Hromkovic (1997) + Shapiro (1983): Yao Cut & Divide-and-Query
# ---------------------------------------------------------------------------

def gf2_rank(matrix: Sequence[Sequence[int]]) -> int:
    rows = [sum((1 << j) for j, val in enumerate(row) if (int(val) & 1)) for row in matrix]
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


def rank_q(matrix: Sequence[Sequence[int]]) -> int:
    """Exact rank over Q via Fraction Gaussian elimination."""
    if not matrix or not matrix[0]:
        return 0
    rows = [[Fraction(int(v)) for v in r] for r in matrix]
    m = len(rows)
    n = len(rows[0])
    r = 0
    for col in range(n):
        pivot = next((i for i in range(r, m) if rows[i][col] != 0), None)
        if pivot is None:
            continue
        rows[r], rows[pivot] = rows[pivot], rows[r]
        pv = rows[r][col]
        rows[r] = [x / pv for x in rows[r]]
        for i in range(m):
            if i != r and rows[i][col] != 0:
                factor = rows[i][col]
                rows[i] = [rows[i][j] - factor * rows[r][j] for j in range(n)]
        r += 1
        if r == m:
            break
    return r


def yao_cut_lower_bound_bits(communication_matrix: Sequence[Sequence[int]]) -> int:
    """Hromkovic Ch. 2 deterministic communication lower bound ceil(log2 Rank(M_f))."""
    r = max(gf2_rank(communication_matrix), rank_q(communication_matrix))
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
    """Ehud Shapiro Ch. 2 Divide-and-Query diagnosis in O(log N) oracle probes."""
    queries = 0

    def all_subnodes(node: ComputationTreeNode) -> List[ComputationTreeNode]:
        out = [node]
        for ch in node.children:
            out.extend(all_subnodes(ch))
        return out

    def prune_subtree(tree: ComputationTreeNode, target_id: str) -> Optional[ComputationTreeNode]:
        if tree.node_id == target_id:
            return None
        kept = [p for ch in tree.children for p in [prune_subtree(ch, target_id)] if p is not None]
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


# ---------------------------------------------------------------------------
# 5. Halbwachs (1993) + Mattern (1989): Safety Observer & Vector Clock Cuts
# ---------------------------------------------------------------------------

def accessible_volume_bounds(top_k_probs: Sequence[float], tau: float) -> Tuple[int, int, float]:
    """Exact strict p > tau Accessible Volume bounds [A_min, A_max] with Top-K Pigeonhole ceiling."""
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
            gate = "ASK"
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
    """Mattern (1989) Vector Time & Consistent Global Snapshot Cut."""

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
        sup_cut = tuple(
            tuple(max(va[k], vb[k]) for k in range(len(va))) for va, vb in zip(cut_a, cut_b)
        )
        inf_cut = tuple(
            tuple(min(va[k], vb[k]) for k in range(len(va))) for va, vb in zip(cut_a, cut_b)
        )
        return (sup_cut, inf_cut)

    @staticmethod
    def happens_before_o1(c_e: Sequence[int], proc_e: int, c_e_prime: Sequence[int]) -> bool:
        return c_e[proc_e] <= c_e_prime[proc_e]

    @staticmethod
    def global_time_sup(cut_vectors: Sequence[Sequence[int]]) -> Tuple[int, ...]:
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


# ---------------------------------------------------------------------------
# 6. High-Level CLI Analysis & Demo (`zoe spine`)
# ---------------------------------------------------------------------------

def analyze_cfg_with_spine(cfg_doc: Mapping[str, Any]) -> dict[str, Any]:
    """Run Zuse prime-CFG analysis, Leighton semiring fold, Yao lower bound, Observer & Mattern receipt."""
    raw_edges = cfg_doc.get("edges") or cfg_doc.get("cfg_edges") or []
    edges: List[Tuple[str, str]] = [
        (str(e[0]), str(e[1])) for e in raw_edges if isinstance(e, (list, tuple)) and len(e) >= 2
    ]
    raw_nodes = cfg_doc.get("nodes")
    if isinstance(raw_nodes, Sequence) and not isinstance(raw_nodes, (str, bytes)) and raw_nodes:
        nodes = [str(n) for n in raw_nodes]
    else:
        nodes = list(dict.fromkeys([n for pair in edges for n in pair]))
    if not nodes:
        nodes = ["entry", "exit"]
        edges = [("entry", "exit")]

    entry = str(cfg_doc.get("entry") or cfg_doc.get("entry_block") or nodes[0])
    exit_node = str(cfg_doc.get("exit_node") or cfg_doc.get("sink_block") or nodes[-1])

    zuse = ZuseFlowgraphAnalyzer(nodes, edges, entry, exit_node)
    primes = zuse.extract_sese_regions_and_primes()

    disasm_text = str(cfg_doc.get("disasm") or "")
    raw_steps = cfg_doc.get("affine_steps")
    if isinstance(raw_steps, Sequence) and not isinstance(raw_steps, (str, bytes)) and raw_steps:
        affine_steps = [(int(pair[0]), int(pair[1])) for pair in raw_steps if len(pair) >= 2]
    elif disasm_text:
        affine_steps = extract_disasm_affine_steps(disasm_text)
    else:
        affine_steps = [(3, 7), (5, 11), (9, 13), (17, 19)]
    folded = semiring_fold_straight_line(affine_steps or [(1, 0)])

    idx_map = {n: i for i, n in enumerate(zuse.nodes)}
    adj_mat = [[0] * len(zuse.nodes) for _ in zuse.nodes]
    for u, v in zuse.edges:
        adj_mat[idx_map[u]][idx_map[v]] = 1
    yao_bits = yao_cut_lower_bound_bits(adj_mat)

    top_probs = [float(x) for x in (cfg_doc.get("top_k_probs") or [0.92, 0.04, 0.02, 0.01])]
    tau = float(cfg_doc.get("tau", 0.16))
    observer = SynchronousSafetyObserver().step(
        top_probs,
        tau=tau,
        env_sensor_ok=bool(cfg_doc.get("env_sensor_ok", True)),
        cross_family_agree=bool(cfg_doc.get("cross_family_agree", True)),
    )

    raw_cut = cfg_doc.get("vector_cut") or ((3, 1, 2), (2, 4, 1), (1, 2, 3))
    cut_vecs = tuple(tuple(int(v) for v in row) for row in raw_cut)
    cut_valid = MatternVectorClock.is_consistent_cut(cut_vecs)
    receipt = emit_causal_sha384_receipt(cut_vecs, observer, folded) if cut_valid else None

    return {
        "contract": "zoe-inverse-spine-cli/v1",
        "mode": "cfg_analysis",
        "zuse_flowgraph": {
            "node_count": len(zuse.nodes),
            "edge_count": len(zuse.edges),
            "entry": entry,
            "exit_node": exit_node,
            "mcc_v": zuse.mcc_v(),
            "mcc_v2": zuse.mcc_v2(),
            "piwowarski_unstructured_violations": zuse.piwowarski_unstructured_violations(),
            "prime_count": len(primes),
            "irreducible_crux_count": sum(1 for p in primes if p.is_irreducible_crux),
            "primes": [
                {
                    "entry": p.entry,
                    "exit_node": p.exit_node,
                    "nodes": list(p.nodes),
                    "mcc_v2": p.mcc_v2,
                    "unstructured_violations": p.unstructured_violations,
                    "is_irreducible_crux": p.is_irreducible_crux,
                }
                for p in primes
            ],
        },
        "leighton_semiring_fold": {
            "step_count": len(affine_steps),
            "A_hex": hex(folded[0]),
            "B_hex": hex(folded[1]),
            "log_depth": folded[2],
        },
        "hromkovic_yao_cut_lower_bound_bits": yao_bits,
        "halbwachs_synchronous_observer": observer,
        "mattern_vector_clock": {
            "cut_vectors": [list(v) for v in cut_vecs],
            "consistent_cut_valid": cut_valid,
            "global_time_sup": list(MatternVectorClock.global_time_sup(cut_vecs)),
        },
        "receipt_sha384": str(receipt["sha384"]) if receipt else None,
        "invariants": dict(CONSTITUTIONAL_INVARIANTS),
    }


def run_spine_demo() -> dict[str, Any]:
    """Run built-in 8-Book Inverse Spine verification demo and return full telemetry."""
    demo_cfg = {
        "nodes": ["entry", "hdr_check", "branch_a", "branch_b", "merge", "sink"],
        "edges": [
            ("entry", "hdr_check"),
            ("hdr_check", "branch_a"),
            ("hdr_check", "branch_b"),
            ("branch_a", "merge"),
            ("branch_b", "merge"),
            ("merge", "sink"),
        ],
        "entry": "entry",
        "exit_node": "sink",
        "disasm": "0x401000: add rax, 0x10\n0x401004: shl rax, 2\n0x401008: sub rax, 4\n0x40100c: lea rax, [rax*2 + 8]",
        "top_k_probs": [0.89, 0.05, 0.03, 0.01],
        "tau": 0.16,
    }
    base = analyze_cfg_with_spine(demo_cfg)

    # Shapiro Divide-and-Query on a 15-node binary derivation tree with fault at n6
    tree_nodes: Dict[int, ComputationTreeNode] = {}
    for idx in range(15, 0, -1):
        children = [tree_nodes[c] for c in (2 * idx, 2 * idx + 1) if c <= 15]
        tree_nodes[idx] = ComputationTreeNode(f"n{idx}", f"step_{idx}", children)
    fault_ancestors = {"n6", "n3", "n1"}
    faulty_node, queries_used = shapiro_divide_and_query(
        tree_nodes[1], oracle_is_valid=lambda n: n.node_id not in fault_ancestors
    )

    meas = RegionEffect(
        stage="MEASUREMENT",
        reads=frozenset({"top_logprobs"}),
        writes=frozenset({"meas_scratch"}),
        masked_scratch=frozenset({"meas_scratch"}),
    )
    evid = RegionEffect(
        stage="EVIDENCE",
        reads=frozenset({"top_logprobs", "cfg_slice"}),
        writes=frozenset({"evid_scratch"}),
        masked_scratch=frozenset({"evid_scratch"}),
    )
    region_ok = RegionEffectGate.verify_stage_isolation(meas) and RegionEffectGate.can_parallelize_safely(meas, evid)

    base["mode"] = "demo"
    base["shapiro_divide_and_query"] = {
        "tree_nodes": 15,
        "faulty_node_id": faulty_node,
        "queries_used": queries_used,
    }
    base["nielson_fx_region_effects"] = {
        "measurement_stage_isolated": RegionEffectGate.verify_stage_isolation(meas),
        "parallel_measurement_evidence_safe": RegionEffectGate.can_parallelize_safely(meas, evid),
    }
    base["all_checks_passed"] = bool(
        base["zuse_flowgraph"]["mcc_v2"] == 1
        and base["zuse_flowgraph"]["mcc_v"] == 2
        and base["leighton_semiring_fold"]["step_count"] == 4
        and base["leighton_semiring_fold"]["log_depth"] == 2
        and faulty_node == "n6"
        and queries_used <= 4
        and region_ok
        and base["mattern_vector_clock"]["consistent_cut_valid"]
        and base["receipt_sha384"] is not None
    )
    return base
