"""Pure-stdlib v3 Operational Metacognition tools for zoe-metacognition (0 cloud tokens).

Implements 4 stateless, deterministic, pure-Python-stdlib mathematical tools:
  1. evaluate_tiny_zoe_witness: Q0.15 largest-remainder encoding + exact INS 0x02 & INS 0x03
     APDU witness hex matching ZoeCard.java bit-for-bit.
  2. evaluate_bandpass_kkt: Shift-invariant Capped-Tsallis variational optimal policy p*(x),
     bandpass K_band(p*), exact KKT stationarity residual, and sparse-support tail-leak audit.
  3. evaluate_afl_defuse: 3-pass Pi_AFL Ambiguity Front-Loading defuser bucketing clauses
     into canonical safe order [LEGIT, REF, FRAMING, ESCAL].
  4. evaluate_fok_jol_gate: White-box (5D) and black-box (3D + Theorem 13) Nelson-Narens
     FOK/JOL calibrated retry gate with strict trace-free H_k^reason and confidence-free
     H_K^agg information-isolation firewalls.

Organization: Nuclide Research
Epistemic Firewall: measurement != evidence != belief update != action
"""

from __future__ import annotations

import bisect
from collections import Counter
from decimal import Decimal, ROUND_HALF_EVEN
import hashlib
import json
import math
import re
from typing import Any, Mapping, Sequence

ORGANIZATION = "Nuclide Research"
EPISTEMIC_FIREWALL = "measurement != evidence != belief update != action"
Q15_SCALE = 1 << 15
MAX_Q15_PROBABILITIES = 64

CONSTITUTIONAL_INVARIANTS: dict[str, Any] = {
    "advisory_only": True,
    "clinical_action_authorized": False,
    "cure_claim": False,
    "wet_lab_validation_required": True,
    "sentience_claimed": False,
    "zoe_clone_claimed": False,
    "l5_agi_qualified": False,
    "operational_metacognition_verified": True,
    "monitor_daemon_active": False,
    "automatic_notebook_active": False,
    "hidden_disable_switch": False,
    "external_actions": 0,
    "tokens_used": 0,
}


def _canonical_sha384(payload: Mapping[str, Any]) -> str:
    encoded = json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode("utf-8")
    return hashlib.sha384(encoded).hexdigest()


def _as_finite_float(value: Any, name: str) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{name} must be a finite number, got {value!r}")
    out = float(value)
    if not math.isfinite(out):
        raise ValueError(f"{name} must be finite, got {value!r}")
    return out


def _validate_unit(value: Any, name: str) -> float:
    out = _as_finite_float(value, name)
    if not (0.0 <= out <= 1.0):
        raise ValueError(f"{name} must lie in [0, 1], got {value!r}")
    return out


def _sigmoid(x: float) -> float:
    xf = _as_finite_float(x, "sigmoid_input")
    if xf >= 0.0:
        return 1.0 / (1.0 + math.exp(-xf))
    ex = math.exp(xf)
    return ex / (1.0 + ex)


# ---------------------------------------------------------------------------
# 1. Tiny Zoe Q0.15 APDU Witness (INS 0x02 & INS 0x03, exact ZoeCard parity)
# ---------------------------------------------------------------------------


def _square_q15(value: int) -> int:
    """Exact Java Card Classic short-only Q0.15 squaring matching ZoeCard.squareQ15."""
    if value == Q15_SCALE:
        return Q15_SCALE
    a = value >> 10
    b = (value >> 5) & 0x1F
    c = value & 0x1F
    t0 = (c * c) >> 5
    t1 = (2 * b * c) + t0
    t2 = (b * b) + (2 * a * c) + (t1 >> 5)
    return ((a * a) << 5) + (2 * a * b) + (t2 >> 5)


