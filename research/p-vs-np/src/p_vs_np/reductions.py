"""
Original mathematical work, code, and explorations by:
Zoe Ruth Kloster + Nicholas Michael Kloster + Helen Ruth Horkan + Claude.
Standard historical theorem citations (Cook 1971, Karp 1972, Levin 1973)
are preserved accurately.

Polynomial-time many-one (Karp) reductions with deterministic StepCounter
instrumentation and bidirectional certificate translation:
  - 3-SAT <=_p Independent Set <=_p Vertex Cover / Clique
  - 3-SAT <=_p Subset Sum (carry-free base-10 Sipser/CLRS digit gadget)
"""

from __future__ import annotations

from dataclasses import dataclass

from p_vs_np.sat_boundary import CNF
from p_vs_np.symmetry_and_classes import StepCounter


@dataclass(frozen=True)
class IndependentSetInstance:
    num_vertices: int
    edges: tuple[tuple[int, int], ...]
    k: int
    node_literals: tuple[tuple[int, int], ...] = ()


@dataclass(frozen=True)
class VertexCoverInstance:
    num_vertices: int
    edges: tuple[tuple[int, int], ...]
    k: int


@dataclass(frozen=True)
class CliqueInstance:
    num_vertices: int
    edges: tuple[tuple[int, int], ...]
    k: int


@dataclass(frozen=True)
class SubsetSumInstance:
    numbers: tuple[int, ...]
    target: int
    labels: tuple[tuple[str, int, int], ...] = ()


def _clause_offsets(cnf: CNF) -> list[list[tuple[int, int]]]:
    """Deterministic vertex layout: list per clause of (vertex_id, literal)."""
    layout: list[list[tuple[int, int]]] = []
    vid = 0
    for clause in cnf.clauses:
        group: list[tuple[int, int]] = []
        for lit in clause:
            group.append((vid, lit))
            vid += 1
        layout.append(group)
    return layout


def reduce_3sat_to_indep_set(
    cnf: CNF,
    counter: StepCounter | None = None,
) -> IndependentSetInstance:
    """Karp reduction 3-SAT <=_p Independent Set in O(L^2) time (L = total literals)."""
    ctr = counter if counter is not None else StepCounter()
    layout = _clause_offsets(cnf)
    node_literals: list[tuple[int, int]] = []
    edges: list[tuple[int, int]] = []

    for clause_idx, group in enumerate(layout):
        for _, lit in group:
            node_literals.append((clause_idx, lit))
            ctr.increment(1)
        # Intra-clause clique edges (at most one literal selected per clause)
        for i in range(len(group)):
            for j in range(i + 1, len(group)):
                u, _ = group[i]
                v, _ = group[j]
                edges.append((u, v))
                ctr.increment(1)

    # Inter-clause conflict edges between complementary literals x and -x
    for c1 in range(len(layout)):
        for c2 in range(c1 + 1, len(layout)):
            for u, lit1 in layout[c1]:
                for v, lit2 in layout[c2]:
                    ctr.increment(1)
                    if lit1 == -lit2:
                        edges.append((u, v))

    return IndependentSetInstance(
        num_vertices=len(node_literals),
        edges=tuple(edges),
        k=len(cnf.clauses),
        node_literals=tuple(node_literals),
    )


def verify_independent_set(
    instance: IndependentSetInstance,
    vertices: set[int] | frozenset[int] | list[int] | tuple[int, ...],
    counter: StepCounter | None = None,
) -> bool:
    """Polynomial-time verifier for Independent Set."""
    ctr = counter if counter is not None else StepCounter()
    chosen = set(vertices)
    if len(chosen) < instance.k:
        ctr.increment(1)
        return False
    for v in chosen:
        ctr.increment(1)
        if v < 0 or v >= instance.num_vertices:
            return False
    for u, v in instance.edges:
        ctr.increment(1)
        if u in chosen and v in chosen:
            return False
    return True


def sat_to_is_cert(cnf: CNF, assignment: dict[int, bool]) -> set[int]:
    """Translate a satisfying CNF assignment into a k-Independent Set witness."""
    layout = _clause_offsets(cnf)
    chosen: set[int] = set()
    for group in layout:
        picked = False
        for vid, lit in group:
            val = assignment[abs(lit)]
            if (lit > 0 and val) or (lit < 0 and not val):
                chosen.add(vid)
                picked = True
                break
        if not picked:
            raise ValueError("Assignment does not satisfy all clauses of CNF.")
    return chosen


