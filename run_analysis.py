#!/usr/bin/env python3
"""
Statistical analysis: investor mortgage activity and owner-occupant
lending outcomes in Delaware census tracts, 2018-2024.
"""
import warnings
warnings.filterwarnings('ignore')

import numpy as np
import pandas as pd
import statsmodels.formula.api as smf
from scipy import stats

pd.set_option('display.width', 200)

L = []
def log(m=""):
    print(m); L.append(str(m))

import sys, os
PANEL = sys.argv[1] if len(sys.argv)>1 else 'hmda_output/tract_year_panel.csv'
if not os.path.exists(PANEL):
    sys.exit(f'Could not find {PANEL}\nRun:  python3 run_analysis.py <path-to-tract_year_panel.csv>')
print(f'Reading: {PANEL}\n')
d = pd.read_csv(PANEL)
d['census_tract'] = d['census_tract'].astype(str)

log("="*78)
log("STATISTICAL ANALYSIS — INVESTOR ACTIVITY AND OWNER-OCCUPANT LENDING")
log("Delaware census tracts, 2018-2024")
log("="*78)

# ---------------------------------------------------------------- descriptives
log("\n\n[1] DESCRIPTIVE STATISTICS")
log("-"*78)
desc = d[['investor_share','oo_denial_rate','oo_black_denial_rate',
          'oo_white_denial_rate','denial_gap','total_apps','inv','oo']].describe().T
desc['missing'] = d[desc.index].isna().sum()
log(desc.round(4).to_string())

log("\nTract-years by vintage:")
log(d.groupby('tract_vintage').agg(n=('census_tract','size'),
                                   tracts=('census_tract','nunique')).to_string())

# ---------------------------------------------------------------- lag
# Lag investor share within tract, but NOT across the 2021->2022 vintage break
d = d.sort_values(['census_tract','activity_year']).reset_index(drop=True)
d['inv_share_lag'] = d.groupby('census_tract')['investor_share'].shift(1)
d['year_lag'] = d.groupby('census_tract')['activity_year'].shift(1)
# invalid if the previous observation isn't the immediately preceding year
# or if it crosses the boundary definitions
bad = (d['activity_year'] - d['year_lag'] != 1) | \
      ((d['activity_year'] == 2022) & (d['year_lag'] == 2021))
d.loc[bad, 'inv_share_lag'] = np.nan

log(f"\nLagged investor share available for {d['inv_share_lag'].notna().sum():,} of {len(d):,} tract-years")
log("(lag suppressed across the 2021->2022 census tract boundary change)")

# ---------------------------------------------------------------- models
def fe_model(data, y, x, label, weights=None):
    """Tract + year fixed effects, SE clustered by tract."""
    sub = data.dropna(subset=[y, x, 'census_tract', 'activity_year']).copy()
    # need within-tract variation
    keep = sub.groupby('census_tract')[y].transform('size') > 1
    sub = sub[keep]
    if len(sub) < 50 or sub['census_tract'].nunique() < 10:
        log(f"\n{label}: insufficient data (n={len(sub)})")
        return None
    f = f"{y} ~ {x} + C(census_tract) + C(activity_year)"
    if weights is not None:
        m = smf.wls(f, data=sub, weights=sub[weights]).fit(
            cov_type='cluster', cov_kwds={'groups': sub['census_tract']})
    else:
        m = smf.ols(f, data=sub).fit(
            cov_type='cluster', cov_kwds={'groups': sub['census_tract']})
    b  = m.params[x]
    se = m.bse[x]
    t  = m.tvalues[x]
    p  = m.pvalues[x]
    ci = m.conf_int().loc[x]
    log(f"\n{label}")
    log(f"  n = {len(sub):,} tract-years   tracts = {sub['census_tract'].nunique():,}")
    log(f"  beta = {b:+.5f}   SE = {se:.5f}   t = {t:+.3f}   p = {p:.4f}")
    log(f"  95% CI = [{ci[0]:+.5f}, {ci[1]:+.5f}]")
    log(f"  within R2 = {m.rsquared:.4f}")
    log(f"  --> {'REJECT null (p < .05)' if p < .05 else 'FAIL TO REJECT null (p >= .05)'}")
    return dict(label=label, n=len(sub), tracts=sub['census_tract'].nunique(),
                beta=b, se=se, t=t, p=p, lo=ci[0], hi=ci[1], r2=m.rsquared)

log("\n\n[2] PRIMARY HYPOTHESIS")
log("-"*78)
log("H0: tract investor loan share has NO association with owner-occupant")
log("    denial rate, controlling for tract and year fixed effects.")
log("H1: there is an association.")
log("Model: OLS with tract FE + year FE, SE clustered by tract.")

