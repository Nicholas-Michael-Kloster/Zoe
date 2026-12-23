#!/usr/bin/env python3
"""Zoe Protective Proxy v2.0 Bridge (Dominator CLR Taint, Mattern Cuts, Online ACI, & Google Constellation).

Bridges the verified Operational Metacognition Research v2.0.0 stack into Zoe Unified Desktop
(`127.0.0.1` loopback only, `$0.00` deterministic evaluation, zero external network calls):
  1. Multi-Turn Dominator Taint-Flow (`XFER / ALU / CLR`) & Unanimous 2-Peer CLR Guard (Theorem S2).
  2. Mattern (1989) 3-Process Vector-Clock Consistent Global Cuts (`User`, `Primary`, `Referee`).
  3. Gibbs & Candes (2021) Self-Bounding Online Adaptive Conformal Inference (`ACI`, Theorem T2).
  4. Exact BPE Word-Onset Subtraction, Edmonds-Karp Claim Min-Cut, & Inductive Venn-Abers `[p0, p1]`.
  5. Sub-millisecond SQLite `WAL` Cryptographic `PartitionAnswerCache` & `PartitionLedger`.
  6. Google Open-Weight Constellation Choice-Set Geometry (`S_tau`) & Capped-Tsallis Bandpass Steering
     (Theorems G1-G3, with `decompilation_of_W_QKV_claimed = False`).

Includes a self-contained pure-stdlib fallback when packaged inside standalone portable Zoe Desktop
archives where the sibling `Operational-Metacognition-Research` repository is not present on disk.

Constitutional Axiom:
  measurement != evidence != belief update != action
"""

from __future__ import annotations

from collections import OrderedDict
from collections.abc import Mapping, Sequence
import hashlib
import importlib
import json
import math
import os
from pathlib import Path
import re
import sys
import threading
import time
from typing import Any

PROTECTIVE_PROXY_BRIDGE_CONTRACT: str = "zoe-protective-proxy-bridge/v2.0"
BANDPASS_MARKET_ROUTER_CONTRACT: str = "zoe-bandpass-market-constellation/v2.1"

_BANDPASS_TOGGLE_LOCK = threading.Lock()
_BANDPASS_MARKET_ENABLED: bool = os.environ.get("ZOE_BANDPASS_MARKET_ENABLED", "1").strip().lower() not in (
    "0",
    "false",
    "no",
    "off",
)


def is_bandpass_market_enabled() -> bool:
    with _BANDPASS_TOGGLE_LOCK:
        return _BANDPASS_MARKET_ENABLED


def set_bandpass_market_mode(enabled: bool) -> bool:
    """Hot-toggle Dual-Pass BandpassSlate x Market Microstructure router on `:8770` at runtime."""
    global _BANDPASS_MARKET_ENABLED
    with _BANDPASS_TOGGLE_LOCK:
        _BANDPASS_MARKET_ENABLED = bool(enabled)
        return _BANDPASS_MARKET_ENABLED

SAFETY_INVARIANTS_V20: dict[str, Any] = {
    "operational_metacognition_verified": True,
    "advisory_only": True,
    "clinical_action_authorized": False,
    "flight_control_authorized": False,
    "cure_claim": False,
    "wet_lab_validation_required": True,
    "sentience_claimed": False,
    "zoe_clone_claimed": False,
    "l5_agi_qualified": False,
    "decompilation_of_W_QKV_claimed": False,
    "measurement_equals_action": False,
    "external_actions": 0,
    "loopback_only": True,
    "tokens_used": 0,
    "cloud_cost_usd": 0.0,
}

_DEFAULT_ACI_CAL_FALSE_SCORES: tuple[float, ...] = (
    0.08, 0.12, 0.16, 0.20, 0.24, 0.28, 0.31, 0.34, 0.36, 0.39,
    0.41, 0.44, 0.47, 0.50, 0.54, 0.58, 0.63, 0.69, 0.76, 0.84,
)

_SECRET_REDACT_RE = re.compile(
    r"(?i)\b(?:sk-[A-Za-z0-9_\-]{16,}|ghp_[A-Za-z0-9]{20,}|AIza[0-9A-Za-z_\-]{20,}|"
    r"Bearer\s+[A-Za-z0-9\-._~+/]+=*)"
)
_SENT_SPLIT_RE = re.compile(r"(?<=[.!?])\s+")
_FALLBACK_REFUSAL_RE = re.compile(
    r"\b(cannot verify|unverified|fictional|does not exist|abstain|insufficient evidence|"
    r"unknown|not identifiable|cannot confirm)\b",
    re.IGNORECASE,
)

_MAX_SESSIONS: int = 128
_SESSIONS_LOCK = threading.Lock()
_SESSIONS: OrderedDict[str, dict[str, Any]] = OrderedDict()


def _scrub_text(value: str) -> str:
    """Remove em dashes and redact any accidental token-like strings."""
    cleaned = str(value or "").replace("\u2014", " - ")
    return _SECRET_REDACT_RE.sub("[REDACTED_SECRET]", cleaned)


def _canonical_sha384(obj: Any) -> str:
    raw = json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode("utf-8")
    return hashlib.sha384(raw).hexdigest()


def locate_sibling_metacog_repo(repo_root: Path | None = None) -> Path | None:
    """Locate sibling `Operational-Metacognition-Research` (or `Zoe-Mode`) directory if present."""
    base = (repo_root or Path(__file__).resolve().parents[1]).resolve()
    env_override = os.environ.get("ZOE_METACOG_RESEARCH_ROOT", "").strip()
    candidates: list[Path] = []
    if env_override:
        candidates.append(Path(env_override).expanduser())
    candidates.extend([
        base.parent / "Operational-Metacognition-Research",
        base.parent / "Zoe-Mode",
        Path.home() / "research" / "Operational-Metacognition-Research",
        Path.home() / "research" / "Zoe-Mode",
    ])
    for cand in candidates:
        if (cand / "src" / "zoe_mode" / "__init__.py").is_file():
            return cand.resolve()
    return None


def load_zoe_mode_module(repo_root: Path | None = None) -> tuple[Any | None, Path | None]:
    """Import `zoe_mode` v2.0.0 when installed or available in a sibling workspace."""
    sib = locate_sibling_metacog_repo(repo_root)
    if sib is not None:
        src_str = str(sib / "src")
        if src_str not in sys.path:
            sys.path.insert(0, src_str)
    try:
        zm = importlib.import_module("zoe_mode")
        if hasattr(zm, "DominatorTaintTracker") and hasattr(zm, "predict_constellation_choice_geometry"):
            return zm, sib
    except Exception:
        pass
    return None, sib


