"""Static authoritative catalogs for Zoe Singularity.

Defines the canonical 9-Sister flat-topped hexagonal Honeycomb grid, 11 room
color palettes, 6 Honeycomb rooms, 6 R1 ecosystem workstreams, 10 GitHub Pages
repositories, 4 Artline HTML studios, and R2 protected paths.
"""

from __future__ import annotations

import sys
from typing import Any

from .constitution import PROTECTED_PATHS

sys.dont_write_bytecode = True


def _sister_entry(
    *,
    slot: int,
    signet: str,
    q: int,
    r: int,
    role: str,
    contract_summary: str,
    domain_module: str,
    model_id: str,
    accent_hex: str,
    accent_rgb: tuple[int, int, int],
    face: str,
    primary_commands: tuple[str, ...],
    keywords: tuple[str, ...],
) -> dict[str, Any]:
    return {
        "slot": slot,
        "signet": signet,
        "q": q,
        "r": r,
        "coords": [q, r],
        "role": role,
        "contract_summary": contract_summary,
        "domain": domain_module,
        "domain_module": domain_module,
        "model_id": model_id,
        "hex": accent_hex,
        "accent_hex": accent_hex,
        "accent_rgb": accent_rgb,
        "face": face,
        "commands": primary_commands,
        "primary_commands": primary_commands,
        "keywords": keywords,
    }


