CC ?= gcc
ARM64_CC ?= aarch64-linux-gnu-gcc
CFLAGS ?= -O3 -std=c99 -Wall -Wextra -Werror
SAN_FLAGS ?= -fsanitize=address,undefined
LDFLAGS ?= -lm
TMP_BUILD ?= /tmp/zoe_edge_c_build
CACHE_DIR ?= $(HOME)/.cache/zoe_edge
PREFIX ?= $(HOME)/.local/lib

# Canonical ABI: zoe_edge_core.{c,h} (used by Shim 1 zoe_autonomy.shims.edge_ffi)
# Reference suite: zoe_edge.{c,h} (companion 36-case zero-heap C99 verification core)
CANONICAL_SRC := zoe_edge_core.c
CANONICAL_TEST := test_zoe_edge_core.c
REFERENCE_SRC := zoe_edge.c
REFERENCE_TEST := test_zoe_edge.c
DRI_SRC := dri_kernel.c
DRI_TEST := test_dri_kernel.c
DRI_CERN_SRC := dri_cern_primitives.c
DRI_CERN_TEST := test_dri_cern_primitives.c
DRI_FLEXOS_SRC := dri_flexos_async.c
DRI_FLEXOS_TEST := test_dri_flexos_async.c
DRI_FLEXOS_NET_V86_SRC := dri_flexos_net_v86.c
DRI_FLEXOS_NET_V86_TEST := test_dri_flexos_net_v86.c
DRI_CCPM31_SRC := dri_ccpm31_xios.c
DRI_CCPM31_TEST := test_dri_ccpm31_xios.c
DRI_CCPM20_SRC := dri_ccpm20_xios.c
DRI_CCPM20_TEST := test_dri_ccpm20_xios.c
DRI_CDOS386_SRC := dri_cdos386.c
DRI_CDOS386_TEST := test_dri_cdos386.c
DRI_BTREE_SRC := dri_access_btree.c
DRI_BTREE_TEST := test_dri_access_btree.c
DRI_SID_SRC := dri_sid_debug.c
DRI_SID_TEST := test_dri_sid_debug.c
DRI_CDOS_VMM_SRC := dri_cdos_vmm.c
DRI_CDOS_VMM_TEST := test_dri_cdos_vmm.c
DRI_COMMS_SRC := dri_comms_v2.c
DRI_COMMS_TEST := test_dri_comms_v2.c
GEM_N_TOWER_SRC := gem_n_tower.c gem_vdi.c
GEM_N_TOWER_TEST := test_gem_n_tower.c
GEM_CPM_BRAIN_SRC := gem_cpm_mpm_brain.c gem_vdi.c
GEM_CPM_BRAIN_TEST := test_gem_cpm_mpm_brain.c
GEM_MACH6_SRC := gem_n_mach_swarm_v6_16b.c gem_n_tower.c gem_cpm_mpm_brain.c gem_vdi.c dri_gem_aes.c dri_gem_vdi.c
ZOE_10T_SRC := zoe_10t_kronecker_moe.c test_zoe_10t_kronecker_moe.c
ZOE_LTB_SRC := zoe_ltb_braided_moe.c test_zoe_ltb_braided_moe.c
ZOE_BH_SRC := zoe_bio_helix.c test_zoe_bio_helix.c
ZOE_BHD_SRC := zoe_bio_helix_deep.c test_zoe_bio_helix_deep.c
INTEL_ISA_FLAGS ?= -msse4.2 -mbmi -mbmi2 -mpopcnt
AVX512_ISA_FLAGS ?= -mavx512f -mfma -msse4.2

.PHONY: all shared mach6 scale10t ltb biohelix biohelix-deep test test-mach6 test-scale10t test-ltb test-biohelix test-biohelix-deep arm64 clean

all: shared mach6 scale10t ltb biohelix biohelix-deep

