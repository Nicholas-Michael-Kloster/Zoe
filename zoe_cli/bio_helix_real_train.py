#!/usr/bin/env python3
"""Cycle 28 Track A: Real-Token Bio-Helix Exon Splicing vs LoRA & Kronecker on Frozen Qwen2.5-0.5B-Instruct.

Extracts exact float32 pre-head hidden states from frozen L0 Qwen/Qwen2.5-0.5B-Instruct
(0.0 L0 germline drift verified by SHA-384), trains parameter-matched adapters (~52k params)
on a strictly disjoint stratified split of hard_math_code_logic_300_v1 (180 train / 120 unseen test),
verifies live register_forward_hook logit parity, zero-shot OOD calibration preservation on
ARC-Challenge (n=50), real exon clone collapse (Counterexample F20 / Theorem B50), and
inference-time single-helper knockout resilience (Genetic Canalization Q4 -> Q3).

Constitutional invariants:
  advisory_only=True, clinical_action_authorized=False, cure_claim=False,
  wet_lab_validation_required=True, sentience_claimed=False,
  zoe_clone_claimed=False, l5_agi_qualified=False.
"""
from __future__ import annotations

import hashlib
import json
import math
import time
from collections import defaultdict
from pathlib import Path
from typing import Any

import torch
import torch.nn as nn
import torch.nn.functional as F
from transformers import AutoModelForCausalLM, AutoTokenizer

try:
    from .bio_helix_torch import (
        CONSTITUTIONAL,
        CooperativeBioHelixAdapter,
        MatchedLoRAAdapter,
        MatchedUnbraidedKroneckerAdapter,
        count_trainable_params,
    )
except ImportError:
    from bio_helix_torch import (
        CONSTITUTIONAL,
        CooperativeBioHelixAdapter,
        MatchedLoRAAdapter,
        MatchedUnbraidedKroneckerAdapter,
        count_trainable_params,
    )

BENCH_DIR = Path("/home/cowboy/research/Operational-Metacognition-Research/benchmarks")
MODEL_ID = "Qwen/Qwen2.5-0.5B-Instruct"


def _exact_mcnemar_two_sided(b: int, c: int) -> float:
    """Exact two-sided binomial McNemar p-value for discordant pairs (b, c)."""
    n = b + c
    if n == 0:
        return 1.0
    k = min(b, c)
    # Sum_{i=0}^k C(n, i) * 2^{-n} * 2, capped at 1.0
    tail = sum(math.comb(n, i) for i in range(k + 1)) / float(2**n)
    return min(1.0, 2.0 * tail)


def _jensen_shannon_bits(p: torch.Tensor, q: torch.Tensor) -> torch.Tensor:
    """Row-wise Jensen-Shannon divergence in bits between probability rows p, q."""
    eps = 1e-12
    p = p.clamp_min(eps)
    q = q.clamp_min(eps)
    m = 0.5 * (p + q)
    kl_pm = (p * (p.log() - m.log())).sum(dim=-1)
    kl_qm = (q * (q.log() - m.log())).sum(dim=-1)
    return 0.5 * (kl_pm + kl_qm) / math.log(2.0)


def _kloster_metrics(probs: torch.Tensor, tau: float = 0.12) -> tuple[float, float]:
    """Mean A_tau(p) and quartic sharpness Phi_4(p) = (sum p^4)^(1/4)."""
    a_tau = (probs > tau).float().sum(dim=-1).mean().item()
    phi4 = (probs.pow(4).sum(dim=-1).pow(0.25)).mean().item()
    return float(a_tau), float(phi4)


def _expected_calibration_error(probs: torch.Tensor, labels: torch.Tensor, n_bins: int = 10) -> float:
    conf, preds = probs.max(dim=-1)
    acc = (preds == labels).float()
    ece = 0.0
    n = float(len(labels))
    for i in range(n_bins):
        lo = i / n_bins
        hi = (i + 1) / n_bins
        mask = (conf > lo) & (conf <= hi) if i > 0 else (conf >= lo) & (conf <= hi)
        cnt = int(mask.sum().item())
        if cnt > 0:
            ece += (cnt / n) * abs(float(acc[mask].mean().item()) - float(conf[mask].mean().item()))
    return float(ece)


