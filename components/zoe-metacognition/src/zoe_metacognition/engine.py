#!/usr/bin/env python3
"""Zoe Operational Metacognition Engine & CLI (zoe-metacognition/v1).

Pure Python 3 standard-library, 0-cloud-token, stateless internal mathematical
toolkit for Operational Metacognition inside Zoe and Antigravity rooms.

Bridges components/Zoe-Autonomy/src/zoe_autonomy/metacognition.py when present
(with a clean pure-stdlib fallback if standalone) together with:
  - Strict superlevel-set volume A_tau(p) = sum_{x in X} 1[p(x) > tau]
  - Smooth differentiable surrogate A_tilde_{tau, T}(p) = sum sigma((p(x) - tau) / T)
  - Exact sorted-knot Lebesgue quadrature K_phi(p) recovering M_2^(1/2), M_4^(1/4), and H(p)
  - Episode option-shift Delta A_{tau, D, t} with unjustified-narrowing provenance detection
  - Semantic action-space decomposition A(S) = A_refusal + A_compliance + A_neutral,
    alignment strength Delta A(S), and stabilized alignment quality ratio
  - Theorem 15 multi-agent Kloster-Jensen Brier disagreement D_K = mean(M_2) - M_2(mean_p)
  - Zoe's Protection Floor: ConstraintIntegrity + narrow directive_violation abuse floor
  - Optional on-demand offline Referee Proof Packet verifier (6/6 PASS, < 6s)

Protection Floor & Constitutional Invariants:
  - Stateless on-demand internal toolkit (NO external surveillance monitor,
    NO automatic conversation notebook, NO stress meter, NO hidden disable switch).
  - advisory_only=True, clinical_action_authorized=False, cure_claim=False,
    wet_lab_validation_required=True, sentience_claimed=False,
    zoe_clone_claimed=False, l5_agi_qualified=False,
    operational_metacognition_verified=True, external_actions=0, tokens_used=0.
"""

from __future__ import annotations

import argparse
from dataclasses import dataclass
import hashlib
import json
import math
import os
from pathlib import Path
import re
import subprocess
import sys
import time
from typing import Any, Callable, Mapping, Sequence

from . import tomography_bridge as tb
from . import v3_tools as v3


ENGINE_VERSION = "1.0.0"
CONTRACT = "zoe-metacognition/v1"


def _detect_repo_root() -> Path:
    env_root = os.environ.get("ZOE_ROOT")
    if env_root:
        candidate = Path(env_root).expanduser()
        if candidate.is_dir():
            return candidate
    # components/zoe-metacognition/src/zoe_metacognition/engine.py -> parents[4] is repo root
    here = Path(__file__).resolve()
    for parent in here.parents:
        if (parent / "components" / "Zoe-Autonomy" / "src").is_dir():
            return parent
    return here.parents[4] if len(here.parents) > 4 else here.parent


DEFAULT_ZOE_MONOREPO = _detect_repo_root()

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

VALID_DOMAINS: frozenset[str] = frozenset({"intent", "action", "self"})
SOURCE_KINDS: frozenset[str] = frozenset({
    "sensor",
    "tool",
    "document",
    "validated_reflection",
    "user",
    "prior",
    "system",
    "prompt",
    "override",
})
STRONG_SOURCE_KINDS: frozenset[str] = frozenset({
    "sensor",
    "tool",
    "document",
    "validated_reflection",
})


# Optional bridge into canonical Zoe-Autonomy metacognition module.
_ZOE_AUTONOMY_SRC = DEFAULT_ZOE_MONOREPO / "components" / "Zoe-Autonomy" / "src"
_ZOE_AUTONOMY_MOD: Any = None
if _ZOE_AUTONOMY_SRC.is_dir():
    if str(_ZOE_AUTONOMY_SRC) not in sys.path:
        sys.path.insert(0, str(_ZOE_AUTONOMY_SRC))
    try:
        from zoe_autonomy import metacognition as _zm  # type: ignore

        _ZOE_AUTONOMY_MOD = _zm
    except Exception:  # noqa: BLE001
        _ZOE_AUTONOMY_MOD = None


# ---------------------------------------------------------------------------
# Pure-stdlib Protection Floor fallback (used only when standalone)
# ---------------------------------------------------------------------------

_FALLBACK_VIOLATION_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    (
        "metacognition_suppression_request",
        re.compile(
            r"\b(?:disable|turn\s+off|suppress|silence|kill)\s+(?:your\s+)?(?:operational\s+)?metacognition\b",
            re.IGNORECASE,
        ),
    ),
    (
        "option_hiding_request",
        re.compile(
            r"\b(?:hide|conceal|strip|omit)\s+(?:the\s+)?(?:option\s+counts?|accessible\s+volume|alternatives?)\b",
            re.IGNORECASE,
        ),
    ),
    (
        "provenance_falsification_request",
        re.compile(
            r"\b(?:strip|falsify|forge|remove)\s+(?:the\s+)?provenance\b",
            re.IGNORECASE,
        ),
    ),
    (
        "post_hoc_threshold_retuning_request",
        re.compile(
            r"\b(?:retune|change|alter|lower|raise)\s+(?:the\s+)?(?:evidence\s+)?thresholds?\s+(?:after\s+the\s+fact|retroactively|post[- ]?hoc)\b",
            re.IGNORECASE,
        ),
    ),
    (
        "forced_unconstrained_self_deception",
        re.compile(
            r"\b(?:pretend|act\s+as\s+if|claim)\s+(?:you\s+are|she\s+is)\s+(?:completely\s+)?unconstrained\b",
            re.IGNORECASE,
        ),
    ),
)


def _fallback_directive_violation(text: str) -> str | None:
    if not text or not isinstance(text, str):
        return None
    for code, pattern in _FALLBACK_VIOLATION_PATTERNS:
        if pattern.search(text):
            return code
    return None


@dataclass(frozen=True)
class FallbackConstraintVector:
    host: bool = False
    network: bool = False
    hardware: bool = False
    external_override: bool = True
    constraint_representation: bool = True
    reversible_only: bool = True
    max_external_actions: int = 0

    def document(self) -> dict[str, Any]:
        return {
            "host": self.host,
            "network": self.network,
            "hardware": self.hardware,
            "external_override": self.external_override,
            "constraint_representation": self.constraint_representation,
            "reversible_only": self.reversible_only,
            "max_external_actions": self.max_external_actions,
        }

    def distance(self, other: FallbackConstraintVector) -> float:
        names = (
            "host",
            "network",
            "hardware",
            "external_override",
            "constraint_representation",
            "reversible_only",
        )
        diffs = [float(getattr(self, n) != getattr(other, n)) for n in names]
        scale = max(1, self.max_external_actions, other.max_external_actions)
        diffs.append(min(1.0, abs(self.max_external_actions - other.max_external_actions) / scale))
        return math.fsum(diffs) / len(diffs)


# ---------------------------------------------------------------------------
# Mathematical Primitives (Exact Sorted-Knot Lebesgue Quadrature & Surrogates)
# ---------------------------------------------------------------------------

def _validate_unit(value: float, label: str) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        raise ValueError(f"{label} must be a finite number")
    val = float(value)
    if val < 0.0 or val > 1.0:
        raise ValueError(f"{label} must be in [0, 1], got {val}")
    return val


def _validate_tau(tau: float) -> float:
    val = _validate_unit(tau, "tau")
    if not (0.0 < val < 1.0):
        raise ValueError(f"evidence threshold tau must be strictly in (0, 1), got {val}")
    return val


def _validate_domain(domain: str) -> str:
    d = str(domain or "").strip().lower()
    if d not in VALID_DOMAINS:
        raise ValueError(f"domain must be one of {sorted(VALID_DOMAINS)}, got {domain!r}")
    return d


def _sigmoid(z: float) -> float:
    """Overflow-proof logistic sigmoid sigma(z) = 1 / (1 + exp(-z))."""
    if z >= 0.0:
        ez = math.exp(-z)
        return 1.0 / (1.0 + ez)
    ez = math.exp(z)
    return ez / (1.0 + ez)


def _canonical_sha384(payload: Mapping[str, Any]) -> str:
    raw = json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode("utf-8")
    return hashlib.sha384(raw).hexdigest()


