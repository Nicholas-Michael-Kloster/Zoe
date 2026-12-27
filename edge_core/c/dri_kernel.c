#include "dri_kernel.h"

#include <string.h>

static void copy_name(char dst[DRI_NAME_LEN], const char *src) {
    size_t i = 0;
    if (src != NULL) {
        for (; i + 1u < DRI_NAME_LEN && src[i] != '\0'; ++i) {
            dst[i] = src[i];
        }
    }
    dst[i] = '\0';
}

static dri_pd_t *find_pd(dri_kernel_t *k, int32_t pid) {
    for (uint32_t i = 0; i < DRI_MAX_PROCS; ++i) {
        if (k->procs[i].state != DRI_PROC_FREE && k->procs[i].pid == pid) {
            return &k->procs[i];
        }
    }
    return NULL;
}

static const dri_pd_t *find_pd_const(const dri_kernel_t *k, int32_t pid) {
    for (uint32_t i = 0; i < DRI_MAX_PROCS; ++i) {
        if (k->procs[i].state != DRI_PROC_FREE && k->procs[i].pid == pid) {
            return &k->procs[i];
        }
    }
    return NULL;
}

static void ready_remove(dri_kernel_t *k, int32_t pid) {
    for (uint32_t i = 0; i < k->ready_count; ++i) {
        if (k->ready_list[i] == pid) {
            for (uint32_t j = i; j + 1u < k->ready_count; ++j) {
                k->ready_list[j] = k->ready_list[j + 1u];
            }
            k->ready_count--;
            return;
        }
    }
}

static void ready_insert(dri_kernel_t *k, int32_t pid, uint8_t resource_boost) {
    dri_pd_t *pd = find_pd(k, pid);
    if (pd == NULL) {
        return;
    }
    ready_remove(k, pid);
    pd->state = DRI_PROC_READY;
    if (k->ready_count >= DRI_MAX_PROCS) {
        return;
    }
    uint32_t pos = k->ready_count;
    for (uint32_t i = 0; i < k->ready_count; ++i) {
        const dri_pd_t *other = find_pd_const(k, k->ready_list[i]);
        if (other == NULL) {
            continue;
        }
        if (resource_boost) {
            if (pd->priority <= other->priority) {
                pos = i;
                break;
            }
        } else {
            if (pd->priority < other->priority) {
                pos = i;
                break;
            }
        }
    }
    for (uint32_t j = k->ready_count; j > pos; --j) {
        k->ready_list[j] = k->ready_list[j - 1u];
    }
    k->ready_list[pos] = pid;
    k->ready_count++;
}

void dri_kernel_init(dri_kernel_t *k) {
    if (k == NULL) {
        return;
    }
    memset(k, 0, sizeof(*k));
    k->next_pid = 1;
    k->running_pid = -1;
    for (uint32_t i = 0; i < DRI_MAX_PROCS; ++i) {
        k->procs[i].wait_mx_idx = -1;
    }
    for (uint32_t i = 0; i < DRI_MAX_MX; ++i) {
        k->mxs[i].owner_pid = -1;
    }
    for (uint32_t i = 0; i < DRI_MAX_FLAGS; ++i) {
        k->flags[i].waiter_pid = -1;
    }
}

int32_t dri_lock_acquire(dri_kernel_t *k, dri_lock_level_t level) {
    if (k == NULL || level == DRI_LOCK_NONE || k->lock_depth >= 8u) {
        return DRI_ERR_INVALID;
    }
    if (k->lock_depth > 0u && level <= k->lock_stack[k->lock_depth - 1u]) {
        k->lock_violations++;
        return DRI_ERR_LOCK_ORDER;
    }
    k->lock_stack[k->lock_depth++] = level;
    return DRI_OK;
}

int32_t dri_lock_release(dri_kernel_t *k, dri_lock_level_t level) {
    if (k == NULL || k->lock_depth == 0u || k->lock_stack[k->lock_depth - 1u] != level) {
        if (k != NULL) {
            k->lock_violations++;
        }
        return DRI_ERR_LOCK_ORDER;
    }
    k->lock_depth--;
    return DRI_OK;
}

