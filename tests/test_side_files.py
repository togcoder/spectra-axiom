"""Unit tests for side/files multi-vendor FTIR readers and strict corruption refusal."""

from __future__ import annotations

import struct
from pathlib import Path

import numpy as np
import pytest

from spectra_axiom.opus_io import load_opus_file, load_spectrum_collection
from spectra_axiom.vendor_io import (
    convert_y_to_absorbance,
    detect_y_scale,
    encode_grams_spc_bytes,
    encode_perkinelmer_sp_bytes,
    encode_thermo_spa_bytes,
    parse_agilent_fpa_file,
    parse_grams_spc_bytes,
    parse_jasco_jws_bytes,
    parse_opus_collection_pure_python_bytes,
    parse_perkinelmer_sp_bytes,
    parse_tabular_spectrum_bytes,
    parse_thermo_spa_bytes,
)


# ---------------------------------------------------------------------------
# Helpers to synthesize clean binary containers (OLE2 CFBF, PEPE, JASCO, FPA)
# ---------------------------------------------------------------------------


def _build_ole2_cfbf(streams: dict[str, bytes], *, sector_shift: int = 9) -> bytes:
    """Build a minimal valid MS-CFB (OLE2) v3 (512B) or v4 (4096B) container for testing."""
    sec_size = 1 << sector_shift
    mini_cutoff = 4096

    # Put all stream payloads directly into regular sectors (by padding mini_cutoff or using regular chain if >= mini_cutoff;
    # here we set mini_cutoff = 16 so small streams like 96-byte DataInfo can also be placed in regular sectors, OR test mini-stream when < mini_cutoff).
    mini_stream = bytearray()
    minifat: list[int] = []
    dir_entries: list[tuple[str, int, int, int]] = []  # (name, otype, start_sect, size)

    regular_sectors: list[bytes] = []
    fat: list[int] = []

    def _alloc_regular(data: bytes) -> int:
        if not data:
            return 0xFFFFFFFE
        first = len(regular_sectors)
        n_sec = (len(data) + sec_size - 1) // sec_size
        for i in range(n_sec):
            chunk = data[i * sec_size : (i + 1) * sec_size].ljust(sec_size, b"\x00")
            idx = len(regular_sectors)
            regular_sectors.append(chunk)
            fat.append(idx + 1 if i + 1 < n_sec else 0xFFFFFFFE)
        return first

    def _alloc_mini(data: bytes) -> int:
        if not data:
            return 0xFFFFFFFE
        first = len(minifat)
        n_mini = (len(data) + 63) // 64
        for i in range(n_mini):
            chunk = data[i * 64 : (i + 1) * 64].ljust(64, b"\x00")
            mini_stream.extend(chunk)
            idx = len(minifat)
            minifat.append(idx + 1 if i + 1 < n_mini else 0xFFFFFFFE)
        return first

    for name, payload in streams.items():
        if 0 < len(payload) < mini_cutoff:
            st = _alloc_mini(payload)
        else:
            st = _alloc_regular(payload)
        dir_entries.append((name, 2, st, len(payload)))

    root_mini_start = _alloc_regular(bytes(mini_stream)) if mini_stream else 0xFFFFFFFE
    minifat_start = 0xFFFFFFFE
    num_minifat = 0
    if minifat:
        mf_bytes = struct.pack(f"<{len(minifat)}I", *minifat)
        # Pad remaining entries in sector with FREESECT
        rem = (sec_size - (len(mf_bytes) % sec_size)) % sec_size
        mf_bytes += b"\xff" * rem
        minifat_start = _alloc_regular(mf_bytes)
        num_minifat = len(mf_bytes) // sec_size

    # Build directory stream (Root Entry + stream entries)
    all_dir = [("Root Entry", 5, root_mini_start, len(mini_stream))] + dir_entries
    dir_buf = bytearray()
    for name, otype, start_s, sz in all_dir:
        ent = bytearray(128)
        name_u16 = (name + "\x00").encode("utf-16-le")
        ent[: len(name_u16)] = name_u16
        struct.pack_into("<H", ent, 64, len(name_u16))
        ent[66] = otype
        ent[67] = 1  # black
        struct.pack_into("<III", ent, 68, 0xFFFFFFFF, 0xFFFFFFFF, 0xFFFFFFFF)
        struct.pack_into("<I", ent, 116, start_s)
        struct.pack_into("<Q", ent, 120, sz)
        dir_buf.extend(ent)
    dir_start = _alloc_regular(bytes(dir_buf))

    # Allocate FAT sector(s)
    fat_sectors: list[int] = []
    # 1 FAT sector holds sec_size // 4 entries (128 for v3, 1024 for v4) — sufficient for tests
    fat_sec_idx = len(regular_sectors)
    fat.append(0xFFFFFFFD)  # FATSECT
    fat_sectors.append(fat_sec_idx)
    fat_entries_per_sec = sec_size // 4
    while len(fat) < fat_entries_per_sec:
        fat.append(0xFFFFFFFF)
    regular_sectors.append(struct.pack(f"<{fat_entries_per_sec}I", *fat[:fat_entries_per_sec]))

    hdr = bytearray(sec_size)
    hdr[0:8] = b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1"
    major_ver = 3 if sector_shift == 9 else 4
    struct.pack_into("<HHHHHH", hdr, 24, 0x003E, major_ver, 0xFFFE, sector_shift, 6, 0)
    struct.pack_into("<I", hdr, 44, len(fat_sectors))
    struct.pack_into("<I", hdr, 48, dir_start)
    struct.pack_into("<I", hdr, 56, mini_cutoff)
    struct.pack_into("<I", hdr, 60, minifat_start)
    struct.pack_into("<I", hdr, 64, num_minifat)
    struct.pack_into("<I", hdr, 68, 0xFFFFFFFE)
    struct.pack_into("<I", hdr, 72, 0)
    difat = fat_sectors + [0xFFFFFFFF] * (109 - len(fat_sectors))
    struct.pack_into("<109I", hdr, 76, *difat)

    return bytes(hdr) + b"".join(regular_sectors)


