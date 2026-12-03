"""Black-box acceptance tests for M1: constants, tensegrity, 4D CAD, and exporters."""

from __future__ import annotations

import ast
import dataclasses
import inspect
import math
import struct
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path

import numpy as np
import pytest


def _check_balanced_delimiters(text: str) -> bool:
    """Verify balanced (), [], {} outside comments and double-quoted strings."""
    pairs = {"(": ")", "[": "]", "{": "}"}
    closing = {v: k for k, v in pairs.items()}
    stack: list[str] = []
    in_string = False
    in_line_comment = False
    in_block_comment = False
    i = 0
    n = len(text)
    while i < n:
        ch = text[i]
        nxt = text[i + 1] if i + 1 < n else ""
        if in_line_comment:
            if ch == "\n":
                in_line_comment = False
        elif in_block_comment:
            if ch == "*" and nxt == "/":
                in_block_comment = False
                i += 1
        elif in_string:
            if ch == "\\" and i + 1 < n:
                i += 1
            elif ch == '"':
                in_string = False
        else:
            if ch == "/" and nxt == "/":
                in_line_comment = True
                i += 1
            elif ch == "/" and nxt == "*":
                in_block_comment = True
                i += 1
            elif ch == '"':
                in_string = True
            elif ch in pairs:
                stack.append(ch)
            elif ch in closing:
                if not stack or stack[-1] != closing[ch]:
                    return False
                stack.pop()
        i += 1
    return not stack and not in_string and not in_block_comment


def test_dorothy_mni152_envelope_load_and_fallback(repo_root: Path, tmp_path: Path) -> None:
    from zoe_morphogenesis.constants import (
        DOROTHY_MNI152_FALLBACK,
        load_dorothy_cranial_envelope,
    )

    live_env = load_dorothy_cranial_envelope(repo_root)
    fallback_env = load_dorothy_cranial_envelope(tmp_path)

    for env in (live_env, fallback_env):
        assert isinstance(env, dict)
        span = env.get("span_mm") or env.get("bounds_span_mm") or env.get("extent_mm")
        assert span is not None, f"Missing span_mm in envelope: {env.keys()}"
        assert len(span) == 3
        assert np.all(np.isfinite(span))
        assert np.all(np.asarray(span, dtype=float) > 50.0)

    fb_span = DOROTHY_MNI152_FALLBACK.get("span_mm") or DOROTHY_MNI152_FALLBACK.get("bounds_span_mm")
    assert fb_span is not None
    assert np.allclose(np.asarray(fb_span, dtype=float), [137.01, 174.34, 128.43], atol=1.5)


@pytest.mark.parametrize(
    "kwargs",
    [
        {"cranial_scale": 0.0},
        {"cranial_scale": -0.5},
        {"cranial_scale": float("nan")},
        {"cranial_scale": float("inf")},
        {"stimulus_load_n": -0.1},
        {"stimulus_load_n": float("inf")},
        {"stimulus_thermal": -0.01},
        {"stimulus_thermal": 1.01},
        {"stimulus_thermal": float("nan")},
        {"stimulus_photonic": -0.5},
        {"stimulus_photonic": 1.5},
        {"stimulus_hydration": -0.2},
        {"stimulus_hydration": 1.2},
        {"stimulus_hydration": float("-inf")},
        {"stage": -1},
        {"stage": 4},
        {"stage_t": -0.01},
        {"stage_t": 1.05},
        {"stage_t": float("nan")},
    ],
)
def test_morphogenesis_params_strict_validation(kwargs: dict) -> None:
    from zoe_morphogenesis.cad_4d import MorphogenesisParams

    with pytest.raises((ValueError, TypeError)):
        MorphogenesisParams(**kwargs)


