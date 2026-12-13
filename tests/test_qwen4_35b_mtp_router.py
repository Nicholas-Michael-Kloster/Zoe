"""Verification tests for Qwen4-35B-A3B (1M context + MTP speculative decoding) in Zoe."""
from __future__ import annotations

import json
from pathlib import Path
import subprocess
import sys

REPO_ROOT = Path(__file__).resolve().parents[1]
DESKTOP_DIR = REPO_ROOT / "desktop"
if str(DESKTOP_DIR) not in sys.path:
    sys.path.insert(0, str(DESKTOP_DIR))

import zoe_model_router as zmr  # noqa: E402


def test_qwen4_35b_a3b_registered_in_zoe_catalog() -> None:
    """Qwen4-35B-A3B is registered as a free local 1M-context model on port 8088."""
    by_id = {m.id: m for m in zmr.MODEL_CATALOG}
    assert "qwen4-35b-a3b" in by_id
    spec = by_id["qwen4-35b-a3b"]
    assert spec.context_tokens == 1_048_576
    assert spec.cost_tier == "free_local"
    assert spec.requires_cloud_escalation is False
    assert zmr.DEFAULT_QWEN4_8088_URL == "http://127.0.0.1:8088"
    for alias in ("qwen4", "qwen4-35b", "qwen/qwen4-35b-a3b"):
        assert zmr._MODEL_ALIASES.get(alias) == "qwen4-35b-a3b"


def test_provision_qwen4_35b_mtp_plan_json() -> None:
    """Provisioner emits a valid RAM-matched Unsloth GGUF + MTP speculative decoding plan."""
    script = REPO_ROOT / "scripts" / "provision_qwen4_35b_mtp.py"
    assert script.is_file()
    proc = subprocess.run(
        [sys.executable, str(script), "--plan"],
        capture_output=True,
        text=True,
        check=True,
    )
    plan = json.loads(proc.stdout)
    assert plan["contract"] == "zoe-qwen4-35b-a3b-mtp/v1"
    assert plan["license"] == "Apache-2.0"
    assert plan["endpoint"] == "http://127.0.0.1:8088/v1"
    prof = plan["selected_profile"]
    assert prof["max_native_ctx"] == 1_048_576
    assert "mtp-Qwen4-35B-A3B" in prof["mtp_file"]
    assert len(prof["shards"]) == 2


def test_serve_command_ladder_avoids_hardcoded_ngl_99(tmp_path: Path) -> None:
    """Tier 1 omits -ngl 99 so llama.cpp common_fit_params auto-fits Vulkan memory, and Tier 2 falls back to -ngl 0."""
    import importlib.util
    spec = importlib.util.spec_from_file_location("prov_qwen4", REPO_ROOT / "scripts" / "provision_qwen4_35b_mtp.py")
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)

    prof = mod.select_qwen4_profile(31.2)
    (tmp_path / "Qwen4-35B-A3B-UD-Q3_K_XL-00001-of-00002.gguf").write_bytes(b"gguf")
    (tmp_path / "mtp-Qwen4-35B-A3B-Q4_K.gguf").write_bytes(b"gguf")
    ladder = mod.build_serve_command_ladder("/usr/bin/llama-server", prof, tmp_path, port=8088)
    assert len(ladder) == 3
    t1_name, t1_cmd = ladder[0]
    t2_name, t2_cmd = ladder[1]
    assert "-ngl" not in t1_cmd
    assert "--lazy-mode" in t1_cmd and "-md" in t1_cmd
    assert "-ngl" in t2_cmd and t2_cmd[t2_cmd.index("-ngl") + 1] == "0"


def test_zoe_desktop_partition_status_and_evaluate_api() -> None:
    """Verify Zoe Desktop /api/zoe/partition/status, /evaluate, and #paneAblation UI elements."""
    import zoe_desktop as zd

    code_st, st_doc = zd.handle_partition_status(repo_root=REPO_ROOT)
    assert code_st == 200
    assert st_doc["contract"] == "zoe-ablation-partition-ui/v1"
    assert "agy" in st_doc["supported_targets"]
    assert st_doc["benchmark"]["tokens"]["overall_token_savings_percent"] == 91.26

    code_ev, ev_doc = zd.handle_partition_evaluate(
        {
            "mode": "zoe-partition",
            "escalate_to": "handoff",
            "prompt": "Two possibilities on indirect vtable dispatch: unknown_sink",
            "context": {"func_addr": "0x401120", "imports": ["recv", "strcpy", "system"]},
        },
        repo_root=REPO_ROOT,
    )
    assert code_ev == 200
    assert ev_doc["decision"]["a_tau"] >= 2

    html = (REPO_ROOT / "desktop" / "desktop_home.html").read_text(encoding="utf-8")
    for eid in ("partitionModeSelect", "partitionTargetSelect", "partitionSavedVal", "partitionEvalBtn"):
        assert eid in html