def _build_jasco_r2(wn: np.ndarray, y: np.ndarray, *, ymode: int = 0x03, xunit: int = 0x00) -> bytes:
    """Build a minimal valid modern flat JASCO R2.0.0 `.jws` file."""
    n = int(y.size)
    hdr = bytearray(0x740)
    hdr[0:4] = b"L~S "
    hdr[8:16] = b"SPECMAN\x00"
    hdr[0x20:0x28] = b"R2.0.0  "
    dx = float((wn[-1] - wn[0]) / max(n - 1, 1))
    struct.pack_into("<i", hdr, 0x84, n)
    struct.pack_into("<ddd", hdr, 0x88, float(wn[0]), float(wn[-1]), dx)
    hdr[0xA0] = xunit
    hdr[0xA1:0xA4] = b"\x01\x00\x10"
    hdr[0xA4] = ymode
    hdr[0xA5:0xA8] = b"\x00\x00\x00"
    struct.pack_into("<i", hdr, 0xC4, 0)
    struct.pack_into("<q", hdr, 0xC8, 4 * n)
    return bytes(hdr) + np.asarray(y, dtype="<f4").tobytes()


def _build_jasco_ole2(wn: np.ndarray, y: np.ndarray, *, ycode: int = 0x00, sector_shift: int = 9) -> bytes:
    """Build a minimal valid legacy OLE2 SPCMAN2 `.jws` file."""
    n = int(y.size)
    dx = float((wn[-1] - wn[0]) / max(n - 1, 1))
    di = bytearray(96)
    struct.pack_into("<6I", di, 0, 3, 1, 0, 1, 1, n)
    struct.pack_into("<3d", di, 0x18, float(wn[0]), float(wn[-1]), dx)
    struct.pack_into("<2I", di, 0x30, 0x10000100, ycode)
    yd = np.asarray(y, dtype="<f4").tobytes()
    return _build_ole2_cfbf({"DataInfo": bytes(di), "Y-Data": yd}, sector_shift=sector_shift)


def _build_agilent_ole2_meta(step_wn: float, start_idx: int, n_points: int, y_label: str = "Absorbance") -> bytes:
    """Build a minimal Agilent/Varian `.bsp`/`.dmt` OLE2 metadata container."""
    payload = bytearray()
    payload.extend(b"\x03\x00\x00\x00\x04\x00\x00\x00Data\x00\x00\x00\x00\x01\x00\x00\x00\x04\x00\x00\x001.00")
    payload.extend(b"\x01\x00\x00\x00\x04\x00\x00\x00\x08\x00\x00\x00")
    payload.extend(b"\x00\x00\x00\x00")  # padding to align +16 from "1.00"
    # Verify exact offset: idx("1.00") + 16 = step_wn, +28 = start_idx, +36 = n_points
    base = payload.find(b"1.00")
    need = base + 44
    if len(payload) < need:
        payload.extend(b"\x00" * (need - len(payload)))
    struct.pack_into("<d", payload, base + 16, float(step_wn))
    struct.pack_into("<I", payload, base + 28, int(start_idx))
    struct.pack_into("<I", payload, base + 36, int(n_points))
    payload.extend(f"Parms 1.00 Wavenumber {y_label}".encode("ascii"))
    return _build_ole2_cfbf({"Version": b"\x06\x00\x00\x00", "00000001-00000001": bytes(payload)})


def _build_agilent_cube_bin(cube_ny_nx_nb: np.ndarray) -> bytes:
    """Build a 1020-byte header + BSQ float32 Agilent FPA `.dat`/`.dmd`/`.seq` cube (inverting Y-flip)."""
    ny, nx, nb = cube_ny_nx_nb.shape
    hdr = bytearray(1020)
    hdr[0:4] = b"\x00rG\x00"
    struct.pack_into("<I", hdr, 8, nb << 8)
    struct.pack_into("<HH", hdr, 24, nx, ny)
    # Inverse of cube = arr.reshape(nb, ny, nx)[:, ::-1, :].transpose(1, 2, 0)
    bsq = cube_ny_nx_nb.transpose(2, 0, 1)[:, ::-1, :].astype("<f4")
    return bytes(hdr) + bsq.tobytes()


# ---------------------------------------------------------------------------
# 1. JCAMP-DX tests (AFFN, PAC, SQZ, DIF, DUP, DIFDUP, compound, micrometers, truncation)
# ---------------------------------------------------------------------------


def test_jcamp_dx_asdf_difdup_and_compound(tmp_path: Path) -> None:
    # DIFDUP with 12 points: X = 1000..1011, Y = 0.1, 0.2, 0.3, 0.3, 0.3, 0.4, 0.5, 0.6, 0.5, 0.4, 0.3, 0.2
    # Scaled by YFACTOR=0.1 -> raw ints: 1, 2, 3, 3, 3, 4, 5, 6, 5, 4, 3, 2
    # Line 1: 1000 A J J %T J J J (checkpoint X=1007 -> Y=6)
    # Line 2: 1007 F jW (checkpoint Y=6, then diff -1 repeated 4 times -> 5, 4, 3, 2)
    jdx = (
        "##TITLE=Compound Test\n"
        "##JCAMP-DX=5.00\n"
        "##DATA TYPE=LINK\n"
        "##BLOCKS=2\n"
        "##TITLE=Block 1 DIFDUP\n"
        "##JCAMP-DX=4.24\n"
        "##DATA TYPE=INFRARED SPECTRUM\n"
        "##XUNITS=1/CM\n"
        "##YUNITS=ABSORBANCE\n"
        "##XFACTOR=1.0\n"
        "##YFACTOR=0.1\n"
        "##FIRSTX=1000\n"
        "##LASTX=1011\n"
        "##NPOINTS=12\n"
        "##XYDATA=(X++(Y..Y))\n"
        "1000 A J J %T J J J\n"
        "1007 F jV\n"
        "##END=\n"
        "##TITLE=Block 2 Micrometers Transmittance\n"
        "##JCAMP-DX=4.24\n"
        "##DATA TYPE=INFRARED SPECTRUM\n"
        "##XUNITS=MICROMETERS\n"
        "##YUNITS=TRANSMITTANCE\n"
        "##XFACTOR=1.0\n"
        "##YFACTOR=0.01\n"
        "##FIRSTX=2.5\n"
        "##LASTX=13.5\n"
        "##NPOINTS=12\n"
        "##XYDATA=(X++(Y..Y))\n"
        "2.5 90+85+80+75+70+65\n"
        "8.5 60+65+70+75+80+85\n"
        "##END=\n"
        "##END=\n"
    )
    p = tmp_path / "compound.jdx"
    p.write_text(jdx, encoding="ascii")
    col = load_spectrum_collection(p, grid_step_cm1=None, auto_denoise=False, suppress_water_vapor=False)
    assert len(col) == 2

    sp1 = col[0]
    expected_y1 = np.array([0.1, 0.2, 0.3, 0.3, 0.3, 0.4, 0.5, 0.6, 0.5, 0.4, 0.3, 0.2])
    np.testing.assert_allclose(sp1.raw_wavenumbers, np.arange(1000.0, 1012.0), atol=1e-6)
    np.testing.assert_allclose(sp1.raw_absorbance, expected_y1, atol=1e-6)

    sp2 = col[1]
    # 2.5..13.5 um -> 4000..740.74 cm^-1 (sorted ascending)
    assert sp2.raw_wavenumbers[0] == pytest.approx(10000.0 / 13.5, rel=1e-4)
    assert sp2.raw_wavenumbers[-1] == pytest.approx(10000.0 / 2.5, rel=1e-4)
    # 0.60..0.90 fraction transmittance -> -log10(T)
    assert sp2.source_unit == "TR_FRACTION"
    assert sp2.raw_absorbance.min() == pytest.approx(-np.log10(0.90), abs=1e-4)


