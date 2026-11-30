"""Build 3 (Sage, -1,1): bio-bert UniProtKB & NCBI ClinVar Benchmarks.

Benchmarks the unsealed bio-bert package (k-mer Jaccard + HomologFinder +
optional ESM2 / DNABERT-2 semantic encoders) on:
  1. UniProtKB Swiss-Prot ortholog vs paralog/decoy pairs.
  2. NCBI ClinVar Pathogenic vs Benign missense variants.

Non-clinical computational biomedical research tooling only
(advisory_only=True, clinical_action_authorized=False, sentience_claimed=False).
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
import urllib.parse
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from neuro_suite.core.formatting import (
    assert_no_em_dashes,
    build_json_envelope,
    clean_str,
    dumps_json,
    render_md_footer,
    render_md_header,
    utc_now_iso,
)
from neuro_suite.core.http import ApiError, HttpClient, get_default_client
from neuro_suite.core.validation import ValidationError, validate_nonempty_str

BUILD_ID: str = "3"
SISTER: str = "Sage"
COORDS: tuple[int, int] = (-1, 1)
SUBCOMMAND: str = "biobert-bench"

DEFAULT_BIO_BERT_PATH = Path("/media/cowboy/research/zoe-monorepo/components/bio-bert")

DEFAULT_BENCH1_GENES: tuple[str, ...] = (
    "IDH1",
    "IDH2",
    "NF2",
    "BRAF",
    "EGFR",
    "SMO",
    "AKT1",
    "SSTR2",
    "CALCRL",
    "TRPV1",
    "TP53",
    "MGMT",
)
DEFAULT_BENCH2_GENES: tuple[str, ...] = ("IDH1", "BRAF", "TP53", "NF2", "PTEN")

# Canonical Swiss-Prot reviewed accessions to avoid synonym collisions
# (e.g., gene_exact:SMO resolves to SMOX Q9NWM0 before SMO Q99835).
CANONICAL_UNIPROT: dict[str, dict[str, str]] = {
    "IDH1": {"human": "O75874", "mouse": "O88844"},
    "IDH2": {"human": "P48735", "mouse": "P54071"},
    "NF2": {"human": "P35240", "mouse": "P46662"},
    "BRAF": {"human": "P15056", "mouse": "P28028"},
    "EGFR": {"human": "P00533", "mouse": "Q01279"},
    "SMO": {"human": "Q99835", "mouse": "P56726", "zebrafish": "Q5RH73"},
    "AKT1": {"human": "P31749", "mouse": "P31750"},
    "SSTR2": {"human": "P30874", "mouse": "P30875"},
    "CALCRL": {"human": "Q16602", "mouse": "Q9R1W5", "zebrafish": "Q68EK2"},
    "TRPV1": {"human": "Q8NER1", "mouse": "Q704Y3"},
    "TP53": {"human": "P04637", "mouse": "P02340", "zebrafish": "P79734"},
    "MGMT": {"human": "P16455", "mouse": "P26187"},
    "PTEN": {"human": "P60484", "mouse": "O08586"},
    "RAF1": {"human": "P04049"},
    "ERBB2": {"human": "P04626"},
}

PARALOG_PAIRS: tuple[tuple[str, str], ...] = (
    ("IDH1", "IDH2"),
    ("BRAF", "RAF1"),
    ("EGFR", "ERBB2"),
)

DECOY_PAIRS: tuple[tuple[str, str], ...] = (
    ("EGFR", "BRAF"),
    ("SMO", "CALCRL"),
    ("IDH1", "MGMT"),
    ("TP53", "NF2"),
    ("SSTR2", "TRPV1"),
    ("AKT1", "BRAF"),
    ("IDH1", "BRAF"),
    ("NF2", "PTEN"),
)

AA3_TO_AA1: dict[str, str] = {
    "Ala": "A",
    "Arg": "R",
    "Asn": "N",
    "Asp": "D",
    "Cys": "C",
    "Gln": "Q",
    "Glu": "E",
    "Gly": "G",
    "His": "H",
    "Ile": "I",
    "Leu": "L",
    "Lys": "K",
    "Met": "M",
    "Phe": "F",
    "Pro": "P",
    "Ser": "S",
    "Thr": "T",
    "Trp": "W",
    "Tyr": "Y",
    "Val": "V",
}

_GENE_RE = re.compile(r"^[A-Za-z0-9_-]{1,20}$")
_HGVS_P3_RE = re.compile(r"p\.([A-Z][a-z]{2})(\d+)([A-Z][a-z]{2})")
_P1_TOKEN_RE = re.compile(r"\b([ACDEFGHIKLMNPQRSTVWY])(\d+)([ACDEFGHIKLMNPQRSTVWY])\b")
_CDNA_RE = re.compile(r"c\.(\d+)([ACGT])>([ACGT])", re.IGNORECASE)

_VALID_MODES = frozenset({"jaccard", "semantic"})
_VALID_SEQ_TYPES = frozenset({"protein", "dna", "rna"})


def load_biobert(biobert_dir: Path | None = None) -> dict[str, Any]:
    """Dynamically load unsealed bio-bert classes without modifying zoe-monorepo."""
    if biobert_dir is not None:
        target = Path(biobert_dir)
    else:
        env_path = os.environ.get("BIOBERT_PATH", "").strip()
        target = Path(env_path) if env_path else DEFAULT_BIO_BERT_PATH

    init_file = target / "biobert" / "__init__.py"
    if not target.is_dir() or not init_file.is_file():
        raise RuntimeError(
            f"bio-bert component not found at {target}. "
            "Set BIOBERT_PATH to a valid bio-bert directory."
        )

    target_str = str(target)
    if target_str not in sys.path:
        sys.path.insert(0, target_str)

    try:
        from biobert.features import DEFAULT_K, SequenceFeatures  # type: ignore[import-not-found]
        from biobert.homolog import THRESHOLDS, HomologFinder  # type: ignore[import-not-found]
        from biobert.jaccard import jaccard  # type: ignore[import-not-found]
        from biobert.semantic import ESM2Encoder, NucleotideEncoder  # type: ignore[import-not-found]
    except Exception as exc:
        raise RuntimeError(f"Failed to import bio-bert modules from {target}: {exc}") from exc

    return {
        "path": str(target),
        "SequenceFeatures": SequenceFeatures,
        "DEFAULT_K": DEFAULT_K,
        "jaccard": jaccard,
        "HomologFinder": HomologFinder,
        "THRESHOLDS": THRESHOLDS,
        "ESM2Encoder": ESM2Encoder,
        "NucleotideEncoder": NucleotideEncoder,
    }


def _validate_genes(raw_genes: str | Sequence[str] | None) -> list[str]:
    if raw_genes is None:
        return []
    if isinstance(raw_genes, str):
        stripped = raw_genes.strip()
        if not stripped:
            raise ValidationError("--genes must not be empty when provided.")
        tokens = [t.strip() for t in stripped.split(",")]
    else:
        tokens = [str(t).strip() for t in raw_genes]
    if not tokens or any(not t for t in tokens):
        raise ValidationError("--genes contains an empty gene symbol.")
    out: list[str] = []
    seen: set[str] = set()
    for tok in tokens:
        if not _GENE_RE.match(tok):
            raise ValidationError(
                f"Invalid gene symbol {tok!r}. Expected 1..20 alphanumeric/'_'/'-' characters."
            )
        upper = tok.upper()
        if upper not in seen:
            seen.add(upper)
            out.append(upper)
    return out


def _validate_cache_dir(cache_dir: str | Path | None) -> Path | None:
    if cache_dir is None:
        return None
    if isinstance(cache_dir, str):
        validate_nonempty_str(cache_dir, name="cache_dir")
    path = Path(cache_dir)
    if path.exists() and path.is_file():
        raise ValidationError(f"cache_dir points to an existing regular file: {path}")
    return path


def _validate_out_path(out_path: str | Path | None, name: str) -> Path | None:
    if out_path is None:
        return None
    if isinstance(out_path, str):
        validate_nonempty_str(out_path, name=name)
    path = Path(out_path)
    if path.exists() and path.is_dir():
        raise ValidationError(f"{name} points to an existing directory: {path}")
    return path


def _parse_fasta_text(fasta_text: str) -> tuple[str, str]:
    header = ""
    chunks: list[str] = []
    for raw in fasta_text.splitlines():
        line = raw.strip()
        if not line:
            continue
        if line.startswith(">"):
            if header:
                break
            header = line[1:].strip()
        else:
            chunks.append(line)
    return header, "".join(chunks).upper()


def _guard_min_seq_length(seq: str, k: int, label: str) -> None:
    if len(seq) < k:
        raise ValueError(
            f"Sequence {label} length ({len(seq)}) is shorter than k={k}; "
            "refusing empty k-mer set where jaccard(empty, empty)==1.0."
        )


def compute_roc_auc(y_true: Sequence[int], y_score: Sequence[float]) -> float | None:
    """Pure-Python Mann-Whitney U ROC-AUC with average-rank tie handling."""
    if len(y_true) != len(y_score) or not y_true:
        return None
    n_pos = sum(1 for y in y_true if y == 1)
    n_neg = sum(1 for y in y_true if y == 0)
    if n_pos == 0 or n_neg == 0:
        return None

    paired = sorted(zip(y_score, y_true), key=lambda pair: pair[0])
    n = len(paired)
    sum_pos_ranks = 0.0
    i = 0
    while i < n:
        j = i + 1
        while j < n and paired[j][0] == paired[i][0]:
            j += 1
        # 1-based average rank across tied indices [i, j)
        avg_rank = (i + 1 + j) / 2.0
        for idx in range(i, j):
            if paired[idx][1] == 1:
                sum_pos_ranks += avg_rank
        i = j

    u_stat = sum_pos_ranks - (n_pos * (n_pos + 1) / 2.0)
    return round(u_stat / (n_pos * n_neg), 6)


def compute_pr_auc(y_true: Sequence[int], y_score: Sequence[float]) -> float | None:
    """Pure-Python stepwise Average Precision (PR-AUC) grouping tied scores."""
    if len(y_true) != len(y_score) or not y_true:
        return None
    n_pos = sum(1 for y in y_true if y == 1)
    if n_pos == 0 or n_pos == len(y_true):
        return None

    paired = sorted(zip(y_score, y_true), key=lambda pair: pair[0], reverse=True)
    tp = 0
    total = 0
    prev_recall = 0.0
    ap = 0.0
    i = 0
    n = len(paired)
    while i < n:
        j = i + 1
        while j < n and paired[j][0] == paired[i][0]:
            j += 1
        for idx in range(i, j):
            total += 1
            if paired[idx][1] == 1:
                tp += 1
        precision = tp / total
        recall = tp / n_pos
        ap += (recall - prev_recall) * precision
        prev_recall = recall
        i = j
    return round(ap, 6)


def compute_threshold_sweep(
    y_true: Sequence[int],
    y_score: Sequence[float],
    *,
    thresholds: Sequence[float] | None = None,
    tiebreak_target: float = 0.10,
) -> dict[str, Any]:
    """Compute Precision, Recall, F1, and FPR across calibration thresholds."""
    if thresholds is None:
        thresholds = [round(0.02 * i, 4) for i in range(1, 21)]

    rows: list[dict[str, Any]] = []
    best_f1 = -1.0
    best_thresh: float | None = None
    for thresh in thresholds:
        tp = fp = tn = fn = 0
        for label, score in zip(y_true, y_score):
            pred = 1 if score >= thresh else 0
            if pred == 1 and label == 1:
                tp += 1
            elif pred == 1 and label == 0:
                fp += 1
            elif pred == 0 and label == 0:
                tn += 1
            else:
                fn += 1
        precision = round(tp / (tp + fp), 4) if (tp + fp) > 0 else 0.0
        recall = round(tp / (tp + fn), 4) if (tp + fn) > 0 else 0.0
        f1 = (
            round(2.0 * precision * recall / (precision + recall), 4)
            if (precision + recall) > 0.0
            else 0.0
        )
        fpr = round(fp / (fp + tn), 4) if (fp + tn) > 0 else 0.0
        rows.append(
            {
                "threshold": thresh,
                "tp": tp,
                "fp": fp,
                "tn": tn,
                "fn": fn,
                "precision": precision,
                "recall": recall,
                "f1": f1,
                "fpr": fpr,
            }
        )
        if f1 > best_f1 or (
            f1 == best_f1
            and best_thresh is not None
            and abs(thresh - tiebreak_target) < abs(best_thresh - tiebreak_target)
        ):
            best_f1 = f1
            best_thresh = thresh

    return {
        "thresholds": rows,
        "best_f1_threshold": best_thresh,
        "best_f1": round(max(0.0, best_f1), 4) if rows else None,
    }


def parse_clinvar_missense_candidates(
    title: str,
    protein_change: str,
) -> list[tuple[str, int, str]]:
    """Extract candidate (ref_aa1, pos_1based, alt_aa1) missense tuples."""
    candidates: list[tuple[str, int, str]] = []
    seen: set[tuple[str, int, str]] = set()

    for m in _HGVS_P3_RE.finditer(title or ""):
        ref3, pos_s, alt3 = m.group(1), m.group(2), m.group(3)
        ref1 = AA3_TO_AA1.get(ref3)
        alt1 = AA3_TO_AA1.get(alt3)
        if ref1 and alt1 and ref1 != alt1:
            cand = (ref1, int(pos_s), alt1)
            if cand not in seen:
                seen.add(cand)
                candidates.append(cand)

    for m in _P1_TOKEN_RE.finditer(protein_change or ""):
        ref1, pos_s, alt1 = m.group(1), m.group(2), m.group(3)
        if ref1 != alt1:
            cand = (ref1, int(pos_s), alt1)
            if cand not in seen:
                seen.add(cand)
                candidates.append(cand)

    return candidates


def resolve_canonical_missense(
    title: str,
    protein_change: str,
    wt_protein_seq: str,
) -> tuple[str, int, str] | None:
    """Match a ClinVar missense candidate against the canonical UniProt sequence."""
    n = len(wt_protein_seq)
    for ref1, pos, alt1 in parse_clinvar_missense_candidates(title, protein_change):
        if 1 <= pos <= n and wt_protein_seq[pos - 1] == ref1 and alt1 != ref1:
            return (ref1, pos, alt1)
    return None


def _load_json_cache(path: Path) -> dict[str, Any] | None:
    if not path.is_file():
        return None
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else None
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        raise RuntimeError(f"Failed to read cache file {path}: {exc}") from exc


def _write_json_cache(path: Path, payload: dict[str, Any]) -> None:
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(dumps_json(payload) + "\n", encoding="utf-8")
    except OSError as exc:
        raise RuntimeError(f"Failed to write cache file {path}: {exc}") from exc


def _resolve_uniprot_accession(
    client: HttpClient,
    gene: str,
    organism: str,
    taxid: int,
    resolved_cache: dict[str, str] | None = None,
) -> tuple[str | None, bool]:
    canonical = CANONICAL_UNIPROT.get(gene, {}).get(organism)
    if canonical:
        return canonical, True
    cache_key = f"{gene.upper()}:{organism}"
    if resolved_cache is not None and cache_key in resolved_cache:
        return resolved_cache[cache_key] or None, True
    query = urllib.parse.quote(
        f"(gene_exact:{gene}) AND (organism_id:{taxid}) AND (reviewed:true)"
    )
    url = f"https://rest.uniprot.org/uniprotkb/search?query={query}&format=json&size=10"
    data = client.fetch_json(url)
    raw_results = data.get("results") if isinstance(data, dict) else None
    for entry in (raw_results if isinstance(raw_results, list) else []):
        if not isinstance(entry, dict):
            continue
        raw_genes = entry.get("genes")
        genes_block = raw_genes if isinstance(raw_genes, list) else []
        for g in genes_block:
            if not isinstance(g, dict):
                continue
            gene_name = g.get("geneName")
            primary = (
                (gene_name.get("value") if isinstance(gene_name, dict) else None) or ""
            ).strip().upper()
            if primary == gene.upper():
                acc = entry.get("primaryAccession")
                if acc:
                    acc_str = str(acc)
                    if resolved_cache is not None:
                        resolved_cache[cache_key] = acc_str
                    return acc_str, False
    if resolved_cache is not None:
        resolved_cache[cache_key] = ""
    return None, False


def _fetch_cds_sequence(client: HttpClient, accession: str) -> tuple[str, str]:
    """Fetch CDS nucleotide sequence via UniProt RefSeq/EMBL cross-references (RefSeq-first, ENA fallback)."""
    entry = client.fetch_json(f"https://rest.uniprot.org/uniprotkb/{accession}.json")
    raw_xrefs = entry.get("uniProtKBCrossReferences") if isinstance(entry, dict) else None
    xrefs = raw_xrefs if isinstance(raw_xrefs, list) else []
    embl_pids: list[str] = []
    refseq_ids: list[str] = []
    for xr in xrefs:
        if not isinstance(xr, dict):
            continue
        db_name = xr.get("database")
        raw_props = xr.get("properties")
        props = raw_props if isinstance(raw_props, list) else []
        if db_name == "EMBL":
            for prop in props:
                if (
                    isinstance(prop, dict)
                    and prop.get("key") == "ProteinId"
                    and prop.get("value")
                    and prop["value"] != "-"
                ):
                    embl_pids.append(str(prop["value"]))
        elif db_name == "RefSeq":
            for prop in props:
                if (
                    isinstance(prop, dict)
                    and prop.get("key") == "NucleotideSequenceId"
                    and prop.get("value")
                    and prop["value"] != "-"
                ):
                    refseq_ids.append(str(prop["value"]))

    for nm_id in refseq_ids[:2]:
        try:
            fasta = client.fetch_text(
                f"https://eutils.ncbi.nlm.nih.gov/entrez/eutils/efetch.fcgi?db=nuccore&id={urllib.parse.quote(nm_id)}&rettype=fasta_cds_na&retmode=text"
            )
            hdr, seq = _parse_fasta_text(fasta)
            if seq:
                return hdr or nm_id, seq
        except ApiError:
            continue

    for pid in embl_pids[:2]:
        try:
            fasta = client.fetch_text(
                f"https://www.ebi.ac.uk/ena/browser/api/fasta/{urllib.parse.quote(pid)}?download=true",
                timeout=10.0,
            )
            hdr, seq = _parse_fasta_text(fasta)
            if seq:
                return hdr or pid, seq
        except ApiError:
            continue

    raise ApiError(f"No CDS nucleotide sequence found for UniProt {accession}.")


def _fetch_or_replay_uniprot_sequence(
    *,
    accession: str,
    gene: str,
    organism: str,
    seq_type: str,
    seq_cache: dict[str, Any],
    client: HttpClient | None,
) -> tuple[dict[str, Any], bool]:
    cache_key = f"{accession}:{seq_type}"
    if not isinstance(seq_cache.get("sequences"), dict):
        seq_cache["sequences"] = {}
    cached_seqs = seq_cache["sequences"]
    cached_rec = cached_seqs.get(cache_key)
    if (
        isinstance(cached_rec, dict)
        and isinstance(cached_rec.get("sequence"), str)
        and cached_rec["sequence"]
    ):
        return cached_rec, True

    if seq_type in ("dna", "rna"):
        sibling_type = "rna" if seq_type == "dna" else "dna"
        sibling_key = f"{accession}:{sibling_type}"
        sibling_rec = cached_seqs.get(sibling_key)
        if isinstance(sibling_rec, dict):
            sibling_seq = sibling_rec.get("sequence")
            if isinstance(sibling_seq, str) and sibling_seq.strip():
                norm_sibling_seq = sibling_seq.strip().upper()
                converted_seq = (
                    norm_sibling_seq.replace("T", "U")
                    if seq_type == "rna"
                    else norm_sibling_seq.replace("U", "T")
                )
                derived_record: dict[str, Any] = {
                    "accession": accession,
                    "gene": gene,
                    "organism": organism,
                    "seq_type": seq_type,
                    "header": clean_str(str(sibling_rec.get("header") or "")),
                    "sequence": converted_seq,
                }
                cached_seqs[cache_key] = derived_record
                return derived_record, True

    if client is None:
        raise RuntimeError(f"Cache miss for {cache_key} and no HTTP client available.")

    if seq_type == "protein":
        fasta = client.fetch_text(f"https://rest.uniprot.org/uniprotkb/{accession}.fasta")
        hdr, seq = _parse_fasta_text(fasta)
    else:
        hdr, raw_cds = _fetch_cds_sequence(client, accession)
        seq = raw_cds.replace("T", "U") if seq_type == "rna" else raw_cds.replace("U", "T")

    if not seq:
        raise ApiError(f"Empty {seq_type} sequence returned for UniProt {accession}.")

    record = {
        "accession": accession,
        "gene": gene,
        "organism": organism,
        "seq_type": seq_type,
        "header": clean_str(hdr),
        "sequence": seq,
    }
    cached_seqs[cache_key] = record
    return record, False


def _fetch_clinvar_gene_variants(
    client: HttpClient,
    gene: str,
    retmax: int = 15,
) -> dict[str, list[dict[str, Any]]]:
    base = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils"
    queries = {
        "pathogenic": (
            f'{gene}[gene] AND "missense variant"[molecular consequence] AND '
            "(clinsig_pathogenic[Properties] OR clinsig_likely_pathogenic[Properties])"
        ),
        "benign": (
            f'{gene}[gene] AND "missense variant"[molecular consequence] AND '
            "(clinsig_benign[Properties] OR clinsig_likely_benign[Properties])"
        ),
    }
    out: dict[str, list[dict[str, Any]]] = {"pathogenic": [], "benign": []}
    for cls_name, term in queries.items():
        esearch_url = (
            f"{base}/esearch.fcgi?db=clinvar&term={urllib.parse.quote(term)}"
            f"&retmax={retmax}&retmode=json"
        )
        search_res = client.fetch_json(esearch_url)
        if not isinstance(search_res, dict):
            continue
        esearch_result = search_res.get("esearchresult")
        if not isinstance(esearch_result, dict):
            continue
        raw_idlist = esearch_result.get("idlist")
        if not isinstance(raw_idlist, list) or not raw_idlist:
            continue
        idlist = [str(uid).strip() for uid in raw_idlist if uid is not None and str(uid).strip()]
        if not idlist:
            continue
        ids_csv = ",".join(idlist)
        esum_url = f"{base}/esummary.fcgi?db=clinvar&id={ids_csv}&retmode=json"
        sum_res = client.fetch_json(esum_url)
        if not isinstance(sum_res, dict):
            continue
        result_block = sum_res.get("result")
        if not isinstance(result_block, dict):
            continue
        for uid in idlist:
            item = result_block.get(uid)
            if not isinstance(item, dict):
                continue
            raw_conseq = item.get("molecular_consequence_list")
            if not isinstance(raw_conseq, list):
                continue
            conseq = [str(c).lower() for c in raw_conseq if c is not None]
            if "missense variant" not in conseq:
                continue
            germline_obj = item.get("germline_classification")
            germline_desc = germline_obj.get("description") if isinstance(germline_obj, dict) else ""
            germline = str(germline_desc or "").strip()
            germline_l = germline.lower()
            if cls_name == "pathogenic":
                if "pathogenic" not in germline_l or any(
                    bad in germline_l for bad in ("conflicting", "uncertain", "benign")
                ):
                    continue
            else:
                if "benign" not in germline_l or any(
                    bad in germline_l for bad in ("conflicting", "uncertain", "pathogenic")
                ):
                    continue
            vset = item.get("variation_set")
            cdna_change = ""
            if isinstance(vset, list) and vset and isinstance(vset[0], dict):
                cdna_change = str(vset[0].get("cdna_change") or "")
            out[cls_name].append(
                {
                    "uid": uid,
                    "gene": gene,
                    "title": clean_str(str(item.get("title") or "")),
                    "protein_change": clean_str(str(item.get("protein_change") or "")),
                    "cdna_change": clean_str(cdna_change),
                    "germline_classification": clean_str(germline),
                    "label": 1 if cls_name == "pathogenic" else 0,
                }
            )
    return out


def _instantiate_encoder(bio: dict[str, Any], seq_type: str, injected_encoder: Any = None) -> Any:
    if injected_encoder is not None:
        return injected_encoder
    try:
        if seq_type == "protein":
            return bio["ESM2Encoder"]()
        return bio["NucleotideEncoder"]()
    except Exception as exc:
        raise RuntimeError(f"Failed to initialize {seq_type} semantic encoder: {exc}") from exc


def _semantic_similarity(encoder: Any, seq_a: str, seq_b: str) -> float:
    try:
        vecs = encoder.encode([seq_a, seq_b])
        return float(vecs[0] @ vecs[1])
    except Exception as exc:
        raise RuntimeError(
            f"Semantic encoding failed (check local model cache / network availability): {exc}"
        ) from exc


def run_benchmark(
    *,
    genes: Sequence[str] | str | None = None,
    mode: str = "jaccard",
    seq_type: str = "protein",
    cache_dir: str | Path | None = None,
    biobert_dir: Path | None = None,
    http_client: HttpClient | None = None,
    encoder: Any = None,
) -> dict[str, Any]:
    """Execute Build 3 UniProtKB + ClinVar bio-bert benchmarks."""
    if mode not in _VALID_MODES:
        raise ValidationError(f"Invalid --mode {mode!r}. Expected one of: jaccard, semantic.")
    if seq_type not in _VALID_SEQ_TYPES:
        raise ValidationError(
            f"Invalid --seq-type {seq_type!r}. Expected one of: protein, dna, rna."
        )

    parsed_genes = _validate_genes(genes)
    bench1_genes = parsed_genes if parsed_genes else list(DEFAULT_BENCH1_GENES)
    if parsed_genes:
        overlap = [g for g in DEFAULT_BENCH2_GENES if g in parsed_genes]
        bench2_genes = overlap if overlap else list(parsed_genes)
    else:
        bench2_genes = list(DEFAULT_BENCH2_GENES)

    cache_path = _validate_cache_dir(cache_dir)
    bio = load_biobert(biobert_dir)
    SequenceFeatures = bio["SequenceFeatures"]
    k = int(bio["DEFAULT_K"][seq_type])
    jaccard_fn = bio["jaccard"]
    HomologFinder = bio["HomologFinder"]
    thresholds_cfg = bio["THRESHOLDS"][seq_type]

    active_encoder = _instantiate_encoder(bio, seq_type, encoder) if mode == "semantic" else None
    finder = HomologFinder(encoder=active_encoder, seq_type=seq_type)

    uniprot_cache_file = cache_path / "uniprot_sequences.json" if cache_path else None
    clinvar_cache_file = cache_path / "clinvar_variants.json" if cache_path else None

    seq_cache: dict[str, Any] = (
        _load_json_cache(uniprot_cache_file) if uniprot_cache_file else None
    ) or {"schema_version": 1, "retrieved_utc": utc_now_iso(), "sequences": {}}
    clinvar_cache: dict[str, Any] = (
        _load_json_cache(clinvar_cache_file) if clinvar_cache_file else None
    ) or {"schema_version": 1, "retrieved_utc": utc_now_iso(), "genes": {}}

    client = http_client if http_client is not None else get_default_client()
    all_cache_hits = True
    warnings: list[str] = []

    # Resolve human/mouse/zebrafish accessions for active genes
    if not isinstance(seq_cache.get("sequences"), dict):
        seq_cache["sequences"] = {}
    if not isinstance(seq_cache.get("resolved_accessions"), dict):
        seq_cache["resolved_accessions"] = {}
    resolved_acc_cache = seq_cache["resolved_accessions"]
    gene_accs: dict[str, dict[str, str]] = {}
    for gene in bench1_genes + [g for g in bench2_genes if g not in bench1_genes]:
        entry = dict(CANONICAL_UNIPROT.get(gene, {}))
        if "human" not in entry:
            h_acc, hit_h = _resolve_uniprot_accession(
                client, gene, "human", 9606, resolved_acc_cache
            )
            all_cache_hits = all_cache_hits and hit_h
            if h_acc:
                entry["human"] = h_acc
        if "mouse" not in entry and gene in bench1_genes:
            m_acc, hit_m = _resolve_uniprot_accession(
                client, gene, "mouse", 10090, resolved_acc_cache
            )
            all_cache_hits = all_cache_hits and hit_m
            if m_acc:
                entry["mouse"] = m_acc
        if entry.get("human"):
            gene_accs[gene] = entry
        else:
            warnings.append(f"No reviewed UniProtKB Swiss-Prot human accession found for {gene}.")

    if parsed_genes and not any(accs.get("human") for accs in gene_accs.values()):
        raise RuntimeError(
            "No reviewed UniProtKB Swiss-Prot human accessions found for requested gene(s): "
            + ", ".join(parsed_genes)
        )

    # Build Benchmark 1 pair list (deduplicated)
    active_set = set(bench1_genes)
    pair_specs: list[tuple[str, str, str, str, int, str]] = []
    seen_pairs: set[tuple[str, str]] = set()

    def _add_pair(g_a: str, org_a: str, acc_a: str, g_b: str, org_b: str, acc_b: str, label: int, cat: str) -> None:
        key: tuple[str, str] = (acc_a, acc_b) if acc_a <= acc_b else (acc_b, acc_a)
        if acc_a == acc_b or key in seen_pairs:
            return
        seen_pairs.add(key)
        pair_specs.append((f"{g_a}_{org_a}({acc_a})", acc_a, f"{g_b}_{org_b}({acc_b})", acc_b, label, cat))

    for gene in bench1_genes:
        accs = gene_accs.get(gene, {})
        h_acc = accs.get("human")
        if not h_acc:
            continue
        if accs.get("mouse"):
            _add_pair(gene, "human", h_acc, gene, "mouse", accs["mouse"], 1, "ortholog_human_mouse")
        if accs.get("zebrafish"):
            _add_pair(gene, "human", h_acc, gene, "zebrafish", accs["zebrafish"], 1, "ortholog_human_zebrafish")

    for ga, gb in PARALOG_PAIRS:
        if ga in active_set or gb in active_set:
            acc_a = (gene_accs.get(ga) or CANONICAL_UNIPROT.get(ga, {})).get("human")
            acc_b = (gene_accs.get(gb) or CANONICAL_UNIPROT.get(gb, {})).get("human")
            if acc_a and acc_b:
                _add_pair(ga, "human", acc_a, gb, "human", acc_b, 0, "paralog")

    decoy_added = 0
    for ga, gb in DECOY_PAIRS:
        if ga in active_set and gb in active_set:
            acc_a = (gene_accs.get(ga) or {}).get("human")
            acc_b = (gene_accs.get(gb) or {}).get("human")
            if acc_a and acc_b:
                _add_pair(ga, "human", acc_a, gb, "human", acc_b, 0, "decoy")
                decoy_added += 1

    # Ensure single-gene or mouse-first runs still have a cross-family decoy if needed
    if decoy_added == 0 and bench1_genes:
        anchor = next(
            (g for g in bench1_genes if (gene_accs.get(g) or {}).get("human")),
            None,
        )
        if anchor is not None:
            anchor_acc = (gene_accs.get(anchor) or {}).get("human")
            fallback_decoy = "MGMT" if anchor != "MGMT" else "SMO"
            decoy_acc = CANONICAL_UNIPROT[fallback_decoy]["human"]
            if anchor_acc and decoy_acc:
                _add_pair(anchor, "human", anchor_acc, fallback_decoy, "human", decoy_acc, 0, "decoy")

    # Fetch sequences for all needed accessions
    acc_meta: dict[str, tuple[str, str]] = {}
    for _, acc_a, _, acc_b, _, _ in pair_specs:
        if acc_a not in acc_meta:
            acc_meta[acc_a] = (acc_a, "uniprot")
        if acc_b not in acc_meta:
            acc_meta[acc_b] = (acc_b, "uniprot")
    for gene in bench2_genes:
        h_acc = (gene_accs.get(gene) or {}).get("human")
        if h_acc and h_acc not in acc_meta:
            acc_meta[h_acc] = (gene, "human")

    # Populate friendly gene/organism labels ONLY for required accessions
    for gene, org_map in list(gene_accs.items()) + list(CANONICAL_UNIPROT.items()):
        for org, acc in org_map.items():
            if acc in acc_meta:
                acc_meta[acc] = (gene, org)

    loaded_seqs: dict[str, dict[str, Any]] = {}
    last_api_err: ApiError | None = None
    for acc, (gene_lbl, org_lbl) in acc_meta.items():
        try:
            rec, hit = _fetch_or_replay_uniprot_sequence(
                accession=acc,
                gene=gene_lbl,
                organism=org_lbl,
                seq_type=seq_type,
                seq_cache=seq_cache,
                client=client,
            )
            all_cache_hits = all_cache_hits and hit
            loaded_seqs[acc] = rec
        except ApiError as exc:
            last_api_err = exc
            warnings.append(f"Sequence fetch skipped for {gene_lbl} ({acc}, {seq_type}): {exc}")

    if acc_meta and not loaded_seqs and last_api_err is not None:
        raise last_api_err

    # Evaluate Benchmark 1
    bench1_pairs: list[dict[str, Any]] = []
    b1_labels: list[int] = []
    b1_scores: list[float] = []
    for name_a, acc_a, name_b, acc_b, label, category in pair_specs:
        rec_a = loaded_seqs.get(acc_a)
        rec_b = loaded_seqs.get(acc_b)
        if not rec_a or not rec_b:
            continue
        seq_a = rec_a["sequence"]
        seq_b = rec_b["sequence"]
        try:
            _guard_min_seq_length(seq_a, k, name_a)
            _guard_min_seq_length(seq_b, k, name_b)
        except ValueError as exc:
            warnings.append(str(exc))
            continue

        sf_a = SequenceFeatures.from_sequence(name_a, seq_a, seq_type=seq_type, k=k)
        sf_b = SequenceFeatures.from_sequence(name_b, seq_b, seq_type=seq_type, k=k)
        jac = float(jaccard_fn(sf_a.kgrams, sf_b.kgrams))
        match = finder.find_homolog(sf_a, [sf_b])
        sem_score = (
            _semantic_similarity(active_encoder, sf_a.sequence, sf_b.sequence)
            if active_encoder is not None
            else (match.semantic_score if match else 0.0)
        )
        score_used = sem_score if mode == "semantic" else jac
        b1_labels.append(label)
        b1_scores.append(score_used)
        bench1_pairs.append(
            {
                "pair_a": name_a,
                "pair_b": name_b,
                "label": label,
                "category": category,
                "len_a": sf_a.length,
                "len_b": sf_b.length,
                "jaccard": round(jac, 6),
                "semantic_score": round(sem_score, 6),
                "confidence": match.confidence if match else "LOW",
                "score_used": round(score_used, 6),
            }
        )

    b1_roc = compute_roc_auc(b1_labels, b1_scores)
    b1_pr = compute_pr_auc(b1_labels, b1_scores)
    b1_sweep = compute_threshold_sweep(
        b1_labels, b1_scores, tiebreak_target=thresholds_cfg.jaccard_min
    )
    if b1_roc is None:
        warnings.append("Benchmark 1 ROC-AUC/PR-AUC unavailable (single-class or empty pairs).")

    # Evaluate Benchmark 2 (NCBI ClinVar Missense Pathogenic vs Benign)
    if not isinstance(clinvar_cache.get("genes"), dict):
        clinvar_cache["genes"] = {}
    clinvar_genes_cache = clinvar_cache["genes"]
    bench2_variants: list[dict[str, Any]] = []
    b2_labels: list[int] = []
    b2_scores: list[float] = []
    skipped_isoform_mismatch = 0
    skipped_cds_mismatch = 0
    skipped_short_seq = 0

    for gene in bench2_genes:
        h_acc = (gene_accs.get(gene) or {}).get("human")
        if not h_acc:
            warnings.append(f"Benchmark 2 skipped {gene}: no human UniProt accession.")
            continue

        # Benchmark 2 always validates protein HGVS positions against canonical human protein
        prot_rec = loaded_seqs.get(h_acc) if seq_type == "protein" else None
        if prot_rec is None:
            try:
                prot_rec, hit_p = _fetch_or_replay_uniprot_sequence(
                    accession=h_acc,
                    gene=gene,
                    organism="human",
                    seq_type="protein",
                    seq_cache=seq_cache,
                    client=client,
                )
                all_cache_hits = all_cache_hits and hit_p
            except ApiError as exc:
                warnings.append(f"Benchmark 2 protein fetch skipped for {gene} ({h_acc}): {exc}")
                continue
        wt_prot = prot_rec["sequence"]
        wt_nuc = loaded_seqs[h_acc]["sequence"] if (seq_type != "protein" and h_acc in loaded_seqs) else None

        if gene in clinvar_genes_cache:
            g_vars = clinvar_genes_cache[gene]
        else:
            all_cache_hits = False
            g_vars = _fetch_clinvar_gene_variants(client, gene, retmax=15)
            clinvar_genes_cache[gene] = g_vars

        if seq_type == "protein":
            if len(wt_prot) < k:
                skipped_short_seq += 1
                continue
            wt_sf_full = SequenceFeatures.from_sequence(f"{gene}_WT", wt_prot, seq_type="protein", k=k)
        else:
            if not wt_nuc or len(wt_nuc) < k:
                skipped_short_seq += 1
                continue
            wt_sf_full = SequenceFeatures.from_sequence(f"{gene}_WT", wt_nuc, seq_type=seq_type, k=k)

        for cls_key in ("pathogenic", "benign"):
            raw_cls_list = g_vars.get(cls_key) if isinstance(g_vars, dict) else None
            for v in (raw_cls_list if isinstance(raw_cls_list, list) else []):
                if not isinstance(v, dict):
                    continue
                resolved = resolve_canonical_missense(
                    v.get("title", ""), v.get("protein_change", ""), wt_prot
                )
                if resolved is None:
                    skipped_isoform_mismatch += 1
                    continue
                ref1, pos, alt1 = resolved

                if seq_type == "protein":
                    wt_seq_used = wt_prot
                    mut_seq_used = wt_prot[: pos - 1] + alt1 + wt_prot[pos:]
                    w_start = max(0, pos - 1 - 15)
                    w_end = min(len(wt_prot), pos + 15)
                    wt_win = wt_prot[w_start:w_end]
                    mut_win = mut_seq_used[w_start:w_end]
                    mut_notation = f"{ref1}{pos}{alt1}"
                else:
                    assert wt_nuc is not None
                    cm = _CDNA_RE.search(v.get("cdna_change", "") or v.get("title", ""))
                    if not cm:
                        skipped_cds_mismatch += 1
                        continue
                    cpos = int(cm.group(1))
                    cref = cm.group(2).upper()
                    calt = cm.group(3).upper()
                    if seq_type == "rna":
                        cref = cref.replace("T", "U")
                        calt = calt.replace("T", "U")
                    if not (1 <= cpos <= len(wt_nuc)) or wt_nuc[cpos - 1] != cref:
                        skipped_cds_mismatch += 1
                        continue
                    wt_seq_used = wt_nuc
                    mut_seq_used = wt_nuc[: cpos - 1] + calt + wt_nuc[cpos:]
                    w_start = max(0, cpos - 1 - 21)
                    w_end = min(len(wt_nuc), cpos + 21)
                    wt_win = wt_nuc[w_start:w_end]
                    mut_win = mut_seq_used[w_start:w_end]
                    mut_notation = f"c.{cpos}{cref}>{calt}"

                if len(mut_seq_used) < k or len(wt_win) < k or len(mut_win) < k:
                    skipped_short_seq += 1
                    continue

                mut_sf_full = SequenceFeatures.from_sequence(
                    f"{gene}_{mut_notation}", mut_seq_used, seq_type=seq_type, k=k
                )
                delta_j = 1.0 - float(jaccard_fn(wt_sf_full.kgrams, mut_sf_full.kgrams))

                wt_win_sf = SequenceFeatures.from_sequence("wt_win", wt_win, seq_type=seq_type, k=k)
                mut_win_sf = SequenceFeatures.from_sequence("mut_win", mut_win, seq_type=seq_type, k=k)
                delta_local_j = 1.0 - float(jaccard_fn(wt_win_sf.kgrams, mut_win_sf.kgrams))

                sem_dist = (
                    1.0 - _semantic_similarity(active_encoder, wt_seq_used, mut_seq_used)
                    if active_encoder is not None
                    else None
                )
                score_used = sem_dist if sem_dist is not None else delta_j
                label = int(v["label"])
                b2_labels.append(label)
                b2_scores.append(score_used)
                bench2_variants.append(
                    {
                        "uid": v["uid"],
                        "gene": gene,
                        "accession": h_acc,
                        "protein_variant": f"{ref1}{pos}{alt1}",
                        "variant_scored": mut_notation,
                        "germline_classification": v["germline_classification"],
                        "label": label,
                        "delta_jaccard": round(delta_j, 6),
                        "delta_local_jaccard": round(delta_local_j, 6),
                        "semantic_distance": round(sem_dist, 6) if sem_dist is not None else None,
                        "score_used": round(score_used, 6),
                    }
                )

    b2_roc = compute_roc_auc(b2_labels, b2_scores)
    b2_pr = compute_pr_auc(b2_labels, b2_scores)
    b2_sweep = compute_threshold_sweep(b2_labels, b2_scores, tiebreak_target=0.02)
    b2_fine_sweep = compute_threshold_sweep(
        b2_labels,
        b2_scores,
        thresholds=[round(0.002 * i, 4) for i in range(1, 21)],
        tiebreak_target=0.01,
    )
    if b2_roc is None:
        warnings.append("Benchmark 2 ROC-AUC/PR-AUC unavailable (single-class or empty variants).")

    if cache_path is not None:
        if uniprot_cache_file is not None:
            _write_json_cache(uniprot_cache_file, seq_cache)
        if clinvar_cache_file is not None:
            _write_json_cache(clinvar_cache_file, clinvar_cache)

    payload = {
        "biobert_path": bio["path"],
        "mode": mode,
        "seq_type": seq_type,
        "k": k,
        "genes_requested": parsed_genes,
        "cache_dir": str(cache_path) if cache_path else None,
        "cache_hit": bool(cache_path is not None and all_cache_hits),
        "benchmark1_uniprot": {
            "total_pairs": len(bench1_pairs),
            "positive_pairs": sum(1 for y in b1_labels if y == 1),
            "negative_pairs": sum(1 for y in b1_labels if y == 0),
            "roc_auc": b1_roc,
            "pr_auc": b1_pr,
            "best_f1_threshold": b1_sweep["best_f1_threshold"],
            "best_f1": b1_sweep["best_f1"],
            "threshold_sweep": b1_sweep["thresholds"],
            "pairs": bench1_pairs,
        },
        "benchmark2_clinvar": {
            "genes": bench2_genes,
            "total_variants": len(bench2_variants),
            "pathogenic_count": sum(1 for y in b2_labels if y == 1),
            "benign_count": sum(1 for y in b2_labels if y == 0),
            "skipped_isoform_mismatch": skipped_isoform_mismatch,
            "skipped_cds_mismatch": skipped_cds_mismatch,
            "skipped_short_seq": skipped_short_seq,
            "roc_auc": b2_roc,
            "pr_auc": b2_pr,
            "best_f1_threshold": b2_sweep["best_f1_threshold"],
            "best_f1": b2_sweep["best_f1"],
            "threshold_sweep": b2_sweep["thresholds"],
            "fine_delta_sweep": b2_fine_sweep["thresholds"],
            "fine_best_f1_threshold": b2_fine_sweep["best_f1_threshold"],
            "variants": bench2_variants,
            "caveat": (
                "Single-residue missense delta (1 - J) on full-length proteins scales inversely "
                "with sequence length (~ 2*k / (L + k)); local-window delta and optional semantic "
                "distance are reported alongside full-length 1 - J without synthetic rescaling."
            ),
        },
        "warnings": warnings,
    }
    return build_json_envelope(source="neuro_suite.builds.biobert_bench", payload=payload)


def render_benchmark_markdown(envelope: dict[str, Any]) -> str:
    """Render concise Markdown report for Build 3 benchmarks (zero U+2014)."""
    b1 = envelope["benchmark1_uniprot"]
    b2 = envelope["benchmark2_clinvar"]
    header = render_md_header(
        "bio-bert UniProtKB & NCBI ClinVar Benchmark Report",
        source=envelope["source"],
        retrieved_utc=envelope["retrieved_utc"],
        metadata={
            "Mode": envelope["mode"],
            "Sequence Type": f"{envelope['seq_type']} (k={envelope['k']})",
            "bio-bert Path": envelope["biobert_path"],
            "Cache Hit": str(envelope["cache_hit"]),
        },
    )

    lines: list[str] = [
        header,
        "## Benchmark 1: UniProtKB Swiss-Prot Ortholog vs Paralog/Decoy",
        "",
        f"- **Pairs evaluated**: {b1['total_pairs']} (positive={b1['positive_pairs']}, negative={b1['negative_pairs']})",
        f"- **ROC-AUC**: {b1['roc_auc']} | **PR-AUC**: {b1['pr_auc']} | **Best F1**: {b1['best_f1']} at threshold `{b1['best_f1_threshold']}`",
        "",
        "| Pair A | Pair B | Category | Label | Jaccard | Semantic | Confidence |",
        "|---|---|---|---:|---:|---:|---|",
    ]
    for p in b1["pairs"]:
        lines.append(
            f"| {clean_str(p['pair_a'])} | {clean_str(p['pair_b'])} | {p['category']} | "
            f"{p['label']} | {p['jaccard']:.4f} | {p['semantic_score']:.4f} | {p['confidence']} |"
        )

    lines.extend(
        [
            "",
            "### Benchmark 1 Threshold Sweep (0.02..0.40)",
            "",
            "| Threshold | Precision | Recall | F1 | FPR |",
            "|---:|---:|---:|---:|---:|",
        ]
    )
    for row in b1["threshold_sweep"]:
        lines.append(
            f"| {row['threshold']:.2f} | {row['precision']:.4f} | {row['recall']:.4f} | "
            f"{row['f1']:.4f} | {row['fpr']:.4f} |"
        )

    lines.extend(
        [
            "",
            "## Benchmark 2: NCBI ClinVar Missense Pathogenic vs Benign",
            "",
            f"- **Variants evaluated**: {b2['total_variants']} (pathogenic={b2['pathogenic_count']}, benign={b2['benign_count']}, skipped_isoform={b2['skipped_isoform_mismatch']})",
            f"- **ROC-AUC**: {b2['roc_auc']} | **PR-AUC**: {b2['pr_auc']} | **Best F1**: {b2['best_f1']} at threshold `{b2['best_f1_threshold']}`",
            f"- **Caveat**: {clean_str(b2['caveat'])}",
            "",
            "| UID | Gene | Variant | Classification | Label | 1-J (Full) | 1-J (Local) |",
            "|---|---|---|---|---:|---:|---:|",
        ]
    )
    for v in b2["variants"][:30]:
        lines.append(
            f"| {v['uid']} | {v['gene']} | {v['variant_scored']} | "
            f"{clean_str(v['germline_classification'])} | {v['label']} | "
            f"{v['delta_jaccard']:.6f} | {v['delta_local_jaccard']:.4f} |"
        )
    if len(b2["variants"]) > 30:
        lines.append(f"\n*Showing first 30 of {len(b2['variants'])} verified variants.*")

    if envelope["warnings"]:
        lines.extend(["", "## Warnings", ""])
        for w in envelope["warnings"]:
            lines.append(f"- {clean_str(w)}")

    lines.append("")
    lines.append(
        render_md_footer(
            source=envelope["source"],
            retrieved_utc=envelope["retrieved_utc"],
        )
    )
    rendered = "\n".join(lines) + "\n"
    return assert_no_em_dashes(rendered, context="Markdown report")


def register_parser(subparsers: argparse._SubParsersAction[Any]) -> argparse.ArgumentParser:
    """Register the `biobert-bench` subcommand."""
    parser: argparse.ArgumentParser = subparsers.add_parser(
        SUBCOMMAND,
        help="Benchmark bio-bert on UniProtKB ortholog/paralog pairs and NCBI ClinVar missense variants.",
    )
    parser.add_argument(
        "--genes",
        default=None,
        help="Optional comma-separated gene symbols (e.g. IDH1,BRAF,TP53).",
    )
    parser.add_argument(
        "--mode",
        choices=("jaccard", "semantic"),
        default="jaccard",
        help="Scoring mode: k-mer jaccard (default) or semantic (ESM2 / DNABERT-2).",
    )
    parser.add_argument(
        "--seq-type",
        dest="seq_type",
        choices=("protein", "dna", "rna"),
        default="protein",
        help="Sequence alphabet for bio-bert (default: protein).",
    )
    parser.add_argument(
        "--cache-dir",
        dest="cache_dir",
        default=None,
        help="Directory for deterministic JSON caching and offline replay.",
    )
    parser.add_argument(
        "--out-json",
        dest="out_json",
        default=None,
        help="Optional output path for JSON benchmark report.",
    )
    parser.add_argument(
        "--out-md",
        dest="out_md",
        default=None,
        help="Optional output path for Markdown benchmark report.",
    )
    parser.set_defaults(_handler=run_cli)
    return parser


def run_cli(args: argparse.Namespace) -> int:
    """Execute Build 3 (`biobert-bench`) CLI."""
    out_json_path = _validate_out_path(getattr(args, "out_json", None), "out_json")
    out_md_path = _validate_out_path(getattr(args, "out_md", None), "out_md")

    envelope = run_benchmark(
        genes=getattr(args, "genes", None),
        mode=getattr(args, "mode", "jaccard"),
        seq_type=getattr(args, "seq_type", "protein"),
        cache_dir=getattr(args, "cache_dir", None),
    )

    if out_json_path is not None:
        try:
            out_json_path.parent.mkdir(parents=True, exist_ok=True)
            out_json_path.write_text(dumps_json(envelope) + "\n", encoding="utf-8")
        except OSError as exc:
            raise RuntimeError(f"Failed to write JSON output {out_json_path}: {exc}") from exc

    if out_md_path is not None:
        md_text = render_benchmark_markdown(envelope)
        try:
            out_md_path.parent.mkdir(parents=True, exist_ok=True)
            out_md_path.write_text(md_text, encoding="utf-8")
        except OSError as exc:
            raise RuntimeError(f"Failed to write Markdown output {out_md_path}: {exc}") from exc

    b1 = envelope["benchmark1_uniprot"]
    b2 = envelope["benchmark2_clinvar"]
    summary_lines = [
        f"biobert-bench ({envelope['mode']} | {envelope['seq_type']} k={envelope['k']})",
        f"  Benchmark 1 (UniProt): pairs={b1['total_pairs']} (pos={b1['positive_pairs']}, neg={b1['negative_pairs']}) ROC-AUC={b1['roc_auc']} PR-AUC={b1['pr_auc']} best_F1={b1['best_f1']}@{b1['best_f1_threshold']}",
        f"  Benchmark 2 (ClinVar): variants={b2['total_variants']} (path={b2['pathogenic_count']}, ben={b2['benign_count']}) ROC-AUC={b2['roc_auc']} PR-AUC={b2['pr_auc']}",
        f"  advisory_only={envelope['advisory_only']} | clinical_action_authorized={envelope['clinical_action_authorized']} | sentience_claimed={envelope['sentience_claimed']}",
    ]
    if out_json_path is not None:
        summary_lines.append(f"  JSON written: {out_json_path}")
    if out_md_path is not None:
        summary_lines.append(f"  Markdown written: {out_md_path}")
    out_str = "\n".join(summary_lines) + "\n"
    assert_no_em_dashes(out_str, context="stdout summary")
    sys.stdout.write(out_str)
    return 0


__all__ = [
    "BUILD_ID",
    "SISTER",
    "COORDS",
    "SUBCOMMAND",
    "CANONICAL_UNIPROT",
    "load_biobert",
    "compute_roc_auc",
    "compute_pr_auc",
    "compute_threshold_sweep",
    "parse_clinvar_missense_candidates",
    "resolve_canonical_missense",
    "run_benchmark",
    "render_benchmark_markdown",
    "register_parser",
    "run_cli",
]