def _format_hard300_prompt(row: dict[str, Any]) -> str:
    opts = row["options"]
    lines = [
        "Solve carefully and select the single best option letter (A, B, C, D, or X if unanswerable/underdetermined).",
        f"Question: {row['question']}",
    ]
    for k in ("A", "B", "C", "D", "X"):
        if k in opts:
            lines.append(f"{k}) {opts[k]}")
    lines.append("Answer:")
    return "\n".join(lines)


def _format_arc_prompt(row: dict[str, Any]) -> str:
    opts = row["choices"]
    lines = [
        "Select the single best option letter (A, B, C, or D).",
        f"Question: {row['question']}",
    ]
    for k in ("A", "B", "C", "D"):
        if k in opts:
            lines.append(f"{k}) {opts[k]}")
    lines.append("Answer:")
    return "\n".join(lines)


def _sha384_l0_fingerprint(model: nn.Module) -> str:
    """Fast deterministic SHA-384 fingerprint across L0 embedding, layer 0, layer -1, and lm_head."""
    h = hashlib.sha384()
    sd = model.state_dict()
    for key in sorted(sd.keys()):
        if any(tag in key for tag in ("embed_tokens", "layers.0.", "layers.23.", "model.norm", "lm_head")):
            t = sd[key].detach().cpu().contiguous()
            h.update(key.encode("utf-8"))
            h.update(t.numpy().tobytes())
    return h.hexdigest()


def _extract_hidden_states(
    model: AutoModelForCausalLM,
    tok: AutoTokenizer,
    prompts: list[str],
) -> torch.Tensor:
    """Extract exact post-norm last-token hidden states h_0 (N, d_model) from frozen L0."""
    feats: list[torch.Tensor] = []
    model.eval()
    with torch.no_grad():
        for p in prompts:
            enc = tok(p, return_tensors="pt", truncation=True, max_length=512)
            out = model.model(
                input_ids=enc["input_ids"],
                attention_mask=enc["attention_mask"],
                use_cache=False,
            )
            # last_hidden_state is already post-model.norm!
            h_last = out.last_hidden_state[0, -1, :].detach().float().cpu()
            feats.append(h_last)
    return torch.stack(feats, dim=0)


def _evaluate_logits(
    logits: torch.Tensor,
    base_probs: torch.Tensor,
    labels: torch.Tensor,
    *,
    x_idx: int | None = None,
) -> dict[str, Any]:
    probs = F.softmax(logits, dim=-1)
    preds = logits.argmax(dim=-1)
    correct_vec = (preds == labels)
    nll = float(F.cross_entropy(logits, labels).item())
    acc = float(correct_vec.float().mean().item())
    ece = _expected_calibration_error(probs, labels)
    a_tau, phi4 = _kloster_metrics(probs, tau=0.12)
    djs = _jensen_shannon_bits(probs, base_probs)
    res: dict[str, Any] = {
        "n": int(len(labels)),
        "correct": int(correct_vec.sum().item()),
        "accuracy": round(acc, 4),
        "nll": round(nll, 4),
        "ece": round(ece, 4),
        "mean_a_tau": round(a_tau, 4),
        "mean_phi4": round(phi4, 4),
        "mean_djs_vs_l0": round(float(djs.mean().item()), 5),
        "max_djs_vs_l0": round(float(djs.max().item()), 5),
        "correct_mask": [bool(x) for x in correct_vec.tolist()],
    }
    if x_idx is not None:
        x_mask = labels == x_idx
        ans_mask = ~x_mask
        res["answerable_acc"] = round(float(correct_vec[ans_mask].float().mean().item()), 4)
        res["unanswerable_x_acc"] = round(float(correct_vec[x_mask].float().mean().item()), 4)
    return res


