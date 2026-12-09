"""Zoe Operational Metacognition stateless engine and JSON-RPC 2.0 MCP server."""

from .engine import (
    CONSTITUTIONAL_INVARIANTS,
    CONTRACT,
    ENGINE_VERSION,
    SOURCE_KINDS,
    STRONG_SOURCE_KINDS,
    VALID_DOMAINS,
    check_integrity,
    compute_spectral_metrics,
    evaluate_breadth,
    evaluate_consensus,
    evaluate_semantic_autonomy,
    evaluate_shift,
    kloster_knot_quadrature,
    normalize_option_map,
    verify_proof_packet,
)

from .live_logits import (
    DEFAULT_MODEL_ID,
    DEFAULT_SCENARIOS,
    LIVE_LOGITS_CONTRACT,
    build_compact_simplex_from_topk,
    evaluate_saved_spectrum,
    extract_live_qwen_scenarios,
    replay_neural_evidence,
)

__all__ = [
    "CONSTITUTIONAL_INVARIANTS",
    "CONTRACT",
    "DEFAULT_MODEL_ID",
    "DEFAULT_SCENARIOS",
    "ENGINE_VERSION",
    "LIVE_LOGITS_CONTRACT",
    "SOURCE_KINDS",
    "STRONG_SOURCE_KINDS",
    "VALID_DOMAINS",
    "build_compact_simplex_from_topk",
    "check_integrity",
    "compute_spectral_metrics",
    "evaluate_breadth",
    "evaluate_consensus",
    "evaluate_saved_spectrum",
    "evaluate_semantic_autonomy",
    "evaluate_shift",
    "extract_live_qwen_scenarios",
    "kloster_knot_quadrature",
    "normalize_option_map",
    "replay_neural_evidence",
    "verify_proof_packet",
]
