"""Build 7 (Tetra 1,0): Zero-Cloud 3D Brain MRI Longitudinal Diff & Plain-English Translator."""

from __future__ import annotations

import argparse
import gzip
import importlib.util
import io
import math
import struct
import sys
import zipfile
import zlib
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np
from matplotlib.backends.backend_agg import FigureCanvasAgg
from matplotlib.figure import Figure
from scipy import ndimage  # type: ignore[import-untyped]

from neuro_suite.core.formatting import (
    NON_CLINICAL_DISCLAIMER,
    assert_no_em_dashes,
    build_json_envelope,
    clean_str,
    dumps_json,
    render_md_footer,
    render_md_header,
    strip_em_dashes,
    utc_now_iso,
)
from neuro_suite.core.validation import (
    ValidationError,
    validate_nonempty_str,
    validate_positive_float,
)

BUILD_ID: int = 7
SISTER: str = "Tetra"
COORDS: tuple[int, int] = (1, 0)
SUBCOMMAND: str = "mri-diff"

PUBLIC_DATASETS: tuple[str, ...] = (
    "niivue-t1-gd",
    "niivue-t1-t2",
    "tcia-upenn-gbm",
)

NIIVUE_BASE_URL = "https://niivue.github.io/niivue-demo-images"
TCIA_NBIA_BASE_URL = "https://services.cancerimagingarchive.net/nbia-api/services/v1"
TCIA_DEFAULT_PATIENT = "UPENN-GBM-00042"

_REPO_FIXTURES_MRI_CACHE = (
    Path(__file__).resolve().parents[2] / "fixtures" / "mri_cache"
)
DEFAULT_CACHE_DIR = _REPO_FIXTURES_MRI_CACHE

RADIOLOGY_GLOSSARY: dict[str, str] = {
    "FLAIR hyperintensity": (
        "Bright signal on Fluid-Attenuated Inversion Recovery (FLAIR) MRI, where "
        "normal cerebrospinal fluid is darkened so tissue fluid changes, swelling, "
        "or gliosis stand out."
    ),
    "vasogenic edema": (
        "Fluid accumulation in the spaces between brain cells caused by a leaky "
        "blood-brain barrier around a lesion, often seen as bright FLAIR signal."
    ),
    "midline shift": (
        "Lateral displacement of central brain structures across the left-right "
        "symmetry plane due to asymmetric volume or pressure."
    ),
    "mass effect": (
        "Physical pushing or compression of nearby brain tissue and fluid spaces "
        "by a space-occupying lesion or surrounding swelling."
    ),
    "ring enhancement": (
        "A bright circular rim around a darker core after intravenous gadolinium "
        "contrast, reflecting blood-brain barrier disruption at the margin."
    ),
    "pseudoprogression": (
        "Temporary treatment-related increase in contrast enhancement or FLAIR "
        "signal (for example after radiation and temozolomide) that mimics growth "
        "without true tumor progression."
    ),
    "SMART syndrome": (
        "Stroke-Like Migraine Attacks after Radiation Therapy: a rare delayed "
        "post-radiation syndrome featuring migraine-like headaches and transient "
        "focal cortical MRI signal/enhancement changes."
    ),
}

_GLOSSARY_ALIASES: dict[str, tuple[str, ...]] = {
    "FLAIR hyperintensity": ("flair hyperintensity", "flair"),
    "vasogenic edema": ("vasogenic edema", "perilesional edema", "edema"),
    "midline shift": ("midline shift", "midline"),
    "mass effect": ("mass effect",),
    "ring enhancement": ("ring enhancement", "ring-enhancing", "contrast enhancement"),
    "pseudoprogression": ("pseudoprogression", "pseudo-progression"),
    "SMART syndrome": ("smart syndrome",),
}

_NIFTI_DTYPE_MAP: dict[int, str] = {
    2: "u1",
    4: "i2",
    8: "i4",
    16: "f4",
    64: "f8",
    256: "i1",
    512: "u2",
    768: "u4",
    1024: "i8",
    1280: "u8",
}

_DICOM_LONG_VRS: frozenset[str] = frozenset(
    {"OB", "OD", "OF", "OL", "OV", "OW", "SQ", "UC", "UN", "UR", "UT"}
)
_UNCOMPRESSED_TRANSFER_SYNTAXES: dict[str, tuple[bool, str]] = {
    "1.2.840.10008.1.2": (False, "<"),      # Implicit VR Little Endian
    "1.2.840.10008.1.2.1": (True, "<"),     # Explicit VR Little Endian
    "1.2.840.10008.1.2.2": (True, ">"),     # Explicit VR Big Endian
}

_NON_DICOM_NAMES: frozenset[str] = frozenset({"license", "readme", "readme.md", "readme.txt"})
_NON_DICOM_SUFFIXES: frozenset[str] = frozenset({".md", ".txt", ".json", ".csv", ".xml", ".zip"})

_DICOM_TEXT_VRS: frozenset[str] = frozenset(
    {"AE", "AS", "CS", "DA", "DS", "DT", "IS", "LO", "LT", "PN", "SH", "ST", "TM", "UC", "UI", "UR", "UT"}
)


@dataclass
class MriVolume:
    """Loaded 3D MRI volume with voxel spacing and format provenance."""

    data: np.ndarray
    voxel_spacing_mm: tuple[float, float, float]
    format_name: str
    reader_backend: str
    modality: str = "MR"
    metadata: dict[str, Any] | None = None


def _finite_float(val: float, digits: int = 4) -> float:
    f = float(val)
    if not math.isfinite(f):
        return 0.0
    return round(f, digits)


def _resolve_cache_dir(cache_dir: Path | None) -> Path:
    if cache_dir is not None:
        return Path(cache_dir).expanduser()
    try:
        DEFAULT_CACHE_DIR.mkdir(parents=True, exist_ok=True)
        return DEFAULT_CACHE_DIR
    except OSError:
        fallback = Path.home() / ".cache" / "neuro_suite" / "mri_cache"
        fallback.mkdir(parents=True, exist_ok=True)
        return fallback


def _is_nifti_path(path: Path) -> bool:
    low = path.name.lower()
    return low.endswith(".nii") or low.endswith(".nii.gz") or low.endswith(".hdr")


def _has_dicom_magic(path: Path) -> bool:
    try:
        with path.open("rb") as fh:
            head = fh.read(132)
        return len(head) >= 132 and head[128:132] == b"DICM"
    except OSError:
        return False


def _load_nifti_nibabel(path: Path) -> MriVolume:
    import nibabel as nib  # type: ignore[import-not-found]

    try:
        img = nib.load(str(path))
        arr = np.asarray(img.get_fdata(dtype=np.float32), dtype=np.float32)
        if arr.ndim >= 4:
            arr = arr[(slice(None), slice(None), slice(None)) + (0,) * (arr.ndim - 3)]
        if arr.ndim != 3:
            raise RuntimeError(f"Expected 3D NIfTI volume, got shape {arr.shape} in {path}")
        zooms = tuple(float(z) for z in img.header.get_zooms()[:3])
        vx, vy, vz = (
            abs(z) if math.isfinite(z) and z != 0.0 else 1.0 for z in zooms
        )
        arr = np.nan_to_num(arr, nan=0.0, posinf=0.0, neginf=0.0).astype(np.float32, copy=False)
        return MriVolume(
            data=arr,
            voxel_spacing_mm=(vx, vy, vz),
            format_name="NIfTI-1",
            reader_backend="nibabel",
            modality="MR",
            metadata={"shape": list(arr.shape)},
        )
    except Exception as exc:
        raise RuntimeError(f"Failed to read NIfTI file {path}: {exc}") from exc


