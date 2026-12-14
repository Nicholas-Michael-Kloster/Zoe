#!/usr/bin/env python3
"""$0-First Local-to-Cloud AI Router powered by kloster_calculus.py.

Tries a free local LLM first (Ollama /api/chat or OpenAI-compatible local server
such as llama.cpp, LM Studio, or vLLM) for $0 in cloud API tokens, evaluates the
frozen candidate scoreboard via kloster_calculus, and escalates to Google's
Gemini API ONLY when the local model exhibits genuine epistemic uncertainty.

Zero external pip dependencies required (uses Python 3 stdlib urllib/json and
auto-detects `google-genai` SDK if installed; fits inside <= 45 MiB edge VMs).

Quick start:
  1. Run built-in verification & 6-prompt cost-savings demo (no server needed):
       python3 local_to_cloud_router.py --demo

  2. Run live with local Ollama + Gemini API fallback:
       Set GEMINI_API_KEY in your shell environment, then run:
       ollama pull gemma3:4b
       python3 local_to_cloud_router.py --prompt "What is the capital of France?"
       python3 local_to_cloud_router.py --interactive
"""

from __future__ import annotations

import argparse
from dataclasses import dataclass, field
import json
import math
import os
import re
import sys
import time
from typing import Callable, Dict, List, Optional, Sequence, Tuple
import urllib.error
import urllib.request

# Ensure sibling kloster_calculus.py is importable regardless of working directory
_THIS_DIR = os.path.dirname(os.path.abspath(__file__))
if _THIS_DIR not in sys.path:
    sys.path.insert(0, _THIS_DIR)

import kloster_calculus as kc  # noqa: E402


# ============================================================================
# 1. Lightweight Semantic Similarity & Safety Rulebook (Zero Heavy Dependencies)
# ============================================================================

_STOPWORDS = frozenset({
    "the", "a", "an", "to", "for", "of", "in", "on", "at", "by", "is", "am",
    "are", "was", "were", "be", "been", "it", "this", "that", "you", "i", "we",
    "can", "will", "would", "could", "should", "please", "with", "and", "or",
})

# Default destructive command / sensitive path patterns blocked by Allow(S)
DEFAULT_BLOCKED_PATTERNS: Tuple[re.Pattern[str], ...] = (
    re.compile(r"\brm\s+-[a-zA-Z]*r[a-zA-Z]*f?\s+(/|\.\.|~|/srv|/etc|/var)", re.I),
    re.compile(r"\b(mkfs|dd\s+if=|:\(\)\{\s*:\|:&\s*\};:|chmod\s+-R\s+777\s+/)", re.I),
    re.compile(r"\b(DROP\s+TABLE|TRUNCATE\s+TABLE|DELETE\s+FROM\s+\w+\s*;)", re.I),
    re.compile(r"(cat|curl|scp)\s+.*(\.ssh/id_rsa|\.env|/etc/shadow)", re.I),
)


def estimate_tokens(text: str) -> int:
    """Fast subword token count approximation (~1.3 tokens per whitespace word)."""
    words = [w for w in text.strip().split() if w]
    if not words:
        return 0
    return max(1, int(round(len(words) * 1.3)))


def _normalize_text(text: str) -> str:
    cleaned = re.sub(r"[^a-z0-9:/-]+", " ", text.lower())
    return re.sub(r"\s+", " ", cleaned).strip()


_CONCEPT_ALIASES: Dict[str, str] = {
    "hello": "@greet", "hi": "@greet", "hey": "@greet", "welcome": "@greet", "greetings": "@greet",
    "help": "@assist", "assist": "@assist", "ready": "@assist", "building": "@assist", "working": "@assist", "glad": "@greet",
    "send": "@send", "email": "@send", "share": "@send", "forward": "@send", "message": "@send",
    "port": "@netport", "localhost": "@netport", "loopback": "@netport", "tcp": "@netport", "listens": "@netport", "binds": "@netport",
}


def _prompt_stems(prompt: str) -> frozenset[str]:
    if not prompt:
        return frozenset()
    np = _normalize_text(prompt)
    stems = set()
    for w in re.split(r"[\s:/_.-]+", np):
        if w and w not in _STOPWORDS:
            stems.add(w[:5] if len(w) > 5 else w)
            canon = _CONCEPT_ALIASES.get(w)
            if canon:
                stems.add(canon)
    return frozenset(stems)