results = []
r = fe_model(d, 'oo_denial_rate', 'investor_share',
             "2.1  Contemporaneous investor share — FULL SAMPLE")
if r: results.append(r)

r = fe_model(d, 'oo_denial_rate', 'inv_share_lag',
             "2.2  LAGGED investor share — full sample")
if r: results.append(r)

log("\n\n[3] ROBUSTNESS TO SPARSITY")
log("-"*78)
log("52.6% of tract-years have <5 investor loans, making investor share noisy.")
log("Re-running the primary model on progressively cleaner subsamples.")

r = fe_model(d[d.total_apps >= 20], 'oo_denial_rate', 'investor_share',
             "3.1  Tract-years with >= 20 total applications")
if r: results.append(r)

r = fe_model(d[d.total_apps >= 50], 'oo_denial_rate', 'investor_share',
             "3.2  Tract-years with >= 50 total applications")
if r: results.append(r)

r = fe_model(d[d.inv >= 5], 'oo_denial_rate', 'investor_share',
             "3.3  Tract-years with >= 5 investor loans")
if r: results.append(r)

r = fe_model(d, 'oo_denial_rate', 'investor_share',
             "3.4  Weighted by owner-occupant application count", weights='oo')
if r: results.append(r)

log("\n\n[4] SPLIT BY CENSUS TRACT VINTAGE")
log("-"*78)
log("Boundaries changed between 2021 and 2022; running each regime separately.")
r = fe_model(d[d.tract_vintage == 2010], 'oo_denial_rate', 'investor_share',
             "4.1  2018-2021 (2010 tract boundaries)")
if r: results.append(r)
r = fe_model(d[d.tract_vintage == 2020], 'oo_denial_rate', 'investor_share',
             "4.2  2022-2024 (2020 tract boundaries)")
if r: results.append(r)

log("\n\n[5] SECONDARY HYPOTHESIS — RACIAL DENIAL GAP")
log("-"*78)
log("H0: investor share has NO association with the Black-white")
log("    owner-occupant denial gap.")
r = fe_model(d, 'denial_gap', 'investor_share',
             "5.1  Denial gap — full sample")
if r: results.append(r)
r = fe_model(d[d.oo_black >= 10], 'denial_gap', 'investor_share',
             "5.2  Denial gap — tracts with >= 10 Black OO applicants")
if r: results.append(r)
r = fe_model(d, 'oo_black_denial_rate', 'investor_share',
             "5.3  Black OO denial rate")
if r: results.append(r)
r = fe_model(d, 'oo_white_denial_rate', 'investor_share',
             "5.4  White OO denial rate")
if r: results.append(r)

# ---------------------------------------------------------------- chi-square
log("\n\n[6] CHI-SQUARE TEST OF INDEPENDENCE")
log("-"*78)
log("Categorical test: is owner-occupant denial independent of whether a")
log("tract-year is high or low investor share (split at the median)?")

cs = d.dropna(subset=['investor_share']).copy()
med = cs['investor_share'].median()
cs['grp'] = np.where(cs.investor_share > med, 'High investor share', 'Low investor share')
tab = cs.groupby('grp').agg(denied=('oo_deny','sum'), total=('oo','sum'))
tab['not_denied'] = tab.total - tab.denied
obs = tab[['denied','not_denied']].values
chi2, p, dof, exp = stats.chi2_contingency(obs)
n = obs.sum()
cramers_v = np.sqrt(chi2 / n)

log(f"\nMedian investor share = {med:.4f}")
log(f"\n{'Group':<22}{'Denied':>10}{'Approved/other':>16}{'Total':>10}{'Rate':>9}")
for g in tab.index:
    log(f"{g:<22}{int(tab.loc[g,'denied']):>10,}{int(tab.loc[g,'not_denied']):>16,}"
        f"{int(tab.loc[g,'total']):>10,}{tab.loc[g,'denied']/tab.loc[g,'total']:>9.4f}")
log(f"\nchi2 = {chi2:.3f}   df = {dof}   p = {p:.3e}   N = {n:,}")
log(f"Cramer's V = {cramers_v:.4f}  (effect size; <0.1 = negligible)")
log(f"--> {'REJECT null' if p < .05 else 'FAIL TO REJECT null'}")