def _load_nifti_pure(path: Path) -> MriVolume:
    try:
        raw = path.read_bytes()
    except OSError as exc:
        raise RuntimeError(f"Cannot read NIfTI file {path}: {exc}") from exc

    is_gz = raw[:2] == b"\x1f\x8b" or path.name.lower().endswith(".gz")
    if is_gz:
        try:
            buf = gzip.decompress(raw)
        except (gzip.BadGzipFile, EOFError, zlib.error, OSError) as exc:
            raise RuntimeError(f"Corrupt or unreadable NIfTI gzip stream in {path}: {exc}") from exc
    else:
        buf = raw

    if len(buf) < 348:
        raise RuntimeError(
            f"Invalid NIfTI-1 file {path}: buffer shorter than 348-byte header ({len(buf)} bytes)."
        )

    hdr_le = struct.unpack("<i", buf[:4])[0]
    hdr_be = struct.unpack(">i", buf[:4])[0]
    if hdr_le == 348:
        end = "<"
    elif hdr_be == 348:
        end = ">"
    else:
        raise RuntimeError(
            f"Invalid NIfTI-1 header in {path}: sizeof_hdr is neither 348 LE nor 348 BE."
        )

    magic = buf[344:348]
    if magic == b"n+1\x00":
        voxel_buf = buf
        vox_offset_raw = struct.unpack(f"{end}f", buf[108:112])[0]
        vox_offset = max(348, int(round(vox_offset_raw))) if math.isfinite(vox_offset_raw) else 352
    elif magic == b"ni1\x00":
        stem = str(path)
        if stem.lower().endswith(".hdr.gz"):
            img_base = Path(stem[:-7])
        elif stem.lower().endswith(".hdr"):
            img_base = Path(stem[:-4])
        else:
            img_base = path.with_suffix("")
        img_path = Path(str(img_base) + ".img")
        img_gz_path = Path(str(img_base) + ".img.gz")
        if img_path.is_file():
            voxel_buf = img_path.read_bytes()
        elif img_gz_path.is_file():
            try:
                voxel_buf = gzip.decompress(img_gz_path.read_bytes())
            except (gzip.BadGzipFile, EOFError, zlib.error, OSError) as exc:
                raise RuntimeError(f"Corrupt NIfTI .img.gz sidecar {img_gz_path}: {exc}") from exc
        else:
            raise RuntimeError(f"NIfTI ni1 header {path} is missing sidecar .img file.")
        vox_offset = 0
    else:
        raise RuntimeError(
            f"Unsupported NIfTI magic {magic!r} in {path}; expected NIfTI-1 ('n+1' or 'ni1')."
        )

    dim = struct.unpack(f"{end}8h", buf[40:56])
    ndim = int(dim[0])
    if ndim < 3 or ndim > 7:
        raise RuntimeError(f"Unsupported NIfTI dimensionality dim[0]={ndim} in {path}.")
    shape = tuple(int(dim[i]) for i in range(1, ndim + 1))
    if any(d <= 0 for d in shape):
        raise RuntimeError(f"Invalid NIfTI volume dimensions {shape} in {path}.")

    datatype, _bitpix = struct.unpack(f"{end}2h", buf[70:74])
    dt_code = _NIFTI_DTYPE_MAP.get(int(datatype))
    if dt_code is None:
        raise RuntimeError(f"Unsupported NIfTI datatype code {datatype} in {path}.")

    pixdim = struct.unpack(f"{end}8f", buf[76:108])
    xyzt_units = buf[123] & 0x07
    if xyzt_units == 1:
        unit_scale = 1000.0
    elif xyzt_units == 3:
        unit_scale = 0.001
    else:
        unit_scale = 1.0

    vx, vy, vz = (
        (abs(float(pixdim[i])) * unit_scale) if (math.isfinite(pixdim[i]) and pixdim[i] != 0.0) else 1.0
        for i in (1, 2, 3)
    )

    scl_slope, scl_inter = struct.unpack(f"{end}2f", buf[112:120])
    if not math.isfinite(scl_slope) or scl_slope == 0.0:
        scl_slope = 1.0
        scl_inter = 0.0
    elif not math.isfinite(scl_inter):
        scl_inter = 0.0

    np_dtype = np.dtype(end + dt_code)
    nvox = math.prod(shape)
    needed_bytes = nvox * np_dtype.itemsize
    if len(voxel_buf) < vox_offset + needed_bytes:
        raise RuntimeError(
            f"Truncated NIfTI voxel data in {path}: need {vox_offset + needed_bytes} bytes, "
            f"got {len(voxel_buf)}."
        )

    arr = np.frombuffer(
        voxel_buf,
        dtype=np_dtype,
        count=nvox,
        offset=vox_offset,
    ).reshape(shape, order="F")

    if arr.ndim >= 4:
        arr = arr[(slice(None), slice(None), slice(None)) + (0,) * (arr.ndim - 3)]

    vol = arr.astype(np.float32)
    if scl_slope != 1.0 or scl_inter != 0.0:
        vol = vol * np.float32(scl_slope) + np.float32(scl_inter)
    vol = np.nan_to_num(vol, nan=0.0, posinf=0.0, neginf=0.0).astype(np.float32, copy=False)

    return MriVolume(
        data=vol,
        voxel_spacing_mm=(float(vx), float(vy), float(vz)),
        format_name="NIfTI-1",
        reader_backend="pure_python",
        modality="MR",
        metadata={
            "shape": list(vol.shape),
            "datatype": int(datatype),
            "scl_slope": float(scl_slope),
            "scl_inter": float(scl_inter),
        },
    )


def load_nifti(path: Path) -> MriVolume:
    """Load a 3D/4D NIfTI-1 (.nii/.nii.gz) volume via nibabel or pure-Python reader."""
    if not path.exists():
        raise FileNotFoundError(f"MRI file not found: {path}")
    if not path.is_file():
        raise RuntimeError(f"Expected NIfTI file, got non-file path: {path}")
    if importlib.util.find_spec("nibabel") is not None:
        return _load_nifti_nibabel(path)
    return _load_nifti_pure(path)


def _skip_dicom_sequence(
    raw: bytes,
    pos: int,
    end: int,
    explicit: bool,
    endian: str,
) -> int:
    """Skip an undefined-length DICOM SQ (until FFFE,E0DD) without storing nested tags."""
    while pos + 8 <= end:
        grp, elem = struct.unpack(f"{endian}HH", raw[pos : pos + 4])
        pos += 4
        if (grp, elem) == (0xFFFE, 0xE0DD):
            _ = struct.unpack(f"{endian}I", raw[pos : pos + 4])[0]
            return pos + 4
        if (grp, elem) != (0xFFFE, 0xE000):
            raise RuntimeError(
                f"Malformed DICOM sequence delimiter ({grp:04X},{elem:04X}) at offset {pos - 4}."
            )
        item_len = struct.unpack(f"{endian}I", raw[pos : pos + 4])[0]
        pos += 4
        if item_len != 0xFFFFFFFF:
            if pos + item_len > end:
                raise RuntimeError("Truncated fixed-length DICOM sequence item.")
            pos += item_len
        else:
            pos = _skip_dicom_undefined_item(raw, pos, end, explicit, endian)
    raise RuntimeError("Unterminated undefined-length DICOM sequence.")


def _skip_dicom_undefined_item(
    raw: bytes,
    pos: int,
    end: int,
    explicit: bool,
    endian: str,
) -> int:
    """Skip elements inside an undefined-length DICOM item until (FFFE,E00D)."""
    while pos + 8 <= end:
        grp, elem = struct.unpack(f"{endian}HH", raw[pos : pos + 4])
        if (grp, elem) == (0xFFFE, 0xE00D):
            return pos + 8
        if (grp, elem) == (0xFFFE, 0xE0DD):
            return pos
        if explicit:
            vr = raw[pos + 4 : pos + 6].decode("ascii", errors="replace")
            if vr in _DICOM_LONG_VRS:
                if pos + 12 > end:
                    raise RuntimeError("Truncated DICOM explicit long-VR element in sequence.")
                length = struct.unpack(f"{endian}I", raw[pos + 8 : pos + 12])[0]
                val_pos = pos + 12
            else:
                length = struct.unpack(f"{endian}H", raw[pos + 6 : pos + 8])[0]
                val_pos = pos + 8
        else:
            length = struct.unpack(f"{endian}I", raw[pos + 4 : pos + 8])[0]
            val_pos = pos + 8
        if length == 0xFFFFFFFF:
            pos = _skip_dicom_sequence(raw, val_pos, end, explicit, endian)
        else:
            if val_pos + length > end:
                raise RuntimeError("Truncated DICOM element inside undefined-length item.")
            pos = val_pos + length
    raise RuntimeError("Unterminated undefined-length DICOM item.")


def _decode_dicom_str(raw_val: bytes) -> str:
    return raw_val.decode("latin-1", errors="replace").replace("\x00", "").strip()


def _decode_dicom_uint16(raw_val: bytes, endian: str) -> int | None:
    if len(raw_val) == 2:
        return int(struct.unpack(f"{endian}H", raw_val)[0])
    txt = _decode_dicom_str(raw_val)
    if txt:
        try:
            return int(float(txt))
        except ValueError:
            return None
    return None


def _decode_dicom_int(raw_val: bytes, endian: str) -> int | None:
    txt = _decode_dicom_str(raw_val)
    if txt:
        try:
            return int(float(txt))
        except ValueError:
            pass
    if len(raw_val) == 2:
        return int(struct.unpack(f"{endian}h", raw_val)[0])
    if len(raw_val) == 4:
        return int(struct.unpack(f"{endian}i", raw_val)[0])
    return None


def _decode_dicom_float_list(raw_val: bytes, endian: str, vr: str | None = None) -> list[float]:
    if vr == "FL" and len(raw_val) % 4 == 0 and len(raw_val) > 0:
        cnt = len(raw_val) // 4
        return [float(x) for x in struct.unpack(f"{endian}{cnt}f", raw_val)]
    if vr == "FD" and len(raw_val) % 8 == 0 and len(raw_val) > 0:
        cnt = len(raw_val) // 8
        return [float(x) for x in struct.unpack(f"{endian}{cnt}d", raw_val)]
    txt = _decode_dicom_str(raw_val)
    if not txt:
        return []
    out: list[float] = []
    for part in txt.split("\\"):
        part = part.strip()
        if not part:
            continue
        try:
            val = float(part)
        except ValueError:
            return []
        if math.isfinite(val):
            out.append(val)
    return out


