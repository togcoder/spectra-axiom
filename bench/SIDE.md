# Side tracks: three features nobody has checked on real data

These run next to round 5. Round 5 owns identification and the reference
library; the side tracks own the three features below. The app already ships
them, but their tests rest mostly on synthetic spectra, so nobody knows whether
they hold up. The job is to find out first, then fix what fails.

Base branch for all three: `side/base`. One thread, one branch, one track.

| Track | Branch | Files it owns | Question it answers |
|---|---|---|---|
| Lot check | `side/lot` | `golden_lot.py`, `lab_tools.py` | Is this incoming lot the same as our good lots, and if not, what changed? |
| Gauges | `side/gauges` | `quant_assay.py` | How oxidised, cured or crystalline is this part? |
| Files | `side/files` | `vendor_io.py`, `opus_io.py` | Does every instrument's file open, with the right numbers? |

Do not edit files outside your row, except to add your own bench script, test
file and log. In particular leave `v5_identify.py`, `v5_bridge.py`, `v5_mix.py`,
`user_references.py`, the bundled library and everything locked in
`bench/README.md` alone. If a fix needs one of those files, write it down in
your log and stop there.

## Order of work, the same for every track

1. **Find real data.** Open data with a truth measured some other way. Record
   the URL, SHA-256, licence as shown on the landing page, what the truth is and
   who measured it. Look in neighbouring fields too: food fraud, pharma, art
   conservation, forensics, soil, polymer ageing, process monitoring.
2. **Split before you look.** Split by dataset or by lab, never by spectrum.
   Name the held-out datasets in your log and do not run anything on them until
   the checking agent does so, once, at the end.
3. **Commit the bench first.** `bench/side_<track>.py` downloads by URL and
   checksum, runs the shipped function, and prints the score. Its first commit
   comes before any change to product code and records how the feature does
   today, however bad that is. After that commit the bench and its gate are
   frozen; a bug in the bench gets its own commit, with both scores.
4. **Compare with the plain method.** Always print the obvious simple baseline
   next to ours. If the simple method wins, say so and replace ours with it.
5. **Fix the largest cause of failure**, then measure again. Repeat.

## Gates

**Lot check.** At least three materials from at least two independent sources,
with 5-20 good spectra to learn from and unseen good spectra recorded on another
day, instrument or lot.
- False alarms on unseen good spectra: at most 5 %.
- Real changes caught (known addition, wrong grade, contamination, ageing): at
  least 80 % overall. Print the catch rate per dose level, and the lowest dose
  caught at least 80 % of the time.
- When it names what changed, the name is right at least 90 % of the time;
  otherwise it says it does not know.
- Baseline: correlation with the mean good spectrum, and plain PCA with T2 and Q.

**Gauges.** For each gauge the app shows (carbonyl oxidation, epoxy cure,
polyurethane NCO, silicone cure, acrylate cure, crystallinity), real spectra with
an independent value: DSC, titration, density, known ageing time, known mix ratio.
- Rank correlation with the independent value at least 0.9 on held-out data.
- Error no worse than the band ratio published with that dataset.
- On a material the gauge is not meant for, no number at all: at most 2 % leaks.
- A gauge for which no real data exists is marked "not validated" in your log,
  with the list of places searched. That is an honest result, not a failure.

**Files.** At least 60 real files from at least five makers (Bruker, Thermo,
PerkinElmer, Shimadzu, Agilent, JASCO, GRAMS and JCAMP exports), each with a truth
from another reader or from the maker's own text export. Files written by our own
encoder do not count.
- Every file is either read correctly, with every spectrum in it, or refused with
  a clear message. Silently wrong numbers: zero.
- At least 90 % read correctly.
- Truncated and corrupted copies: refused, never a crash, never numbers.
- Baseline: the best open reader for each format. Read its code for the format,
  but copy code only when its licence is compatible with Apache-2.0 or MIT.

## Rules

- The rules in `bench/README.md`, `ROUND2.md` and `ROUND3.md` apply, including the
  ban on the exam labs, `--split exam` and `--split kit`.
- Simulated spectra may help you debug. They never count as a result.
- Never recognise a sample by file name, array length or a stored answer.
- Do not commit spectra whose licence does not clearly allow it; download them.
- Log every experiment in `bench/LOG_side_<track>.md`, failures included:
  hypothesis, prediction, result, kept or dropped, why. Do not touch `LOG.md`.
- A separate checking agent clones from GitHub, reruns every number, reads the
  whole diff and is the only one allowed to write "passed".
- Not there yet? Write "not passed, now X, needs Y". Never "complete".
- Old tests stay as they are and stay green.
- Push after every verified step. No pull requests, no merging, no tokens.

The owner reruns all of it, on data these tracks have not seen.
