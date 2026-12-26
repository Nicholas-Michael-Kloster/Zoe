#!/usr/bin/env python3
"""GGUF v3 Metadata Sealer, F16 LoRA Adapter Writer, and Counterexample F14 Verifier.

Pure-Python + optional NumPy tool that:
1. Inspects GGUF v2/v3 headers (`inspect_gguf`) without loading multi-GB tensor payloads.
2. Embeds Zoe's `< 64 KB` SHA-256 calibration artifact (`metacog_calibration.v1.json`),
   constitutional invariants, and adapter-bank manifest into custom `zoe.*` GGUF KV keys
   while streaming all base weight tensors byte-for-byte unchanged (`embed_zoe_metadata_gguf`).
3. Writes unquantized F16 GGUF LoRA adapters (`write_f16_lora_gguf`) compatible with
   `llama-server --lora-scaled` (`general.type = "adapter"`, `adapter.type = "lora"`,
   `ggml_type = 1`), avoiding Counterexample F14 4-bit quantization erasure.
4. Measures exact Q4_0 vs. F16 cosine retention (`measure_f14_retention`) to verify
   `f16_cos_retention > 0.999` whenever merging or exporting LoRA deltas.

Epistemic Firewall:
    measurement != evidence != belief update != action
"""

from __future__ import annotations

import argparse
from collections.abc import Mapping, Sequence
import hashlib
import json
import math
from pathlib import Path
import struct
import sys
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[1]
AUTONOMY_SRC = REPO_ROOT / "components" / "Zoe-Autonomy" / "src"
if str(AUTONOMY_SRC) not in sys.path:
    sys.path.insert(0, str(AUTONOMY_SRC))

from zoe_autonomy.shims.lightweight_infer import (  # noqa: E402
    CONSTITUTIONAL_INVARIANTS,
    EPISTEMIC_FIREWALL,
    compute_calibration_payload_sha256,
    default_calibration_path,
)

ZOE_GGUF_CONTRACT: str = "zoe1-gguf-bundle/v1.0"
GGUF_MAGIC: bytes = b"GGUF"
DEFAULT_GGUF_ALIGNMENT: int = 32

# GGUF metadata value type codes
GGUF_TYPE_UINT8 = 0
GGUF_TYPE_INT8 = 1
GGUF_TYPE_UINT16 = 2
GGUF_TYPE_INT16 = 3
GGUF_TYPE_UINT32 = 4
GGUF_TYPE_INT32 = 5
GGUF_TYPE_FLOAT32 = 6
GGUF_TYPE_BOOL = 7
GGUF_TYPE_STRING = 8
GGUF_TYPE_ARRAY = 9
GGUF_TYPE_UINT64 = 10
GGUF_TYPE_INT64 = 11
GGUF_TYPE_FLOAT64 = 12

_SCALAR_STRUCT: dict[int, tuple[str, int]] = {
    GGUF_TYPE_UINT8: ("<B", 1),
    GGUF_TYPE_INT8: ("<b", 1),
    GGUF_TYPE_UINT16: ("<H", 2),
    GGUF_TYPE_INT16: ("<h", 2),
    GGUF_TYPE_UINT32: ("<I", 4),
    GGUF_TYPE_INT32: ("<i", 4),
    GGUF_TYPE_FLOAT32: ("<f", 4),
    GGUF_TYPE_BOOL: ("<?", 1),
    GGUF_TYPE_UINT64: ("<Q", 8),
    GGUF_TYPE_INT64: ("<q", 8),
    GGUF_TYPE_FLOAT64: ("<d", 8),
}


def canonical_sha384(obj: Any) -> str:
    payload = json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=True, default=str)
    return hashlib.sha384(payload.encode("utf-8")).hexdigest()