biohelix-deep:
	mkdir -p $(TMP_BUILD) $(CACHE_DIR)
	$(CC) -O3 -std=c99 -Wall -Wextra -Werror -pthread $(AVX512_ISA_FLAGS) -I. $(ZOE_BHD_SRC) $(LDFLAGS) -o $(CACHE_DIR)/zoe_bio_helix_deep
	$(CC) -O3 -std=c99 -Wall -Wextra -Werror -pthread -I. $(ZOE_BHD_SRC) $(LDFLAGS) -o $(CACHE_DIR)/zoe_bio_helix_deep_scalar
	$(CC) -O3 -std=c99 -Wall -Wextra -Werror -fPIC -shared -pthread $(AVX512_ISA_FLAGS) -I. zoe_bio_helix_deep.c $(LDFLAGS) -o $(CACHE_DIR)/libzoe_bio_helix_deep.so

test-biohelix-deep: biohelix-deep
	$(CC) -O2 -std=c99 -Wall -Wextra -Werror -pthread $(SAN_FLAGS) -I. $(ZOE_BHD_SRC) $(LDFLAGS) -o $(TMP_BUILD)/test_zoe_bio_helix_deep_san
	$(TMP_BUILD)/test_zoe_bio_helix_deep_san --self-test
	$(CACHE_DIR)/zoe_bio_helix_deep --self-test
	$(CACHE_DIR)/zoe_bio_helix_deep_scalar --self-test
	rm -f $(TMP_BUILD)/test_zoe_bio_helix_deep_san

biohelix:
	mkdir -p $(TMP_BUILD) $(CACHE_DIR)
	$(CC) -O3 -std=c99 -Wall -Wextra -Werror -pthread $(AVX512_ISA_FLAGS) -I. $(ZOE_BH_SRC) $(LDFLAGS) -o $(CACHE_DIR)/zoe_bio_helix
	$(CC) -O3 -std=c99 -Wall -Wextra -Werror -pthread -I. $(ZOE_BH_SRC) $(LDFLAGS) -o $(CACHE_DIR)/zoe_bio_helix_scalar

test-biohelix: biohelix
	$(CC) -O2 -std=c99 -Wall -Wextra -Werror -pthread $(SAN_FLAGS) -I. $(ZOE_BH_SRC) $(LDFLAGS) -o $(TMP_BUILD)/test_zoe_bio_helix_san
	$(TMP_BUILD)/test_zoe_bio_helix_san --e-stage 8 --sweep 32 --threads 2
	$(CACHE_DIR)/zoe_bio_helix --e-stage 1000 --sweep 2000 --threads 4
	$(CACHE_DIR)/zoe_bio_helix_scalar --e-stage 8 --sweep 256 --threads 4
	rm -f $(TMP_BUILD)/test_zoe_bio_helix_san

ltb:
	mkdir -p $(TMP_BUILD) $(CACHE_DIR)
	$(CC) -O3 -std=c99 -Wall -Wextra -Werror -pthread $(AVX512_ISA_FLAGS) -I. $(ZOE_LTB_SRC) $(LDFLAGS) -o $(CACHE_DIR)/zoe_ltb_engine
	$(CC) -O3 -std=c99 -Wall -Wextra -Werror -pthread -I. $(ZOE_LTB_SRC) $(LDFLAGS) -o $(CACHE_DIR)/zoe_ltb_engine_scalar

test-ltb: ltb
	$(CC) -O2 -std=c99 -Wall -Wextra -Werror -pthread $(SAN_FLAGS) -I. $(ZOE_LTB_SRC) $(LDFLAGS) -o $(TMP_BUILD)/test_zoe_ltb_san
	$(TMP_BUILD)/test_zoe_ltb_san --layers 1 --e-stage 8 --sweep 32 --threads 2
	$(CACHE_DIR)/zoe_ltb_engine --layers 1 --e-stage 100 --sweep 1000 --threads 4
	$(CACHE_DIR)/zoe_ltb_engine_scalar --layers 1 --e-stage 8 --sweep 256 --threads 4
	rm -f $(TMP_BUILD)/test_zoe_ltb_san