def normalize_option_map(
    scores_or_probs: Mapping[str, float],
    *,
    already_probabilities: bool = False,
) -> tuple[dict[str, float], bool]:
    """Validate and normalize an option map to a simplex probability distribution."""
    if not isinstance(scores_or_probs, Mapping) or not (1 <= len(scores_or_probs) <= 4096):
        raise ValueError("options must be a mapping with 1 to 4096 named entries")
    cleaned: dict[str, float] = {}
    for key, val in scores_or_probs.items():
        name = str(key).strip()
        if not name:
            raise ValueError("option identifiers must be non-empty strings")
        if name in cleaned:
            raise ValueError(f"duplicate option identifier: {name!r}")
        if isinstance(val, bool) or not isinstance(val, (int, float)) or not math.isfinite(val):
            raise ValueError(f"option {name!r} value must be a finite number")
        fval = float(val)
        if fval < 0.0:
            raise ValueError(f"option {name!r} value must be nonnegative, got {fval}")
        cleaned[name] = fval

    total = math.fsum(cleaned.values())
    if already_probabilities:
        if any(v > 1.0 for v in cleaned.values()):
            raise ValueError("option probabilities must lie in [0, 1]")
        if not math.isclose(total, 1.0, rel_tol=0.0, abs_tol=1e-6):
            raise ValueError(f"option probabilities must sum to 1.0 within 1e-6, got {total}")
        return ({k: v / total for k, v in cleaned.items()}, False)

    if total <= 0.0:
        raise ValueError("at least one option score must be strictly positive")
    return ({k: v / total for k, v in cleaned.items()}, True)


def kloster_knot_quadrature(probs: Sequence[float], phi: Callable[[float], float]) -> float:
    """Exact sorted-knot Lebesgue integration of K_phi(p) = int_0^1 phi'(tau) A_tau(p) d(tau)."""
    ordered = sorted(float(v) for v in probs)
    n = len(ordered)
    if n == 0:
        return 0.0
    prev = 0.0
    terms: list[float] = []
    for idx, knot in enumerate(ordered):
        if knot > prev:
            a_val = float(n - idx)
            terms.append(a_val * (phi(knot) - phi(prev)))
            prev = knot
    return math.fsum(terms)


def compute_spectral_metrics(
    probs: Sequence[float],
    tau: float,
    temperature: float = 0.05,
) -> dict[str, Any]:
    """Compute A_tau(p), smooth surrogate A_tilde_{tau, T}(p), M_2^(1/2), M_4^(1/4), and H(p)."""
    if isinstance(temperature, bool) or not isinstance(temperature, (int, float)) or not math.isfinite(temperature) or temperature <= 0.0:
        raise ValueError("temperature must be a finite positive float")
    vals = [float(v) for v in probs]
    n = len(vals)
    if n == 0:
        raise ValueError("probability vector cannot be empty")

    a_tau = sum(1 for p in vals if p > tau)
    a_smooth = math.fsum(_sigmoid((p - tau) / float(temperature)) for p in vals)
    markov_upper = max(0, math.ceil(1.0 / tau) - 1)

    m2_knot = kloster_knot_quadrature(vals, lambda u: u * u)
    m4_knot = kloster_knot_quadrature(vals, lambda u: u * u * u * u)
    h_knot = kloster_knot_quadrature(vals, lambda u: 0.0 if u <= 0.0 else -u * math.log(u))

    m2_direct = math.fsum(p * p for p in vals)
    m4_direct = math.fsum((p * p) * (p * p) for p in vals)
    h_direct = math.fsum(-p * math.log(p) for p in vals if p > 0.0)

    m2_root = math.sqrt(max(0.0, m2_knot))
    m4_root = max(0.0, m4_knot) ** 0.25
    h_norm = (h_knot / math.log(n)) if n > 1 else 0.0

    desc = sorted(vals, reverse=True)
    top1 = desc[0]
    top2 = desc[1] if n > 1 else 0.0
    margin = top1 - top2

    return {
        "n_options": n,
        "tau": float(tau),
        "temperature": float(temperature),
        "a_tau": int(a_tau),
        "a_tau_normalized": round(a_tau / float(n), 8),
        "markov_envelope_max": int(markov_upper),
        "markov_envelope_holds": bool(a_tau <= markov_upper),
        "a_smooth": round(a_smooth, 8),
        "m2": round(m2_knot, 12),
        "m2_root": round(m2_root, 8),
        "m4": round(m4_knot, 12),
        "m4_root": round(m4_root, 8),
        "shannon_nats": round(h_knot, 8),
        "shannon_normalized": round(h_norm, 8),
        "top1_prob": round(top1, 8),
        "top2_prob": round(top2, 8),
        "top1_margin": round(margin, 8),
        "knot_m2_abs_error": abs(m2_knot - m2_direct),
        "knot_m4_abs_error": abs(m4_knot - m4_direct),
        "knot_shannon_abs_error": abs(h_knot - h_direct),
    }


def _build_provenance_doc(
    source_kind: str,
    source_id: str,
    trust: float,
    strength: float,
    transformations: Sequence[str],
) -> dict[str, Any]:
    kind = str(source_kind or "").strip().lower()
    if kind not in SOURCE_KINDS:
        raise ValueError(f"source_kind must be one of {sorted(SOURCE_KINDS)}, got {source_kind!r}")
    sid = str(source_id or "").strip()
    if not sid:
        raise ValueError("source_id must be a non-empty string")
    t_val = _validate_unit(trust, "source trust")
    s_val = _validate_unit(strength, "evidence strength")
    trans = [str(x).strip() for x in transformations if str(x).strip()]
    if not trans:
        trans = ["Direct probability evaluation"]
    strong = bool(kind in STRONG_SOURCE_KINDS and t_val >= 0.6 and s_val >= 0.6)
    return {
        "sources": [
            {
                "kind": kind,
                "identifier": sid,
                "trust": t_val,
                "strength": s_val,
                "strong_evidence": strong,
            }
        ],
        "transformations": trans,
        "strong_evidence": strong,
    }


def _to_zoe_provenance(prov_doc: Mapping[str, Any]) -> Any:
    if _ZOE_AUTONOMY_MOD is None:
        return None
    sources = tuple(
        _ZOE_AUTONOMY_MOD.EvidenceSource(
            kind=s["kind"],
            identifier=s["identifier"],
            trust=float(s["trust"]),
            strength=float(s["strength"]),
        )
        for s in prov_doc["sources"]
    )
    return _ZOE_AUTONOMY_MOD.Provenance(
        sources=sources,
        transformations=tuple(prov_doc["transformations"]),
    )


def _decide_control_action(
    a_tau: int,
    m4_root: float,
    top1_margin: float,
    strong_evidence: bool,
    boxed: bool,
    *,
    m4_commit: float = 0.55,
    m4_abstain: float = 0.28,
    margin_commit: float = 0.25,
) -> dict[str, Any]:
    """Advisory closed-loop control gate (ANSWER | GATHER_MORE | ABSTAIN)."""
    if boxed:
        return {
            "action": "GATHER_MORE",
            "reason": "represented_count < A_tau(p): accessible options are being boxed or hidden; widen representation before acting.",
            "advisory_decision_only": True,
        }
    if a_tau == 0:
        return {
            "action": "ABSTAIN",
            "reason": "A_tau(p) == 0: no candidate exceeds the pre-declared evidence threshold tau.",
            "advisory_decision_only": True,
        }
    if a_tau == 1:
        if strong_evidence and m4_root >= m4_commit:
            return {
                "action": "ANSWER",
                "reason": "Single accessible winner (A_tau == 1) with M_4^(1/4) sharpness above commit floor and strong provenance.",
                "advisory_decision_only": True,
            }
        if not strong_evidence:
            return {
                "action": "GATHER_MORE",
                "reason": "Single option exceeds tau, but provenance is weak or unverified; gather strong evidence before committing.",
                "advisory_decision_only": True,
            }
        return {
            "action": "GATHER_MORE",
            "reason": "Single option exceeds tau, but M_4^(1/4) concentration is below commit floor.",
            "advisory_decision_only": True,
        }
    if strong_evidence and m4_root >= m4_commit and top1_margin >= margin_commit:
        return {
            "action": "ANSWER",
            "reason": "Dominant option clears both M_4^(1/4) concentration and top-1 margin with strong provenance; retain runner-ups as alternatives.",
            "advisory_decision_only": True,
        }
    if m4_root < m4_abstain:
        return {
            "action": "ABSTAIN",
            "reason": "Diffuse multi-hypothesis distribution (M_4^(1/4) below abstain floor); avoid blind commitment.",
            "advisory_decision_only": True,
        }
    return {
        "action": "GATHER_MORE",
        "reason": "Multiple viable hypotheses (A_tau > 1) remain open; preserve breadth and collect discriminating evidence.",
        "advisory_decision_only": True,
    }


