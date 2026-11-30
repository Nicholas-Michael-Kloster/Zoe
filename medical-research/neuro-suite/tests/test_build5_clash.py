"""Unit and live integration tests for Build 5 (Mono: clash-audit & fda_clash_auditor.py)."""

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

import fda_clash_auditor  # noqa: E402
from neuro_suite import cli  # noqa: E402
from neuro_suite.builds import clash_auditor  # noqa: E402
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


def test_build5_metadata_cli_and_shim_exports() -> None:
    assert clash_auditor.BUILD_ID == 5
    assert clash_auditor.SISTER == "Mono"
    assert clash_auditor.COORDS == (2, -1)
    assert clash_auditor.SUBCOMMAND == "clash-audit"

    assert cli.main(["clash-audit", "--help"]) == 0
    assert fda_clash_auditor.main(["--help"]) == 0

    for sym in (
        "ENZYMES",
        "RISK_PATTERNS",
        "CLASS_KEYWORDS",
        "clean_str",
        "compute_cns_mpo",
        "fetch_fda_label",
        "fetch_chembl_bbb",
        "fetch_rxnorm_info",
        "fetch_dailymed_spls",
        "extract_cyp_roles",
        "audit_regimen",
        "render_markdown",
        "main",
    ):
        assert hasattr(fda_clash_auditor, sym)


@pytest.mark.parametrize(
    "bad_drugs",
    [
        [],
        ["vorasidenib"],
        ["", "  "],
        ["vorasidenib", ""],
        ["vorasidenib", "VORASIDENIB"],
    ],
)
def test_validation_errors_and_cli_exit_2(
    bad_drugs: list[str],
    capsys: pytest.CaptureFixture[str],
) -> None:
    with pytest.raises(ValidationError):
        clash_auditor.audit_regimen(bad_drugs)

    rc_cli = cli.main(["clash-audit", *bad_drugs])
    err_cli = capsys.readouterr().err
    assert rc_cli == 2
    assert "Traceback" not in err_cli
    assert EM_DASH not in err_cli

    rc_shim = fda_clash_auditor.main(bad_drugs)
    err_shim = capsys.readouterr().err
    assert rc_shim == 2
    assert "Traceback" not in err_shim
    assert EM_DASH not in err_shim


def test_cns_mpo_delegates_to_core() -> None:
    expected = compute_cns_mpo_score(295.41, 1.32, 65.2, 2, None)
    assert expected == 5.5
    assert clash_auditor.compute_cns_mpo(295.41, 1.32, 65.2, 2, None) == expected
    assert fda_clash_auditor.compute_cns_mpo(295.41, 1.32, 65.2, 2, None) == expected
    assert fda_clash_auditor.compute_cns_mpo(None, 1.0, 50.0, 1, None) is None
    assert "cyp1a2" not in clash_auditor.CLASS_KEYWORDS["vorasidenib"]


