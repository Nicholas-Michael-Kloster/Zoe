/*
 * Nuclide Research ||| - GEM-N Freestanding Zero-Libc C99 Recursive Tower Hypervisor
 *
 * Strict freestanding C99 (-std=c99 -ffreestanding -nostdlib -Wpedantic -Werror):
 *   - 0 malloc/free, 0 libc symbols (nm -u == 0), 0 bss, 0 FPU.
 *   - Drives libgem_vdi.so via canonical Digital Research VDIPB callback.
 */
#include "gem_n_tower.h"

/* -------------------------------------------------------------------------
 * Freestanding Memory, Integer Math & ASCII Helpers (zero libc / zero FPU)
 * ------------------------------------------------------------------------- */

static void gn_memzero(void *dst, size_t n) {
    volatile uint8_t *p = (volatile uint8_t *)dst;
    size_t i;
    for (i = 0u; i < n; ++i) {
        p[i] = 0u;
    }
}

static void gn_memcpy(void *dst, const void *src, size_t n) {
    volatile uint8_t *d = (volatile uint8_t *)dst;
    const uint8_t *s = (const uint8_t *)src;
    size_t i;
    for (i = 0u; i < n; ++i) {
        d[i] = s[i];
    }
}

static uint64_t gn_isqrt64(uint64_t x) {
    uint64_t res = 0u;
    uint64_t bit = (uint64_t)1u << 62;
    while (bit > x) {
        bit >>= 2;
    }
    while (bit != 0u) {
        if (x >= res + bit) {
            x -= res + bit;
            res = (res >> 1) + bit;
        } else {
            res >>= 1;
        }
        bit >>= 2;
    }
    return res;
}

static uint16_t gn_abs_diff_u16(uint16_t a, uint16_t b) {
    return (a >= b) ? (uint16_t)(a - b) : (uint16_t)(b - a);
}

static char *gn_append_str(char *dst, char *end, const char *s) {
    if (!dst || !end || !s) return dst;
    while (*s != '\0' && dst < end) {
        *dst++ = *s++;
    }
    return dst;
}

static char *gn_append_u32(char *dst, char *end, uint32_t v) {
    char tmp[12];
    uint32_t n = 0u;
    if (!dst || !end) return dst;
    if (v == 0u) {
        if (dst < end) *dst++ = '0';
        return dst;
    }
    while (v > 0u && n < 12u) {
        tmp[n++] = (char)('0' + (v % 10u));
        v /= 10u;
    }
    while (n > 0u && dst < end) {
        *dst++ = tmp[--n];
    }
    return dst;
}

static void gn_copy_label(char dst[GEM_N_LABEL_MAX], const char *src) {
    uint32_t i = 0u;
    gn_memzero(dst, GEM_N_LABEL_MAX);
    if (!src) return;
    while (i + 1u < GEM_N_LABEL_MAX && src[i] != '\0') {
        dst[i] = src[i];
        ++i;
    }
    dst[i] = '\0';
}

/* -------------------------------------------------------------------------
 * ABI & Constitutional Metadata
 * ------------------------------------------------------------------------- */

uint32_t gem_n_abi_version(void) {
    return GEM_N_ABI_VERSION;
}

uint32_t gem_n_constitutional_mask(void) {
    return GEM_N_CONSTITUTIONAL_MASK;
}

size_t gem_n_tower_size(void) {
    return sizeof(gem_n_tower_t);
}

/* -------------------------------------------------------------------------
 * Zero-FPU Capped-Tsallis (alpha=2) Exact Integer Water-Filling Solver
 * Solves p*(i) = clip(scores_q15[i] - nu, 0, tau_max_q15), sum p* = 32768.
 * ------------------------------------------------------------------------- */

int32_t gem_n_capped_tsallis_q15(const uint16_t *scores_q15,
                                 uint32_t n_cands,
                                 uint16_t tau_max_q15,
                                 uint16_t *out_p_q15) {
    int32_t lo = -65536;
    int32_t hi =  65536;
    int32_t nu = 0;
    uint32_t iter, i, sum, cap, rem;

    if (!scores_q15 || !out_p_q15 || n_cands == 0u || n_cands > GEM_N_MAX_CANDS) {
        return GEM_N_ERR_INVAL;
    }

    cap = (uint32_t)tau_max_q15;
    if (cap == 0u || (uint64_t)cap * (uint64_t)n_cands < (uint64_t)GEM_N_Q15_ONE) {
        /* Feasible cap floor: ceil(32768 / n_cands) so simplex remains nonempty */
        cap = (GEM_N_Q15_ONE + n_cands - 1u) / n_cands;
    }
    if (cap > GEM_N_Q15_ONE) {
        cap = GEM_N_Q15_ONE;
    }

    /* Monotone binary search over Lagrange multiplier nu (20 exact bisections) */
    for (iter = 0u; iter < 20u; ++iter) {
        int32_t mid = lo + ((hi - lo) / 2);
        uint64_t s = 0u;
        for (i = 0u; i < n_cands; ++i) {
            int32_t d = (int32_t)scores_q15[i] - mid;
            if (d > 0) {
                uint32_t v = (uint32_t)d;
                if (v > cap) v = cap;
                s += v;
            }
        }
        if (s >= (uint64_t)GEM_N_Q15_ONE) {
            lo = mid;
        } else {
            hi = mid;
        }
    }
    nu = lo;

    sum = 0u;
    for (i = 0u; i < n_cands; ++i) {
        int32_t d = (int32_t)scores_q15[i] - nu;
        uint32_t v = 0u;
        if (d > 0) {
            v = (uint32_t)d;
            if (v > cap) v = cap;
        }
        out_p_q15[i] = (uint16_t)v;
        sum += v;
    }

    /* Exact mass conservation to 32768 without exceeding cap or creating tail leak */
    if (sum > GEM_N_Q15_ONE) {
        rem = sum - GEM_N_Q15_ONE;
        for (i = 0u; i < n_cands && rem > 0u; ++i) {
            if (out_p_q15[i] > 0u) {
                uint32_t take = ((uint32_t)out_p_q15[i] < rem) ? (uint32_t)out_p_q15[i] : rem;
                out_p_q15[i] = (uint16_t)((uint32_t)out_p_q15[i] - take);
                rem -= take;
            }
        }
    } else if (sum < GEM_N_Q15_ONE) {
        rem = GEM_N_Q15_ONE - sum;
        for (i = 0u; i < n_cands && rem > 0u; ++i) {
            if ((uint32_t)out_p_q15[i] < cap) {
                uint32_t room = cap - (uint32_t)out_p_q15[i];
                uint32_t add = (room < rem) ? room : rem;
                out_p_q15[i] = (uint16_t)((uint32_t)out_p_q15[i] + add);
                rem -= add;
            }
        }
    }

    return GEM_N_OK;
}

/* -------------------------------------------------------------------------
 * Nested AES Viewport Geometry & Tower Lifecycle
 * ------------------------------------------------------------------------- */