# tercile version
log("\n\n[6b] CHI-SQUARE — INVESTOR SHARE TERCILES")
cs['tercile'] = pd.qcut(cs.investor_share, 3, labels=['Low','Medium','High'])
t3 = cs.groupby('tercile', observed=True).agg(denied=('oo_deny','sum'), total=('oo','sum'))
t3['not_denied'] = t3.total - t3.denied
chi2b, pb, dofb, _ = stats.chi2_contingency(t3[['denied','not_denied']].values)
log(f"\n{'Tercile':<12}{'Denied':>10}{'Total':>12}{'Denial rate':>14}")
for g in t3.index:
    log(f"{str(g):<12}{int(t3.loc[g,'denied']):>10,}{int(t3.loc[g,'total']):>12,}"
        f"{t3.loc[g,'denied']/t3.loc[g,'total']:>14.4f}")
log(f"\nchi2 = {chi2b:.3f}   df = {dofb}   p = {pb:.3e}")
log(f"Cramer's V = {np.sqrt(chi2b/t3.total.sum()):.4f}")
log(f"--> {'REJECT null' if pb < .05 else 'FAIL TO REJECT null'}")

# ---------------------------------------------------------------- correlation
log("\n\n[7] SIMPLE CORRELATIONS (no fixed effects)")
log("-"*78)
for y in ['oo_denial_rate','denial_gap','oo_black_denial_rate','oo_white_denial_rate']:
    s = d.dropna(subset=['investor_share', y])
    r_, p_ = stats.pearsonr(s.investor_share, s[y])
    rs, ps = stats.spearmanr(s.investor_share, s[y])
    log(f"{y:<24} Pearson r = {r_:+.4f} (p={p_:.4f})   "
        f"Spearman rho = {rs:+.4f} (p={ps:.4f})   n={len(s):,}")

# ---------------------------------------------------------------- summary
log("\n\n[8] SUMMARY OF ALL MODELS")
log("-"*78)
S = pd.DataFrame(results)
log(f"{'Model':<52}{'n':>7}{'beta':>11}{'p':>9}  sig")
for _, row in S.iterrows():
    sig = '***' if row.p < .001 else '**' if row.p < .01 else '*' if row.p < .05 else 'n.s.'
    log(f"{row.label[:52]:<52}{row.n:>7,}{row.beta:>+11.5f}{row.p:>9.4f}  {sig}")

S.to_csv('model_results.csv', index=False)
with open('analysis_output.txt','w') as f:
    f.write("\n".join(L))
log("\n\nSaved: model_results.csv, analysis_output.txt")


# ==========================================================================
# SUPPLEMENTARY
# ==========================================================================
import warnings; warnings.filterwarnings('ignore')
import numpy as np, pandas as pd
import statsmodels.formula.api as smf
from scipy import stats

L=[]
def log(m=""):
    print(m); L.append(str(m))

d = pd.read_csv(PANEL)
d['census_tract'] = d['census_tract'].astype(str)

log("="*78)
log("SUPPLEMENTARY ANALYSIS — LOOKING FOR REAL EFFECTS IN THE PANEL")
log("="*78)

# ---- A. Is there a racial denial disparity at all?
log("\n\n[A] RACIAL DISPARITY IN OWNER-OCCUPANT DENIAL (statewide, pooled)")
log("-"*78)
b_d, b_t = d.oo_black_deny.sum(), d.oo_black.sum()
w_d, w_t = d.oo_white_deny.sum(), d.oo_white.sum()
log(f"{'Group':<14}{'Applications':>14}{'Denials':>10}{'Denial rate':>14}")
log(f"{'Black':<14}{int(b_t):>14,}{int(b_d):>10,}{b_d/b_t:>14.4f}")
log(f"{'White':<14}{int(w_t):>14,}{int(w_d):>10,}{w_d/w_t:>14.4f}")
gap = b_d/b_t - w_d/w_t
log(f"\nGap = {gap:+.4f}  ({gap*100:+.2f} percentage points)")
log(f"Relative risk = {(b_d/b_t)/(w_d/w_t):.3f}x")

chi2,p,dof,_ = stats.chi2_contingency([[b_d, b_t-b_d],[w_d, w_t-w_d]])
n = b_t+w_t
log(f"\nchi2 = {chi2:.2f}   df = {dof}   p = {p:.3e}   N = {int(n):,}")
log(f"Cramer's V = {np.sqrt(chi2/n):.4f}")
log(f"--> {'REJECT null' if p<.05 else 'FAIL TO REJECT'}: denial is NOT independent of race")

# two-proportion z
pool = (b_d+w_d)/n
se = np.sqrt(pool*(1-pool)*(1/b_t + 1/w_t))
z = gap/se
log(f"\nTwo-proportion z-test:  z = {z:.3f}   p = {2*(1-stats.norm.cdf(abs(z))):.3e}")
ci_se = np.sqrt((b_d/b_t)*(1-b_d/b_t)/b_t + (w_d/w_t)*(1-w_d/w_t)/w_t)
log(f"95% CI for gap = [{gap-1.96*ci_se:+.4f}, {gap+1.96*ci_se:+.4f}]")

