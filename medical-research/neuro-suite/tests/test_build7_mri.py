"""Tests for Build 7 (Tetra 1,0: Zero-Cloud 3D Brain MRI Longitudinal Diff)."""

from __future__ import annotations

import gzip
import json
import os
import struct
import urllib.request
from pathlib import Path
from typing import Any

import numpy as np
import pytest
from PIL import Image

from neuro_suite import cli
from neuro_suite.builds import mri_diff
from neuro_suite.core.formatting import EM_DASH
from neuro_suite.core.http import HttpClient


def _write_nifti(
    path: Path,
    arr: np.ndarray,
    *,
    endian: str = "<",
    datatype: int = 16,
    voxel_mm: tuple[float, float, float] = (2.0, 2.0, 2.0),
    scl_slope: float = 1.0,
    scl_inter: float = 0.0,
    compress: bool = True,
) -> Path:
    dt_map = {2: "u1", 4: "i2", 16: "f4"}
    np_dt = np.dtype(endian + dt_map[datatype])
    typed_arr = np.asarray(arr, dtype=np_dt)
    ndim = typed_arr.ndim
    dims = [ndim] + list(typed_arr.shape) + [1] * (7 - ndim)

    hdr = bytearray(348)
    struct.pack_into(f"{endian}i", hdr, 0, 348)
    struct.pack_into(f"{endian}8h", hdr, 40, *dims[:8])
    struct.pack_into(f"{endian}h", hdr, 70, datatype)
    struct.pack_into(f"{endian}h", hdr, 72, np_dt.itemsize * 8)
    struct.pack_into(
        f"{endian}8f",
        hdr,
        76,
        1.0,
        voxel_mm[0],
        voxel_mm[1],
        voxel_mm[2],
        1.0,
        1.0,
        1.0,
        1.0,
    )
    struct.pack_into(f"{endian}f", hdr, 108, 352.0)
    struct.pack_into(f"{endian}f", hdr, 112, scl_slope)
    struct.pack_into(f"{endian}f", hdr, 116, scl_inter)
    hdr[123] = 2
    hdr[344:348] = b"n+1\x00"

    raw = bytes(hdr) + b"\x00\x00\x00\x00" + typed_arr.tobytes(order="F")
    path.parent.mkdir(parents=True, exist_ok=True)
    if compress:
        with gzip.open(path, "wb") as fh:
            fh.write(raw)
    else:
        path.write_bytes(raw)
    return path


def _make_phantom(
    shape: tuple[int, int, int] = (24, 24, 18),
    lesion_center: tuple[float, float, float] = (15.0, 12.0, 9.0),
    lesion_radius: float = 2.5,
    lesion_val: float = 220.0,
) -> np.ndarray:
    nx, ny, nz = shape
    x, y, z = np.ogrid[:nx, :ny, :nz]
    cx, cy, cz = nx / 2.0, ny / 2.0, nz / 2.0
    brain = (
        ((x - cx) / (nx * 0.36)) ** 2
        + ((y - cy) / (ny * 0.40)) ** 2
        + ((z - cz) / (nz * 0.36)) ** 2
    ) <= 1.0
    vol = np.zeros(shape, dtype=np.float32)
    grad = np.broadcast_to(70.0 + 8.0 * np.sin(x / 3.0), shape)
    vol[brain] = grad[brain]
    lx, ly, lz = lesion_center
    lesion = ((x - lx) ** 2 + (y - ly) ** 2 + (z - lz) ** 2) <= (lesion_radius**2)
    vol[lesion & brain] = lesion_val
    return vol


def _dicom_elem(
    grp: int,
    elem: int,
    vr: str,
    val: bytes,
    *,
    explicit: bool,
    endian: str = "<",
) -> bytes:
    if len(val) % 2 == 1:
        pad = b"\x00" if vr in ("OB", "OW", "UI", "UN") else b" "
        val = val + pad
    if explicit:
        vr_b = vr.encode("ascii")
        if vr in mri_diff._DICOM_LONG_VRS:
            return struct.pack(f"{endian}HH", grp, elem) + vr_b + b"\x00\x00" + struct.pack(f"{endian}I", len(val)) + val
        return struct.pack(f"{endian}HH", grp, elem) + vr_b + struct.pack(f"{endian}H", len(val)) + val
    return struct.pack(f"{endian}HHI", grp, elem, len(val)) + val