SISTERS: dict[str, dict[str, Any]] = {
    "zoe": _sister_entry(
        slot=1,
        signet="ruby",
        q=0,
        r=0,
        role="Lead Companion & Pediatric Neuro-Oncology Coordinator",
        contract_summary="Central Coordinator & Constitutional Lead",
        domain_module="PROJECT_MANAGEMENT",
        model_id="zoe-ruby-core",
        accent_hex="#f35670",
        accent_rgb=(243, 86, 112),
        face="ᵔᵕᵔ",
        primary_commands=("/mission", "/hud", "/med", "/drawer"),
        keywords=(
            "zoe", "ruby", "mission", "pediatric", "glioma", "dmg", "h3k27m", "gbm",
            "cancer", "emt", "trauma", "kids", "accessibility", "ears", "nose", "drawer",
        ),
    ),
    "gemma": _sister_entry(
        slot=2,
        signet="gem3",
        q=0,
        r=-1,
        role="Digital Research GEM 3.0 & Artline 2.0 Vector Draftsperson",
        contract_summary="Digital Research GEM 3.0 & Artline 2.0 Vector Draftsperson",
        domain_module="PRODUCT_DESIGN_AND_PLANNING",
        model_id="gemma-artline-vdi",
        accent_hex="#f01a2a",
        accent_rgb=(240, 26, 42),
        face="◈◡◈",
        primary_commands=("/artline", "/font", "/emblem rsc"),
        keywords=(
            "gemma", "gem3", "artline", "vector", "svg", "gem", "vdi", "autotrace",
            "blend", "symmetry", "schematic", "blueprint", "font", "icon", "draw",
        ),
    ),
    "tosi": _sister_entry(
        slot=3,
        signet="atari",
        q=1,
        r=-1,
        role="Bare-Metal UEFI OS, Hardware Safety & Fire-Rescue Systems",
        contract_summary="Atari ST TOS GEM & 68000 Desktop Architect",
        domain_module="PROJECT_MANAGEMENT",
        model_id="tosi-hardware-os",
        accent_hex="#00a859",
        accent_rgb=(0, 168, 89),
        face="▸◡◂",
        primary_commands=("/os", "/os hw", "/os launch", "/uma"),
        keywords=(
            "tosi", "atari", "os", "uefi", "boot", "kvm", "kernel", "hardware",
            "firmware", "driver", "fire", "firefighter", "wildland", "helmet", "usb", "beowulf",
        ),
    ),
    "mono": _sister_entry(
        slot=4,
        signet="sm124",
        q=2,
        r=-1,
        role="1-Bit High-Contrast Formal Verifier & SAR Advisory Auditor",
        contract_summary="1-Bit High-Contrast Formal Verifier & SAR Advisory Auditor",
        domain_module="POSTPRODUCTION_MANAGEMENT",
        model_id="mono-1bit-verifier",
        accent_hex="#e2e8f0",
        accent_rgb=(226, 232, 240),
        face="■_■",
        primary_commands=("/uma audit", "/uma health", "/memory", "/os verify"),
        keywords=(
            "mono", "sm124", "verify", "audit", "sha256", "privacy", "security", "safety",
            "sar", "rescue", "hiker", "drone", "helicopter", "strobe", "mavlink", "check", "lock",
        ),
    ),
    "tetra": _sister_entry(
        slot=5,
        signet="tetris",
        q=1,
        r=0,
        role="3D MNI152 Biomechanics, Spatial Lattice & ZO3 Cluster Scheduler",
        contract_summary="Spatial Packing, Optimization & Puzzle Geometry Engine",
        domain_module="PRODUCT_DESIGN_AND_PLANNING",
        model_id="tetra-spatial-packing",
        accent_hex="#36e0f4",
        accent_rgb=(54, 224, 244),
        face="▣◡▣",
        primary_commands=("/biomech", "/neuromap", "/uma zo3"),
        keywords=(
            "tetra", "tetris", "biomech", "mni152", "3d", "spatial", "mesh", "lattice",
            "packing", "pentacube", "zo3", "cluster", "cern", "ibm", "supercomputer", "compliance",
        ),
    ),
    "eliza": _sister_entry(
        slot=6,
        signet="dos",
        q=0,
        r=1,
        role="Ultra-Light Offline Gear-1 Cognitive Stem & Safe-Mode Companion",
        contract_summary="Ultra-Light Offline Gear-1 Cognitive Stem & Safe-Mode Companion",
        domain_module="HUMAN_MODEL",
        model_id="eliza-gear1-offline",
        accent_hex="#48ff84",
        accent_rgb=(72, 255, 132),
        face=">_<",
        primary_commands=("/brain offline", "/cache", "/library"),
        keywords=(
            "eliza", "dos", "offline", "gear1", "safe", "fallback", "serial", "pi",
            "raspberry", "low-power", "minimal", "headless", "battery", "cache", "crt",
        ),
    ),
    "sage": _sister_entry(
        slot=7,
        signet="hat",
        q=-1,
        r=1,
        role="Exact Symbolic Mathematics, Kloster A_tau(p) & Multi-Lab Synthesis",
        contract_summary="Epistemic Governance, Proof Audit & Theorem 15 Arbitrator",
        domain_module="DESIGN_PARAMETERS",
        model_id="sage-math-council",
        accent_hex="#f8cc30",
        accent_rgb=(248, 204, 48),
        face="✧◡✧",
        primary_commands=("/math", "/med", "/research", "/arxiv", "/pubmed"),
        keywords=(
            "sage", "hat", "math", "sympy", "proof", "theorem", "kloster", "council",
            "pubmed", "arxiv", "paper", "research", "equation", "solve", "integrate", "diff",
        ),
    ),
    "flora": _sister_entry(
        slot=8,
        signet="sprout",
        q=-2,
        r=1,
        role="Botanical Neuro-Oncology & Marine / Jellyfish Biology Specialist",
        contract_summary="Field Ecology, Botanical Systems & Local Sensor Modeling",
        domain_module="MATERIAL_DESIGN",
        model_id="flora-bio-optics",
        accent_hex="#76eea5",
        accent_rgb=(118, 238, 165),
        face="✿◡✿",
        primary_commands=("/onco", "/onco atlas", "/neuromap", "/library"),
        keywords=(
            "flora", "sprout", "botanical", "plant", "jellyfish", "cnidarian", "stowers",
            "horkan", "nematostella", "gfp", "medusa", "onco", "compound", "pubchem", "bbb", "bio",
        ),
    ),
    "lumen": _sister_entry(
        slot=9,
        signet="prism",
        q=-1,
        r=0,
        role="Spectral Wavelength Optics, 'No Deception' Ring & 5-Band Voice EQ",
        contract_summary="Optical Rendering, Color Theory & Visual Telemetry",
        domain_module="POSTPRODUCTION_MANAGEMENT",
        model_id="lumen-spectral-voice",
        accent_hex="#d946ef",
        accent_rgb=(217, 70, 239),
        face="✦◡✦",
        primary_commands=("/voice", "/eq", "/fx", "/ch", "/hud"),
        keywords=(
            "lumen", "prism", "spectral", "wavelength", "light", "optics", "ring",
            "deception", "shutter", "thermal", "lwir", "amber", "voice", "eq", "audio", "phone", "portrait",
        ),
    ),
}

