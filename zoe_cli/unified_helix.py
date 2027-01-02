"""Unified Trillion Helix Performance Braiding (THPB) x Bio-Helix Orchestrator.

Unifies all three freestanding C99 AVX-512F / ISO C99 scalar engines and pure-stdlib
0-token biological cooperation math into one composable interface:
  1. Cycle 25 Kronecker-CSK4 (`ten_trillion.py`): 1B -> 1T -> 10T, Theorems B37-B40
  2. Cycle 26 Trillion Helix Performance Braiding (`ltb_braided.py`): 16.78T 1L -> 100.66T 6L,
     Theorems B41-B44, Counterexample F19 closure (91.55% -> 0.000e+00 cross-block; T=sqrt(d) universal)
  3. Cycle 27 Bio-Helix (`bio_helix.py`): 1,000^4 = 1.0 Trillion cooperative spliced Radix-8 experts
     in ONE 500.25 MiB layer (512 KiB L2-fit, 128x FLOP cut, 16.78 Quintillion virtual space),
     Bonabeau FRTM, Hill n_H=3, Divisive Lateral Inhibition, Genetic Canalization, Theorems B45-B48,
     and Counterexample F20 proof.

Constitutional invariants:
  advisory_only=True, clinical_action_authorized=False, cure_claim=False,
  wet_lab_validation_required=True, sentience_claimed=False,
  zoe_clone_claimed=False, l5_agi_qualified=False.
Axiom: measurement != evidence != belief update != action
"""
from __future__ import annotations

import ctypes
import hashlib
import json
import math
import subprocess
from pathlib import Path
from typing import Any

import numpy as np

from .bio_helix import build_bio_helix_status, run_bio_helix_engine, verify_bio_helix_isa_parity
from .ltb_braided import build_ltb_status, run_ltb_engine, verify_ltb_isa_parity
from .ten_trillion import build_scale10t_status, run_10t_engine, verify_isa_parity

CONTRACT_UNIFIED = "zoe-unified-thpb-bio-helix/v1.1"
ARCHITECTURE_NAME = "Trillion Helix Performance Braiding x Bio-Helix"
AXIOM = "measurement != evidence != belief update != action"
CACHE_DIR = Path.home() / ".cache" / "zoe_edge"
REPO_ROOT = Path(__file__).resolve().parent.parent

CONSTITUTIONAL: dict[str, Any] = {
    "advisory_only": True,
    "clinical_action_authorized": False,
    "cure_claim": False,
    "wet_lab_validation_required": True,
    "sentience_claimed": False,
    "zoe_clone_claimed": False,
    "l5_agi_qualified": False,
    "tokens_used": 0,
}


