"""Offline Cross-Platform (Windows + Linux) Industrial FTIR Workbench & Local Agent REST API v4.2.0."""

from __future__ import annotations

import base64
from dataclasses import asdict
import hmac
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import re
import shutil
import string
import subprocess
import sys
import tempfile
import threading
import urllib.parse
import webbrowser

import numpy as np

from spectra_axiom.agent_protocol import (
    ENGINE_VERSION,
    SCHEMA_VERSION,
    batch_analyze_directory,
    build_agent_envelope,
)
from spectra_axiom.axioms import evaluate_spectroscopic_axioms
from spectra_axiom.corpus_audit import audit_corpus_directory, corpus_audit_to_dict
from spectra_axiom.forensics import audit_basis_candidate, evaluate_measurement_forensics
from spectra_axiom.frontier_physics import (
    blind_mcr_als_unmix,
    recover_kramers_kronig_dispersion,
)
from spectra_axiom.lab_tools import (
    compare_spectra,
    search_local_folder,
    subtract_reference_spectrum,
)
from spectra_axiom.local_adaptation import (
    LocalLabPack,
    analyze_with_lab_pack,
    build_archetype_from_spectra,
    lab_pack_to_dict,
    load_lab_pack,
    merge_ontology_with_pack,
    save_lab_pack,
)
from spectra_axiom.opus_io import OPTICAL_MODALITIES, Spectrum, load_opus_file
from spectra_axiom.report_8d import Report8DMetadata, compute_sha256, generate_8d_report_html
from spectra_axiom.rules_l1 import evaluate_level1_rules
from spectra_axiom.denovo_physics import infer_denovo_structure
from spectra_axiom.maxwell_tomography import (
    analyze_hyperspectral_fpa,
    generate_synthetic_fpa_cube,
    invert_atr_optical_constants,
    make_lorentz_optical_constants,
    run_virtual_microtome_dual_crystal,
)
from spectra_axiom.native_bridge import c_fresnel_2layer_forward, native_backend_info
from spectra_axiom.i18n import LANGUAGE_NAMES, SUPPORTED_LANGUAGES, normalize_lang
from spectra_axiom.unmix import (
    ArchetypeAtom,
    UNMIX_GRID_MAX,
    UNMIX_GRID_MIN,
    UNMIX_GRID_STEP,
    _shift_column,
    _standard_grid,
    analyze_spectrum_full,
    extract_unified_verdict,
    build_default_physics_basis,
    load_basis_json,
)


def _resolve_ui_dir() -> Path:
    """Locate bundled static UI assets for both source installs and PyInstaller bundles."""
    here = Path(__file__).resolve().parent / "ui"
    if here.is_dir():
        return here
    meipass = getattr(sys, "_MEIPASS", None)
    if meipass:
        cand = Path(meipass) / "spectra_axiom" / "ui"
        if cand.is_dir():
            return cand
        cand2 = Path(meipass) / "ui"
        if cand2.is_dir():
            return cand2
    return here


def _load_bundled_html_page() -> str:
    """Assemble self-contained air-gapped workbench HTML from modular src/spectra_axiom/ui/* assets."""
    ui_dir = _resolve_ui_dir()
    template = (ui_dir / "index.html").read_text(encoding="utf-8")
    css = (ui_dir / "styles.css").read_text(encoding="utf-8")
    js_parts = [
        (ui_dir / "i18n.js").read_text(encoding="utf-8"),
        (ui_dir / "chart_engine.js").read_text(encoding="utf-8"),
        (ui_dir / "app.js").read_text(encoding="utf-8"),
    ]
    bundled_js = "\n\n".join(js_parts)
    return template.replace("/*__INJECT_CSS__*/", css).replace("/*__INJECT_JS__*/", bundled_js)


HTML_PAGE = _load_bundled_html_page()


def _infer_slot_from_filename(filename: str) -> tuple[str, str, str]:
    """Infer canonical physics-gate slot_id, family_label, and clean material_label from a pure QC filename."""
    stem = Path(filename).stem
    low = stem.lower()
    mapping = [
        (("ptfe", "teflon", "fluor"), "fluoropolymer", "Fluoropolymer", stem),
        (("silicone", "pdms", "vmq"), "silicone_pdms", "Siloxane (PDMS)", stem),
        (("caco3", "calcium_carb", "calcite"), "carbonate_caco3", "Carbonate Mineral", stem),
        (("aloh", "al(oh)", "aluminum_hydroxide"), "alumina_hydroxide", "Metal Hydroxide", stem),
        (("silica", "sio2", "talc", "mica", "kaolin", "glass"), "silicate_mineral", "Silicate Mineral", stem),
        (("polycarbonate", "_pc(", "_pc_", "pc("), "polycarbonate", "Polycarbonate", stem),
        (("pmma", "acrylic", "methacrylat"), "acrylic", "Acrylic / Methacrylate", stem),
        (("polyamide", "nylon", "pa6", "pa12", "pa66"), "polyamide", "Polyamide (Nylon)", stem),
        (("polyimide", "kapton", "pei", "upilex"), "polyimide", "Polyimide (PI/PEI)", stem),
        (("pet", "pbt", "polyester"), "polyester", "Aromatic Polyester", stem),
        (("tpu", "polyurethane", "pu("), "polyurethane", "Polyurethane", stem),
        (("abs", "ps(", "polystyrene", "hips", "sps"), "styrenic", "Styrenic Polymer", stem),
        (("epoxy", "phenolic"), "epoxy_phenolic", "Epoxy / Phenolic", stem),
        (("pvc", "vinyl_chlor"), "pvc_vinyl", "PVC (Polyvinyl Chloride)", stem),
        (("dop", "dehp", "dbp", "bbp", "dibp", "phthalate"), "phthalate_plasticizer", "Phthalate Plasticizer", stem),
        (("pp(", "pe(", "polypropylene", "polyethylene", "olefin"), "polyolefin", "Polyolefin (PE/PP)", stem),
    ]
    for keys, slot_id, fam, mat in mapping:
        if any(k in low for k in keys):
            return slot_id, fam, mat
    clean_slot = "".join(ch if ch.isalnum() else "_" for ch in low).strip("_")[:24] or "custom_qc"
    return clean_slot, "Custom QC Material", stem


_SAFE_SUFFIX_RE = re.compile(r"^\.[A-Za-z0-9]{1,8}$")
_SPECTRAL_EXTS = {".0", ".1", ".2", ".3", ".4", ".jdx", ".dx", ".jcamp", ".spa", ".spc", ".sp", ".csv", ".dpt"}
MAX_REQUEST_BODY_BYTES = 32 * 1024 * 1024
MAX_UPLOAD_FILES = 200
MAX_MCR_FILES = 32


def _load_b64_spectrum(
    item: dict,
    *,
    modality: str = "auto",
    auto_denoise: bool = True,
    suppress_water_vapor: bool = True,
    micro_mode: bool = False,
    auto_strip_nc_filter: bool = True,
) -> tuple[str, Spectrum]:
    fname = Path(str(item.get("filename", "sample.0"))).name or "sample.0"
    b64_val = item.get("content_b64")
    if not isinstance(b64_val, str) or not b64_val:
        raise ValueError("Missing or invalid 'content_b64' string.")
    if (len(b64_val) * 3) // 4 > MAX_REQUEST_BODY_BYTES:
        raise ValueError(f"Encoded payload exceeds maximum allowed size ({MAX_REQUEST_BODY_BYTES} bytes).")
    blob = base64.b64decode(b64_val, validate=False)
    if len(blob) > MAX_REQUEST_BODY_BYTES:
        raise ValueError(f"Decoded payload exceeds maximum allowed size ({MAX_REQUEST_BODY_BYTES} bytes).")
    raw_suffix = Path(fname).suffix
    safe_suffix = raw_suffix if _SAFE_SUFFIX_RE.match(raw_suffix) else ".0"
    with tempfile.NamedTemporaryFile(suffix=safe_suffix, delete=False) as tf:
        tf.write(blob)
        tmp_path = Path(tf.name)
    try:
        spec = load_opus_file(
            tmp_path,
            modality=modality,
            auto_denoise=auto_denoise,
            suppress_water_vapor=suppress_water_vapor,
            micro_mode=micro_mode,
            auto_strip_nc_filter=auto_strip_nc_filter,
        )
    finally:
        tmp_path.unlink(missing_ok=True)
    spec.metadata["file"] = fname
    spec.metadata["source_sha256"] = compute_sha256(blob)
    return fname, spec


