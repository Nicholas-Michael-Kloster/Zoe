"""Curated public scientific literature, open CAD catalogs, and HTTPS allowlist validator."""

from __future__ import annotations

import re
from typing import Any
from urllib.parse import urlparse

# Exact label-boundary allowed domain suffixes aligned with
# components/domain-research/references/trustworthy-domains.md plus open CAD/robotics catalogs.
ALLOWED_LITERATURE_DOMAINS: tuple[str, ...] = (
    # Open preprints & biomedical archives
    "arxiv.org",
    "pubmed.ncbi.nlm.nih.gov",
    "pmc.ncbi.nlm.nih.gov",
    "ncbi.nlm.nih.gov",
    "europepmc.org",
    "biorxiv.org",
    "plos.org",
    "royalsocietypublishing.org",
    "royalsociety.org",
    "nature.com",
    "science.org",
    "nist.gov",
    "nih.gov",
    # Open robotics & DeepMind MuJoCo
    "mujoco.org",
    "deepmind.google",
    "readthedocs.io",
    # Open CAD & parametric geometry kernels
    "openscad.org",
    "cadquery.readthedocs.io",
    # Open public library catalogs & digital collections
    "lindahall.org",
    "catalog.lindahall.org",
    "digital.lindahall.org",
    "loc.gov",
    "archive.org",
    # Public bibliographic catalog metadata only (zero full-text excerpts)
    "learning.oreilly.com",
    "oreilly.com",
)