def test_extract_cyp_roles_rimegepant_dexamethasone_and_peers() -> None:
    rimegepant_label = {
        "drug_query": "rimegepant",
        "generic_names": ["RIMEGEPANT SULFATE"],
        "brand_names": ["NURTEC ODT"],
        "drug_interactions": (
            "7.1 Effect of Other Drugs on NURTEC ODT. "
            "Strong CYP3A4 Inhibitors: Avoid concomitant administration of NURTEC ODT with strong inhibitors of CYP3A4. "
            "Moderate CYP3A4 Inhibitors: Avoid another dose within 48 hours when coadministered with a moderate inhibitor of CYP3A4. "
            "Strong and Moderate CYP3A Inducers: Avoid concomitant administration of NURTEC ODT with strong or moderate inducers of CYP3A. "
            "P-gp and BCRP Inhibitors: Avoid concomitant administration of NURTEC ODT with inhibitors of P-gp or BCRP. "
            "7.2 Effect of NURTEC ODT on Other Drugs. "
            "No clinically significant differences in the pharmacokinetics of midazolam (sensitive CYP3A4 substrate) were observed."
        ),
        "clinical_pharmacology": (
            "Rimegepant is a substrate of CYP3A4 and CYP2C9, and is a substrate of P-gp and BCRP. "
            "Rimegepant is not an inducer of CYP1A2, CYP2B6, or CYP3A4 at clinically relevant concentrations. "
            "Rimegepant is not an inhibitor of CYP1A2, 2B6, 2C9, 2C19, 2D6, or UGT1A1 at clinically relevant concentrations. "
            "However, rimegepant is a weak inhibitor of CYP3A4 with time-dependent inhibition."
        ),
    }
    rim_roles = clash_auditor.extract_cyp_roles(rimegepant_label)
    assert {"CYP3A4", "CYP2C9", "P-gp", "BCRP"}.issubset(rim_roles["substrate"])
    assert rim_roles["inducer"] == set()
    assert "CYP3A4" not in rim_roles["inhibitor"]

    dex_label = {
        "drug_query": "dexamethasone",
        "generic_names": ["DEXAMETHASONE"],
        "brand_names": ["DECADRON"],
        "drug_interactions": (
            "Drugs which induce cytochrome P450 3A4 (CYP 3A4) enzyme activity "
            "(e.g., barbiturates, phenytoin, carbamazepine, rifampin) may enhance the metabolism of corticosteroids. "
            "Drugs which inhibit CYP 3A4 (e.g., ketoconazole) have the potential to result in increased plasma concentrations of corticosteroids. "
            "Dexamethasone is a moderate inducer of CYP 3A4."
        ),
        "clinical_pharmacology": "",
    }
    dex_roles = clash_auditor.extract_cyp_roles(dex_label)
    assert dex_roles["inducer"] == {"CYP3A4"}
    assert dex_roles["substrate"] == {"CYP3A4"}

    cbz_label = {
        "drug_query": "carbamazepine",
        "generic_names": ["CARBAMAZEPINE"],
        "brand_names": ["TEGRETOL"],
        "drug_interactions": (
            "Carbamazepine is metabolized by CYP3A4. "
            "Strong CYP3A4 inducers such as carbamazepine should be avoided with temsirolimus."
        ),
        "clinical_pharmacology": (
            "Carbamazepine is a potent inducer of hepatic 3A4 and is also known to be an inducer of CYP1A2, 2B6, 2C8/9/19."
        ),
    }
    cbz_roles = clash_auditor.extract_cyp_roles(cbz_label)
    assert {"CYP3A4", "CYP1A2", "CYP2C9", "CYP2C19"}.issubset(cbz_roles["inducer"])
    assert cbz_roles["substrate"] == {"CYP3A4"}

    vora_label = {
        "drug_query": "vorasidenib",
        "generic_names": ["VORASIDENIB"],
        "brand_names": ["VORANIGO"],
        "drug_interactions": (
            "Strong and Moderate CYP1A2 Inhibitors: Avoid concomitant use. "
            "Moderate CYP1A2 Inducers: Avoid concomitant use. "
            "CYP3A, CYP2C9, CYP2C19, and UGT Substrates: Vorasidenib is an inducer of CYP3A, CYP2C9, CYP2C19, and UGT. "
            "BCRP Substrates: Vorasidenib is an inhibitor of BCRP."
        ),
        "clinical_pharmacology": (
            "Vorasidenib is primarily metabolized by CYP1A2 with minor contributions from CYP2C9, CYP2C19, CYP2D6, and CYP3A. "
            "Vorasidenib is not a substrate of P-gp, BCRP, or OATP1B1."
        ),
    }
    vora_roles = clash_auditor.extract_cyp_roles(vora_label)
    assert {"CYP1A2", "CYP2C9", "CYP2C19", "CYP2D6", "CYP3A"}.issubset(vora_roles["substrate"])
    assert "P-gp" not in vora_roles["substrate"]
    assert "BCRP" not in vora_roles["substrate"]
    assert {"CYP3A", "CYP2C9", "CYP2C19", "UGT"}.issubset(vora_roles["inducer"])
    assert "BCRP" in vora_roles["inhibitor"]

    fluc_label = {
        "drug_query": "fluconazole",
        "generic_names": ["FLUCONAZOLE"],
        "brand_names": ["DIFLUCAN"],
        "drug_interactions": (
            "Voriconazole : Voriconazole is a substrate for both CYP2C9 and CYP3A4 isoenzymes. "
            "Fluconazole is a moderate CYP2C9 and CYP3A4 inhibitor. "
            "Fluconazole is also a strong inhibitor of CYP2C19. "
            "Although not specifically studied, fluconazole has the potential to increase the systemic exposure of "
            "other non-steroidal anti-inflammatory drugs (NSAIDs) that are metabolized by CYP2C9. "
            "Tolvaptan : Plasma exposure to tolvaptan is significantly increased when tolvaptan, a CYP3A4 substrate, "
            "is coadministered with fluconazole, a moderate CYP3A4 inhibitor."
        ),
        "clinical_pharmacology": "",
    }
    fluc_roles = clash_auditor.extract_cyp_roles(fluc_label)
    assert {"CYP2C9", "CYP2C19", "CYP3A4"}.issubset(fluc_roles["inhibitor"])
    assert fluc_roles["substrate"] == set()

    lev_label = {
        "drug_query": "levetiracetam",
        "generic_names": ["LEVETIRACETAM"],
        "brand_names": ["KEPPRA"],
        "drug_interactions": "",
        "clinical_pharmacology": (
            "Levetiracetam and its major metabolite are neither inhibitors of, nor high affinity substrates for, "
            "human liver cytochrome P450 isoforms, epoxide hydrolase or UDP-glucuronidation enzymes."
        ),
    }
    assert clash_auditor.extract_cyp_roles(lev_label) == {
        "inducer": set(),
        "inhibitor": set(),
        "substrate": set(),
    }