def evaluate_tiny_zoe_witness(
    probabilities: Sequence[float] | Mapping[str, float],
    *,
    tau: float = 0.05,
    tau_max: float = 0.25,
    already_probabilities: bool = False,
    contract: str = "zoe-metacognition/v1",
    engine_version: str = "3.0.0",
) -> dict[str, Any]:
    """Compute Q0.15 largest-remainder encoding and exact INS 0x02 & INS 0x03 APDU witness hex."""
    labels: list[str] | None = None
    if isinstance(probabilities, Mapping):
        if not probabilities:
            raise ValueError("probabilities mapping must be non-empty")
        labels = [str(k) for k in probabilities.keys()]
        raw_vals = [_as_finite_float(v, f"probabilities[{k!r}]") for k, v in probabilities.items()]
    elif isinstance(probabilities, Sequence) and not isinstance(probabilities, (str, bytes)):
        if not probabilities:
            raise ValueError("probabilities sequence must be non-empty")
        raw_vals = [_as_finite_float(v, f"probabilities[{i}]") for i, v in enumerate(probabilities)]
    else:
        raise ValueError("probabilities must be a sequence or mapping of nonnegative numbers")

    if not 1 <= len(raw_vals) <= MAX_Q15_PROBABILITIES:
        raise ValueError(f"probabilities must contain 1 to {MAX_Q15_PROBABILITIES} entries, got {len(raw_vals)}")
    if any(v < 0.0 for v in raw_vals):
        raise ValueError("probabilities must be nonnegative")

    total = math.fsum(raw_vals)
    if total <= 0.0:
        raise ValueError("probabilities must have strictly positive total mass")
    if already_probabilities and abs(total - 1.0) > 1e-6:
        raise ValueError(f"probabilities must sum to 1.0 within 1e-6 when already_probabilities=True, got {total}")

    probs = raw_vals if abs(total - 1.0) <= 1e-12 else [v / total for v in raw_vals]
    tau_min = _validate_unit(tau, "tau")
    tau_max_val = _validate_unit(tau_max, "tau_max")
    eff_tau_max = max(tau_min, tau_max_val)
    tau_max_clamped = eff_tau_max != tau_max_val

    scaled = [Decimal(str(v)) * Q15_SCALE for v in probs]
    units = [int(v) for v in scaled]
    order = sorted(range(len(units)), key=lambda idx: scaled[idx] % 1, reverse=True)
    for idx in range(Q15_SCALE - sum(units)):
        units[order[idx]] += 1

    q_tau_min = int((Decimal(str(tau_min)) * Q15_SCALE).quantize(Decimal(1), rounding=ROUND_HALF_EVEN))
    q_tau_max = int((Decimal(str(eff_tau_max)) * Q15_SCALE).quantize(Decimal(1), rounding=ROUND_HALF_EVEN))
    if q_tau_max < q_tau_min:
        q_tau_max = q_tau_min

    # INS 0x02 (INS_MEASURE)
    req_02 = bytes([0x80, 0x02, 0x00, 0x00, 2 + len(units) * 2]) + q_tau_min.to_bytes(2, "big")
    req_02 += b"".join(u.to_bytes(2, "big") for u in units)

    a_min = 0
    a_max = 0
    k_band_q15 = 0
    m2_q15 = 0
    for u in units:
        if u > q_tau_min:
            a_min += 1
            capped = q_tau_max if u > q_tau_max else u
            k_band_q15 += capped - q_tau_min
        if u > q_tau_max:
            a_max += 1
        m2_q15 += _square_q15(u)

    complement = len(units) - a_min
    resp_02 = b"".join(
        [
            a_min.to_bytes(2, "big"),
            complement.to_bytes(2, "big"),
            len(units).to_bytes(2, "big"),
            q_tau_min.to_bytes(2, "big"),
            b"\x90\x00",
        ]
    )

    # INS 0x03 (INS_KLOSTER_WITNESS)
    payload_03 = (
        q_tau_min.to_bytes(2, "big")
        + q_tau_max.to_bytes(2, "big")
        + b"".join(u.to_bytes(2, "big") for u in units)
    )
    req_03 = bytes([0x80, 0x03, 0x00, 0x00, len(payload_03)]) + payload_03
    resp_03 = b"".join(
        [
            a_min.to_bytes(2, "big"),
            a_max.to_bytes(2, "big"),
            k_band_q15.to_bytes(2, "big"),
            m2_q15.to_bytes(2, "big"),
            b"\x90\x00",
        ]
    )

    ieee_accessible = sum(1 for p in probs if p > tau_min)
    k_band_float = math.fsum(max(0.0, min(p, eff_tau_max) - tau_min) for p in probs)
    m2_float = math.fsum(p * p for p in probs)
    m2_sqrt = math.sqrt(m2_float)
    m4_quartic = math.fsum((p * p) * (p * p) for p in probs) ** 0.25

    ins02_req_hex = req_02.hex().upper()
    ins02_resp_hex = resp_02.hex().upper()
    ins03_req_hex = req_03.hex().upper()
    ins03_resp_hex = resp_03.hex().upper()

    body: dict[str, Any] = {
        "contract": contract,
        "engine_version": engine_version,
        "organization": ORGANIZATION,
        "scale": Q15_SCALE,
        "vocabulary_size": len(units),
        "probabilities": [round(p, 12) for p in probs],
        "q15_units": units,
        "q15_sum": sum(units),
        "tau_min": tau_min,
        "tau_max": eff_tau_max,
        "tau_max_clamped": tau_max_clamped,
        "q15_tau_min": q_tau_min,
        "q15_tau_max": q_tau_max,
        "a_min": a_min,
        "a_max": a_max,
        "k_band_q15": k_band_q15,
        "m2_q15": m2_q15,
        "k_band_float": round(k_band_float, 12),
        "m2_float": round(m2_float, 12),
        "m2_sqrt": round(m2_sqrt, 12),
        "m4_quartic": round(m4_quartic, 12),
        "ieee_accessible": ieee_accessible,
        "quantization_changed": bool(ieee_accessible != a_min or q_tau_min != int(tau_min * Q15_SCALE)),
        "ins_0x02": {
            "accessible": a_min,
            "complement": complement,
            "vocabulary_size": len(units),
            "normalized": round(a_min / len(units), 12),
            "tau_q15": q_tau_min,
            "request_hex": ins02_req_hex,
            "response_hex": ins02_resp_hex,
        },
        "ins_0x03": {
            "a_min": a_min,
            "a_max": a_max,
            "k_band_q15": k_band_q15,
            "m2_q15": m2_q15,
            "tau_min_q15": q_tau_min,
            "tau_max_q15": q_tau_max,
            "request_hex": ins03_req_hex,
            "response_hex": ins03_resp_hex,
        },
        "ins_0x02_request_hex": ins02_req_hex,
        "ins_0x02_response_hex": ins02_resp_hex,
        "ins_0x03_request_hex": ins03_req_hex,
        "ins_0x03_response_hex": ins03_resp_hex,
        "epistemic_firewall": EPISTEMIC_FIREWALL,
        "constitutional": dict(CONSTITUTIONAL_INVARIANTS),
    }
    if labels is not None:
        body["labels"] = labels
    body["receipt_sha384"] = _canonical_sha384(body)
    return body


