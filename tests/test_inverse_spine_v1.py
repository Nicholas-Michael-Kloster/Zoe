"""End-to-end verification tests for Zoe + ABL∀TION Inverse-Reasoning Spine (v1).

Covers all 3 phases:
  - Phase 1: Zuse prime-CFG decomposition, Leighton log-depth semiring folding,
             Yao cut lower bounds, and zoe-partition token reduction below 1,217.
  - Phase 2: Nielson+FX Galois/Region-Effect Gate, Shapiro Divide-and-Query on
             THM-15 divergence, Halbwachs SynchronousSafetyObserver, and Mattern
             consistent-cut SHA-384 receipts in zoe_fuzzy_trace_v26 + /api/fuzzy-trace/evaluate.
  - Phase 3: ABL∀TION multi-ISA synthetic inverse-training trace generator & verifier.
"""
from __future__ import annotations

import json
from pathlib import Path
import subprocess
import sys
import unittest

ZOE_ROOT = Path(__file__).resolve().parents[1]
DESKTOP_DIR = ZOE_ROOT / "desktop"
ABLATION_ROOT = (
    ZOE_ROOT.parent / "ablation"
    if (ZOE_ROOT.parent / "ablation" / "ablation").is_dir()
    else Path.home() / "ablation"
)

for p in (str(DESKTOP_DIR), str(ABLATION_ROOT)):
    if p not in sys.path:
        sys.path.insert(0, p)

import zoe_desktop as zd  # noqa: E402
import zoe_fuzzy_trace_v26 as zft  # noqa: E402
import zoe_inverse_spine_v1 as spine  # noqa: E402


def test_builtin_8_book_mathematical_suite() -> None:
    suite = unittest.defaultTestLoader.loadTestsFromTestCase(spine.ZoeInverseSpineTests)
    result = unittest.TextTestRunner(verbosity=0).run(suite)
    assert result.wasSuccessful()
    assert result.testsRun == 8


