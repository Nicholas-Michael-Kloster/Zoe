"""HAL.SYS: Universal Silicon Hardware Abstraction Contract (Tiers T0 through T5).

Defines one canonical Spatial IR and 6 minimal hardware primitives (`draw`, `input`,
`sound`, `storage`, `airlock`, `stem_tier_cap`) targeting 6 silicon tiers from an
8-bit 1982 Commodore 64 (`GEOS64.SYS`) up to 64-bit workstations and multi-node clusters.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass
import math
import re
from typing import Any

CONTRACT = "zoe-hal-sys/v1"

HAL_PRIMITIVES: tuple[str, ...] = (
    "draw",
    "input",
    "sound",
    "storage",
    "airlock",
    "stem_tier_cap",
)


@dataclass(frozen=True)
class SiliconTierSpec:
    tier: str
    silicon_class: str
    ram_envelope: str
    example_targets: tuple[str, ...]
    display_backend: str
    sound_backend: str
    native_runtime: str
    stem_tier_cap: str
    auto_flash_allowed: bool = False


SILICON_TIERS: tuple[SiliconTierSpec, ...] = (
    SiliconTierSpec(
        tier="T0",
        silicon_class="8-Bit Retro",
        ram_envelope="64 KB",
        example_targets=("Commodore 64 (MOS 6510)", "Apple II"),
        display_backend="VIC-II 320x200 GraphicsString ($C136)",
        sound_backend="SID 6581/8580 ($D400-$D41C)",
        native_runtime="GEOS64.SYS -> ZOE_C64.PRG, ZOE_GEOS.CVT, ZOE_GEOS_GEM.D64",
        stem_tier_cap="gear1_symbolic",
    ),
    SiliconTierSpec(
        tier="T1",
        silicon_class="16-Bit Classic",
        ram_envelope="512 KB - 4 MB",
        example_targets=("Atari ST (68000)", "DOS / ViewMAX"),
        display_backend="GEM VDI+AES (.GEM + ZOE_GEM.RSC)",
        sound_backend="YM2149 / Atari ST MIDI",
        native_runtime="GEMVDI.SYS -> .GEM + ZOE_GEM.RSC",
        stem_tier_cap="gear1_eliza",
    ),
    SiliconTierSpec(
        tier="T2",
        silicon_class="32-Bit Micro / IoT",
        ram_envelope="256 KB - 8 MB",
        example_targets=("ARM Cortex-M", "ESP32", "RISC-V RV32"),
        display_backend="Micro-VDI / OLED / 2x4 Unicode Braille",
        sound_backend="PWM Buzzer / I2S Chime",
        native_runtime="Compact VDI bytecode + Braille TUI",
        stem_tier_cap="gear1_eliza",
    ),
    SiliconTierSpec(
        tier="T3",
        silicon_class="64-Bit Mobile & SBC",
        ram_envelope="4 - 16 GB",
        example_targets=("Pixel 7-9 (panther..komodo)", "Raspberry Pi"),
        display_backend="DRM/FB + Touch",
        sound_backend="ALSA / PipeWire",
        native_runtime="zoe_pixel_os.py deterministic ARM64 initramfs",
        stem_tier_cap="local_qwen",
    ),
    SiliconTierSpec(
        tier="T4",
        silicon_class="64-Bit Desktop / Laptop",
        ram_envelope="8 - 64 GB",
        example_targets=("x86_64 Linux (rooster)", "UEFI /dev/fb0"),
        display_backend="UEFI FB + Wayland/PyQt6 + GEM Spatial IR",
        sound_backend="PipeWire + Kokoro Neural TTS",
        native_runtime="zoe_os_runtime.py + All 6 Unified Suites",
        stem_tier_cap="pro",
    ),
    SiliconTierSpec(
        tier="T5",
        silicon_class="Cluster / Lab / Accelerator",
        ram_envelope="64 GB+",
        example_targets=("AVX-512 Workstation", "RISC-V RV64", "POWER", "PCIe DAQ"),
        display_backend="Headless SSE / UMA ivshmem Airlock",
        sound_backend="Headless Event Telemetry",
        native_runtime="zoe_uma.py mutual-consent bridge + Suite 6 Observatory",
        stem_tier_cap="teamwork",
    ),
)

_TIER_BY_KEY: dict[str, SiliconTierSpec] = {spec.tier.upper(): spec for spec in SILICON_TIERS}
_TARGET_ALIASES: dict[str, str] = {
    "c64": "T0",
    "commodore64": "T0",
    "geos": "T0",
    "6510": "T0",
    "atari": "T1",
    "68000": "T1",
    "dos": "T1",
    "viewmax": "T1",
    "esp32": "T2",
    "cortex-m": "T2",
    "rv32": "T2",
    "pixel": "T3",
    "panther": "T3",
    "rpi": "T3",
    "arm64": "T3",
    "x86_64": "T4",
    "laptop": "T4",
    "desktop": "T4",
    "uefi": "T4",
    "cluster": "T5",
    "beowulf": "T5",
    "daq": "T5",
}


def list_silicon_tiers() -> list[dict[str, Any]]:
    """Return all 6 Universal Silicon Contract tiers (T0..T5) as plain dictionaries."""
    return [asdict(spec) for spec in SILICON_TIERS]


def resolve_silicon_tier(tier_or_alias: str) -> dict[str, Any]:
    """Resolve a tier key (T0..T5) or target alias (c64, atari, pixel, x86_64, cluster)."""
    key = str(tier_or_alias or "").strip()
    upper = key.upper()
    if upper in _TIER_BY_KEY:
        return asdict(_TIER_BY_KEY[upper])
    mapped = _TARGET_ALIASES.get(key.lower())
    if mapped is not None:
        return asdict(_TIER_BY_KEY[mapped])
    raise ValueError(f"Unknown HAL.SYS silicon tier or target alias: {tier_or_alias!r}")


_T0_HINTS = ("C64", "COMMODORE", "GEOS64", "GEOS", "6510", "6502", "8BIT", "8-BIT", "APPLE II", "APPLE2")
_T1_HINTS = ("ATARI", "68000", "16BIT", "16-BIT", "DOS", "VIEWMAX")
_T0_PROFILE_TOKENS = _T0_HINTS + ("T0",)
_T1_PROFILE_TOKENS = _T1_HINTS + ("T1",)
_RETRO_PROFILE_TOKENS = ("RETRO", "LEGACY")


def _has_token_hint(text: str, tokens: tuple[str, ...]) -> bool:
    if not text:
        return False
    return any(
        re.search(rf"(?<![A-Z0-9]){re.escape(tok)}(?![A-Z0-9])", text) is not None
        for tok in tokens
    )


def _coerce_ram_mb(raw_val: Any) -> tuple[int, float | None]:
    if raw_val is None or isinstance(raw_val, bool):
        return 0, None
    if isinstance(raw_val, int):
        if raw_val < 0:
            return 0, None
        try:
            ram_float: float | None = float(raw_val)
        except OverflowError:
            ram_float = None
        return raw_val, ram_float
    if isinstance(raw_val, float):
        if not math.isfinite(raw_val) or raw_val < 0.0:
            return 0, None
        return int(raw_val), raw_val
    if isinstance(raw_val, str):
        stripped = raw_val.strip()
        if not stripped:
            return 0, None
        try:
            parsed = float(stripped)
        except ValueError:
            return 0, None
        if not math.isfinite(parsed) or parsed < 0.0:
            return 0, None
        return int(parsed), parsed
    return 0, None


def _extract_hint_blob(obs: dict[str, Any], probe: dict[str, Any], profile: str) -> str:
    cpu = probe.get("cpu") if isinstance(probe.get("cpu"), dict) else {}
    parts = [
        profile,
        cpu.get("arch"),
        cpu.get("model"),
        obs.get("tier"),
        obs.get("target"),
    ]
    return " ".join(str(p).strip().upper() for p in parts if isinstance(p, str) and p.strip())


def _classify_tier_key(profile: str, hint_blob: str, ram_mb: int, ram_float: float | None) -> str:
    if profile in {"BEOWULF_COMPUTE_NODE", "HEADLESS_DAQ_NODE"} or ram_mb >= 65536:
        return "T5"
    if profile in {"PORTRAIT_PHONE_TOUCH", "EDGE_SBC_PI", "SAR_COMPANION_EDGE"}:
        return "T3"
    if profile == "MICRO_HUD_HEADLAMP":
        return "T2"
    if ram_float is not None and 0.0 < ram_float <= 1.0:
        return "T0"
    if _has_token_hint(profile, _T0_PROFILE_TOKENS):
        return "T0"
    if _has_token_hint(profile, _T1_PROFILE_TOKENS):
        return "T1"
    if ram_mb < 1024 or _has_token_hint(profile, _RETRO_PROFILE_TOKENS):
        if _has_token_hint(hint_blob, _T0_PROFILE_TOKENS):
            return "T0"
        if _has_token_hint(hint_blob, _T1_PROFILE_TOKENS):
            return "T1"
    return "T4"


def classify_host_silicon_tier(hw_observation: dict[str, Any]) -> dict[str, Any]:
    """Map a `zoe_os_runtime.observe_hardware()` payload onto a canonical HAL.SYS tier."""
    obs = hw_observation if isinstance(hw_observation, dict) else {}
    raw_profile = obs.get("profile")
    profile = raw_profile.strip().upper() if isinstance(raw_profile, str) and raw_profile.strip() else ""
    probe = obs.get("probe") if isinstance(obs.get("probe"), dict) else {}
    mem = probe.get("memory") if isinstance(probe.get("memory"), dict) else {}
    ram_mb, ram_float = _coerce_ram_mb(mem.get("ram_total_mb"))
    hint_blob = _extract_hint_blob(obs, probe, profile)
    tier_key = _classify_tier_key(profile, hint_blob, ram_mb, ram_float)

    spec = _TIER_BY_KEY[tier_key]
    return {
        "contract": CONTRACT,
        "os_unit": "HAL.SYS",
        "hw_profile": profile or "UNKNOWN",
        "ram_total_mb": ram_mb,
        "resolved_tier": asdict(spec),
        "primitives": list(HAL_PRIMITIVES),
        "auto_flash_allowed": False,
        "sentience_claimed": False,
        "external_actions": 0,
    }


def verify_hal_contract() -> dict[str, Any]:
    """Statically verify the 6-tier Universal Silicon Contract and 6 minimal hardware primitives."""
    tiers = list_silicon_tiers()
    tier_ids = [t["tier"] for t in tiers]
    ok = (
        tier_ids == ["T0", "T1", "T2", "T3", "T4", "T5"]
        and len(HAL_PRIMITIVES) == 6
        and all(t["auto_flash_allowed"] is False for t in tiers)
        and resolve_silicon_tier("c64")["tier"] == "T0"
        and resolve_silicon_tier("pixel")["tier"] == "T3"
    )
    return {
        "contract": CONTRACT,
        "os_unit": "HAL.SYS",
        "ok": ok,
        "tier_count": len(tiers),
        "tier_ids": tier_ids,
        "primitives": list(HAL_PRIMITIVES),
        "auto_flash_allowed": False,
        "sentience_claimed": False,
        "loopback_only": True,
        "tokens_used": 0,
        "external_actions": 0,
    }
