/*
 * Nuclide Research ||| - ASan/UBSan Verification Suite for Freestanding C99 GEM-N Tower
 */
#include "gem_n_tower.h"
#include "gem_vdi.h"

#include <assert.h>
#include <stdio.h>
#include <string.h>

static void test_capped_tsallis_waterfilling(void) {
    uint16_t scores[6] = { 28000u, 22000u, 15000u, 8000u, 3000u, 500u };
    uint16_t out[6];
    uint32_t i, sum = 0u;
    int32_t rc = gem_n_capped_tsallis_q15(scores, 6u, 10000u, out);
    assert(rc == GEM_N_OK);
    for (i = 0u; i < 6u; ++i) {
        assert(out[i] <= 10000u);
        sum += out[i];
    }
    assert(sum == GEM_N_Q15_ONE);
    /* Tail leak == 0: lowest candidate must be cleanly zeroed */
    assert(out[5] == 0u);
    /* Anti-cliche plateau: top candidates capped at 10000 */
    assert(out[0] == 10000u);
}

static void test_halbwachs_pre_causal_barrier(void) {
    gem_n_tower_t tower;
    gem_n_cell_snap_t snap;
    uint16_t calm[4] = { 24576u, 4096u, 2048u, 2048u };
    int32_t rc;

    assert(gem_n_tower_init(&tower, 5u, 640u, 400u, 512u) == GEM_N_OK);
    assert(gem_n_tower_step_cell(&tower, 2u, calm, 4u, 32768u, 0u, GEM_N_MODE_CRYSTALLIZE, &snap) == GEM_N_OK);

    /* Same-tick cross-depth read MUST be rejected with GEM_N_ERR_CAUSAL_CYCLE */
    rc = gem_n_tower_read_neighbor_safe(&tower, 3u, 2u, 1u, &snap);
    assert(rc == GEM_N_ERR_CAUSAL_CYCLE);
    assert(tower.causal_reject_count == 1u);
    assert(tower.obs_never_causal_loop == 1u);

    /* Reading neighbor pre(state) MUST succeed */
    rc = gem_n_tower_read_neighbor_safe(&tower, 3u, 2u, 0u, &snap);
    assert(rc == GEM_N_OK);
}

static void test_calm_sleep_and_fixed_point_halt(void) {
    gem_n_tower_t tower;
    gem_n_tick_summary_t sum;
    uint16_t sharp[4] = { 26214u, 3277u, 1638u, 1639u }; /* Phi_4 ~ 0.80, A_tau = 1 */
    uint8_t k;

    assert(gem_n_tower_init(&tower, 6u, 960u, 600u, 600u) == GEM_N_OK);
    /* Tick 0 -> populate pre */
    for (k = 0u; k < 6u; ++k) {
        assert(gem_n_tower_step_cell(&tower, k, sharp, 4u, 32768u, 0u, GEM_N_MODE_CRYSTALLIZE, NULL) == GEM_N_OK);
    }
    assert(gem_n_tower_commit_tick(&tower, &sum) == GEM_N_OK);

    /* Tick 1 -> L3..L5 MUST sleep at 0 tokens and halt at fixed point d* = 3 */
    for (k = 0u; k < 6u; ++k) {
        assert(gem_n_tower_step_cell(&tower, k, sharp, 4u, 32768u, 0u, GEM_N_MODE_CRYSTALLIZE, NULL) == GEM_N_OK);
    }
    assert(gem_n_tower_commit_tick(&tower, &sum) == GEM_N_OK);
    assert(sum.fixed_point_reached == 1u);
    assert(sum.fixed_point_depth == 3u);
    assert((sum.awake_mask & (1u << 3)) == 0u);
    assert((sum.awake_mask & (1u << 4)) == 0u);
    assert((sum.awake_mask & (1u << 5)) == 0u);
}

