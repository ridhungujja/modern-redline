# Running the analysis

This document walks through what is required to reproduce the results, starting from a
fresh clone. It is written for a reader who has not seen the project before, so it begins
with what can be checked without downloading anything at all, and only then moves on to
rebuilding the analysis from the raw registers.

---

## 1. Checking the results without downloading anything

Every derived output is committed to this repository, which means that the reported
numbers can be verified immediately after cloning, without the 178 MB of raw data and
without running any of the scripts.

The eight hierarchical models, which carry the central stage 2 result, are held in a
single table:

```bash
column -s, -t < loanlevel_output/table_models.csv | cut -c1-95
```

The first column names the model, `gap_pp` is the Black-white denial gap in percentage
points, and `se_pp` is its tract-clustered standard error, so the row beginning `M8`
holds the fully adjusted gap of 4.26 percentage points that the paper reports.

The full stage 2 transcript is one readable file of roughly 24 KB, and it reproduces
every test in the order in which it was run:

```bash
less loanlevel_output/loanlevel_output.txt
```

Individual sections can be pulled out by their bracketed number, so the hierarchical
models, which are section 6, are printed by:

```bash
sed -n '/^\[6\]/,/^\[7\]/p' loanlevel_output/loanlevel_output.txt
```

The twelve stage 1 specifications, which together constitute the null result, are in
`model_results.csv`, and the following prints each specification alongside its
coefficient, standard error and *p*-value:

```bash
cut -d, -f1,4,5,7 model_results.csv | column -s, -t
```

The tract-year panel is 276 KB and holds 1,634 rows, one for each tract and year:

```bash
head -3 hmda_output/tract_year_panel.csv
```

The seven figures are in `figures/` as PNG files at 300 dots per inch, and they can be
opened directly, without any of the steps below.

---

## 2. Setting up the environment

The committed outputs were produced with Python 3.14.6, and the five packages that the
four scripts import are pinned in `requirements.txt` to the versions that produced them.
Create a virtual environment and install them:

```bash
python3 -m venv hmda_env
```

```bash
./hmda_env/bin/python -m pip install -r requirements.txt
```

The commands below call `./hmda_env/bin/python` directly rather than activating the
environment, because that makes it unambiguous which interpreter is running, however
activating the environment and calling `python` works equally well.

---

## 3. Obtaining the raw data

The raw files are not in this repository, because they are public, freely
redownloadable, and far too large to commit. They come from the FFIEC HMDA Data Browser
at https://ffiec.cfpb.gov/data-browser, and the seven files used here are the Delaware
Loan/Application Register for each year from 2018 through 2024, which together hold
464,579 records across 99 fields.

Download one file per year, and place all seven in the repository root.

**The naming matters, and it is the single most common way to get an empty result.**
`hmda.py` matches `state_DE*.csv` and nothing else, whereas `loanlevel.py` will also
accept `20[0-9][0-9].csv`, `hmda_DE_*.csv` and `*DE*20[0-9][0-9]*.csv`. If the files are
named `2018.csv` through `2024.csv`, step 3 will run correctly while step 1 silently
finds no files and builds an empty panel. The safe course is to name them so that they
match `state_DE*.csv`, since both scripts accept that pattern. The data browser delivers
them as `state_DE.csv` and `state_DE (1).csv` through `state_DE (6).csv`, which already
satisfies this.

The year of each record is read from the `activity_year` column inside the file rather
than from its name, so the order in which the numbered suffixes happen to fall does not
matter.

---

## 4. Running the four steps

Run these from the repository root, in order. Each step writes its results to disk, so
the analysis rebuilds without any manual intervention in between.

### Step 1, build the tract-year panel

```bash
./hmda_env/bin/python hmda.py .
```

This reads the seven registers, filters to single-family home purchase applications with
a usable census tract, aggregates them by tract and year, and writes
`hmda_output/tract_year_panel.csv` together with a 25-row preview in `panel_sample.csv`
and a record of the filtering in `filtering_log.txt`. The filtering log is worth reading,
because it reports the count dropped at each stage and the per-year totals.

### Step 2, the stage 1 models

```bash
./hmda_env/bin/python run_analysis.py
```

This reads the panel and writes `model_results.csv`, which holds the twelve
specifications, and `analysis_output.txt`, which is the transcript. It also writes
`gap_by_year.csv` and `supplementary_output.txt`, the latter of which contains the power
calculation and the minimum detectable effect. The script resolves these paths relative
to the working directory, so it should be run from the repository root, although it will
accept a path to the panel as its first argument if the panel is somewhere else.

The headline number to look for is the first row of `model_results.csv`, which should
report a coefficient of 0.031955, a standard error of 0.060991 and a *p*-value of 0.600.

### Step 3, the stage 2 models

```bash
./hmda_env/bin/python loanlevel.py .
```

This is the step that produces the racial gap results. It reads the raw registers
directly rather than the panel, because the application-level models need
per-application fields that aggregation removes. It applies an eleven-step filter ladder
down to 76,921 applications, estimates eight hierarchical models with absorbed fixed
effects and clustered standard errors, and writes seven `table_*.csv` files along with
the full transcript, all into `loanlevel_output/`.

This is the most substantial of the four steps, since it reads all seven registers and
estimates models with up to 535 parameters, and it completed in approximately ten seconds
on the Apple silicon Mac used to assemble this repository.

### Step 4, the figures

```bash
./hmda_env/bin/python figures_apa.py .
```

This reads the panel and the `table_*.csv` files written by step 3, and writes the seven
PNG files into `figures/`. It does not re-estimate anything, so it can be run on its own
whenever the figures need regenerating, provided steps 1 and 3 have been run first.

---

## 5. Confirming that you reproduced the published numbers

Because the outputs are committed, git itself is the verification tool, and no separate
comparison script is needed. After re-running any step, ask git what moved:

```bash
git status --short
```

```bash
git diff --stat
```

If the steps have reproduced correctly, the only file that git reports as modified is
`loanlevel_output/loanlevel_output.txt`, and the only differences inside it are the
`Run:` timestamp at the top and the trailing listing of the output directory, neither of
which is a result. This can be confirmed directly:

```bash
git diff loanlevel_output/loanlevel_output.txt
```

Any change to a `table_*.csv` file, to `model_results.csv`, or to a figure means that
something has genuinely diverged, and it should be investigated rather than committed.
When this repository was assembled, step 3 was re-run on the committed data and all seven
tables came back byte for byte identical, so a difference there is a real signal.

To discard the results of a re-run and return to the committed state:

```bash
git checkout -- loanlevel_output/ figures/ hmda_output/
```

---

## 6. Things worth knowing before you start

The two trend tests reported in the paper are not the same test, and the README explains
the distinction under "Two trend tests, which should not be confused". The *p* of .464 in
the body text is the pre-specified interaction estimated on the pooled data, while the
*p* of .342 in the notes to Table 5 and Figure 5 is an unweighted line fitted to seven
yearly estimates, and the README gives a four-line snippet that reproduces the latter
from the committed table.

Public HMDA contains no credit score, which is the governing limitation of the stage 2
results, and the residual gap should be read as an upper bound on differential treatment
rather than as a measurement of it.

Steps 3 and 4 overwrite files that are committed, so a re-run will show up in
`git status`, as described above. This is intended, because it is what makes the
verification in section 5 possible, however it does mean that a re-run leaves the working
tree dirty until the changes are either inspected or discarded.
