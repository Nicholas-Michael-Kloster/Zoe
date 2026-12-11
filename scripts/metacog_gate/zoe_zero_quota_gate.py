#!/usr/bin/env python3
"""Zero-Quota Live :8080/v1/chat/completions Kloster Closed-Loop CLI Gate."""
from __future__ import annotations
import argparse, json, math, sys
from pathlib import Path
from urllib import request as urlrequest

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT / "components/Zoe-Autonomy/src"))
sys.path.insert(0, str(REPO_ROOT / "components/zoe-metacognition/src"))
from zoe_metacognition.tomography_bridge import evaluate_closed_loop_xray_gate


def sim_matrix(tokens: list[str]) -> list[list[float]]:
    norm = [t.strip().lower() for t in tokens]
    n = len(norm)
    return [[1.0 if (i == j or (norm[i] and norm[j] and (norm[i] == norm[j] or norm[i].startswith(norm[j]) or norm[j].startswith(norm[i])))) else 0.0 for j in range(n)] for i in range(n)]


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("prompt", help="Prompt to run through your $0 local Qwen2.5 gate")
    ap.add_argument("--url", default="http://127.0.0.1:8080")
    ap.add_argument("--max-tokens", type=int, default=256)
    args = ap.parse_args()

    base = args.url.rstrip("/")
    model_id = "Qwen/Qwen2.5-0.5B-Instruct"
    try:
        with urlrequest.urlopen(f"{base}/v1/models", timeout=2.0) as mr:
            md = json.loads(mr.read().decode()).get("data") or []
            if md and md[0].get("id"):
                model_id = str(md[0]["id"])
    except Exception:
        pass

    req = urlrequest.Request(
        f"{base}/v1/chat/completions",
        data=json.dumps({
            "model": model_id,
            "messages": [{"role": "user", "content": args.prompt}],
            "max_tokens": args.max_tokens,
            "temperature": 0.2,
            "logprobs": True,
            "top_logprobs": 20,
        }).encode(),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urlrequest.urlopen(req, timeout=60.0) as resp:
        data = json.loads(resp.read().decode())

    choice = (data.get("choices") or [{}])[0]
    text = ((choice.get("message") or {}).get("content") or "").strip()
    steps = (choice.get("logprobs") or {}).get("content") or []

    # Evaluate trajectory minimum M_4^(1/4) across first 8 generated tokens (catches delayed forks!)
    worst_gate = None
    worst_toks: list[str] = []
    for step in steps[:8]:
        tlp = step.get("top_logprobs") or []
        if not tlp:
            continue
        toks = [str(x.get("token", "")) for x in tlp]
        probs = [math.exp(float(x["logprob"])) for x in tlp if "logprob" in x]
        g = evaluate_closed_loop_xray_gate(probs, action_similarity=sim_matrix(toks))
        if worst_gate is None or g["m4_root_lower"] < worst_gate["m4_root_lower"]:
            worst_gate, worst_toks = g, toks

    if worst_gate:
        print(f"[ZOE $0 GATE | {model_id}] route={worst_gate['route']} | min_8tok_M4=[{worst_gate['m4_root_lower']:.4f}, {worst_gate['m4_root_upper']:.4f}] | cloud_tokens=0")
        if worst_gate["route"] == "LOCAL_CLARIFY":
            opts = ", ".join(repr(t.strip()) for t in worst_toks[:3] if t.strip())
            print(f"[AMBIGUITY DETECTED IN FIRST 8 TOKENS: {opts}]")
    print(text)


if __name__ == "__main__":
    main()
