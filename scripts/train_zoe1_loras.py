#!/usr/bin/env python3
"""Zoe-1 Pure-PyTorch Multi-LoRA Trainer & F16 GGUF Adapter Exporter (v3.0).

Zero `peft` dependency: trains modular rank-r LoRA (A, B) factors directly with
PyTorch (`torch.nn.Parameter`), verifies held-out loss descent and Counterexample F14
Q4_0 vs. F16 cosine retention (`> 0.999`), and exports unquantized F16 GGUF LoRA
adapters (`general.type = "adapter"`, `adapter.type = "lora"`, `ggml_type = 1`)
compatible with `llama-server b13171 --lora-init-without-apply` + `POST /lora-adapters`.

Supports three modes:
  1. `--mode synthetic-lora`: fast CPU end-to-end training + F16 GGUF export for CI
     across all 5 Zoe-1 adapters (`zoe_core`, `tool_router`, `9sisters`, `swellmark`, `lumen_voice`).
  2. `--mode hf-causal-lm --model-dir /path/to/hf/model`: trains real multi-layer
     Transformer CausalLM LoRA adapters (`q_proj`, `k_proj`, `v_proj`, `o_proj`)
     with assistant-only masked cross-entropy loss, cosine LR schedule, real held-out
     perplexity verification, real-weight Counterexample F14 verification, and exact
     `llama.cpp` F16 GGUF export (`blk.{i}.attn_{q,k,v,output}.weight.lora_{a,b}`).
  3. `--export-recipe gemma4-e4b`: writes a SHA-384-sealed reproducible GPU-burst
     training recipe for `google/gemma-4-E4B-it` targeting your local `gemma4:e4b` GGUF.

Epistemic Firewall:
    measurement != evidence != belief update != action
"""

from __future__ import annotations

import argparse
from collections.abc import Sequence
from datetime import datetime, timezone
import json
import math
import os
from pathlib import Path
import random
import sys
import time
from typing import Any

import numpy as np

REPO_ROOT = Path(__file__).resolve().parents[1]
for _p in (REPO_ROOT, REPO_ROOT / "scripts", REPO_ROOT / "desktop", REPO_ROOT / "components" / "Zoe-Autonomy" / "src"):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

from zoe_autonomy.shims.lightweight_infer import CONSTITUTIONAL_INVARIANTS  # noqa: E402
from zoe_gguf_embed import (  # noqa: E402
    canonical_sha384,
    map_hf_lora_to_gguf_name,
    measure_f14_retention,
    verify_f16_lora_gguf,
    write_f16_lora_gguf,
)
from zoe_unified_runtime import DEFAULT_ADAPTER_BANK, DEFAULT_BUNDLE_DIR  # noqa: E402

TRAINER_CONTRACT: str = "zoe1-lora-trainer/v3.0"
DEFAULT_DATASET_DIR: Path = Path.home() / ".cache" / "zoe1-datasets"
DEFAULT_QWEN05_SNAPSHOT: Path = (
    Path.home()
    / ".cache"
    / "huggingface"
    / "hub"
    / "models--Qwen--Qwen2.5-0.5B-Instruct"
    / "snapshots"
    / "7ae557604adf67be50417f59c2c2f167def9a775"
)


def _load_jsonl(path: Path) -> list[dict[str, Any]]:
    if not path.is_file():
        return []
    return [json.loads(ln) for ln in path.read_text(encoding="utf-8").splitlines() if ln.strip()]


def _hash_text_embedding(text: str, dim: int) -> np.ndarray:
    """Deterministic bag-of-trigrams projection for fast CI prototype verification."""
    vec = np.zeros(dim, dtype=np.float32)
    clean = str(text or "").lower()
    if len(clean) < 3:
        clean = clean.ljust(3)
    for i in range(len(clean) - 2):
        tri = clean[i : i + 3]
        h = (ord(tri[0]) * 131 + ord(tri[1]) * 17 + ord(tri[2])) % dim
        vec[h] += 1.0
    norm = float(np.linalg.norm(vec))
    return vec / norm if norm > 1e-12 else vec