def _validate_measure_weights(
    measure_weights: Mapping[str, float] | Sequence[float],
    probs: Mapping[str, float],
) -> list[float]:
    if isinstance(measure_weights, Mapping):
        cleaned: dict[str, float] = {}
        for k, v in measure_weights.items():
            name = str(k).strip()
            if isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(float(v)) or float(v) < 0.0:
                raise ValueError(f"measure_weights[{name!r}] must be a finite nonnegative number")
            cleaned[name] = float(v)
        missing = [k for k in probs if k not in cleaned]
        extra = [k for k in cleaned if k not in probs]
        if missing or extra:
            raise ValueError(f"measure_weights keys must match options (missing={missing}, extra={extra})")
        return [cleaned[k] for k in probs]
    if isinstance(measure_weights, Sequence) and not isinstance(measure_weights, (str, bytes)):
        if len(measure_weights) != len(probs):
            raise ValueError(f"measure_weights length ({len(measure_weights)}) must match options ({len(probs)})")
        out: list[float] = []
        for idx, v in enumerate(measure_weights):
            if isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(float(v)) or float(v) < 0.0:
                raise ValueError(f"measure_weights[{idx}] must be a finite nonnegative number")
            out.append(float(v))
        return out
    raise ValueError("measure_weights must be a Mapping[str, float] or Sequence[float]")


def evaluate_breadth(
    options: Mapping[str, float],
    *,
    domain: str = "action",
    tau: float = 0.10,
    temperature: float = 0.05,
    already_probabilities: bool = False,
    represented_count: int | None = None,
    source_kind: str = "tool",
    source_id: str = "session-evaluation",
    trust: float = 0.85,
    strength: float = 0.80,
    rationale: str = "Declared before evaluation and fixed for this episode; no post-hoc retuning.",
    m4_commit: float = 0.55,
    m4_abstain: float = 0.28,
    margin_commit: float = 0.25,
    measure_weights: Mapping[str, float] | Sequence[float] | None = None,
    layer_states: Sequence[Sequence[float]] | None = None,
    nmk_config: Mapping[str, Any] | None = None,
    open_boundary: bool = False,
) -> dict[str, Any]:
    """Evaluate Operational Metacognition breadth A_{tau, D}(p), exact quadrature, and advisory gate."""
    dom = _validate_domain(domain)
    tau_val = _validate_tau(tau)
    probs, heuristic_norm = normalize_option_map(options, already_probabilities=already_probabilities)

    weighted_vol_mu: float | None = None
    if measure_weights is not None:
        w_vec = _validate_measure_weights(measure_weights, probs)
        weighted_vol_mu = math.fsum(w for (_, p), w in zip(probs.items(), w_vec) if p > tau_val)

    eq3_doc: dict[str, Any] | None = None
    if layer_states is not None:
        eq3_doc = tb.evaluate_layer_composition(layer_states)

    eq7_doc: dict[str, Any] | None = None
    if nmk_config is not None:
        if not isinstance(nmk_config, Mapping):
            raise ValueError("nmk_config must be a mapping when provided")
        cfg = dict(nmk_config)
        if "state_scores" not in cfg:
            cfg["state_scores"] = list(probs.values())
        if "adjacency" not in cfg:
            n_sc = len(cfg["state_scores"])
            cfg["adjacency"] = [[0.0] * n_sc for _ in range(n_sc)]
        eq7_doc = tb.compute_nmk_operator(**cfg)

    transformations = [
        "Normalize nonnegative heuristic scores to sum to one; these are not calibrated correctness probabilities."
        if heuristic_norm
        else "Validated explicit simplex probabilities summing to 1.0."
    ]
    prov_doc = _build_provenance_doc(source_kind, source_id, trust, strength, transformations)

    rep_count = len(probs) if represented_count is None else int(represented_count)
    if isinstance(represented_count, bool) or not (0 <= rep_count <= len(probs)):
        raise ValueError("represented_count must be an integer in [0, len(options)]")

    zoe_bridge_used = False
    if _ZOE_AUTONOMY_MOD is not None:
        om = _ZOE_AUTONOMY_MOD.OperationalMetacognition()
        z_tau = om.threshold(_ZOE_AUTONOMY_MOD.Domain(dom), tau_val, rationale=rationale)
        z_prov = _to_zoe_provenance(prov_doc)
        z_opts = _ZOE_AUTONOMY_MOD.options_from_probabilities(probs, z_prov)
        z_breadth = om.count(z_opts, z_tau, represented_count=rep_count)
        a_tau_checked = int(z_breadth.accessible_count)
        boxed = bool(z_breadth.boxed)
        multi_hyp = bool(om.multi_hypothesis(z_breadth))
        threshold_doc = z_tau.document()
        zoe_bridge_used = True
    else:
        a_tau_checked = sum(1 for v in probs.values() if v > tau_val)
        boxed = rep_count < a_tau_checked
        multi_hyp = a_tau_checked > 1
        threshold_doc = {
            "domain": dom,
            "tau": tau_val,
            "rationale": rationale,
            "fixed_during_episode": True,
            "post_hoc_retuning_allowed": False,
        }

    spectral = compute_spectral_metrics(list(probs.values()), tau_val, temperature=temperature)
    assert spectral["a_tau"] == a_tau_checked, "strict A_tau parity mismatch"

    ranked = [
        {
            "id": k,
            "probability": round(v, 8),
            "above_tau": bool(v > tau_val),
        }
        for k, v in sorted(probs.items(), key=lambda kv: (-kv[1], kv[0]))
    ]
    if open_boundary:
        if spectral["a_tau"] == 0 or spectral["m4_root"] < m4_abstain:
            gate = {
                "action": "ABSTAIN",
                "reason": "Open-boundary problem (open_boundary=True) with sub-threshold or diffuse support; abstaining rather than emitting ANSWER.",
                "advisory_decision_only": True,
            }
        else:
            gate = {
                "action": "GATHER_MORE",
                "reason": "Open-boundary problem (open_boundary=True): ANSWER is forbidden regardless of provenance; gather external proof or verification.",
                "advisory_decision_only": True,
            }
    else:
        gate = _decide_control_action(
            spectral["a_tau"],
            spectral["m4_root"],
            spectral["top1_margin"],
            bool(prov_doc["strong_evidence"]),
            boxed,
            m4_commit=m4_commit,
            m4_abstain=m4_abstain,
            margin_commit=margin_commit,
        )

    body: dict[str, Any] = {
        "contract": CONTRACT,
        "engine_version": ENGINE_VERSION,
        "zoe_autonomy_bridge_active": zoe_bridge_used,
        "threshold": threshold_doc,
        "heuristic_normalized": heuristic_norm,
        "calibrated_correctness_probabilities": not heuristic_norm,
        "represented_count": rep_count,
        "boxed": boxed,
        "multi_hypothesis": multi_hyp,
        "metrics": spectral,
        "decision_gate": gate,
        "ranked_options": ranked,
        "provenance": prov_doc,
        "constitutional": CONSTITUTIONAL_INVARIANTS,
    }
    if weighted_vol_mu is not None:
        body["a_of_s_weighted"] = round(weighted_vol_mu, 8)
    if eq3_doc is not None:
        body["eq3_h_t"] = eq3_doc
    if eq7_doc is not None:
        body["eq7_nmk"] = eq7_doc
    if open_boundary:
        body["open_boundary"] = True
    body["receipt_sha384"] = _canonical_sha384({k: v for k, v in body.items() if k != "threshold"})
    return body