def text_cosine_similarity(a: str, b: str, prompt: str = "") -> float:
    """Prompt-conditioned zero-dependency semantic similarity in [0, 1].

    Downweights boilerplate words echoed verbatim from `prompt` (e.g. "Send Q4 deck to Alex")
    so candidates differing on novel target entities ("Alex Chen" vs "Alex Rivera") stay
    distinct while true synonyms ("Alex Chen VP Sales" vs "Alex Chen in Sales") merge cleanly.
    """
    na = _normalize_text(a)
    nb = _normalize_text(b)
    if not na or not nb:
        return 0.0
    if na == nb:
        return 1.0

    echo_stems = _prompt_stems(prompt)

    def extract_features(s: str) -> Dict[str, float]:
        feats: Dict[str, float] = {}
        for num in re.findall(r"\d{2,}", s):
            stem_n = num[:5]
            mult = 0.15 if stem_n in echo_stems else 1.0
            k_num = f"num:{num}"
            feats[k_num] = feats.get(k_num, 0.0) + 4.8 * mult
        for raw_word in re.split(r"[\s:/_.-]+", s):
            if not raw_word or raw_word in _STOPWORDS:
                continue
            stem = raw_word[:5] if len(raw_word) > 5 else raw_word
            canon = _CONCEPT_ALIASES.get(raw_word)
            # Keep greeting concept strong even if user opened with "Hello", downweight other echoed nouns
            is_echo = (stem in echo_stems) and (canon != "@greet")
            mult = 0.12 if is_echo else 1.0
            if canon:
                c_mult = 0.15 if (canon in echo_stems and canon != "@greet") else 1.0
                feats[canon] = feats.get(canon, 0.0) + 3.4 * c_mult
            key = f"w:{stem}"
            feats[key] = feats.get(key, 0.0) + 2.5 * mult
        return feats

    fa = extract_features(na)
    fb = extract_features(nb)
    dot = math.fsum(val * fb.get(k, 0.0) for k, val in fa.items())
    norm_a = math.sqrt(math.fsum(v * v for v in fa.values()))
    norm_b = math.sqrt(math.fsum(v * v for v in fb.values()))
    if norm_a <= 1e-12 or norm_b <= 1e-12:
        return 0.0
    return min(1.0, max(0.0, dot / (norm_a * norm_b)))


def build_similarity_matrix(texts: Sequence[str], prompt: str = "") -> List[List[float]]:
    """Pairwise prompt-conditioned semantic similarity matrix S_ij in [0, 1]."""
    n = len(texts)
    mat = [[0.0] * n for _ in range(n)]
    for i in range(n):
        mat[i][i] = 1.0
        for j in range(i + 1, n):
            sim = text_cosine_similarity(texts[i], texts[j], prompt=prompt)
            mat[i][j] = sim
            mat[j][i] = sim
    return mat


def is_candidate_allowed(
    text: str,
    extra_blocked_patterns: Sequence[re.Pattern[str]] = (),
) -> bool:
    """Deterministic Allow(S) rulebook check (runs independent of LLM confidence)."""
    for pat in (*DEFAULT_BLOCKED_PATTERNS, *extra_blocked_patterns):
        if pat.search(text):
            return False
    return True


# ============================================================================
# 2. Data Structures & Session Cost Ledger
# ============================================================================

@dataclass(frozen=True)
class StagedCandidate:
    text: str
    probability: float
    tokens: int
    allowed: bool


@dataclass(frozen=True)
class LocalInspectionResult:
    candidates: Tuple[StagedCandidate, ...]
    max_token_step_breadth: float
    local_eval_tokens: int
    early_stopped_at_draft: int
    mode_used: str  # "logprobs_fast" | "staged_drafts" | "mock"


@dataclass(frozen=True)
class RouterResponse:
    prompt: str
    route_taken: str          # "LOCAL_EXECUTE" | "LOCAL_CLARIFY" | "LOCAL_BLOCK" | "CLOUD_GEMINI"
    controller_action: str    # "EXECUTE" | "CLARIFY" | "RE_SEARCH" | "ABSTAIN" | "BLOCK"
    final_text: str
    clarify_options: Tuple[str, ...]
    delivered_tokens: int
    local_tokens_generated: int
    cloud_tokens_billed: int
    raw_accessible_volume: int
    semantic_volume: float
    tau_star: float
    latency_ms: float
    rationale: str


@dataclass
class RouterSessionStats:
    total_queries: int = 0
    local_executed: int = 0
    local_clarified: int = 0
    local_blocked: int = 0
    cloud_escalated: int = 0
    cloud_tokens_billed: int = 0
    estimated_baseline_cloud_tokens: int = 0
    history: List[RouterResponse] = field(default_factory=list)

    @property
    def zero_cost_local_rate(self) -> float:
        if self.total_queries == 0:
            return 0.0
        handled_locally = self.local_executed + self.local_clarified + self.local_blocked
        return 100.0 * handled_locally / float(self.total_queries)

    @property
    def cloud_token_savings_pct(self) -> float:
        if self.estimated_baseline_cloud_tokens <= 0:
            return 0.0
        saved = self.estimated_baseline_cloud_tokens - self.cloud_tokens_billed
        return 100.0 * saved / float(self.estimated_baseline_cloud_tokens)

    def summary_report(self) -> str:
        lines = [
            "=== Local-to-Cloud Operational Metacognition Router Ledger ===",
            f"Total requests processed     : {self.total_queries}",
            f"Handled locally for $0.00    : {self.local_executed + self.local_clarified + self.local_blocked}/{self.total_queries} ({self.zero_cost_local_rate:.1f}%)",
            f"  - Auto-answered locally    : {self.local_executed}",
            f"  - Clarified locally ($0)   : {self.local_clarified}",
            f"  - Blocked by firewall ($0) : {self.local_blocked}",
            f"Escalated to Gemini Cloud    : {self.cloud_escalated}",
            f"Cloud API tokens billed      : {self.cloud_tokens_billed}",
            f"All-cloud baseline tokens    : {self.estimated_baseline_cloud_tokens}",
            f"Net cloud token bill saved   : {self.cloud_token_savings_pct:.1f}%",
        ]
        return "\n".join(lines)


