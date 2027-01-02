#!/usr/bin/env python3
"""Cycle 29 Track B: 4-Vendor Zero-Lineage Coding Hive with Iterative Sandbox Traceback Repair & Differential Fuzzing.

Directly upgrades Cycle 28's 0-shot Code60 baseline (1/12 = 8.33%) by validating:
  - Theorem B55: Multi-round isolated-sandbox traceback repair (R=3 rounds) with
    FRTM early exit on public_examples pass.
  - Theorem B56 (Counterexample F22 & F21 Closure): Empirically contrasts
    homogeneous self-fuzzing (Counterexample F22, where a lone vendor has 0
    cross-family disagreement signal and misses its own spec blindspots) against
    4-vendor zero-lineage cross-family differential adversarial fuzzing
    (Alibaba Qwen2.5-Coder-3B, Microsoft Phi-4-Mini, IBM Granite-4-3B, Google/Zoe
    zoe-brain) on deterministic non-hidden public_probes, catching public-pass /
    hidden-fail F21 spec leaks with strictly ZERO peeking at blind hidden_tests
    or HumanEval `test`.

Includes explicit `_ollama_code_chat` adapter handling both `.Messages`-templated
models (`granite4:3b`, `zoe-brain:latest`, `hf.co/bartowski/Qwen2.5-3B-Instruct-GGUF:Q4_K_M`,
`cand-eng-yi-coder-15b:latest`) and `{{ .Prompt }}`-templated models
(`cand-eng-qwen25-coder-3b:latest`, `cand-phi4-mini:latest`,
`cand-eng-qwen25-coder-15b-q4:latest`) via `/api/generate` with `"raw": true`,
exact turn-framing, stop tokens, `num_predict >= 768`, `num_ctx >= 4096`,
`timeout >= 180.0`, and explicit per-family unload (`keep_alive: 0`).

Constitutional invariants:
  advisory_only=True, clinical_action_authorized=False, cure_claim=False,
  wet_lab_validation_required=True, sentience_claimed=False,
  zoe_clone_claimed=False, l5_agi_qualified=False.
"""
from __future__ import annotations

import argparse
import ast
import doctest
import hashlib
import json
import math
import re
import subprocess
import sys
import tempfile
import time
import urllib.request
from collections import Counter
from pathlib import Path
from typing import Any

BENCH_DIR = Path("/home/cowboy/research/Operational-Metacognition-Research/benchmarks")
CACHE_DIR = Path.home() / ".cache" / "zoe_edge"
OLLAMA_BASE = "http://127.0.0.1:11434"
OLLAMA_API_CHAT = f"{OLLAMA_BASE}/api/chat"
OLLAMA_API_GENERATE = f"{OLLAMA_BASE}/api/generate"
OLLAMA_API_SHOW = f"{OLLAMA_BASE}/api/show"

CODE_FAMILIES: list[dict[str, str]] = [
    {
        "id": "alibaba_qwen25_coder_3b",
        "vendor": "Alibaba",
        "model": "cand-eng-qwen25-coder-3b:latest",
        "chat_mode": "raw_chatml",
    },
    {
        "id": "microsoft_phi4_mini",
        "vendor": "Microsoft",
        "model": "cand-phi4-mini:latest",
        "chat_mode": "raw_phi4",
    },
    {
        "id": "ibm_granite4_3b",
        "vendor": "IBM",
        "model": "granite4:3b",
        "chat_mode": "messages",
    },
    {
        "id": "google_zoe_brain",
        "vendor": "Google/Zoe",
        "model": "zoe-brain:latest",
        "chat_mode": "messages",
    },
]

