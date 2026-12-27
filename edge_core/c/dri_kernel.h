#ifndef ZOE_DRI_KERNEL_H
#define ZOE_DRI_KERNEL_H

#include <stddef.h>
#include <stdint.h>

#ifdef __cplusplus
extern "C" {
#endif

/* Zero-heap fixed capacity limits for bare-metal UEFI & edge C99 mirror. */
#define DRI_MAX_PROCS   32u
#define DRI_MAX_MX      16u
#define DRI_MAX_FLAGS   32u
#define DRI_MAX_LOCKS   64u
#define DRI_NAME_LEN    16u

/* Constitutional invariants (non-clinical advisory research). */
#define DRI_ADVISORY_ONLY              1
#define DRI_CLINICAL_ACTION_AUTHORIZED 0
#define DRI_CURE_CLAIM                 0
#define DRI_WET_LAB_REQUIRED           1
#define DRI_SENTIENCE_CLAIMED          0
#define DRI_CLONE_CLAIMED              0
#define DRI_L5_AGI_QUALIFIED           0

/* Error codes (0 = OK, negative = error). */
#define DRI_OK                    0
#define DRI_ERR_INVALID          -1
#define DRI_ERR_FULL             -2
#define DRI_ERR_LOCK_ORDER       -3
#define DRI_ERR_PROTECTED_KEEP   -4
#define DRI_ERR_UNOWNED_MX       -5
#define DRI_ERR_FLAG_UNDERRUN    -6
#define DRI_ERR_FLAG_OVERRUN     -7
#define DRI_ERR_LOCK_CONFLICT    -8
#define DRI_ERR_SPLIT_OVERFLOW   -9

/* Mandatory global lock hierarchy: CLI(1) -> QUEUE(2) -> MEM(3) -> THREAD(4). */
typedef enum {
    DRI_LOCK_NONE   = 0,
    DRI_LOCK_CLI    = 1,
    DRI_LOCK_QUEUE  = 2,
    DRI_LOCK_MEM    = 3,
    DRI_LOCK_THREAD = 4
} dri_lock_level_t;

typedef enum {
    DRI_PROC_FREE      = 0,
    DRI_PROC_READY     = 1,
    DRI_PROC_RUN       = 2,
    DRI_PROC_WAIT_MX   = 3,
    DRI_PROC_WAIT_FLAG = 4,
    DRI_PROC_TERM      = 5
} dri_proc_state_t;

typedef struct {
    int32_t pid;
    char name[DRI_NAME_LEN];
    uint8_t priority;     /* 0 = highest, 255 = idle */
    uint8_t state;        /* dri_proc_state_t */
    uint8_t pf_sys;
    uint8_t pf_keep;
    uint8_t pf_resource;
    uint8_t pf_ctlc;
    uint8_t tkcnt;        /* pf_tempkeep nested deferral depth */
    int8_t  wait_mx_idx;  /* -1 if none */
    uint32_t cpu_ticks;
} dri_pd_t;

typedef struct {
    char name[DRI_NAME_LEN];
    uint8_t active;
    int32_t owner_pid;    /* -1 if free */
    int32_t waiters[DRI_MAX_PROCS];
    uint32_t waiter_count;
    uint32_t contentions;
} dri_mx_t;

typedef struct {
    uint8_t is_set;
    uint8_t flg_ignore;   /* absorbs stale IRQ completion after abtflg */
    int32_t waiter_pid;   /* -1 if none */
    uint32_t overruns;
} dri_flag_t;

typedef struct {
    uint8_t active;
    int32_t pid;
    uint32_t file_id;
    uint32_t start_rec;
    uint32_t end_rec;     /* inclusive */
} dri_reclock_t;

typedef struct {
    uint32_t tick;
    int32_t next_pid;
    int32_t running_pid;
    dri_lock_level_t lock_stack[8];
    uint32_t lock_depth;
    uint32_t lock_violations;
    dri_pd_t procs[DRI_MAX_PROCS];
    int32_t ready_list[DRI_MAX_PROCS];
    uint32_t ready_count;
    dri_mx_t mxs[DRI_MAX_MX];
    dri_flag_t flags[DRI_MAX_FLAGS];
    dri_reclock_t locks[DRI_MAX_LOCKS];
} dri_kernel_t;

void    dri_kernel_init(dri_kernel_t *k);
int32_t dri_lock_acquire(dri_kernel_t *k, dri_lock_level_t level);
int32_t dri_lock_release(dri_kernel_t *k, dri_lock_level_t level);

int32_t dri_spawn_process(dri_kernel_t *k, const char *name, uint8_t prio, uint8_t pf_sys, uint8_t pf_keep);
int32_t dri_create_mx(dri_kernel_t *k, const char *name);
int32_t dri_acquire_mx(dri_kernel_t *k, int32_t mx_idx, int32_t pid);
int32_t dri_release_mx(dri_kernel_t *k, int32_t mx_idx, int32_t pid);

int32_t dri_flag_wait(dri_kernel_t *k, uint32_t flag_id, int32_t pid);
int32_t dri_flag_set(dri_kernel_t *k, uint32_t flag_id);

int32_t dri_enter_tempkeep(dri_kernel_t *k, int32_t pid);
int32_t dri_exit_tempkeep(dri_kernel_t *k, int32_t pid);
int32_t dri_abort_process(dri_kernel_t *k, int32_t pid, uint8_t force);

int32_t dri_lock_records(dri_kernel_t *k, uint32_t file_id, int32_t pid, uint32_t start_rec, uint32_t end_rec);
int32_t dri_unlock_records(dri_kernel_t *k, uint32_t file_id, int32_t pid, uint32_t start_rec, uint32_t end_rec);

int32_t dri_detect_mx_cycle(const dri_kernel_t *k);
int32_t dri_step_tick(dri_kernel_t *k);

#ifdef __cplusplus
}
#endif

#endif /* ZOE_DRI_KERNEL_H */