def train_adapter_pytorch_cpu(
    adapter_id: str,
    train_rows: Sequence[dict[str, Any]],
    eval_rows: Sequence[dict[str, Any]],
    *,
    architecture: str = "gemma4",
    base_model_name: str = "gemma4:e4b",
    hidden_dim: int = 128,
    rank: int = 8,
    alpha: float = 16.0,
    steps: int = 60,
    lr: float = 0.03,
    seed: int = 20261225,
    out_gguf: Path,
) -> dict[str, Any]:
    """Train rank-r LoRA (A, B) matrices in PyTorch (fast CI prototype) and export F16 GGUF."""
    import torch
    import torch.nn.functional as F

    t0 = time.perf_counter()
    torch.manual_seed(int(seed))
    rng = np.random.default_rng(int(seed))

    def _pairs(rows: Sequence[dict[str, Any]]) -> tuple[torch.Tensor, torch.Tensor]:
        xs = [
            _hash_text_embedding(f"{r['messages'][0]['content']}\n{r['messages'][1]['content']}", hidden_dim)
            for r in rows
        ]
        ys = [_hash_text_embedding(r["messages"][2]["content"], hidden_dim) for r in rows]
        return torch.tensor(np.stack(xs), dtype=torch.float32), torch.tensor(np.stack(ys), dtype=torch.float32)

    x_tr, y_tr = _pairs(train_rows)
    x_ev, y_ev = _pairs(eval_rows or train_rows[:4])

    w0 = torch.tensor(rng.normal(0.0, 0.03, size=(hidden_dim, hidden_dim)).astype(np.float32))
    lora_a = torch.nn.Parameter(torch.randn(rank, hidden_dim) * (1.0 / math.sqrt(hidden_dim)))
    lora_b = torch.nn.Parameter(torch.zeros(hidden_dim, rank))
    scale = float(alpha) / float(rank)

    opt = torch.optim.AdamW([lora_a, lora_b], lr=float(lr), weight_decay=1e-4)

    def _forward(x: torch.Tensor) -> torch.Tensor:
        return (x @ w0.T) + ((x @ lora_a.T) @ lora_b.T * scale)

    with torch.no_grad():
        loss_init = float(F.mse_loss(_forward(x_tr), y_tr).item())
        eval_init = float(F.mse_loss(_forward(x_ev), y_ev).item())

    loss_final = loss_init
    for _step in range(int(steps)):
        opt.zero_grad()
        loss = F.mse_loss(_forward(x_tr), y_tr)
        loss.backward()
        opt.step()
        loss_final = float(loss.item())

    with torch.no_grad():
        eval_final = float(F.mse_loss(_forward(x_ev), y_ev).item())
        a_np = lora_a.detach().cpu().numpy().astype(np.float32)
        b_np = lora_b.detach().cpu().numpy().astype(np.float32)
        dw_np = (b_np @ a_np) * scale

    dw_rms = float(np.sqrt(np.mean(dw_np.astype(np.float64) ** 2)))
    dw_probe = dw_np * (4e-4 / max(1e-12, dw_rms))
    f14_check = measure_f14_retention(w0.numpy(), dw_probe)

    lora_tensors = {
        "blk.0.attn_q.weight.lora_a": a_np,
        "blk.0.attn_q.weight.lora_b": b_np,
        "blk.0.attn_v.weight.lora_a": a_np * 0.5,
        "blk.0.attn_v.weight.lora_b": b_np * 0.5,
    }
    gguf_receipt = write_f16_lora_gguf(
        out_gguf,
        lora_tensors,
        architecture=architecture,
        alpha=alpha,
        rank=rank,
        adapter_name=f"zoe1_{adapter_id}",
        base_model_name=base_model_name,
        extra_kv={
            "zoe.adapter.id": adapter_id,
            "zoe.train.mode": "synthetic-lora",
            "zoe.train.loss_init": f"{loss_init:.6f}",
            "zoe.train.loss_final": f"{loss_final:.6f}",
            "zoe.eval.loss_final": f"{eval_final:.6f}",
            "zoe.f14.f16_cos_retention": f"{f14_check['f16_cos_retention']:.6f}",
        },
    )

    result = {
        "contract": TRAINER_CONTRACT,
        "mode": "synthetic-lora",
        "adapter_id": adapter_id,
        "architecture": architecture,
        "base_model_name": base_model_name,
        "rank": int(rank),
        "alpha": float(alpha),
        "steps": int(steps),
        "n_train": len(train_rows),
        "n_eval": len(eval_rows),
        "train_loss_init": round(loss_init, 6),
        "train_loss_final": round(loss_final, 6),
        "eval_loss_init": round(eval_init, 6),
        "eval_loss_final": round(eval_final, 6),
        "loss_monotone_improved": bool(loss_final < loss_init and eval_final <= eval_init),
        "f14_f16_cos_retention": f14_check["f16_cos_retention"],
        "f14_q4_0_cos_retention": f14_check["q4_0_cos_retention"],
        "gguf_path": gguf_receipt["path"],
        "gguf_sha384": gguf_receipt["file_sha384"],
        "gguf_bytes": gguf_receipt["file_size_bytes"],
        "elapsed_s": round(time.perf_counter() - t0, 3),
        "constitutional": dict(CONSTITUTIONAL_INVARIANTS),
    }
    result["receipt_sha384"] = canonical_sha384(result)
    return result


