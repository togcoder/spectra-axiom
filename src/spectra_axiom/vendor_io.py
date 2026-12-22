"""Zero-dependency multi-vendor FTIR binary & tabular spectrum decoders (North Star Destination I).

Supports 100% offline, memory-bounded decoding (<= 2x file size, strict offset bounds) for:
  1. Thermo OMNIC binary `.spa` (single spectrum) and `.spg` (multi-spectrum group)
  2. Galactic / Agilent / Thermo GRAMS `.spc` (new 0x4B LE & old 0x4D; IEEE-754 float32 &
     fixed-point int32/int16 exponent scaling; uniform & non-uniform TXYXYS/TXVALS; multi-subfile)
  3. PerkinElmer `.sp` (binary `PEPE` block stream & ASCII `#DATA` format)
  4. Shimadzu / JASCO / generic multi-column `.csv` / `.tsv` / `.txt` / `.asc` / `.dpt`
  5. Pure-Python zero-dependency Bruker OPUS binary fallback (when `brukeropus` is absent)
"""

from __future__ import annotations

from dataclasses import dataclass, field
import re
import struct
from typing import Any

import numpy as np

MAX_VENDOR_POINTS = 500_000
MAX_COLLECTION_SPECTRA = 512

# Thermo OMNIC Y-axis unit codes
_SPA_Y_UNIT_MAP: dict[int, str] = {
    0x0F: "TR_PERCENT",
    0x10: "AB",
    0x11: "KM",
    0x12: "LOG_1_R",
    0x16: "REFLECTANCE",
    0x1A: "TR_FRACTION",
}

# GRAMS SPC fytype codes (Galactic SPC spec)
_SPC_Y_TYPE_MAP: dict[int, str] = {
    0: "AB",           # Arbitrary / default absorbance
    1: "INTERFEROGRAM",
    2: "AB",           # Absorbance
    3: "KM",           # Kubelka-Munk
    4: "TR_PERCENT",   # Trace / Transmittance %
    5: "TR_PERCENT",   # % Transmittance
    6: "REFLECTANCE",  # % Reflectance
    7: "LOG_1_R",      # Log(1/R)
    8: "AB",
    9: "TR_FRACTION",
    10: "TR_PERCENT",
    11: "REFLECTANCE",
    12: "KM",
    13: "AB",
}


@dataclass
class RawVendorSpectrum:
    """Decoded raw spectrum prior to Stage-1 conditioning."""

    wavenumbers: np.ndarray
    intensity: np.ndarray
    y_scale: str  # "AB" | "TR_PERCENT" | "TR_FRACTION" | "KM" | "REFLECTANCE" | "LOG_1_R"
    vendor_format: str
    title: str = ""
    metadata: dict[str, Any] = field(default_factory=dict)


def detect_y_scale(values: np.ndarray, unit_hint: str = "") -> str:
    """Detect whether raw spectral intensity is Absorbance, %T, fraction T, Kubelka-Munk, or Reflectance."""
    hint = (unit_hint or "").strip().upper()
    if any(k in hint for k in ("KUBELKA", "K-M", "KM", "K/S")):
        return "KM"
    if "LOG(1/R" in hint or "LOG1R" in hint:
        return "LOG_1_R"
    if "REFLECT" in hint or hint in ("%R", "R%", "REFL"):
        return "REFLECTANCE"
    if "TRANSMIT" in hint or hint in ("%T", "T%", "T", "TR", "TR_PERCENT", "TRANS"):
        finite = values[np.isfinite(values)]
        if finite.size > 0 and float(np.percentile(finite, 95)) <= 1.5:
            return "TR_FRACTION"
        return "TR_PERCENT"
    if any(k in hint for k in ("ABSORB", "ABS", "AB", "A.U.")):
        return "AB"

    # Data-driven fallback when file omits Y-unit header
    finite = values[np.isfinite(values)]
    if finite.size < 10:
        return "AB"
    p05, p50, p95, vmax = np.percentile(finite, [5, 50, 95, 100])
    vmin = float(np.min(finite))
    # Classic %T spectrum: baseline near 80-100%, downward peaks >= 0
    if vmin >= -5.0 and p50 >= 25.0 and p95 <= 115.0 and vmax <= 125.0:
        return "TR_PERCENT"
    # Classic 0-1 transmittance fraction: baseline near 0.75-1.0, peaks dip below baseline
    if vmin >= -0.05 and p95 <= 1.15 and p50 >= 0.65 and (p95 - p50) < 0.25 * max(p95 - p05, 1e-6):
        return "TR_FRACTION"
    return "AB"


def convert_y_to_absorbance(values: np.ndarray, y_scale: str) -> tuple[np.ndarray, str]:
    """Convert raw vendor Y values into canonical absorbance-like positive peak scale."""
    arr = np.asarray(values, dtype=np.float64)
    sc = (y_scale or "AB").upper()
    if sc == "TR_PERCENT":
        frac = np.clip(arr / 100.0, 1e-6, None)
        return -np.log10(frac), "TR_PERCENT"
    if sc == "TR_FRACTION":
        frac = np.clip(arr, 1e-6, None)
        return -np.log10(frac), "TR_FRACTION"
    if sc == "REFLECTANCE":
        finite = arr[np.isfinite(arr)]
        p95 = float(np.percentile(finite, 95)) if finite.size else 1.0
        r_frac = np.clip(arr / 100.0 if p95 > 1.5 else arr, 1e-6, 1.0)
        return -np.log10(r_frac), "REFLECTANCE"
    if sc == "KM":
        # Kubelka-Munk f(R) is already linear in concentration with positive peaks
        return np.maximum(arr, 0.0), "KM"
    if sc == "LOG_1_R":
        return arr.copy(), "LOG_1_R"
    return arr.copy(), "AB"


def _clean_cstr(raw: bytes) -> str:
    data = raw.split(b"\x00", 1)[0].strip()
    if not data:
        return ""
    for enc in ("utf-8", "cp932", "latin-1"):
        try:
            return data.decode(enc).strip()
        except UnicodeDecodeError:
            continue
    return data.decode("latin-1", errors="ignore").strip()


