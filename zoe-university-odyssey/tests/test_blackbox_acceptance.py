"""Black-box acceptance tests for zoe-university-odyssey deliverables (Gate 1)."""

from __future__ import annotations

import hashlib
import json
import re
import socket
import urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path
from urllib.parse import urlsplit

import pytest

from zoe_university_odyssey.cli import EXPECTED_PLATE_FILES, main as cli_main
from zoe_university_odyssey.constants import (
    ALLOWED_API_HOSTS,
    CONSTITUTIONAL_FLAGS,
    CONTRACT_ID,
    DISALLOWED_HOST_OR_URL_TOKENS,
    FRONTIER_CLUSTERS,
    INSTITUTION_GROUPS,
    MANIFEST_CONTRACT_ID,
    MIN_RECORDS_GLOBAL_FRONTIER,
    MIN_RECORDS_US_GROUP,
    MIN_TOTAL_RECORDS,
    SOURCE_API_HOSTS,
    SOURCE_APIS,
)
from zoe_university_odyssey.provenance import verify_payload_seal
from zoe_university_odyssey.schemas import (
    ARXIV_RE,
    DOI_RE,
    GITHUB_REPO_RE,
    PMID_RE,
)

PACKAGE_ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = PACKAGE_ROOT / "data"
EVIDENCE_DIR = PACKAGE_ROOT / "evidence"

_ZOE_AI_RE = re.compile(r"\bzoe\s+" + r"ai\b", re.IGNORECASE)
_EM_DASH = chr(0x2014)


def _block_network(monkeypatch: pytest.MonkeyPatch) -> None:
    def _deny(*args, **kwargs):
        raise AssertionError("Network access attempted during offline acceptance test")

    monkeypatch.setattr(socket, "create_connection", _deny)
    monkeypatch.setattr(urllib.request, "urlopen", _deny)


def _iter_strings(obj):
    if isinstance(obj, str):
        yield obj
    elif isinstance(obj, list):
        for item in obj:
            yield from _iter_strings(item)
    elif isinstance(obj, dict):
        for k, v in obj.items():
            yield str(k)
            yield from _iter_strings(v)


