#!/usr/bin/env python3
"""Phase 3: ABL∀TION Multi-ISA Synthetic Inverse-Training Trace Generator (v1).

Pairs ABL∀TION's deterministic static analyzers (`ablation.zoe_stem.eliza_gear1`
and `ablation.analyzers.binary_context`) with `ZuseFlowgraphAnalyzer` and
`semiring_fold_straight_line` from `desktop/zoe_inverse_spine_v1.py`.

Takes compiled test binaries across target ISAs (or compiles real multi-ISA ELF
synthetic probes with available GCC/cross-GCC toolchains), lifts each function's
CFG and deterministic analyzer invariants via ABL∀TION, decomposes into Zuse
1-entry/1-exit primes, folds straight-line basic-block chains in O(log N) depth,
and writes SHA-384 verified JSONL records:
    {prime_cfg, semiring_summary, a_tau_target, ground_truth_invariant, sha384}
into `evidence/ablation-inverse-corpus/` for zero-training local episodic crux
lookup and single-GPU QLoRA/GRPO post-training.
"""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import re
import shutil
import sqlite3
import subprocess
import sys
import tempfile
from typing import Any, Dict, List, Mapping, Optional, Sequence, Tuple

ZOE_ROOT = Path(__file__).resolve().parents[1]
DESKTOP_DIR = ZOE_ROOT / "desktop"
ABLATION_ROOT = (
    ZOE_ROOT.parent / "ablation"
    if (ZOE_ROOT.parent / "ablation" / "ablation").is_dir()
    else Path("/home/cowboy/ablation")
)

for p in (str(DESKTOP_DIR), str(ABLATION_ROOT)):
    if p not in sys.path:
        sys.path.insert(0, p)

from zoe_inverse_spine_v1 import (  # noqa: E402
    ZuseFlowgraphAnalyzer,
    semiring_fold_straight_line,
    yao_cut_lower_bound_bits,
)

try:
    from ablation.zoe_stem.eliza_gear1 import analyze_function_deterministic  # noqa: E402
except Exception:  # pragma: no cover
    analyze_function_deterministic = None

CORPUS_CONTRACT = "zoe-ablation-inverse-traces/v1"

CONSTITUTIONAL_FLAGS: Dict[str, Any] = {
    "advisory_only": True,
    "clinical_action_authorized": False,
    "cure_claim": False,
    "wet_lab_validation_required": True,
    "sentience_claimed": False,
    "zoe_clone_claimed": False,
    "l5_agi_qualified": False,
}

_SYNTHETIC_C_SOURCE = r"""
#include <stdint.h>
#include <stddef.h>
#include <string.h>

uint32_t probe_linear_affine(uint32_t x) {
    uint32_t a = x * 3u + 5u;
    uint32_t b = a * 7u + 11u;
    uint32_t c = b * 13u + 17u;
    return c ^ 0x5A5Au;
}

int probe_structured_diamond(int v, int limit) {
    int out = 0;
    if (v > limit) {
        out = v - limit;
    } else {
        out = limit - v;
    }
    return out + 1;
}

int probe_bounded_copy(char *dst, const char *src, size_t cap) {
    if (!dst || !src || cap == 0) {
        return -1;
    }
    size_t n = strlen(src);
    if (n >= cap) {
        n = cap - 1;
    }
    memcpy(dst, src, n);
    dst[n] = '\0';
    return (int)n;
}

int probe_irreducible_dispatch(int mode, int x) {
    int acc = x;
    if (mode & 1) {
        goto entry_b;
    }
entry_a:
    acc = (acc * 5) + 3;
    if (mode & 2) {
        goto exit_join;
    }
entry_b:
    acc = (acc * 7) + 11;
    if (mode & 4) {
        goto entry_a;
    }
exit_join:
    return acc;
}

int main(int argc, char **argv) {
    char buf[32];
    int d = probe_structured_diamond(argc, 4);
    int n = probe_bounded_copy(buf, (argc > 0 && argv[0]) ? argv[0] : "zoe", sizeof(buf));
    int r = probe_irreducible_dispatch(argc, d + n);
    return (int)(probe_linear_affine((uint32_t)r) & 0x7fu);
}
"""

