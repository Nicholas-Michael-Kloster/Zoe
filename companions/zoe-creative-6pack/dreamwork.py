#!/usr/bin/env python3
"""R8 Offline Dreamwork Engine — REM Hex Recombination & Morning Dream Cards.

Pure Python standard library + creative_common.py only.
Strict Epistemic Dream Firewall:
  lane="dream_proposal", executed=False, belief_updated=False,
  sentience_claimed=False, cure_claim=False, tokens_used=0.
"""

from __future__ import annotations

import argparse
from collections import Counter
from collections.abc import Mapping, Sequence
import hashlib
import json
import math
from pathlib import Path
import random
import re
import sys
from typing import Any
from xml.sax.saxutils import escape as xml_escape

import creative_common as cc

__all__ = [
    "SEMANTIC_BINS",
    "DEFAULT_TAU",
    "DEFAULT_SEEDS",
    "normalize_seeds",
    "motif_to_simplex",
    "rem_recombine_sweep",
    "build_morning_dream_card",
    "render_constellation_svg",
    "main",
]

SEMANTIC_BINS = 12
DEFAULT_TAU = 0.08
DEFAULT_RNG_SEED = 7

DEFAULT_SEEDS: tuple[dict[str, str], ...] = (
    {"sister": "zoe", "motif": "petal honeycomb cadence poem"},
    {"sister": "gemma", "motif": "gem vdi artline vector symmetry"},
    {"sister": "tosi", "motif": "72mm twistlock bayonet escapement"},
    {"sister": "mono", "motif": "1-bit sha256 manifold audit"},
    {"sister": "tetra", "motif": "girih pentagon lattice packing"},
    {"sister": "eliza", "motif": "offline forth basic phosphor hearth"},
    {"sister": "sage", "motif": "kloster a_tau entropy theorem15 proof"},
    {"sister": "flora", "motif": "haeckel radiolarian phyllotaxis samara"},
    {"sister": "lumen", "motif": "mos 6581 sid arpeggio braille prism"},
)


def _normalize_canonical_numbers(value: Any) -> Any:
    """Normalize integer-valued floats to int for cross-language JS/Python JSON parity."""
    if isinstance(value, bool) or value is None or isinstance(value, str):
        return value
    if isinstance(value, int):
        return value
    if isinstance(value, float):
        if not math.isfinite(value):
            raise ValueError(f"Non-finite float not permitted: {value!r}")
        if value == 0.0:
            return 0
        if value.is_integer() and abs(value) < 1e15:
            return int(value)
        return value
    if isinstance(value, (list, tuple)):
        return [_normalize_canonical_numbers(v) for v in value]
    if isinstance(value, Mapping):
        return {str(k): _normalize_canonical_numbers(v) for k, v in value.items()}
    return value


def _clean_motif_text(raw: Any) -> str:
    text = str(raw).replace("\r", " ").replace("\n", " ").strip()
    text = re.sub(r"\s+", " ", text)
    return text[:240]


def _normalize_motif_key(motif: str) -> str:
    tokens = re.findall(r"[a-z0-9]+", motif.lower())
    return " ".join(tokens) if tokens else motif.strip().lower()


