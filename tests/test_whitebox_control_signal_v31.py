"""Verification suite for the Unified White-Box Output-Distribution Control Gate (v36)."""

from __future__ import annotations

import math
import random

from desktop.zoe_whitebox_control_signal import (
    WhiteBoxGateConfig,
    accessible_volume_bounds,
    brier_divergence_bounds,
    edmonds_karp_crux_slice,
    evaluate_whitebox_gate,
    extract_answer_token_distributions,
    layer_cake_functional,
    quartic_sharpness_bounds,
    reconstruct_topk_simplex,
)


def test_pigeonhole_tail_exactness_at_k16_tau_016() -> None:
    rng = random.Random(20261214)
    for _ in range(25):
        weights = [rng.paretovariate(1.3) for _ in range(256)]
        total = sum(weights)
        full_probs = sorted([w / total for w in weights], reverse=True)
        true_a_tau = sum(1 for p in full_probs if p > 0.16)

        top16_logprobs = [{"token": f"t{i}", "logprob": math.log(full_probs[i])} for i in range(16)]
        simplex = reconstruct_topk_simplex(top16_logprobs, vocab_size=151_936)
        a_min, a_max, exact = accessible_volume_bounds(simplex, tau=0.16)

        assert exact is True
        assert a_min == a_max == true_a_tau


def test_layer_cake_recovers_shannon_entropy_and_quartic_norm() -> None:
    probs = [0.62, 0.14, 0.09, 0.07, 0.05, 0.03]
    expected_h = -sum(p * math.log(p) for p in probs)
    computed_h = layer_cake_functional(probs, lambda t: 0.0 if t <= 0.0 else -t * math.log(t))
    assert abs(computed_h - expected_h) < 1e-12

    expected_q4 = sum(p ** 4 for p in probs)
    computed_q4 = layer_cake_functional(probs, lambda t: t ** 4)
    assert abs(computed_q4 - expected_q4) < 1e-12


def test_schur_convex_phi4_and_1lipschitz_brier_containment() -> None:
    rng = random.Random(314159)
    n_vocab = 2048
    for _ in range(20):
        raw = [rng.expovariate(1.0) for _ in range(n_vocab)]
        raw[0] *= 40.0
        s = sum(raw)
        full_p = sorted([x / s for x in raw], reverse=True)

        true_phi4 = sum(p ** 4 for p in full_p) ** 0.25
        true_dk = 0.5 * ((1.0 - full_p[0]) ** 2 + sum(p * p for p in full_p[1:]))

        top16 = [{"token": f"v{i}", "logprob": math.log(full_p[i])} for i in range(16)]
        simplex = reconstruct_topk_simplex(top16, vocab_size=n_vocab)
        p4_min, p4_max = quartic_sharpness_bounds(simplex)
        dk_min, dk_max, _, _ = brier_divergence_bounds(simplex)

        assert p4_min - 1e-12 <= true_phi4 <= p4_max + 1e-12
        assert dk_min - 1e-12 <= true_dk <= dk_max + 1e-12


def test_gate_commit_vs_edmonds_karp_escalation_and_think_stripping() -> None:
    sharp_steps = [
        {"token": "<think>", "top_logprobs": [{"token": "<think>", "logprob": -0.1}]},
        {"token": "hmm", "top_logprobs": [{"token": "hmm", "logprob": -0.8}]},
        {"token": "</think>", "top_logprobs": [{"token": "</think>", "logprob": -0.05}]},
        {
            "token": "SAFE",
            "top_logprobs": [
                {"token": "SAFE", "logprob": math.log(0.78)},
                {"token": "BOUNDED", "logprob": math.log(0.08)},
                {"token": "OK", "logprob": math.log(0.05)},
            ],
        },
    ]
    cleaned = extract_answer_token_distributions(sharp_steps)
    assert len(cleaned) == 1 and cleaned[0][0] == "SAFE"

    v_commit = evaluate_whitebox_gate(sharp_steps, config=WhiteBoxGateConfig())
    assert v_commit.commit_local_zero_cost is True
    assert v_commit.a_tau_min == v_commit.a_tau_max == 1

    bimodal_top = [
        {"token": "PATH_A", "logprob": math.log(0.46)},
        {"token": "PATH_B", "logprob": math.log(0.44)},
        {"token": "PATH_C", "logprob": math.log(0.05)},
    ]
    filler = "\n".join(f"+{i*4:04x} nop" for i in range(180))
    cfg_ctx = {
        "func_addr": "0x401120",
        "imports": ["recv", "strcpy", "system"],
        "cfg_edges": [("entry", "crt_init"), ("crt_init", "parse"), ("parse", "copy_sink"), ("parse", "exec_sink")],
        "entry_block": "entry",
        "sink_block": "exec_sink",
        "disasm": f"{filler}\ncall recv\ncmp eax, 0\njle .exit\ncall strcpy\ncall system\n.exit:\nret",
    }
    v_esc = evaluate_whitebox_gate(bimodal_top, config=WhiteBoxGateConfig(), context=cfg_ctx)
    assert v_esc.commit_local_zero_cost is False
    assert v_esc.crux_slice is not None
    assert v_esc.crux_slice["compression_ratio"] > 0.65


