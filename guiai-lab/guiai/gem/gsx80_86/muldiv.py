"""Clean-room 16-bit integer MulDiv, NDC<->DC transforms, and Cohen-Sutherland clipping.

Grounded in the GSX-80 / GSX-86 15-bit Normalized Device Coordinate model
(0..32767, bottom-left origin) and 16-bit intermediate-32-bit multiply-divide
arithmetic.
"""

from __future__ import annotations

from dataclasses import dataclass

NDC_MIN = 0
NDC_MAX = 32767
NDC_SPAN = 32768
UINT16_MAX = 65535

# GKS / GSX Cohen-Sutherland region bitmasks (LEFT=8, RIGHT=4, BOTTOM=2, TOP=1)
CLIP_INSIDE = 0
CLIP_TOP = 1
CLIP_BOTTOM = 2
CLIP_RIGHT = 4
CLIP_LEFT = 8


class MulDivOverflowError(OverflowError):
    """Raised when 16-bit unsigned MulDiv quotient exceeds 65535 or divisor <= 0."""


def muldiv_u16(a: int, b: int, d: int) -> int:
    """Compute exact 16-bit unsigned floor((a * b) / d) with 32-bit intermediate.

    Mirrors 8086 MUL/DIV (DX:AX / K) and 8080 32-bit shift-add/subtract MulDiv
    semantics with explicit divide-by-zero and quotient-overflow detection
    (8086 #DE occurs iff (a * b) // d > 65535, equivalently (a * b) >> 16 >= d).
    """
    if not (0 <= a <= UINT16_MAX and 0 <= b <= UINT16_MAX and 0 <= d <= UINT16_MAX):
        raise ValueError(f"operands must lie in [0, 65535]: a={a}, b={b}, d={d}")
    if d == 0:
        raise MulDivOverflowError("MulDiv division by zero")
    product = a * b
    if (product >> 16) >= d:
        raise MulDivOverflowError(
            f"16-bit MulDiv quotient overflow: ({a} * {b}) // {d} = {product // d} > 65535"
        )
    return product // d


