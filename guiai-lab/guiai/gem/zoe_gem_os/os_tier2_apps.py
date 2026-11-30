"""Wave 2+ Tier-2 Standalone GEM Applications folded into Zoe-GEM OS (`*.APP`).

Implements 6 deterministic, offline, zero-egress Tier-2 applications:
  1. SAFE.APP     (eliza) - SafeConvert + Helen's Ideas safety, converter, checklist & BLE beacon spec
  2. INSTRUM.APP  (lumen) - 8 generative physics/harmonic audio-visual instruments & synthesizer
  3. NITRIDE.APP  (tosi)  - 3D wireframe flight horizon + 6D behavioral OKLab color EQ engine
  4. REBOOK.APP   (sage)  - Vendor-agnostic reverse-engineering & binary-literacy curriculum navigator
  5. ALGOGUID.APP (tetra) - Interactive complexity & classic algorithm field-guide reference engine
  6. CNIDARIA.APP (flora) - Cnidarian apoptosis vs. regeneration gene-family motif survey
"""

from __future__ import annotations

import hashlib
import hmac
import math
import struct
from typing import Any

CONTRACT = "zoe-gem-os-tier2-apps/v1"

TIER2_CONSTITUTIONAL_FLAGS: dict[str, Any] = {
    "sentience_claimed": False,
    "l5_agi_qualified": False,
    "clinical_action_authorized": False,
    "flight_control_authorized": False,
    "cure_claim": False,
    "auto_flash_allowed": False,
    "loopback_only": True,
    "external_actions": 0,
    "tokens_used": 0,
}

# ---------------------------------------------------------------------------
# 1. SAFE.APP - SafeConvert + Helen's Ideas (Sister eliza)
# ---------------------------------------------------------------------------

_TRIGGER_TOKENS: frozenset[str] = frozenset({
    "911", "991", "919", "199", "119", "191", "999", "111",
    "9.11", "91.1", "0.911", "1.19", "9.99",
})

_UNIT_FACTORS: dict[tuple[str, str], float] = {
    ("km", "mi"): 0.6213711922,
    ("mi", "km"): 1.609344,
    ("m", "ft"): 3.280839895,
    ("ft", "m"): 0.3048,
    ("kg", "lb"): 2.2046226218,
    ("lb", "kg"): 0.45359237,
    ("l", "gal"): 0.2641720524,
    ("gal", "l"): 3.785411784,
}

REGIONAL_HELPLINES: dict[str, dict[str, Any]] = {
    "US": {
        "emergency_number": "911",
        "crisis_lifeline": "988",
        "domestic_violence": "1-800-799-7233 (NDVH)",
        "sexual_assault": "1-800-656-4673 (RAINN)",
        "child_helpline": "1-800-422-4453 (Childhelp)",
        "school_support_note": "School counselor, school nurse, or trusted teacher.",
        "legal_context_note": "State-level civil protection orders and hospital SANE forensic exams available without immediate police filing requirement under VAWA.",
    },
    "EU": {
        "emergency_number": "112",
        "crisis_lifeline": "116 123",
        "domestic_violence": "116 006 (EU Victim Support)",
        "sexual_assault": "116 006 / national forensic referral center",
        "child_helpline": "116 111 (EU Child Helpline)",
        "school_support_note": "Trusted teacher, pastoral/welfare lead, or municipal youth welfare service (school setups vary across EU member states).",
        "legal_context_note": "EU Victims' Rights Directive guarantees free victim support, translation, and protection measures across member states.",
    },
    "UK": {
        "emergency_number": "999",
        "secondary_urgent": "111 (NHS non-emergency medical)",
        "silent_solution": "Dial 999 then press 55 when prompted if unable to speak",
        "domestic_violence": "0808 2000 247 (National DA Helpline)",
        "sexual_assault": "0808 500 2222 (24/7 Rape Crisis) / local SARC",
        "child_helpline": "0800 1111 (Childline)",
        "school_support_note": "Every UK school has a Designated Safeguarding Lead (DSL) trained to help safely.",
        "legal_context_note": "Sexual Assault Referral Centres (SARCs) can store forensic samples while you decide whether to report to police.",
    },
    "AU": {
        "emergency_number": "000",
        "crisis_lifeline": "13 11 14 (Lifeline)",
        "domestic_violence": "1800 737 732 (1800RESPECT)",
        "sexual_assault": "1800 737 732 (1800RESPECT)",
        "child_helpline": "1800 55 1800 (Kids Helpline)",
        "school_support_note": "School wellbeing officer, year coordinator, or trusted teacher.",
        "legal_context_note": "State/Territory family violence safety notices and hospital forensic units operate 24/7.",
    },
    "CA": {
        "emergency_number": "911",
        "crisis_lifeline": "988",
        "domestic_violence": "sheltersafe.ca / provincial crisis line",
        "sexual_assault": "Hospital Sexual Assault / Domestic Violence Treatment Centre",
        "child_helpline": "1-800-668-6868 (Kids Help Phone)",
        "school_support_note": "Guidance counsellor, social worker, or trusted teacher.",
        "legal_context_note": "Provincial emergency protection orders and hospital SADVTC kits available.",
    },
    "GLOBAL": {
        "emergency_number": "112 / 911",
        "crisis_lifeline": "befrienders.org / local emergency services",
        "domestic_violence": "Local shelter or municipal victim advocacy desk",
        "sexual_assault": "Nearest hospital emergency department or clinic",
        "child_helpline": "116 111 or trusted adult / school safeguarding staff",
        "school_support_note": "Any trusted teacher, school nurse, or community child-welfare worker.",
        "legal_context_note": "Recording and consent rules vary by country; prioritize immediate physical safety first.",
    },
}

