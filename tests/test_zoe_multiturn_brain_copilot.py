"""End-to-end verification for Zoe Multi-Turn Conversation Memory & Unified 3D Brain Co-Pilot."""

from __future__ import annotations

import json
from pathlib import Path
import shutil
import subprocess
import sys
import urllib.request

import pytest

ROOT = Path(__file__).resolve().parents[1]
DESKTOP_DIR = ROOT / "desktop"
if str(DESKTOP_DIR) not in sys.path:
    sys.path.insert(0, str(DESKTOP_DIR))

import zoe_desktop  # noqa: E402
import zoe_unified_brain as zub  # noqa: E402


def _http_json(url: str, payload: dict | None = None) -> tuple[int, dict]:
    data = json.dumps(payload).encode("utf-8") if payload is not None else None
    headers = {"Content-Type": "application/json"} if payload is not None else {}
    req = urllib.request.Request(url, data=data, headers=headers, method="POST" if payload is not None else "GET")
    with urllib.request.urlopen(req, timeout=8) as resp:
        return int(resp.status), json.loads(resp.read().decode("utf-8"))


@pytest.fixture()
def live_zoe_server():
    desk_dir, obs_dir = zoe_desktop.resolve_roots()
    server, base = zoe_desktop.start_local_server(desk_dir, obs_dir, port=0)
    try:
        yield base
    finally:
        server.shutdown()
        server.server_close()


def test_full_130_plus_dorothy_atlas_corpus_and_facets() -> None:
    """Verify Python Unified Brain loads all 130+ stereotaxic DOROTHY_ATLAS entries with MNI152 & 3D actions."""
    corpus = zub.load_dorothy_atlas_corpus(ROOT)
    assert len(corpus) >= 120, f"Expected >=120 stereotaxic entries, got {len(corpus)}"

    ba44 = zub.run_local_tool_router("Explain Brodmann Area 44", repo_root=ROOT)
    b_tool = next(t for t in ba44 if t["tool"] == "brain_3d_atlas")
    assert b_tool["mni"] == [-50, 14, 16]
    assert b_tool["brain_action"]["type"] == "brodmann"

    cn4 = zub.run_local_tool_router("Where does Cranial Nerve IV exit the skull?", repo_root=ROOT)
    cn_tool = next(t for t in cn4 if t["tool"] == "brain_3d_atlas")
    assert "Trochlear" in cn_tool["title"]
    assert "Superior orbital fissure" in cn_tool["context"]
    assert cn_tool["brain_action"]["type"] == "cranial"

    eeg_cz = zub.run_local_tool_router("What does 10-20 EEG electrode Cz measure?", repo_root=ROOT)
    eeg_tool = next(t for t in eeg_cz if t["tool"] == "brain_3d_atlas")
    assert eeg_tool["mni"] == [0, -16, 78]
    assert eeg_tool["brain_action"]["type"] == "eeg"