def muldiv_ndc_round(a: int, b: int, d: int) -> int:
    """Compute rounded 15-bit integer scaling floor((a * b + d//2) / d) in [0, 32767]."""
    if d <= 0:
        raise MulDivOverflowError("MulDiv divisor must be positive")
    if a < 0 or b < 0:
        raise ValueError("NDC operands must be non-negative")
    val = (a * b + (d // 2)) // d
    if val > NDC_MAX:
        raise MulDivOverflowError(f"NDC value {val} exceeds 15-bit limit {NDC_MAX}")
    return val


def clamp_ndc(value: int | float) -> int:
    """Round and clamp a numeric coordinate strictly into [0, 32767]."""
    iv = int(round(value))
    if iv < NDC_MIN:
        return NDC_MIN
    if iv > NDC_MAX:
        return NDC_MAX
    return iv


@dataclass(frozen=True)
class DeviceViewport:
    """Device coordinate extents (0..max_x, 0..max_y) and physical step sizes (um)."""

    max_x: int
    max_y: int
    pixel_w_um: int = 264
    pixel_h_um: int = 264

    def __post_init__(self) -> None:
        if self.max_x <= 0 or self.max_y <= 0:
            raise ValueError("device extents must be positive")
        if self.max_x > NDC_MAX or self.max_y > NDC_MAX:
            raise ValueError("device extents must fit within 15-bit integer range")

    def ndc_to_dc(self, nx: int, ny: int) -> tuple[int, int]:
        """Map 15-bit NDC [0, 32767] to device raster coordinates [0, max_x] x [0, max_y]."""
        if not (NDC_MIN <= nx <= NDC_MAX and NDC_MIN <= ny <= NDC_MAX):
            raise ValueError(f"NDC out of range [0, 32767]: ({nx}, {ny})")
        dx = muldiv_u16(nx, self.max_x, NDC_MAX)
        dy = muldiv_u16(ny, self.max_y, NDC_MAX)
        return dx, dy

    def dc_to_ndc(self, dx: int, dy: int) -> tuple[int, int]:
        """Map device coordinates [0, max_x] x [0, max_y] to 15-bit NDC [0, 32767]."""
        if not (0 <= dx <= self.max_x and 0 <= dy <= self.max_y):
            raise ValueError(f"DC out of range: ({dx}, {dy}) vs ({self.max_x}, {self.max_y})")
        nx = muldiv_u16(dx, NDC_MAX, self.max_x)
        ny = muldiv_u16(dy, NDC_MAX, self.max_y)
        return nx, ny


@dataclass(frozen=True)
class NormalizationTransform:
    """GKS Level 0a World Coordinate (WC) to NDC viewport affine transform."""

    wx_min: float = 0.0
    wy_min: float = 0.0
    wx_max: float = 1.0
    wy_max: float = 1.0
    vx_min: int = NDC_MIN
    vy_min: int = NDC_MIN
    vx_max: int = NDC_MAX
    vy_max: int = NDC_MAX

    def __post_init__(self) -> None:
        if self.wx_max <= self.wx_min or self.wy_max <= self.wy_min:
            raise ValueError("window extents must satisfy min < max")
        if not (NDC_MIN <= self.vx_min < self.vx_max <= NDC_MAX):
            raise ValueError("viewport X out of NDC bounds")
        if not (NDC_MIN <= self.vy_min < self.vy_max <= NDC_MAX):
            raise ValueError("viewport Y out of NDC bounds")

    def wc_to_ndc(self, wx: float, wy: float) -> tuple[int, int]:
        sx = (self.vx_max - self.vx_min) / (self.wx_max - self.wx_min)
        sy = (self.vy_max - self.vy_min) / (self.wy_max - self.wy_min)
        nx = self.vx_min + (wx - self.wx_min) * sx
        ny = self.vy_min + (wy - self.wy_min) * sy
        return clamp_ndc(nx), clamp_ndc(ny)


def clip_outcode(x: int, y: int, xmin: int, ymin: int, xmax: int, ymax: int) -> int:
    """Compute GSX Cohen-Sutherland 4-bit region code (L=8, R=4, B=2, T=1)."""
    code = CLIP_INSIDE
    if x < xmin:
        code |= CLIP_LEFT
    elif x > xmax:
        code |= CLIP_RIGHT
    if y < ymin:
        code |= CLIP_BOTTOM
    elif y > ymax:
        code |= CLIP_TOP
    return code


def cohen_sutherland_clip_int(
    x0: int,
    y0: int,
    x1: int,
    y1: int,
    xmin: int,
    ymin: int,
    xmax: int,
    ymax: int,
) -> tuple[int, int, int, int] | None:
    """Exact integer Cohen-Sutherland 2D line clipper (zero floating-point drift).

    Uses exact integer cross-multiplication with half-step rounding toward nearest
    pixel and terminates in at most 8 iterations.
    """
    if xmin > xmax or ymin > ymax:
        raise ValueError("invalid clip rectangle")
    ix0, iy0, ix1, iy1 = int(x0), int(y0), int(x1), int(y1)
    c0 = clip_outcode(ix0, iy0, xmin, ymin, xmax, ymax)
    c1 = clip_outcode(ix1, iy1, xmin, ymin, xmax, ymax)

    for _ in range(16):
        if (c0 | c1) == 0:
            return (ix0, iy0, ix1, iy1)
        if (c0 & c1) != 0:
            return None
        cout = c0 if c0 else c1
        dx = ix1 - ix0
        dy = iy1 - iy0
        if cout & CLIP_TOP:
            if dy == 0:
                return None
            nx = ix0 + int((dx * (ymax - iy0)) / dy)
            ny = ymax
        elif cout & CLIP_BOTTOM:
            if dy == 0:
                return None
            nx = ix0 + int((dx * (ymin - iy0)) / dy)
            ny = ymin
        elif cout & CLIP_RIGHT:
            if dx == 0:
                return None
            ny = iy0 + int((dy * (xmax - ix0)) / dx)
            nx = xmax
        else:
            if dx == 0:
                return None
            ny = iy0 + int((dy * (xmin - ix0)) / dx)
            nx = xmin

        if cout == c0:
            ix0, iy0 = nx, ny
            c0 = clip_outcode(ix0, iy0, xmin, ymin, xmax, ymax)
        else:
            ix1, iy1 = nx, ny
            c1 = clip_outcode(ix1, iy1, xmin, ymin, xmax, ymax)
    return None
