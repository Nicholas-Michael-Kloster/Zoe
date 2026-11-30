"""Input validation and U.S. state / Census region helpers for neuro_suite."""

from __future__ import annotations

import math
import re
from datetime import date, datetime
from typing import Any


class ValidationError(ValueError):
    """Raised when user arguments or domain inputs fail validation (CLI exit 2)."""


US_STATES: dict[str, str] = {
    "AL": "Alabama",
    "AK": "Alaska",
    "AZ": "Arizona",
    "AR": "Arkansas",
    "CA": "California",
    "CO": "Colorado",
    "CT": "Connecticut",
    "DE": "Delaware",
    "FL": "Florida",
    "GA": "Georgia",
    "HI": "Hawaii",
    "ID": "Idaho",
    "IL": "Illinois",
    "IN": "Indiana",
    "IA": "Iowa",
    "KS": "Kansas",
    "KY": "Kentucky",
    "LA": "Louisiana",
    "ME": "Maine",
    "MD": "Maryland",
    "MA": "Massachusetts",
    "MI": "Michigan",
    "MN": "Minnesota",
    "MS": "Mississippi",
    "MO": "Missouri",
    "MT": "Montana",
    "NE": "Nebraska",
    "NV": "Nevada",
    "NH": "New Hampshire",
    "NJ": "New Jersey",
    "NM": "New Mexico",
    "NY": "New York",
    "NC": "North Carolina",
    "ND": "North Dakota",
    "OH": "Ohio",
    "OK": "Oklahoma",
    "OR": "Oregon",
    "PA": "Pennsylvania",
    "RI": "Rhode Island",
    "SC": "South Carolina",
    "SD": "South Dakota",
    "TN": "Tennessee",
    "TX": "Texas",
    "UT": "Utah",
    "VT": "Vermont",
    "VA": "Virginia",
    "WA": "Washington",
    "WV": "West Virginia",
    "WI": "Wisconsin",
    "WY": "Wyoming",
    "DC": "District of Columbia",
}

US_CENSUS_REGIONS: dict[str, tuple[str, ...]] = {
    "Northeast": (
        "Connecticut",
        "Maine",
        "Massachusetts",
        "New Hampshire",
        "New Jersey",
        "New York",
        "Pennsylvania",
        "Rhode Island",
        "Vermont",
    ),
    "Midwest": (
        "Illinois",
        "Indiana",
        "Iowa",
        "Kansas",
        "Michigan",
        "Minnesota",
        "Missouri",
        "Nebraska",
        "North Dakota",
        "Ohio",
        "South Dakota",
        "Wisconsin",
    ),
    "South": (
        "Alabama",
        "Arkansas",
        "Delaware",
        "District of Columbia",
        "Florida",
        "Georgia",
        "Kentucky",
        "Louisiana",
        "Maryland",
        "Mississippi",
        "North Carolina",
        "Oklahoma",
        "South Carolina",
        "Tennessee",
        "Texas",
        "Virginia",
        "West Virginia",
    ),
    "West": (
        "Alaska",
        "Arizona",
        "California",
        "Colorado",
        "Hawaii",
        "Idaho",
        "Montana",
        "Nevada",
        "New Mexico",
        "Oregon",
        "Utah",
        "Washington",
        "Wyoming",
    ),
}

_STATE_NAME_BY_LOWER: dict[str, str] = {
    name.lower(): name for name in US_STATES.values()
}
_REGION_BY_LOWER: dict[str, str] = {
    region.lower(): region for region in US_CENSUS_REGIONS
}
_STATE_TO_REGION: dict[str, str] = {
    state_name: region
    for region, states in US_CENSUS_REGIONS.items()
    for state_name in states
}

_ISO_RE = re.compile(
    r"^\d{4}-\d{2}-\d{2}"
    r"(?:[T ]\d{2}:\d{2}(?::\d{2}(?:\.\d+)?)?(?:Z|[+-]\d{2}:?\d{2})?)?$"
)


def normalize_state(raw: str | None, *, required: bool = False) -> str | None:
    """Normalize a 2-letter USPS code or full U.S. state/DC name."""
    if raw is None or not str(raw).strip():
        if required:
            raise ValidationError("U.S. state must not be empty.")
        return None
    if not isinstance(raw, str):
        raise ValidationError(f"U.S. state must be a string, got {type(raw).__name__}.")
    collapsed = re.sub(r"\s+", " ", raw.strip())
    upper = collapsed.upper()
    if upper in US_STATES:
        return US_STATES[upper]
    lower = collapsed.lower()
    if lower in _STATE_NAME_BY_LOWER:
        return _STATE_NAME_BY_LOWER[lower]
    raise ValidationError(
        f"Unknown U.S. state or code: {raw!r}. "
        "Use a valid 2-letter USPS code (e.g., MO) or full state name (e.g., Missouri)."
    )


def expand_region(region: str | None, *, required: bool = True) -> list[str]:
    """Expand a U.S. Census region name into its canonical list of state names."""
    if region is None or not str(region).strip():
        if required:
            valid = ", ".join(US_CENSUS_REGIONS.keys())
            raise ValidationError(
                f"U.S. Census region must not be empty. Valid regions: {valid}."
            )
        return []
    if not isinstance(region, str):
        raise ValidationError(
            f"U.S. Census region must be a string, got {type(region).__name__}."
        )
    key = re.sub(r"\s+", " ", region.strip()).lower()
    if key not in _REGION_BY_LOWER:
        valid = ", ".join(US_CENSUS_REGIONS.keys())
        raise ValidationError(
            f"Unknown U.S. Census region: {region!r}. Valid regions: {valid}."
        )
    canonical = _REGION_BY_LOWER[key]
    return list(US_CENSUS_REGIONS[canonical])


