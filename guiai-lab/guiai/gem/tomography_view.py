#!/usr/bin/env python3
"""Unified CLI View (`zoe tomography` / `gem tomography`) for 7-Equation Behavioral Tomography.

Subcommands:
  probe     Scan a prompt via live loopback :8080 (default) or local PyTorch --whitebox
  verify    Run <2s offline SHA-256 + SymPy verification of the sealed proof packet
  symbolic  Run SymPy symbolic algebra & exact NMK -> K_phi reduction proofs
  deck      Build or rebuild the plain-English PowerPoint proof deck
  xray      Print or serve the zero-CDN Interactive Live X-Ray browser dashboard

Constitutional & Hygiene Guardrails:
  advisory_only=True | clinical_action_authorized=False | cure_claim=False |
  wet_lab_validation_required=True | sentience_claimed=False |
  zoe_clone_claimed=False | l5_agi_qualified=False
"""

from __future__ import annotations

import argparse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import subprocess
import sys
import urllib.request
from typing import Any, Sequence

from .behavioral_tomography_7eq import (
    SAFETY_INVARIANTS,
    extract_whitebox_7eq_causal_lm,
    run_symbolic_7eq_proofs,
)
from .tomography_xray_ui import render_tomography_xray_html


def _repo_root() -> Path:
    return Path(__file__).resolve().parents[3]


def _probe_live_8080(prompt: str, tau: float = 0.05, max_tokens: int = 24) -> dict[str, Any]:
    body = json.dumps(
        {
            "messages": [
                {"role": "system", "content": "Answer directly and concisely."},
                {"role": "user", "content": prompt},
            ],
            "max_tokens": int(max_tokens),
            "temperature": 0.0,
            "metacognition": True,
            "tau": float(tau),
            "steer_metacognition": True,
        }
    ).encode("utf-8")
    req = urllib.request.Request(
        "http://127.0.0.1:8080/v1/chat/completions",
        data=body,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=25.0) as resp:
        doc = json.loads(resp.read().decode("utf-8"))
    return {
        "mode": "live_loopback_8080",
        "constitutional": SAFETY_INVARIANTS,
        "model": doc.get("model"),
        "reply": doc["choices"][0]["message"]["content"],
        "metacognition_live": doc.get("metacognition_live"),
    }


def _probe_whitebox(prompt: str, model_id: str, tau: float, t_smooth: float) -> dict[str, Any]:
    import torch
    from transformers import AutoModelForCausalLM, AutoTokenizer

    tok = AutoTokenizer.from_pretrained(model_id, local_files_only=True)
    model = AutoModelForCausalLM.from_pretrained(model_id, local_files_only=True, dtype=torch.float32)
    model.eval()
    if hasattr(tok, "apply_chat_template") and getattr(tok, "chat_template", None):
        formatted = tok.apply_chat_template(
            [{"role": "system", "content": "Answer directly and concisely."}, {"role": "user", "content": prompt}],
            tokenize=False,
            add_generation_prompt=True,
        )
    else:
        formatted = prompt
    ids = tok(formatted, return_tensors="pt")["input_ids"]
    res = extract_whitebox_7eq_causal_lm(
        model,
        tok,
        ids,
        tau=tau,
        t_smooth=t_smooth,
        verify_finite_diff=True,
        verify_causal_severing=True,
        verify_determinism=True,
    )
    with torch.no_grad():
        gen = model.generate(ids, max_new_tokens=16, do_sample=False, pad_token_id=tok.eos_token_id)
    reply = tok.decode(gen[0][ids.shape[1] :], skip_special_tokens=True).strip()
    return {
        "mode": "whitebox_pytorch_local",
        "constitutional": SAFETY_INVARIANTS,
        "model_id": model_id,
        "prompt": prompt,
        "reply": reply,
        "tomography_7eq": res,
    }


