"""Unit tests for neuro_suite.core (formatting, validation, cns_mpo, http)."""

from __future__ import annotations

import email.message
import io
import json
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

import pytest

from neuro_suite.core.cns_mpo import (
    _ramp,
    bbb_class,
    classify_bbb,
    compute_cns_mpo,
    compute_cns_mpo_result,
    compute_cns_mpo_score,
    logd74_est,
    score_chembl_molecule,
)
from neuro_suite.core.formatting import (
    EM_DASH,
    NON_CLINICAL_DISCLAIMER,
    assert_no_em_dashes,
    build_json_envelope,
    clean_str,
    dumps_json,
    make_json_envelope,
    render_md_footer,
    render_md_header,
    sanitize_structure,
    strip_em_dashes,
)
from neuro_suite.core.http import (
    DEFAULT_HOST_INTERVALS,
    DEFAULT_USER_AGENT,
    ApiError,
    HttpClient,
    HttpNotFoundError,
    HttpRateLimitError,
)
from neuro_suite.core.validation import (
    US_CENSUS_REGIONS,
    US_STATES,
    ValidationError,
    expand_region,
    normalize_state,
    state_to_region,
    validate_float_range,
    validate_int_range,
    validate_iso_date,
    validate_iso_timestamp,
    validate_non_empty,
    validate_nonempty_str,
    validate_positive_float,
    validate_range,
)


class _FakeHTTPResponse:
    def __init__(self, body: bytes) -> None:
        self._buf = io.BytesIO(body)

    def read(self, n: int = -1) -> bytes:
        return self._buf.read(n)

    def __enter__(self) -> _FakeHTTPResponse:
        return self

    def __exit__(self, *_args: Any) -> None:
        return None


def _make_http_error(
    url: str,
    code: int,
    body: bytes = b"error body",
    headers: dict[str, str] | None = None,
) -> urllib.error.HTTPError:
    msg = email.message.Message()
    if headers:
        for k, v in headers.items():
            msg[k] = v
    return urllib.error.HTTPError(
        url=url,
        code=code,
        msg=f"HTTP {code}",
        hdrs=msg,
        fp=io.BytesIO(body),
    )


# ---------------------------------------------------------------------------
# formatting.py tests
# ---------------------------------------------------------------------------


def test_strip_em_dashes_and_clean_str() -> None:
    assert strip_em_dashes(f"alpha {EM_DASH} beta") == "alpha - beta"
    assert strip_em_dashes(f"alpha{EM_DASH}beta") == "alpha - beta"
    assert strip_em_dashes("clean text") == "clean text"

    assert clean_str(None) == ""
    assert clean_str(f"  foo   {EM_DASH}  bar\u2013baz \n ") == "foo - bar-baz"
    assert (
        clean_str(f"  foo  {EM_DASH}  bar  ", collapse_whitespace=False)
        == "foo  -  bar"
    )


def test_assert_no_em_dashes_and_sanitize_structure() -> None:
    assert assert_no_em_dashes("safe string") == "safe string"
    with pytest.raises(ValueError, match="U\\+2014"):
        assert_no_em_dashes(f"bad {EM_DASH} text", context="unit test")

    nested = {
        f"k{EM_DASH}1": [f"v {EM_DASH} 1", (1, f"v{EM_DASH}2", None)],
        "count": 3,
        "flag": False,
    }
    cleaned = sanitize_structure(nested)
    assert cleaned == {
        "k - 1": ["v - 1", (1, "v - 2", None)],
        "count": 3,
        "flag": False,
    }


def test_build_json_envelope_and_dumps_json() -> None:
    assert make_json_envelope is build_json_envelope
    env = build_json_envelope(
        source=f"Test {EM_DASH} Source",
        payload={
            "note": f"nested {EM_DASH} value",
            "advisory_only": False,
            "clinical_action_authorized": bool(1),
            "sentience_claimed": bool(1),
        },
        retrieved_utc="2026-11-27T00:00:00Z",
    )
    assert env["source"] == "Test - Source"
    assert env["retrieved_utc"] == "2026-11-27T00:00:00Z"
    assert env["disclaimer"] == NON_CLINICAL_DISCLAIMER
    assert env["advisory_only"] is True
    assert env["clinical_action_authorized"] is False
    assert env["sentience_claimed"] is False
    assert env["note"] == "nested - value"

    raw_json = dumps_json(env)
    assert EM_DASH not in raw_json
    parsed = json.loads(raw_json)
    assert parsed["advisory_only"] is True