def normalize_seeds(seeds: Sequence[Mapping[str, Any] | str] | str | None) -> list[dict[str, Any]]:
    """Validate and normalize dream seeds across the 9 canonical sisters.

    Accepts None (curated DEFAULT_SEEDS), [] (returns []), str lines, or a sequence
    of dicts/strings. Unknown sister IDs raise KeyError/ValueError via get_sister().
    Prompt-injection strings inside motifs are kept strictly as inert data.
    """
    if seeds is None:
        raw_items: list[Any] = list(DEFAULT_SEEDS)
    elif isinstance(seeds, str):
        stripped = seeds.strip()
        if not stripped:
            return []
        lines = [ln.strip() for ln in re.split(r"[\r\n;]+", stripped) if ln.strip()]
        raw_items = lines
    elif isinstance(seeds, Sequence) and not isinstance(seeds, (bytes, bytearray)):
        raw_items = list(seeds)
    else:
        raise TypeError("seeds must be None, str, or a sequence of dicts/strings")

    normalized: list[dict[str, Any]] = []
    for idx, item in enumerate(raw_items):
        if isinstance(item, str):
            entry_str = item.strip()
            if not entry_str:
                continue
            if ":" in entry_str:
                sis_part, motif_part = entry_str.split(":", 1)
                sister_rec = cc.get_sister(sis_part.strip())
                motif_text = _clean_motif_text(motif_part)
            else:
                sister_rec = cc.get_sister(cc.CANONICAL_SISTERS[idx % len(cc.CANONICAL_SISTERS)]["id"])
                motif_text = _clean_motif_text(entry_str)
        elif isinstance(item, Mapping):
            if "sister" in item:
                sis_val = item["sister"]
            elif "seat" in item:
                sis_val = item["seat"]
            else:
                raise KeyError("Seed dict must contain 'sister' field")
            sister_rec = cc.get_sister(str(sis_val))
            motif_raw = item.get("motif", item.get("text", item.get("idea", "")))
            motif_text = _clean_motif_text(motif_raw)
        else:
            raise TypeError(f"Unsupported seed item type at index {idx}: {type(item).__name__}")

        if not motif_text:
            motif_text = sister_rec["motifs"][0]

        normalized.append(
            {
                "seed_index": len(normalized),
                "sister": sister_rec["id"],
                "slot": sister_rec["slot"],
                "q": sister_rec["q"],
                "r": sister_rec["r"],
                "realm": sister_rec["realm"],
                "domain": sister_rec["domain"],
                "color": sister_rec["color"],
                "face": sister_rec["face"],
                "motif": motif_text,
                "motif_norm": _normalize_motif_key(motif_text),
            }
        )
    return normalized


def motif_to_simplex(motif: str, n_bins: int = SEMANTIC_BINS) -> list[float]:
    """Deterministically map a motif string onto an N-bin probability simplex.

    Depends strictly on normalized motif text (not sister ID) so identical motifs
    across distinct sisters yield D_K == 0.0 (ECHO_CHAMBER_WARNING) while distinct
    motifs share a creative synthesis prior ensuring coherence_c_k >= 0.45.
    """
    if n_bins < 6:
        raise ValueError("n_bins must be >= 6")
    norm = _normalize_motif_key(motif)
    tokens = re.findall(r"[a-z0-9]+", norm)
    if not tokens:
        tokens = [norm or "empty"]

    # Shared creative-synthesis anchor prior (fixed mass 4.6) + normalized motif-specific mass (2.6)
    # guarantees coherence_c_k >= 0.45 for arbitrarily many distinct seeds while preserving D_K == 0 for echoes.
    weights = [0.0] * n_bins
    span = n_bins - 2
    motif_bins = [0.0] * span
    for tok_idx, tok in enumerate(tokens[:16]):
        digest = hashlib.sha256(f"tok:{tok}".encode("utf-8")).digest()
        b1 = digest[0] % span
        b2 = (b1 + 1 + (digest[1] % max(1, span - 1))) % span
        b3 = (b2 + 1 + (digest[2] % max(1, span - 1))) % span
        scale = 1.0 if tok_idx < 6 else 0.5
        motif_bins[b1] += 1.15 * scale
        motif_bins[b2] += 0.65 * scale
        motif_bins[b3] += 0.35 * scale

    phrase_digest = hashlib.sha256(f"phrase:{norm}".encode("utf-8")).digest()
    pb1 = phrase_digest[4] % span
    pb2 = (pb1 + 1 + (phrase_digest[5] % max(1, span - 1))) % span
    motif_bins[pb1] += 0.9
    motif_bins[pb2] += 0.5

    motif_sum = math.fsum(motif_bins)
    weights[0] = 3.0
    weights[1] = 1.6
    if motif_sum > 0.0:
        for idx, val in enumerate(motif_bins):
            weights[2 + idx] = 2.6 * (val / motif_sum)

    total = math.fsum(weights)
    tail = [round(w / total, 8) for w in weights[1:]]
    head = round(1.0 - math.fsum(tail), 8)
    return [head] + tail


