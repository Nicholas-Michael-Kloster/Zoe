"""Unified `zoe constellation` CLI view (status, run, orchid, protein, serve)."""

from __future__ import annotations

import argparse
import base64
import json
import os
from pathlib import Path
import sys
from typing import Any

from .autonomy_view import configure_autonomy
from .eliza_view import _assert_loopback_host, _maybe_open_browser, create_server
from .flora_bioclip_lens import analyze_botanical_morphology
from .zoe_model_hub import (
    MAX_AUDIO_BYTES,
    MAX_IMAGE_BYTES,
    get_constellation_status,
    run_esm2_protein_lane,
    run_zoe_unified_constellation,
)

_EXT_TO_MIME: dict[str, str] = {
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".webp": "image/webp",
}


def _ensure_autonomy_path() -> Path:
    root = configure_autonomy()
    src_dir = str(root / "components" / "Zoe-Autonomy" / "src")
    if src_dir not in sys.path:
        sys.path.insert(0, src_dir)
    return root


def _normalize_backend(raw: str | None) -> str | None:
    if raw is None or raw == "" or raw == "offline_default":
        return None
    return raw


def _load_cli_image(image_path: str) -> tuple[str, str]:
    raw_path = Path(image_path).expanduser()
    if not raw_path.is_file():
        raise ValueError(f"image file not found: {image_path}")
    mime = _EXT_TO_MIME.get(raw_path.suffix.lower())
    if not mime:
        raise ValueError(f"unsupported image extension {raw_path.suffix!r}; use .png, .jpg, .jpeg, or .webp")
    data = raw_path.read_bytes()
    if len(data) == 0 or len(data) > MAX_IMAGE_BYTES:
        raise ValueError(f"image size must be between 1 and {MAX_IMAGE_BYTES} bytes (got {len(data)})")
    return base64.b64encode(data).decode("ascii"), mime


def _load_cli_audio(audio_path: str) -> str:
    raw_path = Path(audio_path).expanduser()
    if not raw_path.is_file():
        raise ValueError(f"audio file not found: {audio_path}")
    if raw_path.suffix.lower() != ".wav":
        raise ValueError(f"unsupported audio extension {raw_path.suffix!r}; expected .wav")
    data = raw_path.read_bytes()
    if len(data) == 0 or len(data) > MAX_AUDIO_BYTES:
        raise ValueError(f"audio size must be between 1 and {MAX_AUDIO_BYTES} bytes (got {len(data)})")
    if len(data) < 12 or data[:4] != b"RIFF" or data[8:12] != b"WAVE":
        raise ValueError(f"audio file is not a valid RIFF/WAVE WAV stream: {audio_path}")
    return base64.b64encode(data).decode("ascii")


