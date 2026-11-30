"""
Original mathematical work, code, and explorations by:
Zoe Ruth Kloster + Nicholas Michael Kloster + Helen Ruth Horkan + Claude.
Standard historical theorem citations (Cook 1971, Levin 1973, Karp 1972,
Baker-Gill-Solovay 1975, Razborov-Rudich 1997, Aaronson-Wigderson 2009)
are preserved accurately.

Set-theoretic equality symmetry (P = NP iff NP = P; P != NP iff NP != P),
constructive inclusion lift (P subseteq NP), and bounded finite-domain
existential (NP-like) vs. universal (co-NP-like) verification models.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import AbstractSet, Any, Callable, Iterable, TypeVar

T = TypeVar("T")
X = TypeVar("X")
W = TypeVar("W")


@dataclass
class StepCounter:
    """Deterministic operation counter for offline asymptotic illustrations."""

    steps: int = 0

    def increment(self, n: int = 1) -> None:
        if n < 0:
            raise ValueError("Step increment must be non-negative.")
        self.steps += n

    def reset(self) -> None:
        self.steps = 0


@dataclass(frozen=True)
class ComplexityRecord:
    """Structured measurement record for deterministic offline experiments."""

    problem: str
    algorithm: str
    complexity_class: str
    input_size: int
    steps: int
    result: Any


def check_set_equality_symmetry(
    set_a: AbstractSet[T],
    set_b: AbstractSet[T],
) -> dict[str, bool]:
    """Verify set equality/inequality symmetry and inclusion decomposition.

    For any sets A and B:
      - (A == B) <=> (B == A)
      - (A != B) <=> (B != A)
      - (A == B) <=> (A subseteq B and B subseteq A)

    Applied to complexity classes P and NP:
      - "P = NP" and "NP = P" are logically identical.
      - "P != NP" and "NP != P" are logically identical.
      - The directional asymmetry resides in inclusion: P subseteq NP (proven)
        versus NP subseteq P (open).
    """
    a_sub_b = set_a.issubset(set_b)
    b_sub_a = set_b.issubset(set_a)
    a_eq_b = set_a == set_b
    b_eq_a = set_b == set_a
    a_neq_b = set_a != set_b
    b_neq_a = set_b != set_a

    symmetry_holds = (
        (a_eq_b == b_eq_a)
        and (a_neq_b == b_neq_a)
        and (a_eq_b == (a_sub_b and b_sub_a))
        and (a_neq_b == (not a_eq_b))
    )

    return {
        "a_subset_b": a_sub_b,
        "b_subset_a": b_sub_a,
        "a_eq_b": a_eq_b,
        "b_eq_a": b_eq_a,
        "a_neq_b": a_neq_b,
        "b_neq_a": b_neq_a,
        "symmetry_holds": symmetry_holds,
    }


def decider_to_verifier(
    decider: Callable[[X, StepCounter], bool],
) -> Callable[[X, Any, StepCounter], bool]:
    """Constructive lift proving P subseteq NP for polynomial-time deciders.

    Given a deterministic decider M(x, counter) for language L, returns a
    deterministic verifier V(x, certificate, counter) using the empty witness
    certificate "" (|c| = 0 <= p(|x|)):
      x in L  <=>  exists c with |c| <= 0 such that V(x, c) == True.

    Adds at most O(1) (specifically, 1) step to check the empty witness.
    """

    def verifier(instance: X, certificate: Any, counter: StepCounter) -> bool:
        counter.increment(1)
        if certificate != "":
            return False
        return decider(instance, counter)

    return verifier


class ExhaustiveSearchVsVerifier:
    """Bounded finite-domain contrast between existential (NP) and universal (co-NP).

    Note: Demonstrating that naive exhaustive search takes |W| steps over a
    finite witness domain W illustrates why brute-force search is expensive;
    it does NOT constitute a proof that P != NP or any general lower bound.
    """

    def __init__(
        self,
        predicate: Callable[[X, W, StepCounter], bool],
    ) -> None:
        self._predicate = predicate

    def verify_witness(
        self,
        instance: X,
        witness: W,
        counter: StepCounter | None = None,
    ) -> bool:
        """Check a single candidate witness (NP verification model)."""
        ctr = counter if counter is not None else StepCounter()
        return self._predicate(instance, witness, ctr)

    def search_existential(
        self,
        instance: X,
        witness_space: Iterable[W],
        counter: StepCounter | None = None,
    ) -> tuple[bool, W | None, int]:
        """Decide exists w in W: predicate(instance, w) by exhaustive scan."""
        ctr = counter if counter is not None else StepCounter()
        start_steps = ctr.steps
        for witness in witness_space:
            ctr.increment(1)
            if self._predicate(instance, witness, ctr):
                return True, witness, ctr.steps - start_steps
        return False, None, ctr.steps - start_steps

    def verify_universal_conp(
        self,
        instance: X,
        witness_space: Iterable[W],
        counter: StepCounter | None = None,
    ) -> tuple[bool, W | None, int]:
        """Decide forall w in W: predicate(instance, w) by exhaustive scan.

        If a single counterexample w* is found where predicate(instance, w*) is
        False, it serves as an existential witness refuting the universal claim
        (analogous to an exploit witness refuting universal alignment safety).
        """
        ctr = counter if counter is not None else StepCounter()
        start_steps = ctr.steps
        for witness in witness_space:
            ctr.increment(1)
            if not self._predicate(instance, witness, ctr):
                return False, witness, ctr.steps - start_steps
        return True, None, ctr.steps - start_steps
