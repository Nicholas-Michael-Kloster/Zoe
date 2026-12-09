#ifndef ZOE_AM1_VESSEL_HPP
#define ZOE_AM1_VESSEL_HPP

#include <cmath>
#include <cstdint>
#include <string>

namespace zoe::am1 {

/* AM-1 Rev A Listen-Only Telemetry Vessel Contract (Nuclide Research). */
inline constexpr uint32_t CAN_BITRATE_KBPS = 1000u;
inline constexpr uint32_t TELEMETRY_HZ = 100u;
inline constexpr double   MAX_SYNC_JITTER_MS = 10.0;
inline constexpr bool     HARDWARE_LISTEN_ONLY = true;
inline constexpr bool     ADVISORY_ONLY = true;
inline constexpr bool     CLINICAL_ACTION_AUTHORIZED = false;

struct Can20BFrame {
    uint32_t arb_id{0};
    uint8_t  dlc{0};
    uint8_t  data[8]{0, 0, 0, 0, 0, 0, 0, 0};
    double   timestamp_ms{0.0};
};

struct VesselStatus {
    bool   listen_only_enforced{HARDWARE_LISTEN_ONLY};
    bool   estop_channel_a_ok{true};
    bool   estop_channel_b_ok{true};
    bool   sync_within_budget{true};
    double last_jitter_ms{0.0};
    bool   advisory_only{ADVISORY_ONLY};
    bool   clinical_action_authorized{CLINICAL_ACTION_AUTHORIZED};
};

class Am1TelemetryVessel {
public:
    explicit Am1TelemetryVessel(bool estop_a_ok = true, bool estop_b_ok = true)
        : estop_a_ok_(estop_a_ok), estop_b_ok_(estop_b_ok) {}

    /* Physically listen-only: transmitting frames is ALWAYS rejected. */
    bool transmit_frame(const Can20BFrame &/*frame*/) const noexcept {
        return false;
    }

    /* Ingest a 100 Hz CAN 2.0B frame (0x100..0x103 hip_exo_h1 range supported). */
    bool ingest_frame(const Can20BFrame &frame) noexcept {
        if (!estop_a_ok_ || !estop_b_ok_) {
            return false;
        }
        if (frame.dlc > 8u) {
            return false;
        }
        if (has_prev_) {
            const double dt = frame.timestamp_ms - prev_ts_ms_;
            const double nominal_ms = 1000.0 / static_cast<double>(TELEMETRY_HZ);
            last_jitter_ms_ = std::fabs(dt - nominal_ms);
            sync_ok_ = (dt >= 0.0) && (last_jitter_ms_ <= MAX_SYNC_JITTER_MS);
        }
        prev_ts_ms_ = frame.timestamp_ms;
        has_prev_ = true;
        ++rx_count_;
        return sync_ok_;
    }

    void set_dual_estop(bool channel_a_ok, bool channel_b_ok) noexcept {
        estop_a_ok_ = channel_a_ok;
        estop_b_ok_ = channel_b_ok;
    }

    bool dual_estop_healthy() const noexcept {
        return estop_a_ok_ && estop_b_ok_;
    }

    uint64_t rx_count() const noexcept { return rx_count_; }

    VesselStatus status() const noexcept {
        VesselStatus st;
        st.listen_only_enforced = HARDWARE_LISTEN_ONLY;
        st.estop_channel_a_ok = estop_a_ok_;
        st.estop_channel_b_ok = estop_b_ok_;
        st.sync_within_budget = sync_ok_;
        st.last_jitter_ms = last_jitter_ms_;
        st.advisory_only = ADVISORY_ONLY;
        st.clinical_action_authorized = CLINICAL_ACTION_AUTHORIZED;
        return st;
    }

private:
    bool     estop_a_ok_{true};
    bool     estop_b_ok_{true};
    bool     has_prev_{false};
    bool     sync_ok_{true};
    double   prev_ts_ms_{0.0};
    double   last_jitter_ms_{0.0};
    uint64_t rx_count_{0};
};

} // namespace zoe::am1

#endif /* ZOE_AM1_VESSEL_HPP */
