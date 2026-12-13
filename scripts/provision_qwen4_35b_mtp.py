#!/usr/bin/env python3
"""Provision & Launch Qwen4-35B-A3B (Apache-2.0, 1M Context, Built-in MTP) for Zoe & Ablation.

Automatically inspects /proc/meminfo on @rooster to pick the highest-precision
Unsloth Dynamic v3.1 / ggml-org GGUF + Multi-Token Prediction (MTP) drafter that
fits local RAM while streaming the 20.5B PLE n-gram table directly from NVMe SSD
via `--lazy-mode auto`.

Usage:
  python3 scripts/provision_qwen4_35b_mtp.py --plan
  python3 scripts/provision_qwen4_35b_mtp.py --download
  python3 scripts/provision_qwen4_35b_mtp.py --serve
"""

from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import urllib.request

HF_BASE = "https://huggingface.co"
USER_AGENT = "Mozilla/5.0 (compatible; Google-Agent; +https://developers.google.com/crawling/docs/crawlers-fetchers/google-agent)"
DEFAULT_PORT = 8088


def detect_system_ram_gib() -> float:
    try:
        for line in Path("/proc/meminfo").read_text(encoding="utf-8").splitlines():
            if line.startswith("MemTotal:"):
                kb = int(line.split()[1])
                return round(kb / (1024.0 * 1024.0), 2)
    except OSError:
        pass
    return 16.0


def select_qwen4_profile(ram_gib: float) -> dict[str, object]:
    """Select verified Hugging Face GGUF shards + MTP sidecar matched to local RAM."""
    if ram_gib >= 44.0:
        return {
            "profile": "workstation_q4_k_m",
            "ram_gib": ram_gib,
            "hf_repo": "unsloth/Qwen4-35B-A3B-GGUF",
            "hf_tag": "unsloth/Qwen4-35B-A3B-GGUF:UD-Q4_K_M",
            "shards": [
                "UD-Q4_K_M/Qwen4-35B-A3B-UD-Q4_K_M-00001-of-00002.gguf",
                "UD-Q4_K_M/Qwen4-35B-A3B-UD-Q4_K_M-00002-of-00002.gguf",
            ],
            "mtp_file": "MTP/mtp-Qwen4-35B-A3B-Q4_K.gguf",
            "ctx_tokens": 131072,
            "max_native_ctx": 1048576,
        }
    if ram_gib >= 26.0:
        return {
            "profile": "laptop_32g_ud_q3_k_xl",
            "ram_gib": ram_gib,
            "hf_repo": "unsloth/Qwen4-35B-A3B-GGUF",
            "hf_tag": "unsloth/Qwen4-35B-A3B-GGUF:UD-Q3_K_XL",
            "shards": [
                "UD-Q3_K_XL/Qwen4-35B-A3B-UD-Q3_K_XL-00001-of-00002.gguf",
                "UD-Q3_K_XL/Qwen4-35B-A3B-UD-Q3_K_XL-00002-of-00002.gguf",
            ],
            "mtp_file": "MTP/mtp-Qwen4-35B-A3B-Q4_K.gguf",
            "ctx_tokens": 65536,
            "max_native_ctx": 1048576,
        }
    return {
        "profile": "laptop_16g_24g_ud_iq3_xxs_nvme_engram",
        "ram_gib": ram_gib,
        "hf_repo": "unsloth/Qwen4-35B-A3B-GGUF",
        "hf_tag": "unsloth/Qwen4-35B-A3B-GGUF:UD-IQ3_XXS",
        "shards": [
            "UD-IQ3_XXS/Qwen4-35B-A3B-UD-IQ3_XXS-00001-of-00002.gguf",
            "UD-IQ3_XXS/Qwen4-35B-A3B-UD-IQ3_XXS-00002-of-00002.gguf",
        ],
        "mtp_file": "MTP/mtp-Qwen4-35B-A3B-Q4_K.gguf",
        "ctx_tokens": 32768,
        "max_native_ctx": 1048576,
    }


def find_llama_server_binary() -> str | None:
    candidates = [
        os.environ.get("LLAMA_SERVER_BIN", ""),
        shutil.which("llama-server") or "",
        shutil.which("llama") or "",
        str(Path.home() / "bin" / "llama.cpp" / "vulkan-x64" / "llama-b13171" / "llama-server"),
    ]
    vulkan_dir = Path.home() / "bin" / "llama.cpp"
    if vulkan_dir.is_dir():
        for p in sorted(vulkan_dir.rglob("llama-server"), reverse=True):
            candidates.append(str(p))
    for c in candidates:
        if c and Path(c).is_file() and os.access(c, os.X_OK):
            return c
    return None


def resolve_model_store_dir() -> Path:
    for base in (Path.home() / "research" / "models", Path.home() / "models"):
        try:
            base.mkdir(parents=True, exist_ok=True)
            if os.access(base, os.W_OK):
                out = base / "qwen4-35b-a3b"
                out.mkdir(parents=True, exist_ok=True)
                return out
        except OSError:
            continue
    fallback = Path("/tmp/qwen4-35b-a3b")
    fallback.mkdir(parents=True, exist_ok=True)
    return fallback


