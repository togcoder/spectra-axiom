# Round 3

Base branch: `round3/base` = round 2 app and identification + the arena checks added on 2026-12-30. The mixture branch is parked.

## Where round 2 really ended
Scored by the owner's side with `--engine axiom`.

| | Result | Gate |
|---|---|---|
| EXAM right when answered / answered | 97.6 % / 88.6 % | passed |
| EXAM out-of-scope named | 4/25 | 2 %, **failed** |
| Kit right when answered | 88.1 % | 92 %, **failed** |
| `unknown`: group hidden from the library, given another name | 45/171 = 26.3 % | 5 %, **failed** (v4.2.0: 1.8 %) |
| `unknown`: outside the catalogue, named | 17/92 = 18.5 % | 5 %, **failed** (v4.2.0: 10.9 %) |
| `report`: alarm in the headline over a named verdict | 42 of 72 | 0, **failed** |
| `--engine factory` DEV: answered / right / common | 46.5 / 94.2 / 39.9 % | STAGE 2, **failed** |

DEV showed 0/75 out-of-scope while the engine still names what it does not know. A likely reason, not yet tested: the library holds look-alikes of those 75.
The new `unknown` task takes look-alikes away.

## Targets

### 1. Know when it does not know (`round3/unknown`)
Gate: `unknown` passed on seeds 1, 2, 3, **while** `identify` stays at STAGE 3 on the same seeds, clean and `--stress`, and `--cut` still passes.
Falling silent everywhere is not a solution: the two are always reported together.
- Start from why v4.2.0 made this mistake in 1.8 % of cases and the new engine in 26.3 %. The physics rules may be the veto that got lost.
- Sort the errors by cause before writing code. Judge every candidate by the bands it requires and by the strong bands it leaves unexplained.
- A calibrated threshold is learned with a group hidden, never on groups the library knows.
- `bench/unknowns.npz` is a test. Do not write rules for its materials by name.

### 2. One clear answer on the screen (`round3/report`)
Gate: `report` passed, and the text, JSON, GUI and 8D report say the same thing.
- One function decides the verdict. All outputs read it. Fix the cause in `unmix.py`, not the printing.
- The default text output is at most 12 lines: the name or "chưa đủ căn cứ", the confidence, three bands as evidence, the closest rival and the band
  that separates them, what to measure next. Everything else goes behind `--details`.
- The name is in plain Vietnamese with the usual abbreviation, not an internal identifier.
- README of one page, opening with the EXAM table above. No "De Novo", "100 %" or "0.00000" as claims.

### 3. A library a plant can use (`round3/library`)
Gate: `identify --engine factory` reaches STAGE 2 on DEV, seeds 1, 2, 3.
- PC, PU, POM, PTFE, EVA, PVOH and rubbers have no bundled spectrum. Look beyond Zenodo: Figshare, Mendeley Data, Dryad, OSF, Dataverse, Hugging Face,
  university repositories, supplementary files of open articles, public agencies. Search in several languages.
- Only CC0, CC BY, public domain, MIT or BSD, stated by the record itself. For each file: link, licence, instrument, how the label is known, required-band audit.
  No spectrum of a DEV or EXAM lab, no computed spectrum. A gap that stays open is reported as open.
- Plant's own references: `spectra-axiom --add-reference FILE --name pc` stores a spectrum in a user folder that survives updates.
  Prefer it when it was measured on the same instrument. Test: adding 3 spectra of a missing group makes that group answerable.

### 4. Research goes on (`round3/research`)
- Push `bench/SOURCES.md` from round 2 first: it never reached GitHub.
- Same method as target 0 of `bench/ROUND2.md`: search wide, turn sources into experiments, keep only what a switch proves useful.
- Remove `spectral_entropy`: on DEV it changes nothing, so by the rules of round 2 it should not have been kept.
- Aim the search at targets 1 and 3.

Blends are paused until targets 1 to 3 pass.

## Rules
Those of `bench/README.md` and `bench/ROUND2.md`, with this list of locked files:
`git diff origin/bench/locked-arena -- bench/arena.py bench/README.md bench/read_truth.json bench/unknowns.npz` stays empty.
`unknown` and `report` use DEV only and may be run at will.