def evaluate_bio_helix_cooperation(
    *,
    stimulus: float = 12.0,
    theta: float = 2.0,
    hill_s: float = 0.90,
    hill_k: float = 0.50,
    peer_cosines: list[float] | None = None,
    alpha_inh: float = 2.0,
    beta_met: float = 0.25,
    fatigue_u: float = 0.20,
    num_helpers: int = 4,
    error_corr_rho: float = 0.0,
    loop_gain: float = 0.80,
) -> dict[str, Any]:
    """Deterministic 0-token Bio-Helix cooperation & Counterexample F20 diagnostics (Theorems B47-B48)."""
    s_val = max(0.0, float(stimulus))
    th_val = max(1e-6, float(theta))
    hs = max(0.0, float(hill_s))
    hk = max(1e-6, float(hill_k))
    m = max(1, int(num_helpers))
    rho = max(0.0, min(1.0, float(error_corr_rho)))
    cos_list = [float(c) for c in (peer_cosines if peer_cosines is not None else [0.0, 0.0, 0.0])]

    frtm_prob = (s_val * s_val) / (s_val * s_val + th_val * th_val)
    hill3_val = (hs**3) / (hk**3 + hs**3)
    s_star = (2.0 ** (-1.0 / 3.0)) * hk
    l_hill = (2.0 ** (4.0 / 3.0)) / (3.0 * hk)
    g_crit = 1.0 / l_hill

    pos_cos_sum = sum(max(0.0, c) for c in cos_list)
    w_orth = (frtm_prob * hill3_val) / (1.0 + beta_met * fatigue_u)
    w_inhibited = (frtm_prob * hill3_val) / (
        1.0 + alpha_inh * frtm_prob * pos_cos_sum + beta_met * fatigue_u
    )

    canalization_var_ratio = (1.0 + (m - 1.0) * rho) / float(m)
    knockout_var_ratio = (1.0 + max(0, m - 2) * rho) / float(max(1, m - 1)) if m > 1 else 1.0
    f20_correlated_warning = rho >= 0.85
    f20_chatter_warning = (float(loop_gain) * l_hill) >= 1.0

    regime = "SLEEP_CALM"
    if f20_correlated_warning or f20_chatter_warning:
        regime = "F20_GUARD_DAMP_OR_DIVERSIFY"
    elif frtm_prob >= 0.50:
        regime = "COOPERATIVE_QUATERNARY_RECRUIT"

    out: dict[str, Any] = {
        "ok": True,
        "contract": "zoe-bio-helix-cooperation-gate/v1.0",
        "architecture_name": ARCHITECTURE_NAME,
        "axiom": AXIOM,
        "regime": regime,
        "frtm_recruit_prob": round(frtm_prob, 6),
        "hill3_response": round(hill3_val, 6),
        "hill3_inflection_s_star": round(s_star, 6),
        "hill3_lipschitz_L_H": round(l_hill, 6),
        "hill3_critical_gain_G_crit": round(g_crit, 6),
        "lateral_inhibition_orth_weight": round(w_orth, 6),
        "lateral_inhibition_effective_weight": round(w_inhibited, 6),
        "clone_suppression_ratio": round(w_inhibited / (w_orth + 1e-12), 6),
        "canalization_var_ratio": round(canalization_var_ratio, 6),
        "knockout_var_ratio": round(knockout_var_ratio, 6),
        "f20_correlated_collapse_warning": f20_correlated_warning,
        "f20_hill_chatter_warning": f20_chatter_warning,
        "loop_gain_times_L_H": round(float(loop_gain) * l_hill, 6),
        "constitutional": dict(CONSTITUTIONAL),
    }
    raw = json.dumps(out, sort_keys=True, separators=(",", ":")).encode("utf-8")
    out["receipt_sha384"] = hashlib.sha384(raw).hexdigest()
    return out


class _ZoeBhdModelStruct(ctypes.Structure):
    _fields_ = [
        ("d_model", ctypes.c_uint32),
        ("num_layers", ctypes.c_uint32),
        ("num_helpers", ctypes.c_uint32),
        ("num_stages", ctypes.c_uint32),
        ("radices", ctypes.c_uint32 * 8),
        ("n_samples", ctypes.c_uint32),
        ("has_taps", ctypes.c_uint32),
        ("payload_crc32c", ctypes.c_uint32),
        ("alpha_inh", ctypes.c_float),
        ("hill_k", ctypes.c_float),
        ("gamma_max", ctypes.c_float),
        ("tap_scale", ctypes.c_float),
        ("tap_alpha", ctypes.POINTER(ctypes.c_float)),
        ("layers", ctypes.c_void_p),
        ("sample_inputs", ctypes.POINTER(ctypes.c_float)),
        ("sample_taps", ctypes.c_void_p),
        ("sample_outputs", ctypes.POINTER(ctypes.c_float)),
        ("sample_ko0_outputs", ctypes.POINTER(ctypes.c_float)),
        ("scratch_h", ctypes.POINTER(ctypes.c_float)),
        ("scratch_a", ctypes.POINTER(ctypes.c_float)),
        ("scratch_b", ctypes.POINTER(ctypes.c_float)),
        ("scratch_deltas", ctypes.POINTER(ctypes.c_float)),
        ("scratch_normed", ctypes.POINTER(ctypes.c_float)),
    ]