_WANTED_DICOM_TAGS: frozenset[tuple[int, int]] = frozenset(
    {
        (0x0008, 0x0060),  # Modality
        (0x0008, 0x103E),  # SeriesDescription
        (0x0018, 0x0050),  # SliceThickness
        (0x0018, 0x0088),  # SpacingBetweenSlices
        (0x0020, 0x0013),  # InstanceNumber
        (0x0020, 0x0032),  # ImagePositionPatient
        (0x0020, 0x0037),  # ImageOrientationPatient
        (0x0020, 0x1041),  # SliceLocation
        (0x0028, 0x0002),  # SamplesPerPixel
        (0x0028, 0x0008),  # NumberOfFrames
        (0x0028, 0x0010),  # Rows
        (0x0028, 0x0011),  # Columns
        (0x0028, 0x0030),  # PixelSpacing
        (0x0028, 0x0100),  # BitsAllocated
        (0x0028, 0x0103),  # PixelRepresentation
        (0x0028, 0x1052),  # RescaleIntercept
        (0x0028, 0x1053),  # RescaleSlope
        (0x7FE0, 0x0010),  # PixelData
    }
)


def _parse_single_dicom_pure(path: Path) -> dict[str, Any]:
    try:
        raw = path.read_bytes()
    except OSError as exc:
        raise RuntimeError(f"Cannot read DICOM file {path}: {exc}") from exc

    if len(raw) < 132 or raw[128:132] != b"DICM":
        raise RuntimeError(f"Invalid DICOM file {path}: missing 128-byte preamble + DICM magic.")

    end = len(raw)
    pos = 132
    ts_uid = ""

    # Group 0002 File Meta Information is always Explicit VR Little Endian
    while pos + 8 <= end:
        grp, elem = struct.unpack("<HH", raw[pos : pos + 4])
        if grp != 0x0002:
            break
        vr = raw[pos + 4 : pos + 6].decode("ascii", errors="replace")
        if vr in _DICOM_LONG_VRS:
            if pos + 12 > end:
                raise RuntimeError(f"Truncated DICOM meta header in {path}.")
            length = struct.unpack("<I", raw[pos + 8 : pos + 12])[0]
            val_pos = pos + 12
        else:
            length = struct.unpack("<H", raw[pos + 6 : pos + 8])[0]
            val_pos = pos + 8
        if val_pos + length > end:
            raise RuntimeError(f"Truncated DICOM meta element in {path}.")
        if (grp, elem) == (0x0002, 0x0010):
            ts_uid = _decode_dicom_str(raw[val_pos : val_pos + length])
        pos = val_pos + length

    if ts_uid not in _UNCOMPRESSED_TRANSFER_SYNTAXES:
        raise RuntimeError(
            f"Unsupported or compressed DICOM TransferSyntaxUID {ts_uid!r} in {path}; "
            "only uncompressed Little/Big Endian DICOM or pydicom with codecs is supported."
        )
    explicit, endian = _UNCOMPRESSED_TRANSFER_SYNTAXES[ts_uid]

    tags: dict[tuple[int, int], tuple[str | None, bytes]] = {}
    while pos + 8 <= end:
        grp, elem = struct.unpack(f"{endian}HH", raw[pos : pos + 4])
        if (grp, elem) in ((0xFFFE, 0xE000), (0xFFFE, 0xE00D), (0xFFFE, 0xE0DD)):
            _ = struct.unpack(f"{endian}I", raw[pos + 4 : pos + 8])[0]
            pos += 8
            continue
        if explicit:
            elem_vr: str | None = raw[pos + 4 : pos + 6].decode("ascii", errors="replace")
            if elem_vr in _DICOM_LONG_VRS:
                if pos + 12 > end:
                    raise RuntimeError(f"Truncated DICOM element ({grp:04X},{elem:04X}) in {path}.")
                length = struct.unpack(f"{endian}I", raw[pos + 8 : pos + 12])[0]
                val_pos = pos + 12
            else:
                length = struct.unpack(f"{endian}H", raw[pos + 6 : pos + 8])[0]
                val_pos = pos + 8
        else:
            elem_vr = None
            length = struct.unpack(f"{endian}I", raw[pos + 4 : pos + 8])[0]
            val_pos = pos + 8

        if length == 0xFFFFFFFF:
            if (grp, elem) == (0x7FE0, 0x0010):
                raise RuntimeError(
                    f"Compressed/encapsulated PixelData in {path} is not supported without pydicom codecs."
                )
            pos = _skip_dicom_sequence(raw, val_pos, end, explicit, endian)
            continue

        if val_pos + length > end:
            raise RuntimeError(
                f"Truncated DICOM element ({grp:04X},{elem:04X}) in {path}: "
                f"expected {length} bytes at {val_pos}, file size {end}."
            )
        if explicit and elem_vr == "SQ":
            pos = val_pos + length
            continue

        if (grp, elem) in _WANTED_DICOM_TAGS:
            tags[(grp, elem)] = (elem_vr, raw[val_pos : val_pos + length])
        pos = val_pos + length

    def _get(tag: tuple[int, int]) -> tuple[str | None, bytes] | None:
        return tags.get(tag)

    rows_raw = _get((0x0028, 0x0010))
    cols_raw = _get((0x0028, 0x0011))
    bits_raw = _get((0x0028, 0x0100))
    pix_raw = _get((0x7FE0, 0x0010))
    if not rows_raw or not cols_raw or not bits_raw or not pix_raw:
        raise RuntimeError(f"DICOM file {path} is missing required image pixel tags.")

    rows = _decode_dicom_uint16(rows_raw[1], endian)
    cols = _decode_dicom_uint16(cols_raw[1], endian)
    bits_alloc = _decode_dicom_uint16(bits_raw[1], endian)
    spp_raw = _get((0x0028, 0x0002))
    samples_per_pixel = _decode_dicom_uint16(spp_raw[1], endian) if spp_raw else 1
    rep_raw = _get((0x0028, 0x0103))
    pix_rep = _decode_dicom_uint16(rep_raw[1], endian) if rep_raw else 0
    nf_raw = _get((0x0028, 0x0008))
    if nf_raw is not None:
        n_frames = _decode_dicom_int(nf_raw[1], endian)
        if n_frames is None or n_frames < 1:
            raise RuntimeError(f"Invalid DICOM NumberOfFrames={n_frames} in {path}.")
    else:
        n_frames = 1

    if not rows or not cols or rows <= 0 or cols <= 0:
        raise RuntimeError(f"Invalid DICOM dimensions Rows={rows}, Columns={cols} in {path}.")
    if samples_per_pixel != 1:
        raise RuntimeError(
            f"Unsupported DICOM SamplesPerPixel={samples_per_pixel} in {path}; expected 1 (grayscale MR)."
        )
    if bits_alloc not in (8, 16):
        raise RuntimeError(f"Unsupported DICOM BitsAllocated={bits_alloc} in {path}; expected 8 or 16.")
    if n_frames < 1:
        raise RuntimeError(f"Invalid DICOM NumberOfFrames={n_frames} in {path}.")

    dtype_map = {
        (8, 0): "u1",
        (8, 1): "i1",
        (16, 0): "u2",
        (16, 1): "i2",
    }
    dt_code = dtype_map.get((bits_alloc, 1 if pix_rep == 1 else 0), "u2")
    np_dtype = np.dtype(endian + dt_code)
    frame_pixels = rows * cols
    total_pixels = frame_pixels * n_frames
    needed = total_pixels * np_dtype.itemsize
    pixel_bytes = pix_raw[1]
    if len(pixel_bytes) < needed:
        raise RuntimeError(
            f"Truncated DICOM PixelData in {path}: expected >= {needed} bytes, got {len(pixel_bytes)}."
        )

    arr = np.frombuffer(pixel_bytes, dtype=np_dtype, count=total_pixels)
    slope_raw = _get((0x0028, 0x1053))
    inter_raw = _get((0x0028, 0x1052))
    slope = (_decode_dicom_float_list(slope_raw[1], endian, slope_raw[0]) or [1.0])[0] if slope_raw else 1.0
    inter = (_decode_dicom_float_list(inter_raw[1], endian, inter_raw[0]) or [0.0])[0] if inter_raw else 0.0
    if not math.isfinite(slope) or slope == 0.0:
        slope = 1.0
    if not math.isfinite(inter):
        inter = 0.0

    frames: list[np.ndarray] = []
    for idx in range(n_frames):
        sl = arr[idx * frame_pixels : (idx + 1) * frame_pixels].reshape((rows, cols))
        # Transpose (Rows, Columns) -> (Columns, Rows) for (X, Y) alignment
        sl_xy = sl.T.astype(np.float32) * np.float32(slope) + np.float32(inter)
        frames.append(np.nan_to_num(sl_xy, nan=0.0, posinf=0.0, neginf=0.0))

    ps_raw = _get((0x0028, 0x0030))
    ps_vals = _decode_dicom_float_list(ps_raw[1], endian, ps_raw[0]) if ps_raw else []
    dy = abs(ps_vals[0]) if len(ps_vals) >= 1 and ps_vals[0] > 0 else 1.0
    dx = abs(ps_vals[1]) if len(ps_vals) >= 2 and ps_vals[1] > 0 else dy

    ipp_raw = _get((0x0020, 0x0032))
    ipp = _decode_dicom_float_list(ipp_raw[1], endian, ipp_raw[0]) if ipp_raw else []
    iop_raw = _get((0x0020, 0x0037))
    iop = _decode_dicom_float_list(iop_raw[1], endian, iop_raw[0]) if iop_raw else []
    sl_loc_raw = _get((0x0020, 0x1041))
    sl_loc_vals = _decode_dicom_float_list(sl_loc_raw[1], endian, sl_loc_raw[0]) if sl_loc_raw else []
    inst_raw = _get((0x0020, 0x0013))
    inst_num = _decode_dicom_int(inst_raw[1], endian) if inst_raw else None
    thick_raw = _get((0x0018, 0x0050))
    thick_vals = _decode_dicom_float_list(thick_raw[1], endian, thick_raw[0]) if thick_raw else []
    sbs_raw = _get((0x0018, 0x0088))
    sbs_vals = _decode_dicom_float_list(sbs_raw[1], endian, sbs_raw[0]) if sbs_raw else []
    mod_raw = _get((0x0008, 0x0060))
    modality = _decode_dicom_str(mod_raw[1]) if mod_raw else "MR"
    desc_raw = _get((0x0008, 0x103E))
    series_desc = _decode_dicom_str(desc_raw[1]) if desc_raw else ""

    return {
        "path": str(path),
        "frames": frames,
        "dx": float(dx),
        "dy": float(dy),
        "ipp": ipp if len(ipp) == 3 else None,
        "iop": iop if len(iop) == 6 else None,
        "slice_location": sl_loc_vals[0] if sl_loc_vals else None,
        "instance_number": inst_num,
        "slice_thickness": abs(thick_vals[0]) if thick_vals and thick_vals[0] > 0 else None,
        "spacing_between_slices": abs(sbs_vals[0]) if sbs_vals and sbs_vals[0] > 0 else None,
        "modality": modality or "MR",
        "series_description": series_desc,
    }