DISALLOWED_TOKENS: tuple[str, ...] = (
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

REQUIRED_SOURCE_FAMILIES: tuple[str, ...] = (
    "arxiv",
    "pubmed",
    "mujoco",
    "openscad_cadquery",
    "linda_hall",
    "oreilly_catalog",
)

PUBLIC_LITERATURE_REGISTRY: tuple[dict[str, Any], ...] = (
    {
        "id": "arxiv_auxetic_4d_metamaterials",
        "source_family": "arxiv",
        "title": "Programmable 4D-Printed Auxetic Metamaterials and Soft Compliant Actuators",
        "authors": "Open Preprint Reference (arXiv cond-mat.mtrl-sci / physics.app-ph)",
        "year": 2023,
        "url": "https://arxiv.org/list/cond-mat.mtrl-sci/recent",
        "topic": "Re-entrant auxetic honeycomb negative Poisson ratio and thermo/photo-responsive lattices",
        "public_edition": True,
        "metadata_only": True,
    },
    {
        "id": "arxiv_tensegrity_robotics",
        "source_family": "arxiv",
        "title": "Icosahedral Tensegrity Robotics: Force-Density Equilibrium and Impact Compliance",
        "authors": "Open Preprint Reference (arXiv cs.RO)",
        "year": 2024,
        "url": "https://arxiv.org/list/cs.RO/recent",
        "topic": "6-strut Snelson tensegrity dynamics, cable routing, and soft impact absorption",
        "public_edition": True,
        "metadata_only": True,
    },
    {
        "id": "pubmed_ingber_tensegrity_mechanobiology",
        "source_family": "pubmed",
        "title": "Tensegrity, cellular biophysics, and the mechanics of living systems",
        "authors": "Ingber DE, Wang N, Stamenovic D",
        "year": 2014,
        "pmid": "24747506",
        "pmcid": "PMC4112545",
        "url": "https://pubmed.ncbi.nlm.nih.gov/24747506/",
        "topic": "Biological tensegrity prestress equilibrium and compliant structural stability",
        "public_edition": True,
        "metadata_only": True,
    },
    {
        "id": "pmc_compliant_soft_biomechanics",
        "source_family": "pubmed",
        "title": "Compliant Mechanisms and Soft Continuum Robotics for Gentle Physical Interaction",
        "authors": "Open Biomedical Literature Index (PubMed Central)",
        "year": 2022,
        "url": "https://pmc.ncbi.nlm.nih.gov/",
        "topic": "Viscoelastic flexure hinges, Hertzian gentle-touch regulation, and safe compliance",
        "public_edition": True,
        "metadata_only": True,
    },
    {
        "id": "deepmind_mujoco_physics",
        "source_family": "mujoco",
        "title": "MuJoCo: Multi-Joint dynamics with Contact (Google DeepMind Robotics Open Physics Engine)",
        "authors": "Todorov E, Erez T, Tassa Y; maintained by Google DeepMind",
        "year": 2024,
        "url": "https://mujoco.org/",
        "repository_url": "https://github.com/google-deepmind/mujoco",
        "topic": "Open MJCF spatial tendons, soft contact mechanics, and SI actuator/sensor modeling",
        "public_edition": True,
        "metadata_only": True,
    },
    {
        "id": "deepmind_mujoco_github",
        "source_family": "mujoco",
        "title": "Google DeepMind MuJoCo Open-Source Simulation Repository",
        "authors": "Google DeepMind Robotics",
        "year": 2025,
        "url": "https://github.com/google-deepmind/mujoco",
        "topic": "Apache-2.0 physics engine, MJCF schema, and tendon/muscle simulation",
        "public_edition": True,
        "metadata_only": True,
    },
    {
        "id": "openscad_parametric_csg",
        "source_family": "openscad_cadquery",
        "title": "OpenSCAD: The Programmers Solid 3D CAD Modeller",
        "authors": "OpenSCAD Community",
        "year": 2024,
        "url": "https://openscad.org/documentation.html",
        "topic": "Open parametric script-based CSG modeling and STL/3MF/DXF fabrication",
        "public_edition": True,
        "metadata_only": True,
    },
    {
        "id": "cadquery_brep_step",
        "source_family": "openscad_cadquery",
        "title": "CadQuery Documentation: Parametric Python B-Rep CAD and STEP Assemblies",
        "authors": "CadQuery Contributors",
        "year": 2024,
        "url": "https://cadquery.readthedocs.io/en/latest/",
        "topic": "Open-source OCCT B-Rep solid modeling and multi-part STEP assembly recipes",
        "public_edition": True,
        "metadata_only": True,
    },
    {
        "id": "linda_hall_library_catalog",
        "source_family": "linda_hall",
        "title": "Linda Hall Library Public Bibliographic Catalog: Kinematics, Mechanisms & Biomechanics",
        "authors": "Linda Hall Library of Science, Engineering and Technology",
        "year": 2025,
        "url": "https://catalog.lindahall.org/",
        "topic": "Open public bibliographic index for classical kinematics, compliant linkages, and materials",
        "public_edition": True,
        "metadata_only": True,
    },
    {
        "id": "linda_hall_digital_collections",
        "source_family": "linda_hall",
        "title": "Linda Hall Library Open Digital Collections: Historical Engineering & Natural Morphology",
        "authors": "Linda Hall Library",
        "year": 2025,
        "url": "https://digital.lindahall.org/",
        "topic": "Openly accessible digitized plates on natural morphology and mechanical synthesis",
        "public_edition": True,
        "metadata_only": True,
    },
    {
        "id": "oreilly_robotics_control_catalog",
        "source_family": "oreilly_catalog",
        "title": "Modern Robotics: Mechanics, Planning, and Control (Public Catalog Reference)",
        "authors": "Lynch KM, Park FC (Cambridge / O'Reilly Public Bibliographic Entry)",
        "isbn": "9781107156302",
        "publisher": "Cambridge University Press",
        "year": 2017,
        "url": "https://learning.oreilly.com/library/view/-/9781107156302/",
        "topic": "Public bibliographic metadata only (zero full-text excerpts): rigid/compliant kinematics",
        "public_edition": True,
        "metadata_only": True,
    },
    {
        "id": "oreilly_python_scipy_catalog",
        "source_family": "oreilly_catalog",
        "title": "Elegant SciPy: The Art of Scientific Python (Public Catalog Reference)",
        "authors": "Nunez-Iglesias J, van der Walt S, Dashnow H",
        "isbn": "9781491922873",
        "publisher": "O'Reilly Media",
        "year": 2017,
        "url": "https://learning.oreilly.com/library/view/-/9781491922873/",
        "topic": "Public bibliographic metadata only (zero full-text excerpts): numerical ODE/mesh pipelines",
        "public_edition": True,
        "metadata_only": True,
    },
)


def _host_matches_allowlist(hostname: str) -> bool:
    host = hostname.strip().lower().rstrip(".")
    if not host:
        return False
    for allowed in ALLOWED_LITERATURE_DOMAINS:
        if host == allowed or host.endswith("." + allowed):
            return True
    return False


def validate_literature_url(url: str) -> bool:
    """Validate an HTTPS-only open literature/catalog URL with exact domain-label boundaries."""
    if not isinstance(url, str) or not url.strip():
        return False
    if "\u2014" in url:
        return False
    low = url.lower()
    if any(tok in low for tok in DISALLOWED_TOKENS):
        return False
    parsed = urlparse(url.strip())
    if parsed.scheme.lower() != "https":
        return False
    if (
        not parsed.hostname
        or "@" in parsed.netloc
        or parsed.username is not None
        or parsed.password is not None
    ):
        return False
    host = parsed.hostname.lower().rstrip(".")
    if host == "github.com":
        # Exact github.com host only (never *.github.com); restrict to approved open engineering orgs
        path_parts = [p for p in parsed.path.split("/") if p]
        if not path_parts or path_parts[0].lower() not in {"google-deepmind", "openscad", "cadquery"}:
            return False
        return True
    if not _host_matches_allowlist(host):
        return False
    return True


def validate_literature_registry(entries: Any = None) -> dict[str, Any]:
    """Validate all literature entries for HTTPS allowlist, metadata-only hygiene, and 6-source coverage."""
    items = list(PUBLIC_LITERATURE_REGISTRY) if entries is None else list(entries)
    violations: list[str] = []
    families_present: set[str] = set()

    for idx, entry in enumerate(items):
        if not isinstance(entry, dict):
            violations.append(f"entry[{idx}] is not a dict")
            continue
        eid = str(entry.get("id", f"entry_{idx}"))
        url = str(entry.get("url", ""))
        if not validate_literature_url(url):
            violations.append(f"{eid}: disallowed or non-HTTPS URL {url!r}")
        repo_url = entry.get("repository_url")
        if repo_url is not None and not validate_literature_url(str(repo_url)):
            violations.append(f"{eid}: disallowed repository_url {repo_url!r}")
        if entry.get("public_edition") is not True:
            violations.append(f"{eid}: public_edition must be True")
        if entry.get("metadata_only") is not True:
            violations.append(f"{eid}: metadata_only must be True")
        blob = str(entry)
        if "\u2014" in blob:
            violations.append(f"{eid}: contains disallowed U+2014 em dash")
        if "excerpt" in entry or "full_text" in entry:
            violations.append(f"{eid}: must not embed copyrighted excerpts or full_text")
        if re.search(r"(?:\bZoe\b[^.\n]{0,40}\bAI\b|\bAI\b[^.\n]{0,40}\bZoe\b)", blob, re.I):
            violations.append(f"{eid}: disallowed Zoe AI branding")
        fam = str(entry.get("source_family", "")).strip()
        if fam:
            families_present.add(fam)

    if entries is None:
        missing_families = [f for f in REQUIRED_SOURCE_FAMILIES if f not in families_present]
        for fam in missing_families:
            violations.append(f"Missing required open source family: {fam}")

    return {
        "passed": len(violations) == 0,
        "entry_count": len(items),
        "families_covered": sorted(families_present),
        "violations": violations,
    }