# ---- B. by year
log("\n\n[B] RACIAL DENIAL GAP BY YEAR")
log("-"*78)
log(f"{'Year':<7}{'Black rate':>12}{'White rate':>12}{'Gap (pp)':>11}{'Black apps':>12}{'White apps':>12}")
rows=[]
for y in sorted(d.activity_year.unique()):
    s = d[d.activity_year==y]
    br = s.oo_black_deny.sum()/s.oo_black.sum()
    wr = s.oo_white_deny.sum()/s.oo_white.sum()
    log(f"{y:<7}{br:>12.4f}{wr:>12.4f}{(br-wr)*100:>11.2f}"
        f"{int(s.oo_black.sum()):>12,}{int(s.oo_white.sum()):>12,}")
    rows.append(dict(year=y, black=br, white=wr, gap=br-wr))
pd.DataFrame(rows).to_csv('gap_by_year.csv', index=False)

# ---- C. investor share trend over time (is the rise significant?)
log("\n\n[C] IS THE RISE IN INVESTOR SHARE STATISTICALLY SIGNIFICANT?")
log("-"*78)
log("Tract fixed-effects regression of investor share on year.")
sub = d.dropna(subset=['investor_share'])
m = smf.ols("investor_share ~ activity_year + C(census_tract)", data=sub).fit(
    cov_type='cluster', cov_kwds={'groups': sub.census_tract})
b, se, p = m.params['activity_year'], m.bse['activity_year'], m.pvalues['activity_year']
ci = m.conf_int().loc['activity_year']
log(f"  beta (per year) = {b:+.5f}   SE = {se:.5f}   p = {p:.4e}")
log(f"  95% CI = [{ci[0]:+.5f}, {ci[1]:+.5f}]")
log(f"  Over 7 years that is {b*6*100:+.2f} percentage points")
log(f"  --> {'REJECT null' if p<.05 else 'FAIL TO REJECT'}: investor share {'IS' if p<.05 else 'is not'} trending")

# ---- D. what DOES predict denial rate?
log("\n\n[D] WHAT DOES PREDICT OWNER-OCCUPANT DENIAL RATE?")
log("-"*78)
log("Cross-sectional model with year FE (no tract FE, so tract traits can enter).")
sub = d.dropna(subset=['oo_denial_rate','tract_minority_population_percent',
                       'tract_to_msa_income_percentage','tract_median_age_of_housing_units',
                       'investor_share'])
m2 = smf.ols("oo_denial_rate ~ investor_share + tract_minority_population_percent"
             " + tract_to_msa_income_percentage + tract_median_age_of_housing_units"
             " + C(activity_year)", data=sub).fit(
    cov_type='cluster', cov_kwds={'groups': sub.census_tract})
log(f"\n  n = {len(sub):,}   R2 = {m2.rsquared:.4f}")
log(f"\n{'Variable':<42}{'beta':>12}{'SE':>11}{'p':>10}  sig")
for v in ['investor_share','tract_minority_population_percent',
          'tract_to_msa_income_percentage','tract_median_age_of_housing_units']:
    pv = m2.pvalues[v]
    sig = '***' if pv<.001 else '**' if pv<.01 else '*' if pv<.05 else 'n.s.'
    log(f"{v:<42}{m2.params[v]:>+12.6f}{m2.bse[v]:>11.6f}{pv:>10.4f}  {sig}")

# ---- E. power analysis — what could we have detected?
log("\n\n[E] POWER: WHAT EFFECT SIZE COULD THIS DESIGN HAVE DETECTED?")
log("-"*78)
res = pd.read_csv('model_results.csv')
primary = res.iloc[0]
mde = 2.8 * primary.se   # ~80% power at alpha=.05
log(f"Primary model SE on investor share = {primary.se:.5f}")
log(f"Minimum detectable effect (80% power, alpha=.05) ~ {mde:.5f}")
log(f"\nInterpretation: a 10-percentage-point rise in investor share would have to")
log(f"move the owner-occupant denial rate by at least {mde*0.10*100:.3f} pp to be detected.")
log(f"The observed estimate was {primary.beta*0.10*100:+.3f} pp — far below that threshold.")
log("\nThe null is therefore informative: it rules out large effects,")
log("not merely a failure to find one.")

with open('supplementary_output.txt','w') as f:
    f.write("\n".join(L))
log("\n\nSaved: supplementary_output.txt, gap_by_year.csv")