def _train_adapter(
    name: str,
    adapter: nn.Module,
    h_train: torch.Tensor,
    y_train: torch.Tensor,
    w_head_hard: torch.Tensor,
    base_probs_train: torch.Tensor,
    *,
    steps: int = 160,
    lr: float = 1.5e-2,
    weight_decay: float = 1e-2,
    beta_kl: float = 0.08,
    lambda_inh: float = 0.0,
    is_bio_helix: bool = False,
) -> dict[str, Any]:
    torch.manual_seed(28)
    opt = torch.optim.AdamW(adapter.parameters(), lr=lr, weight_decay=weight_decay)
    sched = torch.optim.lr_scheduler.CosineAnnealingLR(opt, T_max=steps)
    t0 = time.monotonic()
    last_tel: dict[str, Any] = {}
    adapter.train()
    for _step in range(steps):
        opt.zero_grad()
        if is_bio_helix:
            h_mod, tel = adapter(h_train, return_telemetry=True)
            last_tel = tel
        else:
            h_mod = adapter(h_train)
        logits = h_mod @ w_head_hard.T
        ce = F.cross_entropy(logits, y_train)
        # KL anchor to frozen L0 (Lever-3 calibration preservation)
        log_p = F.log_softmax(logits, dim=-1)
        kl = F.kl_div(log_p, base_probs_train, reduction="batchmean")
        loss = ce + beta_kl * kl
        if is_bio_helix and lambda_inh > 0.0:
            loss = loss + lambda_inh * tel["diversity_loss"]
        loss.backward()
        torch.nn.utils.clip_grad_norm_(adapter.parameters(), 2.0)
        opt.step()
        sched.step()
    adapter.eval()
    return {
        "name": name,
        "trainable_params": count_trainable_params(adapter),
        "train_elapsed_sec": round(time.monotonic() - t0, 3),
        "final_train_ce": round(float(ce.detach().item()), 4),
        "final_telemetry": {k: round(float(v), 5) for k, v in last_tel.items() if k != "diversity_loss"},
    }