def _blend_simplex(vec_a: Sequence[float], vec_b: Sequence[float]) -> list[float]:
    raw = [0.5 * (a + b) for a, b in zip(vec_a, vec_b)]
    total = math.fsum(raw)
    if total <= 0.0:
        n = len(raw)
        return [1.0 / n] * n
    tail = [round(x / total, 8) for x in raw[1:]]
    head = round(1.0 - math.fsum(tail), 8)
    return [head] + tail


def rem_recombine_sweep(
    seeds: Sequence[Mapping[str, Any] | str] | str | None,
    rng_seed: int = DEFAULT_RNG_SEED,
    tau: float = DEFAULT_TAU,
    top_k: int = 12,
) -> dict[str, Any]:
    """Run deterministic offline REM cross-domain recombination across hex neighbors."""
    if isinstance(rng_seed, bool) or not isinstance(rng_seed, int):
        raise ValueError("rng_seed must be a non-bool integer")
    if isinstance(tau, bool) or not isinstance(tau, (int, float)) or not (0.0 < float(tau) < 1.0):
        raise ValueError("tau must be strictly between 0.0 and 1.0")
    tau_f = round(float(tau), 6)
    rng = random.Random(rng_seed)

    norm_seeds = normalize_seeds(seeds)
    if not norm_seeds:
        empty_t15 = cc.theorem15_arbitrate([], tau=tau_f)
        return {
            "seeds": [],
            "candidates": [],
            "echo_loops": [],
            "echo_chamber_warning": False,
            "theorem15": empty_t15,
            "a_tau_summary": {
                "tau": tau_f,
                "seed_a_tau": [],
                "pool_a_tau": empty_t15["a_tau_pool"],
                "mean_candidate_a_tau": 0,
            },
        }

    vectors: list[list[float]] = []
    enriched_seeds: list[dict[str, Any]] = []
    for s in norm_seeds:
        vec = motif_to_simplex(s["motif"])
        vectors.append(vec)
        a_tau_val = cc.accessible_volume(vec, tau=tau_f)
        ent_val = round(cc.shannon_entropy(vec), 6)
        surp_val = round(cc.word_surprise_bits(max(vec)), 6)
        enriched_seeds.append(
            {
                **s,
                "a_tau": a_tau_val,
                "shannon_entropy": ent_val,
                "word_surprise_bits": surp_val,
                "simplex": vec,
            }
        )

    global_t15 = cc.theorem15_arbitrate(vectors, tau=tau_f)
    motif_counts = Counter(s["motif_norm"] for s in enriched_seeds)

    candidates: list[dict[str, Any]] = []
    echo_loops: list[dict[str, Any]] = []

    if len(enriched_seeds) == 1:
        only = enriched_seeds[0]
        neighbors = cc.hex_neighbors(only["sister"])
        nbr_id = neighbors[rng.randrange(len(neighbors))]
        nbr_rec = cc.get_sister(nbr_id)
        bridge_path = cc.hex_shortest_path(only["sister"], nbr_id)
        candidates.append(
            {
                "candidate_id": f"rem-{only['sister']}-{nbr_id}-01",
                "sisters": [only["sister"], nbr_id],
                "bridge_path": bridge_path,
                "hex_distance": 1,
                "recombination_type": "single_seed_neighbor_prompt",
                "motifs": [only["motif"], f"{nbr_rec['realm']}:{nbr_rec['motifs'][0]}"],
                "a_tau": only["a_tau"],
                "a_tau_pair": [only["a_tau"]],
                "d_k": 0,
                "coherence_c_k": global_t15["coherence_c_k"],
                "shannon_entropy": only["shannon_entropy"],
                "word_surprise_bits": only["word_surprise_bits"],
                "novelty_score": 0,
                "verdict": global_t15["verdict"],
                "echo_loop": False,
                "title": f"{only['sister'].title()} x {nbr_id.title()} Unpaired REM Prompt",
                "proposal": (
                    f"Single seed '{only['motif']}' in {only['realm']} awaits a peer seed "
                    f"along hex neighbor {nbr_id} ({nbr_rec['realm']}) to reach Theorem 15 quorum."
                ),
            }
        )
    else:
        pair_indices = [(i, j) for i in range(len(enriched_seeds)) for j in range(i + 1, len(enriched_seeds))]
        # Deterministic REM sweep order jitter for tie diversity while keeping stable outputs
        sweep_jitters = [rng.random() * 1e-6 for _ in pair_indices]

        for pair_idx, ((i, j), jitter) in enumerate(zip(pair_indices, sweep_jitters)):
            sa = enriched_seeds[i]
            sb = enriched_seeds[j]
            va = vectors[i]
            vb = vectors[j]
            dist = cc.hex_distance(sa["sister"], sb["sister"])
            bridge_path = cc.hex_shortest_path(sa["sister"], sb["sister"])
            pair_t15 = cc.theorem15_arbitrate([va, vb], tau=tau_f)
            p_blend = _blend_simplex(va, vb)
            a_tau_blend = cc.accessible_volume(p_blend, tau=tau_f)
            ent_blend = round(cc.shannon_entropy(p_blend), 6)
            surp_bits = round(cc.word_surprise_bits(max(p_blend)), 6)

            same_motif = sa["motif_norm"] == sb["motif_norm"]
            is_echo = bool(pair_t15["echo_chamber_detected"] or same_motif)

            if dist == 0:
                recomb_type = "same_sister_echo" if is_echo else "intra_petal_synthesis"
            elif dist == 1:
                recomb_type = "adjacent_hex_rem"
            else:
                recomb_type = "cross_petal_rem_bridge"

            if is_echo:
                novelty_score = 0
                verdict = "ECHO_CHAMBER_WARNING"
                title = f"ECHO LOOP: {sa['sister'].title()} == {sb['sister'].title()}"
                proposal = (
                    f"ECHO_CHAMBER_WARNING: '{sa['motif']}' repeats verbatim across "
                    f"{sa['sister']} and {sb['sister']} (D_K={pair_t15['d_k']}, "
                    f"bridge={' -> '.join(bridge_path)}). Inject orthogonal motif to restore diversity."
                )
            else:
                novelty_raw = (
                    pair_t15["d_k"] * 120.0
                    + pair_t15["coherence_c_k"] * 0.55
                    + a_tau_blend * 0.12
                    + (0.10 * min(dist, 4))
                    + jitter
                )
                novelty_score = round(novelty_raw, 6)
                verdict = pair_t15["verdict"]
                bridge_str = " -> ".join(bridge_path)
                title = f"{sa['sister'].title()} x {sb['sister'].title()} ({recomb_type.replace('_', ' ')})"
                proposal = (
                    f"Cross-domain REM synthesis bridging {sa['sister']} ({sa['realm']}: '{sa['motif']}') "
                    f"with {sb['sister']} ({sb['realm']}: '{sb['motif']}') via [{bridge_str}] "
                    f"[A_tau={a_tau_blend}, D_K={pair_t15['d_k']}, C_K={pair_t15['coherence_c_k']}]."
                )

            cand = {
                "candidate_id": f"rem-{sa['sister']}-{sb['sister']}-{pair_idx + 1:02d}",
                "sisters": [sa["sister"], sb["sister"]],
                "bridge_path": bridge_path,
                "hex_distance": dist,
                "recombination_type": recomb_type,
                "motifs": [sa["motif"], sb["motif"]],
                "a_tau": a_tau_blend,
                "a_tau_pair": [sa["a_tau"], sb["a_tau"]],
                "d_k": pair_t15["d_k"],
                "coherence_c_k": pair_t15["coherence_c_k"],
                "shannon_entropy": ent_blend,
                "word_surprise_bits": surp_bits,
                "novelty_score": novelty_score,
                "verdict": verdict,
                "echo_loop": is_echo,
                "title": title,
                "proposal": proposal,
            }
            candidates.append(cand)
            if is_echo:
                echo_loops.append(
                    {
                        "candidate_id": cand["candidate_id"],
                        "sisters": cand["sisters"],
                        "motif": sa["motif"],
                        "d_k": pair_t15["d_k"],
                        "status": "ECHO_CHAMBER_WARNING",
                        "reason": "repetitive_echo_loop_detected",
                    }
                )

        # Novel candidates first (descending novelty_score), echo loops afterwards
        candidates.sort(key=lambda c: (1 if c["echo_loop"] else 0, -float(c["novelty_score"]), c["candidate_id"]))
        if top_k > 0:
            candidates = candidates[:top_k]

    repeated_motifs = [m for m, cnt in motif_counts.items() if cnt >= 2]
    echo_chamber_warning = bool(
        global_t15["echo_chamber_detected"] or len(echo_loops) > 0 or len(repeated_motifs) > 0
    )

    if echo_chamber_warning and not echo_loops:
        echo_loops.append(
            {
                "candidate_id": "echo-global",
                "sisters": [s["sister"] for s in enriched_seeds],
                "motif": enriched_seeds[0]["motif"],
                "d_k": global_t15["d_k"],
                "status": "ECHO_CHAMBER_WARNING",
                "reason": "global_zero_diversity_echo_chamber",
            }
        )

    mean_cand_atau = (
        round(sum(c["a_tau"] for c in candidates) / len(candidates), 4) if candidates else 0
    )

    return {
        "seeds": enriched_seeds,
        "candidates": candidates,
        "echo_loops": echo_loops,
        "echo_chamber_warning": echo_chamber_warning,
        "theorem15": global_t15,
        "a_tau_summary": {
            "tau": tau_f,
            "seed_a_tau": [s["a_tau"] for s in enriched_seeds],
            "pool_a_tau": global_t15["a_tau_pool"],
            "mean_candidate_a_tau": mean_cand_atau,
        },
    }