int32_t dri_spawn_process(dri_kernel_t *k, const char *name, uint8_t prio, uint8_t pf_sys, uint8_t pf_keep) {
    if (k == NULL) {
        return DRI_ERR_INVALID;
    }
    for (uint32_t i = 0; i < DRI_MAX_PROCS; ++i) {
        if (k->procs[i].state == DRI_PROC_FREE || k->procs[i].state == DRI_PROC_TERM) {
            dri_pd_t *pd = &k->procs[i];
            memset(pd, 0, sizeof(*pd));
            pd->pid = k->next_pid++;
            copy_name(pd->name, name);
            pd->priority = prio;
            pd->state = DRI_PROC_READY;
            pd->pf_sys = pf_sys;
            pd->pf_keep = pf_keep;
            pd->wait_mx_idx = -1;
            ready_insert(k, pd->pid, 0u);
            return pd->pid;
        }
    }
    return DRI_ERR_FULL;
}

int32_t dri_create_mx(dri_kernel_t *k, const char *name) {
    if (k == NULL) {
        return DRI_ERR_INVALID;
    }
    for (uint32_t i = 0; i < DRI_MAX_MX; ++i) {
        if (!k->mxs[i].active) {
            memset(&k->mxs[i], 0, sizeof(k->mxs[i]));
            copy_name(k->mxs[i].name, name);
            k->mxs[i].active = 1u;
            k->mxs[i].owner_pid = -1;
            return (int32_t)i;
        }
    }
    return DRI_ERR_FULL;
}

int32_t dri_acquire_mx(dri_kernel_t *k, int32_t mx_idx, int32_t pid) {
    if (k == NULL || mx_idx < 0 || (uint32_t)mx_idx >= DRI_MAX_MX || !k->mxs[mx_idx].active) {
        return DRI_ERR_INVALID;
    }
    dri_pd_t *pd = find_pd(k, pid);
    if (pd == NULL || pd->state == DRI_PROC_TERM) {
        return DRI_ERR_INVALID;
    }
    dri_mx_t *mx = &k->mxs[mx_idx];
    if (mx->owner_pid < 0 || mx->owner_pid == pid) {
        mx->owner_pid = pid;
        return 1; /* acquired */
    }
    mx->contentions++;
    ready_remove(k, pid);
    if (k->running_pid == pid) {
        k->running_pid = -1;
    }
    pd->state = DRI_PROC_WAIT_MX;
    pd->pf_resource = 1u;
    pd->wait_mx_idx = (int8_t)mx_idx;
    if (mx->waiter_count < DRI_MAX_PROCS) {
        /* Priority-ordered waiter insertion */
        uint32_t pos = mx->waiter_count;
        for (uint32_t i = 0; i < mx->waiter_count; ++i) {
            const dri_pd_t *other = find_pd_const(k, mx->waiters[i]);
            if (other != NULL && pd->priority < other->priority) {
                pos = i;
                break;
            }
        }
        for (uint32_t j = mx->waiter_count; j > pos; --j) {
            mx->waiters[j] = mx->waiters[j - 1u];
        }
        mx->waiters[pos] = pid;
        mx->waiter_count++;
    }
    return 0; /* blocked */
}

int32_t dri_release_mx(dri_kernel_t *k, int32_t mx_idx, int32_t pid) {
    if (k == NULL || mx_idx < 0 || (uint32_t)mx_idx >= DRI_MAX_MX || !k->mxs[mx_idx].active) {
        return DRI_ERR_INVALID;
    }
    dri_mx_t *mx = &k->mxs[mx_idx];
    if (mx->owner_pid != pid) {
        return DRI_ERR_UNOWNED_MX;
    }
    if (mx->waiter_count > 0u) {
        int32_t next_pid = mx->waiters[0];
        for (uint32_t j = 0; j + 1u < mx->waiter_count; ++j) {
            mx->waiters[j] = mx->waiters[j + 1u];
        }
        mx->waiter_count--;
        mx->owner_pid = next_pid;
        dri_pd_t *npd = find_pd(k, next_pid);
        if (npd != NULL) {
            npd->wait_mx_idx = -1;
            ready_insert(k, next_pid, 1u); /* pf_resource wake-boost */
        }
        return next_pid;
    }
    mx->owner_pid = -1;
    return DRI_OK;
}

static void rlsmx_restart_from_head(dri_kernel_t *k, int32_t pid) {
    for (;;) {
        int32_t found = -1;
        for (uint32_t i = 0; i < DRI_MAX_MX; ++i) {
            if (k->mxs[i].active && k->mxs[i].owner_pid == pid) {
                found = (int32_t)i;
                break;
            }
        }
        if (found < 0) {
            break;
        }
        dri_release_mx(k, found, pid);
    }
}

