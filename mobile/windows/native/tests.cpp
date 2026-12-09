#include "sha256.hpp"
#include "trinity_core.hpp"

#include <cmath>
#include <cstdint>
#include <filesystem>
#include <fstream>
#include <iostream>
#include <stdexcept>
#include <thread>
#include <vector>

using namespace trinity;

namespace {

void check(bool condition, const char* message) {
    if (!condition) throw std::runtime_error(message);
}

void check_near(double actual, double expected, double tolerance, const char* message) {
    if (!std::isfinite(actual) || std::abs(actual - expected) > tolerance) {
        throw std::runtime_error(message);
    }
}

void measurements() {
    check(sha256("abc") == "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad", "SHA-256 mismatch");
    const auto parsed = Json::parse("{\"a\":[1,true,null,\"zoe\"]}");
    check(parsed.at("a").array().size() == 4, "JSON parser mismatch");
    check(Json::parse(parsed.dump()).dump() == parsed.dump(), "JSON roundtrip mismatch");
    const auto example = measure({0.70, 0.20, 0.08, 0.02}, 0.05);
    check(example.zoe.accessible == 3 && example.tiny.counts.accessible == 3, "worked example mismatch");
    check(example.tiny.request == "800200000A0666599A199A0A3D028F", "Tiny request mismatch");
    check(example.tiny.response == "00030001000406669000", "Tiny response mismatch");
    check(measure({0.70, 0.20, 0.08, 0.02}, 0.20).zoe.accessible == 1, "strict equality mismatch");
    check(measure({0.25, 0.25, 0.25, 0.25}, 1).zoe.accessible == 0, "tau one mismatch");
    check(measure({1, 0, 0}, 0).zoe.accessible == 1, "zero probabilities mismatch");
    const auto restored = measurement_from_json(measurement_json(example));
    check(restored.tiny.request == example.tiny.request, "measurement roundtrip mismatch");
    check(restored.kloster.witness_request == example.kloster.witness_request, "kloster witness roundtrip mismatch");
    check(restored.kloster.witness_response == example.kloster.witness_response, "kloster response roundtrip mismatch");
    bool rejected = false;
    try { measure({0.5, 0.4}, 0.05); } catch (const std::exception&) { rejected = true; }
    check(rejected, "invalid sum was accepted");
    std::vector<double> uniform(64, 1.0 / 64);
    check(measure(uniform, 0).tiny.request.size() == 270, "maximum request mismatch");
    check(measure(uniform, 0).tiny.response == "00400000004000009000", "uniform witness mismatch");
    check(measure({0.1, 0.2, 0.3, 0.4}, 0.2).tiny.request == "800200000A199A0CCD199A26663333", "mixed decimal witness mismatch");
    check(measure({0.25, 0.25, 0.25, 0.25}, 0.25).tiny.response == "00000004000420009000", "threshold equality witness mismatch");
    check(measure({0.00001, 0.99999}, 0.00001).tiny.request == "8002000006000000008000", "small decimal witness mismatch");
    check(measure({0.3333333333333333, 0.3333333333333333, 0.3333333333333334}, 0.3333333333333333).tiny.request
        == "80020000082AAB2AAB2AAA2AAB", "large-remainder witness mismatch");
}

void kloster_witness() {
    // Exhaustive 32,769-value Q0.15 square_q15 parity with ZoeCard.java
    for (int v = 0; v <= scale; ++v) {
        const int expected = static_cast<int>((static_cast<std::int64_t>(v) * v) >> 15);
        check(square_q15(v) == expected, "exhaustive square_q15 mismatch");
    }
    bool neg_rejected = false;
    try { square_q15(-1); } catch (const std::exception&) { neg_rejected = true; }
    check(neg_rejected, "square_q15 accepted negative input");
    bool hi_rejected = false;
    try { square_q15(scale + 1); } catch (const std::exception&) { hi_rejected = true; }
    check(hi_rejected, "square_q15 accepted > 32768");

    // Worked example: [0.70, 0.20, 0.08, 0.02], tau_min=0.05, tau_max=0.25
    const auto example = measure({0.70, 0.20, 0.08, 0.02}, 0.05, 0.25);
    check(example.kloster.a_min == 3, "INS 0x03 a_min mismatch");
    check(example.kloster.a_max == 1, "INS 0x03 a_max mismatch");
    check(example.kloster.k_band_q15 == 12453, "INS 0x03 k_band_q15 mismatch");
    check(example.kloster.m2_q15 == 17588, "INS 0x03 m2_q15 mismatch");
    check(example.kloster.witness_request == "800300000C06662000599A199A0A3D028F", "INS 0x03 witness request mismatch");
    check(example.kloster.witness_response == "0003000130A544B49000", "INS 0x03 witness response mismatch");
    check_near(example.kloster.k_band, 0.38, 1e-12, "Kloster kBand mismatch");
    check_near(example.kloster.m2, 0.5368, 1e-12, "Kloster m2 mismatch");
    check_near(example.kloster.m2_sqrt, std::sqrt(0.5368), 1e-12, "Kloster m2Sqrt mismatch");
    const double expected_m4 = std::pow(
        std::pow(0.70, 4.0) + std::pow(0.20, 4.0) + std::pow(0.08, 4.0) + std::pow(0.02, 4.0),
        0.25);
    check_near(example.kloster.m4_quartic, expected_m4, 1e-12, "Kloster m4Quartic mismatch");

    // Verify additive JSON schema fields
    const auto json = measurement_json(example);
    const auto& kloster = json.at("kloster");
    check_near(kloster.at("kBand").number(), 0.38, 1e-12, "JSON kloster.kBand mismatch");
    check_near(kloster.at("m2").number(), 0.5368, 1e-12, "JSON kloster.m2 mismatch");
    check_near(kloster.at("m2Sqrt").number(), std::sqrt(0.5368), 1e-12, "JSON kloster.m2Sqrt mismatch");
    check_near(kloster.at("m4Quartic").number(), expected_m4, 1e-12, "JSON kloster.m4Quartic mismatch");
    check(kloster.at("kBandQ15").integer() == 12453, "JSON kloster.kBandQ15 mismatch");
    check(kloster.at("m2Q15").integer() == 17588, "JSON kloster.m2Q15 mismatch");
    check(kloster.at("witnessRequest").string() == "800300000C06662000599A199A0A3D028F", "JSON witnessRequest mismatch");
    check(kloster.at("witnessResponse").string() == "0003000130A544B49000", "JSON witnessResponse mismatch");
    check(kloster.at("epistemicFirewall").string() == epistemic_firewall, "JSON epistemicFirewall mismatch");
    check(kloster.at("constitutional").at("advisory_only").boolean(), "JSON advisory_only mismatch");
    check(!kloster.at("constitutional").at("clinical_action_authorized").boolean(), "JSON clinical_action mismatch");

    // Uniform [0.25 x 4] with [0.0, 1.0]
    const auto uni4 = measure({0.25, 0.25, 0.25, 0.25}, 0.0, 1.0);
    check_near(uni4.kloster.k_band, 1.0, 1e-12, "uniform kBand mismatch");
    check_near(uni4.kloster.m2, 0.25, 1e-12, "uniform m2 mismatch");
    check_near(uni4.kloster.m2_sqrt, 0.5, 1e-12, "uniform m2Sqrt mismatch");
    check_near(uni4.kloster.m4_quartic, std::pow(0.25, 0.75), 1e-12, "uniform m4Quartic mismatch");
    check(uni4.kloster.k_band_q15 == 32768 && uni4.kloster.m2_q15 == 8192, "uniform Q15 witness mismatch");
    check(uni4.kloster.witness_response == "00040000800020009000", "uniform INS 0x03 response mismatch");

    // Degenerate high tau > default tau_max clamps tauMax to tau
    const auto high_tau = measure({0.70, 0.20, 0.08, 0.02}, 0.60);
    check_near(high_tau.kloster.tau_max, 0.60, 1e-12, "high tau clamp mismatch");
    check_near(high_tau.kloster.k_band, 0.0, 1e-12, "high tau kBand mismatch");
    check(high_tau.kloster.k_band_q15 == 0, "high tau kBandQ15 mismatch");
    check(high_tau.kloster.witness_response.substr(16) == "9000", "high tau SW mismatch");

    // Point mass [1, 0, 0] with [0, 1]
    const auto point = measure({1.0, 0.0, 0.0}, 0.0, 1.0);
    check(point.kloster.a_min == 1 && point.kloster.a_max == 0, "point mass witness counts mismatch");
    check(point.kloster.k_band_q15 == 32768 && point.kloster.m2_q15 == 32768, "point mass Q15 witness mismatch");

    // Max-length 64 uniform vector INS 0x03 APDU length = (5 + 4 + 128) * 2 = 274 hex chars
    std::vector<double> uniform64(64, 1.0 / 64.0);
    const auto max64 = measure(uniform64, 0.0, 1.0);
    check(max64.kloster.witness_request.size() == 274, "max64 INS 0x03 request length mismatch");
    check(max64.kloster.k_band_q15 == 32768 && max64.kloster.m2_q15 == 512, "max64 INS 0x03 values mismatch");

    // Backward compatibility: legacy JSON without "kloster" reloads cleanly
    auto legacy_obj = json.object();
    legacy_obj.erase("kloster");
    const auto legacy_restored = measurement_from_json(Json(legacy_obj));
    check(legacy_restored.kloster.witness_response == "0003000130A544B49000", "legacy JSON reload mismatch");
}

void shared_state() {
    State state;
    state.measure("android", {0.70, 0.20, 0.08, 0.02}, 0.05);
    state.measure("laptop", {0.70, 0.20, 0.08, 0.02}, 0.20);
    auto snapshot = state.snapshot();
    check(snapshot.at("revision").integer() == 2, "shared revision mismatch");
    check(snapshot.at("events").array().size() == 2, "shared events mismatch");
    check(snapshot.at("active").at("zoe").at("accessible").integer() == 1, "active result mismatch");
    check(snapshot.at("organization").string() == "Nuclide Research", "organization mismatch");
    state.reset("apple");
    check(state.snapshot().at("events").array().empty(), "reset did not clear live view");
}

void nextos_and_aza_sources() {
    State state;
    const auto first = state.measure("nextos", {0.70, 0.20, 0.08, 0.02}, 0.05);
    check(first.at("events").array().back().at("source").string() == "nextos", "nextos source mismatch");
    check(first.at("active").at("kloster").at("witnessRequest").string() == "800300000C06662000599A199A0A3D028F",
          "nextos witnessRequest mismatch");
    check(first.at("active").at("kloster").at("witnessResponse").string() == "0003000130A544B49000",
          "nextos witnessResponse mismatch");

    const auto second = state.measure("aza", {0.25, 0.25, 0.25, 0.25}, 0.0, 1.0);
    check(second.at("events").array().back().at("source").string() == "aza", "aza source mismatch");
    check(second.at("active").at("kloster").at("kBandQ15").integer() == 32768, "aza kBandQ15 mismatch");
    check(second.at("active").at("kloster").at("m2Q15").integer() == 8192, "aza m2Q15 mismatch");

    const auto reset_snap = state.reset("aza");
    check(reset_snap.at("events").array().empty(), "aza reset failed");

    bool invalid_rejected = false;
    try { state.measure("tiny", {1.0}, 0.0); } catch (const std::exception&) { invalid_rejected = true; }
    check(invalid_rejected, "invalid source tiny was accepted");
}

void concurrent_state() {
    State state;
    std::vector<std::thread> workers;
    const char* sources[] = {"android", "laptop", "nextos", "aza"};
    for (int index = 0; index < 24; ++index) {
        workers.emplace_back([&, index] {
            state.measure(sources[index % 4], {1.0}, 0.0);
        });
    }
    for (auto& worker : workers) worker.join();
    auto snapshot = state.snapshot();
    check(snapshot.at("revision").integer() == 24, "concurrent revision mismatch");
    const auto& events = snapshot.at("events").array();
    for (std::size_t index = 0; index < events.size(); ++index) {
        check(events[index].at("ordinal").integer() == static_cast<int>(index + 1), "concurrent order mismatch");
    }
}

void journal() {
    const auto directory = std::filesystem::temp_directory_path() / "zoe-native-journal-test";
    std::filesystem::remove_all(directory);
    std::filesystem::create_directory(directory);
    const auto path = directory / "memory.jsonl";
    {
        Journal journal(path);
        State state(&journal);
        state.measure("android", {0.70, 0.20, 0.08, 0.02}, 0.05);
        state.reset("laptop");
        state.measure("apple", {0.25, 0.25, 0.25, 0.25}, 0.25);
        state.measure("nextos", {0.70, 0.20, 0.08, 0.02}, 0.05, 0.30);
        state.measure("aza", {0.25, 0.25, 0.25, 0.25}, 0.0, 1.0);
        check(journal.size() == 5, "journal size mismatch");
    }
    {
        Journal journal(path);
        State state(&journal);
        check(state.revision() == 5, "journal revision mismatch");
        const auto snap = state.snapshot();
        check(snap.at("events").array().size() == 3, "journal live history mismatch");
        check(snap.at("events").array()[1].at("source").string() == "nextos", "journal nextos source mismatch");
        check(snap.at("events").array()[2].at("source").string() == "aza", "journal aza source mismatch");
        check(snap.at("active").at("kloster").at("kBandQ15").integer() == 32768, "journal kloster reload mismatch");
        check(snap.at("active").at("kloster").at("m2Q15").integer() == 8192, "journal m2Q15 reload mismatch");
    }
    // Verify legacy pre-G5 journal record (without "kloster") still reloads cleanly
    const auto legacy_path = directory / "legacy.jsonl";
    {
        const auto m = measure({0.70, 0.20, 0.08, 0.02}, 0.05);
        auto active_obj = measurement_json(m).object();
        active_obj.erase("kloster");
        auto event_obj = active_obj;
        event_obj["ordinal"] = 1;
        event_obj["source"] = "android";
        Json::Object body{
            {"sequence", 1}, {"revision", 1}, {"previous", std::string(64, '0')},
            {"kind", "measure"}, {"source", "android"},
            {"active", Json(active_obj)}, {"event", Json(event_obj)},
        };
        auto record = body;
        record["hash"] = sha256(Json(body).dump());
        std::ofstream out(legacy_path, std::ios::binary | std::ios::trunc);
        out << Json(record).dump() << '\n';
    }
    {
        Journal legacy_journal(legacy_path);
        State legacy_state(&legacy_journal);
        check(legacy_state.revision() == 1, "legacy journal revision mismatch");
        check(legacy_state.snapshot().at("active").at("kloster").at("witnessResponse").string() == "0003000130A544B49000",
              "legacy journal kloster reconstruction mismatch");
    }
    {
        std::fstream file(path, std::ios::in | std::ios::out | std::ios::binary);
        std::string line;
        std::getline(file, line);
        file.seekp(0);
        line[0] = line[0] == 'X' ? 'Y' : 'X';
        file << line;
    }
    bool rejected = false;
    try { Journal edited(path); } catch (const std::exception&) { rejected = true; }
    check(rejected, "edited journal was accepted");
    std::filesystem::remove_all(directory);
}

}  // namespace

int main() {
    try {
        measurements();
        kloster_witness();
        shared_state();
        nextos_and_aza_sources();
        concurrent_state();
        journal();
        std::cout << "Native Trinity core: 6 suites passed (incl. 32,769 Q0.15 square_q15, INS 0x03, nextos/aza, legacy & new journal)\n";
        return 0;
    } catch (const std::exception& error) {
        std::cerr << "Native Trinity test failed: " << error.what() << '\n';
        return 1;
    }
}
