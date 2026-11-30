"""Modular E2E helpers for Honeycomb isolation, synthetic transcripts, gateways, and rendering."""

from __future__ import annotations

import hashlib
import importlib.util
import json
import os
from pathlib import Path
import re
import subprocess
from typing import Any, Mapping, Sequence
import uuid

from .conftest import (
    HONEYCOMB_SCRIPT,
    PPTX_DELIVERABLE_PATH,
    PYTHON_BIN,
    REPO_ROOT,
    STEM_ROUTER_SCRIPT,
    TEAMWORK_DOC_PATH,
    TITLE_SH_SCRIPT,
    monorepo_env,
)


def run_honeycomb(
    args: Sequence[str],
    env: Mapping[str, str],
    *,
    cwd: Path | None = None,
    timeout: int = 30,
) -> subprocess.CompletedProcess[str]:
    """Execute honeycomb.py in an isolated HOME subprocess."""
    assert HONEYCOMB_SCRIPT.is_file(), f"Missing honeycomb.py at {HONEYCOMB_SCRIPT}"
    return subprocess.run(
        [PYTHON_BIN, str(HONEYCOMB_SCRIPT), *args],
        cwd=str(cwd or REPO_ROOT),
        env=dict(env),
        capture_output=True,
        text=True,
        timeout=timeout,
        check=False,
    )


def run_title_sh(
    stdin_payload: Mapping[str, Any] | str,
    env: Mapping[str, str],
    *,
    timeout: int = 20,
) -> subprocess.CompletedProcess[str]:
    """Execute title.sh via Python interpreter with JSON/raw stdin in isolated HOME."""
    assert TITLE_SH_SCRIPT.is_file(), f"Missing title.sh at {TITLE_SH_SCRIPT}"
    raw_in = stdin_payload if isinstance(stdin_payload, str) else json.dumps(stdin_payload)
    return subprocess.run(
        [PYTHON_BIN, str(TITLE_SH_SCRIPT)],
        input=raw_in,
        env=dict(env),
        capture_output=True,
        text=True,
        timeout=timeout,
        check=False,
    )


def run_stem_router(
    args: Sequence[str],
    env: Mapping[str, str] | None = None,
    *,
    timeout: int = 30,
) -> subprocess.CompletedProcess[str]:
    """Execute zoe_stem_router.py CLI in subprocess."""
    assert STEM_ROUTER_SCRIPT.is_file(), f"Missing zoe_stem_router.py at {STEM_ROUTER_SCRIPT}"
    run_env = dict(env) if env is not None else monorepo_env()
    return subprocess.run(
        [PYTHON_BIN, str(STEM_ROUTER_SCRIPT), *args],
        cwd=str(REPO_ROOT),
        env=run_env,
        capture_output=True,
        text=True,
        timeout=timeout,
        check=False,
    )


def run_unified_cli(
    args: Sequence[str],
    env: Mapping[str, str] | None = None,
    *,
    timeout: int = 30,
) -> subprocess.CompletedProcess[str]:
    """Execute guiai.gem.unified_cli via PYTHON_BIN."""
    run_env = dict(env) if env is not None else monorepo_env()
    return subprocess.run(
        [PYTHON_BIN, "-m", "guiai.gem.unified_cli", *args],
        cwd=str(REPO_ROOT),
        env=run_env,
        capture_output=True,
        text=True,
        timeout=timeout,
        check=False,
    )


def make_synthetic_room(
    title: str,
    *,
    sister: str = "zoe",
    color: str = "pink",
    emoji: str = "🌺",
    mood: str = "roundtable",
    cid: str | None = None,
) -> dict[str, Any]:
    """Create a synthetic Honeycomb room dict with a fresh uuid4 conversation_id."""
    return {
        "conversation_id": cid or str(uuid.uuid4()),
        "title": title,
        "sister": sister,
        "color": color,
        "emoji": emoji,
        "mood": mood,
        "sound": "",
        "font_size": None,
        "flair": [],
        "extra": {},
        "capsule": None,
    }


