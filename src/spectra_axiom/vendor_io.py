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
import math
import re
import struct
from typing import Any

import numpy as np
from numpy.lib.stride_tricks import sliding_window_view

MAX_VENDOR_POINTS = 500_000
MAX_COLLECTION_SPECTRA = 16384

# Thermo OMNIC Y-axis unit codes (OMNIC 0x02 header offset +12)
_SPA_Y_UNIT_MAP: dict[int, str] = {
    0x0B: "REFLECTANCE",   # Reflectance (%)
    0x0C: "LOG_1_R",       # Log(1/R)
    0x10: "TR_PERCENT",    # Transmittance (%)
    0x11: "AB",            # Absorbance
    0x12: "LOG_1_R",       # Legacy Log(1/R)
    0x14: "KM",            # Kubelka-Munk
    0x15: "REFLECTANCE",   # Reflectance
}

# GRAMS SPC fytype codes (Galactic Industries Universal File Format spec)
_SPC_Y_TYPE_MAP: dict[int, str] = {
    0: "",             # Arbitrary -> data-driven detection
    1: "INTERFEROGRAM",
    2: "AB",           # Absorbance
    3: "KM",           # Kubelka-Munk
    10: "LOG_1_R",     # Log(1/R) (YLOGDR)
    11: "TR_PERCENT",  # Percent Transmittance (YPCT)
    128: "TR_PERCENT", # Transmission (YTRANS; detect_y_scale separates TR_FRACTION vs TR_PERCENT)
    129: "REFLECTANCE",# Reflectance (YREFLEC)
}


@dataclass
class RawVendorSpectrum:
    """Decoded raw spectrum prior to Stage-1 conditioning."""

    wavenumbers: np.ndarray
    intensity: np.ndarray
    y_scale: str  # "AB" | "TR_PERCENT" | "TR_FRACTION" | "KM" | "REFLECTANCE" | "LOG_1_R" | "AMBIGUOUS"
    vendor_format: str
    title: str = ""
    metadata: dict[str, Any] = field(default_factory=dict)


def _max_consecutive_byte_run(data: bytes | bytearray | memoryview, target: int) -> int:
    """Return length of the longest contiguous run of byte value `target` in `data`."""
    if not data:
        return 0
    arr = np.frombuffer(data, dtype=np.uint8)
    mask = arr == target
    if not np.any(mask):
        return 0
    padded = np.empty(mask.size + 2, dtype=np.int8)
    padded[0] = 0
    padded[1:-1] = mask
    padded[-1] = 0
    diff = np.diff(padded)
    starts = np.flatnonzero(diff == 1)
    ends = np.flatnonzero(diff == -1)
    return int(np.max(ends - starts))


def _max_consecutive_value_run(values: np.ndarray, target: float = 0.0) -> int:
    """Return length of the longest contiguous run where `values == target`."""
    arr = np.asarray(values)
    if arr.size == 0:
        return 0
    mask = arr == target
    if not np.any(mask):
        return 0
    padded = np.empty(mask.size + 2, dtype=np.int8)
    padded[0] = 0
    padded[1:-1] = mask
    padded[-1] = 0
    diff = np.diff(padded)
    starts = np.flatnonzero(diff == 1)
    ends = np.flatnonzero(diff == -1)
    return int(np.max(ends - starts))


def validate_spectral_integrity(
    wavenumbers: np.ndarray,
    intensity: np.ndarray,
    *,
    filename: str = "",
    y_scale: str = "AB",
    min_points: int = 4,
    check_zero_runs: bool = True,
    strict_zero_runs: bool = True,
) -> None:
    """Validate physical spectral array integrity (reject NaN/Inf, all-zero, and abnormal exact-0.0 runs).

    Must be invoked BEFORE transmittance/reflectance clamping (`T/R >= 100% -> A = 0.0`) so legitimate
    clamped baselines are never confused with zero-filled binary overwrites (`0x00` corruption).

    When `strict_zero_runs=True` (binary instrument files), any contiguous exact-0.0 run covering
    `>= max(16, ceil(3% * n))` points is rejected unconditionally. When `strict_zero_runs=False`
    (ASCII/CSV exports and in-memory `condition_spectrum` calls), smooth mathematical zero-underflow
    (e.g., Gaussian tails < 1e-308) and smooth zero-clamped baselines (e.g., NNLS / baseline-subtracted
    library spectra approaching 0.0 continuously) are distinguished from corrupt zero-fill dropouts by
    requiring an abrupt boundary step discontinuity into/out of the zero run.
    """
    wn = np.asarray(wavenumbers, dtype=np.float64)
    y = np.asarray(intensity, dtype=np.float64)
    ctx = f" in {filename}" if filename else ""
    if wn.ndim != 1 or y.ndim != 1 or wn.size != y.size:
        raise ValueError(f"Spectral arrays must be 1D of equal length{ctx}.")
    if wn.size < min_points:
        raise ValueError(f"Spectrum has fewer than {min_points} points ({wn.size}){ctx}.")

    bad_wn = int(np.sum(~np.isfinite(wn)))
    bad_y = int(np.sum(~np.isfinite(y)))
    if bad_wn > 0 or bad_y > 0:
        raise ValueError(
            f"Non-finite (NaN/Inf) spectral values detected ({bad_wn} wavenumber, {bad_y} intensity points){ctx}."
        )

    if check_zero_runs:
        if np.all(y == 0.0):
            raise ValueError(f"All-zero intensity spectrum detected ({y.size} points){ctx}.")
        n = int(y.size)
        if n >= 20:
            # Empirical clean ceiling across real FTIR spectra pre-conversion: <= 0.584% (saturated T=0 band);
            # requiring both >= 16 consecutive points and >= 3% of spectrum length gives >5x margin against
            # clean files while rejecting 10-20% 0x00 overwrite / zero-run corruption across all formats.
            z_limit = max(16, int(math.ceil(0.03 * n)))
            mask = y == 0.0
            if np.any(mask):
                padded = np.empty(n + 2, dtype=np.int8)
                padded[0] = 0
                padded[1:-1] = mask
                padded[-1] = 0
                diff_m = np.diff(padded)
                starts = np.flatnonzero(diff_m == 1)
                ends = np.flatnonzero(diff_m == -1)
                lens = ends - starts
                max_z = int(np.max(lens)) if lens.size else 0
                if max_z >= z_limit:
                    if strict_zero_runs:
                        raise ValueError(
                            f"Abnormal contiguous exact-0.0 intensity run ({max_z}/{n} points, "
                            f"{100.0 * max_z / n:.1f}%, scale={y_scale}) detected{ctx}."
                        )
                    # Non-binary / in-memory spectra: distinguish corrupt zero-dropout step discontinuities
                    # from smooth Gaussian underflow or continuously zero-clamped reference/NNLS baselines.
                    span = float(np.ptp(y))
                    diffs = np.abs(np.diff(y))
                    nz_diffs = diffs[diffs > 0.0]
                    med_step = float(np.median(nz_diffs)) if nz_diffs.size else 0.0
                    for s_i, e_i, run_len in zip(starts, ends, lens):
                        if int(run_len) < z_limit:
                            continue
                        s_idx = int(s_i)
                        e_idx = int(e_i)
                        l_val = abs(float(y[s_idx - 1])) if s_idx > 0 else 0.0
                        r_val = abs(float(y[e_idx])) if e_idx < n else 0.0
                        # Handle unaligned binary-subnormal boundary float (0 < |y| < 1e-30) adjacent to normal signal
                        if s_idx >= 2 and 0.0 < l_val < 1e-30:
                            l_val = max(l_val, abs(float(y[s_idx - 2])))
                        if e_idx + 1 < n and 0.0 < r_val < 1e-30:
                            r_val = max(r_val, abs(float(y[e_idx + 1])))
                        max_jump = max(l_val, r_val)
                        if span <= 0.0 or max_jump < 1e-4 * span:
                            continue
                        l_raw = np.abs(np.diff(y[max(0, s_idx - 10) : s_idx])) if s_idx >= 2 else np.empty(0)
                        r_raw = np.abs(np.diff(y[e_idx : min(n, e_idx + 10)])) if (n - e_idx) >= 2 else np.empty(0)
                        l_nz = l_raw[l_raw > 0.0]
                        r_nz = r_raw[r_raw > 0.0]
                        l_step = float(np.median(l_nz)) if l_nz.size else (0.0 if l_raw.size >= 2 else med_step)
                        r_step = float(np.median(r_nz)) if r_nz.size else (0.0 if r_raw.size >= 2 else med_step)
                        l_loc_ratio = (l_val / max(l_step, 1e-12)) if s_idx > 0 else 0.0
                        r_loc_ratio = (r_val / max(r_step, 1e-12)) if e_idx < n else 0.0
                        med_ratio = max_jump / max(med_step, 1e-12)
                        if med_ratio >= 5.0 or max(l_loc_ratio, r_loc_ratio) >= 15.0:
                            raise ValueError(
                                f"Abnormal contiguous exact-0.0 intensity run ({int(run_len)}/{n} points, "
                                f"{100.0 * int(run_len) / n:.1f}%, scale={y_scale}) detected{ctx}."
                            )


