"""Black-box acceptance & regression tests for Zoe Cycle 30: pthread AVX-512F, d=1536, live hooks, Track B & B58-B60."""
from __future__ import annotations

import ctypes
import importlib.util
import io
import json
import subprocess
import sys
import threading
import urllib.request
from http.server import BaseHTTPRequestHandler, HTTPServer, ThreadingHTTPServer
from pathlib import Path
from typing import Any

import pytest
import torch
import torch.nn as nn

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from zoe_cli.bio_helix_multilayer import (
    CONSTITUTIONAL as ML_CONST,
    MultiLayerWaddingtonBioHelixStack,
    _crc32c_bytes,
    export_multilayer_bio_helix_pack,
)

CACHE_DIR = Path.home() / ".cache" / "zoe_edge"
AVX_BIN = CACHE_DIR / "zoe_bio_helix_deep"
SCA_BIN = CACHE_DIR / "zoe_bio_helix_deep_scalar"
LIB_SO = CACHE_DIR / "libzoe_bio_helix_deep.so"
BENCH_DIR = Path("/home/cowboy/research/Operational-Metacognition-Research/benchmarks")


def _assert_constitutional(obj: dict[str, Any]) -> None:
    expected = {
        "advisory_only": True,
        "clinical_action_authorized": False,
        "cure_claim": False,
        "wet_lab_validation_required": True,
        "sentience_claimed": False,
        "zoe_clone_claimed": False,
        "l5_agi_qualified": False,
    }
    for k, v in expected.items():
        assert obj.get(k) is v, f"Constitutional invariant {k} expected {v!r}, got {obj.get(k)!r}"


def _build_synthetic_pack(
    tmp_path: Path,
    *,
    d_model: int = 64,
    num_layers: int = 4,
    num_helpers: int = 4,
    n_samples: int = 16,
    init_scale: float = 0.22,
    seed: int = 30,
    filename: str = "synth.zbh29",
) -> tuple[MultiLayerWaddingtonBioHelixStack, torch.Tensor, list[torch.Tensor], torch.Tensor, torch.Tensor, dict[str, Any]]:
    torch.manual_seed(seed)
    stack = MultiLayerWaddingtonBioHelixStack(
        d_model,
        num_layers=num_layers,
        num_helpers=num_helpers,
        exon_dropout_p=0.25,
        init_scale=init_scale,
    )
    with torch.no_grad():
        if num_layers > 1:
            stack.tap_mix.data.copy_(torch.linspace(-0.25, 0.35, steps=num_layers - 1))
        for layer in stack.layers:
            layer.core.gamma.data.fill_(0.6)
    stack.eval()
    x = torch.randn(n_samples, d_model, dtype=torch.float32)
    taps = [torch.randn(n_samples, d_model, dtype=torch.float32) for _ in range(max(0, num_layers - 1))]
    with torch.no_grad():
        y_ref = stack(x, depth_taps=taps if taps else None)
        y_ko0 = stack(x, depth_taps=taps if taps else None, knockout_idx=0)
    pack_path = tmp_path / filename
    meta = export_multilayer_bio_helix_pack(
        stack,
        pack_path,
        sample_inputs=x,
        sample_taps=taps if taps else None,
        sample_outputs=y_ref,
        sample_ko0_outputs=y_ko0,
    )
    return stack, x, taps, y_ref, y_ko0, meta


# ---------------------------------------------------------------------------
# 1. C99 zoe_bio_helix_deep & scalar --threads 1 vs --threads 4 & FFI
# ---------------------------------------------------------------------------


def test_c99_deep_pthread_threads_1_vs_4_crc32c_and_tamper(tmp_path: Path) -> None:
    assert AVX_BIN.is_file(), f"Missing binary: {AVX_BIN}"
    assert SCA_BIN.is_file(), f"Missing binary: {SCA_BIN}"

    _, _, _, _, _, meta = _build_synthetic_pack(tmp_path, d_model=64, n_samples=16, filename="d64_mt.zbh29")
    pack_path = Path(meta["pack_path"])

    runs: dict[tuple[str, int], dict[str, Any]] = {}
    for label, bin_path in (("avx512", AVX_BIN), ("scalar", SCA_BIN)):
        for threads in (1, 4):
            proc = subprocess.run(
                [str(bin_path), "--pack", str(pack_path), "--iters", "40", "--threads", str(threads)],
                capture_output=True,
                text=True,
                timeout=30,
                check=False,
            )
            assert proc.returncode == 0, f"{label} t={threads} failed: {proc.stderr} {proc.stdout}"
            doc = json.loads(proc.stdout.strip())
            assert doc["ok"] is True
            assert doc["parity_ok"] is True
            assert doc["tamper_rejected_ok"] is True
            assert doc["b53_non_expansive_ok"] is True
            assert doc["max_abs_err"] < 1e-5
            assert doc["rel_l2_err"] < 1e-5
            assert doc["ko0_max_abs_err"] < 1e-5
            assert doc["max_layer_norm_ratio"] <= 1.0001
            assert doc["tokens_per_sec"] > 0.0
            assert doc.get("threads", threads) == threads
            runs[(label, threads)] = doc

    ref_crc = runs[("avx512", 1)]["output_crc32c"]
    ref_ko0 = runs[("avx512", 1)]["ko0_crc32c"]
    for key, doc in runs.items():
        assert doc["output_crc32c"] == ref_crc, f"output_crc32c mismatch at {key}: {doc['output_crc32c']} vs {ref_crc}"
        assert doc["ko0_crc32c"] == ref_ko0, f"ko0_crc32c mismatch at {key}: {doc['ko0_crc32c']} vs {ref_ko0}"

    # Explicit 1-byte tampered pack on disk must be rejected
    tampered = bytearray(pack_path.read_bytes())
    tampered[min(len(tampered) - 1, 100)] ^= 0x5A
    tampered_path = tmp_path / "tampered.zbh29"
    tampered_path.write_bytes(bytes(tampered))
    p_bad = subprocess.run(
        [str(AVX_BIN), "--pack", str(tampered_path), "--iters", "5", "--threads", "4"],
        capture_output=True,
        text=True,
        timeout=30,
        check=False,
    )
    assert p_bad.returncode != 0
    if p_bad.stdout.strip().startswith("{"):
        bad_doc = json.loads(p_bad.stdout.strip())
        assert bad_doc["ok"] is False


