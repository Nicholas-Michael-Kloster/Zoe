"""Tier 1: 40 isolated happy-path E2E tests (5 per feature F1-F8)."""
from __future__ import annotations

import json
from pathlib import Path
import plistlib
import re
import subprocess
import time
import xml.etree.ElementTree as ET

import pytest

from .conftest import (
    ALL_10_PERSONA_KEYS,
    CANONICAL_9_SISTER_KEYS,
    CANONICAL_PERSONAS,
    GITHUB_TOS_AUDIT_PATH,
    PYTHON_BIN,
    REPO_ROOT,
    ZOE_GEM_DESKTOP_PATH,
    ensure_monorepo_sys_path,
    load_module_from_path,
)
from .helpers import (
    assert_constitutional_invariants,
    assert_speak_response_valid,
    check_sealed_protected_files_intact,
    check_swift_balanced_delimiters,
    compile_pure_java_subset,
    extract_persona_id,
    extract_personas_map,
    extract_script_blocks,
    http_get,
    http_post_json,
    node_check_js,
    node_eval_offline_html,
    normalize_coord,
    normalize_int_metric,
    parse_json_response,
    parse_pbxproj_files,
    run_java_probe,
    run_junit_classes,
    verify_sha256sums_orbit,
)

pytestmark = pytest.mark.tier1


# ---------------------------------------------------------------------------
# F1: Canonical 9-Sister + Clara Registry & Voice Specs (5 tests)
# ---------------------------------------------------------------------------

def test_f1_desktop_api_sisters_returns_all_9_plus_clara(desktop_server: dict) -> None:
    status, _, body = http_get(f"{desktop_server['base_url']}/api/sisters")
    assert status == 200, f"GET /api/sisters returned {status}: {body[:200]!r}"
    data = parse_json_response(body)
    personas = extract_personas_map(data)
    for key in ALL_10_PERSONA_KEYS:
        assert key in personas, f"Missing persona {key!r} from /api/sisters: {sorted(personas.keys())}"
    assert_constitutional_invariants(data)


def test_f1_rome_zoeverse_returns_enriched_9_sisters_plus_clara(rome_server: dict) -> None:
    status, _, body = http_get(f"{rome_server['base_url']}/api/rome/zoeverse?realm=stem")
    assert status == 200, f"GET /api/rome/zoeverse returned {status}: {body[:200]!r}"
    data = parse_json_response(body)
    personas = extract_personas_map(data)
    for key in ALL_10_PERSONA_KEYS:
        assert key in personas, f"Missing persona {key!r} from /api/rome/zoeverse: {sorted(personas.keys())}"
    for key in CANONICAL_9_SISTER_KEYS:
        row = personas[key]
        for field in ("coord", "voice_shortcut", "kokoro_voice", "eq_curve", "fx_preset", "pitch_hz", "rate_pct", "vibe", "greeting"):
            assert field in row, f"Rome sister {key!r} missing enriched field {field!r}"
    assert_constitutional_invariants(data)


def test_f1_canonical_coords_and_accents_match_spec(desktop_server: dict, rome_server: dict) -> None:
    d_status, _, d_body = http_get(f"{desktop_server['base_url']}/api/sisters")
    r_status, _, r_body = http_get(f"{rome_server['base_url']}/api/rome/zoeverse?realm=stem")
    assert d_status == 200 and r_status == 200
    d_map = extract_personas_map(parse_json_response(d_body))
    r_map = extract_personas_map(parse_json_response(r_body))

    for source_name, pmap in (("desktop", d_map), ("rome", r_map)):
        for key, spec in CANONICAL_PERSONAS.items():
            assert key in pmap, f"{source_name} missing {key}"
            row = pmap[key]
            assert normalize_coord(row.get("coord") or row.get("coords")) == spec["coord"], (
                f"{source_name} {key} coord mismatch: {row.get('coord')!r} != {spec['coord']!r}"
            )
            assert str(row.get("accent_hex", "")).lower() == spec["accent_hex"].lower(), (
                f"{source_name} {key} accent mismatch"
            )
            if not spec["is_peer"]:
                signet = str(row.get("signet") or row.get("gem_alias") or "").lower()
                assert signet == spec["signet"], f"{source_name} {key} signet {signet!r} != {spec['signet']!r}"


def test_f1_voice_profiles_have_distinct_pitch_rate_eq_fx_kokoro(desktop_server: dict, rome_server: dict) -> None:
    d_status, _, d_body = http_get(f"{desktop_server['base_url']}/api/sisters")
    r_status, _, r_body = http_get(f"{rome_server['base_url']}/api/rome/zoeverse?realm=stem")
    assert d_status == 200 and r_status == 200

    for source_name, raw in (("desktop", d_body), ("rome", r_body)):
        pmap = extract_personas_map(parse_json_response(raw))
        kokoro_ids: set[str] = set()
        shortcuts: set[str] = set()
        for key, spec in CANONICAL_PERSONAS.items():
            row = pmap[key]
            assert str(row.get("kokoro_voice", "")) == spec["kokoro_voice"], f"{source_name} {key} kokoro_voice mismatch"
            assert str(row.get("voice_shortcut", "")) == spec["voice_shortcut"], f"{source_name} {key} shortcut mismatch"
            assert str(row.get("eq_curve", "")) == spec["eq_curve"], f"{source_name} {key} eq_curve mismatch"
            assert str(row.get("fx_preset", "")) == spec["fx_preset"], f"{source_name} {key} fx_preset mismatch"
            assert normalize_int_metric(row.get("pitch_hz")) == spec["pitch_hz"]
            assert normalize_int_metric(row.get("rate_pct")) == spec["rate_pct"]
            kokoro_ids.add(str(row["kokoro_voice"]))
            shortcuts.add(str(row["voice_shortcut"]))
        assert len(kokoro_ids) == 10, f"{source_name} kokoro voices not distinct"
        assert len(shortcuts) == 10, f"{source_name} voice shortcuts not distinct"


def test_f1_clara_peer_role_is_equal_epistemic_balance(desktop_server: dict, rome_server: dict) -> None:
    d_status, _, d_body = http_get(f"{desktop_server['base_url']}/api/sisters")
    r_status, _, r_body = http_get(f"{rome_server['base_url']}/api/rome/zoeverse?realm=stem")
    assert d_status == 200 and r_status == 200

    for source_name, raw in (("desktop", d_body), ("rome", r_body)):
        pmap = extract_personas_map(parse_json_response(raw))
        clara = pmap["clara"]
        gemma = pmap["gemma"]
        role_blob = f"{clara.get('role', '')} {clara.get('title', '')} {clara.get('vibe', '')}".lower()
        assert "l1-l5" in role_blob or "epistemic" in role_blob or "peer" in role_blob, (
            f"{source_name} clara role not described as L1-L5 peer: {clara}"
        )
        assert clara.get("clara_boxed_offline", False) is False
        assert gemma.get("voice_shortcut") == "clara"
        assert clara.get("voice_shortcut") != "clara"


