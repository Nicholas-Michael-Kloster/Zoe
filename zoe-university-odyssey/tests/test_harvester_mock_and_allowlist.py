"""Offline unit tests for M2 harvester allowlist, rate limiting, mocks, and sealed snapshot."""

from __future__ import annotations

import email.message
import io
import json
import socket
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

import pytest

from zoe_university_odyssey.cache import load_verified_snapshot, verify_cache
from zoe_university_odyssey.constants import (
    CONSTITUTIONAL_FLAGS,
    FRONTIER_CLUSTERS,
    INSTITUTION_GROUPS,
    MIN_RECORDS_GLOBAL_FRONTIER,
    MIN_RECORDS_US_GROUP,
    SOURCE_APIS,
    USER_AGENT,
)
from zoe_university_odyssey.harvester import (
    CURATED_QUERY_CATALOG,
    DisallowedApiHostError,
    HarvesterError,
    HarvestQuerySpec,
    PublicApiHttpClient,
    _normalize_openalex_url,
    fetch_arxiv_record,
    fetch_crossref_record,
    fetch_github_record,
    fetch_openalex_record,
    fetch_pubmed_record,
    run_live_harvest,
    validate_api_request_url,
)


class _FakeHttpResponse:
    def __init__(self, body: bytes, status: int = 200) -> None:
        self._body = body
        self.status = status

    def read(self) -> bytes:
        return self._body

    def __enter__(self) -> _FakeHttpResponse:
        return self

    def __exit__(self, exc_type, exc, tb) -> bool:
        return False


def _make_spec(
    *,
    record_id: str = "test_rec_01",
    institution_group: str = "mit",
    frontier_cluster: str | None = None,
    source_api: str = "arxiv",
    query_identifier: str = "2303.09555",
) -> HarvestQuerySpec:
    return HarvestQuerySpec(
        record_id=record_id,
        institution_group=institution_group,
        lab_or_center="Test Lab",
        frontier_cluster=frontier_cluster,
        artifact_kind="paper",
        source_api=source_api,
        query_identifier=query_identifier,
        target_sibling_packages=("zoe-morphogenesis",),
        engineering_domain="4d_auxetic_morphogenesis",
        extracted_parameters={"test_param": 1.0},
    )