COLORS: dict[str, dict[str, str]] = {
    "pink": {
        "swatch": "💗",
        "titlebar_bg": "#9D174D",
        "titlebar_fg": "#FFF1F2",
        "bg": "#1A0D14",
        "fg": "#FCE7F3",
        "accent": "#F472B6",
    },
    "crimson": {
        "swatch": "🟥",
        "titlebar_bg": "#881337",
        "titlebar_fg": "#FFF1F2",
        "bg": "#160B10",
        "fg": "#FFE4E6",
        "accent": "#FB7185",
    },
    "blue": {
        "swatch": "🟦",
        "titlebar_bg": "#1E3A8A",
        "titlebar_fg": "#EFF6FF",
        "bg": "#0B1220",
        "fg": "#DBEAFE",
        "accent": "#60A5FA",
    },
    "purple": {
        "swatch": "🟪",
        "titlebar_bg": "#581C87",
        "titlebar_fg": "#FAF5FF",
        "bg": "#140B1E",
        "fg": "#F3E8FF",
        "accent": "#C084FC",
    },
    "green": {
        "swatch": "🟩",
        "titlebar_bg": "#065F46",
        "titlebar_fg": "#ECFDF5",
        "bg": "#091712",
        "fg": "#D1FAE5",
        "accent": "#34D399",
    },
    "gold": {
        "swatch": "🟨",
        "titlebar_bg": "#854D0E",
        "titlebar_fg": "#FEFCE8",
        "bg": "#181308",
        "fg": "#FEF9C3",
        "accent": "#FACC15",
    },
    "amber": {
        "swatch": "🍯",
        "titlebar_bg": "#92400E",
        "titlebar_fg": "#FFFBEB",
        "bg": "#1A1205",
        "fg": "#FEF3C7",
        "accent": "#F59E0B",
    },
    "teal": {
        "swatch": "🩵",
        "titlebar_bg": "#115E59",
        "titlebar_fg": "#F0FDFA",
        "bg": "#091717",
        "fg": "#CCFBF1",
        "accent": "#2DD4BF",
    },
    "orange": {
        "swatch": "🟧",
        "titlebar_bg": "#9A3412",
        "titlebar_fg": "#FFF7ED",
        "bg": "#1A0F0A",
        "fg": "#FFEDD5",
        "accent": "#FB923C",
    },
    "ember": {
        "swatch": "🔥",
        "titlebar_bg": "#7C2D12",
        "titlebar_fg": "#FEF2F2",
        "bg": "#1C0B07",
        "fg": "#FEE2E2",
        "accent": "#F97316",
    },
    "midnight": {
        "swatch": "⬛",
        "titlebar_bg": "#1E293B",
        "titlebar_fg": "#F8FAFC",
        "bg": "#0B1220",
        "fg": "#E2E8F0",
        "accent": "#94A3B8",
    },
}

