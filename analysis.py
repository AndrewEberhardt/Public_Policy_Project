"""Workplace parking pricing and commuting mode: reproducible analysis script.

Inputs : parking_data.csv, transit_access.csv (same folder as this script).
Run    : python analysis.py   (Python 3 with pandas, numpy, statsmodels, matplotlib; about 5 seconds)

How to find each result of the technical report
- Every table of the report has the same number here: output/tables/table_<number>.csv (and .md, with the note
  printed under the table): A1, B1, B2, B3, B4, C1, C2, C3, C4, D1, D2, E1, E2, F1.
- Figure D1: output/figures/figure_D1.pdf (and .png).
- Every number quoted in the text of the report and of the policy memo (cleaning counts, validation statistics,
  confidence intervals, scenario comments, policy comparison): output/results.txt, one line per result, tagged by
  part of the report ([Cleaning], [Groups], [A], [B], [B1], [B2], [B3], [C], [C2], [C3], [D], [E], [F]); the same lines are printed
  to the console.
- The script follows the project guidelines: section 0 (cleaning), then Parts A to F, each opened by a banner
  listing what it produces, and one "# --- Table X" heading per table. Every table is also printed when it is made.

Rounding conventions (identical throughout the report)
- shares and rates in %        : 1 decimal
- changes in percentage points : 1 decimal
- elasticities                 : 2 decimals
- regression coefficients      : 3 decimals (standard errors in parentheses)
- days per week                : 2 decimals
- CHF amounts                  : rounded to the franc (revenue to the thousand CHF)
- burden (% of income)         : 2 decimals
- decimal separator            : point everywhere (tables and text); thousands separated by "'" (80'800 CHF)
- transit index (Table A1)     : score out of 100 with 1 decimal, PT/car ratio with 2 decimals, times in minutes
"""
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import statsmodels.formula.api as smf

# =============================================================================
# SETTINGS AND HELPER FUNCTIONS
# =============================================================================
ROOT = Path(__file__).resolve().parent
OUT = ROOT / "output"
TAB = OUT / "tables"
FIG = OUT / "figures"
TAB.mkdir(parents=True, exist_ok=True)
FIG.mkdir(parents=True, exist_ok=True)

WEEKS = 46                      # working weeks per year
WORKDAYS = 5                    # cars parked on an average day = car days per employee x employees / 5
FEE_2024, FEE_2025 = 2.0, 4.0   # Lausanne fee
SCENARIOS = [4, 5, 6, 8, 10]    # CHF per day, 4 = 2025 baseline
# recommended policy (Part F): two-price fee, Lausanne only, one criterion (transit access). Reduced rate (= 2025 fee)
# for employees living in a municipality with poor transit access; standard rate for all others: RECO_STD in 2026,
# RECO_STEP2 in 2027 (both steps announced in advance). The additional revenue funds public transport vouchers for
# poor access employees, whatever their commuting choice.
RECO_STD, RECO_REDUCED, RECO_STEP2 = 6.0, 4.0, 8.0
N_BOOT = 999                    # bootstrap draws (Table C3)
RNG = np.random.default_rng(2026)


def reduced_rate(frame):
    """Eligibility for the reduced rate of the recommended policy (Part F): poor transit access only."""
    return (frame.transit_class == "Poor").to_numpy()


def reduced_rate_draft(frame):
    """Eligibility in the group's earlier draft (Part F, options D and E): poor access, 2+ children under 16 outside
    good access, or lowest income tercile."""
    return ((frame.transit_class == "Poor") | ((frame.n_children >= 2) & (frame.transit_class != "Good"))
            | (frame.income_tercile == "T1 (low)")).to_numpy()


def reco_fee(frame, standard=RECO_STD):
    """Daily fee of each employee under the recommended policy (standard = RECO_STD in 2026, RECO_STEP2 in step 2)."""
    return np.where(reduced_rate(frame), RECO_REDUCED, standard).astype(float)


LOG = []


def note(*args):
    """Record a number quoted in the text of the report or memo (printed and written to output/results.txt)."""
    line = " ".join(str(a) for a in args)
    LOG.append(line)
    print(line)


TABLE_NOTES = {}   # notes printed under tables (also written to the .md files)


def save(df, name, index=False, table_note=None):
    """Write a table to output/tables/<name>.csv and .md (with its note) and print it."""
    print(f"\n----- {name} -----\n{df.to_string(index=index)}\n")
    df.to_csv(TAB / f"{name}.csv", index=index)
    d = df.reset_index() if index else df
    lines = ["| " + " | ".join(map(str, d.columns)) + " |", "|" + "---|" * d.shape[1]]
    lines += ["| " + " | ".join(map(str, r)) + " |" for r in d.itertuples(index=False)]
    if table_note:
        TABLE_NOTES[name] = table_note
        lines += ["", table_note]
    (TAB / f"{name}.md").write_text("\n".join(lines) + "\n")


def chf(x):
    """CHF amount rounded to the franc, thousands separated by "'" (the point is reserved for decimals)."""
    return f"{x:,.0f}".replace(",", "'")


def pct(x):
    return f"{100 * x:.1f}"


def stars(p):
    return "***" if p < 0.01 else "**" if p < 0.05 else "*" if p < 0.1 else ""


# =============================================================================
# 0. DATA LOADING AND CLEANING
#   Data issues: municipality labels, missing income, car days > 5; derived variables and groups
# =============================================================================
raw = pd.read_csv(ROOT / "parking_data.csv")
df = raw.copy()

# 0.1 Municipalities: 62 labels -> 39 municipalities (inconsistent case and hyphens)
def commune_key(s):
    return s.str.upper().str.replace("-", " ", regex=False).str.strip()

df["commune_key"] = commune_key(df.home_commune)
canon = (df.groupby("commune_key").home_commune
         .agg(lambda s: s[s != s.str.upper()].mode().iloc[0]))   # most frequent mixed-case spelling
df["home_commune"] = df.commune_key.map(canon)
note(f"[Cleaning] raw municipality labels: {raw.home_commune.nunique()}, after harmonisation: "
     f"{df.home_commune.nunique()}")
moved = df.groupby("employee_id").home_commune.nunique().gt(1).sum()
note(f"[Cleaning] employees changing municipality between 2024 and 2025 after harmonisation: {moved}")

# 0.2 Missing income: imputed from the same employee's other year (income is identical across years for every
# employee observed twice), otherwise median full-time-equivalent income x fte
inc_varies = (df.dropna(subset=["gross_income_chf"]).groupby("employee_id").gross_income_chf.nunique() > 1).sum()
note(f"[Cleaning] employees whose observed income differs between years: {inc_varies}")
n_missing = df.gross_income_chf.isna().sum()
df["gross_income_chf"] = df.groupby("employee_id").gross_income_chf.transform(lambda s: s.fillna(s.mean()))
still = df.gross_income_chf.isna()
med_fte_income = (df.gross_income_chf / df.fte).median()
df.loc[still, "gross_income_chf"] = (med_fte_income * df.loc[still, "fte"]).round(-2)
note(f"[Cleaning] missing income: {n_missing} rows; imputed from the other year: {n_missing - still.sum()}; "
     f"imputed with the full-time-equivalent median: {still.sum()} rows ({still.sum() // 2} employees)")

# 0.3 Car days out of range (E1001 in 2025: 7.4 > 5): capped at 5
bad = df.car_days_per_week > 5
note(f"[Cleaning] car_days_per_week > 5: {df.loc[bad, ['employee_id', 'year', 'car_days_per_week']].values.tolist()} "
     "-> capped at 5")
df["car_days_raw"] = df.car_days_per_week
df.loc[bad, "car_days_per_week"] = 5.0

# 0.4 Consistency checks
assert (df.uses_car == (df.main_mode == "car")).all()
assert ((df.uses_car == 1) == (df.car_days_per_week > 0)).all()
assert not df.duplicated(["employee_id", "year"]).any()
for c in ["site", "distance_km", "age", "gender", "n_children", "fte", "home_postcode"]:
    assert df.groupby("employee_id")[c].nunique().max() == 1, c
note("[Cleaning] age identical in 2024 and 2025 for every employee (age measured once)")

# 0.5 Derived variables
df["post"] = (df.year == 2025).astype(int)
df["lausanne"] = (df.site == "Lausanne").astype(int)
df["log_fee"] = np.log(df.parking_fee_chf)
df["income_fte"] = df.gross_income_chf / df.fte
emp = df[df.year == 2024].set_index("employee_id")
terc = pd.qcut(emp.income_fte, 3, labels=["T1 (low)", "T2 (middle)", "T3 (high)"])
df["income_tercile"] = df.employee_id.map(terc)
cuts = emp.income_fte.quantile([1 / 3, 2 / 3]).round(-2)
note(f"[Groups] full-time-equivalent income tercile cut-offs: {chf(cuts.iloc[0])} and {chf(cuts.iloc[1])} CHF")
df["children_group"] = df.n_children.map({0: "0 children", 1: "1 child", 2: "2 or more children"})
df["income_c"] = (df.income_fte - emp.income_fte.mean()) / 10_000   # centred, in CHF 10,000
df["log_dist"] = np.log(df.distance_km)
df["female"] = (df.gender == "F").astype(int)
df["age_c"] = df.age - emp.age.mean()


# =============================================================================
# PART A. TRANSIT ACCESSIBILITY INDEX
#   Score from transit_access.csv (PT/car time ratio, departures 06:00-09:00, first arrival), classes,
#   Table A1, validation paragraph
# =============================================================================
ta = pd.read_csv(ROOT / "transit_access.csv")
first = ta.first_arrival.str[:2].astype(int) * 60 + ta.first_arrival.str[3:].astype(int)


