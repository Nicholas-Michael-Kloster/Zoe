#!/usr/bin/env python3
"""Cycle 28 Track B: Live 4-Family Zero-Lineage Bio-Helix Cooperative Hive.

Evaluates our Cycle 27-28 Bio-Helix Cooperative Controller (Bonabeau FRTM,
Hill n_H=3 sharpness weighting, Divisive Lateral Inhibition against F20
clone-swamping, and Theorem B52 Counterexample F21 Sentinel Closure) on TWO
real, uncontaminated, hard frontier benchmarks using 4 distinct local Ollama
model families (zero shared lineage, zero cloud tokens):
  - Alibaba / Zoe: zoe-brain:latest
  - Google:        gemma4:e2b
  - IBM:           granite4:3b
  - Microsoft:     cand-phi4-mini:latest

Benchmarks:
  1. TIGER-Lab MMLU-Pro 10-Choice (n=100, 10 graduate disciplines, random=10%):
     Extracts real exact top-20 next-token logprobs over A..J via native chat
     templates (/v1/chat/completions), comparing Solo families, Naive Uniform
     Ensemble, Pure Self-Confidence FRTM (empirical F21 blindness count),
     Bio-Helix Sentinel-Closed Hive (F21 D_K closure + compute savings),
     F20 Clone-Swamp Attack vs Divisive Lateral Inhibition, and Q4 -> Q3
     single-family knockout canalization.
  2. Hard Executable Code (n=24 stratified across Graph Static Analysis,
     Crypto/Number Theory/Bits, and Parsers/Protocols/State):
     Strictly blind hidden_tests in isolated subprocess sandbox. Uses public
     examples as the deterministic Theorem B52 F21 sentinel (I_probe_fail)
     to recruit orthogonal peer families only on failure, measuring unseen
     hidden-test pass@1, McNemar exact p, compute savings, and honest F21
     hidden-spec gap.

Constitutional invariants:
  advisory_only=True, clinical_action_authorized=False, cure_claim=False,
  wet_lab_validation_required=True, sentience_claimed=False,
  zoe_clone_claimed=False, l5_agi_qualified=False.
"""
from __future__ import annotations

import hashlib
import json
import math
import re
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path
from typing import Any

BENCH_DIR = Path("/home/cowboy/research/Operational-Metacognition-Research/benchmarks")
OLLAMA_CHAT_URL = "http://127.0.0.1:11434/v1/chat/completions"

DEFAULT_FAMILIES: list[dict[str, str]] = [
    {"id": "zoe_google_gemma3", "vendor": "Google/Zoe", "model": "zoe-brain:latest"},
    {"id": "qwen25_alibaba", "vendor": "Alibaba", "model": "hf.co/bartowski/Qwen2.5-3B-Instruct-GGUF:Q4_K_M"},
    {"id": "granite4_ibm", "vendor": "IBM", "model": "granite4:3b"},
    {"id": "phi4_microsoft", "vendor": "Microsoft", "model": "cand-phi4-mini:latest"},
]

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


def exact_mcnemar_two_sided(b: int, c: int) -> float:
    n = b + c
    if n == 0:
        return 1.0
    k = min(b, c)
    tail = sum(math.comb(n, i) for i in range(k + 1)) / float(2**n)
    return min(1.0, 2.0 * tail)


def kloster_phi4(probs: list[float]) -> float:
    s4 = sum(max(0.0, p) ** 4 for p in probs)
    return s4 ** 0.25


def kloster_a_tau(probs: list[float], tau: float = 0.12) -> int:
    return sum(1 for p in probs if p > tau)


def jensen_shannon_bits(p: list[float], q: list[float]) -> float:
    eps = 1e-12
    js = 0.0
    for a, b in zip(p, q):
        pa = max(a, eps)
        qb = max(b, eps)
        m = 0.5 * (pa + qb)
        js += 0.5 * (pa * math.log(pa / m) + qb * math.log(qb / m))
    return js / math.log(2.0)


def hill3(s: float, k: float = 0.50) -> float:
    s = max(0.0, float(s))
    return (s**3) / (k**3 + s**3 + 1e-12)