def build_morning_dream_card(
    seeds: Sequence[Mapping[str, Any] | str] | str | None = None,
    rng_seed: int = DEFAULT_RNG_SEED,
    tau: float = DEFAULT_TAU,
    top_k: int = 12,
    card_id: str | None = None,
) -> dict[str, Any]:
    """Generate a SHA-256 sealed, Epistemic-Firewall-enforced Morning Dream Card."""
    sweep = rem_recombine_sweep(seeds=seeds, rng_seed=rng_seed, tau=tau, top_k=top_k)

    participants: list[str] = []
    seen_sisters: set[str] = set()
    for s in sweep["seeds"]:
        sid = s["sister"]
        if sid not in seen_sisters:
            seen_sisters.add(sid)
            participants.append(sid)

    hex_routes = {sid: cc.hex_shortest_path("zoe", sid) for sid in participants}
    rem_neighbors = {sid: cc.hex_neighbors(sid) for sid in participants}

    seed_fingerprint_src = {
        "seeds": [{"sister": s["sister"], "motif": s["motif"]} for s in sweep["seeds"]],
        "rng_seed": int(rng_seed),
        "tau": round(float(tau), 6),
    }
    det_digest = hashlib.sha256(cc.canonical_json_bytes(seed_fingerprint_src)).hexdigest()
    resolved_card_id = card_id if isinstance(card_id, str) and card_id.strip() else f"dream-{det_digest[:12]}"
    run_id = f"dw-{det_digest[:12]}"

    seat_contributions: dict[str, dict[str, Any]] = {}
    for s in sweep["seeds"]:
        seat_contributions.setdefault(
            s["sister"],
            {
                "slot": s["slot"],
                "realm": s["realm"],
                "motifs": [],
                "a_tau": s["a_tau"],
            },
        )["motifs"].append(s["motif"])

    # Build clean seed summaries for card output
    card_seeds = [
        {
            "seed_index": s["seed_index"],
            "sister": s["sister"],
            "slot": s["slot"],
            "q": s["q"],
            "r": s["r"],
            "realm": s["realm"],
            "motif": s["motif"],
            "a_tau": s["a_tau"],
            "shannon_entropy": s["shannon_entropy"],
            "word_surprise_bits": s["word_surprise_bits"],
        }
        for s in sweep["seeds"]
    ]

    t15 = sweep["theorem15"]
    card_payload: dict[str, Any] = {
        "contract": "zoe-dreamwork-card/v1",
        "card_id": resolved_card_id,
        "run_id": run_id,
        "goal": "Offline REM cross-domain recombination across the 9 canonical sisters",
        "mode": "offline_dreamwork",
        "rng_seed": int(rng_seed),
        "tau": round(float(tau), 6),
        "participants": participants,
        "hex_routes": hex_routes,
        "rem_neighbors": rem_neighbors,
        "seeds": card_seeds,
        "candidates": sweep["candidates"],
        "echo_loops": sweep["echo_loops"],
        "echo_chamber_warning": sweep["echo_chamber_warning"],
        "a_tau_summary": sweep["a_tau_summary"],
        "theorem15": {
            "contract": t15["contract"],
            "verdict": t15["verdict"],
            "reason": t15["reason"],
            "quorum_met": t15["quorum_met"],
            "k_agents": t15["k_agents"],
            "effective_agents": t15["effective_agents"],
            "d_k": t15["d_k"],
            "coherence_c_k": t15["coherence_c_k"],
            "m2_bar": t15["m2_bar"],
            "m2_pool": t15["m2_pool"],
            "jsd": t15["jsd"],
            "a_tau_pool": t15["a_tau_pool"],
            "accessible_volumes": t15["accessible_volumes"],
            "echo_chamber_detected": t15["echo_chamber_detected"],
            "abstained": t15["abstained"],
        },
        "teamwork_handoff": {
            "contract": "zoe-teamwork-proposal-handoff/v1",
            "run_id": run_id,
            "goal": "Review Dreamwork proposals under /teamwork governance",
            "mode": "offline",
            "participants": participants,
            "routes": hex_routes,
            "seat_contributions": seat_contributions,
            "gate_verdict": t15["verdict"],
            "advisory_only": True,
            "clinical_action_authorized": False,
        },
    }

    normalized_payload = _normalize_canonical_numbers(card_payload)
    # Apply Epistemic Dream Firewall LAST so no seed/input data can override invariants
    normalized_payload.update(cc.dream_firewall_metadata())
    return cc.sha256_seal(normalized_payload)


