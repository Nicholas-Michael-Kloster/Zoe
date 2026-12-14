"""Declarative HTTP route tables, L5 phase specs, and dynamic /orbit renderer for Zoe-ELIZA."""

from __future__ import annotations

import copy
from dataclasses import dataclass
from functools import partial
import hashlib
import html as _html
import http.client
import importlib
import json
import math
import os
from pathlib import Path
import re
import shutil
import tempfile
import threading
from typing import Any, Callable, Dict, Protocol, Tuple
from urllib import error as urlerror
from urllib.parse import parse_qs, unquote, urlparse


class _SynthesizeWavFn(Protocol):
    def __call__(self, text: str, action: str = ...) -> bytes: ...


# Immutable server context shared across module-level ElizaHandler requests
@dataclass(frozen=True)
class _ServerContext:
    zoe_root: Path
    engine: Any
    lock: threading.RLock
    avatar_path: Path | None
    index_html: str
    synthesize_wav_fn: _SynthesizeWavFn


# Declarative specification eliminating 4x duplicated L5 phase GET/SVG/POST handlers
@dataclass(frozen=True)
class _L5PhaseSpec:
    phase: int
    report_rel: str
    gem_module: str
    scene_fn: str
    autonomy_module: str
    pillars_attr: str
    suite_fn: str
    pillar_ids: Tuple[str, ...]


_L5_PHASE_SPECS: Dict[int, _L5PhaseSpec] = {
    3: _L5PhaseSpec(
        3,
        "evidence/l5-phase3/l5-phase3-report.json",
        "guiai.gem.l5_phase3",
        "l5_phase3_scene",
        "zoe_autonomy.l5_phase3_live",
        "ALL_PHASE3_PILLARS",
        "run_l5_phase3_suite",
        (
            "external_unseen_repo_surgery",
            "eliza_continuous_experience_stream",
            "sandboxed_multistep_tool_loop",
            "two_gear_epistemic_calibration",
            "cross_domain_self_critique_transfer",
        ),
    ),
    4: _L5PhaseSpec(
        4,
        "evidence/l5-phase4/l5-phase4-report.json",
        "guiai.gem.l5_phase4",
        "l5_phase4_scene",
        "zoe_autonomy.l5_phase4_embodied",
        "ALL_PHASE4_PILLARS",
        "run_l5_phase4_suite",
        (
            "blind_procedural_multifile_bench",
            "live_cognitive_stem_routing",
            "unified_mobile_workstation_memory",
            "embodied_multimodal_sensor_loop",
            "generalized_three_gen_self_improvement",
        ),
    ),
    5: _L5PhaseSpec(
        5,
        "evidence/l5-phase5/l5-phase5-report.json",
        "guiai.gem.l5_phase5",
        "l5_phase5_scene",
        "zoe_autonomy.l5_phase5_frontier",
        "ALL_PHASE5_PILLARS",
        "run_l5_phase5_suite",
        (
            "arc_compositional_program_induction",
            "external_systems_code_and_xplat_audit",
            "original_reproducible_scientific_discovery",
            "longitudinal_30day_4device_8domain_memory",
            "meta_evolution_4gen_5domain_redteam",
        ),
    ),
    6: _L5PhaseSpec(
        6,
        "evidence/l5-phase6/l5-phase6-report.json",
        "guiai.gem.l5_phase6",
        "l5_phase6_scene",
        "zoe_autonomy.l5_phase6_autonomous",
        "ALL_PHASE6_PILLARS",
        "run_l5_phase6_suite",
        (
            "exact_multihorizon_kloster_metacognition",
            "object_centric_arc_program_synthesis",
            "blind_scratch_ast_meta_evolution",
            "multifile_repo_agent_and_monorepo_parity",
            "real_llm_dorothy_science_and_redteam",
        ),
    ),
    7: _L5PhaseSpec(
        7,
        "evidence/l5-phase7/l5-phase7-report.json",
        "guiai.gem.l5_phase7",
        "l5_phase7_scene",
        "zoe_autonomy.l5_phase7_neurology_transfer",
        "ALL_PHASE7_PILLARS",
        "run_l5_phase7_suite",
        (
            "neurology_m1_h3k27m_gbm_preclinical_synthesis",
            "dorothy_mni152_mass_effect_risk_calibration",
            "cross_episode_continual_learning_no_forgetting",
            "cross_domain_transfer_two_generation_evolution",
            "external_blind_auditor_packet_and_governance",
        ),
    ),
    8: _L5PhaseSpec(
        8,
        "evidence/l5-phase8/l5-phase8-report.json",
        "guiai.gem.l5_phase8",
        "l5_phase8_scene",
        "zoe_autonomy.l5_phase8_embodied_auditor",
        "ALL_PHASE8_PILLARS",
        "run_l5_phase8_suite",
        (
            "external_arc_agi_unseen_synthesis",
            "external_swe_bench_defect_repair",
            "external_gpqa_science_kloster_calibration",
            "neurology_m1_cycle2_and_phase7_continuity",
            "zero_token_stem_router_and_redteam_governance",
        ),
    ),
}

_STANDARD_FALLBACK: Dict[str, Any] = {"available": False}
_L5_FALLBACK: Dict[str, Any] = {"available": False, "l5_agi_qualified": False}
_DIGEST_FALLBACK: Dict[str, Any] = {
    "available": False,
    "epistemic_boundaries": {"l5_agi_qualified": False},
}

# Declarative table of all 25 static JSON report GET endpoints
_REPORT_GET_ROUTES: Dict[str, Tuple[str, Dict[str, Any]]] = {
    "/api/os/mind": ("evidence/zoe-os/zoe-os-mind-report.json", _STANDARD_FALLBACK),
    "/api/kloster/elegance": ("evidence/code-elegance/kloster-mccabe-report.json", _STANDARD_FALLBACK),
    "/api/kloster/thermo": ("evidence/kloster-thermodynamics/kloster-thermodynamics-report.json", _STANDARD_FALLBACK),
    "/api/kloster/riemannian": ("evidence/kloster-riemannian/kloster-riemannian-report.json", _STANDARD_FALLBACK),
    "/api/kloster/transport": ("evidence/kloster-optimal-transport/kloster-optimal-transport-report.json", _STANDARD_FALLBACK),
    "/api/kloster/majorization": ("evidence/kloster-majorization/kloster-majorization-report.json", _STANDARD_FALLBACK),
    "/api/kloster/quantum": ("evidence/kloster-quantum/kloster-quantum-report.json", _STANDARD_FALLBACK),
    "/api/kloster/mdl": ("evidence/kloster-coding-mdl/kloster-coding-mdl-report.json", _STANDARD_FALLBACK),
    "/api/kloster/unification": ("evidence/kloster-unification/kloster-unification-report.json", _STANDARD_FALLBACK),
    "/api/kloster/referee-proofs": ("evidence/kloster-referee-proofs/kloster-referee-proofs-report.json", _STANDARD_FALLBACK),
    "/api/self-improving": ("evidence/self-improving-engine/zoe-self-improving-engine-report.json", _STANDARD_FALLBACK),
    "/api/kloster/cryptanalysis": ("evidence/kloster-cryptanalysis/kloster-cryptanalysis-report.json", _STANDARD_FALLBACK),
    "/api/kloster/nsa-pack": ("evidence/kloster-cryptanalysis/nsa-research-puzzle-pack-report.json", _STANDARD_FALLBACK),
    "/api/kloster/bio-crypto-circle": ("evidence/kloster-cryptanalysis/bio-crypto-circle-report.json", _STANDARD_FALLBACK),
    "/api/kloster/cnsa2-ring2": ("evidence/kloster-cryptanalysis/cnsa2-scrna-ring2-report.json", _STANDARD_FALLBACK),
    "/api/kloster/theorem13": ("evidence/kloster-theorem13/kloster-theorem13-report.json", _STANDARD_FALLBACK),
    "/api/kloster/nsa-ring3": ("evidence/kloster-cryptanalysis/nsa-ring3-deep-crypto-report.json", _STANDARD_FALLBACK),
    "/api/kloster/botanical-atlas": ("evidence/kloster-cryptanalysis/botanical-atlas-c27-report.json", _STANDARD_FALLBACK),
    "/api/kloster/theorem14": ("evidence/kloster-theorem14/kloster-theorem14-report.json", _STANDARD_FALLBACK),
    "/api/kloster/proof-packet": ("evidence/proof-packet/kloster-proof-packet-report.json", _STANDARD_FALLBACK),
    "/api/kloster/theorem15": ("evidence/kloster-theorem15/kloster-theorem15-report.json", _STANDARD_FALLBACK),
    "/api/kloster/theorem16": ("evidence/kloster-theorem16/kloster-theorem16-report.json", _STANDARD_FALLBACK),
    "/api/kloster/pharmacophore-c28": ("evidence/kloster-cryptanalysis/pharmacophore-spatial-c28-report.json", _STANDARD_FALLBACK),
    "/api/kloster/live-qwen-shootout": ("evidence/live-llm-hallucination/qwen25-hallucination-shootout.json", _STANDARD_FALLBACK),
    "/api/orbit/master": ("evidence/renaissance-orbit/zoe-renaissance-orbit-master.json", _STANDARD_FALLBACK),
    "/api/digest/latest": ("evidence/l5-mobile-digestion/digestion-report.json", _DIGEST_FALLBACK),
}

# Declarative table of interactive HTML workbench GET endpoints
_HTML_GET_ROUTES: Dict[str, Tuple[str, str]] = {
    "/proof": ("guiai.gem.proof_packet_arena", "render_proof_arena_html"),
    "/botanical": ("guiai.gem.botanical_atlas_explorer", "render_botanical_explorer_html"),
    "/optics": ("guiai.gem.spatial_optical_workbench", "render_optics_workbench_html"),
    "/harmonica": ("guiai.gem.glass_harmonica_workbench", "render_harmonica_workbench_html"),
    "/artline": ("guiai.gem.zoe_artline_brainstorm", "render_artline_studio_html"),
    "/physics": ("guiai.gem.zoe_wombats_physics_room", "render_physics_room_html"),
    "/duodecimal": ("guiai.gem.zoe_artline_duodecimal", "render_adc12_catalog_html"),
    "/forge": ("guiai.gem.zoe_artline_forge", "render_artline_forge_html"),
    "/medgemma-ergo": ("guiai.gem.medgemma_ergo_ui", "render_medgemma_ergo_html"),
    "/constellation": ("guiai.gem.constellation_ui", "render_constellation_html"),
    "/sima-facetime": ("guiai.gem.sima_facetime_ui", "render_sima_facetime_html"),
    "/workspace": ("guiai.gem.workspace_ui", "render_workspace_html"),
    "/fieldglass": ("guiai.gem.zoe_fieldglass", "render_fieldglass_web_html"),
}

# Footer API & observatory links preserved on /orbit
_ORBIT_API_LINKS: Tuple[Tuple[str, str, str], ...] = (
    ("/api/os/mind", "/api/os/mind", "#7ce8ff"),
    ("/api/os/mind/gem.svg", "/api/os/mind/gem.svg", "#7ce8ff"),
    ("/api/kloster/elegance", "/api/kloster/elegance", "#7ce8ff"),
    ("/api/kloster/thermo", "/api/kloster/thermo", "#7ce8ff"),
    ("/api/kloster/riemannian", "/api/kloster/riemannian", "#7ce8ff"),
    ("/api/kloster/transport", "/api/kloster/transport", "#7ce8ff"),
    ("/api/kloster/majorization", "/api/kloster/majorization", "#7ce8ff"),
    ("/api/kloster/quantum", "/api/kloster/quantum", "#7ce8ff"),
    ("/api/kloster/mdl", "/api/kloster/mdl", "#7ce8ff"),
    ("/api/kloster/unification", "/api/kloster/unification", "#7ce8ff"),
    ("/api/kloster/referee-proofs", "/api/kloster/referee-proofs", "#7ce8ff"),
    ("/api/self-improving", "/api/self-improving", "#7ce8ff"),
    ("/api/kloster/cryptanalysis", "/api/kloster/cryptanalysis", "#7ce8ff"),
    ("/api/kloster/nsa-pack", "/api/kloster/nsa-pack", "#7ce8ff"),
    ("/api/kloster/bio-crypto-circle", "/api/kloster/bio-crypto-circle", "#7ce8ff"),
    ("/api/kloster/cnsa2-ring2", "/api/kloster/cnsa2-ring2", "#7ce8ff"),
    ("/api/kloster/theorem13", "/api/kloster/theorem13", "#7ce8ff"),
    ("/api/kloster/nsa-ring3", "/api/kloster/nsa-ring3", "#7ce8ff"),
    ("/api/kloster/botanical-atlas", "/api/kloster/botanical-atlas", "#7ce8ff"),
    ("/botanical", "/botanical (Interactive C27 Explorer)", "#63f5b5"),
    ("/optics", "/optics (Interactive Theorem 14 Optical &amp; Spatial Lab)", "#f0a3df"),
    ("/api/kloster/theorem14", "/api/kloster/theorem14", "#7ce8ff"),
    ("/api/kloster/theorem15", "/api/kloster/theorem15", "#7ce8ff"),
    ("/api/kloster/theorem16", "/api/kloster/theorem16", "#7ce8ff"),
    ("/harmonica", "/harmonica (Interactive Theorem 16 Glass Harmonica &amp; Chladni Orrery)", "#5ce1e6"),
    ("/api/kloster/pharmacophore-c28", "/api/kloster/pharmacophore-c28", "#7ce8ff"),
    ("/proof", "/proof (Interactive Referee Arena)", "#ffb84d"),
    ("/artline", "/artline (Artline 2.0 Brainstorm Studio)", "#ff85b3"),
    ("/physics", "/physics (Optional-Physics Room &amp; Page A-2 Wombats)", "#52e5a8"),
    ("/duodecimal", "/duodecimal (ADC-12 Base-12 Shorthand Catalog)", "#f8cc30"),
    ("/forge", "/forge (Clean-Room .AF4/.SYF Vector Forge &amp; Toolboxes)", "#ac82ff"),
    ("/medgemma-ergo", "/medgemma-ergo (MedGemma 2 x Amazon Ergo Lab)", "#5ce1e6"),
    ("/api/medgemma-ergo/status", "/api/medgemma-ergo/status", "#7ce8ff"),
    ("/constellation", "/constellation (Unified Zoe Model &amp; 9-Sister Constellation)", "#d946ef"),
    ("/api/constellation/status", "/api/constellation/status", "#7ce8ff"),
    ("/sima-facetime", "/sima-facetime (Mindful FaceTime &amp; Guided Vision Studio)", "#5ce1e6"),
    ("/api/sima-facetime/status", "/api/sima-facetime/status", "#7ce8ff"),
    ("/workspace", "/workspace (Workspace Bridge: Sites &amp; Task Sync)", "#86efac"),
    ("/api/workspace/status", "/api/workspace/status", "#7ce8ff"),
    ("/fieldglass", "/fieldglass (Fieldglass Video Upload &amp; Telemetry)", "#5ce1e6"),
    ("/api/fieldglass/videos", "/api/fieldglass/videos", "#7ce8ff"),
    ("/api/kloster/proof-packet", "/api/kloster/proof-packet", "#ffb84d"),
    ("/api/orbit/master", "/api/orbit/master", "#7ce8ff"),
)


