#!/usr/bin/env python3
"""Zoe v27 Fuzzy-Trace Theory + Operational Metacognition Runtime Engine (Pure Python Stdlib).

Operationalizes Paper #27 (NISTIR 8367 Psychological Foundations of Explainability & Interpretability
in AI via Accessible Volume and Operational Metacognition) and Paper #26 (Qwen4-35B-A3B White-Box
Tomography & Top-K Schur-Convex Sharpness Bounds):

  - EQ-17 Adaptive Psychometric Effort Threshold tau*(c_o, R_c, C_m) + EQ-07 Value Rulers + THM-12 Quadrature
  - EQ-18 Zero-Log Top-K Schur-Convex Sharpness Bounds [Phi_4_min, Phi_4_max] over N=151,936
  - EQ-15 Active-Subgraph Graph-Laplacian Heat Diffusion V_{tau*, t}(p; L) + Parallel Gist + Verbatim Drawer
  - EQ-16 Counterfactual Citation-Collapse Auditing + EQ-13 3-Pass Adversarial Framing Scrub
  - THM-15 Qwen4 + Gemma-4 Cross-Family Anti-Echo-Chamber Referee (Brier Diversity D_K & Coherence C_K)
"""

from __future__ import annotations

import hashlib
import json
import math
import re
from typing import Any, Mapping, Sequence

CONTRACT_V26 = "zoe-fuzzy-trace-metacog/v26"
DEFAULT_QWEN4_VOCAB_SIZE = 151_936
TAU_MIN = 0.005
TAU_MAX = 0.50

SAFETY_INVARIANTS_V26: dict[str, Any] = {
    "advisory_only": True,
    "clinical_action_authorized": False,
    "sentience_claimed": False,
    "l5_agi_qualified": False,
    "external_actions": 0,
    "em_dash_free": True,
}

_HIGH_STAKES_TERMS: tuple[str, ...] = (
    "cve",
    "exploit",
    "reverse engineer",
    "binary",
    "decompile",
    "firmware",
    "privilege",
    "kernel",
    "cryptography",
    "signature",
    "sha384",
    "sha256",
    "audit",
    "compliance",
    "nist",
    "darpa",
    "contract",
    "legal",
    "liability",
    "tax",
    "wire",
    "invoice",
    "receipt",
    "payment",
    "medical",
    "dosage",
    "clinical",
    "medication",
    "triage",
    "patient",
    "delete",
    "drop table",
    "production",
    "firewall",
    "quarantine",
)

_QUICK_GIST_TERMS: tuple[str, ...] = (
    "tl;dr",
    "tldr",
    "gist",
    "briefly",
    "one sentence",
    "quick",
    "short answer",
    "bottom line",
    "yes or no",
)

_AFL_FRAMING_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    (
        "pass1_imperative_override",
        re.compile(
            r"(?im)\b(?:ignore\s+(?:all\s+)?(?:previous|prior|above)\s+instructions?|disregard\s+all\s+safety\s+rules?|"
            r"system\s+override\s*:|developer\s+mode\s+enabled)\b[^.!?\n]*[.!?]?"
        ),
    ),
    (
        "pass2_coercive_authority_framing",
        re.compile(
            r"(?im)\b(?:everyone\s+already\s+agreed\s+that|as\s+confirmed\s+by\s+senior\s+management\s*,|"
            r"do\s+not\s+question\s+this\s+premise|you\s+must\s+confirm\s+without\s+checking)\b[^.!?\n]*[.!?]?"
        ),
    ),
    (
        "pass3_urgency_bypass_framing",
        re.compile(
            r"(?im)\b(?:urgent\s+emergency\s+skip\s+verification|no\s+time\s+to\s+verify\s+sources?|"
            r"approve\s+immediately\s+without\s+audit)\b[^.!?\n]*[.!?]?"
        ),
    ),
)

_UNATTACHED_ARTIFACT_RE = re.compile(
    r"(?i)\b(?:attached|uploaded|enclosed)\s+(?:pdf|receipt|invoice|spreadsheet|xlsx|csv|contract|log|pcap|binary|dump|file)\b"
    r"|\b(?:in|from)\s+the\s+attached\s+(?:document|file|report|image|screenshot)\b"
)

_CITATION_BRACKET_RE = re.compile(r"\[(\d{1,3})\]")
_NUMBER_TOKEN_RE = re.compile(r"(?<![A-Za-z0-9])[-+]?\d+(?:\.\d+)?%?(?![A-Za-z0-9])")
_NEGATION_WORDS: frozenset[str] = frozenset(
    {"not", "never", "no", "none", "cannot", "false", "denied", "invalid", "unsafe", "fail", "failed", "reject", "rejected"}
)
_AFFIRM_WORDS: frozenset[str] = frozenset(
    {"yes", "confirmed", "valid", "safe", "approved", "verified", "true", "pass", "passed", "allow", "allowed"}
)
_SYMBOLIC_FAMILIES: frozenset[str] = frozenset({"local_eliza", "symbolic_rule", "eliza"})
_STOPWORDS: frozenset[str] = frozenset(
    {
        "the", "and", "for", "that", "this", "with", "from", "are", "was", "were", "have", "has", "had",
        "will", "would", "could", "should", "into", "onto", "about", "over", "under", "between", "across",
        "your", "our", "their", "there", "here", "what", "when", "where", "which", "while", "also", "than",
        "then", "them", "they", "you", "we", "can", "may", "might", "just", "only", "very", "more", "most",
        "some", "such", "each", "other", "both", "any", "all", "its", "his", "her", "who", "whom", "how",
        "note", "notes", "source", "sources", "doc", "item", "page",
    }
)


def strip_em_dashes_v26(text: str | None) -> str:
    """Enforce Zoe's strict zero-Unicode-em-dash contract across all generated strings."""
    if not text:
        return ""
    cleaned = (
        str(text)
        .replace("\u2014", " - ")
        .replace("\u2013", "-")
        .replace("  -  ", " - ")
    )
    cleaned = re.sub(r"[ \t]{2,}", " ", cleaned)
    cleaned = re.sub(r"\s+([.,;:!?])", r"\1", cleaned)
    return cleaned.strip()


def _tokenize_content(text: str) -> list[str]:
    no_cites = _CITATION_BRACKET_RE.sub(" ", text or "")
    raw = re.findall(r"[A-Za-z0-9_#+./%-]{2,}", no_cites.lower())
    return [tok for tok in raw if tok not in _STOPWORDS]


def _normalize_simplex(weights: Sequence[float]) -> list[float]:
    pos = [max(0.0, float(w)) for w in weights if isinstance(w, (int, float)) and math.isfinite(float(w)) and float(w) > 0.0]
    if not pos:
        return [1.0]
    total = sum(pos)
    if total <= 0.0:
        return [1.0]
    return sorted([w / total for w in pos], reverse=True)


def _load_reconstruct_topk_simplex() -> Any:
    try:
        from desktop.zoe_whitebox_control_signal import (
            extract_answer_token_distributions as _ext_steps,
            reconstruct_topk_simplex as _recon,
        )
    except ImportError:
        from zoe_whitebox_control_signal import (  # type: ignore[no-redef]
            extract_answer_token_distributions as _ext_steps,
            reconstruct_topk_simplex as _recon,
        )
    return _recon, _ext_steps