def test_offline_cli_verify_cache_passes_with_network_blocked(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """Verify data/verified_snapshot.json and data/manifest.cnsa2.json pass cli verify-cache 100% offline."""
    _block_network(monkeypatch)
    snapshot_path = DATA_DIR / "verified_snapshot.json"
    manifest_path = DATA_DIR / "manifest.cnsa2.json"
    assert snapshot_path.is_file(), f"Missing {snapshot_path}"
    assert manifest_path.is_file(), f"Missing {manifest_path}"

    rc = cli_main(["verify-cache", "--data-dir", str(DATA_DIR)])
    captured = capsys.readouterr()
    assert rc == 0, f"cli verify-cache failed: {captured.out}"

    payload = json.loads(captured.out)
    assert payload["ok"] is True
    assert payload["status"] == "VERIFIED_INTACT"
    assert payload["merkle_match"] is True
    assert payload["record_count"] >= MIN_TOTAL_RECORDS

    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    manifest_ok, manifest_errs = verify_payload_seal(
        manifest, expected_contract_id=MANIFEST_CONTRACT_ID
    )
    assert manifest_ok is True, manifest_errs
    assert len(manifest["files"]) >= 1
    snap_bytes = snapshot_path.read_bytes()
    snap_entry = next(f for f in manifest["files"] if f["path"] == "verified_snapshot.json")
    assert snap_entry["size_bytes"] == len(snap_bytes)
    assert snap_entry["sha256"] == hashlib.sha256(snap_bytes).hexdigest()
    assert snap_entry["sha384"] == hashlib.sha384(snap_bytes).hexdigest()
    assert snap_entry["sha3_384"] == hashlib.sha3_384(snap_bytes).hexdigest()


def test_verified_snapshot_records_provenance_coverage_and_open_access() -> None:
    """Verify every record in data/verified_snapshot.json meets coverage, OA, URL, ID, and firewall rules."""
    snapshot = json.loads((DATA_DIR / "verified_snapshot.json").read_text(encoding="utf-8"))
    snap_ok, snap_errs = verify_payload_seal(snapshot, expected_contract_id=CONTRACT_ID)
    assert snap_ok is True, snap_errs

    assert snapshot["contract_id"] == CONTRACT_ID
    assert snapshot["constitutional_flags"] == dict(CONSTITUTIONAL_FLAGS)

    records = snapshot["records"]
    assert isinstance(records, list)
    assert len(records) >= MIN_TOTAL_RECORDS
    assert snapshot["record_count"] == len(records)

    groups_seen: dict[str, int] = {g: 0 for g in INSTITUTION_GROUPS}
    clusters_seen: set[str] = set()
    apis_seen: set[str] = set()

    for idx, rec in enumerate(records):
        rid = rec.get("record_id", f"index_{idx}")
        grp = rec.get("institution_group")
        assert grp in INSTITUTION_GROUPS, f"{rid}: unexpected institution_group {grp!r}"
        groups_seen[grp] += 1

        if grp == "global_frontier":
            cluster = rec.get("frontier_cluster")
            assert cluster in FRONTIER_CLUSTERS, f"{rid}: invalid frontier_cluster {cluster!r}"
            clusters_seen.add(cluster)
        else:
            assert rec.get("frontier_cluster") is None, f"{rid}: unexpected frontier_cluster"

        api = rec.get("source_api")
        assert api in SOURCE_APIS, f"{rid}: invalid source_api {api!r}"
        apis_seen.add(api)

        assert rec.get("is_open_access") is True, f"{rid}: is_open_access must be True"
        assert rec.get("metadata_only") is True, f"{rid}: metadata_only must be True"
        assert rec.get("http_status") == 200, f"{rid}: http_status must be 200"
        assert isinstance(rec.get("license_id"), str) and rec["license_id"].strip(), f"{rid}: missing license_id"

        # Verify query_url and canonical url are non-empty HTTPS URLs without userinfo or disallowed tokens
        for url_field in ("query_url", "url"):
            u = rec.get(url_field)
            assert isinstance(u, str) and u.strip(), f"{rid}: empty {url_field}"
            parsed = urlsplit(u)
            assert parsed.scheme.lower() == "https", f"{rid}: non-HTTPS {url_field}: {u!r}"
            assert parsed.netloc and parsed.hostname, f"{rid}: missing host in {url_field}: {u!r}"
            assert "@" not in parsed.netloc, f"{rid}: userinfo '@' forbidden in {url_field}: {u!r}"
            lowered = u.lower()
            for tok in DISALLOWED_HOST_OR_URL_TOKENS:
                assert tok not in lowered, f"{rid}: disallowed token {tok!r} in {url_field}: {u!r}"

        query_host = urlsplit(rec["query_url"]).hostname.lower()
        assert query_host in ALLOWED_API_HOSTS
        assert query_host == SOURCE_API_HOSTS[api]

        # Check all nested strings for disallowed/paywall tokens
        for s in _iter_strings(rec):
            s_low = s.lower()
            if s_low.startswith(("http://", "https://", "ftp://")):
                assert s_low.startswith("https://"), f"{rid}: nested non-HTTPS URL {s!r}"
                for tok in DISALLOWED_HOST_OR_URL_TOKENS:
                    assert tok not in s_low, f"{rid}: nested disallowed token {tok!r} in {s!r}"

        # Validate identifier_type & identifier_value + specific DOI/arXiv/PMID/GitHub formats
        id_type = rec.get("identifier_type")
        id_val = rec.get("identifier_value")
        assert isinstance(id_val, str) and id_val.strip(), f"{rid}: empty identifier_value"
        if id_type == "doi":
            assert DOI_RE.fullmatch(id_val), f"{rid}: invalid DOI {id_val!r}"
            assert rec.get("doi") == id_val.lower()
        elif id_type == "arxiv_id":
            assert ARXIV_RE.fullmatch(id_val), f"{rid}: invalid arXiv ID {id_val!r}"
            assert rec.get("arxiv_id") == id_val
        elif id_type == "pmid":
            assert PMID_RE.fullmatch(id_val), f"{rid}: invalid PMID {id_val!r}"
            assert rec.get("pmid") == id_val
        elif id_type == "github_repo":
            assert GITHUB_REPO_RE.fullmatch(id_val), f"{rid}: invalid GitHub repo {id_val!r}"
        else:
            pytest.fail(f"{rid}: unexpected identifier_type {id_type!r}")

        if rec.get("doi") is not None:
            assert DOI_RE.fullmatch(rec["doi"]), f"{rid}: invalid doi field {rec['doi']!r}"
        if rec.get("arxiv_id") is not None:
            assert ARXIV_RE.fullmatch(rec["arxiv_id"]), f"{rid}: invalid arxiv_id field {rec['arxiv_id']!r}"
        if rec.get("pmid") is not None:
            assert PMID_RE.fullmatch(rec["pmid"]), f"{rid}: invalid pmid field {rec['pmid']!r}"

    for grp in INSTITUTION_GROUPS:
        min_req = MIN_RECORDS_GLOBAL_FRONTIER if grp == "global_frontier" else MIN_RECORDS_US_GROUP
        assert groups_seen[grp] >= min_req, f"{grp}: expected >= {min_req}, got {groups_seen[grp]}"

    assert set(snapshot["institution_groups_covered"]) == set(INSTITUTION_GROUPS)
    assert clusters_seen == set(FRONTIER_CLUSTERS)
    assert set(snapshot["frontier_clusters_covered"]) == set(FRONTIER_CLUSTERS)
    assert apis_seen == set(SOURCE_APIS)
    assert set(snapshot["source_apis_used"]) == set(SOURCE_APIS)

    # Gate 2 provenance invariants: grounded Stanford OpenSim & Oxford/Cambridge records,
    # and zero pre-injected Zoe sibling constants in harvested extracted_parameters.
    pmids_present = {r.get("pmid") for r in records if r.get("pmid")}
    dois_present = {r.get("doi") for r in records if r.get("doi")}
    assert "30048444" in pmids_present, "Missing Stanford OpenSim PMID 30048444"
    assert "10.1162/neco_a_01367" in dois_present, "Missing Oxford/Cambridge DOI 10.1162/neco_a_01367"

    forbidden_preinjected_keys = {
        "kloster_tau",
        "stature_m",
        "torque_limit_nm",
        "zoe_baseline",
        "alpha_ema",
        "enter_threshold",
        "exit_threshold",
    }
    for rec in records:
        ext_keys = set((rec.get("extracted_parameters") or {}).keys())
        overlap = ext_keys & forbidden_preinjected_keys
        assert not overlap, f"{rec['record_id']}: pre-injected Zoe sibling keys {sorted(overlap)}"


def test_evidence_report_seal_constitution_modules_and_plates(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """Verify evidence/odyssey-report.json seal, constitutional flags, 5x5x5 passes, >=10 params, and 4 plates."""
    _block_network(monkeypatch)
    report_path = EVIDENCE_DIR / "odyssey-report.json"
    assert report_path.is_file(), f"Missing {report_path}"

    report = json.loads(report_path.read_text(encoding="utf-8"))
    ok, errs = verify_payload_seal(report, expected_contract_id=CONTRACT_ID)
    assert ok is True, errs

    flags = report["constitutional_flags"]
    assert flags == dict(CONSTITUTIONAL_FLAGS)
    assert flags["advisory_only"] is True
    assert flags["clinical_action_authorized"] is False
    assert flags["cure_claim"] is False
    assert flags["wet_lab_validation_required"] is True
    assert flags["sentience_claimed"] is False
    assert flags["zoe_clone_claimed"] is False
    assert flags["l5_agi_qualified"] is False

    # All 5 transfer modules pass
    modules = report["transfer_modules"]
    assert len(modules) == 5
    for mod_name, mod_payload in modules.items():
        assert mod_payload.get("passed") is True, f"Module {mod_name} did not pass"
        assert mod_payload.get("negative_control", {}).get("passed") is True, (
            f"Module {mod_name} negative control did not pass"
        )

    # All 5 benchmarks & 5 negative controls pass
    benchmarks = report["benchmark_comparators"]
    assert len(benchmarks) == 5
    for bench in benchmarks:
        assert bench.get("passed") is True, f"Benchmark {bench.get('benchmark_id')} failed"
        assert bench.get("negative_control_passed") is True, (
            f"Benchmark {bench.get('benchmark_id')} negative control failed"
        )

    # >= 10 design parameters within bounds & accurate provenance attribution
    params = report["design_parameter_table"]
    assert len(params) >= 10
    for p in params:
        assert p.get("within_bound") is True, f"Parameter {p.get('parameter_id')} out of bound"
    neuro_param = next(
        (p for p in params if p.get("parameter_id") == "neuromorphic_event_sparsity"),
        None,
    )
    assert neuro_param is not None
    assert neuro_param.get("source_record_id") == "frontier_oxcam_neuromorphic_crossref"

    summary = report["summary"]
    assert summary["all_passed"] is True
    assert summary["transfer_modules_passed"] == 5
    assert summary["benchmarks_passed"] == 5
    assert summary["negative_controls_passed"] == 5
    assert summary["design_parameters_count"] >= 10
    assert summary["design_parameters_within_bound"] == summary["design_parameters_count"]

    # All 4 plates exist, are non-empty, and pass format validation
    assert set(EXPECTED_PLATE_FILES) == {
        "zoe-university-odyssey-matrix.png",
        "zoe-university-odyssey-transfer-pipeline.png",
        "zoe-university-odyssey-map.svg",
        "zoe-university-odyssey-scorecard.svg",
    }
    for fname in EXPECTED_PLATE_FILES:
        fpath = EVIDENCE_DIR / fname
        assert fpath.is_file(), f"Missing plate {fpath}"
        raw = fpath.read_bytes()
        assert len(raw) > 0, f"Empty plate {fpath}"
        if fname.endswith(".png"):
            assert raw[:8] == b"\x89PNG\r\n\x1a\n", f"Invalid PNG magic header in {fname}"
        elif fname.endswith(".svg"):
            svg_text = raw.decode("utf-8")
            root = ET.fromstring(svg_text)
            assert root.tag.endswith("svg"), f"Invalid SVG root tag in {fname}: {root.tag}"
            assert "viewBox" in root.attrib, f"Missing viewBox in {fname}"

    # CLI verify must also pass offline on the real package root
    rc = cli_main(["verify", "--package-root", str(PACKAGE_ROOT)])
    ver_out = json.loads(capsys.readouterr().out)
    assert rc == 0, ver_out
    assert ver_out["ok"] is True
    assert ver_out["report_seal_ok"] is True
    assert len(ver_out["plates_present"]) == 4


def test_zero_em_dashes_and_zero_zoe_ai_across_package() -> None:
    """Verify zero U+2014 em dashes and zero Zoe-AI strings across zoe-university-odyssey/ files."""
    text_suffixes = {".py", ".json", ".svg", ".md", ".toml", ".txt", ".yaml", ".yml"}
    # test_schemas_and_constitution.py intentionally contains negative test inputs validating rejection
    negative_fixture_files = {
        PACKAGE_ROOT / "tests" / "test_schemas_and_constitution.py",
    }

    checked_count = 0
    for path in sorted(PACKAGE_ROOT.rglob("*")):
        if not path.is_file():
            continue
        if any(part in {".pytest_cache", "__pycache__", ".git"} for part in path.parts):
            continue
        if path.suffix.lower() not in text_suffixes:
            continue

        checked_count += 1
        raw_text = path.read_text(encoding="utf-8")
        assert _EM_DASH not in raw_text, f"U+2014 em dash found in {path.relative_to(PACKAGE_ROOT)}"

        if path not in negative_fixture_files:
            assert not _ZOE_AI_RE.search(raw_text), (
                f"Disallowed Zoe-AI string found in {path.relative_to(PACKAGE_ROOT)}"
            )

        if path.suffix.lower() == ".json":
            parsed = json.loads(raw_text)
            for s in _iter_strings(parsed):
                assert _EM_DASH not in s, f"U+2014 em dash in decoded JSON {path.relative_to(PACKAGE_ROOT)}"
                assert not _ZOE_AI_RE.search(s), (
                    f"Disallowed Zoe-AI string in decoded JSON {path.relative_to(PACKAGE_ROOT)}"
                )

    assert checked_count >= 15