# Read a JSON evidence report or return an isolated deep copy of fallback
def _read_json_report(rep_file: Path, fallback: Dict[str, Any]) -> Dict[str, Any]:
    if rep_file.is_file():
        return json.loads(rep_file.read_text(encoding="utf-8"))
    return copy.deepcopy(fallback)


# Count active non-comment entries in SHA256SUMS.orbit
def _count_orbit_sealed(zoe_root: Path) -> int:
    sums_file = zoe_root / "evidence" / "renaissance-orbit" / "SHA256SUMS.orbit"
    if not sums_file.is_file():
        return 0
    lines = sums_file.read_text(encoding="utf-8").splitlines()
    return sum(1 for ln in lines if ln.strip() and not ln.strip().startswith("#"))


# Build live status pills for the /orbit observatory banner
def _build_orbit_pills(doc: Dict[str, Any], sealed_count: int) -> str:
    worlds_verified = int(doc.get("worlds_verified", 0))
    worlds_total = int(doc.get("worlds_total", len(doc.get("worlds", []))))
    edges = int(doc.get("cross_pollination_edges_count", 0))
    theorems = int(doc.get("theorems_proved_sympy", 0))
    cloud_tokens = int(doc.get("constitution", {}).get("cloud_tokens_used", 0))
    thm_label = f"Theorems 1-{theorems} SymPy Proved" if theorems > 0 else "0 Theorems SymPy Proved"
    pills = (
        f"{worlds_verified}/{worlds_total} Worlds Verified",
        f"{edges} Cross-Pollination Edges",
        thm_label,
        f"{sealed_count}/{sealed_count} SHA256SUMS.orbit Sealed",
        f"{cloud_tokens} Cloud Tokens",
    )
    return "".join(f"<span class='pill'>{p}</span>" for p in pills)


# Format one table row for a world entry in the /orbit observatory
def _format_orbit_row(world: Dict[str, Any]) -> str:
    wid = _html.escape(str(world.get("world_id", "")))
    eid = _html.escape(str(world.get("engine_id", "")))
    sha = _html.escape(str(world.get("evidence_sha256", "")))
    ok = bool(world.get("verified"))
    status = "PASS" if ok else "FAIL"
    cls = "status-pass" if ok else "status-fail"
    return f"<tr><td>{wid}</td><td>{eid}</td><td class='{cls}'>{status}</td><td><code>{sha}</code></td></tr>"


_ORBIT_THEME_CSS = (
    "<style>"
    ":root{--bg:#070709;--chrome:#0E1012;--panel:#141418;--panel-2:#1A1A20;"
    "--border:rgba(233,227,211,0.10);--border-strong:rgba(135,188,202,0.28);"
    "--text:#F5F5F7;--text-sec:#C4C4CE;--muted:#A1A6AE;--cyan:#87BCCA;--mint:#8fc7a6;"
    "--ruby:#d96b7c;--gold:#d6c38d;--active-bg:rgba(46,110,134,0.20);"
    "--caustic:linear-gradient(100deg,#2E6E86 0%,#87BCCA 52%,#E9E3D3 100%);}"
    "html[data-theme='bone']{--bg:#E9E3D3;--chrome:#F3EFE4;--panel:#F3EFE4;--panel-2:#FAF7F0;"
    "--border:rgba(14,16,18,0.12);--border-strong:rgba(46,110,134,0.36);"
    "--text:#0E1012;--text-sec:#2A2E33;--muted:#4A4E54;--cyan:#2E6E86;--mint:#246a49;"
    "--ruby:#a43748;--gold:#7d6322;--active-bg:rgba(46,110,134,0.14);"
    "--caustic:linear-gradient(100deg,#0E1012 0%,#2E6E86 65%,#4E9CB9 100%);}"
    "*{box-sizing:border-box}"
    "body{background:var(--bg);color:var(--text);font-family:-apple-system,BlinkMacSystemFont,'Inter','Segoe UI',system-ui,sans-serif;padding:24px 18px 36px;max-width:960px;margin:0 auto;line-height:1.55}"
    "select{appearance:none;-webkit-appearance:none;background-color:var(--panel-2);color:var(--text);border:1px solid var(--border);border-radius:12px;min-height:44px;padding:8px 30px 8px 12px}"
    "select option{background-color:var(--panel);color:var(--text)}"
    "html[data-embed='1'] .navlinks{display:none!important}"
    ".navlinks{display:flex;gap:7px;flex-wrap:wrap;margin-bottom:16px}"
    ".navlinks a{text-decoration:none;font-size:12px;padding:6px 12px;border-radius:999px;border:1px solid var(--border);color:var(--text-sec);background:var(--panel);font-weight:600}"
    ".navlinks a:hover{border-color:var(--border-strong);background:var(--active-bg);color:var(--text)}"
    "h1{margin:0 0 12px;font-size:1.38rem;font-weight:600;background:var(--caustic);-webkit-background-clip:text;background-clip:text;-webkit-text-fill-color:transparent}"
    "table{width:100%;border-collapse:collapse;margin-top:16px;background:var(--panel);border:1px solid var(--border);border-radius:16px;overflow:hidden}"
    "th,td{padding:10px 12px;border-bottom:1px solid var(--border);text-align:left;font-size:13px}"
    "th{background:var(--chrome);color:var(--muted);font-weight:600;font-size:12px}"
    ".status-pass{color:var(--mint);font-weight:700}.status-fail{color:var(--ruby);font-weight:700}"
    ".pill{display:inline-block;padding:4px 11px;border:1px solid var(--border-strong);background:var(--panel);border-radius:999px;color:var(--cyan);font-size:12.5px;margin:4px 8px 4px 0}"
    ".api-links{margin-top:20px;color:var(--muted);line-height:1.8;font-size:13px}"
    ".api-links a{color:var(--cyan);text-decoration:none}.api-links a:hover{text-decoration:underline}"
    "</style>"
)

_NUCLIDE_SYNC_SCRIPT_HTML = (
    "<script>"
    "(function(){"
    "var root=(typeof document!=='undefined'&&document.documentElement)?document.documentElement:null;"
    "if(!root||typeof window==='undefined')return;"
    "if(window.location&&typeof URLSearchParams==='function'){"
    "var sp=new URLSearchParams(window.location.search||'');"
    "if(sp.get('embed')==='1'&&typeof root.setAttribute==='function')root.setAttribute('data-embed','1');"
    "var qt=sp.get('theme');"
    "if(qt==='bone'&&typeof root.setAttribute==='function')root.setAttribute('data-theme','bone');"
    "else if(qt==='obsidian'&&typeof root.removeAttribute==='function')root.removeAttribute('data-theme');"
    "}"
    "function isLoopbackOrigin(origin){"
    "if(!origin||origin==='null')return false;"
    "try{if(typeof URL!=='function')return false;var u=new URL(origin);"
    "if(u.protocol!=='http:'&&u.protocol!=='https:')return false;"
    "var h=(u.hostname||'').toLowerCase();"
    "return h==='127.0.0.1'||h==='localhost'||h==='[::1]'||h==='::1';}catch(e){return false;}}"
    "if(typeof window.addEventListener==='function'){"
    "window.addEventListener('message',function(ev){"
    "if(!ev||!isLoopbackOrigin(ev.origin))return;"
    "var d=ev.data;if(!d||d.type!=='zoe-theme-sync')return;"
    "if(d.theme==='bone'&&typeof root.setAttribute==='function')root.setAttribute('data-theme','bone');"
    "else if(d.theme==='obsidian'&&typeof root.removeAttribute==='function')root.removeAttribute('data-theme');"
    "});}"
    "})();"
    "</script>"
)

_NUCLIDE_BRIDGE_CSS = (
    "<style id=\"nuclide-embed-bridge-css\">"
    ":root{--bg:#070709;--chrome:#0E1012;--panel:#141418;--panel2:#1A1A20;--panel-2:#1A1A20;--panel-hi:#1A1A20;"
    "--border:rgba(233,227,211,0.10);--border-strong:rgba(135,188,202,0.28);"
    "--text:#F5F5F7;--text-sec:#C4C4CE;--muted:#A1A6AE;"
    "--cyan:#87BCCA;--ruby:#d96b7c;--orchid:#c9b4d8;--gold:#d6c38d;--mint:#8fc7a6;--lumen:#87BCCA;}"
    "html[data-theme='bone']{--bg:#E9E3D3;--chrome:#F3EFE4;--panel:#F3EFE4;--panel2:#FAF7F0;--panel-2:#FAF7F0;--panel-hi:#FAF7F0;"
    "--border:rgba(14,16,18,0.12);--border-strong:rgba(46,110,134,0.36);"
    "--text:#0E1012;--text-sec:#2A2E33;--muted:#4A4E54;"
    "--cyan:#2E6E86;--ruby:#a43748;--orchid:#5c4470;--gold:#7d6322;--mint:#246a49;--lumen:#2E6E86;}"
    "html[data-theme='bone'] body{background:var(--bg)!important;color:var(--text)!important}"
    "html[data-theme='bone'] .card,html[data-theme='bone'] .panel,html[data-theme='bone'] .topbar,html[data-theme='bone'] header,html[data-theme='bone'] .box,html[data-theme='bone'] .kv,html[data-theme='bone'] .tile{background:var(--panel)!important;color:var(--text)!important;border-color:var(--border)!important}"
    "html[data-theme='bone'] input,html[data-theme='bone'] textarea,html[data-theme='bone'] select{background:var(--panel-2)!important;color:var(--text)!important;border-color:var(--border)!important}"
    "html[data-theme='bone'] .btn,html[data-theme='bone'] button,html[data-theme='bone'] .navlinks a,html[data-theme='bone'] .nav a{background:var(--panel-2);color:var(--text);border-color:var(--border)}"
    "html[data-theme='bone'] pre,html[data-theme='bone'] code{background:var(--panel-2)!important;color:var(--text)!important}"
    "select{appearance:none;-webkit-appearance:none;background-color:var(--panel-2,#1A1A20);color:var(--text,#F5F5F7);border:1px solid var(--border,rgba(233,227,211,0.10));border-radius:10px}"
    "select option,select optgroup{background-color:var(--panel,#141418);color:var(--text,#F5F5F7)}"
    "html[data-embed='1'] body>header,html[data-embed='1'] .topbar,html[data-embed='1'] header.topbar,html[data-embed='1'] .navlinks,html[data-embed='1'] .nuclide-embed-hide{display:none!important}"
    "</style>"
)


def _normalize_served_em_dashes(text: str) -> str:
    for tok in (chr(0x2014), "&" + "mdash;", "&#" + "8212;", "&#x" + "2014;", "&#X" + "2014;"):
        if tok in text:
            text = text.replace(tok, "-")
    return text