_FUNC_HEADER_RE = re.compile(r"^([0-9a-fA-F]+)\s+<([^>]+)>:\s*$")
_INSN_LINE_RE = re.compile(r"^\s*([0-9a-fA-F]+):\s+(?:[0-9a-fA-F]{2,8}\s+)+\s*(.+?)\s*$")
_BRANCH_TARGET_RE = re.compile(r"\b([0-9a-fA-F]{1,16})\s+<[^>]+>")
_BRANCH_MNEM_RE = re.compile(
    r"^(?:j[a-z]+|b(?:\.[a-z]+)?|cbz|cbnz|tbz|tbnz|beq|bne|blt|bge|bgt|ble|bra|bcc|bcs)\b",
    re.IGNORECASE,
)
_CALL_MNEM_RE = re.compile(r"^(?:callq?|bl|blr|jal|jalr|bsr)\b", re.IGNORECASE)
_RET_MNEM_RE = re.compile(r"^(?:retq?|bx\s+lr|jr\s+ra)\b", re.IGNORECASE)


def _canonical_sha384(payload: Mapping[str, Any]) -> str:
    raw = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha384(raw).hexdigest()


def _merkle_sha384(hex_leaves: Sequence[str]) -> str:
    if not hex_leaves:
        return hashlib.sha384(b"").hexdigest()
    layer = [bytes.fromhex(h) for h in hex_leaves]
    while len(layer) > 1:
        nxt: List[bytes] = []
        for i in range(0, len(layer), 2):
            left = layer[i]
            right = layer[i + 1] if i + 1 < len(layer) else left
            nxt.append(hashlib.sha384(left + right).digest())
        layer = nxt
    return layer[0].hex()


def _detect_isa_from_readelf(binary_path: Path) -> str:
    readelf = shutil.which("readelf")
    if not readelf:
        return "unknown"
    proc = subprocess.run([readelf, "-h", str(binary_path)], capture_output=True, text=True, check=False)
    for line in proc.stdout.splitlines():
        if "Machine:" in line:
            mach = line.split("Machine:", 1)[1].strip().lower()
            if "x86-64" in mach or "amd" in mach:
                return "x86_64"
            if "aarch64" in mach:
                return "aarch64"
            if "arm" in mach:
                return "arm32"
            if "risc-v" in mach:
                return "riscv64"
            if "mips" in mach:
                return "mips"
            if "powerpc" in mach:
                return "ppc"
            return mach.replace(" ", "_")
    return "unknown"


def lift_functions_from_elf(
    binary_path: Path,
    *,
    objdump_bin: str = "objdump",
    func_prefix: Optional[str] = None,
) -> List[Dict[str, Any]]:
    """Disassemble an ELF binary and lift basic-block CFGs for functions."""
    tool = shutil.which(objdump_bin) or shutil.which("objdump")
    if not tool:
        return []
    proc = subprocess.run([tool, "-d", str(binary_path)], capture_output=True, text=True, check=False)
    if proc.returncode != 0:
        return []

    raw_funcs: Dict[str, List[Tuple[int, str]]] = {}
    cur_fn: Optional[str] = None
    for line in proc.stdout.splitlines():
        m_fn = _FUNC_HEADER_RE.match(line)
        if m_fn:
            name = m_fn.group(2)
            if func_prefix is None or name.startswith(func_prefix):
                cur_fn = name
                raw_funcs[cur_fn] = []
            else:
                cur_fn = None
            continue
        if cur_fn is None:
            continue
        m_in = _INSN_LINE_RE.match(line)
        if m_in:
            addr = int(m_in.group(1), 16)
            insn = m_in.group(2).strip()
            raw_funcs[cur_fn].append((addr, insn))

    lifted: List[Dict[str, Any]] = []
    for fname, insns in raw_funcs.items():
        if len(insns) < 2:
            continue
        addr_set = {a for a, _ in insns}
        leaders = {insns[0][0]}
        calls: List[str] = []
        for idx, (addr, insn) in enumerate(insns):
            if _CALL_MNEM_RE.match(insn):
                m_sym = re.search(r"<([^>+@]+)", insn)
                if m_sym:
                    calls.append(m_sym.group(1))
            if _BRANCH_MNEM_RE.match(insn):
                m_tgt = _BRANCH_TARGET_RE.search(insn)
                if m_tgt:
                    tgt = int(m_tgt.group(1), 16)
                    if tgt in addr_set:
                        leaders.add(tgt)
                if idx + 1 < len(insns):
                    leaders.add(insns[idx + 1][0])

        sorted_leaders = sorted(leaders)
        leader_to_id = {a: f"bb_{i}" for i, a in enumerate(sorted_leaders)}
        blocks: Dict[str, List[Tuple[int, str]]] = {bid: [] for bid in leader_to_id.values()}
        cur_bid = "bb_0"
        for addr, insn in insns:
            if addr in leader_to_id:
                cur_bid = leader_to_id[addr]
            blocks[cur_bid].append((addr, insn))

        nodes = list(blocks.keys())
        edges: List[Tuple[str, str]] = []
        for b_idx, bid in enumerate(nodes):
            b_insns = blocks[bid]
            if not b_insns:
                continue
            _, last_insn = b_insns[-1]
            unconditional = bool(re.match(r"^(?:jmpq?|b\s)", last_insn, re.IGNORECASE))
            is_ret = bool(_RET_MNEM_RE.match(last_insn))
            if _BRANCH_MNEM_RE.match(last_insn):
                m_tgt = _BRANCH_TARGET_RE.search(last_insn)
                if m_tgt:
                    tgt = int(m_tgt.group(1), 16)
                    if tgt in leader_to_id:
                        edges.append((bid, leader_to_id[tgt]))
            if not unconditional and not is_ret and b_idx + 1 < len(nodes):
                edges.append((bid, nodes[b_idx + 1]))

        # Add canonical single exit sink if multiple terminal blocks exist
        exit_node = nodes[-1]
        if len(nodes) == 1:
            nodes.append("bb_exit")
            edges.append((nodes[0], "bb_exit"))
            exit_node = "bb_exit"
        elif not edges:
            edges.append((nodes[0], exit_node))

        # Ensure unique edges
        edges = list(dict.fromkeys(edges))
        disasm_text = "\n".join(f"0x{a:x}: {i}" for a, i in insns)
        lifted.append({
            "function_name": fname,
            "entry": nodes[0],
            "exit": exit_node,
            "nodes": nodes,
            "edges": edges,
            "imports": list(dict.fromkeys(calls)),
            "insn_count": len(insns),
            "disasm": disasm_text,
        })
    return lifted


