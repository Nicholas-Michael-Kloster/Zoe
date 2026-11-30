"""Unit, offline-cache, and live integration tests for Build 3 (biobert-bench)."""

from __future__ import annotations

import json
import urllib.parse
from pathlib import Path
from typing import Any

import numpy as np
import pytest

from neuro_suite import cli
from neuro_suite.builds import biobert_bench
from neuro_suite.core.formatting import EM_DASH
from neuro_suite.core.http import HttpClient


def _fake_uniprot_fasta(acc: str, seq: str) -> str:
    return f">sp|{acc}|MOCK_{acc} Mock protein\n{seq}\n"


class _FakeSemanticEncoder:
    """Deterministic unit-norm stub encoder conforming to bio-bert Encoder API."""

    def __init__(self, target_dim: int = 8) -> None:
        self.calls: int = 0
        self.dim = target_dim

    def encode(self, sequences: list[str]) -> np.ndarray:
        self.calls += 1
        rows = []
        for s in sequences:
            vec = np.zeros(self.dim, dtype=np.float32)
            for idx, ch in enumerate(s[:120]):
                vec[(ord(ch) + idx) % self.dim] += 1.0
            norm = float(np.linalg.norm(vec))
            rows.append(vec / (norm if norm > 1e-9 else 1.0))
        return np.stack(rows)