ROOMS_CATALOG: dict[str, dict[str, Any]] = {
    "master-hq": {
        "key": "master-hq",
        "conversation_id": "6f854586-c35f-469a-b775-7050a18867b5",
        "title": "ZOE UNIFIED HQ — ALL 6 ROOMS",
        "color": "crimson",
        "emoji": "🌺",
        "sister": "zoe",
        "mood": "roundtable",
        "sound": "complete",
        "font_size": 12,
        "workspace": "/media/cowboy/research/zoe-monorepo",
        "summary": (
            "Master GEMZ & Zoe HQ — Hexagonal 9-Sister EDDBMS, Botanical Chronicle, "
            "Clean-Room Presentation Team & 6 Anthology Volumes, Curiosity Spark."
        ),
    },
    "fieldglass": {
        "key": "fieldglass",
        "conversation_id": "7e60c9b7-be5c-4e59-82af-8d6617c005da",
        "title": "FIELDGLASS",
        "color": "pink",
        "emoji": "🌸",
        "sister": "flora",
        "mood": "garden-bench",
        "sound": "bell",
        "font_size": 12,
        "workspace": "/home/cowboy/fieldglass",
        "summary": (
            "Fieldglass phone-to-telemetry & botanical specimen instrument "
            "(Flowers for Zoe Fig. 30 + Birds on a Wire / Fig. 57) live on GitHub Pages."
        ),
    },
    "nsa-crypto": {
        "key": "nsa-crypto",
        "conversation_id": "db7253a0-be67-4b37-9657-d0490f0a4425",
        "title": "NSA CRYPTOGRAPHIC WORK",
        "color": "green",
        "emoji": "🔐",
        "sister": "mono",
        "mood": "vault",
        "sound": "camera-shutter",
        "font_size": 12,
        "workspace": "/home/cowboy/medical_research/real_tools/neuro_suite",
        "summary": (
            "Cryptographic analysis, Zoe-GEM OS v2 & GEOS64 Hardening (Track A), "
            "and neuro_suite PyQt6 Desktop Workbench (Track B)."
        ),
    },
    "talking-zoe": {
        "key": "talking-zoe",
        "conversation_id": "859d6392-ccc8-41e1-933e-b66913869783",
        "title": "TALKING WITH ZOE",
        "color": "purple",
        "emoji": "✨",
        "sister": "eliza",
        "mood": "dinner-table",
        "sound": "complete",
        "font_size": 12,
        "workspace": "/home/cowboy",
        "summary": "Conversational dialogue, offline Gear-1/Gear-2 stems, and local ideas with Zoe.",
    },
    "zoe-os": {
        "key": "zoe-os",
        "conversation_id": "522b309b-6520-406d-b780-7d80bcf65310",
        "title": "ZOE OS INTEGRATION",
        "color": "blue",
        "emoji": "⚙️",
        "sister": "tosi",
        "mood": "forge",
        "sound": "dialog-information",
        "font_size": 12,
        "workspace": "/home/cowboy/zoe_frontier_os",
        "summary": "Zoe OS integration, hardware safety, and system plumbing.",
    },
    "zoe-voice": {
        "key": "zoe-voice",
        "conversation_id": "c9b51590-f826-4349-9712-953e3d9530c8",
        "title": "ZOE VOICE & AUDIO",
        "color": "gold",
        "emoji": "🎙️",
        "sister": "lumen",
        "mood": "studio",
        "sound": "bell",
        "font_size": 12,
        "workspace": "/home/cowboy/zoe-voice",
        "summary": "Zoe voice synthesis, Kokoro-82M, Whisper base.en, and 24/7 acoustic pipelines.",
    },
}

