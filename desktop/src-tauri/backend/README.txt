Spectra-Axiom v4.2.0 Desktop Sidecar Directory
CI places the compiled standalone backend executable here before running `cargo tauri build`:
  - Windows: spectra-axiom-backend.exe
  - Linux:   spectra-axiom-backend
If absent during local development, Tauri falls back to local Python (`python -m spectra_axiom.cli`).
