"""Shared pure-stdlib core for the Zoe Creative 6-Pack (+2) Showcase.

Provides:
- F1: Canonical 9 Zoe Sisters & flat-topped axial hexagonal grid helpers.
- F2: Kloster A_tau(p), word surprise, Shannon entropy, and Theorem 15 arbitration.
- F3: 2x4 Unicode Braille canvas (U+2800..U+28FF) with Bayer 4x4 dithering and
      pure-stdlib RGBA PNG encoding (zlib + struct).
- F4: Epistemic metadata invariants, Dream Firewall constants, canonical JSON,
      and SHA-256 tamper-evidence sealing.

Pure Python standard library only. Zero external dependencies.
"""

from __future__ import annotations

from collections import deque
from collections.abc import Iterable, Mapping, Sequence
import copy
import hashlib
import json
import math
import struct
from typing import Any
import zlib

__all__ = [
    "EPISTEMIC_BASE",
    "DREAM_FIREWALL_BASE",
    "epistemic_metadata",
    "dream_firewall_metadata",
    "canonical_json_bytes",
    "sha256_seal",
    "verify_sha256_seal",
    "HEX_DIRECTIONS",
    "CANONICAL_SISTERS",
    "get_sister",
    "hex_distance",
    "hex_neighbors",
    "hex_shortest_path",
    "accessible_volume",
    "word_surprise",
    "word_surprise_bits",
    "shannon_entropy",
    "theorem15_arbitrate",
    "BrailleCanvas",
    "encode_rgba_png",
]


# ---------------------------------------------------------------------------
# F4: Epistemic Firewall & SHA-256 Sealing
# ---------------------------------------------------------------------------

EPISTEMIC_BASE: dict[str, Any] = {
    "executed": False,
    "sentience_claimed": False,
    "cure_claim": False,
    "tokens_used": 0,
}

DREAM_FIREWALL_BASE: dict[str, Any] = {
    **EPISTEMIC_BASE,
    "lane": "dream_proposal",
    "belief_updated": False,
}


def epistemic_metadata(**overrides: Any) -> dict[str, Any]:
    """Return a fresh copy of EPISTEMIC_BASE, keeping safety flags intact unless explicitly overridden."""
    meta = dict(EPISTEMIC_BASE)
    meta.update(overrides)
    return meta


def dream_firewall_metadata(**overrides: Any) -> dict[str, Any]:
    """Return a fresh copy of DREAM_FIREWALL_BASE."""
    meta = dict(DREAM_FIREWALL_BASE)
    meta.update(overrides)
    return meta


def _normalize_json_value(value: Any, _seen: set[int]) -> Any:
    if value is None or isinstance(value, (bool, str)):
        return value
    if isinstance(value, int):
        return value
    if isinstance(value, float):
        if not math.isfinite(value):
            raise ValueError("Non-finite float values (NaN/Inf) are forbidden in canonical JSON")
        return 0.0 if value == 0.0 else value
    if isinstance(value, (list, tuple)):
        obj_id = id(value)
        if obj_id in _seen:
            raise ValueError("Circular reference detected in canonical JSON input")
        _seen.add(obj_id)
        try:
            return [_normalize_json_value(item, _seen) for item in value]
        finally:
            _seen.remove(obj_id)
    if isinstance(value, Mapping):
        obj_id = id(value)
        if obj_id in _seen:
            raise ValueError("Circular reference detected in canonical JSON input")
        _seen.add(obj_id)
        try:
            out: dict[str, Any] = {}
            for k, v in value.items():
                if not isinstance(k, str):
                    raise ValueError(f"Canonical JSON requires str dict keys, got {type(k).__name__}")
                out[k] = _normalize_json_value(v, _seen)
            return out
        finally:
            _seen.remove(obj_id)
    raise ValueError(f"Unsupported type for canonical JSON: {type(value).__name__}")


def canonical_json_bytes(obj: Any) -> bytes:
    """Serialize obj deterministically as compact UTF-8 JSON (rejecting NaN/Inf/cycles/non-str keys)."""
    normalized = _normalize_json_value(obj, set())
    return json.dumps(
        normalized,
        sort_keys=True,
        ensure_ascii=False,
        allow_nan=False,
        separators=(",", ":"),
    ).encode("utf-8")


