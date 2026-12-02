"""Tier 4: 5 realistic multi-feature end-user workload scenarios."""
from __future__ import annotations

import json
from pathlib import Path
import plistlib
import subprocess

import pytest

from .conftest import (
    ALL_10_PERSONA_KEYS,
    CANONICAL_PERSONAS,
    GITHUB_TOS_AUDIT_PATH,
    PYTHON_BIN,
    REPO_ROOT,
    ensure_monorepo_sys_path,
    load_module_from_path,
)
from .helpers import (
    assert_constitutional_invariants,
    assert_speak_response_valid,
    check_sealed_protected_files_intact,
    check_swift_balanced_delimiters,
    compile_pure_java_subset,
    extract_personas_map,
    http_get,
    http_post_json,
    node_eval_offline_html,
    parse_json_response,
    parse_pbxproj_files,
    run_java_probe,
    run_junit_classes,
    verify_sha256sums_orbit,
)

pytestmark = pytest.mark.tier4


def test_t4_w1_desktop_live_multi_sister_voice_and_clara_session(
    desktop_server: dict,
    tmp_path: Path,
) -> None:
    """W1: User opens Desktop, checks Observatory + live endpoints, chats/speaks across Zoe->Eliza->Sage->Clara, and runs pure-JS offline."""
    base = desktop_server["base_url"]
    s_home, _, b_home = http_get(f"{base}/")
    s_brain, _, _ = http_get(f"{base}/brain/index.html")
    s_live, _, b_live = http_get(f"{base}/api/live-endpoints", timeout=3.0)
    s_list, _, b_list = http_get(f"{base}/api/sisters")
    assert s_home == 200 and s_brain == 200 and s_live == 200 and s_list == 200
    assert "8766" in b_live.decode("utf-8")

    personas = extract_personas_map(parse_json_response(b_list))
    assert set(ALL_10_PERSONA_KEYS).issubset(personas.keys())

    turns = (
        ("zoe", "Explain H3K27M mission grounding."),
        ("eliza", "Reflect on why my offline experiments matter."),
        ("sage", "Audit Theorem 15 epistemic boundaries."),
        ("clara", "Balance Zoe and Sage on measurement vs action."),
    )
    for key, prompt in turns:
        c_status, _, c_body = http_post_json(
            f"{base}/api/sister/chat",
            {"sister": key, "prompt": prompt, "include_clara_check": True},
        )
        assert c_status == 200
        c_data = parse_json_response(c_body)
        assert c_data.get("mode") == "offline_local"
        assert str(c_data.get("clara_note", "")).strip()
        assert_constitutional_invariants(c_data, require_zero_cost=True)

        sp_status, _, sp_body = http_post_json(
            f"{base}/api/sister/speak",
            {"sister": key, "text": str(c_data["reply"])[:120], "prefer_kokoro": False},
            timeout=15.0,
        )
        assert sp_status == 200
        assert_speak_response_valid(parse_json_response(sp_body), expected_sister=key)

    probe_js = """
    const feed = document.getElementById('sisterChatFeed');
    const preCount = feed ? feed.children.length : 0;
    const input = document.getElementById('sisterChatInput') || __zoeElements.find(e =>
      (e.tagName === 'INPUT' && (!e.type || e.type === 'text' || e.type === 'search')) || e.tagName === 'TEXTAREA'
    );
    if (!input) throw new Error('Missing prompt input');
    const form = document.getElementById('sisterChatForm') || __zoeElements.find(e => e.tagName === 'FORM');
    const speakBtn = document.getElementById('hearGreetingBtn') || __zoeElements.find(e =>
      e.tagName === 'BUTTON' && /(speak|voice|listen|play|aloud|greeting)/i.test(e.id + ' ' + e.textContent + ' ' + e._onclick)
    );
    input.value = 'Offline pure JS session test.';
    if (form) form.dispatchEvent({ type: 'submit', target: form, preventDefault(){} });
    if (speakBtn) speakBtn.click();
    await new Promise(r => setImmediate(r));
    return {
      preCount,
      postCount: feed ? feed.children.length : 0,
      spoken: __zoeTestSpoken.length,
      audio: __zoeTestAudio.length,
      bodyLen: __zoeElements.map(e => (e.textContent || '').length).reduce((a, b) => a + b, 0)
    };
    """
    eval_res = node_eval_offline_html(b_home.decode("utf-8"), probe_js, tmp_path, filename="w1_desktop_offline.js")
    res = eval_res["result"]
    assert res["postCount"] > res["preCount"], f"Expected new DOM reply in #sisterChatFeed: {res}"
    assert res["spoken"] >= 1 or res["audio"] >= 1