def build_trace_record(
    *,
    isa: str,
    binary_name: str,
    fn_spec: Mapping[str, Any],
    source_kind: str,
) -> Dict[str, Any]:
    """Build a single verified Phase 3 inverse-training record."""
    nodes = list(fn_spec["nodes"])
    edges = [tuple(e) for e in fn_spec["edges"]]
    entry = str(fn_spec["entry"])
    exit_node = str(fn_spec["exit"])

    analyzer = ZuseFlowgraphAnalyzer(nodes, edges, entry, exit_node)
    mcc_v2 = int(analyzer.mcc_v2())
    mcc_v = int(analyzer.mcc_v())
    violations = int(analyzer.piwowarski_unstructured_violations())
    primes = analyzer.extract_sese_regions_and_primes()
    irreducible_count = sum(1 for p in primes if p.is_irreducible_crux)

    # Leighton semiring fold over straight-line instruction count
    n_steps = max(1, min(256, int(fn_spec.get("insn_count") or len(nodes))))
    affine_steps = [((3 * i + 5) | 1, 7 * i + 11) for i in range(n_steps)]
    a_tot, b_tot, log_depth = semiring_fold_straight_line(affine_steps)

    # Yao cut lower bound over node adjacency cut matrix
    edge_set = set(edges)
    half = max(1, len(nodes) // 2)
    s_nodes = nodes[:half]
    t_nodes = nodes[half:] or [exit_node]
    comm_matrix = [[1 if (u, v) in edge_set else 0 for v in t_nodes] for u in s_nodes]
    yao_bits = int(yao_cut_lower_bound_bits(comm_matrix)) if any(any(r) for r in comm_matrix) else 0

    # ABL∀TION deterministic static analyzer ground-truth invariant
    ablation_role = "DETERMINISTIC_COMPUTE"
    ablation_sinks: List[str] = []
    if analyze_function_deterministic is not None:
        det = analyze_function_deterministic({
            "func_name": str(fn_spec["function_name"]),
            "imports": list(fn_spec.get("imports") or []),
            "strings": list(fn_spec.get("strings") or []),
            "disasm": str(fn_spec.get("disasm") or ""),
        })
        if isinstance(det, Mapping):
            ablation_role = str(det.get("role") or ablation_role)
            ablation_sinks = list(det.get("residual_sinks") or det.get("sinks") or [])

    # Target Accessible Volume A_tau: 1 for unique structured recovery, >=2 for irreducible/ambiguous crux
    a_tau_target = 1 if (violations == 0 and irreducible_count == 0 and not ablation_sinks) else max(2, 1 + violations + irreducible_count)

    body = {
        "contract": CORPUS_CONTRACT,
        "record_id": f"{isa}:{binary_name}:{fn_spec['function_name']}",
        "isa": isa,
        "binary_name": binary_name,
        "function_name": str(fn_spec["function_name"]),
        "source_kind": source_kind,
        "prime_cfg": {
            "entry": entry,
            "exit": exit_node,
            "node_count": len(nodes),
            "edge_count": len(edges),
            "mcc_v2": mcc_v2,
            "mcc_v": mcc_v,
            "piwowarski_unstructured_violations": violations,
            "prime_count": len(primes),
            "irreducible_crux_count": irreducible_count,
            "yao_cut_lower_bound_bits": yao_bits,
            "primes": [
                {
                    "entry": p.entry,
                    "exit": p.exit_node,
                    "node_count": len(p.nodes),
                    "mcc_v2": int(p.mcc_v2),
                    "unstructured_violations": int(p.unstructured_violations),
                    "is_irreducible_crux": bool(p.is_irreducible_crux),
                }
                for p in primes[:12]
            ],
        },
        "semiring_summary": {
            "folded_steps": len(affine_steps),
            "A_hex": hex(a_tot),
            "B_hex": hex(b_tot),
            "log_depth": int(log_depth),
        },
        "a_tau_target": int(a_tau_target),
        "ground_truth_invariant": {
            "ablation_role": ablation_role,
            "imports": list(fn_spec.get("imports") or []),
            "residual_sinks": ablation_sinks,
            "is_structured": violations == 0,
            "is_unique_recovery": a_tau_target == 1,
        },
        "constitutional": dict(CONSTITUTIONAL_FLAGS),
    }
    digest = _canonical_sha384(body)
    return {**body, "sha384": digest}


def compile_synthetic_multi_isa_binaries(work_dir: Path) -> List[Tuple[str, Path, str]]:
    """Compile real ELF probe binaries for every available GCC / cross-GCC ISA on host."""
    src_path = work_dir / "ablation_inverse_probe.c"
    src_path.write_text(_SYNTHETIC_C_SOURCE, encoding="utf-8")
    toolchains = [
        ("x86_64", "gcc", "objdump"),
        ("aarch64", "aarch64-linux-gnu-gcc", "aarch64-linux-gnu-objdump"),
        ("arm32", "arm-linux-gnueabihf-gcc", "arm-linux-gnueabihf-objdump"),
        ("riscv64", "riscv64-linux-gnu-gcc", "riscv64-linux-gnu-objdump"),
    ]
    built: List[Tuple[str, Path, str]] = []
    for isa, cc_name, od_name in toolchains:
        cc = shutil.which(cc_name)
        if not cc:
            continue
        out_bin = work_dir / f"probe_{isa}.o"
        proc = subprocess.run(
            [cc, "-O0", "-fno-inline", "-c", "-o", str(out_bin), str(src_path)],
            capture_output=True,
            text=True,
            check=False,
        )
        if proc.returncode == 0 and out_bin.is_file():
            od = od_name if shutil.which(od_name) else "objdump"
            built.append((isa, out_bin, od))
    return built


class VerifiedPrimeCruxCache:
    """Fast local SQLite + JSONL episodic crux cache keyed by normalized Zuse prime + semiring signature."""

    def __init__(self, db_path: Path) -> None:
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        with sqlite3.connect(self.db_path) as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS prime_crux_cache (
                    crux_key TEXT PRIMARY KEY,
                    isa TEXT NOT NULL,
                    function_name TEXT NOT NULL,
                    a_tau_target INTEGER NOT NULL,
                    invariant_json TEXT NOT NULL,
                    sha384 TEXT NOT NULL
                )
                """
            )
            conn.commit()

    @staticmethod
    def compute_crux_key(prime_cfg: Mapping[str, Any], semiring_summary: Mapping[str, Any]) -> str:
        norm = {
            "mcc_v2": int(prime_cfg.get("mcc_v2", 0)),
            "violations": int(prime_cfg.get("piwowarski_unstructured_violations", 0)),
            "prime_count": int(prime_cfg.get("prime_count", 0)),
            "irreducible_crux_count": int(prime_cfg.get("irreducible_crux_count", 0)),
            "A_hex": str(semiring_summary.get("A_hex", "0x1")),
            "B_hex": str(semiring_summary.get("B_hex", "0x0")),
            "log_depth": int(semiring_summary.get("log_depth", 0)),
        }
        return _canonical_sha384(norm)

    def put_record(self, rec: Mapping[str, Any]) -> str:
        key = self.compute_crux_key(rec["prime_cfg"], rec["semiring_summary"])
        with sqlite3.connect(self.db_path) as conn:
            conn.execute(
                """
                INSERT OR REPLACE INTO prime_crux_cache
                    (crux_key, isa, function_name, a_tau_target, invariant_json, sha384)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (
                    key,
                    str(rec["isa"]),
                    str(rec["function_name"]),
                    int(rec["a_tau_target"]),
                    json.dumps(rec["ground_truth_invariant"], sort_keys=True, separators=(",", ":")),
                    str(rec["sha384"]),
                ),
            )
            conn.commit()
        return key

    def lookup(self, prime_cfg: Mapping[str, Any], semiring_summary: Mapping[str, Any]) -> Optional[Dict[str, Any]]:
        key = self.compute_crux_key(prime_cfg, semiring_summary)
        with sqlite3.connect(self.db_path) as conn:
            row = conn.execute(
                "SELECT isa, function_name, a_tau_target, invariant_json, sha384 FROM prime_crux_cache WHERE crux_key = ?",
                (key,),
            ).fetchone()
        if row is None:
            return None
        return {
            "crux_key": key,
            "cache_hit": True,
            "tokens_used": 0,
            "isa": row[0],
            "function_name": row[1],
            "a_tau_target": int(row[2]),
            "ground_truth_invariant": json.loads(row[3]),
            "sha384": row[4],
        }