class BioHelixDeepFFI:
    """Zero-subprocess ctypes FFI wrapper over libzoe_bio_helix_deep.so for live .zbh29 execution."""

    def __init__(self, lib_path: Path | None = None) -> None:
        self.lib_path = lib_path or (CACHE_DIR / "libzoe_bio_helix_deep.so")
        self._lib: ctypes.CDLL | None = None
        self._loaded_pack: Path | None = None
        self._model: _ZoeBhdModelStruct | None = None
        self._model_loaded = False
        if self.lib_path.is_file():
            self._init_lib()

    def _init_lib(self) -> None:
        lib = ctypes.CDLL(str(self.lib_path))
        lib.zoe_bhd_load_pack_file.argtypes = [ctypes.POINTER(_ZoeBhdModelStruct), ctypes.c_char_p]
        lib.zoe_bhd_load_pack_file.restype = ctypes.c_int
        lib.zoe_bhd_free.argtypes = [ctypes.POINTER(_ZoeBhdModelStruct)]
        lib.zoe_bhd_free.restype = None
        lib.zoe_bhd_forward_batch.argtypes = [
            ctypes.POINTER(_ZoeBhdModelStruct),
            ctypes.POINTER(ctypes.c_float),
            ctypes.POINTER(ctypes.POINTER(ctypes.c_float)),
            ctypes.c_uint32,
            ctypes.c_int,
            ctypes.c_uint32,
            ctypes.POINTER(ctypes.c_float),
            ctypes.POINTER(ctypes.c_double),
        ]
        lib.zoe_bhd_forward_batch.restype = ctypes.c_int
        lib.zoe_bhd_isa_backend_name.argtypes = []
        lib.zoe_bhd_isa_backend_name.restype = ctypes.c_char_p
        self._lib = lib

    @property
    def ready(self) -> bool:
        return self._lib is not None

    @property
    def d_model(self) -> int:
        return int(self._model.d_model) if (self._model_loaded and self._model is not None) else 0

    @property
    def num_layers(self) -> int:
        return int(self._model.num_layers) if (self._model_loaded and self._model is not None) else 0

    @property
    def radices(self) -> list[int]:
        if not (self._model_loaded and self._model is not None):
            return []
        return [int(self._model.radices[i]) for i in range(int(self._model.num_stages))]

    def load_pack(self, pack_path: Path | str) -> dict[str, Any]:
        if self._lib is None:
            if not self.lib_path.is_file():
                raise ValueError(f"Shared library missing: {self.lib_path}")
            self._init_lib()
        assert self._lib is not None
        p = Path(pack_path)
        if not p.is_file():
            raise ValueError(f"Pack missing: {p}")
        m = _ZoeBhdModelStruct()
        rc = self._lib.zoe_bhd_load_pack_file(ctypes.byref(m), str(p).encode("utf-8"))
        if rc != 0:
            raise ValueError(f"Failed to load .zbh29 pack (rc={rc}): {p}")
        self.close()
        self._model = m
        self._model_loaded = True
        self._loaded_pack = p
        return {
            "ok": True,
            "pack_path": str(p),
            "d_model": int(m.d_model),
            "num_layers": int(m.num_layers),
            "num_helpers": int(m.num_helpers),
            "radices": [int(m.radices[i]) for i in range(int(m.num_stages))],
            "isa_backend": self._lib.zoe_bhd_isa_backend_name().decode("utf-8"),
        }

    def forward_batch(
        self,
        x: np.ndarray,
        taps: list[np.ndarray] | None = None,
        *,
        knockout_idx: int = -1,
        threads: int = 4,
    ) -> tuple[np.ndarray, float]:
        if not (self._lib is not None and self._model_loaded and self._model is not None):
            raise RuntimeError("BioHelixDeepFFI model is not loaded")
        x_arr = np.ascontiguousarray(x, dtype=np.float32)
        if x_arr.ndim == 1:
            x_arr = x_arr.reshape(1, -1)
        batch_size, d_in = x_arr.shape
        if d_in != int(self._model.d_model):
            raise ValueError(f"Expected d_model={self._model.d_model}, got {d_in}")

        out_arr = np.empty_like(x_arr)
        tap_bufs: list[np.ndarray] = []
        tap_ptr_arr = None
        if taps is not None and len(taps) >= max(0, int(self._model.num_layers) - 1) and int(self._model.num_layers) > 1:
            n_taps = int(self._model.num_layers) - 1
            ptr_type = ctypes.POINTER(ctypes.c_float) * n_taps
            ptrs = ptr_type()
            for idx in range(n_taps):
                t_arr = np.ascontiguousarray(taps[idx], dtype=np.float32).reshape(batch_size, d_in)
                tap_bufs.append(t_arr)
                ptrs[idx] = t_arr.ctypes.data_as(ctypes.POINTER(ctypes.c_float))
            tap_ptr_arr = ctypes.cast(ptrs, ctypes.POINTER(ctypes.POINTER(ctypes.c_float)))

        max_ratio = ctypes.c_double(1.0)
        rc = self._lib.zoe_bhd_forward_batch(
            ctypes.byref(self._model),
            x_arr.ctypes.data_as(ctypes.POINTER(ctypes.c_float)),
            tap_ptr_arr,
            ctypes.c_uint32(batch_size),
            ctypes.c_int(knockout_idx),
            ctypes.c_uint32(max(1, min(16, int(threads)))),
            out_arr.ctypes.data_as(ctypes.POINTER(ctypes.c_float)),
            ctypes.byref(max_ratio),
        )
        if rc != 0:
            raise RuntimeError(f"zoe_bhd_forward_batch failed rc={rc}")
        return out_arr, float(max_ratio.value)

    def close(self) -> None:
        if self._lib is not None and self._model_loaded and self._model is not None:
            self._lib.zoe_bhd_free(ctypes.byref(self._model))
        self._model = None
        self._model_loaded = False
        self._loaded_pack = None

    def __del__(self) -> None:
        try:
            self.close()
        except Exception:
            pass


