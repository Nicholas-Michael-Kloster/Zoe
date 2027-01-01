"""Differentiable PyTorch Bio-Helix Exon Splicing & Cooperative Adapter (Cycle 28).

Implements real backpropagation-trainable Bio-Helix spliced orthogonal butterfly
adapters attached directly to frozen L0 LLM hidden states (zero L0 germline drift):
  - Theorem B49: Cayley-orthogonal cyclic-shift butterfly stages (exact norm &
    gradient isometry ||grad_x|| == ||grad_y||, full matrix rank d vs rank r LoRA,
    zero-init skip gamma=0 => 0.0 initial D_JS drift).
  - Theorem B50: Quaternary (m=4) cooperative helper pathways regularized by
    Divisive Lateral Inhibition against Counterexample F20 exon clone collapse,
    with Hill n_H=3 cooperativity gating and inference-time knockout testing.
  - Apples-to-apples parameter-matched baselines: Standard LoRA, Unbraided
    Kronecker (testing F19 on real LLM activations), and Unregularized Bio-Helix
    (testing F20 clone collapse without lateral inhibition).

Constitutional invariants:
  advisory_only=True, clinical_action_authorized=False, cure_claim=False,
  wet_lab_validation_required=True, sentience_claimed=False,
  zoe_clone_claimed=False, l5_agi_qualified=False.
"""
from __future__ import annotations

import math
from typing import Any

import torch
import torch.nn as nn
import torch.nn.functional as F

CONSTITUTIONAL = {
    "advisory_only": True,
    "clinical_action_authorized": False,
    "cure_claim": False,
    "wet_lab_validation_required": True,
    "sentience_claimed": False,
    "zoe_clone_claimed": False,
    "l5_agi_qualified": False,
    "tokens_used": 0,
}


def factorize_radices(d: int) -> tuple[int, ...]:
    """Return clean Bio-Helix cyclic butterfly radices whose product equals d."""
    if d == 4096:
        return (8, 8, 8, 8)
    if d == 896:
        return (8, 8, 14)
    if d == 1536:
        return (8, 8, 8, 3)
    if d == 576:
        return (8, 8, 9)
    if d == 2048:
        return (8, 8, 8, 4)
    if d == 512:
        return (8, 8, 8)
    if d == 64:
        return (8, 8)
    # General fallback: pull factors of 8, then 4, then 2
    rem = int(d)
    rads: list[int] = []
    for base in (8, 4, 2):
        while rem % base == 0 and rem // base >= 2 and len(rads) < 3:
            rads.append(base)
            rem //= base
    if rem > 1:
        rads.append(rem)
    return tuple(rads)


def _cayley_orthogonal(raw: torch.Tensor) -> torch.Tensor:
    """Map arbitrary (..., r, r) parameter tensor to exact orthogonal G = (I - A)(I + A)^{-1}."""
    r = raw.shape[-1]
    skew = 0.5 * (raw - raw.transpose(-1, -2))
    eye = torch.eye(r, device=raw.device, dtype=raw.dtype)
    # Solve (I + A) G^T = (I - A)^T  <=>  G = (I - A)(I + A)^{-1}
    # Since A is skew-symmetric, (I + A) is always nonsingular (eigenvalues 1 +- i*lambda).
    return torch.linalg.solve(eye + skew, eye - skew)