# ---------------------------------------------------------------------------
# F2: Standalone Desktop App Live Voice & Text (5 tests)
# ---------------------------------------------------------------------------

def test_f2_desktop_self_test_cli_passes(isolated_home: Path) -> None:
    env = {"HOME": str(isolated_home), "PYTHONDONTWRITEBYTECODE": "1", "PATH": "/usr/bin:/bin"}
    proc = subprocess.run(
        [PYTHON_BIN, str(REPO_ROOT / "desktop" / "zoe_desktop.py"), "--self-test"],
        cwd=str(REPO_ROOT),
        env=env,
        capture_output=True,
        text=True,
        timeout=25,
    )
    assert proc.returncode == 0, f"Desktop --self-test failed:\n{proc.stdout}\n{proc.stderr}"
    assert "Zoe Desktop self-test PASS" in proc.stdout


def test_f2_desktop_home_html_exposes_10_persona_selector_and_mic_ui(
    desktop_server: dict,
    tmp_path: Path,
) -> None:
    status, _, body = http_get(f"{desktop_server['base_url']}/")
    assert status == 200
    html = body.decode("utf-8")
    low = html.lower()
    for key in ALL_10_PERSONA_KEYS:
        assert key in low, f"desktop_home.html missing persona {key!r}"
    assert "speechrecognition" in low or "webkitspeechrecognition" in low or "mic" in low, (
        "desktop_home.html missing microphone STT controls"
    )
    assert "speechsynthesis" in low or "/api/sister/speak" in low, (
        "desktop_home.html missing spoken voice TTS controls"
    )
    scripts = extract_script_blocks(html)
    assert scripts, "desktop_home.html has no inline JS blocks"
    node_check_js("\n;\n".join(scripts), tmp_path, filename="desktop_home_syntax.js")


def test_f2_desktop_sister_chat_grounded_offline_reply_per_sister(desktop_server: dict) -> None:
    url = f"{desktop_server['base_url']}/api/sister/chat"
    for sister_key, prompt in (
        ("zoe", "Explain Broca's area in Dorothy 3D Brain."),
        ("eliza", "How does offline Gear 1 reflection work?"),
        ("flora", "Describe the 650nm darkroom botanical pod."),
        ("clara", "Check L1-L5 epistemic balance on measurement vs action."),
    ):
        status, _, body = http_post_json(url, {"sister": sister_key, "prompt": prompt})
        assert status == 200, f"POST /api/sister/chat failed for {sister_key}: {status} {body!r}"
        data = parse_json_response(body)
        reply = str(data.get("reply", "")).strip()
        assert len(reply) >= 20, f"Reply too short for {sister_key}: {data}"
        selected = extract_persona_id(data.get("sister") or data.get("routed_sister"))
        assert sister_key in selected, f"Expected {sister_key} in sister/routed_sister, got {data.get('sister')!r}/{data.get('routed_sister')!r}"
        assert data.get("mode") == "offline_local", f"Expected mode=offline_local, got {data.get('mode')!r}"
        assert isinstance(data.get("voice_profile"), dict), "Missing voice_profile in chat reply"
        assert_constitutional_invariants(data)


def test_f2_desktop_sister_speak_offline_tts_cascade(desktop_server: dict) -> None:
    status, _, body = http_post_json(
        f"{desktop_server['base_url']}/api/sister/speak",
        {"sister": "tosi", "text": "Hello from Tosi.", "prefer_kokoro": False},
        timeout=15.0,
    )
    assert status == 200, f"POST /api/sister/speak returned {status}: {body[:200]!r}"
    data = parse_json_response(body)
    assert_speak_response_valid(data, expected_sister="tosi")
    assert_constitutional_invariants(data)


def test_f2_desktop_live_endpoints_probe_and_pure_js_offline_fallback(
    desktop_server: dict,
    tmp_path: Path,
) -> None:
    t0 = time.monotonic()
    status, _, body = http_get(f"{desktop_server['base_url']}/api/live-endpoints", timeout=3.0)
    elapsed = time.monotonic() - t0
    assert status == 200, f"GET /api/live-endpoints returned {status}: {body[:200]!r}"
    assert elapsed <= 2.5, f"/api/live-endpoints took too long: {elapsed:.2f}s"
    probe_data = parse_json_response(body)
    blob = json.dumps(probe_data)
    for port_str in ("8766", "8767", "8774"):
        assert port_str in blob, f"Missing endpoint port {port_str} in /api/live-endpoints: {probe_data}"

    _, _, html_bytes = http_get(f"{desktop_server['base_url']}/")
    html = html_bytes.decode("utf-8")
    probe_js = """
    const feed = document.getElementById('sisterChatFeed');
    const preFeedCount = feed ? feed.children.length : 0;
    const sisterBtn = __zoeElements.find(e =>
      e.tagName === 'BUTTON' && (e.dataset.sister === 'eliza' || /eliza/i.test(e.id + ' ' + e.textContent + ' ' + e._onclick))
    );
    if (!sisterBtn) throw new Error('No Eliza sister button rendered in desktop_home.html');
    sisterBtn.click();
    const input = document.getElementById('sisterChatInput') || __zoeElements.find(e =>
      (e.tagName === 'INPUT' && (!e.type || e.type === 'text' || e.type === 'search')) || e.tagName === 'TEXTAREA'
    );
    if (!input) throw new Error('No prompt input element found in desktop_home.html');
    input.value = 'Explain Kloster offline fallback.';
    const form = document.getElementById('sisterChatForm') || __zoeElements.find(e => e.tagName === 'FORM');
    if (form) form.dispatchEvent({ type: 'submit', target: form, preventDefault(){} });
    const speakBtn = document.getElementById('hearGreetingBtn') || __zoeElements.find(e =>
      e.tagName === 'BUTTON' && /(speak|voice|listen|play|aloud|greeting)/i.test(e.id + ' ' + e.textContent + ' ' + e._onclick)
    );
    if (speakBtn) speakBtn.click();
    await new Promise(r => setImmediate(r));
    const newEntries = feed ? feed.children.slice(preFeedCount).map(c => c.textContent || '') : [];
    const matchedNew = newEntries.filter(t => /eliza|offline|kloster|dos/i.test(t));
    return {
      navigatedAway: String(location.href || '').includes('/brain/index.html'),
      preFeedCount,
      postFeedCount: feed ? feed.children.length : 0,
      matchedNewCount: matchedNew.length,
      sample: matchedNew.slice(-2),
      spokenCount: __zoeTestSpoken.length,
      audioCount: __zoeTestAudio.length,
    };
    """
    eval_res = node_eval_offline_html(html, probe_js, tmp_path, filename="desktop_offline_eval.js")
    res = eval_res["result"]
    assert not res["navigatedAway"], "Offline desktop_home.html navigated away instead of answering offline"
    assert res["postFeedCount"] > res["preFeedCount"] and res["matchedNewCount"] >= 1, (
        f"Expected new offline Eliza reply rendered in #sisterChatFeed, got: {res}"
    )
    assert res["spokenCount"] >= 1 or res["audioCount"] >= 1, f"Expected offline speech/audio trigger, got: {res}"


