"""Stage 1: Offline Bruker OPUS (.0) & JCAMP-DX ingestion, unit normalization, masking, arPLS baseline, and noise estimation."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
import re
import struct
from typing import Any

import numpy as np
from scipy import sparse
from scipy.sparse.linalg import spsolve

# Narrow CO2 mask preserving the 2245-2295 cm^-1 isocyanate (-N=C=O) window (ADR-0001).
CO2_MASK_RANGE: tuple[float, float] = (2295.0, 2395.0)
# Diamond ATR two-phonon absorption core window; 2235-2295 cm^-1 is flagged as attenuated wing.
DIAMOND_ATR_MASK_RANGE: tuple[float, float] = (1900.0, 2235.0)
DIAMOND_WING_RANGE: tuple[float, float] = (2235.0, 2295.0)
OPUS_MAGIC_PREFIX = b"\x0a\x0a\xfe\xfe"


@dataclass
class Spectrum:
    """Conditioned FTIR absorbance spectrum with explicit masks, noise floor, and native raw trace."""

    wavenumbers: np.ndarray
    absorbance: np.ndarray
    baseline: np.ndarray
    corrected: np.ndarray
    valid_mask: np.ndarray
    sigma_noise: float
    modality: str = "diamond_atr"
    source_unit: str = "AB"
    mask_ranges: dict[str, list[tuple[float, float]]] = field(default_factory=dict)
    metadata: dict[str, Any] = field(default_factory=dict)
    raw_wavenumbers: np.ndarray | None = None
    raw_absorbance: np.ndarray | None = None

    @property
    def min_wn(self) -> float:
        return float(self.wavenumbers[0])

    @property
    def max_wn(self) -> float:
        return float(self.wavenumbers[-1])

    @property
    def peak_scale(self) -> float:
        """Maximum baseline-corrected absorbance on valid channels (robust amplitude scale)."""
        vals = self.corrected[self.valid_mask]
        if vals.size == 0:
            return 1e-4
        return float(max(np.max(vals), 1e-4))


def transmittance_to_absorbance(values: np.ndarray) -> tuple[np.ndarray, str]:
    """Convert transmittance (either 0-100 %T or 0-1 fraction) to absorbance."""
    arr = np.asarray(values, dtype=float)
    finite = arr[np.isfinite(arr)]
    if finite.size == 0:
        raise ValueError("Transmittance array contains no finite values.")
    p95 = float(np.percentile(finite, 95))
    if p95 > 1.5:
        frac = arr / 100.0
        unit = "TR_PERCENT"
    else:
        frac = arr.copy()
        unit = "TR_FRACTION"
    clipped = np.clip(frac, 1e-6, None)
    return -np.log10(clipped), unit


def arpls_baseline(
    y: np.ndarray,
    lam: float = 1e5,
    ratio: float = 1e-3,
    max_iter: int = 30,
) -> np.ndarray:
    """Asymmetrically reweighted penalized least squares baseline (Baek et al., 2015)."""
    y = np.asarray(y, dtype=float)
    n = y.size
    if n < 5:
        return np.zeros_like(y)

    diags = np.array([1.0, -2.0, 1.0])
    d_mat = sparse.diags(diags, [0, 1, 2], shape=(n - 2, n), format="csc")
    h_mat = lam * (d_mat.T @ d_mat)

    w = np.ones(n, dtype=float)
    z = y.copy()
    for _ in range(max_iter):
        w_mat = sparse.diags(w, 0, shape=(n, n), format="csc")
        z = spsolve(w_mat + h_mat, w * y)
        d = y - z
        dn = d[d < 0]
        if dn.size < 3:
            break
        m = float(np.mean(dn))
        s = float(np.std(dn))
        if s < 1e-12:
            break
        arg = np.clip(2.0 * (d - (2.0 * s - m)) / s, -60.0, 60.0)
        w_new = 1.0 / (1.0 + np.exp(arg))
        if np.linalg.norm(w - w_new) / max(np.linalg.norm(w), 1e-12) < ratio:
            w = w_new
            break
        w = w_new
    return np.asarray(z, dtype=float)


def estimate_noise_sigma(
    wavenumbers: np.ndarray,
    corrected: np.ndarray,
    valid_mask: np.ndarray,
) -> float:
    """Estimate additive noise standard deviation via robust MAD of 2nd differences."""

    def _mad_sigma(arr: np.ndarray) -> float | None:
        if arr.size < 10:
            return None
        d2 = np.diff(arr, n=2)
        mad = float(np.median(np.abs(d2 - np.median(d2))))
        return mad / (0.67448975 * np.sqrt(6.0))

    quiet = valid_mask & (wavenumbers >= 2500.0) & (wavenumbers <= 2700.0)
    sig_quiet = _mad_sigma(corrected[quiet]) if int(np.sum(quiet)) >= 25 else None
    sig_global = _mad_sigma(corrected[valid_mask])

    candidates = [s for s in (sig_quiet, sig_global) if s is not None and np.isfinite(s)]
    if not candidates:
        return 1e-4
    return float(max(min(candidates), 1e-5))


def condition_spectrum(
    wavenumbers: np.ndarray,
    intensity: np.ndarray,
    *,
    is_transmittance: bool = False,
    modality: str = "diamond_atr",
    grid_step_cm1: float | None = 2.0,
    mask_co2: bool = True,
    arpls_lam: float = 1e5,
    metadata: dict[str, Any] | None = None,
) -> Spectrum:
    """Normalize units, sort ascending, apply hardware/CO2 masks, subtract arPLS baseline, and estimate noise."""
    wn = np.asarray(wavenumbers, dtype=float)
    y_raw = np.asarray(intensity, dtype=float)
    if wn.ndim != 1 or y_raw.ndim != 1 or wn.size != y_raw.size:
        raise ValueError("wavenumbers and intensity must be 1D arrays of equal length.")

    finite = np.isfinite(wn) & np.isfinite(y_raw)
    wn = wn[finite]
    y_raw = y_raw[finite]
    if wn.size < 10:
        raise ValueError("Spectrum has fewer than 10 finite data points.")

    order = np.argsort(wn)
    wn = wn[order]
    y_raw = y_raw[order]

    wn_unique, idx_unique = np.unique(wn, return_index=True)
    if wn_unique.size != wn.size:
        wn = wn_unique
        y_raw = y_raw[idx_unique]

    if is_transmittance:
        absorbance, source_unit = transmittance_to_absorbance(y_raw)
    else:
        absorbance = y_raw.copy()
        source_unit = "AB"

    raw_wn = wn.copy()
    raw_abs = absorbance.copy()

    if grid_step_cm1 is not None and grid_step_cm1 > 0:
        start = np.ceil(wn[0] / grid_step_cm1) * grid_step_cm1
        stop = np.floor(wn[-1] / grid_step_cm1) * grid_step_cm1
        if stop > start + 5.0 * grid_step_cm1:
            new_wn = np.arange(start, stop + 0.5 * grid_step_cm1, grid_step_cm1)
            absorbance = np.interp(new_wn, wn, absorbance)
            wn = new_wn

    effective_modality = modality
    if modality == "auto":
        dtc_str = str((metadata or {}).get("DTC", "")).upper()
        effective_modality = "micro_mct" if ("MCT" in dtc_str or float(wn[0]) >= 580.0) else "diamond_atr"

    valid_mask = np.ones(wn.size, dtype=bool)
    mask_ranges: dict[str, list[tuple[float, float]]] = {}
    meta = dict(metadata or {})
    meta["modality"] = effective_modality
    meta["grid_step_cm1"] = float(np.median(np.diff(wn)))

    if mask_co2:
        lo, hi = CO2_MASK_RANGE
        valid_mask &= ~((wn >= lo) & (wn <= hi))
        mask_ranges["co2_narrow"] = [(lo, hi)]

    if effective_modality == "diamond_atr":
        lo, hi = DIAMOND_ATR_MASK_RANGE
        valid_mask &= ~((wn >= lo) & (wn <= hi))
        mask_ranges["diamond_atr_phonon"] = [(lo, hi)]
        meta["attenuated_wing_cm1"] = DIAMOND_WING_RANGE

    # Interpolate across masked intervals before baseline fitting so strong CO2 bands do not warp the baseline.
    y_for_baseline = absorbance.copy()
    if not np.all(valid_mask) and np.sum(valid_mask) >= 5:
        y_for_baseline[~valid_mask] = np.interp(wn[~valid_mask], wn[valid_mask], absorbance[valid_mask])

    baseline = arpls_baseline(y_for_baseline, lam=arpls_lam)
    corrected = absorbance - baseline
    sigma_noise = estimate_noise_sigma(wn, corrected, valid_mask)

    return Spectrum(
        wavenumbers=wn,
        absorbance=absorbance,
        baseline=baseline,
        corrected=corrected,
        valid_mask=valid_mask,
        sigma_noise=sigma_noise,
        modality=effective_modality,
        source_unit=source_unit,
        mask_ranges=mask_ranges,
        metadata=meta,
        raw_wavenumbers=raw_wn,
        raw_absorbance=raw_abs,
    )


def _load_jcamp_dx(
    file_path: Path,
    *,
    modality: str = "auto",
    grid_step_cm1: float | None = 2.0,
) -> Spectrum:
    """Parse ASCII JCAMP-DX files (including JCAMP files saved with a .0 extension)."""
    text = file_path.read_text(encoding="latin-1", errors="replace")
    headers: dict[str, str] = {}
    y_vals: list[float] = []
    in_xydata = False
    xy_mode = ""

    for raw_line in text.splitlines():
        line = raw_line.strip()
        if not line:
            continue
        if line.startswith("##"):
            key_val = line[2:].split("=", 1)
            key = key_val[0].strip().upper()
            val = key_val[1].split("$$", 1)[0].strip() if len(key_val) > 1 else ""
            if key in ("XYDATA", "XYPOINTS"):
                in_xydata = True
                xy_mode = f"{key}:{val}"
                continue
            if key == "END":
                break
            in_xydata = False
            headers[key] = val
            continue

        if in_xydata:
            nums = re.findall(r"[-+]?\d*\.?\d+(?:[eE][-+]?\d+)?", line)
            if len(nums) >= 2:
                # Standard (X++(Y..Y)) row: first token is row X, remaining tokens are sequential Y values.
                if "XYDATA" in xy_mode:
                    y_vals.extend(float(v) for v in nums[1:])
                else:
                    # XYPOINTS pairs
                    for i in range(1, len(nums), 2):
                        y_vals.append(float(nums[i]))

    if len(y_vals) < 10:
        raise ValueError(f"JCAMP-DX file {file_path.name} yielded fewer than 10 Y values.")

    firstx = float(headers["FIRSTX"])
    lastx = float(headers["LASTX"])
    xfactor = float(headers.get("XFACTOR", "1.0"))
    yfactor = float(headers.get("YFACTOR", "1.0"))
    yunits = headers.get("YUNITS", "ABSORBANCE").upper()

    wn = np.linspace(firstx * xfactor, lastx * xfactor, len(y_vals), dtype=float)
    y = np.asarray(y_vals, dtype=float) * yfactor
    is_tr = "TRANSMIT" in yunits or yunits in ("T", "%T")

    meta: dict[str, Any] = {
        "file": file_path.name,
        "reader": "jcamp_dx",
        "title": headers.get("TITLE", file_path.stem),
        "NPT": len(y_vals),
        "SNM_DECODED": headers.get("TITLE", file_path.stem),
        "CNM_DECODED": _decode_opus_text(headers.get("ORIGIN", "").encode("latin-1", errors="ignore")),
    }
    return condition_spectrum(
        wn,
        y,
        is_transmittance=is_tr,
        modality=modality,
        grid_step_cm1=grid_step_cm1,
        metadata=meta,
    )


def _decode_opus_text(raw_bytes: bytes) -> str:
    """Decode OPUS metadata strings cleanly (handles Shift-JIS/CP932 stored under CPG=1252)."""
    data = raw_bytes.split(b"\x00", 1)[0].strip()
    if not data:
        return ""
    try:
        return data.decode("utf-8").strip()
    except UnicodeDecodeError:
        pass
    try:
        return data.decode("cp932").strip()
    except UnicodeDecodeError:
        return data.decode("latin-1", errors="ignore").strip()


def _extract_opus_binary_meta(raw: bytes) -> dict[str, Any]:
    """Extract hidden OPUS parameter blocks (HIS, RES, FXV, LXV, MXY, MNY, SNM, CNM, I01, I09) offline."""
    out: dict[str, Any] = {}
    if len(raw) < 24 or not raw.startswith(OPUS_MAGIC_PREFIX):
        return out
    dir_off, _max_blk, num_blk = struct.unpack_from("<III", raw, 12)
    for i in range(min(num_blk, 256)):
        off = dir_off + i * 12
        if off + 12 > len(raw):
            break
        _btype, chunk_words, ptr = struct.unpack_from("<III", raw, off)
        blen = chunk_words * 4
        if ptr + blen > len(raw) or blen < 8:
            continue
        pos, end = ptr, ptr + blen
        while pos + 8 <= end:
            tag = raw[pos : pos + 4]
            if tag[3] == 0 and all(32 <= c < 127 for c in tag[:3]):
                tname = tag[:3].decode("ascii")
                if tname == "END":
                    break
                ptype, plen_words = struct.unpack_from("<HH", raw, pos + 4)
                vstart = pos + 8
                vlen = plen_words * 2
                if vstart + vlen > end:
                    break
                val_raw = raw[vstart : vstart + vlen]
                if ptype == 0 and vlen >= 4:
                    out[tname] = struct.unpack_from("<i", val_raw, 0)[0]
                elif ptype == 1 and vlen >= 8:
                    out[tname] = struct.unpack_from("<d", val_raw, 0)[0]
                elif ptype in (2, 3, 4):
                    decoded = _decode_opus_text(val_raw)
                    out[tname] = decoded
                    if tname in ("SNM", "I01") and decoded and not out.get("SNM_DECODED"):
                        out["SNM_DECODED"] = decoded
                    if tname in ("CNM", "I09") and decoded and not out.get("CNM_DECODED"):
                        out["CNM_DECODED"] = decoded
                pos = vstart + vlen
            else:
                break
    return out


def load_opus_file(
    path: str | Path,
    *,
    modality: str = "auto",
    grid_step_cm1: float | None = 2.0,
) -> Spectrum:
    """Load a Bruker OPUS binary file (.0, .1, ...) or JCAMP-DX ASCII spectrum offline."""
    file_path = Path(path)
    if not file_path.exists():
        raise FileNotFoundError(f"OPUS file not found: {file_path}")

    raw_bytes = file_path.read_bytes()
    head = raw_bytes[:64]
    head_ascii = head.decode("latin-1", errors="ignore").lstrip()
    if head_ascii.startswith("##TITLE=") or head_ascii.startswith("##JCAMP"):
        return _load_jcamp_dx(file_path, modality=modality, grid_step_cm1=grid_step_cm1)

    if not head.startswith(OPUS_MAGIC_PREFIX):
        raise ValueError(
            f"Unsupported file header for {file_path.name} (neither Bruker OPUS binary nor JCAMP-DX)."
        )

    bin_meta = _extract_opus_binary_meta(raw_bytes)

    # Primary backend: brukeropus
    try:
        from brukeropus import read_opus  # type: ignore

        opus = read_opus(str(file_path))
        dkeys = list(getattr(opus, "data_keys", []))
        block = None
        is_tr = False
        for key in ("a", "ab"):
            if key in dkeys:
                block = getattr(opus, key)
                is_tr = False
                break
        if block is None:
            for key in ("t", "tr"):
                if key in dkeys:
                    block = getattr(opus, key)
                    is_tr = True
                    break
        if block is None:
            raise ValueError(f"No A/AB/T/TR data block found in {file_path.name} (keys={dkeys})")

        wn = np.asarray(block.x, dtype=float)
        y = np.asarray(block.y, dtype=float)
        meta: dict[str, Any] = dict(bin_meta)
        meta["file"] = file_path.name
        meta["reader"] = "brukeropus"
        pdict = dict(opus.params) if hasattr(opus, "params") else {}
        bparams = dict(block.params) if hasattr(block, "params") and block.params else {}
        for attr in ("res", "zff", "fxv", "lxv", "npt", "ins", "dtc", "bms", "snm"):
            val = pdict.get(attr, bparams.get(attr))
            if val is not None and attr.upper() not in meta:
                meta[attr.upper()] = val
        return condition_spectrum(
            wn,
            y,
            is_transmittance=is_tr,
            modality=modality,
            grid_step_cm1=grid_step_cm1,
            metadata=meta,
        )
    except ImportError:
        pass

    # Fallback backend: opusFC
    try:
        import opusFC  # type: ignore

        dbs = opusFC.listContents(str(file_path))
        ab_keys = [k for k in dbs if k[0] == "AB"]
        tr_keys = [k for k in dbs if k[0] == "TR"]
        if ab_keys:
            data = opusFC.getOpusData(str(file_path), ab_keys[0])
            is_tr = False
        elif tr_keys:
            data = opusFC.getOpusData(str(file_path), tr_keys[0])
            is_tr = True
        else:
            raise ValueError(f"No AB or TR data block found in {file_path.name}")

        meta = dict(bin_meta)
        meta["file"] = file_path.name
        meta["reader"] = "opusFC"
        params = getattr(data, "parameters", {}) or {}
        for key in ("RES", "ZFF", "FXV", "LXV", "NPT", "INS", "DTC", "BMS"):
            if key in params and key not in meta:
                meta[key] = params[key]
        return condition_spectrum(
            np.asarray(data.x, dtype=float),
            np.asarray(data.y, dtype=float),
            is_transmittance=is_tr,
            modality=modality,
            grid_step_cm1=grid_step_cm1,
            metadata=meta,
        )
    except ImportError as exc:
        raise RuntimeError(
            "Reading Bruker OPUS (.0) files requires 'brukeropus' or 'opusFC'. "
            "Install with: pip install brukeropus"
        ) from exc
