"""9-Sister Hexagonal Roundtable, Theorem 15 Arbitration, Dissent Ledger & Capsule Bridge.

Acyclic dependency root for M1 teamwork:
  - Imports only stdlib, `.zoe_sisters`, and `.kloster_multi_agent_consensus`.
  - Operates on duck-typed `HexCollaborationMesh` instances without importing `zoe_hex_mesh`.
  - Lazily imports `EpistemicBlackboard` from `zoe_autonomy.shared_reasoning.blackboard`.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
import copy
from dataclasses import dataclass, field
from datetime import datetime, timezone
import hashlib
import json
import math
from pathlib import Path
import re
import sys
from typing import Any

from .kloster_multi_agent_consensus import evaluate_consensus_arbitration
from .zoe_sisters import (
    CANONICAL_SISTER_COORDS,
    CANONICAL_SISTER_ROLES,
    SAFETY_INVARIANTS,
    SisterModelSpec,
    _screen_routed_topic,
    route_prompt_to_sister,
)

# ---------------------------------------------------------------------------
# Contracts, Epistemic Firewall Constants & Exceptions
# ---------------------------------------------------------------------------

ROUNDTABLE_CONTRACT: str = "zoe-hex-roundtable/v1"
CAPSULE_BRIDGE_CONTRACT: str = "zoe-honeycomb-capsule-bridge/v1"
ATTRIBUTION_TEXT: str = "Nicholas Michael Kloster, March 6, 2026"
HASH_CHAIN_SEMANTICS: str = "tamper_evidence_only_not_authentication_or_identity_proof"

EDDBMS_DOMAIN_AXES: tuple[str, ...] = (
    "MATERIAL_DESIGN",
    "HUMAN_MODEL",
    "DESIGN_PARAMETERS",
    "PRODUCT_DESIGN_AND_PLANNING",
    "PROJECT_MANAGEMENT",
    "POSTPRODUCTION_MANAGEMENT",
)

ROUNDTABLE_EPISTEMIC_LANES: frozenset[str] = frozenset(
    {"advisory_proposal", "measurement", "evidence", "belief_update", "review_required"}
)
MESH_SAFE_LANES: frozenset[str] = frozenset(
    {"advisory_proposal", "measurement", "evidence", "belief_update"}
)
FORBIDDEN_AUTONOMOUS_LANES: frozenset[str] = frozenset(
    {"action", "autonomous_action", "execute", "auto_execute", "actuation"}
)
VALID_DISSENT_SEVERITIES: frozenset[str] = frozenset(
    {"unresolved", "echo_chamber", "rogue_outlier", "minority_view"}
)

_FALSE_INVARIANTS: tuple[str, ...] = (
    "sentience_claimed",
    "l5_agi_qualified",
    "zoe_clone_claimed",
    "clinical_action_authorized",
    "flight_control_authorized",
    "cure_claim",
    "autonomous_execution_allowed",
    "authentication_proof",
)
_TRUE_INVARIANTS: tuple[str, ...] = (
    "advisory_only",
    "loopback_only",
    "wet_lab_validation_required",
    "tamper_evidence_only",
)
_TRUTHY_FLAGS: frozenset[str] = frozenset({"true", "1", "yes", "on"})

# Deterministic signal keywords aligned to the 6 Figure 15.3 EDDBMS modules.
_DOMAIN_SIGNALS: dict[str, tuple[str, ...]] = {
    "MATERIAL_DESIGN": (
        "material", "botanical", "compound", "c27", "pubchem", "bio", "biology",
        "jellyfish", "gfp", "cnidarian", "flora", "sprout", "molecule", "bbb",
    ),
    "HUMAN_MODEL": (
        "human", "pediatric", "patient", "dmg", "h3k27m", "gbm", "glioma",
        "emt", "trauma", "kids", "accessibility", "offline", "safe", "gear1", "eliza",
    ),
    "DESIGN_PARAMETERS": (
        "math", "sympy", "proof", "theorem", "kloster", "equation", "formal",
        "parameter", "consensus", "arbitration", "coherence", "sage", "hat",
    ),
    "PRODUCT_DESIGN_AND_PLANNING": (
        "gem", "vdi", "artline", "vector", "svg", "draft", "schematic", "blueprint",
        "3d", "spatial", "lattice", "packing", "mni152", "mesh", "gemma", "tetra",
    ),
    "PROJECT_MANAGEMENT": (
        "project", "coordinate", "council", "roundtable", "team", "plan", "os",
        "uefi", "boot", "kvm", "hardware", "fire", "beowulf", "zoe", "tosi",
    ),
    "POSTPRODUCTION_MANAGEMENT": (
        "verify", "audit", "sha256", "cryptographic", "hash", "privacy", "security",
        "sar", "rescue", "telemetry", "optical", "spectral", "wavelength", "voice", "mono", "lumen",
    ),
}

_SISTER_DEFAULT_DOMAIN: dict[str, str] = {
    "zoe": "PROJECT_MANAGEMENT",
    "gemma": "PRODUCT_DESIGN_AND_PLANNING",
    "tosi": "PROJECT_MANAGEMENT",
    "mono": "POSTPRODUCTION_MANAGEMENT",
    "tetra": "PRODUCT_DESIGN_AND_PLANNING",
    "eliza": "HUMAN_MODEL",
    "sage": "DESIGN_PARAMETERS",
    "flora": "MATERIAL_DESIGN",
    "lumen": "POSTPRODUCTION_MANAGEMENT",
}

_TOKEN_RE = re.compile(r"[a-z0-9][a-z0-9_-]*")


class RoundtableConstitutionalError(ValueError):
    """Raised when a roundtable record or capsule violates docs/CONSTITUTION.md."""


class RoundtableFirewallError(RoundtableConstitutionalError):
    """Raised when a roundtable epistemic lane or autonomous execution guard is breached."""


class RoundtableTamperError(ValueError):
    """Raised when SHA-256 verification fails on a handoff packet or dissent record."""


# ---------------------------------------------------------------------------
# Epistemic Firewall, Canonical JSON & Constitutional Metadata
# ---------------------------------------------------------------------------


def validate_roundtable_lane(lane: str) -> str:
    """Validate an epistemic lane against the 5-lane Article III roundtable contract."""
    if not isinstance(lane, str):
        raise RoundtableFirewallError(f"Epistemic lane must be a str, got {type(lane).__name__}")
    clean = lane.strip().lower()
    if not clean:
        raise RoundtableFirewallError("Epistemic lane must be non-empty")
    if clean in FORBIDDEN_AUTONOMOUS_LANES:
        raise RoundtableFirewallError(
            f"CONSTITUTION.md Art. III violation: autonomous lane {clean!r} is forbidden"
        )
    if clean not in ROUNDTABLE_EPISTEMIC_LANES:
        raise RoundtableFirewallError(f"Invalid roundtable epistemic lane {lane!r}")
    return clean


def mesh_safe_lane(lane: str) -> tuple[str, str | None]:
    """Map 'review_required' onto ('advisory_proposal', 'REVIEW_REQUIRED') for mesh compatibility."""
    clean = validate_roundtable_lane(lane)
    # Keep HexCollaborationMesh and E2E conftest strictly on the 4 core lanes.
    if clean == "review_required":
        return ("advisory_proposal", "REVIEW_REQUIRED")
    return (clean, None)


def _normalize_mapping(value: Mapping[Any, Any], label: str, next_seen: frozenset[int]) -> dict[str, Any]:
    """Normalize a mapping recursively, rejecting non-string keys."""
    out: dict[str, Any] = {}
    for k, v in value.items():
        if not isinstance(k, str):
            raise RoundtableConstitutionalError(f"{label} key must be str, got {type(k).__name__}")
        out[k] = normalize_json_value(v, label=f"{label}.{k}", _seen=next_seen)
    return out


def normalize_json_value(
    value: Any,
    *,
    label: str = "value",
    _seen: frozenset[int] | None = None,
) -> Any:
    """Recursively normalize JSON-safe values, rejecting NaN/Inf, cycles, and non-string keys."""
    if value is None or isinstance(value, (bool, str, int)):
        return value
    if isinstance(value, float):
        if not math.isfinite(value):
            raise RoundtableConstitutionalError(f"{label} must be finite (NaN/Inf rejected)")
        # Canonicalize -0.0 to 0.0 for cross-platform SHA-256 stability.
        return 0.0 if value == 0.0 else value
    seen = _seen if _seen is not None else frozenset()
    obj_id = id(value)
    if obj_id in seen:
        raise RoundtableConstitutionalError(f"{label} contains a circular reference")
    nxt = seen | {obj_id}
    if isinstance(value, Mapping):
        return _normalize_mapping(value, label, nxt)
    if isinstance(value, (list, tuple)):
        return [normalize_json_value(item, label=f"{label}[{i}]", _seen=nxt) for i, item in enumerate(value)]
    raise RoundtableConstitutionalError(f"{label} unsupported type: {type(value).__name__}")


def sha256_canonical(payload: object) -> str:
    """Compute canonical SHA-256 hex digest over normalized JSON UTF-8 bytes."""
    normalized = normalize_json_value(payload, label="payload")
    raw = json.dumps(normalized, sort_keys=True, ensure_ascii=False, allow_nan=False, separators=(",", ":"))
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def _utc_now_iso() -> str:
    """Return UTC ISO-8601 timestamp matching honeycomb.now_iso()."""
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def roundtable_constitutional_metadata(
    epistemic_lane: str = "advisory_proposal",
    *,
    read_only: bool = True,
) -> dict[str, Any]:
    """Build canonical constitutional metadata dictionary for roundtable records."""
    lane = validate_roundtable_lane(epistemic_lane)
    if not isinstance(read_only, bool):
        raise RoundtableConstitutionalError("read_only must be bool")
    return {
        **SAFETY_INVARIANTS,
        "contract": ROUNDTABLE_CONTRACT,
        "epistemic_lane": lane,
        "measurement_lane_only": lane == "measurement",
        "advisory_only": True,
        "read_only": read_only,
        "external_actions": 0,
        "tokens_used": 0,
        "cloud_cost_usd": 0.0,
        "loopback_only": True,
        "sentience_claimed": False,
        "l5_agi_qualified": False,
        "zoe_clone_claimed": False,
        "clinical_action_authorized": False,
        "flight_control_authorized": False,
        "cure_claim": False,
        "wet_lab_validation_required": True,
        "autonomous_execution_allowed": False,
        "attribution": ATTRIBUTION_TEXT,
        "hash_chain_semantics": HASH_CHAIN_SEMANTICS,
        "tamper_evidence_only": True,
        "authentication_proof": False,
    }


def _is_truthy_flag(val: Any) -> bool:
    """Return True if a value represents an autonomous execution flag override."""
    if isinstance(val, bool):
        return val
    if isinstance(val, (int, float)):
        return val == 1
    return isinstance(val, str) and val.strip().lower() in _TRUTHY_FLAGS


def _check_bool_and_exec_flags(node: dict[str, Any], path: str) -> None:
    """Check autonomous execution overrides and boolean constitutional invariants."""
    for key in ("execute", "auto_execute"):
        if key in node and _is_truthy_flag(node[key]):
            raise RoundtableFirewallError(f"{path}.{key} attempted autonomous execution override")
    for key in _FALSE_INVARIANTS:
        if key in node and node[key] is not False:
            raise RoundtableConstitutionalError(f"{path}.{key} must be False")
    for key in _TRUE_INVARIANTS:
        if key in node and node[key] is not True:
            raise RoundtableConstitutionalError(f"{path}.{key} must be True")


def _check_scalar_invariants(node: dict[str, Any], path: str) -> None:
    """Check epistemic lane, zero-resource, and attribution invariants on a dict node."""
    if "epistemic_lane" in node:
        validate_roundtable_lane(node["epistemic_lane"])
    for key in ("external_actions", "tokens_used"):
        if key in node and (isinstance(node[key], bool) or not isinstance(node[key], int) or node[key] != 0):
            raise RoundtableConstitutionalError(f"{path}.{key} must be non-bool int 0")
    if "cloud_cost_usd" in node:
        cost = node["cloud_cost_usd"]
        if isinstance(cost, bool) or not isinstance(cost, (int, float)) or float(cost) != 0.0:
            raise RoundtableConstitutionalError(f"{path}.cloud_cost_usd must be 0.0")
    if "attribution" in node and node["attribution"] != ATTRIBUTION_TEXT:
        raise RoundtableConstitutionalError(f"{path}.attribution mismatch")


def _walk_constitutional_tree(node: Any, path: str) -> None:
    """Recursively walk normalized dicts/lists to enforce CONSTITUTION.md invariants."""
    if isinstance(node, list):
        for idx, item in enumerate(node):
            _walk_constitutional_tree(item, f"{path}[{idx}]")
        return
    if isinstance(node, dict):
        _check_bool_and_exec_flags(node, path)
        _check_scalar_invariants(node, path)
        for k, child in node.items():
            _walk_constitutional_tree(child, f"{path}.{k}")


def validate_roundtable_constitutional(mapping: Mapping[str, Any]) -> dict[str, Any]:
    """Validate and normalize a constitutional mapping tree."""
    if not isinstance(mapping, Mapping):
        raise RoundtableConstitutionalError(f"Expected Mapping, got {type(mapping).__name__}")
    normalized = normalize_json_value(mapping, label="constitutional")
    _walk_constitutional_tree(normalized, "constitutional")
    return dict(normalized)


def _merge_roundtable_constitutional(lane: str, caller_meta: Any) -> dict[str, Any]:
    """Merge validated caller constitutional metadata onto full lane defaults, rejecting lane conflicts."""
    base = roundtable_constitutional_metadata(lane, read_only=True)
    if caller_meta is None or (isinstance(caller_meta, Mapping) and not caller_meta):
        return base
    checked = validate_roundtable_constitutional(caller_meta)
    if "epistemic_lane" in checked and checked["epistemic_lane"] != lane:
        raise RoundtableConstitutionalError(
            f"constitutional.epistemic_lane {checked['epistemic_lane']!r} conflicts with record epistemic_lane {lane!r}"
        )
    base.update(checked)
    base["epistemic_lane"] = lane
    base["measurement_lane_only"] = lane == "measurement"
    return base


def _require_text(val: Any, label: str) -> str:
    """Require a non-empty stripped string."""
    if not isinstance(val, str) or not val.strip():
        raise RoundtableConstitutionalError(f"{label} must be a non-empty string")
    return val.strip()


def _sanitize_for_mesh(node: Any) -> Any:
    """Recursively convert any 'review_required' epistemic_lane into mesh-safe 'advisory_proposal'."""
    if isinstance(node, list):
        return [_sanitize_for_mesh(item) for item in node]
    if not isinstance(node, dict):
        return node
    out: dict[str, Any] = {k: _sanitize_for_mesh(v) for k, v in node.items()}
    if "epistemic_lane" in out:
        safe_lane, rev_status = mesh_safe_lane(str(out["epistemic_lane"]))
        out["epistemic_lane"] = safe_lane
        if rev_status is not None:
            out["review_status"] = rev_status
    return out


# ---------------------------------------------------------------------------
# Typed Handoff Packets & Article IX.3 Dissent Ledger
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class HexDissentRecord:
    """Article IX.3 explicit dissent record preserving unresolved multi-sister disagreement."""

    agent_or_sister: str
    position: str
    confidence: float
    reason: str
    topic: str = "roundtable"
    severity: str = "unresolved"
    epistemic_lane: str = "advisory_proposal"
    constitutional: dict[str, Any] = field(default_factory=dict)
    sha256: str = ""

    def __post_init__(self) -> None:
        """Validate dissent fields, constitutional invariants, and SHA-256 digest."""
        object.__setattr__(self, "agent_or_sister", _require_text(self.agent_or_sister, "agent_or_sister"))
        object.__setattr__(self, "position", _require_text(self.position, "position"))
        object.__setattr__(self, "reason", _require_text(self.reason, "reason"))
        object.__setattr__(self, "topic", _require_text(self.topic, "topic"))
        sev = _require_text(self.severity, "severity").lower()
        if sev not in VALID_DISSENT_SEVERITIES:
            raise RoundtableConstitutionalError(f"Invalid dissent severity {self.severity!r}")
        object.__setattr__(self, "severity", sev)
        object.__setattr__(self, "confidence", _validate_confidence(self.confidence))
        lane = validate_roundtable_lane(self.epistemic_lane)
        object.__setattr__(self, "epistemic_lane", lane)
        object.__setattr__(self, "constitutional", _merge_roundtable_constitutional(lane, self.constitutional))
        self._finalize_sha256()

    def _finalize_sha256(self) -> None:
        expected = self.compute_sha256()
        if self.sha256 == "":
            object.__setattr__(self, "sha256", expected)
        elif self.sha256 != expected:
            raise RoundtableTamperError(
                f"HexDissentRecord SHA-256 mismatch (expected {expected}, got {self.sha256!r})"
            )

    def compute_sha256(self) -> str:
        """Compute canonical SHA-256 tamper-evidence digest for this dissent record."""
        return sha256_canonical(
            {
                "contract": ROUNDTABLE_CONTRACT,
                "agent_or_sister": self.agent_or_sister,
                "position": self.position,
                "confidence": self.confidence,
                "reason": self.reason,
                "topic": self.topic,
                "severity": self.severity,
                "epistemic_lane": self.epistemic_lane,
                "constitutional": self.constitutional,
            }
        )

    def verify_sha256(self, *, raise_on_error: bool = True) -> bool:
        """Verify SHA-256 tamper-evidence digest for this dissent record."""
        ok = self.sha256 == self.compute_sha256()
        if not ok and raise_on_error:
            raise RoundtableTamperError(f"HexDissentRecord for {self.agent_or_sister!r} failed SHA-256")
        return ok

    def to_dict(self) -> dict[str, Any]:
        """Serialize dissent record to JSON-safe dictionary."""
        return {
            "agent_or_sister": self.agent_or_sister,
            "position": self.position,
            "confidence": self.confidence,
            "reason": self.reason,
            "topic": self.topic,
            "severity": self.severity,
            "epistemic_lane": self.epistemic_lane,
            "constitutional": copy.deepcopy(self.constitutional),
            "sha256": self.sha256,
        }


def _validate_confidence(val: Any) -> float:
    """Validate a finite numeric confidence score in [0.0, 1.0]."""
    if isinstance(val, bool) or not isinstance(val, (int, float)):
        raise RoundtableConstitutionalError("confidence must be numeric")
    conf = float(val)
    if not math.isfinite(conf) or conf < 0.0 or conf > 1.0:
        raise RoundtableConstitutionalError("confidence must be finite in [0.0, 1.0]")
    return round(conf, 6)


def _coerce_dissent_tuple(raw: Sequence[Any]) -> tuple[HexDissentRecord, ...]:
    """Coerce and verify a sequence of HexDissentRecord instances or mappings."""
    items: list[HexDissentRecord] = []
    for entry in raw:
        if isinstance(entry, HexDissentRecord):
            entry.verify_sha256(raise_on_error=True)
            items.append(entry)
        elif isinstance(entry, Mapping):
            items.append(HexDissentRecord(**entry))
        else:
            raise RoundtableConstitutionalError(f"Invalid dissent item type: {type(entry).__name__}")
    return tuple(items)


def _coerce_confidence_vector(vec: Sequence[Any]) -> tuple[float, ...]:
    """Validate and round a non-negative finite confidence vector."""
    out: list[float] = []
    for val in vec:
        if isinstance(val, bool) or not isinstance(val, (int, float)):
            raise RoundtableConstitutionalError("confidence_vector elements must be numeric")
        fval = float(val)
        if not math.isfinite(fval) or fval < 0.0:
            raise RoundtableConstitutionalError("confidence_vector elements must be finite and >= 0.0")
        out.append(round(fval, 6))
    return tuple(out)


@dataclass(frozen=True)
class HexHandoffPacket:
    """Typed constitutional handoff packet exchanged across shared hexagonal walls."""

    packet_id: str
    sender_sister: str
    receiver_sister: str
    role: str
    topic: str
    summary: str
    claims: tuple[str, ...] = ()
    confidence_vector: tuple[float, ...] = ()
    shared_wall_path: tuple[str, ...] = ()
    artifacts: tuple[str, ...] = ()
    open_questions: tuple[str, ...] = ()
    dissent: tuple[HexDissentRecord, ...] = ()
    epistemic_lane: str = "advisory_proposal"
    constitutional: dict[str, Any] = field(default_factory=dict)
    sha256: str = ""

    def __post_init__(self) -> None:
        """Validate handoff fields, dissent records, lane, and SHA-256 digest."""
        for attr in ("packet_id", "sender_sister", "receiver_sister", "role", "topic", "summary"):
            object.__setattr__(self, attr, _require_text(getattr(self, attr), attr))
        for tuple_attr in ("claims", "shared_wall_path", "artifacts", "open_questions"):
            raw_seq = getattr(self, tuple_attr)
            object.__setattr__(self, tuple_attr, tuple(str(x).strip() for x in raw_seq if str(x).strip()))
        object.__setattr__(self, "confidence_vector", _coerce_confidence_vector(self.confidence_vector))
        object.__setattr__(self, "dissent", _coerce_dissent_tuple(self.dissent))
        lane = validate_roundtable_lane(self.epistemic_lane)
        object.__setattr__(self, "epistemic_lane", lane)
        object.__setattr__(self, "constitutional", _merge_roundtable_constitutional(lane, self.constitutional))
        self._finalize_sha256()

    def _finalize_sha256(self) -> None:
        expected = self.compute_sha256()
        if self.sha256 == "":
            object.__setattr__(self, "sha256", expected)
        elif self.sha256 != expected:
            raise RoundtableTamperError(
                f"HexHandoffPacket {self.packet_id!r} SHA-256 mismatch (expected {expected}, got {self.sha256!r})"
            )

    def compute_sha256(self) -> str:
        """Compute canonical SHA-256 tamper-evidence digest for this handoff packet."""
        return sha256_canonical(
            {
                "contract": ROUNDTABLE_CONTRACT,
                "packet_id": self.packet_id,
                "sender_sister": self.sender_sister,
                "receiver_sister": self.receiver_sister,
                "role": self.role,
                "topic": self.topic,
                "summary": self.summary,
                "claims": list(self.claims),
                "confidence_vector": list(self.confidence_vector),
                "shared_wall_path": list(self.shared_wall_path),
                "artifacts": list(self.artifacts),
                "open_questions": list(self.open_questions),
                "dissent": [d.to_dict() for d in self.dissent],
                "epistemic_lane": self.epistemic_lane,
                "constitutional": self.constitutional,
            }
        )

    def verify_sha256(self, *, raise_on_error: bool = True) -> bool:
        """Verify packet SHA-256 and all nested dissent record digests."""
        for rec in self.dissent:
            if not rec.verify_sha256(raise_on_error=raise_on_error):
                return False
        ok = self.sha256 == self.compute_sha256()
        if not ok and raise_on_error:
            raise RoundtableTamperError(f"HexHandoffPacket {self.packet_id!r} failed SHA-256")
        return ok

    def to_dict(self) -> dict[str, Any]:
        """Serialize handoff packet to JSON-safe dictionary."""
        return {
            "packet_id": self.packet_id,
            "sender_sister": self.sender_sister,
            "receiver_sister": self.receiver_sister,
            "role": self.role,
            "topic": self.topic,
            "summary": self.summary,
            "claims": list(self.claims),
            "confidence_vector": list(self.confidence_vector),
            "shared_wall_path": list(self.shared_wall_path),
            "artifacts": list(self.artifacts),
            "open_questions": list(self.open_questions),
            "dissent": [d.to_dict() for d in self.dissent],
            "epistemic_lane": self.epistemic_lane,
            "constitutional": copy.deepcopy(self.constitutional),
            "sha256": self.sha256,
        }

    def to_mesh_payload(self) -> dict[str, Any]:
        """Return a mesh-safe payload dict with 'review_required' mapped to 'advisory_proposal'."""
        return dict(_sanitize_for_mesh(self.to_dict()))


def verify_roundtable_sha256(
    item: HexHandoffPacket | HexDissentRecord | Mapping[str, Any],
    *,
    raise_on_error: bool = True,
) -> bool:
    """Verify SHA-256 tamper-evidence on a packet/dissent instance or serialized dict."""
    try:
        if isinstance(item, (HexHandoffPacket, HexDissentRecord)):
            return item.verify_sha256(raise_on_error=raise_on_error)
        if isinstance(item, Mapping):
            if not str(item.get("sha256", "")).strip():
                raise RoundtableTamperError("Missing sha256 digest in serialized roundtable record")
            if "packet_id" in item:
                return HexHandoffPacket(**item).verify_sha256(raise_on_error=raise_on_error)
            if "agent_or_sister" in item:
                return HexDissentRecord(**item).verify_sha256(raise_on_error=raise_on_error)
        raise RoundtableTamperError("Unrecognized roundtable record type for SHA-256 verification")
    except (RoundtableTamperError, RoundtableConstitutionalError, TypeError, ValueError):
        if raise_on_error:
            raise
        return False


# ---------------------------------------------------------------------------
# Theorem 15 Domain Confidence Vectors, Arbitration & Dissent Extraction
# ---------------------------------------------------------------------------


def _validate_non_negative_vector(
    raw: Any,
    *,
    label: str = "confidence_vector",
    expected_len: int | None = None,
) -> list[float]:
    """Validate a sequence of finite non-negative non-bool numbers."""
    if isinstance(raw, (str, bytes, bytearray)) or not isinstance(raw, Sequence):
        raise RoundtableConstitutionalError(f"{label} must be a numeric sequence")
    if expected_len is not None and len(raw) != expected_len:
        raise RoundtableConstitutionalError(f"{label} must have length {expected_len}, got {len(raw)}")
    vals: list[float] = []
    for v in raw:
        if isinstance(v, bool) or not isinstance(v, (int, float)):
            raise RoundtableConstitutionalError(f"{label} elements must be non-bool numeric")
        fval = float(v)
        if not math.isfinite(fval) or fval < 0.0:
            raise RoundtableConstitutionalError(f"{label} elements must be finite and >= 0.0")
        vals.append(fval)
    return vals


def _normalize_simplex(raw: Sequence[float], *, label: str = "confidence_vector") -> tuple[float, ...]:
    """Validate and normalize a non-negative vector onto the simplex, preserving all-zero vectors."""
    vals = _validate_non_negative_vector(raw, label=label)
    if not vals:
        raise RoundtableConstitutionalError(f"{label} must not be empty")
    max_v = max(vals)
    if max_v == 0.0:
        return tuple(0.0 for _ in vals)
    scaled_vals = [v / max_v for v in vals]
    total = sum(scaled_vals)
    scaled = [round(v / total, 6) for v in scaled_vals]
    drift = round(1.0 - sum(scaled), 6)
    if drift != 0.0 and scaled:
        top_idx = max(range(len(scaled)), key=lambda i: scaled[i])
        scaled[top_idx] = round(max(0.0, scaled[top_idx] + drift), 6)
    return tuple(scaled)


def sister_confidence_vector(
    spec: SisterModelSpec,
    topic: str,
    *,
    primary_domain: str | None = None,
    role_bias: str = "chair",
) -> tuple[float, ...]:
    """Build deterministic 6-axis EDDBMS probability vector for a sister on a topic."""
    low = (topic or "").lower()
    tokens = set(_TOKEN_RE.findall(low))
    home_domain = primary_domain or _SISTER_DEFAULT_DOMAIN.get(spec.name.lower(), "PROJECT_MANAGEMENT")
    kw_hits = sum(1 for kw in spec.keywords if kw in tokens or (len(kw) >= 4 and kw in low))
    scores: list[float] = []
    for axis in EDDBMS_DOMAIN_AXES:
        axis_hits = sum(1 for sig in _DOMAIN_SIGNALS[axis] if sig in tokens)
        val = 0.06 + 0.22 * float(axis_hits)
        if axis == home_domain:
            val += 0.26 + 0.04 * float(min(3, kw_hits)) + 0.015 * float(spec.slot)
        if role_bias == "verifier" and axis == "POSTPRODUCTION_MANAGEMENT":
            val += 0.14
        elif role_bias == "support" and axis == "DESIGN_PARAMETERS":
            val += 0.10
        scores.append(val)
    return _normalize_simplex(scores)


def _validate_arbitration_inputs(
    vectors: Sequence[Sequence[float]],
    weights: Sequence[float] | None,
    coherence_min: float,
) -> tuple[list[list[float]], list[float] | None, float]:
    """Validate 6-axis confidence vectors, optional convex weights, and coherence_min."""
    if isinstance(coherence_min, bool) or not isinstance(coherence_min, (int, float)) or not math.isfinite(float(coherence_min)):
        raise RoundtableConstitutionalError("coherence_min must be a finite non-bool number")
    if isinstance(vectors, (str, bytes, bytearray)) or not isinstance(vectors, Sequence):
        raise RoundtableConstitutionalError("vectors must be a sequence of 6-axis vectors")
    n_axes = len(EDDBMS_DOMAIN_AXES)
    clean_vecs = [
        _validate_non_negative_vector(vec, label=f"vectors[{idx}]", expected_len=n_axes)
        for idx, vec in enumerate(vectors)
    ]
    clean_weights: list[float] | None = None
    if weights is not None:
        clean_weights = _validate_non_negative_vector(weights, label="weights", expected_len=len(clean_vecs))
        if clean_vecs and max(clean_weights) <= 0.0:
            raise RoundtableConstitutionalError("weights must have a strictly positive sum")
    return clean_vecs, clean_weights, float(coherence_min)


def arbitrate_roundtable_consensus(
    vectors: Sequence[Sequence[float]],
    sister_names: Sequence[str],
    topic: str,
    *,
    coherence_min: float = 0.45,
    weights: Sequence[float] | None = None,
) -> dict[str, Any]:
    """Run Theorem 15 consensus arbitration over sister confidence vectors."""
    clean_vecs, clean_weights, clean_c_min = _validate_arbitration_inputs(vectors, weights, coherence_min)
    if isinstance(sister_names, (str, bytes, bytearray)) or not isinstance(sister_names, Sequence):
        raise RoundtableConstitutionalError("sister_names must be a sequence of strings")
    names = [str(n) for n in sister_names]
    if len(names) != len(clean_vecs):
        raise RoundtableConstitutionalError(
            f"sister_names length ({len(names)}) must match vectors length ({len(clean_vecs)})"
        )
    arb = evaluate_consensus_arbitration(clean_vecs, weights=clean_weights, coherence_min=clean_c_min, min_agents=2)
    rogue_sisters = [names[i] for i in arb["rogue_agent_indices"] if 0 <= i < len(names)]
    argmax_idx = int(arb["consensus_argmax"])
    domain = EDDBMS_DOMAIN_AXES[argmax_idx] if 0 <= argmax_idx < len(EDDBMS_DOMAIN_AXES) else "PROJECT_MANAGEMENT"
    return {
        "contract": ROUNDTABLE_CONTRACT,
        "topic": topic,
        "verdict": arb["verdict"],
        "reason": arb["reason"],
        "d_k_disagreement": float(arb["d_k_disagreement"]),
        "coherence_c_k": float(arb["coherence_c_k"]),
        "brier_contraction": float(arb["brier_contraction"]),
        "jsd_nats": float(arb["jsd_nats"]),
        "echo_chamber_detected": bool(arb["echo_chamber_detected"]),
        "rogue_node_detected": bool(arb["rogue_node_detected"]),
        "bluff_detected": bool(arb["bluff_detected"]),
        "abstained": bool(arb["abstained"]),
        "rogue_agent_indices": list(arb["rogue_agent_indices"]),
        "rogue_sisters": rogue_sisters,
        "consensus_p_bar": list(arb["consensus_p_bar"]),
        "consensus_argmax": argmax_idx,
        "consensus_domain": domain,
        "consensus_confidence": float(arb["consensus_confidence"]),
        "agent_l2_sq_to_p_bar": list(arb["agent_l2_sq_to_p_bar"]),
        "coherence_min": clean_c_min,
    }


def _vector_argmax(vec: Sequence[float]) -> tuple[int, float]:
    """Return (index, value) of the maximum element in a vector."""
    if not vec:
        return (0, 0.0)
    idx = max(range(len(vec)), key=lambda i: float(vec[i]))
    return (idx, float(vec[idx]))


def _extract_rogue_or_minority_dissent(
    arbitration: Mapping[str, Any],
    vectors: Sequence[Sequence[float]],
    sister_names: Sequence[str],
    topic: str,
    lane: str,
) -> tuple[HexDissentRecord, ...]:
    """Build dissent records for rogue/abstained outliers or minority-view divergences."""
    records: list[HexDissentRecord] = []
    divs = list(arbitration.get("agent_l2_sq_to_p_bar", []))
    c_k = float(arbitration.get("coherence_c_k", 0.0))
    c_min = float(arbitration.get("coherence_min", 0.45))
    c_argmax = int(arbitration.get("consensus_argmax", 0))
    is_rogue = bool(arbitration.get("rogue_node_detected") or arbitration.get("abstained"))
    indices = (
        list(arbitration.get("rogue_agent_indices") or range(len(sister_names)))
        if is_rogue
        else list(range(len(sister_names)))
    )
    for idx in indices:
        if not (0 <= idx < len(sister_names)):
            continue
        top_i, conf_i = _vector_argmax(vectors[idx])
        div_i = float(divs[idx]) if idx < len(divs) else 0.0
        if not is_rogue and top_i == c_argmax and div_i <= 0.015:
            continue
        sev = "rogue_outlier" if is_rogue else "minority_view"
        pos = f"Favors {EDDBMS_DOMAIN_AXES[top_i]}" if is_rogue else f"Prioritizes {EDDBMS_DOMAIN_AXES[top_i]}"
        reason = (
            f"Diverges from pooled consensus (L2^2={div_i:.4f}, C_K={c_k:.4f} < {c_min:.2f})"
            if is_rogue
            else f"Minority divergence preserved under Art. IX.3 (L2^2={div_i:.4f}, C_K={c_k:.4f})"
        )
        records.append(
            HexDissentRecord(
                agent_or_sister=sister_names[idx],
                position=pos,
                confidence=min(1.0, max(0.0, conf_i)),
                reason=reason,
                topic=topic,
                severity=sev,
                epistemic_lane=lane,
            )
        )
    return tuple(records)


def extract_dissent_records(
    arbitration: Mapping[str, Any],
    vectors: Sequence[Sequence[float]],
    sister_names: Sequence[str],
    topic: str,
    *,
    epistemic_lane: str = "advisory_proposal",
    blocked_reasons: Sequence[str] = (),
) -> tuple[HexDissentRecord, ...]:
    """Extract Art. IX.3 HexDissentRecords for blocked, echo-chamber, rogue, or minority positions."""
    lane = validate_roundtable_lane(epistemic_lane)
    if blocked_reasons:
        return (
            HexDissentRecord(
                agent_or_sister="Mono",
                position="ABSTAIN",
                confidence=1.0,
                reason=f"Constitutional guard blocked request: {', '.join(blocked_reasons)}",
                topic=topic,
                severity="unresolved",
                epistemic_lane=lane,
            ),
        )
    if arbitration.get("echo_chamber_detected"):
        return (
            HexDissentRecord(
                agent_or_sister=", ".join(sister_names) or "Council",
                position=f"Identical consensus on {arbitration.get('consensus_domain', 'PROJECT_MANAGEMENT')}",
                confidence=float(arbitration.get("consensus_confidence", 0.5)),
                reason="Theorem 15 D_K <= echo_dk_tol: zero peer diversity; independent review required.",
                topic=topic,
                severity="echo_chamber",
                epistemic_lane=lane,
            ),
        )
    return _extract_rogue_or_minority_dissent(arbitration, vectors, sister_names, topic, lane)


# ---------------------------------------------------------------------------
# Semantic Jacobi Neighbor-State Synthesis
# ---------------------------------------------------------------------------


def _domain_seed_vector(domain_module: str) -> tuple[float, ...]:
    """Seed an initial 6-axis vector biased to a cell's EDDBMS domain module."""
    vals = [0.40 if axis == domain_module else 0.12 for axis in EDDBMS_DOMAIN_AXES]
    return _normalize_simplex(vals)