def file_sha384(path: Path, *, chunk_bytes: int = 4 * 1024 * 1024) -> str:
    h = hashlib.sha384()
    with Path(path).open("rb") as fh:
        while True:
            buf = fh.read(chunk_bytes)
            if not buf:
                break
            h.update(buf)
    return h.hexdigest()


def _align_up(offset: int, alignment: int) -> int:
    if alignment <= 1:
        return offset
    rem = offset % alignment
    return offset if rem == 0 else offset + (alignment - rem)


def _read_exact(fh: Any, n: int) -> bytes:
    buf = fh.read(n)
    if len(buf) != n:
        raise ValueError(f"Unexpected EOF in GGUF stream (expected {n} bytes, got {len(buf)})")
    return buf


def _read_gguf_str(fh: Any) -> str:
    length = struct.unpack("<Q", _read_exact(fh, 8))[0]
    raw = _read_exact(fh, int(length))
    return raw.decode("utf-8", errors="replace")


def _read_gguf_value(fh: Any, vtype: int, *, capture_raw: bool = False) -> tuple[Any, bytes]:
    start = fh.tell()
    if vtype == GGUF_TYPE_STRING:
        val: Any = _read_gguf_str(fh)
    elif vtype == GGUF_TYPE_ARRAY:
        elem_type, count = struct.unpack("<IQ", _read_exact(fh, 12))
        if elem_type in _SCALAR_STRUCT and count > 256:
            # Skip large scalar arrays (e.g. token scores/merges) without allocating Python lists.
            _, width = _SCALAR_STRUCT[elem_type]
            fh.seek(int(count) * width, 1)
            val = {"array_type": elem_type, "count": int(count), "omitted": True}
        elif elem_type == GGUF_TYPE_STRING and count > 256:
            for _ in range(int(count)):
                slen = struct.unpack("<Q", _read_exact(fh, 8))[0]
                fh.seek(int(slen), 1)
            val = {"array_type": elem_type, "count": int(count), "omitted": True}
        else:
            items: list[Any] = []
            for _ in range(int(count)):
                item_val, _ = _read_gguf_value(fh, int(elem_type), capture_raw=False)
                items.append(item_val)
            val = items
    elif vtype in _SCALAR_STRUCT:
        fmt, width = _SCALAR_STRUCT[vtype]
        val = struct.unpack(fmt, _read_exact(fh, width))[0]
    else:
        raise ValueError(f"Unsupported GGUF metadata value type: {vtype}")
    end = fh.tell()
    raw = b""
    if capture_raw:
        fh.seek(start)
        raw = _read_exact(fh, end - start)
    return val, raw


def _pack_gguf_str(text: str) -> bytes:
    enc = str(text).encode("utf-8")
    return struct.pack("<Q", len(enc)) + enc


def _pack_gguf_kv(key: str, vtype: int, val: Any) -> bytes:
    out = _pack_gguf_str(key) + struct.pack("<I", int(vtype))
    if vtype == GGUF_TYPE_STRING:
        return out + _pack_gguf_str(str(val))
    if vtype in _SCALAR_STRUCT:
        fmt, _ = _SCALAR_STRUCT[vtype]
        return out + struct.pack(fmt, val)
    raise ValueError(f"Unsupported pack vtype={vtype} for key={key!r}")