class BioHelixSplicedPathway(nn.Module):
    """Single full-rank K-stage Cayley-orthogonal cyclic-shift butterfly exon pathway.

    Every stage s applies d/r_s independent orthogonal r_s x r_s gauge blocks followed
    by the cyclic axis-shift permutation Pi_{r_s}, giving exact activation & gradient
    isometry (Theorem B49) and full matrix rank d while storing only sum_s d * r_s
    (actually sum_s d * r_s / 2 skew degrees of freedom) parameters.
    """

    def __init__(self, d_model: int, radices: tuple[int, ...] | None = None, init_scale: float = 0.05) -> None:
        super().__init__()
        self.d_model = int(d_model)
        self.radices = tuple(radices) if radices is not None else factorize_radices(self.d_model)
        prod = 1
        for r in self.radices:
            prod *= r
        if prod != self.d_model:
            raise ValueError(f"Product of radices {self.radices} ({prod}) != d_model ({self.d_model})")

        # Store only strict upper-triangular skew parameters per block so param count is minimal & exact
        self.stage_params = nn.ParameterList()
        self._triu_indices: list[tuple[torch.Tensor, torch.Tensor]] = []
        for r in self.radices:
            n_blocks = self.d_model // r
            n_dof = (r * (r - 1)) // 2
            p = nn.Parameter(torch.randn(n_blocks, n_dof) * init_scale)
            self.stage_params.append(p)
            idx = torch.triu_indices(r, r, offset=1)
            self._triu_indices.append((idx[0], idx[1]))

    def _stage_orthogonal_blocks(self, stage_idx: int) -> torch.Tensor:
        r = self.radices[stage_idx]
        p = self.stage_params[stage_idx]
        n_blocks = p.shape[0]
        skew = p.new_zeros((n_blocks, r, r))
        i_idx, j_idx = self._triu_indices[stage_idx]
        skew[:, i_idx, j_idx] = p
        skew[:, j_idx, i_idx] = -p
        eye = torch.eye(r, device=p.device, dtype=p.dtype).unsqueeze(0)
        return torch.linalg.solve(eye + skew, eye - skew)

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        """Apply K cyclic-shift orthogonal butterfly stages to x of shape (..., d_model)."""
        orig_shape = x.shape
        h = x.reshape(-1, self.d_model)
        bsz = h.shape[0]
        for s, r in enumerate(self.radices):
            n_blocks = self.d_model // r
            G = self._stage_orthogonal_blocks(s)  # (n_blocks, r, r)
            # Reshape into (bsz, n_blocks, r), multiply each block by G[b]
            hb = h.view(bsz, n_blocks, r)
            hb = torch.einsum("bnj,nij->bni", hb, G)
            # Cyclic axis-shift permutation Pi_r: (n_blocks, r) -> (r, n_blocks)
            h = hb.transpose(1, 2).contiguous().view(bsz, self.d_model)
        return h.view(orig_shape)

    def materialize_dense(self) -> torch.Tensor:
        """Materialize exact d x d matrix (only for small/oracle parity checks)."""
        eye = torch.eye(self.d_model, device=self.stage_params[0].device, dtype=self.stage_params[0].dtype)
        # Column j of W is forward(e_j), so forward(I).T == W
        return self.forward(eye).T


class CooperativeBioHelixAdapter(nn.Module):
    """Quaternary (m=4) Cooperative Bio-Helix Exon Adapter for frozen L0 LLM hidden states.

    Combines m full-rank spliced butterfly exon pathways with:
      - Zero-initialized residual scale gamma (0.0 initial D_JS drift from L0).
      - Hill cooperativity (n_H = 3) pathway gating conditioned on input hidden state.
      - Divisive Lateral Inhibition weighting + repulsive diversity penalty (Theorem B50)
        preventing Counterexample F20 clone collapse (rho -> 1).
      - Optional inference-time knockout_idx to measure real Genetic Canalization (Q4 -> Q3).
    """

    def __init__(
        self,
        d_model: int,
        *,
        num_helpers: int = 4,
        radices: tuple[int, ...] | None = None,
        alpha_inh: float = 2.0,
        hill_k: float = 0.50,
        use_lateral_inhibition: bool = True,
        exon_dropout_p: float = 0.0,
        init_scale: float = 0.08,
    ) -> None:
        super().__init__()
        self.d_model = int(d_model)
        self.num_helpers = int(num_helpers)
        self.alpha_inh = float(alpha_inh)
        self.hill_k = float(hill_k)
        self.use_lateral_inhibition = bool(use_lateral_inhibition)
        self.exon_dropout_p = max(0.0, min(0.75, float(exon_dropout_p)))

        self.helpers = nn.ModuleList(
            [BioHelixSplicedPathway(self.d_model, radices=radices, init_scale=init_scale) for _ in range(self.num_helpers)]
        )
        # Lightweight Hill n_H=3 sensory gate over hidden state
        self.gate_proj = nn.Linear(self.d_model, self.num_helpers, bias=True)
        nn.init.normal_(self.gate_proj.weight, std=0.02)
        nn.init.constant_(self.gate_proj.bias, 0.5)

        # Learned per-helper residual amplitude initialized at 0 => exact 0.0 L0 drift at step 0
        self.gamma = nn.Parameter(torch.zeros(self.num_helpers))

    def forward(
        self,
        h0: torch.Tensor,
        *,
        knockout_idx: int | None = None,
        return_telemetry: bool = False,
    ) -> torch.Tensor | tuple[torch.Tensor, dict[str, Any]]:
        # Compute each helper's orthogonal residual delta_a = H_a(h0) - h0
        deltas = [helper(h0) - h0 for helper in self.helpers]  # list of (B, d)
        stacked = torch.stack(deltas, dim=1)  # (B, m, d)

        # Hill cooperativity n_H = 3 activation s_a = sigmoid(gate_proj(h0)) -> s^3 / (K^3 + s^3)
        s_raw = torch.sigmoid(self.gate_proj(h0))  # (B, m)
        k3 = self.hill_k ** 3
        hill_w = (s_raw ** 3) / (k3 + s_raw ** 3 + 1e-8)  # (B, m)

        # Pairwise positive cosine similarity across helper deltas (batch-averaged for stable inhibition)
        # Normalize over feature dimension d
        normed = F.normalize(stacked, p=2, dim=-1, eps=1e-8)  # (B, m, d)
        cos_mat = torch.einsum("bmd,bnd->bmn", normed, normed)  # (B, m, m)
        eye_m = torch.eye(self.num_helpers, device=h0.device, dtype=h0.dtype).unsqueeze(0)
        off_diag_pos = F.relu(cos_mat * (1.0 - eye_m))  # (B, m, m)

        # Theorem B50: Divisive Lateral Inhibition weights & repulsive diversity loss
        if self.use_lateral_inhibition:
            inhib_term = torch.einsum("bmn,bn->bm", off_diag_pos, hill_w)
            w_eff = hill_w / (1.0 + self.alpha_inh * inhib_term)
        else:
            w_eff = hill_w

        # Waddington Developmental Canalization (closes F20b winner-take-all exon monopoly):
        # During training, stochastically silence individual helpers so every exon learns
        # complementary full-rank features and survives single-helper knockout (Q4 -> Q3).
        if self.training and self.exon_dropout_p > 0.0 and self.num_helpers > 1:
            keep = (torch.rand_like(w_eff) > self.exon_dropout_p).to(w_eff.dtype)
            # Guarantee at least 1 helper remains active per sample
            all_zero = keep.sum(dim=-1, keepdim=True) < 0.5
            if all_zero.any():
                fallback = torch.zeros_like(keep)
                fallback[:, 0] = 1.0
                keep = torch.where(all_zero, fallback, keep)
            w_eff = w_eff * keep

        # Optional single-helper knockout (Genetic Canalization Q4 -> Q3)
        if knockout_idx is not None and 0 <= knockout_idx < self.num_helpers:
            mask = torch.ones_like(w_eff)
            mask[:, knockout_idx] = 0.0
            w_eff = w_eff * mask

        # Normalize effective combination weights to preserve scale under knockout (canalization)
        w_sum = w_eff.sum(dim=-1, keepdim=True).clamp_min(1e-6)
        w_norm = w_eff / w_sum  # (B, m)

        # Residual update: h_out = h0 + sum_a (w_norm_a * gamma_a) * delta_a
        combined = torch.einsum("bm,m,bmd->bd", w_norm, self.gamma, stacked)
        h_out = h0 + combined

        if not return_telemetry:
            return h_out

        # Off-diagonal positive cosine squared penalty (Theorem B50)
        n_pairs = max(1, self.num_helpers * (self.num_helpers - 1))
        div_loss = (off_diag_pos ** 2).sum(dim=(1, 2)).mean() / float(n_pairs)
        mean_pos_cos = (off_diag_pos.sum(dim=(1, 2)) / float(n_pairs)).mean()
        return h_out, {
            "diversity_loss": div_loss,
            "mean_pos_cosine": float(mean_pos_cos.detach().item()),
            "mean_hill3_gate": float(hill_w.detach().mean().item()),
            "mean_eff_weight": float(w_eff.detach().mean().item()),
            "gamma_abs_mean": float(self.gamma.detach().abs().mean().item()),
        }