def test_risk_flags_all_6_categories_and_qt_negation() -> None:
    text = (
        "Seizure threshold reduction and convulsions may occur. "
        "Prolongation of the QT interval and torsades de pointes reported. "
        "Hepatotoxicity with elevated transaminases ALT and AST noted. "
        "Serotonin syndrome can occur with serotonergic agents. "
        "Active or latent peptic ulcers and gastrointestinal hemorrhage possible. "
        "Central nervous system depression and somnolence observed."
    )
    flags = clash_auditor._scan_risk_flags(text)
    assert len(flags) == 6

    neg_qt = "In a thorough QT study, the drug does not prolong the QT interval and shows no clinically significant QT prolongation."
    neg_flags = clash_auditor._scan_risk_flags(neg_qt)
    assert "QT Prolongation / Arrhythmia" not in neg_flags


def test_http_404_vs_503_rxnorm_dailymed_and_envelope_mocked(tmp_path: Path) -> None:
    requested_urls: list[str] = []

    def _mock_opener(req: urllib.request.Request, timeout: float = 15.0) -> _FakeResponse:
        url = req.full_url
        requested_urls.append(url)
        assert "/REST/interaction/" not in url

        if "rxnav.nlm.nih.gov/REST/rxcui.json" in url:
            if "Nurtec" in url:
                return _FakeResponse(json.dumps({"idGroup": {"rxnormId": ["2282314"]}}).encode())
            return _FakeResponse(json.dumps({"idGroup": {"rxnormId": ["114477"]}}).encode())
        if "rxnav.nlm.nih.gov/REST/rxcui/2282314/properties.json" in url:
            return _FakeResponse(json.dumps({"properties": {"tty": "BN", "name": "Nurtec"}}).encode())
        if "rxnav.nlm.nih.gov/REST/rxcui/2282314/related.json" in url:
            return _FakeResponse(
                json.dumps(
                    {
                        "relatedGroup": {
                            "conceptGroup": [
                                {"tty": "IN", "conceptProperties": [{"rxcui": "2282307", "name": "rimegepant"}]}
                            ]
                        }
                    }
                ).encode()
            )
        if "rxnav.nlm.nih.gov/REST/rxcui/114477/properties.json" in url:
            return _FakeResponse(json.dumps({"properties": {"tty": "IN", "name": "carbamazepine"}}).encode())
        if "dailymed.nlm.nih.gov/dailymed/services/v2/spls.json" in url:
            return _FakeResponse(
                json.dumps(
                    {
                        "data": [
                            {"setid": "dm-set-123", "title": "SPL TITLE \u2014 TEST", "published_date": "2026-01-01"}
                        ]
                    }
                ).encode()
            )
        if "api.fda.gov/drug/label.json" in url:
            if "unknownxyz" in url:
                raise _http_error(url, 404, '{"error": {"code": "NOT_FOUND"}}')
            if "Nurtec" in url and "rimegepant" not in url:
                raise _http_error(url, 404, '{"error": {"code": "NOT_FOUND"}}')
            if "rimegepant" in url:
                return _FakeResponse(
                    json.dumps(
                        {
                            "results": [
                                {
                                    "set_id": "set-rim-1",
                                    "effective_time": "20260424",
                                    "openfda": {"generic_name": ["RIMEGEPANT"], "brand_name": ["NURTEC ODT"]},
                                    "drug_interactions": ["Rimegepant is a substrate of CYP3A4 \u2014 avoid strong inducers."],
                                    "precautions": ["Monitor carefully."],
                                }
                            ]
                        }
                    ).encode()
                )
            return _FakeResponse(
                json.dumps(
                    {
                        "results": [
                            {
                                "set_id": "set-cbz-1",
                                "effective_time": "20250101",
                                "openfda": {"generic_name": ["CARBAMAZEPINE"], "brand_name": ["TEGRETOL"]},
                                "drug_interactions": ["Carbamazepine is a potent inducer of hepatic 3A4."],
                                "precautions": ["Seizure control warning \u2014 monitor."],
                            }
                        ]
                    }
                ).encode()
            )
        if "ebi.ac.uk/chembl/api/data/molecule.json" in url:
            # Verify graceful ChEMBL degradation on 503
            raise _http_error(url, 503, "Service Unavailable")
        raise AssertionError(f"Unexpected URL: {url}")

    client = HttpClient(opener=_mock_opener, max_retries=0, host_intervals={})
    report = clash_auditor.audit_regimen(
        ["Nurtec", "carbamazepine"],
        use_rxnorm=True,
        use_dailymed=True,
        client=client,
    )
    assert report["advisory_only"] is True
    assert report["clinical_action_authorized"] is False
    assert report["sentience_claimed"] is False
    assert report["drug_profiles"][0]["fda_found"] is True
    assert report["drug_profiles"][0]["rxnorm"]["rxcui"] == "2282314"
    assert report["drug_profiles"][0]["rxnorm"]["ingredient_name"] == "rimegepant"
    assert report["drug_profiles"][0]["dailymed"]["found"] is True
    assert report["drug_profiles"][0]["chembl"]["found"] is False
    assert "error" in report["drug_profiles"][0]["chembl"]
    assert any(c["severity"] == "HIGH_REVIEW" for c in report["pairwise_clashes"])

    md = clash_auditor.render_markdown(report)
    assert "set-rim-1" in md
    assert EM_DASH not in md
    assert EM_DASH not in json.dumps(report, ensure_ascii=False)

    # OpenFDA 404 on unknown drug returns fda_found=False without raising
    rep_404 = clash_auditor.audit_regimen(["unknownxyz", "carbamazepine"], client=client)
    assert rep_404["drug_profiles"][0]["fda_found"] is False
    assert rep_404["drug_profiles"][1]["fda_found"] is True

    # OpenFDA 503 must propagate ApiError (not pretend fda_found=False)
    def _fail_openfda(req: urllib.request.Request, timeout: float = 15.0) -> _FakeResponse:
        raise _http_error(req.full_url, 503, "upstream down")

    failing_client = HttpClient(opener=_fail_openfda, max_retries=0, host_intervals={})
    with pytest.raises(ApiError):
        clash_auditor.audit_regimen(["rimegepant", "carbamazepine"], client=failing_client)

    # Sample files remain untouched check helper
    assert (WORKSPACE_ROOT / "sample_fda_audit.json").exists()