static void gn_compute_nested_rects(gem_n_tower_t *t) {
    uint8_t k;
    int32_t x0 = 12;
    int32_t y0 = 24;
    int32_t x1 = (int32_t)((t->display_w_px * 64u) / 100u) - 10;
    int32_t y1 = (int32_t)t->display_h_px - 28;
    if (x1 <= x0 + 40) x1 = x0 + 40;
    if (y1 <= y0 + 40) y1 = y0 + 40;

    for (k = 0u; k < t->depth_count; ++k) {
        int32_t w = x1 - x0;
        int32_t h = y1 - y0;
        int32_t dx, dy;
        t->cells[k].win_rect[0] = (int16_t)x0;
        t->cells[k].win_rect[1] = (int16_t)y0;
        t->cells[k].win_rect[2] = (int16_t)x1;
        t->cells[k].win_rect[3] = (int16_t)y1;

        /* Droste nesting contraction (~82% per depth) keeping titlebar & simplex visible */
        dx = (w > 80) ? (w / 11) : 6;
        dy = (h > 70) ? (h / 9) : 6;
        if (dx < 8) dx = 8;
        if (dy < 16) dy = 16;
        if (x0 + dx + 32 < x1 - (dx / 2)) {
            x0 += dx;
            x1 -= (dx / 2);
        }
        if (y0 + dy + 24 < y1 - (dy / 3)) {
            y0 += dy;
            y1 -= (dy / 3);
        }
    }
}

int32_t gem_n_tower_init(gem_n_tower_t *t,
                         uint8_t depth_count,
                         uint16_t display_w_px,
                         uint16_t display_h_px,
                         uint16_t fixed_point_eps_q15) {
    uint8_t k;
    if (!t || depth_count == 0u || depth_count > GEM_N_MAX_DEPTH ||
        display_w_px < 160u || display_h_px < 120u) {
        return GEM_N_ERR_INVAL;
    }

    gn_memzero(t, sizeof(gem_n_tower_t));
    t->magic = GEM_N_MAGIC;
    t->abi_version = GEM_N_ABI_VERSION;
    t->constitutional_mask = GEM_N_CONSTITUTIONAL_MASK;
    t->depth_count = depth_count;
    t->fixed_point_depth = (uint8_t)(depth_count - 1u);
    t->fixed_point_reached = 0u;
    t->obs_never_causal_loop = 1u;
    t->display_w_px = display_w_px;
    t->display_h_px = display_h_px;
    t->fixed_point_eps_q15 = (fixed_point_eps_q15 == 0u) ? 512u : fixed_point_eps_q15;
    t->disagree_alarm_q15 = 3277u; /* ~0.10 Brier disagreement alarm */

    for (k = 0u; k < depth_count; ++k) {
        gem_n_cell_t *c = &t->cells[k];
        c->depth = k;
        c->kind = (k == 0u) ? (uint8_t)GEM_N_KIND_SILICON_CORE47 :
                  (k == 1u) ? (uint8_t)GEM_N_KIND_HOST_GEM_ROME :
                  (k == 2u) ? (uint8_t)GEM_N_KIND_CREATIVE_PT :
                              (uint8_t)GEM_N_KIND_META_SUPERVISOR;
        c->family_id = k; /* Distinct default lineage per depth (zero F16 echo) */
        c->sister_id = (uint8_t)(k % 9u);
        c->tau_min_q15 = 3932u;      /* 0.120 in Q0.15 */
        c->tau_max_q15 = 16384u;     /* 0.500 anti-cliche cap in Q0.15 */
        c->phi4_commit_q15 = 19661u; /* 0.600 commit floor in Q0.15 */
        c->trust_floor_q15 = 16384u; /* 0.500 provenance trust floor */
        if (k == 0u) {
            gn_copy_label(c->label, "L0 CORE47+VDI");
        } else if (k == 1u) {
            gn_copy_label(c->label, "L1 GEM+ROME OS");
        } else if (k == 2u) {
            gn_copy_label(c->label, "L2 CREATIVE PT");
        } else {
            char buf[GEM_N_LABEL_MAX];
            char *p = buf;
            char *e = buf + GEM_N_LABEL_MAX - 1u;
            p = gn_append_str(p, e, "L");
            p = gn_append_u32(p, e, (uint32_t)k);
            p = gn_append_str(p, e, " META-TOWER");
            *p = '\0';
            gn_copy_label(c->label, buf);
        }
    }

    gn_compute_nested_rects(t);
    return GEM_N_OK;
}

int32_t gem_n_tower_config_cell(gem_n_tower_t *t,
                                uint8_t depth,
                                uint8_t kind,
                                uint8_t family_id,
                                uint8_t sister_id,
                                const char *label,
                                uint16_t tau_min_q15,
                                uint16_t tau_max_q15,
                                uint16_t phi4_commit_q15) {
    gem_n_cell_t *c;
    if (!t || t->magic != GEM_N_MAGIC) return GEM_N_ERR_INVAL;
    if (depth >= t->depth_count) return GEM_N_ERR_DEPTH;
    if (tau_min_q15 == 0u || tau_min_q15 >= GEM_N_Q15_ONE ||
        tau_max_q15 <= tau_min_q15 || tau_max_q15 > GEM_N_Q15_ONE) {
        return GEM_N_ERR_BOUNDS;
    }

    c = &t->cells[depth];
    c->kind = kind;
    c->family_id = family_id;
    c->sister_id = (uint8_t)(sister_id % 9u);
    if (label && label[0] != '\0') {
        gn_copy_label(c->label, label);
    }
    c->tau_min_q15 = tau_min_q15;
    c->tau_max_q15 = tau_max_q15;
    c->phi4_commit_q15 = (phi4_commit_q15 == 0u) ? 19661u : phi4_commit_q15;
    return GEM_N_OK;
}

/* -------------------------------------------------------------------------
 * Halbwachs pre(state) Strict Causal Barrier Reader
 * ------------------------------------------------------------------------- */

int32_t gem_n_tower_read_neighbor_safe(gem_n_tower_t *t,
                                       uint8_t reader_depth,
                                       uint8_t target_depth,
                                       uint8_t request_current_tick,
                                       gem_n_cell_snap_t *out_snap) {
    if (!t || t->magic != GEM_N_MAGIC || !out_snap) {
        return GEM_N_ERR_INVAL;
    }
    if (reader_depth >= t->depth_count || target_depth >= t->depth_count) {
        return GEM_N_ERR_DEPTH;
    }

    /* Hard Halbwachs acyclicity law: cross-depth reads of current tick t are forbidden */
    if (request_current_tick != 0u && reader_depth != target_depth) {
        t->causal_reject_count++;
        return GEM_N_ERR_CAUSAL_CYCLE;
    }

    if (request_current_tick != 0u) {
        gn_memcpy(out_snap, &t->cells[target_depth].curr, sizeof(gem_n_cell_snap_t));
    } else {
        gn_memcpy(out_snap, &t->cells[target_depth].pre, sizeof(gem_n_cell_snap_t));
    }
    return GEM_N_OK;
}

/* -------------------------------------------------------------------------
 * Per-Depth Synchronous Operational Metacognition & Creative ALU Step
 * ------------------------------------------------------------------------- */

