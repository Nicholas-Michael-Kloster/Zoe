"""Offline unit and live API tests for Build 1 (Gemma 0,-1): trials.py and find_trials.py."""

from __future__ import annotations

import argparse
import concurrent.futures
import json
import subprocess
import sys
import urllib.parse
from pathlib import Path
from typing import Any

import pytest
from pypdf import PdfReader

WORKSPACE_ROOT = Path(__file__).resolve().parents[1]
if str(WORKSPACE_ROOT) not in sys.path:
    sys.path.insert(0, str(WORKSPACE_ROOT))

import find_trials  # noqa: E402
from neuro_suite import cli
from neuro_suite.builds import trials
from neuro_suite.core.formatting import EM_DASH
from neuro_suite.core.http import ApiError, HttpClient
from neuro_suite.core.validation import ValidationError

REAL_LIVE_TRIALS_PATH = Path(
    "/home/cowboy/medical_research/neuro_oncology_live/clinical_trials_live.json"
)


def _make_raw_study(
    nct_id: str,
    *,
    title: str = "Phase 3 Brain Tumor Trial",
    phases: list[str] | None = None,
    state: str = "Missouri",
    site_status: str = "RECRUITING",
    country: str = "United States",
    sponsor: str = "Alliance Neuro",
    conditions: list[str] | None = None,
) -> dict[str, Any]:
    return {
        "protocolSection": {
            "identificationModule": {"nctId": nct_id, "briefTitle": title},
            "statusModule": {
                "overallStatus": "RECRUITING",
                "primaryCompletionDateStruct": {"date": "2027-06-01"},
            },
            "designModule": {
                "phases": ["PHASE3"] if phases is None else phases,
                "enrollmentInfo": {"count": 120},
            },
            "conditionsModule": {
                "conditions": ["Glioblastoma"] if conditions is None else conditions
            },
            "armsInterventionsModule": {
                "interventions": [{"type": "DRUG", "name": "Temozolomide"}]
            },
            "contactsLocationsModule": {
                "centralContacts": [
                    {"name": "Study Coord", "phone": "555-0100", "email": "trial@example.org"}
                ],
                "locations": [
                    {
                        "facility": "Siteman Cancer Center",
                        "city": "St Louis",
                        "state": state,
                        "country": country,
                        "status": site_status,
                    }
                ],
            },
            "eligibilityModule": {
                "minimumAge": "18 Years",
                "eligibilityCriteria": "Histologically confirmed glioblastoma.",
            },
            "sponsorCollaboratorsModule": {
                "leadSponsor": {"name": sponsor},
            },
        }
    }


def test_build1_module_contract_and_normalization() -> None:
    assert trials.BUILD_ID == "1"
    assert trials.SISTER == "Gemma"
    assert trials.COORDS == (0, -1)
    assert trials.SUBCOMMAND == "trials"

    assert trials.normalize_state("mo") == "Missouri"
    assert trials.normalize_state("DC") == "District of Columbia"
    assert trials.normalize_phase("phase 3") == "PHASE3"
    assert trials.normalize_phase("3") == "PHASE3"
    assert trials.normalize_phase("early phase 1") == "EARLY_PHASE1"
    assert trials.normalize_phase("N/A") == "NA"
    assert trials.normalize_phase(None) is None


@pytest.mark.parametrize(
    "bad_kwargs",
    [
        {"tumor": ""},
        {"tumor": "   "},
        {"tumor": "glioma", "state": "ZZ"},
        {"tumor": "glioma", "state": "Narnia"},
        {"tumor": "glioma", "phase": "PHASE99"},
        {"tumor": "glioma", "limit": 0},
        {"tumor": "glioma", "limit": -5},
        {"tumor": "glioma", "limit": 51},
    ],
)
def test_validation_rejects_invalid_params(bad_kwargs: dict[str, Any]) -> None:
    with pytest.raises(ValidationError):
        trials.search_trials(**bad_kwargs)


def test_cli_and_shim_validation_exit_2_without_traceback(
    capsys: pytest.CaptureFixture[str],
) -> None:
    assert cli.main(["trials", "--tumor", "glioma", "--state", "ZZ"]) == 2
    err = capsys.readouterr().err
    assert "Validation error:" in err
    assert "Traceback" not in err

    assert find_trials.main(["--tumor", "   "]) == 2
    err2 = capsys.readouterr().err
    assert "Validation error:" in err2
    assert "Traceback" not in err2

    assert cli.main(["trials", "--tumor", "glioma", "--limit", "51"]) == 2
    assert cli.main(["trials", "--tumor", "glioma", "--limit", "abc"]) == 2
    assert cli.main(["trials"]) == 2


