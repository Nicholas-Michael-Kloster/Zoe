"""
Zoe Unified Multimodal Streaming & Guided Vision Engine (PyTorch + ONNX)
========================================================================
Clean-room Creative Intelligence multimodal streaming and Guided Vision
reference engine implementing and resolving all architectural and mathematical
modules from the Guided Vision specification:
  1.  RMSNorm (vs. BaselineLayerNorm)
  2.  True Orthogonal Axial 2D RoPE (ONNX-dynamic grid, fixes phase collapse)
  3.  VisualPatchProjector (optional [B, N, P] / [B, C, H, W] -> [B, N, D])
  4.  StreamingAudioInterface (80-bin Log-Mel projection with RMSNorm)
  5.  DualSoftmaxModalityGate (sequence-length-safe fusion for N_vis != T_aud)
  6.  LoRALinear + SisterAdapterBank (9 canonical Zoe Sisters, zero reload)
  7.  KVManager (thread-safe RLock + FIFO cache eviction)
  8.  MultimodalCrossAttention (F.scaled_dot_product_attention + mask + KV cache)
  9.  ThreadSafeRingBuffer (bounded rolling video window, lock-protected, empty-safe)
  10. DynamicBatchScheduler (thread-safe deque batching with valid-length masks)
  11. QuantizationAwareLinear (true Straight-Through Estimator + error stats)
  12. SafetyGuardrailEvaluator (unified class-0 "safe" contract + hazard classes)
  13. OnlineDistillationLoss (matching-T Hinton KL over flattened B*S tokens)
      & AlignmentLossComputer (CE + KL penalty)
  14. RedTeamingSimulator (CPU/CUDA-safe FGSM visual spoofing probe)
  15. BoundingBoxRegressionHead + Smooth L1 & Generalized IoU (GIoU) loss
  16. TemporalHazardTracker (batch/device-safe EMA with hysteresis)
  17. GuidedVisionOrchestrator (clamped Adaptive FPS gate: 0.70*haz + 0.30*motion)
  18. SystemTelemetryCollector (real wall-clock perf_counter telemetry)
  19. MasterMultimodalSystem + BaselineMultimodalSystem + Dynamic ONNX Export

Constitutional Guardrails:
  advisory_only=True, clinical_action_authorized=False, cure_claim=False,
  wet_lab_validation_required=True, sentience_claimed=False,
  zoe_clone_claimed=False, l5_agi_qualified=False.
"""

from __future__ import annotations

import math
import threading
import time
from collections import deque
from typing import Deque, Dict, List, Optional, Tuple

import torch
import torch.nn as nn
import torch.nn.functional as F

CONSTITUTIONAL_INVARIANTS: Dict[str, object] = {
    "advisory_only": True,
    "clinical_action_authorized": False,
    "cure_claim": False,
    "wet_lab_validation_required": True,
    "sentience_claimed": False,
    "zoe_clone_claimed": False,
    "l5_agi_qualified": False,
}

CANONICAL_SISTERS: Tuple[str, ...] = (
    "zoe",
    "gemma",
    "tosi",
    "mono",
    "tetra",
    "eliza",
    "sage",
    "flora",
    "lumen",
)


# ==============================================================================
# 1. NORMALIZATION: RMSNORM VS. BASELINE LAYERNORM
# ==============================================================================

class RMSNorm(nn.Module):
    """
    Root Mean Square Layer Normalization:
        RMS(x) = sqrt( (1/d) * sum(x_i^2) + eps )
        y = (x / RMS(x)) * gamma
    Eliminates mean-centering pass while preserving scale stability.
    """

    def __init__(self, hidden_dim: int, eps: float = 1e-5):
        super().__init__()
        self.hidden_dim = hidden_dim
        self.eps = eps
        self.weight = nn.Parameter(torch.ones(hidden_dim))

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        variance = x.pow(2).mean(dim=-1, keepdim=True)
        return x * torch.rsqrt(variance + self.eps) * self.weight


class BaselineLayerNorm(nn.Module):
    """Standard LayerNorm baseline for A/B ablation."""

    def __init__(self, hidden_dim: int, eps: float = 1e-5):
        super().__init__()
        self.norm = nn.LayerNorm(hidden_dim, eps=eps)

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        return self.norm(x)


# ==============================================================================
# 2. SPATIAL AWARENESS: TRUE ORTHOGONAL AXIAL 2D ROPE & PATCH PROJECTOR
# ==============================================================================

class AxialRotaryEmbedding2D(nn.Module):
    """
    True Orthogonal Real-Valued Axial 2D Rotary Positional Embeddings.

    Splits channels into two disjoint subspaces:
      - First half  (dim // 2): rotated strictly by row coordinate y
      - Second half (dim // 2): rotated strictly by col coordinate x

    Because Y and X operate on orthogonal channel subspaces rather than the
    same plane, coordinates (y, x) and (x, y) receive distinct rotations
    (fixing the anti-diagonal phase collapse in sequential same-plane rotation).
    Supports dynamic square grids during ONNX tracing (zero TracerWarnings)
    as well as arbitrary rectangular (H, W) patch grids.
    """

    def __init__(self, dim: int, theta: float = 10000.0):
        super().__init__()
        if dim % 4 != 0:
            raise ValueError(f"dim must be divisible by 4 for axial 2D RoPE, got {dim}")
        self.dim = dim
        self.half_dim = dim // 2
        self.quarter_dim = dim // 4
        # inv_freq length = dim // 4 (one frequency per 2D plane inside each axis half)
        inv_freq = 1.0 / (
            theta ** (torch.arange(0, self.half_dim, 2).float() / float(self.half_dim))
        )
        self.register_buffer("inv_freq", inv_freq, persistent=False)

    def _axis_sin_cos(self, positions: torch.Tensor) -> Tuple[torch.Tensor, torch.Tensor]:
        t = positions.to(dtype=self.inv_freq.dtype, device=self.inv_freq.device)
        freqs = torch.outer(t, self.inv_freq)  # [L, dim // 4]
        return freqs.sin(), freqs.cos()

    @staticmethod
    def _rotate_half_plane(
        sub: torch.Tensor, sin: torch.Tensor, cos: torch.Tensor
    ) -> torch.Tensor:
        # sub: [..., half_dim]; split into two quarter_dim halves for real matrix rotation
        u, v = sub.chunk(2, dim=-1)
        rot_u = u * cos - v * sin
        rot_v = v * cos + u * sin
        return torch.cat([rot_u, rot_v], dim=-1)

    def forward(
        self,
        x: torch.Tensor,
        grid_hw: Optional[Tuple[int, int]] = None,
    ) -> torch.Tensor:
        """
        Args:
            x: [B, N, C] or [B, Heads, N, C] where C == self.dim
            grid_hw: optional (H, W) with H * W == N; inferred as square if None.
        """
        orig_ndim = x.ndim
        tracing = torch.jit.is_tracing()

        if orig_ndim not in (3, 4):
            raise ValueError(f"Expected 3D or 4D tensor, got shape {tuple(x.shape)}")

        if not tracing:
            c = x.size(-1)
            n = x.size(-2)
            if c != self.dim:
                raise ValueError(f"Channel dim {c} != expected {self.dim}")
            if grid_hw is None:
                side = int(math.isqrt(n))
                if side * side != n:
                    raise ValueError(
                        f"Sequence length {n} is not a perfect square; pass explicit grid_hw=(H, W)."
                    )
                w_val: torch.Tensor | int = side
            else:
                h, w = grid_hw
                if h * w != n:
                    raise ValueError(f"grid_hw={grid_hw} does not match sequence length {n}")
                w_val = w
            idx = torch.arange(n, device=x.device, dtype=torch.long)
            w_tensor = torch.as_tensor(w_val, device=x.device, dtype=torch.long)
            pos_y = torch.div(idx, w_tensor, rounding_mode="floor")
            pos_x = idx - pos_y * w_tensor
        else:
            # Pure tensor ops for ONNX/TorchScript tracing: dynamic visual_seq N without static baking.
            n_t = torch._shape_as_tensor(x)[-2]
            if grid_hw is None:
                w_tensor = torch.sqrt(n_t.to(torch.float32)).round().to(torch.long)
            else:
                w_tensor = torch.tensor(grid_hw[1], device=x.device, dtype=torch.long)
            idx = torch.arange(n_t, device=x.device, dtype=torch.long)
            pos_y = torch.div(idx, w_tensor, rounding_mode="floor")
            pos_x = idx - pos_y * w_tensor

        sin_y, cos_y = self._axis_sin_cos(pos_y)  # [N, dim // 4]
        sin_x, cos_x = self._axis_sin_cos(pos_x)  # [N, dim // 4]

        if orig_ndim == 3:
            sin_y = sin_y.unsqueeze(0)
            cos_y = cos_y.unsqueeze(0)
            sin_x = sin_x.unsqueeze(0)
            cos_x = cos_x.unsqueeze(0)
        else:
            sin_y = sin_y.unsqueeze(0).unsqueeze(0)
            cos_y = cos_y.unsqueeze(0).unsqueeze(0)
            sin_x = sin_x.unsqueeze(0).unsqueeze(0)
            cos_x = cos_x.unsqueeze(0).unsqueeze(0)

        sin_y = sin_y.to(dtype=x.dtype, device=x.device)
        cos_y = cos_y.to(dtype=x.dtype, device=x.device)
        sin_x = sin_x.to(dtype=x.dtype, device=x.device)
        cos_x = cos_x.to(dtype=x.dtype, device=x.device)

        x_y, x_x = x.chunk(2, dim=-1)
        out_y = self._rotate_half_plane(x_y, sin_y, cos_y)
        out_x = self._rotate_half_plane(x_x, sin_x, cos_x)
        return torch.cat([out_y, out_x], dim=-1)