# ---------------------------------------------------------------------------
# 1. Thermo OMNIC (.spa single spectrum & .spg multi-spectrum group)
# ---------------------------------------------------------------------------

def is_thermo_spa_or_spg(raw: bytes) -> bool:
    if len(raw) < 320:
        return False
    hdr = raw[:32]
    return hdr.startswith(b"Spectral Data File") or hdr.startswith(b"Spectral Group File")


def _parse_spa_header_block(blk: bytes) -> dict[str, Any]:
    """Decode Thermo OMNIC 0x02 spectral header block."""
    out: dict[str, Any] = {}
    if len(blk) < 28:
        return out
    # Standard OMNIC 0x02 layout:
    # +0: uint32 data_type, +4: uint32 n_points, +8: uint32 x_unit, +12: uint32 y_unit,
    # +16: float32 wn_first, +20: float32 wn_last, +24: float32 noise/gain, ...
    # +36: uint32 n_scans (if len >= 44), +40: float32 resolution (if len >= 44)
    _, n_pts, x_unit, y_unit = struct.unpack_from("<IIII", blk, 0)
    wn_first, wn_last = struct.unpack_from("<ff", blk, 16)
    # Some OMNIC versions store wn_first/wn_last at +16/+20; validate realistic FTIR range
    if not (10.0 <= wn_first <= 25000.0 and 10.0 <= wn_last <= 25000.0 and abs(wn_first - wn_last) > 5.0):
        # Fallback: check alternate offset +12/+16 if shifted
        if len(blk) >= 24:
            a1, a2 = struct.unpack_from("<ff", blk, 12)
            if 10.0 <= a1 <= 25000.0 and 10.0 <= a2 <= 25000.0 and abs(a1 - a2) > 5.0:
                wn_first, wn_last = a1, a2
    out["n_points"] = int(n_pts)
    out["x_unit_code"] = int(x_unit)
    out["y_unit_code"] = int(y_unit)
    out["y_scale_hint"] = _SPA_Y_UNIT_MAP.get(int(y_unit), "")
    out["wn_first"] = float(wn_first)
    out["wn_last"] = float(wn_last)
    if len(blk) >= 44:
        scans, res = struct.unpack_from("<If", blk, 36)
        if 1 <= scans <= 100000:
            out["SCANS"] = int(scans)
        if 0.05 <= res <= 64.0 and np.isfinite(res):
            out["RES"] = round(float(res), 3)
    return out


def parse_thermo_spa_bytes(raw: bytes, filename: str = "spectrum.spa") -> list[RawVendorSpectrum]:
    """Zero-dependency parser for Thermo OMNIC `.spa` and `.spg` binary files."""
    if not is_thermo_spa_or_spg(raw):
        raise ValueError(f"Not a valid Thermo OMNIC .spa/.spg file: {filename}")
    is_group = raw[:32].startswith(b"Spectral Group File")
    file_title = _clean_cstr(raw[30:286])

    # Number of directory sections is at offset 294 (uint16), table starts at offset 304 (16 bytes/entry)
    n_sections = struct.unpack_from("<H", raw, 294)[0]
    if n_sections == 0 or n_sections > 4096:
        raise ValueError(f"Invalid Thermo OMNIC section count ({n_sections}) in {filename}")

    sections: list[tuple[int, int, int]] = []
    pos = 304
    for _ in range(n_sections):
        if pos + 16 > len(raw):
            break
        key, offset, length = struct.unpack_from("<HII", raw, pos)
        if 0 < offset < len(raw) and length > 0 and offset + length <= len(raw):
            sections.append((int(key), int(offset), int(length)))
        pos += 16

    # Collect comments / instrument metadata across text sections (0x04, 0x1B, 0x1D)
    global_meta: dict[str, Any] = {
        "file": filename,
        "reader": "thermo_spg" if is_group else "thermo_spa",
        "vendor": "Thermo Fisher OMNIC",
    }
    if file_title:
        global_meta["SNM_DECODED"] = file_title
        global_meta["title"] = file_title

    for key, off, length in sections:
        if key in (0x04, 0x1B, 0x1D):
            txt = _clean_cstr(raw[off : off + min(length, 4096)])
            if txt:
                if key == 0x04:
                    global_meta.setdefault("COMMENTS", txt)
                else:
                    global_meta.setdefault("INS", txt)
                    if "ATR" in txt.upper():
                        global_meta.setdefault("ACC", txt)

    # Pair each 0x02 header block with its following 0x03 data block (supports both .spa and multi-spectrum .spg)
    headers_02 = [(off, ln) for k, off, ln in sections if k == 0x02]
    datas_03 = [(off, ln) for k, off, ln in sections if k == 0x03]
    if not datas_03:
        raise ValueError(f"No spectral data section (0x03) found in Thermo OMNIC file: {filename}")

    results: list[RawVendorSpectrum] = []
    n_pairs = min(len(datas_03), MAX_COLLECTION_SPECTRA)
    for idx in range(n_pairs):
        d_off, d_len = datas_03[idx]
        n_floats = d_len // 4
        if n_floats < 10 or n_floats > MAX_VENDOR_POINTS:
            continue
        y = np.frombuffer(raw, dtype="<f4", count=n_floats, offset=d_off).astype(np.float64)

        h_info: dict[str, Any] = {}
        if idx < len(headers_02):
            h_off, h_len = headers_02[idx]
            h_info = _parse_spa_header_block(raw[h_off : h_off + h_len])
        elif headers_02:
            h_off, h_len = headers_02[0]
            h_info = _parse_spa_header_block(raw[h_off : h_off + h_len])

        wn_first = h_info.get("wn_first", 4000.0)
        wn_last = h_info.get("wn_last", 400.0)
        n_pts = h_info.get("n_points", n_floats)
        if 10 <= n_pts <= n_floats:
            y = y[:n_pts]
        wn = np.linspace(float(wn_first), float(wn_last), y.size, dtype=np.float64)

        y_scale = detect_y_scale(y, h_info.get("y_scale_hint", ""))
        meta = dict(global_meta)
        meta["NPT"] = int(y.size)
        meta["FXV"] = round(float(wn[0]), 4)
        meta["LXV"] = round(float(wn[-1]), 4)
        meta["subfile_index"] = idx
        if "RES" in h_info:
            meta["RES"] = h_info["RES"]
        if "SCANS" in h_info:
            meta["SCANS"] = h_info["SCANS"]
        title = f"{file_title} #{idx + 1}" if (is_group and file_title) else (file_title or filename)
        meta["SNM_DECODED"] = title
        results.append(
            RawVendorSpectrum(
                wavenumbers=wn,
                intensity=y,
                y_scale=y_scale,
                vendor_format="thermo_spg" if is_group else "thermo_spa",
                title=title,
                metadata=meta,
            )
        )

    if not results:
        raise ValueError(f"Failed to extract any valid spectrum from {filename}")
    return results