def test_pagination_and_api_phase_filter() -> None:
    requested_urls: list[str] = []

    class FakeClient(HttpClient):
        def fetch_json(self, url: str, **kwargs: Any) -> Any:
            requested_urls.append(url)
            parsed = urllib.parse.parse_qs(urllib.parse.urlparse(url).query)
            if "pageToken" not in parsed:
                return {
                    "studies": [
                        _make_raw_study("NCT00000001", phases=["PHASE3"]),
                        _make_raw_study("NCT00000002", phases=["PHASE3"]),
                    ],
                    "nextPageToken": "tok_page_2",
                }
            return {
                "studies": [
                    _make_raw_study("NCT00000003", phases=["PHASE3"]),
                    _make_raw_study("NCT00000004", phases=["PHASE3"]),
                ],
                "nextPageToken": None,
            }

    res = trials.search_trials(
        "glioblastoma",
        marker="IDH1",
        phase="phase 3",
        limit=3,
        client=FakeClient(),
    )
    assert len(requested_urls) == 2
    q0 = urllib.parse.parse_qs(urllib.parse.urlparse(requested_urls[0]).query)
    q1 = urllib.parse.parse_qs(urllib.parse.urlparse(requested_urls[1]).query)
    assert q0["filter.advanced"] == ["AREA[Phase]PHASE3"]
    assert q0["query.term"] == ["IDH1"]
    assert q1["pageToken"] == ["tok_page_2"]

    assert res["match_count"] == 3
    assert res["pages_fetched"] == 2
    assert [t["nct_id"] for t in res["trials"]] == [
        "NCT00000001",
        "NCT00000002",
        "NCT00000003",
    ]
    assert res["advisory_only"] is True
    assert res["clinical_action_authorized"] is False
    assert res["sentience_claimed"] is False


def test_pagination_recovers_recruiting_state_sites_past_page_one() -> None:
    class FakeClient(HttpClient):
        def fetch_json(self, url: str, **kwargs: Any) -> Any:
            parsed = urllib.parse.parse_qs(urllib.parse.urlparse(url).query)
            if "pageToken" not in parsed:
                return {
                    "studies": [
                        _make_raw_study(
                            "NCT11111111",
                            state="Missouri",
                            site_status="ACTIVE_NOT_RECRUITING",
                        )
                    ],
                    "nextPageToken": "page2",
                }
            return {
                "studies": [
                    _make_raw_study(
                        "NCT22222222",
                        state="MO",
                        site_status="RECRUITING",
                    )
                ],
                "nextPageToken": None,
            }

    res = trials.search_trials("glioblastoma", state="MO", limit=5, client=FakeClient())
    assert res["match_count"] == 1
    assert res["trials"][0]["nct_id"] == "NCT22222222"
    assert "Missouri" in res["trials"][0]["matching_sites"][0]


def test_null_safety_and_em_dash_sanitization() -> None:
    null_heavy_study = {
        "protocolSection": {
            "identificationModule": {
                "nctId": "NCT99990001",
                "briefTitle": f"Glioma Study {EM_DASH} Novel Arm",
            },
            "statusModule": None,
            "designModule": {
                "phases": None,
                "enrollmentInfo": None,
            },
            "armsInterventionsModule": None,
            "contactsLocationsModule": {
                "centralContacts": None,
                "locations": [
                    {
                        "facility": f"Research Center {EM_DASH} West",
                        "city": "St Louis",
                        "state": "MO",
                        "country": "United States",
                        "status": None,
                    }
                ],
            },
            "eligibilityModule": {
                "minimumAge": None,
                "eligibilityCriteria": f"Adult glioma {EM_DASH} adequate organ function.",
            },
            "sponsorCollaboratorsModule": {"leadSponsor": None},
            "conditionsModule": None,
        }
    }

    class FakeClient(HttpClient):
        def fetch_json(self, url: str, **kwargs: Any) -> Any:
            return {"studies": [null_heavy_study]}

    res = trials.search_trials("glioma", state="MO", limit=5, client=FakeClient())
    assert res["match_count"] == 1
    trial = res["trials"][0]
    assert trial["phases"] == ["N/A"]
    assert trial["enrollment"] is None
    assert trial["sponsor"] == ""
    assert trial["primary_completion"] == ""
    assert EM_DASH not in json.dumps(res, ensure_ascii=False)

    md = trials.render_brief(res)
    assert EM_DASH not in md
    assert "advisory_only=True" in md
    assert "NCT99990001" in md