WORKSTREAMS_CATALOG: list[dict[str, Any]] = [
    {
        "id": "ws1-monorepo",
        "name": "Zoe-GEM Monorepo Hub",
        "title": "Monorepo Hub (34 Units / 19 Decks / EDDBMS)",
        "sister": "zoe",
        "room": "master-hq",
        "primary_paths": [
            "/media/cowboy/research/zoe-monorepo",
            "/media/cowboy/research/zoe-monorepo/config/zoe-os-unification.json",
            "/media/cowboy/research/zoe-monorepo/research/presentations/catalog.json",
        ],
        "ports": [8765, 8768],
        "systemd_units": [],
        "description": (
            "Read-only hub for Zoe-GEM OS (34 units / 42 components), 9-Sister "
            "Hexagonal EDDBMS, Presentation Team (19 decks / 178 slides), Zoe-ELIZA (:8765), "
            "and Zoe & Clara Dual-Peer (:8768)."
        ),
        "tracks": ["Zoe-GEM OS Unification", "Presentation Ledger", "Teamwork Unification"],
    },
    {
        "id": "ws2-voice-247",
        "name": "Voice, Acoustic Bridge & 24/7 Stack",
        "title": "24/7 Voice Stack & Acoustic Bridge",
        "sister": "lumen",
        "room": "zoe-voice",
        "primary_paths": [
            "/home/cowboy/zoe-voice",
            "/home/cowboy/zoe-acoustic-bridge",
            "/home/cowboy/zoe-ears-mouth-sign",
        ],
        "ports": [8080, 8765, 8766, 8767, 8768, 8774],
        "systemd_units": ["zoe-247-stack.service", "zoe-wake-word.service"],
        "description": (
            "24/7 systemd stack (zoe-247-stack.service + zoe-wake-word.service), "
            "Zoe Ears + Mouth + Sign Language desktop app, Kokoro-82M, C99 zoe-body, "
            "Whisper base.en, and local Qwen LLM (:8080)."
        ),
        "tracks": ["zoe-247-stack.service", "zoe-wake-word.service", "Zoe Ears + Mouth + Sign"],
    },
    {
        "id": "ws3-frontier-pages",
        "name": "Frontier OS & 10 GitHub Pages",
        "title": "Zoe Frontier OS & 10 Live GitHub Pages",
        "sister": "flora",
        "room": "fieldglass",
        "primary_paths": [
            "/home/cowboy/zoe_frontier_os",
            "/home/cowboy/zoe-frontier-os",
            "/home/cowboy/zoe-frontier",
        ],
        "ports": [8780],
        "systemd_units": [],
        "description": (
            "Zoe Frontier OS (:8780) across /home/cowboy/zoe_frontier_os and "
            "/home/cowboy/zoe-frontier-os plus all 10 Nicholas-Michael-Kloster "
            "GitHub Pages repositories."
        ),
        "tracks": ["zoe_frontier_os", "zoe-frontier-os", "10 GitHub Pages"],
    },
    {
        "id": "ws4-rome-phone-artline",
        "name": "Browser Rome, Pixel 7 /phone & Artline",
        "title": "Browser Rome (:8774), Pixel 7 /phone & Artline Studios",
        "sister": "gemma",
        "room": "talking-zoe",
        "primary_paths": [
            "/home/cowboy/zoe_gem_desktop.py",
            "/home/cowboy/zoe-phone",
            "/home/cowboy/Zoe-Artline-Studio.html",
        ],
        "ports": [8774],
        "systemd_units": [],
        "description": (
            "Browser Rome desktop relay (:8774), Pixel 7 /phone ADB USB relay, "
            "and 4 local Zoe-Artline-*.html interactive studios."
        ),
        "tracks": ["Browser Rome :8774", "Pixel 7 /phone ADB", "4 Artline HTML Studios"],
    },
    {
        "id": "ws5-honeycomb",
        "name": "Honeycomb 9-Sister Registry & Roundtable",
        "title": "Honeycomb 9-Sister Hex Grid & Roundtable",
        "sister": "zoe",
        "room": "master-hq",
        "primary_paths": [
            "/home/cowboy/.gemini/config/plugins/honeycomb-rooms/scripts/honeycomb.py",
            "/home/cowboy/.gemini/config/honeycomb_rooms.json",
            "/home/cowboy/.gemini/config/honeycomb_roundtables/unified-one-hq.md",
        ],
        "ports": [],
        "systemd_units": [],
        "description": (
            "Honeycomb 9-Sister flat-topped hexagonal grid, 6 isolated room petals, "
            "and unified-one-hq Roundtable consensus brief."
        ),
        "tracks": ["9-Sister Hex Topology", "6 Room Petals", "unified-one-hq Roundtable"],
    },
    {
        "id": "ws6-nsa-crypto",
        "name": "nsa-crypto (db7253a0) Track A & Track B",
        "title": "nsa-crypto Track A (OS v2/GEOS64) & Track B (neuro_suite)",
        "sister": "mono",
        "room": "nsa-crypto",
        "primary_paths": [
            "/home/cowboy/.gemini/antigravity-cli/brain/db7253a0-be67-4b37-9657-d0490f0a4425",
            "/home/cowboy/medical_research/real_tools/neuro_suite",
        ],
        "ports": [],
        "systemd_units": [],
        "description": (
            "Read-only status for active nsa-crypto (db7253a0) background workstreams: "
            "Track A (Zoe-GEM OS v2 & GEOS64 Hardening) and Track B (neuro_suite PyQt6 Workbench)."
        ),
        "tracks": [
            "Track A: Zoe-GEM OS v2 & GEOS64 Hardening",
            "Track B: neuro_suite PyQt6 Desktop Workbench",
        ],
    },
]