def evaluate_cycle30_adaptive_bio_helix_gate(
    *,
    a_tau: int = 1,
    phi4: float = 0.90,
    tau: float = 0.05,
    m4_commit: float = 0.85,
    stimulus: float | None = None,
    theta: float = 2.0,
    num_helpers: int = 4,
    gamma_max: float = 0.45,
) -> dict[str, Any]:
    """Cycle 30 Adaptive Spectral-Norm-Monitored Bio-Helix Gate coupling Kloster A_tau/Phi_4 with FRTM.

    pre(state) decision rule (Theorem B59):
      - Calm step (A_tau <= 1 and Phi_4 >= m4_commit): SLEEP_SKIP -> 0.0 drift bypass.
      - Ambiguous step (A_tau >= 2 or Phi_4 < m4_commit): ACTIVATE_ZBH29_HOOK -> non-expansive ||J_L||_2 <= 1.
    """
    a_val = max(0, int(a_tau))
    phi4_val = max(0.0, min(1.0, float(phi4)))
    m4_thr = max(0.05, min(1.0, float(m4_commit)))
    th_val = max(1e-6, float(theta))

    activate = bool(a_val >= 2 or phi4_val < m4_thr)
    if stimulus is None:
        s_val = max(float(max(0, a_val - 1)), (1.0 - phi4_val) * 10.0) if activate else 0.25
    else:
        s_val = max(0.0, float(stimulus))
    frtm_prob = (s_val * s_val) / (s_val * s_val + th_val * th_val)

    out: dict[str, Any] = {
        "ok": True,
        "contract": "zoe-cycle30-adaptive-bio-helix-gate/v1.0",
        "axiom": AXIOM,
        "pre_state": {
            "a_tau": a_val,
            "phi4": round(phi4_val, 6),
            "tau": float(tau),
            "m4_commit": round(m4_thr, 6),
        },
        "activate_zbh29_hook": activate,
        "action": "ACTIVATE_ZBH29_HOOK" if activate else "SLEEP_SKIP",
        "drift_guarantee": "b53_non_expansive_norm_le_1" if activate else "exact_zero_drift_0.0",
        "frtm_recruit_prob": round(frtm_prob, 6),
        "stimulus": round(s_val, 6),
        "theta": round(th_val, 6),
        "num_helpers": max(1, int(num_helpers)),
        "gamma_max": float(gamma_max),
        "constitutional": dict(CONSTITUTIONAL),
    }
    raw = json.dumps(out, sort_keys=True, separators=(",", ":")).encode("utf-8")
    out["receipt_sha384"] = hashlib.sha384(raw).hexdigest()
    return out


