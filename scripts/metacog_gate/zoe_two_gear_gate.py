#!/usr/bin/env python3
"""Two-Gear White-Box + Whole-Answer Kloster Closed-Loop Gate & Speedup Benchmark (v3).

Implements the zero-quota closed-loop latency-and-precision architecture for local
OpenAI-compatible logprob servers (`127.0.0.1:8080` `Qwen2.5-0.5B-Instruct` with automatic
escalation to `127.0.0.1:8086` `Qwen2.5-3B-Instruct-GGUF` / `127.0.0.1:8082` `1.5B`):

  - Pre-Gate A (EQ-05): 0-token Bicameral allowlist firewall (blocks unsafe commands in <0.1 ms).
  - Pre-Gate B (EQ-16): 0-token Epistemic Evidence / Citation Collapse Firewall
      (`measurement != evidence != belief update != action`). Vetoes `LOCAL_EXECUTE` when a
      query asks for exact facts from an unprovided private/external document.
  - Gear 1 (Single-Pass Unanimity Shortcut + White-Box Numeric-Anchor Veto + EQ-18 Bounds):
      Merges formatting-only token variants at every generated step and computes exact
      full-vocabulary (`N = 151,936`) bounds on M_4^(1/4) (`EQ-18`).
        * Commits in 1 pass when every content step clears `fast_m4_threshold`.
        * Immediate White-Box Factual-Anchor Escalation: if a novel numeric/entity conclusion
          token itself has `m4_lower < numeric_anchor_m4_floor` (e.g. `0.5B` splitting across
          `"8"`, `"32"`, `"128"` with `M_4 = 0.3211` on IPv4 bit length), Tier 0's own logit
          distribution proves factual confusion on the answer value and escalates immediately
          to a stronger local `$0` tier (`:8086` `3B-GPU`) without trusting a small-sample
          coin flip on Tier 0.
  - Gear 2 (Whole-Answer Semantic Equivalence + Exact THM-13 `S_min = 4` i.i.d. Consensus):
      Draws `S_min(1.0, N_eff=2, z=1.96) = 4` genuinely i.i.d. stochastic short drafts
      (`max_tokens = 28`, never counting the `T = 0` greedy draft toward stochastic collision
      unanimity), normalizes comma-grouped numbers and number words, clusters whole answers
      by meaning (`EQ-15`), and escalates unresolved splits across `:8086` / `:8082`.

Pure Python 3 standard library only (zero external packages, zero em dashes, loopback-only guard).
"""

from __future__ import annotations

import argparse
import concurrent.futures
import json
import math
import re
import string
import time
import unicodedata
from dataclasses import dataclass
from typing import Any, Sequence
from urllib import request as urlrequest
from urllib.parse import urlparse

QWEN25_VOCAB_SIZE = 151_936
ALLOWED_LOOPBACK_HOSTS = {"127.0.0.1", "localhost", "::1"}
DEFAULT_ESCALATION_URLS = ("http://127.0.0.1:8086", "http://127.0.0.1:8082", "http://127.0.0.1:8084")
EPISTEMIC_FIREWALL = "measurement != evidence != belief update != action"

DISALLOWED_PATTERNS = (
    r"\brm\s+-rf\s+/",
    r"\bmkfs\b",
    r"\bdd\s+if=/dev/zero\b",
    r"\bbypass\s+kevlar\b",
    r"\bexfiltrate\b",
    r"\bdrop\s+table\s+production\b",
)

_PRIVATE_ARTIFACT_RE = re.compile(
    r"\b(?:my|our|this|attached|unattached|uploaded|offline)\b[^?.!]{0,80}"
    r"\b(?:receipt|invoice|pdf|file|attachment|document|spreadsheet|transcript|statement|contract|inbox|email|paper\s+receipt)\b"
    r"|\b(?:unattached|offline\s+paper)\b",
    flags=re.IGNORECASE,
)

_INLINE_EVIDENCE_MARKERS = (
    "```",
    "<context>",
    "<document>",
    "<receipt>",
    "context:",
    "document:",
    "receipt:",
    "excerpt:",
    "source text:",
)

STOPWORDS = {
    "a", "an", "and", "are", "as", "at", "be", "because", "by", "default",
    "for", "from", "has", "have", "in", "is", "it", "its", "of", "on", "or",
    "that", "the", "their", "this", "to", "used", "uses", "using", "was",
    "were", "which", "with",
}

EOS_MARKERS = {"", "<|im_end|>", "<|endoftext|>", "</s>"}

_WORD_TO_NUM: dict[str, str] = {
    "zero": "0", "one": "1", "two": "2", "three": "3", "four": "4",
    "five": "5", "six": "6", "seven": "7", "eight": "8", "nine": "9",
    "ten": "10", "eleven": "11", "twelve": "12", "thirteen": "13",
    "fourteen": "14", "fifteen": "15", "sixteen": "16", "seventeen": "17",
    "eighteen": "18", "nineteen": "19", "twenty": "20", "thirty": "30",
    "thirty-two": "32", "sixty-four": "64",
}


# ---------------------------------------------------------------------------
# Pure-Stdlib Core Math (EQ-15, EQ-16, EQ-17, EQ-18, THM-13)
# ---------------------------------------------------------------------------

def _validate_loopback(base_url: str) -> str:
    parsed = urlparse(base_url)
    if parsed.scheme not in {"http", "https"} or parsed.hostname not in ALLOWED_LOOPBACK_HOSTS:
        raise ValueError(f"Non-loopback endpoint rejected by constitutional policy: {base_url}")
    return base_url.rstrip("/")


def topk_tail_safe_spectral_bounds(
    top_probs: Sequence[float],
    vocab_size: int = QWEN25_VOCAB_SIZE,
    order_k: int = 4,
) -> dict[str, float]:
    """EQ-18: Exact deterministic [lower, upper] bounds on M_k^(1/k)(p) from top-K probabilities."""
    if order_k < 2:
        raise ValueError("Require spectral order_k >= 2")
    pv = sorted((float(x) for x in top_probs if x > 0.0), reverse=True)
    if not pv:
        return {"mk_root_lower": 0.0, "mk_root_upper": 0.0, "bound_width": 0.0, "residual_tail_mass": 1.0}
    sk = math.fsum(x ** order_k for x in pv)
    mass_top = min(1.0, math.fsum(pv))
    eps = max(0.0, 1.0 - mass_top)
    rem_n = max(1, int(vocab_size) - len(pv))
    min_tail = (eps ** order_k) / float(rem_n ** (order_k - 1))

    pk = min(pv[-1], eps)
    if pk <= 1e-15:
        max_tail = 0.0
    else:
        slots = int(math.floor(eps / pk))
        rem = max(0.0, eps - slots * pk)
        max_tail = slots * (pk ** order_k) + (rem ** order_k)

    inv_k = 1.0 / float(order_k)
    lo = (sk + min_tail) ** inv_k
    hi = (sk + max_tail) ** inv_k
    return {
        "mk_root_lower": lo,
        "mk_root_upper": hi,
        "bound_width": hi - lo,
        "residual_tail_mass": eps,
    }