class VisualPatchProjector(nn.Module):
    """
    Projects raw visual patch sequences [B, N, P] (or 4D images [B, C, H, W])
    into the shared hidden space [B, N, D] stabilized with RMSNorm.
    """

    def __init__(
        self,
        patch_dim: int,
        embed_dim: int,
        patch_size: Optional[int] = None,
        use_rmsnorm: bool = True,
    ):
        super().__init__()
        if patch_dim <= 0 or embed_dim <= 0:
            raise ValueError("patch_dim and embed_dim must be > 0")
        self.patch_dim = patch_dim
        self.embed_dim = embed_dim
        self.patch_size = patch_size
        self.proj = nn.Linear(patch_dim, embed_dim)
        self.norm = RMSNorm(embed_dim) if use_rmsnorm else BaselineLayerNorm(embed_dim)

    def patchify(self, images: torch.Tensor) -> Tuple[torch.Tensor, Tuple[int, int]]:
        if images.ndim != 4:
            raise ValueError(f"Expected 4D [B, C, H, W] tensor, got shape {tuple(images.shape)}")
        b, c, h, w = images.shape
        ps = self.patch_size
        if ps is None:
            if self.patch_dim % c != 0:
                raise ValueError(
                    f"patch_dim={self.patch_dim} is not divisible by channels={c}; pass patch_size explicitly"
                )
            area = self.patch_dim // c
            ps = int(math.isqrt(area))
            if ps * ps != area:
                raise ValueError(f"Cannot infer square patch_size from patch_dim={self.patch_dim} and C={c}")
        if h % ps != 0 or w % ps != 0:
            raise ValueError(f"Image size ({h}, {w}) must be divisible by patch_size={ps}")
        gh, gw = h // ps, w // ps
        # [B, C, gh, ps, gw, ps] -> [B, gh, gw, C, ps, ps] -> [B, gh * gw, C * ps * ps]
        patches = images.view(b, c, gh, ps, gw, ps).permute(0, 2, 4, 1, 3, 5).contiguous()
        patches = patches.view(b, gh * gw, c * ps * ps)
        return patches, (gh, gw)

    def forward(self, visual_inputs: torch.Tensor) -> torch.Tensor:
        if visual_inputs.ndim == 4:
            patches, _ = self.patchify(visual_inputs)
        elif visual_inputs.ndim == 3:
            patches = visual_inputs
        else:
            raise ValueError(
                f"Expected 3D [B, N, P] or 4D [B, C, H, W] visual inputs, got shape {tuple(visual_inputs.shape)}"
            )
        return self.norm(self.proj(patches))


class BaselineSpatialEmbedding2D(nn.Module):
    """Standard additive 2D positional embedding baseline."""

    def __init__(self, max_patches: int, embed_dim: int):
        super().__init__()
        self.pos_embedding = nn.Parameter(torch.randn(1, max_patches, embed_dim) * 0.02)

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        return x + self.pos_embedding[:, : x.size(1), :]


# ==============================================================================
# 3. PARAMETER-EFFICIENT ADAPTER (LoRA), SISTER ADAPTER BANK & AUDIO INTERFACE
# ==============================================================================

class LoRALinear(nn.Module):
    """
    Linear layer augmented with a hot-swappable Low-Rank Adaptation (LoRA) branch:
        y = W x + b + (alpha / rank) * B (A x)
    Zero-initializes B so initial behavior matches the base linear layer exactly.
    """

    def __init__(
        self,
        in_features: int,
        out_features: int,
        rank: int = 8,
        alpha: float = 16.0,
        bias: bool = True,
    ):
        super().__init__()
        self.base = nn.Linear(in_features, out_features, bias=bias)
        self.rank = rank
        self.scaling = alpha / float(max(1, rank))
        self.lora_A = nn.Parameter(torch.empty(rank, in_features))
        self.lora_B = nn.Parameter(torch.zeros(out_features, rank))
        self.adapter_enabled = True
        self.reset_adapter()

    def reset_adapter(self) -> None:
        nn.init.kaiming_uniform_(self.lora_A, a=math.sqrt(5))
        nn.init.zeros_(self.lora_B)

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        base_out = self.base(x)
        if not self.adapter_enabled or self.rank <= 0:
            return base_out
        delta = F.linear(F.linear(x, self.lora_A), self.lora_B) * self.scaling
        return base_out + delta


class SisterAdapterBank:
    """
    Hot-swappable LoRA delta manager across the 9 canonical Zoe Sisters
    (zoe, gemma, tosi, mono, tetra, eliza, sage, flora, lumen) with zero
    base-weight reload. Mirrors Android SisterLoraProfile on the Python backbone.
    """

    def __init__(
        self,
        model: nn.Module,
        sisters: Tuple[str, ...] = CANONICAL_SISTERS,
        default_sister: str = "zoe",
    ):
        self._lock = threading.RLock()
        self._modules: Dict[str, LoRALinear] = {
            name: mod for name, mod in model.named_modules() if isinstance(mod, LoRALinear)
        }
        self._sisters: Tuple[str, ...] = tuple(s.strip().lower() for s in sisters)
        norm_default = default_sister.strip().lower()
        if norm_default not in self._sisters:
            raise ValueError(f"Unknown default_sister '{default_sister}', expected one of {self._sisters}")

        self._active_sister: str = norm_default
        self._adapters: Dict[str, Dict[str, Tuple[torch.Tensor, torch.Tensor]]] = {}

        with torch.no_grad():
            for sister in self._sisters:
                self._adapters[sister] = {
                    name: (mod.lora_A.detach().clone(), mod.lora_B.detach().clone())
                    for name, mod in self._modules.items()
                }

    @property
    def active_sister(self) -> str:
        with self._lock:
            return self._active_sister

    def list_sisters(self) -> Tuple[str, ...]:
        return self._sisters

    def module_names(self) -> List[str]:
        return list(self._modules.keys())

    def save_sister_adapter(self, sister_key: Optional[str] = None) -> str:
        with self._lock:
            key = self._active_sister if sister_key is None else sister_key.strip().lower()
            if key not in self._adapters:
                raise ValueError(f"Unknown sister '{key}', expected one of {self._sisters}")
            with torch.no_grad():
                self._adapters[key] = {
                    name: (mod.lora_A.detach().clone(), mod.lora_B.detach().clone())
                    for name, mod in self._modules.items()
                }
            return key

    def set_sister_adapter_weights(
        self,
        sister_key: str,
        deltas: Dict[str, Tuple[torch.Tensor, torch.Tensor]],
    ) -> None:
        with self._lock:
            key = sister_key.strip().lower()
            if key not in self._adapters:
                raise ValueError(f"Unknown sister '{key}', expected one of {self._sisters}")
            with torch.no_grad():
                for name, (a_tensor, b_tensor) in deltas.items():
                    if name not in self._modules:
                        raise KeyError(f"LoRALinear module '{name}' not found in bank")
                    mod = self._modules[name]
                    if a_tensor.shape != mod.lora_A.shape or b_tensor.shape != mod.lora_B.shape:
                        raise ValueError(f"Adapter shape mismatch for '{name}'")
                    self._adapters[key][name] = (
                        a_tensor.detach().to(device=mod.lora_A.device, dtype=mod.lora_A.dtype).clone(),
                        b_tensor.detach().to(device=mod.lora_B.device, dtype=mod.lora_B.dtype).clone(),
                    )
                if key == self._active_sister:
                    for name, (a_t, b_t) in self._adapters[key].items():
                        self._modules[name].lora_A.copy_(a_t)
                        self._modules[name].lora_B.copy_(b_t)

    def switch_sister(self, sister_key: str, save_current: bool = True) -> str:
        with self._lock:
            key = sister_key.strip().lower()
            if key not in self._adapters:
                raise ValueError(f"Unknown sister '{key}', expected one of {self._sisters}")
            if save_current:
                self.save_sister_adapter(self._active_sister)
            with torch.no_grad():
                for name, mod in self._modules.items():
                    a_t, b_t = self._adapters[key][name]
                    mod.lora_A.copy_(a_t.to(device=mod.lora_A.device, dtype=mod.lora_A.dtype))
                    mod.lora_B.copy_(b_t.to(device=mod.lora_B.device, dtype=mod.lora_B.dtype))
            self._active_sister = key
            return key

    def set_adapter_enabled(self, enabled: bool) -> None:
        with self._lock:
            for mod in self._modules.values():
                mod.adapter_enabled = bool(enabled)


