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
    assert ("mtp-Qwen4-35B-A3B" in prof["mtp_file"] or "dflash-Qwen4-35B-A3B" in prof["mtp_file"])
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
    (tmp_path / "dflash-Qwen4-35B-A3B-Q4_K_M.gguf").write_bytes(b"gguf")
    (tmp_path / "mtp-Qwen4-35B-A3B-Q4_K.gguf").write_bytes(b"gguf")
    ladder = mod.build_serve_command_ladder("/usr/bin/llama-server", prof, tmp_path, port=8088)
    assert len(ladder) == 3
    _t1_name, t1_cmd = ladder[0]
    assert "99" not in t1_cmd
    assert "--no-warmup" in t1_cmd and "--lazy-mode" in t1_cmd and ("--spec-type" in t1_cmd or "-md" in t1_cmd)
    unit_txt = mod.build_systemd_unit_text("/usr/bin/llama-server", prof, tmp_path, port=8088)
    assert "Slice=background.slice" in unit_txt and "MemoryHigh=" not in unit_txt and "OOMScoreAdjust=" in unit_txt


def test_zoe_desktop_partition_status_and_evaluate_api(tmp_path: Path, monkeypatch) -> None:
    """Verify Zoe Desktop /api/zoe/partition/status, /evaluate, and #paneAblation UI elements."""
    import zoe_desktop as zd

    monkeypatch.setenv("ZOE_STATE_DIR", str(tmp_path))
    code_st, st_doc = zd.handle_partition_status(repo_root=REPO_ROOT)
    assert code_st == 200
    assert st_doc["contract"] == "zoe-ablation-partition-ui/v1"
    assert "agy" in st_doc["supported_targets"]
    assert st_doc["benchmark"]["tokens"]["overall_token_savings_percent"] == 91.26

    code_ev, ev_doc = zd.handle_partition_evaluate(
        {
            "mode": "zoe-partition",
            "escalate_to": "handoff",
            "probe_local": False,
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


def test_zoe_model_router_8088_health_and_auto_local(monkeypatch) -> None:
    """When :8088 Qwen4-35B-A3B is online, catalog marks qwen4-35b-a3b ready and auto_local routes to it."""
    fake_probes = {
        "qwen4_8088": {"available": True, "probed": True, "models": ["Qwen/Qwen4-35B-A3B"], "endpoint": "http://127.0.0.1:8088/v1/models", "reason": None},
        "loopback_8080": {"available": False, "probed": True, "models": [], "endpoint": "http://127.0.0.1:8080", "reason": "offline"},
        "ollama_11434": {"available": False, "probed": True, "models": [], "endpoint": "http://127.0.0.1:11434", "reason": "offline"},
        "medgemma_loopback": {"available": False, "probed": False, "models": [], "endpoint": "", "reason": "not_configured"},
        "ergo_loopback": {"available": False, "probed": False, "models": [], "endpoint": "", "reason": "not_configured"},
    }
    monkeypatch.setattr(zmr, "_probe_loopback_services", lambda env_map, probe_loopback=False: fake_probes)
    spec = {m.id: m for m in zmr.MODEL_CATALOG}["qwen4-35b-a3b"]
    health = zmr._evaluate_spec_health(spec, env_map={}, hub_dir=Path("/nonexistent"), loopback_probes=fake_probes)
    assert health["available"] is True
    assert health["status"] == "ready_loopback"

    def _fake_transport(url, _headers, body):
        assert "8088" in url
        assert body.get("top_logprobs") == 16
        return {
            "choices": [
                {
                    "message": {"content": "Qwen4 1M MTP live response"},
                    "logprobs": {"content": [{"token": "Qwen4", "logprob": -0.08, "top_logprobs": [{"token": "Qwen4", "logprob": -0.08}, {"token": "Local", "logprob": -2.6}]}]},
                }
            ]
        }

    res = zmr.invoke_model_adapter("auto_local", [{"role": "user", "content": "Hello Zoe"}], probe_loopback=True, transport=_fake_transport)
    assert res.ok is True
    assert res.resolved_model_id == "qwen4-35b-a3b"
    assert "Qwen4 1M MTP live response" in res.reply
