import os, glob, re, time, pandas as pd

SRC = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(SRC, "hmda_output")
os.makedirs(OUT, exist_ok=True)
L = []
def log(m):
    print(m); L.append(m)

log("HMDA DELAWARE PANEL BUILD")
log("Run: " + time.strftime('%Y-%m-%d %H:%M:%S'))
log("Source: FFIEC HMDA Data Browser, downloaded CSVs")
log("Folder: " + SRC)

files = sorted(glob.glob(os.path.join(SRC, "state_DE*.csv")))
log(f"\n--- FOUND {len(files)} CSV FILES ---")
for f in files:
    log(f"  {os.path.basename(f)}  ({os.path.getsize(f)/1e6:.1f} MB)")

log("\n--- FILTER ---")
frames = []
for f in files:
    d = pd.read_csv(f, low_memory=False)
    if "activity_year" in d.columns and d.activity_year.notna().any():
        y = int(d.activity_year.dropna().iloc[0])
    else:
        m = re.search(r"(20\d\d)", os.path.basename(f)); y = int(m.group(1)) if m else 0
    n0 = len(d); log(f"\n  {y} raw: {n0:,}")
    d = d[d.loan_purpose == 1]; n1 = len(d); log(f"  {y} home purchase: {n1:,} (-{n0-n1:,})")
    if "derived_dwelling_category" in d.columns:
        d = d[d.derived_dwelling_category.astype(str).str.contains("Single Family", case=False, na=False)]
    n2 = len(d); log(f"  {y} single family: {n2:,} (-{n1-n2:,})")
    d = d[d.census_tract.notna()]; n3 = len(d); log(f"  {y} has tract: {n3:,} (-{n2-n3:,})")
    d["activity_year"] = y
    d["tract_vintage"] = "2010" if y <= 2021 else "2020"
    frames.append(d)

df = pd.concat(frames, ignore_index=True)
log(f"\n  COMBINED: {len(df):,}")

log("\n--- BUILD PANEL ---")
df["census_tract"] = df.census_tract.astype(str).str.replace(".0", "", regex=False)
inv, oo = df.occupancy_type == 3, df.occupancy_type == 1
org, den = df.action_taken == 1, df.action_taken == 3
df["inv"] = inv.astype(int); df["oo"] = oo.astype(int)
df["oo_orig"] = (oo & org).astype(int); df["oo_deny"] = (oo & den).astype(int)
race = df.derived_race.astype(str)
for nm, msk in {"black": race.str.contains("Black", case=False, na=False),
                "white": race.str.contains("White", case=False, na=False)}.items():
    df[f"oo_{nm}"] = (oo & msk).astype(int)
    df[f"oo_{nm}_deny"] = (oo & msk & den).astype(int)

cov = [c for c in ["tract_minority_population_percent","tract_to_msa_income_percentage",
       "tract_median_age_of_housing_units","tract_population","tract_owner_occupied_units"] if c in df.columns]
agg = {**{c:"sum" for c in ["inv","oo","oo_orig","oo_deny","oo_black","oo_black_deny","oo_white","oo_white_deny"]},
       **{c:"first" for c in cov}}
pan = df.groupby(["census_tract","activity_year","tract_vintage","county_code"], dropna=False).agg(agg).reset_index()

pan["total_apps"] = pan.inv + pan.oo
pan["investor_share"] = pan.inv / pan.total_apps.replace(0, pd.NA)
pan["oo_denial_rate"] = pan.oo_deny / pan.oo.replace(0, pd.NA)
pan["oo_black_denial_rate"] = pan.oo_black_deny / pan.oo_black.replace(0, pd.NA)
pan["oo_white_denial_rate"] = pan.oo_white_deny / pan.oo_white.replace(0, pd.NA)
pan["black_share_of_oo"] = pan.oo_black / pan.oo.replace(0, pd.NA)
pan["denial_gap"] = pan.oo_black_denial_rate - pan.oo_white_denial_rate
pan = pan.sort_values(["census_tract","activity_year"])
pan.to_csv(os.path.join(OUT, "tract_year_panel.csv"), index=False)

cols = [c for c in ["census_tract","activity_year","inv","oo","investor_share",
        "oo_denial_rate","oo_black_denial_rate","oo_white_denial_rate"] if c in pan.columns]
pan[cols].head(25).round(3).to_csv(os.path.join(OUT, "panel_sample.csv"), index=False)

log(f"\n  Panel rows: {len(pan):,}")
log(f"  Unique tracts: {pan.census_tract.nunique():,}")
log(f"  Years: {sorted(pan.activity_year.unique())}")

log("\n--- BY YEAR ---")
log(f"{'yr':<6}{'tracts':>8}{'apps':>9}{'inv':>7}{'inv_sh':>8}{'oo_deny':>9}")
for y in sorted(pan.activity_year.unique()):
    s = pan[pan.activity_year == y]
    log(f"{y:<6}{len(s):>8}{int(s.total_apps.sum()):>9}{int(s.inv.sum()):>7}"
        f"{s.inv.sum()/max(s.total_apps.sum(),1):>8.3f}{s.oo_deny.sum()/max(s.oo.sum(),1):>9.3f}")

thin = (pan.inv < 5).mean()
log(f"\n  Tract-years with <5 investor loans: {thin:.1%}")

open(os.path.join(OUT, "filtering_log.txt"), "w").write("\n".join(L))
log(f"\nSaved to: {OUT}")