def test_biobert_bench_exports_and_cli_validation(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    assert biobert_bench.BUILD_ID == "3"
    assert biobert_bench.SISTER == "Sage"
    assert biobert_bench.COORDS == (-1, 1)
    assert biobert_bench.SUBCOMMAND == "biobert-bench"

    # Invalid mode / seq-type / genes / cache-dir -> exit 2 without traceback
    assert cli.main(["biobert-bench", "--mode", "bogus"]) == 2
    assert "Traceback" not in capsys.readouterr().err

    assert cli.main(["biobert-bench", "--seq-type", "invalid"]) == 2
    assert "Traceback" not in capsys.readouterr().err

    assert cli.main(["biobert-bench", "--genes", ""]) == 2
    assert "Traceback" not in capsys.readouterr().err

    assert cli.main(["biobert-bench", "--genes", "IDH1,bad$gene"]) == 2
    assert "Traceback" not in capsys.readouterr().err

    regular_file = tmp_path / "not_a_dir.txt"
    regular_file.write_text("x", encoding="utf-8")
    assert cli.main(["biobert-bench", "--cache-dir", str(regular_file)]) == 2
    assert "Traceback" not in capsys.readouterr().err


def test_biobert_missing_path_returns_exit_1_cleanly(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    missing_dir = tmp_path / "nonexistent_biobert"
    monkeypatch.setenv("BIOBERT_PATH", str(missing_dir))
    rc = cli.main(["biobert-bench", "--genes", "IDH1"])
    assert rc == 1
    err = capsys.readouterr().err
    assert "Traceback" not in err
    assert "Error:" in err
    assert EM_DASH not in err


def test_short_sequence_guard_prevents_empty_kmer_jaccard_bug() -> None:
    with pytest.raises(ValueError, match="shorter than k=4"):
        biobert_bench._guard_min_seq_length("ACD", 4, "short_prot")
    with pytest.raises(ValueError, match="shorter than k=6"):
        biobert_bench._guard_min_seq_length("ATGCA", 6, "short_dna")


def test_pure_python_roc_pr_auc_and_threshold_sweep() -> None:
    # Perfectly separable
    assert biobert_bench.compute_roc_auc([1, 1, 0, 0], [0.9, 0.8, 0.2, 0.1]) == 1.0
    assert biobert_bench.compute_pr_auc([1, 1, 0, 0], [0.9, 0.8, 0.2, 0.1]) == 1.0

    # Perfectly inverted
    assert biobert_bench.compute_roc_auc([1, 1, 0, 0], [0.1, 0.2, 0.8, 0.9]) == 0.0

    # Tied scores -> exact 0.5
    assert biobert_bench.compute_roc_auc([1, 0, 1, 0], [0.5, 0.5, 0.5, 0.5]) == 0.5
    assert biobert_bench.compute_pr_auc([1, 0, 1, 0], [0.5, 0.5, 0.5, 0.5]) == 0.5

    # Single-class or empty -> None (no ZeroDivisionError)
    assert biobert_bench.compute_roc_auc([1, 1], [0.8, 0.4]) is None
    assert biobert_bench.compute_pr_auc([0, 0], [0.1, 0.2]) is None
    assert biobert_bench.compute_roc_auc([], []) is None

    sweep = biobert_bench.compute_threshold_sweep([1, 1, 0, 0], [0.35, 0.25, 0.05, 0.01])
    assert len(sweep["thresholds"]) == 20
    assert sweep["thresholds"][0]["threshold"] == 0.02
    assert sweep["thresholds"][-1]["threshold"] == 0.40
    assert sweep["best_f1"] == 1.0
    assert sweep["best_f1_threshold"] is not None


def test_clinvar_missense_parser_and_isoform_verification() -> None:
    # Construct synthetic reference protein with M at 1, R at 132, F at 111
    wt_seq = ["A"] * 420
    wt_seq[131] = "R"
    wt_seq[110] = "F"
    wt = "".join(wt_seq)

    # Canonical p.Arg132His match
    res = biobert_bench.resolve_canonical_missense(
        "NM_005896.4(IDH1):c.395G>A (p.Arg132His)", "R132H", wt
    )
    assert res == ("R", 132, "H")

    # Multi-isoform CSV selects canonical offset F111L
    res_multi = biobert_bench.resolve_canonical_missense(
        "NM_000546.6(TP53):c.331T>C (p.Phe111Leu)",
        "F138L, F231L, F270L, F111L",
        wt,
    )
    assert res_multi == ("F", 111, "L")

    # Synonymous (=) and nonsense (Ter) rejected
    assert biobert_bench.resolve_canonical_missense("p.Ala10=", "", wt) is None
    assert biobert_bench.resolve_canonical_missense("p.Arg132Ter", "", wt) is None

    # Wrong reference AA or out-of-bounds rejected
    assert biobert_bench.resolve_canonical_missense("p.Gly132His", "G132H", wt) is None
    assert biobert_bench.resolve_canonical_missense("p.Arg999His", "R999H", wt) is None


def test_offline_cache_write_and_full_replay_and_semantic_stub(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # Realistic length proteins (>40 aa) so k=4 and local windows work cleanly
    idh1_human = "MSKKISGGSVVEMQGDEMTRIIWELIKEKLIFPYVELDLHSYDLGIENRDATNDQVTKDAAEAIKKHNVGVKCATITPDEKRVEEFKLKQMWKSPNGTIRNILGGTVFREAIICKNIPRLVSGWVKPIIIGRHAYGDQYRATDFVVPGPGKVEITYTPSDGTQKVTYLVHNFEEGGGVAMGMYNQDKSIEDFAHSSFQMALSKGWPLYLSTKNTILKKYDGRFKDIFQEIYDKQYKSQFEAQKIWYEHRLIDDMVAQAMKSEGGFIWACKNYDGDVQSDSVAQGYGSLGMMTSVLVCPDGKTVEAEAAHGTVTRHYRMYQKGQETSTNPIASIFAWTRGLAHRAKLDNNKELAFFANALEEVSIETIEAGFMTKDLAACIKGLPNVQRSDYLNTFEFMDKLGENLKIKLAQAKL"
    idh1_mouse = idh1_human[:10] + "Q" + idh1_human[11:200] + "T" + idh1_human[201:]
    idh2_human = "MAGYLRVVRSLCRASGSRPAWAPAALTAPTSQEQPRRHYADKRIKVAKPVVEMDGDEMTRIIWQFIKEKLILPHVDIQLKYFDLGLPNRDQTDDQVTIDSALATQKYSVAVKCATITPDEARVEEFKLKKMWKSPNGTIRNILGGTVFREPIICKNIPRLVPGWTKPITIGRHAHGDQYKATDFVADRAGTFKMVFTPKDGSGVKEWEVYNFPAGGVGMGMYNTDESISGFAHSCFQYAIQKKWPLYMSTKNTILKAYDGRFKDIFQEIFDKHYKTDFDKNKIWYEHRLIDDMVAQVLKSSGGFVWACKNYDGDVQSDILAQGFGSLGLMTSVLVCPDGKTIEAEAAHGTVTRHYREHQKGRPTSTNPIASIFAWTRGLEHRGKLDGNQDLIRFAQMLEKVCVETVESGAMTKDLAGCIHGLSNVKLNEHFLNTTDFLDTIKSNLDRALGRQ"
    mgmt_human = "MDKDCEMKRT" + "ACDEFGHIKLMNPQRSTVWY" * 9

    fasta_by_acc = {
        "O75874": _fake_uniprot_fasta("O75874", idh1_human),
        "O88844": _fake_uniprot_fasta("O88844", idh1_mouse),
        "P48735": _fake_uniprot_fasta("P48735", idh2_human),
        "P16455": _fake_uniprot_fasta("P16455", mgmt_human),
    }

    clinvar_esearch = {
        "pathogenic": {"esearchresult": {"idlist": ["156444", "999001"]}},
        "benign": {"esearchresult": {"idlist": ["700001", "700002"]}},
    }
    clinvar_esummary: dict[str, Any] = {
        "result": {
            "uids": ["156444", "999001", "700001", "700002"],
            "156444": {
                "uid": "156444",
                "title": "NM_005896.4(IDH1):c.395G>A (p.Arg132His)",
                "protein_change": "R132H",
                "molecular_consequence_list": ["missense variant"],
                "germline_classification": {"description": "Pathogenic/Likely pathogenic"},
                "variation_set": [{"cdna_change": "c.395G>A"}],
            },
            # VUS record should be filtered out strictly
            "999001": {
                "uid": "999001",
                "title": "NM_005896.4(IDH1):c.100G>A (p.Asp34Asn)",
                "protein_change": "D34N",
                "molecular_consequence_list": ["missense variant"],
                "germline_classification": {"description": "Uncertain significance"},
                "variation_set": [{"cdna_change": "c.100G>A"}],
            },
            "700001": {
                "uid": "700001",
                "title": "NM_005896.4(IDH1):c.315G>T (p.Gly105Gly)",
                "protein_change": "",
                "molecular_consequence_list": ["synonymous variant"],
                "germline_classification": {"description": "Benign"},
                "variation_set": [{"cdna_change": "c.315G>T"}],
            },
            "700002": {
                "uid": "700002",
                "title": "NM_005896.4(IDH1):c.120A>G (p.Val40Ile)",
                "protein_change": "I40V",
                "molecular_consequence_list": ["missense variant"],
                "germline_classification": {"description": "Benign"},
                "variation_set": [{"cdna_change": "c.120A>G"}],
            },
        }
    }
    # Ensure pos 40 in idh1_human matches 'V' or adjust to actual residue at index 39
    aa40 = idh1_human[39]
    clinvar_esummary["result"]["700002"]["protein_change"] = f"{aa40}40A"
    clinvar_esummary["result"]["700002"]["title"] = f"NM_005896.4(IDH1):c.120A>G ({aa40}40A)"

    http_calls: list[str] = []

    def _fake_fetch_text(self: HttpClient, url: str, **kw: Any) -> str:
        http_calls.append(url)
        for acc, txt in fasta_by_acc.items():
            if acc in url:
                return txt
        raise AssertionError(f"Unexpected text URL: {url}")

    def _fake_fetch_json(self: HttpClient, url: str, **kw: Any) -> Any:
        http_calls.append(url)
        decoded = urllib.parse.unquote(url)
        if "esearch.fcgi" in url:
            if "clinsig_pathogenic" in decoded:
                return clinvar_esearch["pathogenic"]
            return clinvar_esearch["benign"]
        if "esummary.fcgi" in url:
            return clinvar_esummary
        raise AssertionError(f"Unexpected JSON URL: {url}")

    monkeypatch.setattr(HttpClient, "fetch_text", _fake_fetch_text)
    monkeypatch.setattr(HttpClient, "fetch_json", _fake_fetch_json)

    cache_dir = tmp_path / "cache"
    res1 = biobert_bench.run_benchmark(genes=["IDH1"], cache_dir=cache_dir)
    assert res1["cache_hit"] is False
    assert len(http_calls) > 0
    assert (cache_dir / "uniprot_sequences.json").is_file()
    assert (cache_dir / "clinvar_variants.json").is_file()
    assert res1["benchmark1_uniprot"]["roc_auc"] == 1.0
    # VUS and synonymous filtered out, leaving 1 pathogenic + 1 benign
    assert res1["benchmark2_clinvar"]["pathogenic_count"] == 1
    assert res1["benchmark2_clinvar"]["benign_count"] == 1

    # Second run with HttpClient patched to fail proves 100% offline cache replay
    def _fail_http(self: HttpClient, url: str, **kw: Any) -> Any:
        raise AssertionError(f"Offline cache replay failed; attempted HTTP call to {url}")

    monkeypatch.setattr(HttpClient, "fetch_text", _fail_http)
    monkeypatch.setattr(HttpClient, "fetch_json", _fail_http)

    out_json = tmp_path / "out.json"
    out_md = tmp_path / "out.md"
    assert cli.main([
        "biobert-bench", "--genes", "IDH1", "--cache-dir", str(cache_dir),
        "--out-json", str(out_json), "--out-md", str(out_md),
    ]) == 0
    jdata = json.loads(out_json.read_text(encoding="utf-8"))
    assert jdata["cache_hit"] is True
    assert jdata["advisory_only"] is True
    assert jdata["clinical_action_authorized"] is False
    assert jdata["sentience_claimed"] is False
    assert EM_DASH not in out_json.read_text(encoding="utf-8")
    md_text = out_md.read_text(encoding="utf-8")
    assert EM_DASH not in md_text
    assert "Benchmark 1" in md_text and "Benchmark 2" in md_text

    # Semantic mode via injected encoder
    stub_enc = _FakeSemanticEncoder()
    res_sem = biobert_bench.run_benchmark(
        genes=["IDH1"], mode="semantic", cache_dir=cache_dir, encoder=stub_enc
    )
    assert res_sem["mode"] == "semantic"
    assert stub_enc.calls > 0
    assert res_sem["benchmark2_clinvar"]["variants"][0]["semantic_distance"] is not None

    # Semantic encoder failure offline -> clean exit 1
    class _FailingEncoder:
        def encode(self, sequences: list[str]) -> np.ndarray:
            raise OSError("HuggingFace Hub offline")

    with pytest.raises(RuntimeError, match="Semantic encoding failed"):
        biobert_bench.run_benchmark(
            genes=["IDH1"], mode="semantic", cache_dir=cache_dir, encoder=_FailingEncoder()
        )


def test_nucleotide_dna_and_rna_modes_offline_mock(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    wt_prot = "MR" + "ACDEFGHIKLMNPQRSTVWY" * 4  # 82 aa, pos 2 is R
    wt_cds = "ATG" + "CGT" + "GCTGCCGACGAATTCGGCCATATCAAGTTGATGAACCCACAGCGTAGCACTGTTTGGTAC" * 2
    alt_cds = "ATG" + "CAT" + wt_cds[6:]  # R2H

    def _fake_fetch_json(self: HttpClient, url: str, **kw: Any) -> Any:
        decoded = urllib.parse.unquote(url)
        if "rest.uniprot.org/uniprotkb/" in url and url.endswith(".json"):
            return {
                "uniProtKBCrossReferences": [
                    {"database": "EMBL", "properties": [{"key": "ProteinId", "value": "MOCK_PID.1"}]}
                ]
            }
        if "esearch.fcgi" in url:
            if "clinsig_pathogenic" in decoded:
                return {"esearchresult": {"idlist": ["101"]}}
            return {"esearchresult": {"idlist": ["102"]}}
        if "esummary.fcgi" in url:
            return {
                "result": {
                    "101": {
                        "uid": "101",
                        "title": "NM_TEST(IDH1):c.5G>A (p.Arg2His)",
                        "protein_change": "R2H",
                        "molecular_consequence_list": ["missense variant"],
                        "germline_classification": {"description": "Pathogenic"},
                        "variation_set": [{"cdna_change": "c.5G>A"}],
                    },
                    "102": {
                        "uid": "102",
                        "title": "NM_TEST(IDH1):c.6T>C (p.Arg2Arg)",
                        "protein_change": "A3P",
                        "molecular_consequence_list": ["missense variant"],
                        "germline_classification": {"description": "Benign"},
                        "variation_set": [{"cdna_change": "c.6T>C"}],
                    },
                }
            }
        raise AssertionError(f"Unexpected JSON URL: {url}")

    def _fake_fetch_text(self: HttpClient, url: str, **kw: Any) -> str:
        if url.endswith(".fasta"):
            return _fake_uniprot_fasta("O75874", wt_prot)
        if "ebi.ac.uk/ena" in url:
            seq = alt_cds if "O88844" in url else wt_cds
            return _fake_uniprot_fasta("MOCK_PID.1", seq)
        raise AssertionError(f"Unexpected text URL: {url}")

    monkeypatch.setattr(HttpClient, "fetch_json", _fake_fetch_json)
    monkeypatch.setattr(HttpClient, "fetch_text", _fake_fetch_text)

    res_dna = biobert_bench.run_benchmark(genes=["IDH1"], seq_type="dna")
    assert res_dna["seq_type"] == "dna"
    assert res_dna["k"] == 6
    assert res_dna["benchmark1_uniprot"]["total_pairs"] >= 1
    assert res_dna["benchmark2_clinvar"]["total_variants"] == 2
    assert res_dna["benchmark2_clinvar"]["variants"][0]["variant_scored"].startswith("c.")

    rna_cache = tmp_path / "rna_cache"
    res_rna = biobert_bench.run_benchmark(genes=["IDH1"], seq_type="rna", cache_dir=rna_cache)
    assert res_rna["seq_type"] == "rna"
    assert res_rna["k"] == 6
    assert any("U" in v["variant_scored"] for v in res_rna["benchmark2_clinvar"]["variants"])
    cached_seqs = json.loads((rna_cache / "uniprot_sequences.json").read_text(encoding="utf-8"))["sequences"]
    assert "U" in cached_seqs["O75874:rna"]["sequence"]
    assert "T" not in cached_seqs["O75874:rna"]["sequence"]


def test_unknown_genes_raises_runtime_error_and_mixed_genes_warns(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    def _fake_resolve(
        client: HttpClient,
        gene: str,
        organism_label: str,
        taxon_id: int,
        resolved_cache: dict[str, str],
    ) -> tuple[str | None, bool]:
        return None, False

    monkeypatch.setattr(biobert_bench, "_resolve_uniprot_accession", _fake_resolve)

    # All unknown genes -> RuntimeError / CLI exit 1
    with pytest.raises(RuntimeError, match="ZZZFAKEGENE999"):
        biobert_bench.run_benchmark(
            genes=["ZZZFAKEGENE999"],
            cache_dir=tmp_path / "c_unknown",
        )

    rc_fail = cli.main([
        "biobert-bench",
        "--genes",
        "ZZZFAKEGENE999",
        "--cache-dir",
        str(tmp_path / "c_unknown_cli"),
    ])
    captured = capsys.readouterr()
    assert rc_fail == 1
    assert "Error:" in captured.err
    assert "Traceback" not in captured.err

    # Mixed canonical + unknown gene -> proceeds with warning (exit 0)
    idh1_seq = "MSKKISGGSVVEMQGDEMTRIIWELIKEKLIFPYVELDLHSYDLGIENRDATNDQVTKDAAEAIKKHNVGVKCATITPDEKRVEEFKLKQMWKSPNGTIRNILGGTVFREAIICKNIPRLVSGWVKPIIIGRHAYGDQYRATDFVVPGPGKVEITYTPSDGTQKVTYLVHNFEEGGGVAMGMYNQDKSIEDFAHSSFQMALSKGWPLYLSTKNTILKKYDGRFKDIFQEIYDKQYKSQFEAQKIWYEHRLIDDMVAQAMKSEGGFIWACKNYDGDVQSDSVAQGYGSLGMMTSVLVCPDGKTVEAEAAHGTVTRHYRMYQKGQETSTNPIASIFAWTRGLAHRAKLDNNKELAFFANALEEVSIETIEAGFMTKDLAACIKGLPNVQRSDYLNTFEFMDKLGENLKIKLAQAKL"
    idh1_mouse = "MSKKISGGSVVEMQGDEMTRIIWELIKEKLIFPYVELDLHSYDLGIENRDATNDQVTKDAAEAIKKHNVGVKCATITPDEKRVEEFKLKQMWKSPNGTIRNILGGTVFREAIICKNIPRLVSGWVKPIIIGRHAYGDQYRATDFVVPGPGKVEITYTPSDGTQKVTYLVHNFEEGGGVAMGMYNQDKSIEDFAHSSFQMALSKGWPLYLSTKNTILKKYDGRFKDIFQEIYDKQYKSQFEAQKIWYEHRLIDDMVAQAMKSEGGFIWACKNYDGDVQSDSVAQGYGSLGMMTSVLVCPDGKTVEAEAAHGTVTRHYRMYQKGQETSTNPIASIFAWTRGLAHRAKLDNNKELAFFANALEEVSIETIEAGFMTKDLAACIKGLPNVQRSDYLNTFEFMDKLGENLKIKLAQAKL"
    idh2_human = "MAGYLRVVRSLCRASGSRPAWAPAALTAPTSQEQPRRHYADKRIKVAKPVVEMDGDEMTRIIWQFIKEKLILPHVDIQLKYFDLGLPNRDQTDDQVTIDSALATQKYSVAVKCATITPDEARVEEFKLKKMWKSPNGTIRNILGGTVFREPIICKNIPRLVPGWTKPITIGRHAHGDQYKATDFVADRAGTFKMVFTPKDGSGVKEWEVYNFPAGGVGMGMYNTDESISGFAHSCFQYAIQKKWPLYMSTKNTILKAYDGRFKDIFQEIFEKHYKTDFDKYKIWYEHRLIDDMVAQVLKSSGGFVWACKNYDGDVQSDILAQGFGSLGLMTSVLVCPDGKTIEAEAAHGTVTRHYREHQKGRPTSTNPIASIFAWTRGLEHRGKLDGNQDLIRFAQMLEKVCVETVESGAMTKDLAGCIHGLSNVKLNEHFLNTTDFLDTIKSNLDRALGRQ"
    mgmt_human = "MDKDCEMKRT" + "ACDEFGHIKLMNPQRSTVWY" * 9
    fasta_map = {
        "O75874": _fake_uniprot_fasta("O75874", idh1_seq),
        "O88844": _fake_uniprot_fasta("O88844", idh1_mouse),
        "P48735": _fake_uniprot_fasta("P48735", idh2_human),
        "P16455": _fake_uniprot_fasta("P16455", mgmt_human),
    }

    def _fake_fetch_text(self: HttpClient, url: str, **kw: Any) -> str:
        for acc, txt in fasta_map.items():
            if acc in url:
                return txt
        raise AssertionError(f"Unexpected text URL: {url}")

    def _fake_fetch_json(self: HttpClient, url: str, **kw: Any) -> Any:
        if "esearch.fcgi" in url:
            return {"esearchresult": {"idlist": []}}
        if "esummary.fcgi" in url:
            return {"result": {"uids": []}}
        raise AssertionError(f"Unexpected JSON URL: {url}")

    monkeypatch.setattr(HttpClient, "fetch_text", _fake_fetch_text)
    monkeypatch.setattr(HttpClient, "fetch_json", _fake_fetch_json)

    res_mixed = biobert_bench.run_benchmark(
        genes=["IDH1", "ZZZFAKEGENE999"],
        cache_dir=tmp_path / "c_mixed",
    )
    assert any("ZZZFAKEGENE999" in w for w in res_mixed["warnings"])


def test_mouse_only_gene_in_mixed_list_warns_and_keeps_human_metrics(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    def _fake_resolve(
        client: HttpClient,
        gene: str,
        organism_label: str,
        taxon_id: int,
        resolved_cache: dict[str, str],
    ) -> tuple[str | None, bool]:
        if gene == "MOUSEONLY2" and taxon_id == 10090:
            return "Q99999", False
        return None, False

    idh1_seq = "MSKKISGGSVVEMQGDEMTRIIWELIKEKLIFPYVELDLHSYDLGIENRDATNDQVTKDAAEAIKKHNVGVKCATITPDEKRVEEFKLKQMWKSPNGTIRNILGGTVFREAIICKNIPRLVSGWVKPIIIGRHAYGDQYRATDFVVPGPGKVEITYTPSDGTQKVTYLVHNFEEGGGVAMGMYNQDKSIEDFAHSSFQMALSKGWPLYLSTKNTILKKYDGRFKDIFQEIYDKQYKSQFEAQKIWYEHRLIDDMVAQAMKSEGGFIWACKNYDGDVQSDSVAQGYGSLGMMTSVLVCPDGKTVEAEAAHGTVTRHYRMYQKGQETSTNPIASIFAWTRGLAHRAKLDNNKELAFFANALEEVSIETIEAGFMTKDLAACIKGLPNVQRSDYLNTFEFMDKLGENLKIKLAQAKL"
    idh1_mouse = "MSKKISGGSVVEMQGDEMTRIIWELIKEKLIFPYVELDLHSYDLGIENRDATNDQVTKDAAEAIKKHNVGVKCATITPDEKRVEEFKLKQMWKSPNGTIRNILGGTVFREAIICKNIPRLVSGWVKPIIIGRHAYGDQYRATDFVVPGPGKVEITYTPSDGTQKVTYLVHNFEEGGGVAMGMYNQDKSIEDFAHSSFQMALSKGWPLYLSTKNTILKKYDGRFKDIFQEIYDKQYKSQFEAQKIWYEHRLIDDMVAQAMKSEGGFIWACKNYDGDVQSDSVAQGYGSLGMMTSVLVCPDGKTVEAEAAHGTVTRHYRMYQKGQETSTNPIASIFAWTRGLAHRAKLDNNKELAFFANALEEVSIETIEAGFMTKDLAACIKGLPNVQRSDYLNTFEFMDKLGENLKIKLAQAKL"
    idh2_human = "MAGYLRVVRSLCRASGSRPAWAPAALTAPTSQEQPRRHYADKRIKVAKPVVEMDGDEMTRIIWQFIKEKLILPHVDIQLKYFDLGLPNRDQTDDQVTIDSALATQKYSVAVKCATITPDEARVEEFKLKKMWKSPNGTIRNILGGTVFREPIICKNIPRLVPGWTKPITIGRHAHGDQYKATDFVADRAGTFKMVFTPKDGSGVKEWEVYNFPAGGVGMGMYNTDESISGFAHSCFQYAIQKKWPLYMSTKNTILKAYDGRFKDIFQEIFEKHYKTDFDKYKIWYEHRLIDDMVAQVLKSSGGFVWACKNYDGDVQSDILAQGFGSLGLMTSVLVCPDGKTIEAEAAHGTVTRHYREHQKGRPTSTNPIASIFAWTRGLEHRGKLDGNQDLIRFAQMLEKVCVETVESGAMTKDLAGCIHGLSNVKLNEHFLNTTDFLDTIKSNLDRALGRQ"
    mgmt_human = "MDKDCEMKRT" + "ACDEFGHIKLMNPQRSTVWY" * 9
    fasta_map = {
        "O75874": _fake_uniprot_fasta("O75874", idh1_seq),
        "O88844": _fake_uniprot_fasta("O88844", idh1_mouse),
        "P48735": _fake_uniprot_fasta("P48735", idh2_human),
        "P16455": _fake_uniprot_fasta("P16455", mgmt_human),
    }

    def _fake_fetch_text(self: HttpClient, url: str, **kw: Any) -> str:
        for acc, txt in fasta_map.items():
            if acc in url:
                return txt
        raise AssertionError(f"Unexpected text URL: {url}")

    def _fake_fetch_json(self: HttpClient, url: str, **kw: Any) -> Any:
        if "esearch.fcgi" in url:
            return {"esearchresult": {"idlist": []}}
        if "esummary.fcgi" in url:
            return {"result": {"uids": []}}
        raise AssertionError(f"Unexpected JSON URL: {url}")

    monkeypatch.setattr(biobert_bench, "_resolve_uniprot_accession", _fake_resolve)
    monkeypatch.setattr(HttpClient, "fetch_text", _fake_fetch_text)
    monkeypatch.setattr(HttpClient, "fetch_json", _fake_fetch_json)

    cache_dir = tmp_path / "c_mouse_only_mixed"
    out_json = tmp_path / "mouse_only_mixed.json"
    rc = cli.main([
        "biobert-bench",
        "--genes",
        "IDH1,MOUSEONLY2",
        "--cache-dir",
        str(cache_dir),
        "--out-json",
        str(out_json),
    ])
    assert rc == 0
    capsys.readouterr()

    payload = json.loads(out_json.read_text(encoding="utf-8"))
    assert "No reviewed UniProtKB Swiss-Prot human accession found for MOUSEONLY2." in payload["warnings"]
    b1 = payload["benchmark1_uniprot"]
    assert b1["total_pairs"] >= 2
    assert any(p["pair_a"].startswith("IDH1_human(O75874)") for p in b1["pairs"])
    assert all(
        "MOUSEONLY2" not in p["pair_a"]
        and "MOUSEONLY2" not in p["pair_b"]
        and "Q99999" not in p["pair_a"]
        and "Q99999" not in p["pair_b"]
        for p in b1["pairs"]
    )
    seq_cache_txt = (cache_dir / "uniprot_sequences.json").read_text(encoding="utf-8")
    assert "Q99999" not in seq_cache_txt


def test_mouse_only_first_gene_still_gets_cross_family_decoy(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def _fake_resolve(
        client: HttpClient,
        gene: str,
        organism_label: str,
        taxon_id: int,
        resolved_cache: dict[str, str],
    ) -> tuple[str | None, bool]:
        if gene == "MOUSEONLY2" and taxon_id == 10090:
            return "Q99999", False
        return None, False

    tp53_seq = "MEEPQSDPSVEPPLSQETFSDLWKLLPENNVLSPLPSQAMDDLMLSPDDIEQWFTEDPGP" + "ACDEFGHIKLMNPQRSTVWY" * 10
    tp53_mouse = "MTAMEESQSDISLELPLSQETFSGLWKLLPPEDILPSPHCMDDLLLPQDVEEFFEGPSEA" + "ACDEFGHIKLMNPQRSTVWY" * 10
    tp53_fish = "MAQNDSQEFAELWEKNLIIQPPGGGSCWDIINDEEYLPGSFDPNFFENVLEEQPQPSTLP" + "ACDEFGHIKLMNPQRSTVWY" * 10
    mgmt_human = "MDKDCEMKRT" + "ACDEFGHIKLMNPQRSTVWY" * 9
    fasta_map = {
        "P04637": _fake_uniprot_fasta("P04637", tp53_seq),
        "P02340": _fake_uniprot_fasta("P02340", tp53_mouse),
        "P79734": _fake_uniprot_fasta("P79734", tp53_fish),
        "P16455": _fake_uniprot_fasta("P16455", mgmt_human),
    }

    def _fake_fetch_text(self: HttpClient, url: str, **kw: Any) -> str:
        for acc, txt in fasta_map.items():
            if acc in url:
                return txt
        raise AssertionError(f"Unexpected text URL: {url}")

    def _fake_fetch_json(self: HttpClient, url: str, **kw: Any) -> Any:
        if "esearch.fcgi" in url:
            return {"esearchresult": {"idlist": []}}
        if "esummary.fcgi" in url:
            return {"result": {"uids": []}}
        raise AssertionError(f"Unexpected JSON URL: {url}")

    monkeypatch.setattr(biobert_bench, "_resolve_uniprot_accession", _fake_resolve)
    monkeypatch.setattr(HttpClient, "fetch_text", _fake_fetch_text)
    monkeypatch.setattr(HttpClient, "fetch_json", _fake_fetch_json)

    res = biobert_bench.run_benchmark(
        genes=["MOUSEONLY2", "TP53"],
        cache_dir=tmp_path / "c_mouse_first",
    )
    assert "No reviewed UniProtKB Swiss-Prot human accession found for MOUSEONLY2." in res["warnings"]
    b1 = res["benchmark1_uniprot"]
    decoy_pairs = [p for p in b1["pairs"] if p["category"] == "decoy" and p["label"] == 0]
    assert any(
        "TP53_human(P04637)" in (p["pair_a"], p["pair_b"])
        and "MGMT_human(P16455)" in (p["pair_a"], p["pair_b"])
        for p in decoy_pairs
    )
    assert isinstance(b1["roc_auc"], float)
    assert isinstance(b1["pr_auc"], float)


@pytest.mark.live
def test_live_uniprot_and_clinvar_benchmarks(tmp_path: Path) -> None:
    cache_dir = tmp_path / "live_cache"
    out_json = tmp_path / "live_b3.json"
    out_md = tmp_path / "live_b3.md"

    rc = cli.main([
        "biobert-bench",
        "--genes",
        "IDH1,BRAF",
        "--cache-dir",
        str(cache_dir),
        "--out-json",
        str(out_json),
        "--out-md",
        str(out_md),
    ])
    assert rc == 0
    raw_json = out_json.read_text(encoding="utf-8")
    raw_md = out_md.read_text(encoding="utf-8")
    assert EM_DASH not in raw_json
    assert EM_DASH not in raw_md

    data = json.loads(raw_json)
    assert data["source"] == "neuro_suite.builds.biobert_bench"
    assert data["advisory_only"] is True
    assert data["clinical_action_authorized"] is False
    assert data["sentience_claimed"] is False

    b1 = data["benchmark1_uniprot"]
    assert b1["total_pairs"] >= 4
    assert b1["roc_auc"] is not None and b1["roc_auc"] > 0.7

    b2 = data["benchmark2_clinvar"]
    assert b2["total_variants"] >= 4
    assert b2["pathogenic_count"] >= 1
    assert b2["benign_count"] >= 1
    assert any(v["gene"] == "IDH1" and v["protein_variant"] == "R132H" for v in b2["variants"])