scale10t:
	mkdir -p $(TMP_BUILD) $(CACHE_DIR)
	$(CC) -O3 -std=c99 -Wall -Wextra -Werror -pthread $(AVX512_ISA_FLAGS) -I. $(ZOE_10T_SRC) $(LDFLAGS) -o $(CACHE_DIR)/zoe_10t_engine
	$(CC) -O3 -std=c99 -Wall -Wextra -Werror -pthread -I. $(ZOE_10T_SRC) $(LDFLAGS) -o $(CACHE_DIR)/zoe_10t_engine_scalar

test-scale10t: scale10t
	$(CC) -O2 -std=c99 -Wall -Wextra -Werror -pthread $(SAN_FLAGS) -I. $(ZOE_10T_SRC) $(LDFLAGS) -o $(TMP_BUILD)/test_zoe_10t_san
	$(TMP_BUILD)/test_zoe_10t_san --rung 1B --sweep 128 --threads 2
	$(CACHE_DIR)/zoe_10t_engine --rung ladder --sweep 1000 --threads 4
	$(CACHE_DIR)/zoe_10t_engine_scalar --rung 1B --sweep 1000 --threads 4
	rm -f $(TMP_BUILD)/test_zoe_10t_san

mach6:
	mkdir -p $(TMP_BUILD) $(CACHE_DIR)
	$(CC) -O3 -std=c99 -Wall -Wextra -Werror -pthread $(INTEL_ISA_FLAGS) -I. $(GEM_MACH6_SRC) -o $(CACHE_DIR)/zoe_mach_swarm_v6_16b
	$(CC) -O3 -std=c99 -Wall -Wextra -Werror -pthread -I. $(GEM_MACH6_SRC) -o $(CACHE_DIR)/zoe_mach_swarm_v6_16b_lut

test-mach6: mach6
	$(CC) -O2 -std=c99 -Wall -Wextra -Werror $(SAN_FLAGS) -I. $(GEM_N_TOWER_TEST) $(GEM_N_TOWER_SRC) $(LDFLAGS) -o $(TMP_BUILD)/test_gem_n_tower
	$(TMP_BUILD)/test_gem_n_tower
	$(CC) -O2 -std=c99 -Wall -Wextra -Werror $(SAN_FLAGS) -I. $(GEM_CPM_BRAIN_TEST) $(GEM_CPM_BRAIN_SRC) $(LDFLAGS) -o $(TMP_BUILD)/test_gem_cpm_mpm_brain
	$(TMP_BUILD)/test_gem_cpm_mpm_brain
	$(CACHE_DIR)/zoe_mach_swarm_v6_16b --threads 4 --reserve-mib 1024 65536
	$(CACHE_DIR)/zoe_mach_swarm_v6_16b_lut --threads 4 --reserve-mib 1024 65536
	rm -f $(TMP_BUILD)/test_gem_n_tower $(TMP_BUILD)/test_gem_cpm_mpm_brain

shared:
	mkdir -p $(TMP_BUILD) $(CACHE_DIR) $(PREFIX)
	$(CC) $(CFLAGS) -fPIC -shared $(CANONICAL_SRC) $(LDFLAGS) -o $(TMP_BUILD)/libzoe_edge.so
	cp $(TMP_BUILD)/libzoe_edge.so $(CACHE_DIR)/libzoe_edge.so
	cp $(TMP_BUILD)/libzoe_edge.so $(PREFIX)/libzoe_edge.so