def test_cli_network_error_returns_exit_1_cleanly(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    def _boom(*args: Any, **kwargs: Any) -> Any:
        raise ApiError("OpenFDA unreachable", url="https://api.fda.gov", status_code=503)

    monkeypatch.setattr(clash_auditor, "audit_regimen", _boom)
    rc = cli.main(["clash-audit", "vorasidenib", "dexamethasone"])
    err = capsys.readouterr().err
    assert rc == 1
    assert "Error:" in err
    assert "Traceback" not in err


def test_risk_flags_clause_scoped_qt_negation() -> None:
    mixed_qt = (
        "At therapeutic doses DrugM does not prolong the QT interval, "
        "however overdose may cause torsades de pointes."
    )
    mixed_flags = clash_auditor._scan_risk_flags(mixed_qt)
    assert "QT Prolongation / Arrhythmia" in mixed_flags

    pure_neg_qt = "DrugM does not prolong the QT interval."
    assert "QT Prolongation / Arrhythmia" not in clash_auditor._scan_risk_flags(pure_neg_qt)


def test_extract_cyp_roles_compound_predicates_victim_auc_prefixes_modals_and_guards() -> None:
    # 1. Mixed positive + negative compound sentence (no enzyme bleed)
    mix_roles = clash_auditor.extract_cyp_roles(
        {
            "drug_query": "mixdrug",
            "drug_interactions": (
                "Mixdrug is a substrate of CYP3A4 and P-gp, "
                "and is not an inhibitor of CYP1A2, 2C9, 2C19, 2D6, or UGT1A1."
            ),
            "clinical_pharmacology": "",
        }
    )
    assert mix_roles == {
        "substrate": {"CYP3A4", "P-gp"},
        "inhibitor": set(),
        "inducer": set(),
    }

    # 2. Mixed positive substrate + positive inhibitor compound sentence (no cross-bleed)
    dual_roles = clash_auditor.extract_cyp_roles(
        {
            "drug_query": "dualdrug",
            "drug_interactions": "Dualdrug is a substrate of CYP3A4, and is a strong inhibitor of CYP2D6.",
            "clinical_pharmacology": "",
        }
    )
    assert dual_roles == {
        "substrate": {"CYP3A4"},
        "inhibitor": {"CYP2D6"},
        "inducer": set(),
    }

    # 3. Perpetrator-increased-victim-AUC phrasing (victim vs perpetrator vs third drug)
    auc_sentence = "Fluconazole, a moderate CYP3A4 inhibitor, increased tolvaptan AUC by 200%."
    tolv_roles = clash_auditor.extract_cyp_roles(
        {"drug_query": "tolvaptan", "drug_interactions": auc_sentence, "clinical_pharmacology": ""}
    )
    assert tolv_roles == {"substrate": {"CYP3A4"}, "inhibitor": set(), "inducer": set()}

    fluc_roles = clash_auditor.extract_cyp_roles(
        {"drug_query": "fluconazole", "drug_interactions": auc_sentence, "clinical_pharmacology": ""}
    )
    assert fluc_roles == {"inhibitor": {"CYP3A4"}, "inducer": set(), "substrate": set()}

    other_auc = "Ketoconazole, a strong CYP3A4 inhibitor, increased midazolam AUC by 500%."
    assert clash_auditor.extract_cyp_roles(
        {"drug_query": "tolvaptan", "drug_interactions": other_auc, "clinical_pharmacology": ""}
    ) == {"substrate": set(), "inhibitor": set(), "inducer": set()}

    # 4. Generic colon prefix and arbitrary colon prefix with explicit self-subject
    note_roles = clash_auditor.extract_cyp_roles(
        {
            "drug_query": "notetest",
            "drug_interactions": "Note: Notetest is primarily metabolized by CYP3A4.",
            "clinical_pharmacology": "",
        }
    )
    assert note_roles == {"substrate": {"CYP3A4"}, "inhibitor": set(), "inducer": set()}

    custom_prefix_roles = clash_auditor.extract_cyp_roles(
        {
            "drug_query": "notetest",
            "drug_interactions": "Special Note: Notetest is primarily metabolized by CYP2D6.",
            "clinical_pharmacology": "",
        }
    )
    assert custom_prefix_roles == {"substrate": {"CYP2D6"}, "inhibitor": set(), "inducer": set()}

    # 5. Modal perpetrator verbs + negation guard + victim guard
    modal_roles = clash_auditor.extract_cyp_roles(
        {
            "drug_query": "modaldrug",
            "drug_interactions": "Modaldrug may inhibit CYP2C19 and may induce CYP3A4.",
            "clinical_pharmacology": "",
        }
    )
    assert modal_roles == {"inhibitor": {"CYP2C19"}, "inducer": {"CYP3A4"}, "substrate": set()}

    modal_neg_roles = clash_auditor.extract_cyp_roles(
        {
            "drug_query": "modaldrug",
            "drug_interactions": (
                "Modaldrug may not inhibit CYP2C19. "
                "Avoid concomitant use of Modaldrug with drugs that may inhibit CYP3A4."
            ),
            "clinical_pharmacology": "",
        }
    )
    assert modal_neg_roles["inhibitor"] == set()

    # 6. Negated effect_perp in Section 7.2
    nurtec_neg_eff = clash_auditor.extract_cyp_roles(
        {
            "drug_query": "nurtec",
            "drug_interactions": (
                "7.2 Effect of NURTEC on Other Drugs. "
                "NURTEC did not increase the plasma exposure of midazolam (a sensitive CYP3A4 substrate)."
            ),
            "clinical_pharmacology": "",
        }
    )
    assert nurtec_neg_eff["inhibitor"] == set()

    # 7. Slash-expanded multi-enzyme appositive guard
    briv_roles = clash_auditor.extract_cyp_roles(
        {
            "drug_query": "brivastat",
            "drug_interactions": "Brivastat, a potent CYP2C8/9/19 inhibitor, may elevate concomitant exposure.",
            "clinical_pharmacology": "",
        }
    )
    assert briv_roles == {
        "inhibitor": {"CYP2C9", "CYP2C19"},
        "inducer": set(),
        "substrate": set(),
    }


def test_dailymed_spl_xml_fallback_and_errors() -> None:
    spl_xml = (
        '<document xmlns="urn:hl7-org:v3">'
        "<component><structuredBody><component><section>"
        '<code code="34073-7" codeSystem="2.16.840.1.113883.6.1"/>'
        "<text>Xmlprobe is a substrate of CYP3A4 \u2014 avoid strong inducers.</text>"
        "</section></component><component><section>"
        '<code code="34090-1" codeSystem="2.16.840.1.113883.6.1"/>'
        "<text>Xmlprobe is not an inhibitor of CYP2D6.</text>"
        "</section></component><component><section>"
        '<code code="43685-7" codeSystem="2.16.840.1.113883.6.1"/>'
        "<text>Monitor for somnolence.</text>"
        "</section></component></structuredBody></component></document>"
    )
    parsed = clash_auditor._parse_dailymed_spl_xml(spl_xml)
    assert "CYP3A4" in parsed["drug_interactions"]
    assert EM_DASH not in parsed["drug_interactions"]
    assert "CYP2D6" in parsed["clinical_pharmacology"]
    assert "somnolence" in parsed["warnings"]

    malformed = clash_auditor._parse_dailymed_spl_xml("<document><unclosed>")
    assert malformed["drug_interactions"] == ""
    assert malformed["warnings"] == ""

    def _xml_fallback_opener(req: urllib.request.Request, timeout: float = 15.0) -> _FakeResponse:
        url = req.full_url
        if "api.fda.gov/drug/label.json" in url:
            if "xmlprobe" in url:
                raise _http_error(url, 404, '{"error": {"code": "NOT_FOUND"}}')
            return _FakeResponse(
                json.dumps(
                    {
                        "results": [
                            {
                                "set_id": "set-cbz-2",
                                "effective_time": "20250101",
                                "openfda": {"generic_name": ["CARBAMAZEPINE"]},
                                "drug_interactions": ["Carbamazepine is a potent inducer of CYP3A4."],
                            }
                        ]
                    }
                ).encode()
            )
        if "dailymed.nlm.nih.gov/dailymed/services/v2/spls.json" in url:
            sid = "dm-xml-1" if "xmlprobe" in url else "set-cbz-2"
            return _FakeResponse(
                json.dumps({"data": [{"setid": sid, "title": "SPL", "published_date": "2026-01-01"}]}).encode()
            )
        if "dailymed/services/v2/spls/dm-xml-1.xml" in url:
            return _FakeResponse(spl_xml.encode("utf-8"))
        if "dailymed/services/v2/spls/err-503.xml" in url:
            raise _http_error(url, 503, "DailyMed XML unavailable")
        if "dailymed/services/v2/spls/err-404.xml" in url:
            raise _http_error(url, 404, "Not found")
        if "ebi.ac.uk/chembl/api/data/molecule.json" in url:
            return _FakeResponse(json.dumps({"molecules": []}).encode())
        raise AssertionError(f"Unexpected URL: {url}")

    client = HttpClient(opener=_xml_fallback_opener, max_retries=0, host_intervals={})
    rep = clash_auditor.audit_regimen(["xmlprobe", "carbamazepine"], use_dailymed=True, client=client)
    xp = rep["drug_profiles"][0]
    assert xp["fda_found"] is True
    assert xp["fda_set_id"] == "dm-xml-1"
    assert "CYP3A4" in xp["cyp_roles"]["substrate"]
    assert "CNS Depression / Sedation" in xp["risk_flags"]
    assert any(c["severity"] == "HIGH_REVIEW" for c in rep["pairwise_clashes"])

    dm_404 = clash_auditor.fetch_dailymed_spls(
        "xmlprobe", set_id="err-404", client=client, fetch_xml_fallback=True
    )
    assert "xml_sections" not in dm_404

    with pytest.raises(ApiError):
        clash_auditor.fetch_dailymed_spls(
            "xmlprobe", set_id="err-503", client=client, fetch_xml_fallback=True
        )


def test_dailymed_malformed_xml_fallback_keeps_fda_found_false() -> None:
    def _malformed_xml_opener(req: urllib.request.Request, timeout: float = 15.0) -> _FakeResponse:
        url = req.full_url
        if "api.fda.gov/drug/label.json" in url:
            if "xmlbad" in url or "xmlempty" in url:
                raise _http_error(url, 404, '{"error": {"code": "NOT_FOUND"}}')
            return _FakeResponse(
                json.dumps(
                    {
                        "results": [
                            {
                                "set_id": "set-cbz-3",
                                "effective_time": "20250101",
                                "openfda": {"generic_name": ["CARBAMAZEPINE"]},
                                "drug_interactions": ["Carbamazepine is a potent inducer of CYP3A4."],
                            }
                        ]
                    }
                ).encode()
            )
        if "dailymed.nlm.nih.gov/dailymed/services/v2/spls.json" in url:
            if "xmlbad" in url:
                sid = "dm-bad"
            elif "xmlempty" in url:
                sid = "dm-empty"
            else:
                sid = "set-cbz-3"
            return _FakeResponse(
                json.dumps({"data": [{"setid": sid, "title": "SPL", "published_date": "2026-01-01"}]}).encode()
            )
        if "dailymed/services/v2/spls/dm-bad.xml" in url:
            return _FakeResponse(b"<document><unclosed><section>")
        if "dailymed/services/v2/spls/dm-empty.xml" in url:
            return _FakeResponse(b"<document><title>No target LOINC sections</title></document>")
        if "ebi.ac.uk/chembl/api/data/molecule.json" in url:
            return _FakeResponse(json.dumps({"molecules": []}).encode())
        raise AssertionError(f"Unexpected URL: {url}")

    client = HttpClient(opener=_malformed_xml_opener, max_retries=0, host_intervals={})
    rep_bad = clash_auditor.audit_regimen(["xmlbad", "carbamazepine"], use_dailymed=True, client=client)
    bad_prof = rep_bad["drug_profiles"][0]
    assert bad_prof["fda_found"] is False
    assert bad_prof["fda_set_id"] == ""
    assert bad_prof["cyp_roles"] == {"inducer": [], "inhibitor": [], "substrate": []}

    rep_empty = clash_auditor.audit_regimen(["xmlempty", "carbamazepine"], use_dailymed=True, client=client)
    empty_prof = rep_empty["drug_profiles"][0]
    assert empty_prof["fda_found"] is False
    assert empty_prof["fda_set_id"] == ""


def test_extract_cyp_roles_victim_modals_noun_conjunctions_and_plural_copula() -> None:
    # 1. Cross-clause victim relative modal (AdvDrug) + might (Aurorafenib) + DrugZ 3-way
    adv_roles = clash_auditor.extract_cyp_roles(
        {
            "drug_query": "advdrug",
            "drug_interactions": (
                "Avoid concomitant use of AdvDrug with drugs that may inhibit CYP3A4 and may induce CYP2C9."
            ),
            "clinical_pharmacology": "",
        }
    )
    assert adv_roles == {"substrate": {"CYP3A4", "CYP2C9"}, "inhibitor": set(), "inducer": set()}

    aurora_roles = clash_auditor.extract_cyp_roles(
        {
            "drug_query": "aurorafenib",
            "drug_interactions": (
                "Avoid concomitant administration of Aurorafenib with drugs that might inhibit CYP3A4."
            ),
            "clinical_pharmacology": "",
        }
    )
    assert aurora_roles == {"substrate": {"CYP3A4"}, "inhibitor": set(), "inducer": set()}

    drugz_roles = clash_auditor.extract_cyp_roles(
        {
            "drug_query": "drugz",
            "drug_interactions": "DrugZ is a substrate of CYP1A2, and does not induce CYP3A4, and may inhibit P-gp.",
            "clinical_pharmacology": "",
        }
    )
    assert drugz_roles == {"substrate": {"CYP1A2"}, "inhibitor": {"P-gp"}, "inducer": set()}

    # 2. Noun-conjunction splits with and without comma, plus enzyme-list preservation
    dual_comma = clash_auditor.extract_cyp_roles(
        {
            "drug_query": "dualdrug",
            "drug_interactions": "Dualdrug is a substrate of CYP3A4, and a strong inhibitor of CYP2D6.",
            "clinical_pharmacology": "",
        }
    )
    assert dual_comma == {"substrate": {"CYP3A4"}, "inhibitor": {"CYP2D6"}, "inducer": set()}

    dual_nocomma = clash_auditor.extract_cyp_roles(
        {
            "drug_query": "dualdrug",
            "drug_interactions": "Dualdrug is a substrate of CYP3A4 and a strong inhibitor of CYP2D6.",
            "clinical_pharmacology": "",
        }
    )
    assert dual_nocomma == {"substrate": {"CYP3A4"}, "inhibitor": {"CYP2D6"}, "inducer": set()}

    dual_perp = clash_auditor.extract_cyp_roles(
        {
            "drug_query": "dualperp",
            "drug_interactions": "Dualperp is an inhibitor of CYP2D6 and inducer of CYP3A4.",
            "clinical_pharmacology": "",
        }
    )
    assert dual_perp == {"inhibitor": {"CYP2D6"}, "inducer": {"CYP3A4"}, "substrate": set()}

    tolv_transporter = clash_auditor.extract_cyp_roles(
        {
            "drug_query": "tolvaptan",
            "drug_interactions": "",
            "clinical_pharmacology": (
                "Transporter Substrates Tolvaptan is a substrate of P-gp and an inhibitor of P-gp and BCRP."
            ),
        }
    )
    assert tolv_transporter == {"substrate": {"P-gp"}, "inhibitor": {"P-gp", "BCRP"}, "inducer": set()}

    # 3. Bare-infinitive modal continuation (positive vs negated)
    modal_bare_pos = clash_auditor.extract_cyp_roles(
        {
            "drug_query": "modaldrug",
            "drug_interactions": "Modaldrug may inhibit CYP2C19 and induce CYP3A4.",
            "clinical_pharmacology": "",
        }
    )
    assert modal_bare_pos == {"inhibitor": {"CYP2C19"}, "inducer": {"CYP3A4"}, "substrate": set()}

    modal_bare_neg = clash_auditor.extract_cyp_roles(
        {
            "drug_query": "modaldrug",
            "drug_interactions": "Modaldrug may not inhibit CYP2C19 and induce CYP3A4.",
            "clinical_pharmacology": "",
        }
    )
    assert modal_bare_neg == {"inhibitor": set(), "inducer": set(), "substrate": set()}

    # 4. Plural copula ("are ... inhibitors") + victim sentence guards
    itra_roles = clash_auditor.extract_cyp_roles(
        {
            "drug_query": "itraconazole",
            "drug_interactions": (
                "Drug Interactions: Effect of Itraconazole on Other Drugs "
                "Itraconazole and its major metabolite, hydroxy-itraconazole, are potent CYP3A4 inhibitors. "
                "Itraconazole is an inhibitor of the drug transporters P-glycoprotein and breast cancer resistance protein (BCRP)."
            ),
            "clinical_pharmacology": "",
        }
    )
    assert itra_roles == {"inhibitor": {"CYP3A4", "P-gp", "BCRP"}, "inducer": set(), "substrate": set()}

    rim_mixed = clash_auditor.extract_cyp_roles(
        {
            "drug_query": "rimegepant",
            "drug_interactions": "",
            "clinical_pharmacology": (
                "Since rimegepant is a moderately sensitive substrate for CYP3A4, "
                "drugs that are moderate inducers of CYP3A4 can also cause significant reduction in rimegepant exposure."
            ),
        }
    )
    assert rim_mixed == {"substrate": {"CYP3A4"}, "inhibitor": set(), "inducer": set()}

    assert clash_auditor.extract_cyp_roles(
        {
            "drug_query": "advdrug",
            "drug_interactions": "Drugs that inhibit CYP3A4 are likely to increase exposure of AdvDrug.",
            "clinical_pharmacology": "",
        }
    ) == {"substrate": {"CYP3A4"}, "inhibitor": set(), "inducer": set()}

    assert clash_auditor.extract_cyp_roles(
        {
            "drug_query": "advdrug",
            "drug_interactions": "Avoid strong CYP3A4 inhibitors.",
            "clinical_pharmacology": "",
        }
    ) == {"substrate": {"CYP3A4"}, "inhibitor": set(), "inducer": set()}


def test_shim_subprocess_validation_exit_2() -> None:
    proc = subprocess.run(
        [sys.executable, str(WORKSPACE_ROOT / "fda_clash_auditor.py"), "vorasidenib"],
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode == 2
    assert "Traceback" not in proc.stderr
    assert EM_DASH not in proc.stderr


@pytest.mark.live
def test_live_clash_audit_vorasidenib_carbamazepine_rimegepant(tmp_path: Path) -> None:
    out_json = tmp_path / "clash.json"
    out_md = tmp_path / "clash.md"
    before_sample = hashlib.sha256(
        (WORKSPACE_ROOT / "sample_fda_audit.json").read_bytes()
    ).hexdigest()

    rc = cli.main(
        [
            "clash-audit",
            "vorasidenib",
            "carbamazepine",
            "rimegepant",
            "--use-rxnorm",
            "--use-dailymed",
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

    report = json.loads(raw_json)
    assert report["advisory_only"] is True
    assert report["clinical_action_authorized"] is False
    assert report["sentience_claimed"] is False

    by_drug = {p["query"]: p for p in report["drug_profiles"]}
    assert by_drug["vorasidenib"]["fda_found"] is True
    assert by_drug["vorasidenib"]["chembl"]["cns_mpo"] == 3.45
    assert by_drug["carbamazepine"]["fda_found"] is True
    assert "CYP3A4" in by_drug["carbamazepine"]["cyp_roles"]["inducer"]
    assert by_drug["rimegepant"]["fda_found"] is True
    assert by_drug["rimegepant"]["cyp_roles"]["inducer"] == []
    assert by_drug["rimegepant"]["rxnorm"]["rxcui"]
    assert by_drug["rimegepant"]["dailymed"]["found"] is True
    assert any(c["severity"] == "HIGH_REVIEW" for c in report["pairwise_clashes"])

    after_sample = hashlib.sha256(
        (WORKSPACE_ROOT / "sample_fda_audit.json").read_bytes()
    ).hexdigest()
    assert before_sample == after_sample


@pytest.mark.live
def test_live_clash_audit_dexamethasone_and_unknown_drug() -> None:
    report = clash_auditor.audit_regimen(["dexamethasone", "ibuprofen", "sumatriptan"])
    by_drug = {p["query"]: p for p in report["drug_profiles"]}
    assert "CYP3A4" in by_drug["dexamethasone"]["cyp_roles"]["inducer"]
    assert "CYP3A4" in by_drug["dexamethasone"]["cyp_roles"]["substrate"]
    assert "GI Bleeding / Ulceration" in report["regimen_risk_flags"]

    rep_unknown = clash_auditor.audit_regimen(["zzzznonexistentdrug999", "vorasidenib"])
    assert rep_unknown["drug_profiles"][0]["fda_found"] is False
    assert rep_unknown["drug_profiles"][1]["fda_found"] is True
