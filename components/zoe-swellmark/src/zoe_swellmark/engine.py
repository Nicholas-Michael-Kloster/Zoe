"""Zoe Swellmark mathematical engine.

Canonical equations:
- Cleaned LaTeX:
  A_\\tau(p) = |\\{x \\in X : p(x) > \\tau\\}| = \\sum_{x \\in X} 1[p(x) > \\tau], \\qquad K_\\phi(p) = \\int_0^1 \\phi'(\\tau) \\, A_\\tau(p) \\, d\\tau
- Cleaned Unicode:
  A_τ(p) = |{x ∈ X : p(x) > τ}| = ∑_{x ∈ X} 1[p(x) > τ],    K_ϕ(p) = ∫_0^1 ϕ'(τ) A_τ(p) dτ
- Plain ASCII:
  A_tau(p) = |{x in X : p(x) > tau}| = sum_{x in X} 1[p(x) > tau],    K_phi(p) = int_0^1 phi'(tau) A_tau(p) d(tau)
"""

from __future__ import annotations

from bisect import bisect_right
from dataclasses import asdict, dataclass
from functools import lru_cache
import math
import sys
from typing import Any, Callable, Sequence

CONSTITUTIONAL_INVARIANTS: dict[str, Any] = {
    "advisory_only": True,
    "clinical_action_authorized": False,
    "cure_claim": False,
    "wet_lab_validation_required": True,
    "sentience_claimed": False,
    "zoe_clone_claimed": False,
    "l5_agi_qualified": False,
    "flight_control_authorized": False,
    "external_actions": 0,
    "tokens_used": 0,
    "cloud_cost_usd": 0.0,
}

CANONICAL_EQUATIONS: dict[str, str] = {
    "latex": (
        r"A_\tau(p) = |\{x \in X : p(x) > \tau\}| = \sum_{x \in X} 1[p(x) > \tau], "
        r"\qquad K_\phi(p) = \int_0^1 \phi'(\tau) \, A_\tau(p) \, d\tau"
    ),
    "unicode": (
        "A_\u03c4(p) = |{x \u2208 X : p(x) > \u03c4}| = \u2211_{x \u2208 X} 1[p(x) > \u03c4],    "
        "K_\u03d5(p) = \u222b_0^1 \u03d5'(\u03c4) A_\u03c4(p) d\u03c4"
    ),
    "ascii": (
        "A_tau(p) = |{x in X : p(x) > tau}| = sum_{x in X} 1[p(x) > tau],    "
        "K_phi(p) = int_0^1 phi'(tau) A_tau(p) d(tau)"
    ),
}


def constitutional_metadata() -> dict[str, Any]:
    """Return constitutional metadata with zero personal attribution."""
    meta = dict(CONSTITUTIONAL_INVARIANTS)
    meta["attribution"] = "Zoe Swellmark Advisory Engine"
    return meta


@dataclass(frozen=True)
class PolicyResult:
    """Exact Capped-Tsallis Variational Policy solution."""

    probs: list[float]
    mu: float
    nu: float
    expected_q: float
    objective_value: float
    kkt_max_residual: float
    sum_error: float
    support_size: int
    cliche_capped_count: int

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class AbstainGateResult:
    """Safety Abstain Gate decision at a craft floor tau_min."""

    abstain: bool
    action: str
    a_tau_min: int
    tau_min: float
    recommendation: str

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class TrajectoryStepResult:
    """Single step of closed-loop Diverge -> Crystallize trajectory control."""

    step: int
    stage: str
    sub_stage: str
    alpha_t: float
    lam_t: float
    tau_min_t: float
    tau_max_t: float
    evidence_gap: float
    deliberation_required: bool
    a_floor: int
    a_craft: int
    policy: PolicyResult
    abstain_gate: AbstainGateResult

    def to_dict(self) -> dict[str, Any]:
        d = asdict(self)
        if not math.isfinite(self.evidence_gap):
            d["evidence_gap"] = None
        d["policy"] = self.policy.to_dict()
        d["abstain_gate"] = self.abstain_gate.to_dict()
        return d


def _validate_finite_vector(values: Sequence[float], name: str = "values") -> list[float]:
    if isinstance(values, (str, bytes)):
        raise ValueError(f"{name} must be a sequence of numbers, not str/bytes")
    vec: list[float] = []
    for idx, v in enumerate(values):
        if isinstance(v, bool):
            raise ValueError(f"{name}[{idx}] must be numeric, got bool")
        fv = float(v)
        if not math.isfinite(fv):
            raise ValueError(f"{name}[{idx}] must be finite, got {v!r}")
        vec.append(fv)
    if not vec:
        raise ValueError(f"{name} must be non-empty")
    return vec


def normalize_probs(values: Sequence[float]) -> list[float]:
    """Normalize non-negative finite weights onto the probability simplex."""
    vec = _validate_finite_vector(values, "values")
    for idx, v in enumerate(vec):
        if v < 0.0:
            raise ValueError(f"values[{idx}] must be non-negative, got {v!r}")
    total = math.fsum(vec)
    if not math.isfinite(total) or total <= 0.0:
        raise ValueError("Total weight must be strictly positive")
    return [v / total for v in vec]


