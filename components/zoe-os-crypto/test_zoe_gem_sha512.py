"""Verification tests for the clean-room freestanding C11 SHA-512 / SHA-384 engine."""
from __future__ import annotations

import pathlib
import shutil
import subprocess
import tempfile

import pytest

CRYPTO_DIR = pathlib.Path(__file__).resolve().parent
HEADER_PATH = CRYPTO_DIR / "zoe_gem_sha512.h"
BENCH_SRC = CRYPTO_DIR / "zoe_gem_sha512_bench.c"


@pytest.mark.skipif(shutil.which("gcc") is None, reason="gcc compiler not available")
def test_freestanding_uefi_compile_zero_warnings() -> None:
    """Confirm zoe_gem_sha512.h compiles cleanly in strict freestanding mode (zero libc)."""
    with tempfile.TemporaryDirectory() as tmp:
        stub = pathlib.Path(tmp) / "freestanding_check.c"
        obj = pathlib.Path(tmp) / "freestanding_check.o"
        stub.write_text(
            '#include "zoe_gem_sha512.h"\n'
            "void zoe_uefi_boot_hash(const uint8_t *img, size_t len, uint8_t out[48]) {\n"
            "    zoe_sha384_oneshot(img, len, out);\n"
            "}\n"
            "void zoe_uefi_merkle_root2(const uint8_t *a, size_t alen, const uint8_t *b, size_t blen, uint8_t root[48]) {\n"
            "    uint8_t nodes[96];\n"
            "    const uint8_t *items[2] = {a, b};\n"
            "    const size_t lens[2] = {alen, blen};\n"
            "    zoe_merkle_hash_leaves_sha384(items, lens, 2U, nodes);\n"
            "    zoe_merkle_fold_sha384(nodes, 2U, root);\n"
            "}\n",
            encoding="utf-8",
        )
        res = subprocess.run(
            [
                "gcc",
                "-std=c11",
                "-ffreestanding",
                "-nostdlib",
                "-O2",
                "-Wall",
                "-Wextra",
                "-Werror",
                "-pedantic",
                f"-I{CRYPTO_DIR}",
                "-c",
                str(stub),
                "-o",
                str(obj),
            ],
            capture_output=True,
            text=True,
            check=False,
        )
        assert res.returncode == 0, f"Freestanding compile failed:\n{res.stderr}"
        assert obj.exists() and obj.stat().st_size > 0


@pytest.mark.skipif(shutil.which("gcc") is None, reason="gcc compiler not available")
def test_nist_cavp_vectors_and_native_benchmark() -> None:
    """Compile and run all official NIST FIPS 180-4 SHA-512 & SHA-384 vectors plus bench."""
    with tempfile.TemporaryDirectory() as tmp:
        exe = pathlib.Path(tmp) / "zoe_gem_sha512_bench"
        build = subprocess.run(
            [
                "gcc",
                "-std=c11",
                "-O3",
                "-Wall",
                "-Wextra",
                "-Werror",
                "-pedantic",
                f"-I{CRYPTO_DIR}",
                str(BENCH_SRC),
                "-o",
                str(exe),
            ],
            capture_output=True,
            text=True,
            check=False,
        )
        assert build.returncode == 0, f"Build failed:\n{build.stderr}"
        run = subprocess.run([str(exe), "--bench"], capture_output=True, text=True, check=False)
        assert run.returncode == 0, f"CAVP run failed:\n{run.stdout}\n{run.stderr}"
        assert "ALL_CAVP_TESTS_PASS" in run.stdout
        assert "PASS [SHA-384 Merkle domain-separated helpers]" in run.stdout
        assert "BENCH SHA-384" in run.stdout
        assert "BENCH SHA-512" in run.stdout
        assert "BENCH SHA384-MERKLE" in run.stdout