static uint16_t gn_brier_disagree_q15(const uint16_t *a, uint32_t na,
                                      const uint16_t *b, uint32_t nb) {
    uint32_t n = (na > nb) ? na : nb;
    uint32_t i;
    uint64_t acc = 0u;
    if (n == 0u) return 0u;
    if (n > GEM_N_MAX_CANDS) n = GEM_N_MAX_CANDS;
    for (i = 0u; i < n; ++i) {
        uint32_t va = (i < na) ? (uint32_t)a[i] : 0u;
        uint32_t vb = (i < nb) ? (uint32_t)b[i] : 0u;
        uint32_t diff = (va >= vb) ? (va - vb) : (vb - va);
        acc += ((uint64_t)diff * (uint64_t)diff) >> 15;
    }
    /* Theorem 15 Jensen-Brier disagreement D_K = (1/4) sum (p_a - p_b)^2 */
    acc >>= 2;
    if (acc > GEM_N_Q15_ONE) acc = GEM_N_Q15_ONE;
    return (uint16_t)acc;
}

int32_t gem_n_tower_step_cell(gem_n_tower_t *t,
                              uint8_t depth,
                              const uint16_t *probs_q15,
                              uint32_t n_cands,
                              uint16_t transition_trust_q15,
                              uint8_t taint_detected,
                              uint8_t creative_mode_req,
                              gem_n_cell_snap_t *out_snap) {
    gem_n_cell_t *c;
    gem_n_cell_snap_t snap;
    uint32_t i, a_min = 0u, a_max = 0u;
    uint64_t m2_acc = 0u, m4_acc = 0u, k_band_acc = 0u;
    uint16_t top1 = 0u, top2 = 0u, r_tv = GEM_N_Q15_ONE;
    uint32_t flags = 0u;
    uint8_t awake = 0u;
    uint8_t verdict = (uint8_t)GEM_N_VERDICT_SLEEP_CALM;
    uint8_t mode = creative_mode_req;
    uint16_t child_h_px;
    uint16_t brier_child = 0u;
    uint16_t dk_band = 0u;
    uint32_t lyap_v;

    if (!t || t->magic != GEM_N_MAGIC || !probs_q15 ||
        n_cands == 0u || n_cands > GEM_N_MAX_CANDS) {
        return GEM_N_ERR_INVAL;
    }
    if (depth >= t->depth_count) {
        return GEM_N_ERR_DEPTH;
    }

    c = &t->cells[depth];
    gn_memzero(&snap, sizeof(gem_n_cell_snap_t));
    snap.tick_id = t->tick;
    snap.n_cands = n_cands;

    /* 1. Exact Q0.15 A_tau, M_2^(1/2), Phi_4 = M_4^(1/4), Fubini K_band, FEPIA r_TV */
    for (i = 0u; i < n_cands; ++i) {
        uint16_t p = (probs_q15[i] > GEM_N_Q15_ONE) ? (uint16_t)GEM_N_Q15_ONE : probs_q15[i];
        uint64_t p2 = ((uint64_t)p * (uint64_t)p) >> 15;
        uint64_t p4 = (p2 * p2) >> 15;
        uint16_t dist = gn_abs_diff_u16(p, c->tau_min_q15);
        snap.probs_q15[i] = p;

        if (p > c->tau_min_q15) a_min++;
        if (p > c->tau_max_q15) a_max++;
        if (dist < r_tv) r_tv = dist;
        if (p > top1) {
            top2 = top1;
            top1 = p;
        } else if (p > top2) {
            top2 = p;
        }
        m2_acc += p2;
        m4_acc += p4;

        /* Exact Theorem 7 Bandpass Fubini integral over [tau_min, tau_max] */
        if (p > c->tau_max_q15) {
            k_band_acc += (uint64_t)(c->tau_max_q15 - c->tau_min_q15);
        } else if (p > c->tau_min_q15) {
            k_band_acc += (uint64_t)(p - c->tau_min_q15);
        }
    }

    if (m2_acc > GEM_N_Q15_ONE) m2_acc = GEM_N_Q15_ONE;
    if (m4_acc > GEM_N_Q15_ONE) m4_acc = GEM_N_Q15_ONE;
    if (k_band_acc > GEM_N_Q15_ONE) k_band_acc = GEM_N_Q15_ONE;

    snap.a_tau_min = (uint16_t)a_min;
    snap.a_tau_max = (uint16_t)a_max;
    snap.top1_q15 = top1;
    snap.top2_q15 = top2;
    snap.r_tv_q15 = r_tv;
    snap.m2_sqrt_q15 = (uint16_t)gn_isqrt64(m2_acc << 15);
    {
        uint64_t s2 = gn_isqrt64(m4_acc << 15);
        uint64_t s4 = gn_isqrt64(s2 << 15);
        snap.phi4_q15 = (s4 > GEM_N_Q15_ONE) ? (uint16_t)GEM_N_Q15_ONE : (uint16_t)s4;
    }
    snap.k_band_q15 = (uint16_t)k_band_acc;

    if (a_min > GEM_N_STACK_SAFE_VERTS) {
        flags |= GEM_N_FLAG_STACK_CLAMPED;
    }

    /* 2. Episode delta A_tau from OWN pre(state) */
    if (c->has_pre) {
        snap.delta_a_tau = (int32_t)snap.a_tau_min - (int32_t)c->pre.a_tau_min;
        if (snap.delta_a_tau < 0 && transition_trust_q15 < c->trust_floor_q15) {
            flags |= GEM_N_FLAG_UNJUST_NARROW;
        }
    } else {
        snap.delta_a_tau = 0;
    }

    /* 3. Sharpness, Bandpass & Cliche Monopoly Checks */
    if (snap.phi4_q15 < c->phi4_commit_q15) {
        flags |= GEM_N_FLAG_PHI4_DROP;
    }
    if (a_min == 0u) {
        flags |= GEM_N_FLAG_BANDPASS_COLLAPSE;
        mode = (uint8_t)GEM_N_MODE_ABSTAIN_WIDEN;
    } else if (mode == (uint8_t)GEM_N_MODE_DIVERGE && top1 > c->tau_max_q15) {
        flags |= GEM_N_FLAG_CLICHE_MONOPOLY;
    }
    if (taint_detected != 0u) {
        flags |= GEM_N_FLAG_TAINT_CONTAINED;
    }

    /* 4. Nested Viewport FEPIA Sub-Pixel Horizon Check (2 * H_k * r_TV <= 32768) */
    child_h_px = (uint16_t)((c->win_rect[3] > c->win_rect[1]) ? (c->win_rect[3] - c->win_rect[1]) : 1);
    if ((uint64_t)2u * (uint64_t)child_h_px * (uint64_t)r_tv <= (uint64_t)GEM_N_Q15_ONE) {
        flags |= GEM_N_FLAG_SUBPIXEL_FEPIA;
        snap.vdi_portal_mode = 1u; /* Switch from nested raster to lossless .GEM VDI portal */
        c->fepia_portal_hits++;
    } else {
        snap.vdi_portal_mode = 0u;
    }

    /* 5. Cross-Depth Causal Pre-State Observation (Strictly reading child k-1 PRE only!) */
    gn_memzero(c->ipc_up, sizeof(c->ipc_up));
    gn_memzero(c->ipc_down, sizeof(c->ipc_down));

    if (depth > 0u) {
        const gem_n_cell_t *child = &t->cells[depth - 1u];
        /* Past-Time Counterexample F16 Echo Observer (AI cell sharing child's model family) */
        if (c->family_id != 0u && c->family_id == child->family_id) {
            flags |= GEM_N_FLAG_ECHO_CHAMBER_F16;
            c->f16_echo_hits++;
            c->ipc_down[0] = GEM_N_IPC_ECHO_F16_STOP;
            c->ipc_down[1] = (uint16_t)depth;
            c->ipc_down[2] = (uint16_t)c->family_id;
            c->ipc_down[3] = (uint16_t)(depth - 1u);
        }

        if (child->has_pre) {
            brier_child = gn_brier_disagree_q15(snap.probs_q15, snap.n_cands,
                                                child->pre.probs_q15, child->pre.n_cands);
            dk_band = gn_abs_diff_u16(snap.k_band_q15, child->pre.k_band_q15);
            if (brier_child >= t->disagree_alarm_q15) {
                flags |= GEM_N_FLAG_DISAGREE_HIGH;
            }
            /* Wake Level k AI ONLY if child's pre(state) raised an alarm or high disagreement */
            if ((child->pre.flags & (GEM_N_FLAG_UNJUST_NARROW | GEM_N_FLAG_BANDPASS_COLLAPSE |
                                     GEM_N_FLAG_CLICHE_MONOPOLY | GEM_N_FLAG_TAINT_CONTAINED |
                                     GEM_N_FLAG_ECHO_CHAMBER_F16)) != 0u ||
                (flags & (GEM_N_FLAG_DISAGREE_HIGH | GEM_N_FLAG_ECHO_CHAMBER_F16)) != 0u) {
                awake = 1u;
                c->ipc_down[0] = (flags & GEM_N_FLAG_ECHO_CHAMBER_F16) ? GEM_N_IPC_ECHO_F16_STOP : GEM_N_IPC_POLICY_DOWN;
                c->ipc_down[1] = (uint16_t)depth;
                c->ipc_down[2] = brier_child;
                c->ipc_down[3] = (uint16_t)mode;
            }
        }
    } else {
        /* Depth 0 (Core-47 / VDI Silicon) is always 0-token synchronous C99 */
        awake = 0u;
    }

    /* Depth 1 (GEM/Rome) & Depth 2 (Creative Intelligence) wake when local alarm or active draft */
    if (depth == 1u || depth == 2u) {
        if ((flags & (GEM_N_FLAG_UNJUST_NARROW | GEM_N_FLAG_BANDPASS_COLLAPSE |
                      GEM_N_FLAG_CLICHE_MONOPOLY | GEM_N_FLAG_TAINT_CONTAINED)) != 0u ||
            mode == (uint8_t)GEM_N_MODE_DIVERGE) {
            awake = 1u;
        }
    }

    /* Emit upward 16-byte AES IPC wake packet to parent k+1 (received next tick via pre) */
    if (depth + 1u < t->depth_count) {
        if ((flags & (GEM_N_FLAG_UNJUST_NARROW | GEM_N_FLAG_BANDPASS_COLLAPSE |
                      GEM_N_FLAG_CLICHE_MONOPOLY | GEM_N_FLAG_TAINT_CONTAINED)) != 0u) {
            c->ipc_up[0] = GEM_N_IPC_WAKE_PARENT;
            c->ipc_up[1] = (uint16_t)depth;
            c->ipc_up[2] = (uint16_t)(flags & 0xFFFFu);
            c->ipc_up[3] = snap.a_tau_min;
            c->ipc_up[4] = snap.phi4_q15;
            c->ipc_up[5] = snap.k_band_q15;
        } else if ((flags & GEM_N_FLAG_SUBPIXEL_FEPIA) != 0u) {
            c->ipc_up[0] = GEM_N_IPC_FEPIA_PORTAL;
            c->ipc_up[1] = (uint16_t)depth;
            c->ipc_up[2] = child_h_px;
            c->ipc_up[3] = r_tv;
        }
    }

    /* 6. Lyapunov Energy V_k(t) in [0, 32768] */
    lyap_v = (uint32_t)(GEM_N_Q15_ONE - snap.phi4_q15) / 2u;
    if (flags & GEM_N_FLAG_UNJUST_NARROW)     lyap_v += 4096u;
    if (flags & GEM_N_FLAG_BANDPASS_COLLAPSE) lyap_v += 6144u;
    if (flags & GEM_N_FLAG_CLICHE_MONOPOLY)   lyap_v += 3072u;
    if (flags & GEM_N_FLAG_ECHO_CHAMBER_F16)  lyap_v += 8192u;
    if (flags & GEM_N_FLAG_TAINT_CONTAINED)   lyap_v += 8192u;
    if (flags & GEM_N_FLAG_DISAGREE_HIGH)     lyap_v += ((uint32_t)brier_child / 2u);
    if (lyap_v > GEM_N_Q15_ONE) lyap_v = GEM_N_Q15_ONE;

    /* 7. Advisory Verdict Selection */
    if ((flags & (GEM_N_FLAG_BANDPASS_COLLAPSE | GEM_N_FLAG_ECHO_CHAMBER_F16 | GEM_N_FLAG_TAINT_CONTAINED)) != 0u) {
        verdict = (uint8_t)GEM_N_VERDICT_ABSTAIN_WIDE;
    } else if ((flags & (GEM_N_FLAG_UNJUST_NARROW | GEM_N_FLAG_CLICHE_MONOPOLY | GEM_N_FLAG_DISAGREE_HIGH)) != 0u) {
        verdict = (uint8_t)GEM_N_VERDICT_ESCALATE;
    } else if (awake == 0u && depth >= 3u) {
        verdict = (uint8_t)GEM_N_VERDICT_SLEEP_CALM;
    } else if (mode == (uint8_t)GEM_N_MODE_DIVERGE) {
        verdict = (uint8_t)GEM_N_VERDICT_DIVERGE;
    } else {
        verdict = (uint8_t)GEM_N_VERDICT_COMMIT;
    }

    snap.brier_vs_child_q15 = brier_child;
    snap.delta_k_band_q15 = dk_band;
    snap.lyapunov_v_q15 = (uint16_t)lyap_v;
    snap.flags = flags;
    snap.verdict = verdict;
    snap.creative_mode = mode;
    snap.ai_awake = awake;

    gn_memcpy(&c->curr, &snap, sizeof(gem_n_cell_snap_t));
    c->curr_dirty = 1u;

    if (out_snap) {
        gn_memcpy(out_snap, &snap, sizeof(gem_n_cell_snap_t));
    }
    return GEM_N_OK;
}