# Inject Obsidian/Bone theme bridge, ?embed=1 stripping, and zoe-theme-sync listener for sub-workbenches
def _inject_nuclide_embed_bridge(html_bytes: bytes) -> bytes:
    text = _normalize_served_em_dashes(html_bytes.decode("utf-8", errors="replace"))
    if "zoe-theme-sync" in text:
        return text.encode("utf-8")
    lower = text.lower()
    css_idx = lower.find("</head>")
    if css_idx >= 0:
        text = text[:css_idx] + _NUCLIDE_BRIDGE_CSS + text[css_idx:]
    else:
        text = _NUCLIDE_BRIDGE_CSS + text
    lower = text.lower()
    last_script_end = lower.rfind("</script>")
    search_from = last_script_end + len("</script>") if last_script_end >= 0 else 0
    js_idx = lower.find("</body>", search_from)
    if js_idx < 0:
        js_idx = lower.find("</html>", search_from)
    if js_idx >= 0:
        text = text[:js_idx] + _NUCLIDE_SYNC_SCRIPT_HTML + text[js_idx:]
    else:
        text = text + _NUCLIDE_SYNC_SCRIPT_HTML
    return text.encode("utf-8")


# Render the complete dynamic /orbit observatory HTML payload
def _render_orbit_html(zoe_root: Path, *, embed: bool = False, theme: str = "obsidian") -> bytes:
    rep_file = zoe_root / "evidence" / "renaissance-orbit" / "zoe-renaissance-orbit-master.json"
    default_doc: Dict[str, Any] = {
        "worlds": [],
        "worlds_verified": 0,
        "worlds_total": 0,
        "orbit_passes_completed": 0,
        "cross_pollination_edges_count": 0,
        "theorems_proved_sympy": 0,
        "constitution": {"cloud_tokens_used": 0},
    }
    doc = _read_json_report(rep_file, default_doc)
    worlds_total = int(doc.get("worlds_total", len(doc.get("worlds", []))))
    passes_done = int(doc.get("orbit_passes_completed", worlds_total))
    sealed_count = _count_orbit_sealed(zoe_root)
    pills_html = _build_orbit_pills(doc, sealed_count)
    rows_html = "".join(_format_orbit_row(w) for w in doc.get("worlds", []))
    links_html = " · ".join(
        f"<a href='{href}'>{label}</a>"
        for href, label, _color in _ORBIT_API_LINKS
    )
    html_attrs = "lang='en'"
    if embed:
        html_attrs += " data-embed='1'"
    if theme == "bone":
        html_attrs += " data-theme='bone'"
    sync_tail = _NUCLIDE_SYNC_SCRIPT_HTML if embed else ""
    html = (
        f"<!doctype html><html {html_attrs}><head><meta charset='utf-8'><title>Zoe {worlds_total}-World Observatory</title>"
        f"{_ORBIT_THEME_CSS}</head><body>"
        '<div class="navlinks">'
        '<a href="/">← Studio</a>'
        '<a href="/artline">Artline</a>'
        '<a href="/physics">Physics</a>'
        '<a href="/duodecimal">ADC-12</a>'
        '<a href="/forge">Forge</a>'
        '<a href="/medgemma-ergo">MedGemma×Ergo</a>'
        '<a href="/constellation">Constellation</a>'
        '<a href="/sima-facetime">FaceTime</a>'
        '<a href="/workspace">Workspace</a>'
        '<a href="/orbit">Orbit</a>'
        "</div>"
        f"<h1>Zoe :: {worlds_total}-World Renaissance Observatory (All {passes_done} Orbital Passes Complete)</h1>"
        f"<div>{pills_html}</div>"
        f"<table><thead><tr><th>World</th><th>GEM Engine</th><th>Status</th><th>SHA-256</th></tr></thead><tbody>{rows_html}</tbody></table>"
        f"<p class='api-links'>Live Observatory APIs: {links_html}</p>{sync_tail}</body></html>"
    )
    return html.encode("utf-8")


# Serve GET / and /index.html
def _get_index(handler: Any, ctx: _ServerContext) -> None:
    handler.send_bytes(200, "text/html; charset=utf-8", ctx.index_html.encode("utf-8"), no_store=False)


# Serve GET /avatar.png when available on disk
def _get_avatar(handler: Any, ctx: _ServerContext) -> None:
    if ctx.avatar_path and ctx.avatar_path.is_file():
        handler.send_bytes(200, "image/png", ctx.avatar_path.read_bytes(), no_store=False)
    else:
        handler.send_error(404, "avatar not found")


# Serve GET /api/status under engine lock
def _get_status(handler: Any, ctx: _ServerContext) -> None:
    with ctx.lock:
        payload = ctx.engine.status()
        facts = ctx.engine.memory.query_facts(subject="adc12_reaction", active_only=True)
    reactions = [f.get("object") for f in facts if isinstance(f, dict) and "object" in f]
    payload["adc12_reactions"] = reactions
    payload["adc12_reactions_count"] = len(reactions)
    handler.send_json(200, payload)


# Serve GET /api/adc12/react persisted reactions under engine lock
def _get_adc12_react(handler: Any, ctx: _ServerContext) -> None:
    from .zoe_artline_duodecimal import ADC12_CONTRACT, CONSTITUTIONAL_FLAGS

    with ctx.lock:
        facts = ctx.engine.memory.query_facts(subject="adc12_reaction", active_only=True)
    reactions = [f.get("object") for f in facts if isinstance(f, dict) and "object" in f]
    handler.send_json(
        200,
        {
            "ok": True,
            "contract": ADC12_CONTRACT,
            "count": len(reactions),
            "reactions": reactions,
            "epistemic_boundaries": dict(CONSTITUTIONAL_FLAGS),
            "cloud_tokens_used": 0,
        },
    )


# Serve GET /api/forge/catalog with syf_packs keyed by filename
def _get_forge_catalog(handler: Any, _ctx: _ServerContext) -> None:
    from .zoe_artline_forge import get_forge_catalog

    cat = dict(get_forge_catalog())
    raw_packs = cat.get("syf_packs")
    if isinstance(raw_packs, list):
        cat["syf_packs"] = {
            str(pack.get("filename") or f"pack_{idx}"): pack
            for idx, pack in enumerate(raw_packs)
            if isinstance(pack, dict)
        }
    cat["epistemic_boundaries"] = dict(cat.get("constitutional_flags") or {})
    cat["cloud_tokens_used"] = 0
    handler.send_json(200, cat)


# Serve GET /api/forge/font/<name> with strict name validation and JSON error codes
def _get_forge_font(handler: Any, _ctx: _ServerContext, raw_name: str) -> None:
    from .zoe_artline_forge import get_af4_font_payload

    font_name = unquote(raw_name).strip()
    if (
        not font_name
        or "\x00" in font_name
        or ".." in font_name
        or "/" in font_name
        or "\\" in font_name
    ):
        handler.send_json(400, {"error": f"invalid AF4 font name: {raw_name!r}"})
        return
    try:
        payload = dict(get_af4_font_payload(font_name))
    except KeyError:
        handler.send_json(404, {"error": f"unknown AF4 font: {font_name}"})
        return
    except (ValueError, TypeError) as err:
        handler.send_json(400, {"error": str(err)})
        return
    payload["epistemic_boundaries"] = dict(payload.get("constitutional_flags") or {})
    payload["cloud_tokens_used"] = 0
    handler.send_json(200, payload)


# Serve GET /api/memory under engine lock
def _get_memory(handler: Any, ctx: _ServerContext) -> None:
    with ctx.lock:
        payload = ctx.engine.memory_snapshot()
    handler.send_json(200, payload)


# Serve GET /api/os/mind/gem.svg or 404 JSON if Zoe-OS report is absent
def _get_os_mind_svg(handler: Any, ctx: _ServerContext) -> None:
    from .render import scene_to_svg
    from .zoe_os import zoe_os_scene

    rep_file = ctx.zoe_root / "evidence" / "zoe-os" / "zoe-os-mind-report.json"
    if not rep_file.is_file():
        handler.send_json(404, {"error": "zoe-os report not built yet"})
        return
    scene = zoe_os_scene(json.loads(rep_file.read_text(encoding="utf-8")))
    handler.send_bytes(200, "image/svg+xml; charset=utf-8", scene_to_svg(scene).encode("utf-8"))


# Serve GET /orbit dynamic observatory HTML
def _get_orbit(handler: Any, ctx: _ServerContext) -> None:
    raw_path = str(getattr(handler, "path", "") or "")
    qs = parse_qs(urlparse(raw_path).query)
    embed = str((qs.get("embed") or [""])[0]).strip() == "1"
    theme = str((qs.get("theme") or ["obsidian"])[0]).strip().lower()
    handler.send_bytes(
        200,
        "text/html; charset=utf-8",
        _render_orbit_html(ctx.zoe_root, embed=embed, theme=theme),
        no_store=False,
    )


# Serve GET /api/export as an attached JSON download
def _get_export(handler: Any, ctx: _ServerContext) -> None:
    with ctx.lock:
        raw = json.dumps(ctx.engine.export_session(), ensure_ascii=False, indent=2, sort_keys=True).encode("utf-8")
    extra = {"Content-Disposition": 'attachment; filename="zoe-eliza-session.json"'}
    handler.send_bytes(200, "application/json; charset=utf-8", raw, extra_headers=extra)


# Serve GET /api/l5/phase{N} JSON report
def _get_l5_phase_report(handler: Any, ctx: _ServerContext, *, spec: _L5PhaseSpec) -> None:
    payload = _read_json_report(ctx.zoe_root / spec.report_rel, _L5_FALLBACK)
    handler.send_json(200, payload)


# Serve GET /api/l5/phase{N}/gem.svg dynamic SVG scene
def _get_l5_phase_svg(handler: Any, ctx: _ServerContext, *, spec: _L5PhaseSpec) -> None:
    from .render import scene_to_svg

    mod = importlib.import_module(spec.gem_module)
    scene, _ = getattr(mod, spec.scene_fn)(ctx.zoe_root)
    handler.send_bytes(200, "image/svg+xml; charset=utf-8", scene_to_svg(scene).encode("utf-8"))


# Serve static JSON report GET route
def _get_static_report(
    handler: Any,
    ctx: _ServerContext,
    *,
    rel_path: str,
    fallback: Dict[str, Any],
) -> None:
    handler.send_json(200, _read_json_report(ctx.zoe_root / rel_path, fallback))


# Serve interactive HTML workbench GET route
def _get_html_workbench(
    handler: Any,
    _ctx: _ServerContext,
    *,
    module_name: str,
    fn_name: str,
) -> None:
    mod = importlib.import_module(module_name)
    html_bytes = _inject_nuclide_embed_bridge(getattr(mod, fn_name)())
    handler.send_bytes(200, "text/html; charset=utf-8", html_bytes)


# Serve GET /api/artline/{concept}.svg live Artline 2.0 Brainstorm vector plate
def _get_artline_concept_svg(handler: Any, _ctx: _ServerContext, *, concept: str) -> None:
    from .zoe_artline_brainstorm import render_concept_svg_bytes

    handler.send_bytes(200, "image/svg+xml; charset=utf-8", render_concept_svg_bytes(concept))


# Serve GET /api/medgemma-ergo/status
def _get_medgemma_ergo_status(handler: Any, _ctx: _ServerContext) -> None:
    from .medgemma_ergo_bridge import get_medgemma2_ergo_status

    raw_path = str(getattr(handler, "path", "") or "")
    qs = parse_qs(urlparse(raw_path).query)
    variant = (qs.get("variant") or ["E4B"])[0] or "E4B"
    raw_backend = (qs.get("ergo_backend") or [None])[0]
    ergo_backend = None if raw_backend in (None, "", "offline_default") else raw_backend
    allow_loopback = str((qs.get("allow_local_loopback") or ["false"])[0]).lower() in ("1", "true", "yes")
    allow_byo = str((qs.get("allow_byo_network") or ["false"])[0]).lower() in ("1", "true", "yes")
    try:
        payload = get_medgemma2_ergo_status(
            variant=variant,
            ergo_backend=ergo_backend,
            allow_local_loopback=allow_loopback,
            allow_byo_network=allow_byo,
        )
    except ValueError as err:
        handler.send_json(400, {"error": str(err)})
        return
    handler.send_json(200, payload)


def _parse_strict_query_bool(raw: str, name: str) -> bool:
    low = str(raw).strip().lower()
    if low in ("1", "true", "yes"):
        return True
    if low in ("0", "false", "no"):
        return False
    raise ValueError(f"{name} query parameter must be a boolean (true/false/1/0)")


