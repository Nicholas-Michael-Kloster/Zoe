"""Amazon FMR Ergo (1.1T MoE / 1M Context) BYO Super-Cortex & Sleep-Consolidation Bridge.

Integrates directly (read-only) with `guiai-lab/guiai/gem/ergo_byo_provider.py`:
  - Strict $0.00 offline default via Eliza (0, 1) + Sage (-1, 1) whenever
    `allow_byo_network=False` or no BYO credentials are configured.
  - Kevlar CDR fail-closed gating (`fail_closed=True`) + secret egress redaction
    before any outbound BYO request is constructed or sent.
  - Supports OpenRouter, Amazon Bedrock (zero data retention), and self-hosted
    vLLM / SGLang (`Amazon-FMR/Ergo` / `Ergo-dspark`).
"""

from __future__ import annotations

from collections.abc import Callable, Mapping
from dataclasses import asdict, dataclass
import json
from pathlib import Path
import sys
from typing import Any

from .nervous_system import (
    REST_FATIGUE_THRESHOLD,
    SLEEP_FATIGUE_THRESHOLD,
    CircadianState,
    kloster_a_tau,
)
from .provenance import build_sha384_receipt, canonical_json_bytes

_MONO_ROOT = Path(__file__).resolve().parents[3]
_GUIAI_LAB_DIR = _MONO_ROOT / "guiai-lab"
if _GUIAI_LAB_DIR.is_dir() and str(_GUIAI_LAB_DIR) not in sys.path:
    sys.path.insert(0, str(_GUIAI_LAB_DIR))

from guiai.gem.ergo_byo_provider import (  # noqa: E402
    DEFAULT_OFFLINE_TIER,
    ERGO_ACTIVE_PARAMETERS,
    ERGO_CONTEXT_TOKENS,
    ERGO_MODEL_FAMILY,
    ERGO_PROVIDER_CONTRACT,
    ERGO_ROUTING_ARCH,
    ERGO_TOTAL_PARAMETERS,
    build_ergo_gated_payload,
    constitutional_ergo_envelope,
    invoke_ergo_byo,
    redact_secrets,
    resolve_ergo_byo_profile,
    validate_ergo_endpoint,
)

try:
    from .constants import CONSTITUTIONAL_FLAGS as _BASE_FLAGS
    from .constants import CONTRACT_ID
except ImportError:  # pragma: no cover - fallback before M1 constants.py lands
    CONTRACT_ID = "zoe-cephalopod-embodiment/v1"
    _BASE_FLAGS = {
        "advisory_only": True,
        "clinical_action_authorized": False,
        "cure_claim": False,
        "wet_lab_validation_required": True,
        "sentience_claimed": False,
        "zoe_clone_claimed": False,
        "l5_agi_qualified": False,
        "experimental_only": True,
        "external_actions": 0,
        "cloud_tokens_used": 0,
        "ai_branding_on_zoe": False,
        "brand_identity": "Creative Intelligence",
    }

DEFAULT_COMPLEXITY_THRESHOLD: float = 0.72


@dataclass(frozen=True)
class ErgoOffloadDecision:
    """Arbitrated decision on local $0.00 Eliza/Sage vs Amazon Ergo BYO offload."""

    should_offload: bool
    trigger_reason: str
    active_tier: str
    estimated_tokens: int
    cloud_cost_usd: float


def _sanitize_text(text: str) -> tuple[str, list[str]]:
    redacted, cats = redact_secrets(text or "")
    return redacted.replace("\u2014", ","), cats