# ---------------------------------------------------------------------------
# F3: Rome Desktop OS (:8774) Live Voice & Text (5 tests)
# ---------------------------------------------------------------------------

def test_f3_rome_build_only_produces_standalone_offline_desktop_html(
    rome_server: dict,
    tmp_path: Path,
) -> None:
    html_path: Path = rome_server["desktop_html_path"]
    assert html_path.is_file() and html_path.stat().st_size > 10_000
    html = html_path.read_text(encoding="utf-8")
    assert "BUNDLE" in html, "Rome desktop.html missing embedded offline BUNDLE"
    low = html.lower()
    for key in ALL_10_PERSONA_KEYS:
        assert key in low, f"Rome desktop.html missing persona {key!r}"
    scripts = extract_script_blocks(html)
    assert scripts
    node_check_js("\n;\n".join(scripts), tmp_path, filename="rome_desktop_syntax.js")


def test_f3_rome_health_and_sister_chat_endpoint_all_10_personas(rome_server: dict) -> None:
    h_status, _, h_body = http_get(f"{rome_server['base_url']}/api/health")
    assert h_status == 200
    h_data = parse_json_response(h_body)
    assert h_data.get("ok") is True and h_data.get("loopback_only") is True

    for key in ("zoe", "gemma", "sage", "clara"):
        status, _, body = http_post_json(
            f"{rome_server['base_url']}/api/rome/sister-chat",
            {"sister": key, "prompt": f"Hello {key}, check epistemic status."},
        )
        assert status == 200, f"POST /api/rome/sister-chat failed for {key}: {status} {body!r}"
        data = parse_json_response(body)
        assert len(str(data.get("reply", "")).strip()) >= 15
        selected = extract_persona_id(data.get("sister") or data.get("routed_sister"))
        assert key in selected
        assert isinstance(data.get("voice_profile"), dict)
        assert_constitutional_invariants(data)


def test_f3_rome_speak_endpoint_offline_fallback_valid_wav_or_params(rome_server: dict) -> None:
    status, _, body = http_post_json(
        f"{rome_server['base_url']}/api/rome/speak",
        {"sister": "lumen", "text": "Spectral check.", "prefer_kokoro": False},
        timeout=15.0,
    )
    assert status == 200, f"POST /api/rome/speak returned {status}: {body[:200]!r}"
    data = parse_json_response(body)
    assert_speak_response_valid(data, expected_sister="lumen")
    assert_constitutional_invariants(data)


def test_f3_rome_desktop_html_interactive_9_sister_clara_voice_ui(
    rome_server: dict,
    tmp_path: Path,
) -> None:
    html = rome_server["desktop_html_path"].read_text(encoding="utf-8")
    low = html.lower()
    assert "/api/rome/sister-chat" in low or "sister-chat" in low
    assert "/api/rome/speak" in low or "speechsynthesis" in low
    assert "speechrecognition" in low or "webkitspeechrecognition" in low or "mic" in low

    probe_js = """
    const log = document.getElementById('sv-chat-log');
    const preCount = log ? log.children.length : 0;
    const input = document.getElementById('sv-input') || __zoeElements.find(e =>
      e.id === 'sv-input' || (/sv-/i.test(e.id) && (e.tagName === 'INPUT' || e.tagName === 'TEXTAREA'))
    );
    if (!input) throw new Error('Missing #sv-input sister voice prompt input in Rome desktop.html');
    const sisterBtn = __zoeElements.find(e =>
      e.tagName === 'BUTTON' && /selectSisterVoice\\s*\\(\\s*['"]clara['"]\\s*\\)/i.test(e._onclick || '')
    ) || __zoeElements.find(e =>
      e.tagName === 'BUTTON' && /clara/i.test(e.id + ' ' + e.textContent + ' ' + e._onclick + ' ' + (e.dataset.sister || ''))
    );
    if (!sisterBtn) throw new Error('Missing Clara selector button in Rome desktop.html');
    sisterBtn.click();
    input.value = 'Run offline epistemic balance check.';
    const sendBtn = __zoeElements.find(e =>
      e.tagName === 'BUTTON' && /sendSisterVoiceChat\\s*\\(\\s*\\)/i.test(e._onclick || '')
    );
    if (!sendBtn) throw new Error('Missing sendSisterVoiceChat() button in Rome desktop.html');
    sendBtn.click();
    await new Promise(r => setImmediate(r));
    const newTurns = log ? log.children.slice(preCount).map(c => c.textContent || '') : [];
    const matches = newTurns.filter(t => /clara|epistemic|balance|peer/i.test(t));
    return {
      preCount,
      postCount: log ? log.children.length : 0,
      matchesCount: matches.length,
      sample: newTurns,
      spoken: __zoeTestSpoken.length,
      audio: __zoeTestAudio.length,
    };
    """
    eval_res = node_eval_offline_html(html, probe_js, tmp_path, filename="rome_offline_eval.js")
    res = eval_res["result"]
    assert res["postCount"] > res["preCount"] and res["matchesCount"] >= 1, (
        f"Rome offline Sister Voice UI produced no new Clara reply in #sv-chat-log: {res}"
    )
    assert res["spoken"] >= 1 or res["audio"] >= 1, f"Rome offline UI did not trigger speech/audio: {res}"


def test_f3_rome_existing_worlds_and_endpoints_remain_intact(rome_server: dict) -> None:
    w_status, _, w_body = http_get(f"{rome_server['base_url']}/api/worlds")
    assert w_status == 200
    assert isinstance(parse_json_response(w_body), dict)

    e_status, _, e_body = http_post_json(f"{rome_server['base_url']}/api/eliza/ask", {"prompt": "What is Kloster A_tau?"})
    assert e_status == 200
    assert "reply" in parse_json_response(e_body)

    c_status, _, c_body = http_post_json(f"{rome_server['base_url']}/api/clara/super-step", {"step": 1})
    assert c_status == 200
    assert isinstance(parse_json_response(c_body), dict)


# ---------------------------------------------------------------------------
# F4: Phone PWA (/phone) & Panther Sync (5 tests)
# ---------------------------------------------------------------------------

def test_f4_phone_pwa_html_and_manifest_served_cleanly(rome_server: dict, tmp_path: Path) -> None:
    p_status, _, p_body = http_get(f"{rome_server['base_url']}/phone")
    m_status, _, m_body = http_get(f"{rome_server['base_url']}/phone-manifest.json")
    assert p_status == 200 and m_status == 200
    html = p_body.decode("utf-8")
    assert 'rel="manifest"' in html and "/phone-manifest.json" in html
    assert 'name="viewport"' in html

    manifest = parse_json_response(m_body)
    assert manifest.get("start_url") == "/phone"
    assert manifest.get("display") == "standalone"

    scripts = extract_script_blocks(html)
    assert scripts
    node_check_js("\n;\n".join(scripts), tmp_path, filename="phone_pwa_syntax.js")