_LANG_HEADINGS: dict[str, str] = {
    "EN": "Immediate Help & Safe Support",
    "ES": "Ayuda Inmediata y Apoyo Seguro",
    "FR": "Aide Immediate et Soutien Securise",
    "DE": "Soforthilfe und Sichere Unterstuetzung",
    "PT": "Ajuda Imediata e Apoio Seguro",
}


def convert_safe_units(value: float, from_unit: str, to_unit: str) -> dict[str, Any]:
    """Layer 1 everyday zero-tracking unit converter (length, weight, temperature, volume)."""
    u_from = from_unit.strip().lower()
    u_to = to_unit.strip().lower()
    val = float(value)
    if u_from == u_to:
        out = val
    elif (u_from, u_to) == ("c", "f"):
        out = val * 9.0 / 5.0 + 32.0
    elif (u_from, u_to) == ("f", "c"):
        out = (val - 32.0) * 5.0 / 9.0
    elif (u_from, u_to) in _UNIT_FACTORS:
        out = val * _UNIT_FACTORS[(u_from, u_to)]
    else:
        raise ValueError(f"unsupported unit conversion: {from_unit!r} -> {to_unit!r}")
    return {"value": val, "from": u_from, "to": u_to, "converted": round(out, 6)}


def is_discreet_safety_trigger(raw_input: str | float | int) -> bool:
    """Return True if converter input matches a discreet SafeConvert 9/1 unlock pattern."""
    token = str(raw_input).strip()
    if token in _TRIGGER_TOKENS:
        return True
    digits = token.replace(".", "").lstrip("0")
    return len(digits) == 3 and set(digits) <= {"1", "9"}


def route_regional_helplines(region: str = "US", language: str = "EN") -> dict[str, Any]:
    """Return localized emergency numbers, school/legal context, and local help-spot categories."""
    reg_key = str(region or "GLOBAL").strip().upper()
    pack = REGIONAL_HELPLINES.get(reg_key, REGIONAL_HELPLINES["GLOBAL"])
    lang_key = str(language or "EN").strip().upper()
    heading = _LANG_HEADINGS.get(lang_key, _LANG_HEADINGS["EN"])
    return {
        "region": reg_key if reg_key in REGIONAL_HELPLINES else "GLOBAL",
        "language": lang_key if lang_key in _LANG_HEADINGS else "EN",
        "heading": heading,
        "contacts": dict(pack),
        "help_spot_locator_categories": [
            "hospital_emergency_and_forensic_care",
            "domestic_and_family_shelter",
            "police_or_civil_protection_desk",
            "youth_and_school_safeguarding_office",
        ],
        "not_emergency_dispatch": True,
        "clinical_action_authorized": False,
    }