def build_parser() -> argparse.ArgumentParser:
    """Build the `zoe constellation` CLI argument parser."""
    parser = argparse.ArgumentParser(
        prog="zoe constellation",
        description="Unified Zoe Model & Subsystem Constellation (HF local models, MedGemma 2, Ergo, Flora Orchid, ESM-2, ELIZA)",
    )
    sub = parser.add_subparsers(dest="subcommand")

    st = sub.add_parser("status", help="inspect HF local cache, subsystems, and optional loopback probes")
    st.add_argument("--probe-loopback", action="store_true", help="probe local loopback endpoints (:8080, :8765, :8766, :8767, :8774, :11434)")
    st.add_argument("--json", action="store_true", help="emit JSON output")

    rn = sub.add_parser("run", help="run the unified 9-Sister Zoe Constellation turn")
    rn.add_argument("--prompt", required=True, help="research prompt (non-clinical advisory only)")
    rn.add_argument("--variant", choices=("E4B", "26B", "1.5"), default="E4B")
    rn.add_argument(
        "--ergo-backend",
        choices=("offline_default", "self_hosted", "bedrock", "openrouter"),
        default=None,
    )
    rn.add_argument("--target-gene", default=None, help="optional target gene (e.g. H3-3A, CLPP, EZH2, IDH1)")
    rn.add_argument("--protein-seq", default=None, help="optional amino-acid sequence (1..1024 residues)")
    rn.add_argument("--orchid", default=None, help="optional orchid/botanical species or family (e.g. Phalaenopsis)")
    rn.add_argument("--smiles", default=None, help="optional SMILES string for TxGemma TDC context")
    rn.add_argument("--scene-context", default="", help="optional structural or microscopy scene context")
    rn.add_argument("--image", default=None, help="optional PNG/JPG/WEBP image file path")
    rn.add_argument("--audio", default=None, help="optional WAV audio file path")
    rn.add_argument("--allow-local-weights", action="store_true", help="enable cached local ESM-2 / Qwen weights")
    rn.add_argument("--allow-local-loopback", action="store_true", help="enable loopback LLM/model endpoints")
    rn.add_argument("--allow-local-audio", action="store_true", help="enable local Whisper (:8767 / faster_whisper) transcription")
    rn.add_argument("--allow-byo-network", action="store_true", help="enable opt-in BYO remote endpoints")
    rn.add_argument("--speak", action="store_true", help="synthesize offline 3D voice telemetry")
    rn.add_argument("--json", action="store_true", help="emit JSON output")

    oc = sub.add_parser("orchid", help="run Flora (-2, 1) BioCLIP/botanical orchid structural morphology lens")
    oc.add_argument("--species", default="Phalaenopsis", help="orchid genus or botanical family")
    oc.add_argument("--image", default=None, help="optional PNG/JPG/WEBP image file path")
    oc.add_argument("--target-gene", default=None, help="optional target gene coupling (e.g. EZH2)")
    oc.add_argument("--allow-local-weights", action="store_true", help="enable local BioCLIP weights if cached")
    oc.add_argument("--json", action="store_true", help="emit JSON output")

    pr = sub.add_parser("protein", help="run Flora (-2, 1) ESM-2 protein sequence & biophysical lane")
    pr.add_argument("--target-gene", default=None, help="target gene from glioma panel (e.g. CLPP, H3-3A)")
    pr.add_argument("--seq", default=None, help="amino-acid sequence (1..1024 residues)")
    pr.add_argument("--allow-local-weights", action="store_true", help="enable cached local ESM-2 8M forward pass")
    pr.add_argument("--json", action="store_true", help="emit JSON output")

    sv = sub.add_parser("serve", help="launch the loopback Zoe Constellation web workbench at /constellation")
    sv.add_argument("--host", default="127.0.0.1")
    sv.add_argument("--port", type=int, default=8765)
    sv.add_argument("--zoe-root", default=None, help="Zoe monorepo root")
    sv.add_argument("--state", default=None, help="persistent ELIZA state directory")
    sv.add_argument("--no-open", action="store_true", help="do not auto-open browser")

    return parser


def _cmd_status(args: argparse.Namespace) -> int:
    payload = get_constellation_status(probe_loopback=bool(args.probe_loopback))
    if args.json:
        print(json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True))
    else:
        cached = [k for k, v in (payload.get("hf_cache") or {}).items() if v.get("cached")]
        print(
            f"Zoe Constellation Status: contract={payload.get('contract')} | "
            f"hf_cached={payload.get('cached_models_count', 0)}/{payload.get('total_catalog_models', 0)} "
            f"({', '.join(cached) or 'none'}) | "
            f"net_calls={payload.get('network_calls_made', 0)} | "
            f"cost=${float(payload.get('cloud_cost_usd', 0.0)):.2f} | "
            f"advisory_only={payload.get('advisory_only', True)}"
        )
    return 0


def _cmd_run(args: argparse.Namespace, repo_root: Path) -> int:
    image_b64: str | None = None
    mime_type: str | None = None
    if args.image:
        image_b64, mime_type = _load_cli_image(args.image)

    audio_b64: str | None = None
    if args.audio:
        audio_b64 = _load_cli_audio(args.audio)

    result: dict[str, Any] = run_zoe_unified_constellation(
        args.prompt,
        variant=args.variant,
        ergo_backend=_normalize_backend(args.ergo_backend),
        target_gene=args.target_gene,
        protein_sequence=args.protein_seq,
        orchid_species=args.orchid,
        flora_orchid_mode=bool(args.orchid or args.image),
        scene_context=str(args.scene_context or ""),
        smiles=args.smiles,
        image_b64=image_b64,
        mime_type=mime_type,
        audio_b64=audio_b64,
        allow_local_weights=bool(args.allow_local_weights),
        allow_local_loopback=bool(args.allow_local_loopback),
        allow_local_audio=bool(args.allow_local_audio),
        allow_byo_network=bool(args.allow_byo_network),
        speak_output=bool(args.speak),
        repo_root=repo_root,
    )
    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=2, sort_keys=True))
    else:
        cal = result.get("kloster_calibration") or {}
        lanes = result.get("lanes") or {}
        esm_tier = (lanes.get("esm2_protein") or {}).get("active_tier", "idle")
        qwen_tier = (lanes.get("local_qwen_eliza_stem") or {}).get("active_tier", "offline_gear1_eliza")
        print(
            f"Zoe Constellation: decision={result.get('epistemic_decision')} | "
            f"kevlar={result.get('kevlar_action')} | "
            f"A_tau={cal.get('A_tau')} | Phi_4={cal.get('Phi_4')} | "
            f"stem={qwen_tier} | esm2={esm_tier} | "
            f"net_calls={result.get('network_calls_made', 0)} | "
            f"receipt={str(result.get('receipt_sha384', ''))[:16]}..."
        )
        print(result.get("merged_summary", ""))
    return 0


