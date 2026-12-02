"""Unit and live integration tests for Build 6 (Flora: bbb-miner & flora_bbb_drug_miner.py)."""

from __future__ import annotations

import hashlib
import io
import json
import subprocess
import sys
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

import pytest

WORKSPACE_ROOT = Path(__file__).resolve().parents[1]
if str(WORKSPACE_ROOT) not in sys.path:
    sys.path.insert(0, str(WORKSPACE_ROOT))

import flora_bbb_drug_miner  # noqa: E402
from neuro_suite import cli  # noqa: E402
from neuro_suite.builds import bbb_miner  # noqa: E402
from neuro_suite.core.cns_mpo import compute_cns_mpo_score  # noqa: E402
from neuro_suite.core.formatting import EM_DASH  # noqa: E402
from neuro_suite.core.http import ApiError, HttpClient  # noqa: E402
from neuro_suite.core.validation import ValidationError  # noqa: E402


class _FakeResponse:
    def __init__(self, body: bytes) -> None:
        self._body = body

    def read(self, n: int = -1) -> bytes:
        if n is None or n < 0:
            return self._body
        return self._body[:n]

    def __enter__(self) -> _FakeResponse:
        return self

    def __exit__(self, *args: Any) -> None:
        return None


def _http_error(url: str, code: int, body: str = "") -> urllib.error.HTTPError:
    return urllib.error.HTTPError(
        url=url,
        code=code,
        msg=f"HTTP {code}",
        hdrs=None,  # type: ignore[arg-type]
        fp=io.BytesIO(body.encode("utf-8")),
    )


def test_build6_metadata_cli_and_shim_exports() -> None:
    assert bbb_miner.BUILD_ID == 6
    assert bbb_miner.SISTER == "Flora"
    assert bbb_miner.COORDS == (-2, 1)
    assert bbb_miner.SUBCOMMAND == "bbb-miner"
    assert len(bbb_miner.TARGETS) == 9

    assert cli.main(["bbb-miner", "--help"]) == 0
    assert flora_bbb_drug_miner.main(["--help"]) == 0

    for sym in (
        "USER_AGENT",
        "TARGETS",
        "TARGET_BY_GENE",
        "_ramp",
        "compute_cns_mpo",
        "fetch_json",
        "parse_targets",
        "fetch_approved_bbb_drugs",
        "mine_wetlab_activities",
        "cross_check_clinical_trials",
        "run_bbb_miner",
        "render_markdown",
        "main",
    ):
        assert hasattr(flora_bbb_drug_miner, sym)


def test_cns_mpo_shim_matches_core() -> None:
    # Lomustine reference properties -> 5.71
    core_score = compute_cns_mpo_score(233.7, 2.83, 61.4, 1, None)
    assert flora_bbb_drug_miner.compute_cns_mpo(233.7, 2.83, 61.4, 1, None) == core_score
    assert flora_bbb_drug_miner.compute_cns_mpo(None, 2.0, 50.0, 1, None) is None


@pytest.mark.parametrize(
    "bad_argv",
    [
        ["--min-mpo", "-0.1"],
        ["--min-mpo", "6.1"],
        ["--min-mpo", "nan"],
        ["--max-nm", "0"],
        ["--max-nm", "-5"],
        ["--max-nm", "inf"],
        ["--top-check", "-1"],
        ["--targets", ""],
        ["--targets", "KDR,,EGFR"],
        ["--targets", "FAKEGENE99"],
    ],
)
def test_validation_errors_exit_2_without_network(
    bad_argv: list[str],
    capsys: pytest.CaptureFixture[str],
) -> None:
    rc_cli = cli.main(["bbb-miner", *bad_argv])
    err_cli = capsys.readouterr().err
    assert rc_cli == 2
    assert "Traceback" not in err_cli
    assert EM_DASH not in err_cli

    rc_shim = flora_bbb_drug_miner.main(bad_argv)
    err_shim = capsys.readouterr().err
    assert rc_shim == 2
    assert "Traceback" not in err_shim
    assert EM_DASH not in err_shim


