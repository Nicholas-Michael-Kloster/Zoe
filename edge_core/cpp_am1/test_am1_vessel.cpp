#include "am1_vessel.hpp"

#include <cstdlib>
#include <iostream>
#include <string>

using namespace zoe::am1;

static int test_listen_only_and_constitutional() {
    Am1TelemetryVessel vessel;
    Can20BFrame f{};
    f.arb_id = 0x100;
    f.dlc = 8;
    f.timestamp_ms = 10.0;
    if (vessel.transmit_frame(f)) return 1;
    auto st = vessel.status();
    if (!st.listen_only_enforced || !st.advisory_only || st.clinical_action_authorized) return 2;
    if (CAN_BITRATE_KBPS != 1000u || TELEMETRY_HZ != 100u || MAX_SYNC_JITTER_MS != 10.0) return 3;
    return 0;
}

static int test_100hz_sync_budget() {
    Am1TelemetryVessel vessel;
    Can20BFrame f1{0x100, 8, {0}, 0.0};
    Can20BFrame f2{0x101, 8, {0}, 10.5};
    Can20BFrame f3{0x102, 8, {0}, 20.2};
    if (!vessel.ingest_frame(f1)) return 1;
    if (!vessel.ingest_frame(f2)) return 2;
    if (!vessel.ingest_frame(f3)) return 3;
    if (!vessel.status().sync_within_budget) return 4;
    if (vessel.rx_count() != 3u) return 5;
    return 0;
}

static int test_sync_jitter_violation_detected() {
    Am1TelemetryVessel vessel;
    Can20BFrame f1{0x100, 8, {0}, 0.0};
    Can20BFrame f2{0x103, 8, {0}, 25.0}; /* dt=25ms => jitter 15ms > 10.0ms */
    if (!vessel.ingest_frame(f1)) return 1;
    if (vessel.ingest_frame(f2)) return 2;
    if (vessel.status().sync_within_budget) return 3;
    return 0;
}

static int test_dual_channel_estop_halts_ingest() {
    Am1TelemetryVessel vessel(true, true);
    vessel.set_dual_estop(true, false);
    if (vessel.dual_estop_healthy()) return 1;
    Can20BFrame f1{0x100, 8, {0}, 0.0};
    if (vessel.ingest_frame(f1)) return 2;
    if (vessel.rx_count() != 0u) return 3;
    return 0;
}

int main(int argc, char **argv) {
    std::string mode = (argc > 1) ? argv[1] : "all";
    if (mode == "listen_only") return test_listen_only_and_constitutional();
    if (mode == "sync_ok")     return test_100hz_sync_budget();
    if (mode == "sync_jitter") return test_sync_jitter_violation_detected();
    if (mode == "dual_estop")  return test_dual_channel_estop_halts_ingest();
    int rc = 0;
    rc |= test_listen_only_and_constitutional();
    rc |= test_100hz_sync_budget();
    rc |= test_sync_jitter_violation_detected();
    rc |= test_dual_channel_estop_halts_ingest();
    if (rc == 0) {
        std::cout << "AM-1 C++17 VESSEL SUITE: 4/4 PASS\n";
    }
    return rc;
}
