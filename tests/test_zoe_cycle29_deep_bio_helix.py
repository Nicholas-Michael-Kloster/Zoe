"""Unit tests for Zoe Cycle 29: SymPy B53-B57, Multi-Layer Waddington Bio-Helix, C99 Bridge & Coding Hive."""
from __future__ import annotations

import sys
from pathlib import Path

import torch

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from proofs.verify_zoe_cycle29_deep_bio_helix import run_all as prove_b53_b57
from zoe_cli.bio_helix_heavy_code_hive import (
    CONSTITUTIONAL as HIVE_CONST,
    _extract_python_code,
    _probe_key,
    exact_mcnemar_two_sided,
    run_sandbox_detailed,
)
from zoe_cli.bio_helix_multilayer import (
    CONSTITUTIONAL as ML_CONST,
    MultiLayerMatchedLoRAStack,
    MultiLayerWaddingtonBioHelixStack,
    NonExpansiveWaddingtonLayer,
    run_c99_deep_parity_and_speedup,
)


def test_cycle29_sympy_b53_to_b57_proved():
    res = prove_b53_b57()
    assert res["all_proved"] is True
    assert res["passed"] == 5
    assert res["total"] == 5
    assert res["theorem_range"] == "B53-B57"
    assert res["counterexamples_proved"] == ["F20b", "F21", "F22"]
    for flag, val in (
        ("advisory_only", True),
        ("clinical_action_authorized", False),
        ("cure_claim", False),
        ("wet_lab_validation_required", True),
        ("sentience_claimed", False),
        ("zoe_clone_claimed", False),
        ("l5_agi_qualified", False),
    ):
        assert res["constitutional"][flag] is val
        assert ML_CONST[flag] is val
        assert HIVE_CONST[flag] is val


def test_b53_non_expansive_depth_stability_zero_init_and_nonvanishing_grad():
    torch.manual_seed(29)
    stack = MultiLayerWaddingtonBioHelixStack(64, num_layers=4, num_helpers=4, exon_dropout_p=0.25)
    stack.eval()
    x = torch.randn(12, 64)
    # Step 0 exact 0.0 drift via Cayley A=0 initialization (Theorem B53(b))
    y0, tel0 = stack(x, return_telemetry=True)
    assert float((y0 - x).abs().max().item()) == 0.0
    assert tel0["max_layer_norm_ratio"] <= 1.0001

    # Verify step-0 gradient is strictly non-vanishing (proves ReLU(0) trap is closed!)
    stack.train()
    target = torch.randn_like(x)
    y_tr, tel_tr = stack(x, return_telemetry=True)
    loss = (y_tr - target).pow(2).mean()
    loss.backward()
    stage_grad_norm = sum(
        float(p.grad.pow(2).sum().item())
        for layer in stack.layers
        for helper in layer.core.helpers
        for p in helper.stage_params
        if p.grad is not None
    )
    assert stage_grad_norm > 1e-4, f"Cayley zero-init gradient vanished: {stage_grad_norm}"

    # Active non-zero Cayley rotations across all 4 layers strictly obey Theorem B53 ||h_out|| / ||h_in|| <= 1.0
    stack.eval()
    with torch.no_grad():
        for layer in stack.layers:
            layer.core.gamma.data.fill_(1.2)
            for helper in layer.core.helpers:
                for p in helper.stage_params:
                    p.data.normal_(0.0, 0.30)
    y1, tel1 = stack(x, return_telemetry=True)
    assert float((y1 - x).abs().max().item()) > 1e-2
    assert tel1["max_layer_norm_ratio"] <= 1.0001
    assert float((y1.norm(dim=-1) / x.norm(dim=-1)).max().item()) <= 1.0001

    # Single-exon knockout (Q4 -> Q3) remains finite & non-expansive
    yk = stack(x, knockout_idx=0)
    assert torch.isfinite(yk).all()
    assert float((yk.norm(dim=-1) / x.norm(dim=-1)).max().item()) <= 1.0001


def test_b54_waddington_exon_dropout_runs_in_train_mode():
    torch.manual_seed(29)
    layer = NonExpansiveWaddingtonLayer(64, num_helpers=4, exon_dropout_p=0.25, init_scale=0.15)
    layer.train()
    x = torch.randn(8, 64)
    y, tel = layer(x, return_telemetry=True)
    loss = y.pow(2).mean() + 0.1 * tel["diversity_loss"]
    loss.backward()
    assert layer.core.gamma.grad is not None
    assert torch.isfinite(layer.core.gamma.grad).all()

    lora = MultiLayerMatchedLoRAStack(64, num_layers=4, rank_per_layer=4)
    yl, max_r = lora(x)
    assert yl.shape == x.shape and max_r > 0.0


def test_b57_pytorch_to_c99_avx512_and_scalar_parity(tmp_path: Path):
    """End-to-end Theorem B57 proof: compile PyTorch 4-layer stack to .zbh29 & verify C99 AVX-512 vs scalar parity."""
    torch.manual_seed(29)
    stack = MultiLayerWaddingtonBioHelixStack(64, num_layers=4, num_helpers=4, exon_dropout_p=0.25, init_scale=0.25)
    with torch.no_grad():
        stack.tap_mix.data.copy_(torch.tensor([0.3, -0.2, 0.4]))
    x = torch.randn(8, 64)
    taps = [torch.randn(8, 64) for _ in range(3)]
    res = run_c99_deep_parity_and_speedup(
        stack,
        x,
        taps,
        pack_path=tmp_path / "test_l4_d64.zbh29",
        bench_iters=20,
    )
    assert res["ok"] is True
    assert res["avx512_vs_scalar_crc32c_exact_match"] is True
    assert res["c99_avx512"]["max_abs_err"] < 1e-5
    assert res["c99_avx512"]["rel_l2_err"] < 1e-5
    assert res["c99_avx512"]["ko0_max_abs_err"] < 1e-5
    assert res["c99_avx512"]["tamper_rejected_ok"] is True
    assert res["c99_avx512"]["b53_non_expansive_ok"] is True