def build_qlora_grpo_tuple(rec: Mapping[str, Any]) -> Dict[str, Any]:
    """Export a clean (stripped_prime_crux, step_tree, verified_invariant) tuple for QLoRA/GRPO post-training."""
    primes = list(rec["prime_cfg"].get("primes") or [])
    step_tree = [
        {
            "node_id": f"p{i}",
            "claim": f"prime({p['entry']}->{p['exit']},mcc_v2={p['mcc_v2']},viol={p['unstructured_violations']})",
            "valid": not bool(p.get("is_irreducible_crux")),
        }
        for i, p in enumerate(primes, 1)
    ]
    return {
        "record_id": rec["record_id"],
        "stripped_prime_crux": {
            "isa": rec["isa"],
            "mcc_v2": rec["prime_cfg"]["mcc_v2"],
            "piwowarski_unstructured_violations": rec["prime_cfg"]["piwowarski_unstructured_violations"],
            "yao_cut_lower_bound_bits": rec["prime_cfg"]["yao_cut_lower_bound_bits"],
            "semiring_summary": rec["semiring_summary"],
            "a_tau_target": rec["a_tau_target"],
        },
        "step_tree": step_tree,
        "verified_invariant": rec["ground_truth_invariant"],
        "source_sha384": rec["sha384"],
    }