def test_parse_targets_panel_and_custom_chembl() -> None:
    parsed = bbb_miner.parse_targets("kdr,EGFR,CHEMBL279")
    assert list(parsed.keys()) == ["CHEMBL279", "CHEMBL203"]
    assert parsed["CHEMBL279"]["gene"] == "KDR"

    custom = bbb_miner.parse_targets("CHEMBL240,SMO")
    assert list(custom.keys()) == ["CHEMBL240", "CHEMBL5971"]
    assert custom["CHEMBL240"]["gene"] == "CHEMBL240"

    with pytest.raises(ValidationError):
        bbb_miner.parse_targets("NO_SUCH_TARGET")


def test_pipeline_pagination_nan_filtering_ctgov_and_safe_outputs(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    before_json = hashlib.sha256(
        (WORKSPACE_ROOT / "flora_bbb_repurposing.json").read_bytes()
    ).hexdigest()
    before_md = hashlib.sha256(
        (WORKSPACE_ROOT / "flora_bbb_repurposing.md").read_bytes()
    ).hexdigest()

    def _mock_opener(req: urllib.request.Request, timeout: float = 25.0) -> _FakeResponse:
        url = req.full_url
        if "molecule.json" in url:
            if "offset=0" in url:
                payload = {
                    "molecules": [
                        {
                            "molecule_chembl_id": "CHEMBL1",
                            "pref_name": "ALPHA \u2014 DRUG",
                            "oral": True,
                            "first_approval": 2020,
                            "molecule_properties": {
                                "full_mwt": "280.0",
                                "alogp": "2.1",
                                "psa": "55.0",
                                "hbd": "1",
                                "cx_most_bpka": None,
                            },
                            "atc_classifications": ["L01"],
                        },
                        {
                            "molecule_chembl_id": "CHEMBL_NO_NAME",
                            "pref_name": None,
                            "molecule_properties": {"full_mwt": "250", "alogp": "1.5", "psa": "40", "hbd": "1"},
                        },
                    ],
                    "page_meta": {"next": "/molecule.json?offset=1"},
                }
            else:
                payload = {
                    "molecules": [
                        {
                            "molecule_chembl_id": "CHEMBL2",
                            "pref_name": "BETA DRUG",
                            "oral": False,
                            "first_approval": 2018,
                            "molecule_properties": {
                                "full_mwt": "300.0",
                                "alogp": "2.2",
                                "psa": "60.0",
                                "hbd": "1",
                            },
                        },
                        {
                            "molecule_chembl_id": "CHEMBL_BAD_PROPS",
                            "pref_name": "BAD NAN",
                            "molecule_properties": {
                                "full_mwt": "nan",
                                "alogp": "2.0",
                                "psa": "50.0",
                                "hbd": "1",
                            },
                        },
                    ],
                    "page_meta": {"next": None},
                }
            return _FakeResponse(json.dumps(payload).encode("utf-8"))

        if "activity.json" in url:
            if "offset=0" in url:
                payload = {
                    "activities": [
                        {
                            "molecule_chembl_id": "CHEMBL1",
                            "target_chembl_id": "CHEMBL279",
                            "standard_type": "IC50",
                            "standard_value": "12.0",
                            "assay_chembl_id": "CHEMBL_A1",
                            "document_chembl_id": "CHEMBL_D1",
                        },
                        {
                            "molecule_chembl_id": "CHEMBL1",
                            "target_chembl_id": "CHEMBL279",
                            "standard_type": "IC50",
                            "standard_value": "nan",
                            "assay_chembl_id": "CHEMBL_BAD",
                            "document_chembl_id": "CHEMBL_D_BAD",
                        },
                        {
                            "molecule_chembl_id": "CHEMBL1",
                            "target_chembl_id": "CHEMBL279",
                            "standard_type": "Ki",
                            "standard_value": "-5.0",
                            "assay_chembl_id": "CHEMBL_NEG",
                            "document_chembl_id": "CHEMBL_D_NEG",
                        },
                    ],
                    "page_meta": {"next": "/activity.json?offset=1"},
                }
            else:
                payload = {
                    "activities": [
                        {
                            "molecule_chembl_id": "CHEMBL2",
                            "target_chembl_id": "CHEMBL279",
                            "standard_type": "Kd",
                            "standard_value": "25.0",
                            "assay_chembl_id": "CHEMBL_A2",
                            "document_chembl_id": "CHEMBL_D2",
                        }
                    ],
                    "page_meta": {"next": None},
                }
            return _FakeResponse(json.dumps(payload).encode("utf-8"))

        if "clinicaltrials.gov/api/v2/studies" in url:
            if "ALPHA" in url:
                return _FakeResponse(
                    json.dumps(
                        {
                            "studies": [
                                {
                                    "protocolSection": {
                                        "identificationModule": {"nctId": "NCT00000001"},
                                        "statusModule": {"overallStatus": "RECRUITING"},
                                    }
                                }
                            ]
                        }
                    ).encode("utf-8")
                )
            raise _http_error(url, 503, "ctgov timeout")

        raise AssertionError(f"Unexpected URL: {url}")

    client = HttpClient(opener=_mock_opener, max_retries=0, host_intervals={})
    res = bbb_miner.run_bbb_miner(
        min_mpo=4.0,
        max_nm=500.0,
        top_check=5,
        targets="KDR",
        client=client,
    )
    assert res["advisory_only"] is True
    assert res["clinical_action_authorized"] is False
    assert res["sentience_claimed"] is False
    assert res["approved_bbb_pool_size"] == 2
    assert res["hit_count"] == 2
    assert res["hits"][0]["drug"] == "ALPHA - DRUG"
    assert res["hits"][0]["median_nm"] == 12.0
    assert res["hits"][0]["clinical_trial_check"]["repurposing_status"] == "VALIDATED_IN_BRAIN_TRIALS"
    assert res["hits"][1]["drug"] == "BETA DRUG"
    assert res["hits"][1]["clinical_trial_check"]["repurposing_status"] == "CHECK_FAILED"
    assert EM_DASH not in json.dumps(res, ensure_ascii=False)

    # Test top_check=0 omits clinical_trial_check
    res_no_ct = bbb_miner.run_bbb_miner(min_mpo=4.0, max_nm=500.0, top_check=0, targets="KDR", client=client)
    assert "clinical_trial_check" not in res_no_ct["hits"][0]

    # Verify CLI without --out-json emits JSON to stdout and does NOT touch repo sample files
    monkeypatch.setattr(bbb_miner, "get_default_client", lambda: client)
    rc = cli.main(["bbb-miner", "--targets", "KDR", "--top-check", "1"])
    captured = capsys.readouterr()
    assert rc == 0
    assert EM_DASH not in captured.out
    parsed_stdout = json.loads(captured.out)
    assert parsed_stdout["hit_count"] == 2

    # Verify nested --out-json and --out-md creation
    nested_json = tmp_path / "nested" / "dir" / "out.json"
    nested_md = tmp_path / "nested" / "dir" / "out.md"
    rc_files = cli.main(
        [
            "bbb-miner",
            "--targets",
            "KDR",
            "--out-json",
            str(nested_json),
            "--out-md",
            str(nested_md),
        ]
    )
    assert rc_files == 0
    assert nested_json.is_file()
    assert nested_md.is_file()
    assert EM_DASH not in nested_md.read_text(encoding="utf-8")

    after_json = hashlib.sha256(
        (WORKSPACE_ROOT / "flora_bbb_repurposing.json").read_bytes()
    ).hexdigest()
    after_md = hashlib.sha256(
        (WORKSPACE_ROOT / "flora_bbb_repurposing.md").read_bytes()
    ).hexdigest()
    assert before_json == after_json
    assert before_md == after_md


def test_activity_all_batches_fail_raises_api_error_exit_1(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    def _fail_activities(req: urllib.request.Request, timeout: float = 25.0) -> _FakeResponse:
        if "molecule.json" in req.full_url:
            return _FakeResponse(
                json.dumps(
                    {
                        "molecules": [
                            {
                                "molecule_chembl_id": "CHEMBL1",
                                "pref_name": "ALPHA",
                                "molecule_properties": {
                                    "full_mwt": "280.0",
                                    "alogp": "2.1",
                                    "psa": "55.0",
                                    "hbd": "1",
                                },
                            }
                        ],
                        "page_meta": {"next": None},
                    }
                ).encode("utf-8")
            )
        raise _http_error(req.full_url, 503, "ChEMBL activity outage")

    failing_client = HttpClient(opener=_fail_activities, max_retries=0, host_intervals={})
    with pytest.raises(ApiError):
        bbb_miner.run_bbb_miner(targets="KDR", client=failing_client)

    monkeypatch.setattr(bbb_miner, "get_default_client", lambda: failing_client)
    rc = cli.main(["bbb-miner", "--targets", "KDR"])
    err = capsys.readouterr().err
    assert rc == 1
    assert "Error:" in err
    assert "Traceback" not in err


def test_mine_wetlab_activities_partial_batch_failure_returns_partial_results(
    capsys: pytest.CaptureFixture[str],
) -> None:
    approved: dict[str, dict[str, Any]] = {
        f"CHEMBL{i:03d}": {
            "chembl_id": f"CHEMBL{i:03d}",
            "drug": f"DRUG_{i:03d}",
            "oral": True,
            "first_approval": 2020,
            "mw": 300.0,
            "alogp": 2.0,
            "tpsa": 55.0,
            "hbd": 1,
            "cns_mpo": 5.5,
            "bbb_class": "HIGH_CNS_LIKELY",
            "atc": [],
        }
        for i in range(1, 77)
    }

    batch_calls = 0

    def _partial_opener(req: urllib.request.Request, timeout: float = 30.0) -> _FakeResponse:
        nonlocal batch_calls
        batch_calls += 1
        if batch_calls == 1:
            raise _http_error(req.full_url, 503, "Batch 1 temporary outage")
        return _FakeResponse(
            json.dumps(
                {
                    "activities": [
                        {
                            "molecule_chembl_id": "CHEMBL076",
                            "target_chembl_id": "CHEMBL279",
                            "standard_type": "IC50",
                            "standard_value": "18.5",
                            "assay_chembl_id": "CHEMBL_A76",
                            "document_chembl_id": "CHEMBL_D76",
                        }
                    ],
                    "page_meta": {"next": None},
                }
            ).encode("utf-8")
        )

    client = HttpClient(opener=_partial_opener, max_retries=0, host_intervals={})
    hits = bbb_miner.mine_wetlab_activities(
        approved,
        max_nm=500.0,
        targets={"CHEMBL279": dict(bbb_miner.TARGETS["CHEMBL279"])},
        client=client,
    )
    err = capsys.readouterr().err
    assert batch_calls == 2
    assert "[warn] batch 0 API error:" in err
    assert len(hits) == 1
    assert hits[0]["chembl_id"] == "CHEMBL076"
    assert hits[0]["median_nm"] == 18.5


def test_fetch_approved_bbb_drugs_max_offset_warning(
    capsys: pytest.CaptureFixture[str],
) -> None:
    calls = 0

    def _paginated_opener(req: urllib.request.Request, timeout: float = 30.0) -> _FakeResponse:
        nonlocal calls
        calls += 1
        return _FakeResponse(
            json.dumps(
                {
                    "molecules": [
                        {
                            "molecule_chembl_id": "CHEMBL10",
                            "pref_name": "CAP DRUG 1",
                            "molecule_properties": {"full_mwt": "280", "alogp": "2.1", "psa": "55", "hbd": "1"},
                        },
                        {
                            "molecule_chembl_id": "CHEMBL11",
                            "pref_name": "CAP DRUG 2",
                            "molecule_properties": {"full_mwt": "290", "alogp": "2.2", "psa": "58", "hbd": "1"},
                        },
                    ],
                    "page_meta": {"next": "/molecule.json?offset=2"},
                }
            ).encode("utf-8")
        )

    client = HttpClient(opener=_paginated_opener, max_retries=0, host_intervals={})
    approved = bbb_miner.fetch_approved_bbb_drugs(min_mpo=4.0, max_offset=2, client=client)
    err = capsys.readouterr().err
    assert calls == 1
    assert len(approved) == 2
    assert "max_offset=2; stopping early." in err


def test_subprocess_cli_and_shim_parity_on_validation() -> None:
    p_cli = subprocess.run(
        [sys.executable, "-m", "neuro_suite", "bbb-miner", "--min-mpo", "-1"],
        capture_output=True,
        text=True,
        check=False,
    )
    p_shim = subprocess.run(
        [sys.executable, str(WORKSPACE_ROOT / "flora_bbb_drug_miner.py"), "--min-mpo", "-1"],
        capture_output=True,
        text=True,
        check=False,
    )
    assert p_cli.returncode == 2
    assert p_shim.returncode == 2
    assert "Traceback" not in p_cli.stderr
    assert "Traceback" not in p_shim.stderr
    assert EM_DASH not in p_cli.stderr
    assert EM_DASH not in p_shim.stderr


@pytest.mark.live
def test_live_bbb_miner_kdr_subset(tmp_path: Path) -> None:
    before_json = hashlib.sha256(
        (WORKSPACE_ROOT / "flora_bbb_repurposing.json").read_bytes()
    ).hexdigest()
    out_json = tmp_path / "kdr.json"
    out_md = tmp_path / "kdr.md"

    rc = cli.main(
        [
            "bbb-miner",
            "--targets",
            "KDR",
            "--min-mpo",
            "4.0",
            "--max-nm",
            "100",
            "--top-check",
            "2",
            "--out-json",
            str(out_json),
            "--out-md",
            str(out_md),
        ]
    )
    assert rc == 0
    assert out_json.is_file()
    assert out_md.is_file()

    raw_json = out_json.read_text(encoding="utf-8")
    raw_md = out_md.read_text(encoding="utf-8")
    assert EM_DASH not in raw_json
    assert EM_DASH not in raw_md

    data = json.loads(raw_json)
    assert data["advisory_only"] is True
    assert data["clinical_action_authorized"] is False
    assert data["sentience_claimed"] is False
    assert data["approved_bbb_pool_size"] > 100
    assert data["hit_count"] >= 1
    assert all(h["cns_mpo"] >= 4.0 for h in data["hits"])
    assert all(h["median_nm"] <= 100.0 for h in data["hits"])
    assert all(h["target_gene"] == "KDR" for h in data["hits"])

    after_json = hashlib.sha256(
        (WORKSPACE_ROOT / "flora_bbb_repurposing.json").read_bytes()
    ).hexdigest()
    assert before_json == after_json


def _make_mol_record(cid: str, name: str) -> dict[str, Any]:
    return {
        "molecule_chembl_id": cid,
        "pref_name": name,
        "oral": True,
        "first_approval": 2020,
        "molecule_properties": {
            "full_mwt": "300.0",
            "alogp": "2.1",
            "psa": "55.0",
            "hbd": "1",
        },
        "atc_classifications": ["L01"],
    }


def test_fetch_approved_bbb_drugs_splits_500_to_250_on_transient_500() -> None:
    import urllib.parse

    seen_windows: list[tuple[int, int]] = []
    seen_only: list[str] = []
    sleeps: list[float] = []

    def _split_opener(req: urllib.request.Request, timeout: float = 20.0) -> _FakeResponse:
        _ = timeout
        parsed = urllib.parse.urlparse(req.full_url)
        qs = urllib.parse.parse_qs(parsed.query)
        limit = int(qs["limit"][0])
        offset = int(qs["offset"][0])
        seen_windows.append((offset, limit))
        if "only" in qs:
            seen_only.append(qs["only"][0])

        if offset == 0 and limit == 500:
            raise _http_error(req.full_url, 500, "EBI transient gateway error")
        if offset == 0 and limit == 250:
            return _FakeResponse(
                json.dumps(
                    {
                        "molecules": [_make_mol_record("CHEMBL_P1", "DRUG P1")],
                        "page_meta": {"next": "/molecule.json?offset=250", "total_count": 1100},
                    }
                ).encode("utf-8")
            )
        if offset == 250 and limit == 250:
            return _FakeResponse(
                json.dumps(
                    {
                        "molecules": [_make_mol_record("CHEMBL_P2", "DRUG P2")],
                        "page_meta": {"next": "/molecule.json?offset=500", "total_count": 1100},
                    }
                ).encode("utf-8")
            )
        # Subsequent parallel offset=2 (since first_mols had 2 rows, rem_offsets starts at 2)
        if limit == 500:
            raise _http_error(req.full_url, 500, "EBI transient page 2 error")
        return _FakeResponse(
            json.dumps(
                {
                    "molecules": [_make_mol_record(f"CHEMBL_R_{offset}", f"DRUG R {offset}")],
                    "page_meta": {"next": None, "total_count": 1100},
                }
            ).encode("utf-8")
        )

    client = HttpClient(
        opener=_split_opener,
        max_retries=1,
        backoff_base=0.0,
        host_intervals={},
        sleep_fn=sleeps.append,
    )
    approved = bbb_miner.fetch_approved_bbb_drugs(min_mpo=4.0, client=client)
    assert "CHEMBL_P1" in approved
    assert "CHEMBL_P2" in approved
    assert (0, 250) in seen_windows
    assert (250, 250) in seen_windows
    assert 2.0 in sleeps
    assert seen_only
    for req_fields in (
        "molecule_chembl_id",
        "pref_name",
        "oral",
        "first_approval",
        "molecule_properties",
        "atc_classifications",
    ):
        assert req_fields in seen_only[0]


def test_mine_wetlab_activities_splits_75_to_38_and_37_on_transient_500() -> None:
    import urllib.parse

    approved: dict[str, dict[str, Any]] = {
        f"CHEMBL{i:03d}": {
            "chembl_id": f"CHEMBL{i:03d}",
            "drug": f"DRUG_{i:03d}",
            "oral": True,
            "first_approval": 2020,
            "mw": 300.0,
            "alogp": 2.0,
            "tpsa": 55.0,
            "hbd": 1,
            "cns_mpo": 5.5,
            "bbb_class": "HIGH_CNS_LIKELY",
            "atc": [],
        }
        for i in range(1, 76)
    }

    batch_sizes_seen: list[int] = []
    seen_only: list[str] = []
    sleeps: list[float] = []

    def _split_act_opener(req: urllib.request.Request, timeout: float = 20.0) -> _FakeResponse:
        _ = timeout
        parsed = urllib.parse.urlparse(req.full_url)
        qs = urllib.parse.parse_qs(parsed.query)
        cids = qs["molecule_chembl_id__in"][0].split(",")
        batch_sizes_seen.append(len(cids))
        if "only" in qs:
            seen_only.append(qs["only"][0])

        if len(cids) == 75:
            raise _http_error(req.full_url, 500, "EBI transient 500 on 75-CID batch")
        if len(cids) == 38:
            acts = [
                {
                    "molecule_chembl_id": cids[0],
                    "target_chembl_id": "CHEMBL279",
                    "standard_type": "IC50",
                    "standard_value": "11.0",
                    "assay_chembl_id": "CHEMBL_A1",
                    "document_chembl_id": "CHEMBL_D1",
                    "document_journal": "J Med Chem",
                }
            ]
        else:
            acts = [
                {
                    "molecule_chembl_id": cids[-1],
                    "target_chembl_id": "CHEMBL279",
                    "standard_type": "Ki",
                    "standard_value": "22.0",
                    "assay_chembl_id": "CHEMBL_A2",
                    "document_chembl_id": "CHEMBL_D2",
                    "document_journal": "Nature",
                }
            ]
        return _FakeResponse(
            json.dumps({"activities": acts, "page_meta": {"next": None}}).encode("utf-8")
        )

    client = HttpClient(
        opener=_split_act_opener,
        max_retries=1,
        backoff_base=0.0,
        host_intervals={},
        sleep_fn=sleeps.append,
    )
    hits = bbb_miner.mine_wetlab_activities(
        approved,
        max_nm=500.0,
        targets={"CHEMBL279": dict(bbb_miner.TARGETS["CHEMBL279"])},
        client=client,
    )
    assert batch_sizes_seen == [75, 75, 38, 37]
    assert 2.0 in sleeps
    assert len(hits) == 2
    assert {h["chembl_id"] for h in hits} == {"CHEMBL001", "CHEMBL075"}
    assert seen_only
    for req_fields in (
        "molecule_chembl_id",
        "target_chembl_id",
        "standard_type",
        "standard_value",
        "assay_chembl_id",
        "document_chembl_id",
        "document_journal",
    ):
        assert req_fields in seen_only[0]


def test_no_split_retry_on_connection_refused_or_zero_retries() -> None:
    approved: dict[str, dict[str, Any]] = {
        f"CHEMBL{i:03d}": {
            "chembl_id": f"CHEMBL{i:03d}",
            "drug": f"DRUG_{i:03d}",
            "oral": True,
            "first_approval": 2020,
            "mw": 300.0,
            "alogp": 2.0,
            "tpsa": 55.0,
            "hbd": 1,
            "cns_mpo": 5.5,
            "bbb_class": "HIGH_CNS_LIKELY",
            "atc": [],
        }
        for i in range(1, 76)
    }

    # 1. ConnectionRefusedError with max_retries=1 must NOT trigger split retry
    conn_mol_calls = 0
    conn_sleeps: list[float] = []

    def _conn_refused_opener(req: urllib.request.Request, timeout: float = 20.0) -> _FakeResponse:
        nonlocal conn_mol_calls
        _ = req, timeout
        conn_mol_calls += 1
        raise urllib.error.URLError(ConnectionRefusedError("Connection refused"))

    conn_client = HttpClient(
        opener=_conn_refused_opener,
        max_retries=1,
        backoff_base=0.0,
        host_intervals={},
        sleep_fn=conn_sleeps.append,
    )
    with pytest.raises(ApiError):
        bbb_miner.fetch_approved_bbb_drugs(min_mpo=4.0, client=conn_client)
    assert conn_mol_calls == 2
    assert 2.0 not in conn_sleeps

    conn_act_calls = 0

    def _conn_refused_act_opener(req: urllib.request.Request, timeout: float = 20.0) -> _FakeResponse:
        nonlocal conn_act_calls
        _ = req, timeout
        conn_act_calls += 1
        raise urllib.error.URLError(ConnectionRefusedError("Connection refused"))

    conn_act_client = HttpClient(
        opener=_conn_refused_act_opener,
        max_retries=1,
        backoff_base=0.0,
        host_intervals={},
        sleep_fn=conn_sleeps.append,
    )
    with pytest.raises(ApiError):
        bbb_miner.mine_wetlab_activities(
            approved,
            max_nm=500.0,
            targets={"CHEMBL279": dict(bbb_miner.TARGETS["CHEMBL279"])},
            client=conn_act_client,
        )
    assert conn_act_calls == 2
    assert 2.0 not in conn_sleeps

    # 2. HTTP 500 with max_retries=0 must NOT trigger split retry
    zero_mol_calls = 0
    zero_sleeps: list[float] = []

    def _zero_500_opener(req: urllib.request.Request, timeout: float = 20.0) -> _FakeResponse:
        nonlocal zero_mol_calls
        _ = timeout
        zero_mol_calls += 1
        raise _http_error(req.full_url, 500, "HTTP 500")

    zero_client = HttpClient(
        opener=_zero_500_opener,
        max_retries=0,
        host_intervals={},
        sleep_fn=zero_sleeps.append,
    )
    with pytest.raises(ApiError):
        bbb_miner.fetch_approved_bbb_drugs(min_mpo=4.0, client=zero_client)
    assert zero_mol_calls == 1
    assert zero_sleeps == []

    zero_act_calls = 0

    def _zero_500_act_opener(req: urllib.request.Request, timeout: float = 20.0) -> _FakeResponse:
        nonlocal zero_act_calls
        _ = timeout
        zero_act_calls += 1
        raise _http_error(req.full_url, 500, "HTTP 500")

    zero_act_client = HttpClient(
        opener=_zero_500_act_opener,
        max_retries=0,
        host_intervals={},
        sleep_fn=zero_sleeps.append,
    )
    with pytest.raises(ApiError):
        bbb_miner.mine_wetlab_activities(
            approved,
            max_nm=500.0,
            targets={"CHEMBL279": dict(bbb_miner.TARGETS["CHEMBL279"])},
            client=zero_act_client,
        )
    assert zero_act_calls == 1
    assert zero_sleeps == []