def _validate_simplex(probs: Sequence[float], *, normalize: bool = False) -> list[float]:
    if normalize:
        return normalize_probs(probs)
    vec = _validate_finite_vector(probs, "probs")
    for idx, v in enumerate(vec):
        if v < 0.0:
            raise ValueError(f"probs[{idx}] must be non-negative, got {v!r}")
    total = math.fsum(vec)
    if abs(total - 1.0) > 1e-9:
        raise ValueError(f"probs must sum to 1.0 within 1e-9, got {total!r}")
    return vec


def softmax_from_logits(logits: Sequence[float], temperature: float = 1.0) -> list[float]:
    """Numerically stabilized softmax over finite logits."""
    vec = _validate_finite_vector(logits, "logits")
    if isinstance(temperature, bool) or not math.isfinite(temperature) or temperature <= 0.0:
        raise ValueError(f"temperature must be finite and > 0, got {temperature!r}")
    m = max(vec)
    ex = [math.exp((x - m) / temperature) for x in vec]
    total = math.fsum(ex)
    return [e / total for e in ex]


def accessible_volume(
    probs: Sequence[float],
    tau: float,
    *,
    normalize: bool = False,
) -> int:
    """Exact cadlag superlevel count A_tau(p) = |{x in X : p(x) > tau}|."""
    if isinstance(tau, bool) or not math.isfinite(tau) or tau < 0.0:
        raise ValueError(f"tau must be finite and >= 0.0, got {tau!r}")
    p = _validate_simplex(probs, normalize=normalize)
    return sum(1 for v in p if v > tau)


def _count_from_sorted_z(
    z_sorted: list[float],
    min_z: float,
    ln_z: float,
    pos_exp: int,
    tau: float,
) -> int:
    n = len(z_sorted)
    if tau == 0.0:
        return pos_exp
    if tau >= 1.0:
        return 0
    if min_z == 0.0:
        return 0 if tau >= 1.0 / n else n
    ln_tau = math.log(tau)
    thresh = ln_z + ln_tau
    count = n - bisect_right(z_sorted, thresh)
    markov_cap = math.ceil(1.0 / tau) - 1
    if count > markov_cap:
        count = markov_cap
    return count


def a_tau_from_logits(
    logits: Sequence[float],
    taus: float | Sequence[float],
) -> int | list[int]:
    """Evaluate A_tau(softmax(logits)) in logit space with zero extra exp() calls."""
    vec = _validate_finite_vector(logits, "logits")
    m = max(vec)
    z = [val - m for val in vec]
    min_z = min(z)
    ex = [math.exp(zx) for zx in z]
    pos_exp = sum(1 for ev in ex if ev > 0.0)
    ln_z = math.log(math.fsum(ex))

    if isinstance(taus, (int, float)) and not isinstance(taus, bool):
        tau = float(taus)
        if not math.isfinite(tau) or tau < 0.0:
            raise ValueError(f"tau must be finite and >= 0.0, got {tau!r}")
        if tau == 0.0:
            return pos_exp
        if tau >= 1.0:
            return 0
        if min_z == 0.0:
            return 0 if tau >= 1.0 / len(z) else len(z)
        ln_tau = math.log(tau)
        thresh = ln_z + ln_tau
        count = sum(1 for zx in z if zx > thresh)
        markov_cap = math.ceil(1.0 / tau) - 1
        if count > markov_cap:
            count = markov_cap
        return count

    if isinstance(taus, (str, bytes)):
        raise ValueError("taus must be a float or sequence of floats")
    tau_list: list[float] = []
    for idx, t in enumerate(taus):
        if isinstance(t, bool):
            raise ValueError(f"taus[{idx}] must be numeric, got bool")
        tf = float(t)
        if not math.isfinite(tf) or tf < 0.0:
            raise ValueError(f"taus[{idx}] must be finite and >= 0.0, got {t!r}")
        tau_list.append(tf)
    z_sorted = sorted(z)
    return [_count_from_sorted_z(z_sorted, min_z, ln_z, pos_exp, tau) for tau in tau_list]


def layer_cake_functional(
    probs: Sequence[float],
    phi: Callable[[float], float],
    *,
    normalize: bool = False,
) -> float:
    """Exact layer-cake telescoping evaluation of K_phi(p) = sum_x phi(p(x))."""
    phi0 = float(phi(0.0))
    if not math.isfinite(phi0) or abs(phi0) > 1e-15:
        raise ValueError(f"phi(0) must be 0 within 1e-15, got {phi0!r}")
    p = _validate_simplex(probs, normalize=normalize)
    t_sorted = sorted(p)
    n = len(t_sorted)
    total = 0.0
    prev_t = 0.0
    prev_phi = phi0
    for i, curr_t in enumerate(t_sorted):
        if curr_t > prev_t:
            curr_phi = float(phi(curr_t))
            total += (n - i) * (curr_phi - prev_phi)
            prev_t = curr_t
            prev_phi = curr_phi
    return total