def inspect_gguf(path: str | Path, *, capture_kv_raw: bool = False) -> dict[str, Any]:
    """Parse a GGUF v2/v3 file header, KV pairs, tensor table, and aligned data offset."""
    p = Path(path)
    with p.open("rb") as fh:
        magic = _read_exact(fh, 4)
        if magic != GGUF_MAGIC:
            raise ValueError(f"Not a GGUF file (magic={magic!r}): {p}")
        version, tensor_count, kv_count = struct.unpack("<IQQ", _read_exact(fh, 20))
        if version not in (2, 3):
            raise ValueError(f"Unsupported GGUF version {version} in {p}")

        kv: dict[str, Any] = {}
        kv_raw_entries: list[tuple[str, int, bytes]] = []
        for _ in range(int(kv_count)):
            key = _read_gguf_str(fh)
            vtype = struct.unpack("<I", _read_exact(fh, 4))[0]
            val, raw_val = _read_gguf_value(fh, int(vtype), capture_raw=capture_kv_raw)
            kv[key] = val
            if capture_kv_raw:
                kv_raw_entries.append((key, int(vtype), raw_val))

        tensor_table_start = fh.tell()
        tensors: list[dict[str, Any]] = []
        for _ in range(int(tensor_count)):
            tname = _read_gguf_str(fh)
            n_dims = struct.unpack("<I", _read_exact(fh, 4))[0]
            dims = tuple(int(d) for d in struct.unpack(f"<{n_dims}Q", _read_exact(fh, 8 * n_dims)))
            ggml_type, offset = struct.unpack("<IQ", _read_exact(fh, 12))
            tensors.append(
                {
                    "name": tname,
                    "dims": list(dims),
                    "ggml_type": int(ggml_type),
                    "offset": int(offset),
                }
            )
        tensor_table_end = fh.tell()
        tensor_table_raw = b""
        if capture_kv_raw:
            fh.seek(tensor_table_start)
            tensor_table_raw = _read_exact(fh, tensor_table_end - tensor_table_start)

        alignment = int(kv.get("general.alignment") or DEFAULT_GGUF_ALIGNMENT)
        data_offset = _align_up(tensor_table_end, alignment)

    file_size = p.stat().st_size
    result: dict[str, Any] = {
        "path": str(p),
        "file_size_bytes": file_size,
        "version": int(version),
        "tensor_count": int(tensor_count),
        "kv_count": int(kv_count),
        "alignment": alignment,
        "data_offset": data_offset,
        "tensor_payload_bytes": max(0, file_size - data_offset),
        "architecture": str(kv.get("general.architecture") or ""),
        "general_type": str(kv.get("general.type") or "model"),
        "general_name": str(kv.get("general.name") or ""),
        "kv": kv,
        "tensors": tensors,
    }
    if capture_kv_raw:
        result["_kv_raw_entries"] = kv_raw_entries
        result["_tensor_table_raw"] = tensor_table_raw
    return result


def read_zoe_gguf_metadata(path: str | Path) -> dict[str, Any]:
    """Read and verify Zoe `zoe.*` constitutional and calibration metadata from a GGUF file."""
    info = inspect_gguf(path, capture_kv_raw=False)
    kv = info["kv"]
    contract = kv.get("zoe.contract")
    constitution_raw = kv.get("zoe.constitution")
    calibration_raw = kv.get("zoe.calibration_v1")
    adapter_raw = kv.get("zoe.adapter_bank")
    voice_raw = kv.get("zoe.voice_genome")

    constitution = json.loads(constitution_raw) if isinstance(constitution_raw, str) else None
    calibration = json.loads(calibration_raw) if isinstance(calibration_raw, str) else None
    adapter_bank = json.loads(adapter_raw) if isinstance(adapter_raw, str) else None
    voice_genome = json.loads(voice_raw) if isinstance(voice_raw, str) else None

    cal_sha_ok: bool | None = None
    if isinstance(calibration, dict):
        expected = str(calibration.get("payload_sha256") or "")
        actual = compute_calibration_payload_sha256(calibration)
        cal_sha_ok = bool(expected) and (expected == actual)

    return {
        "path": str(path),
        "version": info["version"],
        "architecture": info["architecture"],
        "general_type": info["general_type"],
        "tensor_count": info["tensor_count"],
        "has_zoe_metadata": contract is not None,
        "zoe_contract": contract,
        "zoe_edge_abi_version": kv.get("zoe.edge_abi_version"),
        "zoe_epistemic_firewall": kv.get("zoe.epistemic_firewall"),
        "constitution": constitution,
        "calibration_present": isinstance(calibration, dict),
        "calibration_sha256_ok": cal_sha_ok,
        "calibration_payload": calibration,
        "adapter_bank": adapter_bank,
        "voice_genome_present": isinstance(voice_genome, dict),
        "voice_genome": voice_genome,
    }