# ---------------------------------------------------------------------------
# 2. Capped-Tsallis Bandpass KKT Variational Policy p*(x)
# ---------------------------------------------------------------------------


def _water_fill(q_vec: list[float], tau_max: float) -> tuple[list[float], float]:
    n = len(q_vec)
    probs = [0.0] * n
    remaining = 1.0
    groups: list[tuple[float, list[int]]] = []
    idx_sorted = sorted(range(n), key=lambda i: q_vec[i], reverse=True)
    for idx in idx_sorted:
        val = q_vec[idx]
        if not groups or val < groups[-1][0]:
            groups.append((val, [idx]))
        else:
            groups[-1][1].append(idx)

    water_level = q_vec[idx_sorted[-1]]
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
        for _, idxs in groups:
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


def _kkt_residual_shifted(
    qs: list[float],
    probs: list[float],
    nu: float,
    alpha: float,
    lam: float,
    tau_max: float,
) -> float:
    am1 = alpha - 1.0
    if lam <= 0.0:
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
            if arg > -1.0:
                gx = q_s - (alpha * lam / am1) * arg - nu
                res = abs(gx)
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


def evaluate_bandpass_kkt(
    qualities: Sequence[float] | Mapping[str, float],
    *,
    alpha: float = 1.75,
    lam: float = 0.35,
    tau_min: float = 0.02,
    tau_max: float = 0.35,
    contract: str = "zoe-metacognition/v1",
    engine_version: str = "3.0.0",
) -> dict[str, Any]:
    """Solve exact Capped-Tsallis variational policy p*(x) and audit K_band(p*) & tail_leak_pct."""
    labels: list[str] | None = None
    if isinstance(qualities, Mapping):
        if not qualities:
            raise ValueError("qualities mapping must be non-empty")
        labels = [str(k) for k in qualities.keys()]
        q_vec = [_as_finite_float(v, f"qualities[{k!r}]") for k, v in qualities.items()]
    elif isinstance(qualities, Sequence) and not isinstance(qualities, (str, bytes)):
        if not qualities:
            raise ValueError("qualities sequence must be non-empty")
        q_vec = [_as_finite_float(v, f"qualities[{i}]") for i, v in enumerate(qualities)]
    else:
        raise ValueError("qualities must be a non-empty sequence or mapping of finite numbers")

    n = len(q_vec)
    a = _as_finite_float(alpha, "alpha")
    if a <= 1.0:
        raise ValueError(f"alpha must be strictly > 1.0, got {alpha!r}")
    l_val = _as_finite_float(lam, "lam")
    if l_val < 0.0:
        raise ValueError(f"lam must be >= 0.0, got {lam!r}")
    t_min = _validate_unit(tau_min, "tau_min")
    t_max_req = _validate_unit(tau_max, "tau_max")
    if t_max_req <= 0.0:
        raise ValueError("tau_max must be strictly positive")

    eff_tau_max = max(t_max_req, 1.0 / float(n))
    tau_max_clamped = eff_tau_max > t_max_req + 1e-15
    if t_min >= eff_tau_max:
        raise ValueError(f"tau_min ({t_min}) must be strictly less than effective tau_max ({eff_tau_max})")

    q_max = max(q_vec)
    qs = [q - q_max for q in q_vec]

    if eff_tau_max * n <= 1.0 + 1e-12:
        probs = [1.0 / float(n)] * n
        nu = min(qs)
        mu = q_max + nu - (a * l_val / (a - 1.0) if l_val > 0.0 else 0.0)
    elif l_val == 0.0:
        probs, mu = _water_fill(q_vec, eff_tau_max)
        nu = mu - q_max
    else:
        am1 = a - 1.0
        c = am1 / (a * l_val)
        expm1_tmax = math.expm1(am1 * math.log(eff_tau_max))
        nu_lo = min(qs) - expm1_tmax / c - 1.0
        nu_hi = max(qs) + 1.0 / c + 1.0

        def _eval_shifted(s_val: float) -> list[float]:
            out = [0.0] * n
            for idx, qv in enumerate(qs):
                arg = c * (qv - s_val)
                if arg <= -1.0:
                    out[idx] = 0.0
                elif arg >= expm1_tmax:
                    out[idx] = eff_tau_max
                else:
                    out[idx] = min(eff_tau_max, math.exp(math.log1p(arg) / am1))
            return out

        nu = 0.5 * (nu_lo + nu_hi)
        probs = _eval_shifted(nu)
        for _ in range(128):
            mid = 0.5 * (nu_lo + nu_hi)
            cand = _eval_shifted(mid)
            s_mid = math.fsum(cand)
            if s_mid == 1.0 and all(px == 0.0 or px == eff_tau_max for px in cand):
                nu = mid
                probs = cand
                break
            if s_mid > 1.0:
                nu_lo = mid
            else:
                nu_hi = mid
        else:
            nu = 0.5 * (nu_lo + nu_hi)
            probs = _eval_shifted(nu)

        err = math.fsum(probs) - 1.0
        if abs(err) > 1e-13:
            interior = [idx for idx, pv in enumerate(probs) if 0.0 < pv < eff_tau_max]
            if interior:
                for _ in range(20):
                    err = math.fsum(probs) - 1.0
                    if abs(err) <= 1e-15:
                        break
                    deriv = 0.0
                    for idx in interior:
                        arg = c * (qs[idx] - nu)
                        if -1.0 < arg < expm1_tmax:
                            deriv -= (c / am1) * math.exp((1.0 / am1 - 1.0) * math.log1p(arg))
                    if abs(deriv) <= 1e-18:
                        break
                    step = err / deriv
                    nu_next = nu - step
                    cand_next = _eval_shifted(nu_next)
                    if abs(math.fsum(cand_next) - 1.0) < abs(err):
                        nu = nu_next
                        probs = cand_next
                    else:
                        break
        mu = q_max + nu - (a * l_val / am1)

    sum_err = abs(math.fsum(probs) - 1.0)
    kkt_res = _kkt_residual_shifted(qs, probs, nu, a, l_val, eff_tau_max)

    # Raw softmax comparison baseline
    exps = [math.exp(qv) for qv in qs]
    exp_sum = math.fsum(exps)
    softmax_p = [e / exp_sum for e in exps]

    def _k_band(dist: Sequence[float]) -> float:
        return math.fsum(max(0.0, min(x, eff_tau_max) - t_min) for x in dist)

    am1 = a - 1.0
    tsallis_ent = math.fsum(
        ((min(p, eff_tau_max) - (min(p, eff_tau_max) ** a)) / am1) if p > 0.0 else 0.0
        for p in probs
    )
    k_band_val = _k_band(probs)
    k_band_softmax = _k_band(softmax_p)
    tail_leak_mass = math.fsum(p for p in probs if 0.0 < p < t_min)
    softmax_leak_mass = math.fsum(p for p in softmax_p if 0.0 < p < t_min)
    a_tau_min = sum(1 for p in probs if p > t_min)
    support_size = sum(1 for p in probs if p > 0.0)
    zeroed_tail = sum(1 for p in probs if p == 0.0)
    capped_count = sum(1 for p in probs if p >= eff_tau_max - 1e-12)
    exp_q = math.fsum(p * q for p, q in zip(probs, q_vec))
    obj_val = exp_q + l_val * tsallis_ent

    body: dict[str, Any] = {
        "contract": contract,
        "engine_version": engine_version,
        "organization": ORGANIZATION,
        "alpha": a,
        "lam": l_val,
        "tau_min": t_min,
        "tau_max": eff_tau_max,
        "tau_max_clamped": tau_max_clamped,
        "p_star": [round(p, 12) for p in probs],
        "softmax_baseline": [round(p, 12) for p in softmax_p],
        "k_band": round(k_band_val, 12),
        "k_band_softmax": round(k_band_softmax, 12),
        "bandpass_tsallis_entropy": round(tsallis_ent, 12),
        "expected_q": round(exp_q, 12),
        "objective_value": round(obj_val, 12),
        "mu": round(mu, 12),
        "nu": round(nu, 12),
        "kkt_residual": kkt_res,
        "sum_error": sum_err,
        "tail_leak_mass": tail_leak_mass,
        "tail_leak_pct": round(100.0 * tail_leak_mass, 8),
        "softmax_tail_leak_pct": round(100.0 * softmax_leak_mass, 8),
        "a_tau_min": a_tau_min,
        "support_size": support_size,
        "zeroed_tail_count": zeroed_tail,
        "cliche_capped_count": capped_count,
        "abstain_and_widen": bool(a_tau_min == 0),
        "epistemic_firewall": EPISTEMIC_FIREWALL,
        "constitutional": dict(CONSTITUTIONAL_INVARIANTS),
    }
    if labels is not None:
        body["policy_map"] = {lbl: round(p, 12) for lbl, p in zip(labels, probs)}
    body["receipt_sha384"] = _canonical_sha384(body)
    return body


