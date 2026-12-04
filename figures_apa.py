#!/usr/bin/env python3
"""
Generate the figures for the Delaware HMDA study.

Reads the tract-year panel and the summary tables written by the analysis
scripts and draws each figure as a 300 dpi PNG. Figure numbers, titles and
notes are not drawn here; those are document text set in the manuscript.

Internal figure text follows APA 7th edition: a sans-serif typeface at no
smaller than 8 point. Every multi-series figure is distinguished by marker
shape or fill pattern as well as by colour, so the figures remain readable
in grayscale.

    python3 figures_apa.py [folder]

Expects, inside the folder given (default: the working directory):
    tract_year_panel.csv            the tract-year panel
    loanlevel_output/table_*.csv    summary tables from loanlevel.py

Writes seven PNGs to ./figures/, named for the figure numbers used in the
manuscript:
    fig1_investor_share.png         investor share by year
    fig2_denial_by_race.png         denial rate by race by year
    fig3_specification_curve.png    race coefficient across M1-M8
    fig4_investor_vs_denial.png     investor share vs denial rate
    fig5_gap_by_year.png            unadjusted and adjusted gap by year
    fig6_denial_reasons.png         stated denial reason by race
    figA1_terciles.png              denial rate by investor-share tercile

Requires:  python3 -m pip install matplotlib pandas numpy scipy
"""

import os
import sys
import glob
import numpy as np
import pandas as pd
from scipy import stats

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

SRC = os.path.abspath(sys.argv[1]) if len(sys.argv) > 1 else os.getcwd()
TAB_IN = os.path.join(SRC, "loanlevel_output")
FIGDIR = os.path.join(SRC, "figures")
os.makedirs(FIGDIR, exist_ok=True)

if not os.path.isdir(TAB_IN):
    sys.exit("Not found: " + TAB_IN + "\nRun loanlevel.py first.")


def load(name):
    p = os.path.join(TAB_IN, name)
    if not os.path.exists(p):
        sys.exit("Missing " + p + "\nRe-run loanlevel.py to regenerate it.")
    return pd.read_csv(p)


def find_panel():
    """The tract-year panel moves around depending on which script wrote it."""
    cands = ["tract_year_panel.csv", "panel.csv",
             os.path.join("hmda_output", "tract_year_panel.csv"),
             os.path.join("loanlevel_output", "tract_year_panel.csv")]
    for c in cands:
        p = os.path.join(SRC, c)
        if os.path.exists(p):
            return p
    hits = glob.glob(os.path.join(SRC, "**", "*tract_year_panel*.csv"),
                     recursive=True)
    if hits:
        return hits[0]
    sys.exit("Could not find the tract-year panel CSV under " + SRC)


# ======================================================================
# PART 1 -- FIGURES
# ======================================================================
# APA 7: text inside a figure uses a sans-serif typeface between 8 and
# 14 points. The figure number and title are document text placed above
# the image, so no title is drawn here. The note is document text too.
plt.rcParams.update({
    "font.family": "sans-serif",
    "font.sans-serif": ["DejaVu Sans", "Helvetica", "Arial"],
    "font.size": 9,
    "axes.labelsize": 9.5,
    "axes.titlesize": 10,
    "xtick.labelsize": 9,
    "ytick.labelsize": 9,
    "legend.fontsize": 9,
    "axes.edgecolor": "#333333", "axes.linewidth": 0.8,
    "axes.grid": True, "grid.color": "#DDDDDD", "grid.linewidth": 0.6,
    "axes.axisbelow": True,
    "figure.dpi": 300, "savefig.dpi": 300,
})

DARK = "#8B2231"
MID = "#B0707A"
GREY = "#555555"
ANN = 8          # smallest text anywhere in a figure: the APA floor


def save(fig, n, name):
    path = os.path.join(FIGDIR, "fig%s_%s.png" % (n, name))
    fig.tight_layout()
    fig.savefig(path, bbox_inches="tight", facecolor="white")
    plt.close(fig)
    print("  fig%s_%s.png" % (n, name))
    return path

panel_path = find_panel()
print("Panel: " + panel_path)
d = pd.read_csv(panel_path)
d["census_tract"] = d["census_tract"].astype(str)
yr = sorted(d.activity_year.unique())

# --- Figure 1: investor share over time -------------------------------
inv = [d[d.activity_year == y].inv.sum() /
       d[d.activity_year == y].total_apps.sum() * 100 for y in yr]
n_all = int(d.total_apps.sum())

fig, ax = plt.subplots(figsize=(6.0, 3.6))
ax.plot(yr, inv, color=DARK, lw=2, marker="o", ms=6, zorder=3)
for x, v in zip(yr, inv):
    ax.annotate("%.1f" % v, (x, v), textcoords="offset points",
                xytext=(0, 9), ha="center", fontsize=ANN, color="#222222")