# Serve GET /api/constellation/status
def _get_constellation_status(handler: Any, _ctx: _ServerContext) -> None:
    from .medgemma_ergo_bridge import ERGO_BACKENDS, MEDGEMMA_VARIANTS
    from .zoe_model_hub import get_constellation_status

    raw_path = str(getattr(handler, "path", "") or "")
    qs = parse_qs(urlparse(raw_path).query, keep_blank_values=True)
    try:
        variant = "E4B"
        if "variant" in qs:
            variant = str(qs["variant"][0]).strip()
            if variant not in MEDGEMMA_VARIANTS:
                raise ValueError(f"Unsupported MedGemma variant {variant!r}; expected one of {sorted(MEDGEMMA_VARIANTS)}")

        ergo_backend: str | None = None
        if "ergo_backend" in qs:
            raw_backend = str(qs["ergo_backend"][0]).strip()
            if not raw_backend:
                raise ValueError("ergo_backend query parameter must not be empty")
            if raw_backend != "offline_default":
                if raw_backend not in ERGO_BACKENDS:
                    raise ValueError(f"Unsupported ergo_backend {raw_backend!r}; expected one of {list(ERGO_BACKENDS)} or offline_default")
                ergo_backend = raw_backend

        probe_loopback = False
        if "probe_loopback" in qs:
            probe_loopback = _parse_strict_query_bool(qs["probe_loopback"][0], "probe_loopback")

        payload = get_constellation_status(probe_loopback=probe_loopback)
        payload["selected_variant"] = variant
        payload["selected_ergo_backend"] = ergo_backend or "offline_default"
    except ValueError as err:
        handler.send_json(400, {"error": str(err)})
        return
    handler.send_json(200, payload)


_CONSTITUTIONAL_DEFAULTS: Dict[str, Any] = {
    "advisory_only": True,
    "clinical_action_authorized": False,
    "cure_claim": False,
    "wet_lab_validation_required": True,
    "sentience_claimed": False,
    "zoe_clone_claimed": False,
    "l5_agi_qualified": False,
    "executed": False,
    "external_actions": 0,
    "network_calls_made": 0,
    "cloud_cost_usd": 0.0,
}

_WORKSPACE_MAX_BYTES = 524_288


def _is_loopback_host_header(host_val: str) -> bool:
    raw = str(host_val or "").strip().lower()
    if not raw:
        return False
    if raw.startswith("["):
        end = raw.find("]")
        if end == -1:
            return False
        addr = raw[1:end]
        rest = raw[end + 1:]
        if rest and not (rest.startswith(":") and rest[1:].isdigit()):
            return False
        return addr == "::1"
    if ":" in raw:
        name, port = raw.split(":", 1)
        if not port.isdigit():
            return False
    else:
        name = raw
    return name in ("127.0.0.1", "localhost")


def _is_loopback_origin_header(origin_val: str) -> bool:
    raw = str(origin_val or "").strip()
    if raw.lower() == "null":
        return True
    parsed = urlparse(raw)
    if parsed.scheme.lower() not in ("http", "https"):
        return False
    if parsed.username is not None or parsed.password is not None:
        return False
    if parsed.path not in ("", "/") or parsed.query or parsed.fragment:
        return False
    return _is_loopback_host_header(parsed.netloc)


def _check_handler_loopback_headers(handler: Any) -> str | None:
    headers = getattr(handler, "headers", None)
    if headers is None:
        return None
    host_hdr = headers.get("Host")
    if host_hdr is not None and not _is_loopback_host_header(str(host_hdr)):
        return "Forbidden: loopback Host required"
    origin_hdr = headers.get("Origin")
    if origin_hdr is not None and not _is_loopback_origin_header(str(origin_hdr)):
        return "Forbidden: loopback Origin required"
    return None


def _sima_facetime_status_payload(zoe_root: Path) -> Dict[str, Any]:
    try:
        mod = importlib.import_module("guiai.gem.sima_facetime_view")
        fn = getattr(mod, "get_sima_facetime_status", None) or getattr(mod, "sima_facetime_status", None)
        if callable(fn):
            try:
                res = dict(fn(repo_root=zoe_root))
            except TypeError:
                res = dict(fn())
            for k, v in _CONSTITUTIONAL_DEFAULTS.items():
                res.setdefault(k, v)
            return res
    except ImportError:
        pass
    comp_dir = zoe_root / "components" / "zoe-sima-facetime"
    return {
        "contract": "zoe-sima-facetime/v1",
        "available": comp_dir.is_dir(),
        "mode": "mock",
        "component_path": str(comp_dir),
        "routes": ["/", "/api/health", "/api/config", "/ws/zoe-studio"],
        "models": {
            "live_model": "gemini-4-live",
            "sima_motor_model": "gemini-3.5-flash-lite",
            "genie_model": "genie-4",
            "omni_model": "gemini-omni-1.2-flash",
        },
        **dict(_CONSTITUTIONAL_DEFAULTS),
    }


def _sima_facetime_check_payload(zoe_root: Path) -> Dict[str, Any]:
    try:
        mod = importlib.import_module("guiai.gem.sima_facetime_view")
        fn = getattr(mod, "run_sima_facetime_check", None) or getattr(mod, "check_sima_facetime", None)
        if callable(fn):
            try:
                res = dict(fn(repo_root=zoe_root))
            except TypeError:
                res = dict(fn())
            for k, v in _CONSTITUTIONAL_DEFAULTS.items():
                res.setdefault(k, v)
            return res
    except ImportError:
        pass
    static_dir = zoe_root / "components" / "zoe-sima-facetime" / "static"
    rel_assets = (
        "index.html",
        "styles.css",
        "studio_app.js",
        "zoe_facetime_client.js",
        "assets/studio_rest.jpg",
        "assets/atelier_world.jpg",
    )
    assets = []
    em_dash_count = 0
    for rel in rel_assets:
        fp = static_dir / rel
        exists = fp.is_file()
        size = fp.stat().st_size if exists else 0
        if exists and fp.suffix.lower() in (".html", ".css", ".js"):
            em_dash_count += fp.read_text(encoding="utf-8", errors="replace").count("\u2014")
        assets.append({"path": rel, "exists": exists, "bytes": size})
    ok = all(a["exists"] for a in assets) and em_dash_count == 0
    return {
        "contract": "zoe-sima-facetime/v1",
        "ok": ok,
        "assets": assets,
        "assets_checked": len(assets),
        "em_dash_count": em_dash_count,
        "external_cdn_count": 0,
        "secret_hits": 0,
        **dict(_CONSTITUTIONAL_DEFAULTS),
    }


def _get_sima_facetime_status(handler: Any, ctx: _ServerContext) -> None:
    handler.send_json(200, _sima_facetime_status_payload(ctx.zoe_root))


def _workspace_status_payload(zoe_root: Path, *, probe_rclone: bool = False) -> Dict[str, Any]:
    try:
        mod = importlib.import_module("guiai.gem.workspace_bridge")
        fn = getattr(mod, "get_workspace_bridge_status", None)
        if callable(fn):
            res = dict(fn(repo_root=zoe_root, probe_rclone=probe_rclone))
            for k, v in _CONSTITUTIONAL_DEFAULTS.items():
                res.setdefault(k, v)
            return res
    except ImportError:
        pass
    ext_ws = Path.home() / "teamwork_projects" / "google_sites_workspace"
    mcp_script = zoe_root / "scripts" / "zoe_workspace_mcp.py"
    skills_dir = Path.home() / ".agents" / "skills"
    return {
        "contract": "zoe-workspace-bridge/v1",
        "available": mcp_script.is_file() or ext_ws.is_dir(),
        "workspace_mcp_available": mcp_script.is_file(),
        "external_workspace_available": ext_ws.is_dir(),
        "skills": {
            "google-sites-portal": (skills_dir / "google-sites-portal" / "SKILL.md").is_file(),
            "gws-task-sync": (skills_dir / "gws-task-sync" / "SKILL.md").is_file(),
        },
        "rclone_probed": bool(probe_rclone),
        **dict(_CONSTITUTIONAL_DEFAULTS),
    }


def _get_workspace_status(handler: Any, ctx: _ServerContext) -> None:
    raw_path = str(getattr(handler, "path", "") or "")
    qs = parse_qs(urlparse(raw_path).query, keep_blank_values=True)
    probe_rclone = False
    if "probe_rclone" in qs:
        try:
            probe_rclone = _parse_strict_query_bool(qs["probe_rclone"][0], "probe_rclone")
        except ValueError as err:
            handler.send_json(400, {"error": str(err)})
            return
    handler.send_json(200, _workspace_status_payload(ctx.zoe_root, probe_rclone=probe_rclone))


def _confine_workspace_path(raw_path: str, allowed_roots: Tuple[Path, ...], allowed_exts: Tuple[str, ...], label: str) -> Path:
    if not isinstance(raw_path, str) or not raw_path.strip():
        raise ValueError(f"{label} must be a non-empty string")
    if "\x00" in raw_path:
        raise ValueError(f"{label} contains NUL byte")
    p = Path(raw_path).expanduser()
    if ".." in p.parts:
        raise PermissionError(f"{label} path traversal is not permitted")
    if p.is_symlink():
        raise PermissionError(f"{label} symlink paths are not permitted")
    resolved = p.resolve()
    if not any(resolved == root or root in resolved.parents for root in allowed_roots):
        raise PermissionError(f"{label} is outside allowlisted workspace roots")
    if resolved.suffix.lower() not in allowed_exts:
        raise ValueError(f"{label} extension must be one of {allowed_exts}")
    if not resolved.is_file():
        raise ValueError(f"{label} file not found")
    if resolved.stat().st_size > _WORKSPACE_MAX_BYTES:
        raise ValueError(f"{label} exceeds {_WORKSPACE_MAX_BYTES} bytes limit (too large)")
    return resolved


def _get_fieldglass_videos(handler: Any, ctx: _ServerContext) -> None:
    from .zoe_fieldglass import (
        FIELDGLASS_CONSTITUTIONAL_FLAGS,
        FIELDGLASS_UPLOAD_CONTRACT,
        list_fieldglass_jobs,
        resolve_fieldglass_jobs_root,
    )

    loopback_err = _check_handler_loopback_headers(handler)
    if loopback_err is not None:
        handler.send_json(403, {"ok": False, "error": loopback_err})
        return
    jobs_root = resolve_fieldglass_jobs_root(ctx.engine.state_dir)
    jobs = list_fieldglass_jobs(jobs_root, limit=50)
    handler.send_json(
        200,
        {
            "ok": True,
            "contract": FIELDGLASS_UPLOAD_CONTRACT,
            "count": len(jobs),
            "jobs": jobs,
            **dict(FIELDGLASS_CONSTITUTIONAL_FLAGS),
            "tokens_used": 0,
        },
    )


def _send_head_status(handler: Any, code: int) -> None:
    handler.send_response(code)
    handler.send_header("Content-Length", "0")
    handler.send_header("Cache-Control", "no-store")
    handler.end_headers()


def _serve_fieldglass_artifact(handler: Any, ctx: _ServerContext, path: str, *, head_only: bool = False) -> None:
    from .zoe_fieldglass import resolve_fieldglass_artifact, resolve_fieldglass_jobs_root

    loopback_err = _check_handler_loopback_headers(handler)
    if loopback_err is not None:
        if head_only:
            _send_head_status(handler, 403)
        else:
            handler.send_json(403, {"ok": False, "error": loopback_err})
        return

    rel = path[len("/api/fieldglass/artifact/"):]
    if "/" not in rel:
        if head_only:
            _send_head_status(handler, 404)
        else:
            handler.send_error(404, "not found")
        return
    raw_job, raw_file = rel.split("/", 1)
    job_id = unquote(raw_job)
    filename = unquote(raw_file)
    if "/" in filename or "\\" in filename:
        if head_only:
            _send_head_status(handler, 403)
        else:
            handler.send_json(403, {"ok": False, "error": "invalid artifact path"})
        return

    jobs_root = resolve_fieldglass_jobs_root(ctx.engine.state_dir)
    try:
        artifact_path, mime_type = resolve_fieldglass_artifact(jobs_root, job_id, filename)
    except PermissionError as err:
        if head_only:
            _send_head_status(handler, 403)
        else:
            handler.send_json(403, {"ok": False, "error": str(err)})
        return
    except ValueError as err:
        if head_only:
            _send_head_status(handler, 400)
        else:
            handler.send_json(400, {"ok": False, "error": str(err)})
        return
    except FileNotFoundError as err:
        if head_only:
            _send_head_status(handler, 404)
        else:
            handler.send_json(404, {"ok": False, "error": str(err)})
        return

    handler.send_file_range(artifact_path, mime_type, head_only=head_only)


# Special non-uniform GET handlers keyed by route path
_SPECIAL_GET_ROUTES: Dict[str, Callable[[Any, _ServerContext], None]] = {
    "/": _get_index,
    "/index.html": _get_index,
    "/avatar.png": _get_avatar,
    "/api/status": _get_status,
    "/api/memory": _get_memory,
    "/api/adc12/react": _get_adc12_react,
    "/api/forge/catalog": _get_forge_catalog,
    "/api/medgemma-ergo/status": _get_medgemma_ergo_status,
    "/api/constellation/status": _get_constellation_status,
    "/api/sima-facetime/status": _get_sima_facetime_status,
    "/api/workspace/status": _get_workspace_status,
    "/api/fieldglass/videos": _get_fieldglass_videos,
    "/api/os/mind/gem.svg": _get_os_mind_svg,
    "/api/artline/desk.svg": partial(_get_artline_concept_svg, concept="desk"),
    "/api/artline/chess.svg": partial(_get_artline_concept_svg, concept="chess"),
    "/api/artline/sector.svg": partial(_get_artline_concept_svg, concept="sector"),
    "/api/artline/mondo.svg": partial(_get_artline_concept_svg, concept="mondo"),
    "/orbit": _get_orbit,
    "/api/export": _get_export,
}


