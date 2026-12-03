"""
Gate 2 Empirical Challenger Regression Suite for Zoe Guided Vision Engine.

Covers boundary inputs, NaN/Inf/zero-norm sanitization, constant-tensor INT8
quantization error bounds, masked-out NaN isolation, unusual dynamic ONNX shapes,
4D vs 3D VisualPatchProjector equivalence, all-masked MasterMultimodalSystem
sequences, and multi-thread concurrency stress.

Constitutional Guardrails:
  advisory_only=True, clinical_action_authorized=False, cure_claim=False,
  wet_lab_validation_required=True, sentience_claimed=False,
  zoe_clone_claimed=False, l5_agi_qualified=False.
"""

from __future__ import annotations

import os
import threading
import warnings

import numpy as np
import onnxruntime as ort
import pytest
import torch

from zoe_multimodal_engine import (
    CANONICAL_SISTERS,
    DualSoftmaxModalityGate,
    DynamicBatchScheduler,
    GuidedVisionOrchestrator,
    KVManager,
    LoRALinear,
    MasterMultimodalSystem,
    RMSNorm,
    TemporalHazardTracker,
    ThreadSafeRingBuffer,
    affine_quantize_dequantize_ste,
    compute_giou,
    export_guided_vision_onnx,
)


def test_challenger_onnx_dynamic_unusual_square_grids(tmp_path):
    torch.manual_seed(101)
    dim = 32
    student = MasterMultimodalSystem(vocab_size=64, embed_dim=dim, num_heads=4, num_layers=2).eval()
    orch = GuidedVisionOrchestrator(embed_dim=dim).eval()
    audio_sample = torch.randn(1, 4, 80)
    visual_sample = torch.randn(1, 16, dim)

    onnx_path = os.path.join(str(tmp_path), "gv_challenger.onnx")
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        export_guided_vision_onnx(student, orch, onnx_path, audio_sample, visual_sample)
    tracer_warnings = [w for w in caught if issubclass(w.category, torch.jit.TracerWarning)]
    assert len(tracer_warnings) == 0

    sess = ort.InferenceSession(onnx_path, providers=["CPUExecutionProvider"])
    for shape in [(1, 1, 1), (3, 11, 25), (2, 8, 36), (1, 1, 4), (2, 5, 49)]:
        b, a_seq, v_seq = shape
        ta = torch.randn(b, a_seq, 80)
        tv = torch.randn(b, v_seq, dim)
        ort_outs = sess.run(None, {"audio_frames": ta.numpy(), "visual_tokens": tv.numpy()})
        with torch.no_grad():
            pt_out = student(ta, tv)
            pt_box = orch.bbox_head(pt_out["hidden_states"])
        max_err = max(
            float(np.max(np.abs(ort_outs[0] - pt_out["logits"].numpy()))),
            float(np.max(np.abs(ort_outs[1] - pt_out["safety_probs"].numpy()))),
            float(np.max(np.abs(ort_outs[2] - pt_out["modality_gates"].numpy()))),
            float(np.max(np.abs(ort_outs[3] - pt_box.numpy()))),
        )
        assert max_err <= 1.5e-6, f"ONNX parity {max_err} > 1.5e-6 for shape {shape}"


def test_challenger_visual_patch_projector_4d_vs_3d_equivalence():
    torch.manual_seed(102)
    sys_m = MasterMultimodalSystem(
        vocab_size=64, embed_dim=32, num_heads=4, num_layers=2, visual_patch_dim=48, patch_size=4
    ).eval()
    aud = torch.randn(2, 5, 80)

    img_sq = torch.randn(2, 3, 12, 12)
    patches_sq, hw_sq = sys_m.visual_projector.patchify(img_sq)
    with torch.no_grad():
        out_4d = sys_m(aud, img_sq)
        out_3d = sys_m(aud, patches_sq, grid_hw=hw_sq)
    assert torch.allclose(out_4d["logits"], out_3d["logits"], atol=1e-6)

    img_rect = torch.randn(2, 3, 8, 12)
    patches_rect, hw_rect = sys_m.visual_projector.patchify(img_rect)
    with torch.no_grad():
        out_r4 = sys_m(aud, img_rect)
        out_r3 = sys_m(aud, patches_rect, grid_hw=hw_rect)
    assert hw_rect == (2, 3)
    assert torch.allclose(out_r4["logits"], out_r3["logits"], atol=1e-6)