def _sister_xy(q: int, r: int, cx: float = 340.0, cy: float = 178.0, size: float = 48.0) -> tuple[float, float]:
    x = cx + size * 1.5 * q
    y = cy + size * math.sqrt(3.0) * (r + q * 0.5)
    return x, y


def _hex_points(cx: float, cy: float, radius: float) -> str:
    pts: list[str] = []
    for k in range(6):
        ang = math.radians(60 * k)
        px = cx + radius * math.cos(ang)
        py = cy + radius * math.sin(ang)
        pts.append(f"{px:.1f},{py:.1f}")
    return " ".join(pts)


def render_constellation_svg(card: Mapping[str, Any], width: int = 680, height: int = 360) -> str:
    """Render deterministic XML-valid 9-sister Honeycomb REM constellation SVG."""
    w = max(400, int(width))
    h = max(240, int(height))
    cx = w * 0.5
    cy = h * 0.5

    active_set = {str(p).lower() for p in card.get("participants", [])}
    candidates = list(card.get("candidates", []))
    echo_warn = bool(card.get("echo_chamber_warning", False))
    t15 = card.get("theorem15", {})
    verdict = str(t15.get("verdict", "ABSTAIN"))
    d_k = t15.get("d_k", 0)
    a_pool = t15.get("a_tau_pool", 0)
    short_sha = str(card.get("sha256", ""))[:12] or "unsealed"
    card_id = str(card.get("card_id", "dream-card"))
    lane = str(card.get("lane", "dream_proposal"))

    coords: dict[str, tuple[float, float]] = {}
    for sis in cc.CANONICAL_SISTERS:
        coords[sis["id"]] = _sister_xy(sis["q"], sis["r"], cx=cx, cy=cy, size=46.0)

    lines: list[str] = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}">',
        "<defs>",
        '<linearGradient id="bgGrad" x1="0%" y1="0%" x2="100%" y2="100%">',
        '<stop offset="0%" stop-color="#070d1a"/>',
        '<stop offset="100%" stop-color="#111d34"/>',
        "</linearGradient>",
        "</defs>",
        f'<rect width="{w}" height="{h}" fill="url(#bgGrad)" rx="12"/>',
        f'<rect x="8" y="8" width="{w - 16}" height="{h - 16}" fill="none" stroke="#2b3d59" stroke-width="1.5" rx="10"/>',
    ]

    # Subtle canonical hex adjacency grid
    seen_edges: set[tuple[str, str]] = set()
    for sis in cc.CANONICAL_SISTERS:
        sid = sis["id"]
        x1, y1 = coords[sid]
        for nbr in cc.hex_neighbors(sid):
            edge_key = (min(sid, nbr), max(sid, nbr))
            if edge_key in seen_edges:
                continue
            seen_edges.add(edge_key)
            x2, y2 = coords[nbr]
            lines.append(
                f'<line x1="{x1:.1f}" y1="{y1:.1f}" x2="{x2:.1f}" y2="{y2:.1f}" '
                'stroke="#1e2d45" stroke-width="1.2" stroke-dasharray="4 3"/>'
            )

    # REM candidate arcs
    for idx, cand in enumerate(candidates[:8]):
        sis_pair = cand.get("sisters", [])
        if len(sis_pair) != 2:
            continue
        sa, sb = str(sis_pair[0]).lower(), str(sis_pair[1]).lower()
        if sa not in coords or sb not in coords or sa == sb:
            continue
        x1, y1 = coords[sa]
        x2, y2 = coords[sb]
        mx = (x1 + x2) * 0.5
        my = (y1 + y2) * 0.5 - (14.0 if idx % 2 == 0 else -14.0)
        is_echo = bool(cand.get("echo_loop", False))
        stroke = "#f35670" if is_echo else ("#38bdf8" if idx == 0 else "#34d399")
        dash = ' stroke-dasharray="5 3"' if is_echo else ""
        opacity = "0.95" if idx < 3 else "0.55"
        lines.append(
            f'<path d="M {x1:.1f} {y1:.1f} Q {mx:.1f} {my:.1f} {x2:.1f} {y2:.1f}" '
            f'fill="none" stroke="{stroke}" stroke-width="{2.6 if idx == 0 else 1.7}" '
            f'stroke-opacity="{opacity}"{dash}/>'
        )
        if idx < 2:
            lbl = f"ECHO D_K={cand.get('d_k', 0)}" if is_echo else f"A={cand.get('a_tau', 0)} D={cand.get('d_k', 0)}"
            lines.append(
                f'<text x="{mx:.1f}" y="{my:.1f}" fill="{stroke}" font-family="monospace" '
                f'font-size="9" text-anchor="middle">{xml_escape(lbl)}</text>'
            )

    # All 9 canonical sister cells
    for sis in cc.CANONICAL_SISTERS:
        sid = sis["id"]
        sx, sy = coords[sid]
        active = sid in active_set
        fill = "#182844" if active else "#0c1526"
        stroke = sis["color"] if active else "#334766"
        sw = "2.6" if active else "1.3"
        lines.append(
            f'<polygon points="{_hex_points(sx, sy, 32.0)}" fill="{fill}" stroke="{stroke}" stroke-width="{sw}"/>'
        )
        if active:
            lines.append(
                f'<polygon points="{_hex_points(sx, sy, 36.0)}" fill="none" stroke="{sis["color"]}" '
                'stroke-width="1" stroke-opacity="0.45"/>'
            )
        lines.append(
            f'<text x="{sx:.1f}" y="{sy - 5:.1f}" fill="{sis["color"]}" font-family="monospace" '
            f'font-size="11" font-weight="bold" text-anchor="middle">{xml_escape(sid)}</text>'
        )
        lines.append(
            f'<text x="{sx:.1f}" y="{sy + 9:.1f}" fill="#e2e8f0" font-family="monospace" '
            f'font-size="10" text-anchor="middle">{xml_escape(sis["face"])}</text>'
        )
        lines.append(
            f'<text x="{sx:.1f}" y="{sy + 21:.1f}" fill="#94a3b8" font-family="monospace" '
            f'font-size="8" text-anchor="middle">({sis["q"]},{sis["r"]})</text>'
        )

    # Header & Epistemic Dream Firewall footer
    title_text = f"ZOE DREAMWORK CONSTELLATION | {card_id} | {verdict}"
    lines.append(
        f'<text x="20" y="26" fill="#eab34b" font-family="monospace" font-size="12" font-weight="bold">'
        f"{xml_escape(title_text)}</text>"
    )
    if echo_warn:
        lines.append(
            f'<text x="{w - 20}" y="26" fill="#f35670" font-family="monospace" font-size="11" '
            'font-weight="bold" text-anchor="end">ECHO_CHAMBER_WARNING</text>'
        )
    footer_text = (
        f"lane={lane} | executed=False | belief_updated=False | tokens_used=0 | "
        f"D_K={d_k} | A_tau={a_pool} | sha256={short_sha}"
    )
    lines.append(
        f'<text x="20" y="{h - 16}" fill="#34d399" font-family="monospace" font-size="10">'
        f"{xml_escape(footer_text)}</text>"
    )
    lines.append("</svg>")
    return "\n".join(lines) + "\n"


