"""Command-line interface for Zoe Morphogenesis (zoe-morphogenesis/v1)."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

from .cad_4d import MorphogenesisParams, MorphologyAssembly, generate_morphology
from .constants import CONSTITUTIONAL_FLAGS, CONTRACT_ID, COUNCIL_ROLES, load_dorothy_cranial_envelope
from .exporters import (
    export_3mf,
    export_binary_stl,
    export_cadquery_step_recipe,
    export_dxf_flexure_pattern,
    export_mujoco_xml,
    export_obj,
    export_openscad,
    export_urdf,
)
from .literature import PUBLIC_LITERATURE_REGISTRY, validate_literature_registry
from .metacog_bridge import compute_theorem15_consensus
from .plates import generate_all_plates
from .provenance import compute_cnsa2_digests, seal_report
from .sensorimotor import run_sensorimotor_suite
from .tensegrity import verify_tensegrity_and_auxetic_sympy


def _default_package_root() -> Path:
    return Path(__file__).resolve().parents[2]


def build_stage_assemblies(dorothy_envelope: dict[str, Any] | None = None) -> list[MorphologyAssembly]:
    """Generate deterministic developmental morphology assemblies across stages 0..3."""
    env = dorothy_envelope if dorothy_envelope is not None else load_dorothy_cranial_envelope()
    stage_configs = [
        MorphogenesisParams(stage=0, stage_t=0.0, stimulus_thermal=0.10, stimulus_photonic=0.10, stimulus_hydration=0.10, stimulus_load_n=0.5),
        MorphogenesisParams(stage=1, stage_t=1.0 / 3.0, stimulus_thermal=0.35, stimulus_photonic=0.30, stimulus_hydration=0.25, stimulus_load_n=1.0),
        MorphogenesisParams(stage=2, stage_t=2.0 / 3.0, stimulus_thermal=0.60, stimulus_photonic=0.55, stimulus_hydration=0.45, stimulus_load_n=1.4),
        MorphogenesisParams(stage=3, stage_t=1.0, stimulus_thermal=0.80, stimulus_photonic=0.72, stimulus_hydration=0.65, stimulus_load_n=1.6),
    ]
    return [generate_morphology(cfg, dorothy_envelope=env) for cfg in stage_configs]


def export_artifacts_bundle(assembly: MorphologyAssembly, artifacts_dir: Path) -> dict[str, Any]:
    """Export all open CAD and robotics formats into artifacts_dir."""
    artifacts_dir.mkdir(parents=True, exist_ok=True)
    meshes_dir = artifacts_dir / "meshes"

    stl_info = export_binary_stl(assembly, artifacts_dir / "zoe_body.stl", per_part_dir=meshes_dir)
    obj_info = export_obj(assembly, artifacts_dir / "zoe_body.obj")
    threemf_info = export_3mf(assembly, artifacts_dir / "zoe_body.3mf")
    scad_info = export_openscad(assembly.params, assembly, artifacts_dir / "zoe_body.scad")
    dxf_info = export_dxf_flexure_pattern(assembly.params, artifacts_dir / "zoe_flexures.dxf")
    urdf_info = export_urdf(assembly, "meshes", artifacts_dir / "zoe_body.urdf")
    mjcf_info = export_mujoco_xml(assembly, "meshes", artifacts_dir / "zoe_body_mujoco.xml")
    cq_info = export_cadquery_step_recipe(assembly.params, artifacts_dir / "cadquery_step_recipe.py")

    return {
        "stl": stl_info,
        "obj": obj_info,
        "threemf": threemf_info,
        "openscad": scad_info,
        "dxf": dxf_info,
        "urdf": urdf_info,
        "mujoco": mjcf_info,
        "cadquery_recipe": cq_info,
    }


def run_verify() -> dict[str, Any]:
    """Fast verification of constitution, SymPy proofs, MNI152 envelope, literature, and sensorimotor."""
    envelope = load_dorothy_cranial_envelope()
    sympy_proofs = verify_tensegrity_and_auxetic_sympy()
    lit_check = validate_literature_registry()
    sim_check = run_sensorimotor_suite(include_traces=False)
    t15 = compute_theorem15_consensus([0.82, 0.78, 0.85])
    assy3 = generate_morphology(
        MorphogenesisParams(stage=3, stage_t=1.0, stimulus_thermal=0.80, stimulus_photonic=0.72, stimulus_hydration=0.65, stimulus_load_n=1.6),
        dorothy_envelope=envelope,
    )

    ok = bool(
        CONSTITUTIONAL_FLAGS["advisory_only"] is True
        and CONSTITUTIONAL_FLAGS["clinical_action_authorized"] is False
        and CONSTITUTIONAL_FLAGS["cloud_tokens_used"] == 0
        and CONSTITUTIONAL_FLAGS["external_actions"] == 0
        and sympy_proofs["all_verified"]
        and lit_check["passed"]
        and sim_check["all_passed"]
        and assy3.metrics["all_parts_watertight"]
        and abs(t15["brier_decomposition_residual"]) < 1e-12
    )

    payload = {
        "ok": ok,
        "contract_id": CONTRACT_ID,
        "constitutional_flags": dict(CONSTITUTIONAL_FLAGS),
        "dorothy_envelope_source": envelope["source"],
        "sympy_all_verified": sympy_proofs["all_verified"],
        "stage3_watertight": assy3.metrics["all_parts_watertight"],
        "stage3_parts": assy3.metrics["part_count"],
        "literature_passed": lit_check["passed"],
        "literature_entries": lit_check["entry_count"],
        "sensorimotor_passed": sim_check["all_passed"],
        "sensorimotor_scenarios": sim_check["passed_count"],
    }
    payload["provenance"] = compute_cnsa2_digests(payload)
    return payload


def run_full_suite(package_root: str | Path | None = None) -> dict[str, Any]:
    """Run complete CAD export, simulation, visual plates, and CNSA 2.0 sealed report."""
    root = Path(package_root) if package_root is not None else _default_package_root()
    artifacts_dir = root / "artifacts"
    evidence_dir = root / "evidence"

    envelope = load_dorothy_cranial_envelope()
    stages = build_stage_assemblies(dorothy_envelope=envelope)
    stage3 = stages[-1]
    exports_info = export_artifacts_bundle(stage3, artifacts_dir)
    sympy_proofs = verify_tensegrity_and_auxetic_sympy()
    lit_check = validate_literature_registry()
    sim_results = run_sensorimotor_suite(include_traces=True)
    plates_info = generate_all_plates(
        stages=stages,
        sim_results=sim_results,
        sympy_proofs=sympy_proofs,
        evidence_dir=evidence_dir,
    )

    # Compact scenario summary without duplicating large telemetry arrays inside the sealed JSON
    compact_scenarios = {
        name: {k: v for k, v in sc.items() if k != "telemetry"}
        for name, sc in sim_results["scenarios"].items()
    }
    stage_summaries = [
        {
            "stage": a.params.stage,
            "stage_t": round(float(a.params.stage_t), 6),
            "stimulus_activation_phi": round(float(a.metrics["stimulus_activation_phi"]), 6),
            "stage_scale_factor": round(float(a.metrics["stage_scale_factor"]), 6),
            "all_parts_watertight": bool(a.metrics["all_parts_watertight"]),
            "total_vertices": int(a.metrics["total_vertices"]),
            "total_triangles": int(a.metrics["total_triangles"]),
            "total_signed_volume_mm3": round(float(a.metrics["total_signed_volume_mm3"]), 4),
            "total_surface_area_mm2": round(float(a.metrics["total_surface_area_mm2"]), 4),
            "total_mass_kg": round(float(a.metrics["total_mass_kg"]), 6),
            "auxetic_poisson_nu_eff": round(float(a.metrics["auxetic_poisson_nu_eff"]), 6),
            "spine_curvature_inv_mm": round(float(a.metrics["spine_curvature_inv_mm"]), 6),
            "morphogenetic_curvature_delta_inv_mm": round(float(a.metrics["morphogenetic_curvature_delta_inv_mm"]), 6),
            "tensegrity_residual_frobenius": float(a.metrics["tensegrity_residual_frobenius"]),
        }
        for a in stages
    ]

    report_body = {
        "contract_id": CONTRACT_ID,
        "council_roles": {k: dict(v) for k, v in COUNCIL_ROLES.items()},
        "constitutional_flags": dict(CONSTITUTIONAL_FLAGS),
        "dorothy_envelope": envelope,
        "sympy_proofs": sympy_proofs,
        "cad_stages": stage_summaries,
        "stage3_metrics": stage3.metrics,
        "artifacts": {
            "directory": "artifacts",
            "combined_stl": "artifacts/zoe_body.stl",
            "obj": "artifacts/zoe_body.obj",
            "mtl": "artifacts/zoe_body.mtl",
            "threemf": "artifacts/zoe_body.3mf",
            "openscad": "artifacts/zoe_body.scad",
            "dxf": "artifacts/zoe_flexures.dxf",
            "urdf": "artifacts/zoe_body.urdf",
            "mujoco_xml": "artifacts/zoe_body_mujoco.xml",
            "cadquery_step_recipe": "artifacts/cadquery_step_recipe.py",
            "triangle_count": exports_info["stl"]["triangle_count"],
            "urdf_link_count": exports_info["urdf"]["link_count"],
            "mujoco_actuator_count": exports_info["mujoco"]["actuator_count"],
            "mujoco_sensor_count": exports_info["mujoco"]["sensor_count"],
        },
        "sensorimotor_suite": {
            "integrator": sim_results["integrator"],
            "dt_s": sim_results["dt_s"],
            "duration_s": sim_results["duration_s"],
            "steps_per_episode": sim_results["steps_per_episode"],
            "dof_count": sim_results["dof_count"],
            "all_passed": sim_results["all_passed"],
            "passed_count": sim_results["passed_count"],
            "total_scenarios": sim_results["total_scenarios"],
            "external_actions": 0,
            "cloud_tokens_used": 0,
            "scenarios": compact_scenarios,
        },
        "literature_validation": lit_check,
        "literature_registry": list(PUBLIC_LITERATURE_REGISTRY),
        "plates": {
            "png": [f"evidence/{Path(p).name}" for p in plates_info["png_plates"]],
            "svg": [f"evidence/{Path(p).name}" for p in plates_info["svg_plates"]],
        },
    }

    sealed_report = seal_report(report_body)
    evidence_dir.mkdir(parents=True, exist_ok=True)
    report_path = evidence_dir / "morphogenesis-report.json"
    report_path.write_text(
        json.dumps(sealed_report, indent=2, sort_keys=True, ensure_ascii=True) + "\n",
        encoding="utf-8",
    )
    return sealed_report


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="zoe-morphogenesis",
        description="Zoe 3D/4D CAD morphogenesis and Body-to-Mind Creative Intelligence CLI",
    )
    parser.add_argument(
        "command",
        nargs="?",
        default="verify",
        choices=["build", "sim", "verify", "all"],
        help="Subcommand to execute (default: verify)",
    )
    parser.add_argument(
        "--out-dir",
        type=Path,
        default=None,
        help="Override package output root (defaults to zoe-morphogenesis root)",
    )
    args = parser.parse_args(argv)
    root = args.out_dir if args.out_dir is not None else _default_package_root()

    if args.command == "verify":
        res = run_verify()
        print(json.dumps(res, indent=2, sort_keys=True))
        return 0 if res["ok"] else 1

    if args.command == "build":
        stages = build_stage_assemblies()
        info = export_artifacts_bundle(stages[-1], root / "artifacts")
        print(json.dumps({"ok": True, "contract_id": CONTRACT_ID, "constitutional_flags": dict(CONSTITUTIONAL_FLAGS), "exports": info}, indent=2))
        return 0

    if args.command == "sim":
        sim = run_sensorimotor_suite(include_traces=False)
        print(json.dumps(sim, indent=2, sort_keys=True))
        return 0 if sim["all_passed"] else 1

    report = run_full_suite(root)
    print(
        json.dumps(
            {
                "ok": bool(report["sensorimotor_suite"]["all_passed"] and report["literature_validation"]["passed"]),
                "contract_id": CONTRACT_ID,
                "report": str(root / "evidence" / "morphogenesis-report.json"),
                "provenance": report["provenance"],
            },
            indent=2,
            sort_keys=True,
        )
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