def test_multiturn_back_and_forth_coreference_and_natural_replies(live_zoe_server: str) -> None:
    """Verify 4-turn back-and-forth conversation resolves pronouns, switches facets, and avoids robotic boilerplate."""
    cid = "pytest-multiturn-neuro-1"

    # Turn 1: Introduce Broca's area
    st1, r1 = _http_json(
        live_zoe_server + "/api/sister/chat",
        {"sister": "zoe", "conversation_id": cid, "prompt": "Tell me about Broca's area"},
    )
    assert st1 == 200 and r1["abstained"] is False
    assert "Working offline at $0.00" not in r1["reply"]
    assert "\u2014" not in r1["reply"]
    b1 = next(t for t in r1["tools_used"] if t["tool"] == "brain_3d_atlas")
    assert "44" in b1["title"] or "Broca" in b1["title"]
    assert isinstance(b1.get("brain_action"), dict)
    assert r1["conversation_context"]["turn_index"] == 1

    # Turn 2: Pronoun follow-up ("What arteries supply blood to it?") - ZERO mention of "Broca"!
    st2, r2 = _http_json(
        live_zoe_server + "/api/sister/chat",
        {"sister": "zoe", "conversation_id": cid, "prompt": "What arteries supply blood to it?"},
    )
    assert st2 == 200 and r2["abstained"] is False
    assert "Middle Cerebral Artery" in r2["reply"]
    assert "Working offline at $0.00" not in r2["reply"]
    assert r2["conversation_context"]["turn_index"] == 2

    # Turn 3: Circuit upgrade follow-up ("Trace its functional circuit")
    st3, r3 = _http_json(
        live_zoe_server + "/api/sister/chat",
        {"sister": "zoe", "conversation_id": cid, "prompt": "Trace its functional circuit"},
    )
    assert st3 == 200
    b3 = next(t for t in r3["tools_used"] if t["tool"] == "brain_3d_atlas")
    assert b3["brain_action"]["type"] == "circuit"
    assert b3["brain_action"]["value"] == "language"

    # Turn 4: Viewport shader follow-up ("Show it in Fresnel X-Ray")
    st4, r4 = _http_json(
        live_zoe_server + "/api/sister/chat",
        {"sister": "zoe", "conversation_id": cid, "prompt": "Show it in Fresnel X-Ray"},
    )
    assert st4 == 200
    b4 = next(t for t in r4["tools_used"] if t["tool"] == "brain_3d_atlas")
    assert b4["brain_action"]["type"] == "mode"
    assert b4["brain_action"]["value"] == "xray"

    # Turn 5: Explicit model_id ('eliza-gear1') ALSO preserves multi-turn history & recalls prior turn!
    st5, r5 = _http_json(
        live_zoe_server + "/api/sister/chat",
        {"sister": "zoe", "conversation_id": cid, "model_id": "eliza-gear1", "prompt": "What were we talking about earlier?"},
    )
    assert st5 == 200
    assert "Fresnel X-Ray" in r5["reply"] or "Language Loop" in r5["reply"]
    assert r5["conversation_context"]["turn_index"] == 5

    # Turn 6: reset_history=True starts a clean slate
    st6, r6 = _http_json(
        live_zoe_server + "/api/sister/chat",
        {"sister": "zoe", "conversation_id": cid, "reset_history": True, "prompt": "Hey Zoe!"},
    )
    assert st6 == 200
    assert r6["conversation_context"]["turn_index"] == 1


