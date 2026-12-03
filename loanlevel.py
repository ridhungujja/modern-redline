#!/usr/bin/env python3
"""
Loan-level analysis of the Black-white mortgage denial gap in Delaware,
2018-2024, using the FFIEC HMDA Loan/Application Register.

Motivation
----------
Tract-year aggregates show a raw racial disparity in owner-occupant denial
rates but cannot distinguish it from compositional differences in income,
loan size, down payment, or debt burden. This analysis is conducted at the
application level, where each of those variables is observed directly.

Two additional questions are addressed that tract-year aggregates cannot
answer:
  (a) whether the gap persists within a census tract (tract fixed effects),
      separating neighborhood-level denial propensity from a within-
      neighborhood difference between applicants;
  (b) whether the gap persists within a lending institution (lender fixed
      effects), separating applicant sorting into stricter lenders from
      differential treatment by the same lender.

Pre-specified hypotheses
------------------------
H1 (primary)   The Black-white denial gap exceeds zero after controlling for
               observable borrower, loan, and neighborhood characteristics.
H2 (secondary) The adjusted gap widened between 2018 and 2024.
H3 (secondary) The adjusted gap is larger in tract-years with a higher
               investor-loan share.
H4 (secondary) Stated reasons for denial differ by applicant race.

H2-H4 constitute a family of three secondary tests; Holm-Bonferroni adjusted
p-values are reported alongside raw values. H1 is a single pre-specified
primary test and is reported uncorrected.

Control set
-----------
Variables observed only for originated loans (interest_rate, rate_spread,
total_loan_costs, loan_term, and related fields) are excluded as controls.
Conditioning on them would amount to conditioning on the outcome and would
bias the race coefficient. Only information available at application time
is used.

Limitation
----------
Public HMDA data does not include credit score, so credit history is
unobserved. The residual gap estimated here is an upper bound on differential
treatment and cannot be interpreted as a measure of it. What the design does
establish is the share of the gap that survives adjustment for every
characteristic HMDA records, including same-tract and same-lender comparison.

Usage
-----
    python3 loanlevel.py [folder-with-state_DE*.csv]

Defaults to the working directory. Output is written to ./loanlevel_output/
"""

import os
import re
import sys
import glob
import time
import warnings

warnings.filterwarnings("ignore")

import numpy as np
import pandas as pd
from scipy import stats

try:
    import statsmodels.api as sm
except ImportError:
    sys.exit("statsmodels not installed.  Run:  pip install statsmodels")

# ----------------------------------------------------------------------
# SETUP
# ----------------------------------------------------------------------
SRC = os.path.abspath(sys.argv[1]) if len(sys.argv) > 1 else os.getcwd()
OUT = os.path.join(SRC, "loanlevel_output")
os.makedirs(OUT, exist_ok=True)

L = []


def log(m=""):
    print(m)
    L.append(str(m))


def rule(c="-"):
    log(c * 78)


def head(t):
    log()
    log()
    rule("=")
    log(t)
    rule("=")


def flush():
    with open(os.path.join(OUT, "loanlevel_output.txt"), "w") as f:
        f.write("\n".join(L))


head("LOAN-LEVEL ANALYSIS OF THE BLACK-WHITE MORTGAGE DENIAL GAP")
log("Delaware, 2018-2024.  Source: FFIEC HMDA Loan/Application Register.")
log("Run: " + time.strftime("%Y-%m-%d %H:%M:%S"))
log("Folder: " + SRC)

# ----------------------------------------------------------------------
# STEP 1 -- LOAD
# ----------------------------------------------------------------------
head("[1]  LOAD AND COLUMN AUDIT")

WANTED = [
    # identifiers
    "activity_year", "lei", "county_code", "census_tract",
    # property / dwelling
    "derived_dwelling_category", "construction_method", "total_units",
    "occupancy_type", "loan_purpose", "action_taken",
    # applicant
    "derived_race", "derived_ethnicity", "derived_sex",
    "applicant_sex", "co_applicant_sex", "applicant_age",
    # financials known at application
    "income", "loan_amount", "property_value",
    "debt_to_income_ratio", "loan_to_value_ratio", "combined_loan_to_value_ratio",
    # loan structure known at application
    "loan_type", "lien_status", "preapproval",
    "business_or_commercial_purpose", "reverse_mortgage",
    "open_end_line_of_credit",
    # denial reasons
    "denial_reason_1", "denial_reason_2", "denial_reason_3", "denial_reason_4",
    # tract covariates
    "tract_minority_population_percent", "tract_to_msa_income_percentage",
    "tract_median_age_of_housing_units", "tract_population",
    "tract_owner_occupied_units",
]

PATTERNS = ["state_DE*.csv", "20[0-9][0-9].csv", "hmda_DE_*.csv", "*DE*20[0-9][0-9]*.csv"]
files = []
for pat in PATTERNS:
    files = sorted(glob.glob(os.path.join(SRC, pat)))
    if files:
        break
if not files:
    sys.exit("No HMDA CSV files found in " + SRC +
             "\nLooked for: " + ", ".join(PATTERNS))

log("Found %d CSV files:" % len(files))
for f in files:
    log("  %-28s %7.1f MB" % (os.path.basename(f), os.path.getsize(f) / 1e6))

frames = []
missing_report = {}

for f in files:
    # Read the header first so only columns present in that year are requested
    hdr = pd.read_csv(f, nrows=0)
    hdr.columns = [c.strip().replace("-", "_") for c in hdr.columns]
    have = [c for c in WANTED if c in hdr.columns]
    gone = [c for c in WANTED if c not in hdr.columns]

    raw = pd.read_csv(f, low_memory=False)
    raw.columns = [c.strip().replace("-", "_") for c in raw.columns]
    d = raw[have].copy()
    del raw

    if "activity_year" in d.columns and d["activity_year"].notna().any():
        yr = int(d["activity_year"].dropna().iloc[0])
    else:
        digits = "".join(ch for ch in os.path.basename(f) if ch.isdigit())
        m = re.search(r"20[0-9]{2}", digits)
        yr = int(m.group(0)) if m else 0
    d["activity_year"] = yr
    missing_report[yr] = gone
    frames.append(d)

df = pd.concat(frames, ignore_index=True)
del frames

log("\nCombined raw rows: {:,}".format(len(df)))

log("\nColumns requested but absent, by year:")
anymissing = False
for y in sorted(missing_report):
    if missing_report[y]:
        anymissing = True
        log("  %d: %s" % (y, ", ".join(missing_report[y])))
if not anymissing:
    log("  (none -- every column was found in every year)")
else:
    log("\n  Models depending on an absent column are reported as skipped")
    log("  rather than silently dropped.")

