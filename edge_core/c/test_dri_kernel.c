#include "dri_kernel.h"

#include <assert.h>
#include <stdio.h>

int main(void) {
    dri_kernel_t k;
    dri_kernel_init(&k);

    /* 1. Constitutional flags */
    assert(DRI_ADVISORY_ONLY == 1);
    assert(DRI_CLINICAL_ACTION_AUTHORIZED == 0);
    assert(DRI_SENTIENCE_CLAIMED == 0);

    /* 2. Lock hierarchy CLI -> QUEUE -> MEM -> THREAD */
    assert(dri_lock_acquire(&k, DRI_LOCK_MEM) == DRI_OK);
    assert(dri_lock_acquire(&k, DRI_LOCK_QUEUE) == DRI_ERR_LOCK_ORDER);
    assert(k.lock_violations == 1u);
    assert(dri_lock_release(&k, DRI_LOCK_MEM) == DRI_OK);

    /* 3. Protected pf_keep + rlsmx restart-from-head auto-release */
    int32_t vout = dri_spawn_process(&k, "VOUT0", 180u, 1u, 1u);
    int32_t w1 = dri_spawn_process(&k, "WORK1", 200u, 0u, 0u);
    int32_t w2 = dri_spawn_process(&k, "WORK2", 200u, 0u, 0u);
    assert(dri_abort_process(&k, vout, 0u) == DRI_ERR_PROTECTED_KEEP);

    int32_t mx_llm = dri_create_mx(&k, "MX_OLLAMA");
    int32_t mx_dsk = dri_create_mx(&k, "MX_DISK");
    assert(dri_acquire_mx(&k, mx_llm, w1) == 1);
    assert(dri_acquire_mx(&k, mx_dsk, w1) == 1);
    assert(dri_acquire_mx(&k, mx_llm, w2) == 0); /* blocked */
    assert(dri_detect_mx_cycle(&k) == 0);

    /* Circular wait cycle test via w3 <-> w4 */
    int32_t w3 = dri_spawn_process(&k, "CYC1", 200u, 0u, 0u);
    int32_t w4 = dri_spawn_process(&k, "CYC2", 200u, 0u, 0u);
    int32_t mxa = dri_create_mx(&k, "MX_A");
    int32_t mxb = dri_create_mx(&k, "MX_B");
    assert(dri_acquire_mx(&k, mxa, w3) == 1);
    assert(dri_acquire_mx(&k, mxb, w4) == 1);
    assert(dri_acquire_mx(&k, mxb, w3) == 0);
    assert(dri_acquire_mx(&k, mxa, w4) == 0);
    assert(dri_detect_mx_cycle(&k) == 1);
    assert(dri_abort_process(&k, w3, 0u) == DRI_OK);
    assert(dri_detect_mx_cycle(&k) == 0);

    /* rlsmx auto-release on w1 abort transfers MX_OLLAMA to w2 and frees MX_DISK */
    assert(dri_abort_process(&k, w1, 0u) == DRI_OK);
    assert(k.mxs[mx_llm].owner_pid == w2);
    assert(k.mxs[mx_dsk].owner_pid == -1);

    /* 4. pf_tempkeep deferred abort + flg_ignore stale IRQ absorption */
    int32_t w5 = dri_spawn_process(&k, "CRIT", 200u, 0u, 0u);
    assert(dri_enter_tempkeep(&k, w5) == 1);
    assert(dri_abort_process(&k, w5, 0u) == 1); /* deferred */
    assert(dri_exit_tempkeep(&k, w5) == DRI_OK);

    int32_t w6 = dri_spawn_process(&k, "IRQW", 195u, 0u, 0u);
    assert(dri_flag_wait(&k, 3u, w6) == 0);
    assert(dri_abort_process(&k, w6, 0u) == DRI_OK);
    assert(dri_flag_set(&k, 3u) == 2); /* stale IRQ absorbed */

    /* 5. BDOS 4-way record-lock SPLIT algebra + conflict check */
    assert(dri_lock_records(&k, 1u, w2, 0u, 100u) >= 0);
    assert(dri_lock_records(&k, 1u, w4, 50u, 60u) == DRI_ERR_LOCK_CONFLICT);
    assert(dri_unlock_records(&k, 1u, w2, 40u, 60u) == DRI_OK);
    uint32_t active_locks = 0u;
    for (uint32_t i = 0; i < DRI_MAX_LOCKS; ++i) {
        if (k.locks[i].active) {
            active_locks++;
        }
    }
    assert(active_locks == 2u);

    /* 6. Tick dispatch */
    assert(dri_step_tick(&k) > 0);
    printf("test_dri_kernel: ALL ZERO-HEAP C99 CHECKS PASSED (tick=%u)\n", k.tick);
    return 0;
}
