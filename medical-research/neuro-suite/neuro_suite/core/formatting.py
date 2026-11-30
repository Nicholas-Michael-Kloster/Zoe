"""Formatting, em-dash hygiene, JSON envelope, and Markdown helpers for neuro_suite."""

from __future__ import annotations

import json
import re
import time
from collections.abc import Mapping
from typing import Any, cast

EM_DASH = "\u2014"
EN_DASH = "\u2013"

NON_CLINICAL_DISCLAIMER = (
    "Open computational biomedical research and personal workflow tooling only "
    "(advisory_only=True, clinical_action_authorized=False). NOT medical advice, "
    "clinical diagnosis, or treatment recommendation. Always verify findings with "
    "a qualified physician, neuro-oncologist, neurologist, or licensed pharmacist."
)


def strip_em_dashes(text: str, replacement: str = " - ") -> str:
    """Replace all U+2014 em dashes in text while avoiding double spacing."""
    if EM_DASH not in text:
        return text
    if replacement == " - ":
        text = text.replace(f" {EM_DASH} ", " - ")
    return text.replace(EM_DASH, replacement)


def clean_str(
    s: Any,
    *,
    replacement: str = " - ",
    collapse_whitespace: bool = True,
) -> str:
    """Sanitize arbitrary text by stripping U+2014/U+2013 and normalizing whitespace."""
    if s is None:
        return ""
    text = strip_em_dashes(str(s), replacement=replacement).replace(EN_DASH, "-")
    if collapse_whitespace:
        return re.sub(r"\s+", " ", text).strip()
    return text.strip()


def assert_no_em_dashes(text: str, *, context: str = "output") -> str:
    """Raise ValueError if text contains U+2014; otherwise return text unchanged."""
    if EM_DASH in text:
        idx = text.index(EM_DASH)
        raise ValueError(f"Prohibited U+2014 em dash detected in {context} at char {idx}")
    return text


def sanitize_structure(obj: Any) -> Any:
    """Recursively strip U+2014 characters from strings, dicts, lists, and tuples."""
    if isinstance(obj, str):
        return strip_em_dashes(obj)
    if isinstance(obj, Mapping):
        return {sanitize_structure(k): sanitize_structure(v) for k, v in obj.items()}
    if isinstance(obj, list):
        return [sanitize_structure(item) for item in obj]
    if isinstance(obj, tuple):
        return tuple(sanitize_structure(item) for item in obj)
    return obj


def utc_now_iso() -> str:
    """Return current UTC timestamp in ISO-8601 format (YYYY-MM-DDTHH:MM:SSZ)."""
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


def build_json_envelope(
    source: str,
    payload: Mapping[str, Any] | None = None,
    *,
    retrieved_utc: str | None = None,
    disclaimer: str | None = None,
    **extra: Any,
) -> dict[str, Any]:
    """Build standardized constitutional JSON output envelope with zero U+2014."""
    envelope: dict[str, Any] = {
        "source": strip_em_dashes(source),
        "retrieved_utc": retrieved_utc or utc_now_iso(),
        "disclaimer": strip_em_dashes(disclaimer or NON_CLINICAL_DISCLAIMER),
        "advisory_only": True,
        "clinical_action_authorized": False,
        "sentience_claimed": False,
    }
    if payload is not None:
        for key, value in payload.items():
            envelope[key] = value
    for key, value in extra.items():
        envelope[key] = value
    envelope["advisory_only"] = True
    envelope["clinical_action_authorized"] = False
    envelope["sentience_claimed"] = False
    return cast(dict[str, Any], sanitize_structure(envelope))


make_json_envelope = build_json_envelope


def dumps_json(data: Any, *, indent: int = 2) -> str:
    """Sanitize data, serialize to JSON, and assert zero U+2014 em dashes."""
    sanitized = sanitize_structure(data)
    rendered = json.dumps(sanitized, indent=indent, ensure_ascii=False, allow_nan=False)
    return assert_no_em_dashes(rendered, context="JSON output")


def render_md_header(
    title: str,
    *,
    source: str | None = None,
    retrieved_utc: str | None = None,
    metadata: Mapping[str, Any] | None = None,
    disclaimer: str | None = None,
) -> str:
    """Render standardized Markdown report header with non-clinical boundary."""
    ts = clean_str(retrieved_utc or utc_now_iso())
    lines = [
        f"# {clean_str(title)}",
        "",
        f"**Retrieved (UTC):** {ts}  ",
    ]
    if source:
        lines.append(f"**Source:** {clean_str(source)}  ")
    if metadata:
        for key, value in metadata.items():
            lines.append(f"**{clean_str(key)}:** {clean_str(value)}  ")
    lines.append(f"**Boundary:** {clean_str(disclaimer or NON_CLINICAL_DISCLAIMER)}")
    lines.append("")
    rendered = "\n".join(lines)
    return assert_no_em_dashes(rendered, context="Markdown header")


markdown_header = render_md_header


def render_md_footer(
    *,
    source: str | None = None,
    retrieved_utc: str | None = None,
    disclaimer: str | None = None,
) -> str:
    """Render standardized Markdown report footer with governance flags."""
    lines = [
        "---",
        f"**Disclaimer:** {clean_str(disclaimer or NON_CLINICAL_DISCLAIMER)}  ",
    ]
    if source:
        lines.append(f"**Source:** {clean_str(source)}  ")
    if retrieved_utc:
        lines.append(f"**Retrieved (UTC):** {clean_str(retrieved_utc)}  ")
    lines.append(
        "**Governance Flags:** advisory_only=True | "
        "clinical_action_authorized=False | sentience_claimed=False"
    )
    rendered = "\n".join(lines)
    return assert_no_em_dashes(rendered, context="Markdown footer")


markdown_footer = render_md_footer

__all__ = [
    "EM_DASH",
    "EN_DASH",
    "NON_CLINICAL_DISCLAIMER",
    "strip_em_dashes",
    "clean_str",
    "assert_no_em_dashes",
    "sanitize_structure",
    "utc_now_iso",
    "build_json_envelope",
    "make_json_envelope",
    "dumps_json",
    "render_md_header",
    "markdown_header",
    "render_md_footer",
    "markdown_footer",
]