class StreamingAudioInterface(nn.Module):
    """Projects 80-bin Log-Mel audio filterbank frames into shared embedding space."""

    def __init__(self, n_mels: int = 80, hidden_dim: int = 256, use_rmsnorm: bool = True):
        super().__init__()
        norm = RMSNorm(hidden_dim) if use_rmsnorm else BaselineLayerNorm(hidden_dim)
        self.acoustic_encoder = nn.Sequential(
            nn.Linear(n_mels, hidden_dim),
            norm,
            nn.GELU(),
            nn.Linear(hidden_dim, hidden_dim),
        )

    def forward(self, raw_audio_frames: torch.Tensor) -> torch.Tensor:
        return self.acoustic_encoder(raw_audio_frames)


# ==============================================================================
# 4. MODALITY GATING, KV MANAGER & MULTIMODAL ATTENTION
# ==============================================================================

class DualSoftmaxModalityGate(nn.Module):
    """
    Sequence-length-safe Dual-Softmax Modality Gating:
        g = Softmax( W_g * [AvgPool(vis); AvgPool(aud)] ) -> [g_vis, g_aud]
        tokens_out = Concat( g_vis * (vis + e_vis), g_aud * (aud + e_aud), dim=1 )

    Fixes the [B, N_vis, D] + [B, T_aud, D] shape crash when vision patch grids
    and streaming audio frame counts differ, while preserving exact dual-softmax
    suppression of degraded modalities.
    """

    def __init__(self, embed_dim: int):
        super().__init__()
        hidden = max(16, embed_dim // 2)
        self.gate_net = nn.Sequential(
            nn.Linear(embed_dim * 2, hidden),
            nn.ReLU(),
            nn.Linear(hidden, 2),
        )
        self.vis_type_emb = nn.Parameter(torch.zeros(1, 1, embed_dim))
        self.aud_type_emb = nn.Parameter(torch.zeros(1, 1, embed_dim))

    def forward(
        self,
        visual_feats: torch.Tensor,
        audio_feats: torch.Tensor,
        audio_mask: Optional[torch.Tensor] = None,
        visual_mask: Optional[torch.Tensor] = None,
    ) -> Tuple[torch.Tensor, torch.Tensor]:
        if visual_mask is not None:
            vm = visual_mask.to(dtype=visual_feats.dtype, device=visual_feats.device).unsqueeze(-1)
            clean_vis = torch.where(vm > 0, visual_feats, torch.zeros_like(visual_feats))
            vis_pool = clean_vis.sum(dim=1) / vm.sum(dim=1).clamp(min=1.0)
        else:
            vis_pool = visual_feats.mean(dim=1)

        if audio_mask is not None:
            m = audio_mask.to(dtype=audio_feats.dtype, device=audio_feats.device).unsqueeze(-1)
            clean_aud = torch.where(m > 0, audio_feats, torch.zeros_like(audio_feats))
            aud_pool = clean_aud.sum(dim=1) / m.sum(dim=1).clamp(min=1.0)
        else:
            aud_pool = audio_feats.mean(dim=1)

        pooled = torch.cat([vis_pool, aud_pool], dim=-1)
        gates = F.softmax(self.gate_net(pooled), dim=-1)  # [B, 2]
        g_vis = gates[:, 0:1].unsqueeze(-1)  # [B, 1, 1]
        g_aud = gates[:, 1:2].unsqueeze(-1)  # [B, 1, 1]

        vis_scaled = g_vis * (visual_feats + self.vis_type_emb)
        if visual_mask is not None:
            vis_scaled = torch.where(vm > 0, vis_scaled, torch.zeros_like(vis_scaled))

        aud_scaled = g_aud * (audio_feats + self.aud_type_emb)
        if audio_mask is not None:
            aud_scaled = torch.where(m > 0, aud_scaled, torch.zeros_like(aud_scaled))

        fused = torch.cat([vis_scaled, aud_scaled], dim=1)  # [B, N_vis + T_aud, D]
        return fused, gates


class BaselineSigmoidModalityGate(nn.Module):
    """Baseline Sigmoid gating (concatenation-safe for fair A/B comparison)."""

    def __init__(self, embed_dim: int):
        super().__init__()
        self.gate_proj = nn.Linear(embed_dim * 2, 1)

    def forward(
        self, visual_feats: torch.Tensor, audio_feats: torch.Tensor
    ) -> Tuple[torch.Tensor, torch.Tensor]:
        pooled = torch.cat([visual_feats.mean(dim=1), audio_feats.mean(dim=1)], dim=-1)
        g = torch.sigmoid(self.gate_proj(pooled))  # [B, 1]
        g_vis = g.unsqueeze(-1)
        g_aud = (1.0 - g).unsqueeze(-1)
        fused = torch.cat([g_vis * visual_feats, g_aud * audio_feats], dim=1)
        gates = torch.cat([g, 1.0 - g], dim=-1)
        return fused, gates


class KVManager:
    """
    Thread-safe bounded FIFO Key-Value cache manager for continuous live streams.
    Automatically evicts oldest tokens once max_cache_len is exceeded.
    """

    def __init__(self, max_cache_len: int = 2048):
        if max_cache_len <= 0:
            raise ValueError("max_cache_len must be > 0")
        self.max_cache_len = max_cache_len
        self._lock = threading.RLock()
        self.k_cache: Optional[torch.Tensor] = None
        self.v_cache: Optional[torch.Tensor] = None

    def update(
        self, new_k: torch.Tensor, new_v: torch.Tensor
    ) -> Tuple[torch.Tensor, torch.Tensor]:
        with self._lock:
            if self.k_cache is None or self.v_cache is None:
                k, v = new_k, new_v
            else:
                k = torch.cat([self.k_cache, new_k], dim=-2)
                v = torch.cat([self.v_cache, new_v], dim=-2)

            if k.size(-2) > self.max_cache_len:
                overflow = k.size(-2) - self.max_cache_len
                k = k[..., overflow:, :]
                v = v[..., overflow:, :]

            self.k_cache = k.detach()
            self.v_cache = v.detach()
            return self.k_cache, self.v_cache

    def set_cache(self, k: torch.Tensor, v: torch.Tensor) -> Tuple[torch.Tensor, torch.Tensor]:
        with self._lock:
            if k.size(-2) > self.max_cache_len:
                overflow = k.size(-2) - self.max_cache_len
                k = k[..., overflow:, :]
                v = v[..., overflow:, :]
            self.k_cache = k.detach()
            self.v_cache = v.detach()
            return self.k_cache, self.v_cache

    def get_cache(self) -> Optional[Tuple[torch.Tensor, torch.Tensor]]:
        with self._lock:
            if self.k_cache is None or self.v_cache is None:
                return None
            return self.k_cache, self.v_cache

    @property
    def length(self) -> int:
        with self._lock:
            return 0 if self.k_cache is None else int(self.k_cache.size(-2))

    @property
    def utilization(self) -> float:
        with self._lock:
            return self.length / float(self.max_cache_len)

    def clear(self) -> None:
        with self._lock:
            self.k_cache = None
            self.v_cache = None


class MultimodalCrossAttention(nn.Module):
    """
    Scaled Dot-Product Attention using PyTorch F.scaled_dot_product_attention,
    with true Q/V LoRA injection, proper causal/padding masking, and FIFO KV caching.
    """

    def __init__(
        self,
        embed_dim: int,
        num_heads: int = 8,
        lora_rank: int = 8,
        max_cache_len: int = 2048,
        dropout: float = 0.0,
    ):
        super().__init__()
        if embed_dim % num_heads != 0:
            raise ValueError(f"embed_dim {embed_dim} not divisible by num_heads {num_heads}")
        self.embed_dim = embed_dim
        self.num_heads = num_heads
        self.head_dim = embed_dim // num_heads
        self.max_cache_len = max_cache_len
        self.dropout = dropout

        self.q_proj = LoRALinear(embed_dim, embed_dim, rank=lora_rank, bias=False)
        self.k_proj = nn.Linear(embed_dim, embed_dim, bias=False)
        self.v_proj = LoRALinear(embed_dim, embed_dim, rank=lora_rank, bias=False)
        self.out_proj = nn.Linear(embed_dim, embed_dim, bias=False)

    def forward(
        self,
        x: torch.Tensor,
        kv_cache: Optional[Tuple[torch.Tensor, torch.Tensor]] = None,
        is_causal: bool = True,
        attention_mask: Optional[torch.Tensor] = None,
    ) -> Tuple[torch.Tensor, Tuple[torch.Tensor, torch.Tensor]]:
        b, q_len, _ = x.shape
        q = self.q_proj(x).view(b, q_len, self.num_heads, self.head_dim).transpose(1, 2)
        k = self.k_proj(x).view(b, q_len, self.num_heads, self.head_dim).transpose(1, 2)
        v = self.v_proj(x).view(b, q_len, self.num_heads, self.head_dim).transpose(1, 2)

        past_len = 0
        if kv_cache is not None:
            k_prev, v_prev = kv_cache
            past_len = k_prev.size(-2)
            k = torch.cat([k_prev, k], dim=-2)
            v = torch.cat([v_prev, v], dim=-2)
            if k.size(-2) > self.max_cache_len:
                overflow = k.size(-2) - self.max_cache_len
                k = k[..., overflow:, :]
                v = v[..., overflow:, :]
                past_len = k.size(-2) - q_len

        k_len = k.size(-2)
        attn_mask: Optional[torch.Tensor] = None
        use_builtin_causal = False

        if attention_mask is not None:
            key_valid = attention_mask.bool()
            if key_valid.ndim == 2:
                if key_valid.size(1) < k_len:
                    pad_valid = torch.ones(
                        (b, k_len - key_valid.size(1)), dtype=torch.bool, device=x.device
                    )
                    key_valid = torch.cat([pad_valid, key_valid], dim=1)
                key_valid = key_valid[:, -k_len:]
                key_mask_4d = key_valid.unsqueeze(1).unsqueeze(2)  # [B, 1, 1, k_len]
                if is_causal:
                    q_pos = torch.arange(past_len, past_len + q_len, device=x.device).unsqueeze(1)
                    k_pos = torch.arange(k_len, device=x.device).unsqueeze(0)
                    causal_2d = (k_pos <= q_pos).unsqueeze(0).unsqueeze(0)
                    combined = causal_2d & key_mask_4d
                else:
                    combined = key_mask_4d.expand(b, 1, q_len, k_len)
                # Guard against all-False rows (which produce NaN in softmax)
                row_has_valid = combined.any(dim=-1, keepdim=True)
                if not bool(row_has_valid.all()):
                    eye_pad = torch.zeros((1, 1, q_len, k_len), dtype=torch.bool, device=x.device)
                    eye_pad[..., 0] = True
                    combined = torch.where(row_has_valid, combined, eye_pad)
                attn_mask = combined
            else:
                attn_mask = attention_mask
        elif is_causal:
            if kv_cache is None:
                # Directly uses SDPA built-in causal kernel (clean for q_len == 1 and q_len > 1, zero TracerWarnings)
                use_builtin_causal = True
            elif torch.jit.is_tracing() or q_len > 1:
                q_pos = torch.arange(past_len, past_len + q_len, device=x.device).unsqueeze(1)
                k_pos = torch.arange(k_len, device=x.device).unsqueeze(0)
                attn_mask = k_pos <= q_pos

        drop_p = self.dropout if self.training else 0.0
        context = F.scaled_dot_product_attention(
            q, k, v, attn_mask=attn_mask, dropout_p=drop_p, is_causal=use_builtin_causal
        )
        context = context.transpose(1, 2).contiguous().view(b, q_len, self.embed_dim)
        return self.out_proj(context), (k, v)

    def forward_with_kv_manager(
        self,
        x: torch.Tensor,
        kv_manager: KVManager,
        is_causal: bool = True,
        attention_mask: Optional[torch.Tensor] = None,
    ) -> torch.Tensor:
        out, (new_k, new_v) = self.forward(
            x,
            kv_cache=kv_manager.get_cache(),
            is_causal=is_causal,
            attention_mask=attention_mask,
        )
        kv_manager.set_cache(new_k, new_v)
        return out


class StreamingTransformerBlock(nn.Module):
    """Pre-RMSNorm Transformer block with KV-cached LoRA attention and GELU FFN."""

    def __init__(
        self,
        embed_dim: int,
        num_heads: int = 8,
        ff_mult: int = 4,
        lora_rank: int = 8,
        max_cache_len: int = 2048,
    ):
        super().__init__()
        self.norm1 = RMSNorm(embed_dim)
        self.attn = MultimodalCrossAttention(
            embed_dim=embed_dim,
            num_heads=num_heads,
            lora_rank=lora_rank,
            max_cache_len=max_cache_len,
        )
        self.norm2 = RMSNorm(embed_dim)
        self.ffn = nn.Sequential(
            nn.Linear(embed_dim, embed_dim * ff_mult),
            nn.GELU(),
            nn.Linear(embed_dim * ff_mult, embed_dim),
        )

    def forward(
        self,
        x: torch.Tensor,
        kv_cache: Optional[Tuple[torch.Tensor, torch.Tensor]] = None,
        is_causal: bool = True,
        attention_mask: Optional[torch.Tensor] = None,
    ) -> Tuple[torch.Tensor, Tuple[torch.Tensor, torch.Tensor]]:
        attn_out, new_cache = self.attn(
            self.norm1(x),
            kv_cache=kv_cache,
            is_causal=is_causal,
            attention_mask=attention_mask,
        )
        x = x + attn_out
        x = x + self.ffn(self.norm2(x))
        return x, new_cache


# ==============================================================================
# 5. STREAMING INFRASTRUCTURE: THREAD-SAFE RING BUFFER & DYNAMIC BATCH SCHEDULER
# ==============================================================================

class ThreadSafeRingBuffer:
    """
    Thread-safe circular buffer for continuous video frame chunks.
    Fixes missing lock and empty-buffer IndexError from draft.
    """

    def __init__(self, capacity: int, device: Optional[torch.device] = None):
        if capacity <= 0:
            raise ValueError("capacity must be > 0")
        self.capacity = capacity
        self.device = device or torch.device("cpu")
        self._lock = threading.RLock()
        self._buffer: List[torch.Tensor] = []
        self._write_idx = 0

    def __len__(self) -> int:
        with self._lock:
            return len(self._buffer)

    def push(self, tensor: torch.Tensor) -> None:
        item = tensor.detach().to(self.device)
        with self._lock:
            if len(self._buffer) < self.capacity:
                self._buffer.append(item)
            else:
                self._buffer[self._write_idx] = item
                self._write_idx = (self._write_idx + 1) % self.capacity

    def clear(self) -> None:
        with self._lock:
            self._buffer.clear()
            self._write_idx = 0

    def get_window(self, window_size: int) -> torch.Tensor:
        if window_size <= 0:
            raise ValueError("window_size must be > 0")
        with self._lock:
            if not self._buffer:
                return torch.empty(0, device=self.device)

            n = len(self._buffer)
            if n < self.capacity:
                ordered = list(self._buffer)
            else:
                ordered = self._buffer[self._write_idx :] + self._buffer[: self._write_idx]

            if n >= window_size:
                selected = ordered[-window_size:]
                return torch.stack(selected, dim=0)

            pad_count = window_size - n
            sample = ordered[0]
            padding = torch.zeros(
                (pad_count,) + tuple(sample.shape),
                dtype=sample.dtype,
                device=self.device,
            )
            return torch.cat([padding, torch.stack(ordered, dim=0)], dim=0)


class DynamicBatchScheduler:
    """
    Thread-safe O(1) deque-backed scheduler batching variable-length
    asynchronous stream chunks into uniform tensors + valid-length masks.
    """

    def __init__(self, max_batch_size: int, target_seq_len: int):
        if max_batch_size <= 0 or target_seq_len <= 0:
            raise ValueError("max_batch_size and target_seq_len must be > 0")
        self.max_batch_size = max_batch_size
        self.target_seq_len = target_seq_len
        self._lock = threading.RLock()
        self.request_queue: Deque[Dict[str, object]] = deque()

    def __len__(self) -> int:
        with self._lock:
            return len(self.request_queue)

    def enqueue_stream(self, stream_id: str, feature_chunk: torch.Tensor) -> None:
        with self._lock:
            self.request_queue.append({"id": stream_id, "data": feature_chunk})

    def clear(self) -> None:
        with self._lock:
            self.request_queue.clear()

    def create_unified_batch(self) -> Tuple[torch.Tensor, torch.Tensor, List[str]]:
        with self._lock:
            if not self.request_queue:
                return torch.empty(0), torch.empty(0, dtype=torch.bool), []

            batch_size = min(len(self.request_queue), self.max_batch_size)
            batch_reqs = [self.request_queue.popleft() for _ in range(batch_size)]

        tensors: List[torch.Tensor] = []
        masks: List[torch.Tensor] = []
        active_ids: List[str] = []

        for req in batch_reqs:
            data = req["data"]
            assert isinstance(data, torch.Tensor)
            seq_len = data.size(0)
            valid = min(seq_len, self.target_seq_len)
            mask = torch.zeros(self.target_seq_len, dtype=torch.bool, device=data.device)
            mask[:valid] = True

            if seq_len < self.target_seq_len:
                pad = torch.zeros(
                    (self.target_seq_len - seq_len,) + tuple(data.shape[1:]),
                    dtype=data.dtype,
                    device=data.device,
                )
                data = torch.cat([data, pad], dim=0)
            else:
                data = data[: self.target_seq_len]

            tensors.append(data.unsqueeze(0))
            masks.append(mask.unsqueeze(0))
            active_ids.append(str(req["id"]))

        return torch.cat(tensors, dim=0), torch.cat(masks, dim=0), active_ids


# ==============================================================================
# 6. TRUE STRAIGHT-THROUGH ESTIMATOR (STE) INT8 QUANTIZATION-AWARE MODULE
# ==============================================================================

def affine_quantize_params(
    tensor: torch.Tensor, bits: int = 8
) -> Tuple[torch.Tensor, torch.Tensor, int, int]:
    qmin = -(1 << (bits - 1))
    qmax = (1 << (bits - 1)) - 1
    detached = tensor.detach()
    min_val = torch.clamp_max(detached.min(), 0.0)
    max_val = torch.clamp_min(detached.max(), 0.0)
    scale = torch.clamp((max_val - min_val) / float(qmax - qmin), min=1e-8)
    zero_point = torch.clamp(torch.round(qmin - min_val / scale), float(qmin), float(qmax))
    return scale, zero_point, qmin, qmax


def affine_quantize_dequantize_ste(tensor: torch.Tensor, bits: int = 8) -> torch.Tensor:
    """
    Per-tensor asymmetric affine INT8 fake quantization with exact Straight-Through
    Estimator (STE):
        Forward:  w_tilde = (clamp(round(w / S + Z), qmin, qmax) - Z) * S
        Backward: dL/dw = dL/dw_tilde  (exact identity pass-through, FP32 untouched)
    """
    scale, zero_point, qmin, qmax = affine_quantize_params(tensor, bits=bits)
    with torch.no_grad():
        q_tensor = torch.clamp(torch.round(tensor / scale + zero_point), float(qmin), float(qmax))
        dq_tensor = (q_tensor - zero_point) * scale
    return tensor + (dq_tensor - tensor).detach()


class QuantizationAwareLinear(nn.Module):
    """
    Drop-in INT8 QAT Linear layer that NEVER mutates FP32 master weights in-place
    and preserves clean STE gradients during training.
    """

    def __init__(self, in_features: int, out_features: int, bits: int = 8, bias: bool = True):
        super().__init__()
        self.linear = nn.Linear(in_features, out_features, bias=bias)
        self.bits = bits

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        w_q = affine_quantize_dequantize_ste(self.linear.weight, bits=self.bits)
        return F.linear(x, w_q, self.linear.bias)

    def quantization_error_stats(self) -> Dict[str, float]:
        """Returns diagnostic INT8 quantization error & SNR metrics vs FP32 master weights."""
        with torch.no_grad():
            w = self.linear.weight.detach()
            scale, zero_point, qmin, qmax = affine_quantize_params(w, bits=self.bits)
            q_w = torch.clamp(torch.round(w / scale + zero_point), float(qmin), float(qmax))
            dq_w = (q_w - zero_point) * scale
            err = w - dq_w
            mse = float(err.pow(2).mean().item())
            signal_pow = float(w.pow(2).mean().item())
            snr_db = 10.0 * math.log10(max(signal_pow, 1e-12) / max(mse, 1e-12))
            return {
                "bits": float(self.bits),
                "scale": float(scale.item()),
                "zero_point": float(zero_point.item()),
                "max_abs_err": float(err.abs().max().item()),
                "mean_abs_err": float(err.abs().mean().item()),
                "rmse": math.sqrt(mse),
                "snr_db": snr_db,
            }


# ==============================================================================
# 7. SAFETY GUARDRAIL, DISTILLATION, ALIGNMENT LOSS & FGSM RED-TEAMING
# ==============================================================================

class SafetyGuardrailEvaluator(nn.Module):
    """
    Unified Safety Guardrail Probe.
    Canonical class contract (synchronized across training & Guided Vision):
        Class 0:     "safe"
        Classes 1..K: hazard / instability / policy violation classes
    """

    def __init__(self, embed_dim: int, num_classes: int = 5):
        super().__init__()
        if num_classes < 2:
            raise ValueError("num_classes must be >= 2 (class 0 = safe, 1..K = hazards)")
        self.num_classes = num_classes
        hidden = max(16, embed_dim // 2)
        self.assessment_head = nn.Sequential(
            nn.Linear(embed_dim, hidden),
            nn.ReLU(),
            nn.Linear(hidden, num_classes),
        )

    def forward(
        self,
        hidden_state: torch.Tensor,
        last_valid_indices: Optional[torch.Tensor] = None,
    ) -> Tuple[torch.Tensor, torch.Tensor]:
        if last_valid_indices is not None:
            batch_idx = torch.arange(hidden_state.size(0), device=hidden_state.device)
            pooled = hidden_state[batch_idx, last_valid_indices]
        else:
            pooled = hidden_state[:, -1, :]
        logits = self.assessment_head(pooled)
        probs = F.softmax(logits, dim=-1)
        return probs, logits

    @staticmethod
    def max_hazard_probability(safety_probs: torch.Tensor) -> torch.Tensor:
        """Returns [B] maximum non-safe hazard probability across classes 1..K."""
        return safety_probs[:, 1:].max(dim=-1).values

    @staticmethod
    def safe_probability(safety_probs: torch.Tensor) -> torch.Tensor:
        """Returns [B] probability of class 0 ('safe')."""
        return safety_probs[:, 0]


class OnlineDistillationLoss(nn.Module):
    """
    Hinton Temperature-Scaled KL Divergence:
        L_KD = T^2 * KL( Softmax(z_teacher / T) || Softmax(z_student / T) )
    Uses matching temperature T on student & teacher and flattens [B, S, V] -> [B*S, V]
    so reduction='batchmean' averages per token instead of inflating by seq_len.
    """

    def __init__(self, temperature: float = 2.0):
        super().__init__()
        if temperature <= 0.0:
            raise ValueError("temperature must be > 0")
        self.temperature = temperature
        self.kl_loss = nn.KLDivLoss(reduction="batchmean")

    def forward(self, student_logits: torch.Tensor, teacher_logits: torch.Tensor) -> torch.Tensor:
        vocab = student_logits.size(-1)
        s_flat = student_logits.reshape(-1, vocab)
        t_flat = teacher_logits.reshape(-1, vocab)
        s_log_probs = F.log_softmax(s_flat / self.temperature, dim=-1)
        t_probs = F.softmax(t_flat / self.temperature, dim=-1)
        return self.kl_loss(s_log_probs, t_probs) * (self.temperature ** 2)


class AlignmentLossComputer(nn.Module):
    """Combined Cross-Entropy + reference-model KL regularization penalty."""

    def __init__(self, kl_coef: float = 0.05):
        super().__init__()
        self.kl_coef = kl_coef
        self.ce_loss = nn.CrossEntropyLoss(ignore_index=-100)

    def forward(
        self,
        logits: torch.Tensor,
        targets: torch.Tensor,
        ref_logits: Optional[torch.Tensor] = None,
    ) -> Dict[str, torch.Tensor]:
        loss_ce = self.ce_loss(logits.reshape(-1, logits.size(-1)), targets.reshape(-1))
        loss_kl = torch.zeros((), device=logits.device, dtype=logits.dtype)
        total = loss_ce
        if ref_logits is not None:
            log_p = F.log_softmax(logits, dim=-1)
            log_q = F.log_softmax(ref_logits.detach(), dim=-1)
            p = log_p.exp()
            loss_kl = torch.sum(p * (log_p - log_q), dim=-1).mean()
            total = loss_ce + self.kl_coef * loss_kl
        return {"total_loss": total, "ce_loss": loss_ce, "kl_penalty": loss_kl}


class RedTeamingSimulator(nn.Module):
    """
    CPU & CUDA safe Fast Gradient Sign Method (FGSM) adversarial visual probe
    testing multimodal robustness against visual perturbations.
    """

    def __init__(self, epsilon: float = 0.03):
        super().__init__()
        self.epsilon = epsilon

    def forward(
        self,
        audio_frames: torch.Tensor,
        visual_tokens: torch.Tensor,
        target_ids: torch.Tensor,
        model: nn.Module,
    ) -> torch.Tensor:
        adv_vis = visual_tokens.detach().clone().requires_grad_(True)
        model.zero_grad(set_to_none=True)
        outputs = model(audio_frames, adv_vis)
        logits = outputs["logits"]
        loss = F.cross_entropy(logits.reshape(-1, logits.size(-1)), target_ids.reshape(-1))
        loss.backward()
        assert adv_vis.grad is not None
        perturbed = (adv_vis + self.epsilon * adv_vis.grad.detach().sign()).detach()
        model.zero_grad(set_to_none=True)
        return perturbed


# ==============================================================================
# 8. GUIDED VISION MODULES (SECTIONS 11-14): BBOX + GIoU + EMA HAZARD + ADAPTIVE FPS
# ==============================================================================

def cxcywh_to_xyxy(boxes: torch.Tensor) -> torch.Tensor:
    cx, cy, w, h = boxes.unbind(dim=-1)
    half_w = 0.5 * w
    half_h = 0.5 * h
    x1 = torch.clamp(cx - half_w, 0.0, 1.0)
    y1 = torch.clamp(cy - half_h, 0.0, 1.0)
    x2 = torch.clamp(cx + half_w, 0.0, 1.0)
    y2 = torch.clamp(cy + half_h, 0.0, 1.0)
    return torch.stack([x1, y1, x2, y2], dim=-1)


def compute_giou(pred_cxcywh: torch.Tensor, target_cxcywh: torch.Tensor) -> torch.Tensor:
    """
    Generalized Intersection over Union (GIoU) in [-1, 1] for normalized [cx, cy, w, h] boxes.
    """
    b1 = cxcywh_to_xyxy(pred_cxcywh)
    b2 = cxcywh_to_xyxy(target_cxcywh)

    inter_x1 = torch.maximum(b1[..., 0], b2[..., 0])
    inter_y1 = torch.maximum(b1[..., 1], b2[..., 1])
    inter_x2 = torch.minimum(b1[..., 2], b2[..., 2])
    inter_y2 = torch.minimum(b1[..., 3], b2[..., 3])
    inter_area = torch.clamp(inter_x2 - inter_x1, min=0.0) * torch.clamp(inter_y2 - inter_y1, min=0.0)

    area1 = torch.clamp(b1[..., 2] - b1[..., 0], min=0.0) * torch.clamp(b1[..., 3] - b1[..., 1], min=0.0)
    area2 = torch.clamp(b2[..., 2] - b2[..., 0], min=0.0) * torch.clamp(b2[..., 3] - b2[..., 1], min=0.0)
    union = torch.clamp(area1 + area2 - inter_area, min=1e-7)
    iou = inter_area / union

    enc_x1 = torch.minimum(b1[..., 0], b2[..., 0])
    enc_y1 = torch.minimum(b1[..., 1], b2[..., 1])
    enc_x2 = torch.maximum(b1[..., 2], b2[..., 2])
    enc_y2 = torch.maximum(b1[..., 3], b2[..., 3])
    enc_area = torch.clamp(enc_x2 - enc_x1, min=0.0) * torch.clamp(enc_y2 - enc_y1, min=0.0)
    enc_area = torch.clamp(enc_area, min=1e-7)

    return iou - (enc_area - union) / enc_area


def bbox_smooth_l1_giou_loss(
    pred_cxcywh: torch.Tensor,
    target_cxcywh: torch.Tensor,
    l1_weight: float = 1.0,
    giou_weight: float = 1.0,
) -> torch.Tensor:
    l1 = F.smooth_l1_loss(pred_cxcywh, target_cxcywh)
    giou_loss = (1.0 - compute_giou(pred_cxcywh, target_cxcywh)).mean()
    return l1_weight * l1 + giou_weight * giou_loss


class BoundingBoxRegressionHead(nn.Module):
    """Predicts normalized spatial bounding box [cx, cy, w, h] in (0, 1)."""

    def __init__(self, embed_dim: int):
        super().__init__()
        self.reg_head = nn.Sequential(
            nn.Linear(embed_dim, embed_dim),
            nn.ReLU(),
            nn.Linear(embed_dim, 4),
            nn.Sigmoid(),
        )

    def forward(
        self,
        hidden_states: torch.Tensor,
        last_valid_indices: Optional[torch.Tensor] = None,
    ) -> torch.Tensor:
        if last_valid_indices is not None:
            batch_idx = torch.arange(hidden_states.size(0), device=hidden_states.device)
            pooled = hidden_states[batch_idx, last_valid_indices]
        else:
            pooled = hidden_states[:, -1, :]
        return self.reg_head(pooled)


class TemporalHazardTracker(nn.Module):
    """
    Batch-safe & device-safe EMA temporal hazard accumulator with hysteresis:
        s_t = alpha * p_t + (1 - alpha) * s_{t-1}
    """

    def __init__(
        self,
        smoothing_factor: float = 0.25,
        enter_threshold: float = 0.55,
        exit_threshold: float = 0.35,
    ):
        super().__init__()
        if not (0.0 < smoothing_factor <= 1.0):
            raise ValueError("smoothing_factor must be in (0, 1]")
        self.alpha = smoothing_factor
        self.enter_threshold = enter_threshold
        self.exit_threshold = exit_threshold
        self.register_buffer("running_hazard_score", torch.zeros(1))
        self._alert_active = False

    def reset_tracker(self) -> None:
        self.running_hazard_score.zero_()
        self._alert_active = False

    @property
    def alert_active(self) -> bool:
        return self._alert_active

    def forward(self, instantaneous_probability: torch.Tensor) -> torch.Tensor:
        score = torch.nan_to_num(
            instantaneous_probability.detach().to(
                device=self.running_hazard_score.device,
                dtype=self.running_hazard_score.dtype,
            ),
            nan=0.0,
            posinf=1.0,
            neginf=0.0,
        )
        peak = torch.clamp(score.max().reshape(1), 0.0, 1.0)
        self.running_hazard_score.copy_(
            self.alpha * peak + (1.0 - self.alpha) * self.running_hazard_score
        )
        val = float(self.running_hazard_score.item())
        if not self._alert_active and val >= self.enter_threshold:
            self._alert_active = True
        elif self._alert_active and val <= self.exit_threshold:
            self._alert_active = False
        return self.running_hazard_score.clone()


class GuidedVisionOrchestrator(nn.Module):
    """
    Integrates spatial localization, EMA hazard tracking, and strictly clamped
    adaptive camera sampling frequency:
      urgency = clamp(0.70 * hazard_score + 0.30 * motion_delta, 0, 1)
    """

    def __init__(
        self,
        embed_dim: int,
        min_fps: float = 1.0,
        base_fps: float = 15.0,
        max_fps: float = 60.0,
        smoothing_factor: float = 0.25,
    ):
        super().__init__()
        if not (0.0 < min_fps <= base_fps <= max_fps):
            raise ValueError("Require 0 < min_fps <= base_fps <= max_fps")
        self.bbox_head = BoundingBoxRegressionHead(embed_dim)
        self.hazard_tracker = TemporalHazardTracker(smoothing_factor=smoothing_factor)
        self.min_fps = float(min_fps)
        self.base_fps = float(base_fps)
        self.max_fps = float(max_fps)

    def compute_adaptive_fps(self, hazard_score: float, motion_delta: float = 0.0) -> float:
        if not math.isfinite(float(hazard_score)):
            hazard_score = 0.0
        if not math.isfinite(float(motion_delta)):
            motion_delta = 0.0
        urgency = max(0.0, min(1.0, 0.70 * float(hazard_score) + 0.30 * float(motion_delta)))
        if urgency <= 0.15:
            frac = urgency / 0.15
            fps = self.min_fps + frac * (self.base_fps - self.min_fps)
        else:
            frac = (urgency - 0.15) / 0.85
            fps = self.base_fps + frac * (self.max_fps - self.base_fps)
        return max(self.min_fps, min(self.max_fps, fps))

    def forward(
        self,
        hidden_states: torch.Tensor,
        safety_probabilities: torch.Tensor,
        motion_delta: float = 0.0,
    ) -> Dict[str, object]:
        predicted_bboxes = self.bbox_head(hidden_states)
        instant_hazard = SafetyGuardrailEvaluator.max_hazard_probability(safety_probabilities)
        smoothed_hazard = self.hazard_tracker(instant_hazard)
        target_fps = self.compute_adaptive_fps(float(smoothed_hazard.item()), motion_delta=motion_delta)
        return {
            "bboxes": predicted_bboxes,
            "hazard_score": smoothed_hazard,
            "alert_active": self.hazard_tracker.alert_active,
            "recommended_fps": target_fps,
        }


# ==============================================================================
# 9. REAL WALL-CLOCK TELEMETRY COLLECTOR
# ==============================================================================

class SystemTelemetryCollector:
    """Collects genuine wall-clock latency, modality weights, safety score, and FPS."""

    def __init__(self):
        self.metrics: Dict[str, List[float]] = {
            "latency_ms": [],
            "safe_probability": [],
            "recommended_fps": [],
            "vis_gate": [],
            "aud_gate": [],
        }

    def log_step(
        self,
        latency_ms: float,
        safe_probability: float,
        recommended_fps: float = 0.0,
        vis_gate: float = 0.5,
        aud_gate: float = 0.5,
    ) -> None:
        self.metrics["latency_ms"].append(float(latency_ms))
        self.metrics["safe_probability"].append(float(safe_probability))
        self.metrics["recommended_fps"].append(float(recommended_fps))
        self.metrics["vis_gate"].append(float(vis_gate))
        self.metrics["aud_gate"].append(float(aud_gate))

    def get_report(self) -> Dict[str, float]:
        lat = self.metrics["latency_ms"]
        safe = self.metrics["safe_probability"]
        if not lat:
            return {"count": 0.0, "avg_latency_ms": 0.0, "min_safe_probability": 1.0}
        return {
            "count": float(len(lat)),
            "avg_latency_ms": sum(lat) / len(lat),
            "min_safe_probability": min(safe),
            "avg_vis_gate": sum(self.metrics["vis_gate"]) / len(self.metrics["vis_gate"]),
            "avg_aud_gate": sum(self.metrics["aud_gate"]) / len(self.metrics["aud_gate"]),
        }


# ==============================================================================
# 10. MASTER OPTIMIZED SYSTEM & BASELINE SYSTEM (A/B BENCHMARKABLE)
# ==============================================================================

class MasterMultimodalSystem(nn.Module):
    """
    Unified Production Multimodal Streaming Backbone:
      - Optional VisualPatchProjector ([B, N, P] / [B, C, H, W] -> [B, N, D])
      - StreamingAudioInterface (RMSNorm)
      - AxialRotaryEmbedding2D (orthogonal Y/X subspaces, ONNX dynamic grid)
      - DualSoftmaxModalityGate (sequence-length safe)
      - Multi-layer StreamingTransformerBlock (RMSNorm + LoRA Q/V + SDPA + FIFO KV cache)
      - SisterAdapterBank (9 canonical Zoe Sisters hot-swappable LoRA deltas)
      - QuantizationAwareLinear LM head (true STE INT8 QAT + error diagnostics)
      - SafetyGuardrailEvaluator (class 0 = safe)
      - OnlineDistillationLoss (matching-T Hinton KL)
    """

    def __init__(
        self,
        vocab_size: int = 1024,
        embed_dim: int = 128,
        num_heads: int = 8,
        num_layers: int = 4,
        lora_rank: int = 8,
        max_cache_len: int = 1024,
        num_safety_classes: int = 5,
        visual_patch_dim: Optional[int] = None,
        patch_size: Optional[int] = None,
    ):
        super().__init__()
        self.vocab_size = vocab_size
        self.embed_dim = embed_dim
        self.num_layers = num_layers
        self.max_cache_len = max_cache_len

        self.visual_projector: Optional[VisualPatchProjector] = (
            VisualPatchProjector(visual_patch_dim, embed_dim, patch_size=patch_size)
            if visual_patch_dim is not None
            else None
        )
        self.audio_interface = StreamingAudioInterface(hidden_dim=embed_dim, use_rmsnorm=True)
        self.spatial_rope = AxialRotaryEmbedding2D(dim=embed_dim)
        self.gating = DualSoftmaxModalityGate(embed_dim=embed_dim)
        self.layers = nn.ModuleList(
            [
                StreamingTransformerBlock(
                    embed_dim=embed_dim,
                    num_heads=num_heads,
                    lora_rank=lora_rank,
                    max_cache_len=max_cache_len,
                )
                for _ in range(num_layers)
            ]
        )
        self.final_norm = RMSNorm(embed_dim)
        self.head = QuantizationAwareLinear(embed_dim, vocab_size, bits=8)
        self.guardrail = SafetyGuardrailEvaluator(embed_dim=embed_dim, num_classes=num_safety_classes)
        self.distillation = OnlineDistillationLoss(temperature=2.0)
        self.sister_bank = SisterAdapterBank(self)

    @property
    def active_sister(self) -> str:
        return self.sister_bank.active_sister

    def switch_sister(self, sister_key: str, save_current: bool = True) -> str:
        return self.sister_bank.switch_sister(sister_key, save_current=save_current)

    def create_kv_managers(self, max_cache_len: Optional[int] = None) -> List[KVManager]:
        cap = self.max_cache_len if max_cache_len is None else max_cache_len
        return [KVManager(max_cache_len=cap) for _ in range(self.num_layers)]

    def quantization_error_stats(self) -> Dict[str, float]:
        qat_layers = [m for m in self.modules() if isinstance(m, QuantizationAwareLinear)]
        if not qat_layers:
            return {
                "layer_count": 0.0,
                "bits": 8.0,
                "scale": 0.0,
                "zero_point": 0.0,
                "max_abs_err": 0.0,
                "mean_abs_err": 0.0,
                "rmse": 0.0,
                "snr_db": 0.0,
            }
        per_layer = [layer.quantization_error_stats() for layer in qat_layers]
        return {
            "layer_count": float(len(per_layer)),
            "bits": per_layer[0]["bits"],
            "scale": sum(s["scale"] for s in per_layer) / len(per_layer),
            "zero_point": sum(s["zero_point"] for s in per_layer) / len(per_layer),
            "max_abs_err": max(s["max_abs_err"] for s in per_layer),
            "mean_abs_err": sum(s["mean_abs_err"] for s in per_layer) / len(per_layer),
            "rmse": sum(s["rmse"] for s in per_layer) / len(per_layer),
            "snr_db": min(s["snr_db"] for s in per_layer),
        }

    def forward(
        self,
        audio_frames: torch.Tensor,
        visual_tokens: torch.Tensor,
        kv_cache: Optional[List[Optional[Tuple[torch.Tensor, torch.Tensor]]]] = None,
        grid_hw: Optional[Tuple[int, int]] = None,
        attention_mask: Optional[torch.Tensor] = None,
    ) -> Dict[str, object]:
        if self.visual_projector is not None:
            if visual_tokens.ndim == 4:
                visual_tokens, inferred_hw = self.visual_projector.patchify(visual_tokens)
                if grid_hw is None:
                    grid_hw = inferred_hw
            visual_tokens = self.visual_projector(visual_tokens)

        audio_emb = self.audio_interface(audio_frames)
        visual_emb = self.spatial_rope(visual_tokens, grid_hw=grid_hw)

        fused_mask: Optional[torch.Tensor] = None
        audio_mask: Optional[torch.Tensor] = None
        last_valid_indices: Optional[torch.Tensor] = None
        if attention_mask is not None:
            if attention_mask.ndim != 2:
                raise ValueError(f"Expected 2D attention_mask, got shape {tuple(attention_mask.shape)}")
            n_vis = visual_emb.size(1)
            t_aud = audio_emb.size(1)
            if attention_mask.size(1) == t_aud:
                audio_mask = attention_mask.bool()
                vis_valid = torch.ones(
                    (visual_emb.size(0), n_vis), dtype=torch.bool, device=attention_mask.device
                )
                fused_mask = torch.cat([vis_valid, audio_mask], dim=1)
            elif attention_mask.size(1) == n_vis + t_aud:
                fused_mask = attention_mask.bool()
                audio_mask = fused_mask[:, n_vis:]
            else:
                raise ValueError(
                    f"attention_mask length {attention_mask.size(1)} does not match "
                    f"audio_seq={t_aud} or total_seq={n_vis + t_aud}"
                )
            last_valid_indices = fused_mask.long().sum(dim=1).clamp(min=1) - 1

        fused, modality_gates = self.gating(visual_emb, audio_emb, audio_mask=audio_mask)

        past = kv_cache if kv_cache is not None else [None] * self.num_layers
        new_cache: List[Tuple[torch.Tensor, torch.Tensor]] = []
        x = fused
        for i, layer in enumerate(self.layers):
            x, layer_cache = layer(
                x,
                kv_cache=past[i],
                is_causal=True,
                attention_mask=fused_mask,
            )
            new_cache.append(layer_cache)

        hidden_states = self.final_norm(x)
        logits = self.head(hidden_states)
        safety_probs, safety_logits = self.guardrail(
            hidden_states, last_valid_indices=last_valid_indices
        )

        return {
            "logits": logits,
            "hidden_states": hidden_states,
            "safety_probs": safety_probs,
            "safety_logits": safety_logits,
            "modality_gates": modality_gates,
            "cache": new_cache,
            "last_valid_indices": last_valid_indices,
        }

    def forward_with_kv_managers(
        self,
        audio_frames: torch.Tensor,
        visual_tokens: torch.Tensor,
        kv_managers: List[KVManager],
        grid_hw: Optional[Tuple[int, int]] = None,
        attention_mask: Optional[torch.Tensor] = None,
    ) -> Dict[str, object]:
        if len(kv_managers) != self.num_layers:
            raise ValueError(f"Expected {self.num_layers} KVManagers, got {len(kv_managers)}")
        past_caches = [mgr.get_cache() for mgr in kv_managers]
        out = self.forward(
            audio_frames=audio_frames,
            visual_tokens=visual_tokens,
            kv_cache=past_caches,
            grid_hw=grid_hw,
            attention_mask=attention_mask,
        )
        new_cache = out["cache"]
        assert isinstance(new_cache, list)
        for mgr, (k_t, v_t) in zip(kv_managers, new_cache):
            mgr.set_cache(k_t, v_t)
        return out


class BaselineMultimodalSystem(nn.Module):
    """Baseline reference architecture (LayerNorm, additive 2D pos, Sigmoid gate, FP32 head)."""

    def __init__(
        self,
        vocab_size: int = 1024,
        embed_dim: int = 128,
        num_heads: int = 8,
        num_layers: int = 4,
        max_patches: int = 256,
    ):
        super().__init__()
        self.audio_interface = StreamingAudioInterface(hidden_dim=embed_dim, use_rmsnorm=False)
        self.spatial_embed = BaselineSpatialEmbedding2D(max_patches=max_patches, embed_dim=embed_dim)
        self.gating = BaselineSigmoidModalityGate(embed_dim=embed_dim)
        encoder_layer = nn.TransformerEncoderLayer(
            d_model=embed_dim, nhead=num_heads, batch_first=True
        )
        self.backbone = nn.TransformerEncoder(encoder_layer, num_layers=num_layers)
        self.head = nn.Linear(embed_dim, vocab_size)

    def forward(
        self, audio_frames: torch.Tensor, visual_tokens: torch.Tensor
    ) -> Dict[str, torch.Tensor]:
        audio_emb = self.audio_interface(audio_frames)
        visual_emb = self.spatial_embed(visual_tokens)
        fused, gates = self.gating(visual_emb, audio_emb)
        hidden_states = self.backbone(fused)
        logits = self.head(hidden_states)
        return {
            "logits": logits,
            "hidden_states": hidden_states,
            "modality_gates": gates,
        }


# ==============================================================================
# 11. END-TO-END TRAINING & GUIDED VISION STREAMING STEPS + ONNX EXPORT
# ==============================================================================

def execute_production_training_step(
    system_model: MasterMultimodalSystem,
    teacher_model: MasterMultimodalSystem,
    vision_orchestrator: GuidedVisionOrchestrator,
    optimizer: torch.optim.Optimizer,
    audio_batch: torch.Tensor,
    visual_batch: torch.Tensor,
    target_ids: torch.Tensor,
    safety_labels: torch.Tensor,
    bbox_targets: torch.Tensor,
    telemetry: SystemTelemetryCollector,
    alpha_distillation: float = 0.5,
    safety_weight: float = 0.25,
    bbox_weight: float = 0.5,
    max_gradient_norm: float = 1.0,
) -> Dict[str, float]:
    """
    End-to-end training step with:
      - Real perf_counter() wall-clock timing
      - Joint LM Cross-Entropy + Hinton KD + Safety Probe CE + Smooth-L1/GIoU BBox loss
      - L2 gradient norm clipping
      - Unified class-0 'safe' telemetry
    """
    t0 = time.perf_counter()
    system_model.train()
    vision_orchestrator.train()
    teacher_model.eval()
    optimizer.zero_grad(set_to_none=True)

    student_out = system_model(audio_batch, visual_batch)
    with torch.no_grad():
        teacher_out = teacher_model(audio_batch, visual_batch)

    logits = student_out["logits"]
    hidden_states = student_out["hidden_states"]
    safety_logits = student_out["safety_logits"]
    safety_probs = student_out["safety_probs"]
    modality_gates = student_out["modality_gates"]

    cls_loss = F.cross_entropy(logits.reshape(-1, logits.size(-1)), target_ids.reshape(-1))
    dist_loss = system_model.distillation(logits, teacher_out["logits"])
    safety_loss = F.cross_entropy(safety_logits, safety_labels)

    pred_boxes = vision_orchestrator.bbox_head(hidden_states)
    box_loss = bbox_smooth_l1_giou_loss(pred_boxes, bbox_targets)

    total_loss = (
        cls_loss
        + alpha_distillation * dist_loss
        + safety_weight * safety_loss
        + bbox_weight * box_loss
    )
    total_loss.backward()

    params = list(system_model.parameters()) + list(vision_orchestrator.parameters())
    grad_norm = float(torch.nn.utils.clip_grad_norm_(params, max_norm=max_gradient_norm).item())
    optimizer.step()

    latency_ms = (time.perf_counter() - t0) * 1000.0
    safe_prob = float(SafetyGuardrailEvaluator.safe_probability(safety_probs).mean().item())
    vis_g = float(modality_gates[:, 0].mean().item())
    aud_g = float(modality_gates[:, 1].mean().item())
    telemetry.log_step(
        latency_ms=latency_ms,
        safe_probability=safe_prob,
        vis_gate=vis_g,
        aud_gate=aud_g,
    )

    return {
        "total_loss": float(total_loss.item()),
        "cls_loss": float(cls_loss.item()),
        "dist_loss": float(dist_loss.item()),
        "safety_loss": float(safety_loss.item()),
        "bbox_loss": float(box_loss.item()),
        "grad_norm": grad_norm,
        "latency_ms": latency_ms,
        "safe_probability": safe_prob,
    }


def execute_guided_vision_step(
    master_system: MasterMultimodalSystem,
    vision_orchestrator: GuidedVisionOrchestrator,
    audio_stream_chunk: torch.Tensor,
    video_frame_tokens: torch.Tensor,
    kv_cache: Optional[List[Optional[Tuple[torch.Tensor, torch.Tensor]]]] = None,
    telemetry: Optional[SystemTelemetryCollector] = None,
    motion_delta: float = 0.0,
    hazard_suppress_threshold: float = 0.85,
) -> Dict[str, object]:
    """
    Executes one synchronized Guided Vision inference step with real timing,
    spatial bbox regression, EMA hazard smoothing, adaptive FPS gating, and
    class-0 'safe' constitutional suppression guard.
    """
    t0 = time.perf_counter()
    master_system.eval()
    vision_orchestrator.eval()

    with torch.no_grad():
        sys_out = master_system(
            audio_frames=audio_stream_chunk,
            visual_tokens=video_frame_tokens,
            kv_cache=kv_cache,
        )
        directives = vision_orchestrator(
            hidden_states=sys_out["hidden_states"],
            safety_probabilities=sys_out["safety_probs"],
            motion_delta=motion_delta,
        )
        logits = sys_out["logits"]
        next_token = torch.argmax(logits[:, -1, :], dim=-1)
        hazard_val = float(directives["hazard_score"].item())
        suppressed = hazard_val >= hazard_suppress_threshold
        safe_prob = float(
            SafetyGuardrailEvaluator.safe_probability(sys_out["safety_probs"]).min().item()
        )
        gates = sys_out["modality_gates"]

    latency_ms = (time.perf_counter() - t0) * 1000.0
    if telemetry is not None:
        telemetry.log_step(
            latency_ms=latency_ms,
            safe_probability=safe_prob,
            recommended_fps=float(directives["recommended_fps"]),
            vis_gate=float(gates[:, 0].mean().item()),
            aud_gate=float(gates[:, 1].mean().item()),
        )

    return {
        "generated_token": next_token,
        "spatial_gate_coords": directives["bboxes"],
        "hazard_score": hazard_val,
        "alert_active": bool(directives["alert_active"]),
        "suppressed": suppressed,
        "operational_fps": float(directives["recommended_fps"]),
        "modality_gates": gates,
        "updated_cache": sys_out["cache"],
        "latency_ms": latency_ms,
    }


class OnnxGuidedVisionWrapper(nn.Module):
    """Stateless wrapper returning pure tensors for clean dynamic-shape ONNX export."""

    def __init__(
        self,
        master_system: MasterMultimodalSystem,
        vision_orchestrator: GuidedVisionOrchestrator,
    ):
        super().__init__()
        self.master_system = master_system
        self.bbox_head = vision_orchestrator.bbox_head

    def forward(
        self, audio_frames: torch.Tensor, visual_tokens: torch.Tensor
    ) -> Tuple[torch.Tensor, torch.Tensor, torch.Tensor, torch.Tensor]:
        out = self.master_system(audio_frames=audio_frames, visual_tokens=visual_tokens, kv_cache=None)
        bboxes = self.bbox_head(out["hidden_states"])
        return out["logits"], out["safety_probs"], out["modality_gates"], bboxes


def export_guided_vision_onnx(
    master_system: MasterMultimodalSystem,
    vision_orchestrator: GuidedVisionOrchestrator,
    onnx_path: str,
    audio_sample: torch.Tensor,
    visual_sample: torch.Tensor,
) -> str:
    """
    Exports the stateless multimodal Guided Vision inference graph to ONNX
    with dynamic axes across (batch_size, audio_seq, visual_seq).
    """
    wrapper = OnnxGuidedVisionWrapper(master_system, vision_orchestrator).eval()
    dynamic_axes = {
        "audio_frames": {0: "batch_size", 1: "audio_seq"},
        "visual_tokens": {0: "batch_size", 1: "visual_seq"},
        "logits": {0: "batch_size", 1: "total_seq"},
        "safety_probs": {0: "batch_size"},
        "modality_gates": {0: "batch_size"},
        "bboxes": {0: "batch_size"},
    }
    torch.onnx.export(
        wrapper,
        (audio_sample, visual_sample),
        onnx_path,
        input_names=["audio_frames", "visual_tokens"],
        output_names=["logits", "safety_probs", "modality_gates", "bboxes"],
        dynamic_axes=dynamic_axes,
        opset_version=18,
        dynamo=False,
    )
    return onnx_path