def post_incident_preservation_checklist(region: str = "US") -> dict[str, Any]:
    """Trauma-informed, strictly non-clinical post-incident safety & evidence preservation guide."""
    routed = route_regional_helplines(region)
    return {
        "region": routed["region"],
        "emergency_number": routed["contacts"]["emergency_number"],
        "disclaimer": (
            "Informational safety and documentation checklist only; not medical, clinical, or legal advice. "
            "Every step is optional and your safety comes first."
        ),
        "steps": [
            "Move to a physically safe location if possible (hospital, shelter, friend, or public safe spot).",
            "If you may want a forensic exam, try to wait before showering, bathing, brushing teeth, or washing clothes.",
            "If changing clothes, place unwashed items in a clean breathable paper bag (avoid sealed plastic bags, which trap moisture).",
            "Seek care at a hospital/clinic or Sexual Assault Referral Centre for injury care and optional forensic documentation.",
            "Save screenshots, messages, or timestamped private notes in an offline SHA-256 vault when safe and lawful to do so.",
        ],
        "clinical_action_authorized": False,
        "cure_claim": False,
    }


def child_plain_language_card(region: str = "US") -> dict[str, Any]:
    """Warm, low-reading-level support card for young children (Helen's Ideas)."""
    routed = route_regional_helplines(region)
    return {
        "reading_level": "early_childhood_plain_language",
        "region": routed["region"],
        "child_helpline": routed["contacts"]["child_helpline"],
        "reassurance_lines": [
            "You are NOT in trouble for asking for help.",
            "If someone hurt you or asked you to keep a scary secret, it is NOT your fault.",
            "You can tell a safe grown-up: a teacher, school nurse, safeguarding helper, or call the child helpline.",
        ],
        "safe_adults_note": routed["contacts"]["school_support_note"],
        "clinical_action_authorized": False,
    }


def calming_nook_activity(mode: str = "story", seed: int = 1) -> dict[str, Any]:
    """Calming Studio nook: gentle story, easy math puzzle, or Haeckel natural-geometry prompt."""
    kind = str(mode or "story").strip().lower()
    idx = abs(int(seed)) % 3
    stories = (
        "Beneath quiet tidepools, tiny radiolarian lanterns drift in steady six-fold symmetry as waves breathe in and out.",
        "On a mossy garden bench at dusk, fireflies count slow four-beat pauses between warm summer breezes.",
        "High above pine valleys, migratinggeese trace calm V-ribbons across silver cloud shelves toward home.",
    )
    a, b = 4 + idx * 3, 5 + idx * 2
    return {
        "mode": kind,
        "story_snippet": stories[idx],
        "gentle_math_puzzle": {"prompt": f"What is {a} + {b}?", "answer": a + b},
        "natural_aesthetics_prompt": (
            "Ernst Haeckel / August Weismann factual natural-history symmetry plate: hexagonal radiolarian lattice"
        ),
    }


def build_ble_help_beacon_packet(
    ephemeral_secret: bytes | str = b"zoe-safe-ephemeral-seed",
    slot_15min: int = 1,
    hop_ttl: int = 3,
) -> dict[str, Any]:
    """Spec-valid 22-byte offline BLE Help-Me Beacon packet with 15-min rotating SHA-256 tag."""
    key = ephemeral_secret.encode("utf-8") if isinstance(ephemeral_secret, str) else bytes(ephemeral_secret)
    slot_u16 = int(slot_15min) & 0xFFFF
    ttl_u8 = max(0, min(7, int(hop_ttl)))
    ephemeral_tag = hashlib.sha256(key + struct.pack(">H", slot_u16)).digest()[:10]
    header = b"ZS" + bytes([0x01, ttl_u8]) + struct.pack(">H", slot_u16) + ephemeral_tag
    mac8 = hmac.new(key, header, hashlib.sha256).digest()[:6]
    packet = header + mac8
    return {
        "packet_bytes_len": len(packet),
        "packet_hex": packet.hex(),
        "ephemeral_tag_hex": ephemeral_tag.hex(),
        "rotation_interval_minutes": 15,
        "auto_expiry_minutes": 30,
        "starts_strictly_off": True,
        "advertising_active": False,
        "background_scan_enabled": False,
        "external_actions": 0,
    }


