# The Modern Redline

Replication code for a two-stage econometric study of mortgage lending in Delaware,
2018-2024, using the FFIEC Home Mortgage Disclosure Act (HMDA) Loan/Application
Register.

**Author:** Ridhun Gujja, Charter School of Wilmington

**Paper:** [SSRN working paper](https://papers.ssrn.com/sol3/papers.cfm?abstract_id=PLACEHOLDER)
`<- replace PLACEHOLDER with the SSRN abstract ID once the posting is live`

This repository holds the code and the derived outputs only. The manuscript lives on
SSRN, so there is one canonical location for the paper and one for the code.

---

## What the study found

### Stage 1 - tract level (the primary hypothesis)

Loan-level records are aggregated to a census tract-by-year panel of **1,634
tract-years across 307 tracts**. The question: does a higher *investor share* of home
purchase applications in a neighborhood predict a higher *owner-occupant denial rate*?

The primary specification estimates on 1,614 of those tract-years across 293 tracts,
after dropping rows with incomplete covariates.

**No association.** Beta = +0.032 (SE = 0.061), *p* = .600. Twelve specifications
varying lag structure, minimum application count, minimum investor count, weighting
and census boundary vintage give *p* from .188 to .978.

The minimum detectable effect at 80% power is 0.171, roughly five times the observed
estimate. The null is therefore **informative** rather than underpowered: it rules out
large effects instead of merely failing to find one.

### Stage 2 - application level (what the data did show)

The same records rebuilt at the application level, 76,921 applications after an
eleven-step filter ladder, show a large racial disparity in denial.

|               | Black  | White  |
| ------------- | ------ | ------ |
| Applications  | 19,496 | 57,425 |
| Denied        | 3,298  | 5,009  |
| Denial rate   | 16.92% | 8.72%  |

Unadjusted gap 8.19 pp, 95% CI [7.62, 8.77], relative risk 1.94.
Chi-square(1, *N* = 76,921) = 1,014.34, Cramer's *V* = 0.115 (Yates-corrected
1,013.49).

Eight hierarchical linear probability models, standard errors clustered by census
tract (297 clusters):

| Model | Controls added                          | Gap (pp) | SE   |
| ----- | --------------------------------------- | -------- | ---- |
| M1    | Race only                               | +8.19    | 0.66 |
| M2    | + Year fixed effects                    | +8.18    | 0.65 |
| M3    | + Income, loan size, LTV, DTI           | +3.49    | 0.43 |
| M4    | + Loan type, age, sex, co-applicant     | +4.48    | 0.42 |
| M5    | + Tract characteristics                 | +5.07    | 0.44 |
| M6    | + Census tract fixed effects            | +5.17    | 0.43 |
| M7    | + Lender fixed effects                  | +4.18    | 0.36 |
| M8    | + Lender and census tract fixed effects | +4.26    | 0.36 |

All *p* < .001. *n* = 76,921 for M1-M6; *n* = 74,921 for M7-M8, which restrict to
lenders with at least 25 applications. Observable characteristics explain 48% of the
unadjusted gap. Logistic robustness: unadjusted OR 2.13 [1.93, 2.35], adjusted OR
1.89 [1.71, 2.09].

> **Caveat, stated throughout the paper.** Public HMDA contains **no credit score**.
> The residual gap is therefore an **upper bound** on differential treatment, not a
> measurement of it. Any reading of these models has to carry that qualification.

### Secondary tests

A pre-specified family of three, Holm-Bonferroni corrected:

- Year trend in the adjusted gap: +0.13 pp/year (SE 0.18), *t* = +0.73, *p* = .464
- Moderation by investor share: -0.49 pp per 10-point rise, *t* = -0.86, *p* = .392
- Stated denial reasons differ by race: chi-square(8, *N* = 8,152) = 131.06,
  *p* < .001, Cramer's *V* = 0.127

After correction the denial-reason test survives; the other two do not (both
*p* = .783). The single primary test is reported uncorrected.

---

## Obtaining the data

The raw HMDA files are **not in this repository**. They are public, freely
redownloadable, and roughly 178 MB in total.

**Source:** FFIEC HMDA Data Browser, https://ffiec.cfpb.gov/data-browser
**Original download:** October 4, 2026
**Scope:** Delaware, 2018-2024, seven annual files, 464,579 records, 99 fields

Download one Loan/Application Register CSV per year for Delaware and place all seven
in the repository root.

### Filenames the scripts expect

The two scripts that read the raw registers do **not** accept the same patterns, so
this matters:

| Script         | Accepted filename patterns                                                      |
| -------------- | ------------------------------------------------------------------------------- |
| `hmda.py`      | `state_DE*.csv` **only**                                                        |
| `loanlevel.py` | `state_DE*.csv`, `20[0-9][0-9].csv`, `hmda_DE_*.csv`, `*DE*20[0-9][0-9]*.csv`   |

The original files were named `state_DE.csv`, `state_DE (1).csv` ... `state_DE (6).csv`
as the browser delivered them. **Name your downloads to match `state_DE*.csv`** and
both scripts will find them. If you name them `2018.csv` ... `2024.csv`, `loanlevel.py`
works but `hmda.py` finds nothing and builds an empty panel.

The year of each record is read from the `activity_year` column inside the file, not
from the filename, so the ordering of the `(1)` ... `(6)` suffixes does not matter.

---

## Pipeline

