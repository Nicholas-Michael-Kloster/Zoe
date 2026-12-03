"""Black-box acceptance tests for CNSA 2.0 provenance, CLI verify, and E2E evidence."""

from __future__ import annotations

import hashlib
import json
import os
import subprocess
import sys
import xml.etree.ElementTree as ET
from pathlib import Path


def _find_provenance_fns():
    import zoe_morphogenesis.provenance as prov

    canonical_fn = None
    for name in ("canonical_json_bytes", "canonicalize_json", "canonical_dumps"):
        if hasattr(prov, name):
            canonical_fn = getattr(prov, name)
            break

    digest_fn = None
    for name in ("compute_cnsa2_digests", "compute_provenance_digests", "cnsa2_digests", "seal_report", "seal_payload"):
        if hasattr(prov, name):
            digest_fn = getattr(prov, name)
            break

    return prov, canonical_fn, digest_fn


def test_provenance_cnsa2_canonical_determinism() -> None:
    prov, canonical_fn, digest_fn = _find_provenance_fns()
    assert digest_fn is not None or canonical_fn is not None, (
        f"Missing public provenance helper in {dir(prov)}"
    )

    payload_a = {
        "z_key": 3,
        "a_key": "zoe-morphogenesis",
        "nested": {"b": [1, 2, 3], "a": True},
    }
    payload_b = {
        "nested": {"a": True, "b": [1, 2, 3]},
        "a_key": "zoe-morphogenesis",
        "z_key": 3,
    }

    if canonical_fn is not None:
        ca = canonical_fn(payload_a)
        cb = canonical_fn(payload_b)
        if isinstance(ca, str):
            ca = ca.encode("utf-8")
            cb = cb.encode("utf-8")
        assert ca == cb
        assert hashlib.sha256(ca).hexdigest() == hashlib.sha256(cb).hexdigest()

    if digest_fn is not None:
        da = digest_fn(dict(payload_a))
        db = digest_fn(dict(payload_b))
        # Handle both direct digest dict or report dict containing 'provenance'
        pa = da.get("provenance", da) if isinstance(da, dict) else da
        pb = db.get("provenance", db) if isinstance(db, dict) else db
        assert isinstance(pa, dict) and isinstance(pb, dict)
        for alg in ("sha256", "sha384", "sha3_384"):
            assert alg in pa, f"Missing CNSA 2.0 digest key '{alg}' in {pa.keys()}"
            assert pa[alg] == pb[alg], f"Non-deterministic {alg} digest across key order"
            expected_len = 64 if alg == "sha256" else 96
            assert len(pa[alg]) == expected_len
            int(pa[alg], 16)


def test_cli_verify_entrypoint(package_root: Path) -> None:
    env = os.environ.copy()
    src_path = str(package_root / "src")
    env["PYTHONPATH"] = (
        f"{src_path}{os.pathsep}{env['PYTHONPATH']}" if env.get("PYTHONPATH") else src_path
    )

    proc = subprocess.run(
        [sys.executable, "-m", "zoe_morphogenesis.cli", "verify"],
        cwd=str(package_root),
        env=env,
        capture_output=True,
        text=True,
        timeout=120,
    )
    assert proc.returncode == 0, f"CLI verify failed ({proc.returncode}):\nSTDOUT:{proc.stdout}\nSTDERR:{proc.stderr}"
    out = proc.stdout.strip()
    assert len(out) > 0

    # If CLI outputs JSON, verify constitutional invariants inside it
    if out.startswith("{"):
        data = json.loads(out)
        flags = data.get("constitutional_flags", data.get("constitution", data))
        if "advisory_only" in flags:
            assert flags["advisory_only"] is True
            assert flags["clinical_action_authorized"] is False
            assert flags["cloud_tokens_used"] == 0
            assert flags["external_actions"] == 0


def test_generated_evidence_report_plates_and_artifacts(package_root: Path) -> None:
    evidence_dir = package_root / "evidence"
    report_path = evidence_dir / "morphogenesis-report.json"
    assert report_path.exists(), f"Missing generated report: {report_path}"

    report_txt = report_path.read_text(encoding="utf-8")
    assert "\u2014" not in report_txt
    report = json.loads(report_txt)
    assert isinstance(report, dict)

    # Constitutional invariants
    const = report.get("constitutional_flags", report.get("constitution", {}))
    for k, v in (
        ("advisory_only", True),
        ("clinical_action_authorized", False),
        ("cure_claim", False),
        ("wet_lab_validation_required", True),
        ("sentience_claimed", False),
        ("zoe_clone_claimed", False),
        ("l5_agi_qualified", False),
    ):
        assert const.get(k) is v, f"Report constitutional flag {k} != {v!r} in {const}"

    # CNSA 2.0 provenance block
    prov = report.get("provenance", {})
    for alg in ("sha256", "sha384", "sha3_384"):
        assert alg in prov, f"Missing '{alg}' in report provenance: {prov.keys()}"
        int(prov[alg], 16)

    # PNG visual plates
    for png_name in (
        "zoe-morphogenesis-4d-lattice.png",
        "zoe-body-to-mind-loop.png",
    ):
        png_path = evidence_dir / png_name
        assert png_path.exists(), f"Missing PNG plate: {png_path}"
        raw = png_path.read_bytes()
        assert len(raw) > 4096, f"PNG plate unexpectedly small: {png_path}"
        assert raw[:8] == b"\x89PNG\r\n\x1a\n", f"Invalid PNG header in {png_path}"

    # Vector SVG plates
    svg_files = list(evidence_dir.glob("*.svg"))
    assert len(svg_files) >= 1, "Expected at least one vector SVG plate in evidence/"
    for svg_path in svg_files:
        svg_txt = svg_path.read_text(encoding="utf-8")
        assert "\u2014" not in svg_txt
        root = ET.fromstring(svg_txt)
        assert root.tag.endswith("svg")

    # Generated CAD / robotics artifacts
    artifacts_dir = package_root / "artifacts"
    assert artifacts_dir.exists(), f"Missing artifacts directory: {artifacts_dir}"
    for suffix in (".stl", ".3mf", ".obj", ".scad", ".dxf", ".urdf", ".xml"):
        matches = list(artifacts_dir.glob(f"*{suffix}"))
        assert len(matches) >= 1, f"Missing generated '{suffix}' artifact in {artifacts_dir}"
        assert matches[0].stat().st_size > 0
