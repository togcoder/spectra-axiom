# Locked arena

One script, `bench/arena.py`, scores any engine on **real, public** spectra. It exists because the figures
published up to v4.2.0 ("100 %", "99 %") could not be reproduced from this repository.

```bash
pip install -e . pandas rdata
python bench/arena.py prepare                      # 29 MB download, about 90 s, once
python bench/arena.py identify --show-errors       # develop on these labs
python bench/arena.py identify --stress            # sloping background, noise, +-3 cm-1 calibration error
python bench/arena.py identify --cut               # only 1254-3498 cm-1 is measured
python bench/arena.py identify --engine factory    # the app with only its bundled library
python bench/arena.py unknown --show-errors        # about 3 minutes
python bench/arena.py report
python bench/arena.py mix --show-errors
python bench/arena.py quant
python bench/arena.py read
```

## What is measured

| Task | Data | Truth |
|---|---|---|
| `identify` | Open Specy library, about 750 spectra. The library an engine may search never contains the query's own lab | upstream label, with known label errors repaired in `label()` |
| `unknown` | 171 DEV spectra asked with their whole group removed from the library, and 92 spectra of materials outside the catalogue (`unknowns.npz`) | any other material name is an error; silence, the true name and the broad class are not |
| `report` | 195 DEV spectra, bundled library | the headline and the expert verdict agree |
| `mix` | 127 fabrics measured on one instrument: 19 blends, 108 pure | fibre content on the fabric's label |
| `quant` | 80 corn samples, 4 wet-chemistry values, fixed 57/23 split | laboratory values |
| `read` | 16 instrument files from the SpectroChemPy and Open Specy repositories | count, axis and curve read by SpectroChemPy 1.5.0 (`read_truth.json`) |
| `own` | the owner's certified samples, never published | certificate |

DEV labs: Primpke, Davidson, Kozloski, FLOPP, Moore, Kimmel and, since version 2, Gicquel. All the others are EXAM.

`--split kit` is a third set, 120 reference polymers and everyday goods from one lab (113 in scope). Its spectra stop at
1254 cm-1, so half the fingerprint is missing. It asks whether an engine stays silent when it cannot know, and says nothing
about normal full-range spectra. `--cut` creates the same situation on DEV.

## Baseline, arena version 2, seed 1

| | v4.2.0 DEV | v4.2.0 EXAM | v5_identify DEV | v5_identify EXAM | Open Specy recipe DEV | Open Specy recipe EXAM |
|---|---|---|---|---|---|---|
| answered | 31.7 % | 58.6 % | 78.7 % | 92.1 % | 88.3 % | 96.4 % |
| right when answered | 93.9 % | 100 % | 91.7 % | 89.1 % | 76.7 % | 80.7 % |
| lab-bootstrap low | 89.7 % | 100 % | 80.5 % | 84.3 % | 63.5 % | 71.3 % |
| right over all spectra | 29.8 % | 58.6 % | 72.1 % | 82.1 % | 67.7 % | 77.9 % |
| common plant materials right | 30.7 % | 55.8 % | 70.6 % | 91.5 % | 64.9 % | 86.1 % |
| out-of-scope named | 0/75 | 0/25 | 6/75 | 4/25 | 30/75 | 13/25 |

Kit, answered / right when answered: v4.2.0 19.5 / 54.5 %, v5_identify 68.1 / 79.2 %, Open Specy recipe 76.1 / 61.6 %.
v5_identify is commit 2181de9. With seeds 2 and 3 it is right 92.9 and 90.7 % of the time on EXAM.

### What changed from version 1, and why

The changes were made after version 1 results were known, so both are given. On version 1 EXAM (362 spectra) right over all
spectra was 37.0 % for v4.2.0, 66.0 % for v5_identify and 77.6 % for the Open Specy recipe: **version 1 ranked Open Specy first,
version 2 ranks v5_identify first.** Moving Gicquel, more than half of the version 1 questions, is what changes the order.

