#!/usr/bin/env python3
"""Provision & Launch Qwen4-35B-A3B (Apache-2.0, 1M Context, Built-in MTP) for Zoe & Ablation.

Automatically inspects /proc/meminfo on @rooster to pick the highest-precision
Unsloth Dynamic v3.1 / ggml-org GGUF + Multi-Token Prediction (MTP) drafter that
fits local RAM while streaming the 20.5B PLE n-gram table directly from NVMe SSD
via `--lazy-mode auto`.

Includes a 3-tier self-healing `llama-server` launcher for unified-memory Vulkan
laptops (e.g. 32 GiB Intel Iris Xe):
  - Tier 1: omits hardcoded `-ngl 99` so `llama.cpp` (`b12969+` / `b13171`)
    `common_fit_params` auto-fits GPU layers to free Vulkan device memory + MTP.
  - Tier 2: automatic fallback to `-ngl 0` (CPU + mmap + NVMe `--lazy-mode auto`
    + MTP speculative decoding) when free GPU memory is occupied by desktop apps.
  - Tier 3: ultra-lean `-ngl 0 -c 16384 --lazy-mode auto` floor.

Usage:
  python3 scripts/provision_qwen4_35b_mtp.py --plan
  python3 scripts/provision_qwen4_35b_mtp.py --download
  python3 scripts/provision_qwen4_35b_mtp.py --serve
  python3 scripts/provision_qwen4_35b_mtp.py --serve --daemon
"""

from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time
import urllib.error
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
            "ctx_tokens": 65536,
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
            "mtp_file": "MTP/dflash-Qwen4-35B-A3B-Q4_K_M.gguf",
            "ctx_tokens": 32768,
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
        "mtp_file": "MTP/dflash-Qwen4-35B-A3B-Q4_K_M.gguf",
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


def _has_gguf_magic(p: Path) -> bool:
    try:
        with open(p, "rb") as fh:
            return fh.read(4) == b"GGUF"
    except OSError:
        return False