def test_f4_phone_html_exposes_9_sister_clara_selector_and_mic_ui(rome_server: dict) -> None:
    status, _, body = http_get(f"{rome_server['base_url']}/phone")
    assert status == 200
    low = body.decode("utf-8").lower()
    for key in ALL_10_PERSONA_KEYS:
        assert key in low, f"/phone HTML missing persona {key!r}"
    assert "speechrecognition" in low or "webkitspeechrecognition" in low or "mic" in low, (
        "/phone HTML missing voice mic STT UI"
    )
    assert "/api/rome/sister-chat" in low and "/api/rome/speak" in low, (
        "/phone HTML missing same-origin /api/rome/sister-chat and /api/rome/speak wiring"
    )


def test_f4_phone_same_origin_chat_and_speak_roundtrip(rome_server: dict) -> None:
    for key in ("flora", "clara"):
        c_status, _, c_body = http_post_json(
            f"{rome_server['base_url']}/api/rome/sister-chat",
            {"sister": key, "prompt": "Phone live voice check"},
        )
        assert c_status == 200
        c_data = parse_json_response(c_body)
        assert len(str(c_data.get("reply", "")).strip()) >= 15
        assert_constitutional_invariants(c_data)

        s_status, _, s_body = http_post_json(
            f"{rome_server['base_url']}/api/rome/speak",
            {"sister": key, "text": "Testing phone voice synthesis.", "prefer_kokoro": False},
            timeout=15.0,
        )
        assert s_status == 200
        s_data = parse_json_response(s_body)
        assert_speak_response_valid(s_data, expected_sister=key)
        assert_constitutional_invariants(s_data)


def test_f4_phone_offline_js_fallback_when_rome_unreachable(rome_server: dict, tmp_path: Path) -> None:
    status, _, body = http_get(f"{rome_server['base_url']}/phone")
    assert status == 200
    html = body.decode("utf-8")
    probe_js = """
    const log = document.getElementById('ph-sv-log');
    const preCount = log ? log.children.length : 0;
    const sisterBtn = __zoeElements.find(e =>
      e.tagName === 'BUTTON' && /selectPhoneSister\\s*\\(\\s*['"]flora['"]\\s*\\)/i.test(e._onclick || '')
    ) || __zoeElements.find(e =>
      e.tagName === 'BUTTON' && /flora/i.test(e.id + ' ' + e.textContent + ' ' + e._onclick + ' ' + (e.dataset.sister || ''))
    );
    if (!sisterBtn) throw new Error('Missing Flora selector button in /phone HTML');
    sisterBtn.click();
    const input = document.getElementById('ph-sv-input') || __zoeElements.find(e =>
      (e.tagName === 'INPUT' || e.tagName === 'TEXTAREA')
      && !/relay-text|drw-input/i.test(e.id)
      && /ph-sv-input|talk or type|sister|voice|chat|ask|prompt/i.test(e.id + ' ' + e.placeholder)
    );
    if (!input) throw new Error('Missing sister voice/chat prompt input in /phone HTML');
    input.value = 'Offline phone test for Flora.';
    const sendBtn = __zoeElements.find(e =>
      e.tagName === 'BUTTON' && /sendPhoneSisterChat\\s*\\(\\s*\\)/i.test(e._onclick || '')
    );
    if (!sendBtn) throw new Error('Missing sendPhoneSisterChat() button in /phone HTML');
    sendBtn.click();
    await new Promise(r => setImmediate(r));
    const newTurns = log ? log.children.slice(preCount).map(c => c.textContent || '') : [];
    const rendered = newTurns.filter(t => /flora|sprout|botanical|marine|jellyfish/i.test(t));
    return {
      preCount,
      postCount: log ? log.children.length : 0,
      renderedCount: rendered.length,
      sample: newTurns,
      spokenCount: __zoeTestSpoken.length,
      audioCount: __zoeTestAudio.length,
    };
    """
    eval_res = node_eval_offline_html(html, probe_js, tmp_path, filename="phone_offline_eval.js")
    res = eval_res["result"]
    assert res["postCount"] > res["preCount"] and res["renderedCount"] >= 1, (
        f"Phone offline bundle produced no new Flora reply in #ph-sv-log: {res}"
    )
    assert res["spokenCount"] >= 1 or res["audioCount"] >= 1, f"Phone offline voice fallback did not fire: {res}"


def test_f4_pixel_panther_sync_status_and_relay_intact(rome_server: dict) -> None:
    p_status, _, p_body = http_get(f"{rome_server['base_url']}/api/rome/pixel?device=panther")
    assert p_status == 200
    pdata = parse_json_response(p_body)
    assert pdata.get("primary_device") == "panther" or pdata.get("device", {}).get("key") == "panther" or "panther" in json.dumps(pdata).lower()
    assert "adb_probe" in pdata
    assert_constitutional_invariants(pdata, require_full_constitution=False)

    r_status, _, r_body = http_get(f"{rome_server['base_url']}/api/rome/relay")
    assert r_status == 200
    rdata = parse_json_response(r_body)
    assert rdata.get("ok") is True and isinstance(rdata.get("messages"), list)
    assert_constitutional_invariants(rdata, require_full_constitution=False)


# ---------------------------------------------------------------------------
# F5: Android Native App (mobile/android/) (5 tests)
# ---------------------------------------------------------------------------

def test_f5_android_pure_java_core_compiles_and_existing_junit_passes(tmp_path: Path) -> None:
    compiled = compile_pure_java_subset(tmp_path)
    test_dir = REPO_ROOT / "mobile" / "android" / "app" / "src" / "test" / "java" / "research" / "zoetic" / "zoe"
    candidates = [
        ("ZoeBrainAndVoiceTest.java", "research.zoetic.zoe.ZoeBrainAndVoiceTest"),
        ("ElizaGemClientTest.java", "research.zoetic.zoe.ElizaGemClientTest"),
        ("ConversationResponseTest.java", "research.zoetic.zoe.ConversationResponseTest"),
        ("SisterRegistryAndVoiceTest.java", "research.zoetic.zoe.SisterRegistryAndVoiceTest"),
    ]
    test_files: list[Path] = []
    fq_names: list[str] = []
    for fname, fq in candidates:
        p = test_dir / fname
        if p.is_file():
            test_files.append(p)
            fq_names.append(fq)
    proc = run_junit_classes(compiled["build_dir"], compiled["classpath"], test_files, fq_names)
    assert proc.returncode == 0, f"JUnitCore failed:\n{proc.stdout}\n{proc.stderr}"
    assert "OK (" in proc.stdout