def _cmd_orchid(args: argparse.Namespace) -> int:
    image_b64: str | None = None
    mime_type: str | None = None
    if args.image:
        image_b64, mime_type = _load_cli_image(args.image)

    result = analyze_botanical_morphology(
        image_b64=image_b64,
        mime_type=mime_type,
        species_query=args.species,
        target_gene=args.target_gene,
        allow_local_weights=bool(args.allow_local_weights),
    )
    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=2, sort_keys=True))
    else:
        entry = result.get("matched_entry") or {}
        print(
            f"Flora Orchid Lens: backend={result.get('active_backend')} | "
            f"bioclip_cached={result.get('bioclip_weights_cached')} | "
            f"genus={entry.get('genus', args.species)} | "
            f"symmetry={entry.get('symmetry', 'n/a')} | "
            f"receipt={str(result.get('receipt_sha384', ''))[:16]}..."
        )
        print(result.get("summary", ""))
    return 0


def _cmd_protein(args: argparse.Namespace) -> int:
    if not (args.target_gene and str(args.target_gene).strip()) and not (args.seq and str(args.seq).strip()):
        raise ValueError("protein requires --target-gene or --seq")
    result = run_esm2_protein_lane(
        protein_sequence=args.seq,
        target_gene=args.target_gene,
        allow_local_weights=bool(args.allow_local_weights),
    )
    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=2, sort_keys=True))
    else:
        bio = result.get("biophysical") or {}
        print(
            f"ESM-2 Protein Lane: tier={result.get('active_tier')} | "
            f"weights_cached={result.get('weights_cached')} | "
            f"weights_loaded={result.get('weights_loaded')} | "
            f"residues={result.get('residue_count', 0)} | "
            f"mw_kda={bio.get('molecular_weight_kda', 'n/a')} | "
            f"emb_dim={result.get('embedding_dim')}"
        )
    return 0


def _cmd_serve(args: argparse.Namespace, repo_root: Path) -> int:
    bind_host = _assert_loopback_host(args.host)
    zoe_root = Path(args.zoe_root or os.environ.get("ZOE_ROOT") or repo_root).expanduser().resolve()
    server, _engine, _lock = create_server(
        zoe_root,
        state_dir=args.state,
        host=bind_host,
        port=int(args.port),
    )
    actual_port = server.server_address[1]
    url = f"http://{bind_host}:{actual_port}/constellation"
    print(f"Zoe Unified Constellation serving at {url} (0 cloud tokens · Ctrl+C to stop)")
    if not args.no_open:
        _maybe_open_browser(url)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
    return 0


def main(argv: list[str] | None = None) -> int:
    """CLI entrypoint for `zoe constellation`."""
    repo_root = _ensure_autonomy_path()
    parser = build_parser()
    args = parser.parse_args(argv)
    cmd = args.subcommand or "status"
    if cmd == "serve":
        return _cmd_serve(args, repo_root)
    try:
        if cmd == "status":
            return _cmd_status(args)
        if cmd == "run":
            return _cmd_run(args, repo_root)
        if cmd == "orchid":
            return _cmd_orchid(args)
        if cmd == "protein":
            return _cmd_protein(args)
    except (ValueError, OSError) as exc:
        print(f"zoe constellation: {exc}", file=sys.stderr)
        return 2
    parser.print_help()
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