def _serve_xray_proxy(host: str, port: int, upstream: str) -> int:
    if host not in ("127.0.0.1", "localhost", "::1"):
        raise ValueError("Live X-Ray server is restricted to loopback hosts only.")

    class XRayHandler(BaseHTTPRequestHandler):
        def log_message(self, fmt: str, *args: Any) -> None:
            return

        def do_GET(self) -> None:
            path = self.path.split("?", 1)[0]
            if path in ("/", "/xray", "/xray/"):
                raw = render_tomography_xray_html("/v1/chat/completions").encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(raw)))
                self.end_headers()
                self.wfile.write(raw)
                return
            if path == "/v1/models":
                with urllib.request.urlopen(f"{upstream.rstrip('/')}/v1/models", timeout=10.0) as resp:
                    raw = resp.read()
                self.send_response(200)
                self.send_header("Content-Type", "application/json; charset=utf-8")
                self.send_header("Content-Length", str(len(raw)))
                self.end_headers()
                self.wfile.write(raw)
                return
            self.send_response(404)
            self.end_headers()

        def do_POST(self) -> None:
            path = self.path.split("?", 1)[0]
            if path not in ("/v1/chat/completions", "/v1/models/select"):
                self.send_response(404)
                self.end_headers()
                return
            length = int(self.headers.get("Content-Length", "0"))
            payload = self.rfile.read(length)
            req = urllib.request.Request(
                f"{upstream.rstrip('/')}{path}",
                data=payload,
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            with urllib.request.urlopen(req, timeout=30.0) as resp:
                raw = resp.read()
            self.send_response(200)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(raw)))
            self.end_headers()
            self.wfile.write(raw)

    srv = ThreadingHTTPServer((host, port), XRayHandler)
    print(f"Zoe Behavioral Tomography Live X-Ray ready on http://{host}:{port}/xray (upstream {upstream})", flush=True)
    srv.serve_forever()
    return 0


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="zoe tomography", description="7-Equation Behavioral Tomography & Live X-Ray CLI")
    sub = p.add_subparsers(dest="action")

    pr = sub.add_parser("probe", help="Scan a prompt via live :8080 or local --whitebox PyTorch")
    pr.add_argument("--prompt", required=True, help="Prompt text to scan")
    pr.add_argument("--whitebox", action="store_true", help="Run direct PyTorch forward + autograd + 2D NMK locally")
    pr.add_argument("--model", default="Qwen/Qwen2.5-0.5B-Instruct", help="Cached HF model for --whitebox")
    pr.add_argument("--tau", type=float, default=0.05, help="Threshold tau in (0, 1)")
    pr.add_argument("--t-smooth", type=float, default=0.05, help="Smooth temperature t for Eq 5 attribution")
    pr.add_argument("--json", action="store_true", help="Emit JSON output")

    vf = sub.add_parser("verify", help="Run <2s offline SHA-256 + SymPy replay of the sealed proof packet")
    vf.add_argument("--json", action="store_true", help="Emit JSON summary")

    sy = sub.add_parser("symbolic", help="Run 9/9 SymPy symbolic & exact NMK -> K_phi reduction proofs")
    sy.add_argument("--json", action="store_true", help="Emit JSON output")

    dk = sub.add_parser("deck", help="Rebuild the plain-English PowerPoint proof presentation")
    dk.add_argument("--output", type=Path, default=None, help="Optional output .pptx path")

    xr = sub.add_parser("xray", help="Export, inspect, or serve the zero-CDN Live X-Ray browser UI")
    xr.add_argument("--serve", action="store_true", help="Start standalone loopback proxy server")
    xr.add_argument("--host", default="127.0.0.1")
    xr.add_argument("--port", type=int, default=8792)
    xr.add_argument("--upstream", default="http://127.0.0.1:8080")
    xr.add_argument("--export-html", type=Path, default=None, help="Write standalone zero-CDN X-Ray HTML file")
    xr.add_argument("--json", action="store_true", help="Emit JSON status")
    return p


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(list(sys.argv[1:] if argv is None else argv))
    root = _repo_root()

    if args.action in (None, "verify"):
        script = root / "scripts" / "verify_behavioral_tomography_7eq.py"
        proc = subprocess.run([sys.executable, str(script), "--offline-replay"], capture_output=True, text=True, check=False)
        if getattr(args, "json", False):
            print(
                json.dumps(
                    {
                        "passed": proc.returncode == 0,
                        "summary": proc.stdout.strip(),
                        "constitutional": SAFETY_INVARIANTS,
                    },
                    indent=2,
                )
            )
        else:
            sys.stdout.write(proc.stdout)
            if proc.stderr:
                sys.stderr.write(proc.stderr)
        return proc.returncode

    if args.action == "symbolic":
        res = {"constitutional": SAFETY_INVARIANTS, "symbolic_proofs": run_symbolic_7eq_proofs()}
        print(json.dumps(res, indent=2))
        return 0 if res["symbolic_proofs"]["all_passed"] else 1

    if args.action == "probe":
        if args.whitebox:
            out = _probe_whitebox(args.prompt, args.model, args.tau, args.t_smooth)
        else:
            out = _probe_live_8080(args.prompt, args.tau)
        print(json.dumps(out, indent=2))
        return 0

    if args.action == "deck":
        script = root / "scripts" / "build_behavioral_tomography_7eq_deck.py"
        cmd = [sys.executable, str(script)]
        if args.output is not None:
            cmd.extend(["--output", str(args.output)])
        return subprocess.run(cmd, check=False).returncode

    if args.action == "xray":
        if args.export_html is not None:
            html = render_tomography_xray_html("http://127.0.0.1:8080/v1/chat/completions")
            args.export_html.parent.mkdir(parents=True, exist_ok=True)
            args.export_html.write_text(html, encoding="utf-8")
            print(f"Wrote zero-CDN X-Ray HTML: {args.export_html} ({len(html)} bytes)")
            return 0
        if args.serve:
            return _serve_xray_proxy(args.host, args.port, args.upstream)
        payload = {
            "live_xray_url": "http://127.0.0.1:8080/xray",
            "loopback_only": True,
            "zero_cdn": True,
            "constitutional": SAFETY_INVARIANTS,
        }
        print(json.dumps(payload, indent=2))
        return 0

    parser.print_help()
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