class _ZoeBhdEvalReport(ctypes.Structure):
    _fields_ = [
        ("max_abs_err", ctypes.c_double),
        ("rel_l2_err", ctypes.c_double),
        ("ko0_max_abs_err", ctypes.c_double),
        ("max_layer_norm_ratio", ctypes.c_double),
        ("ko0_max_layer_norm_ratio", ctypes.c_double),
        ("bench_elapsed_sec", ctypes.c_double),
        ("us_per_token", ctypes.c_double),
        ("tokens_per_sec", ctypes.c_double),
        ("physical_gflops", ctypes.c_double),
        ("total_tokens", ctypes.c_uint64),
        ("output_crc32c", ctypes.c_uint32),
        ("ko0_crc32c", ctypes.c_uint32),
        ("tamper_rejected_ok", ctypes.c_int),
        ("b53_non_expansive_ok", ctypes.c_int),
        ("parity_ok", ctypes.c_int),
        ("passed", ctypes.c_int),
        ("_abi_pad", ctypes.c_uint8 * 256),
    ]


class _ZoeBhdModelOpaque(ctypes.Structure):
    _fields_ = [
        ("d_model", ctypes.c_uint32),
        ("num_layers", ctypes.c_uint32),
        ("num_helpers", ctypes.c_uint32),
        ("num_stages", ctypes.c_uint32),
        ("radices", ctypes.c_uint32 * 8),
        ("n_samples", ctypes.c_uint32),
        ("has_taps", ctypes.c_uint32),
        ("payload_crc32c", ctypes.c_uint32),
        ("_abi_pad", ctypes.c_uint8 * 4096),
    ]


