"""Nuclide Research - Section 8 Mandatory Tool-Gap Shims (Pure Python Stdlib).

Exports Shims 2, 3, 4, and 5 cleanly with zero heavy ML imports (`torch`,
`triton`, `faiss`, `sklearn`, or eager `numpy`). Optional Shim 1 (`edge_ffi`)
is resolved lazily if installed alongside this package.

Epistemic Firewall:
    measurement != evidence != belief update != action
"""

from __future__ import annotations

from importlib import import_module
from typing import Any

from .kevlar_tool_gate import (
    KevlarGateBlockedError,
    KevlarGateContext,
    LocalConstraintVector,
    constraint_vector_distance,
    defuse_afl_prompt,
    evaluate_kevlar_gate,
    kevlar_tool_gate,
    mcp_middleware,
    safe_subprocess_run,
)
from .lightweight_infer import (
    BANNED_HEAVY_MODULES,
    CALIBRATION_SCHEMA,
    CONSTITUTIONAL_INVARIANTS,
    EPISTEMIC_FIREWALL,
    MAX_CALIBRATION_BYTES,
    MAX_RING_BUFFER_ENTRIES,
    CalibrationDecision,
    Int8RingBuffer,
    IsotonicRbfCalibrator,
    assert_no_heavy_ml_imports,
    compute_calibration_payload_sha256,
    default_calibration_path,
    detect_heavy_ml_imports,
    quantize_asymmetric_int8,
)
from .logprob_adapter import (
    LogprobAdapter,
    StreamEvaluation,
    TopKEnvelope,
    collision_null_variance,
    collision_stopping_test,
    collision_ustat,
    s_min_collision,
    tight_strict_upper_bound,
)
from .model_router import (
    GENIE4_IDLE_TIMEOUT_SECONDS,
    ROLE_SPECS,
    ModelRole,
    ModelRouter,
    OfflineEdgeReplayModel,
    RoleSpec,
    RouteResolution,
)


def __getattr__(name: str) -> Any:
    """Lazily forward optional Shim 1 (`edge_ffi`) and Shim 6 (`tiny_zoe_cell`) without breaking cold installs."""
    if name in ("edge_ffi", "tiny_zoe_cell"):
        return import_module(f".{name}", __name__)
    if name in ("EdgeFFIBridge", "load_edge_bridge"):
        return getattr(import_module(".edge_ffi", __name__), name)
    if name in ("TinyZoeBridge", "TinyZoeSimulator"):
        return getattr(import_module(".tiny_zoe_cell", __name__), name)
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")


__all__ = [
    "BANNED_HEAVY_MODULES",
    "CALIBRATION_SCHEMA",
    "CONSTITUTIONAL_INVARIANTS",
    "CalibrationDecision",
    "EPISTEMIC_FIREWALL",
    "GENIE4_IDLE_TIMEOUT_SECONDS",
    "Int8RingBuffer",
    "IsotonicRbfCalibrator",
    "KevlarGateBlockedError",
    "KevlarGateContext",
    "LocalConstraintVector",
    "LogprobAdapter",
    "MAX_CALIBRATION_BYTES",
    "MAX_RING_BUFFER_ENTRIES",
    "ModelRole",
    "ModelRouter",
    "OfflineEdgeReplayModel",
    "ROLE_SPECS",
    "RoleSpec",
    "RouteResolution",
    "StreamEvaluation",
    "TopKEnvelope",
    "assert_no_heavy_ml_imports",
    "collision_null_variance",
    "collision_stopping_test",
    "collision_ustat",
    "compute_calibration_payload_sha256",
    "constraint_vector_distance",
    "default_calibration_path",
    "defuse_afl_prompt",
    "detect_heavy_ml_imports",
    "evaluate_kevlar_gate",
    "kevlar_tool_gate",
    "mcp_middleware",
    "quantize_asymmetric_int8",
    "s_min_collision",
    "safe_subprocess_run",
    "tight_strict_upper_bound",
]