# ---------------------------------------------------------------------------
# 2. Galactic / Agilent / Thermo GRAMS (.spc)
# ---------------------------------------------------------------------------

def is_grams_spc(raw: bytes) -> bool:
    if len(raw) < 256:
        return False
    fversn = raw[1]
    if fversn == 0x4B and len(raw) >= 544:
        fnpts = struct.unpack_from("<I", raw, 4)[0]
        ffirst, flast = struct.unpack_from("<dd", raw, 8)
        fnsub = struct.unpack_from("<I", raw, 24)[0]
        return (
            10 <= fnpts <= MAX_VENDOR_POINTS
            and 1 <= fnsub <= 10000
            and np.isfinite(ffirst)
            and np.isfinite(flast)
            and (abs(flast - ffirst) > 1.0 or bool(raw[0] & 0xC0))
        )
    if fversn == 0x4D and len(raw) >= 288:
        fnpts = struct.unpack_from("<I", raw, 4)[0]
        ffirst, flast = struct.unpack_from("<ff", raw, 8)
        return 10 <= fnpts <= MAX_VENDOR_POINTS and np.isfinite(ffirst) and np.isfinite(flast) and abs(flast - ffirst) > 1.0
    return False


def _decode_spc_y(buf: bytes, offset: int, n_pts: int, fexp: int, is_16bit: bool) -> tuple[np.ndarray, int]:
    """Decode GRAMS SPC Y array (IEEE-754 float32 or fixed-point int32/int16 exponent scaling)."""
    if fexp == -128:  # 0x80 signed -> IEEE 754 float32
        nbytes = n_pts * 4
        if offset + nbytes > len(buf):
            raise ValueError("Truncated SPC IEEE-754 float32 Y block.")
        y = np.frombuffer(buf, dtype="<f4", count=n_pts, offset=offset).astype(np.float64)
        return y, offset + nbytes
    if is_16bit:
        nbytes = n_pts * 2
        if offset + nbytes > len(buf):
            raise ValueError("Truncated SPC int16 Y block.")
        raw_i = np.frombuffer(buf, dtype="<i2", count=n_pts, offset=offset).astype(np.float64)
        return raw_i * (2.0 ** (float(fexp) - 16.0)), offset + nbytes
    nbytes = n_pts * 4
    if offset + nbytes > len(buf):
        raise ValueError("Truncated SPC int32 Y block.")
    raw_i = np.frombuffer(buf, dtype="<i4", count=n_pts, offset=offset).astype(np.float64)
    return raw_i * (2.0 ** (float(fexp) - 32.0)), offset + nbytes


def parse_grams_spc_bytes(raw: bytes, filename: str = "spectrum.spc") -> list[RawVendorSpectrum]:
    """Zero-dependency parser for Galactic/Agilent/Thermo GRAMS `.spc` (0x4B new & 0x4D old)."""
    if not is_grams_spc(raw):
        raise ValueError(f"Not a valid GRAMS .spc binary file: {filename}")

    ftflgs = raw[0]
    fversn = raw[1]
    is_16bit = bool(ftflgs & 0x01)
    has_txvals = bool(ftflgs & 0x80)
    has_txyxys = bool(ftflgs & 0x40)

    if fversn == 0x4B:
        # New 512-byte little-endian header
        fexper = raw[2]
        fexp = struct.unpack_from("<b", raw, 3)[0]
        fnpts = struct.unpack_from("<I", raw, 4)[0]
        ffirst, flast = struct.unpack_from("<dd", raw, 8)
        fnsub = max(1, struct.unpack_from("<I", raw, 24)[0])
        fxtype, fytype, _fztype = raw[28], raw[29], raw[30]
        fres_str = _clean_cstr(raw[36:45])
        fsource = _clean_cstr(raw[45:54])
        fmemo = _clean_cstr(raw[102:232])
        fcmnt = _clean_cstr(raw[232:262])
        pos = 512
    else:
        # Old 0x4D 256-byte header
        fexper = raw[2]
        fexp = struct.unpack_from("<b", raw, 3)[0]
        fnpts = struct.unpack_from("<I", raw, 4)[0]
        ffirst, flast = struct.unpack_from("<ff", raw, 8)
        fnsub = 1
        fxtype, fytype = raw[16], raw[17]
        fres_str = ""
        fsource = _clean_cstr(raw[32:48])
        fmemo = _clean_cstr(raw[48:178])
        fcmnt = ""
        pos = 256

    if fnpts < 10 or fnpts > MAX_VENDOR_POINTS:
        raise ValueError(f"Invalid SPC point count ({fnpts}) in {filename}")

    # Optional global X array when TXVALS is set and TXYXYS is NOT set
    global_x: np.ndarray | None = None
    if has_txvals and not has_txyxys:
        x_bytes = fnpts * 4
        if pos + x_bytes > len(raw):
            raise ValueError(f"Truncated SPC global X array in {filename}")
        global_x = np.frombuffer(raw, dtype="<f4", count=fnpts, offset=pos).astype(np.float64)
        pos += x_bytes

    y_hint = _SPC_Y_TYPE_MAP.get(int(fytype), "")
    base_meta: dict[str, Any] = {
        "file": filename,
        "reader": "grams_spc",
        "vendor": "Galactic/GRAMS SPC",
        "spc_version": f"0x{fversn:02X}",
        "spc_fexper": int(fexper),
        "spc_fxtype": int(fxtype),
        "spc_fytype": int(fytype),
    }
    if fsource:
        base_meta["INS"] = fsource
    if fmemo:
        base_meta["SNM_DECODED"] = fmemo
        base_meta["title"] = fmemo
    if fcmnt:
        base_meta["COMMENTS"] = fcmnt
    if fres_str:
        m_res = re.search(r"(\d+(?:\.\d+)?)", fres_str)
        if m_res:
            base_meta["RES"] = float(m_res.group(1))

    results: list[RawVendorSpectrum] = []
    for sub_i in range(min(fnsub, MAX_COLLECTION_SPECTRA)):
        if pos + 32 > len(raw):
            break
        # 32-byte subfile header: subflgs(B), subexp(b), subindx(H), subtime(f), subnext(f), subnois(f), subnpts(I), subscan(I), subwlevel(f)
        sub_flgs, sub_exp, _sub_idx, _sub_time, _sub_next, _sub_nois, sub_npts, sub_scan, _ = struct.unpack_from(
            "<BbHfffIIf", raw, pos
        )
        pos += 32

        eff_npts = int(sub_npts) if (has_txyxys and 10 <= sub_npts <= MAX_VENDOR_POINTS) else int(fnpts)
        eff_exp = int(sub_exp) if (sub_exp != 0 or fexp == 0) else int(fexp)
        if fexp == -128:
            eff_exp = -128

        if has_txyxys:
            x_bytes = eff_npts * 4
            if pos + x_bytes > len(raw):
                break
            wn = np.frombuffer(raw, dtype="<f4", count=eff_npts, offset=pos).astype(np.float64)
            pos += x_bytes
        elif global_x is not None:
            wn = global_x.copy()
        else:
            wn = np.linspace(float(ffirst), float(flast), eff_npts, dtype=np.float64)

        y, pos = _decode_spc_y(raw, pos, eff_npts, eff_exp, is_16bit and not bool(sub_flgs & 0x08))
        y_scale = detect_y_scale(y, y_hint)
        meta = dict(base_meta)
        meta["NPT"] = int(y.size)
        meta["FXV"] = round(float(wn[0]), 4)
        meta["LXV"] = round(float(wn[-1]), 4)
        meta["subfile_index"] = sub_i
        if sub_scan > 0:
            meta["SCANS"] = int(sub_scan)
        title = f"{fmemo or filename} #{sub_i + 1}" if fnsub > 1 else (fmemo or filename)
        meta["SNM_DECODED"] = title
        results.append(
            RawVendorSpectrum(
                wavenumbers=wn,
                intensity=y,
                y_scale=y_scale,
                vendor_format="grams_spc",
                title=title,
                metadata=meta,
            )
        )

    if not results:
        raise ValueError(f"Failed to decode any subfile in GRAMS .spc file: {filename}")
    return results


