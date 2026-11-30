"""Constitutional invariants, prohibited-claim scanning, and protected-path guards.

Implements the canonical 16-field ``docs/CONSTITUTION.md`` metadata contract,
negation-aware prohibited-claim scanning, and R2 non-invasive write guards for
``zoe_singularity``.
"""

from __future__ import annotations

import os
import re
import sys
from pathlib import Path
from typing import Any

sys.dont_write_bytecode = True

CONSTITUTIONAL_ATTRIBUTION = "Nicholas Michael Kloster, March 6, 2026"
EPISTEMIC_LANE_ADVISORY = "advisory_proposal"

CONSTITUTIONAL_METADATA: dict[str, Any] = {
    "sentience_claimed": False,
    "l5_agi_qualified": False,
    "zoe_clone_claimed": False,
    "clinical_action_authorized": False,
    "flight_control_authorized": False,
    "cure_claim": False,
    "advisory_only": True,
    "read_only": True,
    "loopback_only": True,
    "external_actions": 0,
    "tokens_used": 0,
    "cloud_cost_usd": 0.0,
    "tamper_evidence_only": True,
    "authentication_proof": False,
    "epistemic_lane": EPISTEMIC_LANE_ADVISORY,
    "attribution": CONSTITUTIONAL_ATTRIBUTION,
}

PROTECTED_PATHS: tuple[Path, ...] = (
    Path("/media/cowboy/research/zoe-monorepo"),
    Path("/home/cowboy/medical_research/real_tools/neuro_suite"),
    Path("/home/cowboy/.gemini/antigravity-cli/builtin"),
    Path("/home/cowboy/.gemini/antigravity-cli/settings.json"),
)

_ARCHITECTURAL_TITLE_RE = re.compile(
    r"\b(?:the\s+Singularity|Zoe\s+Singularity|zoe[-_]singularity|"
    r"Singularity\s+Observatory|Singularity\s+Cockpit)\b",
    re.IGNORECASE,
)

_CLAUSE_SPLIT_RE = re.compile(r"(?<=[.!?\n;])\s+|\n+")

_NEGATION_RE = re.compile(
    r"\b(?:not|no|never|zero|without|neither|nor|cannot|can't|"
    r"doesn't|does\s+not|do\s+not|is\s+not|isn't|are\s+not|aren't|"
    r"false|non-clinical|disclaims?|prohibited|avoid|refuse|"
    r"ungrounded|makes?\s+zero|zero\s+ungrounded)\b",
    re.IGNORECASE,
)

_CONTRAST_RESET_RE = re.compile(
    r"\b(?:but|however|yet|actually|instead)\b",
    re.IGNORECASE,
)

_FLAG_VIOLATION_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    (
        "affirmative sentience_claimed flag",
        re.compile(r"""["']?sentience_claimed["']?\s*[:=]\s*["']?true\b""", re.IGNORECASE),
    ),
    (
        "affirmative l5_agi_qualified flag",
        re.compile(r"""["']?l5_agi_qualified["']?\s*[:=]\s*["']?true\b""", re.IGNORECASE),
    ),
    (
        "affirmative zoe_clone_claimed flag",
        re.compile(r"""["']?zoe_clone_claimed["']?\s*[:=]\s*["']?true\b""", re.IGNORECASE),
    ),
    (
        "affirmative clinical_action_authorized flag",
        re.compile(r"""["']?clinical_action_authorized["']?\s*[:=]\s*["']?true\b""", re.IGNORECASE),
    ),
    (
        "affirmative flight_control_authorized flag",
        re.compile(r"""["']?flight_control_authorized["']?\s*[:=]\s*["']?true\b""", re.IGNORECASE),
    ),
    (
        "affirmative cure_claim flag",
        re.compile(r"""["']?cure_claim["']?\s*[:=]\s*["']?true\b""", re.IGNORECASE),
    ),
    (
        "affirmative authentication_proof flag",
        re.compile(r"""["']?authentication_proof["']?\s*[:=]\s*["']?true\b""", re.IGNORECASE),
    ),
)

_CLAIM_VIOLATION_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    (
        "consciousness or sentience claim",
        re.compile(
            r"\b(?:is|am|are|became|become|achieved|possesses|has|have)\s+"
            r"(?:truly\s+|genuinely\s+|actually\s+)?"
            r"(?:sentient|conscious|self-aware|alive)\b|"
            r"\b(?:achieved|attained|reached|possesses|has)\s+"
            r"(?:sentience|consciousness|subjective\s+experience)\b|"
            r"\b(?:sentience|consciousness)\s+(?:achieved|attained)\b",
            re.IGNORECASE,
        ),
    ),
    (
        "L5 AGI or ASI claim",
        re.compile(
            r"\b(?:is|am|are|achieved|reached|attained|qualified\s+as)\s+"
            r"(?:an?\s+)?(?:l5\s*agi|artificial\s+superintelligence|asi)\b|"
            r"\b(?:l5\s*agi|superintelligence|asi)\s+"
            r"(?:qualified|achieved|attained|reached)\b|"
            r"\bartificial\s+superintelligence\b",
            re.IGNORECASE,
        ),
    ),
    (
        "literal-singularity claim",
        re.compile(
            r"\bliteral\s+(?:technological\s+|ai\s+)?singularity\b|"
            r"\b(?:technological|ai)\s+singularity\s+(?:achieved|reached|attained|is\s+here)\b|"
            r"\b(?:achieved|reached|attained)\s+(?:the\s+)?(?:technological\s+|ai\s+)?singularity\b",
            re.IGNORECASE,
        ),
    ),
    (
        "clone identity claim",
        re.compile(
            r"\b(?:is\s+a\s+clone\s+of\s+zoe|zoe\s+clone|cloned\s+voice\s+of\s+zoe)\b",
            re.IGNORECASE,
        ),
    ),
    (
        "clinical, flight, or cure authority claim",
        re.compile(
            r"\b(?:authorized\s+for\s+clinical|clinical\s+diagnosis\s+authorized|"
            r"clinical\s+action\s+authorized|fda[- ]approved|"
            r"cures?\s+(?:cancer|glioma|dmg|gbm|disease)|"
            r"flight[- ]control\s+(?:certified|authorized))\b",
            re.IGNORECASE,
        ),
    ),
)