def _collect_dicom_files(path: Path) -> list[Path]:
    if path.is_file():
        return [path]
    if not path.is_dir():
        raise FileNotFoundError(f"DICOM path not found: {path}")

    candidates: list[Path] = []
    for item in sorted(path.rglob("*")):
        if not item.is_file():
            continue
        low = item.name.lower()
        if low in _NON_DICOM_NAMES or item.suffix.lower() in _NON_DICOM_SUFFIXES:
            continue
        if item.suffix.lower() == ".dcm" or _has_dicom_magic(item):
            candidates.append(item)
    if not candidates:
        raise RuntimeError(f"No valid DICOM files found in directory: {path}")
    return candidates


def _stack_dicom_records(records: list[dict[str, Any]], backend: str) -> MriVolume:
    if len(records) == 1 and len(records[0]["frames"]) > 1:
        frames = records[0]["frames"]
        ref = records[0]
        vol = np.stack(frames, axis=2).astype(np.float32, copy=False)
        dz = ref["spacing_between_slices"] or ref["slice_thickness"] or 1.0
        return MriVolume(
            data=vol,
            voxel_spacing_mm=(ref["dx"], ref["dy"], float(dz)),
            format_name="DICOM",
            reader_backend=backend,
            modality=ref["modality"],
            metadata={"slices": len(frames), "series_description": ref["series_description"]},
        )

    positions: list[float] | None = None
    if all(r["ipp"] is not None and r["iop"] is not None for r in records):
        iop0 = np.asarray(records[0]["iop"], dtype=np.float64)
        normal = np.cross(iop0[:3], iop0[3:6])
        norm_len = float(np.linalg.norm(normal))
        if norm_len > 1e-6:
            normal = normal / norm_len
            paired = sorted(
                ((float(np.dot(np.asarray(r["ipp"], dtype=np.float64), normal)), idx, r) for idx, r in enumerate(records)),
                key=lambda t: (t[0], t[1]),
            )
            records = [t[2] for t in paired]
            positions = [t[0] for t in paired]

    if positions is None and all(r["ipp"] is not None for r in records):
        paired = sorted(
            ((float(r["ipp"][2]), idx, r) for idx, r in enumerate(records)),
            key=lambda t: (t[0], t[1]),
        )
        records = [t[2] for t in paired]
        positions = [t[0] for t in paired]
    elif positions is None and all(r["slice_location"] is not None for r in records):
        paired = sorted(
            ((float(r["slice_location"]), idx, r) for idx, r in enumerate(records)),
            key=lambda t: (t[0], t[1]),
        )
        records = [t[2] for t in paired]
        positions = [t[0] for t in paired]
    elif positions is None and all(r["instance_number"] is not None for r in records):
        records = sorted(records, key=lambda r: (int(r["instance_number"]), r["path"]))
    elif positions is None:
        records = sorted(records, key=lambda r: r["path"])

    ref_shape = records[0]["frames"][0].shape
    for r in records:
        if r["frames"][0].shape != ref_shape:
            raise RuntimeError(
                f"Inconsistent DICOM slice shapes in series: expected {ref_shape}, got {r['frames'][0].shape} in {r['path']}."
            )

    slices = [r["frames"][0] for r in records]
    vol = np.stack(slices, axis=2).astype(np.float32, copy=False)

    dz_opt: float | None = None
    if positions is not None and len(positions) >= 2:
        diffs = [abs(b - a) for a, b in zip(positions, positions[1:]) if abs(b - a) > 1e-4]
        if diffs:
            dz_opt = float(np.median(np.asarray(diffs, dtype=np.float64)))
    if dz_opt is None:
        dz_opt = records[0]["spacing_between_slices"] or records[0]["slice_thickness"] or 1.0

    return MriVolume(
        data=vol,
        voxel_spacing_mm=(records[0]["dx"], records[0]["dy"], float(dz_opt)),
        format_name="DICOM",
        reader_backend=backend,
        modality=records[0]["modality"],
        metadata={
            "slices": len(slices),
            "series_description": records[0]["series_description"],
        },
    )


def _load_dicom_pydicom(path: Path) -> MriVolume:
    import pydicom  # type: ignore[import-not-found]

    files = _collect_dicom_files(path)
    records: list[dict[str, Any]] = []
    for fpath in files:
        try:
            ds = pydicom.dcmread(str(fpath), force=False)
            ts = str(getattr(getattr(ds, "file_meta", None), "TransferSyntaxUID", ""))
            arr = np.asarray(ds.pixel_array, dtype=np.float32)
        except Exception as exc:
            raise RuntimeError(f"Failed to decode DICOM file {fpath}: {exc}") from exc
        slope = float(getattr(ds, "RescaleSlope", 1.0) or 1.0)
        inter = float(getattr(ds, "RescaleIntercept", 0.0) or 0.0)
        if arr.ndim == 2:
            frames = [np.nan_to_num(arr.T * slope + inter, nan=0.0, posinf=0.0, neginf=0.0)]
        elif arr.ndim == 3:
            frames = [
                np.nan_to_num(arr[i].T * slope + inter, nan=0.0, posinf=0.0, neginf=0.0)
                for i in range(arr.shape[0])
            ]
        else:
            raise RuntimeError(f"Unsupported DICOM pixel_array ndim={arr.ndim} in {fpath}.")
        ps = [float(v) for v in getattr(ds, "PixelSpacing", [1.0, 1.0])]
        dy = abs(ps[0]) if len(ps) >= 1 and ps[0] > 0 else 1.0
        dx = abs(ps[1]) if len(ps) >= 2 and ps[1] > 0 else dy
        ipp = [float(v) for v in getattr(ds, "ImagePositionPatient", [])]
        iop = [float(v) for v in getattr(ds, "ImageOrientationPatient", [])]
        sl_loc = getattr(ds, "SliceLocation", None)
        inst_num = getattr(ds, "InstanceNumber", None)
        thick = getattr(ds, "SliceThickness", None)
        sbs = getattr(ds, "SpacingBetweenSlices", None)
        records.append(
            {
                "path": str(fpath),
                "frames": frames,
                "dx": dx,
                "dy": dy,
                "ipp": ipp if len(ipp) == 3 else None,
                "iop": iop if len(iop) == 6 else None,
                "slice_location": float(sl_loc) if sl_loc is not None else None,
                "instance_number": int(inst_num) if inst_num is not None else None,
                "slice_thickness": abs(float(thick)) if thick is not None and float(thick) > 0 else None,
                "spacing_between_slices": abs(float(sbs)) if sbs is not None and float(sbs) > 0 else None,
                "modality": str(getattr(ds, "Modality", "MR") or "MR"),
                "series_description": str(getattr(ds, "SeriesDescription", "") or ""),
                "transfer_syntax": ts,
            }
        )
    return _stack_dicom_records(records, backend="pydicom")


def load_dicom(path: Path) -> MriVolume:
    """Load a DICOM file or multi-slice DICOM directory via pydicom or pure-Python reader."""
    if not path.exists():
        raise FileNotFoundError(f"DICOM path not found: {path}")
    if importlib.util.find_spec("pydicom") is not None:
        return _load_dicom_pydicom(path)
    files = _collect_dicom_files(path)
    records = [_parse_single_dicom_pure(fpath) for fpath in files]
    return _stack_dicom_records(records, backend="pure_python")


