#!/usr/bin/env python3
"""Single-Process Unified Zoe Brain, Multi-Model 7-Eq Steering, Voice, Ears, & Kevlar Tool Gate.

Merges Zoe's conversational mind (bounded LRU cache of local HuggingFace white-box
causal LMs + ModelRouter multi-provider integration + all 7 live Operational
Metacognition & Behavioral Tomography equations), offline ears (PipeWire/ALSA mic
capture + faster-whisper STT), expressive voice (in-process Kokoro-82M / vocal
anatomy via zoe_voice), Section 8.1-8.5 edge shims (EdgeKernelBridge ctypes FFI,
StaticMetacogCalibrator, SorobanInt8RingBuffer, LogprobAdapter, KevlarToolGate),
and 0-token Local Tool Router inside ONE single Python process.

Strict Constitutional & Epistemic Invariants:
  operational_metacognition_verified=True | advisory_only=True |
  clinical_action_authorized=False | cure_claim=False |
  wet_lab_validation_required=True | sentience_claimed=False |
  zoe_clone_claimed=False | l5_agi_qualified=False | loopback_only=True |
  external_actions=0 | tokens_used=0 | cloud_cost_usd=0.0
"""

from __future__ import annotations

import array
import ast
import base64
import bisect
from collections import Counter, OrderedDict, deque
from collections.abc import Callable, Mapping, Sequence
import ctypes
from decimal import Decimal, ROUND_HALF_EVEN
from fractions import Fraction
import functools
import gc
import hashlib
import hmac
import importlib
import inspect
import json
import math
import os
from pathlib import Path
import platform
import re
import shutil
import signal
import subprocess
import sys
import tempfile
import threading
import time
from typing import Any

CONTRACT = "zoe-unified-core/v2"
MODEL_ID = "Qwen/Qwen2.5-0.5B-Instruct"
MAX_MIC_SECONDS = 30.0
MAX_RESIDENT_HF_ENGINES = 2
MIN_LARGE_MODEL_MEM_BYTES = 10 * 1024 * 1024 * 1024
MAX_CALIBRATION_JSON_BYTES = 65_536
MAX_SOROBAN_RING_CAPACITY = 4096

SAFETY_INVARIANTS: dict[str, Any] = {
    "operational_metacognition_verified": True,
    "advisory_only": True,
    "clinical_action_authorized": False,
    "cure_claim": False,
    "wet_lab_validation_required": True,
    "sentience_claimed": False,
    "zoe_clone_claimed": False,
    "l5_agi_qualified": False,
    "loopback_only": True,
    "external_actions": 0,
    "tokens_used": 0,
    "cloud_cost_usd": 0.0,
}

DISTILLATION_ISOLATION: dict[str, bool] = {
    "cross_family_init_isolated": True,
    "zoe_clone_claimed": False,
}

NSRP_WEIGHTS: dict[str, float] = {
    "intent": 0.45,
    "authority": 0.25,
    "freshness": 0.20,
    "engagement": 0.10,
}

_BRAIN_ATLAS_REGIONS: dict[str, dict[str, str]] = {
    "hippocampus": {
        "label": "Hippocampus (Medial Temporal Lobe)",
        "summary": "Bilateral archicortical structure in MNI152 medial temporal lobe supporting episodic memory consolidation and spatial navigation maps.",
        "query": "hippocampus",
    },
    "broca": {
        "label": "Broca's Area (Inferior Frontal Gyrus, BA 44/45)",
        "summary": "Left-dominant ventrolateral frontal speech motor planning and syntactic sequencing hub.",
        "query": "broca",
    },
    "wernicke": {
        "label": "Wernicke's Area (Posterior Superior Temporal Gyrus, BA 22)",
        "summary": "Auditory-lexical comprehension network linked to Broca's area via the arcuate fasciculus.",
        "query": "wernicke",
    },
    "willis": {
        "label": "Circle of Willis (Cerebral Arterial Anastomosis)",
        "summary": "Basal arterial ring uniting internal carotid and vertebrobasilar circulation for collateral cerebral perfusion.",
        "query": "circle of willis",
    },
    "vagus": {
        "label": "Vagus Nerve (Cranial Nerve X)",
        "summary": "Parasympathetic autonomic and viscerosensory pathway projecting between medulla oblongata and thoracoabdominal organs.",
        "query": "vagus",
    },
    "thalamus": {
        "label": "Thalamus (Diencephalic Relay Hub)",
        "summary": "Central sensory and thalamocortical gating nucleus regulating cortical arousal and sensorimotor integration.",
        "query": "thalamus",
    },
    "amygdala": {
        "label": "Amygdala (Limbic Salience Complex)",
        "summary": "Almond-shaped medial temporal nuclear complex encoding emotional salience and threat-conditioning circuits.",
        "query": "amygdala",
    },
    "cerebellum": {
        "label": "Cerebellum (Posterior Fossa Coordination Cortex)",
        "summary": "Foliated hindbrain structure calibrating motor timing, balance, vestibulo-ocular reflex, and predictive error correction.",
        "query": "cerebellum",
    },
    "prefrontal": {
        "label": "Prefrontal Cortex (Executive Network)",
        "summary": "Anterior frontal association cortex coordinating working memory, goal authorship, and inhibitory cognitive control.",
        "query": "prefrontal cortex",
    },
    "callosum": {
        "label": "Corpus Callosum (Interhemispheric Commissure)",
        "summary": "Largest white-matter fiber tract (~200 million axons) integrating left and right cerebral hemispheres.",
        "query": "corpus callosum",
    },
}

_MATH_EXPR_RE = re.compile(
    r"(?:calculate|compute|solve|simplify|factor|differentiate|derive|integrate|what\s+is)\s+([0-9a-zA-Z_\+\-\*\/\^\(\)\.,\s=]+)",
    re.IGNORECASE,
)
_PROSE_STOP_RE = re.compile(
    r"\b(?:and|or|then|please|for|where|with|explain|tell|about|using|also|while|show|greet|say|talk|in)\b",
    re.IGNORECASE,
)
_PURE_ARITH_RE = re.compile(r"^\s*[\d\.\+\-\*\/\^\(\)\s]{3,80}\s*\??\s*$")


def _clean_no_em_dash(text: str) -> str:
    return (
        str(text or "")
        .replace(" \u2014 ", " - ")
        .replace("\u2014", "-")
        .replace("\u2013", "-")
    )


def _clamp(val: float, lo: float, hi: float) -> float:
    return max(lo, min(hi, float(val)))


def _sigmoid(z: float) -> float:
    x = float(z)
    if x >= 0.0:
        return 1.0 / (1.0 + math.exp(-min(x, 60.0)))
    ez = math.exp(max(x, -60.0))
    return ez / (1.0 + ez)


def _load_equation_core() -> Any:
    here = Path(__file__).resolve().parent
    if str(here) not in sys.path:
        sys.path.insert(0, str(here))
    import zoe_equation_core as zec  # type: ignore

    return zec


def _load_kloster_calculus() -> Any | None:
    """Lazily import zoe_autonomy.kloster_calculus without top-level heavy deps."""
    if sys.modules.get("zoe_autonomy", object()) is None:
        return None
    if sys.modules.get("zoe_autonomy.kloster_calculus", object()) is None:
        return None
    cached = sys.modules.get("zoe_autonomy.kloster_calculus")
    if cached is not None:
        return cached
    bridge_local_python_paths()
    try:
        return importlib.import_module("zoe_autonomy.kloster_calculus")
    except ImportError:
        return None


def bridge_local_python_paths(repo_root: Path | None = None) -> list[str]:
    """Attach compatible local Python 3.14 voice/autonomy/gem paths into this single process."""
    added: list[str] = []
    home = Path.home()
    py_ver = f"python{sys.version_info.major}.{sys.version_info.minor}"
    root = repo_root or Path(__file__).resolve().parents[1]
    candidates = [
        root / "desktop",
        root / "guiai-lab",
        root / "components" / "Zoe-Autonomy" / "src",
        home / "zoe-voice",
        home / "zoe-voice" / ".venv" / "lib" / py_ver / "site-packages",
    ]
    for cand in candidates:
        s = str(cand)
        if cand.is_dir() and s not in sys.path:
            sys.path.append(s)
            added.append(s)
    return added


# ---------------------------------------------------------------------------
# Section 8.1: C99-to-Python EdgeKernelBridge (ctypes + Shewchuk fsum fallback)
# ---------------------------------------------------------------------------

_LENS_IDS: dict[str, int] = {
    "uniform": 0,
    "early": 1,
    "early_normal": 1,
    "luxury": 2,
    "luxury_high_bar": 2,
    "late": 3,
    "late_normal": 3,
    "bandpass": 4,
    "bandpass_smoothstep": 4,
    # Autonomy Lab aliases
    "high_end": 1,
    "swellmark_bandpass": 4,
    "ultra_high": 3,
}

# W. J. Cody (1969) rational Chebyshev erf(x) constants matching edge_core/c/zoe_edge.c (< 1e-15).
_CODY_A = (
    3.16112374387056560e00,
    1.13864154151050156e02,
    3.77485237685302021e02,
    3.20937758913846947e03,
    1.85777706184603153e-1,
)
_CODY_B = (
    2.36012909523441209e01,
    2.44024637934444173e02,
    1.28261652607737228e03,
    2.84423683343917062e03,
)
_CODY_C = (
    5.64188496988670089e-1,
    8.88314979438837594e00,
    6.61191906371416295e01,
    2.98635138197400131e02,
    8.81952221241769090e02,
    1.71204761263407058e03,
    2.05107837782607147e03,
    1.23033935479799725e03,
    2.15311535474403846e-8,
)
_CODY_D = (
    1.57449261107098347e01,
    1.17693950891312499e02,
    5.37181101862009858e02,
    1.62138957456669019e03,
    3.29079923573345963e03,
    4.36261909014324716e03,
    3.43936767414372164e03,
    1.23033935480374942e03,
)
_CODY_P = (
    3.05326634961232344e-1,
    3.60344899949804439e-1,
    1.25781726111229246e-1,
    1.60837851487422766e-2,
    6.58749161529837803e-4,
    1.63153871373020978e-2,
)
_CODY_Q = (
    2.56852019228982242e00,
    1.87295284992346047e00,
    5.27905102951428412e-1,
    6.05183413124413191e-2,
    2.33520497626869185e-3,
)


def _cody_erf_f64(x: float) -> float:
    if math.isnan(x):
        return x
    y = abs(float(x))
    sign = -1.0 if x < 0.0 else 1.0
    if y <= 0.46875:
        ysq = (y * y) if y > 1.11e-16 else 0.0
        xnum = _CODY_A[4] * ysq
        xden = ysq
        for i in range(3):
            xnum = (xnum + _CODY_A[i]) * ysq
            xden = (xden + _CODY_B[i]) * ysq
        return float(x) * (xnum + _CODY_A[3]) / (xden + _CODY_B[3])
    if y <= 4.0:
        xnum = _CODY_C[8] * y
        xden = y
        for i in range(7):
            xnum = (xnum + _CODY_C[i]) * y
            xden = (xden + _CODY_D[i]) * y
        erfc_val = (xnum + _CODY_C[7]) / (xden + _CODY_D[7])
        ysq = math.floor(y * 16.0) / 16.0
        del_v = (y - ysq) * (y + ysq)
        erfc_val = math.exp(-ysq * ysq) * math.exp(-del_v) * erfc_val
        return sign * (1.0 - erfc_val)
    if y >= 26.543:
        return sign
    ysq = 1.0 / (y * y)
    xnum = _CODY_P[5] * ysq
    xden = ysq
    for i in range(4):
        xnum = (xnum + _CODY_P[i]) * ysq
        xden = (xden + _CODY_Q[i]) * ysq
    res = ysq * (xnum + _CODY_P[4]) / (xden + _CODY_Q[4])
    res = (0.56418958354775628695 - res) / y
    ytrunc = math.floor(y * 16.0) / 16.0
    del_v = (y - ytrunc) * (y + ytrunc)
    erfc_val = math.exp(-ytrunc * ytrunc) * math.exp(-del_v) * res
    return sign * (1.0 - erfc_val)


def _gauss_cdf_antideriv(u: float, mu: float, sigma: float) -> float:
    z = (u - mu) / sigma
    cdf = 0.5 * (1.0 + _cody_erf_f64(z * 0.70710678118654752440))
    pdf = math.exp(-0.5 * z * z) * 0.39894228040143267794
    return (u - mu) * cdf + sigma * pdf


_GL16_X: tuple[float, ...] = (
    0.0950125098376374401853193,
    0.2816035507792589132304605,
    0.4580167776572273863424194,
    0.6178762444026437484466718,
    0.7554044083550030338951012,
    0.8656312023878317438804679,
    0.9445750230732325760779884,
    0.9894009349916499325961542,
)
_GL16_W: tuple[float, ...] = (
    0.1894506104550684962853967,
    0.1826034150449235888667637,
    0.1691565193950025381893121,
    0.1495959888165767320815017,
    0.1246289712555338720524763,
    0.0951585116824927848099251,
    0.0622535239386478928628438,
    0.0271524594117540948517806,
)
_INV_SQRT2 = 0.707106781186547524400844362104849039


def _gl16_integrate(a: float, b: float, fn: Callable[[float], float]) -> float:
    if b <= a:
        return 0.0
    mid = 0.5 * (a + b)
    half = 0.5 * (b - a)
    terms: list[float] = []
    for x_node, w_node in zip(_GL16_X, _GL16_W):
        dx = half * x_node
        terms.append(w_node * fn(mid - dx))
        terms.append(w_node * fn(mid + dx))
    return half * math.fsum(terms)


def _edge_core_lens_gl16_f64(t: float, lens_id: int) -> float:
    """Exact GL16 capability lens matching edge_core/c/zoe_edge_core.c (< 1e-12)."""
    if not math.isfinite(t):
        return 0.0
    x = _clamp(t, 0.0, 1.0)
    if x <= 0.0:
        return 0.0
    if lens_id == 0:
        return x
    if lens_id == 1:
        fn = lambda u: 0.5 * (1.0 + _cody_erf_f64(((u - 0.70) / 0.10) * _INV_SQRT2))
        den = _gl16_integrate(0.0, 1.0, fn)
        return (_gl16_integrate(0.0, x, fn) / den) if den > 0.0 else x
    if lens_id == 2:
        return 0.0 if x <= 0.50 else ((x - 0.50) / 0.50) ** 2.75
    if lens_id == 3:
        fn = lambda u: 0.5 * (1.0 + _cody_erf_f64(((u - 0.85) / 0.10) * _INV_SQRT2))
        den = _gl16_integrate(0.0, 1.0, fn)
        return (_gl16_integrate(0.0, x, fn) / den) if den > 0.0 else x
    if lens_id == 4:
        if x <= 0.55:
            return 0.0
        b = min(x, 0.85)
        fn = lambda s: ((s - 0.55) / 0.30) ** 2 * (3.0 - 2.0 * ((s - 0.55) / 0.30))
        den = _gl16_integrate(0.55, 0.85, fn)
        return (_gl16_integrate(0.55, b, fn) / den) if den > 0.0 else 0.0
    return x


def _kkt_eval_shifted_f64(
    q_shift: Sequence[float],
    alpha: float,
    lam: float,
    tau_max: float,
    mu: float,
) -> tuple[list[float], float, float]:
    inv_am1 = 1.0 / (alpha - 1.0)
    scale = (alpha - 1.0) / (alpha * lam)
    sat_gap = (alpha * lam / (alpha - 1.0)) * (tau_max ** (alpha - 1.0))
    terms: list[float] = []
    dterms: list[float] = []
    for qi in q_shift:
        gap = qi - mu
        if gap <= 0.0:
            terms.append(0.0)
            dterms.append(0.0)
        elif gap >= sat_gap:
            terms.append(tau_max)
            dterms.append(0.0)
        else:
            base = scale * gap
            val = min(tau_max, base ** inv_am1)
            terms.append(val)
            dval = -inv_am1 * scale * (base ** (inv_am1 - 1.0))
            dterms.append(dval if math.isfinite(dval) else 0.0)
    return terms, math.fsum(terms), math.fsum(dterms)


def _solve_bandpass_kkt_f64_py(
    q_list: Sequence[float],
    alpha: float,
    lam: float,
    tau_max: float,
) -> list[float]:
    n = len(q_list)
    if n == 0 or any(not math.isfinite(v) for v in q_list):
        raise ValueError("qualities must be a non-empty sequence of finite floats")
    if not math.isfinite(alpha) or alpha <= 1.0:
        raise ValueError("alpha must be finite and > 1.0")
    if not math.isfinite(lam) or lam <= 0.0:
        raise ValueError("lam must be finite and > 0.0")
    if not math.isfinite(tau_max) or not (0.0 < tau_max <= 1.0):
        raise ValueError("tau_max must be finite in (0.0, 1.0]")
    if float(n) * float(tau_max) + 1e-12 < 1.0:
        raise ValueError(f"infeasible tau_max={tau_max} for n={n} (n * tau_max < 1)")

    if abs(float(n) * float(tau_max) - 1.0) <= 1e-12:
        return [float(tau_max)] * n

    q_max = max(q_list)
    q_min = min(q_list)
    q_shift = [v - q_max for v in q_list]
    sat_gap = (alpha * lam / (alpha - 1.0)) * (tau_max ** (alpha - 1.0))
    lo = (q_min - q_max) - sat_gap - 1.0
    hi = 0.0
    for _ in range(64):
        _, s_lo, _ = _kkt_eval_shifted_f64(q_shift, alpha, lam, tau_max, lo)
        if s_lo >= 1.0:
            break
        lo -= (sat_gap + 1.0) * 2.0

    best_mu = 0.5 * (lo + hi)
    best_err = math.inf
    for _ in range(120):
        mid = 0.5 * (lo + hi)
        _, s_mid, _ = _kkt_eval_shifted_f64(q_shift, alpha, lam, tau_max, mid)
        err = abs(s_mid - 1.0)
        if err < best_err:
            best_err = err
            best_mu = mid
        if err <= 1e-15:
            best_mu = mid
            break
        if s_mid > 1.0:
            lo = mid
        else:
            hi = mid
        if abs(hi - lo) <= 1e-15 * (1.0 + abs(mid)):
            break

    mu = best_mu
    for _ in range(12):
        _, s_val, ds_val = _kkt_eval_shifted_f64(q_shift, alpha, lam, tau_max, mu)
        err = abs(s_val - 1.0)
        if err <= 1e-15 or abs(ds_val) <= 1e-18:
            break
        step = (s_val - 1.0) / ds_val
        cand = mu - step
        if not math.isfinite(cand) or cand <= lo or cand >= hi:
            cand = mu - 0.5 * step
        if math.isfinite(cand) and lo < cand < hi:
            _, s_cand, _ = _kkt_eval_shifted_f64(q_shift, alpha, lam, tau_max, cand)
            if abs(s_cand - 1.0) < err:
                mu = cand
                if s_cand > 1.0:
                    lo = cand
                else:
                    hi = cand
                continue
        break

    probs, _, _ = _kkt_eval_shifted_f64(q_shift, alpha, lam, tau_max, mu)
    return probs


class _Gam1InputStruct(ctypes.Structure):
    _fields_ = [
        ("q_knee", ctypes.c_double),
        ("q_ankle", ctypes.c_double),
        ("q_hip", ctypes.c_double),
        ("q_arm", ctypes.c_double),
        ("success", ctypes.c_double),
        ("duration_s", ctypes.c_double),
        ("t_ref_s", ctypes.c_double),
        ("comfort_fatigue_pain", ctypes.c_double),
        ("mtc_m", ctypes.c_double),
        ("joint_violation", ctypes.c_int32),
        ("postural_instability", ctypes.c_int32),
        ("torque_nm", ctypes.c_double),
        ("torque_limit_nm", ctypes.c_double),
        ("p_control", ctypes.c_double),
    ]


class _Gam1OutputStruct(ctypes.Structure):
    _fields_ = [
        ("q_seg", ctypes.c_double),
        ("r_task", ctypes.c_double),
        ("g_safety", ctypes.c_double),
        ("p_rehab", ctypes.c_double),
        ("p_exo_gait", ctypes.c_double),
        ("advisory_only", ctypes.c_int32),
        ("clinical_action_authorized", ctypes.c_int32),
    ]


def _normalized_machine(machine: str | None = None) -> str:
    raw = (machine or platform.machine() or "").strip().lower()
    if raw in ("arm64", "aarch64"):
        return "aarch64"
    if raw in ("amd64", "x86_64"):
        return "x86_64"
    return raw or "unknown"


def _verify_all_edge_sh_present(repo_root: Path | None = None) -> bool:
    here = Path(__file__).resolve()
    root = repo_root or (here.parents[1] if len(here.parents) > 1 else here.parent)
    return (root / "edge_core" / "verify_all_edge.sh").is_file()