HAS = set(df.columns)
flush()


def catcol(s, missing="NA"):
    """
    Coerce any column to clean string categories, with missing values given
    their own explicit level.

    This exists because pandas 3.x `astype(str)` preserves NaN as a float
    under the new string dtype, so naive .astype(str).str.strip() leaves
    floats mixed into a supposedly string column. Everything categorical in
    this script goes through here.
    """
    out = pd.Series(s).astype(object)
    out = out.where(out.notna(), missing)
    out = out.map(lambda v: str(v).strip())
    return out.replace({"": missing, "nan": missing, "NaN": missing,
                        "None": missing, "<NA>": missing})


def pval(t):
    """
    Two-sided normal p-value computed with the survival function.

    2*(1 - cdf(|t|)) underflows to exactly 0 once |t| exceeds about 8,
    because 1 - cdf loses all precision there. stats.norm.sf is accurate
    far into the tail, so a t of 24 reports 1e-129 instead of 0.
    """
    return float(2 * stats.norm.sf(abs(t))) if np.isfinite(t) else float("nan")


def pfmt(v):
    """Format a p-value for a table cell."""
    if not np.isfinite(v):
        return "n/a"
    if v < 1e-300:
        return "<1e-300"
    return "%.4g" % v


def numcol(s):
    """Coerce to float, non-numeric and missing both becoming NaN."""
    return pd.to_numeric(pd.Series(s), errors="coerce").astype(float)

# ----------------------------------------------------------------------
# STEP 2 -- SAMPLE CONSTRUCTION
# ----------------------------------------------------------------------
head("[2]  SAMPLE CONSTRUCTION -- FILTER LADDER")
log("Record counts at each filtering step.")
log()
log("%-56s%11s%11s" % ("Step", "Remaining", "Dropped"))
rule()

ladder = []


def step(name, mask):
    global df
    n0 = len(df)
    df = df[mask].copy()
    n1 = len(df)
    log("%-56s%11s%11s" % (name, "{:,}".format(n1), "-{:,}".format(n0 - n1)))
    ladder.append(dict(step=name, remaining=n1, dropped=n0 - n1))


log("%-56s%11s%11s" % ("0. Raw HMDA records, Delaware, 2018-2024", "{:,}".format(len(df)), ""))
ladder.append(dict(step="0. Raw HMDA records", remaining=len(df), dropped=0))

step("1. Home purchase only (loan_purpose = 1)", df["loan_purpose"] == 1)

if "derived_dwelling_category" in HAS:
    step("2. Single-family 1-4 unit site-built",
         catcol(df["derived_dwelling_category"])
           .str.contains("Single Family", case=False, na=False))

step("3. Owner-occupant / principal residence (occupancy = 1)",
     df["occupancy_type"] == 1)

if "reverse_mortgage" in HAS:
    step("4. Exclude reverse mortgages", df["reverse_mortgage"] != 1)

if "open_end_line_of_credit" in HAS:
    step("5. Exclude open-end lines of credit", df["open_end_line_of_credit"] != 1)

step("6. Decisioned applications only (action 1, 2, or 3)",
     df["action_taken"].isin([1, 2, 3]))

step("7. Has a census tract", df["census_tract"].notna())

# --- race definition -------------------------------------------------
# Build these as columns so they survive every subsequent row filter.
df["_race"] = catcol(df["derived_race"])
df["_eth"] = (catcol(df["derived_ethnicity"]) if "derived_ethnicity" in HAS
              else "Not Hispanic or Latino")
df["_black"] = df["_race"].str.lower().eq("black or african american")
df["_white"] = df["_race"].str.lower().eq("white")

log()
log("   Race categories present before filtering (top 8):")
for v, c in df["_race"].value_counts().head(8).items():
    log("     %-42s %s" % (v[:42], "{:,}".format(c)))
log()
log("%-56s%11s%11s" % ("Step", "Remaining", "Dropped"))

step("8. Applicant race is Black or White (single-race only)",
     df["_black"] | df["_white"])

step("9. Non-Hispanic (ethnicity held constant)",
     df["_eth"].str.contains("Not Hispanic", case=False, na=False))

# --- financials ------------------------------------------------------
step("10. Income reported and positive", numcol(df["income"]) > 0)

step("11. Loan amount reported and positive",
     numcol(df["loan_amount"]) > 0)

log()
log("FINAL ANALYSIS SAMPLE: {:,} applications".format(len(df)))
pd.DataFrame(ladder).to_csv(os.path.join(OUT, "table_filter_ladder.csv"), index=False)

if len(df) < 5000:
    log("\nWARNING: sample is much smaller than expected (~114,000).")
    log("Check the filter ladder above for the step that cut too much.")

flush()

# ----------------------------------------------------------------------
# STEP 3 -- VARIABLE CONSTRUCTION
# ----------------------------------------------------------------------
head("[3]  VARIABLE CONSTRUCTION")

df["census_tract"] = catcol(df["census_tract"]).str.replace(
    r"\.0$", "", regex=True)
df["black"] = df["_black"].astype(float)
df["denied"] = (df["action_taken"] == 3).astype(float)
df["year"] = df["activity_year"].astype(int)


def num(c):
    return numcol(df[c])


df["income_k"] = num("income")
df["loan_amt"] = num("loan_amount")
df["log_income"] = np.log(df["income_k"].clip(lower=1))
df["log_loan"] = np.log(df["loan_amt"].clip(lower=1))

# loan-to-income ratio: the single most important affordability measure here
df["lti"] = df["loan_amt"] / (df["income_k"] * 1000.0)
df["lti"] = df["lti"].clip(upper=df["lti"].quantile(0.995))

# loan-to-value
if "loan_to_value_ratio" in HAS:
    ltv = num("loan_to_value_ratio")
else:
    ltv = pd.Series(np.nan, index=df.index)
if "property_value" in HAS:
    pv = num("property_value")
    ltv = ltv.fillna(df["loan_amt"] / pv * 100.0)
ltv = ltv.where((ltv > 0) & (ltv < 250))
df["ltv"] = ltv.fillna(ltv.median())
df["ltv_missing"] = ltv.isna().astype(float)