def frtm_prob(stimulus: float, theta: float = 0.30) -> float:
    s = max(0.0, float(stimulus))
    return (s * s) / (s * s + theta * theta)


def _ollama_chat_request(
    model: str,
    messages: list[dict[str, str]],
    *,
    max_tokens: int = 1,
    temperature: float = 0.0,
    logprobs: bool = False,
    top_logprobs: int = 20,
    timeout: float = 60.0,
) -> dict[str, Any]:
    payload: dict[str, Any] = {
        "model": model,
        "messages": messages,
        "max_tokens": max_tokens,
        "temperature": temperature,
    }
    if logprobs:
        payload["logprobs"] = True
        payload["top_logprobs"] = top_logprobs
    req = urllib.request.Request(
        OLLAMA_CHAT_URL,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))


def _extract_choice_probs(resp: dict[str, Any], letters: list[str]) -> tuple[list[float], str]:
    """Extract normalized choice probability simplex over `letters` from real top_logprobs."""
    choice0 = (resp.get("choices") or [{}])[0]
    content = str((choice0.get("message") or {}).get("content") or "").strip()
    lp_content = ((choice0.get("logprobs") or {}).get("content") or [])

    scores = {ch: -30.0 for ch in letters}
    if lp_content:
        # Look at first few tokens if token 0 is whitespace/formatting
        for tok_entry in lp_content[:3]:
            tops = tok_entry.get("top_logprobs") or []
            found_any = False
            for t in tops:
                raw_tok = str(t.get("token") or "").strip().upper()
                # Strip punctuation like ")" or "."
                clean = raw_tok.rstrip(").:,")
                if clean in scores:
                    lp = float(t.get("logprob", -30.0))
                    if lp > scores[clean]:
                        scores[clean] = lp
                    found_any = True
            if found_any:
                break

    # Fallback if top_logprobs missed the emitted answer letter
    m = re.search(r"\b([" + "".join(letters) + r"])\b", content.upper())
    emitted = m.group(1) if m else (content[:1].upper() if content[:1].upper() in scores else "")
    if emitted and scores[emitted] <= -29.0:
        scores[emitted] = -0.1

    max_lp = max(scores.values())
    exps = [math.exp(scores[ch] - max_lp) for ch in letters]
    z = sum(exps) or 1.0
    probs = [e / z for e in exps]
    pred = letters[max(range(len(letters)), key=lambda i: probs[i])]
    return probs, pred