@lru_cache(maxsize=16)
def _gauss_legendre_nodes_weights(order: int) -> tuple[tuple[float, ...], tuple[float, ...]]:
    """Pure-stdlib Gauss-Legendre quadrature nodes and weights on [-1, 1]."""
    if order < 1:
        raise ValueError(f"order must be >= 1, got {order}")
    nodes = [0.0] * order
    weights = [0.0] * order
    m = (order + 1) // 2
    for i in range(m):
        z = math.cos(math.pi * (i + 0.75) / (order + 0.5))
        dp = 0.0
        for _ in range(60):
            p1 = 1.0
            p2 = 0.0
            for j in range(1, order + 1):
                p3 = p2
                p2 = p1
                p1 = ((2.0 * j - 1.0) * z * p2 - (j - 1.0) * p3) / j
            dp = order * (z * p1 - p2) / (z * z - 1.0)
            z_next = z - p1 / dp
            if abs(z_next - z) <= 1e-16:
                z = z_next
                break
            z = z_next
        w = 2.0 / ((1.0 - z * z) * dp * dp)
        nodes[i] = -z
        nodes[order - 1 - i] = z
        weights[i] = w
        weights[order - 1 - i] = w
    return tuple(nodes), tuple(weights)


def _gauss_legendre_interval(
    a: float,
    b: float,
    fn: Callable[[float], float],
    order: int = 32,
) -> float:
    """Gauss-Legendre with geometric ratio<=4 subdivision for near-zero positive endpoints."""
    nodes, weights = _gauss_legendre_nodes_weights(order)
    total = 0.0
    cur = a
    while cur < b:
        nxt = min(b, cur * 4.0) if (b / cur > 4.0) else b
        half = 0.5 * (nxt - cur)
        mid = 0.5 * (cur + nxt)
        acc = 0.0
        for node, weight in zip(nodes, weights):
            acc += weight * float(fn(mid + half * node))
        total += half * acc
        if nxt == b:
            break
        cur = nxt
    return total


def _tanh_sinh_zero_endpoint(
    b: float,
    fn: Callable[[float], float],
    h: float = 0.025,
    k_max: int = 260,
) -> float:
    """Double-exponential tanh-sinh quadrature on (0, b] for singular endpoints."""
    acc = 0.0
    half_pi = 0.5 * math.pi
    for k in range(-k_max, k_max + 1):
        kh = k * h
        u = half_pi * math.sinh(kh)
        if u < -345.0 or u > 300.0:
            continue
        e = math.exp(-2.0 * abs(u))
        tau = (b * e / (1.0 + e)) if u < 0.0 else (b / (1.0 + e))
        if tau <= 0.0 or tau >= b:
            continue
        dtau_dk = b * (2.0 * e / ((1.0 + e) ** 2)) * (half_pi * math.cosh(kh)) * h
        acc += float(fn(tau)) * dtau_dk
    return acc


def integrate_layer_cake_piecewise(
    probs: Sequence[float],
    phi_prime: Callable[[float], float],
    order: int = 32,
    *,
    normalize: bool = False,
    breakpoints: Sequence[float] = (),
) -> float:
    """Integrate int_0^1 phi'(tau) A_tau(p) d(tau) piecewise over sorted breakpoints."""
    p = _validate_simplex(probs, normalize=normalize)
    t_sorted = sorted(p)
    n = len(t_sorted)
    max_p = t_sorted[-1]

    # Collect all sorted probability breakpoints plus optional user split points in (0, max_p].
    split_set = {t for t in t_sorted if t > 0.0}
    for bp in breakpoints:
        bp_f = float(bp)
        if not math.isfinite(bp_f) or bp_f < 0.0 or bp_f > 1.0:
            raise ValueError(f"breakpoint must be finite in [0, 1], got {bp!r}")
        if 0.0 < bp_f < max_p:
            split_set.add(bp_f)
    sorted_splits = sorted(split_set)

    total = 0.0
    prev_t = 0.0
    idx = 0
    for curr_t in sorted_splits:
        while idx < n and t_sorted[idx] <= prev_t:
            idx += 1
        level = n - idx
        if level > 0 and curr_t > prev_t:
            if prev_t == 0.0:
                seg = _tanh_sinh_zero_endpoint(curr_t, phi_prime)
            else:
                seg = _gauss_legendre_interval(prev_t, curr_t, phi_prime, order=order)
            total += level * seg
        prev_t = curr_t
    return total


def is_majorized_by(
    p: Sequence[float],
    q: Sequence[float],
    *,
    tol: float = 1e-12,
    normalize: bool = False,
) -> bool:
    """Check whether p is majorized by q (p <= q in Lorenz/partial-sum order)."""
    pv = _validate_simplex(p, normalize=normalize)
    qv = _validate_simplex(q, normalize=normalize)
    if len(pv) != len(qv):
        raise ValueError(f"Vectors must have equal length, got {len(pv)} vs {len(qv)}")
    ps = sorted(pv, reverse=True)
    qs = sorted(qv, reverse=True)
    sum_p = 0.0
    sum_q = 0.0
    for a, b in zip(ps, qs):
        sum_p += a
        sum_q += b
        if sum_p > sum_q + tol:
            return False
    return abs(sum_p - sum_q) <= tol


def phi_band(u: float, tau_min: float, tau_max: float) -> float:
    """Canonical Bandpass antiderivative phi_band(u) = max(0, min(u, tau_max) - tau_min)."""
    if not (math.isfinite(tau_min) and math.isfinite(tau_max)):
        raise ValueError("tau_min and tau_max must be finite")
    if not (0.0 < tau_min < tau_max <= 1.0):
        raise ValueError(f"Require 0 < tau_min < tau_max <= 1.0, got ({tau_min}, {tau_max})")
    if not math.isfinite(u) or u < 0.0:
        raise ValueError(f"u must be finite and >= 0.0, got {u!r}")
    return max(0.0, min(u, tau_max) - tau_min)


