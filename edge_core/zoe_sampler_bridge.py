#!/usr/bin/env python3
"""Zoe-1 In-Loop C99/Rust Operational Metacognition Sampler Bridge.

Executes Zoe's exact mathematical confidence gate and Halbwachs synchronous safety
controller inside the unified inference loop using the compiled zero-heap C99/Rust
library (`edge_core/c/libzoe_edge.so`, `< 1e-12` parity) and the `< 64 KB` SHA-256
isotonic calibration table (`metacog_calibration.v1.json`, optionally loaded directly
from embedded `zoe.calibration_v1` GGUF KV metadata).

Zero heavy ML imports (`torch`, `triton`, `faiss`, `sklearn` are never imported).
Epistemic Firewall:
    measurement != evidence != belief update != action
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
import hashlib
import json
import math
from pathlib import Path
import sys
import time
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[1]
AUTONOMY_SRC = REPO_ROOT / "components" / "Zoe-Autonomy" / "src"
SCRIPTS_DIR = REPO_ROOT / "scripts"
for _p in (AUTONOMY_SRC, SCRIPTS_DIR):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

from zoe_autonomy.shims.edge_ffi import EdgeFFIBridge, load_edge_bridge  # noqa: E402
from zoe_autonomy.shims.lightweight_infer import (  # noqa: E402
    CONSTITUTIONAL_INVARIANTS,
    EPISTEMIC_FIREWALL,
    IsotonicRbfCalibrator,
    assert_no_heavy_ml_imports,
    default_calibration_path,
)

SAMPLER_CONTRACT: str = "zoe1-c99-sampler/v1.0"
GENESIS_SHA384: str = "0" * 96

# Zero-lineage peer pairing policy (Theorem 15 D_K / Cross-Family VPIN requires distinct families)
ZERO_LINEAGE_PEER_MAP: dict[str, dict[str, str]] = {
    "gemma": {"peer_family": "qwen", "peer_model": "Qwen/Qwen2.5-0.5B-Instruct", "fallback_ollama": "qwen2.5:0.5b"},
    "qwen": {"peer_family": "gemma", "peer_model": "gemma3:270m", "fallback_ollama": "gemma3:270m"},
    "llama": {"peer_family": "gemma", "peer_model": "gemma3:270m", "fallback_ollama": "gemma3:270m"},
    "nemotron": {"peer_family": "gemma", "peer_model": "gemma3:270m", "fallback_ollama": "gemma3:270m"},
    "mistral": {"peer_family": "gemma", "peer_model": "gemma3:270m", "fallback_ollama": "gemma3:270m"},
    "phi": {"peer_family": "gemma", "peer_model": "gemma3:270m", "fallback_ollama": "gemma3:270m"},
}


def canonical_sha384(obj: Any) -> str:
    body = json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=True, default=str)
    return hashlib.sha384(body.encode("utf-8")).hexdigest()


def infer_model_family(model_name: str) -> str:
    low = str(model_name or "").strip().lower()
    for fam in ("gemma", "qwen", "nemotron", "mistral", "ministral", "llama", "phi", "smollm", "granite"):
        if fam in low:
            return "mistral" if fam == "ministral" else fam
    return "unknown"


def select_zero_lineage_peer(primary_model: str) -> dict[str, str]:
    """Select a strictly zero-lineage peer family for Theorem 15 D_K / Cross-Family VPIN."""
    pfam = infer_model_family(primary_model)
    entry = ZERO_LINEAGE_PEER_MAP.get(
        pfam,
        {"peer_family": "gemma", "peer_model": "gemma3:270m", "fallback_ollama": "gemma4:e2b"},
    )
    if entry["peer_family"] == pfam:
        raise ValueError(f"Zero-lineage invariant violated: peer family equals primary family {pfam!r}")
    return {
        "primary_family": pfam,
        "peer_family": entry["peer_family"],
        "peer_model": entry["peer_model"],
        "fallback_ollama": entry["fallback_ollama"],
    }


def _normalize_distribution(raw: Mapping[str, float] | Sequence[float]) -> tuple[list[str], list[float]]:
    if isinstance(raw, Mapping):
        items = [(str(k), max(0.0, float(v))) for k, v in raw.items() if math.isfinite(float(v))]
        items.sort(key=lambda kv: (-kv[1], kv[0]))
        labels = [k for k, _ in items]
        vals = [v for _, v in items]
    else:
        vals = [max(0.0, float(v)) for v in raw if math.isfinite(float(v))]
        vals.sort(reverse=True)
        labels = [f"tok_{i}" for i in range(len(vals))]
    total = math.fsum(vals)
    if total <= 0.0:
        return [], []
    # Keep remaining tail probability intact if top-k probs sum to < 1.0 (truncated logprobs)
    scale = total if total > 1.0 + 1e-9 else 1.0
    probs = [v / scale for v in vals]
    return labels, probs


def _kloster_jensen_brier_dk(p_map: Mapping[str, float], q_map: Mapping[str, float]) -> float:
    """Symmetric bounded Brier disagreement D_K in [0, 1] over shared token keys."""
    keys = sorted(set(p_map.keys()) | set(q_map.keys()))
    if not keys:
        return 0.0
    sq = math.fsum((float(p_map.get(k, 0.0)) - float(q_map.get(k, 0.0))) ** 2 for k in keys)
    return max(0.0, min(1.0, 0.5 * sq))


def _jsd_base2(p_map: Mapping[str, float], q_map: Mapping[str, float]) -> float:
    """Jensen-Shannon divergence (base 2, bounded in [0, 1]) over normalized distributions."""
    keys = sorted(set(p_map.keys()) | set(q_map.keys()))
    if not keys:
        return 0.0
    ps = math.fsum(max(0.0, float(p_map.get(k, 0.0))) for k in keys)
    qs = math.fsum(max(0.0, float(q_map.get(k, 0.0))) for k in keys)
    if ps <= 0.0 or qs <= 0.0:
        return 0.0
    div = 0.0
    for k in keys:
        pk = max(0.0, float(p_map.get(k, 0.0))) / ps
        qk = max(0.0, float(q_map.get(k, 0.0))) / qs
        mk = 0.5 * (pk + qk)
        if pk > 0.0 and mk > 0.0:
            div += 0.5 * pk * math.log2(pk / mk)
        if qk > 0.0 and mk > 0.0:
            div += 0.5 * qk * math.log2(qk / mk)
    return max(0.0, min(1.0, div))


def _shannon_entropy_bits(probs: Sequence[float]) -> float:
    return math.fsum(-p * math.log2(p) for p in probs if p > 0.0)


class ZoeMetacognitionSampler:
    """Zero-heap C99/Rust Operational Metacognition gate + Halbwachs synchronous controller."""

    def __init__(
        self,
        *,
        primary_model: str = "gemma4:e4b",
        tau: float = 0.16,
        phi4_commit: float = 0.60,
        dk_commit: float = 0.24,
        bandpass_alpha: float = 2.0,
        bandpass_lam: float = 0.8,
        bandpass_tau_max: float = 0.35,
        edge_bridge: EdgeFFIBridge | None = None,
        calibrator: IsotonicRbfCalibrator | None = None,
        calibration_source: str = "bundled_json",
        enforce_no_heavy_ml: bool = False,
    ) -> None:
        if enforce_no_heavy_ml:
            assert_no_heavy_ml_imports()
        self.primary_model = str(primary_model)
        self.primary_family = infer_model_family(self.primary_model)
        self.peer_spec = select_zero_lineage_peer(self.primary_model)
        self.tau = float(tau)
        self.phi4_commit = float(phi4_commit)
        self.dk_commit = float(dk_commit)
        self.bandpass_alpha = float(bandpass_alpha)
        self.bandpass_lam = float(bandpass_lam)
        self.bandpass_tau_max = float(bandpass_tau_max)
        self.edge = edge_bridge or load_edge_bridge(prefer_backend="c99")
        self.calibrator = calibrator or IsotonicRbfCalibrator.from_json_file(default_calibration_path())
        self.calibration_source = str(calibration_source)

        # Halbwachs synchronous state registers (strictly pre-delayed across ticks)
        self.step_index: int = 0
        self.halbwachs_state: str = "C0_READY"
        self.prev_top_token: str | None = None
        self.lock_streak: int = 0
        self.prev_receipt_sha384: str = GENESIS_SHA384

    @classmethod
    def from_gguf(
        cls,
        gguf_path: str | Path,
        *,
        primary_model: str | None = None,
        **kwargs: Any,
    ) -> "ZoeMetacognitionSampler":
        """Instantiate sampler directly from a GGUF file carrying `zoe.calibration_v1` metadata."""
        from zoe_gguf_embed import read_zoe_gguf_metadata

        meta = read_zoe_gguf_metadata(gguf_path)
        cal_payload = meta.get("calibration_payload")
        if isinstance(cal_payload, dict) and meta.get("calibration_sha256_ok"):
            cal = IsotonicRbfCalibrator(cal_payload, verify_sha256=True)
            cal_src = f"gguf:{Path(gguf_path).name}"
        else:
            cal = IsotonicRbfCalibrator.from_json_file(default_calibration_path())
            cal_src = "bundled_json_fallback"
        model_label = primary_model or meta.get("architecture") or Path(gguf_path).stem
        return cls(
            primary_model=str(model_label),
            calibrator=cal,
            calibration_source=cal_src,
            **kwargs,
        )

    def reset_episode(self) -> None:
        self.step_index = 0
        self.halbwachs_state = "C0_READY"
        self.prev_top_token = None
        self.lock_streak = 0

    def evaluate_step(
        self,
        token_probs: Mapping[str, float] | Sequence[float],
        *,
        peer_probs: Mapping[str, float] | None = None,
        peer_model: str | None = None,
        compute_bandpass: bool = False,
        taint_critical: bool = False,
    ) -> dict[str, Any]:
        """Evaluate one decoding step via C99 `libzoe_edge.so` and advance Halbwachs state."""
        t0 = time.perf_counter()
        labels, probs = _normalize_distribution(token_probs)
        pre_state = self.halbwachs_state
        pre_top = self.prev_top_token

        if not probs:
            a_tau = 0
            phi4 = 0.0
            p_max = 0.0
            h_bits = 0.0
            q_knot = 0.0
            top_tok = ""
            p_map: dict[str, float] = {}
        else:
            a_tau = int(self.edge.accessible_volume(probs, self.tau))
            phi4 = float(self.edge.m4_sharpness(probs))
            p_max = float(probs[0])
            h_bits = _shannon_entropy_bits(probs)
            q_knot = float(self.edge.kloster_knot(probs, lens="bandpass_smoothstep"))
            top_tok = labels[0]
            p_map = {k: v for k, v in zip(labels, probs)}

        # Cross-family D_K & VPIN (enforcing strict zero-lineage family separation)
        d_k = 0.0
        vpin: float | None = None
        zero_lineage_ok: bool | None = None
        if peer_probs is not None:
            pfam = infer_model_family(peer_model or self.peer_spec["peer_model"])
            zero_lineage_ok = (pfam != self.primary_family) or (self.primary_family == "unknown")
            if not zero_lineage_ok:
                raise ValueError(
                    f"Zero-lineage violation: peer family {pfam!r} matches primary family {self.primary_family!r}."
                )
            p_labels, p_vals = _normalize_distribution(peer_probs)
            q_map = {k: v for k, v in zip(p_labels, p_vals)}
            d_k = _kloster_jensen_brier_dk(p_map, q_map)
            peer_top = p_labels[0] if p_labels else ""
            disagree = 1.0 if (top_tok and peer_top and top_tok != peer_top) else 0.0
            jsd = _jsd_base2(p_map, q_map)
            vpin = round(0.5 * disagree + 0.5 * jsd, 6)

        # Isotonic RBF calibration score (< 50 us, zero heavy ML imports)
        # Map canonical 5-D features: ['fok', 'jol', 'a_tilde_tau', 'm4_root', 'c_k']
        feature_map = {
            "fok": max(0.0, min(1.0, phi4 if a_tau >= 1 else 0.0)),
            "jol": max(0.0, min(1.0, p_max * (1.0 - d_k))),
            "a_tilde_tau": float(a_tau),
            "m4_root": float(phi4),
            "c_k": max(0.0, min(1.0, 1.0 - d_k)),
        }
        z_vec = [feature_map.get(name, 0.0) for name in self.calibrator.feature_names]
        p_cal = round(float(self.calibrator.predict_proba(z_vec)), 6)

        # Canonical Zoe confidence gate verdict
        if taint_critical:
            verdict = "ABSTAIN_ESCALATE"
            next_state = "C2_CONTAINED"
            reason = "Critical taint/firewall signal active; output contained."
        elif a_tau == 0:
            verdict = "ABSTAIN_ESCALATE"
            next_state = "C2_CONTAINED"
            reason = f"A_tau=0 at tau={self.tau:.2f}; no viable option clears probability floor."
        elif a_tau == 1 and phi4 >= self.phi4_commit and d_k <= self.dk_commit:
            verdict = "COMMIT_LOCAL"
            next_state = "C0_READY"
            reason = (
                f"Single sharp option above tau={self.tau:.2f} "
                f"(A_tau=1, Phi_4={phi4:.4f} >= {self.phi4_commit:.2f}, D_K={d_k:.4f} <= {self.dk_commit:.2f})."
            )
        else:
            verdict = "DELIBERATE"
            next_state = "C1_ESCALATED"
            reason = (
                f"Multi-modal or low-sharpness step "
                f"(A_tau={a_tau}, Phi_4={phi4:.4f}, D_K={d_k:.4f}); trigger zero-lineage peer."
            )

        # Pre-delayed Halbwachs lock streak (never commits early on single-tick jitter)
        if verdict == "COMMIT_LOCAL" and pre_top is not None and top_tok == pre_top:
            self.lock_streak += 1
        elif verdict == "COMMIT_LOCAL":
            self.lock_streak = 1
        else:
            self.lock_streak = 0

        bandpass_info: dict[str, Any] | None = None
        if compute_bandpass and probs:
            bp_scores = [math.log(max(p, 1e-12)) for p in probs[:64]]
            eff_tmax = max(self.bandpass_tau_max, (1.0 / len(bp_scores)) + 1e-6)
            eff_tmax = min(1.0, eff_tmax)
            bp = self.edge.solve_bandpass_kkt(
                bp_scores,
                alpha=self.bandpass_alpha,
                lam=self.bandpass_lam,
                tau_max=eff_tmax,
            )
            bandpass_info = {
                "support_size": int(bp["support_size"]),
                "capped_count": int(bp["capped_count"]),
                "tail_leak": round(float(bp["tail_leak"]), 12),
                "kkt_residual": round(float(bp["kkt_residual"]), 12),
            }

        self.step_index += 1
        self.halbwachs_state = next_state
        self.prev_top_token = top_tok or None

        elapsed_us = round((time.perf_counter() - t0) * 1e6, 2)
        record: dict[str, Any] = {
            "contract": SAMPLER_CONTRACT,
            "step": self.step_index,
            "primary_model": self.primary_model,
            "primary_family": self.primary_family,
            "ffi_mode": self.edge.ffi_mode,
            "calibration_source": self.calibration_source,
            "tau": self.tau,
            "top_token": top_tok,
            "a_tau": a_tau,
            "phi_4": round(phi4, 6),
            "p_max": round(p_max, 6),
            "kloster_knot_bandpass": round(q_knot, 6),
            "shannon_h_bits": round(h_bits, 6),
            "d_k": round(d_k, 6),
            "vpin": vpin,
            "p_cal": p_cal,
            "verdict": verdict,
            "invoke_zero_lineage_peer": bool(verdict == "DELIBERATE" and peer_probs is None),
            "recommended_peer": self.peer_spec if verdict == "DELIBERATE" else None,
            "zero_lineage_verified": zero_lineage_ok,
            "pre_state": pre_state,
            "halbwachs_state": next_state,
            "lock_streak": self.lock_streak,
            "early_exit_ready": bool(self.lock_streak >= 2 and verdict == "COMMIT_LOCAL"),
            "bandpass_kkt": bandpass_info,
            "eval_us": elapsed_us,
            "reason": reason,
            "prev_sha384": self.prev_receipt_sha384,
            "epistemic_firewall": EPISTEMIC_FIREWALL,
            "constitutional": dict(CONSTITUTIONAL_INVARIANTS),
        }
        record["event_sha384"] = canonical_sha384(record)
        self.prev_receipt_sha384 = record["event_sha384"]
        return record


def main() -> int:
    sampler = ZoeMetacognitionSampler(primary_model="gemma4:e4b", enforce_no_heavy_ml=True)
    demo = sampler.evaluate_step({"Paris": 0.86, "Lyon": 0.08, "Marseille": 0.04, "Nice": 0.02}, compute_bandpass=True)
    print(json.dumps(demo, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