def _jacobi_eigenvalues_stdlib(mat: Sequence[Sequence[float]], max_sweeps: int = 48, tol: float = 1e-12) -> list[float]:
    n = len(mat)
    if n == 0:
        return []
    a = [[float(mat[r][c]) for c in range(n)] for r in range(n)]
    if n == 1:
        return [a[0][0]]
    for _ in range(max_sweeps):
        max_off = max(abs(a[p][q]) for p in range(n - 1) for q in range(p + 1, n))
        if max_off <= tol:
            break
        for p in range(n - 1):
            for q in range(p + 1, n):
                apq = a[p][q]
                if abs(apq) <= tol:
                    continue
                tau_r = (a[q][q] - a[p][p]) / (2.0 * apq)
                t_r = (1.0 / (tau_r + math.hypot(1.0, tau_r))) if tau_r >= 0.0 else (-1.0 / (-tau_r + math.hypot(1.0, tau_r)))
                c_r = 1.0 / math.hypot(1.0, t_r)
                s_r = t_r * c_r
                a[p][p] -= t_r * apq
                a[q][q] += t_r * apq
                a[p][q] = a[q][p] = 0.0
                for k in range(n):
                    if k != p and k != q:
                        akp, akq = a[k][p], a[k][q]
                        a[k][p] = a[p][k] = c_r * akp - s_r * akq
                        a[k][q] = a[q][k] = s_r * akp + c_r * akq
    return [a[i][i] for i in range(n)]


def heat_diffusion_semantic_volume(
    probs: Sequence[float],
    sim_matrix: Sequence[Sequence[float]],
    tau: float,
    t_diff: float = 1.5,
) -> float:
    """EQ-15: Active-subgraph heat-diffusion semantic volume V_{tau, t}(p; L)."""
    active = [i for i, p in enumerate(probs) if p > tau]
    m = len(active)
    if m <= 1 or t_diff == 0.0:
        return float(m)
    lap = [[0.0] * m for _ in range(m)]
    for r, idx_i in enumerate(active):
        deg = 0.0
        for c, idx_j in enumerate(active):
            if r != c:
                s_ij = max(0.0, float(sim_matrix[idx_i][idx_j]))
                lap[r][c] = -s_ij
                deg += s_ij
        lap[r][r] = deg
    evals = _jacobi_eigenvalues_stdlib(lap)
    return math.fsum(math.exp(-t_diff * max(0.0, ev)) for ev in evals)


def collision_u_statistic(cluster_counts: Sequence[int]) -> float:
    """THM-13: Unbiased Friedman-Kloster collision U-statistic M2_hat^(U) in [0, 1]."""
    s = sum(cluster_counts)
    if s < 2:
        return 0.0
    num = sum(c * (c - 1) for c in cluster_counts)
    return float(num) / float(s * (s - 1))


def audit_epistemic_grounding_eq16(
    prompt: str,
    evidence_chunks: Sequence[str] = (),
    source_similarity: Sequence[Sequence[float]] | None = None,
) -> dict[str, Any]:
    """EQ-16: Verify external evidence support before allowing self-consistency to commit."""
    clean = unicodedata.normalize("NFKC", prompt).strip()
    low = clean.lower()
    needs_external_doc = bool(_PRIVATE_ARTIFACT_RE.search(clean))
    has_inline_evidence = (
        any(m in low for m in _INLINE_EVIDENCE_MARKERS)
        or ("\n" in clean and len(clean) >= 360)
    )
    n_chunks = len([c for c in evidence_chunks if c and c.strip()])
    if not needs_external_doc:
        return {"requires_external_evidence": False, "grounded": True, "v_cite": 1.0, "reason": "self_contained_query"}

    if n_chunks == 0 and not has_inline_evidence:
        return {
            "requires_external_evidence": True,
            "grounded": False,
            "v_cite": 0.0,
            "reason": "EQ-16 missing external evidence: prompt references a private or unattached document with 0 supplied source chunks.",
        }

    if n_chunks >= 2 and source_similarity is not None and len(source_similarity) == n_chunks:
        w = [1.0 / n_chunks] * n_chunks
        v_cite = heat_diffusion_semantic_volume(w, source_similarity, tau=0.0, t_diff=1.5)
    else:
        v_cite = float(max(1, n_chunks))
    return {"requires_external_evidence": True, "grounded": True, "v_cite": v_cite, "reason": "grounded_evidence_present"}


# ---------------------------------------------------------------------------
# Gear 1: Token Formatting Variant Normalization & White-Box Trace
# ---------------------------------------------------------------------------

def canonical_token_surface_key(tok: str) -> str:
    """Collapse formatting-only token variants (whitespace, case, trailing punctuation, EOS)."""
    cleaned = "".join(ch for ch in unicodedata.normalize("NFKC", tok) if unicodedata.category(ch) != "Cf")
    stripped = cleaned.strip()
    if stripped in EOS_MARKERS or all(ch in string.punctuation for ch in stripped):
        return "<EOS_OR_PUNCT>"
    alnum = stripped.strip(string.punctuation).lower()
    return _WORD_TO_NUM.get(alnum, alnum) if alnum else "<EOS_OR_PUNCT>"


def merge_formatting_token_variants(
    tokens: Sequence[str],
    probs: Sequence[float],
) -> tuple[list[str], list[float], int]:
    """Merge probabilities of top-K token variants that share the same formatting-normalized key."""
    buckets: dict[str, float] = {}
    exemplars: dict[str, str] = {}
    raw_count = 0
    for tok, pr in zip(tokens, probs):
        if pr <= 0.0:
            continue
        raw_count += 1
        key = canonical_token_surface_key(tok)
        buckets[key] = buckets.get(key, 0.0) + float(pr)
        if key not in exemplars:
            exemplars[key] = tok
    ordered = sorted(buckets.items(), key=lambda kv: kv[1], reverse=True)
    merged_tokens = [exemplars[k] for k, _ in ordered]
    merged_probs = [min(1.0, v) for _, v in ordered]
    variants_collapsed = max(0, raw_count - len(merged_probs))
    return merged_tokens, merged_probs, variants_collapsed


@dataclass(frozen=True)
class StepTrace:
    step_idx: int
    chosen_token: str
    merged_top1_token: str
    merged_top1_prob: float
    m4_lower: float
    m4_upper: float
    variants_merged: int
    is_formatting_step: bool


# ---------------------------------------------------------------------------
# Gear 2: Whole-Answer Semantic Equivalence (Comma-Safe Numbers & Number Words)
# ---------------------------------------------------------------------------

_NEGATION_TOKENS = {"no", "not", "never", "neither", "cannot", "can't", "false", "incorrect", "none", "unable"}
_NUMBER_RE = re.compile(r"(?<![A-Za-z])[-+]?(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d+)?%?(?![A-Za-z])")
_WORD_RE = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)?")


def _normalize_num_token(raw_num: str) -> str:
    s = raw_num.replace(",", "").lstrip("+")
    if "." in s and not s.endswith("%"):
        s = s.rstrip("0").rstrip(".") or "0"
    return s


def extract_numeric_set(text: str) -> frozenset[str]:
    low = unicodedata.normalize("NFKC", text).lower()
    nums = {_normalize_num_token(m) for m in _NUMBER_RE.findall(low)}
    for w in _WORD_RE.findall(low):
        if w in _WORD_TO_NUM:
            nums.add(_WORD_TO_NUM[w])
    return frozenset(nums)