def test_markdown_header_and_footer() -> None:
    hdr = render_md_header(
        f"Trial Report {EM_DASH} MO",
        source="ClinicalTrials.gov",
        retrieved_utc="2026-11-27T00:00:00Z",
        metadata={"Tumor": "Glioblastoma"},
    )
    ftr = render_md_footer(source="ClinicalTrials.gov", retrieved_utc="2026-11-27T00:00:00Z")
    assert EM_DASH not in hdr
    assert EM_DASH not in ftr
    assert "# Trial Report - MO" in hdr
    assert "NOT medical advice" in hdr
    assert "advisory_only=True" in ftr
    assert "sentience_claimed=False" in ftr


# ---------------------------------------------------------------------------
# validation.py tests
# ---------------------------------------------------------------------------


def test_us_states_and_regions_partition() -> None:
    assert len(US_STATES) == 51
    assert US_STATES["DC"] == "District of Columbia"
    assert set(US_CENSUS_REGIONS.keys()) == {"Northeast", "Midwest", "South", "West"}

    all_region_states: list[str] = []
    for states in US_CENSUS_REGIONS.values():
        all_region_states.extend(states)
    assert len(all_region_states) == 51
    assert len(set(all_region_states)) == 51
    assert set(all_region_states) == set(US_STATES.values())


def test_normalize_state_expand_region_and_state_to_region() -> None:
    assert normalize_state("MO") == "Missouri"
    assert normalize_state("mo") == "Missouri"
    assert normalize_state("missouri") == "Missouri"
    assert normalize_state("  new   york ") == "New York"
    assert normalize_state("dc") == "District of Columbia"
    assert normalize_state(None) is None
    assert normalize_state("  ") is None

    with pytest.raises(ValidationError):
        normalize_state(None, required=True)
    with pytest.raises(ValidationError):
        normalize_state("XX")

    midwest = expand_region("midwest")
    assert len(midwest) == 12
    assert "Missouri" in midwest
    assert expand_region("", required=False) == []
    with pytest.raises(ValidationError):
        expand_region("Atlantis")

    assert state_to_region("MO") == "Midwest"
    assert state_to_region("California") == "West"
    assert state_to_region("DC") == "South"
    assert state_to_region("VT") == "Northeast"
    with pytest.raises(ValidationError):
        state_to_region("ZZ")


def test_numeric_and_string_validators() -> None:
    assert validate_positive_float(0.5, "alpha") == 0.5
    assert validate_positive_float(0.0, "alpha", allow_zero=True) == 0.0
    with pytest.raises(ValidationError):
        validate_positive_float(0.0, "alpha")
    with pytest.raises(ValidationError):
        validate_positive_float(True, "alpha")
    with pytest.raises(ValidationError):
        validate_positive_float(float("nan"), "alpha")
    with pytest.raises(ValidationError):
        validate_positive_float(10.0, "alpha", max_value=5.0)

    assert validate_float_range(4.0, 0.0, 6.0, "min_mpo") == 4.0
    assert validate_range(0.0, 0.0, 6.0, "min_mpo") == 0.0
    with pytest.raises(ValidationError):
        validate_float_range(6.1, 0.0, 6.0, "min_mpo")
    with pytest.raises(ValidationError):
        validate_float_range(False, 0.0, 6.0, "min_mpo")

    assert validate_int_range(15, 1, 50, "limit") == 15
    assert validate_int_range("15", 1, 50, "limit") == 15
    with pytest.raises(ValidationError):
        validate_int_range(True, 0, 5, "limit")
    with pytest.raises(ValidationError):
        validate_int_range(15.0, 1, 50, "limit")
    with pytest.raises(ValidationError):
        validate_int_range("15.5", 1, 50, "limit")
    with pytest.raises(ValidationError):
        validate_int_range(0, 1, 50, "limit")

    assert validate_iso_timestamp("2026-11-27") == "2026-11-27"
    assert validate_iso_date("2026-11-27T08:30:00Z") == "2026-11-27T08:30:00Z"
    with pytest.raises(ValidationError):
        validate_iso_timestamp("20261127")
    with pytest.raises(ValidationError):
        validate_iso_timestamp("2026-02-30")
    with pytest.raises(ValidationError):
        validate_iso_timestamp("2026-11-27", allow_date_only=False)

    assert validate_nonempty_str("  EGFR  ", "gene") == "EGFR"
    assert validate_non_empty("IDH1", "gene") == "IDH1"
    with pytest.raises(ValidationError):
        validate_nonempty_str("   ", "gene")
    with pytest.raises(ValidationError):
        validate_nonempty_str("abcdef", "gene", max_length=3)