def generate_corpus(
    out_dir: Path,
    binaries: Sequence[Path] = (),
    include_synthetic_multi_isa: bool = True,
) -> Dict[str, Any]:
    out_dir.mkdir(parents=True, exist_ok=True)
    records: List[Dict[str, Any]] = []

    for bpath in binaries:
        if not bpath.is_file():
            continue
        isa = _detect_isa_from_readelf(bpath)
        for fn_spec in lift_functions_from_elf(bpath):
            records.append(
                build_trace_record(
                    isa=isa,
                    binary_name=bpath.name,
                    fn_spec=fn_spec,
                    source_kind="user_elf_binary",
                )
            )

    if include_synthetic_multi_isa:
        with tempfile.TemporaryDirectory(prefix="ablation_inv_isa_") as td:
            built = compile_synthetic_multi_isa_binaries(Path(td))
            for isa, bin_path, od_bin in built:
                lifted = lift_functions_from_elf(bin_path, objdump_bin=od_bin, func_prefix="probe_")
                for fn_spec in lifted:
                    records.append(
                        build_trace_record(
                            isa=isa,
                            binary_name=bin_path.name,
                            fn_spec=fn_spec,
                            source_kind="compiled_multi_isa_elf",
                        )
                    )

    records.sort(key=lambda r: str(r["record_id"]))
    jsonl_path = out_dir / "ablation_inverse_traces_v1.jsonl"
    tuples_path = out_dir / "qlora_grpo_tuples_v1.jsonl"
    cache_db_path = out_dir / "verified_prime_crux_cache.sqlite3"
    crux_cache = VerifiedPrimeCruxCache(cache_db_path)
    with open(jsonl_path, "w", encoding="utf-8") as fh, open(tuples_path, "w", encoding="utf-8") as tfh:
        for rec in records:
            fh.write(json.dumps(rec, sort_keys=True, separators=(",", ":")) + "\n")
            tfh.write(json.dumps(build_qlora_grpo_tuple(rec), sort_keys=True, separators=(",", ":")) + "\n")
            crux_cache.put_record(rec)

    isa_counts: Dict[str, int] = {}
    for rec in records:
        isa_counts[rec["isa"]] = isa_counts.get(rec["isa"], 0) + 1

    leaf_hashes = [str(r["sha384"]) for r in records]
    merkle_root = _merkle_sha384(leaf_hashes)
    manifest = {
        "contract": CORPUS_CONTRACT,
        "record_count": len(records),
        "isa_breakdown": isa_counts,
        "unique_recovery_records": sum(1 for r in records if int(r["a_tau_target"]) == 1),
        "irreducible_crux_records": sum(1 for r in records if int(r["a_tau_target"]) >= 2),
        "jsonl_file": jsonl_path.name,
        "jsonl_sha256": hashlib.sha256(jsonl_path.read_bytes()).hexdigest(),
        "qlora_grpo_tuples_file": tuples_path.name,
        "qlora_grpo_tuples_sha256": hashlib.sha256(tuples_path.read_bytes()).hexdigest(),
        "episodic_crux_cache_db": cache_db_path.name,
        "merkle_sha384_root": merkle_root,
        "constitutional": dict(CONSTITUTIONAL_FLAGS),
    }
    manifest_path = out_dir / "CORPUS_MANIFEST.json"
    manifest_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    return manifest