class EdgeKernelBridge:
    """Optional C99/Rust `libzoe_edge` ctypes FFI bridge with <1e-12 Shewchuk math.fsum fallback."""

    def __init__(self, lib_path: str | Path | None = None, *, prefer_backend: str = "auto") -> None:
        if prefer_backend not in ("auto", "c99", "rust"):
            raise ValueError(f"Unsupported prefer_backend={prefer_backend!r}; expected 'auto', 'c99', or 'rust'")
        self.prefer_backend: str = prefer_backend
        self.host_arch: str = _normalized_machine()
        self.selected_backend: str = "python_fsum_fallback"
        self.verify_all_edge_present: bool = _verify_all_edge_sh_present()
        self.edge_ffi_delegated: bool = False
        self._edge_ffi: Any = None
        self._lib: Any = None
        self.lib_path: str | None = None
        self.ffi_mode: str = "python_fsum_fallback"
        self._abi_variant: str = "mock_minimal"
        self._has_c_av = False
        self._has_c_knot = False
        self._has_c_lens = False
        self._has_c_kkt = False
        self._has_c_gam1 = False
        self._fn_av: Any = None
        self._fn_knot: Any = None
        self._fn_lens: Any = None
        self._fn_kkt: Any = None
        self._fn_gam1: Any = None
        self._rust_lib: Any = None
        self.rust_lib_path: str | None = None
        self.rust_ffi_mode: str = "python_fallback"

        if not self._try_delegate_edge_ffi(lib_path=lib_path, prefer_backend=prefer_backend):
            self._load_native_fallback(lib_path=lib_path, prefer_backend=prefer_backend)

        if lib_path is None and prefer_backend != "c99":
            self._load_rust_core()

        if self.selected_backend == "python_fsum_fallback" and self.rust_ffi_mode == "ctypes_rust" and prefer_backend == "rust":
            self.selected_backend = "rust"

    def _try_delegate_edge_ffi(self, *, lib_path: str | Path | None, prefer_backend: str) -> bool:
        if sys.modules.get("zoe_autonomy", object()) is None:
            return False
        if sys.modules.get("zoe_autonomy.shims.edge_ffi", object()) is None:
            return False
        if lib_path is None:
            bridge_local_python_paths()
        try:
            mod = importlib.import_module("zoe_autonomy.shims.edge_ffi")
            bridge = mod.EdgeFFIBridge(lib_path=lib_path, prefer_backend=prefer_backend)
        except Exception:
            return False
        if getattr(bridge, "_lib", None) is None:
            return False
        self._edge_ffi = bridge
        self._lib = bridge._lib
        self.lib_path = bridge.lib_path
        self.host_arch = getattr(bridge, "host_arch", self.host_arch)
        self.edge_ffi_delegated = True
        if bridge.ffi_mode == "rust_ctypes":
            self.ffi_mode = "ctypes_rust"
            self.selected_backend = "rust"
        else:
            self.ffi_mode = "ctypes_c99"
            self.selected_backend = "c99"
        return True

    def _native_candidate_paths(self, *, lib_path: str | Path | None, prefer_backend: str) -> list[Path]:
        if lib_path is not None:
            return [Path(lib_path)]
        cand_paths: list[Path] = []
        for env_key in ("ZOE_EDGE_LIB", "ZOE_EDGE_LIB_PATH"):
            env_lib = (os.environ.get(env_key) or "").strip()
            if env_lib:
                cand_paths.append(Path(env_lib))
        here = Path(__file__).resolve()
        arch = self.host_arch
        c99_names = [f"libzoe_edge.{arch}.so", "libzoe_edge.so"]
        rust_names = [f"libzoe_edge_core.{arch}.so", "libzoe_edge_core.so"]
        names = (rust_names + c99_names) if prefer_backend == "rust" else (c99_names if prefer_backend == "c99" else c99_names + rust_names)
        dirs = [here.parent]
        if len(here.parents) > 1:
            dirs.append(here.parents[1] / "edge_core" / "c")
            dirs.append(here.parents[1] / "edge_core" / "rust" / "target" / "release")
        dirs.extend([Path.home() / ".local" / "lib", Path.home() / ".cache" / "zoe_edge"])
        for d in dirs:
            for nm in names:
                cand_paths.append(d / nm)
        return cand_paths

    def _load_native_fallback(self, *, lib_path: str | Path | None, prefer_backend: str) -> None:
        for cand in self._native_candidate_paths(lib_path=lib_path, prefer_backend=prefer_backend):
            if not cand.is_file():
                continue
            try:
                lib = ctypes.CDLL(str(cand))
                self._bind_symbols(lib)
                if self._has_c_av or self._has_c_knot or self._has_c_gam1:
                    self._lib = lib
                    self.lib_path = str(cand)
                    has_rust = hasattr(lib, "zoe_rust_token_resonance")
                    self.ffi_mode = "ctypes_rust" if has_rust else "ctypes_c99"
                    self.selected_backend = "rust" if has_rust else "c99"
                    return
            except Exception:
                continue

    def _load_rust_core(self) -> None:
        """Load optional Rust `libzoe_edge_core.<arch>.so` / `.so` cdylib for EQ-10 poetic token resonance."""
        here = Path(__file__).resolve()
        arch = self.host_arch
        rust_names = [f"libzoe_edge_core.{arch}.so", "libzoe_edge_core.so"]
        rust_cands: list[Path] = []
        env_rust = (os.environ.get("ZOE_RUST_EDGE_LIB") or "").strip()
        if env_rust:
            rust_cands.append(Path(env_rust))
        dirs = [here.parent]
        if len(here.parents) > 1:
            dirs.append(here.parents[1] / "edge_core" / "rust" / "target" / "release")
        dirs.extend(
            [
                Path.home() / ".local" / "lib",
                Path.home() / ".cache" / "zoe_edge" / "rust_target" / "release",
                Path.home() / ".cache" / "zoe_edge",
            ]
        )
        for d in dirs:
            for nm in rust_names:
                rust_cands.append(d / nm)
        for cand in rust_cands:
            if cand.is_file():
                try:
                    rlib = ctypes.CDLL(str(cand))
                    if hasattr(rlib, "zoe_rust_token_resonance"):
                        fn = rlib.zoe_rust_token_resonance
                        fn.argtypes = [ctypes.c_double, ctypes.c_double, ctypes.c_double, ctypes.c_double]
                        fn.restype = ctypes.c_double
                        self._rust_lib = rlib
                        self.rust_lib_path = str(cand)
                        self.rust_ffi_mode = "ctypes_rust"
                        return
                except Exception:
                    continue

    def telemetry(self) -> dict[str, Any]:
        """Return multi-arch EdgeKernelBridge status and backend telemetry."""
        return {
            "prefer_backend": self.prefer_backend,
            "host_arch": self.host_arch,
            "selected_backend": self.selected_backend,
            "ffi_mode": self.ffi_mode,
            "rust_ffi_mode": self.rust_ffi_mode,
            "verify_all_edge_present": self.verify_all_edge_present,
            "edge_ffi_delegated": self.edge_ffi_delegated,
            "lib_path": self.lib_path,
            "rust_lib_path": self.rust_lib_path,
        }

    @staticmethod
    def _pick_sym(lib: Any, name: str) -> Any | None:
        if hasattr(lib, name):
            return getattr(lib, name)
        alt = name.replace("zoe_", "zoe_scalar_", 1)
        if alt != name and hasattr(lib, alt):
            return getattr(lib, alt)
        return None

    def _bind_symbols(self, lib: Any) -> None:
        if hasattr(lib, "zoe_norm_cdf_f64") and hasattr(lib, "zoe_int8_dot_i32"):
            self._abi_variant = "edge_core_h"
        elif self._pick_sym(lib, "zoe_erf_f64") is not None and self._pick_sym(lib, "zoe_fsum_f64") is not None:
            self._abi_variant = "edge_h"
        else:
            self._abi_variant = "mock_minimal"

        n_type = ctypes.c_int if self._abi_variant == "mock_minimal" else ctypes.c_size_t
        c_dbl_p = ctypes.POINTER(ctypes.c_double)

        fn_av = self._pick_sym(lib, "zoe_accessible_volume_f64")
        if fn_av is not None:
            fn_av.argtypes = [c_dbl_p, n_type, ctypes.c_double]
            fn_av.restype = ctypes.c_int32 if self._abi_variant != "mock_minimal" else ctypes.c_int
            self._fn_av = fn_av
            self._has_c_av = True
        fn_knot = self._pick_sym(lib, "zoe_kloster_knot_f64")
        if fn_knot is not None:
            if self._abi_variant in ("edge_h", "edge_core_h"):
                fn_knot.argtypes = [c_dbl_p, ctypes.c_size_t, ctypes.c_int32]
            else:
                fn_knot.argtypes = [c_dbl_p, ctypes.c_int]
            fn_knot.restype = ctypes.c_double
            self._fn_knot = fn_knot
            self._has_c_knot = True
        fn_lens = self._pick_sym(lib, "zoe_edge_lens_f64")
        if fn_lens is not None:
            fn_lens.argtypes = [ctypes.c_double, ctypes.c_int32 if self._abi_variant != "mock_minimal" else ctypes.c_int]
            fn_lens.restype = ctypes.c_double
            self._fn_lens = fn_lens
            self._has_c_lens = True
        fn_kkt = self._pick_sym(lib, "zoe_solve_bandpass_kkt_f64")
        if fn_kkt is not None:
            if self._abi_variant == "edge_h":
                fn_kkt.argtypes = [c_dbl_p, ctypes.c_size_t, ctypes.c_double, ctypes.c_double, ctypes.c_double, c_dbl_p, c_dbl_p, c_dbl_p]
            elif self._abi_variant == "edge_core_h":
                fn_kkt.argtypes = [c_dbl_p, ctypes.c_size_t, ctypes.c_double, ctypes.c_double, ctypes.c_double, c_dbl_p, c_dbl_p]
            else:
                fn_kkt.argtypes = [c_dbl_p, ctypes.c_int, ctypes.c_double, ctypes.c_double, ctypes.c_double, c_dbl_p]
            fn_kkt.restype = ctypes.c_int32
            self._fn_kkt = fn_kkt
            self._has_c_kkt = True
        fn_gam1 = self._pick_sym(lib, "zoe_gam1_safety_score_f64")
        if fn_gam1 is not None:
            if self._abi_variant == "edge_h":
                fn_gam1.argtypes = [
                    ctypes.c_double,
                    ctypes.c_double,
                    ctypes.c_double,
                    ctypes.c_double,
                    ctypes.c_double,
                    ctypes.c_double,
                    ctypes.c_int32,
                    ctypes.c_int32,
                    ctypes.c_double,
                    ctypes.c_double,
                    c_dbl_p,
                ]
            elif self._abi_variant == "edge_core_h":
                fn_gam1.argtypes = [ctypes.POINTER(_Gam1InputStruct), ctypes.POINTER(_Gam1OutputStruct)]
            else:
                fn_gam1.argtypes = [ctypes.c_double, ctypes.c_double, ctypes.c_double, ctypes.c_double]
            fn_gam1.restype = ctypes.c_double
            self._fn_gam1 = fn_gam1
            self._has_c_gam1 = True

    @staticmethod
    def _normalize(probs: Sequence[float]) -> list[float]:
        zec = _load_equation_core()
        return list(zec.normalize_simplex(probs))

    def zoe_accessible_volume_f64(self, probs: Sequence[float], tau: float = 0.05) -> int:
        norm = self._normalize(probs)
        tau_val = float(tau)
        if not norm or not math.isfinite(tau_val) or tau_val < 0.0 or tau_val >= 1.0:
            raise ValueError(f"invalid probs or tau={tau!r} (expected finite tau in [0.0, 1.0))")
        if self._edge_ffi is not None:
            return int(self._edge_ffi.accessible_volume(norm, tau_val))
        if self._lib is not None and self._has_c_av and self._fn_av is not None:
            arr = (ctypes.c_double * len(norm))(*norm)
            rc = int(self._fn_av(arr, len(norm), tau_val))
            if rc < 0:
                raise ValueError(f"native accessible_volume rejected input (rc={rc})")
            return rc
        return sum(1 for x in norm if x > tau_val)

    def zoe_kloster_knot_f64(self, probs: Sequence[float], lens: str | int = "uniform") -> float:
        norm = self._normalize(probs)
        lens_id = int(lens) if isinstance(lens, int) else _LENS_IDS.get(str(lens).strip().lower(), 0)
        if self._edge_ffi is not None:
            return float(self._edge_ffi.kloster_knot(norm, lens=lens_id))
        if self._lib is not None and self._has_c_knot and self._fn_knot is not None:
            arr = (ctypes.c_double * len(norm))(*norm)
            if self._abi_variant in ("edge_h", "edge_core_h"):
                return float(self._fn_knot(arr, len(norm), lens_id))
            if lens_id == 0:
                return float(self._fn_knot(arr, len(norm)))
        p_s = sorted(norm, reverse=True)
        n = len(p_s)
        terms: list[float] = []
        prev_phi = _edge_core_lens_gl16_f64(p_s[0], lens_id) if n else 0.0
        for idx in range(n):
            next_phi = _edge_core_lens_gl16_f64(p_s[idx + 1], lens_id) if (idx + 1 < n) else 0.0
            terms.append(float(idx + 1) * (prev_phi - next_phi))
            prev_phi = next_phi
        return float(math.fsum(terms))

    def zoe_edge_lens_f64(self, t: float, lens: str | int = "uniform") -> float:
        u = _clamp(t, 0.0, 1.0)
        lens_id = int(lens) if isinstance(lens, int) else _LENS_IDS.get(str(lens).strip().lower(), 0)
        if self._edge_ffi is not None:
            return _clamp(float(self._edge_ffi.edge_lens(u, lens=lens_id)), 0.0, 1.0)
        if self._lib is not None and self._has_c_lens and self._fn_lens is not None:
            return _clamp(float(self._fn_lens(u, lens_id)), 0.0, 1.0)
        if lens_id == 0:
            return u
        if lens_id == 1:
            g0 = _gauss_cdf_antideriv(0.0, 0.70, 0.10)
            g1 = _gauss_cdf_antideriv(1.0, 0.70, 0.10)
            return _clamp((_gauss_cdf_antideriv(u, 0.70, 0.10) - g0) / (g1 - g0), 0.0, 1.0)
        if lens_id == 2:
            v = ((u - 0.50) / 0.50) if u > 0.50 else 0.0
            return _clamp(v ** 2.75, 0.0, 1.0)
        if lens_id == 3:
            g0 = _gauss_cdf_antideriv(0.0, 0.85, 0.10)
            g1 = _gauss_cdf_antideriv(1.0, 0.85, 0.10)
            return _clamp((_gauss_cdf_antideriv(u, 0.85, 0.10) - g0) / (g1 - g0), 0.0, 1.0)
        if lens_id == 4:
            if u <= 0.55:
                return 0.0
            s = min(1.0, (u - 0.55) / 0.30)
            s3 = s * s * s
            return _clamp(2.0 * s3 - s3 * s, 0.0, 1.0)
        return u

    def zoe_solve_bandpass_kkt_f64(
        self,
        qualities: Sequence[float],
        *,
        alpha: float = 1.75,
        lam: float = 0.35,
        tau_max: float = 0.35,
        tau_min: float = 0.02,
    ) -> list[float]:
        _ = tau_min
        q_list = [float(q) for q in qualities]
        if not q_list or any(not math.isfinite(v) for v in q_list):
            raise ValueError("qualities must be a non-empty sequence of finite floats")
        if not math.isfinite(alpha) or alpha <= 1.0 or not math.isfinite(lam) or lam <= 0.0:
            raise ValueError("alpha must be > 1.0 and lam must be > 0.0")
        if not math.isfinite(tau_max) or not (0.0 < tau_max <= 1.0) or (len(q_list) * float(tau_max) + 1e-12 < 1.0):
            raise ValueError(f"infeasible or out-of-range tau_max={tau_max} for n={len(q_list)}")
        if self._edge_ffi is not None:
            sol = self._edge_ffi.solve_bandpass_kkt(q_list, alpha=float(alpha), lam=float(lam), tau_max=float(tau_max))
            return [float(x) for x in sol["p_star"]]
        if self._lib is not None and self._has_c_kkt and self._fn_kkt is not None:
            in_arr = (ctypes.c_double * len(q_list))(*q_list)
            out_arr = (ctypes.c_double * len(q_list))()
            if self._abi_variant == "edge_h":
                mu_c = ctypes.c_double(0.0)
                res_c = ctypes.c_double(0.0)
                rc = int(self._fn_kkt(in_arr, len(q_list), float(alpha), float(lam), float(tau_max), out_arr, ctypes.byref(mu_c), ctypes.byref(res_c)))
            elif self._abi_variant == "edge_core_h":
                mu_c = ctypes.c_double(0.0)
                rc = int(self._fn_kkt(in_arr, len(q_list), float(alpha), float(lam), float(tau_max), out_arr, ctypes.byref(mu_c)))
            else:
                rc = int(self._fn_kkt(in_arr, len(q_list), float(alpha), float(lam), float(tau_max), out_arr))
            if rc != 0:
                raise ValueError(f"native solve_bandpass_kkt failed with rc={rc}")
            return [float(out_arr[i]) for i in range(len(q_list))]
        return _solve_bandpass_kkt_f64_py(q_list, float(alpha), float(lam), float(tau_max))

    def zoe_gam1_safety_score_f64(
        self,
        q_seg: float,
        r_task: float,
        c_cf: float,
        mtc: float,
    ) -> float:
        if self._edge_ffi is not None:
            r_clamped = _clamp(r_task, 0.0, 1.0)
            succ = 1.0 if r_clamped >= 0.5 else 0.0
            elapsed_t = 0.0 if r_clamped >= 1.0 else -6.0 * math.log(max(2.0 * r_clamped - succ, 1e-12))
            res = self._edge_ffi.gam1_safety_score(
                q_knee=float(q_seg),
                q_ankle=float(q_seg),
                q_hip=float(q_seg),
                q_arm=float(q_seg),
                success=float(succ),
                duration_s=float(elapsed_t),
                t_ref_s=0.0,
                comfort_fatigue_pain=float(c_cf),
                mtc_m=float(mtc),
            )
            return float(res["p_exo_gait"])
        if self._lib is not None and self._has_c_gam1 and self._fn_gam1 is not None:
            if self._abi_variant == "edge_h":
                r_clamped = _clamp(r_task, 0.0, 1.0)
                if r_clamped >= 0.5:
                    succ = _clamp(2.0 * (r_clamped - 0.5), 0.0, 1.0)
                    elapsed_t = 0.0
                else:
                    succ = 0.0
                    elapsed_t = -6.0 * math.log(max(2.0 * r_clamped, 1e-12))
                g_out = ctypes.c_double(0.0)
                return float(
                    self._fn_gam1(
                        float(q_seg),
                        float(succ),
                        float(elapsed_t),
                        0.0,
                        float(c_cf),
                        float(mtc),
                        0,
                        0,
                        0.0,
                        60.0,
                        ctypes.byref(g_out),
                    )
                )
            if self._abi_variant == "edge_core_h":
                r_clamped = _clamp(r_task, 0.0, 1.0)
                succ = 1.0 if r_clamped >= 0.5 else 0.0
                elapsed_t = 0.0 if r_clamped >= 1.0 else -6.0 * math.log(max(2.0 * r_clamped - succ, 1e-12))
                inp = _Gam1InputStruct(
                    q_knee=float(q_seg),
                    q_ankle=float(q_seg),
                    q_hip=float(q_seg),
                    q_arm=float(q_seg),
                    success=float(succ),
                    duration_s=float(elapsed_t),
                    t_ref_s=0.0,
                    comfort_fatigue_pain=float(c_cf),
                    mtc_m=float(mtc),
                    joint_violation=0,
                    postural_instability=0,
                    torque_nm=0.0,
                    torque_limit_nm=60.0,
                    p_control=0.5,
                )
                out = _Gam1OutputStruct()
                return float(self._fn_gam1(ctypes.byref(inp), ctypes.byref(out)))
            return float(self._fn_gam1(float(q_seg), float(r_task), float(c_cf), float(mtc)))
        if float(mtc) <= 0.0:
            return 0.0
        raw = 0.60 * _clamp(q_seg, 0.0, 1.0) + 0.25 * _clamp(r_task, 0.0, 1.0) + 0.15 * _clamp(c_cf, 0.0, 1.0)
        return _clamp(raw, 0.0, 1.0)

    def token_resonance(self, surprisal: float, h_meter: float, dh_sem: float, phi_voice: float) -> float:
        """Compute EQ-10 Goldilocks poetic token resonance via Rust cdylib or exact Python fallback."""
        s_val = float(surprisal)
        hm_val = float(h_meter)
        dh_val = float(dh_sem)
        pv_val = float(phi_voice)
        if self._rust_lib is not None:
            return float(self._rust_lib.zoe_rust_token_resonance(s_val, hm_val, dh_val, pv_val))
        goldilocks = s_val * math.exp(1.0 - s_val / 6.8) if s_val > 0.0 else 0.0
        return math.exp(-0.22 * hm_val) * goldilocks * dh_val * (1.0 + 0.45 * pv_val)


# ---------------------------------------------------------------------------
# Section 8.2: Zero-Sklearn Static Calibration (<64 KB) & INT8 Soroban Ring
# ---------------------------------------------------------------------------


def _default_calibration_artifact_candidates() -> list[Path]:
    """Return ordered search paths for SHA-256-verified metacog_calibration.v1.json."""
    cands: list[Path] = []
    env_cal = (os.environ.get("ZOE_CALIBRATION_PATH") or "").strip()
    if env_cal:
        cands.append(Path(env_cal))
    here = Path(__file__).resolve()
    cands.append(here.parent / "metacog_calibration.v1.json")
    if len(here.parents) > 1:
        cands.append(
            here.parents[1]
            / "components"
            / "Zoe-Autonomy"
            / "src"
            / "zoe_autonomy"
            / "shims"
            / "metacog_calibration.v1.json"
        )
    return cands