def _write_synthetic_dicom_slice(
    path: Path,
    slice_xy: np.ndarray,
    *,
    transfer_syntax: str = "1.2.840.10008.1.2",
    ipp_z: float = 0.0,
    instance_number: int = 1,
    spacing_between_slices_tag: str = "1",
    pixel_spacing: str = "1.0\\1.0",
    rescale_slope: str = "1",
    rescale_intercept: str = "0",
    include_undefined_sq: bool = True,
) -> Path:
    explicit, endian = mri_diff._UNCOMPRESSED_TRANSFER_SYNTAXES.get(
        transfer_syntax, (True, "<")
    )
    meta = _dicom_elem(0x0002, 0x0010, "UI", transfer_syntax.encode("ascii"), explicit=True, endian="<")
    cols, rows = slice_xy.shape
    pix_bytes = slice_xy.T.astype(f"{endian}u2").tobytes()

    body = bytearray()
    body += _dicom_elem(0x0008, 0x0060, "CS", b"MR", explicit=explicit, endian=endian)
    if include_undefined_sq:
        # Undefined-length SQ with nested item containing a dummy tag before PixelData
        if explicit:
            body += struct.pack(f"{endian}HH", 0x0008, 0x1140) + b"SQ\x00\x00" + struct.pack(f"{endian}I", 0xFFFFFFFF)
        else:
            body += struct.pack(f"{endian}HHI", 0x0008, 0x1140, 0xFFFFFFFF)
        body += struct.pack(f"{endian}HHI", 0xFFFE, 0xE000, 0xFFFFFFFF)
        body += _dicom_elem(0x0008, 0x1150, "UI", b"1.2.840.10008.5.1.4.1.1.4", explicit=explicit, endian=endian)
        body += struct.pack(f"{endian}HHI", 0xFFFE, 0xE00D, 0)
        body += struct.pack(f"{endian}HHI", 0xFFFE, 0xE0DD, 0)

    body += _dicom_elem(0x0018, 0x0050, "DS", b"3.0", explicit=explicit, endian=endian)
    body += _dicom_elem(0x0018, 0x0088, "DS", spacing_between_slices_tag.encode("ascii"), explicit=explicit, endian=endian)
    body += _dicom_elem(0x0020, 0x0013, "IS", str(instance_number).encode("ascii"), explicit=explicit, endian=endian)
    body += _dicom_elem(0x0020, 0x0032, "DS", f"0\\0\\{ipp_z:.3f}".encode("ascii"), explicit=explicit, endian=endian)
    body += _dicom_elem(0x0020, 0x0037, "DS", b"1\\0\\0\\0\\1\\0", explicit=explicit, endian=endian)
    body += _dicom_elem(0x0028, 0x0002, "US", struct.pack(f"{endian}H", 1), explicit=explicit, endian=endian)
    body += _dicom_elem(0x0028, 0x0010, "US", struct.pack(f"{endian}H", rows), explicit=explicit, endian=endian)
    body += _dicom_elem(0x0028, 0x0011, "US", struct.pack(f"{endian}H", cols), explicit=explicit, endian=endian)
    body += _dicom_elem(0x0028, 0x0030, "DS", pixel_spacing.encode("ascii"), explicit=explicit, endian=endian)
    body += _dicom_elem(0x0028, 0x0100, "US", struct.pack(f"{endian}H", 16), explicit=explicit, endian=endian)
    body += _dicom_elem(0x0028, 0x0103, "US", struct.pack(f"{endian}H", 0), explicit=explicit, endian=endian)
    body += _dicom_elem(0x0028, 0x1052, "DS", rescale_intercept.encode("ascii"), explicit=explicit, endian=endian)
    body += _dicom_elem(0x0028, 0x1053, "DS", rescale_slope.encode("ascii"), explicit=explicit, endian=endian)
    body += _dicom_elem(0x7FE0, 0x0010, "OW", pix_bytes, explicit=explicit, endian=endian)

    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(b"\x00" * 128 + b"DICM" + meta + bytes(body))
    return path


