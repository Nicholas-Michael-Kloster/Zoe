"""
Original mathematical work, code, and explorations by:
Zoe Ruth Kloster + Nicholas Michael Kloster + Helen Ruth Horkan + Claude.
Standard historical theorem citations (Kruskal 1956, Karp 1972) are preserved
accurately.

Graph boundary illustrations:
  - Tractable (in P): Kruskal's Minimum Spanning Tree (1956), BFS Shortest Path
  - NP-complete: Hamiltonian Cycle <=_p Decision Traveling Salesperson Problem
"""

from __future__ import annotations

from collections import deque
from dataclasses import dataclass

from p_vs_np.symmetry_and_classes import StepCounter


@dataclass(frozen=True)
class WeightedGraph:
    num_vertices: int
    edges: tuple[tuple[int, int, int], ...]  # (u, v, weight)


@dataclass(frozen=True)
class DecisionTSPInstance:
    num_vertices: int
    weights: tuple[tuple[int, ...], ...]
    budget: int


class _UnionFind:
    def __init__(self, n: int) -> None:
        self.parent = list(range(n))
        self.rank = [0] * n

    def find(self, x: int, counter: StepCounter) -> int:
        while self.parent[x] != x:
            counter.increment(1)
            self.parent[x] = self.parent[self.parent[x]]
            x = self.parent[x]
        counter.increment(1)
        return x

    def union(self, a: int, b: int, counter: StepCounter) -> bool:
        ra = self.find(a, counter)
        rb = self.find(b, counter)
        if ra == rb:
            return False
        if self.rank[ra] < self.rank[rb]:
            ra, rb = rb, ra
        self.parent[rb] = ra
        if self.rank[ra] == self.rank[rb]:
            self.rank[ra] += 1
        counter.increment(1)
        return True


def kruskal_mst(
    graph: WeightedGraph,
    counter: StepCounter | None = None,
) -> tuple[int, list[tuple[int, int, int]]]:
    """Kruskal's MST algorithm (1956) in O(E log E) deterministic time (in P)."""
    ctr = counter if counter is not None else StepCounter()
    uf = _UnionFind(graph.num_vertices)
    sorted_edges = sorted(graph.edges, key=lambda e: (e[2], min(e[0], e[1]), max(e[0], e[1])))
    ctr.increment(max(1, len(sorted_edges)))

    mst_edges: list[tuple[int, int, int]] = []
    total_weight = 0
    for u, v, w in sorted_edges:
        ctr.increment(1)
        if uf.union(u, v, ctr):
            mst_edges.append((u, v, w))
            total_weight += w
            if len(mst_edges) == max(0, graph.num_vertices - 1):
                break
    return total_weight, mst_edges


def verify_spanning_tree(
    graph: WeightedGraph,
    tree_edges: list[tuple[int, int, int]] | tuple[tuple[int, int, int], ...],
    counter: StepCounter | None = None,
) -> bool:
    """Verify that tree_edges form a valid spanning tree of graph."""
    ctr = counter if counter is not None else StepCounter()
    n = graph.num_vertices
    if n <= 1:
        return len(tree_edges) == 0
    if len(tree_edges) != n - 1:
        ctr.increment(1)
        return False

    valid_edges = {(min(u, v), max(u, v), w) for u, v, w in graph.edges}
    uf = _UnionFind(n)
    for u, v, w in tree_edges:
        ctr.increment(1)
        if (min(u, v), max(u, v), w) not in valid_edges:
            return False
        if not uf.union(u, v, ctr):
            return False
    return True


def bfs_shortest_path(
    num_vertices: int,
    edges: tuple[tuple[int, int], ...],
    source: int,
    target: int,
    counter: StepCounter | None = None,
) -> list[int] | None:
    """Unweighted shortest path in O(V + E) deterministic time via BFS (in P)."""
    ctr = counter if counter is not None else StepCounter()
    if source < 0 or source >= num_vertices or target < 0 or target >= num_vertices:
        raise ValueError("Source or target vertex out of bounds.")
    if source == target:
        ctr.increment(1)
        return [source]

    adj: list[list[int]] = [[] for _ in range(num_vertices)]
    for u, v in edges:
        adj[u].append(v)
        adj[v].append(u)
        ctr.increment(1)
    for neighbors in adj:
        neighbors.sort()

    parent = [-1] * num_vertices
    visited = [False] * num_vertices
    visited[source] = True
    queue: deque[int] = deque([source])

    while queue:
        u = queue.popleft()
        ctr.increment(1)
        for v in adj[u]:
            ctr.increment(1)
            if not visited[v]:
                visited[v] = True
                parent[v] = u
                if v == target:
                    path = [target]
                    cur = target
                    while cur != source:
                        cur = parent[cur]
                        path.append(cur)
                    path.reverse()
                    return path
                queue.append(v)
    return None


