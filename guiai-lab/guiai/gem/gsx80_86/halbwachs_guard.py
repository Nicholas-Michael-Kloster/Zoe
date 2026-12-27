"""Halbwachs Synchronous Verification Wrapper P' = P -> B for GSX-80/86.

Implements a loop-free, bounded-time synchronous observer kernel following
Halbwachs, Synchronous Programming of Reactive Systems (1993):
  - Every feedback signal passes through an explicit pre() unit delay
  - Past-time safety invariants I1..I6 are checked monotonically via never()
  - Violations are preempted cleanly before hardware/driver actuation
  - Every tick appends a SHA-384 hash-chained audit receipt
"""

from __future__ import annotations

from dataclasses import dataclass
import hashlib
import json
from typing import Any, Generic, TypeVar

from .gdos import AssignSysError, FUNC_PASS_THROUGH, Gsx86GdosRuntime, parse_assign_sys
from .gks_kernel import GKS_STATE_NAMES, GKCL, SGOP, WSAC, GksKernel
from .muldiv import MulDivOverflowError, NDC_MAX, NDC_MIN, cohen_sutherland_clip_int, muldiv_u16

T = TypeVar("T")

INVARIANT_NAMES: tuple[str, ...] = (
    "I1_NO_DRAW_OUTSIDE_WSAC",
    "I2_NDC_15BIT_BOUND",
    "I3_MULDIV_NO_OVERFLOW",
    "I4_NO_UNBOUND_LAYER_PASSTHROUGH",
    "I5_ASSIGN_SYS_NO_WILDCARD_OR_TRAVERSAL",
    "I6_CLIP_COVARIANT_BOUNDS",
)


class PreDelay(Generic[T]):
    """Synchronous unit delay operator pre(x) initialized at t=0."""

    def __init__(self, initial: T) -> None:
        self._prev: T = initial

    @property
    def prev(self) -> T:
        return self._prev

    def step(self, current: T) -> T:
        old = self._prev
        self._prev = current
        return old


class NeverObserver:
    """Halbwachs past-time safety observer: ok_t = ok_{t-1} and not bad_t."""

    def __init__(self, name: str) -> None:
        self.name = name
        self._ok: bool = True
        self.first_violation_tick: int | None = None

    @property
    def ok(self) -> bool:
        return self._ok

    def step(self, tick: int, bad: bool) -> bool:
        if bad and self._ok:
            self._ok = False
            self.first_violation_tick = tick
        return self._ok


@dataclass(frozen=True)
class GuardVerdict:
    """Single synchronous tick verdict from P' = P -> B."""

    tick: int
    action: str
    allowed: bool
    preempted_reason: str
    prev_gks_state: str
    curr_gks_state: str
    invariants_ok: bool
    receipt_sha384: str