# ---------------------------------------------------------------------------
# 3. PerkinElmer (.sp binary PEPE block format & ASCII #DATA format)
# ---------------------------------------------------------------------------

def is_perkinelmer_sp(raw: bytes) -> bool:
    if len(raw) >= 48 and raw[:4] == b"PEPE":
        return True
    head = raw[:512].decode("latin-1", errors="ignore")
    return ("#DATA" in head and ("#HDR" in head or "#GR" in head or "PE IR" in head.upper()))


def parse_perkinelmer_sp_bytes(raw: bytes, filename: str = "spectrum.sp") -> list[RawVendorSpectrum]:
    """Zero-dependency parser for PerkinElmer `.sp` (binary PEPE blocks & ASCII #DATA)."""
    if raw[:4] == b"PEPE":
        return _parse_pepe_binary(raw, filename)
    return _parse_pe_ascii(raw, filename)


def _parse_pepe_binary(raw: bytes, filename: str) -> list[RawVendorSpectrum]:
    """Decode PerkinElmer binary PEPE block stream (44-byte file header + tagged member records)."""
    # File header: "PEPE" (4 bytes) + 40 bytes description/signature = 44 bytes
    desc = _clean_cstr(raw[4:44])
    pos = 44
    n_bytes = len(raw)

    x_first: float | None = None
    x_last: float | None = None
    dx: float | None = None
    n_pts: int | None = None
    y_arr: np.ndarray | None = None
    y_unit_hint = ""
    alias = ""
    meta: dict[str, Any] = {
        "file": filename,
        "reader": "perkinelmer_sp_binary",
        "vendor": "PerkinElmer",
        "PEPE_DESC": desc,
    }

    # Walk PEPE blocks & inner members iteratively (safe bounded loop)
    steps = 0
    while pos + 6 <= n_bytes and steps < 50000:
        steps += 1
        blk_id, blk_len = struct.unpack_from("<Hi", raw, pos)
        pos += 6
        if blk_len < 0 or pos + blk_len > n_bytes:
            break

        # Container block DSet2DC1Member (120) contains nested members — descend into it!
        if blk_id in (120, 121, 122, 123, 124, 125, 126):
            continue

        blk = raw[pos : pos + blk_len]
        pos += blk_len

        # Standard PerkinElmer Member IDs (Spectrum 10 / Spectrum Two / Frontier):
        # 29983: DataSetAbscissaRange -> type(H) + float64 x0 + float64 x1 (or direct 16 bytes)
        # 29984: DataSetInterval -> float64 dx
        # 29985: DataSetNumPoints -> int32 n_pts
        # 29987: DataSetData -> optional 2-byte type tag + int32 byte_len + float64[] array
        # 29981: DataSetYAxisUnitType -> uint16 len + ascii string
        # 29995: DataSetAlias -> uint16 len + ascii string
        # 29975: DataSetResolution -> float64 res
        if blk_id == 29983:
            if len(blk) >= 18:
                x_first, x_last = struct.unpack_from("<dd", blk, 2)
            elif len(blk) >= 16:
                x_first, x_last = struct.unpack_from("<dd", blk, 0)
        elif blk_id == 29984:
            if len(blk) >= 10:
                dx = struct.unpack_from("<d", blk, 2)[0]
            elif len(blk) >= 8:
                dx = struct.unpack_from("<d", blk, 0)[0]
        elif blk_id == 29985:
            if len(blk) >= 6:
                n_pts = struct.unpack_from("<i", blk, 2)[0]
            elif len(blk) >= 4:
                n_pts = struct.unpack_from("<i", blk, 0)[0]
        elif blk_id == 29987:
            # Data array: check if prefixed with 2-byte type code + 4-byte length, or direct float64[]
            arr_off = 0
            if len(blk) >= 6:
                tag = struct.unpack_from("<H", blk, 0)[0]
                dlen = struct.unpack_from("<i", blk, 2)[0]
                if tag in (29974, 29987, 1, 2, 3, 4, 5) and 0 < dlen <= len(blk) - 6 and dlen % 8 == 0:
                    arr_off = 6
                    cnt = dlen // 8
                else:
                    cnt = len(blk) // 8
            else:
                cnt = len(blk) // 8
            if 10 <= cnt <= MAX_VENDOR_POINTS:
                y_arr = np.frombuffer(blk, dtype="<f8", count=cnt, offset=arr_off).copy()
        elif blk_id == 29981 and len(blk) >= 4:
            slen = struct.unpack_from("<H", blk, 2)[0] if len(blk) >= 4 else len(blk)
            y_unit_hint = _clean_cstr(blk[4 : 4 + slen] if 4 + slen <= len(blk) else blk)
        elif blk_id == 29995 and len(blk) >= 4:
            slen = struct.unpack_from("<H", blk, 2)[0]
            alias = _clean_cstr(blk[4 : 4 + slen] if 4 + slen <= len(blk) else blk)
        elif blk_id == 29975:
            if len(blk) >= 10:
                meta["RES"] = round(float(struct.unpack_from("<d", blk, 2)[0]), 3)
            elif len(blk) >= 8:
                meta["RES"] = round(float(struct.unpack_from("<d", blk, 0)[0]), 3)

    if y_arr is None or y_arr.size < 10:
        raise ValueError(f"No valid DataSetData (29987) block found in PerkinElmer PEPE file: {filename}")
    if n_pts is not None and 10 <= n_pts <= y_arr.size:
        y_arr = y_arr[:n_pts]

    if x_first is not None and x_last is not None and abs(x_last - x_first) > 1.0:
        wn = np.linspace(float(x_first), float(x_last), y_arr.size, dtype=np.float64)
    elif x_first is not None and dx is not None and abs(dx) > 1e-6:
        wn = float(x_first) + np.arange(y_arr.size, dtype=np.float64) * float(dx)
    else:
        wn = np.linspace(4000.0, 400.0, y_arr.size, dtype=np.float64)

    y_scale = detect_y_scale(y_arr, y_unit_hint)
    title = alias or filename
    meta["NPT"] = int(y_arr.size)
    meta["FXV"] = round(float(wn[0]), 4)
    meta["LXV"] = round(float(wn[-1]), 4)
    meta["SNM_DECODED"] = title
    meta["title"] = title
    return [
        RawVendorSpectrum(
            wavenumbers=wn,
            intensity=y_arr,
            y_scale=y_scale,
            vendor_format="perkinelmer_sp_binary",
            title=title,
            metadata=meta,
        )
    ]