def load_mri_volume(path: Path) -> MriVolume:
    """Auto-detect and load a local 3D NIfTI-1 or DICOM MRI volume (zero network calls)."""
    p = Path(path)
    if not p.exists():
        raise FileNotFoundError(f"MRI path not found: {p}")
    if p.is_dir():
        return load_dicom(p)
    if _is_nifti_path(p):
        return load_nifti(p)
    if p.suffix.lower() == ".dcm" or _has_dicom_magic(p):
        return load_dicom(p)
    # Fallback: check gzipped NIfTI magic before rejecting
    try:
        head = p.read_bytes()[:4]
        if head[:2] == b"\x1f\x8b":
            return load_nifti(p)
    except OSError as exc:
        raise RuntimeError(f"Cannot read MRI file {p}: {exc}") from exc
    raise RuntimeError(
        f"Unrecognized MRI format for {p}; expected .nii, .nii.gz, .dcm, or DICOM directory."
    )


def _write_cache_readme(cache_dir: Path) -> Path:
    readme_path = cache_dir / "README.md"
    lines = [
        "# Open-Access MRI Verification Cache",
        "",
        "## Non-Clinical Framing",
        f"{NON_CLINICAL_DISCLAIMER}",
        "",
        "## Public Open-Access Datasets Supported by `neuro-suite mri-diff --fetch-public`",
        "",
        "1. **`niivue-t1-gd`**",
        "   - Source: NiiVue Demo Images (`https://niivue.github.io/niivue-demo-images/`)",
        "   - Baseline: `register/MNI152_T1_2mm.nii.gz` (MNI152 T1 template, 2mm isotropic)",
        "   - Follow-up: `MR_Gd.nii.gz` (gadolinium-enhanced T1 MRI demonstration volume)",
        "   - License / Attribution: BSD-2-Clause (NiiVue / Chris Rorden) & McConnell Brain Imaging Centre MNI152 template",
        "",
        "2. **`niivue-t1-t2`**",
        "   - Source: NiiVue Demo Images (`https://niivue.github.io/niivue-demo-images/`)",
        "   - Baseline: `chris_t1.nii.gz` (T1-weighted brain MRI)",
        "   - Follow-up: `chris_t2.nii.gz` (T2-weighted brain MRI)",
        "   - License / Attribution: BSD-2-Clause (NiiVue / Chris Rorden open-access structural MRI)",
        "",
        "3. **`tcia-upenn-gbm`**",
        "   - Source: The Cancer Imaging Archive (TCIA) NBIA REST API (`https://services.cancerimagingarchive.net/nbia-api/services/v1/`), Collection `UPENN-GBM`",
        "   - Example Longitudinal Pair: `UPENN-GBM-00042` (`t2_Flair_axial`, two distinct scan dates)",
        "   - License / Attribution: Creative Commons Attribution 4.0 International (CC BY 4.0); Bakas S. et al., TCIA UPENN-GBM Collection",
        "",
        "## Zero-Cloud Guarantee",
        "Once downloaded into this cache directory (or when local `--baseline` and `--followup` paths are provided directly), all 3D MRI reading, resampling, z-score diff computation, PNG rendering, and plain-English report translation execute 100% locally with zero network calls.",
        "",
    ]
    text = assert_no_em_dashes("\n".join(lines), context="mri_cache README")
    cache_dir.mkdir(parents=True, exist_ok=True)
    readme_path.write_text(text, encoding="utf-8")
    return readme_path


def _extract_zip_safely(zip_bytes: bytes, dest_dir: Path) -> list[Path]:
    dest_dir.mkdir(parents=True, exist_ok=True)
    dest_resolved = dest_dir.resolve()
    extracted: list[Path] = []
    try:
        with zipfile.ZipFile(io.BytesIO(zip_bytes)) as zf:
            for member in zf.infolist():
                if member.is_dir():
                    continue
                target = (dest_dir / member.filename).resolve()
                if dest_resolved not in target.parents and target != dest_resolved:
                    raise RuntimeError(f"Unsafe archive member path blocked: {member.filename}")
                target.parent.mkdir(parents=True, exist_ok=True)
                with zf.open(member, "r") as src, target.open("wb") as dst:
                    dst.write(src.read())
                extracted.append(target)
    except zipfile.BadZipFile as exc:
        raise RuntimeError(f"Corrupt ZIP archive from TCIA NBIA API: {exc}") from exc
    return extracted


def _dir_has_dicom(dir_path: Path) -> bool:
    if not dir_path.is_dir():
        return False
    for p in dir_path.rglob("*"):
        if p.is_file() and (p.suffix.lower() == ".dcm" or _has_dicom_magic(p)):
            return True
    return False


def fetch_public_dataset(
    dataset_id: str,
    *,
    cache_dir: Path | None = None,
    http_client: Any | None = None,
) -> tuple[Path, Path, dict[str, Any]]:
    """Download/cache a real public open-access MRI dataset and return (baseline, followup, info)."""
    ds = validate_nonempty_str(dataset_id, name="fetch-public").lower()
    if ds not in PUBLIC_DATASETS:
        raise ValidationError(
            f"Unknown --fetch-public dataset {dataset_id!r}. Valid choices: {', '.join(PUBLIC_DATASETS)}."
        )

    root = _resolve_cache_dir(cache_dir)
    _write_cache_readme(root)

    if http_client is None:
        from neuro_suite.core.http import HttpClient

        client = HttpClient(timeout=45.0, max_retries=2)
    else:
        client = http_client

    if ds == "niivue-t1-gd":
        ds_dir = root / "niivue_t1_gd"
        base_path = ds_dir / "MNI152_T1_2mm.nii.gz"
        fu_path = ds_dir / "MR_Gd.nii.gz"
        base_url = f"{NIIVUE_BASE_URL}/register/MNI152_T1_2mm.nii.gz"
        fu_url = f"{NIIVUE_BASE_URL}/MR_Gd.nii.gz"
        fetched = False
        if not (base_path.is_file() and base_path.stat().st_size > 1000):
            client.download_file(base_url, base_path, timeout=60.0)
            fetched = True
        if not (fu_path.is_file() and fu_path.stat().st_size > 1000):
            client.download_file(fu_url, fu_path, timeout=60.0)
            fetched = True
        return base_path, fu_path, {
            "dataset_id": ds,
            "cache_dir": str(root),
            "cache_hit": not fetched,
            "urls": [base_url, fu_url],
            "license": "BSD-2-Clause (NiiVue / MNI152)",
        }

    if ds == "niivue-t1-t2":
        ds_dir = root / "niivue_t1_t2"
        base_path = ds_dir / "chris_t1.nii.gz"
        fu_path = ds_dir / "chris_t2.nii.gz"
        base_url = f"{NIIVUE_BASE_URL}/chris_t1.nii.gz"
        fu_url = f"{NIIVUE_BASE_URL}/chris_t2.nii.gz"
        fetched = False
        if not (base_path.is_file() and base_path.stat().st_size > 1000):
            client.download_file(base_url, base_path, timeout=60.0)
            fetched = True
        if not (fu_path.is_file() and fu_path.stat().st_size > 1000):
            client.download_file(fu_url, fu_path, timeout=60.0)
            fetched = True
        return base_path, fu_path, {
            "dataset_id": ds,
            "cache_dir": str(root),
            "cache_hit": not fetched,
            "urls": [base_url, fu_url],
            "license": "BSD-2-Clause (NiiVue / Chris Rorden)",
        }

    # tcia-upenn-gbm
    ds_dir = root / "tcia_upenn_gbm"
    base_dir = ds_dir / "baseline"
    fu_dir = ds_dir / "followup"
    if _dir_has_dicom(base_dir) and _dir_has_dicom(fu_dir):
        return base_dir, fu_dir, {
            "dataset_id": ds,
            "cache_dir": str(root),
            "cache_hit": True,
            "patient_id": TCIA_DEFAULT_PATIENT,
            "urls": [TCIA_NBIA_BASE_URL],
            "license": "CC BY 4.0 (TCIA UPENN-GBM)",
        }

    study_url = f"{TCIA_NBIA_BASE_URL}/getPatientStudy?Collection=UPENN-GBM"
    _studies = client.fetch_json(study_url, timeout=45.0)
    series_url = (
        f"{TCIA_NBIA_BASE_URL}/getSeries?Collection=UPENN-GBM&PatientID={TCIA_DEFAULT_PATIENT}"
    )
    series_list = client.fetch_json(series_url, timeout=45.0)
    if not isinstance(series_list, list) or len(series_list) < 2:
        fallback_url = f"{TCIA_NBIA_BASE_URL}/getSeries?Collection=UPENN-GBM&Modality=MR"
        series_list = client.fetch_json(fallback_url, timeout=45.0)
    if not isinstance(series_list, list):
        raise RuntimeError("Unexpected response from TCIA NBIA getSeries endpoint.")

    # Prefer longitudinal FLAIR axial series for a single patient across 2 distinct dates
    by_patient: dict[str, list[dict[str, Any]]] = {}
    for s in series_list:
        if not isinstance(s, dict):
            continue
        pid = str(s.get("PatientID") or "")
        s_uid = str(s.get("SeriesInstanceUID") or "")
        s_date = str(s.get("SeriesDate") or "")
        raw_cnt = s.get("ImageCount")
        try:
            img_cnt = int(raw_cnt) if raw_cnt is not None else 0
        except (TypeError, ValueError):
            img_cnt = 0
        if not pid or not s_uid or not s_date or img_cnt < 10 or img_cnt > 120:
            continue
        by_patient.setdefault(pid, []).append(s)

    chosen_pair: tuple[dict[str, Any], dict[str, Any]] | None = None
    patient_order = [TCIA_DEFAULT_PATIENT] + sorted(k for k in by_patient if k != TCIA_DEFAULT_PATIENT)
    for pid in patient_order:
        items = by_patient.get(pid, [])
        if len(items) < 2:
            continue
        flair_items = [
            it for it in items if "flair" in str(it.get("SeriesDescription") or "").lower()
        ]
        pool = flair_items if len({it.get("SeriesDate") for it in flair_items}) >= 2 else items
        pool_sorted = sorted(pool, key=lambda it: (str(it.get("SeriesDate")), str(it.get("SeriesInstanceUID"))))
        earliest = pool_sorted[0]
        later = [it for it in pool_sorted if str(it.get("SeriesDate")) != str(earliest.get("SeriesDate"))]
        if later:
            chosen_pair = (earliest, later[-1])
            break

    if chosen_pair is None:
        raise RuntimeError("Could not locate a longitudinal 2-timepoint MR series in TCIA UPENN-GBM.")

    base_meta, fu_meta = chosen_pair
    base_uid = str(base_meta["SeriesInstanceUID"])
    fu_uid = str(fu_meta["SeriesInstanceUID"])
    base_img_url = f"{TCIA_NBIA_BASE_URL}/getImage?SeriesInstanceUID={base_uid}"
    fu_img_url = f"{TCIA_NBIA_BASE_URL}/getImage?SeriesInstanceUID={fu_uid}"

    base_zip = client.fetch_bytes(base_img_url, timeout=60.0)
    fu_zip = client.fetch_bytes(fu_img_url, timeout=60.0)
    _extract_zip_safely(base_zip, base_dir)
    _extract_zip_safely(fu_zip, fu_dir)

    if not _dir_has_dicom(base_dir) or not _dir_has_dicom(fu_dir):
        raise RuntimeError("TCIA NBIA ZIP archives did not yield valid DICOM files.")

    return base_dir, fu_dir, {
        "dataset_id": ds,
        "cache_dir": str(root),
        "cache_hit": False,
        "patient_id": str(base_meta.get("PatientID") or TCIA_DEFAULT_PATIENT),
        "baseline_series_uid": base_uid,
        "baseline_date": str(base_meta.get("SeriesDate") or ""),
        "followup_series_uid": fu_uid,
        "followup_date": str(fu_meta.get("SeriesDate") or ""),
        "urls": [study_url, series_url, base_img_url, fu_img_url],
        "license": "CC BY 4.0 (TCIA UPENN-GBM)",
    }