Four scripts, run from the repository root, in this order. Each writes to disk, so the
analysis regenerates from the raw files with no manual steps.

```bash
python3 -m venv hmda_env
./hmda_env/bin/python -m pip install -r requirements.txt

./hmda_env/bin/python hmda.py .           # 1. build the tract-year panel
./hmda_env/bin/python run_analysis.py     # 2. Stage 1 models
./hmda_env/bin/python loanlevel.py .      # 3. Stage 2 models
./hmda_env/bin/python figures_apa.py .    # 4. figures
```

| # | Script           | Reads                          | Writes                                                               |
| - | ---------------- | ------------------------------ | -------------------------------------------------------------------- |
| 1 | `hmda.py`        | raw annual HMDA CSVs           | `hmda_output/tract_year_panel.csv`, `panel_sample.csv`, `filtering_log.txt` |
| 2 | `run_analysis.py`| the panel                      | `model_results.csv`, `analysis_output.txt`, `gap_by_year.csv`, `supplementary_output.txt` |
| 3 | `loanlevel.py`   | raw annual HMDA CSVs           | `loanlevel_output/table_*.csv`, `loanlevel_output/loanlevel_output.txt` |
| 4 | `figures_apa.py` | the panel + `loanlevel_output/`| `figures/*.png`                                                      |

`run_analysis.py` resolves `model_results.csv` relative to the working directory, so
run it from the repository root. It takes an optional path to the panel as its first
argument.

`loanlevel.py` reads the raw registers directly rather than the panel, because the
application-level models need per-application fields the panel aggregates away.

### Figures

`figures_apa.py` writes filenames matching the paper's figure numbers:

```
fig1_investor_share.png        investor share by year
fig2_denial_by_race.png        denial rate by race by year
fig3_specification_curve.png   race coefficient across M1-M8
fig4_investor_vs_denial.png    investor share vs denial rate (tract-years)
fig5_gap_by_year.png           unadjusted and adjusted gap by year
fig6_denial_reasons.png        stated denial reason by race
figE1_terciles.png             denial rate by investor-share tercile (appendix)
```

---

## Methodological notes

The parts a reader would most want to verify:

- **Two-way fixed-effect absorption** by alternating projections (Gauss-Seidel),
  written by hand in `loanlevel.py` (`absorb`).
- **Cluster-robust (CR1) standard errors**, also hand-written (`ols_cluster`),
  validated against `statsmodels` to six decimal places on both coefficients and
  standard errors.
- **Origination-only variables are deliberately excluded** from the control set:
  interest rate, rate spread, total loan costs, loan term. Conditioning on them would
  be conditioning on the outcome and would bias the race coefficient.
- **Investor share is computed before the sample filters are applied**, because the
  filters restrict to owner-occupants and would otherwise zero out the numerator.
- **Minimum detectable effect** computed at 80% power, so the null can be reported as
  informative rather than merely undetected.
- **Holm-Bonferroni correction** applied to the pre-specified family of three secondary
  tests; the single primary test is reported uncorrected.
- HMDA debt-to-income and loan-to-value arrive in bands, and are exempt for some small
  institutions. Those are modelled as their own categories rather than dropped.

---

## Committed outputs

Derived outputs are small and are included so results can be checked without
rebuilding from 178 MB of raw data:

- `hmda_output/tract_year_panel.csv` - the Stage 1 panel, 1,634 rows
- `model_results.csv` - the twelve Stage 1 specifications
- `analysis_output.txt` - Stage 1 transcript
- `gap_by_year.csv`, `supplementary_output.txt` - Stage 1 secondary analyses, including
  the minimum-detectable-effect calculation
- `loanlevel_output/table_*.csv` - seven Stage 2 summary tables
- `loanlevel_output/loanlevel_output.txt` - full Stage 2 transcript
- `figures/*.png` - the seven figures

### Two provenance notes

**The Stage 1 outputs were regenerated.** All four outputs of `run_analysis.py` were
missing from the working folder when this repository was assembled, so step 2 was
re-run to produce them. Nothing was overwritten, as all four were absent beforehand.
The regenerated result reproduces the published paper exactly:

| Quantity                  | Regenerated  | Paper        |
| ------------------------- | ------------ | ------------ |
| Beta, investor share      | +0.03196     | +0.032       |
| SE                        | 0.06099      | 0.061        |
| *p*                       | .6003        | .600         |
| Specifications            | 12           | 12           |
| *p* range across specs    | .188 - .978  | .188 - .978  |
| Minimum detectable effect | 0.17077      | 0.171        |

**`loanlevel_output/loanlevel_output.txt` was produced by an earlier revision of
`loanlevel.py`.** That revision contained a `[13] FIGURES` step which has since been
removed, so the committed transcript carries a `[13] FIGURES` section the current
script will not emit, and three log lines whose wording was later edited. The
difference was verified to be confined to figure drawing and prose: the seven
`table_*.csv` files match the current script's output structure exactly, and every
value in them matches the published paper. No model, filter, or statistic differs.
Re-running step 3 reproduces the numbers and a transcript without the `[13]` block.

---

## License

Everything in this repository is released under the MIT License: the four pipeline
scripts, the derived data files (`tract_year_panel.csv`, the `table_*.csv` summaries,
the output transcript) and the figures. See `LICENSE`.

The underlying HMDA Loan/Application Register is a public United States government
dataset distributed by the FFIEC. It is not redistributed here; see "Obtaining the
data" above.