def detect_y_scale(
    values: np.ndarray,
    unit_hint: str = "",
    *,
    wavenumbers: np.ndarray | None = None,
) -> str:
    """Detect whether raw spectral intensity is Absorbance, %T, fraction T, Kubelka-Munk, Reflectance, or AMBIGUOUS.

    When an explicit unit header/code is present, follow the header (splitting %T vs 0-1 fraction T by scale).
    When the file omits Y-axis units or uses generic labels ("a.u.", "intensity", "arbitrary"), classify by
    physical FTIR spectral shape (baseline level, upper/lower tail asymmetry, rolling-median peak polarity,
    and mid-IR quiet-region baseline). If polarity and baseline cannot confidently separate Absorbance from
    Transmittance, return "AMBIGUOUS" rather than silently assuming Absorbance.
    """
    hint = (unit_hint or "").strip().upper()
    if hint in ("LOG_1_R", "LOG1R") or "LOG(1/R" in hint or "LOG1R" in hint or "LOG (1/R" in hint:
        return "LOG_1_R"
    if hint == "KM" or any(k in hint for k in ("KUBELKA", "K-M", "K/S")):
        return "KM"
    if hint in ("REFLECTANCE", "%R", "R%", "REFL", "RFL") or "REFLECT" in hint:
        return "REFLECTANCE"
    if "TRANSMIT" in hint or hint in ("%T", "T%", "T", "TR", "TR_PERCENT", "TR_FRACTION", "TRANS"):
        finite = values[np.isfinite(values)]
        if finite.size > 0 and float(np.percentile(finite, 95)) <= 1.5:
            return "TR_FRACTION"
        return "TR_PERCENT"
    # Note: generic "A.U." / "Intensity (a.u.)" / "Arbitrary" labels do NOT guarantee Absorbance;
    # only explicit Absorbance unit tokens force AB, otherwise fall through to spectral-shape physics.
    if (
        hint in ("A", "AB", "ABS")
        or "ABSORB" in hint
        or bool(re.search(r"(?:^|[^A-Z0-9])ABS(?:$|[^A-Z0-9])", hint))
    ):
        return "AB"

    # Physics-based spectral-shape classification when file omits Y-unit header
    arr = np.asarray(values, dtype=np.float64)
    fin_mask = np.isfinite(arr)
    wn_clean: np.ndarray | None = None
    if wavenumbers is not None:
        wn_arr = np.asarray(wavenumbers, dtype=np.float64)
        if wn_arr.size == arr.size:
            fin_mask = fin_mask & np.isfinite(wn_arr)
            wn_clean = wn_arr[fin_mask]
    finite = arr[fin_mask]
    if finite.size < 10:
        return "AMBIGUOUS"

    if wn_clean is not None:
        order = np.argsort(wn_clean)
        wn_ord = wn_clean[order]
        y_ord = finite[order]
    else:
        wn_ord = None
        y_ord = finite

    p02, p05, p10, p20, p50, p80, p90, p95, p98 = (
        float(v) for v in np.percentile(y_ord, [2, 5, 10, 20, 50, 80, 90, 95, 98])
    )
    vmin = float(np.min(y_ord))
    vmax = float(np.max(y_ord))
    iqr90 = max(p95 - p05, 1e-9)
    span = p98 - p02
    upper_frac = (p95 - p50) / iqr90
    top_flat_ratio = (p95 - p80) / max(p20 - p05, 1e-9)

    # Local high-pass peak polarity relative to a rolling median baseline
    step = max(1, y_ord.size // 2000)
    y_sub = y_ord[::step]
    win = max(15, min(151, (y_sub.size // 12) | 1))
    if win >= y_sub.size:
        win = max(3, (y_sub.size // 2) | 1)
    yp = np.pad(y_sub, win // 2, mode="edge")
    rmed = np.median(sliding_window_view(yp, win), axis=1)
    resid = y_sub - rmed
    up_exc = float(np.percentile(resid, 98))
    dn_exc = float(-np.percentile(resid, 2))
    down_up_ratio = dn_exc / max(up_exc, 1e-9)

    # Mid-IR quiet-region baseline check (1850-2260, 2420-2700, 3700-4000 cm^-1, excluding CO2)
    quiet_rel: float | None = None
    if wn_ord is not None:
        qm = (
            ((wn_ord >= 1850.0) & (wn_ord <= 2260.0))
            | ((wn_ord >= 2420.0) & (wn_ord <= 2700.0))
            | ((wn_ord >= 3700.0) & (wn_ord <= 4000.0))
        )
        if int(np.sum(qm)) >= 15:
            quiet_med = float(np.median(y_ord[qm]))
            quiet_rel = (quiet_med - p05) / iqr90

    downward_strong = (upper_frac <= 0.45) and (top_flat_ratio <= 0.75) and (down_up_ratio >= 1.05)
    downward_moderate = (upper_frac <= 0.45) and (top_flat_ratio <= 0.65 or down_up_ratio >= 1.10)
    upward_strong = (upper_frac >= 0.55) and (top_flat_ratio >= 1.30) and (down_up_ratio <= 0.90)
    upward_moderate = (upper_frac >= 0.52) and (top_flat_ratio >= 1.20 or down_up_ratio <= 0.85)
    quiet_is_top = (quiet_rel is not None) and (quiet_rel >= 0.65)

    # 1. Percent Transmittance (%T, 0..100 scale): upper baseline high, downward absorption peaks
    if vmin >= -5.0 and vmax <= 125.0 and 25.0 <= p95 <= 115.0:
        if span >= 0.5 and (
            downward_strong
            or (downward_moderate and (p90 >= 40.0 or quiet_is_top))
            or (p90 >= 55.0 and p50 >= 25.0 and down_up_ratio >= 0.95 and upper_frac <= 0.48)
        ):
            return "TR_PERCENT"

    # 2. Fractional Transmittance (0..1 scale): upper baseline near 0.7..1.0, downward absorption peaks
    if vmin >= -0.05 and vmax <= 1.25 and p95 >= 0.65 and p90 >= 0.55:
        if span >= 0.02 and (
            downward_strong
            or (downward_moderate and (p95 >= 0.80 or quiet_is_top))
        ):
            return "TR_FRACTION"

    # 3. Absorbance (AB): lower baseline near zero and upward absorption peaks (outside %T floating band)
    in_pct_t_band = vmin >= -5.0 and vmax <= 125.0 and p05 >= 10.0 and p95 >= 25.0
    if not in_pct_t_band:
        if p05 <= 0.40 and p10 <= 0.50 and (upward_strong or (upward_moderate and not quiet_is_top)):
            return "AB"
        # Thin-film / weak ATR absorbance near zero (well below 0-1 transmittance upper-baseline range)
        if (
            vmin >= -0.25
            and p05 <= 0.15
            and p95 < 0.55
            and vmax <= 0.80
            and down_up_ratio <= 1.15
            and not downward_strong
        ):
            return "AB"
        # High/scaled absorbance (vmax > 1.25, lower baseline near floor, upward peak asymmetry)
        if vmax > 1.25 and p05 <= 2.0 and p50 < 15.0 and upper_frac >= 0.55 and top_flat_ratio >= 1.50:
            return "AB"
        if vmax > 125.0 and upper_frac >= 0.55 and top_flat_ratio >= 1.30:
            return "AB"

    # 4. Genuinely ambiguous headerless spectrum: refuse rather than silently assuming Absorbance
    return "AMBIGUOUS"


def convert_y_to_absorbance(values: np.ndarray, y_scale: str) -> tuple[np.ndarray, str]:
    """Convert raw vendor Y values into canonical absorbance-like positive peak scale."""
    arr = np.asarray(values, dtype=np.float64)
    sc = (y_scale or "AB").upper()
    if sc == "AMBIGUOUS":
        raise ValueError(
            "Ambiguous Y-axis unit in headerless spectrum (cannot reliably distinguish Absorbance from "
            "Transmittance by spectral shape); provide an explicit Y-axis unit header (e.g. Absorbance, %T, T)."
        )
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
    return (
        hdr.startswith(b"Spectral Data File")
        or hdr.startswith(b"Spectral Group File")
        or hdr.startswith(b"Spectral Exte File")
    )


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


def _parse_thermo_srs_series(
    raw: bytes,
    sections: list[tuple[int, int, int]],
    global_meta: dict[str, Any],
    file_title: str,
    filename: str,
) -> list[RawVendorSpectrum]:
    """Decode Thermo OMNIC Series (.srs / Spectral Exte File) 0x012D series data section."""
    sec_map: dict[int, tuple[int, int]] = {}
    for k, off, ln in sections:
        sec_map.setdefault(k, (off, ln))

    desc_blk = b""
    target_key = 0x012D
    hdr_02_end = 140
    first_rec_off = 196
    sub_hdr_hint = 96
    n_spec_candidates: list[int] = []

    if 0x012C in sec_map:
        d_off, d_len = sec_map[0x012C]
        desc_blk = raw[d_off : d_off + d_len]
        if len(desc_blk) >= 48:
            tk = struct.unpack_from("<I", desc_blk, 16)[0]
            if tk in sec_map:
                target_key = int(tk)
            h_end = struct.unpack_from("<I", desc_blk, 36)[0]
            r_off = struct.unpack_from("<I", desc_blk, 40)[0]
            r_hdr_end = struct.unpack_from("<I", desc_blk, 44)[0]
            if 28 <= h_end <= 1024:
                hdr_02_end = int(h_end)
            if hdr_02_end <= r_off < 4096:
                first_rec_off = int(r_off)
            if r_hdr_end > first_rec_off and (r_hdr_end - first_rec_off) <= 512:
                sub_hdr_hint = int(r_hdr_end - first_rec_off)
        if len(desc_blk) >= 1260:
            for cand_off in (1256, 924):
                c_val = struct.unpack_from("<I", desc_blk, cand_off)[0]
                if 1 <= c_val <= MAX_COLLECTION_SPECTRA:
                    n_spec_candidates.append(int(c_val))

    if 0x006F in sec_map:
        o6f, l6f = sec_map[0x006F]
        if l6f >= 4:
            c_val = struct.unpack_from("<I", raw, o6f)[0]
            if 1 <= c_val <= MAX_COLLECTION_SPECTRA:
                n_spec_candidates.append(int(c_val))
    if 0x0145 in sec_map:
        o45, l45 = sec_map[0x0145]
        if l45 >= 40:
            c_val = struct.unpack_from("<I", raw, o45 + 36)[0]
            if 1 <= c_val <= MAX_COLLECTION_SPECTRA:
                n_spec_candidates.append(int(c_val))

    if target_key not in sec_map:
        return []
    s_off, s_len = sec_map[target_key]
    if s_len <= first_rec_off + 40:
        return []
    s_blk = raw[s_off : s_off + s_len]

    h_info = _parse_spa_header_block(s_blk[: min(hdr_02_end, len(s_blk))])
    n_pts = int(h_info.get("n_points", 0))
    if not (10 <= n_pts <= MAX_VENDOR_POINTS):
        return []
    data_bytes = n_pts * 4
    payload_bytes = len(s_blk) - first_rec_off

    n_spec: int | None = None
    record_stride: int | None = None
    data_off_in_rec: int | None = None

    for cand_n in n_spec_candidates:
        if payload_bytes >= cand_n * data_bytes and payload_bytes % cand_n == 0:
            stride = payload_bytes // cand_n
            if stride >= data_bytes and (stride - data_bytes) <= 512:
                n_spec = cand_n
                record_stride = stride
                data_off_in_rec = stride - data_bytes
                break

    if n_spec is None:
        for cand_hdr in (sub_hdr_hint + 4, sub_hdr_hint, 100, 96, 64, 80, 128, 0):
            stride = cand_hdr + data_bytes
            if stride > 0 and payload_bytes >= stride and payload_bytes % stride == 0:
                cand_n = payload_bytes // stride
                if 1 <= cand_n <= MAX_COLLECTION_SPECTRA:
                    n_spec = cand_n
                    record_stride = stride
                    data_off_in_rec = cand_hdr
                    break

    if n_spec is None or record_stride is None or data_off_in_rec is None:
        return []

    wn_first = float(h_info.get("wn_first", 4000.0))
    wn_last = float(h_info.get("wn_last", 400.0))
    # Thermo OMNIC .srs 0x012D series payloads store samples in ascending wavenumber order (wn_min -> wn_max),
    # even though the embedded 0x02 header lists (wn_max, wn_min) like .spa/.spg.
    wn_base = np.linspace(min(wn_first, wn_last), max(wn_first, wn_last), n_pts, dtype=np.float64)
    y_hint = str(h_info.get("y_scale_hint", ""))

    if not np.isfinite(wn_base).all():
        raise ValueError(f"Non-finite wavenumber axis in Thermo OMNIC .srs file: {filename}")

    results: list[RawVendorSpectrum] = []
    for idx in range(min(n_spec, MAX_COLLECTION_SPECTRA)):
        rec_base = first_rec_off + idx * record_stride
        y_start = rec_base + data_off_in_rec
        if y_start + data_bytes > len(s_blk):
            raise ValueError(f"Truncated Thermo OMNIC .srs series record #{idx} in {filename}")
        y = np.frombuffer(s_blk, dtype="<f4", count=n_pts, offset=y_start).astype(np.float64)
        validate_spectral_integrity(wn_base, y, filename=f"{filename} (SRS record #{idx})", y_scale=y_hint or "AB")
        rec_title = ""
        if data_off_in_rec >= 32:
            rec_title = _clean_cstr(s_blk[rec_base + 16 : rec_base + min(data_off_in_rec, 80)])
        title = rec_title or (f"{file_title} #{idx + 1}" if file_title else f"{filename} #{idx + 1}")
        y_scale = detect_y_scale(y, y_hint, wavenumbers=wn_base)
        meta = dict(global_meta)
        meta["reader"] = "thermo_srs"
        meta["NPT"] = int(y.size)
        meta["FXV"] = round(float(wn_base[0]), 4)
        meta["LXV"] = round(float(wn_base[-1]), 4)
        meta["subfile_index"] = idx
        meta["SNM_DECODED"] = title
        if "RES" in h_info:
            meta["RES"] = h_info["RES"]
        if "SCANS" in h_info:
            meta["SCANS"] = h_info["SCANS"]
        results.append(
            RawVendorSpectrum(
                wavenumbers=wn_base.copy(),
                intensity=y,
                y_scale=y_scale,
                vendor_format="thermo_srs",
                title=title,
                metadata=meta,
            )
        )
    return results


def parse_thermo_spa_bytes(raw: bytes, filename: str = "spectrum.spa") -> list[RawVendorSpectrum]:
    """Zero-dependency parser for Thermo OMNIC `.spa`, `.spg`, and `.srs` (Spectral Exte) binary files."""
    if not is_thermo_spa_or_spg(raw):
        raise ValueError(f"Not a valid Thermo OMNIC .spa/.spg/.srs file: {filename}")
    is_group = raw[:32].startswith(b"Spectral Group File")
    is_exte = raw[:32].startswith(b"Spectral Exte File")
    file_title = _clean_cstr(raw[30:286])

    # Number of directory sections is at offset 294 (uint16), table starts at offset 304
    # Standard .spa/.spg uses 16-byte entries (<HII...); .srs Spectral Exte uses 22-byte entries (<HQIII)
    n_sections = struct.unpack_from("<H", raw, 294)[0]
    if n_sections == 0 or n_sections > 4096:
        raise ValueError(f"Invalid Thermo OMNIC section count ({n_sections}) in {filename}")

    entry_stride = 22 if is_exte else 16
    if 304 + n_sections * entry_stride > len(raw):
        raise ValueError(f"Truncated Thermo OMNIC section directory in {filename}")

    sections: list[tuple[int, int, int]] = []
    pos = 304
    for _ in range(n_sections):
        if is_exte:
            key, offset, length = struct.unpack_from("<HQI", raw, pos)
        else:
            key, offset, length = struct.unpack_from("<HII", raw, pos)
        pos += entry_stride
        if key != 0 and (offset > 0 or length > 0):
            if offset > len(raw) or length > len(raw) or offset + length > len(raw):
                raise ValueError(
                    f"Truncated Thermo OMNIC section 0x{key:04X} (offset={offset}, len={length}, file={len(raw)}) in {filename}"
                )
            if offset > 0 and length > 0:
                sections.append((int(key), int(offset), int(length)))

    # Collect comments / instrument metadata across text sections (0x04, 0x1B, 0x1D)
    global_meta: dict[str, Any] = {
        "file": filename,
        "reader": "thermo_srs" if is_exte else ("thermo_spg" if is_group else "thermo_spa"),
        "vendor": "Thermo Fisher OMNIC",
    }
    if file_title:
        global_meta["SNM_DECODED"] = file_title
        global_meta["title"] = file_title

    for key, off, length in sections:
        sec_view = memoryview(raw)[off : off + length]
        if length >= 64 and _max_consecutive_byte_run(sec_view, 0xFF) >= 64:
            raise ValueError(
                f"Corrupted 0xFF-filled region detected in Thermo OMNIC section 0x{key:04X} of {filename}"
            )
        if key in (0x0066, 0x0067) and length >= 4 and length % 4 == 0:
            ifg = np.frombuffer(raw, dtype="<f4", count=length // 4, offset=off)
            if not np.isfinite(ifg).all():
                raise ValueError(f"Non-finite (NaN/Inf) values in Thermo OMNIC section 0x{key:04X} of {filename}")
            if np.all(ifg == 0.0) or (
                ifg.size >= 20 and _max_consecutive_value_run(ifg, 0.0) >= max(16, int(math.ceil(0.03 * ifg.size)))
            ):
                raise ValueError(
                    f"Abnormal exact-0.0 run in Thermo OMNIC interferogram section 0x{key:04X} of {filename}"
                )
        if key in (0x04, 0x1B, 0x1D):
            if length >= 16 and _max_consecutive_byte_run(sec_view, 0xFF) >= 16:
                raise ValueError(
                    f"Corrupted 0xFF-filled text detected in Thermo OMNIC section 0x{key:04X} of {filename}"
                )
            txt = _clean_cstr(raw[off : off + min(length, 4096)])
            if txt:
                if key == 0x04:
                    global_meta.setdefault("COMMENTS", txt)
                else:
                    global_meta.setdefault("INS", txt)
                    if "ATR" in txt.upper():
                        global_meta.setdefault("ACC", txt)

    if is_exte:
        srs_results = _parse_thermo_srs_series(raw, sections, global_meta, file_title, filename)
        if srs_results:
            return srs_results
        if any(k in (0x012C, 0x012D) for k, _, _ in sections):
            raise ValueError(f"Failed to decode Thermo OMNIC .srs series section in {filename}")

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
        if "n_points" in h_info and n_pts > n_floats:
            raise ValueError(f"Truncated Thermo OMNIC data block ({n_floats} < {n_pts} points) in {filename}")
        if 10 <= n_pts <= n_floats:
            y = y[:n_pts]
        wn = np.linspace(float(wn_first), float(wn_last), y.size, dtype=np.float64)
        validate_spectral_integrity(wn, y, filename=filename, y_scale=str(h_info.get("y_scale_hint", "")) or "AB")

        spa_y_hint = str(h_info.get("y_scale_hint", ""))
        if h_info.get("y_unit_code") == 0x10:
            fin_y = y[np.isfinite(y)]
            if fin_y.size >= 10:
                p50_y, p95_y = float(np.percentile(fin_y, 50)), float(np.percentile(fin_y, 95))
                if float(np.min(fin_y)) >= -0.25 and p50_y < 0.25 and p95_y < 1.5 and float(np.max(fin_y)) < 3.0:
                    spa_y_hint = "AB"
        y_scale = detect_y_scale(y, spa_y_hint, wavenumbers=wn)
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
    if fversn == 0x4D and len(raw) >= 256:
        fnpts_f, ffirst, flast = struct.unpack_from("<fff", raw, 4)
        if not (np.isfinite(fnpts_f) and np.isfinite(ffirst) and np.isfinite(flast)):
            return False
        fnpts = int(round(fnpts_f))
        return (
            10 <= fnpts <= MAX_VENDOR_POINTS
            and abs(fnpts_f - fnpts) < 1e-3
            and (abs(flast - ffirst) > 1.0 or bool(raw[0] & 0xC0))
        )
    return False


def _decode_spc_y(
    buf: bytes,
    offset: int,
    n_pts: int,
    fexp: int,
    is_16bit: bool,
    *,
    word_swap_32: bool = False,
) -> tuple[np.ndarray, int]:
    """Decode GRAMS SPC Y array (IEEE-754 float32 or fixed-point int32/int16; supports old 0x4D word-swapped int32)."""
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
    if word_swap_32:
        # Old 1986 Galactic LabCalc 0x4D format stores 32-bit signed integers with swapped 16-bit words (hi16, lo16)
        raw_u16 = np.frombuffer(buf, dtype="<u2", count=n_pts * 2, offset=offset).reshape(-1, 2)
        raw_i = ((raw_u16[:, 0].astype(np.uint32) << 16) | raw_u16[:, 1].astype(np.uint32)).view(np.int32).astype(
            np.float64
        )
    else:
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
        # Old 0x4D 224-byte header (1986 Galactic LabCalc/SpectraCalc format)
        fexper = 0
        fexp = struct.unpack_from("<h", raw, 2)[0]
        fnpts = int(round(struct.unpack_from("<f", raw, 4)[0]))
        ffirst, flast = struct.unpack_from("<ff", raw, 8)
        fnsub = MAX_COLLECTION_SPECTRA if bool(ftflgs & 0x04) else 1
        fxtype, fytype = raw[16], raw[17]
        fres_str = _clean_cstr(raw[24:32])
        fsource = ""
        fmemo = _clean_cstr(raw[64:194])
        fcmnt = ""
        pos = 224

    if fnpts < 10 or fnpts > MAX_VENDOR_POINTS:
        raise ValueError(f"Invalid SPC point count ({fnpts}) in {filename}")
    if not (np.isfinite(ffirst) and np.isfinite(flast)):
        raise ValueError(f"Non-finite SPC wavenumber bounds in {filename}")

    # Optional global X array when TXVALS is set and TXYXYS is NOT set
    global_x: np.ndarray | None = None
    if has_txvals and not has_txyxys:
        x_bytes = fnpts * 4
        if pos + x_bytes > len(raw):
            raise ValueError(f"Truncated SPC global X array in {filename}")
        global_x = np.frombuffer(raw, dtype="<f4", count=fnpts, offset=pos).astype(np.float64)
        if not np.isfinite(global_x).all():
            raise ValueError(f"Non-finite (NaN/Inf) SPC global X values in {filename}")
        pos += x_bytes

    y_hint = _SPC_Y_TYPE_MAP.get(int(fytype), "")
    if y_hint == "INTERFEROGRAM":
        raise ValueError(f"GRAMS .spc file contains an unprocessed interferogram (fytype=1), not an FTIR spectrum: {filename}")
    if not y_hint and fversn == 0x4B and bool(ftflgs & 0x20):
        # TALABS flag: fcatxt (raw[232:262]) stores NUL-separated X, Y, Z custom axis labels
        axis_parts = [p.decode("latin-1", errors="ignore").strip() for p in raw[232:262].split(b"\x00")]
        if len(axis_parts) >= 2 and axis_parts[1]:
            y_hint = axis_parts[1]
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
    target_nsub = min(fnsub, MAX_COLLECTION_SPECTRA)
    for sub_i in range(target_nsub):
        if pos + 32 > len(raw):
            if fversn == 0x4B or sub_i == 0 or pos < len(raw):
                raise ValueError(f"Truncated GRAMS .spc subfile header #{sub_i} in {filename}")
            break
        # 32-byte subfile header: subflgs(B), subexp(b), subindx(H), subtime(f), subnext(f), subnois(f), subnpts(I), subscan(I), subwlevel(f)
        sub_flgs, sub_exp, _sub_idx, _sub_time, _sub_next, _sub_nois, sub_npts, sub_scan, _ = struct.unpack_from(
            "<BbHfffIIf", raw, pos
        )
        pos += 32

        eff_npts = int(sub_npts) if (has_txyxys and 10 <= sub_npts <= MAX_VENDOR_POINTS) else int(fnpts)
        if fexp == -128 or (has_txyxys and sub_exp == -128):
            eff_exp = -128
        elif has_txyxys or (fversn == 0x4D and bool(sub_flgs & 0x01)):
            eff_exp = int(sub_exp)
        else:
            eff_exp = int(fexp)

        if has_txyxys:
            x_bytes = eff_npts * 4
            if pos + x_bytes > len(raw):
                raise ValueError(f"Truncated GRAMS .spc subfile #{sub_i} X array in {filename}")
            wn = np.frombuffer(raw, dtype="<f4", count=eff_npts, offset=pos).astype(np.float64)
            pos += x_bytes
        elif global_x is not None:
            wn = global_x.copy()
        else:
            wn = np.linspace(float(ffirst), float(flast), eff_npts, dtype=np.float64)

        y_is_16 = is_16bit and not bool(sub_flgs & 0x08)
        y_nbytes = eff_npts * (2 if (y_is_16 and eff_exp != -128) else 4)
        if pos + y_nbytes > len(raw):
            raise ValueError(f"Truncated GRAMS .spc subfile #{sub_i} Y payload in {filename}")
        if b"\xff" * 64 in raw[pos : pos + y_nbytes]:
            raise ValueError(f"Corrupted 0xFF-filled payload detected in GRAMS .spc subfile #{sub_i} of {filename}")
        y, pos = _decode_spc_y(raw, pos, eff_npts, eff_exp, y_is_16, word_swap_32=(fversn == 0x4D))
        validate_spectral_integrity(wn, y, filename=f"{filename} (subfile #{sub_i})", y_scale=y_hint or "AB")
        y_scale = detect_y_scale(y, y_hint, wavenumbers=wn)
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

    if fversn == 0x4B:
        flogoff = struct.unpack_from("<I", raw, 248)[0]
        if flogoff > 0:
            if flogoff + 64 > len(raw):
                raise ValueError(f"Truncated GRAMS .spc log block (flogoff={flogoff}) in {filename}")
            if _max_consecutive_byte_run(memoryview(raw)[flogoff:], 0xFF) >= 64:
                raise ValueError(f"Corrupted 0xFF-filled GRAMS .spc log block in {filename}")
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
    """Decode PerkinElmer binary PEPE block stream (`.sp` 2D spectrum & `.fsm` 4D imaging cube)."""
    if len(raw) < 48 or raw[:4] != b"PEPE":
        raise ValueError(f"Invalid PerkinElmer PEPE header: {filename}")
    # File header: "PEPE" (4 bytes) + 40 bytes description/signature = 44 bytes
    desc = _clean_cstr(raw[4:44])
    first_blk_id = struct.unpack_from("<H", raw, 44)[0]
    if desc.startswith("DataSet - 4D") or first_blk_id == 5100:
        return _parse_pepe_fsm_binary(raw, filename)

    pos = 44
    n_bytes = len(raw)

    x_first: float | None = None
    x_last: float | None = None
    dx: float | None = None
    n_pts: int | None = None
    y_arr: np.ndarray | None = None
    x_unit = ""
    y_unit_hint = ""
    meta_text_hint = ""
    alias = ""
    meta: dict[str, Any] = {
        "file": filename,
        "reader": "perkinelmer_sp_binary",
        "vendor": "PerkinElmer",
        "PEPE_DESC": desc,
    }

    def _parse_member_block(blk_id: int, blk: bytes) -> None:
        nonlocal x_first, x_last, dx, n_pts, y_arr, x_unit, y_unit_hint, meta_text_hint, alias
        # Legacy/canonical member IDs (29975..29995) AND Spectrum 10 / Frontier / Spotlight IDs (35698..35713):
        if blk_id in (29983, 35698):
            if len(blk) >= 18:
                x_first, x_last = struct.unpack_from("<dd", blk, 2)
            elif len(blk) >= 16:
                x_first, x_last = struct.unpack_from("<dd", blk, 0)
        elif blk_id in (29984, 35700):
            if len(blk) >= 10:
                dx = struct.unpack_from("<d", blk, 2)[0]
            elif len(blk) >= 8:
                dx = struct.unpack_from("<d", blk, 0)[0]
        elif blk_id in (29985, 35701):
            if len(blk) >= 6:
                n_pts = struct.unpack_from("<I", blk, 2)[0]
            elif len(blk) >= 4:
                n_pts = struct.unpack_from("<I", blk, 0)[0]
        elif blk_id in (29987, 35708):
            arr_off = 0
            if len(blk) >= 6:
                tag = struct.unpack_from("<H", blk, 0)[0]
                dlen = struct.unpack_from("<i", blk, 2)[0]
                if tag in (29974, 29987, 1, 2, 3, 4, 5):
                    if dlen <= 0 or dlen % 8 != 0 or 6 + dlen > len(blk):
                        raise ValueError(f"Truncated PerkinElmer PEPE data block ({blk_id}): {filename}")
                    arr_off = 6
                    cnt = dlen // 8
                else:
                    if len(blk) % 8 != 0:
                        raise ValueError(f"Misaligned PerkinElmer PEPE data block ({blk_id}): {filename}")
                    cnt = len(blk) // 8
            else:
                raise ValueError(f"Truncated PerkinElmer PEPE data block ({blk_id}): {filename}")
            if not (10 <= cnt <= MAX_VENDOR_POINTS):
                raise ValueError(f"Invalid PerkinElmer PEPE point count ({cnt}): {filename}")
            y_arr = np.frombuffer(blk, dtype="<f8", count=cnt, offset=arr_off).copy()
        elif blk_id == 35703 and len(blk) >= 4:
            slen = struct.unpack_from("<H", blk, 2)[0]
            if 4 + slen <= len(blk):
                x_unit = blk[4 : 4 + slen].decode("latin-1", errors="ignore").strip("\x00 ").strip()
        elif blk_id in (29981, 35704) and len(blk) >= 4:
            slen = struct.unpack_from("<H", blk, 2)[0]
            raw_u = blk[4 : 4 + slen] if 4 + slen <= len(blk) else blk[4:]
            y_unit_hint = raw_u.decode("latin-1", errors="ignore").strip("\x00 ").strip()
        elif blk_id in (29995, 35713) and len(blk) >= 4:
            slen = struct.unpack_from("<H", blk, 2)[0]
            raw_a = blk[4 : 4 + slen] if 4 + slen <= len(blk) else blk[4:]
            alias = raw_a.decode("latin-1", errors="ignore").strip("\x00 ").strip()
        elif blk_id == 29975:
            if len(blk) >= 10:
                meta["RES"] = round(float(struct.unpack_from("<d", blk, 2)[0]), 3)
            elif len(blk) >= 8:
                meta["RES"] = round(float(struct.unpack_from("<d", blk, 0)[0]), 3)
        elif blk_id == 35711:
            meta_text_hint = blk.decode("latin-1", errors="ignore")

    steps = 0
    while pos < n_bytes and steps < 50000:
        if pos + 6 > n_bytes:
            raise ValueError(f"Truncated PerkinElmer PEPE block header at offset {pos}: {filename}")
        steps += 1
        blk_id, blk_len = struct.unpack_from("<Hi", raw, pos)
        pos += 6
        if blk_len < 0 or pos + blk_len > n_bytes:
            raise ValueError(f"Truncated PerkinElmer PEPE block (id={blk_id}, len={blk_len}): {filename}")

        if blk_id in (120, 121, 122, 123, 124, 125, 126):
            container_end = pos + blk_len
            inner_pos = pos
            while inner_pos < container_end and steps < 50000:
                if container_end - inner_pos == 2 and raw[inner_pos:container_end] == b"\x00\x00":
                    inner_pos = container_end
                    break
                if inner_pos + 6 > container_end:
                    raise ValueError(f"Truncated PerkinElmer PEPE inner block header at {inner_pos}: {filename}")
                steps += 1
                ib_id, ib_len = struct.unpack_from("<Hi", raw, inner_pos)
                inner_pos += 6
                if ib_len < 0 or inner_pos + ib_len > container_end:
                    raise ValueError(f"Truncated PerkinElmer PEPE inner block (id={ib_id}, len={ib_len}): {filename}")
                _parse_member_block(ib_id, raw[inner_pos : inner_pos + ib_len])
                inner_pos += ib_len
                # PerkinElmer Spectrum 10 / Frontier firmware quirk: member blocks 35714 (0x8B82) and 35715 (0x8B83)
                # over-count their declared int32 length by exact +4 bytes (counting the length field itself).
                # When 35715 immediately follows 35714 inside the container, 35715's header begins at inner_pos - 4
                # and its declared end aligns with container_end + 4 (or container_end).
                if ib_id == 35714 and inner_pos < container_end and (inner_pos - 4) >= pos:
                    if (inner_pos - 4) + 6 <= container_end:
                        nxt_id, nxt_len = struct.unpack_from("<Hi", raw, inner_pos - 4)
                        if nxt_id == 35715 and nxt_len >= 4:
                            nxt_decl_end = (inner_pos - 4) + 6 + nxt_len
                            if nxt_decl_end in (container_end, container_end + 4):
                                _parse_member_block(35715, raw[inner_pos + 2 : container_end])
                                inner_pos = container_end
                                break
            pos = container_end
            continue

        if blk_len >= 64 and _max_consecutive_byte_run(memoryview(raw)[pos : pos + blk_len], 0xFF) >= 64:
            raise ValueError(f"Corrupted 0xFF-filled PerkinElmer PEPE block (id={blk_id}): {filename}")
        _parse_member_block(blk_id, raw[pos : pos + blk_len])
        pos += blk_len

    if y_arr is None or y_arr.size < 10:
        raise ValueError(f"No valid DataSetData block found in PerkinElmer PEPE file: {filename}")
    if not np.all(np.isfinite(y_arr)):
        raise ValueError(f"Non-finite (NaN/Inf) intensity values in PerkinElmer PEPE file: {filename}")
    if n_pts is not None and int(n_pts) != int(y_arr.size):
        raise ValueError(f"PerkinElmer PEPE point count mismatch ({y_arr.size} vs declared {n_pts}): {filename}")

    if x_first is not None and x_last is not None and np.isfinite(x_first) and np.isfinite(x_last) and abs(x_last - x_first) > 1e-6:
        wn = np.linspace(float(x_first), float(x_last), y_arr.size, dtype=np.float64)
    elif x_first is not None and dx is not None and np.isfinite(x_first) and np.isfinite(dx) and abs(dx) > 1e-9:
        wn = float(x_first) + np.arange(y_arr.size, dtype=np.float64) * float(dx)
    else:
        raise ValueError(f"Missing wavenumber axis metadata in PerkinElmer PEPE file: {filename}")

    validate_spectral_integrity(wn, y_arr, filename=filename, y_scale=y_unit_hint or "AB")

    xu_low = x_unit.lower()
    if "um" in xu_low or "microm" in xu_low or "\xb5m" in xu_low:
        if np.any(wn <= 0.0):
            raise ValueError(f"Invalid non-positive micrometer wavelength in PerkinElmer PEPE file: {filename}")
        wn = 10000.0 / wn
    elif xu_low == "nm" or "nanom" in xu_low:
        if np.any(wn <= 0.0):
            raise ValueError(f"Invalid non-positive nanometer wavelength in PerkinElmer PEPE file: {filename}")
        wn = 1e7 / wn

    eff_hint = y_unit_hint
    if meta_text_hint:
        ml = meta_text_hint.lower()
        if "ratio (%r)" in ml and eff_hint.strip().upper() in ("", "%T", "T", "TRANSMITTANCE"):
            eff_hint = "REFLECTANCE"
        elif not eff_hint:
            if "%r" in ml or "reflectance" in ml:
                eff_hint = "REFLECTANCE"
            elif "%t" in ml or "transmittance" in ml:
                eff_hint = "%T"
            elif "absorbance" in ml:
                eff_hint = "A"
    y_scale = detect_y_scale(y_arr, eff_hint, wavenumbers=wn)
    title = alias or filename
    meta["NPT"] = int(y_arr.size)
    meta["FXV"] = round(float(wn[0]), 4)
    meta["LXV"] = round(float(wn[-1]), 4)
    meta["SNM_DECODED"] = title
    meta["title"] = title
    if x_unit:
        meta["XUNITS"] = x_unit
    if y_unit_hint:
        meta["YUNITS"] = y_unit_hint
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


def _parse_pepe_fsm_binary(raw: bytes, filename: str) -> list[RawVendorSpectrum]:
    """Decode PerkinElmer `.fsm` 4D constant-interval IR imaging cube (`PEPEDataSet - 4DConst3DInterval`)."""
    desc = _clean_cstr(raw[4:44])
    pos = 44
    n_bytes = len(raw)

    n_x: int | None = None
    n_y: int | None = None
    n_z: int | None = None
    z_start: float | None = None
    z_end: float | None = None
    cube_name = ""
    y_unit_hint = ""
    pixels: list[np.ndarray] = []

    steps = 0
    while pos < n_bytes and steps < 200000:
        if pos + 6 > n_bytes:
            raise ValueError(f"Truncated PerkinElmer FSM block header at offset {pos}: {filename}")
        steps += 1
        blk_id, blk_len = struct.unpack_from("<Hi", raw, pos)
        pos += 6
        if blk_len < 0 or pos + blk_len > n_bytes:
            raise ValueError(f"Truncated PerkinElmer FSM block (id={blk_id}, len={blk_len}): {filename}")
        blk = raw[pos : pos + blk_len]
        pos += blk_len

        if blk_id == 5100:
            if len(blk) < 2:
                raise ValueError(f"Truncated PerkinElmer FSM header block 5100: {filename}")
            name_len = struct.unpack_from("<h", blk, 0)[0]
            if name_len < 0 or 2 + name_len + 92 > len(blk):
                raise ValueError(f"Malformed PerkinElmer FSM header block 5100: {filename}")
            cube_name = blk[2 : 2 + name_len].decode("latin-1", errors="ignore").strip("\x00 ")
            vals = struct.unpack_from("<ddddddddddiii", blk, 2 + name_len)
            z_start = float(vals[3])
            z_end = float(vals[4])
            n_x = int(vals[10])
            n_y = int(vals[11])
            n_z = int(vals[12])
        elif blk_id == 5104:
            txt_l = blk.decode("latin-1", errors="ignore").lower()
            if "ratio (%r)" in txt_l or "%r" in txt_l or "reflectance" in txt_l:
                y_unit_hint = "REFLECTANCE"
            elif "%t" in txt_l or "transmittance" in txt_l:
                y_unit_hint = "%T"
            elif "kubelka" in txt_l:
                y_unit_hint = "KM"
            elif "absorbance" in txt_l:
                y_unit_hint = "A"
        elif blk_id == 5105:
            if n_z is None or n_z < 10:
                raise ValueError(f"PerkinElmer FSM pixel block 5105 encountered before valid 5100 header: {filename}")
            if len(blk) != 4 * n_z:
                raise ValueError(f"PerkinElmer FSM pixel block size mismatch ({len(blk)} vs {4 * n_z}): {filename}")
            arr = np.frombuffer(blk, dtype="<f4", count=n_z).astype(np.float64)
            if not np.all(np.isfinite(arr)):
                raise ValueError(f"Non-finite (NaN/Inf) intensity values in PerkinElmer FSM pixel: {filename}")
            if np.all(arr == 0.0) or (
                n_z >= 20 and _max_consecutive_value_run(arr, 0.0) >= max(16, int(math.ceil(0.03 * n_z)))
            ):
                raise ValueError(f"Abnormal exact-0.0 run in PerkinElmer FSM pixel: {filename}")
            pixels.append(arr)

    if n_x is None or n_y is None or n_z is None:
        raise ValueError(f"Missing 5100 header block in PerkinElmer FSM file: {filename}")
    if n_x < 1 or n_y < 1 or not (10 <= n_z <= MAX_VENDOR_POINTS):
        raise ValueError(f"Invalid PerkinElmer FSM dimensions ({n_x}x{n_y}x{n_z}): {filename}")
    expected_pixels = n_x * n_y
    if expected_pixels > MAX_COLLECTION_SPECTRA:
        raise ValueError(f"PerkinElmer FSM pixel count ({expected_pixels}) exceeds limit ({MAX_COLLECTION_SPECTRA}): {filename}")
    if len(pixels) != expected_pixels:
        raise ValueError(f"Truncated PerkinElmer FSM cube: got {len(pixels)}/{expected_pixels} pixels in {filename}")
    if z_start is None or z_end is None or not (np.isfinite(z_start) and np.isfinite(z_end)) or abs(z_end - z_start) < 1e-6:
        raise ValueError(f"Invalid wavenumber range in PerkinElmer FSM file: {filename}")

    wn = np.linspace(float(z_start), float(z_end), n_z, dtype=np.float64)
    y_scale = detect_y_scale(pixels[0], y_unit_hint, wavenumbers=wn)

    out: list[RawVendorSpectrum] = []
    for idx, y_arr in enumerate(pixels):
        ix = idx // n_y
        iy = idx % n_y
        title = f"{cube_name or filename} [{ix},{iy}]"
        meta: dict[str, Any] = {
            "file": filename,
            "reader": "perkinelmer_fsm",
            "vendor": "PerkinElmer",
            "PEPE_DESC": desc,
            "NPT": int(n_z),
            "FXV": round(float(wn[0]), 4),
            "LXV": round(float(wn[-1]), 4),
            "FSM_SHAPE": [n_x, n_y, n_z],
            "SPECTRUM_INDEX": idx,
            "SPECTRUM_TOTAL": expected_pixels,
            "SNM_DECODED": title,
            "title": title,
        }
        out.append(
            RawVendorSpectrum(
                wavenumbers=wn.copy(),
                intensity=y_arr,
                y_scale=y_scale,
                vendor_format="perkinelmer_fsm",
                title=title,
                metadata=meta,
            )
        )
    return out


def _parse_pe_ascii(raw: bytes, filename: str) -> list[RawVendorSpectrum]:
    """Decode PerkinElmer ASCII `.sp`/`.asc` (#HDR / #GR / #DATA) files with strict corruption rejection."""
    if b"\x00" in raw:
        raise ValueError(f"Binary NUL bytes detected in PerkinElmer ASCII file: {filename}")
    if any((b < 32 and b not in (9, 10, 12, 13, 26)) or b == 127 for b in raw):
        raise ValueError(f"Binary control bytes detected in PerkinElmer ASCII file: {filename}")
    try:
        text = raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        text = raw.decode("cp1252", errors="replace")
    if "\ufffd" in text:
        raise ValueError(f"Corrupted non-text bytes (U+FFFD) detected in PerkinElmer ASCII file: {filename}")

    lines = text.splitlines()
    meta: dict[str, Any] = {
        "file": filename,
        "reader": "perkinelmer_sp_ascii",
        "vendor": "PerkinElmer",
    }
    in_data = False
    in_gr = False
    gr_lines: list[str] = []
    trailing_comment_only = False
    xs: list[float] = []
    ys: list[float] = []
    y_hint = ""
    declared_npoints: int | None = None

    for line in lines:
        s = line.strip()
        if not s:
            continue
        up = s.upper()
        if not in_data and up.startswith("#DATA"):
            in_data = True
            in_gr = False
            continue
        if not in_data:
            if up.startswith("#GR"):
                in_gr = True
                continue
            if in_gr:
                gr_lines.append(s)
            if ":" in s:
                k, v = s.split(":", 1)
                k_up = k.strip().lstrip("#").upper()
                v_clean = v.strip()
                meta[k_up] = v_clean
                if any(tok in k_up for tok in ("YUNIT", "ORDINATE", "Y-AXIS", "Y AXIS", "DATA TYPE", "YLABEL")):
                    y_hint = v_clean
                elif k_up == "NPOINTS":
                    m_i = re.search(r"(\d+)", v_clean)
                    if m_i:
                        declared_npoints = int(m_i.group(1))
            elif up in ("A", "AB", "ABS", "ABSORBANCE", "%T", "T%", "T", "TRANSMITTANCE", "%R", "R%", "REFLECTANCE", "KM", "KUBELKA-MUNK", "LOG(1/R)"):
                y_hint = s
            continue

        # Strictly parse every non-empty row inside #DATA (never silently skip malformed or NaN/Inf lines)
        if s.startswith("#"):
            trailing_comment_only = True
            continue
        if trailing_comment_only:
            raise ValueError(f"Unexpected non-comment line after footer in PerkinElmer ASCII file {filename}: {s[:60]!r}")
        parts = re.split(r"[\s,;]+", s)
        if len(parts) < 2:
            raise ValueError(f"Malformed or truncated #DATA row in PerkinElmer ASCII file {filename}: {s[:60]!r}")
        try:
            xv = float(parts[0])
            yv = float(parts[1])
        except ValueError as exc:
            raise ValueError(f"Non-numeric #DATA row in PerkinElmer ASCII file {filename}: {s[:60]!r}") from exc
        if not (np.isfinite(xv) and np.isfinite(yv)):
            raise ValueError(f"Non-finite (NaN/Inf) #DATA row in PerkinElmer ASCII file {filename}: {s[:60]!r}")
        xs.append(xv)
        ys.append(yv)

    # Extract declared NPOINTS from standard PEDS #GR block (gr_lines[6] when >= 7 entries: xunit, yunit, yscale, yoff, firstx, deltax, npoints)
    if declared_npoints is None and len(gr_lines) >= 7:
        if re.fullmatch(r"\d+", gr_lines[6]):
            cand_n = int(gr_lines[6])
            if 10 <= cand_n <= MAX_VENDOR_POINTS:
                declared_npoints = cand_n

    if not in_data or len(xs) < 10:
        raise ValueError(f"PerkinElmer ASCII .sp file yielded < 10 points: {filename}")
    if declared_npoints is not None and len(xs) != declared_npoints:
        raise ValueError(
            f"PerkinElmer ASCII point count mismatch ({len(xs)} decoded vs declared NPOINTS={declared_npoints}): {filename}"
        )

    wn = np.asarray(xs, dtype=np.float64)
    y = np.asarray(ys, dtype=np.float64)
    y_scale = detect_y_scale(y, y_hint, wavenumbers=wn)
    validate_spectral_integrity(wn, y, filename=filename, y_scale=y_scale, strict_zero_runs=False)
    meta["NPT"] = int(y.size)
    meta["FXV"] = round(float(wn[0]), 4)
    meta["LXV"] = round(float(wn[-1]), 4)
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
    # Reject binary / corrupted files containing NUL or unexpected C0 control bytes anywhere in the payload
    if b"\x00" in raw:
        raise ValueError(f"Binary NUL bytes detected in tabular parser for {filename}")
    if any((b < 32 and b not in (9, 10, 12, 13, 26)) or b == 127 for b in raw):
        raise ValueError(f"Binary control bytes detected in tabular parser for {filename}")

    try:
        text = raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        text = raw.decode("cp1252", errors="replace")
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
    x_units_hdr = ""
    vendor_tag = ""
    declared_npoints: int | None = None

    _META_PAIR_KEYS = {
        "TITLE", "DATA TYPE", "ORIGIN", "OWNER", "DATE", "TIME",
        "SPECTROMETER/DATA SYSTEM", "LOCALE", "RESOLUTION", "DELTAX",
        "XUNITS", "YUNITS", "YUNIT", "XLABEL", "YLABEL", "FILETYPE",
        "FIRSTX", "LASTX", "NPOINTS", "FIRSTY", "MAXY", "MINY",
        "DISPLAYDIRECTION", "PEAKDIRECTION", "Y-AXIS", "Y AXIS", "ORDINATE",
    }

    # Separate metadata header lines from numeric data rows (supports both '.' and European ',' decimals)
    num_row_re = re.compile(
        r"^\s*[-+]?(?:\d+[.,]?\d*|[.,]\d+)(?:[eE][-+]?\d+)?[\s,;]+[-+]?(?:\d+[.,]?\d*|[.,]\d+)"
    )
    nonfinite_tok_re = re.compile(r"(?:^|[\s,;])[-+]?(?:nan|inf|infinity)(?:$|[\s,;])", re.IGNORECASE)
    started_data = False
    trailing_comment_only = False
    in_vendor_footer = False
    for line in lines:
        s = line.strip()
        if not s:
            continue
        if not started_data and num_row_re.match(s):
            started_data = True
            numeric_lines.append(s)
            continue
        if started_data:
            if not in_vendor_footer and nonfinite_tok_re.search(s):
                raise ValueError(f"Non-finite (NaN/Inf) data row detected in tabular file {filename}: {s[:60]!r}")
            if not trailing_comment_only and num_row_re.match(s):
                numeric_lines.append(s)
                continue
            # JASCO Spectra Manager ASCII extended metadata footer ('##### Extended Information')
            if s.startswith("#####") and "\ufffd" not in s:
                trailing_comment_only = True
                in_vendor_footer = True
                continue
            if in_vendor_footer:
                if "\ufffd" in s:
                    raise ValueError(f"Corrupted UTF-8 bytes in tabular vendor footer of {filename}: {s[:60]!r}")
                # Extract instrument metadata from structured footer lines (e.g. 'Resolution\t4 cm-1')
                if "\t" in s:
                    fk, fv = (part.strip() for part in s.split("\t", 1))
                    fk_up = fk.upper()
                    if fv:
                        if fk_up == "RESOLUTION" and "RES" not in meta:
                            m_f = re.search(r"(\d+(?:[.,]\d+)?)", fv)
                            if m_f:
                                meta["RES"] = float(m_f.group(1).replace(",", "."))
                        elif fk_up in ("ACCUMULATION", "SCANS") and "SCANS" not in meta:
                            m_i = re.search(r"(\d+)", fv)
                            if m_i:
                                meta["SCANS"] = int(m_i.group(1))
                        elif fk_up == "ACCESSORY" and "ACC" not in meta:
                            meta["ACC"] = fv
                        elif fk_up == "INCIDENT ANGLE" and "INCIDENCE_ANGLE_DEG" not in meta:
                            m_f = re.search(r"(\d+(?:[.,]\d+)?)", fv)
                            if m_f:
                                meta["INCIDENCE_ANGLE_DEG"] = float(m_f.group(1).replace(",", "."))
                        elif fk_up == "MODEL NAME" and "INS" not in meta:
                            meta["INS"] = fv
                        elif fk_up == "VERTICAL AXIS" and not y_hint:
                            y_hint = fv
                continue
            # Allow only clean comment footers (starting with '#') after data ends; reject arbitrary garbage/truncation
            if s.startswith("#") and "\ufffd" not in s:
                trailing_comment_only = True
                continue
            raise ValueError(f"Corrupted or non-numeric data line after tabular data start in {filename}: {s[:60]!r}")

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

        if up in ("XYDATA", "XYPOINTS", "#DATA"):
            header_cols = []
            continue

        # Key-value metadata extraction (resolution, scans, crystal, aperture, angle, explicit Y units)
        kv = re.match(r"^[#;\s]*([A-Za-z0-9 _/\-]{2,32})\s*[:=]\s*(.+)$", s)
        if kv:
            k_norm = kv.group(1).strip().upper()
            v_str = kv.group(2).strip()
            if "RESOLUTION" in k_norm or k_norm == "RES":
                m_f = re.search(r"(\d+(?:[.,]\d+)?)", v_str)
                if m_f:
                    meta["RES"] = float(m_f.group(1).replace(",", "."))
            elif "SCAN" in k_norm:
                m_i = re.search(r"(\d+)", v_str)
                if m_i:
                    meta["SCANS"] = int(m_i.group(1))
            elif any(w in k_norm for w in ("CRYSTAL", "ACCESSORY", "MODE", "SAMPLING", "ATR")):
                meta["ACC"] = v_str
            elif "APERTURE" in k_norm:
                meta["APT"] = v_str
            elif "ANGLE" in k_norm:
                m_f = re.search(r"(\d+(?:[.,]\d+)?)", v_str)
                if m_f:
                    meta["INCIDENCE_ANGLE_DEG"] = float(m_f.group(1).replace(",", "."))
            elif "INSTRUMENT" in k_norm or "SPECTROMETER" in k_norm:
                meta["INS"] = v_str
            elif "TITLE" in k_norm or "SAMPLE" in k_norm:
                meta["SNM_DECODED"] = v_str
            elif k_norm == "NPOINTS":
                m_i = re.search(r"(\d+)", v_str)
                if m_i:
                    declared_npoints = int(m_i.group(1))
            elif k_norm == "XUNITS":
                x_units_hdr = v_str
            elif any(tok in k_norm for tok in ("YUNIT", "YUNITS", "YLABEL", "Y-AXIS", "Y AXIS", "ORDINATE", "FILETYPE", "DATA TYPE")):
                y_hint = v_str
        else:
            # Candidate 2-column metadata pair (e.g. JASCO 'YUNITS\tABSORBANCE', Agilent 'YLabel,Absorbance') or column header
            delim_try = _sniff_delimiter([s])
            cols = [c.strip().strip('"').strip("'") for c in (s.split(delim_try) if delim_try else s.split())]
            if len(cols) >= 2:
                c0_up = cols[0].upper()
                if c0_up in _META_PAIR_KEYS:
                    v_pair = cols[1].strip()
                    if c0_up in ("YLABEL", "YUNIT", "YUNITS", "FILETYPE", "Y-AXIS", "Y AXIS", "ORDINATE") and v_pair:
                        y_hint = v_pair
                    elif c0_up == "XUNITS" and v_pair:
                        x_units_hdr = v_pair
                    elif c0_up == "NPOINTS" and v_pair:
                        m_i = re.search(r"(\d+)", v_pair)
                        if m_i:
                            declared_npoints = int(m_i.group(1))
                    elif c0_up == "LOCALE" and v_pair:
                        meta["LOCALE"] = v_pair
                    elif c0_up == "TITLE" and v_pair:
                        meta["SNM_DECODED"] = v_pair
                    elif c0_up == "RESOLUTION" and v_pair:
                        m_f = re.search(r"(\d+(?:[.,]\d+)?)", v_pair)
                        if m_f:
                            meta["RES"] = float(m_f.group(1).replace(",", "."))
                else:
                    header_cols = cols

    if len(numeric_lines) < 10:
        raise ValueError(f"Tabular file {filename} yielded fewer than 10 numeric data rows.")
    if len(numeric_lines) > MAX_VENDOR_POINTS:
        raise ValueError(f"Tabular file {filename} exceeds maximum point limit ({MAX_VENDOR_POINTS}).")
    if declared_npoints is not None and len(numeric_lines) != declared_npoints:
        raise ValueError(
            f"Tabular file {filename} point count mismatch ({len(numeric_lines)} vs declared NPOINTS={declared_npoints})."
        )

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
            except ValueError as exc:
                raise ValueError(f"Malformed numeric token {tok!r} in tabular file {filename}") from exc
            if not np.isfinite(v_f):
                raise ValueError(f"Non-finite (NaN/Inf) numeric value {tok!r} in tabular file {filename}")
            vals.append(v_f)
        if len(vals) < 2:
            raise ValueError(f"Truncated tabular row with <2 columns in {filename}: {ln[:60]!r}")
        if n_cols_expected is None:
            n_cols_expected = len(vals)
        elif len(vals) != n_cols_expected:
            raise ValueError(
                f"Inconsistent column count ({len(vals)} != {n_cols_expected}) in tabular file {filename}: {ln[:60]!r}"
            )
        rows_parsed.append(vals)

    if len(rows_parsed) < 10 or n_cols_expected is None:
        raise ValueError(f"Tabular file {filename} failed numeric column alignment.")

    arr = np.asarray(rows_parsed, dtype=np.float64)
    wn = arr[:, 0]
    xu_up = x_units_hdr.strip().upper()
    if xu_up in ("NM", "NANOMETER", "NANOMETERS"):
        if np.any(wn <= 0.0):
            raise ValueError(f"Non-positive nanometer wavelength in tabular file {filename}")
        wn = 1e7 / wn
    elif xu_up in ("UM", "MICROMETER", "MICROMETERS", "MICRON", "MICRONS", "\xb5M"):
        if np.any(wn <= 0.0):
            raise ValueError(f"Non-positive micrometer wavelength in tabular file {filename}")
        wn = 1e4 / wn
    n_spec = min(arr.shape[1] - 1, MAX_COLLECTION_SPECTRA)

    results: list[RawVendorSpectrum] = []
    for c_idx in range(n_spec):
        y = arr[:, c_idx + 1]
        has_col_header = (c_idx + 1) < len(header_cols)
        col_name = header_cols[c_idx + 1] if has_col_header else f"{filename}_col{c_idx + 1}"
        col_hint = y_hint or (header_cols[c_idx + 1] if has_col_header else "")
        y_scale = detect_y_scale(y, col_hint, wavenumbers=wn)
        validate_spectral_integrity(wn, y, filename=filename, y_scale=y_scale, strict_zero_runs=False)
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
# 4b. Agilent / Varian / Unscrambler ASCII Spectral Profile (.asp)
# ---------------------------------------------------------------------------

_ASP_SCALAR_RE = re.compile(r"^[-+]?(?:\d+\.?\d*|\.\d+)(?:[eE][-+]?\d+)?$")


def is_asp_spectrum(raw: bytes) -> bool:
    """Detect 6-line-header single-column ASCII Spectral Profile (.asp) files."""
    if len(raw) < 32 or b"\x00" in raw[:1024]:
        return False
    text = raw.decode("utf-8-sig", errors="replace")
    lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
    if len(lines) < 16:
        return False
    # First 6 header lines and first 10 data lines must each be a single scalar number
    for ln in lines[:16]:
        if not _ASP_SCALAR_RE.match(ln):
            return False
    try:
        n_f = float(lines[0])
        n_pts = int(round(n_f))
        x_first = float(lines[1])
        x_last = float(lines[2])
    except ValueError:
        return False
    if not (
        abs(n_f - n_pts) < 1e-6
        and 10 <= n_pts <= MAX_VENDOR_POINTS
        and np.isfinite(x_first)
        and np.isfinite(x_last)
        and abs(x_first - x_last) > 1.0
    ):
        return False
    # Remaining line count must match declared point count
    return len(lines) - 6 == n_pts


def parse_asp_bytes(raw: bytes, filename: str = "spectrum.asp") -> list[RawVendorSpectrum]:
    """Zero-dependency parser for 6-line-header single-column ASCII Spectral Profile (.asp) files."""
    if not is_asp_spectrum(raw):
        raise ValueError(f"Not a valid ASCII .asp spectrum file: {filename}")
    text = raw.decode("utf-8-sig", errors="replace")
    lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
    n_pts = int(round(float(lines[0])))
    x_first = float(lines[1])
    x_last = float(lines[2])
    x_unit = lines[3]
    y_unit = lines[4]
    asp_mode = lines[5]

    try:
        y = np.asarray([float(v) for v in lines[6 : 6 + n_pts]], dtype=np.float64)
    except ValueError as exc:
        raise ValueError(f"Invalid numeric Y value in .asp file {filename}: {exc}") from exc
    if y.size != n_pts or not np.isfinite(y).all():
        raise ValueError(f"Malformed or non-finite Y values in .asp file: {filename}")

    wn = np.linspace(x_first, x_last, n_pts, dtype=np.float64)
    y_scale = detect_y_scale(y, "", wavenumbers=wn)
    validate_spectral_integrity(wn, y, filename=filename, y_scale=y_scale, strict_zero_runs=False)
    meta: dict[str, Any] = {
        "file": filename,
        "reader": "ascii_asp",
        "vendor": "ASCII Spectral Profile (.asp)",
        "NPT": int(n_pts),
        "FXV": round(float(wn[0]), 4),
        "LXV": round(float(wn[-1]), 4),
        "asp_x_unit": x_unit,
        "asp_y_unit": y_unit,
        "asp_mode": asp_mode,
        "SNM_DECODED": filename,
    }
    return [
        RawVendorSpectrum(
            wavenumbers=wn,
            intensity=y,
            y_scale=y_scale,
            vendor_format="ascii_asp",
            title=filename,
            metadata=meta,
        )
    ]


# ---------------------------------------------------------------------------
# 5. Pure-Python Zero-Dependency Bruker OPUS Fallback Decoder (1D & 3D)
# ---------------------------------------------------------------------------

def _parse_opus_param_block(raw: bytes, ptr: int, blen: int) -> dict[str, Any]:
    """Decode a Bruker OPUS tagged parameter block into a Python dictionary."""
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
    return pdict


def _validate_opus_tlv_strict(raw: bytes, ptr: int, blen: int, label: str, filename: str) -> dict[str, Any]:
    """Strictly validate a Bruker OPUS TLV parameter block (printable ASCII tags ending in END\x00)."""
    p = ptr
    end = ptr + blen
    pdict: dict[str, Any] = {}
    saw_end = False
    while p + 8 <= end:
        tag = raw[p : p + 4]
        if tag[3] != 0 or not all(32 <= c < 127 for c in tag[:3]):
            raise ValueError(f"Corrupted Bruker OPUS TLV tag at offset {p} in {label} of {filename}")
        tname = tag[:3].decode("ascii")
        if tname == "END":
            saw_end = True
            break
        ptype, plen_w = struct.unpack_from("<HH", raw, p + 4)
        vs = p + 8
        vl = plen_w * 2
        if ptype > 16 or vs + vl > end:
            raise ValueError(f"Corrupted Bruker OPUS TLV entry {tname!r} (len={vl}) in {label} of {filename}")
        vraw = raw[vs : vs + vl]
        if ptype == 0 and vl >= 4:
            pdict[tname] = struct.unpack_from("<i", vraw, 0)[0]
        elif ptype == 1 and vl >= 8:
            pdict[tname] = struct.unpack_from("<d", vraw, 0)[0]
        elif ptype in (2, 3, 4):
            pdict[tname] = _clean_cstr(vraw)
        p = vs + vl
    if not saw_end:
        raise ValueError(f"Unterminated Bruker OPUS TLV block (missing END) in {label} of {filename}")
    return pdict


def validate_opus_container_bytes(raw: bytes, filename: str = "spectrum.0") -> None:
    """Verify full Bruker OPUS binary container integrity (header, directory, all data/param/report blocks).

    Must run BEFORE optional external backends (`brukeropus`, `opusFC`) as well as the pure-Python decoder so
    corrupted blocks (0xFF/0x00 overwrites in primary, secondary ScSm/ScRf/IgSm/IgRf, parameter, or embedded
    report/bitmap sub-blocks) are never silently ignored.
    """
    n_bytes = len(raw)
    if n_bytes < 24 or raw[:4] != b"\x0a\x0a\xfe\xfe":
        raise ValueError(f"Not a Bruker OPUS binary file: {filename}")
    if _max_consecutive_byte_run(memoryview(raw)[4:24], 0xFF) >= 16:
        raise ValueError(f"Corrupted 0xFF header in Bruker OPUS file: {filename}")

    dir_off, _max_blk, num_blk = struct.unpack_from("<III", raw, 12)
    if dir_off < 24 or num_blk == 0 or num_blk > 4096 or dir_off + num_blk * 12 > n_bytes:
        raise ValueError(f"Invalid or truncated Bruker OPUS directory (dir_off={dir_off}, num_blk={num_blk}) in {filename}")
    dir_view = memoryview(raw)[dir_off : dir_off + num_blk * 12]
    if _max_consecutive_byte_run(dir_view, 0xFF) >= 16:
        raise ValueError(f"Corrupted 0xFF directory table in Bruker OPUS file: {filename}")

    _PARAM_B0 = frozenset({0x10, 0x17, 0x1B, 0x1F, 0x20, 0x28, 0x30, 0x38, 0x40, 0x48, 0x60, 0x68, 0xA0, 0xB0})

    for i in range(num_blk):
        off = dir_off + i * 12
        btype, chunk_words, ptr = struct.unpack_from("<III", raw, off)
        blen = chunk_words * 4
        if btype == 0xFFFFFFFF or chunk_words == 0xFFFFFFFF or ptr == 0xFFFFFFFF:
            raise ValueError(f"Corrupted 0xFF directory entry #{i} in Bruker OPUS file: {filename}")
        if ptr == 0 and chunk_words > 0:
            raise ValueError(f"Invalid zero-pointer OPUS block #{i} (0x{btype:08X}, len={blen}) in {filename}")
        if ptr > n_bytes or blen > n_bytes or ptr + blen > n_bytes:
            raise ValueError(
                f"Truncated Bruker OPUS block #{i} 0x{btype:08X} (ptr={ptr}, len={blen}, file={n_bytes}) in {filename}"
            )
        if ptr == 0 or blen < 4:
            continue

        blk_view = memoryview(raw)[ptr : ptr + blen]
        # Empirical max 0xFF run across all clean OPUS blocks (including embedded JPEGs) is <= 2 bytes
        if blen >= 32 and _max_consecutive_byte_run(blk_view, 0xFF) >= 32:
            raise ValueError(
                f"Corrupted 0xFF-filled region in Bruker OPUS block #{i} (0x{btype:08X}) of {filename}"
            )

        b0 = btype & 0xFF
        type5 = (btype >> 19) & 0x7

        # 1. All float32 data blocks (primary AB/TR/KM/RFL + secondary ScSm/ScRf/IgSm/IgRf/PhSm)
        if b0 in (0x0F, 0x07, 0x0B) and type5 in (0, 2):
            if type5 == 0 and blen >= 40:
                arr = np.frombuffer(raw, dtype="<f4", count=blen // 4, offset=ptr)
                if not np.isfinite(arr).all():
                    raise ValueError(
                        f"Non-finite (NaN/Inf) float32 values in Bruker OPUS data block #{i} (0x{btype:08X}) of {filename}"
                    )
                if np.all(arr == 0.0):
                    raise ValueError(
                        f"All-zero Bruker OPUS data block #{i} (0x{btype:08X}) in {filename}"
                    )
                max_z = _max_consecutive_value_run(arr, 0.0)
                if max_z >= max(16, int(math.ceil(0.03 * arr.size))):
                    raise ValueError(
                        f"Abnormal exact-0.0 run ({max_z}/{arr.size}) in Bruker OPUS data block #{i} (0x{btype:08X}) of {filename}"
                    )
            elif type5 == 2 and blen >= 32:
                _flags, n_spec, hdr_sz, data_bytes, subhdr_bytes = struct.unpack_from("<5I", raw, ptr)
                stride = data_bytes + subhdr_bytes
                if (
                    1 <= n_spec <= MAX_COLLECTION_SPECTRA
                    and hdr_sz >= 20
                    and data_bytes >= 40
                    and data_bytes % 4 == 0
                    and hdr_sz + n_spec * stride <= blen
                ):
                    n_f = data_bytes // 4
                    for k in range(n_spec):
                        arr_k = np.frombuffer(raw, dtype="<f4", count=n_f, offset=ptr + hdr_sz + k * stride)
                        if not np.isfinite(arr_k).all():
                            raise ValueError(
                                f"Non-finite (NaN/Inf) float32 values in Bruker OPUS 3D block #{i} spec #{k} of {filename}"
                            )
                        if np.all(arr_k == 0.0) or (
                            n_f >= 20 and _max_consecutive_value_run(arr_k, 0.0) >= max(16, int(math.ceil(0.03 * n_f)))
                        ):
                            raise ValueError(
                                f"Abnormal exact-0.0 run in Bruker OPUS 3D block #{i} spec #{k} of {filename}"
                            )
            continue

        # 2. All OPUS TLV parameter blocks (strict tag/length/END verification catches 0x00 and 0xFF overwrites)
        if b0 in _PARAM_B0 and blen >= 8:
            _validate_opus_tlv_strict(raw, ptr, blen, f"param block #{i} (0x{btype:08X})", filename)
            continue

        # 3. Embedded OPUS sub-directory / report / bitmap container blocks (b0 == 0x00: 12-byte header + BID\x00 TLV + sub-entries)
        if b0 == 0x00 and blen >= 32 and raw[ptr + 12 : ptr + 16] == b"BID\x00":
            sub_hdr = _validate_opus_tlv_strict(raw, ptr + 12, blen - 12, f"sub-container #{i} (0x{btype:08X})", filename)
            nrp = sub_hdr.get("NRP")
            if isinstance(nrp, int) and 0 < nrp <= 4096:
                for k in range(nrp):
                    fk = sub_hdr.get(f"F{k:02d}")
                    zk = sub_hdr.get(f"Z{k:02d}")
                    if isinstance(fk, int) and isinstance(zk, int) and zk > 0:
                        if fk < 0 or fk + zk > blen:
                            raise ValueError(
                                f"Out-of-bounds OPUS sub-entry {k} (off={fk}, len={zk}, blen={blen}) in block #{i} of {filename}"
                            )
                        sub_off = ptr + fk
                        # Bitmap/Image sub-entries begin with an OPUS TLV sub-header (e.g. NCO\x00 ... END\x00)
                        if zk >= 16 and raw[sub_off : sub_off + 4] == b"NCO\x00":
                            _validate_opus_tlv_strict(
                                raw, sub_off, zk, f"sub-entry #{k} of block #{i} (0x{btype:08X})", filename
                            )
                        if zk >= 4096 and _max_consecutive_byte_run(memoryview(raw)[sub_off : sub_off + zk], 0x00) >= max(4096, int(0.15 * zk)):
                            raise ValueError(
                                f"Corrupted 0x00-filled OPUS sub-entry #{k} in block #{i} (0x{btype:08X}) of {filename}"
                            )
            # Also guard the entire container payload against massive 0x00 overwrites (>5% of block)
            if blen >= 8192 and _max_consecutive_byte_run(blk_view, 0x00) >= max(4096, int(0.05 * blen)):
                raise ValueError(
                    f"Corrupted 0x00-filled region in Bruker OPUS container block #{i} (0x{btype:08X}) of {filename}"
                )
            continue

        # 4. Other non-directory large auxiliary/history blocks (>= 8 KB; small <4 KB empty history buffers are valid)
        if blen >= 8192 and btype != 0x00003400:
            if _max_consecutive_byte_run(blk_view, 0x00) >= max(1024, int(0.10 * blen)):
                raise ValueError(
                    f"Corrupted 0x00-filled region in Bruker OPUS auxiliary block #{i} (0x{btype:08X}) of {filename}"
                )


def has_opus_multidim_block(raw: bytes) -> bool:
    """Return True if a Bruker OPUS binary contains a 3D multi-spectrum (type[5] == 2) spectral data block."""
    if len(raw) < 24 or raw[:4] != b"\x0a\x0a\xfe\xfe":
        return False
    dir_off, _max_blk, num_blk = struct.unpack_from("<III", raw, 12)
    for i in range(min(num_blk, 512)):
        off = dir_off + i * 12
        if off + 12 > len(raw):
            break
        btype, chunk_words, ptr = struct.unpack_from("<III", raw, off)
        blen = chunk_words * 4
        if ptr == 0 or ptr + blen > len(raw) or blen < 32:
            continue
        b0 = btype & 0xFF
        b1 = (btype >> 8) & 0xFF
        type5 = (btype >> 19) & 0x7
        if type5 == 2 and b0 == 0x0F and b1 in (0x10, 0x14, 0x18, 0x30, 0x3C, 0x40, 0x48, 0x4C):
            _, n_spec, hdr_sz, data_bytes, subhdr_bytes = struct.unpack_from("<5I", raw, ptr)
            if (
                n_spec > 1
                and hdr_sz >= 20
                and data_bytes >= 40
                and data_bytes % 4 == 0
                and hdr_sz + n_spec * (data_bytes + subhdr_bytes) <= blen
            ):
                return True
    return False


def parse_opus_collection_pure_python_bytes(raw: bytes, filename: str = "spectrum.0") -> list[RawVendorSpectrum]:
    """Zero-dependency pure-Python Bruker OPUS decoder supporting 1D and 3D multi-spectrum blocks."""
    validate_opus_container_bytes(raw, filename=filename)
    dir_off, _max_blk, num_blk = struct.unpack_from("<III", raw, 12)

    # Index blocks by (b0, b1, type5) where:
    #   b0: data/param class (0x0F ratioed data, 0x07 sample data, 0x0B ref data, +0x10 for data-status params)
    #   b1: CODE_3 << 2 (0x10 AB, 0x14 TR, 0x18 KM, 0x30 RFL, 0x3C Log(1/R), 0x40 ATR, 0x48 AriT, 0x4C AriA, 0x04 Sc)
    #   type5 = (btype >> 19) & 0x7: 0 = primary 1D data, 2 = 3D DataSeries (1 = Compound Info, 5 = extra/history -> skip!)
    data_blocks: dict[tuple[int, int, int], list[tuple[int, int, int]]] = {}
    param_blocks: dict[tuple[int, int, int], dict[str, Any]] = {}
    global_meta: dict[str, Any] = {"file": filename, "reader": "opus_pure_python", "vendor": "Bruker OPUS"}

    if num_blk == 0 or num_blk > 4096 or dir_off + num_blk * 12 > len(raw):
        raise ValueError(f"Invalid or truncated Bruker OPUS directory (num_blk={num_blk}) in {filename}")

    for i in range(min(num_blk, 512)):
        off = dir_off + i * 12
        btype, chunk_words, ptr = struct.unpack_from("<III", raw, off)
        blen = chunk_words * 4
        if ptr > 0 and blen > 0 and ptr + blen > len(raw):
            raise ValueError(
                f"Truncated Bruker OPUS block 0x{btype:08X} (ptr={ptr}, len={blen}, file={len(raw)}) in {filename}"
            )
        if ptr == 0 or blen < 4:
            continue
        b0 = btype & 0xFF
        b1 = (btype >> 8) & 0xFF
        type5 = (btype >> 19) & 0x7
        if type5 not in (0, 2):
            # Skip non-spectral auxiliary/report/history blocks (type5=1 Compound Info e.g. 0x0048100F, type5=5 history)
            continue

        if b0 in (0x0F, 0x07, 0x0B):
            data_blocks.setdefault((b0, b1, type5), []).append((ptr, blen, btype))
        elif b0 in (0x10, 0x17, 0x1B, 0x1F, 0x20, 0x28, 0x30, 0x38, 0x40, 0x48, 0x60, 0x68, 0xA0):
            pdict = _parse_opus_param_block(raw, ptr, blen)
            if pdict:
                param_blocks[(b0, b1, type5)] = pdict
                if type5 == 0 and b0 in (0x20, 0x30, 0x40, 0x60, 0xA0):
                    for k, v in pdict.items():
                        global_meta.setdefault(k, v)

    def _apply_csf(arr: np.ndarray, pdict: dict[str, Any]) -> np.ndarray:
        csf = pdict.get("CSF")
        if isinstance(csf, (int, float)) and np.isfinite(csf) and csf > 0.0 and abs(float(csf) - 1.0) > 1e-12:
            return arr * float(csf)
        return arr

    # Priority order: 3D multi-spectrum ratioed blocks (type5=2), then 1D ratioed blocks (type5=0)
    priority: list[tuple[tuple[int, int, int], str]] = [
        ((0x0F, 0x10, 2), "AB"),
        ((0x0F, 0x10, 0), "AB"),
        ((0x0F, 0x14, 2), "TR_PERCENT"),
        ((0x0F, 0x14, 0), "TR_PERCENT"),
        ((0x0F, 0x18, 2), "KM"),
        ((0x0F, 0x18, 0), "KM"),
        ((0x0F, 0x30, 2), "REFLECTANCE"),
        ((0x0F, 0x30, 0), "REFLECTANCE"),
        ((0x0F, 0x3C, 2), "LOG_1_R"),
        ((0x0F, 0x3C, 0), "LOG_1_R"),
        ((0x0F, 0x40, 2), "AB"),
        ((0x0F, 0x40, 0), "AB"),
        ((0x0F, 0x4C, 2), "AB"),
        ((0x0F, 0x4C, 0), "AB"),
        ((0x0F, 0x48, 2), "TR_PERCENT"),
        ((0x0F, 0x48, 0), "TR_PERCENT"),
        ((0x07, 0x10, 0), "TR_PERCENT"),
        ((0x0B, 0x10, 0), "TR_PERCENT"),
    ]

    for key, scale_hint in priority:
        cands = data_blocks.get(key)
        if not cands:
            continue
        b0, b1, type5 = key
        pdict = param_blocks.get((b0 | 0x10, b1, type5), {})
        z_params = param_blocks.get((0x10, 0x1C, 2), {}) if type5 == 2 else {}

        if type5 == 2:
            # 3D multi-spectrum OPUS block: 32-byte header (_, n_spec, hdr_sz, data_bytes, subhdr_bytes, ...)
            for ptr, blen, _btype in cands:
                if blen < 32:
                    continue
                _flags, n_spec, hdr_sz, data_bytes, subhdr_bytes = struct.unpack_from("<5I", raw, ptr)
                stride = data_bytes + subhdr_bytes
                if not (
                    1 <= n_spec <= MAX_COLLECTION_SPECTRA
                    and hdr_sz >= 20
                    and data_bytes >= 40
                    and data_bytes % 4 == 0
                    and hdr_sz + n_spec * stride <= blen
                ):
                    continue
                n_floats = data_bytes // 4
                if n_floats > MAX_VENDOR_POINTS:
                    continue
                fxv = float(pdict.get("FXV", global_meta.get("FXV", 4000.0)))
                lxv = float(pdict.get("LXV", global_meta.get("LXV", 400.0)))
                npt = int(pdict.get("NPT", n_floats))
                eff_n = npt if (10 <= npt <= n_floats) else n_floats
                wn_base = np.linspace(fxv, lxv, eff_n, dtype=np.float64)
                base_title = str(global_meta.get("SNM", filename))

                out_3d: list[RawVendorSpectrum] = []
                for k in range(n_spec):
                    s_off = ptr + hdr_sz + k * stride
                    y_k = np.frombuffer(raw, dtype="<f4", count=n_floats, offset=s_off).astype(np.float64)[:eff_n]
                    if not np.isfinite(y_k).all() or not np.isfinite(wn_base).all():
                        raise ValueError(f"Non-finite (NaN/Inf) values in Bruker OPUS 3D spectrum #{k} of {filename}")
                    y_k = _apply_csf(y_k, pdict)
                    y_scale = detect_y_scale(y_k, scale_hint, wavenumbers=wn_base)
                    meta = {**global_meta, **pdict}
                    meta["file"] = filename
                    meta["reader"] = "opus_pure_python_3d"
                    meta["NPT"] = int(eff_n)
                    meta["FXV"] = round(float(wn_base[0]), 4)
                    meta["LXV"] = round(float(wn_base[-1]), 4)
                    meta["subfile_index"] = k
                    if z_params and "FXV" in z_params and "LXV" in z_params and n_spec > 1:
                        z_val = float(z_params["FXV"]) + (float(z_params["LXV"]) - float(z_params["FXV"])) * (
                            k / float(n_spec - 1)
                        )
                        meta["z_value"] = round(z_val, 4)
                        if "DXU" in z_params:
                            meta["z_unit"] = str(z_params["DXU"])
                    title = f"{base_title} #{k + 1}" if n_spec > 1 else base_title
                    meta["SNM_DECODED"] = title
                    out_3d.append(
                        RawVendorSpectrum(
                            wavenumbers=wn_base.copy(),
                            intensity=y_k,
                            y_scale=y_scale,
                            vendor_format="opus_pure_python_3d",
                            title=title,
                            metadata=meta,
                        )
                    )
                if out_3d:
                    return out_3d
        else:
            # 1D OPUS data block (with MNY/MXY cross-check when data-status bounds are present)
            valid_1d: list[tuple[bool, bool, np.ndarray, int]] = []
            mny = pdict.get("MNY")
            mxy = pdict.get("MXY")
            has_minmax = (
                isinstance(mny, (int, float))
                and isinstance(mxy, (int, float))
                and np.isfinite(mny)
                and np.isfinite(mxy)
                and float(mxy) >= float(mny)
            )
            for ptr, blen, btype in cands:
                n_floats = blen // 4
                if not (10 <= n_floats <= MAX_VENDOR_POINTS):
                    continue
                npt = int(pdict.get("NPT", n_floats))
                if "NPT" in pdict and n_floats < npt:
                    continue
                eff_n = npt if (10 <= npt <= n_floats) else n_floats
                y_raw = np.frombuffer(raw, dtype="<f4", count=eff_n, offset=ptr).astype(np.float64)
                if not np.isfinite(y_raw).all():
                    raise ValueError(f"Non-finite (NaN/Inf) values in Bruker OPUS 1D data block of {filename}")
                y = _apply_csf(y_raw, pdict)
                minmax_ok = True
                if has_minmax:
                    span = max(abs(float(mxy) - float(mny)), 1.0)
                    tol = 1e-2 * span + 1e-3
                    raw_match = (abs(float(np.min(y_raw)) - float(mny)) <= tol and abs(float(np.max(y_raw)) - float(mxy)) <= tol)
                    csf_match = (abs(float(np.min(y)) - float(mny)) <= tol and abs(float(np.max(y)) - float(mxy)) <= tol)
                    minmax_ok = raw_match or csf_match
                is_primary = (btype & 0x40000000) == 0
                valid_1d.append((minmax_ok, is_primary, y, eff_n))

            if valid_1d:
                # Prefer candidates verified against data-status MNY/MXY, then primary (non-backup) block
                valid_1d.sort(key=lambda item: (0 if item[0] else 1, 0 if item[1] else 1))
                _ok, _prim, y, eff_n = valid_1d[0]
                fxv = float(pdict.get("FXV", global_meta.get("FXV", 4000.0)))
                lxv = float(pdict.get("LXV", global_meta.get("LXV", 400.0)))
                wn = np.linspace(fxv, lxv, eff_n, dtype=np.float64)
                y_scale = detect_y_scale(y, scale_hint, wavenumbers=wn)
                validate_spectral_integrity(wn, y, filename=filename, y_scale=y_scale)
                meta = {**global_meta, **pdict}
                meta["file"] = filename
                meta["reader"] = "opus_pure_python"
                meta["NPT"] = int(eff_n)
                return [
                    RawVendorSpectrum(
                        wavenumbers=wn,
                        intensity=y,
                        y_scale=y_scale,
                        vendor_format="opus_pure_python",
                        title=str(meta.get("SNM", filename)),
                        metadata=meta,
                    )
                ]

    # Single-beam fallback: ScSm (0x07, 0x04, type5=0) + ScRf (0x0B, 0x04, type5=0) -> Beer-Lambert -log10(ScSm/ScRf)
    sm_cands = data_blocks.get((0x07, 0x04, 0))
    rf_cands = data_blocks.get((0x0B, 0x04, 0))
    if sm_cands and rf_cands:
        sm_ptr, sm_len, _ = sm_cands[0]
        rf_ptr, rf_len, _ = rf_cands[0]
        sm_p = param_blocks.get((0x17, 0x04, 0), {})
        rf_p = param_blocks.get((0x1B, 0x04, 0), {})
        n_sm = int(sm_p.get("NPT", sm_len // 4))
        n_rf = int(rf_p.get("NPT", rf_len // 4))
        if 10 <= n_sm <= sm_len // 4 and 10 <= n_rf <= rf_len // 4 and "FXV" in sm_p and "FXV" in rf_p:
            y_sm = _apply_csf(np.frombuffer(raw, dtype="<f4", count=n_sm, offset=sm_ptr).astype(np.float64), sm_p)
            y_rf = _apply_csf(np.frombuffer(raw, dtype="<f4", count=n_rf, offset=rf_ptr).astype(np.float64), rf_p)
            if not np.isfinite(y_sm).all() or not np.isfinite(y_rf).all():
                raise ValueError(f"Non-finite (NaN/Inf) values in Bruker OPUS single-beam blocks of {filename}")
            x_sm = np.linspace(float(sm_p["FXV"]), float(sm_p["LXV"]), n_sm, dtype=np.float64)
            x_rf = np.linspace(float(rf_p["FXV"]), float(rf_p["LXV"]), n_rf, dtype=np.float64)
            if x_sm[0] > x_sm[-1]:
                x_sm, y_sm = x_sm[::-1], y_sm[::-1]
            if x_rf[0] > x_rf[-1]:
                x_rf, y_rf = x_rf[::-1], y_rf[::-1]
            lo_ov, hi_ov = max(float(x_sm[0]), float(x_rf[0])), min(float(x_sm[-1]), float(x_rf[-1]))
            m_ov = (x_sm >= lo_ov) & (x_sm <= hi_ov)
            if int(np.sum(m_ov)) >= 10:
                wn = x_sm[m_ov]
                rf_i = np.interp(wn, x_rf, y_rf)
                ratio = np.clip(y_sm[m_ov] / np.where(np.abs(rf_i) < 1e-12, np.nan, rf_i), 1e-6, 1e6)
                y_ab = -np.log10(ratio)
                meta = {**global_meta, **sm_p, "file": filename, "reader": "opus_pure_python_smrf", "opus_single_beam_beer_lambert": True}
                return [
                    RawVendorSpectrum(
                        wavenumbers=wn,
                        intensity=y_ab,
                        y_scale="AB",
                        vendor_format="opus_pure_python_smrf",
                        title=str(meta.get("SNM", filename)),
                        metadata=meta,
                    )
                ]

    raise ValueError(f"No valid AB/TR/KM/ScSm+ScRf data block found by pure-Python OPUS decoder in {filename}")


def parse_opus_pure_python_bytes(raw: bytes, filename: str = "spectrum.0") -> RawVendorSpectrum:
    """Zero-dependency pure-Python Bruker OPUS single-spectrum decoder (returns first spectrum)."""
    return parse_opus_collection_pure_python_bytes(raw, filename=filename)[0]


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


# ---------------------------------------------------------------------------
# 6. Zero-Dependency OLE2 CFBF Container + JASCO `.jws` + Agilent FPA `.seq`/`.dmt`
# ---------------------------------------------------------------------------

_OLE2_MAGIC = b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1"
_OLE2_FREESECT = 0xFFFFFFFF
_OLE2_ENDOFCHAIN = 0xFFFFFFFE
_OLE2_MAXREGSECT = 0xFFFFFFFA

# JASCO binary Y-axis mode codes (shared across legacy OLE2 SPCMAN2 and modern R2.0.0 SPECMAN/SPECIRM)
_JASCO_Y_MODE_MAP: dict[int, str] = {
    0x00: "TR_PERCENT",   # %T
    0x02: "REFLECTANCE",  # %R
    0x03: "AB",           # Absorbance
    0x04: "KM",           # Kubelka-Munk
}
_JASCO_SINGLE_BEAM_MODES: frozenset[int] = frozenset({0x08, 0x09, 0x0A})


def _parse_ole2_cfbf(raw: bytes, filename: str = "file.ole2") -> dict[str, bytes]:
    """Pure-Python MS-CFB (OLE2 Compound File Binary Format v3/v4) stream extractor with strict bounds checking."""
    n_bytes = len(raw)
    if n_bytes < 512 or raw[:8] != _OLE2_MAGIC:
        raise ValueError(f"Invalid OLE2 CFBF magic: {filename}")
    byte_order, sec_shift, mini_shift = struct.unpack_from("<HHH", raw, 28)
    if byte_order != 0xFFFE or sec_shift not in (9, 12) or mini_shift != 6:
        raise ValueError(f"Unsupported OLE2 CFBF header parameters (shift={sec_shift}, mini={mini_shift}): {filename}")
    sec_size = 1 << sec_shift
    mini_size = 1 << mini_shift
    if n_bytes < sec_size or (n_bytes % sec_size) != 0:
        raise ValueError(f"Truncated or unaligned OLE2 CFBF file ({n_bytes} B, sector={sec_size}): {filename}")

    total_sectors = (n_bytes // sec_size) - 1
    num_fat = struct.unpack_from("<I", raw, 44)[0]
    dir_start = struct.unpack_from("<I", raw, 48)[0]
    mini_cutoff = struct.unpack_from("<I", raw, 56)[0]
    minifat_start = struct.unpack_from("<I", raw, 60)[0]
    num_minifat = struct.unpack_from("<I", raw, 64)[0]
    difat_start = struct.unpack_from("<I", raw, 68)[0]
    num_difat = struct.unpack_from("<I", raw, 72)[0]
    if num_fat == 0 or num_fat > total_sectors or mini_cutoff == 0:
        raise ValueError(f"Invalid OLE2 CFBF FAT table header: {filename}")

    difat: list[int] = list(struct.unpack_from("<109I", raw, 76))
    cur_difat = difat_start
    seen_difat: set[int] = set()
    for _ in range(num_difat):
        if cur_difat >= _OLE2_MAXREGSECT:
            break
        if cur_difat in seen_difat or cur_difat >= total_sectors:
            raise ValueError(f"Corrupt OLE2 CFBF DIFAT chain: {filename}")
        seen_difat.add(cur_difat)
        off = (cur_difat + 1) * sec_size
        ents = struct.unpack_from(f"<{sec_size // 4}I", raw, off)
        difat.extend(ents[:-1])
        cur_difat = ents[-1]

    fat: list[int] = []
    if len(difat) < num_fat:
        raise ValueError(f"Truncated OLE2 CFBF DIFAT entries: {filename}")
    for s in difat[:num_fat]:
        if s >= total_sectors:
            raise ValueError(f"Out-of-bounds OLE2 CFBF FAT sector ({s}): {filename}")
        off = (s + 1) * sec_size
        fat.extend(struct.unpack_from(f"<{sec_size // 4}I", raw, off))

    def _read_fat_chain(start: int, max_bytes: int | None = None) -> bytes:
        if start == _OLE2_ENDOFCHAIN or start == _OLE2_FREESECT:
            if max_bytes and max_bytes > 0:
                raise ValueError(f"Empty OLE2 CFBF FAT chain for non-zero stream: {filename}")
            return b""
        out = bytearray()
        s = start
        seen: set[int] = set()
        while s < _OLE2_MAXREGSECT:
            if s in seen or s >= total_sectors or s >= len(fat):
                raise ValueError(f"Corrupt OLE2 CFBF FAT chain at sector {s}: {filename}")
            seen.add(s)
            off = (s + 1) * sec_size
            out.extend(raw[off : off + sec_size])
            if max_bytes is not None and len(out) >= max_bytes:
                break
            s = fat[s]
        if max_bytes is not None:
            if len(out) < max_bytes:
                raise ValueError(f"Truncated OLE2 CFBF stream ({len(out)} < {max_bytes}): {filename}")
            return bytes(out[:max_bytes])
        return bytes(out)

    dir_bytes = _read_fat_chain(dir_start)
    if len(dir_bytes) < 128:
        raise ValueError(f"Empty OLE2 CFBF directory: {filename}")

    entries: list[tuple[str, int, int, int] | None] = []
    for i in range(len(dir_bytes) // 128):
        ent = dir_bytes[i * 128 : (i + 1) * 128]
        nlen = struct.unpack_from("<H", ent, 64)[0]
        otype = ent[66]
        if otype == 0 or nlen < 2 or nlen > 64:
            entries.append(None)
            continue
        name = ent[: nlen - 2].decode("utf-16-le", errors="replace").rstrip("\x00")
        start_s = struct.unpack_from("<I", ent, 116)[0]
        sz = struct.unpack_from("<Q", ent, 120)[0]
        if sec_shift == 9:
            sz &= 0xFFFFFFFF
        entries.append((name, otype, start_s, sz))

    root = entries[0] if entries else None
    if root is None or root[1] != 5:
        raise ValueError(f"Missing OLE2 CFBF Root Entry: {filename}")

    mini_stream = _read_fat_chain(root[2], root[3]) if root[3] > 0 else b""
    minifat: list[int] = []
    if minifat_start < _OLE2_MAXREGSECT and num_minifat > 0:
        mf_bytes = _read_fat_chain(minifat_start)
        minifat = list(struct.unpack_from(f"<{len(mf_bytes) // 4}I", mf_bytes, 0))

    def _read_mini_chain(start: int, size: int) -> bytes:
        if size == 0:
            return b""
        out = bytearray()
        s = start
        seen: set[int] = set()
        while s < _OLE2_MAXREGSECT and len(out) < size:
            if s in seen or s >= len(minifat) or (s + 1) * mini_size > len(mini_stream):
                raise ValueError(f"Corrupt OLE2 CFBF miniFAT chain at sector {s}: {filename}")
            seen.add(s)
            out.extend(mini_stream[s * mini_size : (s + 1) * mini_size])
            s = minifat[s]
        if len(out) < size:
            raise ValueError(f"Truncated OLE2 CFBF mini-stream ({len(out)} < {size}): {filename}")
        return bytes(out[:size])

    streams: dict[str, bytes] = {}
    for ent in entries[1:]:
        if ent is None or ent[1] != 2:
            continue
        name, _, start_s, sz = ent
        if sz == 0:
            data = b""
        elif sz < mini_cutoff:
            data = _read_mini_chain(start_s, sz)
        else:
            data = _read_fat_chain(start_s, sz)
        if name not in streams:
            streams[name] = data
    return streams


def is_jasco_jws(raw: bytes) -> bool:
    """Detect JASCO `.jws` binary FTIR files (modern flat R2.0.0 `SPECMAN`/`SPECIRM` or legacy OLE2 `SPCMAN2`)."""
    if len(raw) >= 0x40 and raw[:4] == b"L~S ":
        fid = _clean_cstr(raw[0x08:0x10])
        if fid in ("SPECMAN", "SPECIRM"):
            return True
    if len(raw) >= 512 and raw[:8] == _OLE2_MAGIC:
        if b"D\x00a\x00t\x00a\x00I\x00n\x00f\x00o\x00" in raw or b"Y\x00-\x00D\x00a\x00t\x00a\x00" in raw:
            return True
    return False


def _jasco_apply_xunit(wn: np.ndarray, xunit_code: int, filename: str) -> np.ndarray:
    """Convert JASCO X-axis unit code (0x00=cm-1, 0x01=nm, 0x02=um) to cm^-1."""
    if xunit_code in (0x00, 0x04):
        return wn
    if xunit_code == 0x01:
        if np.any(wn <= 0.0):
            raise ValueError(f"Non-positive wavelength (nm) in JASCO file: {filename}")
        return 1e7 / wn
    if xunit_code == 0x02:
        if np.any(wn <= 0.0):
            raise ValueError(f"Non-positive wavelength (um) in JASCO file: {filename}")
        return 1e4 / wn
    raise ValueError(f"Unsupported JASCO X-axis unit code (0x{xunit_code:02x}): {filename}")


def parse_jasco_jws_bytes(raw: bytes, filename: str = "spectrum.jws") -> list[RawVendorSpectrum]:
    """Zero-dependency clean-room parser for JASCO `.jws` (modern flat R2.0.0 & legacy OLE2 SPCMAN2)."""
    if len(raw) >= 0x40 and raw[:4] == b"L~S ":
        if len(raw) < 0x740:
            raise ValueError(f"Truncated JASCO R2.0.0 header ({len(raw)} < 1856 B): {filename}")
        file_id = _clean_cstr(raw[0x08:0x10])
        version = _clean_cstr(raw[0x20:0x28])
        if file_id not in ("SPECMAN", "SPECIRM") or not version.startswith("R2."):
            raise ValueError(f"Unsupported JASCO flat header ({file_id} {version}): {filename}")
        npoints = struct.unpack_from("<i", raw, 0x84)[0]
        firstx, lastx, deltax = struct.unpack_from("<ddd", raw, 0x88)
        xunit = raw[0xA0]
        xtag = raw[0xA1:0xA4]
        ymode = raw[0xA4]
        ytag = raw[0xA5:0xA8]
        xlen = struct.unpack_from("<i", raw, 0xC4)[0]
        datalen = struct.unpack_from("<q", raw, 0xC8)[0]

        if xtag != b"\x01\x00\x10" or ytag != b"\x00\x00\x00":
            raise ValueError(f"Corrupt JASCO R2.0.0 axis descriptor bytes: {filename}")
        if not (10 <= npoints <= MAX_VENDOR_POINTS):
            raise ValueError(f"Invalid JASCO R2.0.0 point count ({npoints}): {filename}")
        if xlen < 0 or datalen != 4 * npoints or len(raw) != 0x740 + xlen + datalen:
            raise ValueError(f"Truncated or size-mismatched JASCO R2.0.0 payload: {filename}")
        if ymode in _JASCO_SINGLE_BEAM_MODES:
            raise ValueError(f"Unsupported JASCO single-beam/interferogram Y-mode (0x{ymode:02x}): {filename}")
        if ymode not in _JASCO_Y_MODE_MAP:
            raise ValueError(f"Unsupported JASCO Y-mode code (0x{ymode:02x}): {filename}")

        if xlen == 4 * npoints:
            wn = np.frombuffer(raw, dtype="<f4", count=npoints, offset=0x740).astype(np.float64)
        elif xlen == 8 * npoints:
            wn = np.frombuffer(raw, dtype="<f8", count=npoints, offset=0x740).copy()
        elif xlen == 0:
            if not (np.isfinite(firstx) and np.isfinite(lastx) and np.isfinite(deltax)):
                raise ValueError(f"Non-finite JASCO R2.0.0 axis bounds: {filename}")
            if abs((firstx + (npoints - 1) * deltax) - lastx) > max(1.0, abs(deltax) * 2.0):
                raise ValueError(f"Inconsistent JASCO R2.0.0 FIRSTX/LASTX/DELTAX: {filename}")
            wn = np.linspace(float(firstx), float(lastx), npoints, dtype=np.float64)
        else:
            raise ValueError(f"Unexpected JASCO R2.0.0 X-data length ({xlen}): {filename}")

        y_arr = np.frombuffer(raw, dtype="<f4", count=npoints, offset=0x740 + xlen).astype(np.float64)
        if not np.all(np.isfinite(wn)) or not np.all(np.isfinite(y_arr)):
            raise ValueError(f"Non-finite (NaN/Inf) data in JASCO R2.0.0 file: {filename}")
        wn = _jasco_apply_xunit(wn, xunit, filename)
        y_scale = detect_y_scale(y_arr, _JASCO_Y_MODE_MAP[ymode], wavenumbers=wn)
        validate_spectral_integrity(wn, y_arr, filename=filename, y_scale=y_scale)
        meta: dict[str, Any] = {
            "file": filename,
            "reader": "jasco_jws_r2",
            "vendor": "JASCO",
            "JASCO_FILEID": file_id,
            "JASCO_VERSION": version,
            "NPT": int(npoints),
            "FXV": round(float(wn[0]), 4),
            "LXV": round(float(wn[-1]), 4),
            "SNM_DECODED": filename,
            "title": filename,
        }
        return [
            RawVendorSpectrum(
                wavenumbers=wn,
                intensity=y_arr,
                y_scale=y_scale,
                vendor_format="jasco_jws_r2",
                title=filename,
                metadata=meta,
            )
        ]

    # Legacy OLE2 CFBF (SPCMAN2)
    streams = _parse_ole2_cfbf(raw, filename)
    for s_name, s_data in streams.items():
        if len(s_data) >= 64 and _max_consecutive_byte_run(s_data, 0xFF) >= 64:
            raise ValueError(f"Corrupted 0xFF-filled JASCO OLE2 stream {s_name!r}: {filename}")
    if "DataInfo" not in streams or "Y-Data" not in streams:
        raise ValueError(f"Missing DataInfo or Y-Data stream in JASCO OLE2 file: {filename}")
    di = streams["DataInfo"]
    yd = streams["Y-Data"]
    if len(di) != 96:
        raise ValueError(f"Unexpected JASCO DataInfo size ({len(di)} != 96): {filename}")
    ver, nchan, _, _, _, npoints = struct.unpack_from("<6I", di, 0)
    firstx, lastx, deltax = struct.unpack_from("<ddd", di, 0x18)
    xdesc, ycode = struct.unpack_from("<II", di, 0x30)

    if ver != 3 or nchan != 1:
        raise ValueError(f"Unsupported JASCO DataInfo version/channels (ver={ver}, nchan={nchan}): {filename}")
    if not (10 <= npoints <= MAX_VENDOR_POINTS):
        raise ValueError(f"Invalid JASCO point count ({npoints}): {filename}")
    if len(yd) != 4 * npoints:
        raise ValueError(f"JASCO Y-Data size mismatch ({len(yd)} != {4 * npoints}): {filename}")
    if (xdesc & 0xFFFFFF00) != 0x10000100:
        raise ValueError(f"Unsupported JASCO X-axis descriptor (0x{xdesc:08x}): {filename}")
    if ycode in _JASCO_SINGLE_BEAM_MODES:
        raise ValueError(f"Unsupported JASCO single-beam/interferogram Y-mode (0x{ycode:02x}): {filename}")
    if ycode not in _JASCO_Y_MODE_MAP:
        raise ValueError(f"Unsupported JASCO Y-mode code (0x{ycode:02x}): {filename}")

    y_arr = np.frombuffer(yd, dtype="<f4", count=npoints).astype(np.float64)
    if "X-Data" in streams and len(streams["X-Data"]) == 4 * npoints:
        wn = np.frombuffer(streams["X-Data"], dtype="<f4", count=npoints).astype(np.float64)
    else:
        if not (np.isfinite(firstx) and np.isfinite(lastx) and np.isfinite(deltax)):
            raise ValueError(f"Non-finite JASCO DataInfo axis bounds: {filename}")
        if abs((firstx + (npoints - 1) * deltax) - lastx) > max(1.0, abs(deltax) * 2.0):
            raise ValueError(f"Inconsistent JASCO DataInfo FIRSTX/LASTX/DELTAX: {filename}")
        wn = np.linspace(float(firstx), float(lastx), npoints, dtype=np.float64)

    if not np.all(np.isfinite(wn)) or not np.all(np.isfinite(y_arr)):
        raise ValueError(f"Non-finite (NaN/Inf) values in JASCO OLE2 file: {filename}")
    wn = _jasco_apply_xunit(wn, xdesc & 0xFF, filename)
    y_scale = detect_y_scale(y_arr, _JASCO_Y_MODE_MAP[ycode], wavenumbers=wn)
    validate_spectral_integrity(wn, y_arr, filename=filename, y_scale=y_scale)
    meta = {
        "file": filename,
        "reader": "jasco_jws_ole2",
        "vendor": "JASCO",
        "NPT": int(npoints),
        "FXV": round(float(wn[0]), 4),
        "LXV": round(float(wn[-1]), 4),
        "SNM_DECODED": filename,
        "title": filename,
    }
    return [
        RawVendorSpectrum(
            wavenumbers=wn,
            intensity=y_arr,
            y_scale=y_scale,
            vendor_format="jasco_jws_ole2",
            title=filename,
            metadata=meta,
        )
    ]


def _parse_envi_hdr(hdr_text: str, filename: str) -> dict[str, Any]:
    """Parse ENVI `.hdr` metadata (samples, lines, bands, header offset, data type, interleave, wavelength)."""
    out: dict[str, Any] = {}
    lines = hdr_text.splitlines()
    if not lines or not lines[0].strip().upper().startswith("ENVI"):
        raise ValueError(f"Invalid ENVI header: {filename}")
    i = 1
    while i < len(lines):
        ln = lines[i].strip()
        i += 1
        if not ln or ln.startswith(";") or "=" not in ln:
            continue
        k, v = ln.split("=", 1)
        key = k.strip().lower()
        val = v.strip()
        if "{" in val and "}" not in val:
            parts = [val]
            while i < len(lines):
                nxt = lines[i].strip()
                i += 1
                parts.append(nxt)
                if "}" in nxt:
                    break
            val = " ".join(parts)
        out[key] = val
    return out


def _parse_agilent_ole2_meta(streams: dict[str, bytes], filename: str) -> dict[str, Any]:
    """Extract wavenumber grid and Y-unit metadata from Agilent/Varian `.bsp` or `.dmt` OLE2 streams."""
    for s_name, s_data in streams.items():
        if len(s_data) >= 32 and _max_consecutive_byte_run(s_data, 0xFF) >= 32:
            raise ValueError(f"Corrupted 0xFF-filled Agilent OLE2 stream {s_name!r}: {filename}")
    best_meta: dict[str, Any] = {}
    for s_name, data in streams.items():
        idx = data.find(b"Data\x00\x00\x00\x00")
        if idx < 0:
            continue
        # Validate Agilent serialized property tree integrity:
        # Clean .dmt/.bsp streams contain <= 11 consecutive 0x00 bytes before the trailing empty Interferogram
        # placeholder, and always close with a trailing Parms descriptor after Interferogram.
        ifg_idx = data.find(b"Interferogram")
        prop_region = memoryview(data)[:ifg_idx] if ifg_idx >= 0 else memoryview(data)
        if _max_consecutive_byte_run(prop_region, 0x00) >= 128:
            raise ValueError(
                f"Corrupted 0x00-filled property region in Agilent OLE2 stream {s_name!r}: {filename}"
            )
        if ifg_idx >= 0:
            post_ifg = data[ifg_idx:]
            parms_rel = post_ifg.find(b"Parms")
            if parms_rel < 0:
                raise ValueError(
                    f"Corrupted or truncated trailing Parms block after Interferogram in Agilent OLE2 stream {s_name!r}: {filename}"
                )
            if _max_consecutive_byte_run(memoryview(post_ifg)[parms_rel:], 0x00) >= 128:
                raise ValueError(
                    f"Corrupted 0x00-filled trailing Parms section in Agilent OLE2 stream {s_name!r}: {filename}"
                )
        v_idx = data.find(b"1.00", idx)
        if v_idx < 0 or v_idx + 40 > len(data):
            continue
        step_wn = struct.unpack_from("<d", data, v_idx + 16)[0]
        start_idx = struct.unpack_from("<I", data, v_idx + 28)[0]
        n_points = struct.unpack_from("<I", data, v_idx + 36)[0]
        if not np.isfinite(step_wn) or step_wn <= 0.0 or not (4 <= n_points <= MAX_VENDOR_POINTS):
            continue
        wn = (float(start_idx) + np.arange(n_points, dtype=np.float64)) * float(step_wn)
        y_hint = ""
        if b"Absorbance" in data:
            y_hint = "AB"
        elif b"Transmittance" in data:
            y_hint = "TR_PERCENT"
        elif b"Reflectance" in data:
            y_hint = "REFLECTANCE"
        best_meta = {
            "wavenumbers": wn,
            "n_points": int(n_points),
            "step_wn": float(step_wn),
            "start_idx": int(start_idx),
            "y_unit_hint": y_hint,
        }
        break
    if not best_meta:
        raise ValueError(f"Missing Agilent/Varian spectral parameters in OLE2 container: {filename}")
    return best_meta


def _validate_agilent_fpa_binary_cube(
    raw: bytes,
    filename: str,
    *,
    header_offset: int = 1020,
    expected_nx: int | None = None,
    expected_ny: int | None = None,
    expected_nb: int | None = None,
) -> tuple[np.ndarray, int, int, int]:
    """Validate and decode an Agilent/Varian BSQ float32 FPA cube (`.dat`, `.dmd`, `.dms`)."""
    if len(raw) < header_offset:
        raise ValueError(f"Truncated Agilent FPA binary cube header ({len(raw)} < {header_offset}): {filename}")
    if header_offset == 1020:
        if raw[:4] == b"\x00rG\x00":
            hdr_nx, hdr_ny = struct.unpack_from("<HH", raw, 24)
            hdr_nb_raw = struct.unpack_from("<I", raw, 8)[0]
            hdr_nb = (hdr_nb_raw >> 8) if (hdr_nb_raw > 0 and (hdr_nb_raw & 0xFF) == 0) else 0
        elif raw[:1020] == b"\x00" * 1020:
            # Classic Agilent/Varian Resolutions Pro 255-int32 (1020-byte) zero-padded header:
            # band count comes from companion .dmt/.bsp/.hdr and each square FPA tile has side = sqrt(n_pix).
            if expected_nb is None or expected_nb < 4:
                raise ValueError(f"Missing expected band count for zero-header Agilent FPA cube: {filename}")
            payload_bytes = len(raw) - header_offset
            if payload_bytes <= 0 or (payload_bytes % (4 * expected_nb)) != 0:
                raise ValueError(f"Truncated or misaligned zero-header Agilent FPA cube: {filename}")
            n_pix = payload_bytes // (4 * expected_nb)
            if expected_nx is not None and expected_ny is not None:
                hdr_nx, hdr_ny, hdr_nb = expected_nx, expected_ny, expected_nb
            else:
                side = math.isqrt(n_pix)
                if side < 1 or side * side != n_pix:
                    raise ValueError(
                        f"Non-square pixel count ({n_pix}) in zero-header Agilent FPA cube: {filename}"
                    )
                hdr_nx, hdr_ny, hdr_nb = side, side, expected_nb
        else:
            raise ValueError(f"Invalid Agilent FPA binary cube magic: {filename}")
    else:
        hdr_nx, hdr_ny, hdr_nb = 0, 0, 0

    nx = expected_nx if expected_nx is not None else hdr_nx
    ny = expected_ny if expected_ny is not None else hdr_ny
    nb = expected_nb if expected_nb is not None else hdr_nb
    if hdr_nx > 0 and expected_nx is not None and hdr_nx != expected_nx:
        raise ValueError(f"Agilent FPA cube nx mismatch ({hdr_nx} != {expected_nx}): {filename}")
    if hdr_ny > 0 and expected_ny is not None and hdr_ny != expected_ny:
        raise ValueError(f"Agilent FPA cube ny mismatch ({hdr_ny} != {expected_ny}): {filename}")
    if hdr_nb > 0 and expected_nb is not None and hdr_nb != expected_nb:
        raise ValueError(f"Agilent FPA cube nb mismatch ({hdr_nb} != {expected_nb}): {filename}")
    if nx < 1 or ny < 1 or nb < 4:
        raise ValueError(f"Invalid Agilent FPA cube dimensions ({nx}x{ny}x{nb}): {filename}")

    expected_bytes = header_offset + nx * ny * nb * 4
    if len(raw) != expected_bytes:
        raise ValueError(f"Truncated or size-mismatched Agilent FPA cube ({len(raw)} != {expected_bytes}): {filename}")
    arr = np.frombuffer(raw, dtype="<f4", count=nx * ny * nb, offset=header_offset).astype(np.float64)
    if not np.all(np.isfinite(arr)):
        raise ValueError(f"Non-finite (NaN/Inf) intensity values in Agilent FPA cube: {filename}")
    if np.all(arr == 0.0):
        raise ValueError(f"All-zero intensity payload in Agilent FPA cube: {filename}")
    max_z = _max_consecutive_value_run(arr, 0.0)
    if arr.size >= 20 and max_z >= max(16, int(math.ceil(0.03 * arr.size))):
        raise ValueError(
            f"Abnormal exact-0.0 run ({max_z}/{arr.size}) in Agilent FPA binary cube: {filename}"
        )
    # BSQ (nb, ny, nx), flip Y axis to match standard Agilent image row order -> (ny, nx, nb)
    cube = arr.reshape((nb, ny, nx))[:, ::-1, :].transpose(1, 2, 0).copy()
    return cube, nx, ny, nb


def is_agilent_fpa_entry_file(path: str | Any, head: bytes = b"") -> bool:
    """Return True if path is an Agilent/Varian FPA entry file (.seq, .dmt, or .dat with .bsp/.hdr companion)."""
    from pathlib import Path

    file_path = Path(path)
    ext = file_path.suffix.lower()
    if ext in (".seq", ".dmt"):
        return True
    if ext == ".dat":
        if head[:4] == b"\x00rG\x00":
            return True
        if file_path.parent.is_dir():
            stem_lower = file_path.stem.lower()
            for sib in file_path.parent.iterdir():
                if sib.is_file() and sib.stem.lower() == stem_lower and sib.suffix.lower() in (".bsp", ".hdr"):
                    return True
    return False


def parse_agilent_fpa_file(path: str | Any) -> list[RawVendorSpectrum]:
    """Zero-dependency clean-room parser for Agilent/Varian FPA `.seq`, `.dmt` (mosaic), and `.dat` (single tile) datasets."""
    from pathlib import Path

    file_path = Path(path)
    if not file_path.exists():
        raise FileNotFoundError(f"Agilent FPA file not found: {file_path}")
    ext = file_path.suffix.lower()
    if ext not in (".seq", ".dmt", ".dat"):
        raise ValueError(f"Not an Agilent FPA .seq/.dmt/.dat entry file: {file_path.name}")

    raw_primary = file_path.read_bytes()
    ole_meta: dict[str, Any] | None = None

    # 1. Strictly validate the primary entry file itself (essential for truncation/corruption safety)
    if ext == ".seq":
        if len(raw_primary) < 1020 or raw_primary[:4] != b"\x00rG\x00":
            raise ValueError(f"Invalid or truncated Agilent FPA .seq header: {file_path.name}")
        seq_nx, seq_ny = struct.unpack_from("<HH", raw_primary, 24)
        if seq_nx < 1 or seq_ny < 1:
            raise ValueError(f"Invalid Agilent FPA .seq dimensions ({seq_nx}x{seq_ny}): {file_path.name}")
        seq_payload = len(raw_primary) - 1020
        if seq_payload <= 0 or (seq_payload % (4 * seq_nx * seq_ny)) != 0:
            raise ValueError(f"Truncated Agilent FPA .seq payload: {file_path.name}")
        seq_nb_raw = struct.unpack_from("<I", raw_primary, 8)[0]
        if seq_nb_raw > 0 and (seq_nb_raw & 0xFF) == 0:
            if (seq_payload // (4 * seq_nx * seq_ny)) != (seq_nb_raw >> 8):
                raise ValueError(f"Agilent FPA .seq band count mismatch: {file_path.name}")
        seq_vals = np.frombuffer(raw_primary, dtype="<f4", offset=1020)
        if not np.all(np.isfinite(seq_vals)):
            raise ValueError(f"Non-finite (NaN/Inf) values in Agilent FPA .seq file: {file_path.name}")
        if np.all(seq_vals == 0.0) or (
            seq_vals.size >= 20 and _max_consecutive_value_run(seq_vals, 0.0) >= max(16, int(math.ceil(0.03 * seq_vals.size)))
        ):
            raise ValueError(f"Abnormal exact-0.0 run in Agilent FPA .seq file: {file_path.name}")
    elif ext == ".dmt":
        streams = _parse_ole2_cfbf(raw_primary, file_path.name)
        ole_meta = _parse_agilent_ole2_meta(streams, file_path.name)
    else:  # .dat single-tile cube (validated strictly against companion .bsp/.hdr below)
        if len(raw_primary) < 1020:
            raise ValueError(f"Truncated Agilent FPA .dat header ({len(raw_primary)} < 1020): {file_path.name}")

    # 2. Case-insensitive companion lookup in parent directory
    stem_lower = file_path.stem.lower()
    hdr_path: Path | None = None
    dat_path: Path | None = None
    bsp_path: Path | None = None
    tile_re = re.compile(rf"^{re.escape(stem_lower)}_(\d+)_(\d+)\.dmd$", re.IGNORECASE)
    dmd_tiles: dict[tuple[int, int], Path] = {}

    for sib in sorted(file_path.parent.iterdir()):
        if not sib.is_file():
            continue
        s_ext = sib.suffix.lower()
        s_stem = sib.stem.lower()
        if s_stem == stem_lower:
            if s_ext == ".hdr":
                hdr_path = sib
            elif s_ext == ".dat":
                dat_path = sib
            elif s_ext == ".bsp":
                bsp_path = sib
        else:
            m = tile_re.match(sib.name)
            if m:
                dmd_tiles[(int(m.group(1)), int(m.group(2)))] = sib

    if ext == ".dat":
        dat_path = file_path
    if ext in (".seq", ".dat") and bsp_path is not None:
        bsp_streams = _parse_ole2_cfbf(bsp_path.read_bytes(), bsp_path.name)
        ole_meta = _parse_agilent_ole2_meta(bsp_streams, bsp_path.name)

    # 3. Resolve wavenumber axis & ENVI dimensions
    hdr_nx: int | None = None
    hdr_ny: int | None = None
    hdr_nb: int | None = None
    hdr_off = 1020
    wn_hdr: np.ndarray | None = None

    if hdr_path is not None:
        hdr = _parse_envi_hdr(hdr_path.read_text(encoding="latin-1", errors="replace"), hdr_path.name)
        if "samples" in hdr:
            hdr_nx = int(hdr["samples"])
        if "lines" in hdr:
            hdr_ny = int(hdr["lines"])
        if "bands" in hdr:
            hdr_nb = int(hdr["bands"])
        if "header offset" in hdr:
            hdr_off = int(hdr["header offset"])
        if "data type" in hdr and int(hdr["data type"]) != 4:
            raise ValueError(f"Unsupported Agilent ENVI data type ({hdr['data type']}): {hdr_path.name}")
        if "interleave" in hdr and hdr["interleave"].strip().lower() != "bsq":
            raise ValueError(f"Unsupported Agilent ENVI interleave ({hdr['interleave']}): {hdr_path.name}")
        if "wavelength" in hdr:
            raw_wl = hdr["wavelength"].strip().strip("{}").strip()
            wl_vals = [float(tok) for tok in re.split(r"[,\s]+", raw_wl) if tok]
            wn_hdr = np.asarray(wl_vals, dtype=np.float64)
            if not np.all(np.isfinite(wn_hdr)):
                raise ValueError(f"Non-finite wavelengths in Agilent ENVI header: {hdr_path.name}")
            if hdr_nb is not None and wn_hdr.size != hdr_nb:
                raise ValueError(f"Agilent ENVI wavelength count ({wn_hdr.size}) != bands ({hdr_nb}): {hdr_path.name}")

    wn: np.ndarray | None = None
    y_hint = ole_meta["y_unit_hint"] if ole_meta else ""
    if wn_hdr is not None and wn_hdr.size >= 4:
        wn = wn_hdr
        if ole_meta is not None and ole_meta["n_points"] != wn.size:
            raise ValueError(
                f"Agilent FPA band count mismatch between ENVI ({wn.size}) and OLE2 ({ole_meta['n_points']}): {file_path.name}"
            )
    elif ole_meta is not None:
        wn = ole_meta["wavenumbers"]
    if wn is None or wn.size < 4:
        raise ValueError(f"Missing wavenumber metadata (.hdr or .bsp/.dmt) for Agilent FPA file: {file_path.name}")
    nb = int(wn.size)

    # 4. Decode FPA cube strictly (.dat if present; else stitched mosaic .dmd tiles)
    if dat_path is not None:
        cube, nx, ny, _ = _validate_agilent_fpa_binary_cube(
            dat_path.read_bytes(),
            dat_path.name,
            header_offset=hdr_off,
            expected_nx=hdr_nx,
            expected_ny=hdr_ny,
            expected_nb=nb,
        )
    elif dmd_tiles:
        tx_vals = sorted({tx for tx, _ in dmd_tiles})
        ty_vals = sorted({ty for _, ty in dmd_tiles})
        ntx, nty = len(tx_vals), len(ty_vals)
        if tx_vals != list(range(ntx)) or ty_vals != list(range(nty)) or len(dmd_tiles) != ntx * nty:
            raise ValueError(f"Incomplete Agilent FPA mosaic .dmd tile grid for {file_path.name}")
        first_cube, tnx, tny, _ = _validate_agilent_fpa_binary_cube(
            dmd_tiles[(0, 0)].read_bytes(), dmd_tiles[(0, 0)].name, header_offset=1020, expected_nb=nb
        )
        nx, ny = ntx * tnx, nty * tny
        if nx * ny > MAX_COLLECTION_SPECTRA:
            raise ValueError(f"Agilent FPA mosaic pixel count ({nx * ny}) exceeds limit ({MAX_COLLECTION_SPECTRA})")
        cube = np.empty((ny, nx, nb), dtype=np.float64)
        for ty in range(nty):
            for tx in range(ntx):
                if tx == 0 and ty == 0:
                    tc = first_cube
                else:
                    tc, cnx, cny, _ = _validate_agilent_fpa_binary_cube(
                        dmd_tiles[(tx, ty)].read_bytes(),
                        dmd_tiles[(tx, ty)].name,
                        header_offset=1020,
                        expected_nx=tnx,
                        expected_ny=tny,
                        expected_nb=nb,
                    )
                    if cnx != tnx or cny != tny:
                        raise ValueError(f"Inconsistent Agilent .dmd tile shape at ({tx},{ty})")
                row_start = ty * tny
                cube[row_start : row_start + tny, tx * tnx : (tx + 1) * tnx, :] = tc
    else:
        raise ValueError(f"Missing Agilent FPA cube data companion (.dat or .dmd) for {file_path.name}")

    n_pixels = ny * nx
    if n_pixels > MAX_COLLECTION_SPECTRA:
        raise ValueError(f"Agilent FPA pixel count ({n_pixels}) exceeds limit ({MAX_COLLECTION_SPECTRA}): {file_path.name}")
    flat_y = cube.reshape((n_pixels, nb))
    y_scale = detect_y_scale(flat_y[0], y_hint or "AB", wavenumbers=wn)
    vfmt = "agilent_fpa_seq" if ext == ".seq" else ("agilent_fpa_dat" if ext == ".dat" else "agilent_fpa_dmt")

    out: list[RawVendorSpectrum] = []
    for idx in range(n_pixels):
        iy, ix = divmod(idx, nx)
        title = f"{file_path.stem} [{iy},{ix}]"
        meta: dict[str, Any] = {
            "file": file_path.name,
            "reader": vfmt,
            "vendor": "Agilent/Varian",
            "NPT": nb,
            "FXV": round(float(wn[0]), 4),
            "LXV": round(float(wn[-1]), 4),
            "FPA_SHAPE": [ny, nx, nb],
            "SPECTRUM_INDEX": idx,
            "SPECTRUM_TOTAL": n_pixels,
            "SNM_DECODED": title,
            "title": title,
        }
        out.append(
            RawVendorSpectrum(
                wavenumbers=wn.copy(),
                intensity=flat_y[idx].copy(),
                y_scale=y_scale,
                vendor_format=vfmt,
                title=title,
                metadata=meta,
            )
        )
    return out


def load_multi_vendor_bytes(raw: bytes, filename: str = "spectrum") -> list[RawVendorSpectrum]:
    """Auto-detect and decode Thermo .spa/.spg/.srs, GRAMS .spc, PerkinElmer .sp, Bruker OPUS, ASCII .asp, or tabular CSV/TSV."""
    if is_thermo_spa_or_spg(raw):
        return parse_thermo_spa_bytes(raw, filename=filename)
    if is_grams_spc(raw):
        return parse_grams_spc_bytes(raw, filename=filename)
    if is_perkinelmer_sp(raw):
        return parse_perkinelmer_sp_bytes(raw, filename=filename)
    if len(raw) >= 24 and raw[:4] == b"\x0a\x0a\xfe\xfe":
        return parse_opus_collection_pure_python_bytes(raw, filename=filename)
    if is_jasco_jws(raw):
        return parse_jasco_jws_bytes(raw, filename=filename)
    if is_asp_spectrum(raw):
        return parse_asp_bytes(raw, filename=filename)
    return parse_tabular_spectrum_bytes(raw, filename=filename)


def load_multi_vendor_file(path: str | Any) -> list[RawVendorSpectrum]:
    """Read a multi-vendor FTIR file from disk and decode all contained spectra."""
    from pathlib import Path

    p = Path(path)
    if is_agilent_fpa_entry_file(p):
        return parse_agilent_fpa_file(p)
    raw = p.read_bytes()
    return load_multi_vendor_bytes(raw, filename=p.name)

