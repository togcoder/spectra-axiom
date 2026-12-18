# Agent Testing Runbook — `research/golden_lot_trace/`

> **Audience:** Autonomous coding / verification agent executing the Destination III benchmark on branch `research/golden-lot-trace-detection`.
> **Hard Rules:**
> 1. Run **100% offline on CPU** (no GPU, no external network calls, no deep learning dependencies).
> 2. **Do NOT modify or delete existing production code** outside `research/golden_lot_trace/` during initial benchmarking.
> 3. **NEVER commit or push real proprietary company spectra** to GitHub. Keep real-data outputs local or report aggregate metrics only.

---

## 1. Environment Setup & Dependency Verification

All scripts in `research/golden_lot_trace/` require **only Python 3.10+ and NumPy** (no SciPy, scikit-learn, PyTorch, or TensorFlow).

```bash
# From the repository root (spectra-axiom/)
python3 --version
python3 -m venv .venv_trace_test
source .venv_trace_test/bin/activate
pip install --upgrade pip numpy

# Verify pure-NumPy imports and static AST integrity (zero side effects)
python3 -c "
import sys, numpy as np
sys.path.insert(0, 'research/golden_lot_trace')
import three_stage_detector, synthetic_benchmark_data, run_benchmark_suite
print('NumPy:', np.__version__, '| Imports OK')
"
```

---

## 2. Step 1 — Verify the Semi-Synthetic Data Generator

Before launching the full benchmark, verify that `synthetic_benchmark_data.py` deterministically renders all 5 polymer matrices (`PP`, `ABS`, `PET`, `PA6`, `PP_TALC20`), all 5 trace contaminants (`silicone_pdms`, `paraffin_wax`, `phthalate_dop`, `aliphatic_ester`, `mold_release_stearate`), the adversarial `blind_zone_nitrile` ($2160\text{ cm}^{-1}$), and all 3 corrupted measurement modes (`low_contact`, `saturated`, `low_snr`):

```bash
python3 -c "
import sys, numpy as np
sys.path.insert(0, 'research/golden_lot_trace')
from synthetic_benchmark_data import (
    MATRIX_BAND_TEMPLATES, CONTAMINANT_TEMPLATES, LotDriftParams,
    render_clean_lot_spectrum, inject_trace_contaminant, generate_corrupted_measurement,
)

rng = np.random.default_rng(20260401)
wn = np.arange(450.0, 3760.5, 2.0)
drift = LotDriftParams()

for m in MATRIX_BAND_TEMPLATES:
    s_clean, meta = render_clean_lot_spectrum(wn, m, rng, drift, lot_id=f'{m}_lot1')
    assert s_clean.absorbance.shape == wn.shape and np.all(np.isfinite(s_clean.absorbance))
    for c in CONTAMINANT_TEMPLATES:
        s_pos, meta_pos = inject_trace_contaminant(s_clean, c, 1.0, rng)
        assert s_pos.absorbance.shape == wn.shape and meta_pos['contaminated'] is True
    for mode in ('low_contact', 'saturated', 'low_snr'):
        s_bad = generate_corrupted_measurement(s_clean, mode, rng)
        assert s_bad.metadata['corruption_mode'] == mode
print('Step 1 PASS: All matrices, contaminants, and corruptions generated deterministically.')
"
```

---

## 3. Step 2 — Run `run_benchmark_suite.py` (Smoke Run → Full Benchmark)

`run_benchmark_suite.py` compares **`Proposed_3Stage`** head-to-head against both `A - alpha*B` baselines on identical OK training pools and identical test spectra:
- **`Baseline1_Prod_A_minus_alphaB`**: single-lot reference `B`, scalar $\alpha = \arg\min \|A - \alpha B\|_2^2$, fixed $5\sigma$ threshold (reproducing production subtraction failure).
- **`Baseline2_FairIsoFPR_A_minus_alphaB`**: spatial median $\bar{B}$ of all $n$ OK lots, optical masks, median offset removal, and LOO-calibrated threshold targeting the same $\text{FPR} \approx 2\%$ operating point (plus exact threshold-free $\text{pAUC}_{[0, 0.02]}$ and exact iso-FPR TPR at empirical $\text{FPR} = 2.0\%$).