class MatchedLoRAAdapter(nn.Module):
    """Parameter-matched standard low-rank LoRA residual adapter on frozen L0 hidden states."""

    def __init__(self, d_model: int, rank: int = 24) -> None:
        super().__init__()
        self.d_model = int(d_model)
        self.rank = int(rank)
        self.A = nn.Linear(self.d_model, self.rank, bias=False)
        self.B = nn.Linear(self.rank, self.d_model, bias=False)
        nn.init.kaiming_uniform_(self.A.weight, a=math.sqrt(5))
        nn.init.zeros_(self.B.weight)  # Exact 0.0 initial drift from L0

    def forward(self, h0: torch.Tensor) -> torch.Tensor:
        return h0 + self.B(self.A(h0))


class MatchedUnbraidedKroneckerAdapter(nn.Module):
    """Parameter-matched unbraided Kronecker (A kron B) residual adapter (tests F19 on real LLM states)."""

    def __init__(self, d_model: int, m_a: int = 28, m_b: int = 32, num_terms: int = 1) -> None:
        super().__init__()
        if m_a * m_b != d_model:
            raise ValueError(f"{m_a}*{m_b} != {d_model}")
        self.d_model = int(d_model)
        self.m_a = int(m_a)
        self.m_b = int(m_b)
        self.num_terms = int(num_terms)
        self.A = nn.Parameter(torch.randn(self.num_terms, self.m_a, self.m_a) * 0.05)
        self.B = nn.Parameter(torch.randn(self.num_terms, self.m_b, self.m_b) * 0.05)
        self.gamma = nn.Parameter(torch.zeros(self.num_terms))

    def forward(self, h0: torch.Tensor) -> torch.Tensor:
        bsz = h0.shape[0]
        X = h0.view(bsz, self.m_a, self.m_b)
        acc = torch.zeros_like(X)
        for t in range(self.num_terms):
            # vec(A X B^T) = (A kron B) vec(X)
            acc = acc + self.gamma[t] * torch.einsum("ij,bjk,lk->bil", self.A[t], X, self.B[t])
        return h0 + acc.reshape(bsz, self.d_model)


