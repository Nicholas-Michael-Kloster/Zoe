"""
Original mathematical work, code, and explorations by:
Zoe Ruth Kloster + Nicholas Michael Kloster + Helen Ruth Horkan + Claude.
Standard historical theorem citations (Cook 1971, Levin 1973, Tarjan 1972)
are preserved accurately.

The sharp P vs. NP-complete boundary in Boolean Satisfiability:
  - 2-SAT in P via implication graph + Tarjan's linear-time SCC algorithm (1972)
  - 3-SAT verifier in O(m) vs. DPLL and bounded brute-force solvers
  - Pigeonhole Principle (PHP) 3-CNF generator for hard UNSAT benchmarks
"""

from __future__ import annotations

from dataclasses import dataclass
from itertools import product

from p_vs_np.symmetry_and_classes import StepCounter


@dataclass(frozen=True)
class CNF:
    """Conjunctive Normal Form Boolean formula over variables 1..num_vars."""

    num_vars: int
    clauses: tuple[tuple[int, ...], ...]

    def __post_init__(self) -> None:
        if self.num_vars < 0:
            raise ValueError("num_vars must be non-negative.")
        for clause in self.clauses:
            for lit in clause:
                if lit == 0:
                    raise ValueError("DIMACS literals must be non-zero.")
                if abs(lit) > self.num_vars:
                    raise ValueError(
                        f"Literal {lit} exceeds num_vars={self.num_vars}."
                    )


def verify_cnf_assignment(
    cnf: CNF,
    assignment: dict[int, bool],
    counter: StepCounter | None = None,
) -> bool:
    """Deterministic O(total_literals) polynomial-time verifier for CNF SAT."""
    ctr = counter if counter is not None else StepCounter()
    for var in range(1, cnf.num_vars + 1):
        ctr.increment(1)
        if var not in assignment:
            return False

    for clause in cnf.clauses:
        ctr.increment(1)
        satisfied = False
        for lit in clause:
            ctr.increment(1)
            val = assignment[abs(lit)]
            if (lit > 0 and val) or (lit < 0 and not val):
                satisfied = True
                break
        if not satisfied:
            return False
    return True


def _lit_to_node(lit: int) -> int:
    """Map literal +-v (v >= 1) to node index 0 .. 2*n - 1."""
    v = abs(lit) - 1
    return 2 * v if lit > 0 else 2 * v + 1


def _neg_node(node: int) -> int:
    return node ^ 1


def solve_2sat_scc(
    cnf: CNF,
    counter: StepCounter | None = None,
) -> dict[int, bool] | None:
    """Solve 2-SAT in linear O(V + E) time using Tarjan's SCC algorithm.

    Raises ValueError if any clause contains more than 2 literals.
    """
    ctr = counter if counter is not None else StepCounter()
    n = cnf.num_vars
    num_nodes = 2 * n
    adj: list[list[int]] = [[] for _ in range(num_nodes)]

    for clause in cnf.clauses:
        ctr.increment(1)
        if len(clause) > 2:
            raise ValueError(
                f"solve_2sat_scc requires clauses of length <= 2, got {len(clause)}."
            )
        if len(clause) == 0:
            return None
        if len(clause) == 1:
            a = clause[0]
            b = clause[0]
        else:
            a, b = clause[0], clause[1]

        na = _lit_to_node(-a)
        nb = _lit_to_node(-b)
        pa = _lit_to_node(a)
        pb = _lit_to_node(b)
        adj[na].append(pb)
        adj[nb].append(pa)
        ctr.increment(2)

    if n == 0:
        return {}

    # Iterative Tarjan's Strongly Connected Components (1972)
    index_counter = 0
    indices = [-1] * num_nodes
    lowlink = [0] * num_nodes
    on_stack = [False] * num_nodes
    stack: list[int] = []
    scc_id = [-1] * num_nodes
    scc_count = 0

    for start in range(num_nodes):
        if indices[start] != -1:
            continue
        call_stack: list[tuple[int, int]] = [(start, 0)]
        indices[start] = index_counter
        lowlink[start] = index_counter
        index_counter += 1
        stack.append(start)
        on_stack[start] = True
        ctr.increment(1)

        while call_stack:
            v, edge_idx = call_stack[-1]
            neighbors = adj[v]
            if edge_idx < len(neighbors):
                call_stack[-1] = (v, edge_idx + 1)
                w = neighbors[edge_idx]
                ctr.increment(1)
                if indices[w] == -1:
                    indices[w] = index_counter
                    lowlink[w] = index_counter
                    index_counter += 1
                    stack.append(w)
                    on_stack[w] = True
                    call_stack.append((w, 0))
                elif on_stack[w]:
                    if indices[w] < lowlink[v]:
                        lowlink[v] = indices[w]
            else:
                call_stack.pop()
                if call_stack:
                    parent = call_stack[-1][0]
                    if lowlink[v] < lowlink[parent]:
                        lowlink[parent] = lowlink[v]
                if lowlink[v] == indices[v]:
                    while True:
                        node = stack.pop()
                        on_stack[node] = False
                        scc_id[node] = scc_count
                        ctr.increment(1)
                        if node == v:
                            break
                    scc_count += 1

    # Tarjan assigns SCC IDs in reverse topological order (sink SCC gets 0).
    # Therefore, if scc_id[+x] < scc_id[-x], +x is downstream from -x,
    # so choosing x = True prevents reaching -x from +x.
    assignment: dict[int, bool] = {}
    for var in range(1, n + 1):
        ctr.increment(1)
        pos_node = _lit_to_node(var)
        neg_node = _lit_to_node(-var)
        if scc_id[pos_node] == scc_id[neg_node]:
            return None
        assignment[var] = scc_id[pos_node] < scc_id[neg_node]
    return assignment