def test_challenger_masked_master_system_all_masked_and_mixed_batch():
    torch.manual_seed(103)
    sys_m = MasterMultimodalSystem(
        vocab_size=64, embed_dim=32, num_heads=4, num_layers=2, visual_patch_dim=24, patch_size=2
    ).eval()
    aud = torch.randn(2, 5, 80)
    vis = torch.randn(2, 9, 24)

    all_false_aud = torch.zeros(2, 5, dtype=torch.bool)
    all_false_tot = torch.zeros(2, 14, dtype=torch.bool)
    mixed_mask = torch.zeros(2, 14, dtype=torch.bool)
    mixed_mask[1, :10] = True

    with torch.no_grad():
        out_aud = sys_m(aud, vis, attention_mask=all_false_aud)
        out_tot = sys_m(aud, vis, attention_mask=all_false_tot)
        out_mix = sys_m(aud, vis, attention_mask=mixed_mask)

    assert torch.isfinite(out_aud["logits"]).all()
    assert torch.isfinite(out_tot["logits"]).all()
    assert torch.isfinite(out_mix["logits"]).all()
    assert out_aud["last_valid_indices"].tolist() == [8, 8]
    assert out_tot["last_valid_indices"].tolist() == [0, 0]
    assert out_mix["last_valid_indices"].tolist() == [0, 9]


def test_challenger_concurrency_stress_all_shared_containers():
    torch.manual_seed(104)
    model = MasterMultimodalSystem(vocab_size=64, embed_dim=32, num_heads=4, num_layers=2).eval()
    for idx, sister in enumerate(CANONICAL_SISTERS):
        deltas = {
            name: (
                torch.full_like(mod.lora_A, 0.01 * (idx + 1)),
                torch.full_like(mod.lora_B, 0.01 * (idx + 1)),
            )
            for name, mod in model.named_modules()
            if isinstance(mod, LoRALinear)
        }
        model.sister_bank.set_sister_adapter_weights(sister, deltas)

    kvs = model.create_kv_managers(max_cache_len=24)
    rb = ThreadSafeRingBuffer(capacity=8)
    sched = DynamicBatchScheduler(max_batch_size=4, target_seq_len=6)
    errors = []

    def swap_worker():
        try:
            for i in range(80):
                model.switch_sister(CANONICAL_SISTERS[i % len(CANONICAL_SISTERS)], save_current=False)
        except Exception as exc:
            errors.append(exc)

    def infer_worker():
        try:
            aud = torch.randn(1, 3, 80)
            vis = torch.randn(1, 4, 32)
            for _ in range(40):
                with torch.no_grad():
                    out = model(aud, vis)
                    assert torch.isfinite(out["logits"]).all()
        except Exception as exc:
            errors.append(exc)

    def kv_worker(wid: int):
        try:
            for i in range(60):
                ck, _ = kvs[wid % len(kvs)].update(torch.randn(1, 4, 5, 8), torch.randn(1, 4, 5, 8))
                assert ck.size(-2) <= 24
                if i % 15 == 0:
                    kvs[wid % len(kvs)].clear()
        except Exception as exc:
            errors.append(exc)

    def rb_worker(wid: int):
        try:
            for i in range(80):
                rb.push(torch.full((4, 32), float(wid * 100 + i)))
                w = rb.get_window(5)
                assert w.numel() == 0 or w.shape == (5, 4, 32)
                if i % 25 == 0:
                    rb.clear()
        except Exception as exc:
            errors.append(exc)

    def sched_worker(wid: int):
        try:
            for i in range(50):
                sched.enqueue_stream(f"s{wid}_{i}", torch.randn((i % 7) + 1, 80))
                b, _, ids = sched.create_unified_batch()
                if ids:
                    assert b.shape[0] == len(ids) and b.shape[1] == 6
        except Exception as exc:
            errors.append(exc)

    threads = [
        threading.Thread(target=swap_worker),
        threading.Thread(target=swap_worker),
        threading.Thread(target=infer_worker),
        threading.Thread(target=infer_worker),
        threading.Thread(target=kv_worker, args=(0,)),
        threading.Thread(target=kv_worker, args=(1,)),
        threading.Thread(target=rb_worker, args=(0,)),
        threading.Thread(target=rb_worker, args=(1,)),
        threading.Thread(target=sched_worker, args=(0,)),
        threading.Thread(target=sched_worker, args=(1,)),
    ]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert not errors