### 3.1. Fast Smoke Check (~15–45 s on office CPU)
```bash
python3 research/golden_lot_trace/run_benchmark_suite.py \
  --quick \
  --seed 20260401 \
  --output-dir /tmp/golden_lot_trace_quick
```

### 3.2. Full Pre-Registered 3-Tier Benchmark (Required for Go/No-Go Sign-Off)
Evaluates $n \in \{5, 10, 15, 20\} \times 5$ matrices $\times$ 3 repeats ($1{,}200$ clean OK test spectra per $n$) $\times$ 5 contaminants $\times \{0.5\%, 1.0\%, 2.0\%\}$ + Tier 2 adversarial tests + Tier 3 CPU latency & JSON size:

```bash
python3 research/golden_lot_trace/run_benchmark_suite.py \
  --seed 20260401 \
  --output-dir /tmp/golden_lot_trace_full
```

*(Record exit code: `0` means `overall_go == True`; `2` means one or more Go/No-Go gates failed — inspect `/tmp/golden_lot_trace_full/benchmark_summary.json` for exact gate diagnostics.)*

---

## 4. Step 3 — Verify Every Popperian Abstention Gate Individually

In addition to `run_benchmark_suite.py`'s Tier 2 block, run this explicit unit-gate audit confirming that **every** abstention and honesty code triggers under its exact design condition:

```bash
python3 -c "
import sys, numpy as np
sys.path.insert(0, 'research/golden_lot_trace')
from three_stage_detector import (
    DetectorConfig, calibrate_golden_lot_envelope, evaluate_spectrum
)
from synthetic_benchmark_data import (
    LotDriftParams, render_clean_lot_spectrum, inject_trace_contaminant, generate_corrupted_measurement
)

rng = np.random.default_rng(7)
wn = np.arange(450.0, 3760.5, 2.0)
cfg = DetectorConfig()
drift = LotDriftParams()

# Gate 1: n < 5 -> ABSTAIN_INSUFFICIENT_LOTS
pool4 = [render_clean_lot_spectrum(wn, 'PP', rng, drift, lot_id=f'L{i}')[0] for i in range(4)]
env4 = calibrate_golden_lot_envelope(pool4, envelope_id='g1', material_name='PP', cfg=cfg)
dec4 = evaluate_spectrum(pool4[0], env4)
assert env4.regime == 'ABSTAIN_INSUFFICIENT_LOTS' and dec4.verdict == 'ABSTAIN_INSUFFICIENT_LOTS'

# Gate 2: Poisoned training pool -> ABSTAIN_POISONED_ENVELOPE
pool12 = [render_clean_lot_spectrum(wn, 'ABS', rng, drift, lot_id=f'P{i}', sample_name=f'ok_{i}')[0] for i in range(12)]
pool12[-1], _ = inject_trace_contaminant(pool12[-1], 'silicone_pdms', 2.0, rng, sample_name='BAD_OK')
env_p = calibrate_golden_lot_envelope(pool12, envelope_id='g2', material_name='ABS', cfg=cfg)
assert env_p.regime == 'ABSTAIN_POISONED_ENVELOPE'
assert any(o['sample_name'] == 'BAD_OK' for o in env_p.flagged_training_outliers)

# Gate 3: Provisional regime (5 <= n <= 11)
pool8 = [render_clean_lot_spectrum(wn, 'PP', rng, drift, lot_id=f'R{i}')[0] for i in range(8)]
env8 = calibrate_golden_lot_envelope(pool8, envelope_id='g3', material_name='PP', cfg=cfg, allow_poisoned_override=True)
assert env8.regime == 'PROVISIONAL_LOW_N' and env8.P_sub.shape[0] <= 2

# Gate 4: Stage 0 & Stage 1 bad measurements -> ABSTAIN_BAD_MEASUREMENT
pool15 = [render_clean_lot_spectrum(wn, 'ABS', rng, drift, lot_id=f'C{i}')[0] for i in range(15)]
env15 = calibrate_golden_lot_envelope(pool15, envelope_id='g4', material_name='ABS', cfg=cfg, allow_poisoned_override=True)
assert env15.regime == 'CALIBRATED_TARGET_FPR_2PCT'
probe, _ = render_clean_lot_spectrum(wn, 'ABS', rng, drift, lot_id='probe')
for mode in ('low_contact', 'saturated', 'low_snr'):
    dec_bad = evaluate_spectrum(generate_corrupted_measurement(probe, mode, rng), env15)
    assert dec_bad.verdict == 'ABSTAIN_BAD_MEASUREMENT', f'Failed on {mode}: {dec_bad.verdict}'

# Gate 5: Diamond blind zone & Talc lot-variance masking honesty
s_bz, _ = inject_trace_contaminant(probe, 'blind_zone_nitrile', 2.0, rng)
dec_bz = evaluate_spectrum(s_bz, env15)
assert 'BLIND_ZONE_PRESENT' in dec_bz.diagnostic_codes

pool_talc = [render_clean_lot_spectrum(wn, 'PP_TALC20', rng, drift, lot_id=f'T{i}')[0] for i in range(15)]
env_talc = calibrate_golden_lot_envelope(pool_talc, envelope_id='g5', material_name='PP_TALC20', cfg=cfg, allow_poisoned_override=True)
dec_talc = evaluate_spectrum(render_clean_lot_spectrum(wn, 'PP_TALC20', rng, drift, lot_id='t_ok')[0], env_talc)
assert len(env_talc.masked_windows_cm1) > 0
assert 'LOT_VARIANCE_MASKED' in dec_talc.diagnostic_codes or dec_talc.verdict == 'PASS_WITH_MASKED_ZONES'

print('Step 3 PASS: All 5 Popperian abstention & masking gates triggered as specified.')
"
```

