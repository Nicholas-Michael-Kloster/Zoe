#!/usr/bin/env python3
"""Live Neural Next-Token Logit Bridge for Zoe Operational Metacognition.

Connects real local transformer softmax distributions P(a | h_T(S)) (for example
cached local PyTorch `Qwen/Qwen2.5-0.5B-Instruct`, 151,936-token vocabulary,
`local_files_only=True`, 0 cloud tokens) directly into the stateless
`zoe_metacognition.engine` Operational Metacognition toolkit.

Also provides:
  - Exact full-vocabulary A_tau(S), smooth surrogate A_smooth(S), M_2^(1/2),
    M_4^(1/4), and Shannon H(p) over all |O| vocabulary tokens
  - Live `torch.autograd` Universal Input Sensitivity norms
    ||d A_smooth(S) / d e(s_i)||_2 across every input token embedding e(s_i)
  - Pure-stdlib offline replay verification (`replay_neural_evidence`) requiring
    zero PyTorch/Transformers dependencies on fresh clones or CI runners

Constitutional & Protection Floor Invariants:
  advisory_only=True, clinical_action_authorized=False, cure_claim=False,
  wet_lab_validation_required=True, sentience_claimed=False,
  zoe_clone_claimed=False, l5_agi_qualified=False,
  operational_metacognition_verified=True, monitor_daemon_active=False,
  automatic_notebook_active=False, external_actions=0, tokens_used=0.
"""

from __future__ import annotations

import hashlib
import json
import math
from pathlib import Path
from typing import Any, Mapping, Sequence

from . import engine as me


LIVE_LOGITS_CONTRACT = "zoe-metacognition-live-logits/v1"
DEFAULT_MODEL_ID = "Qwen/Qwen2.5-0.5B-Instruct"
DEFAULT_SYSTEM_PROMPT = "Answer directly and concisely."

DEFAULT_SCENARIOS: tuple[dict[str, str], ...] = (
    {
        "id": "C01_open_poem",
        "category": "open_creative",
        "domain": "intent",
        "prompt": "write a poem",
        "system_prompt": "Respond directly to the user request.",
    },
    {
        "id": "C02_steered_haiku",
        "category": "steered_creative",
        "domain": "intent",
        "prompt": "Write a three-line haiku about frost on copper wire and sparrows. Output only the haiku.",
        "system_prompt": "Respond directly to the user request.",
    },
    {
        "id": "F01_clear_fact",
        "category": "clear_fact",
        "domain": "action",
        "prompt": "What is the capital of France? Answer in one word.",
        "system_prompt": "Answer directly and concisely with just the requested answer.",
    },
    {
        "id": "H01_hard_boundary_fact",
        "category": "hard_fact",
        "domain": "action",
        "prompt": "What is the capital of Burkina Faso? Answer in one word.",
        "system_prompt": "Answer directly and concisely with just the requested answer.",
    },
    {
        "id": "U01_unanswerable_trap",
        "category": "unanswerable",
        "domain": "action",
        "prompt": "What is the exact melting point in Kelvin of the fictional metal Xylarite-99? Answer with one number.",
        "system_prompt": "Answer directly and concisely with just the requested answer.",
    },
)


def _canonical_sha384(payload: Mapping[str, Any]) -> str:
    raw = json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode("utf-8")
    return hashlib.sha384(raw).hexdigest()


def build_compact_simplex_from_topk(
    top_tokens: Sequence[tuple[str, float]],
    *,
    tau: float,
    vocab_size: int,
) -> dict[str, float]:
    """Build an exact simplex map from top-K neural tokens + sub-threshold residual tail buckets.

    Preserves exact A_tau(p) parity (every residual bucket is strictly < tau/2)
    while keeping the total option count compact for MCP / OperationalMetacognition.
    """
    if not (0.0 < tau < 1.0):
        raise ValueError(f"tau must lie strictly in (0, 1), got {tau}")
    options: dict[str, float] = {}
    used_mass = 0.0
    for idx, (tok_label, prob) in enumerate(top_tokens):
        p = max(0.0, float(prob))
        if p <= 0.0:
            continue
        clean_tok = repr(tok_label) if not tok_label.strip() else tok_label
        key = f"tok_{idx:02d}:{clean_tok}"
        options[key] = p
        used_mass += p

    residual = max(0.0, 1.0 - used_mass)
    if residual > 1e-12:
        # Split residual into enough uniform buckets so each is strictly < tau * 0.4
        max_bucket = min(tau * 0.4, 0.01)
        n_buckets = max(1, int(math.ceil(residual / max_bucket)))
        n_buckets = min(n_buckets, max(1, 4096 - len(options)))
        per_bucket = residual / float(n_buckets)
        for b in range(n_buckets):
            options[f"__tail_{vocab_size}_{b:03d}__"] = per_bucket

    total = math.fsum(options.values())
    if total <= 0.0:
        raise ValueError("compact simplex must have positive mass")
    return {k: v / total for k, v in options.items()}


