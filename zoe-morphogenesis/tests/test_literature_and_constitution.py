"""Black-box acceptance tests for public literature grounding and constitutional hygiene."""

from __future__ import annotations

import inspect
import re
from pathlib import Path
from urllib.parse import urlparse

import pytest


def test_literature_registry_covers_all_six_open_sources() -> None:
    from zoe_morphogenesis.literature import (
        PUBLIC_LITERATURE_REGISTRY,
        validate_literature_registry,
    )

    assert len(PUBLIC_LITERATURE_REGISTRY) >= 6

    res = validate_literature_registry()
    if isinstance(res, dict):
        assert res.get("passed", res.get("valid", True)) is True
        if "violations" in res:
            assert res["violations"] == []
    elif isinstance(res, bool):
        assert res is True

    urls = []
    for entry in PUBLIC_LITERATURE_REGISTRY:
        url = entry["url"] if isinstance(entry, dict) else getattr(entry, "url")
        assert url.startswith("https://"), f"Non-HTTPS URL in registry: {url}"
        urls.append(url)
        # Ensure public bibliographic metadata only (no copyrighted book full-text dumps)
        text_blob = str(entry)
        assert "\u2014" not in text_blob

    hosts = {urlparse(u).hostname.lower() for u in urls if urlparse(u).hostname}

    def _has_host(suffix: str) -> bool:
        return any(h == suffix or h.endswith("." + suffix) for h in hosts)

    assert _has_host("arxiv.org"), "Missing arXiv open literature entry"
    assert _has_host("ncbi.nlm.nih.gov"), "Missing PubMed/PMC open literature entry"
    assert _has_host("mujoco.org") or any("google-deepmind/mujoco" in u for u in urls), (
        "Missing Google DeepMind Robotics / MuJoCo entry"
    )
    assert _has_host("openscad.org") or _has_host("cadquery.readthedocs.io"), (
        "Missing OpenSCAD / CadQuery entry"
    )
    assert _has_host("lindahall.org"), "Missing Linda Hall Library open catalog entry"
    assert _has_host("learning.oreilly.com") or _has_host("oreilly.com"), (
        "Missing O'Reilly public bibliographic catalog entry"
    )


def test_literature_url_validator_rejects_spoofing_and_http() -> None:
    import zoe_morphogenesis.literature as lit

    # Test single-URL validator if exported
    url_fn = None
    for name in ("validate_literature_url", "is_allowed_literature_url", "validate_url"):
        if hasattr(lit, name):
            url_fn = getattr(lit, name)
            break

    bad_urls = [
        "http://arxiv.org/abs/2301.00001",
        "https://arxiv.org.evil.com/abs/2301.00001",
        "https://sci-hub.se/10.1000/xyz",
        "https://libgen.is/book/index.php",
    ]

    if url_fn is not None:
        for bad in bad_urls:
            try:
                ok = url_fn(bad)
            except ValueError:
                ok = False
            assert ok is False, f"Validator accepted disallowed URL: {bad}"
    else:
        # Test passing adversarial entries into validate_literature_registry if it accepts an argument
        sig = inspect.signature(lit.validate_literature_registry)
        if len(sig.parameters) >= 1:
            sample = dict(lit.PUBLIC_LITERATURE_REGISTRY[0])
            for bad in bad_urls:
                sample_bad = dict(sample, url=bad)
                with pytest.raises((ValueError, AssertionError)):
                    res = lit.validate_literature_registry([sample_bad])
                    if isinstance(res, dict) and not res.get("passed", True):
                        raise ValueError(res)
                    if res is False:
                        raise ValueError("rejected")


def test_constitutional_flags_strict() -> None:
    from zoe_morphogenesis.constants import CONSTITUTIONAL_FLAGS, CONTRACT_ID

    assert CONTRACT_ID == "zoe-morphogenesis/v1"
    expected = {
        "advisory_only": True,
        "clinical_action_authorized": False,
        "cure_claim": False,
        "wet_lab_validation_required": True,
        "sentience_claimed": False,
        "zoe_clone_claimed": False,
        "l5_agi_qualified": False,
        "experimental_only": True,
        "external_actions": 0,
        "cloud_tokens_used": 0,
        "ai_branding_on_zoe": False,
        "brand_identity": "Creative Intelligence",
    }
    for key, val in expected.items():
        assert key in CONSTITUTIONAL_FLAGS, f"Missing constitutional flag '{key}'"
        assert CONSTITUTIONAL_FLAGS[key] == val, (
            f"Constitutional flag '{key}' expected {val!r}, got {CONSTITUTIONAL_FLAGS[key]!r}"
        )


def test_zero_em_dash_and_zero_zoe_ai_branding(package_root: Path) -> None:
    exts = {".py", ".md", ".toml", ".json", ".scad", ".urdf", ".xml", ".dxf", ".svg"}
    ai_zoe_re = re.compile(r"(?:\bZoe\b[^.\n]{0,40}\bAI\b|\bAI\b[^.\n]{0,40}\bZoe\b)", re.I)

    bad_em: list[str] = []
    bad_ai: list[str] = []

    for p in sorted(package_root.rglob("*")):
        if not p.is_file() or p.suffix not in exts:
            continue
        if "__pycache__" in p.parts:
            continue
        txt = p.read_text(encoding="utf-8", errors="ignore")
        if "\u2014" in txt:
            bad_em.append(str(p.relative_to(package_root)))
        if p.suffix in {".md", ".svg", ".json"} and ai_zoe_re.search(txt):
            for ln in txt.splitlines():
                low = ln.lower()
                if (
                    ai_zoe_re.search(ln)
                    and "ai_branding_on_zoe" not in low
                    and 'zero "ai"' not in low
                    and 'never "zoe ai"' not in low
                ):
                    bad_ai.append(f"{p.relative_to(package_root)}: {ln.strip()[:100]}")

    assert not bad_em, f"Found U+2014 em dashes in: {bad_em}"
    assert not bad_ai, f"Found disallowed Zoe AI branding in: {bad_ai}"