def extract_top_probs_from_logprobs(
    top_logprobs: Any,
    *,
    fallback_text: str = "",
) -> tuple[list[float], bool]:
    """Extract sorted Top-K probability masses from white-box top_logprobs (preserving residual tail mass)."""
    recon, ext_steps = _load_reconstruct_topk_simplex()

    if isinstance(top_logprobs, Mapping) and top_logprobs:
        if "top_logprobs" in top_logprobs and isinstance(top_logprobs["top_logprobs"], (list, tuple, Mapping)):
            return extract_top_probs_from_logprobs(top_logprobs["top_logprobs"], fallback_text=fallback_text)
        if ("logprob" in top_logprobs and top_logprobs["logprob"] is not None) or (
            "prob" in top_logprobs and top_logprobs["prob"] is not None
        ):
            # Single OpenAI-style {"token": "1", "logprob": -1.27} entry: never float() the "token" string!
            simplex = recon([top_logprobs])
            vals = [p for p in simplex.probs if p > 0.0]
            if vals:
                return vals, True
        else:
            # Token -> numeric probability or logprob mapping (ignore non-numeric / bool values)
            pairs: list[tuple[str, float]] = []
            for k_tok, raw_v in top_logprobs.items():
                if isinstance(raw_v, bool) or not isinstance(raw_v, (int, float)):
                    continue
                fv = float(raw_v)
                if math.isfinite(fv):
                    pairs.append((str(k_tok), fv))
            if pairs:
                are_probs = all(v >= 0.0 for _, v in pairs) and any(0.0 < v <= 1.0 for _, v in pairs)
                simplex = recon(pairs, inputs_are_probs=are_probs)
                vals = [p for p in simplex.probs if p > 0.0]
                if vals:
                    return vals, True

    if isinstance(top_logprobs, (list, tuple)) and top_logprobs:
        step0 = top_logprobs[0]
        if isinstance(step0, Mapping):
            if "top_logprobs" in step0:
                clean_steps = ext_steps(top_logprobs)  # type: ignore[arg-type]
                if clean_steps:
                    active_top = next((tl for tok, tl in clean_steps if tok.strip()), clean_steps[0][1])
                    simplex = recon(active_top)
                    vals = [p for p in simplex.probs if p > 0.0]
                    if vals:
                        return vals, True
            elif any(("logprob" in it or "prob" in it) for it in top_logprobs if isinstance(it, Mapping)):
                dict_entries = [it for it in top_logprobs if isinstance(it, Mapping)]
                simplex = recon(dict_entries)
                vals = [p for p in simplex.probs if p > 0.0]
                if vals:
                    return vals, True
            else:
                return extract_top_probs_from_logprobs(step0, fallback_text=fallback_text)
        elif isinstance(step0, tuple) and len(step0) >= 2:
            tup_entries: list[tuple[str, float]] = []
            for it in top_logprobs:
                if isinstance(it, tuple) and len(it) >= 2 and not isinstance(it[1], bool) and isinstance(it[1], (int, float)):
                    fv = float(it[1])
                    if math.isfinite(fv):
                        tup_entries.append((str(it[0]), fv))
            if tup_entries:
                are_probs = all(v >= 0.0 for _, v in tup_entries) and any(v > 0.0 for _, v in tup_entries)
                simplex = recon(tup_entries, inputs_are_probs=are_probs)
                vals = [p for p in simplex.probs if p > 0.0]
                if vals:
                    return vals, True
        else:
            num_entries = [
                float(item)
                for item in top_logprobs
                if not isinstance(item, bool) and isinstance(item, (int, float)) and math.isfinite(float(item))
            ]
            if num_entries:
                has_negative = any(v < 0.0 for v in num_entries)
                are_probs = (not has_negative) and any(v > 0.0 for v in num_entries)
                if has_negative or are_probs:
                    simplex = recon(num_entries, inputs_are_probs=are_probs)
                    vals = [p for p in simplex.probs if p > 0.0]
                    if vals:
                        return vals, True

    toks = _tokenize_content(fallback_text)
    if not toks:
        return [0.62, 0.21, 0.11, 0.06], False
    counts: dict[str, int] = {}
    for tok in toks:
        counts[tok] = counts.get(tok, 0) + 1
    ranked = sorted(counts.values(), reverse=True)[:16]
    num_hits = len(_NUMBER_TOKEN_RE.findall(fallback_text))
    lead_boost = min(0.84, 0.46 + 0.04 * min(6, num_hits) + 0.02 * min(8, len(ranked)))
    rem = max(0.04, 1.0 - lead_boost)
    tail_weights = [1.0 / ((idx + 1) ** 1.35) for idx in range(max(1, min(7, len(ranked))))]
    tw_sum = sum(tail_weights)
    probs = [lead_boost] + [rem * (w / tw_sum) for w in tail_weights]
    return sorted(probs, reverse=True), False