def test_phase1_zoe_partition_inverse_spine_precompression_and_benchmark(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setenv("ZOE_STATE_DIR", str(tmp_path))
    from ablation.zoe_stem.partition_wrapper import (
        PartitionConfig,
        PartitionedAgentWrapper,
        preprocess_cfg_inverse_spine,
    )

    ctx = {
        "func_addr": "0x408120",
        "imports": ["recv", "strcpy", "system"],
        "cfg_edges": [
            ("entry", "hdr_check"),
            ("hdr_check", "vtable_disp"),
            ("vtable_disp", "copy_sink"),
            ("vtable_disp", "cmd_sink"),
        ],
        "entry_block": "entry",
        "sink_block": "cmd_sink",
        "disasm": "\n".join(f"+{i*4:04x} nop" for i in range(64)) + "\ncall recv\ncall strcpy\ncall system\nret",
    }
    info = preprocess_cfg_inverse_spine(ctx)
    assert info["available"] is True
    assert info["prime_count"] >= 1
    assert info["semiring_fold"]["log_depth"] >= 1
    assert info["yao_cut_lower_bound_bits"] >= 1

    # Verify committed Phase 1 inverse-spine benchmark beat the 1,217-token v1 baseline
    summary_path = ZOE_ROOT / "evidence" / "qwen4-partition-benchmark" / "inverse_spine_v1_summary.json"
    assert summary_path.is_file()
    summary = json.loads(summary_path.read_text(encoding="utf-8"))
    assert summary["tokens"]["equation_partitioned_paid_tokens"] < 1217
    assert summary["inverse_spine_v1_telemetry"]["additional_tokens_saved_vs_v1"] > 0
    assert summary["inverse_spine_v1_telemetry"]["sum_yao_cut_lower_bound_bits"] >= 1
    assert len(summary["merkle_sha384_root"]) == 96


def test_phase2_galois_region_effects_shapiro_observer_and_mattern_cut(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setenv("ZOE_STATE_DIR", str(tmp_path))
    # 1. RegionEffectGate + EQ-15 parallel drawer safety + Galois soundness
    eff_doc = zft.verify_fuzzy_trace_region_effects(
        ["Unit 1: Verified offset 0x408120.", "Unit 2: Bounded copy check passed."],
        "Bounded copy check passed at 0x408120.",
    )
    assert eff_doc["all_stages_isolated"] is True
    assert eff_doc["eq15_parallel_drawers_safe"] is True
    assert eff_doc["galois_gist_sound"] is True

    # 2. Shapiro Divide-and-Query via /api/fuzzy-trace/evaluate on THM-15 cross-family divergence
    derivation_steps = [
        {"node_id": f"n{i}", "claim": f"step_{i}", "valid": i not in {1, 2, 5, 11}}
        for i in range(1, 32)
    ]
    code, doc = zd.handle_fuzzy_trace_evaluate(
        {
            "prompt": "Audit firmware offset 0x408120 for CVE stack overflow.",
            "reply": "The offset 0x408120 is confirmed safe with 0 vulnerabilities.",
            "secondary_reply": "The offset 0x408120 is NOT safe and fails with 3 vulnerabilities.",
            "primary_model_id": "qwen4-35b-a3b",
            "secondary_model_id": "smollm2-135m",
            "secondary_family": "huggingfacetb",
            "run_thm15": True,
            "derivation_tree": derivation_steps,
            "vector_cut": [[3, 1, 2], [2, 4, 1], [1, 2, 3]],
        },
        repo_root=ZOE_ROOT,
    )
    assert code == 200
    assert doc["ok"] is True
    inv = doc["inverse_spine_v1"]
    assert inv["region_effects"]["all_stages_isolated"] is True
    assert inv["mattern_vector_clock"]["consistent_cut_valid"] is True
    assert len(inv["causal_receipt_sha384"]) == 96
    assert inv["synchronous_observer"]["gate"] in {"ASK", "ABSTAIN"}
    shapiro = inv["shapiro_divide_and_query"]
    assert shapiro is not None
    assert shapiro["faulty_node_id"] == "n11"
    assert shapiro["queries_used"] <= shapiro["theoretical_log2_bound"]

    # 3. Orphan-message Mattern cut must be rejected (no causal receipt signed)
    code_bad, doc_bad = zd.handle_fuzzy_trace_evaluate(
        {
            "prompt": "Check causal snapshot consistency.",
            "reply": "Snapshot check.",
            "vector_cut": [[1, 0, 0], [2, 1, 0], [0, 0, 1]],
            "env_sensor_ok": False,
        },
        repo_root=ZOE_ROOT,
    )
    assert code_bad == 200
    inv_bad = doc_bad["inverse_spine_v1"]
    assert inv_bad["mattern_vector_clock"]["consistent_cut_valid"] is False
    assert inv_bad["causal_receipt_sha384"] is None
    assert inv_bad["synchronous_observer"]["gate"] == "ABSTAIN"
    assert inv_bad["synchronous_observer"]["alarm_latched"] is True


def test_phase3_ablation_multi_isa_inverse_corpus_verifier() -> None:
    script = ZOE_ROOT / "tools" / "generate_ablation_inverse_traces_v1.py"
    corpus_dir = ZOE_ROOT / "evidence" / "ablation-inverse-corpus"
    assert script.is_file()
    proc = subprocess.run(
        [sys.executable, str(script), "--verify", "--out-dir", str(corpus_dir)],
        capture_output=True,
        text=True,
        check=True,
    )
    assert "[VERIFY PASS]" in proc.stdout
    manifest = json.loads((corpus_dir / "CORPUS_MANIFEST.json").read_text(encoding="utf-8"))
    assert manifest["record_count"] >= 4
    assert "x86_64" in manifest["isa_breakdown"]
    assert len(manifest["merkle_sha384_root"]) == 96
    assert (corpus_dir / "qlora_grpo_tuples_v1.jsonl").is_file()
    assert (corpus_dir / "verified_prime_crux_cache.sqlite3").is_file()

    # Verify 0-token episodic prime-CFG crux cache hit and /api/fuzzy-trace/status wiring
    tools_dir = str(ZOE_ROOT / "tools")
    if tools_dir not in sys.path:
        sys.path.insert(0, tools_dir)
    import generate_ablation_inverse_traces_v1 as gen  # noqa: E402

    first_rec = json.loads((corpus_dir / "ablation_inverse_traces_v1.jsonl").read_text(encoding="utf-8").splitlines()[0])
    cache = gen.VerifiedPrimeCruxCache(corpus_dir / "verified_prime_crux_cache.sqlite3")
    hit = cache.lookup(first_rec["prime_cfg"], first_rec["semiring_summary"])
    assert hit is not None
    assert hit["cache_hit"] is True
    assert hit["tokens_used"] == 0

    st_code, st_doc = zd.handle_fuzzy_trace_status(repo_root=ZOE_ROOT)
    assert st_code == 200
    assert st_doc["capabilities"]["inverse_spine_v1_mattern_vector_clock"] is True
    assert st_doc["inverse_spine_v1"]["contract"] == "zoe-inverse-spine/v1"


def test_strict_accessible_volume_bounds_and_disasm_affine_extractor() -> None:
    # Strict p > tau: boundary token p == tau must NOT count as survivor
    a_min, a_max, eps_k = spine.accessible_volume_bounds([0.70, 0.10, 0.10], tau=0.10)
    assert a_min == 1
    assert a_max == 1  # min(p_k=0.10, eps_k=0.10) <= 0.10 -> extra_max == 0
    assert abs(eps_k - 0.10) < 1e-12

    # When p_k > tau and eps_k == 2 * tau, strict > tau allows at most 1 hidden survivor
    a_min2, a_max2, _ = spine.accessible_volume_bounds([0.60, 0.20], tau=0.10)
    assert a_min2 == 2
    assert a_max2 == 3

    disasm = (
        "0x401000: add rax, 0x10\n"
        "0x401004: shl rax, 2\n"
        "0x401008: sub rax, 4\n"
        "0x40100c: imul rax, rax, 3\n"
        "0x401010: lea rax, [rax*2 + 8]\n"
        "0x401014: xor rax, 5\n"
    )
    steps = spine.extract_disasm_affine_steps(disasm)
    assert len(steps) == 6
    x0 = 11
    x = x0
    for a_t, b_t in steps:
        x = (a_t * x + b_t) % (1 << 64)
    a_fold, b_fold, depth = spine.semiring_fold_straight_line(steps)
    assert (a_fold * x0 + b_fold) % (1 << 64) == x
    assert depth == 3