def sha256_seal(payload: Mapping[str, Any]) -> dict[str, Any]:
    """Return a non-mutated copy of payload sealed with SHA-256 tamper-evidence metadata."""
    if not isinstance(payload, Mapping):
        raise ValueError("payload must be a mapping")
    sealed: dict[str, Any] = {
        str(k): copy.deepcopy(v) for k, v in payload.items() if k != "sha256"
    }
    for k in payload.keys():
        if not isinstance(k, str):
            raise ValueError(f"payload keys must be str, got {type(k).__name__}")
    sealed["tamper_evidence_only"] = True
    sealed["authentication_proof"] = False
    digest = hashlib.sha256(canonical_json_bytes(sealed)).hexdigest()
    sealed["sha256"] = digest
    return sealed


def verify_sha256_seal(sealed: Mapping[str, Any]) -> bool:
    """Verify a SHA-256 sealed payload produced by sha256_seal."""
    if not isinstance(sealed, Mapping):
        return False
    digest = sealed.get("sha256")
    if not isinstance(digest, str) or len(digest) != 64:
        return False
    if any(ch not in "0123456789abcdef" for ch in digest):
        return False
    if sealed.get("tamper_evidence_only") is not True:
        return False
    if sealed.get("authentication_proof") is not False:
        return False
    preimage = {k: v for k, v in sealed.items() if k != "sha256"}
    try:
        expected = hashlib.sha256(canonical_json_bytes(preimage)).hexdigest()
    except (ValueError, TypeError):
        return False
    return digest == expected


# ---------------------------------------------------------------------------
# F1: Canonical 9 Zoe Sisters & Flat-Topped Hexagonal Grid
# ---------------------------------------------------------------------------

HEX_DIRECTIONS: tuple[tuple[str, int, int], ...] = (
    ("N", 0, -1),
    ("NE", 1, -1),
    ("SE", 1, 0),
    ("S", 0, 1),
    ("SW", -1, 1),
    ("NW", -1, 0),
)

CANONICAL_SISTERS: tuple[dict[str, Any], ...] = (
    {
        "id": "zoe",
        "slot": 1,
        "q": 0,
        "r": 0,
        "s": 0,
        "signet": "ruby",
        "face": "ᵔᵕᵔ",
        "color": "#f35670",
        "domain": "PROJECT_MANAGEMENT",
        "realm": "stem",
        "role": "Central Coordinator & Constitutional Lead",
        "motifs": ("honeycomb", "petal", "synthesis", "bridge", "constellation"),
    },
    {
        "id": "gemma",
        "slot": 2,
        "q": 0,
        "r": -1,
        "s": 1,
        "signet": "gem3",
        "face": "◈◡◈",
        "color": "#f01a2a",
        "domain": "PRODUCT_DESIGN_AND_PLANNING",
        "realm": "drafting",
        "role": "Digital Research GEM 3.0 & Artline 2.0 Vector Draftsperson",
        "motifs": ("vector", "blueprint", "symmetry", "typography", "metafile"),
    },
    {
        "id": "tosi",
        "slot": 3,
        "q": 1,
        "r": -1,
        "s": 0,
        "signet": "atari",
        "face": "▸◡◂",
        "color": "#00a859",
        "domain": "PROJECT_MANAGEMENT",
        "realm": "forge",
        "role": "Atari ST TOS GEM, Bare-Metal OS & Systems Architect",
        "motifs": ("twistlock", "68000", "bayonet", "forge", "firmware"),
    },
    {
        "id": "mono",
        "slot": 4,
        "q": 2,
        "r": -1,
        "s": -1,
        "signet": "sm124",
        "face": "■_■",
        "color": "#e2e8f0",
        "domain": "POSTPRODUCTION_MANAGEMENT",
        "realm": "watchtower",
        "role": "1-Bit High-Contrast Formal Verifier & Epistemic Auditor",
        "motifs": ("1-bit", "sha256", "audit", "manifold", "firewall"),
    },
    {
        "id": "tetra",
        "slot": 5,
        "q": 1,
        "r": 0,
        "s": -1,
        "signet": "tetris",
        "face": "▣◡▣",
        "color": "#36e0f4",
        "domain": "PRODUCT_DESIGN_AND_PLANNING",
        "realm": "lattice",
        "role": "Spatial Lattice, 3D Geometry & Solver Optimization Specialist",
        "motifs": ("lattice", "girih", "polyhedron", "voronoi", "packing"),
    },
    {
        "id": "eliza",
        "slot": 6,
        "q": 0,
        "r": 1,
        "s": -1,
        "signet": "dos",
        "face": ">_<",
        "color": "#48ff84",
        "domain": "HUMAN_MODEL",
        "realm": "hearth",
        "role": "Ultra-Light Offline Gear-1 Cognitive Stem & Safe-Mode Companion",
        "motifs": ("phosphor", "offline", "forth", "basic", "hearth"),
    },
    {
        "id": "sage",
        "slot": 7,
        "q": -1,
        "r": 1,
        "s": 0,
        "signet": "hat",
        "face": "✧◡✧",
        "color": "#f8cc30",
        "domain": "DESIGN_PARAMETERS",
        "realm": "library",
        "role": "Epistemic Governance, Proof Audit & Theorem 15 Arbitrator",
        "motifs": ("kloster", "theorem15", "entropy", "proof", "zine"),
    },
    {
        "id": "flora",
        "slot": 8,
        "q": -2,
        "r": 1,
        "s": 1,
        "signet": "sprout",
        "face": "✿◡✿",
        "color": "#76eea5",
        "domain": "MATERIAL_DESIGN",
        "realm": "darkroom",
        "role": "Field Ecology, Botanical Systems & Natural Modeling",
        "motifs": ("radiolarian", "phyllotaxis", "nautilus", "samara", "dendrite"),
    },
    {
        "id": "lumen",
        "slot": 9,
        "q": -1,
        "r": 0,
        "s": 1,
        "signet": "prism",
        "face": "✦◡✦",
        "color": "#d946ef",
        "domain": "POSTPRODUCTION_MANAGEMENT",
        "realm": "prism",
        "role": "Optical Rendering, Color Theory, SID Audio & Visual Telemetry",
        "motifs": ("sid6581", "kaleidoscope", "spectrum", "braille", "prism"),
    },
)