def run_safe_app(payload: dict[str, Any] | None = None) -> dict[str, Any]:
    """Execute SAFE.APP (SafeConvert + Helen's Ideas) end-to-end offline."""
    req = dict(payload or {})
    region = str(req.get("region") or "EU")
    language = str(req.get("language") or "EN")
    conv = convert_safe_units(float(req.get("value", 10.0)), str(req.get("from_unit", "km")), str(req.get("to_unit", "mi")))
    beacon = build_ble_help_beacon_packet(slot_15min=int(req.get("slot_15min", 4)))
    return {
        "engine": "SAFE.APP (SafeConvert + Helen Ideas)",
        "cover_converter": conv,
        "discreet_trigger_911": is_discreet_safety_trigger(req.get("trigger_probe", "9.11")),
        "helplines": route_regional_helplines(region, language),
        "post_incident_checklist": post_incident_preservation_checklist(region),
        "child_card": child_plain_language_card(region),
        "calming_nook": calming_nook_activity(str(req.get("calming_mode", "story")), int(req.get("seed", 1))),
        "ble_help_beacon": beacon,
        **TIER2_CONSTITUTIONAL_FLAGS,
    }


# ---------------------------------------------------------------------------
# 2. INSTRUM.APP - 8 Generative Physics/Harmonic Instruments (Sister lumen)
# ---------------------------------------------------------------------------

INSTRUMENT_SPECS: tuple[dict[str, Any], ...] = (
    {"id": "chladni_plate", "family": "modal_plate", "base_hz": 220.0, "ratios": (1.0, 1.58, 2.24, 2.92, 3.61, 4.30), "visual": "nodal_sand_contours"},
    {"id": "helmholtz_resonator", "family": "acoustic_cavity", "base_hz": 146.83, "ratios": (1.0, 2.0, 3.01, 4.02, 5.04, 6.06), "visual": "pressure_breathing_vessel"},
    {"id": "shepard_risset_spiral", "family": "octave_spiral", "base_hz": 196.0, "ratios": (0.5, 1.0, 2.0, 4.0, 8.0, 16.0), "visual": "helical_pitch_barberpole"},
    {"id": "kuramoto_phase_choir", "family": "coupled_oscillators", "base_hz": 261.63, "ratios": (1.0, 1.25, 1.5, 1.875, 2.0, 2.5), "visual": "phase_ring_sync"},
    {"id": "karplus_strong_harp", "family": "plucked_waveguide", "base_hz": 329.63, "ratios": (1.0, 2.0, 3.0, 4.0, 5.0, 6.0), "visual": "damped_string_travelling_wave"},
    {"id": "euclidean_polyrhythm_loom", "family": "rhythmic_lattice", "base_hz": 110.0, "ratios": (1.0, 1.333, 1.5, 2.0, 2.667, 3.0), "visual": "bjorklund_polygon_wheel"},
    {"id": "lissajous_ribbon_organ", "family": "orthogonal_harmonics", "base_hz": 293.66, "ratios": (1.0, 1.5, 2.0, 2.5, 3.0, 4.0), "visual": "xy_phase_knot"},
    {"id": "pentatonic_glass_marimba", "family": "idiophone_bar", "base_hz": 392.0, "ratios": (1.0, 1.125, 1.25, 1.5, 1.667, 2.0), "visual": "euler_bernoulli_beam_glow"},
)


def synthesize_instrument_patch(
    instrument_id: str = "chladni_plate",
    *,
    energy: float = 0.65,
    harmonic_density: float = 0.55,
) -> dict[str, Any]:
    """Deterministically synthesize partials, ADSR envelope, and 16-sample waveform preview."""
    by_id = {spec["id"]: spec for spec in INSTRUMENT_SPECS}
    key = str(instrument_id or "chladni_plate").strip().lower()
    if key not in by_id:
        raise ValueError(f"unknown instrument_id {instrument_id!r}; expected one of {sorted(by_id)}")
    spec = by_id[key]
    e = max(0.0, min(1.0, float(energy)))
    d = max(0.0, min(1.0, float(harmonic_density)))
    partials = [
        {"partial": idx + 1, "hz": round(spec["base_hz"] * r, 3), "gain": round((1.0 / (idx + 1)) * (0.45 + 0.55 * d), 4)}
        for idx, r in enumerate(spec["ratios"])
    ]
    samples: list[float] = []
    for n in range(16):
        t = n / 16.0
        val = sum(p["gain"] * math.sin(2.0 * math.pi * (i + 1) * t) for i, p in enumerate(partials[:4]))
        samples.append(round(math.tanh(val * (0.5 + e)), 5))
    return {
        "instrument": spec["id"],
        "family": spec["family"],
        "visual_geometry": spec["visual"],
        "partials": partials,
        "adsr_ms": {"attack": round(8.0 + 40.0 * (1.0 - e), 1), "decay": 140.0, "sustain": round(0.35 + 0.5 * d, 3), "release": 320.0},
        "waveform_preview_16": samples,
    }


