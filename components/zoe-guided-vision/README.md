# Zoe Unified Multimodal Guided Vision Engine

Clean-room Creative Intelligence PyTorch 2.14 + ONNX Runtime 1.30 reference engine and C++17 LibTorch header powering Zoe Guided Vision's multimodal architecture, paired with the pure-Java Android runtime (`ZoeGuidedVisionMathEngine.java`) in `mobile/android` and Swift mirror (`ZoeGuidedVisionMathEngine.swift`) in `mobile/apple/Zoe`.

## 9-Sister Council Governance

- **Lead:** Eliza `(0, 1)` (`dos`)
- **Support:** Zoe `(0, 0)` (`ruby`)
- **Verifier:** Sage `(-1, 1)` (`hat`)
- **Formal / Privacy Auditor:** Mono `(2, -1)` (`sm124`)

## Modules & Verified Mathematical Formulations

1. **`RMSNorm` vs. `BaselineLayerNorm`** - Computes $\mathrm{RMS}(x)=\sqrt{\frac{1}{d}\sum_{i=1}^d x_i^2 + \epsilon}$, $y = \frac{x}{\mathrm{RMS}(x)} \odot \gamma$, eliminating mean-centering while preserving unit-RMS scale stability.
2. **`AxialRotaryEmbedding2D`** - True orthogonal real-valued axial 2D RoPE (Y-axis on first `dim // 2`, X-axis on second `dim // 2`, frequencies $\theta_j = 10000^{-2j/(d/2)}$), fixing anti-diagonal `(y, x) == (x, y)` phase collapse and supporting dynamic square grids under ONNX tracing (zero `TracerWarning`s) plus rectangular `(H, W)` grids.
3. **`VisualPatchProjector`** - Optional raw patch `[B, N, P]` or 4D image `[B, C, H, W]` projection into `[B, N, D]` stabilized with `RMSNorm`, without breaking `[B, N, D]` callers.
4. **`DualSoftmaxModalityGate`** - Sequence-length-safe fusion $g = \mathrm{Softmax}(W_g[\mathrm{AvgPool}(V); \mathrm{AvgPool}(A)])$ handling unequal patch and audio frame lengths (`N_vis != T_aud`) and optional audio valid-length masks.
5. **`LoRALinear` + `SisterAdapterBank` + `MultimodalCrossAttention` + `KVManager`** - True Q/V LoRA injection, hot-swappable adapter deltas across all 9 canonical Zoe Sisters (`zoe, gemma, tosi, mono, tetra, eliza, sage, flora, lumen`) with zero base-weight reload, causal/masked `F.scaled_dot_product_attention`, and `threading.RLock`-protected FIFO `KVManager` cache eviction.
6. **`ThreadSafeRingBuffer` + `DynamicBatchScheduler`** - `RLock`-protected circular frame window (empty-buffer and wraparound safe) plus `collections.deque` + `RLock` uniform batching with valid-length masks wired directly into `MasterMultimodalSystem.forward(..., attention_mask=...)`.
7. **`QuantizationAwareLinear`** - Exact Straight-Through Estimator (`w + (qdq(w) - w).detach()`) keeping FP32 master weights byte-identical while simulating asymmetric INT8 affine quantization, with `quantization_error_stats()` observability (`scale`, `zero_point`, `max_abs_err`, `rmse`, `snr_db`).
8. **`SafetyGuardrailEvaluator` + `OnlineDistillationLoss` + `AlignmentLossComputer` + `RedTeamingSimulator`** - Unified class-0 `"safe"` contract, matching-temperature flattened Hinton KL distillation $L_{\mathrm{KD}} = T^2 \mathrm{KL}(\mathrm{Softmax}(z_t/T) \parallel \mathrm{Softmax}(z_s/T))$, and CPU/CUDA-safe FGSM visual perturbation testing.
9. **`BoundingBoxRegressionHead` + `TemporalHazardTracker` + `GuidedVisionOrchestrator`** - Normalized `[cx, cy, w, h]` regression with Smooth L1 + GIoU loss, batch/device-safe EMA hazard hysteresis (`alpha=0.25`, `enter=0.55`, `exit=0.35`), and strictly clamped adaptive FPS using unified urgency weights $u = \mathrm{clamp}_{0..1}(0.70\,s_t + 0.30\,\Delta_t)$.
10. **`export_guided_vision_onnx`** - Exports the stateless Guided Vision graph with dynamic axes across `(batch_size, audio_seq, visual_seq)`, zero `TracerWarning`s, and `onnxruntime` CPU numerical parity (`max_abs_err <= 1.5e-6`).
11. **`zoe_quant_kd_ref.hpp`** - Clean C++17 LibTorch reference header providing `rmsnorm_cpp`, `quantize_dequantize_ste_cpp`, `compute_hinton_kldiv_loss_cpp`, `cxcywh_to_xyxy_cpp`, and `compute_giou_cpp`.

## Verification Commands

```bash
cd /media/cowboy/research/zoe-monorepo/components/zoe-guided-vision
/home/cowboy/security-tools/bin/pytest -v test_zoe_multimodal_engine.py
/home/cowboy/security-tools/bin/python3 benchmark_ablation.py
```

## Constitutional Guardrails

`advisory_only=True`, `clinical_action_authorized=False`, `cure_claim=False`, `wet_lab_validation_required=True`, `sentience_claimed=False`, `zoe_clone_claimed=False`, `l5_agi_qualified=False`.