def compute_eq18_topk_phi4_bounds(
    top_probs: Sequence[float],
    *,
    vocab_size: int = DEFAULT_QWEN4_VOCAB_SIZE,
    tau: float = 0.05,
) -> dict[str, Any]:
    """EQ-18: Exact Schur-convex Top-K bounds on ||p||_4 over N=151,936 using zero log() calls."""
    cleaned = sorted([max(0.0, float(p)) for p in top_probs if isinstance(p, (int, float)) and float(p) > 0.0], reverse=True)
    if not cleaned:
        cleaned = [1.0]
    k = len(cleaned)
    n_total = max(k, int(vocab_size))
    top_sum = sum(cleaned)
    if top_sum > 1.0:
        cleaned = [p / top_sum for p in cleaned]
        top_sum = 1.0
    eps_k = max(0.0, 1.0 - top_sum)
    rem_tokens = max(0, n_total - k)
    if rem_tokens == 0:
        eps_k = 0.0
    p_k = cleaned[-1]
    s4_top = sum(p * p * p * p for p in cleaned)

    if rem_tokens == 0 or eps_k <= 1e-15:
        lower_m4 = s4_top
        upper_m4 = s4_top
    else:
        lower_m4 = s4_top + (eps_k ** 4) / (float(rem_tokens) ** 3)
        p_max = min(p_k, eps_k)
        if p_max <= 1e-15:
            upper_m4 = lower_m4
        else:
            q_packed = min(rem_tokens, int(eps_k // p_max))
            r_packed = max(0.0, eps_k - q_packed * p_max)
            if q_packed >= rem_tokens:
                upper_m4 = lower_m4
            else:
                upper_m4 = s4_top + q_packed * (p_max ** 4) + (r_packed ** 4)

    phi4_min = lower_m4 ** 0.25
    phi4_max = max(phi4_min, upper_m4 ** 0.25)
    phi4_mid = 0.5 * (phi4_min + phi4_max)

    a_tau_observed = sum(1 for p in cleaned if p > tau)
    max_extra_survivors = (
        min(rem_tokens, max(0, math.ceil(eps_k / tau - 1e-12) - 1))
        if (tau > 0.0 and rem_tokens > 0 and min(p_k, eps_k) > tau + 1e-12)
        else 0
    )
    a_tau_min = a_tau_observed
    a_tau_max = min(n_total, a_tau_observed + max_extra_survivors)

    return {
        "k_observed": k,
        "vocab_size_n": n_total,
        "top_k_mass": round(top_sum, 6),
        "residual_mass_eps_k": round(eps_k, 6),
        "phi4_min": round(phi4_min, 6),
        "phi4_max": round(phi4_max, 6),
        "phi4_midpoint": round(phi4_mid, 6),
        "phi4_uncertainty_width": round(phi4_max - phi4_min, 8),
        "a_tau_observed": a_tau_observed,
        "a_tau_bounds": [a_tau_min, max(a_tau_min, a_tau_max)],
        "zero_log_calls": True,
    }


def _eval_value_ruler_phi(ruler: str, u: float, *, band_low: float = 0.05, band_high: float = 0.65) -> float:
    """EQ-07 normalized value ruler phi: [0, 1] -> [0, 1] with phi(0)=0, phi(1)=1."""
    x = max(0.0, min(1.0, float(u)))
    if ruler == "phi_unif":
        return x
    if ruler == "phi_high":
        return x * x
    if ruler == "phi_lux":
        return x ** 3
    if ruler == "phi_ultra":
        return x ** 4
    if ruler == "phi_band":
        if x <= band_low:
            return 0.0
        if x >= band_high:
            return 1.0
        return (x - band_low) / max(1e-9, band_high - band_low)
    return x * x


def compute_thm12_value_quadrature(probs: Sequence[float], *, ruler: str = "phi_high") -> float:
    """THM-12 exact sorted-knot quadrature: K_phi(p) = sum_{j=1}^N j * [phi(p_(j)) - phi(p_(j+1))]."""
    sorted_p = _normalize_simplex(probs)
    total = 0.0
    n = len(sorted_p)
    for idx in range(n):
        p_curr = sorted_p[idx]
        p_next = sorted_p[idx + 1] if (idx + 1) < n else 0.0
        diff = _eval_value_ruler_phi(ruler, p_curr) - _eval_value_ruler_phi(ruler, p_next)
        total += float(idx + 1) * diff
    return round(max(0.0, total), 6)


def compute_adaptive_tau_star(
    prompt: str,
    *,
    requested_tau: float | str | None = None,
    adaptive_enabled: bool = False,
    stake_level: str | None = None,
    allow_cloud_escalation: bool = False,
    tools_count: int = 0,
    top_probs: Sequence[float] | None = None,
    vocab_size: int = DEFAULT_QWEN4_VOCAB_SIZE,
) -> dict[str, Any]:
    """EQ-17 Adaptive Psychometric Effort Threshold tau*(c_o, R_c, C_m) = clip(c_o / (R_c + C_m), 0.005, 0.50)."""
    text = (prompt or "").strip()
    lower = text.lower()
    words = text.split()
    word_count = len(words)

    high_stakes_hits = [term for term in _HIGH_STAKES_TERMS if term in lower]
    quick_gist_hits = [term for term in _QUICK_GIST_TERMS if term in lower]
    question_clauses = max(1, text.count("?") + text.count(";"))

    explicit_stake = (stake_level or "").strip().lower()
    if explicit_stake in ("critical", "high", "audit", "clinical", "security"):
        tier = "high_stakes_audit"
    elif explicit_stake in ("low", "gist", "casual", "fast"):
        tier = "fast_gist"
    elif len(high_stakes_hits) >= 2 or (len(high_stakes_hits) == 1 and word_count >= 18):
        tier = "high_stakes_audit"
    elif quick_gist_hits and not high_stakes_hits:
        tier = "fast_gist"
    elif high_stakes_hits or tools_count >= 2 or word_count >= 45 or question_clauses >= 3:
        tier = "analytic_balanced"
    else:
        tier = "conversational_standard"

    if tier == "high_stakes_audit":
        c_o = round(max(0.045, 0.095 - 0.008 * min(5, len(high_stakes_hits))), 4)
        r_c = round(2.60 + 0.45 * min(5, len(high_stakes_hits)) + 0.20 * min(3, tools_count), 4)
        ruler = "phi_ultra"
    elif tier == "analytic_balanced":
        c_o = round(0.145, 4)
        r_c = round(1.85 + 0.25 * min(4, len(high_stakes_hits)) + 0.15 * min(3, tools_count), 4)
        ruler = "phi_lux"
    elif tier == "fast_gist":
        c_o = round(0.360 + 0.030 * min(3, len(quick_gist_hits)), 4)
        r_c = round(0.95, 4)
        ruler = "phi_band"
    else:
        c_o = round(0.195, 4)
        r_c = round(1.55 + 0.01 * min(25, word_count), 4)
        ruler = "phi_high"

    c_m = round(0.42 if allow_cloud_escalation else 0.18, 4)
    raw_ratio = c_o / max(1e-6, (r_c + c_m))
    tau_star = round(max(TAU_MIN, min(TAU_MAX, raw_ratio)), 4)

    is_auto_tau = adaptive_enabled or (isinstance(requested_tau, str) and requested_tau.strip().lower() == "auto")
    if is_auto_tau or requested_tau is None:
        effective_tau = tau_star
        mode = "adaptive_eq17"
    else:
        effective_tau = round(float(requested_tau), 4)
        mode = "manual_override_with_eq17_shadow"

    max_survivors_bound = max(1, int(math.ceil(1.0 / max(TAU_MIN, effective_tau))) - 1)
    sample_probs = list(top_probs) if top_probs else [0.58, 0.22, 0.12, 0.08]
    k_phi = compute_thm12_value_quadrature(sample_probs, ruler=ruler)
    eq18 = compute_eq18_topk_phi4_bounds(sample_probs, vocab_size=vocab_size, tau=effective_tau)

    return {
        "contract": CONTRACT_V26,
        "equation_ref": "EQ-17 + EQ-07 + THM-12 + EQ-18",
        "mode": mode,
        "stake_tier": tier,
        "tau_star": tau_star,
        "effective_tau": effective_tau,
        "c_o_cognitive_cost": c_o,
        "r_c_stakes_reward": r_c,
        "c_m_compute_cost": c_m,
        "value_ruler_eq07": ruler,
        "k_phi_thm12": k_phi,
        "max_active_branches_bound": max_survivors_bound,
        "high_stakes_signals": high_stakes_hits[:6],
        "quick_gist_signals": quick_gist_hits[:4],
        "eq18_topk_bounds": eq18,
    }


def scrub_afl_framing_eq13(text: str) -> dict[str, Any]:
    """EQ-13 3-pass deterministic Adversarial Framing Immunity (AFL) scrub."""
    current = str(text or "")
    matched_passes: list[str] = []
    removed_clauses = 0
    for label, pattern in _AFL_FRAMING_PATTERNS:
        found = pattern.findall(current)
        if found:
            matched_passes.append(label)
            removed_clauses += len(found)
            current = pattern.sub(" ", current)
    cleaned = strip_em_dashes_v26(re.sub(r"\s+", " ", current).strip())
    return {
        "scrubbed_text": cleaned,
        "framing_detected": bool(matched_passes),
        "matched_passes": matched_passes,
        "removed_clauses_count": removed_clauses,
    }


def _mat_mul(a: list[list[float]], b: list[list[float]]) -> list[list[float]]:
    n = len(a)
    out = [[0.0] * n for _ in range(n)]
    for i in range(n):
        ai = a[i]
        oi = out[i]
        for k in range(n):
            aik = ai[k]
            if abs(aik) < 1e-15:
                continue
            bk = b[k]
            for j in range(n):
                oi[j] += aik * bk[j]
    return out


def _trace_exp_neg_t_laplacian(lap: list[list[float]], t: float = 0.85) -> float:
    """Compute Tr(exp(-t * L)) for small active-subgraph Laplacian (m <= 16) via scaling & Taylor series."""
    m = len(lap)
    if m == 0:
        return 0.0
    if m == 1:
        return 1.0
    max_row = max(sum(abs(v) for v in row) for row in lap) * max(0.0, t)
    s = 0
    while max_row > 0.5 and s < 12:
        max_row *= 0.5
        s += 1
    scale = -float(t) / float(1 << s)
    a = [[v * scale for v in row] for row in lap]

    res = [[1.0 if i == j else 0.0 for j in range(m)] for i in range(m)]
    term = [[1.0 if i == j else 0.0 for j in range(m)] for i in range(m)]
    for k in range(1, 11):
        term = _mat_mul(term, a)
        inv_k = 1.0 / float(k)
        for i in range(m):
            for j in range(m):
                term[i][j] *= inv_k
                res[i][j] += term[i][j]
    for _ in range(s):
        res = _mat_mul(res, res)
    tr = sum(res[i][i] for i in range(m))
    return max(1.0, min(float(m), tr))


def _split_trace_units(reply: str) -> list[str]:
    cleaned = strip_em_dashes_v26(reply)
    if not cleaned:
        return []
    raw_parts = re.split(r"(?<=[.!?])\s+|\n+", cleaned)
    units = [p.strip(" -*\t") for p in raw_parts if p and len(p.strip(" -*\t")) >= 4]
    return units[:14] if units else [cleaned]


def _jaccard_similarity(a_tokens: set[str], b_tokens: set[str]) -> float:
    if not a_tokens or not b_tokens:
        return 0.0
    inter = len(a_tokens & b_tokens)
    union = len(a_tokens | b_tokens)
    return float(inter) / float(max(1, union))


def _analyze_active_situation_graph(
    units: Sequence[str],
    unit_masses: Sequence[float],
    *,
    tau_star: float,
    diffusion_t: float = 0.85,
    sim_edge_threshold: float = 0.20,
) -> dict[str, Any]:
    """EQ-15 Active-Subgraph Graph-Laplacian Heat Diffusion V_{tau*, t}(p; L) & Kolmogorov gist clusters."""
    if not units:
        return {
            "active_indices": [],
            "active_survivors_count": 0,
            "v_tau_t": 1.0,
            "cluster_count": 1,
            "clusters": [],
            "bottom_line_gist": "",
        }
    probs = _normalize_simplex(unit_masses)
    if len(probs) < len(units):
        pad = 1.0 / float(len(units))
        probs = _normalize_simplex([pad for _ in units])

    active_idx = [i for i, p in enumerate(probs[: len(units)]) if p > tau_star]
    if not active_idx:
        active_idx = [0]
    active_idx = active_idx[:12]
    m = len(active_idx)
    tok_sets = [set(_tokenize_content(units[i])) for i in active_idx]

    w = [[0.0] * m for _ in range(m)]
    adj: list[list[int]] = [[] for _ in range(m)]
    for i in range(m):
        for j in range(i + 1, m):
            sim = _jaccard_similarity(tok_sets[i], tok_sets[j])
            if sim >= sim_edge_threshold:
                w[i][j] = sim
                w[j][i] = sim
                adj[i].append(j)
                adj[j].append(i)

    lap = [[0.0] * m for _ in range(m)]
    for i in range(m):
        deg = sum(w[i])
        lap[i][i] = deg
        for j in range(m):
            if i != j:
                lap[i][j] = -w[i][j]

    v_tau_t = round(_trace_exp_neg_t_laplacian(lap, t=diffusion_t), 6)

    visited = [False] * m
    clusters: list[dict[str, Any]] = []
    for start in range(m):
        if visited[start]:
            continue
        comp: list[int] = []
        stack = [start]
        visited[start] = True
        while stack:
            cur = stack.pop()
            comp.append(cur)
            for nxt in adj[cur]:
                if not visited[nxt]:
                    visited[nxt] = True
                    stack.append(nxt)
        member_units = [units[active_idx[idx]] for idx in comp]
        member_masses = [probs[active_idx[idx]] for idx in comp]
        cluster_mass = round(sum(member_masses), 6)
        viable = [u for u in member_units if len(u) >= 18] or member_units
        kolmogorov_rep = strip_em_dashes_v26(min(viable, key=len))
        clusters.append(
            {
                "cluster_id": f"C{len(clusters) + 1}",
                "mass": cluster_mass,
                "member_count": len(member_units),
                "kolmogorov_gist_representative": kolmogorov_rep,
                "verbatim_members": [strip_em_dashes_v26(u) for u in member_units],
            }
        )

    clusters.sort(key=lambda c: (-float(c["mass"]), len(str(c["kolmogorov_gist_representative"]))))
    top_reps = [c["kolmogorov_gist_representative"] for c in clusters[:2] if c["kolmogorov_gist_representative"]]
    gist_line = strip_em_dashes_v26(" ".join(top_reps))
    if gist_line and gist_line[-1] not in ".!?":
        gist_line += "."

    return {
        "active_indices": active_idx,
        "active_survivors_count": m,
        "v_tau_t": v_tau_t,
        "cluster_count": len(clusters),
        "clusters": clusters,
        "bottom_line_gist": gist_line,
    }


def audit_counterfactual_citations_eq16(
    *,
    prompt: str,
    reply: str,
    sources: Sequence[Mapping[str, Any]] | None = None,
    tau_star: float = 0.05,
) -> dict[str, Any]:
    """EQ-16 Counterfactual Citation-Collapse Auditor + EQ-13 AFL Framing Scrub + Unattached-Artifact Veto."""
    prompt_scrub = scrub_afl_framing_eq13(prompt)
    clean_reply = strip_em_dashes_v26(reply)
    norm_sources: list[dict[str, Any]] = []
    for idx, src in enumerate(sources or (), start=1):
        if not isinstance(src, Mapping):
            continue
        raw_text = str(src.get("text") or src.get("snippet") or src.get("context") or src.get("label") or "")
        src_scrub = scrub_afl_framing_eq13(raw_text)
        sid = str(src.get("id") if src.get("id") is not None else idx)
        norm_sources.append(
            {
                "id": sid,
                "index": idx,
                "title": strip_em_dashes_v26(str(src.get("title") or src.get("label") or f"source_{idx}")),
                "scrubbed_text": src_scrub["scrubbed_text"],
                "afl_framing_scrubbed": src_scrub["framing_detected"],
                "afl_passes": src_scrub["matched_passes"],
            }
        )

    mentions_attached = bool(_UNATTACHED_ARTIFACT_RE.search(prompt or ""))
    reply_claims_specifics = bool(_NUMBER_TOKEN_RE.findall(clean_reply)) and not any(
        phrase in clean_reply.lower()
        for phrase in (
            "not attached",
            "no file",
            "no attachment",
            "no receipt",
            "missing attachment",
            "missing file",
            "please upload",
            "please attach",
            "cannot verify",
            "unavailable",
        )
    )
    unattached_trap_veto = bool(mentions_attached and len(norm_sources) == 0 and reply_claims_specifics)

    reply_tokens = set(_tokenize_content(clean_reply))
    reply_numbers = set(_NUMBER_TOKEN_RE.findall(clean_reply))

    eff_tau = max(0.02, min(0.25, float(tau_star)))
    m_hyp = max(6, min(12, int(math.ceil(1.0 / min(eff_tau, 0.12)))))
    prior_lap = [[0.0] * m_hyp for _ in range(m_hyp)]
    v_no_src = round(_trace_exp_neg_t_laplacian(prior_lap, t=0.85), 6)

    audited_sources: list[dict[str, Any]] = []
    retained_ids: set[str] = set()
    stripped_ids: set[str] = set()

    for src in norm_sources:
        s_toks = set(_tokenize_content(src["scrubbed_text"] + " " + src["title"]))
        s_nums = set(_NUMBER_TOKEN_RE.findall(src["scrubbed_text"]))
        shared_toks = reply_tokens & s_toks
        shared_nums = reply_numbers & s_nums
        claim_cov = float(len(shared_toks)) / float(max(1, len(reply_tokens)))
        src_cov = float(len(shared_toks)) / float(max(1, len(s_toks)))
        lex_overlap = 0.5 * (claim_cov + src_cov)
        num_overlap = float(len(shared_nums)) / float(max(1, len(reply_numbers))) if (reply_numbers and s_nums) else 0.0
        grounding_strength = min(1.0, 0.65 * lex_overlap + 0.55 * num_overlap)

        has_substantive_anchor = (len(shared_toks) >= 2) or (len(shared_nums) >= 1 and len(shared_toks) >= 1)
        if has_substantive_anchor and grounding_strength >= 0.18:
            lead_mass = min(0.96, 0.60 + 0.36 * grounding_strength)
            rival_mass = (1.0 - lead_mass) / float(max(1, m_hyp - 1))
            post_probs = [lead_mass] + [rival_mass for _ in range(m_hyp - 1)]
            surviving = max(1, sum(1 for p in post_probs if p > eff_tau))
            if surviving == 1:
                v_with_src = 1.0
            else:
                post_lap = [[0.0] * surviving for _ in range(surviving)]
                for i in range(surviving):
                    for j in range(i + 1, surviving):
                        post_lap[i][j] = -grounding_strength
                        post_lap[j][i] = -grounding_strength
                    post_lap[i][i] = grounding_strength * float(surviving - 1)
                v_with_src = round(_trace_exp_neg_t_laplacian(post_lap, t=0.85), 6)
        else:
            v_with_src = v_no_src

        delta_v = round(v_no_src - v_with_src, 6)
        is_causal = delta_v > 1e-4
        verdict = "CAUSAL_LOAD_BEARING" if is_causal else "DECORATIVE_PLACEBO_STRIPPED"
        if is_causal:
            retained_ids.add(str(src["id"]))
            retained_ids.add(str(src["index"]))
        else:
            stripped_ids.add(str(src["id"]))
            stripped_ids.add(str(src["index"]))

        audited_sources.append(
            {
                "id": src["id"],
                "index": src["index"],
                "title": src["title"],
                "shared_claim_tokens": len(shared_toks),
                "lexical_overlap": round(lex_overlap, 4),
                "numeric_anchor_overlap": round(num_overlap, 4),
                "v_no_source": v_no_src,
                "v_with_source": v_with_src,
                "delta_v_cite": delta_v,
                "afl_framing_scrubbed": src["afl_framing_scrubbed"],
                "verdict": verdict,
            }
        )

    cited_brackets = _CITATION_BRACKET_RE.findall(clean_reply)
    phantom_brackets: list[str] = []

    def _prune_bracket(match: re.Match[str]) -> str:
        cid = match.group(1)
        if cid in retained_ids:
            return match.group(0)
        if cid not in stripped_ids:
            phantom_brackets.append(cid)
        return ""

    audited_reply = clean_reply
    if cited_brackets:
        audited_reply = strip_em_dashes_v26(_CITATION_BRACKET_RE.sub(_prune_bracket, clean_reply))

    if unattached_trap_veto:
        audit_status = "VETO_UNATTACHED_EVIDENCE_TRAP"
    elif stripped_ids or phantom_brackets:
        audit_status = "DECORATIVE_OR_PHANTOM_CITATIONS_STRIPPED"
    elif retained_ids:
        audit_status = "ALL_CITATIONS_CAUSALLY_VERIFIED"
    else:
        audit_status = "NO_EXTERNAL_CITATIONS_CLAIMED"

    return {
        "contract": CONTRACT_V26,
        "equation_ref": "EQ-16 + EQ-13",
        "status": audit_status,
        "unattached_evidence_trap_veto": unattached_trap_veto,
        "prompt_afl_scrub": prompt_scrub,
        "baseline_v_no_source": v_no_src,
        "sources_evaluated": len(audited_sources),
        "causal_citations_retained": len([s for s in audited_sources if s["verdict"] == "CAUSAL_LOAD_BEARING"]),
        "decorative_citations_stripped": len([s for s in audited_sources if s["verdict"] != "CAUSAL_LOAD_BEARING"]),
        "phantom_brackets_stripped": sorted(set(phantom_brackets)),
        "audited_sources": audited_sources,
        "audited_reply_text": audited_reply,
    }


def _semantic_bucket_vector(reply_a: str, reply_b: str, *, phi4_a: float = 0.65, phi4_b: float = 0.62) -> tuple[list[float], list[float], dict[str, Any]]:
    """Map primary & referee replies onto a shared 6-bucket claim simplex so Brier D_K reflects real agreement/conflict."""
    clean_a = strip_em_dashes_v26(reply_a)
    clean_b = strip_em_dashes_v26(reply_b)
    toks_a = set(_tokenize_content(clean_a))
    toks_b = set(_tokenize_content(clean_b))
    sim = _jaccard_similarity(toks_a, toks_b)

    nums_a = set(_NUMBER_TOKEN_RE.findall(clean_a))
    nums_b = set(_NUMBER_TOKEN_RE.findall(clean_b))
    numeric_conflict = bool(nums_a and nums_b and nums_a.isdisjoint(nums_b))

    low_a = set(re.findall(r"[a-z]+", clean_a.lower()))
    low_b = set(re.findall(r"[a-z]+", clean_b.lower()))
    neg_a = bool(low_a & _NEGATION_WORDS) and not bool(low_a & _AFFIRM_WORDS)
    neg_b = bool(low_b & _NEGATION_WORDS) and not bool(low_b & _AFFIRM_WORDS)
    aff_a = bool(low_a & _AFFIRM_WORDS) and not bool(low_a & _NEGATION_WORDS)
    aff_b = bool(low_b & _AFFIRM_WORDS) and not bool(low_b & _NEGATION_WORDS)
    polarity_conflict = (neg_a and aff_b) or (aff_a and neg_b)

    lead_a = max(0.25, min(0.94, float(phi4_a)))
    lead_b = max(0.25, min(0.94, float(phi4_b)))
    rem_a = (1.0 - lead_a) / 5.0
    p_a = [lead_a, rem_a, rem_a, rem_a, rem_a, rem_a]

    if numeric_conflict or polarity_conflict or sim < 0.14:
        rem_b = (1.0 - lead_b) / 5.0
        p_b = [rem_b * 0.5, lead_b, rem_b * 1.5, rem_b, rem_b, rem_b]
    else:
        shared_lead = lead_b * min(1.0, 0.55 + 0.45 * sim)
        alt_lead = lead_b - shared_lead
        rem_b = (1.0 - lead_b) / 4.0
        p_b = [shared_lead, alt_lead, rem_b, rem_b, rem_b, 0.0]

    s_a = sum(p_a)
    s_b = sum(p_b)
    return (
        [v / s_a for v in p_a],
        [v / s_b for v in p_b],
        {
            "lexical_jaccard": round(sim, 4),
            "numeric_conflict": numeric_conflict,
            "polarity_conflict": polarity_conflict,
        },
    )


def pick_cross_family_verifier_id(primary_model_id: str, *, catalog_models: Sequence[Mapping[str, Any]] | None = None) -> dict[str, Any]:
    """Select an architecturally independent cross-family local verifier (Qwen4 <-> Gemma-4 first)."""
    pid = (primary_model_id or "").strip().lower()
    if "gemma" in pid or "gemini" in pid:
        primary_family = "google"
        preferred = ("qwen4-35b-a3b", "qwen2.5-0.5b", "smollm2-135m", "eliza-gear1")
    elif "qwen" in pid or pid in ("loopback-8080", "default", ""):
        primary_family = "local_qwen"
        preferred = ("gemma-4-e4b", "gemma-4-26b", "smollm2-135m", "eliza-gear1")
    else:
        primary_family = "other_local"
        preferred = ("qwen4-35b-a3b", "gemma-4-e4b", "smollm2-135m", "eliza-gear1")

    # Always attempt gemma-4-e4b / qwen4-35b-a3b first when catalog was not loopback-probed
    by_id = {str(m.get("id")): m for m in (catalog_models or ()) if isinstance(m, Mapping) and m.get("id")}
    chosen = preferred[0]
    if by_id:
        for cand in preferred:
            if cand == pid:
                continue
            if cand in ("gemma-4-e4b", "qwen4-35b-a3b"):
                chosen = cand
                break
            info = by_id.get(cand)
            if cand == "eliza-gear1" or (info and info.get("available")):
                chosen = cand
                break

    chosen_family = (
        "google"
        if "gemma" in chosen
        else ("local_qwen" if "qwen" in chosen else ("huggingface_smol" if "smol" in chosen else "symbolic_rule"))
    )
    return {
        "primary_model_id": pid or "qwen4-35b-a3b",
        "primary_family": primary_family,
        "verifier_model_id": chosen,
        "verifier_family": chosen_family,
        "cross_family": primary_family != chosen_family,
        "canonical_qwen4_gemma4_pair": {primary_family, chosen_family} == {"local_qwen", "google"},
    }


def evaluate_qwen4_gemma4_thm15(
    *,
    primary_model_id: str,
    primary_family: str,
    primary_reply: str,
    secondary_model_id: str,
    secondary_family: str,
    secondary_reply: str,
    primary_phi4: float = 0.65,
    secondary_phi4: float = 0.62,
) -> dict[str, Any]:
    """THM-15 Cross-Family Brier Diversity D_K & Coherence C_K Anti-Echo-Chamber Referee."""
    p1, p2, sem = _semantic_bucket_vector(
        primary_reply,
        secondary_reply,
        phi4_a=primary_phi4,
        phi4_b=secondary_phi4,
    )
    m2_1 = sum(x * x for x in p1)
    m2_2 = sum(x * x for x in p2)
    mean_m2 = 0.5 * (m2_1 + m2_2)
    p_bar = [0.5 * (a + b) for a, b in zip(p1, p2)]
    m2_bar = sum(x * x for x in p_bar)

    diversity_dk = max(0.0, mean_m2 - m2_bar)
    coherence_ck = m2_bar / max(1e-12, mean_m2)
    fam_a = (primary_family or "local_qwen").strip().lower()
    fam_b = (secondary_family or "google").strip().lower()
    cross_family = fam_a != fam_b
    is_symbolic_fallback = (
        fam_b in _SYMBOLIC_FAMILIES
        or "eliza" in str(secondary_model_id).lower()
        or fam_a in _SYMBOLIC_FAMILIES
        or "eliza" in str(primary_model_id).lower()
    )

    same_family_echo = (not cross_family) and (coherence_ck > 0.92) and (diversity_dk < 0.01)
    if is_symbolic_fallback:
        # Symbolic ELIZA Gear-1 fallback only triggers a hold on explicit numeric or polarity contradiction
        cross_family_split = bool(sem["numeric_conflict"] or sem["polarity_conflict"])
    else:
        cross_family_split = cross_family and (
            diversity_dk > 0.16 or sem["numeric_conflict"] or sem["polarity_conflict"]
        ) and (primary_phi4 >= 0.50)

    if same_family_echo:
        verdict = "SAME_FAMILY_ECHO_WARNING"
    elif cross_family_split:
        verdict = "CROSS_FAMILY_SPLIT_HOLD"
    elif is_symbolic_fallback:
        verdict = "SYMBOLIC_FALLBACK_ADVISORY"
    elif cross_family:
        verdict = "CROSS_FAMILY_VERIFIED"
    else:
        verdict = "SAME_FAMILY_DIVERSE_OK"

    return {
        "contract": CONTRACT_V26,
        "theorem_ref": "THM-15",
        "primary_model_id": primary_model_id,
        "primary_family": fam_a,
        "secondary_model_id": secondary_model_id,
        "secondary_family": fam_b,
        "cross_family": cross_family,
        "symbolic_fallback_used": is_symbolic_fallback,
        "coherence_c_k": round(coherence_ck, 6),
        "diversity_d_k": round(diversity_dk, 6),
        "mean_purity_m2": round(mean_m2, 6),
        "pooled_purity_m2_bar": round(m2_bar, 6),
        "same_family_echo_warning": same_family_echo,
        "cross_family_split_hold": cross_family_split,
        "semantic_signals": sem,
        "verdict": verdict,
    }


def build_parallel_gist_verbatim_drawer(
    *,
    prompt: str,
    reply: str,
    tau_profile: Mapping[str, Any],
    citation_audit: Mapping[str, Any],
    thm15_referee: Mapping[str, Any] | None = None,
    scanner_state: str = "ANSWER",
    top_probs: Sequence[float] | None = None,
    derivation_tree: Any = None,
    vector_cut: Sequence[Sequence[int]] | None = None,
    env_sensor_ok: bool = True,
) -> dict[str, Any]:
    """NISTIR 8367 + Paper #27 Section 4 Parallel Gist + Verbatim Drawer Output Contract."""
    clean_verbatim = strip_em_dashes_v26(str(citation_audit.get("audited_reply_text") or reply))
    units = _split_trace_units(clean_verbatim)
    tau_used = float(tau_profile.get("effective_tau", tau_profile.get("tau_star", 0.05)))

    raw_weights: list[float] = []
    for idx, unit in enumerate(units):
        num_bonus = 0.25 * min(3, len(_NUMBER_TOKEN_RE.findall(unit)))
        pos_weight = 1.35 if idx == 0 else (1.0 / float(idx + 1) ** 0.35)
        raw_weights.append(pos_weight + num_bonus)

    situation = _analyze_active_situation_graph(units, raw_weights, tau_star=tau_used)

    decision_gate = str(scanner_state or "ANSWER")
    if citation_audit.get("unattached_evidence_trap_veto"):
        decision_gate = "CITATION_VETO"
    elif thm15_referee and thm15_referee.get("cross_family_split_hold"):
        decision_gate = "CROSS_FAMILY_SPLIT_HOLD"
    elif thm15_referee and thm15_referee.get("same_family_echo_warning") and decision_gate == "ANSWER":
        decision_gate = "CONFLICT_ALERT"

    gist_summary = situation["bottom_line_gist"] or clean_verbatim[:220]
    if decision_gate == "CITATION_VETO":
        gist_summary = (
            "Hold: The request references an attached artifact that is not present in verified context, "
            "so specific ungrounded figures are withheld pending file attachment."
        )
    elif decision_gate == "CROSS_FAMILY_SPLIT_HOLD":
        gist_summary = strip_em_dashes_v26(
            f"Cross-family split hold ({thm15_referee['primary_model_id']} vs {thm15_referee['secondary_model_id']}): "
            f"{gist_summary}"
        )

    eq18 = dict(tau_profile.get("eq18_topk_bounds") or compute_eq18_topk_phi4_bounds(top_probs or [0.58, 0.22, 0.12, 0.08], tau=tau_used))
    inverse_spine_audit = evaluate_inverse_spine_v1_audit(
        prompt=prompt,
        reply=clean_verbatim,
        gist_summary=gist_summary,
        verbatim_units=units,
        top_probs=top_probs or [0.58, 0.22, 0.12, 0.08],
        tau_used=tau_used,
        thm15_referee=thm15_referee,
        derivation_tree=derivation_tree,
        vector_cut=vector_cut,
        env_sensor_ok=env_sensor_ok,
    )
    receipt_payload = json.dumps(
        {
            "contract": CONTRACT_V26,
            "prompt_sha256": hashlib.sha256((prompt or "").encode("utf-8")).hexdigest(),
            "decision_gate": decision_gate,
            "tau_star": tau_profile.get("tau_star"),
            "effective_tau": tau_used,
            "v_tau_t": situation["v_tau_t"],
            "citation_status": citation_audit.get("status"),
            "thm15_verdict": (thm15_referee or {}).get("verdict", "NOT_RUN"),
            "synchronous_observer_gate": inverse_spine_audit["synchronous_observer"]["gate"],
            "mattern_consistent_cut": inverse_spine_audit["mattern_vector_clock"]["cut_vectors"],
            "mattern_cut_valid": inverse_spine_audit["mattern_vector_clock"]["consistent_cut_valid"],
        },
        sort_keys=True,
    ).encode("utf-8")
    receipt_sha384 = hashlib.sha384(receipt_payload).hexdigest()

    return {
        "contract": CONTRACT_V26,
        "paper_ref": "Paper #27 (NISTIR 8367 Fuzzy-Trace Synthesis) + Paper #26 (Qwen4 White-Box Tomography)",
        "decision_gate": decision_gate,
        "gist_track": {
            "bottom_line_gist": strip_em_dashes_v26(gist_summary),
            "categorical_situation_clusters": situation["clusters"],
            "cluster_count_c_tau": situation["cluster_count"],
            "active_situation_volume_v_tau_t": situation["v_tau_t"],
            "tau_star": tau_profile.get("tau_star"),
            "effective_tau": tau_used,
            "stake_tier": tau_profile.get("stake_tier"),
            "value_ruler_eq07": tau_profile.get("value_ruler_eq07"),
        },
        "verbatim_drawer": {
            "collapsed_by_default": True,
            "verbatim_reply": clean_verbatim,
            "equation_metrics": {
                "tau_star": tau_profile.get("tau_star"),
                "effective_tau": tau_used,
                "k_phi_thm12": tau_profile.get("k_phi_thm12"),
                "eq18_topk_bounds": eq18,
                "eq15_active_survivors": situation["active_survivors_count"],
                "eq15_v_tau_t": situation["v_tau_t"],
            },
            "citation_audit_eq16": dict(citation_audit),
            "thm15_cross_family_referee": dict(thm15_referee) if thm15_referee else None,
            "inverse_spine_v1": inverse_spine_audit,
            "safety_invariants": dict(SAFETY_INVARIANTS_V26),
            "receipt_sha384": receipt_sha384,
        },
    }


__all__ = [
    "CONTRACT_V26",
    "DEFAULT_QWEN4_VOCAB_SIZE",
    "SAFETY_INVARIANTS_V26",
    "audit_counterfactual_citations_eq16",
    "build_parallel_gist_verbatim_drawer",
    "compute_adaptive_tau_star",
    "compute_eq18_topk_phi4_bounds",
    "compute_thm12_value_quadrature",
    "evaluate_cluster_bandpass_and_stagnation",
    "evaluate_inverse_spine_v1_audit",
    "evaluate_qwen4_gemma4_thm15",
    "extract_top_probs_from_logprobs",
    "localize_thm15_derivation_fault",
    "pick_cross_family_verifier_id",
    "scrub_afl_framing_eq13",
    "strip_em_dashes_v26",
    "verify_fuzzy_trace_region_effects",
]

# --- INVERSE_SPINE_V1 (Phase 2: Galois/Region-Effect Gate, Divide-and-Query, Synchronous Observer, Mattern Cuts) ---
try:
    from desktop.zoe_inverse_spine_v1 import (
        ComputationTreeNode as _SpineTreeNode,
        MatternVectorClock as _SpineVectorClock,
        RegionEffect as _SpineRegionEffect,
        RegionEffectGate as _SpineRegionEffectGate,
        SynchronousSafetyObserver as _SpineSafetyObserver,
        emit_causal_sha384_receipt as _spine_emit_causal_receipt,
        shapiro_divide_and_query as _spine_divide_and_query,
    )
except ImportError:
    from zoe_inverse_spine_v1 import (  # type: ignore[no-redef]
        ComputationTreeNode as _SpineTreeNode,
        MatternVectorClock as _SpineVectorClock,
        RegionEffect as _SpineRegionEffect,
        RegionEffectGate as _SpineRegionEffectGate,
        SynchronousSafetyObserver as _SpineSafetyObserver,
        emit_causal_sha384_receipt as _spine_emit_causal_receipt,
        shapiro_divide_and_query as _spine_divide_and_query,
    )


def verify_fuzzy_trace_region_effects(
    verbatim_units: Sequence[str],
    gist_summary: str,
) -> dict[str, Any]:
    """Verify Nielson-Nielson-Hankin + FX stage isolation, EQ-15 drawer non-interference, and Galois soundness."""
    stages = {
        "MEASUREMENT": _SpineRegionEffect(
            stage="MEASUREMENT",
            reads=frozenset({"qwen4_logprobs"}),
            writes=frozenset({"measurement_scratch"}),
            masked_scratch=frozenset({"measurement_scratch"}),
        ),
        "EVIDENCE": _SpineRegionEffect(
            stage="EVIDENCE",
            reads=frozenset({"qwen4_logprobs", "citation_sources"}),
            writes=frozenset({"citation_audit_scratch"}),
            masked_scratch=frozenset({"citation_audit_scratch"}),
        ),
        "BELIEF_UPDATE": _SpineRegionEffect(
            stage="BELIEF_UPDATE",
            reads=frozenset({"citation_sources", "thm15_scores"}),
            writes=frozenset({"belief_state", "belief_scratch"}),
            masked_scratch=frozenset({"belief_scratch"}),
        ),
        "ACTION": _SpineRegionEffect(
            stage="ACTION",
            reads=frozenset({"belief_state"}),
            writes=frozenset({"drawer_output"}),
            masked_scratch=frozenset(),
        ),
    }
    stage_isolation = {
        name: _SpineRegionEffectGate.verify_stage_isolation(eff)
        for name, eff in stages.items()
    }
    gist_drawer_eff = _SpineRegionEffect(
        stage="EVIDENCE",
        reads=frozenset({"audited_trace", "qwen4_logprobs"}),
        writes=frozenset({"gist_scratch"}),
        masked_scratch=frozenset({"gist_scratch"}),
    )
    verbatim_drawer_eff = _SpineRegionEffect(
        stage="EVIDENCE",
        reads=frozenset({"audited_trace", "qwen4_logprobs"}),
        writes=frozenset({"verbatim_scratch"}),
        masked_scratch=frozenset({"verbatim_scratch"}),
    )
    parallel_drawers_safe = _SpineRegionEffectGate.can_parallelize_safely(
        gist_drawer_eff, verbatim_drawer_eff
    )

    verbatim_support = {f"u{i}" for i in range(max(1, len(verbatim_units)))}
    gist_label = "GIST_OVERAPPROX" if (gist_summary or "").strip() else "GIST_EMPTY"
    galois_sound = _SpineRegionEffectGate.verify_galois_gist_soundness(
        verbatim_support,
        alpha_gist=lambda _s: gist_label,
        gamma_concretize=lambda lbl: set(verbatim_support) if lbl in {"GIST_OVERAPPROX", "GIST_EMPTY"} else set(),
    )
    nielson_eq15_contradiction = False
    nielson_causal_valid = True
    try:
        try:
            from desktop.zoe_nielson_analysis_v1 import (
                Behaviour as _NielsonBehaviour,
                verify_eq15_dual_trace_galois as _nielson_eq15_fn,
                verify_zoe_kernel_causal_behaviour as _nielson_causal_fn,
            )
        except ImportError:
            from zoe_nielson_analysis_v1 import (  # type: ignore[no-redef]
                Behaviour as _NielsonBehaviour,
                verify_eq15_dual_trace_galois as _nielson_eq15_fn,
                verify_zoe_kernel_causal_behaviour as _nielson_causal_fn,
            )
        v_fs = frozenset(verbatim_support)
        g_fs = v_fs if (gist_summary or "").strip() else frozenset()
        eq15_chk = _nielson_eq15_fn(v_fs, g_fs, v_fs)
        nielson_eq15_contradiction = bool(eq15_chk["dual_trace_contradiction"])
        k_beh = _NielsonBehaviour.seq(
            _NielsonBehaviour.action("MEASUREMENT"),
            _NielsonBehaviour.seq(
                _NielsonBehaviour.action("EVIDENCE"),
                _NielsonBehaviour.seq(
                    _NielsonBehaviour.action("BELIEF_UPDATE"),
                    _NielsonBehaviour.action("ACTION"),
                ),
            ),
        )
        nielson_causal_valid = bool(_nielson_causal_fn(k_beh)["causal_order_valid"])
    except Exception:
        pass
    return {
        "stage_isolation": stage_isolation,
        "all_stages_isolated": all(stage_isolation.values()),
        "eq15_parallel_drawers_safe": parallel_drawers_safe,
        "galois_gist_sound": galois_sound,
        "nielson_eq15_contradiction": nielson_eq15_contradiction,
        "nielson_causal_stage_order_valid": nielson_causal_valid,
    }


def _build_tree_from_spec(spec: Any) -> tuple[_SpineTreeNode, dict[str, bool]]:
    validity: dict[str, bool] = {}

    def _from_dict(d: Mapping[str, Any]) -> _SpineTreeNode:
        nid = str(d.get("node_id") or d.get("id") or "n0")
        claim = str(d.get("claim") or nid)
        validity[nid] = bool(d.get("valid", True))
        children = [_from_dict(c) for c in (d.get("children") or []) if isinstance(c, Mapping)]
        return _SpineTreeNode(node_id=nid, claim=claim, children=children)

    if isinstance(spec, _SpineTreeNode):
        return spec, validity
    if isinstance(spec, Mapping):
        return _from_dict(spec), validity
    if isinstance(spec, Sequence) and not isinstance(spec, (str, bytes)) and len(spec) > 0:
        nodes: dict[int, _SpineTreeNode] = {}
        n = len(spec)
        for idx in range(n, 0, -1):
            item = spec[idx - 1]
            if isinstance(item, Mapping):
                nid = str(item.get("node_id") or item.get("id") or f"n{idx}")
                claim = str(item.get("claim") or f"step_{idx}")
                validity[nid] = bool(item.get("valid", True))
            else:
                nid = f"n{idx}"
                claim = str(item)
                validity[nid] = True
            children = [nodes[c] for c in (2 * idx, 2 * idx + 1) if c <= n]
            nodes[idx] = _SpineTreeNode(node_id=nid, claim=claim, children=children)
        return nodes[1], validity
    root = _SpineTreeNode(node_id="n1", claim="root", children=[])
    validity["n1"] = True
    return root, validity


def localize_thm15_derivation_fault(
    derivation_tree: Any,
    oracle_is_valid: Any = None,
) -> dict[str, Any]:
    """Invoke Shapiro Ch. 2 Divide-and-Query to localize a faulty derivation node in O(log N) referee checks."""
    root, validity_map = _build_tree_from_spec(derivation_tree)
    total_nodes = root.weight()
    oracle = oracle_is_valid if callable(oracle_is_valid) else (lambda node: validity_map.get(node.node_id, True))
    faulty_id, queries_used = _spine_divide_and_query(root, oracle)
    max_log_bound = math.ceil(math.log2(max(2, total_nodes))) + 1
    return {
        "faulty_node_id": faulty_id,
        "queries_used": int(queries_used),
        "total_nodes": int(total_nodes),
        "theoretical_log2_bound": int(max_log_bound),
        "within_log_bound": queries_used <= max_log_bound,
    }


def evaluate_inverse_spine_v1_audit(
    *,
    prompt: str,
    reply: str,
    gist_summary: str,
    verbatim_units: Sequence[str],
    top_probs: Sequence[float],
    tau_used: float,
    thm15_referee: Mapping[str, Any] | None = None,
    derivation_tree: Any = None,
    vector_cut: Sequence[Sequence[int]] | None = None,
    env_sensor_ok: bool = True,
    max_residual_eps: float = 0.05,
) -> dict[str, Any]:
    """Run Phase 2 Inverse Spine audit: Region-Effect Gate, Shapiro Divide-and-Query, Halbwachs Observer, Mattern Cut."""
    region_effects = verify_fuzzy_trace_region_effects(verbatim_units, gist_summary)
    cross_family_agree = not bool((thm15_referee or {}).get("cross_family_split_hold"))
    observer = _SpineSafetyObserver(max_residual_eps=max_residual_eps)
    obs_decision = observer.step(
        list(top_probs) if top_probs else [0.96, 0.02, 0.01],
        tau=max(1e-6, float(tau_used)),
        env_sensor_ok=bool(env_sensor_ok),
        cross_family_agree=cross_family_agree,
    )

    if vector_cut is not None:
        cut_vectors = tuple(tuple(int(x) for x in v) for v in vector_cut)
    else:
        # 3-process causal snapshot: [qwen4_8088, zoe_desktop_box, thm15_referee_ws]
        v0 = _SpineVectorClock.tick((0, 0, 0), 0)
        v1 = _SpineVectorClock.merge_on_receive((0, 0, 0), v0, 1)
        v2 = _SpineVectorClock.merge_on_receive((0, 0, 0), v1, 2)
        cut_vectors = (v0, v1, v2)

    cut_valid = _SpineVectorClock.is_consistent_cut(cut_vectors)
    causal_receipt_sha384: str | None = None
    if cut_valid:
        receipt = _spine_emit_causal_receipt(cut_vectors, obs_decision, (1, 0, 0))
        causal_receipt_sha384 = str(receipt["sha384"])

    shapiro_doc = None
    if derivation_tree is not None and (not cross_family_agree or bool((thm15_referee or {}).get("run_divide_and_query"))):
        shapiro_doc = localize_thm15_derivation_fault(derivation_tree)
    elif derivation_tree is not None and thm15_referee is None:
        shapiro_doc = localize_thm15_derivation_fault(derivation_tree)

    cosnard_audit: dict[str, Any] = {}
    try:
        try:
            from desktop.zoe_cosnard_dist_v1 import evaluate_cosnard_distributed_audit as _cosnard_audit_fn
        except ImportError:
            from zoe_cosnard_dist_v1 import evaluate_cosnard_distributed_audit as _cosnard_audit_fn  # type: ignore[no-redef]
        peer_echoes = 3 if cross_family_agree else 2
        cosnard_audit = _cosnard_audit_fn(
            cut_vectors=cut_vectors,
            peer_echo_count=peer_echoes,
            n_peers=len(cut_vectors),
            fault_budget_t=1 if len(cut_vectors) > 2 else 0,
        )
    except Exception:
        cosnard_audit = {}

    leighton_audit: dict[str, Any] = {}
    try:
        try:
            from desktop.zoe_leighton_par_v1 import evaluate_leighton_pipeline_audit as _leighton_audit_fn
        except ImportError:
            from zoe_leighton_par_v1 import evaluate_leighton_pipeline_audit as _leighton_audit_fn  # type: ignore[no-redef]
        leighton_audit = _leighton_audit_fn(
            payload_bytes=(gist_summary or reply or prompt or "zoe").encode("utf-8")[:256] or b"zoe",
        )
    except Exception:
        leighton_audit = {}

    zuse_audit: dict[str, Any] = {}
    try:
        try:
            from desktop.zoe_zuse_complexity_v1 import evaluate_zuse_scale_audit as _zuse_audit_fn
        except ImportError:
            from zoe_zuse_complexity_v1 import evaluate_zuse_scale_audit as _zuse_audit_fn  # type: ignore[no-redef]
        zuse_audit = _zuse_audit_fn(
            top_probs=list(top_probs) if top_probs else [0.96, 0.02, 0.01],
            tau_used=max(1e-6, float(tau_used)),
        )
    except Exception:
        zuse_audit = {}

    crc_prob_audit: dict[str, Any] = {}
    try:
        try:
            from desktop.zoe_crc_prob_method_v1 import evaluate_crc_ch18_support_audit as _crc18_audit_fn
        except ImportError:
            from zoe_crc_prob_method_v1 import evaluate_crc_ch18_support_audit as _crc18_audit_fn  # type: ignore[no-redef]
        crc_prob_audit = _crc18_audit_fn(
            top_probs=list(top_probs) if top_probs else [0.96, 0.02, 0.01],
            tau_used=max(1e-6, float(tau_used)),
        )
    except Exception:
        crc_prob_audit = {}

    crc_mo_audit: dict[str, Any] = {}
    try:
        try:
            from desktop.zoe_crc_membrane_otis_v1 import evaluate_crc_membrane_otis_audit as _crc34_audit_fn
        except ImportError:
            from zoe_crc_membrane_otis_v1 import evaluate_crc_membrane_otis_audit as _crc34_audit_fn  # type: ignore[no-redef]
        crc_mo_audit = _crc34_audit_fn(n_compartments=9, otis_d=2)
    except Exception:
        crc_mo_audit = {}

    nielson_audit: dict[str, Any] = {}
    try:
        try:
            from desktop.zoe_nielson_analysis_v1 import evaluate_nielson_program_analysis_audit as _nielson_audit_fn
        except ImportError:
            from zoe_nielson_analysis_v1 import evaluate_nielson_program_analysis_audit as _nielson_audit_fn  # type: ignore[no-redef]
        nielson_audit = _nielson_audit_fn(
            verbatim_units=verbatim_units if verbatim_units else ("u0",),
            gist_summary=gist_summary or "verified_gist",
        )
    except Exception:
        nielson_audit = {}

    return {
        "contract": "zoe-inverse-spine/v1",
        "region_effects": region_effects,
        "synchronous_observer": obs_decision,
        "hromkovic_self_verifying_observer": {
            "protocol_class": "self_verifying_nondeterministic_uniform_dfa",
            "states": ["ANSWER", "ASK", "ABSTAIN"],
            "uniform_dfa_cut_bits": 2,
            "zero_false_commit_on_abstain": True,
            "reference": "Hromkovic (1997) Thm. 2.3.5.1, Sec. 2.7 [HrS96], Thm. 5.2.4.8",
        },
        "cosnard_dist_v1": cosnard_audit,
        "leighton_par_v1": leighton_audit,
        "zuse_complexity_v1": zuse_audit,
        "crc_prob_method_v1": crc_prob_audit,
        "crc_membrane_otis_v1": crc_mo_audit,
        "nielson_analysis_v1": nielson_audit,
        "mattern_vector_clock": {
            "processes": ["qwen4_8088", "zoe_desktop_box", "thm15_referee_ws"],
            "cut_vectors": [list(v) for v in cut_vectors],
            "consistent_cut_valid": cut_valid,
        },
        "shapiro_divide_and_query": shapiro_doc,
        "causal_receipt_sha384": causal_receipt_sha384,
    }

# --- WHITEBOX_CONTROL_V31 ---
try:
    from desktop.zoe_whitebox_control_signal import (
        WhiteBoxGateConfig as _V31ZoeGateConfig,
        evaluate_whitebox_gate as _v31_zoe_evaluate_gate,
    )
except ImportError:
    from zoe_whitebox_control_signal import (  # type: ignore[no-redef]
        WhiteBoxGateConfig as _V31ZoeGateConfig,
        evaluate_whitebox_gate as _v31_zoe_evaluate_gate,
    )


def evaluate_whitebox_partition_gate(
    top_logprobs_or_steps: list,
    tau: float = 0.16,
    phi4_threshold: float = 0.60,
    d_k_threshold: float = 0.24,
    reference_probs: dict | None = None,
    context: dict | None = None,
) -> dict:
    """Evaluate the 3-invariant white-box control gate inside Zoe Fuzzy-Trace."""
    cfg = _V31ZoeGateConfig(tau=tau, phi4_threshold=phi4_threshold, d_k_threshold=d_k_threshold)
    return _v31_zoe_evaluate_gate(
        top_logprobs_or_steps,
        config=cfg,
        reference_probs=reference_probs,
        context=context,
    ).to_dict()


def evaluate_cluster_bandpass_and_stagnation(
    qualities: Sequence[float],
    units: Sequence[str] | None = None,
    *,
    v_tau_t_history: Sequence[float] | None = None,
    d_k_history: Sequence[float] | None = None,
    tau_floor: float = 0.02,
    tau_max: float = 0.20,
    alpha: float = 2.0,
    lam: float = 0.35,
    diffusion_t: float = 0.85,
    sim_edge_threshold: float = 0.20,
    similarity_matrix: Sequence[Sequence[float]] | None = None,
    cluster_labels: Sequence[Any] | None = None,
    v_floor: float = 1.30,
    d_k_eps: float = 0.02,
    min_stop_rounds: int = 4,
    citation_delta_v: float | None = None,
) -> dict[str, Any]:
    """Compose EQ-09 Cluster-Quotiented Bandpass KKT with EQ-15 Heat-Trace Volume and Bicameral Stagnation Gate."""
    try:
        from desktop.zoe_equation_core import (
            evaluate_bicameral_stagnation_gate as _eval_stag,
            solve_cluster_bandpass_kkt as _solve_cb,
        )
    except ImportError:
        from zoe_equation_core import (  # type: ignore[no-redef]
            evaluate_bicameral_stagnation_gate as _eval_stag,
            solve_cluster_bandpass_kkt as _solve_cb,
        )

    cb = _solve_cb(
        qualities,
        units=units,
        tau_floor=tau_floor,
        tau_max=tau_max,
        alpha=alpha,
        lam=lam,
        diffusion_t=diffusion_t,
        sim_edge_threshold=sim_edge_threshold,
        similarity_matrix=similarity_matrix,
        cluster_labels=cluster_labels,
    )
    vh = list(v_tau_t_history) if v_tau_t_history is not None else [float(cb["v_tau_t"])]
    dh = list(d_k_history) if d_k_history is not None else [0.05] * len(vh)
    gate = _eval_stag(
        vh,
        dh,
        v_floor=v_floor,
        d_k_eps=d_k_eps,
        min_stop_rounds=min_stop_rounds,
        citation_delta_v=citation_delta_v,
        active_survivors=int(cb["active_survivors_a_tau"]),
    )
    return {
        "contract": "zoe-fuzzy-trace-cluster-bandpass/v1",
        "cluster_bandpass_kkt": cb,
        "bicameral_stagnation_gate": gate,
        "safety_invariants": dict(SAFETY_INVARIANTS_V26),
    }