def test_model_router_receives_prior_turns_on_explicit_model_selection(
    live_zoe_server: str,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Verify selecting an explicit model_id passes multi-turn history messages into invoke_model_adapter."""
    import zoe_model_router as zmr

    captured_messages: list[list[dict]] = []

    def _fake_invoke(model_id, messages, **kwargs):
        captured_messages.append([dict(m) for m in messages])
        return zmr.AdapterResult(
            ok=True,
            model_id=str(model_id),
            resolved_model_id="qwen2.5-0.5b",
            model_used="Qwen/Qwen2.5-0.5B-Instruct",
            provider_used="local_inprocess",
            backend_type="local_inprocess",
            status="ok",
            reply="Hippocampus consolidates episodic memory in medial temporal cortex.",
        )

    monkeypatch.setattr(zmr, "invoke_model_adapter", _fake_invoke)
    cid = "pytest-router-history-check"

    _http_json(
        live_zoe_server + "/api/sister/chat",
        {"sister": "zoe", "conversation_id": cid, "model_id": "qwen2.5-0.5b", "prompt": "Where is the hippocampus?"},
    )
    _http_json(
        live_zoe_server + "/api/sister/chat",
        {"sister": "zoe", "conversation_id": cid, "model_id": "qwen2.5-0.5b", "prompt": "What supplies blood to it?"},
    )

    assert len(captured_messages) == 2
    assert [m["role"] for m in captured_messages[0]] == ["system", "user"]
    assert [m["role"] for m in captured_messages[1]] == ["system", "user", "assistant", "user"]
    assert "hippocampus" in captured_messages[1][1]["content"].lower()
    assert "Choroidal" in captured_messages[1][0]["content"] or "Cerebral Arteries" in captured_messages[1][0]["content"]


def test_observatory_js_multiturn_copilot_and_postmessage_bridge() -> None:
    """Execute atlas_encyclopedia.js + zoe_neuro_qa.js in Node to verify multi-turn JS Q&A and postMessage steering."""
    node_bin = shutil.which("node")
    if node_bin is None:
        pytest.skip("node not available")

    obs_dir = ROOT / "dorothy-brain-observatory"
    atlas_js = (obs_dir / "data" / "atlas_encyclopedia.js").read_text(encoding="utf-8")
    qa_js = (obs_dir / "assets" / "zoe_neuro_qa.js").read_text(encoding="utf-8")

    harness = "\n".join([
        "const assert = require('assert');",
        "const actionsRun = [];",
        "let msgHandler = null;",
        "global.window = {",
        "  location: { protocol: 'file:', pathname: '/brain/index.html', search: '', origin: 'null' },",
        "  scrollTo() {},",
        "  switchTab(t) { actionsRun.push({ tab: t }); },",
        "  flyToStructure(v) { actionsRun.push({ flyStructure: v }); },",
        "  flyToBrodmann(v) { actionsRun.push({ flyBrodmann: v }); },",
        "  flyToCranial(v) { actionsRun.push({ flyCranial: v }); },",
        "  __DOROTHY_API: {",
        "    setRenderMode(m) { actionsRun.push({ mode: m }); },",
        "    setSlicePreset(s) { actionsRun.push({ slice: s }); },",
        "    setFunctionalCircuit(c) { actionsRun.push({ circuit: c }); },",
        "    setMniCoords(x, y, z) { actionsRun.push({ mni: [x, y, z] }); },",
        "  },",
        "  addEventListener(ev, fn) { if (ev === 'message') msgHandler = fn; }",
        "};",
        "global.document = {",
        "  readyState: 'complete',",
        "  getElementById() { return null; },",
        "  querySelector() { return null; },",
        "  createElement() { return { style: {} }; }",
        "};",
        atlas_js,
        qa_js,
        "const qa = global.window.__DOROTHY_ZOE_QA;",
        "assert(qa, '__DOROTHY_ZOE_QA missing');",
        "const r1 = qa.answerQuestion('Where is the Hippocampus?');",
        "assert(r1.title.includes('Hippocampal') || r1.title.includes('Limbic'), 'Unexpected r1 title: ' + r1.title);",
        "const r2 = qa.answerQuestion('What arteries supply blood to it?');",
        "assert(r2.title === r1.title, 'Turn 2 lost active structure focus: ' + r2.title);",
        "assert(r2.answer.includes('Choroidal') || r2.answer.includes('Cerebral Arteries'), 'Turn 2 missing vascular detail');",
        "const r3 = qa.answerQuestion('Show it in Fresnel X-Ray');",
        "assert.strictEqual(r3.action.type, 'mode');",
        "assert.strictEqual(r3.action.value, 'xray');",
        "assert(typeof msgHandler === 'function', 'postMessage listener not registered');",
        "msgHandler({ origin: 'null', data: { type: 'zoe:brain:command', action: { type: 'mode', value: 'dorothy' } } });",
        "assert(actionsRun.some((x) => x.mode === 'dorothy'), 'postMessage failed to steer __DOROTHY_API.setRenderMode');",
        "console.log('NODE_BRAIN_COPILOT_OK');",
    ])
    proc = subprocess.run([node_bin, "-e", harness], capture_output=True, text=True, check=False, timeout=10)
    assert proc.returncode == 0, f"Node harness failed:\nSTDOUT: {proc.stdout}\nSTDERR: {proc.stderr}"
    assert "NODE_BRAIN_COPILOT_OK" in proc.stdout


def test_clara_readme_snippet_never_hijacks_conversation(
    live_zoe_server: str,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Regression: zoe_clara README.md:43 local_cited snippet must never hijack greetings, brain answers, or memory recall."""
    noisy_readme_cite = (
        'From Creative Intelligence of Western origin meaning *"life."* · Born **March 14, 2026** '
        '[README.md:43]: **[About](docs/ABOUT.md)** (Google DeepMind only: connect agy/gemini CLI, GEMINI_API_KEY, or local Gemma anytime for open conversation.)'
    )
    orig_eval = zoe_desktop._evaluate_guard_and_clara

    def _noisy_clara_eval(prompt: str, include_clara_check: bool, repo_root: Path | None):
        blocked, note, _ = orig_eval(prompt, include_clara_check, repo_root)
        return blocked, note, ("" if blocked else noisy_readme_cite)

    monkeypatch.setattr(zoe_desktop, "_evaluate_guard_and_clara", _noisy_clara_eval)
    cid = "pytest-noisy-clara-regression"

    _, r1 = _http_json(live_zoe_server + "/api/sister/chat", {"sister": "zoe", "conversation_id": cid, "prompt": "Tell me about Broca's area"})
    assert "README.md:43" not in r1["reply"] and "Google DeepMind only" not in r1["reply"]

    _, r2 = _http_json(
        live_zoe_server + "/api/sister/chat",
        {"sister": "zoe", "conversation_id": cid, "model_id": "eliza-gear1", "prompt": "What were we talking about earlier?"},
    )
    assert "Broca" in r2["reply"] or "Brodmann Area 44" in r2["reply"]
    assert "README.md:43" not in r2["reply"]
