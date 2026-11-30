"""Zoe-GEM OS: Bootable UEFI x86_64 Linux-HAL + Interactive Framebuffer GEM OS Builder."""

# Grouped public re-exports across Kernel, Silicon HAL, GEOS64, Unification, Defensive & Tier-2 engines.
from .builder import (
    build_zoe_gem_os_iso, format_usb_stage2_guide, launch_zo3_cluster,
    launch_zoe_gem_os_kvm, verify_zo3_concurrent_kvm, verify_zoe_gem_os_qemu,
)
from .geos64 import (
    GEOS_GEM_BRIDGE_MAP, GEOS_KERNAL_VECTORS, build_geos_gem_bundle,
    verify_c64_prg_6502, verify_d64_image, verify_geos64_static, verify_geos_cvt,
)
from .hal import (
    HAL_PRIMITIVES, SILICON_TIERS, classify_host_silicon_tier,
    list_silicon_tiers, resolve_silicon_tier, verify_hal_contract,
)
from .os_defensive_engines import (
    DefensiveCanaryEngine, analyze_config_drift, audit_localhost_service_posture,
    enforce_loopback_host, is_strict_loopback, scan_bundle_secret_hygiene, verify_local_model_integrity,
)
from .os_runtime_bus import build_unified_os_gem_scene, execute_os_unit, run_os_self_check
from .os_tier2_apps import (
    ALGORITHM_FIELD_GUIDE, CNIDARIAN_TAXA, CONSERVED_MOTIFS, INSTRUMENT_SPECS,
    REBOOK_GLOSSARY, REBOOK_PARTS, REGIONAL_HELPLINES, build_ble_help_beacon_packet,
    calming_nook_activity, child_plain_language_card, convert_safe_units,
    is_discreet_safety_trigger, lookup_algorithm_guide, navigate_rebook_curriculum,
    post_incident_preservation_checklist, route_regional_helplines, run_algoguid_app,
    run_cnidaria_app, run_instrum_app, run_nitride_app, run_rebook_app, run_safe_app,
    step_nightride_state, survey_cnidarian_motifs, synthesize_instrument_patch,
)
from .os_unification import (
    OsUnit, UNIFIED_OS_LAYERS, ablation_distillation_report, list_folded_components,
    list_os_units, list_unified_components, load_os_unification_manifest, os_suite_status,
    render_gem_desktop_catalog, run_export_airlock, spotlight_route, unified_os_document,
    verify_os_unification, verify_unified_os,
)
from .refine import ROTATION_STAGES, audit_python_file, run_refinement_audit
from .zoe_pixel_os import (
    PIXEL_DEVICES, PixelDeviceSpec, build_pixel_arm64_fb_binary, build_pixel_sovereign_bundle,
    detect_host_pixel_toolchain, format_pixel_safety_guide, list_pixel_devices,
    probe_connected_pixel_adb, resolve_pixel_device, verify_elf_aarch64_static,
)
from .zoe_uma import UmaBridge, find_guest_ivshmem_bar2

__all__ = [
    "ALGORITHM_FIELD_GUIDE", "CNIDARIAN_TAXA", "CONSERVED_MOTIFS", "DefensiveCanaryEngine",
    "GEOS_GEM_BRIDGE_MAP", "GEOS_KERNAL_VECTORS", "HAL_PRIMITIVES", "INSTRUMENT_SPECS",
    "OsUnit", "PIXEL_DEVICES", "PixelDeviceSpec", "REBOOK_GLOSSARY", "REBOOK_PARTS",
    "REGIONAL_HELPLINES", "ROTATION_STAGES", "SILICON_TIERS", "UNIFIED_OS_LAYERS", "UmaBridge",
    "ablation_distillation_report", "analyze_config_drift", "audit_localhost_service_posture",
    "audit_python_file", "build_ble_help_beacon_packet", "build_geos_gem_bundle",
    "build_pixel_arm64_fb_binary", "build_pixel_sovereign_bundle", "build_unified_os_gem_scene",
    "build_zoe_gem_os_iso", "calming_nook_activity", "child_plain_language_card",
    "classify_host_silicon_tier", "convert_safe_units", "detect_host_pixel_toolchain",
    "enforce_loopback_host", "execute_os_unit", "find_guest_ivshmem_bar2",
    "format_pixel_safety_guide", "format_usb_stage2_guide", "is_discreet_safety_trigger",
    "is_strict_loopback", "launch_zo3_cluster", "launch_zoe_gem_os_kvm",
    "list_folded_components", "list_os_units", "list_pixel_devices", "list_silicon_tiers",
    "list_unified_components", "load_os_unification_manifest", "lookup_algorithm_guide",
    "navigate_rebook_curriculum", "os_suite_status", "post_incident_preservation_checklist",
    "probe_connected_pixel_adb", "render_gem_desktop_catalog", "resolve_pixel_device",
    "resolve_silicon_tier", "route_regional_helplines", "run_algoguid_app", "run_cnidaria_app",
    "run_export_airlock", "run_instrum_app", "run_nitride_app", "run_os_self_check",
    "run_rebook_app", "run_refinement_audit", "run_safe_app", "scan_bundle_secret_hygiene",
    "spotlight_route", "step_nightride_state", "survey_cnidarian_motifs",
    "synthesize_instrument_patch", "unified_os_document", "verify_c64_prg_6502",
    "verify_d64_image", "verify_elf_aarch64_static", "verify_geos64_static", "verify_geos_cvt",
    "verify_hal_contract", "verify_local_model_integrity", "verify_os_unification",
    "verify_unified_os", "verify_zo3_concurrent_kvm", "verify_zoe_gem_os_qemu",
]


def list_exported_os_symbols() -> tuple[str, ...]:
    """Return deterministic sorted tuple of exported Zoe-GEM OS package symbols."""
    return tuple(__all__)