def test_jcamp_dx_refuses_truncation_missing_end(tmp_path: Path) -> None:
    trunc = (
        "##TITLE=Truncated\n"
        "##JCAMP-DX=4.24\n"
        "##XUNITS=1/CM\n"
        "##YUNITS=ABSORBANCE\n"
        "##FIRSTX=1000\n"
        "##LASTX=1020\n"
        "##NPOINTS=20\n"
        "##XYDATA=(X++(Y..Y))\n"
        "1000 0.1 0.2 0.3\n"
    )
    p = tmp_path / "trunc.jdx"
    p.write_text(trunc, encoding="ascii")
    with pytest.raises(ValueError):
        load_spectrum_collection(p)


# ---------------------------------------------------------------------------
# 2. GRAMS .spc tests (LOG_1_R preservation, 0x4D exponent inheritance, truncation/0xFF refusal)
# ---------------------------------------------------------------------------


def test_grams_spc_log1r_and_corrupt_refusal() -> None:
    wn = np.linspace(4000.0, 500.0, 64)
    y = 0.05 + 0.4 * np.exp(-((wn - 1700.0) / 50.0) ** 2)
    raw = bytearray(encode_grams_spc_bytes(wn, y, fytype=10))  # fytype=10 -> LOG_1_R
    parsed = parse_grams_spc_bytes(bytes(raw), "log1r.spc")
    assert len(parsed) == 1
    assert parsed[0].y_scale == "LOG_1_R"
    np.testing.assert_allclose(parsed[0].intensity, y, atol=1e-4)

    # Corrupt with 0xFF bytes in numeric payload -> must refuse
    corrupt = bytearray(raw)
    y_off = 512 + 32 + 32
    corrupt[y_off : y_off + 64] = b"\xff" * 64
    with pytest.raises(ValueError):
        parse_grams_spc_bytes(bytes(corrupt), "corrupt.spc")

    # Truncate -> must refuse
    with pytest.raises(ValueError):
        parse_grams_spc_bytes(bytes(raw[: len(raw) // 2]), "trunc.spc")


def test_grams_spc_old_0x4d_exponent_inheritance() -> None:
    wn = np.linspace(4000.0, 500.0, 32)
    y1 = 0.2 + 0.3 * np.exp(-((wn - 1600.0) / 80.0) ** 2)
    y2 = 0.1 + 0.5 * np.exp(-((wn - 1400.0) / 80.0) ** 2)
    # Build minimal old 0x4D multi-subfile (224-byte header, 2 subfiles, sub_flgs=0 inherits main fexp=1)
    hdr = bytearray(224)
    hdr[0] = 0x04  # TMULTI
    hdr[1] = 0x4D  # old format
    hdr[2] = 1     # fexp = 1 (signed byte in 0x4D)
    struct.pack_into("<f", hdr, 4, float(wn.size))
    struct.pack_into("<f", hdr, 8, float(wn[0]))
    struct.pack_into("<f", hdr, 12, float(wn[-1]))
    hdr[16] = 1  # cm-1
    hdr[17] = 2  # AB
    scale = 2.0 ** (1 - 32)
    def _enc_0x4d(vals: np.ndarray) -> bytes:
        i32 = np.round(vals / scale).astype("<i4")
        u16 = i32.view("<u2").reshape(-1, 2)
        return np.ascontiguousarray(u16[:, ::-1]).tobytes()
    sub1_y = _enc_0x4d(y1)
    sub2_y = _enc_0x4d(y2)
    # In 0x4D, first subfile follows header directly (no subhdr) or has 32-byte subhdr for subfile 2
    subhdr2 = bytearray(32)
    subhdr2[0] = 0x00  # sub_flgs=0 -> MUST inherit main fexp=1, even if subhdr2[1] == 0
    subhdr2[1] = 0
    # 0x4D layout has 32-byte subheader before subfile 2 when TMULTI is set; test subfile 1 + subfile 2
    subhdr1 = bytearray(32)
    raw = bytes(hdr) + bytes(subhdr1) + sub1_y + bytes(subhdr2) + sub2_y
    parsed = parse_grams_spc_bytes(raw, "old_multi.spc")
    assert len(parsed) == 2
    np.testing.assert_allclose(parsed[0].intensity, y1, atol=1e-4)
    np.testing.assert_allclose(parsed[1].intensity, y2, atol=1e-4)


# ---------------------------------------------------------------------------
# 3. Thermo OMNIC & Tabular CSV tests
# ---------------------------------------------------------------------------


def test_thermo_spa_units_and_truncation_refusal() -> None:
    wn = np.linspace(4000.0, 500.0, 64)
    y = 0.05 + 0.5 * np.exp(-((wn - 1650.0) / 40.0) ** 2)
    raw = encode_thermo_spa_bytes(wn, y, y_unit_code=0x11)
    parsed = parse_thermo_spa_bytes(raw, "ok.spa")
    assert len(parsed) == 1
    assert parsed[0].y_scale == "AB"

    # Truncated .spa must raise ValueError
    with pytest.raises(ValueError):
        parse_thermo_spa_bytes(raw[: len(raw) // 2], "trunc.spa")

    # NaN in float32 payload must raise ValueError
    y_nan = y.copy()
    y_nan[10] = np.nan
    raw_nan = encode_thermo_spa_bytes(wn, y_nan, y_unit_code=0x11)
    with pytest.raises(ValueError):
        parse_thermo_spa_bytes(raw_nan, "nan.spa")


def test_tabular_csv_au_transmittance_and_corrupt_refusal() -> None:
    wn = np.linspace(4000.0, 500.0, 100)
    # %T spectrum labeled with ambiguous "Intensity (a.u.)"
    y_t = 95.0 - 40.0 * np.exp(-((wn - 1720.0) / 30.0) ** 2)
    csv_t = "Wavenumber (cm-1),Intensity (a.u.)\n" + "\n".join(f"{x:.2f},{v:.4f}" for x, v in zip(wn, y_t)) + "\n"
    res = parse_tabular_spectrum_bytes(csv_t.encode("utf-8"), "phbv.csv")
    assert res[0].y_scale == "TR_PERCENT"

    # True AB spectrum labeled "Intensity (a.u.)" remains AB
    y_ab = 0.02 + 0.6 * np.exp(-((wn - 1720.0) / 30.0) ** 2)
    csv_ab = "Wavenumber (cm-1),Intensity (a.u.)\n" + "\n".join(f"{x:.2f},{v:.4f}" for x, v in zip(wn, y_ab)) + "\n"
    res_ab = parse_tabular_spectrum_bytes(csv_ab.encode("utf-8"), "ab.csv")
    assert res_ab[0].y_scale == "AB"

    # Embedded NUL past 1024 bytes -> refuse
    with pytest.raises(ValueError):
        parse_tabular_spectrum_bytes(csv_ab.encode("utf-8") + b"\x00", "nul.csv")

    # NaN row -> refuse
    csv_nan = csv_ab + "490.00,NaN\n"
    with pytest.raises(ValueError):
        parse_tabular_spectrum_bytes(csv_nan.encode("utf-8"), "nan.csv")

    # Trailing garbage -> refuse
    csv_garb = csv_ab + "CORRUPTED_NON_NUMERIC_TAIL\n"
    with pytest.raises(ValueError):
        parse_tabular_spectrum_bytes(csv_garb.encode("utf-8"), "garb.csv")


# ---------------------------------------------------------------------------
# 4. PerkinElmer binary PEPE .sp (35698..35714) & .fsm (5100..5105)
# ---------------------------------------------------------------------------


def test_perkinelmer_pepe_spectrum10_and_spotlight_reflectance() -> None:
    wn = np.linspace(4000.0, 750.0, 64)
    y_pct = 96.0 - 15.0 * np.exp(-((wn - 1650.0) / 40.0) ** 2)

    def _blk(bid: int, payload: bytes) -> bytes:
        return struct.pack("<Hi", bid, len(payload)) + payload

    # Build Spectrum 10 / Spotlight PEPE container (120) with 35698..35714 + Frontier off-by-4 35714/35715 tail
    inner = bytearray()
    inner.extend(_blk(35711, b"Spotlight 400s Ratio (%R) MCT Array"))
    inner.extend(_blk(35698, struct.pack("<Hdd", 29981, float(wn[0]), float(wn[-1]))))
    inner.extend(_blk(35700, struct.pack("<Hd", 29979, float(wn[1] - wn[0]))))
    inner.extend(_blk(35701, struct.pack("<HI", 29995, int(wn.size))))
    inner.extend(_blk(35703, struct.pack("<HH", 29987, 4) + b"cm-1"))
    inner.extend(_blk(35704, struct.pack("<HH", 29987, 2) + b"%T"))
    inner.extend(_blk(35713, struct.pack("<HH", 29987, 7) + b"Spot_01"))
    yb = y_pct.astype("<f8").tobytes()
    inner.extend(_blk(35708, struct.pack("<Hi", 29974, len(yb)) + yb))
    # Simulate Frontier 35714 + 8-byte 35715 tail before container_end
    inner.extend(_blk(35714, b"Scan Range\x83\x8b\x0a\x00"))
    inner.extend(b"\x00\x00\x12u\x00\x00\x00\x00")

    raw = (
        b"PEPE"
        + b"2D constant interval DataSet file".ljust(40, b"\x00")
        + _blk(120, bytes(inner))
        + _blk(35716, b"")
    )
    parsed = parse_perkinelmer_sp_bytes(raw, "spotlight.sp")
    assert len(parsed) == 1
    assert parsed[0].y_scale == "REFLECTANCE"
    assert parsed[0].title == "Spot_01"
    np.testing.assert_allclose(parsed[0].wavenumbers, wn, atol=1e-6)
    np.testing.assert_allclose(parsed[0].intensity, y_pct, atol=1e-6)

    # Truncated PEPE must refuse
    with pytest.raises(ValueError):
        parse_perkinelmer_sp_bytes(raw[:-20], "trunc.sp")

    # Legacy synthetic encoder still works identically
    syn = encode_perkinelmer_sp_bytes(wn, 0.2 * np.ones_like(wn))
    assert len(parse_perkinelmer_sp_bytes(syn, "syn.sp")) == 1


def test_perkinelmer_fsm_4d_cube_and_truncation_refusal() -> None:
    nx, ny, nz = 2, 2, 32
    wn = np.linspace(4000.0, 750.0, nz)
    pixels = [
        (92.0 - (idx + 1) * 3.0 * np.exp(-((wn - 1600.0) / 80.0) ** 2)).astype("<f4")
        for idx in range(nx * ny)
    ]

    def _blk(bid: int, payload: bytes) -> bytes:
        return struct.pack("<Hi", bid, len(payload)) + payload

    name = b"Image"
    b5100 = (
        struct.pack("<h", len(name))
        + name
        + struct.pack(
            "<ddddddddddiii",
            50.0, 50.0, float(wn[1] - wn[0]), float(wn[0]), float(wn[-1]),
            0.0, 0.0, 0.0, 0.0, 4000.0,
            nx, ny, nz,
        )
    )
    raw = bytearray(b"PEPE" + b"DataSet - 4DConst3DInterval".ljust(40, b"\x00"))
    raw.extend(_blk(5100, b5100))
    raw.extend(_blk(5104, b"Spotlight 400s Ratio (%R) cm-1"))
    for p_arr in pixels:
        raw.extend(_blk(5105, p_arr.tobytes()))

    parsed = parse_perkinelmer_sp_bytes(bytes(raw), "cube.fsm")
    assert len(parsed) == 4
    assert parsed[0].y_scale == "REFLECTANCE"
    np.testing.assert_allclose(parsed[3].intensity, pixels[3].astype(np.float64), atol=1e-5)

    # Missing last pixel -> must refuse
    with pytest.raises(ValueError):
        parse_perkinelmer_sp_bytes(bytes(raw[: -(6 + 4 * nz)]), "trunc.fsm")


# ---------------------------------------------------------------------------
# 5. JASCO .jws tests (modern R2.0.0 & legacy OLE2 512B/4096B + single-beam refusal)
# ---------------------------------------------------------------------------


def test_jasco_jws_modern_r2_and_legacy_ole2(tmp_path: Path) -> None:
    wn = np.linspace(400.0, 4000.0, 64)
    y_ab = 0.05 + 0.6 * np.exp(-((wn - 1715.0) / 35.0) ** 2)
    y_tr = 95.0 - 50.0 * np.exp(-((wn - 1715.0) / 35.0) ** 2)

    # Modern R2.0.0 flat binary
    raw_r2 = _build_jasco_r2(wn, y_ab, ymode=0x03)
    p_r2 = tmp_path / "modern.jws"
    p_r2.write_bytes(raw_r2)
    sp_r2 = load_opus_file(p_r2, grid_step_cm1=None, auto_denoise=False, suppress_water_vapor=False)
    assert sp_r2.source_unit == "AB"
    np.testing.assert_allclose(sp_r2.raw_absorbance, y_ab, atol=1e-5)

    # Legacy OLE2 v3 (512B sector) and v4 (4096B sector)
    for shift in (9, 12):
        raw_ole = _build_jasco_ole2(wn, y_tr, ycode=0x00, sector_shift=shift)
        res = parse_jasco_jws_bytes(raw_ole, f"legacy_{1 << shift}.jws")
        assert len(res) == 1
        assert res[0].y_scale == "TR_PERCENT"
        np.testing.assert_allclose(res[0].intensity, y_tr, atol=1e-4)

    # Single-beam Y-mode (0x08) must be explicitly refused in both formats
    with pytest.raises(ValueError):
        parse_jasco_jws_bytes(_build_jasco_r2(wn, y_ab, ymode=0x08), "sb_r2.jws")
    with pytest.raises(ValueError):
        parse_jasco_jws_bytes(_build_jasco_ole2(wn, y_ab, ycode=0x08), "sb_ole.jws")

    # Truncated R2 & unaligned OLE2 must refuse
    with pytest.raises(ValueError):
        parse_jasco_jws_bytes(raw_r2[:-12], "trunc_r2.jws")
    with pytest.raises(ValueError):
        parse_jasco_jws_bytes(_build_jasco_ole2(wn, y_tr)[:-17], "trunc_ole.jws")


# ---------------------------------------------------------------------------
# 6. Agilent/Varian FPA .seq & .dmt tests (single tile, mosaic .dmd stitching, corruption refusal)
# ---------------------------------------------------------------------------


def test_agilent_fpa_seq_and_dmt_mosaic_stitching(tmp_path: Path) -> None:
    step_wn = 15.42773819
    start_idx = 129
    nb = 9
    wn = (start_idx + np.arange(nb, dtype=np.float64)) * step_wn

    # 1. Single-tile .seq + .bsp + .dat + .hdr (2x2x9)
    rng = np.random.default_rng(42)
    cube_seq = (0.2 + 0.5 * rng.random((2, 2, nb))).astype(np.float32)
    seq_dir = tmp_path / "seq_case"
    seq_dir.mkdir()
    (seq_dir / "sample.seq").write_bytes(_build_agilent_cube_bin(cube_seq))
    (seq_dir / "sample.bsp").write_bytes(_build_agilent_ole2_meta(step_wn, start_idx, nb, "Absorbance"))
    (seq_dir / "sample.dat").write_bytes(_build_agilent_cube_bin(cube_seq))
    wl_str = ", ".join(f"{x:.5f}" for x in wn)
    (seq_dir / "sample.hdr").write_text(
        f"ENVI\nsamples = 2\nlines = 2\nbands = {nb}\nheader offset = 1020\ndata type = 4\ninterleave = bsq\nwavelength = {{{wl_str}}}\n",
        encoding="ascii",
    )

    col_seq = load_spectrum_collection(seq_dir / "sample.seq")
    assert len(col_seq) == 4
    assert col_seq[0].raw_wavenumbers.size == nb
    np.testing.assert_allclose(col_seq[0].raw_wavenumbers, wn, atol=1e-4)
    np.testing.assert_allclose(col_seq[0].raw_absorbance, cube_seq[0, 0], atol=1e-5)
    np.testing.assert_allclose(col_seq[3].raw_absorbance, cube_seq[1, 1], atol=1e-5)

    # 2. Mosaic .dmt + two .dmd tiles (WITHOUT .dat) must match full .dat bit-for-bit
    tile0 = (0.1 + 0.4 * rng.random((2, 2, nb))).astype(np.float32)
    tile1 = (0.3 + 0.4 * rng.random((2, 2, nb))).astype(np.float32)
    full_mosaic = np.concatenate([tile0, tile1], axis=0)  # (4, 2, nb)

    mos_dir = tmp_path / "mosaic_case"
    mos_dir.mkdir()
    (mos_dir / "tile_map.dmt").write_bytes(_build_agilent_ole2_meta(step_wn, start_idx, nb, "Absorbance"))
    (mos_dir / "tile_map_0000_0000.dmd").write_bytes(_build_agilent_cube_bin(tile0))
    (mos_dir / "tile_map_0000_0001.dmd").write_bytes(_build_agilent_cube_bin(tile1))

    res_dmd = parse_agilent_fpa_file(mos_dir / "tile_map.dmt")
    assert len(res_dmd) == 8
    stacked = np.stack([r.intensity for r in res_dmd], axis=0).reshape((4, 2, nb))
    np.testing.assert_allclose(stacked, full_mosaic, atol=1e-6)

    # If a corrupted/truncated .dat exists alongside valid .dmd tiles, MUST refuse (no silent fallback)
    (mos_dir / "Tile_Map.dat").write_bytes(_build_agilent_cube_bin(full_mosaic)[:-20])
    with pytest.raises(ValueError):
        parse_agilent_fpa_file(mos_dir / "tile_map.dmt")

    # Truncated primary .seq must refuse even when .dat is intact
    (seq_dir / "sample.seq").write_bytes(_build_agilent_cube_bin(cube_seq)[:-16])
    with pytest.raises(ValueError):
        parse_agilent_fpa_file(seq_dir / "sample.seq")


# ---------------------------------------------------------------------------
# 7. Bruker OPUS RFL block (0x30) & NaN refusal
# ---------------------------------------------------------------------------


def test_opus_reflectance_code3_and_nan_refusal() -> None:
    wn = np.linspace(4000.0, 400.0, 32)
    y = 85.0 - 20.0 * np.exp(-((wn - 1600.0) / 60.0) ** 2)

    def _build_opus(y_vals: np.ndarray, *, code3: int = 0x30) -> bytes:
        # Minimal OPUS file: 24-byte header + 2 directory entries (data + dstat param block)
        npt = int(y_vals.size)
        # Param block: NPT (int32), FXV (float64), LXV (float64), END
        pblk = bytearray()
        pblk += b"NPT\x00" + struct.pack("<HH", 0, 2) + struct.pack("<i", npt)
        pblk += b"FXV\x00" + struct.pack("<HH", 1, 4) + struct.pack("<d", float(wn[0]))
        pblk += b"LXV\x00" + struct.pack("<HH", 1, 4) + struct.pack("<d", float(wn[-1]))
        pblk += b"END\x00\x00\x00\x00\x00"
        dblk = np.asarray(y_vals, dtype="<f4").tobytes()

        hdr_size = 24
        dir_entries_n = 2
        dir_size = dir_entries_n * 12
        off_data = hdr_size + dir_size
        off_param = off_data + len(dblk)

        # OPUS block type word: byte0=0, byte1=code3|(0x07 for data, 0x1F for data-param), byte2=0, byte3=0
        # Actually in vendor_io.py: b0 = raw[off], b1 = raw[off+1] -> btype = <I:
        # Let's match vendor_io.py's exact bit layout: c0=btype&3, c1=(btype>>2)&3, c2=(btype>>4)&3, c3=(btype>>10)&0x3F
        # Data block: c0=3 (data), c1=1 (AB/RFL/etc? Wait: c2=1 data, c3=0x30>>2? Let's verify via b1=(0x30|0x07)?)
        # Wait: in OPUS, byte1 bits 0..1 = type (3=data, 7=param? No: (btype>>4)&0xFF or b1):
        # Use direct byte construction matching parse_opus_collection_pure_python_bytes:
        # data block: b0=0x0F (c0=3,c1=3), b1=code3|0x04? Wait: let's encode cleanly using standard OPUS constants:
        # In OPUS: byte0 = 0x0F (data) or 0x1F (data status param); byte1 = code3 (0x10=AB, 0x14=TR, 0x30=RFL).
        hdr = bytearray(hdr_size)
        hdr[0:4] = b"\x0a\x0a\xfe\xfe"
        struct.pack_into("<I", hdr, 12, hdr_size)       # dir_ptr
        struct.pack_into("<I", hdr, 16, dir_entries_n)  # max_dir
        struct.pack_into("<I", hdr, 20, dir_entries_n)  # cur_dir

        d_ent1 = struct.pack("<BBHII", 0x0F, code3, 0, len(dblk) // 4, off_data)
        d_ent2 = struct.pack("<BBHII", 0x1F, code3, 0, len(pblk) // 4, off_param)
        return bytes(hdr) + d_ent1 + d_ent2 + dblk + bytes(pblk)

    raw_rfl = _build_opus(y, code3=0x30)
    res = parse_opus_collection_pure_python_bytes(raw_rfl, "rfl.0")
    assert len(res) == 1
    assert res[0].y_scale == "REFLECTANCE"
    np.testing.assert_allclose(res[0].intensity, y, atol=1e-4)

    # NaN in OPUS payload must refuse
    y_nan = y.copy()
    y_nan[5] = np.nan
    with pytest.raises(ValueError):
        parse_opus_collection_pure_python_bytes(_build_opus(y_nan, code3=0x30), "nan.0")


# ---------------------------------------------------------------------------
# Round 2 tests: spectral-shape AB/TR/AMBIGUOUS, PEPE 35714/35715, Agilent FPA
# zero-header .dmd/.dat, JASCO LOCALE 1040 + footer, GRAMS TALABS, 2-block JDX
# ---------------------------------------------------------------------------


def _synthetic_ftir_peaks(wn: np.ndarray) -> np.ndarray:
    """Smooth multi-band synthetic FTIR absorbance profile."""
    bands = [
        (1720.0, 0.75, 25.0),
        (1455.0, 0.38, 22.0),
        (1240.0, 0.58, 30.0),
        (1100.0, 0.42, 24.0),
        (2920.0, 0.48, 35.0),
    ]
    out = np.zeros_like(wn, dtype=np.float64)
    for c, h, w in bands:
        out += h * np.exp(-0.5 * ((wn - c) / w) ** 2)
    return out


def test_r2_detect_y_scale_physics_and_ambiguous_refusal(tmp_path: Path):
    """Headerless AB/TR_FRACTION/TR_PERCENT must separate by shape; ambiguous curves must refuse."""
    wn = np.linspace(400.0, 4000.0, 1801)
    pks = _synthetic_ftir_peaks(wn)

    # Clear headerless Absorbance (normal, thin film, thick, broad+sloped)
    assert detect_y_scale(0.01 + pks, "", wavenumbers=wn) == "AB"
    assert detect_y_scale(0.002 + 0.06 * pks, "", wavenumbers=wn) == "AB"
    assert detect_y_scale(0.02 + 2.8 * pks, "", wavenumbers=wn) == "AB"
    assert detect_y_scale(
        0.04 + 0.06 * (wn - 400.0) / 3600.0 + pks + 0.35 * np.exp(-0.5 * ((wn - 3350.0) / 180.0) ** 2),
        "",
        wavenumbers=wn,
    ) == "AB"

    # Clear headerless TR_FRACTION (including broad-band transmittance with upper_frac ~ 0.27)
    tr_frac = 0.995 * (10.0 ** (-0.65 * pks - 0.28 * np.exp(-0.5 * ((wn - 3350.0) / 240.0) ** 2)))
    assert detect_y_scale(tr_frac, "", wavenumbers=wn) == "TR_FRACTION"

    # Clear headerless TR_PERCENT (high baseline & low-baseline KBr pellet)
    assert detect_y_scale(98.5 * (10.0 ** (-pks)), "", wavenumbers=wn) == "TR_PERCENT"
    assert detect_y_scale(48.0 * (10.0 ** (-0.5 * pks)), "", wavenumbers=wn) == "TR_PERCENT"

    # Generic "Intensity (a.u.)" label must fall through to physics, not force AB
    assert detect_y_scale(tr_frac, "Intensity (a.u.)", wavenumbers=wn) == "TR_FRACTION"

    # Ambiguous headerless signals must NEVER silently default to AB
    ambiguous_cases = [
        np.full_like(wn, 0.85),                    # flat non-zero line
        np.full_like(wn, 50.0),                    # flat mid-%T line
        0.70 + 0.20 * np.sin(wn / 80.0),           # symmetric oscillation in [0.5, 0.9]
        60.0 + 25.0 * np.sin(wn / 80.0),           # symmetric oscillation in [35, 85]
        40.0 + 50.0 * pks,                         # upward peaks floating in %T range
        0.45 - 0.35 * pks,                         # downward peaks with low ceiling
        0.55 + 0.40 * pks,                         # floating high-offset curve in [0.55, 0.95]
    ]
    for y_amb in ambiguous_cases:
        assert detect_y_scale(y_amb, "", wavenumbers=wn) == "AMBIGUOUS"
        with pytest.raises(ValueError, match="Ambiguous Y-axis unit"):
            convert_y_to_absorbance(y_amb, "AMBIGUOUS")

    # End-to-end load_spectrum_collection refusal on ambiguous headerless CSV
    amb_csv = tmp_path / "ambiguous_no_header.csv"
    amb_csv.write_text(
        "\n".join(f"{x:.2f},{v:.6f}" for x, v in zip(wn, 0.70 + 0.20 * np.sin(wn / 80.0))),
        encoding="utf-8",
    )
    with pytest.raises(ValueError):
        load_spectrum_collection(amb_csv)

    # Filename/title containing "ABS" must NEVER leak into headerless transmittance classification
    dpt_path = tmp_path / "ABS_polymer_transmittance.dpt"
    dpt_path.write_text(
        "\n".join(f"{x:.4f},{v:.6f}" for x, v in zip(wn[::-1], tr_frac[::-1])),
        encoding="utf-8",
    )
    sps = load_spectrum_collection(dpt_path)
    assert len(sps) == 1
    assert sps[0].source_unit == "TR_FRACTION"


def test_r2_pepe_35714_35715_overcount_and_truncation():
    """PerkinElmer PEPE 35714->35715 +4-byte length over-count must decode cleanly and refuse truncation."""
    wn = np.linspace(4000.0, 650.0, 64)
    y = 0.02 + _synthetic_ftir_peaks(wn)

    def _blk(bid: int, payload: bytes, *, extra_len: int = 0) -> bytes:
        return struct.pack("<Hi", bid, len(payload) + extra_len) + payload

    # Build inner member blocks matching Spectrum 10 / Frontier layout
    b_range = _blk(35698, b"\x1du" + struct.pack("<dd", float(wn[0]), float(wn[-1])))
    b_dx = _blk(35700, b"\x1bu" + struct.pack("<d", float(wn[1] - wn[0])))
    b_npt = _blk(35701, b"+u" + struct.pack("<I", wn.size))
    b_xu = _blk(35703, b"#u" + struct.pack("<H", 4) + b"cm-1")
    b_yu = _blk(35704, b"#u" + struct.pack("<H", 1) + b"A")
    y_bytes = y.astype("<f8").tobytes()
    b_data = _blk(35708, struct.pack("<Hi", 29974, len(y_bytes)) + y_bytes)

    # Both 35714 and 35715 over-count their declared length by +4 bytes (Frontier/Spectrum 10 firmware quirk)
    p35714 = b"\x13u" + b"Fabricante_meta_payload_example"
    p35715 = b"\x12u" + struct.pack("<I", 12) + b"Vapor de agua extended metadata block" * 10
    b_35714 = _blk(35714, p35714, extra_len=4)
    b_35715 = _blk(35715, p35715, extra_len=4)

    container_payload = b_range + b_dx + b_npt + b_xu + b_yu + b_data + b_35714 + b_35715
    top_120 = struct.pack("<Hi", 120, len(container_payload)) + container_payload
    hdr = b"PEPE" + b"2D constant interval DataSet file".ljust(40, b"\x00")
    raw = hdr + top_120

    res = parse_perkinelmer_sp_bytes(raw, "frontier_35714.sp")
    assert len(res) == 1
    assert res[0].y_scale == "AB"
    np.testing.assert_allclose(res[0].intensity, y, atol=1e-9)

    # Truncating inside 35715 must still raise ValueError
    with pytest.raises(ValueError):
        parse_perkinelmer_sp_bytes(raw[:-20], "truncated_35715.sp")


def test_r2_agilent_fpa_zero_header_dmd_mosaic_and_dat_bsp(tmp_path: Path):
    """Agilent FPA zero-padded 1020-byte header .dmd mosaics and .dat+.bsp tiles must decode and refuse corruption."""
    nb = 16
    step_wn = 4.0
    start_idx = 250  # 1000..1060 cm^-1
    # Minimal OLE2 stream matching _parse_agilent_ole2_meta
    param_stream = bytearray(b"Data\x00\x00\x00\x00" + b"1.00" + b"\x00" * 12)
    param_stream += struct.pack("<d", step_wn)       # +16 from '1.00'
    param_stream += b"\x00" * 4                     # +24..28
    param_stream += struct.pack("<I", start_idx)     # +28
    param_stream += b"\x00" * 4                     # +32..36
    param_stream += struct.pack("<I", nb)            # +36
    param_stream += b"\x00Wavenumber\x00Absorbance\x00"
    ole_bytes = _build_ole2_cfbf({"0008E17C-5E29BD86": bytes(param_stream)})

    # 1. Single tile .dat + .bsp (4x4x16) with 1020-byte all-zero header
    rng = np.random.default_rng(42)
    cube_dat = (0.05 + rng.random((nb, 4, 4))).astype("<f4")
    dat_path = tmp_path / "sample_tile.dat"
    bsp_path = tmp_path / "sample_tile.bsp"
    bsp_path.write_bytes(ole_bytes)
    dat_path.write_bytes(b"\x00" * 1020 + cube_dat.tobytes())

    sps_dat = load_spectrum_collection(dat_path)
    assert len(sps_dat) == 16
    assert sps_dat[0].source_unit == "AB"
    assert sps_dat[0].metadata["FPA_SHAPE"] == [4, 4, nb]

    # Corrupted header magic bytes or all-zero payload must refuse
    bad_dat = tmp_path / "bad_tile.dat"
    (tmp_path / "bad_tile.bsp").write_bytes(ole_bytes)
    bad_dat.write_bytes(b"\x01" + b"\x00" * 1019 + cube_dat.tobytes())
    with pytest.raises(ValueError):
        parse_agilent_fpa_file(bad_dat)

    zero_dat = tmp_path / "zero_tile.dat"
    (tmp_path / "zero_tile.bsp").write_bytes(ole_bytes)
    zero_dat.write_bytes(b"\x00" * (1020 + cube_dat.nbytes))
    with pytest.raises(ValueError):
        parse_agilent_fpa_file(zero_dat)

    # 2. Mosaic .dmt + two 3x3x16 zero-header .dmd tiles (0000_0000 and 0001_0000) -> 3x6 = 18 pixels
    dmt_path = tmp_path / "sample_mosaic.dmt"
    dmt_path.write_bytes(ole_bytes)
    t0 = (0.10 + rng.random((nb, 3, 3))).astype("<f4")
    t1 = (0.20 + rng.random((nb, 3, 3))).astype("<f4")
    (tmp_path / "sample_mosaic_0000_0000.dmd").write_bytes(b"\x00" * 1020 + t0.tobytes())
    (tmp_path / "sample_mosaic_0001_0000.dmd").write_bytes(b"\x00" * 1020 + t1.tobytes())

    sps_mos = load_spectrum_collection(dmt_path)
    assert len(sps_mos) == 18
    assert sps_mos[0].metadata["FPA_SHAPE"] == [3, 6, nb]


def test_r2_jasco_ascii_locale_1040_and_extended_footer(tmp_path: Path):
    """JASCO ASCII with European decimal comma (LOCALE 1040), NPOINTS, and ##### Extended Information footer."""
    wn = np.linspace(500.0, 4000.0, 64)
    y = 0.02 + _synthetic_ftir_peaks(wn)
    rows = [f"{x:.4f}\t{v:.6f}".replace(".", ",") for x, v in zip(wn, y)]
    txt = "\n".join(
        [
            "TITLE\t",
            "DATA TYPE\tINFRARED SPECTRUM",
            "ORIGIN\tJASCO",
            "LOCALE\t1040",
            "XUNITS\t1/CM",
            "YUNITS\tABSORBANCE",
            f"NPOINTS\t{wn.size}",
            "XYDATA",
            *rows,
            "",
            "##### Extended Information",
            "[Measurement Information]",
            "Model name\tFT/IR-4X",
            "Accessory\tATR PRO",
            "Incident angle\t45 deg",
            "Accumulation\t64",
            "Resolution\t4 cm-1",
        ]
    )
    f_ok = tmp_path / "jasco_1040.txt"
    f_ok.write_text(txt, encoding="utf-8")
    sps = load_spectrum_collection(f_ok)
    assert len(sps) == 1
    assert sps[0].source_unit == "AB"
    assert sps[0].metadata.get("vendor") == "JASCO"
    assert sps[0].metadata.get("RES") == 4.0
    assert sps[0].metadata.get("SCANS") == 64

    # Truncated rows vs declared NPOINTS must refuse
    txt_trunc = "\n".join(
        [
            "ORIGIN\tJASCO",
            "LOCALE\t1040",
            "YUNITS\tABSORBANCE",
            f"NPOINTS\t{wn.size}",
            "XYDATA",
            *rows[:-5],
            "",
            "##### Extended Information",
        ]
    )
    with pytest.raises(ValueError, match="point count mismatch"):
        parse_tabular_spectrum_bytes(txt_trunc.encode("utf-8"), "jasco_trunc.txt")


def test_r2_grams_spc_talabs_and_interferogram_refusal():
    """GRAMS SPC 0x4B TALABS custom Y label should be honored when fytype=0; fytype=1 interferograms must refuse."""
    wn = np.linspace(400.0, 4000.0, 64)
    y = 95.0 * (10.0 ** (-_synthetic_ftir_peaks(wn)))
    raw = bytearray(encode_grams_spc_bytes(wn, y, fytype=0))
    # Set TALABS flag (0x20) and write custom X/Y/Z axis labels at fcatxt (offset 232..262)
    raw[0] |= 0x20
    raw[232:262] = b"cm-1\x00%T\x00\x00".ljust(30, b"\x00")
    res = parse_grams_spc_bytes(bytes(raw), "talabs.spc")
    assert len(res) == 1
    assert res[0].y_scale == "TR_PERCENT"

    # Interferogram (fytype=1) must be refused
    raw_ifg = encode_grams_spc_bytes(wn, y, fytype=1)
    with pytest.raises(ValueError, match="interferogram"):
        parse_grams_spc_bytes(raw_ifg, "ifg.spc")


def test_r2_jcamp_concatenated_two_blocks(tmp_path: Path):
    """Concatenated two-block JCAMP-DX (two independent ##TITLE=..##END= blocks) must yield 2 spectra."""
    wn = np.linspace(600.0, 4000.0, 35)
    y1 = 0.85 * (10.0 ** (-0.5 * _synthetic_ftir_peaks(wn)))
    y2 = 0.90 * (10.0 ** (-0.4 * _synthetic_ftir_peaks(wn)))

    def _mk_block(label: str, vals: np.ndarray) -> str:
        lines = [
            "##TITLE=Polymer Reference",
            "##JCAMP-DX=4.24",
            "##DATA TYPE=INFRARED SPECTRUM",
            "##XUNITS=1/CM",
            "##YUNITS=Reflectance",
            f"##YLABEL={label}",
            f"##FIRSTX={wn[0]:.2f}",
            f"##LASTX={wn[-1]:.2f}",
            f"##NPOINTS={wn.size}",
            "##XFACTOR=1.0",
            "##YFACTOR=1.0",
            "##XYDATA=(X++(Y..Y))",
        ]
        for x, v in zip(wn, vals):
            lines.append(f"{x:.2f} {v:.6f}")
        lines.append("##END=")
        return "\n".join(lines)

    jdx_path = tmp_path / "two_block_reflectance.jdx"
    jdx_path.write_text(
        _mk_block("Diffuse-only reflectance", y1) + "\n" + _mk_block("Hemispherical reflectance", y2) + "\n",
        encoding="utf-8",
    )
    sps = load_spectrum_collection(jdx_path)
    assert len(sps) == 2
    assert all(sp.source_unit == "REFLECTANCE" for sp in sps)