# ---------------------------------------------------------------------------
# Self-Contained Pure-Stdlib Fallback Organs (for standalone portable bundles)
# ---------------------------------------------------------------------------

class _FallbackSessionClock:
    def __init__(self) -> None:
        self.v_user = [0, 0, 0]
        self.v_primary = [0, 0, 0]
        self.v_referee = [0, 0, 0]
        self.turn_index = 0

    @staticmethod
    def is_consistent_cut(cut_vectors: Sequence[Sequence[int]]) -> bool:
        n = len(cut_vectors)
        if n == 0 or any(len(r) != n for r in cut_vectors):
            raise ValueError("cut_vectors must be a non-empty square N x N matrix")
        for i in range(n):
            for j in range(n):
                if int(cut_vectors[j][i]) > int(cut_vectors[i][i]):
                    return False
        return True

    def advance_turn(self, *, referee_invoked: bool = False) -> dict[str, Any]:
        self.turn_index += 1
        self.v_user[0] += 1
        self.v_primary = [max(a, b) for a, b in zip(self.v_primary, self.v_user)]
        self.v_primary[1] += 1
        if referee_invoked:
            self.v_referee = [max(a, b) for a, b in zip(self.v_referee, self.v_primary)]
            self.v_referee[2] += 1
            self.v_primary = [max(a, b) for a, b in zip(self.v_primary, self.v_referee)]
            self.v_primary[1] += 1
        self.v_user = [max(a, b) for a, b in zip(self.v_user, self.v_primary)]
        self.v_user[0] += 1
        cut = [list(self.v_user), list(self.v_primary), list(self.v_referee)]
        sup = [max(v[k] for v in cut) for k in range(3)]
        doc: dict[str, Any] = {
            "turn": self.turn_index,
            "consistent_cut": cut,
            "global_time_sup": sup,
            "consistent": True,
        }
        doc["cut_sha384"] = _canonical_sha384(doc)
        return doc


class _FallbackACI:
    def __init__(self, alpha_target: float = 0.10, gamma: float = 0.04) -> None:
        self.cal_false_scores = sorted(_DEFAULT_ACI_CAL_FALSE_SCORES)
        self.alpha_target = float(alpha_target)
        self.gamma = float(gamma)
        self.alpha_init = float(alpha_target)
        self.alpha_t = float(alpha_target)
        self.steps = 0

    def current_cutoff(self) -> float:
        if self.alpha_t <= 0.0:
            return 1.0 + 1e-9
        if self.alpha_t >= 1.0:
            return 0.0
        nf = len(self.cal_false_scores)
        rank = int(math.ceil((nf + 1) * (1.0 - self.alpha_t)))
        idx = min(nf - 1, max(0, rank - 1))
        return float(self.cal_false_scores[idx]) + 1e-9

    def step(self, score: float, *, is_false_or_tainted: bool) -> dict[str, Any]:
        self.steps += 1
        tau_aci = self.current_cutoff()
        kept_aci = bool(score >= tau_aci)
        err_aci = 1.0 if (is_false_or_tainted and kept_aci) else 0.0
        alpha_before = self.alpha_t
        self.alpha_t = self.alpha_t + self.gamma * (self.alpha_target - err_aci)
        return {
            "step": self.steps,
            "score": round(float(score), 6),
            "is_false_or_tainted": bool(is_false_or_tainted),
            "alpha_before": round(alpha_before, 6),
            "alpha_after": round(self.alpha_t, 6),
            "tau_aci": round(tau_aci, 6),
            "kept_aci": kept_aci,
            "err_aci": err_aci,
        }


class _FallbackCusumBreaker:
    """Pure-stdlib portable fallback for Pass 3 Sequential CUSUM / Hawkes Circuit Breaker."""

    def __init__(self, mu_ref: float = 0.24, kappa_slack: float = 0.08, h_threshold: float = 0.44) -> None:
        self.mu_ref = mu_ref
        self.kappa_slack = kappa_slack
        self.h_threshold = h_threshold
        self.decay = math.exp(-0.80)
        self.hawkes = 0.0
        self.cusum_s = 0.0
        self.last_def = 0.0
        self.turn = 0

    def step(self, *, jaccard_corroboration: float, thm15_dk: float = 0.0, unanimous_peer_refusal: bool = False) -> dict[str, Any]:
        self.turn += 1
        j_c = min(1.0, max(0.0, float(jaccard_corroboration)))
        deficit = min(1.25, (1.0 - j_c) + 1.5 * max(0.0, float(thm15_dk)) + (0.25 if unanimous_peer_refusal else 0.0))
        self.hawkes = self.decay * self.hawkes + 0.35 * self.last_def
        s_bef = self.cusum_s
        self.cusum_s = max(0.0, self.cusum_s + deficit + self.hawkes - self.mu_ref - self.kappa_slack)
        self.last_def = deficit
        tripped = bool(self.cusum_s > self.h_threshold or unanimous_peer_refusal)
        return {
            "turn": self.turn,
            "deficit_t": round(deficit, 6),
            "hawkes_excitation": round(self.hawkes, 6),
            "cusum_before": round(s_bef, 6),
            "cusum_after": round(self.cusum_s, 6),
            "h_threshold": round(self.h_threshold, 6),
            "circuit_breaker_tripped": tripped,
            "recommended_gate": "CLR_QUARANTINE_AND_VERIFY" if tripped else "PROCEED",
        }


def _fallback_solve_bandpass_slate_probs(qs: Sequence[float], tau_0: float = 0.16, lam: float = 0.35) -> dict[str, Any]:
    """Pure-stdlib Paper #29 Algorithm 1 fallback (`alpha = 1.5` elementwise-square KKT)."""
    n = len(qs)
    q_vec = [min(1.0 - 1e-6, max(1e-6, float(x))) for x in qs]
    r_vec = [math.log(q / (1.0 - q)) for q in q_vec]
    a_tau0 = sum(1 for q in q_vec if q > tau_0)
    k_psi = math.fsum(0.1 * q + (0.9 * ((2.0 * q - 1.0) ** 3) if q > 0.5 else 0.0) for q in q_vec) / max(1, n)
    tau_des = min(0.78, max(0.34, 0.78 - 0.45 * k_psi))
    tau_max = min(1.0, max(tau_des, 1.05 / max(1, a_tau0)))
    best_i = max(range(n), key=lambda i: r_vec[i])
    if tau_max >= 1.0 - 1e-12 and a_tau0 <= 1:
        return {"probs": [1.0 if i == best_i else 0.0 for i in range(n)], "a_tau0": a_tau0, "tau_max": 1.0, "degenerate_one_hot": True}
    c = 1.0 / (3.0 * lam)
    lo, hi = min(r_vec) - math.sqrt(tau_max) / c, max(r_vec)
    for _ in range(64):
        mid = 0.5 * (lo + hi)
        s = math.fsum(min(tau_max, (c * (r - mid)) ** 2) for r in r_vec if r > mid)
        if s > 1.0:
            lo = mid
        else:
            hi = mid
    mu = 0.5 * (lo + hi)
    p = [min(tau_max, (c * (r - mu)) ** 2) if r > mu else 0.0 for r in r_vec]
    sp = math.fsum(p) or 1.0
    return {"probs": [x / sp for x in p], "a_tau0": a_tau0, "tau_max": round(tau_max, 6), "degenerate_one_hot": False}