# debt-to-income: HMDA reports this as mixed bins and integers. Keep it
# categorical so no functional form is assumed, with missing as its own level.
if "debt_to_income_ratio" in HAS:
    dti = catcol(df["debt_to_income_ratio"], missing="NA_missing")
    dti = dti.replace({"Exempt": "NA_exempt", "1111": "NA_exempt"})

    def dti_bin(v):
        v = str(v).strip()
        if v.startswith("NA_"):
            return v
        try:
            x = float(v.replace("%", ""))
        except ValueError:
            return v           # keep the literal bin label, e.g. "20%-<30%"
        if x < 20:
            return "a_<20"
        if x < 30:
            return "b_20-30"
        if x < 36:
            return "c_30-36"
        if x < 43:
            return "d_36-43"
        if x < 50:
            return "e_43-50"
        if x <= 60:
            return "f_50-60"
        return "g_>60"

    raw_map = {"<20%": "a_<20", "20%-<30%": "b_20-30", "30%-<36%": "c_30-36",
               "50%-60%": "f_50-60", ">60%": "g_>60"}
    df["dti_cat"] = dti.map(lambda v: raw_map.get(v, dti_bin(v)))
else:
    df["dti_cat"] = "NA_missing"

# applicant / loan characteristics known at application
for newc, oldc in [("age_cat", "applicant_age"),
                   ("sex_cat", "applicant_sex"),
                   ("ltype_cat", "loan_type"),
                   ("lien_cat", "lien_status"),
                   ("preapp_cat", "preapproval"),
                   ("biz_cat", "business_or_commercial_purpose"),
                   ("units_cat", "total_units"),
                   ("constr_cat", "construction_method")]:
    df[newc] = catcol(df[oldc]) if oldc in HAS else "NA"

if "co_applicant_sex" in HAS:
    # HMDA code 5 = "no co-applicant"
    df["coapp"] = (~catcol(df["co_applicant_sex"]).str.replace(
        r"\.0$", "", regex=True).eq("5")).astype(float)
else:
    df["coapp"] = 0.0

df["year_cat"] = df["year"].astype(str)

# tract covariates
for c in ["tract_minority_population_percent", "tract_to_msa_income_percentage",
          "tract_median_age_of_housing_units"]:
    if c in HAS:
        v = num(c)
        df[c + "_f"] = v.fillna(v.median())
    else:
        df[c + "_f"] = 0.0

TRACTVARS = [c + "_f" for c in
             ["tract_minority_population_percent",
              "tract_to_msa_income_percentage",
              "tract_median_age_of_housing_units"]]

log("Outcome:   denied = 1 if action_taken == 3, else 0")
log("Treatment: black  = 1 if derived_race == 'Black or African American'")
log()
log("Control blocks:")
log("  A  borrower financials  log_income, log_loan, lti, ltv (+missing), dti bins")
log("  B  loan & applicant     loan type, lien, preapproval, age, sex,")
log("                          co-applicant, units, construction, business purpose")
log("  C  neighborhood traits  tract minority %, tract/MSA income %, housing age")
log("  D  year fixed effects")
log("  E  census tract fixed effects  (absorbs block C and all time-invariant")
log("                                  tract characteristics)")
log("  F  lender fixed effects (LEI)  (within-institution comparison)")
log()
log("Excluded as controls: interest_rate, rate_spread, total_loan_costs,")
log("loan_term, and other fields populated only for originated loans.")
log("Conditioning on them would constitute conditioning on the outcome.")
flush()

# ----------------------------------------------------------------------
# STEP 4 -- DESCRIPTIVES
# ----------------------------------------------------------------------
head("[4]  DESCRIPTIVE STATISTICS BY APPLICANT RACE")

B = df[df.black == 1]
W = df[df.black == 0]


def mrow(label, fmt, fn):
    log("%-40s%18s%18s" % (label, fmt % fn(B), fmt % fn(W)))


log("%-40s%18s%18s" % ("", "Black", "White"))
rule()
log("%-40s%18s%18s" % ("Applications", "{:,}".format(len(B)), "{:,}".format(len(W))))
log("%-40s%18s%18s" % ("Denied", "{:,}".format(int(B.denied.sum())),
                       "{:,}".format(int(W.denied.sum()))))
log("%-40s%18.4f%18.4f" % ("Denial rate", B.denied.mean(), W.denied.mean()))
rule()
mrow("Median applicant income ($000)", "%18.1f", lambda x: x.income_k.median())
mrow("Median loan amount ($)", "%18.0f", lambda x: x.loan_amt.median())
mrow("Median loan-to-income ratio", "%18.2f", lambda x: x.lti.median())
mrow("Median loan-to-value ratio (%)", "%18.1f", lambda x: x.ltv.median())
mrow("Share with a co-applicant", "%18.3f", lambda x: x.coapp.mean())
mrow("Tract minority population (%)", "%18.1f",
     lambda x: x["tract_minority_population_percent_f"].median())
mrow("Tract income as % of MSA", "%18.1f",
     lambda x: x["tract_to_msa_income_percentage_f"].median())
rule()
log()
log("The two groups differ on several of these measures, motivating the")
log("adjusted models that follow.")

def dstats(x):
    row = [len(x), x.denied.sum(), x.denied.mean(), x.income_k.median(),
           x.loan_amt.median(), x.lti.median(), x.ltv.median(), x.coapp.mean(),
           x["tract_minority_population_percent_f"].median(),
           x["tract_to_msa_income_percentage_f"].median()]
    if "loan_type" in HAS:
        lt = catcol(x["loan_type"]).str.replace(r"\.0$", "", regex=True)
        for code in ["1", "2", "3", "4"]:
            row.append(lt.eq(code).mean() * 100)
    return row


idx = ["n", "denials", "denial_rate", "median_income_k", "median_loan_amt",
       "median_lti", "median_ltv", "share_coapplicant",
       "median_tract_minority_pct", "median_tract_income_pct_msa"]
if "loan_type" in HAS:
    idx += ["pct_conventional", "pct_fha", "pct_va", "pct_usda"]

desc = pd.DataFrame({"black": dstats(B), "white": dstats(W)}, index=idx)
desc.to_csv(os.path.join(OUT, "table_descriptives.csv"))

# loan type composition -- FHA vs conventional matters a lot
if "loan_type" in HAS:
    log()
    log("Loan type composition (row % within race):")
    names = {"1": "Conventional", "2": "FHA", "3": "VA", "4": "USDA/RHS"}
    ct = pd.crosstab(df.black, df.ltype_cat, normalize="index") * 100
    log("%-14s" % "" + "".join("%14s" % names.get(c, c) for c in ct.columns))
    for i, lab in [(1.0, "Black"), (0.0, "White")]:
        if i in ct.index:
            log("%-14s" % lab + "".join("%14.1f" % ct.loc[i, c] for c in ct.columns))

flush()

# ----------------------------------------------------------------------
# STEP 5 -- RAW DISPARITY (reproduces the panel result at loan level)
# ----------------------------------------------------------------------
head("[5]  RAW DISPARITY -- CHI-SQUARE TEST OF INDEPENDENCE")
log("H0: denial is independent of applicant race.")