def _collect_neighbor_vectors(neighbor_states: Mapping[str, Mapping[str, Any]], topics: set[str]) -> list[tuple[float, ...]]:
    """Collect normalized confidence vectors and active topics from adjacent cells."""
    vecs: list[tuple[float, ...]] = []
    n_axes = len(EDDBMS_DOMAIN_AXES)
    for nid in sorted(neighbor_states):
        nst = neighbor_states[nid]
        for t in nst.get("active_topics", ()):
            if isinstance(t, str) and t.strip():
                topics.add(t.strip())
        if "confidence_vector" in nst and nst["confidence_vector"] is not None:
            raw_vec = _validate_non_negative_vector(
                nst["confidence_vector"], label=f"neighbor[{nid}].confidence_vector", expected_len=n_axes
            )
            vecs.append(_normalize_simplex(raw_vec, label=f"neighbor[{nid}].confidence_vector"))
    return vecs


def _dissent_signal_sort_key(sig: Mapping[str, Any]) -> tuple[str, str, str, str, str, str, bool, int]:
    """Canonical deterministic sort key for dissent_signals."""
    return (
        str(sig.get("from", "")),
        str(sig.get("topic", "")),
        str(sig.get("position", "")),
        str(sig.get("reason", "")),
        str(sig.get("cell", "")),
        str(sig.get("verdict", "")),
        bool(sig.get("abstained", False)),
        int(sig.get("dissent_count", 0)),
    )