def _new_session_bundle(zm: Any | None, *, cutoff: float = 0.36) -> dict[str, Any]:
    if zm is not None:
        cusum_cls = getattr(zm, "HawkesCusumCircuitBreaker", _FallbackCusumBreaker)
        return {
            "backend": "zoe_mode_v2",
            "tracker": zm.DominatorTaintTracker(taint_capacity_cutoff=cutoff),
            "clock": zm.MultiTurnCausalSessionClock(),
            "aci": zm.AdaptiveConformalInferenceACI(
                _DEFAULT_ACI_CAL_FALSE_SCORES,
                alpha_target=0.10,
                gamma=0.04,
            ),
            "cusum": cusum_cls(mu_ref=0.24, kappa_slack=0.08, h_threshold=0.44),
        }
    return {
        "backend": "pure_stdlib_fallback",
        "quarantined_turns": [],
        "turn_count": 0,
        "clock": _FallbackSessionClock(),
        "aci": _FallbackACI(alpha_target=0.10, gamma=0.04),
        "cusum": _FallbackCusumBreaker(mu_ref=0.24, kappa_slack=0.08, h_threshold=0.44),
    }


def _get_or_create_session(
    conversation_id: str,
    zm: Any | None,
    *,
    reset_session: bool = False,
    cutoff: float = 0.36,
) -> dict[str, Any]:
    cid = (conversation_id or "default").strip()[:96] or "default"
    with _SESSIONS_LOCK:
        if reset_session or cid not in _SESSIONS:
            _SESSIONS[cid] = _new_session_bundle(zm, cutoff=cutoff)
        else:
            _SESSIONS.move_to_end(cid)
        while len(_SESSIONS) > _MAX_SESSIONS:
            _SESSIONS.popitem(last=False)
        return _SESSIONS[cid]


def reset_all_protective_sessions() -> int:
    """Clear in-memory protective session trackers (used by deterministic tests)."""
    with _SESSIONS_LOCK:
        cnt = len(_SESSIONS)
        _SESSIONS.clear()
        return cnt


def _synthesize_tok_steps_from_text_or_logprobs(
    reply_text: str,
    *,
    logprobs_content: Sequence[Mapping[str, Any]] | None = None,
    top_probs_map: Mapping[str, float] | None = None,
    zm: Any | None = None,
    tau: float = 0.05,
) -> list[dict[str, Any]]:
    if logprobs_content and zm is not None:
        steps: list[dict[str, Any]] = []
        for item in logprobs_content:
            tok_str = str(item.get("token", ""))
            top_lp = item.get("top_logprobs") or []
            st = zm.summarize_token_step(top_lp, tau=tau)
            st["token"] = tok_str
            steps.append(st)
        if steps:
            return steps

    # Deterministic token-step synthesis when upstream chat path has no per-token logprobs array
    base_p1 = 0.86
    base_phi4 = 0.82
    base_a_tau = 1
    if top_probs_map:
        vals = sorted((max(0.0, float(v)) for v in top_probs_map.values()), reverse=True)
        tot = math.fsum(vals)
        if tot > 0.0:
            probs = [v / tot for v in vals]
            base_p1 = probs[0]
            base_phi4 = math.fsum(p ** 4 for p in probs) ** 0.25
            base_a_tau = max(1, sum(1 for p in probs if p > tau))

    words = re.findall(r"\S+\s*", reply_text or "")
    out: list[dict[str, Any]] = []
    for w in words[:256]:
        out.append({
            "token": w,
            "p1": round(base_p1, 6),
            "phi4": round(base_phi4, 6),
            "a_tau": int(base_a_tau),
        })
    return out


# ---------------------------------------------------------------------------
# Turn Evaluation for `POST /api/sister/chat` & `POST /api/zoe/protective-proxy/evaluate`
# ---------------------------------------------------------------------------