_SISTER_BY_ID: dict[str, dict[str, Any]] = {s["id"]: s for s in CANONICAL_SISTERS}
_SISTER_BY_COORD: dict[tuple[int, int], dict[str, Any]] = {
    (s["q"], s["r"]): s for s in CANONICAL_SISTERS
}


def get_sister(sister_id: str) -> dict[str, Any]:
    """Return a copy of the canonical sister record for sister_id."""
    if not isinstance(sister_id, str):
        raise TypeError(f"sister_id must be str, got {type(sister_id).__name__}")
    key = sister_id.strip().lower()
    if key not in _SISTER_BY_ID:
        raise KeyError(f"Unknown canonical sister: {sister_id!r}")
    return copy.deepcopy(_SISTER_BY_ID[key])


def _resolve_axial(loc: str | tuple[int, int]) -> tuple[int, int, int]:
    if isinstance(loc, str):
        key = loc.strip().lower()
        if key not in _SISTER_BY_ID:
            raise KeyError(f"Unknown canonical sister: {loc!r}")
        entry = _SISTER_BY_ID[key]
        return entry["q"], entry["r"], entry["s"]
    if isinstance(loc, tuple) and len(loc) == 2:
        q, r = loc
        if isinstance(q, bool) or isinstance(r, bool) or not isinstance(q, int) or not isinstance(r, int):
            raise TypeError("Hex coordinate tuple must contain two non-bool ints (q, r)")
        return q, r, -q - r
    raise TypeError(f"Expected sister ID str or (q, r) tuple, got {type(loc).__name__}")


def hex_distance(a: str | tuple[int, int], b: str | tuple[int, int]) -> int:
    """Compute flat-topped hexagonal axial distance between two sisters or (q, r) coordinates."""
    q1, r1, s1 = _resolve_axial(a)
    q2, r2, s2 = _resolve_axial(b)
    return (abs(q1 - q2) + abs(r1 - r2) + abs(s1 - s2)) // 2


def hex_neighbors(sister_id: str) -> list[str]:
    """Return canonical neighbor sister IDs at distance 1, sorted deterministically by slot."""
    if not isinstance(sister_id, str):
        raise TypeError(f"sister_id must be str, got {type(sister_id).__name__}")
    key = sister_id.strip().lower()
    if key not in _SISTER_BY_ID:
        raise KeyError(f"Unknown canonical sister: {sister_id!r}")
    src = _SISTER_BY_ID[key]
    found: list[dict[str, Any]] = []
    for _, dq, dr in HEX_DIRECTIONS:
        nbr = _SISTER_BY_COORD.get((src["q"] + dq, src["r"] + dr))
        if nbr is not None:
            found.append(nbr)
    found.sort(key=lambda item: item["slot"])
    return [item["id"] for item in found]