static void test_alarm_escalation_and_f16_echo(void) {
    gem_n_tower_t tower;
    gem_n_tick_summary_t sum;
    uint16_t wide[4]   = { 10000u, 9000u, 8000u, 5768u };
    uint16_t narrow[4] = { 30000u, 1000u, 1000u, 768u };
    uint8_t k;

    assert(gem_n_tower_init(&tower, 5u, 640u, 400u, 512u) == GEM_N_OK);
    /* Configure distinct lineages L1=1(Qwen), L2=2(Gemma), L3=3(Granite), and deliberate F16 echo at L4=3(Granite) */
    assert(gem_n_tower_config_cell(&tower, 1u, GEM_N_KIND_HOST_GEM_ROME, 1u, 1u,
                                   "L1 GEM+ROME", 3932u, 16384u, 19661u) == GEM_N_OK);
    assert(gem_n_tower_config_cell(&tower, 2u, GEM_N_KIND_CREATIVE_PT, 2u, 1u,
                                   "L2 CREATIVE-GEMMA", 3932u, 16384u, 19661u) == GEM_N_OK);
    assert(gem_n_tower_config_cell(&tower, 3u, GEM_N_KIND_META_SUPERVISOR, 3u, 6u,
                                   "L3 META-GRANITE", 3932u, 16384u, 19661u) == GEM_N_OK);
    assert(gem_n_tower_config_cell(&tower, 4u, GEM_N_KIND_META_SUPERVISOR, 3u, 3u,
                                   "L4 ECHO-GRANITE", 3932u, 16384u, 19661u) == GEM_N_OK);

    /* Tick 0: wide distribution at L2 */
    for (k = 0u; k < 5u; ++k) {
        assert(gem_n_tower_step_cell(&tower, k, wide, 4u, 32768u, 0u, GEM_N_MODE_DIVERGE, NULL) == GEM_N_OK);
    }
    assert(gem_n_tower_commit_tick(&tower, &sum) == GEM_N_OK);
    /* Depth 4 MUST have detected F16 echo immediately */
    assert((sum.f16_echo_mask & (1u << 4)) != 0u);

    /* Tick 1: unjustified narrowing + taint at L2 */
    assert(gem_n_tower_step_cell(&tower, 0u, wide, 4u, 32768u, 0u, GEM_N_MODE_CRYSTALLIZE, NULL) == GEM_N_OK);
    assert(gem_n_tower_step_cell(&tower, 1u, wide, 4u, 32768u, 0u, GEM_N_MODE_CRYSTALLIZE, NULL) == GEM_N_OK);
    assert(gem_n_tower_step_cell(&tower, 2u, narrow, 4u, 4000u, 1u, GEM_N_MODE_CRYSTALLIZE, NULL) == GEM_N_OK);
    assert(gem_n_tower_step_cell(&tower, 3u, wide, 4u, 32768u, 0u, GEM_N_MODE_CRYSTALLIZE, NULL) == GEM_N_OK);
    assert(gem_n_tower_step_cell(&tower, 4u, wide, 4u, 32768u, 0u, GEM_N_MODE_CRYSTALLIZE, NULL) == GEM_N_OK);
    assert(gem_n_tower_commit_tick(&tower, &sum) == GEM_N_OK);
    assert((sum.taint_mask & (1u << 2)) != 0u);

    /* Tick 2: L3 receives L2's pre-state alarm and wakes up! */
    for (k = 0u; k < 5u; ++k) {
        assert(gem_n_tower_step_cell(&tower, k, wide, 4u, 32768u, 0u, GEM_N_MODE_CRYSTALLIZE, NULL) == GEM_N_OK);
    }
    assert(gem_n_tower_commit_tick(&tower, &sum) == GEM_N_OK);
    assert((sum.awake_mask & (1u << 3)) != 0u);
    assert(tower.cells[3].ipc_down[0] == GEM_N_IPC_POLICY_DOWN);
}

static int32_t vdi_dispatch_trampoline(void *ctx, gem_vdi_pb_t *pb) {
    return gem_vdi_dispatch((gem_vdi_ctx_t *)ctx, pb);
}

