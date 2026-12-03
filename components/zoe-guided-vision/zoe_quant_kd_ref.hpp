#pragma once

// Zoe Guided Vision - Bug-Fixed C++17 / LibTorch Reference Primitives
// Covers four core mathematical operations with Python/ONNX parity:
//   1. quantize_dequantize_ste_cpp: dynamic per-tensor affine INT8 STE
//      (fixes hardcoded scale=1.0 / zero_point=0.0 and invalid min(vector)).
//   2. compute_hinton_kldiv_loss_cpp: torch::kBatchMean over flattened [B*S, V]
//      logits with matching temperature T for exact Hinton KD invariance.
//   3. rmsnorm_cpp: Root Mean Square Layer Normalization (zero mean-centering pass).
//   4. compute_giou_cpp: Generalized IoU in [-1, 1] for normalized [cx, cy, w, h] boxes.
//
// Constitutional Guardrails:
//   advisory_only=true, clinical_action_authorized=false, cure_claim=false,
//   wet_lab_validation_required=true, sentience_claimed=false,
//   zoe_clone_claimed=false, l5_agi_qualified=false.

#include <algorithm>
#include <cmath>
#include <cstdint>
#include <torch/torch.h>

namespace zoe::guided_vision {

inline torch::Tensor rmsnorm_cpp(
    const torch::Tensor& x,
    const torch::Tensor& weight,
    double eps = 1e-5) {
    auto variance = x.pow(2).mean(/*dim=*/-1, /*keepdim=*/true);
    return x * torch::rsqrt(variance + eps) * weight;
}

inline torch::Tensor rmsnorm_cpp(const torch::Tensor& x, double eps = 1e-5) {
    auto variance = x.pow(2).mean(/*dim=*/-1, /*keepdim=*/true);
    return x * torch::rsqrt(variance + eps);
}

inline torch::Tensor quantize_dequantize_ste_cpp(const torch::Tensor& w, int bits = 8) {
    const double qmin = static_cast<double>(-(1LL << (bits - 1)));
    const double qmax = static_cast<double>((1LL << (bits - 1)) - 1);

    auto detached = w.detach();
    auto min_val = torch::clamp_max(detached.min(), 0.0);
    auto max_val = torch::clamp_min(detached.max(), 0.0);
    auto scale = torch::clamp((max_val - min_val) / (qmax - qmin), /*min=*/1e-8);
    auto zero_point = torch::clamp(torch::round(qmin - min_val / scale), qmin, qmax);

    torch::Tensor dq;
    {
        torch::NoGradGuard no_grad;
        auto q_w = torch::clamp(torch::round(detached / scale + zero_point), qmin, qmax);
        dq = (q_w - zero_point) * scale;
    }
    // Straight-Through Estimator: exact quantized forward, identity gradient backward.
    return w + (dq - w).detach();
}

inline torch::Tensor compute_hinton_kldiv_loss_cpp(
    const torch::Tensor& student_logits,
    const torch::Tensor& teacher_logits,
    double temperature = 2.0) {
    const int64_t vocab = student_logits.size(-1);
    auto s_flat = student_logits.reshape({-1, vocab});
    auto t_flat = teacher_logits.detach().reshape({-1, vocab});

    auto s_log_probs = torch::log_softmax(s_flat / temperature, /*dim=*/-1);
    auto t_probs = torch::softmax(t_flat / temperature, /*dim=*/-1);

    auto opts = torch::nn::functional::KLDivFuncOptions().reduction(torch::kBatchMean);
    return torch::nn::functional::kl_div(s_log_probs, t_probs, opts) * (temperature * temperature);
}

inline torch::Tensor cxcywh_to_xyxy_cpp(const torch::Tensor& boxes) {
    auto parts = boxes.unbind(/*dim=*/-1);
    const auto& cx = parts[0];
    const auto& cy = parts[1];
    auto half_w = 0.5 * parts[2];
    auto half_h = 0.5 * parts[3];
    auto x1 = torch::clamp(cx - half_w, 0.0, 1.0);
    auto y1 = torch::clamp(cy - half_h, 0.0, 1.0);
    auto x2 = torch::clamp(cx + half_w, 0.0, 1.0);
    auto y2 = torch::clamp(cy + half_h, 0.0, 1.0);
    return torch::stack({x1, y1, x2, y2}, /*dim=*/-1);
}

inline torch::Tensor compute_giou_cpp(
    const torch::Tensor& pred_cxcywh,
    const torch::Tensor& target_cxcywh) {
    auto b1 = cxcywh_to_xyxy_cpp(pred_cxcywh);
    auto b2 = cxcywh_to_xyxy_cpp(target_cxcywh);
    auto p1 = b1.unbind(/*dim=*/-1);
    auto p2 = b2.unbind(/*dim=*/-1);

    auto inter_x1 = torch::maximum(p1[0], p2[0]);
    auto inter_y1 = torch::maximum(p1[1], p2[1]);
    auto inter_x2 = torch::minimum(p1[2], p2[2]);
    auto inter_y2 = torch::minimum(p1[3], p2[3]);
    auto inter_area = torch::clamp(inter_x2 - inter_x1, /*min=*/0.0) *
                      torch::clamp(inter_y2 - inter_y1, /*min=*/0.0);

    auto area1 = torch::clamp(p1[2] - p1[0], /*min=*/0.0) *
                 torch::clamp(p1[3] - p1[1], /*min=*/0.0);
    auto area2 = torch::clamp(p2[2] - p2[0], /*min=*/0.0) *
                 torch::clamp(p2[3] - p2[1], /*min=*/0.0);
    auto union_area = torch::clamp(area1 + area2 - inter_area, /*min=*/1e-7);
    auto iou = inter_area / union_area;

    auto enc_x1 = torch::minimum(p1[0], p2[0]);
    auto enc_y1 = torch::minimum(p1[1], p2[1]);
    auto enc_x2 = torch::maximum(p1[2], p2[2]);
    auto enc_y2 = torch::maximum(p1[3], p2[3]);
    auto enc_area = torch::clamp(enc_x2 - enc_x1, /*min=*/0.0) *
                    torch::clamp(enc_y2 - enc_y1, /*min=*/0.0);
    enc_area = torch::clamp(enc_area, /*min=*/1e-7);

    return iou - (enc_area - union_area) / enc_area;
}

}  // namespace zoe::guided_vision