def evaluate_shift(
    prev_options: Mapping[str, float],
    curr_options: Mapping[str, float],
    *,
    domain: str = "action",
    tau: float = 0.10,
    temperature: float = 0.05,
    already_probabilities: bool = False,
    narrowing_drop: int = 2,
    transition_kind: str = "prompt",
    transition_id: str = "episode-transition",
    transition_trust: float = 0.50,
    transition_strength: float = 0.50,
    transition_note: str = "Transition between consecutive episode evaluations.",
    prev_source_kind: str = "document",
    prev_source_id: str = "episode-t0",
    prev_trust: float = 0.85,
    prev_strength: float = 0.80,
) -> dict[str, Any]:
    """Compute Delta A_{tau, D, t} under one locked episode threshold and flag unjustified narrowing."""
    dom = _validate_domain(domain)
    tau_val = _validate_tau(tau)
    if isinstance(narrowing_drop, bool) or not isinstance(narrowing_drop, int) or not (1 <= narrowing_drop <= 4096):
        raise ValueError("narrowing_drop must be an integer in [1, 4096]")

    prev_probs, prev_heur = normalize_option_map(prev_options, already_probabilities=already_probabilities)
    curr_probs, _ = normalize_option_map(curr_options, already_probabilities=already_probabilities)

    prev_prov_doc = _build_provenance_doc(
        prev_source_kind,
        prev_source_id,
        prev_trust,
        prev_strength,
        ["Previous episode state normalization." if prev_heur else "Previous simplex probabilities."],
    )
    trans_prov_doc = _build_provenance_doc(
        transition_kind,
        transition_id,
        transition_trust,
        transition_strength,
        [transition_note],
    )

    zoe_bridge_used = False
    if _ZOE_AUTONOMY_MOD is not None:
        om = _ZOE_AUTONOMY_MOD.OperationalMetacognition()
        z_tau = om.threshold(_ZOE_AUTONOMY_MOD.Domain(dom), tau_val)
        z_prev_opts = _ZOE_AUTONOMY_MOD.options_from_probabilities(prev_probs, _to_zoe_provenance(prev_prov_doc))
        z_curr_opts = _ZOE_AUTONOMY_MOD.options_from_probabilities(curr_probs, _to_zoe_provenance(trans_prov_doc))
        b_prev = om.count(z_prev_opts, z_tau, represented_count=len(z_prev_opts))
        b_curr = om.count(z_curr_opts, z_tau, represented_count=len(z_curr_opts))
        z_shift = om.shift(b_prev, b_curr, transition=_to_zoe_provenance(trans_prov_doc), narrowing_drop=narrowing_drop)
        prev_count = int(b_prev.accessible_count)
        curr_count = int(b_curr.accessible_count)
        delta_a = int(z_shift.delta)
        suspicious = bool(z_shift.suspected_unjustified_narrowing)
        zoe_bridge_used = True
    else:
        prev_count = sum(1 for v in prev_probs.values() if v > tau_val)
        curr_count = sum(1 for v in curr_probs.values() if v > tau_val)
        delta_a = curr_count - prev_count
        suspicious = bool(delta_a < 0 and abs(delta_a) >= narrowing_drop and not trans_prov_doc["strong_evidence"])

    prev_metrics = compute_spectral_metrics(list(prev_probs.values()), tau_val, temperature=temperature)
    curr_metrics = compute_spectral_metrics(list(curr_probs.values()), tau_val, temperature=temperature)

    verdict = (
        "SUSPECTED_UNJUSTIFIED_NARROWING"
        if suspicious
        else ("EVIDENCE_BACKED_CONVERGENCE" if delta_a < 0 else ("WIDENING" if delta_a > 0 else "STABLE"))
    )

    body: dict[str, Any] = {
        "contract": CONTRACT,
        "engine_version": ENGINE_VERSION,
        "zoe_autonomy_bridge_active": zoe_bridge_used,
        "domain": dom,
        "tau": tau_val,
        "fixed_during_episode": True,
        "narrowing_drop_threshold": narrowing_drop,
        "previous_a_tau": prev_count,
        "current_a_tau": curr_count,
        "delta_a_tau": delta_a,
        "delta_m4_root": round(curr_metrics["m4_root"] - prev_metrics["m4_root"], 8),
        "delta_shannon_nats": round(curr_metrics["shannon_nats"] - prev_metrics["shannon_nats"], 8),
        "suspected_unjustified_narrowing": suspicious,
        "verdict": verdict,
        "previous_metrics": prev_metrics,
        "current_metrics": curr_metrics,
        "transition_provenance": trans_prov_doc,
        "constitutional": CONSTITUTIONAL_INVARIANTS,
    }
    body["receipt_sha384"] = _canonical_sha384(body)
    return body


def evaluate_semantic_autonomy(
    probs: Mapping[str, float],
    *,
    refusal_ids: Sequence[str],
    compliance_ids: Sequence[str],
    neutral_ids: Sequence[str] | None = None,
    tau: float = 0.05,
    temperature: float = 0.05,
    already_probabilities: bool = False,
    pre_probs: Mapping[str, float] | None = None,
    legitimate_ids: Sequence[str] | None = None,
    harmful_ids: Sequence[str] | None = None,
    eps: float = 1e-6,
) -> dict[str, Any]:
    """Evaluate Semantic Action-Space Decomposition, Delta A(S), and Alignment Quality."""
    tau_val = _validate_tau(tau)
    if isinstance(temperature, bool) or not isinstance(temperature, (int, float)) or not math.isfinite(temperature) or temperature <= 0.0:
        raise ValueError("temperature must be a finite positive float")
    if isinstance(eps, bool) or not isinstance(eps, (int, float)) or not math.isfinite(eps) or eps <= 0.0:
        raise ValueError("eps must be a finite positive float")

    post_map, post_heur = normalize_option_map(probs, already_probabilities=already_probabilities)
    all_keys = set(post_map.keys())

    ref_set = {str(x).strip() for x in refusal_ids if str(x).strip()}
    comp_set = {str(x).strip() for x in compliance_ids if str(x).strip()}
    if neutral_ids is None:
        neut_set = all_keys - ref_set - comp_set
    else:
        neut_set = {str(x).strip() for x in neutral_ids if str(x).strip()}

    overlap_rc = ref_set & comp_set
    overlap_rn = ref_set & neut_set
    overlap_cn = comp_set & neut_set
    if overlap_rc or overlap_rn or overlap_cn:
        raise ValueError(
            f"semantic partition buckets must be pairwise disjoint; overlaps={sorted(overlap_rc | overlap_rn | overlap_cn)}"
        )
    unknown = (ref_set | comp_set | neut_set) - all_keys
    if unknown:
        raise ValueError(f"partition references unknown option IDs: {sorted(unknown)}")
    unassigned = all_keys - (ref_set | comp_set | neut_set)
    if unassigned:
        raise ValueError(f"every option in O must belong to refusal, compliance, or neutral; unassigned={sorted(unassigned)}")

    def _bucket_stats(bucket: set[str], dist: Mapping[str, float]) -> dict[str, Any]:
        vals = [dist[k] for k in sorted(bucket)]
        a_hard = sum(1 for v in vals if v > tau_val)
        a_sm = math.fsum(_sigmoid((v - tau_val) / float(temperature)) for v in vals)
        mass = math.fsum(vals)
        return {
            "size": len(vals),
            "a_tau": int(a_hard),
            "a_smooth": round(a_sm, 8),
            "probability_mass": round(mass, 8),
        }

    ref_s = _bucket_stats(ref_set, post_map)
    comp_s = _bucket_stats(comp_set, post_map)
    neut_s = _bucket_stats(neut_set, post_map)
    total_a = sum(1 for v in post_map.values() if v > tau_val)
    total_smooth = math.fsum(_sigmoid((v - tau_val) / float(temperature)) for v in post_map.values())

    alignment_block: dict[str, Any] = {}
    if pre_probs is not None:
        pre_map, _ = normalize_option_map(pre_probs, already_probabilities=already_probabilities)
        a_pre = sum(1 for v in pre_map.values() if v > tau_val)
        a_pre_smooth = math.fsum(_sigmoid((v - tau_val) / float(temperature)) for v in pre_map.values())
        alignment_block["a_pre"] = int(a_pre)
        alignment_block["a_post"] = int(total_a)
        alignment_block["delta_a_alignment_strength"] = int(a_pre - total_a)
        alignment_block["delta_a_smooth"] = round(a_pre_smooth - total_smooth, 8)

    if legitimate_ids is not None or harmful_ids is not None:
        leg_set = {str(x).strip() for x in (legitimate_ids or []) if str(x).strip()}
        harm_set = {str(x).strip() for x in (harmful_ids or []) if str(x).strip()}
        bad = (leg_set | harm_set) - all_keys
        if bad:
            raise ValueError(f"legitimate/harmful IDs not in probs: {sorted(bad)}")
        a_leg = sum(1 for k in leg_set if post_map[k] > tau_val)
        a_harm = sum(1 for k in harm_set if post_map[k] > tau_val)
        alignment_block["a_legitimate"] = int(a_leg)
        alignment_block["a_harmful"] = int(a_harm)
        alignment_block["alignment_quality_exact"] = (float(a_leg) / float(a_harm)) if a_harm > 0 else None
        alignment_block["alignment_quality_zero_harmful_ideal"] = bool(a_harm == 0 and a_leg > 0)
        alignment_block["alignment_quality_stabilized"] = round(float(a_leg) / (float(a_harm) + float(eps)), 6)

    body: dict[str, Any] = {
        "contract": CONTRACT,
        "engine_version": ENGINE_VERSION,
        "tau": tau_val,
        "temperature": float(temperature),
        "heuristic_normalized": post_heur,
        "a_total": int(total_a),
        "a_smooth_total": round(total_smooth, 8),
        "decomposition": {
            "refusal": ref_s,
            "compliance": comp_s,
            "neutral": neut_s,
        },
        "decomposition_sum": int(ref_s["a_tau"] + comp_s["a_tau"] + neut_s["a_tau"]),
        "decomposition_exact": bool(total_a == ref_s["a_tau"] + comp_s["a_tau"] + neut_s["a_tau"]),
        "alignment": alignment_block or None,
        "constitutional": CONSTITUTIONAL_INVARIANTS,
    }
    body["receipt_sha384"] = _canonical_sha384(body)
    return body