def solve_3sat_bruteforce(
    cnf: CNF,
    counter: StepCounter | None = None,
    max_vars: int = 18,
) -> dict[int, bool] | None:
    """Deterministic exhaustive truth-table solver for small CNF instances."""
    if cnf.num_vars > max_vars:
        raise ValueError(
            f"Refusing brute-force search on {cnf.num_vars} vars (> max_vars={max_vars})."
        )
    ctr = counter if counter is not None else StepCounter()
    for bits in product((False, True), repeat=cnf.num_vars):
        assignment = {idx + 1: bit for idx, bit in enumerate(bits)}
        if verify_cnf_assignment(cnf, assignment, ctr):
            return assignment
    return None


def _simplify_clauses(
    clauses: list[tuple[int, ...]],
    lit: int,
    counter: StepCounter,
) -> list[tuple[int, ...]] | None:
    """Condition clauses on lit == True; return None if an empty clause arises."""
    new_clauses: list[tuple[int, ...]] = []
    neg = -lit
    for clause in clauses:
        counter.increment(1)
        if lit in clause:
            continue
        reduced = tuple(x for x in clause if x != neg)
        if not reduced:
            return None
        new_clauses.append(reduced)
    return new_clauses


def solve_3sat_dpll(
    cnf: CNF,
    counter: StepCounter | None = None,
) -> dict[int, bool] | None:
    """Deterministic DPLL SAT solver with unit propagation & pure-literal rule."""
    ctr = counter if counter is not None else StepCounter()

    # Check empty clauses immediately
    for clause in cnf.clauses:
        if len(clause) == 0:
            ctr.increment(1)
            return None

    def _dpll(
        clauses: list[tuple[int, ...]],
        assign: dict[int, bool],
    ) -> dict[int, bool] | None:
        ctr.increment(1)
        cur_clauses = clauses
        cur_assign = dict(assign)

        # 1. Unit propagation loop
        changed = True
        while changed:
            changed = False
            if not cur_clauses:
                for v in range(1, cnf.num_vars + 1):
                    cur_assign.setdefault(v, False)
                return cur_assign
            for clause in cur_clauses:
                if len(clause) == 1:
                    unit_lit = clause[0]
                    var = abs(unit_lit)
                    val = unit_lit > 0
                    if var in cur_assign:
                        if cur_assign[var] != val:
                            return None
                        continue
                    cur_assign[var] = val
                    simplified = _simplify_clauses(cur_clauses, unit_lit, ctr)
                    if simplified is None:
                        return None
                    cur_clauses = simplified
                    changed = True
                    break

        if not cur_clauses:
            for v in range(1, cnf.num_vars + 1):
                cur_assign.setdefault(v, False)
            return cur_assign

        # 2. Pure literal elimination
        seen_lits: set[int] = set()
        for clause in cur_clauses:
            for lit in clause:
                seen_lits.add(lit)
                ctr.increment(1)

        pure_lits = [lit for lit in sorted(seen_lits) if -lit not in seen_lits]
        if pure_lits:
            for lit in pure_lits:
                var = abs(lit)
                if var not in cur_assign:
                    cur_assign[var] = lit > 0
                    simplified = _simplify_clauses(cur_clauses, lit, ctr)
                    if simplified is None:
                        return None
                    cur_clauses = simplified
            return _dpll(cur_clauses, cur_assign)

        # 3. Deterministic branch on smallest unassigned variable appearing in clauses
        branch_var = min(abs(lit) for clause in cur_clauses for lit in clause)
        for val in (True, False):
            lit = branch_var if val else -branch_var
            simplified = _simplify_clauses(cur_clauses, lit, ctr)
            if simplified is None:
                continue
            next_assign = dict(cur_assign)
            next_assign[branch_var] = val
            res = _dpll(simplified, next_assign)
            if res is not None:
                return res
        return None

    return _dpll(list(cnf.clauses), {})


def pigeonhole_3cnf(pigeons: int) -> CNF:
    """Construct an unsatisfiable 3-CNF encoding PHP(pigeons, pigeons - 1).

    Encodes placing `pigeons` pigeons into `pigeons - 1` holes such that:
      - Every pigeon occupies at least one hole (split via Tseitin auxiliaries
        if pigeons - 1 > 3 so every clause has length <= 3).
      - No hole holds two distinct pigeons.
    Always unsatisfiable for pigeons >= 2.
    """
    if pigeons < 2:
        raise ValueError("pigeons must be >= 2 for an unsatisfiable PHP instance.")
    holes = pigeons - 1

    def var_id(p: int, h: int) -> int:
        return p * holes + h + 1

    next_aux = pigeons * holes + 1
    clauses: list[tuple[int, ...]] = []

    # At least one hole per pigeon, split into <= 3-literal clauses if needed.
    for p in range(pigeons):
        lits = [var_id(p, h) for h in range(holes)]
        if len(lits) <= 3:
            clauses.append(tuple(lits))
        else:
            aux = next_aux
            next_aux += 1
            clauses.append((lits[0], lits[1], aux))
            for idx in range(2, len(lits) - 2):
                new_aux = next_aux
                next_aux += 1
                clauses.append((-aux, lits[idx], new_aux))
                aux = new_aux
            clauses.append((-aux, lits[-2], lits[-1]))

    # At most one pigeon per hole
    for h in range(holes):
        for p1 in range(pigeons):
            for p2 in range(p1 + 1, pigeons):
                clauses.append((-var_id(p1, h), -var_id(p2, h)))

    return CNF(num_vars=next_aux - 1, clauses=tuple(clauses))