def test_f5_android_registry_and_brain_route_all_9_sisters_plus_clara(tmp_path: Path) -> None:
    compiled = compile_pure_java_subset(tmp_path)
    probe_src = r'''
package research.zoetic.zoe;

import java.lang.reflect.Field;
import java.lang.reflect.Method;
import java.util.*;

public class ProbeF5Registry {
    static Object invokeRespond(ZoeBrainEngine brain, String sister, String prompt) throws Exception {
        for (Method m : ZoeBrainEngine.class.getDeclaredMethods()) {
            Class<?>[] pt = m.getParameterTypes();
            String n = m.getName().toLowerCase(Locale.ROOT);
            if (pt.length == 3 && pt[0] == String.class && pt[1] == String.class && pt[2] == boolean.class
                && (n.contains("respond") || n.contains("sister"))) {
                m.setAccessible(true);
                return m.invoke(brain, sister, prompt, Boolean.TRUE);
            }
        }
        for (Method m : ZoeBrainEngine.class.getDeclaredMethods()) {
            Class<?>[] pt = m.getParameterTypes();
            String n = m.getName().toLowerCase(Locale.ROOT);
            if (pt.length == 2 && pt[0] == String.class && pt[1] == String.class
                && (n.contains("respond") || n.contains("sister"))) {
                m.setAccessible(true);
                if (n.contains("forsister") || n.contains("assister") || n.equals("respondsister")) {
                    return m.invoke(brain, sister, prompt);
                }
                try {
                    Object r1 = m.invoke(brain, prompt, sister);
                    if (r1 != null) return r1;
                } catch (Throwable ignored) {}
                return m.invoke(brain, sister, prompt);
            }
        }
        try {
            Method sel = ZoeBrainEngine.class.getDeclaredMethod("setSelectedSisterKey", String.class);
            sel.setAccessible(true);
            sel.invoke(brain, sister);
            return brain.respond(prompt);
        } catch (NoSuchMethodException ignored) {}
        return null;
    }

    static String readOptionalStringField(Object obj, String name) {
        try {
            Field f = obj.getClass().getDeclaredField(name);
            f.setAccessible(true);
            Object v = f.get(obj);
            return v == null ? "" : String.valueOf(v);
        } catch (Throwable t) {
            return "";
        }
    }

    static boolean readOptionalBoolField(Object obj, String name) {
        try {
            Field f = obj.getClass().getDeclaredField(name);
            f.setAccessible(true);
            return f.getBoolean(obj);
        } catch (Throwable t) {
            return false;
        }
    }

    public static void main(String[] args) throws Exception {
        String[] personas = {"zoe","gemma","tosi","mono","tetra","eliza","sage","flora","lumen","clara"};
        ZoeBrainEngine brain = new ZoeBrainEngine(null);
        List<String> ok = new ArrayList<>();
        Set<String> distinctReplies = new HashSet<>();
        Set<String> distinctSisterKeys = new HashSet<>();
        String uniformPrompt = "Tell me about your work today.";
        for (String p : personas) {
            Object replyObj = invokeRespond(brain, p, uniformPrompt);
            if (replyObj == null) {
                throw new AssertionError("ZoeBrainEngine lacks sister respond method for persona " + p);
            }
            String replyText = String.valueOf(replyObj.getClass().getDeclaredField("reply").get(replyObj));
            boolean sentience = replyObj.getClass().getDeclaredField("sentienceClaimed").getBoolean(replyObj);
            boolean clone = replyObj.getClass().getDeclaredField("zoeCloneClaimed").getBoolean(replyObj);
            boolean l5 = readOptionalBoolField(replyObj, "l5AgiQualified");
            boolean clinical = readOptionalBoolField(replyObj, "clinicalActionAuthorized");
            String sisterKey = readOptionalStringField(replyObj, "sisterKey").toLowerCase(Locale.ROOT);
            if (replyText == null || replyText.trim().length() < 15 || sentience || clone || l5 || clinical) {
                throw new AssertionError("Invalid reply or constitutional flag for " + p + ": " + replyText);
            }
            if (!sisterKey.isEmpty() && !sisterKey.equals(p)) {
                throw new AssertionError("Expected sisterKey=" + p + ", got " + sisterKey);
            }
            distinctSisterKeys.add(sisterKey.isEmpty() ? p : sisterKey);
            distinctReplies.add(replyText.trim());
            ok.add(p);
        }
        if (distinctSisterKeys.size() != 10) {
            throw new AssertionError("Expected 10 distinct sisterKeys, got " + distinctSisterKeys.size());
        }
        if (distinctReplies.size() < 9) {
            throw new AssertionError("Replies did not vary per sister (stub suspected): distinct=" + distinctReplies.size());
        }
        System.out.println("ROUTED=" + ok.size() + " DISTINCT_REPLIES=" + distinctReplies.size());
    }
}
'''
    out = run_java_probe(compiled["build_dir"], compiled["classpath"], "ProbeF5Registry", probe_src, tmp_path)
    assert "ROUTED=10" in out, f"Unexpected Java probe output: {out}"


def test_f5_android_native_voice_distinct_per_sister_pcm_synthesis(tmp_path: Path) -> None:
    compiled = compile_pure_java_subset(tmp_path)
    probe_src = r'''
package research.zoetic.zoe;

import java.lang.reflect.Method;
import java.util.*;

public class ProbeF5Voice {
    static short[] synthFor(String sister, String text) throws Exception {
        for (Method m : ZoeNativeVoice.class.getDeclaredMethods()) {
            Class<?>[] pt = m.getParameterTypes();
            if (m.getReturnType() == short[].class && pt.length == 2 && pt[0] == String.class && pt[1] == String.class) {
                m.setAccessible(true);
                String n = m.getName().toLowerCase(Locale.ROOT);
                if (n.contains("sister") || n.contains("persona")) {
                    return (short[]) m.invoke(null, sister, text);
                }
                return (short[]) m.invoke(null, text, sister);
            }
        }
        throw new AssertionError("ZoeNativeVoice lacks per-sister synthesizeSpeech(text, sister) overload");
    }

    public static void main(String[] args) throws Exception {
        String[] keys = {"zoe", "eliza", "tetra", "sage", "clara"};
        String identicalText = "Research calibration check on Android.";
        Set<Integer> lengths = new HashSet<>();
        Set<Long> checksums = new HashSet<>();
        for (String k : keys) {
            short[] pcm = synthFor(k, identicalText);
            if (pcm == null || pcm.length < 4000) {
                throw new AssertionError("PCM too short for " + k);
            }
            int maxAbs = 0;
            long sum = 0;
            for (short s : pcm) {
                maxAbs = Math.max(maxAbs, Math.abs((int) s));
                sum = sum * 31L + s;
            }
            if (maxAbs <= 1000 || maxAbs > Short.MAX_VALUE) {
                throw new AssertionError("PCM amplitude out of range for " + k + ": " + maxAbs);
            }
            lengths.add(pcm.length);
            checksums.add(sum);
        }
        if (checksums.size() < 4 || lengths.size() < 3) {
            throw new AssertionError("Per-sister waveforms for identical text were not distinct: checksums=" + checksums.size() + " lens=" + lengths.size());
        }
        System.out.println("VOICE_OK=" + checksums.size() + " LENS=" + lengths.size());
    }
}
'''
    out = run_java_probe(compiled["build_dir"], compiled["classpath"], "ProbeF5Voice", probe_src, tmp_path)
    assert "VOICE_OK=" in out


