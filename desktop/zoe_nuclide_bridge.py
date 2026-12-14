"""Unified Nuclide Ecosystem Bridge for Zoe (v36).

Connects free open-source Zoe (`GPL-3.0`) to:
  1. Layer 0: Local research monographs (`research-papers` #01-#39) and `zoe-metacog-gate`.
  2. Layer 1: Live `:8088` `Qwen4-35B-A3B` white-box `top_logprobs=16` sensor + `:11434` referee.
  3. Layer 2: Locally installed commercial Pro Engines via environment/filesystem discovery
     (`$ZOE_ABLATION_ROOT`, `$ZOE_CEROTTO_ROOT`, `$ZOE_KEVLAR_ROOT`, `$ZOE_CRYPTOGATE_ROOT`,
     `$ZOE_FRONTIER_OS_ROOT`, `$ZOE_FIELDGLASS_ROOT`) with ZERO commercial source code or
     private repository URLs bundled inside public Zoe.
  4. Layer 3: Public Storefront pointer (`https://www.nuclide-research.com/ablation`) when an
     optional Pro Engine is not installed locally.
"""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any
import urllib.error
import urllib.request


STOREFRONT_URL = "https://www.nuclide-research.com/ablation"
RESEARCH_PORTAL_URL = "https://www.nuclide-research.com/research"
ZOE_PORTAL_URL = "https://www.nuclide-research.com/zoe"

_ENGINE_SPECS = (
    ("ablation", "ZOE_ABLATION_ROOT", ("ablation",), "Binary static/symbolic RE engine routed via white-box gate"),
    ("cerotto", "ZOE_CEROTTO_ROOT", ("cerotto",), "Native C11 + GEM host and AI-agent DFIR engine"),
    ("kevlar", "ZOE_KEVLAR_ROOT", ("kevlar",), "Zero-dependency stdio MCP CDR and schema proxy firewall"),
    ("nuclide-cryptogate", "ZOE_CRYPTOGATE_ROOT", ("nuclide-cryptogate",), "CNSA 2.0 cryptographic and signature verifier"),
    ("zoe-frontier-os", "ZOE_FRONTIER_OS_ROOT", ("zoe-frontier-os",), "Spatial OS image and folding cyberdeck CAD"),
    ("fieldglass", "ZOE_FIELDGLASS_ROOT", ("fieldglass",), "4K optical capture and vector studio"),
)


def _candidate_roots(env_var: str, dir_names: tuple[str, ...]) -> list[Path]:
    out: list[Path] = []
    env_val = os.environ.get(env_var, "").strip()
    if env_val:
        out.append(Path(env_val).expanduser())
    home = Path.home()
    for name in dir_names:
        out.append(home / "research" / name)
        out.append(home / name)
    return out


def discover_pro_engines() -> dict[str, dict[str, Any]]:
    """Discover locally installed Pro Engines without bundling commercial code in public Zoe."""
    discovered: dict[str, dict[str, Any]] = {}
    for slug, env_var, names, role in _ENGINE_SPECS:
        found_path: Path | None = None
        for cand in _candidate_roots(env_var, names):
            if cand.is_dir() and any(cand.iterdir()):
                # Ignore 1-file stub pointer directories inside Zoe/components/.
                if (cand / ".git").exists() or len(list(cand.iterdir())) > 2:
                    found_path = cand
                    break
        discovered[slug] = {
            "installed_locally": found_path is not None,
            "env_var": env_var,
            "local_path": str(found_path) if found_path is not None else None,
            "role": role,
            "storefront_url": STOREFRONT_URL,
        }
    return discovered


def discover_research_catalog() -> dict[str, Any]:
    """Locate local research-papers checkout and count verified monographs."""
    home = Path.home()
    for cand in (home / "research" / "research-papers", home / "research-papers"):
        if cand.is_dir():
            pdfs = sorted(p.name for p in cand.rglob("*.pdf") if ".git" not in p.parts)
            return {
                "present_locally": True,
                "local_path": str(cand),
                "pdf_count": len(pdfs),
                "portal_url": RESEARCH_PORTAL_URL,
            }
    return {
        "present_locally": False,
        "local_path": None,
        "pdf_count": 0,
        "portal_url": RESEARCH_PORTAL_URL,
    }


def probe_qwen4_sensor(base_url: str = "http://127.0.0.1:8088") -> dict[str, Any]:
    """Check whether the local :8088 Qwen4-35B-A3B white-box logprob daemon is online."""
    url = f"{base_url.rstrip('/')}/health"
    try:
        with urllib.request.urlopen(url, timeout=1.5) as resp:
            payload = resp.read().decode("utf-8", errors="replace")
            return {"online": resp.status == 200, "status_code": resp.status, "endpoint": base_url, "detail": payload}
    except urllib.error.HTTPError as exc:
        return {"online": False, "status_code": exc.code, "endpoint": base_url, "detail": f"HTTP {exc.code}"}
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        return {"online": False, "status_code": 0, "endpoint": base_url, "detail": str(exc)}


def get_unified_ecosystem_snapshot(base_url: str = "http://127.0.0.1:8088") -> dict[str, Any]:
    """Return the unified 4-layer Nuclide Research stack state for Zoe Desktop and CLI."""
    engines = discover_pro_engines()
    installed_count = sum(1 for info in engines.values() if info["installed_locally"])
    return {
        "ok": True,
        "architecture": "Nuclide 4-Layer Closed-Loop Operational Metacognition Stack (v36)",
        "layer_0_math": {
            "framework": "Operational Metacognition & Accessible Volume",
            "gate_rule": "A_0.16_max(p) == 1 and Phi_4_min(p) >= 0.60 and D_K_max(p) <= 0.24",
            "escalation": "Edmonds-Karp max-flow / min-cut CFG crux slice",
            "research_catalog": discover_research_catalog(),
        },
        "layer_1_zoe_host": {
            "portal_url": ZOE_PORTAL_URL,
            "qwen4_whitebox_sensor": probe_qwen4_sensor(base_url=base_url),
        },
        "layer_2_pro_engines": {
            "installed_count": installed_count,
            "total_catalog_count": len(engines),
            "engines": engines,
        },
        "layer_3_portals": {
            "store": STOREFRONT_URL,
            "research": RESEARCH_PORTAL_URL,
            "zoe": ZOE_PORTAL_URL,
        },
    }