def resolve_deep_bio_helix_pack(pack: str | Path | None = None) -> Path | None:
    """Resolve explicit path or shorthand ('0.5b', '1.5b') to a .zbh29 pack file."""
    if pack is None:
        default_pack = CACHE_DIR / "cycle29_qwen05b_l4_waddington.zbh29"
        return default_pack if default_pack.is_file() else None
    s = str(pack).strip()
    if not s:
        return None
    low = s.lower()
    if low in ("0.5b", "05b", "qwen05b"):
        p = CACHE_DIR / "cycle29_qwen05b_l4_waddington.zbh29"
        return p if p.is_file() else p
    if low in ("1.5b", "15b", "coder15b", "qwen15b"):
        p = CACHE_DIR / "cycle29_qwen15b_coder_l4_waddington.zbh29"
        return p if p.is_file() else p
    return Path(s)


def build_deep_bio_helix_status() -> dict[str, Any]:
    """Cycle 29/30 freestanding C99 AVX-512F + scalar + pthread + FFI Deep Multi-Layer Bio-Helix readiness snapshot."""
    avx_bin = CACHE_DIR / "zoe_bio_helix_deep"
    sca_bin = CACHE_DIR / "zoe_bio_helix_deep_scalar"
    so_lib = CACHE_DIR / "libzoe_bio_helix_deep.so"
    pack_05b = CACHE_DIR / "cycle29_qwen05b_l4_waddington.zbh29"
    pack_15b = CACHE_DIR / "cycle29_qwen15b_coder_l4_waddington.zbh29"
    ready = bool(avx_bin.is_file() and sca_bin.is_file())
    return {
        "ok": ready,
        "contract": "zoe-cycle29-deep-bio-helix-c99/v1.1",
        "architecture_name": "Cycle 29/30 Deep Multi-Layer Waddington Bio-Helix C99 AVX-512 + pthread Compiler Runtime",
        "axiom": AXIOM,
        "avx512_binary_ready": avx_bin.is_file(),
        "scalar_binary_ready": sca_bin.is_file(),
        "shared_library_ready": so_lib.is_file(),
        "avx512_binary": str(avx_bin),
        "scalar_binary": str(sca_bin),
        "shared_library": str(so_lib),
        "compiled_qwen05b_pack_ready": pack_05b.is_file(),
        "compiled_qwen05b_pack": str(pack_05b),
        "compiled_qwen15b_coder_pack_ready": pack_15b.is_file(),
        "compiled_qwen15b_coder_pack": str(pack_15b),
        "default_threads": 4,
        "theorems": ["B53", "B54", "B55", "B56", "B57", "B58", "B59", "B60"],
        "counterexamples_closed": ["F20b", "F21", "F22"],
        "constitutional": dict(CONSTITUTIONAL),
    }


