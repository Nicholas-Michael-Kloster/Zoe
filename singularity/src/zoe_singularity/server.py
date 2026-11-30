"""Loopback-only FastAPI server for the Zoe Singularity Cockpit.

Strictly binds ``127.0.0.1`` / ``localhost`` / ``::1``, serves zero-CDN HTML
and structured read-only JSON telemetry, enforces R2 path confinement on
``/view/local``, and validates shell-free launch requests on ``POST /api/launch``.
"""

from __future__ import annotations

import json
import socket
import sys
import threading
import time
from collections.abc import Callable
from pathlib import Path
from typing import Any

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import HTMLResponse, JSONResponse, Response
from starlette.exceptions import HTTPException as StarletteHTTPException

from . import __app_name__, __version__
from .catalog import ARTLINE_STUDIOS, GITHUB_PAGES_REPOS
from .constitution import get_constitutional_metadata, is_protected_path
from .discovery import (
    build_snapshot,
    discover_decks,
    discover_os_units,
    discover_pages,
    discover_rooms,
    discover_workstreams,
    normalize_pages_for_wire,
    normalize_snapshot_for_wire,
)
from .launcher import (
    LaunchValidationError,
    UnknownLaunchTargetError,
    execute_launch,
)
from .prober import ALLOWED_LOOPBACK_HOSTS
from .ui import render_cockpit_html

sys.dont_write_bytecode = True

_ALLOWED_ARTLINE_FILES: frozenset[Path] = frozenset(
    Path(entry["local_path"]).resolve(strict=False) for entry in ARTLINE_STUDIOS
)
_ALLOWED_PAGES_ROOTS: tuple[Path, ...] = tuple(
    Path(entry["local_path"]).resolve(strict=False) for entry in GITHUB_PAGES_REPOS
)


def validate_bind_address(host: str, port: int) -> tuple[str, int]:
    """Enforce loopback-only host binding and valid TCP port range 1..65535."""
    cleaned_host = str(host or "").strip()
    if cleaned_host not in ALLOWED_LOOPBACK_HOSTS:
        raise ValueError(
            f"Refusing non-loopback bind host {cleaned_host!r}; allowed: {sorted(ALLOWED_LOOPBACK_HOSTS)}"
        )
    try:
        port_num = int(port)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"Invalid TCP port: {port!r}") from exc
    if not (1 <= port_num <= 65535):
        raise ValueError(f"TCP port out of valid range (1..65535): {port_num}")
    return cleaned_host, port_num


def check_port_available(host: str, port: int) -> None:
    """Verify the target loopback TCP port is not already bound by another listener."""
    bind_host = "::1" if host == "::1" else "127.0.0.1"
    family = socket.AF_INET6 if bind_host == "::1" else socket.AF_INET
    with socket.socket(family, socket.SOCK_STREAM) as sock:
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        try:
            sock.bind((bind_host, port))
            sock.listen(1)
        except OSError as exc:
            raise OSError(f"Cannot bind {host}:{port}: {exc}") from exc


def _validate_view_local_path(raw_query: str, path_param: str | None) -> tuple[int, str, Path | None]:
    """Validate `/view/local?path=...` against traversal, null bytes, and allowlist."""
    q_low = (raw_query or "").lower()
    if "%00" in q_low or "%2e%2e" in q_low:
        return 403, "Encoded traversal or null byte rejected", None

    if path_param is None or not str(path_param).strip():
        return 400, "Missing required query parameter: path", None

    raw = str(path_param)
    if "\x00" in raw or "\n" in raw or "\r" in raw:
        return 400, "Malformed path parameter", None

    segments = raw.replace("\\", "/").split("/")
    if ".." in segments:
        return 403, "Directory traversal rejected", None

    if not raw.startswith("/"):
        return 403, "Relative paths rejected; canonical allowlisted path required", None

    resolved = Path(raw).resolve(strict=False)
    if is_protected_path(resolved) or is_protected_path(raw):
        return 403, "Access to R2 protected path is forbidden", None

    if ".git" in resolved.parts:
        return 403, "Access to repository internals is forbidden", None

    if resolved.suffix.lower() not in {".html", ".htm"}:
        return 403, "Only allowlisted .html documents may be viewed", None

    allowed = resolved in _ALLOWED_ARTLINE_FILES or any(
        resolved != root and resolved.is_relative_to(root) for root in _ALLOWED_PAGES_ROOTS
    )
    if not allowed:
        return 403, "Path is outside allowlisted GitHub Pages and Artline directories", None

    if not resolved.is_file():
        return 404, "HTML document not found on disk", None

    return 200, "ok", resolved