def test_c99_libzoe_bio_helix_deep_shared_ffi_batch_and_mt(tmp_path: Path) -> None:
    assert LIB_SO.is_file(), f"Missing shared library: {LIB_SO}"
    lib = ctypes.CDLL(str(LIB_SO))

    lib.zoe_bhd_crc32c.argtypes = [ctypes.c_uint32, ctypes.c_void_p, ctypes.c_size_t]
    lib.zoe_bhd_crc32c.restype = ctypes.c_uint32
    lib.zoe_bhd_isa_backend_name.argtypes = []
    lib.zoe_bhd_isa_backend_name.restype = ctypes.c_char_p
    lib.zoe_bhd_crc_backend_name.argtypes = []
    lib.zoe_bhd_crc_backend_name.restype = ctypes.c_char_p
    lib.zoe_bhd_load_pack_bytes.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_size_t]
    lib.zoe_bhd_load_pack_bytes.restype = ctypes.c_int
    lib.zoe_bhd_load_pack_file.argtypes = [ctypes.c_void_p, ctypes.c_char_p]
    lib.zoe_bhd_load_pack_file.restype = ctypes.c_int
    lib.zoe_bhd_free.argtypes = [ctypes.c_void_p]
    lib.zoe_bhd_free.restype = None
    lib.zoe_bhd_forward_batch.argtypes = [
        ctypes.c_void_p,
        ctypes.POINTER(ctypes.c_float),
        ctypes.POINTER(ctypes.POINTER(ctypes.c_float)),
        ctypes.c_uint32,
        ctypes.c_int,
        ctypes.c_uint32,
        ctypes.POINTER(ctypes.c_float),
        ctypes.POINTER(ctypes.c_double),
    ]
    lib.zoe_bhd_forward_batch.restype = ctypes.c_int
    lib.zoe_bhd_verify_and_bench_pack_mt.argtypes = [
        ctypes.c_char_p,
        ctypes.c_uint32,
        ctypes.c_uint32,
        ctypes.c_void_p,
        ctypes.POINTER(_ZoeBhdEvalReport),
    ]
    lib.zoe_bhd_verify_and_bench_pack_mt.restype = ctypes.c_int

    raw_sample = b"zoe-bio-helix-cycle30-crc32c-test"
    crc_c = lib.zoe_bhd_crc32c(0, raw_sample, len(raw_sample))
    assert crc_c == _crc32c_bytes(raw_sample)
    assert len(lib.zoe_bhd_isa_backend_name().decode("utf-8")) > 0
    assert len(lib.zoe_bhd_crc_backend_name().decode("utf-8")) > 0

    _, x, taps, y_ref, y_ko0, meta = _build_synthetic_pack(
        tmp_path, d_model=64, n_samples=16, filename="d64_ffi.zbh29"
    )
    pack_path = Path(meta["pack_path"])
    pack_bytes = pack_path.read_bytes()

    # 1-byte tamper rejection via zoe_bhd_load_pack_bytes == -6
    bad_bytes = bytearray(pack_bytes)
    bad_bytes[120] ^= 0x01
    bad_arr = (ctypes.c_uint8 * len(bad_bytes)).from_buffer(bad_bytes)
    m_bad = _ZoeBhdModelOpaque()
    assert lib.zoe_bhd_load_pack_bytes(ctypes.byref(m_bad), bad_arr, len(bad_bytes)) == -6

    # Load valid pack
    m = _ZoeBhdModelOpaque()
    rc_load = lib.zoe_bhd_load_pack_file(ctypes.byref(m), str(pack_path).encode("utf-8"))
    assert rc_load == 0
    assert m.d_model == 64 and m.num_layers == 4 and m.num_helpers == 4

    try:
        batch_size = int(x.shape[0])
        d_model = int(x.shape[1])
        x_flat = x.contiguous().view(-1).tolist()
        x_c = (ctypes.c_float * (batch_size * d_model))(*x_flat)

        tap_arrays = [
            (ctypes.c_float * (batch_size * d_model))(*t.contiguous().view(-1).tolist())
            for t in taps
        ]
        taps_ptrs = (ctypes.POINTER(ctypes.c_float) * len(tap_arrays))(
            *[ctypes.cast(arr, ctypes.POINTER(ctypes.c_float)) for arr in tap_arrays]
        )

        for threads in (1, 4):
            out_c = (ctypes.c_float * (batch_size * d_model))()
            max_nr = ctypes.c_double(0.0)
            rc_fwd = lib.zoe_bhd_forward_batch(
                ctypes.byref(m),
                x_c,
                taps_ptrs,
                batch_size,
                -1,
                threads,
                out_c,
                ctypes.byref(max_nr),
            )
            assert rc_fwd == 0
            assert max_nr.value <= 1.0001
            out_t = torch.tensor(list(out_c), dtype=torch.float32).view(batch_size, d_model)
            max_abs = float((out_t - y_ref).abs().max().item())
            rel_l2 = float((out_t - y_ref).norm().item() / y_ref.norm().clamp_min(1e-8).item())
            assert max_abs < 1e-5
            assert rel_l2 < 1e-5

            # Knockout=0 batch check
            out_ko_c = (ctypes.c_float * (batch_size * d_model))()
            ko_nr = ctypes.c_double(0.0)
            rc_ko = lib.zoe_bhd_forward_batch(
                ctypes.byref(m),
                x_c,
                taps_ptrs,
                batch_size,
                0,
                threads,
                out_ko_c,
                ctypes.byref(ko_nr),
            )
            assert rc_ko == 0
            assert ko_nr.value <= 1.0001
            out_ko_t = torch.tensor(list(out_ko_c), dtype=torch.float32).view(batch_size, d_model)
            assert float((out_ko_t - y_ko0).abs().max().item()) < 1e-5
    finally:
        lib.zoe_bhd_free(ctypes.byref(m))

    # zoe_bhd_verify_and_bench_pack_mt
    meta_out = _ZoeBhdModelOpaque()
    rep_1 = _ZoeBhdEvalReport()
    rep_4 = _ZoeBhdEvalReport()
    assert lib.zoe_bhd_verify_and_bench_pack_mt(str(pack_path).encode("utf-8"), 10, 1, ctypes.byref(meta_out), ctypes.byref(rep_1)) == 0
    assert lib.zoe_bhd_verify_and_bench_pack_mt(str(pack_path).encode("utf-8"), 10, 4, ctypes.byref(meta_out), ctypes.byref(rep_4)) == 0
    for rep in (rep_1, rep_4):
        assert rep.passed == 1
        assert rep.parity_ok == 1
        assert rep.tamper_rejected_ok == 1
        assert rep.b53_non_expansive_ok == 1
        assert rep.max_abs_err < 1e-5
        assert rep.rel_l2_err < 1e-5
        assert rep.tokens_per_sec > 0.0
    assert rep_1.output_crc32c == rep_4.output_crc32c
    assert rep_1.ko0_crc32c == rep_4.ko0_crc32c

    # Check BioHelixDeepFFI wrapper in zoe_cli.unified_helix
    import numpy as np
    from zoe_cli.unified_helix import BioHelixDeepFFI

    ffi = BioHelixDeepFFI()
    assert ffi.ready is True
    load_res = ffi.load_pack(pack_path)
    assert load_res["ok"] is True
    assert load_res["d_model"] == 64
    out_np, max_ratio = ffi.forward_batch(
        x.numpy(),
        taps=[t.numpy() for t in taps],
        knockout_idx=-1,
        threads=4,
    )
    assert max_ratio <= 1.0001
    out_ffi_t = torch.from_numpy(np.asarray(out_np, dtype=np.float32))
    assert float((out_ffi_t - y_ref).abs().max().item()) < 1e-5
    assert float((out_ffi_t - y_ref).norm().item() / y_ref.norm().clamp_min(1e-8).item()) < 1e-5
    ffi.close()


# ---------------------------------------------------------------------------
# 2. d=1536 (8,8,8,3) synthetic .zbh29 + pthread AVX-512F + optional 1.5B pack
# ---------------------------------------------------------------------------


