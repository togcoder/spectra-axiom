# Round 2

Base branch: `round2/base` = v4.2.0 + the four `v5/*` branches + arena version 2. Nothing in it is merged into `feat/north-star-v2` yet.

## Where round 1 really ended

Scored by the owner's side on labs the engine was not tuned on. OS = the Open Specy recipe.

| | v4.2.0 (what the app runs) | `v5_identify` | OS | Gate |
|---|---|---|---|---|
| EXAM answered | 58.6 % | 92.1 % | 96.4 % | 70 % |
| EXAM right when answered | 100 % | 89.1 % | 80.7 % | 95 % |
| EXAM lab-bootstrap low | 100 % | 84.3 % | 71.3 % | 92 % |
| EXAM out-of-scope named | 0/25 | 4/25 | 13/25 | 2 % |
| DEV right when answered | 93.9 % | 91.7 % | 76.7 % | 95 % |
| DEV out-of-scope named | 0/75 | 6/75 | 30/75 | 2 % |
| DEV `--cut`, right when answered | - | 84.6 % | 60.7 % | 92 % |

- `read` 16/16 and `quant` passed. Keep them passed.
- `v5_identify` claimed 99.1 % on the old DEV. On the one lab added to DEV since, Gicquel, it is right 72 % of the time.
  Its 1,946 lines of rules were fitted to the labs it could see.
- `v5_mix` found both parts in 33 % of the DEV blends and 0 % of the unseen ones.
- **The app calls neither.** `cli.py` and `gui_app.py` go through `analyze_spectrum_full`, which is still v4.2.0.

## Targets, in this order

### 1. The app uses the new engines (`round2/app`)
- `analyze_spectrum_full` calls the new identification and mixture engines. The report, tiers and API keep working.
- `spectra_axiom/library.py` holds the reference library, with `use(lib)` to swap it. The arena calls `use(lib)` with the
  query's lab removed, so the app's own path is what gets scored: **from now on a gate counts only with `--engine axiom`**.
- Ship only spectra whose licence clearly allows commercial redistribution. A blank licence is a no. List every source,
  its licence, its URL and the number of spectra in `docs/LIBRARY.md`. Everything else is an optional download the user starts.
- Report the DEV score twice: with the full library, and with only the spectra that can be shipped. The second one is what a factory gets.
- Without a library the app must still start, offline, and say that the library is missing.
- Done when: `--engine axiom` equals the engine's own DEV score within 0.5 point; a clean install on a machine without a network
  answers one of the `read` files in under 3 s; the JSON report has the name, three evidence bands, the closest rival and the band that separates them.

### 2. Right on instruments it has never seen (`round2/identify`)
Gate: STAGE 3 on DEV with `--engine axiom`, seeds 1, 2 and 3, and `--stress`. No DEV lab with 20 or more answers may be below 88 %.
- **Hide one lab at a time.** Tune on the other DEV labs, score the hidden one once, rotate. Publish that table. It is the
  number that predicts EXAM; the plain DEV score is not.
- Every rule needs evidence from at least two labs. Remove each rule in turn; one that does not help on a hidden lab is deleted.
  The file should end up much shorter.
- **Unknowns.** v4.2.0 named 0/75; v5 names 6/75. Get back to 1 or fewer. Test whether part of the spectrum stays unexplained by the
  best candidate. Work on the cause, not on a list of materials.
- **Missing range.** With `--cut` the engine sees only 1254-3498 cm-1. When the band that separates two candidates was not
  measured, answer the wider family or say nothing. Gate for `--cut`: right >= 92 %, answered >= 45 %, out-of-scope <= 2 %.
- DEV holds dirty and mislabelled spectra. If a label looks wrong, write the evidence in `bench/LOG.md` and leave the arena alone.

### 3. Blends (`round2/mix`)
Gate: `mix` with `--engine axiom`: both parts at 35-50 % in >= 40 %, pure right >= 75 %, invented <= 5 %.
- Hide one fabric at a time, the same way as above, and publish that table next to the DEV score.
- First measure the ceiling: with references from the same instrument, in how many blends is the second part visible at all?
  If the ceiling is below the gate, say so with the numbers. That is a valid result.
- Give the detection limit per pair together with the false-alarm rate at the same threshold.

## Rules
The rules in `bench/README.md` apply. In addition:
1. `git diff origin/bench/locked-arena -- bench/arena.py bench/read_truth.json bench/README.md` stays empty.
2. Never run `--split exam` or `--split kit`, and never tune on those labs: Adamopoulou, Carvalho, HPU, MicroplastiX, NREL, PSLC,
   RRUFF, Sukumaran, SWGDRUG, and the `scipoly` and `plc` items of Granek and Teague. They may stay in the library passed as `lib`.
3. No test is weakened, skipped or deleted. The whole suite stays green.
4. A result counts after a second agent has reproduced it from a fresh clone.