def _estimate_tokens(prompt: str, context_text: str = "") -> int:
    clean_p, _ = _sanitize_text(prompt)
    clean_c, _ = _sanitize_text(context_text)
    return max(1, (len(clean_p) + len(clean_c) + 320) // 4)


def _extract_usage_tokens(resp_obj: Mapping[str, Any] | None, fallback_tokens: int) -> tuple[int, float]:
    """Derive token count from response usage when present, else zero_bluff_gate estimate."""
    if not isinstance(resp_obj, Mapping):
        return int(fallback_tokens), 0.0
    usage = resp_obj.get("usage")
    if isinstance(usage, Mapping):
        total = usage.get("total_tokens")
        if isinstance(total, (int, float)) and total > 0:
            cost = usage.get("cost_usd", 0.0)
            return int(total), float(cost) if isinstance(cost, (int, float)) else 0.0
        pt = int(usage.get("prompt_tokens") or usage.get("inputTokens") or 0)
        ct = int(usage.get("completion_tokens") or usage.get("outputTokens") or 0)
        if pt + ct > 0:
            cost = usage.get("cost_usd", 0.0)
            return pt + ct, float(cost) if isinstance(cost, (int, float)) else 0.0
    return int(fallback_tokens), 0.0


def get_ergo_cortex_status(
    *,
    env: Mapping[str, str] | None = None,
    preferred_backend: str | None = None,
    allow_byo_network: bool = False,
) -> dict[str, Any]:
    """Return read-only Ergo BYO + $0.00 offline Eliza/Sage status envelope."""
    profile = resolve_ergo_byo_profile(
        env=env,
        preferred_backend=preferred_backend,
        allow_byo_network=allow_byo_network,
    )
    return {
        "contract_id": CONTRACT_ID,
        "ergo_provider_contract": ERGO_PROVIDER_CONTRACT,
        "model_family": ERGO_MODEL_FAMILY,
        "total_parameters": ERGO_TOTAL_PARAMETERS,
        "active_parameters": ERGO_ACTIVE_PARAMETERS,
        "routing_architecture": ERGO_ROUTING_ARCH,
        "context_window_tokens": ERGO_CONTEXT_TOKENS,
        "offline_sisters": ["Eliza (0, 1)", "Sage (-1, 1)"],
        "profile": profile,
        "constitutional_flags": dict(_BASE_FLAGS),
    }


def evaluate_offload_need(
    prompt: str,
    *,
    task_complexity: float = 0.35,
    fatigue_score: float = 0.15,
    circadian_state: str | CircadianState = CircadianState.AWAKE_ACTIVE,
    sleep_consolidation: bool = False,
    complexity_threshold: float = DEFAULT_COMPLEXITY_THRESHOLD,
    allow_byo_network: bool = False,
    backend: str | None = None,
    env: Mapping[str, str] | None = None,
    context_text: str = "",
) -> ErgoOffloadDecision:
    """Evaluate whether 9-Sister local ganglia suffice ($0.00) or Ergo BYO offload triggers."""
    state_val = circadian_state.value if isinstance(circadian_state, CircadianState) else str(circadian_state)
    if (
        sleep_consolidation
        or state_val == CircadianState.SLEEP_CONSOLIDATION.value
        or fatigue_score >= SLEEP_FATIGUE_THRESHOLD
    ):
        trigger_reason = "sleep_consolidation"
    elif fatigue_score >= REST_FATIGUE_THRESHOLD or state_val == CircadianState.REST_THROTTLED.value:
        trigger_reason = "fatigue_rest_offload"
    elif task_complexity >= complexity_threshold:
        trigger_reason = "complexity_threshold"
    else:
        trigger_reason = "local_sufficient"

    profile = resolve_ergo_byo_profile(
        env=env,
        preferred_backend=backend,
        allow_byo_network=allow_byo_network,
    )
    est_tokens = _estimate_tokens(prompt, context_text=context_text)
    offload_wanted = trigger_reason != "local_sufficient"
    should_offload = bool(offload_wanted and profile["byo_active"])
    active_tier = "ergo_byo" if should_offload else "offline_default"
    return ErgoOffloadDecision(
        should_offload=should_offload,
        trigger_reason=trigger_reason,
        active_tier=active_tier,
        estimated_tokens=est_tokens,
        cloud_cost_usd=0.0,
    )


def package_sleep_consolidation_job(
    episodic_summary: str,
    ganglia_telemetry: Mapping[str, Any],
    *,
    backend: str = "openrouter",
    kevlar_mode: str = "strict",
    repo_root: Path | None = None,
) -> dict[str, Any]:
    """Sanitize, secret-redact, and Kevlar-gate a sleep-consolidation job for Ergo BYO."""
    clean_summary, summary_redactions = _sanitize_text(episodic_summary)
    tel_json = canonical_json_bytes(dict(ganglia_telemetry)).decode("utf-8")
    clean_tel, tel_redactions = _sanitize_text(tel_json)

    prompt = (
        "Consolidate episodic embodied telemetry from Zoe 9-Sister cephalopod nervous system "
        "into bounded non-clinical research notes. Summary: "
        f"{clean_summary}"
    )
    root = repo_root if repo_root is not None else _MONO_ROOT
    gated = build_ergo_gated_payload(
        prompt,
        backend=backend,
        context_text=clean_tel,
        kevlar_mode=kevlar_mode,
        fail_closed=True,
        repo_root=root,
    )
    est_tokens = int(gated["zero_bluff_gate"]["estimated_prompt_tokens"])
    job_payload = {
        "contract_id": CONTRACT_ID,
        "job_type": "sleep_consolidation",
        "backend": backend,
        "model_id": gated["model_id"],
        "blocked_by_kevlar": bool(gated["blocked_by_kevlar"]),
        "kevlar_gate": gated["kevlar_gate"],
        "zero_bluff_gate": gated["zero_bluff_gate"],
        "estimated_tokens": est_tokens,
        "secret_redactions": sorted(
            set(summary_redactions + tel_redactions + gated["kevlar_gate"]["secret_redactions"])
        ),
        "network_calls_made": 0,
        "cloud_cost_usd": 0.0,
        "constitutional_flags": dict(_BASE_FLAGS),
    }
    receipt = build_sha384_receipt(job_payload, subject="ergo_sleep_consolidation_job")
    return {
        **job_payload,
        "gated_payload": gated,
        "receipt": receipt,
    }


def _offline_eliza_sage_synthesis(
    prompt: str,
    *,
    trigger_reason: str,
    task_complexity: float,
    fatigue_score: float,
) -> dict[str, Any]:
    """Deterministic $0.00 local synthesis via Eliza (0, 1) + Sage (-1, 1)."""
    clean_prompt, _ = _sanitize_text(prompt)
    p_est = max(0.62, min(0.95, 0.92 - 0.15 * float(task_complexity) - 0.05 * float(fatigue_score)))
    a_tau = kloster_a_tau(p_est)
    reply = (
        f"[Eliza (0, 1) + Sage (-1, 1) Offline $0.00 Synthesis | trigger={trigger_reason} | "
        f"Kloster A_tau(p)={a_tau['a_tau']} | p={a_tau['p']:.3f}] "
        f"Completed bounded local advisory summary for: {clean_prompt[:140]}"
    ).replace("\u2014", ",")
    return {
        "reply": reply,
        "kloster_a_tau": a_tau,
        "offline_sisters": ["Eliza (0, 1)", "Sage (-1, 1)"],
    }


def run_ergo_cortex_task(
    prompt: str,
    *,
    context_text: str = "",
    task_complexity: float = 0.35,
    fatigue_score: float = 0.15,
    circadian_state: str | CircadianState = CircadianState.AWAKE_ACTIVE,
    sleep_consolidation: bool = False,
    complexity_threshold: float = DEFAULT_COMPLEXITY_THRESHOLD,
    backend: str | None = None,
    allow_byo_network: bool = False,
    env: Mapping[str, str] | None = None,
    transport: Callable[[str, dict[str, str], dict[str, Any]], dict[str, Any]] | None = None,
    repo_root: Path | None = None,
) -> dict[str, Any]:
    """Execute or locally resolve an Ergo cortex task with Kevlar CDR + $0.00 offline default."""
    root = repo_root if repo_root is not None else _MONO_ROOT
    decision = evaluate_offload_need(
        prompt,
        task_complexity=task_complexity,
        fatigue_score=fatigue_score,
        circadian_state=circadian_state,
        sleep_consolidation=sleep_consolidation,
        complexity_threshold=complexity_threshold,
        allow_byo_network=allow_byo_network,
        backend=backend,
        env=env,
        context_text=context_text,
    )

    profile = resolve_ergo_byo_profile(
        env=env,
        preferred_backend=backend,
        allow_byo_network=allow_byo_network,
    )
    gate_backend = profile["selected_backend"] or (backend if backend in {"openrouter", "bedrock", "self_hosted"} else "openrouter")
    b_cfg = profile["backends"][gate_backend]
    gated = build_ergo_gated_payload(
        prompt,
        backend=gate_backend,
        context_text=context_text,
        model_id=b_cfg["model_id"],
        base_url=b_cfg["endpoint"] if gate_backend == "self_hosted" else None,
        bedrock_region=b_cfg.get("region", "us-east-1"),
        fail_closed=True,
        repo_root=root,
    )
    prompt_tokens = int(gated["zero_bluff_gate"]["estimated_prompt_tokens"])

    if gated["blocked_by_kevlar"] or gated["request_body"] is None:
        blocked_decision = ErgoOffloadDecision(
            should_offload=False,
            trigger_reason=decision.trigger_reason,
            active_tier="ergo_byo_blocked",
            estimated_tokens=prompt_tokens,
            cloud_cost_usd=0.0,
        )
        out = constitutional_ergo_envelope(
            contract_id=CONTRACT_ID,
            executed=False,
            blocked_by_kevlar=True,
            kevlar_gate=gated["kevlar_gate"],
            zero_bluff_gate=gated["zero_bluff_gate"],
            active_tier="ergo_byo_blocked",
            active_engine=DEFAULT_OFFLINE_TIER,
            network_calls_made=0,
            cloud_cost_usd=0.0,
            tokens_used=0,
            estimated_tokens=prompt_tokens,
            decision=asdict(blocked_decision),
            reply="",
            reason="Blocked fail-closed by Kevlar CDR gate before any transmission.",
            ai_branding_on_zoe=False,
            brand_identity="Creative Intelligence",
        )
        out["receipt"] = build_sha384_receipt(out, subject="ergo_cortex_blocked")
        return out

    # Strict $0.00 offline fallback when BYO is disabled, unconfigured, or local suffices
    if not decision.should_offload:
        local_res = _offline_eliza_sage_synthesis(
            prompt,
            trigger_reason=decision.trigger_reason,
            task_complexity=task_complexity,
            fatigue_score=fatigue_score,
        )
        final_decision = ErgoOffloadDecision(
            should_offload=False,
            trigger_reason=decision.trigger_reason,
            active_tier="offline_default",
            estimated_tokens=prompt_tokens,
            cloud_cost_usd=0.0,
        )
        out = constitutional_ergo_envelope(
            contract_id=CONTRACT_ID,
            executed=False,
            blocked_by_kevlar=False,
            kevlar_gate=gated["kevlar_gate"],
            zero_bluff_gate=gated["zero_bluff_gate"],
            active_tier="offline_default",
            active_engine=DEFAULT_OFFLINE_TIER,
            offline_sisters=local_res["offline_sisters"],
            kloster_a_tau=local_res["kloster_a_tau"],
            network_calls_made=0,
            cloud_cost_usd=0.0,
            tokens_used=0,
            estimated_tokens=prompt_tokens,
            decision=asdict(final_decision),
            reply=local_res["reply"],
            reason="Completed locally at $0.00 via Eliza (0, 1) + Sage (-1, 1).",
            ai_branding_on_zoe=False,
            brand_identity="Creative Intelligence",
        )
        out["receipt"] = build_sha384_receipt(out, subject="ergo_cortex_offline")
        return out

    # Opted-in Ergo BYO invocation with optional custom transport capturing usage
    captured_resp: dict[str, Any] = {}

    def _wrapped_transport(url: str, headers: dict[str, str], body: dict[str, Any]) -> dict[str, Any]:
        if transport is not None:
            resp = transport(url, headers, body)
        else:  # pragma: no cover - live urllib branch in invoke_ergo_byo
            req_bytes = json.dumps(body).encode("utf-8")
            import urllib.request

            req = urllib.request.Request(url, data=req_bytes, headers=headers, method="POST")
            with urllib.request.urlopen(req, timeout=30) as handle:
                resp = json.loads(handle.read().decode("utf-8"))
        if isinstance(resp, dict):
            captured_resp.update(resp)
        return resp

    byo_res = invoke_ergo_byo(
        prompt,
        backend=gate_backend,
        context_text=context_text,
        allow_byo_network=True,
        env=env,
        transport=_wrapped_transport,
        repo_root=root,
    )
    est_tokens, live_cost = _extract_usage_tokens(captured_resp, prompt_tokens)
    final_decision = ErgoOffloadDecision(
        should_offload=bool(byo_res.get("executed")),
        trigger_reason=decision.trigger_reason,
        active_tier=str(byo_res.get("active_tier", "ergo_byo")),
        estimated_tokens=est_tokens,
        cloud_cost_usd=live_cost,
    )
    out = constitutional_ergo_envelope(
        contract_id=CONTRACT_ID,
        executed=bool(byo_res.get("executed")),
        blocked_by_kevlar=bool(byo_res.get("blocked_by_kevlar", False)),
        active_tier=str(byo_res.get("active_tier", "ergo_byo")),
        backend=byo_res.get("backend", gate_backend),
        model_id=byo_res.get("model_id", gated["model_id"]),
        endpoint=byo_res.get("endpoint", gated["endpoint"]),
        network_calls_made=int(byo_res.get("network_calls_made", 0)),
        cloud_cost_usd=live_cost,
        tokens_used=est_tokens,
        estimated_tokens=est_tokens,
        kevlar_gate=byo_res.get("kevlar_gate", gated["kevlar_gate"]),
        zero_bluff_gate=byo_res.get("zero_bluff_gate", gated["zero_bluff_gate"]),
        decision=asdict(final_decision),
        reply=str(byo_res.get("reply", "")).replace("\u2014", ","),
        ai_branding_on_zoe=False,
        brand_identity="Creative Intelligence",
    )
    out["receipt"] = build_sha384_receipt(out, subject="ergo_cortex_byo")
    return out


__all__ = [
    "DEFAULT_COMPLEXITY_THRESHOLD",
    "DEFAULT_OFFLINE_TIER",
    "ERGO_ACTIVE_PARAMETERS",
    "ERGO_CONTEXT_TOKENS",
    "ERGO_MODEL_FAMILY",
    "ERGO_PROVIDER_CONTRACT",
    "ERGO_ROUTING_ARCH",
    "ERGO_TOTAL_PARAMETERS",
    "ErgoOffloadDecision",
    "evaluate_offload_need",
    "get_ergo_cortex_status",
    "package_sleep_consolidation_job",
    "redact_secrets",
    "resolve_ergo_byo_profile",
    "run_ergo_cortex_task",
    "validate_ergo_endpoint",
]