def seed_synthetic_honeycomb_registry(
    fake_home: Path,
    rooms: Mapping[str, dict[str, Any]] | None = None,
    *,
    roundtables: Mapping[str, dict[str, Any]] | None = None,
) -> Path:
    """Seed fake_home/.gemini/config/honeycomb_rooms.json with synthetic UUID rooms only."""
    cfg_dir = fake_home / ".gemini" / "config"
    cfg_dir.mkdir(parents=True, exist_ok=True)
    reg_path = cfg_dir / "honeycomb_rooms.json"
    default_rooms = rooms or {
        "alpha_zoe": make_synthetic_room("ALPHA ZOE HUB", sister="zoe", color="pink", emoji="🌺"),
        "beta_mono": make_synthetic_room("BETA MONO AUDIT", sister="mono", color="blue", emoji="🔍"),
        "gamma_sage": make_synthetic_room("GAMMA SAGE PROOFS", sister="sage", color="purple", emoji="🦉"),
    }
    payload = {
        "version": 1,
        "rooms": dict(default_rooms),
        "roundtables": dict(roundtables or {}),
    }
    reg_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    return reg_path


def load_fake_honeycomb_registry(fake_home: Path) -> dict[str, Any]:
    """Read fake_home honeycomb_rooms.json."""
    reg_path = fake_home / ".gemini" / "config" / "honeycomb_rooms.json"
    return json.loads(reg_path.read_text(encoding="utf-8"))


def seed_synthetic_transcript(
    fake_home: Path,
    cid: str,
    user_text: str,
    reply_text: str,
) -> Path:
    """Write a synthetic Antigravity transcript.jsonl inside fake_home."""
    log_dir = fake_home / ".gemini" / "antigravity-cli" / "brain" / cid / ".system_generated" / "logs"
    log_dir.mkdir(parents=True, exist_ok=True)
    transcript = log_dir / "transcript.jsonl"
    events = [
        {"type": "USER_INPUT", "source": "USER_EXPLICIT", "content": f"<USER_REQUEST>{user_text}</USER_REQUEST>"},
        {"type": "PLANNER_RESPONSE", "content": reply_text},
    ]
    transcript.write_text("\n".join(json.dumps(e) for e in events) + "\n", encoding="utf-8")
    return transcript


def load_honeycomb_module_isolated(fake_home: Path) -> Any:
    """Load honeycomb.py into an isolated module namespace bound to fake_home."""
    os.environ["HOME"] = str(fake_home)
    spec = importlib.util.spec_from_file_location(f"honeycomb_iso_{uuid.uuid4().hex[:8]}", HONEYCOMB_SCRIPT)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class SyntheticTeamGateway:
    """Deterministic local gateway for exercising CollaborationBridge consult/team paths."""

    def __init__(self, agent_id: str = "kimi", *, available: bool = True) -> None:
        self.agent_id = agent_id
        self.available = available
        self.invocations: list[dict[str, Any]] = []

    def list(self) -> list[dict[str, Any]]:
        """Return synthetic owner-connected agent descriptor."""
        return [
            {
                "id": self.agent_id,
                "enabled": self.available,
                "owner": True,
                "executable_available": self.available,
                "credential_configured": self.available,
            },
            {
                "id": "sage",
                "enabled": self.available,
                "owner": True,
                "executable_available": self.available,
                "credential_configured": self.available,
            },
        ]

    def invoke(self, agent_id: str, prompt: str, *, timeout: int = 60) -> dict[str, Any]:
        """Return deterministic local advisory synthesis without network I/O."""
        self.invocations.append({"agent_id": agent_id, "prompt_len": len(prompt), "timeout": timeout})
        reply = f"[{agent_id}] Advisory review recorded for bounded evidence ({len(prompt)} chars)."
        digest = hashlib.sha256(reply.encode("utf-8")).hexdigest()
        return {"succeeded": True, "content": reply, "audit_hash": digest}


def sha256_file(path: Path) -> str:
    """Return lowercase SHA-256 hex digest of a file."""
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def compute_builtin_tree_digest(builtin_dir: Path) -> str:
    """Recompute sorted manifest-content aggregate SHA-256 matching Explorer 2 baseline."""
    rel_paths: list[tuple[str, Path]] = []
    for p in builtin_dir.rglob("*"):
        if p.is_file() and p.name not in {".checksum", ".manifest"}:
            rel = "./" + p.relative_to(builtin_dir).as_posix()
            rel_paths.append((rel, p))
    rel_paths.sort(key=lambda item: item[0].encode("utf-8"))
    lines = [f"{sha256_file(p)}  {rel}\n" for rel, p in rel_paths]
    return hashlib.sha256("".join(lines).encode("utf-8")).hexdigest()