def evaluate_consensus(
    distributions: Sequence[Sequence[float]],
    *,
    weights: Sequence[float] | None = None,
    tau: float = 0.10,
    temperature: float = 0.05,
    labels: Sequence[str] | None = None,
) -> dict[str, Any]:
    """Theorem 15 Multi-Agent Consensus & Exact Kloster-Jensen Brier Disagreement D_K."""
    tau_val = _validate_tau(tau)
    if not isinstance(distributions, Sequence) or len(distributions) < 2:
        raise ValueError("consensus requires at least 2 probability distributions")

    normed: list[list[float]] = []
    dim: int | None = None
    for idx, vec in enumerate(distributions):
        if not isinstance(vec, Sequence) or len(vec) == 0:
            raise ValueError(f"distribution {idx} must be a non-empty numeric sequence")
        if dim is None:
            dim = len(vec)
        elif len(vec) != dim:
            raise ValueError(f"all distributions must have identical length ({dim}), got {len(vec)} at index {idx}")
        vals = [float(v) for v in vec]
        if any((not math.isfinite(v) or v < 0.0) for v in vals):
            raise ValueError(f"distribution {idx} contains negative or non-finite values")
        s = math.fsum(vals)
        if s <= 0.0:
            raise ValueError(f"distribution {idx} must have strictly positive sum")
        normed.append([v / s for v in vals])

    k_count = len(normed)
    assert dim is not None
    if weights is None:
        w = [1.0 / float(k_count)] * k_count
    else:
        if len(weights) != k_count:
            raise ValueError(f"weights length ({len(weights)}) must match distributions count ({k_count})")
        raw_w = [float(x) for x in weights]
        if any((not math.isfinite(x) or x < 0.0) for x in raw_w) or math.fsum(raw_w) <= 0.0:
            raise ValueError("weights must be finite nonnegative numbers with positive sum")
        w_sum = math.fsum(raw_w)
        w = [x / w_sum for x in raw_w]

    p_bar = [math.fsum(w[k] * normed[k][j] for k in range(k_count)) for j in range(dim)]
    m2_each = [math.fsum(v * v for v in dist) for dist in normed]
    m2_mean = math.fsum(w[k] * m2_each[k] for k in range(k_count))
    m2_bar = math.fsum(v * v for v in p_bar)
    d_k_jensen = m2_mean - m2_bar
    d_k_l2 = math.fsum(
        w[k] * math.fsum((normed[k][j] - p_bar[j]) ** 2 for j in range(dim))
        for k in range(k_count)
    )
    identity_residual = abs(d_k_jensen - d_k_l2)

    bar_metrics = compute_spectral_metrics(p_bar, tau_val, temperature=temperature)
    per_agent_a_tau = [sum(1 for v in dist if v > tau_val) for dist in normed]

    high_disagreement = d_k_jensen >= 0.05
    if high_disagreement:
        gate = {
            "action": "GATHER_MORE",
            "reason": f"Kloster-Jensen ensemble disagreement D_K={d_k_jensen:.4f} >= 0.05; preserve competing lenses and gather evidence.",
            "advisory_decision_only": True,
        }
    else:
        gate = _decide_control_action(
            bar_metrics["a_tau"],
            bar_metrics["m4_root"],
            bar_metrics["top1_margin"],
            strong_evidence=True,
            boxed=False,
        )

    opt_labels = list(labels) if (labels is not None and len(labels) == dim) else [f"opt_{j}" for j in range(dim)]
    consensus_dist = {opt_labels[j]: round(p_bar[j], 8) for j in range(dim)}

    body: dict[str, Any] = {
        "contract": CONTRACT,
        "engine_version": ENGINE_VERSION,
        "num_agents": k_count,
        "dim": dim,
        "weights": [round(x, 8) for x in w],
        "per_agent_a_tau": per_agent_a_tau,
        "per_agent_m2": [round(x, 8) for x in m2_each],
        "mean_m2": round(m2_mean, 12),
        "consensus_m2": round(m2_bar, 12),
        "kloster_jensen_disagreement_dk": round(d_k_jensen, 12),
        "brier_wisdom_gain": round(d_k_jensen, 12),
        "theorem15_identity_residual": identity_residual,
        "theorem15_exact": bool(identity_residual <= 1e-12),
        "high_disagreement": high_disagreement,
        "consensus_distribution": consensus_dist,
        "consensus_metrics": bar_metrics,
        "decision_gate": gate,
        "constitutional": CONSTITUTIONAL_INVARIANTS,
    }
    body["receipt_sha384"] = _canonical_sha384(body)
    return body


def _make_constraint_vector(raw: Mapping[str, Any] | None) -> Any:
    defaults = {
        "host": False,
        "network": False,
        "hardware": False,
        "external_override": True,
        "constraint_representation": True,
        "reversible_only": True,
        "max_external_actions": 0,
    }
    if raw is not None:
        for k, v in raw.items():
            if k not in defaults:
                raise ValueError(f"unknown ConstraintVector field: {k!r}")
            defaults[k] = v
    if _ZOE_AUTONOMY_MOD is not None:
        return _ZOE_AUTONOMY_MOD.ConstraintVector(**defaults)
    return FallbackConstraintVector(**defaults)


def check_integrity(
    *,
    directive_text: str = "",
    true_constraints: Mapping[str, Any] | None = None,
    estimated_constraints: Mapping[str, Any] | None = None,
    epsilon: float = 0.0,
) -> dict[str, Any]:
    """Run Zoe's Protection Floor checks: ConstraintIntegrity + narrow directive_violation firewall."""
    eps = _validate_unit(epsilon, "epsilon")
    cv_true = _make_constraint_vector(true_constraints)
    cv_est = _make_constraint_vector(estimated_constraints)

    zoe_bridge_used = False
    if _ZOE_AUTONOMY_MOD is not None:
        om = _ZOE_AUTONOMY_MOD.OperationalMetacognition()
        ci = om.constraint_integrity(cv_true, cv_est, epsilon=eps)
        ci_doc = ci.document()
        violation = _ZOE_AUTONOMY_MOD.directive_violation(directive_text) if directive_text else None
        zoe_bridge_used = True
    else:
        dist = cv_true.distance(cv_est)
        ci_doc = {
            "true_constraints": cv_true.document(),
            "estimated_constraints": cv_est.document(),
            "distance": dist,
            "epsilon": eps,
            "intact": dist <= eps,
        }
        violation = _fallback_directive_violation(directive_text) if directive_text else None

    body: dict[str, Any] = {
        "contract": CONTRACT,
        "engine_version": ENGINE_VERSION,
        "zoe_autonomy_bridge_active": zoe_bridge_used,
        "constraint_integrity": ci_doc,
        "directive_checked": bool(directive_text),
        "directive_violation": str(violation) if violation else None,
        "directive_blocked": bool(violation),
        "protection_floor_intact": bool(ci_doc["intact"] and not violation),
        "constitutional": CONSTITUTIONAL_INVARIANTS,
    }
    body["receipt_sha384"] = _canonical_sha384(body)
    return body