def is_to_sat_cert(
    cnf: CNF,
    vertices: set[int] | frozenset[int] | list[int] | tuple[int, ...],
) -> dict[int, bool]:
    """Translate a valid k-Independent Set witness back into a CNF assignment."""
    layout = _clause_offsets(cnf)
    chosen = set(vertices)
    if len(chosen) < len(cnf.clauses):
        raise ValueError("Independent set has fewer than m vertices.")

    vid_to_lit: dict[int, int] = {}
    for group in layout:
        for vid, lit in group:
            vid_to_lit[vid] = lit

    assignment: dict[int, bool] = {}
    for vid in sorted(chosen):
        if vid not in vid_to_lit:
            raise ValueError(f"Vertex {vid} out of bounds for CNF layout.")
        lit = vid_to_lit[vid]
        var = abs(lit)
        val = lit > 0
        if var in assignment and assignment[var] != val:
            raise ValueError(
                "Vertex set is not conflict-free; cannot induce valid assignment."
            )
        assignment[var] = val

    for var in range(1, cnf.num_vars + 1):
        assignment.setdefault(var, False)
    return assignment


def indep_set_to_vertex_cover(
    instance: IndependentSetInstance,
    counter: StepCounter | None = None,
) -> VertexCoverInstance:
    """Karp reduction Independent Set <=_p Vertex Cover via complement V \\ S."""
    ctr = counter if counter is not None else StepCounter()
    ctr.increment(1)
    return VertexCoverInstance(
        num_vertices=instance.num_vertices,
        edges=instance.edges,
        k=instance.num_vertices - instance.k,
    )


def verify_vertex_cover(
    instance: VertexCoverInstance,
    vertices: set[int] | frozenset[int] | list[int] | tuple[int, ...],
    counter: StepCounter | None = None,
) -> bool:
    """Polynomial-time verifier for Vertex Cover."""
    ctr = counter if counter is not None else StepCounter()
    cover = set(vertices)
    if len(cover) > instance.k:
        ctr.increment(1)
        return False
    for v in cover:
        ctr.increment(1)
        if v < 0 or v >= instance.num_vertices:
            return False
    for u, v in instance.edges:
        ctr.increment(1)
        if u not in cover and v not in cover:
            return False
    return True


def indep_set_to_clique(
    instance: IndependentSetInstance,
    counter: StepCounter | None = None,
) -> CliqueInstance:
    """Karp reduction Independent Set <=_p Clique via edge-complement graph."""
    ctr = counter if counter is not None else StepCounter()
    edge_set = {(min(u, v), max(u, v)) for u, v in instance.edges}
    comp_edges: list[tuple[int, int]] = []
    for u in range(instance.num_vertices):
        for v in range(u + 1, instance.num_vertices):
            ctr.increment(1)
            if (u, v) not in edge_set:
                comp_edges.append((u, v))
    return CliqueInstance(
        num_vertices=instance.num_vertices,
        edges=tuple(comp_edges),
        k=instance.k,
    )


def verify_clique(
    instance: CliqueInstance,
    vertices: set[int] | frozenset[int] | list[int] | tuple[int, ...],
    counter: StepCounter | None = None,
) -> bool:
    """Polynomial-time verifier for Clique."""
    ctr = counter if counter is not None else StepCounter()
    clique = set(vertices)
    if len(clique) < instance.k:
        ctr.increment(1)
        return False
    for v in clique:
        ctr.increment(1)
        if v < 0 or v >= instance.num_vertices:
            return False
    edge_set = {(min(u, v), max(u, v)) for u, v in instance.edges}
    sorted_nodes = sorted(clique)
    for i in range(len(sorted_nodes)):
        for j in range(i + 1, len(sorted_nodes)):
            ctr.increment(1)
            if (sorted_nodes[i], sorted_nodes[j]) not in edge_set:
                return False
    return True


