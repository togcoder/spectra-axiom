# Spectra-Axiom Desktop (Tauri v2 — Windows 11 & Linux)

Cross-platform native desktop shell wrapping the 100% air-gapped **Spectra-Axiom Industrial FTIR Workbench** with native OS windowing and native file/folder pickers (Windows Explorer / Linux GTK & XDG Portal).

## Prerequisites

- **Windows 11:** Rust (`rustup`), WebView2 (preinstalled on Windows 11), Python 3.10+ (or bundled `spectra-axiom-backend.exe`).
- **Linux (Ubuntu/Debian/Fedora/Arch):**
  - Rust (`rustup`)
  - WebKitGTK 4.1 + GTK3 dev packages (e.g. Ubuntu 24.04+: `sudo apt install libwebkit2gtk-4.1-dev libgtk-3-dev libayatana-appindicator3-dev librsvg2-dev patchelf`)
  - Python 3.10+ with `spectra-axiom` installed (`pip install -e ".[opus]"`), or bundled `spectra-axiom-backend`.

## Quick Run (Linux or Windows)

```bash
# 1. Install Tauri CLI (once)
cargo install tauri-cli --version "^2"

# 2. Launch native desktop app (auto-spawns local loopback engine on 127.0.0.1:0)
cd desktop
cargo tauri dev

# 3. Build native installer / bundle:
#    - Linux:   AppImage & .deb in desktop/src-tauri/target/release/bundle/
#    - Windows: .msi & NSIS .exe in desktop/src-tauri/target/release/bundle/
cargo tauri build
```

## Backend Auto-Discovery Order
1. `SPECTRA_AXIOM_BACKEND_BIN` environment variable (explicit sidecar binary path)
2. Bundled sidecar next to the Tauri executable (`spectra-axiom-backend[.exe]`)
3. Local repository `.venv` Python (`-m spectra_axiom.cli --serve-api --port 0`)
4. System `python3` / `python` with `PYTHONPATH` pointed at `../src`

## Zero-Rust Quick Launcher (Browser App-Window Mode)
If you do not have Rust/WebKitGTK installed on a Linux workstation:
```bash
./desktop/launch-linux.sh
```
This opens Spectra-Axiom in a clean frameless app window (`chromium --app=...` / `google-chrome --app=...`) or prints the `127.0.0.1` URL cleanly on headless SSH servers.