def _parse_pe_ascii(raw: bytes, filename: str) -> list[RawVendorSpectrum]:
    """Decode PerkinElmer ASCII `.sp` (#HDR / #DATA) files."""
    text = raw.decode("latin-1", errors="replace")
    lines = text.splitlines()
    meta: dict[str, Any] = {
        "file": filename,
        "reader": "perkinelmer_sp_ascii",
        "vendor": "PerkinElmer",
    }
    in_data = False
    xs: list[float] = []
    ys: list[float] = []
    y_hint = ""
    for line in lines:
        s = line.strip()
        if not s:
            continue
        if s.upper().startswith("#DATA"):
            in_data = True
            continue
        if not in_data:
            if "ABS" in s.upper():
                y_hint = "AB"
            elif "%T" in s.upper() or "TRANS" in s.upper():
                y_hint = "TR_PERCENT"
            elif "KM" in s.upper() or "KUBELKA" in s.upper():
                y_hint = "KM"
            if ":" in s:
                k, v = s.split(":", 1)
                meta[k.strip().lstrip("#").upper()] = v.strip()
            continue
        parts = re.split(r"[\s,;]+", s)
        if len(parts) >= 2:
            try:
                xs.append(float(parts[0]))
                ys.append(float(parts[1]))
            except ValueError:
                continue
    if len(xs) < 10:
        raise ValueError(f"PerkinElmer ASCII .sp file yielded < 10 points: {filename}")
    wn = np.asarray(xs, dtype=np.float64)
    y = np.asarray(ys, dtype=np.float64)
    y_scale = detect_y_scale(y, y_hint)
    meta["NPT"] = int(y.size)
    meta["SNM_DECODED"] = meta.get("TITLE", filename)
    return [
        RawVendorSpectrum(
            wavenumbers=wn,
            intensity=y,
            y_scale=y_scale,
            vendor_format="perkinelmer_sp_ascii",
            title=str(meta["SNM_DECODED"]),
            metadata=meta,
        )
    ]


# ---------------------------------------------------------------------------
# 4. Shimadzu / JASCO / Universal Multi-Column CSV / TSV / TXT / ASC / DPT
# ---------------------------------------------------------------------------

def _sniff_delimiter(sample_lines: list[str]) -> str | None:
    """Detect column delimiter among tab, semicolon, comma, or whitespace."""
    for delim in ("\t", ";", ","):
        counts = [ln.count(delim) for ln in sample_lines if ln.strip()]
        if counts and min(counts) >= 1 and len(set(counts[:5])) <= 2:
            return delim
    return None  # Whitespace-delimited


