"""
Black-Box Cross-Layer Acceptance Tests for Zoe Guided Vision (M1 / M2 / M3).

Verifies observable invariants and mathematical parity across:
  - Layer 1 (Python/ONNX/C++): components/zoe-guided-vision/
  - Layer 2 (Android Java):    mobile/android/app/src/.../ZoeGuidedVisionMathEngine.java + live wiring
  - Layer 3 (Apple Swift):     mobile/apple/Zoe/ZoeGuidedVisionMathEngine.swift + project.pbxproj
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Dict, Tuple

import pytest

from zoe_multimodal_engine import (
    CANONICAL_SISTERS,
    CONSTITUTIONAL_INVARIANTS,
    GuidedVisionOrchestrator,
    MasterMultimodalSystem,
    SisterAdapterBank,
    TemporalHazardTracker,
)

REPO_ROOT = Path(__file__).resolve().parents[2]
COMPONENT_DIR = REPO_ROOT / "components" / "zoe-guided-vision"
ANDROID_MAIN_DIR = REPO_ROOT / "mobile" / "android" / "app" / "src" / "main" / "java" / "research" / "zoetic" / "zoe"
ANDROID_TEST_DIR = REPO_ROOT / "mobile" / "android" / "app" / "src" / "test" / "java" / "research" / "zoetic" / "zoe"
APPLE_DIR = REPO_ROOT / "mobile" / "apple" / "Zoe"
APPLE_PBXPROJ = REPO_ROOT / "mobile" / "apple" / "Zoe.xcodeproj" / "project.pbxproj"

M1_M2_M3_FILES = (
    COMPONENT_DIR / "zoe_multimodal_engine.py",
    COMPONENT_DIR / "test_zoe_multimodal_engine.py",
    COMPONENT_DIR / "benchmark_ablation.py",
    COMPONENT_DIR / "zoe_quant_kd_ref.hpp",
    COMPONENT_DIR / "README.md",
    ANDROID_MAIN_DIR / "ZoeGuidedVisionMathEngine.java",
    ANDROID_MAIN_DIR / "ZoeLiveActivity.java",
    ANDROID_MAIN_DIR / "LiveVisionStreamEngine.java",
    ANDROID_MAIN_DIR / "LiveHudOverlayView.java",
    ANDROID_MAIN_DIR / "ZoeObservationBoxView.java",
    ANDROID_MAIN_DIR / "ZoeSpatialOverlayView.java",
    ANDROID_MAIN_DIR / "LiveTelemetryLogger.java",
    ANDROID_TEST_DIR / "ZoeGuidedVisionMathEngineTest.java",
    ANDROID_TEST_DIR / "LiveGuidedVisionTest.java",
    ANDROID_TEST_DIR / "LiveTelemetryLoggerTest.java",
    APPLE_DIR / "ZoeGuidedVisionMathEngine.swift",
    APPLE_DIR / "CameraController.swift",
    APPLE_DIR / "GuidedVisionView.swift",
    APPLE_DIR / "ZoeLiveView.swift",
    APPLE_PBXPROJ,
)

EXPECTED_CANONICAL_SISTERS = (
    "zoe",
    "gemma",
    "tosi",
    "mono",
    "tetra",
    "eliza",
    "sage",
    "flora",
    "lumen",
)

ZOE_AI_BRANDING_PATTERN = re.compile(
    r"(?i)\b(?:zoe\s+ai|ai\s+assistant|ai\s+model|ai\s+vision|ai\s+companion|ai-powered)\b"
)


def _read_text(path: Path) -> str:
    assert path.exists(), f"Missing expected M1/M2/M3 file: {path}"
    return path.read_text(encoding="utf-8")


def _extract_float(pattern: str, text: str, label: str) -> float:
    m = re.search(pattern, text)
    assert m is not None, f"Could not find {label} matching /{pattern}/"
    return float(m.group(1))


def _extract_sister_profiles_java(text: str) -> Dict[str, Tuple[float, float, float, float]]:
    profiles: Dict[str, Tuple[float, float, float, float]] = {}
    pat = re.compile(
        r'new SisterLoraProfile\("([a-z]+)",\s*([+-]?\d+(?:\.\d+)?)f,\s*([+-]?\d+(?:\.\d+)?)f,'
        r'\s*([+-]?\d+(?:\.\d+)?)f,\s*([+-]?\d+(?:\.\d+)?)f\)'
    )
    for m in pat.finditer(text):
        profiles[m.group(1)] = (
            float(m.group(2)),
            float(m.group(3)),
            float(m.group(4)),
            float(m.group(5)),
        )
    return profiles


def _extract_sister_profiles_swift(text: str) -> Dict[str, Tuple[float, float, float, float]]:
    profiles: Dict[str, Tuple[float, float, float, float]] = {}
    pat = re.compile(
        r'SisterLoraProfile\(sisterKey:\s*"([a-z]+)",\s*visualBias:\s*([+-]?\d+(?:\.\d+)?),'
        r'\s*acousticBias:\s*([+-]?\d+(?:\.\d+)?),\s*hazardGain:\s*([+-]?\d+(?:\.\d+)?),'
        r'\s*spatialFocusGain:\s*([+-]?\d+(?:\.\d+)?)\)'
    )
    for m in pat.finditer(text):
        profiles[m.group(1)] = (
            float(m.group(2)),
            float(m.group(3)),
            float(m.group(4)),
            float(m.group(5)),
        )
    return profiles


def _evaluate_mobile_adaptive_fps(
    smoothed_hazard: float,
    motion_delta: float,
    min_fps: float,
    base_fps: float,
    max_fps: float,
    w_hazard: float,
    w_motion: float,
) -> float:
    h = max(0.0, min(1.0, smoothed_hazard))
    m = max(0.0, min(1.0, motion_delta))
    urgency = max(0.0, min(1.0, w_hazard * h + w_motion * m))
    if urgency <= 0.15:
        fps = min_fps + (urgency / 0.15) * (base_fps - min_fps)
    else:
        fps = base_fps + ((urgency - 0.15) / 0.85) * (max_fps - base_fps)
    return max(min_fps, min(max_fps, fps))


def test_constitutional_and_hygiene_invariants_across_all_m1_m2_m3_files() -> None:
    assert CONSTITUTIONAL_INVARIANTS["advisory_only"] is True
    assert CONSTITUTIONAL_INVARIANTS["clinical_action_authorized"] is False
    assert CONSTITUTIONAL_INVARIANTS["cure_claim"] is False
    assert CONSTITUTIONAL_INVARIANTS["wet_lab_validation_required"] is True
    assert CONSTITUTIONAL_INVARIANTS["sentience_claimed"] is False
    assert CONSTITUTIONAL_INVARIANTS["zoe_clone_claimed"] is False
    assert CONSTITUTIONAL_INVARIANTS["l5_agi_qualified"] is False

    java_text = _read_text(ANDROID_MAIN_DIR / "ZoeGuidedVisionMathEngine.java")
    swift_text = _read_text(APPLE_DIR / "ZoeGuidedVisionMathEngine.swift")
    py_text = _read_text(COMPONENT_DIR / "zoe_multimodal_engine.py")

    assert "static final boolean ADVISORY_ONLY = true;" in java_text
    assert "static final boolean CLINICAL_ACTION_AUTHORIZED = false;" in java_text
    assert "public static let advisoryOnly = true" in swift_text
    assert "public static let clinicalActionAuthorized = false" in swift_text
    assert "Creative Intelligence" in py_text

    for path in M1_M2_M3_FILES:
        content = _read_text(path)
        assert "\u2014" not in content, f"U+2014 em dash found in {path}"
        hits = ZOE_AI_BRANDING_PATTERN.findall(content)
        assert not hits, f"Prohibited Zoe AI branding found in {path}: {hits}"


def test_canonical_nine_sisters_parity_across_python_java_and_swift() -> None:
    assert CANONICAL_SISTERS == EXPECTED_CANONICAL_SISTERS

    model = MasterMultimodalSystem(embed_dim=32, num_heads=4)
    bank = SisterAdapterBank(model)
    assert bank.list_sisters() == EXPECTED_CANONICAL_SISTERS

    java_text = _read_text(ANDROID_MAIN_DIR / "ZoeGuidedVisionMathEngine.java")
    swift_text = _read_text(APPLE_DIR / "ZoeGuidedVisionMathEngine.swift")

    java_profiles = _extract_sister_profiles_java(java_text)
    swift_profiles = _extract_sister_profiles_swift(swift_text)

    assert set(java_profiles.keys()) == set(EXPECTED_CANONICAL_SISTERS)
    assert set(swift_profiles.keys()) == set(EXPECTED_CANONICAL_SISTERS)
    for sister in EXPECTED_CANONICAL_SISTERS:
        assert java_profiles[sister] == pytest.approx(swift_profiles[sister], abs=1e-6), (
            f"Sister profile mismatch for {sister}: Java={java_profiles[sister]} Swift={swift_profiles[sister]}"
        )


def test_cross_layer_parameter_and_formula_parity() -> None:
    py_text = _read_text(COMPONENT_DIR / "zoe_multimodal_engine.py")
    java_text = _read_text(ANDROID_MAIN_DIR / "ZoeGuidedVisionMathEngine.java")
    swift_text = _read_text(APPLE_DIR / "ZoeGuidedVisionMathEngine.swift")

    # Hazard EMA alpha = 0.25 and hysteresis thresholds 0.55 / 0.35
    tracker = TemporalHazardTracker()
    assert tracker.alpha == pytest.approx(0.25, abs=1e-6)
    assert tracker.enter_threshold == pytest.approx(0.55, abs=1e-6)
    assert tracker.exit_threshold == pytest.approx(0.35, abs=1e-6)

    assert _extract_float(r"HAZARD_EMA_ALPHA\s*=\s*([0-9.]+)f", java_text, "Java HAZARD_EMA_ALPHA") == pytest.approx(0.25, abs=1e-6)
    assert _extract_float(r"HAZARD_ENTER_THRESHOLD\s*=\s*([0-9.]+)f", java_text, "Java HAZARD_ENTER_THRESHOLD") == pytest.approx(0.55, abs=1e-6)
    assert _extract_float(r"HAZARD_EXIT_THRESHOLD\s*=\s*([0-9.]+)f", java_text, "Java HAZARD_EXIT_THRESHOLD") == pytest.approx(0.35, abs=1e-6)
    assert _extract_float(r"BBOX_EMA_ALPHA\s*=\s*([0-9.]+)f", java_text, "Java BBOX_EMA_ALPHA") == pytest.approx(0.35, abs=1e-6)

    assert _extract_float(r"hazardEmaAlpha:\s*Float\s*=\s*([0-9.]+)", swift_text, "Swift hazardEmaAlpha") == pytest.approx(0.25, abs=1e-6)
    assert _extract_float(r"hazardEnterThreshold:\s*Float\s*=\s*([0-9.]+)", swift_text, "Swift hazardEnterThreshold") == pytest.approx(0.55, abs=1e-6)
    assert _extract_float(r"hazardExitThreshold:\s*Float\s*=\s*([0-9.]+)", swift_text, "Swift hazardExitThreshold") == pytest.approx(0.35, abs=1e-6)
    assert _extract_float(r"bboxEmaAlpha:\s*Float\s*=\s*([0-9.]+)", swift_text, "Swift bboxEmaAlpha") == pytest.approx(0.35, abs=1e-6)

    # Analyze & Preview FPS bounds parity across Java and Swift
    for label, j_pat, s_pat, expected in (
        ("MIN_ANALYZE_FPS", r"MIN_ANALYZE_FPS\s*=\s*([0-9.]+)f", r"minAnalyzeFps:\s*Float\s*=\s*([0-9.]+)", 0.45),
        ("BASE_ANALYZE_FPS", r"BASE_ANALYZE_FPS\s*=\s*([0-9.]+)f", r"baseAnalyzeFps:\s*Float\s*=\s*([0-9.]+)", 1.25),
        ("MAX_ANALYZE_FPS", r"MAX_ANALYZE_FPS\s*=\s*([0-9.]+)f", r"maxAnalyzeFps:\s*Float\s*=\s*([0-9.]+)", 2.85),
        ("MIN_PREVIEW_FPS", r"MIN_PREVIEW_FPS\s*=\s*([0-9.]+)f", r"minPreviewFps:\s*Float\s*=\s*([0-9.]+)", 15.0),
        ("BASE_PREVIEW_FPS", r"BASE_PREVIEW_FPS\s*=\s*([0-9.]+)f", r"basePreviewFps:\s*Float\s*=\s*([0-9.]+)", 30.0),
        ("MAX_PREVIEW_FPS", r"MAX_PREVIEW_FPS\s*=\s*([0-9.]+)f", r"maxPreviewFps:\s*Float\s*=\s*([0-9.]+)", 60.0),
    ):
        assert _extract_float(j_pat, java_text, f"Java {label}") == pytest.approx(expected, abs=1e-6)
        assert _extract_float(s_pat, swift_text, f"Swift {label}") == pytest.approx(expected, abs=1e-6)

    # Unified 0.70 / 0.30 urgency weights extracted from Python, Java, and Swift
    py_w_m = re.search(r"([0-9.]+)\s*\*\s*float\(hazard_score\)\s*\+\s*([0-9.]+)\s*\*\s*float\(motion_delta\)", py_text)
    java_w_m = re.search(
        r"([0-9.]+)f\s*\*\s*clamp01\(smoothedHazard01\)\s*\+\s*([0-9.]+)f\s*\*\s*clamp01\(motionDelta01\)",
        java_text,
    )
    swift_w_m = re.search(
        r"([0-9.]+)\s*\*\s*clamp01\(smoothedHazard01\)\s*\+\s*([0-9.]+)\s*\*\s*clamp01\(motionDelta01\)",
        swift_text,
    )
    assert py_w_m and java_w_m and swift_w_m

    py_wh, py_wm = float(py_w_m.group(1)), float(py_w_m.group(2))
    java_wh, java_wm = float(java_w_m.group(1)), float(java_w_m.group(2))
    swift_wh, swift_wm = float(swift_w_m.group(1)), float(swift_w_m.group(2))

    assert (py_wh, py_wm) == pytest.approx((0.70, 0.30), abs=1e-6)
    assert (java_wh, java_wm) == pytest.approx((0.70, 0.30), abs=1e-6)
    assert (swift_wh, swift_wm) == pytest.approx((0.70, 0.30), abs=1e-6)

    # Numerical output parity between GuidedVisionOrchestrator.compute_adaptive_fps and Java/Swift formulation
    test_points = [
        (0.0, 0.0),
        (0.05, 0.05),
        (0.15, 0.15),
        (0.20, 0.0),
        (0.50, 0.20),
        (0.75, 0.40),
        (1.0, 1.0),
        (1.5, 2.0),
        (-0.2, 0.1),
    ]
    for min_fps, base_fps, max_fps in ((1.0, 15.0, 60.0), (0.45, 1.25, 2.85), (15.0, 30.0, 60.0)):
        orch = GuidedVisionOrchestrator(embed_dim=32, min_fps=min_fps, base_fps=base_fps, max_fps=max_fps)
        for haz, mot in test_points:
            py_fps = orch.compute_adaptive_fps(max(0.0, min(1.0, haz)), max(0.0, min(1.0, mot)))
            java_fps = _evaluate_mobile_adaptive_fps(haz, mot, min_fps, base_fps, max_fps, java_wh, java_wm)
            swift_fps = _evaluate_mobile_adaptive_fps(haz, mot, min_fps, base_fps, max_fps, swift_wh, swift_wm)
            assert py_fps == pytest.approx(java_fps, abs=1e-6)
            assert py_fps == pytest.approx(swift_fps, abs=1e-6)


def test_apple_pbxproj_registration_and_uuid_uniqueness() -> None:
    pbx_text = _read_text(APPLE_PBXPROJ)

    # Unique object definitions (top-level PBX objects with `isa = ...`)
    defs = re.findall(r"^\s*(A1[0-9A-F]{22})\s*=\s*\{isa\s*=", pbx_text, flags=re.MULTILINE)
    assert len(defs) > 0
    assert len(defs) == len(set(defs)), "Duplicate PBX object UUIDs found in project.pbxproj"

    # Explicit registration of ZoeGuidedVisionMathEngine.swift (82 / 83)
    assert re.search(
        r"A10000000000000000000082\s*=\s*\{isa = PBXFileReference;[^}]*path = ZoeGuidedVisionMathEngine\.swift;",
        pbx_text,
    ), "Missing PBXFileReference A10000000000000000000082 for ZoeGuidedVisionMathEngine.swift"
    assert re.search(
        r"A10000000000000000000083\s*=\s*\{isa = PBXBuildFile;\s*fileRef = A10000000000000000000082;\s*\};",
        pbx_text,
    ), "Missing PBXBuildFile A10000000000000000000083 referencing 82"

    # Linked in PBXGroup A10000000000000000000005 (Zoe)
    group_m = re.search(
        r"A10000000000000000000005\s*=\s*\{\s*isa = PBXGroup;\s*children = \((.*?)\);",
        pbx_text,
        flags=re.DOTALL,
    )
    assert group_m is not None and "A10000000000000000000082" in group_m.group(1), (
        "A10000000000000000000082 not linked in PBXGroup A10000000000000000000005"
    )

    # Linked in PBXSourcesBuildPhase A10000000000000000000009
    sources_m = re.search(
        r"A10000000000000000000009\s*=\s*\{\s*isa = PBXSourcesBuildPhase;.*?files = \((.*?)\);",
        pbx_text,
        flags=re.DOTALL,
    )
    assert sources_m is not None and "A10000000000000000000083" in sources_m.group(1), (
        "A10000000000000000000083 not linked in PBXSourcesBuildPhase A10000000000000000000009"
    )


def test_cpp_libtorch_reference_header_exports_expected_symbols() -> None:
    hpp_text = _read_text(COMPONENT_DIR / "zoe_quant_kd_ref.hpp")
    for symbol in (
        "quantize_dequantize_ste_cpp",
        "compute_hinton_kldiv_loss_cpp",
        "rmsnorm_cpp",
        "compute_giou_cpp",
    ):
        assert symbol in hpp_text, f"Missing expected C++ symbol {symbol} in zoe_quant_kd_ref.hpp"
