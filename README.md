# Spectra-Axiom

Offline FTIR material identification for factory QC and laboratory triage: one unified verdict across CLI, JSON, local GUI, and 8D HTML reports, with plain Vietnamese output, three spectroscopic evidence bands, closest rival separation, and explicit abstention when evidence is insufficient.

## Where Round 2 Really Ended
Scored by the owner's side with `--engine axiom` (see [`bench/ROUND3.md`](bench/ROUND3.md)):

| | Result | Gate |
|---|---|---|
| EXAM right when answered / answered | 97.6 % / 88.6 % | passed |
| EXAM out-of-scope named | 4/25 | 2 %, **failed** |
| Kit right when answered | 88.1 % | 92 %, **failed** |
| `unknown`: group hidden from the library, given another name | 45/171 = 26.3 % | 5 %, **failed** (v4.2.0: 1.8 %) |
| `unknown`: outside the catalogue, named | 17/92 = 18.5 % | 5 %, **failed** (v4.2.0: 10.9 %) |
| `report`: alarm in the headline over a named verdict | 42 of 72 | 0, **failed** |
| `--engine factory` DEV: answered / right / common | 46.5 / 94.2 / 39.9 % | STAGE 2, **failed** |

## Install & Quick Start

```bash
pip install -e .

# Default operator output (<= 12 lines, plain Vietnamese)
spectra-axiom sample.0

# Full multi-engine diagnostics & forensic tables
spectra-axiom sample.0 --details

# Machine-readable JSON, agent envelope, or A4 8D HTML report
spectra-axiom sample.0 --json
spectra-axiom sample.0 --agent-json
spectra-axiom sample.0 --report-8d report.html

# Local air-gapped browser UI (binds 127.0.0.1 only, zero telemetry)
spectra-axiom-gui
```

## Default Screen Output (`<= 12` Lines)
Every output surface (CLI text, `--json`, `--agent-json`, GUI `/api/*`, and 8D HTML) reads one canonical verdict resolved in `src/spectra_axiom/unmix.py`:

1. **Plain Vietnamese material name** with usual abbreviation (e.g., `Polypropylene (PP)`, `Nhựa Polycarbonate (PC)`) — or `chưa đủ căn cứ` when withheld. No raw internal IDs.
2. **Confidence** (`%` and qualitative band).
3. **Three evidence bands** (`cm⁻¹`) with vibrational assignments.
4. **Closest rival & separating band** (`cm⁻¹`) explaining what rules the runner-up out.
5. **Next measurement step** (reference check, cleaning/re-scan, or orthogonal SEM-EDS/XRF/DSC triage).

Pass `--details` for the full multi-stage diagnostic breakdown.

## Inputs, Offline Library & Architecture
- **Supported formats:** Bruker OPUS (`.0`–`.9`), JCAMP-DX (`.jdx`/`.dx`), two-column `CSV`/`TSV`/`TXT`/`DPT`.
- **Air-gapped operation:** Set `SPECTRA_AXIOM_OFFLINE=1` for strictly offline execution using the bundled commercial-safe reference library (`510` spectra; sources and licences documented in [`docs/LIBRARY.md`](docs/LIBRARY.md)) with zero SciPy hot-path overhead and zero outbound network calls.
- **Core modules:** `src/spectra_axiom/unmix.py` (unified verdict & pipeline), `src/spectra_axiom/v5_identify.py` (library & physics matcher), `src/spectra_axiom/nomenclature.py` (plain Vietnamese naming), `src/spectra_axiom/cli.py`, `src/spectra_axiom/gui_app.py`, `src/spectra_axiom/report_8d.py`.

## Verification & Benchmarks
- **Unit & contract tests:** `pytest -q`
- **Report contradiction check (DEV):** `python3 bench/arena.py report --seed 1 --jobs 2`
- **Identification check (DEV):** `python3 bench/arena.py identify --engine axiom --split dev --seed 1 --jobs 2`
- **Feature-switch ablation:** `SPECTRA_AXIOM_OFF=unified_verdict` reproduces pre-reconciliation behavior for direct ON/OFF auditing.
- **Project docs:** [`bench/ROUND3.md`](bench/ROUND3.md) · [`bench/README.md`](bench/README.md) · [`bench/LOG.md`](bench/LOG.md) · [`docs/LIBRARY.md`](docs/LIBRARY.md) · [`NORTH_STAR.md`](NORTH_STAR.md)
