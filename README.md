<p align="center">
  <img src="docs/images/hero.png" alt="Spectra-Axiom. Drop in an FTIR spectrum; get the material, the evidence, and what is still unexplained. The curve is a synthetic polypropylene and talc sample with one band left unexplained." width="100%">
</p>

[![build](https://img.shields.io/github/actions/workflow/status/togcoder/spectra-axiom/build-win11-portable.yml?branch=main&label=build)](https://github.com/togcoder/spectra-axiom/actions/workflows/build-win11-portable.yml)
[![release](https://img.shields.io/github/v/release/togcoder/spectra-axiom)](https://github.com/togcoder/spectra-axiom/releases/latest)

**English** | [Tiếng Việt](README.vi.md)

A brown speck turns up on a part and someone has to say what it is. An infrared spectrum holds the answer, but reading one usually takes a commercial library and a specialist.

Spectra-Axiom reads the spectrum from the physics instead: which bonds absorb where, which bands have to appear together, and what the instrument itself distorts. It names the material when the evidence is there. When it is not, it says so and shows the part it cannot explain. Everything runs on your own computer, offline.

![The workbench with a synthetic sample: polypropylene, the fitted curve over the measured one, and the unexplained remainder in red](docs/images/workbench.png)

## An answer you can argue with

Every result carries a level of confidence, so a guess never looks like a finding.

| Level | Meaning |
| :--- | :--- |
| **T4** | This exact material |
| **T3** | This polymer family, or a blend of known parts |
| **T2** | This chemical class |
| **T1** | A structural sketch only, a hypothesis to test |
| **T0** | Not enough evidence, so no answer |

Behind each level you can open the matched bands, the fit, the remainder in red, and a set of checks that try to prove the answer wrong.

## What you can do with it

- **Identify** plastics, fillers, rubbers, adhesives and minerals from 50 built-in material models.
- **Subtract** a known glue or matrix to see the contaminant underneath.
- **Compare** two samples, or the same sample on two crystals.
- **Search and audit** a folder of your own spectra, and teach it materials your plant uses.
- **Correct the optics.** On strongly absorbing samples, ATR shifts the peaks. The solver recovers the true positions.
- **Report** as a printable A4 page for an 8D case.
- **Automate** through the command line, a local REST API, or nine tools for AI agents over MCP.

It opens Bruker OPUS files (`.0`, `.1`, `.2`) and JCAMP-DX. The interface comes in English, Vietnamese, Japanese and Chinese.

## Try it without installing anything

Download [`spectra-axiom-studio-offline.html`](https://github.com/togcoder/spectra-axiom/releases/latest) (95 KB) from the latest release and open it in a browser. The physics core runs inside the page as WebAssembly, and the three demo buttons need no data of your own.

![The browser studio: a quartz spectrum corrected for optical distortion, and a chemical map of 4,096 pixels](docs/images/studio.png)

The release also has a portable Windows app, a folder version for PCs that block single-file programs, and a command-line tool of about 100 KB that needs no Python. Checksums are in `SHA256SUMS.txt`.

The workbench pictured at the top is newer than release v1.1.0. To run it from source, with Python 3.10 or later:

```bash
git clone https://github.com/togcoder/spectra-axiom
cd spectra-axiom
pip install ".[opus]"
spectra-axiom --gui --lang en
```

Then press **3 Demo Samples**.

## How well does it work?

**On real spectra.** The project keeps a private set of 247 spectra from industrial samples and reruns it for every version. For v1.0.0 it recorded:

| Question | Result |
| :--- | :--- |
| How often is the answer specific enough to act on (T3 or T4)? | 176 of 247 (71%) |
| On the cleanly labelled subset, how often is it right when it answers? | 91 of 91, answering 84% of that subset |
| When a material family is removed from its knowledge, does it avoid naming a wrong one? | 104 of 108 (96%) |

The set cannot be published, so treat these as the project's own numbers and try it on samples you already know.

**On simulated data.** The v1.1.0 command-line tool, run on an ordinary laptop, puts a distorted peak back to within 0.1 cm⁻¹ in 0.3 ms, a 0.350 µm film as 0.350 µm, and a 64 × 64 chemical image in about 30 ms. Real samples are messier. Run `spectra-axiom-native-win64.exe --demo` to repeat it.

## What it does not do yet

- Read other vendors' native files. Export to JCAMP-DX first.
- Find traces reliably. Contaminants of 0.5 to 3% in a varying matrix are still hard.
- Give calibrated percentages. It tells you what is there, not precisely how much.
- Replace a reference standard. A T1 sketch is a starting point for the lab.

The full self-criticism and the plan are in [NORTH_STAR.md](NORTH_STAR.md) (Vietnamese).

## Inside

One C11 file holds the physics and compiles to a Windows DLL, a Linux library, a command-line tool and WebAssembly. Python adds the material models, the reasoning, the interface and the API, and falls back to NumPy when the compiled core is missing. Run the 60 tests with `pip install ".[opus,dev]"` and `pytest`.

Design decisions are recorded in [`adr/`](adr) and the arguments that led to them in [`debates/`](debates), both in Vietnamese.

## License

[Apache 2.0](LICENSE).