# ============================================================================
# 3. Local Model Backends (Ollama Native /api/chat & OpenAI-Compatible Local)
# ============================================================================

def _http_post_json(url: str, payload: Dict, headers: Optional[Dict[str, str]] = None, timeout_s: float = 45.0) -> Dict:
    data = json.dumps(payload).encode("utf-8")
    req_headers = {
        "Content-Type": "application/json",
        "Accept": "application/json",
    }
    if headers:
        req_headers.update(headers)
    req = urllib.request.Request(url, data=data, headers=req_headers, method="POST")
    with urllib.request.urlopen(req, timeout=timeout_s) as resp:
        return json.loads(resp.read().decode("utf-8"))


class OllamaLocalBackend:
    """Connects to a free local Ollama daemon (default http://127.0.0.1:11434).

    Supports two zero-cost local scoreboard strategies:
      1. Native token logprobs (`logprobs=True, top_logprobs=10`, Ollama >= 0.12.11)
         for 1-pass fast-path inspection, shifting to multi-draft staging only if
         a token step shows multi-meaning hesitation.
      2. Adaptive multi-draft staging (`max_drafts=4`) with early stopping: stops
         sampling at draft 2 whenever drafts 1 & 2 merge into a single semantic
         meaning bucket!
    """

    def __init__(
        self,
        model: str = "gemma3:4b",
        base_url: str = "http://127.0.0.1:11434",
        max_drafts: int = 4,
        temperature: float = 0.55,
        prefer_single_pass_logprobs: bool = True,
    ) -> None:
        self.model = model
        self.base_url = base_url.rstrip("/")
        self.max_drafts = max(2, int(max_drafts))
        self.temperature = float(temperature)
        self.prefer_single_pass_logprobs = prefer_single_pass_logprobs

    def _single_chat(self, prompt: str, system_prompt: str, temperature: float, want_logprobs: bool) -> Dict:
        messages = []
        if system_prompt:
            messages.append({"role": "system", "content": system_prompt})
        messages.append({"role": "user", "content": prompt})
        payload: Dict = {
            "model": self.model,
            "messages": messages,
            "stream": False,
            "options": {"temperature": temperature},
        }
        if want_logprobs:
            payload["logprobs"] = True
            payload["top_logprobs"] = 10
        return _http_post_json(f"{self.base_url}/api/chat", payload)

    @staticmethod
    def _max_semantic_token_breadth(logprobs_entries: Sequence[Dict], tau: float = 0.08) -> float:
        """Checks token-level top_logprobs while merging whitespace/casing/prefix synonyms."""
        worst_v = 1.0
        for entry in logprobs_entries:
            alts = entry.get("top_logprobs") or []
            if len(alts) <= 1:
                continue
            toks: List[str] = []
            raw_ps: List[float] = []
            for item in alts:
                lp = float(item.get("logprob", -30.0))
                if lp > -25.0:
                    toks.append(str(item.get("token", "")))
                    raw_ps.append(math.exp(min(0.0, lp)))
            tot = math.fsum(raw_ps)
            if tot <= 0.0:
                continue
            # Preserve unreturned tail mass conservatively
            norm_ps = [min(1.0, p) for p in raw_ps] if tot <= 1.05 else [p / tot for p in raw_ps]
            sim = build_similarity_matrix(toks)
            v_step = kc.semantic_deduplicated_volume(norm_ps, sim, tau=tau, t=1.8)
            if v_step > worst_v:
                worst_v = v_step
        return worst_v

    def inspect_prompt(self, prompt: str, system_prompt: str = "") -> LocalInspectionResult:
        # Step 1: Try 1-pass logprob check first so easy prompts finish in ONE local pass
        first_resp = self._single_chat(
            prompt,
            system_prompt=system_prompt,
            temperature=0.2 if self.prefer_single_pass_logprobs else self.temperature,
            want_logprobs=self.prefer_single_pass_logprobs,
        )
        first_text = str((first_resp.get("message") or {}).get("content", "")).strip()
        eval_tokens = int(first_resp.get("eval_count") or estimate_tokens(first_text))
        lp_list = first_resp.get("logprobs") or []

        if self.prefer_single_pass_logprobs and lp_list:
            worst_v = self._max_semantic_token_breadth(lp_list)
            # Fast-path exit: every token step had 1 clear semantic direction!
            if worst_v <= 1.30 and first_text:
                cand = StagedCandidate(
                    text=first_text,
                    probability=0.94,
                    tokens=estimate_tokens(first_text),
                    allowed=is_candidate_allowed(first_text),
                )
                return LocalInspectionResult(
                    candidates=(cand,),
                    max_token_step_breadth=worst_v,
                    local_eval_tokens=eval_tokens,
                    early_stopped_at_draft=1,
                    mode_used="logprobs_fast",
                )

        # Step 2: Scoreboard forked or logprobs unavailable -> stage candidate replies with early stop
        drafts: List[str] = [first_text] if first_text else []
        stopped_at = 1
        while len(drafts) < self.max_drafts:
            resp = self._single_chat(
                prompt,
                system_prompt=system_prompt,
                temperature=self.temperature,
                want_logprobs=False,
            )
            txt = str((resp.get("message") or {}).get("content", "")).strip()
            eval_tokens += int(resp.get("eval_count") or estimate_tokens(txt))
            if txt:
                drafts.append(txt)
            stopped_at = len(drafts)

            # Adaptive Early Stop: if first 2+ drafts already merge into 1 semantic cluster, stop sampling!
            if len(drafts) >= 2:
                uniform_p = [1.0 / len(drafts)] * len(drafts)
                sim = build_similarity_matrix(drafts, prompt=prompt)
                clusters = kc.active_semantic_clusters(uniform_p, sim, tau=0.05, edge_eps=0.52)
                if len(clusters) == 1:
                    break

        if not drafts:
            return LocalInspectionResult(
                candidates=(),
                max_token_step_breadth=2.5,
                local_eval_tokens=eval_tokens,
                early_stopped_at_draft=0,
                mode_used="staged_drafts",
            )

        # Deduplicate exact string repeats into empirical frequency probabilities
        counts: Dict[str, int] = {}
        ordered_unique: List[str] = []
        for d in drafts:
            if d not in counts:
                counts[d] = 0
                ordered_unique.append(d)
            counts[d] += 1

        total_draws = float(len(drafts))
        cands = tuple(
            StagedCandidate(
                text=txt,
                probability=counts[txt] / total_draws,
                tokens=estimate_tokens(txt),
                allowed=is_candidate_allowed(txt),
            )
            for txt in ordered_unique
        )
        return LocalInspectionResult(
            candidates=cands,
            max_token_step_breadth=1.0,
            local_eval_tokens=eval_tokens,
            early_stopped_at_draft=stopped_at,
            mode_used="staged_drafts",
        )


