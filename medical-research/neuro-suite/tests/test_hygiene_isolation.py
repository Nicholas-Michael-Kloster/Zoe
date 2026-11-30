"""Automated R2 formatting/framing hygiene and R3 workspace isolation checks."""

from __future__ import annotations

import re
from pathlib import Path

WORKSPACE_ROOT = Path(__file__).resolve().parents[1]
CHECKED_SUFFIXES = {".py", ".md", ".toml", ".json"}
SKIP_DIR_NAMES = {"__pycache__", ".pytest_cache", ".git", "neuro_suite.egg-info"}

# Concatenated literals so this file never triggers self-matches on sealed strings.
SEALED_MARKERS = (
    "db7253a0-be67-4b37-9657-d0490f0a4425/scratch/" + "zoe" + "_docs",
    "evidence/" + "renaissance-orbit",
    "SHA256SUMS." + "orbit",
)

SENTIENCE_PATTERNS = (
    re.compile(r"\bi\s+am\s+sentient\b", re.IGNORECASE),
    re.compile(r"\bwe\s+are\s+sentient\b", re.IGNORECASE),
    re.compile(r"\bi\s+am\s+conscious\b", re.IGNORECASE),
    re.compile(r"\bwe\s+are\s+conscious\b", re.IGNORECASE),
    re.compile(r'"sentience_claimed"\s*:\s*true\b', re.IGNORECASE),
    re.compile(r"sentience_claimed\s*=\s*True\b"),
)

SSN_PATTERN = re.compile(r"\b\d{3}-\d{2}-\d{4}\b")


def _iter_workspace_files() -> list[Path]:
    files: list[Path] = []
    for path in WORKSPACE_ROOT.rglob("*"):
        if any(part in SKIP_DIR_NAMES or part.endswith(".egg-info") for part in path.parts):
            continue
        if path.is_file() and path.suffix in CHECKED_SUFFIXES:
            files.append(path)
    return sorted(files)


def test_zero_em_dashes_across_workspace() -> None:
    offenders: list[str] = []
    for path in _iter_workspace_files():
        text = path.read_text(encoding="utf-8", errors="replace")
        if "\u2014" in text:
            offenders.append(str(path.relative_to(WORKSPACE_ROOT)))
    assert offenders == [], f"Files containing prohibited U+2014 em dash: {offenders}"


def test_zero_sentience_claims_and_pii_across_workspace() -> None:
    sentience_hits: list[str] = []
    ssn_hits: list[str] = []
    for path in _iter_workspace_files():
        rel = path.relative_to(WORKSPACE_ROOT)
        if "tests_e2e" in rel.parts:
            continue
        text = path.read_text(encoding="utf-8", errors="replace")
        for pat in SENTIENCE_PATTERNS:
            if pat.search(text):
                sentience_hits.append(f"{path.name}:{pat.pattern}")
        if SSN_PATTERN.search(text):
            ssn_hits.append(str(rel))
    assert sentience_hits == [], f"Sentience claim patterns detected: {sentience_hits}"
    assert ssn_hits == [], f"Potential SSN PII pattern detected: {ssn_hits}"


def test_r3_workspace_isolation_no_sealed_access_in_code() -> None:
    code_dirs = (WORKSPACE_ROOT / "neuro_suite", WORKSPACE_ROOT / "tests")
    offenders: list[str] = []
    for base in code_dirs:
        if not base.exists():
            continue
        for py_file in base.rglob("*.py"):
            text = py_file.read_text(encoding="utf-8", errors="replace")
            for marker in SEALED_MARKERS:
                if marker in text:
                    offenders.append(f"{py_file.relative_to(WORKSPACE_ROOT)}:{marker}")
            if ("zoe" + "_docs") in text:
                offenders.append(f"{py_file.relative_to(WORKSPACE_ROOT)}:sealed_docs_marker")
    assert offenders == [], f"Sealed R3 path reference in Python code: {offenders}"