def parse_tabular_spectrum_bytes(raw: bytes, filename: str = "spectrum.csv") -> list[RawVendorSpectrum]:
    """Zero-dependency parser for Shimadzu, JASCO, Bruker DPT, and multi-column CSV/TSV/TXT tables."""
    # Reject obvious binary files (NUL bytes in first 1024 bytes)
    if b"\x00" in raw[:1024]:
        raise ValueError(f"Binary bytes detected in tabular parser for {filename}")

    text = raw.decode("utf-8-sig", errors="replace")
    lines = text.splitlines()
    if len(lines) < 10:
        raise ValueError(f"Tabular spectrum file {filename} has fewer than 10 lines.")

    meta: dict[str, Any] = {
        "file": filename,
        "reader": "tabular_text",
        "vendor": "Generic/Shimadzu/JASCO Tabular",
    }
    header_cols: list[str] = []
    numeric_lines: list[str] = []
    y_hint = ""
    vendor_tag = ""

    # Separate metadata header lines from numeric data rows (supports both '.' and European ',' decimals)
    num_row_re = re.compile(
        r"^\s*[-+]?(?:\d+[.,]?\d*|[.,]\d+)(?:[eE][-+]?\d+)?[\s,;]+[-+]?(?:\d+[.,]?\d*|[.,]\d+)"
    )
    started_data = False
    for line in lines:
        s = line.strip()
        if not s:
            continue
        if not started_data and num_row_re.match(s):
            started_data = True
            numeric_lines.append(s)
            continue
        if started_data:
            if num_row_re.match(s):
                numeric_lines.append(s)
            continue

        # Parse header metadata (Shimadzu, JASCO, CSV column names, key: value, key=value)
        up = s.upper()
        if "SHIMADZU" in up:
            vendor_tag = "Shimadzu"
        elif "JASCO" in up:
            vendor_tag = "JASCO"
        elif "AGILENT" in up:
            vendor_tag = "Agilent"
        elif "BRUKER" in up:
            vendor_tag = "Bruker"

        if any(k in up for k in ("KUBELKA", "K-M", "K/S")):
            y_hint = "KM"
        elif "%T" in up or "TRANSMITTANCE" in up or "T%" in up:
            y_hint = "TR_PERCENT"
        elif "REFLECTANCE" in up or "%R" in up:
            y_hint = "REFLECTANCE"
        elif "ABSORBANCE" in up or "ABS" in up:
            if not y_hint:
                y_hint = "AB"

        # Key-value metadata extraction (resolution, scans, crystal, aperture, angle)
        kv = re.match(r"^[#;\s]*([A-Za-z0-9 _/\-]{2,32})\s*[:=]\s*(.+)$", s)
        if kv:
            k_norm = kv.group(1).strip().upper()
            v_str = kv.group(2).strip()
            if "RESOLUTION" in k_norm or k_norm == "RES":
                m_f = re.search(r"(\d+(?:\.\d+)?)", v_str)
                if m_f:
                    meta["RES"] = float(m_f.group(1))
            elif "SCAN" in k_norm:
                m_i = re.search(r"(\d+)", v_str)
                if m_i:
                    meta["SCANS"] = int(m_i.group(1))
            elif any(w in k_norm for w in ("CRYSTAL", "ACCESSORY", "MODE", "SAMPLING", "ATR")):
                meta["ACC"] = v_str
            elif "APERTURE" in k_norm:
                meta["APT"] = v_str
            elif "ANGLE" in k_norm:
                m_f = re.search(r"(\d+(?:\.\d+)?)", v_str)
                if m_f:
                    meta["INCIDENCE_ANGLE_DEG"] = float(m_f.group(1))
            elif "INSTRUMENT" in k_norm or "SPECTROMETER" in k_norm:
                meta["INS"] = v_str
            elif "TITLE" in k_norm or "SAMPLE" in k_norm:
                meta["SNM_DECODED"] = v_str
            elif "YUNIT" in k_norm or "YUNITS" in k_norm:
                y_hint = v_str
        else:
            # Candidate column header line (kept as the last non-KV line before numeric rows)
            delim_try = _sniff_delimiter([s])
            cols = [c.strip().strip('"').strip("'") for c in (s.split(delim_try) if delim_try else s.split())]
            if len(cols) >= 2:
                header_cols = cols

    if len(numeric_lines) < 10:
        raise ValueError(f"Tabular file {filename} yielded fewer than 10 numeric data rows.")
    if len(numeric_lines) > MAX_VENDOR_POINTS:
        raise ValueError(f"Tabular file {filename} exceeds maximum point limit ({MAX_VENDOR_POINTS}).")

    if vendor_tag:
        meta["vendor"] = vendor_tag
        meta["reader"] = f"tabular_{vendor_tag.lower()}"

    delim = _sniff_delimiter(numeric_lines[:20])
    eu_decimal_comma = delim in (";", "\t", None)
    rows_parsed: list[list[float]] = []
    n_cols_expected: int | None = None
    for ln in numeric_lines:
        toks = [t.strip() for t in (ln.split(delim) if delim else ln.split()) if t.strip()]
        vals: list[float] = []
        ok = True
        for tok in toks:
            try:
                tok_norm = tok.replace(",", ".") if (eu_decimal_comma and "," in tok and "." not in tok) else tok
                v_f = float(tok_norm)
                if not np.isfinite(v_f):
                    ok = False
                    break
                vals.append(v_f)
            except ValueError:
                ok = False
                break
        if not ok or len(vals) < 2:
            continue
        if n_cols_expected is None:
            n_cols_expected = len(vals)
        if len(vals) == n_cols_expected:
            rows_parsed.append(vals)

    if len(rows_parsed) < 10 or n_cols_expected is None:
        raise ValueError(f"Tabular file {filename} failed numeric column alignment.")

    arr = np.asarray(rows_parsed, dtype=np.float64)
    wn = arr[:, 0]
    n_spec = min(arr.shape[1] - 1, MAX_COLLECTION_SPECTRA)

    results: list[RawVendorSpectrum] = []
    for c_idx in range(n_spec):
        y = arr[:, c_idx + 1]
        col_name = header_cols[c_idx + 1] if (c_idx + 1) < len(header_cols) else f"{filename}_col{c_idx + 1}"
        col_hint = y_hint or col_name
        y_scale = detect_y_scale(y, col_hint)
        c_meta = dict(meta)
        c_meta["NPT"] = int(y.size)
        c_meta["FXV"] = round(float(wn[0]), 4)
        c_meta["LXV"] = round(float(wn[-1]), 4)
        c_meta["column_index"] = c_idx + 1
        c_meta["column_name"] = col_name
        title = col_name if (n_spec > 1 or (header_cols and col_name.lower() not in ("y", "abs", "absorbance", "intensity", "%t"))) else meta.get("SNM_DECODED", filename)
        c_meta["SNM_DECODED"] = str(title)
        results.append(
            RawVendorSpectrum(
                wavenumbers=wn.copy(),
                intensity=y.copy(),
                y_scale=y_scale,
                vendor_format=str(c_meta["reader"]),
                title=str(title),
                metadata=c_meta,
            )
        )
    return results