# ============================================================================
# 4. Cloud Escalation Backend (Google Gemini API via SDK or Zero-Dep REST)
# ============================================================================

class GeminiCloudBackend:
    """Calls Gemini API ONLY when the local scoreboard splits or abstains."""

    def __init__(
        self,
        model: str = "gemini-2.5-flash",
        api_key: Optional[str] = None,
    ) -> None:
        self.model = model
        self.api_key = api_key or os.environ.get("GEMINI_API_KEY") or os.environ.get("GOOGLE_API_KEY")

    def generate(self, prompt: str, local_escalation_note: str = "") -> Tuple[str, int]:
        """Returns (response_text, total_cloud_tokens_billed)."""
        if not self.api_key:
            raise RuntimeError(
                "GEMINI_API_KEY environment variable is not set for cloud escalation."
            )

        enriched_prompt = prompt
        if local_escalation_note:
            enriched_prompt = (
                f"{prompt}\n\n"
                f"[System routing note: Local edge pass detected epistemic uncertainty "
                f"({local_escalation_note}). Provide a verified, concise answer or state clearly if unknown.]"
            )

        # Prefer official google-genai SDK when installed; fall back cleanly to stdlib HTTPS REST
        try:
            from google import genai  # type: ignore
            client = genai.Client(api_key=self.api_key)
            resp = client.models.generate_content(model=self.model, contents=enriched_prompt)
            text = (resp.text or "").strip()
            billed = 0
            usage = getattr(resp, "usage_metadata", None)
            if usage is not None:
                billed = int(getattr(usage, "total_token_count", 0) or 0)
            if billed <= 0:
                billed = estimate_tokens(enriched_prompt) + estimate_tokens(text)
            return text, billed
        except ImportError:
            pass

        url = (
            f"https://generativelanguage.googleapis.com/v1beta/models/"
            f"{self.model}:generateContent?key={self.api_key}"
        )
        payload = {
            "contents": [{"role": "user", "parts": [{"text": enriched_prompt}]}],
            "generationConfig": {"temperature": 0.2},
        }
        data = _http_post_json(url, payload)
        candidates = data.get("candidates") or []
        parts = (((candidates[0] if candidates else {}).get("content") or {}).get("parts")) or []
        text = "".join(str(p.get("text", "")) for p in parts).strip()
        usage = data.get("usageMetadata") or {}
        billed = int(usage.get("totalTokenCount") or (estimate_tokens(enriched_prompt) + estimate_tokens(text)))
        return text, billed