def test_t4_w2_rome_and_phone_pwa_sync_and_kokoro_offline_cascade(
    rome_server: dict,
    tmp_path: Path,
) -> None:
    """W2: User runs Rome Desktop + Phone PWA, checks Panther sync, chats & speaks Gemma/Tetra/Clara, posts relay, and validates offline JS."""
    base = rome_server["base_url"]
    assert http_get(f"{base}/desktop.html")[0] == 200
    p_status, _, p_body = http_get(f"{base}/phone")
    m_status, _, m_body = http_get(f"{base}/phone-manifest.json")
    px_status, _, px_body = http_get(f"{base}/api/rome/pixel?device=panther")
    assert p_status == 200 and m_status == 200 and px_status == 200
    assert parse_json_response(m_body)["display"] == "standalone"
    assert_constitutional_invariants(parse_json_response(px_body), require_full_constitution=False)

    for key in ("gemma", "tetra", "clara"):
        c_status, _, c_body = http_post_json(
            f"{base}/api/rome/sister-chat",
            {"sister": key, "prompt": f"Workload check for {key}", "include_clara_check": True},
        )
        assert c_status == 200
        c_data = parse_json_response(c_body)
        assert_constitutional_invariants(c_data)

        s_status, _, s_body = http_post_json(
            f"{base}/api/rome/speak",
            {"sister": key, "text": str(c_data["reply"])[:100], "prefer_kokoro": False},
            timeout=15.0,
        )
        assert s_status == 200
        assert_speak_response_valid(parse_json_response(s_body), expected_sister=key)

    rel_status, _, rel_body = http_post_json(
        f"{base}/api/rome/relay",
        {"text": "E2E workload relay check under isolated_home", "author": "E2E"},
    )
    assert rel_status == 200
    assert parse_json_response(rel_body)["ok"] is True

    # Offline JS fallback check on /phone HTML
    probe_js = """
    const log = document.getElementById('ph-sv-log');
    const preCount = log ? log.children.length : 0;
    const input = document.getElementById('ph-sv-input') || __zoeElements.find(e =>
      (e.tagName === 'INPUT' || e.tagName === 'TEXTAREA')
      && !/relay-text|drw-input/i.test(e.id)
      && /ph-sv-input|talk or type|sister|voice|chat|ask|prompt/i.test(e.id + ' ' + e.placeholder)
    );
    if (!input) throw new Error('Missing /phone sister input');
    input.value = 'Offline phone workload check.';
    const sendBtn = __zoeElements.find(e =>
      e.tagName === 'BUTTON' && /sendPhoneSisterChat\\s*\\(\\s*\\)/i.test(e._onclick || '')
    );
    if (!sendBtn) throw new Error('Missing sendPhoneSisterChat() button in /phone HTML');
    sendBtn.click();
    await new Promise(r => setImmediate(r));
    return { preCount, postCount: log ? log.children.length : 0, spoken: __zoeTestSpoken.length, audio: __zoeTestAudio.length };
    """
    eval_res = node_eval_offline_html(p_body.decode("utf-8"), probe_js, tmp_path, filename="w2_phone_offline.js")
    res = eval_res["result"]
    assert res["postCount"] > res["preCount"], f"Phone offline workload rendered no turn: {res}"
    assert res["spoken"] >= 1 or res["audio"] >= 1