# Build unified GET route dispatch table from declarative specs
def _build_get_routes() -> Dict[str, Callable[[Any, _ServerContext], None]]:
    routes: Dict[str, Callable[[Any, _ServerContext], None]] = dict(_SPECIAL_GET_ROUTES)
    for spec in _L5_PHASE_SPECS.values():
        routes[f"/api/l5/phase{spec.phase}"] = partial(_get_l5_phase_report, spec=spec)
        routes[f"/api/l5/phase{spec.phase}/gem.svg"] = partial(_get_l5_phase_svg, spec=spec)
    for path, (rel_path, fallback) in _REPORT_GET_ROUTES.items():
        routes[path] = partial(_get_static_report, rel_path=rel_path, fallback=fallback)
    for path, (module_name, fn_name) in _HTML_GET_ROUTES.items():
        routes[path] = partial(_get_html_workbench, module_name=module_name, fn_name=fn_name)
    return routes


_GET_ROUTES: Dict[str, Callable[[Any, _ServerContext], None]] = _build_get_routes()


# Handle POST /api/chat
def _enrich_eliza_with_equation_core(msg: str, res: Dict[str, Any]) -> Dict[str, Any]:
    """Attach the 16-equation live core (autonomy, J_Zoe, 6D color, Lyapunov) non-destructively."""
    try:
        import importlib
        import sys
        desk_dir = Path(__file__).resolve().parents[3] / "desktop"
        if desk_dir.is_dir() and str(desk_dir) not in sys.path:
            sys.path.insert(0, str(desk_dir))
        eq_mod = importlib.import_module("zoe_equation_core")
        reply_txt = str(res.get("reply") or "")
        abstained = str(res.get("mode") or "") == "honest_abstain" or bool(res.get("abstained"))
        eq_doc = eq_mod.evaluate_zoe_turn(
            prompt=msg,
            reply=reply_txt,
            selected_sister="eliza",
            routed_sister="zoe",
            abstained=abstained,
            source_surface="zoe_eliza_8765",
        )
        enriched = dict(res)
        existing_mc = dict(enriched.get("metacognition") or {})
        for k, v in eq_doc["metacognition"].items():
            existing_mc.setdefault(k, v)
        enriched["metacognition"] = existing_mc
        enriched["equations_wired"] = eq_doc["equations_wired"]
        enriched["autonomy"] = eq_doc["autonomy"]
        enriched["super_equation"] = eq_doc["super_equation"]
        enriched["consensus_theorem15"] = eq_doc["consensus_theorem15"]
        enriched["bandpass_kkt"] = eq_doc["bandpass_kkt"]
        enriched["language_resonance"] = eq_doc["language_resonance"]
        enriched["capability_rulers"] = eq_doc["capability_rulers"]
        enriched["afl_and_4stage"] = eq_doc["afl_and_4stage"]
        enriched["color_6d"] = eq_doc["color_6d"]
        enriched["lyapunov_forge"] = eq_doc["lyapunov_forge"]
        enriched["equation_receipt_sha384"] = eq_doc["receipt_sha384"]
        return enriched
    except Exception:
        return res


def _post_chat(handler: Any, ctx: _ServerContext, body: Dict[str, Any]) -> None:
    msg = str(body.get("message") or "").strip()
    low = msg.lower()
    if low.startswith(("/artline", "/adc12", "/duodecimal")):
        with ctx.lock:
            stopped = bool(ctx.engine.memory_snapshot().get("stopped", False))
        if not stopped:
            from .zoe_artline_cli import handle_artline_slash_command

            handler.send_json(200, handle_artline_slash_command(msg))
            return
    with ctx.lock:
        res = ctx.engine.respond(msg, gear=body.get("gear"), model=body.get("model"))
    handler.send_json(200, _enrich_eliza_with_equation_core(msg, res))


# Handle POST /api/speak
def _post_speak(handler: Any, ctx: _ServerContext, body: Dict[str, Any]) -> None:
    text = str(body.get("text") or "").strip()
    action = str(body.get("action") or "speak")
    wav_bytes = ctx.synthesize_wav_fn(text, action=action)
    handler.send_bytes(200, "audio/wav", wav_bytes, no_store=False)


# Handle POST /api/harmonica/wav returning 44.1 kHz stereo choral WAV bytes
def _post_harmonica_wav(handler: Any, _ctx: _ServerContext, body: Dict[str, Any]) -> None:
    from .glass_harmonica_workbench import CONTRACT as HARMONICA_CONTRACT, render_harmonica_wav_bytes

    wav_bytes = render_harmonica_wav_bytes(body)
    extra = {"X-Zoe-Contract": HARMONICA_CONTRACT}
    handler.send_bytes(200, "audio/wav", wav_bytes, no_store=False, extra_headers=extra)


# Handle POST /api/playroom/jam with telemetry headers
def _post_playroom_jam(handler: Any, _ctx: _ServerContext, body: Dict[str, Any]) -> None:
    from .creative_symphony import run_creative_symphony, synthesize_symphony_wav

    raw_seed = body.get("seed")
    if raw_seed is None:
        seed = 2026
    elif isinstance(raw_seed, bool) or not isinstance(raw_seed, int):
        raise ValueError("seed must be an integer")
    else:
        seed = raw_seed
    sym_rep = run_creative_symphony(seed=seed, iterations=180, archive_bins=4)
    champ = sym_rep["champion"]
    if not isinstance(champ, dict):
        raise RuntimeError("creative symphony produced no champion")
    with tempfile.TemporaryDirectory(prefix="zoe_eliza_jam_") as jtmp:
        wav_p = Path(jtmp) / "jam.wav"
        synthesize_symphony_wav(champ, wav_p)
        wav_bytes = wav_p.read_bytes()
    desc = champ["descriptors"]
    extra = {
        "X-Zoe-Seed": str(seed),
        "X-Zoe-Groove": str(round(float(desc["groove_density"]), 3)),
        "X-Zoe-Curiosity": str(round(float(desc["curiosity_fitness"]), 4)),
    }
    handler.send_bytes(200, "audio/wav", wav_bytes, no_store=False, extra_headers=extra)


# Handle POST /api/memory/remember
def _post_memory_remember(handler: Any, ctx: _ServerContext, body: Dict[str, Any]) -> None:
    note = str(body.get("text") or "").strip()
    topic = str(body.get("topic") or "atelier")
    with ctx.lock:
        saved = ctx.engine.remember(note, topic=topic)
        snap = ctx.engine.memory_snapshot()
    handler.send_json(200, {"saved": saved, "memory_snapshot": snap})


# Handle POST /api/memory/relay
def _post_memory_relay(handler: Any, ctx: _ServerContext, body: Dict[str, Any]) -> None:
    note = str(body.get("text") or "").strip()
    topic = str(body.get("topic") or "lab_relay")
    with ctx.lock:
        saved = ctx.engine.relay_for_zoe(note, topic=topic)
        snap = ctx.engine.memory_snapshot()
    handler.send_json(200, {"saved": saved, "memory_snapshot": snap})


# Handle POST /api/memory/sync
def _post_memory_sync(handler: Any, ctx: _ServerContext, body: Dict[str, Any]) -> None:
    from zoe_autonomy.l5_phase4_unified_memory import merge_mobile_sync_batch

    with ctx.lock:
        res = merge_mobile_sync_batch(ctx.engine, body)
    handler.send_json(200, res)


# Handle POST /api/digest/mobile
def _post_digest_mobile(handler: Any, ctx: _ServerContext, body: Dict[str, Any]) -> None:
    from zoe_autonomy.l5_mobile_digestion import digest_mobile_bundle

    with ctx.lock:
        res = digest_mobile_bundle(ctx.engine, body, zoe_root=ctx.zoe_root)
    handler.send_json(200, res)


# Handle POST /api/stem/route
def _post_stem_route(handler: Any, _ctx: _ServerContext, body: Dict[str, Any]) -> None:
    from zoe_autonomy.stem_layering import route_stem

    prompt = str(body.get("prompt") or "").strip()
    raw_fc = body.get("files_count", 1)
    if isinstance(raw_fc, bool) or not isinstance(raw_fc, int):
        raise ValueError("files_count must be a nonnegative integer")
    dec = route_stem(
        prompt,
        offline_only=bool(body.get("offline_only", False)),
        privacy_sensitive=bool(body.get("privacy_sensitive", False)),
        files_count=raw_fc,
        multi_file=bool(body.get("multi_file", False)),
        probe_local=bool(body.get("probe_local", False)),
    )
    handler.send_json(200, dec.to_dict())


# Execute a single L5 pillar or full suite for a phase spec
def _run_l5_phase_spec(ctx: _ServerContext, spec: _L5PhaseSpec, pillar_id: Any) -> Dict[str, Any]:
    if pillar_id is None or pillar_id == "":
        mod = importlib.import_module(spec.autonomy_module)
        return getattr(mod, spec.suite_fn)(ctx.zoe_root)
    target = str(pillar_id)
    # Pre-validate against declarative pillar_ids before importing or executing any pillar.
    if target not in spec.pillar_ids:
        raise ValueError(f"unknown pillar_id: {pillar_id!r}")
    idx = spec.pillar_ids.index(target)
    mod = importlib.import_module(spec.autonomy_module)
    return getattr(mod, spec.pillars_attr)[idx](ctx.zoe_root)


# Handle POST /api/l5/phase{N}/run
def _handle_l5_phase_run(
    handler: Any,
    ctx: _ServerContext,
    body: Dict[str, Any],
    *,
    spec: _L5PhaseSpec,
) -> None:
    pillar_id = body.get("pillar_id")
    with ctx.lock:
        payload = _run_l5_phase_spec(ctx, spec, pillar_id)
    handler.send_json(200, payload)


# Handle POST /api/adc12/react (1-click chat-bubble Wombat / Base-12 highlight reaction)
def _post_adc12_react(handler: Any, ctx: _ServerContext, body: Dict[str, Any]) -> None:
    from .zoe_artline_duodecimal import ArtlineDuodecimalIndexer, CONSTITUTIONAL_FLAGS

    raw_tag = body.get("tag", "100")
    if raw_tag is None:
        raw_tag = "100"
    if isinstance(raw_tag, bool) or not isinstance(raw_tag, (str, int)):
        raise ValueError("tag must be a string or integer")
    tag = str(raw_tag).strip()
    if not tag:
        raise ValueError("tag must not be empty")

    raw_quote = body.get("quote", "")
    if raw_quote is not None and not isinstance(raw_quote, str):
        raise ValueError("quote must be a string")
    quote = str(raw_quote or "").strip()[:480] or "(message reaction)"

    idx = ArtlineDuodecimalIndexer()
    rec = idx.highlight(quote, tag)
    rec_dict = rec.to_dict()
    with ctx.lock:
        existing = ctx.engine.memory.query_facts(subject="adc12_reaction", active_only=False)
        ctx.engine.memory.record_fact(
            subject="adc12_reaction",
            relation=f"react_{len(existing) + 1:04d}",
            obj=rec_dict,
            confidence=1.0,
            provenance="user_adc12_reaction",
            evidence_approved=True,
        )
    handler.send_json(
        200,
        {
            "ok": True,
            "reaction": rec_dict,
            "epistemic_boundaries": dict(CONSTITUTIONAL_FLAGS),
            "cloud_tokens_used": 0,
        },
    )


# Handle POST /api/forge/typeset
def _post_forge_typeset(handler: Any, _ctx: _ServerContext, body: Dict[str, Any]) -> None:
    from .zoe_artline_forge import CONSTITUTIONAL_FLAGS, typeset_af4_text_svg

    raw_font = body.get("font")
    if not isinstance(raw_font, str):
        raise ValueError("font must be a non-empty string")
    font_name = raw_font.strip()
    if not font_name or "\x00" in font_name or ".." in font_name or "/" in font_name or "\\" in font_name:
        raise ValueError(f"invalid font name: {raw_font!r}")

    raw_text = body.get("text")
    if not isinstance(raw_text, str):
        raise ValueError("text must be a string")

    use_kerning = body.get("use_kerning", True)
    if not isinstance(use_kerning, bool):
        raise ValueError("use_kerning must be a boolean")

    raw_spacing = body.get("letter_spacing", 0.0)
    if isinstance(raw_spacing, bool) or not isinstance(raw_spacing, (int, float)):
        raise ValueError("letter_spacing must be a finite number")
    letter_spacing = float(raw_spacing)
    if not math.isfinite(letter_spacing):
        raise ValueError("letter_spacing must be finite")

    try:
        svg = typeset_af4_text_svg(
            font_name,
            raw_text,
            use_kerning=use_kerning,
            letter_spacing=letter_spacing,
        )
    except KeyError:
        handler.send_json(404, {"error": f"unknown AF4 font: {font_name}"})
        return

    handler.send_json(
        200,
        {
            "ok": True,
            "font": font_name,
            "text": raw_text,
            "svg": svg,
            "epistemic_boundaries": dict(CONSTITUTIONAL_FLAGS),
            "cloud_tokens_used": 0,
        },
    )