def _mock_payload_for_url(url: str) -> bytes:
    if "export.arxiv.org/api/query" in url:
        arxiv_id = url.split("id_list=")[-1].split("&")[0]
        xml_str = f"""<?xml version="1.0" encoding="UTF-8"?>
<feed xmlns="http://www.w3.org/2005/Atom" xmlns:arxiv="http://arxiv.org/schemas/atom">
  <entry>
    <id>http://arxiv.org/abs/{arxiv_id}v1</id>
    <published>2023-03-17T00:00:00Z</published>
    <title>Mocked arXiv Paper {arxiv_id}</title>
    <author><name>Alice Researcher</name></author>
    <arxiv:primary_category term="cs.RO" />
  </entry>
</feed>"""
        return xml_str.encode("utf-8")

    if "eutils.ncbi.nlm.nih.gov/entrez/eutils/esearch.fcgi" in url:
        # Extract PMID from term=...[uid]
        term_part = url.split("term=")[-1].split("&")[0]
        pmid = term_part.split("%5Buid%5D")[0].split("[uid]")[0]
        if not pmid.isdigit():
            pmid = "31438549"
        return json.dumps({"esearchresult": {"idlist": [pmid]}}).encode("utf-8")

    if "eutils.ncbi.nlm.nih.gov/entrez/eutils/esummary.fcgi" in url:
        pmid = url.split("id=")[-1].split("&")[0]
        return json.dumps(
            {
                "result": {
                    pmid: {
                        "title": f"Mocked PubMed OA Paper {pmid}.",
                        "pubdate": "2023 Nov 1",
                        "source": "Sensors (Basel)",
                        "authors": [{"name": "Bob Scientist"}],
                        "articleids": [
                            {"idtype": "pubmed", "value": pmid},
                            {"idtype": "pmc", "value": f"PMC{pmid}"},
                            {"idtype": "doi", "value": f"10.3390/mock.{pmid}"},
                        ],
                    }
                }
            }
        ).encode("utf-8")

    if "api.openalex.org/works" in url:
        doi = "10.1002/mock.oa.1"
        if "doi%3A" in url:
            doi = url.split("doi%3A")[-1].split("&")[0].replace("%2F", "/")
        elif "doi:" in url:
            doi = url.split("doi:")[-1].split("&")[0]
        return json.dumps(
            {
                "results": [
                    {
                        "id": "https://openalex.org/W1234567890",
                        "doi": f"https://doi.org/{doi}",
                        "title": f"Mocked OpenAlex Work {doi}",
                        "publication_year": 2020,
                        "cited_by_count": 42,
                        "referenced_works_count": 18,
                        "open_access": {
                            "is_oa": True,
                            "oa_status": "green",
                            "oa_url": "http://legacy-insecure.example.org/paper.pdf",
                        },
                        "primary_location": {
                            "license": "cc-by",
                            "source": {"display_name": "Soft Robotics Journal"},
                        },
                        "topics": [{"display_name": "Soft Robotics"}],
                        "authorships": [{"author": {"display_name": "Carol Engineer"}}],
                    }
                ]
            }
        ).encode("utf-8")

    if "api.crossref.org/works/" in url:
        doi = url.split("api.crossref.org/works/")[-1]
        return json.dumps(
            {
                "message": {
                    "DOI": doi,
                    "title": [f"Mocked Crossref Paper {doi}"],
                    "author": [{"given": "Dan", "family": "Biomech"}],
                    "published-print": {"date-parts": [[2021, 5, 1]]},
                    "publisher": "Public Library of Science",
                    "container-title": ["PLoS Computational Biology"],
                    "is-referenced-by-count": 77,
                    "reference-count": 33,
                    "license": [{"URL": "https://creativecommons.org/licenses/by/4.0/"}],
                }
            }
        ).encode("utf-8")

    if "api.github.com/repos/" in url:
        repo = url.split("api.github.com/repos/")[-1]
        owner = repo.split("/")[0]
        return json.dumps(
            {
                "full_name": repo,
                "private": False,
                "description": f"Mocked open repository {repo}",
                "owner": {"login": owner},
                "license": {"spdx_id": "Apache-2.0"},
                "pushed_at": "2025-01-15T00:00:00Z",
                "stargazers_count": 420,
                "forks_count": 55,
                "default_branch": "main",
                "language": "C++",
                "topics": ["biomechanics", "simulation"],
            }
        ).encode("utf-8")

    raise AssertionError(f"Unexpected mock URL: {url}")