def transit_index(w_ratio, w_dep, w_first):
    """Weighted mean of z-scores rescaled 0 (worst) to 100 (best), and classes = score terciles computed separately
    for each site (Lausanne municipalities among themselves, Sion likewise)."""
    z = lambda x: (x - x.mean()) / x.std()
    s = w_ratio * z(-np.log(ta.pt_car_ratio)) + w_dep * z(np.log(ta.departures_06_09)) + w_first * z(-first)
    s = 100 * (s - s.min()) / (s.max() - s.min())
    c = s.groupby(ta.site).transform(lambda x: pd.qcut(x, 3, labels=["Poor", "Medium", "Good"]).astype(str))
    return s, c


# weights: arrival around 08:00 (PT/car ratio) = departures 06:00-09:00 > first arrival
score, cls = transit_index(0.4, 0.4, 0.2)
assert np.allclose(score.round(1), ta.transit_score, atol=0.051), "recomputed score differs from the file"
assert (cls == ta.transit_class).all(), "recomputed classes differ from the file"
for site, s in score.groupby(ta.site):
    note(f"[A] transit score tercile cut-offs, {site}: {s.quantile(1 / 3):.1f} and {s.quantile(2 / 3):.1f}")

ta["commune_key"] = commune_key(ta.home_commune)
assert set(df.commune_key) == set(ta.commune_key), "municipalities without an index"
df = df.merge(ta[["site", "commune_key", "transit_score", "transit_class", "car_km_osrm"]],
              on=["site", "commune_key"], how="left", validate="many_to_one")
assert df.transit_class.notna().all()
ORDER_T = ["Good", "Medium", "Poor"]
df["transit_class"] = pd.Categorical(df.transit_class, ORDER_T, ordered=True)

n_emp = df[df.year == 2024].groupby("home_commune").size()
# municipality names with accents, for display only
ACCENTS = {"Chavannes-pres-Renens": "Chavannes-près-Renens", "Mezieres": "Mézières", "Vetroz": "Vétroz",
           "Savieze": "Savièse", "Heremence": "Hérémence", "Evolene": "Evolène"}

# --- Table A1: summary by site and class, every municipality named (municipality-level data: transit_access.csv)
ta_d = ta.assign(first_min=first, Municipality=ta.home_commune.replace(ACCENTS),
                 n_employes=ta.home_commune.map(n_emp))
rows = []
for site in ["Lausanne", "Sion"]:
    for c in ORDER_T:
        g = ta_d[(ta_d.site == site) & (ta_d.transit_class == c)].sort_values("transit_score", ascending=False)
        fm = int(round(g.first_min.median()))
        rows.append({"Site": site, "Class": c, "Municipalities": len(g), "Employees": int(g.n_employes.sum()),
                     "PT/car ratio (median)": f"{g.pt_car_ratio.median():.2f}",
                     "Departures 06:00-09:00 (median)": f"{g.departures_06_09.median():.1f}",
                     "First arrival (median)": f"{fm // 60:02d}:{fm % 60:02d}",
                     "Score (min-max)": f"{g.transit_score.min():.1f}-{g.transit_score.max():.1f}",
                     "Municipalities (by decreasing score)": ", ".join(g.Municipality)})
tA1_summary = pd.DataFrame(rows)
save(tA1_summary, "table_A1")

# --- Validation: correlations with reported distance and class ordering
dist_c = df[df.year == 2024].groupby(["site", "commune_key"]).distance_km.mean()
v = ta.set_index(["site", "commune_key"]).join(dist_c)
note(f"[A] correlation OSRM distance vs mean reported distance by municipality: "
     f"{v.car_km_osrm.corr(v.distance_km):.2f}")
note(f"[A] correlation transit score vs mean reported distance: {v.transit_score.corr(v.distance_km):.2f}")
note("[A] employees by class and site:\n" +
     pd.crosstab(df[df.year == 2024].site, df[df.year == 2024].transit_class).to_string())

# Validation (behavioural plausibility): 2024 car share and distance by class, before any fee change
d24 = df[df.year == 2024]
val = (d24.groupby(["site", "transit_class"], observed=True)
       .agg(car_share=("uses_car", "mean"), distance=("distance_km", "mean"), n=("uses_car", "size")))
val["car_share"] = val.car_share.map(pct)
val["distance"] = val.distance.map("{:.1f}".format)
note("[A] 2024 car share (%), mean reported distance (km) and employees, by site and class:\n" + val.to_string())
rho = ta.set_index(["site", "commune_key"]).transit_score.rank().corr(
    d24.groupby(["site", "commune_key"]).uses_car.mean().rank())
note(f"[A] Spearman rank correlation transit score vs 2024 car share by municipality: {rho:.2f}")

# Validation (robustness to the weights): equal weights, and ratio-only score
for label, w in [("equal weights (1/3 each)", (1 / 3, 1 / 3, 1 / 3)), ("PT/car ratio only", (1, 0, 0))]:
    s_alt, c_alt = transit_index(*w)
    changed = ta.home_commune[c_alt != ta.transit_class].replace(ACCENTS).tolist()
    note(f"[A] sensitivity, {label}: Spearman with the main score {s_alt.rank().corr(score.rank()):.2f}; "
         f"municipalities changing class: {len(changed)} of {len(ta)} ({', '.join(changed) or 'none'})")


# =============================================================================
# PART B. EXTENSIVE MARGIN: MODE CHOICE (uses_car)
#   Table B1 mode shares and flows, change in pp and elasticity, Table B2 heterogeneity,
#   Table B3 linear probability model in 4 specifications (Table B4, group effects, is built in Part C)
# =============================================================================
LS = df[df.site == "Lausanne"]
SI = df[df.site == "Sion"]
DLOGFEE = np.log(FEE_2025 / FEE_2024)

# --- Table B1: mode shares by site and year, gross flows
rows = []
for site, g in df.groupby("site"):
    for y, gy in g.groupby("year"):
        sh = gy.main_mode.value_counts(normalize=True)
        rows.append({"Site": site, "Year": y, "Fee (CHF/day)": f"{gy.parking_fee_chf.iloc[0]:g}", "N": len(gy),
                     "Car (%)": pct(sh.get("car", 0)), "Bus (%)": pct(sh.get("bus", 0)),
                     "Bike (%)": pct(sh.get("bike", 0))})
tB1 = pd.DataFrame(rows)

w = df.pivot(index="employee_id", columns="year", values="uses_car")
w["site"] = df[df.year == 2024].set_index("employee_id").site
flows = w.groupby("site").apply(lambda g: pd.Series({
    "Car -> other": int(((g[2024] == 1) & (g[2025] == 0)).sum()),
    "Other -> car": int(((g[2024] == 0) & (g[2025] == 1)).sum()),
}), include_groups=False)
flows["Net change"] = flows["Other -> car"] - flows["Car -> other"]
for site in ["Lausanne", "Sion"]:
    s0 = df[(df.site == site) & (df.year == 2024)].uses_car.mean()
    s1 = df[(df.site == site) & (df.year == 2025)].uses_car.mean()
    flows.loc[site, "Change in car share (pp)"] = f"{100 * (s1 - s0):.1f}"
    flows.loc[site, "Change in car share (%)"] = f"{100 * (s1 / s0 - 1):.1f}"
tB1 = tB1.merge(flows.astype(str).reset_index().rename(columns={"site": "Site"}), on="Site")
tB1.loc[tB1["Year"] == 2024, flows.columns] = ""
save(tB1, "table_B1")

# 2025 mode of Lausanne drivers who leave the car
mw = LS.pivot(index="employee_id", columns="year", values="main_mode")
note("[B1] Lausanne, 2025 mode of 2024 drivers who leave the car:",
     mw[(mw[2024] == "car") & (mw[2025] != "car")][2025].value_counts().to_dict())


# --- Change in the car share: percentage points and elasticity
def ext_stats(g):
    s0 = g[g.year == 2024].uses_car.mean()
    s1 = g[g.year == 2025].uses_car.mean()
    return s0, s1, 100 * (s1 - s0), np.log(s1 / s0) / DLOGFEE


s0, s1, dpp, e_ext = ext_stats(LS)
s0S, s1S, dppS, _ = ext_stats(SI)
note(f"[B] Lausanne: car share {pct(s0)} % -> {pct(s1)} %; {dpp:.1f} pp; extensive elasticity {e_ext:.2f}")
note(f"[B] Sion: car share {pct(s0S)} % -> {pct(s1S)} %; {dppS:.1f} pp")
note(f"[B] Lausanne net of Sion: {dpp - dppS:.1f} pp")

# --- Table B2: heterogeneity (Lausanne)
GROUPS = [("Transit access", "transit_class", ORDER_T),
          ("Income tercile (FTE)", "income_tercile", ["T1 (low)", "T2 (middle)", "T3 (high)"]),
          ("Children < 16", "children_group", ["0 children", "1 child", "2 or more children"])]


def by_group(data):
    """(dimension, group, subsample) for the whole sample and each group of Tables B2, C1 and E1."""
    return [("Overall", "All", data)] + [(t, lev, data[data[v] == lev]) for t, v, levels in GROUPS for lev in levels]


rows = []
for t, l, g in by_group(LS):
    a, b, d_, e = ext_stats(g)
    rows.append({"Dimension": t, "Group": l, "N employees": g.employee_id.nunique(), "Car share 2024 (%)": pct(a),
                 "Car share 2025 (%)": pct(b), "Change (pp)": f"{d_:.1f}", "Extensive elasticity": f"{e:.2f}"})
tB2 = pd.DataFrame(rows)
save(tB2, "table_B2", table_note=(
    f"Note: Sample: Lausanne employees only (N = {LS.employee_id.nunique()}), the only site where the fee changed "
    "(CHF 2 to CHF 4); Sion's fee is unchanged, so no elasticity can be computed there, and the common 2024-2025 "
    "trend is handled with Sion as comparison site in Table B3. Balanced panel: the same employees are observed in "
    "both years and group membership is fixed. Descriptive before-after estimates, not model-implied effects (see "
    "Table B3, column d). Car share = share of employees whose main mode is car (uses_car = 1), in %. Change (pp) = "
    "2025 share minus 2024 share, in percentage points. Extensive elasticity = ln(share 2025 / share 2024) / ln(4 / 2). "
    "Groups: transit access = terciles of the Part A score computed within each site (Good, Medium, Poor); income "
    f"tercile = terciles of gross income / FTE over all 1'000 employees (cut-offs CHF {chf(cuts.iloc[0])} and "
    f"CHF {chf(cuts.iloc[1])}), hence unequal group sizes in Lausanne; children = children under 16 in the "
    "household (2 = 2 or more). N employees = number of employees in the group (each observed twice)."))
