"""Offline unit and live API tests for Build 4 (Tosi 1,-1): dossier_filter.py."""

from __future__ import annotations

import concurrent.futures
import json
import os
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest

from neuro_suite import cli
from neuro_suite.builds import dossier_filter
from neuro_suite.core.formatting import EM_DASH
from neuro_suite.core.http import ApiError, HttpClient
from neuro_suite.core.validation import ValidationError

REAL_LIVE_DIR = Path("/home/cowboy/medical_research/neuro_oncology_live")


def _write_four_pillar_fixture(
    base: Path,
    *,
    trials_override: dict[str, Any] | None = None,
    em_dash_inject: bool = False,
) -> Path:
    sep = EM_DASH if em_dash_inject else "-"
    trials_data = trials_override or {
        "source": "Fixture ClinicalTrials",
        "retrieved_utc": "2026-11-27T00:00:00Z",
        "unique_nct_count": 3,
        "tracks": {
            "Meningioma_Targeted_and_Radioligand": [
                {
                    "nct_id": "NCT02523014",
                    "url": "https://clinicaltrials.gov/study/NCT02523014",
                    "title": f"Vismodegib and Abemaciclib {sep} Progressive Meningioma",
                    "phases": ["PHASE2"],
                    "status": "RECRUITING",
                    "enrollment": 124,
                    "lead_sponsor": "Alliance",
                    "conditions": ["Meningioma"],
                    "interventions": ["DRUG: Vismodegib", "DRUG: Abemaciclib"],
                    "us_site_count": 791,
                    "us_states_sample": [
                        "Alabama",
                        "Arizona",
                        "California",
                        "Colorado",
                        "Connecticut",
                        "District of Columbia",
                        "Florida",
                        "Georgia",
                        "Hawaii",
                        "Idaho",
                    ],
                    "primary_completion": "2027-01-01",
                },
                {
                    "nct_id": "NCT07428616",
                    "url": "https://clinicaltrials.gov/study/NCT07428616",
                    "title": "Zanzalintinib in Recurrent Meningioma",
                    "phases": ["PHASE2"],
                    "status": "RECRUITING",
                    "enrollment": 100,
                    "lead_sponsor": "Exelixis",
                    "conditions": ["Meningioma"],
                    "interventions": ["DRUG: Zanzalintinib"],
                    "us_site_count": 20,
                    "us_states_sample": [
                        "Arizona",
                        "California",
                        "Florida",
                        "Illinois",
                        "Massachusetts",
                        "Missouri",
                        "Nebraska",
                        "New Jersey",
                        "New York",
                        "North Carolina",
                    ],
                    "primary_completion": "2028-01-01",
                },
            ],
            "IDH_Mutant_Glioma": [
                {
                    "nct_id": "NCT05303519",
                    "url": "https://clinicaltrials.gov/study/NCT05303519",
                    "title": "Vorasidenib for IDH1 Mutant Glioma",
                    "phases": ["PHASE3"],
                    "status": "RECRUITING",
                    "enrollment": 300,
                    "lead_sponsor": "Servier",
                    "conditions": ["IDH1 Mutant Glioma"],
                    "interventions": ["DRUG: Vorasidenib"],
                    "us_site_count": 49,
                    "us_states": ["Illinois", "Missouri", "California"],
                    "us_states_sample": ["Illinois", "Missouri", "California"],
                    "primary_completion": "2027-09-01",
                }
            ],
        },
    }
    drugs_data = {
        "source": "Fixture ChEMBL",
        "retrieved_utc": "2026-11-27T00:00:00Z",
        "drug_count": 3,
        "drugs": [
            {
                "drug": "VORASIDENIB",
                "chembl_id": "CHEMBL4594366",
                "role": f"Neuro-Oncology (IDH1/2 mutant glioma {sep} FDA 2024)",
                "cns_mpo": 4.25,
                "bbb_class": "HIGH_CNS_LIKELY (>=4.0)",
                "mechanisms": ["Isocitrate dehydrogenase 1 inhibitor"],
            },
            {
                "drug": "ABEMACICLIB",
                "chembl_id": "CHEMBL3301610",
                "role": "Neuro-Oncology (CDK4/6, meningioma/glioma trials)",
                "cns_mpo": 3.55,
                "bbb_class": "MODERATE_BBB (3.0-3.99)",
                "mechanisms": ["Cyclin-dependent kinase 4 inhibitor"],
            },
            {
                "drug": "EVEROLIMUS",
                "chembl_id": "CHEMBL1908360",
                "role": "Neuro-Oncology (mTOR, SEGA/meningioma)",
                "cns_mpo": 1.2,
                "bbb_class": "LOW_PASSIVE_BBB (<3.0)",
                "mechanisms": ["mTOR inhibitor"],
            },
        ],
    }
    proteins_data = {
        "source": "Fixture UniProt",
        "retrieved_utc": "2026-11-27T00:00:00Z",
        "protein_count": 3,
        "proteins": [
            {
                "gene": "IDH1",
                "uniprot_acc": "O75874",
                "role": "Glioma Driver (IDH1)",
                "length_aa": 414,
                "unique_4mers": 400,
            },
            {
                "gene": "IDH2",
                "uniprot_acc": "P48735",
                "role": "Glioma Driver (IDH2)",
                "length_aa": 452,
                "unique_4mers": 440,
            },
            {
                "gene": "NF2",
                "uniprot_acc": "P35240",
                "role": "Meningioma Driver (Merlin)",
                "length_aa": 595,
                "unique_4mers": 580,
            },
        ],
        "top_homology_and_motif_pairs": [
            {
                "pair": "IDH1 <-> IDH2",
                "accessions": ["O75874", "P48735"],
                "jaccard_4mer": 0.25,
                "shared_4mers": 160,
            },
            {
                "pair": "NF2 <-> EGFR",
                "accessions": ["P35240", "P00533"],
                "jaccard_4mer": 0.01,
                "shared_4mers": 5,
            },
        ],
        "homolog_finder_best_matches": [
            {
                "query": "IDH1|O75874",
                "best_match": "IDH2|P48735",
                "jaccard_4mer": 0.25,
                "confidence": "medium",
                "query_role": "Glioma Driver (IDH1)",
                "match_role": "Glioma Driver (IDH2)",
            },
            {
                "query": "NF2|P35240",
                "best_match": "EGFR|P00533",
                "jaccard_4mer": 0.01,
                "confidence": "low",
                "query_role": "Meningioma Driver (Merlin)",
                "match_role": "GBM Driver",
            },
        ],
    }
    pubmed_data = {
        "source": "Fixture PubMed",
        "retrieved_utc": "2026-11-27T00:00:00Z",
        "article_count": 2,
        "topics": {
            "IDH_Mutant_Glioma_Vorasidenib": [
                {
                    "pmid": "37272534",
                    "url": "https://pubmed.ncbi.nlm.nih.gov/37272534/",
                    "year": "2023",
                    "journal": "NEJM",
                    "title": f"Vorasidenib in IDH1 or IDH2 Mutant Glioma {sep} INDIGO",
                    "abstract_excerpt": "Phase 3 trial in IDH1/2 mutant glioma.",
                }
            ],
            "Meningioma_Targeted_and_PRRT": [
                {
                    "pmid": "39000001",
                    "url": "https://pubmed.ncbi.nlm.nih.gov/39000001/",
                    "year": "2024",
                    "journal": "Neuro-Oncology",
                    "title": "NF2 Targeted Therapy in Progressive Meningioma",
                    "abstract_excerpt": "Evaluates SSTR2 and NF2 targets.",
                }
            ],
        },
    }

    (base / "clinical_trials_live.json").write_text(
        json.dumps(trials_data, ensure_ascii=False), encoding="utf-8"
    )
    (base / "chembl_bbb_cns_mpo.json").write_text(
        json.dumps(drugs_data, ensure_ascii=False), encoding="utf-8"
    )
    (base / "uniprot_biobert_homology.json").write_text(
        json.dumps(proteins_data, ensure_ascii=False), encoding="utf-8"
    )
    (base / "pubmed_evidence_live.json").write_text(
        json.dumps(pubmed_data, ensure_ascii=False), encoding="utf-8"
    )
    return base