test:
	mkdir -p $(TMP_BUILD)
	python3 gen_dri_abi.py --self-test
	python3 gen_dri_abi.py --check
	$(CC) -O2 -std=c99 -Wall -Wextra -Werror $(SAN_FLAGS) -I. $(CANONICAL_TEST) $(CANONICAL_SRC) $(LDFLAGS) -o $(TMP_BUILD)/test_zoe_edge_core
	$(TMP_BUILD)/test_zoe_edge_core
	$(CC) -O2 -std=c99 -Wall -Wextra -Werror $(SAN_FLAGS) -I. $(REFERENCE_TEST) $(REFERENCE_SRC) $(CANONICAL_SRC) $(LDFLAGS) -o $(TMP_BUILD)/test_zoe_edge
	$(TMP_BUILD)/test_zoe_edge
	$(CC) -O2 -std=c99 -Wall -Wextra -Werror $(SAN_FLAGS) -I. $(DRI_TEST) $(DRI_SRC) $(LDFLAGS) -o $(TMP_BUILD)/test_dri_kernel
	$(TMP_BUILD)/test_dri_kernel
	$(CC) -O2 -std=c99 -Wall -Wextra -Werror $(INTEL_ISA_FLAGS) $(SAN_FLAGS) -I. $(DRI_TEST) $(DRI_SRC) $(LDFLAGS) -o $(TMP_BUILD)/test_dri_kernel_intel
	$(TMP_BUILD)/test_dri_kernel_intel
	$(CC) -O2 -std=c99 -Wall -Wextra -Werror $(SAN_FLAGS) -I. $(DRI_CERN_TEST) $(DRI_CERN_SRC) $(LDFLAGS) -o $(TMP_BUILD)/test_dri_cern_portable
	$(TMP_BUILD)/test_dri_cern_portable
	$(CC) -O2 -std=c99 -Wall -Wextra -Werror $(INTEL_ISA_FLAGS) $(SAN_FLAGS) -I. $(DRI_CERN_TEST) $(DRI_CERN_SRC) $(LDFLAGS) -o $(TMP_BUILD)/test_dri_cern_intel
	$(TMP_BUILD)/test_dri_cern_intel
	$(CC) -O2 -std=c99 -Wall -Wextra -Werror $(SAN_FLAGS) -I. $(DRI_FLEXOS_TEST) $(DRI_FLEXOS_SRC) $(DRI_CERN_SRC) $(LDFLAGS) -o $(TMP_BUILD)/test_dri_flexos_portable
	$(TMP_BUILD)/test_dri_flexos_portable
	$(CC) -O2 -std=c99 -Wall -Wextra -Werror $(INTEL_ISA_FLAGS) $(SAN_FLAGS) -I. $(DRI_FLEXOS_TEST) $(DRI_FLEXOS_SRC) $(DRI_CERN_SRC) $(LDFLAGS) -o $(TMP_BUILD)/test_dri_flexos_intel
	$(TMP_BUILD)/test_dri_flexos_intel
	$(CC) -O2 -std=c99 -Wall -Wextra -Werror $(SAN_FLAGS) -I. $(DRI_FLEXOS_NET_V86_TEST) $(DRI_FLEXOS_NET_V86_SRC) $(DRI_CERN_SRC) $(LDFLAGS) -o $(TMP_BUILD)/test_dri_flexos_net_v86_portable
	$(TMP_BUILD)/test_dri_flexos_net_v86_portable
	$(CC) -O2 -std=c99 -Wall -Wextra -Werror $(INTEL_ISA_FLAGS) $(SAN_FLAGS) -I. $(DRI_FLEXOS_NET_V86_TEST) $(DRI_FLEXOS_NET_V86_SRC) $(DRI_CERN_SRC) $(LDFLAGS) -o $(TMP_BUILD)/test_dri_flexos_net_v86_intel
	$(TMP_BUILD)/test_dri_flexos_net_v86_intel
	$(CC) -O2 -std=c99 -Wall -Wextra -Werror $(SAN_FLAGS) -I. $(DRI_CCPM31_TEST) $(DRI_CCPM31_SRC) $(DRI_CERN_SRC) $(LDFLAGS) -o $(TMP_BUILD)/test_dri_ccpm31_portable
	$(TMP_BUILD)/test_dri_ccpm31_portable
	$(CC) -O2 -std=c99 -Wall -Wextra -Werror $(INTEL_ISA_FLAGS) $(SAN_FLAGS) -I. $(DRI_CCPM31_TEST) $(DRI_CCPM31_SRC) $(DRI_CERN_SRC) $(LDFLAGS) -o $(TMP_BUILD)/test_dri_ccpm31_intel
	$(TMP_BUILD)/test_dri_ccpm31_intel
	$(CC) -O2 -std=c99 -Wall -Wextra -Werror $(SAN_FLAGS) -I. $(DRI_CCPM20_TEST) $(DRI_CCPM20_SRC) $(LDFLAGS) -o $(TMP_BUILD)/test_dri_ccpm20_portable
	$(TMP_BUILD)/test_dri_ccpm20_portable
	$(CC) -O2 -std=c99 -Wall -Wextra -Werror $(INTEL_ISA_FLAGS) $(SAN_FLAGS) -I. $(DRI_CCPM20_TEST) $(DRI_CCPM20_SRC) $(LDFLAGS) -o $(TMP_BUILD)/test_dri_ccpm20_intel
	$(TMP_BUILD)/test_dri_ccpm20_intel
	$(CC) -O2 -std=c99 -Wall -Wextra -Werror $(SAN_FLAGS) -I. $(DRI_CDOS386_TEST) $(DRI_CDOS386_SRC) $(DRI_CERN_SRC) $(LDFLAGS) -o $(TMP_BUILD)/test_dri_cdos386_portable
	$(TMP_BUILD)/test_dri_cdos386_portable
	$(CC) -O2 -std=c99 -Wall -Wextra -Werror $(INTEL_ISA_FLAGS) $(SAN_FLAGS) -I. $(DRI_CDOS386_TEST) $(DRI_CDOS386_SRC) $(DRI_CERN_SRC) $(LDFLAGS) -o $(TMP_BUILD)/test_dri_cdos386_intel
	$(TMP_BUILD)/test_dri_cdos386_intel
	$(CC) -O2 -std=c99 -Wall -Wextra -Werror $(SAN_FLAGS) -I. $(DRI_BTREE_TEST) $(DRI_BTREE_SRC) $(LDFLAGS) -o $(TMP_BUILD)/test_dri_btree_portable
	$(TMP_BUILD)/test_dri_btree_portable
	$(CC) -O2 -std=c99 -Wall -Wextra -Werror $(INTEL_ISA_FLAGS) $(SAN_FLAGS) -I. $(DRI_BTREE_TEST) $(DRI_BTREE_SRC) $(LDFLAGS) -o $(TMP_BUILD)/test_dri_btree_intel
	$(TMP_BUILD)/test_dri_btree_intel
	$(CC) -O2 -std=c99 -Wall -Wextra -Werror $(SAN_FLAGS) -I. $(DRI_SID_TEST) $(DRI_SID_SRC) $(DRI_FLEXOS_SRC) $(DRI_CERN_SRC) $(LDFLAGS) -o $(TMP_BUILD)/test_dri_sid_portable
	$(TMP_BUILD)/test_dri_sid_portable
	$(CC) -O2 -std=c99 -Wall -Wextra -Werror $(INTEL_ISA_FLAGS) $(SAN_FLAGS) -I. $(DRI_SID_TEST) $(DRI_SID_SRC) $(DRI_FLEXOS_SRC) $(DRI_CERN_SRC) $(LDFLAGS) -o $(TMP_BUILD)/test_dri_sid_intel
	$(TMP_BUILD)/test_dri_sid_intel
	$(CC) -O2 -std=c99 -Wall -Wextra -Werror $(SAN_FLAGS) -I. $(DRI_CDOS_VMM_TEST) $(DRI_CDOS_VMM_SRC) $(DRI_CERN_SRC) $(LDFLAGS) -o $(TMP_BUILD)/test_dri_cdos_vmm_portable
	$(TMP_BUILD)/test_dri_cdos_vmm_portable
	$(CC) -O2 -std=c99 -Wall -Wextra -Werror $(INTEL_ISA_FLAGS) $(SAN_FLAGS) -I. $(DRI_CDOS_VMM_TEST) $(DRI_CDOS_VMM_SRC) $(DRI_CERN_SRC) $(LDFLAGS) -o $(TMP_BUILD)/test_dri_cdos_vmm_intel
	$(TMP_BUILD)/test_dri_cdos_vmm_intel
	$(CC) -O2 -std=c99 -Wall -Wextra -Werror $(SAN_FLAGS) -I. $(DRI_COMMS_TEST) $(DRI_COMMS_SRC) $(DRI_FLEXOS_NET_V86_SRC) $(DRI_CERN_SRC) $(LDFLAGS) -o $(TMP_BUILD)/test_dri_comms_portable
	$(TMP_BUILD)/test_dri_comms_portable
	$(CC) -O2 -std=c99 -Wall -Wextra -Werror $(INTEL_ISA_FLAGS) $(SAN_FLAGS) -I. $(DRI_COMMS_TEST) $(DRI_COMMS_SRC) $(DRI_FLEXOS_NET_V86_SRC) $(DRI_CERN_SRC) $(LDFLAGS) -o $(TMP_BUILD)/test_dri_comms_intel
	$(TMP_BUILD)/test_dri_comms_intel
	$(MAKE) test-mach6
	$(MAKE) test-scale10t
	$(MAKE) test-ltb
	$(MAKE) test-biohelix
	$(MAKE) test-biohelix-deep
	rm -f $(TMP_BUILD)/test_zoe_edge_core $(TMP_BUILD)/test_zoe_edge $(TMP_BUILD)/test_dri_kernel $(TMP_BUILD)/test_dri_kernel_intel $(TMP_BUILD)/test_dri_cern_portable $(TMP_BUILD)/test_dri_cern_intel $(TMP_BUILD)/test_dri_flexos_portable $(TMP_BUILD)/test_dri_flexos_intel $(TMP_BUILD)/test_dri_flexos_net_v86_portable $(TMP_BUILD)/test_dri_flexos_net_v86_intel $(TMP_BUILD)/test_dri_ccpm31_portable $(TMP_BUILD)/test_dri_ccpm31_intel $(TMP_BUILD)/test_dri_ccpm20_portable $(TMP_BUILD)/test_dri_ccpm20_intel $(TMP_BUILD)/test_dri_cdos386_portable $(TMP_BUILD)/test_dri_cdos386_intel $(TMP_BUILD)/test_dri_btree_portable $(TMP_BUILD)/test_dri_btree_intel $(TMP_BUILD)/test_dri_sid_portable $(TMP_BUILD)/test_dri_sid_intel $(TMP_BUILD)/test_dri_cdos_vmm_portable $(TMP_BUILD)/test_dri_cdos_vmm_intel $(TMP_BUILD)/test_dri_comms_portable $(TMP_BUILD)/test_dri_comms_intel

arm64:
	mkdir -p $(TMP_BUILD)
	$(ARM64_CC) $(CFLAGS) -fPIC -shared $(CANONICAL_SRC) $(LDFLAGS) -o $(TMP_BUILD)/libzoe_edge_aarch64.so
	@if command -v file >/dev/null 2>&1; then file $(TMP_BUILD)/libzoe_edge_aarch64.so; fi

clean:
	rm -rf $(TMP_BUILD)
	rm -f $(CACHE_DIR)/libzoe_edge.so $(PREFIX)/libzoe_edge.so