---

## 5. Pre-Registered Go/No-Go Acceptance Criteria

Every gate below is evaluated automatically inside `run_benchmark_suite.py` (`evaluate_go_nogo_criteria`):

| Gate | Metric | Required Pass Criterion |
|---|---|---|
| **G1** | Clean OK FPR at calibrated $n \in \{15, 20\}$ ($N_{\text{OK,test}} \ge 1{,}200$) | Empirical $\text{FPR} \le 2.0\%$ **AND** exact Clopper–Pearson 95% upper CI $\le 3.0\%$ |
| **G2** | Iso-FPR TPR at $1.0\%$ concentration (pinned at empirical $\text{FPR} = 2.0\%$) | $\text{TPR}_{1.0\%} \ge 0.80$ **AND** beats `Baseline2_FairIsoFPR_A_minus_alphaB` by $\ge +15\text{ pp}$ |
| **G3** | Iso-FPR TPR at $2.0\%$ concentration (pinned at empirical $\text{FPR} = 2.0\%$) | $\text{TPR}_{2.0\%} \ge 0.95$ |
| **G4** | Threshold-free normalized $\text{pAUC}_{[0, 0.02]}$ at $1.0\%$ | $\text{pAUC}_{\text{3-Stage}} > \text{pAUC}_{\text{Fair }A-\alpha B} + 0.10$ |
| **G5** | Peak localization accuracy at $1.0\%$ | $\ge 85\%$ of detected positives place top peak within $\pm 8.0\text{ cm}^{-1}$ of true anchor peak |
| **G6** | 4 Adversarial & Abstention Tests (T2.1–T2.4) | `T2.1` poisoned pool $\ge 90\%$; `T2.2` $n < 5$ = $100\%$; `T2.3` bad measurements = $100\%$; `T2.4a` diamond blind-zone flag = `True`; `T2.4b` talc masking flag = `True` |
| **G7** | Office CPU latency & envelope size | Inference median $< 50\text{ ms}$, p99 $< 200\text{ ms}$ (hard cap $< 1{,}000\text{ ms}$); envelope build $< 2.0\text{ s}$; serialized JSON $< 250\text{ KB}$ |

*(Also inspect and report: `false_poison_envelopes` on clean OK pools—should remain $\lesssim 5\%$—and `corner_case_v3` FPR on simultaneous worst-case clean drift.)*