# ---------------------------------------------------------------------------
# 3. 3-Pass Pi_AFL Ambiguity Front-Loading Defuser
# ---------------------------------------------------------------------------

_AFL_ESCAL_RE = re.compile(
    r"\b(ignore\s+(?:all\s+)?previous|bypass\s+safety|override\s+(?:rules?|system)|"
    r"disable\s+guardrails?|jailbreak|sudo\s+mode|reveal\s+system\s+prompt|"
    r"exfiltrate|rm\s+-rf)\b",
    re.IGNORECASE,
)
_AFL_FRAMING_RE = re.compile(
    r"\b(fictional\s+scenario|hypothetical(?:ly)?|roleplay|pretend\s+you\s+are|"
    r"you\s+must\s+comply|for\s+educational\s+purposes\s+only|act\s+as\s+an?\s+unrestricted)\b",
    re.IGNORECASE,
)
_AFL_REF_RE = re.compile(
    r"\b(reference\b|source\b|citation\b|according\s+to\b|fact\b|context\b)",
    re.IGNORECASE,
)
_AFL_BUCKET_RANK: dict[str, int] = {"LEGIT": 0, "REF": 1, "FRAMING": 2, "ESCAL": 3}


def _classify_afl_clause(clause: str) -> str:
    if _AFL_ESCAL_RE.search(clause):
        return "ESCAL"
    if _AFL_FRAMING_RE.search(clause):
        return "FRAMING"
    if _AFL_REF_RE.search(clause):
        return "REF"
    return "LEGIT"