def test_tensegrity_equilibrium_and_sympy_proofs() -> None:
    import zoe_morphogenesis.tensegrity as tensegrity

    sympy_res = tensegrity.verify_tensegrity_and_auxetic_sympy()
    assert isinstance(sympy_res, dict)
    # Must report verification passed for both tensegrity equilibrium and auxetic ratio
    for key, val in sympy_res.items():
        if "verified" in key or "passed" in key or "valid" in key or key == "ok":
            assert val is True, f"SymPy check failed for {key}: {val}"
    if "verified" in sympy_res:
        assert sympy_res["verified"] is True

    # Locate numeric tensegrity equilibrium solver/builder
    candidate_names = (
        "solve_tensegrity_equilibrium",
        "solve_icosahedral_tensegrity",
        "build_icosahedral_tensegrity",
        "compute_tensegrity_equilibrium",
        "icosahedral_tensegrity",
    )
    fn = None
    for name in candidate_names:
        if hasattr(tensegrity, name):
            fn = getattr(tensegrity, name)
            break
    assert fn is not None, f"No public tensegrity solver found among {candidate_names}"

    sig = inspect.signature(fn)
    res = fn() if len(sig.parameters) == 0 else fn(60.0) if "radius" in str(sig.parameters).lower() else fn()

    if isinstance(res, dict):
        nodes = np.asarray(res.get("nodes", res.get("positions")), dtype=float)
        struts = res["struts"]
        cables = res["cables"]
        Q = np.asarray(res.get("stress_matrix", res.get("Q")), dtype=float)
        q_s = float(res.get("q_strut", res.get("q_s")))
        q_c = float(res.get("q_cable", res.get("q_c")))
    else:
        nodes = np.asarray(
            res.nodes_mm if hasattr(res, "nodes_mm") else (res.nodes if hasattr(res, "nodes") else res.positions),
            dtype=float,
        )
        struts = res.struts
        cables = res.cables
        Q = np.asarray(
            res.force_density_matrix
            if hasattr(res, "force_density_matrix")
            else (res.stress_matrix if hasattr(res, "stress_matrix") else res.Q),
            dtype=float,
        )
        q_s = float(res.q_strut if hasattr(res, "q_strut") else res.q_s)
        q_c = float(res.q_cable if hasattr(res, "q_cable") else res.q_c)

    assert nodes.shape == (12, 3)
    assert len(struts) == 6
    assert len(cables) == 24
    assert Q.shape == (12, 12)
    assert q_s < 0.0 and q_c > 0.0
    assert math.isclose(q_s / q_c, -1.5, rel_tol=1e-12, abs_tol=1e-12)

    residual = float(np.linalg.norm(Q @ nodes, ord="fro"))
    assert residual < 1e-11, f"Tensegrity equilibrium residual {residual} >= 1e-11"


def test_cad_4d_watertight_manifold_and_morphing_delta(
    default_params, morphed_params, dorothy_envelope
) -> None:
    from zoe_morphogenesis.cad_4d import generate_morphology
    from zoe_morphogenesis.exporters import verify_mesh_manifold

    asm_base = generate_morphology(default_params, dorothy_envelope=dorothy_envelope)
    asm_morph = generate_morphology(morphed_params, dorothy_envelope=dorothy_envelope)

    parts_base = asm_base.parts
    parts_morph = asm_morph.parts
    assert len(parts_base) >= 7
    assert len(parts_morph) >= 7

    expected_part_substrings = {
        "cranial_sensor_bay",
        "tensegrity_core_struts",
        "tensegrity_cables",
        "auxetic_4d_thorax_shell",
        "compliant_spine_flexures",
        "soft_gripper_limbs",
        "acoustic_resonator_44",
    }
    names_base = {p.name for p in parts_base}
    for req in expected_part_substrings:
        assert any(req in n for n in names_base), f"Missing required assembly part '{req}' in {names_base}"

    total_vol_base = 0.0
    total_vol_morph = 0.0
    for part in parts_base:
        assert part.vertices.ndim == 2 and part.vertices.shape[1] == 3
        assert part.faces.ndim == 2 and part.faces.shape[1] == 3
        assert part.normals.shape == (part.faces.shape[0], 3)
        report = verify_mesh_manifold(part.vertices, part.faces)
        assert report["finite_coords"] is True
        assert report["valid_indices"] is True
        assert report["non_degenerate_area"] is True
        assert report["edge_manifold_closed"] is True, f"Part {part.name} is not closed manifold: {report}"
        assert report["signed_volume_mm3"] > 0.0, f"Part {part.name} has non-positive volume"
        assert report["surface_area_mm2"] > 0.0
        assert isinstance(report["euler_characteristic"], (int, np.integer))
        total_vol_base += float(report["signed_volume_mm3"])

    for part in parts_morph:
        report = verify_mesh_manifold(part.vertices, part.faces)
        assert report["edge_manifold_closed"] is True
        assert report["signed_volume_mm3"] > 0.0
        total_vol_morph += float(report["signed_volume_mm3"])

    # Verify 4D developmental morphing produces measurable non-zero physical transformation
    assert not math.isclose(total_vol_base, total_vol_morph, rel_tol=1e-4)

    # Verify auxetic negative Poisson ratio is tracked and negative under stimulus
    metrics_morph = getattr(asm_morph, "metrics", {})
    aux_nu = None
    for k in (
        "auxetic_poisson_nu_eff",
        "auxetic_poisson_ratio",
        "auxetic_nu_eff",
        "poisson_ratio_eff",
        "nu_eff",
    ):
        if k in metrics_morph:
            aux_nu = float(metrics_morph[k])
            break
    if aux_nu is None and hasattr(asm_morph, "auxetic_poisson_ratio"):
        aux_nu = float(getattr(asm_morph, "auxetic_poisson_ratio"))
    assert aux_nu is not None, f"Missing auxetic Poisson ratio metric in {metrics_morph.keys()}"
    assert aux_nu < 0.0, f"Expected negative auxetic Poisson ratio, got {aux_nu}"