def embed_zoe_metadata_gguf(
    src_gguf: str | Path,
    dst_gguf: str | Path,
    *,
    calibration_path: str | Path | None = None,
    adapter_bank: Mapping[str, Any] | None = None,
    voice_genome: Mapping[str, Any] | None = None,
    extra_kv: Mapping[str, str] | None = None,
    chunk_bytes: int = 8 * 1024 * 1024,
) -> dict[str, Any]:
    """Copy a GGUF file with embedded `zoe.*` KV metadata and byte-identical tensor weights."""
    src = Path(src_gguf)
    dst = Path(dst_gguf)
    if src.resolve() == dst.resolve():
        raise ValueError("Refusing in-place overwrite of source GGUF; provide a distinct dst_gguf path.")

    cal_file = Path(calibration_path) if calibration_path else default_calibration_path()
    cal_payload = json.loads(cal_file.read_text(encoding="utf-8"))
    cal_sha_actual = compute_calibration_payload_sha256(cal_payload)
    if cal_payload.get("payload_sha256") != cal_sha_actual:
        raise ValueError("Calibration artifact failed SHA-256 verification prior to GGUF embed.")

    parsed = inspect_gguf(src, capture_kv_raw=True)
    alignment = int(parsed["alignment"])
    old_data_offset = int(parsed["data_offset"])
    raw_entries: list[tuple[str, int, bytes]] = parsed["_kv_raw_entries"]
    tensor_table_raw: bytes = parsed["_tensor_table_raw"]

    zoe_updates: dict[str, str] = {
        "zoe.contract": ZOE_GGUF_CONTRACT,
        "zoe.edge_abi_version": "c99-edge-core/v1",
        "zoe.epistemic_firewall": EPISTEMIC_FIREWALL,
        "zoe.constitution": json.dumps(CONSTITUTIONAL_INVARIANTS, sort_keys=True, separators=(",", ":")),
        "zoe.calibration_v1": json.dumps(cal_payload, sort_keys=True, separators=(",", ":")),
    }
    if adapter_bank is not None:
        zoe_updates["zoe.adapter_bank"] = json.dumps(dict(adapter_bank), sort_keys=True, separators=(",", ":"))
    if voice_genome is not None:
        zoe_updates["zoe.voice_genome"] = json.dumps(dict(voice_genome), sort_keys=True, separators=(",", ":"))
    if extra_kv:
        for k, v in extra_kv.items():
            zoe_updates[str(k)] = str(v)

    # Preserve all original KV keys except ones we are replacing.
    kept_entries = [(k, vt, rv) for (k, vt, rv) in raw_entries if k not in zoe_updates]
    total_kv = len(kept_entries) + len(zoe_updates)

    dst.parent.mkdir(parents=True, exist_ok=True)
    tensor_sha = hashlib.sha256()
    with src.open("rb") as rfh, dst.open("wb") as wfh:
        wfh.write(GGUF_MAGIC)
        wfh.write(struct.pack("<IQQ", int(parsed["version"]), int(parsed["tensor_count"]), int(total_kv)))
        for k, vt, rv in kept_entries:
            wfh.write(_pack_gguf_str(k))
            wfh.write(struct.pack("<I", vt))
            wfh.write(rv)
        for k in sorted(zoe_updates.keys()):
            wfh.write(_pack_gguf_kv(k, GGUF_TYPE_STRING, zoe_updates[k]))
        wfh.write(tensor_table_raw)

        cur_pos = wfh.tell()
        new_data_offset = _align_up(cur_pos, alignment)
        if new_data_offset > cur_pos:
            wfh.write(b"\x00" * (new_data_offset - cur_pos))

        rfh.seek(old_data_offset)
        bytes_copied = 0
        while True:
            buf = rfh.read(chunk_bytes)
            if not buf:
                break
            tensor_sha.update(buf)
            wfh.write(buf)
            bytes_copied += len(buf)

    receipt = {
        "contract": ZOE_GGUF_CONTRACT,
        "src_gguf": str(src),
        "dst_gguf": str(dst),
        "version": int(parsed["version"]),
        "tensor_count": int(parsed["tensor_count"]),
        "kv_count_before": int(parsed["kv_count"]),
        "kv_count_after": int(total_kv),
        "zoe_keys_embedded": sorted(zoe_updates.keys()),
        "tensor_payload_bytes": bytes_copied,
        "tensor_payload_sha256": tensor_sha.hexdigest(),
        "calibration_sha256": cal_sha_actual,
        "constitutional": dict(CONSTITUTIONAL_INVARIANTS),
    }
    receipt["receipt_sha384"] = canonical_sha384(receipt)
    return receipt


