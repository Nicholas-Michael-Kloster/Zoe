#!/usr/bin/env python3
"""Pure-stdlib OOXML PowerPoint (.pptx) structural, hygiene, and grounding validator.

Reads `.pptx` zip archives directly via Python's standard `zipfile` and
`xml.etree.ElementTree` modules (zero third-party dependencies, `0` cloud tokens).

Verifies:
  1. Valid OOXML zip structure with >= 1 slide (`ppt/slides/slide*.xml`)
  2. Non-empty text on every slide and per-slide word counts
  3. Zero literal `U+2014` em dashes (and zero HTML em-dash entities)
  4. Constitutional invariant coverage (advisory-only non-clinical research framing)
  5. Optional exact expected slide count and required grounded tokens / JSON metrics
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
import re
from typing import Any, Mapping, Sequence
import xml.etree.ElementTree as ET
import zipfile

from . import engine as me


PPTX_VALIDATOR_CONTRACT = "zoe-metacognition-pptx-validator/v1"

CONSTITUTIONAL_REQUIRED_STRINGS: tuple[str, ...] = (
    "advisory_only=True",
    "clinical_action_authorized=False",
    "cure_claim=False",
    "wet_lab_validation_required=True",
    "sentience_claimed=False",
    "zoe_clone_claimed=False",
    "l5_agi_qualified=False",
)

_SLIDE_XML_RE = re.compile(r"^ppt/slides/slide(\d+)\.xml$")
_EM_DASH_ENTITIES: tuple[str, ...] = (
    "\u2014",
    "&" + "mdash;",
    "&#" + "8212;",
    "&#x" + "2014;",
    "&#X" + "2014;",
)


def _canonical_sha384(payload: Mapping[str, Any]) -> str:
    raw = json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode("utf-8")
    return hashlib.sha384(raw).hexdigest()


def _extract_slide_texts_stdlib(pptx_path: Path) -> list[tuple[int, str]]:
    """Extract ordered (slide_number, joined_text) pairs from OOXML slides using stdlib zipfile."""
    slides: list[tuple[int, str]] = []
    with zipfile.ZipFile(pptx_path, "r") as zf:
        matched: list[tuple[int, str]] = []
        for name in zf.namelist():
            m = _SLIDE_XML_RE.match(name)
            if m:
                matched.append((int(m.group(1)), name))
        matched.sort(key=lambda pair: pair[0])
        for slide_num, member in matched:
            raw_xml = zf.read(member)
            root = ET.fromstring(raw_xml)
            chunks: list[str] = []
            for elem in root.iter():
                tag = elem.tag
                # DrawingML text runs live in <a:t> elements (namespace ending in }t or bare t)
                if (tag.endswith("}t") or tag == "t") and elem.text:
                    chunks.append(elem.text)
            slides.append((slide_num, "\n".join(c for c in chunks if c.strip())))
    return slides


def validate_pptx_deck(
    pptx_path: str | Path,
    *,
    expected_slides: int | None = None,
    required_tokens: Sequence[str] | None = None,
    check_constitutional: bool = True,
) -> dict[str, Any]:
    """Audit a `.pptx` deck for valid structure, non-empty slides, zero em dashes, and invariants."""
    path = Path(pptx_path).expanduser()
    if not path.is_file():
        raise FileNotFoundError(f"PPTX file not found: {path}")

    file_bytes = path.read_bytes()
    file_sha256 = hashlib.sha256(file_bytes).hexdigest()

    try:
        slides = _extract_slide_texts_stdlib(path)
    except (zipfile.BadZipFile, ET.ParseError) as exc:
        raise ValueError(f"invalid OOXML PPTX archive {path}: {exc}") from exc

    slide_count = len(slides)
    empty_slides: list[int] = []
    em_dash_slides: list[int] = []
    word_counts: list[dict[str, int]] = []
    all_text_parts: list[str] = []

    for slide_num, text in slides:
        stripped = text.strip()
        words = len(stripped.split()) if stripped else 0
        word_counts.append({"slide": slide_num, "words": words})
        if not stripped:
            empty_slides.append(slide_num)
        if any(marker in text for marker in _EM_DASH_ENTITIES):
            em_dash_slides.append(slide_num)
        all_text_parts.append(stripped)

    full_text = "\n".join(all_text_parts)
    missing_invariants = (
        [inv for inv in CONSTITUTIONAL_REQUIRED_STRINGS if inv not in full_text]
        if check_constitutional
        else []
    )

    token_checks: dict[str, bool] = {}
    if required_tokens:
        for tok in required_tokens:
            t = str(tok)
            if t:
                token_checks[t] = t in full_text

    slide_count_ok = (slide_count >= 1) and (expected_slides is None or slide_count == int(expected_slides))
    passed = (
        slide_count_ok
        and not empty_slides
        and not em_dash_slides
        and not missing_invariants
        and all(token_checks.values())
    )

    body: dict[str, Any] = {
        "contract": PPTX_VALIDATOR_CONTRACT,
        "engine_version": me.ENGINE_VERSION,
        "pptx_path": str(path),
        "file_size_bytes": len(file_bytes),
        "file_sha256": file_sha256,
        "slide_count": slide_count,
        "expected_slides": expected_slides,
        "slide_count_ok": slide_count_ok,
        "empty_slides": empty_slides,
        "em_dash_slides": em_dash_slides,
        "missing_constitutional_invariants": missing_invariants,
        "required_token_checks": token_checks,
        "per_slide_word_counts": word_counts,
        "total_words": sum(item["words"] for item in word_counts),
        "passed": bool(passed),
        "constitutional": me.CONSTITUTIONAL_INVARIANTS,
    }
    body["receipt_sha384"] = _canonical_sha384(body)
    return body
