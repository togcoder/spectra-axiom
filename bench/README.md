# Locked arena

One script, `bench/arena.py`, scores any engine on **real, public** spectra. It exists because the figures
published up to v4.2.0 ("100 %", "99 %") could not be reproduced from this repository.

```bash
pip install -e . pandas rdata
python bench/arena.py prepare                      # 29 MB download, about 90 s, once
python bench/arena.py identify --show-errors       # develop on these labs
python bench/arena.py identify --stress            # sloping background, noise, +-3 cm-1 calibration error
python bench/arena.py mix --show-errors
python bench/arena.py quant
python bench/arena.py read
```

## What is measured

| Task | Data | Truth |
|---|---|---|
| `identify` | Open Specy library, about 800 spectra. The library an engine may search never contains the query's own lab | upstream label, with known label errors repaired in `label()` |
| `mix` | 127 fabrics measured on one instrument: 19 blends, 108 pure | fibre content on the fabric's label |
| `quant` | 80 corn samples, 4 wet-chemistry values, fixed 57/23 split | laboratory values |
| `read` | 16 instrument files from the SpectroChemPy and Open Specy repositories | count, axis and curve read by SpectroChemPy 1.5.0 (`read_truth.json`) |
| `own` | the owner's certified samples, never published | certificate |

DEV labs: Primpke, Davidson, Kozloski, FLOPP, Moore, Kimmel. All the others are EXAM.

## Baseline, commit 052b861 (v4.2.0), seed 1

| | Axiom DEV | Axiom EXAM | Open Specy recipe DEV | Open Specy recipe EXAM |
|---|---|---|---|---|
| answered | 30.9 % | 41.7 % | 81.9 % | 98.6 % |
| right when answered | 94.2 % | 88.7 % | 72.2 % | 78.7 % |
| right over all spectra | 29.1 % | 37.0 % | 59.1 % | 77.6 % |
| common plant materials right | 26.4 % | 40.5 % | 56.4 % | 83.1 % |
| out-of-scope named | 0/67 | 0/38 | 24/67 | 24/38 |

`mix`: Axiom finds both parts in 0 of 12 blends with a 35-50 % minor part and 0 of 18 with 5-20 %; pure fabrics
named alone and right 39 % (DEV) and 36 % (EXAM), polyester fabrics on DEV 0 %. `quant`: error against a
cross-validated PLS: moisture 19.2x, oil 1.9x, protein 1.3x, starch 1.07x. `read`: 11/16, or 12/16 with the
optional `brukeropus` installed. Without it, the built-in OPUS decoder turns `ftir_ps.0` into values of 7.9e34 and
raises nothing.

The Open Specy column is its published recipe re-implemented here, not the R package itself, and the spectra were
already processed by Open Specy, which may favour it.

## Gates

| Task | Gate |
|---|---|
| `identify` | STAGE 3 on EXAM: answered >= 70 %, right >= 95 %, lab-bootstrap low >= 92 %, common materials >= 75 %, out-of-scope named <= 2 %, no crash. STAGE 1 and 2 are steps on the way |
| `identify --stress` | right >= 93 %, answered at most 10 points below the clean run |
| `mix` | pure right >= 75 %, invented second part <= 5 %, both parts found at 35-50 % in >= 40 % |
| `quant` | every ratio to PLS <= 1.05 |
| `read` | 16/16 |

## Rules

1. Tune on DEV. EXAM is run by the owner. Do not look at EXAM spectra or errors, do not derive constants from them,
   do not train a shipped model on them. Inside an engine, `lib` is the only allowed way to use library spectra.
2. A change to `arena.py` goes in its own pull request, with a reason, and never together with an engine change.
3. Report every line the script prints. A precision without its coverage and out-of-scope count is not a result.
4. No simulated spectrum may support a headline figure.
5. Spectra are downloaded, never committed: several labs are CC BY-NC. An engine that ships library spectra must
   ship only those whose licence allows it, and list them.

## Known limits

- The labels are public, so a dishonest engine could look them up. `own` closes that hole; EXAM alone does not.
- EXAM had 10 labs but Gicquel and a few others carry most groups, and some groups come from a single lab.
- EXAM labs were scored once before the arena existed, in the review that led to it.
- ATR sees the top micrometre, so a fibre label is not the surface composition. With references from the same
  instrument only about half the polyester/cotton blends show both parts; hence the modest `mix` gate.
- `quant` is near infrared: it tests calibration maths, not mid-IR optics.
- No public set of weighed polymer blends was found that is clean enough. One (Zenodo 18923448) was rejected: 90/10
  blends of two different polyesters correlate at 0.99 while their pure references were taken differently.