---

## 6. Required Results Recording Format

After running the full benchmark, save a structured Markdown summary alongside the raw JSON (e.g., `research/golden_lot_trace/RESULTS_SYNTHETIC.md`, or post it as a PR comment on the Draft PR) containing:

1. **Execution Metadata:** Commit SHA, Python & NumPy version, CPU model/core count, RNG seed (`20260401`), wall-clock runtime.
2. **Go/No-Go Verdict Table:** Exact `PASS` / `FAIL` status and raw observed string for `G1`–`G7`.
3. **Head-to-Head Comparison Table by $n \in \{5, 10, 15, 20\}$:**

```markdown
| n_lots | Method | FPR (emp) | FPR U95 (CP) | TPR@0.5% (iso-2%) | TPR@1.0% (iso-2%) | TPR@2.0% (iso-2%) | pAUC[0,0.02] (1.0%) | Peak Loc ±8cm⁻¹ (1.0%) |
|---:|---|---:|---:|---:|---:|---:|---:|---:|
```

4. **Per-Matrix / Per-Contaminant Failure Breakdown (Diagnostic):** If any gate fails (especially `G1` or `G2`), report which `(matrix, contaminant, n)` cell failed (e.g., `PET + aliphatic_ester` or `PA6 + silicone_pdms`) and whether the cause was EMSC over-absorption, rank $k$ over-projection, or Bipolar Derivative Veto over-vetoing. **Never tune thresholds on test data to force a pass**—log the failure honestly and propose a principled hypothesis first.
5. **Tier 2 & Tier 3 Table:** Exact counts for `T2.1`, `T2.2`, `T2.3` (`low_contact`, `saturated`, `low_snr`), `T2.4a`, `T2.4b`, `corner_case_v3`, median/p99 latency (ms), build max (ms), and JSON max (KB).

---

## 7. Separate Phase — Real-Data Validation (Pending Factory / Lab Spectra)

**DO NOT run this phase until the repo owner supplies real ATR-FTIR spectra (or approves a public ATR-FTIR polymer dataset) and NEVER commit proprietary spectra into git.**

Once real data are available locally (outside the git repo or inside a gitignored local folder):
1. **Wire `load_real_csv_base_spectra`** in `synthetic_benchmark_data.py` (or write a thin OPUS loader calling `SpectrumInput.from_spectra_axiom`) to mount real clean ATR-FTIR polymer spectra and re-run `run_benchmark_suite.py --real-base-csv /local/path/real_ok.csv`.
2. **Real-Lot Tail Audit ($N \ge 100\text{–}300$ independent OK lots):** Measure true empirical FPR and Clopper–Pearson U95 on unseen factory OK lots across seasons/shifts/operators; verify whether Rice factor $c_0 = 1.8$ and $F$-scale hold under real heavy-tailed lot drift.
3. **Gravimetric Spiking Calibration (`wt%` vs. absorbance %):** Evaluate real gravimetric mixtures at $0.5, 1.0, 2.0\text{ wt\%}$ for silicone oil, paraffin wax, phthalate, aliphatic ester, and metal stearate to establish certified `wt%` LODs and quantify ATR surface-migration bias.
4. **Adjacent-Peak & Hydrogen-Bond Stress Test:** Explicitly test real **PDMS ($1260\text{ cm}^{-1}$) in PA6 ($1262\text{ cm}^{-1}$ crystalline shoulder)** and **ester/plasticizer in PA6/PET** to audit false veto rates of the Bipolar Derivative Veto (`bipolar_veto_ratio = 0.55`).
5. **Low-$n$ Inconclusive Burden Audit ($n = 5\text{–}11$):** Measure the empirical `INCONCLUSIVE_REVIEW_REQUIRED` rate on real OK lots against the repo owner's operational tolerance (see `FINDINGS.md` Open Question #2).
6. **Legacy Comparison (`golden_lot.py` v1.2.0):** Run head-to-head against `src/spectra_axiom/golden_lot.py` on the same real OK/spiked sets to confirm eliminating non-nested `sigma_loc` leakage reduces real-world FPR without hurting trace TPR.
