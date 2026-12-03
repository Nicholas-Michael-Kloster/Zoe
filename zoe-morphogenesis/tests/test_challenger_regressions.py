"""Gate 2 challenger boundary, reference-differential, and regression tests."""

from __future__ import annotations

import hashlib
import itertools
import json
import math
import struct
import time
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path

import numpy as np
import pytest


def _independent_mesh_metrics(verts: np.ndarray, tris: np.ndarray) -> dict[str, float | int | bool]:
    """Independent reference calculation of signed volume, Euler characteristic, and closure."""
    v0 = verts[tris[:, 0]]
    v1 = verts[tris[:, 1]]
    v2 = verts[tris[:, 2]]
    signed_vol = float(np.sum(np.sum(v0 * np.cross(v1, v2), axis=1)) / 6.0)

    directed_counts: dict[tuple[int, int], int] = {}
    undirected: set[tuple[int, int]] = set()
    for a, b, c in tris:
        ia, ib, ic = int(a), int(b), int(c)
        for u, v in ((ia, ib), (ib, ic), (ic, ia)):
            directed_counts[(u, v)] = directed_counts.get((u, v), 0) + 1
            undirected.add((min(u, v), max(u, v)))

    closed = all(cnt == 1 for cnt in directed_counts.values()) and all(
        (v, u) in directed_counts for (u, v) in directed_counts
    )
    euler = len(verts) - len(undirected) + len(tris)
    return {
        "vertices": len(verts),
        "faces": len(tris),
        "euler": euler,
        "signed_volume_mm3": signed_vol,
        "closed": closed,
    }


def test_boundary_extreme_parameter_sweeps_watertight_and_auxetic(dorothy_envelope) -> None:
    from zoe_morphogenesis.cad_4d import MorphogenesisParams, generate_morphology
    from zoe_morphogenesis.exporters import verify_mesh_manifold
    from zoe_morphogenesis.tensegrity import auxetic_poisson_ratio

    stage_pairs = [(0, 0.0), (3, 1.0), (0, 1.0), (3, 0.0)]
    for (st, st_t), th, ph, hy, ld, sc in itertools.product(
        stage_pairs,
        (0.0, 1.0),
        (0.0, 1.0),
        (0.0, 1.0),
        (0.0, 50.0),
        (0.5, 1.8),
    ):
        params = MorphogenesisParams(
            stage=st,
            stage_t=st_t,
            stimulus_thermal=th,
            stimulus_photonic=ph,
            stimulus_hydration=hy,
            stimulus_load_n=ld,
            cranial_scale=sc,
        )
        asm = generate_morphology(params, dorothy_envelope=dorothy_envelope)
        assert asm.metrics["auxetic_poisson_nu_eff"] < 0.0
        for part in asm.parts:
            rep = verify_mesh_manifold(part.vertices, part.faces)
            assert rep["finite_coords"] is True
            assert rep["valid_indices"] is True
            assert rep["non_degenerate_area"] is True
            assert rep["edge_manifold_closed"] is True
            assert rep["signed_volume_mm3"] > 0.0
            assert rep["is_watertight"] is True

    # Continuous re-entrant auxetic band check
    for theta in np.linspace(-math.pi / 3.0 + 1e-4, -1e-4, 50):
        assert auxetic_poisson_ratio(float(theta), h_over_l=1.6) < 0.0