def _compute_zscore_roi(
    vol: np.ndarray,
    threshold_z: float,
) -> tuple[np.ndarray, np.ndarray, np.ndarray, bool]:
    """Compute brain foreground mask, robust MAD z-score volume, and ROI mask."""
    arr = np.nan_to_num(vol.astype(np.float32, copy=False), nan=0.0, posinf=0.0, neginf=0.0)
    std_all = float(np.std(arr))
    if not math.isfinite(std_all) or std_all <= 1e-6:
        zeros_f = np.zeros_like(arr, dtype=np.float32)
        zeros_b = np.zeros(arr.shape, dtype=bool)
        return zeros_b, zeros_f, zeros_b, True

    vmin = float(np.min(arr))
    p95 = float(np.percentile(arr, 95.0))
    thr_fg = vmin + 0.12 * (p95 - vmin)
    fg = arr > thr_fg
    if int(np.count_nonzero(fg)) == 0:
        fg = arr > vmin
    if int(np.count_nonzero(fg)) == 0:
        zeros_f = np.zeros_like(arr, dtype=np.float32)
        zeros_b = np.zeros(arr.shape, dtype=bool)
        return zeros_b, zeros_f, zeros_b, True

    fg_vals = arr[fg]
    med = float(np.median(fg_vals))
    mad = float(np.median(np.abs(fg_vals - med)))
    sigma = 1.4826 * mad
    loc = med
    if not math.isfinite(sigma) or sigma <= 1e-6:
        loc = float(np.mean(fg_vals))
        sigma = float(np.std(fg_vals))
    if not math.isfinite(sigma) or sigma <= 1e-6:
        zeros_f = np.zeros_like(arr, dtype=np.float32)
        zeros_b = np.zeros(arr.shape, dtype=bool)
        return fg, zeros_f, zeros_b, True

    z_vol = np.zeros_like(arr, dtype=np.float32)
    z_vol[fg] = (arr[fg] - np.float32(loc)) / np.float32(sigma)
    roi = fg & (z_vol >= float(threshold_z))
    return fg, z_vol, roi, False


def _roi_centroid_vox(mask: np.ndarray) -> tuple[float, float, float] | None:
    idx = np.argwhere(mask)
    if idx.shape[0] == 0:
        return None
    mean_xyz = np.mean(idx, axis=0)
    return float(mean_xyz[0]), float(mean_xyz[1]), float(mean_xyz[2])


def _parse_report_text(report_text: str | None) -> tuple[bool, str | None, list[str], dict[str, str]]:
    if report_text is None or not str(report_text).strip():
        return False, None, [], {}
    raw = str(report_text).strip()
    resolved_text = raw
    if len(raw) <= 4096:
        try:
            candidate = Path(raw).expanduser()
            if candidate.is_file():
                resolved_text = candidate.read_text(encoding="utf-8", errors="replace")
        except OSError:
            pass
    cleaned = clean_str(resolved_text)
    low = cleaned.lower()
    detected: list[str] = []
    explanations: dict[str, str] = {}
    for canonical, aliases in _GLOSSARY_ALIASES.items():
        if any(alias in low for alias in aliases):
            detected.append(canonical)
            explanations[canonical] = RADIOLOGY_GLOSSARY[canonical]
    return True, cleaned[:2000], detected, explanations


def _build_plain_english_summary(
    *,
    baseline_ml: float,
    followup_ml: float,
    delta_ml: float,
    delta_pct: float,
    dice: float,
    jaccard: float,
    centroid_shift_mm: float,
    midline_shift_proxy_mm: float,
    threshold_z: float,
    resampled: bool,
    zero_variance: bool,
    detected_terms: list[str],
) -> str:
    if zero_variance:
        base_msg = (
            "One or both MRI volumes have near-zero signal variance, so no focal "
            "hyperintense region was segmented (baseline 0.00 mL, follow-up 0.00 mL)."
        )
    else:
        if delta_ml > 0.05:
            trend = f"increased by {delta_ml:.2f} mL ({delta_pct:+.1f}%)"
        elif delta_ml < -0.05:
            trend = f"decreased by {abs(delta_ml):.2f} mL ({delta_pct:+.1f}%)"
        else:
            trend = f"remained nearly stable ({delta_ml:+.2f} mL, {delta_pct:+.1f}%)"
        base_msg = (
            f"At z-score threshold {threshold_z:.2f}, the segmented bright-signal ROI "
            f"changed from {baseline_ml:.2f} mL at baseline to {followup_ml:.2f} mL at "
            f"follow-up ({trend}). Spatial overlap between scans measured Dice {dice:.3f} "
            f"and Jaccard {jaccard:.3f}, with an ROI centroid shift of "
            f"{centroid_shift_mm:.2f} mm and a lateral midline asymmetry proxy of "
            f"{midline_shift_proxy_mm:.2f} mm."
        )
    extra: list[str] = [base_msg]
    if resampled:
        extra.append(
            "Note: the follow-up volume had a different voxel grid and was resampled "
            "onto the baseline grid without rigid affine registration, so overlap and "
            "shift metrics are approximate grid-level research measurements."
        )
    if detected_terms:
        extra.append(
            "Report-text radiology terms identified and translated in the glossary: "
            + ", ".join(detected_terms)
            + "."
        )
    extra.append(
        "This automated voxel-intensity comparison is strictly for open computational "
        "research and educational reading and is NOT medical advice or a clinical "
        "radiology interpretation."
    )
    return clean_str(" ".join(extra))