1. Two Gicquel references looked wrong while engine errors were being read. Every item, not only those two, was then checked for
   the bands its label requires, and items showing a different material or a broken axis were dropped: Gicquel `epoxide_ref` (a PET spectrum), Gicquel `polychloroprene_ref` (talc),
   Primpke `tpcldpe` (styrene-butadiene), all of Chabuka (stretched axis), one Kimmel "hematite" (cellulose).
   Dirty, noisy and saturated spectra of the right material stay in.
2. Gicquel moved to DEV, because its results had been discussed openly.
3. Copies of one spectrum inside a lab count once. RRUFF had most of its minerals twice.
4. The kit and `--cut` are new, as is the score per lab.
5. The `axiom` engine is the function the app calls; see `engine_axiom`.

`mix`, `quant` and `read` are unchanged; v4.2.0 figures: Axiom finds both parts in 0 of 12 blends with a 35-50 % minor part and 0 of 18 with 5-20 %; pure fabrics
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
| `identify --cut`, `--split kit` | right >= 92 %, answered >= 45 %, out-of-scope named <= 2 %, no crash |
| `unknown` | hidden group given another name <= 5 %, outside the catalogue named <= 5 %, reported together with `identify` |
| `report` | no contradiction |
| `identify --engine factory` | STAGE 2 |
| `mix` | pure right >= 75 %, invented second part <= 5 %, both parts found at 35-50 % in >= 40 % |
| `quant` | every ratio to PLS <= 1.05 |
| `read` | 16/16 |

A gate counts only with `--engine axiom`, the path the app uses, except where the table names another engine.

## Rules

1. Tune on DEV. EXAM and the kit are run by the owner. Do not look at their spectra or errors, do not derive constants from them,
   do not train a shipped model on them. Inside an engine, `lib` is the only allowed way to use library spectra.
2. A change to `arena.py` goes in its own pull request, with a reason, and never together with an engine change.
3. Report every line the script prints. A precision without its coverage and out-of-scope count is not a result.
4. No simulated spectrum may support a headline figure.
5. Spectra are downloaded, never committed: several labs are CC BY-NC. An engine that ships library spectra must
   ship only those whose licence allows it, and list them.

## `unknowns.npz`

92 spectra, all CC BY 4.0: Toffolo, archaeological sediments (doi 10.5281/zenodo.14170891); Herrera et al., pharmaceuticals
(10.5281/zenodo.20517832); Robinson et al., lipids (10.5281/zenodo.6592243); Rebocho et al. (10.5281/zenodo.17195859).
Resampled to the 6 cm-1 grid. Waxes, paraffin, bone, wood and simple sulfates were left out, because naming a catalogue group for them is defensible.

Baseline, seed 1, hidden group / outside the catalogue: v4.2.0 1.8 / 10.9 %, round 2 engine (df3ecec) 26.3 / 18.5 %, Open Specy recipe 63.2 / 43.5 %.
With `--engine factory` these materials are in the bundled library, so that combination means nothing.

## Known limits

- The labels are public, so a dishonest engine could look them up. `own` closes that hole; EXAM alone does not.
- EXAM is 140 spectra from 8 labs and 25 out-of-scope ones. It is thin: mostly olefins, polyesters, styrenics and minerals.
  Polyamide has one question, and acrylic, PVC, POM, epoxy, silicone and PU have none at full range. Those are measured on DEV only.
- EXAM labs were scored once before the arena existed, in the review that led to it.
- ATR sees the top micrometre, so a fibre label is not the surface composition. With references from the same
  instrument only about half the polyester/cotton blends show both parts; hence the modest `mix` gate.
- `quant` is near infrared: it tests calibration maths, not mid-IR optics.
- No public set of weighed polymer blends was found that is clean enough. One (Zenodo 18923448) was rejected: 90/10
  blends of two different polyesters correlate at 0.99 while their pure references were taken differently.