# ---------------------------------------------------------------------------
# 5. Pure-Python Zero-Dependency Bruker OPUS Fallback Decoder
# ---------------------------------------------------------------------------

def parse_opus_pure_python_bytes(raw: bytes, filename: str = "spectrum.0") -> RawVendorSpectrum:
    """Zero-dependency pure-Python Bruker OPUS AB/TR float32 block decoder."""
    if len(raw) < 24 or raw[:4] != b"\x0a\x0a\xfe\xfe":
        raise ValueError(f"Not a Bruker OPUS binary file: {filename}")
    dir_off, _max_blk, num_blk = struct.unpack_from("<III", raw, 12)

    # OPUS block type bits: low byte 0x0F = AB data, 0x1F = AB data params, 0x07/0x17 = TR/SM
    ab_data: tuple[int, int] | None = None
    tr_data: tuple[int, int] | None = None
    params_by_type: dict[int, dict[str, Any]] = {}

    for i in range(min(num_blk, 256)):
        off = dir_off + i * 12
        if off + 12 > len(raw):
            break
        btype, chunk_words, ptr = struct.unpack_from("<III", raw, off)
        blen = chunk_words * 4
        if ptr + blen > len(raw) or blen < 4:
            continue
        db_kind = btype & 0xFFFF
        # Data status blocks: AB data = 0x100F (or low byte 0x0F with bit 12 set), TR = 0x1007 / 0x1407
        if (btype & 0xFF) == 0x0F and (btype & 0x1000):
            ab_data = (ptr, blen)
        elif (btype & 0xFF) in (0x07, 0x0B) and (btype & 0x1000) and tr_data is None:
            tr_data = (ptr, blen)
        elif (btype & 0xFF) in (0x1F, 0x17, 0x1B, 0x20, 0x30, 0x40, 0x50, 0x60):
            # Parameter block
            p = ptr
            end = ptr + blen
            pdict: dict[str, Any] = {}
            while p + 8 <= end:
                tag = raw[p : p + 4]
                if tag[3] == 0 and all(32 <= c < 127 for c in tag[:3]):
                    tname = tag[:3].decode("ascii")
                    if tname == "END":
                        break
                    ptype, plen_w = struct.unpack_from("<HH", raw, p + 4)
                    vs = p + 8
                    vl = plen_w * 2
                    if vs + vl > end:
                        break
                    vraw = raw[vs : vs + vl]
                    if ptype == 0 and vl >= 4:
                        pdict[tname] = struct.unpack_from("<i", vraw, 0)[0]
                    elif ptype == 1 and vl >= 8:
                        pdict[tname] = struct.unpack_from("<d", vraw, 0)[0]
                    elif ptype in (2, 3, 4):
                        pdict[tname] = _clean_cstr(vraw)
                    p = vs + vl
                else:
                    break
            if pdict:
                params_by_type[db_kind] = pdict

    chosen = ab_data if ab_data is not None else tr_data
    y_scale = "AB" if ab_data is not None else "TR_PERCENT"
    if chosen is None:
        raise ValueError(f"No AB/TR data block found by pure-Python OPUS decoder in {filename}")

    ptr, blen = chosen
    n_floats = blen // 4
    if n_floats < 10 or n_floats > MAX_VENDOR_POINTS:
        raise ValueError(f"Invalid OPUS data block length ({n_floats} floats) in {filename}")
    y = np.frombuffer(raw, dtype="<f4", count=n_floats, offset=ptr).astype(np.float64)

    # Locate FXV / LXV / NPT from parameter blocks (prefer AB data-status block 0x101F)
    fxv, lxv, npt = 4000.0, 400.0, n_floats
    merged_meta: dict[str, Any] = {"file": filename, "reader": "opus_pure_python", "vendor": "Bruker OPUS"}
    for pdict in params_by_type.values():
        merged_meta.update(pdict)
    for pref_key in (0x101F, 0x1017, 0x101B):
        if pref_key in params_by_type:
            pd = params_by_type[pref_key]
            if "FXV" in pd and "LXV" in pd:
                fxv = float(pd["FXV"])
                lxv = float(pd["LXV"])
                npt = int(pd.get("NPT", n_floats))
                break
    else:
        if "FXV" in merged_meta and "LXV" in merged_meta:
            fxv = float(merged_meta["FXV"])
            lxv = float(merged_meta["LXV"])
            npt = int(merged_meta.get("NPT", n_floats))

    if 10 <= npt <= y.size:
        y = y[:npt]
    wn = np.linspace(fxv, lxv, y.size, dtype=np.float64)
    y_scale = detect_y_scale(y, "AB" if ab_data is not None else "TR_PERCENT")
    return RawVendorSpectrum(
        wavenumbers=wn,
        intensity=y,
        y_scale=y_scale,
        vendor_format="opus_pure_python",
        title=str(merged_meta.get("SNM", filename)),
        metadata=merged_meta,
    )


# ---------------------------------------------------------------------------
# Reference Binary Serializers (exact vendor binary specs for roundtrip tests)
# ---------------------------------------------------------------------------