obs = np.array([[B.denied.sum(), len(B) - B.denied.sum()],
                [W.denied.sum(), len(W) - W.denied.sum()]], dtype=float)
chi2, p_chi, dof, _ = stats.chi2_contingency(obs)
N = obs.sum()
V = np.sqrt(chi2 / N)

pb, pw = B.denied.mean(), W.denied.mean()
gap_raw = pb - pw
rr = pb / pw
se_gap = np.sqrt(pb * (1 - pb) / len(B) + pw * (1 - pw) / len(W))

log()
log("chi2 = %.2f   df = %d   p = %.4g   N = %s" % (chi2, dof, p_chi, "{:,}".format(int(N))))
log("Cramer's V = %.4f" % V)
log()
log("Black denial rate  = %.4f" % pb)
log("White denial rate  = %.4f" % pw)
log("Raw gap            = %+.4f  (%+.2f percentage points)" % (gap_raw, gap_raw * 100))
log("95%% CI for the gap = [%+.4f, %+.4f]" % (gap_raw - 1.96 * se_gap, gap_raw + 1.96 * se_gap))
log("Relative risk      = %.3f x" % rr)
log()
log("DECISION: %s" % ("REJECT the null hypothesis (p < .05)" if p_chi < .05
                      else "FAIL TO REJECT the null hypothesis (p >= .05)"))
flush()

# ----------------------------------------------------------------------
# REGRESSION MACHINERY
# ----------------------------------------------------------------------


def design(data, numeric=(), categorical=(), const=True):
    """Build a float design matrix, dropping one reference level per factor."""
    parts = []
    if const:
        parts.append(pd.Series(1.0, index=data.index, name="const"))
    for c in numeric:
        parts.append(data[c].astype(float).rename(c))
    for c in categorical:
        dd = pd.get_dummies(catcol(data[c]), prefix=c,
                            drop_first=True, dtype=float)
        if dd.shape[1]:
            parts.append(dd)
    X = pd.concat(parts, axis=1)
    keep = [c for c in X.columns if c == "const" or X[c].nunique() > 1]
    return X[keep]


def absorb(y, X, groups, tol=1e-9, maxiter=200):
    """
    Within-transform y and X by one or more grouping variables
    (alternating projections / Gauss-Seidel for multi-way fixed effects).
    Returns demeaned y, X, and the rank of the absorbed fixed-effect space.
    """
    y = y.astype(float).copy()
    X = X.astype(float).copy()
    if not groups:
        return y, X, 0
    gs = [g.loc[y.index] for g in groups]
    if len(gs) == 1:
        y = y - y.groupby(gs[0]).transform("mean")
        X = X - X.groupby(gs[0]).transform("mean")
        rank = gs[0].nunique()
    else:
        for _ in range(maxiter):
            prev = X.to_numpy(copy=True)
            for g in gs:
                y = y - y.groupby(g).transform("mean")
                X = X - X.groupby(g).transform("mean")
            if np.max(np.abs(X.to_numpy() - prev)) < tol:
                break
        rank = sum(g.nunique() for g in gs) - (len(gs) - 1)
    return y, X, rank


def ols_cluster(y, X, cluster, absorbed_rank=0):
    """OLS with cluster-robust (CR1) standard errors."""
    Xv = X.to_numpy(float)
    yv = y.to_numpy(float)
    XtXi = np.linalg.pinv(Xv.T @ Xv)
    b = XtXi @ (Xv.T @ yv)
    e = yv - Xv @ b
    n, k = Xv.shape
    ktot = k + absorbed_rank
    codes, uniq = pd.factorize(cluster.loc[X.index])
    G = len(uniq)
    meat = np.zeros((k, k))
    order = np.argsort(codes, kind="stable")
    cs = codes[order]
    Xo, eo = Xv[order], e[order]
    bounds = np.searchsorted(cs, np.arange(G), side="left").tolist() + [n]
    for i in range(G):
        lo, hi = bounds[i], bounds[i + 1]
        if hi > lo:
            s = Xo[lo:hi].T @ eo[lo:hi]
            meat += np.outer(s, s)
    adj = (G / max(G - 1, 1)) * ((n - 1) / max(n - ktot, 1))
    Vb = XtXi @ meat @ XtXi * adj
    se = np.sqrt(np.clip(np.diag(Vb), 0, None))
    tss = ((yv - yv.mean()) ** 2).sum() if absorbed_rank == 0 else (yv ** 2).sum()
    r2 = 1 - (e ** 2).sum() / tss if tss > 0 else np.nan
    rank_x = np.linalg.matrix_rank(Xv) if k <= 400 else k
    return (pd.Series(b, index=X.columns), pd.Series(se, index=X.columns),
            n, G, r2, k - rank_x)


def lpm(data, label, numeric=(), categorical=(), absorb_groups=(), key="black",
        quiet=False):
    """Linear probability model; the coefficient on `key` is in probability units."""
    sub = data.dropna(subset=[key, "denied"] + list(numeric)).copy()
    use_const = len(absorb_groups) == 0
    X = design(sub, numeric=[key] + list(numeric), categorical=list(categorical),
               const=use_const)
    y = sub["denied"].astype(float)
    groups = [sub[g] for g in absorb_groups]
    y, X, rank = absorb(y, X, groups)
    b, se, n, G, r2, defic = ols_cluster(y, X, sub["census_tract"],
                                         absorbed_rank=rank)
    est, s = b[key], se[key]
    t = est / s if s > 0 else np.nan
    p = pval(t)
    row = dict(model=label, n=n, clusters=G, k=X.shape[1] + rank,
               gap_pp=est * 100, se_pp=s * 100,
               lo_pp=(est - 1.96 * s) * 100, hi_pp=(est + 1.96 * s) * 100,
               t=t, p=p, r2=r2)
    if not quiet:
        log()
        log(label)
        log("  n = %s applications   clusters (tracts) = %s   parameters = %s"
            % ("{:,}".format(n), "{:,}".format(G), "{:,}".format(row["k"])))
        log("  Black-white gap = %+.3f pp   SE = %.3f pp   t = %+.2f   p = %s"
            % (row["gap_pp"], row["se_pp"], t, pfmt(p)))
        log("  95%% CI = [%+.3f, %+.3f] pp" % (row["lo_pp"], row["hi_pp"]))
        log("  within R2 = %.4f" % r2)
        log("  --> %s" % ("REJECT null (p < .05)" if p < .05
                          else "FAIL TO REJECT null"))
        if defic > 0:
            log("  note: %d redundant column(s) in the design matrix, resolved"
                % defic)
            log("        by pseudo-inverse. Does not affect the `%s` estimate." % key)
    return row, b, se, X, sub