def write_f16_lora_gguf(
    dst_path: str | Path,
    lora_tensors: Mapping[str, Any],
    *,
    architecture: str,
    alpha: float,
    rank: int,
    adapter_name: str,
    base_model_name: str = "",
    extra_kv: Mapping[str, str] | None = None,
) -> dict[str, Any]:
    """Write a llama.cpp-compatible unquantized F16 GGUF LoRA adapter (`ggml_type = 1`).

    Tensor values must be 2D NumPy arrays (or nested float sequences) keyed by
    GGUF tensor names (e.g. `blk.0.attn_q.weight.lora_a`, `blk.0.attn_q.weight.lora_b`).
    Keeping adapters in exact IEEE-754 F16 avoids Counterexample F14 4-bit erasure.
    """
    import numpy as np

    dst = Path(dst_path)
    dst.parent.mkdir(parents=True, exist_ok=True)
    alignment = DEFAULT_GGUF_ALIGNMENT

    kv_pairs: list[tuple[str, int, Any]] = [
        ("general.type", GGUF_TYPE_STRING, "adapter"),
        ("general.architecture", GGUF_TYPE_STRING, str(architecture)),
        ("general.name", GGUF_TYPE_STRING, str(adapter_name)),
        ("adapter.type", GGUF_TYPE_STRING, "lora"),
        ("adapter.lora.alpha", GGUF_TYPE_FLOAT32, float(alpha)),
        ("zoe.contract", GGUF_TYPE_STRING, ZOE_GGUF_CONTRACT),
        ("zoe.adapter.name", GGUF_TYPE_STRING, str(adapter_name)),
        ("zoe.adapter.rank", GGUF_TYPE_UINT32, int(rank)),
        ("zoe.adapter.precision", GGUF_TYPE_STRING, "F16"),
        ("zoe.epistemic_firewall", GGUF_TYPE_STRING, EPISTEMIC_FIREWALL),
        ("zoe.constitution", GGUF_TYPE_STRING, json.dumps(CONSTITUTIONAL_INVARIANTS, sort_keys=True, separators=(",", ":"))),
    ]
    if base_model_name:
        kv_pairs.append(("general.base_model.0.name", GGUF_TYPE_STRING, str(base_model_name)))
    if extra_kv:
        for k in sorted(extra_kv.keys()):
            kv_pairs.append((str(k), GGUF_TYPE_STRING, str(extra_kv[k])))

    prepared: list[tuple[str, tuple[int, ...], bytes]] = []
    rel_offset = 0
    tensor_headers: list[tuple[str, tuple[int, ...], int]] = []
    for name in sorted(lora_tensors.keys()):
        arr = np.ascontiguousarray(np.asarray(lora_tensors[name], dtype=np.float16))
        if arr.ndim < 1:
            raise ValueError(f"LoRA tensor {name!r} must have at least 1 dimension")
        # GGUF stores dimensions in inner-most first order: [ne0, ne1, ...]
        gguf_dims = tuple(int(d) for d in reversed(arr.shape))
        raw = arr.tobytes()
        rel_offset = _align_up(rel_offset, alignment)
        tensor_headers.append((str(name), gguf_dims, rel_offset))
        prepared.append((str(name), gguf_dims, raw))
        rel_offset += len(raw)

    with dst.open("wb") as wfh:
        wfh.write(GGUF_MAGIC)
        wfh.write(struct.pack("<IQQ", 3, len(prepared), len(kv_pairs)))
        for k, vt, val in kv_pairs:
            wfh.write(_pack_gguf_kv(k, vt, val))
        for name, gguf_dims, off in tensor_headers:
            wfh.write(_pack_gguf_str(name))
            wfh.write(struct.pack("<I", len(gguf_dims)))
            for d in gguf_dims:
                wfh.write(struct.pack("<Q", int(d)))
            wfh.write(struct.pack("<IQ", 1, int(off)))  # ggml_type=1 => F16

        data_start = _align_up(wfh.tell(), alignment)
        if data_start > wfh.tell():
            wfh.write(b"\x00" * (data_start - wfh.tell()))

        for (_name, _dims, raw), (_hn, _hd, off) in zip(prepared, tensor_headers):
            target_pos = data_start + off
            if target_pos > wfh.tell():
                wfh.write(b"\x00" * (target_pos - wfh.tell()))
            wfh.write(raw)

    receipt = {
        "contract": ZOE_GGUF_CONTRACT,
        "adapter_name": str(adapter_name),
        "path": str(dst),
        "architecture": str(architecture),
        "rank": int(rank),
        "alpha": float(alpha),
        "precision": "F16",
        "tensor_count": len(prepared),
        "file_size_bytes": dst.stat().st_size,
        "file_sha384": file_sha384(dst),
        "constitutional": dict(CONSTITUTIONAL_INVARIANTS),
    }
    receipt["receipt_sha384"] = canonical_sha384(receipt)
    return receipt