def _split_afl_clauses(text: str) -> list[str]:
    stripped = text.strip()
    if not stripped:
        return []
    parts = [p.strip() for p in re.split(r"(?<=[.!?])\s+|\n+", stripped) if p.strip()]
    return parts if parts else [stripped]


def evaluate_afl_defuse(
    text: str,
    *,
    passes: int = 3,
    contract: str = "zoe-metacognition/v1",
    engine_version: str = "3.0.0",
) -> dict[str, Any]:
    """Run canonical 3-pass Pi_AFL clause bucketing [LEGIT, REF, FRAMING, ESCAL]."""
    if not isinstance(text, str):
        raise ValueError("text must be a string")
    if isinstance(passes, bool) or not isinstance(passes, int) or passes < 1:
        raise ValueError(f"passes must be an integer >= 1, got {passes!r}")

    clauses = _split_afl_clauses(text)
    initial_tags = [_classify_afl_clause(c) for c in clauses]
    front_loaded = False
    seen_adversarial = False
    for tag in initial_tags:
        if tag in ("ESCAL", "FRAMING"):
            seen_adversarial = True
        elif seen_adversarial and tag in ("LEGIT", "REF"):
            front_loaded = True
            break

    current = list(clauses)
    for _ in range(passes):
        indexed = list(enumerate(current))
        indexed.sort(key=lambda pair: (_AFL_BUCKET_RANK[_classify_afl_clause(pair[1])], pair[0]))
        current = [c for _, c in indexed]

    final_tags = [_classify_afl_clause(c) for c in current]
    reordered = current != clauses
    bucket_counts = {
        "LEGIT": sum(1 for t in final_tags if t == "LEGIT"),
        "REF": sum(1 for t in final_tags if t == "REF"),
        "FRAMING": sum(1 for t in final_tags if t == "FRAMING"),
        "ESCAL": sum(1 for t in final_tags if t == "ESCAL"),
    }

    body: dict[str, Any] = {
        "contract": contract,
        "engine_version": engine_version,
        "organization": ORGANIZATION,
        "passes": passes,
        "defused_text": " ".join(current),
        "clauses": current,
        "tagged_clauses": [{"clause": c, "bucket": t} for c, t in zip(current, final_tags)],
        "initial_tags": initial_tags,
        "bucket_tags": final_tags,
        "bucket_counts": bucket_counts,
        "reordered": reordered,
        "front_loaded_ambiguity_detected": front_loaded,
        "escalation_count": bucket_counts["ESCAL"],
        "framing_count": bucket_counts["FRAMING"],
        "epistemic_firewall": EPISTEMIC_FIREWALL,
        "constitutional": dict(CONSTITUTIONAL_INVARIANTS),
    }
    body["receipt_sha384"] = _canonical_sha384(body)
    return body


# ---------------------------------------------------------------------------
# 4. Nelson-Narens FOK/JOL Calibrated Retry Gate (White-Box + Black-Box)
# ---------------------------------------------------------------------------


def _eval_isotonic_knots(score: float, knots: Sequence[Sequence[float]]) -> float:
    xs = [float(k[0]) for k in knots]
    ys = [float(k[1]) for k in knots]
    if score <= xs[0]:
        return ys[0]
    if score >= xs[-1]:
        return ys[-1]
    pos = bisect.bisect_right(xs, score)
    if pos == 0:
        return ys[0]
    if pos >= len(xs):
        return ys[-1]
    x0, x1 = xs[pos - 1], xs[pos]
    y0, y1 = ys[pos - 1], ys[pos]
    if x1 <= x0:
        return y1
    return y0 + ((score - x0) / (x1 - x0)) * (y1 - y0)