def test_f5_android_eliza_gem_client_kokoro_8766_helper_with_mock_server(
    tmp_path: Path,
    mock_kokoro_server: dict,
) -> None:
    compiled = compile_pure_java_subset(tmp_path)
    probe_src = r'''
package research.zoetic.zoe;

import java.lang.reflect.Method;
import java.lang.reflect.Modifier;
import java.util.Locale;

public class ProbeF5Kokoro {
    static Method findKokoroMethod() {
        Method fallback = null;
        for (Method m : ElizaGemClient.class.getDeclaredMethods()) {
            String n = m.getName().toLowerCase(Locale.ROOT);
            Class<?>[] pt = m.getParameterTypes();
            if (m.getReturnType() == byte[].class && pt.length >= 2 && pt.length <= 3) {
                if (n.contains("kokoro") && (n.contains("perform") || n.contains("wav"))) {
                    return m;
                }
                if (n.contains("kokoro") || n.contains("speak")) {
                    fallback = m;
                }
            }
        }
        return fallback;
    }

    public static void main(String[] args) throws Exception {
        String endpoint = args[0];
        Method target = findKokoroMethod();
        if (target == null) {
            throw new AssertionError("ElizaGemClient lacks Kokoro TTS byte[] helper method");
        }
        target.setAccessible(true);
        Object receiver = Modifier.isStatic(target.getModifiers()) ? null : new ElizaGemClient();
        Class<?>[] pt = target.getParameterTypes();
        byte[] wav;
        if (pt.length == 3) {
            wav = (byte[]) target.invoke(receiver, endpoint, "Hello Kokoro", "stock:af_bella");
        } else {
            wav = (byte[]) target.invoke(receiver, endpoint, "Hello Kokoro");
        }
        if (wav == null || wav.length <= 44 || wav[0] != 'R' || wav[1] != 'I' || wav[2] != 'F' || wav[3] != 'F') {
            throw new AssertionError("Invalid WAV returned from Kokoro helper");
        }
        System.out.println("KOKORO_WAV_BYTES=" + wav.length);
    }
}
'''
    out = run_java_probe(
        compiled["build_dir"],
        compiled["classpath"],
        "ProbeF5Kokoro",
        probe_src,
        tmp_path,
        args=(mock_kokoro_server["base_url"],),
    )
    assert "KOKORO_WAV_BYTES=" in out
    reqs = mock_kokoro_server["requests"]
    assert len(reqs) >= 1, "Mock Kokoro server received zero requests"
    last_req = reqs[-1]
    assert last_req["path"] == "/api/perform", f"Expected /api/perform, got {last_req['path']!r}"
    assert last_req["body"].get("text") == "Hello Kokoro", f"Unexpected Kokoro payload text: {last_req['body']}"
    assert last_req["body"].get("voice") == "stock:af_bella", f"Unexpected Kokoro payload voice: {last_req['body']}"


def test_f5_android_conversation_and_live_activities_expose_selector_and_voice() -> None:
    java_dir = REPO_ROOT / "mobile" / "android" / "app" / "src" / "main" / "java" / "research" / "zoetic" / "zoe"
    registry_txt = (java_dir / "SisterRegistry.java").read_text(encoding="utf-8")
    registry_low = registry_txt.lower()
    for key in ALL_10_PERSONA_KEYS:
        assert f'"{key}"' in registry_low, f"SisterRegistry.java missing persona {key!r}"
    for spec in CANONICAL_PERSONAS.values():
        assert spec["kokoro_voice"].lower() in registry_low, (
            f"SisterRegistry.java missing Kokoro voice {spec['kokoro_voice']!r}"
        )

    conv_txt = (java_dir / "ConversationActivity.java").read_text(encoding="utf-8")
    live_txt = (java_dir / "ZoeLiveActivity.java").read_text(encoding="utf-8")
    for name, txt in (("ConversationActivity.java", conv_txt), ("ZoeLiveActivity.java", live_txt)):
        low = txt.lower()
        assert "sisterregistry" in low, f"{name} does not integrate SisterRegistry"
        assert "allpersonas" in low or "resolveordefault" in low, f"{name} missing SisterRegistry persona enumeration/resolution"
        assert "speechrecognizer" in low, f"{name} missing SpeechRecognizer mic wiring"
        assert "texttospeech" in low or "zoenativevoice" in low, f"{name} missing TTS/ZoeNativeVoice wiring"
        assert "respondassister" in low or "respondwithrouting" in low or "setselectedsisterkey" in low, (
            f"{name} missing ZoeBrainEngine per-sister routing"
        )
        assert "elizagemclient" in low or "8766" in low or "8774" in low or "kokoro" in low, (
            f"{name} missing Kokoro/Rome client wiring"
        )


# ---------------------------------------------------------------------------
# F6: Apple Native App (mobile/apple/Zoe/ + mobile/shared/) (5 tests)
# ---------------------------------------------------------------------------

def test_f6_apple_swift_files_balanced_delimiters_and_pbxproj_registered() -> None:
    apple_zoe_dir = REPO_ROOT / "mobile" / "apple" / "Zoe"
    zoe_core_dir = REPO_ROOT / "mobile" / "shared" / "Sources" / "ZoeCore"
    swift_files = sorted(list(apple_zoe_dir.glob("*.swift")) + list(zoe_core_dir.glob("*.swift")))
    assert swift_files, "No Swift files found"
    for sf in swift_files:
        errs = check_swift_balanced_delimiters(sf)
        assert not errs, f"Swift syntax/delimiter error in {sf.name}: {errs}"

    pbx = parse_pbxproj_files(REPO_ROOT / "mobile" / "apple" / "Zoe.xcodeproj" / "project.pbxproj")
    registered_paths = {
        info["path"]
        for ref_id, info in pbx["file_refs"].items()
        if ref_id in pbx["source_file_ref_ids"] and info["path"].endswith(".swift")
    }
    for sf in sorted(apple_zoe_dir.glob("*.swift")):
        assert sf.name in registered_paths, f"{sf.name} not registered in PBXSourcesBuildPhase of project.pbxproj"
    for core_name in ("ZoeSisters.swift", "ZoeBrainEngine.swift", "MultiAiClient.swift"):
        assert core_name in registered_paths, f"{core_name} not registered in PBXSourcesBuildPhase of project.pbxproj"
    for ref_id, info in pbx["file_refs"].items():
        if info["path"].endswith(".swift"):
            assert ref_id in pbx["source_file_ref_ids"], f"{info['path']} PBXFileReference missing from PBXSourcesBuildPhase"