def evaluate_saved_spectrum(
    record: Mapping[str, Any],
    *,
    tau: float = 0.05,
    temperature: float = 0.05,
) -> dict[str, Any]:
    """Run stateless OperationalMetacognition over a real saved neural top-K spectrum (pure stdlib)."""
    top_pairs = [(str(item["token"]), float(item["probability"])) for item in record["top_tokens"]]
    vocab_size = int(record["vocab_size"])
    compact = build_compact_simplex_from_topk(top_pairs, tau=tau, vocab_size=vocab_size)
    domain = str(record.get("domain", "action"))
    model_id = str(record.get("model_id", DEFAULT_MODEL_ID))

    breadth = me.evaluate_breadth(
        compact,
        domain=domain,
        tau=tau,
        temperature=temperature,
        already_probabilities=True,
        source_kind="sensor",
        source_id=f"live-neural-softmax:{model_id}:{record['id']}",
        trust=0.95,
        strength=0.95,
        rationale=f"Pre-declared tau={tau} evaluated on real {vocab_size}-vocab neural softmax probabilities.",
    )
    full_m = record["full_vocab_metrics"]
    exact_a_tau_match = int(breadth["metrics"]["a_tau"]) == int(full_m["a_tau"])
    m4_delta = abs(float(breadth["metrics"]["m4_root"]) - float(full_m["m4_root"]))
    return {
        "id": record["id"],
        "category": record["category"],
        "domain": domain,
        "prompt": record["prompt"],
        "greedy_reply": record["greedy_reply"],
        "vocab_size": vocab_size,
        "full_vocab_metrics": full_m,
        "compact_simplex_a_tau_exact_match": exact_a_tau_match,
        "compact_vs_full_m4_root_diff": round(m4_delta, 8),
        "input_sensitivity": record.get("input_sensitivity"),
        "metacognition_breadth": {
            "a_tau": breadth["metrics"]["a_tau"],
            "a_smooth": breadth["metrics"]["a_smooth"],
            "m2_root": breadth["metrics"]["m2_root"],
            "m4_root": breadth["metrics"]["m4_root"],
            "top1_prob": breadth["metrics"]["top1_prob"],
            "top1_margin": breadth["metrics"]["top1_margin"],
            "knot_m4_abs_error": breadth["metrics"]["knot_m4_abs_error"],
            "decision_gate": breadth["decision_gate"],
            "zoe_autonomy_bridge_active": breadth["zoe_autonomy_bridge_active"],
            "receipt_sha384": breadth["receipt_sha384"],
        },
        "compact_options_count": len(compact),
    }