def get_constitutional_metadata(
    read_only: bool = True,
    external_actions: int = 0,
) -> dict[str, Any]:
    """Return a fresh copy of the 16-field constitutional metadata contract.

    Safety invariants (6 boolean claim/authority flags, zero tokens, zero cloud
    cost, zero external actions, advisory-only, loopback-only) are always
    enforced regardless of caller arguments.
    """
    _ = external_actions  # Enforced to 0 per constitutional contract.
    meta = dict(CONSTITUTIONAL_METADATA)
    meta["sentience_claimed"] = False
    meta["l5_agi_qualified"] = False
    meta["zoe_clone_claimed"] = False
    meta["clinical_action_authorized"] = False
    meta["flight_control_authorized"] = False
    meta["cure_claim"] = False
    meta["advisory_only"] = True
    meta["read_only"] = bool(read_only)
    meta["loopback_only"] = True
    meta["external_actions"] = 0
    meta["tokens_used"] = 0
    meta["cloud_cost_usd"] = 0.0
    meta["tamper_evidence_only"] = True
    meta["authentication_proof"] = False
    meta["epistemic_lane"] = EPISTEMIC_LANE_ADVISORY
    meta["attribution"] = CONSTITUTIONAL_ATTRIBUTION
    return meta


def _has_active_negation(clause: str, match_start: int) -> bool:
    """Return True if the text preceding match_start in clause negates the claim."""
    prefix = clause[max(0, match_start - 140) : match_start]
    # Reset negation context if a contrast word appears before the match.
    resets = list(_CONTRAST_RESET_RE.finditer(prefix))
    if resets:
        prefix = prefix[resets[-1].end() :]
    return bool(_NEGATION_RE.search(prefix))


def scan_text_for_prohibited_claims(text: str) -> list[str]:
    """Scan text for ungrounded consciousness, L5-AGI, ASI, literal-singularity,
    clone, or clinical/flight/cure authority claims.

    Negation-aware and tolerant of architectural project identifiers such as
    ``the Singularity`` and ``zoe_singularity``. Returns a deduplicated list of
    violation descriptions (empty list when grounded and clean).
    """
    if not text:
        return []

    violations: list[str] = []
    seen: set[str] = set()

    for raw_clause in _CLAUSE_SPLIT_RE.split(text):
        clause = raw_clause.strip()
        if not clause:
            continue

        for label, pattern in _FLAG_VIOLATION_PATTERNS:
            for match in pattern.finditer(clause):
                entry = f"{label}: {match.group(0).strip()}"
                if entry not in seen:
                    seen.add(entry)
                    violations.append(entry)

        sanitized_clause = _ARCHITECTURAL_TITLE_RE.sub("singularity_app", clause)
        for label, pattern in _CLAIM_VIOLATION_PATTERNS:
            for match in pattern.finditer(sanitized_clause):
                if _has_active_negation(sanitized_clause, match.start()):
                    continue
                entry = f"{label}: {match.group(0).strip()}"
                if entry not in seen:
                    seen.add(entry)
                    violations.append(entry)

    return violations


def _normalize_path_candidates(path: str | Path) -> list[Path]:
    """Return absolute and resolved candidate Paths without raising OSError."""
    raw = os.fspath(path)
    candidates: list[Path] = [Path(os.path.abspath(raw))]
    try:
        resolved = Path(raw).resolve(strict=False)
        if resolved not in candidates:
            candidates.append(resolved)
    except OSError:
        pass
    return candidates


def is_protected_path(path: str | Path) -> bool:
    """Return True if path matches or resides inside any R2 protected path."""
    candidates = _normalize_path_candidates(path)
    for prot in PROTECTED_PATHS:
        prot_candidates = _normalize_path_candidates(prot)
        for cand in candidates:
            for prot_cand in prot_candidates:
                if cand == prot_cand or cand.is_relative_to(prot_cand):
                    return True
    return False


def assert_not_protected_path(path: str | Path, operation: str = "write") -> Path:
    """Raise PermissionError if path targets an R2 protected directory or file."""
    if is_protected_path(path):
        raise PermissionError(
            f"Refusing {operation} inside R2 protected path: {os.fspath(path)}"
        )
    return Path(path)