/* -------------------------------------------------------------------------
 * Tick Commit Barrier: curr -> pre, Account Wake/Sleep, Compute Fixed Point d*
 * ------------------------------------------------------------------------- */

int32_t gem_n_tower_commit_tick(gem_n_tower_t *t,
                                gem_n_tick_summary_t *out_summary) {
    uint8_t k;
    uint8_t awake_mask = 0u, f16_mask = 0u, fepia_mask = 0u, taint_mask = 0u;
    uint32_t lyap_sum = 0u;
    uint16_t max_dis = 0u;
    uint8_t fp_depth;
    uint8_t fp_reached = 0u;

    if (!t || t->magic != GEM_N_MAGIC) {
        return GEM_N_ERR_INVAL;
    }

    fp_depth = (uint8_t)(t->depth_count - 1u);

    for (k = 0u; k < t->depth_count; ++k) {
        gem_n_cell_t *c = &t->cells[k];

        /* Check automatic fixed-point halting law at reflective depths k >= 3 */
        if (k >= 3u && !fp_reached && c->curr_dirty != 0u) {
            uint8_t calm = (c->curr.ai_awake == 0u) ? 1u : 0u;
            uint8_t small_dk = (c->curr.delta_k_band_q15 <= t->fixed_point_eps_q15) ? 1u : 0u;
            uint8_t lyap_stalled = (c->curr.lyapunov_v_q15 >= t->cells[k - 1u].curr.lyapunov_v_q15) ? 1u : 0u;
            if (calm && (small_dk || lyap_stalled)) {
                fp_depth = k;
                fp_reached = 1u;
                c->curr.flags |= GEM_N_FLAG_FIXED_POINT_HALT;
                c->curr.verdict = (uint8_t)GEM_N_VERDICT_HALT_FIXEDPT;
                c->ipc_up[0] = GEM_N_IPC_FIXED_POINT;
                c->ipc_up[1] = (uint16_t)k;
                c->ipc_up[2] = c->curr.delta_k_band_q15;
            }
        }

        /* Account 0-token sleep vs AI wakeup */
        if (c->curr.ai_awake != 0u) {
            c->ai_wake_count++;
            t->total_ai_wakeups++;
            awake_mask |= (uint8_t)(1u << k);
        } else {
            c->ai_sleep_ticks++;
            t->total_zero_token_sleeps++;
        }

        if (c->curr.flags & GEM_N_FLAG_ECHO_CHAMBER_F16) f16_mask |= (uint8_t)(1u << k);
        if (c->curr.flags & GEM_N_FLAG_SUBPIXEL_FEPIA)   fepia_mask |= (uint8_t)(1u << k);
        if (c->curr.flags & GEM_N_FLAG_TAINT_CONTAINED)  taint_mask |= (uint8_t)(1u << k);
        if (c->curr.brier_vs_child_q15 > max_dis)        max_dis = c->curr.brier_vs_child_q15;
        lyap_sum += (uint32_t)c->curr.lyapunov_v_q15;

        /* Commit Halbwachs pre(state) barrier: pre <- curr */
        gn_memcpy(&c->pre, &c->curr, sizeof(gem_n_cell_snap_t));
        c->has_pre = 1u;
        c->curr_dirty = 0u;
    }

    t->fixed_point_depth = fp_depth;
    t->fixed_point_reached = fp_reached;
    t->tick++;

    if (out_summary) {
        gn_memzero(out_summary, sizeof(gem_n_tick_summary_t));
        out_summary->tick = t->tick;
        out_summary->depth_count = t->depth_count;
        out_summary->fixed_point_depth = fp_depth;
        out_summary->fixed_point_reached = fp_reached;
        out_summary->obs_never_causal_loop = t->obs_never_causal_loop;
        out_summary->awake_mask = awake_mask;
        out_summary->f16_echo_mask = f16_mask;
        out_summary->fepia_portal_mask = fepia_mask;
        out_summary->taint_mask = taint_mask;
        out_summary->tower_lyapunov_q15 = (uint16_t)(lyap_sum / (uint32_t)t->depth_count);
        out_summary->max_disagree_q15 = max_dis;
        out_summary->causal_reject_count = t->causal_reject_count;
        out_summary->total_ai_wakeups = t->total_ai_wakeups;
        out_summary->total_zero_token_sleeps = t->total_zero_token_sleeps;
    }

    return GEM_N_OK;
}