# ----------------------------------------------------------------------
# STEP 6 -- HIERARCHICAL MODELS (the core result)
# ----------------------------------------------------------------------
head("[6]  HIERARCHICAL LINEAR PROBABILITY MODELS")
log("Each model adds one control block. The coefficient on `black` is the")
log("Black-white denial gap in percentage points, holding that block constant.")
log("Standard errors are clustered by census tract throughout.")
log()
log("A linear probability model is used so the coefficient is expressed in")
log("percentage points, the unit in which the hypothesis is stated, and so")
log("estimates remain comparable across specifications. Logit odds ratios")
log("are reported in section [8] as a functional-form robustness check.")

A_NUM = ["log_income", "log_loan", "lti", "ltv", "ltv_missing"]
A_CAT = ["dti_cat"]
B_CAT = ["ltype_cat", "lien_cat", "preapp_cat", "age_cat", "sex_cat",
         "units_cat", "constr_cat", "biz_cat"]
B_NUM = ["coapp"]

rows = []

r, *_ = lpm(df, "M1  Race only (raw gap)")
rows.append(r)

r, *_ = lpm(df, "M2  + year fixed effects", categorical=["year_cat"])
rows.append(r)

r, *_ = lpm(df, "M3  + borrower financials (block A)",
            numeric=A_NUM, categorical=A_CAT + ["year_cat"])
rows.append(r)

r, *_ = lpm(df, "M4  + loan and applicant characteristics (block B)",
            numeric=A_NUM + B_NUM, categorical=A_CAT + B_CAT + ["year_cat"])
rows.append(r)

r, *_ = lpm(df, "M5  + neighborhood characteristics (block C)",
            numeric=A_NUM + B_NUM + TRACTVARS,
            categorical=A_CAT + B_CAT + ["year_cat"])
rows.append(r)

log()
rule()
log("M6 replaces measured neighborhood traits with census tract fixed")
log("effects, restricting comparison to applicants within the same tract.")
log("Time-invariant neighborhood characteristics -- housing stock, appraisal")
log("norms, local economic conditions, and unobserved factors -- are")
log("differenced out.")
rule()

r6, *_ = lpm(df, "M6  + CENSUS TRACT fixed effects",
             numeric=A_NUM + B_NUM, categorical=A_CAT + B_CAT + ["year_cat"],
             absorb_groups=["census_tract"])
rows.append(r6)

# lender fixed effects
if "lei" in HAS:
    lc = catcol(df["lei"])
    big = lc.value_counts()
    keep_lei = set(big[big >= 25].index)
    dl = df[lc.isin(keep_lei)].copy()
    dl["lei_s"] = catcol(dl["lei"])
    log()
    rule()
    log("M7/M8 add LENDER fixed effects (HMDA legal entity identifier).")
    log("Restricted to lenders with at least 25 applications in the sample:")
    log("  lenders in sample:      %s" % "{:,}".format(lc.nunique()))
    log("  lenders with n >= 25:   %s" % "{:,}".format(len(keep_lei)))
    log("  applications retained:  %s of %s (%.1f%%)"
        % ("{:,}".format(len(dl)), "{:,}".format(len(df)), 100 * len(dl) / len(df)))
    log()
    log("M8 restricts comparison to applicants at the same institution, in the")
    log("same tract and year, with comparable income, loan size, loan-to-value")
    log("and debt-to-income band. A gap surviving this specification cannot be")
    log("attributed to applicant sorting across lenders.")
    rule()

    r, *_ = lpm(dl, "M7  + LENDER fixed effects (tract traits kept)",
                numeric=A_NUM + B_NUM + TRACTVARS,
                categorical=A_CAT + B_CAT + ["year_cat"],
                absorb_groups=["lei_s"])
    rows.append(r)

    r8, *_ = lpm(dl, "M8  + LENDER and CENSUS TRACT fixed effects",
                 numeric=A_NUM + B_NUM, categorical=A_CAT + B_CAT + ["year_cat"],
                 absorb_groups=["lei_s", "census_tract"])
    rows.append(r8)
else:
    log("\n'lei' column not available -- lender fixed-effects models skipped.")
    r8 = None

R = pd.DataFrame(rows)
R.to_csv(os.path.join(OUT, "table_models.csv"), index=False)
flush()

# ----------------------------------------------------------------------
# STEP 7 -- HOW MUCH OF THE GAP IS EXPLAINED
# ----------------------------------------------------------------------
head("[7]  DECOMPOSITION -- HOW MUCH OF THE RAW GAP DO CONTROLS EXPLAIN?")

g1 = R.loc[0, "gap_pp"]
log("Raw gap (M1) = %+.3f percentage points. For each model:" % g1)
log("  explained % = (raw gap - adjusted gap) / raw gap x 100")
log()
log("%-46s%11s%11s%12s%6s" % ("Model", "Gap (pp)", "Explained", "p", "sig"))
rule()
for _, r in R.iterrows():
    expl = (g1 - r.gap_pp) / g1 * 100 if g1 != 0 else np.nan
    sig = ("***" if r.p < .001 else "**" if r.p < .01 else "*" if r.p < .05 else "n.s.")
    log("%-46s%+11.3f%10.1f%%%12s%6s"
        % (r.model[:46], r.gap_pp, expl, pfmt(r.p), sig))
rule()

final = R.iloc[-1]
log()
log("SUMMARY")
log("  Raw gap:                        %+.2f pp" % g1)
log("  Fully adjusted gap (%s):  %+.2f pp" % (final.model.split()[0], final.gap_pp))
log("  Share of the raw gap explained by everything HMDA observes: %.1f%%"
    % ((g1 - final.gap_pp) / g1 * 100))
log("  Share remaining unexplained:                                %.1f%%"
    % (final.gap_pp / g1 * 100))
log()
if final.p < .05 and final.gap_pp > 0:
    log("  H1: REJECT the null. A Black-white denial gap of %+.2f pp remains" % final.gap_pp)
    log("      after controlling for income, loan size, loan-to-value,")
    log("      debt-to-income, loan type, applicant age and sex, co-applicant")
    log("      status, year, census tract, and lender.")
    log()
    log("  Credit score is unobserved in public HMDA. The unexplained residual")
    log("  is an upper bound on differential treatment, not a measure of it.")
else:
    log("  H1: FAIL TO REJECT the null in the fully adjusted model.")
    log("      The observable characteristics in HMDA account for the gap.")
flush()

# ----------------------------------------------------------------------
# STEP 8 -- LOGIT ROBUSTNESS (odds ratios)
# ----------------------------------------------------------------------
head("[8]  LOGISTIC REGRESSION ROBUSTNESS CHECK (ODDS RATIOS)")
log("Linear probability models can yield fitted values outside [0, 1];")
log("logit cannot. Agreement between the two on sign and significance")
log("indicates the result is not an artifact of the linear functional form.")

