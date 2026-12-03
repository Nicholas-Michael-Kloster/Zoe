"""
Grounded CPU A/B Benchmark: BaselineMultimodalSystem vs. MasterMultimodalSystem + ONNX Runtime.
Measures real wall-clock latency (ms) and numerical parity on the local workstation CPU.
"""

from __future__ import annotations

import json
import os
import platform
import tempfile
import time

import numpy as np
import onnxruntime as ort
import torch

from zoe_multimodal_engine import (
    CONSTITUTIONAL_INVARIANTS,
    BaselineMultimodalSystem,
    GuidedVisionOrchestrator,
    MasterMultimodalSystem,
    export_guided_vision_onnx,
)


def bench_fn(fn, warmup: int = 5, iters: int = 30) -> dict:
    for _ in range(warmup):
        fn()
    times_ms = []
    for _ in range(iters):
        t0 = time.perf_counter()
        fn()
        times_ms.append((time.perf_counter() - t0) * 1000.0)
    times_ms.sort()
    return {
        "median_ms": round(times_ms[len(times_ms) // 2], 3),
        "p95_ms": round(times_ms[int(len(times_ms) * 0.95)], 3),
        "mean_ms": round(sum(times_ms) / len(times_ms), 3),
    }


def main() -> None:
    torch.manual_seed(7)
    vocab, dim = 512, 128
    audio = torch.randn(1, 8, 80)
    visual = torch.randn(1, 16, dim)  # 4x4 grid

    baseline = BaselineMultimodalSystem(vocab_size=vocab, embed_dim=dim, num_heads=8, num_layers=4).eval()
    optimized = MasterMultimodalSystem(vocab_size=vocab, embed_dim=dim, num_heads=8, num_layers=4).eval()
    orch = GuidedVisionOrchestrator(embed_dim=dim).eval()

    with torch.no_grad():
        base_stats = bench_fn(lambda: baseline(audio, visual))
        opt_stats = bench_fn(lambda: optimized(audio, visual))

    with tempfile.TemporaryDirectory() as td:
        onnx_path = os.path.join(td, "zoe_gv_bench.onnx")
        export_guided_vision_onnx(optimized, orch, onnx_path, audio, visual)
        onnx_kb = round(os.path.getsize(onnx_path) / 1024.0, 1)
        sess = ort.InferenceSession(onnx_path, providers=["CPUExecutionProvider"])
        feeds = {"audio_frames": audio.numpy(), "visual_tokens": visual.numpy()}
        ort_stats = bench_fn(lambda: sess.run(None, feeds))

        ort_outs = sess.run(None, feeds)
        with torch.no_grad():
            pt_out = optimized(audio, visual)
            pt_box = orch.bbox_head(pt_out["hidden_states"])
        max_abs_err = float(
            max(
                np.max(np.abs(ort_outs[0] - pt_out["logits"].numpy())),
                np.max(np.abs(ort_outs[1] - pt_out["safety_probs"].numpy())),
                np.max(np.abs(ort_outs[2] - pt_out["modality_gates"].numpy())),
                np.max(np.abs(ort_outs[3] - pt_box.numpy())),
            )
        )

    report = {
        "host_arch": platform.machine(),
        "torch_version": torch.__version__,
        "onnxruntime_version": ort.__version__,
        "constitutional_invariants": CONSTITUTIONAL_INVARIANTS,
        "baseline_cpu": base_stats,
        "optimized_pytorch_cpu": opt_stats,
        "optimized_onnx_cpu": ort_stats,
        "onnx_size_kb": onnx_kb,
        "onnx_max_abs_err": round(max_abs_err, 8),
        "onnx_speedup_vs_pytorch": round(opt_stats["median_ms"] / max(0.001, ort_stats["median_ms"]), 2),
        "quantization_error_stats": optimized.quantization_error_stats(),
    }
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