def _render_three_plane_png(
    out_png: Path,
    *,
    followup_vol: np.ndarray,
    z_diff_abs: np.ndarray,
    fu_roi: np.ndarray,
    base_ml: float,
    fu_ml: float,
    delta_ml: float,
    dice: float,
    centroid_vox: tuple[float, float, float],
) -> Path:
    out_png.parent.mkdir(parents=True, exist_ok=True)
    nx, ny, nz = followup_vol.shape
    cx = max(0, min(nx - 1, int(round(centroid_vox[0]))))
    cy = max(0, min(ny - 1, int(round(centroid_vox[1]))))
    cz = max(0, min(nz - 1, int(round(centroid_vox[2]))))

    fig = Figure(figsize=(12.0, 4.8), dpi=140, facecolor="#101318")
    FigureCanvasAgg(fig)
    axes = fig.subplots(1, 3)

    vmax_bg = float(np.percentile(followup_vol, 99.0)) if np.any(followup_vol > 0) else 1.0
    if vmax_bg <= 1e-6:
        vmax_bg = 1.0
    vmax_diff = float(np.percentile(z_diff_abs, 99.5)) if np.any(z_diff_abs > 0) else 3.0
    vmax_diff = max(1.0, vmax_diff)

    planes = [
        ("Axial (Z slice)", followup_vol[:, :, cz].T, z_diff_abs[:, :, cz].T, fu_roi[:, :, cz].T),
        ("Coronal (Y slice)", followup_vol[:, cy, :].T, z_diff_abs[:, cy, :].T, fu_roi[:, cy, :].T),
        ("Sagittal (X slice)", followup_vol[cx, :, :].T, z_diff_abs[cx, :, :].T, fu_roi[cx, :, :].T),
    ]

    for ax, (title, bg_sl, diff_sl, roi_sl) in zip(axes, planes):
        ax.set_facecolor("#000000")
        ax.imshow(bg_sl, cmap="gray", origin="lower", vmin=0.0, vmax=vmax_bg, aspect="auto")
        masked_diff = np.ma.masked_where((diff_sl < 0.75) & (~roi_sl), diff_sl)
        ax.imshow(
            masked_diff,
            cmap="inferno",
            origin="lower",
            vmin=0.0,
            vmax=vmax_diff,
            alpha=0.55,
            aspect="auto",
        )
        ax.set_title(title, color="#e8edf5", fontsize=10, fontweight="bold", pad=6)
        ax.set_xticks([])
        ax.set_yticks([])

    fig.suptitle(
        strip_em_dashes(
            f"3D MRI Longitudinal Diff | Base {base_ml:.2f} mL -> Follow-up {fu_ml:.2f} mL "
            f"(Delta {delta_ml:+.2f} mL, Dice {dice:.3f})"
        ),
        color="#f3f6fb",
        fontsize=11.5,
        fontweight="bold",
        y=0.97,
    )
    fig.text(
        0.5,
        0.02,
        "Computational research visualization only - NOT medical advice or clinical diagnosis.",
        ha="center",
        va="bottom",
        color="#fca5a5",
        fontsize=9,
    )
    fig.tight_layout(rect=(0.01, 0.06, 0.99, 0.91))
    fig.savefig(str(out_png), dpi=140, facecolor=fig.get_facecolor())
    return out_png