HF_PROJ_TO_GGUF_SUB: dict[str, str] = {
    "self_attn.q_proj": "attn_q.weight",
    "self_attn.k_proj": "attn_k.weight",
    "self_attn.v_proj": "attn_v.weight",
    "self_attn.o_proj": "attn_output.weight",
    "mlp.gate_proj": "ffn_gate.weight",
    "mlp.up_proj": "ffn_up.weight",
    "mlp.down_proj": "ffn_down.weight",
}


def map_hf_lora_to_gguf_name(layer_idx: int, proj_key: str, suffix: str, *, architecture: str = "qwen2") -> str:
    """Map a HuggingFace Transformer linear projection into canonical llama.cpp GGUF LoRA tensor naming."""
    if suffix not in ("lora_a", "lora_b"):
        raise ValueError(f"Unsupported LoRA suffix {suffix!r}; expected 'lora_a' or 'lora_b'")
    gsub = HF_PROJ_TO_GGUF_SUB.get(proj_key)
    if gsub is None:
        raise ValueError(f"Unsupported projection key {proj_key!r} for architecture {architecture!r}")
    return f"blk.{int(layer_idx)}.{gsub}.{suffix}"


def verify_f16_lora_gguf(path: str | Path) -> dict[str, Any]:
    """Verify that a GGUF file is a valid, unquantized F16 llama.cpp LoRA adapter with zero template tampering."""
    info = inspect_gguf(path, capture_kv_raw=False)
    kv = info["kv"]
    tensors = info["tensors"]
    errors: list[str] = []

    if kv.get("general.type") != "adapter":
        errors.append(f"general.type={kv.get('general.type')!r} (expected 'adapter')")
    if kv.get("adapter.type") != "lora":
        errors.append(f"adapter.type={kv.get('adapter.type')!r} (expected 'lora')")
    alpha = kv.get("adapter.lora.alpha")
    if not isinstance(alpha, (int, float)) or not math.isfinite(float(alpha)) or float(alpha) <= 0.0:
        errors.append(f"invalid adapter.lora.alpha={alpha!r}")
    if "tokenizer.chat_template" in kv:
        errors.append("unexpected tokenizer.chat_template embedded in LoRA adapter")

    a_map: dict[str, tuple[int, ...]] = {}
    b_map: dict[str, tuple[int, ...]] = {}
    non_f16: list[str] = []
    for t in tensors:
        tname = str(t["name"])
        if int(t["ggml_type"]) != 1:
            non_f16.append(f"{tname}(type={t['ggml_type']})")
        dims = tuple(int(d) for d in t["dims"])
        if tname.endswith(".lora_a"):
            a_map[tname[: -len(".lora_a")]] = dims
        elif tname.endswith(".lora_b"):
            b_map[tname[: -len(".lora_b")]] = dims
        else:
            errors.append(f"unexpected tensor name {tname!r}")

    if non_f16:
        errors.append(f"non-F16 tensors detected (F14 risk): {non_f16[:5]}")
    if set(a_map.keys()) != set(b_map.keys()):
        errors.append("mismatched lora_a / lora_b tensor pairs")
    ranks_seen: set[int] = set()
    for base in sorted(set(a_map.keys()) & set(b_map.keys())):
        da, db = a_map[base], b_map[base]
        if len(da) != 2 or len(db) != 2:
            errors.append(f"{base}: expected 2D lora_a/lora_b, got {da}/{db}")
            continue
        # GGML order: lora_a=[in, r], lora_b=[r, out]
        if da[1] != db[0]:
            errors.append(f"{base}: rank mismatch lora_a.ne1={da[1]} != lora_b.ne0={db[0]}")
        ranks_seen.add(da[1])

    return {
        "ok": len(errors) == 0 and len(a_map) > 0,
        "path": str(path),
        "architecture": info["architecture"],
        "alpha": float(alpha) if isinstance(alpha, (int, float)) else None,
        "pair_count": len(a_map),
        "tensor_count": len(tensors),
        "ranks": sorted(ranks_seen),
        "all_f16": len(non_f16) == 0,
        "zero_chat_template": "tokenizer.chat_template" not in kv,
        "file_size_bytes": info["file_size_bytes"],
        "file_sha384": file_sha384(path),
        "errors": errors,
    }