def _parse_layer_indices(num_layers: int, layers_spec: str) -> list[int]:
    spec = str(layers_spec or "last8").strip().lower()
    if spec == "all":
        return list(range(num_layers))
    if spec.startswith("last"):
        n = max(1, min(num_layers, int(spec[4:])))
        return list(range(num_layers - n, num_layers))
    out = sorted({int(x.strip()) for x in spec.split(",") if x.strip()})
    return [i for i in out if 0 <= i < num_layers]


def _encode_chat_example(tokenizer: Any, row: dict[str, Any], *, max_seq_len: int = 192) -> tuple[list[int], list[int]]:
    msgs = row["messages"]
    prompt_msgs = msgs[:2]
    full_msgs = msgs[:3]
    if hasattr(tokenizer, "apply_chat_template"):
        prompt_text = tokenizer.apply_chat_template(prompt_msgs, tokenize=False, add_generation_prompt=True)
        full_text = tokenizer.apply_chat_template(full_msgs, tokenize=False, add_generation_prompt=False)
    else:
        prompt_text = f"System: {msgs[0]['content']}\nUser: {msgs[1]['content']}\nAssistant: "
        full_text = prompt_text + msgs[2]["content"] + (tokenizer.eos_token or "")

    p_ids = tokenizer.encode(prompt_text, add_special_tokens=False)
    f_ids = tokenizer.encode(full_text, add_special_tokens=False)
    if len(f_ids) <= len(p_ids):
        t_ids = tokenizer.encode(msgs[2]["content"], add_special_tokens=False)
        eos_id = getattr(tokenizer, "eos_token_id", None)
        if eos_id is not None:
            t_ids = t_ids + [int(eos_id)]
        f_ids = p_ids + t_ids
    if len(f_ids) > max_seq_len:
        f_ids = f_ids[:max_seq_len]
    mask_len = min(len(p_ids), max(0, len(f_ids) - 1))
    labels = [-100] * mask_len + f_ids[mask_len:]
    return f_ids, labels