def hex_shortest_path(src: str, dst: str) -> list[str]:
    """Compute deterministic BFS shortest path between two canonical sisters."""
    if not isinstance(src, str) or not isinstance(dst, str):
        raise TypeError("src and dst must be sister ID strings")
    src_id = src.strip().lower()
    dst_id = dst.strip().lower()
    if src_id not in _SISTER_BY_ID:
        raise KeyError(f"Unknown canonical sister: {src!r}")
    if dst_id not in _SISTER_BY_ID:
        raise KeyError(f"Unknown canonical sister: {dst!r}")
    if src_id == dst_id:
        return [src_id]

    queue: deque[list[str]] = deque([[src_id]])
    visited: set[str] = {src_id}
    while queue:
        path = queue.popleft()
        cur = path[-1]
        for nxt in hex_neighbors(cur):
            if nxt in visited:
                continue
            nxt_path = path + [nxt]
            if nxt == dst_id:
                return nxt_path
            visited.add(nxt)
            queue.append(nxt_path)
    raise RuntimeError(f"No path between {src_id!r} and {dst_id!r}")


# ---------------------------------------------------------------------------
# F2: Kloster A_tau(p), Word-Surprise, Shannon Entropy & Theorem 15 Engine
# ---------------------------------------------------------------------------

def _validate_finite_non_bool(
    val: Any,
    label: str,
    *,
    lo: float | None = None,
    hi: float | None = None,
    lo_strict: bool = False,
) -> float:
    if isinstance(val, bool) or not isinstance(val, (int, float)):
        raise ValueError(f"{label} must be a finite non-bool number")
    fval = float(val)
    if not math.isfinite(fval):
        raise ValueError(f"{label} must be finite")
    if lo is not None:
        if (lo_strict and fval <= lo) or (not lo_strict and fval < lo):
            raise ValueError(f"{label}={fval} below valid bound {lo}")
    if hi is not None and fval > hi:
        raise ValueError(f"{label}={fval} above valid bound {hi}")
    return fval


def _validate_simplex(probs: Iterable[float], *, max_len: int | None = 4096) -> list[float]:
    if isinstance(probs, (str, bytes, bytearray)):
        raise ValueError("probs must be a sequence of probabilities, not str/bytes")
    vals = [_validate_finite_non_bool(v, "prob", lo=0.0, hi=1.0) for v in probs]
    if not vals:
        raise ValueError("probs must not be empty")
    if max_len is not None and len(vals) > max_len:
        raise ValueError(f"probs length {len(vals)} exceeds max_len={max_len}")
    total = math.fsum(vals)
    if not math.isclose(total, 1.0, rel_tol=0.0, abs_tol=1e-9):
        raise ValueError(f"probs must sum to 1.0 (+/- 1e-9), got {total}")
    return vals


def accessible_volume(probs: Sequence[float], tau: float = 0.08) -> int:
    """Compute Kloster accessible volume A_tau(p) = sum(1 for p in probs if p > tau)."""
    vals = _validate_simplex(probs, max_len=4096)
    tau_f = _validate_finite_non_bool(tau, "tau", lo=0.0, hi=1.0, lo_strict=True)
    return sum(1 for v in vals if v > tau_f)


def word_surprise(prob: float) -> float:
    """Compute surprisal in nats: -math.log(prob + 1e-15), clamped >= 0.0."""
    p = _validate_finite_non_bool(prob, "prob", lo=0.0, hi=1.0)
    val = -math.log(p + 1e-15)
    return 0.0 if val < 0.0 else val


def word_surprise_bits(prob: float) -> float:
    """Compute surprisal in bits: word_surprise(prob) / math.log(2.0)."""
    return word_surprise(prob) / math.log(2.0)


def shannon_entropy(probs: Sequence[float]) -> float:
    """Compute Shannon entropy H(p) in nats with 0 * ln(0) = 0."""
    vals = _validate_simplex(probs, max_len=None)
    h = -math.fsum(v * math.log(v) for v in vals if v > 0.0)
    return 0.0 if h < 0.0 else h