def test_challenger_rmsnorm_and_giou_degenerate_bounds():
    norm = RMSNorm(8, eps=1e-5)
    zeros = torch.zeros(2, 4, 8)
    yz = norm(zeros)
    assert torch.isfinite(yz).all() and yz.abs().max().item() == 0.0

    b_zero = torch.tensor([[0.5, 0.5, 0.0, 0.0]])
    b_neg = torch.tensor([[0.5, 0.5, -0.2, -0.2]])
    b_out1 = torch.tensor([[5.0, 5.0, 0.2, 0.2]])
    b_out2 = torch.tensor([[-5.0, -5.0, 0.2, 0.2]])
    assert compute_giou(b_zero, b_zero).item() == pytest.approx(0.0)
    assert compute_giou(b_neg, b_neg).item() == pytest.approx(0.0)
    assert -1.0 <= compute_giou(b_out1, b_out2).item() <= 1.0


def test_challenger_affine_quantize_constant_nonzero_tensor_error_bound():
    """
    SPEC.md Sec 5 requires: Max recon error <= range/255 + 1e-4.
    For a constant non-zero tensor (range == 0), reconstruction error must be <= 1e-4.
    """
    w = torch.full((8,), 5.0)
    dq = affine_quantize_dequantize_ste(w, bits=8)
    max_err = (w - dq).abs().max().item()
    assert max_err <= 1e-4, f"Constant non-zero INT8 recon error {max_err} violated <= 1e-4"


def test_challenger_dual_softmax_ignores_nan_in_masked_audio_positions():
    """Padded audio positions (audio_mask == False) containing NaN must not poison gates."""
    gate = DualSoftmaxModalityGate(embed_dim=8).eval()
    vis = torch.ones(2, 4, 8)
    aud = torch.full((2, 3, 8), float("nan"))
    aud[1, 0, :] = 0.5
    aud_mask = torch.zeros(2, 3, dtype=torch.bool)
    aud_mask[1, 0] = True
    fused, weights = gate(vis, aud, audio_mask=aud_mask)
    assert torch.isfinite(weights).all(), f"Masked NaN poisoned modality gates: {weights}"
    assert torch.isfinite(fused[:, :4, :]).all()


def test_challenger_temporal_hazard_tracker_sanitizes_nan_without_latching():
    tracker = TemporalHazardTracker(smoothing_factor=0.25)
    s1 = tracker(torch.tensor([float("nan"), 0.2]))
    assert torch.isfinite(s1).all(), f"NaN poisoned TemporalHazardTracker: {s1}"
    s2 = tracker(torch.tensor([0.1, 0.1]))
    assert torch.isfinite(s2).all(), f"TemporalHazardTracker latched NaN permanently: {s2}"


def test_challenger_adaptive_fps_sanitizes_nan_to_min_fps():
    """Cross-layer parity: Java/Swift clamp(NaN, 0, 1) -> 0.0 -> min_fps."""
    orch = GuidedVisionOrchestrator(embed_dim=32, min_fps=1.0, base_fps=15.0, max_fps=60.0)
    fps = orch.compute_adaptive_fps(hazard_score=float("nan"), motion_delta=0.0)
    assert fps == pytest.approx(1.0), f"Expected min_fps=1.0 on NaN hazard, got {fps}"