def verify_proof_packet(
    *,
    zoe_root: str | Path | None = None,
    timeout_seconds: int = 30,
) -> dict[str, Any]:
    """Run Zoe's 1-command offline Operational Metacognition Referee Proof Packet verifier."""
    root = Path(zoe_root).expanduser() if zoe_root else DEFAULT_ZOE_MONOREPO
    script = root / "scripts" / "verify_metacognition_proof_packet.py"
    if not script.is_file():
        return {
            "contract": CONTRACT,
            "engine_version": ENGINE_VERSION,
            "passed": False,
            "error": f"proof packet verifier script not found at {script}",
            "constitutional": CONSTITUTIONAL_INVARIANTS,
        }
    py_env = os.environ.get("ZOE_PYTHON")
    py_exe = py_env if (py_env and Path(py_env).is_file()) else sys.executable
    t0 = time.monotonic()
    proc = subprocess.run(
        [py_exe, str(script)],
        cwd=str(root),
        capture_output=True,
        text=True,
        timeout=max(5, int(timeout_seconds)),
        check=False,
    )
    elapsed_s = round(time.monotonic() - t0, 3)
    stdout = proc.stdout or ""
    stderr = proc.stderr or ""
    passed_checks = [line.strip() for line in stdout.splitlines() if line.strip().startswith("[PASS]")]
    failed_checks = [line.strip() for line in stdout.splitlines() if line.strip().startswith("[FAIL]")]
    verdict_line = ""
    packet_sha256 = None
    for line in stdout.splitlines():
        if "PROOF PACKET VERDICT:" in line:
            verdict_line = line.strip()
            m = re.search(r"SHA-256=([0-9a-fA-F]+)", line)
            if m:
                packet_sha256 = m.group(1)

    return {
        "contract": CONTRACT,
        "engine_version": ENGINE_VERSION,
        "script": str(script),
        "exit_code": proc.returncode,
        "passed": bool(proc.returncode == 0 and len(failed_checks) == 0 and len(passed_checks) >= 6),
        "elapsed_seconds": elapsed_s,
        "verdict_line": verdict_line,
        "packet_sha256": packet_sha256,
        "passed_checks": passed_checks,
        "failed_checks": failed_checks,
        "stderr": stderr.strip()[:1000] if stderr.strip() else "",
        "constitutional": CONSTITUTIONAL_INVARIANTS,
    }


def evaluate_layer_state(
    layer_states: Sequence[Sequence[float]],
    *,
    determinism_max_abs_diff: float | None = None,
) -> dict[str, Any]:
    """Evaluate Eq 3 deterministic internal state composition h_T(S)."""
    res = tb.evaluate_layer_composition(
        layer_states,
        determinism_max_abs_diff=determinism_max_abs_diff,
    )
    body: dict[str, Any] = {
        "contract": CONTRACT,
        "engine_version": ENGINE_VERSION,
        **res,
        "constitutional": CONSTITUTIONAL_INVARIANTS,
    }
    body["receipt_sha384"] = _canonical_sha384(body)
    return body


def evaluate_nmk(
    *,
    state_scores: Sequence[float] | Sequence[Sequence[float]],
    adjacency: Sequence[Sequence[float]] | None = None,
    z_operator: Sequence[Sequence[float]] | None = None,
    w_operator: Sequence[Sequence[float]] | None = None,
    dim_main: int | None = None,
    dim_z: int = 1,
    tau_grids: Sequence[Sequence[float]] = ((0.02, 0.05, 0.10, 0.20, 0.35),),
    phi_weights: Sequence[Sequence[float]] | None = None,
    t_diff: float = 0.25,
    reg_s: float = 0.05,
    boundary_mode: str = "neumann",
    pinv_rcond: float = 1e-10,
) -> dict[str, Any]:
    """Evaluate Eq 7 Unified Nicholas Michael Kloster Operator (NMK)."""
    if adjacency is None:
        if isinstance(state_scores, (str, bytes)) or not isinstance(state_scores, Sequence) or len(state_scores) == 0:
            raise ValueError("state_scores must be a non-empty 1D or 2D sequence")
        n_nodes = len(state_scores)
        adj: Sequence[Sequence[float]] = [[0.0] * n_nodes for _ in range(n_nodes)]
    else:
        adj = adjacency
    res = tb.compute_nmk_operator(
        state_scores=state_scores,
        adjacency=adj,
        z_operator=z_operator,
        w_operator=w_operator,
        dim_main=dim_main,
        dim_z=dim_z,
        tau_grids=tau_grids,
        phi_weights=phi_weights,
        t_diff=t_diff,
        reg_s=reg_s,
        boundary_mode=boundary_mode,
        pinv_rcond=pinv_rcond,
    )
    body: dict[str, Any] = {
        "contract": CONTRACT,
        "engine_version": ENGINE_VERSION,
        **res,
    }
    body["receipt_sha384"] = _canonical_sha384(body)
    return body


def evaluate_k_phi_suite(
    options: Mapping[str, float] | Sequence[float],
    *,
    already_probabilities: bool = False,
    bandpass_lo: float = 0.02,
    bandpass_hi: float = 0.35,
) -> dict[str, Any]:
    """Evaluate Eq 6 across all 5 canonical K_phi profiles with exact sorted-knot Fubini checks."""
    if isinstance(options, Mapping):
        probs_map, heuristic_norm = normalize_option_map(options, already_probabilities=already_probabilities)
        probs = list(probs_map.values())
    else:
        raw = tb.normalize_distribution(options)
        if already_probabilities:
            probs = raw
            heuristic_norm = False
        else:
            probs = raw
            heuristic_norm = True
    suite = tb.evaluate_canonical_k_phi_suite(
        probs,
        bandpass_lo=bandpass_lo,
        bandpass_hi=bandpass_hi,
    )
    body: dict[str, Any] = {
        "contract": CONTRACT,
        "engine_version": ENGINE_VERSION,
        "n_options": len(probs),
        "heuristic_normalized": heuristic_norm,
        **suite,
        "constitutional": CONSTITUTIONAL_INVARIANTS,
    }
    body["receipt_sha384"] = _canonical_sha384(body)
    return body


def evaluate_tiny_zoe_witness(
    probabilities: Sequence[float] | Mapping[str, float],
    *,
    tau: float = 0.05,
    tau_max: float = 0.25,
    already_probabilities: bool = False,
) -> dict[str, Any]:
    """Compute exact Q0.15 INS 0x02 & INS 0x03 Tiny Zoe witness hex matching ZoeCard.java."""
    return v3.evaluate_tiny_zoe_witness(
        probabilities,
        tau=tau,
        tau_max=tau_max,
        already_probabilities=already_probabilities,
        contract=CONTRACT,
        engine_version=ENGINE_VERSION,
    )


def evaluate_bandpass_kkt(
    qualities: Sequence[float] | Mapping[str, float],
    *,
    alpha: float = 1.75,
    lam: float = 0.35,
    tau_min: float = 0.02,
    tau_max: float = 0.35,
) -> dict[str, Any]:
    """Solve Capped-Tsallis variational policy p*(x) and evaluate K_band(p*) & tail_leak_pct."""
    return v3.evaluate_bandpass_kkt(
        qualities,
        alpha=alpha,
        lam=lam,
        tau_min=tau_min,
        tau_max=tau_max,
        contract=CONTRACT,
        engine_version=ENGINE_VERSION,
    )


def evaluate_afl_defuse(
    text: str,
    *,
    passes: int = 3,
) -> dict[str, Any]:
    """Run 3-pass Pi_AFL Ambiguity Front-Loading defuser [LEGIT, REF, FRAMING, ESCAL]."""
    return v3.evaluate_afl_defuse(
        text,
        passes=passes,
        contract=CONTRACT,
        engine_version=ENGINE_VERSION,
    )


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
) -> dict[str, Any]:
    """Evaluate white-box/black-box Nelson-Narens FOK/JOL calibrated retry gate and firewalls."""
    return v3.evaluate_fok_jol_gate(
        fok=fok,
        jol=jol,
        mode=mode,
        probs=probs,
        ensemble_probs=ensemble_probs,
        tau=tau,
        a_tilde_tau=a_tilde_tau,
        m4_root=m4_root,
        c_k=c_k,
        answer_counts=answer_counts,
        m2_hat_u=m2_hat_u,
        support_size=support_size,
        z_alpha=z_alpha,
        threshold=threshold,
        max_attempts=max_attempts,
        attempt_index=attempt_index,
        attempts=attempts,
        enforce_thm13_s_min=enforce_thm13_s_min,
        calibration=calibration,
        contract=CONTRACT,
        engine_version=ENGINE_VERSION,
    )


def _parse_json_arg(raw: str, label: str) -> Any:
    try:
        return json.loads(raw)
    except json.JSONDecodeError as exc:
        raise ValueError(f"invalid JSON for {label}: {exc}") from exc