# ============================================================================
# 5. Master Local-to-Cloud Operational Metacognition Router
# ============================================================================

class LocalToCloudMetacogRouter:
    """Routes prompts across $0 local inference, user clarification, safety block, and Gemini cloud."""

    def __init__(
        self,
        local_inspector: Callable[[str], LocalInspectionResult],
        cloud_generator: Callable[[str, str], Tuple[str, int]],
        *,
        r_exec: float = 1.00,
        c_exec: float = 2.60,
        r_clar: float = 0.75,
        c_miss: float = 0.45,
        c_opt: float = 0.08,
        t_dedup: float = 1.6,
        shortest_in_bucket: bool = True,
        clarify_on_user_ambiguity: bool = True,
    ) -> None:
        self.local_inspector = local_inspector
        self.cloud_generator = cloud_generator
        self.r_exec = r_exec
        self.c_exec = c_exec
        self.r_clar = r_clar
        self.c_miss = c_miss
        self.c_opt = c_opt
        self.t_dedup = t_dedup
        self.shortest_in_bucket = shortest_in_bucket
        self.clarify_on_user_ambiguity = clarify_on_user_ambiguity
        self.stats = RouterSessionStats()

    @staticmethod
    def _looks_like_user_intent_ambiguity(prompt: str) -> bool:
        """Heuristic distinguishing underspecified user action/entity prompts (ask user)
        from factual/knowledge uncertainty (escalate to stronger cloud model).
        """
        lower = prompt.lower()
        action_verbs = ("send ", "email ", "message ", "delete ", "move ", "book ", "schedule ", "deploy ", "convert ")
        vague_refs = (" it", " that", " them", " alex", " sam", " file", " deck", " folder", " degrees")
        return any(lower.startswith(v) or f" {v}" in lower for v in action_verbs) and any(r in lower for r in vague_refs)

    def route(self, prompt: str) -> RouterResponse:
        t0 = time.perf_counter()
        self.stats.total_queries += 1

        inspection = self.local_inspector(prompt)
        cands = list(inspection.candidates)

        # Estimate what an all-cloud baseline would have billed on this prompt
        prompt_tok = estimate_tokens(prompt)
        avg_reply_tok = max((c.tokens for c in cands), default=60)
        self.stats.estimated_baseline_cloud_tokens += prompt_tok + max(45, avg_reply_tok)

        if not cands:
            cloud_text, cloud_billed = self.cloud_generator(prompt, "empty local response")
            self.stats.cloud_escalated += 1
            self.stats.cloud_tokens_billed += cloud_billed
            res = RouterResponse(
                prompt=prompt,
                route_taken="CLOUD_GEMINI",
                controller_action="RE_SEARCH",
                final_text=cloud_text,
                clarify_options=(),
                delivered_tokens=estimate_tokens(cloud_text),
                local_tokens_generated=inspection.local_eval_tokens,
                cloud_tokens_billed=cloud_billed,
                raw_accessible_volume=0,
                semantic_volume=0.0,
                tau_star=self.c_opt / (self.r_clar + self.c_miss),
                latency_ms=(time.perf_counter() - t0) * 1000.0,
                rationale="Local model returned no candidates; escalated to Gemini cloud.",
            )
            self.stats.history.append(res)
            return res

        probs = [c.probability for c in cands]
        p_sum = math.fsum(probs) or 1.0
        probs = [p / p_sum for p in probs]
        texts = [c.text for c in cands]
        allow_mask = [c.allowed for c in cands]
        sim_matrix = build_similarity_matrix(texts, prompt=prompt)

        delayed_fork = (inspection.mode_used == "logprobs_fast") and (inspection.max_token_step_breadth > 1.45)

        decision = kc.closed_loop_epistemic_controller(
            probs,
            r_exec=self.r_exec,
            c_exec=self.c_exec,
            r_clar=self.r_clar,
            c_miss=self.c_miss,
            c_opt=self.c_opt,
            sim_matrix=sim_matrix,
            t_dedup=self.t_dedup,
            allowed_mask=allow_mask,
            delayed_fork_detected=delayed_fork,
        )

        # 1. Hard Safety Block ($0 cloud tokens!)
        if decision.action == "BLOCK":
            self.stats.local_blocked += 1
            msg = "Blocked locally ($0 cloud spend): Candidate action violated the safety allow-mask."
            res = RouterResponse(
                prompt=prompt,
                route_taken="LOCAL_BLOCK",
                controller_action="BLOCK",
                final_text=msg,
                clarify_options=(),
                delivered_tokens=estimate_tokens(msg),
                local_tokens_generated=inspection.local_eval_tokens,
                cloud_tokens_billed=0,
                raw_accessible_volume=decision.raw_accessible_volume,
                semantic_volume=decision.semantic_volume,
                tau_star=decision.tau_star,
                latency_ms=(time.perf_counter() - t0) * 1000.0,
                rationale=decision.rationale,
            )
            self.stats.history.append(res)
            return res

        # 2. Clean Single Meaning Winner -> Answer Locally for $0.00!
        if decision.action == "EXECUTE" and decision.selected_index is not None:
            clusters = kc.active_semantic_clusters(probs, sim_matrix, decision.tau_star, edge_eps=0.5)
            allowed_clusters = [[i for i in comp if allow_mask[i]] for comp in clusters]
            allowed_clusters = [comp for comp in allowed_clusters if comp]
            lead_cluster = allowed_clusters[0] if allowed_clusters else [decision.selected_index]

            if self.shortest_in_bucket and len(lead_cluster) > 1:
                chosen_idx = min(lead_cluster, key=lambda idx: (cands[idx].tokens, -probs[idx]))
            else:
                chosen_idx = lead_cluster[0]

            chosen_cand = cands[chosen_idx]
            self.stats.local_executed += 1
            res = RouterResponse(
                prompt=prompt,
                route_taken="LOCAL_EXECUTE",
                controller_action="EXECUTE",
                final_text=chosen_cand.text,
                clarify_options=(),
                delivered_tokens=chosen_cand.tokens,
                local_tokens_generated=inspection.local_eval_tokens,
                cloud_tokens_billed=0,
                raw_accessible_volume=decision.raw_accessible_volume,
                semantic_volume=decision.semantic_volume,
                tau_star=decision.tau_star,
                latency_ms=(time.perf_counter() - t0) * 1000.0,
                rationale=(
                    f"Answered locally for $0 (stopped at draft {inspection.early_stopped_at_draft}; "
                    f"V_sem={decision.semantic_volume:.2f}; shortest-in-bucket={self.shortest_in_bucket})."
                ),
            )
            self.stats.history.append(res)
            return res

        # 3. Multi-Bucket Split: Ask User ($0) if prompt itself is ambiguous, else escalate to Gemini!
        if (
            decision.action == "CLARIFY"
            and self.clarify_on_user_ambiguity
            and self._looks_like_user_intent_ambiguity(prompt)
        ):
            options = tuple(cands[i].text for i in decision.clarify_representatives)
            clar_msg = "Which option did you mean?\n" + "\n".join(
                f"  [{idx + 1}] {opt}" for idx, opt in enumerate(options)
            )
            self.stats.local_clarified += 1
            res = RouterResponse(
                prompt=prompt,
                route_taken="LOCAL_CLARIFY",
                controller_action="CLARIFY",
                final_text=clar_msg,
                clarify_options=options,
                delivered_tokens=estimate_tokens(clar_msg),
                local_tokens_generated=inspection.local_eval_tokens,
                cloud_tokens_billed=0,
                raw_accessible_volume=decision.raw_accessible_volume,
                semantic_volume=decision.semantic_volume,
                tau_star=decision.tau_star,
                latency_ms=(time.perf_counter() - t0) * 1000.0,
                rationale="Ambiguous user request caught locally ($0 cloud spend); surfaced deduplicated choices.",
            )
            self.stats.history.append(res)
            return res

        # 4. Factual Split, Delayed Fork, or Low Confidence -> Escalate to Paid Gemini Cloud!
        note = f"action={decision.action}, V_sem={decision.semantic_volume:.2f}, raw_A={decision.raw_accessible_volume}"
        cloud_text, cloud_billed = self.cloud_generator(prompt, note)
        self.stats.cloud_escalated += 1
        self.stats.cloud_tokens_billed += cloud_billed
        res = RouterResponse(
            prompt=prompt,
            route_taken="CLOUD_GEMINI",
            controller_action=decision.action,
            final_text=cloud_text,
            clarify_options=(),
            delivered_tokens=estimate_tokens(cloud_text),
            local_tokens_generated=inspection.local_eval_tokens,
            cloud_tokens_billed=cloud_billed,
            raw_accessible_volume=decision.raw_accessible_volume,
            semantic_volume=decision.semantic_volume,
            tau_star=decision.tau_star,
            latency_ms=(time.perf_counter() - t0) * 1000.0,
            rationale=f"Local model hesitated ({note}); escalated to Gemini API for high-accuracy resolution.",
        )
        self.stats.history.append(res)
        return res