def k_band(
    probs: Sequence[float],
    tau_min: float,
    tau_max: float,
    *,
    normalize: bool = False,
) -> float:
    """Mesoscopic Bandpass Creativity Functional K_band(p) = int_{tau_min}^{tau_max} A_tau(p) d(tau)."""
    return layer_cake_functional(
        probs,
        lambda u: phi_band(u, tau_min, tau_max),
        normalize=normalize,
    )


def bandpass_tsallis_entropy(
    probs: Sequence[float],
    alpha: float = 1.75,
    tau_max: float = 0.25,
    *,
    normalize: bool = False,
) -> float:
    """Exact layer-cake integral int_0^{tau_max} ((1 - alpha*tau^(alpha-1)) / (alpha - 1)) A_tau(p) d(tau)."""
    if not math.isfinite(alpha) or alpha <= 1.0:
        raise ValueError(f"alpha must be finite and > 1.0, got {alpha!r}")
    if not math.isfinite(tau_max) or not (0.0 < tau_max <= 1.0):
        raise ValueError(f"tau_max must be finite in (0, 1], got {tau_max!r}")
    am1 = alpha - 1.0

    def phi_capped(u: float) -> float:
        c_u = min(u, tau_max)
        if c_u <= 0.0:
            return 0.0
        return (c_u - (c_u ** alpha)) / am1

    return layer_cake_functional(probs, phi_capped, normalize=normalize)


def tail_leak(
    probs: Sequence[float],
    tau_min: float,
    *,
    normalize: bool = False,
) -> float:
    """Total strictly positive probability mass leaking below noise floor tau_min."""
    if not math.isfinite(tau_min) or tau_min < 0.0:
        raise ValueError(f"tau_min must be finite and >= 0.0, got {tau_min!r}")
    p = _validate_simplex(probs, normalize=normalize)
    return math.fsum(v for v in p if 0.0 < v < tau_min)


def _water_fill(Q: list[float], tau_max: float) -> tuple[list[float], float]:
    """Deterministic lam -> 0 water-filling of highest-Q coordinates up to tau_max."""
    n = len(Q)
    probs = [0.0] * n
    remaining = 1.0
    groups: list[tuple[float, list[int]]] = []
    idx_sorted = sorted(range(n), key=lambda i: Q[i], reverse=True)
    for idx in idx_sorted:
        val = Q[idx]
        if not groups or val < groups[-1][0]:
            groups.append((val, [idx]))
        else:
            groups[-1][1].append(idx)

    water_level = Q[idx_sorted[-1]]
    for val, idxs in groups:
        if remaining <= 0.0:
            break
        cap = len(idxs) * tau_max
        if remaining >= cap - 1e-15:
            alloc = min(tau_max, remaining / len(idxs))
            for idx in idxs:
                probs[idx] = alloc
            remaining -= alloc * len(idxs)
            water_level = val
        else:
            alloc = remaining / len(idxs)
            for idx in idxs:
                probs[idx] = alloc
            remaining = 0.0
            water_level = val
            break
    if remaining > 0.0:
        # Handle tiny floating remainder inside the last active tier without exceeding tau_max.
        for val, idxs in groups:
            for idx in idxs:
                headroom = tau_max - probs[idx]
                if headroom > 0.0:
                    add = min(headroom, remaining)
                    probs[idx] += add
                    remaining -= add
                    if remaining <= 0.0:
                        break
            if remaining <= 0.0:
                break
    return probs, water_level


def _compute_kkt_residual_shifted(
    qs: list[float],
    probs: list[float],
    nu: float,
    alpha: float,
    lam: float,
    tau_max: float,
) -> float:
    """Cancellation-free KKT stationarity residual in shifted O(1) coordinates."""
    am1 = alpha - 1.0
    if lam == 0.0:
        max_res = 0.0
        for q_s, p_val in zip(qs, probs):
            gx = q_s - nu
            if p_val <= 0.0:
                res = max(0.0, gx)
            elif p_val >= tau_max - 1e-15 and tau_max < 1.0 + 1e-15:
                res = max(0.0, -gx)
            else:
                res = abs(gx)
            if res > max_res:
                max_res = res
        return max_res

    c = am1 / (alpha * lam)
    max_res = 0.0
    for q_s, p_val in zip(qs, probs):
        if p_val <= 0.0:
            arg = c * (q_s - nu)
            if arg > -1.0 and (math.log1p(arg) / am1) < -745.0:
                # Exact interior root exp(log1p(arg)/am1) < 5e-324 underflows float64 cleanly to 0.0.
                res = 0.0
            else:
                gx = q_s - nu + (alpha * lam) / am1
                res = max(0.0, gx)
        elif p_val >= tau_max - 1e-15 and tau_max < 1.0 + 1e-15:
            scale_t = (alpha * lam) * (math.expm1(am1 * math.log(tau_max)) / am1)
            gx = q_s - scale_t - nu
            res = max(0.0, -gx)
        else:
            scale_p = (alpha * lam) * (math.expm1(am1 * math.log(p_val)) / am1)
            gx = q_s - scale_p - nu
            res = abs(gx)
        if res > max_res:
            max_res = res
    return max_res


