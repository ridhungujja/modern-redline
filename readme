# The Modern Redline

[![DOI](https://img.shields.io/badge/DOI-10.2139%2Fssrn.7782518-blue)](https://doi.org/10.2139/ssrn.7782518)

Replication code and derived outputs for a two-stage study of mortgage lending in
Delaware between 2018 and 2024, using the Federal Financial Institutions Examination
Council (FFIEC) Home Mortgage Disclosure Act (HMDA) Loan/Application Register.

**Author:** Ridhun Gujja, Charter School of Wilmington

This repository contains the code and the derived outputs. The manuscript is
distributed separately rather than included here, so that there is one canonical
location for the paper and one for the code.

**Paper:** https://doi.org/10.2139/ssrn.7782518 (SSRN Abstract ID 7782518)

> Gujja, R. (2026). *The Modern Redline: Investor Mortgage Activity and Racial
> Disparities in Owner-Occupant Lending Across Delaware Census Tracts.*
> https://doi.org/10.2139/ssrn.7782518

A step-by-step walkthrough is in **[REPLICATION.md](REPLICATION.md)**, which covers
inspecting the committed results without downloading anything, setting up the
environment, obtaining the raw registers, running each of the four steps, and confirming
through git that a re-run reproduces the published numbers.

---

## What the study found

### Stage 1, at the tract level

During stage 1, loan-level records were aggregated by census tract and year, producing
a panel of 1,634 tract-year observations. The question asked at this level was whether a
higher investor share of home purchase applications within a neighborhood was associated
with a higher denial rate among owner-occupant applicants in that same neighborhood.

No such association was found. The estimated coefficient on investor share was +0.032,
with a standard error of 0.061 and a *p*-value of .600. This relationship was checked
again across 12 specifications, which varied the lag structure, the minimum
application count, the minimum investor count, the weighting scheme, and the census
boundary vintage, and all of them yielded the same non-result, with *p*-values ranging
between .188 and .978.

A non-significant result could arise either because the effect is truly not there, or
because the study lacked sufficient power to detect it. To differentiate between the two,
a power calculation was performed. At 80% power the minimum detectable effect was 0.171,
about five times larger than the estimated effect size of 0.032. The study was therefore
well powered to detect an effect much larger than the one measured, and while a large
effect can be ruled out, a very small effect still cannot be ruled out.

Census tract boundaries changed between 2021 and 2022, following the 2020 national
census, so a vintage indicator was recorded for each observation and lagged variables
were suppressed across the boundary change, so that each tract's geographical area
remained identical within a vintage. The committed panel therefore contains 307 distinct
census tract codes in total, of which 226 appear in the 2010-vintage years from 2018 to
2021 and 256 appear in the 2020-vintage years from 2022 to 2024, with 175 codes common
to both. The primary specification is estimated on 1,614 of the 1,634 tract-years, across
293 tracts, once observations with incomplete covariates are dropped.

### Stage 2, at the application level

The same records were then analyzed at the application level, where 76,921 applications
remained after an eleven-step filter ladder. At this level, a large racial disparity in
denial was present.

|               | Black  | White  |
| ------------- | ------ | ------ |
| Applications  | 19,496 | 57,425 |
| Denied        | 3,298  | 5,009  |
| Denial rate   | 16.92% | 8.72%  |

The unadjusted gap was 8.19 percentage points, with a 95% confidence interval of
[7.62, 8.77] and a relative risk of 1.94. A chi-square test of independence on denial
status by applicant race returned chi-square(1, *N* = 76,921) = 1,014.34 with Cramér's
*V* = 0.115, and 1,013.49 under the Yates correction.

Eight hierarchical linear probability models were then estimated, with standard errors
clustered by census tract, which gives 297 clusters.

| Model | Controls added                                  | Gap (pp) | SE   |
| ----- | ----------------------------------------------- | -------- | ---- |
| M1    | Race only                                       | +8.19    | 0.66 |
| M2    | Year fixed effects                              | +8.18    | 0.65 |
| M3    | Income, loan size, loan-to-value, debt-to-income| +3.49    | 0.43 |
| M4    | Loan type, age, sex, co-applicant               | +4.48    | 0.42 |
| M5    | Tract characteristics                           | +5.07    | 0.44 |
| M6    | Census tract fixed effects                      | +5.17    | 0.43 |
| M7    | Lender fixed effects                            | +4.18    | 0.36 |
| M8    | Lender and census tract fixed effects           | +4.26    | 0.36 |

Every one of these gaps was significant at *p* < .001. The sample was 76,921
applications for M1 through M6, and 74,921 for M7 and M8, which restrict the data to
lenders with at least 25 applications. Observable characteristics, including income,
loan size, loan-to-value, debt-to-income, loan type, age, sex, co-applicant status, the
year, the census tract, and the institution, explained 48% of the raw gap. Yet a gap of
4.26 percentage points remained, and this gap persisted even when applicants at the same
institution and in the same census tract were compared. A logistic specification,
estimated as a robustness check, returned an unadjusted odds ratio of 2.13 [1.93, 2.35]
and an adjusted odds ratio of 1.89 [1.71, 2.09].

### The limitation that governs how stage 2 should be read

Credit score is not observed, because public HMDA data does not include credit score or
credit history, which are among the strongest legitimate predictors of denial. This is
the single most important limitation of the study. The 4.26-point residual is therefore
an upper bound on differential treatment, and it cannot be interpreted as a measurement
of discrimination. To the extent that Black and White applicants in this sample have
different credit histories, part of the residual gap would be attributable to a variable
this dataset does not contain.

### Secondary tests

Three secondary tests were specified in advance as a family, and Holm-Bonferroni
adjusted *p*-values are reported for them:

- The year trend in the adjusted gap was +0.13 pp per year (SE 0.18), *t* = +0.73,
  *p* = .464
- Moderation by investor share was -0.49 pp per ten-point rise in investor share,
  *t* = -0.86, *p* = .392
- Stated denial reasons differed by applicant race, chi-square(8, *N* = 8,152) = 131.06,
  *p* < .001, Cramér's *V* = 0.127

After correction, the denial-reason test remained significant, with an adjusted *p* of
< .001, while the year-trend test and the investor-moderation test did not, both
with an adjusted *p* of .783. The single primary test is reported uncorrected, because
it does not belong to this family.

---

## Obtaining the data

The raw HMDA files are not included in this repository. They are public, freely
redownloadable, and roughly 178 MB in total.

**Source:** FFIEC HMDA Data Browser, https://ffiec.cfpb.gov/data-browser
**Original download:** October 4, 2026
**Scope:** Delaware, 2018 to 2024, seven annual files, 464,579 records, 99 fields

Download one Loan/Application Register CSV per year for Delaware, and place all seven in
the repository root.

### Filenames the scripts expect

The two scripts that read the raw registers do not accept the same filename patterns, so
this distinction matters:

| Script         | Accepted filename patterns                                                    |
| -------------- | ----------------------------------------------------------------------------- |
| `hmda.py`      | `state_DE*.csv` only                                                          |
| `loanlevel.py` | `state_DE*.csv`, `20[0-9][0-9].csv`, `hmda_DE_*.csv`, `*DE*20[0-9][0-9]*.csv` |

The original files were named `state_DE.csv` and `state_DE (1).csv` through
`state_DE (6).csv`, as the data browser delivered them. Name your downloads to match
`state_DE*.csv` and both scripts will find them. If they are named `2018.csv` through
`2024.csv` instead, `loanlevel.py` will still work, but `hmda.py` will find no files at
all and will build an empty panel.

The year of each record is read from the `activity_year` column inside the file rather
than from the filename, so the order in which the `(1)` through `(6)` suffixes fall does
not matter.

---

## Pipeline

There are four scripts, which are run from the repository root in the following order.
Each one writes its results to disk, so the analysis regenerates from the raw files
without any manual steps in between. [REPLICATION.md](REPLICATION.md) takes each step in
turn and describes what to look at once it has run.

```bash
python3 -m venv hmda_env
./hmda_env/bin/python -m pip install -r requirements.txt

./hmda_env/bin/python hmda.py .           # 1. build the tract-year panel
./hmda_env/bin/python run_analysis.py     # 2. stage 1 models
./hmda_env/bin/python loanlevel.py .      # 3. stage 2 models
./hmda_env/bin/python figures_apa.py .    # 4. figures
```

| # | Script            | Reads                           | Writes                                                                                   |
| - | ----------------- | ------------------------------- | ---------------------------------------------------------------------------------------- |
| 1 | `hmda.py`         | raw annual HMDA CSVs            | `hmda_output/tract_year_panel.csv`, `panel_sample.csv`, `filtering_log.txt`               |
| 2 | `run_analysis.py` | the panel                       | `model_results.csv`, `analysis_output.txt`, `gap_by_year.csv`, `supplementary_output.txt` |
| 3 | `loanlevel.py`    | raw annual HMDA CSVs            | `loanlevel_output/table_*.csv`, `loanlevel_output/loanlevel_output.txt`                   |
| 4 | `figures_apa.py`  | the panel and `loanlevel_output/` | `figures/*.png`                                                                        |

The four outputs listed for `run_analysis.py` were confirmed by running the script and
listing what appeared, rather than taken from documentation. `model_results.csv` and
`analysis_output.txt` are written at lines 212 and 213, and `gap_by_year.csv` and
`supplementary_output.txt` at lines 275 and 324. The script writes nothing else, and in
particular it writes no figures.

`run_analysis.py` resolves `model_results.csv` relative to the working directory, so it
should be run from the repository root. It accepts an optional path to the panel as its
first argument.

`loanlevel.py` reads the raw registers directly rather than reading the panel, because
the application-level models require per-application fields that the panel aggregates
away.

### Figures

`figures_apa.py` writes filenames that match the figure numbers used in the paper:

```
fig1_investor_share.png        investor share by year
fig2_denial_by_race.png        denial rate by race by year
fig3_specification_curve.png   race coefficient across M1 to M8
fig4_investor_vs_denial.png    investor share against denial rate, by tract-year
fig5_gap_by_year.png           unadjusted and adjusted gap by year
fig6_denial_reasons.png        stated denial reason by race
figA1_terciles.png             denial rate by investor-share tercile, appendix
```

---

## Methodological notes

These are the choices a reader would most reasonably want to check, and the reasoning
behind each one:

- Two-way fixed effects are absorbed by alternating projections, following a
  Gauss-Seidel scheme, which is implemented by hand in `loanlevel.py` as `absorb`.
- Cluster-robust standard errors of the CR1 form are also implemented by hand, as
  `ols_cluster`, and they were validated against `statsmodels` to six decimal places on
  both the coefficients and the standard errors.
- Unlike other studies, variables relating to originated loans, such as the interest
  rate, the rate spread, the total loan costs, and the loan term, were excluded from the
  control set, because these variables condition on the outcome and would therefore bias
  the estimated race coefficient.
- Investor share is computed before the sample filters are applied, because those filters
  restrict the sample to owner-occupants, and applying them first would zero out the
  numerator of the share.
- A minimum detectable effect was computed at 80% power, so that a null result could be
  reported as informative rather than merely undetected.
- A Holm-Bonferroni correction was applied to the pre-specified family of three secondary
  tests, while the single primary test is reported uncorrected.
- Debt-to-income and loan-to-value are reported in bands in HMDA, and are exempt for some
  smaller institutions, so they are modelled as categories of their own rather than being
  dropped.

---

## Committed outputs

The derived outputs are small, and they are included so that the results can be checked
without first rebuilding the panel from 178 MB of raw data:

- `hmda_output/tract_year_panel.csv`, the stage 1 panel, 1,634 rows
- `model_results.csv`, the 12 stage 1 specifications
- `analysis_output.txt`, the stage 1 transcript
- `gap_by_year.csv` and `supplementary_output.txt`, the stage 1 secondary analyses,
  including the minimum detectable effect calculation
- `loanlevel_output/table_*.csv`, the seven stage 2 summary tables
- `loanlevel_output/loanlevel_output.txt`, the full stage 2 transcript
- `figures/*.png`, the seven figures

### A note on provenance

Both stages were run again when this repository was assembled, and both reproduced the
published results.

All four outputs of `run_analysis.py` were missing from the working folder, so step 2 was
run again in order to produce them. Nothing was overwritten in the process, because all
four files were absent beforehand. The regenerated result reproduces the published one:

| Quantity                          | Regenerated | Paper       |
| --------------------------------- | ----------- | ----------- |
| Coefficient on investor share     | +0.03196    | +0.032      |
| Standard error                    | 0.06099     | 0.061       |
| *p*-value                         | .6003       | .600        |
| Specifications                    | 12          | 12          |
| Range of *p* across specifications| .188 to .978| .188 to .978|
| Minimum detectable effect         | 0.17077     | 0.171       |

Step 3 was then run again as well, because the stage 2 transcript on disk had been
produced by an earlier revision of `loanlevel.py` that still contained a figure-drawing
step. All seven `table_*.csv` files came back byte for byte identical to the versions
they replaced, and the transcript committed here is therefore the one the current script
produces, rather than an older one carrying a section the script no longer emits. Across
the whole of stage 2, no model, filter, or statistic changed.

---

## License

Everything in this repository is released under the MIT License, which covers the four
pipeline scripts, the derived data files, and the figures. See `LICENSE`.

The underlying HMDA Loan/Application Register is a public United States government
dataset distributed by the FFIEC. It is not redistributed here, and the section on
obtaining the data describes how to download it.