logit_rows = []
for label, nums, cats in [
    ("L1  Race only", [], []),
    ("L2  Full controls + year + tract traits",
     A_NUM + B_NUM + TRACTVARS, A_CAT + B_CAT + ["year_cat"]),
]:
    sub = df.dropna(subset=["denied", "black"] + list(nums)).copy()
    X = design(sub, numeric=["black"] + list(nums), categorical=list(cats))
    y = sub["denied"].astype(float)
    try:
        m = sm.Logit(y, X).fit(disp=0, maxiter=200, method="newton",
                               cov_type="cluster",
                               cov_kwds={"groups": sub["census_tract"]})
    except Exception as exc:
        log("\n%s: did not converge (%s)" % (label, exc))
        continue
    b, se = m.params["black"], m.bse["black"]
    p = m.pvalues["black"]
    orr, lo, hi = np.exp(b), np.exp(b - 1.96 * se), np.exp(b + 1.96 * se)

    # counterfactual average marginal effect, in percentage points
    X1, X0 = X.copy(), X.copy()
    X1["black"], X0["black"] = 1.0, 0.0
    ame = (m.predict(X1).mean() - m.predict(X0).mean()) * 100

    log()
    log(label)
    log("  n = %s   log-likelihood = %.1f   pseudo-R2 = %.4f"
        % ("{:,}".format(int(m.nobs)), m.llf, m.prsquared))
    log("  beta(black) = %+.4f   SE = %.4f   p = %s" % (b, se, pfmt(p)))
    log("  ODDS RATIO  = %.3f   95%% CI = [%.3f, %.3f]" % (orr, lo, hi))
    log("  Average marginal effect = %+.2f percentage points" % ame)
    log("  --> %s" % ("REJECT null" if p < .05 else "FAIL TO REJECT null"))
    logit_rows.append(dict(model=label, n=int(m.nobs), beta=b, se=se, p=p,
                           odds_ratio=orr, or_lo=lo, or_hi=hi, ame_pp=ame,
                           pseudo_r2=m.prsquared))

if logit_rows:
    pd.DataFrame(logit_rows).to_csv(os.path.join(OUT, "table_logit.csv"), index=False)
flush()

# ----------------------------------------------------------------------
# STEP 9 -- H2: DID THE ADJUSTED GAP WIDEN?
# ----------------------------------------------------------------------
head("[9]  H2 -- DID THE ADJUSTED GAP WIDEN FROM 2018 TO 2024?")
log("Tract-year aggregates showed the raw gap widening from 5.7 to 8.8")
log("percentage points, though a tract fixed-effects version of that trend")
log("was not significant, suggesting a compositional change. The test below")
log("interacts race with a linear year term inside the tract fixed-effects")
log("model with the full control set.")

dd = df.copy()
dd["yr_c"] = dd["year"] - dd["year"].mean()
dd["black_yr"] = dd["black"] * dd["yr_c"]

sub = dd.dropna(subset=["denied", "black"] + A_NUM + B_NUM).copy()
X = design(sub, numeric=["black", "black_yr", "yr_c"] + A_NUM + B_NUM,
           categorical=A_CAT + B_CAT + ["year_cat"], const=False)
# year_cat dummies and yr_c are collinear; drop the linear term, keep the
# interaction, which is identified off the within-year race contrast
X = X.drop(columns=["yr_c"], errors="ignore")
y = sub["denied"].astype(float)
y2, X2, rank = absorb(y, X, [sub["census_tract"]])
b, se, n, G, r2, _ = ols_cluster(y2, X2, sub["census_tract"], absorbed_rank=rank)

bi, si = b["black_yr"], se["black_yr"]
ti = bi / si if si > 0 else np.nan
p_h2 = pval(ti)

log()
log("H0: the adjusted Black-white gap does not change with year.")
log("  n = %s   clusters = %s" % ("{:,}".format(n), "{:,}".format(G)))
log("  Gap at the sample mean year = %+.3f pp  (SE %.3f)"
    % (b["black"] * 100, se["black"] * 100))
log("  Change in gap per year      = %+.4f pp  (SE %.4f)   t = %+.2f   p = %s"
    % (bi * 100, si * 100, ti, pfmt(p_h2)))
log("  Implied change over 6 years = %+.3f pp" % (bi * 6 * 100))
log("  --> %s" % ("REJECT null: the adjusted gap is trending"
                  if p_h2 < .05 else "FAIL TO REJECT null: no detectable trend "
                                     "in the adjusted gap"))

# year-by-year adjusted gap, for the figure
log()
log("Adjusted gap by year (separate tract-FE model each year):")
log("%-8s%12s%12s%12s%10s" % ("Year", "Raw (pp)", "Adj (pp)", "SE", "n"))
rule()
yearly = []
for yv in sorted(df.year.unique()):
    s = df[df.year == yv]
    raw_y = (s[s.black == 1].denied.mean() - s[s.black == 0].denied.mean()) * 100
    try:
        rr_, *_ = lpm(s, "", numeric=A_NUM + B_NUM,
                      categorical=A_CAT + B_CAT,
                      absorb_groups=["census_tract"], quiet=True)
        adj, sea, nn = rr_["gap_pp"], rr_["se_pp"], rr_["n"]
    except Exception:
        adj, sea, nn = np.nan, np.nan, len(s)
    log("%-8d%12.2f%12.2f%12.2f%10s" % (yv, raw_y, adj, sea, "{:,}".format(nn)))
    yearly.append(dict(year=yv, raw_pp=raw_y, adj_pp=adj, se_pp=sea, n=nn))
rule()
YR = pd.DataFrame(yearly)
YR.to_csv(os.path.join(OUT, "table_gap_by_year.csv"), index=False)
flush()

# ----------------------------------------------------------------------
# STEP 10 -- H3: DOES INVESTOR ACTIVITY MODERATE THE GAP?
# ----------------------------------------------------------------------
head("[10]  H3 -- DOES INVESTOR ACTIVITY MODERATE THE RACIAL GAP?")
log("Tract-year aggregates found no association between investor share and")
log("the level of owner-occupant denial. The test below asks instead whether")
log("investor share moderates the disparity between Black and White")
log("applicants, estimated at the application level.")
log()
log("Investor share is reconstructed from the loan-level records prior to")
log("any race filtering, so it reflects all applications in the tract-year")
log("rather than the modelled subsample.")