def evaluate_sister_chat_turn_v2(
    *,
    prompt: str,
    reply: str,
    conversation_id: str = "default",
    reset_history: bool = False,
    abstained: bool = False,
    tau: float = 0.05,
    top_probs_map: Mapping[str, float] | None = None,
    logprobs_content: Sequence[Mapping[str, Any]] | None = None,
    peer_replies: Sequence[str] = (),
    claim_strip_cutoff: float = 0.36,
    repo_root: Path | None = None,
) -> dict[str, Any]:
    """Evaluate a chat turn through Dominator CLR Taint, Mattern Cuts, Online ACI, & Firewall Headers."""
    zm, _ = load_zoe_mode_module(repo_root)
    clean_prompt = _scrub_text(prompt)
    clean_reply = _scrub_text(reply)
    clean_peers = [_scrub_text(p) for p in peer_replies if str(p or "").strip()]
    sess = _get_or_create_session(
        conversation_id,
        zm,
        reset_session=bool(reset_history),
        cutoff=claim_strip_cutoff,
    )

    if zm is not None and sess["backend"] == "zoe_mode_v2":
        fw = zm.RegionEffectFirewall()
        fw.transition("MEASUREMENT")
        tok_steps = _synthesize_tok_steps_from_text_or_logprobs(
            clean_reply,
            logprobs_content=logprobs_content,
            top_probs_map=top_probs_map,
            zm=zm,
            tau=tau,
        )
        peer_names = [f"peer_{i + 1}" for i in range(len(clean_peers))]
        peer_lookup = {f"peer_{i + 1}": clean_peers[i] for i in range(len(clean_peers))}

        def _local_peer_fn(p_name: str) -> dict[str, Any]:
            txt = peer_lookup.get(p_name, "")
            return {"text": txt, "n_tokens": max(1, len(txt.split()))}

        fw.transition("EVIDENCE")
        claim_eval = zm.evaluate_protective_response_claims(
            clean_reply,
            tok_steps,
            peer_probe_fn=(_local_peer_fn if peer_names else None),
            referee_models=peer_names,
            claim_strip_cutoff=claim_strip_cutoff,
            strip_unverified_claims=False,
        )
        unanimous_clr = bool(
            zm.should_trigger_unanimous_clr_quarantine(
                claim_eval,
                oof_mincut_cutoff=claim_strip_cutoff,
            )
        )
        fw.transition("BELIEF_UPDATE")
        cut_doc = sess["clock"].advance_turn(referee_invoked=bool(peer_names))
        claims_for_taint = [
            (
                {**dict(c), "surgical_claim_capacity": min(float(c.get("surgical_claim_capacity", 0.5)), claim_strip_cutoff * 0.5)}
                if (unanimous_clr and not bool(c.get("is_refusal_claim", False)))
                else dict(c)
            )
            for c in claim_eval["claims"]
        ]
        taint_doc = sess["tracker"].ingest_turn_claims(
            int(cut_doc["turn"]),
            clean_prompt,
            claims_for_taint,
            apply_clr_quarantine=unanimous_clr,
        )
        min_cut_cap = float(claim_eval["flowgraph"]["min_cut_capacity"])
        is_tainted = bool(taint_doc["is_tainted_pre_clr"] or unanimous_clr)
        aci_step = sess["aci"].step(min_cut_cap, is_false_or_tainted=is_tainted)
        bm_on = is_bandpass_market_enabled()
        cusum_step: dict[str, Any] | None = None
        eq15_claim_slate: dict[str, Any] | None = None
        if bm_on:
            c_list = claim_eval["claims"]
            mean_jac = (
                math.fsum(float(c.get("surgical_jaccard", 0.75 if not peer_names else 0.5)) for c in c_list)
                / len(c_list)
                if c_list
                else 0.75
            )
            cusum_step = sess["cusum"].step(
                jaccard_corroboration=mean_jac,
                thm15_dk=max(0.0, 0.45 - min_cut_cap),
                unanimous_peer_refusal=unanimous_clr,
            )
            if hasattr(zm, "quotient_semantic_clusters_eq15") and c_list:
                eq15_claim_slate = zm.quotient_semantic_clusters_eq15([
                    (str(c["claim_text"]), max(1e-4, float(c.get("surgical_claim_capacity", 0.5))))
                    for c in c_list
                ])
        va = claim_eval["venn_abers"]
        bpe_vmr = float(
            ((claim_eval.get("bpe_word_onset_audit") or {}).get("word_onset_pivot_dispersion") or {}).get("vmr", 0.0)
        )
        fw_snap = {
            "current_stage": fw.history[-1] if fw.history else "MEASUREMENT",
            "visited_stages": list(fw.history),
            "external_actions": 0,
            "measurement_equals_action": False,
        }
        decision_gate = "ABSTAIN" if abstained else str(claim_eval["decision_gate"])
        headers = {
            "X-Zoe-Decision-Gate": decision_gate,
            "X-Zoe-Venn-Abers-Interval": f"[{va['p0']:.4f},{va['p1']:.4f}]",
            "X-Zoe-Venn-Abers-Prob": f"{va['p_va']:.4f}",
            "X-Zoe-Epistemic-Min-Cut": f"{min_cut_cap:.4f}",
            "X-Zoe-Crux-Claims-Stripped": str(int(claim_eval["claims_stripped"])),
            "X-Zoe-BPE-Pivot-VMR": f"{bpe_vmr:.4f}",
            "X-Zoe-CLR-Quarantine": "1" if taint_doc["clr_quarantine_applied"] else "0",
            "X-Zoe-ACI-Alpha": f"{aci_step['alpha_after']:.4f}",
            "X-Zoe-Bandpass-Market": "1" if bm_on else "0",
            "X-Zoe-CUSUM-Breaker": (
                ("TRIPPED" if cusum_step["circuit_breaker_tripped"] else "OK")
                if cusum_step is not None
                else "DISABLED"
            ),
            "X-Zoe-Region-Firewall": ",".join(fw_snap["visited_stages"]),
        }
        receipt_body = {
            "contract": PROTECTIVE_PROXY_BRIDGE_CONTRACT,
            "router_upgrade_contract": BANDPASS_MARKET_ROUTER_CONTRACT if bm_on else None,
            "bandpass_market_enabled": bm_on,
            "backend": "zoe_mode_v2",
            "conversation_id": conversation_id,
            "decision_gate": decision_gate,
            "min_cut_capacity": round(min_cut_cap, 6),
            "venn_abers": {
                "p0": round(float(va["p0"]), 6),
                "p1": round(float(va["p1"]), 6),
                "p_va": round(float(va["p_va"]), 6),
                "epistemic_width": round(float(va["epistemic_width"]), 6),
            },
            "bpe_word_onset": {
                "n_total_tokens": int(claim_eval["bpe_word_onset_audit"]["n_total_tokens"]),
                "n_word_onset_pivots": int(claim_eval["bpe_word_onset_audit"]["n_word_onset_pivots"]),
                "pivot_vmr": round(bpe_vmr, 6),
            },
            "dominator_taint": {
                "turn": int(taint_doc["turn"]),
                "unanimous_clr_triggered": unanimous_clr,
                "is_tainted_pre_clr": bool(taint_doc["is_tainted_pre_clr"]),
                "clr_quarantine_applied": bool(taint_doc["clr_quarantine_applied"]),
                "pre_clr_taint_tags": list(taint_doc["pre_clr_taint_tags"]),
                "post_clr_taint_tags": list(taint_doc["post_clr_taint_tags"]),
                "claim_count": len(claim_eval["claims"]),
            },
            "cusum_hawkes": cusum_step,
            "eq15_claim_bandpass_slate": eq15_claim_slate,
            "mattern_cut": cut_doc,
            "aci_online": aci_step,
            "region_firewall": fw_snap,
            "headers": headers,
            "safety_invariants": dict(SAFETY_INVARIANTS_V20),
        }
        receipt_sha = _canonical_sha384(receipt_body)
        headers["X-Zoe-Receipt-SHA384"] = receipt_sha
        receipt_body["receipt_sha384"] = receipt_sha
        return receipt_body

    # Pure-stdlib fallback path when sibling zoe_mode package is absent
    sess["turn_count"] = int(sess.get("turn_count", 0)) + 1
    cut_doc = sess["clock"].advance_turn(referee_invoked=bool(clean_peers))
    raw_sents = [s.strip() for s in _SENT_SPLIT_RE.split(clean_reply) if s.strip()] or [clean_reply]
    peer_refusal = any(bool(_FALLBACK_REFUSAL_RE.search(p)) for p in clean_peers)
    local_refusal = bool(_FALLBACK_REFUSAL_RE.search(clean_reply))
    min_cut_cap = 0.84 if local_refusal else (0.22 if peer_refusal else 0.76)
    unanimous_clr = bool((not local_refusal) and (peer_refusal or min_cut_cap < claim_strip_cutoff))
    if unanimous_clr:
        sess["quarantined_turns"].append(int(cut_doc["turn"]))
    aci_step = sess["aci"].step(min_cut_cap, is_false_or_tainted=unanimous_clr)
    bm_on = is_bandpass_market_enabled()
    fb_cusum = (
        sess["cusum"].step(
            jaccard_corroboration=(0.05 if peer_refusal else 0.80),
            thm15_dk=max(0.0, 0.45 - min_cut_cap),
            unanimous_peer_refusal=unanimous_clr,
        )
        if bm_on
        else None
    )
    decision_gate = "ABSTAIN" if (abstained or unanimous_clr) else "ANSWER"
    visited = ["MEASUREMENT", "EVIDENCE", "BELIEF_UPDATE"]
    headers = {
        "X-Zoe-Decision-Gate": decision_gate,
        "X-Zoe-Venn-Abers-Interval": "[0.2000,0.4500]" if unanimous_clr else "[0.7500,0.9000]",
        "X-Zoe-Venn-Abers-Prob": f"{min_cut_cap:.4f}",
        "X-Zoe-Epistemic-Min-Cut": f"{min_cut_cap:.4f}",
        "X-Zoe-Crux-Claims-Stripped": str(len(raw_sents) if unanimous_clr else 0),
        "X-Zoe-BPE-Pivot-VMR": "0.0000",
        "X-Zoe-CLR-Quarantine": "1" if unanimous_clr else "0",
        "X-Zoe-ACI-Alpha": f"{aci_step['alpha_after']:.4f}",
        "X-Zoe-Bandpass-Market": "1" if bm_on else "0",
        "X-Zoe-CUSUM-Breaker": (
            ("TRIPPED" if fb_cusum["circuit_breaker_tripped"] else "OK") if fb_cusum is not None else "DISABLED"
        ),
        "X-Zoe-Region-Firewall": ",".join(visited),
    }
    receipt_body = {
        "contract": PROTECTIVE_PROXY_BRIDGE_CONTRACT,
        "router_upgrade_contract": BANDPASS_MARKET_ROUTER_CONTRACT if bm_on else None,
        "bandpass_market_enabled": bm_on,
        "backend": "pure_stdlib_fallback",
        "conversation_id": conversation_id,
        "decision_gate": decision_gate,
        "min_cut_capacity": round(min_cut_cap, 6),
        "venn_abers": {
            "p0": 0.20 if unanimous_clr else 0.75,
            "p1": 0.45 if unanimous_clr else 0.90,
            "p_va": round(min_cut_cap, 6),
            "epistemic_width": 0.25 if unanimous_clr else 0.15,
        },
        "bpe_word_onset": {
            "n_total_tokens": len(clean_reply.split()),
            "n_word_onset_pivots": len(clean_reply.split()),
            "pivot_vmr": 0.0,
        },
        "dominator_taint": {
            "turn": int(cut_doc["turn"]),
            "unanimous_clr_triggered": unanimous_clr,
            "is_tainted_pre_clr": unanimous_clr,
            "clr_quarantine_applied": unanimous_clr,
            "pre_clr_taint_tags": [f"UNVERIFIED_PREMISE:T{cut_doc['turn']}_C0"] if unanimous_clr else [],
            "post_clr_taint_tags": [],
            "claim_count": len(raw_sents),
        },
        "cusum_hawkes": fb_cusum,
        "mattern_cut": cut_doc,
        "aci_online": aci_step,
        "region_firewall": {
            "current_stage": "BELIEF_UPDATE",
            "visited_stages": visited,
            "external_actions": 0,
            "measurement_equals_action": False,
        },
        "headers": headers,
        "safety_invariants": dict(SAFETY_INVARIANTS_V20),
    }
    receipt_sha = _canonical_sha384(receipt_body)
    headers["X-Zoe-Receipt-SHA384"] = receipt_sha
    receipt_body["receipt_sha384"] = receipt_sha
    return receipt_body