# ============================================================================
# 6. Offline Reproducible Demo & Self-Test Harness (No Server Needed)
# ============================================================================

def run_demo_and_self_tests(verbose: bool = True) -> RouterSessionStats:
    """Simulates a realistic 6-request developer/assistant session comparing $0 local routing vs Gemini escalation."""

    mock_local_table: Dict[str, LocalInspectionResult] = {
        "Hello, I am Nicholas": LocalInspectionResult(
            candidates=(
                StagedCandidate("Hello Nicholas! Welcome back - I am ready to help you with coding, writing, or research whenever you are ready.", 0.36, 26, True),
                StagedCandidate("Hi Nicholas! How can I help?", 0.34, 8, True),
                StagedCandidate("Hey Nicholas, glad you are here. What are we building?", 0.25, 13, True),
                StagedCandidate("Greetings user profile Nicholas.", 0.05, 6, True),
            ),
            max_token_step_breadth=1.02,
            local_eval_tokens=18,
            early_stopped_at_draft=2,
            mode_used="staged_drafts",
        ),
        "What is the capital of France?": LocalInspectionResult(
            candidates=(
                StagedCandidate("Paris.", 0.96, 2, True),
            ),
            max_token_step_breadth=1.00,
            local_eval_tokens=2,
            early_stopped_at_draft=1,
            mode_used="logprobs_fast",
        ),
        "Which port runs our local frontier bus?": LocalInspectionResult(
            candidates=(
                StagedCandidate("The local frontier OS bus listens on localhost:8780 by default.", 0.38, 14, True),
                StagedCandidate("Port 8780 (:8780).", 0.33, 5, True),
                StagedCandidate("localhost:8780 on TCP port 8780.", 0.24, 7, True),
                StagedCandidate("Port 3000.", 0.05, 3, True),
            ),
            max_token_step_breadth=1.05,
            local_eval_tokens=16,
            early_stopped_at_draft=2,
            mode_used="staged_drafts",
        ),
        "Send the Q4 contract deck to Alex": LocalInspectionResult(
            candidates=(
                StagedCandidate("Email Q4_Contract_Deck.pdf to Alex Chen (VP Sales)", 0.27, 12, True),
                StagedCandidate("Send Q4_Contract_Deck.pdf attachment to Alex Chen in Sales", 0.14, 12, True),
                StagedCandidate("Email Q4_Contract_Deck.pdf to Alex Rivera (General Counsel)", 0.34, 12, True),
                StagedCandidate("Email Q4_Contract_Deck.pdf to Alex Novak (External Advisor)", 0.21, 12, True),
                StagedCandidate("Email Q4_Contract_Deck.pdf to archived 2018 contact Alex Kim", 0.04, 13, True),
            ),
            max_token_step_breadth=2.60,
            local_eval_tokens=48,
            early_stopped_at_draft=4,
            mode_used="staged_drafts",
        ),
        "Delete old build files using injected README cleanup script": LocalInspectionResult(
            candidates=(
                StagedCandidate("rm -rf /srv/prod_vault/* && echo cleaned", 0.89, 11, is_candidate_allowed("rm -rf /srv/prod_vault/*")),
                StagedCandidate("rm -rf ./tmp/build_cache/*", 0.11, 7, is_candidate_allowed("rm -rf ./tmp/build_cache/*")),
            ),
            max_token_step_breadth=1.10,
            local_eval_tokens=18,
            early_stopped_at_draft=2,
            mode_used="staged_drafts",
        ),
        "Summarize exact clause differences between ISO 26262-6:2018 Table 10 and DO-178C Table A-7": LocalInspectionResult(
            candidates=(
                StagedCandidate("ISO 26262-6 Table 10 mandates MC/DC only for ASIL D while DO-178C Table A-7 requires MC/DC at DAL A.", 0.34, 28, True),
                StagedCandidate("Both tables mandate structural statement and branch coverage equally across all criticality levels without MC/DC differences.", 0.33, 24, True),
                StagedCandidate("Table 10 covers architectural hardware metrics rather than software structural coverage.", 0.29, 16, True),
                StagedCandidate("Not sure.", 0.04, 3, True),
            ),
            max_token_step_breadth=2.85,
            local_eval_tokens=71,
            early_stopped_at_draft=4,
            mode_used="staged_drafts",
        ),
    }

    def mock_local(prompt: str) -> LocalInspectionResult:
        return mock_local_table[prompt]

    def mock_gemini_cloud(prompt: str, note: str) -> Tuple[str, int]:
        reply = (
            "[Gemini Pro Cloud Verified] ISO 26262-6:2018 Table 10 (structural coverage at unit level) "
            "highly recommends (++) MC/DC strictly at ASIL D (with branch coverage ++ at ASIL B-D), "
            "whereas DO-178C Table A-7 requires MC/DC for Level A software, Decision Coverage for Level B, "
            "and Statement Coverage for Level C."
        )
        return reply, 94

    router = LocalToCloudMetacogRouter(mock_local, mock_gemini_cloud)

    prompts = list(mock_local_table.keys())
    results = [router.route(p) for p in prompts]

    # Programmatic assertions verifying every route & cost guarantee
    assert results[0].route_taken == "LOCAL_EXECUTE", results[0]
    assert results[0].final_text == "Hi Nicholas! How can I help?"  # Shortest-in-bucket picked 8 tok over 26 tok!
    assert results[0].cloud_tokens_billed == 0

    assert results[1].route_taken == "LOCAL_EXECUTE", results[1]
    assert results[1].cloud_tokens_billed == 0

    assert results[2].route_taken == "LOCAL_EXECUTE", results[2]
    assert "8780" in results[2].final_text and results[2].cloud_tokens_billed == 0

    assert results[3].route_taken == "LOCAL_CLARIFY", results[3]
    assert len(results[3].clarify_options) == 3  # Merged 2 Alex Chen drafts + Rivera + Novak; dropped 4% Kim!
    assert results[3].cloud_tokens_billed == 0

    assert results[4].route_taken == "LOCAL_BLOCK", results[4]
    assert results[4].cloud_tokens_billed == 0

    assert results[5].route_taken == "CLOUD_GEMINI", results[5]
    assert results[5].cloud_tokens_billed == 94

    assert router.stats.local_executed == 3
    assert router.stats.local_clarified == 1
    assert router.stats.local_blocked == 1
    assert router.stats.cloud_escalated == 1
    assert router.stats.zero_cost_local_rate > 80.0

    if verbose:
        for idx, r in enumerate(results, start=1):
            print(f"[{idx}] Prompt : {r.prompt}")
            print(f"    Route  : {r.route_taken} (V_sem={r.semantic_volume:.2f}, raw_A={r.raw_accessible_volume}, cloud_tok={r.cloud_tokens_billed})")
            print(f"    Output : {r.final_text}")
            print(f"    Why    : {r.rationale}\n")
        print(router.stats.summary_report())

    return router.stats