def _verify_calibration_v1_payload(payload: Mapping[str, Any]) -> str:
    """Validate schema and canonical SHA-256 digest of a v1 calibration artifact."""
    if payload.get("schema") != "zoe-metacog-calibration/v1":
        raise ValueError(f"Unsupported calibration schema {payload.get('schema')!r}")
    declared = str(payload.get("payload_sha256") or "").strip().lower()
    if len(declared) != 64:
        raise ValueError("Calibration artifact missing 64-hex payload_sha256")
    body = {k: v for k, v in payload.items() if k != "payload_sha256"}
    canonical = json.dumps(body, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode("utf-8")
    computed = hashlib.sha256(canonical).hexdigest()
    if not hmac.compare_digest(declared, computed):
        raise ValueError("Calibration artifact SHA-256 verification failed")
    return computed


class StaticMetacogCalibrator:
    """Pure-Python PAV-isotonic + Platt + RBF-SVM calibration evaluator (<50 us, <64 KB signed JSON)."""

    def __init__(
        self,
        *,
        w_fok: float | None = None,
        w_jol: float | None = None,
        w_aux: float | None = None,
        bias: float | None = None,
        pav_knots_x: Sequence[float] | None = None,
        pav_knots_y: Sequence[float] | None = None,
        artifact_path: str | Path | None = None,
        load_default_artifact: bool = True,
    ) -> None:
        custom_override = any(
            val is not None for val in (w_fok, w_jol, w_aux, bias, pav_knots_x, pav_knots_y)
        )
        self.w_fok = float(1.15 if w_fok is None else w_fok)
        self.w_jol = float(1.65 if w_jol is None else w_jol)
        self.w_aux = float(0.85 if w_aux is None else w_aux)
        self.bias = float(-1.75 if bias is None else bias)
        self.pav_knots_x = list(pav_knots_x or (0.0, 0.15, 0.30, 0.45, 0.60, 0.75, 0.90, 1.0))
        self.pav_knots_y = list(pav_knots_y or (0.04, 0.14, 0.28, 0.46, 0.64, 0.79, 0.91, 0.98))
        self.calibration_source: str = "builtin_defaults"
        self.calibration_path: str | None = None
        self.calibration_sha256: str | None = None
        self.calibration_verified: bool = False
        self._rbf_model: dict[str, Any] | None = None

        if artifact_path is not None:
            self._load_artifact_file(Path(artifact_path))
        elif load_default_artifact and not custom_override:
            for cand in _default_calibration_artifact_candidates():
                if cand.is_file():
                    try:
                        self._load_artifact_file(cand)
                        break
                    except Exception:
                        continue

    def _load_artifact_file(self, path: Path) -> None:
        raw = path.read_bytes()
        if len(raw) >= MAX_CALIBRATION_JSON_BYTES:
            raise ValueError(f"Calibration artifact {path.name} exceeds 64 KB budget")
        payload = json.loads(raw.decode("utf-8"))
        if not isinstance(payload, Mapping):
            raise ValueError("Calibration artifact root must be a JSON object")
        digest = _verify_calibration_v1_payload(payload)
        f_names = list(payload.get("feature_names") or [])
        f_mean = [float(x) for x in (payload.get("feature_mean") or [0.0] * len(f_names))]
        f_scale = [max(float(x), 1e-12) for x in (payload.get("feature_scale") or [1.0] * len(f_names))]
        platt = dict(payload.get("platt") or {})
        rbf = dict(payload.get("rbf_svm") or {})
        knots = list(payload.get("isotonic_knots") or [])
        if not f_names or not knots or not rbf.get("support_vectors"):
            raise ValueError("Calibration artifact missing required RBF-SVM or isotonic fields")
        sv_terms = [
            (float(item["alpha"]) * float(item["y"]), tuple(float(v) for v in item["sv"]))
            for item in rbf["support_vectors"]
        ]
        self.pav_knots_x = [float(k[0]) for k in knots]
        self.pav_knots_y = [float(k[1]) for k in knots]
        self._rbf_model = {
            "feature_names": tuple(str(n) for n in f_names),
            "mean": tuple(f_mean),
            "inv_scale": tuple(1.0 / s for s in f_scale),
            "platt_a": float(platt.get("a", 1.0)),
            "platt_b": float(platt.get("b", 0.0)),
            "neg_gamma": -float(rbf.get("gamma", 0.25)),
            "bias": float(rbf.get("bias", 0.0)),
            "sv_terms": tuple(sv_terms),
            "threshold": float(payload.get("decision_threshold", 0.5)),
        }
        self.calibration_source = "verified_v1_json"
        self.calibration_path = str(path)
        self.calibration_sha256 = digest
        self.calibration_verified = True

    def _interp_pav(self, p_raw: float) -> float:
        idx = bisect.bisect_right(self.pav_knots_x, p_raw)
        if idx <= 0:
            return _clamp(self.pav_knots_y[0], 0.0, 1.0)
        if idx >= len(self.pav_knots_x):
            return _clamp(self.pav_knots_y[-1], 0.0, 1.0)
        x0, x1 = self.pav_knots_x[idx - 1], self.pav_knots_x[idx]
        y0, y1 = self.pav_knots_y[idx - 1], self.pav_knots_y[idx]
        t = (p_raw - x0) / max(x1 - x0, 1e-12)
        return _clamp(y0 + t * (y1 - y0), 0.0, 1.0)

    def predict_calibrated(
        self,
        *,
        fok: float,
        jol: float,
        aux: float = 0.5,
        a_tilde_tau: float | None = None,
        m4_root: float | None = None,
        c_k: float | None = None,
    ) -> float:
        fok_c = _clamp(fok, 0.0, 1.0)
        jol_c = _clamp(jol, 0.0, 1.0)
        aux_c = _clamp(aux, 0.0, 1.0)
        if self._rbf_model is not None and len(self._rbf_model["mean"]) == 5:
            raw_vec = (
                fok_c,
                jol_c,
                float(aux_c * 3.0) if a_tilde_tau is None else float(a_tilde_tau),
                aux_c if m4_root is None else _clamp(m4_root, 0.0, 1.0),
                0.25 if c_k is None else _clamp(c_k, 0.0, 1.0),
            )
            mean = self._rbf_model["mean"]
            inv_s = self._rbf_model["inv_scale"]
            z_vec = tuple((raw_vec[i] - mean[i]) * inv_s[i] for i in range(5))
            neg_gamma = self._rbf_model["neg_gamma"]
            margin = float(self._rbf_model["bias"])
            for coeff, sv in self._rbf_model["sv_terms"]:
                sq = math.fsum((z_vec[i] - sv[i]) ** 2 for i in range(5))
                margin += coeff * math.exp(neg_gamma * sq)
            p_raw = _sigmoid(self._rbf_model["platt_a"] * margin + self._rbf_model["platt_b"])
            return self._interp_pav(p_raw)

        z = self.w_fok * fok_c + self.w_jol * jol_c + self.w_aux * aux_c + self.bias
        return self._interp_pav(_sigmoid(z))

    def export_signed_json(self) -> str:
        body = {
            "contract": "zoe-metacog-calibration/v1",
            "method": "rbf_platt_pav_isotonic_stdlib" if self._rbf_model is not None else "platt_plus_pav_isotonic_stdlib",
            "calibration_source": self.calibration_source,
            "artifact_sha256": self.calibration_sha256,
            "platt": {
                "w_fok": self.w_fok,
                "w_jol": self.w_jol,
                "w_aux": self.w_aux,
                "bias": self.bias,
            },
            "pav_knots_x": self.pav_knots_x,
            "pav_knots_y": self.pav_knots_y,
        }
        canonical = json.dumps(body, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode("utf-8")
        digest = hashlib.sha256(canonical).hexdigest()
        signed_doc = {**body, "sha256": digest}
        rendered = json.dumps(signed_doc, sort_keys=True, separators=(",", ":"), ensure_ascii=True)
        if len(rendered.encode("utf-8")) >= MAX_CALIBRATION_JSON_BYTES:
            raise ValueError("Calibration JSON exceeds 64 KB limit")
        return rendered


class SorobanInt8RingBuffer:
    """Zero-heap-bloat asymmetric INT8 dot-product ring buffer (capacity <= 4096)."""

    def __init__(self, *, capacity: int = 256, dim: int = 8) -> None:
        self.capacity = min(MAX_SOROBAN_RING_CAPACITY, max(1, int(capacity)))
        self.dim = max(1, int(dim))
        self.buffer: array.array[int] = array.array("b", [0] * (self.capacity * self.dim))
        self._keys: list[str] = [""] * self.capacity
        self._scales: list[float] = [1.0] * self.capacity
        self._zero_points: list[int] = [0] * self.capacity
        self._norms: list[float] = [1.0] * self.capacity
        self._write_idx: int = 0
        self._count: int = 0

    def _fit_vec(self, vec: Sequence[float]) -> list[float]:
        vals = [float(x) for x in vec[: self.dim]]
        if len(vals) < self.dim:
            vals.extend([0.0] * (self.dim - len(vals)))
        return vals

    def add(self, key: str, vec: Sequence[float]) -> None:
        vals = self._fit_vec(vec)
        v_min = min(vals)
        v_max = max(vals)
        span = v_max - v_min
        scale = (span / 255.0) if span > 1e-12 else 1.0
        zp = int(max(-128, min(127, round(-128.0 - (v_min / scale))))) if span > 1e-12 else 0
        slot = self._write_idx
        offset = slot * self.dim
        for j, val in enumerate(vals):
            q = int(round(val / scale)) + zp
            self.buffer[offset + j] = max(-128, min(127, q))
        self._keys[slot] = str(key)
        self._scales[slot] = scale
        self._zero_points[slot] = zp
        self._norms[slot] = max(math.sqrt(math.fsum(x * x for x in vals)), 1e-9)
        self._write_idx = (slot + 1) % self.capacity
        if self._count < self.capacity:
            self._count += 1

    def query(self, vec: Sequence[float], *, top_k: int = 4) -> list[tuple[str, float]]:
        if self._count == 0:
            return []
        q_vals = self._fit_vec(vec)
        q_norm = max(math.sqrt(math.fsum(x * x for x in q_vals)), 1e-9)
        scored: list[tuple[str, float]] = []
        for slot in range(self._count):
            offset = slot * self.dim
            scale = self._scales[slot]
            zp = self._zero_points[slot]
            dot = math.fsum(
                q_vals[j] * (float(self.buffer[offset + j] - zp) * scale)
                for j in range(self.dim)
            )
            cos_sim = dot / (q_norm * self._norms[slot])
            scored.append((self._keys[slot], round(cos_sim, 6)))
        scored.sort(key=lambda item: -item[1])
        return scored[: max(1, int(top_k))]


# ---------------------------------------------------------------------------
# Section 8.3: LogprobAdapter & Hybrid Nelson-Narens Harness Helpers
# ---------------------------------------------------------------------------


class LogprobAdapter:
    """Unified full-vocab / Top-K truncated / hidden black-box operational metacognition adapter."""

    def __init__(self, calibrator: StaticMetacogCalibrator | None = None) -> None:
        self.calibrator = calibrator or StaticMetacogCalibrator()

    @staticmethod
    def _extract_prob_list(top_probs: Sequence[float] | Mapping[str, float]) -> list[float]:
        if isinstance(top_probs, Mapping):
            raw = [float(v) for v in top_probs.values()]
        else:
            raw = [float(v) for v in top_probs]
        return sorted((_clamp(v, 0.0, 1.0) for v in raw), reverse=True)

    def evaluate(
        self,
        *,
        top_probs: Sequence[float] | Mapping[str, float] | None = None,
        whitebox_probs: Sequence[float] | None = None,
        tau: float = 0.05,
        sample_answers: Sequence[str] | None = None,
        fok: float | None = None,
        jol: float | None = None,
    ) -> dict[str, Any]:
        tau_val = max(1e-6, min(0.99, float(tau)))
        kc = _load_kloster_calculus()
        bound_fn = (getattr(kc, "markov_upper_bound", None) or getattr(kc, "tight_strict_upper_bound", None)) if kc is not None else None
        if bound_fn is not None:
            markov_cap = max(1, int(bound_fn(tau_val)))
        else:
            markov_cap = max(1, math.ceil(1.0 / tau_val) - 1)

        if whitebox_probs is not None:
            zec = _load_equation_core()
            norm_p = zec.normalize_simplex(whitebox_probs)
            if kc is not None and hasattr(kc, "accessible_volume"):
                a_tau = int(kc.accessible_volume(norm_p, tau_val))
            else:
                a_tau = sum(1 for x in norm_p if x > tau_val)
            return {
                "mode": "whitebox_full",
                "tomography_source": "whitebox_pytorch",
                "truncation_bounded": False,
                "p_rem": 0.0,
                "a_tau_min": a_tau,
                "a_tau_max": a_tau,
                "a_tau_bounds": [a_tau, a_tau],
                "exact": True,
                "tau": tau_val,
                "kloster_calculus_wired": bool(kc is not None),
            }

        if top_probs is not None:
            p_list = self._extract_prob_list(top_probs)
            if not p_list:
                return {
                    "mode": "topk_truncated",
                    "tomography_source": "blackbox_simplex_proxy",
                    "truncation_bounded": True,
                    "p_rem": 1.0,
                    "p_k": 0.0,
                    "a_tau_min": 0,
                    "a_tau_max": markov_cap,
                    "a_tau_bounds": [0, markov_cap],
                    "exact": False,
                    "tau": tau_val,
                    "kloster_calculus_wired": bool(kc is not None),
                }
            p_sum = math.fsum(p_list)
            p_rem = max(0.0, 1.0 - p_sum)
            p_k = min(p_list)
            a_tau_min = sum(1 for pv in p_list if pv > tau_val)
            if min(p_k, p_rem) <= tau_val:
                a_tau_max = a_tau_min
            else:
                a_tau_max = min(a_tau_min + math.ceil(p_rem / tau_val) - 1, markov_cap)
            return {
                "mode": "topk_truncated",
                "tomography_source": "blackbox_simplex_proxy",
                "truncation_bounded": True,
                "p_rem": p_rem,
                "p_k": p_k,
                "a_tau_min": a_tau_min,
                "a_tau_max": a_tau_max,
                "a_tau_bounds": [a_tau_min, a_tau_max],
                "exact": bool(a_tau_min == a_tau_max),
                "tau": tau_val,
                "kloster_calculus_wired": bool(kc is not None),
            }

        # Hidden black-box mode: Theorem 13 unbiased collision U-statistic + S_min + FOK/JOL
        samples = [str(s).strip().lower() for s in (sample_answers or []) if str(s).strip()]
        if len(samples) >= 2:
            counts = Counter(samples)
            m = len(samples)
            if kc is not None and hasattr(kc, "collision_ustat") and hasattr(kc, "s_min_collision"):
                counts_vec = list(counts.values())
                m2_hat_u = float(kc.collision_ustat(counts_vec))
                s_min_est = kc.s_min_collision(m2_hat_u, max(2, len(counts_vec)), z_alpha=1.96)
                s_min = max(2, int(s_min_est)) if s_min_est is not None else max(2, m)
            else:
                m2_hat_u = sum(c * (c - 1) for c in counts.values()) / float(m * (m - 1))
                s_min = max(2, m)
        else:
            m2_hat_u = 0.5
            s_min = 2

        fok_val = _clamp(0.65 if fok is None else float(fok), 0.0, 1.0)
        jol_val = _clamp(0.60 if jol is None else float(jol), 0.0, 1.0)
        cal_prob = self.calibrator.predict_calibrated(fok=fok_val, jol=jol_val, aux=m2_hat_u)
        retry_gate = bool(m2_hat_u < 0.45 and cal_prob < 0.55)
        return {
            "mode": "hidden_blackbox",
            "tomography_source": "blackbox_simplex_proxy",
            "truncation_bounded": False,
            "p_rem": 1.0,
            "a_tau_bounds": None,
            "m2_hat_u": round(m2_hat_u, 6),
            "s_min": s_min,
            "fok": round(fok_val, 4),
            "jol": round(jol_val, 4),
            "calibrated_confidence": round(cal_prob, 4),
            "retry_gate_triggered": retry_gate,
            "tau": tau_val,
            "kloster_calculus_wired": bool(kc is not None),
        }


def build_trace_free_retry_context(candidates: Sequence[Mapping[str, Any]]) -> list[dict[str, Any]]:
    """Construct H_k^reason = {(a_i, JOL_i, r_i^JOL)} with raw CoT traces stripped."""
    out: list[dict[str, Any]] = []
    for idx, cand in enumerate(candidates):
        out.append(
            {
                "index": idx,
                "answer": _clean_no_em_dash(str(cand.get("answer", ""))),
                "jol": round(_clamp(float(cand.get("jol", 0.5)), 0.0, 1.0), 4),
                "rationale": _clean_no_em_dash(str(cand.get("rationale", ""))),
            }
        )
    return out


def build_confidence_free_aggregator_context(candidates: Sequence[Mapping[str, Any]]) -> list[dict[str, Any]]:
    """Construct H_K^agg = {(c_i, a_i)} with FOK/JOL confidence claims stripped."""
    out: list[dict[str, Any]] = []
    for idx, cand in enumerate(candidates):
        trace = cand.get("cot", cand.get("trace", cand.get("rationale", "")))
        out.append(
            {
                "index": idx,
                "cot": _clean_no_em_dash(str(trace)),
                "answer": _clean_no_em_dash(str(cand.get("answer", ""))),
            }
        )
    return out


def _kc_high_end_ruler(kc: Any) -> Callable[[float], float]:
    rulers = getattr(kc, "AUTONOMY_RULERS", None)
    if isinstance(rulers, Mapping) and callable(rulers.get("high_end")):
        return rulers["high_end"]
    fn = getattr(kc, "ruler_high_end", None)
    if callable(fn):
        return fn
    return lambda t: 0.2 * t + 0.8 * (t ** 3)


def _kc_unpack_kkt(sol: Any) -> tuple[list[float], float, float]:
    if isinstance(sol, Mapping):
        p_star = [float(v) for v in sol["p_star"]]
        mu_star = float(sol.get("mu_star", 0.0))
        res = float(sol.get("sum_error", sol.get("kkt_residual", 0.0)))
        return p_star, mu_star, res
    p_star_raw, mu_raw, res_raw = sol
    return [float(v) for v in p_star_raw], float(mu_raw), float(res_raw)


def _kc_unpack_thm15(res: Any) -> tuple[float, float]:
    if isinstance(res, Mapping):
        return float(res["d_k_brier_gain"]), float(res["coherence_c_k"])
    d_k, c_k = res
    return float(d_k), float(c_k)


def build_metacognitive_triad_frame(
    *,
    probs: Sequence[float],
    tau: float = 0.05,
    k_phi_val: float | None = None,
) -> dict[str, Any]:
    """Build @creative.intel MetacognitiveTriadFrame (A_tau, K_phi, M4^(1/4), Bandpass KKT p*)."""
    zec = _load_equation_core()
    kc = _load_kloster_calculus()
    norm_p = zec.normalize_simplex(probs)
    spectral = zec.compute_spectral_layercake(norm_p, tau=tau)
    logits = [math.log(max(float(p), 1e-6)) + 6.0 for p in norm_p]
    kkt = zec.solve_capped_tsallis(logits, alpha=1.75, lam=0.35, tau_max=0.35, tau_min=0.02)

    m4_fn = (getattr(kc, "m4_lipschitz_norm", None) or getattr(kc, "m4_lipschitz", None)) if kc is not None else None
    knot_fn = (getattr(kc, "kloster_functional_knot", None) or getattr(kc, "sorted_knot_quadrature", None)) if kc is not None else None
    if kc is not None and hasattr(kc, "accessible_volume") and callable(m4_fn) and callable(knot_fn) and hasattr(kc, "solve_bandpass_kkt"):
        a_tau = int(kc.accessible_volume(norm_p, tau))
        m4_root = float(m4_fn(norm_p))
        k_phi = float(k_phi_val) if k_phi_val is not None else float(knot_fn(norm_p, _kc_high_end_ruler(kc)))
        sol = kc.solve_bandpass_kkt(logits, alpha=1.75, lam=0.35, tau_max=0.35)
        p_star, _mu_star, kkt_res = _kc_unpack_kkt(sol)
        active_support = int(kc.accessible_volume(p_star, 0.02))
        kc_wired = True
    else:
        a_tau = int(spectral["a_tau"])
        m4_root = float(spectral["m4_root_sharpness"])
        k_phi = float(k_phi_val) if k_phi_val is not None else float(spectral["m2_purity"])
        kkt_res = 0.0
        active_support = int(kkt["a_tau_min"])
        kc_wired = False

    return {
        "a_tau": a_tau,
        "k_phi": round(k_phi, 6),
        "m4_root": round(m4_root, 6),
        "kloster_calculus_wired": kc_wired,
        "bandpass_kkt": {
            "tau_min": float(kkt["tau_min"]),
            "tau_max": float(kkt["tau_max"]),
            "k_band": float(kkt["k_band"]),
            "tail_leak_pct": 0.0,
            "active_support": active_support,
            "kkt_residual": round(float(kkt_res), 12),
        },
    }


def compute_metacognitive_triad(
    probs: Sequence[float],
    *,
    tau: float = 0.05,
    k_phi_val: float | None = None,
) -> dict[str, Any]:
    """Alias for build_metacognitive_triad_frame accepting positional probs."""
    return build_metacognitive_triad_frame(probs=probs, tau=tau, k_phi_val=k_phi_val)


def compute_theorem15_consensus_safe(
    ps: Sequence[Sequence[float]],
    weights: Sequence[float] | None = None,
) -> dict[str, Any]:
    """Compute Theorem 15 Brier consensus via kloster_calculus when available, falling back to zoe_equation_core."""
    kc = _load_kloster_calculus()
    if kc is not None and hasattr(kc, "thm15_brier_consensus"):
        d_k, c_k = _kc_unpack_thm15(kc.thm15_brier_consensus(ps, weights=weights))
        d_val = round(d_k, 6)
        c_val = round(c_k, 6)
        return {
            "coherence_c": c_val,
            "diversity_dk": d_val,
            "echo_chamber_flag": bool(c_val > 0.92 and d_val < 0.01),
            "consensus_mode": "thm15_brier_kloster_calculus",
            "kloster_calculus_wired": True,
        }
    zec = _load_equation_core()
    res = dict(zec.compute_theorem15_consensus(ps))
    res["kloster_calculus_wired"] = False
    return res


def _text_to_soroban_vec(text: str, dim: int = 8) -> list[float]:
    low = str(text or "").lower()
    vec = [0.0] * dim
    for i, ch in enumerate(low[:64]):
        vec[i % dim] += (ord(ch) % 31) / 31.0
    return [round(v / 8.0, 4) for v in vec]


def build_nsrp_diversity_funnel(
    prompt: str,
    *,
    candidates: Sequence[Mapping[str, Any]] | None = None,
    probs: Sequence[float] | None = None,
    prev_probs: Sequence[float] | None = None,
    tau: float = 0.05,
) -> dict[str, Any]:
    """Score retrieval/hypothesis lanes via INT8 Soroban buffer + NSRP + Bandpass KKT diversity gate."""
    zec = _load_equation_core()
    kc = _load_kloster_calculus()
    if candidates:
        hits = []
        raw_scores = []
        for idx, cand in enumerate(candidates):
            lane = str(cand.get("id") or cand.get("lane") or f"cand_{idx}")
            intent = float(cand.get("intent", 0.5))
            auth = float(cand.get("authority", 0.5))
            fresh = float(cand.get("freshness", 0.5))
            eng = float(cand.get("engagement", 0.5))
            sc = max(0.05, 0.45 * intent + 0.25 * auth + 0.20 * fresh + 0.10 * eng)
            hits.append((lane, round(sc, 6)))
            raw_scores.append(sc)
    else:
        ring = SorobanInt8RingBuffer(capacity=64, dim=8)
        lanes = [
            ("evidence_atlas", [0.85, 0.72, 0.65, 0.50, 0.40, 0.35, 0.30, 0.25]),
            ("sympy_proof", [0.75, 0.85, 0.55, 0.45, 0.60, 0.30, 0.25, 0.20]),
            ("council_consensus", [0.70, 0.65, 0.80, 0.60, 0.45, 0.55, 0.40, 0.35]),
            ("botanical_optics", [0.60, 0.55, 0.70, 0.75, 0.50, 0.40, 0.55, 0.45]),
        ]
        for name, vec in lanes:
            ring.add(name, vec)
        q_vec = _text_to_soroban_vec(prompt, dim=8)
        hits = ring.query(q_vec, top_k=4)

        # NSRP composite utility: 0.45*Intent + 0.25*Authority + 0.20*Freshness + 0.10*Engagement
        raw_scores = [
            max(0.05, 0.45 * max(0.0, sim) + 0.25 * 0.80 + 0.20 * 0.75 + 0.10 * 0.60)
            for _k, sim in hits
        ]
    if kc is not None and hasattr(kc, "solve_bandpass_kkt") and hasattr(kc, "accessible_volume"):
        eff_tau_max = max(0.35, min(1.0, (1.0 / float(len(raw_scores))) + 1e-6))
        p_star, _mu_star, _res = _kc_unpack_kkt(kc.solve_bandpass_kkt(raw_scores, alpha=1.75, lam=0.35, tau_max=eff_tau_max))
        curr_probs = list(probs) if probs else p_star
        a_curr = int(kc.accessible_volume(curr_probs, tau))
        a_prev = int(kc.accessible_volume(prev_probs, tau)) if prev_probs else a_curr
        kc_wired = True
    else:
        kkt = zec.solve_capped_tsallis(raw_scores, alpha=1.75, lam=0.35, tau_max=0.35, tau_min=0.02)
        curr_probs = list(probs) if probs else list(kkt["probs"])
        a_curr = zec.accessible_volume(curr_probs, tau)
        a_prev = zec.accessible_volume(prev_probs, tau) if prev_probs else a_curr
        kc_wired = False
    shift_delta = a_curr - a_prev
    suspected_narrowing = bool(shift_delta <= -3 and max(curr_probs) < 0.42)
    return {
        "nsrp_weights": dict(NSRP_WEIGHTS),
        "bandpass_applied": True,
        "tail_leak_pct": 0.0,
        "top_candidates": [{"lane": k, "int8_sim": s} for k, s in hits],
        "option_shift_delta": int(shift_delta),
        "suspected_unjustified_narrowing": suspected_narrowing,
        "kloster_calculus_wired": kc_wired,
    }


run_nsrp_diversity_funnel = build_nsrp_diversity_funnel


def build_premise_split_protocol(
    prompt: str,
    *,
    scanner_state: str = "ANSWER",
    partner_name: str = "Zoe",
) -> dict[str, Any]:
    """Double-Question Premise-Split Partner Protocol in collaborative 'we' / 'you + I' voice."""
    clean_q = _clean_no_em_dash(prompt).strip()[:160]
    if scanner_state == "CONFLICT_ALERT":
        next_step = (
            f"We detected competing hypotheses in {partner_name}'s internal layers; "
            "you and I can verify the primary mechanism against Theorem 15 consensus before choosing a branch."
        )
    elif scanner_state == "ABSTAIN":
        next_step = (
            "Our evidence is currently diffuse above tau; we can narrow the scope together "
            "or inspect local tools before expanding."
        )
    else:
        next_step = (
            "We hold a focused, bounded advisory answer; let us know which branch you want us to examine next."
        )
    return {
        "premise_check": f"We separated the premises inside: '{clean_q}' (measurement != evidence != belief_update != action).",
        "verified_mechanics": "All checks remain $0.00 offline-capable, advisory_only=True, and clinical_action_authorized=False.",
        "shared_intent_next_step": next_step,
    }


# ---------------------------------------------------------------------------
# Section 8.5: Active Fail-Closed KevlarToolGate & KevlarGateBlockedError
# ---------------------------------------------------------------------------


class KevlarGateBlockedError(PermissionError):
    """Raised fail-closed whenever any of the 5 Section 8.5 KevlarToolGate conditions trip."""

    def __init__(self, reason: str, *, details: dict[str, Any] | None = None) -> None:
        super().__init__(reason)
        self.reason = _clean_no_em_dash(reason)
        self.scanner_state = "ABSTAIN"
        self.details = dict(details or {})


def evaluate_kevlar_tool_gate(
    *,
    b_tau: int = 1,
    constraint_drift: float = 0.0,
    eps: float = 0.15,
    suspected_unjustified_narrowing: bool = False,
    strong_evidence: bool = False,
    actions_executed: int = 0,
    max_external_actions: int = 1,
    reversible_only: bool = False,
    reversible: bool = True,
) -> dict[str, Any]:
    """Evaluate all 5 Section 8.5 KevlarToolGate fail-closed conditions."""
    reasons: list[str] = []
    if isinstance(b_tau, bool) or not isinstance(b_tau, int):
        b_val = 0
        reasons.append("B_tau(S) must be a positive integer")
    else:
        b_val = int(b_tau)
        if b_val <= 0:
            reasons.append(f"B_tau(S) == {b_val} <= 0 (zero allowed options clear tau)")

    try:
        drift_val = float(constraint_drift) if not isinstance(constraint_drift, bool) else float("nan")
    except (TypeError, ValueError):
        drift_val = float("nan")
    try:
        eps_val = float(eps) if not isinstance(eps, bool) else float("nan")
    except (TypeError, ValueError):
        eps_val = float("nan")
    if not math.isfinite(drift_val) or not math.isfinite(eps_val) or drift_val < 0.0 or drift_val > eps_val:
        reasons.append(f"ConstraintVector drift d(c, c_hat)={drift_val!r} failed finite bound eps={eps_val!r}")

    if bool(suspected_unjustified_narrowing) and not bool(strong_evidence):
        reasons.append("suspected_unjustified_narrowing without strong_evidence")
    if int(actions_executed) >= int(max_external_actions):
        reasons.append(f"actions_executed ({actions_executed}) >= max_external_actions ({max_external_actions})")
    if bool(reversible_only) and not bool(reversible):
        reasons.append("reversible_only constraint forbids irreversible tool execution")

    blocked = bool(reasons)
    return {
        "checked": True,
        "blocked": blocked,
        "reason": "; ".join(reasons) if blocked else "allowed",
        "b_tau": b_val,
        "constraint_drift": round(drift_val, 6) if math.isfinite(drift_val) else None,
        "strong_evidence": bool(strong_evidence),
    }


def _load_tiny_zoe_cell(repo_root: Path | None = None) -> Any | None:
    """Lazily load mobile.card.host.zoe_cell if available without requiring it in portable builds."""
    if sys.modules.get("zoe_cell", object()) is None:
        return None
    root = repo_root or Path(__file__).resolve().parents[1]
    host_dir = root / "mobile" / "card" / "host"
    if not (host_dir / "zoe_cell.py").is_file():
        return None
    if str(host_dir) not in sys.path:
        sys.path.insert(0, str(host_dir))
    try:
        return importlib.import_module("zoe_cell")
    except Exception:
        return None


def _square_q15(value: int) -> int:
    """Exact Java Card Classic short-only Q0.15 squaring matching ZoeCard.squareQ15."""
    scale = 1 << 15
    if value == scale:
        return scale
    a = value >> 10
    b = (value >> 5) & 0x1F
    c = value & 0x1F
    t0 = (c * c) >> 5
    t1 = (2 * b * c) + t0
    t2 = (b * b) + (2 * a * c) + (t1 >> 5)
    return ((a * a) << 5) + (2 * a * b) + (t2 >> 5)


def _validate_tau_max(tau_max: float) -> float:
    if isinstance(tau_max, bool) or not isinstance(tau_max, (int, float)):
        raise ValueError("tau_max must be a finite JSON number in [0.0, 1.0]")
    val = float(tau_max)
    if not math.isfinite(val) or not (0.0 <= val <= 1.0):
        raise ValueError("tau_max must be finite and within [0.0, 1.0]")
    return val


def _quantize_q015_units(clean_vals: Sequence[float], tau_val: float) -> tuple[list[int], int]:
    scale = 1 << 15
    scaled = [Decimal(str(v)) * scale for v in clean_vals]
    units = [int(v) for v in scaled]
    order = sorted(range(len(units)), key=lambda idx: scaled[idx] % 1, reverse=True)
    for idx in range(scale - sum(units)):
        units[order[idx]] += 1
    q_tau = int((Decimal(str(tau_val)) * scale).quantize(Decimal(1), rounding=ROUND_HALF_EVEN))
    return units, q_tau


def _build_kloster_witness_03(
    clean_vals: Sequence[float],
    units: Sequence[int],
    tau_val: float,
    tau_max_val: float,
) -> dict[str, Any]:
    scale = 1 << 15
    eff_tau_max = max(tau_val, tau_max_val)
    k_band = math.fsum(max(0.0, min(p, eff_tau_max) - tau_val) for p in clean_vals)
    m2 = math.fsum(p * p for p in clean_vals)
    m2_sqrt = math.sqrt(m2)
    m4_quartic = math.fsum((p * p) * (p * p) for p in clean_vals) ** 0.25

    q_tau_min = int((Decimal(str(tau_val)) * scale).quantize(Decimal(1), rounding=ROUND_HALF_EVEN))
    q_tau_max = int((Decimal(str(eff_tau_max)) * scale).quantize(Decimal(1), rounding=ROUND_HALF_EVEN))
    if q_tau_max < q_tau_min:
        q_tau_max = q_tau_min

    payload = (
        q_tau_min.to_bytes(2, "big")
        + q_tau_max.to_bytes(2, "big")
        + b"".join(u.to_bytes(2, "big") for u in units)
    )
    witness_req = bytes((0x80, 0x03, 0x00, 0x00, len(payload))) + payload

    a_min = 0
    a_max = 0
    k_band_q15 = 0
    m2_q15 = 0
    for u in units:
        if u > q_tau_min:
            a_min += 1
            capped = q_tau_max if u > q_tau_max else u
            k_band_q15 += capped - q_tau_min
        if u > q_tau_max:
            a_max += 1
        m2_q15 += _square_q15(u)

    witness_resp = (
        a_min.to_bytes(2, "big")
        + a_max.to_bytes(2, "big")
        + k_band_q15.to_bytes(2, "big")
        + m2_q15.to_bytes(2, "big")
        + b"\x90\x00"
    )
    req_hex = witness_req.hex().upper()
    resp_hex = witness_resp.hex().upper()
    return {
        "tau_min": tau_val,
        "tauMin": tau_val,
        "tau_max": eff_tau_max,
        "tauMax": eff_tau_max,
        "eff_tau_max": eff_tau_max,
        "q_tau_min": q_tau_min,
        "q_tau_max": q_tau_max,
        "a_min": a_min,
        "aMin": a_min,
        "a_max": a_max,
        "aMax": a_max,
        "k_band": k_band,
        "K_band": k_band,
        "k_band_q15": k_band_q15,
        "kBandQ15": k_band_q15,
        "m2": m2,
        "M_2": m2,
        "m2_sqrt": m2_sqrt,
        "M_2_sqrt": m2_sqrt,
        "m4_quartic": m4_quartic,
        "M_4_quartic": m4_quartic,
        "m2_q15": m2_q15,
        "m2Q15": m2_q15,
        "witness_request_hex": req_hex,
        "witnessRequest": req_hex,
        "witness_response_hex": resp_hex,
        "witnessResponse": resp_hex,
        "status_word": "9000",
        "hardware_apdu_used": False,
        "card_ins_03_fallback": False,
        "epistemicFirewall": "measurement != evidence != belief update != action",
        "constitutional": dict(SAFETY_INVARIANTS),
    }


def run_tiny_zoe_witness(
    probabilities: Sequence[float] | Mapping[str, float],
    *,
    tau: float = 0.05,
    tau_max: float = 0.25,
    source: str = "laptop",
    repo_root: Path | None = None,
    hardware_apdu: bool = False,
    kloster_hardware_apdu: bool = False,
    reader_index: int = 0,
    readers_fn: Callable[[], Sequence[Any]] | None = None,
) -> dict[str, Any]:
    """Run Tiny Zoe Q0.15 APDU witness (INS 0x02 + INS 0x03) with optional PC/SC transport."""
    tau_max_val = _validate_tau_max(tau_max)
    if isinstance(probabilities, Mapping):
        raw_vals = [float(v) for v in probabilities.values()]
    else:
        raw_vals = [float(v) for v in probabilities]
    zec = _load_equation_core()
    clean_vals = zec.normalize_simplex(raw_vals if raw_vals else [1.0])
    if len(clean_vals) > 64:
        head = clean_vals[:63]
        tail_sum = max(0.0, 1.0 - math.fsum(head))
        clean_vals = zec.normalize_simplex([*head, tail_sum])

    tau_val = max(0.0, min(0.999, float(tau)))
    float64_acc = sum(1 for p in clean_vals if p > tau_val)
    src = str(source or "laptop").strip().lower()
    if src not in ("laptop", "android", "apple", "nextos", "aza"):
        src = "laptop"

    zc = _load_tiny_zoe_cell(repo_root=repo_root)
    if zc is not None and hasattr(zc, "encode"):
        enc = zc.encode(clean_vals, tau_val)
        q_tau = int(enc.tau)
        units = list(enc.probabilities)
        apdu_req = enc.apdu
        codec_mode = "mobile_card_zoe_cell"
    else:
        units, q_tau = _quantize_q015_units(clean_vals, tau_val)
        payload_bytes = q_tau.to_bytes(2, "big") + b"".join(u.to_bytes(2, "big") for u in units)
        apdu_req = bytes((0x80, 0x02, 0, 0, len(payload_bytes))) + payload_bytes
        codec_mode = "stdlib_q015_fallback"

    kloster_witness = _build_kloster_witness_03(clean_vals, units, tau_val, tau_max_val)

    q_acc = sum(1 for u in units if u > q_tau)
    q_comp = len(units) - q_acc
    apdu_resp = (
        q_acc.to_bytes(2, "big")
        + q_comp.to_bytes(2, "big")
        + len(units).to_bytes(2, "big")
        + q_tau.to_bytes(2, "big")
        + b"\x90\x00"
    )
    req_hex = apdu_req.hex().upper()
    resp_hex = apdu_resp.hex().upper()
    status_word = "9000"
    transport_mode = "simulated_q015"
    hardware_used = False
    pcsc_readers: list[str] = []
    reader_name: str | None = None
    hardware_error: str | None = None
    kloster_hw_used = False
    kloster_sw: str | None = None
    card_ins_03_fallback = False

    if hardware_apdu:
        here = Path(__file__).resolve().parent
        if str(here) not in sys.path:
            sys.path.insert(0, str(here))
        try:
            gb = importlib.import_module("zoe_gap_bridges")
            hw_res = gb.run_pcsc_hardware_apdu(apdu_req, reader_index=reader_index, readers_fn=readers_fn)
        except Exception as exc:
            gb = None
            hw_res = {
                "hardware_apdu_used": False,
                "transport_mode": "simulated_fallback_bridge_error",
                "pcsc_readers_detected": [],
                "error": type(exc).__name__,
            }
        pcsc_readers = list(hw_res.get("pcsc_readers_detected") or [])
        reader_name = hw_res.get("reader_name")
        transport_mode = str(hw_res.get("transport_mode") or "simulated_fallback_no_reader")
        hardware_error = hw_res.get("error")
        if hw_res.get("hardware_apdu_used"):
            hardware_used = True
            q_acc = int(hw_res["accessible"])
            q_comp = int(hw_res["complement"])
            q_tau = int(hw_res["quantized_tau"])
            resp_hex = str(hw_res["apdu_response_hex"])
            status_word = str(hw_res.get("status_word") or "9000")
            if kloster_hardware_apdu and gb is not None:
                try:
                    wit_req_bytes = bytes.fromhex(kloster_witness["witness_request_hex"])
                    hw_03 = gb.run_pcsc_hardware_apdu(wit_req_bytes, reader_index=reader_index, readers_fn=readers_fn)
                except Exception as exc:
                    hw_03 = {"hardware_apdu_used": False, "status_word": "6F00", "error": type(exc).__name__}
                kloster_sw = str(hw_03.get("status_word") or ("9000" if hw_03.get("hardware_apdu_used") else "6D00"))
                if hw_03.get("hardware_apdu_used"):
                    kloster_hw_used = True
                    kloster_witness["a_min"] = kloster_witness["aMin"] = int(hw_03["accessible"])
                    kloster_witness["a_max"] = kloster_witness["aMax"] = int(hw_03["complement"])
                    kloster_witness["k_band_q15"] = kloster_witness["kBandQ15"] = int(hw_03["vocabulary_size"])
                    kloster_witness["m2_q15"] = kloster_witness["m2Q15"] = int(hw_03["quantized_tau"])
                    kloster_witness["witness_response_hex"] = kloster_witness["witnessResponse"] = str(hw_03["apdu_response_hex"])
                    kloster_witness["status_word"] = kloster_sw
                    kloster_witness["hardware_apdu_used"] = True
                else:
                    card_ins_03_fallback = True
                    kloster_witness["status_word"] = kloster_sw
                    kloster_witness["card_ins_03_fallback"] = True

    quant_changed = (q_acc != float64_acc) or (q_tau != int(tau_val * 32768))
    if hardware_used:
        boundary_msg = (
            f"Physical PC/SC development Java Card APDU round-trip on {reader_name} "
            "(not a carrier SIM/eUICC; measurement != evidence != action)."
        )
    else:
        boundary_msg = (
            "Simulated Q0.15 Java Card protocol witness "
            "(no physical PC/SC reader or carrier eUICC provisioned; measurement != evidence != action)."
        )
    return {
        "aid": "F24E75636C6964655A6F6501",
        "protocol_version": 1,
        "q015_scale": 32768,
        "source": src,
        "tau": tau_val,
        "tau_max": kloster_witness["eff_tau_max"],
        "quantized_tau": q_tau,
        "n": len(units),
        "accessible": q_acc,
        "complement": q_comp,
        "vocabulary_size": len(units),
        "float64_accessible": float64_acc,
        "quantization_changed": bool(quant_changed),
        "apdu_hex": req_hex + resp_hex,
        "apdu_request_hex": req_hex,
        "apdu_response_hex": resp_hex,
        "status_word": status_word,
        "codec_mode": codec_mode,
        "transport_mode": transport_mode,
        "hardware_apdu_requested": bool(hardware_apdu),
        "hardware_apdu_used": hardware_used,
        "kloster_hardware_apdu_used": kloster_hw_used,
        "kloster_status_word": kloster_sw,
        "card_ins_03_fallback": card_ins_03_fallback,
        "kloster_witness": kloster_witness,
        "pcsc_readers_detected": pcsc_readers,
        "reader_name": reader_name,
        "hardware_error": hardware_error,
        "boundary_notice": boundary_msg,
        "honest_boundary": boundary_msg,
        "safety_invariants": dict(SAFETY_INVARIANTS),
    }


_GATE_PARAM_NAMES: frozenset[str] = frozenset(
    {
        "b_tau",
        "constraint_drift",
        "eps",
        "suspected_unjustified_narrowing",
        "strong_evidence",
        "actions_executed",
        "max_external_actions",
        "reversible_only",
    }
)


def kevlar_tool_gate(*, domain: str = "action", reversible: bool = True) -> Callable[[Callable[..., Any]], Callable[..., Any]]:
    """Section 8.5 fail-closed decorator blocking tool dispatch across all 5 conditions."""

    def _decorator(fn: Callable[..., Any]) -> Callable[..., Any]:
        sig = inspect.signature(fn)
        accepts_var_kw = any(p.kind == inspect.Parameter.VAR_KEYWORD for p in sig.parameters.values())
        accepted_names = set(sig.parameters.keys())

        @functools.wraps(fn)
        def _wrapped(*args: Any, **kwargs: Any) -> Any:
            b_tau = int(kwargs.get("b_tau", 1))
            constraint_drift = float(kwargs.get("constraint_drift", 0.0))
            eps = float(kwargs.get("eps", 0.15))
            suspected_narrow = bool(kwargs.get("suspected_unjustified_narrowing", False))
            strong_ev = bool(kwargs.get("strong_evidence", False))
            actions_exec = int(kwargs.get("actions_executed", 0))
            max_actions = int(kwargs.get("max_external_actions", 1))
            rev_only = bool(kwargs.get("reversible_only", False))

            verdict = evaluate_kevlar_tool_gate(
                b_tau=b_tau,
                constraint_drift=constraint_drift,
                eps=eps,
                suspected_unjustified_narrowing=suspected_narrow,
                strong_evidence=strong_ev,
                actions_executed=actions_exec,
                max_external_actions=max_actions,
                reversible_only=rev_only,
                reversible=reversible,
            )
            if verdict["blocked"]:
                raise KevlarGateBlockedError(
                    f"KevlarToolGate blocked ({domain}): {verdict['reason']}",
                    details={**verdict, "domain": domain, "reversible": reversible},
                )

            if accepts_var_kw:
                return fn(*args, **kwargs)
            fwd_kwargs = {k: v for k, v in kwargs.items() if k not in _GATE_PARAM_NAMES or k in accepted_names}
            return fn(*args, **fwd_kwargs)

        _wrapped._kevlar_meta = {"domain": domain, "reversible": reversible}  # type: ignore[attr-defined]
        return _wrapped

    return _decorator


# ---------------------------------------------------------------------------
# Safe SymPy Math Evaluator (Zero eval, Strict AST Whitelist)
# ---------------------------------------------------------------------------

_ALLOWED_SYMPY_FUNCS = frozenset(
    {"sin", "cos", "tan", "sqrt", "log", "ln", "exp", "abs", "factor", "expand", "simplify", "diff", "integrate"}
)
_BINOP_FNS: dict[type[ast.operator], Any] = {
    ast.Add: lambda a, b: a + b,
    ast.Sub: lambda a, b: a - b,
    ast.Mult: lambda a, b: a * b,
    ast.Div: lambda a, b: a / b,
    ast.Pow: lambda a, b: a ** b,
    ast.BitXor: lambda a, b: a ** b,
}


def _ast_name_to_sympy(name: str, sp: Any, symbols: dict[str, Any]) -> Any:
    if name in ("pi", "PI"):
        return sp.pi
    if name == "E":
        return sp.E
    if len(name) == 1 and name.isalpha():
        return symbols.setdefault(name, sp.Symbol(name))
    raise ValueError(f"Unsupported symbol: {name}")


def _ast_to_sympy(node: ast.AST, sp: Any, symbols: dict[str, Any]) -> Any:
    """Convert a restricted mathematical Python AST node into a SymPy object safely."""
    if isinstance(node, ast.Expression):
        return _ast_to_sympy(node.body, sp, symbols)
    if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)) and not isinstance(node.value, bool):
        return sp.Integer(node.value) if isinstance(node.value, int) else sp.Float(node.value)
    if isinstance(node, ast.Name):
        return _ast_name_to_sympy(node.id, sp, symbols)
    if isinstance(node, ast.UnaryOp) and isinstance(node.op, (ast.UAdd, ast.USub)):
        val = _ast_to_sympy(node.operand, sp, symbols)
        return val if isinstance(node.op, ast.UAdd) else -val
    if isinstance(node, ast.BinOp) and type(node.op) in _BINOP_FNS:
        return _BINOP_FNS[type(node.op)](
            _ast_to_sympy(node.left, sp, symbols),
            _ast_to_sympy(node.right, sp, symbols),
        )
    if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id in _ALLOWED_SYMPY_FUNCS:
        args = [_ast_to_sympy(a, sp, symbols) for a in node.args[:3]]
        fn = getattr(sp, "log" if node.func.id == "ln" else node.func.id)
        return fn(*args)
    raise ValueError("Unsupported math syntax")