def test_allowlist_accepts_approved_and_blocks_unsafe_before_network(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    calls: list[str] = []

    def _fail_if_called(req, timeout=None):
        calls.append(req.full_url)
        raise AssertionError("Network must not be called for disallowed URLs")

    monkeypatch.setattr(urllib.request, "urlopen", _fail_if_called)
    client = PublicApiHttpClient(sleep_fn=lambda _: None)

    assert (
        validate_api_request_url(
            "https://export.arxiv.org/api/query?id_list=2303.09555",
            expected_source_api="arxiv",
        )
        == "export.arxiv.org"
    )

    bad_urls = [
        "http://export.arxiv.org/api/query?id_list=2303.09555",
        "https://evil.example.org/api/query",
        "https://user:pass@api.github.com/repos/opensim-org/opensim-core",
        "https://api.openalex.org/works?search=sci-hub",
        "https://api.crossref.org/works/10.1000/paywall-bypass",
        "https://api.github.com/repos/org/libgen-mirror",
    ]
    for bad in bad_urls:
        with pytest.raises(DisallowedApiHostError):
            client.get_bytes(bad)

    with pytest.raises(DisallowedApiHostError):
        client.get_bytes(
            "https://api.github.com/repos/opensim-org/opensim-core",
            expected_source_api="arxiv",
        )

    assert calls == []


def test_http_client_headers_timeout_backoff_and_rate_spacing(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    seen_headers: list[tuple[str, float | None]] = []
    sleeps: list[float] = []
    now = [100.0]

    def _fake_monotonic() -> float:
        return now[0]

    def _fake_sleep(secs: float) -> None:
        sleeps.append(secs)
        now[0] += secs

    attempt = [0]

    def _mock_open(self, req, timeout=None):
        seen_headers.append((req.get_header("User-agent"), timeout))
        attempt[0] += 1
        if attempt[0] == 1:
            hdrs = email.message.Message()
            raise urllib.error.HTTPError(req.full_url, 429, "Too Many Requests", hdrs, io.BytesIO(b""))
        if attempt[0] == 2:
            hdrs = email.message.Message()
            raise urllib.error.HTTPError(req.full_url, 503, "Service Unavailable", hdrs, io.BytesIO(b""))
        return _FakeHttpResponse(_mock_payload_for_url(req.full_url), status=200)

    monkeypatch.setattr(urllib.request.OpenerDirector, "open", _mock_open)
    client = PublicApiHttpClient(
        timeout_s=15.0,
        min_spacing_s=0.40,
        max_retries=3,
        backoff_base_s=1.0,
        sleep_fn=_fake_sleep,
        monotonic_fn=_fake_monotonic,
    )

    status, _, _ = client.get_text(
        "https://export.arxiv.org/api/query?id_list=2303.09555",
        expected_source_api="arxiv",
    )
    assert status == 200
    assert seen_headers[0] == (USER_AGENT, 15.0)
    # 429 backoff (1.0s), then 503 backoff (2.0s)
    assert sleeps == [1.0, 2.0]

    # Immediate second request to arXiv must respect >= 0.35s spacing
    sleeps.clear()
    status2, _, _ = client.get_text(
        "https://export.arxiv.org/api/query?id_list=2210.00137",
        expected_source_api="arxiv",
    )
    assert status2 == 200
    assert len(sleeps) == 1
    assert sleeps[0] >= 0.35


def test_mocked_five_api_clients_and_fail_closed_checks(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def _mock_open(self, req, timeout=None):
        return _FakeHttpResponse(_mock_payload_for_url(req.full_url), status=200)

    monkeypatch.setattr(urllib.request.OpenerDirector, "open", _mock_open)
    client = PublicApiHttpClient(sleep_fn=lambda _: None)

    rec_arxiv = fetch_arxiv_record(
        _make_spec(record_id="t_arxiv", source_api="arxiv", query_identifier="2303.09555"),
        client,
    )
    assert rec_arxiv.url == "https://arxiv.org/abs/2303.09555"
    assert rec_arxiv.license_id == "arXiv-OA"
    assert rec_arxiv.extracted_parameters["primary_category"] == "cs.RO"

    rec_pm = fetch_pubmed_record(
        _make_spec(record_id="t_pm", source_api="pubmed", query_identifier="31438549"),
        client,
    )
    assert rec_pm.url == "https://pubmed.ncbi.nlm.nih.gov/31438549/"
    assert rec_pm.extracted_parameters["pmcid"] == "PMC31438549"
    assert rec_pm.extracted_parameters["journal_or_venue"] == "Sensors (Basel)"

    # OpenAlex http:// oa_url must normalize cleanly to https://doi.org/<doi>
    rec_oa = fetch_openalex_record(
        _make_spec(
            record_id="t_oa",
            source_api="openalex",
            query_identifier="10.1109/robosoft.2018.8404904",
        ),
        client,
    )
    assert rec_oa.url == "https://doi.org/10.1109/robosoft.2018.8404904"
    assert rec_oa.license_id == "CC-BY-4.0"
    assert rec_oa.extracted_parameters["cited_by_count"] == 42

    # Also test OpenAlex fallback to https://openalex.org/<id> when oa_url is empty and no DOI
    fallback_url = _normalize_openalex_url(
        {"id": "http://openalex.org/W999", "open_access": {"is_oa": True, "oa_url": ""}},
        doi_val=None,
    )
    assert fallback_url == "https://openalex.org/W999"

    rec_cr = fetch_crossref_record(
        _make_spec(
            record_id="t_cr",
            source_api="crossref",
            query_identifier="10.1371/journal.pcbi.1008493",
        ),
        client,
    )
    assert rec_cr.url == "https://doi.org/10.1371/journal.pcbi.1008493"
    assert rec_cr.license_id == "CC-BY-4.0"
    assert rec_cr.extracted_parameters["journal_or_venue"] == "PLoS Computational Biology"

    rec_gh = fetch_github_record(
        _make_spec(
            record_id="t_gh",
            source_api="github",
            query_identifier="opensim-org/opensim-core",
        ),
        client,
    )
    assert rec_gh.url == "https://github.com/opensim-org/opensim-core"
    assert rec_gh.license_id == "Apache-2.0"
    assert rec_gh.extracted_parameters["language"] == "C++"

    # Fail-closed checks: private GitHub repo, NOASSERTION license, OpenAlex is_oa=False, Crossref no license
    def _bad_open(self, req, timeout=None):
        u = req.full_url
        if "api.github.com/repos/priv/repo" in u:
            return _FakeHttpResponse(json.dumps({"full_name": "priv/repo", "private": True, "license": {"spdx_id": "MIT"}}).encode())
        if "api.github.com/repos/noass/repo" in u:
            return _FakeHttpResponse(json.dumps({"full_name": "noass/repo", "private": False, "license": {"spdx_id": "NOASSERTION"}}).encode())
        if "api.openalex.org" in u:
            return _FakeHttpResponse(json.dumps({"results": [{"open_access": {"is_oa": False}}]}).encode())
        if "api.crossref.org" in u:
            return _FakeHttpResponse(json.dumps({"message": {"DOI": "10.1000/closed", "title": ["Closed"], "license": []}}).encode())
        raise AssertionError(u)

    monkeypatch.setattr(urllib.request.OpenerDirector, "open", _bad_open)
    with pytest.raises(HarvesterError):
        fetch_github_record(_make_spec(source_api="github", query_identifier="priv/repo"), client)
    with pytest.raises(HarvesterError):
        fetch_github_record(_make_spec(source_api="github", query_identifier="noass/repo"), client)
    with pytest.raises(HarvesterError):
        fetch_openalex_record(_make_spec(source_api="openalex", query_identifier="10.1000/closed"), client)
    with pytest.raises(HarvesterError):
        fetch_crossref_record(_make_spec(source_api="crossref", query_identifier="10.1000/closed"), client)


def test_run_live_harvest_verify_only_and_write_mocked(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    def _mock_open(self, req, timeout=None):
        return _FakeHttpResponse(_mock_payload_for_url(req.full_url), status=200)

    monkeypatch.setattr(urllib.request.OpenerDirector, "open", _mock_open)
    client = PublicApiHttpClient(sleep_fn=lambda _: None)

    out_dir = tmp_path / "harvest_out"
    res_verify_none = run_live_harvest(out_dir=None, verify_only=True, client=client)
    assert res_verify_none["ok"] is True
    assert res_verify_none["verify_only"] is True
    assert res_verify_none["wrote_files"] is False
    assert res_verify_none["out_dir"] is None

    res_verify = run_live_harvest(out_dir=out_dir, verify_only=True, client=client)
    assert res_verify["ok"] is True
    assert res_verify["verify_only"] is True
    assert res_verify["wrote_files"] is False
    assert res_verify["record_count"] == len(CURATED_QUERY_CATALOG)
    assert not out_dir.exists()

    res_write = run_live_harvest(out_dir=out_dir, verify_only=False, client=client)
    assert res_write["ok"] is True
    assert res_write["wrote_files"] is True
    assert (out_dir / "verified_snapshot.json").is_file()
    assert (out_dir / "manifest.cnsa2.json").is_file()

    # Verify offline with network blocked
    def _no_net(*args: Any, **kwargs: Any):
        raise AssertionError("Network must not be used during offline verification")

    monkeypatch.setattr(socket, "create_connection", _no_net)
    monkeypatch.setattr(urllib.request, "urlopen", _no_net)
    ver = verify_cache(out_dir, raise_on_error=True)
    assert ver.ok is True
    assert ver.record_count == len(CURATED_QUERY_CATALOG)


def test_tracked_data_snapshot_verifies_offline_with_full_coverage(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def _no_net(*args: Any, **kwargs: Any):
        raise AssertionError("Network attempted while verifying tracked data/")

    monkeypatch.setattr(socket, "create_connection", _no_net)
    monkeypatch.setattr(urllib.request, "urlopen", _no_net)

    data_dir = Path(__file__).resolve().parents[1] / "data"
    ver = verify_cache(data_dir, raise_on_error=True)
    assert ver.ok is True
    assert ver.status == "VERIFIED_INTACT"
    assert ver.merkle_match is True
    assert ver.record_count >= 20

    snapshot = load_verified_snapshot(data_dir)
    assert snapshot.constitutional_flags == dict(CONSTITUTIONAL_FLAGS)
    assert set(snapshot.institution_groups_covered) == set(INSTITUTION_GROUPS)
    assert set(snapshot.frontier_clusters_covered) == set(FRONTIER_CLUSTERS)
    assert set(snapshot.source_apis_used) == set(SOURCE_APIS)

    counts = {grp: 0 for grp in INSTITUTION_GROUPS}
    for rec in snapshot.records:
        counts[rec.institution_group] += 1
        assert rec.is_open_access is True
        assert rec.metadata_only is True
        assert rec.http_status == 200
        assert rec.url.startswith("https://")
        assert rec.query_url.startswith("https://")

    for grp in ("mit", "stanford", "harvard", "caltech"):
        assert counts[grp] >= MIN_RECORDS_US_GROUP
    assert counts["global_frontier"] >= MIN_RECORDS_GLOBAL_FRONTIER

    forbidden_zoe_sibling_keys = {
        "stature_m",
        "q_ratio",
        "kloster_tau",
        "mni_span_mm",
        "alpha_ema",
        "enter_threshold",
        "exit_threshold",
        "cortex_vertices",
        "torque_limit_nm",
        "max_contact_n",
        "auxetic_poisson_min",
        "modulus_pa",
        "tendon_modulus_pa",
        "snr_min",
        "impedance_stiffness",
        "event_sparsity",
        "gentle_touch_max_n",
        "dt_s",
        "flexion_max_deg",
    }
    for spec in CURATED_QUERY_CATALOG:
        assert not (forbidden_zoe_sibling_keys & set(spec.extracted_parameters.keys()))

    by_id = {rec.record_id: rec for rec in snapshot.records}
    for rec in snapshot.records:
        assert not (forbidden_zoe_sibling_keys & set(rec.extracted_parameters.keys()))

    stanford_opensim = by_id["stanford_opensim_biomech_pubmed"]
    assert stanford_opensim.pmid == "30048444"
    assert stanford_opensim.doi == "10.1371/journal.pcbi.1006223"
    assert "OpenSim" in stanford_opensim.title
    assert "Seth A" in stanford_opensim.authors_or_org

    oxcam_neuro = by_id["frontier_oxcam_neuromorphic_crossref"]
    assert oxcam_neuro.doi == "10.1162/neco_a_01367"
    assert "Spiking Neural Networks" in oxcam_neuro.title
    assert "Friedemann Zenke" in oxcam_neuro.authors_or_org
    assert "Tim P. Vogels" in oxcam_neuro.authors_or_org