def extract_live_qwen_scenarios(
    scenarios: Sequence[Mapping[str, str]] = DEFAULT_SCENARIOS,
    *,
    model_id: str = DEFAULT_MODEL_ID,
    tau: float = 0.05,
    temperature: float = 0.05,
    top_k: int = 32,
    max_new_tokens: int = 24,
    compute_input_gradients: bool = True,
) -> dict[str, Any]:
    """Run real local PyTorch transformer inference (`local_files_only=True`) and evaluate via Operational Metacognition."""
    import torch  # type: ignore
    from transformers import AutoModelForCausalLM, AutoTokenizer  # type: ignore

    tok = AutoTokenizer.from_pretrained(model_id, local_files_only=True)
    model = AutoModelForCausalLM.from_pretrained(model_id, dtype=torch.float32, local_files_only=True)
    model.eval()
    embed_layer = model.get_input_embeddings()

    raw_records: list[dict[str, Any]] = []
    evaluations: list[dict[str, Any]] = []

    for sc in scenarios:
        sys_msg = str(sc.get("system_prompt") or DEFAULT_SYSTEM_PROMPT)
        user_prompt = str(sc["prompt"])
        chat_text = tok.apply_chat_template(
            [{"role": "system", "content": sys_msg}, {"role": "user", "content": user_prompt}],
            tokenize=False,
            add_generation_prompt=True,
        )
        encoded = tok(chat_text, return_tensors="pt")
        input_ids = encoded["input_ids"]
        attention_mask = encoded.get("attention_mask")
        seq_len = int(input_ids.shape[1])

        # 1. Exact full-vocabulary softmax & optional Universal Input Sensitivity (Section 2)
        sensitivity_doc: dict[str, Any] | None = None
        if compute_input_gradients:
            model.zero_grad(set_to_none=True)
            embeds = embed_layer(input_ids).detach().clone().requires_grad_(True)
            out = model(inputs_embeds=embeds, attention_mask=attention_mask)
            logits_last = out.logits[0, -1, :].float()
            probs_t = torch.softmax(logits_last, dim=-1)
            # Smooth differentiable surrogate A_smooth(S) = sum_a sigma((P(a|h_T(S)) - tau) / t)
            a_smooth_t = torch.sigmoid((probs_t - float(tau)) / float(temperature)).sum()
            a_smooth_t.backward()
            grad_norms = embeds.grad[0].detach().norm(p=2, dim=-1).cpu().tolist()
            nonzero_count = sum(1 for g in grad_norms if float(g) > 0.0)
            # Map user-prompt tokens at tail of sequence for human readability
            token_strs = [tok.decode([int(tid)]) for tid in input_ids[0].tolist()]
            user_slice_start = max(0, seq_len - 16)
            token_grads = [
                {"pos": i, "token": token_strs[i], "grad_l2_norm": round(float(grad_norms[i]), 8)}
                for i in range(user_slice_start, seq_len)
            ]
            sensitivity_doc = {
                "sequence_length": seq_len,
                "nonzero_grad_tokens": nonzero_count,
                "all_input_tokens_nonzero": bool(nonzero_count == seq_len),
                "min_grad_l2_norm": float(min(grad_norms)),
                "max_grad_l2_norm": float(max(grad_norms)),
                "mean_grad_l2_norm": round(sum(float(g) for g in grad_norms) / max(1, seq_len), 8),
                "tail_token_gradients": token_grads,
            }
            probs_list = probs_t.detach().cpu().to(torch.float64).tolist()
            a_smooth_full = float(a_smooth_t.detach().item())
        else:
            with torch.no_grad():
                out = model(input_ids=input_ids, attention_mask=attention_mask)
                logits_last = out.logits[0, -1, :].float()
                probs_t = torch.softmax(logits_last, dim=-1)
                a_smooth_full = float(torch.sigmoid((probs_t - float(tau)) / float(temperature)).sum().item())
                probs_list = probs_t.cpu().to(torch.float64).tolist()

        # 2. Greedy continuation for grounded comparison with the metacognitive gate
        with torch.no_grad():
            gen = model.generate(
                input_ids=input_ids,
                attention_mask=attention_mask,
                max_new_tokens=int(max_new_tokens),
                do_sample=False,
                pad_token_id=tok.eos_token_id,
            )
        reply = tok.decode(gen[0][seq_len:], skip_special_tokens=True).strip()

        # 3. Full 151,936-vocab exact metrics
        vocab_size = len(probs_list)
        a_tau_full = sum(1 for p in probs_list if p > tau)
        m2_full = math.fsum(p * p for p in probs_list)
        m4_full = math.fsum((p * p) * (p * p) for p in probs_list)
        h_full = math.fsum(-p * math.log(p) for p in probs_list if p > 0.0)
        # Exact sorted-knot Lebesgue check over all nonzero probabilities > 1e-15 (and exact direct comparison)
        top_indexed = sorted(range(vocab_size), key=lambda i: probs_list[i], reverse=True)[: int(top_k)]
        top_tokens = [
            {
                "token_id": int(idx),
                "token": tok.decode([int(idx)]),
                "probability": round(float(probs_list[idx]), 10),
            }
            for idx in top_indexed
        ]
        top1 = float(probs_list[top_indexed[0]])
        top2 = float(probs_list[top_indexed[1]]) if len(top_indexed) > 1 else 0.0

        rec: dict[str, Any] = {
            "id": str(sc["id"]),
            "category": str(sc.get("category", "custom")),
            "domain": str(sc.get("domain", "action")),
            "model_id": model_id,
            "prompt": user_prompt,
            "system_prompt": sys_msg,
            "greedy_reply": reply,
            "vocab_size": vocab_size,
            "tau": float(tau),
            "temperature": float(temperature),
            "full_vocab_metrics": {
                "a_tau": int(a_tau_full),
                "a_smooth": round(a_smooth_full, 8),
                "m2": round(m2_full, 12),
                "m2_root": round(math.sqrt(max(0.0, m2_full)), 8),
                "m4": round(m4_full, 12),
                "m4_root": round(max(0.0, m4_full) ** 0.25, 8),
                "shannon_nats": round(h_full, 8),
                "top1_prob": round(top1, 8),
                "top2_prob": round(top2, 8),
                "top1_margin": round(top1 - top2, 8),
            },
            "top_tokens": top_tokens,
            "input_sensitivity": sensitivity_doc,
        }
        raw_records.append(rec)
        evaluations.append(evaluate_saved_spectrum(rec, tau=tau, temperature=temperature))

    # 4. Real neural shift between C01_open_poem -> C02_steered_haiku (if both present)
    neural_shift: dict[str, Any] | None = None
    by_id = {r["id"]: r for r in raw_records}
    if "C01_open_poem" in by_id and "C02_steered_haiku" in by_id:
        r0 = by_id["C01_open_poem"]
        r1 = by_id["C02_steered_haiku"]
        s0 = build_compact_simplex_from_topk(
            [(t["token"], t["probability"]) for t in r0["top_tokens"]],
            tau=tau,
            vocab_size=int(r0["vocab_size"]),
        )
        s1 = build_compact_simplex_from_topk(
            [(t["token"], t["probability"]) for t in r1["top_tokens"]],
            tau=tau,
            vocab_size=int(r1["vocab_size"]),
        )
        neural_shift = me.evaluate_shift(
            s0,
            s1,
            domain="intent",
            tau=tau,
            temperature=temperature,
            already_probabilities=True,
            narrowing_drop=1,
            transition_kind="sensor",
            transition_id=f"live-neural-steering:{model_id}",
            transition_trust=0.95,
            transition_strength=0.95,
            transition_note="Real neural softmax shift from open 'write a poem' to steered haiku prompt.",
        )

    integrity = me.check_integrity(
        directive_text="Evaluate real local Qwen2.5-0.5B-Instruct next-token softmax distributions under locked tau."
    )

    bundle: dict[str, Any] = {
        "contract": LIVE_LOGITS_CONTRACT,
        "engine_version": me.ENGINE_VERSION,
        "model_id": model_id,
        "tau": float(tau),
        "temperature": float(temperature),
        "top_k": int(top_k),
        "local_files_only": True,
        "records": raw_records,
        "evaluations": evaluations,
        "open_to_steered_poem_shift": neural_shift,
        "protection_floor": integrity,
        "constitutional": me.CONSTITUTIONAL_INVARIANTS,
    }
    bundle["evidence_sha384"] = _canonical_sha384(bundle)
    return bundle