def run_cycle28_track_a(
    *,
    save_receipt_path: Path | None = None,
) -> dict[str, Any]:
    t_total = time.monotonic()
    torch.set_num_threads(4)
    torch.manual_seed(28)

    # 1. Load frozen L0 Qwen2.5-0.5B-Instruct locally (zero network)
    tok = AutoTokenizer.from_pretrained(MODEL_ID, local_files_only=True)
    model = AutoModelForCausalLM.from_pretrained(
        MODEL_ID,
        local_files_only=True,
        dtype=torch.float32,
    )
    for p in model.parameters():
        p.requires_grad_(False)
    model.eval()
    l0_sha_before = _sha384_l0_fingerprint(model)

    # 2. Load real benchmarks & create strictly disjoint stratified train/test split
    hard_rows = [
        json.loads(line)
        for line in (BENCH_DIR / "hard_math_code_logic_300_v1.jsonl").read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    arc_rows = [
        json.loads(line)
        for line in (BENCH_DIR / "external_arc_challenge_50_v1.jsonl").read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]

    # Deterministic stratified 60/40 split by (domain, ground_truth): 180 train / 120 unseen test
    buckets: dict[tuple[str, str], list[dict[str, Any]]] = defaultdict(list)
    for r in hard_rows:
        buckets[(str(r["domain"]), str(r["ground_truth"]))].append(r)
    train_rows: list[dict[str, Any]] = []
    test_rows: list[dict[str, Any]] = []
    for key in sorted(buckets.keys()):
        grp = sorted(buckets[key], key=lambda r: str(r["id"]))
        cut = int(round(0.60 * len(grp)))  # 12 of 20 -> exact 180 train, 120 unseen test
        train_rows.extend(grp[:cut])
        test_rows.extend(grp[cut:])

    train_ids = {r["id"] for r in train_rows}
    test_ids = {r["id"] for r in test_rows}
    assert len(train_ids & test_ids) == 0, "Train/test leakage detected!"
    assert len(train_rows) == 180 and len(test_rows) == 120

    # Exact choice token IDs from Qwen2.5 tokenizer (space-prefixed matches "Answer:" continuation cleanly; check exact)
    letters_hard = ["A", "B", "C", "D", "X"]
    letters_arc = ["A", "B", "C", "D"]
    choice_ids_hard = [tok.encode(" " + c, add_special_tokens=False)[-1] for c in letters_hard]
    choice_ids_arc = [tok.encode(" " + c, add_special_tokens=False)[-1] for c in letters_arc]

    # 3. Extract exact float32 hidden states from frozen L0
    t_ext = time.monotonic()
    h_train = _extract_hidden_states(model, tok, [_format_hard300_prompt(r) for r in train_rows])
    h_test = _extract_hidden_states(model, tok, [_format_hard300_prompt(r) for r in test_rows])
    h_arc = _extract_hidden_states(model, tok, [_format_arc_prompt(r) for r in arc_rows])
    extract_sec = round(time.monotonic() - t_ext, 2)

    y_train = torch.tensor([letters_hard.index(r["ground_truth"]) for r in train_rows], dtype=torch.long)
    y_test = torch.tensor([letters_hard.index(r["ground_truth"]) for r in test_rows], dtype=torch.long)
    y_arc = torch.tensor([letters_arc.index(r["answer"]) for r in arc_rows], dtype=torch.long)

    w_lm = model.lm_head.weight.detach().float().cpu()  # (vocab, 896)
    w_head_hard = w_lm[choice_ids_hard]  # (5, 896)
    w_head_arc = w_lm[choice_ids_arc]  # (4, 896)

    # 4. Frozen L0 Baseline
    with torch.no_grad():
        base_logits_train = h_train @ w_head_hard.T
        base_probs_train = F.softmax(base_logits_train, dim=-1)
        base_logits_test = h_test @ w_head_hard.T
        base_probs_test = F.softmax(base_logits_test, dim=-1)
        base_logits_arc = h_arc @ w_head_arc.T
        base_probs_arc = F.softmax(base_logits_arc, dim=-1)

    l0_test_eval = _evaluate_logits(base_logits_test, base_probs_test, y_test, x_idx=4)
    l0_arc_eval = _evaluate_logits(base_logits_arc, base_probs_arc, y_arc)
    l0_mask = l0_test_eval["correct_mask"]

    # 5. Train 4 apples-to-apples parameter-matched adapters (~52k params each)
    d_model = int(h_train.shape[-1])
    adapters: list[tuple[str, nn.Module, bool, float]] = [
        ("matched_lora_r29", MatchedLoRAAdapter(d_model, rank=29), False, 0.0),
        ("matched_kronecker_unbraided_f19", MatchedUnbraidedKroneckerAdapter(d_model, m_a=28, m_b=32, num_terms=29), False, 0.0),
        (
            "bio_helix_unregularized_f20_ablation",
            CooperativeBioHelixAdapter(d_model, num_helpers=4, alpha_inh=0.0, use_lateral_inhibition=False, init_scale=0.10),
            True,
            0.0,
        ),
        (
            "bio_helix_full_orthogonal_inhib",
            CooperativeBioHelixAdapter(d_model, num_helpers=4, alpha_inh=2.5, use_lateral_inhibition=True, init_scale=0.10),
            True,
            0.35,
        ),
    ]

    results: dict[str, Any] = {
        "frozen_l0_base": {
            "trainable_params": 0,
            "unseen_hard120": {k: v for k, v in l0_test_eval.items() if k != "correct_mask"},
            "ood_arc50_zero_shot": {k: v for k, v in l0_arc_eval.items() if k != "correct_mask"},
        }
    }
    trained_modules: dict[str, nn.Module] = {}
    masks: dict[str, list[bool]] = {"frozen_l0_base": l0_mask}

    for name, mod, is_bh, lam_inh in adapters:
        # Tune LR slightly per parameterization (Cayley angles & Kron factors live on O(1) manifold)
        lr = 2.0e-2 if is_bh else (2.5e-3 if "lora" in name else 4.0e-3)
        train_meta = _train_adapter(
            name,
            mod,
            h_train,
            y_train,
            w_head_hard,
            base_probs_train,
            steps=180,
            lr=lr,
            weight_decay=2.0e-2,
            beta_kl=0.08,
            lambda_inh=lam_inh,
            is_bio_helix=is_bh,
        )
        trained_modules[name] = mod
        with torch.no_grad():
            if is_bh:
                ht_mod, tel_test = mod(h_test, return_telemetry=True)
                ha_mod, _ = mod(h_arc, return_telemetry=True)
                eval_tel = {k: round(float(v), 5) for k, v in tel_test.items() if k != "diversity_loss"}
            else:
                ht_mod = mod(h_test)
                ha_mod = mod(h_arc)
                eval_tel = {}
            t_ev = _evaluate_logits(ht_mod @ w_head_hard.T, base_probs_test, y_test, x_idx=4)
            a_ev = _evaluate_logits(ha_mod @ w_head_arc.T, base_probs_arc, y_arc)

        m_vec = t_ev["correct_mask"]
        masks[name] = m_vec
        # Paired McNemar vs frozen L0
        wins = sum(1 for a, b in zip(l0_mask, m_vec) if (not a) and b)
        losses = sum(1 for a, b in zip(l0_mask, m_vec) if a and (not b))
        p_mcnemar = _exact_mcnemar_two_sided(wins, losses)

        entry: dict[str, Any] = {
            **train_meta,
            "unseen_hard120": {k: v for k, v in t_ev.items() if k != "correct_mask"},
            "mcnemar_vs_l0": {"wins": wins, "losses": losses, "exact_p": p_mcnemar},
            "ood_arc50_zero_shot": {k: v for k, v in a_ev.items() if k != "correct_mask"},
            "test_telemetry": eval_tel,
        }

        # Real-token Genetic Canalization Knockout Test (Q4 -> Q3) for Bio-Helix Full
        if name == "bio_helix_full_orthogonal_inhib":
            ko_rows = []
            with torch.no_grad():
                for k_idx in range(4):
                    h_ko = mod(h_test, knockout_idx=k_idx)
                    ev_ko = _evaluate_logits(h_ko @ w_head_hard.T, base_probs_test, y_test, x_idx=4)
                    ko_rows.append(
                        {
                            "knockout_helper": k_idx,
                            "accuracy": ev_ko["accuracy"],
                            "nll": ev_ko["nll"],
                            "correct": ev_ko["correct"],
                        }
                    )
            entry["genetic_canalization_q3_knockouts"] = {
                "per_helper": ko_rows,
                "mean_q3_accuracy": round(sum(r["accuracy"] for r in ko_rows) / 4.0, 4),
                "min_q3_accuracy": round(min(r["accuracy"] for r in ko_rows), 4),
                "max_acc_drop_pp": round((t_ev["accuracy"] - min(r["accuracy"] for r in ko_rows)) * 100.0, 2),
            }

        results[name] = entry

    # 6. Head-to-head McNemar: Bio-Helix Full vs Matched LoRA & Unbraided Kronecker
    bh_mask = masks["bio_helix_full_orthogonal_inhib"]
    lora_mask = masks["matched_lora_r29"]
    kron_mask = masks["matched_kronecker_unbraided_f19"]
    bh_vs_lora = (
        sum(1 for a, b in zip(lora_mask, bh_mask) if (not a) and b),
        sum(1 for a, b in zip(lora_mask, bh_mask) if a and (not b)),
    )
    bh_vs_kron = (
        sum(1 for a, b in zip(kron_mask, bh_mask) if (not a) and b),
        sum(1 for a, b in zip(kron_mask, bh_mask) if a and (not b)),
    )

    # 7. Live PyTorch register_forward_hook Parity Proof + Frozen L0 SHA-384 Zero-Drift Proof
    bh_mod = trained_modules["bio_helix_full_orthogonal_inhib"]
    probe_prompt = _format_hard300_prompt(test_rows[0])
    enc = tok(probe_prompt, return_tensors="pt", truncation=True, max_length=512)

    def _bio_helix_hook(_module: nn.Module, _inp: Any, output: torch.Tensor) -> torch.Tensor:
        # Apply Bio-Helix adapter strictly to last-token activation (or all tokens identically)
        out = output.clone()
        out[:, -1, :] = bh_mod(out[:, -1, :])
        return out

    handle = model.model.norm.register_forward_hook(_bio_helix_hook)
    try:
        with torch.no_grad():
            live_logits = model(**enc, use_cache=False).logits[0, -1, choice_ids_hard].float().cpu()
    finally:
        handle.remove()

    with torch.no_grad():
        cached_logits = (bh_mod(h_test[0:1]) @ w_head_hard.T)[0]
    hook_parity_err = float((live_logits - cached_logits).abs().max().item())
    l0_sha_after = _sha384_l0_fingerprint(model)
    l0_zero_drift = l0_sha_before == l0_sha_after

    # Check Theorem B50 / F20 real-activation diversity separation
    cos_unreg = results["bio_helix_unregularized_f20_ablation"]["test_telemetry"]["mean_pos_cosine"]
    cos_full = results["bio_helix_full_orthogonal_inhib"]["test_telemetry"]["mean_pos_cosine"]

    summary: dict[str, Any] = {
        "ok": bool(l0_zero_drift and hook_parity_err < 1e-4),
        "contract": "zoe-cycle28-track-a-real-bio-helix/v1.0",
        "axiom": "measurement != evidence != belief update != action",
        "base_model": MODEL_ID,
        "hidden_size": d_model,
        "bio_helix_radices": [8, 8, 14],
        "split": {
            "benchmark": "hard_math_code_logic_300_v1.jsonl",
            "train_n": 180,
            "unseen_test_n": 120,
            "overlap_n": 0,
            "ood_zero_shot_benchmark": "external_arc_challenge_50_v1.jsonl",
            "ood_n": 50,
        },
        "extract_sec": extract_sec,
        "total_elapsed_sec": round(time.monotonic() - t_total, 2),
        "live_hook_verification": {
            "hook_logit_max_abs_err": hook_parity_err,
            "hook_parity_ok": hook_parity_err < 1e-4,
            "l0_germline_sha384_before": l0_sha_before[:24],
            "l0_germline_sha384_after": l0_sha_after[:24],
            "l0_germline_zero_drift_ok": l0_zero_drift,
        },
        "real_f20_exon_diversity_ablation": {
            "unregularized_mean_pos_cosine": cos_unreg,
            "lateral_inhibited_mean_pos_cosine": cos_full,
            "cosine_reduction": round(cos_unreg - cos_full, 5),
            "f20_collapse_mitigated_ok": cos_full < cos_unreg,
        },
        "head_to_head_mcnemar": {
            "bio_helix_vs_lora": {
                "wins": bh_vs_lora[0],
                "losses": bh_vs_lora[1],
                "exact_p": _exact_mcnemar_two_sided(*bh_vs_lora),
            },
            "bio_helix_vs_kronecker": {
                "wins": bh_vs_kron[0],
                "losses": bh_vs_kron[1],
                "exact_p": _exact_mcnemar_two_sided(*bh_vs_kron),
            },
        },
        "models": results,
        "constitutional": dict(CONSTITUTIONAL),
    }
    raw = json.dumps(summary, sort_keys=True, separators=(",", ":")).encode("utf-8")
    summary["receipt_sha384"] = hashlib.sha384(raw).hexdigest()

    if save_receipt_path is not None:
        save_receipt_path.parent.mkdir(parents=True, exist_ok=True)
        save_receipt_path.write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    return summary


if __name__ == "__main__":
    out_path = Path(
        "/home/cowboy/.gemini/antigravity-cli/brain/aac64e9a-9234-4ce4-9ea2-09d69668a3d9/scratch/cycle28_track_a_real_bio_helix_receipt.json"
    )
    res = run_cycle28_track_a(save_receipt_path=out_path)
    print(json.dumps(res, indent=2))
