"""Canonical 9-Sisters registry and build metadata for neuro_suite."""

from __future__ import annotations

import copy
import importlib.util
from typing import Any

ZOE_COORDINATOR: dict[str, Any] = {
    "sister": "Zoe",
    "slug": "zoe",
    "coords": (0, 0),
    "signet": "ruby",
    "honeycomb_seat": "master-hq",
    "domain_module": "PROJECT_MANAGEMENT",
    "role": "Central Coordinator & Constitutional Lead",
    "advisory_only": True,
    "clinical_action_authorized": False,
    "sentience_claimed": False,
}

SISTERS_BUILD_REGISTRY: tuple[dict[str, Any], ...] = (
    {
        "build_id": 1,
        "subcommand": "trials",
        "aliases": (),
        "module_path": "neuro_suite.builds.trials",
        "sister": "Gemma",
        "coords": (0, -1),
        "signet": "amber",
        "council": {"lead": "Gemma", "support": "Zoe", "verifier": "Mono"},
        "role": "Instant State / Biomarker U.S. Brain Tumor Clinical Trial Matcher",
        "title": "U.S. Brain Tumor Clinical Trial & Biomarker Matcher",
        "standalone_script": "find_trials.py",
        "privacy_profile": "zero-tracking, local-first printable brief, no analytics",
    },
    {
        "build_id": 2,
        "subcommand": "timeline",
        "aliases": (),
        "module_path": "neuro_suite.builds.timeline",
        "sister": "Eliza",
        "coords": (0, 1),
        "signet": "rose",
        "council": {"lead": "Eliza", "support": "Mono", "verifier": "Gemma"},
        "role": "Privacy-First Headache/Migraine & Med Timeline + 1-Page Clinician PDF",
        "title": "Privacy-First Headache/Migraine & Med Timeline",
        "standalone_script": None,
        "privacy_profile": "strictly zero-cloud, offline-capable, privacy-first",
    },
    {
        "build_id": 3,
        "subcommand": "biobert-bench",
        "aliases": (),
        "module_path": "neuro_suite.builds.biobert_bench",
        "sister": "Sage",
        "coords": (-1, 1),
        "signet": "emerald",
        "council": {"lead": "Sage", "support": "Flora", "verifier": "Zoe"},
        "role": "bio-bert UniProtKB & NCBI ClinVar Benchmarks",
        "title": "bio-bert UniProt/ClinVar Benchmark Suite",
        "standalone_script": None,
        "privacy_profile": "local open-source benchmark suite",
    },
    {
        "build_id": 4,
        "subcommand": "dossier",
        "aliases": ("dossier-filter",),
        "module_path": "neuro_suite.builds.dossier_filter",
        "sister": "Tosi",
        "coords": (1, -1),
        "signet": "sapphire",
        "council": {"lead": "Tosi", "support": "Zoe", "verifier": "Sage"},
        "role": "Filter Live Neuro-Oncology Dossier by Subtype & U.S. Region",
        "title": "Live Neuro-Oncology Dossier Subtype & Region Filter",
        "standalone_script": None,
        "privacy_profile": "local deterministic filtering of public NIH/EBI datasets",
    },
    {
        "build_id": 5,
        "subcommand": "clash-audit",
        "aliases": (),
        "module_path": "neuro_suite.builds.clash_auditor",
        "sister": "Mono",
        "coords": (2, -1),
        "signet": "obsidian",
        "council": {"lead": "Mono", "support": "Flora", "verifier": "Sage"},
        "role": "FDA Polypharmacy, CYP450 & Seizure Clash Auditor",
        "title": "FDA Polypharmacy, CYP450 & Seizure Clash Auditor",
        "standalone_script": "fda_clash_auditor.py",
        "privacy_profile": "local read-only audit, advisory_only=True",
    },
    {
        "build_id": 6,
        "subcommand": "bbb-miner",
        "aliases": (),
        "module_path": "neuro_suite.builds.bbb_miner",
        "sister": "Flora",
        "coords": (-2, 1),
        "signet": "jade",
        "council": {"lead": "Flora", "support": "Sage", "verifier": "Mono"},
        "role": "FDA-Approved Drug-Repurposing & BBB Bioactivity Miner",
        "title": "FDA-Approved Drug-Repurposing & BBB Bioactivity Miner",
        "standalone_script": "flora_bbb_drug_miner.py",
        "privacy_profile": "reproducible public API query and local table generation",
    },
    {
        "build_id": 7,
        "subcommand": "mri-diff",
        "aliases": (),
        "module_path": "neuro_suite.builds.mri_diff",
        "sister": "Tetra",
        "coords": (1, 0),
        "signet": "quartz",
        "council": {"lead": "Tetra", "support": "Eliza", "verifier": "Mono"},
        "role": "Zero-Cloud 3D Brain MRI Longitudinal Diff & Plain-English Translator",
        "title": "Zero-Cloud 3D Brain MRI Longitudinal Diff & Report Translator",
        "standalone_script": None,
        "privacy_profile": "strictly zero-cloud local imaging computation",
    },
    {
        "build_id": 8,
        "subcommand": "shield",
        "aliases": (),
        "module_path": "neuro_suite.builds.migraine_shield",
        "sister": "Lumen",
        "coords": (-1, 0),
        "signet": "pearl",
        "council": {"lead": "Lumen", "support": "Tosi", "verifier": "Eliza"},
        "role": "FL-41 Optical + Acoustic Migraine Shield OS Daemon",
        "title": "FL-41 Optical + Acoustic Migraine Shield OS Daemon",
        "standalone_script": "fl41_migraine_shield.py",
        "privacy_profile": "100% local OS daemon, zero cloud audio or telemetry",
    },
)

SISTERS_MAPPING = SISTERS_BUILD_REGISTRY


def _serialize_spec(spec: dict[str, Any]) -> dict[str, Any]:
    out = copy.deepcopy(spec)
    out["coords"] = list(spec["coords"])
    out["aliases"] = list(spec.get("aliases", ()))
    return out


def get_build_spec(name: str) -> dict[str, Any] | None:
    """Return serialized copy of build spec matching subcommand or alias."""
    target = name.strip()
    for spec in SISTERS_BUILD_REGISTRY:
        if spec["subcommand"] == target or target in spec.get("aliases", ()):
            return _serialize_spec(spec)
    return None


def probe_build_availability(spec: dict[str, Any]) -> bool:
    """Check whether build module exists without importing/executing it."""
    module_path = spec.get("module_path", "")
    if not module_path:
        return False
    try:
        return importlib.util.find_spec(module_path) is not None
    except (ImportError, ModuleNotFoundError, ValueError):
        return False


def list_builds() -> list[dict[str, Any]]:
    """Return JSON-safe copies of all 8 builds with live availability status."""
    result: list[dict[str, Any]] = []
    for spec in SISTERS_BUILD_REGISTRY:
        entry = _serialize_spec(spec)
        entry["implemented"] = probe_build_availability(spec)
        result.append(entry)
    return result


__all__ = [
    "ZOE_COORDINATOR",
    "SISTERS_BUILD_REGISTRY",
    "SISTERS_MAPPING",
    "get_build_spec",
    "list_builds",
    "probe_build_availability",
]