# low income employees with good transit access (argument against an income criterion, Part F)
low_good = LS[(LS.income_tercile == "T1 (low)") & (LS.transit_class == "Good")]
a, b, d_, _ = ext_stats(low_good)
note(f"[B2] Lausanne, low income (T1) with good transit access (n = {low_good.employee_id.nunique()}): "
     f"car share {pct(a)} % -> {pct(b)} % ({d_:.1f} pp)")


# --- Table B3: linear probability model, equation (1)
def fit(formula, data):
    return smf.ols(formula, data=data).fit(cov_type="cluster", cov_kwds={"groups": data.employee_id})


# transit classes are terciles within each site (Part A), so "Poor" does not mean the same level of access in Lausanne
# and Sion: the class effects are allowed to differ by site (C(transit_class):lausanne). Sion then only provides the
# common 2024-2025 trend, whatever the definition of its classes.
CTRL = ("C(transit_class, Treatment('Good')) + C(transit_class, Treatment('Good')):lausanne"
        " + income_c + C(n_children) + log_dist + age_c + female + C(fte)")
INTER = ("log_fee:C(transit_class, Treatment('Good')) + log_fee:income_c + log_fee:C(n_children)")


def four_specs(dep, data_all):
    lau = data_all[data_all.site == "Lausanne"]
    return {
        "(a) Lausanne": fit(f"{dep} ~ log_fee", lau),
        "(b) + Sion": fit(f"{dep} ~ log_fee + lausanne + post", data_all),
        "(c) + controls": fit(f"{dep} ~ log_fee + lausanne + post + {CTRL}", data_all),
        "(d) + interactions": fit(f"{dep} ~ log_fee + lausanne + post + {CTRL} + {INTER}", data_all),
    }


LABELS = [
    ("log_fee", "log(fee)"),
    ("log_fee:C(transit_class, Treatment('Good'))[T.Medium]", "log(fee) x Medium access"),
    ("log_fee:C(transit_class, Treatment('Good'))[T.Poor]", "log(fee) x Poor access"),
    ("log_fee:income_c", "log(fee) x income (FTE, CHF 10'000)"),
    ("log_fee:C(n_children)[T.1]", "log(fee) x 1 child"),
    ("log_fee:C(n_children)[T.2]", "log(fee) x 2 or more children"),
    ("lausanne", "Lausanne site"),
    ("post", "Year 2025"),
    ("C(transit_class, Treatment('Good'))[T.Medium]", "Medium access"),
    ("C(transit_class, Treatment('Good'))[T.Poor]", "Poor access"),
    ("C(transit_class, Treatment('Good'))[T.Medium]:lausanne", "Medium access x Lausanne"),
    ("C(transit_class, Treatment('Good'))[T.Poor]:lausanne", "Poor access x Lausanne"),
    ("income_c", "Income (FTE, CHF 10'000)"),
    ("C(n_children)[T.1]", "1 child"),
    ("C(n_children)[T.2]", "2 or more children"),
    ("log_dist", "log(distance km)"),
    ("age_c", "Age (years)"),
    ("female", "Female"),
    ("C(fte)[T.0.8]", "FTE 0.8"),
    ("C(fte)[T.1.0]", "FTE 1.0"),
    ("Intercept", "Constant"),
]


def reg_table(models, extra_rows):
    """One row per variable: coefficient, stars and clustered standard error in the same cell (compact table)."""
    rows = []
    for key, lab in LABELS:
        if not any(key in m.params for m in models.values()):
            continue
        row = {"Variable": lab}
        for name, m in models.items():
            row[name] = (f"{m.params[key]:.3f}{stars(m.pvalues[key])} ({m.bse[key]:.3f})"
                         if key in m.params else "")
        rows.append(row)
    for lab, fun in extra_rows:
        rows.append({"Variable": lab, **{n: fun(m) for n, m in models.items()}})
    rows.append({"Variable": "Observations", **{n: f"{int(m.nobs)}" for n, m in models.items()}})
    rows.append({"Variable": "Employees (clusters)",
                 **{n: f"{m.model.data.frame.employee_id.nunique()}" for n, m in models.items()}})
    rows.append({"Variable": "R2", **{n: f"{m.rsquared:.3f}" for n, m in models.items()}})
    return pd.DataFrame(rows)


mB = four_specs("uses_car", df)
L2 = 100 * np.log(2)   # LPM coefficient x L2 = effect of doubling the fee, in pp
tB3 = reg_table(mB, [("Effect of doubling the fee (pp)", lambda m: f"{L2 * m.params['log_fee']:.1f}")])
save(tB3, "table_B3")
for n, m in mB.items():
    b, se = m.params["log_fee"], m.bse["log_fee"]
    note(f"[B3] {n}: coef log(fee) = {b:.3f} (se {se:.3f}); doubling = {L2 * b:.1f} pp "
         f"[95% CI {L2 * (b - 1.96 * se):.1f}; {L2 * (b + 1.96 * se):.1f}]")


def lincom(m, terms):
    """Sum of coefficients (log(fee) + interactions of a group) and its clustered standard error."""
    r = np.array([float(n in terms) for n in m.params.index])
    t = m.t_test(r)
    return float(np.ravel(t.effect)[0]), float(np.ravel(t.sd)[0])


TC = "C(transit_class, Treatment('Good'))"
GROUP_TERMS = [("Reference (Good access, 0 children, mean income)", ["log_fee"]),
               ("Medium transit access", ["log_fee", f"log_fee:{TC}[T.Medium]"]),
               ("Poor transit access", ["log_fee", f"log_fee:{TC}[T.Poor]"]),
               ("1 child", ["log_fee", "log_fee:C(n_children)[T.1]"]),
               ("2 or more children", ["log_fee", "log_fee:C(n_children)[T.2]"])]
for lab, terms in GROUP_TERMS:
    b, se = lincom(mB["(d) + interactions"], terms)
    note(f"[B3] (d) effect of doubling the fee, {lab}: {L2 * b:.1f} pp "
         f"[95% CI {L2 * (b - 1.96 * se):.1f}; {L2 * (b + 1.96 * se):.1f}]")


# =============================================================================
# PART C. INTENSIVE MARGIN (car users only) AND DECOMPOSITION
#   Table C1 days per driver by group, Table C2 log(car days) in 4 specifications, Table B4 group effects
#   (columns d of B3 and C2), Table C4 selection of 2025 drivers, Table C3 decomposition total = ext + int
# =============================================================================
CU = df[df.uses_car == 1].copy()
CU["log_days"] = np.log(CU.car_days_per_week)


def int_stats(g):
    c = g[g.uses_car == 1]
    d0 = c[c.year == 2024].car_days_per_week.mean()
    d1 = c[c.year == 2025].car_days_per_week.mean()
    return d0, d1, np.log(d1 / d0) / DLOGFEE, (c.year == 2024).sum(), (c.year == 2025).sum()


# --- Table C1: days per week among car users, by group (Lausanne)
rows = []
for t, l, g in by_group(LS):
    d0, d1, e, n0, n1 = int_stats(g)
    rows.append({"Dimension": t, "Group": l, "Days/week 2024": f"{d0:.2f}", "Days/week 2025": f"{d1:.2f}",
                 "Intensive elasticity": f"{e:.2f}", "N drivers 2024": n0, "N drivers 2025": n1})
tC1 = pd.DataFrame(rows)
nd0, nd1 = int((LS[LS.year == 2024].uses_car == 1).sum()), int((LS[LS.year == 2025].uses_car == 1).sum())
save(tC1, "table_C1", table_note=(
    f"Note: Sample: Lausanne car users only (uses_car = 1, i.e. car_days_per_week > 0): {nd0} in 2024 and {nd1} in "
    "2025, the only site where the fee changed (CHF 2 to CHF 4); Sion's fee is unchanged, so no elasticity can be "
    "computed there, and the common 2024-2025 trend is handled with Sion as comparison site in Table C2. The two "
    "years compare different sets of drivers: 2025 drivers are the 2024 drivers who kept driving (no Lausanne "
    "employee switched to car), so the change mixes the response of stayers with the selection of who stays "
    "(discussed with Table C2). Descriptive before-after estimates, not model-implied effects (see Table C2, column d). "
    "Days/week = mean car_days_per_week among car users (one 2025 value of 7.4 capped at 5). Intensive elasticity = "
    "ln(mean days 2025 / mean days 2024) / ln(4 / 2). Groups as in Table B2: transit access = terciles of the Part A "
    "score computed within each site; income tercile = terciles of gross income / FTE over all 1'000 employees "
    f"(cut-offs CHF {chf(cuts.iloc[0])} and CHF {chf(cuts.iloc[1])}); children = children under 16 in the household "
    "(2 = 2 or more). N drivers = number of car users in the group in each year."))
d0, d1, e_int, _, _ = int_stats(LS)
d0S, d1S, _, _, _ = int_stats(SI)
note(f"[C] Lausanne: days per driver {d0:.2f} -> {d1:.2f}; intensive elasticity {e_int:.2f}")
note(f"[C] Sion: days per driver {d0S:.2f} -> {d1S:.2f}")

# --- Table C2: log(car_days_per_week) among car users, equation (2), same 4 specifications as Table B3
mC = four_specs("log_days", CU)
# the coefficient on log(fee) is directly the intensive elasticity (both sides in logs)
tC2 = reg_table(mC, [("Effect of doubling the fee (%)",
                      lambda m: f"{100 * (2 ** m.params['log_fee'] - 1):.1f}")])
save(tC2, "table_C2")
for n, m in mC.items():
    note(f"[C2] {n}: elasticity {m.params['log_fee']:.3f} (se {m.bse['log_fee']:.3f})")