def _load_seeds_from_args(args: argparse.Namespace) -> list[Any] | None:
    if args.seeds_file:
        raw_text = Path(args.seeds_file).read_text(encoding="utf-8")
        stripped = raw_text.strip()
        if not stripped:
            return []
        if stripped.startswith("[") or stripped.startswith("{") or stripped.startswith('"'):
            parsed = json.loads(stripped)
            if isinstance(parsed, dict) and "seeds" in parsed:
                return list(parsed["seeds"])
            if isinstance(parsed, str):
                return normalize_seeds(parsed)
            if isinstance(parsed, list):
                return parsed
            raise ValueError("seeds JSON must be a list, string, or {'seeds': [...]}")
        return normalize_seeds(stripped)
    if args.seed:
        return list(args.seed)
    return None


def _build_arg_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="dreamwork.py",
        description="Zoe Offline Dreamwork Engine: REM hex recombination & Morning Dream Cards.",
    )
    parser.add_argument(
        "--seeds-file", "--input", "--seeds-json",
        dest="seeds_file",
        default=None,
        help="Path to JSON or line-based seeds file ([{'sister': ..., 'motif': ...}]).",
    )
    parser.add_argument(
        "--seed", "--seeds", "--motif",
        dest="seed",
        action="append",
        default=None,
        help="Seed motif as 'sister:motif' or plain motif string (repeatable).",
    )
    parser.add_argument(
        "--rng-seed", "--random-seed",
        dest="rng_seed",
        type=int,
        default=DEFAULT_RNG_SEED,
        help="Deterministic integer RNG seed for REM sweep (default: 7).",
    )
    parser.add_argument(
        "--tau",
        type=float,
        default=DEFAULT_TAU,
        help="Kloster accessible volume probability threshold tau in (0, 1) (default: 0.08).",
    )
    parser.add_argument(
        "--out-dir", "--outdir", "--output-dir", "--dir",
        dest="out_dir",
        default=None,
        help="Directory to write morning_dream_card.json and dream_constellation.svg.",
    )
    parser.add_argument(
        "--card", "--json", "--out", "--output",
        dest="card_path",
        default=None,
        help="Output path for SHA-256 sealed Morning Dream Card JSON.",
    )
    parser.add_argument(
        "--constellation", "--svg",
        dest="svg_path",
        default=None,
        help="Output path for deterministic 9-sister constellation SVG.",
    )
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    parser = _build_arg_parser()
    args = parser.parse_args(list(argv) if argv is not None else None)
    try:
        seeds_input = _load_seeds_from_args(args)
        card = build_morning_dream_card(
            seeds=seeds_input,
            rng_seed=args.rng_seed,
            tau=args.tau,
        )
        svg_text = render_constellation_svg(card)
    except (KeyError, ValueError, TypeError, json.JSONDecodeError, OSError) as exc:
        print(f"dreamwork.py error: {exc}", file=sys.stderr)
        return 1

    out_dir = Path(args.out_dir) if args.out_dir else None
    if out_dir is not None:
        out_dir.mkdir(parents=True, exist_ok=True)

    card_out = Path(args.card_path) if args.card_path else (out_dir / "morning_dream_card.json" if out_dir else None)
    svg_out = Path(args.svg_path) if args.svg_path else (out_dir / "dream_constellation.svg" if out_dir else None)

    if card_out is not None:
        card_out.parent.mkdir(parents=True, exist_ok=True)
        card_out.write_text(json.dumps(card, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    if svg_out is not None:
        svg_out.parent.mkdir(parents=True, exist_ok=True)
        svg_out.write_text(svg_text, encoding="utf-8")

    if card_out is None and svg_out is None:
        print(json.dumps(card, indent=2, ensure_ascii=False))

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