# ---------------------------------------------------------------------------
# cns_mpo.py tests
# ---------------------------------------------------------------------------


def test_cns_mpo_reference_drugs_and_math() -> None:
    # Lomustine from chembl_bbb_cns_mpo.json: mw=233.7, alogp=2.25, psa=61.77, hbd=1, pka=None -> 5.71
    lomustine = compute_cns_mpo(mw=233.7, alogp=2.25, psa=61.77, hbd=1, pka=None)
    assert lomustine["score"] == 5.71
    assert lomustine["bbb_class"] == "HIGH_CNS_LIKELY (>=4.0)"
    assert lomustine["logd74_est"] == 2.25
    assert lomustine["components"]["alogp"] == 1.0
    assert lomustine["components"]["pka"] == 1.0

    # Sumatriptan from chembl_bbb_cns_mpo.json: mw=295.41, alogp=1.32, psa=65.2, hbd=2, pka=None -> 5.5
    assert compute_cns_mpo_score(295.41, 1.32, 65.2, 2, None) == 5.5

    # Temozolomide from chembl_bbb_cns_mpo.json: mw=194.15, alogp=-2.08, psa=108.17, hbd=1, pka=None -> 5.23
    assert compute_cns_mpo_score(194.15, -2.08, 108.17, 1, None) == 5.23

    # Basic pKa adjustment
    basic_res = compute_cns_mpo_result(mw=300.0, alogp=2.0, tpsa=60.0, hbd=1.0, pka=9.0)
    assert basic_res.score is not None
    assert basic_res.logd74_est == round(logd74_est(2.0, 9.0), 2)
    assert basic_res.components is not None
    assert basic_res.components.pka == 0.5

    # Missing/non-finite handling
    incomplete = compute_cns_mpo(mw=None, alogp=2.0, psa=60.0, hbd=1.0)
    assert incomplete == {"score": None, "bbb_class": "INCOMPLETE_PROPS"}
    assert compute_cns_mpo_score(300.0, float("nan"), 60.0, 1.0) is None

    # ChEMBL molecule adapter with stringified numeric props
    chembl_mol = {
        "molecule_properties": {
            "full_mwt": "233.70",
            "alogp": "2.25",
            "psa": "61.77",
            "hbd": 1,
            "cx_most_bpka": None,
        }
    }
    assert score_chembl_molecule(chembl_mol)["score"] == 5.71

    assert bbb_class(4.0) == "HIGH_CNS_LIKELY (>=4.0)"
    assert classify_bbb(3.5) == "MODERATE_BBB (3.0-3.99)"
    assert bbb_class(2.9) == "LOW_PASSIVE_BBB (<3.0)"
    assert bbb_class(None) == "INCOMPLETE_PROPS"

    with pytest.raises(ValueError):
        _ramp(1.0, 5.0, 3.0)


# ---------------------------------------------------------------------------
# http.py tests
# ---------------------------------------------------------------------------