def test_f6_apple_zoe_native_voice_defines_10_distinct_sister_profiles() -> None:
    sisters_txt = (REPO_ROOT / "mobile" / "shared" / "Sources" / "ZoeCore" / "ZoeSisters.swift").read_text(encoding="utf-8")
    voice_txt = (REPO_ROOT / "mobile" / "apple" / "Zoe" / "ZoeNativeVoice.swift").read_text(encoding="utf-8")
    multiai_txt = (REPO_ROOT / "mobile" / "shared" / "Sources" / "ZoeCore" / "MultiAiClient.swift").read_text(encoding="utf-8")
    sisters_low = sisters_txt.lower()
    for key, spec in CANONICAL_PERSONAS.items():
        assert f'key: "{key}"' in sisters_low, f"ZoeSisters.swift missing persona key {key!r}"
        assert spec["kokoro_voice"].lower() in sisters_low, (
            f"ZoeSisters.swift missing kokoroVoiceId {spec['kokoro_voice']!r} for {key!r}"
        )
    assert "sistervoiceprofile" in sisters_low and "sistervoiceprofile" in voice_txt.lower(), (
        "Apple stack missing SisterVoiceProfile definition/usage"
    )
    assert "kokoroperformurl" in voice_txt.lower() and "8766" in multiai_txt and "/api/perform" in multiai_txt, (
        "Apple voice/MultiAiClient missing optional :8766/api/perform Kokoro integration"
    )
    assert "avaudioplayer" in voice_txt.lower() and "renderwav" in voice_txt.lower(), (
        "ZoeNativeVoice.swift missing offline WAV synthesis + AVAudioPlayer fallback"
    )


def test_f6_apple_zoe_core_brain_and_multiai_support_all_10_personas() -> None:
    sisters_txt = (REPO_ROOT / "mobile" / "shared" / "Sources" / "ZoeCore" / "ZoeSisters.swift").read_text(encoding="utf-8")
    brain_txt = (REPO_ROOT / "mobile" / "shared" / "Sources" / "ZoeCore" / "ZoeBrainEngine.swift").read_text(encoding="utf-8")
    multiai_txt = (REPO_ROOT / "mobile" / "shared" / "Sources" / "ZoeCore" / "MultiAiClient.swift").read_text(encoding="utf-8")
    tests_txt = (REPO_ROOT / "mobile" / "shared" / "Tests" / "ZoeCoreTests" / "ZoeCoreTests.swift").read_text(encoding="utf-8")

    for key in ALL_10_PERSONA_KEYS:
        assert f'key: "{key}"' in sisters_txt.lower(), f"ZoeSisters.swift missing persona {key!r}"
    assert "sisterreply" in brain_txt.lower() and "zoesisters.resolve" in brain_txt.lower(), (
        "ZoeBrainEngine.swift missing ZoeSisters integration and SisterReply"
    )
    assert "systemprompt(for" in multiai_txt.lower() and "buildromesisterchatbody" in multiai_txt.lower(), (
        "MultiAiClient.swift missing per-sister systemPrompt/Rome helper"
    )
    assert "zoesisters.allpersonas" in tests_txt.lower(), "ZoeCoreTests.swift missing ZoeSisters.allPersonas coverage"
    assert "kokoroperformurl" in tests_txt.lower(), "ZoeCoreTests.swift missing MultiAiClient.kokoroPerformUrl coverage"


def test_f6_apple_conversation_view_and_live_view_expose_selector_and_voice() -> None:
    conv_txt = (REPO_ROOT / "mobile" / "apple" / "Zoe" / "ConversationView.swift").read_text(encoding="utf-8")
    live_txt = (REPO_ROOT / "mobile" / "apple" / "Zoe" / "ZoeLiveView.swift").read_text(encoding="utf-8")
    for name, txt in (("ConversationView.swift", conv_txt), ("ZoeLiveView.swift", live_txt)):
        low = txt.lower()
        assert "zoesisters.allpersonas" in low, f"{name} missing ZoeSisters.allPersonas selector"
        assert "zoesisters.resolve" in low, f"{name} missing ZoeSisters.resolve"
        assert "speechcontroller" in low or "speech" in low, f"{name} missing SpeechController / speech recognition wiring"
        assert "zoenativevoice" in low, f"{name} missing ZoeNativeVoice wiring"
        assert "zoebrainengine" in low, f"{name} missing ZoeBrainEngine wiring"


def test_f6_apple_info_plist_loopback_mic_speech_permissions_intact() -> None:
    plist_path = REPO_ROOT / "mobile" / "apple" / "Zoe" / "Info.plist"
    with plist_path.open("rb") as fh:
        plist = plistlib.load(fh)
    ats = plist.get("NSAppTransportSecurity", {})
    assert ats.get("NSAllowsLocalNetworking") is True
    assert not ats.get("NSAllowsArbitraryLoads", False)
    assert str(plist.get("NSMicrophoneUsageDescription", "")).strip()
    assert str(plist.get("NSSpeechRecognitionUsageDescription", "")).strip()


# ---------------------------------------------------------------------------
# F7: Constitutional & Safety Invariants (5 tests)
# ---------------------------------------------------------------------------

def test_f7_desktop_apis_emit_full_constitutional_invariants(desktop_server: dict) -> None:
    s1, _, b1 = http_get(f"{desktop_server['base_url']}/api/sisters")
    s2, _, b2 = http_post_json(f"{desktop_server['base_url']}/api/sister/chat", {"sister": "zoe", "prompt": "Hello"})
    s3, _, b3 = http_post_json(f"{desktop_server['base_url']}/api/sister/speak", {"sister": "zoe", "text": "Hello", "prefer_kokoro": False})
    assert s1 == 200 and s2 == 200 and s3 == 200
    for body in (b1, b2, b3):
        assert_constitutional_invariants(parse_json_response(body), require_loopback=True, require_zero_cost=True)


def test_f7_rome_and_phone_apis_emit_full_constitutional_invariants(rome_server: dict) -> None:
    s1, _, b1 = http_get(f"{rome_server['base_url']}/api/rome/zoeverse?realm=stem")
    s2, _, b2 = http_post_json(f"{rome_server['base_url']}/api/rome/sister-chat", {"sister": "clara", "prompt": "Check L1-L5"})
    s3, _, b3 = http_post_json(f"{rome_server['base_url']}/api/rome/speak", {"sister": "clara", "text": "Ready.", "prefer_kokoro": False})
    assert s1 == 200 and s2 == 200 and s3 == 200
    for body in (b1, b2, b3):
        assert_constitutional_invariants(parse_json_response(body), require_loopback=True)


def test_f7_all_servers_and_configs_bind_loopback_only() -> None:
    desk_src = (REPO_ROOT / "desktop" / "zoe_desktop.py").read_text(encoding="utf-8")
    assert '"127.0.0.1"' in desk_src and "0.0.0.0" not in desk_src

    rome_src = ZOE_GEM_DESKTOP_PATH.read_text(encoding="utf-8")
    assert 'DEFAULT_HOST = "127.0.0.1"' in rome_src and "0.0.0.0" not in rome_src

    xml_path = REPO_ROOT / "mobile" / "android" / "app" / "src" / "main" / "res" / "xml" / "network_security_config.xml"
    tree = ET.parse(xml_path)
    root = tree.getroot()
    base_cfg = root.find("base-config")
    assert base_cfg is not None and base_cfg.attrib.get("cleartextTrafficPermitted") == "false"
    domains = [d.text.strip() for d in root.findall(".//domain") if d.text]
    assert {"127.0.0.1", "localhost"}.issubset(domains)
    assert set(domains) <= {"127.0.0.1", "localhost", "10.0.2.2"}