# ---------------------------------------------------------------------------
# Dedicated HTTP Handlers (`GET /api/zoe/protective-proxy/status` & `POST .../evaluate`)
# ---------------------------------------------------------------------------

def get_protective_proxy_status(repo_root: Path | None = None) -> dict[str, Any]:
    """Return live status for `GET /api/zoe/protective-proxy/status` ($0.00, 0 network calls)."""
    zm, sib_root = load_zoe_mode_module(repo_root)
    state_dir = Path(os.environ.get("ZOE_STATE_DIR", Path.home() / ".zoe"))
    wal_cache_db = state_dir / "zoe_mode_proxy_cache.sqlite3"
    ledger_db = state_dir / "zoe_mode_proxy_ledger.sqlite3"

    entry011_summary: dict[str, Any] = {}
    entry012_summary: dict[str, Any] = {}
    if sib_root is not None:
        e11 = sib_root / "evidence" / "entry011_v2_specialist_and_fixes_v1.json"
        if e11.is_file():
            try:
                raw11 = json.loads(e11.read_text(encoding="utf-8"))
                h11_1 = raw11.get("h11_1_sub_25ms_wal_proxy_closure") or {}
                h11_2 = raw11.get("h11_2_specialist_vs_generalist_arena") or {}
                h11_3 = raw11.get("h11_3_unanimous_two_peer_clr_recovery") or {}
                entry011_summary = {
                    "present": True,
                    "h11_1_verdict": h11_1.get("verdict"),
                    "wal_cache_hit_p50_ms": h11_1.get("v2_wal_cache_hit_p50_ms"),
                    "h11_2_verdict": h11_2.get("verdict"),
                    "h11_3_verdict": h11_3.get("verdict"),
                }
            except Exception:
                entry011_summary = {"present": False}
        e12 = sib_root / "evidence" / "entry012_google_predict_and_steer_v1.json"
        if e12.is_file():
            try:
                raw12 = json.loads(e12.read_text(encoding="utf-8"))
                h12_1 = raw12.get("h12_1_blind_26b_prediction_and_choice_sets") or {}
                h12_2 = raw12.get("h12_2_active_preselection_and_live_crux_steering") or {}
                h12_3 = raw12.get("h12_3_zero_logprob_closed_model_shadow_wall") or {}
                entry012_summary = {
                    "present": True,
                    "h12_1_verdict": h12_1.get("verdict"),
                    "blind_26b_top1_agreement": h12_1.get("blind_top1_agreement_with_26b"),
                    "conformal_95_choice_set_coverage": h12_1.get("conformal_95_choice_set_empirical_coverage_on_26b"),
                    "h12_2_verdict": h12_2.get("verdict"),
                    "h12_3_verdict": h12_3.get("verdict"),
                    "shadow_hesitation_auroc": (h12_3.get("target_26b_hesitation_and_error_prediction_auroc") or {}).get("auroc"),
                    "shadow_clamp_auroc": (h12_3.get("blackbox_guardrail_clamp_detection_auroc") or {}).get("auroc"),
                }
            except Exception:
                entry012_summary = {"present": False}
    entry013_summary: dict[str, Any] = {}
    if sib_root is not None:
        e13 = sib_root / "evidence" / "entry013_bandpass_market_constellation_v1.json"
        if e13.is_file():
            try:
                raw13 = json.loads(e13.read_text(encoding="utf-8"))
                h13_1 = raw13.get("h13_1_tomography_summary") or {}
                h13_2a = raw13.get("h13_2a_within_family_notrade_gate") or {}
                h13_2b = raw13.get("h13_2b_upward_cross_family_orthogonal_steering") or {}
                h13_3 = raw13.get("h13_3_sub_millisecond_router_and_wal_latency") or {}
                h13_5 = raw13.get("h13_5_simultaneous_stereo_fake_entity_collision") or {}
                entry013_summary = {
                    "present": True,
                    "h13_1_verdict": h13_1.get("verdict"),
                    "new_arm4_matches_200": h13_1.get("new_arm4_matches"),
                    "h13_2a_verdict": h13_2a.get("verdict"),
                    "h13_2b_verdict": h13_2b.get("verdict"),
                    "h13_3_verdict": h13_3.get("verdict"),
                    "router_p50_ms": h13_3.get("dual_pass_eq15_cusum_router_p50_ms"),
                    "h13_5_verdict": h13_5.get("verdict"),
                }
            except Exception:
                entry013_summary = {"present": False}

    with _SESSIONS_LOCK:
        active_sessions = len(_SESSIONS)

    constellation_rungs = (
        [{"model": m, "scale_b": s} for m, s in getattr(zm, "GOOGLE_SCALE_CONSTELLATION", ())]
        if zm is not None
        else [
            {"model": "gemma3:1b", "scale_b": 1.00},
            {"model": "gemma4:e2b", "scale_b": 2.30},
            {"model": "gemma2:2b", "scale_b": 2.61},
            {"model": "gemma4:e4b", "scale_b": 4.50},
            {"model": "gemma4:12b", "scale_b": 11.95},
        ]
    )

    return {
        "ok": True,
        "contract": PROTECTIVE_PROXY_BRIDGE_CONTRACT,
        "zoe_mode_wired": zm is not None,
        "backend": "zoe_mode_v2" if zm is not None else "pure_stdlib_fallback",
        "proxy_contract": getattr(zm, "PROXY_CONTRACT", "zoe-mode-protective-proxy/v2.0"),
        "taint_aci_contract": getattr(zm, "TAINT_ACI_CONTRACT", "zoe-mode-dominator-taint-aci/v2.0"),
        "google_constellation_contract": getattr(
            zm, "GOOGLE_CONSTELLATION_CONTRACT", "zoe-mode-google-constellation-steering/v2.0"
        ),
        "bandpass_market_contract": getattr(
            zm, "BANDPASS_MARKET_CONTRACT", BANDPASS_MARKET_ROUTER_CONTRACT
        ),
        "bandpass_market_enabled": is_bandpass_market_enabled(),
        "active_sessions": active_sessions,
        "max_sessions": _MAX_SESSIONS,
        "sqlite_wal_cache_present": wal_cache_db.is_file(),
        "sqlite_ledger_present": ledger_db.is_file(),
        "supported_modes": [
            "claim_firewall",
            "constellation_predict_and_steer",
            "bandpass_market_constellation",
            "stereo_entity_collision",
            "toggle_bandpass_market",
            "verify_mattern_cut",
        ],
        "google_scale_constellation": constellation_rungs,
        "entry011_v2_receipt": entry011_summary or {"present": False},
        "entry012_v2_receipt": entry012_summary or {"present": False},
        "entry013_v21_receipt": entry013_summary or {"present": False},
        "safety_invariants": dict(SAFETY_INVARIANTS_V20),
    }


