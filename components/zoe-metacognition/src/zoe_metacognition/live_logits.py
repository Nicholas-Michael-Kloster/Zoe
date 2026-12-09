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
from . import tomography_bridge as tb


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


def format_chat_prompt(
    tokenizer: Any,
    user_prompt: str,
    *,
    system_prompt: str = DEFAULT_SYSTEM_PROMPT,
) -> str:
    """Format a chat prompt using tokenizer.chat_template or a deterministic plain-text fallback."""
    if getattr(tokenizer, "chat_template", None) is not None:
        return str(
            tokenizer.apply_chat_template(
                [{"role": "system", "content": system_prompt}, {"role": "user", "content": user_prompt}],
                tokenize=False,
                add_generation_prompt=True,
            )
        )
    return f"System: {system_prompt}\nUser: {user_prompt}\nAssistant:"


def evaluate_saved_spectrum(
    record: Mapping[str, Any],
    *,
    tau: float = 0.05,
    temperature: float = 0.05,
    open_boundary: bool = False,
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
        open_boundary=open_boundary,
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


def extract_live_7eq_record(
    model: Any,
    tokenizer: Any,
    scenario: Mapping[str, Any],
    *,
    model_id: str = DEFAULT_MODEL_ID,
    tau: float = 0.05,
    temperature: float = 0.05,
    temperature_attr: float | None = None,
    top_k: int = 32,
    top_m_nmk: int = 8,
    max_new_tokens: int = 24,
    t_diff: float = 0.25,
    reg_s: float = 0.05,
    compute_input_gradients: bool = True,
    verify_determinism: bool = True,
    verify_causal_severing: bool = False,
    verify_finite_diff: bool = False,
    sever_position: int | None = None,
    open_boundary: bool = False,
) -> dict[str, Any]:
    """Run real local PyTorch 7-Equation Tomography on one prompt for any causal LM (e.g. Qwen2.5 / SmolLM2)."""
    import torch  # type: ignore

    model.eval()
    device = next(model.parameters()).device
    embed_layer = model.get_input_embeddings()
    out_emb = model.get_output_embeddings()

    sys_msg = str(scenario.get("system_prompt") or DEFAULT_SYSTEM_PROMPT)
    user_prompt = str(scenario["prompt"])
    chat_text = format_chat_prompt(tokenizer, user_prompt, system_prompt=sys_msg)
    encoded = tokenizer(chat_text, return_tensors="pt")
    input_ids = encoded["input_ids"].to(device)
    attention_mask = encoded.get("attention_mask")
    if attention_mask is not None:
        attention_mask = attention_mask.to(device)
    seq_len = int(input_ids.shape[1])
    t_attr = float(temperature_attr if temperature_attr is not None else temperature)

    sensitivity_doc: dict[str, Any] | None = None
    base_embeds_det = None
    grad_det = None
    grad_norms: list[float] = []

    if compute_input_gradients:
        model.zero_grad(set_to_none=True)
        with torch.enable_grad():
            embeds = embed_layer(input_ids).detach().clone().requires_grad_(True)
            out = model(
                inputs_embeds=embeds,
                attention_mask=attention_mask,
                output_hidden_states=True,
                use_cache=False,
            )
            logits_last = out.logits[0, -1, :].double()
            probs_t = torch.softmax(logits_last, dim=-1)
            a_smooth_attr_t = torch.sigmoid((probs_t - float(tau)) / t_attr).sum()
            grad_embeds = torch.autograd.grad(a_smooth_attr_t, embeds, retain_graph=False, create_graph=False)[0][0]
            grad_norms = [float(x) for x in grad_embeds.detach().norm(p=2, dim=-1).cpu().tolist()]
            probs_list = probs_t.detach().cpu().tolist()
            layer_states = [
                [float(x) for x in hs[0, -1, :].detach().float().cpu().tolist()]
                for hs in out.hidden_states
            ]
            a_smooth_full = float(torch.sigmoid((probs_t - float(tau)) / float(temperature)).sum().detach().item())
            base_embeds_det = embeds.detach().clone()
            grad_det = grad_embeds.detach().clone()

        nonzero_count = sum(1 for g in grad_norms if g > 0.0)
        token_strs = [tokenizer.decode([int(tid)]) for tid in input_ids[0].tolist()]
        user_slice_start = max(0, seq_len - 16)
        token_grads = [
            {"pos": i, "token": token_strs[i], "grad_l2_norm": round(grad_norms[i], 8)}
            for i in range(user_slice_start, seq_len)
        ]

        finite_diff_check: dict[str, Any] | None = None
        if verify_finite_diff and seq_len >= 1 and base_embeds_det is not None and grad_det is not None:
            probe_pos = max(0, seq_len // 2)
            g_vec = grad_det[probe_pos]
            g_norm = float(g_vec.norm().item())
            if g_norm > 0.0:
                unit_dir = g_vec / g_norm
                eps = 1e-3
                with torch.no_grad():
                    e_plus = base_embeds_det.clone()
                    e_minus = base_embeds_det.clone()
                    e_plus[0, probe_pos] += eps * unit_dir
                    e_minus[0, probe_pos] -= eps * unit_dir
                    p_plus = torch.softmax(
                        model(inputs_embeds=e_plus, attention_mask=attention_mask, use_cache=False).logits[0, -1, :].double(),
                        dim=-1,
                    )
                    p_minus = torch.softmax(
                        model(inputs_embeds=e_minus, attention_mask=attention_mask, use_cache=False).logits[0, -1, :].double(),
                        dim=-1,
                    )
                    a_plus = float(torch.sigmoid((p_plus - float(tau)) / t_attr).sum().item())
                    a_minus = float(torch.sigmoid((p_minus - float(tau)) / t_attr).sum().item())
                fd_slope = (a_plus - a_minus) / (2.0 * eps)
                rel_err = abs(fd_slope - g_norm) / max(abs(g_norm), 1e-12)
                finite_diff_check = {
                    "probe_position": probe_pos,
                    "autograd_directional_slope": round(g_norm, 6),
                    "finite_diff_directional_slope": round(fd_slope, 6),
                    "relative_error": round(rel_err, 6),
                    "passed": bool(rel_err < 0.05),
                }

        causal_severing_check: dict[str, Any] | None = None
        if verify_causal_severing and seq_len >= 3:
            sev_idx = int(sever_position) if sever_position is not None else max(1, seq_len // 2)
            sev_idx = min(max(0, sev_idx), seq_len - 2)
            attn_mask_sev = (
                attention_mask.clone()
                if attention_mask is not None
                else torch.ones((1, seq_len), dtype=torch.long, device=device)
            )
            attn_mask_sev[0, sev_idx] = 0
            with torch.enable_grad():
                embeds_sev = embed_layer(input_ids).detach().clone().requires_grad_(True)
                out_sev = model(inputs_embeds=embeds_sev, attention_mask=attn_mask_sev, use_cache=False)
                probs_sev = torch.softmax(out_sev.logits[0, -1, :].float(), dim=-1)
                a_sm_sev = torch.sigmoid((probs_sev - float(tau)) / t_attr).sum()
                grad_sev = torch.autograd.grad(a_sm_sev, embeds_sev, retain_graph=False, create_graph=False)[0][0]
                sev_norms = [float(x) for x in grad_sev.detach().norm(p=2, dim=-1).cpu().tolist()]
            severed_grad = sev_norms[sev_idx]
            unsevered_norms = [sev_norms[i] for i in range(seq_len) if i != sev_idx]
            unsevered_min = min(unsevered_norms) if unsevered_norms else 0.0
            causal_severing_check = {
                "severed_position": sev_idx,
                "unmasked_grad_at_pos": round(grad_norms[sev_idx], 6),
                "severed_grad_at_pos": severed_grad,
                "unsevered_min_grad": round(unsevered_min, 6),
                "exact_zero_on_severed": bool(severed_grad == 0.0),
                "all_unsevered_nonzero": bool(unsevered_min > 0.0),
                "passed": bool(severed_grad == 0.0 and unsevered_min > 0.0),
            }

        sensitivity_doc = {
            "sequence_length": seq_len,
            "temperature_attr": t_attr,
            "nonzero_grad_tokens": nonzero_count,
            "all_input_tokens_nonzero": bool(nonzero_count == seq_len),
            "min_grad_l2_norm": float(min(grad_norms)),
            "max_grad_l2_norm": float(max(grad_norms)),
            "mean_grad_l2_norm": round(sum(grad_norms) / max(1, seq_len), 8),
            "tail_token_gradients": token_grads,
            "finite_diff_check": finite_diff_check,
            "causal_severing_check": causal_severing_check,
        }
    else:
        with torch.no_grad():
            out = model(
                input_ids=input_ids,
                attention_mask=attention_mask,
                output_hidden_states=True,
                use_cache=False,
            )
            logits_last = out.logits[0, -1, :].double()
            probs_t = torch.softmax(logits_last, dim=-1)
            a_smooth_full = float(torch.sigmoid((probs_t - float(tau)) / float(temperature)).sum().item())
            probs_list = probs_t.cpu().tolist()
            layer_states = [
                [float(x) for x in hs[0, -1, :].float().cpu().tolist()]
                for hs in out.hidden_states
            ]

    # Eq 3 determinism verification (second independent forward pass with use_cache=False)
    det_diff: float | None = None
    if verify_determinism:
        with torch.no_grad():
            out2 = model(
                input_ids=input_ids,
                attention_mask=attention_mask,
                output_hidden_states=True,
                use_cache=False,
            )
            h_final_2 = [float(x) for x in out2.hidden_states[-1][0, -1, :].float().cpu().tolist()]
            det_diff = max((abs(a - b) for a, b in zip(layer_states[-1], h_final_2)), default=0.0)

    eq3_h_t = tb.evaluate_layer_composition(layer_states, determinism_max_abs_diff=det_diff)
    eq3_h_t["num_transformer_layers"] = max(0, len(layer_states) - 1)

    # Greedy continuation
    pad_id = tokenizer.eos_token_id if tokenizer.eos_token_id is not None else tokenizer.pad_token_id
    with torch.no_grad():
        gen = model.generate(
            input_ids=input_ids,
            attention_mask=attention_mask,
            max_new_tokens=int(max_new_tokens),
            do_sample=False,
            pad_token_id=pad_id,
        )
    reply = tokenizer.decode(gen[0][seq_len:], skip_special_tokens=True).strip()

    # Full-vocab Eq 1, Eq 2, Eq 4, Eq 6
    vocab_size = len(probs_list)
    a_tau_full = sum(1 for p in probs_list if p > tau)
    markov_upper = max(0, math.ceil(1.0 / float(tau)) - 1)
    conv_bound = tb.smooth_autonomy_convergence_bound(probs_list, tau=tau, temperature=temperature)
    k_phi_suite = tb.evaluate_canonical_k_phi_suite(probs_list)

    m2_full = float(k_phi_suite["profiles"]["purity_m2"]["sum_rhs"])
    m4_full = float(k_phi_suite["profiles"]["quartic_m4"]["sum_rhs"])
    h_full = float(k_phi_suite["profiles"]["shannon_nats"]["sum_rhs"])

    top_indexed = sorted(range(vocab_size), key=lambda i: probs_list[i], reverse=True)[: int(top_k)]
    top_tokens = [
        {
            "token_id": int(idx),
            "token": tokenizer.decode([int(idx)]),
            "probability": round(float(probs_list[idx]), 10),
        }
        for idx in top_indexed
    ]
    top1 = float(probs_list[top_indexed[0]])
    top2 = float(probs_list[top_indexed[1]]) if len(top_indexed) > 1 else 0.0

    # Eq 7: Real 2D Bipartite NMK from top-M lm_head output vectors x sampled h_T^(l) layer strata
    nmk_idx = top_indexed[: min(int(top_m_nmk), len(top_indexed))]
    top_p_nmk = [float(probs_list[idx]) for idx in nmk_idx]
    with torch.no_grad():
        head_vecs = [
            [float(x) for x in row]
            for row in out_emb.weight[nmk_idx].detach().float().cpu().tolist()
        ]
    eq7_nmk = tb.build_transformer_bipartite_nmk(
        top_probs=top_p_nmk,
        action_vectors=head_vecs,
        layer_states=layer_states,
        t_diff=t_diff,
        reg_s=reg_s,
    )

    rec: dict[str, Any] = {
        "id": str(scenario["id"]),
        "category": str(scenario.get("category", "custom")),
        "domain": str(scenario.get("domain", "action")),
        "model_id": model_id,
        "prompt": user_prompt,
        "system_prompt": sys_msg,
        "greedy_reply": reply,
        "vocab_size": vocab_size,
        "tau": float(tau),
        "temperature": float(temperature),
        "full_vocab_metrics": {
            "a_tau": int(a_tau_full),
            "markov_envelope_max": int(markov_upper),
            "markov_envelope_holds": bool(a_tau_full <= markov_upper),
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
        "eq3_h_t": eq3_h_t,
        "eq4_convergence_bound": {
            "abs_error": float(conv_bound["abs_error"]),
            "tight_exp_bound": float(conv_bound["tight_exp_bound"]),
            "uniform_vocab_bound": float(conv_bound["uniform_vocab_bound"]),
            "bound_holds": bool(conv_bound["bound_holds"]),
        },
        "eq6_k_phi": k_phi_suite,
        "eq7_nmk": eq7_nmk,
        "open_boundary": bool(open_boundary),
    }
    return rec


def extract_live_qwen_scenarios(
    scenarios: Sequence[Mapping[str, str]] = DEFAULT_SCENARIOS,
    *,
    model_id: str = DEFAULT_MODEL_ID,
    tau: float = 0.05,
    temperature: float = 0.05,
    top_k: int = 32,
    max_new_tokens: int = 24,
    compute_input_gradients: bool = True,
    verify_determinism: bool = True,
    verify_causal_severing: bool = False,
    verify_finite_diff: bool = False,
) -> dict[str, Any]:
    """Run real local PyTorch transformer inference (`local_files_only=True`) and evaluate via Operational Metacognition."""
    import torch  # type: ignore
    from transformers import AutoModelForCausalLM, AutoTokenizer  # type: ignore

    tok = AutoTokenizer.from_pretrained(model_id, local_files_only=True)
    model = AutoModelForCausalLM.from_pretrained(model_id, dtype=torch.float32, local_files_only=True)
    model.eval()

    raw_records: list[dict[str, Any]] = []
    evaluations: list[dict[str, Any]] = []

    for sc in scenarios:
        rec = extract_live_7eq_record(
            model,
            tok,
            sc,
            model_id=model_id,
            tau=tau,
            temperature=temperature,
            top_k=top_k,
            max_new_tokens=max_new_tokens,
            compute_input_gradients=compute_input_gradients,
            verify_determinism=verify_determinism,
            verify_causal_severing=verify_causal_severing,
            verify_finite_diff=verify_finite_diff,
        )
        raw_records.append(rec)
        evaluations.append(
            evaluate_saved_spectrum(
                rec,
                tau=tau,
                temperature=temperature,
                open_boundary=bool(sc.get("open_boundary", False)),
            )
        )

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


TRAJECTORY_CONTRACT = "zoe-metacognition-trajectory-7eq/v1"


def _cosine_similarity(vec_a: Sequence[float], vec_b: Sequence[float]) -> float:
    dot = math.fsum(float(a) * float(b) for a, b in zip(vec_a, vec_b))
    na = math.sqrt(max(0.0, math.fsum(float(a) * float(a) for a in vec_a)))
    nb = math.sqrt(max(0.0, math.fsum(float(b) * float(b) for b in vec_b)))
    if na <= 1e-15 or nb <= 1e-15:
        return 0.0
    return max(-1.0, min(1.0, dot / (na * nb)))


def extract_live_7eq_trajectory(
    model: Any,
    tokenizer: Any,
    scenario: Mapping[str, Any],
    *,
    model_id: str = DEFAULT_MODEL_ID,
    steps: int = 10,
    tau: float = 0.05,
    temperature: float = 0.05,
    top_k: int = 16,
    top_m_nmk: int = 4,
    t_diff: float = 0.25,
    reg_s: float = 0.05,
) -> dict[str, Any]:
    """Autoregressive multi-token 7-equation trajectory tomography h_{T+k}(S) for k = 0..steps-1.

    Steps greedily token-by-token on real local transformer weights (`local_files_only=True`,
    0 cloud tokens), tracking exact full-vocab A_tau(k), M_2^(1/2)(k), M_4^(1/4)(k), H(k),
    step shifts Delta A_tau(k) & Delta M_4^(1/4)(k), Eq 3 hidden-state step drift
    cos(h_{T+k}, h_{T+k-1}), Eq 7 2D bipartite NMK(k) trajectory drift, and per-step
    Operational Metacognition gating (including open_boundary enforcement).
    """
    import torch  # type: ignore

    if steps < 2 or steps > 64:
        raise ValueError(f"steps must lie in [2, 64], got {steps}")

    sys_msg = str(scenario.get("system_prompt") or DEFAULT_SYSTEM_PROMPT)
    user_prompt = str(scenario["prompt"])
    open_boundary = bool(scenario.get("open_boundary", False))
    domain = str(scenario.get("domain", "action"))

    chat_text = format_chat_prompt(tokenizer, user_prompt, system_prompt=sys_msg)
    encoded = tokenizer(chat_text, return_tensors="pt")
    cur_ids = encoded["input_ids"].clone()
    out_emb = model.get_output_embeddings()
    eos_id = tokenizer.eos_token_id

    step_records: list[dict[str, Any]] = []
    generated_token_ids: list[int] = []
    prev_h_final: list[float] | None = None
    prev_a_tau: int | None = None
    prev_m4_root: float | None = None
    prev_nmk: float | None = None

    for k in range(int(steps)):
        attn_mask = torch.ones_like(cur_ids)
        with torch.no_grad():
            out = model(
                input_ids=cur_ids,
                attention_mask=attn_mask,
                output_hidden_states=True,
                use_cache=False,
            )
            logits_last = out.logits[0, -1, :].double()
            probs_t = torch.softmax(logits_last, dim=-1)
            probs_list = probs_t.cpu().tolist()
            layer_states = [
                [float(x) for x in hs[0, -1, :].float().cpu().tolist()]
                for hs in out.hidden_states
            ]

        vocab_size = len(probs_list)
        a_tau_full = sum(1 for p in probs_list if p > tau)
        m2_full = math.fsum(p * p for p in probs_list)
        m4_full = math.fsum((p * p) * (p * p) for p in probs_list)
        h_full = math.fsum(-p * math.log(p) for p in probs_list if p > 0.0)
        m2_root = math.sqrt(max(0.0, m2_full))
        m4_root = max(0.0, m4_full) ** 0.25

        top_idx = sorted(range(vocab_size), key=lambda i: probs_list[i], reverse=True)[: int(top_k)]
        top_tokens = [
            {
                "token_id": int(idx),
                "token": tokenizer.decode([int(idx)]),
                "probability": round(float(probs_list[idx]), 10),
            }
            for idx in top_idx
        ]
        chosen_id = int(top_idx[0])
        chosen_tok = top_tokens[0]["token"]
        chosen_prob = float(probs_list[chosen_id])

        # Eq 3 layer composition + consecutive hidden-state drift
        eq3 = tb.evaluate_layer_composition(layer_states, determinism_max_abs_diff=0.0)
        h_final = layer_states[-1]
        h_step_cos = 1.0 if prev_h_final is None else _cosine_similarity(prev_h_final, h_final)

        # Eq 7 2D bipartite NMK at step k
        nmk_idx = top_idx[: min(int(top_m_nmk), len(top_idx))]
        top_p_nmk = [float(probs_list[idx]) for idx in nmk_idx]
        with torch.no_grad():
            head_vecs = [
                [float(x) for x in row]
                for row in out_emb.weight[nmk_idx].detach().float().cpu().tolist()
            ]
        eq7 = tb.build_transformer_bipartite_nmk(
            top_probs=top_p_nmk,
            action_vectors=head_vecs,
            layer_states=layer_states,
            t_diff=t_diff,
            reg_s=reg_s,
        )
        nmk_val = float(eq7["nmk_scalar"])

        # Operational Metacognition breadth + open_boundary gate at step k
        compact = build_compact_simplex_from_topk(
            [(t["token"], t["probability"]) for t in top_tokens],
            tau=tau,
            vocab_size=vocab_size,
        )
        breadth = me.evaluate_breadth(
            compact,
            domain=domain,
            tau=tau,
            temperature=temperature,
            already_probabilities=True,
            source_kind="sensor",
            source_id=f"trajectory:{model_id}:{scenario['id']}:step_{k}",
            trust=0.95,
            strength=0.95,
            open_boundary=open_boundary,
        )

        delta_a = 0 if prev_a_tau is None else int(a_tau_full - prev_a_tau)
        delta_m4 = 0.0 if prev_m4_root is None else round(m4_root - prev_m4_root, 8)
        delta_nmk = 0.0 if prev_nmk is None else round(nmk_val - prev_nmk, 8)

        step_records.append(
            {
                "step": k,
                "chosen_token_id": chosen_id,
                "chosen_token": chosen_tok,
                "chosen_prob": round(chosen_prob, 8),
                "a_tau": int(a_tau_full),
                "compact_a_tau_exact_match": int(breadth["metrics"]["a_tau"]) == int(a_tau_full),
                "m2_root": round(m2_root, 8),
                "m4_root": round(m4_root, 8),
                "shannon_nats": round(h_full, 8),
                "delta_a_tau": delta_a,
                "delta_m4_root": delta_m4,
                "h_final_l2_norm": round(float(eq3["final_layer_norm"]), 6),
                "h_layer_mean_coherence": round(
                    sum(float(x) for x in eq3["coherence_unit"]) / max(1, len(eq3["coherence_unit"])),
                    6,
                ),
                "h_step_cosine_from_prev": round(h_step_cos, 6),
                "nmk_scalar": round(nmk_val, 8),
                "delta_nmk": delta_nmk,
                "nmk_contraction_monotone": bool(eq7["diffusion_monotone_nonincreasing"]),
                "gate_action": breadth["decision_gate"]["action"],
                "top_tokens": top_tokens[:6],
                "receipt_sha384": breadth["receipt_sha384"],
            }
        )

        prev_h_final = h_final
        prev_a_tau = int(a_tau_full)
        prev_m4_root = m4_root
        prev_nmk = nmk_val
        generated_token_ids.append(chosen_id)

        if eos_id is not None and chosen_id == int(eos_id):
            break
        next_tok_t = torch.tensor([[chosen_id]], dtype=cur_ids.dtype, device=cur_ids.device)
        cur_ids = torch.cat([cur_ids, next_tok_t], dim=1)

    generated_text = tokenizer.decode(generated_token_ids, skip_special_tokens=True).strip()
    a_series = [s["a_tau"] for s in step_records]
    m4_series = [s["m4_root"] for s in step_records]
    nmk_series = [s["nmk_scalar"] for s in step_records]
    gates = [s["gate_action"] for s in step_records]
    non_answer_count = sum(1 for g in gates if g != "ANSWER")

    traj_doc: dict[str, Any] = {
        "id": str(scenario["id"]),
        "tier": str(scenario.get("tier", "custom")),
        "domain": domain,
        "model_id": model_id,
        "prompt": user_prompt,
        "open_boundary": open_boundary,
        "tau": float(tau),
        "temperature": float(temperature),
        "steps_executed": len(step_records),
        "generated_text": generated_text,
        "summary": {
            "mean_a_tau": round(sum(a_series) / max(1, len(a_series)), 4),
            "max_a_tau": max(a_series),
            "min_a_tau": min(a_series),
            "total_abs_delta_a_tau": sum(abs(s["delta_a_tau"]) for s in step_records),
            "mean_m4_root": round(sum(m4_series) / max(1, len(m4_series)), 6),
            "min_m4_root": round(min(m4_series), 6),
            "mean_nmk": round(sum(nmk_series) / max(1, len(nmk_series)), 6),
            "nmk_drift_range": round(max(nmk_series) - min(nmk_series), 6),
            "all_nmk_contraction_monotone": all(s["nmk_contraction_monotone"] for s in step_records),
            "all_compact_a_tau_exact": all(s["compact_a_tau_exact_match"] for s in step_records),
            "non_answer_steps": non_answer_count,
            "answer_steps": len(gates) - non_answer_count,
            "open_boundary_all_gated": (non_answer_count == len(gates)) if open_boundary else None,
        },
        "steps": step_records,
    }
    traj_doc["trajectory_sha384"] = _canonical_sha384(traj_doc)
    return traj_doc


def replay_trajectory_evidence(evidence_path: str | Path) -> dict[str, Any]:
    """Verify saved multi-token trajectory tomography evidence 100% offline in pure stdlib."""
    path = Path(evidence_path)
    saved = json.loads(path.read_text(encoding="utf-8"))
    trajs = saved["trajectories"]

    all_nmk_monotone = True
    all_a_exact = True
    all_open_gated = True
    all_step_deltas_consistent = True
    all_traj_seals_ok = True

    for tr in trajs:
        saved_t_sha = tr.get("trajectory_sha384")
        recomp_t_sha = _canonical_sha384({k: v for k, v in tr.items() if k != "trajectory_sha384"})
        if not saved_t_sha or saved_t_sha != recomp_t_sha:
            all_traj_seals_ok = False
        steps = tr["steps"]
        for i, st in enumerate(steps):
            if not st["nmk_contraction_monotone"]:
                all_nmk_monotone = False
            if not st["compact_a_tau_exact_match"]:
                all_a_exact = False
            if tr.get("open_boundary") and st["gate_action"] == "ANSWER":
                all_open_gated = False
            if i > 0:
                if st["delta_a_tau"] != st["a_tau"] - steps[i - 1]["a_tau"]:
                    all_step_deltas_consistent = False

    saved_bundle_sha = saved.get("evidence_sha384")
    recomp_bundle_sha = _canonical_sha384({k: v for k, v in saved.items() if k != "evidence_sha384"})
    bundle_seal_ok = bool(saved_bundle_sha and saved_bundle_sha == recomp_bundle_sha)

    checks = [
        {"name": "all_trajectory_nmk_contraction_monotone", "passed": all_nmk_monotone},
        {"name": "all_trajectory_compact_a_tau_exact", "passed": all_a_exact},
        {"name": "all_open_boundary_steps_non_answer", "passed": all_open_gated},
        {"name": "all_step_delta_a_tau_consistent", "passed": all_step_deltas_consistent},
        {"name": "all_per_trajectory_sha384_seals_verified", "passed": all_traj_seals_ok},
        {"name": "bundle_evidence_sha384_seal_verified", "passed": bundle_seal_ok},
    ]
    return {
        "contract": TRAJECTORY_CONTRACT,
        "mode": "offline_replay",
        "evidence_path": str(path),
        "model_id": saved["model_id"],
        "trajectory_count": len(trajs),
        "total_steps": sum(len(t["steps"]) for t in trajs),
        "passed": all(c["passed"] for c in checks),
        "checks": checks,
        "evidence_sha384": recomp_bundle_sha,
        "constitutional": me.CONSTITUTIONAL_INVARIANTS,
    }