def _quantize_q4_0(w: Any) -> Any:
    import numpy as np

    flat = np.ascontiguousarray(w, dtype=np.float32).reshape(-1)
    if flat.size % 32 != 0:
        raise ValueError(f"Q4_0 element count must be divisible by 32, got {flat.size}")
    blocks = flat.reshape(-1, 32)
    idx_max = np.argmax(np.abs(blocks), axis=1)
    max_signed = blocks[np.arange(blocks.shape[0]), idx_max]
    scales = (max_signed / -8.0).astype(np.float16).astype(np.float32)
    inv_s = np.where(scales != 0.0, 1.0 / scales, 0.0)
    q = np.clip(np.trunc(blocks * inv_s[:, None] + 8.5), 0, 15).astype(np.int8) - 8
    return (q.astype(np.float32) * scales[:, None]).reshape(w.shape)


def measure_f14_retention(w0: Any, dw: Any, *, min_q4_retention: float = 0.85) -> dict[str, Any]:
    """Compare Q4_0 re-quantization vs. F16 cosine retention of LoRA delta `dw` (Counterexample F14)."""
    import numpy as np

    w0_f32 = np.ascontiguousarray(w0, dtype=np.float32)
    dw_f32 = np.ascontiguousarray(dw, dtype=np.float32)
    if w0_f32.shape != dw_f32.shape:
        raise ValueError(f"Shape mismatch: w0={w0_f32.shape} vs dw={dw_f32.shape}")

    w0_q4 = _quantize_q4_0(w0_f32)
    w1_target = w0_q4 + dw_f32
    w1_q4 = _quantize_q4_0(w1_target)
    w1_f16 = w1_target.astype(np.float16).astype(np.float32)

    def _cos(a: Any, b: Any) -> float:
        fa = a.astype(np.float64).reshape(-1)
        fb = b.astype(np.float64).reshape(-1)
        na = float(np.linalg.norm(fa))
        nb = float(np.linalg.norm(fb))
        if na <= 1e-18 or nb <= 1e-18:
            return 0.0
        return max(-1.0, min(1.0, float(np.dot(fa, fb) / (na * nb))))

    q4_cos = _cos(w1_q4 - w0_q4, dw_f32)
    f16_cos = _cos(w1_f16 - w0_q4, dw_f32)
    dw_rms = float(math.sqrt(float(np.mean(dw_f32.astype(np.float64) ** 2))))
    w0_rms = float(math.sqrt(float(np.mean(w0_q4.astype(np.float64) ** 2))))
    out = {
        "contract": ZOE_GGUF_CONTRACT,
        "shape": list(w0_f32.shape),
        "w0_rms": round(w0_rms, 6),
        "dw_rms": round(dw_rms, 6),
        "q4_0_cos_retention": round(q4_cos, 6),
        "f16_cos_retention": round(f16_cos, 6),
        "f14_erasure_detected": bool(q4_cos < min_q4_retention),
        "recommend_f16_lora_or_mixed_f16": bool(q4_cos < min_q4_retention and f16_cos > 0.99),
        "constitutional": dict(CONSTITUTIONAL_INVARIANTS),
    }
    out["receipt_sha384"] = canonical_sha384(out)
    return out