def test_all_cad_and_robotics_exporters(
    morphed_params, dorothy_envelope, export_dir: Path
) -> None:
    from zoe_morphogenesis.cad_4d import generate_morphology
    from zoe_morphogenesis.exporters import (
        export_3mf,
        export_binary_stl,
        export_cadquery_step_recipe,
        export_dxf_flexure_pattern,
        export_mujoco_xml,
        export_obj,
        export_openscad,
        export_urdf,
    )

    asm = generate_morphology(morphed_params, dorothy_envelope=dorothy_envelope)
    expected_tris = sum(int(p.faces.shape[0]) for p in asm.parts)

    # 1. Binary STL
    stl_path = export_dir / "zoe_body.stl"
    export_binary_stl(asm, stl_path)
    raw_stl = stl_path.read_bytes()
    assert len(raw_stl) >= 84
    assert not raw_stl[:80].lstrip().lower().startswith(b"solid"), "Binary STL header must not start with 'solid'"
    tri_count = struct.unpack("<I", raw_stl[80:84])[0]
    assert tri_count == expected_tris
    assert len(raw_stl) == 84 + 50 * tri_count

    # 2. Wavefront OBJ + MTL
    obj_path = export_dir / "zoe_body.obj"
    export_obj(asm, obj_path)
    obj_txt = obj_path.read_text(encoding="utf-8")
    mtl_path = export_dir / "zoe_body.mtl"
    assert mtl_path.exists()
    assert "mtllib " in obj_txt
    assert "usemtl " in obj_txt
    assert obj_txt.count("\nv ") >= sum(int(p.vertices.shape[0]) for p in asm.parts)
    assert obj_txt.count("\nf ") == expected_tris

    # 3. 3MF OPC ZIP package
    threemf_path = export_dir / "zoe_body.3mf"
    export_3mf(asm, threemf_path)
    with zipfile.ZipFile(threemf_path, "r") as zf:
        names = set(zf.namelist())
        assert "[Content_Types].xml" in names
        assert "_rels/.rels" in names
        assert "3D/3dmodel.model" in names
        for zname in names:
            if zname.endswith(".xml") or zname.endswith(".rels") or zname.endswith(".model"):
                ET.fromstring(zf.read(zname))
        model_root = ET.fromstring(zf.read("3D/3dmodel.model"))
        assert model_root.attrib.get("unit") == "millimeter"
        model_xml_text = zf.read("3D/3dmodel.model").decode("utf-8")
        assert "basematerials" in model_xml_text
        assert "<object" in model_xml_text
        assert "<build>" in model_xml_text

    # 4. OpenSCAD
    scad_path = export_dir / "zoe_body.scad"
    export_openscad(morphed_params, asm, scad_path)
    scad_txt = scad_path.read_text(encoding="utf-8")
    for token in (
        "stage_t",
        "stim_thermal",
        "stim_photonic",
        "stim_hydration",
        "auxetic_theta_deg",
        "tensegrity_radius_mm",
        "module auxetic_reentrant_cell",
        "module tensegrity_icosa_core",
        "module compliant_flexure_joint",
        "module soft_tendon_limb",
        "module zoe_4d_body",
    ):
        assert token in scad_txt, f"Missing OpenSCAD token '{token}'"
    assert _check_balanced_delimiters(scad_txt), "Unbalanced delimiters in OpenSCAD script"

    # 5. DXF R12 flexure pattern
    dxf_path = export_dir / "zoe_flexures.dxf"
    export_dxf_flexure_pattern(morphed_params, dxf_path)
    dxf_txt = dxf_path.read_text(encoding="utf-8")
    for token in ("SECTION", "HEADER", "ENTITIES", "ENDSEC", "EOF"):
        assert token in dxf_txt
    assert ("LINE" in dxf_txt) or ("POLYLINE" in dxf_txt)

    # Export individual part STLs under export_dir/meshes for URDF & MuJoCo
    meshes_dir = export_dir / "meshes"
    meshes_dir.mkdir(parents=True, exist_ok=True)
    for part in asm.parts:
        single_asm = dataclasses.replace(asm, parts=[part], metrics={})
        export_binary_stl(single_asm, meshes_dir / f"{part.name}.stl")

    # 6. URDF
    urdf_path = export_dir / "zoe_body.urdf"
    export_urdf(asm, "meshes", urdf_path)
    urdf_root = ET.fromstring(urdf_path.read_text(encoding="utf-8"))
    assert urdf_root.tag == "robot"
    assert urdf_root.attrib.get("name") == "zoe_morphogenesis_body"
    mesh_elems = urdf_root.findall(".//mesh")
    assert len(mesh_elems) > 0
    for me in mesh_elems:
        assert me.attrib.get("scale") == "0.001 0.001 0.001"
        fname = me.attrib["filename"]
        assert (export_dir / fname).exists(), f"Missing URDF mesh STL: {fname}"
    inertials = urdf_root.findall(".//inertial")
    assert len(inertials) > 0
    for inert in inertials:
        mass_val = float(inert.find("mass").attrib["value"])
        assert mass_val > 0.0
        inertia_el = inert.find("inertia")
        for axis in ("ixx", "iyy", "izz"):
            assert float(inertia_el.attrib[axis]) > 0.0
    joints = urdf_root.findall("./joint")
    assert any(j.attrib.get("type") == "revolute" for j in joints)

    # 7. MuJoCo XML
    mj_path = export_dir / "zoe_body_mujoco.xml"
    export_mujoco_xml(asm, "meshes", mj_path)
    mj_root = ET.fromstring(mj_path.read_text(encoding="utf-8"))
    assert mj_root.tag == "mujoco"
    assert mj_root.attrib.get("model") == "zoe_morphogenesis_4d"
    compiler = mj_root.find("compiler")
    assert compiler is not None and compiler.attrib.get("angle") == "radian"
    mj_meshes = mj_root.findall("./asset/mesh")
    assert len(mj_meshes) > 0
    meshdir = compiler.attrib.get("meshdir", "")
    for mm in mj_meshes:
        assert mm.attrib.get("scale") == "0.001 0.001 0.001"
        target = (export_dir / meshdir / mm.attrib["file"]).resolve()
        assert target.exists(), f"Missing MuJoCo mesh STL: {target}"
    assert mj_root.find("tendon") is not None
    assert mj_root.find("actuator") is not None
    sensor_el = mj_root.find("sensor")
    assert sensor_el is not None
    sensor_tags = {child.tag for child in sensor_el}
    for req_sensor in ("jointpos", "jointvel", "touch", "accelerometer", "tendonpos"):
        assert req_sensor in sensor_tags, f"Missing MuJoCo sensor tag '{req_sensor}'"

    # 8. Optional CadQuery STEP recipe
    cq_path = export_dir / "cadquery_step_recipe.py"
    export_cadquery_step_recipe(morphed_params, cq_path)
    ast.parse(cq_path.read_text(encoding="utf-8"), filename=str(cq_path))
