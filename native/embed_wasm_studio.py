#!/usr/bin/env python3
"""Embed compiled bare-metal spectra-axiom-core.wasm into web/spectra-axiom-studio.html.

Produces a single 100% self-contained, air-gapped offline HTML file
(`spectra-axiom-studio-offline.html`) that runs compiled C11 WebAssembly physics
directly inside any modern browser with zero Python, zero server, and zero internet.
"""

from __future__ import annotations

import base64
import sys
from pathlib import Path


def main(argv: list[str]) -> int:
    if len(argv) != 4:
        print("Usage: embed_wasm_studio.py <template.html> <core.wasm> <output.html>", file=sys.stderr)
        return 2
    tpl_path, wasm_path, out_path = Path(argv[1]), Path(argv[2]), Path(argv[3])
    html = tpl_path.read_text(encoding="utf-8")
    wasm_bytes = wasm_path.read_bytes()
    b64 = base64.b64encode(wasm_bytes).decode("ascii")
    placeholder = "__SPECTRA_AXIOM_WASM_B64__"
    if placeholder not in html:
        print(f"Placeholder {placeholder} not found in {tpl_path}", file=sys.stderr)
        return 1
    out_html = html.replace(placeholder, b64, 1)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(out_html, encoding="utf-8")
    print(f"Embedded {len(wasm_bytes):,} bytes WASM into {out_path} ({len(out_html):,} chars)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