for lab, terms in GROUP_TERMS:   # log-log model: the sum of coefficients is the group's intensive elasticity
    e, se = lincom(mC["(d) + interactions"], terms)
    note(f"[C2] (d) intensive elasticity, {lab}: {e:.2f} [95% CI {e - 1.96 * se:.2f}; {e + 1.96 * se:.2f}]")

# --- Table B4: model-implied effect by group, column (d) of Tables B3 and C2
rows = []
for lab, terms in GROUP_TERMS:
    bB, sB = lincom(mB["(d) + interactions"], terms)
    bC, sC = lincom(mC["(d) + interactions"], terms)
    rows.append({"Group (other characteristics at reference)": lab,
                 "Car use: effect of doubling (pp)": f"{L2 * bB:.1f}",
                 "Car use: 95% CI (pp)": f"{L2 * (bB - 1.96 * sB):.1f} to {L2 * (bB + 1.96 * sB):.1f}",
                 "Days per driver: elasticity": f"{bC:.2f}",
                 "Days per driver: 95% CI": f"{bC - 1.96 * sC:.2f} to {bC + 1.96 * sC:.2f}"})
bI, sI = mB["(d) + interactions"].params["log_fee:income_c"], mB["(d) + interactions"].bse["log_fee:income_c"]
cI, cIs = mC["(d) + interactions"].params["log_fee:income_c"], mC["(d) + interactions"].bse["log_fee:income_c"]
rows.append({"Group (other characteristics at reference)": "Income + CHF 10'000 per FTE (change vs reference)",
             "Car use: effect of doubling (pp)": f"{L2 * bI:+.1f}",
             "Car use: 95% CI (pp)": f"{L2 * (bI - 1.96 * sI):.1f} to {L2 * (bI + 1.96 * sI):.1f}",
             "Days per driver: elasticity": f"{cI:+.3f}",
             "Days per driver: 95% CI": f"{cI - 1.96 * cIs:.3f} to {cI + 1.96 * cIs:.3f}"})
tB4 = pd.DataFrame(rows)
save(tB4, "table_B4", table_note=(
    "Note: linear combinations of the coefficients of column (d) of Tables B3 (car use, linear probability model) "
    "and C2 (log days per driver, car users only): log(fee) plus the relevant interaction. Effect of doubling the "
    "fee on car use = combination x ln 2 x 100, in pp; days per driver: elasticity. Each row changes one "
    "characteristic relative to the reference employee (Good access, 0 children, mean income per FTE). 95% CI from "
    "standard errors clustered by employee."))

# --- Table C4: selection into the car-user sample (2024 vs 2025 drivers, stayers vs leavers)
w_ls = LS.pivot(index="employee_id", columns="year", values="uses_car")
e24 = LS[LS.year == 2024].set_index("employee_id")
stay = w_ls[(w_ls[2024] == 1) & (w_ls[2025] == 1)].index
leave = w_ls[(w_ls[2024] == 1) & (w_ls[2025] == 0)].index
enter = w_ls[(w_ls[2024] == 0) & (w_ls[2025] == 1)].index


note(f"[C] Lausanne drivers: 2024 {len(stay) + len(leave)}, stay {len(stay)}, leave {len(leave)}, "
     f"start driving {len(enter)}")
d25 = LS[LS.year == 2025].set_index("employee_id").car_days_per_week


def profile(ix, days25=True):
    g = e24.loc[ix]
    return {"Employees": f"{len(g)}",
            "Car days/week 2024": f"{g.car_days_per_week.mean():.2f}",
            "Car days/week 2025": f"{d25.loc[ix].mean():.2f}" if days25 else "",
            "Distance (km)": f"{g.distance_km.mean():.1f}",
            "Good transit access (%)": pct((g.transit_class == "Good").mean()),
            "Poor transit access (%)": pct((g.transit_class == "Poor").mean()),
            "FTE income (CHF)": chf(g.income_fte.mean()),
            "Children (mean)": f"{g.n_children.mean():.2f}"}


cu24 = LS[(LS.year == 2024) & (LS.uses_car == 1)].employee_id
# nobody starts driving in Lausanne, so the 2025 drivers are exactly the stayers
assert len(enter) == 0 and set(LS[(LS.year == 2025) & (LS.uses_car == 1)].employee_id) == set(stay)
sel = pd.DataFrame({"All 2024 drivers": profile(cu24.values, days25=False),
                    "Still drive in 2025 (= 2025 drivers)": profile(stay),
                    "Leave the car": profile(leave, days25=False)})
sel.index.name = "Lausanne, characteristics in 2024"
save(sel, "table_C4", index=True)
note("[C] selection (2024 characteristics, Lausanne):\n" + sel.to_string())

# Same drivers in both years (stayers): before-after elasticity without composition change
def stayer_elast(site_df):
    w = site_df.pivot(index="employee_id", columns="year", values="car_days_per_week")
    w = w[(w[2024] > 0) & (w[2025] > 0)]
    return w[2024].mean(), w[2025].mean(), np.log(w[2025].mean() / w[2024].mean()) / DLOGFEE, len(w)


st0L, st1L, e_stay, n_stay = stayer_elast(LS)
st0S, st1S, _, n_stayS = stayer_elast(SI)
note(f"[C] drivers in both years, Lausanne (n = {n_stay}): {st0L:.2f} -> {st1L:.2f} days, elasticity {e_stay:.2f} "
     f"(all drivers: {e_int:.2f}); Sion (n = {n_stayS}): {st0S:.2f} -> {st1S:.2f} days")

# Within-person intensive elasticity (drivers in both years), employee fixed effects
stayers = CU[CU.employee_id.isin(CU.groupby("employee_id").size().loc[lambda s: s == 2].index)]
m_fe = fit("log_days ~ log_fee + post + C(employee_id)", stayers)
note(f"[C] intensive elasticity, drivers in both years, employee + year fixed effects (Lausanne vs Sion): "
     f"{m_fe.params['log_fee']:.3f} (se {m_fe.bse['log_fee']:.3f}), N = {int(m_fe.nobs)}")
# variant without capping E1001: drop the row
m_drop = fit(f"log_days ~ log_fee + lausanne + post + {CTRL}", CU[CU.car_days_raw <= 5])
note(f"[C] specification (c) dropping E1001-2025 instead of capping: {m_drop.params['log_fee']:.3f}")


# --- Table C3: decomposition ln(T) = ln(S) + ln(D), T = car days per employee
def decomp(g):
    out = {}
    for y in (2024, 2025):
        gy = g[g.year == y]
        S = gy.uses_car.mean()
        D = gy[gy.uses_car == 1].car_days_per_week.mean()
        T = gy.car_days_per_week.mean()
        out[y] = (S, D, T)
    return out


def elast(dL, dS=None):
    """elasticities (ext, int, total); if dS, net of the change in Sion (unchanged fee)."""
    e = [np.log(dL[2025][i] / dL[2024][i]) for i in range(3)]
    if dS is not None:
        e = [e[i] - np.log(dS[2025][i] / dS[2024][i]) for i in range(3)]
    return np.array(e) / DLOGFEE


dL, dS = decomp(LS), decomp(SI)
for y in (2024, 2025):
    assert np.isclose(dL[y][0] * dL[y][1], dL[y][2])
e_raw, e_did = elast(dL), elast(dL, dS)


# Cluster bootstrap (employees, drawn within each site)
def boot():
    ids_L = LS.employee_id.unique()
    ids_S = SI.employee_id.unique()
    by_id = {k: g for k, g in df.groupby("employee_id")}
    arrL = {k: by_id[k][["year", "uses_car", "car_days_per_week"]].to_numpy() for k in ids_L}
    arrS = {k: by_id[k][["year", "uses_car", "car_days_per_week"]].to_numpy() for k in ids_S}

    def dec(arr):
        out = {}
        for y in (2024, 2025):
            a = arr[arr[:, 0] == y]
            S = a[:, 1].mean()
            T = a[:, 2].mean()
            out[y] = (S, T / S, T)
        return out

    stackL = np.stack([arrL[k] for k in ids_L])
    stackS = np.stack([arrS[k] for k in ids_S])
    res_raw, res_did = [], []
    for _ in range(N_BOOT):
        bL = stackL[RNG.integers(0, len(ids_L), len(ids_L))].reshape(-1, 3)
        bS = stackS[RNG.integers(0, len(ids_S), len(ids_S))].reshape(-1, 3)
        dl, ds = dec(bL), dec(bS)
        res_raw.append(elast(dl))
        res_did.append(elast(dl, ds))
    return np.array(res_raw), np.array(res_did)


b_raw, b_did = boot()
ci = lambda b: np.percentile(b, [2.5, 97.5], axis=0)
ci_raw, ci_did = ci(b_raw), ci(b_did)

rowsC3 = []
for lab, i in [("Extensive: share of drivers S", 0), ("Intensive: days per driver D", 1),
               ("Total: car days per employee T = S x D", 2)]:
    fmt = (lambda v: f"{100 * v:.1f} %") if i == 0 else (lambda v: f"{v:.2f}")
    rowsC3.append({
        "Margin": lab,
        "Lausanne 2024": fmt(dL[2024][i]), "Lausanne 2025": fmt(dL[2025][i]),
        "Sion 2024": fmt(dS[2024][i]), "Sion 2025": fmt(dS[2025][i]),
        "Elasticity, Lausanne before-after": f"{e_raw[i]:.2f} [{ci_raw[0, i]:.2f}; {ci_raw[1, i]:.2f}]",
        "Elasticity, net of Sion": f"{e_did[i]:.2f} [{ci_did[0, i]:.2f}; {ci_did[1, i]:.2f}]",
    })