def test_t4_w3_android_compiled_multi_sister_conversation_and_kokoro_session(
    tmp_path: Path,
    mock_kokoro_server: dict,
    closed_loopback_port: int,
) -> None:
    """W3: Compile Android core, pass existing JUnit4, run multi-sister brain+voice+Kokoro/offline Java session, verify UI wiring."""
    compiled = compile_pure_java_subset(tmp_path)
    test_dir = REPO_ROOT / "mobile" / "android" / "app" / "src" / "test" / "java" / "research" / "zoetic" / "zoe"
    candidates = [
        ("ZoeBrainAndVoiceTest.java", "research.zoetic.zoe.ZoeBrainAndVoiceTest"),
        ("ElizaGemClientTest.java", "research.zoetic.zoe.ElizaGemClientTest"),
        ("ConversationResponseTest.java", "research.zoetic.zoe.ConversationResponseTest"),
        ("SisterRegistryAndVoiceTest.java", "research.zoetic.zoe.SisterRegistryAndVoiceTest"),
    ]
    j_files = [test_dir / fname for fname, _ in candidates if (test_dir / fname).is_file()]
    j_classes = [fq for fname, fq in candidates if (test_dir / fname).is_file()]
    jproc = run_junit_classes(compiled["build_dir"], compiled["classpath"], j_files, j_classes)
    assert jproc.returncode == 0 and "OK (" in jproc.stdout

    probe = r'''
package research.zoetic.zoe;

import java.lang.reflect.Method;
import java.lang.reflect.Modifier;
import java.util.*;

public class ProbeW3Session {
    static Object invokeBrain(ZoeBrainEngine brain, String sister, String prompt) throws Exception {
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
                return n.contains("forsister") || n.contains("assister")
                    ? m.invoke(brain, sister, prompt)
                    : m.invoke(brain, prompt, sister);
            }
        }
        return null;
    }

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
        String okEndpoint = args[0];
        String closedEndpoint = args[1];

        ZoeBrainEngine brain = new ZoeBrainEngine(null);
        Method voiceM = null;
        for (Method m : ZoeNativeVoice.class.getDeclaredMethods()) {
            Class<?>[] pt = m.getParameterTypes();
            if (m.getReturnType() == short[].class && pt.length == 2 && pt[0] == String.class && pt[1] == String.class) {
                voiceM = m;
                break;
            }
        }
        Method kokoroM = findKokoroMethod();
        if (voiceM == null || kokoroM == null) {
            throw new AssertionError("Missing Android M3 methods: voice=" + voiceM + " kokoro=" + kokoroM);
        }
        voiceM.setAccessible(true);
        kokoroM.setAccessible(true);

        Set<Long> checksums = new HashSet<>();
        String uniformSpeech = "Session calibration signal for Android sisters.";
        for (String sister : new String[]{"zoe", "eliza", "flora", "lumen", "clara"}) {
            Object rep = invokeBrain(brain, sister, "Session question for " + sister);
            if (rep == null) throw new AssertionError("Missing ZoeBrainEngine sister respond method");
            String txt = String.valueOf(rep.getClass().getDeclaredField("reply").get(rep));
            if (txt.trim().length() < 15) throw new AssertionError("Short reply for " + sister);
            short[] pcm = voiceM.getName().toLowerCase(Locale.ROOT).contains("sister")
                ? (short[]) voiceM.invoke(null, sister, uniformSpeech)
                : (short[]) voiceM.invoke(null, uniformSpeech, sister);
            if (pcm.length < 2000) throw new AssertionError("Short PCM for " + sister);
            int maxAbs = 0;
            long sum = 0;
            for (short s : pcm) {
                maxAbs = Math.max(maxAbs, Math.abs((int) s));
                sum = sum * 31L + s;
            }
            if (maxAbs <= 500) throw new AssertionError("Zero/silent PCM for " + sister);
            checksums.add(sum);
        }
        if (checksums.size() < 4) throw new AssertionError("Non-distinct PCM across session sisters");

        Object receiver = Modifier.isStatic(kokoroM.getModifiers()) ? null : new ElizaGemClient();
        byte[] wav = kokoroM.getParameterTypes().length == 3
            ? (byte[]) kokoroM.invoke(receiver, okEndpoint, "Hello Kokoro session", "stock:bf_lily")
            : (byte[]) kokoroM.invoke(receiver, okEndpoint, "Hello Kokoro session");
        if (wav == null || wav.length <= 44 || wav[0] != 'R' || wav[1] != 'I' || wav[2] != 'F' || wav[3] != 'F') {
            throw new AssertionError("Mock Kokoro WAV missing/invalid");
        }

        try {
            if (kokoroM.getParameterTypes().length == 3) {
                kokoroM.invoke(receiver, closedEndpoint, "Offline", "zoe");
            } else {
                kokoroM.invoke(receiver, closedEndpoint, "Offline");
            }
        } catch (Throwable ignored) {}
        System.out.println("ANDROID_W3_OK");
    }
}
'''
    out = run_java_probe(
        compiled["build_dir"],
        compiled["classpath"],
        "ProbeW3Session",
        probe,
        tmp_path,
        args=(mock_kokoro_server["base_url"], f"http://127.0.0.1:{closed_loopback_port}"),
    )
    assert "ANDROID_W3_OK" in out
    assert mock_kokoro_server["requests"] and mock_kokoro_server["requests"][-1]["body"].get("voice") == "stock:bf_lily"

    java_dir = REPO_ROOT / "mobile" / "android" / "app" / "src" / "main" / "java" / "research" / "zoetic" / "zoe"
    reg_low = (java_dir / "SisterRegistry.java").read_text(encoding="utf-8").lower()
    for key in ALL_10_PERSONA_KEYS:
        assert f'"{key}"' in reg_low, f"SisterRegistry.java missing {key!r}"
    for act in ("ConversationActivity.java", "ZoeLiveActivity.java"):
        low = (java_dir / act).read_text(encoding="utf-8").lower()
        assert "sisterregistry" in low and "zoenativevoice" in low and "speechrecognizer" in low, (
            f"{act} missing SisterRegistry/ZoeNativeVoice/SpeechRecognizer wiring"
        )