def _resolve_plateau_probs(
    qs: list[float],
    probs: list[float],
    alpha: float,
    lam: float,
    tau_max: float,
) -> tuple[list[float], float]:
    """Resolve ultra-small-lambda plateau splits where (0, tau_max) is narrower than 1 ULP of nu."""
    n = len(qs)
    am1 = alpha - 1.0
    expm1_tmax = math.expm1(am1 * math.log(tau_max))
    out = list(probs)
    err = math.fsum(out) - 1.0
    interior_tier_q: float | None = None
    interior_p = 0.0

    if err < 0.0:
        for _ in range(n):
            err = math.fsum(out) - 1.0
            if abs(err) <= 1e-13:
                break
            free = [idx for idx in range(n) if out[idx] < tau_max]
            if not free:
                break
            best_q = max(qs[idx] for idx in free)
            tier = [idx for idx in free if qs[idx] == best_q]
            sum_other = math.fsum(out[idx] for idx in range(n) if idx not in tier)
            p_tier = max(0.0, min(tau_max, (1.0 - sum_other) / len(tier)))
            for idx in tier:
                out[idx] = p_tier
            if 0.0 < p_tier < tau_max:
                interior_tier_q = best_q
                interior_p = p_tier
                break
    elif err > 0.0:
        for _ in range(n):
            err = math.fsum(out) - 1.0
            if abs(err) <= 1e-13:
                break
            active = [idx for idx in range(n) if out[idx] > 0.0]
            if not active:
                break
            low_q = min(qs[idx] for idx in active)
            tier = [idx for idx in active if qs[idx] == low_q]
            sum_other = math.fsum(out[idx] for idx in range(n) if idx not in tier)
            p_tier = max(0.0, min(tau_max, (1.0 - sum_other) / len(tier)))
            for idx in tier:
                out[idx] = p_tier
            if 0.0 < p_tier < tau_max:
                interior_tier_q = low_q
                interior_p = p_tier
                break

    if interior_tier_q is not None:
        nu = interior_tier_q - (alpha * lam) * (math.expm1(am1 * math.log(interior_p)) / am1)
    else:
        capped_qs = [qs[i] for i in range(n) if out[i] >= tau_max - 1e-15]
        zero_qs = [qs[i] for i in range(n) if out[i] <= 0.0]
        if capped_qs and zero_qs:
            nu_hi_feas = min(capped_qs) - (alpha * lam) * (expm1_tmax / am1)
            nu_lo_feas = max(zero_qs) + (alpha * lam) / am1
            nu = 0.5 * (nu_lo_feas + nu_hi_feas)
        elif capped_qs:
            nu = min(capped_qs) - (alpha * lam) * (expm1_tmax / am1)
        else:
            nu = max(qs) + (alpha * lam) / am1
    return out, nu