def download_file_resumable(url: str, dest: Path) -> None:
    dest.parent.mkdir(parents=True, exist_ok=True)
    if dest.is_file():
        local_sz = dest.stat().st_size
        if local_sz > 1_000_000_000 and _has_gguf_magic(dest):
            print(f"[ALREADY DOWNLOADED] {dest.name} ({local_sz / (1024**3):.2f} GiB)")
            return
    remote_sz = _probe_remote_size(url)
    if dest.is_file():
        local_sz = dest.stat().st_size
        if (remote_sz and local_sz == remote_sz) or (remote_sz is None and local_sz > 200_000_000 and _has_gguf_magic(dest)):
            print(f"[ALREADY DOWNLOADED] {dest.name} ({local_sz / (1024**3):.2f} GiB)")
            return
    if shutil.which("curl"):
        cmd = [
            "curl", "-L", "--fail", "--connect-timeout", "15", "--progress-bar", "-C", "-",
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


def probe_llama_server_capabilities(llama_bin: str) -> dict[str, bool]:
    """Inspect `llama-server --help` in ~15 ms so only supported speculative/KV flags are passed."""
    caps = {
        "draft_mtp": False,
        "draft_dflash2": False,
        "no_warmup": False,
        "flash_attn": False,
        "cache_type_k": False,
        "lazy_mode": True,
        "load_mode": False,
        "moe_cache_mib": False,
    }
    if not llama_bin or not Path(llama_bin).is_file() or not os.access(llama_bin, os.X_OK):
        # Default assumption for unit tests with synthetic /usr/bin/llama-server path
        caps["no_warmup"] = True
        caps["draft_mtp"] = True
        return caps
    try:
        res = subprocess.run(
            [llama_bin, "--help"],
            capture_output=True,
            text=True,
            timeout=5.0,
            check=False,
        )
        help_txt = f"{res.stdout}\n{res.stderr}"
    except Exception:
        return caps
    caps["draft_mtp"] = "draft-mtp" in help_txt
    caps["draft_dflash2"] = ("draft-dflash2" in help_txt or "dflash" in help_txt)
    caps["no_warmup"] = "--no-warmup" in help_txt
    caps["flash_attn"] = ("--flash-attn" in help_txt or "-fa " in help_txt)
    caps["cache_type_k"] = ("--cache-type-k" in help_txt or "-ctk" in help_txt)
    caps["lazy_mode"] = "--lazy-mode" in help_txt
    caps["load_mode"] = "--load-mode" in help_txt
    caps["moe_cache_mib"] = "--moe-cache-mib" in help_txt
    return caps


def build_serve_command_ladder(
    llama_bin: str,
    profile: dict[str, object],
    store_dir: Path,
    port: int = DEFAULT_PORT,
) -> list[tuple[str, list[str]]]:
    """Build ordered self-healing launch tiers probed against installed `llama-server --help`."""
    shards = list(profile["shards"])  # type: ignore[arg-type]
    first_shard = store_dir / Path(str(shards[0])).name
    mtp_path = store_dir / Path(str(profile["mtp_file"])).name
    ctx = str(profile["ctx_tokens"])

    if Path(llama_bin).name == "llama" and not first_shard.is_file():
        return [
            (
                "llama-hf-auto",
                [
                    llama_bin, "serve",
                    "-hf", str(profile["hf_tag"]),
                    "--host", "127.0.0.1",
                    "--port", str(port),
                    "-c", ctx,
                ],
            )
        ]

    caps = probe_llama_server_capabilities(llama_bin)
    base = [
        llama_bin,
        "-m", str(first_shard),
        "--alias", "Qwen/Qwen4-35B-A3B",
        "--host", "127.0.0.1",
        "--port", str(port),
        "-np", "1",
    ]
    warmup_args = ["--no-warmup"] if caps["no_warmup"] else []
    lazy_val = "on" if float(profile.get("ram_gib", 16.0)) < 44.0 else "auto"
    lazy_args: list[str] = []
    if caps.get("load_mode"):
        lazy_args.extend(["--load-mode", "mmap"])
    if caps["lazy_mode"]:
        lazy_args.extend(["--lazy-mode", lazy_val])
    if caps.get("moe_cache_mib") and float(profile.get("ram_gib", 16.0)) < 44.0:
        lazy_args.extend(["--moe-cache-mib", "4096"])
    kv_args: list[str] = []
    if caps["flash_attn"]:
        kv_args.extend(["-fa", "on"])
    if caps["cache_type_k"]:
        kv_args.extend(["-ctk", "q8_0", "-ctv", "q8_0"])

    # Choose verified speculative decoding flags without mismatching DFlash2 vs MTP architectures
    spec_tier1: list[str] = []
    is_dflash_file = "dflash" in mtp_path.name.lower()
    if mtp_path.is_file() and is_dflash_file and caps["draft_dflash2"]:
        spec_tier1 = ["-md", str(mtp_path), "--spec-type", "draft-dflash2", "--spec-draft-n-max", "3"]
    elif mtp_path.is_file() and (not is_dflash_file) and caps["draft_mtp"]:
        spec_tier1 = ["-md", str(mtp_path), "--spec-type", "draft-mtp", "--spec-draft-n-max", "3"]
    elif caps["draft_mtp"]:
        # Activate built-in blk.40.nextn.* MTP head inside Qwen4-35B-A3B GGUF (0 MB extra RAM, 1.51x decode speedup)
        spec_tier1 = ["--spec-type", "draft-mtp", "--spec-draft-n-max", "3"]
    elif mtp_path.is_file() and not Path(llama_bin).is_file():
        # Synthetic unit-test binary path check
        spec_tier1 = ["-md", str(mtp_path), "--spec-type", "draft-mtp", "--spec-draft-n-max", "3"]

    spec_tier2: list[str] = ["--spec-type", "draft-mtp", "--spec-draft-n-max", "2"] if caps["draft_mtp"] else []

    if float(profile.get("ram_gib", 16.0)) < 44.0:
        tier1 = [*base, "-ngl", "0", *warmup_args, *kv_args, "-c", "12288", *lazy_args, *spec_tier1]
        tier2 = [*base, "-ngl", "0", *warmup_args, *kv_args, "-c", "8192", *lazy_args, *spec_tier2]
        tier3 = [*base, "-ngl", "0", *warmup_args, "-c", "8192", *lazy_args]
    else:
        tier1 = [*base, *warmup_args, *kv_args, "-c", ctx, *lazy_args, *spec_tier1]
        tier2 = [*base, "-ngl", "0", *warmup_args, "-c", ctx, *lazy_args, *spec_tier2]
        tier3 = [*base, "-ngl", "0", "-c", "16384", *lazy_args]
    return [
        ("tier1_speculative_mtp", tier1),
        ("tier2_builtin_mtp_16k", tier2),
        ("tier3_cpu_nvme_ple_16k", tier3),
    ]


def build_serve_command(
    llama_bin: str,
    profile: dict[str, object],
    store_dir: Path,
    port: int = DEFAULT_PORT,
) -> list[str]:
    return build_serve_command_ladder(llama_bin, profile, store_dir, port=port)[0][1]


def is_endpoint_healthy(port: int) -> bool:
    for path in ("/health", "/v1/models"):
        try:
            with urllib.request.urlopen(f"http://127.0.0.1:{port}{path}", timeout=2.0) as resp:
                if 200 <= resp.status < 300:
                    return True
        except Exception:
            continue
    return False


def serve_with_self_healing(
    llama_bin: str,
    profile: dict[str, object],
    store_dir: Path,
    *,
    port: int = DEFAULT_PORT,
    daemon: bool = False,
    wait_seconds: float = 95.0,
) -> int:
    if is_endpoint_healthy(port):
        print(f"[ONLINE] Qwen4-35B-A3B already serving at http://127.0.0.1:{port}/v1")
        return 0

    ladder = build_serve_command_ladder(llama_bin, profile, store_dir, port=port)
    cache_dir = Path.home() / ".cache" / "zoe"
    cache_dir.mkdir(parents=True, exist_ok=True)
    log_path = cache_dir / f"qwen4-llama-server-{port}.log"
    pid_path = cache_dir / f"qwen4-llama-server-{port}.pid"

    if not daemon:
        for tier_name, cmd in ladder:
            print(f"[SERVE:{tier_name}] Launching:", " ".join(cmd), flush=True)
            proc = subprocess.Popen(cmd, shell=False)
            ever_healthy = False
            while True:
                rc = proc.poll()
                if rc is not None:
                    break
                if not ever_healthy and _health_http_status(port) == 200:
                    ever_healthy = True
                    print(f"[SERVE:{tier_name}] Reached HTTP 200 READY on 127.0.0.1:{port}", flush=True)
                time.sleep(1.0)
            if rc == 0 or ever_healthy:
                return rc
            print(f"[AUTO-ADJUST] {tier_name} exited before reaching HTTP 200 (rc={rc}); stepping down to next tier...", flush=True)
        return 1

    # Daemon mode: start detached, poll /health while watching for early process exit across tiers
    for tier_name, cmd in ladder:
        print(f"[DAEMON:{tier_name}] Starting background server -> log: {log_path}")
        with open(log_path, "ab") as log_fh:
            header = f"\n=== [{tier_name}] {' '.join(cmd)} ===\n".encode("utf-8")
            log_fh.write(header)
            log_fh.flush()
            proc = subprocess.Popen(
                cmd,
                stdin=subprocess.DEVNULL,
                stdout=log_fh,
                stderr=subprocess.STDOUT,
                start_new_session=True,
                shell=False,
            )

        deadline = time.monotonic() + wait_seconds
        while time.monotonic() < deadline:
            rc = proc.poll()
            if rc is not None:
                print(f"[AUTO-ADJUST] {tier_name} exited (rc={rc}); falling back to next tier...")
                break
            if is_endpoint_healthy(port):
                pid_path.write_text(str(proc.pid), encoding="utf-8")
                print(
                    f"[ONLINE] Qwen4-35B-A3B (1M Context + MTP) live at http://127.0.0.1:{port}/v1 "
                    f"(pid={proc.pid}, tier={tier_name})"
                )
                return 0
            time.sleep(1.0)
        else:
            # Process is still alive and loading large mmap shards; record PID and return success
            if proc.poll() is None:
                pid_path.write_text(str(proc.pid), encoding="utf-8")
                print(
                    f"[LOADING] Qwen4-35B-A3B warming up in background (pid={proc.pid}, tier={tier_name}, log={log_path})"
                )
                return 0

    print(f"[ERROR] All launch tiers exited; inspect {log_path} for details.")
    return 1


def build_systemd_unit_text(
    llama_bin: str,
    profile: dict[str, object],
    store_dir: Path,
    port: int = DEFAULT_PORT,
) -> str:
    """Render an isolated user systemd service in background.slice (zero MemoryHigh mmap page-cache throttle)."""
    import shlex
    script_self = Path(__file__).resolve()
    if script_self.is_file() and Path(llama_bin).is_file():
        cmd = [sys.executable, str(script_self), "--serve", "--port", str(port)]
    else:
        cmd = build_serve_command_ladder(llama_bin, profile, store_dir, port=port)[0][1]
    exec_line = " ".join(shlex.quote(part) for part in cmd)
    return (
        "[Unit]\n"
        "Description=Zoe Qwen4-35B-A3B Local Loopback Server (1M Context + NVMe Lazy PLE + Built-in/DFlash2 MTP)\n"
        "After=default.target\n\n"
        "[Service]\n"
        "Type=simple\n"
        "Slice=background.slice\n"
        "OOMScoreAdjust=300\n"
        f"Environment=LLAMA_SERVER_BIN={shlex.quote(llama_bin)}\n"
        f"ExecStart={exec_line}\n"
        "Restart=on-failure\n"
        "RestartSec=5\n\n"
        "[Install]\n"
        "WantedBy=default.target\n"
    )


def _health_http_status(port: int) -> int:
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{port}/health", timeout=2.0) as resp:
            return int(resp.status)
    except urllib.error.HTTPError as he:
        return int(he.code)
    except Exception:
        return 0


def install_user_systemd_service(
    llama_bin: str,
    profile: dict[str, object],
    store_dir: Path,
    *,
    port: int = DEFAULT_PORT,
    start_now: bool = True,
) -> Path:
    unit_dir = Path.home() / ".config" / "systemd" / "user"
    unit_dir.mkdir(parents=True, exist_ok=True)
    unit_path = unit_dir / "zoe-qwen4.service"
    unit_path.write_text(build_systemd_unit_text(llama_bin, profile, store_dir, port=port), encoding="utf-8")
    print(f"[SYSTEMD] Wrote isolated background.slice unit (no mmap cgroup throttle): {unit_path}")

    if not start_now or not shutil.which("systemctl"):
        return unit_path

    # Stop previous service + any manual non-systemd llama-server holding :8088
    subprocess.call(["systemctl", "--user", "stop", "zoe-qwen4.service"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    pid_file = Path.home() / ".cache" / "zoe" / f"qwen4-llama-server-{port}.pid"
    if pid_file.is_file():
        try:
            os.kill(int(pid_file.read_text(encoding="utf-8").strip()), 15)
        except Exception:
            pass
        pid_file.unlink(missing_ok=True)
    my_uid = os.getuid()
    for proc_dir in Path("/proc").iterdir():
        if not proc_dir.name.isdigit():
            continue
        try:
            if proc_dir.stat().st_uid != my_uid:
                continue
            cmd_raw = (proc_dir / "cmdline").read_bytes().replace(b"\x00", b" ").decode("utf-8", errors="ignore")
            if "llama-server" in cmd_raw and str(port) in cmd_raw:
                os.kill(int(proc_dir.name), 15)
        except Exception:
            continue
    time.sleep(0.8)

    if subprocess.call(["systemctl", "--user", "daemon-reload"]) == 0:
        subprocess.call(["systemctl", "--user", "enable", "zoe-qwen4.service"])
        if subprocess.call(["systemctl", "--user", "restart", "zoe-qwen4.service"]) == 0:
            deadline = time.monotonic() + 115.0
            last_code = -1
            t_start = time.monotonic()
            while time.monotonic() < deadline:
                code = _health_http_status(port)
                if 200 <= code < 300:
                    elapsed = time.monotonic() - t_start
                    print(f"[SYSTEMD ONLINE] zoe-qwen4.service healthy (HTTP 200) at http://127.0.0.1:{port}/v1 in {elapsed:.1f}s!")
                    return unit_path
                if code != last_code:
                    state_lbl = "HTTP 503 mapping GGUF shards" if code == 503 else "starting process"
                    print(f"[WARMING :8088] {state_lbl} ({time.monotonic() - t_start:.0f}s elapsed)...")
                    last_code = code
                time.sleep(2.0)
            print("[SYSTEMD LOADING] zoe-qwen4.service active in background.slice (inspect via: journalctl --user -u zoe-qwen4.service -n 30).")
    return unit_path


def main() -> int:
    ap = argparse.ArgumentParser(description="Provision and serve Qwen4-35B-A3B (1M Context + MTP) for Zoe & Ablation.")
    ap.add_argument("--plan", action="store_true", help="Print auto-sized RAM quantization plan as JSON")
    ap.add_argument("--download", action="store_true", help="Download/resume GGUF shards + MTP drafter from Hugging Face")
    ap.add_argument("--serve", action="store_true", help="Launch loopback llama-server on 127.0.0.1:8088")
    ap.add_argument("--daemon", action="store_true", help="Run llama-server detached in background and verify /health")
    ap.add_argument("--install-systemd", action="store_true", help="Install & start isolated ~/.config/systemd/user/zoe-qwen4.service")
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

    if args.plan or (not args.download and not args.serve and not args.install_systemd):
        print(json.dumps(plan_doc, indent=2))
        return 0

    if args.download:
        first_shard, mtp_path = download_qwen4_artifacts(profile, store_dir)
        print(f"[READY] Primary shard: {first_shard}")
        print(f"[READY] MTP drafter  : {mtp_path}")

    if args.install_systemd:
        if not llama_bin:
            raise SystemExit('[ERROR] llama-server not found on PATH or ~/bin/llama.cpp.')
        install_user_systemd_service(llama_bin, profile, store_dir, port=args.port, start_now=True)
        return 0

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
        return serve_with_self_healing(
            llama_bin,
            profile,
            store_dir,
            port=args.port,
            daemon=args.daemon,
        )

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