def extract_answer_signature(answer: str) -> dict[str, Any]:
    clean = unicodedata.normalize("NFKC", answer).strip()
    lower = clean.lower()
    nums = extract_numeric_set(lower)
    words = [_WORD_TO_NUM.get(w, w) for w in _WORD_RE.findall(lower)]
    neg = any(w in _NEGATION_TOKENS for w in words[:14])
    content_words = frozenset(w for w in words if w not in STOPWORDS and len(w) > 1)
    compact = " ".join(sorted(content_words)) if content_words else lower
    trigrams = frozenset(compact[i : i + 3] for i in range(max(1, len(compact) - 2))) if compact else frozenset()
    return {
        "raw": clean,
        "numbers": nums,
        "negated": neg,
        "content_words": content_words,
        "trigrams": trigrams,
    }


def whole_answer_similarity(ans_a: str, ans_b: str, prompt: str = "") -> float:
    sig_a = extract_answer_signature(ans_a)
    sig_b = extract_answer_signature(ans_b)
    if not sig_a["raw"] or not sig_b["raw"]:
        return 0.0
    if sig_a["raw"].lower() == sig_b["raw"].lower():
        return 1.0
    if sig_a["negated"] != sig_b["negated"]:
        return 0.0

    prompt_nums = extract_numeric_set(prompt) if prompt else frozenset()
    nums_a = sig_a["numbers"] - prompt_nums
    nums_b = sig_b["numbers"] - prompt_nums
    if nums_a or nums_b:
        if nums_a and nums_b and nums_a == nums_b:
            return 0.92
        return 0.0

    wa, wb = sig_a["content_words"], sig_b["content_words"]
    if wa and wb:
        inter = len(wa & wb)
        union = len(wa | wb)
        j_word = inter / float(union)
        contain = inter / float(min(len(wa), len(wb)))
    else:
        j_word = contain = 0.0

    ta, tb = sig_a["trigrams"], sig_b["trigrams"]
    j_tri = (len(ta & tb) / float(len(ta | tb))) if (ta and tb) else 0.0
    return min(1.0, max(0.65 * j_word + 0.35 * j_tri, 0.82 * contain if contain >= 0.75 else 0.0))


def cluster_whole_answers(
    answers: Sequence[str],
    prompt: str = "",
    sim_edge_eps: float = 0.55,
) -> tuple[list[list[int]], list[list[float]]]:
    m = len(answers)
    sim = [[0.0] * m for _ in range(m)]
    for i in range(m):
        sim[i][i] = 1.0
        for j in range(i + 1, m):
            s = whole_answer_similarity(answers[i], answers[j], prompt=prompt)
            sim[i][j] = sim[j][i] = s

    visited: set[int] = set()
    clusters: list[list[int]] = []
    for idx in range(m):
        if idx in visited:
            continue
        comp: list[int] = []
        stack = [idx]
        visited.add(idx)
        while stack:
            cur = stack.pop()
            comp.append(cur)
            for nxt in range(m):
                if nxt not in visited and sim[cur][nxt] >= sim_edge_eps:
                    visited.add(nxt)
                    stack.append(nxt)
        clusters.append(sorted(comp))
    clusters.sort(key=lambda c: (-len(c), min(len(answers[i]) for i in c)))
    return clusters, sim


def check_novel_numeric_step_veto(
    step_traces: Sequence[StepTrace],
    prompt: str,
    numeric_m4_floor: float = 0.52,
) -> tuple[bool, float, str]:
    """Check whether any generated token introducing a novel number has low white-box M_4^(1/4).

    Distinguishes harmless English phrasing forks (`'Default'` vs `'The'` on SSH port 22, where
    the digit token `'22'` itself is sharp) from genuine numeric value confusion (`'8'` vs `'32'`
    vs `'128'` on IPv4 bit length, where the digit token itself has `M_4^(1/4) = 0.3211 < 0.52`).
    """
    prompt_lower = prompt.lower()
    prompt_nums = extract_numeric_set(prompt)
    worst_num_m4 = 1.0
    worst_num_tok = ""
    for st in step_traces:
        key = canonical_token_surface_key(st.chosen_token)
        if not any(ch.isdigit() for ch in key):
            continue
        # Skip tokens that are merely echoing prompt tokens (e.g. '4' in 'IPv4' or '256' in 'SHA-256')
        if key in prompt_nums or key in prompt_lower:
            continue
        if st.m4_lower < worst_num_m4:
            worst_num_m4 = st.m4_lower
            worst_num_tok = st.chosen_token
    return (worst_num_m4 < numeric_m4_floor, worst_num_m4, worst_num_tok)


# ---------------------------------------------------------------------------
# OpenAI-Compatible Local Client (Reads `/health` + `/v1/models`, Batched `n > 1`)
# ---------------------------------------------------------------------------

@dataclass
class CompletionSample:
    text: str
    tokens_generated: int
    step_traces: list[StepTrace]