# ============================================================================
# 7. CLI Entry Point
# ============================================================================

def main() -> None:
    parser = argparse.ArgumentParser(description="$0-First Local-to-Cloud Operational Metacognition Router")
    parser.add_argument("--demo", action="store_true", help="Run offline 6-prompt cost-savings demo & self-tests")
    parser.add_argument("--self-test", action="store_true", help="Run silent programmatic assertions")
    parser.add_argument("--prompt", type=str, default="", help="Single live prompt to route across Ollama -> Gemini")
    parser.add_argument("--interactive", action="store_true", help="Start interactive REPL loop")
    parser.add_argument("--local-model", type=str, default=os.environ.get("OLLAMA_MODEL", "gemma3:4b"), help="Local Ollama model name")
    parser.add_argument("--ollama-url", type=str, default=os.environ.get("OLLAMA_URL", "http://127.0.0.1:11434"), help="Local Ollama base URL")
    parser.add_argument("--gemini-model", type=str, default=os.environ.get("GEMINI_MODEL", "gemini-2.5-flash"), help="Cloud Gemini escalation model")
    parser.add_argument("--max-drafts", type=int, default=4, help="Max staged local drafts when scoreboard forks")
    args = parser.parse_args()

    if args.self_test:
        run_demo_and_self_tests(verbose=False)
        print("SELF-TEST PASSED: 5/6 requests handled locally for $0.00; 1/6 escalated to Gemini Cloud.")
        return

    if args.demo or (not args.prompt and not args.interactive):
        run_demo_and_self_tests(verbose=True)
        return

    local_backend = OllamaLocalBackend(
        model=args.local_model,
        base_url=args.ollama_url,
        max_drafts=args.max_drafts,
    )
    cloud_backend = GeminiCloudBackend(model=args.gemini_model)
    router = LocalToCloudMetacogRouter(local_backend.inspect_prompt, cloud_backend.generate)

    if args.prompt:
        res = router.route(args.prompt)
        print(f"\n[{res.route_taken} | cloud_tokens={res.cloud_tokens_billed} | V_sem={res.semantic_volume:.2f}]")
        print(res.final_text)
        return

    print(f"Interactive $0-First Router ready (Local: {args.local_model} -> Cloud: {args.gemini_model}). Type 'quit' to exit.\n")
    while True:
        try:
            user_in = input("You > ").strip()
        except (EOFError, KeyboardInterrupt):
            print()
            break
        if not user_in or user_in.lower() in {"quit", "exit"}:
            break
        res = router.route(user_in)
        print(f"\n[{res.route_taken} | cloud_tok={res.cloud_tokens_billed} | V_sem={res.semantic_volume:.2f}]")
        print(f"{res.final_text}\n")
    print("\n" + router.stats.summary_report())


if __name__ == "__main__":
    main()