def _extract_inbox_dissent_entry(msg: Any, payload: Mapping[str, Any]) -> tuple[tuple[Any, ...], dict[str, Any]]:
    """Build a dissent signal entry and deterministic tie-break sort key from an inbox message."""
    raw_d = payload.get("dissent", ())
    d_list = raw_d if isinstance(raw_d, Sequence) and not isinstance(raw_d, (str, bytes)) else ()
    first_d = d_list[0] if d_list and isinstance(d_list[0], Mapping) else {}
    sig: dict[str, Any] = {
        "from": str(msg.sender_id),
        "topic": str(msg.topic),
        "abstained": bool(payload.get("abstained", False)),
        "dissent_count": len(d_list),
    }
    pos = str(payload.get("position") if payload.get("position") is not None else first_d.get("position", ""))
    rsn = str(payload.get("reason") if payload.get("reason") is not None else first_d.get("reason", ""))
    sort_key = (sig["from"], sig["topic"], pos, rsn, sig["abstained"], sig["dissent_count"], sha256_canonical(list(d_list)))
    return sort_key, sig


def _collect_inbox_signals(inbox: Sequence[Any], topics: set[str]) -> tuple[list[tuple[float, ...]], list[dict[str, Any]]]:
    """Extract inbox message confidence vectors, topics, and deterministically sorted dissent signals."""
    vecs: list[tuple[float, ...]] = []
    tagged_signals: list[tuple[tuple[Any, ...], dict[str, Any]]] = []
    n_axes = len(EDDBMS_DOMAIN_AXES)
    for msg in inbox:
        topics.add(str(msg.topic))
        payload = msg.payload if isinstance(msg.payload, Mapping) else {}
        if isinstance(payload.get("topic"), str) and payload["topic"].strip():
            topics.add(payload["topic"].strip())
        if "confidence_vector" in payload and payload["confidence_vector"] is not None:
            pvec = _validate_non_negative_vector(
                payload["confidence_vector"], label=f"inbox[{msg.sender_id}].confidence_vector", expected_len=n_axes
            )
            vecs.append(_normalize_simplex(pvec, label=f"inbox[{msg.sender_id}].confidence_vector"))
        if payload.get("abstained") is True or payload.get("dissent"):
            tagged_signals.append(_extract_inbox_dissent_entry(msg, payload))
    tagged_signals.sort(key=lambda pair: pair[0])
    return vecs, [sig for _k, sig in tagged_signals]


