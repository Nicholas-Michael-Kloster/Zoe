"""ctypes FFI bridge for the clean-room C99 GSX-80/86 core library."""

from __future__ import annotations

import ctypes
from pathlib import Path
import subprocess

_NATIVE_DIR = Path(__file__).resolve().parent
_C_SRC = _NATIVE_DIR / "gsx_core.c"
_SO_PATH = _NATIVE_DIR / "libzoe_gsx_core.so"


class GsxNativeCore:
    """Loaded C99 shared library handle for bit-exact parity verification."""

    def __init__(self, so_path: Path = _SO_PATH) -> None:
        self.so_path = so_path
        lib = ctypes.CDLL(str(so_path))

        lib.gsx_muldiv_u16.argtypes = [
            ctypes.c_uint16,
            ctypes.c_uint16,
            ctypes.c_uint16,
            ctypes.POINTER(ctypes.c_uint16),
        ]
        lib.gsx_muldiv_u16.restype = ctypes.c_int

        lib.gsx_clip_outcode.argtypes = [ctypes.c_int32] * 6
        lib.gsx_clip_outcode.restype = ctypes.c_int

        lib.gsx_cohen_sutherland_clip.argtypes = [ctypes.c_int32] * 8 + [
            ctypes.POINTER(ctypes.c_int32)
        ]
        lib.gsx_cohen_sutherland_clip.restype = ctypes.c_int

        lib.gsx_gks_draw_allowed.argtypes = [ctypes.c_int, ctypes.c_int]
        lib.gsx_gks_draw_allowed.restype = ctypes.c_int

        lib.gsx_tek4014_encode_xy.argtypes = [
            ctypes.c_uint16,
            ctypes.c_uint16,
            ctypes.POINTER(ctypes.c_uint8),
        ]
        lib.gsx_tek4014_encode_xy.restype = ctypes.c_int

        lib.gsx_tek4014_decode_xy.argtypes = [
            ctypes.POINTER(ctypes.c_uint8),
            ctypes.POINTER(ctypes.c_uint16),
            ctypes.POINTER(ctypes.c_uint16),
        ]
        lib.gsx_tek4014_decode_xy.restype = ctypes.c_int

        self._lib = lib

    def muldiv_u16(self, a: int, b: int, d: int) -> tuple[int, int]:
        out_q = ctypes.c_uint16(0)
        rc = self._lib.gsx_muldiv_u16(a, b, d, ctypes.byref(out_q))
        return rc, int(out_q.value)

    def cohen_sutherland_clip(
        self,
        x0: int,
        y0: int,
        x1: int,
        y1: int,
        xmin: int,
        ymin: int,
        xmax: int,
        ymax: int,
    ) -> tuple[int, int, int, int] | None:
        buf = (ctypes.c_int32 * 4)()
        rc = self._lib.gsx_cohen_sutherland_clip(x0, y0, x1, y1, xmin, ymin, xmax, ymax, buf)
        if rc == 1:
            return (int(buf[0]), int(buf[1]), int(buf[2]), int(buf[3]))
        if rc == 0:
            return None
        raise ValueError(f"C99 clipper error code {rc}")

    def gks_draw_allowed(self, gksopr: int, opcode: int) -> bool:
        return bool(self._lib.gsx_gks_draw_allowed(gksopr, opcode))

    def tek4014_encode_xy(self, x: int, y: int) -> bytes:
        buf = (ctypes.c_uint8 * 4)()
        rc = self._lib.gsx_tek4014_encode_xy(x, y, buf)
        if rc != 0:
            raise ValueError(f"Tek4014 encode error {rc} for ({x}, {y})")
        return bytes(buf)

    def tek4014_decode_xy(self, payload: bytes) -> tuple[int, int]:
        if len(payload) != 4:
            raise ValueError("Tek4014 payload must be exactly 4 bytes")
        buf = (ctypes.c_uint8 * 4)(*payload)
        ox = ctypes.c_uint16(0)
        oy = ctypes.c_uint16(0)
        rc = self._lib.gsx_tek4014_decode_xy(buf, ctypes.byref(ox), ctypes.byref(oy))
        if rc != 0:
            raise ValueError(f"Tek4014 decode error {rc}")
        return int(ox.value), int(oy.value)


def build_native_core(force: bool = False) -> Path:
    """Compile gsx_core.c into libzoe_gsx_core.so with strict C99 flags."""
    if force or not _SO_PATH.exists() or _C_SRC.stat().st_mtime > _SO_PATH.stat().st_mtime:
        subprocess.run(
            [
                "gcc",
                "-std=c99",
                "-Wall",
                "-Wextra",
                "-Werror",
                "-O2",
                "-shared",
                "-fPIC",
                "-o",
                str(_SO_PATH),
                str(_C_SRC),
            ],
            check=True,
        )
    return _SO_PATH


def load_native_core(auto_build: bool = True) -> GsxNativeCore:
    if auto_build:
        build_native_core(force=False)
    return GsxNativeCore(_SO_PATH)