def test_reference_differential_stl_3mf_and_cnsa2_hashes(package_root: Path) -> None:
    report_path = package_root / "evidence" / "morphogenesis-report.json"
    report = json.loads(report_path.read_text(encoding="utf-8"))
    s3 = report["stage3_metrics"]

    # Independent binary STL signed volume & triangle count check
    stl_bytes = (package_root / "artifacts" / "zoe_body.stl").read_bytes()
    tri_count = struct.unpack("<I", stl_bytes[80:84])[0]
    assert tri_count == s3["total_triangles"]
    assert len(stl_bytes) == 84 + 50 * tri_count

    raw_verts = np.empty((tri_count * 3, 3), dtype=np.float64)
    offset = 84
    for i in range(tri_count):
        vals = struct.unpack_from("<12fH", stl_bytes, offset)
        raw_verts[3 * i] = vals[3:6]
        raw_verts[3 * i + 1] = vals[6:9]
        raw_verts[3 * i + 2] = vals[9:12]
        offset += 50
    v0, v1, v2 = raw_verts[0::3], raw_verts[1::3], raw_verts[2::3]
    stl_vol = float(np.sum(np.sum(v0 * np.cross(v1, v2), axis=1)) / 6.0)
    assert math.isclose(stl_vol, s3["total_signed_volume_mm3"], rel_tol=1e-5)

    # Independent 3MF XML signed volume & Euler characteristic per part
    with zipfile.ZipFile(package_root / "artifacts" / "zoe_body.3mf", "r") as zf:
        root = ET.fromstring(zf.read("3D/3dmodel.model").decode("utf-8"))
    ns = {"m": "http://schemas.microsoft.com/3dmanufacturing/core/2015/02"}
    tmf_vol = 0.0
    for obj in root.findall(".//m:object", ns):
        name = obj.attrib["name"]
        vs = np.array(
            [
                [float(v.attrib["x"]), float(v.attrib["y"]), float(v.attrib["z"])]
                for v in obj.findall("./m:mesh/m:vertices/m:vertex", ns)
            ],
            dtype=np.float64,
        )
        fs = np.array(
            [
                [int(t.attrib["v1"]), int(t.attrib["v2"]), int(t.attrib["v3"])]
                for t in obj.findall("./m:mesh/m:triangles/m:triangle", ns)
            ],
            dtype=np.int64,
        )
        indep = _independent_mesh_metrics(vs, fs)
        expected = s3["per_part"][name]
        assert indep["closed"] is True
        assert indep["euler"] == expected["euler_characteristic"]
        assert math.isclose(indep["signed_volume_mm3"], expected["signed_volume_mm3"], rel_tol=1e-5)
        tmf_vol += float(indep["signed_volume_mm3"])
    assert math.isclose(tmf_vol, s3["total_signed_volume_mm3"], rel_tol=1e-5)

    # Independent CNSA 2.0 SHA-256 / SHA-384 / SHA3-384 verification
    stripped = {k: v for k, v in report.items() if k != "provenance"}
    canon = json.dumps(
        stripped,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=True,
        allow_nan=False,
    ).encode("utf-8")
    prov = report["provenance"]
    assert len(canon) == prov["canonical_bytes"]
    assert hashlib.sha256(canon).hexdigest() == prov["sha256"]
    assert hashlib.sha384(canon).hexdigest() == prov["sha384"]
    assert hashlib.sha3_384(canon).hexdigest() == prov["sha3_384"]


def test_metacog_governor_adversarial_probes() -> None:
    from zoe_morphogenesis.metacog_bridge import DEFAULT_TORQUE_LIMIT_NM, MetacogGovernor

    gov = MetacogGovernor()
    obs_ok = np.array([0.1, 0.2, 0.3, 0.4], dtype=np.float64)

    # Inf, NaN, negative SNR, and sudden huge contact wall penetration -> safe limp
    for kw in (
        dict(sensor_obs=np.array([np.inf, 0.0]), torque_cmd=np.zeros(8), snr=25.0),
        dict(sensor_obs=np.array([np.nan, 0.0]), torque_cmd=np.zeros(8), snr=25.0),
        dict(sensor_obs=obs_ok, torque_cmd=np.zeros(8), snr=-5.0),
        dict(sensor_obs=obs_ok, torque_cmd=np.full(8, 50.0), snr=25.0, contact_force_n=500.0),
    ):
        res = gov.step(**kw)
        assert res["mode"] == "ABSTAIN_SAFE_LIMP"
        assert res["abstained"] is True
        assert res["external_actions"] == 0
        assert res["cloud_tokens_used"] == 0
        assert res["max_abs_torque_nm"] <= DEFAULT_TORQUE_LIMIT_NM + 1e-9

    # Huge torque spike must be clamped cleanly within torque limit
    res_spike = gov.step(sensor_obs=obs_ok, torque_cmd=np.full(8, 1000.0), snr=25.0)
    assert res_spike["max_abs_torque_nm"] <= DEFAULT_TORQUE_LIMIT_NM + 1e-9
    assert res_spike["external_actions"] == 0
    assert res_spike["cloud_tokens_used"] == 0

    # Borderline Theorem 15 coherence threshold: 0.579 abstains, 0.581 stays active
    for target_ck, exp_abstain, exp_mode in (
        (0.579, True, "ABSTAIN_SAFE_LIMP"),
        (0.581, False, "ACTIVE_COMPLIANT"),
    ):
        d = math.sqrt((3.0 / 8.0) * (1.0 - target_ck))
        res_b = gov.step(
            sensor_obs=obs_ok,
            torque_cmd=np.ones(8) * 2.0,
            snr=25.0,
            chair_probs=[0.5 - d, 0.5, 0.5 + d],
        )
        assert math.isclose(res_b["coherence_c_k"], target_ck, abs_tol=1e-9)
        assert res_b["abstained"] is exp_abstain
        assert res_b["mode"] == exp_mode