def count_trainable_params(mod: nn.Module) -> int:
    return sum(p.numel() for p in mod.parameters() if p.requires_grad)


def verify_bio_helix_torch_invariants() -> dict[str, Any]:
    """Self-verify Theorem B49 gradient isometry, dense VJP parity, and Radix-8 d=4096 parity."""
    torch.manual_seed(28)

    # 1. Exact norm & gradient isometry on Qwen2.5-0.5B dimension d=896 (8 x 8 x 14)
    p896 = BioHelixSplicedPathway(896, radices=(8, 8, 14), init_scale=0.35)
    x = torch.randn(4, 896, requires_grad=True)
    y = p896(x)
    fwd_norm_err = float((y.norm(dim=-1) - x.norm(dim=-1)).abs().max().item())
    g_out = torch.randn_like(y)
    y.backward(g_out)
    bwd_norm_err = float((x.grad.norm(dim=-1) - g_out.norm(dim=-1)).abs().max().item())

    # 2. Exact VJP parity against dense materialized d=64 (8 x 8) butterfly
    p64 = BioHelixSplicedPathway(64, radices=(8, 8), init_scale=0.3)
    x64 = torch.randn(3, 64)
    t64 = torch.randn(3, 64)
    y_fast = p64(x64)
    loss_fast = 0.5 * ((y_fast - t64) ** 2).sum()
    grads_fast = torch.autograd.grad(loss_fast, list(p64.parameters()))

    W_dense = p64.materialize_dense()
    y_dense = x64 @ W_dense.T
    dense_fwd_err = float((y_fast - y_dense).abs().max().item())
    loss_dense = 0.5 * ((y_dense - t64) ** 2).sum()
    grads_dense = torch.autograd.grad(loss_dense, list(p64.parameters()))
    vjp_max_err = max(float((a - b).abs().max().item()) for a, b in zip(grads_fast, grads_dense))

    # 3. Radix-8 d=4096 (8^4) exact orthogonal isometry matching C99 Bio-Helix geometry
    p4096 = BioHelixSplicedPathway(4096, radices=(8, 8, 8, 8), init_scale=0.2)
    x4096 = torch.randn(2, 4096)
    y4096 = p4096(x4096)
    iso_4096_err = float((y4096.norm(dim=-1) - x4096.norm(dim=-1)).abs().max().item())

    # 4. Zero-init exact 0.0 L0 drift check on CooperativeBioHelixAdapter
    coop = CooperativeBioHelixAdapter(896, num_helpers=4)
    x0 = torch.randn(3, 896)
    y0, tel0 = coop(x0, return_telemetry=True)
    zero_drift_err = float((y0 - x0).abs().max().item())

    # 5. Parameter counts for apples-to-apples Qwen2.5-0.5B comparison
    bh_params = count_trainable_params(coop)
    # LoRA rank that matches bh_params closely (2 * 896 * r)
    lora_r = max(1, round(bh_params / (2 * 896)))
    lora = MatchedLoRAAdapter(896, rank=lora_r)
    kron = MatchedUnbraidedKroneckerAdapter(896, m_a=28, m_b=32, num_terms=18)

    ok = (
        fwd_norm_err < 1e-5
        and bwd_norm_err < 1e-5
        and dense_fwd_err < 1e-5
        and vjp_max_err < 1e-4
        and iso_4096_err < 1e-4
        and zero_drift_err == 0.0
    )
    return {
        "ok": ok,
        "contract": "zoe-bio-helix-torch-invariants/v1.0",
        "d896_fwd_norm_isometry_err": fwd_norm_err,
        "d896_bwd_grad_isometry_err": bwd_norm_err,
        "d64_dense_fwd_err": dense_fwd_err,
        "d64_vjp_vs_dense_err": vjp_max_err,
        "d4096_radix8_isometry_err": iso_4096_err,
        "zero_init_l0_drift_err": zero_drift_err,
        "param_counts_d896": {
            "cooperative_bio_helix_4helpers": bh_params,
            "matched_lora_rank": lora_r,
            "matched_lora_params": count_trainable_params(lora),
            "matched_kronecker_params": count_trainable_params(kron),
        },
        "init_mean_pos_cosine": tel0["mean_pos_cosine"],
        "constitutional": dict(CONSTITUTIONAL),
    }


if __name__ == "__main__":
    import json
    import sys

    out = verify_bio_helix_torch_invariants()
    print(json.dumps(out, indent=2))
    sys.exit(0 if out["ok"] else 1)