tC3 = pd.DataFrame(rowsC3)
save(tC3, "table_C3", table_note=(
    "Note: S = share of car users among all employees of the site; D = mean car_days_per_week among car users; "
    "T = mean car days per week among all employees (0 for non-users), T = S x D. Same employees and years for the "
    "three margins (balanced panel, one 2025 value of 7.4 capped at 5). Elasticity = change in ln(.) divided by "
    "ln(4 / 2), so that extensive + intensive = total exactly. Elasticity, net of Sion = Lausanne elasticity net of "
    "the trend observed in Sion: Sion's fee did not change, so no elasticity can be computed there, and Sion serves "
    "only as comparison site (its 2024-2025 change in ln(.) is subtracted from Lausanne's). 95% confidence "
    f"intervals in brackets: bootstrap by employee, {N_BOOT} draws, drawn separately within each site."))
note(f"[C3] before-after: ext {e_raw[0]:.3f} + int {e_raw[1]:.3f} = {e_raw[0] + e_raw[1]:.3f}; total {e_raw[2]:.3f}")
note(f"[C3] net of Sion: ext {e_did[0]:.3f} + int {e_did[1]:.3f} = {e_did[0] + e_did[1]:.3f}; total {e_did[2]:.3f}")
note(f"[C3] share of the extensive margin in the total (net of Sion): {100 * e_did[0] / e_did[2]:.0f} %")


# =============================================================================
# PART D. 2026 TARIFF SCENARIOS (Lausanne site, CHF 4 baseline, 5, 6, 8, 10)
#   Table D1 forecasts, Table D2 sensitivity, Figure D1, numbers for the assumptions paragraph
# =============================================================================
# --- Central forecast: constant net-of-Sion elasticities (Table C3) applied to the 2025 situation at CHF 4
N_LAU = LS.employee_id.nunique()
S4, D4 = dL[2025][0], dL[2025][1]


def scenario(eps_ext, eps_int, fees=SCENARIOS):
    """Constant elasticities applied from the observed CHF 4 baseline: X(p) = X(4) * (p/4)^eps."""
    rows = []
    for p in fees:
        S = S4 * (p / FEE_2025) ** eps_ext
        D = D4 * (p / FEE_2025) ** eps_int
        T = S * D
        rev = p * T * WEEKS * N_LAU
        rows.append({"fee": p, "S": S, "D": D, "T": T, "rev": rev})
    return pd.DataFrame(rows)


central = scenario(e_did[0], e_did[1])
# alternative forecasts for the sensitivity check (Table D2 and Figure D1)
alt_raw = scenario(e_raw[0], e_raw[1])
lo_ext, hi_ext = ci_did[:, 0]       # sensitivity: 95% CI bounds of the extensive elasticity
lo_int, hi_int = ci_did[:, 1]
alt_lo = scenario(lo_ext, lo_int)   # strong response
alt_hi = scenario(hi_ext, hi_int)   # weak response

# Linear variant from LPM (c): S(p) = S4 + a * ln(p/4)
a_c = mB["(c) + controls"].params["log_fee"]
lpm = central.copy()
lpm["S"] = S4 + a_c * np.log(lpm.fee / FEE_2025)
lpm["T"] = lpm.S * lpm.D
lpm["rev"] = lpm.fee * lpm["T"] * WEEKS * N_LAU

# Heterogeneity-aware variant: elasticities specific to each transit access class (Lausanne before-after, Tables B2
# and C1), applied class by class and aggregated. As the fee rises, the remaining drivers are increasingly those with
# poor transit access, who respond little: the aggregate response slows down (selection, Part C).
eps_cls = {c: (ext_stats(LS[LS.transit_class == c])[3], int_stats(LS[LS.transit_class == c])[2]) for c in ORDER_T}
L25 = LS[LS.year == 2025]


def scenario_by_class(fees=SCENARIOS):
    rows = []
    for p in fees:
        n_drv = days = 0.0
        for c, (ee, ei) in eps_cls.items():
            g = L25[L25.transit_class == c]
            s_c = g.uses_car.mean() * (p / FEE_2025) ** ee
            d_c = g[g.uses_car == 1].car_days_per_week.mean() * (p / FEE_2025) ** ei
            n_drv += s_c * len(g)
            days += s_c * d_c * len(g)
        S = n_drv / len(L25)
        T = days / len(L25)
        rows.append({"fee": p, "S": S, "D": T / S, "T": T, "rev": p * T * WEEKS * N_LAU})
    return pd.DataFrame(rows)


by_class = scenario_by_class()
assert np.isclose(by_class.S.iloc[0], S4) and np.isclose(by_class.rev.iloc[0], central.rev.iloc[0])
share_poor = [(L25[L25.transit_class == "Poor"].uses_car.mean() * (p / FEE_2025) ** eps_cls["Poor"][0]
               * (L25.transit_class == "Poor").sum()) / (by_class.S.iloc[k] * len(L25))
              for k, p in enumerate(SCENARIOS)]

rev_2025_obs = (LS[LS.year == 2025].car_days_per_week.sum() * WEEKS * FEE_2025)
assert np.isclose(central.rev.iloc[0], rev_2025_obs)

# --- Table D1: forecast outcomes by daily fee
tD1 = pd.DataFrame({
    "Fee (CHF/day)": central.fee.map(lambda p: f"{p} (2025)" if p == 4 else f"{p}"),
    "Car share (%)": central.S.map(pct),
    "Car share, 95% CI (%)": ["" if p == 4 else f"{pct(l)} to {pct(h)}"
                              for p, l, h in zip(central.fee, alt_lo.S, alt_hi.S)],
    "Days per driver": central.D.map(lambda v: f"{v:.2f}"),
    "Car days per employee": central["T"].map(lambda v: f"{v:.2f}"),
    "Annual revenue (thousand CHF)": central.rev.map(lambda v: f"{v / 1000:.0f}"),
})
# Policy scope: Lausanne only (Sion serves only as comparison site for the elasticities, Parts B and C)
save(tD1, "table_D1", table_note=(
    f"Note: Lausanne site only (N = {N_LAU} employees). Central scenario: net-of-Sion elasticities from Table C3 "
    f"(extensive {e_did[0]:.2f}, intensive {e_did[1]:.2f}), assumed constant and applied to the situation observed "
    "in 2025 at CHF 4: car share S(p) = S(4) x (p / 4)^extensive elasticity, days per driver D(p) = D(4) x "
    "(p / 4)^intensive elasticity, car days per employee (per week) T = S x D. Annual revenue = fee x T x "
    f"{WEEKS} weeks x {N_LAU} employees, in thousand CHF; at CHF 4 it equals the revenue observed in 2025. 95% CI: "
    "the bounds of the bootstrap confidence intervals of the two elasticities, combined. Above CHF 8 (a second "
    "doubling of the fee), the forecast extrapolates beyond the observed variation."))
# --- Numbers quoted in the scenario and assumptions paragraphs
note(f"[D] central elasticities (net of Sion): extensive {e_did[0]:.3f}, intensive {e_did[1]:.3f}")
note("[D] central scenario:\n" + pd.DataFrame({
    "Fee (CHF)": central.fee, "Car share S (%)": central.S.map(pct),
    "Days per driver D": central.D.map(lambda v: f"{v:.2f}"),
    "Car days per employee T": central["T"].map(lambda v: f"{v:.2f}"),
    "Revenue (CHF)": central.rev.map(chf)}).to_string(index=False))
note("[D] poor access share of drivers, by transit class variant: "
     + "; ".join(f"CHF {p}: {pct(x)} %" for p, x in zip(SCENARIOS, share_poor)))
for _, r in central.iloc[1:].iterrows():
    note(f"[D] central, CHF {r.fee:g}: {r.S * N_LAU:.0f} drivers (2025: {S4 * N_LAU:.0f}), car share "
         f"{100 * (r.S - S4):+.1f} pp, car days per employee {100 * (r['T'] / central['T'].iloc[0] - 1):+.1f} %, "
         f"revenue {100 * (r.rev / central.rev.iloc[0] - 1):+.1f} %")
note(f"[D] total elasticity (net of Sion) {e_did[2]:.2f}: revenue rises by {100 * (1 + e_did[2]):.0f} % of each % "
     f"increase in the fee (constant elasticity, no revenue maximum)")
note(f"[D] observed 2024 revenue, Lausanne: {chf(LS[LS.year == 2024].car_days_per_week.sum() * WEEKS * FEE_2024)} CHF")

# Comparison of the fees (central scenario): marginal effect of each franc, cars parked on an average day, spread
# between the forecast variants
drv = central.S * N_LAU
for k in range(1, len(SCENARIOS)):
    note(f"[D] CHF {SCENARIOS[k - 1]} -> {SCENARIOS[k]}: {(drv.iloc[k - 1] - drv.iloc[k]) / (SCENARIOS[k] - SCENARIOS[k - 1]):.1f}"
         f" fewer drivers per extra CHF")
note("[D] cars parked on an average day (central): "
     + "; ".join(f"CHF {p}: {t * N_LAU / WORKDAYS:.0f}" for p, t in zip(SCENARIOS, central["T"])))
variants_S = pd.DataFrame({"central": central.S, "CI strong": alt_lo.S, "CI weak": alt_hi.S,
                           "before-after": alt_raw.S, "by class": by_class.S, "linear": lpm.S})
spread = 100 * (variants_S.max(axis=1) - variants_S.min(axis=1))
note("[D] spread of the car share between the six forecast variants (max - min): "
     + "; ".join(f"CHF {p}: {s:.1f} pp" for p, s in zip(SCENARIOS, spread)))

# --- Table D2: sensitivity of the forecast to the elasticities used
tD2 = pd.DataFrame({
    "Fee (CHF/day)": [f"{p}" + (" (2025)" if p == FEE_2025 else "") for p in SCENARIOS],
    "Central": central.S.map(pct),
    "CI, strong response": alt_lo.S.map(pct),
    "CI, weak response": alt_hi.S.map(pct),
    "Before-after": alt_raw.S.map(pct),
    "By transit class": by_class.S.map(pct),
    "Linear model B3 (c)": variants_S["linear"].map(pct),
    "Spread (pp)": spread.map(lambda v: f"{v:.1f}"),
    "Drivers (central)": (central.S * N_LAU).round(0).astype(int),
    "Cars parked per day (central)": (central["T"] * N_LAU / WORKDAYS).round(0).astype(int),
    "Revenue, central (kCHF)": (central.rev / 1000).round(0).astype(int),
    "Revenue, CI (kCHF)": [f"{l / 1000:.0f} to {h / 1000:.0f}" for l, h in zip(alt_lo.rev, alt_hi.rev)]})