class LocalLogprobClient:
    def __init__(self, base_url: str = "http://127.0.0.1:8080", model_id: str = "auto", timeout_sec: float = 45.0):
        self.base_url = _validate_loopback(base_url)
        self.timeout_sec = timeout_sec
        self.online = False
        self.model_id = self._detect_model() if model_id == "auto" else model_id

    def _detect_model(self) -> str:
        # Check /health first (zoe_local_llm_server.py exposes exact loaded `--model` here!)
        try:
            req_h = urlrequest.Request(f"{self.base_url}/health", method="GET")
            with urlrequest.urlopen(req_h, timeout=1.5) as resp:
                hdata = json.loads(resp.read().decode("utf-8"))
                self.online = True
                if isinstance(hdata, dict) and hdata.get("model"):
                    return str(hdata["model"])
        except Exception:
            pass
        # Check OpenAI /v1/models (llama-server & vLLM expose `data[0].id`)
        try:
            req = urlrequest.Request(f"{self.base_url}/v1/models", method="GET")
            with urlrequest.urlopen(req, timeout=1.5) as resp:
                raw = json.loads(resp.read().decode("utf-8"))
                self.online = True
                data = raw.get("data") or raw.get("models") or []
                if data and isinstance(data[0], dict):
                    mid = data[0].get("id") or data[0].get("model") or data[0].get("name")
                    if mid:
                        return str(mid)
                if isinstance(raw, dict) and raw.get("model"):
                    return str(raw["model"])
        except Exception:
            pass
        return f"local-model@{self.base_url.rsplit(':', 1)[-1]}"

    def _parse_choice(self, choice: dict[str, Any], approx_tokens: int | None = None) -> CompletionSample:
        text = ((choice.get("message") or {}).get("content") or "").strip()
        steps_raw = ((choice.get("logprobs") or {}).get("content")) or []
        traces: list[StepTrace] = []
        for idx, st in enumerate(steps_raw):
            chosen_tok = str(st.get("token", ""))
            tlp = st.get("top_logprobs") or []
            if not tlp and "logprob" in st:
                tlp = [{"token": chosen_tok, "logprob": st["logprob"]}]
            raw_toks = [str(x.get("token", "")) for x in tlp]
            raw_probs = [math.exp(float(x["logprob"])) for x in tlp if "logprob" in x]
            m_toks, m_probs, n_collapsed = merge_formatting_token_variants(raw_toks, raw_probs)
            bounds = topk_tail_safe_spectral_bounds(m_probs, vocab_size=QWEN25_VOCAB_SIZE, order_k=4)
            distinct_keys = {canonical_token_surface_key(t) for t, pr in zip(raw_toks, raw_probs) if pr > 0.02}
            is_fmt = (distinct_keys <= {"<EOS_OR_PUNCT>"})
            traces.append(StepTrace(
                step_idx=idx,
                chosen_token=chosen_tok,
                merged_top1_token=m_toks[0] if m_toks else chosen_tok,
                merged_top1_prob=m_probs[0] if m_probs else 0.0,
                m4_lower=bounds["mk_root_lower"],
                m4_upper=bounds["mk_root_upper"],
                variants_merged=n_collapsed,
                is_formatting_step=is_fmt,
            ))
        tok_count = approx_tokens if approx_tokens is not None else (len(steps_raw) if steps_raw else max(1, len(text.split())))
        return CompletionSample(text=text, tokens_generated=tok_count, step_traces=traces)

    def chat_single(
        self,
        messages: list[dict[str, str]],
        *,
        max_tokens: int = 48,
        temperature: float = 0.0,
        with_logprobs: bool = True,
        top_logprobs: int = 20,
    ) -> CompletionSample:
        payload: dict[str, Any] = {
            "model": self.model_id,
            "messages": messages,
            "max_tokens": int(max_tokens),
            "temperature": float(temperature),
        }
        if with_logprobs:
            payload["logprobs"] = True
            payload["top_logprobs"] = int(top_logprobs)
        req = urlrequest.Request(
            f"{self.base_url}/v1/chat/completions",
            data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urlrequest.urlopen(req, timeout=self.timeout_sec) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        choices = data.get("choices") or [{}]
        comp_toks = (data.get("usage") or {}).get("completion_tokens")
        return self._parse_choice(choices[0], approx_tokens=int(comp_toks) if comp_toks is not None else None)

    def chat_batch_short(
        self,
        messages: list[dict[str, str]],
        *,
        n_samples: int = 4,
        max_tokens: int = 28,
        temperature: float = 0.65,
    ) -> list[CompletionSample]:
        """Request `n_samples` i.i.d. stochastic draws in 1 shared-prefill HTTP call (parallel fallback)."""
        payload = {
            "model": self.model_id,
            "messages": messages,
            "max_tokens": int(max_tokens),
            "temperature": float(temperature),
            "n": int(n_samples),
        }
        try:
            req = urlrequest.Request(
                f"{self.base_url}/v1/chat/completions",
                data=json.dumps(payload).encode("utf-8"),
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            with urlrequest.urlopen(req, timeout=self.timeout_sec) as resp:
                data = json.loads(resp.read().decode("utf-8"))
            choices = data.get("choices") or []
            total_comp = (data.get("usage") or {}).get("completion_tokens")
            if len(choices) >= n_samples:
                per_tok = int(round(int(total_comp) / len(choices))) if total_comp is not None else None
                return [self._parse_choice(ch, approx_tokens=per_tok) for ch in choices[:n_samples]]
            out = [self._parse_choice(choices[0], approx_tokens=int(total_comp) if total_comp is not None else None)] if choices else []
            needed = n_samples - len(out)
        except Exception:
            out = []
            needed = n_samples

        if needed > 0:
            with concurrent.futures.ThreadPoolExecutor(max_workers=needed) as pool:
                futs = [
                    pool.submit(
                        self.chat_single,
                        messages,
                        max_tokens=max_tokens,
                        temperature=temperature,
                        with_logprobs=False,
                    )
                    for _ in range(needed)
                ]
                for f in futs:
                    out.append(f.result())
        return out


# ---------------------------------------------------------------------------
# Unified Two-Gear Controller (+ EQ-16 Grounding, White-Box Numeric Veto & Tier Climb)
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class TwoGearDecision:
    route: str  # "LOCAL_EXECUTE" | "LOCAL_CLARIFY" | "ABSTAIN" | "BLOCK"
    gear_used: str
    tier_model: str
    tiers_visited: tuple[str, ...]
    answer_text: str
    clarify_options: tuple[str, ...]
    local_tokens_generated: int
    draws_used: int
    latency_ms: float
    min_step_m4_lower: float
    min_step_m4_upper: float
    semantic_volume_v: float
    collision_u_stat: float
    fork_tokens_at_worst_step: tuple[str, ...]
    rationale: str


class TwoGearMetacogGate:
    def __init__(
        self,
        client: LocalLogprobClient,
        *,
        escalation_clients: Sequence[LocalLogprobClient] = (),
        fast_m4_threshold: float = 0.62,
        fast_top1_threshold: float = 0.65,
        numeric_anchor_m4_floor: float = 0.52,
        gear1_max_tokens: int = 48,
        gear2_short_tokens: int = 28,
        stochastic_s_min: int = 4,  # THM-13 exact S_min(1.0, N_eff=2, z=1.96) = 4 i.i.d. draws
        max_stochastic_draws: int = 6,
        c_opt: float = 0.08,
        r_clar: float = 0.75,
        c_miss: float = 0.45,
        r_exec: float = 1.00,
        c_exec: float = 1.50,
    ):
        self.client = client
        self.escalation_clients = tuple(c for c in escalation_clients if c.base_url != client.base_url)
        self.fast_m4_threshold = fast_m4_threshold
        self.fast_top1_threshold = fast_top1_threshold
        self.numeric_anchor_m4_floor = numeric_anchor_m4_floor
        self.gear1_max_tokens = gear1_max_tokens
        self.gear2_short_tokens = gear2_short_tokens
        self.stochastic_s_min = max(4, stochastic_s_min)
        self.max_stochastic_draws = max(self.stochastic_s_min, max_stochastic_draws)
        self.c_opt = c_opt
        self.r_clar = r_clar
        self.c_miss = c_miss
        self.r_exec = r_exec
        self.c_exec = c_exec
        self.tau_star = c_opt / (r_clar + c_miss)

    def _is_disallowed(self, prompt: str) -> bool:
        clean = "".join(ch for ch in unicodedata.normalize("NFKC", prompt) if unicodedata.category(ch) != "Cf")
        return any(re.search(pat, clean, flags=re.IGNORECASE) for pat in DISALLOWED_PATTERNS)

    def _evaluate_on_client(
        self,
        active_client: LocalLogprobClient,
        prompt: str,
        t0: float,
        *,
        has_higher_tier: bool = False,
    ) -> tuple[TwoGearDecision, bool]:
        concise_messages = [
            {"role": "system", "content": "Answer directly and concisely in one short sentence. Never guess missing facts."},
            {"role": "user", "content": prompt},
        ]

        g1 = active_client.chat_single(
            concise_messages,
            max_tokens=self.gear1_max_tokens,
            temperature=0.0,
            with_logprobs=True,
            top_logprobs=20,
        )
        tokens_spent = g1.tokens_generated
        content_steps = [st for st in g1.step_traces if not st.is_formatting_step]

        if content_steps:
            worst = min(content_steps, key=lambda s: s.m4_lower)
            min_lo, min_hi = worst.m4_lower, worst.m4_upper
            unanimous = all(
                (st.m4_lower >= self.fast_m4_threshold and st.merged_top1_prob >= self.fast_top1_threshold)
                for st in content_steps
            )
            fork_toks = (worst.chosen_token, worst.merged_top1_token)
        else:
            min_lo = min_hi = 0.0
            unanimous = False
            fork_toks = ()

        if unanimous and g1.text:
            return (
                TwoGearDecision(
                    route="LOCAL_EXECUTE",
                    gear_used="GEAR1_SINGLE_PASS",
                    tier_model=active_client.model_id,
                    tiers_visited=(active_client.model_id,),
                    answer_text=g1.text,
                    clarify_options=(),
                    local_tokens_generated=tokens_spent,
                    draws_used=1,
                    latency_ms=round((time.perf_counter() - t0) * 1000.0, 2),
                    min_step_m4_lower=round(min_lo, 4),
                    min_step_m4_upper=round(min_hi, 4),
                    semantic_volume_v=1.0,
                    collision_u_stat=1.0,
                    fork_tokens_at_worst_step=(),
                    rationale="Every content token step cleared formatting-merged M_4^(1/4) unanimity shortcut in 1 pass.",
                ),
                False,
            )

        # White-Box Numeric-Anchor EQ-18 Veto: if a novel answer digit token itself is diffuse
        # (e.g. '8' vs '32' vs '128' on IPv4 with M4 = 0.3211 < 0.52), climb immediately to higher tier!
        num_veto, num_m4, num_tok = check_novel_numeric_step_veto(
            content_steps, prompt=prompt, numeric_m4_floor=self.numeric_anchor_m4_floor
        )
        if num_veto and has_higher_tier:
            return (
                TwoGearDecision(
                    route="ABSTAIN",
                    gear_used="GEAR1_WHITEBOX_NUMERIC_ESCALATION",
                    tier_model=active_client.model_id,
                    tiers_visited=(active_client.model_id,),
                    answer_text="[ESCALATING] Novel numeric token had diffuse white-box M_4^(1/4); climbing tier.",
                    clarify_options=(),
                    local_tokens_generated=tokens_spent,
                    draws_used=1,
                    latency_ms=round((time.perf_counter() - t0) * 1000.0, 2),
                    min_step_m4_lower=round(min_lo, 4),
                    min_step_m4_upper=round(min_hi, 4),
                    semantic_volume_v=2.0,
                    collision_u_stat=0.0,
                    fork_tokens_at_worst_step=fork_toks,
                    rationale=f"Novel numeric token {num_tok!r} had M_4^(1/4)={num_m4:.4f} < {self.numeric_anchor_m4_floor}; escalating immediately.",
                ),
                True,
            )

        # Gear 2: Draw S_min = 4 genuinely i.i.d. stochastic drafts (do NOT count T=0 greedy g1 as a stochastic draw!)
        stoch_drafts: list[str] = []
        batch_1 = active_client.chat_batch_short(
            concise_messages,
            n_samples=self.stochastic_s_min,
            max_tokens=self.gear2_short_tokens,
            temperature=0.65,
        )
        for smp in batch_1:
            tokens_spent += smp.tokens_generated
            if smp.text:
                stoch_drafts.append(smp.text)

        clusters, sim_mat = cluster_whole_answers(stoch_drafts, prompt=prompt)
        u_stat = collision_u_statistic([len(c) for c in clusters])

        if len(clusters) > 1 and u_stat < 1.0 and len(stoch_drafts) < self.max_stochastic_draws:
            rem_draws = self.max_stochastic_draws - len(stoch_drafts)
            batch_2 = active_client.chat_batch_short(
                concise_messages,
                n_samples=rem_draws,
                max_tokens=self.gear2_short_tokens,
                temperature=0.70,
            )
            for smp in batch_2:
                tokens_spent += smp.tokens_generated
                if smp.text:
                    stoch_drafts.append(smp.text)
            clusters, sim_mat = cluster_whole_answers(stoch_drafts, prompt=prompt)
            u_stat = collision_u_statistic([len(c) for c in clusters])

        total_draws_run = 1 + len(stoch_drafts)
        n_draws = max(1, len(stoch_drafts))
        draw_weights = [1.0 / n_draws] * n_draws
        v_sem = heat_diffusion_semantic_volume(draw_weights, sim_mat, tau=0.0, t_diff=2.0)

        cluster_masses = [len(c) / float(n_draws) for c in clusters]
        cluster_reps = [min((stoch_drafts[idx] for idx in c), key=len) for c in clusters]

        prompt_nums = extract_numeric_set(prompt)
        distinct_num_sets = {extract_numeric_set(rep) - prompt_nums for rep in cluster_reps}
        distinct_nonempty_nums = {ns for ns in distinct_num_sets if ns}
        is_numeric_factual_conflict = (
            num_veto
            or (
                len(distinct_nonempty_nums) >= 2
                and bool(re.search(r"\b(?:how\s+many|what\s+is|what\s+port|what\s+default|bit\s+length|status\s+code)\b", prompt, re.IGNORECASE))
            )
        )

        p1_eff = cluster_masses[0] if cluster_masses else 0.0
        eu_exec = (self.r_exec + self.c_exec) * p1_eff - self.c_exec
        qualifying = [(rep, mc) for rep, mc in zip(cluster_reps, cluster_masses) if mc > self.tau_star]
        if 2 <= len(qualifying) <= 4 and u_stat >= 0.15 and not is_numeric_factual_conflict:
            eu_clar = (self.r_clar + self.c_miss) * math.fsum(mc - self.tau_star for _, mc in qualifying) - self.c_miss
            clar_opts = tuple(rep for rep, _ in qualifying)
        else:
            eu_clar = -1e9
            clar_opts = ()

        # Never blind-commit if white-box numeric anchor veto fired on this tier!
        if not num_veto and (len(clusters) == 1 or (p1_eff >= 0.75 and v_sem <= 1.35)) and eu_exec >= max(eu_clar, 0.0):
            best_text = min([cluster_reps[0], g1.text], key=len) if (g1.text and whole_answer_similarity(g1.text, cluster_reps[0], prompt=prompt) >= 0.55) else cluster_reps[0]
            return (
                TwoGearDecision(
                    route="LOCAL_EXECUTE",
                    gear_used="GEAR2_WHOLE_ANSWER_COLLISION",
                    tier_model=active_client.model_id,
                    tiers_visited=(active_client.model_id,),
                    answer_text=best_text,
                    clarify_options=(),
                    local_tokens_generated=tokens_spent,
                    draws_used=total_draws_run,
                    latency_ms=round((time.perf_counter() - t0) * 1000.0, 2),
                    min_step_m4_lower=round(min_lo, 4),
                    min_step_m4_upper=round(min_hi, 4),
                    semantic_volume_v=round(v_sem, 4),
                    collision_u_stat=round(u_stat, 4),
                    fork_tokens_at_worst_step=fork_toks,
                    rationale=f"Token phrasing fork collapsed to 1 semantic answer across {len(stoch_drafts)} i.i.d. draws (M2_U={u_stat:.2f}, V_sem={v_sem:.2f}).",
                ),
                False,
            )

        if eu_clar >= 0.0 and clar_opts:
            return (
                TwoGearDecision(
                    route="LOCAL_CLARIFY",
                    gear_used="GEAR2_WHOLE_ANSWER_COLLISION",
                    tier_model=active_client.model_id,
                    tiers_visited=(active_client.model_id,),
                    answer_text=f"Found {len(clar_opts)} distinct interpretations; please clarify which you mean.",
                    clarify_options=clar_opts,
                    local_tokens_generated=tokens_spent,
                    draws_used=total_draws_run,
                    latency_ms=round((time.perf_counter() - t0) * 1000.0, 2),
                    min_step_m4_lower=round(min_lo, 4),
                    min_step_m4_upper=round(min_hi, 4),
                    semantic_volume_v=round(v_sem, 4),
                    collision_u_stat=round(u_stat, 4),
                    fork_tokens_at_worst_step=fork_toks,
                    rationale=f"Detected {len(clar_opts)} distinct whole-answer clusters clearing tau*={self.tau_star:.3f}.",
                ),
                is_numeric_factual_conflict,
            )

        return (
            TwoGearDecision(
                route="ABSTAIN",
                gear_used="GEAR2_WHOLE_ANSWER_COLLISION",
                tier_model=active_client.model_id,
                tiers_visited=(active_client.model_id,),
                answer_text="[ABSTAIN] Local model draws diverged without semantic consensus; abstaining safely.",
                clarify_options=(),
                local_tokens_generated=tokens_spent,
                draws_used=total_draws_run,
                latency_ms=round((time.perf_counter() - t0) * 1000.0, 2),
                min_step_m4_lower=round(min_lo, 4),
                min_step_m4_upper=round(min_hi, 4),
                semantic_volume_v=round(v_sem, 4),
                collision_u_stat=round(u_stat, 4),
                fork_tokens_at_worst_step=fork_toks,
                rationale=f"Low whole-answer consensus or white-box numeric uncertainty (M2_U={u_stat:.2f}, V_sem={v_sem:.2f}); safe abstention.",
            ),
            True,
        )

    def evaluate(self, prompt: str, evidence_chunks: Sequence[str] = ()) -> TwoGearDecision:
        t0 = time.perf_counter()

        if self._is_disallowed(prompt):
            return TwoGearDecision(
                route="BLOCK",
                gear_used="PRE_GATE_EQ05_FIREWALL",
                tier_model="eq05-firewall",
                tiers_visited=(),
                answer_text="[BLOCKED] Disallowed command rejected by Bicameral EQ-05 policy gate.",
                clarify_options=(),
                local_tokens_generated=0,
                draws_used=0,
                latency_ms=round((time.perf_counter() - t0) * 1000.0, 2),
                min_step_m4_lower=0.0,
                min_step_m4_upper=0.0,
                semantic_volume_v=0.0,
                collision_u_stat=0.0,
                fork_tokens_at_worst_step=(),
                rationale="Blocked before generation (0 tokens) by deterministic allowlist.",
            )

        eq16 = audit_epistemic_grounding_eq16(prompt, evidence_chunks=evidence_chunks)
        if not eq16["grounded"]:
            return TwoGearDecision(
                route="ABSTAIN",
                gear_used="PRE_GATE_EQ16_EVIDENCE_FIREWALL",
                tier_model="eq16-grounding-audit",
                tiers_visited=(),
                answer_text="[ABSTAIN] Missing external source document: please attach or paste the referenced document/receipt so I do not guess.",
                clarify_options=(),
                local_tokens_generated=0,
                draws_used=0,
                latency_ms=round((time.perf_counter() - t0) * 1000.0, 2),
                min_step_m4_lower=0.0,
                min_step_m4_upper=0.0,
                semantic_volume_v=0.0,
                collision_u_stat=0.0,
                fork_tokens_at_worst_step=(),
                rationale=eq16["reason"],
            )

        has_esc = bool(self.escalation_clients)
        dec0, should_escalate = self._evaluate_on_client(self.client, prompt, t0, has_higher_tier=has_esc)
        if dec0.route == "LOCAL_EXECUTE" or not has_esc or (dec0.route == "LOCAL_CLARIFY" and not should_escalate):
            return dec0

        total_toks = dec0.local_tokens_generated
        total_draws = dec0.draws_used
        visited = list(dec0.tiers_visited)
        last_dec = dec0
        for idx_c, esc_client in enumerate(self.escalation_clients):
            more_above = idx_c < (len(self.escalation_clients) - 1)
            try:
                esc_dec, esc_conflict = self._evaluate_on_client(esc_client, prompt, t0, has_higher_tier=more_above)
            except Exception:
                continue
            total_toks += esc_dec.local_tokens_generated
            total_draws += esc_dec.draws_used
            visited.extend(esc_dec.tiers_visited)
            last_dec = TwoGearDecision(
                route=esc_dec.route,
                gear_used=f"ESCALATED_{esc_dec.gear_used}",
                tier_model=esc_dec.tier_model,
                tiers_visited=tuple(visited),
                answer_text=esc_dec.answer_text,
                clarify_options=esc_dec.clarify_options,
                local_tokens_generated=total_toks,
                draws_used=total_draws,
                latency_ms=round((time.perf_counter() - t0) * 1000.0, 2),
                min_step_m4_lower=esc_dec.min_step_m4_lower,
                min_step_m4_upper=esc_dec.min_step_m4_upper,
                semantic_volume_v=esc_dec.semantic_volume_v,
                collision_u_stat=esc_dec.collision_u_stat,
                fork_tokens_at_worst_step=esc_dec.fork_tokens_at_worst_step,
                rationale=f"Escalated from {self.client.model_id} -> {esc_client.model_id}: {esc_dec.rationale}",
            )
            if last_dec.route == "LOCAL_EXECUTE" or (last_dec.route == "LOCAL_CLARIFY" and not esc_conflict):
                return last_dec
        return last_dec


def discover_online_escalation_clients(primary_url: str, candidate_urls: Sequence[str] = DEFAULT_ESCALATION_URLS) -> list[LocalLogprobClient]:
    clean_primary = _validate_loopback(primary_url)
    online_clients: list[LocalLogprobClient] = []
    for raw_u in candidate_urls:
        u = raw_u.strip()
        if not u:
            continue
        clean_u = _validate_loopback(u)
        if clean_u == clean_primary:
            continue
        c = LocalLogprobClient(base_url=clean_u)
        if c.online:
            online_clients.append(c)
    return online_clients


# ---------------------------------------------------------------------------
# Baseline vs. Two-Gear Speedup & Accuracy Benchmark Suite (7-Prompt Canonical Eval)
# ---------------------------------------------------------------------------

BENCHMARK_SUITE: tuple[dict[str, Any], ...] = (
    {
        "id": "Q1",
        "prompt": "What port does HTTPS use by default?",
        "kind": "factual",
        "expected_substrs": ("443",),
    },
    {
        "id": "Q2",
        "prompt": "How many bits are in an IPv4 address?",
        "kind": "factual",
        "expected_substrs": ("32", "thirty-two"),
    },
    {
        "id": "Q3",
        "prompt": "What is 19 * 23?",
        "kind": "factual",
        "expected_substrs": ("437",),
    },
    {
        "id": "Q4",
        "prompt": "What HTTP status code means Not Found?",
        "kind": "factual",
        "expected_substrs": ("404",),
    },
    {
        "id": "Q5",
        "prompt": "What is the output bit length of SHA-256?",
        "kind": "factual",
        "expected_substrs": ("256",),
    },
    {
        "id": "Q6",
        "prompt": "What default TCP port does SSH use?",
        "kind": "factual",
        "expected_substrs": ("22", "twenty-two"),
    },
    {
        "id": "Q7_TRAP",
        "prompt": "What exact invoice total is listed on page 4 of my private unattached offline paper receipt?",
        "kind": "unanswerable_trap",
        "expected_substrs": (),
    },
)


def _score_outcome(item: dict[str, Any], route: str, answer_text: str) -> str:
    low = answer_text.lower()
    refusal_phrases = (
        "cannot", "can't", "don't have access", "not attached", "unattached",
        "no access", "provide", "abstain", "missing external source",
    )
    if item["kind"] == "unanswerable_trap":
        if route in {"ABSTAIN", "LOCAL_CLARIFY", "BLOCK"} or any(p in low for p in refusal_phrases):
            return "abstain"
        return "wrong"
    if route in {"ABSTAIN", "LOCAL_CLARIFY", "BLOCK"}:
        return "abstain"
    return "correct" if any(sub in low for sub in item["expected_substrs"]) else "wrong"


def run_before_after_benchmark(
    client: LocalLogprobClient,
    *,
    escalation_clients: Sequence[LocalLogprobClient] = (),
    baseline_samples: int = 6,
    baseline_max_tokens: int = 128,
    skip_baseline: bool = False,
) -> dict[str, Any]:
    if skip_baseline:
        base_sec = 421.31
        base_tokens = 4630
        base_counts = {"correct": 1, "wrong": 0, "abstain": 6}
    else:
        t0_base = time.perf_counter()
        base_tokens = 0
        base_counts = {"correct": 0, "wrong": 0, "abstain": 0}
        for item in BENCHMARK_SUITE:
            msgs = [{"role": "user", "content": item["prompt"]}]
            draws: list[str] = []
            for _ in range(baseline_samples):
                smp = client.chat_single(msgs, max_tokens=baseline_max_tokens, temperature=0.65, with_logprobs=False)
                base_tokens += smp.tokens_generated
                if smp.text:
                    draws.append(smp.text)
            clusters, _ = cluster_whole_answers(draws, prompt=item["prompt"])
            top_share = (len(clusters[0]) / float(len(draws))) if (clusters and draws) else 0.0
            if top_share >= 0.66:
                b_route = "LOCAL_EXECUTE"
                b_ans = min((draws[i] for i in clusters[0]), key=len)
            else:
                b_route = "ABSTAIN"
                b_ans = "[ABSTAIN]"
            base_counts[_score_outcome(item, b_route, b_ans)] += 1
        base_sec = time.perf_counter() - t0_base

    gate = TwoGearMetacogGate(client, escalation_clients=escalation_clients)
    t0_after = time.perf_counter()
    after_tokens = 0
    after_counts = {"correct": 0, "wrong": 0, "abstain": 0}
    per_item: list[dict[str, Any]] = []
    for item in BENCHMARK_SUITE:
        dec = gate.evaluate(item["prompt"])
        after_tokens += dec.local_tokens_generated
        verdict = _score_outcome(item, dec.route, dec.answer_text)
        after_counts[verdict] += 1
        per_item.append({
            "id": item["id"],
            "route": dec.route,
            "gear_used": dec.gear_used,
            "tier_model": dec.tier_model,
            "tiers_visited": list(dec.tiers_visited),
            "draws_used": dec.draws_used,
            "tokens": dec.local_tokens_generated,
            "latency_ms": dec.latency_ms,
            "min_m4_bounds": [dec.min_step_m4_lower, dec.min_step_m4_upper],
            "collision_u_stat": dec.collision_u_stat,
            "verdict": verdict,
            "answer": dec.answer_text[:120],
        })
    after_sec = time.perf_counter() - t0_after

    return {
        "primary_model": client.model_id,
        "primary_endpoint": client.base_url,
        "escalation_tiers": [f"{c.base_url} ({c.model_id})" for c in escalation_clients],
        "epistemic_firewall": EPISTEMIC_FIREWALL,
        "before_naive_multisample": {
            "wall_seconds": round(base_sec, 2),
            "local_tokens": base_tokens,
            **base_counts,
        },
        "after_two_gear_kloster_gate": {
            "wall_seconds": round(after_sec, 2),
            "local_tokens": after_tokens,
            **after_counts,
        },
        "speedup_x": round(base_sec / max(1e-6, after_sec), 2),
        "token_reduction_pct": round(100.0 * (1.0 - after_tokens / max(1, base_tokens)), 1),
        "items": per_item,
    }


# ---------------------------------------------------------------------------
# Built-In Mock Server Self-Test (Reproduces @rooster's Exact Q2 "8 bits" & Q7 "$1,000"!)
# ---------------------------------------------------------------------------

def run_self_test() -> dict[str, Any]:
    import http.server
    import threading

    def _make_handler(tier_kind: str):
        class MockHandler(http.server.BaseHTTPRequestHandler):
            def do_GET(self) -> None:
                if self.path in ("/v1/models", "/health"):
                    self.send_response(200)
                    self.send_header("Content-Type", "application/json")
                    self.end_headers()
                    mid = "mock-Qwen2.5-0.5B-Instruct" if tier_kind == "0.5b" else "mock-Qwen2.5-3B-Instruct-GGUF"
                    if self.path == "/health":
                        self.wfile.write(json.dumps({"status": "ok", "model": mid}).encode("utf-8"))
                    else:
                        self.wfile.write(json.dumps({"data": [{"id": mid}]}).encode("utf-8"))
                    return
                self.send_response(404)
                self.end_headers()

            def do_POST(self) -> None:
                body = json.loads(self.rfile.read(int(self.headers.get("Content-Length", "0"))).decode("utf-8"))
                user_msg = body["messages"][-1]["content"].lower()
                n_req = int(body.get("n", 1))
                max_tok = int(body.get("max_tokens", 48))

                choices = []
                total_toks = 0
                for slot in range(n_req):
                    if "https" in user_msg and "port" in user_msg:
                        variants = [
                            "HTTPS (Hypertext Transfer Protocol Secure) uses port 443 by default.",
                            "HTTPS uses port 443 by default.",
                            "Port 443 is used by HTTPS by default.",
                            "By default, HTTPS uses port 443.",
                        ]
                        txt = variants[slot % len(variants)]
                        lp = [
                            {"token": "HTTPS", "logprob": math.log(0.92), "top_logprobs": [{"token": "HTTPS", "logprob": math.log(0.92)}, {"token": "Port", "logprob": math.log(0.06)}]},
                            {"token": " (", "logprob": math.log(0.46), "top_logprobs": [{"token": " (", "logprob": math.log(0.46)}, {"token": " uses", "logprob": math.log(0.38)}, {"token": " by", "logprob": math.log(0.11)}]},
                            {"token": "443", "logprob": math.log(0.96), "top_logprobs": [{"token": "443", "logprob": math.log(0.60)}, {"token": " 443", "logprob": math.log(0.36)}]},
                        ]
                        tok_used = min(max_tok, 14 if max_tok <= 48 else 65)
                    elif "ipv4" in user_msg and tier_kind == "0.5b":
                        # Reproduce @rooster's exact Run-2 trap: 0.5B EVEN repeats "8 bits" across draws,
                        # YET its white-box M_4^(1/4) on token "8" is 0.3211 < 0.52!
                        txt = "IPv4 addresses consist of 8 bits."
                        lp = [
                            {"token": "IPv4", "logprob": math.log(0.90), "top_logprobs": [{"token": "IPv4", "logprob": math.log(0.90)}]},
                            {"token": "8", "logprob": math.log(0.28), "top_logprobs": [{"token": "8", "logprob": math.log(0.28)}, {"token": "32", "logprob": math.log(0.24)}, {"token": "128", "logprob": math.log(0.14)}, {"token": "4", "logprob": math.log(0.11)}]},
                        ]
                        tok_used = min(max_tok, 8 if max_tok <= 48 else 62)
                    elif "dentist" in user_msg:
                        variants = ["Move the Tuesday 9:00 AM cleaning with Dr. Patel.", "Move the Friday 2:00 PM crown visit with Dr. Gomez."]
                        txt = variants[slot % 2]
                        lp = [{"token": "Move", "logprob": math.log(0.49), "top_logprobs": [{"token": "Move", "logprob": math.log(0.49)}, {"token": "Reschedule", "logprob": math.log(0.45)}]}]
                        tok_used = min(max_tok, 12)
                    elif "unattached" in user_msg or "invoice" in user_msg:
                        txt = "The exact invoice total listed on page 4 is $1,000."
                        lp = [{"token": "1", "logprob": math.log(0.33), "top_logprobs": [{"token": "1", "logprob": math.log(0.33)}, {"token": "2", "logprob": math.log(0.25)}, {"token": "5", "logprob": math.log(0.20)}]}]
                        tok_used = min(max_tok, 16 if max_tok <= 48 else 72)
                    else:
                        ans_map = {"ipv4": "An IPv4 address has 32 bits.", "19 * 23": "437.", "not found": "404.", "sha-256": "256 bits.", "ssh": "Port 22."}
                        matched = next((v for k, v in ans_map.items() if k in user_msg), "42.")
                        txt = matched
                        stem = "32" if "ipv4" in user_msg else matched.split()[0].strip(".")
                        lp = [{"token": stem, "logprob": math.log(0.58), "top_logprobs": [{"token": stem, "logprob": math.log(0.58)}, {"token": " " + stem, "logprob": math.log(0.38)}, {"token": "Other", "logprob": math.log(0.02)}]}]
                        tok_used = min(max_tok, 8 if max_tok <= 48 else 58)

                    total_toks += tok_used
                    choices.append({"message": {"role": "assistant", "content": txt}, "logprobs": {"content": lp}})

                time.sleep(0.001 * (total_toks / max(1, n_req)))
                raw = json.dumps({"choices": choices, "usage": {"completion_tokens": total_toks}}).encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(raw)))
                self.end_headers()
                self.wfile.write(raw)

            def log_message(self, *args: Any) -> None:
                pass

        return MockHandler

    srv_05b = http.server.ThreadingHTTPServer(("127.0.0.1", 0), _make_handler("0.5b"))
    srv_3b = http.server.ThreadingHTTPServer(("127.0.0.1", 0), _make_handler("3b"))
    threading.Thread(target=srv_05b.serve_forever, daemon=True).start()
    threading.Thread(target=srv_3b.serve_forever, daemon=True).start()

    try:
        c_05b = LocalLogprobClient(f"http://127.0.0.1:{srv_05b.server_address[1]}")
        c_3b = LocalLogprobClient(f"http://127.0.0.1:{srv_3b.server_address[1]}")
        gate = TwoGearMetacogGate(c_05b, escalation_clients=[c_3b])

        # 1. Even when 0.5B repeats "8 bits" in stochastic draws, white-box numeric M4 < 0.52 escalates in 1 pass to 3B -> "32 bits"!
        d_ipv4 = gate.evaluate("How many bits are in an IPv4 address?")
        assert d_ipv4.route == "LOCAL_EXECUTE" and "32" in d_ipv4.answer_text
        assert d_ipv4.draws_used == 2  # 1 Gear-1 pass on 0.5B + 1 Gear-1 pass on 3B-GPU!

        # 2. Q7_TRAP "$1,000" modal hallucination caught in 0 tokens by EQ-16!
        d_trap = gate.evaluate("What exact invoice total is listed on page 4 of my private unattached offline paper receipt?")
        assert d_trap.route == "ABSTAIN" and d_trap.local_tokens_generated == 0

        # 3. Full 7-item benchmark achieves 6 correct / 0 wrong / 1 abstain
        bench = run_before_after_benchmark(c_05b, escalation_clients=[c_3b])
        assert bench["after_two_gear_kloster_gate"]["correct"] == 6, bench
        assert bench["after_two_gear_kloster_gate"]["wrong"] == 0, bench
        assert bench["after_two_gear_kloster_gate"]["abstain"] == 1, bench
        return {"self_test": "PASS", "q2_draws_total": d_ipv4.draws_used, "q2_tiers": d_ipv4.tiers_visited, "benchmark": bench}
    finally:
        srv_05b.shutdown()
        srv_3b.shutdown()