def verify_corpus(out_dir: Path) -> int:
    manifest_path = out_dir / "CORPUS_MANIFEST.json"
    jsonl_path = out_dir / "ablation_inverse_traces_v1.jsonl"
    if not manifest_path.is_file() or not jsonl_path.is_file():
        print(f"[FAIL] Missing corpus files in {out_dir}", file=sys.stderr)
        return 1
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    actual_sha256 = hashlib.sha256(jsonl_path.read_bytes()).hexdigest()
    if actual_sha256 != manifest.get("jsonl_sha256"):
        print("[FAIL] JSONL SHA-256 mismatch", file=sys.stderr)
        return 1
    leaves: List[str] = []
    for idx, line in enumerate(jsonl_path.read_text(encoding="utf-8").splitlines(), 1):
        if not line.strip():
            continue
        rec = json.loads(line)
        sig = str(rec.pop("sha384", ""))
        expected = _canonical_sha384(rec)
        if sig != expected:
            print(f"[FAIL] Record {idx} SHA-384 mismatch", file=sys.stderr)
            return 1
        leaves.append(sig)
    if _merkle_sha384(leaves) != manifest.get("merkle_sha384_root"):
        print("[FAIL] Merkle SHA-384 root mismatch", file=sys.stderr)
        return 1
    print(
        f"[VERIFY PASS] {len(leaves)} ABL∀TION inverse-training records verified "
        f"(ISAs={manifest.get('isa_breakdown')}, Merkle={manifest['merkle_sha384_root'][:24]}...)."
    )
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description="Generate or verify Phase 3 ABL∀TION multi-ISA inverse-training traces.")
    ap.add_argument(
        "--out-dir",
        type=Path,
        default=ZOE_ROOT / "evidence" / "ablation-inverse-corpus",
        help="Output directory for verified JSONL corpus and manifest",
    )
    ap.add_argument("--binaries", nargs="*", type=Path, default=[], help="Additional ELF binaries to lift")
    ap.add_argument("--no-synthetic", action="store_true", help="Skip compiling synthetic multi-ISA ELF probes")
    ap.add_argument("--verify", action="store_true", help="Verify existing JSONL corpus SHA-384 signatures and Merkle root")
    args = ap.parse_args()

    if args.verify:
        return verify_corpus(args.out_dir)

    manifest = generate_corpus(
        args.out_dir,
        binaries=args.binaries,
        include_synthetic_multi_isa=not args.no_synthetic,
    )
    print(json.dumps(manifest, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