def test_t4_w4_apple_native_multi_sister_voice_and_live_view_parity_session() -> None:
    """W4: Full Apple iOS/iPadOS/Fold codebase structural, Xcode target, 10-persona profile, Kokoro+offline & ATS session."""
    apple_zoe = REPO_ROOT / "mobile" / "apple" / "Zoe"
    zoe_core = REPO_ROOT / "mobile" / "shared" / "Sources" / "ZoeCore"
    swift_files = sorted(list(apple_zoe.glob("*.swift")) + list(zoe_core.glob("*.swift")))
    for sf in swift_files:
        errs = check_swift_balanced_delimiters(sf)
        assert not errs, f"{sf.name}: {errs}"

    pbx = parse_pbxproj_files(REPO_ROOT / "mobile" / "apple" / "Zoe.xcodeproj" / "project.pbxproj")
    source_paths = {pbx["file_refs"][rid]["path"] for rid in pbx["source_file_ref_ids"] if rid in pbx["file_refs"]}
    for sf in sorted(apple_zoe.glob("*.swift")):
        assert sf.name in source_paths, f"{sf.name} not registered in Xcode project.pbxproj"
    for core_name in ("ZoeSisters.swift", "ZoeBrainEngine.swift", "MultiAiClient.swift"):
        assert core_name in source_paths, f"{core_name} not registered in Xcode project.pbxproj"

    sisters_txt = (zoe_core / "ZoeSisters.swift").read_text(encoding="utf-8")
    voice_txt = (apple_zoe / "ZoeNativeVoice.swift").read_text(encoding="utf-8")
    conv_txt = (apple_zoe / "ConversationView.swift").read_text(encoding="utf-8")
    live_txt = (apple_zoe / "ZoeLiveView.swift").read_text(encoding="utf-8")
    brain_txt = (zoe_core / "ZoeBrainEngine.swift").read_text(encoding="utf-8")
    multiai_txt = (zoe_core / "MultiAiClient.swift").read_text(encoding="utf-8")
    tests_txt = (REPO_ROOT / "mobile" / "shared" / "Tests" / "ZoeCoreTests" / "ZoeCoreTests.swift").read_text(encoding="utf-8")

    sisters_low = sisters_txt.lower()
    for key, spec in CANONICAL_PERSONAS.items():
        assert f'key: "{key}"' in sisters_low, f"ZoeSisters.swift missing persona {key!r}"
        assert spec["kokoro_voice"].lower() in sisters_low, f"ZoeSisters.swift missing kokoroVoiceId for {key!r}"

    assert "sistervoiceprofile" in voice_txt.lower() and "kokoroperformurl" in voice_txt.lower()
    assert "zoesisters.allpersonas" in conv_txt.lower() and "zoenativevoice" in conv_txt.lower()
    assert "zoesisters.allpersonas" in live_txt.lower() and "zoenativevoice" in live_txt.lower()
    assert "sisterreply" in brain_txt.lower() and "zoesisters.resolve" in brain_txt.lower()
    assert "8766" in multiai_txt and "/api/perform" in multiai_txt and "systemprompt(for" in multiai_txt.lower()
    assert "zoesisters.allpersonas" in tests_txt.lower() and "kokoroperformurl" in tests_txt.lower()

    with (apple_zoe / "Info.plist").open("rb") as fh:
        plist = plistlib.load(fh)
    assert plist.get("NSAppTransportSecurity", {}).get("NSAllowsLocalNetworking") is True