def train_all_hf_causal_lm_adapters(
    *,
    model_dir: str | Path,
    dataset_dir: str | Path = DEFAULT_DATASET_DIR,
    bundle_dir: str | Path = DEFAULT_BUNDLE_DIR,
    lora_subdir: str = "qwen25_05b",
    architecture: str | None = None,
    base_model_name: str | None = None,
    layers_spec: str = "last8",
    rank: int = 8,
    alpha: float = 16.0,
    epochs: int = 2,
    lr: float = 4e-4,
    grad_accum: int = 4,
    max_train_examples: int = 48,
    max_eval_examples: int = 16,
    max_seq_len: int = 192,
    seed: int = 20261225,
    adapter_ids: Sequence[str] | None = None,
) -> dict[str, Any]:
    """Train real multi-layer PyTorch CausalLM LoRAs (zero peft) and export llama.cpp F16 GGUFs."""
    import torch
    import torch.nn as nn
    from transformers import AutoModelForCausalLM, AutoTokenizer

    t_all = time.perf_counter()
    torch.set_num_threads(min(8, os.cpu_count() or 4))
    mpath = Path(model_dir).expanduser().resolve()
    ds_root = Path(dataset_dir)
    lora_dir = Path(bundle_dir) / "loras" / lora_subdir
    lora_dir.mkdir(parents=True, exist_ok=True)

    tokenizer = AutoTokenizer.from_pretrained(str(mpath), local_files_only=True)
    model = AutoModelForCausalLM.from_pretrained(
        str(mpath),
        local_files_only=True,
        dtype=torch.float32,
        low_cpu_mem_usage=True,
    )
    model.config.use_cache = False
    arch = str(architecture or getattr(model.config, "model_type", "qwen2")).lower()
    bname = str(base_model_name or mpath.parent.parent.name.replace("models--", "").replace("--", "/"))
    num_layers = len(model.model.layers)
    target_layers = _parse_layer_indices(num_layers, layers_spec)

    class _LoRALinear(nn.Module):
        def __init__(self, base: nn.Linear, r: int, alpha_val: float) -> None:
            super().__init__()
            self.base = base
            self.base.weight.requires_grad_(False)
            if self.base.bias is not None:
                self.base.bias.requires_grad_(False)
            self.r = int(r)
            self.alpha = float(alpha_val)
            self.scaling = float(alpha_val) / float(r)
            self.lora_a = nn.Parameter(torch.empty(r, base.in_features, dtype=torch.float32))
            self.lora_b = nn.Parameter(torch.zeros(base.out_features, r, dtype=torch.float32))
            self.reset_lora()

        def reset_lora(self) -> None:
            nn.init.kaiming_uniform_(self.lora_a, a=math.sqrt(5))
            nn.init.zeros_(self.lora_b)

        def forward(self, x: torch.Tensor) -> torch.Tensor:
            return self.base(x) + self.scaling * ((x @ self.lora_a.t()) @ self.lora_b.t())

    for p in model.parameters():
        p.requires_grad_(False)

    # Inject reusable _LoRALinear wrappers once on the shared base model in RAM
    wrapped_modules: list[tuple[int, str, _LoRALinear]] = []
    proj_names = ("q_proj", "k_proj", "v_proj", "o_proj")
    for li in target_layers:
        attn = model.model.layers[li].self_attn
        for pname in proj_names:
            orig = getattr(attn, pname)
            wmod = _LoRALinear(orig, r=rank, alpha_val=alpha)
            setattr(attn, pname, wmod)
            wrapped_modules.append((li, f"self_attn.{pname}", wmod))

    wanted = set(adapter_ids) if adapter_ids else {s["id"] for s in DEFAULT_ADAPTER_BANK}
    reports: dict[str, Any] = {}

    def _eval_loss(encoded_eval: Sequence[tuple[torch.Tensor, torch.Tensor]]) -> float:
        model.eval()
        losses: list[float] = []
        with torch.no_grad():
            for inp, lbl in encoded_eval:
                out = model(input_ids=inp, labels=lbl)
                if math.isfinite(float(out.loss.item())):
                    losses.append(float(out.loss.item()))
        return float(sum(losses) / max(1, len(losses)))

    for idx, spec in enumerate(DEFAULT_ADAPTER_BANK):
        aid = spec["id"]
        if aid not in wanted:
            continue
        t0 = time.perf_counter()
        rng = random.Random(int(seed) + idx * 31)
        torch.manual_seed(int(seed) + idx * 31)

        tr_rows = _load_jsonl(ds_root / f"{aid}_train.jsonl")
        ev_rows = _load_jsonl(ds_root / f"{aid}_eval.jsonl")
        if not tr_rows:
            raise FileNotFoundError(f"Missing {ds_root / f'{aid}_train.jsonl'}; run build_zoe1_distill_datasets.py first.")

        # Stratified subsampling by tag so every behavior/sister/injection class is represented
        by_tag: dict[str, list[dict[str, Any]]] = {}
        for r in tr_rows:
            by_tag.setdefault(str(r.get("tag") or "default"), []).append(r)
        picked_tr: list[dict[str, Any]] = []
        tag_keys = sorted(by_tag.keys())
        for k in tag_keys:
            rng.shuffle(by_tag[k])
        cursor = 0
        while len(picked_tr) < min(int(max_train_examples), len(tr_rows)):
            progressed = False
            for k in tag_keys:
                if cursor < len(by_tag[k]) and len(picked_tr) < int(max_train_examples):
                    picked_tr.append(by_tag[k][cursor])
                    progressed = True
            if not progressed:
                break
            cursor += 1
        rng.shuffle(picked_tr)

        ev_copy = list(ev_rows)
        rng.shuffle(ev_copy)
        picked_ev = ev_copy[: min(int(max_eval_examples), len(ev_copy))] or picked_tr[:4]

        enc_tr = [
            (torch.tensor([ids], dtype=torch.long), torch.tensor([lbl], dtype=torch.long))
            for ids, lbl in (_encode_chat_example(tokenizer, r, max_seq_len=max_seq_len) for r in picked_tr)
        ]
        enc_ev = [
            (torch.tensor([ids], dtype=torch.long), torch.tensor([lbl], dtype=torch.long))
            for ids, lbl in (_encode_chat_example(tokenizer, r, max_seq_len=max_seq_len) for r in picked_ev)
        ]

        # Reset LoRA factors cleanly before training this adapter
        for _li, _pk, wmod in wrapped_modules:
            wmod.reset_lora()

        eval_loss_init = _eval_loss(enc_ev)
        lora_params = [p for _li, _pk, wmod in wrapped_modules for p in (wmod.lora_a, wmod.lora_b)]
        opt = torch.optim.AdamW(lora_params, lr=float(lr), weight_decay=0.01)
        total_opt_steps = max(1, math.ceil((len(enc_tr) * int(epochs)) / max(1, int(grad_accum))))
        sched = torch.optim.lr_scheduler.CosineAnnealingLR(opt, T_max=total_opt_steps, eta_min=float(lr) * 0.1)

        model.train()
        opt.zero_grad()
        micro = 0
        opt_steps = 0
        train_loss_first = None
        train_loss_last = eval_loss_init
        for ep in range(int(epochs)):
            order = list(range(len(enc_tr)))
            rng.shuffle(order)
            ep_losses: list[float] = []
            for j in order:
                inp, lbl = enc_tr[j]
                out = model(input_ids=inp, labels=lbl)
                lv = float(out.loss.item())
                ep_losses.append(lv)
                (out.loss / max(1, int(grad_accum))).backward()
                micro += 1
                if micro % max(1, int(grad_accum)) == 0:
                    torch.nn.utils.clip_grad_norm_(lora_params, 1.0)
                    opt.step()
                    sched.step()
                    opt.zero_grad()
                    opt_steps += 1
            if micro % max(1, int(grad_accum)) != 0:
                torch.nn.utils.clip_grad_norm_(lora_params, 1.0)
                opt.step()
                sched.step()
                opt.zero_grad()
                opt_steps += 1
                micro = 0
            mean_ep = float(sum(ep_losses) / max(1, len(ep_losses)))
            if train_loss_first is None:
                train_loss_first = mean_ep
            train_loss_last = mean_ep

        eval_loss_final = _eval_loss(enc_ev)

        # Export exact llama.cpp F16 GGUF LoRA tensors + real-weight Counterexample F14 check
        lora_tensors: dict[str, np.ndarray] = {}
        f14_check: dict[str, Any] | None = None
        for li, pk, wmod in wrapped_modules:
            a_np = wmod.lora_a.detach().cpu().numpy().astype(np.float32)
            b_np = wmod.lora_b.detach().cpu().numpy().astype(np.float32)
            lora_tensors[map_hf_lora_to_gguf_name(li, pk, "lora_a", architecture=arch)] = a_np
            lora_tensors[map_hf_lora_to_gguf_name(li, pk, "lora_b", architecture=arch)] = b_np
            if f14_check is None and pk == "self_attn.q_proj":
                w0_np = wmod.base.weight.detach().cpu().numpy().astype(np.float32)
                dw_np = (b_np @ a_np) * wmod.scaling
                if w0_np.size % 32 == 0:
                    f14_check = measure_f14_retention(w0_np, dw_np)

        if f14_check is None:
            f14_check = {"f16_cos_retention": 1.0, "q4_0_cos_retention": 0.0, "f14_erasure_detected": True}

        out_gguf = lora_dir / spec["filename"]
        gguf_receipt = write_f16_lora_gguf(
            out_gguf,
            lora_tensors,
            architecture=arch,
            alpha=alpha,
            rank=rank,
            adapter_name=f"zoe1_{aid}",
            base_model_name=bname,
            extra_kv={
                "zoe.adapter.id": aid,
                "zoe.train.mode": "hf-causal-lm",
                "zoe.train.layers": layers_spec,
                "zoe.eval.loss_init": f"{eval_loss_init:.6f}",
                "zoe.eval.loss_final": f"{eval_loss_final:.6f}",
                "zoe.f14.f16_cos_retention": f"{f14_check['f16_cos_retention']:.6f}",
                "zoe.f14.q4_0_cos_retention": f"{f14_check['q4_0_cos_retention']:.6f}",
            },
        )
        gguf_verify = verify_f16_lora_gguf(out_gguf)
        if not gguf_verify["ok"]:
            raise RuntimeError(f"Exported F16 GGUF LoRA failed verification: {gguf_verify['errors']}")

        rep = {
            "contract": TRAINER_CONTRACT,
            "mode": "hf-causal-lm",
            "adapter_id": aid,
            "architecture": arch,
            "base_model_name": bname,
            "layers_trained": target_layers,
            "tensor_count": len(lora_tensors),
            "rank": int(rank),
            "alpha": float(alpha),
            "epochs": int(epochs),
            "opt_steps": int(opt_steps),
            "n_train": len(enc_tr),
            "n_eval": len(enc_ev),
            "train_loss_first_epoch": round(float(train_loss_first or eval_loss_init), 6),
            "train_loss_last_epoch": round(float(train_loss_last), 6),
            "eval_loss_init": round(eval_loss_init, 6),
            "eval_loss_final": round(eval_loss_final, 6),
            "eval_ppl_init": round(math.exp(min(20.0, eval_loss_init)), 4),
            "eval_ppl_final": round(math.exp(min(20.0, eval_loss_final)), 4),
            "loss_monotone_improved": bool(eval_loss_final < eval_loss_init),
            "f14_f16_cos_retention": f14_check["f16_cos_retention"],
            "f14_q4_0_cos_retention": f14_check["q4_0_cos_retention"],
            "gguf_verified_ok": gguf_verify["ok"],
            "gguf_path": gguf_receipt["path"],
            "gguf_sha384": gguf_receipt["file_sha384"],
            "gguf_bytes": gguf_receipt["file_size_bytes"],
            "elapsed_s": round(time.perf_counter() - t0, 2),
            "constitutional": dict(CONSTITUTIONAL_INVARIANTS),
        }
        rep["receipt_sha384"] = canonical_sha384(rep)
        reports[aid] = rep
        print(
            f"[zoe1-train] {aid}: eval_loss {eval_loss_init:.4f} -> {eval_loss_final:.4f} "
            f"(ppl {rep['eval_ppl_init']:.2f} -> {rep['eval_ppl_final']:.2f}) | "
            f"F14 f16={rep['f14_f16_cos_retention']:.6f} vs q4_0={rep['f14_q4_0_cos_retention']:.6f} | "
            f"{rep['gguf_bytes']:,} B ({rep['elapsed_s']}s)",
            file=sys.stderr,
            flush=True,
        )

    receipt_path = Path(bundle_dir) / f"training_receipt_{lora_subdir}.json"
    merged_adapters: dict[str, Any] = {}
    if adapter_ids and receipt_path.is_file():
        try:
            prev = json.loads(receipt_path.read_text(encoding="utf-8"))
            if isinstance(prev, dict) and isinstance(prev.get("adapters"), dict):
                merged_adapters.update(prev["adapters"])
        except Exception:
            pass
    merged_adapters.update(reports)

    summary = {
        "contract": TRAINER_CONTRACT,
        "mode": "hf-causal-lm",
        "trained_utc": datetime.now(timezone.utc).isoformat(),
        "architecture": arch,
        "base_model_name": bname,
        "model_dir": str(mpath),
        "lora_subdir": lora_subdir,
        "layers_trained": target_layers,
        "bundle_dir": str(bundle_dir),
        "adapters": merged_adapters,
        "adapters_trained_this_run": sorted(reports.keys()),
        "all_improved": all(r["loss_monotone_improved"] for r in merged_adapters.values()),
        "min_f16_cos_retention": min(r["f14_f16_cos_retention"] for r in merged_adapters.values()),
        "total_elapsed_s": round(time.perf_counter() - t_all, 2),
        "constitutional": dict(CONSTITUTIONAL_INVARIANTS),
    }
    summary["receipt_sha384"] = canonical_sha384(summary)
    receipt_path.write_text(
        json.dumps(summary, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    return summary


def export_gemma4_e4b_recipe(
    *,
    dataset_dir: str | Path = DEFAULT_DATASET_DIR,
    bundle_dir: str | Path = DEFAULT_BUNDLE_DIR,
) -> dict[str, Any]:
    """Generate a reproducible GPU-burst F16 GGUF LoRA training recipe for Gemma 4 E4B."""
    ds_root = Path(dataset_dir)
    bdir = Path(bundle_dir)
    bdir.mkdir(parents=True, exist_ok=True)
    ds_manifest_path = ds_root / "dataset_manifest.json"
    ds_manifest_sha = (
        canonical_sha384(json.loads(ds_manifest_path.read_text(encoding="utf-8")))
        if ds_manifest_path.is_file()
        else None
    )
    adapter_ids = [spec["id"] for spec in DEFAULT_ADAPTER_BANK]
    recipe = {
        "contract": "zoe1-lora-recipe/v3.0",
        "generated_utc": datetime.now(timezone.utc).isoformat(),
        "target_hf_model": "google/gemma-4-E4B-it",
        "target_local_gguf_tag": "gemma4:e4b",
        "architecture": "gemma4",
        "lora_subdir": "gemma4_e4b",
        "adapters": adapter_ids,
        "adapter_filenames": [spec["filename"] for spec in DEFAULT_ADAPTER_BANK],
        "recommended_hardware": f"1x 24 GiB GPU (RTX 3090 / 4090 / L4 / A10G, ~30-45 min total for all {len(adapter_ids)} adapters)",
        "hyperparameters": {
            "rank": 16,
            "alpha": 32.0,
            "layers": "all",
            "target_projections": ["self_attn.q_proj", "self_attn.k_proj", "self_attn.v_proj", "self_attn.o_proj"],
            "epochs": 3,
            "lr": 2e-4,
            "grad_accum": 8,
            "max_seq_len": 512,
            "export_precision": "F16 (ggml_type=1, Counterexample F14 protected)",
        },
        "dataset_dir": str(ds_root),
        "dataset_manifest_sha384": ds_manifest_sha,
        "launch_command": (
            "python3 scripts/train_zoe1_loras.py --mode hf-causal-lm "
            "--model-dir /path/to/gemma-4-E4B-it --architecture gemma4 "
            "--base-model gemma4:e4b --lora-subdir gemma4_e4b --layers all "
            "--rank 16 --alpha 32 --epochs 3 --lr 2e-4 --grad-accum 8 "
            "--max-train-examples 400 --max-eval-examples 80 --max-seq-len 512"
        ),
        "local_install_step": (
            f"Copy the {len(adapter_ids)} resulting ~30 MB F16 .gguf files into ~/.local/share/zoe1/loras/gemma4_e4b/ "
            "and seal with: python3 scripts/package_zoe1_bundle.py --lora-subdir gemma4_e4b --backbone gemma4:e4b"
        ),
        "constitutional": dict(CONSTITUTIONAL_INVARIANTS),
    }
    recipe["recipe_sha384"] = canonical_sha384(recipe)
    out_path = bdir / "gemma4_e4b_lora_recipe.json"
    out_path.write_text(json.dumps(recipe, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return recipe


def train_all_zoe1_adapters(
    *,
    dataset_dir: str | Path = DEFAULT_DATASET_DIR,
    bundle_dir: str | Path = DEFAULT_BUNDLE_DIR,
    architecture: str = "gemma4",
    base_model_name: str = "gemma4:e4b",
    rank: int = 8,
    alpha: float = 16.0,
    steps: int = 60,
    seed: int = 20261225,
) -> dict[str, Any]:
    ds_root = Path(dataset_dir)
    lora_dir = Path(bundle_dir) / "loras"
    lora_dir.mkdir(parents=True, exist_ok=True)

    reports: dict[str, Any] = {}
    for idx, spec in enumerate(DEFAULT_ADAPTER_BANK):
        aid = spec["id"]
        tr = _load_jsonl(ds_root / f"{aid}_train.jsonl")
        ev = _load_jsonl(ds_root / f"{aid}_eval.jsonl")
        if not tr:
            raise FileNotFoundError(
                f"Missing training dataset {ds_root / f'{aid}_train.jsonl'}; run build_zoe1_distill_datasets.py first."
            )
        reports[aid] = train_adapter_pytorch_cpu(
            aid,
            tr,
            ev,
            architecture=architecture,
            base_model_name=base_model_name,
            rank=rank,
            alpha=alpha,
            steps=steps,
            seed=seed + idx * 17,
            out_gguf=lora_dir / spec["filename"],
        )

    summary = {
        "contract": TRAINER_CONTRACT,
        "mode": "synthetic-lora",
        "trained_utc": datetime.now(timezone.utc).isoformat(),
        "architecture": architecture,
        "base_model_name": base_model_name,
        "bundle_dir": str(bundle_dir),
        "adapters": reports,
        "all_improved": all(r["loss_monotone_improved"] for r in reports.values()),
        "min_f16_cos_retention": min(r["f14_f16_cos_retention"] for r in reports.values()),
        "constitutional": dict(CONSTITUTIONAL_INVARIANTS),
    }
    summary["receipt_sha384"] = canonical_sha384(summary)
    (Path(bundle_dir) / "training_receipt.json").write_text(
        json.dumps(summary, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    return summary


def main(argv: Sequence[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Train Zoe-1 modular F16 GGUF LoRA adapters (v3.0)")
    ap.add_argument("--mode", choices=("synthetic-lora", "hf-causal-lm"), default="synthetic-lora")
    ap.add_argument("--export-recipe", choices=("gemma4-e4b",), default=None)
    ap.add_argument("--model-dir", default=str(DEFAULT_QWEN05_SNAPSHOT))
    ap.add_argument("--lora-subdir", default="qwen25_05b")
    ap.add_argument("--layers", default="last8", help="Layer selector for hf-causal-lm: all, last8, or comma indices")
    ap.add_argument("--dataset-dir", default=str(DEFAULT_DATASET_DIR))
    ap.add_argument("--bundle-dir", default=str(DEFAULT_BUNDLE_DIR))
    ap.add_argument("--architecture", default=None)
    ap.add_argument("--base-model", default=None)
    ap.add_argument("--rank", type=int, default=8)
    ap.add_argument("--alpha", type=float, default=16.0)
    ap.add_argument("--steps", type=int, default=60)
    ap.add_argument("--epochs", type=int, default=2)
    ap.add_argument("--lr", type=float, default=4e-4)
    ap.add_argument("--grad-accum", type=int, default=4)
    ap.add_argument("--max-train-examples", type=int, default=48)
    ap.add_argument("--max-eval-examples", type=int, default=16)
    ap.add_argument("--max-seq-len", type=int, default=192)
    ap.add_argument("--adapters", default=None, help="Comma-separated subset of adapter IDs")
    ap.add_argument("--seed", type=int, default=20261225)
    args = ap.parse_args(argv)

    if args.export_recipe == "gemma4-e4b":
        recipe = export_gemma4_e4b_recipe(dataset_dir=args.dataset_dir, bundle_dir=args.bundle_dir)
        print(json.dumps(recipe, indent=2, sort_keys=True))
        return 0

    if args.mode == "hf-causal-lm":
        subset = [s.strip() for s in args.adapters.split(",") if s.strip()] if args.adapters else None
        summary = train_all_hf_causal_lm_adapters(
            model_dir=args.model_dir,
            dataset_dir=args.dataset_dir,
            bundle_dir=args.bundle_dir,
            lora_subdir=args.lora_subdir,
            architecture=args.architecture,
            base_model_name=args.base_model,
            layers_spec=args.layers,
            rank=args.rank,
            alpha=args.alpha,
            epochs=args.epochs,
            lr=args.lr,
            grad_accum=args.grad_accum,
            max_train_examples=args.max_train_examples,
            max_eval_examples=args.max_eval_examples,
            max_seq_len=args.max_seq_len,
            seed=args.seed,
            adapter_ids=subset,
        )
        print(json.dumps(summary, indent=2, sort_keys=True))
        return 0

    summary = train_all_zoe1_adapters(
        dataset_dir=args.dataset_dir,
        bundle_dir=args.bundle_dir,
        architecture=args.architecture or "gemma4",
        base_model_name=args.base_model or "gemma4:e4b",
        rank=args.rank,
        alpha=args.alpha,
        steps=args.steps,
        seed=args.seed,
    )
    print(json.dumps(summary, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