def test_literature_url_adversarial_spoofing_probes() -> None:
    from zoe_morphogenesis.literature import validate_literature_url

    rejected = [
        "https://arxiv.org@evil.com/",
        "https://evil-arxiv.org/",
        "https://arxiv.org.evil.com/",
        "javascript:alert(1)",
        "file:///etc/passwd",
        "http://arxiv.org/abs/2301.00001",
        "https://github.com/evil/repo",
        "https://127.0.0.1/arxiv.org",
    ]
    for url in rejected:
        assert validate_literature_url(url) is False, f"Disallowed URL accepted: {url}"

    assert validate_literature_url("HTTPS://ARXIV.ORG/abs/2301.00001") is True
    assert validate_literature_url("https://arxiv.org:443/abs/2301.00001") is True


def test_regression_export_3mf_byte_deterministic_across_clock_ticks(
    morphed_params, dorothy_envelope, tmp_path: Path, monkeypatch
) -> None:
    """Regression: export_3mf must emit identical bytes regardless of wall-clock timestamp."""
    from zoe_morphogenesis.cad_4d import generate_morphology
    from zoe_morphogenesis.exporters import export_3mf

    asm = generate_morphology(morphed_params, dorothy_envelope=dorothy_envelope)
    t1 = time.struct_time((2026, 12, 3, 1, 0, 0, 3, 337, 0))
    t2 = time.struct_time((2026, 12, 3, 1, 0, 4, 3, 337, 0))

    monkeypatch.setattr(time, "localtime", lambda *args, **kwargs: t1)
    p1 = tmp_path / "run1.3mf"
    export_3mf(asm, p1)

    monkeypatch.setattr(time, "localtime", lambda *args, **kwargs: t2)
    p2 = tmp_path / "run2.3mf"
    export_3mf(asm, p2)

    assert p1.read_bytes() == p2.read_bytes(), (
        "export_3mf embeds wall-clock ZIP timestamps, breaking byte-level determinism"
    )


def test_regression_metacog_negative_contact_force_is_fault_and_probs_bounded() -> None:
    """Regression: negative unilateral contact_force_n must not yield p_zoe > 1 or ACTIVE_COMPLIANT."""
    from zoe_morphogenesis.metacog_bridge import MetacogGovernor

    gov = MetacogGovernor()
    res = gov.step(
        sensor_obs=np.array([0.1, 0.2, 0.3, 0.4], dtype=np.float64),
        torque_cmd=np.ones(8) * 5.0,
        snr=25.0,
        contact_force_n=-100.0,
    )
    assert all(0.0 <= p <= 1.0 for p in res["chair_probs"]), (
        f"Out-of-range chair_probs emitted: {res['chair_probs']}"
    )
    assert res["abstained"] is True
    assert res["mode"] == "ABSTAIN_SAFE_LIMP"


def test_regression_literature_url_rejects_github_subdomain_and_empty_userinfo_bypass() -> None:
    """Regression: github.com org firewall must not be bypassed by *.github.com subdomains or empty userinfo."""
    from zoe_morphogenesis.literature import validate_literature_url

    for bad_url in (
        "https://gist.github.com/evil/payload",
        "https://attacker.github.com/malware",
        "https://@arxiv.org/",
    ):
        assert validate_literature_url(bad_url) is False, (
            f"Security bypass accepted: {bad_url}"
        )
