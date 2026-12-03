"""Constitutional constants, 9-Sister Council roles, and public API registries."""

from __future__ import annotations

from types import MappingProxyType
from typing import Any

CONTRACT_ID: str = "zoe-university-odyssey/v1"
MANIFEST_CONTRACT_ID: str = "zoe-university-odyssey-manifest/v1"
SCHEMA_VERSION: str = "1.0"
HASH_SUITE: str = "NSA-CNSA-2.0 (SHA-384 / SHA3-384 + SHA-256)"

SNAPSHOT_FILENAME: str = "verified_snapshot.json"
MANIFEST_FILENAME: str = "manifest.cnsa2.json"

USER_AGENT: str = (
    "ZoeUniversityOdyssey/1.0 "
    "(https://nuclide-research.com/; mailto:research@nuclide-research.com)"
)

CONSTITUTIONAL_FLAGS: MappingProxyType[str, Any] = MappingProxyType(
    {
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
)

COUNCIL_ROLES: MappingProxyType[str, MappingProxyType[str, Any]] = MappingProxyType(
    {
        "lead": MappingProxyType(
            {
                "sister": "Sage",
                "coord": (-1, 1),
                "glyph": "hat",
                "role": (
                    "Symbolic/numerical synthesis, benchmark calibration, "
                    "and research provenance"
                ),
            }
        ),
        "support": MappingProxyType(
            {
                "sister": "Zoe",
                "coord": (0, 0),
                "glyph": "ruby",
                "role": (
                    "Constitutional lead, Body-to-Mind and Creative Intelligence "
                    "synthesis"
                ),
            }
        ),
        "verifier": MappingProxyType(
            {
                "sister": "Mono",
                "coord": (2, -1),
                "glyph": "sm124",
                "role": (
                    "CNSA 2.0 SHA-384 / SHA3-384 manifest, privacy and ToS "
                    "firewall, and path isolation"
                ),
            }
        ),
    }
)

SOURCE_API_HOSTS: MappingProxyType[str, str] = MappingProxyType(
    {
        "arxiv": "export.arxiv.org",
        "pubmed": "eutils.ncbi.nlm.nih.gov",
        "openalex": "api.openalex.org",
        "crossref": "api.crossref.org",
        "github": "api.github.com",
    }
)

ALLOWED_API_HOSTS: frozenset[str] = frozenset(SOURCE_API_HOSTS.values())
SOURCE_APIS: tuple[str, ...] = tuple(SOURCE_API_HOSTS.keys())

INSTITUTION_GROUPS: tuple[str, ...] = (
    "mit",
    "stanford",
    "harvard",
    "caltech",
    "global_frontier",
)

FRONTIER_CLUSTERS: tuple[str, ...] = (
    "eth_zurich_rsl",
    "cmu_robotics_eskin",
    "uc_berkeley_bair_autolab",
    "jhu_allen_brain",
    "oxford_cambridge_neuro",
)

ARTIFACT_KINDS: tuple[str, ...] = ("paper", "dataset", "framework")
IDENTIFIER_TYPES: tuple[str, ...] = ("arxiv_id", "pmid", "doi", "github_repo")

MIN_RECORDS_US_GROUP: int = 3
MIN_RECORDS_GLOBAL_FRONTIER: int = 5
MIN_TOTAL_RECORDS: int = 17

DISALLOWED_HOST_OR_URL_TOKENS: tuple[str, ...] = (
    "sci-hub",
    "libgen",
    "z-lib",
    "zlib",
    "annas-archive",
    "bypass",
    "paywall",
    "crack",
    "torrent",
    "pirat",
    "leaked",
)

SIBLING_TARGETS: tuple[str, ...] = (
    "zoe-morphogenesis",
    "zoe-body-studio",
    "zoe-atelier-cgi",
    "zoe-cephalopod-embodiment",
    "dorothy-brain-observatory",
    "components/zoe-guided-vision",
)


def constitutional_flags_dict() -> dict[str, Any]:
    """Return a mutable JSON-ready copy of CONSTITUTIONAL_FLAGS."""
    return dict(CONSTITUTIONAL_FLAGS)


def council_roles_dict() -> dict[str, dict[str, Any]]:
    """Return a mutable JSON-ready copy of COUNCIL_ROLES."""
    out: dict[str, dict[str, Any]] = {}
    for chair, info in COUNCIL_ROLES.items():
        out[chair] = {
            "sister": str(info["sister"]),
            "coord": list(info["coord"]),
            "glyph": str(info["glyph"]),
            "role": str(info["role"]),
        }
    return out