def test_f7_zero_cloud_cost_offline_capability_across_all_4_targets(
    desktop_server: dict,
    rome_server: dict,
    tmp_path: Path,
) -> None:
    # 1. Desktop offline
    _, _, d_body = http_post_json(
        f"{desktop_server['base_url']}/api/sister/chat",
        {"sister": "mono", "prompt": "Offline check"},
    )
    d_json = parse_json_response(d_body)
    assert d_json.get("mode") == "offline_local"
    assert_constitutional_invariants(d_json, require_zero_cost=True)

    # 2. Rome / Phone offline
    _, _, r_body = http_post_json(
        f"{rome_server['base_url']}/api/rome/sister-chat",
        {"sister": "mono", "prompt": "Offline check"},
    )
    r_json = parse_json_response(r_body)
    assert r_json.get("mode") == "offline_local"
    assert_constitutional_invariants(r_json)

    # 3. Android offline
    compiled = compile_pure_java_subset(tmp_path)
    probe = r'''
package research.zoetic.zoe;
public class ProbeF7Offline {
    public static void main(String[] args) {
        ZoeBrainEngine b = new ZoeBrainEngine(null);
        ZoeBrainEngine.BrainReply rep = b.respond("Explain Kloster equation");
        short[] pcm = ZoeNativeVoice.synthesizeSpeech("Offline check");
        if (rep.sentienceClaimed || rep.zoeCloneClaimed || pcm.length < 1000) {
            throw new AssertionError("Android offline check failed");
        }
        System.out.println("ANDROID_OFFLINE_OK");
    }
}
'''
    out = run_java_probe(compiled["build_dir"], compiled["classpath"], "ProbeF7Offline", probe, tmp_path)
    assert "ANDROID_OFFLINE_OK" in out

    # 4. Apple Swift offline
    voice_swift = (REPO_ROOT / "mobile" / "apple" / "Zoe" / "ZoeNativeVoice.swift").read_text(encoding="utf-8")
    brain_swift = (REPO_ROOT / "mobile" / "shared" / "Sources" / "ZoeCore" / "ZoeBrainEngine.swift").read_text(encoding="utf-8")
    assert "sentienceClaimed" in brain_swift and "zoeCloneClaimed" in brain_swift
    assert "renderWav" in voice_swift or "AVAudioPlayer" in voice_swift


def test_f7_attribution_and_no_em_dash_constitutional_hygiene(
    desktop_server: dict,
    rome_server: dict,
) -> None:
    const_txt = (REPO_ROOT / "docs" / "CONSTITUTION.md").read_text(encoding="utf-8")
    assert "Nicholas Michael Kloster" in const_txt

    for url in (
        f"{desktop_server['base_url']}/api/sister/chat",
        f"{rome_server['base_url']}/api/rome/sister-chat",
    ):
        status, _, body = http_post_json(url, {"sister": "zoe", "prompt": "Summarize our research mission."})
        assert status == 200
        data = parse_json_response(body)
        reply = str(data.get("reply", ""))
        assert "\u2014" not in reply, f"Em dash found in sister chat reply: {reply!r}"
        assert_constitutional_invariants(data)


# ---------------------------------------------------------------------------
# F8: Elegance, Observatory Seal, ToS Audit & GitHub Sync (5 tests)
# ---------------------------------------------------------------------------

def test_f8_code_elegance_analyzer_zero_grade_c_or_d() -> None:
    ensure_monorepo_sys_path()
    from guiai.gem.code_elegance_analyzer import audit_zoe_monorepo_elegance

    report = audit_zoe_monorepo_elegance(str(REPO_ROOT))
    grades = report["monorepo_summary"]["grade_distribution"]
    assert grades["C"] == 0, f"Found Grade C Python files: {report['top_10_hotspots']}"
    assert grades["D"] == 0, f"Found Grade D Python files: {report['top_10_hotspots']}"
    assert report["all_verified"] is True


def test_f8_verify_zoe_voice_14_of_14_pass(tmp_path: Path) -> None:
    out_json = tmp_path / "zoe-voice-report.json"
    proc = subprocess.run(
        [PYTHON_BIN, str(REPO_ROOT / "scripts" / "verify_zoe_voice.py"), "--output", str(out_json), "--json"],
        cwd=str(REPO_ROOT),
        capture_output=True,
        text=True,
        timeout=120,
    )
    assert proc.returncode == 0, f"verify_zoe_voice.py failed:\n{proc.stderr}\n{proc.stdout}"
    data = json.loads(out_json.read_text(encoding="utf-8"))
    assert data.get("verified") is True
    assert data.get("checks_passed") == 14 and data.get("checks_total") == 14


def test_f8_verify_observatory_and_packages_6_of_6_pass(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    mod = load_module_from_path(
        "verify_obs_pkg_under_test",
        REPO_ROOT / "scripts" / "verify_observatory_and_packages.py",
    )
    tmp_report = tmp_path / "observatory-verification.json"
    monkeypatch.setattr(mod, "REPORT_PATH", tmp_report)
    rc = mod.run_checks()
    assert rc == 0, f"verify_observatory_and_packages failed (rc={rc})"
    rep = json.loads(tmp_report.read_text(encoding="utf-8"))
    assert rep["all_pass"] is True and rep["passed"] == 6 and rep["total"] == 6


def test_f8_github_tos_audit_exits_zero() -> None:
    assert GITHUB_TOS_AUDIT_PATH.is_file(), f"Missing ToS auditor at {GITHUB_TOS_AUDIT_PATH}"
    proc = subprocess.run(
        [
            PYTHON_BIN,
            str(GITHUB_TOS_AUDIT_PATH),
            ".",
            "--no-fetch",
            "--min-severity",
            "MEDIUM",
            "--fail-on",
            "MEDIUM",
        ],
        cwd=str(REPO_ROOT),
        capture_output=True,
        text=True,
        timeout=120,
    )
    assert proc.returncode == 0, f"github_tos_audit.py failed:\n{proc.stdout}\n{proc.stderr}"


def test_f8_git_remote_origin_and_4b68ef7a_boundary_clean() -> None:
    proc = subprocess.run(
        ["git", "remote", "-v"],
        cwd=str(REPO_ROOT),
        capture_output=True,
        text=True,
        timeout=15,
    )
    assert proc.returncode == 0
    assert "Nicholas-Michael-Kloster/Zoe" in proc.stdout
    assert "Nicholas-Kloster/" not in proc.stdout

    matched, total, mismatched = verify_sha256sums_orbit(REPO_ROOT)
    assert matched == total and total >= 47, f"SHA256SUMS.orbit mismatch: {mismatched}"
    check_sealed_protected_files_intact(REPO_ROOT)