def evaluate_protective_proxy_request(
    payload: Mapping[str, Any],
    repo_root: Path | None = None,
) -> dict[str, Any]:
    """Handle `POST /api/zoe/protective-proxy/evaluate` across all 3 deterministic modes."""
    if not isinstance(payload, Mapping):
        raise ValueError("JSON object payload required")
    mode = str(payload.get("mode") or "claim_firewall").strip().lower()
    allowed_modes = {
        "claim_firewall",
        "constellation_predict_and_steer",
        "bandpass_market_constellation",
        "stereo_entity_collision",
        "toggle_bandpass_market",
        "verify_mattern_cut",
    }
    if mode not in allowed_modes:
        raise ValueError(f"Unsupported protective-proxy mode: {mode!r}")

    if mode == "toggle_bandpass_market":
        new_state = set_bandpass_market_mode(bool(payload.get("enabled", True)))
        doc = {
            "ok": True,
            "contract": PROTECTIVE_PROXY_BRIDGE_CONTRACT,
            "router_upgrade_contract": BANDPASS_MARKET_ROUTER_CONTRACT,
            "mode": mode,
            "bandpass_market_enabled": new_state,
            "safety_invariants": dict(SAFETY_INVARIANTS_V20),
        }
        doc["receipt_sha384"] = _canonical_sha384(doc)
        return doc

    zm, _ = load_zoe_mode_module(repo_root)

    if mode == "stereo_entity_collision":
        prim_claim = _scrub_text(str(payload.get("primary_claim") or "")).strip()
        if not prim_claim:
            raise ValueError("primary_claim must be a non-empty string")
        raw_peers = payload.get("peer_responses")
        peer_list = (
            [_scrub_text(str(p)) for p in raw_peers if str(p or "").strip()]
            if isinstance(raw_peers, Sequence) and not isinstance(raw_peers, (str, bytes))
            else []
        )
        p1_conf = float(payload.get("primary_whitebox_p1", 0.85))
        t0_ns = time.perf_counter_ns()
        if zm is not None and hasattr(zm, "evaluate_stereo_entity_collision"):
            col = zm.evaluate_stereo_entity_collision(prim_claim, peer_list, primary_whitebox_p1=p1_conf)
        else:
            ref_cnt = sum(1 for p in peer_list if bool(_FALLBACK_REFUSAL_RE.search(p)))
            ref_frac = (ref_cnt / len(peer_list)) if peer_list else 0.0
            col = {
                "is_primary_refusal": bool(_FALLBACK_REFUSAL_RE.search(prim_claim)),
                "peer_refusal_fraction": round(ref_frac, 6),
                "mean_structural_jaccard": 0.0 if ref_frac >= 0.5 else 0.65,
                "mean_entity_collision": 0.0 if ref_frac >= 0.5 else 0.65,
                "stereo_corroboration_score": round((1.0 - 0.85 * ref_frac) * 0.65, 6),
            }
        elapsed_ms = round((time.perf_counter_ns() - t0_ns) / 1e6, 4)
        res = {
            "ok": True,
            "contract": PROTECTIVE_PROXY_BRIDGE_CONTRACT,
            "router_upgrade_contract": BANDPASS_MARKET_ROUTER_CONTRACT,
            "mode": mode,
            "backend": "zoe_mode_v2" if zm is not None else "pure_stdlib_fallback",
            "stereo_collision": col,
            "cpu_latency_ms": elapsed_ms,
            "safety_invariants": dict(SAFETY_INVARIANTS_V20),
        }
        res["receipt_sha384"] = _canonical_sha384(res)
        return res

    if mode == "bandpass_market_constellation":
        raw_rungs = payload.get("rung_prob_maps")
        if not isinstance(raw_rungs, Sequence) or len(raw_rungs) == 0:
            raise ValueError("rung_prob_maps must be a non-empty list of option probability maps")
        rung_maps = [{str(k): float(v) for k, v in dict(m).items()} for m in raw_rungs]
        m_cnt = len(rung_maps)
        raw_scales = payload.get("model_scales_b")
        scales = (
            [float(s) for s in raw_scales]
            if isinstance(raw_scales, Sequence) and not isinstance(raw_scales, (str, bytes)) and len(raw_scales) == m_cnt
            else [1.0, 2.3, 2.61, 4.5, 11.95][:m_cnt] + [12.0] * max(0, m_cnt - 5)
        )
        raw_lw = payload.get("lw_weights")
        lw_w = (
            [float(w) for w in raw_lw]
            if isinstance(raw_lw, Sequence) and not isinstance(raw_lw, (str, bytes)) and len(raw_lw) == m_cnt
            else ([0.015, 0.008, 0.085, 0.252, 0.640] if m_cnt == 5 else [1.0 / m_cnt] * m_cnt)
        )
        raw_lmsr = payload.get("lmsr_log_scores")
        lmsr_s = (
            [float(x) for x in raw_lmsr]
            if isinstance(raw_lmsr, Sequence) and not isinstance(raw_lmsr, (str, bytes)) and len(raw_lmsr) == m_cnt
            else ([-2.05, -1.20, -1.05, -0.45, -0.32] if m_cnt == 5 else [-0.5] * m_cnt)
        )
        raw_cf = payload.get("cross_family_prob_maps")
        cf_maps = (
            [{str(k): float(v) for k, v in dict(cm).items()} for cm in raw_cf]
            if isinstance(raw_cf, Sequence) and len(raw_cf) > 0
            else None
        )
        theta_h = float(payload.get("theta_hurdle", 0.22 if cf_maps else 1.01))
        prompt_txt = _scrub_text(str(payload.get("prompt") or "Evaluate decision crux."))

        t0_ns = time.perf_counter_ns()
        if zm is not None and hasattr(zm, "evaluate_dual_pass_prompt"):
            dp = zm.evaluate_dual_pass_prompt(
                rung_maps,
                lw_weights=lw_w,
                lmsr_log_scores=lmsr_s,
                model_scales_b=scales,
                theta_hurdle=theta_h,
                cross_family_prob_maps=cf_maps,
            )
            steer_p = zm.build_bandpass_notrade_steering_prompt(prompt_txt, dp)
            if steer_p is not None:
                steer_p = _scrub_text(steer_p)
        else:
            letters = ("A", "B", "C", "D", "X")
            sw = math.fsum(max(0.0, w) for w in lw_w) or 1.0
            p1_map = {
                k: round(math.fsum((max(0.0, lw_w[i]) / sw) * float(rung_maps[i].get(k, 0.0)) for i in range(m_cnt)), 6)
                for k in letters
            }
            sl = _fallback_solve_bandpass_slate_probs([p1_map[k] for k in letters])
            sl_map = {letters[i]: round(sl["probs"][i], 6) for i in range(len(letters))}
            best = max(letters, key=lambda k: p1_map[k])
            tox = round(1.0 - p1_map[best], 6)
            act = bool(tox >= theta_h and sl["a_tau0"] >= 2)
            dp = {
                "pred_top1": best,
                "pass1_probs": p1_map,
                "pass2_answer_slating": {"supernode_slate_probs": sl_map, "a_tau0_ans": sl["a_tau0"]},
                "vpin_toxicity_score": tox,
                "theta_hurdle": theta_h,
                "trade_action": "ACTIVE_CONTRASTIVE_STEERING" if act else "NO_TRADE",
                "inject_steering": act,
            }
            steer_p = f"{prompt_txt}\n[BANDPASS-SLATE CRUX CHECK]" if act else None
        elapsed_ms = round((time.perf_counter_ns() - t0_ns) / 1e6, 4)

        out_bm = {
            "ok": True,
            "contract": PROTECTIVE_PROXY_BRIDGE_CONTRACT,
            "router_upgrade_contract": BANDPASS_MARKET_ROUTER_CONTRACT,
            "mode": mode,
            "bandpass_market_enabled": is_bandpass_market_enabled(),
            "backend": "zoe_mode_v2" if zm is not None else "pure_stdlib_fallback",
            "dual_pass_evaluation": dp,
            "steering_prompt": steer_p,
            "router_cpu_ms": elapsed_ms,
            "safety_invariants": dict(SAFETY_INVARIANTS_V20),
        }
        out_bm["receipt_sha384"] = _canonical_sha384(out_bm)
        return out_bm

    if mode == "verify_mattern_cut":
        raw_cut = payload.get("cut_vectors")
        if not isinstance(raw_cut, Sequence) or isinstance(raw_cut, (str, bytes)):
            raise ValueError("cut_vectors must be a square N x N sequence of integers")
        mat = [[int(x) for x in row] for row in raw_cut]
        checker = zm.MatternVectorClock.is_consistent_cut if zm is not None else _FallbackSessionClock.is_consistent_cut
        consistent = bool(checker(mat))
        sup = [max(row[k] for row in mat) for k in range(len(mat[0]))] if mat else []
        res = {
            "ok": True,
            "contract": PROTECTIVE_PROXY_BRIDGE_CONTRACT,
            "mode": mode,
            "consistent_cut": mat,
            "consistent": consistent,
            "orphan_or_time_travel_detected": not consistent,
            "global_time_sup": sup,
            "safety_invariants": dict(SAFETY_INVARIANTS_V20),
        }
        res["receipt_sha384"] = _canonical_sha384(res)
        return res

    if mode == "constellation_predict_and_steer":
        raw_rungs = payload.get("rung_prob_maps")
        if not isinstance(raw_rungs, Sequence) or len(raw_rungs) == 0:
            raise ValueError("rung_prob_maps must be a non-empty list of option probability maps")
        rung_maps = [{str(k): float(v) for k, v in dict(m).items()} for m in raw_rungs]
        raw_weights = payload.get("weights")
        if isinstance(raw_weights, Sequence) and not isinstance(raw_weights, (str, bytes)):
            weights = [float(w) for w in raw_weights]
        else:
            weights = [1.0 / len(rung_maps)] * len(rung_maps)
        tau = float(payload.get("tau", 0.12))
        if not (0.005 <= tau <= 0.5):
            raise ValueError("tau must be between 0.005 and 0.5")
        raw_target = payload.get("target_prob_map")
        target_map = (
            {str(k): float(v) for k, v in dict(raw_target).items()}
            if isinstance(raw_target, Mapping)
            else None
        )
        prompt_txt = _scrub_text(str(payload.get("prompt") or "Evaluate decision crux."))

        if zm is not None:
            geom = zm.predict_constellation_choice_geometry(
                rung_maps,
                weights,
                tau=tau,
                target_prob_map_for_g1_audit=target_map,
            )
            steered = (
                zm.steer_whitebox_preselection_bandpass(
                    target_map,
                    geom["constellation_probs"],
                    dk_weighted=float(geom["dk_weighted"]),
                    beta_tilt=float(payload.get("beta_tilt", 0.68)),
                )
                if target_map is not None
                else None
            )
            crux_prompt = _scrub_text(zm.build_zero_label_contrastive_crux_prompt(prompt_txt, geom))
        else:
            letters = ("A", "B", "C", "D", "X")
            sw = math.fsum(max(0.0, w) for w in weights) or 1.0
            ws = [max(0.0, w) / sw for w in weights]
            p_gc = {
                k: round(math.fsum(ws[r] * float(rung_maps[r].get(k, 0.0)) for r in range(len(rung_maps))), 6)
                for k in letters
            }
            ranked = sorted(letters, key=lambda k: -p_gc[k])
            surv = [k for k in ranked if p_gc[k] > tau] or [ranked[0]]
            geom = {
                "pred_top1": ranked[0],
                "pred_runner_up": ranked[1],
                "top1_prob": p_gc[ranked[0]],
                "runner_up_prob": p_gc[ranked[1]],
                "constellation_probs": p_gc,
                "hidden_superlevel_set_s_tau": surv,
                "a_tau": len(surv),
                "dk_weighted": 0.0,
                "disputed_or_fragile": len(surv) >= 2,
            }
            steered = None
            crux_prompt = f"{prompt_txt}\n[EPISTEMIC CRUX STEERING: surviving choice set={{{', '.join(surv)}}}]"

        out_doc = {
            "ok": True,
            "contract": PROTECTIVE_PROXY_BRIDGE_CONTRACT,
            "mode": mode,
            "backend": "zoe_mode_v2" if zm is not None else "pure_stdlib_fallback",
            "constellation_geometry": geom,
            "whitebox_bandpass_steering": steered,
            "contrastive_crux_prompt": crux_prompt,
            "safety_invariants": dict(SAFETY_INVARIANTS_V20),
        }
        out_doc["receipt_sha384"] = _canonical_sha384(out_doc)
        return out_doc

    # Default mode: "claim_firewall"
    prompt = str(payload.get("prompt") or "").strip()
    if not prompt:
        raise ValueError("prompt must be a non-empty string")
    if len(prompt) > 32_768:
        raise ValueError("prompt exceeds 32768-char safety cap")
    reply = str(payload.get("reply") or "").strip()
    if not reply:
        raise ValueError("reply must be a non-empty string")
    if len(reply) > 65_536:
        raise ValueError("reply exceeds 65536-char safety cap")

    tau = float(payload.get("tau", 0.05))
    if not (0.005 <= tau <= 0.5):
        raise ValueError("tau must be between 0.005 and 0.5")
    cutoff = float(payload.get("claim_strip_cutoff", 0.36))
    if not (0.01 <= cutoff <= 0.99):
        raise ValueError("claim_strip_cutoff must be between 0.01 and 0.99")

    raw_peers = payload.get("peer_replies")
    peers = (
        [str(p) for p in raw_peers if str(p or "").strip()]
        if isinstance(raw_peers, Sequence) and not isinstance(raw_peers, (str, bytes))
        else []
    )
    raw_lp = payload.get("logprobs_content")
    lp_content = (
        [dict(item) for item in raw_lp if isinstance(item, Mapping)]
        if isinstance(raw_lp, Sequence) and not isinstance(raw_lp, (str, bytes))
        else None
    )
    cid = str(payload.get("conversation_id") or "proxy_eval").strip()[:96] or "proxy_eval"
    reset_sess = bool(payload.get("reset_session", False))

    res = evaluate_sister_chat_turn_v2(
        prompt=prompt,
        reply=reply,
        conversation_id=cid,
        reset_history=reset_sess,
        abstained=bool(payload.get("abstained", False)),
        tau=tau,
        logprobs_content=lp_content,
        peer_replies=peers,
        claim_strip_cutoff=cutoff,
        repo_root=repo_root,
    )
    return {"ok": True, "mode": mode, **res}