def test_nifti_pure_python_endian_dtypes_slope_4d_and_fortran_order(tmp_path: Path) -> None:
    arr = np.arange(3 * 4 * 5, dtype=np.float32).reshape((3, 4, 5), order="F")

    p_le = _write_nifti(
        tmp_path / "le_i16.nii",
        arr,
        endian="<",
        datatype=4,
        voxel_mm=(1.5, 1.5, 3.0),
        scl_slope=2.0,
        scl_inter=10.0,
        compress=False,
    )
    vol_le = mri_diff.load_nifti(p_le)
    assert vol_le.data.shape == (3, 4, 5)
    assert vol_le.voxel_spacing_mm == pytest.approx((1.5, 1.5, 3.0))
    assert np.allclose(vol_le.data, arr * 2.0 + 10.0)

    p_be = _write_nifti(
        tmp_path / "be_f32.nii.gz",
        arr,
        endian=">",
        datatype=16,
        voxel_mm=(2.0, 2.5, 4.0),
        compress=True,
    )
    vol_be = mri_diff.load_nifti(p_be)
    assert vol_be.data.shape == (3, 4, 5)
    assert vol_be.voxel_spacing_mm == pytest.approx((2.0, 2.5, 4.0))
    assert np.allclose(vol_be.data, arr)

    arr_4d = np.stack([arr, arr + 50.0], axis=3)
    p_4d = _write_nifti(tmp_path / "vol4d.nii.gz", arr_4d, datatype=2, compress=True)
    vol_4d = mri_diff.load_nifti(p_4d)
    assert vol_4d.data.shape == (3, 4, 5)
    assert np.allclose(vol_4d.data, arr)


def test_dicom_pure_python_implicit_explicit_sq_sorting_and_compressed_rejection(
    tmp_path: Path,
) -> None:
    d_imp = tmp_path / "dcm_implicit"
    d_imp.mkdir()
    (d_imp / "LICENSE").write_text("CC BY 4.0", encoding="utf-8")

    # Out-of-order filenames: 001->z=6, 002->z=0, 003->z=3; misleading SpacingBetweenSlices=1
    s0 = np.full((12, 10), 10, dtype=np.uint16)
    s1 = np.full((12, 10), 20, dtype=np.uint16)
    s2 = np.full((12, 10), 30, dtype=np.uint16)
    _write_synthetic_dicom_slice(d_imp / "001.dcm", s2, ipp_z=6.0, instance_number=3, rescale_slope="2", rescale_intercept="5")
    _write_synthetic_dicom_slice(d_imp / "002.dcm", s0, ipp_z=0.0, instance_number=1, rescale_slope="2", rescale_intercept="5")
    _write_synthetic_dicom_slice(d_imp / "003.dcm", s1, ipp_z=3.0, instance_number=2, rescale_slope="2", rescale_intercept="5")

    vol = mri_diff.load_dicom(d_imp)
    assert vol.data.shape == (12, 10, 3)
    assert vol.voxel_spacing_mm == pytest.approx((1.0, 1.0, 3.0))
    assert float(vol.data[0, 0, 0]) == pytest.approx(25.0)
    assert float(vol.data[0, 0, 1]) == pytest.approx(45.0)
    assert float(vol.data[0, 0, 2]) == pytest.approx(65.0)

    # Explicit VR Little Endian single slice
    p_exp = _write_synthetic_dicom_slice(
        tmp_path / "explicit.dcm",
        s1,
        transfer_syntax="1.2.840.10008.1.2.1",
        ipp_z=0.0,
    )
    vol_exp = mri_diff.load_dicom(p_exp)
    assert vol_exp.data.shape == (12, 10, 1)

    # Multi-frame single DICOM file (NumberOfFrames=3)
    mf_path = tmp_path / "multiframe.dcm"
    mf_meta = _dicom_elem(0x0002, 0x0010, "UI", b"1.2.840.10008.1.2.1", explicit=True, endian="<")
    mf_frames = np.stack([s0, s1, s2], axis=0)  # (3, rows=10, cols=12)
    mf_body = bytearray()
    mf_body += _dicom_elem(0x0008, 0x0060, "CS", b"MR", explicit=True, endian="<")
    mf_body += _dicom_elem(0x0018, 0x0088, "DS", b"2.5", explicit=True, endian="<")
    mf_body += _dicom_elem(0x0028, 0x0002, "US", struct.pack("<H", 1), explicit=True, endian="<")
    mf_body += _dicom_elem(0x0028, 0x0008, "IS", b"3", explicit=True, endian="<")
    mf_body += _dicom_elem(0x0028, 0x0010, "US", struct.pack("<H", 10), explicit=True, endian="<")
    mf_body += _dicom_elem(0x0028, 0x0011, "US", struct.pack("<H", 12), explicit=True, endian="<")
    mf_body += _dicom_elem(0x0028, 0x0030, "DS", b"1.2\\1.2", explicit=True, endian="<")
    mf_body += _dicom_elem(0x0028, 0x0100, "US", struct.pack("<H", 16), explicit=True, endian="<")
    mf_body += _dicom_elem(0x0028, 0x0103, "US", struct.pack("<H", 0), explicit=True, endian="<")
    mf_body += _dicom_elem(0x7FE0, 0x0010, "OW", mf_frames.astype("<u2").tobytes(), explicit=True, endian="<")
    mf_path.write_bytes(b"\x00" * 128 + b"DICM" + mf_meta + bytes(mf_body))
    vol_mf = mri_diff.load_dicom(mf_path)
    assert vol_mf.data.shape == (12, 10, 3)
    assert vol_mf.voxel_spacing_mm == pytest.approx((1.2, 1.2, 2.5))

    # Compressed JPEG2000 transfer syntax must reject cleanly
    p_comp = _write_synthetic_dicom_slice(
        tmp_path / "compressed.dcm",
        s0,
        transfer_syntax="1.2.840.10008.1.2.4.90",
    )
    with pytest.raises(RuntimeError, match="TransferSyntaxUID"):
        mri_diff.load_dicom(p_comp)