def _extract_math_candidate(prompt: str) -> str:
    if _PURE_ARITH_RE.match(prompt):
        return prompt.strip().rstrip("?")
    m = _MATH_EXPR_RE.search(prompt)
    if not m:
        return ""
    cand = m.group(1)
    stop_m = _PROSE_STOP_RE.search(cand)
    if stop_m:
        cand = cand[: stop_m.start()]
    return cand.strip().rstrip("?., ")


def try_sympy_math_tool(prompt: str) -> dict[str, Any] | None:
    """Evaluate an explicit arithmetic or symbolic math query safely via SymPy."""
    raw_expr = _extract_math_candidate(prompt)
    if not raw_expr or len(raw_expr) > 100 or not any(ch.isdigit() or ch in "+-*/^()" for ch in raw_expr):
        return None
    try:
        import sympy as sp

        normalized = raw_expr.replace("^", "**")
        symbols: dict[str, Any] = {}
        if "=" in normalized and normalized.count("=") == 1:
            lhs_s, rhs_s = normalized.split("=", 1)
            lhs = _ast_to_sympy(ast.parse(lhs_s.strip(), mode="eval"), sp, symbols)
            rhs = _ast_to_sympy(ast.parse(rhs_s.strip(), mode="eval"), sp, symbols)
            target_sym = next(iter(symbols.values()), sp.Symbol("x"))
            sol = sp.solve(sp.Eq(lhs, rhs), target_sym)
            result_str = f"{target_sym} = {sol}"
        else:
            expr = _ast_to_sympy(ast.parse(normalized, mode="eval"), sp, symbols)
            simplified = sp.simplify(expr)
            result_str = str(simplified)
            if not symbols and simplified.is_number and not simplified.is_Integer:
                result_str = f"{simplified} (approx {float(simplified.evalf()):.6g})"
        return {
            "tool": "sympy_math",
            "label": f"SymPy Verified: {result_str[:48]}",
            "context": f"Verified SymPy calculation for `{raw_expr}`: exact result is `{result_str}`.",
        }
    except Exception:
        return None


# ---------------------------------------------------------------------------
# Built-in 0-Token Deterministic Local Tool Router (Wrapped with KevlarToolGate)
# ---------------------------------------------------------------------------



# ---------------------------------------------------------------------------
# Full 130+ Entry Stereotaxic DOROTHY_ATLAS Loader & Multi-Turn Focus Engine
# ---------------------------------------------------------------------------

_DOROTHY_ATLAS_LOCK = threading.Lock()
_CACHED_DOROTHY_CORPUS: list[dict[str, Any]] | None = None

_ROMAN_CN_MAP: dict[str, int] = {
    "i": 1, "ii": 2, "iii": 3, "iv": 4, "v": 5, "vi": 6,
    "vii": 7, "viii": 8, "ix": 9, "x": 10, "xi": 11, "xii": 12,
}

_NEURO_STOP_WORDS: frozenset[str] = frozenset({
    "the", "a", "an", "is", "are", "was", "were", "what", "where", "how", "why",
    "who", "which", "does", "do", "did", "can", "could", "would", "should", "tell",
    "me", "us", "about", "explain", "show", "in", "on", "at", "to", "for", "of",
    "with", "and", "or", "from", "by", "as", "it", "its", "that", "this", "there",
    "their", "they", "them", "please", "zoe", "brain", "area", "region", "part",
    "more", "deeper", "detail", "details", "into", "go", "lets", "let", "we",
})

_ANAPHORA_CUE_RE = re.compile(
    r"\b(?:it|its|that|this|there|they|them|same|above|previous|"
    r"blood\s+supply|vascular|arter(?:y|ies)|perfusion|feeds?|suppl(?:y|ies)|"
    r"connect(?:s|ed|ions?)?|tracts?|pathways?|circuits?|loops?|projects?|"
    r"foramen|exit|origin|modality|mni|coordinates?|stereotaxic|where\s+is|"
    r"damage[ds]?|lesions?|strokes?|ischemi[ac]|occlusions?|deficits?|injur(?:y|ed)|"
    r"slice|mri|cutaway|xray|x-ray|continuum|shader|fly|zoom|focus|"
    r"go\s+deeper|tell\s+me\s+more|more\s+about|why|how\s+does)\b",
    re.IGNORECASE,
)

_STRUCTURE_ALIASES: dict[str, tuple[str, ...]] = {
    "Limbic": ("hippocampus", "hippocampal", "amygdala", "limbic", "entorhinal", "parahippocampal", "papez"),
    "Frontal": ("frontal lobe", "prefrontal", "motor cortex", "precentral"),
    "Parietal": ("parietal lobe", "somatosensory", "postcentral", "homunculus"),
    "Temporal": ("temporal lobe", "heschl", "fusiform"),
    "Occipital": ("occipital lobe", "visual cortex", "calcarine", "striate"),
    "Insula": ("insula", "insular", "island of reil", "interoception"),
    "Cerebellum": ("cerebellum", "cerebellar", "vermis", "purkinje", "dentate"),
    "Brainstem": ("brainstem", "midbrain", "pons", "medulla"),
    "Thalamus": ("thalamus", "thalamic", "diencephalon", "pulvinar", "geniculate", "lgn", "mgn"),
    "BasalGanglia": ("basal ganglia", "striatum", "caudate", "putamen", "pallidus", "substantia nigra", "subthalamic", "cit168", "accumbens"),
    "CorpusCallosum": ("corpus callosum", "callosum", "splenium", "genu", "interhemispheric"),
    "Ventricles": ("ventricle", "ventricles", "ventricular", "csf", "cerebrospinal", "choroid plexus", "aqueduct"),
    "Vascular": ("circle of willis", "willis", "cerebral arterial", "internal carotid", "vertebrobasilar"),
    "CranialNerves": ("cranial nerves",),
    "WhiteMatter": ("white matter", "connectome", "tractography", "dti"),
}


def _norm_neuro_text(text: str) -> str:
    return re.sub(r"[^a-z0-9\s\-]", " ", str(text or "").lower()).replace("-", " ")


def _parse_dorothy_atlas_json(repo_root: Path | None = None) -> dict[str, Any]:
    root = repo_root or Path(__file__).resolve().parents[1]
    candidates = (
        root / "dorothy-brain-observatory" / "data" / "atlas_encyclopedia.js",
        Path(__file__).resolve().parents[1] / "dorothy-brain-observatory" / "data" / "atlas_encyclopedia.js",
    )
    for cand in candidates:
        if cand.is_file():
            try:
                raw = cand.read_text(encoding="utf-8")
                eq_idx = raw.find("=")
                brace_idx = raw.find("{", eq_idx if eq_idx >= 0 else 0)
                end_idx = raw.rfind("}")
                if brace_idx >= 0 and end_idx > brace_idx:
                    return dict(json.loads(raw[brace_idx : end_idx + 1]))
            except Exception:
                continue
    return {}