int32_t dri_flag_wait(dri_kernel_t *k, uint32_t flag_id, int32_t pid) {
    if (k == NULL || flag_id >= DRI_MAX_FLAGS) {
        return DRI_ERR_INVALID;
    }
    dri_flag_t *f = &k->flags[flag_id];
    if (f->is_set) {
        f->is_set = 0u;
        return 1; /* consumed */
    }
    if (f->waiter_pid >= 0 && f->waiter_pid != pid) {
        return DRI_ERR_FLAG_UNDERRUN;
    }
    dri_pd_t *pd = find_pd(k, pid);
    if (pd == NULL) {
        return DRI_ERR_INVALID;
    }
    ready_remove(k, pid);
    pd->state = DRI_PROC_WAIT_FLAG;
    pd->pf_resource = 1u;
    f->waiter_pid = pid;
    return 0; /* blocked */
}

int32_t dri_flag_set(dri_kernel_t *k, uint32_t flag_id) {
    if (k == NULL || flag_id >= DRI_MAX_FLAGS) {
        return DRI_ERR_INVALID;
    }
    dri_flag_t *f = &k->flags[flag_id];
    if (f->flg_ignore) {
        f->flg_ignore = 0u;
        return 2; /* absorbed stale IRQ */
    }
    if (f->waiter_pid >= 0) {
        int32_t wpid = f->waiter_pid;
        f->waiter_pid = -1;
        ready_insert(k, wpid, 1u);
        return 1; /* woke waiter */
    }
    if (f->is_set) {
        f->overruns++;
        return DRI_ERR_FLAG_OVERRUN;
    }
    f->is_set = 1u;
    return DRI_OK;
}

int32_t dri_enter_tempkeep(dri_kernel_t *k, int32_t pid) {
    dri_pd_t *pd = find_pd(k, pid);
    if (pd == NULL) {
        return DRI_ERR_INVALID;
    }
    if (pd->tkcnt < 255u) {
        pd->tkcnt++;
    }
    return (int32_t)pd->tkcnt;
}

int32_t dri_exit_tempkeep(dri_kernel_t *k, int32_t pid) {
    dri_pd_t *pd = find_pd(k, pid);
    if (pd == NULL) {
        return DRI_ERR_INVALID;
    }
    if (pd->tkcnt > 0u) {
        pd->tkcnt--;
    }
    if (pd->tkcnt == 0u && pd->pf_ctlc) {
        return dri_abort_process(k, pid, 0u);
    }
    return DRI_OK;
}

int32_t dri_abort_process(dri_kernel_t *k, int32_t pid, uint8_t force) {
    dri_pd_t *pd = find_pd(k, pid);
    if (pd == NULL) {
        return DRI_ERR_INVALID;
    }
    if (pd->pf_keep && !force) {
        return DRI_ERR_PROTECTED_KEEP;
    }
    if (pd->tkcnt > 0u && !force) {
        pd->pf_ctlc = 1u;
        return 1; /* deferred until exit_tempkeep */
    }
    ready_remove(k, pid);
    if (k->running_pid == pid) {
        k->running_pid = -1;
    }
    for (uint32_t i = 0; i < DRI_MAX_MX; ++i) {
        dri_mx_t *mx = &k->mxs[i];
        for (uint32_t j = 0; j < mx->waiter_count; ++j) {
            if (mx->waiters[j] == pid) {
                for (uint32_t m = j; m + 1u < mx->waiter_count; ++m) {
                    mx->waiters[m] = mx->waiters[m + 1u];
                }
                mx->waiter_count--;
                break;
            }
        }
    }
    for (uint32_t i = 0; i < DRI_MAX_FLAGS; ++i) {
        if (k->flags[i].waiter_pid == pid) {
            k->flags[i].waiter_pid = -1;
            k->flags[i].flg_ignore = 1u;
        }
    }
    rlsmx_restart_from_head(k, pid);
    for (uint32_t i = 0; i < DRI_MAX_LOCKS; ++i) {
        if (k->locks[i].active && k->locks[i].pid == pid) {
            k->locks[i].active = 0u;
        }
    }
    pd->state = DRI_PROC_TERM;
    pd->wait_mx_idx = -1;
    return DRI_OK;
}

int32_t dri_lock_records(dri_kernel_t *k, uint32_t file_id, int32_t pid, uint32_t start_rec, uint32_t end_rec) {
    if (k == NULL || end_rec < start_rec) {
        return DRI_ERR_INVALID;
    }
    for (uint32_t i = 0; i < DRI_MAX_LOCKS; ++i) {
        const dri_reclock_t *lk = &k->locks[i];
        if (lk->active && lk->file_id == file_id && lk->pid != pid) {
            if (!(end_rec < lk->start_rec || start_rec > lk->end_rec)) {
                return DRI_ERR_LOCK_CONFLICT;
            }
        }
    }
    for (uint32_t i = 0; i < DRI_MAX_LOCKS; ++i) {
        if (!k->locks[i].active) {
            k->locks[i].active = 1u;
            k->locks[i].pid = pid;
            k->locks[i].file_id = file_id;
            k->locks[i].start_rec = start_rec;
            k->locks[i].end_rec = end_rec;
            return (int32_t)i;
        }
    }
    return DRI_ERR_FULL;
}