def run_instrum_app(payload: dict[str, Any] | None = None) -> dict[str, Any]:
    req = dict(payload or {})
    patch = synthesize_instrument_patch(
        str(req.get("instrument_id", "chladni_plate")),
        energy=float(req.get("energy", 0.65)),
        harmonic_density=float(req.get("harmonic_density", 0.55)),
    )
    return {
        "engine": "INSTRUM.APP (nuclide-instruments)",
        "instrument_count": len(INSTRUMENT_SPECS),
        "available_instruments": [s["id"] for s in INSTRUMENT_SPECS],
        "active_patch": patch,
        **TIER2_CONSTITUTIONAL_FLAGS,
    }


# ---------------------------------------------------------------------------
# 3. NITRIDE.APP - 3D Wireframe Flight Horizon + 6D OKLab EQ (Sister tosi)
# ---------------------------------------------------------------------------


def _oklab_to_hex(lightness: float, a_val: float, b_val: float) -> str:
    l_ = lightness + 0.3963377774 * a_val + 0.2158037573 * b_val
    m_ = lightness - 0.1055613458 * a_val - 0.0638541728 * b_val
    s_ = lightness - 0.0894841775 * a_val - 1.2914855480 * b_val
    l3, m3, s3 = l_ ** 3, m_ ** 3, s_ ** 3
    r_lin = 4.0767416621 * l3 - 3.3077115913 * m3 + 0.2309699292 * s3
    g_lin = -1.2684380046 * l3 + 2.6097574011 * m3 - 0.3413193965 * s3
    b_lin = -0.0041960863 * l3 - 0.7034186147 * m3 + 1.7076147010 * s3

    def _to_u8(x: float) -> int:
        c = max(0.0, min(1.0, x))
        srgb = 12.92 * c if c <= 0.0031308 else 1.055 * (c ** (1.0 / 2.4)) - 0.055
        return int(round(max(0.0, min(1.0, srgb)) * 255.0))

    return f"#{_to_u8(r_lin):02x}{_to_u8(g_lin):02x}{_to_u8(b_lin):02x}"


def step_nightride_state(
    *,
    speed: float = 0.65,
    bank_deg: float = 8.0,
    eq_6d: tuple[float, float, float, float, float, float] = (0.65, 0.55, 0.70, 0.60, 0.50, 0.80),
) -> dict[str, Any]:
    """Project 3D wireframe flight horizon segments and 6D behavioral OKLab color EQ."""
    vec = tuple(max(0.0, min(1.0, float(v))) for v in eq_6d[:6])
    if len(vec) != 6:
        raise ValueError("eq_6d must contain 6 behavioral channel floats in [0, 1]")
    tempo, warmth, contrast, glow, density, calm = vec
    rad = math.radians(max(-45.0, min(45.0, float(bank_deg))))
    dy = round(math.tan(rad) * 180.0, 2)
    ribs = max(4, int(4 + round(density * 8)))
    wireframe_lines = [
        {"id": "horizon", "x1": 0.0, "y1": round(200.0 - dy, 2), "x2": 640.0, "y2": round(200.0 + dy, 2)}
    ]
    for i in range(ribs):
        u = (i / max(1, ribs - 1)) - 0.5
        wireframe_lines.append({
            "id": f"rib_{i}",
            "x1": round(320.0 + u * 80.0, 2),
            "y1": 200.0,
            "x2": round(320.0 + u * 620.0, 2),
            "y2": 400.0,
        })
    palette = {
        "zenith_hex": _oklab_to_hex(0.22 + 0.08 * calm, -0.02, -0.08),
        "horizon_glow_hex": _oklab_to_hex(0.62 + 0.14 * glow, 0.11 * warmth, 0.07 * warmth - 0.03),
        "grid_wire_hex": _oklab_to_hex(0.74 + 0.10 * contrast, -0.09 * calm, -0.05 + 0.08 * tempo),
    }
    return {
        "speed": round(max(0.0, min(2.0, float(speed))), 3),
        "bank_deg": round(float(bank_deg), 2),
        "eq_6d": {"tempo": tempo, "warmth": warmth, "contrast": contrast, "glow": glow, "density": density, "calm": calm},
        "oklab_palette": palette,
        "wireframe_segment_count": len(wireframe_lines),
        "wireframe_segments": wireframe_lines,
        "flight_control_authorized": False,
    }