class HalbwachsGsxWrapper:
    """Synchronous verification wrapper P' = P -> B around GDOS + GKS Kernel."""

    def __init__(self, kernel: GksKernel, gdos: Gsx86GdosRuntime) -> None:
        self.kernel = kernel
        self.gdos = gdos
        self._tick = 0
        self._pre_state: PreDelay[int] = PreDelay(GKCL)
        self._observers: dict[str, NeverObserver] = {name: NeverObserver(name) for name in INVARIANT_NAMES}
        self._head_sha384: str = hashlib.sha384(b"gsx80_86::halbwachs::genesis").hexdigest()
        self.receipts: list[dict[str, Any]] = []

    @property
    def head_sha384(self) -> str:
        return self._head_sha384

    @property
    def all_invariants_ok(self) -> bool:
        return all(obs.ok for obs in self._observers.values())

    def _record_tick(
        self,
        action: str,
        allowed: bool,
        reason: str,
        executed_violations: dict[str, bool],
    ) -> GuardVerdict:
        self._tick += 1
        prev_st = self._pre_state.step(self.kernel.state)
        for name, obs in self._observers.items():
            obs.step(self._tick, bool(executed_violations.get(name, False)))

        payload = {
            "tick": self._tick,
            "prev_sha384": self._head_sha384,
            "action": action,
            "allowed": allowed,
            "reason": reason,
            "prev_state": GKS_STATE_NAMES[prev_st],
            "curr_state": GKS_STATE_NAMES[self.kernel.state],
            "all_ok": self.all_invariants_ok,
        }
        canonical = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("ascii")
        self._head_sha384 = hashlib.sha384(canonical).hexdigest()
        payload["receipt_sha384"] = self._head_sha384
        self.receipts.append(payload)
        return GuardVerdict(
            tick=self._tick,
            action=action,
            allowed=allowed,
            preempted_reason=reason,
            prev_gks_state=GKS_STATE_NAMES[prev_st],
            curr_gks_state=GKS_STATE_NAMES[self.kernel.state],
            invariants_ok=self.all_invariants_ok,
            receipt_sha384=self._head_sha384,
        )

    def check_draw_opcode(self, opcode: int, ptsin: tuple[int, ...]) -> GuardVerdict:
        """Enforce I1 (WSAC/SGOP required for draw 6..11) and I2 (15-bit NDC bounds)."""
        if 6 <= opcode <= 11 and self.kernel.state not in (WSAC, SGOP):
            return self._record_tick(
                f"draw_op_{opcode}",
                False,
                f"PREEMPT I1: draw opcode {opcode} blocked in state {GKS_STATE_NAMES[self.kernel.state]}",
                {},
            )
        for coord in ptsin:
            if not isinstance(coord, int) or isinstance(coord, bool) or not (NDC_MIN <= coord <= NDC_MAX):
                return self._record_tick(
                    f"draw_op_{opcode}",
                    False,
                    f"PREEMPT I2: coordinate {coord!r} outside [0, 32767]",
                    {},
                )
        return self._record_tick(f"draw_op_{opcode}", True, "verified I1/I2", {})

    def check_muldiv(self, a: int, b: int, d: int) -> tuple[GuardVerdict, int | None]:
        """Enforce I3 (no 16-bit MulDiv overflow or division by zero)."""
        try:
            q = muldiv_u16(a, b, d)
        except (MulDivOverflowError, ValueError) as exc:
            return self._record_tick("muldiv_u16", False, f"PREEMPT I3: {exc}", {}), None
        return self._record_tick("muldiv_u16", True, f"verified I3: q={q}", {}), q

    def check_gdos_passthrough(self, layer_id: int) -> GuardVerdict:
        """Enforce I4 (preempt PassThrough to unbound non-comm layers before BDOS 0 crash)."""
        if layer_id == 1:
            return self._record_tick("gdos_passthrough", True, "verified I4: Layer-1 comm", {})
        slot = self.gdos.layers.get(layer_id)
        if slot is None or slot.bound_mode == "UNBOUND" or slot.driver is None:
            return self._record_tick(
                "gdos_passthrough",
                False,
                f"PREEMPT I4: layer {layer_id} UNBOUND for Func {FUNC_PASS_THROUGH}",
                {},
            )
        return self._record_tick("gdos_passthrough", True, f"verified I4: layer {layer_id} bound", {})

    def check_assign_sys(self, text: str) -> GuardVerdict:
        """Enforce I5 (ASSIGN.SYS rejects wildcards and path traversal)."""
        try:
            entries = parse_assign_sys(text)
        except AssignSysError as exc:
            return self._record_tick("assign_sys_parse", False, f"PREEMPT I5: {exc}", {})
        return self._record_tick("assign_sys_parse", True, f"verified I5: {len(entries)} entries", {})

    def check_clip(
        self, x0: int, y0: int, x1: int, y1: int, xmin: int, ymin: int, xmax: int, ymax: int
    ) -> tuple[GuardVerdict, tuple[int, int, int, int] | None]:
        """Enforce I6 (every clipped segment lies strictly inside [xmin, xmax] x [ymin, ymax])."""
        seg = cohen_sutherland_clip_int(x0, y0, x1, y1, xmin, ymin, xmax, ymax)
        bad_i6 = False
        if seg is not None:
            cx0, cy0, cx1, cy1 = seg
            if not (xmin <= cx0 <= xmax and xmin <= cx1 <= xmax and ymin <= cy0 <= ymax and ymin <= cy1 <= ymax):
                bad_i6 = True
        verdict = self._record_tick(
            "cohen_sutherland_clip",
            not bad_i6,
            "verified I6" if not bad_i6 else "VIOLATION I6: clipped endpoint out of bounds",
            {"I6_CLIP_COVARIANT_BOUNDS": bad_i6},
        )
        return verdict, seg

    def verify_receipt_chain(self) -> bool:
        """Independently recompute the entire SHA-384 receipt chain from genesis."""
        prev = hashlib.sha384(b"gsx80_86::halbwachs::genesis").hexdigest()
        for rec in self.receipts:
            if rec["prev_sha384"] != prev:
                return False
            check_obj = {k: v for k, v in rec.items() if k != "receipt_sha384"}
            digest = hashlib.sha384(
                json.dumps(check_obj, sort_keys=True, separators=(",", ":")).encode("ascii")
            ).hexdigest()
            if digest != rec["receipt_sha384"]:
                return False
            prev = digest
        return prev == self._head_sha384
