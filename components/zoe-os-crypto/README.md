# Zoe OS Crypto (`zoe-os-crypto`)

Clean-room freestanding C11 header implementing FIPS 180-4 SHA-512, SHA-384, and domain-separated SHA-384 Merkle tree folding for Zoe-GEM OS UEFI boot integrity verification with zero libc dependencies.

## Files
- `zoe_gem_sha512.h`: Freestanding C11 (`-ffreestanding -nostdlib`) header exposing `zoe_sha384_oneshot`, `zoe_merkle_hash_leaves_sha384`, `zoe_merkle_fold_sha384`, and SHA-512 primitives.
- `zoe_gem_sha512_bench.c`: Official NIST FIPS 180-4 CAVP vector verification and throughput benchmark harness.
- `test_zoe_gem_sha512.py`: `pytest` suite verifying strict freestanding UEFI compilation (`-std=c11 -ffreestanding -nostdlib -Wall -Wextra -Werror -pedantic`) and CAVP vectors.

## Verification
```bash
pytest components/zoe-os-crypto/test_zoe_gem_sha512.py -q
```

## Constitutional Framing
Open computational research and software integrity tooling only (`advisory_only=True`, `clinical_action_authorized=False`, `cure_claim=False`, `wet_lab_validation_required=True`, `sentience_claimed=False`, `zoe_clone_claimed=False`, `l5_agi_qualified=False`).