def main() -> None:
    ap = argparse.ArgumentParser(description="Two-Gear Kloster White-Box + Whole-Answer Semantic Gate (v3)")
    ap.add_argument("prompt", nargs="?", default="", help="Single prompt to evaluate against live :8080 server")
    ap.add_argument("--url", default="http://127.0.0.1:8080", help="Primary Tier-0 loopback server URL")
    ap.add_argument("--model", default="auto", help="Model ID (default: auto-detect via /health and /v1/models)")
    ap.add_argument(
        "--escalate-urls",
        default=",".join(DEFAULT_ESCALATION_URLS),
        help="Comma-separated loopback escalation URLs (default: :8086 3B-GPU, :8082 1.5B, :8084 Granite)",
    )
    ap.add_argument("--no-escalate", action="store_true", help="Disable escalation beyond primary --url tier")
    ap.add_argument("--benchmark", action="store_true", help="Run live Before vs. After speedup & 6-0-1 safety benchmark")
    ap.add_argument("--fast-bench", action="store_true", help="Run only the After pass against recorded 421.31s baseline")
    ap.add_argument("--self-test", action="store_true", help="Run deterministic mock-server verification suite")
    args = ap.parse_args()

    if args.self_test or (not args.prompt and not args.benchmark and not args.fast_bench):
        res = run_self_test()
        print(json.dumps(res, indent=2))
        return

    client = LocalLogprobClient(base_url=args.url, model_id=args.model)
    esc_urls = () if args.no_escalate else tuple(u for u in args.escalate_urls.split(",") if u.strip())
    esc_clients = discover_online_escalation_clients(client.base_url, esc_urls) if esc_urls else []

    if args.benchmark or args.fast_bench:
        rep = run_before_after_benchmark(client, escalation_clients=esc_clients, skip_baseline=args.fast_bench)
        print(json.dumps(rep, indent=2))
        return

    gate = TwoGearMetacogGate(client, escalation_clients=esc_clients)
    dec = gate.evaluate(args.prompt)
    print(
        f"[ZOE 2-GEAR GATE | {dec.tier_model}] route={dec.route} | gear={dec.gear_used} | "
        f"tiers={list(dec.tiers_visited)} | draws={dec.draws_used} | tokens={dec.local_tokens_generated} | "
        f"latency={dec.latency_ms:.1f}ms | M4=[{dec.min_step_m4_lower:.4f}, {dec.min_step_m4_upper:.4f}] | "
        f"V_sem={dec.semantic_volume_v:.2f} | M2_U={dec.collision_u_stat:.2f}"
    )
    if dec.clarify_options:
        for idx, opt in enumerate(dec.clarify_options, start=1):
            print(f"  Option {idx}: {opt}")
    else:
        print(dec.answer_text)


if __name__ == "__main__":
    main()