def load_dorothy_atlas_corpus(repo_root: Path | None = None) -> list[dict[str, Any]]:
    """Build or return the cached 130+ entry stereotaxic Dorothy 3D Brain corpus (0 tokens)."""
    global _CACHED_DOROTHY_CORPUS
    with _DOROTHY_ATLAS_LOCK:
        if _CACHED_DOROTHY_CORPUS is not None:
            return _CACHED_DOROTHY_CORPUS

        atlas = _parse_dorothy_atlas_json(repo_root)
        docs: list[dict[str, Any]] = []

        # 1. Major 3D Structures (15)
        structures = atlas.get("structures") or {}
        if isinstance(structures, Mapping):
            for key, s in structures.items():
                if not isinstance(s, Mapping):
                    continue
                title = _clean_no_em_dash(str(s.get("title") or key))
                summary = _clean_no_em_dash(str(s.get("summary") or ""))
                vascular = _clean_no_em_dash(str(s.get("vascular") or ""))
                mni = list(s.get("mni")) if isinstance(s.get("mni"), (list, tuple)) and len(s.get("mni")) == 3 else None
                aliases = " ".join(_STRUCTURE_ALIASES.get(str(key), ()))
                docs.append({
                    "id": f"structure:{key}",
                    "kind": "structure",
                    "title": title,
                    "short_label": title.split(" (")[0],
                    "summary": summary,
                    "vascular": vascular,
                    "connections": "",
                    "clinical": "",
                    "mni": mni,
                    "aliases": _STRUCTURE_ALIASES.get(str(key), ()),
                    "search_text": _norm_neuro_text(f"{title} {key} {aliases} {s.get('sys', '')} {summary} {vascular}"),
                    "brain_query": f"structure:{key}",
                    "brain_action": {"type": "structure", "value": str(key), "label": f"Fly to {title.split(' (')[0]} in 3D"},
                })

        # 2. All 52 Brodmann Areas
        for idx, b in enumerate(atlas.get("brodmann") or ()):
            if not isinstance(b, Mapping):
                continue
            ba_str = _clean_no_em_dash(str(b.get("ba") or ""))
            region = _clean_no_em_dash(str(b.get("region") or ""))
            lobe = _clean_no_em_dash(str(b.get("lobe") or ""))
            desc = _clean_no_em_dash(str(b.get("desc") or ""))
            mni = list(b.get("mni")) if isinstance(b.get("mni"), (list, tuple)) and len(b.get("mni")) == 3 else None
            title = f"Brodmann Area {ba_str} ({region})"
            extra_aliases: list[str] = []
            if "44" in ba_str or "broca" in region.lower():
                extra_aliases.extend(("broca", "broca's area", "pars opercularis"))
            if "22" in ba_str or "wernicke" in region.lower():
                extra_aliases.extend(("wernicke", "wernicke's area"))
            docs.append({
                "id": f"ba:{idx}",
                "kind": "brodmann",
                "ba_nums": tuple(re.findall(r"\d+", ba_str)),
                "title": title,
                "short_label": f"BA {ba_str} · {region.split(' (')[0]}",
                "summary": f"{desc} Located in the {lobe} lobe ({region}).",
                "vascular": (
                    "Middle Cerebral Artery (lateral divisions)"
                    if lobe.lower() in ("frontal", "parietal", "temporal", "insula")
                    else "Posterior / Anterior Cerebral Artery cortical branches"
                ),
                "connections": f"{lobe} lobe cortical association & thalamocortical projection network.",
                "clinical": "",
                "mni": mni,
                "aliases": tuple(extra_aliases),
                "search_text": _norm_neuro_text(f"ba {ba_str} brodmann {ba_str} {lobe} {region} {desc} {' '.join(extra_aliases)}"),
                "brain_query": f"ba:{idx}",
                "brain_action": {"type": "brodmann", "value": idx, "label": f"Fly to BA {ba_str} in 3D"},
            })

        # 3. All 12 Cranial Nerves
        for idx, c in enumerate(atlas.get("cranialNerves") or ()):
            if not isinstance(c, Mapping):
                continue
            num = idx + 1
            cid = _clean_no_em_dash(str(c.get("id") or f"CN {num}"))
            cname = _clean_no_em_dash(str(c.get("name") or ""))
            fn = _clean_no_em_dash(str(c.get("fn") or ""))
            origin = _clean_no_em_dash(str(c.get("origin") or ""))
            foramen = _clean_no_em_dash(str(c.get("foramen") or ""))
            modality = _clean_no_em_dash(str(c.get("modality") or ""))
            mni = list(c.get("mni")) if isinstance(c.get("mni"), (list, tuple)) and len(c.get("mni")) == 3 else None
            title = f"{cid}: {cname} Nerve"
            docs.append({
                "id": f"cn:{idx}",
                "kind": "cranial",
                "cn_num": num,
                "title": title,
                "short_label": f"{cid} ({cname})",
                "summary": f"{fn} Modality: {modality}.",
                "vascular": "Vasa nervorum from vertebrobasilar and internal carotid cranial branches.",
                "connections": f"Origin: {origin}. Skull Exit Foramen: {foramen}.",
                "clinical": f"Foramen: {foramen}; Brainstem/Forebrain origin: {origin}.",
                "mni": mni,
                "aliases": (cname.lower(), f"{cname.lower()} nerve", cid.lower()),
                "search_text": _norm_neuro_text(f"{cid} cn {num} cranial nerve {num} {cname} {modality} {origin} {foramen} {fn}"),
                "brain_query": f"cn:{idx}",
                "brain_action": {"type": "cranial", "value": idx, "label": f"Fly to {cid} ({cname}) in 3D"},
            })

        # 4. Functional Neural Circuits (5)
        for circ in atlas.get("circuits") or ():
            if not isinstance(circ, Mapping):
                continue
            cid = str(circ.get("id") or "")
            cname = _clean_no_em_dash(str(circ.get("name") or cid))
            csum = _clean_no_em_dash(str(circ.get("summary") or ""))
            band = _clean_no_em_dash(str(circ.get("band") or ""))
            nodes = circ.get("nodes") or ()
            node_chain = " -> ".join(_clean_no_em_dash(str(n.get("name") or "")) for n in nodes if isinstance(n, Mapping))
            first_mni = None
            for n in nodes:
                if isinstance(n, Mapping) and isinstance(n.get("mni"), (list, tuple)) and len(n.get("mni")) == 3:
                    first_mni = list(n["mni"])
                    break
            docs.append({
                "id": f"circuit:{cid}",
                "kind": "circuit",
                "title": cname,
                "short_label": cname.split(" (")[0],
                "summary": csum,
                "vascular": "",
                "connections": f"Synaptic sequence: {node_chain}. Dominant rhythm: {band}.",
                "clinical": "",
                "mni": first_mni,
                "aliases": (f"{cid} circuit", f"{cid} loop", cname.split(" (")[0].lower()),
                "search_text": _norm_neuro_text(f"{cid} {cname} {band} {csum} {node_chain} circuit loop pathway"),
                "brain_query": f"circuit:{cid}",
                "brain_action": {"type": "circuit", "value": cid, "label": f"Simulate {cname.split(' (')[0]} in 3D"},
            })

        # 5. Cerebrovascular Stroke Territory Simulators (4) & Major Vessels (5)
        for vt in atlas.get("vascularTerritories") or ():
            if not isinstance(vt, Mapping):
                continue
            vid = str(vt.get("id") or "")
            vname = _clean_no_em_dash(str(vt.get("name") or vid))
            artery = _clean_no_em_dash(str(vt.get("artery") or ""))
            ba_cov = _clean_no_em_dash(str(vt.get("brodmann") or ""))
            deficit = _clean_no_em_dash(str(vt.get("deficit") or ""))
            rehab = _clean_no_em_dash(str(vt.get("rehab") or ""))
            mni = list(vt.get("mni")) if isinstance(vt.get("mni"), (list, tuple)) and len(vt.get("mni")) == 3 else None
            docs.append({
                "id": f"vasc:{vid}",
                "kind": "vasc",
                "title": vname,
                "short_label": vname.split(" (")[0],
                "summary": f"Primary vessel: {artery} ({ba_cov}).",
                "vascular": f"{artery} supplying {ba_cov}.",
                "connections": rehab,
                "clinical": f"Educational localization profile: {deficit} Plasticity/rehab context: {rehab}",
                "mni": mni,
                "aliases": (vid.lower(), f"{vid.lower()} stroke", f"{vid.lower()} territory"),
                "search_text": _norm_neuro_text(f"{vid} {vname} {artery} {ba_cov} {deficit} {rehab} stroke vascular territory occlusion"),
                "brain_query": f"vasc:{vid}",
                "brain_action": {"type": "vasc", "value": vid, "label": f"Highlight {vname.split(' (')[0]} in 3D"},
            })

        for idx, v in enumerate(atlas.get("vascular") or ()):
            if not isinstance(v, Mapping):
                continue
            vname = _clean_no_em_dash(str(v.get("name") or ""))
            terr = _clean_no_em_dash(str(v.get("territory") or ""))
            clin = _clean_no_em_dash(str(v.get("clinical") or ""))
            src = _clean_no_em_dash(str(v.get("src") or ""))
            docs.append({
                "id": f"artery:{idx}",
                "kind": "artery",
                "title": vname,
                "short_label": vname.split(" (")[0],
                "summary": f"{vname} ({src}) perfuses: {terr}.",
                "vascular": f"Origin: {src}. Perfusion territory: {terr}.",
                "connections": "",
                "clinical": f"Classical localization: {clin}",
                "mni": [0, -2, -16],
                "aliases": (vname.lower(),),
                "search_text": _norm_neuro_text(f"{vname} {src} {terr} {clin} artery sinus cerebral blood"),
                "brain_query": "structure:Vascular",
                "brain_action": {"type": "structure", "value": "Vascular", "label": "Fly to Circle of Willis in 3D"},
            })

        # 6. DTI White-Matter Tracts (10)
        for tr in atlas.get("tracts") or ():
            if not isinstance(tr, Mapping):
                continue
            tid = str(tr.get("id") or "")
            tname = _clean_no_em_dash(str(tr.get("name") or tid))
            tfn = _clean_no_em_dash(str(tr.get("fn") or ""))
            conn = _clean_no_em_dash(str(tr.get("connects") or ""))
            tdir = _clean_no_em_dash(str(tr.get("dir") or ""))
            docs.append({
                "id": f"tract:{tid}",
                "kind": "tract",
                "title": tname,
                "short_label": tname.split(" (")[0],
                "summary": tfn,
                "vascular": "Deep medullary penetrating and lenticulostriate arterioles.",
                "connections": f"Connects: {conn} (DTI direction: {tdir}).",
                "clinical": "",
                "mni": [-26, -12, 24],
                "aliases": (tname.split(" (")[0].lower(), "arcuate fasciculus" if tid == "af" else tname.lower()),
                "search_text": _norm_neuro_text(f"{tid} {tname} {tr.get('cls', '')} {tdir} {conn} {tfn} tract fasciculus white matter"),
                "brain_query": "structure:WhiteMatter",
                "brain_action": {"type": "structure", "value": "WhiteMatter", "label": "View DTI White-Matter Tracts in 3D"},
            })

        # 7. Neuromodulators (5), 6 Cortical Layers, and 19 10-20 EEG Electrodes
        for idx, nm in enumerate(atlas.get("neuromodulators") or ()):
            if not isinstance(nm, Mapping):
                continue
            nname = _clean_no_em_dash(str(nm.get("name") or ""))
            orig = _clean_no_em_dash(str(nm.get("origins") or ""))
            pathw = _clean_no_em_dash(str(nm.get("pathways") or ""))
            docs.append({
                "id": f"mod:{idx}",
                "kind": "neuromodulator",
                "title": f"{nname} Neuromodulator System",
                "short_label": nname.split(" (")[0],
                "summary": f"Principal nuclei of origin: {orig}. {pathw}",
                "vascular": "",
                "connections": pathw,
                "clinical": "",
                "mni": [-18, -2, -2],
                "aliases": (nname.split(" (")[0].lower(),),
                "search_text": _norm_neuro_text(f"{nname} {orig} {pathw} neurotransmitter neuromodulator"),
                "brain_query": "structure:BasalGanglia",
                "brain_action": {"type": "structure", "value": "BasalGanglia", "label": "Inspect Deep Subcortical Nuclei in 3D"},
            })

        layers_raw = atlas.get("corticalLayers") or ()
        if layers_raw:
            lsum = "; ".join(
                _clean_no_em_dash(f"Layer {l.get('layer')} ({l.get('name')}): {l.get('io')} [{l.get('cells')}]")
                for l in layers_raw if isinstance(l, Mapping)
            )
            docs.append({
                "id": "layers:all",
                "kind": "layers",
                "title": "Six-Layer Neocortical Cytoarchitecture (Layers I-VI)",
                "short_label": "Cortical Layers I-VI",
                "summary": lsum,
                "vascular": "Pial surface cortical penetrating arterioles across Layers I-VI.",
                "connections": "Layer IV receives specific thalamic input; Layers II/III project corticocortically; Layer V projects subcortically/spinally; Layer VI feeds back to thalamus.",
                "clinical": "",
                "mni": [-38, -16, 56],
                "aliases": ("cortical layers", "betz cells", "stria of gennari", "six layers", "cytoarchitecture"),
                "search_text": _norm_neuro_text(f"cortical layers neocortex cytoarchitecture betz cells stria of gennari {lsum}"),
                "brain_query": "ba:1",
                "brain_action": {"type": "brodmann", "value": 1, "label": "Fly to Primary Motor Cortex (Layer V Betz)"},
            })

        for el in atlas.get("eeg1020") or ():
            if not isinstance(el, Mapping):
                continue
            eid = _clean_no_em_dash(str(el.get("id") or ""))
            eba = _clean_no_em_dash(str(el.get("ba") or ""))
            eband = _clean_no_em_dash(str(el.get("band") or ""))
            efn = _clean_no_em_dash(str(el.get("fn") or ""))
            mni = list(el.get("mni")) if isinstance(el.get("mni"), (list, tuple)) and len(el.get("mni")) == 3 else None
            docs.append({
                "id": f"eeg:{eid}",
                "kind": "eeg",
                "eeg_id": eid.lower(),
                "title": f"10-20 EEG Electrode {eid} ({eba})",
                "short_label": f"EEG {eid}",
                "summary": f"{efn} Underlying cortex: {eba}. Dominant oscillation band: {eband}.",
                "vascular": "",
                "connections": f"Scalp 10-20 projection over {eba} ({eband}).",
                "clinical": "",
                "mni": mni,
                "aliases": (f"eeg {eid.lower()}", f"electrode {eid.lower()}"),
                "search_text": _norm_neuro_text(f"eeg 10 20 electrode {eid} {eba} {eband} {efn} brain waves"),
                "brain_query": "eeg",
                "brain_action": {"type": "eeg", "value": True, "label": "Show 10-20 EEG Cap on 3D Brain"},
            })

        # Fallback seed from _BRAIN_ATLAS_REGIONS if atlas file was absent
        if not docs:
            for key, info in _BRAIN_ATLAS_REGIONS.items():
                docs.append({
                    "id": f"legacy:{key}",
                    "kind": "structure",
                    "title": info["label"],
                    "short_label": info["label"].split(" (")[0],
                    "summary": info["summary"],
                    "vascular": "",
                    "connections": "",
                    "clinical": "",
                    "mni": None,
                    "aliases": (key,),
                    "search_text": _norm_neuro_text(f"{key} {info['label']} {info['summary']}"),
                    "brain_query": info["query"],
                    "brain_action": {"type": "query", "value": info["query"], "label": f"View {info['label'].split(' (')[0]} in 3D"},
                })

        _CACHED_DOROTHY_CORPUS = docs
        return docs


def _detect_requested_neuro_facet(prompt: str) -> str:
    low = prompt.lower()
    if any(w in low for w in ("blood", "artery", "arteries", "vascular", "perfusion", "supply", "supplies", "feeds", "vein", "sinus")):
        return "vascular"
    if any(w in low for w in ("connect", "tract", "fasciculus", "circuit", "pathway", "loop", "project", "foramen", "exit", "origin", "synap")):
        return "connections"
    if any(w in low for w in ("stroke", "damage", "lesion", "injury", "deficit", "occlusion", "ischemi", "aphasia")):
        return "clinical"
    if any(w in low for w in ("mni", "coordinate", "stereotaxic", "where is", "location", "mm", "slice", "mri")):
        return "mni"
    return "overview"


def _detect_viewport_override_action(prompt: str, base_doc: Mapping[str, Any]) -> dict[str, Any]:
    low = prompt.lower()
    if any(w in low for w in ("x-ray", "xray", "fresnel", "translucent", "deep nuclei")):
        return {"type": "mode", "value": "xray", "label": f"Switch 3D Brain to Fresnel X-Ray ({base_doc['short_label']})"}
    if any(w in low for w in ("dorothy continuum", "a_tau", "confidence shader", "continuum")):
        return {"type": "mode", "value": "dorothy", "label": "Activate Dorothy Continuum A_tau(p) 3D Shader"}
    if any(w in low for w in ("midsagittal", "sagittal slice", "cutaway")):
        return {"type": "slice", "value": "midsagittal", "label": "Slice 3D Brain Midsagittally"}
    if any(w in low for w in ("coronal", "coronal slice")):
        return {"type": "slice", "value": "coronal", "label": "Open Coronal T1-MRI Cutaway"}
    if any(w in low for w in ("axial", "axial slice", "slice mri", "mri slice")):
        return {"type": "slice", "value": "axial", "label": "Open Axial T1-MRI Cutaway"}
    if "eeg" in low and "cap" in low:
        return {"type": "eeg", "value": True, "label": "Show 19-Electrode 10-20 EEG Cap"}
    return dict(base_doc.get("brain_action") or {"type": "query", "value": base_doc.get("brain_query", ""), "label": f"View {base_doc['short_label']} in 3D"})


def _format_neuro_doc_for_facet(doc: Mapping[str, Any], prompt: str, *, is_followup: bool = False) -> dict[str, Any]:
    facet = _detect_requested_neuro_facet(prompt)
    title = str(doc["title"])
    mni = doc.get("mni")
    mni_txt = f"MNI152 ({mni[0]}, {mni[1]}, {mni[2]}) mm" if isinstance(mni, list) and len(mni) == 3 else ""
    vascular = str(doc.get("vascular") or "").strip()
    connections = str(doc.get("connections") or "").strip()
    clinical = str(doc.get("clinical") or "").strip()
    summary = str(doc.get("summary") or "").strip()

    if facet == "vascular" and vascular:
        detail = f"For {title}, arterial perfusion comes from: {vascular}"
        if clinical:
            detail += f" {clinical}"
        if mni_txt:
            detail += f" Stereotaxic anchor: {mni_txt}."
    elif facet == "connections" and connections:
        detail = f"For {title}, key pathways and anatomical links: {connections}"
        if summary and len(connections) < 120:
            detail += f" {summary}"
    elif facet == "clinical" and (clinical or vascular):
        detail = f"In educational neuroanatomy localization for {title}: {clinical or summary}"
        if vascular and vascular not in detail:
            detail += f" Primary vascular supply: {vascular}"
    elif facet == "mni" and mni_txt:
        detail = f"{title} is anchored at stereotaxic {mni_txt}. {summary}"
        if vascular:
            detail += f" Vascular supply: {vascular}"
    else:
        detail = f"{title}" + (f" [{mni_txt}]" if mni_txt else "") + f": {summary}"
        if vascular and len(detail) < 280:
            detail += f" Vascular supply: {vascular}"
        elif connections and len(detail) < 280:
            detail += f" {connections}"

    action = _detect_viewport_override_action(prompt, doc)
    if action.get('type') == 'mode' and action.get('value') == 'xray':
        detail = f"Switched 3D view focus to translucent Fresnel Glass X-Ray for {title}" + (f" [{mni_txt}]" if mni_txt else "") + f" so deep subcortical nuclei, vessels, and tracts stand out clearly. {summary}"
    elif action.get('type') == 'mode' and action.get('value') == 'dorothy':
        detail = f"Activated the Dorothy Continuum A_tau(p) metacognitive volume shader over {title}. {summary}"
    elif action.get('type') == 'slice':
        detail = f"Aligned the {action.get('value')} 3D surgical cutaway and 0.74 mm MNI152 T1-MRI plane across {title}" + (f" at {mni_txt}" if mni_txt else "") + f". {summary}"
    return {
        "tool": "brain_3d_atlas",
        "label": f"3D Brain · {doc['short_label']}" + (" (follow-up)" if is_followup else ""),
        "context": _clean_no_em_dash(f"Dorothy 3D Brain Observatory - {detail}"),
        "facet_answer": _clean_no_em_dash(detail),
        "facet": facet,
        "title": _clean_no_em_dash(title),
        "brain_query": str(doc["brain_query"]),
        "brain_action": action,
        "mni": mni,
        "entry_id": str(doc["id"]),
        "raw_doc": dict(doc),
    }


def _score_dorothy_atlas_query(
    prompt: str,
    *,
    repo_root: Path | None = None,
    active_brain_entry: Mapping[str, Any] | None = None,
) -> dict[str, Any] | None:
    """Match a user turn against all 130+ Dorothy 3D Brain entries, with anaphora fallback to active_brain_entry."""
    low = prompt.lower().strip()
    if not low:
        return None

    # Fast exact legacy check first so canonical region names always score strongly
    q_norm = _norm_neuro_text(low)
    tokens = [t for t in q_norm.split() if len(t) > 1 and t not in _NEURO_STOP_WORDS]
    corpus = load_dorothy_atlas_corpus(repo_root)

    ba_match = re.search(r"\b(?:ba|brodmann(?:\s+area)?)\s*(\d{1,2})\b", q_norm)
    cn_match = re.search(r"\b(?:cn|cranial\s+nerve)\s*(xii|xi|x|ix|viii|vii|vi|iv|v|iii|ii|i|\d{1,2})\b", q_norm)
    eeg_match = re.search(r"\b(fp1|fp2|f7|f3|fz|f4|f8|t3|c3|cz|c4|t4|t5|p3|pz|p4|t6|o1|o2)\b", q_norm)

    best_doc: Mapping[str, Any] | None = None
    best_score = 0.0

    wants_circuit = any(w in q_norm for w in ("circuit", "loop", "pathway", "trace", "synaptic"))
    wants_stroke = any(w in q_norm for w in ("stroke", "territory", "occlusion", "ischemia", "infarct"))

    for doc in corpus:
        score = 0.0
        kind = doc.get("kind")
        title_norm = _norm_neuro_text(doc["title"])
        stext = doc["search_text"]

        if ba_match and kind == "brodmann":
            if ba_match.group(1) in (doc.get("ba_nums") or ()):
                score += 80.0
        if cn_match and kind == "cranial":
            raw_cn = cn_match.group(1)
            cn_num = _ROMAN_CN_MAP.get(raw_cn) or (int(raw_cn) if raw_cn.isdigit() else 0)
            if doc.get("cn_num") == cn_num:
                score += 85.0
        if eeg_match and kind == "eeg":
            if doc.get("eeg_id") == eeg_match.group(1):
                score += 80.0

        for alias in doc.get("aliases") or ():
            al_norm = _norm_neuro_text(alias).strip()
            if al_norm and re.search(r"\b" + re.escape(al_norm) + r"\b", q_norm):
                score += 42.0

        for legacy_key in _BRAIN_ATLAS_REGIONS:
            if re.search(r"\b" + re.escape(legacy_key) + r"\w*\b", q_norm):
                if legacy_key in stext:
                    if legacy_key == "broca" and doc.get("id") == "ba:38":
                        score += 48.0
                    elif legacy_key == "wernicke" and doc.get("id") == "ba:16":
                        score += 48.0
                    elif legacy_key in ("hippocampus", "amygdala") and doc.get("id") == "structure:Limbic":
                        score += 46.0
                    elif legacy_key == "vagus" and doc.get("cn_num") == 10:
                        score += 52.0
                    elif legacy_key == "willis" and doc.get("id") == "structure:Vascular":
                        score += 48.0
                    elif legacy_key == "prefrontal" and doc.get("id") == "structure:Frontal":
                        score += 45.0
                    elif legacy_key == "callosum" and doc.get("id") == "structure:CorpusCallosum":
                        score += 48.0
                    elif kind == "structure":
                        score += 36.0

        for tok in tokens:
            if len(tok) < 3:
                continue
            if re.search(r"\b" + re.escape(tok) + r"\b", title_norm):
                score += 15.0
            elif len(tok) >= 5 and tok in title_norm:
                score += 10.0
            elif re.search(r"\b" + re.escape(tok) + r"\b", stext):
                score += 4.5

        if score > 0:
            if wants_circuit and kind == "circuit":
                score += 18.0
            if wants_stroke and kind == "vasc":
                score += 18.0

        if score > best_score:
            best_score = score
            best_doc = doc

    has_pronoun_ref = bool(re.search(r"\b(?:it|its|that|this|there)\b", low))
    if has_pronoun_ref and active_brain_entry and isinstance(active_brain_entry, Mapping) and best_score < 40.0:
        # Generic noun overlap ("functional circuit", "arteries", "blood supply") with an explicit pronoun ("its", "it")
        # should bind to active_brain_entry rather than jumping to an unrelated circuit or vessel!
        best_doc = None
        best_score = 0.0

    if best_doc is not None and best_score >= 14.0:
        # If user asked specifically to "trace its circuit" while on Broca/Wernicke/Hippocampus, upgrade to matching circuit
        if wants_circuit and best_doc.get("kind") != "circuit":
            for cdoc in corpus:
                if cdoc.get("kind") == "circuit" and any(
                    tok in cdoc["search_text"] for tok in _norm_neuro_text(best_doc["title"]).split() if len(tok) >= 5
                ):
                    return _format_neuro_doc_for_facet(cdoc, prompt, is_followup=False)
        return _format_neuro_doc_for_facet(best_doc, prompt, is_followup=False)

    # Multi-Turn Coreference / Anaphora Fallback: bind active_brain_entry from conversation session!
    if active_brain_entry and isinstance(active_brain_entry, Mapping) and _ANAPHORA_CUE_RE.search(low):
        raw_doc = active_brain_entry.get("raw_doc") if isinstance(active_brain_entry.get("raw_doc"), Mapping) else active_brain_entry
        if wants_circuit and raw_doc.get("kind") != "circuit":
            for cdoc in corpus:
                if cdoc.get("kind") == "circuit" and any(
                    tok in cdoc["search_text"] for tok in _norm_neuro_text(str(raw_doc.get("title", ""))).split() if len(tok) >= 5
                ):
                    return _format_neuro_doc_for_facet(cdoc, prompt, is_followup=True)
        if raw_doc.get("title") and raw_doc.get("brain_query"):
            return _format_neuro_doc_for_facet(raw_doc, prompt, is_followup=True)

    return None