static void test_droste_vdi_4backends(void) {
    gem_n_tower_t tower;
    gem_vdi_ctx_t vctx;
    int16_t work_in[11] = { VDI_DEV_SCREEN_ARGB32, 1, 1, 1, 1, 1, 1, 1, 1, 1, VDI_COORD_RC };
    int16_t work_out[57];
    int16_t handle = 0;
    int16_t rect[4] = { 0, 0, 639, 399 };
    uint16_t near_tau[4] = { 24000u, 3934u, 3000u, 1834u }; /* r_tv = 2 -> FEPIA portal! */
    static uint32_t fb[640 * 400];
    static uint8_t  svg_buf[65536];
    static uint8_t  gem_buf[65536];
    size_t slen = 0u, mlen = 0u;
    uint8_t k;

    assert(gem_n_tower_init(&tower, 8u, 640u, 400u, 512u) == GEM_N_OK);
    for (k = 0u; k < 8u; ++k) {
        assert(gem_n_tower_step_cell(&tower, k, near_tau, 4u, 32768u, 0u, GEM_N_MODE_DIVERGE, NULL) == GEM_N_OK);
    }
    assert(gem_n_tower_commit_tick(&tower, NULL) == GEM_N_OK);
    /* Deepest nested cell with r_tv=2 MUST trigger FEPIA lossless .GEM portal */
    assert((tower.cells[7].pre.flags & GEM_N_FLAG_SUBPIXEL_FEPIA) != 0u);
    assert(tower.cells[7].pre.vdi_portal_mode == 1u);

    assert(gem_vdi_ctx_init(&vctx) == GEM_VDI_OK);

    /* Backend 1: ARGB32 Screen */
    memset(fb, 0, sizeof(fb));
    assert(gem_v_opnwk(&vctx, work_in, &handle, work_out) > 0);
    assert(gem_vdi_attach_framebuffer(&vctx, handle, fb, 640, 400, 32) == GEM_VDI_OK);
    assert(gem_n_tower_render_vdi(&vctx, vdi_dispatch_trampoline, handle, &tower, rect, 0u) == GEM_N_OK);
    gem_v_clswk(&vctx, handle);

    /* Backend 3: Binary .GEM Metafile */
    memset(gem_buf, 0, sizeof(gem_buf));
    work_in[0] = VDI_DEV_METAFILE_GEM;
    assert(gem_v_opnwk(&vctx, work_in, &handle, work_out) > 0);
    assert(gem_vdi_attach_stream(&vctx, handle, gem_buf, sizeof(gem_buf), NULL, NULL, 640, 400) == GEM_VDI_OK);
    assert(gem_n_tower_render_vdi(&vctx, vdi_dispatch_trampoline, handle, &tower, rect, 0u) == GEM_N_OK);
    assert(gem_vdi_get_stream_len(&vctx, handle, &mlen) == GEM_VDI_OK);
    gem_v_clswk(&vctx, handle);
    assert(mlen > 256u);

    /* Backend 4: SVG 1.1 Vector Stream */
    memset(svg_buf, 0, sizeof(svg_buf));
    work_in[0] = VDI_DEV_SVG_VECTOR;
    assert(gem_v_opnwk(&vctx, work_in, &handle, work_out) > 0);
    assert(gem_vdi_attach_stream(&vctx, handle, svg_buf, sizeof(svg_buf), NULL, NULL, 640, 400) == GEM_VDI_OK);
    assert(gem_n_tower_render_vdi(&vctx, vdi_dispatch_trampoline, handle, &tower, rect, 0u) == GEM_N_OK);
    assert(gem_vdi_get_stream_len(&vctx, handle, &slen) == GEM_VDI_OK);
    gem_v_clswk(&vctx, handle);
    assert(slen > 512u);
    assert(strstr((const char *)svg_buf, "<svg") != NULL);
    assert(strstr((const char *)svg_buf, "<ellipse") == NULL);
}

int main(void) {
    assert(gem_n_abi_version() == GEM_N_ABI_VERSION);
    assert(gem_n_constitutional_mask() == GEM_N_CONSTITUTIONAL_MASK);
    test_capped_tsallis_waterfilling();
    test_halbwachs_pre_causal_barrier();
    test_calm_sleep_and_fixed_point_halt();
    test_alarm_escalation_and_f16_echo();
    test_droste_vdi_4backends();
    printf("[PASS] gem_n_tower C99 freestanding + ASan/UBSan + Droste 4-backend VDI (5/5)\n");
    return 0;
}
