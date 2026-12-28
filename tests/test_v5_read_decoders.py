"""Unit tests for v5 clean-room FTIR decoders (OPUS 1D/3D, Thermo .srs, GRAMS 0x4D .spc, ASCII .asp)."""

from __future__ import annotations

import struct
import sys
import warnings
from pathlib import Path

import numpy as np
import pytest

from spectra_axiom.opus_io import load_opus_file, load_spectrum_collection
from spectra_axiom.vendor_io import (
    has_opus_multidim_block,
    is_asp_spectrum,
    is_grams_spc,
    is_thermo_spa_or_spg,
    load_multi_vendor_bytes,
    parse_asp_bytes,
    parse_grams_spc_bytes,
    parse_opus_collection_pure_python_bytes,
    parse_opus_pure_python_bytes,
    parse_thermo_spa_bytes,
)


def _pack_opus_param(tag: str, ptype: int, value: int | float | str) -> bytes:
    """Pack a single Bruker OPUS parameter tag record (4B tag, u16 type, u16 len_words, payload)."""
    tbytes = tag.encode("ascii")[:3].ljust(4, b"\x00")
    if tag == "END":
        return tbytes + struct.pack("<HH", 0, 0)
    if ptype == 0:
        payload = struct.pack("<i", int(value))
    elif ptype == 1:
        payload = struct.pack("<d", float(value))
    else:
        raw_s = str(value).encode("latin-1") + b"\x00"
        if len(raw_s) % 2 == 1:
            raw_s += b"\x00"
        payload = raw_s
    return tbytes + struct.pack("<HH", ptype, len(payload) // 2) + payload


def _build_opus_file(blocks: list[tuple[int, bytes]]) -> bytes:
    """Build a valid Bruker OPUS binary with header, directory, and 4-byte-aligned blocks."""
    dir_off = 24
    num_blk = len(blocks) + 1  # +1 for directory block itself
    max_blk = max(num_blk, 8)
    dir_bytes = max_blk * 12

    cursor = dir_off + dir_bytes
    entries: list[tuple[int, int, int]] = [(0x00003400, dir_bytes // 4, dir_off)]
    payload_chunks: list[bytes] = []
    for btype, data in blocks:
        pad = (-len(data)) % 4
        aligned = data + (b"\x00" * pad)
        entries.append((btype, len(aligned) // 4, cursor))
        payload_chunks.append(aligned)
        cursor += len(aligned)

    hdr = b"\x0a\x0a\xfe\xfe" + struct.pack("<dIII", 920622.0, dir_off, max_blk, num_blk)
    directory = bytearray(dir_bytes)
    for idx, (bt, cw, ptr) in enumerate(entries):
        struct.pack_into("<III", directory, idx * 12, bt, cw, ptr)
    return hdr + bytes(directory) + b"".join(payload_chunks)


def _build_thermo_srs_bytes(
    wn_min: float,
    wn_max: float,
    spectra: list[np.ndarray],
    *,
    y_unit_code: int = 0x11,
) -> bytes:
    """Build a valid Thermo OMNIC Series (.srs / Spectral Exte File) binary."""
    n_spec = len(spectra)
    n_pts = int(spectra[0].size)

    # Embedded 140-byte 0x02 spectral header inside 0x012D (stores wn_max, wn_min like OMNIC)
    hdr02 = bytearray(140)
    struct.pack_into("<IIIIff", hdr02, 0, 3, n_pts, 1, y_unit_code, float(wn_max), float(wn_min))
    struct.pack_into("<If", hdr02, 36, 16, 4.0)
    blk6a = bytearray(56)

    rec_hdr_len = 100
    body = bytearray()
    for idx, y in enumerate(spectra):
        rh = bytearray(rec_hdr_len)
        struct.pack_into("<II", rh, 0, 16, (idx + 1) * 1000)
        title = f"Series spectrum {idx + 1}".encode("latin-1")[:60]
        rh[16 : 16 + len(title)] = title
        body.extend(rh)
        body.extend(np.asarray(y, dtype="<f4").tobytes())

    sec_012d = bytes(hdr02) + bytes(blk6a) + bytes(body)

    # Descriptor section 0x012C
    sec_012c = bytearray(1300)
    struct.pack_into("<I", sec_012c, 0, len(sec_012c))
    struct.pack_into("<I", sec_012c, 16, 0x012D)
    struct.pack_into("<I", sec_012c, 36, 140)
    struct.pack_into("<I", sec_012c, 40, 196)
    struct.pack_into("<I", sec_012c, 44, 292)
    struct.pack_into("<I", sec_012c, 924, n_spec)
    struct.pack_into("<I", sec_012c, 1256, n_spec)

    # File header (304 bytes) + 2 directory entries of 22 bytes each
    fhdr = bytearray(304)
    fhdr[0:20] = b"Spectral Exte File\r\n"
    struct.pack_into("<H", fhdr, 294, 2)

    off_12c = 304 + 2 * 22
    off_12d = off_12c + len(sec_012c)
    directory = struct.pack("<HQIII", 0x012C, off_12c, len(sec_012c), 1, 0) + struct.pack(
        "<HQIII", 0x012D, off_12d, len(sec_012d), 1, 0
    )
    return bytes(fhdr) + directory + bytes(sec_012c) + sec_012d


def _build_grams_spc_0x4d_bytes(
    wn_first: float,
    wn_last: float,
    subfiles: list[tuple[int, np.ndarray]],
    *,
    memo: str = "Old 0x4D Multi-Subfile Test",
) -> bytes:
    """Build a valid old Galactic 0x4D .spc binary with 224-byte header and word-swapped int32 Y values."""
    n_pts = int(subfiles[0][1].size)
    main_exp = subfiles[0][0]
    hdr = bytearray(224)
    hdr[0] = 0x04 if len(subfiles) > 1 else 0x00  # TMULTI
    hdr[1] = 0x4D
    struct.pack_into("<h", hdr, 2, main_exp)
    struct.pack_into("<fff", hdr, 4, float(n_pts), float(wn_first), float(wn_last))
    hdr[16] = 1  # Wavenumber
    hdr[17] = 2  # Absorbance
    hdr[24:32] = b"4.0 CM-1"
    mb = memo.encode("latin-1")[:128]
    hdr[64 : 64 + len(mb)] = mb

    body = bytearray()
    for idx, (sub_exp, y) in enumerate(subfiles):
        sub_hdr = bytearray(32)
        struct.pack_into("<BbHfffIIf", sub_hdr, 0, 0x01, sub_exp, idx, float(idx), 1.0, 0.0, 0, 16, 0.0)
        body.extend(sub_hdr)
        scaled = np.round(np.asarray(y, dtype=np.float64) / (2.0 ** (float(sub_exp) - 32.0))).astype(np.int32)
        u32 = scaled.view(np.uint32)
        hi16 = ((u32 >> 16) & 0xFFFF).astype("<u2")
        lo16 = (u32 & 0xFFFF).astype("<u2")
        word_swapped = np.column_stack((hi16, lo16)).ravel()
        body.extend(word_swapped.tobytes())
    return bytes(hdr) + bytes(body)


def test_builtin_opus_ignores_b2_0x48_auxiliary_block_without_brukeropus(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Built-in OPUS decoder must ignore b2=0x48 metadata blocks (the ftir_ps.0 7.87e34 bug) when brukeropus is absent."""
    monkeypatch.setitem(sys.modules, "brukeropus", None)
    monkeypatch.setitem(sys.modules, "opusFC", None)

    wn = np.linspace(4497.5, 399.2, 512)
    y_true = 0.02 + 0.55 / (1.0 + ((wn - 1492.0) / 14.0) ** 2) + 0.45 / (1.0 + ((wn - 698.0) / 10.0) ** 2)

    ab_params = (
        _pack_opus_param("DPF", 0, 1)
        + _pack_opus_param("NPT", 0, y_true.size)
        + _pack_opus_param("FXV", 1, float(wn[0]))
        + _pack_opus_param("LXV", 1, float(wn[-1]))
        + _pack_opus_param("CSF", 1, 1.0)
        + _pack_opus_param("END", 0, 0)
    )
    # Trailing auxiliary block with b0=0x0F, b1=0x10, b2=0x48 containing non-float bytes (including NaN/1e35 bit patterns)
    bogus_aux = b"\x0c\x00\x00\x00\xd0\x07\x00\x00\x01\x00\x00\x00BID\x00" + b"\xff\xff\x7f\x7f" * 64

    opus_bytes = _build_opus_file(
        [
            (0x4000100F, y_true.astype("<f4").tobytes()),
            (0x4000101F, ab_params),
            (0x0048100F, bogus_aux),
        ]
    )
    p = tmp_path / "synthetic_ps.0"
    p.write_bytes(opus_bytes)

    with warnings.catch_warnings():
        warnings.simplefilter("error", RuntimeWarning)
        raw_sp = parse_opus_pure_python_bytes(opus_bytes, p.name)
        col = load_spectrum_collection(p)
        sp = load_opus_file(p)

    assert len(col) == 1
    assert raw_sp.metadata["reader"] == "opus_pure_python"
    assert sp.metadata["reader"] == "opus_pure_python"
    assert np.isfinite(raw_sp.intensity).all()
    assert float(np.max(np.abs(raw_sp.intensity - y_true))) < 1e-5
    assert abs(float(raw_sp.wavenumbers[0]) - 4497.5) < 1e-3
    assert abs(float(raw_sp.wavenumbers[-1]) - 399.2) < 1e-3


def test_builtin_opus_3d_multispectrum_without_brukeropus(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Built-in OPUS decoder must unpack 3D b2=0x50 multi-spectrum blocks cleanly."""
    monkeypatch.setitem(sys.modules, "brukeropus", None)
    monkeypatch.setitem(sys.modules, "opusFC", None)

    n_spec = 7
    n_pts = 300
    wn = np.linspace(3996.0, 899.0, n_pts)
    ys = [
        0.01 * (k + 1) + (0.05 + 0.02 * k) / (1.0 + ((wn - 1650.0) / 18.0) ** 2)
        for k in range(n_spec)
    ]

    hdr_sz = 32
    data_bytes = n_pts * 4
    subhdr_bytes = 64
    blk_3d = bytearray(struct.pack("<8I", 0, n_spec, hdr_sz, data_bytes, subhdr_bytes, 1, 1, n_spec))
    for y in ys:
        blk_3d.extend(y.astype("<f4").tobytes())
        blk_3d.extend(b"\x00" * subhdr_bytes)

    ab_3d_params = (
        _pack_opus_param("DPF", 0, 1)
        + _pack_opus_param("NPT", 0, n_pts)
        + _pack_opus_param("FXV", 1, float(wn[0]))
        + _pack_opus_param("LXV", 1, float(wn[-1]))
        + _pack_opus_param("CSF", 1, 1.0)
        + _pack_opus_param("END", 0, 0)
    )
    z_params = (
        _pack_opus_param("NPT", 0, n_spec)
        + _pack_opus_param("FXV", 1, 0.0)
        + _pack_opus_param("LXV", 1, 60.0)
        + _pack_opus_param("DXU", 2, "SEC")
        + _pack_opus_param("END", 0, 0)
    )

    opus_bytes = _build_opus_file(
        [
            (0x4050100F, bytes(blk_3d)),
            (0x4050101F, ab_3d_params),
            (0x40501C10, z_params),
        ]
    )
    assert has_opus_multidim_block(opus_bytes)

    p = tmp_path / "assembled.0"
    p.write_bytes(opus_bytes)
    col = load_spectrum_collection(p)
    assert len(col) == n_spec
    for k, sp in enumerate(col):
        assert sp.metadata["reader"] == "opus_pure_python_3d"
        assert sp.raw_wavenumbers is not None
        assert sp.raw_absorbance is not None
        assert float(np.max(np.abs(sp.raw_absorbance - ys[k][::-1]))) < 1e-5
        assert abs(float(sp.metadata["z_value"]) - 10.0 * k) < 1e-3

    # Single-file API also returns spectrum 0 cleanly
    sp0 = load_opus_file(p)
    assert sp0.raw_absorbance is not None
    assert float(np.max(np.abs(sp0.raw_absorbance - ys[0][::-1]))) < 1e-5


def test_thermo_srs_series_decoder_and_ascending_axis(tmp_path: Path) -> None:
    """Thermo OMNIC Series (.srs / Spectral Exte File) must decode all series spectra on an ascending wavenumber grid."""
    n_pts = 400
    wn_asc = np.linspace(400.0, 4000.0, n_pts)
    ys = [
        -0.005 + (0.2 + 0.1 * k) / (1.0 + ((wn_asc - 2358.0) / 15.0) ** 2)
        for k in range(5)
    ]
    srs_bytes = _build_thermo_srs_bytes(400.0, 4000.0, ys, y_unit_code=0x11)
    assert is_thermo_spa_or_spg(srs_bytes)

    raw_list = parse_thermo_spa_bytes(srs_bytes, "tgair.srs")
    assert len(raw_list) == 5
    for k, r in enumerate(raw_list):
        assert r.vendor_format == "thermo_srs"
        assert r.y_scale == "AB"
        # Negative baseline values must NOT be clipped (y_unit=0x11 is Absorbance, not KM)
        assert float(np.min(r.intensity)) < 0.0
        # Peak must stay at 2358 cm^-1 (ascending grid)
        peak_wn = float(r.wavenumbers[int(np.argmax(r.intensity))])
        assert abs(peak_wn - 2358.0) < 12.0
        assert float(np.max(np.abs(r.intensity - ys[k]))) < 1e-5

    p = tmp_path / "tgair.srs"
    p.write_bytes(srs_bytes)
    col = load_spectrum_collection(p)
    assert len(col) == 5


def test_grams_spc_0x4d_old_format_multisubfile_word_swapped(tmp_path: Path) -> None:
    """Old Galactic 0x4D .spc must decode 224B header, float32 fnpts, TMULTI subfiles, and word-swapped int32."""
    n_pts = 180
    wn = np.linspace(3132.0, 2789.0, n_pts)
    base = 0.05 / (1.0 + ((wn - 2925.0) / 14.0) ** 2) + 0.03 / (1.0 + ((wn - 3026.0) / 10.0) ** 2)
    subfiles = [(-4, base * 0.25), (-3, base * 0.6), (-2, base * 1.0)]

    spc_bytes = _build_grams_spc_0x4d_bytes(3132.0, 2789.0, subfiles)
    assert is_grams_spc(spc_bytes)

    raw_list = parse_grams_spc_bytes(spc_bytes, "contour_old.spc")
    assert len(raw_list) == 3
    for k, (_, y_ref) in enumerate(subfiles):
        assert float(np.max(np.abs(raw_list[k].intensity - y_ref))) < 1e-5
        assert abs(float(raw_list[k].wavenumbers[0]) - 3132.0) < 1e-2
        assert abs(float(raw_list[k].wavenumbers[-1]) - 2789.0) < 1e-2

    p = tmp_path / "contour_old.spc"
    p.write_bytes(spc_bytes)
    col = load_spectrum_collection(p)
    assert len(col) == 3


def test_ascii_asp_decoder_and_non_asp_rejection(tmp_path: Path) -> None:
    """ASCII .asp decoder must read 6-line header + N single-column Y points and reject malformed inputs."""
    n_pts = 250
    wn = np.linspace(3999.4, 650.4, n_pts)
    y_ab = 0.01 + 0.48 / (1.0 + ((wn - 2918.0) / 16.0) ** 2) + 0.35 / (1.0 + ((wn - 1465.0) / 14.0) ** 2)

    asp_lines = [str(n_pts), f"{wn[0]:.6f}", f"{wn[-1]:.6f}", "1", "2", "4"] + [f"{v:.8f}" for v in y_ab]
    asp_bytes = ("\n".join(asp_lines) + "\n").encode("utf-8")
    assert is_asp_spectrum(asp_bytes)

    raw_list = parse_asp_bytes(asp_bytes, "sample.asp")
    assert len(raw_list) == 1
    assert raw_list[0].vendor_format == "ascii_asp"
    assert raw_list[0].y_scale == "AB"
    assert float(np.max(np.abs(raw_list[0].intensity - y_ab))) < 1e-6

    p = tmp_path / "sample.asp"
    p.write_bytes(asp_bytes)
    col = load_spectrum_collection(p)
    assert len(col) == 1
    assert col[0].metadata["reader"] == "ascii_asp"

    # Two-column CSV must NOT be misidentified as .asp
    csv_bytes = "\n".join(f"{w:.2f},{v:.5f}" for w, v in zip(wn, y_ab)).encode("utf-8")
    assert not is_asp_spectrum(csv_bytes)
    assert load_multi_vendor_bytes(csv_bytes, "two_col.csv")[0].vendor_format == "tabular_text"

    # Mismatched point count must fail cleanly
    bad_asp = ("\n".join(asp_lines[:-3]) + "\n").encode("utf-8")
    assert not is_asp_spectrum(bad_asp)
    with pytest.raises(ValueError):
        parse_asp_bytes(bad_asp, "truncated.asp")


def test_builtin_opus_csf_scaling_and_single_beam_smrf_fallback(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Built-in OPUS decoder must apply CSF scaling and compute -log10(ScSm/ScRf) when AB/TR is absent."""
    monkeypatch.setitem(sys.modules, "brukeropus", None)
    monkeypatch.setitem(sys.modules, "opusFC", None)

    wn = np.linspace(4000.0, 600.0, 300)
    y_ab = 0.05 + 0.6 / (1.0 + ((wn - 1720.0) / 18.0) ** 2)

    # 1. CSF scaling check (raw floats stored at 2x, CSF=0.5)
    ab_params = (
        _pack_opus_param("DPF", 0, 1)
        + _pack_opus_param("NPT", 0, wn.size)
        + _pack_opus_param("FXV", 1, float(wn[0]))
        + _pack_opus_param("LXV", 1, float(wn[-1]))
        + _pack_opus_param("CSF", 1, 0.5)
        + _pack_opus_param("END", 0, 0)
    )
    opus_csf = _build_opus_file([(0x4000100F, (y_ab * 2.0).astype("<f4").tobytes()), (0x4000101F, ab_params)])
    raw_csf = parse_opus_pure_python_bytes(opus_csf, "csf.0")
    assert float(np.max(np.abs(raw_csf.intensity - y_ab))) < 1e-5

    # 2. Single-beam ScSm + ScRf Beer-Lambert fallback
    y_rf = np.full_like(wn, 10.0)
    y_sm = y_rf * (10.0 ** (-y_ab))
    sb_params = (
        _pack_opus_param("DPF", 0, 1)
        + _pack_opus_param("NPT", 0, wn.size)
        + _pack_opus_param("FXV", 1, float(wn[0]))
        + _pack_opus_param("LXV", 1, float(wn[-1]))
        + _pack_opus_param("CSF", 1, 1.0)
        + _pack_opus_param("END", 0, 0)
    )
    opus_smrf = _build_opus_file(
        [
            (0x40000407, y_sm.astype("<f4").tobytes()),
            (0x40000417, sb_params),
            (0x4000040B, y_rf.astype("<f4").tobytes()),
            (0x4000041B, sb_params),
        ]
    )
    p = tmp_path / "smrf_only.0"
    p.write_bytes(opus_smrf)
    sp = load_opus_file(p)
    assert sp.metadata["reader"] == "opus_pure_python_smrf"
    assert sp.raw_absorbance is not None
    assert float(np.max(np.abs(sp.raw_absorbance - y_ab[::-1]))) < 1e-4


def test_malformed_and_truncated_vendor_binaries_raise_value_error() -> None:
    """Truncated or corrupt OPUS 3D, Thermo .srs, and GRAMS 0x4D binaries must fail cleanly with ValueError."""
    # Truncated OPUS 3D header claiming 50 spectra in 64 bytes
    bad_3d = struct.pack("<8I", 0, 50, 32, 400, 32, 1, 1, 50) + b"\x00" * 32
    opus_bad = _build_opus_file([(0x4050100F, bad_3d)])
    assert not has_opus_multidim_block(opus_bad)
    with pytest.raises(ValueError):
        parse_opus_collection_pure_python_bytes(opus_bad, "bad3d.0")

    # Truncated 0x4D SPC (header only, no subfile data)
    hdr_4d = bytearray(224)
    hdr_4d[0] = 0x04
    hdr_4d[1] = 0x4D
    struct.pack_into("<hfff", hdr_4d, 2, -4, 100.0, 3000.0, 2000.0)
    assert not is_grams_spc(bytes(hdr_4d))
    with pytest.raises(ValueError):
        parse_grams_spc_bytes(bytes(hdr_4d), "trunc.spc")