def encode_thermo_spa_bytes(
    wavenumbers: np.ndarray,
    intensity: np.ndarray,
    *,
    title: str = "Synthetic SPA",
    y_unit_code: int = 0x10,
    resolution: float = 4.0,
    scans: int = 32,
    instrument: str = "Thermo Nicolet iS50 Diamond ATR",
) -> bytes:
    """Serialize a spectrum into canonical Thermo OMNIC `.spa` binary format."""
    wn = np.asarray(wavenumbers, dtype=np.float64)
    y = np.asarray(intensity, dtype=np.float32)
    hdr = bytearray(304)
    hdr[0:18] = b"Spectral Data File"
    t_b = title.encode("utf-8")[:250]
    hdr[30 : 30 + len(t_b)] = t_b
    struct.pack_into("<H", hdr, 294, 3)  # 3 sections: 0x02, 0x03, 0x1B

    sec02 = bytearray(64)
    struct.pack_into("<IIIIff", sec02, 0, 1, y.size, 1, y_unit_code, float(wn[0]), float(wn[-1]))
    struct.pack_into("<If", sec02, 36, int(scans), float(resolution))
    sec03 = y.astype("<f4").tobytes()
    sec1b = instrument.encode("utf-8") + b"\x00"

    dir_size = 3 * 16
    off02 = 304 + dir_size
    off03 = off02 + len(sec02)
    off1b = off03 + len(sec03)

    directory = bytearray()
    for k, off, ln in ((0x02, off02, len(sec02)), (0x03, off03, len(sec03)), (0x1B, off1b, len(sec1b))):
        directory += struct.pack("<HIIIH", k, off, ln, 0, 0)
    return bytes(hdr + directory + sec02 + sec03 + sec1b)


def encode_grams_spc_bytes(
    wavenumbers: np.ndarray,
    intensity: np.ndarray,
    *,
    title: str = "Synthetic SPC",
    fytype: int = 2,
    use_fixed_point: bool = False,
    uneven_x: bool = False,
    subfiles: list[np.ndarray] | None = None,
) -> bytes:
    """Serialize one or more spectra into canonical Galactic GRAMS `.spc` (0x4B) binary format."""
    wn = np.asarray(wavenumbers, dtype=np.float64)
    ys = [np.asarray(intensity, dtype=np.float64)] if subfiles is None else [np.asarray(s, dtype=np.float64) for s in subfiles]
    n_pts = wn.size
    fnsub = len(ys)

    ftflgs = (0x04 if fnsub > 1 else 0) | (0xC0 if uneven_x else 0)
    if use_fixed_point:
        vmax = max(float(np.max(np.abs(np.concatenate(ys)))), 1e-6)
        fexp = int(np.ceil(np.log2(vmax))) + 1
        fexp = max(-60, min(60, fexp))
    else:
        fexp = -128  # IEEE-754 float32

    hdr = bytearray(512)
    hdr[0] = ftflgs
    hdr[1] = 0x4B
    hdr[2] = 4  # FTIR
    struct.pack_into("<b", hdr, 3, fexp)
    struct.pack_into("<I", hdr, 4, n_pts)
    struct.pack_into("<dd", hdr, 8, float(wn[0]), float(wn[-1]))
    struct.pack_into("<I", hdr, 24, fnsub)
    hdr[28] = 1  # Wavenumber cm^-1
    hdr[29] = fytype
    hdr[36:40] = b"4.0\x00"
    hdr[45:53] = b"Agilent\x00"
    t_b = title.encode("utf-8")[:128]
    hdr[102 : 102 + len(t_b)] = t_b

    body = bytearray()
    for idx, yv in enumerate(ys):
        sub_hdr = bytearray(32)
        struct.pack_into("<BbHfffIIf", sub_hdr, 0, 0, fexp, idx, 0.0, 0.0, 0.0, n_pts if uneven_x else 0, 16, 0.0)
        body += sub_hdr
        if uneven_x:
            body += wn.astype("<f4").tobytes()
        if fexp == -128:
            body += yv.astype("<f4").tobytes()
        else:
            scaled = np.round(yv / (2.0 ** (float(fexp) - 32.0))).astype("<i4")
            body += scaled.tobytes()
    return bytes(hdr + body)


def encode_perkinelmer_sp_bytes(
    wavenumbers: np.ndarray,
    intensity: np.ndarray,
    *,
    alias: str = "Synthetic PE",
    y_unit: str = "A",
    resolution: float = 4.0,
) -> bytes:
    """Serialize a spectrum into canonical PerkinElmer binary `PEPE` `.sp` format."""
    wn = np.asarray(wavenumbers, dtype=np.float64)
    y = np.asarray(intensity, dtype=np.float64)
    out = bytearray(b"PEPE" + b"PerkinElmer FTIR Spectrum".ljust(40, b"\x00"))

    def _add_blk(bid: int, payload: bytes) -> None:
        out.extend(struct.pack("<Hi", bid, len(payload)))
        out.extend(payload)

    _add_blk(29983, struct.pack("<Hdd", 1, float(wn[0]), float(wn[-1])))
    _add_blk(29985, struct.pack("<Hi", 1, int(y.size)))
    _add_blk(29975, struct.pack("<Hd", 1, float(resolution)))
    u_b = y_unit.encode("ascii")
    _add_blk(29981, struct.pack("<HH", 1, len(u_b)) + u_b)
    a_b = alias.encode("utf-8")
    _add_blk(29995, struct.pack("<HH", 1, len(a_b)) + a_b)
    y_bytes = y.astype("<f8").tobytes()
    _add_blk(29987, struct.pack("<Hi", 29974, len(y_bytes)) + y_bytes)
    return bytes(out)


def load_multi_vendor_bytes(raw: bytes, filename: str = "spectrum") -> list[RawVendorSpectrum]:
    """Auto-detect and decode Thermo .spa/.spg, GRAMS .spc, PerkinElmer .sp, Bruker OPUS, or tabular CSV/TSV."""
    if is_thermo_spa_or_spg(raw):
        return parse_thermo_spa_bytes(raw, filename=filename)
    if is_grams_spc(raw):
        return parse_grams_spc_bytes(raw, filename=filename)
    if is_perkinelmer_sp(raw):
        return parse_perkinelmer_sp_bytes(raw, filename=filename)
    if len(raw) >= 24 and raw[:4] == b"\x0a\x0a\xfe\xfe":
        return [parse_opus_pure_python_bytes(raw, filename=filename)]
    return parse_tabular_spectrum_bytes(raw, filename=filename)


def load_multi_vendor_file(path: str | Any) -> list[RawVendorSpectrum]:
    """Read a multi-vendor FTIR file from disk and decode all contained spectra."""
    from pathlib import Path

    p = Path(path)
    raw = p.read_bytes()
    return load_multi_vendor_bytes(raw, filename=p.name)