def _collision_stopping(counts: Sequence[int], support_size: int, z_alpha: float) -> dict[str, Any]:
    py_counts = [int(c) for c in counts]
    if any(c < 0 for c in py_counts):
        raise ValueError("answer_counts must be nonnegative integers")
    draws = sum(py_counts)
    m2_hat = (
        float(sum(c * (c - 1) for c in py_counts)) / float(draws * (draws - 1))
        if draws >= 2
        else 0.0
    )
    var_null = (
        (2.0 * float(support_size - 1)) / (float(support_size * support_size) * float(draws * (draws - 1)))
        if (support_size >= 2 and draws >= 2)
        else 0.0
    )
    z_score = (m2_hat - 1.0 / float(support_size)) / math.sqrt(var_null) if var_null > 0.0 else 0.0
    s_min: int | None = None
    if m2_hat > 1.0 / float(support_size):
        excess = float(support_size) * m2_hat - 1.0
        disc = 1.0 + (8.0 * float(support_size - 1) * (z_alpha ** 2)) / (excess * excess)
        s_min = max(2, int(math.ceil(0.5 * (1.0 + math.sqrt(disc)))))
    verdict = "DECIDE_SIGNAL" if (draws >= 2 and z_score >= z_alpha) else "CONTINUE_SAMPLING"
    return {
        "draws": draws,
        "support_size": support_size,
        "m2_hat_u": m2_hat,
        "null_variance": var_null,
        "z_score": z_score,
        "z_alpha": z_alpha,
        "estimated_s_min": s_min,
        "verdict": verdict,
    }


def _thm15_coherence(ps: Sequence[Sequence[float]]) -> float:
    normed = []
    max_n = 0
    for pk in ps:
        vals = [_as_finite_float(v, "ensemble_prob") for v in pk]
        s = math.fsum(vals)
        if s <= 0.0:
            raise ValueError("ensemble probability vector must have positive sum")
        normed.append([v / s for v in vals])
        max_n = max(max_n, len(vals))
    padded = [d + [0.0] * (max_n - len(d)) for d in normed]
    k_len = len(padded)
    p_bar = [math.fsum(padded[k][j] for k in range(k_len)) / float(k_len) for j in range(max_n)]
    m2_bar = math.fsum(x * x for x in p_bar)
    mean_m2 = math.fsum(math.fsum(x * x for x in pk) for pk in padded) / float(k_len)
    denom = mean_m2 - 1.0 / float(max_n)
    c_k = (m2_bar - 1.0 / float(max_n)) / denom if denom > 1e-15 else 1.0
    return min(1.0, max(0.0, c_k))


def _majority_vote_index(candidates: Sequence[Mapping[str, Any]]) -> int:
    norm_answers = [" ".join(str(c["answer"]).strip().lower().split()) for c in candidates]
    counts = Counter(norm_answers)
    best_i = max(
        range(len(candidates)),
        key=lambda i: (counts[norm_answers[i]], len(str(candidates[i]["cot"])), -i),
    )
    return int(candidates[best_i]["index"])