save(tD2, "table_D2", table_note=(
    f"Note: Lausanne site (N = {N_LAU}). Columns 2 to 7: forecast car share (%) under six variants. Central: "
    f"constant net-of-Sion elasticities (extensive {e_did[0]:.2f}, intensive {e_did[1]:.2f}). CI: bootstrap bounds "
    f"of both elasticities. Before-after: Lausanne elasticities without the Sion correction ({e_raw[0]:.2f}, "
    f"{e_raw[1]:.2f}). By transit class: before-after elasticities of each class (Tables B2, C1) applied to that "
    "class and summed. Linear model: car share changes by coefficient (c) of Table B3 x ln(p / 4) (linear in log "
    "fee, not constant elasticity). Spread: maximum minus minimum of the six variants. Cars parked per day = car "
    f"days per employee x {N_LAU} / {WORKDAYS}. Revenue = fee x car days x {WEEKS} weeks."))

# Sion revenue (fee kept at CHF 2, 2025 behaviour) and total revenue of the employer (Lausanne central + Sion)
SI25 = SI[SI.year == 2025]
rev_sion = SI25.car_days_per_week.sum() * WEEKS * SI25.parking_fee_chf.iloc[0]
assert (SI25.parking_fee_chf == SI25.parking_fee_chf.iloc[0]).all()
note(f"[D] Sion revenue 2025 (CHF {SI25.parking_fee_chf.iloc[0]:g}, {SI25.uses_car.sum()} drivers of {len(SI25)}): "
     f"{chf(rev_sion)} CHF; assumed unchanged in 2026")
note("[D] total employer revenue (Lausanne central + Sion at CHF 2): "
     + "; ".join(f"Lausanne CHF {p}: {chf(r + rev_sion)} CHF" for p, r in zip(SCENARIOS, central.rev)))

# --- Figure D1: car share and revenue by daily fee (two panels, no dual axis)
BLUE, ORANGE, INK, MUTED = "#2a78d6", "#eb6834", "#1f1f1e", "#6b6a64"
plt.rcParams.update({"font.size": 9, "axes.edgecolor": MUTED, "axes.labelcolor": INK,
                     "xtick.color": MUTED, "ytick.color": MUTED, "axes.spines.top": False,
                     "axes.spines.right": False})
fig, axes = plt.subplots(1, 2, figsize=(7.2, 3.6))
x = central.fee
CREDIBLE_MAX = 8   # one more doubling from CHF 4, same log change as observed (2 -> 4)
for ax, col, scale, ylab, title, label_top in [
        (axes[0], "S", 100, "Employees commuting by car (%)", "A. Car share (main behavioural outcome)", True),
        (axes[1], "rev", 1e-3, "Annual parking revenue (thousand CHF)", "B. Annual parking revenue", False)]:
    ax.axvspan(CREDIBLE_MAX, 10.5, color="#efefec", zorder=0, lw=0)
    ax.axvline(CREDIBLE_MAX, color=MUTED, lw=0.8, ls=":", zorder=1)
    ax.fill_between(x, alt_lo[col] * scale, alt_hi[col] * scale, color=BLUE, alpha=0.15, lw=0,
                    label="Central forecast, range from the 95% CIs of the elasticities")
    ax.plot(x, central[col] * scale, color=BLUE, lw=2, marker="o", ms=4,
            label="Central forecast (elasticities net of Sion)")
    ax.plot(x, alt_raw[col] * scale, color=ORANGE, lw=2, ls="--", marker="s", ms=4,
            label="Alternative forecast (Lausanne before-after elasticities)")
    ax.plot([FEE_2025], [central[col].iloc[0] * scale], color=INK, marker="D", ms=6, ls="none", zorder=5,
            label="Observed in 2025 (CHF 4)")
    ax.set_xlim(3.7, 10.3)
    ax.set_xticks(SCENARIOS)
    ax.set_xlabel("Daily parking fee (CHF)")
    ax.set_ylabel(ylab)
    ax.set_title(title, loc="left", fontsize=9.5, color=INK)
    ax.grid(axis="y", color="#e2e1dc", lw=0.6)
    lo_y, hi_y = ax.get_ylim()   # label placed where it does not cover the lines
    ax.text(CREDIBLE_MAX + 0.15, hi_y - 0.03 * (hi_y - lo_y) if label_top else lo_y + 0.03 * (hi_y - lo_y),
            "Extrapolation\nbeyond CHF 8", fontsize=7, color=MUTED, va="top" if label_top else "bottom")
handles, labels = axes[0].get_legend_handles_labels()
order = [3, 1, 0, 2]   # observed, central, CI range, alternative
fig.legend([handles[k] for k in order], [labels[k] for k in order], loc="lower center", ncol=2, frameon=False,
           fontsize=7.5)
fig.suptitle("Figure D1. Lausanne site (800 employees): forecast car share and parking revenue by daily fee",
             x=0.01, ha="left", fontsize=10, color=INK)
fig.tight_layout(rect=(0, 0.12, 1, 0.97))
fig.savefig(FIG / "figure_D1.pdf", metadata={"CreationDate": None})
fig.savefig(FIG / "figure_D1.png", dpi=200)
plt.close(fig)


# =============================================================================
# PART E. DISTRIBUTION AND INCIDENCE (annual parking spending as % of observed gross income)
#   Projection method for the recommended tariff, Table E1 (a) all, (b) drivers, (c) recommended tariff,
#   Table E2 burden under each uniform scenario fee
# =============================================================================
# --- Projection method (used for Table E1 column c, Table E2 and Table F1)
E = df[df.year == 2025].copy()
E["spend"] = E.parking_fee_chf * E.car_days_per_week * WEEKS
E["burden"] = 100 * E.spend / E.gross_income_chf


# Projection at the recommended policy (Lausanne only). The fee now differs by transit access and family situation,
# so the share of drivers responds with elasticities specific to each cell transit access class x children under 16
# (0-1, 2 or more), and days per driver with elasticities by transit access class (Lausanne before-after, Tables B2
# and C1). Each 2025 driver still drives with probability (p/4)^eps_ext and scales days by (p/4)^eps_int.
kids_group = lambda f: np.where(f.n_children >= 2, "2 or more", "0-1")
cell_share = (LS.assign(kids=kids_group(LS)).groupby(["transit_class", "kids", "year"], observed=True)
              .uses_car.mean().unstack())
eps_cell = np.log(cell_share[2025] / cell_share[2024]) / np.log(FEE_2025 / FEE_2024)
cell_n = LS[LS.year == 2025].assign(kids=kids_group(LS[LS.year == 2025])).groupby(
    ["transit_class", "kids"], observed=True).size()
note("[E] extensive elasticities by transit class x children used for the projection: "
     + "; ".join(f"{c} / {k} children {v:.3f} (n = {cell_n[(c, k)]})" for (c, k), v in eps_cell.items()))
note("[E] intensive elasticities by transit class: "
     + "; ".join(f"{c} {b:.3f}" for c, (a, b) in eps_cls.items()))
e_ext_i = pd.Series([eps_cell[(c, k)] for c, k in zip(E.transit_class, kids_group(E))], index=E.index)
e_int_i = E.transit_class.map(lambda c: eps_cls[c][1]).astype(float)
E["reduced"] = reduced_rate(E)
E["fee_reco"] = reco_fee(E)
ratio = E.fee_reco / FEE_2025
E["burden_reco_driver"] = np.where(E.uses_car == 1, 100 * E.fee_reco * E.car_days_per_week * ratio ** e_int_i
                                   * WEEKS / E.gross_income_chf, np.nan)
E["p_stay"] = np.where(E.uses_car == 1, ratio ** e_ext_i, 0.0)    # probability of still driving at the new fee
E["burden_reco_all"] = np.where(E.uses_car == 1, E.burden_reco_driver * E.p_stay, 0.0)

# --- Table E1: burden by group, Lausanne 2025 and recommended tariff
EL = E[E.site == "Lausanne"]
RECO_LABEL = f"CHF {RECO_STD:.0f} / {RECO_REDUCED:.0f}"
COL_C_ALL, COL_C_DRV = f"(c) All, {RECO_LABEL} (%)", f"(c) Remaining drivers, {RECO_LABEL} (%)"
rows = []
for t, l, g in by_group(EL):
    dr = g[g.uses_car == 1]
    rows.append({"Dimension": t, "Group": l, "Employees": len(g), "Drivers 2025": len(dr),
                 "Reduced rate (%)": pct(g.reduced.mean()),
                 "(a) All, 2025 (%)": f"{g.burden.mean():.2f}",
                 "(b) Drivers, 2025 (%)": f"{dr.burden.mean():.2f}",
                 COL_C_ALL: f"{g.burden_reco_all.mean():.2f}",
                 # remaining drivers: 2025 drivers weighted by their probability of still driving at the new fee
                 COL_C_DRV: f"{np.average(dr.burden_reco_driver, weights=dr.p_stay):.2f}",
                 "Share of 2025 revenue (%)": pct(g.spend.sum() / EL.spend.sum())})
    note(f"[E] {l}: {pct(len(g) / len(EL))} % of employees, {pct(g.reduced.mean())} % at the reduced rate, "
         f"{pct(g.spend.sum() / EL.spend.sum())} % of 2025 revenue; mean spending of 2025 drivers "
         f"{chf(dr.spend.mean())} CHF/year; expected drivers at {RECO_LABEL}: {dr.p_stay.sum():.0f} (2025: {len(dr)})")