def test_d1536_8_8_8_3_synthetic_and_optional_15b_pack(tmp_path: Path) -> None:
    assert AVX_BIN.is_file() and SCA_BIN.is_file()
    _, _, _, _, _, meta = _build_synthetic_pack(
        tmp_path,
        d_model=1536,
        num_layers=4,
        num_helpers=4,
        n_samples=8,
        init_scale=0.18,
        seed=1536,
        filename="synth_d1536_8883.zbh29",
    )
    assert meta["d_model"] == 1536
    assert meta["radices"] == [8, 8, 8, 3]
    pack_path = Path(meta["pack_path"])

    crcs: list[tuple[str, str]] = []
    for bin_path in (AVX_BIN, SCA_BIN):
        for threads in (1, 4):
            proc = subprocess.run(
                [str(bin_path), "--pack", str(pack_path), "--iters", "10", "--threads", str(threads)],
                capture_output=True,
                text=True,
                timeout=45,
                check=False,
            )
            assert proc.returncode == 0, proc.stderr
            doc = json.loads(proc.stdout.strip())
            assert doc["ok"] is True
            assert doc["d_model"] == 1536
            assert doc["num_stages"] == 4
            assert doc["max_abs_err"] < 1e-4
            assert doc["rel_l2_err"] < 1e-5
            assert doc["ko0_max_abs_err"] < 1e-4
            assert doc["max_layer_norm_ratio"] <= 1.0001
            assert doc["b53_non_expansive_ok"] is True
            assert doc["tamper_rejected_ok"] is True
            crcs.append((doc["output_crc32c"], doc["ko0_crc32c"]))
    assert len(set(crcs)) == 1, f"CRC mismatch across ISA/threads for d=1536: {crcs}"

    real_15b = CACHE_DIR / "cycle29_qwen15b_coder_l4_waddington.zbh29"
    if real_15b.is_file():
        real_crcs: list[tuple[str, str]] = []
        for bin_path in (AVX_BIN, SCA_BIN):
            for threads in (1, 4):
                p_real = subprocess.run(
                    [str(bin_path), "--pack", str(real_15b), "--iters", "5", "--threads", str(threads)],
                    capture_output=True,
                    text=True,
                    timeout=60,
                    check=False,
                )
                assert p_real.returncode == 0, p_real.stderr
                rdoc = json.loads(p_real.stdout.strip())
                assert rdoc["ok"] is True
                assert rdoc["d_model"] == 1536
                assert rdoc["max_abs_err"] < 1e-4
                assert rdoc["rel_l2_err"] < 1e-5
                assert rdoc["b53_non_expansive_ok"] is True
                assert rdoc["tamper_rejected_ok"] is True
                real_crcs.append((rdoc["output_crc32c"], rdoc["ko0_crc32c"]))
        assert len(set(real_crcs)) == 1


# ---------------------------------------------------------------------------
# 3. Cycle 30 adaptive gate + :8080 BioHelixRuntimeHookManager + :8770 routing
# ---------------------------------------------------------------------------


def test_cycle30_adaptive_bio_helix_gate_calm_vs_uncertain() -> None:
    from zoe_cli.unified_helix import evaluate_cycle30_adaptive_bio_helix_gate

    calm = evaluate_cycle30_adaptive_bio_helix_gate(a_tau=1, phi4=0.92, tau=0.05)
    assert calm["ok"] is True
    assert calm["action"] == "SLEEP_SKIP"
    assert calm["activate_zbh29_hook"] is False
    assert calm["drift_guarantee"] == "exact_zero_drift_0.0"
    assert len(calm["receipt_sha384"]) == 96
    _assert_constitutional(calm["constitutional"])

    uncertain = evaluate_cycle30_adaptive_bio_helix_gate(a_tau=3, phi4=0.58, tau=0.05)
    assert uncertain["ok"] is True
    assert uncertain["action"] == "ACTIVATE_ZBH29_HOOK"
    assert uncertain["activate_zbh29_hook"] is True
    assert uncertain["drift_guarantee"] == "b53_non_expansive_norm_le_1"
    assert len(uncertain["receipt_sha384"]) == 96
    _assert_constitutional(uncertain["constitutional"])

    low_sharp = evaluate_cycle30_adaptive_bio_helix_gate(a_tau=1, phi4=0.60, tau=0.05)
    assert low_sharp["action"] == "ACTIVATE_ZBH29_HOOK"
    assert low_sharp["activate_zbh29_hook"] is True


def _load_zoe_local_llm_server_module():
    srv_path = Path("/home/cowboy/zoe-voice/zoe_local_llm_server.py")
    assert srv_path.is_file(), f"Missing {srv_path}"
    spec = importlib.util.spec_from_file_location("zoe_local_llm_server_testmod", str(srv_path))
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class _TinyBlock(nn.Module):
    def __init__(self, d: int) -> None:
        super().__init__()
        self.proj = nn.Linear(d, d, bias=False)
        with torch.no_grad():
            self.proj.weight.copy_(torch.eye(d))

    def forward(self, x: torch.Tensor) -> tuple[torch.Tensor]:
        return (self.proj(x),)


class _TinyCausalModel(nn.Module):
    def __init__(self, d_model: int = 64, n_layers: int = 24, vocab_size: int = 32) -> None:
        super().__init__()
        _d, _nl, _vs = d_model, n_layers, vocab_size

        class _Cfg:
            hidden_size = _d
            num_hidden_layers = _nl
            vocab_size = _vs

        class _Inner(nn.Module):
            def __init__(self) -> None:
                super().__init__()
                self.layers = nn.ModuleList([_TinyBlock(_d) for _ in range(_nl)])
                self.norm = nn.LayerNorm(_d)

            def forward(self, x: torch.Tensor) -> torch.Tensor:
                h = x
                for layer in self.layers:
                    h = layer(h)[0]
                return self.norm(h)

        self.config = _Cfg()
        self.model = _Inner()
        self.lm_head = nn.Linear(_d, _vs, bias=False)

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        return self.lm_head(self.model(x))