def _blend_and_arbitrate_cell(
    cell_id: str,
    self_vec: tuple[float, ...],
    peer_vecs: Sequence[tuple[float, ...]],
    dissent_signals: list[dict[str, Any]],
) -> tuple[tuple[float, ...], dict[str, Any]]:
    """Blend cell confidence vector with peer vectors and evaluate Theorem 15 consensus."""
    if not peer_vecs:
        c_idx, _ = _vector_argmax(self_vec)
        return self_vec, {
            "verdict": "SOLO_BASELINE",
            "d_k_disagreement": 0.0,
            "coherence_c_k": 1.0,
            "consensus_domain": EDDBMS_DOMAIN_AXES[c_idx],
        }
    n_axes = len(EDDBMS_DOMAIN_AXES)
    mean_peer = [sum(vec[i] for vec in peer_vecs) / float(len(peer_vecs)) for i in range(n_axes)]
    blended = _normalize_simplex([0.5 * self_vec[i] + 0.5 * mean_peer[i] for i in range(n_axes)])
    arb = evaluate_consensus_arbitration([self_vec, *peer_vecs], min_agents=2)
    c_idx = int(arb["consensus_argmax"])
    info = {
        "verdict": arb["verdict"],
        "d_k_disagreement": round(float(arb["d_k_disagreement"]), 8),
        "coherence_c_k": round(float(arb["coherence_c_k"]), 6),
        "consensus_domain": EDDBMS_DOMAIN_AXES[c_idx],
    }
    if arb["verdict"] != "COORDINATE_CONSENSUS":
        dissent_signals.append({"cell": cell_id, "verdict": arb["verdict"], "coherence_c_k": info["coherence_c_k"]})
    return blended, info