ax.set_xlabel("Year")
ax.set_ylabel("Investor share of applications (%)")
ax.set_ylim(min(inv) - 0.8, max(inv) + 1.0)
save(fig, "1", "investor_share")

# --- Figure 2: denial rate by race over time --------------------------
bl = [d[d.activity_year == y].oo_black_deny.sum() /
      d[d.activity_year == y].oo_black.sum() * 100 for y in yr]
wh = [d[d.activity_year == y].oo_white_deny.sum() /
      d[d.activity_year == y].oo_white.sum() * 100 for y in yr]
n_oo_bw = int(d.oo_black.sum() + d.oo_white.sum())

fig, ax = plt.subplots(figsize=(6.0, 3.9))
ax.plot(yr, bl, color=DARK, lw=2, marker="o", ms=6,
        label="Black applicants", zorder=3)
ax.plot(yr, wh, color=GREY, lw=2, marker="s", ms=6, ls="--",
        label="White applicants", zorder=3)
ax.fill_between(yr, bl, wh, color=DARK, alpha=0.10, zorder=1)
for seq, dy, ha in ((bl, 9, "right"), (wh, -14, "right")):
    ax.annotate("%.1f" % seq[0], (yr[0], seq[0]), xytext=(-4, dy),
                textcoords="offset points", fontsize=ANN, ha=ha,
                color="#222222")
    ax.annotate("%.1f" % seq[-1], (yr[-1], seq[-1]),
                xytext=(5, 2 if dy > 0 else -5),
                textcoords="offset points", fontsize=ANN, color="#222222")
ax.set_xlabel("Year")
ax.set_ylabel("Denial rate (%)")
ax.legend(frameon=False, loc="upper left")
ax.set_ylim(min(wh) - 3, max(bl) + 4)
save(fig, "2", "denial_by_race")

# --- Figure 3: investor share vs denial rate --------------------------
s = d.dropna(subset=["investor_share", "oo_denial_rate"])
s = s[s.total_apps >= 20]
sl, ic, r_, p_, se_ = stats.linregress(s.investor_share * 100,
                                       s.oo_denial_rate * 100)

fig, ax = plt.subplots(figsize=(6.0, 4.0))
ax.scatter(s.investor_share * 100, s.oo_denial_rate * 100, s=11,
           color=GREY, alpha=0.35, linewidths=0, zorder=2)
xs = np.linspace(0, s.investor_share.max() * 100, 50)
ax.plot(xs, ic + sl * xs, color=DARK, lw=2, zorder=3)
ax.set_xlabel("Investor share of applications in tract-year (%)")
ax.set_ylabel("Owner-occupant denial rate (%)")
ax.text(0.97, 0.96,
        "Slope = %+.3f\nr = %+.3f\np = %.3f\nn = %s"
        % (sl, r_, p_, "{:,}".format(len(s))),
        transform=ax.transAxes, ha="right", va="top", fontsize=ANN + 0.5,
        bbox=dict(boxstyle="round,pad=0.45", fc="white", ec="#CCCCCC",
                  lw=0.8))
ax.set_xlim(-1, s.investor_share.max() * 100 + 2)
save(fig, "4", "investor_vs_denial")

# --- Figure 4: denial rate by investor-share tercile ------------------
cs = d.dropna(subset=["investor_share"]).copy()
cut = cs.investor_share.quantile([1 / 3, 2 / 3]).to_numpy()
cs["terc"] = pd.qcut(cs.investor_share, 3, labels=["Low", "Medium", "High"])
g = cs.groupby("terc", observed=True).agg(
    deny=("oo_deny", "sum"), tot=("oo", "sum"),
    bdeny=("oo_black_deny", "sum"), btot=("oo_black", "sum"),
    wdeny=("oo_white_deny", "sum"), wtot=("oo_white", "sum"))
g["all"] = g.deny / g.tot * 100
g["b"] = g.bdeny / g.btot * 100
g["w"] = g.wdeny / g.wtot * 100

fig, ax = plt.subplots(figsize=(6.0, 4.0))
x = np.arange(3)
w = 0.26
bars = [
    ax.bar(x - w, g["b"], w * 0.92, color=DARK, label="Black", zorder=3),
    ax.bar(x, g["all"], w * 0.92, color=MID, hatch="..",
           label="All owner-occupants", zorder=3),
    ax.bar(x + w, g["w"], w * 0.92, color=GREY, hatch="///",
           label="White", zorder=3)]
for bb in bars:
    for bar in bb:
        ax.annotate("%.1f" % bar.get_height(),
                    (bar.get_x() + bar.get_width() / 2, bar.get_height()),
                    textcoords="offset points", xytext=(0, 3),
                    ha="center", fontsize=ANN)
ax.set_xticks(x)
ax.set_xticklabels(["Low\n(< %.1f%%)" % (cut[0] * 100),
                    "Medium\n(%.1f-%.1f%%)" % (cut[0] * 100, cut[1] * 100),
                    "High\n(> %.1f%%)" % (cut[1] * 100)])