def run_nitride_app(payload: dict[str, Any] | None = None) -> dict[str, Any]:
    req = dict(payload or {})
    raw_eq = tuple(req.get("eq_6d") or (0.65, 0.55, 0.70, 0.60, 0.50, 0.80))
    state = step_nightride_state(
        speed=float(req.get("speed", 0.65)),
        bank_deg=float(req.get("bank_deg", 8.0)),
        eq_6d=raw_eq,  # type: ignore[arg-type]
    )
    return {
        "engine": "NITRIDE.APP (nuclide-nightride)",
        "frame": state,
        **TIER2_CONSTITUTIONAL_FLAGS,
    }


# ---------------------------------------------------------------------------
# 4. REBOOK.APP - Reverse-Engineering & Binary-Literacy Navigator (Sister sage)
# ---------------------------------------------------------------------------

REBOOK_PARTS: tuple[dict[str, Any], ...] = (
    {"part": "I", "title": "Foundations", "chapters": (
        "Ch.1 What RE Actually Is (and Isn't)",
        "Ch.2 Architectures You'll Actually Encounter (x86-64, ARM, PPC, MIPS, RISC-V)",
        "Ch.3 Reading Disassembly Without Panic",
        "Ch.4 The Binary (ELF, PE, Mach-O, Raw Firmware)",
    )},
    {"part": "II", "title": "The Toolchain", "chapters": (
        "Ch.5 Static Analysis, Foundations",
        "Ch.6 Semantic Sweeps (The Ablation Approach)",
        "Ch.7 Capstone and Scripted Disassembly",
        "Ch.8 Dynamic Analysis and Emulation",
    )},
    {"part": "III", "title": "Finding Vulnerabilities", "chapters": (
        "Ch.9 Vuln Classes in Binary Code",
        "Ch.10 Taint Analysis and Data Flow",
        "Ch.11 Control Flow and CFG Analysis",
        "Ch.12 Firmware-Specific Attack Surface",
    )},
    {"part": "IV", "title": "The Full Workflow", "chapters": (
        "Ch.13 From Binary to Finding",
        "Ch.14 Verification, Confirming Without a Live Target",
        "Ch.15 Building RE Tools That Outlast Their Targets",
    )},
    {"part": "V", "title": "Reporting and Disclosure", "chapters": (
        "Ch.16 Writing PSIRT-Ready Findings",
        "Ch.17 Coordinated Disclosure in Practice",
    )},
)

REBOOK_GLOSSARY: dict[str, str] = {
    ".rodata": "Read-only ELF data section holding string literals and constants; survives symbol stripping.",
    "plt": "Procedure Linkage Table stub section for dynamic imports; import presence alone does not prove untrusted reachability.",
    "w^x": "Write XOR Execute memory policy ensuring pages are never simultaneously writable and executable.",
    "semantic_sweep": "Fast pattern pass identifying candidate call sites followed by reachability/taint verification.",
    "encoding_semantic_dag": "Three-layer model pairing an Encoding DAG (byte layout) and Semantic DAG (dataflow ops) via a Binding adapter.",
    "carving": "Extracting an embedded format from an arbitrary offset inside a firmware or container blob via magic bytes.",
    "cwe-908": "Use of uninitialized resource, which in kernel/driver buffers can disclose adjacent memory.",
    "coordinated_disclosure": "Structured defensive reporting workflow pairing reproducible verification with vendor remediation timelines.",
}


def navigate_rebook_curriculum(query: str = "semantic_sweep") -> dict[str, Any]:
    """Query the 5-part / 17-chapter RE-BOOK curriculum and binary-literacy glossary."""
    q = str(query or "").strip().lower()
    matched_terms = {
        term: desc for term, desc in REBOOK_GLOSSARY.items() if not q or q in term or q in desc.lower()
    }
    matched_chapters = [
        ch for part in REBOOK_PARTS for ch in part["chapters"] if not q or any(tok in ch.lower() for tok in q.replace("_", " ").split())
    ]
    return {
        "part_count": len(REBOOK_PARTS),
        "chapter_count": sum(len(p["chapters"]) for p in REBOOK_PARTS),
        "query": q,
        "matched_chapters": matched_chapters or list(REBOOK_PARTS[1]["chapters"]),
        "matched_glossary": matched_terms or {"semantic_sweep": REBOOK_GLOSSARY["semantic_sweep"]},
        "three_layer_dag_model": ("Encoding_DAG", "Binding_Adapter", "Semantic_DAG"),
        "vendor_agnostic": True,
        "defensive_only": True,
    }