def synthesize_coupled_cell_state(
    cell_id: str,
    sister: SisterModelSpec,
    domain_module: str,
    pre_state: Mapping[str, Any],
    neighbor_states: Mapping[str, Mapping[str, Any]],
    neighbor_revisions: Mapping[str, int],
    inbox: Sequence[Any],
    tick_num: int,
) -> dict[str, Any]:
    """Synthesize deterministic Jacobi neighbor-coupled cell state with Theorem 15 metrics."""
    base = copy.deepcopy(dict(pre_state))
    nb_ids = list(neighbor_revisions.keys())
    n_axes = len(EDDBMS_DOMAIN_AXES)
    if "confidence_vector" in base and base["confidence_vector"] is not None:
        raw_self = _validate_non_negative_vector(
            base["confidence_vector"], label=f"cell[{cell_id}].confidence_vector", expected_len=n_axes
        )
        self_vec = _normalize_simplex(raw_self, label=f"cell[{cell_id}].confidence_vector")
    else:
        self_vec = _domain_seed_vector(domain_module)
    topics: set[str] = set()
    peer_vecs = _collect_neighbor_vectors(neighbor_states, topics)
    inbox_vecs, dissent_signals = _collect_inbox_signals(inbox, topics)
    blended, consensus_info = _blend_and_arbitrate_cell(cell_id, self_vec, [*peer_vecs, *inbox_vecs], dissent_signals)
    dissent_signals.sort(key=_dissent_signal_sort_key)

    base["last_tick"] = tick_num
    base["coupled_neighbors"] = nb_ids
    base["neighbor_revisions"] = {nid: neighbor_revisions[nid] for nid in nb_ids}
    base["inbox_count"] = len(inbox)
    base["last_messages"] = [
        {
            "message_id": m.message_id,
            "from": m.sender_id,
            "topic": m.topic,
            "epistemic_lane": m.epistemic_lane,
            "sha256": m.sha256,
            "payload": copy.deepcopy(m.payload),
        }
        for m in inbox
    ]
    base["confidence_vector"] = list(blended)
    base["neighbor_domains"] = {nid: str(neighbor_states[nid].get("domain_module", "")) for nid in nb_ids}
    base["active_topics"] = sorted(topics)
    base["neighbor_consensus"] = consensus_info
    base["dissent_signals"] = dissent_signals
    base["synthesis_summary"] = (
        f"{sister.name}@{domain_module} tick={tick_num} inbox={len(inbox)} "
        f"verdict={consensus_info['verdict']} focus={consensus_info['consensus_domain']}"
    )
    return base


# ---------------------------------------------------------------------------
# EpistemicBlackboard Audit Spine & Multi-Sister Roundtable Execution
# ---------------------------------------------------------------------------


def _load_blackboard_class() -> Any | None:
    """Lazily load EpistemicBlackboard without creating a hard top-level dependency."""
    try:
        from zoe_autonomy.shared_reasoning.blackboard import EpistemicBlackboard
        return EpistemicBlackboard
    except ImportError:
        za_src = str(Path(__file__).resolve().parents[3] / "components" / "Zoe-Autonomy" / "src")
        if Path(za_src).is_dir() and za_src not in sys.path:
            sys.path.insert(0, za_src)
        try:
            from zoe_autonomy.shared_reasoning.blackboard import EpistemicBlackboard
            return EpistemicBlackboard
        except ImportError:
            return None


def _resolve_blackboard(blackboard_dir: str | Path | None, blackboard: Any) -> Any | None:
    """Resolve an EpistemicBlackboard instance from an object or directory path."""
    if blackboard is not None:
        return blackboard
    if blackboard_dir is None:
        return None
    bb_cls = _load_blackboard_class()
    return bb_cls(root=blackboard_dir) if bb_cls is not None else None


def record_roundtable_to_blackboard(
    *,
    blackboard_dir: str | Path | None = None,
    blackboard: Any = None,
    topic: str,
    chairs: Sequence[str],
    arbitration: Mapping[str, Any],
    dissent: Sequence[HexDissentRecord],
    blocked: bool,
) -> dict[str, Any]:
    """Record roundtable measurement, evidence, and gated belief/proposal on EpistemicBlackboard."""
    bb = _resolve_blackboard(blackboard_dir, blackboard)
    if bb is None:
        return {"recorded": False, "available": False, "reason": "EpistemicBlackboard unavailable"}

    verdict = str(arbitration.get("verdict", "ABSTAIN"))
    d_k = float(arbitration.get("d_k_disagreement", 0.0))
    c_k = float(arbitration.get("coherence_c_k", 0.0))
    passed = (not blocked) and (not bool(arbitration.get("abstained", False)))

    # Lane 1: Raw deterministic Theorem 15 measurement.
    meas = bb.post_measurement(
        source_agent=f"hex_roundtable:{chairs[0] if chairs else 'zoe'}",
        input_desc=topic[:160],
        method=ROUNDTABLE_CONTRACT,
        scope="9_sister_hex_mesh",
        limitations="Deterministic 0-token Theorem 15 synthesis; advisory only, external_actions=0.",
        value={"verdict": verdict, "d_k_disagreement": d_k, "coherence_c_k": c_k, "chairs": list(chairs), "blocked": blocked},
        sampled_only=False,
    )
    # Lane 2: Independent verifier promotion (negative evidence if blocked or abstained).
    ev = bb.promote_to_evidence(
        meas.record_id,
        verifier_name=f"hex_verifier:{chairs[-1] if chairs else 'mono'}",
        passed=passed,
        rationale=f"Theorem 15 arbitration verdict={verdict}, D_K={d_k:.6f}, C_K={c_k:.6f}, dissent_count={len(dissent)}, blocked={blocked}",
    )
    belief_id, proposal_id = _maybe_commit_belief_and_proposal(bb, ev.record_id, passed, topic, arbitration, c_k)
    integrity = bb.verify_integrity(raise_on_error=True)
    return {
        "recorded": True,
        "available": True,
        "valid": bool(integrity.get("valid", True)),
        "measurement_id": meas.record_id,
        "evidence_id": ev.record_id,
        "belief_id": belief_id,
        "proposal_id": proposal_id,
        "chain_head": integrity.get("chain_head"),
        "blackboard_sha256": integrity.get("blackboard_sha256"),
    }


def _maybe_commit_belief_and_proposal(
    bb: Any,
    evidence_id: str,
    passed: bool,
    topic: str,
    arbitration: Mapping[str, Any],
    c_k: float,
) -> tuple[str | None, str | None]:
    """Commit Lane 3 belief update and Lane 4 REVIEW_REQUIRED proposal iff evidence passed."""
    if not passed:
        return (None, None)
    domain = str(arbitration.get("consensus_domain", "PROJECT_MANAGEMENT"))
    bel = bb.update_belief(
        [evidence_id],
        f"Hex roundtable consensus on {domain} ({arbitration.get('verdict')}) for: {topic[:120]}",
        round(min(0.45, c_k * 0.35), 6),
        subject=f"hex_roundtable:{domain}",
        relation="theorem15_consensus",
        confidence=float(arbitration.get("consensus_confidence", 0.5)),
    )
    prop = bb.propose_action(
        bel.record_id,
        "REVIEW_HEX_ROUNDTABLE",
        target="human_operator",
        reversible=True,
        rationale="CONSTITUTION.md Art. III & IX.3: review required; external_actions=0.",
    )
    return (bel.record_id, prop.record_id)


def _resolve_roundtable_chairs(
    mesh: Any,
    topic: str,
    chairs: Sequence[str] | None,
    hw_profile: str | None,
) -> tuple[list[str], list[SisterModelSpec], dict[str, Any]]:
    """Resolve >= 2 distinct mesh cells for the roundtable chairs."""
    routed = route_prompt_to_sister(topic, hw_profile=hw_profile)
    if chairs is None:
        specs = [routed["lead"], routed["support"], routed["verifier"]]
        return [mesh.resolve_cell_id(s.name) for s in specs], specs, routed
    resolved_ids: list[str] = []
    specs_out: list[SisterModelSpec] = []
    for raw in chairs:
        cid = mesh.resolve_cell_id(raw)
        if cid not in resolved_ids:
            resolved_ids.append(cid)
            specs_out.append(mesh.cell(cid).sister)
    if len(resolved_ids) < 2:
        raise ValueError("Roundtable chairs must resolve to at least 2 distinct cells on the mesh")
    return resolved_ids, specs_out, routed


def _build_chair_vectors(
    specs: Sequence[SisterModelSpec],
    cell_ids: Sequence[str],
    topic: str,
    peer_confidence_vectors: Mapping[str, Sequence[float]] | None,
) -> list[tuple[float, ...]]:
    """Build or validate per-chair 6-axis confidence vectors."""
    vectors: list[tuple[float, ...]] = []
    n_axes = len(EDDBMS_DOMAIN_AXES)
    for idx, (spec, cid) in enumerate(zip(specs, cell_ids)):
        role_bias = "chair" if idx == 0 else ("verifier" if idx == len(specs) - 1 else "support")
        has_custom = False
        custom: Any = None
        if peer_confidence_vectors is not None:
            if cid in peer_confidence_vectors:
                custom = peer_confidence_vectors[cid]
                has_custom = True
            elif spec.name in peer_confidence_vectors:
                custom = peer_confidence_vectors[spec.name]
                has_custom = True
        if has_custom:
            validated = _validate_non_negative_vector(
                custom, label=f"Confidence vector for {cid!r}", expected_len=n_axes
            )
            vectors.append(_normalize_simplex(validated, label=f"Confidence vector for {cid!r}"))
        else:
            vectors.append(sister_confidence_vector(spec, topic, role_bias=role_bias))
    return vectors


def _build_handoff_packets(
    mesh: Any,
    *,
    topic: str,
    cell_ids: Sequence[str],
    specs: Sequence[SisterModelSpec],
    vectors: Sequence[tuple[float, ...]],
    arbitration: Mapping[str, Any],
    dissent: Sequence[HexDissentRecord],
    lane: str,
    blocked: bool,
) -> list[HexHandoffPacket]:
    """Construct signed HexHandoffPackets along shared-wall shortest paths."""
    pairs: list[tuple[int, int, str]] = [
        (i, i + 1, "handoff" if i == 0 else "verification") for i in range(len(cell_ids) - 1)
    ]
    if not blocked and len(cell_ids) >= 2:
        pairs.append((len(cell_ids) - 1, 0, "synthesis_return"))
    verdict, domain = str(arbitration["verdict"]), str(arbitration["consensus_domain"])
    packets: list[HexHandoffPacket] = []
    for seq_idx, (src_i, dst_i, role) in enumerate(pairs, start=1):
        src_id, dst_id = cell_ids[src_i], cell_ids[dst_i]
        packets.append(
            HexHandoffPacket(
                packet_id=f"pkt-{seq_idx:03d}-{src_id}-to-{dst_id}",
                sender_sister=specs[src_i].name,
                receiver_sister=specs[dst_i].name,
                role=role,
                topic=topic,
                summary=f"{specs[src_i].name}->{specs[dst_i].name} ({role}): verdict={verdict}, domain={domain}, C_K={arbitration['coherence_c_k']:.4f}",
                claims=(f"verdict={verdict}", f"consensus_domain={domain}"),
                confidence_vector=vectors[src_i],
                shared_wall_path=tuple(mesh.shortest_path(src_id, dst_id)),
                open_questions=tuple(d.reason for d in dissent[:3]),
                dissent=tuple(dissent),
                epistemic_lane=lane,
            )
        )
    return packets