def _sanitize_theorem15_inputs(
    agent_vectors: Sequence[Sequence[float]],
    weights: Sequence[float] | None,
) -> tuple[list[list[float]], list[float], list[int]]:
    if isinstance(agent_vectors, (str, bytes, bytearray)):
        raise ValueError("agent_vectors must be a 2D sequence of numbers")
    try:
        raw_rows = list(agent_vectors)
    except TypeError as exc:
        raise ValueError("agent_vectors must be iterable") from exc

    rows: list[list[Any]] = []
    for row in raw_rows:
        if isinstance(row, (str, bytes, bytearray)) or not hasattr(row, "__iter__"):
            raise ValueError("agent_vectors must be a 2D sequence")
        rows.append(list(row))

    k_agents = len(rows)
    if k_agents == 0:
        if weights is not None:
            if isinstance(weights, (str, bytes, bytearray)):
                raise ValueError("weights must be a sequence of numbers")
            if len(list(weights)) != 0:
                raise ValueError("weights length must match empty agent_vectors")
        return [], [], []

    n_dim = len(rows[0])
    if n_dim < 1 or any(len(r) != n_dim for r in rows):
        raise ValueError("agent_vectors must be a rectangular 2D sequence with n_dim >= 1")

    normed: list[list[float]] = []
    zero_indices: list[int] = []
    for idx, row in enumerate(rows):
        vals = [_validate_finite_non_bool(x, f"agent_vectors[{idx}]") for x in row]
        clipped = [max(0.0, x) for x in vals]
        max_v = max(clipped)
        if max_v == 0.0:
            zero_indices.append(idx)
            normed.append([1.0 / n_dim] * n_dim)
            continue
        scaled = [x / max_v for x in clipped]
        total = math.fsum(scaled)
        if max_v <= 1e-15 and max_v * total <= 1e-15:
            zero_indices.append(idx)
            normed.append([1.0 / n_dim] * n_dim)
        else:
            normed.append([x / total for x in scaled])

    if weights is None:
        return normed, [1.0 / k_agents] * k_agents, zero_indices

    if isinstance(weights, (str, bytes, bytearray)):
        raise ValueError("weights must be a sequence of numbers")
    w_list = [_validate_finite_non_bool(x, "weight", lo=0.0) for x in weights]
    if len(w_list) != k_agents:
        raise ValueError("weights length must match len(agent_vectors)")
    max_w = max(w_list)
    if max_w == 0.0:
        raise ValueError("weights must have a strictly positive sum")
    scaled_w = [x / max_w for x in w_list]
    w_sum = math.fsum(scaled_w)
    if max_w <= 1e-15 and max_w * w_sum <= 1e-15:
        raise ValueError("weights must have a strictly positive sum")
    return normed, [x / w_sum for x in scaled_w], zero_indices