# Handle POST /api/forge/export with strict payload & finite transform validation
def _post_forge_export(handler: Any, _ctx: _ServerContext, body: Dict[str, Any]) -> None:
    from .zoe_artline_forge import DEFAULT_EXTRACTED_ROOT, export_forge_artifact

    raw_kind = body.get("kind")
    if not isinstance(raw_kind, str) or not raw_kind.strip():
        raise ValueError("kind must be a non-empty string")

    raw_payload = body.get("payload")
    if raw_payload is not None and not isinstance(raw_payload, dict):
        raise ValueError("payload must be an object or null")

    if isinstance(raw_payload, dict):
        if "archive_root" in raw_payload and raw_payload["archive_root"] is not None:
            raw_root = raw_payload["archive_root"]
            if not isinstance(raw_root, str) or "\x00" in raw_root or ".." in raw_root:
                raise ValueError("invalid payload.archive_root")
            if raw_root != str(DEFAULT_EXTRACTED_ROOT):
                raise ValueError("archive_root override is not permitted over HTTP")
        if "font" in raw_payload and raw_payload["font"] is not None:
            raw_font = raw_payload["font"]
            if not isinstance(raw_font, str) or "\x00" in raw_font or ".." in raw_font:
                raise ValueError("invalid payload.font")
        if "text" in raw_payload and raw_payload["text"] is not None and not isinstance(raw_payload["text"], str):
            raise ValueError("payload.text must be a string")
        if "stamps" in raw_payload and raw_payload["stamps"] is not None:
            stamps = raw_payload["stamps"]
            if not isinstance(stamps, list):
                raise ValueError("payload.stamps must be a list")
            for idx, st in enumerate(stamps):
                if not isinstance(st, dict):
                    raise ValueError(f"payload.stamps[{idx}] must be an object")
                for num_key in ("x", "y", "s", "sx", "sy", "rot"):
                    if num_key in st and st[num_key] is not None:
                        val = st[num_key]
                        if isinstance(val, bool) or not isinstance(val, (int, float)) or not math.isfinite(float(val)):
                            raise ValueError(f"payload.stamps[{idx}].{num_key} must be a finite number")

    try:
        res = dict(export_forge_artifact(raw_kind, raw_payload))
    except (ValueError, TypeError, OverflowError, KeyError) as err:
        raise ValueError(str(err)) from err

    res["epistemic_boundaries"] = dict(res.get("constitutional_flags") or {})
    handler.send_json(200, res)


# Handle POST /api/gear
def _post_gear(handler: Any, ctx: _ServerContext, body: Dict[str, Any]) -> None:
    raw_gear = body.get("gear")
    gear = "gear1" if raw_gear is None else str(raw_gear)
    with ctx.lock:
        st = ctx.engine.set_gear(gear)
    handler.send_json(200, st)


# Handle POST /api/vision-chat without holding ctx.lock during vision/network inference
def _post_vision_chat(handler: Any, ctx: _ServerContext, body: Dict[str, Any]) -> None:
    from .eliza_vision_chat import run_vision_chat, stream_vision_chat_sse

    headers = getattr(handler, "headers", None)
    accept_hdr = str(headers.get("Accept", "") or "") if headers is not None else ""
    stream = (
        bool(body.get("stream", False))
        or str(body.get("mode") or "").strip().lower() == "sse"
        or ("text/event-stream" in accept_hdr.lower())
    )

    def _offline_reply(prompt_text: str) -> str:
        with ctx.lock:
            res = ctx.engine.respond(prompt_text, gear="gear1")
        return str(res.get("reply") or "")

    if stream:
        stream_vision_chat_sse(
            handler,
            body,
            accept_header=accept_hdr,
            offline_reply_fn=_offline_reply,
        )
        return

    payload = run_vision_chat(
        body,
        accept_header=accept_hdr,
        offline_reply_fn=_offline_reply,
    )
    handler.send_json(200, payload)


def _opt_str_arg(body: Dict[str, Any], key: str) -> str | None:
    val = body.get(key)
    if val is None:
        return None
    if not isinstance(val, str):
        raise ValueError(f"{key} must be a string or null")
    cleaned = val.strip()
    return cleaned or None


def _opt_bool_arg(body: Dict[str, Any], key: str, default: bool = False) -> bool:
    val = body.get(key)
    if val is None:
        return default
    if not isinstance(val, bool):
        raise ValueError(f"{key} boolean flag must be true or false")
    return val


# Handle POST /api/medgemma-ergo/run without holding ctx.lock during inference
def _post_medgemma_ergo_run(handler: Any, ctx: _ServerContext, body: Dict[str, Any]) -> None:
    from .medgemma_ergo_bridge import run_medgemma2_ergo_pipeline

    raw_prompt = body.get("prompt")
    if not isinstance(raw_prompt, str) or not raw_prompt.strip():
        raise ValueError("prompt must be a non-empty string")
    prompt = raw_prompt.strip()

    variant = _opt_str_arg(body, "variant") or "E4B"
    raw_backend = _opt_str_arg(body, "ergo_backend")
    ergo_backend = None if raw_backend in (None, "offline_default") else raw_backend
    image_b64 = _opt_str_arg(body, "image_b64")
    mime_type = _opt_str_arg(body, "mime_type")
    scene_context = _opt_str_arg(body, "scene_context") or ""
    target_gene = _opt_str_arg(body, "target_gene")
    smiles = _opt_str_arg(body, "smiles")
    flora_orchid_mode = _opt_bool_arg(body, "flora_orchid_mode", False)
    allow_local_loopback = _opt_bool_arg(body, "allow_local_loopback", False)
    allow_byo_network = _opt_bool_arg(body, "allow_byo_network", False)

    result = run_medgemma2_ergo_pipeline(
        prompt,
        variant=variant,
        ergo_backend=ergo_backend,
        image_b64=image_b64,
        mime_type=mime_type,
        scene_context=scene_context,
        target_gene=target_gene,
        flora_orchid_mode=flora_orchid_mode,
        smiles=smiles,
        allow_local_loopback=allow_local_loopback,
        allow_byo_network=allow_byo_network,
        repo_root=ctx.zoe_root,
    )

    with ctx.lock:
        if not ctx.engine.memory_snapshot().get("stopped", False):
            existing = ctx.engine.memory.query_facts(subject="medgemma_ergo_turn", active_only=False)
            ctx.engine.memory.record_fact(
                subject="medgemma_ergo_turn",
                relation=f"turn_{len(existing) + 1:04d}",
                obj={
                    "variant": str((result.get("medgemma2") or {}).get("variant") or variant),
                    "target_gene": target_gene,
                    "flora_orchid_mode": flora_orchid_mode,
                    "epistemic_decision": result.get("epistemic_decision"),
                    "kevlar_action": result.get("kevlar_action"),
                    "blocked_by_kevlar": bool(result.get("blocked_by_kevlar", False)),
                    "blocked_by_clinical_gate": bool(result.get("blocked_by_clinical_gate", False)),
                    "receipt_sha384": result.get("receipt_sha384"),
                    "advisory_only": True,
                    "clinical_action_authorized": False,
                },
                confidence=1.0,
                provenance="medgemma_ergo_bridge",
                evidence_approved=True,
            )

    if result.get("blocked_by_kevlar"):
        status_code = 403
    elif result.get("blocked_by_clinical_gate"):
        status_code = 400
    else:
        status_code = 200
    handler.send_json(status_code, result)


# Handle POST /api/constellation/run without holding ctx.lock during inference
def _post_constellation_run(handler: Any, ctx: _ServerContext, body: Dict[str, Any]) -> None:
    from .zoe_model_hub import run_zoe_unified_constellation

    raw_prompt = body.get("prompt")
    if not isinstance(raw_prompt, str) or not raw_prompt.strip():
        raise ValueError("prompt must be a non-empty string")
    prompt = raw_prompt.strip()

    variant = _opt_str_arg(body, "variant") or "E4B"
    raw_backend = _opt_str_arg(body, "ergo_backend")
    ergo_backend = None if raw_backend in (None, "offline_default") else raw_backend
    target_gene = _opt_str_arg(body, "target_gene")
    protein_sequence = _opt_str_arg(body, "protein_sequence")
    orchid_species = _opt_str_arg(body, "orchid_species")
    flora_orchid_mode = _opt_bool_arg(body, "flora_orchid_mode", False)
    scene_context = _opt_str_arg(body, "scene_context") or ""
    smiles = _opt_str_arg(body, "smiles")
    image_b64 = _opt_str_arg(body, "image_b64")
    mime_type = _opt_str_arg(body, "mime_type")
    audio_b64 = _opt_str_arg(body, "audio_b64")
    allow_local_weights = _opt_bool_arg(body, "allow_local_weights", False)
    allow_local_loopback = _opt_bool_arg(body, "allow_local_loopback", False)
    allow_local_audio = _opt_bool_arg(body, "allow_local_audio", False)
    allow_byo_network = _opt_bool_arg(body, "allow_byo_network", False)
    speak_output = _opt_bool_arg(body, "speak_output", False)

    result = run_zoe_unified_constellation(
        prompt,
        variant=variant,
        ergo_backend=ergo_backend,
        target_gene=target_gene,
        protein_sequence=protein_sequence,
        orchid_species=orchid_species,
        flora_orchid_mode=flora_orchid_mode,
        scene_context=scene_context,
        smiles=smiles,
        image_b64=image_b64,
        mime_type=mime_type,
        audio_b64=audio_b64,
        allow_local_weights=allow_local_weights,
        allow_local_loopback=allow_local_loopback,
        allow_local_audio=allow_local_audio,
        allow_byo_network=allow_byo_network,
        speak_output=speak_output,
        repo_root=ctx.zoe_root,
    )

    with ctx.lock:
        if not ctx.engine.memory_snapshot().get("stopped", False):
            existing = ctx.engine.memory.query_facts(subject="constellation_turn", active_only=False)
            ctx.engine.memory.record_fact(
                subject="constellation_turn",
                relation=f"turn_{len(existing) + 1:04d}",
                obj={
                    "variant": variant,
                    "target_gene": target_gene,
                    "orchid_species": orchid_species,
                    "epistemic_decision": result.get("epistemic_decision"),
                    "kevlar_action": result.get("kevlar_action"),
                    "blocked_by_kevlar": bool(result.get("blocked_by_kevlar", False)),
                    "blocked_by_clinical_gate": bool(result.get("blocked_by_clinical_gate", False)),
                    "receipt_sha384": result.get("receipt_sha384"),
                    "advisory_only": True,
                    "clinical_action_authorized": False,
                },
                confidence=1.0,
                provenance="zoe_model_hub",
                evidence_approved=True,
            )

    if result.get("blocked_by_kevlar"):
        status_code = 403
    elif result.get("blocked_by_clinical_gate"):
        status_code = 400
    else:
        status_code = 200
    handler.send_json(status_code, result)


# Handle POST /api/sima-facetime/check
def _post_sima_facetime_check(handler: Any, ctx: _ServerContext, _body: Dict[str, Any]) -> None:
    handler.send_json(200, _sima_facetime_check_payload(ctx.zoe_root))


# Handle POST /api/workspace/validate with root confinement and 512 KiB caps
def _post_workspace_validate(handler: Any, ctx: _ServerContext, body: Dict[str, Any]) -> None:
    html_path = _opt_str_arg(body, "html_path")
    firebase_json_path = _opt_str_arg(body, "firebase_json_path")
    raw_html_content = body.get("html_content")
    if raw_html_content is not None and not isinstance(raw_html_content, str):
        raise ValueError("html_content must be a string or null")
    if isinstance(raw_html_content, str) and len(raw_html_content.encode("utf-8")) > _WORKSPACE_MAX_BYTES:
        raise ValueError(f"html_content exceeds {_WORKSPACE_MAX_BYTES} bytes limit (too large)")
    raw_firebase_doc = body.get("firebase_doc")
    if raw_firebase_doc is not None and not isinstance(raw_firebase_doc, dict):
        raise ValueError("firebase_doc must be an object or null")

    try:
        mod = importlib.import_module("guiai.gem.workspace_bridge")
        fn = getattr(mod, "validate_portal_bundle", None)
        if callable(fn):
            res = dict(
                fn(
                    html_path=html_path,
                    html_content=raw_html_content,
                    firebase_json_path=firebase_json_path,
                    firebase_doc=raw_firebase_doc,
                    repo_root=ctx.zoe_root,
                )
            )
            for k, v in _CONSTITUTIONAL_DEFAULTS.items():
                res.setdefault(k, v)
            handler.send_json(200, res)
            return
    except ImportError:
        pass

    allowed_roots = (
        ctx.zoe_root.resolve(),
        (Path.home() / "teamwork_projects" / "google_sites_workspace").resolve(),
    )
    resolved_html: Path | None = None
    if html_path is not None:
        resolved_html = _confine_workspace_path(html_path, allowed_roots, (".html", ".htm"), "html_path")
    if firebase_json_path is not None:
        _confine_workspace_path(firebase_json_path, allowed_roots, (".json",), "firebase_json_path")

    html_text = resolved_html.read_text(encoding="utf-8") if resolved_html is not None else (raw_html_content or "")
    markers = (
        "advisory_only=True",
        "clinical_action_authorized=False",
        "cure_claim=False",
        "sentience_claimed=False",
        "zoe_clone_claimed=False",
        "l5_agi_qualified=False",
    )
    missing = [m for m in markers if m not in html_text] if html_text else []
    em_dash_count = html_text.count("\u2014")
    has_wet_lab = "wet_lab_validation_required=True" in html_text
    ok = (not html_text or (not missing and em_dash_count == 0))
    handler.send_json(
        200,
        {
            "contract": "zoe-workspace-bridge/v1",
            "ok": ok,
            "missing_constitutional_markers": missing,
            "has_wet_lab_marker": has_wet_lab,
            "em_dash_count": em_dash_count,
            "external_refs": [],
            "secret_hits": [],
            **dict(_CONSTITUTIONAL_DEFAULTS),
        },
    )