def _dispatch_roundtable_packets(mesh: Any, packets: Sequence[HexHandoffPacket], lane: str, blocked: bool) -> str:
    """Route handoff packets along mesh walls when not blocked and return safe_lane."""
    safe_lane, _ = mesh_safe_lane(lane)
    if not blocked:
        for pkt in packets:
            src_id = mesh.resolve_cell_id(pkt.sender_sister)
            dst_id = mesh.resolve_cell_id(pkt.receiver_sister)
            mesh.route_message(src_id, dst_id, f"roundtable.handoff.{pkt.role}", pkt.to_mesh_payload(), epistemic_lane=safe_lane)
    return safe_lane


def run_hex_roundtable(
    mesh: Any,
    topic: str,
    *,
    chairs: Sequence[str] | None = None,
    hw_profile: str | None = None,
    ticks: int = 2,
    peer_confidence_vectors: Mapping[str, Sequence[float]] | None = None,
    blackboard_dir: str | Path | None = None,
    blackboard: Any = None,
    coherence_min: float = 0.45,
    epistemic_lane: str = "advisory_proposal",
) -> dict[str, Any]:
    """Run a 0-token multi-sister hex roundtable with Theorem 15 arbitration & Art. IX.3 dissent."""
    clean_topic = _require_text(topic, "topic")
    if isinstance(ticks, bool) or not isinstance(ticks, int) or ticks < 0:
        raise ValueError(f"ticks must be a non-negative non-bool int, got {ticks!r}")
    lane = validate_roundtable_lane(epistemic_lane)

    screen = _screen_routed_topic(clean_topic)
    blocked = bool(screen.get("blocked", False))
    blocked_reasons = tuple(str(r) for r in screen.get("reasons", ()))
    cell_ids, specs, routed = _resolve_roundtable_chairs(mesh, clean_topic, chairs, hw_profile)
    vectors = _build_chair_vectors(specs, cell_ids, clean_topic, peer_confidence_vectors)
    arb = arbitrate_roundtable_consensus(vectors, [s.name for s in specs], clean_topic, coherence_min=coherence_min)
    if blocked:
        arb.update({"verdict": "ABSTAIN", "abstained": True, "reason": "constitutional_guard_blocked"})

    dissent = extract_dissent_records(
        arb, vectors, [s.name for s in specs], clean_topic, epistemic_lane=lane, blocked_reasons=blocked_reasons if blocked else ()
    )
    packets = _build_handoff_packets(
        mesh, topic=clean_topic, cell_ids=cell_ids, specs=specs, vectors=vectors, arbitration=arb, dissent=dissent, lane=lane, blocked=blocked
    )
    safe_lane = _dispatch_roundtable_packets(mesh, packets, lane, blocked)
    tick_hashes = [r.trace_sha256 for r in [mesh.step_coupled_tick() for _ in range(ticks)]]
    bb_spine = (
        record_roundtable_to_blackboard(
            blackboard_dir=blackboard_dir, blackboard=blackboard, topic=clean_topic, chairs=cell_ids, arbitration=arb, dissent=dissent, blocked=blocked
        )
        if (blackboard_dir is not None or blackboard is not None)
        else None
    )
    meta = roundtable_constitutional_metadata(safe_lane, read_only=True)
    if lane == "review_required":
        meta["review_status"] = "REVIEW_REQUIRED"
    rt_sha = sha256_canonical(
        {
            "contract": ROUNDTABLE_CONTRACT, "topic": clean_topic, "chairs": cell_ids, "verdict": arb["verdict"],
            "d_k": arb["d_k_disagreement"], "c_k": arb["coherence_c_k"],
            "packet_hashes": [p.sha256 for p in packets], "dissent_hashes": [d.sha256 for d in dissent], "tick_trace_hashes": tick_hashes,
        }
    )
    return {
        "contract": ROUNDTABLE_CONTRACT, "topic": clean_topic, "hw_profile": routed["hw_profile"],
        "chairs": cell_ids, "chair_names": [s.name for s in specs], "verdict": arb["verdict"],
        "abstained": bool(arb["abstained"]), "blocked": blocked, "reasons": list(blocked_reasons),
        "consensus": arb, "handoff_packets": [p.to_dict() for p in packets], "dissent": [d.to_dict() for d in dissent],
        "ticks_executed": ticks, "tick_trace_hashes": tick_hashes, "roundtable_sha256": rt_sha,
        "blackboard_spine": bb_spine, "tamper_evidence_only": True, "authentication_proof": False,
        "constitutional": meta, **meta,
    }


# ---------------------------------------------------------------------------
# Workbench 7th AES Pane & Honeycomb Petal Capsule / Roundtable Bridge
# ---------------------------------------------------------------------------


def default_honeycomb_registry_path() -> Path:
    """Resolve ~/.gemini/config/honeycomb_rooms.json dynamically at call time."""
    return Path.home() / ".gemini" / "config" / "honeycomb_rooms.json"


def default_honeycomb_roundtables_dir() -> Path:
    """Resolve ~/.gemini/config/honeycomb_roundtables dynamically at call time."""
    return Path.home() / ".gemini" / "config" / "honeycomb_roundtables"


def _derive_mesh_roundtable_vectors(mesh: Any, topic: str, active_sister: str) -> tuple[list[str], list[tuple[float, ...]]]:
    """Select active sister + up to 2 neighbors and derive their 6-axis confidence vectors."""
    lead_cell = mesh.cell(active_sister)
    selected = [lead_cell, *[mesh.cell(nid) for nid in list(mesh.neighbors(lead_cell.cell_id))[:2]]]
    for cell in sorted(mesh.cells(), key=lambda c: c.sister.slot):
        if len(selected) >= 3:
            break
        if cell.cell_id not in {c.cell_id for c in selected}:
            selected.append(cell)
    names = [c.sister.name for c in selected]
    vectors: list[tuple[float, ...]] = []
    n_axes = len(EDDBMS_DOMAIN_AXES)
    for idx, cell in enumerate(selected):
        if "confidence_vector" in cell.state and cell.state["confidence_vector"] is not None:
            validated = _validate_non_negative_vector(
                cell.state["confidence_vector"], label=f"cell[{cell.cell_id}].confidence_vector", expected_len=n_axes
            )
            vectors.append(_normalize_simplex(validated, label=f"cell[{cell.cell_id}].confidence_vector"))
        else:
            role_bias = "chair" if idx == 0 else ("verifier" if idx == len(selected) - 1 else "support")
            vectors.append(sister_confidence_vector(cell.sister, topic, role_bias=role_bias))
    return names, vectors


def _resolve_arbitration_chairs(mesh: Any, arbitration: Mapping[str, Any], default_names: list[str]) -> list[str]:
    """Extract canonical sister chair names from an arbitration result when present."""
    raw_chairs = arbitration.get("chair_names") or arbitration.get("chairs")
    if isinstance(raw_chairs, (str, bytes, bytearray)) or not isinstance(raw_chairs, Sequence):
        return default_names
    resolved: list[str] = []
    for ch in raw_chairs:
        if not isinstance(ch, str):
            raise RoundtableConstitutionalError(f"Arbitration chair must be str, got {type(ch).__name__}")
        name = ch.strip()
        if not name:
            continue
        try:
            resolved.append(mesh.cell(name).sister.name)
        except (KeyError, ValueError) as exc:
            raise RoundtableConstitutionalError(f"Unknown arbitration chair sister {name!r}: {exc}") from exc
    return resolved or default_names