def state_to_region(state: str) -> str:
    """Map a U.S. state code or full name to its U.S. Census region."""
    canonical_state = normalize_state(state, required=True)
    assert canonical_state is not None
    return _STATE_TO_REGION[canonical_state]


def _parse_finite_float(value: Any, name: str) -> float:
    if isinstance(value, bool) or value is None:
        raise ValidationError(f"{name} must be a finite number, got {value!r}.")
    try:
        parsed = float(value)
    except (TypeError, ValueError) as exc:
        raise ValidationError(f"{name} must be a number, got {value!r}.") from exc
    if not math.isfinite(parsed):
        raise ValidationError(f"{name} must be finite, got {value!r}.")
    return parsed


def validate_positive_float(
    value: Any,
    name: str = "value",
    *,
    allow_zero: bool = False,
    max_value: float | None = None,
) -> float:
    """Validate a positive (or non-negative if allow_zero) finite float."""
    parsed = _parse_finite_float(value, name)
    if allow_zero:
        if parsed < 0.0:
            raise ValidationError(f"{name} must be >= 0, got {parsed}.")
    else:
        if parsed <= 0.0:
            raise ValidationError(f"{name} must be > 0, got {parsed}.")
    if max_value is not None and parsed > max_value:
        raise ValidationError(f"{name} must be <= {max_value}, got {parsed}.")
    return parsed


def validate_float_range(
    value: Any,
    min_val: float,
    max_val: float,
    name: str = "value",
) -> float:
    """Validate that value is a finite float in [min_val, max_val]."""
    if min_val > max_val:
        raise ValidationError(
            f"Invalid range for {name}: min_val ({min_val}) > max_val ({max_val})."
        )
    parsed = _parse_finite_float(value, name)
    if parsed < min_val or parsed > max_val:
        raise ValidationError(
            f"{name} must be between {min_val} and {max_val}, got {parsed}."
        )
    return parsed


validate_range = validate_float_range


def validate_int_range(
    value: Any,
    min_val: int,
    max_val: int,
    name: str = "value",
) -> int:
    """Validate that value is an integer (not bool or float) in [min_val, max_val]."""
    if min_val > max_val:
        raise ValidationError(
            f"Invalid range for {name}: min_val ({min_val}) > max_val ({max_val})."
        )
    if isinstance(value, bool) or isinstance(value, float) or value is None:
        raise ValidationError(f"{name} must be an integer, got {value!r}.")
    if isinstance(value, int):
        parsed = value
    elif isinstance(value, str):
        stripped = value.strip()
        if not stripped or not re.fullmatch(r"[+-]?\d+", stripped):
            raise ValidationError(f"{name} must be an integer, got {value!r}.")
        parsed = int(stripped)
    else:
        raise ValidationError(f"{name} must be an integer, got {value!r}.")
    if parsed < min_val or parsed > max_val:
        raise ValidationError(
            f"{name} must be between {min_val} and {max_val}, got {parsed}."
        )
    return parsed


def validate_iso_timestamp(
    value: Any,
    name: str = "timestamp",
    *,
    allow_date_only: bool = True,
) -> str:
    """Validate strict ISO-8601 date or timestamp string."""
    if not isinstance(value, str) or not value.strip():
        raise ValidationError(f"{name} must be a non-empty ISO-8601 string.")
    s = value.strip()
    if not _ISO_RE.match(s):
        raise ValidationError(
            f"{name} must be a valid ISO-8601 date/timestamp (e.g. 2026-11-27 or "
            f"2026-11-27T12:30:00Z), got {value!r}."
        )
    is_date_only = "T" not in s and " " not in s
    if not allow_date_only and is_date_only:
        raise ValidationError(
            f"{name} must include a time component (ISO-8601 datetime), got {value!r}."
        )
    try:
        if is_date_only:
            date.fromisoformat(s)
        else:
            datetime.fromisoformat(s)
    except ValueError as exc:
        raise ValidationError(f"{name} has invalid calendar/time value: {value!r}.") from exc
    return s


validate_iso_date = validate_iso_timestamp


def validate_nonempty_str(
    value: Any,
    name: str = "value",
    *,
    max_length: int | None = None,
) -> str:
    """Validate that value is a non-empty string after stripping whitespace."""
    if not isinstance(value, str):
        raise ValidationError(f"{name} must be a string, got {type(value).__name__}.")
    s = value.strip()
    if not s:
        raise ValidationError(f"{name} must not be empty.")
    if max_length is not None and len(s) > max_length:
        raise ValidationError(
            f"{name} exceeds maximum length of {max_length} characters (got {len(s)})."
        )
    return s


validate_non_empty = validate_nonempty_str

__all__ = [
    "ValidationError",
    "US_STATES",
    "US_CENSUS_REGIONS",
    "normalize_state",
    "expand_region",
    "state_to_region",
    "validate_positive_float",
    "validate_float_range",
    "validate_range",
    "validate_int_range",
    "validate_iso_timestamp",
    "validate_iso_date",
    "validate_nonempty_str",
    "validate_non_empty",
]