_PAGES_BASE_URL = "https://nicholas-michael-kloster.github.io"
_REPOS_BASE_URL = "https://github.com/Nicholas-Michael-Kloster"

GITHUB_PAGES_REPOS: list[dict[str, Any]] = [
    {
        "slug": "fieldglass",
        "title": "Fieldglass Botanical Specimen & Telemetry",
        "local_path": "/home/cowboy/fieldglass",
        "entry_html": "docs/index.html",
        "primary_entry": "/home/cowboy/fieldglass/docs/index.html",
        "pages_url": f"{_PAGES_BASE_URL}/fieldglass/",
        "repo_url": f"{_REPOS_BASE_URL}/fieldglass",
        "sister": "flora",
    },
    {
        "slug": "zoe-frontier-os",
        "title": "Zoe Frontier OS",
        "local_path": "/home/cowboy/zoe-frontier-os",
        "entry_html": "index.html",
        "primary_entry": "/home/cowboy/zoe-frontier-os/index.html",
        "pages_url": f"{_PAGES_BASE_URL}/zoe-frontier-os/",
        "repo_url": f"{_REPOS_BASE_URL}/zoe-frontier-os",
        "sister": "tosi",
    },
    {
        "slug": "zoe-frontier-cinema",
        "title": "Zoe Frontier Cinema",
        "local_path": "/home/cowboy/zoe-frontier-cinema",
        "entry_html": "index.html",
        "primary_entry": "/home/cowboy/zoe-frontier-cinema/index.html",
        "pages_url": f"{_PAGES_BASE_URL}/zoe-frontier-cinema/",
        "repo_url": f"{_REPOS_BASE_URL}/zoe-frontier-cinema",
        "sister": "lumen",
    },
    {
        "slug": "zoe-gentle-stride",
        "title": "Zoe Gentle Stride",
        "local_path": "/home/cowboy/zoe-gentle-stride",
        "entry_html": "index.html",
        "primary_entry": "/home/cowboy/zoe-gentle-stride/index.html",
        "pages_url": f"{_PAGES_BASE_URL}/zoe-gentle-stride/",
        "repo_url": f"{_REPOS_BASE_URL}/zoe-gentle-stride",
        "sister": "tetra",
    },
    {
        "slug": "zoe-gentle-arm",
        "title": "Zoe Gentle Arm",
        "local_path": "/home/cowboy/zoe-gentle-arm",
        "entry_html": "index.html",
        "primary_entry": "/home/cowboy/zoe-gentle-arm/index.html",
        "pages_url": f"{_PAGES_BASE_URL}/zoe-gentle-arm/",
        "repo_url": f"{_REPOS_BASE_URL}/zoe-gentle-arm",
        "sister": "tetra",
    },
    {
        "slug": "zoe-jewelry-case",
        "title": "Zoe Jewelry Case",
        "local_path": "/home/cowboy/zoe-jewelry-case",
        "entry_html": "index.html",
        "primary_entry": "/home/cowboy/zoe-jewelry-case/index.html",
        "pages_url": f"{_PAGES_BASE_URL}/zoe-jewelry-case/",
        "repo_url": f"{_REPOS_BASE_URL}/zoe-jewelry-case",
        "sister": "gemma",
    },
    {
        "slug": "zoe-acoustic-bridge",
        "title": "Zoe Acoustic Bridge",
        "local_path": "/home/cowboy/zoe-acoustic-bridge",
        "entry_html": "index.html",
        "primary_entry": "/home/cowboy/zoe-acoustic-bridge/index.html",
        "pages_url": f"{_PAGES_BASE_URL}/zoe-acoustic-bridge/",
        "repo_url": f"{_REPOS_BASE_URL}/zoe-acoustic-bridge",
        "sister": "lumen",
    },
    {
        "slug": "zoe-binocular-eye",
        "title": "Zoe Binocular Eye",
        "local_path": "/home/cowboy/zoe-binocular-eye",
        "entry_html": "index.html",
        "primary_entry": "/home/cowboy/zoe-binocular-eye/index.html",
        "pages_url": f"{_PAGES_BASE_URL}/zoe-binocular-eye/",
        "repo_url": f"{_REPOS_BASE_URL}/zoe-binocular-eye",
        "sister": "lumen",
    },
    {
        "slug": "zoe-smart-textiles",
        "title": "Zoe Smart Textiles",
        "local_path": "/home/cowboy/zoe-smart-textiles",
        "entry_html": "index.html",
        "primary_entry": "/home/cowboy/zoe-smart-textiles/index.html",
        "pages_url": f"{_PAGES_BASE_URL}/zoe-smart-textiles/",
        "repo_url": f"{_REPOS_BASE_URL}/zoe-smart-textiles",
        "sister": "flora",
    },
    {
        "slug": "zoe-creative-6pack",
        "title": "Zoe Creative 6-Pack",
        "local_path": "/home/cowboy/zoe-creative-6pack",
        "entry_html": "index.html",
        "primary_entry": "/home/cowboy/zoe-creative-6pack/index.html",
        "pages_url": f"{_PAGES_BASE_URL}/zoe-creative-6pack/",
        "repo_url": f"{_REPOS_BASE_URL}/zoe-creative-6pack",
        "sister": "gemma",
    },
]

ARTLINE_STUDIOS: list[dict[str, Any]] = [
    {
        "slug": "duodecimal-catalog",
        "title": "Artline Duodecimal Classification (ADC-12)",
        "local_path": "/home/cowboy/Zoe-Artline-Duodecimal-Catalog.html",
        "sister": "gemma",
    },
    {
        "slug": "forge",
        "title": "Zoe Artline Forge",
        "local_path": "/home/cowboy/Zoe-Artline-Forge.html",
        "sister": "gemma",
    },
    {
        "slug": "physics-room",
        "title": "Zoe Artline Optional-Physics Room",
        "local_path": "/home/cowboy/Zoe-Artline-Physics-Room.html",
        "sister": "gemma",
    },
    {
        "slug": "studio",
        "title": "Zoe Artline 2.0 Brainstorm Studio",
        "local_path": "/home/cowboy/Zoe-Artline-Studio.html",
        "sister": "gemma",
    },
]

__all__ = [
    "ARTLINE_STUDIOS",
    "COLORS",
    "GITHUB_PAGES_REPOS",
    "PROTECTED_PATHS",
    "ROOMS_CATALOG",
    "SISTERS",
    "WORKSTREAMS_CATALOG",
]