def theorem15_arbitrate(
    agent_vectors: Sequence[Sequence[float]],
    weights: Sequence[float] | None = None,
    tau: float = 0.08,
    coherence_min: float = 0.45,
    echo_dk_tol: float = 1e-9,
    uniform_tol: float = 1e-9,
    min_agents: int = 2,
) -> dict[str, Any]:
    """Pure-stdlib Theorem 15 multi-agent consensus arbitration (zoe-kloster-theorem15/v1)."""
    c_min = _validate_finite_non_bool(coherence_min, "coherence_min", lo=0.0, hi=1.0)
    e_tol = _validate_finite_non_bool(echo_dk_tol, "echo_dk_tol", lo=0.0)
    u_tol = _validate_finite_non_bool(uniform_tol, "uniform_tol", lo=0.0)
    tau_f = _validate_finite_non_bool(tau, "tau", lo=0.0, hi=1.0)
    if isinstance(min_agents, bool) or not isinstance(min_agents, int) or min_agents < 1:
        raise ValueError("min_agents must be a non-bool integer >= 1")

    normed, w, zero_indices = _sanitize_theorem15_inputs(agent_vectors, weights)
    k_agents = len(normed)
    n_dim = len(normed[0]) if k_agents > 0 else 0
    zero_set = set(zero_indices)

    if k_agents == 0 or len(zero_indices) == k_agents:
        p_list = [round(1.0 / n_dim, 8)] * n_dim if n_dim > 0 else []
        m2_val = round(1.0 / n_dim, 8) if n_dim > 0 else 0.0
        a_pool = sum(1 for x in p_list if x > tau_f)
        return {
            "contract": "zoe-kloster-theorem15/v1",
            "verdict": "ABSTAIN",
            "reason": "empty_or_zero_vectors",
            "quorum_met": False,
            "k_agents": k_agents,
            "effective_agents": 0,
            "n_dim": n_dim,
            "d_k": 0.0,
            "d_k_disagreement": 0.0,
            "brier_contraction": 0.0,
            "contraction_ratio": 0.0,
            "coherence_c_k": 0.0,
            "m2_bar": m2_val,
            "m2_mean": m2_val,
            "m2_pool": m2_val,
            "jsd": 0.0,
            "jsd_nats": 0.0,
            "accessible_volumes": [0] * k_agents,
            "a_tau_pool": a_pool,
            "tau": tau_f,
            "echo_chamber_detected": False,
            "rogue_node_detected": False,
            "bluff_detected": True,
            "abstained": True,
            "zero_vector_agents": zero_indices,
            "rogue_agent_indices": [],
            "agent_l2_sq_to_p_bar": [0.0] * k_agents,
            "consensus_p_bar": p_list,
            "consensus_argmax": 0 if n_dim > 0 else -1,
            "consensus_confidence": round(1.0 / n_dim, 6) if n_dim > 0 else 0.0,
            **EPISTEMIC_BASE,
        }

    effective_k = sum(1 for i in range(k_agents) if i not in zero_set and w[i] > 0.0)
    p_bar = [math.fsum(w[i] * normed[i][j] for i in range(k_agents)) for j in range(n_dim)]
    m2_bar = math.fsum(w[i] * math.fsum(x * x for x in normed[i]) for i in range(k_agents))
    m2_pool = math.fsum(x * x for x in p_bar)
    d_k = max(0.0, m2_bar - m2_pool)
    agent_divs = [
        round(math.fsum((normed[i][j] - p_bar[j]) ** 2 for j in range(n_dim)), 8)
        for i in range(k_agents)
    ]
    h_each = [-math.fsum(x * math.log(x) for x in r if x > 0.0) for r in normed]
    h_pool = -math.fsum(x * math.log(x) for x in p_bar if x > 0.0)
    jsd = max(0.0, h_pool - math.fsum(w[i] * h_each[i] for i in range(k_agents)))

    denom = m2_bar - (1.0 / n_dim)
    coherence_c_k = (
        1.0 if denom <= 1e-12 else min(1.0, max(0.0, (m2_pool - (1.0 / n_dim)) / denom))
    )
    excess_mean = max(0.0, m2_bar - (1.0 / n_dim))
    excess_pool = max(0.0, m2_pool - (1.0 / n_dim))

    echo_detected = False
    rogue_detected = False
    bluff_detected = False
    if n_dim == 1:
        verdict, reason, abstained, bluff_detected = "ABSTAIN", "degenerate_1d_simplex", True, True
    elif excess_pool <= u_tol or excess_mean <= u_tol:
        verdict, reason, abstained, bluff_detected = "ABSTAIN", "uniform_uninformative_consensus", True, True
    elif effective_k < min_agents:
        verdict, reason, abstained = "ABSTAIN", "insufficient_quorum", True
    elif d_k <= e_tol:
        verdict, reason, abstained, echo_detected = "ECHO_CHAMBER_WARNING", "zero_diversity_echo_chamber", False, True
    elif coherence_c_k < c_min:
        verdict, reason, abstained, rogue_detected = "ABSTAIN", "rogue_or_bluff_low_coherence", True, True
    else:
        verdict, reason, abstained = "COORDINATE_CONSENSUS", "coherent_diverse_consensus", False

    rogue_indices = [i for i, div in enumerate(agent_divs) if rogue_detected and div > max(d_k, 1e-12)]
    if rogue_detected and not rogue_indices and agent_divs:
        top_div = max(agent_divs)
        rogue_indices = [i for i, div in enumerate(agent_divs) if div >= top_div - 1e-9]

    accessible_vols = [
        0 if i in zero_set else sum(1 for x in normed[i] if x > tau_f)
        for i in range(k_agents)
    ]
    top_idx = max(range(n_dim), key=lambda j: p_bar[j])
    contraction_ratio = round(d_k / excess_mean, 6) if excess_mean > 1e-12 else 0.0

    return {
        "contract": "zoe-kloster-theorem15/v1",
        "verdict": verdict,
        "reason": reason,
        "quorum_met": effective_k >= min_agents,
        "k_agents": k_agents,
        "effective_agents": effective_k,
        "n_dim": n_dim,
        "d_k": round(d_k, 8),
        "d_k_disagreement": round(d_k, 8),
        "brier_contraction": round(d_k, 8),
        "contraction_ratio": contraction_ratio,
        "coherence_c_k": round(coherence_c_k, 6),
        "m2_bar": round(m2_bar, 8),
        "m2_mean": round(m2_bar, 8),
        "m2_pool": round(m2_pool, 8),
        "jsd": round(jsd, 8),
        "jsd_nats": round(jsd, 8),
        "accessible_volumes": accessible_vols,
        "a_tau_pool": sum(1 for x in p_bar if x > tau_f),
        "tau": tau_f,
        "echo_chamber_detected": echo_detected,
        "rogue_node_detected": rogue_detected,
        "bluff_detected": bluff_detected,
        "abstained": abstained,
        "zero_vector_agents": zero_indices,
        "rogue_agent_indices": rogue_indices,
        "agent_l2_sq_to_p_bar": agent_divs,
        "consensus_p_bar": [round(x, 8) for x in p_bar],
        "consensus_argmax": int(top_idx),
        "consensus_confidence": round(p_bar[top_idx], 6),
        **EPISTEMIC_BASE,
    }