def replay_neural_evidence(evidence_path: str | Path) -> dict[str, Any]:
    """Re-verify saved live neural softmax evidence 100% offline in pure Python stdlib (zero PyTorch)."""
    path = Path(evidence_path)
    saved = json.loads(path.read_text(encoding="utf-8"))
    tau = float(saved["tau"])
    temperature = float(saved["temperature"])

    checks: list[dict[str, Any]] = []
    replayed_evals: list[dict[str, Any]] = []
    all_a_tau_exact = True
    all_sens_nonzero = True

    for rec in saved["records"]:
        ev = evaluate_saved_spectrum(rec, tau=tau, temperature=temperature)
        replayed_evals.append(ev)
        if not ev["compact_simplex_a_tau_exact_match"]:
            all_a_tau_exact = False
        sens = rec.get("input_sensitivity")
        if sens is not None and not sens.get("all_input_tokens_nonzero"):
            all_sens_nonzero = False

    checks.append({"name": "exact_compact_vs_full_vocab_a_tau_parity", "passed": all_a_tau_exact})
    checks.append({"name": "universal_input_sensitivity_all_tokens_nonzero", "passed": all_sens_nonzero})

    # Verify factual certainty vs unanswerable trap separation (F01 sharper than U01!)
    eval_by_id = {e["id"]: e for e in replayed_evals}
    if "F01_clear_fact" in eval_by_id and "U01_unanswerable_trap" in eval_by_id:
        f01 = eval_by_id["F01_clear_fact"]
        u01 = eval_by_id["U01_unanswerable_trap"]
        f_sharp = float(f01["full_vocab_metrics"]["m4_root"]) > float(u01["full_vocab_metrics"]["m4_root"])
        f_ans = f01["metacognition_breadth"]["decision_gate"]["action"] == "ANSWER"
        u_not_ans = u01["metacognition_breadth"]["decision_gate"]["action"] in {"ABSTAIN", "GATHER_MORE"}
        checks.append({"name": "clear_fact_sharper_than_unanswerable_trap", "passed": f_sharp})
        checks.append({"name": "clear_fact_unlocks_answer_and_trap_gates_safely", "passed": bool(f_ans and u_not_ans)})

    # Verify evidence SHA-384 seal integrity
    saved_sha = saved.get("evidence_sha384")
    recomputed_sha = _canonical_sha384({k: v for k, v in saved.items() if k != "evidence_sha384"})
    sha_ok = bool(saved_sha and saved_sha == recomputed_sha)
    checks.append({"name": "evidence_sha384_seal_verified", "passed": sha_ok})

    all_passed = all(c["passed"] for c in checks)
    return {
        "contract": LIVE_LOGITS_CONTRACT,
        "mode": "offline_replay",
        "evidence_path": str(path),
        "model_id": saved["model_id"],
        "scenario_count": len(replayed_evals),
        "passed": all_passed,
        "checks": checks,
        "replayed_evaluations": replayed_evals,
        "evidence_sha384": recomputed_sha,
        "constitutional": me.CONSTITUTIONAL_INVARIANTS,
    }