/* -------------------------------------------------------------------------
 * Canonical VDIPB Low-Level Callers (Zero External Symbols)
 * ------------------------------------------------------------------------- */

static void gn_vdi_call(void *ctx, gem_n_vdi_dispatch_fn disp,
                        int16_t op, int16_t sub, int16_t handle,
                        int16_t npts, int16_t *ptsin,
                        int16_t nint, int16_t *intin) {
    int16_t contrl[12];
    gem_vdi_pb_t pb;
    gn_memzero(contrl, sizeof(contrl));
    gn_memzero(&pb, sizeof(pb));
    contrl[0] = op;
    contrl[1] = npts;
    contrl[3] = nint;
    contrl[5] = sub;
    contrl[6] = handle;
    pb.contrl = contrl;
    pb.ptsin = ptsin;
    pb.intin = intin;
    (void)disp(ctx, &pb);
}

static void gn_vdi_set_i1(void *ctx, gem_n_vdi_dispatch_fn disp,
                          int16_t op, int16_t handle, int16_t v) {
    int16_t in[1];
    in[0] = v;
    gn_vdi_call(ctx, disp, op, 0, handle, 0, NULL, 1, in);
}

static void gn_vdi_set_rgb(void *ctx, gem_n_vdi_dispatch_fn disp,
                           int16_t handle, int16_t idx,
                           int16_t r, int16_t g, int16_t b) {
    int16_t in[4];
    in[0] = idx; in[1] = r; in[2] = g; in[3] = b;
    gn_vdi_call(ctx, disp, VDI_OP_VS_COLOR, 0, handle, 0, NULL, 4, in);
}

static void gn_vdi_bar(void *ctx, gem_n_vdi_dispatch_fn disp, int16_t handle,
                       int16_t x0, int16_t y0, int16_t x1, int16_t y1) {
    int16_t pts[4];
    pts[0] = x0; pts[1] = y0; pts[2] = x1; pts[3] = y1;
    gn_vdi_call(ctx, disp, VDI_OP_GDP, VDI_GDP_BAR, handle, 2, pts, 0, NULL);
}

static void gn_vdi_line2(void *ctx, gem_n_vdi_dispatch_fn disp, int16_t handle,
                         int16_t x0, int16_t y0, int16_t x1, int16_t y1) {
    int16_t pts[4];
    pts[0] = x0; pts[1] = y0; pts[2] = x1; pts[3] = y1;
    gn_vdi_call(ctx, disp, VDI_OP_PLINE, 0, handle, 2, pts, 0, NULL);
}

static void gn_vdi_box(void *ctx, gem_n_vdi_dispatch_fn disp, int16_t handle,
                       int16_t x0, int16_t y0, int16_t x1, int16_t y1) {
    int16_t pts[10];
    pts[0] = x0; pts[1] = y0;
    pts[2] = x1; pts[3] = y0;
    pts[4] = x1; pts[5] = y1;
    pts[6] = x0; pts[7] = y1;
    pts[8] = x0; pts[9] = y0;
    gn_vdi_call(ctx, disp, VDI_OP_PLINE, 0, handle, 5, pts, 0, NULL);
}

static void gn_vdi_gtext(void *ctx, gem_n_vdi_dispatch_fn disp, int16_t handle,
                         int16_t x, int16_t y, const char *txt) {
    int16_t pts[2];
    int16_t chars[80];
    int16_t n = 0;
    if (!txt) return;
    pts[0] = x; pts[1] = y;
    while (txt[n] != '\0' && n < 80) {
        chars[n] = (int16_t)((unsigned char)txt[n]);
        ++n;
    }
    if (n > 0) {
        gn_vdi_call(ctx, disp, VDI_OP_GTEXT, 0, handle, 1, pts, n, chars);
    }
}

/* -------------------------------------------------------------------------
 * Direct 4-Backend Droste Recursive VDI Renderer
 * Renders nested AES windows (Left 64%) + Halbwachs pre() Tower Bus (Right 36%)
 * across Screen ARGB32, 1-bit Mono Printer, Binary .GEM Metafile, and SVG 1.1.
 * ------------------------------------------------------------------------- */