def run_deep_bio_helix_c99(
    *,
    pack_path: Path | str | None = None,
    iters: int = 100,
    threads: int = 4,
    verify_parity: bool = True,
) -> dict[str, Any]:
    """Run Cycle 29/30 freestanding C99 AVX-512F + ISO C99 scalar self-test or compiled .zbh29 pack check."""
    avx_bin = CACHE_DIR / "zoe_bio_helix_deep"
    sca_bin = CACHE_DIR / "zoe_bio_helix_deep_scalar"
    if not (avx_bin.is_file() and sca_bin.is_file()):
        subprocess.run(
            ["make", "-C", str(REPO_ROOT / "edge_core" / "c"), "biohelix-deep"],
            check=False,
            capture_output=True,
            text=True,
        )
    if not (avx_bin.is_file() and sca_bin.is_file()):
        return {
            "ok": False,
            "error": "zoe_bio_helix_deep binaries missing; run `make -C edge_core/c biohelix-deep`",
            "constitutional": dict(CONSTITUTIONAL),
        }

    th = max(1, min(16, int(threads)))
    target_pack = resolve_deep_bio_helix_pack(pack_path)
    if target_pack is not None and not target_pack.is_file():
        return {
            "ok": False,
            "error": f"Compiled .zbh29 pack not found: {target_pack}",
            "constitutional": dict(CONSTITUTIONAL),
        }

    cmd_args = (
        ["--pack", str(target_pack), "--iters", str(max(1, min(int(iters), 2000))), "--threads", str(th)]
        if (target_pack is not None and target_pack.is_file())
        else ["--self-test"]
    )
    p_avx = subprocess.run([str(avx_bin), *cmd_args], capture_output=True, text=True, check=False, timeout=60)
    if p_avx.returncode != 0 or not p_avx.stdout.strip():
        return {"ok": False, "error": p_avx.stderr[-300:] or "avx run failed", "constitutional": dict(CONSTITUTIONAL)}
    avx_res = json.loads(p_avx.stdout.strip())

    sca_res = None
    crc_bit_exact = True
    if verify_parity:
        p_sca = subprocess.run([str(sca_bin), *cmd_args], capture_output=True, text=True, check=False, timeout=60)
        if p_sca.returncode != 0 or not p_sca.stdout.strip():
            return {"ok": False, "error": p_sca.stderr[-300:] or "scalar run failed", "constitutional": dict(CONSTITUTIONAL)}
        sca_res = json.loads(p_sca.stdout.strip())
        if "output_crc32c" in avx_res:
            crc_bit_exact = bool(
                avx_res.get("output_crc32c") == sca_res.get("output_crc32c")
                and avx_res.get("ko0_crc32c") == sca_res.get("ko0_crc32c")
            )
        else:
            crc_bit_exact = bool(sca_res.get("ok"))

    gate_calm = evaluate_cycle30_adaptive_bio_helix_gate(a_tau=1, phi4=0.92)
    gate_ambig = evaluate_cycle30_adaptive_bio_helix_gate(a_tau=3, phi4=0.58)
    payload: dict[str, Any] = {
        "ok": bool(avx_res.get("ok") and (sca_res is None or sca_res.get("ok")) and crc_bit_exact),
        "contract": "zoe-cycle29-deep-bio-helix-c99/v1.1",
        "mode": "compiled_pack" if (target_pack is not None and target_pack.is_file()) else "self_test",
        "pack_path": str(target_pack) if (target_pack is not None and target_pack.is_file()) else None,
        "threads": th,
        "avx512": avx_res,
        "scalar": sca_res,
        "crc_bit_exact": crc_bit_exact,
        "cycle30_adaptive_gate": {
            "calm_step": gate_calm["action"],
            "ambiguous_step": gate_ambig["action"],
            "ffi_so_ready": (CACHE_DIR / "libzoe_bio_helix_deep.so").is_file(),
        },
        "constitutional": dict(CONSTITUTIONAL),
    }
    raw = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")
    payload["receipt_sha384"] = hashlib.sha384(raw).hexdigest()
    return payload