tE1 = pd.DataFrame(rows)
save(tE1, "table_E1", table_note=(
    f"Note: Lausanne site only (N = {len(EL)} employees, 2025). Annual parking spending = fee x car days per week x "
    f"{WEEKS} weeks, as % of observed gross income (at the observed FTE). (a) mean over all employees (0 for "
    f"non-drivers); (b) mean over 2025 drivers; (c) projection under the recommended 2026 policy (Part F): CHF "
    f"{RECO_REDUCED:.0f} (unchanged) for employees with poor transit access, CHF {RECO_STD:.0f} for all others. "
    "Projection with extensive "
    "elasticities by transit access class x children (0-1, 2 or more) and intensive elasticities by transit access "
    "class (Lausanne, 2024 to 2025); remaining drivers weighted by their probability of still driving. Reduced rate: "
    "% of the group's employees eligible for the reduced rate. No welfare effect and no unobserved transit cost is "
    "inferred."))
drL = EL[EL.uses_car == 1]
spend_reco = drL.fee_reco * drL.car_days_per_week * ratio[drL.index] ** e_int_i[drL.index] * WEEKS
note(f"[E] at {RECO_LABEL}: mean spending of remaining drivers {chf(np.average(spend_reco, weights=drL.p_stay))} "
     f"CHF/year; maximum individual burden {drL.burden_reco_driver.max():.2f} %; expected share of remaining "
     f"drivers above 1 %: {pct(np.average(drL.burden_reco_driver > 1, weights=drL.p_stay))} %")
note(f"[E] maximum individual burden 2025 (Lausanne): {EL.burden.max():.2f} %; "
     f"share of drivers above 1 %: {pct((EL[EL.uses_car == 1].burden > 1).mean())} %")


# same projection as column (c) of Table E1, for any fee schedule (Table E2, Part F)
def project(p, e_ext=None):
    """Lausanne 2025 drivers at fee p (scalar or one fee per driver): probability of still driving, car days per week
    and spending if still driving, burden. e_ext: extensive elasticities per driver (default: Table E1 projection)."""
    p = np.broadcast_to(np.asarray(p, dtype=float), (len(drL),))
    r = p / FEE_2025
    ee = e_ext_i[drL.index].to_numpy() if e_ext is None else e_ext
    out = drL[["transit_class", "income_tercile", "gross_income_chf", "n_children"]].copy()
    out["fee"] = p
    out["p_stay"] = r ** ee
    out["days"] = drL.car_days_per_week.to_numpy() * r ** e_int_i[drL.index].to_numpy()
    out["spend"] = p * out.days * WEEKS
    out["burden"] = 100 * out.spend / out.gross_income_chf
    return out


assert np.allclose(project(drL.fee_reco).burden, drL.burden_reco_driver)
# --- Table E2: burden of remaining drivers under each uniform scenario fee
rows = []
for p in SCENARIOS:
    pr = project(p)
    w = pr.p_stay
    wavg = lambda x, m=slice(None): np.average(x[m], weights=w[m])
    poor, t1, k2 = pr.transit_class == "Poor", pr.income_tercile == "T1 (low)", pr.n_children >= 2
    tot = (w * pr.spend).sum()
    rows.append({"Fee (CHF/day)": f"{p}" + (" (2025)" if p == FEE_2025 else ""),
                 "Expected drivers": f"{w.sum():.0f}",
                 "Mean spending (CHF/year)": chf(wavg(pr.spend)),
                 "Drivers above 1 % of income (%)": pct(wavg(pr.burden > 1)),
                 "Drivers above 2 % of income (%)": pct(wavg(pr.burden > 2)),
                 "Burden, poor access (%)": f"{wavg(pr.burden, poor):.2f}",
                 "Burden, low income T1 (%)": f"{wavg(pr.burden, t1):.2f}",
                 "Burden, 2 or more children (%)": f"{wavg(pr.burden, k2):.2f}",
                 "Poor access share of revenue (%)": pct((w * pr.spend)[poor].sum() / tot)})
    note(f"[E] CHF {p}, remaining drivers: maximum burden {pr.burden.max():.2f} %; by transit access: " + "; ".join(
        f"{c} {w[pr.transit_class == c].sum():.0f} drivers (2025: {(pr.transit_class == c).sum()}), "
        f"{pct((w * pr.spend)[pr.transit_class == c].sum() / tot)} % of revenue" for c in ORDER_T))
tE2 = pd.DataFrame(rows)
save(tE2, "table_E2", table_note=(
    f"Note: Lausanne drivers of 2025 (N = {len(drL)}) under a uniform fee, projected as column (c) of Table E1 "
    "(extensive elasticities by transit class x children, intensive elasticities by class, Lausanne before-after); "
    "every statistic is weighted by each driver's probability of still driving. Burden = annual parking spending as "
    "% of observed gross income, mean over remaining drivers of the group."))


# =============================================================================
# PART F. POLICY RECOMMENDATION
#   Table F1 options compared (= Table 1 of the memo), who pays, voucher budget, sensitivity
# =============================================================================
draft = reduced_rate_draft(drL)
REV_2025 = (drL.car_days_per_week * FEE_2025 * WEEKS).sum()
T4_obs = drL.car_days_per_week.sum() / N_LAU   # observed car days per employee, 2025
F_OPTIONS = {   # label: (fee shown, fee of each 2025 driver); same rows as Table 1 of the policy memo
    "A. Status quo, 2025": ("4", FEE_2025),
    "B. Uniform": ("6", 6.0),
    "C. Uniform": ("8", 8.0),
    "D. Group draft, 2026": (f"{RECO_STD:.0f} / {RECO_REDUCED:.0f}", np.where(draft, RECO_REDUCED, RECO_STD)),
    "E. Group draft, 2027": (f"{RECO_STEP2:.0f} / {RECO_REDUCED:.0f}", np.where(draft, RECO_REDUCED, RECO_STEP2)),
    "F. Recommended 2026": (f"{RECO_STD:.0f} / {RECO_REDUCED:.0f}", drL.fee_reco.to_numpy()),
    "G. Recommended 2027": (f"{RECO_STEP2:.0f} / {RECO_REDUCED:.0f}", reco_fee(drL, RECO_STEP2)),
}


def package(fee, e_ext=None):
    """Projected outcomes of a fee schedule for the Lausanne site (same projection as Table E1, column c)."""
    pr = project(fee, e_ext)
    w = pr.p_stay
    wavg = lambda x, m: np.average(x[m], weights=w[m])
    extra = pr.spend - FEE_2025 * drL.car_days_per_week * WEEKS      # change in spending if still driving
    up = (pr.fee > FEE_2025).to_numpy()
    T = (w * pr.days).sum() / N_LAU
    return {"T": T, "change": 100 * (T / T4_obs - 1), "parked": (w * pr.days).sum() / WORKDAYS,
            "drivers": w.sum(), "n_up": int(up.sum()), "extra": wavg(extra, up) if up.any() else 0.0,
            "lose500": (w * (extra > 500)).sum(), "rev": (w * pr.spend).sum(),
            "b_poor": wavg(pr.burden, pr.transit_class == "Poor"),
            "b_low": wavg(pr.burden, pr.income_tercile == "T1 (low)"),
            "b_kids": wavg(pr.burden, pr.n_children >= 2)}


# --- Table F1: options compared
resF = {k: package(f) for k, (_, f) in F_OPTIONS.items()}
assert np.isclose(resF["A. Status quo, 2025"]["rev"], REV_2025)
tF1 = pd.DataFrame([{
    "Option": k, "Fee (CHF/day)": F_OPTIONS[k][0], "Car days per employee": f"{r['T']:.2f}",
    "Change (%)": "" if k.startswith("A.") else f"{r['change']:.1f}",
    "Drivers paying more": f"{r['n_up']}", "Mean increase (CHF/year)": "" if r["n_up"] == 0 else chf(r["extra"]),
    "Burden, poor access (%)": f"{r['b_poor']:.2f}", "Burden, low income (%)": f"{r['b_low']:.2f}",
    "Extra revenue (CHF/year)": "" if k.startswith("A.") else chf(round(r["rev"] - REV_2025, -3)),
} for k, r in resF.items()])
save(tF1, "table_F1", table_note=(
    f"Note: Lausanne site (N = {N_LAU} employees; {len(drL)} drivers in 2025). A is observed in 2025; other options "
    "are projected from 2025 with constant elasticities (share of drivers by transit access class x children 0-1 / 2 "
    "or more; days per driver by transit access class; Lausanne, 2024 to 2025). D, E (group draft): CHF 4 for poor "
    "access, 2 or more children outside good access and the lowest income tercile, CHF 6 (D) or 8 (E) otherwise. "
    "F, G (recommended): CHF 4 for poor access only, CHF 6 in 2026 (F) and 8 in 2027 (G) otherwise. Car days per "
    "employee: per week, non-drivers counted as 0. Change: vs "
    "2025. Drivers paying more: 2025 drivers whose fee rises; mean increase in annual spending if they keep driving. "
    "Burden: annual parking spending as % of observed gross income, mean over remaining drivers of the group. Extra "
    f"revenue: annual revenue (fee x car days x {WEEKS} weeks) minus 2025 revenue (CHF {chf(round(REV_2025, -3))})."))
for k, r in resF.items():
    note(f"[F] {k}: car days per employee {r['T']:.2f} ({r['change']:.1f} %), cars parked per day {r['parked']:.0f}, "
         f"expected drivers {r['drivers']:.0f}, drivers paying more {r['n_up']}, mean increase {chf(r['extra'])} "
         f"CHF/year, drivers losing > CHF 500/year {r['lose500']:.0f}, extra revenue {chf(r['rev'] - REV_2025)} CHF; "
         f"burden poor access {r['b_poor']:.2f} %, low income {r['b_low']:.2f} %, 2+ children {r['b_kids']:.2f} %")

# --- Who pays and who is protected (recommended 2026 policy), voucher budget
pay = ~drL.reduced.to_numpy()
pF = project(drL.fee_reco)
note(f"[F] reduced rate: {EL.reduced.sum()} of {len(EL)} employees ({pct(EL.reduced.mean())} %), {(~pay).sum()} of "
     f"{len(drL)} drivers (group draft: {reduced_rate_draft(EL).sum()} employees, {draft.sum()} drivers)")