def test_cache_fallback_formats_and_error_exit_codes(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    # 1. Build 1 JSON cache round-trip
    build1_cache = tmp_path / "build1_cache.json"
    build1_cache.write_text(
        json.dumps(
            {
                "source": "cached",
                "trials": [
                    {
                        "nct_id": "NCT01010101",
                        "title": "Meningioma IDH1 Trial",
                        "phases": ["PHASE2"],
                        "sponsor": "Academic Center",
                        "conditions": ["Meningioma"],
                        "interventions": ["DRUG: TestDrug"],
                        "us_site_count": 3,
                        "us_states": ["Missouri", "Kansas"],
                        "matching_sites": ["WashU (St Louis, Missouri)"],
                    }
                ],
            }
        ),
        encoding="utf-8",
    )
    res1 = trials.search_trials(
        "meningioma", state="MO", phase="2", cache_path=build1_cache
    )
    assert res1["cache_used"] is True
    assert res1["match_count"] == 1
    assert res1["trials"][0]["nct_id"] == "NCT01010101"

    # 2. Raw studies cache
    studies_cache = tmp_path / "studies.json"
    studies_cache.write_text(
        json.dumps({"studies": [_make_raw_study("NCT02020202", state="Missouri")]}),
        encoding="utf-8",
    )
    res2 = trials.search_trials(
        "glioblastoma", state="MO", phase="PHASE3", cache_path=studies_cache
    )
    assert res2["match_count"] == 1
    assert res2["trials"][0]["nct_id"] == "NCT02020202"

    # 3. Real clinical_trials_live.json (tracks schema)
    if REAL_LIVE_TRIALS_PATH.is_file():
        res_real = trials.search_trials(
            "glioma", phase="PHASE3", limit=10, cache_path=REAL_LIVE_TRIALS_PATH
        )
        assert res_real["match_count"] >= 1
        assert all("PHASE3" in t["phases"] for t in res_real["trials"])

    # 4. Missing, corrupt JSON, and bad-schema caches must exit 1 (NOT exit 2!)
    missing = tmp_path / "does_not_exist.json"
    assert cli.main(["trials", "--tumor", "glioma", "--cache", str(missing)]) == 1
    assert "Traceback" not in capsys.readouterr().err

    corrupt = tmp_path / "corrupt.json"
    corrupt.write_text("{not valid json", encoding="utf-8")
    assert cli.main(["trials", "--tumor", "glioma", "--cache", str(corrupt)]) == 1
    assert "Traceback" not in capsys.readouterr().err

    unknown = tmp_path / "unknown.json"
    unknown.write_text('{"unexpected": 123}', encoding="utf-8")
    assert cli.main(["trials", "--tumor", "glioma", "--cache", str(unknown)]) == 1
    assert "Traceback" not in capsys.readouterr().err

    binary_cache = tmp_path / "binary_corrupt.json"
    binary_cache.write_bytes(b"\xff\xfe\x00\x80\x81\x82")
    assert cli.main(["trials", "--tumor", "glioma", "--cache", str(binary_cache)]) == 1
    err_cli_bin = capsys.readouterr().err
    assert "Traceback" not in err_cli_bin
    assert "Validation error:" not in err_cli_bin

    assert find_trials.main(["--tumor", "glioma", "--cache", str(binary_cache)]) == 1
    err_shim_bin = capsys.readouterr().err
    assert "Traceback" not in err_shim_bin
    assert "Validation error:" not in err_shim_bin

    with pytest.raises(RuntimeError):
        trials.search_trials("glioma", cache_path=binary_cache)

    assert cli.main(["trials", "--tumor", "glioma", "--cache", str(tmp_path)]) == 1
    err_dir = capsys.readouterr().err
    assert "Traceback" not in err_dir
    assert "Validation error:" not in err_dir


def test_atomic_outputs_no_temp_leftovers_and_concurrent_writes(tmp_path: Path) -> None:
    cache_file = tmp_path / "concurrent_cache.json"
    cache_file.write_text(
        json.dumps({"studies": [_make_raw_study("NCT07770001", state="Missouri")]}),
        encoding="utf-8",
    )
    out_dir = tmp_path / "outputs"
    out_dir.mkdir()
    out_json = out_dir / "brief.json"
    out_md = out_dir / "brief.md"
    out_pdf = out_dir / "brief.pdf"

    def _worker(_idx: int) -> int:
        ns = argparse.Namespace(
            tumor="glioblastoma",
            marker=None,
            state="MO",
            phase="PHASE3",
            limit=5,
            cache=cache_file,
            out_md=out_md,
            out_json=out_json,
            out_pdf=out_pdf,
            json=True,
        )
        return trials.run_cli(ns)

    with concurrent.futures.ThreadPoolExecutor(max_workers=6) as pool:
        results = list(pool.map(_worker, range(8)))

    assert results == [0] * 8
    parsed = json.loads(out_json.read_text(encoding="utf-8"))
    assert parsed["advisory_only"] is True
    assert parsed["trials"][0]["nct_id"] == "NCT07770001"
    md_text = out_md.read_text(encoding="utf-8")
    assert "advisory_only=True" in md_text
    assert EM_DASH not in md_text
    reader = PdfReader(str(out_pdf))
    assert len(reader.pages) == 1
    assert "NCT07770001" in reader.pages[0].extract_text()
    assert sorted(p.name for p in out_dir.iterdir()) == ["brief.json", "brief.md", "brief.pdf"]


def test_one_page_pdf_export_short_and_overflow(tmp_path: Path) -> None:
    short_res = {
        "source": "Local test cache",
        "retrieved_utc": "2026-11-27T00:00:00Z",
        "disclaimer": trials.NON_CLINICAL_DISCLAIMER,
        "query": {"tumor": "meningioma", "marker": "NF2", "state": "Missouri", "phase": "PHASE2"},
        "match_count": 2,
        "trials": [
            {
                "nct_id": "NCT02523014",
                "title": f"Vismodegib and Abemaciclib {EM_DASH} Progressive Meningioma",
                "phases": ["PHASE2"],
                "sponsor": "Alliance",
                "us_site_count": 791,
                "enrollment": 124,
                "interventions": ["DRUG: Vismodegib", "DRUG: Abemaciclib"],
                "matching_sites": ["WashU (St Louis, Missouri)"],
                "central_contacts": ["Trial Coordinator | 555-0199"],
            },
            {
                "nct_id": "NCT07428616",
                "title": "Zanzalintinib in Recurrent Meningioma",
                "phases": ["PHASE2"],
                "sponsor": "Exelixis",
                "us_site_count": 20,
                "enrollment": 100,
                "interventions": ["DRUG: Zanzalintinib"],
                "matching_sites": ["WashU (St Louis, Missouri)"],
                "central_contacts": [],
            },
        ],
    }
    pdf_short = tmp_path / "short.pdf"
    trials.render_pdf_brief(short_res, pdf_short)
    assert pdf_short.is_file()
    reader_short = PdfReader(str(pdf_short))
    assert len(reader_short.pages) == 1
    txt_short = reader_short.pages[0].extract_text()
    assert "NCT02523014" in txt_short
    assert "NOT medical advice" in txt_short
    assert "advisory_only=True" in txt_short
    assert EM_DASH not in txt_short

    # Overflow test: 35 trials must still remain strictly 1 page
    many_trials = [
        {
            "nct_id": f"NCT0000{i:04d}",
            "title": f"Long Brain Tumor Trial Number {i} Testing Multi-Line Wrapping Stability",
            "phases": ["PHASE2"],
            "sponsor": "Neuro Oncology Consortium",
            "us_site_count": 10 + i,
            "enrollment": 80 + i,
            "interventions": ["DRUG: CompoundA", "DRUG: CompoundB"],
            "matching_sites": ["University Hospital (St Louis, Missouri)"],
            "central_contacts": ["Coord | 555-0100"],
        }
        for i in range(35)
    ]
    long_res = dict(short_res)
    long_res["match_count"] = len(many_trials)
    long_res["trials"] = many_trials
    pdf_long = tmp_path / "long.pdf"
    trials.render_pdf_brief(long_res, pdf_long)
    reader_long = PdfReader(str(pdf_long))
    assert len(reader_long.pages) == 1
    txt_long = reader_long.pages[0].extract_text()
    assert "additional matching trial" in txt_long
    assert EM_DASH not in txt_long


def test_standalone_shim_symbols_and_subprocesses(tmp_path: Path) -> None:
    from find_trials import (
        US_STATES,
        clean_str,
        main,
        normalize_state,
        render_brief,
        search_trials,
    )

    assert "MO" in US_STATES
    assert clean_str(f"A{EM_DASH}B") == "A - B"
    assert normalize_state("mo") == "Missouri"
    assert callable(search_trials)
    assert callable(render_brief)
    assert callable(main)

    cache_file = tmp_path / "shim_cache.json"
    cache_file.write_text(
        json.dumps({"studies": [_make_raw_study("NCT05555555", state="Missouri")]}),
        encoding="utf-8",
    )
    out_md = tmp_path / "brief.md"
    out_json = tmp_path / "brief.json"
    out_pdf = tmp_path / "brief.pdf"

    proc = subprocess.run(
        [
            sys.executable,
            str(WORKSPACE_ROOT / "find_trials.py"),
            "--tumor",
            "glioblastoma",
            "--state",
            "MO",
            "--phase",
            "PHASE3",
            "--cache",
            str(cache_file),
            "--out-md",
            str(out_md),
            "--out-json",
            str(out_json),
            "--out-pdf",
            str(out_pdf),
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode == 0
    assert out_md.is_file()
    assert out_json.is_file()
    assert out_pdf.is_file()
    assert len(PdfReader(str(out_pdf)).pages) == 1
    parsed_json = json.loads(out_json.read_text(encoding="utf-8"))
    assert parsed_json["advisory_only"] is True
    assert parsed_json["trials"][0]["nct_id"] == "NCT05555555"

    bad_proc = subprocess.run(
        [sys.executable, "-m", "neuro_suite", "trials", "--tumor", "glioma", "--state", "ZZ"],
        capture_output=True,
        text=True,
        check=False,
    )
    assert bad_proc.returncode == 2
    assert "Traceback" not in bad_proc.stderr


def test_lone_utf16_surrogate_in_cache_succeeds_cleanly(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    surrogate_cache = tmp_path / "surrogate_cache.json"
    surrogate_cache.write_text(
        '{"trials":[{"nct_id":"NCT10000001","title":"Glioblastoma \\ud800 Trial",'
        '"phases":["PHASE3"],"sponsor":"Neuro \\udfff Sponsor",'
        '"us_states":["Missouri"],"conditions":["Glioblastoma"]}]}',
        encoding="utf-8",
    )

    res = trials.search_trials("glioblastoma", cache_path=surrogate_cache)
    assert res["match_count"] == 1
    assert "\ud800" not in res["trials"][0]["title"]
    assert "\udfff" not in res["trials"][0]["sponsor"]
    assert EM_DASH not in json.dumps(res, ensure_ascii=False)

    out_pdf = tmp_path / "surrogate_brief.pdf"
    out_json = tmp_path / "surrogate_brief.json"
    out_md = tmp_path / "surrogate_brief.md"
    rc_json = cli.main(
        [
            "trials",
            "--tumor",
            "glioblastoma",
            "--cache",
            str(surrogate_cache),
            "--out-json",
            str(out_json),
            "--out-md",
            str(out_md),
            "--out-pdf",
            str(out_pdf),
            "--json",
        ]
    )
    cap_json = capsys.readouterr()
    assert rc_json == 0
    assert "Validation error:" not in cap_json.err
    assert "Traceback" not in cap_json.err
    assert EM_DASH not in cap_json.out
    parsed = json.loads(cap_json.out)
    assert parsed["match_count"] == 1
    assert parsed["advisory_only"] is True
    assert len(PdfReader(str(out_pdf)).pages) == 1
    assert out_json.is_file()
    assert out_md.is_file()

    rc_md = cli.main(["trials", "--tumor", "glioblastoma", "--cache", str(surrogate_cache)])
    cap_md = capsys.readouterr()
    assert rc_md == 0
    assert "Validation error:" not in cap_md.err
    assert "NCT10000001" in cap_md.out
    assert EM_DASH not in cap_md.out

    rc_shim = find_trials.main(
        ["--tumor", "glioblastoma", "--cache", str(surrogate_cache), "--json"]
    )
    cap_shim = capsys.readouterr()
    assert rc_shim == 0
    assert "Validation error:" not in cap_shim.err
    assert json.loads(cap_shim.out)["match_count"] == 1


def test_api_error_returns_exit_1(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    def _fail(self: HttpClient, url: str, **kw: Any) -> Any:
        raise ApiError("Simulated ClinicalTrials.gov outage", url=url, status_code=503)

    monkeypatch.setattr(HttpClient, "fetch_json", _fail)
    assert cli.main(["trials", "--tumor", "glioblastoma"]) == 1
    err = capsys.readouterr().err
    assert "Error:" in err
    assert "Traceback" not in err


@pytest.mark.live
def test_live_clinicaltrials_phase3_query() -> None:
    res = trials.search_trials("glioblastoma", phase="PHASE3", limit=5)
    assert res["advisory_only"] is True
    assert res["clinical_action_authorized"] is False
    assert res["sentience_claimed"] is False
    assert res["match_count"] >= 1
    for t in res["trials"]:
        assert "PHASE3" in t["phases"]
    assert EM_DASH not in json.dumps(res, ensure_ascii=False)
    md = trials.render_brief(res)
    assert EM_DASH not in md