# rebuild investor share from the ORIGINAL unfiltered-by-race universe
inv_src = pd.concat([pd.read_csv(f, usecols=lambda c: c.strip().replace("-", "_") in
                                 {"activity_year", "census_tract", "occupancy_type",
                                  "loan_purpose", "derived_dwelling_category"},
                                 low_memory=False)
                     for f in files], ignore_index=True)
inv_src.columns = [c.strip().replace("-", "_") for c in inv_src.columns]
inv_src = inv_src[inv_src.loan_purpose == 1]
if "derived_dwelling_category" in inv_src.columns:
    inv_src = inv_src[catcol(inv_src.derived_dwelling_category)
                      .str.contains("Single Family", case=False, na=False)]
inv_src = inv_src[inv_src.census_tract.notna()]
inv_src["census_tract"] = catcol(inv_src.census_tract).str.replace(
    r"\.0$", "", regex=True)
inv_src["year"] = inv_src.activity_year.astype(int)
inv_src["is_inv"] = (inv_src.occupancy_type == 3).astype(float)
inv_src["is_oo"] = (inv_src.occupancy_type == 1).astype(float)
ish = (inv_src.groupby(["census_tract", "year"], observed=True)
       .agg(inv=("is_inv", "sum"), oo=("is_oo", "sum")).reset_index())
ish["tot"] = ish.inv + ish.oo
ish["investor_share"] = np.where(ish.tot > 0, ish.inv / ish.tot, np.nan)
del inv_src

log()
log("Investor share rebuilt for %s tract-years." % "{:,}".format(len(ish)))

dm = df.merge(ish[["census_tract", "year", "investor_share", "inv", "tot"]],
              on=["census_tract", "year"], how="left")
log("Matched to %s of %s applications (%.1f%%)."
    % ("{:,}".format(dm.investor_share.notna().sum()), "{:,}".format(len(dm)),
       100 * dm.investor_share.notna().mean()))

dm = dm.dropna(subset=["investor_share"]).copy()
dm["inv_c"] = dm.investor_share - dm.investor_share.mean()
dm["black_inv"] = dm.black * dm.inv_c

sub = dm.dropna(subset=["denied", "black"] + A_NUM + B_NUM).copy()
X = design(sub, numeric=["black", "black_inv", "inv_c"] + A_NUM + B_NUM,
           categorical=A_CAT + B_CAT + ["year_cat"], const=False)
y = sub["denied"].astype(float)
y2, X2, rank = absorb(y, X, [sub["census_tract"]])
b, se, n, G, r2, _ = ols_cluster(y2, X2, sub["census_tract"], absorbed_rank=rank)

bm, sm_ = b["black_inv"], se["black_inv"]
tm = bm / sm_ if sm_ > 0 else np.nan
p_h3 = pval(tm)

log()
log("H0: the adjusted racial gap does not vary with tract investor share.")
log("  n = %s   clusters = %s" % ("{:,}".format(n), "{:,}".format(G)))
log("  Gap at mean investor share   = %+.3f pp  (SE %.3f)"
    % (b["black"] * 100, se["black"] * 100))
log("  Interaction (gap per 1.0 of investor share) = %+.3f pp (SE %.3f)"
    % (bm * 100, sm_ * 100))
log("  Per 10-point rise in investor share:        %+.3f pp" % (bm * 0.10 * 100))
log("  t = %+.2f   p = %s" % (tm, pfmt(p_h3)))
log("  --> %s" % ("REJECT null: investor activity moderates the gap"
                  if p_h3 < .05 else
                  "FAIL TO REJECT null: no detectable moderation"))

mde = 2.80 * sm_ * 0.10 * 100
log()
log("POWER: with SE = %.3f pp, this design has 80%% power to detect a" % (sm_ * 100))
log("moderation of about %.3f pp per 10-point rise in investor share." % mde)
log("The observed estimate is %+.3f pp." % (bm * 0.10 * 100))
if p_h3 >= .05:
    log("The null is therefore informative, excluding moderation larger than")
    log("approximately %.2f pp per 10 points rather than merely failing to" % mde)
    log("detect one.")

# descriptive: adjusted gap by investor tercile
log()
log("Adjusted racial gap by investor-share tercile:")
dm["terc"] = pd.qcut(dm.investor_share, 3, labels=["Low", "Medium", "High"])
cuts = dm.investor_share.quantile([1 / 3, 2 / 3]).to_numpy()
log("  tercile cutpoints: %.4f and %.4f" % (cuts[0], cuts[1]))
log()
log("%-12s%14s%14s%12s%10s" % ("Tercile", "Raw gap (pp)", "Adj gap (pp)", "SE", "n"))
rule()
terc_rows = []
for t in ["Low", "Medium", "High"]:
    s = dm[dm.terc == t]
    rawg = (s[s.black == 1].denied.mean() - s[s.black == 0].denied.mean()) * 100
    try:
        rr_, *_ = lpm(s, "", numeric=A_NUM + B_NUM,
                      categorical=A_CAT + B_CAT + ["year_cat"],
                      absorb_groups=["census_tract"], quiet=True)
        adj, sea, nn = rr_["gap_pp"], rr_["se_pp"], rr_["n"]
    except Exception:
        adj, sea, nn = np.nan, np.nan, len(s)
    log("%-12s%14.2f%14.2f%12.2f%10s" % (t, rawg, adj, sea, "{:,}".format(nn)))
    terc_rows.append(dict(tercile=t, raw_pp=rawg, adj_pp=adj, se_pp=sea, n=nn))
rule()
pd.DataFrame(terc_rows).to_csv(os.path.join(OUT, "table_gap_by_tercile.csv"),
                               index=False)
flush()

# ----------------------------------------------------------------------
# STEP 11 -- H4: STATED REASONS FOR DENIAL
# ----------------------------------------------------------------------
head("[11]  H4 -- STATED REASONS FOR DENIAL, BY APPLICANT RACE")

REASONS = {1: "Debt-to-income ratio", 2: "Employment history",
           3: "Credit history", 4: "Collateral",
           5: "Insufficient cash", 6: "Unverifiable information",
           7: "Application incomplete", 8: "Mortgage insurance denied",
           9: "Other"}