def solve_capped_tsallis(
    Q: Sequence[float],
    alpha: float = 1.75,
    lam: float = 0.35,
    tau_max: float = 0.25,
) -> PolicyResult:
    """Exact Capped-Tsallis Variational Optimal Policy p*(x) via shift-invariant dual bisection."""
    q_vec = _validate_finite_vector(Q, "Q")
    n = len(q_vec)
    if isinstance(alpha, bool) or not math.isfinite(alpha) or alpha <= 1.0:
        raise ValueError(f"alpha must be finite and > 1.0, got {alpha!r}")
    if isinstance(lam, bool) or not math.isfinite(lam) or lam < 0.0:
        raise ValueError(f"lam must be finite and >= 0.0, got {lam!r}")
    if (
        isinstance(tau_max, bool)
        or not math.isfinite(tau_max)
        or tau_max > 1.0
        or tau_max * n < 1.0 - 1e-12
    ):
        raise ValueError(
            f"tau_max must satisfy 1/|X| <= tau_max <= 1.0 (|X|={n}), got {tau_max!r}"
        )

    q_max = max(q_vec)
    qs = [q - q_max for q in q_vec]

    if tau_max * n <= 1.0 + 1e-12:
        probs = [1.0 / n] * n
        nu = min(qs)
        mu = q_max + nu - (alpha * lam / (alpha - 1.0) if lam > 0.0 else 0.0)
        exp_q = math.fsum(p * q for p, q in zip(probs, q_vec))
        ent = bandpass_tsallis_entropy(probs, alpha=alpha, tau_max=tau_max)
        obj = exp_q + lam * ent
        kkt = _compute_kkt_residual_shifted(qs, probs, nu, alpha, lam, tau_max)
        return PolicyResult(
            probs=probs,
            mu=mu,
            nu=nu,
            expected_q=exp_q,
            objective_value=obj,
            kkt_max_residual=kkt,
            sum_error=abs(math.fsum(probs) - 1.0),
            support_size=sum(1 for p in probs if p > 0.0),
            cliche_capped_count=sum(1 for p in probs if p >= tau_max - 1e-12),
        )

    if lam == 0.0:
        probs, mu = _water_fill(q_vec, tau_max)
        nu = mu - q_max
        exp_q = math.fsum(p * q for p, q in zip(probs, q_vec))
        ent = bandpass_tsallis_entropy(probs, alpha=alpha, tau_max=tau_max)
        obj = exp_q + lam * ent
        kkt = _compute_kkt_residual_shifted(qs, probs, nu, alpha, 0.0, tau_max)
        return PolicyResult(
            probs=probs,
            mu=mu,
            nu=nu,
            expected_q=exp_q,
            objective_value=obj,
            kkt_max_residual=kkt,
            sum_error=abs(math.fsum(probs) - 1.0),
            support_size=sum(1 for p in probs if p > 0.0),
            cliche_capped_count=sum(1 for p in probs if p >= tau_max - 1e-12),
        )

    am1 = alpha - 1.0
    c = am1 / (alpha * lam)
    expm1_tmax = math.expm1(am1 * math.log(tau_max))
    nu_lo = min(qs) - expm1_tmax / c - 1.0
    nu_hi = max(qs) + 1.0 / c + 1.0

    def eval_shifted(q_anchor: float, s_offset: float) -> list[float]:
        out = [0.0] * n
        for idx, q_val in enumerate(qs):
            arg = c * ((q_val - q_anchor) - s_offset)
            if arg <= -1.0:
                out[idx] = 0.0
            elif arg >= expm1_tmax:
                out[idx] = tau_max
            else:
                out[idx] = min(tau_max, math.exp(math.log1p(arg) / am1))
        return out

    nu = 0.5 * (nu_lo + nu_hi)
    probs = eval_shifted(0.0, nu)
    for _ in range(128):
        mid = 0.5 * (nu_lo + nu_hi)
        cand = eval_shifted(0.0, mid)
        s_mid = math.fsum(cand)
        if s_mid == 1.0 and all(px == 0.0 or px == tau_max for px in cand):
            nu = mid
            probs = cand
            break
        if s_mid > 1.0:
            nu_lo = mid
        else:
            nu_hi = mid
    else:
        nu = 0.5 * (nu_lo + nu_hi)
        probs = eval_shifted(0.0, nu)

    err = math.fsum(probs) - 1.0

    if abs(err) > 1e-13:
        interior = [idx for idx, p_val in enumerate(probs) if 0.0 < p_val < tau_max]
        if interior:
            q_anchor = qs[interior[0]]
            s_offset = nu - q_anchor
            interior_qs = [qs[idx] for idx in interior]
            if max(interior_qs) == min(interior_qs):
                sum_fixed = math.fsum(
                    p_val for idx, p_val in enumerate(probs) if idx not in interior
                )
                p_int = max(0.0, min(tau_max, (1.0 - sum_fixed) / len(interior)))
                for idx in interior:
                    probs[idx] = p_int
                if 0.0 < p_int < tau_max:
                    nu = q_anchor - (alpha * lam) * (math.expm1(am1 * math.log(p_int)) / am1)
            else:
                for _ in range(20):
                    err = math.fsum(probs) - 1.0
                    if abs(err) <= 1e-15:
                        break
                    deriv = 0.0
                    for p_val in probs:
                        if 0.0 < p_val < tau_max:
                            deriv -= (1.0 / (alpha * lam)) * (p_val ** (2.0 - alpha))
                    if deriv == 0.0 or not math.isfinite(deriv):
                        break
                    step = -err / deriv
                    cand_probs = eval_shifted(q_anchor, s_offset + step)
                    cand_err = math.fsum(cand_probs) - 1.0
                    damp = 1.0
                    while abs(cand_err) > abs(err) and damp > 1e-6:
                        damp *= 0.5
                        cand_probs = eval_shifted(q_anchor, s_offset + damp * step)
                        cand_err = math.fsum(cand_probs) - 1.0
                    s_offset += damp * step
                    probs = cand_probs
                nu = q_anchor + s_offset

                # Sub-ULP nu quantization correction across interior coordinates (alpha >= 5 etc.).
                err = math.fsum(probs) - 1.0
                if abs(err) > 1e-13:
                    interior_after = [idx for idx, p_val in enumerate(probs) if 0.0 < p_val < tau_max]
                    if interior_after:
                        log_w = [(2.0 - alpha) * math.log(probs[idx]) for idx in interior_after]
                        max_lw = max(log_w)
                        weights = [math.exp(lw - max_lw) for lw in log_w]
                        sum_w = math.fsum(weights)
                        if sum_w > 0.0:
                            deltas = [-err * (w / sum_w) for w in weights]
                            if all(0.0 < probs[idx] + dp < tau_max for idx, dp in zip(interior_after, deltas)):
                                for idx, dp in zip(interior_after, deltas):
                                    probs[idx] += dp

    err = math.fsum(probs) - 1.0
    if abs(err) > 1e-12:
        probs, nu = _resolve_plateau_probs(qs, probs, alpha, lam, tau_max)

    mu = q_max + nu - alpha * lam / am1
    exp_q = math.fsum(p_val * q_val for p_val, q_val in zip(probs, q_vec))
    ent = bandpass_tsallis_entropy(probs, alpha=alpha, tau_max=tau_max)
    obj = exp_q + lam * ent
    kkt = _compute_kkt_residual_shifted(qs, probs, nu, alpha, lam, tau_max)
    sum_err = abs(math.fsum(probs) - 1.0)
    return PolicyResult(
        probs=probs,
        mu=mu,
        nu=nu,
        expected_q=exp_q,
        objective_value=obj,
        kkt_max_residual=kkt,
        sum_error=sum_err,
        support_size=sum(1 for p_val in probs if p_val > 0.0),
        cliche_capped_count=sum(1 for p_val in probs if p_val >= tau_max - 1e-12),
    )