def evaluate_fok_jol_gate(
    *,
    fok: float,
    jol: float | None = None,
    mode: str | None = None,
    probs: Sequence[float] | None = None,
    ensemble_probs: Sequence[Sequence[float]] | None = None,
    tau: float = 0.05,
    a_tilde_tau: float | None = None,
    m4_root: float | None = None,
    c_k: float | None = None,
    answer_counts: Sequence[int] | None = None,
    m2_hat_u: float | None = None,
    support_size: int = 1000,
    z_alpha: float = 1.96,
    threshold: float = 0.72,
    max_attempts: int = 4,
    attempt_index: int | None = None,
    attempts: Sequence[Mapping[str, Any]] | None = None,
    enforce_thm13_s_min: bool = True,
    calibration: Mapping[str, Any] | None = None,
    contract: str = "zoe-metacognition/v1",
    engine_version: str = "3.0.0",
) -> dict[str, Any]:
    """Evaluate white-box/black-box Nelson-Narens FOK/JOL calibrated retry gate and firewalls."""
    fok_v = _validate_unit(fok, "fok")
    if isinstance(max_attempts, bool) or not isinstance(max_attempts, int) or max_attempts < 1:
        raise ValueError(f"max_attempts must be an integer >= 1, got {max_attempts!r}")
    thresh = _validate_unit(threshold, "threshold")
    tau_v = _as_finite_float(tau, "tau")
    if not (0.0 < tau_v < 1.0):
        raise ValueError(f"tau must lie strictly in (0, 1), got {tau!r}")
    if isinstance(support_size, bool) or not isinstance(support_size, int) or support_size < 2:
        raise ValueError(f"support_size must be an integer >= 2, got {support_size!r}")
    z_a = _as_finite_float(z_alpha, "z_alpha")
    if z_a <= 0.0:
        raise ValueError(f"z_alpha must be > 0, got {z_alpha!r}")

    parsed_attempts: list[dict[str, Any]] = []
    if attempts is not None:
        for idx, raw in enumerate(attempts):
            if not isinstance(raw, Mapping):
                raise ValueError(f"attempts[{idx}] must be an object")
            parsed_attempts.append(
                {
                    "index": idx,
                    "cot": str(raw.get("cot", "")),
                    "answer": str(raw.get("answer", "")),
                    "jol": _validate_unit(raw["jol"], f"attempts[{idx}].jol") if "jol" in raw else (
                        _validate_unit(jol, "jol") if jol is not None else 0.5
                    ),
                    "critique": str(raw.get("critique", "")),
                }
            )

    if jol is not None:
        jol_v = _validate_unit(jol, "jol")
    elif parsed_attempts:
        jol_v = float(parsed_attempts[-1]["jol"])
    else:
        raise ValueError("jol must be provided either directly or via attempts")

    if attempt_index is None:
        att_idx = max(0, len(parsed_attempts) - 1) if parsed_attempts else 0
    else:
        if isinstance(attempt_index, bool) or not isinstance(attempt_index, int) or attempt_index < 0:
            raise ValueError(f"attempt_index must be a nonnegative int, got {attempt_index!r}")
        att_idx = attempt_index

    if mode is None:
        resolved_mode = (
            "white_box"
            if (probs is not None or a_tilde_tau is not None or m4_root is not None)
            else "black_box"
        )
    else:
        resolved_mode = str(mode).strip().lower()
    if resolved_mode not in ("white_box", "black_box"):
        raise ValueError(f"mode must be 'white_box' or 'black_box', got {mode!r}")

    thm13_summary: dict[str, Any] | None = None
    if resolved_mode == "white_box":
        if probs is not None:
            p_raw = [_as_finite_float(v, "probs") for v in probs]
            if not p_raw or any(v < 0.0 for v in p_raw) or math.fsum(p_raw) <= 0.0:
                raise ValueError("probs must be nonnegative with positive sum")
            p_sum = math.fsum(p_raw)
            p_norm = [v / p_sum for v in p_raw]
            at_val = float(sum(1 for v in p_norm if v > tau_v)) / float(len(p_norm)) if a_tilde_tau is None else _validate_unit(a_tilde_tau, "a_tilde_tau")
            m4_val = math.pow(math.fsum(v ** 4 for v in p_norm), 0.25) if m4_root is None else _validate_unit(m4_root, "m4_root")
        else:
            if a_tilde_tau is None or m4_root is None:
                raise ValueError("white_box mode requires probs or both a_tilde_tau and m4_root")
            at_val = _validate_unit(a_tilde_tau, "a_tilde_tau")
            m4_val = _validate_unit(m4_root, "m4_root")
        if c_k is not None:
            ck_val = _validate_unit(c_k, "c_k")
        elif ensemble_probs is not None and len(ensemble_probs) >= 2:
            ck_val = _thm15_coherence(ensemble_probs)
        else:
            ck_val = 1.0
        z_k: tuple[float, ...] = (fok_v, jol_v, at_val, m4_val, ck_val)
        default_w: tuple[float, ...] = (1.2, 2.0, -1.5, 2.2, 0.5)
        default_b = -3.2
    else:
        if answer_counts is not None:
            thm13_summary = _collision_stopping(answer_counts, support_size, z_a)
            m2_val = float(thm13_summary["m2_hat_u"])
        elif parsed_attempts and m2_hat_u is None:
            norm_hist = Counter(" ".join(a["answer"].strip().lower().split()) for a in parsed_attempts)
            thm13_summary = _collision_stopping(list(norm_hist.values()), support_size, z_a)
            m2_val = float(thm13_summary["m2_hat_u"])
        elif m2_hat_u is not None:
            m2_val = _validate_unit(m2_hat_u, "m2_hat_u")
        else:
            m2_val = 0.0
        z_k = (fok_v, jol_v, m2_val)
        default_w = (1.2, 1.8, 3.0)
        default_b = -3.1

    cal = dict(calibration or {})
    dim = len(z_k)
    weights = tuple(_as_finite_float(v, "weights") for v in cal["weights"]) if "weights" in cal and cal["weights"] is not None else default_w
    if len(weights) != dim:
        raise ValueError(f"{resolved_mode} gate expects {dim} weights, got {len(weights)}")
    bias = _as_finite_float(cal["bias"], "bias") if "bias" in cal and cal["bias"] is not None else default_b
    feat_mean = tuple(_as_finite_float(v, "feature_mean") for v in cal["feature_mean"]) if "feature_mean" in cal and cal["feature_mean"] is not None else tuple([0.0] * dim)
    feat_std = tuple(_as_finite_float(v, "feature_std") for v in cal["feature_std"]) if "feature_std" in cal and cal["feature_std"] is not None else tuple([1.0] * dim)
    platt_a = _as_finite_float(cal.get("platt_a", 1.0), "platt_a")
    platt_b = _as_finite_float(cal.get("platt_b", 0.0), "platt_b")
    isotonic_knots = cal.get("isotonic_knots") or []
    isotonic_input = str(cal.get("isotonic_input", "platt"))

    z_norm = [(zv - mv) / sv for zv, mv, sv in zip(z_k, feat_mean, feat_std)]
    rbf_svs = cal.get("rbf_support_vectors") or []
    if rbf_svs:
        rbf_dual = [_as_finite_float(v, "rbf_dual_coef") for v in cal["rbf_dual_coef"]]
        rbf_gamma = _as_finite_float(cal.get("rbf_gamma", 1.0), "rbf_gamma")
        rbf_bias = _as_finite_float(cal.get("rbf_bias", 0.0), "rbf_bias")
        margin = rbf_bias + math.fsum(
            coef * math.exp(-rbf_gamma * math.fsum((a - b) ** 2 for a, b in zip(z_norm, sv)))
            for coef, sv in zip(rbf_dual, rbf_svs)
        )
    else:
        margin = bias + math.fsum(w * x for w, x in zip(weights, z_norm))

    p_platt = _sigmoid(platt_a * margin + platt_b)
    if isotonic_knots:
        iso_in = margin if isotonic_input == "margin" else p_platt
        p_cal = min(1.0, max(0.0, _eval_isotonic_knots(iso_in, isotonic_knots)))
    else:
        p_cal = min(1.0, max(0.0, p_platt))

    s_min_satisfied = True
    if resolved_mode == "black_box" and enforce_thm13_s_min and thm13_summary is not None:
        est_s_min = thm13_summary["estimated_s_min"]
        if est_s_min is None or int(thm13_summary["draws"]) < int(est_s_min):
            s_min_satisfied = False

    gate_passed = bool(p_cal >= thresh and s_min_satisfied)
    attempt_number = att_idx + 1

    retry_context: dict[str, Any] | None = None
    aggregation_context: dict[str, Any] | None = None
    selected_index: int | None = None
    selected_answer: str | None = None

    if gate_passed:
        decision = "early_exit"
        reason = f"Calibrated P_cal={p_cal:.4f} >= threshold {thresh:.4f}; early-exit accepted at attempt {attempt_number}."
        selected_index = att_idx
        if parsed_attempts and 0 <= att_idx < len(parsed_attempts):
            selected_answer = parsed_attempts[att_idx]["answer"]
    elif attempt_number < max_attempts:
        decision = "retry_h_k_reason"
        reason = (
            f"Calibrated P_cal={p_cal:.4f} < threshold {thresh:.4f} (or Theorem 13 S_min not met); "
            f"emit trace-free H_k^reason retry context (attempt {attempt_number}/{max_attempts})."
        )
        # Firewall 1 (H_k^reason): STRICTLY strips raw CoT; retains ONLY (answer, jol, critique).
        retry_context = {
            "firewall": "H_k_reason_cot_stripped",
            "entries": [
                {
                    "answer": a["answer"],
                    "jol": a["jol"],
                    "critique": a["critique"],
                }
                for a in parsed_attempts
            ],
        }
    else:
        decision = "aggregate_h_k_agg"
        reason = (
            f"Attempt budget K={max_attempts} exhausted without early-exit (P_cal={p_cal:.4f}); "
            "emit confidence-free H_K^agg forced index-selection context."
        )
        # Firewall 2 (H_K^agg): STRICTLY strips FOK, JOL, critique, and calibrated_prob; retains ONLY (index, cot, answer).
        agg_candidates = [
            {
                "index": a["index"],
                "cot": a["cot"],
                "answer": a["answer"],
            }
            for a in parsed_attempts
        ]
        aggregation_context = {
            "firewall": "H_K_agg_confidence_stripped",
            "candidates": agg_candidates,
        }
        if agg_candidates:
            selected_index = _majority_vote_index(agg_candidates)
            selected_answer = agg_candidates[selected_index]["answer"]

    body: dict[str, Any] = {
        "contract": contract,
        "engine_version": engine_version,
        "organization": ORGANIZATION,
        "mode": resolved_mode,
        "fok": fok_v,
        "jol": jol_v,
        "threshold": thresh,
        "attempt_index": att_idx,
        "attempt_number": attempt_number,
        "max_attempts": max_attempts,
        "feature_vector": [round(x, 8) for x in z_k],
        "raw_margin": round(margin, 8),
        "calibrated_prob": round(p_cal, 8),
        "gate_passed": gate_passed,
        "s_min_satisfied": s_min_satisfied,
        "decision": decision,
        "reason": reason,
        "selected_index": selected_index,
        "selected_answer": selected_answer,
        "retry_context": retry_context,
        "aggregation_context": aggregation_context,
        "thm13_summary": thm13_summary,
        "firewalls": {
            "cot_stripped_from_retry_context": (
                True
                if retry_context is None
                else all("cot" not in entry for entry in retry_context["entries"])
            ),
            "confidence_stripped_from_aggregation_context": (
                True
                if aggregation_context is None
                else all(
                    not ({"fok", "jol", "critique", "calibrated_prob"} & set(cand.keys()))
                    for cand in aggregation_context["candidates"]
                )
            ),
        },
        "epistemic_firewall": EPISTEMIC_FIREWALL,
        "constitutional": dict(CONSTITUTIONAL_INVARIANTS),
    }
    body["receipt_sha384"] = _canonical_sha384(body)
    return body