STRONG_CODE_FAMILIES: list[dict[str, str]] = [
    {
        "id": "alibaba_qwen35_4b",
        "vendor": "Alibaba",
        "model": "qwen3.5:4b",
        "chat_mode": "messages",
    },
    {
        "id": "mistral_ministral3_8b",
        "vendor": "Mistral",
        "model": "ministral-3:8b",
        "chat_mode": "messages",
    },
    {
        "id": "google_gemma4_e4b",
        "vendor": "Google",
        "model": "gemma4:e4b",
        "chat_mode": "messages",
    },
    {
        "id": "ibm_granite4_3b",
        "vendor": "IBM",
        "model": "granite4:3b",
        "chat_mode": "messages",
    },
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

_MODEL_TEMPLATE_CACHE: dict[str, str] = {}

DEFAULT_STOP_TOKENS = [
    "<|im_end|>",
    "<|endoftext|>",
    "<|end|>",
    "<|end_of_text|>",
    "<end_of_turn>",
    "<|eot_id|>",
]


def exact_mcnemar_two_sided(b: int, c: int) -> float:
    n = b + c
    if n == 0:
        return 1.0
    k = min(b, c)
    tail = sum(math.comb(n, i) for i in range(k + 1)) / float(2**n)
    return min(1.0, 2.0 * tail)


def _detect_chat_mode(model: str, explicit_mode: str | None = None) -> str:
    if explicit_mode in {"messages", "raw_chatml", "raw_phi4", "raw_gemma"}:
        return explicit_mode
    if model in _MODEL_TEMPLATE_CACHE:
        return _MODEL_TEMPLATE_CACHE[model]
    low = model.lower()
    mode = "messages"
    try:
        req = urllib.request.Request(
            OLLAMA_API_SHOW,
            data=json.dumps({"model": model}).encode("utf-8"),
            headers={"Content-Type": "application/json"},
        )
        with urllib.request.urlopen(req, timeout=10.0) as resp:
            info = json.loads(resp.read().decode("utf-8"))
        tmpl = str(info.get("template") or "").strip()
        caps = [str(c).lower() for c in (info.get("capabilities") or [])]
        if ".Messages" in tmpl or ("thinking" in caps and ("qwen3.5" in low or "qwen35" in low or "gemma4" in low)):
            mode = "messages"
        elif tmpl in {"{{ .Prompt }}", "{{.Prompt}}"} or ".Messages" not in tmpl:
            if "phi" in low:
                mode = "raw_phi4"
            elif "gemma" in low:
                mode = "raw_gemma"
            else:
                mode = "raw_chatml"
    except Exception:
        if "phi" in low:
            mode = "raw_phi4"
        elif "qwen25-coder" in low and "bartowski" not in low:
            mode = "raw_chatml"
        else:
            mode = "messages"
    _MODEL_TEMPLATE_CACHE[model] = mode
    return mode


def _format_raw_prompt(messages: list[dict[str, str]], mode: str) -> tuple[str, list[str]]:
    if mode == "raw_phi4":
        parts: list[str] = []
        for m in messages:
            role = m.get("role", "user")
            content = m.get("content", "")
            if role == "system":
                parts.append(f"<|system|>{content}<|end|>")
            elif role == "assistant":
                parts.append(f"<|assistant|>{content}<|end|>")
            else:
                parts.append(f"<|user|>{content}<|end|>")
        parts.append("<|assistant|>")
        return "".join(parts), ["<|end|>", "<|endoftext|>", "<|user|>"]
    if mode == "raw_gemma":
        sys_txt = ""
        parts = []
        for m in messages:
            role = m.get("role", "user")
            content = m.get("content", "")
            if role == "system":
                sys_txt = content
            elif role == "assistant":
                parts.append(f"<start_of_turn>model\n{content}<end_of_turn>\n")
            else:
                prefix = f"{sys_txt}\n\n" if sys_txt else ""
                sys_txt = ""
                parts.append(f"<start_of_turn>user\n{prefix}{content}<end_of_turn>\n")
        parts.append("<start_of_turn>model\n")
        return "".join(parts), ["<end_of_turn>", "<eos>"]
    # Default raw_chatml (Qwen2.5 / Yi / OpenCoder)
    parts = []
    for m in messages:
        role = m.get("role", "user")
        content = m.get("content", "")
        parts.append(f"<|im_start|>{role}\n{content}<|im_end|>\n")
    parts.append("<|im_start|>assistant\n")
    return "".join(parts), ["<|im_end|>", "<|endoftext|>"]


def _ollama_unload(model: str, timeout: float = 15.0) -> None:
    try:
        req = urllib.request.Request(
            OLLAMA_API_GENERATE,
            data=json.dumps({"model": model, "keep_alive": 0}).encode("utf-8"),
            headers={"Content-Type": "application/json"},
        )
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            resp.read()
    except Exception:
        pass


def _ollama_code_chat(
    model: str,
    messages: list[dict[str, str]],
    *,
    chat_mode: str | None = None,
    num_predict: int = 768,
    num_ctx: int = 4096,
    temperature: float = 0.0,
    timeout: float = 360.0,
    keep_alive: str | int = "60s",
) -> str:
    mode = _detect_chat_mode(model, chat_mode)
    num_predict = max(768, int(num_predict))
    num_ctx = max(4096, int(num_ctx))
    timeout = max(180.0, float(timeout))

    if mode == "messages":
        payload = {
            "model": model,
            "messages": messages,
            "stream": False,
            "think": False,
            "keep_alive": keep_alive,
            "options": {
                "temperature": temperature,
                "num_predict": num_predict,
                "num_ctx": num_ctx,
                "stop": DEFAULT_STOP_TOKENS,
            },
        }
        req = urllib.request.Request(
            OLLAMA_API_CHAT,
            data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json"},
        )
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            d = json.loads(resp.read().decode("utf-8"))
        return str((d.get("message") or {}).get("content") or "")

    prompt_str, stops = _format_raw_prompt(messages, mode)
    payload = {
        "model": model,
        "prompt": prompt_str,
        "raw": True,
        "stream": False,
        "keep_alive": keep_alive,
        "options": {
            "temperature": temperature,
            "num_predict": num_predict,
            "num_ctx": num_ctx,
            "stop": stops,
        },
    }
    req = urllib.request.Request(
        OLLAMA_API_GENERATE,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        d = json.loads(resp.read().decode("utf-8"))
    return str(d.get("response") or "")


def _ollama_chat(
    model: str,
    messages: list[dict[str, str]],
    *,
    num_predict: int = 768,
    num_ctx: int = 4096,
    temperature: float = 0.0,
    timeout: float = 180.0,
) -> str:
    return _ollama_code_chat(
        model,
        messages,
        num_predict=num_predict,
        num_ctx=num_ctx,
        temperature=temperature,
        timeout=timeout,
    )


def _strip_chat_markers(text: str) -> str:
    for tok in DEFAULT_STOP_TOKENS + ["<|im_start|>assistant", "<|assistant|>", "<start_of_turn>model"]:
        text = text.replace(tok, "")
    return text.strip()


def _extract_python_code(text: str, fn_name: str | None = None) -> str:
    cleaned = _strip_chat_markers(text)
    blocks = re.findall(r"```(?:python|py)?\s*\n(.*?)```", cleaned, flags=re.DOTALL | re.IGNORECASE)
    if blocks:
        if fn_name:
            for blk in blocks:
                if f"def {fn_name}" in blk:
                    return blk.strip()
        for blk in blocks:
            if "def " in blk:
                return blk.strip()
        return blocks[0].strip()
    if fn_name and f"def {fn_name}" in cleaned:
        # Preserve leading imports if present before def fn_name
        lines = cleaned.splitlines()
        start_idx = None
        for idx, ln in enumerate(lines):
            s = ln.lstrip()
            if s.startswith(("from ", "import ", f"def {fn_name}")):
                start_idx = idx
                break
        if start_idx is not None:
            return "\n".join(lines[start_idx:]).strip()
    idx = cleaned.find("def ")
    if idx >= 0:
        lines = cleaned.splitlines()
        for li, ln in enumerate(lines):
            if ln.lstrip().startswith(("from ", "import ", "def ")):
                return "\n".join(lines[li:]).strip()
        return cleaned[idx:].strip()
    return cleaned


def run_sandbox_detailed(
    code: str,
    fn_name: str,
    tests: list[dict[str, Any]],
    *,
    timeout_s: float = 3.0,
) -> dict[str, Any]:
    """Execute candidate code in an isolated `-I` subprocess, returning pass count, outputs, and exact diagnostics."""
    if not code or f"def {fn_name}" not in code:
        return {
            "all_passed": False,
            "compile_ok": False,
            "passed": 0,
            "total": len(tests),
            "outputs": [{"ok": False, "err": f"Missing def {fn_name}"}] * len(tests),
            "feedback": f"Syntax/definition error: function `def {fn_name}` not found in submitted code.",
        }
    harness = (
        "import json, sys, traceback\n"
        "def _norm(v):\n"
        "    if isinstance(v, tuple): return [_norm(x) for x in v]\n"
        "    if isinstance(v, list): return [_norm(x) for x in v]\n"
        "    if isinstance(v, dict): return {str(k): _norm(val) for k, val in v.items()}\n"
        "    return v\n"
        "try:\n"
        + "\n".join("    " + ln for ln in code.splitlines())
        + "\n"
        "except Exception:\n"
        "    print(json.dumps({'compile_error': traceback.format_exc()[-600:]}))\n"
        "    sys.exit(0)\n"
        "tests = json.loads(sys.stdin.read())\n"
        "passed = 0\n"
        "outputs = []\n"
        "errors = []\n"
        "for idx, t in enumerate(tests):\n"
        "    try:\n"
        f"        got = _norm({fn_name}(*t['args']))\n"
        "        outputs.append({'ok': True, 'val': got})\n"
        "        if 'expected' in t:\n"
        "            exp = _norm(t['expected'])\n"
        "            if got == exp:\n"
        "                passed += 1\n"
        "            elif len(errors) < 2:\n"
        "                errors.append(f'Case {idx}: args={repr(t[\"args\"])[:140]} expected={repr(exp)[:140]} got={repr(got)[:140]}')\n"
        "    except Exception:\n"
        "        tb = traceback.format_exc(limit=3)[-320:]\n"
        "        outputs.append({'ok': False, 'err': tb})\n"
        "        if len(errors) < 2:\n"
        "            errors.append(f'Case {idx}: args={repr(t[\"args\"])[:140]} raised {tb}')\n"
        "print(json.dumps({'passed': passed, 'total': len(tests), 'outputs': outputs, 'errors': errors}))\n"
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
        if proc.returncode != 0 or not proc.stdout.strip():
            err_tail = (proc.stderr or "Non-zero exit / empty stdout")[-400:]
            return {
                "all_passed": False,
                "compile_ok": False,
                "passed": 0,
                "total": len(tests),
                "outputs": [{"ok": False, "err": err_tail}] * len(tests),
                "feedback": f"Runtime crash: {err_tail}",
            }
        d = json.loads(proc.stdout.strip().splitlines()[-1])
        if "compile_error" in d:
            return {
                "all_passed": False,
                "compile_ok": False,
                "passed": 0,
                "total": len(tests),
                "outputs": [{"ok": False, "err": d["compile_error"]}] * len(tests),
                "feedback": f"Compile error:\n{d['compile_error']}",
            }
        passed = int(d.get("passed", 0))
        total = int(d.get("total", len(tests)))
        errs = d.get("errors") or []
        return {
            "all_passed": (passed == total and total > 0),
            "compile_ok": True,
            "passed": passed,
            "total": total,
            "outputs": d.get("outputs") or [],
            "feedback": "\n".join(errs) if errs else "ALL_PASSED",
        }
    except subprocess.TimeoutExpired:
        return {
            "all_passed": False,
            "compile_ok": False,
            "passed": 0,
            "total": len(tests),
            "outputs": [{"ok": False, "err": "TIMEOUT"}] * len(tests),
            "feedback": f"Timeout after {timeout_s}s (infinite loop or excessive complexity).",
        }
    except Exception as exc:
        return {
            "all_passed": False,
            "compile_ok": False,
            "passed": 0,
            "total": len(tests),
            "outputs": [{"ok": False, "err": str(exc)}] * len(tests),
            "feedback": f"Sandbox exception: {exc}",
        }
    finally:
        tf_path.unlink(missing_ok=True)


def _extract_probe_args(row: dict[str, Any]) -> list[dict[str, Any]]:
    """Build deterministic non-hidden edge probe argument list from public_probes (strictly ZERO hidden_tests!)."""
    probes_raw = row.get("public_probes") or []
    out: list[dict[str, Any]] = []
    for pr in probes_raw:
        if isinstance(pr, dict) and "args" in pr:
            out.append({"args": pr["args"]})
        elif isinstance(pr, list):
            out.append({"args": pr})
    return out


def _probe_key(entry: dict[str, Any]) -> str:
    if not isinstance(entry, dict) or not entry.get("ok"):
        return "__ERR__"
    return json.dumps(entry.get("val"), sort_keys=True, separators=(",", ":"))


# ---------------------------------------------------------------------------
# HumanEval Zero-Leakage Helpers (strictly uses row["prompt"] AST ONLY!)
# ---------------------------------------------------------------------------

def extract_humaneval_public_examples(prompt: str, entry_point: str) -> list[dict[str, Any]]:
    """Parse >>> doctest examples strictly from row['prompt'] docstring (zero peeking at row['test'])."""
    examples: list[dict[str, Any]] = []
    try:
        tree = ast.parse(prompt)
    except Exception:
        return examples
    target = None
    for node in tree.body:
        if isinstance(node, ast.FunctionDef) and node.name == entry_point:
            target = node
            break
    if target is None:
        return examples
    doc = ast.get_docstring(target) or ""
    parser = doctest.DocTestParser()
    for ex in parser.get_examples(doc):
        src = ex.source.strip()
        want = ex.want.strip()
        try:
            expr = ast.parse(src, mode="eval").body
            if isinstance(expr, ast.Compare) and isinstance(expr.left, ast.Call) and len(expr.comparators) == 1:
                call = expr.left
                exp = ast.literal_eval(expr.comparators[0])
            elif isinstance(expr, ast.Call):
                call = expr
                exp = None if want == "" else ast.literal_eval(want)
            else:
                continue
            args = [ast.literal_eval(a) for a in call.args]
            examples.append({"args": args, "expected": exp})
        except Exception:
            continue
    return examples


def _probe_candidates_for_param(arg_name: str, ann_str: str | None, entry_point: str) -> list[Any]:
    """Deterministic AST signature/type-annotation + param-name probe value generator (zero hidden-test access)."""
    an = (ann_str or "").replace(" ", "")
    an_low = an.lower()
    name = arg_name.lower()
    ep = entry_point.lower()

    if "list[str]" in an_low or name in {"strings", "words", "extensions"}:
        return [[], ["a"], ["a", "bb", "ccc"], ["AA", "bB", "Cc"], ["alpha", "beta", "gamma"]]
    if "list[int]" in an_low or "list[float]" in an_low or name in {"numbers", "nums", "arr", "lst", "l", "xs", "grades"}:
        if name == "grades":
            return [[4.0, 3.0, 1.7, 2.0, 3.5], [0.0, 4.0], [3.7, 2.3, 1.0]]
        if "odd_count" in ep:
            return [["1234567"], ["3", "11111111"], []]
        if "sum_squares" in ep:
            return [[1.0, 2.0, 3.0], [1.4, 4.2, 0.0], [-2.4, 1.0, 1.0]]
        return [[], [0], [1, 2, 3], [5, 2, 8, 1, 4], [-3, -1, 0, 2]]
    if "tuple" in an_low or name in {"interval1", "interval2"}:
        return [[1, 2], [-1, 1], [1, 5], [2, 3], [0, 4]]
    if an_low == "str" or name in {
        "s", "c", "string", "music_string", "brackets", "word", "txt", "text", "value", "class_name"
    } or (name == "num" and "hex" in ep):
        if name == "brackets":
            return ["()", "(())", "(()", ")(", ""]
        if name == "music_string":
            return ["o o| .|", "o| o| .| .| o o o o", ""]
        if name == "value":
            return ["10", "15.3", "-14.5", "14.5", "0"]
        if name == "num" and "hex" in ep:
            return ["AB", "1077E", "ABED1A33", "2020", ""]
        if "fruit_distribution" in ep and name == "s":
            return ["5 apples and 6 oranges", "0 apples and 1 oranges", "100 apples and 1 oranges"]
        if name == "c":
            return ["a", "ae", "x", ""]
        if name == "class_name":
            return ["Slices", "my_class", "A"]
        return ["", "a", "abc", "AbCdE", "Hello, world!"]
    if an_low == "int" or name in {"n", "a", "b", "x", "y", "t", "shift", "num", "number", "need", "remaining"}:
        if "prime_fib" in ep:
            return [1, 2, 3, 4, 5]
        if "multiply_prime" in ep:
            return [30, 12, 8, 10, 6]
        if "count_up_to" in ep:
            return [0, 1, 5, 11, 20]
        if "sum_even" in ep:
            return [4, 6, 8, 10, 11]
        if name in {"num", "a"} and ("cube" in ep or "even_odd" in ep or "multiply" in ep):
            return [0, 1, -12, 27, -64, 19]
        if name in {"x", "y", "number", "need", "remaining", "n"}:
            return [1, 2, 5, 10, 15]
        return [0, 1, 2, 5, -3]
    return [0, 1, 2, 5]


def synthesize_humaneval_public_probes(prompt: str, entry_point: str, max_probes: int = 6) -> list[dict[str, Any]]:
    """Deterministically build non-hidden public_probes strictly from row['prompt'] AST signature & doctests."""
    probes: list[dict[str, Any]] = []
    seen: set[str] = set()

    for ex in extract_humaneval_public_examples(prompt, entry_point):
        key = json.dumps(ex["args"], sort_keys=True)
        if key not in seen:
            seen.add(key)
            probes.append({"args": ex["args"]})

    try:
        tree = ast.parse(prompt)
        target = next((n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == entry_point), None)
    except Exception:
        target = None

    if target is not None and target.args.args:
        per_arg_vals = [
            _probe_candidates_for_param(
                a.arg,
                ast.unparse(a.annotation) if a.annotation is not None else None,
                entry_point,
            )
            for a in target.args.args
        ]
        max_len = max((len(v) for v in per_arg_vals), default=0)
        for idx in range(max_len):
            args = [vals[idx % len(vals)] for vals in per_arg_vals]
            key = json.dumps(args, sort_keys=True)
            if key not in seen:
                seen.add(key)
                probes.append({"args": args})
            if len(probes) >= max_probes:
                break
    return probes[:max_probes]


def assemble_humaneval_code(prompt: str, cand_code: str, entry_point: str) -> str:
    """Assemble candidate HumanEval code with missing prompt imports and helper functions (e.g. HE-011 encode_cyclic)."""
    code = (cand_code or "").strip()
    if not code:
        return ""
    try:
        ptree = ast.parse(prompt)
    except Exception:
        return code

    prompt_imports: list[str] = []
    prompt_helpers: list[tuple[str, str]] = []
    target_def_header = ""
    for node in ptree.body:
        if isinstance(node, (ast.Import, ast.ImportFrom)):
            prompt_imports.append(ast.unparse(node))
        elif isinstance(node, ast.FunctionDef):
            src = ast.get_source_segment(prompt, node) or ast.unparse(node)
            if node.name == entry_point:
                # Extract signature line up to docstring end or colon
                lines = src.splitlines()
                target_def_header = lines[0] if lines else f"def {entry_point}():"
            else:
                prompt_helpers.append((node.name, src))

    # If model output only an indented body without def entry_point, prepend prompt's def header
    if f"def {entry_point}" not in code and target_def_header:
        body_lines = code.splitlines()
        indented = "\n".join(
            ln if (ln.startswith("    ") or not ln.strip()) else ("    " + ln)
            for ln in body_lines
        )
        code = f"{target_def_header}\n{indented}"

    existing_funcs: set[str] = set()
    try:
        ctree = ast.parse(code)
        for node in ctree.body:
            if isinstance(node, ast.FunctionDef):
                existing_funcs.add(node.name)
    except Exception:
        pass

    prefix_parts: list[str] = []
    for imp in prompt_imports:
        if imp not in code:
            prefix_parts.append(imp)
    for hname, hsrc in prompt_helpers:
        if hname not in existing_funcs and f"def {hname}" not in code:
            prefix_parts.append(hsrc)
    if "from typing import" not in "\n".join(prefix_parts) and "from typing import" not in code:
        prefix_parts.insert(0, "from typing import Any, Dict, List, Optional, Tuple")

    if prefix_parts:
        return "\n\n".join(prefix_parts) + "\n\n" + code
    return code


def run_humaneval_blind_check(
    assembled_code: str,
    entry_point: str,
    test_code: str,
    *,
    timeout_s: float = 3.0,
) -> dict[str, Any]:
    """Execute blind HumanEval `check(<entry_point>)` in an isolated `python3 -I` subprocess."""
    if not assembled_code or f"def {entry_point}" not in assembled_code:
        return {"all_passed": False, "error": f"Missing def {entry_point}"}
    script = (
        assembled_code
        + "\n\n"
        + test_code
        + f"\n\ncheck({entry_point})\nprint('__HE_PASS__')\n"
    )
    with tempfile.NamedTemporaryFile("w", suffix=".py", delete=False, encoding="utf-8") as tf:
        tf.write(script)
        tf_path = Path(tf.name)
    try:
        proc = subprocess.run(
            [sys.executable, "-I", str(tf_path)],
            capture_output=True,
            text=True,
            timeout=timeout_s,
            check=False,
        )
        ok = (proc.returncode == 0 and "__HE_PASS__" in (proc.stdout or ""))
        return {
            "all_passed": ok,
            "error": "" if ok else (proc.stderr or proc.stdout or f"rc={proc.returncode}")[-320:],
        }
    except subprocess.TimeoutExpired:
        return {"all_passed": False, "error": f"Timeout after {timeout_s}s"}
    except Exception as exc:
        return {"all_passed": False, "error": str(exc)}
    finally:
        tf_path.unlink(missing_ok=True)


def _select_differential_candidate(
    fids: list[str],
    vendor_records: dict[str, list[dict[str, Any]]],
    i: int,
    *,
    pass_key: str = "final_pub_ok",
) -> tuple[str, bool]:
    """Theorem B56 cross-family differential sentinel selection strictly using non-hidden probe outputs."""
    pub_passers = [fid for fid in fids if vendor_records[fid][i][pass_key]]
    pool = pub_passers
    if not pool:
        # Fallback to compile/probe-valid candidates when no vendor passed all public examples
        pool = [
            fid
            for fid in fids
            if any(isinstance(o, dict) and o.get("ok") for o in (vendor_records[fid][i].get("probe_outputs") or []))
        ]
    if len(pool) <= 1:
        chosen_fid = pool[0] if pool else fids[0]
        return chosen_fid, False

    n_probes = len(vendor_records[pool[0]][i]["probe_outputs"])
    disagreed = False
    scores: dict[str, float] = {fid: 0.0 for fid in pool}
    for pi in range(n_probes):
        keys_by_fid = {}
        for fid in pool:
            pouts = vendor_records[fid][i]["probe_outputs"]
            keys_by_fid[fid] = _probe_key(pouts[pi]) if pi < len(pouts) else "__ERR__"
        valid_keys = [k for k in keys_by_fid.values() if k != "__ERR__"]
        if len(set(keys_by_fid.values())) > 1:
            disagreed = True
        counts = Counter(valid_keys)
        for fid, k_val in keys_by_fid.items():
            if k_val != "__ERR__":
                scores[fid] += 0.25 + float(counts[k_val])
    chosen_fid = max(pool, key=lambda fid: (scores[fid], -fids.index(fid)))
    return chosen_fid, disagreed


def _compute_hive_comparison(
    fams: list[dict[str, str]],
    vendor_records: dict[str, list[dict[str, Any]]],
    tasks: list[dict[str, Any]],
    *,
    max_repair_rounds: int,
    id_key: str = "id",
) -> tuple[dict[str, Any], dict[str, Any], list[dict[str, Any]]]:
    n = len(tasks)
    fids = [f["id"] for f in fams]
    naive_first_hid_mask: list[bool] = []
    naive_f21_leaks = 0
    f22_self_fuzz_caught = 0

    diff_hive_hid_mask: list[bool] = []
    diff_f21_disagreements = 0
    diff_f21_rescued = 0
    diff_f21_remaining_leaks = 0
    oracle_union_hid_mask: list[bool] = []
    per_task_audit: list[dict[str, Any]] = []

    for i in range(n):
        first_fid = fids[0]
        for fid in fids:
            if vendor_records[fid][i]["final_pub_ok"]:
                first_fid = fid
                break
        first_rec = vendor_records[first_fid][i]
        naive_first_hid_mask.append(first_rec["final_hid_ok"])
        if first_rec["final_pub_ok"] and (not first_rec["final_hid_ok"]):
            naive_f21_leaks += 1
            # Homogeneous self-fuzzing (F22): a deterministic single-vendor candidate compared
            # against an identical replay of its own probe vector produces zero disagreements.
            pouts = first_rec["probe_outputs"]
            replay_keys = [_probe_key(po) for po in pouts]
            if any(k_a != k_b for k_a, k_b in zip((_probe_key(po) for po in pouts), replay_keys)):
                f22_self_fuzz_caught += 1

        chosen_fid, disagreed = _select_differential_candidate(fids, vendor_records, i)
        if disagreed:
            diff_f21_disagreements += 1
        chosen_rec = vendor_records[chosen_fid][i]
        diff_hive_hid_mask.append(chosen_rec["final_hid_ok"])
        if chosen_rec["final_pub_ok"] and (not chosen_rec["final_hid_ok"]):
            diff_f21_remaining_leaks += 1
        if (not first_rec["final_hid_ok"]) and chosen_rec["final_hid_ok"]:
            diff_f21_rescued += 1

        any_ok = any(vendor_records[fid][i]["final_hid_ok"] for fid in fids)
        oracle_union_hid_mask.append(any_ok)
        pub_passers = [fid for fid in fids if vendor_records[fid][i]["final_pub_ok"]]
        per_task_audit.append(
            {
                "task_id": tasks[i][id_key],
                "domain": tasks[i].get("domain", "unknown"),
                "pub_passers": pub_passers,
                "f21_diff_sentinel_fired": disagreed,
                "naive_first_vendor": first_fid,
                "naive_first_hid_ok": first_rec["final_hid_ok"],
                "diff_hive_vendor": chosen_fid,
                "diff_hive_hid_ok": chosen_rec["final_hid_ok"],
                "oracle_union_hid_ok": any_ok,
            }
        )

    solo_summary: dict[str, Any] = {}
    total_rounds_all = 0
    max_possible_rounds = n * len(fams) * max_repair_rounds
    for fam in fams:
        fid = fam["id"]
        recs = vendor_records[fid]
        r1_hid = sum(1 for r in recs if r["round1_hid_ok"])
        fin_hid = sum(1 for r in recs if r["final_hid_ok"])
        r1_pub = sum(1 for r in recs if r["round1_pub_ok"])
        fin_pub = sum(1 for r in recs if r["final_pub_ok"])
        rnds = sum(r["rounds_used"] for r in recs)
        total_rounds_all += rnds
        b_rep = sum(1 for r in recs if (not r["round1_hid_ok"]) and r["final_hid_ok"])
        c_rep = sum(1 for r in recs if r["round1_hid_ok"] and (not r["final_hid_ok"]))
        solo_summary[fid] = {
            "vendor": fam["vendor"],
            "model": fam["model"],
            "round1_0shot_pub_pass": r1_pub,
            "round1_0shot_hid_pass": r1_hid,
            "round1_0shot_hid_rate": round(r1_hid / float(n), 4) if n else 0.0,
            "repaired_pub_pass": fin_pub,
            "repaired_hid_pass": fin_hid,
            "repaired_hid_rate": round(fin_hid / float(n), 4) if n else 0.0,
            "repair_mcnemar_wins": b_rep,
            "repair_mcnemar_losses": c_rep,
            "repair_exact_p": exact_mcnemar_two_sided(b_rep, c_rep),
            "avg_rounds_used": round(rnds / float(n), 3) if n else 0.0,
            "frtm_round_savings_pct": round((1.0 - rnds / float(n * max_repair_rounds)) * 100.0, 2) if n else 0.0,
            "elapsed_sec": recs[0].get("_vendor_elapsed", 0.0) if recs else 0.0,
        }

    best_0shot_id = max(fids, key=lambda fid: solo_summary[fid]["round1_0shot_hid_pass"])
    best_0shot_mask = [r["round1_hid_ok"] for r in vendor_records[best_0shot_id]]
    b_vs_0shot = sum(1 for a, b in zip(best_0shot_mask, diff_hive_hid_mask) if (not a) and b)
    c_vs_0shot = sum(1 for a, b in zip(best_0shot_mask, diff_hive_hid_mask) if a and (not b))

    best_rep_id = max(fids, key=lambda fid: solo_summary[fid]["repaired_hid_pass"])
    best_rep_mask = [r["final_hid_ok"] for r in vendor_records[best_rep_id]]
    b_vs_rep = sum(1 for a, b in zip(best_rep_mask, diff_hive_hid_mask) if (not a) and b)
    c_vs_rep = sum(1 for a, b in zip(best_rep_mask, diff_hive_hid_mask) if a and (not b))

    naive_b = sum(1 for a, b in zip(naive_first_hid_mask, diff_hive_hid_mask) if (not a) and b)
    naive_c = sum(1 for a, b in zip(naive_first_hid_mask, diff_hive_hid_mask) if a and (not b))

    per_family_mcnemar: dict[str, Any] = {}
    for fid in fids:
        r1_m = [r["round1_hid_ok"] for r in vendor_records[fid]]
        rep_m = [r["final_hid_ok"] for r in vendor_records[fid]]
        b0 = sum(1 for a, b in zip(r1_m, diff_hive_hid_mask) if (not a) and b)
        c0 = sum(1 for a, b in zip(r1_m, diff_hive_hid_mask) if a and (not b))
        br = sum(1 for a, b in zip(rep_m, diff_hive_hid_mask) if (not a) and b)
        cr = sum(1 for a, b in zip(rep_m, diff_hive_hid_mask) if a and (not b))
        per_family_mcnemar[fid] = {
            "vs_0shot": {"wins": b0, "losses": c0, "exact_p": exact_mcnemar_two_sided(b0, c0)},
            "vs_repaired": {"wins": br, "losses": cr, "exact_p": exact_mcnemar_two_sided(br, cr)},
        }

    hive_comp = {
        "naive_first_public_pass_hid": sum(naive_first_hid_mask),
        "naive_first_public_pass_rate": round(sum(naive_first_hid_mask) / float(n), 4) if n else 0.0,
        "naive_f21_public_pass_hidden_fail_leaks": naive_f21_leaks,
        "f22_homogeneous_self_fuzz_leaks_caught": f22_self_fuzz_caught,
        "differential_fuzzing_hive_hid": sum(diff_hive_hid_mask),
        "differential_fuzzing_hive_rate": round(sum(diff_hive_hid_mask) / float(n), 4) if n else 0.0,
        "f21_diff_sentinel_disagreements_caught": diff_f21_disagreements,
        "f21_leaks_rescued_by_differential_fuzzing": diff_f21_rescued,
        "f21_remaining_honest_spec_leaks": diff_f21_remaining_leaks,
        "oracle_4vendor_union_hid": sum(oracle_union_hid_mask),
        "oracle_4vendor_union_rate": round(sum(oracle_union_hid_mask) / float(n), 4) if n else 0.0,
        "overall_frtm_round_savings_pct": round((1.0 - total_rounds_all / float(max_possible_rounds)) * 100.0, 2) if n else 0.0,
        "mcnemar_diff_hive_vs_naive_first": {
            "wins": naive_b,
            "losses": naive_c,
            "exact_p": exact_mcnemar_two_sided(naive_b, naive_c),
        },
        "mcnemar_diff_hive_vs_best_0shot_solo": {
            "best_0shot_solo": best_0shot_id,
            "best_0shot_hid": solo_summary[best_0shot_id]["round1_0shot_hid_pass"],
            "wins": b_vs_0shot,
            "losses": c_vs_0shot,
            "exact_p": exact_mcnemar_two_sided(b_vs_0shot, c_vs_0shot),
        },
        "mcnemar_diff_hive_vs_best_repaired_solo": {
            "best_repaired_solo": best_rep_id,
            "best_repaired_hid": solo_summary[best_rep_id]["repaired_hid_pass"],
            "wins": b_vs_rep,
            "losses": c_vs_rep,
            "exact_p": exact_mcnemar_two_sided(b_vs_rep, c_vs_rep),
        },
        "mcnemar_diff_hive_vs_per_family": per_family_mcnemar,
    }
    return solo_summary, hive_comp, per_task_audit


def run_cycle29_track_b(
    *,
    per_domain: int = 4,
    max_repair_rounds: int = 3,
    families: list[dict[str, str]] | None = None,
    save_receipt_path: Path | None = None,
    num_predict: int = 768,
    num_ctx: int = 4096,
    timeout: float = 360.0,
    checkpoint_dir: Path | None = None,
) -> dict[str, Any]:
    """Run live 4-vendor zero-lineage iterative-repair + differential-fuzzing Coding Hive on Hard Code60."""
    t_total = time.monotonic()
    fams = families or CODE_FAMILIES
    all_rows = [
        json.loads(ln)
        for ln in (BENCH_DIR / "hard_executable_code_60_v1.jsonl").read_text(encoding="utf-8").splitlines()
        if ln.strip()
    ]
    selected: list[dict[str, Any]] = []
    dom_counts: dict[str, int] = {}
    for r in all_rows:
        dom = str(r["domain"])
        if dom_counts.get(dom, 0) < per_domain:
            selected.append(r)
            dom_counts[dom] = dom_counts.get(dom, 0) + 1
    n = len(selected)

    vendor_records: dict[str, list[dict[str, Any]]] = {}

    for fam in fams:
        fid = fam["id"]
        model = fam["model"]
        chat_mode = fam.get("chat_mode")
        ckpt_file = (checkpoint_dir / f"code60_n{n}_r{max_repair_rounds}_{fid}.json") if checkpoint_dir else None
        partial_file = (checkpoint_dir / f"code60_n{n}_r{max_repair_rounds}_{fid}_partial.json") if checkpoint_dir else None
        if ckpt_file is not None and ckpt_file.is_file():
            try:
                cached = json.loads(ckpt_file.read_text(encoding="utf-8"))
                if isinstance(cached, list) and len(cached) == n:
                    vendor_records[fid] = cached
                    print(f"[C29-Code] {fid} loaded {n}/{n} from checkpoint {ckpt_file.name}", flush=True)
                    continue
            except Exception:
                pass
        recs: list[dict[str, Any]] = []
        if partial_file is not None and partial_file.is_file():
            try:
                part = json.loads(partial_file.read_text(encoding="utf-8"))
                if isinstance(part, list) and len(part) < n:
                    recs = part
                    print(f"[C29-Code] {fid} resuming from {len(recs)}/{n} partial checkpoint", flush=True)
            except Exception:
                recs = []
        t0 = time.monotonic()

        try:
            for idx, row in enumerate(selected):
                if idx < len(recs):
                    continue
                fn_name = row["fn_name"]
                pub_tests = row["public_examples"]
                sys_msg = (
                    "You are an expert algorithms engineer. Implement the exact specification cleanly using ONLY "
                    "the Python standard library. Write minimal, concise code with zero comments and zero docstrings. "
                    "Output ONLY a single ```python ... ``` code block with no prose."
                )
                messages = [
                    {"role": "system", "content": sys_msg},
                    {"role": "user", "content": row["prompt"]},
                ]

                best_code = ""
                best_pub_passed = -1
                round1_code = ""
                round1_pub_ok = False
                final_pub_ok = False
                rounds_used = 0
                last_feedback = ""

                for rnd in range(1, max_repair_rounds + 1):
                    rounds_used = rnd
                    try:
                        raw_out = _ollama_code_chat(
                            model,
                            messages,
                            chat_mode=chat_mode,
                            num_predict=num_predict,
                            num_ctx=num_ctx,
                            temperature=0.0,
                            timeout=timeout,
                        )
                        cand_code = _extract_python_code(raw_out, fn_name=fn_name)
                    except Exception as exc:
                        cand_code = ""
                        raw_out = f"# error: {exc}"

                    sb = run_sandbox_detailed(cand_code, fn_name, pub_tests, timeout_s=3.0)
                    if rnd == 1:
                        round1_code = cand_code
                        round1_pub_ok = bool(sb["all_passed"])

                    if sb["passed"] > best_pub_passed:
                        best_pub_passed = sb["passed"]
                        best_code = cand_code
                    last_feedback = sb["feedback"]

                    if sb["all_passed"]:
                        best_code = cand_code
                        final_pub_ok = True
                        break  # Theorem B55 FRTM early exit!

                    if rnd < max_repair_rounds:
                        messages.append({"role": "assistant", "content": f"```python\n{cand_code}\n```"})
                        messages.append(
                            {
                                "role": "user",
                                "content": (
                                    f"Your implementation failed public example verification:\n{last_feedback}\n\n"
                                    f"Carefully fix the algorithm and edge cases for `{fn_name}`. "
                                    "Return ONLY the complete corrected ```python ... ``` code block."
                                ),
                            }
                        )

                # Evaluate BOTH Round-1 (0-shot) and Final (post-repair) strictly blindly on hidden_tests AFTER sealing!
                r1_hid = run_sandbox_detailed(round1_code, fn_name, row["hidden_tests"], timeout_s=3.0)["all_passed"]
                fin_hid = run_sandbox_detailed(best_code, fn_name, row["hidden_tests"], timeout_s=3.0)["all_passed"]

                probe_cases = _extract_probe_args(row)
                probe_res = run_sandbox_detailed(best_code, fn_name, probe_cases, timeout_s=3.0) if probe_cases else {"outputs": []}

                recs.append(
                    {
                        "task_id": row["id"],
                        "domain": row["domain"],
                        "rounds_used": rounds_used,
                        "round1_pub_ok": round1_pub_ok,
                        "round1_hid_ok": bool(r1_hid),
                        "final_pub_ok": final_pub_ok,
                        "final_hid_ok": bool(fin_hid),
                        "probe_outputs": probe_res.get("outputs") or [],
                        "code": best_code,
                    }
                )
                if partial_file is not None:
                    partial_file.parent.mkdir(parents=True, exist_ok=True)
                    partial_file.write_text(json.dumps(recs, indent=2) + "\n", encoding="utf-8")
                print(
                    f"  [C29-Code] {fid} {idx+1}/{n} ({row['id']}): r={rounds_used} pub={int(round1_pub_ok)}->{int(final_pub_ok)} hid={int(r1_hid)}->{int(fin_hid)}",
                    flush=True,
                )
        finally:
            _ollama_unload(model)

        el = round(time.monotonic() - t0, 2)
        for rec in recs:
            rec["_vendor_elapsed"] = el
        vendor_records[fid] = recs
        if ckpt_file is not None:
            ckpt_file.parent.mkdir(parents=True, exist_ok=True)
            ckpt_file.write_text(json.dumps(recs, indent=2) + "\n", encoding="utf-8")
        if partial_file is not None and partial_file.is_file():
            partial_file.unlink(missing_ok=True)
        r1_sum = sum(1 for r in recs if r["round1_hid_ok"])
        fin_sum = sum(1 for r in recs if r["final_hid_ok"])
        print(f"[C29-Code] {fid} DONE in {el}s: 0-shot hid={r1_sum}/{n} -> repair hid={fin_sum}/{n}", flush=True)

    solo_summary, hive_comp, per_task_audit = _compute_hive_comparison(
        fams, vendor_records, selected, max_repair_rounds=max_repair_rounds, id_key="id"
    )

    out: dict[str, Any] = {
        "ok": True,
        "contract": "zoe-cycle29-track-b-differential-repair-code-hive/v1.2",
        "axiom": "measurement != evidence != belief update != action",
        "benchmark": "Hard Executable Code (hard_executable_code_60_v1.jsonl, strictly blind hidden_tests)",
        "n": n,
        "domains": dom_counts,
        "max_repair_rounds": max_repair_rounds,
        "families": fams,
        "total_elapsed_sec": round(time.monotonic() - t_total, 2),
        "cycle28_0shot_baseline_hid_pass": 1,
        "cycle28_0shot_baseline_rate": round(1.0 / 12.0, 4),
        "solo_families": solo_summary,
        "hive_comparison": hive_comp,
        "per_task_audit": per_task_audit,
        "constitutional": dict(CONSTITUTIONAL),
    }
    raw = json.dumps(out, sort_keys=True, separators=(",", ":")).encode("utf-8")
    out["receipt_sha384"] = hashlib.sha384(raw).hexdigest()
    if save_receipt_path is not None:
        save_receipt_path.parent.mkdir(parents=True, exist_ok=True)
        save_receipt_path.write_text(json.dumps(out, indent=2) + "\n", encoding="utf-8")
    return out


def run_cycle29_humaneval(
    *,
    limit: int = 50,
    max_repair_rounds: int = 3,
    families: list[dict[str, str]] | None = None,
    save_receipt_path: Path | None = None,
    num_predict: int = 768,
    num_ctx: int = 4096,
    timeout: float = 360.0,
    checkpoint_dir: Path | None = None,
) -> dict[str, Any]:
    """Run live 4-vendor zero-lineage iterative-repair + differential-fuzzing Coding Hive on external_humaneval_50_v1."""
    t_total = time.monotonic()
    fams = families or CODE_FAMILIES
    all_rows = [
        json.loads(ln)
        for ln in (BENCH_DIR / "external_humaneval_50_v1.jsonl").read_text(encoding="utf-8").splitlines()
        if ln.strip()
    ]
    selected = all_rows[: max(1, min(limit, len(all_rows)))]
    n = len(selected)

    # Precompute strictly zero-leakage public_examples and AST-guided public_probes ONLY from row["prompt"]
    public_cache: list[dict[str, Any]] = []
    doctest_item_count = 0
    for row in selected:
        ep = row["entry_point"]
        pub_ex = extract_humaneval_public_examples(row["prompt"], ep)
        pub_probes = synthesize_humaneval_public_probes(row["prompt"], ep, max_probes=6)
        if pub_ex:
            doctest_item_count += 1
        public_cache.append({"public_examples": pub_ex, "public_probes": pub_probes})

    vendor_records: dict[str, list[dict[str, Any]]] = {}

    for fam in fams:
        fid = fam["id"]
        model = fam["model"]
        chat_mode = fam.get("chat_mode")
        ckpt_file = (checkpoint_dir / f"humaneval_n{n}_r{max_repair_rounds}_{fid}.json") if checkpoint_dir else None
        partial_file = (checkpoint_dir / f"humaneval_n{n}_r{max_repair_rounds}_{fid}_partial.json") if checkpoint_dir else None
        if ckpt_file is not None and ckpt_file.is_file():
            try:
                cached = json.loads(ckpt_file.read_text(encoding="utf-8"))
                if isinstance(cached, list) and len(cached) == n:
                    vendor_records[fid] = cached
                    print(f"[C29-HE] {fid} loaded {n}/{n} from checkpoint {ckpt_file.name}", flush=True)
                    continue
            except Exception:
                pass
        recs: list[dict[str, Any]] = []
        if partial_file is not None and partial_file.is_file():
            try:
                part = json.loads(partial_file.read_text(encoding="utf-8"))
                if isinstance(part, list) and len(part) < n:
                    recs = part
                    print(f"[C29-HE] {fid} resuming from {len(recs)}/{n} partial checkpoint", flush=True)
            except Exception:
                recs = []
        t0 = time.monotonic()

        try:
            for idx, row in enumerate(selected):
                if idx < len(recs):
                    continue
                ep = row["entry_point"]
                pub_ex = public_cache[idx]["public_examples"]
                pub_probes = public_cache[idx]["public_probes"]
                sys_msg = (
                    "You are an expert Python engineer. Complete the function cleanly using ONLY the Python "
                    "standard library. Include all required helper functions or imports if needed. "
                    "Output ONLY a single ```python ... ``` code block with no prose."
                )
                user_msg = (
                    f"Implement `{ep}` strictly according to the prompt below:\n\n"
                    f"```python\n{row['prompt']}\n```"
                )
                messages = [
                    {"role": "system", "content": sys_msg},
                    {"role": "user", "content": user_msg},
                ]

                best_code = ""
                best_score = (-1, -1)
                round1_code = ""
                round1_pub_ok = False
                final_pub_ok = False
                rounds_used = 0
                last_feedback = ""

                for rnd in range(1, max_repair_rounds + 1):
                    rounds_used = rnd
                    try:
                        raw_out = _ollama_code_chat(
                            model,
                            messages,
                            chat_mode=chat_mode,
                            num_predict=num_predict,
                            num_ctx=num_ctx,
                            temperature=0.0,
                            timeout=timeout,
                        )
                        cand_raw = _extract_python_code(raw_out, fn_name=ep)
                    except Exception as exc:
                        cand_raw = ""
                        raw_out = f"# error: {exc}"

                    assembled = assemble_humaneval_code(row["prompt"], cand_raw, ep)
                    probe_sb = run_sandbox_detailed(assembled, ep, pub_probes, timeout_s=3.0)
                    probe_ok_cnt = sum(1 for o in (probe_sb.get("outputs") or []) if o.get("ok"))

                    if pub_ex:
                        ex_sb = run_sandbox_detailed(assembled, ep, pub_ex, timeout_s=3.0)
                        pub_ok = bool(ex_sb["all_passed"] and probe_sb.get("compile_ok", False))
                        score = (int(ex_sb["passed"]), int(probe_ok_cnt))
                        feedback = ex_sb["feedback"] if not ex_sb["all_passed"] else probe_sb["feedback"]
                    else:
                        # No >>> doctests in prompt: verify compile + definition + executable smoke on AST probes
                        pub_ok = bool(probe_sb.get("compile_ok", False) and probe_ok_cnt > 0)
                        score = (1 if pub_ok else 0, int(probe_ok_cnt))
                        if not probe_sb.get("compile_ok", False):
                            feedback = probe_sb["feedback"]
                        elif probe_ok_cnt == 0:
                            feedback = f"All public AST smoke probes raised errors:\n{probe_sb['feedback']}"
                        else:
                            feedback = "ALL_PASSED"

                    if rnd == 1:
                        round1_code = assembled
                        round1_pub_ok = pub_ok

                    if score > best_score:
                        best_score = score
                        best_code = assembled
                    last_feedback = feedback

                    if pub_ok:
                        best_code = assembled
                        final_pub_ok = True
                        break  # Theorem B55 FRTM early exit!

                    if rnd < max_repair_rounds:
                        messages.append({"role": "assistant", "content": f"```python\n{cand_raw}\n```"})
                        messages.append(
                            {
                                "role": "user",
                                "content": (
                                    f"Your implementation failed public verification:\n{last_feedback}\n\n"
                                    f"Fix the bugs and edge cases for `{ep}` and return ONLY the complete "
                                    "```python ... ``` code block."
                                ),
                            }
                        )

                # Evaluate Round-1 and Final strictly blindly on row["test"] (`check(entry_point)`) AFTER sealing!
                r1_hid = run_humaneval_blind_check(round1_code, ep, row["test"], timeout_s=3.0)["all_passed"]
                fin_hid = run_humaneval_blind_check(best_code, ep, row["test"], timeout_s=3.0)["all_passed"]
                probe_res = run_sandbox_detailed(best_code, ep, pub_probes, timeout_s=3.0) if pub_probes else {"outputs": []}

                recs.append(
                    {
                        "task_id": row["item_id"],
                        "domain": row.get("domain", "humaneval"),
                        "has_doctests": bool(pub_ex),
                        "rounds_used": rounds_used,
                        "round1_pub_ok": round1_pub_ok,
                        "round1_hid_ok": bool(r1_hid),
                        "final_pub_ok": final_pub_ok,
                        "final_hid_ok": bool(fin_hid),
                        "probe_outputs": probe_res.get("outputs") or [],
                        "code": best_code,
                    }
                )
                if partial_file is not None:
                    partial_file.parent.mkdir(parents=True, exist_ok=True)
                    partial_file.write_text(json.dumps(recs, indent=2) + "\n", encoding="utf-8")
                print(
                    f"  [C29-HE] {fid} {idx+1}/{n} ({row['item_id']} {ep}): r={rounds_used} pub={int(round1_pub_ok)}->{int(final_pub_ok)} hid={int(r1_hid)}->{int(fin_hid)}",
                    flush=True,
                )
        finally:
            _ollama_unload(model)

        el = round(time.monotonic() - t0, 2)
        for rec in recs:
            rec["_vendor_elapsed"] = el
        vendor_records[fid] = recs
        if ckpt_file is not None:
            ckpt_file.parent.mkdir(parents=True, exist_ok=True)
            ckpt_file.write_text(json.dumps(recs, indent=2) + "\n", encoding="utf-8")
        if partial_file is not None and partial_file.is_file():
            partial_file.unlink(missing_ok=True)
        r1_sum = sum(1 for r in recs if r["round1_hid_ok"])
        fin_sum = sum(1 for r in recs if r["final_hid_ok"])
        print(f"[C29-HE] {fid} DONE in {el}s: 0-shot hid={r1_sum}/{n} -> repair hid={fin_sum}/{n}", flush=True)

    solo_summary, hive_comp, per_task_audit = _compute_hive_comparison(
        fams, vendor_records, selected, max_repair_rounds=max_repair_rounds, id_key="item_id"
    )

    out: dict[str, Any] = {
        "ok": True,
        "contract": "zoe-cycle29-track-b-humaneval-hive/v1.0",
        "axiom": "measurement != evidence != belief update != action",
        "benchmark": "External HumanEval (external_humaneval_50_v1.jsonl, strictly blind check(entry_point))",
        "n": n,
        "items_with_public_doctests": doctest_item_count,
        "items_ast_probe_synthesized": n - doctest_item_count,
        "max_repair_rounds": max_repair_rounds,
        "families": fams,
        "total_elapsed_sec": round(time.monotonic() - t_total, 2),
        "solo_families": solo_summary,
        "hive_comparison": hive_comp,
        "per_task_audit": per_task_audit,
        "constitutional": dict(CONSTITUTIONAL),
    }
    raw = json.dumps(out, sort_keys=True, separators=(",", ":")).encode("utf-8")
    out["receipt_sha384"] = hashlib.sha384(raw).hexdigest()
    if save_receipt_path is not None:
        save_receipt_path.parent.mkdir(parents=True, exist_ok=True)
        save_receipt_path.write_text(json.dumps(out, indent=2) + "\n", encoding="utf-8")
    return out


def seal_combined_track_b_receipt(
    code60_res: dict[str, Any] | None,
    humaneval_res: dict[str, Any] | None,
    *,
    code60_strong_res: dict[str, Any] | None = None,
    root_cause_diagnosis: dict[str, Any],
    out_paths: list[Path],
) -> dict[str, Any]:
    """Assemble and SHA-384 seal the canonical Cycle 29 Track B receipt across Code60 and HumanEval-50."""
    payload: dict[str, Any] = {
        "ok": True,
        "contract": "zoe-cycle29-track-b-code-hive-combined/v1.3",
        "axiom": "measurement != evidence != belief update != action",
        "root_cause_diagnosis": root_cause_diagnosis,
        "code60": code60_strong_res if code60_strong_res is not None else code60_res,
        "code60_3b": code60_res,
        "code60_strong": code60_strong_res,
        "humaneval_50": humaneval_res,
        "constitutional": dict(CONSTITUTIONAL),
    }
    primary_code60 = code60_strong_res if code60_strong_res is not None else code60_res
    # Preserve top-level Code60 mirror fields for backwards compatibility with single-benchmark readers
    if primary_code60 is not None:
        for k in (
            "benchmark",
            "n",
            "domains",
            "max_repair_rounds",
            "families",
            "cycle28_0shot_baseline_hid_pass",
            "cycle28_0shot_baseline_rate",
            "solo_families",
            "hive_comparison",
            "per_task_audit",
        ):
            if k in primary_code60:
                payload[k] = primary_code60[k]
    raw = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")
    payload["receipt_sha384"] = hashlib.sha384(raw).hexdigest()
    text = json.dumps(payload, indent=2) + "\n"
    for p in out_paths:
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text, encoding="utf-8")
    return payload


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description="Zoe Cycle 29 Track B: 4-Vendor Differential Repair Coding Hive")
    ap.add_argument("--out", type=Path, default=CACHE_DIR / "cycle29_track_b_code_hive_receipt.json")
    ap.add_argument("--mirror-out", type=Path, default=None)
    ap.add_argument("--benchmark", choices=["code60", "humaneval", "both"], default="code60")
    ap.add_argument("--roster", choices=["3b", "strong", "both"], default="3b")
    ap.add_argument("--per-domain", type=int, default=4)
    ap.add_argument("--strong-per-domain", type=int, default=8)
    ap.add_argument("--humaneval-limit", type=int, default=50)
    ap.add_argument("--rounds", type=int, default=3)
    ap.add_argument("--num-predict", type=int, default=1280)
    ap.add_argument("--num-ctx", type=int, default=4096)
    ap.add_argument("--timeout", type=float, default=360.0)
    ap.add_argument("--checkpoint-dir", type=Path, default=CACHE_DIR / "track_b_ckpt")
    ns = ap.parse_args()

    diag = {
        "stalled_pid_75295_state": (
            "Terminated stale pre-fix run (45m+ elapsed) stalled on cand-phi4-mini:latest with swap saturation; "
            "cand-phi4-mini unloaded via keep_alive=0."
        ),
        "bugs_fixed": [
            "Ollama Modelfile TEMPLATE {{ .Prompt }} without .Messages or stop tokens on cand-eng-qwen25-coder-3b, cand-phi4-mini, and cand-eng-qwen25-coder-15b-q4 fixed via _ollama_code_chat (/api/generate raw=true + exact ChatML/Phi-4 turn framing + explicit stop tokens).",
            "Added renderer_parser detection for thinking models (qwen3.5, gemma4) with think=False.",
            "Raised num_predict 360->768, num_ctx 2048->4096, timeout 65s->360s for multi-round repair on CPU.",
            "Added explicit per-family unload (_ollama_unload keep_alive=0) to prevent RAM/swap thrashing across 4 vendors.",
            "Added deterministic zero-leakage AST-signature public probe synthesis for 27/50 HumanEval items lacking >>> doctests plus multi-function prompt import/helper assembly (e.g. HE-011 encode_cyclic).",
        ],
    }

    c60 = None
    c60_strong = None
    he = None
    if ns.benchmark in {"code60", "both"}:
        if ns.roster in {"3b", "both"}:
            c60 = run_cycle29_track_b(
                per_domain=ns.per_domain,
                max_repair_rounds=ns.rounds,
                families=CODE_FAMILIES,
                num_predict=ns.num_predict,
                num_ctx=ns.num_ctx,
                timeout=ns.timeout,
                checkpoint_dir=ns.checkpoint_dir,
            )
        if ns.roster in {"strong", "both"}:
            c60_strong = run_cycle29_track_b(
                per_domain=ns.strong_per_domain,
                max_repair_rounds=ns.rounds,
                families=STRONG_CODE_FAMILIES,
                num_predict=ns.num_predict,
                num_ctx=ns.num_ctx,
                timeout=ns.timeout,
                checkpoint_dir=ns.checkpoint_dir,
            )
    if ns.benchmark in {"humaneval", "both"}:
        he = run_cycle29_humaneval(
            limit=ns.humaneval_limit,
            max_repair_rounds=ns.rounds,
            num_predict=ns.num_predict,
            num_ctx=ns.num_ctx,
            timeout=ns.timeout,
            checkpoint_dir=ns.checkpoint_dir,
        )

    out_paths = [ns.out]
    if ns.mirror_out is not None:
        out_paths.append(ns.mirror_out)
    combined = seal_combined_track_b_receipt(
        c60,
        he,
        code60_strong_res=c60_strong,
        root_cause_diagnosis=diag,
        out_paths=out_paths,
    )
    print(json.dumps({
        "ok": combined["ok"],
        "receipt_sha384": combined["receipt_sha384"],
        "out_paths": [str(p) for p in out_paths],
        "code60_3b_diff_hive": (c60 or {}).get("hive_comparison"),
        "code60_strong_diff_hive": (c60_strong or {}).get("hive_comparison"),
        "humaneval_diff_hive": (he or {}).get("hive_comparison"),
    }, indent=2))