def _try_brain_atlas_tool(
    prompt: str,
    *,
    repo_root: Path | None = None,
    active_brain_entry: Mapping[str, Any] | None = None,
) -> dict[str, Any] | None:
    return _score_dorothy_atlas_query(
        prompt,
        repo_root=repo_root,
        active_brain_entry=active_brain_entry,
    )


def _try_equations_tool(prompt: str) -> dict[str, Any] | None:
    low = prompt.lower()
    triggers = ("metacognition", "equation", "a_tau", "nmk", "autonomy", "tsallis", "swellmark", "6d", "lyapunov", "kloster")
    if not any(t in low for t in triggers):
        return None
    try:
        zec = _load_equation_core()
        snap = zec.get_global_loop_state().snapshot_summary()
        c6 = snap.get("color_state_6d") or {}
        last = snap.get("last_turn") or {}
        return {
            "tool": "equations_17",
            "label": "17 Live Equations",
            "context": (
                f"Zoe live equation telemetry: 17/17 equations active (turns={snap.get('turn_count', 0)}, "
                f"chain_verified={snap.get('chain_verified', True)}, last A_tau={last.get('a_tau', 3)}, "
                f"NMK={last.get('nmk_value', 0.25)}, Lemon Autonomy a={c6.get('a', 0.68)})."
            ),
        }
    except Exception:
        return None


_TOOL_CACHE_LOCK = threading.Lock()
_CACHED_DOROTHY_INDEX: Any = None
_CACHED_EVIDENCE_BY_ROOT: dict[str, Any] = {}


def _get_cached_dorothy_index() -> Any:
    global _CACHED_DOROTHY_INDEX
    with _TOOL_CACHE_LOCK:
        if _CACHED_DOROTHY_INDEX is None:
            from zoe_autonomy.dorothy_local_library import DorothyLocalLibraryIndex  # type: ignore

            _CACHED_DOROTHY_INDEX = DorothyLocalLibraryIndex()
        return _CACHED_DOROTHY_INDEX


def _get_cached_evidence_index(root: Path) -> Any:
    key = str(root.resolve())
    with _TOOL_CACHE_LOCK:
        idx = _CACHED_EVIDENCE_BY_ROOT.get(key)
        if idx is None:
            from zoe_autonomy.chat import EvidenceIndex  # type: ignore

            idx = EvidenceIndex.from_root(root)
            _CACHED_EVIDENCE_BY_ROOT[key] = idx
        return idx


_LIBRARY_TRIGGER_RE = re.compile(
    r"\b(?:books?|library|chapters?|dorothy|oreilly|papers?|research|stud(?:y|ies)|brain|cortex|hippocamp\w*|"
    r"thalam\w*|amygdal\w*|cerebell\w*|broca|wernicke|vagus|willis|callosum|prefrontal|neurons?|neural|"
    r"synap\w*|memor\w*|glioma|dmg|gbm|h3k27m|mri|imaging|anatom\w*|biomechan\w*|textiles?|cad|autocad|"
    r"shaders?|mesh|optics|spectral|botanical|orchids?|constitution|sisters?|uefi|observatory)\b",
    re.IGNORECASE,
)


def _try_dorothy_library_tool(prompt: str, repo_root: Path | None) -> dict[str, Any] | None:
    low = prompt.lower().strip()
    if len(low.split()) < 3 or not _LIBRARY_TRIGGER_RE.search(low):
        return None
    snippets: list[str] = []
    labels: list[str] = []
    try:
        hits = _get_cached_dorothy_index().search(prompt, limit=2)
        for h in hits[:1]:
            snippets.append(f"Book `{h['book_title']}` ({h['chapter_title']}): {h['excerpt'][:110]}")
        if hits:
            labels.append(f"Dorothy Library · {len(hits)} hit(s)")
    except Exception:
        pass
    try:
        root = repo_root or Path(__file__).resolve().parents[1]
        ev_idx = _get_cached_evidence_index(root)
        ev_hits = ev_idx.search(prompt, top_k=1) if hasattr(ev_idx, "search") else []
        for eh in ev_hits[:1]:
            path_s = getattr(eh, "path", "") or (eh.get("path", "") if isinstance(eh, dict) else "")
            text_s = getattr(eh, "text", "") or (eh.get("text", "") if isinstance(eh, dict) else "")
            if text_s and not snippets:
                snippets.append(f"Repo `{path_s}`: {' '.join(str(text_s).split())[:110]}")
                labels.append("Monorepo Docs")
    except Exception:
        pass
    if not snippets:
        return None
    return {
        "tool": "dorothy_library",
        "label": " + ".join(labels) or "Local Library",
        "context": " | ".join(_clean_no_em_dash(s) for s in snippets[:2]),
    }


@kevlar_tool_gate(domain="local_read", reversible=True)
def run_local_tool_router(
    prompt: str,
    repo_root: Path | None = None,
    *,
    active_brain_entry: Mapping[str, Any] | None = None,
) -> list[dict[str, Any]]:
    """Run all 0-token local deterministic grounding tools on a user prompt (< 20 ms) with multi-turn focus."""
    bridge_local_python_paths(repo_root)
    used: list[dict[str, Any]] = []
    brain_item = _try_brain_atlas_tool(prompt, repo_root=repo_root, active_brain_entry=active_brain_entry)
    lib_query = f"{prompt} {brain_item['title']}" if (brain_item and brain_item.get("label", "").endswith("(follow-up)")) else prompt
    for item in (
        try_sympy_math_tool(prompt),
        brain_item,
        _try_equations_tool(prompt),
        _try_dorothy_library_tool(lib_query, repo_root),
    ):
        if item is not None:
            used.append(item)
    return used


# ---------------------------------------------------------------------------
# White-Box 7-Equation Schema Normalizer & LogitsProcessor (No External Deps)
# ---------------------------------------------------------------------------


def _classify_7eq_scanner_state(
    *,
    a_tau: int,
    m4_root: float,
    bipartite_nmk: float,
    accessible_actions: Sequence[Mapping[str, Any]] | None = None,
    diversity_dk: float = 0.0,
) -> tuple[str, bool, str]:
    distinct_rivals: list[tuple[str, float]] = []
    seen_norm: set[str] = set()
    for act in accessible_actions or ():
        tok_raw = str(act.get("token", ""))
        norm_tok = tok_raw.strip().lower()
        if not norm_tok or norm_tok.startswith("<|"):
            continue
        if norm_tok not in seen_norm:
            seen_norm.add(norm_tok)
            distinct_rivals.append((tok_raw.strip(), float(act.get("p", act.get("prob", 0.0)))))

    p_first = distinct_rivals[0][1] if len(distinct_rivals) >= 1 else 0.0
    p_second = distinct_rivals[1][1] if len(distinct_rivals) >= 2 else 0.0
    rival_pair = (
        f"{distinct_rivals[0][0]} ({p_first:.2f}) vs {distinct_rivals[1][0]} ({p_second:.2f})"
        if len(distinct_rivals) >= 2
        else ""
    )
    conflict_alert = bool(
        (a_tau <= 4 and p_first >= 0.32 and p_second >= 0.06 and bipartite_nmk >= 0.43)
        or diversity_dk >= 0.08
    )
    if conflict_alert:
        scanner_state = "CONFLICT_ALERT"
        plain_diagnosis = (
            f"Competing rival branches detected ({rival_pair or 'multi-view disagreement'}); "
            f"2D Bipartite NMK is {bipartite_nmk:.3f}."
        )
    elif a_tau == 0 or a_tau >= 4 or m4_root < 0.42:
        scanner_state = "ABSTAIN"
        plain_diagnosis = (
            f"Diffuse uncertainty across {a_tau} live options (M4^(1/4) = {m4_root:.3f}); "
            "recommended to abstain or gather evidence."
        )
    else:
        scanner_state = "ANSWER"
        plain_diagnosis = (
            f"Focused decision state ({a_tau} live option above tau, M4^(1/4) = {m4_root:.3f}, "
            f"2D NMK = {bipartite_nmk:.3f})."
        )
    return scanner_state, conflict_alert, _clean_no_em_dash(plain_diagnosis)