def create_app(
    snapshot_provider: Callable[[], dict[str, Any]] | None = None,
    *,
    probe_timeout: float = 0.75,
) -> FastAPI:
    """Create the FastAPI Singularity Cockpit application."""
    app = FastAPI(
        title="Zoe Singularity Observatory",
        version=__version__,
        docs_url=None,
        redoc_url=None,
        openapi_url=None,
    )

    cache_lock = threading.Lock()
    cached_wire: dict[str, Any] | None = None
    cached_ts: float = 0.0

    def _get_wire_snapshot() -> dict[str, Any]:
        nonlocal cached_wire, cached_ts
        if snapshot_provider is not None:
            raw = snapshot_provider()
            return normalize_snapshot_for_wire(raw)

        now = time.monotonic()
        if cached_wire is not None and (now - cached_ts) < 0.15:
            return cached_wire

        with cache_lock:
            now2 = time.monotonic()
            if cached_wire is not None and (now2 - cached_ts) < 0.15:
                return cached_wire
            raw = build_snapshot(probe_live=True, timeout=probe_timeout)
            wire = normalize_snapshot_for_wire(raw)
            cached_wire = wire
            cached_ts = time.monotonic()
            return wire

    @app.exception_handler(StarletteHTTPException)
    async def _http_exc_handler(_request: Request, exc: StarletteHTTPException) -> JSONResponse:
        return JSONResponse(
            status_code=exc.status_code,
            content={
                "ok": False,
                "error": str(exc.detail),
                "status_code": exc.status_code,
                "constitutional_metadata": get_constitutional_metadata(read_only=True, external_actions=0),
            },
        )

    @app.exception_handler(RequestValidationError)
    async def _validation_exc_handler(_request: Request, _exc: RequestValidationError) -> JSONResponse:
        return JSONResponse(
            status_code=422,
            content={
                "ok": False,
                "error": "Invalid request parameters or payload",
                "constitutional_metadata": get_constitutional_metadata(read_only=True, external_actions=0),
            },
        )

    @app.get("/", response_class=HTMLResponse)
    def root_cockpit() -> HTMLResponse:
        snap = _get_wire_snapshot()
        html_doc = render_cockpit_html(snap)
        return HTMLResponse(content=html_doc, status_code=200)

    @app.get("/api/health")
    def api_health() -> dict[str, Any]:
        return {
            "status": "ok",
            "ok": True,
            "app": __app_name__,
            "version": __version__,
            "loopback_only": True,
            "constitutional_metadata": get_constitutional_metadata(read_only=True, external_actions=0),
        }

    @app.get("/api/constitution")
    def api_constitution() -> dict[str, Any]:
        meta = get_constitutional_metadata(read_only=True, external_actions=0)
        return {
            **meta,
            "constitutional_metadata": meta,
        }

    @app.get("/api/snapshot")
    def api_snapshot() -> dict[str, Any]:
        return _get_wire_snapshot()

    @app.get("/api/rooms")
    def api_rooms() -> dict[str, Any]:
        if snapshot_provider is not None:
            snap = _get_wire_snapshot()
            return {
                "rooms": snap["rooms"],
                "count": len(snap["rooms"]),
                "rooms_meta": snap.get("rooms_meta", {}),
                "constitutional_metadata": get_constitutional_metadata(read_only=True, external_actions=0),
            }
        rooms_data = discover_rooms(scan_proc=True)
        return {
            "rooms": rooms_data["by_key"],
            "count": rooms_data["count"],
            "live_count": rooms_data["live_count"],
            "source": rooms_data["source"],
            "degraded": rooms_data["degraded"],
            "constitutional_metadata": get_constitutional_metadata(read_only=True, external_actions=0),
        }

    @app.get("/api/workstreams")
    def api_workstreams() -> dict[str, Any]:
        if snapshot_provider is not None:
            snap = _get_wire_snapshot()
            ws = snap["workstreams"]
        else:
            ws = discover_workstreams()
        return {
            "count": len(ws),
            "workstreams": ws,
            "constitutional_metadata": get_constitutional_metadata(read_only=True, external_actions=0),
        }

    @app.get("/api/pages")
    def api_pages() -> dict[str, Any]:
        if snapshot_provider is not None:
            snap = _get_wire_snapshot()
            pages = snap["pages"]
        else:
            pages = normalize_pages_for_wire(discover_pages())
        return {
            "count": len(pages),
            "pages": pages,
            "constitutional_metadata": get_constitutional_metadata(read_only=True, external_actions=0),
        }

    @app.get("/api/decks")
    def api_decks() -> dict[str, Any]:
        decks = discover_decks()
        return {
            **decks,
            "constitutional_metadata": get_constitutional_metadata(read_only=True, external_actions=0),
        }

    @app.get("/api/units")
    def api_units() -> dict[str, Any]:
        units = discover_os_units()
        return {
            **units,
            "constitutional_metadata": get_constitutional_metadata(read_only=True, external_actions=0),
        }

    @app.post("/api/launch")
    async def api_launch(request: Request) -> JSONResponse:
        meta = get_constitutional_metadata(read_only=True, external_actions=0)
        try:
            raw_body = await request.body()
            payload = json.loads(raw_body.decode("utf-8"))
        except (UnicodeDecodeError, ValueError, json.JSONDecodeError):
            return JSONResponse(
                status_code=400,
                content={
                    "ok": False,
                    "error": "Malformed JSON request body",
                    "constitutional_metadata": meta,
                },
            )

        if not isinstance(payload, dict):
            return JSONResponse(
                status_code=400,
                content={
                    "ok": False,
                    "error": "JSON body must be an object",
                    "constitutional_metadata": meta,
                },
            )

        target_id = payload.get("target_id")
        dry_run = payload.get("dry_run", True)
        workdir = payload.get("workdir")

        if not isinstance(dry_run, bool):
            return JSONResponse(
                status_code=422,
                content={
                    "ok": False,
                    "error": "dry_run must be a boolean",
                    "constitutional_metadata": meta,
                },
            )

        try:
            result = execute_launch(target_id, dry_run=dry_run, workdir=workdir)
        except LaunchValidationError as exc:
            return JSONResponse(
                status_code=400,
                content={
                    "ok": False,
                    "error": str(exc),
                    "constitutional_metadata": meta,
                },
            )
        except UnknownLaunchTargetError as exc:
            return JSONResponse(
                status_code=404,
                content={
                    "ok": False,
                    "error": str(exc),
                    "constitutional_metadata": meta,
                },
            )

        status_code = 200 if result.get("ok") else 503
        return JSONResponse(status_code=status_code, content=result)

    @app.get("/view/local")
    def view_local(request: Request, path: str | None = None) -> Response:
        raw_query = request.url.query
        code, message, resolved = _validate_view_local_path(raw_query, path)
        if code != 200 or resolved is None:
            return JSONResponse(
                status_code=code,
                content={
                    "ok": False,
                    "error": message,
                    "constitutional_metadata": get_constitutional_metadata(read_only=True, external_actions=0),
                },
            )
        try:
            content_bytes = resolved.read_bytes()
        except OSError as exc:
            return JSONResponse(
                status_code=404,
                content={
                    "ok": False,
                    "error": f"Unable to read HTML document: {exc}",
                    "constitutional_metadata": get_constitutional_metadata(read_only=True, external_actions=0),
                },
            )
        return Response(content=content_bytes, media_type="text/html; charset=utf-8")

    return app


def run_server(host: str = "127.0.0.1", port: int = 8790) -> int:
    """Validate loopback address, verify port availability, and run Uvicorn cleanly."""
    import uvicorn

    cleaned_host, port_num = validate_bind_address(host, port)
    check_port_available(cleaned_host, port_num)

    app = create_app()
    config = uvicorn.Config(
        app,
        host=cleaned_host,
        port=port_num,
        log_level="warning",
        access_log=False,
        timeout_graceful_shutdown=2,
    )
    server = uvicorn.Server(config)
    server.run()
    if not server.started:
        return 1
    return 0


__all__ = [
    "check_port_available",
    "create_app",
    "run_server",
    "validate_bind_address",
]