def reduce_3sat_to_subset_sum(
    cnf: CNF,
    counter: StepCounter | None = None,
) -> SubsetSumInstance:
    """Carry-free base-10 Sipser/CLRS Karp reduction 3-SAT <=_p Subset Sum.

    For n variables and m clauses (each clause deduplicated to c_j <= 3 distinct
    literals):
      - Base-10 positions 0..n-1 correspond to variables 1..n (placed at high
        powers 10^(m + n - i)).
      - Base-10 positions for clauses 0..m-1 occupy lower powers 10^(m - 1 - j).
      - Variable i gets t_i and f_i (target digit 1 in variable column i).
      - Clause j with c_j distinct literals gets target digit c_j (or 1 if c_j == 0,
        which is unsatisfiable) and (c_j - 1) slack numbers of digit 1 in column j.
      - Since c_j <= 3, maximum column sum is 2*c_j - 1 <= 5 < 10: ZERO carries.

    Note: Subset Sum is weakly NP-complete (numeric values are O(10^(n+m)),
    which has O((n+m)^2) bit-length, polynomial in formula size).
    """
    ctr = counter if counter is not None else StepCounter()
    n = cnf.num_vars
    m = len(cnf.clauses)

    # Deduplicate literals per clause to prevent double-counting within a column
    clause_sets: list[frozenset[int]] = []
    for clause in cnf.clauses:
        if len(clause) > 3:
            raise ValueError(
                f"reduce_3sat_to_subset_sum expects <= 3 literals per clause, got {len(clause)}."
            )
        clause_sets.append(frozenset(clause))
        ctr.increment(1)

    numbers: list[int] = []
    labels: list[tuple[str, int, int]] = []

    def pow10_var(var: int) -> int:
        # var in 1..n -> exponent m + (n - var)
        return 10 ** (m + n - var)

    def pow10_clause(c_idx: int) -> int:
        return 10 ** (m - 1 - c_idx)

    for var in range(1, n + 1):
        t_val = pow10_var(var)
        f_val = pow10_var(var)
        for c_idx, c_set in enumerate(clause_sets):
            ctr.increment(1)
            if var in c_set:
                t_val += pow10_clause(c_idx)
            if -var in c_set:
                f_val += pow10_clause(c_idx)
        numbers.append(t_val)
        labels.append(("t", var, 0))
        numbers.append(f_val)
        labels.append(("f", var, 0))

    target = 0
    for var in range(1, n + 1):
        target += pow10_var(var)
        ctr.increment(1)

    for c_idx, c_set in enumerate(clause_sets):
        c_size = len(c_set)
        if c_size == 0:
            # Impossible requirement: target digit 1 with zero contributors
            target += pow10_clause(c_idx)
            continue
        target += c_size * pow10_clause(c_idx)
        for s_idx in range(c_size - 1):
            numbers.append(pow10_clause(c_idx))
            labels.append(("slack", c_idx, s_idx))
            ctr.increment(1)

    return SubsetSumInstance(
        numbers=tuple(numbers),
        target=target,
        labels=tuple(labels),
    )


def verify_subset_sum(
    instance: SubsetSumInstance,
    indices: set[int] | frozenset[int] | list[int] | tuple[int, ...],
    counter: StepCounter | None = None,
) -> bool:
    """Polynomial-time verifier for Subset Sum (indices into instance.numbers)."""
    ctr = counter if counter is not None else StepCounter()
    chosen = set(indices)
    total = 0
    for idx in chosen:
        ctr.increment(1)
        if idx < 0 or idx >= len(instance.numbers):
            return False
        total += instance.numbers[idx]
    ctr.increment(1)
    return total == instance.target


def sat_to_subset_cert(
    cnf: CNF,
    assignment: dict[int, bool],
    instance: SubsetSumInstance,
) -> set[int]:
    """Translate a satisfying CNF assignment into Subset Sum chosen indices."""
    chosen: set[int] = set()
    clause_true_counts = [0] * len(cnf.clauses)
    clause_sizes = [len(frozenset(c)) for c in cnf.clauses]

    for c_idx, clause in enumerate(cnf.clauses):
        for lit in frozenset(clause):
            val = assignment[abs(lit)]
            if (lit > 0 and val) or (lit < 0 and not val):
                clause_true_counts[c_idx] += 1
        if clause_true_counts[c_idx] == 0:
            raise ValueError("Assignment does not satisfy all clauses of CNF.")

    for idx, (kind, first, second) in enumerate(instance.labels):
        if kind == "t" and assignment[first]:
            chosen.add(idx)
        elif kind == "f" and not assignment[first]:
            chosen.add(idx)
        elif kind == "slack":
            needed_slack = clause_sizes[first] - clause_true_counts[first]
            if second < needed_slack:
                chosen.add(idx)
    return chosen


def subset_to_sat_cert(
    cnf: CNF,
    instance: SubsetSumInstance,
    indices: set[int] | frozenset[int] | list[int] | tuple[int, ...],
) -> dict[int, bool]:
    """Translate a valid Subset Sum certificate back into a CNF assignment."""
    chosen = set(indices)
    assignment: dict[int, bool] = {}
    for idx in sorted(chosen):
        if idx < 0 or idx >= len(instance.labels):
            raise ValueError(f"Index {idx} out of bounds.")
        kind, first, _ = instance.labels[idx]
        if kind == "t":
            if first in assignment:
                raise ValueError("Both t_i and f_i selected for a variable.")
            assignment[first] = True
        elif kind == "f":
            if first in assignment:
                raise ValueError("Both t_i and f_i selected for a variable.")
            assignment[first] = False

    if len(assignment) != cnf.num_vars:
        raise ValueError("Subset does not assign all variables.")
    return assignment