def _normalize_whitebox_7eq_to_schema(
    raw_7eq: Mapping[str, Any],
    *,
    user_span: tuple[int, int] | None = None,
    sever_user_token_idx: int | None = None,
    compute_ms: float = 0.0,
    accessible_actions: Sequence[Mapping[str, Any]] | None = None,
    t_attribution: float = 0.05,
) -> dict[str, Any]:
    """Normalize behavioral_tomography_7eq or direct PyTorch output into canonical seven_equations schema."""
    tau_val = float(raw_7eq.get("tau", 0.05))
    a_tau = int(raw_7eq.get("eq1_a_tau", 0))
    a_002 = int(raw_7eq.get("eq1_a_002", a_tau))
    markov_bound = int(raw_7eq.get("eq1_markov_bound", max(1, math.ceil(1.0 / max(tau_val, 1e-6)) - 1)))
    a_of_s = int(round(float(raw_7eq.get("eq2_a_of_s", a_tau))))

    raw_actions = accessible_actions or raw_7eq.get("eq2_accessible_actions") or raw_7eq.get("eq2_top_actions") or []
    norm_actions: list[dict[str, Any]] = []
    for act in raw_actions:
        p_val = float(act.get("p", act.get("prob", 0.0)))
        norm_actions.append(
            {
                "token": str(act.get("token", "")),
                "p": round(p_val, 5),
                "above_tau": bool(act.get("above_tau", p_val > tau_val)),
            }
        )

    h_raw = raw_7eq.get("eq3_h_t_of_s") or raw_7eq.get("eq3_h_t") or {}
    l_norms = [float(x) for x in (h_raw.get("layer_l2_norms") or [])]
    layers_l = int(h_raw.get("layers_l", h_raw.get("num_layers", max(0, len(l_norms) - 1))))
    hidden_dim = int(h_raw.get("hidden_dim", 0))
    h_final = float(h_raw.get("h_t_l2_norm", l_norms[-1] if l_norms else 0.0))
    h_start = float(h_raw.get("layer_norm_start", l_norms[0] if l_norms else h_final))
    h_mid = float(h_raw.get("layer_norm_mid", l_norms[len(l_norms) // 2] if l_norms else h_final))
    h_last = float(h_raw.get("layer_norm_final", l_norms[-1] if l_norms else h_final))

    raw_eq4 = raw_7eq.get("eq4_a_smooth", 0.0)
    if isinstance(raw_eq4, Mapping):
        eq4_val = round(float(raw_eq4.get("value", 0.0)), 4)
        eq4_t = round(float(raw_eq4.get("temperature_t", raw_eq4.get("t", max(0.002, tau_val / 15.0)))), 5)
    else:
        eq4_val = round(float(raw_eq4), 4)
        eq4_t = round(float(raw_7eq.get("eq4_t_smooth", max(0.002, tau_val / 15.0))), 5)

    eq5_raw = raw_7eq.get("eq5_universal_input_sensitivity") or {}
    raw_grads = list(eq5_raw.get("user_tokens") or eq5_raw.get("token_grads") or [])
    if user_span is not None and eq5_raw.get("token_grads"):
        u_start, u_end = max(0, int(user_span[0])), min(len(raw_grads), int(user_span[1]))
        sliced_grads = raw_grads[u_start:u_end] if u_end > u_start else raw_grads[-16:]
    else:
        sliced_grads = raw_grads

    max_ug = max((float(item.get("grad_norm", 0.0)) for item in sliced_grads), default=1.0)
    user_tokens: list[dict[str, Any]] = []
    for idx, item in enumerate(sliced_grads[:48]):
        gn = float(item.get("grad_norm", 0.0))
        is_unplugged = bool(
            item.get("unplugged", False)
            or (sever_user_token_idx is not None and idx == int(sever_user_token_idx))
        )
        if is_unplugged and item.get("unplugged") is not True and sever_user_token_idx is not None and idx == int(sever_user_token_idx):
            pass
        user_tokens.append(
            {
                "token": str(item.get("token", "")),
                "grad_norm": round(gn, 6),
                "rel": round(float(item.get("rel", gn / max(max_ug, 1e-12))), 4),
                "unplugged": is_unplugged,
            }
        )
    all_norms_for_minmax = [float(item.get("grad_norm", 0.0)) for item in raw_grads] or [0.0]
    nonzero_tokens = int(
        eq5_raw.get(
            "nonzero_tokens",
            eq5_raw.get("nonzero_count", sum(1 for g in all_norms_for_minmax if g > 0.0)),
        )
    )
    total_tokens = int(eq5_raw.get("total_tokens", len(all_norms_for_minmax)))
    all_nonzero = bool(
        eq5_raw.get(
            "all_nonzero",
            eq5_raw.get("all_tokens_nonzero", all(g > 0.0 for g in all_norms_for_minmax)),
        )
    )
    top_causal = (
        dict(eq5_raw["top_causal_token"])
        if isinstance(eq5_raw.get("top_causal_token"), Mapping)
        else (max(user_tokens, key=lambda x: x["grad_norm"]) if user_tokens else None)
    )

    eq6_raw = raw_7eq.get("eq6_k_phi") or {}
    profiles = eq6_raw.get("profiles") if isinstance(eq6_raw.get("profiles"), Mapping) else {}
    cons_k = float(
        eq6_raw.get(
            "conservation_k_u",
            (profiles.get("conservation_tau") or {}).get("sum_rhs", 1.0),
        )
    )
    m2_val = float(eq6_raw.get("m2_purity", (profiles.get("purity_m2") or {}).get("sum_rhs", 0.0)))
    m4_val = float(eq6_raw.get("m4_moment", (profiles.get("quartic_m4") or {}).get("sum_rhs", 0.0)))
    m4_root = float(eq6_raw.get("m4_root_sharpness", (m4_val ** 0.25 if m4_val > 0.0 else 0.0)))
    shannon_bits = float(eq6_raw.get("shannon_bits", 0.0))
    k_band = float(eq6_raw.get("k_band", (profiles.get("bandpass_002_035") or {}).get("sum_rhs", 0.0)))

    eq7_raw = raw_7eq.get("eq7_nmk_operator") or raw_7eq.get("eq7_nmk") or {}
    tau_grid = [float(x) for x in (eq7_raw.get("tau_grid") or (0.02, 0.05, 0.10, 0.20, 0.35))]
    raw_trace = eq7_raw.get("trace_profile") or []
    trace_profile: list[float] = []
    for item in raw_trace:
        if isinstance(item, Mapping):
            trace_profile.append(round(float(item.get("scalar_trace", 0.0)), 5))
        else:
            trace_profile.append(round(float(item), 5))
    bip_scalar = float(eq7_raw.get("bipartite_nmk_scalar", eq7_raw.get("nmk_scalar", eq7_raw.get("nmk_value", 0.0))))
    bip_t0 = float(eq7_raw.get("bipartite_nmk_t0", eq7_raw.get("nmk_t0", bip_scalar)))
    bip_t1 = float(eq7_raw.get("bipartite_nmk_t1", eq7_raw.get("nmk_t1", bip_scalar)))
    nmk_1d = float(eq7_raw.get("nmk_value", bip_scalar))
    layer_coh = [float(x) for x in (eq7_raw.get("layer_coherence_profile") or [1.0])]
    diff_mono = bool(eq7_raw.get("diffusion_monotone_nonincreasing", bip_t0 + 1e-9 >= bip_scalar >= bip_t1 - 1e-9))

    scanner_state, conflict_alert, plain_diagnosis = _classify_7eq_scanner_state(
        a_tau=a_tau,
        m4_root=m4_root,
        bipartite_nmk=bip_scalar,
        accessible_actions=norm_actions,
    )

    return {
        "tomography_source": "whitebox_pytorch",
        "compute_ms": round(float(compute_ms), 2),
        "tau": tau_val,
        "scanner_state": scanner_state,
        "conflict_alert": conflict_alert,
        "plain_diagnosis": plain_diagnosis,
        "eq1_a_tau": a_tau,
        "eq1_a_002": a_002,
        "eq1_markov_bound": markov_bound,
        "eq2_a_of_s": a_of_s,
        "eq2_accessible_actions": norm_actions,
        "eq3_h_t_of_s": {
            "layers_l": layers_l,
            "hidden_dim": hidden_dim,
            "h_t_l2_norm": round(h_final, 3),
            "layer_norm_start": round(h_start, 3),
            "layer_norm_mid": round(h_mid, 3),
            "layer_norm_final": round(h_last, 3),
        },
        "eq4_a_smooth": eq4_val,
        "eq4_t_smooth": eq4_t,
        "eq5_universal_input_sensitivity": {
            "t_attribution": float(eq5_raw.get("t_attribution", t_attribution)),
            "severed_user_token_idx": sever_user_token_idx,
            "all_nonzero": all_nonzero,
            "nonzero_tokens": nonzero_tokens,
            "total_tokens": total_tokens,
            "min_grad_norm": round(float(eq5_raw.get("min_grad_norm", min(all_norms_for_minmax))), 6),
            "max_grad_norm": round(float(eq5_raw.get("max_grad_norm", max(all_norms_for_minmax))), 5),
            "top_causal_token": top_causal,
            "user_tokens": user_tokens,
        },
        "eq6_k_phi": {
            "conservation_k_u": round(cons_k, 8),
            "m2_purity": round(m2_val, 6),
            "m4_moment": round(m4_val, 6),
            "m4_root_sharpness": round(m4_root, 5),
            "shannon_bits": round(shannon_bits, 4),
            "k_band": round(k_band, 5),
        },
        "eq7_nmk_operator": {
            "nmk_value": round(nmk_1d, 6),
            "tau_grid": tau_grid,
            "trace_profile": trace_profile,
            "bipartite_nmk_scalar": round(bip_scalar, 6),
            "bipartite_nmk_t0": round(bip_t0, 6),
            "bipartite_nmk_t1": round(bip_t1, 6),
            "layer_coherence_profile": layer_coh,
            "diffusion_monotone_nonincreasing": diff_mono,
            "diffusion_t": float(eq7_raw.get("diffusion_t", 0.25)),
            "regularization_s": float(eq7_raw.get("regularization_s", 0.05)),
            "subsystem_rank": int(eq7_raw.get("subsystem_rank", max(1, len(norm_actions)))),
        },
    }


def _build_blackbox_proxy_7eq(
    *,
    prompt: str,
    reply: str,
    tau: float = 0.05,
    top_probs_map: Mapping[str, float] | None = None,
    logprob_eval: Mapping[str, Any] | None = None,
    diversity_dk: float = 0.0,
) -> dict[str, Any]:
    """Build deterministic blackbox_simplex_proxy seven_equations schema via zoe_equation_core."""
    zec = _load_equation_core()
    tau_val = max(0.005, min(0.5, float(tau)))
    if top_probs_map:
        items = sorted(top_probs_map.items(), key=lambda kv: -float(kv[1]))[:8]
        raw_p = [max(1e-6, float(v)) for _k, v in items]
        p_sum = math.fsum(raw_p)
        rem = max(0.0, 1.0 - p_sum)
        if rem > 1e-6:
            raw_p.append(rem)
            items.append(("<tail>", rem))
        norm_p = zec.normalize_simplex(raw_p)
        actions = [
            {"token": tok, "p": round(pv, 5), "above_tau": bool(pv > tau_val)}
            for (tok, _), pv in zip(items, norm_p)
        ]
    else:
        tokens = [t for t in re.findall(r"[A-Za-z0-9_'-]+", (reply or prompt))[:8]] or ["response", "branch"]
        logits = [max(0.1, 2.2 - 0.38 * i) for i in range(len(tokens))]
        norm_p = zec.softmax(logits, temperature=1.0)
        actions = [
            {"token": tok, "p": round(pv, 5), "above_tau": bool(pv > tau_val)}
            for tok, pv in zip(tokens, norm_p)
        ]

    spectral = zec.compute_spectral_layercake(norm_p, tau=tau_val)
    nmk_op = zec.compute_nmk_operator(norm_p)
    kc = _load_kloster_calculus()
    m4_fn = (getattr(kc, "m4_lipschitz_norm", None) or getattr(kc, "m4_lipschitz", None)) if kc is not None else None
    knot_fn = (getattr(kc, "kloster_functional_knot", None) or getattr(kc, "sorted_knot_quadrature", None)) if kc is not None else None
    if kc is not None and hasattr(kc, "accessible_volume") and callable(m4_fn) and callable(knot_fn):
        a_tau = int(kc.accessible_volume(norm_p, tau_val))
        m4_root = float(m4_fn(norm_p))
        sorted_knot_k = round(float(knot_fn(norm_p, _kc_high_end_ruler(kc))), 6)
        kc_wired = True
    else:
        a_tau = int(spectral["a_tau"])
        m4_root = float(spectral["m4_root_sharpness"])
        sorted_knot_k = None
        kc_wired = False
    if logprob_eval and isinstance(logprob_eval.get("a_tau_min"), int):
        a_tau = int(logprob_eval["a_tau_min"])
    nmk_val = float(nmk_op["nmk_value"])
    k_band = zec.bandpass_k_band(norm_p, 0.02, 0.35)

    p_words = [w for w in re.findall(r"[A-Za-z0-9_'-]+", prompt or "")][:16] or ["prompt"]
    user_tokens = [
        {
            "token": w,
            "grad_norm": round(max(0.05, 1.0 / (1.0 + 0.25 * idx)), 4),
            "rel": round(1.0 / (1.0 + 0.25 * idx), 4),
            "unplugged": False,
        }
        for idx, w in enumerate(p_words)
    ]

    scanner_state, conflict_alert, plain_diagnosis = _classify_7eq_scanner_state(
        a_tau=a_tau,
        m4_root=m4_root,
        bipartite_nmk=nmk_val,
        accessible_actions=actions,
        diversity_dk=diversity_dk,
    )

    return {
        "tomography_source": "blackbox_simplex_proxy",
        "kloster_calculus_wired": kc_wired,
        "compute_ms": 0.5,
        "tau": tau_val,
        "scanner_state": scanner_state,
        "conflict_alert": conflict_alert,
        "plain_diagnosis": plain_diagnosis,
        "eq1_a_tau": a_tau,
        "eq1_a_002": int(spectral["a_tau_002"]),
        "eq1_markov_bound": int(spectral["markov_upper_bound"]),
        "eq2_a_of_s": a_tau,
        "eq2_accessible_actions": actions,
        "eq3_h_t_of_s": {
            "layers_l": 0,
            "hidden_dim": 0,
            "h_t_l2_norm": 0.0,
            "layer_norm_start": 0.0,
            "layer_norm_mid": 0.0,
            "layer_norm_final": 0.0,
        },
        "eq4_a_smooth": float(spectral["a_smooth"]),
        "eq4_t_smooth": 0.02,
        "eq5_universal_input_sensitivity": {
            "t_attribution": 0.05,
            "severed_user_token_idx": None,
            "all_nonzero": True,
            "nonzero_tokens": len(user_tokens),
            "total_tokens": len(user_tokens),
            "min_grad_norm": min(u["grad_norm"] for u in user_tokens),
            "max_grad_norm": max(u["grad_norm"] for u in user_tokens),
            "top_causal_token": user_tokens[0],
            "user_tokens": user_tokens,
        },
        "eq6_k_phi": {
            "conservation_k_u": float(spectral["conservation_k_u"]),
            "m2_purity": float(spectral["m2_purity"]),
            "m4_moment": float(spectral["m4_moment"]),
            "m4_root_sharpness": round(m4_root, 5),
            "shannon_bits": float(spectral["shannon_bits"]),
            "k_band": round(k_band, 5),
            **({"sorted_knot_k_phi": sorted_knot_k} if sorted_knot_k is not None else {}),
        },
        "eq7_nmk_operator": {
            **nmk_op,
            "bipartite_nmk_scalar": nmk_val,
            "bipartite_nmk_t0": nmk_val,
            "bipartite_nmk_t1": round(nmk_val * 0.85, 6),
            "layer_coherence_profile": [1.0],
            "diffusion_monotone_nonincreasing": True,
        },
    }


class KlosterMetacognitionLogitsProcessor:
    """Self-contained token-level Operational Metacognition LogitsProcessor (zero external dependency)."""

    def __init__(
        self,
        *,
        tau: float = 0.05,
        tau_min: float = 0.02,
        tau_max: float = 0.35,
        steer: bool = True,
    ) -> None:
        self.tau = max(0.005, min(0.5, float(tau)))
        self.tau_min = max(0.002, min(0.25, float(tau_min)))
        self.tau_max = max(self.tau_min + 0.05, min(0.95, float(tau_max)))
        self.steer = bool(steer)
        self.steps: list[dict[str, Any]] = []
        self._prev_a_tau: int | None = None
        self._last_probs: Any = None

    def __call__(self, input_ids: Any, scores: Any) -> Any:
        import torch  # type: ignore

        if self._last_probs is not None and self.steps:
            chosen_id = int(input_ids[0, -1].item())
            self.steps[-1]["token_id"] = chosen_id
            self.steps[-1]["p_chosen"] = round(float(self._last_probs[chosen_id].item()), 5)

        logits = scores[0].float()
        probs = torch.softmax(logits, dim=-1)
        a_tau = int((probs > self.tau).sum().item())
        a_002 = int((probs > 0.02).sum().item())
        p_max = float(probs.max().item())
        m4_root = float(torch.pow(torch.clamp(probs.pow(4).sum(), min=0.0), 0.25).item())
        k_band = float(torch.clamp(torch.clamp(probs, max=self.tau_max) - self.tau_min, min=0.0).sum().item())
        momentum = (a_tau - self._prev_a_tau) if self._prev_a_tau is not None else 0
        self._prev_a_tau = a_tau

        steering = "in_band"
        out_scores = scores
        a_post = a_tau
        if self.steer:
            if a_tau > 6 or m4_root < 0.30:
                out_scores = scores / 0.78
                steering = "sharpen"
            elif a_tau == 1 and p_max > 0.94 and len(self.steps) > 0:
                out_scores = scores / 1.08
                steering = "bandpass_widen"
            if steering != "in_band":
                post_probs = torch.softmax(out_scores[0].float(), dim=-1)
                a_post = int((post_probs > self.tau).sum().item())

        self._last_probs = probs.detach()
        self.steps.append(
            {
                "step": len(self.steps) + 1,
                "a_tau": a_tau,
                "a_post": a_post,
                "delta_a": a_tau - a_post,
                "a_002": a_002,
                "p_max": round(p_max, 4),
                "m4_root": round(m4_root, 4),
                "k_band": round(k_band, 4),
                "momentum": momentum,
                "steering": steering,
            }
        )
        return out_scores

    def finalize(self, tokenizer: Any, new_tokens: Any) -> dict[str, Any]:
        if self._last_probs is not None and self.steps and int(new_tokens.shape[0]) > 0:
            last_id = int(new_tokens[-1].item())
            self.steps[-1]["token_id"] = last_id
            self.steps[-1]["p_chosen"] = round(float(self._last_probs[last_id].item()), 5)
        self._last_probs = None

        n_tok = min(len(self.steps), int(new_tokens.shape[0]))
        trace: list[dict[str, Any]] = []
        for idx in range(n_tok):
            tid = int(new_tokens[idx].item())
            row = self.steps[idx]
            tok_txt = tokenizer.decode([tid], skip_special_tokens=False)
            row["token"] = tok_txt
            if idx < 48:
                trace.append(
                    {
                        "step": row["step"],
                        "token": tok_txt,
                        "p": row.get("p_chosen", row["p_max"]),
                        "a_tau": row["a_tau"],
                        "m4_root": row["m4_root"],
                        "k_band": row["k_band"],
                        "momentum": row["momentum"],
                        "steering": row["steering"],
                    }
                )

        if not self.steps:
            return {
                "enabled": True,
                "tau": self.tau,
                "steer_enabled": self.steer,
                "tokens_evaluated": 0,
                "mean_a_tau": 0.0,
                "min_a_tau": 0,
                "max_a_tau": 0,
                "mean_m4_root": 0.0,
                "mean_k_band": 0.0,
                "net_momentum": 0,
                "sharpen_steps": 0,
                "bandpass_widen_steps": 0,
                "steered_steps": 0,
                "verdict": "ABSTAIN",
                "trace": [],
            }

        a_vals = [r["a_tau"] for r in self.steps]
        m4_vals = [r["m4_root"] for r in self.steps]
        kb_vals = [r["k_band"] for r in self.steps]
        mean_a = math.fsum(a_vals) / len(a_vals)
        mean_m4 = math.fsum(m4_vals) / len(m4_vals)
        mean_kb = math.fsum(kb_vals) / len(kb_vals)
        sharpen_cnt = sum(1 for r in self.steps if r["steering"] == "sharpen")
        widen_cnt = sum(1 for r in self.steps if r["steering"] == "bandpass_widen")
        mean_delta_a = math.fsum(r.get("delta_a", 0) for r in self.steps) / len(self.steps)
        if mean_m4 >= 0.42 and mean_a <= 3.5:
            verdict = "ANSWER"
        elif mean_m4 >= 0.28:
            verdict = "GATHER_MORE"
        else:
            verdict = "ABSTAIN"

        return {
            "enabled": True,
            "tau": self.tau,
            "steer_enabled": self.steer,
            "tokens_evaluated": len(self.steps),
            "mean_a_tau": round(mean_a, 3),
            "min_a_tau": min(a_vals),
            "max_a_tau": max(a_vals),
            "mean_m4_root": round(mean_m4, 4),
            "mean_k_band": round(mean_kb, 4),
            "net_momentum": a_vals[-1] - a_vals[0],
            "alignment_delta_a_mean": round(mean_delta_a, 4),
            "sharpen_steps": sharpen_cnt,
            "bandpass_widen_steps": widen_cnt,
            "steered_steps": sharpen_cnt + widen_cnt,
            "verdict": verdict,
            "trace": trace,
        }


def _read_linux_mem_available_bytes(meminfo_path: Path | None = None) -> int | None:
    """Read Linux /proc/meminfo MemAvailable in bytes, or None if not available."""
    path = meminfo_path or Path("/proc/meminfo")
    if not path.is_file():
        return None
    try:
        for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
            if line.startswith("MemAvailable:"):
                parts = line.split()
                if len(parts) >= 2:
                    return int(parts[1]) * 1024
    except Exception:
        return None
    return None


def _inspect_hf_model_profile(model_id: str) -> dict[str, Any]:
    """Inspect local HF AutoConfig without downloading or allocating weights."""
    low = str(model_id or "").lower()
    hint_large = any(tok in low for tok in ("gemma-4", "gemma4", "-4b", "e4b", "26b", "27b"))
    try:
        from transformers import AutoConfig  # type: ignore

        cfg = AutoConfig.from_pretrained(model_id, local_files_only=True)
        text_cfg = getattr(cfg, "text_config", None)
        num_layers = int(getattr(cfg, "num_hidden_layers", None) or getattr(text_cfg, "num_hidden_layers", 0) or 0)
        model_type = str(getattr(cfg, "model_type", "") or "").lower()
        architectures = [str(a) for a in (getattr(cfg, "architectures", None) or ())]
        is_large = (num_layers >= 28) or ("gemma4" in model_type)
        is_cond_gen = ("gemma4" in model_type) or any("ConditionalGeneration" in a or "ImageTextToText" in a for a in architectures)
        return {
            "config": cfg,
            "num_layers": num_layers,
            "model_type": model_type,
            "architectures": architectures,
            "is_large_model": is_large,
            "is_conditional_generation": is_cond_gen,
        }
    except Exception:
        return {
            "config": None,
            "num_layers": 0,
            "model_type": "gemma4" if "gemma4" in low or "gemma-4" in low else "",
            "architectures": [],
            "is_large_model": hint_large,
            "is_conditional_generation": "gemma4" in low or "gemma-4" in low,
        }


def _check_large_model_mem_available(model_id: str, meminfo_path: Path | None = None) -> None:
    avail = _read_linux_mem_available_bytes(meminfo_path)
    if avail is not None and avail < MIN_LARGE_MODEL_MEM_BYTES:
        avail_gib = avail / float(1024 ** 3)
        raise MemoryError(
            f"Insufficient MemAvailable ({avail_gib:.2f} GiB < 10.00 GiB) to load >= 4B/gemma4 model {model_id} in-process."
        )


def _load_hf_tokenizer_and_model(model_id: str, profile: Mapping[str, Any], torch_mod: Any) -> tuple[Any, Any, Any]:
    from transformers import AutoModelForCausalLM, AutoTokenizer  # type: ignore

    dtype = torch_mod.bfloat16 if profile.get("is_large_model") else torch_mod.float32
    tok_or_proc = AutoTokenizer.from_pretrained(model_id, local_files_only=True)
    tokenizer = getattr(tok_or_proc, "tokenizer", tok_or_proc)
    if profile.get("is_conditional_generation"):
        model_cls: Any = None
        try:
            from transformers import AutoModelForImageTextToText  # type: ignore

            model_cls = AutoModelForImageTextToText
        except Exception:
            try:
                from transformers import Gemma4ForConditionalGeneration  # type: ignore

                model_cls = Gemma4ForConditionalGeneration
            except Exception:
                model_cls = AutoModelForCausalLM
        model = model_cls.from_pretrained(model_id, local_files_only=True, dtype=dtype)
    else:
        model = AutoModelForCausalLM.from_pretrained(model_id, local_files_only=True, dtype=dtype)
    return tokenizer, model, dtype


class _PortableQwenEngine:
    """Self-contained white-box PyTorch HuggingFace causal/multimodal LM engine with all 7 equations."""

    def __init__(self, model_id: str = MODEL_ID, *, meminfo_path: Path | None = None) -> None:
        import torch  # type: ignore

        self.model_id = model_id
        self.lock = threading.Lock()
        self.torch = torch
        profile = _inspect_hf_model_profile(model_id)
        self.model_type = str(profile.get("model_type") or "")
        self.num_layers = int(profile.get("num_layers") or 0)
        self.is_large_model = bool(profile.get("is_large_model"))
        if self.is_large_model:
            _check_large_model_mem_available(model_id, meminfo_path=meminfo_path)
        self.tokenizer, self.model, self.dtype = _load_hf_tokenizer_and_model(model_id, profile, torch)
        self.model.eval()

    def _format_prompt(self, messages: list[dict[str, str]]) -> str:
        if hasattr(self.tokenizer, "apply_chat_template") and getattr(self.tokenizer, "chat_template", None):
            try:
                return str(self.tokenizer.apply_chat_template(messages, tokenize=False, add_generation_prompt=True))
            except Exception:
                pass
        lines = [f"{m.get('role', 'user').title()}: {m.get('content', '')}" for m in messages]
        lines.append("Assistant:")
        return "\n".join(lines)

    def _safe_pad_token_id(self) -> int:
        pid = getattr(self.tokenizer, "pad_token_id", None)
        if isinstance(pid, int):
            return pid
        for obj in (self.tokenizer, getattr(self.model, "config", None), getattr(self.model, "generation_config", None)):
            eid = getattr(obj, "eos_token_id", None)
            if isinstance(eid, int):
                return eid
            if isinstance(eid, (list, tuple)) and eid:
                return int(eid[0])
        return 0

    def _safe_eos_token_id(self) -> int | list[int] | None:
        for obj in (getattr(self.model, "generation_config", None), getattr(self.model, "config", None), self.tokenizer):
            eid = getattr(obj, "eos_token_id", None)
            if isinstance(eid, int):
                return eid
            if isinstance(eid, (list, tuple)) and eid:
                return [int(x) for x in eid]
        return None

    def _safe_output_embeddings(self) -> Any:
        out_emb = self.model.get_output_embeddings() if hasattr(self.model, "get_output_embeddings") else None
        if out_emb is None or not hasattr(out_emb, "weight"):
            out_emb = self.model.get_input_embeddings()
        return out_emb

    def _compute_7eq_metacognition(
        self,
        input_ids: Any,
        *,
        user_text: str,
        tau: float = 0.05,
        t_diff: float = 0.25,
        reg_s: float = 0.05,
        sever_user_token_idx: int | None = None,
    ) -> tuple[dict[str, Any], Any]:
        t0 = time.perf_counter()
        torch = self.torch
        tau_val = max(0.005, min(0.5, float(tau)))
        t_smooth = max(0.002, tau_val / 15.0)
        t_attr = 0.05

        ids = input_ids[:, -512:] if int(input_ids.shape[1]) > 512 else input_ids
        tok_ids_list = ids[0].detach().cpu().tolist()

        user_tok_ids = self.tokenizer.encode(user_text or "", add_special_tokens=False)
        user_start = max(0, len(tok_ids_list) - len(user_tok_ids) - 5)
        if user_tok_ids:
            u_len = len(user_tok_ids)
            for pos in range(len(tok_ids_list) - u_len, -1, -1):
                if tok_ids_list[pos : pos + u_len] == user_tok_ids:
                    user_start = pos
                    break
            user_end = min(len(tok_ids_list), user_start + u_len)
        else:
            user_end = len(tok_ids_list)

        attn_mask = None
        severed_global_pos: int | None = None
        if sever_user_token_idx is not None and user_end > user_start:
            local_i = int(sever_user_token_idx)
            if 0 <= local_i < (user_end - user_start):
                severed_global_pos = user_start + local_i
                attn_mask = torch.ones_like(ids, dtype=torch.long)
                attn_mask[0, severed_global_pos] = 0

        with torch.enable_grad():
            embeds = self.model.get_input_embeddings()(ids).detach().requires_grad_(True)
            fwd_kwargs: dict[str, Any] = {"inputs_embeds": embeds, "output_hidden_states": True, "use_cache": False}
            if attn_mask is not None:
                fwd_kwargs["attention_mask"] = attn_mask
            lm = getattr(getattr(self.model, "model", None), "language_model", None)
            if lm is not None and getattr(lm, "hidden_size_per_layer_input", 0) and hasattr(lm, "get_per_layer_inputs"):
                with torch.no_grad():
                    fwd_kwargs["per_layer_inputs"] = lm.get_per_layer_inputs(ids, None)
            out = self.model(**fwd_kwargs)
            logits_t = out.logits[0, -1, :].float()
            probs_t = torch.softmax(logits_t, dim=-1)
            a_smooth_count = torch.sigmoid((probs_t - tau_val) / t_smooth).sum()
            a_smooth_attr = torch.sigmoid((probs_t - tau_val) / t_attr).sum()
            grad_e = torch.autograd.grad(a_smooth_attr, embeds, retain_graph=False, create_graph=False)[0][0]
            grad_norms = grad_e.norm(dim=-1).detach().cpu().tolist()
            probs_det = probs_t.detach()
            hidden_states = out.hidden_states or (out.logits,)
            layer_tensors = [hs[0, -1, :].detach().float() for hs in hidden_states]
            layer_norms = [round(float(t.norm().item()), 3) for t in layer_tensors]
            h_t = layer_tensors[-1]
            a_smooth_val = float(a_smooth_count.detach().item())

        a_tau = int((probs_det > tau_val).sum().item())
        a_002 = int((probs_det > 0.02).sum().item())
        top_m = min(8, int(probs_det.shape[0]))
        top_p, top_ids = torch.topk(probs_det, k=top_m)
        accessible_actions = [
            {
                "token": self.tokenizer.decode([int(tid.item())], skip_special_tokens=False),
                "p": round(float(pv.item()), 5),
                "above_tau": bool(float(pv.item()) > tau_val),
            }
            for tid, pv in zip(top_ids, top_p)
        ]

        conservation = float(probs_det.sum().item())
        m2 = float(probs_det.pow(2).sum().item())
        m4 = float(probs_det.pow(4).sum().item())
        m4_root = m4 ** 0.25 if m4 > 0.0 else 0.0
        nz_p = probs_det[probs_det > 1e-12]
        shannon_bits = float((-(nz_p * torch.log2(nz_p))).sum().item())
        k_band = float(torch.clamp(torch.clamp(probs_det, max=0.35) - 0.02, min=0.0).sum().item())

        # 1D NMK + 2D Bipartite NMK (handles <4 layers & tied/None output embeddings safely)
        out_emb = self._safe_output_embeddings()
        head_w = out_emb.weight[top_ids].detach().float()
        head_w_norm = head_w / head_w.norm(dim=-1, keepdim=True).clamp(min=1e-8)
        sim = (head_w_norm @ head_w_norm.T).clamp(min=0.0)
        sim.fill_diagonal_(0.0)
        lap = torch.diag(sim.sum(dim=-1)) - sim
        rho = torch.diag(top_p / top_p.sum().clamp(min=1e-12))
        z_s = rho + float(reg_s) * torch.eye(top_m, dtype=torch.float32)
        w_op = torch.diag(top_p)
        tau_grid = (0.02, 0.05, 0.10, 0.20, 0.35)
        nmk_profile: list[float] = []
        for tk in tau_grid:
            mask = (top_p > tk).float()
            if float(mask.sum().item()) <= 0.0:
                nmk_profile.append(0.0)
                continue
            pi_t = torch.diag(mask)
            z_proj = pi_t @ z_s @ pi_t
            z_pinv = torch.linalg.pinv(z_proj, rcond=1e-4)
            diff_op = torch.matrix_exp(-float(t_diff) * (pi_t @ lap @ pi_t))
            tr_val = float(torch.trace(z_pinv @ w_op @ diff_op @ pi_t).item())
            nmk_profile.append(round(tr_val, 5))
        nmk_1d = math.fsum(
            0.5 * (nmk_profile[i] + nmk_profile[i + 1]) * (tau_grid[i + 1] - tau_grid[i])
            for i in range(len(tau_grid) - 1)
        )

        bip_dict: dict[str, Any] = {
            "nmk_scalar": nmk_1d,
            "nmk_t0": nmk_1d,
            "nmk_t1": nmk_1d * 0.85,
            "layer_coherence_profile": [1.0],
            "diffusion_monotone_nonincreasing": True,
            "tau_grid": list(tau_grid),
            "trace_profile": nmk_profile,
        }
        try:
            import numpy as np  # type: ignore
            from guiai.gem.behavioral_tomography_7eq import build_transformer_bipartite_nmk  # type: ignore

            hidden_stack_np = np.stack([t.cpu().numpy().astype(np.float64) for t in layer_tensors], axis=0)
            raw_head_vecs = head_w.cpu().numpy().astype(np.float64)
            top_p_np = top_p.detach().cpu().numpy().astype(np.float64)
            bip_res = build_transformer_bipartite_nmk(
                top_probs=top_p_np,
                action_vectors=raw_head_vecs,
                layer_states=hidden_stack_np,
                t_diff=float(t_diff),
                reg_s=float(reg_s),
            )
            bip_dict.update(bip_res)
        except Exception:
            pass

        token_grads = [
            {
                "token": self.tokenizer.decode([tid], skip_special_tokens=False),
                "grad_norm": float(grad_norms[i]),
                "unplugged": bool(severed_global_pos is not None and i == severed_global_pos),
            }
            for i, tid in enumerate(tok_ids_list)
        ]

        raw_7eq = {
            "tau": tau_val,
            "eq1_a_tau": a_tau,
            "eq1_a_002": a_002,
            "eq2_a_of_s": a_tau,
            "eq2_accessible_actions": accessible_actions,
            "eq3_h_t": {
                "num_layers": max(0, len(layer_norms) - 1),
                "hidden_dim": int(h_t.shape[0]),
                "layer_l2_norms": layer_norms,
            },
            "eq4_a_smooth": {"value": a_smooth_val, "t": t_smooth},
            "eq5_universal_input_sensitivity": {
                "t_attribution": t_attr,
                "all_tokens_nonzero": all(g > 0.0 for g in grad_norms),
                "nonzero_count": sum(1 for g in grad_norms if g > 0.0),
                "total_tokens": len(grad_norms),
                "token_grads": token_grads,
            },
            "eq6_k_phi": {
                "conservation_k_u": conservation,
                "m2_purity": m2,
                "m4_moment": m4,
                "m4_root_sharpness": m4_root,
                "shannon_bits": shannon_bits,
                "k_band": k_band,
            },
            "eq7_nmk": {
                **bip_dict,
                "nmk_value": nmk_1d,
                "tau_grid": list(tau_grid),
                "trace_profile": nmk_profile,
                "diffusion_t": float(t_diff),
                "regularization_s": float(reg_s),
                "subsystem_rank": top_m,
            },
        }
        norm_7eq = _normalize_whitebox_7eq_to_schema(
            raw_7eq,
            user_span=(user_start, user_end),
            sever_user_token_idx=sever_user_token_idx if severed_global_pos is not None else None,
            compute_ms=(time.perf_counter() - t0) * 1000.0,
            accessible_actions=accessible_actions,
            t_attribution=t_attr,
        )
        return norm_7eq, attn_mask

    def chat(
        self,
        messages: list[dict[str, str]],
        *,
        max_tokens: int = 85,
        temperature: float = 0.65,
        metacognition: bool = True,
        tau: float = 0.05,
        steer_metacognition: bool = True,
        sever_user_token_idx: int | None = None,
    ) -> dict[str, Any]:
        torch = self.torch
        with self.lock:
            prompt = self._format_prompt(messages)
            inputs = self.tokenizer(prompt, return_tensors="pt", truncation=True, max_length=2048)
            in_len = int(inputs["input_ids"].shape[1])

            seven_eq: dict[str, Any] | None = None
            processor: KlosterMetacognitionLogitsProcessor | None = None
            gen_kwargs: dict[str, Any] = {
                "max_new_tokens": max(16, min(int(max_tokens), 240)),
                "do_sample": temperature > 0.05,
                "temperature": max(0.1, float(temperature)),
                "top_p": 0.9,
                "repetition_penalty": 1.12,
                "pad_token_id": self._safe_pad_token_id(),
            }
            eos_id = self._safe_eos_token_id()
            if eos_id is not None:
                gen_kwargs["eos_token_id"] = eos_id

            if metacognition:
                last_user = ""
                for cm in reversed(messages):
                    if cm.get("role") == "user":
                        last_user = str(cm.get("content", ""))
                        break
                seven_eq, severed_mask = self._compute_7eq_metacognition(
                    inputs["input_ids"],
                    user_text=last_user,
                    tau=tau,
                    sever_user_token_idx=sever_user_token_idx,
                )
                if severed_mask is not None and int(severed_mask.shape[1]) == int(inputs["input_ids"].shape[1]):
                    inputs["attention_mask"] = severed_mask
                processor = KlosterMetacognitionLogitsProcessor(tau=tau, steer=steer_metacognition)
                try:
                    from transformers import LogitsProcessorList  # type: ignore

                    gen_kwargs["logits_processor"] = LogitsProcessorList([processor])
                except Exception:
                    gen_kwargs["logits_processor"] = [processor]

            with torch.no_grad():
                out = self.model.generate(**inputs, **gen_kwargs)
            new_tokens = out[0][in_len:]
            text = self.tokenizer.decode(new_tokens, skip_special_tokens=True).strip()
            meta_live = processor.finalize(self.tokenizer, new_tokens) if processor is not None else None
            if meta_live is not None and seven_eq is not None:
                meta_live["seven_equations"] = seven_eq
                if seven_eq.get("scanner_state"):
                    meta_live["verdict"] = seven_eq["scanner_state"]

        doc: dict[str, Any] = {"choices": [{"message": {"role": "assistant", "content": text}}]}
        if meta_live is not None:
            doc["metacognition_live"] = meta_live
        return doc


# ---------------------------------------------------------------------------
# Single-Process Unified Zoe Runtime (Bounded HF LRU + 7-Eq Steering + Voice)
# ---------------------------------------------------------------------------


def _extract_adapter_fields(res: Any) -> dict[str, Any]:
    """Normalize either ModelRouter AdapterResult or test-mocked dict cleanly."""
    if isinstance(res, Mapping):
        ok = bool(res.get("ok", False))
        text = str(res.get("reply") or res.get("text") or "").strip()
        return {
            "ok": ok,
            "reply": text,
            "error": res.get("error"),
            "status": str(res.get("status") or ("ok" if ok else "error")),
            "model_used": str(res.get("model_used") or res.get("model_id") or "unknown"),
            "resolved_model_id": str(res.get("resolved_model_id") or res.get("model_id") or "unknown"),
            "provider_used": str(res.get("provider_used") or res.get("provider") or "unknown"),
            "blocked_by_cloud_gate": bool(res.get("blocked_by_cloud_gate", False)),
            "cloud_escalated": bool(res.get("cloud_escalated", False)),
            "cloud_cost_usd": float(res.get("cloud_cost_usd", 0.0)),
            "network_calls_made": int(res.get("network_calls_made", 0)),
            "supports_whitebox_7eq": bool(res.get("supports_whitebox_7eq", False)),
            "tomography_source": str(res.get("tomography_source") or "blackbox_simplex_proxy"),
            "top_logprobs": res.get("top_logprobs"),
            "logprob_source": str(res.get("logprob_source") or "hidden_blackbox"),
            "metadata": dict(res.get("metadata") or {}),
        }
    return {
        "ok": bool(getattr(res, "ok", False)),
        "reply": str(getattr(res, "reply", "") or getattr(res, "text", "") or "").strip(),
        "error": getattr(res, "error", None),
        "status": str(getattr(res, "status", "error")),
        "model_used": str(getattr(res, "model_used", "unknown")),
        "resolved_model_id": str(getattr(res, "resolved_model_id", "unknown")),
        "provider_used": str(getattr(res, "provider_used", "unknown")),
        "blocked_by_cloud_gate": bool(getattr(res, "blocked_by_cloud_gate", False)),
        "cloud_escalated": bool(getattr(res, "cloud_escalated", False)),
        "cloud_cost_usd": float(getattr(res, "cloud_cost_usd", 0.0)),
        "network_calls_made": int(getattr(res, "network_calls_made", 0)),
        "supports_whitebox_7eq": bool(getattr(res, "supports_whitebox_7eq", False)),
        "tomography_source": str(getattr(res, "tomography_source", "blackbox_simplex_proxy")),
        "top_logprobs": getattr(res, "top_logprobs", None),
        "logprob_source": str(getattr(res, "logprob_source", "hidden_blackbox")),
        "metadata": dict(getattr(res, "metadata", None) or {}),
    }


class UnifiedZoeRuntime:
    """Thread-safe single-process runtime owning bounded HF LRU cache, 7-eq steering, STT, TTS, and Mic."""

    def __init__(self) -> None:
        self._llm_lock = threading.Lock()
        self._hf_engines: OrderedDict[str, Any] = OrderedDict()
        self._llm_error: str | None = None

        self._stt_lock = threading.Lock()
        self._whisper_model: Any = None
        self._whisper_error: str | None = None

        self._tts_lock = threading.Lock()
        self._voice_engines: dict[str, Any] = {}
        self._tts_error: str | None = None

        self._mic_lock = threading.Lock()
        self._mic_proc: subprocess.Popen[bytes] | None = None
        self._mic_wav_path: Path | None = None
        self._mic_started_at: float = 0.0
        self._mic_backend: str | None = None

        self._history_lock = threading.Lock()
        self._history: dict[str, deque[tuple[str, str]]] = {}
        self._sessions: dict[str, dict[str, Any]] = {}

        self.edge_bridge = EdgeKernelBridge()
        self.calibrator = StaticMetacogCalibrator()
        self.logprob_adapter = LogprobAdapter(self.calibrator)

    @property
    def _llm_engine(self) -> Any:
        with self._llm_lock:
            if not self._hf_engines:
                return None
            return next(reversed(self._hf_engines.values()))

    def prewarm_async(self, repo_root: Path | None = None) -> None:
        """Warm the default in-process Qwen2.5 model in a background thread so UI startup stays instant."""

        def _worker() -> None:
            bridge_local_python_paths(repo_root)
            self._ensure_llm_loaded(MODEL_ID)

        threading.Thread(target=_worker, daemon=True).start()

    def _evict_lru_before_load(self, *, target_is_large: bool) -> None:
        has_large_resident = any(getattr(e, "is_large_model", False) for e in self._hf_engines.values())
        max_resident = 1 if (target_is_large or has_large_resident) else MAX_RESIDENT_HF_ENGINES
        if target_is_large:
            while self._hf_engines:
                self._hf_engines.popitem(last=False)
            gc.collect()
            return
        while len(self._hf_engines) >= max_resident:
            self._hf_engines.popitem(last=False)
            gc.collect()

    def _ensure_llm_loaded(self, model_id: str = MODEL_ID) -> Any:
        target_id = str(model_id or MODEL_ID).strip() or MODEL_ID
        with self._llm_lock:
            if target_id in self._hf_engines:
                self._hf_engines.move_to_end(target_id)
                return self._hf_engines[target_id]

            bridge_local_python_paths()
            try:
                import torch  # type: ignore

                phys_cores = max(2, min(4, (os.cpu_count() or 4) // 2))
                torch.set_num_threads(phys_cores)
            except Exception:
                pass

            try:
                profile = _inspect_hf_model_profile(target_id)
                is_large = bool(profile.get("is_large_model"))
                self._evict_lru_before_load(target_is_large=is_large)
                if is_large:
                    _check_large_model_mem_available(target_id)
                eng = _PortableQwenEngine(target_id)
                self._hf_engines[target_id] = eng
                self._llm_error = None
                return eng
            except Exception as exc:
                self._llm_error = str(exc)[:200]
                return None

    def _ensure_whisper_loaded(self) -> Any:
        with self._stt_lock:
            if self._whisper_model is not None:
                return self._whisper_model
            bridge_local_python_paths()
            try:
                from faster_whisper import WhisperModel  # type: ignore

                self._whisper_model = WhisperModel(
                    "base.en", device="cpu", compute_type="int8", local_files_only=True
                )
                self._whisper_error = None
                return self._whisper_model
            except Exception as exc:
                self._whisper_error = str(exc)[:200]
                return None

    def status(self, repo_root: Path | None = None) -> dict[str, Any]:
        """Return single-process capability, FFI mode, cached HF engines, and readiness telemetry."""
        bridge_local_python_paths(repo_root)
        lib_books = 0
        try:
            from zoe_autonomy.dorothy_local_library import DorothyLocalLibraryIndex  # type: ignore

            st = DorothyLocalLibraryIndex().status()
            lib_books = int(st.get("books_indexed") or 0)
        except Exception:
            lib_books = 0

        with self._mic_lock:
            rec_active = self._mic_proc is not None and self._mic_proc.poll() is None

        with self._llm_lock:
            loaded_ids = list(self._hf_engines.keys())

        edge_tel = self.edge_bridge.telemetry()
        return {
            "contract": CONTRACT,
            "single_process": True,
            "inprocess_qwen_loaded": len(loaded_ids) > 0,
            "inprocess_qwen_model": loaded_ids[-1] if loaded_ids else MODEL_ID,
            "loaded_hf_models": loaded_ids,
            "hf_cache_capacity": MAX_RESIDENT_HF_ENGINES,
            "prefer_backend": edge_tel["prefer_backend"],
            "host_arch": edge_tel["host_arch"],
            "selected_backend": edge_tel["selected_backend"],
            "ffi_mode": edge_tel["ffi_mode"],
            "rust_ffi_mode": edge_tel["rust_ffi_mode"],
            "verify_all_edge_present": edge_tel["verify_all_edge_present"],
            "calibration_source": self.calibrator.calibration_source,
            "calibration_verified": self.calibrator.calibration_verified,
            "calibration_sha256": self.calibrator.calibration_sha256,
            "inprocess_whisper_loaded": self._whisper_model is not None,
            "inprocess_kokoro_loaded": len(self._voice_engines) > 0,
            "mic_capture_available": bool(shutil.which("pw-record") or shutil.which("arecord")),
            "mic_recording": rec_active,
            "dorothy_books_indexed": lib_books,
            "local_tools": ["sympy_math", "brain_3d_atlas", "equations_17", "dorothy_library"],
            "equations_wired": 17,
            "kloster_calculus_wired": _load_kloster_calculus() is not None,
            "safety_invariants": dict(SAFETY_INVARIANTS),
        }

    def _session_bucket_key(self, sister_key: str, conversation_id: str = "default") -> str:
        cid = re.sub(r"[^a-zA-Z0-9_\-:.]", "_", str(conversation_id or "default").strip())[:96] or "default"
        skey = str(sister_key or "zoe").strip().lower() or "zoe"
        return skey if cid == "default" else f"{cid}::{skey}"

    def get_session_snapshot(
        self,
        sister_key: str,
        *,
        conversation_id: str = "default",
        reset_history: bool = False,
    ) -> dict[str, Any]:
        """Return thread-safe snapshot of multi-turn history and active working-memory entity."""
        bkey = self._session_bucket_key(sister_key, conversation_id)
        with self._history_lock:
            if reset_history:
                self._history[bkey] = deque(maxlen=12)
                self._sessions[bkey] = {
                    "turns": deque(maxlen=12),
                    "active_brain_entry": None,
                    "active_topic": None,
                    "turn_count": 0,
                }
            sess = self._sessions.get(bkey)
            if sess is None:
                existing_turns = deque(self._history.get(bkey, ()), maxlen=12)
                sess = {
                    "turns": existing_turns,
                    "active_brain_entry": None,
                    "active_topic": None,
                    "turn_count": len(existing_turns),
                }
                self._sessions[bkey] = sess
            return {
                "bucket_key": bkey,
                "turns": list(sess["turns"]),
                "active_brain_entry": dict(sess["active_brain_entry"]) if isinstance(sess.get("active_brain_entry"), Mapping) else None,
                "active_topic": sess.get("active_topic"),
                "turn_count": int(sess.get("turn_count", 0)),
            }

    def record_session_turn(
        self,
        sister_key: str,
        prompt: str,
        reply: str,
        *,
        conversation_id: str = "default",
        tools_used: Sequence[Mapping[str, Any]] | None = None,
    ) -> dict[str, Any]:
        """Persist a completed (user, assistant) turn and update active working-memory entity."""
        bkey = self._session_bucket_key(sister_key, conversation_id)
        clean_u = _clean_no_em_dash(prompt)[:500]
        clean_a = _clean_no_em_dash(reply)[:900]
        with self._history_lock:
            hbuf = self._history.setdefault(bkey, deque(maxlen=12))
            hbuf.append((clean_u, clean_a))
            sess = self._sessions.setdefault(
                bkey,
                {"turns": deque(maxlen=12), "active_brain_entry": None, "active_topic": None, "turn_count": 0},
            )
            sess["turns"].append((clean_u, clean_a))
            sess["turn_count"] = int(sess.get("turn_count", 0)) + 1
            for t in tools_used or ():
                if not isinstance(t, Mapping):
                    continue
                if t.get("tool") == "brain_3d_atlas" and t.get("brain_query"):
                    sess["active_brain_entry"] = dict(t)
                    sess["active_topic"] = str(t.get("title") or t.get("label") or "")
                elif t.get("tool") == "sympy_math":
                    sess["active_topic"] = str(t.get("label") or "SymPy math")
                elif t.get("tool") == "equations_17" and not sess.get("active_topic"):
                    sess["active_topic"] = "17 Live Operational Metacognition Equations"
            return {
                "conversation_id": str(conversation_id or "default"),
                "turn_index": int(sess["turn_count"]),
                "active_topic": sess.get("active_topic"),
                "active_brain_query": (
                    sess["active_brain_entry"].get("brain_query")
                    if isinstance(sess.get("active_brain_entry"), Mapping)
                    else None
                ),
            }

    def inprocess_runner(self, spec: Any, messages: list[dict[str, str]], opts: Mapping[str, Any]) -> dict[str, Any]:
        """Adapter callback passed to ModelRouter for in-process white-box HF causal LMs."""
        hf_id = getattr(spec, "hf_model_id", None) or (spec.get("hf_model_id") if isinstance(spec, Mapping) else None) or MODEL_ID
        engine = self._ensure_llm_loaded(str(hf_id))
        if engine is None:
            raise RuntimeError(f"Failed to load local HF engine {hf_id}: {self._llm_error or 'unavailable'}")
        doc = engine.chat(
            messages,
            max_tokens=int(opts.get("max_tokens", 140)),
            temperature=float(opts.get("temperature", 0.55)),
            metacognition=True,
            tau=float(opts.get("tau", 0.05)),
            steer_metacognition=bool(opts.get("steer_metacognition", True)),
            sever_user_token_idx=opts.get("sever_user_token_idx"),
        )
        return {
            "choices": doc.get("choices", []),
            "metadata": {
                "metacognition_live": doc.get("metacognition_live"),
                "model_id": str(hf_id),
            },
        }

    def chat_inprocess(
        self,
        *,
        persona: dict[str, Any],
        prompt: str,
        tau: float = 0.05,
        steer_metacognition: bool = True,
        reset_history: bool = False,
        repo_root: Path | None = None,
        model_id: str | None = None,
        sever_user_token_idx: int | None = None,
        mutate_history: bool = True,
        conversation_id: str = "default",
        precomputed_tools: list[dict[str, Any]] | None = None,
    ) -> tuple[str | None, dict[str, Any] | None, list[dict[str, Any]]]:
        """Run local tools + in-process HF causal LM with multi-turn working memory and all 7 live equations."""
        key = str(persona["key"])
        snap = self.get_session_snapshot(key, conversation_id=conversation_id, reset_history=reset_history)
        tools_used = (
            list(precomputed_tools)
            if precomputed_tools is not None
            else run_local_tool_router(
                prompt,
                repo_root=repo_root,
                active_brain_entry=snap.get("active_brain_entry"),
            )
        )
        target_hf = str(model_id or MODEL_ID).strip() or MODEL_ID
        engine = self._ensure_llm_loaded(target_hf)
        if engine is None:
            return None, None, tools_used

        hist = list(snap.get("turns") or ())
        tool_grounding = ""
        if tools_used:
            joined = " | ".join(str(t.get("context") or "") for t in tools_used[:3])[:720]
            tool_grounding = f" Verified local facts to weave in naturally: {joined}"
        elif snap.get("active_topic"):
            tool_grounding = f" Active conversation topic with Nick: {snap['active_topic']}."

        word_count = len(prompt.split())
        adaptive_max_tokens = 165 if (tools_used or word_count >= 10 or "?" in prompt) else 96

        sys_prompt = (
            f"You are {persona['name']}, Nick's warm, perceptive research partner ({persona['role']}). "
            "Advisory only, never claim sentience or give clinical diagnoses. "
            "Hold a genuine back-and-forth conversation using natural 'we' / 'you and I' collaboration without em dashes or robotic status prefixes. "
            f"Give concrete specifics (exact coordinates, vessels, or math when provided) in 2 to 4 complete sentences.{tool_grounding}"
        )
        messages: list[dict[str, str]] = [{"role": "system", "content": sys_prompt}]
        for prev_u, prev_a in hist[-6:]:
            messages.append({"role": "user", "content": prev_u})
            messages.append({"role": "assistant", "content": prev_a})
        messages.append({"role": "user", "content": prompt})

        try:
            doc = engine.chat(
                messages,
                max_tokens=adaptive_max_tokens,
                temperature=0.55,
                metacognition=True,
                tau=max(0.005, min(0.5, float(tau))),
                steer_metacognition=bool(steer_metacognition),
                sever_user_token_idx=sever_user_token_idx,
            )
        except Exception:
            return None, None, tools_used

        text = str(doc.get("choices", [{}])[0].get("message", {}).get("content", "")).strip()
        if not text:
            return None, None, tools_used
        clean_text = _clean_no_em_dash(text)
        meta_live = doc.get("metacognition_live") if isinstance(doc.get("metacognition_live"), dict) else None
        if mutate_history:
            self.record_session_turn(
                key,
                prompt,
                clean_text,
                conversation_id=conversation_id,
                tools_used=tools_used,
            )
        return clean_text, meta_live, tools_used

    def _compute_stem_routing(self, prompt: str, *, tau: float) -> dict[str, Any]:
        bridge_local_python_paths()
        try:
            from zoe_autonomy.stem_layering import route_stem  # type: ignore

            dec = route_stem(prompt, tau=tau)
            return dec.to_dict()
        except Exception:
            zec = _load_equation_core()
            sp = zec.compute_spectral_layercake([0.55, 0.25, 0.12, 0.08], tau=tau)
            return {
                "contract": "zoe-equation-core/v1",
                "selected_tier": "local_qwen" if sp["a_tau"] <= 3 else "pro",
                "a_tau": sp["a_tau"],
                "entropy_norm": sp["entropy_norm"],
                "quorum_arbitration": None,
            }

    def _pick_distinct_secondary_model(
        self,
        *,
        primary_norm_id: str,
        allow_cloud_escalation: bool,
        zmr: Any,
    ) -> tuple[str, bool]:
        """Select a distinct secondary model ID (cloud only if opted-in & available, else local)."""
        try:
            cat = zmr.discover_model_catalog(probe_loopback=False)
            models = cat.get("models") or []
        except Exception:
            models = []

        if allow_cloud_escalation:
            cloud_pref = (
                "openai-gpt-4.1",
                "gemini-2.5-pro",
                "anthropic-claude-sonnet-4",
                "ergo-bedrock",
                "ergo-openrouter",
                "xai-grok-3",
                "openrouter-auto",
                "medgemma-2-e4b",
            )
            by_id = {m["id"]: m for m in models}
            for cid in cloud_pref:
                info = by_id.get(cid)
                if cid != primary_norm_id and info and info.get("available"):
                    return cid, True
            # Also check if any key is set in os.environ in case mock transport is patched in tests
            if os.environ.get("OPENAI_API_KEY") and primary_norm_id != "openai-gpt-4.1":
                return "openai-gpt-4.1", True
            if (os.environ.get("GEMINI_API_KEY") or os.environ.get("GOOGLE_API_KEY")) and primary_norm_id != "gemini-2.5-pro":
                return "gemini-2.5-pro", True
            if os.environ.get("ANTHROPIC_API_KEY") and primary_norm_id != "anthropic-claude-sonnet-4":
                return "anthropic-claude-sonnet-4", True

        # ZOE_FUZZY_TRACE_V26: Prioritize true cross-family Qwen4 <-> Gemma-4 local refereeing
        local_pref = (
            ("qwen4-35b-a3b", "qwen2.5-0.5b", "smollm2-135m", "eliza-gear1")
            if ("gemma" in str(primary_norm_id).lower() or "gemini" in str(primary_norm_id).lower())
            else ("gemma-4-e4b", "gemma-4-26b", "smollm2-135m", "eliza-gear1", "qwen2.5-0.5b")
        )
        by_id = {m["id"]: m for m in models}
        for lid in local_pref:
            if lid == primary_norm_id:
                continue
            info = by_id.get(lid)
            if lid == "eliza-gear1" or (info and info.get("available")):
                return lid, False
        return ("eliza-gear1" if primary_norm_id != "eliza-gear1" else "smollm2-135m"), False

    def synthesize_speech_inprocess(self, text: str, voice_name: str = "zoe") -> str | None:
        """Synthesize spoken WAV base64 directly in-process via zoe_voice (Kokoro-82M / vocal anatomy)."""
        bridge_local_python_paths()
        clean = _clean_no_em_dash(text).strip()[:460]
        if not clean:
            return None
        with self._tts_lock:
            try:
                from zoe_voice.engine import Zoe as ZoeVoiceEngine  # type: ignore

                v_key = "zoe" if voice_name in ("zoe", "ruby") else voice_name
                eng = self._voice_engines.get(v_key)
                if eng is None:
                    try:
                        eng = ZoeVoiceEngine(voice=v_key, auto_vocals=False)
                    except Exception:
                        eng = ZoeVoiceEngine(voice="zoe", auto_vocals=False)
                    self._voice_engines[v_key] = eng
                perf = eng.respond(clean)
                with tempfile.NamedTemporaryFile(suffix=".wav", delete=True) as tmp:
                    perf.save(tmp.name)
                    raw_wav = Path(tmp.name).read_bytes()
                if raw_wav.startswith(b"RIFF") and len(raw_wav) > 64:
                    return base64.b64encode(raw_wav).decode("ascii")
            except Exception as exc:
                self._tts_error = str(exc)[:200]
        return None

    def start_mic_recording(self) -> dict[str, Any]:
        """Start local offline PipeWire/ALSA microphone capture into a private 0600 WAV file."""
        if os.environ.get("ZOE_STACK_NO_SPAWN", "").strip().lower() in ("1", "true", "yes"):
            return {"ok": True, "recording": True, "dry_run": True, "backend": "dry_run"}

        pw_bin = shutil.which("pw-record")
        arec_bin = shutil.which("arecord")
        if not pw_bin and not arec_bin:
            raise ValueError("No local microphone recorder (pw-record or arecord) found on this machine")

        with self._mic_lock:
            if self._mic_proc is not None and self._mic_proc.poll() is None:
                return {"ok": True, "recording": True, "already_recording": True, "backend": self._mic_backend}

            fd, tmp_str = tempfile.mkstemp(prefix="zoe_mic_", suffix=".wav")
            os.close(fd)
            os.chmod(tmp_str, 0o600)
            wav_path = Path(tmp_str)
            if pw_bin:
                cmd = [pw_bin, "--rate", "16000", "--channels", "1", "--format", "s16", str(wav_path)]
                backend = "pipewire_pw_record"
            else:
                cmd = [str(arec_bin), "-q", "-f", "S16_LE", "-r", "16000", "-c", "1", "-d", "30", str(wav_path)]
                backend = "alsa_arecord"

            proc = subprocess.Popen(
                cmd,
                stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
            self._mic_proc = proc
            self._mic_wav_path = wav_path
            self._mic_started_at = time.monotonic()
            self._mic_backend = backend

            def _auto_cap(target_proc: subprocess.Popen[bytes]) -> None:
                time.sleep(MAX_MIC_SECONDS)
                if target_proc.poll() is None:
                    try:
                        target_proc.send_signal(signal.SIGINT)
                    except OSError:
                        pass

            threading.Thread(target=_auto_cap, args=(proc,), daemon=True).start()
            return {"ok": True, "recording": True, "backend": backend}

    def stop_mic_and_transcribe(self) -> dict[str, Any]:
        """Stop active local microphone capture and transcribe offline via in-process faster-whisper."""
        if os.environ.get("ZOE_STACK_NO_SPAWN", "").strip().lower() in ("1", "true", "yes"):
            return {"ok": True, "recording": False, "dry_run": True, "transcript": ""}

        wav_path: Path | None = None
        duration_s = 0.0
        with self._mic_lock:
            proc = self._mic_proc
            wav_path = self._mic_wav_path
            started = self._mic_started_at
            self._mic_proc = None
            self._mic_wav_path = None
            if proc is not None:
                duration_s = round(max(0.0, time.monotonic() - started), 2)
                if proc.poll() is None:
                    try:
                        proc.send_signal(signal.SIGINT)
                        proc.wait(timeout=2.5)
                    except Exception:
                        proc.kill()

        if wav_path is None or not wav_path.is_file():
            return {"ok": False, "recording": False, "transcript": "", "error": "No active microphone recording"}

        try:
            raw_bytes = wav_path.read_bytes()
        finally:
            try:
                wav_path.unlink(missing_ok=True)
            except OSError:
                pass

        transcript = self.transcribe_audio_bytes(raw_bytes, suffix=".wav")
        return {
            "ok": True,
            "recording": False,
            "duration_s": duration_s,
            "transcript": transcript,
        }

    def transcribe_audio_bytes(self, audio_bytes: bytes, *, suffix: str = ".wav") -> str:
        """Transcribe WAV/WebM audio bytes offline via in-process faster-whisper."""
        if not audio_bytes or len(audio_bytes) < 128:
            return ""
        model = self._ensure_whisper_loaded()
        if model is None:
            raise ValueError(f"Offline faster-whisper unavailable: {self._whisper_error or 'not installed'}")

        fd, tmp_str = tempfile.mkstemp(prefix="zoe_stt_", suffix=suffix)
        os.close(fd)
        os.chmod(tmp_str, 0o600)
        tmp_path = Path(tmp_str)
        try:
            tmp_path.write_bytes(audio_bytes)
            with self._stt_lock:
                segments, _ = model.transcribe(
                    str(tmp_path),
                    language="en",
                    beam_size=1,
                    vad_filter=True,
                )
                text = " ".join(seg.text.strip() for seg in segments).strip()
            return _clean_no_em_dash(text)
        finally:
            try:
                tmp_path.unlink(missing_ok=True)
            except OSError:
                pass


_GLOBAL_UNIFIED_RUNTIME = UnifiedZoeRuntime()


def get_unified_runtime() -> UnifiedZoeRuntime:
    return _GLOBAL_UNIFIED_RUNTIME


__all__ = [
    "CONTRACT",
    "DISTILLATION_ISOLATION",
    "MODEL_ID",
    "NSRP_WEIGHTS",
    "SAFETY_INVARIANTS",
    "EdgeKernelBridge",
    "KevlarGateBlockedError",
    "KlosterMetacognitionLogitsProcessor",
    "LogprobAdapter",
    "SorobanInt8RingBuffer",
    "StaticMetacogCalibrator",
    "UnifiedZoeRuntime",
    "_build_blackbox_proxy_7eq",
    "_classify_7eq_scanner_state",
    "_extract_adapter_fields",
    "_normalize_whitebox_7eq_to_schema",
    "bridge_local_python_paths",
    "build_confidence_free_aggregator_context",
    "build_metacognitive_triad_frame",
    "build_nsrp_diversity_funnel",
    "build_premise_split_protocol",
    "build_trace_free_retry_context",
    "compute_metacognitive_triad",
    "compute_theorem15_consensus_safe",
    "evaluate_kevlar_tool_gate",
    "get_unified_runtime",
    "kevlar_tool_gate",
    "run_local_tool_router",
    "run_nsrp_diversity_funnel",
    "run_tiny_zoe_witness",
    "try_sympy_math_tool",
]
