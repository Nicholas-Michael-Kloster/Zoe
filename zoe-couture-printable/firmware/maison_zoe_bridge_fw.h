/* ==========================================================================
 * Maison Zoe Carbon v5.0 - Smart-Glasses & Perioral/Upper-Limb Bridge Firmware
 * Target MCU : Nordic nRF5340-QKAA / nRF54H20 (ARM Cortex-M33 DSP + FPU)
 * License    : 100% Free Open Release (Non-Clinical Computational Research)
 * Invariants : advisory_only=1, clinical_action_authorized=0, cure_claim=0
 * ========================================================================== */
#ifndef MAISON_ZOE_BRIDGE_FW_H
#define MAISON_ZOE_BRIDGE_FW_H

#include <stdint.h>
#include <stddef.h>

#ifdef __cplusplus
extern "C" {
#endif

#define MZ_NUM_PERIORAL_NODES      4U   /* Node A Jestrum, B VertLabret, C/D Dahlia */
#define MZ_NUM_TMR_SENSORS         4U   /* 4x Nose-Bridge 3-Axis TMR @ 400 Hz */
#define MZ_SAMPLE_RATE_HZ          400.0f
#define MZ_GATT_REG_MOUNT_CFG      0x04U

/* GATT Register 0x04: MOUNT_TOPOLOGY_CFG per-node values (Addendum Rev 1.1 Sec 5) */
typedef enum {
    MZ_MOUNT_DISABLED        = 0x00,
    MZ_MOUNT_PIERCED_TI_TOP  = 0x01, /* -0.85 mm normal offset, 1.00x PWM scale */
    MZ_MOUNT_CUFF_4D_SMP     = 0x02  /* -1.45 mm normal offset, 1.12x (+12%) PWM scale */
} mz_mount_topology_t;

typedef enum {
    MZ_EVENT_NONE               = 0x00,
    MZ_EVENT_BILABIAL_PLOSIVE   = 0x01,
    MZ_EVENT_STUTTER_LOCK_BLOCK = 0x02, /* >350 ms isometric lock or 8-15 Hz tremor */
    MZ_EVENT_DOUBLE_LIP_PRESS   = 0x04  /* Silent word-retrieval HUD/whisper trigger */
} mz_speech_event_t;

typedef struct {
    float x_mm;
    float y_mm;
    float z_mm;
} mz_vec3_t;

typedef struct {
    mz_mount_topology_t mount_cfg;
    mz_vec3_t           pos_mm;        /* Estimated dipole center in glasses frame */
    mz_vec3_t           skin_pos_mm;   /* Mount-offset-corrected vermilion surface point */
    mz_vec3_t           vel_mm_s;
    mz_vec3_t           dipole_am2;    /* Calibrated orthogonal N52 moment vector */
    mz_vec3_t           surface_nrm;   /* Outward labial normal unit vector */
} mz_node_state_t;

typedef struct {
    uint16_t pwm_freq_hz;      /* 120 - 180 Hz Pacinian/Meissner labial band */
    uint8_t  pwm_duty_pct;     /* Scaled by +12% automatically when mount == 0x02 */
    uint16_t burst_remain_ms;  /* 15 - 30 ms tactile pacing burst countdown */
} mz_rim_coil_cmd_t;

typedef struct {
    mz_node_state_t   nodes[MZ_NUM_PERIORAL_NODES];
    mz_vec3_t         tmr_pos_mm[MZ_NUM_TMR_SENSORS];
    uint32_t          tick_count;
    uint16_t          lock_samples;
    uint16_t          last_press_tick;
    uint8_t           press_armed;
    float             prev_aperture_mm;
    float             tremor_band_energy;
    mz_rim_coil_cmd_t coil_cmd;
} mz_bridge_ctx_t;

void mz_bridge_init(mz_bridge_ctx_t *ctx);

int mz_gatt_write_mount_cfg(mz_bridge_ctx_t *ctx, uint8_t node_idx, uint8_t cfg_val);

float mz_node_normal_offset_mm(mz_mount_topology_t cfg);

float mz_node_pwm_scale(mz_mount_topology_t cfg);

void mz_biot_savart_dipole_T(
    mz_vec3_t sensor_mm,
    mz_vec3_t dipole_pos_mm,
    mz_vec3_t moment_am2,
    float out_b_tesla[3]
);

mz_speech_event_t mz_bridge_step_400hz(
    mz_bridge_ctx_t *ctx,
    const float tmr_meas_tesla[MZ_NUM_TMR_SENSORS][3],
    const float ref_tmr_tesla[3]
);

size_t mz_pack_gatt_telemetry_frame(
    const mz_bridge_ctx_t *ctx,
    mz_speech_event_t event_flags,
    uint8_t out_buf[20]
);

uint16_t mz_crc16_ccitt(const uint8_t *data, size_t len);

#ifdef __cplusplus
}
#endif

#endif /* MAISON_ZOE_BRIDGE_FW_H */