def test_mri_diff_zero_cloud_local_phantom_png_and_glossary(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def _forbid_network(*_args: Any, **_kwargs: Any) -> Any:
        raise AssertionError("Network access is strictly forbidden during local mri-diff")

    monkeypatch.setattr(HttpClient, "fetch_bytes", _forbid_network)
    monkeypatch.setattr(urllib.request, "urlopen", _forbid_network)

    base_p = _write_nifti(
        tmp_path / "base.nii.gz",
        _make_phantom(
            shape=(32, 32, 24),
            lesion_center=(20.0, 16.0, 12.0),
            lesion_radius=3.0,
            lesion_val=210.0,
        ),
        voxel_mm=(2.0, 2.0, 2.0),
    )
    fu_p = _write_nifti(
        tmp_path / "fu.nii.gz",
        _make_phantom(
            shape=(32, 32, 24),
            lesion_center=(21.0, 16.5, 12.0),
            lesion_radius=4.2,
            lesion_val=245.0,
        ),
        voxel_mm=(2.0, 2.0, 2.0),
    )
    report_file = tmp_path / "rad_report.txt"
    report_file.write_text(
        "Interval increase in FLAIR hyperintensity and perilesional vasogenic edema "
        "with mild mass effect and ring enhancement; rule out pseudoprogression vs SMART syndrome "
        "without significant midline shift.",
        encoding="utf-8",
    )
    out_json = tmp_path / "diff.json"
    out_md = tmp_path / "diff.md"
    out_png = tmp_path / "diff.png"

    rc = cli.main(
        [
            "mri-diff",
            "--baseline",
            str(base_p),
            "--followup",
            str(fu_p),
            "--threshold-z",
            "2.0",
            "--report-text",
            str(report_file),
            "--out-json",
            str(out_json),
            "--out-md",
            str(out_md),
            "--out-png",
            str(out_png),
        ]
    )
    assert rc == 0

    raw_json = out_json.read_text(encoding="utf-8")
    assert EM_DASH not in raw_json
    data = json.loads(raw_json)
    assert data["source"] == "neuro_suite.builds.mri_diff"
    assert data["advisory_only"] is True
    assert data["clinical_action_authorized"] is False
    assert data["sentience_claimed"] is False
    assert "not medical advice" in data["disclaimer"].lower()
    assert data["followup_roi_ml"] > data["baseline_roi_ml"]
    assert data["volume_delta_ml"] > 0.0
    assert 0.0 < data["dice"] <= 1.0
    assert 0.0 < data["jaccard"] <= 1.0
    assert data["centroid_shift_mm"] > 0.0
    assert len(data["glossary"]) == 7
    assert len(data["detected_terms"]) == 7
    assert data["report_text_provided"] is True

    md_txt = out_md.read_text(encoding="utf-8")
    assert EM_DASH not in md_txt
    assert "FLAIR hyperintensity" in md_txt
    assert "SMART syndrome" in md_txt
    assert "NOT medical advice" in md_txt

    assert out_png.read_bytes().startswith(b"\x89PNG\r\n\x1a\n")
    with Image.open(out_png) as img:
        w, h = img.size
        assert w >= 300 and h >= 200
        assert float(np.asarray(img).std()) > 1.0

    # Long inline >4096 char --report-text must not trigger ENAMETOOLONG
    long_text = "FLAIR hyperintensity " * 300
    rc2 = cli.main(
        [
            "mri-diff",
            "--baseline",
            str(base_p),
            "--followup",
            str(fu_p),
            "--report-text",
            long_text,
        ]
    )
    assert rc2 == 0


def test_mri_diff_resampling_zero_variance_and_error_codes(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    p64 = _write_nifti(
        tmp_path / "g32.nii.gz",
        _make_phantom(shape=(32, 32, 16), lesion_center=(20.0, 16.0, 8.0), lesion_radius=3.0),
        voxel_mm=(1.5, 1.5, 1.5),
    )
    p32 = _write_nifti(
        tmp_path / "g16.nii.gz",
        _make_phantom(shape=(16, 16, 8), lesion_center=(10.0, 8.0, 4.0), lesion_radius=1.8),
        voxel_mm=(3.0, 3.0, 3.0),
    )
    res_mm = mri_diff.compute_mri_diff(p64, p32)
    assert res_mm["followup"]["resampled_to_baseline"] is True
    assert np.isfinite(res_mm["dice"])

    p_const = _write_nifti(tmp_path / "const.nii.gz", np.full((12, 12, 10), 42.0, dtype=np.float32))
    res_zv = mri_diff.compute_mri_diff(p_const, p_const)
    assert res_zv["zero_variance"] is True
    assert res_zv["dice"] == 0.0
    assert res_zv["baseline_roi_ml"] == 0.0

    # Exit 2 validation checks
    assert cli.main(["mri-diff", "--baseline", str(p64)]) == 2
    assert cli.main(["mri-diff", "--baseline", str(p64), "--followup", str(p32), "--threshold-z", "0"]) == 2
    assert cli.main(["mri-diff", "--baseline", str(p64), "--followup", str(p32), "--threshold-z", "nan"]) == 2
    assert cli.main(["mri-diff", "--baseline", str(p64), "--followup", str(p32), "--fetch-public", "niivue-t1-gd"]) == 2
    assert cli.main(["mri-diff", "--fetch-public", "bad-id"]) == 2

    # Exit 1 runtime/corrupt checks (no tracebacks)
    capsys.readouterr()
    assert cli.main(["mri-diff", "--baseline", str(tmp_path / "missing.nii.gz"), "--followup", str(p32)]) == 1
    err_miss = capsys.readouterr().err
    assert "Traceback" not in err_miss
    assert EM_DASH not in err_miss

    bad_gz = tmp_path / "bad.nii.gz"
    bad_gz.write_bytes(os.urandom(128))
    assert cli.main(["mri-diff", "--baseline", str(bad_gz), "--followup", str(p32)]) == 1
    err_bad = capsys.readouterr().err
    assert "Traceback" not in err_bad


@pytest.mark.live
def test_live_public_datasets_niivue_and_tcia(tmp_path: Path) -> None:
    cache_dir = tmp_path / "live_mri_cache"

    for ds_id in ("niivue-t1-gd", "niivue-t1-t2"):
        out_json = tmp_path / f"{ds_id}.json"
        out_png = tmp_path / f"{ds_id}.png"
        rc = cli.main(
            [
                "mri-diff",
                "--fetch-public",
                ds_id,
                "--cache-dir",
                str(cache_dir),
                "--out-json",
                str(out_json),
                "--out-png",
                str(out_png),
            ]
        )
        assert rc == 0
        payload = json.loads(out_json.read_text(encoding="utf-8"))
        assert payload["dataset_id"] == ds_id
        assert 0.0 <= payload["dice"] <= 1.0
        assert out_png.read_bytes().startswith(b"\x89PNG\r\n\x1a\n")

    assert (cache_dir / "README.md").is_file()

    # Second run reuses cache without hitting network
    _, _, info_cached = mri_diff.fetch_public_dataset("niivue-t1-gd", cache_dir=cache_dir)
    assert info_cached["cache_hit"] is True

    # Live TCIA UPENN-GBM DICOM longitudinal series
    tcia_json = tmp_path / "tcia.json"
    tcia_md = tmp_path / "tcia.md"
    tcia_png = tmp_path / "tcia.png"
    rc_tcia = cli.main(
        [
            "mri-diff",
            "--fetch-public",
            "tcia-upenn-gbm",
            "--cache-dir",
            str(cache_dir),
            "--out-json",
            str(tcia_json),
            "--out-md",
            str(tcia_md),
            "--out-png",
            str(tcia_png),
        ]
    )
    assert rc_tcia == 0
    tcia_data = json.loads(tcia_json.read_text(encoding="utf-8"))
    assert tcia_data["baseline"]["format"] == "DICOM"
    assert tcia_data["followup"]["format"] == "DICOM"
    assert EM_DASH not in tcia_md.read_text(encoding="utf-8")
    assert tcia_png.read_bytes().startswith(b"\x89PNG\r\n\x1a\n")