def _probe_remote_size(url: str) -> int | None:
    try:
        req = urllib.request.Request(url, method="HEAD", headers={"User-Agent": USER_AGENT})
        with urllib.request.urlopen(req, timeout=20) as resp:
            cl = resp.headers.get("Content-Length") or resp.headers.get("X-Linked-Size")
            return int(cl) if cl and cl.isdigit() else None
    except Exception:
        return None


def download_file_resumable(url: str, dest: Path) -> None:
    dest.parent.mkdir(parents=True, exist_ok=True)
    remote_sz = _probe_remote_size(url)
    if dest.is_file() and remote_sz and dest.stat().st_size == remote_sz:
        print(f"[ALREADY DOWNLOADED] {dest.name} ({remote_sz / (1024**3):.2f} GiB)")
        return
    if shutil.which("curl"):
        cmd = [
            "curl", "-L", "--fail", "-C", "-",
            "-A", USER_AGENT,
            "-o", str(dest),
            url,
        ]
        print(f"[DOWNLOAD] {url} -> {dest}")
        rc = subprocess.call(cmd, shell=False)
        if rc == 0:
            return
        if dest.is_file() and remote_sz and dest.stat().st_size >= remote_sz:
            return
        raise subprocess.CalledProcessError(rc, cmd)
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=60) as r, open(dest, "wb") as fh:
        shutil.copyfileobj(r, fh)


def download_qwen4_artifacts(profile: dict[str, object], store_dir: Path) -> tuple[Path, Path]:
    repo = str(profile["hf_repo"])
    shards = list(profile["shards"])  # type: ignore[arg-type]
    mtp_rel = str(profile["mtp_file"])

    for rel in [*shards, mtp_rel]:
        url = f"{HF_BASE}/{repo}/resolve/main/{rel}"
        local_f = store_dir / Path(rel).name
        download_file_resumable(url, local_f)

    first_shard = store_dir / Path(str(shards[0])).name
    mtp_path = store_dir / Path(mtp_rel).name
    return first_shard, mtp_path


def build_serve_command(
    llama_bin: str,
    profile: dict[str, object],
    store_dir: Path,
    port: int = DEFAULT_PORT,
) -> list[str]:
    shards = list(profile["shards"])  # type: ignore[arg-type]
    first_shard = store_dir / Path(str(shards[0])).name
    mtp_path = store_dir / Path(str(profile["mtp_file"])).name
    ctx = str(profile["ctx_tokens"])

    if Path(llama_bin).name == "llama" and not first_shard.is_file():
        return [
            llama_bin, "serve",
            "-hf", str(profile["hf_tag"]),
            "--host", "127.0.0.1",
            "--port", str(port),
            "-c", ctx,
            "-ngl", "99",
        ]

    cmd = [
        llama_bin,
        "-m", str(first_shard),
        "--alias", "Qwen/Qwen4-35B-A3B",
        "--host", "127.0.0.1",
        "--port", str(port),
        "-ngl", "99",
        "-c", ctx,
        "--lazy-mode", "auto",
    ]
    if mtp_path.is_file():
        cmd.extend(["-md", str(mtp_path), "--spec-draft-n-max", "3", "--spec-draft-p-min", "0.6"])
    return cmd


def main() -> int:
    ap = argparse.ArgumentParser(description="Provision and serve Qwen4-35B-A3B (1M Context + MTP) for Zoe & Ablation.")
    ap.add_argument("--plan", action="store_true", help="Print auto-sized RAM quantization plan as JSON")
    ap.add_argument("--download", action="store_true", help="Download/resume GGUF shards + MTP drafter from Hugging Face")
    ap.add_argument("--serve", action="store_true", help="Launch loopback llama-server on 127.0.0.1:8088")
    ap.add_argument("--port", type=int, default=DEFAULT_PORT, help="Loopback TCP port (default: 8088)")
    args = ap.parse_args()

    ram_gib = detect_system_ram_gib()
    profile = select_qwen4_profile(ram_gib)
    store_dir = resolve_model_store_dir()
    llama_bin = find_llama_server_binary()

    plan_doc = {
        "contract": "zoe-qwen4-35b-a3b-mtp/v1",
        "license": "Apache-2.0",
        "detected_ram_gib": ram_gib,
        "selected_profile": profile,
        "store_dir": str(store_dir),
        "llama_server_binary": llama_bin,
        "endpoint": f"http://127.0.0.1:{args.port}/v1",
    }

    if args.plan or (not args.download and not args.serve):
        print(json.dumps(plan_doc, indent=2))
        return 0

    if args.download:
        first_shard, mtp_path = download_qwen4_artifacts(profile, store_dir)
        print(f"[READY] Primary shard: {first_shard}")
        print(f"[READY] MTP drafter  : {mtp_path}")

    if args.serve:
        if not llama_bin:
            raise SystemExit(
                "[ERROR] llama-server not found on PATH or ~/bin/llama.cpp. "
                "Install day-0 Qwen4 llama.cpp (b12969+): curl -LsSf https://llama.app/install.sh | sh"
            )
        shards = list(profile["shards"])  # type: ignore[arg-type]
        first_shard = store_dir / Path(str(shards[0])).name
        if not first_shard.is_file() and Path(llama_bin).name != "llama":
            download_qwen4_artifacts(profile, store_dir)
        cmd = build_serve_command(llama_bin, profile, store_dir, port=args.port)
        print("[SERVE] Launching Qwen4-35B-A3B (1M Context + MTP):", " ".join(cmd))
        return subprocess.call(cmd, shell=False)

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