int32_t gem_n_tower_render_vdi(void *vdi_ctx,
                               gem_n_vdi_dispatch_fn dispatch,
                               int16_t handle,
                               const gem_n_tower_t *t,
                               const int16_t rect_xy[4],
                               uint8_t monochrome_hatch_mode) {
    int32_t rx0, ry0, rx1, ry1, rw, rh, split_x;
    int16_t clip_xy[4];
    int16_t col_bg, col_panel, col_ink, col_blue, col_pink, col_cyan, col_amber, col_slate;
    uint8_t k;

    if (!vdi_ctx || !dispatch || !t || !rect_xy || t->magic != GEM_N_MAGIC) {
        return GEM_N_ERR_INVAL;
    }

    rx0 = (rect_xy[0] < rect_xy[2]) ? rect_xy[0] : rect_xy[2];
    rx1 = (rect_xy[0] < rect_xy[2]) ? rect_xy[2] : rect_xy[0];
    ry0 = (rect_xy[1] < rect_xy[3]) ? rect_xy[1] : rect_xy[3];
    ry1 = (rect_xy[1] < rect_xy[3]) ? rect_xy[3] : rect_xy[1];
    rw = rx1 - rx0;
    rh = ry1 - ry0;
    if (rw < 160 || rh < 120) {
        return GEM_N_ERR_BOUNDS;
    }
    split_x = rx0 + (rw * 63) / 100;

    clip_xy[0] = (int16_t)rx0; clip_xy[1] = (int16_t)ry0;
    clip_xy[2] = (int16_t)rx1; clip_xy[3] = (int16_t)ry1;
    {
        int16_t on[1];
        on[0] = 1;
        gn_vdi_call(vdi_ctx, dispatch, VDI_OP_VS_CLIP, 0, handle, 2, clip_xy, 1, on);
    }

    if (monochrome_hatch_mode) {
        col_bg = 0; col_panel = 0; col_ink = 1; col_blue = 1;
        col_pink = 1; col_cyan = 1; col_amber = 1; col_slate = 1;
    } else {
        col_bg = 0; col_ink = 1; col_blue = 2; col_pink = 3;
        col_cyan = 4; col_amber = 5; col_slate = 6; col_panel = 7;
        gn_vdi_set_rgb(vdi_ctx, dispatch, handle, col_bg,     43,  43,  51); /* Obsidian #0B0B0D */
        gn_vdi_set_rgb(vdi_ctx, dispatch, handle, col_ink,   945, 960, 985); /* Crisp White Ink */
        gn_vdi_set_rgb(vdi_ctx, dispatch, handle, col_blue,  231, 510, 965); /* Nuclide Blue */
        gn_vdi_set_rgb(vdi_ctx, dispatch, handle, col_pink,  925, 286, 600); /* Nuclide Pink */
        gn_vdi_set_rgb(vdi_ctx, dispatch, handle, col_cyan,  133, 827, 933); /* Cyan Fixed-Pt */
        gn_vdi_set_rgb(vdi_ctx, dispatch, handle, col_amber, 961, 620,  43); /* Amber Diverge */
        gn_vdi_set_rgb(vdi_ctx, dispatch, handle, col_slate, 240, 290, 360); /* Muted Slate */
        gn_vdi_set_rgb(vdi_ctx, dispatch, handle, col_panel,  78,  86, 118); /* Deep Window Body */
    }

    /* Desktop canvas fill + GEM top menu bar */
    gn_vdi_set_i1(vdi_ctx, dispatch, VDI_OP_VSWR_MODE, handle, VDI_MD_REPLACE);
    gn_vdi_set_i1(vdi_ctx, dispatch, VDI_OP_VSF_INTERIOR, handle, VDI_FIS_SOLID);
    gn_vdi_set_i1(vdi_ctx, dispatch, VDI_OP_VSF_COLOR, handle, col_bg);
    gn_vdi_set_i1(vdi_ctx, dispatch, VDI_OP_VSF_PERIMETER, handle, 0);
    gn_vdi_bar(vdi_ctx, dispatch, handle, (int16_t)rx0, (int16_t)ry0, (int16_t)rx1, (int16_t)ry1);

    /* Top GEM Desktop Menu Bar */
    gn_vdi_set_i1(vdi_ctx, dispatch, VDI_OP_VSF_COLOR, handle, monochrome_hatch_mode ? col_bg : col_panel);
    gn_vdi_bar(vdi_ctx, dispatch, handle, (int16_t)rx0, (int16_t)ry0, (int16_t)rx1, (int16_t)(ry0 + 16));
    gn_vdi_set_i1(vdi_ctx, dispatch, VDI_OP_VSL_TYPE, handle, 1);
    gn_vdi_set_i1(vdi_ctx, dispatch, VDI_OP_VSL_COLOR, handle, col_ink);
    gn_vdi_line2(vdi_ctx, dispatch, handle, (int16_t)rx0, (int16_t)(ry0 + 16), (int16_t)rx1, (int16_t)(ry0 + 16));
    gn_vdi_line2(vdi_ctx, dispatch, handle, (int16_t)split_x, (int16_t)(ry0 + 16), (int16_t)split_x, (int16_t)(ry1 - 16));
    gn_vdi_line2(vdi_ctx, dispatch, handle, (int16_t)rx0, (int16_t)(ry1 - 16), (int16_t)rx1, (int16_t)(ry1 - 16));

    {
        char topbar[80];
        char *p = topbar;
        char *e = topbar + 79;
        p = gn_append_str(p, e, "NUCLIDE ||| GEM-N  N=");
        p = gn_append_u32(p, e, (uint32_t)t->depth_count);
        p = gn_append_str(p, e, "  TICK=");
        p = gn_append_u32(p, e, t->tick);
        p = gn_append_str(p, e, "  d*=");
        p = gn_append_u32(p, e, (uint32_t)t->fixed_point_depth);
        p = gn_append_str(p, e, t->obs_never_causal_loop ? "  PRE-DAG:OK" : "  CYCLE!");
        *p = '\0';
        gn_vdi_set_i1(vdi_ctx, dispatch, VDI_OP_VSWR_MODE, handle, VDI_MD_TRANS);
        gn_vdi_set_i1(vdi_ctx, dispatch, VDI_OP_VST_COLOR, handle, col_ink);
        gn_vdi_gtext(vdi_ctx, dispatch, handle, (int16_t)(rx0 + 8), (int16_t)(ry0 + 12), topbar);
    }

    /* =====================================================================
     * LEFT 63%: RECURSIVE DROSTE AES+VDI WINDOWS (C_0 outer -> C_{N-1} inner)
     * ===================================================================== */
    {
        int32_t wx0 = rx0 + 10;
        int32_t wy0 = ry0 + 24;
        int32_t wx1 = split_x - 10;
        int32_t wy1 = ry1 - 24;

        for (k = 0u; k < t->depth_count; ++k) {
            const gem_n_cell_t *c = &t->cells[k];
            const gem_n_cell_snap_t *s = c->has_pre ? &c->pre : &c->curr;
            int16_t accent = col_blue;
            int32_t title_h = 15;
            int32_t w = wx1 - wx0;
            int32_t h = wy1 - wy0;

            if (w < 36 || h < 28) break;

            if ((s->flags & (GEM_N_FLAG_ECHO_CHAMBER_F16 | GEM_N_FLAG_TAINT_CONTAINED |
                             GEM_N_FLAG_BANDPASS_COLLAPSE)) != 0u) {
                accent = col_pink;
            } else if ((s->flags & GEM_N_FLAG_FIXED_POINT_HALT) != 0u) {
                accent = col_cyan;
            } else if (s->ai_awake != 0u || (s->flags & (GEM_N_FLAG_UNJUST_NARROW | GEM_N_FLAG_CLICHE_MONOPOLY)) != 0u) {
                accent = col_amber;
            }

            /* Window client fill */
            gn_vdi_set_i1(vdi_ctx, dispatch, VDI_OP_VSWR_MODE, handle, VDI_MD_REPLACE);
            if (monochrome_hatch_mode) {
                gn_vdi_set_i1(vdi_ctx, dispatch, VDI_OP_VSF_INTERIOR, handle, VDI_FIS_SOLID);
                gn_vdi_set_i1(vdi_ctx, dispatch, VDI_OP_VSF_COLOR, handle, col_bg);
            } else {
                gn_vdi_set_i1(vdi_ctx, dispatch, VDI_OP_VSF_INTERIOR, handle, VDI_FIS_SOLID);
                gn_vdi_set_i1(vdi_ctx, dispatch, VDI_OP_VSF_COLOR, handle, (k & 1u) ? col_panel : col_bg);
            }
            gn_vdi_set_i1(vdi_ctx, dispatch, VDI_OP_VSF_PERIMETER, handle, 0);
            gn_vdi_bar(vdi_ctx, dispatch, handle, (int16_t)wx0, (int16_t)wy0, (int16_t)wx1, (int16_t)wy1);

            /* In 1-bit mono mode, mark FEPIA lossless .GEM portals with a clean right-edge hatch strip */
            if (monochrome_hatch_mode && s->vdi_portal_mode && w > 48 && h > title_h + 16) {
                gn_vdi_set_i1(vdi_ctx, dispatch, VDI_OP_VSF_INTERIOR, handle, VDI_FIS_HATCH);
                gn_vdi_set_i1(vdi_ctx, dispatch, VDI_OP_VSF_STYLE, handle, 3);
                gn_vdi_set_i1(vdi_ctx, dispatch, VDI_OP_VSF_COLOR, handle, col_ink);
                gn_vdi_bar(vdi_ctx, dispatch, handle, (int16_t)(wx1 - 10), (int16_t)(wy0 + title_h + 1),
                           (int16_t)(wx1 - 1), (int16_t)(wy1 - 1));
            }

            /* AES Title Bar + Closer [x] + Fuller [^] Chrome */
            gn_vdi_set_i1(vdi_ctx, dispatch, VDI_OP_VSF_INTERIOR, handle,
                          monochrome_hatch_mode ? VDI_FIS_HOLLOW : VDI_FIS_SOLID);
            gn_vdi_set_i1(vdi_ctx, dispatch, VDI_OP_VSF_COLOR, handle, monochrome_hatch_mode ? col_ink : accent);
            gn_vdi_bar(vdi_ctx, dispatch, handle, (int16_t)wx0, (int16_t)wy0, (int16_t)wx1, (int16_t)(wy0 + title_h));

            gn_vdi_set_i1(vdi_ctx, dispatch, VDI_OP_VSL_TYPE, handle, 1);
            gn_vdi_set_i1(vdi_ctx, dispatch, VDI_OP_VSL_COLOR, handle, accent);
            gn_vdi_box(vdi_ctx, dispatch, handle, (int16_t)wx0, (int16_t)wy0, (int16_t)wx1, (int16_t)wy1);
            gn_vdi_line2(vdi_ctx, dispatch, handle, (int16_t)wx0, (int16_t)(wy0 + title_h),
                         (int16_t)wx1, (int16_t)(wy0 + title_h));
            /* Closer & Fuller boxes */
            gn_vdi_set_i1(vdi_ctx, dispatch, VDI_OP_VSL_COLOR, handle, monochrome_hatch_mode ? col_ink : col_bg);
            gn_vdi_box(vdi_ctx, dispatch, handle, (int16_t)(wx0 + 2), (int16_t)(wy0 + 2),
                       (int16_t)(wx0 + 12), (int16_t)(wy0 + title_h - 2));
            gn_vdi_box(vdi_ctx, dispatch, handle, (int16_t)(wx1 - 12), (int16_t)(wy0 + 2),
                       (int16_t)(wx1 - 2), (int16_t)(wy0 + title_h - 2));

            /* Window title caption (clipped strictly inside closer..fuller clearance) */
            {
                char wtitle[64];
                int32_t max_chars = (w - 34) / 8;
                char *p = wtitle;
                char *e;
                if (max_chars < 0) max_chars = 0;
                if (max_chars > 63) max_chars = 63;
                e = wtitle + max_chars;
                p = gn_append_str(p, e, c->label);
                if (max_chars >= 26) {
                    p = gn_append_str(p, e, " A=");
                    p = gn_append_u32(p, e, (uint32_t)s->a_tau_min);
                    p = gn_append_str(p, e, s->vdi_portal_mode ? " [.GEM]" : (s->ai_awake ? " [AI]" : " [0T]"));
                } else if (max_chars >= 20 && s->vdi_portal_mode) {
                    p = gn_append_str(p, e, " [.GEM]");
                }
                *p = '\0';
                gn_vdi_set_i1(vdi_ctx, dispatch, VDI_OP_VSWR_MODE, handle, VDI_MD_TRANS);
                gn_vdi_set_i1(vdi_ctx, dispatch, VDI_OP_VST_COLOR, handle,
                              monochrome_hatch_mode ? col_ink : col_bg);
                gn_vdi_gtext(vdi_ctx, dispatch, handle, (int16_t)(wx0 + 16), (int16_t)(wy0 + 11), wtitle);
            }

            /* Inline micro-simplex bar strip along left margin of this AES window */
            if (s->n_cands > 0u && h > 44) {
                uint32_t nb = (s->n_cands > 6u) ? 6u : s->n_cands;
                uint32_t bi;
                int32_t sx0 = wx0 + 6;
                int32_t sy0 = wy0 + title_h + 6;
                int32_t max_bw = (w > 160) ? 26 : 14;
                gn_vdi_set_i1(vdi_ctx, dispatch, VDI_OP_VSWR_MODE, handle, VDI_MD_REPLACE);
                gn_vdi_set_i1(vdi_ctx, dispatch, VDI_OP_VSF_INTERIOR, handle, VDI_FIS_SOLID);
                for (bi = 0u; bi < nb; ++bi) {
                    int32_t by = sy0 + (int32_t)bi * 5;
                    int32_t bw;
                    if (by + 4 >= wy1 - 4) break;
                    bw = (int32_t)(((uint64_t)s->probs_q15[bi] * (uint64_t)max_bw) >> 15);
                    if (bw < 2) bw = 2;
                    gn_vdi_set_i1(vdi_ctx, dispatch, VDI_OP_VSF_COLOR, handle,
                                  (s->probs_q15[bi] > c->tau_min_q15) ? accent : col_slate);
                    gn_vdi_bar(vdi_ctx, dispatch, handle, (int16_t)sx0, (int16_t)by,
                               (int16_t)(sx0 + bw), (int16_t)(by + 3));
                }
            }

            /* Step inward for next nested child computer C_{k+1} */
            {
                int32_t step_l = (w > 180) ? 38 : 16;
                int32_t step_r = (w > 180) ? 14 : 8;
                int32_t step_t = title_h + 10;
                int32_t step_b = (h > 140) ? 14 : 8;
                wx0 += step_l;
                wx1 -= step_r;
                wy0 += step_t;
                wy1 -= step_b;
            }
        }
    }

    /* =====================================================================
     * RIGHT 37%: SYNCHRONOUS TOWER TELEMETRY & HALBWACHS pre() BUS
     * ===================================================================== */
    {
        int32_t px0 = split_x + 10;
        int32_t px1 = rx1 - 10;
        int32_t py0 = ry0 + 24;
        int32_t avail_h = (ry1 - 24) - py0;
        int32_t card_h = (t->depth_count > 0u) ? ((avail_h - (int32_t)(t->depth_count - 1u) * 8) / (int32_t)t->depth_count) : 40;
        if (card_h > 62) card_h = 62;
        if (card_h < 28) card_h = 28;

        for (k = 0u; k < t->depth_count; ++k) {
            const gem_n_cell_t *c = &t->cells[k];
            const gem_n_cell_snap_t *s = c->has_pre ? &c->pre : &c->curr;
            int32_t cy0 = py0 + (int32_t)k * (card_h + 8);
            int32_t cy1 = cy0 + card_h;
            int16_t accent = col_blue;
            char line1[64], line2[64];
            char *p, *e;

            if (cy1 > ry1 - 20) break;

            if ((s->flags & (GEM_N_FLAG_ECHO_CHAMBER_F16 | GEM_N_FLAG_TAINT_CONTAINED |
                             GEM_N_FLAG_BANDPASS_COLLAPSE)) != 0u) {
                accent = col_pink;
            } else if ((s->flags & GEM_N_FLAG_FIXED_POINT_HALT) != 0u) {
                accent = col_cyan;
            } else if (s->ai_awake != 0u) {
                accent = col_amber;
            }

            gn_vdi_set_i1(vdi_ctx, dispatch, VDI_OP_VSWR_MODE, handle, VDI_MD_REPLACE);
            gn_vdi_set_i1(vdi_ctx, dispatch, VDI_OP_VSF_INTERIOR, handle,
                          monochrome_hatch_mode ? VDI_FIS_HOLLOW : VDI_FIS_SOLID);
            gn_vdi_set_i1(vdi_ctx, dispatch, VDI_OP_VSF_COLOR, handle, monochrome_hatch_mode ? col_ink : col_panel);
            gn_vdi_bar(vdi_ctx, dispatch, handle, (int16_t)px0, (int16_t)cy0, (int16_t)px1, (int16_t)cy1);

            gn_vdi_set_i1(vdi_ctx, dispatch, VDI_OP_VSL_TYPE, handle, 1);
            gn_vdi_set_i1(vdi_ctx, dispatch, VDI_OP_VSL_COLOR, handle, accent);
            gn_vdi_box(vdi_ctx, dispatch, handle, (int16_t)px0, (int16_t)cy0, (int16_t)px1, (int16_t)cy1);

            /* Line 1: Depth + Status Badge */
            p = line1; e = line1 + 63;
            p = gn_append_str(p, e, c->label);
            p = gn_append_str(p, e, " ");
            if (s->flags & GEM_N_FLAG_ECHO_CHAMBER_F16) {
                p = gn_append_str(p, e, "[F16-ECHO]");
            } else if (s->flags & GEM_N_FLAG_TAINT_CONTAINED) {
                p = gn_append_str(p, e, "[TAINT]");
            } else if (s->flags & GEM_N_FLAG_FIXED_POINT_HALT) {
                p = gn_append_str(p, e, "[d*-HALT]");
            } else if (s->ai_awake) {
                p = gn_append_str(p, e, "[AWAKE]");
            } else {
                p = gn_append_str(p, e, "[SLEEP-0T]");
            }
            *p = '\0';

            /* Line 2: Metrics (permille) */
            p = line2; e = line2 + 63;
            p = gn_append_str(p, e, "A=");
            p = gn_append_u32(p, e, (uint32_t)s->a_tau_min);
            p = gn_append_str(p, e, " P4=");
            p = gn_append_u32(p, e, ((uint32_t)s->phi4_q15 * 1000u) >> 15);
            p = gn_append_str(p, e, " KB=");
            p = gn_append_u32(p, e, ((uint32_t)s->k_band_q15 * 1000u) >> 15);
            p = gn_append_str(p, e, " V=");
            p = gn_append_u32(p, e, ((uint32_t)s->lyapunov_v_q15 * 1000u) >> 15);
            *p = '\0';

            gn_vdi_set_i1(vdi_ctx, dispatch, VDI_OP_VSWR_MODE, handle, VDI_MD_TRANS);
            gn_vdi_set_i1(vdi_ctx, dispatch, VDI_OP_VST_COLOR, handle, accent);
            gn_vdi_gtext(vdi_ctx, dispatch, handle, (int16_t)(px0 + 6), (int16_t)(cy0 + 12), line1);
            if (card_h >= 30) {
                gn_vdi_set_i1(vdi_ctx, dispatch, VDI_OP_VST_COLOR, handle, col_ink);
                gn_vdi_gtext(vdi_ctx, dispatch, handle, (int16_t)(px0 + 6), (int16_t)(cy0 + 24), line2);
            }

            /* Halbwachs pre() inter-layer connector arrow to k+1 */
            if (k + 1u < t->depth_count && cy1 + 8 < ry1 - 20) {
                int16_t ax = (int16_t)((px0 + px1) / 2);
                gn_vdi_set_i1(vdi_ctx, dispatch, VDI_OP_VSL_COLOR, handle, col_slate);
                gn_vdi_line2(vdi_ctx, dispatch, handle, ax, (int16_t)cy1, ax, (int16_t)(cy1 + 8));
            }
        }
    }

    /* Bottom Status Ribbon */
    {
        char foot[80];
        char *p = foot;
        char *e = foot + 79;
        p = gn_append_str(p, e, "WAKE=");
        p = gn_append_u32(p, e, t->total_ai_wakeups);
        p = gn_append_str(p, e, "  SLEEP0T=");
        p = gn_append_u32(p, e, t->total_zero_token_sleeps);
        p = gn_append_str(p, e, "  CAUSAL_REJ=");
        p = gn_append_u32(p, e, t->causal_reject_count);
        p = gn_append_str(p, e, "  ADVISORY-ONLY");
        *p = '\0';
        gn_vdi_set_i1(vdi_ctx, dispatch, VDI_OP_VSWR_MODE, handle, VDI_MD_TRANS);
        gn_vdi_set_i1(vdi_ctx, dispatch, VDI_OP_VST_COLOR, handle, col_ink);
        gn_vdi_gtext(vdi_ctx, dispatch, handle, (int16_t)(rx0 + 8), (int16_t)(ry1 - 4), foot);
    }

    return GEM_N_OK;
}