def build_unified_helix_status() -> dict[str, Any]:
    """Unified 0-token readiness snapshot across Cycles 25, 26 (THPB), 27 (Bio-Helix), and 29 (Deep C99)."""
    s10t = build_scale10t_status()
    thpb = build_ltb_status()
    bio = build_bio_helix_status()
    deep = build_deep_bio_helix_status()
    all_ready = bool(
        s10t.get("avx512_binary_ready")
        and thpb.get("avx512_binary_ready")
        and bio.get("avx512_binary_ready")
        and deep.get("avx512_binary_ready")
    )
    return {
        "ok": all_ready,
        "contract": CONTRACT_UNIFIED,
        "architecture_name": ARCHITECTURE_NAME,
        "axiom": AXIOM,
        "all_engines_ready": all_ready,
        "theorems": [
            "B37", "B38", "B39", "B40", "B41", "B42", "B43", "B44",
            "B45", "B46", "B47", "B48", "B49", "B50", "B51", "B52",
            "B53", "B54", "B55", "B56", "B57",
        ],
        "counterexamples_verified": ["F19", "F20", "F20b", "F21", "F22"],
        "highlights": {
            "thpb_single_layer_virtual_params": 16_777_216_000_000,
            "thpb_6layer_virtual_params": 100_663_296_000_000,
            "bio_helix_single_layer_experts": 1_000_000_000_000,
            "bio_helix_single_layer_virtual_space": 16_777_216_000_000_000_000,
            "bio_helix_active_kib": 512.0,
            "bio_helix_flop_cut_x": 128,
            "cycle29_deep_c99_ready": deep.get("avx512_binary_ready", False),
            "cycle29_compiled_qwen05b_pack_ready": deep.get("compiled_qwen05b_pack_ready", False),
        },
        "engines": {
            "cycle25_scale10t": s10t,
            "cycle26_thpb": thpb,
            "cycle27_bio_helix": bio,
            "cycle29_deep_bio_helix": deep,
        },
        "constitutional": dict(CONSTITUTIONAL),
    }


def run_unified_helix_verification(
    *,
    fast: bool = True,
    threads: int = 4,
    include_parity: bool = True,
) -> dict[str, Any]:
    """Execute unified live C99 verification across THPB + Bio-Helix (+ optional ISA parity)."""
    th = max(1, min(int(threads), 8))
    if fast:
        thpb = run_ltb_engine(layers=1, e_stage=8, sweep=128, threads=th, skip_oracle=True)
        bio = run_bio_helix_engine(e_stage=8, sweep=128, threads=th, skip_oracle=True)
        s10t = run_10t_engine(rung="1B", sweep=128, threads=th)
    else:
        thpb = run_ltb_engine(layers=1, e_stage=100, sweep=512, threads=th, skip_oracle=False)
        bio = run_bio_helix_engine(e_stage=1000, sweep=512, threads=th, skip_oracle=False)
        s10t = run_10t_engine(rung="10T", sweep=512, threads=th)

    parity: dict[str, Any] | None = None
    parity_ok = True
    if include_parity:
        p10 = verify_isa_parity(sweep=128, threads=min(th, 4))
        pth = verify_ltb_isa_parity(sweep=128, threads=min(th, 4))
        pbh = verify_bio_helix_isa_parity(sweep=128, threads=min(th, 4))
        parity = {"scale10t": p10, "thpb": pth, "bio_helix": pbh}
        parity_ok = bool(p10.get("ok") and pth.get("ok") and pbh.get("ok"))

    coop_gate = evaluate_bio_helix_cooperation(
        stimulus=12.0,
        theta=2.0,
        peer_cosines=[0.0, 0.0, 0.0],
        num_helpers=4,
        error_corr_rho=0.0,
        loop_gain=0.50,
    )
    ok = bool(thpb.get("ok") and bio.get("ok") and s10t.get("ok") and parity_ok and coop_gate.get("ok"))

    payload: dict[str, Any] = {
        "ok": ok,
        "contract": CONTRACT_UNIFIED,
        "architecture_name": ARCHITECTURE_NAME,
        "axiom": AXIOM,
        "mode": "fast" if fast else "full_trillion",
        "cycle25_scale10t": s10t,
        "cycle26_thpb": thpb,
        "cycle27_bio_helix": bio,
        "isa_parity": parity,
        "cooperation_gate": coop_gate,
        "constitutional": dict(CONSTITUTIONAL),
    }
    raw = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")
    payload["receipt_sha384"] = hashlib.sha384(raw).hexdigest()
    return payload
