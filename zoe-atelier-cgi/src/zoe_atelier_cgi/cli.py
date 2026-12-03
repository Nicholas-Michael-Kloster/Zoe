"""Command-line entrypoint for zoe-atelier-cgi (verify, build, plates, viewer, all)."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

from .blender_scripts import generate_blender_scripts, validate_blender_script
from .constants import (
    CONSTITUTIONAL_FLAGS,
    CONTRACT_ID,
    COUNCIL_ROLES,
    DEFAULT_MORPHOGENESIS_DIR,
    POSE_PRESETS,
    PoseState,
    StudioAssembly,
)
from .exporters import export_all_static_artifacts, write_viewer_bundle
from .layer4_drapery import assemble_all_layers
from .morphogenesis_io import CANONICAL_LINK_NAMES, load_morphogenesis_bundle
from .plates import render_all_plates
from .provenance import (
    check_no_em_dash_or_ai_branding,
    seal_report,
    validate_constitutional_flags,
    verify_report_seal,
)


def _default_studio_root() -> Path:
    return Path(__file__).resolve().parents[2]


def _assemble_presets(
    morpho_dir: Path,
    preset_names: tuple[str, ...] = tuple(POSE_PRESETS.keys()),
) -> tuple[Any, dict[str, StudioAssembly]]:
    bundle = load_morphogenesis_bundle(morpho_dir)
    assemblies: dict[str, StudioAssembly] = {}
    for pname in preset_names:
        pose = PoseState.from_preset(pname)
        assemblies[pname] = assemble_all_layers(bundle, pose)
    return bundle, assemblies


def _build_report_payload(
    bundle: Any,
    assemblies: dict[str, StudioAssembly],
    exports_info: dict[str, Any] | None,
    blender_info: dict[str, Any] | None,
    plates_info: dict[str, Any] | None,
    viewer_info: dict[str, Any] | None,
) -> dict[str, Any]:
    poses_summary: dict[str, Any] = {}
    for pname, asm in assemblies.items():
        poses_summary[pname] = {
            "pose": asm.pose.to_dict(),
            "com_mm": asm.metrics["layer1"]["overall_com_mm"],
            "layer1": asm.metrics["layer1"],
            "layer2": asm.metrics["layer2"],
            "layer3": asm.metrics["layer3"],
            "layer4": asm.metrics["layer4"],
            "total_vertices": asm.metrics["total_vertices"],
            "total_triangles": asm.metrics["total_triangles"],
        }

    council_json = {
        k: {ck: (list(cv) if isinstance(cv, tuple) else cv) for ck, cv in v.items()}
        for k, v in COUNCIL_ROLES.items()
    }
    report = {
        "contract_id": CONTRACT_ID,
        "constitutional_flags": dict(CONSTITUTIONAL_FLAGS),
        "council_roles": council_json,
        "upstream_provenance": {
            "upstream_contract_id": bundle.upstream_contract_id,
            "source_mode": bundle.source_mode,
            "source_dir": str(bundle.source_dir),
            "upstream_report_sha256": bundle.upstream_report_sha256,
            "link_count": len(bundle.link_meshes_mm),
            "stage3_metrics": bundle.stage3_metrics,
        },
        "poses_evaluated": list(assemblies.keys()),
        "layer_metrics": poses_summary,
        "exports": exports_info or {},
        "blender_scripts": blender_info or {},
        "plates": plates_info or {},
        "viewer": viewer_info or {},
    }
    return seal_report(report)


def run_build(studio_root: Path, morpho_dir: Path) -> dict[str, Any]:
    bundle, assemblies = _assemble_presets(morpho_dir, ("contrapposto_flex",))
    asm_flex = assemblies["contrapposto_flex"]
    artifacts_dir = studio_root / "artifacts"
    exports_info = export_all_static_artifacts(asm_flex, artifacts_dir)
    blender_info = generate_blender_scripts(artifacts_dir / "blender")
    return {
        "mode": "build",
        "source_mode": bundle.source_mode,
        "exports": exports_info,
        "blender_scripts": blender_info,
    }


def run_plates(studio_root: Path, morpho_dir: Path) -> dict[str, Any]:
    _, assemblies = _assemble_presets(morpho_dir)
    plates_info = render_all_plates(
        assemblies,
        studio_root / "evidence",
        viewer_plates_dir=studio_root / "viewer" / "assets" / "plates",
    )
    return {"mode": "plates", "plates": plates_info}


def run_viewer(studio_root: Path, morpho_dir: Path) -> dict[str, Any]:
    bundle = load_morphogenesis_bundle(morpho_dir)
    viewer_info = write_viewer_bundle(bundle, studio_root / "viewer")
    return {"mode": "viewer", "viewer": viewer_info}


def run_all(studio_root: Path, morpho_dir: Path) -> dict[str, Any]:
    bundle, assemblies = _assemble_presets(morpho_dir)
    asm_flex = assemblies["contrapposto_flex"]

    artifacts_dir = studio_root / "artifacts"
    evidence_dir = studio_root / "evidence"
    viewer_dir = studio_root / "viewer"

    exports_info = export_all_static_artifacts(asm_flex, artifacts_dir)
    blender_info = generate_blender_scripts(artifacts_dir / "blender")
    plates_info = render_all_plates(
        assemblies,
        evidence_dir,
        viewer_plates_dir=viewer_dir / "assets" / "plates",
    )
    viewer_info = write_viewer_bundle(bundle, viewer_dir)

    sealed_report = _build_report_payload(
        bundle=bundle,
        assemblies=assemblies,
        exports_info=exports_info,
        blender_info=blender_info,
        plates_info=plates_info,
        viewer_info=viewer_info,
    )
    report_path = evidence_dir / "atelier-report.json"
    report_path.write_text(json.dumps(sealed_report, indent=2, ensure_ascii=True) + "\n", encoding="utf-8")

    return {
        "mode": "all",
        "report_path": str(report_path),
        "sha256": sealed_report["provenance"]["sha256"],
        "exports": exports_info,
        "blender_scripts": blender_info,
        "plates": plates_info,
        "viewer": viewer_info,
    }


def run_verify(studio_root: Path, morpho_dir: Path) -> dict[str, Any]:
    validate_constitutional_flags(CONSTITUTIONAL_FLAGS)
    bundle = load_morphogenesis_bundle(morpho_dir)
    if set(bundle.link_meshes_mm.keys()) != set(CANONICAL_LINK_NAMES):
        raise ValueError("Missing canonical upstream links in MorphogenesisInputBundle")

    asm_flex = assemble_all_layers(bundle, PoseState.from_preset("contrapposto_flex"))
    l1m = asm_flex.metrics["layer1"]
    l2m = asm_flex.metrics["layer2"]
    l3m = asm_flex.metrics["layer3"]
    l4m = asm_flex.metrics["layer4"]

    if not l1m["all_watertight"]:
        raise ValueError("Layer 1 failed watertight verification")
    if not l2m["all_watertight"] or l2m["max_volume_rel_error"] > 0.03:
        raise ValueError("Layer 2 failed watertight or volume conservation check")
    if not l3m["all_watertight"] or l3m["min_clearance_mm"] < 1.0:
        raise ValueError("Layer 3 failed watertight or clearance >= 1.0 mm check")
    if l4m["min_clearance_mm"] < 1.5 or l4m["fold_energy_ratio"] <= 0.0:
        raise ValueError("Layer 4 failed clearance >= 1.5 mm or fold energy check")

    blender_dir = studio_root / "artifacts" / "blender"
    blender_checks: dict[str, Any] = {}
    for fname in ("blender_studio_scene.py", "blender_render_plates.py"):
        fpath = blender_dir / fname
        if fpath.is_file():
            blender_checks[fname] = validate_blender_script(fpath)

    report_path = studio_root / "evidence" / "atelier-report.json"
    report_verified: bool | None = None
    if report_path.is_file():
        report_data = json.loads(report_path.read_text(encoding="utf-8"))
        report_verified = verify_report_seal(report_data)
        if not report_verified:
            raise ValueError(f"Sealed report verification failed: {report_path}")

    violations = check_no_em_dash_or_ai_branding(
        {"contract_id": CONTRACT_ID, "constitutional_flags": dict(CONSTITUTIONAL_FLAGS)}
    )
    if violations:
        raise ValueError(f"Hygiene violations: {violations}")

    return {
        "mode": "verify",
        "verified": True,
        "source_mode": bundle.source_mode,
        "layer1_parts": l1m["part_count"],
        "layer2_parts": l2m["part_count"],
        "layer2_max_vol_err": l2m["max_volume_rel_error"],
        "layer3_min_clearance_mm": l3m["min_clearance_mm"],
        "layer4_min_clearance_mm": l4m["min_clearance_mm"],
        "blender_scripts_checked": list(blender_checks.keys()),
        "report_seal_verified": report_verified,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Zoe Da Vinci 4-Layer Atelier CGI Studio CLI")
    parser.add_argument(
        "command",
        choices=["verify", "build", "plates", "viewer", "all"],
        help="Pipeline stage to execute",
    )
    parser.add_argument(
        "--root",
        type=Path,
        default=_default_studio_root(),
        help="Path to zoe-atelier-cgi root directory",
    )
    parser.add_argument(
        "--morphogenesis-dir",
        type=Path,
        default=DEFAULT_MORPHOGENESIS_DIR,
        help="Read-only path to zoe-morphogenesis directory",
    )
    args = parser.parse_args(argv)

    dispatch = {
        "verify": run_verify,
        "build": run_build,
        "plates": run_plates,
        "viewer": run_viewer,
        "all": run_all,
    }
    result = dispatch[args.command](args.root, args.morphogenesis_dir)
    print(json.dumps(result, indent=2, ensure_ascii=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