int32_t dri_unlock_records(dri_kernel_t *k, uint32_t file_id, int32_t pid, uint32_t start_rec, uint32_t end_rec) {
    if (k == NULL || end_rec < start_rec) {
        return DRI_ERR_INVALID;
    }
    /* Pass 1: atomic capacity pre-check for SPLIT cases */
    int32_t active_cnt = 0;
    int32_t delta = 0;
    for (uint32_t i = 0; i < DRI_MAX_LOCKS; ++i) {
        const dri_reclock_t *lk = &k->locks[i];
        if (!lk->active) {
            continue;
        }
        active_cnt++;
        if (lk->file_id != file_id || lk->pid != pid) {
            continue;
        }
        if (end_rec < lk->start_rec || start_rec > lk->end_rec) {
            continue;
        }
        if (start_rec <= lk->start_rec && end_rec >= lk->end_rec) {
            delta--; /* COVER */
        } else if (start_rec > lk->start_rec && end_rec < lk->end_rec) {
            delta++; /* SPLIT */
        }
    }
    if (active_cnt + delta > (int32_t)DRI_MAX_LOCKS) {
        return DRI_ERR_SPLIT_OVERFLOW;
    }

    /* Pass 2: apply 4-way algebra atomically */
    for (uint32_t i = 0; i < DRI_MAX_LOCKS; ++i) {
        dri_reclock_t *lk = &k->locks[i];
        if (!lk->active || lk->file_id != file_id || lk->pid != pid) {
            continue;
        }
        if (end_rec < lk->start_rec || start_rec > lk->end_rec) {
            continue;
        }
        if (start_rec <= lk->start_rec && end_rec >= lk->end_rec) {
            lk->active = 0u; /* COVER */
        } else if (start_rec > lk->start_rec && end_rec < lk->end_rec) {
            uint32_t orig_end = lk->end_rec;
            lk->end_rec = start_rec - 1u; /* SPLIT left */
            for (uint32_t s = 0; s < DRI_MAX_LOCKS; ++s) {
                if (!k->locks[s].active) {
                    k->locks[s].active = 1u;
                    k->locks[s].pid = pid;
                    k->locks[s].file_id = file_id;
                    k->locks[s].start_rec = end_rec + 1u;
                    k->locks[s].end_rec = orig_end;
                    break;
                }
            }
        } else if (start_rec <= lk->start_rec) {
            lk->start_rec = end_rec + 1u; /* PREFIX */
        } else {
            lk->end_rec = start_rec - 1u; /* SUFFIX */
        }
    }
    return DRI_OK;
}

int32_t dri_detect_mx_cycle(const dri_kernel_t *k) {
    if (k == NULL) {
        return 0;
    }
    for (uint32_t i = 0; i < DRI_MAX_PROCS; ++i) {
        if (k->procs[i].state != DRI_PROC_WAIT_MX) {
            continue;
        }
        int32_t start_pid = k->procs[i].pid;
        int32_t cur = start_pid;
        for (uint32_t hop = 0; hop < DRI_MAX_PROCS; ++hop) {
            const dri_pd_t *pd = find_pd_const(k, cur);
            if (pd == NULL || pd->state != DRI_PROC_WAIT_MX || pd->wait_mx_idx < 0) {
                break;
            }
            int32_t owner = k->mxs[pd->wait_mx_idx].owner_pid;
            if (owner < 0) {
                break;
            }
            if (owner == start_pid) {
                return 1; /* circular deadlock detected */
            }
            cur = owner;
        }
    }
    return 0;
}

int32_t dri_step_tick(dri_kernel_t *k) {
    if (k == NULL) {
        return DRI_ERR_INVALID;
    }
    k->tick++;
    if (k->ready_count == 0u) {
        k->running_pid = -1;
        return 0;
    }
    int32_t pid = k->ready_list[0];
    ready_remove(k, pid);
    dri_pd_t *pd = find_pd(k, pid);
    if (pd != NULL) {
        pd->state = DRI_PROC_RUN;
        pd->cpu_ticks++;
        k->running_pid = pid;
        ready_insert(k, pid, 0u);
    }
    return pid;
}
