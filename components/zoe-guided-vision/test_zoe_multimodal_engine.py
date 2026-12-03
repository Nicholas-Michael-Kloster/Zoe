"""
Comprehensive Verification Suite for Zoe Unified Multimodal Guided Vision Engine.
Tests every mathematical invariant, concurrency contract, 9-sister LoRA hot-swapping,
VisualPatchProjector, masked MasterMultimodalSystem, quantization diagnostics,
FGSM red-teaming, and multi-shape ONNX Runtime parity with zero TracerWarnings.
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
    CONSTITUTIONAL_INVARIANTS,
    AlignmentLossComputer,
    AxialRotaryEmbedding2D,
    BaselineMultimodalSystem,
    BoundingBoxRegressionHead,
    DualSoftmaxModalityGate,
    DynamicBatchScheduler,
    GuidedVisionOrchestrator,
    KVManager,
    LoRALinear,
    MasterMultimodalSystem,
    MultimodalCrossAttention,
    OnlineDistillationLoss,
    QuantizationAwareLinear,
    RMSNorm,
    RedTeamingSimulator,
    SafetyGuardrailEvaluator,
    SisterAdapterBank,
    SystemTelemetryCollector,
    TemporalHazardTracker,
    ThreadSafeRingBuffer,
    VisualPatchProjector,
    affine_quantize_dequantize_ste,
    bbox_smooth_l1_giou_loss,
    compute_giou,
    execute_guided_vision_step,
    execute_production_training_step,
    export_guided_vision_onnx,
)


def test_constitutional_invariants():
    assert CONSTITUTIONAL_INVARIANTS["advisory_only"] is True
    assert CONSTITUTIONAL_INVARIANTS["clinical_action_authorized"] is False
    assert CONSTITUTIONAL_INVARIANTS["cure_claim"] is False
    assert CONSTITUTIONAL_INVARIANTS["wet_lab_validation_required"] is True
    assert CONSTITUTIONAL_INVARIANTS["sentience_claimed"] is False
    assert CONSTITUTIONAL_INVARIANTS["zoe_clone_claimed"] is False
    assert CONSTITUTIONAL_INVARIANTS["l5_agi_qualified"] is False


def test_rmsnorm_exact_unit_rms():
    torch.manual_seed(0)
    norm = RMSNorm(hidden_dim=64, eps=1e-6)
    x = torch.randn(2, 16, 64) * 5.0 + 3.0
    y = norm(x)
    rms = torch.sqrt(y.pow(2).mean(dim=-1))
    assert torch.allclose(rms, torch.ones_like(rms), atol=1e-3)


def test_axial_2d_rope_distinguishes_transposed_coordinates_and_preserves_norm():
    """
    Verifies our orthogonal axial 2D RoPE fix:
      1. Identical feature patches at (y=0, x=2) and (y=2, x=0) MUST differ!
         (The buggy sequential same-plane RoPE collapsed them to identical phase.)
      2. Real orthogonal rotation preserves L2 norm strictly.
      3. Supports non-square (H, W) grids.
    """
    rope = AxialRotaryEmbedding2D(dim=32)
    base_patch = torch.linspace(0.2, 1.5, 32).view(1, 1, 32)
    x = base_patch.repeat(1, 16, 1)
    out = rope(x, grid_hw=(4, 4))

    p_0_2 = out[0, 0 * 4 + 2]
    p_2_0 = out[0, 2 * 4 + 0]
    diff = (p_0_2 - p_2_0).abs().max().item()
    assert diff > 0.1, f"Axial 2D RoPE collapsed (0,2) and (2,0); max diff={diff}"

    assert torch.allclose(x.norm(dim=-1), out.norm(dim=-1), atol=1e-5)

    x_rect = base_patch.repeat(2, 6, 1)
    out_rect = rope(x_rect, grid_hw=(2, 3))
    assert out_rect.shape == (2, 6, 32)
    assert torch.allclose(x_rect.norm(dim=-1), out_rect.norm(dim=-1), atol=1e-5)


def test_dual_softmax_modality_gate_handles_unequal_sequence_lengths():
    """Fixes the [B, N_vis, D] + [B, T_aud, D] shape crash when N_vis != T_aud."""
    gate = DualSoftmaxModalityGate(embed_dim=64)
    vis = torch.randn(3, 16, 64)
    aud = torch.randn(3, 7, 64)
    fused, weights = gate(vis, aud)
    assert fused.shape == (3, 23, 64)
    assert weights.shape == (3, 2)
    assert torch.allclose(weights.sum(dim=-1), torch.ones(3), atol=1e-5)
    assert (weights >= 0.0).all()


def test_lora_zero_init_and_nonzero_gradient():
    torch.manual_seed(1)
    layer = LoRALinear(32, 32, rank=4, alpha=8.0)
    x = torch.randn(2, 5, 32)
    assert torch.allclose(layer(x), layer.base(x), atol=1e-6)
    loss = layer(x).pow(2).mean()
    loss.backward()
    assert layer.lora_B.grad is not None and layer.lora_B.grad.abs().sum().item() > 0.0


def test_kv_manager_fifo_eviction():
    kv = KVManager(max_cache_len=6)
    k1 = torch.ones(1, 2, 4, 8)
    v1 = torch.ones(1, 2, 4, 8)
    ck, cv = kv.update(k1, v1)
    assert ck.shape == (1, 2, 4, 8)
    assert abs(kv.utilization - (4.0 / 6.0)) < 1e-6

    k2 = torch.full((1, 2, 5, 8), 2.0)
    v2 = torch.full((1, 2, 5, 8), 2.0)
    ck, cv = kv.update(k2, v2)
    assert ck.shape == (1, 2, 6, 8)
    assert torch.allclose(ck[:, :, :1, :], torch.ones(1, 2, 1, 8))
    assert torch.allclose(ck[:, :, 1:, :], torch.full((1, 2, 5, 8), 2.0))


def test_kv_manager_thread_safety_under_concurrent_access():
    kv = KVManager(max_cache_len=12)
    errors = []

    def updater(worker_id: int):
        try:
            for step in range(40):
                val = float(worker_id * 100 + step)
                k = torch.full((1, 2, 3, 8), val)
                v = torch.full((1, 2, 3, 8), val)
                ck, cv = kv.update(k, v)
                assert ck.shape == cv.shape
                assert ck.size(-2) <= 12
                assert 0.0 <= kv.utilization <= 1.0
        except Exception as exc:
            errors.append(exc)

    def reader():
        try:
            for _ in range(60):
                cached = kv.get_cache()
                if cached is not None:
                    ck, cv = cached
                    assert ck.shape == cv.shape
                    assert ck.size(-2) <= 12
                _ = kv.length
                _ = kv.utilization
        except Exception as exc:
            errors.append(exc)

    threads = [
        threading.Thread(target=updater, args=(1,)),
        threading.Thread(target=updater, args=(2,)),
        threading.Thread(target=reader),
        threading.Thread(target=reader),
    ]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert not errors
    assert kv.length <= 12


def test_multimodal_cross_attention_causal_and_kv_streaming():
    torch.manual_seed(2)
    attn = MultimodalCrossAttention(embed_dim=32, num_heads=4, max_cache_len=16)
    attn.eval()
    x1 = torch.randn(1, 4, 32)
    x2 = torch.randn(1, 2, 32)
    with torch.no_grad():
        full_out, _ = attn(torch.cat([x1, x2], dim=1), kv_cache=None, is_causal=True)
        out1, cache1 = attn(x1, kv_cache=None, is_causal=True)
        out2, cache2 = attn(x2, kv_cache=cache1, is_causal=True)
    assert cache2[0].shape == (1, 4, 6, 8)
    assert torch.allclose(full_out[:, :4, :], out1, atol=1e-5)
    assert torch.allclose(full_out[:, 4:, :], out2, atol=1e-5)

    # Also verify KVManager-backed convenience method produces identical streaming outputs
    kv_mgr = KVManager(max_cache_len=16)
    with torch.no_grad():
        mgr_out1 = attn.forward_with_kv_manager(x1, kv_mgr, is_causal=True)
        mgr_out2 = attn.forward_with_kv_manager(x2, kv_mgr, is_causal=True)
    assert kv_mgr.length == 6
    assert torch.allclose(out1, mgr_out1, atol=1e-6)
    assert torch.allclose(out2, mgr_out2, atol=1e-6)


def test_thread_safe_ring_buffer_empty_wraparound_and_concurrency():
    rb = ThreadSafeRingBuffer(capacity=4)
    assert rb.get_window(4).numel() == 0

    for i in range(1, 7):
        rb.push(torch.full((2, 3), float(i)))
    win = rb.get_window(4)
    assert win.shape == (4, 2, 3)
    expected_vals = [3.0, 4.0, 5.0, 6.0]
    for idx, val in enumerate(expected_vals):
        assert torch.allclose(win[idx], torch.full((2, 3), val))

    rb2 = ThreadSafeRingBuffer(capacity=4)
    rb2.push(torch.ones(2, 3))
    padded = rb2.get_window(3)
    assert padded.shape == (3, 2, 3)
    assert padded[:2].abs().sum().item() == 0.0
    assert torch.allclose(padded[2], torch.ones(2, 3))

    errors = []

    def writer():
        try:
            for k in range(50):
                rb.push(torch.full((2, 3), float(k)))
        except Exception as exc:
            errors.append(exc)

    def reader():
        try:
            for _ in range(50):
                w = rb.get_window(4)
                assert w.shape == (4, 2, 3)
        except Exception as exc:
            errors.append(exc)

    threads = [threading.Thread(target=writer), threading.Thread(target=reader)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert not errors


def test_dynamic_batch_scheduler_deque_concurrency():
    sched = DynamicBatchScheduler(max_batch_size=4, target_seq_len=6)
    errors = []
    consumed_ids = []
    consumed_lock = threading.Lock()

    def producer(pid: int):
        try:
            for i in range(30):
                seq_len = (i % 7) + 1
                sched.enqueue_stream(f"p{pid}_{i}", torch.randn(seq_len, 80))
        except Exception as exc:
            errors.append(exc)

    def consumer():
        try:
            for _ in range(40):
                batch, mask, ids = sched.create_unified_batch()
                if ids:
                    assert batch.shape == (len(ids), 6, 80)
                    assert mask.shape == (len(ids), 6)
                    assert mask.dtype == torch.bool
                    with consumed_lock:
                        consumed_ids.extend(ids)
        except Exception as exc:
            errors.append(exc)

    producers = [threading.Thread(target=producer, args=(p,)) for p in range(3)]
    consumers = [threading.Thread(target=consumer) for _ in range(2)]
    for t in producers + consumers:
        t.start()
    for t in producers + consumers:
        t.join()

    # Drain remainder cleanly
    while len(sched) > 0:
        batch, mask, ids = sched.create_unified_batch()
        assert batch.shape[0] == len(ids)
        consumed_ids.extend(ids)

    assert not errors
    assert len(consumed_ids) == 90
    assert len(set(consumed_ids)) == 90


def test_sister_adapter_bank_9_sisters_hot_swap_zero_base_reload():
    torch.manual_seed(11)
    model = MasterMultimodalSystem(vocab_size=64, embed_dim=32, num_heads=4, num_layers=2).eval()
    assert model.sister_bank.list_sisters() == CANONICAL_SISTERS
    assert len(CANONICAL_SISTERS) == 9
    assert model.active_sister == "zoe"

    # Snapshot base weight pointers & values before switching across all 9 sisters
    base_ptrs = {
        name: mod.base.weight.data_ptr()
        for name, mod in model.named_modules()
        if isinstance(mod, LoRALinear)
    }
    base_vals = {
        name: mod.base.weight.detach().clone()
        for name, mod in model.named_modules()
        if isinstance(mod, LoRALinear)
    }
    assert len(base_ptrs) == 4  # 2 layers * (q_proj + v_proj)

    # Program distinct non-zero LoRA deltas for each of the 9 sisters
    for idx, sister in enumerate(CANONICAL_SISTERS):
        deltas = {}
        for name, mod in model.named_modules():
            if isinstance(mod, LoRALinear):
                a_t = torch.full_like(mod.lora_A, 0.05 * (idx + 1))
                b_t = torch.full_like(mod.lora_B, 0.02 * (idx + 1))
                deltas[name] = (a_t, b_t)
        model.sister_bank.set_sister_adapter_weights(sister, deltas)

    aud = torch.randn(1, 4, 80)
    vis = torch.randn(1, 9, 32)

    sister_logits = {}
    with torch.no_grad():
        for sister in CANONICAL_SISTERS:
            switched = model.switch_sister(sister)
            assert switched == sister
            assert model.active_sister == sister
            out = model(aud, vis)["logits"].detach().clone()
            sister_logits[sister] = out

    # Every sister produces distinct logits and base weights never reloaded
    assert (sister_logits["eliza"] - sister_logits["sage"]).abs().max().item() > 1e-3
    assert (sister_logits["mono"] - sister_logits["lumen"]).abs().max().item() > 1e-3
    for name, mod in model.named_modules():
        if isinstance(mod, LoRALinear):
            assert mod.base.weight.data_ptr() == base_ptrs[name]
            assert torch.equal(mod.base.weight, base_vals[name])

    # Switching back restores exact bit-identical outputs
    model.switch_sister("eliza")
    with torch.no_grad():
        eliza_again = model(aud, vis)["logits"]
    assert torch.equal(eliza_again, sister_logits["eliza"])

    with pytest.raises(ValueError):
        model.switch_sister("unknown_sister")


def test_visual_patch_projector_and_masked_master_system():
    torch.manual_seed(13)
    # 1. Standalone VisualPatchProjector on [B, N, P] and [B, C, H, W]
    proj = VisualPatchProjector(patch_dim=48, embed_dim=64)
    raw_patches = torch.randn(2, 9, 48)
    emb = proj(raw_patches)
    assert emb.shape == (2, 9, 64)
    rms = torch.sqrt(emb.pow(2).mean(dim=-1))
    assert torch.allclose(rms, torch.ones_like(rms), atol=1e-3)

    images = torch.randn(2, 3, 12, 12)  # patch_size=4 -> 3x3=9 patches of 3*4*4=48
    emb_img = proj(images)
    assert emb_img.shape == (2, 9, 64)

    # 2. Integrated MasterMultimodalSystem with visual_patch_dim + attention_mask
    sys_raw = MasterMultimodalSystem(
        vocab_size=64, embed_dim=32, num_heads=4, num_layers=2, visual_patch_dim=24
    ).eval()
    sched = DynamicBatchScheduler(max_batch_size=2, target_seq_len=6)
    sched.enqueue_stream("s1", torch.randn(3, 80))
    sched.enqueue_stream("s2", torch.randn(5, 80))
    audio_batch, aud_mask, _ = sched.create_unified_batch()
    vis_patches = torch.randn(2, 9, 24)

    with torch.no_grad():
        out_masked = sys_raw(audio_batch, vis_patches, attention_mask=aud_mask)
    assert out_masked["logits"].shape == (2, 15, 64)
    assert not torch.isnan(out_masked["logits"]).any()
    # last_valid_indices: 9 visual + 3 audio - 1 = 11, and 9 visual + 5 audio - 1 = 13
    assert out_masked["last_valid_indices"].tolist() == [11, 13]

    # Mutating padded audio positions (where aud_mask == False) must NOT alter valid outputs
    audio_mutated = audio_batch.clone()
    audio_mutated[0, 3:, :] += 50.0
    audio_mutated[1, 5:, :] -= 50.0
    with torch.no_grad():
        out_mutated = sys_raw(audio_mutated, vis_patches, attention_mask=aud_mask)
    assert torch.allclose(out_masked["modality_gates"], out_mutated["modality_gates"], atol=1e-5)
    assert torch.allclose(out_masked["safety_probs"], out_mutated["safety_probs"], atol=1e-5)
    assert torch.allclose(out_masked["logits"][0, :12], out_mutated["logits"][0, :12], atol=1e-5)


def test_qat_ste_preserves_fp32_master_weights_and_passes_gradients():
    """Fixes in-place FP32 corruption and broken autograd in the pasted QAM."""
    torch.manual_seed(3)
    qat = QuantizationAwareLinear(16, 8, bits=8)
    master_before = qat.linear.weight.detach().clone()

    x = torch.randn(2, 5, 16)
    y = qat(x)
    assert torch.equal(qat.linear.weight.detach(), master_before)

    y.pow(2).mean().backward()
    assert qat.linear.weight.grad is not None
    assert qat.linear.weight.grad.abs().sum().item() > 0.0

    w = torch.linspace(-1.0, 1.0, 100)
    w_q = affine_quantize_dequantize_ste(w, bits=8)
    max_err = (w - w_q).abs().max().item()
    assert max_err <= (2.0 / 255.0) + 1e-5

    stats = qat.quantization_error_stats()
    assert stats["bits"] == 8.0
    assert stats["scale"] > 0.0
    assert stats["max_abs_err"] <= stats["scale"] * 0.5 + 1e-6
    assert stats["snr_db"] > 30.0

    sys_m = MasterMultimodalSystem(vocab_size=64, embed_dim=32, num_heads=4, num_layers=2)
    sys_stats = sys_m.quantization_error_stats()
    assert sys_stats["layer_count"] == 1.0
    assert sys_stats["snr_db"] > 30.0


def test_online_distillation_zero_when_identical_and_seq_invariant():
    kd = OnlineDistillationLoss(temperature=2.0)
    logits = torch.randn(2, 10, 64)
    zero_loss = kd(logits, logits)
    assert zero_loss.item() < 1e-5

    t_logits = torch.randn(2, 10, 64)
    loss_1x = kd(logits, t_logits)
    loss_2x = kd(logits.repeat(1, 2, 1), t_logits.repeat(1, 2, 1))
    assert torch.allclose(loss_1x, loss_2x, atol=1e-5)


def test_giou_and_bbox_loss_exact_properties():
    box = torch.tensor([[0.5, 0.5, 0.4, 0.4]])
    assert torch.allclose(compute_giou(box, box), torch.tensor([1.0]), atol=1e-5)
    far_box = torch.tensor([[0.1, 0.1, 0.1, 0.1]])
    giou_far = compute_giou(box, far_box).item()
    assert -1.0 <= giou_far < 0.0
    assert bbox_smooth_l1_giou_loss(box, box).item() < 1e-5


def test_temporal_hazard_tracker_batch_safe_and_hysteresis():
    tracker = TemporalHazardTracker(smoothing_factor=0.5, enter_threshold=0.55, exit_threshold=0.35)
    s1 = tracker(torch.tensor([0.1, 0.8, 0.2]))
    assert abs(s1.item() - 0.4) < 1e-5
    assert tracker.alert_active is False

    s2 = tracker(torch.tensor([0.9, 0.2, 0.1]))
    assert abs(s2.item() - 0.65) < 1e-5
    assert tracker.alert_active is True

    s3 = tracker(torch.tensor([0.2, 0.2, 0.2]))
    assert abs(s3.item() - 0.425) < 1e-5
    assert tracker.alert_active is True

    s4 = tracker(torch.tensor([0.0, 0.0, 0.0]))
    assert abs(s4.item() - 0.2125) < 1e-5
    assert tracker.alert_active is False


def test_guided_vision_orchestrator_adaptive_fps_strictly_clamped():
    orch = GuidedVisionOrchestrator(embed_dim=64, min_fps=1.0, base_fps=15.0, max_fps=60.0)
    calm = orch.compute_adaptive_fps(hazard_score=0.0, motion_delta=0.0)
    mid = orch.compute_adaptive_fps(hazard_score=0.15, motion_delta=0.15)
    peak = orch.compute_adaptive_fps(hazard_score=1.0, motion_delta=1.0)
    extreme = orch.compute_adaptive_fps(hazard_score=5.0, motion_delta=5.0)
    assert calm == pytest.approx(1.0)
    assert calm < mid < peak
    assert peak == pytest.approx(60.0)
    assert extreme == pytest.approx(60.0)
    # Unified 0.70 / 0.30 urgency weights check
    u_only_haz = orch.compute_adaptive_fps(hazard_score=0.5, motion_delta=0.0)
    u_expected = 15.0 + ((0.35 - 0.15) / 0.85) * (60.0 - 15.0)
    assert u_only_haz == pytest.approx(u_expected, rel=1e-6)


def test_end_to_end_training_streaming_redteam_and_multi_shape_onnx_parity(tmp_path):
    torch.manual_seed(42)
    vocab, dim = 128, 64
    student = MasterMultimodalSystem(vocab_size=vocab, embed_dim=dim, num_heads=4, num_layers=2)
    teacher = MasterMultimodalSystem(vocab_size=vocab, embed_dim=dim, num_heads=4, num_layers=2)
    orch = GuidedVisionOrchestrator(embed_dim=dim, min_fps=1.0, base_fps=15.0, max_fps=60.0)
    opt = torch.optim.AdamW(list(student.parameters()) + list(orch.parameters()), lr=1e-3)
    telemetry = SystemTelemetryCollector()

    audio = torch.randn(2, 6, 80)
    visual = torch.randn(2, 16, dim)
    targets = torch.randint(0, vocab, (2, 22))
    safety_labels = torch.tensor([0, 0], dtype=torch.long)
    bbox_targets = torch.tensor([[0.5, 0.5, 0.3, 0.3], [0.4, 0.6, 0.2, 0.25]])

    # 1. Training step
    stats = execute_production_training_step(
        student, teacher, orch, opt, audio, visual, targets, safety_labels, bbox_targets, telemetry
    )
    assert stats["total_loss"] > 0.0
    assert stats["latency_ms"] > 0.0
    assert 0.0 <= stats["safe_probability"] <= 1.0

    # 2. Streaming Guided Vision inference with KV cache
    step1 = execute_guided_vision_step(student, orch, audio[:1], visual[:1], kv_cache=None, telemetry=telemetry)
    step2 = execute_guided_vision_step(
        student, orch, audio[:1], visual[:1], kv_cache=step1["updated_cache"], telemetry=telemetry, motion_delta=0.4
    )
    assert step1["spatial_gate_coords"].shape == (1, 4)
    assert (step1["spatial_gate_coords"] > 0.0).all() and (step1["spatial_gate_coords"] < 1.0).all()
    assert 1.0 <= step2["operational_fps"] <= 60.0
    assert step2["updated_cache"][0][0].shape[2] == 44

    # Also verify MasterMultimodalSystem.forward_with_kv_managers
    kv_managers = student.create_kv_managers()
    with torch.no_grad():
        mgr_out = student.forward_with_kv_managers(audio[:1], visual[:1], kv_managers)
    assert mgr_out["logits"].shape == (1, 22, vocab)
    assert all(m.length == 22 for m in kv_managers)

    # 3. FGSM Red-Team probe on CPU
    red_team = RedTeamingSimulator(epsilon=0.05)
    adv_visual = red_team(audio[:1], visual[:1], targets[:1], student)
    assert adv_visual.shape == visual[:1].shape
    assert (adv_visual - visual[:1]).abs().max().item() == pytest.approx(0.05, abs=1e-5)

    # 4. DynamicBatchScheduler + AlignmentLoss + Baseline smoke
    sched = DynamicBatchScheduler(max_batch_size=2, target_seq_len=6)
    sched.enqueue_stream("s1", torch.randn(4, 80))
    sched.enqueue_stream("s2", torch.randn(8, 80))
    batch, mask, ids = sched.create_unified_batch()
    assert batch.shape == (2, 6, 80)
    assert mask.shape == (2, 6) and mask[0].sum().item() == 4 and mask[1].sum().item() == 6
    assert ids == ["s1", "s2"]

    align = AlignmentLossComputer(kl_coef=0.05)
    baseline = BaselineMultimodalSystem(vocab_size=vocab, embed_dim=dim, num_heads=4, num_layers=2)
    b_out = baseline(audio, visual)
    a_loss = align(b_out["logits"], targets, ref_logits=b_out["logits"])
    assert a_loss["kl_penalty"].item() < 1e-5

    # 5. Dynamic ONNX Export (ZERO TracerWarnings) + Multi-Shape CPU Parity <= 1.5e-6
    onnx_file = os.path.join(str(tmp_path), "zoe_guided_vision.onnx")
    student.eval()
    orch.eval()
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        export_guided_vision_onnx(student, orch, onnx_file, audio[:1], visual[:1])
    tracer_warnings = [w for w in caught if issubclass(w.category, torch.jit.TracerWarning)]
    assert len(tracer_warnings) == 0, f"Unexpected TracerWarnings: {[str(w.message) for w in tracer_warnings]}"
    assert os.path.isfile(onnx_file) and os.path.getsize(onnx_file) > 1000

    sess = ort.InferenceSession(onnx_file, providers=["CPUExecutionProvider"])
    for b_size, a_seq, v_seq in [(1, 4, 16), (2, 6, 9)]:
        test_aud = torch.randn(b_size, a_seq, 80)
        test_vis = torch.randn(b_size, v_seq, dim)
        ort_outs = sess.run(
            None,
            {
                "audio_frames": test_aud.numpy(),
                "visual_tokens": test_vis.numpy(),
            },
        )
        with torch.no_grad():
            pt_out = student(test_aud, test_vis)
            pt_box = orch.bbox_head(pt_out["hidden_states"])

        max_err = max(
            float(np.max(np.abs(ort_outs[0] - pt_out["logits"].numpy()))),
            float(np.max(np.abs(ort_outs[1] - pt_out["safety_probs"].numpy()))),
            float(np.max(np.abs(ort_outs[2] - pt_out["modality_gates"].numpy()))),
            float(np.max(np.abs(ort_outs[3] - pt_box.numpy()))),
        )
        assert max_err <= 1.5e-6, f"ONNX parity exceeded 1.5e-6 for shape {(b_size, a_seq, v_seq)}: {max_err}"


def test_cpp_reference_header_exports_required_primitives():
    hpp_path = os.path.join(os.path.dirname(__file__), "zoe_quant_kd_ref.hpp")
    with open(hpp_path, "r", encoding="utf-8") as fh:
        content = fh.read()
    for sym in (
        "rmsnorm_cpp",
        "quantize_dequantize_ste_cpp",
        "compute_hinton_kldiv_loss_cpp",
        "compute_giou_cpp",
    ):
        assert sym in content
    assert "\u2014" not in content