ax.set_xlabel("Investor share tercile")
ax.set_ylabel("Denial rate (%)")
ax.legend(frameon=False, ncol=3, loc="upper center",
          bbox_to_anchor=(0.5, -0.20))
ax.set_ylim(0, max(g["b"]) + 4)
save(fig, "A1", "terciles")

# --- Figure 5: specification curve ------------------------------------
M = load("table_models.csv")
SHORT = ["Race only", "+ Year", "+ Financials", "+ Loan and applicant",
         "+ Tract traits", "+ Tract FE", "+ Lender FE",
         "+ Lender and tract FE"][:len(M)]
tags = [r.model.split()[0] for _, r in M.iterrows()]

fig, ax = plt.subplots(figsize=(6.4, 4.2))
ypos = np.arange(len(M))[::-1]
ax.errorbar(M.gap_pp, ypos,
            xerr=[M.gap_pp - M.lo_pp, M.hi_pp - M.gap_pp],
            fmt="o", ms=6, color=DARK, ecolor=GREY, elinewidth=1.4,
            capsize=3, zorder=3)
ax.axvline(0, color="#000000", lw=1.0, ls=":", zorder=2)
for yv, gp, pv in zip(ypos, M.gap_pp, M.p):
    star = "***" if pv < .001 else "**" if pv < .01 else "*" if pv < .05 else ""
    ax.annotate("%+.2f%s" % (gp, star), (gp, yv),
                textcoords="offset points", xytext=(0, 10), ha="center",
                fontsize=ANN, color="#222222")
ax.set_yticks(ypos)
ax.set_yticklabels(["%s  %s" % (t, s) for t, s in zip(tags, SHORT)])
ax.set_xlabel("Black-White denial gap (percentage points)")
ax.set_ylim(-0.7, len(M) - 0.3)
save(fig, "3", "specification_curve")

# --- Figure 6: denial reasons (horizontal bars) -----------------------
R = load("table_denial_reasons.csv")
R = R.sort_values("black_pct", ascending=True)
ct = R[["white", "black"]].to_numpy(float)
rt, cstot = ct.sum(1), ct.sum(0)
E = np.outer(rt, cstot) / ct.sum()
c2r = ((ct - E) ** 2 / E).sum()
dfr = (ct.shape[0] - 1) * (ct.shape[1] - 1)
Vr = np.sqrt(c2r / ct.sum())
p_r = float(stats.chi2.sf(c2r, dfr))

fig, ax = plt.subplots(figsize=(6.4, 4.6))
y = np.arange(len(R))
h = 0.38
b1 = ax.barh(y + h / 2, R.black_pct, h * 0.94, color=DARK,
             label="Black applicants", zorder=3)
b2 = ax.barh(y - h / 2, R.white_pct, h * 0.94, color=GREY, hatch="///",
             label="White applicants", zorder=3)
for bb in (b1, b2):
    for bar in bb:
        ax.annotate("%.1f" % bar.get_width(),
                    (bar.get_width(), bar.get_y() + bar.get_height() / 2),
                    textcoords="offset points", xytext=(3, 0),
                    va="center", fontsize=ANN, color="#222222")
ax.set_yticks(y)
ax.set_yticklabels(R.reason)
ax.set_xlabel("Share of that group's denials (%)")
ax.set_xlim(0, max(R.black_pct.max(), R.white_pct.max()) + 5)
ax.grid(axis="y", visible=False)
ax.legend(frameon=False, loc="lower right")
save(fig, "6", "denial_reasons")

# --- Figure 7: raw vs adjusted gap by year ----------------------------
Y = load("table_gap_by_year.csv")
tsl, tic, tr, tp, tse = stats.linregress(Y.year, Y.adj_pp)

fig, ax = plt.subplots(figsize=(6.2, 3.9))
ax.plot(Y.year, Y.raw_pp, color=DARK, lw=2, marker="o", ms=6,
        label="Unadjusted gap", zorder=3)
ax.plot(Y.year, Y.adj_pp, color=GREY, lw=2, marker="s", ms=6, ls="--",
        label="Adjusted gap (same tract, full controls)", zorder=3)
ax.fill_between(Y.year, Y.adj_pp - 1.96 * Y.se_pp,
                Y.adj_pp + 1.96 * Y.se_pp, color=GREY, alpha=0.15, zorder=1)
ax.axhline(0, color="#000000", lw=0.9, ls=":", zorder=2)
ax.set_xlabel("Year")
ax.set_ylabel("Black-White denial gap (percentage points)")
ax.legend(frameon=False, loc="lower left")
lo = float(np.nanmin(Y.adj_pp - 1.96 * Y.se_pp))
ax.set_ylim(min(-0.4, lo - 1.2), float(Y.raw_pp.max()) + 2.2)
save(fig, "5", "gap_by_year")


# ======================================================================

print("\nFigures written to " + FIGDIR)