def compute_mri_diff(
    baseline_path: Path,
    followup_path: Path,
    *,
    threshold_z: float = 2.0,
    report_text: str | None = None,
    out_png: Path | None = None,
    dataset_info: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Run strictly zero-cloud 3D longitudinal MRI diff and plain-English translation."""
    thr_z = validate_positive_float(threshold_z, name="threshold-z", allow_zero=False)
    base_vol = load_mri_volume(Path(baseline_path))
    fu_vol = load_mri_volume(Path(followup_path))

    resampled = False
    warnings: list[str] = []
    fu_arr = fu_vol.data
    if fu_arr.shape != base_vol.data.shape:
        zoom_factors = tuple(
            float(b) / float(f) for b, f in zip(base_vol.data.shape, fu_arr.shape)
        )
        fu_arr = ndimage.zoom(fu_arr, zoom_factors, order=1, mode="nearest").astype(
            np.float32, copy=False
        )
        resampled = True
        warnings.append(
            f"Resampled follow-up volume from {list(fu_vol.data.shape)} to "
            f"{list(base_vol.data.shape)} using linear grid interpolation."
        )

    vx, vy, vz = base_vol.voxel_spacing_mm
    voxel_vol_ml = (vx * vy * vz) / 1000.0

    fg_base, z_base, roi_base, zv_base = _compute_zscore_roi(base_vol.data, thr_z)
    fg_fu, z_fu, roi_fu, zv_fu = _compute_zscore_roi(fu_arr, thr_z)
    zero_variance = bool(zv_base or zv_fu)
    if zero_variance:
        warnings.append("Zero-variance or empty foreground detected; ROI metrics defaulted cleanly to 0.0.")

    if zero_variance:
        roi_base_cnt = 0
        roi_fu_cnt = 0
        overlap_cnt = 0
        union_cnt = 0
        base_ml = 0.0
        fu_ml = 0.0
        delta_ml = 0.0
        delta_pct = 0.0
        dice = 0.0
        jaccard = 0.0
        centroid_shift_mm = 0.0
        midline_shift_proxy_mm = 0.0
    else:
        roi_base_cnt = int(np.count_nonzero(roi_base))
        roi_fu_cnt = int(np.count_nonzero(roi_fu))
        overlap_cnt = int(np.count_nonzero(roi_base & roi_fu))
        union_cnt = int(np.count_nonzero(roi_base | roi_fu))

        base_ml = _finite_float(roi_base_cnt * voxel_vol_ml, 4)
        fu_ml = _finite_float(roi_fu_cnt * voxel_vol_ml, 4)
        delta_ml = _finite_float(fu_ml - base_ml, 4)
        if base_ml > 0.0:
            delta_pct = _finite_float(((fu_ml - base_ml) / base_ml) * 100.0, 2)
        else:
            delta_pct = 0.0 if fu_ml == 0.0 else 100.0

        denom_dice = roi_base_cnt + roi_fu_cnt
        dice = _finite_float((2.0 * overlap_cnt) / denom_dice, 4) if denom_dice > 0 else 0.0
        jaccard = _finite_float(overlap_cnt / union_cnt, 4) if union_cnt > 0 else 0.0

        c_base = _roi_centroid_vox(roi_base)
        c_fu = _roi_centroid_vox(roi_fu)
        if c_base is not None and c_fu is not None:
            dx_mm = (c_fu[0] - c_base[0]) * vx
            dy_mm = (c_fu[1] - c_base[1]) * vy
            dz_mm = (c_fu[2] - c_base[2]) * vz
            centroid_shift_mm = _finite_float(math.sqrt(dx_mm**2 + dy_mm**2 + dz_mm**2), 3)
        else:
            centroid_shift_mm = 0.0

        fg_union = fg_base | fg_fu
        if np.any(fg_union) and c_fu is not None and c_base is not None:
            fg_x_mid = float(np.mean(np.argwhere(fg_union)[:, 0]))
            base_lat = abs(c_base[0] - fg_x_mid) * vx
            fu_lat = abs(c_fu[0] - fg_x_mid) * vx
            midline_shift_proxy_mm = _finite_float(abs(fu_lat - base_lat), 3)
        elif np.any(fg_union) and c_fu is not None:
            fg_x_mid = float(np.mean(np.argwhere(fg_union)[:, 0]))
            midline_shift_proxy_mm = _finite_float(abs(c_fu[0] - fg_x_mid) * vx, 3)
        else:
            midline_shift_proxy_mm = 0.0

    report_provided, report_excerpt, detected_terms, report_explanations = _parse_report_text(
        report_text
    )

    plain_summary = _build_plain_english_summary(
        baseline_ml=base_ml,
        followup_ml=fu_ml,
        delta_ml=delta_ml,
        delta_pct=delta_pct,
        dice=dice,
        jaccard=jaccard,
        centroid_shift_mm=centroid_shift_mm,
        midline_shift_proxy_mm=midline_shift_proxy_mm,
        threshold_z=thr_z,
        resampled=resampled,
        zero_variance=zero_variance,
        detected_terms=detected_terms,
    )

    png_written: str | None = None
    if out_png is not None:
        c_vis = _roi_centroid_vox(roi_fu) or _roi_centroid_vox(roi_base) or (
            base_vol.data.shape[0] / 2.0,
            base_vol.data.shape[1] / 2.0,
            base_vol.data.shape[2] / 2.0,
        )
        z_diff_abs = np.abs(z_fu - z_base)
        _render_three_plane_png(
            Path(out_png),
            followup_vol=fu_arr,
            z_diff_abs=z_diff_abs,
            fu_roi=roi_fu,
            base_ml=base_ml,
            fu_ml=fu_ml,
            delta_ml=delta_ml,
            dice=dice,
            centroid_vox=c_vis,
        )
        png_written = str(out_png)

    payload: dict[str, Any] = {
        "build_id": BUILD_ID,
        "sister": SISTER,
        "coords": list(COORDS),
        "zero_cloud_diff": True,
        "dataset_id": (dataset_info or {}).get("dataset_id", "local"),
        "dataset_info": dataset_info or {},
        "baseline": {
            "path": str(baseline_path),
            "format": base_vol.format_name,
            "reader_backend": base_vol.reader_backend,
            "modality": base_vol.modality,
            "shape": [int(x) for x in base_vol.data.shape],
        },
        "followup": {
            "path": str(followup_path),
            "format": fu_vol.format_name,
            "reader_backend": fu_vol.reader_backend,
            "modality": fu_vol.modality,
            "shape": [int(x) for x in fu_vol.data.shape],
            "resampled_to_baseline": resampled,
        },
        "threshold_z": _finite_float(thr_z, 4),
        "voxel_spacing_mm": [_finite_float(vx, 4), _finite_float(vy, 4), _finite_float(vz, 4)],
        "zero_variance": zero_variance,
        "baseline_roi_voxels": roi_base_cnt,
        "followup_roi_voxels": roi_fu_cnt,
        "overlap_voxels": overlap_cnt,
        "baseline_roi_ml": base_ml,
        "followup_roi_ml": fu_ml,
        "volume_delta_ml": delta_ml,
        "volume_delta_pct": delta_pct,
        "dice": dice,
        "jaccard": jaccard,
        "centroid_shift_mm": centroid_shift_mm,
        "midline_shift_proxy_mm": midline_shift_proxy_mm,
        "plain_english_summary": plain_summary,
        "glossary": dict(RADIOLOGY_GLOSSARY),
        "report_text_provided": report_provided,
        "report_text_excerpt": report_excerpt,
        "detected_terms": detected_terms,
        "report_text_explanations": report_explanations,
        "out_png": png_written,
        "warnings": warnings,
    }
    return build_json_envelope(
        source="neuro_suite.builds.mri_diff",
        payload=payload,
        retrieved_utc=utc_now_iso(),
    )


def render_markdown_report(result: dict[str, Any]) -> str:
    """Render plain-English MRI diff summary and radiology glossary as Markdown."""
    header = render_md_header(
        "Zero-Cloud 3D Brain MRI Longitudinal Diff & Plain-English Report",
        source=result.get("source"),
        retrieved_utc=result.get("retrieved_utc"),
        metadata={
            "Dataset": result.get("dataset_id", "local"),
            "Baseline": result.get("baseline", {}).get("path", ""),
            "Follow-up": result.get("followup", {}).get("path", ""),
            "Z-Score Threshold": result.get("threshold_z", 2.0),
        },
    )
    lines = [
        header,
        "## Plain-English Summary",
        "",
        clean_str(result.get("plain_english_summary", "")),
        "",
        "## Quantitative Volumetric & Spatial Metrics",
        "",
        "| Metric | Value |",
        "|---|---|",
        f"| Voxel Spacing (mm) | {result.get('voxel_spacing_mm')} |",
        f"| Baseline ROI Volume (mL) | {result.get('baseline_roi_ml')} |",
        f"| Follow-up ROI Volume (mL) | {result.get('followup_roi_ml')} |",
        f"| Volume Delta (mL / %) | {result.get('volume_delta_ml')} mL ({result.get('volume_delta_pct')}%) |",
        f"| Dice Similarity | {result.get('dice')} |",
        f"| Jaccard Overlap | {result.get('jaccard')} |",
        f"| ROI Centroid Shift (mm) | {result.get('centroid_shift_mm')} |",
        f"| Midline Asymmetry Proxy (mm) | {result.get('midline_shift_proxy_mm')} |",
        "",
    ]
    if result.get("warnings"):
        lines.append("## Notes & Caveats")
        lines.append("")
        for w in result["warnings"]:
            lines.append(f"- {clean_str(w)}")
        lines.append("")

    if result.get("report_text_provided"):
        lines.append("## Provided Report-Text Terms Detected")
        lines.append("")
        detected = result.get("detected_terms") or []
        if detected:
            for term in detected:
                lines.append(f"- **{clean_str(term)}**: {clean_str(result['glossary'].get(term, ''))}")
        else:
            lines.append("- No canonical neuro-oncology glossary terms matched in the provided report snippet.")
        lines.append("")

    lines.append("## Neuro-Oncology MRI Glossary (Plain English)")
    lines.append("")
    for term, desc in (result.get("glossary") or RADIOLOGY_GLOSSARY).items():
        lines.append(f"- **{clean_str(term)}**: {clean_str(desc)}")
    lines.append("")
    lines.append(
        render_md_footer(
            source=result.get("source"),
            retrieved_utc=result.get("retrieved_utc"),
        )
    )
    rendered = "\n".join(lines) + "\n"
    return assert_no_em_dashes(rendered, context="mri_diff Markdown report")


def register_parser(
    subparsers: argparse._SubParsersAction[Any],
) -> argparse.ArgumentParser:
    """Register the `mri-diff` subcommand on the unified neuro_suite parser."""
    parser: argparse.ArgumentParser = subparsers.add_parser(
        SUBCOMMAND,
        help="Zero-cloud 3D NIfTI/DICOM longitudinal MRI diff and plain-English translator.",
        description=(
            "Compute local 3D longitudinal MRI ROI differences, 3-plane PNG overlays, "
            "and plain-English radiology glossary translations (NOT medical advice)."
        ),
    )
    parser.add_argument(
        "--baseline",
        default=None,
        help="Local baseline MRI path (.nii, .nii.gz, .dcm, or DICOM directory).",
    )
    parser.add_argument(
        "--followup",
        default=None,
        help="Local follow-up MRI path (.nii, .nii.gz, .dcm, or DICOM directory).",
    )
    parser.add_argument(
        "--fetch-public",
        choices=PUBLIC_DATASETS,
        default=None,
        help="Download/cache an open-access public MRI dataset before running local diff.",
    )
    parser.add_argument(
        "--cache-dir",
        default=None,
        help="Directory for cached open-access MRI datasets (used with --fetch-public).",
    )
    parser.add_argument(
        "--threshold-z",
        type=float,
        default=2.0,
        help="Positive robust z-score threshold for foreground ROI segmentation (default: 2.0).",
    )
    parser.add_argument(
        "--report-text",
        type=str,
        default=None,
        help="Optional inline radiology text or path to text file for term explanation.",
    )
    parser.add_argument(
        "--out-json",
        default=None,
        help="Optional output path for standardized JSON envelope.",
    )
    parser.add_argument(
        "--out-md",
        default=None,
        help="Optional output path for plain-English Markdown report.",
    )
    parser.add_argument(
        "--out-png",
        default=None,
        help="Optional output path for 3-plane axial/coronal/sagittal PNG overlay.",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="Emit standardized JSON envelope to stdout.",
    )
    parser.set_defaults(_handler=run_cli)
    return parser


def _validate_path_arg(
    raw: str | Path | None,
    label: str,
    *,
    reject_dir: bool = False,
    reject_file: bool = False,
) -> Path | None:
    if raw is None:
        return None
    if isinstance(raw, str):
        cleaned = validate_nonempty_str(raw, name=label.lstrip("-"))
        path = Path(cleaned)
    else:
        if not str(raw).strip():
            raise ValidationError(f"{label} must not be empty.")
        path = Path(raw)
    if reject_dir and path.exists() and path.is_dir():
        raise ValidationError(f"{label} points to an existing directory: {path}")
    if reject_file and path.exists() and path.is_file():
        raise ValidationError(f"{label} points to an existing regular file: {path}")
    return path


def run_cli(args: argparse.Namespace) -> int:
    """Execute Build 7 (`mri-diff`) CLI logic and return exit code (0/1/2)."""
    raw_baseline = getattr(args, "baseline", None)
    raw_followup = getattr(args, "followup", None)
    fetch_pub: str | None = getattr(args, "fetch_public", None)
    cache_dir = _validate_path_arg(
        getattr(args, "cache_dir", None), "--cache-dir", reject_file=True
    )
    threshold_z = getattr(args, "threshold_z", 2.0)
    report_text: str | None = getattr(args, "report_text", None)
    out_json = _validate_path_arg(getattr(args, "out_json", None), "--out-json", reject_dir=True)
    out_md = _validate_path_arg(getattr(args, "out_md", None), "--out-md", reject_dir=True)
    out_png = _validate_path_arg(getattr(args, "out_png", None), "--out-png", reject_dir=True)
    emit_json: bool = bool(getattr(args, "json", False))

    validate_positive_float(threshold_z, name="threshold-z", allow_zero=False)

    if fetch_pub is not None and (raw_baseline is not None or raw_followup is not None):
        raise ValidationError(
            "Specify either --baseline and --followup OR --fetch-public, not both."
        )
    if fetch_pub is None:
        baseline = _validate_path_arg(raw_baseline, "--baseline")
        followup = _validate_path_arg(raw_followup, "--followup")
        if baseline is None or followup is None:
            raise ValidationError(
                "Both --baseline and --followup are required unless --fetch-public is provided."
            )
        ds_info: dict[str, Any] = {"dataset_id": "local", "zero_cloud": True}
        base_path = baseline
        fu_path = followup
    else:
        base_path, fu_path, ds_info = fetch_public_dataset(fetch_pub, cache_dir=cache_dir)

    result = compute_mri_diff(
        base_path,
        fu_path,
        threshold_z=float(threshold_z),
        report_text=report_text,
        out_png=out_png,
        dataset_info=ds_info,
    )

    json_text = dumps_json(result)
    md_text = render_markdown_report(result)

    if out_json is not None:
        out_json.parent.mkdir(parents=True, exist_ok=True)
        out_json.write_text(json_text + "\n", encoding="utf-8")

    if out_md is not None:
        out_md.parent.mkdir(parents=True, exist_ok=True)
        out_md.write_text(md_text, encoding="utf-8")

    if emit_json or (out_json is None and out_md is None):
        sys.stdout.write(json_text + "\n")
    else:
        sys.stdout.write(md_text)
    return 0


__all__ = [
    "BUILD_ID",
    "SISTER",
    "COORDS",
    "SUBCOMMAND",
    "PUBLIC_DATASETS",
    "RADIOLOGY_GLOSSARY",
    "MriVolume",
    "load_nifti",
    "load_dicom",
    "load_mri_volume",
    "fetch_public_dataset",
    "compute_mri_diff",
    "render_markdown_report",
    "register_parser",
    "run_cli",
]