def verify_hamiltonian_cycle(
    num_vertices: int,
    edges: tuple[tuple[int, int], ...],
    cycle: list[int] | tuple[int, ...],
    counter: StepCounter | None = None,
) -> bool:
    """Polynomial-time verifier for Hamiltonian Cycle."""
    ctr = counter if counter is not None else StepCounter()
    if num_vertices < 3 or len(cycle) != num_vertices:
        ctr.increment(1)
        return False
    if set(cycle) != set(range(num_vertices)):
        ctr.increment(1)
        return False

    edge_set = {(min(u, v), max(u, v)) for u, v in edges}
    for i in range(num_vertices):
        ctr.increment(1)
        u = cycle[i]
        v = cycle[(i + 1) % num_vertices]
        if (min(u, v), max(u, v)) not in edge_set:
            return False
    return True


def solve_hamiltonian_cycle(
    num_vertices: int,
    edges: tuple[tuple[int, int], ...],
    counter: StepCounter | None = None,
    max_vertices: int = 12,
) -> list[int] | None:
    """Bounded deterministic backtracking solver for Hamiltonian Cycle (NP-complete)."""
    if num_vertices > max_vertices:
        raise ValueError(
            f"Refusing backtracking HC search on {num_vertices} vertices (> {max_vertices})."
        )
    ctr = counter if counter is not None else StepCounter()
    if num_vertices < 3:
        ctr.increment(1)
        return None

    adj: list[list[int]] = [[] for _ in range(num_vertices)]
    edge_set: set[tuple[int, int]] = set()
    for u, v in edges:
        if u == v:
            continue
        pair = (min(u, v), max(u, v))
        if pair not in edge_set:
            edge_set.add(pair)
            adj[u].append(v)
            adj[v].append(u)
    for neighbors in adj:
        neighbors.sort()

    path = [0]
    visited = [False] * num_vertices
    visited[0] = True

    def _backtrack() -> bool:
        ctr.increment(1)
        if len(path) == num_vertices:
            return (0, path[-1]) in edge_set or (path[-1], 0) in edge_set
        curr = path[-1]
        for nxt in adj[curr]:
            if not visited[nxt]:
                visited[nxt] = True
                path.append(nxt)
                if _backtrack():
                    return True
                path.pop()
                visited[nxt] = False
        return False

    return path if _backtrack() else None


def reduce_hc_to_tsp(
    num_vertices: int,
    edges: tuple[tuple[int, int], ...],
    counter: StepCounter | None = None,
) -> DecisionTSPInstance:
    """Karp reduction Hamiltonian Cycle <=_p Decision TSP in O(n^2) time."""
    ctr = counter if counter is not None else StepCounter()
    edge_set = {(min(u, v), max(u, v)) for u, v in edges}
    matrix: list[tuple[int, ...]] = []
    for u in range(num_vertices):
        row: list[int] = []
        for v in range(num_vertices):
            ctr.increment(1)
            if u == v:
                row.append(0)
            elif (min(u, v), max(u, v)) in edge_set:
                row.append(1)
            else:
                row.append(2)
        matrix.append(tuple(row))
    return DecisionTSPInstance(
        num_vertices=num_vertices,
        weights=tuple(matrix),
        budget=num_vertices,
    )


def verify_tsp_tour(
    instance: DecisionTSPInstance,
    tour: list[int] | tuple[int, ...],
    counter: StepCounter | None = None,
) -> bool:
    """Polynomial-time verifier for Decision TSP."""
    ctr = counter if counter is not None else StepCounter()
    n = instance.num_vertices
    if n < 3 or len(tour) != n or set(tour) != set(range(n)):
        ctr.increment(1)
        return False
    total = 0
    for i in range(n):
        ctr.increment(1)
        u = tour[i]
        v = tour[(i + 1) % n]
        total += instance.weights[u][v]
    return total <= instance.budget