def check_abstain_gate(probs: Sequence[float], tau_min: float) -> AbstainGateResult:
    """Safety Abstain Gate: abstain and widen exploration when A_{tau_min}(p) == 0."""
    a_val = accessible_volume(probs, tau_min)
    if a_val == 0:
        return AbstainGateResult(
            abstain=True,
            action="ABSTAIN_AND_WIDEN",
            a_tau_min=0,
            tau_min=tau_min,
            recommendation=(
                f"Zero viable candidates cleared craft floor tau_min={tau_min:.6g}; "
                "abstain and widen exploration rather than shipping mediocrity."
            ),
        )
    return AbstainGateResult(
        abstain=False,
        action="PROCEED",
        a_tau_min=a_val,
        tau_min=tau_min,
        recommendation=f"{a_val} candidate(s) cleared craft floor tau_min={tau_min:.6g}.",
    )


def step_trajectory_policy(
    Q: Sequence[float],
    step: int,
    t_bridge: int = 3,
    t_horizon: int = 6,
    *,
    k_target: int = 5,
    rho: float = 0.08,
    alpha_diverge: float = 1.65,
    lam_base: float = 0.35,
    verification_margin: float = 0.35,
    craft_floor: float | None = None,
    prev_probs: Sequence[float] | None = None,
) -> TrajectoryStepResult:
    """Execute one step of closed-loop Diverge -> Crystallize trajectory control."""
    q_vec = _validate_finite_vector(Q, "Q")
    n = len(q_vec)
    if isinstance(step, bool) or step < 0:
        raise ValueError(f"step must be >= 0, got {step!r}")
    if isinstance(t_bridge, bool) or isinstance(t_horizon, bool) or t_bridge < 0 or t_horizon < t_bridge:
        raise ValueError(f"Require 0 <= t_bridge <= t_horizon, got ({t_bridge!r}, {t_horizon!r})")
    if isinstance(k_target, bool) or k_target < 1:
        raise ValueError(f"k_target must be >= 1, got {k_target!r}")
    if isinstance(rho, bool) or not math.isfinite(rho) or not (0.05 <= rho <= 0.12):
        raise ValueError(f"rho must lie in [0.05, 0.12], got {rho!r}")
    if isinstance(alpha_diverge, bool) or not math.isfinite(alpha_diverge) or not (1.5 <= alpha_diverge <= 2.0):
        raise ValueError(f"alpha_diverge must lie in [1.5, 2.0], got {alpha_diverge!r}")
    if isinstance(lam_base, bool) or not math.isfinite(lam_base) or lam_base < 0.0:
        raise ValueError(f"lam_base must be finite and >= 0.0, got {lam_base!r}")
    if isinstance(verification_margin, bool) or not math.isfinite(verification_margin) or verification_margin < 0.0:
        raise ValueError(f"verification_margin must be finite and >= 0.0, got {verification_margin!r}")
    if craft_floor is not None and (
        isinstance(craft_floor, bool) or not math.isfinite(craft_floor) or not (0.0 <= craft_floor <= 1.0)
    ):
        raise ValueError(f"craft_floor must be finite in [0.0, 1.0], got {craft_floor!r}")

    q_sorted = sorted(q_vec, reverse=True)
    evidence_gap = (q_sorted[0] - q_sorted[1]) if n >= 2 else float("inf")
    deliberation_required = False

    if step <= t_bridge:
        stage = "diverge"
        sub_stage = "concept" if step <= t_bridge // 2 else "draft"
        alpha_t = alpha_diverge
        if prev_probs is not None:
            p_ref = _validate_simplex(prev_probs)
        else:
            init_cap = min(1.0, max(1.0 / n, 0.25))
            p_ref = solve_capped_tsallis(q_vec, alpha=alpha_t, lam=lam_base, tau_max=init_cap).probs
        tau_min_ref = rho * max(p_ref)
        a_floor = accessible_volume(p_ref, tau_min_ref)
        if a_floor < k_target:
            tau_max_t = max(1.0 / n, min(0.25, 2.0 / k_target))
        else:
            tau_max_t = max(1.0 / n, 0.25)
        tau_max_t = min(1.0, tau_max_t)
        lam_t = lam_base
    else:
        stage = "crystallize"
        sub_stage = "polish"
        progress = min(1.0, (step - t_bridge) / max(1, t_horizon - t_bridge))
        if evidence_gap >= verification_margin:
            tau_max_t = 1.0 if step >= t_horizon else min(1.0, max(1.0 / n, 0.25 + 0.75 * progress))
            lam_t = 0.0 if step >= t_horizon else max(0.0, lam_base * (1.0 - progress))
            alpha_t = alpha_diverge + (2.0 - alpha_diverge) * progress
        else:
            deliberation_required = True
            tau_max_t = min(1.0, max(1.0 / n, min(0.35, 2.0 / k_target)))
            lam_t = lam_base
            alpha_t = alpha_diverge
        # Reference count at craft floor from previous or current pre-check
        p_ref = _validate_simplex(prev_probs) if prev_probs is not None else [1.0 / n] * n
        a_floor = accessible_volume(p_ref, rho * max(p_ref))

    policy = solve_capped_tsallis(q_vec, alpha=alpha_t, lam=lam_t, tau_max=tau_max_t)
    tau_min_dynamic = rho * max(policy.probs)
    effective_floor = craft_floor if craft_floor is not None else tau_min_dynamic
    gate = check_abstain_gate(policy.probs, effective_floor)
    return TrajectoryStepResult(
        step=step,
        stage=stage,
        sub_stage=sub_stage,
        alpha_t=alpha_t,
        lam_t=lam_t,
        tau_min_t=effective_floor,
        tau_max_t=tau_max_t,
        evidence_gap=evidence_gap,
        deliberation_required=deliberation_required,
        a_floor=a_floor,
        a_craft=gate.a_tau_min,
        policy=policy,
        abstain_gate=gate,
    )