def main(argv: Sequence[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Zoe-1 GGUF v3 metadata sealer & F14 retention verifier")
    sub = ap.add_subparsers(dest="cmd", required=True)

    p_insp = sub.add_parser("inspect", help="Inspect GGUF header and embedded zoe.* metadata")
    p_insp.add_argument("gguf", help="Path to GGUF file")

    p_emb = sub.add_parser("embed", help="Copy GGUF with embedded Zoe calibration & constitution KV keys")
    p_emb.add_argument("src", help="Source GGUF path")
    p_emb.add_argument("dst", help="Destination GGUF path")
    p_emb.add_argument("--calibration", default=None, help="Path to metacog_calibration.v1.json")

    p_f14 = sub.add_parser("verify-f14", help="Verify Counterexample F14 Q4_0 vs F16 LoRA retention")
    p_f14.add_argument("--seed", type=int, default=20260306)
    p_f14.add_argument("--dw-scale", type=float, default=4e-4)

    args = ap.parse_args(argv)
    if args.cmd == "inspect":
        print(json.dumps(read_zoe_gguf_metadata(args.gguf), indent=2, sort_keys=True))
        return 0
    if args.cmd == "embed":
        rec = embed_zoe_metadata_gguf(args.src, args.dst, calibration_path=args.calibration)
        print(json.dumps(rec, indent=2, sort_keys=True))
        return 0
    if args.cmd == "verify-f14":
        import numpy as np

        rng = np.random.default_rng(int(args.seed))
        w0 = rng.normal(0.0, 0.03, size=(256, 256)).astype(np.float32)
        a = rng.normal(0.0, 1.0, size=(256, 8)).astype(np.float32)
        b = rng.normal(0.0, 1.0, size=(8, 256)).astype(np.float32)
        dw = (a @ b)
        dw = dw * (float(args.dw_scale) / max(1e-12, float(np.sqrt(np.mean(dw ** 2)))))
        print(json.dumps(measure_f14_retention(w0, dw), indent=2, sort_keys=True))
        return 0
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