def test_t4_w5_full_production_compliance_elegance_seal_tos_audit(
    isolated_home: Path,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """W5: Complete production release readiness gate (desktop --self-test, voice 14/14, observatory 6/6, elegance 0 C/D, ToS exit 0, remote)."""
    ensure_monorepo_sys_path()
    from guiai.gem.code_elegance_analyzer import audit_zoe_monorepo_elegance

    desk_proc = subprocess.run(
        [PYTHON_BIN, str(REPO_ROOT / "desktop" / "zoe_desktop.py"), "--self-test"],
        cwd=str(REPO_ROOT),
        env={"HOME": str(isolated_home), "PYTHONDONTWRITEBYTECODE": "1", "PATH": "/usr/bin:/bin"},
        capture_output=True,
        text=True,
        timeout=25,
    )
    assert desk_proc.returncode == 0 and "Zoe Desktop self-test PASS" in desk_proc.stdout

    voice_json = tmp_path / "w5-voice.json"
    v_proc = subprocess.run(
        [PYTHON_BIN, str(REPO_ROOT / "scripts" / "verify_zoe_voice.py"), "--output", str(voice_json), "--json"],
        cwd=str(REPO_ROOT),
        capture_output=True,
        text=True,
        timeout=120,
    )
    assert v_proc.returncode == 0
    assert json.loads(voice_json.read_text(encoding="utf-8"))["checks_passed"] == 14

    obs_mod = load_module_from_path("verify_obs_w5", REPO_ROOT / "scripts" / "verify_observatory_and_packages.py")
    obs_json = tmp_path / "w5-obs.json"
    monkeypatch.setattr(obs_mod, "REPORT_PATH", obs_json)
    assert obs_mod.run_checks() == 0
    assert json.loads(obs_json.read_text(encoding="utf-8"))["passed"] == 6

    elegance = audit_zoe_monorepo_elegance(str(REPO_ROOT))
    assert elegance["monorepo_summary"]["grade_distribution"]["C"] == 0
    assert elegance["monorepo_summary"]["grade_distribution"]["D"] == 0

    tos_proc = subprocess.run(
        [PYTHON_BIN, str(GITHUB_TOS_AUDIT_PATH), ".", "--no-fetch", "--min-severity", "MEDIUM", "--fail-on", "MEDIUM"],
        cwd=str(REPO_ROOT),
        capture_output=True,
        text=True,
        timeout=120,
    )
    assert tos_proc.returncode == 0

    matched, total, _ = verify_sha256sums_orbit(REPO_ROOT)
    assert matched == total and total >= 47
    check_sealed_protected_files_intact(REPO_ROOT)

    rem = subprocess.run(["git", "remote", "-v"], cwd=str(REPO_ROOT), capture_output=True, text=True, timeout=15)
    assert "Nicholas-Michael-Kloster/Zoe" in rem.stdout and "Nicholas-Kloster/" not in rem.stdout