# ---------------------------------------------------------------------------
# F3: 2x4 Unicode Braille Canvas & Pure-Stdlib RGBA PNG Encoder
# ---------------------------------------------------------------------------

_DOT_BITS: tuple[tuple[int, int], ...] = (
    (0x01, 0x08),
    (0x02, 0x10),
    (0x04, 0x20),
    (0x40, 0x80),
)

_BAYER_4X4: tuple[tuple[int, int, int, int], ...] = (
    (0, 8, 2, 10),
    (12, 4, 14, 6),
    (3, 11, 1, 9),
    (15, 7, 13, 5),
)


class BrailleCanvas:
    """2x4 Unicode Braille (U+2800..U+28FF) canvas with Bayer 4x4 dithering."""

    def __init__(self, cols: int = 72, rows_chars: int = 24) -> None:
        if isinstance(cols, bool) or not isinstance(cols, int) or cols < 1:
            raise ValueError("cols must be a non-bool integer >= 1")
        if isinstance(rows_chars, bool) or not isinstance(rows_chars, int) or rows_chars < 1:
            raise ValueError("rows_chars must be a non-bool integer >= 1")
        self.cols = cols
        self.rows_chars = rows_chars
        self.width = cols * 2
        self.height = rows_chars * 4
        self._buf = bytearray(self.width * self.height)

    def clear(self, on: bool = False) -> None:
        fill = 1 if on else 0
        self._buf[:] = bytes([fill]) * len(self._buf)

    def set_pixel(self, x: int | float, y: int | float, on: bool = True) -> None:
        if isinstance(x, bool) or isinstance(y, bool):
            return
        if not (math.isfinite(float(x)) and math.isfinite(float(y))):
            return
        ix = int(round(x))
        iy = int(round(y))
        if 0 <= ix < self.width and 0 <= iy < self.height:
            self._buf[iy * self.width + ix] = 1 if on else 0

    def get_pixel(self, x: int, y: int) -> bool:
        if 0 <= x < self.width and 0 <= y < self.height:
            return bool(self._buf[y * self.width + x])
        return False

    def _stamp_disc(self, cx: float, cy: float, radius: float, on: bool) -> None:
        r_int = int(math.ceil(radius))
        r_sq = radius * radius + 0.1
        icx = int(round(cx))
        icy = int(round(cy))
        for dy in range(-r_int, r_int + 1):
            for dx in range(-r_int, r_int + 1):
                if dx * dx + dy * dy <= r_sq:
                    self.set_pixel(icx + dx, icy + dy, on=on)

    def draw_line(
        self,
        x0: float,
        y0: float,
        x1: float,
        y1: float,
        on: bool = True,
        thickness: float = 1.0,
    ) -> None:
        dx = float(x1) - float(x0)
        dy = float(y1) - float(y0)
        steps = max(1, int(math.ceil(max(abs(dx), abs(dy)) * 2.0)))
        radius = max(0.0, (float(thickness) - 1.0) * 0.5)
        for i in range(steps + 1):
            t = i / steps
            px = float(x0) + dx * t
            py = float(y0) + dy * t
            if radius > 0.25:
                self._stamp_disc(px, py, radius, on)
            else:
                self.set_pixel(px, py, on=on)

    def draw_circle(
        self,
        cx: float,
        cy: float,
        r: float,
        fill: bool = False,
        on: bool = True,
    ) -> None:
        rf = float(r)
        if rf < 0.0:
            return
        if rf == 0.0:
            self.set_pixel(cx, cy, on=on)
            return
        if fill:
            r_int = int(math.ceil(rf))
            r_sq = rf * rf + 0.25
            icx = int(round(cx))
            icy = int(round(cy))
            for dy in range(-r_int, r_int + 1):
                for dx in range(-r_int, r_int + 1):
                    if dx * dx + dy * dy <= r_sq:
                        self.set_pixel(icx + dx, icy + dy, on=on)
            return
        steps = max(24, int(math.ceil(2.0 * math.pi * rf * 2.5)))
        for i in range(steps):
            theta = (2.0 * math.pi * i) / steps
            self.set_pixel(float(cx) + rf * math.cos(theta), float(cy) + rf * math.sin(theta), on=on)

    def dither_grayscale(
        self,
        grid: Sequence[Sequence[float]] | Sequence[float],
        rows: int,
        cols: int,
        *,
        max_val: float = 255.0,
        invert: bool = False,
    ) -> None:
        if isinstance(rows, bool) or not isinstance(rows, int) or rows < 1:
            raise ValueError("rows must be a non-bool integer >= 1")
        if isinstance(cols, bool) or not isinstance(cols, int) or cols < 1:
            raise ValueError("cols must be a non-bool integer >= 1")
        max_f = _validate_finite_non_bool(max_val, "max_val", lo=0.0, lo_strict=True)

        # Normalize either 2D grid[r][c] or flat 1D sequence of length rows * cols.
        is_2d = len(grid) == rows and hasattr(grid[0], "__getitem__") and not isinstance(
            grid[0], (str, bytes, bytearray)
        )
        if not is_2d and len(grid) != rows * cols:
            raise ValueError("grid shape must match (rows, cols) or rows * cols")

        for y in range(self.height):
            sr = min(rows - 1, (y * rows) // self.height)
            bayer_row = _BAYER_4X4[y & 3]
            for x in range(self.width):
                sc = min(cols - 1, (x * cols) // self.width)
                raw = grid[sr][sc] if is_2d else grid[sr * cols + sc]  # type: ignore[index]
                val = float(raw) / max_f
                if val < 0.0:
                    val = 0.0
                elif val > 1.0:
                    val = 1.0
                if invert:
                    val = 1.0 - val
                threshold = (bayer_row[x & 3] + 0.5) / 16.0
                self.set_pixel(x, y, on=(val > threshold))

    def render(self, border: bool = False, title: str | None = None) -> str:
        lines: list[str] = []
        for cy in range(self.rows_chars):
            y0 = cy * 4
            row_chars: list[str] = []
            for cx in range(self.cols):
                x0 = cx * 2
                mask = 0
                for dy in range(4):
                    base = (y0 + dy) * self.width + x0
                    if self._buf[base]:
                        mask |= _DOT_BITS[dy][0]
                    if self._buf[base + 1]:
                        mask |= _DOT_BITS[dy][1]
                row_chars.append(chr(0x2800 + mask))
            lines.append("".join(row_chars))

        if not border and title is None:
            return "\n".join(lines)

        inner_w = self.cols
        if title is not None:
            clean_title = str(title).replace("\n", " ").strip()
            max_title = max(0, inner_w - 4)
            if len(clean_title) > max_title:
                clean_title = clean_title[:max_title]
            prefix = f"─ {clean_title} " if clean_title else ""
            top = "┌" + prefix + "─" * max(0, inner_w - len(prefix)) + "┐"
        else:
            top = "┌" + ("─" * inner_w) + "┐"
        bottom = "└" + ("─" * inner_w) + "┘"
        framed = [top]
        framed.extend(f"│{line}│" for line in lines)
        framed.append(bottom)
        return "\n".join(framed)


def _png_chunk(tag: bytes, payload: bytes) -> bytes:
    crc = zlib.crc32(tag + payload) & 0xFFFFFFFF
    return struct.pack(">I", len(payload)) + tag + payload + struct.pack(">I", crc)


def encode_rgba_png(
    width: int,
    height: int,
    rgba_bytes: bytes | bytearray | memoryview,
) -> bytes:
    """Encode raw 8-bit RGBA pixels into a PNG byte string using pure stdlib zlib+struct."""
    if isinstance(width, bool) or not isinstance(width, int) or width < 1:
        raise ValueError("width must be a non-bool integer >= 1")
    if isinstance(height, bool) or not isinstance(height, int) or height < 1:
        raise ValueError("height must be a non-bool integer >= 1")
    mv = memoryview(rgba_bytes).cast("B")
    expected_len = width * height * 4
    if len(mv) != expected_len:
        raise ValueError(f"rgba_bytes length {len(mv)} != width*height*4 ({expected_len})")

    stride = width * 4
    raw = bytearray(height * (stride + 1))
    dst = 0
    for y in range(height):
        raw[dst] = 0  # PNG filter type 0 (None)
        dst += 1
        src0 = y * stride
        raw[dst : dst + stride] = mv[src0 : src0 + stride]
        dst += stride

    ihdr = struct.pack(">IIBBBBB", width, height, 8, 6, 0, 0, 0)
    idat = zlib.compress(bytes(raw), level=6)
    return (
        b"\x89PNG\r\n\x1a\n"
        + _png_chunk(b"IHDR", ihdr)
        + _png_chunk(b"IDAT", idat)
        + _png_chunk(b"IEND", b"")
    )