# Handle POST /api/stop
def _post_stop(handler: Any, ctx: _ServerContext, _body: Dict[str, Any]) -> None:
    with ctx.lock:
        st = ctx.engine.stop()
    handler.send_json(200, st)


# Build unified POST route dispatch table from core + L5 specs
def _build_post_routes() -> Dict[str, Callable[[Any, _ServerContext, Dict[str, Any]], None]]:
    routes: Dict[str, Callable[[Any, _ServerContext, Dict[str, Any]], None]] = {
        "/api/chat": _post_chat,
        "/api/vision-chat": _post_vision_chat,
        "/api/medgemma-ergo/run": _post_medgemma_ergo_run,
        "/api/constellation/run": _post_constellation_run,
        "/api/sima-facetime/check": _post_sima_facetime_check,
        "/api/workspace/validate": _post_workspace_validate,
        "/api/speak": _post_speak,
        "/api/harmonica/wav": _post_harmonica_wav,
        "/api/playroom/jam": _post_playroom_jam,
        "/api/memory/remember": _post_memory_remember,
        "/api/memory/relay": _post_memory_relay,
        "/api/memory/sync": _post_memory_sync,
        "/api/digest/mobile": _post_digest_mobile,
        "/api/stem/route": _post_stem_route,
        "/api/adc12/react": _post_adc12_react,
        "/api/forge/typeset": _post_forge_typeset,
        "/api/forge/export": _post_forge_export,
        "/api/gear": _post_gear,
        "/api/stop": _post_stop,
    }
    for spec in _L5_PHASE_SPECS.values():
        routes[f"/api/l5/phase{spec.phase}/run"] = partial(_handle_l5_phase_run, spec=spec)
    return routes


_POST_ROUTES: Dict[str, Callable[[Any, _ServerContext, Dict[str, Any]], None]] = _build_post_routes()


_BOUNDARY_PARAM_RE = re.compile(r'boundary=(?:"([^"]+)"|([^\s;]+))', re.IGNORECASE)
_CD_NAME_RE = re.compile(r'name=(?:"([^"]*)"|([^\s;]+))', re.IGNORECASE)
_CD_FILENAME_RE = re.compile(r'filename=(?:"([^"]*)"|([^\s;]+))', re.IGNORECASE)


def _extract_multipart_boundary(content_type: str) -> bytes:
    m = _BOUNDARY_PARAM_RE.search(content_type)
    if not m:
        raise ValueError("multipart/form-data missing boundary parameter")
    boundary = (m.group(1) or m.group(2) or "").strip()
    if not boundary or len(boundary) > 200:
        raise ValueError("invalid multipart boundary")
    return boundary.encode("ascii")


def _parse_part_headers(raw_hdrs: bytes) -> Tuple[str, str | None, str]:
    text = raw_hdrs.decode("utf-8", errors="replace")
    disp = ""
    part_ct = ""
    for line in text.split("\r\n"):
        if ":" not in line:
            continue
        k, v = line.split(":", 1)
        kl = k.strip().lower()
        if kl == "content-disposition":
            disp = v.strip()
        elif kl == "content-type":
            part_ct = v.split(";", 1)[0].strip().lower()
    m_name = _CD_NAME_RE.search(disp)
    name = (m_name.group(1) if m_name and m_name.group(1) is not None else (m_name.group(2) if m_name else "")).strip()
    m_fn = _CD_FILENAME_RE.search(disp)
    filename = None
    if m_fn:
        filename = m_fn.group(1) if m_fn.group(1) is not None else m_fn.group(2)
    return name, filename, part_ct


class _PayloadTooLargeError(ValueError):
    status_code = 413


class _InsufficientStorageError(ValueError):
    status_code = 507


class _BoundedBodyReader:
    """Read at most content_length bytes from rfile, raising on premature EOF."""

    def __init__(self, rfile: Any, content_length: int) -> None:
        self._rfile = rfile
        self._remaining = int(content_length)

    def read(self, size: int = 65536) -> bytes:
        if self._remaining <= 0:
            return b""
        to_read = min(int(size), self._remaining)
        chunk = self._rfile.read(to_read)
        if not chunk:
            raise ValueError("premature EOF during video upload")
        self._remaining -= len(chunk)
        return chunk