def run_rebook_app(payload: dict[str, Any] | None = None) -> dict[str, Any]:
    req = dict(payload or {})
    nav = navigate_rebook_curriculum(str(req.get("query", "semantic_sweep")))
    return {
        "engine": "REBOOK.APP (RE-BOOK Curriculum Navigator)",
        "curriculum": nav,
        **TIER2_CONSTITUTIONAL_FLAGS,
    }


# ---------------------------------------------------------------------------
# 5. ALGOGUID.APP - Algorithm & Complexity Field Guide (Sister tetra)
# ---------------------------------------------------------------------------

ALGORITHM_FIELD_GUIDE: tuple[dict[str, Any], ...] = (
    {"id": "dijkstra_shortest_path", "domain": "graphs", "time": "O((V + E) log V)", "space": "O(V)", "invariant": "Popped min-heap vertices have finalized shortest non-negative path distances.", "pitfall": "Invalid on negative-weight edges; use Bellman-Ford or Johnson instead."},
    {"id": "bfs_dfs_traversal", "domain": "graphs", "time": "O(V + E)", "space": "O(V)", "invariant": "BFS frontier explores unweighted shortest-hop layers monotonically.", "pitfall": "Mark visited on enqueue rather than dequeue to prevent exponential queue blowup."},
    {"id": "dynamic_programming_dag", "domain": "optimization", "time": "O(states * transitions)", "space": "O(states)", "invariant": "Optimal substructure evaluated in topological order of subproblem dependencies.", "pitfall": "Verify state acyclicity before memoizing."},
    {"id": "mergesort_divide_conquer", "domain": "sorting", "time": "O(N log N)", "space": "O(N)", "invariant": "Two sorted runs merge stably preserving relative equal-key order.", "pitfall": "Avoid repeated per-level slice allocations in tight loops."},
    {"id": "kmp_prefix_automaton", "domain": "strings", "time": "O(N + M)", "space": "O(M)", "invariant": "Prefix-function pi[i] tracks longest proper border of pattern[0..i].", "pitfall": "Off-by-one fallback index when mismatching at non-zero border."},
    {"id": "disjoint_set_union", "domain": "connectivity", "time": "O(alpha(N)) amortized", "space": "O(N)", "invariant": "Union-by-rank plus path compression flattens component trees near constant depth.", "pitfall": "Path compression mutates parent pointers; use rollback stack without compression if persistence is needed."},
    {"id": "bloom_cas_filter", "domain": "probabilistic", "time": "O(k)", "space": "O(m bits)", "invariant": "Zero false negatives: a 0 bit guarantees absence from the set.", "pitfall": "Standard Bloom filters do not support element deletion without counting buckets."},
    {"id": "np_approximation_bounds", "domain": "complexity", "time": "poly-time heuristic / FPT", "space": "O(N)", "invariant": "2-approx metric vertex/TSP bounds hold when triangle inequality is satisfied.", "pitfall": "Always check small treewidth, Horn-SAT, or 2-SAT tractability before brute-forcing."},
)


def lookup_algorithm_guide(query: str = "dijkstra", *, n_estimate: int = 1024) -> dict[str, Any]:
    """Match an algorithmic problem description and estimate asymptotic work at N."""
    q = str(query or "").strip().lower()
    n = max(2, int(n_estimate))
    hits = [
        entry for entry in ALGORITHM_FIELD_GUIDE
        if not q or q in entry["id"] or q in entry["domain"] or any(tok in entry["id"] or tok in entry["invariant"].lower() for tok in q.split())
    ]
    chosen = hits[0] if hits else ALGORITHM_FIELD_GUIDE[0]
    est_ops = int(round(n * math.log2(n))) if "log" in chosen["time"].lower() else n
    return {
        "catalog_size": len(ALGORITHM_FIELD_GUIDE),
        "query": q,
        "selected": chosen,
        "matches": hits or [chosen],
        "n_estimate": n,
        "estimated_characteristic_ops": est_ops,
    }


def run_algoguid_app(payload: dict[str, Any] | None = None) -> dict[str, Any]:
    req = dict(payload or {})
    guide = lookup_algorithm_guide(
        str(req.get("query", "dijkstra")),
        n_estimate=int(req.get("n_estimate", 1024)),
    )
    return {
        "engine": "ALGOGUID.APP (algorithm-field-guide)",
        "guide": guide,
        **TIER2_CONSTITUTIONAL_FLAGS,
    }