def run_trajectory(
    Q: Sequence[float],
    *,
    t_bridge: int = 3,
    t_horizon: int = 6,
    k_target: int = 5,
    rho: float = 0.08,
    alpha_diverge: float = 1.65,
    lam_base: float = 0.35,
    verification_margin: float = 0.35,
    craft_floor: float | None = None,
) -> dict[str, Any]:
    """Run full closed-loop Diverge -> Crystallize trajectory across steps 0..t_horizon."""
    steps: list[TrajectoryStepResult] = []
    prev: list[float] | None = None
    for step in range(t_horizon + 1):
        res = step_trajectory_policy(
            Q,
            step=step,
            t_bridge=t_bridge,
            t_horizon=t_horizon,
            k_target=k_target,
            rho=rho,
            alpha_diverge=alpha_diverge,
            lam_base=lam_base,
            verification_margin=verification_margin,
            craft_floor=craft_floor,
            prev_probs=prev,
        )
        steps.append(res)
        prev = res.policy.probs

    final_step = steps[-1]
    return {
        "t_bridge": t_bridge,
        "t_horizon": t_horizon,
        "steps": [s.to_dict() for s in steps],
        "final_stage": final_step.sub_stage,
        "final_probs": final_step.policy.probs,
        "final_expected_q": final_step.policy.expected_q,
        "abstained": any(s.abstain_gate.abstain for s in steps),
        "deliberation_required_any": any(s.deliberation_required for s in steps),
        "constitutional": constitutional_metadata(),
    }


def _policy_metrics(
    probs: list[float],
    q_vec: list[float],
    tau_min: float,
    tau_max: float,
) -> dict[str, Any]:
    return {
        "expected_q": math.fsum(p * q for p, q in zip(probs, q_vec)),
        "k_band": k_band(probs, tau_min, tau_max),
        "tail_leak": tail_leak(probs, tau_min),
        "tail_leak_pct": 100.0 * tail_leak(probs, tau_min),
        "a_tau_min": accessible_volume(probs, tau_min),
        "p_max": max(probs),
        "support_size": sum(1 for p in probs if p > 0.0),
    }


def run_pareto_benchmark(
    Q: Sequence[float] | None = None,
    *,
    tau_min: float = 0.018,
    tau_max: float = 0.22,
    alpha: float = 1.75,
    lam: float = 0.35,
    rho: float = 0.08,
) -> dict[str, Any]:
    """Compare Softmax (T=1.0, T=2.5), Min-p, Sparsemax, and Bandpass Optimal p* on Zipfian Q."""
    if Q is None:
        q_vec = [2.5 / ((i + 1) ** 0.7) for i in range(60)]
    else:
        q_vec = _validate_finite_vector(Q, "Q")

    p_soft_1 = softmax_from_logits(q_vec, temperature=1.0)
    p_soft_25 = softmax_from_logits(q_vec, temperature=2.5)
    min_p_thresh = rho * max(p_soft_1)
    kept = [p if p >= min_p_thresh else 0.0 for p in p_soft_1]
    p_min_p = normalize_probs(kept) if math.fsum(kept) > 0.0 else p_soft_1
    p_sparse = solve_capped_tsallis(q_vec, alpha=2.0, lam=lam, tau_max=1.0).probs
    p_bandpass = solve_capped_tsallis(q_vec, alpha=alpha, lam=lam, tau_max=tau_max).probs

    policies = {
        "softmax_t1": _policy_metrics(p_soft_1, q_vec, tau_min, tau_max),
        "softmax_t2_5": _policy_metrics(p_soft_25, q_vec, tau_min, tau_max),
        "min_p": _policy_metrics(p_min_p, q_vec, tau_min, tau_max),
        "sparsemax_entmax": _policy_metrics(p_sparse, q_vec, tau_min, tau_max),
        "bandpass_p_star": _policy_metrics(p_bandpass, q_vec, tau_min, tau_max),
    }
    return {
        "vocab_size": len(q_vec),
        "tau_min": tau_min,
        "tau_max": tau_max,
        "alpha": alpha,
        "lam": lam,
        "rho": rho,
        "policies": policies,
        "equations": CANONICAL_EQUATIONS,
        "constitutional": constitutional_metadata(),
    }