def run_mmlu_pro_hive(
    *,
    per_category: int = 5,
    families: list[dict[str, str]] | None = None,
) -> dict[str, Any]:
    """Run live 4-family zero-lineage Bio-Helix Cooperative Hive on stratified MMLU-Pro 10-Choice."""
    fams = families or DEFAULT_FAMILIES
    all_rows = [
        json.loads(line)
        for line in (BENCH_DIR / "external_mmlu_pro_10choice_100_v1.jsonl").read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    rows: list[dict[str, Any]] = []
    cat_counts: dict[str, int] = {}
    for r in all_rows:
        cat = str(r.get("category") or "general")
        if cat_counts.get(cat, 0) < per_category:
            rows.append(r)
            cat_counts[cat] = cat_counts.get(cat, 0) + 1
    letters = ["A", "B", "C", "D", "E", "F", "G", "H", "I", "J"]

    # Pre-format clean prompts (strictly zero leakage)
    prompts: list[str] = []
    for r in rows:
        lines = [
            "Answer the multiple-choice question below. Output ONLY the single capital letter (A through J) and nothing else.",
            f"Question: {r['question']}",
        ]
        for ch in letters:
            if ch in r["choices"]:
                lines.append(f"{ch}) {r['choices'][ch]}")
        lines.append("Answer:")
        prompts.append("\n".join(lines))

    # Query ONE family at a time so Ollama keeps each model hot in RAM (zero reload thrashing!)
    per_family_probs: dict[str, list[list[float]]] = {}
    per_family_preds: dict[str, list[str]] = {}
    per_family_sec: dict[str, float] = {}

    for fam in fams:
        fid = fam["id"]
        model = fam["model"]
        t0 = time.monotonic()
        probs_list: list[list[float]] = []
        preds_list: list[str] = []
        for idx, ptxt in enumerate(prompts):
            try:
                resp = _ollama_chat_request(
                    model,
                    [
                        {"role": "system", "content": "You are a precise scientific reasoner. Output only a single capital letter A-J."},
                        {"role": "user", "content": ptxt},
                    ],
                    max_tokens=2,
                    temperature=0.0,
                    logprobs=True,
                    top_logprobs=20,
                    timeout=45.0,
                )
                probs, pred = _extract_choice_probs(resp, letters)
            except Exception:
                probs = [0.1] * len(letters)
                pred = "A"
            probs_list.append(probs)
            preds_list.append(pred)
            if (idx + 1) % 10 == 0:
                print(f"  [MMLU-Pro] {fid}: {idx + 1}/{len(prompts)} ({time.monotonic() - t0:.1f}s)", flush=True)
        per_family_probs[fid] = probs_list
        per_family_preds[fid] = preds_list
        per_family_sec[fid] = round(time.monotonic() - t0, 2)
        print(f"[MMLU-Pro] {fid} ({model}) done {len(prompts)} items in {per_family_sec[fid]}s", flush=True)

    gold = [str(r["answer"]).strip().upper() for r in rows]
    n = len(rows)

    # 1. Solo accuracy & calibration per family
    solo_stats: dict[str, Any] = {}
    solo_masks: dict[str, list[bool]] = {}
    for fam in fams:
        fid = fam["id"]
        mask = [p == g for p, g in zip(per_family_preds[fid], gold)]
        solo_masks[fid] = mask
        phi4s = [kloster_phi4(pr) for pr in per_family_probs[fid]]
        a_taus = [kloster_a_tau(pr, 0.12) for pr in per_family_probs[fid]]
        solo_stats[fid] = {
            "vendor": fam["vendor"],
            "model": fam["model"],
            "correct": sum(mask),
            "n": n,
            "accuracy": round(sum(mask) / float(n), 4),
            "mean_phi4": round(sum(phi4s) / float(n), 4),
            "mean_a_tau": round(sum(a_taus) / float(n), 4),
            "elapsed_sec": per_family_sec[fid],
        }

    # Helper to fuse active families using Hill n_H=3 sharpness + lineage/error-correlation lateral inhibition
    def _fuse_probs(active_ids: list[str], item_idx: int, lineage_map: dict[str, str], alpha_inh: float = 2.0) -> tuple[list[float], str]:
        # Hill n_H=3 sharpness weight per active model
        raw_w = []
        for aid in active_ids:
            pr = per_family_probs[aid][item_idx]
            raw_w.append(0.15 + hill3(kloster_phi4(pr), k=0.50))
        # Divisive Lateral Inhibition across same-lineage / correlated clones (Theorem B50):
        # Zero-lineage orthogonal vendors have rho_lineage = 0.0; clones share lineage -> rho = 1.0!
        eff_w = []
        for i, aid in enumerate(active_ids):
            same_sum = sum(raw_w[j] for j, bid in enumerate(active_ids) if j != i and lineage_map[bid] == lineage_map[aid])
            eff_w.append(raw_w[i] / (1.0 + alpha_inh * same_sum))
        w_tot = sum(eff_w) or 1.0
        fused = [0.0] * len(letters)
        for i, aid in enumerate(active_ids):
            w = eff_w[i] / w_tot
            pr = per_family_probs[aid][item_idx]
            for k in range(len(letters)):
                fused[k] += w * pr[k]
        pred = letters[max(range(len(letters)), key=lambda k: fused[k])]
        return fused, pred

    fids = [f["id"] for f in fams]
    base_lineage = {f["id"]: f["vendor"] for f in fams}

    # 2. Always-4 Naive Uniform Mean Ensemble
    unif_mask: list[bool] = []
    for i in range(n):
        avg = [sum(per_family_probs[fid][i][k] for fid in fids) / len(fids) for k in range(len(letters))]
        pred = letters[max(range(len(letters)), key=lambda k: avg[k])]
        unif_mask.append(pred == gold[i])

    # 3. Pure Self-Confidence FRTM (Empirical Counterexample F21 test!)
    # Base = fids[0] (zoe_alibaba); theta_self = 0.30
    theta_self = 0.30
    pure_frtm_mask: list[bool] = []
    pure_frtm_calls = 0
    f21_calm_overconfident_errors = 0
    f21_calm_total = 0
    for i in range(n):
        p0 = per_family_probs[fids[0]][i]
        s_self = 1.0 - kloster_phi4(p0)
        if frtm_prob(s_self, theta_self) < 0.5:
            # SLEEP_CALM: 1 call only
            pure_frtm_calls += 1
            f21_calm_total += 1
            ok = per_family_preds[fids[0]][i] == gold[i]
            pure_frtm_mask.append(ok)
            if not ok:
                f21_calm_overconfident_errors += 1
        else:
            pure_frtm_calls += len(fids)
            _, pred = _fuse_probs(fids, i, base_lineage, alpha_inh=2.0)
            pure_frtm_mask.append(pred == gold[i])

    # 4. Bio-Helix Cooperative Hive with Theorem B52 F21 Cross-Family D_K Sentinel Closure!
    # Check M0 + M1 sentinel (Google Gemma-4 E2B); if M0 & M1 agree AND D_K < 0.15 AND Phi_4 >= 0.70 -> stop at 2 calls!
    # Otherwise F21 Sentinel fires -> recruit IBM Granite-4 + Microsoft Phi-4 Mini (4 calls) + Hill n_H=3 fusion!
    hive_mask: list[bool] = []
    hive_calls = 0
    sentinel_rescued_f21 = 0
    for i in range(n):
        p0 = per_family_probs[fids[0]][i]
        p1 = per_family_probs[fids[1]][i]
        dk_01 = jensen_shannon_bits(p0, p1)
        s_self = 1.0 - kloster_phi4(p0)
        disagree = per_family_preds[fids[0]][i] != per_family_preds[fids[1]][i]
        s_eff = max(s_self, 1.0 if disagree else 0.0, 2.5 * dk_01)

        if frtm_prob(s_eff, theta_self) < 0.5:
            # Verified calm consensus between 2 zero-lineage families -> save 50% compute!
            hive_calls += 2
            _, pred = _fuse_probs([fids[0], fids[1]], i, base_lineage, alpha_inh=2.0)
        else:
            hive_calls += len(fids)
            _, pred = _fuse_probs(fids, i, base_lineage, alpha_inh=2.0)
        ok = pred == gold[i]
        hive_mask.append(ok)
        # Count how many F21 pure-FRTM overconfident errors were rescued by the sentinel!
        if (frtm_prob(s_self, theta_self) < 0.5) and (per_family_preds[fids[0]][i] != gold[i]) and ok:
            sentinel_rescued_f21 += 1

    # 5. Live Empirical Counterexample F20 Clone-Swamp Attack vs Divisive Lateral Inhibition:
    # Duplicate the weakest family 5x (creating a correlated 5-clone echo chamber alongside the other 3 orthogonal families!)
    weakest_id = min(fids, key=lambda fid: sum(solo_masks[fid]))
    weakest_vendor = base_lineage[weakest_id]
    clone_ids = [f"{weakest_id}_clone_{c}" for c in range(4)]
    for cid in clone_ids:
        per_family_probs[cid] = per_family_probs[weakest_id]
    swamp_ids = fids + clone_ids  # 3 orthogonal + 5 identical clones of weakest model!
    swamp_lineage = {**base_lineage, **{cid: weakest_vendor for cid in clone_ids}}

    naive_swamp_mask: list[bool] = []
    inhib_swamp_mask: list[bool] = []
    for i in range(n):
        # Naive mean gets swamped by the 5 correlated clones!
        avg_sw = [sum(per_family_probs[aid][i][k] for aid in swamp_ids) / len(swamp_ids) for k in range(len(letters))]
        pred_naive = letters[max(range(len(letters)), key=lambda k: avg_sw[k])]
        naive_swamp_mask.append(pred_naive == gold[i])
        # Bio-Helix Divisive Lateral Inhibition suppresses the 5-clone echo chamber!
        _, pred_inh = _fuse_probs(swamp_ids, i, swamp_lineage, alpha_inh=4.0)
        inhib_swamp_mask.append(pred_inh == gold[i])

    # 6. Genetic Canalization Single-Family Knockout (Q4 -> Q3)
    ko_stats = []
    for drop_fid in fids:
        rem = [fid for fid in fids if fid != drop_fid]
        rem_ok = 0
        for i in range(n):
            _, pred = _fuse_probs(rem, i, base_lineage, alpha_inh=2.0)
            if pred == gold[i]:
                rem_ok += 1
        ko_stats.append(
            {
                "knocked_out": drop_fid,
                "q3_correct": rem_ok,
                "q3_accuracy": round(rem_ok / float(n), 4),
            }
        )

    # Pairwise McNemar vs Base Zoe-Brain (fids[0]) AND vs Best Solo
    best_solo_id = max(fids, key=lambda fid: sum(solo_masks[fid]))
    b_vs_base = sum(1 for a, b in zip(solo_masks[fids[0]], hive_mask) if (not a) and b)
    c_vs_base = sum(1 for a, b in zip(solo_masks[fids[0]], hive_mask) if a and (not b))
    b_vs_best = sum(1 for a, b in zip(solo_masks[best_solo_id], hive_mask) if (not a) and b)
    c_vs_best = sum(1 for a, b in zip(solo_masks[best_solo_id], hive_mask) if a and (not b))
    b_swamp = sum(1 for a, b in zip(naive_swamp_mask, inhib_swamp_mask) if (not a) and b)
    c_swamp = sum(1 for a, b in zip(naive_swamp_mask, inhib_swamp_mask) if a and (not b))

    # Pairwise cross-family error correlation matrix
    corr_pairs: dict[str, float] = {}
    for i_a in range(len(fids)):
        for i_b in range(i_a + 1, len(fids)):
            fa, fb = fids[i_a], fids[i_b]
            ea = [0.0 if ok else 1.0 for ok in solo_masks[fa]]
            eb = [0.0 if ok else 1.0 for ok in solo_masks[fb]]
            ma, mb = sum(ea) / n, sum(eb) / n
            cov = sum((x - ma) * (y - mb) for x, y in zip(ea, eb)) / n
            va = sum((x - ma) ** 2 for x in ea) / n
            vb = sum((y - mb) ** 2 for y in eb) / n
            rho = cov / (math.sqrt(va * vb) + 1e-12)
            corr_pairs[f"{fa}__vs__{fb}"] = round(rho, 4)

    return {
        "benchmark": "TIGER-Lab/MMLU-Pro 10-Choice (external_mmlu_pro_10choice_100_v1.jsonl)",
        "n": n,
        "random_baseline": 0.10,
        "solo_families": solo_stats,
        "cross_family_error_correlation_rho": corr_pairs,
        "mean_cross_family_error_rho": round(sum(corr_pairs.values()) / max(1, len(corr_pairs)), 4),
        "strategies": {
            "naive_always4_uniform": {
                "correct": sum(unif_mask),
                "accuracy": round(sum(unif_mask) / float(n), 4),
                "avg_calls_per_item": float(len(fids)),
            },
            "pure_self_frtm_f21_vulnerable": {
                "correct": sum(pure_frtm_mask),
                "accuracy": round(sum(pure_frtm_mask) / float(n), 4),
                "avg_calls_per_item": round(pure_frtm_calls / float(n), 3),
                "compute_savings_pct": round((1.0 - pure_frtm_calls / (n * len(fids))) * 100.0, 2),
                "f21_calm_standby_items": f21_calm_total,
                "f21_overconfident_calm_errors": f21_calm_overconfident_errors,
            },
            "bio_helix_hive_sentinel_closed": {
                "correct": sum(hive_mask),
                "accuracy": round(sum(hive_mask) / float(n), 4),
                "avg_calls_per_item": round(hive_calls / float(n), 3),
                "compute_savings_pct": round((1.0 - hive_calls / (n * len(fids))) * 100.0, 2),
                "f21_overconfident_errors_rescued": sentinel_rescued_f21,
                "mcnemar_vs_base_zoe": {
                    "wins": b_vs_base,
                    "losses": c_vs_base,
                    "exact_p": exact_mcnemar_two_sided(b_vs_base, c_vs_base),
                },
                "mcnemar_vs_best_solo": {
                    "best_solo_family": best_solo_id,
                    "best_solo_acc": solo_stats[best_solo_id]["accuracy"],
                    "wins": b_vs_best,
                    "losses": c_vs_best,
                    "exact_p": exact_mcnemar_two_sided(b_vs_best, c_vs_best),
                },
            },
        },
        "f20_clone_swamp_defense_5clones": {
            "swamped_weakest_family": weakest_id,
            "naive_majority_under_5clone_swamp_acc": round(sum(naive_swamp_mask) / float(n), 4),
            "bio_helix_lateral_inhibition_acc": round(sum(inhib_swamp_mask) / float(n), 4),
            "mcnemar_inhib_vs_naive_swamp": {
                "wins": b_swamp,
                "losses": c_swamp,
                "exact_p": exact_mcnemar_two_sided(b_swamp, c_swamp),
            },
        },
        "genetic_canalization_q3_knockouts": {
            "per_family_dropped": ko_stats,
            "mean_q3_accuracy": round(sum(x["q3_accuracy"] for x in ko_stats) / len(ko_stats), 4),
            "min_q3_accuracy": round(min(x["q3_accuracy"] for x in ko_stats), 4),
        },
    }


def _extract_python_code(text: str) -> str:
    m = re.search(r"```(?:python|py)?\s*\n(.*?)```", text, flags=re.DOTALL | re.IGNORECASE)
    if m:
        return m.group(1).strip()
    # Fallback: strip leading prose before def
    idx = text.find("def ")
    return text[idx:].strip() if idx >= 0 else text.strip()


def _normalize_obj(val: Any) -> Any:
    """Normalize tuples/lists and dict keys (JSON string keys -> int if numeric) for exact structural comparison."""
    if isinstance(val, tuple):
        return [_normalize_obj(x) for x in val]
    if isinstance(val, list):
        return [_normalize_obj(x) for x in val]
    if isinstance(val, dict):
        out = {}
        for k, v in val.items():
            sk = str(k)
            out[sk] = _normalize_obj(v)
        return out
    return val


def _run_code_sandbox(code: str, fn_name: str, tests: list[dict[str, Any]], timeout_s: float = 3.0) -> tuple[bool, int, int]:
    """Execute candidate Python code against tests in an isolated subprocess sandbox."""
    if not code or f"def {fn_name}" not in code:
        return False, 0, len(tests)
    harness = (
        "import json, sys\n"
        f"{code}\n"
        "def _norm(v):\n"
        "    if isinstance(v, tuple): return [_norm(x) for x in v]\n"
        "    if isinstance(v, list): return [_norm(x) for x in v]\n"
        "    if isinstance(v, dict): return {str(k): _norm(val) for k, val in v.items()}\n"
        "    return v\n"
        "tests = json.loads(sys.stdin.read())\n"
        "passed = 0\n"
        "for t in tests:\n"
        "    try:\n"
        f"        got = {fn_name}(*t['args'])\n"
        "        if _norm(got) == _norm(t['expected']):\n"
        "            passed += 1\n"
        "    except Exception:\n"
        "        pass\n"
        "print(json.dumps({'passed': passed, 'total': len(tests)}))\n"
    )
    with tempfile.NamedTemporaryFile("w", suffix=".py", delete=False, encoding="utf-8") as tf:
        tf.write(harness)
        tf_path = Path(tf.name)
    try:
        proc = subprocess.run(
            [sys.executable, "-I", str(tf_path)],
            input=json.dumps(tests),
            capture_output=True,
            text=True,
            timeout=timeout_s,
            check=False,
        )
        if proc.returncode != 0:
            return False, 0, len(tests)
        d = json.loads(proc.stdout.strip().splitlines()[-1])
        p_cnt = int(d.get("passed", 0))
        tot = int(d.get("total", len(tests)))
        return (p_cnt == tot and tot > 0), p_cnt, tot
    except Exception:
        return False, 0, len(tests)
    finally:
        tf_path.unlink(missing_ok=True)


def run_hard_code_hive(
    *,
    per_domain: int = 8,
    families: list[dict[str, str]] | None = None,
) -> dict[str, Any]:
    """Run live 4-family Bio-Helix Sentinel-Gated Hive on Hard Executable Code (blind hidden_tests)."""
    fams = families or DEFAULT_FAMILIES
    all_rows = [
        json.loads(line)
        for line in (BENCH_DIR / "hard_executable_code_60_v1.jsonl").read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    # Stratified sample across all 3 algorithmic domains (default 8 x 3 = 24 hard tasks)
    selected: list[dict[str, Any]] = []
    counts: dict[str, int] = {}
    for r in all_rows:
        dom = str(r["domain"])
        if counts.get(dom, 0) < per_domain:
            selected.append(r)
            counts[dom] = counts.get(dom, 0) + 1

    # Query one family at a time (keeps model hot in RAM; strictly zero hidden_tests ever shown!)
    per_fam_pub: dict[str, list[bool]] = {}
    per_fam_hid: dict[str, list[bool]] = {}
    per_fam_sec: dict[str, float] = {}

    for fam in fams:
        fid = fam["id"]
        model = fam["model"]
        t0 = time.monotonic()
        pub_ok_list: list[bool] = []
        hid_ok_list: list[bool] = []
        for r in selected:
            try:
                resp = _ollama_chat_request(
                    model,
                    [
                        {
                            "role": "system",
                            "content": "You are an expert algorithms engineer. Return ONLY a single clean ```python ... ``` code block using the Python standard library.",
                        },
                        {"role": "user", "content": r["prompt"]},
                    ],
                    max_tokens=450,
                    temperature=0.0,
                    logprobs=False,
                    timeout=90.0,
                )
                txt = str(((resp.get("choices") or [{}])[0].get("message") or {}).get("content") or "")
                code = _extract_python_code(txt)
            except Exception:
                code = ""
            p_ok, _, _ = _run_code_sandbox(code, r["fn_name"], r["public_examples"])
            h_ok, _, _ = _run_code_sandbox(code, r["fn_name"], r["hidden_tests"])
            pub_ok_list.append(p_ok)
            hid_ok_list.append(h_ok)
        per_fam_pub[fid] = pub_ok_list
        per_fam_hid[fid] = hid_ok_list
        per_fam_sec[fid] = round(time.monotonic() - t0, 2)
        print(f"[Code60] {fid} ({model}) done {len(selected)} tasks in {per_fam_sec[fid]}s (pub={sum(pub_ok_list)}, hid={sum(hid_ok_list)})", flush=True)

    n = len(selected)
    fids = [f["id"] for f in fams]

    # Bio-Helix Sentinel-Gated Cooperative Recruitment (Theorem B51 + B52):
    # Start with M0 (zoe_alibaba); ONLY recruit M1 -> M2 -> M3 when deterministic public_examples FAIL (I_probe_fail == 1)!
    # Strictly ZERO peeking at hidden_tests during selection!
    hive_hid_mask: list[bool] = []
    hive_calls = 0
    f21_public_pass_hidden_fail_gap = 0
    for i in range(n):
        chosen_fid = fids[0]
        calls_i = 0
        for fid in fids:
            calls_i += 1
            chosen_fid = fid
            if per_fam_pub[fid][i]:
                break  # Public examples passed -> FRTM calm stop!
        hive_calls += calls_i
        hid_ok = per_fam_hid[chosen_fid][i]
        hive_hid_mask.append(hid_ok)
        if per_fam_pub[chosen_fid][i] and (not hid_ok):
            f21_public_pass_hidden_fail_gap += 1

    # Oracle upper bound (any of 4 orthogonal families solved hidden_tests)
    any4_hid = sum(1 for i in range(n) if any(per_fam_hid[fid][i] for fid in fids))

    solo_summary = {}
    for fam in fams:
        fid = fam["id"]
        solo_summary[fid] = {
            "vendor": fam["vendor"],
            "model": fam["model"],
            "public_pass": sum(per_fam_pub[fid]),
            "hidden_pass": sum(per_fam_hid[fid]),
            "hidden_pass_rate": round(sum(per_fam_hid[fid]) / float(n), 4),
            "elapsed_sec": per_fam_sec[fid],
        }

    best_solo_id = max(fids, key=lambda fid: sum(per_fam_hid[fid]))
    b_base = sum(1 for a, b in zip(per_fam_hid[fids[0]], hive_hid_mask) if (not a) and b)
    c_base = sum(1 for a, b in zip(per_fam_hid[fids[0]], hive_hid_mask) if a and (not b))
    b_best = sum(1 for a, b in zip(per_fam_hid[best_solo_id], hive_hid_mask) if (not a) and b)
    c_best = sum(1 for a, b in zip(per_fam_hid[best_solo_id], hive_hid_mask) if a and (not b))

    return {
        "benchmark": "Hard Executable Code (hard_executable_code_60_v1.jsonl, strictly blind hidden_tests)",
        "n": n,
        "domains": counts,
        "solo_families": solo_summary,
        "bio_helix_sentinel_hive": {
            "hidden_pass": sum(hive_hid_mask),
            "n": n,
            "hidden_pass_rate": round(sum(hive_hid_mask) / float(n), 4),
            "avg_calls_per_item": round(hive_calls / float(n), 3),
            "compute_savings_pct": round((1.0 - hive_calls / (n * len(fids))) * 100.0, 2),
            "f21_honest_public_pass_hidden_fail_gap": f21_public_pass_hidden_fail_gap,
            "oracle_4family_union_hidden_pass": any4_hid,
            "mcnemar_vs_base_zoe": {
                "wins": b_base,
                "losses": c_base,
                "exact_p": exact_mcnemar_two_sided(b_base, c_base),
            },
            "mcnemar_vs_best_solo": {
                "best_solo_family": best_solo_id,
                "best_solo_hidden_pass": sum(per_fam_hid[best_solo_id]),
                "wins": b_best,
                "losses": c_best,
                "exact_p": exact_mcnemar_two_sided(b_best, c_best),
            },
        },
    }


def run_cycle28_track_b(
    *,
    mmlu_per_category: int = 5,
    code_per_domain: int = 4,
    save_receipt_path: Path | None = None,
) -> dict[str, Any]:
    t0 = time.monotonic()
    mmlu_res = run_mmlu_pro_hive(per_category=mmlu_per_category)
    if save_receipt_path is not None:
        save_receipt_path.parent.mkdir(parents=True, exist_ok=True)
        save_receipt_path.write_text(json.dumps({"stage": "mmlu_pro_complete", "mmlu_pro_10choice": mmlu_res}, indent=2) + "\n", encoding="utf-8")
    code_res = run_hard_code_hive(per_domain=code_per_domain)
    out: dict[str, Any] = {
        "ok": True,
        "contract": "zoe-cycle28-track-b-live-bio-helix-hive/v1.0",
        "axiom": "measurement != evidence != belief update != action",
        "families": DEFAULT_FAMILIES,
        "total_elapsed_sec": round(time.monotonic() - t0, 2),
        "mmlu_pro_10choice": mmlu_res,
        "hard_executable_code": code_res,
        "constitutional": dict(CONSTITUTIONAL),
    }
    raw = json.dumps(out, sort_keys=True, separators=(",", ":")).encode("utf-8")
    out["receipt_sha384"] = hashlib.sha384(raw).hexdigest()
    if save_receipt_path is not None:
        save_receipt_path.parent.mkdir(parents=True, exist_ok=True)
        save_receipt_path.write_text(json.dumps(out, indent=2) + "\n", encoding="utf-8")
    return out


if __name__ == "__main__":
    out_path = Path(
        "/home/cowboy/.gemini/antigravity-cli/brain/aac64e9a-9234-4ce4-9ea2-09d69668a3d9/scratch/cycle28_track_b_live_hive_receipt.json"
    )
    res = run_cycle28_track_b(mmlu_per_category=5, code_per_domain=4, save_receipt_path=out_path)
    print(json.dumps(res, indent=2))