def test_build4_module_contract_and_alias_dispatch(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    assert dossier_filter.BUILD_ID == "4"
    assert dossier_filter.SUBCOMMAND == "dossier"
    assert dossier_filter.ALIASES == ("dossier-filter",)
    assert dossier_filter.SISTER == "Tosi"
    assert dossier_filter.COORDS == (1, -1)

    _write_four_pillar_fixture(tmp_path)
    assert cli.main(["dossier", "--data-dir", str(tmp_path), "--subtype", "idh_glioma", "--json"]) == 0
    out_main = json.loads(capsys.readouterr().out)
    assert out_main["counts"]["trials"] == 1

    assert cli.main(["dossier-filter", "--data-dir", str(tmp_path), "--subtype", "idh_glioma", "--json"]) == 0
    out_alias = json.loads(capsys.readouterr().out)
    assert out_alias["counts"]["trials"] == 1


def test_validation_errors_exit_2_without_traceback(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    _write_four_pillar_fixture(tmp_path)
    bad_file = tmp_path / "not_a_dir.txt"
    bad_file.write_text("hi", encoding="utf-8")

    bad_arg_sets = [
        ["dossier", "--data-dir", str(tmp_path), "--state", "ZZ"],
        ["dossier", "--data-dir", str(tmp_path), "--region", "Atlantis"],
        ["dossier", "--data-dir", str(tmp_path), "--min-sites", "-1"],
        ["dossier", "--data-dir", str(tmp_path), "--min-mpo", "-0.1"],
        ["dossier", "--data-dir", str(tmp_path), "--min-mpo", "6.5"],
        ["dossier", "--data-dir", str(tmp_path), "--subtype", "   "],
        ["dossier", "--data-dir", str(tmp_path), "--gene", "   "],
        ["dossier", "--data-dir", ""],
        ["dossier", "--data-dir", "   "],
        ["dossier", "--data-dir", str(tmp_path / "does_not_exist")],
        ["dossier", "--data-dir", str(bad_file)],
        ["dossier", "--data-dir", str(tmp_path), "--out-dir", str(bad_file)],
        ["dossier", "--data-dir", str(tmp_path), "--out-dir", ""],
        ["dossier", "--data-dir", str(tmp_path), "--out-dir", "   "],
        ["dossier", "--data-dir", str(tmp_path), "--out-json", ""],
        ["dossier", "--data-dir", str(tmp_path), "--out-json", "   "],
        ["dossier", "--data-dir", str(tmp_path), "--out-md", ""],
        ["dossier", "--data-dir", str(tmp_path), "--out-md", "   "],
    ]
    for argv in bad_arg_sets:
        assert cli.main(argv) == 2
        err = capsys.readouterr().err
        assert "Validation error:" in err
        assert "Traceback" not in err

    with pytest.raises(ValidationError):
        dossier_filter.filter_dossier(data_dir=tmp_path, min_mpo=7.0)
    with pytest.raises(ValidationError):
        dossier_filter.filter_dossier(data_dir="")
    with pytest.raises(ValidationError):
        dossier_filter.filter_dossier(data_dir="   ")
    with pytest.raises(ValidationError):
        dossier_filter.filter_dossier(data_dir=tmp_path / "does_not_exist")
    with pytest.raises(ValidationError):
        dossier_filter.filter_dossier(data_dir=tmp_path, out_dir="   ")
    with pytest.raises(ValidationError):
        dossier_filter.refresh_dossier("")


def test_cross_pillar_subtype_gene_mpo_and_em_dash_hygiene(tmp_path: Path) -> None:
    _write_four_pillar_fixture(tmp_path, em_dash_inject=True)

    res = dossier_filter.filter_dossier(
        data_dir=tmp_path,
        subtype="idh_glioma",
        region="Midwest",
        min_sites=10,
        min_mpo=3.0,
        gene="IDH1",
    )
    assert res["advisory_only"] is True
    assert res["clinical_action_authorized"] is False
    assert res["sentience_claimed"] is False
    assert res["counts"]["trials"] == 1
    assert res["trials"][0]["nct_id"] == "NCT05303519"
    assert res["counts"]["drugs"] == 1
    assert res["drugs"][0]["drug"] == "VORASIDENIB"
    assert res["counts"]["proteins"] == 1
    assert res["proteins"][0]["gene"] == "IDH1"
    assert len(res["homology_pairs"]) == 1
    assert res["counts"]["pubmed_articles"] == 1
    assert EM_DASH not in json.dumps(res, ensure_ascii=False)

    md = dossier_filter.render_dossier_markdown(res)
    assert EM_DASH not in md
    assert "advisory_only=True" in md
    assert "NCT05303519" in md


def test_truncation_fix_live_fallback_and_no_unnecessary_calls(tmp_path: Path) -> None:
    _write_four_pillar_fixture(tmp_path)
    calls: list[str] = []

    class FakeClient(HttpClient):
        def fetch_json(self, url: str, **kwargs: Any) -> Any:
            calls.append(url)
            assert "NCT02523014" in url
            return {
                "protocolSection": {
                    "contactsLocationsModule": {
                        "locations": [
                            {"country": "United States", "state": "Alabama"},
                            {"country": "United States", "state": "Missouri"},
                            {"country": "United States", "state": "New York"},
                        ]
                    }
                }
            }

    # Case 1: NCT02523014 stops at Idaho in sample[:10], NCT07428616 already has Missouri in sample[:10]
    res = dossier_filter.filter_dossier(
        data_dir=tmp_path,
        subtype="meningioma",
        state="MO",
        client=FakeClient(),
    )
    assert len(calls) == 1
    assert res["live_fallback_queries"] == 1
    ncts = {t["nct_id"]: t for t in res["trials"]}
    assert "NCT02523014" in ncts
    assert "NCT07428616" in ncts
    assert ncts["NCT02523014"]["state_resolution"] == "live_nct_fallback"
    assert ncts["NCT07428616"]["state_resolution"] == "cached_sample"

    # Case 2: --no-live-fallback makes 0 calls and records truncated_unverified_nct_ids + warning
    calls.clear()
    res_nofb = dossier_filter.filter_dossier(
        data_dir=tmp_path,
        subtype="meningioma",
        state="MO",
        no_live_fallback=True,
        client=FakeClient(),
    )
    assert len(calls) == 0
    assert res_nofb["live_fallback_queries"] == 0
    assert res_nofb["truncated_unverified_nct_ids"] == ["NCT02523014"]
    assert any("NCT02523014" in w for w in res_nofb["warnings"])
    assert [t["nct_id"] for t in res_nofb["trials"]] == ["NCT07428616"]

    # Case 3: When full `us_states` is already present, 0 API calls are made
    calls.clear()
    res_full = dossier_filter.filter_dossier(
        data_dir=tmp_path,
        subtype="idh_glioma",
        state="MO",
        client=FakeClient(),
    )
    assert len(calls) == 0
    assert res_full["trials"][0]["state_resolution"] == "cached_full_states"

    # Case 4: Live fallback ApiError degrades gracefully with warning (exit 0 equivalent)
    class FailingClient(HttpClient):
        def fetch_json(self, url: str, **kwargs: Any) -> Any:
            raise ApiError("upstream 503", url=url, status_code=503)

    res_err = dossier_filter.filter_dossier(
        data_dir=tmp_path,
        subtype="meningioma",
        state="MO",
        client=FailingClient(),
    )
    assert [t["nct_id"] for t in res_err["trials"]] == ["NCT07428616"]
    assert any("NCT02523014" in w for w in res_err["warnings"])


def test_refresh_captures_full_us_states_and_fallback_handles_total_outage(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # Force pure-Python 4-mer Jaccard fallback in test to verify bio-bert optionality
    monkeypatch.setattr(dossier_filter, "_load_biobert_backend", lambda: None)

    twelve_states = [
        "Alabama",
        "Arizona",
        "California",
        "Colorado",
        "Florida",
        "Georgia",
        "Illinois",
        "Kansas",
        "Massachusetts",
        "Michigan",
        "Missouri",
        "New York",
    ]

    class FakeRefreshClient(HttpClient):
        def fetch_json(self, url: str, **kwargs: Any) -> Any:
            if "clinicaltrials.gov" in url:
                return {
                    "studies": [
                        {
                            "protocolSection": {
                                "identificationModule": {
                                    "nctId": "NCT02523014",
                                    "briefTitle": "Progressive Meningioma Multi-State",
                                },
                                "statusModule": {
                                    "overallStatus": "RECRUITING",
                                    "primaryCompletionDateStruct": {"date": "2027-01-01"},
                                },
                                "designModule": {
                                    "phases": ["PHASE2"],
                                    "enrollmentInfo": {"count": 124},
                                },
                                "conditionsModule": {"conditions": ["Meningioma"]},
                                "armsInterventionsModule": {
                                    "interventions": [{"type": "DRUG", "name": "Vismodegib"}]
                                },
                                "contactsLocationsModule": {
                                    "locations": [
                                        {"country": "United States", "state": st}
                                        for st in twelve_states
                                    ]
                                },
                                "sponsorCollaboratorsModule": {
                                    "leadSponsor": {"name": "Alliance"}
                                },
                            }
                        }
                    ]
                }
            if "molecule.json" in url:
                return {
                    "molecules": [
                        {
                            "molecule_chembl_id": "CHEMBL25",
                            "max_phase": 4,
                            "oral": True,
                            "molecule_properties": {
                                "full_mwt": 320.0,
                                "alogp": 2.1,
                                "psa": 55.0,
                                "hbd": 1,
                                "hba": 4,
                                "cx_most_bpka": 6.5,
                                "num_ro5_violations": 0,
                            },
                        }
                    ]
                }
            if "mechanism.json" in url:
                return {"mechanisms": [{"mechanism_of_action": "IDH1 inhibitor"}]}
            if "esearch.fcgi" in url:
                return {"esearchresult": {"idlist": ["37272534"]}}
            raise AssertionError(f"Unexpected JSON URL: {url}")

        def fetch_text(self, url: str, **kwargs: Any) -> str:
            if "rest.uniprot.org" in url:
                return ">sp|P00533|EGFR_HUMAN\n" + ("MRPSGTAGAALLALLAALCPASRALEEKKVCQGTSNKLTQLGTFEDHFLSLQRMFNNCEVVLGNLEITYVQRNYDLSFLKTIQEVAGYVLIALNTVERIPLENLQIIRGNMYYENSYALAVLSNYDANKTGLKELPMRNLQEILHGAVRFSNNPALCNVESIQWRDIVSSDFLSNMSMDFQNHLGSCQKCDPSCPNGSCWGAGEENCQKLTKIICAQQCSGRCRGKSPSDCCHNQCAAGCTGPRESDCLVCRKFRDEATCKDTCPPLMLYNPTTYQMDVNPEGKYSFGATCVKKCPRNYVVTDHGSCVRACGADSYEMEEDGVRKCKKCEGPCRKVCNGIGIGEFKDSLSINATNIKHFKNCTSISGDLHILPVAFRGDSFTHTPPLDPQELDILKTVKEITGFLLIQAWPENRTDLHAFENLEIIRGRTKQHGQFSLAVVSLNITSLGLRSLKEISDGDVIISGNKNLCYANTINWKKLFGTSGQKTKIISNRGENSCKATGQVCHALCSPEGCWGPEPRDCVSCRNVSRGRECVDKCNLLEGEPREFVENSECIQCHPECLPQAMNITCTGRGPDNCIQCAHYIDGPHCVKTCPAGVMGENNTLVWKYADAGHVCHLCHPNCTYGCTGPGLEGCPTNGPKIPSIATGMVGALLLLLVVALGIGLFMRRRHIVRKRTLRRLLQERELVEPLTPSGEAPNQALLRILKETEFKKIKVLGSGAFGTVYKGLWIPEGEKVKIPVAIKELREATSPKANKEILDEAYVMASVDNPHVCRLLGICLTSTVQLITQLMPFGCLLDYVREHKDNIGSQYLLNWCVQIAKGMNYLEDRRLVHRDLAARNVLVKTPQHVKITDFGLAKLLGAEEKEYHAEGGKVPIKWMALESILHRIYTHQSDVWSYGVTVWELMTFGSKPYDGIPASEISSILEKGERLPQPPICTIDVYMIMVKCWMIDADSRPKFRELIIEFSKMARDPQRYLVIQGDERMHLPSPTDSNFYRALMDEEDMDDVVDADEYLIPQQGFFSSPSTSRTPLLSSLSATSNNSTVACIDRNGLQSCPIKEDSFLQRYSSDPTGALTEDSIDDTFLPVPEYINQSVPKRPAGSVQNPVYHNQPLNPAPSRDPHYQDPHSTAVGNPEYLNTVQPTCVNSTFDSPAHWAQKGSHQISLDNPDYQQDFFPKEAKPNGIFKGSTAENAEYLRVAPQSSEFIGA")
            if "efetch.fcgi" in url:
                return (
                    "<PubmedArticleSet><PubmedArticle><MedlineCitation><PMID>37272534</PMID>"
                    "<Article><Journal><Title>NEJM</Title><JournalIssue><PubDate><Year>2023</Year>"
                    "</PubDate></JournalIssue></Journal><ArticleTitle>Meningioma and IDH1 Trial</ArticleTitle>"
                    "<Abstract><AbstractText>Clinical research summary.</AbstractText></Abstract>"
                    "</Article></MedlineCitation></PubmedArticle></PubmedArticleSet>"
                )
            raise AssertionError(f"Unexpected text URL: {url}")

    refresh_dir = tmp_path / "refreshed_dossier"
    info = dossier_filter.refresh_dossier(refresh_dir, client=FakeRefreshClient())
    assert Path(info["out_dir"]) == refresh_dir
    trials_json = json.loads((refresh_dir / "clinical_trials_live.json").read_text(encoding="utf-8"))
    first_trial = trials_json["tracks"]["Meningioma_Targeted_and_Radioligand"][0]
    assert len(first_trial["us_states"]) == 12
    assert "Missouri" in first_trial["us_states"]
    assert len(first_trial["us_states_sample"]) == 10
    assert "Missouri" not in first_trial["us_states_sample"]

    # Filtering refreshed dossier finds Missouri with 0 live fallback queries!
    res = dossier_filter.filter_dossier(
        data_dir=refresh_dir,
        subtype="meningioma",
        state="MO",
        no_live_fallback=True,
    )
    assert res["live_fallback_queries"] == 0
    assert res["counts"]["trials"] == 1
    assert res["trials"][0]["state_resolution"] == "cached_full_states"

    # Total API outage raises ApiError (CLI exit 1)
    class OutageClient(HttpClient):
        def fetch_json(self, url: str, **kwargs: Any) -> Any:
            raise ApiError("offline", url=url)

        def fetch_text(self, url: str, **kwargs: Any) -> str:
            raise ApiError("offline", url=url)

    with pytest.raises(ApiError):
        dossier_filter.refresh_dossier(tmp_path / "outage_dir", client=OutageClient())


def test_missing_corrupt_jsons_and_zero_matches_graceful(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    empty_dir = tmp_path / "empty_dossier"
    empty_dir.mkdir()
    (empty_dir / "clinical_trials_live.json").write_text("{corrupt", encoding="utf-8")

    out_json = tmp_path / "out.json"
    out_md = tmp_path / "out.md"
    rc = cli.main(
        [
            "dossier",
            "--data-dir",
            str(empty_dir),
            "--subtype",
            "nonexistent_xyz_subtype",
            "--out-json",
            str(out_json),
            "--out-md",
            str(out_md),
        ]
    )
    assert rc == 1
    captured = capsys.readouterr()
    assert "Error:" in captured.err
    assert "Traceback" not in captured.err
    assert not out_json.exists()
    assert not out_md.exists()

    # Partial degradation (>= 1 "ok" pillar) with zero subtype matches stays rc == 0
    partial_dir = tmp_path / "partial_dossier"
    partial_dir.mkdir()
    _write_four_pillar_fixture(partial_dir)
    (partial_dir / "pubmed_evidence_live.json").unlink()
    rc_partial = cli.main(
        [
            "dossier",
            "--data-dir",
            str(partial_dir),
            "--subtype",
            "nonexistent_xyz_subtype",
            "--out-json",
            str(out_json),
            "--out-md",
            str(out_md),
        ]
    )
    assert rc_partial == 0
    capsys.readouterr()
    parsed = json.loads(out_json.read_text(encoding="utf-8"))
    assert parsed["total_matches"] == 0
    assert parsed["pillar_status"]["trials"] == "ok"
    assert parsed["pillar_status"]["drugs"] == "ok"
    assert parsed["pillar_status"]["proteins"] == "ok"
    assert parsed["pillar_status"]["pubmed"] == "missing"
    assert len(parsed["warnings"]) >= 1
    md_text = out_md.read_text(encoding="utf-8")
    assert "Zero records matched" in md_text
    assert EM_DASH not in md_text


def test_binary_non_utf8_pillar_json_degrades_gracefully(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    _write_four_pillar_fixture(tmp_path)
    (tmp_path / "pubmed_evidence_live.json").write_bytes(b"\xff\xfe\x00\x80\x81")

    rc = cli.main(
        ["dossier", "--data-dir", str(tmp_path), "--subtype", "idh_glioma", "--json"]
    )
    captured = capsys.readouterr()
    assert rc == 0
    assert "Traceback" not in captured.err
    assert "Validation error:" not in captured.err
    assert EM_DASH not in captured.out

    data = json.loads(captured.out)
    assert data["pillar_status"] == {
        "trials": "ok",
        "drugs": "ok",
        "proteins": "ok",
        "pubmed": "error",
    }
    assert data["counts"]["trials"] == 1
    assert data["counts"]["pubmed_articles"] == 0
    assert any("pubmed" in w.lower() for w in data["warnings"])


def test_lone_utf16_surrogate_and_oversized_int_and_nonfinite_cns_mpo(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    # (a) Lone UTF-16 surrogate in pillar JSON succeeds cleanly (rc=0, no Validation error)
    surr_dir = tmp_path / "surrogate"
    surr_dir.mkdir()
    _write_four_pillar_fixture(surr_dir)
    (surr_dir / "pubmed_evidence_live.json").write_text(
        '{"topics":{"IDH_Mutant_Glioma_Vorasidenib":['
        '{"pmid":"37272534","url":"https://pubmed.ncbi.nlm.nih.gov/37272534/",'
        '"year":"2023","journal":"NEJM","title":"IDH1 Glioma \\ud800 Paper",'
        '"abstract_excerpt":"Text \\udfff excerpt"}]}}',
        encoding="utf-8",
    )

    out_json = tmp_path / "surr_out.json"
    out_md = tmp_path / "surr_out.md"
    rc_json = cli.main(
        [
            "dossier",
            "--data-dir",
            str(surr_dir),
            "--subtype",
            "idh_glioma",
            "--no-live-fallback",
            "--out-json",
            str(out_json),
            "--out-md",
            str(out_md),
            "--json",
        ]
    )
    cap_json = capsys.readouterr()
    assert rc_json == 0
    assert "Validation error:" not in cap_json.err
    assert "Traceback" not in cap_json.err
    assert EM_DASH not in cap_json.out
    parsed_surr = json.loads(cap_json.out)
    assert parsed_surr["counts"]["pubmed_articles"] == 1
    assert "\ud800" not in parsed_surr["pubmed_articles"][0]["title"]
    assert out_json.is_file()
    assert out_md.is_file()

    rc_md = cli.main(
        [
            "dossier",
            "--data-dir",
            str(surr_dir),
            "--subtype",
            "idh_glioma",
            "--no-live-fallback",
        ]
    )
    cap_md = capsys.readouterr()
    assert rc_md == 0
    assert "Validation error:" not in cap_md.err
    assert "37272534" in cap_md.out
    assert EM_DASH not in cap_md.out

    # (b) >4300-digit integer in 1 pillar JSON degrades gracefully to pillar_status == "error"
    bigint_dir = tmp_path / "bigint"
    bigint_dir.mkdir()
    _write_four_pillar_fixture(bigint_dir)
    (bigint_dir / "pubmed_evidence_live.json").write_text(
        '{"topics":{"T":[{"pmid":"1","n":' + ("9" * 5000) + "}]}}",
        encoding="utf-8",
    )
    rc_bigint = cli.main(
        [
            "dossier",
            "--data-dir",
            str(bigint_dir),
            "--subtype",
            "meningioma",
            "--no-live-fallback",
            "--json",
        ]
    )
    cap_bigint = capsys.readouterr()
    assert rc_bigint == 0
    assert "Validation error:" not in cap_bigint.err
    assert "Traceback" not in cap_bigint.err
    parsed_bigint = json.loads(cap_bigint.out)
    assert parsed_bigint["pillar_status"] == {
        "trials": "ok",
        "drugs": "ok",
        "proteins": "ok",
        "pubmed": "error",
    }
    assert parsed_bigint["counts"]["trials"] >= 1
    assert parsed_bigint["counts"]["pubmed_articles"] == 0

    # (c) Non-finite cns_mpo (NaN / Inf / -Inf) and bools rejected in _opt_float & excluded by --min-mpo
    assert dossier_filter._opt_float(float("nan")) is None
    assert dossier_filter._opt_float(float("inf")) is None
    assert dossier_filter._opt_float(float("-inf")) is None
    assert dossier_filter._opt_float(True) is None
    assert dossier_filter._opt_float(False) is None
    assert dossier_filter._opt_float(4.5) == 4.5

    mpo_dir = tmp_path / "nonfinite_mpo"
    mpo_dir.mkdir()
    _write_four_pillar_fixture(mpo_dir)
    (mpo_dir / "chembl_bbb_cns_mpo.json").write_text(
        '{"drugs":['
        '{"drug":"NAN_DRUG","chembl_id":"C1","role":"meningioma","cns_mpo":NaN},'
        '{"drug":"INF_DRUG","chembl_id":"C2","role":"meningioma","cns_mpo":Infinity},'
        '{"drug":"NINF_DRUG","chembl_id":"C3","role":"meningioma","cns_mpo":-Infinity},'
        '{"drug":"BOOL_DRUG","chembl_id":"C4","role":"meningioma","cns_mpo":true},'
        '{"drug":"OK","chembl_id":"C5","role":"meningioma","cns_mpo":4.5}'
        "]}",
        encoding="utf-8",
    )
    rc_mpo = cli.main(
        [
            "dossier",
            "--data-dir",
            str(mpo_dir),
            "--subtype",
            "meningioma",
            "--min-mpo",
            "4.0",
            "--no-live-fallback",
            "--json",
        ]
    )
    cap_mpo = capsys.readouterr()
    assert rc_mpo == 0
    parsed_mpo = json.loads(cap_mpo.out)
    assert [d["drug"] for d in parsed_mpo["drugs"]] == ["OK"]


def test_atomic_write_cleanup_and_concurrent_contention(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # 1. Failure cleanup check on mocked os.replace error
    keep_target = tmp_path / "keep.json"
    keep_target.write_text('{"ok": true}\n', encoding="utf-8")

    def _boom(_src: str | Path, _dst: str | Path) -> None:
        raise OSError("simulated replace failure")

    with monkeypatch.context() as m:
        m.setattr(os, "replace", _boom)
        with pytest.raises((RuntimeError, OSError)):
            dossier_filter._atomic_write_text(keep_target, '{"ok": false}\n')

    assert keep_target.read_text(encoding="utf-8") == '{"ok": true}\n'
    assert [p for p in tmp_path.iterdir() if p.name.endswith(".tmp")] == []

    # 2. Concurrent refresh_dossier writers + filter_dossier readers
    monkeypatch.setattr(dossier_filter, "_load_biobert_backend", lambda: None)
    refresh_dir = tmp_path / "concurrent_refresh"

    class FastRefreshClient(HttpClient):
        def fetch_json(self, url: str, **kwargs: Any) -> Any:
            if "clinicaltrials.gov" in url:
                return {
                    "studies": [
                        {
                            "protocolSection": {
                                "identificationModule": {
                                    "nctId": "NCT02523014",
                                    "briefTitle": "Concurrent Meningioma Trial",
                                },
                                "statusModule": {"overallStatus": "RECRUITING"},
                                "designModule": {"phases": ["PHASE2"]},
                                "conditionsModule": {"conditions": ["Meningioma"]},
                                "contactsLocationsModule": {
                                    "locations": [{"country": "United States", "state": "Missouri"}]
                                },
                                "sponsorCollaboratorsModule": {
                                    "leadSponsor": {"name": "Alliance"}
                                },
                            }
                        }
                    ]
                }
            if "molecule.json" in url:
                return {
                    "molecules": [
                        {
                            "molecule_chembl_id": "CHEMBL25",
                            "max_phase": 4,
                            "oral": True,
                            "molecule_properties": {
                                "full_mwt": 320.0,
                                "alogp": 2.1,
                                "psa": 55.0,
                                "hbd": 1,
                                "hba": 4,
                                "cx_most_bpka": 6.5,
                                "num_ro5_violations": 0,
                            },
                        }
                    ]
                }
            if "mechanism.json" in url:
                return {"mechanisms": [{"mechanism_of_action": "IDH1 inhibitor"}]}
            if "esearch.fcgi" in url:
                return {"esearchresult": {"idlist": ["37272534"]}}
            raise AssertionError(f"Unexpected JSON URL: {url}")

        def fetch_text(self, url: str, **kwargs: Any) -> str:
            if "rest.uniprot.org" in url:
                return ">sp|P35240|MERL_HUMAN\n" + ("MAGAIASRMSFSSLKRKQPKTFTVRIVTMDAEMEFNCEMKWKGKDLFDLVCRTLGLRETWFFGLQYTIKDTVAWLKMDKKVLDHDVSKEEPVTFHFLAKFYPENAEEELVQEITQHLFFLQVKKQILDEKIYCPPEASVLLASYAVQAKYGDYDPSVHKRGFLAQEELLPKRVINLYQMTPEMWEERITAWYAEHRGRARDEAEMEYLKIAQDLEMYGVNYFAIRNKKGTELLLGVDALGLHIYDPENRLTPKISFPWNEIRNISYSDKEFTIKPLDKKIDVFKFNSSKLRVNKLILQLCIGNHDLFMRRRKADSLEVQQMKAQAREEKARKQMERQRLQREMEK" )
            if "efetch.fcgi" in url:
                return (
                    "<PubmedArticleSet><PubmedArticle><MedlineCitation><PMID>37272534</PMID>"
                    "<Article><Journal><Title>NEJM</Title><JournalIssue><PubDate><Year>2023</Year>"
                    "</PubDate></JournalIssue></Journal><ArticleTitle>Meningioma Trial</ArticleTitle>"
                    "<Abstract><AbstractText>Summary.</AbstractText></Abstract>"
                    "</Article></MedlineCitation></PubmedArticle></PubmedArticleSet>"
                )
            raise AssertionError(f"Unexpected text URL: {url}")

    client = FastRefreshClient()
    dossier_filter.refresh_dossier(refresh_dir, client=client)

    def _run_refresh(_idx: int) -> None:
        dossier_filter.refresh_dossier(refresh_dir, client=client)

    def _run_reader(_idx: int) -> dict[str, str]:
        res = dossier_filter.filter_dossier(
            data_dir=refresh_dir,
            subtype="meningioma",
            state="MO",
            no_live_fallback=True,
        )
        return dict(res["pillar_status"])

    with concurrent.futures.ThreadPoolExecutor(max_workers=6) as pool:
        write_futs = [pool.submit(_run_refresh, i) for i in range(6)]
        read_futs = [pool.submit(_run_reader, i) for i in range(12)]
        for wf in write_futs:
            wf.result()
        read_statuses = [rf.result() for rf in read_futs]

    assert all(
        st == {"trials": "ok", "drugs": "ok", "proteins": "ok", "pubmed": "ok"}
        for st in read_statuses
    )
    assert [p for p in refresh_dir.iterdir() if p.name.endswith(".tmp")] == []

    # 3. Multi-process CLI --out-json / --out-md contention
    fixture_dir = tmp_path / "fixture"
    fixture_dir.mkdir()
    _write_four_pillar_fixture(fixture_dir)
    out_dir = tmp_path / "cli_out"
    out_dir.mkdir()
    out_json = out_dir / "dossier.json"
    out_md = out_dir / "dossier.md"

    procs = [
        subprocess.Popen(
            [
                sys.executable,
                "-m",
                "neuro_suite",
                "dossier",
                "--data-dir",
                str(fixture_dir),
                "--subtype",
                "idh_glioma",
                "--out-json",
                str(out_json),
                "--out-md",
                str(out_md),
            ],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
        )
        for _ in range(4)
    ]
    for proc in procs:
        _stdout, stderr = proc.communicate(timeout=30)
        assert proc.returncode == 0, f"stderr={stderr!r}"

    parsed = json.loads(out_json.read_text(encoding="utf-8"))
    assert parsed["counts"]["trials"] == 1
    assert EM_DASH not in out_md.read_text(encoding="utf-8")
    assert [p for p in out_dir.iterdir() if p.name.endswith(".tmp")] == []


def test_subprocess_cli_dossier_and_alias(tmp_path: Path) -> None:
    _write_four_pillar_fixture(tmp_path)
    proc = subprocess.run(
        [
            sys.executable,
            "-m",
            "neuro_suite",
            "dossier-filter",
            "--data-dir",
            str(tmp_path),
            "--subtype",
            "idh_glioma",
            "--json",
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode == 0
    data = json.loads(proc.stdout)
    assert data["counts"]["trials"] == 1
    assert data["advisory_only"] is True
    assert EM_DASH not in proc.stdout


def test_cli_out_dir_writes_filtered_outputs_without_refresh(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    fixture_dir = tmp_path / "fixture"
    fixture_dir.mkdir()
    _write_four_pillar_fixture(fixture_dir)

    out_dir = tmp_path / "nested" / "dossier_out"
    rc = cli.main(
        [
            "dossier",
            "--data-dir",
            str(fixture_dir),
            "--subtype",
            "idh_glioma",
            "--out-dir",
            str(out_dir),
        ]
    )
    assert rc == 0
    capsys.readouterr()

    out_json = out_dir / "dossier_filtered.json"
    out_md = out_dir / "dossier_filtered.md"
    assert out_json.is_file()
    assert out_md.is_file()

    parsed = json.loads(out_json.read_text(encoding="utf-8"))
    assert parsed["advisory_only"] is True
    assert parsed["counts"]["trials"] == 1
    assert EM_DASH not in out_md.read_text(encoding="utf-8")

    # Explicit --out-json overrides only the JSON path while --out-dir still receives dossier_filtered.md
    custom_json = tmp_path / "custom_filtered.json"
    out_dir2 = tmp_path / "dossier_out2"
    rc2 = cli.main(
        [
            "dossier",
            "--data-dir",
            str(fixture_dir),
            "--subtype",
            "idh_glioma",
            "--out-dir",
            str(out_dir2),
            "--out-json",
            str(custom_json),
        ]
    )
    assert rc2 == 0
    capsys.readouterr()
    assert custom_json.is_file()
    assert not (out_dir2 / "dossier_filtered.json").exists()
    assert (out_dir2 / "dossier_filtered.md").is_file()


def test_out_dir_empty_whitespace_dot_and_ok_zero_matches(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    fixture_dir = tmp_path / "fixture"
    fixture_dir.mkdir()
    _write_four_pillar_fixture(fixture_dir)

    cwd_dir = tmp_path / "cwd_sandbox"
    cwd_dir.mkdir()
    monkeypatch.chdir(cwd_dir)

    for bad_flag in ("--out-dir", "--out-json", "--out-md"):
        for bad_out in ("", "   "):
            rc_bad = cli.main([
                "dossier",
                "--data-dir",
                str(fixture_dir),
                "--subtype",
                "idh_glioma",
                bad_flag,
                bad_out,
            ])
            err = capsys.readouterr().err
            assert rc_bad == 2
            assert "Validation error:" in err
            assert "Traceback" not in err

    assert not (cwd_dir / "   ").exists()
    assert not (cwd_dir / "dossier_filtered.json").exists()
    assert not (cwd_dir / "dossier_filtered.md").exists()

    # Whitespace-padded --out-dir trims cleanly without creating padded dir
    trimmed_out = tmp_path / "trimmed_out"
    rc_trim = cli.main([
        "dossier",
        "--data-dir",
        str(fixture_dir),
        "--subtype",
        "idh_glioma",
        "--out-dir",
        f"  {trimmed_out}  ",
    ])
    assert rc_trim == 0
    capsys.readouterr()
    assert (trimmed_out / "dossier_filtered.json").is_file()
    assert (trimmed_out / "dossier_filtered.md").is_file()
    assert not (tmp_path / f"  {trimmed_out.name}  ").exists()

    # "--out-dir ." remains valid and writes into CWD
    rc_dot = cli.main([
        "dossier",
        "--data-dir",
        str(fixture_dir),
        "--subtype",
        "nonexistent_xyz_subtype",
        "--out-dir",
        ".",
    ])
    assert rc_dot == 0
    out_dot = capsys.readouterr().out
    assert "Zero records matched" in out_dot
    assert EM_DASH not in out_dot
    dot_json = json.loads((cwd_dir / "dossier_filtered.json").read_text(encoding="utf-8"))
    assert dot_json["total_matches"] == 0
    assert all(st == "ok" for st in dot_json["pillar_status"].values())


@pytest.mark.live
def test_live_dossier_truncation_recovery_and_refresh(tmp_path: Path) -> None:
    if not REAL_LIVE_DIR.is_dir():
        pytest.skip("Reference neuro_oncology_live directory not present")

    res = dossier_filter.filter_dossier(
        data_dir=REAL_LIVE_DIR,
        subtype="meningioma",
        state="MO",
    )
    assert res["advisory_only"] is True
    nct_ids = {t["nct_id"] for t in res["trials"]}
    assert "NCT02523014" in nct_ids
    assert res["live_fallback_queries"] >= 1
    assert EM_DASH not in json.dumps(res, ensure_ascii=False)

    refresh_out = tmp_path / "live_refresh"
    dossier_filter.refresh_dossier(refresh_out)
    assert (refresh_out / "clinical_trials_live.json").is_file()
    assert (refresh_out / "chembl_bbb_cns_mpo.json").is_file()
    assert (refresh_out / "uniprot_biobert_homology.json").is_file()
    assert (refresh_out / "pubmed_evidence_live.json").is_file()
    p1 = json.loads((refresh_out / "clinical_trials_live.json").read_text(encoding="utf-8"))
    all_trials = [
        row
        for rows in p1["tracks"].values()
        for row in rows
        if isinstance(row, dict) and row.get("nct_id")
    ]
    assert len(all_trials) >= 1
    assert all("us_states" in t for t in all_trials)