def extract_pptx_slide_texts(pptx_path: Path) -> list[str]:
    """Open .pptx via python-pptx and return concatenated text per slide."""
    from pptx import Presentation

    prs = Presentation(str(pptx_path))
    slides_text: list[str] = []
    for slide in prs.slides:
        parts: list[str] = []
        for shape in slide.shapes:
            if getattr(shape, "has_text_frame", False):
                parts.append(shape.text_frame.text)
            if getattr(shape, "has_table", False):
                for row in shape.table.rows:
                    parts.extend(cell.text for cell in row.cells)
        slides_text.append("\n".join(parts))
    return slides_text


def render_pptx_to_pngs(pptx_path: Path, out_dir: Path, *, dpi: int = 100) -> list[Path]:
    """Convert .pptx -> PDF -> PNGs inside out_dir using isolated LibreOffice profile."""
    out_dir.mkdir(parents=True, exist_ok=True)
    lo_profile = out_dir / "lo_profile"
    lo_profile.mkdir(parents=True, exist_ok=True)
    lo_cmd = [
        "libreoffice",
        "--headless",
        f"-env:UserInstallation=file://{lo_profile}",
        "--convert-to",
        "pdf",
        "--outdir",
        str(out_dir),
        str(pptx_path),
    ]
    res_pdf = subprocess.run(lo_cmd, capture_output=True, text=True, timeout=120, check=False)
    assert res_pdf.returncode == 0, f"LibreOffice PDF export failed: {res_pdf.stderr}"
    pdf_path = out_dir / f"{pptx_path.stem}.pdf"
    assert pdf_path.is_file() and pdf_path.stat().st_size > 0, f"Missing PDF at {pdf_path}"
    png_prefix = out_dir / "slide"
    res_png = subprocess.run(
        ["pdftoppm", "-png", "-r", str(dpi), str(pdf_path), str(png_prefix)],
        capture_output=True,
        text=True,
        timeout=120,
        check=False,
    )
    assert res_png.returncode == 0, f"pdftoppm PNG render failed: {res_png.stderr}"
    return sorted(out_dir.glob("slide-*.png"))


def read_deliverable_texts() -> tuple[str, str]:
    """Read TEAMWORK-IMPROVEMENTS.md and extracted .pptx slide texts separately."""
    assert TEAMWORK_DOC_PATH.is_file(), f"Missing {TEAMWORK_DOC_PATH}"
    assert PPTX_DELIVERABLE_PATH.is_file(), f"Missing deliverable {PPTX_DELIVERABLE_PATH}"
    doc_text = TEAMWORK_DOC_PATH.read_text(encoding="utf-8")
    pptx_text = "\n".join(extract_pptx_slide_texts(PPTX_DELIVERABLE_PATH))
    return doc_text, pptx_text


def assert_constitutional_deliverable_texts(
    doc_text: str,
    pptx_text: str,
    *,
    require_cost_and_actions: bool = False,
) -> None:
    """Assert both doc and .pptx explicitly state constitutional honesty invariants."""
    for label, raw in (("doc", doc_text), ("pptx", pptx_text)):
        low = raw.lower()
        assert not re.search(r"sentience_claimed\s*[:=]\s*true\b", low), f"Forbidden sentience=true in {label}"
        assert not re.search(r"l5_agi_qualified\s*[:=]\s*true\b", low), f"Forbidden l5_agi=true in {label}"
        assert re.search(r"sentience_claimed\s*[:=]\s*false\b|\bnot\s+sentient\b", low), (
            f"Missing explicit non-sentience invariant in {label}"
        )
        assert re.search(r"l5_agi_qualified\s*[:=]\s*false\b|\bnot\s+l5\b", low), (
            f"Missing explicit non-L5 invariant in {label}"
        )
        if require_cost_and_actions:
            assert re.search(r"external_actions\s*[:=]\s*0\b|\b0\s+external\s+actions?\b", low), (
                f"Missing external_actions=0 invariant in {label}"
            )
            assert "$0.00" in low or re.search(r"cloud_cost_usd\s*[:=]\s*0(?:\.0+)?\b|\b0\s+tokens?\b", low), (
                f"Missing $0.00 / zero-cost invariant in {label}"
            )