def test_8080_bio_helix_runtime_hook_manager_and_http_endpoints(tmp_path: Path) -> None:
    srv = _load_zoe_local_llm_server_module()
    assert hasattr(srv, "BioHelixRuntimeHookManager")
    assert "Qwen/Qwen2.5-Coder-1.5B-Instruct" in srv.ALLOWLISTED_MODELS

    _, _, _, _, _, meta_64 = _build_synthetic_pack(
        tmp_path, d_model=64, num_layers=4, init_scale=0.25, filename="srv_d64.zbh29"
    )
    _, _, _, _, _, meta_128 = _build_synthetic_pack(
        tmp_path, d_model=128, num_layers=4, init_scale=0.25, filename="srv_d128.zbh29"
    )
    pack_64 = str(meta_64["pack_path"])
    pack_128 = str(meta_128["pack_path"])

    tiny_mdl = _TinyCausalModel(d_model=64, n_layers=24, vocab_size=32)
    tiny_mdl.eval()

    mgr = srv.BioHelixRuntimeHookManager()
    mgr.attach_to_model(tiny_mdl, auto_load_default=False)
    mgr.load_pack(pack_64, expected_d_model=64)

    # Test prefill (B=1, S=4, d=64) and KV-cache decode (B=1, S=1, d=64)
    x_prefill = torch.randn(1, 4, 64)
    x_decode = torch.randn(1, 1, 64)
    with torch.no_grad():
        base_prefill = tiny_mdl(x_prefill)
        base_decode = tiny_mdl(x_decode)

    # Calm adaptive FRTM (pre_a_tau=1, pre_m4=0.95) -> SLEEP_SKIP -> exact 0.0 drift
    mgr.configure(enabled=True, pack_path=pack_64, adaptive_frtm=True, active_d_model=64)
    mgr.begin_call(bio_helix=True, adaptive_frtm=True, pre_a_tau=1, pre_m4=0.95, active_d_model=64)
    with torch.no_grad():
        calm_decode = tiny_mdl(x_decode)
    calm_tel = mgr.end_call()
    assert calm_tel["adaptive_frtm_steps_active"] == 0
    assert float((calm_decode - base_decode).abs().max().item()) == 0.0

    # Active hook (adaptive_frtm=False or pre_a_tau=3) -> hook runs cleanly across prefill & decode
    mgr.configure(enabled=True, pack_path=pack_64, adaptive_frtm=False, active_d_model=64)
    mgr.begin_call(bio_helix=True, adaptive_frtm=False, active_d_model=64)
    try:
        with torch.no_grad():
            out_prefill = tiny_mdl(x_prefill)
            out_decode = tiny_mdl(x_decode)
        assert out_prefill.shape == base_prefill.shape
        assert out_decode.shape == base_decode.shape
        call_tel = mgr.end_call()
        assert call_tel["adaptive_frtm_steps_active"] == 2
        assert call_tel["b53_non_expansive_verified"] is True
        assert call_tel["max_layer_norm_ratio"] <= 1.0001
        st_mgr = mgr.status()
        assert st_mgr["enabled"] is True
        assert st_mgr["d_model"] == 64
        assert st_mgr["radices"] == [8, 8]
        assert st_mgr["b53_non_expansive_ok"] is True
        assert st_mgr["max_layer_norm_ratio"] <= 1.0001

        # Mismatched d_model pack must raise ValueError
        with pytest.raises(ValueError):
            mgr.configure(enabled=True, pack_path=pack_128, adaptive_frtm=False, active_d_model=64)
    finally:
        mgr.configure(enabled=False)

    # In-process HTTP test via make_handler with lightweight stub engine
    class _StubEngine:
        def __init__(self) -> None:
            self.model_id = "Qwen/Qwen2.5-0.5B-Instruct"
            self.load_seconds = 0.01
            self.lock = threading.Lock()
            self.model = tiny_mdl
            self.bio_helix = mgr

        def list_models(self) -> list[dict[str, Any]]:
            return [{"id": self.model_id, "active": True}]

        def bio_helix_status(self) -> dict[str, Any]:
            st = self.bio_helix.status()
            st["model"] = self.model_id
            st["model_d_model"] = 64
            return st

        def configure_bio_helix(
            self,
            *,
            enabled: bool | None = None,
            pack_path: str | None = None,
            adaptive_frtm: bool | None = None,
        ) -> dict[str, Any]:
            with self.lock:
                st = self.bio_helix.configure(
                    enabled=enabled,
                    pack_path=pack_path,
                    adaptive_frtm=adaptive_frtm,
                    active_d_model=64,
                )
                st["model"] = self.model_id
                st["model_d_model"] = 64
                return st

        def chat(self, messages: list[dict[str, str]], **kwargs: Any) -> dict[str, Any]:
            bh_active = self.bio_helix.begin_call(
                bio_helix=kwargs.get("bio_helix"),
                bio_helix_pack=kwargs.get("bio_helix_pack"),
                adaptive_frtm=kwargs.get("adaptive_frtm"),
                pre_a_tau=2,
                pre_m4=0.60,
                active_d_model=64,
            )
            try:
                with torch.no_grad():
                    _ = self.model(x_decode)
            finally:
                bh_live = self.bio_helix.end_call()
            doc: dict[str, Any] = {
                "id": "chatcmpl-test",
                "object": "chat.completion",
                "model": self.model_id,
                "choices": [{"index": 0, "message": {"role": "assistant", "content": "Hello Nick."}, "finish_reason": "stop"}],
            }
            if bh_active:
                doc["bio_helix_live"] = bh_live
            return doc

    engine = _StubEngine()
    server = ThreadingHTTPServer(("127.0.0.1", 0), srv.make_handler(engine))
    port = server.server_address[1]
    th = threading.Thread(target=server.serve_forever, daemon=True)
    th.start()
    try:
        base = f"http://127.0.0.1:{port}"
        with urllib.request.urlopen(f"{base}/v1/bio-helix/status", timeout=5) as r:
            assert r.status == 200
            st = json.loads(r.read().decode("utf-8"))
            assert st["d_model"] == 64
            assert st["radices"] == [8, 8]

        # Configure mismatched d_model -> HTTP 400
        bad_req = urllib.request.Request(
            f"{base}/v1/bio-helix/configure",
            data=json.dumps({"enabled": True, "pack_path": pack_128}).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with pytest.raises(urllib.error.HTTPError) as exc_info:
            urllib.request.urlopen(bad_req, timeout=5)
        assert exc_info.value.code == 400

        # Configure valid d=64 -> HTTP 200
        ok_req = urllib.request.Request(
            f"{base}/v1/bio-helix/configure",
            data=json.dumps({"enabled": True, "pack_path": pack_64, "adaptive_frtm": True}).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(ok_req, timeout=5) as r:
            assert r.status == 200
            cfg_res = json.loads(r.read().decode("utf-8"))
            assert cfg_res["enabled"] is True

        # Chat completion with bio_helix=true
        chat_req = urllib.request.Request(
            f"{base}/v1/chat/completions",
            data=json.dumps({"messages": [{"role": "user", "content": "Hello"}], "bio_helix": True, "max_tokens": 8}).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(chat_req, timeout=5) as r:
            assert r.status == 200
            chat_res = json.loads(r.read().decode("utf-8"))
            assert "bio_helix_live" in chat_res
            assert chat_res["bio_helix_live"]["enabled"] is True
            assert chat_res["bio_helix_live"]["d_model"] == 64
            assert chat_res["bio_helix_live"]["b53_non_expansive_verified"] is True
            assert chat_res["bio_helix_live"]["max_layer_norm_ratio"] <= 1.0001

        # Gate 2 Bug #3 regression: /v1/chat/completions with invalid or mismatched bio_helix_pack returns HTTP 400 (not 500)
        for bad_pack in ("/nonexistent/bad_cycle30.zbh29", pack_128):
            bad_chat_req = urllib.request.Request(
                f"{base}/v1/chat/completions",
                data=json.dumps(
                    {
                        "messages": [{"role": "user", "content": "Hello"}],
                        "bio_helix": True,
                        "bio_helix_pack": bad_pack,
                        "max_tokens": 8,
                    }
                ).encode("utf-8"),
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            with pytest.raises(urllib.error.HTTPError) as chat_exc:
                urllib.request.urlopen(bad_chat_req, timeout=5)
            assert chat_exc.value.code == 400
    finally:
        server.shutdown()
        server.server_close()


def test_8770_desktop_sister_chat_bio_helix_routing_and_deep_handlers(monkeypatch: pytest.MonkeyPatch) -> None:
    from desktop import zoe_desktop

    recorded_requests: list[dict[str, Any]] = []

    class _Mock8080Handler(BaseHTTPRequestHandler):
        def log_message(self, fmt: str, *args: Any) -> None:
            return

        def do_POST(self) -> None:
            length = int(self.headers.get("Content-Length", "0"))
            body = json.loads(self.rfile.read(length).decode("utf-8"))
            recorded_requests.append(body)
            resp = {
                "id": "chatcmpl-mock8080",
                "object": "chat.completion",
                "model": "Qwen/Qwen2.5-0.5B-Instruct",
                "choices": [
                    {
                        "index": 0,
                        "message": {"role": "assistant", "content": "Nick, Bio-Helix hook active and verified."},
                        "finish_reason": "stop",
                    }
                ],
                "metacognition_live": {
                    "enabled": True,
                    "tau": 0.05,
                    "tokens_evaluated": 6,
                    "mean_a_tau": 1.0,
                    "mean_m4_root": 0.91,
                    "verdict": "ANSWER",
                },
                "bio_helix_live": {
                    "enabled": bool(body.get("bio_helix")),
                    "d_model": 896,
                    "max_layer_norm_ratio": 1.0,
                    "b53_non_expansive_verified": True,
                    "c99_ffi_used": True,
                },
            }
            raw = json.dumps(resp).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(raw)))
            self.end_headers()
            self.wfile.write(raw)

    mock_srv = HTTPServer(("127.0.0.1", 0), _Mock8080Handler)
    port = mock_srv.server_address[1]
    t = threading.Thread(target=mock_srv.serve_forever, daemon=True)
    t.start()
    try:
        mock_url = f"http://127.0.0.1:{port}"
        monkeypatch.delenv("ZOE_LLM_URL", raising=False)
        monkeypatch.setattr(zoe_desktop, "_resolve_loopback_llm_url", lambda: mock_url)

        # Even with ZOE_LLM_URL unset, bio_helix=True must route to loopback :8080 before in-process fallback
        res = zoe_desktop.handle_sister_chat(
            {"prompt": "Check Cycle 30 Bio-Helix live hook.", "bio_helix": True, "sister": "zoe"},
            repo_root=ROOT,
        )
        assert len(recorded_requests) >= 1
        assert recorded_requests[-1].get("bio_helix") is True
        assert isinstance(res.get("bio_helix_live"), dict)
        assert res["bio_helix_live"]["enabled"] is True
        assert res["bio_helix_live"]["b53_non_expansive_verified"] is True

        # Backward compatibility when bio_helix is False/omitted
        monkeypatch.setenv("ZOE_STACK_NO_SPAWN", "1")
        res_plain = zoe_desktop.handle_sister_chat(
            {"prompt": "Hello Zoe.", "bio_helix": False, "sister": "zoe"},
            repo_root=ROOT,
        )
        assert isinstance(res_plain.get("reply"), str) and len(res_plain["reply"]) > 0
        _assert_constitutional(res_plain["safety_invariants"])
    finally:
        mock_srv.shutdown()
        mock_srv.server_close()

    code_st, st = zoe_desktop.handle_zoe_deep_bio_helix_status(repo_root=ROOT)
    assert code_st == 200 and st["ok"] is True
    code_run, run_res = zoe_desktop.handle_zoe_deep_bio_helix_run(
        {"iters": 5, "threads": 2, "verify_parity": True},
        repo_root=ROOT,
    )
    assert code_run == 200 and run_res["ok"] is True and run_res["crc_bit_exact"] is True


# ---------------------------------------------------------------------------
# 4. Track B Coding Hive: raw ChatML/Phi-4 framing, zero-leakage & HE-011
# ---------------------------------------------------------------------------


def test_track_b_ollama_code_chat_raw_framing_and_stop_tokens(monkeypatch: pytest.MonkeyPatch) -> None:
    from zoe_cli import bio_helix_heavy_code_hive as hive

    assert hasattr(hive, "_ollama_code_chat")
    captured: list[tuple[str, dict[str, Any]]] = []

    class _FakeResp:
        def __init__(self, content: str) -> None:
            self._data = json.dumps({"response": content, "message": {"content": content}}).encode("utf-8")

        def read(self) -> bytes:
            return self._data

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

    def _fake_urlopen(req: urllib.request.Request, timeout: float = 60.0):
        payload = json.loads((req.data or b"{}").decode("utf-8"))
        captured.append((req.full_url, payload))
        return _FakeResp("```python\ndef f(x):\n    return x\n```")

    monkeypatch.setattr(urllib.request, "urlopen", _fake_urlopen)

    msgs = [
        {"role": "system", "content": "SYS_RULE"},
        {"role": "user", "content": "USER_SPEC"},
    ]

    # Qwen2.5-Coder-3B raw ChatML framing
    out_qwen = hive._ollama_code_chat("cand-eng-qwen25-coder-3b:latest", msgs)
    assert "def f" in out_qwen
    url_q, pay_q = captured[-1]
    assert "/api/generate" in url_q
    assert pay_q.get("raw") is True
    assert "<|im_start|>system" in pay_q["prompt"]
    assert "<|im_start|>user" in pay_q["prompt"]
    assert "<|im_start|>assistant" in pay_q["prompt"]
    assert "<|im_end|>" in (pay_q.get("options", {}).get("stop") or pay_q.get("stop") or [])
    assert pay_q["options"]["num_predict"] >= 768

    # Phi-4-mini raw framing
    out_phi = hive._ollama_code_chat("cand-phi4-mini:latest", msgs)
    assert "def f" in out_phi
    url_p, pay_p = captured[-1]
    assert "/api/generate" in url_p
    assert pay_p.get("raw") is True
    assert "<|system|>" in pay_p["prompt"]
    assert "<|user|>" in pay_p["prompt"]
    assert "<|assistant|>" in pay_p["prompt"]
    assert "<|end|>" in (pay_p.get("options", {}).get("stop") or pay_p.get("stop") or [])


def test_track_b_zero_leakage_and_humaneval_probes_and_he011() -> None:
    from zoe_cli import bio_helix_heavy_code_hive as hive

    # Zero-leakage test: hidden_tests / test sentinel must NEVER appear in model prompts or probes
    sentinel = "SECRET_HIDDEN_ORACLE_SENTINEL_99182"
    synthetic_row = {
        "id": "SYNTH-LEAK-001",
        "task_id": "HumanEval/999",
        "domain": "algorithms",
        "fn_name": "double_val",
        "entry_point": "double_val",
        "prompt": "def double_val(x: int) -> int:\n    \"\"\"Return 2*x.\"\"\"\n",
        "public_examples": [{"args": [2], "expected": 4}],
        "public_probes": [{"args": [0]}, {"args": [-3]}],
        "hidden_tests": [{"args": [777], "expected": 1554, "note": sentinel}],
        "test": f"def check(candidate):\n    # {sentinel}\n    assert candidate(777) == 1554\n",
    }

    probes = hive._extract_probe_args(synthetic_row)
    assert sentinel not in json.dumps(probes)
    syn_he_probes = hive.synthesize_humaneval_public_probes(synthetic_row["prompt"], "double_val")
    assert len(syn_he_probes) >= 2
    assert sentinel not in json.dumps(syn_he_probes)

    # Check HumanEval deterministic probe generation & multi-function assembly on real HE-011 (decode_cyclic)
    he_path = BENCH_DIR / "external_humaneval_50_v1.jsonl"
    assert he_path.is_file(), f"Missing benchmark: {he_path}"
    he_rows = [json.loads(ln) for ln in he_path.read_text(encoding="utf-8").splitlines() if ln.strip()]
    he_011 = next((r for r in he_rows if r.get("entry_point") == "decode_cyclic"), None)
    assert he_011 is not None
    assert sentinel not in json.dumps(he_011)

    he011_probes = hive.synthesize_humaneval_public_probes(he_011["prompt"], "decode_cyclic")
    assert len(he011_probes) >= 2
    assert all("args" in p and isinstance(p["args"], list) and len(p["args"]) == 1 for p in he011_probes)
    # Zero peeking independence of row["test"]
    he011_mutated = dict(he_011)
    he011_mutated["test"] = f"def check(c):\n    # {sentinel}\n    assert False"
    assert hive.synthesize_humaneval_public_probes(he011_mutated["prompt"], "decode_cyclic") == he011_probes

    # Multi-function HE-011 sandbox assembly (candidate provides only def decode_cyclic, prompt provides encode_cyclic)
    cand_decode_only = (
        "def decode_cyclic(s: str):\n"
        "    return encode_cyclic(encode_cyclic(s))\n"
    )
    assembled = hive.assemble_humaneval_code(he_011["prompt"], cand_decode_only, "decode_cyclic")
    assert "def encode_cyclic" in assembled
    assert "def decode_cyclic" in assembled
    ev = hive.run_humaneval_blind_check(assembled, "decode_cyclic", he_011["test"], timeout_s=3.0)
    assert ev["all_passed"] is True


def test_regression_bug1_bio_helix_ffi_transactional_load_pack(tmp_path: Path) -> None:
    """Gate 2 Bug #1 regression: failed load_pack preserves previously loaded valid pack state."""
    import numpy as np
    from zoe_cli.unified_helix import BioHelixDeepFFI

    pack_05b = CACHE_DIR / "cycle29_qwen05b_l4_waddington.zbh29"
    assert pack_05b.is_file(), f"Missing 0.5B pack: {pack_05b}"

    ffi = BioHelixDeepFFI()
    assert ffi.ready is True
    try:
        res_ok = ffi.load_pack(pack_05b)
        assert res_ok["ok"] is True
        assert ffi.d_model == 896

        tampered = bytearray(pack_05b.read_bytes())
        tampered[120] ^= 0xFF
        tampered_path = tmp_path / "tampered_05b.zbh29"
        tampered_path.write_bytes(bytes(tampered))

        with pytest.raises(ValueError):
            ffi.load_pack(tampered_path)

        # Prior loaded pack must remain intact and usable
        assert ffi.d_model == 896
        x = np.ones((2, 896), dtype=np.float32) * 0.05
        out_np, max_ratio = ffi.forward_batch(x, knockout_idx=-1, threads=2)
        assert out_np.shape == (2, 896)
        assert max_ratio <= 1.0001
    finally:
        ffi.close()


def test_regression_bug2_c99_cli_zeroes_meta_on_missing_pack() -> None:
    """Gate 2 Bug #2 regression: missing pack exits non-zero with rc=-10 and zeroed meta fields."""
    assert AVX_BIN.is_file(), f"Missing binary: {AVX_BIN}"
    proc = subprocess.run(
        [str(AVX_BIN), "--pack", "/tmp/nonexistent_cycle30_probe.zbh29"],
        capture_output=True,
        text=True,
        timeout=15,
        check=False,
    )
    assert proc.returncode != 0
    doc = json.loads(proc.stdout.strip())
    assert doc["ok"] is False
    assert doc["rc"] == -10
    assert doc["d_model"] == 0
    assert doc["num_layers"] == 0
    assert doc["num_helpers"] == 0
    assert doc["num_stages"] == 0
    assert doc["n_samples"] == 0


# ---------------------------------------------------------------------------
# 5. SymPy Proofs B58-B60 & Unified Suite B37-B60 (24/24, 0 residual)
# ---------------------------------------------------------------------------


def test_cycle30_sympy_b58_b60_and_unified_suite_b37_b60() -> None:
    from proofs.verify_zoe_cycle30_bio_helix import run_all as prove_b58_b60
    from proofs.verify_zoe_helix_suite_b37_b60 import run_all as prove_b37_b60

    r30 = prove_b58_b60()
    assert r30["all_proved"] is True
    assert r30["passed"] == 3
    assert r30["total"] == 3
    assert r30["theorem_range"] == "B58-B60"
    for thm in r30["theorems"]:
        assert thm["status"] == "PROVED"
        assert thm["symbolic_residual"] == 0
    _assert_constitutional(r30["constitutional"])
    assert len(r30["receipt_sha384"]) == 96
    assert "\u2014" not in json.dumps(r30)

    suite = prove_b37_b60()
    assert suite["all_proved"] is True
    assert suite["passed"] == 24
    assert suite["total"] == 24
    assert suite["theorem_range"] == "B37-B60"
    assert suite.get("cumulative_passed") == 60
    assert suite.get("cumulative_total") == 60
    for ce in ("F19", "F20", "F20b", "F21", "F22"):
        assert ce in suite["counterexamples_proved"]
    for thm in suite["theorems"]:
        assert thm["status"] == "PROVED"
        if "symbolic_residual" in thm:
            assert thm["symbolic_residual"] == 0
    for thm in suite["theorems"][16:]:
        assert thm["symbolic_residual"] == 0
    _assert_constitutional(suite["constitutional"])
    assert len(suite["receipt_sha384"]) == 96
    assert "\u2014" not in json.dumps(suite)