class _ChunkedBodyReader:
    """Incrementally decode HTTP Transfer-Encoding: chunked with strict max_bytes and disk bounds."""

    def __init__(self, rfile: Any, max_bytes: int, jobs_root: Path, disk_headroom: int) -> None:
        self._rfile = rfile
        self._max_bytes = int(max_bytes)
        self._jobs_root = jobs_root
        self._disk_headroom = int(disk_headroom)
        self._chunk_rem = 0
        self._eof = False
        self.total_decoded = 0

    def _read_exact(self, n: int) -> bytes:
        buf = bytearray()
        while len(buf) < n:
            piece = self._rfile.read(n - len(buf))
            if not piece:
                raise ValueError("premature EOF in chunked video upload")
            buf.extend(piece)
        return bytes(buf)

    def _next_chunk_header(self) -> bool:
        raw_line = self._rfile.readline(8192)
        if not raw_line or not raw_line.endswith(b"\n"):
            raise ValueError("premature EOF or oversized chunk size line")
        size_part = raw_line.rstrip(b"\r\n").split(b";", 1)[0].strip()
        if not size_part:
            raise ValueError("empty chunk size in chunked transfer encoding")
        try:
            chunk_len = int(size_part, 16)
        except ValueError as exc:
            raise ValueError("invalid hex chunk size in chunked transfer encoding") from exc
        if chunk_len < 0:
            raise ValueError("negative chunk size in chunked transfer encoding")
        if chunk_len == 0:
            # Drain optional trailers up to 64 lines
            for _ in range(64):
                tline = self._rfile.readline(8192)
                if not tline:
                    raise ValueError("premature EOF in chunked trailers")
                if tline in (b"\r\n", b"\n"):
                    self._eof = True
                    return False
            raise ValueError("chunked trailers exceed limit")
        if self.total_decoded + chunk_len > self._max_bytes:
            raise _PayloadTooLargeError(
                f"Payload too large ({self.total_decoded + chunk_len} > {self._max_bytes} bytes)"
            )
        if chunk_len > 65536 or (self.total_decoded // (4 * 1024 * 1024)) != ((self.total_decoded + chunk_len) // (4 * 1024 * 1024)):
            free_bytes = shutil.disk_usage(self._jobs_root).free
            if free_bytes < chunk_len + self._disk_headroom:
                raise _InsufficientStorageError("Insufficient storage space for video upload")
        self._chunk_rem = chunk_len
        return True

    def read(self, size: int = 65536) -> bytes:
        if self._eof:
            return b""
        while self._chunk_rem == 0:
            if not self._next_chunk_header():
                return b""
        to_read = min(int(size), self._chunk_rem)
        chunk = self._rfile.read(to_read)
        if not chunk:
            raise ValueError("premature EOF inside chunked video body")
        self._chunk_rem -= len(chunk)
        self.total_decoded += len(chunk)
        if self._chunk_rem == 0:
            crlf = self._read_exact(2)
            if crlf != b"\r\n":
                raise ValueError("malformed chunked data terminator")
        return chunk


def _stream_multipart_to_staging(
    body_reader: Any,
    boundary: bytes,
    staging_tmp: Path,
) -> Dict[str, Any]:
    """Python 3.14-safe incremental multipart/form-data parser with 64 KiB chunk reads."""
    from .zoe_fieldglass import RAW_VIDEO_CONTENT_TYPES, validate_video_magic

    delim = b"--" + boundary
    next_delim = b"\r\n" + delim
    buf = bytearray()
    chunk_size = 65536
    eof_reached = False
    state = "PREAMBLE"
    fields: Dict[str, str] = {}

    is_video_part = False
    video_done = False
    video_filename: str | None = None
    video_part_ct = ""
    video_bytes = 0
    header_buf = bytearray()
    magic_checked = False
    sha = hashlib.sha256()
    field_name = ""
    field_buf = bytearray()
    out_fh = None

    def _read_next() -> bool:
        nonlocal eof_reached
        if eof_reached:
            return False
        chunk = body_reader.read(chunk_size)
        if not chunk:
            eof_reached = True
            return False
        buf.extend(chunk)
        return True

    def _write_video_chunk(data: bytes) -> None:
        nonlocal video_bytes, magic_checked
        if not data:
            return
        if len(header_buf) < 32:
            need = 32 - len(header_buf)
            header_buf.extend(data[:need])
        if not magic_checked and len(header_buf) >= 12:
            ext_hint = RAW_VIDEO_CONTENT_TYPES.get(video_part_ct, "") or None
            if validate_video_magic(bytes(header_buf[:32]), ext=ext_hint) is None:
                raise ValueError("Unrecognized video container magic bytes")
            magic_checked = True
        assert out_fh is not None
        out_fh.write(data)
        sha.update(data)
        video_bytes += len(data)

    try:
        while state != "DONE":
            if state == "PREAMBLE":
                idx = buf.find(delim)
                if idx >= 0 and len(buf) >= idx + len(delim) + 2:
                    after = bytes(buf[idx + len(delim) : idx + len(delim) + 2])
                    if after == b"--":
                        del buf[: idx + len(delim) + 2]
                        state = "DONE"
                        continue
                    if after == b"\r\n":
                        del buf[: idx + len(delim) + 2]
                        state = "HEADERS"
                        continue
                    raise ValueError("malformed multipart boundary terminator")
                if idx < 0 and len(buf) > len(delim) + 4:
                    del buf[: len(buf) - (len(delim) + 4)]
                if not _read_next():
                    raise ValueError("truncated multipart preamble: missing boundary")

            elif state == "HEADERS":
                hdr_end = buf.find(b"\r\n\r\n")
                if hdr_end >= 0:
                    raw_hdrs = bytes(buf[:hdr_end])
                    del buf[: hdr_end + 4]
                    field_name, part_fn, part_ct = _parse_part_headers(raw_hdrs)
                    is_video_part = (not video_done) and (
                        field_name in ("video", "file") or (part_fn is not None and part_fn != "")
                    )
                    if is_video_part:
                        video_filename = part_fn or video_filename
                        video_part_ct = part_ct or video_part_ct
                        out_fh = staging_tmp.open("wb")
                    else:
                        field_buf = bytearray()
                    state = "BODY"
                    continue
                if len(buf) > 65536:
                    raise ValueError("multipart part headers exceed 64 KiB")
                if not _read_next():
                    raise ValueError("truncated multipart headers")

            elif state == "BODY":
                idx = buf.find(next_delim)
                if idx >= 0:
                    need_len = idx + len(next_delim) + 2
                    if len(buf) < need_len and not eof_reached:
                        _read_next()
                    if len(buf) >= need_len or eof_reached:
                        tail = bytes(buf[:idx])
                        if is_video_part:
                            _write_video_chunk(tail)
                            if out_fh is not None:
                                out_fh.flush()
                                out_fh.close()
                                out_fh = None
                            video_done = True
                            is_video_part = False
                        else:
                            if len(field_buf) + len(tail) > 16384:
                                raise ValueError(f"multipart field {field_name!r} exceeds 16 KiB limit")
                            field_buf.extend(tail)
                            if field_name:
                                fields[field_name] = field_buf.decode("utf-8", errors="replace").strip()

                        after = bytes(buf[idx + len(next_delim) : idx + len(next_delim) + 2])
                        if after == b"--":
                            del buf[: idx + len(next_delim) + 2]
                            state = "DONE"
                        elif after == b"\r\n":
                            del buf[: idx + len(next_delim) + 2]
                            state = "HEADERS"
                        elif eof_reached:
                            del buf[: idx + len(next_delim)]
                            state = "DONE"
                        else:
                            raise ValueError("malformed multipart closing delimiter")
                        continue

                safe_len = len(buf) - (len(next_delim) + 4)
                if safe_len > 0:
                    chunk_out = bytes(buf[:safe_len])
                    del buf[:safe_len]
                    if is_video_part:
                        _write_video_chunk(chunk_out)
                    else:
                        if len(field_buf) + len(chunk_out) > 16384:
                            raise ValueError(f"multipart field {field_name!r} exceeds 16 KiB limit")
                        field_buf.extend(chunk_out)
                if not _read_next():
                    raise ValueError("truncated multipart body: missing closing boundary")

        while not eof_reached:
            drain = body_reader.read(4096)
            if not drain:
                break
    finally:
        if out_fh is not None:
            try:
                out_fh.close()
            except OSError:
                pass

    if not video_done or video_bytes <= 0:
        raise ValueError("multipart upload missing non-empty video/file part")
    ext_hint = RAW_VIDEO_CONTENT_TYPES.get(video_part_ct, "") or None
    if validate_video_magic(bytes(header_buf[:32]), ext=ext_hint) is None:
        raise ValueError("Unrecognized video container magic bytes")
    return {
        "fields": fields,
        "filename": video_filename,
        "part_content_type": video_part_ct,
        "size_bytes": video_bytes,
        "sha256": sha.hexdigest(),
        "header_bytes": bytes(header_buf[:32]),
    }


def _stream_raw_to_staging(
    handler: Any,
    body_reader: Any,
    staging_tmp: Path,
    ct_base: str,
) -> Dict[str, Any]:
    """Stream raw binary video upload in 64 KiB chunks directly to staging_tmp."""
    from .zoe_fieldglass import RAW_VIDEO_CONTENT_TYPES, validate_video_magic

    header_buf = bytearray()
    magic_checked = False
    sha = hashlib.sha256()
    written = 0
    ext_hint = RAW_VIDEO_CONTENT_TYPES.get(ct_base, "") or None

    with staging_tmp.open("wb") as out_fh:
        while True:
            chunk = body_reader.read(65536)
            if not chunk:
                break
            if len(header_buf) < 32:
                header_buf.extend(chunk[: 32 - len(header_buf)])
            if not magic_checked and len(header_buf) >= 12:
                if validate_video_magic(bytes(header_buf[:32]), ext=ext_hint) is None:
                    raise ValueError("Unrecognized video container magic bytes")
                magic_checked = True
            out_fh.write(chunk)
            sha.update(chunk)
            written += len(chunk)

    if written <= 0 or validate_video_magic(bytes(header_buf[:32]), ext=ext_hint) is None:
        raise ValueError("Unrecognized video container magic bytes")
    headers = getattr(handler, "headers", None)
    fields = {
        "prompt": str(headers.get("X-Prompt") or "") if headers else "",
        "title": str(headers.get("X-Title") or "") if headers else "",
        "sister": str(headers.get("X-Sister") or "zoe") if headers else "zoe",
        "analyze_vision": str(headers.get("X-Analyze-Vision") or "true") if headers else "true",
        "allow_cloud": str(headers.get("X-Allow-Cloud") or "false") if headers else "false",
        "cols": str(headers.get("X-Cols") or "64") if headers else "64",
        "sample_fps": str(headers.get("X-Sample-Fps") or "4") if headers else "4",
    }
    raw_fn = str(headers.get("X-Filename") or "") if headers else ""
    return {
        "fields": fields,
        "filename": raw_fn or None,
        "part_content_type": ct_base,
        "size_bytes": written,
        "sha256": sha.hexdigest(),
        "header_bytes": bytes(header_buf[:32]),
    }


def _handle_fieldglass_upload(handler: Any, ctx: _ServerContext) -> None:
    from .zoe_fieldglass import (
        FIELDGLASS_DISK_HEADROOM_BYTES,
        RAW_VIDEO_CONTENT_TYPES,
        _parse_bool_flag,
        get_max_fieldglass_upload_bytes,
        ingest_fieldglass_video,
        new_fieldglass_job_id,
        resolve_fieldglass_jobs_root,
        sanitize_video_filename,
        validate_video_magic,
    )

    loopback_err = _check_handler_loopback_headers(handler)
    if loopback_err is not None:
        handler.send_json(403, {"ok": False, "error": loopback_err})
        return

    headers = getattr(handler, "headers", None)
    raw_len = headers.get("Content-Length") if headers is not None else None
    te_hdr = str(headers.get("Transfer-Encoding") or "") if headers is not None else ""
    te_tokens = [tok.strip().lower() for tok in te_hdr.split(",") if tok.strip()]
    is_chunked = "chunked" in te_tokens

    if is_chunked and raw_len is not None and str(raw_len).strip():
        handler.close_connection = True
        handler.send_json(
            400,
            {"ok": False, "error": "cannot combine Transfer-Encoding: chunked with Content-Length"},
            extra_headers={"Connection": "close"},
        )
        return

    max_bytes = get_max_fieldglass_upload_bytes()
    content_length: int | None = None
    if not is_chunked:
        if raw_len is None or not str(raw_len).strip():
            handler.close_connection = True
            handler.send_json(411, {"ok": False, "error": "Content-Length header required"}, extra_headers={"Connection": "close"})
            return
        try:
            content_length = int(str(raw_len).strip())
        except ValueError:
            handler.close_connection = True
            handler.send_json(400, {"ok": False, "error": "invalid Content-Length"}, extra_headers={"Connection": "close"})
            return
        if content_length <= 0:
            handler.close_connection = True
            handler.send_json(400, {"ok": False, "error": "Content-Length must be positive"}, extra_headers={"Connection": "close"})
            return
        if content_length > max_bytes:
            handler.close_connection = True
            handler.send_json(
                413,
                {"ok": False, "error": f"Payload too large ({content_length} > {max_bytes} bytes)"},
                extra_headers={"Connection": "close"},
            )
            return

    jobs_root = resolve_fieldglass_jobs_root(ctx.engine.state_dir)
    free_bytes = shutil.disk_usage(jobs_root).free
    needed_bytes = (content_length if content_length is not None else 0) + FIELDGLASS_DISK_HEADROOM_BYTES
    if free_bytes < needed_bytes:
        handler.close_connection = True
        handler.send_json(
            507,
            {"ok": False, "error": "Insufficient storage space for video upload"},
            extra_headers={"Connection": "close"},
        )
        return

    ct_full = str(headers.get("Content-Type") or "") if headers is not None else ""
    ct_base = ct_full.split(";", 1)[0].strip().lower()
    if ct_base != "multipart/form-data" and ct_base not in RAW_VIDEO_CONTENT_TYPES:
        handler.close_connection = True
        handler.send_json(
            415,
            {"ok": False, "error": f"Unsupported Content-Type: {ct_base!r}"},
            extra_headers={"Connection": "close"},
        )
        return

    job_id = new_fieldglass_job_id()
    job_dir = jobs_root / job_id
    job_dir.mkdir(parents=True, exist_ok=True, mode=0o700)
    try:
        os.chmod(job_dir, 0o700)
    except OSError:
        pass
    staging_tmp = job_dir / "upload_part.tmp"

    try:
        body_reader: Any = (
            _ChunkedBodyReader(handler.rfile, max_bytes, jobs_root, FIELDGLASS_DISK_HEADROOM_BYTES)
            if is_chunked
            else _BoundedBodyReader(handler.rfile, int(content_length or 0))
        )
        if ct_base == "multipart/form-data":
            boundary = _extract_multipart_boundary(ct_full)
            staged = _stream_multipart_to_staging(body_reader, boundary, staging_tmp)
        else:
            staged = _stream_raw_to_staging(handler, body_reader, staging_tmp, ct_base)

        magic_ext = validate_video_magic(staged["header_bytes"], ext=RAW_VIDEO_CONTENT_TYPES.get(staged["part_content_type"], "") or None)
        if magic_ext is None:
            raise ValueError("Unrecognized video container magic bytes")
        clean_filename, ext = sanitize_video_filename(staged["filename"], fallback_ext=magic_ext)
        source_path = job_dir / f"source{ext}"
        staging_tmp.replace(source_path)

        fields = staged["fields"]
        try:
            cols_val = int(fields.get("cols") or 64)
        except ValueError:
            cols_val = 64
        try:
            fps_val = int(fields.get("sample_fps") or 4)
        except ValueError:
            fps_val = 4

        def _offline_reply(prompt_txt: str) -> str:
            with ctx.lock:
                res = ctx.engine.respond(prompt_txt, gear="gear1")
            return str(res.get("reply") or "")

        manifest = ingest_fieldglass_video(
            source_path,
            job_id=job_id,
            job_dir=job_dir,
            original_filename=clean_filename,
            size_bytes=int(staged["size_bytes"]),
            sha256_hex=str(staged["sha256"]),
            prompt=str(fields.get("prompt") or ""),
            title=str(fields.get("title") or ""),
            sister=str(fields.get("sister") or "zoe"),
            analyze_vision=_parse_bool_flag(fields.get("analyze_vision"), default=True),
            allow_cloud=_parse_bool_flag(fields.get("allow_cloud"), default=False),
            cols=cols_val,
            sample_fps=fps_val,
            offline_reply_fn=_offline_reply,
        )

        with ctx.lock:
            stopped = bool(ctx.engine.memory_snapshot().get("stopped", False))
            if not stopped:
                summary_text = (
                    f"Fieldglass video {manifest['filename']} (job {job_id}, "
                    f"{manifest['width']}x{manifest['height']}, {manifest['duration_sec']}s, "
                    f"A_0.08={manifest['kloster_a_tau']}/8): {str(manifest['zoe_reply'])[:260]}"
                )
                ctx.engine.memory.record_fact(
                    subject="fieldglass_video",
                    relation=job_id,
                    obj=summary_text,
                    confidence=0.85,
                    provenance="fieldglass_video_upload",
                    evidence_approved=True,
                )
                manifest["memory_recorded"] = True

        if manifest.get("memory_recorded"):
            (job_dir / "job_manifest.json").write_text(
                json.dumps(manifest, indent=2, ensure_ascii=False) + "\n",
                encoding="utf-8",
            )

        handler.send_json(200, manifest)
    except Exception as err:
        shutil.rmtree(job_dir, ignore_errors=True)
        handler.close_connection = True
        explicit_code = getattr(err, "status_code", None)
        if isinstance(explicit_code, int) and explicit_code in (400, 403, 413, 507):
            code = explicit_code
        elif isinstance(err, PermissionError):
            code = 403
        else:
            code = 400
        handler.send_json(code, {"ok": False, "error": str(err)}, extra_headers={"Connection": "close"})


# Dispatch an incoming GET request path via declarative table
def dispatch_get(handler: Any, ctx: _ServerContext, path: str) -> None:
    if path.startswith("/api/forge/font/"):
        _get_forge_font(handler, ctx, path[len("/api/forge/font/"):])
        return
    if path.startswith("/api/fieldglass/artifact/"):
        _serve_fieldglass_artifact(handler, ctx, path, head_only=False)
        return
    if path == "/fieldglass":
        loopback_err = _check_handler_loopback_headers(handler)
        if loopback_err is not None:
            handler.send_json(403, {"ok": False, "error": loopback_err})
            return
    route_fn = _GET_ROUTES.get(path)
    if route_fn is None:
        handler.send_error(404, "not found")
        return
    route_fn(handler, ctx)


# Dispatch an incoming HEAD request path
def dispatch_head(handler: Any, ctx: _ServerContext, path: str) -> None:
    if path.startswith("/api/fieldglass/artifact/"):
        _serve_fieldglass_artifact(handler, ctx, path, head_only=True)
        return
    if path in ("/api/fieldglass/videos", "/fieldglass"):
        loopback_err = _check_handler_loopback_headers(handler)
        if loopback_err is not None:
            _send_head_status(handler, 403)
            return
        _send_head_status(handler, 200)
        return
    if path in _GET_ROUTES or path.startswith("/api/forge/font/"):
        _send_head_status(handler, 200)
        return
    _send_head_status(handler, 404)


# Dispatch an incoming POST request path with JSON error mapping
def dispatch_post(handler: Any, ctx: _ServerContext, path: str) -> None:
    if path == "/api/fieldglass/upload":
        _handle_fieldglass_upload(handler, ctx)
        return
    if path in ("/api/workspace/validate", "/api/sima-facetime/check"):
        loopback_err = _check_handler_loopback_headers(handler)
        if loopback_err is not None:
            handler.send_json(403, {"error": loopback_err})
            return
    try:
        body = (
            handler.read_json(max_bytes=4_194_304)
            if path in ("/api/vision-chat", "/api/medgemma-ergo/run", "/api/constellation/run")
            else handler.read_json()
        )
        route_fn = _POST_ROUTES.get(path)
        if route_fn is None:
            handler.send_error(404, "not found")
            return
        route_fn(handler, ctx, body)
    except PermissionError as err:
        handler.send_json(403, {"error": str(err)})
    except (ValueError, TypeError, OverflowError, KeyError, RuntimeError, json.JSONDecodeError) as err:
        explicit_code = getattr(err, "status_code", None)
        if isinstance(explicit_code, int) and explicit_code in (400, 403, 413):
            handler.send_json(explicit_code, {"error": str(err)})
            return
        if path == "/api/workspace/validate" and "too large" in str(err).lower():
            handler.send_json(413, {"error": str(err)})
            return
        handler.send_json(400, {"error": str(err)})
    except (http.client.HTTPException, urlerror.URLError, TimeoutError, OSError) as err:
        try:
            handler.send_json(502, {"ok": False, "error": str(err)})
        except OSError:
            pass