def test_desktop_main_runs_after_whitebox_route_wiring() -> None:
    from pathlib import Path

    src = Path(__file__).resolve().parent.parent / "desktop" / "zoe_desktop.py"
    text = src.read_text(encoding="utf-8")
    wire_pos = text.rindex("_v31_wire_http_handlers()")
    main_pos = text.rindex('if __name__ == "__main__":')
    assert wire_pos < main_pos, "_v31_wire_http_handlers() must execute before __main__ entry"


def test_sister_chat_attaches_whitebox_control_gate_with_top_logprobs(monkeypatch) -> None:
    from desktop import zoe_desktop as zd

    zmr = zd._load_model_router()
    assert zmr is not None
    fake_probs = {f"tok_{i}": (0.82 if i == 0 else 0.17 / 15.0) for i in range(16)}

    def _fake_invoke(*args, **kwargs):
        return zmr.AdapterResult(
            ok=True,
            model_id="qwen4-35b-a3b",
            resolved_model_id="qwen4-35b-a3b",
            model_used="Qwen/Qwen4-35B-A3B",
            provider_used="local_loopback",
            backend_type="openai_compatible_loopback",
            status="ok",
            reply="Measured top-16 logprobs lock accessible volume at tau=0.16.",
            top_logprobs=fake_probs,
            logprob_source="topk_truncated",
        )

    monkeypatch.setattr(zmr, "invoke_model_adapter", _fake_invoke)
    res = zd.handle_sister_chat(
        {
            "sister": "zoe",
            "prompt": "Confirm white-box top-16 gate wiring.",
            "model_id": "qwen4-35b-a3b",
            "adaptive_tau": True,
        }
    )
    wb = res.get("whitebox_control_gate")
    assert isinstance(wb, dict)
    assert wb["action"] == "COMMIT_LOCAL_ZERO_COST"
    assert wb["tail_exact_at_tau"] is True
    assert wb["a_tau_min"] == wb["a_tau_max"] == 1
    assert wb["phi4_min"] >= 0.60
    assert res["equations_wired"] == 17
    assert "bandpass_kkt" in res and "language_resonance" in res and "fuzzy_trace_output" in res


def test_extreme_positive_logits_no_overflow_and_exact_nonpositive_logprobs() -> None:
    # Extreme positive logits must shift safely without OverflowError
    extreme = reconstruct_topk_simplex([-1000.0, 1000.0], vocab_size=151_936, inputs_are_probs=False)
    assert extreme.probs[0] == 1.0
    assert extreme.probs[1] == 0.0
    assert extreme.p_tail == 0.0

    # Normal non-positive logprobs preserve exact exp(val) and p_tail (shift == 0.0)
    normal = reconstruct_topk_simplex([math.log(0.70), math.log(0.15)], vocab_size=100, inputs_are_probs=False)
    assert abs(normal.probs[0] - 0.70) < 1e-12
    assert abs(normal.probs[1] - 0.15) < 1e-12
    assert abs(normal.p_tail - 0.15) < 1e-12


def test_edmonds_karp_crux_slice_prunes_bb_va_intervals_and_explicit_headers() -> None:
    dead_insns = "\n".join(f"0x40108{i:x}: mov rdi, 0x{i:x}" for i in range(16))
    disasm_va = (
        "0x401000: push rbp\n"
        "0x401004: je 0x401080\n"
        "0x401010: call recv\n"
        "0x401015: jmp 0x401100\n"
        f"{dead_insns}\n"
        "0x401100: call system\n"
        "0x401105: ret\n"
    )
    crux_va = edmonds_karp_crux_slice(
        {
            "func_addr": "0x401000",
            "imports": ["recv", "system"],
            "cfg_edges": [
                ("bb_401000", "bb_401010"),
                ("bb_401000", "bb_401080"),
                ("bb_401010", "bb_401100"),
            ],
            "entry_block": "bb_401000",
            "sink_block": "bb_401100",
            "disasm": disasm_va,
        }
    )
    assert "bb_401080" in crux_va.pruned_blocks
    assert "0x401080: mov rdi" not in crux_va.compressed_disasm
    assert "0x401010: call recv" in crux_va.compressed_disasm
    assert "0x401100: call system" in crux_va.compressed_disasm
    assert crux_va.crux_slice_tokens < crux_va.raw_baseline_tokens

    disasm_hdr = (
        "entry:\npush rbp\n"
        "crt_init:\n" + "\n".join(f"mov r{i % 8}, {i}" for i in range(20)) + "\n"
        "sink:\ncall system\nret\n"
    )
    crux_hdr = edmonds_karp_crux_slice(
        {
            "func_addr": "0x402000",
            "imports": ["system"],
            "cfg_edges": [("entry", "crt_init"), ("crt_init", "sink")],
            "entry_block": "entry",
            "sink_block": "sink",
            "disasm": disasm_hdr,
        }
    )
    assert "crt_init" in crux_hdr.pruned_blocks
    assert "mov r3, 19" not in crux_hdr.compressed_disasm
    assert "call system" in crux_hdr.compressed_disasm