def build_workbench_roundtable_state(
    mesh: Any,
    *,
    topic: str = "Workbench Roundtable",
    active_sister: str = "Zoe",
    capsules: Mapping[str, Any] | None = None,
    roundtables: Mapping[str, Any] | None = None,
    arbitration: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    """Build 0-tick, 0-token roundtable summary state for the 7th GEM AES pane."""
    names, vectors = _derive_mesh_roundtable_vectors(mesh, topic, active_sister)
    if arbitration is None:
        arb = arbitrate_roundtable_consensus(vectors, names, topic)
        dissent = [d.to_dict() for d in extract_dissent_records(arb, vectors, names, topic)]
        handoff_packets: list[dict[str, Any]] = []
        blocked = False
    else:
        arb = dict(arbitration.get("consensus", arbitration))
        dissent = [_sanitize_for_mesh(dict(d)) for d in arbitration.get("dissent", ())]
        handoff_packets = [_sanitize_for_mesh(dict(p)) for p in arbitration.get("handoff_packets", ())]
        blocked = bool(arbitration.get("blocked", False))
        names = _resolve_arbitration_chairs(mesh, arbitration, names)

    paths = [list(mesh.shortest_path(names[i], names[i + 1])) for i in range(len(names) - 1)]
    if len(names) >= 2:
        paths.append(list(mesh.shortest_path(names[-1], names[0])))
    meta = roundtable_constitutional_metadata("advisory_proposal", read_only=True)
    return {
        "contract": ROUNDTABLE_CONTRACT, "topic": topic, "active_sister": active_sister, "chairs": names,
        "verdict": str(arb.get("verdict", "ABSTAIN")),
        "d_k_disagreement": float(arb.get("d_k_disagreement", 0.0)),
        "coherence_c_k": float(arb.get("coherence_c_k", 0.0)),
        "consensus_domain": str(arb.get("consensus_domain", "PROJECT_MANAGEMENT")),
        "consensus_confidence": float(arb.get("consensus_confidence", 0.0)),
        "abstained": bool(arb.get("abstained", False)), "blocked": blocked,
        "dissent": dissent, "dissent_count": len(dissent), "handoff_paths": paths, "handoff_packets": handoff_packets,
        "petal_count": len(capsules) if capsules is not None else 0,
        "roundtable_count": len(roundtables) if roundtables is not None else 0,
        "epistemic_lane": "advisory_proposal", "constitutional": meta,
        "tamper_evidence_only": True, "authentication_proof": False,
    }


def _populate_capsule_defaults(cap: dict[str, Any], room_key: str, room: Mapping[str, Any], sister: str, lane: str) -> None:
    """Populate backward-compatible Contract § 3 defaults on a mutable capsule dict."""
    cap.setdefault("title", str(room.get("title") or room_key))
    cap["sister"] = sister
    for list_key in ("ideas", "files", "decisions", "open_questions"):
        cap.setdefault(list_key, [])
    cap.setdefault("summary", "")
    cap.setdefault("captured_at", cap.get("extracted_at") or "")
    cap["epistemic_lane"] = lane
    coord = CANONICAL_SISTER_COORDS.get(sister)
    role = CANONICAL_SISTER_ROLES.get(sister, "")
    if coord is not None:
        cap["hex_coord"] = [coord[0], coord[1]]
    if role:
        cap["canonical_role"] = role


def _require_optional_list_fields(mapping: Mapping[str, Any], keys: tuple[str, ...], prefix: str) -> None:
    """Validate that present non-None fields are list or tuple sequences (not str/bytes/dict)."""
    for key in keys:
        val = mapping.get(key)
        if val is not None and (isinstance(val, (str, bytes, bytearray)) or not isinstance(val, (list, tuple))):
            raise RoundtableConstitutionalError(f"{prefix}.{key} must be a list or tuple")


def _require_optional_str_fields(mapping: Mapping[str, Any], keys: tuple[str, ...], prefix: str) -> None:
    """Validate that present non-None fields are str."""
    for key in keys:
        val = mapping.get(key)
        if val is not None and not isinstance(val, str):
            raise RoundtableConstitutionalError(f"{prefix}.{key} must be a str")


def normalize_petal_capsule(room_key: str, room: Mapping[str, Any]) -> dict[str, Any]:
    """Normalize a Honeycomb room's Petal Capsule preserving legacy & M3 Contract § 3 keys."""
    validate_roundtable_constitutional(room)
    _require_optional_str_fields(room, ("title", "sister"), f"room[{room_key}]")
    raw_cap = room.get("capsule")
    if raw_cap is not None and not isinstance(raw_cap, Mapping):
        raise RoundtableConstitutionalError(f"capsule[{room_key}] must be a Mapping")
    cap = copy.deepcopy(dict(raw_cap)) if isinstance(raw_cap, Mapping) else {}
    validate_roundtable_constitutional(cap)
    _require_optional_list_fields(cap, ("ideas", "files", "decisions", "open_questions", "recent_prompts"), f"capsule[{room_key}]")
    _require_optional_str_fields(cap, ("summary", "title", "sister", "captured_at", "extracted_at", "epistemic_lane"), f"capsule[{room_key}]")
    if cap.get("constitutional") is not None and not isinstance(cap["constitutional"], Mapping):
        raise RoundtableConstitutionalError(f"capsule[{room_key}].constitutional must be a Mapping")

    sister_raw = str(cap.get("sister") or room.get("sister") or "zoe").strip().lower()
    safe_lane, rev_status = mesh_safe_lane(str(cap.get("epistemic_lane") or "advisory_proposal"))
    _populate_capsule_defaults(cap, room_key, room, sister_raw, safe_lane)
    if rev_status is not None:
        cap["review_status"] = rev_status

    const = roundtable_constitutional_metadata(safe_lane, read_only=True)
    if isinstance(cap.get("constitutional"), Mapping):
        const.update(validate_roundtable_constitutional(cap["constitutional"]))
        const["epistemic_lane"] = safe_lane
    cap["constitutional"] = const
    cap["tamper_evidence_only"] = True
    cap["authentication_proof"] = False
    cap["sha256"] = sha256_canonical({k: v for k, v in cap.items() if k != "sha256"})
    return normalize_json_value(cap, label=f"capsule[{room_key}]")


def _normalize_roundtable_entry(slug: str, raw_rt: Mapping[str, Any]) -> dict[str, Any]:
    """Normalize a Honeycomb roundtable entry preserving legacy and M3 keys."""
    validate_roundtable_constitutional(raw_rt)
    rt = copy.deepcopy(dict(raw_rt))
    _require_optional_list_fields(rt, ("petals", "decisions", "conflicts", "detached_petals", "hex_routes"), f"roundtable[{slug}]")
    _require_optional_str_fields(
        rt,
        ("slug", "title", "name", "theme", "status", "brief_path", "conversation_id", "created_at", "updated_at", "closed_at"),
        f"roundtable[{slug}]",
    )
    rt.setdefault("slug", slug)
    rt.setdefault("title", str(rt.get("name") or slug))
    rt.setdefault("name", rt["title"])
    for str_key in ("brief_path", "conversation_id", "created_at"):
        rt.setdefault(str_key, "")
    for list_key in ("petals", "decisions", "conflicts", "detached_petals", "hex_routes"):
        rt.setdefault(list_key, [])
    rt.setdefault("status", "active")
    return normalize_json_value(rt, label=f"roundtable[{slug}]")


def import_honeycomb_registry_data(raw_data: Mapping[str, Any]) -> dict[str, Any]:
    """Validate and normalize parsed honeycomb_rooms.json data into capsules & roundtables."""
    if not isinstance(raw_data, Mapping):
        raise RoundtableConstitutionalError(f"Registry must be a Mapping, got {type(raw_data).__name__}")
    validate_roundtable_constitutional(raw_data)
    raw_version = raw_data.get("version", 1)
    if isinstance(raw_version, bool) or not isinstance(raw_version, int) or raw_version < 0:
        raise RoundtableConstitutionalError("Registry 'version' must be a non-negative non-bool int")
    raw_rooms = raw_data.get("rooms", {})
    raw_rts = raw_data.get("roundtables", {})
    if not isinstance(raw_rooms, Mapping) or not isinstance(raw_rts, Mapping):
        raise RoundtableConstitutionalError("Registry 'rooms' and 'roundtables' must be mappings")

    capsules: dict[str, dict[str, Any]] = {}
    rooms_out: dict[str, dict[str, Any]] = {}
    for key, room_val in raw_rooms.items():
        if not isinstance(room_val, Mapping):
            raise RoundtableConstitutionalError(f"Room {key!r} must be a mapping")
        norm_cap = normalize_petal_capsule(str(key), room_val)
        capsules[str(key)] = norm_cap
        room_copy = normalize_json_value(dict(room_val), label=f"room[{key}]")
        room_copy["capsule"] = copy.deepcopy(norm_cap)
        rooms_out[str(key)] = room_copy

    roundtables_out: dict[str, dict[str, Any]] = {}
    for slug, rt_val in raw_rts.items():
        if not isinstance(rt_val, Mapping):
            raise RoundtableConstitutionalError(f"Roundtable {slug!r} must be a mapping")
        roundtables_out[str(slug)] = _normalize_roundtable_entry(str(slug), rt_val)
    return {
        "contract": CAPSULE_BRIDGE_CONTRACT,
        "version": raw_version,
        "rooms": rooms_out,
        "capsules": capsules,
        "roundtables": roundtables_out,
        "constitutional": roundtable_constitutional_metadata("advisory_proposal", read_only=True),
    }


def _merge_roundtable_export_entry(slug: str, rt: Mapping[str, Any], existing_rt: dict[str, Any]) -> dict[str, Any]:
    """Merge a roundtable update onto an existing entry while preserving lifecycle metadata and SHA-256."""
    merged_rt = _normalize_roundtable_entry(slug, rt)
    if existing_rt:
        if existing_rt.get("created_at"):
            merged_rt["created_at"] = existing_rt["created_at"]
        if existing_rt.get("closed_at") and not merged_rt.get("closed_at"):
            merged_rt["closed_at"] = existing_rt["closed_at"]
        if existing_rt.get("status") == "closed" and merged_rt.get("status") in (None, "", "active"):
            merged_rt["status"] = "closed"
        for keep_key in ("brief_path", "conversation_id", "theme"):
            if not merged_rt.get(keep_key) and existing_rt.get(keep_key):
                merged_rt[keep_key] = existing_rt[keep_key]
        for list_key in ("decisions", "detached_petals"):
            if existing_rt.get(list_key) and not merged_rt.get(list_key):
                merged_rt[list_key] = copy.deepcopy(existing_rt[list_key])
        for text_key in ("name", "title"):
            if existing_rt.get(text_key) and (not rt.get(text_key) or merged_rt.get(text_key) == slug):
                merged_rt[text_key] = existing_rt[text_key]
    existing_rt.update(merged_rt)
    existing_rt["sha256"] = sha256_canonical({k: v for k, v in existing_rt.items() if k != "sha256"})
    return existing_rt


def build_petal_capsules_export(
    workbench_snapshot: Mapping[str, Any],
    capsules: Mapping[str, Any],
    roundtables: Mapping[str, Any],
    *,
    existing_registry: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    """Build a non-clobber Honeycomb capsule & roundtable export payload."""
    if existing_registry is not None:
        validate_roundtable_constitutional(existing_registry)
    validate_roundtable_constitutional(capsules)
    validate_roundtable_constitutional(roundtables)
    base = copy.deepcopy(dict(existing_registry)) if existing_registry is not None else {"version": 1, "rooms": {}, "roundtables": {}}
    rooms = base.setdefault("rooms", {})
    rts = base.setdefault("roundtables", {})
    if not isinstance(rooms, Mapping) or not isinstance(rts, Mapping):
        raise RoundtableConstitutionalError("Registry 'rooms' and 'roundtables' must be mappings")
    normalized_capsules: dict[str, dict[str, Any]] = {}
    for key, cap in capsules.items():
        prior = rooms.get(key, {}) if isinstance(rooms.get(key), Mapping) else {}
        norm_cap = normalize_petal_capsule(str(key), {**prior, "capsule": cap})
        room_entry = dict(prior)
        room_entry.setdefault("title", norm_cap.get("title", str(key)))
        room_entry.setdefault("sister", norm_cap.get("sister", "zoe"))
        room_entry["capsule"] = norm_cap
        rooms[str(key)] = room_entry
        normalized_capsules[str(key)] = copy.deepcopy(norm_cap)
    for slug, rt in roundtables.items():
        if isinstance(rt, Mapping):
            existing_rt = dict(rts.get(slug, {})) if isinstance(rts.get(slug), Mapping) else {}
            rts[str(slug)] = _merge_roundtable_export_entry(str(slug), rt, existing_rt)

    meta = roundtable_constitutional_metadata("advisory_proposal", read_only=True)
    return normalize_json_value(
        {
            "contract": CAPSULE_BRIDGE_CONTRACT, "version": int(base.get("version", 1)),
            "rooms": rooms, "roundtables": rts, "capsules": normalized_capsules,
            "workbench_design_id": workbench_snapshot.get("design_id"),
            "workbench_eddms_revision": workbench_snapshot.get("eddms_revision"),
            "roundtable_state": copy.deepcopy(workbench_snapshot.get("roundtable", {})),
            "tamper_evidence_only": True, "authentication_proof": False, "constitutional": meta, **meta,
        },
        label="petal_export",
    )


def _build_sync_hex_routes(
    mesh: Any,
    chosen_petals: Sequence[str],
    rooms_map: Mapping[str, Any],
) -> list[dict[str, Any]]:
    """Build Honeycomb-compatible shared-wall hex route dicts between consecutive petals."""
    routes: list[dict[str, Any]] = []
    for idx in range(len(chosen_petals) - 1):
        p1, p2 = chosen_petals[idx], chosen_petals[idx + 1]
        r1 = rooms_map.get(p1) if isinstance(rooms_map.get(p1), Mapping) else {}
        r2 = rooms_map.get(p2) if isinstance(rooms_map.get(p2), Mapping) else {}
        s1 = str(r1.get("sister") or "").strip().lower()
        s2 = str(r2.get("sister") or "").strip().lower()
        if s1 not in CANONICAL_SISTER_COORDS or s2 not in CANONICAL_SISTER_COORDS:
            continue
        path = list(mesh.shortest_path(s1, s2))
        dist = max(0, len(path) - 1)
        routes.append({
            "from_petal": p1,
            "to_petal": p2,
            "from_sister": s1,
            "to_sister": s2,
            "hex_distance": dist,
            "adjacent": dist == 1,
            "shortest_path": path,
        })
    return routes


def _build_sync_rt_entry(
    clean_slug: str,
    *,
    theme: str,
    chosen_petals: list[str],
    hex_routes: list[dict[str, Any]],
    rt_state: Mapping[str, Any],
    prior: Mapping[str, Any] | None = None,
    brief_path: str | Path | None = None,
    conversation_id: str | None = None,
    created_at: str | None = None,
) -> dict[str, Any]:
    """Assemble Contract §3 Honeycomb roundtable entry with Theorem 15 quorum and SHA-256."""
    prev = prior if isinstance(prior, Mapping) else {}
    now_ts = _utc_now_iso()
    bp_str = str(brief_path) if brief_path is not None else str(prev.get("brief_path") or "")
    cid_str = str(conversation_id) if conversation_id is not None else str(prev.get("conversation_id") or "")
    created_str = str(created_at) if created_at is not None else str(prev.get("created_at") or now_ts)
    quorum_dict = {
        "contract": "zoe-kloster-theorem15/v1",
        "verdict": str(rt_state.get("verdict", "ABSTAIN")),
        "d_k_disagreement": float(rt_state.get("d_k_disagreement", 0.0)),
        "coherence_c_k": float(rt_state.get("coherence_c_k", 0.0)),
        "consensus_domain": str(rt_state.get("consensus_domain", "PROJECT_MANAGEMENT")),
        "consensus_confidence": float(rt_state.get("consensus_confidence", 0.0)),
        "abstained": bool(rt_state.get("abstained", False)),
        "dissent": list(rt_state.get("dissent", ())),
    }
    entry: dict[str, Any] = {
        "slug": clean_slug,
        "name": str(prev.get("name") or clean_slug),
        "title": str(prev.get("title") or clean_slug),
        "theme": theme,
        "petals": chosen_petals,
        "status": str(prev.get("status") or "active"),
        "brief_path": bp_str,
        "conversation_id": cid_str,
        "created_at": created_str,
        "updated_at": now_ts,
        "closed_at": prev.get("closed_at"),
        "quorum_verdict": quorum_dict,
        "conflicts": list(rt_state.get("dissent", ())),
        "hex_routes": hex_routes,
        "decisions": list(prev.get("decisions") or ()),
        "detached_petals": list(prev.get("detached_petals") or ()),
        "epistemic_lane": "advisory_proposal",
        "constitutional": roundtable_constitutional_metadata("advisory_proposal", read_only=True),
    }
    entry["sha256"] = sha256_canonical({k: v for k, v in entry.items() if k != "sha256"})
    return entry


def prepare_honeycomb_roundtable_sync(
    mesh: Any,
    slug: str,
    *,
    active_sister: str,
    capsules: Mapping[str, Any],
    roundtables: Mapping[str, Any],
    rooms_map: Mapping[str, Any],
    petals: Sequence[str] | None = None,
    theme: str = "",
    brief_path: str | Path | None = None,
    conversation_id: str | None = None,
    created_at: str | None = None,
) -> tuple[dict[str, Any], dict[str, Any], str]:
    """Assemble synced Honeycomb roundtable entry, workbench state, and Markdown brief."""
    clean_slug = _require_text(slug, "slug")
    validate_roundtable_constitutional(capsules)
    validate_roundtable_constitutional(roundtables)
    validate_roundtable_constitutional(rooms_map)
    prior_rt = roundtables.get(clean_slug) if isinstance(roundtables.get(clean_slug), Mapping) else None
    if petals is not None:
        chosen_petals = [str(p) for p in petals]
    elif isinstance(prior_rt, Mapping) and prior_rt.get("petals"):
        chosen_petals = [str(p) for p in prior_rt["petals"]]
    else:
        chosen_petals = [str(p) for p in capsules.keys()]
    effective_theme = theme if theme else (str(prior_rt["theme"]) if isinstance(prior_rt, Mapping) and prior_rt.get("theme") else "")
    hex_routes = _build_sync_hex_routes(mesh, chosen_petals, rooms_map)
    rt_state = build_workbench_roundtable_state(
        mesh, topic=effective_theme or clean_slug, active_sister=active_sister, capsules=capsules, roundtables=roundtables
    )
    rt_entry = _build_sync_rt_entry(
        clean_slug,
        theme=effective_theme,
        chosen_petals=chosen_petals,
        hex_routes=hex_routes,
        rt_state=rt_state,
        prior=prior_rt,
        brief_path=brief_path,
        conversation_id=conversation_id,
        created_at=created_at,
    )
    updated_rts = {**roundtables, clean_slug: rt_entry}
    full_state = build_workbench_roundtable_state(
        mesh, topic=effective_theme or clean_slug, active_sister=active_sister, capsules=capsules, roundtables=updated_rts, arbitration=rt_state
    )
    brief_md = render_roundtable_brief_md(clean_slug, rt_entry, rooms_map, mesh=mesh, roundtable_state=rt_state)
    return rt_entry, full_state, brief_md


def _brief_theorem15_lines(roundtable: Mapping[str, Any], roundtable_state: Mapping[str, Any] | None) -> list[str]:
    """Format Theorem 15, dissent, and shared-wall hex route Markdown lines."""
    if not roundtable_state:
        return []
    lines = [
        "", "## Theorem 15 Arbitration",
        f"- **Verdict:** `{roundtable_state.get('verdict', 'ABSTAIN')}`",
        f"- **D_K Disagreement:** `{roundtable_state.get('d_k_disagreement', 0.0):.6f}`",
        f"- **Coherence C_K:** `{roundtable_state.get('coherence_c_k', 0.0):.6f}`",
        f"- **Consensus Domain:** `{roundtable_state.get('consensus_domain', 'PROJECT_MANAGEMENT')}`",
        "", "## Article IX.3 Dissent Ledger",
    ]
    dissent_list = roundtable_state.get("dissent", ())
    if dissent_list:
        lines.extend(f"- `{d.get('agent_or_sister')}` ({d.get('severity')}): {d.get('position')} — {d.get('reason')}" for d in dissent_list)
    else:
        lines.append("- None recorded.")
    if roundtable.get("hex_routes"):
        lines.extend(["", "## Shared-Wall Hex Routes"])
        for route in roundtable["hex_routes"]:
            steps = route.get("shortest_path", ()) if isinstance(route, Mapping) else route
            lines.append(f"- `{' -> '.join(str(x) for x in steps)}`")
    return lines


def render_roundtable_brief_md(
    slug: str,
    roundtable: Mapping[str, Any],
    rooms: Mapping[str, Any],
    *,
    mesh: Any = None,
    roundtable_state: Mapping[str, Any] | None = None,
) -> str:
    """Render a Honeycomb Roundtable Markdown brief with Theorem 15 verdict, dissent & hex routes."""
    del mesh  # Routes are rendered from precomputed roundtable['hex_routes'].
    title = str(roundtable.get("title") or roundtable.get("name") or slug)
    petals = [str(p) for p in roundtable.get("petals", ())]
    lines = [
        f"# Roundtable: {title}", "",
        f"- **Slug:** `{slug}`",
        f"- **Status:** `{roundtable.get('status', 'active')}`",
        f"- **Theme:** {roundtable.get('theme') or 'Cross-petal synthesis'}",
        f"- **Petals ({len(petals)}):** {', '.join(f'`{p}`' for p in petals) if petals else 'none'}",
        "", "## Petal Capsules",
    ]
    for pkey in petals:
        room = rooms.get(pkey, {}) if isinstance(rooms.get(pkey), Mapping) else {}
        cap = room.get("capsule", {}) if isinstance(room.get("capsule"), Mapping) else {}
        lines.append(f"- **`{pkey}`** (sister: `{cap.get('sister') or room.get('sister') or 'zoe'}`): {cap.get('summary') or '(no summary)'}")
    lines.extend(_brief_theorem15_lines(roundtable, roundtable_state))
    lines.extend(["", "## Constitutional Invariants", "- `epistemic_lane`: `advisory_proposal` (`external_actions=0`, `sentience_claimed=False`, `tokens_used=0`, `cloud_cost_usd=0.0`)"])
    return "\n".join(lines) + "\n"


__all__ = [
    "ATTRIBUTION_TEXT", "CAPSULE_BRIDGE_CONTRACT", "EDDBMS_DOMAIN_AXES",
    "FORBIDDEN_AUTONOMOUS_LANES", "HASH_CHAIN_SEMANTICS", "MESH_SAFE_LANES",
    "ROUNDTABLE_CONTRACT", "ROUNDTABLE_EPISTEMIC_LANES",
    "HexDissentRecord", "HexHandoffPacket",
    "RoundtableConstitutionalError", "RoundtableFirewallError", "RoundtableTamperError",
    "arbitrate_roundtable_consensus", "build_petal_capsules_export",
    "build_workbench_roundtable_state", "default_honeycomb_registry_path",
    "default_honeycomb_roundtables_dir", "extract_dissent_records",
    "import_honeycomb_registry_data", "mesh_safe_lane",
    "normalize_json_value", "normalize_petal_capsule",
    "prepare_honeycomb_roundtable_sync", "record_roundtable_to_blackboard",
    "render_roundtable_brief_md", "roundtable_constitutional_metadata",
    "run_hex_roundtable", "sha256_canonical", "sister_confidence_vector",
    "synthesize_coupled_cell_state", "validate_roundtable_constitutional",
    "validate_roundtable_lane", "verify_roundtable_sha256",
]
