"""Zoe-GEM OS — Bootable UEFI x86_64 Linux-HAL + Interactive Framebuffer GEM OS Builder."""

from .builder import (
    build_zoe_gem_os_iso,
    format_usb_stage2_guide,
    launch_zo3_cluster,
    launch_zoe_gem_os_kvm,
    verify_zo3_concurrent_kvm,
    verify_zoe_gem_os_qemu,
)
from .zoe_pixel_os import (
    PIXEL_DEVICES,
    PixelDeviceSpec,
    build_pixel_arm64_fb_binary,
    build_pixel_sovereign_bundle,
    detect_host_pixel_toolchain,
    format_pixel_safety_guide,
    list_pixel_devices,
    probe_connected_pixel_adb,
    resolve_pixel_device,
    verify_elf_aarch64_static,
)
from .os_defensive_engines import (
    DefensiveCanaryEngine,
    analyze_config_drift,
    audit_localhost_service_posture,
    enforce_loopback_host,
    is_strict_loopback,
    scan_bundle_secret_hygiene,
    verify_local_model_integrity,
)
from .os_runtime_bus import (
    build_unified_os_gem_scene,
    execute_os_unit,
    run_os_self_check,
)
from .os_unification import (
    OsUnit,
    list_os_units,
    load_os_unification_manifest,
    render_gem_desktop_catalog,
    run_export_airlock,
    spotlight_route,
    verify_os_unification,
)
from .zoe_uma import UmaBridge, find_guest_ivshmem_bar2

__all__ = [
    "DefensiveCanaryEngine",
    "OsUnit",
    "PIXEL_DEVICES",
    "PixelDeviceSpec",
    "UmaBridge",
    "analyze_config_drift",
    "audit_localhost_service_posture",
    "build_pixel_arm64_fb_binary",
    "build_pixel_sovereign_bundle",
    "build_unified_os_gem_scene",
    "build_zoe_gem_os_iso",
    "detect_host_pixel_toolchain",
    "enforce_loopback_host",
    "execute_os_unit",
    "find_guest_ivshmem_bar2",
    "format_pixel_safety_guide",
    "format_usb_stage2_guide",
    "is_strict_loopback",
    "launch_zo3_cluster",
    "launch_zoe_gem_os_kvm",
    "list_os_units",
    "list_pixel_devices",
    "load_os_unification_manifest",
    "probe_connected_pixel_adb",
    "render_gem_desktop_catalog",
    "resolve_pixel_device",
    "run_export_airlock",
    "run_os_self_check",
    "scan_bundle_secret_hygiene",
    "spotlight_route",
    "verify_elf_aarch64_static",
    "verify_local_model_integrity",
    "verify_os_unification",
    "verify_zo3_concurrent_kvm",
    "verify_zoe_gem_os_qemu",
]
