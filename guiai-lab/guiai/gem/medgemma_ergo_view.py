"""Unified `zoe medgemma-ergo` CLI view (status, run, serve) for MedGemma 2 x Amazon Ergo."""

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

_MAX_CLI_IMAGE_BYTES = 2_621_440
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


def _load_cli_image(image_path: str) -> tuple[str, str]:
    raw_path = Path(image_path).expanduser()
    if not raw_path.is_file():
        raise ValueError(f"image file not found: {image_path}")
    mime = _EXT_TO_MIME.get(raw_path.suffix.lower())
    if not mime:
        raise ValueError(f"unsupported image extension {raw_path.suffix!r}; use .png, .jpg, .jpeg, or .webp")
    data = raw_path.read_bytes()
    if len(data) > _MAX_CLI_IMAGE_BYTES:
        raise ValueError(f"image exceeds 2.5 MiB limit ({len(data)} bytes)")
    return base64.b64encode(data).decode("ascii"), mime


def build_parser() -> argparse.ArgumentParser:
    """Build the `zoe medgemma-ergo` CLI argument parser."""
    parser = argparse.ArgumentParser(
        prog="zoe medgemma-ergo",
        description="MedGemma 2 x Amazon Ergo x Zoe non-clinical computational research workbench",
    )
    sub = parser.add_subparsers(dest="subcommand")

    st = sub.add_parser("status", help="inspect MedGemma 2 and Amazon Ergo offline/opt-in status")
    st.add_argument("--variant", choices=("E4B", "26B", "1.5"), default="E4B")
    st.add_argument(
        "--ergo-backend",
        choices=("offline_default", "self_hosted", "bedrock", "openrouter"),
        default=None,
    )
    st.add_argument("--allow-local-loopback", action="store_true")
    st.add_argument("--allow-byo-network", action="store_true")
    st.add_argument("--json", action="store_true", help="emit JSON output")

    rn = sub.add_parser("run", help="run the merged MedGemma 2 x Amazon Ergo computational pipeline")
    rn.add_argument("--prompt", required=True, help="research prompt (non-clinical advisory only)")
    rn.add_argument("--variant", choices=("E4B", "26B", "1.5"), default="E4B")
    rn.add_argument("--target-gene", default=None, help="optional target gene (e.g. H3-3A, CLPP, EZH2, IDH1)")
    rn.add_argument("--flora-orchid", action="store_true", help="enable Flora (-2, 1) botanical/orchid lens")
    rn.add_argument(
        "--ergo-backend",
        choices=("offline_default", "self_hosted", "bedrock", "openrouter"),
        default=None,
    )
    rn.add_argument("--scene-context", default="", help="optional structural or microscopy scene context")
    rn.add_argument("--smiles", default=None, help="optional SMILES string for TxGemma TDC context")
    rn.add_argument("--image", default=None, help="optional PNG/JPG/WEBP image file path")
    rn.add_argument("--allow-local-loopback", action="store_true")
    rn.add_argument("--allow-byo-network", action="store_true")
    rn.add_argument("--json", action="store_true", help="emit JSON output")

    sv = sub.add_parser("serve", help="launch the loopback Zoe-ELIZA web workbench at /medgemma-ergo")
    sv.add_argument("--host", default="127.0.0.1")
    sv.add_argument("--port", type=int, default=8765)
    sv.add_argument("--zoe-root", default=None, help="Zoe monorepo root")
    sv.add_argument("--state", default=None, help="persistent ELIZA state directory")
    sv.add_argument("--no-open", action="store_true", help="do not auto-open browser")

    return parser


def _normalize_backend(raw: str | None) -> str | None:
    if raw is None or raw == "" or raw == "offline_default":
        return None
    return raw


def _cmd_status(args: argparse.Namespace) -> int:
    from .medgemma_ergo_bridge import get_medgemma2_ergo_status

    payload = get_medgemma2_ergo_status(
        variant=args.variant,
        ergo_backend=_normalize_backend(args.ergo_backend),
        allow_local_loopback=bool(args.allow_local_loopback),
        allow_byo_network=bool(args.allow_byo_network),
    )
    if args.json:
        print(json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True))
    else:
        mg = payload.get("medgemma2") or {}
        er = payload.get("ergo") or {}
        print(
            f"MedGemma 2 x Ergo Status: variant={mg.get('variant', args.variant)} | "
            f"mg_tier={mg.get('active_tier', 'offline_default')} | "
            f"ergo_tier={er.get('active_tier', 'offline_default')} | "
            f"net_calls={payload.get('network_calls_made', 0)} | "
            f"cost=${float(payload.get('cloud_cost_usd', 0.0)):.2f} | "
            f"advisory_only={payload.get('advisory_only', True)} | "
            f"clinical_action_authorized={payload.get('clinical_action_authorized', False)}"
        )
    return 0


def _cmd_run(args: argparse.Namespace) -> int:
    from .medgemma_ergo_bridge import run_medgemma2_ergo_pipeline

    image_b64: str | None = None
    mime_type: str | None = None
    if args.image:
        image_b64, mime_type = _load_cli_image(args.image)

    result: dict[str, Any] = run_medgemma2_ergo_pipeline(
        args.prompt,
        variant=args.variant,
        ergo_backend=_normalize_backend(args.ergo_backend),
        image_b64=image_b64,
        mime_type=mime_type,
        scene_context=str(args.scene_context or ""),
        target_gene=args.target_gene,
        flora_orchid_mode=bool(args.flora_orchid),
        smiles=args.smiles,
        allow_local_loopback=bool(args.allow_local_loopback),
        allow_byo_network=bool(args.allow_byo_network),
    )
    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=2, sort_keys=True))
    else:
        cal = result.get("kloster_calibration") or {}
        a_tau = cal.get("A_tau", cal.get("a_tau"))
        phi_4 = cal.get("Phi_4", cal.get("phi_4"))
        print(
            f"MedGemma 2 x Ergo: decision={result.get('epistemic_decision')} | "
            f"kevlar={result.get('kevlar_action')} | "
            f"A_tau={a_tau} | Phi_4={phi_4} | "
            f"net_calls={result.get('network_calls_made', 0)} | "
            f"receipt={str(result.get('receipt_sha384', ''))[:16]}..."
        )
        print(result.get("merged_summary", ""))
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
    url = f"http://{bind_host}:{actual_port}/medgemma-ergo"
    print(f"MedGemma 2 x Amazon Ergo Lab serving at {url} (0 cloud tokens · Ctrl+C to stop)")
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
    """CLI entrypoint for `zoe medgemma-ergo`."""
    repo_root = _ensure_autonomy_path()
    parser = build_parser()
    args = parser.parse_args(argv)
    cmd = args.subcommand or "status"
    if cmd == "status":
        return _cmd_status(args)
    if cmd == "run":
        return _cmd_run(args)
    if cmd == "serve":
        return _cmd_serve(args, repo_root)
    parser.print_help()
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