def _build_plot_payload(spec: Spectrum, decision_components, basis: list[ArchetypeAtom]) -> dict:
    """Create downsampled full-range plot curves (including Far-IR <650 & Mineral O-H >3700) + shift-aligned Stage 3 fit."""
    wn_full = spec.wavenumbers
    y_full = np.maximum(spec.corrected, 0.0)
    stride_full = max(1, wn_full.size // 440)

    grid = basis[0].wavenumbers
    obs_lo = max(float(grid[0]), spec.min_wn)
    obs_hi = min(float(grid[-1]), spec.max_wn)
    active = (grid >= obs_lo) & (grid <= obs_hi)

    wn_fit = grid[active]
    y_fit_obs = np.interp(wn_fit, spec.wavenumbers, y_full, left=0.0, right=0.0)
    y_norm_val = float(np.linalg.norm(y_fit_obs))
    y_norm = y_fit_obs / max(y_norm_val, 1e-8)

    by_id = {a.atom_id: a for a in basis}
    fit_norm = np.zeros_like(y_norm)
    for comp in decision_components:
        atom = by_id.get(comp.atom_id)
        if atom is None:
            continue
        col = atom.profile[active]
        cn = float(np.linalg.norm(col))
        if cn > 1e-8:
            col_n = col / cn
            shift_steps = int(round(comp.shift_cm1 / UNMIX_GRID_STEP))
            if shift_steps != 0:
                col_n = _shift_column(col_n, shift_steps)
            fit_norm += col_n * comp.weight

    resid_pos = np.maximum(y_norm - fit_norm, 0.0)
    fit_abs = fit_norm * y_norm_val
    res_abs = resid_pos * y_norm_val
    stride_fit = max(1, wn_fit.size // 420)

    masks: list[list[float]] = []
    for rngs in spec.mask_ranges.values():
        for lo, hi in rngs:
            masks.append([float(lo), float(hi)])

    return {
        "wn": [round(float(v), 1) for v in wn_full[::stride_full]],
        "y": [round(float(v), 4) for v in y_full[::stride_full]],
        "wn_fit": [round(float(v), 1) for v in wn_fit[::stride_fit]],
        "fit": [round(float(v), 4) for v in fit_abs[::stride_fit]],
        "resid_pos": [round(float(v), 4) for v in res_abs[::stride_fit]],
        "masks": masks,
    }


def _quick_filesystem_roots(allowed_root: Path | None) -> list[str]:
    if allowed_root is not None:
        return [str(allowed_root)]
    roots: list[str] = []
    home = Path.home()
    cwd = Path.cwd()
    for cand in (cwd, home):
        s = str(cand)
        if s not in roots and cand.exists():
            roots.append(s)
    if sys.platform.startswith("win"):
        for letter in string.ascii_uppercase:
            drv = f"{letter}:\\"
            if os.path.exists(drv) and drv not in roots:
                roots.append(drv)
    else:
        for posix_root in ("/", "/mnt", "/media"):
            if os.path.isdir(posix_root) and posix_root not in roots:
                roots.append(posix_root)
    return roots[:10]


def _count_spectra_shallow(folder: Path, limit: int = 200) -> int:
    count = 0
    try:
        with os.scandir(folder) as it:
            for idx, entry in enumerate(it):
                if idx >= limit:
                    break
                if entry.is_file(follow_symlinks=False):
                    if Path(entry.name).suffix.lower() in _SPECTRAL_EXTS:
                        count += 1
    except OSError:
        return 0
    return count


def create_server(
    host: str = "127.0.0.1",
    port: int = 0,
    initial_basis: list[ArchetypeAtom] | None = None,
    lab_pack: LocalLabPack | None = None,
    lab_pack_path: str | Path | None = None,
    allowed_root: str | Path | None = None,
    api_token: str | None = None,
) -> ThreadingHTTPServer:
    """Create the local offline Spectra-Axiom HTTP server (Industrial Workbench UI + /api/v1/* Agent REST API)."""
    env_root = os.environ.get("SPECTRA_AXIOM_ALLOWED_ROOT", "").strip()
    eff_root_raw = allowed_root if allowed_root is not None else (env_root or None)
    allowed_root_resolved = Path(eff_root_raw).resolve() if eff_root_raw else None

    env_tok = os.environ.get("SPECTRA_AXIOM_API_TOKEN", "").strip()
    eff_token = api_token if api_token is not None else (env_tok or None)

    def _validate_path(raw_path: str | Path) -> Path:
        s = str(raw_path)
        if not s or "\x00" in s:
            raise ValueError("Invalid file or directory path.")
        p = Path(s).expanduser()
        if allowed_root_resolved is not None:
            res = p.resolve()
            if not res.is_relative_to(allowed_root_resolved):
                raise PermissionError("Path is outside allowed root directory.")
            return res
        return p

    init_pack = lab_pack
    if init_pack is None and lab_pack_path:
        init_pack = load_lab_pack(_validate_path(lab_pack_path))
    state_lock = threading.RLock()
    state: dict[str, object] = {
        "basis": initial_basis if initial_basis is not None else build_default_physics_basis(),
        "lab_pack": init_pack,
        "lab_pack_path": Path(lab_pack_path) if lab_pack_path else None,
    }

    def _active_pack(req_pack_path: str | None = None) -> LocalLabPack | None:
        if req_pack_path:
            return load_lab_pack(_validate_path(req_pack_path))
        with state_lock:
            return state["lab_pack"]  # type: ignore[return-value]

    def _current_basis() -> list[ArchetypeAtom]:
        with state_lock:
            return list(state["basis"])  # type: ignore[arg-type]

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, format: str, *args) -> None:  # noqa: A002
            return

        def _send_security_headers(self, *, is_html: bool = False) -> None:
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("X-Frame-Options", "DENY")
            self.send_header("Referrer-Policy", "no-referrer")
            self.send_header("Cache-Control", "no-store")
            if is_html:
                self.send_header(
                    "Content-Security-Policy",
                    "default-src 'self'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; img-src 'self' data: blob:; connect-src 'self' ipc: http://ipc.localhost; frame-ancestors 'none'",
                )

        def _send_json(self, code: int, obj: object) -> None:
            raw = json.dumps(obj, ensure_ascii=False).encode("utf-8")
            self.send_response(code)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(raw)))
            self._send_security_headers(is_html=False)
            self.end_headers()
            self.wfile.write(raw)

        def _drain_small_body(self, content_length: int) -> None:
            if 0 < content_length <= 65536:
                try:
                    self.rfile.read(content_length)
                except Exception:
                    pass

        def _check_request_security(self, *, is_post: bool = False, content_length: int = 0) -> bool:
            # 1. DNS Rebinding guard on Host header
            host_hdr = (self.headers.get("Host") or "").strip()
            if host_hdr:
                h_lower = host_hdr.lower()
                if h_lower.startswith("["):
                    host_only = h_lower.split("]", 1)[0] + "]"
                else:
                    host_only = h_lower.rsplit(":", 1)[0] if h_lower.count(":") == 1 else h_lower
                allowed_hosts = {"127.0.0.1", "localhost", "::1", "[::1]", host.lower()}
                if host_only not in allowed_hosts:
                    if is_post:
                        self._drain_small_body(content_length)
                    self._send_json(403, {"error": "Forbidden Host header."})
                    return False

            # 2. Optional Bearer Token auth for API routes
            if eff_token and self.path.startswith("/api/"):
                auth_hdr = (self.headers.get("Authorization") or "").strip()
                expected = f"Bearer {eff_token}"
                if not hmac.compare_digest(auth_hdr, expected):
                    if is_post:
                        self._drain_small_body(content_length)
                    self._send_json(401, {"error": "Unauthorized: missing or invalid Bearer token."})
                    return False

            # 3. CSRF & Content-Type checks on POST
            if is_post:
                sfs = (self.headers.get("Sec-Fetch-Site") or "").strip().lower()
                if sfs == "cross-site":
                    self._drain_small_body(content_length)
                    self._send_json(403, {"error": "Cross-site POST blocked by CSRF policy."})
                    return False
                origin_hdr = (self.headers.get("Origin") or "").strip()
                if origin_hdr:
                    parsed = urllib.parse.urlparse(origin_hdr)
                    orig_host = (parsed.hostname or "").lower()
                    orig_port = parsed.port
                    srv_port = int(self.server.server_address[1])
                    if orig_host not in {"127.0.0.1", "localhost", "::1", host.lower()}:
                        self._drain_small_body(content_length)
                        self._send_json(403, {"error": "Cross-origin POST blocked by CSRF policy."})
                        return False
                    if orig_port is not None and orig_port != srv_port:
                        self._drain_small_body(content_length)
                        self._send_json(403, {"error": "Origin port mismatch blocked by CSRF policy."})
                        return False
                if content_length > 0:
                    ctype = (self.headers.get("Content-Type") or "").strip().lower()
                    if not ctype.startswith("application/json"):
                        self._drain_small_body(content_length)
                        self._send_json(415, {"error": "Unsupported Media Type: expected application/json."})
                        return False
            return True

        def do_GET(self) -> None:  # noqa: N802
            if not self._check_request_security(is_post=False):
                return
            if self.path == "/" or self.path.startswith("/?"):
                body = HTML_PAGE.encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(body)))
                self._send_security_headers(is_html=True)
                self.end_headers()
                self.wfile.write(body)
                return
            if self.path == "/api/v1/i18n":
                self._send_json(
                    200,
                    {
                        "supported_languages": list(SUPPORTED_LANGUAGES),
                        "language_names": LANGUAGE_NAMES,
                    },
                )
                return
            if self.path == "/api/v1/lab_pack":
                lp = _active_pack()
                self._send_json(
                    200,
                    {
                        "schema_version": SCHEMA_VERSION,
                        "total_archetypes": len(merge_ontology_with_pack(lp)),
                        "lab_pack": lab_pack_to_dict(lp) if lp is not None else None,
                    },
                )
                return
            if self.path == "/api/v1/health":
                lp = _active_pack()
                self._send_json(
                    200,
                    {
                        "status": "ok",
                        "schema_version": SCHEMA_VERSION,
                        "engine_version": ENGINE_VERSION,
                        "platform": sys.platform,
                        "archetype_count": len(merge_ontology_with_pack(lp)),
                        "native_backend": native_backend_info(),
                        "library_status": __import__("spectra_axiom.library", fromlist=["library_status"]).library_status(),
                        "supported_languages": list(SUPPORTED_LANGUAGES),
                        "lab_pack": lp.lab_name if lp is not None else None,
                        "custom_archetypes": [a.species_id for a in lp.custom_archetypes] if lp is not None else [],
                        "endpoints": [
                            "GET /api/v1/health",
                            "GET /api/v1/native_info",
                            "GET /api/v1/i18n",
                            "GET /api/v1/lab_pack",
                            "POST /api/v1/analyze",
                            "POST /api/v1/batch",
                            "POST /api/v1/audit",
                            "POST /api/v1/subtract",
                            "POST /api/v1/kk_recover",
                            "POST /api/v1/custom_archetype",
                            "POST /api/v1/optical_invert",
                            "POST /api/v1/tomography",
                            "POST /api/v1/denovo_physics",
                            "POST /api/v1/hyperspectral_demo",
                            "POST /api/v1/field_optics",
                            "POST /api/v1/process_gauges",
                            "POST /api/v1/golden_lot",
                            "POST /api/v1/plant_provenance",
                            "POST /api/v1/blind_mcr_als",
                            "POST /api/v1/train_60s",
                        ],
                    },
                )
                return
            if self.path == "/api/v1/native_info":
                self._send_json(200, native_backend_info())
                return
            if self.path == "/api/v1/library_status":
                from spectra_axiom.library import library_status as _lib_st

                self._send_json(200, _lib_st())
                return
            if self.path == "/api/demo":
                from spectra_axiom.cli import make_synthetic_spectrum
                from spectra_axiom.opus_io import condition_spectrum

                demos = [
                    (
                        "Demo1_PP_plus_Talc_MineralOH.0",
                        [(3676, 0.14, 14), (2954, 0.55, 45), (2918, 0.48, 28), (2838, 0.25, 20), (1456, 0.20, 22), (1376, 0.22, 14), (1020, 0.60, 80), (998, 0.14, 14), (973, 0.15, 14), (672, 0.16, 20)],
                        "micro_mct",
                        650.0,
                    ),
                    (
                        "Demo2_PVC_FarIR_CCl_plus_CaCO3.0",
                        [(2914, 0.30, 34), (1425, 0.55, 90), (1254, 0.45, 28), (875, 0.24, 14), (712, 0.09, 12), (690, 0.25, 24), (617, 0.42, 24)],
                        "diamond_atr",
                        500.0,
                    ),
                    (
                        "Demo3_Uncured_SGA_Methacrylate_Monomer.0",
                        [(2954, 0.32, 34), (2924, 0.28, 26), (1720, 0.95, 24), (1638, 0.25, 15), (1450, 0.24, 22), (1298, 0.54, 18), (1160, 0.80, 38), (814, 0.14, 12)],
                        "micro_mct",
                        650.0,
                    ),
                ]
                out = []
                lp = _active_pack()
                cur_basis = _current_basis()
                for name, pks, mod, wmin in demos:
                    wn, y = make_synthetic_spectrum(pks, wn_min=wmin, seed=7)
                    spec = condition_spectrum(wn, y, modality=mod)
                    l1, dec = analyze_with_lab_pack(spec, lp, basis=cur_basis)
                    uv = extract_unified_verdict(dec)
                    out.append(
                        {
                            "filename": name,
                            "name": uv["canonical_name"],
                            "display_name_vi": uv["display_name_vi"],
                            "display_name_en": uv["display_name_en"],
                            "unified_verdict": uv,
                            "level1": asdict(l1),
                            "decision": asdict(dec),
                            "plot": _build_plot_payload(spec, dec.components, cur_basis),
                        }
                    )
                self._send_json(200, out)
                return
            self._send_json(404, {"error": "Not found"})

        def do_POST(self) -> None:  # noqa: N802
            try:
                length = int(self.headers.get("Content-Length", "0"))
            except ValueError:
                self._send_json(400, {"error": "Invalid Content-Length header."})
                return
            if length < 0:
                self._send_json(400, {"error": "Negative Content-Length header."})
                return
            if length > MAX_REQUEST_BODY_BYTES:
                self._send_json(413, {"error": f"Request payload too large (max {MAX_REQUEST_BODY_BYTES} bytes)."})
                return
            if not self._check_request_security(is_post=True, content_length=length):
                return
            raw = self.rfile.read(length) if length > 0 else b""
            cur_basis = _current_basis()

            # ---------------- Stage 6 Versioned Agent REST API (/api/v1/*) ----------------
            if self.path == "/api/v1/analyze":
                try:
                    req = json.loads(raw.decode("utf-8"))
                    modality = str(req.get("modality", "auto"))
                    precision_profile = str(req.get("precision_profile", "strict_99"))
                    auto_strip_nc = bool(req.get("auto_strip_nc_filter", True))
                    lp = _active_pack(req.get("lab_pack_path"))
                    enable_pert = bool(req.get("enable_perturbation_audit", True))
                    fp_arg = req.get("file_path")
                    if fp_arg:
                        fp = _validate_path(str(fp_arg))
                        fname = fp.name
                        spec = load_opus_file(fp, modality=modality, auto_strip_nc_filter=auto_strip_nc)
                    elif req.get("content_b64"):
                        fp = None
                        fname, spec = _load_b64_spectrum(
                            req, modality=modality, auto_strip_nc_filter=auto_strip_nc
                        )
                    else:
                        raise ValueError("Provide either 'file_path' or ('filename' + 'content_b64').")
                    l1, dec = analyze_with_lab_pack(
                        spec,
                        lp,
                        basis=cur_basis,
                        enable_perturbation_audit=enable_pert,
                        precision_profile=precision_profile,
                    )
                    env = build_agent_envelope(
                        spec,
                        l1,
                        dec,
                        sample_name=fname,
                        file_path=fp,
                        lab_pack_name=lp.lab_name if lp is not None else None,
                        precision_profile=precision_profile,
                    )
                    uv = extract_unified_verdict(dec)
                    env["name"] = uv["canonical_name"]
                    env["display_name_vi"] = uv["display_name_vi"]
                    env["display_name_en"] = uv["display_name_en"]
                    env["next_step_vi"] = uv["next_step_vi"]
                    env["unified_verdict"] = uv
                    if isinstance(env.get("summary"), dict):
                        env["summary"]["decision_level"] = uv["decision_level"]
                    self._send_json(200, env)
                except PermissionError as exc:
                    self._send_json(403, {"schema_version": SCHEMA_VERSION, "error": f"{type(exc).__name__}: {exc}"})
                except Exception as exc:
                    self._send_json(400, {"schema_version": SCHEMA_VERSION, "error": f"{type(exc).__name__}: {exc}"})
                return

            if self.path == "/api/v1/batch":
                try:
                    req = json.loads(raw.decode("utf-8"))
                    folder_path = str(req.get("folder_path", "")).strip()
                    if not folder_path:
                        raise ValueError("Missing 'folder_path'.")
                    folder_validated = _validate_path(folder_path)
                    out_json = _validate_path(req["output_json"]) if req.get("output_json") else None
                    rep_8d = _validate_path(req["report_8d_dir"]) if req.get("report_8d_dir") else None
                    lp = _active_pack(req.get("lab_pack_path"))
                    res = batch_analyze_directory(
                        folder_validated,
                        output_json=out_json,
                        report_8d_dir=rep_8d,
                        lab_pack=lp,
                        basis=cur_basis,
                        modality=str(req.get("modality", "auto")),
                        recursive=bool(req.get("recursive", True)),
                        enable_perturbation_audit=bool(req.get("enable_perturbation_audit", True)),
                        precision_profile=str(req.get("precision_profile", "strict_99")),
                        auto_strip_nc_filter=bool(req.get("auto_strip_nc_filter", True)),
                    )
                    self._send_json(200, res)
                except PermissionError as exc:
                    self._send_json(403, {"schema_version": SCHEMA_VERSION, "error": f"{type(exc).__name__}: {exc}"})
                except Exception as exc:
                    self._send_json(400, {"schema_version": SCHEMA_VERSION, "error": f"{type(exc).__name__}: {exc}"})
                return

            if self.path == "/api/v1/audit":
                try:
                    req = json.loads(raw.decode("utf-8"))
                    folder_path = str(req.get("folder_path", "")).strip()
                    if not folder_path:
                        raise ValueError("Missing 'folder_path'.")
                    rep = audit_corpus_directory(
                        _validate_path(folder_path),
                        duplicate_cosine_threshold=float(np.clip(float(req.get("duplicate_cosine_threshold", 0.9995)), 0.5, 1.0)),
                        enable_perturbation_audit=bool(req.get("enable_perturbation_audit", True)),
                    )
                    self._send_json(
                        200,
                        {
                            "schema_version": SCHEMA_VERSION,
                            "engine_version": ENGINE_VERSION,
                            "audit": corpus_audit_to_dict(rep),
                        },
                    )
                except PermissionError as exc:
                    self._send_json(403, {"schema_version": SCHEMA_VERSION, "error": f"{type(exc).__name__}: {exc}"})
                except Exception as exc:
                    self._send_json(400, {"schema_version": SCHEMA_VERSION, "error": f"{type(exc).__name__}: {exc}"})
                return

            if self.path == "/api/v1/subtract":
                try:
                    req = json.loads(raw.decode("utf-8"))
                    mod_a = str(req.get("modality_a", req.get("modality", "auto")))
                    mod_b = str(req.get("modality_b", req.get("modality", "auto")))
                    lp = _active_pack(req.get("lab_pack_path"))
                    alpha_val = req.get("alpha", None)
                    alpha = float(np.clip(float(alpha_val), 0.0, 20.0)) if alpha_val is not None else None
                    if req.get("mixture_path") and req.get("reference_path"):
                        p_a = _validate_path(str(req["mixture_path"]))
                        p_b = _validate_path(str(req["reference_path"]))
                        name_a, spec_a = p_a.name, load_opus_file(p_a, modality=mod_a)
                        name_b, spec_b = p_b.name, load_opus_file(p_b, modality=mod_b)
                    elif req.get("sample") and req.get("reference"):
                        name_a, spec_a = _load_b64_spectrum(req["sample"], modality=mod_a)
                        name_b, spec_b = _load_b64_spectrum(req["reference"], modality=mod_b)
                    else:
                        raise ValueError("Provide ('mixture_path' + 'reference_path') or ('sample' + 'reference').")
                    res_spec, sub_rep = subtract_reference_spectrum(spec_a, spec_b, alpha=alpha)
                    res_l1, res_dec = analyze_with_lab_pack(res_spec, lp, basis=cur_basis)
                    env = build_agent_envelope(
                        res_spec,
                        res_l1,
                        res_dec,
                        sample_name=f"residual({name_a} - {name_b})",
                        lab_pack_name=lp.lab_name if lp is not None else None,
                    )
                    self._send_json(
                        200,
                        {
                            "schema_version": SCHEMA_VERSION,
                            "subtraction": {
                                "optimal_alpha": round(float(sub_rep.optimal_alpha), 4),
                                "optimal_shift_cm1": round(float(sub_rep.optimal_shift_cm1), 2),
                                "removed_variance_pct": round(float(sub_rep.removed_variance_pct), 2),
                                "over_subtraction_warning": bool(sub_rep.over_subtraction_warning),
                                "residual_snr": round(float(sub_rep.residual_snr), 2),
                                "summary_vi": sub_rep.summary_vi,
                                "manual_comparison_only": bool(sub_rep.manual_comparison_only),
                                "lot_qc_applicable": bool(sub_rep.lot_qc_applicable),
                                "scope_notice_vi": sub_rep.scope_notice_vi,
                                "scope_notice_en": sub_rep.scope_notice_en,
                                "top_residual_peaks_cm1": sub_rep.top_residual_peaks_cm1,
                            },
                            "residual_analysis": env,
                        },
                    )
                except PermissionError as exc:
                    self._send_json(403, {"schema_version": SCHEMA_VERSION, "error": f"{type(exc).__name__}: {exc}"})
                except Exception as exc:
                    self._send_json(400, {"schema_version": SCHEMA_VERSION, "error": f"{type(exc).__name__}: {exc}"})
                return

            if self.path == "/api/v1/kk_recover":
                try:
                    req = json.loads(raw.decode("utf-8"))
                    mod = str(req.get("modality", "auto"))
                    lp = _active_pack(req.get("lab_pack_path"))
                    phi_val = req.get("phase_deg", None)
                    manual_phi = float(np.clip(float(phi_val), -180.0, 180.0)) if phi_val is not None else None
                    if req.get("file_path"):
                        fp = _validate_path(str(req["file_path"]))
                        fname, spec = fp.name, load_opus_file(fp, modality=mod)
                    elif req.get("sample"):
                        fname, spec = _load_b64_spectrum(req["sample"], modality=mod)
                    else:
                        raise ValueError("Provide 'file_path' or 'sample'.")
                    rec_spec, kk_rep = recover_kramers_kronig_dispersion(spec, manual_phase_deg=manual_phi)
                    rec_l1, rec_dec = analyze_with_lab_pack(rec_spec, lp, basis=cur_basis)
                    env = build_agent_envelope(
                        rec_spec,
                        rec_l1,
                        rec_dec,
                        sample_name=f"kk_recovered({fname})",
                        lab_pack_name=lp.lab_name if lp is not None else None,
                    )
                    self._send_json(
                        200,
                        {
                            "schema_version": SCHEMA_VERSION,
                            "kk_recovery": {
                                "applied": bool(kk_rep.applied),
                                "optimal_phase_deg": round(float(kk_rep.optimal_phase_deg), 2),
                                "before_neg_energy_ratio": round(float(kk_rep.before_neg_energy_ratio), 4),
                                "after_neg_energy_ratio": round(float(kk_rep.after_neg_energy_ratio), 4),
                                "negative_dip_reduction_pct": round(float(kk_rep.negative_dip_reduction_pct), 2),
                                "peak_shift_restored_cm1": round(float(kk_rep.peak_shift_restored_cm1), 2),
                                "summary_vi": kk_rep.summary_vi,
                            },
                            "recovered_analysis": env,
                        },
                    )
                except PermissionError as exc:
                    self._send_json(403, {"schema_version": SCHEMA_VERSION, "error": f"{type(exc).__name__}: {exc}"})
                except Exception as exc:
                    self._send_json(400, {"schema_version": SCHEMA_VERSION, "error": f"{type(exc).__name__}: {exc}"})
                return

            if self.path == "/api/v1/custom_archetype":
                try:
                    req = json.loads(raw.decode("utf-8"))
                    species_id = str(req.get("species_id", "")).strip()
                    family_id = str(req.get("family_id", "")).strip()
                    if not species_id or not family_id:
                        raise ValueError("Both 'species_id' and 'family_id' are required.")
                    fp_list = req.get("file_paths") or []
                    b64_list = req.get("files") or []
                    if len(fp_list) + len(b64_list) > MAX_UPLOAD_FILES:
                        raise ValueError(f"Too many reference files (max {MAX_UPLOAD_FILES}).")
                    specs: list[Spectrum] = []
                    for fp_str in fp_list:
                        specs.append(load_opus_file(_validate_path(str(fp_str)), modality=str(req.get("modality", "auto"))))
                    for item in b64_list:
                        _, sp = _load_b64_spectrum(item, modality=str(req.get("modality", "auto")))
                        specs.append(sp)
                    if not specs:
                        raise ValueError("Provide at least one reference spectrum in 'file_paths' or 'files'.")
                    arch = build_archetype_from_spectra(
                        specs,
                        species_id=species_id,
                        family_id=family_id,
                        name_vi=str(req.get("name_vi", species_id)),
                        name_en=str(req.get("name_en", species_id)),
                        family_vi=str(req.get("family_vi", req.get("name_vi", family_id))),
                        family_en=str(req.get("family_en", req.get("name_en", family_id))),
                    )
                    with state_lock:
                        lp = _active_pack()
                        if lp is None:
                            lp = LocalLabPack(lab_name=str(req.get("lab_name", "Local QC Laboratory")))
                        lp.custom_archetypes = [a for a in lp.custom_archetypes if a.species_id != arch.species_id]
                        lp.custom_archetypes.append(arch)
                        state["lab_pack"] = lp
                        raw_save = req.get("save_to_pack") or (
                            str(state["lab_pack_path"]) if state["lab_pack_path"] else None
                        )
                        saved_path = str(_validate_path(raw_save)) if raw_save else None
                        if saved_path:
                            save_lab_pack(lp, saved_path)
                    self._send_json(
                        200,
                        {
                            "schema_version": SCHEMA_VERSION,
                            "ok": True,
                            "species_id": arch.species_id,
                            "family_id": arch.family_id,
                            "mandatory_bands": len(arch.mandatory_bands),
                            "supporting_bands": len(arch.supporting_bands),
                            "total_archetypes": len(merge_ontology_with_pack(lp)),
                            "saved_pack_path": saved_path,
                            "lab_pack": lab_pack_to_dict(lp),
                        },
                    )
                except PermissionError as exc:
                    self._send_json(403, {"schema_version": SCHEMA_VERSION, "error": f"{type(exc).__name__}: {exc}"})
                except Exception as exc:
                    self._send_json(400, {"schema_version": SCHEMA_VERSION, "error": f"{type(exc).__name__}: {exc}"})
                return

            if self.path == "/api/v1/optical_invert":
                try:
                    req = json.loads(raw.decode("utf-8"))
                    if req.get("file_path"):
                        fp = _validate_path(str(req["file_path"]))
                        fname = fp.name
                        sp = load_opus_file(fp, modality="auto")
                    else:
                        fname, sp = _load_b64_spectrum(req, modality="auto")
                    raw_y = (
                        sp.raw_absorbance
                        if (sp.raw_absorbance is not None and sp.raw_absorbance.shape == sp.wavenumbers.shape)
                        else sp.absorbance
                    )
                    theta_deg = float(np.clip(float(req.get("theta_deg", 45.0)), 1.0, 89.0))
                    n_inf = float(np.clip(float(req.get("n_inf", 1.50)), 1.0, 5.0))
                    opt = invert_atr_optical_constants(
                        sp.wavenumbers,
                        raw_y,
                        crystal=str(req.get("crystal", "diamond")),
                        theta_deg=theta_deg,
                        n_inf=n_inf,
                    )
                    stride = max(1, opt.wavenumber.size // 420)
                    self._send_json(
                        200,
                        {
                            "schema_version": SCHEMA_VERSION,
                            "engine_version": ENGINE_VERSION,
                            "sample_name": fname,
                            "optical_constants": opt.to_summary_dict(),
                            "plot": {
                                "wn": [round(float(v), 1) for v in opt.wavenumber[::stride]],
                                "abs_obs": [round(float(v), 5) for v in opt.abs_obs[::stride]],
                                "n": [round(float(v), 4) for v in opt.n[::stride]],
                                "k": [round(float(v), 5) for v in opt.k[::stride]],
                                "loss_fn": [round(float(v), 5) for v in opt.loss_fn[::stride]],
                                "abs_recon": [round(float(v), 5) for v in opt.abs_recon[::stride]],
                            },
                        },
                    )
                except PermissionError as exc:
                    self._send_json(403, {"schema_version": SCHEMA_VERSION, "error": f"{type(exc).__name__}: {exc}"})
                except Exception as exc:
                    self._send_json(400, {"schema_version": SCHEMA_VERSION, "error": f"{type(exc).__name__}: {exc}"})
                return

            if self.path == "/api/v1/tomography":
                try:
                    req = json.loads(raw.decode("utf-8")) if raw else {}
                    d_true = float(np.clip(float(req.get("true_thickness_um", 0.35)), 0.0, 50.0))
                    wn_m = np.linspace(400.0, 4000.0, 512)
                    na, ka = make_lorentz_optical_constants(wn_m, 1.41, [(1260.0, 18.0, 0.03), (1022.0, 46.0, 0.12), (798.0, 26.0, 0.08)])
                    nb, kb = make_lorentz_optical_constants(wn_m, 1.58, [(1774.0, 24.0, 0.06), (1505.0, 20.0, 0.04), (1226.0, 38.0, 0.11)])
                    og, _ = c_fresnel_2layer_forward(wn_m, na, ka, nb, kb, d_true, 4.00, 45.0)
                    od, _ = c_fresnel_2layer_forward(wn_m, na, ka, nb, kb, d_true, 2.417, 45.0)
                    tomo = run_virtual_microtome_dual_crystal(wn_m, og, od, (na, ka), (nb, kb), "Silicone (PDMS)", "Polycarbonate (PC)")
                    self._send_json(
                        200,
                        {
                            "schema_version": SCHEMA_VERSION,
                            "engine_version": ENGINE_VERSION,
                            "true_thickness_um": d_true,
                            "tomography": tomo.to_dict(),
                        },
                    )
                except Exception as exc:
                    self._send_json(400, {"schema_version": SCHEMA_VERSION, "error": f"{type(exc).__name__}: {exc}"})
                return

            if self.path == "/api/v1/denovo_physics":
                try:
                    req = json.loads(raw.decode("utf-8"))
                    if req.get("file_path"):
                        fp = _validate_path(str(req["file_path"]))
                        fname = fp.name
                        sp = load_opus_file(fp, modality=str(req.get("modality", "auto")))
                    else:
                        fname, sp = _load_b64_spectrum(req, modality=str(req.get("modality", "auto")))
                    top_k = int(np.clip(int(req.get("top_k", 4)), 1, 20))
                    dn = infer_denovo_structure(sp.wavenumbers, sp.absorbance, top_k=top_k)
                    self._send_json(
                        200,
                        {
                            "schema_version": SCHEMA_VERSION,
                            "engine_version": ENGINE_VERSION,
                            "sample_name": fname,
                            "denovo_physics": dn.to_dict(),
                        },
                    )
                except PermissionError as exc:
                    self._send_json(403, {"schema_version": SCHEMA_VERSION, "error": f"{type(exc).__name__}: {exc}"})
                except Exception as exc:
                    self._send_json(400, {"schema_version": SCHEMA_VERSION, "error": f"{type(exc).__name__}: {exc}"})
                return

            if self.path == "/api/v1/hyperspectral_demo":
                try:
                    req = json.loads(raw.decode("utf-8")) if raw else {}
                    side = int(np.clip(int(req.get("side", 64)), 16, 128))
                    cube, wn_f, bas_f, sp_f = generate_synthetic_fpa_cube(side=side, n_wn=512)
                    fpa = analyze_hyperspectral_fpa(cube, wn_f, bas_f, sp_f)
                    self._send_json(
                        200,
                        {
                            "schema_version": SCHEMA_VERSION,
                            "engine_version": ENGINE_VERSION,
                            "fpa_summary": fpa.to_summary_dict(),
                            "dominant_grid": fpa.dominant_id.tolist(),
                            "r2_grid": np.round(fpa.r2_map, 3).tolist(),
                            "fraction_grid": np.round(fpa.dominant_fraction, 3).tolist(),
                            "anomaly_grid": np.round(fpa.anomaly_map, 3).tolist(),
                        },
                    )
                except Exception as exc:
                    self._send_json(400, {"schema_version": SCHEMA_VERSION, "error": f"{type(exc).__name__}: {exc}"})
                return

            if self.path == "/api/v1/field_optics":
                try:
                    from spectra_axiom.optical_field import auto_condition_field_optics

                    req = json.loads(raw.decode("utf-8"))
                    if req.get("file_path"):
                        fp = _validate_path(str(req["file_path"]))
                        fname = fp.name
                        sp = load_opus_file(fp, modality=str(req.get("modality", "auto")))
                    else:
                        fname, sp = _load_b64_spectrum(req, modality=str(req.get("modality", "auto")))
                    n_film = float(np.clip(float(req.get("n_film", 1.50)), 1.0, 4.0))
                    _, f_rep = auto_condition_field_optics(sp, n_film=n_film)
                    self._send_json(
                        200,
                        {
                            "schema_version": SCHEMA_VERSION,
                            "engine_version": ENGINE_VERSION,
                            "sample_name": fname,
                            "field_optics": f_rep.to_dict(),
                        },
                    )
                except PermissionError as exc:
                    self._send_json(403, {"schema_version": SCHEMA_VERSION, "error": f"{type(exc).__name__}: {exc}"})
                except Exception as exc:
                    self._send_json(400, {"schema_version": SCHEMA_VERSION, "error": f"{type(exc).__name__}: {exc}"})
                return

            if self.path == "/api/v1/process_gauges":
                try:
                    from spectra_axiom.quant_assay import compute_industrial_process_gauges

                    req = json.loads(raw.decode("utf-8"))
                    if req.get("file_path"):
                        fp = _validate_path(str(req["file_path"]))
                        fname = fp.name
                        sp = load_opus_file(fp, modality=str(req.get("modality", "auto")))
                    else:
                        fname, sp = _load_b64_spectrum(req, modality=str(req.get("modality", "auto")))
                    mat_fam = str(req.get("material_family", "")).strip()
                    if not mat_fam:
                        _, dec_tmp = analyze_with_lab_pack(
                            sp, _active_pack(req.get("lab_pack_path")), basis=cur_basis, enable_perturbation_audit=False
                        )
                        mat_fam = dec_tmp.level3_material or ""
                    pg = compute_industrial_process_gauges(sp, material_family=mat_fam)
                    self._send_json(
                        200,
                        {
                            "schema_version": SCHEMA_VERSION,
                            "engine_version": ENGINE_VERSION,
                            "sample_name": fname,
                            "material_family": mat_fam,
                            "process_gauges": pg.to_dict(),
                        },
                    )
                except PermissionError as exc:
                    self._send_json(403, {"schema_version": SCHEMA_VERSION, "error": f"{type(exc).__name__}: {exc}"})
                except Exception as exc:
                    self._send_json(400, {"schema_version": SCHEMA_VERSION, "error": f"{type(exc).__name__}: {exc}"})
                return

            if self.path == "/api/v1/golden_lot":
                try:
                    from spectra_axiom.lab_tools import evaluate_folder_golden_lot

                    req = json.loads(raw.decode("utf-8"))
                    ref_dir = _validate_path(str(req.get("reference_dir", "")).strip())
                    test_fps = [_validate_path(str(p)) for p in (req.get("test_file_paths") or [])]
                    test_specs = []
                    if req.get("test_sample"):
                        t_name, t_sp = _load_b64_spectrum(req["test_sample"], modality=str(req.get("modality", "auto")))
                        test_specs.append((t_name, t_sp))
                    for ts_obj in (req.get("test_samples") or []):
                        t_name, t_sp = _load_b64_spectrum(ts_obj, modality=str(req.get("modality", "auto")))
                        test_specs.append((t_name, t_sp))
                    min_ref_req = req.get("min_reference_spectra", None)
                    gl = evaluate_folder_golden_lot(
                        ref_dir,
                        material_name=str(req.get("material_name", ref_dir.name)),
                        test_files=test_fps if test_fps else None,
                        test_spectra=test_specs if test_specs else None,
                        lang=normalize_lang(req.get("lang", "vi")),
                        use_irls_emsc=bool(req.get("use_irls_emsc", False)),
                        min_reference_spectra=int(min_ref_req) if min_ref_req is not None else None,
                    )
                    self._send_json(
                        200,
                        {
                            "schema_version": SCHEMA_VERSION,
                            "engine_version": ENGINE_VERSION,
                            "validation_status": gl["validation_status"],
                            "validation_warning_vi": gl["validation_warning_vi"],
                            "validation_warning_en": gl["validation_warning_en"],
                            "min_reference_spectra": gl["min_reference_spectra"],
                            "additional_spectra_needed": gl["additional_spectra_needed"],
                            "has_sufficient_references": gl["has_sufficient_references"],
                            "golden_lot": gl,
                        },
                    )
                except PermissionError as exc:
                    self._send_json(403, {"schema_version": SCHEMA_VERSION, "error": f"{type(exc).__name__}: {exc}"})
                except Exception as exc:
                    self._send_json(400, {"schema_version": SCHEMA_VERSION, "error": f"{type(exc).__name__}: {exc}"})
                return

            if self.path == "/api/v1/plant_provenance":
                try:
                    from spectra_axiom.plant_provenance import evaluate_plant_provenance

                    req = json.loads(raw.decode("utf-8"))
                    species = str(req.get("verified_species_or_family", "")).strip()
                    if not species:
                        raise ValueError("Missing 'verified_species_or_family'.")
                    lp = _active_pack(req.get("lab_pack_path"))
                    tax = lp.plant_provenance if (lp is not None and lp.plant_provenance is not None) else None
                    opt_flags = req.get("optical_flags") or ()
                    prov = evaluate_plant_provenance(
                        verified_species_or_family=species,
                        optical_flags=opt_flags,
                        taxonomy=tax if not isinstance(tax, dict) else None,
                        lang=normalize_lang(req.get("lang", "vi")),
                    )
                    self._send_json(
                        200,
                        {
                            "schema_version": SCHEMA_VERSION,
                            "engine_version": ENGINE_VERSION,
                            "plant_provenance": prov.to_dict(),
                        },
                    )
                except PermissionError as exc:
                    self._send_json(403, {"schema_version": SCHEMA_VERSION, "error": f"{type(exc).__name__}: {exc}"})
                except Exception as exc:
                    self._send_json(400, {"schema_version": SCHEMA_VERSION, "error": f"{type(exc).__name__}: {exc}"})
                return

            if self.path == "/api/v1/blind_mcr_als":
                try:
                    from spectra_axiom.lab_tools import unmix_multispot_blind_mcr_als

                    req = json.loads(raw.decode("utf-8"))
                    fp_list = req.get("file_paths") or []
                    b64_list = req.get("files") or []
                    if len(fp_list) + len(b64_list) < 2:
                        raise ValueError("Provide at least 2 spot spectra in 'file_paths' or 'files'.")
                    if len(fp_list) + len(b64_list) > MAX_MCR_FILES:
                        raise ValueError(f"MCR-ALS supports at most {MAX_MCR_FILES} spot files.")
                    spots_v4: list[Spectrum] = []
                    for fp_str in fp_list:
                        spots_v4.append(load_opus_file(_validate_path(str(fp_str)), modality=str(req.get("modality", "auto"))))
                    for item in b64_list:
                        _, sp_i = _load_b64_spectrum(item, modality=str(req.get("modality", "auto")))
                        spots_v4.append(sp_i)
                    n_comp = int(np.clip(int(req.get("n_components", 2)), 2, 4))
                    _, mcr_rep_v4 = unmix_multispot_blind_mcr_als(spots_v4, n_components=n_comp)
                    self._send_json(
                        200,
                        {
                            "schema_version": SCHEMA_VERSION,
                            "engine_version": ENGINE_VERSION,
                            "solver": "v4.0_simplisma_nnls",
                            "n_spots": len(spots_v4),
                            "mcr_als": mcr_rep_v4.to_dict(),
                        },
                    )
                except PermissionError as exc:
                    self._send_json(403, {"schema_version": SCHEMA_VERSION, "error": f"{type(exc).__name__}: {exc}"})
                except Exception as exc:
                    self._send_json(400, {"schema_version": SCHEMA_VERSION, "error": f"{type(exc).__name__}: {exc}"})
                return

            if self.path == "/api/v1/train_60s":
                try:
                    from spectra_axiom.local_adaptation import train_custom_material_60s

                    req = json.loads(raw.decode("utf-8"))
                    mat_name = str(req.get("material_name", "")).strip()
                    if not mat_name:
                        raise ValueError("Missing 'material_name'.")
                    fp_list = req.get("file_paths") or []
                    b64_list = req.get("files") or []
                    if len(fp_list) + len(b64_list) < 2:
                        raise ValueError("Provide at least 2 reference spectra in 'file_paths' or 'files'.")
                    if len(fp_list) + len(b64_list) > MAX_UPLOAD_FILES:
                        raise ValueError(f"Too many reference files (max {MAX_UPLOAD_FILES}).")
                    specs_tr: list[Spectrum] = []
                    for fp_str in fp_list:
                        specs_tr.append(load_opus_file(_validate_path(str(fp_str)), modality=str(req.get("modality", "auto"))))
                    for item in b64_list:
                        _, sp_i = _load_b64_spectrum(item, modality=str(req.get("modality", "auto")))
                        specs_tr.append(sp_i)
                    save_to = _validate_path(str(req["save_to_pack"])) if req.get("save_to_pack") else None
                    trained_pack = _active_pack() or LocalLabPack(
                        lab_name=str(req.get("lab_name", "Local QC Laboratory"))
                    )
                    mat_slug = mat_name.lower().replace(" ", "_")
                    fam_id = str(req.get("family_id", f"custom_{mat_slug}")).strip() or f"custom_{mat_slug}"
                    tr_rep = train_custom_material_60s(
                        specs_tr,
                        species_id=f"custom_{mat_slug}",
                        family_id=fam_id,
                        name_en=mat_name,
                        name_vi=str(req.get("material_name_vi", mat_name)),
                        lab_pack=trained_pack,
                        auto_register=True,
                    )
                    if save_to is not None:
                        save_lab_pack(trained_pack, save_to)
                    with state_lock:
                        state["lab_pack"] = trained_pack
                    self._send_json(
                        200,
                        {
                            "schema_version": SCHEMA_VERSION,
                            "engine_version": ENGINE_VERSION,
                            "ok": True,
                            "trained_species_id": tr_rep.archetype.species_id,
                            "highest_collision_risk": tr_rep.highest_risk,
                            "training_report": tr_rep.to_dict(),
                            "saved_pack_path": str(save_to) if save_to else None,
                            "lab_pack": lab_pack_to_dict(trained_pack),
                        },
                    )
                except PermissionError as exc:
                    self._send_json(403, {"schema_version": SCHEMA_VERSION, "error": f"{type(exc).__name__}: {exc}"})
                except Exception as exc:
                    self._send_json(400, {"schema_version": SCHEMA_VERSION, "error": f"{type(exc).__name__}: {exc}"})
                return


            # ---------------- Interactive Workbench Routes (/api/*) ----------------
            if self.path == "/api/list_dir":
                try:
                    req = json.loads(raw.decode("utf-8")) if raw else {}
                    req_path = str(req.get("path", "")).strip()
                    if req_path:
                        target = _validate_path(req_path).resolve()
                    elif allowed_root_resolved is not None:
                        target = allowed_root_resolved
                    else:
                        target = Path.cwd().resolve()
                    if not target.exists() or not target.is_dir():
                        raise ValueError("Directory does not exist.")
                    parent_p = target.parent if target.parent != target else None
                    if parent_p is not None and allowed_root_resolved is not None:
                        if not parent_p.is_relative_to(allowed_root_resolved):
                            parent_p = None
                    dirs = []
                    with os.scandir(target) as it:
                        for entry in sorted(it, key=lambda e: e.name.lower()):
                            if entry.name.startswith("."):
                                continue
                            try:
                                if entry.is_dir(follow_symlinks=False):
                                    ep = Path(entry.path)
                                    dirs.append(
                                        {
                                            "name": entry.name,
                                            "path": str(ep),
                                            "spectra_count": _count_spectra_shallow(ep),
                                        }
                                    )
                            except OSError:
                                continue
                            if len(dirs) >= 120:
                                break
                    self._send_json(
                        200,
                        {
                            "current": str(target),
                            "parent": str(parent_p) if parent_p is not None else None,
                            "roots": _quick_filesystem_roots(allowed_root_resolved),
                            "spectra_here": _count_spectra_shallow(target),
                            "directories": dirs,
                        },
                    )
                except PermissionError as exc:
                    self._send_json(403, {"error": str(exc)})
                except Exception as exc:
                    self._send_json(400, {"error": str(exc)})
                return

            if self.path == "/api/reset_basis":
                new_b = build_default_physics_basis()
                with state_lock:
                    state["basis"] = new_b
                self._send_json(200, {"ok": True, "count": len(new_b)})
                return

            if self.path == "/api/load_basis":
                try:
                    with tempfile.NamedTemporaryFile(suffix=".json", delete=False) as tf:
                        tf.write(raw)
                        tmp_path = Path(tf.name)
                    try:
                        atoms = load_basis_json(tmp_path)
                    finally:
                        tmp_path.unlink(missing_ok=True)
                    with state_lock:
                        state["basis"] = atoms
                    self._send_json(200, {"ok": True, "count": len(atoms)})
                except Exception as exc:
                    self._send_json(400, {"error": str(exc)})
                return

            if self.path == "/api/build_basis":
                try:
                    req = json.loads(raw.decode("utf-8"))
                    file_items = req.get("files", [])
                    if len(file_items) > MAX_UPLOAD_FILES:
                        raise ValueError(f"Too many basis files (max {MAX_UPLOAD_FILES}).")
                    grid = _standard_grid()
                    atoms: list[ArchetypeAtom] = []
                    audits: list[dict] = []
                    for item in file_items:
                        fname, spec = _load_b64_spectrum(item, modality="auto")
                        slot_id, fam, mat = _infer_slot_from_filename(fname)
                        fr = evaluate_measurement_forensics(spec)
                        l1 = evaluate_level1_rules(spec)
                        ax = evaluate_spectroscopic_axioms(spec, l1)
                        audit = audit_basis_candidate(fname, slot_id, spec, l1, ax, fr)
                        audits.append(asdict(audit))

                        prof = np.interp(grid, spec.wavenumbers, np.maximum(spec.corrected, 0.0), left=0.0, right=0.0)
                        atoms.append(
                            ArchetypeAtom(
                                atom_id=f"qc_{Path(fname).stem}",
                                slot_id=slot_id,
                                family_label=fam,
                                material_label=mat,
                                wavenumbers=grid,
                                profile=prof,
                            )
                        )
                    if not atoms:
                        raise ValueError("No valid reference spectra provided.")
                    with state_lock:
                        state["basis"] = atoms
                    payload = {
                        "version": ENGINE_VERSION,
                        "grid_min": UNMIX_GRID_MIN,
                        "grid_max": UNMIX_GRID_MAX,
                        "grid_step": UNMIX_GRID_STEP,
                        "atoms": [
                            {
                                "atom_id": a.atom_id,
                                "slot_id": a.slot_id,
                                "family_label": a.family_label,
                                "material_label": a.material_label,
                                "profile": [round(float(v), 5) for v in a.profile],
                            }
                            for a in atoms
                        ],
                    }
                    self._send_json(
                        200,
                        {"ok": True, "count": len(atoms), "basis_json": payload, "purity_audit": audits},
                    )
                except Exception as exc:
                    self._send_json(400, {"error": str(exc)})
                return

            if self.path == "/api/analyze":
                try:
                    req = json.loads(raw.decode("utf-8"))
                    modality = str(req.get("modality", "auto"))
                    precision_profile = str(req.get("precision_profile", "strict_99"))
                    bom_str = str(req.get("bom", "")).strip()
                    bom_slots = [s.strip() for s in bom_str.split(",") if s.strip()] if bom_str else None
                    tilt = bool(req.get("harrick_tilt", False))
                    micro_mode = bool(req.get("micro_mode", False))
                    auto_denoise = bool(req.get("auto_denoise", True))
                    suppress_wv = bool(req.get("suppress_water_vapor", True))
                    auto_strip_nc = bool(req.get("auto_strip_nc_filter", True))

                    fname, spec = _load_b64_spectrum(
                        req,
                        modality=modality,
                        auto_denoise=auto_denoise,
                        suppress_water_vapor=suppress_wv,
                        micro_mode=micro_mode,
                        auto_strip_nc_filter=auto_strip_nc,
                    )
                    l1, dec = analyze_with_lab_pack(
                        spec,
                        _active_pack(),
                        basis=cur_basis,
                        enable_harrick_tilt=tilt,
                        bom_expected_slots=bom_slots,
                        precision_profile=precision_profile,
                    )
                    uv = extract_unified_verdict(dec)
                    self._send_json(
                        200,
                        {
                            "filename": fname,
                            "source_sha256": spec.metadata.get("source_sha256", ""),
                            "name": uv["canonical_name"],
                            "display_name_vi": uv["display_name_vi"],
                            "display_name_en": uv["display_name_en"],
                            "next_step_vi": uv["next_step_vi"],
                            "unified_verdict": uv,
                            "level1": asdict(l1),
                            "decision": asdict(dec),
                            "plot": _build_plot_payload(spec, dec.components, cur_basis),
                        },
                    )
                except Exception as exc:
                    self._send_json(400, {"error": str(exc)})
                return

            if self.path == "/api/subtract":
                try:
                    req = json.loads(raw.decode("utf-8"))
                    mod_a = str(req.get("modality_a", "auto"))
                    mod_b = str(req.get("modality_b", "auto"))
                    alpha_val = req.get("alpha", None)
                    alpha = float(alpha_val) if alpha_val is not None else None
                    harrick = bool(req.get("cross_crystal_harrick", True))

                    name_a, spec_a = _load_b64_spectrum(req["sample"], modality=mod_a)
                    name_b, spec_b = _load_b64_spectrum(req["reference"], modality=mod_b)
                    res_spec, sub_rep = subtract_reference_spectrum(
                        spec_a, spec_b, alpha=alpha, cross_crystal_harrick=harrick
                    )
                    res_l1, res_dec = analyze_with_lab_pack(res_spec, _active_pack(), basis=cur_basis)
                    self._send_json(
                        200,
                        {
                            "source_sha256": spec_a.metadata.get("source_sha256", ""),
                            "manual_comparison_only": True,
                            "lot_qc_applicable": False,
                            "subtraction": asdict(sub_rep),
                            "residual_analysis": {
                                "filename": f"RESIDUAL({name_a} - {sub_rep.optimal_alpha:.2f}*{name_b})",
                                "source_sha256": spec_a.metadata.get("source_sha256", ""),
                                "level1": asdict(res_l1),
                                "decision": asdict(res_dec),
                                "plot": _build_plot_payload(res_spec, res_dec.components, cur_basis),
                            },
                        },
                    )
                except Exception as exc:
                    self._send_json(400, {"error": str(exc)})
                return

            if self.path == "/api/compare":
                try:
                    req = json.loads(raw.decode("utf-8"))
                    mod_a = str(req.get("modality_a", "auto"))
                    mod_b = str(req.get("modality_b", "auto"))
                    name_a, spec_a = _load_b64_spectrum(req["sample_a"], modality=mod_a)
                    name_b, spec_b = _load_b64_spectrum(req["sample_b"], modality=mod_b)
                    comp = compare_spectra(spec_a, spec_b, label_a=name_a, label_b=name_b)
                    out = asdict(comp)
                    out["source_sha256"] = spec_a.metadata.get("source_sha256", "")
                    self._send_json(200, out)
                except Exception as exc:
                    self._send_json(400, {"error": str(exc)})
                return

            if self.path == "/api/search_folder":
                try:
                    req = json.loads(raw.decode("utf-8"))
                    folder_path = str(req.get("folder_path", "")).strip()
                    if not folder_path:
                        raise ValueError("Missing folder_path.")
                    top_k = int(np.clip(int(req.get("top_k", 8)), 1, 100))
                    _, q_spec = _load_b64_spectrum(req["query"], modality="auto")
                    hits = search_local_folder(q_spec, _validate_path(folder_path), top_k=top_k)
                    self._send_json(200, {"ok": True, "hits": [asdict(h) for h in hits]})
                except PermissionError as exc:
                    self._send_json(403, {"error": str(exc)})
                except Exception as exc:
                    self._send_json(400, {"error": str(exc)})
                return

            if self.path == "/api/audit_folder":
                try:
                    req = json.loads(raw.decode("utf-8"))
                    folder_path = str(req.get("folder_path", "")).strip()
                    if not folder_path:
                        raise ValueError("Missing folder_path.")
                    rep = audit_corpus_directory(_validate_path(folder_path))
                    self._send_json(200, corpus_audit_to_dict(rep))
                except PermissionError as exc:
                    self._send_json(403, {"error": str(exc)})
                except Exception as exc:
                    self._send_json(400, {"error": str(exc)})
                return

            if self.path == "/api/kk_recover":
                try:
                    req = json.loads(raw.decode("utf-8"))
                    phi_val = req.get("phase_deg", None)
                    manual_phi = float(np.clip(float(phi_val), -180.0, 180.0)) if phi_val is not None else None
                    fname, spec = _load_b64_spectrum(req["sample"], modality=str(req.get("modality", "auto")))
                    rec_spec, kk_rep = recover_kramers_kronig_dispersion(spec, manual_phase_deg=manual_phi)
                    rec_l1, rec_dec = analyze_with_lab_pack(rec_spec, _active_pack(), basis=cur_basis)
                    self._send_json(
                        200,
                        {
                            "source_sha256": spec.metadata.get("source_sha256", ""),
                            "kk": asdict(kk_rep),
                            "recovered_analysis": {
                                "filename": f"KK({fname}, phi={kk_rep.optimal_phase_deg:+.1f}deg)" if kk_rep.applied else fname,
                                "source_sha256": spec.metadata.get("source_sha256", ""),
                                "level1": asdict(rec_l1),
                                "decision": asdict(rec_dec),
                                "plot": _build_plot_payload(rec_spec, rec_dec.components, cur_basis),
                            },
                        },
                    )
                except Exception as exc:
                    self._send_json(400, {"error": str(exc)})
                return

            if self.path == "/api/mcr_als":
                try:
                    req = json.loads(raw.decode("utf-8"))
                    file_items = req.get("files") or []
                    if len(file_items) < 2:
                        raise ValueError("MCR-ALS requires at least 2 spatial spot spectra.")
                    if len(file_items) > MAX_MCR_FILES:
                        raise ValueError(f"MCR-ALS supports at most {MAX_MCR_FILES} spot files.")
                    n_comp_val = req.get("n_components", None)
                    n_comp = int(np.clip(int(n_comp_val), 1, 6)) if n_comp_val is not None else None
                    spots: list[Spectrum] = []
                    labels: list[str] = []
                    first_sha = ""
                    for idx, item in enumerate(file_items):
                        fn, sp = _load_b64_spectrum(item, modality="auto")
                        if idx == 0:
                            first_sha = sp.metadata.get("source_sha256", "")
                        spots.append(sp)
                        labels.append(fn)
                    _, mcr_rep = blind_mcr_als_unmix(
                        spots, labels=labels, n_components=n_comp, basis=cur_basis
                    )
                    out = asdict(mcr_rep)
                    out["source_sha256"] = first_sha
                    self._send_json(200, out)
                except Exception as exc:
                    self._send_json(400, {"error": str(exc)})
                return

            if self.path == "/api/report_8d":
                try:
                    req = json.loads(raw.decode("utf-8"))
                    mode = str(req.get("mode", "single"))
                    payload = req.get("payload") or {}
                    md = req.get("meta") or {}
                    rep_lang = normalize_lang(req.get("lang") or md.get("lang") or "vi")
                    meta = Report8DMetadata(
                        case_id=str(md.get("case_id", "8D-FTIR-AUTO")),
                        part_name=str(md.get("part_name", "")),
                        lot_number=str(md.get("lot_number", "")),
                        customer=str(md.get("customer", "")),
                        analyst=str(md.get("analyst", "QC Failure-Analysis Lab")),
                        source_filename=str(md.get("source_filename", "")),
                        source_sha256=str(md.get("source_sha256", "")),
                        notes=str(md.get("notes", "")),
                        lang=rep_lang,
                    )
                    html_bytes = generate_8d_report_html(mode=mode, payload=payload, meta=meta, lang=rep_lang).encode("utf-8")
                    self.send_response(200)
                    self.send_header("Content-Type", "text/html; charset=utf-8")
                    self.send_header("Content-Length", str(len(html_bytes)))
                    self._send_security_headers(is_html=False)
                    self.end_headers()
                    self.wfile.write(html_bytes)
                except Exception as exc:
                    self._send_json(400, {"error": str(exc)})
                return

            self._send_json(404, {"error": "Not found"})

    return ThreadingHTTPServer((host, port), Handler)


def _open_app_window(url: str) -> None:
    """Open local loopback URL cleanly on Windows and Linux (desktop app window or SSH-safe headless)."""
    if not (url.startswith("http://127.0.0.1:") or url.startswith("http://localhost:")):
        raise ValueError("Refusing to launch browser for non-local URL.")
    if os.environ.get("SPECTRA_AXIOM_NO_BROWSER", "").strip().lower() in ("1", "true", "yes"):
        return
    browser_mode = os.environ.get("SPECTRA_AXIOM_BROWSER_MODE", "auto").strip().lower()

    if sys.platform.startswith("win") and browser_mode != "tab":
        win_candidates = [
            shutil.which("msedge"),
            r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
            r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
            shutil.which("chrome"),
            r"C:\Program Files\Google\Chrome\Application\chrome.exe",
        ]
        for exe in win_candidates:
            if exe and os.path.exists(exe):
                try:
                    subprocess.Popen([exe, f"--app={url}"], close_fds=True)
                    return
                except OSError:
                    break
    elif sys.platform.startswith("linux"):
        # Skip auto-launching GUI browser in headless Linux/SSH sessions cleanly
        if not (os.environ.get("DISPLAY") or os.environ.get("WAYLAND_DISPLAY")):
            return
        if browser_mode != "tab":
            linux_candidates = (
                "chromium",
                "chromium-browser",
                "google-chrome",
                "google-chrome-stable",
                "brave-browser",
                "microsoft-edge",
            )
            for name in linux_candidates:
                exe = shutil.which(name)
                if exe:
                    try:
                        subprocess.Popen(
                            [exe, f"--app={url}"],
                            stdout=subprocess.DEVNULL,
                            stderr=subprocess.DEVNULL,
                            close_fds=True,
                        )
                        return
                    except OSError:
                        continue
    try:
        webbrowser.open(url)
    except Exception:
        pass


# Backward-compatible alias referenced by security tests and downstream tooling
_open_windows_app_window = _open_app_window


def launch_gui(
    basis_path: str | Path | None = None,
    port: int = 0,
    lab_pack_path: str | Path | None = None,
    lang: str = "vi",
) -> None:
    """Start the offline cross-platform Industrial FTIR Workbench (Win/Linux) and serve until closed."""
    basis = load_basis_json(basis_path) if basis_path else None
    server = create_server(port=port, initial_basis=basis, lab_pack_path=lab_pack_path)
    actual_port = server.server_address[1]
    eff_lang = normalize_lang(lang)
    url = f"http://127.0.0.1:{actual_port}/" + (f"?lang={eff_lang}" if eff_lang != "vi" else "")
    print(
        f"Spectra-Axiom v4.2.0 Industrial FTIR Workbench running offline at {url} "
        f"(REST API: http://127.0.0.1:{actual_port}/api/v1/health | Ctrl+C to stop)",
        flush=True,
    )
    threading.Timer(0.35, lambda: _open_app_window(url)).start()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


def serve_api_only(
    host: str = "127.0.0.1",
    port: int = 8765,
    basis_path: str | Path | None = None,
    lab_pack_path: str | Path | None = None,
) -> None:
    """Run headless local REST API + Workbench UI server (/api/v1/*) without launching a browser window."""
    basis = load_basis_json(basis_path) if basis_path else None
    server = create_server(host=host, port=port, initial_basis=basis, lab_pack_path=lab_pack_path)
    actual_port = server.server_address[1]
    ready_payload = json.dumps(
        {"url": f"http://{host}:{actual_port}/", "port": actual_port, "schema": SCHEMA_VERSION}
    )
    print(f"SPECTRA_AXIOM_READY {ready_payload}", flush=True)
    print(
        f"Spectra-Axiom v4.2.0 Headless Workbench & REST API listening on http://{host}:{actual_port}/api/v1/health "
        f"(schema={SCHEMA_VERSION} | Ctrl+C to stop)",
        flush=True,
    )
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