# public transport vouchers for poor access employees, funded by the additional revenue, independent of their mode
n_vouch = int(EL.reduced.sum())
note(f"[F] voucher budget = additional revenue: CHF {chf(resF['F. Recommended 2026']['rev'] - REV_2025)} in 2026, "
     f"CHF {chf(resF['G. Recommended 2027']['rev'] - REV_2025)} in 2027; per poor access employee ({n_vouch}): "
     f"CHF {chf((resF['F. Recommended 2026']['rev'] - REV_2025) / n_vouch)} in 2026, "
     f"CHF {chf((resF['G. Recommended 2027']['rev'] - REV_2025) / n_vouch)} in 2027")
pG = project(reco_fee(drL, RECO_STEP2))
note(f"[F] expected to stop driving among standard rate drivers by 2027: {(1 - pG.p_stay[pay]).sum():.0f}; good "
     f"access car share expected 2027: {pct(pG.p_stay[(drL.transit_class == 'Good').to_numpy()].sum() / (EL.transit_class == 'Good').sum())} %")
note(f"[F] drivers at the standard rate: {pay.sum()} (by class: "
     + ", ".join(f"{c} {(drL.transit_class[pay] == c).sum()}" for c in ORDER_T)
     + "); by income tercile: " + ", ".join(f"{t} {(drL.income_tercile[pay] == t).sum()}"
                                         for t in ["T1 (low)", "T2 (middle)", "T3 (high)"])
     + f"; mean gross income {chf(drL.gross_income_chf[pay].mean())} CHF vs {chf(drL.gross_income_chf[~pay].mean())} "
       f"CHF at the reduced rate; expected to stop driving: {(1 - pF.p_stay[pay]).sum():.0f}")
good = (drL.transit_class == "Good").to_numpy()
n_good = (EL.transit_class == "Good").sum()
note(f"[F] good access car share: 2025 {pct(good.sum() / n_good)} %, expected 2026 "
     f"{pct(pF.p_stay[good].sum() / n_good)} %")

# --- Sensitivity of the projections to the method: (i) cell elasticities scaled to the net-of-Sion response (Table C3),
# (ii) linear probability model with interactions (Table B3, column d): change in the share of drivers of the
# employee's cell = coefficient on log(fee) for this employee x log(p / 4), converted into a probability of still
# driving by dividing by the 2025 share of drivers of the cell
scale_net = e_did[0] / e_raw[0]
pdm = mB["(d) + interactions"].params
b_i = (pdm["log_fee"] + pdm.filter(like="T.Medium").iloc[0] * (drL.transit_class == "Medium").to_numpy()
       + pdm.filter(like="T.Poor").iloc[0] * (drL.transit_class == "Poor").to_numpy()
       + pdm.filter(like="n_children)[T.1]").iloc[0] * (drL.n_children == 1).to_numpy()
       + pdm.filter(like="n_children)[T.2]").iloc[0] * (drL.n_children >= 2).to_numpy()
       + pdm["log_fee:income_c"] * drL.income_c.to_numpy())
S_cell_i = np.array([cell_share.loc[(c, k), 2025] for c, k in zip(drL.transit_class, kids_group(drL))])
for k in ["B. Uniform", "F. Recommended 2026", "G. Recommended 2027"]:
    fee = np.broadcast_to(np.asarray(F_OPTIONS[k][1], dtype=float), (len(drL),))
    net = package(fee, e_ext_i[drL.index].to_numpy() * scale_net)["change"]
    pr = project(fee)
    stay_lpm = np.clip(1 + b_i * np.log(fee / FEE_2025) / S_cell_i, 0, 1)
    lpm_change = 100 * ((stay_lpm * pr.days).sum() / N_LAU / T4_obs - 1)
    note(f"[F] sensitivity, {k}: change in car days per employee {resF[k]['change']:.1f} % (main), "
         f"{net:.1f} % (net of Sion), {lpm_change:.1f} % (linear probability model, Table B3 d)")



# =============================================================================
# PART F (FINAL). FIGURES QUOTED IN THE POLICY MEMO
# Final recommendation agreed by the group: CHF 4 for poor transit access, CHF 6 for all others in 2026; CHF 8 for
# the standard rate in 2027 only if the October 2026 review shows that drivers with an alternative responded. The
# existing projections (package, F_OPTIONS) are reused unchanged; this section only selects and labels them.
# =============================================================================
MEMO_ROWS = {   # memo label: option of F_OPTIONS
    "2025 (observed)": "A. Status quo, 2025",
    "Single fee 6": "B. Uniform",
    "Single fee 8": "C. Uniform",
    "Wider reduced fee (low income, 2+ children outside good access)": "D. Group draft, 2026",
    "Recommended, 2026": "F. Recommended 2026",
    "Possible next step, 2027": "G. Recommended 2027",
}
tF2 = pd.DataFrame([{
    "Option": lab, "Fee (CHF/day)": F_OPTIONS[k][0], "Car days per employee": f"{resF[k]['T']:.2f}",
    "Change (%)": "" if k.startswith("A.") else f"{resF[k]['change']:.1f}",
    "Cars per day": f"{resF[k]['parked']:.0f}", "Drivers paying more": f"{resF[k]['n_up']}",
    "Mean increase (CHF/year)": "" if resF[k]["n_up"] == 0 else chf(resF[k]["extra"]),
    "Burden, poor access (%)": f"{resF[k]['b_poor']:.2f}",
    "Extra revenue (CHF/year)": "" if k.startswith("A.") else chf(round(resF[k]["rev"] - REV_2025, -3)),
} for lab, k in MEMO_ROWS.items()])
save(tF2, "table_F2", table_note=(
    "Note: Table 1 of the policy memo, Lausanne site (800 employees, 351 drivers in 2025); same projections as "
    "Table F1. 6 / 4 and 8 / 4: CHF 4 for poor transit access, CHF 6 or 8 otherwise. Wider reduced fee: CHF 4 also "
    "for the lowest income tercile and for parents of 2 or more children outside good access. Cars per day: car "
    f"days divided by {WORKDAYS} working days. Burden: parking spending as % of gross income, mean over remaining "
    "drivers with poor access. Extra revenue: minus the 2025 revenue (CHF " + chf(REV_2025) + ")."))

# --- Voucher: largest round amount (multiple of CHF 50) that the 2026 extra revenue covers for every eligible driver
rev_2026 = resF["F. Recommended 2026"]["rev"] - REV_2025
n_elig = int((drL.transit_class == "Poor").sum())
VOUCHER = 50 * np.floor(rev_2026 / n_elig / 50)
note(f"[F final] voucher: extra revenue 2026 CHF {chf(rev_2026)} / {n_elig} eligible poor access drivers = "
     f"CHF {chf(rev_2026 / n_elig)} each, rounded down to CHF {chf(VOUCHER)}; cost if all switch "
     f"CHF {chf(VOUCHER * n_elig)}")

# --- Poor access drivers who left the car in 2025 (Lausanne)
wP = LS[LS.transit_class == "Poor"].pivot_table(index="employee_id", columns="year", values="uses_car")
note(f"[F final] poor access: {int(((wP[2024] == 1) & (wP[2025] == 0)).sum())} of {int(wP[2024].sum())} "
     "2024 drivers left the car in 2025")

# --- Families with 2 or more children and medium access: response in 2025 and burden under the recommendation
wK = LS[(LS.n_children >= 2) & (LS.transit_class == "Medium")].pivot_table(
    index="employee_id", columns="year", values="uses_car")
famK = ((drL.n_children >= 2) & (drL.transit_class == "Medium")).to_numpy()
p26, p25 = project(drL.fee_reco.to_numpy()), project(np.full(len(drL), FEE_2025))
note(f"[F final] 2+ children and medium access: {len(wK)} employees, drivers {int(wK[2024].sum())} (2024) -> "
     f"{int(wK[2025].sum())} (2025); burden of their drivers {p25.burden[famK].mean():.2f} % (2025) -> "
     f"{np.average(p26.burden[famK], weights=p26.p_stay[famK]):.2f} % (2026 recommended)")

# --- Car share of parents of one child, 2024 -> 2025, by transit access (Lausanne)
one = LS[LS.n_children == 1].groupby(["transit_class", "year"]).uses_car.mean().unstack()
note("[F final] parents of one child, change in car share (pp): " + ", ".join(
    f"{c} {100 * (one.loc[c, 2025] - one.loc[c, 2024]):.1f}" for c in ["Good", "Medium", "Poor"]))

# --- Reduced fees for all families (sensitivity quoted in the memo)
for lab, fam in [("all families at CHF 4", drL.n_children >= 1), ("all families at CHF 5", drL.n_children >= 1)]:
    red = 4.0 if "CHF 4" in lab else 5.0
    fee = np.where(drL.transit_class == "Poor", FEE_2025, np.where(fam, red, RECO_STD))
    note(f"[F final] {lab} (poor access at CHF 4, others CHF 6): change in car days per employee "
         f"{package(fee)['change']:.1f} %; employees at a reduced fee "
         f"{int(((EL.transit_class == 'Poor') | (EL.n_children >= 1)).sum())} of {len(EL)}")

# --- Decision rule for 2027: car share of good access employees below 26 %
n_good_emp = int((EL.transit_class == "Good").sum())
note(f"[F final] decision rule: 26 % of {n_good_emp} good access employees = {0.26 * n_good_emp:.0f} drivers "
     f"(2025: {int(((drL.transit_class == 'Good')).sum())}; expected 2026: "
     f"{p26.p_stay[(drL.transit_class == 'Good').to_numpy()].sum():.0f})")


# =============================================================================
# SAVE THE NUMBERS QUOTED IN THE TEXT
# =============================================================================
(OUT / "results.txt").write_text("\n".join(LOG) + "\n")
print(f"\nTables written to {TAB}, figure to {FIG}")