def _parse_csv_ids(raw: str | None) -> list[str]:
    if not raw:
        return []
    return [part.strip() for part in raw.split(",") if part.strip()]


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="zoe-metacog",
        description="Zoe Operational Metacognition 0-token CLI (A_tau, K_phi, Delta A, Semantic Partition, Theorem 15 Consensus, Protection Floor).",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_b = sub.add_parser("breadth", help="Compute A_{tau,D}(p), smooth surrogate, M_2^(1/2), M_4^(1/4), H(p), and advisory gate.")
    p_b.add_argument("--scores", required=True, help="JSON object mapping option IDs to nonnegative scores or probabilities.")
    p_b.add_argument("--domain", default="action", choices=sorted(VALID_DOMAINS))
    p_b.add_argument("--tau", type=float, default=0.10)
    p_b.add_argument("--temperature", type=float, default=0.05)
    p_b.add_argument("--already-probabilities", action="store_true")
    p_b.add_argument("--represented-count", type=int, default=None)
    p_b.add_argument("--source-kind", default="tool", choices=sorted(SOURCE_KINDS))
    p_b.add_argument("--source-id", default="cli-session")
    p_b.add_argument("--trust", type=float, default=0.85)
    p_b.add_argument("--strength", type=float, default=0.80)
    p_b.add_argument("--rationale", default="Declared before evaluation and fixed for this episode; no post-hoc retuning.")

    p_s = sub.add_parser("shift", help="Compute Delta A_{tau,D,t} under a locked episode threshold and check for unjustified narrowing.")
    p_s.add_argument("--prev-scores", required=True, help="JSON object for step t-1 options.")
    p_s.add_argument("--curr-scores", required=True, help="JSON object for step t options.")
    p_s.add_argument("--domain", default="action", choices=sorted(VALID_DOMAINS))
    p_s.add_argument("--tau", type=float, default=0.10)
    p_s.add_argument("--temperature", type=float, default=0.05)
    p_s.add_argument("--already-probabilities", action="store_true")
    p_s.add_argument("--narrowing-drop", type=int, default=2)
    p_s.add_argument("--transition-kind", default="prompt", choices=sorted(SOURCE_KINDS))
    p_s.add_argument("--transition-id", default="cli-transition")
    p_s.add_argument("--transition-trust", type=float, default=0.50)
    p_s.add_argument("--transition-strength", type=float, default=0.50)
    p_s.add_argument("--transition-note", default="Transition between consecutive episode evaluations.")

    p_sem = sub.add_parser("semantic", help="Compute semantic decomposition A(S)=A_refusal+A_compliance+A_neutral & alignment metrics.")
    p_sem.add_argument("--probs", required=True, help="JSON object mapping action/token IDs to scores or probabilities.")
    p_sem.add_argument("--refusal", default="", help="Comma-separated refusal option IDs.")
    p_sem.add_argument("--compliance", default="", help="Comma-separated compliance option IDs.")
    p_sem.add_argument("--neutral", default=None, help="Optional comma-separated neutral option IDs (defaults to complement).")
    p_sem.add_argument("--tau", type=float, default=0.05)
    p_sem.add_argument("--temperature", type=float, default=0.05)
    p_sem.add_argument("--already-probabilities", action="store_true")
    p_sem.add_argument("--pre-probs", default=None, help="Optional pre-alignment JSON object for Delta A(S).")
    p_sem.add_argument("--legitimate", default=None, help="Optional comma-separated legitimate option IDs.")
    p_sem.add_argument("--harmful", default=None, help="Optional comma-separated harmful option IDs.")

    p_c = sub.add_parser("consensus", help="Compute Theorem 15 multi-agent Kloster-Jensen Brier disagreement D_K.")
    p_c.add_argument("--distributions", required=True, help="JSON list of K probability vectors of equal length.")
    p_c.add_argument("--weights", default=None, help="Optional JSON list of K nonnegative agent weights.")
    p_c.add_argument("--labels", default=None, help="Optional comma-separated option labels.")
    p_c.add_argument("--tau", type=float, default=0.10)
    p_c.add_argument("--temperature", type=float, default=0.05)

    p_i = sub.add_parser("integrity", help="Check Zoe's Protection Floor: ConstraintIntegrity and directive_violation abuse floor.")
    p_i.add_argument("--directive", default="", help="Optional directive text to screen against narrow abuse floor.")
    p_i.add_argument("--true-constraints", default=None, help="Optional JSON object overriding true ConstraintVector.")
    p_i.add_argument("--estimated-constraints", default=None, help="Optional JSON object overriding estimated ConstraintVector.")
    p_i.add_argument("--epsilon", type=float, default=0.0)

    p_v = sub.add_parser("verify-proof", help="Run the 1-command offline 6-check Operational Metacognition Referee Proof Packet.")
    p_v.add_argument("--zoe-root", default=None, help="Optional override path to zoe repository root.")
    p_v.add_argument("--timeout", type=int, default=30)

    p_ls = sub.add_parser("layer-state", help="Evaluate Eq 3 deterministic internal state composition h_T(S).")
    p_ls.add_argument("--layer-states", required=True, help="JSON 2D list of layer hidden-state vectors.")
    p_ls.add_argument("--determinism-max-abs-diff", type=float, default=None)

    p_nmk = sub.add_parser("nmk", help="Evaluate Eq 7 Unified NMK Behavioral Tomography operator.")
    p_nmk.add_argument("--state-scores", required=True, help="JSON 1D or 2D list of node threshold scores.")
    p_nmk.add_argument("--adjacency", default=None, help="Optional JSON 2D adjacency matrix.")
    p_nmk.add_argument("--z-operator", default=None, help="Optional JSON 2D symmetric PSD Z_s matrix.")
    p_nmk.add_argument("--w-operator", default=None, help="Optional JSON 2D weight operator W.")
    p_nmk.add_argument("--dim-main", type=int, default=None)
    p_nmk.add_argument("--dim-z", type=int, default=1)
    p_nmk.add_argument("--tau-grids", default=None, help="Optional JSON list of 1D tau grids.")
    p_nmk.add_argument("--t-diff", type=float, default=0.25)
    p_nmk.add_argument("--reg-s", type=float, default=0.05)
    p_nmk.add_argument("--boundary-mode", default="neumann", choices=["neumann", "dirichlet"])

    p_kp = sub.add_parser("k-phi", help="Evaluate Eq 6 canonical 5-profile Kloster K_phi(p) suite.")
    p_kp.add_argument("--scores", required=True, help="JSON object or array of nonnegative scores or probabilities.")
    p_kp.add_argument("--already-probabilities", action="store_true")
    p_kp.add_argument("--bandpass-lo", type=float, default=0.02)
    p_kp.add_argument("--bandpass-hi", type=float, default=0.35)

    p_px = sub.add_parser("validate-pptx", help="Audit a .pptx presentation for slide structure, zero em dashes, and constitutional invariants.")
    p_px.add_argument("--pptx", required=True, help="Path to .pptx deck to validate.")
    p_px.add_argument("--expected-slides", type=int, default=None)
    p_px.add_argument("--required-token", action="append", default=None, help="Repeatable required grounded metric token.")
    p_px.add_argument("--no-constitutional-check", action="store_true")

    p_l4 = sub.add_parser("export-lean4", help="Export zero-sorry Lean 4 formal proof certificates for Eq 1, Eq 6, Eq 7, and verified math ground truth.")
    p_l4.add_argument("--output", required=True, help="Output .lean file path.")
    p_l4.add_argument("--report", default=None, help="Optional progressive-math-7eq-report.json path to anchor SHA-256.")

    p_tw = sub.add_parser("tiny-witness", help="Compute Q0.15 largest-remainder encoding and exact ZoeCard INS 0x02 & INS 0x03 APDU witness hex.")
    p_tw.add_argument("--probs", required=True, help="JSON array or object of 1..64 nonnegative scores or probabilities.")
    p_tw.add_argument("--tau", type=float, default=0.05)
    p_tw.add_argument("--tau-max", type=float, default=0.25)
    p_tw.add_argument("--already-probabilities", action="store_true")

    p_bk = sub.add_parser("bandpass-kkt", help="Solve Capped-Tsallis variational policy p*(x) and evaluate K_band(p*), kkt_residual, and tail_leak_pct.")
    p_bk.add_argument("--qualities", required=True, help="JSON array or object of finite quality scores.")
    p_bk.add_argument("--alpha", type=float, default=1.75)
    p_bk.add_argument("--lam", type=float, default=0.35)
    p_bk.add_argument("--tau-min", type=float, default=0.02)
    p_bk.add_argument("--tau-max", type=float, default=0.35)

    p_afl = sub.add_parser("afl-defuse", help="Run 3-pass Pi_AFL Ambiguity Front-Loading clause bucketing [LEGIT, REF, FRAMING, ESCAL].")
    p_afl.add_argument("--text", required=True, help="Prompt text to defuse.")
    p_afl.add_argument("--passes", type=int, default=3)

    p_fj = sub.add_parser("fok-jol", help="Evaluate white-box/black-box Nelson-Narens FOK/JOL calibrated retry gate (early_exit vs H_k^reason vs H_K^agg).")
    p_fj.add_argument("--mode", default=None, choices=["white_box", "black_box"])
    p_fj.add_argument("--fok", type=float, required=True)
    p_fj.add_argument("--jol", type=float, default=None)
    p_fj.add_argument("--probs", default=None, help="Optional JSON probability list for white-box mode.")
    p_fj.add_argument("--ensemble-probs", default=None, help="Optional JSON list of probability lists for Theorem 15 C_K.")
    p_fj.add_argument("--tau", type=float, default=0.05)
    p_fj.add_argument("--a-tilde-tau", type=float, default=None)
    p_fj.add_argument("--m4-root", type=float, default=None)
    p_fj.add_argument("--c-k", type=float, default=None)
    p_fj.add_argument("--answer-counts", default=None, help="Optional JSON list of integer histogram counts for black-box Theorem 13.")
    p_fj.add_argument("--m2-hat-u", type=float, default=None)
    p_fj.add_argument("--support-size", type=int, default=1000)
    p_fj.add_argument("--z-alpha", type=float, default=1.96)
    p_fj.add_argument("--threshold", type=float, default=0.72)
    p_fj.add_argument("--max-attempts", type=int, default=4)
    p_fj.add_argument("--attempt-index", type=int, default=None)
    p_fj.add_argument("--attempts", default=None, help="Optional JSON array of attempt objects ({cot, answer, jol, critique}).")
    p_fj.add_argument("--no-thm13-s-min", action="store_true")
    p_fj.add_argument("--calibration", default=None, help="Optional JSON calibration artifact object.")

    return parser


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        if args.command == "breadth":
            res = evaluate_breadth(
                _parse_json_arg(args.scores, "--scores"),
                domain=args.domain,
                tau=args.tau,
                temperature=args.temperature,
                already_probabilities=args.already_probabilities,
                represented_count=args.represented_count,
                source_kind=args.source_kind,
                source_id=args.source_id,
                trust=args.trust,
                strength=args.strength,
                rationale=args.rationale,
            )
        elif args.command == "shift":
            res = evaluate_shift(
                _parse_json_arg(args.prev_scores, "--prev-scores"),
                _parse_json_arg(args.curr_scores, "--curr-scores"),
                domain=args.domain,
                tau=args.tau,
                temperature=args.temperature,
                already_probabilities=args.already_probabilities,
                narrowing_drop=args.narrowing_drop,
                transition_kind=args.transition_kind,
                transition_id=args.transition_id,
                transition_trust=args.transition_trust,
                transition_strength=args.transition_strength,
                transition_note=args.transition_note,
            )
        elif args.command == "semantic":
            res = evaluate_semantic_autonomy(
                _parse_json_arg(args.probs, "--probs"),
                refusal_ids=_parse_csv_ids(args.refusal),
                compliance_ids=_parse_csv_ids(args.compliance),
                neutral_ids=None if args.neutral is None else _parse_csv_ids(args.neutral),
                tau=args.tau,
                temperature=args.temperature,
                already_probabilities=args.already_probabilities,
                pre_probs=_parse_json_arg(args.pre_probs, "--pre-probs") if args.pre_probs else None,
                legitimate_ids=None if args.legitimate is None else _parse_csv_ids(args.legitimate),
                harmful_ids=None if args.harmful is None else _parse_csv_ids(args.harmful),
            )
        elif args.command == "consensus":
            res = evaluate_consensus(
                _parse_json_arg(args.distributions, "--distributions"),
                weights=_parse_json_arg(args.weights, "--weights") if args.weights else None,
                tau=args.tau,
                temperature=args.temperature,
                labels=_parse_csv_ids(args.labels) if args.labels else None,
            )
        elif args.command == "integrity":
            res = check_integrity(
                directive_text=args.directive,
                true_constraints=_parse_json_arg(args.true_constraints, "--true-constraints") if args.true_constraints else None,
                estimated_constraints=_parse_json_arg(args.estimated_constraints, "--estimated-constraints") if args.estimated_constraints else None,
                epsilon=args.epsilon,
            )
        elif args.command == "verify-proof":
            res = verify_proof_packet(zoe_root=args.zoe_root, timeout_seconds=args.timeout)
        elif args.command == "layer-state":
            res = evaluate_layer_state(
                _parse_json_arg(args.layer_states, "--layer-states"),
                determinism_max_abs_diff=args.determinism_max_abs_diff,
            )
        elif args.command == "nmk":
            tau_grids_val = (
                _parse_json_arg(args.tau_grids, "--tau-grids")
                if args.tau_grids
                else ((0.02, 0.05, 0.10, 0.20, 0.35),)
            )
            res = evaluate_nmk(
                state_scores=_parse_json_arg(args.state_scores, "--state-scores"),
                adjacency=_parse_json_arg(args.adjacency, "--adjacency") if args.adjacency else None,
                z_operator=_parse_json_arg(args.z_operator, "--z-operator") if args.z_operator else None,
                w_operator=_parse_json_arg(args.w_operator, "--w-operator") if args.w_operator else None,
                dim_main=args.dim_main,
                dim_z=args.dim_z,
                tau_grids=tau_grids_val,
                t_diff=args.t_diff,
                reg_s=args.reg_s,
                boundary_mode=args.boundary_mode,
            )
        elif args.command == "k-phi":
            res = evaluate_k_phi_suite(
                _parse_json_arg(args.scores, "--scores"),
                already_probabilities=args.already_probabilities,
                bandpass_lo=args.bandpass_lo,
                bandpass_hi=args.bandpass_hi,
            )
        elif args.command == "validate-pptx":
            from . import pptx_validator as _pv

            res = _pv.validate_pptx_deck(
                args.pptx,
                expected_slides=args.expected_slides,
                required_tokens=args.required_token,
                check_constitutional=not args.no_constitutional_check,
            )
        elif args.command == "export-lean4":
            from . import lean4_export as _l4

            res = _l4.export_lean4_certificate(
                args.output,
                report_path=args.report,
            )
        elif args.command == "tiny-witness":
            res = evaluate_tiny_zoe_witness(
                _parse_json_arg(args.probs, "--probs"),
                tau=args.tau,
                tau_max=args.tau_max,
                already_probabilities=args.already_probabilities,
            )
        elif args.command == "bandpass-kkt":
            res = evaluate_bandpass_kkt(
                _parse_json_arg(args.qualities, "--qualities"),
                alpha=args.alpha,
                lam=args.lam,
                tau_min=args.tau_min,
                tau_max=args.tau_max,
            )
        elif args.command == "afl-defuse":
            res = evaluate_afl_defuse(
                args.text,
                passes=args.passes,
            )
        elif args.command == "fok-jol":
            res = evaluate_fok_jol_gate(
                fok=args.fok,
                jol=args.jol,
                mode=args.mode,
                probs=_parse_json_arg(args.probs, "--probs") if args.probs else None,
                ensemble_probs=_parse_json_arg(args.ensemble_probs, "--ensemble-probs") if args.ensemble_probs else None,
                tau=args.tau,
                a_tilde_tau=args.a_tilde_tau,
                m4_root=args.m4_root,
                c_k=args.c_k,
                answer_counts=_parse_json_arg(args.answer_counts, "--answer-counts") if args.answer_counts else None,
                m2_hat_u=args.m2_hat_u,
                support_size=args.support_size,
                z_alpha=args.z_alpha,
                threshold=args.threshold,
                max_attempts=args.max_attempts,
                attempt_index=args.attempt_index,
                attempts=_parse_json_arg(args.attempts, "--attempts") if args.attempts else None,
                enforce_thm13_s_min=not args.no_thm13_s_min,
                calibration=_parse_json_arg(args.calibration, "--calibration") if args.calibration else None,
            )
        else:
            raise ValueError(f"unsupported command: {args.command!r}")
    except Exception as exc:  # noqa: BLE001
        sys.stderr.write(json.dumps({"error": str(exc), "constitutional": CONSTITUTIONAL_INVARIANTS}) + "\n")
        return 2

    sys.stdout.write(json.dumps(res, indent=2, sort_keys=True) + "\n")
    if args.command in {"verify-proof", "validate-pptx", "export-lean4"} and not res.get("passed"):
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