if "denial_reason_1" in HAS:
    dn = df[df.denied == 1].copy()
    dn["r1"] = pd.to_numeric(dn["denial_reason_1"], errors="coerce")
    dn = dn[dn.r1.isin(REASONS.keys())]
    log("Primary denial reason, among denied applications with a reason coded.")
    log("Reasons 10 ('not applicable') and 1111 ('exempt') are excluded.")
    log("  denied applications: %s   with a usable reason: %s"
        % ("{:,}".format(int(df.denied.sum())), "{:,}".format(len(dn))))
    log()

    tab = pd.crosstab(dn.r1, dn.black)
    tab = tab.reindex(columns=[0.0, 1.0], fill_value=0)
    pct = tab / tab.sum() * 100

    log("%-28s%10s%9s%10s%9s" % ("Primary reason given", "White n", "White %",
                                 "Black n", "Black %"))
    rule()
    for code in sorted(tab.index):
        log("%-28s%10s%9.1f%10s%9.1f"
            % (REASONS[int(code)][:28],
               "{:,}".format(int(tab.loc[code, 0.0])), pct.loc[code, 0.0],
               "{:,}".format(int(tab.loc[code, 1.0])), pct.loc[code, 1.0]))
    rule()
    log("%-28s%10s%9.1f%10s%9.1f"
        % ("TOTAL", "{:,}".format(int(tab[0.0].sum())), 100.0,
           "{:,}".format(int(tab[1.0].sum())), 100.0))

    c2, p_h4, dof2, _ = stats.chi2_contingency(tab.to_numpy())
    v2 = np.sqrt(c2 / tab.to_numpy().sum())
    log()
    log("H0: the distribution of stated denial reasons is independent of race.")
    log("  chi2 = %.2f   df = %d   p = %.4g   N = %s"
        % (c2, dof2, p_h4, "{:,}".format(int(tab.to_numpy().sum()))))
    log("  Cramer's V = %.4f" % v2)
    log("  --> %s" % ("REJECT null: reasons differ by race"
                      if p_h4 < .05 else "FAIL TO REJECT null"))

    tab.rename(columns={0.0: "white", 1.0: "black"}).assign(
        white_pct=pct[0.0], black_pct=pct[1.0],
        reason=[REASONS[int(i)] for i in tab.index]
    ).to_csv(os.path.join(OUT, "table_denial_reasons.csv"))
    REASON_TAB, REASON_PCT = tab, pct
else:
    log("denial_reason_1 not available -- H4 skipped.")
    p_h4 = np.nan
    REASON_TAB = REASON_PCT = None
flush()

# ----------------------------------------------------------------------
# STEP 12 -- MULTIPLE COMPARISONS
# ----------------------------------------------------------------------
head("[12]  MULTIPLE COMPARISON CORRECTION")
log("H1 is a single pre-specified primary test and is reported uncorrected.")
log("H2, H3 and H4 form a pre-specified family of three secondary tests.")
log("Holm-Bonferroni correction is applied to that family.")
log()

fam = [("H2  adjusted gap trends with year", p_h2),
       ("H3  gap moderated by investor share", p_h3),
       ("H4  denial reasons differ by race", p_h4)]
fam = [(k, v) for k, v in fam if np.isfinite(v)]
order = sorted(range(len(fam)), key=lambda i: fam[i][1])
m = len(fam)
adj = [0.0] * m
running = 0.0
for rank, i in enumerate(order):
    a = min(1.0, fam[i][1] * (m - rank))
    running = max(running, a)
    adj[i] = running

log("%-42s%14s%14s%8s" % ("Test", "raw p", "Holm p", "sig"))
rule()
for i, (k, v) in enumerate(fam):
    log("%-42s%14s%14s%8s"
        % (k, pfmt(v), pfmt(adj[i]), "*" if adj[i] < .05 else "n.s."))
rule()
log()
log("Primary test, uncorrected:")
log("%-42s%14s%14s%8s"
    % ("H1  adjusted gap > 0 (" + final.model.split()[0] + ")", pfmt(final.p), "--",
       "*" if final.p < .05 else "n.s."))
flush()

# ----------------------------------------------------------------------
# STEP 14 -- SUMMARY OF FORMAL DECISIONS
# ----------------------------------------------------------------------
head("[14]  SUMMARY OF FORMAL HYPOTHESIS DECISIONS")
log("Formal decisions at alpha = .05.")
log()

log("Sample: %s owner-occupant single-family home-purchase applications,"
    % "{:,}".format(len(df)))
log("Delaware census tracts, 2018-2024, non-Hispanic Black or White applicants.")
log()

log("%-6s%-50s%14s%9s" % ("", "Hypothesis", "p", "Decision"))
rule()


def dec(p):
    return "REJECT" if np.isfinite(p) and p < .05 else "FAIL"


log("%-6s%-50s%14s%9s"
    % ("H0-A", "Denial independent of race (unadjusted)", pfmt(p_chi), dec(p_chi)))
log("%-6s%-50s%14s%9s"
    % ("H1", "No adjusted Black-white gap (%s)" % final.model.split()[0],
       pfmt(final.p), dec(final.p)))
log("%-6s%-50s%14s%9s"
    % ("H2", "Adjusted gap does not trend with year", pfmt(p_h2), dec(p_h2)))
log("%-6s%-50s%14s%9s"
    % ("H3", "Gap not moderated by investor share", pfmt(p_h3), dec(p_h3)))
if np.isfinite(p_h4):
    log("%-6s%-50s%14s%9s"
        % ("H4", "Denial reasons independent of race", pfmt(p_h4), dec(p_h4)))
rule()
log("REJECT = reject the null hypothesis at alpha = .05")
log("FAIL   = fail to reject the null hypothesis at alpha = .05")
log()
log("Key effect sizes:")
log("  Unadjusted gap          %+.2f pp   (relative risk %.2fx)" % (gap_raw * 100, rr))
log("  Fully adjusted gap      %+.2f pp   95%% CI [%+.2f, %+.2f]"
    % (final.gap_pp, final.lo_pp, final.hi_pp))
log("  Share of gap explained  %.1f%%" % ((g1 - final.gap_pp) / g1 * 100))
if logit_rows:
    lr = logit_rows[-1]
    log("  Adjusted odds ratio     %.2f     95%% CI [%.2f, %.2f]"
        % (lr["odds_ratio"], lr["or_lo"], lr["or_hi"]))
log()
log("LIMITATIONS")
log("  1. Public HMDA contains no credit score. The unexplained gap is an")
log("     upper bound on differential treatment, not a measurement of it.")
log("  2. Census tract boundaries changed between 2021 and 2022. Tract fixed")
log("     effects are therefore within-boundary-definition, not a single")
log("     continuous geography across the whole period.")
log("  3. Denial is a lender decision conditional on applying. Applicants")
log("     discouraged from applying at all are not observed.")
log("  4. HMDA debt-to-income and loan-to-value are reported in bands and")
log("     are exempt for some small institutions; those are modelled as")
log("     their own categories rather than dropped.")

log()
log("Files written to: " + OUT)
for f in sorted(os.listdir(OUT)):
    log("  " + f)
flush()
print("\nDone. Full log: " + os.path.join(OUT, "loanlevel_output.txt"))