# ---------------------------------------------------------------------------
# 6. CNIDARIA.APP - Cnidarian Apoptosis vs. Regeneration Survey (Sister flora)
# ---------------------------------------------------------------------------

CNIDARIAN_TAXA: dict[str, dict[str, Any]] = {
    "hydractinia": {
        "scientific_name": "Hydractinia symbiolongicarpus",
        "regenerative_mode": "i-cell mediated whole-body & head regeneration following transient injury-induced apoptosis wave",
        "bcl2_paralogs": 9,
        "caspase_paralogs": 6,
        "wnt_ligands": 11,
        "apoptosis_regeneration_coupling": 0.91,
    },
    "hydra": {
        "scientific_name": "Hydra vulgaris",
        "regenerative_mode": "Apoptotic head-amputation cells release Wnt3 mitogenic signal triggering stem-cell proliferation",
        "bcl2_paralogs": 9,
        "caspase_paralogs": 7,
        "wnt_ligands": 11,
        "apoptosis_regeneration_coupling": 0.94,
    },
    "nematostella": {
        "scientific_name": "Nematostella vectensis",
        "regenerative_mode": "Oral-aboral axial regeneration coupling Caspase activation with canonical Wnt/beta-catenin patterning",
        "bcl2_paralogs": 11,
        "caspase_paralogs": 8,
        "wnt_ligands": 12,
        "apoptosis_regeneration_coupling": 0.88,
    },
}

CONSERVED_MOTIFS: dict[str, dict[str, str]] = {
    "Bcl-2": {
        "domain_architecture": "BH4 - BH3 - BH1 (NWGR) - BH2 - TM",
        "canonical_motif": "NWGR",
        "functional_role": "Mitochondrial outer-membrane permeabilization (MOMP) rheostat balancing survival vs. injury-triggered apoptosis.",
    },
    "Caspase": {
        "domain_architecture": "Prodomain (CARD/DED) - p20 large subunit (QACRG) - p10 small subunit",
        "canonical_motif": "QACRG",
        "functional_role": "Cysteine-aspartic protease executioner wave required upstream of compensatory blastema/head proliferation.",
    },
    "Wnt": {
        "domain_architecture": "Signal peptide - conserved 22-24 Cys palmitoleoylation fold (CKCHGV)",
        "canonical_motif": "CKCHGV",
        "functional_role": "Organizer signaling ligand secreted during early apoptotic remodeling to specify oral/head axis.",
    },
}


def survey_cnidarian_motifs(
    taxon: str = "hydractinia",
    sequence_probe: str = "MKTNWGRVVALQACRGSSCKCHGV",
) -> dict[str, Any]:
    """Analyze conserved Bcl-2, Caspase, and Wnt motifs across regenerative cnidarians."""
    t_key = str(taxon or "hydractinia").strip().lower()
    if t_key not in CNIDARIAN_TAXA:
        raise ValueError(f"unknown cnidarian taxon {taxon!r}; expected one of {sorted(CNIDARIAN_TAXA)}")
    seq = str(sequence_probe or "").strip().upper()
    detected = {
        family: (meta["canonical_motif"] in seq)
        for family, meta in CONSERVED_MOTIFS.items()
    }
    return {
        "taxon_key": t_key,
        "taxon": CNIDARIAN_TAXA[t_key],
        "taxa_surveyed": sorted(CNIDARIAN_TAXA),
        "gene_families": CONSERVED_MOTIFS,
        "probe_length_aa": len(seq),
        "motifs_detected": detected,
        "detected_count": sum(1 for hit in detected.values() if hit),
        "preclinical_computational_survey_only": True,
        "cure_claim": False,
        "clinical_action_authorized": False,
    }


def run_cnidaria_app(payload: dict[str, Any] | None = None) -> dict[str, Any]:
    req = dict(payload or {})
    survey = survey_cnidarian_motifs(
        taxon=str(req.get("taxon", "hydractinia")),
        sequence_probe=str(req.get("sequence_probe", "MKTNWGRVVALQACRGSSCKCHGV")),
    )
    return {
        "engine": "CNIDARIA.APP (cnidarian-apoptosis-survey)",
        "survey": survey,
        **TIER2_CONSTITUTIONAL_FLAGS,
    }