def test_b57_llm_scale_packs_parity_and_rel_l2_tolerance():
    """SPEC §3.1: Verify LLM-scale .zbh29 packs obey max_abs_err < 1e-4 & rel_l2_err < 1e-5 + ISA CRC parity."""
    import json
    import subprocess
    import pytest

    cache_dir = Path.home() / ".cache" / "zoe_edge"
    avx_bin = cache_dir / "zoe_bio_helix_deep"
    sca_bin = cache_dir / "zoe_bio_helix_deep_scalar"
    if not (avx_bin.is_file() and sca_bin.is_file()):
        pytest.skip("zoe_bio_helix_deep binaries not built yet")

    packs = [
        p
        for p in (
            cache_dir / "cycle29_qwen05b_l4_waddington.zbh29",
            cache_dir / "cycle29_qwen15b_coder_l4_waddington.zbh29",
        )
        if p.is_file()
    ]
    if not packs:
        pytest.skip("No on-disk LLM-scale .zbh29 packs present")

    for pack in packs:
        p_avx = subprocess.run(
            [str(avx_bin), "--pack", str(pack), "--iters", "5"],
            capture_output=True,
            text=True,
            timeout=60,
            check=False,
        )
        p_sca = subprocess.run(
            [str(sca_bin), "--pack", str(pack), "--iters", "5"],
            capture_output=True,
            text=True,
            timeout=60,
            check=False,
        )
        assert p_avx.returncode == 0, p_avx.stderr
        assert p_sca.returncode == 0, p_sca.stderr
        avx_res = json.loads(p_avx.stdout.strip())
        sca_res = json.loads(p_sca.stdout.strip())

        assert avx_res["ok"] is True
        assert sca_res["ok"] is True
        assert avx_res["output_crc32c"] == sca_res["output_crc32c"]
        assert avx_res["ko0_crc32c"] == sca_res["ko0_crc32c"]
        assert avx_res["max_abs_err"] < 1e-4
        assert sca_res["max_abs_err"] < 1e-4
        assert avx_res["rel_l2_err"] < 1e-5
        assert sca_res["rel_l2_err"] < 1e-5
        assert avx_res["ko0_max_abs_err"] < 1e-4
        assert avx_res["b53_non_expansive_ok"] is True
        assert avx_res["tamper_rejected_ok"] is True


def test_b55_b56_sandbox_diagnostics_and_probe_keys():
    code_ok = "```python\ndef add_pair(a, b):\n    return a + b\n```"
    extracted = _extract_python_code(code_ok)
    assert "def add_pair" in extracted
    sb_ok = run_sandbox_detailed(extracted, "add_pair", [{"args": [2, 3], "expected": 5}])
    assert sb_ok["all_passed"] is True
    assert sb_ok["passed"] == 1
    assert _probe_key(sb_ok["outputs"][0]) == "5"

    code_bug = "def add_pair(a, b):\n    return a - b"
    sb_bad = run_sandbox_detailed(code_bug, "add_pair", [{"args": [2, 3], "expected": 5}])
    assert sb_bad["all_passed"] is False
    assert "expected=5" in sb_bad["feedback"] and "got=-1" in sb_bad["feedback"]

    code_inf = "def add_pair(a, b):\n    while True:\n        pass"
    sb_to = run_sandbox_detailed(code_inf, "add_pair", [{"args": [1, 1], "expected": 2}], timeout_s=0.4)
    assert sb_to["all_passed"] is False
    assert "Timeout" in sb_to["feedback"]
    assert exact_mcnemar_two_sided(6, 0) < 0.04


def test_cycle29_cli_desktop_and_unified_b37_to_b57_wiring():
    import json
    import subprocess
    from desktop import zoe_desktop
    from proofs.verify_zoe_helix_suite_b37_b57 import run_all as prove_b37_b57

    suite = prove_b37_b57()
    assert suite["all_proved"] is True
    assert suite["passed"] == 21
    assert suite["total"] == 21
    assert suite["counterexamples_proved"] == ["F19", "F20", "F20b", "F21", "F22"]

    code, st = zoe_desktop.handle_zoe_deep_bio_helix_status(repo_root=ROOT)
    assert code == 200 and st["ok"] is True and st["avx512_binary_ready"] is True

    code2, run_res = zoe_desktop.handle_zoe_deep_bio_helix_run({"iters": 5, "verify_parity": True}, repo_root=ROOT)
    assert code2 == 200 and run_res["ok"] is True and run_res["crc_bit_exact"] is True

    proc = subprocess.run(
        [sys.executable, "-m", "zoe_cli.cli", "bio-helix", "--deep", "--status", "--json"],
        capture_output=True,
        text=True,
        timeout=30,
        check=False,
    )
    assert proc.returncode == 0, proc.stderr
    cli_st = json.loads(proc.stdout)
    assert cli_st["ok"] is True and cli_st["avx512_binary_ready"] is True