def test_http_client_no_retry_on_404_and_400() -> None:
    calls = 0

    def fake_opener(req: urllib.request.Request, timeout: float = 20.0) -> Any:
        nonlocal calls
        calls += 1
        assert req.get_header("User-agent") == DEFAULT_USER_AGENT
        code = 404 if "404" in req.full_url else 400
        raise _make_http_error(req.full_url, code, b"not found")

    sleeps: list[float] = []
    client = HttpClient(
        max_retries=3,
        host_intervals={"api.fda.gov": 0.0},
        opener=fake_opener,
        sleep_fn=sleeps.append,
    )

    with pytest.raises(HttpNotFoundError) as exc_404:
        client.fetch_json("https://api.fda.gov/drug/label.json?q=404")
    assert exc_404.value.status_code == 404
    assert exc_404.value.attempts == 1
    assert calls == 1
    assert sleeps == []

    calls = 0
    with pytest.raises(ApiError) as exc_400:
        client.fetch_json("https://api.fda.gov/drug/label.json?q=400")
    assert exc_400.value.status_code == 400
    assert exc_400.value.attempts == 1
    assert calls == 1
    assert sleeps == []


def test_http_client_retries_429_503_and_network_errors() -> None:
    attempts = 0
    sleeps: list[float] = []

    def opener_flaky(req: urllib.request.Request, timeout: float = 20.0) -> Any:
        nonlocal attempts
        attempts += 1
        if attempts == 1:
            raise _make_http_error(req.full_url, 429, headers={"Retry-After": "1.2"})
        if attempts == 2:
            raise _make_http_error(req.full_url, 503)
        if attempts == 3:
            raise urllib.error.URLError("temporary dns glitch")
        return _FakeHTTPResponse(json.dumps({"ok": True}).encode("utf-8"))

    client = HttpClient(
        max_retries=3,
        backoff_base=0.5,
        max_backoff=4.0,
        host_intervals={},
        default_interval=0.0,
        opener=opener_flaky,
        sleep_fn=sleeps.append,
    )
    payload = client.fetch_json("https://example.org/data.json")
    assert payload == {"ok": True}
    assert attempts == 4
    # First retry respects Retry-After=1.2, second is 0.5*2^1=1.0, third is 0.5*2^2=2.0
    assert sleeps == [1.2, 1.0, 2.0]

    # Exhausted 429 raises HttpRateLimitError
    sleeps.clear()

    def opener_429(req: urllib.request.Request, timeout: float = 20.0) -> Any:
        raise _make_http_error(req.full_url, 429)

    client_429 = HttpClient(
        max_retries=2,
        backoff_base=0.25,
        host_intervals={},
        opener=opener_429,
        sleep_fn=sleeps.append,
    )
    with pytest.raises(HttpRateLimitError) as exc_429:
        client_429.fetch_json("https://example.org/rate.json")
    assert exc_429.value.attempts == 3
    assert sleeps == [0.25, 0.5]


def test_http_client_throttling_bytes_and_validation(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    now = [100.0]
    sleeps: list[float] = []

    def fake_clock() -> float:
        return now[0]

    def fake_sleep(sec: float) -> None:
        sleeps.append(round(sec, 4))
        now[0] += sec

    def fake_urlopen(req: urllib.request.Request, timeout: float = 20.0) -> Any:
        return _FakeHTTPResponse(b"hello-bytes")

    monkeypatch.setattr(urllib.request, "urlopen", fake_urlopen)
    client = HttpClient(sleep_fn=fake_sleep, clock_fn=fake_clock)
    assert DEFAULT_HOST_INTERVALS["eutils.ncbi.nlm.nih.gov"] == 0.35

    out1 = client.fetch_bytes("https://eutils.ncbi.nlm.nih.gov/entrez/eutils/esearch.fcgi")
    out2 = client.fetch_bytes("https://eutils.ncbi.nlm.nih.gov/entrez/eutils/efetch.fcgi")
    assert out1 == b"hello-bytes"
    assert out2 == b"hello-bytes"
    assert sleeps == [0.35]

    dest = client.download_file("https://example.org/scan.bin", tmp_path / "sub" / "scan.bin")
    assert dest.read_bytes() == b"hello-bytes"

    with pytest.raises(ApiError, match="Unsupported or invalid URL"):
        client.fetch_text("file:///etc/passwd")

    with pytest.raises(ApiError, match="max_bytes"):
        client.fetch_bytes("https://example.org/big.bin", max_bytes=4)
