# %% [markdown]
# # Exploratory Data Analysis
# Diabetes Patient Readmission & Hospital Utilization Analytics
#
# This notebook explores the processed dataset: distributions, missingness,
# class balance of the target, correlations, and outliers. Findings here
# directly inform the feature engineering and modeling decisions in
# `modeling.ipynb`.

# %%
import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
import seaborn as sns
from scipy.stats import chi2_contingency

sns.set_style("whitegrid")
plt.rcParams["figure.figsize"] = (9, 5)

encounters = pd.read_csv("../data/processed/encounters.csv")
patients = pd.read_csv("../data/processed/patients.csv")
proc_labs = pd.read_csv("../data/processed/procedures_labs.csv")
readmission = pd.read_csv("../data/processed/readmission_outcomes.csv")
diagnoses = pd.read_csv("../data/processed/diagnoses.csv")

df = (
    encounters
    .merge(patients, on="patient_nbr")
    .merge(proc_labs, on="encounter_id")
    .merge(readmission, on="encounter_id")
)
print(df.shape)
df.head()

# %% [markdown]
# ## 1. Target class balance
# This is the single most important chart in the EDA -- it's the reason
# accuracy is ruled out as an evaluation metric later in modeling.py.

# %%
counts = df["readmitted_raw"].value_counts()
pct = (counts / counts.sum() * 100).round(1)
fig, ax = plt.subplots()
bars = ax.bar(counts.index, counts.values, color=["#4C72B0", "#DD8452", "#55A868"])
for b, p in zip(bars, pct):
    ax.text(b.get_x() + b.get_width() / 2, b.get_height() + 500, f"{p}%", ha="center")
ax.set_title("Readmission outcome distribution")
ax.set_ylabel("Encounters")
plt.savefig("../images/target_distribution.png", dpi=120, bbox_inches="tight")
plt.show()

flag_rate = df["readmitted_30d_flag"].mean() * 100
print(f"30-day readmission rate: {flag_rate:.2f}% -- this is the positive class rate "
      f"used for the classifier. A model predicting 'no readmission' for every "
      f"encounter would score ~{100 - flag_rate:.1f}% accuracy while being clinically "
      f"useless -- this is why accuracy is excluded as an evaluation metric.")

# %% [markdown]
# ## 2. Missingness (post-cleaning, for the columns we kept)

# %%
missing_pct = df.isna().mean().sort_values(ascending=False)
missing_pct = missing_pct[missing_pct > 0]
print(missing_pct)

# %% [markdown]
# ## 3. Numeric feature distributions and outliers

# %%
numeric_cols = ["time_in_hospital", "num_lab_procedures", "num_procedures",
                 "num_medications", "number_outpatient", "number_emergency",
                 "number_inpatient", "number_diagnoses"]
fig, axes = plt.subplots(2, 4, figsize=(18, 8))
for ax, col in zip(axes.flat, numeric_cols):
    sns.boxplot(y=df[col], ax=ax, color="#4C72B0")
    ax.set_title(col)
plt.tight_layout()
plt.savefig("../images/numeric_boxplots.png", dpi=120, bbox_inches="tight")
plt.show()

print(df[numeric_cols].describe().T[["mean", "50%", "std", "min", "max"]])

# %% [markdown]
# `number_outpatient`, `number_emergency`, and `number_inpatient` are heavily
# right-skewed (most patients have 0 prior visits, a small tail has many).
# These are retained as-is rather than removed as outliers -- high prior
# utilization is precisely the signal we expect to matter for readmission
# risk, so trimming it would remove the most clinically relevant patients.

# %% [markdown]
# ## 4. Correlation of numeric features with the target

# %%
corr_cols = numeric_cols + ["readmitted_30d_flag"]
corr = df[corr_cols].corr()["readmitted_30d_flag"].drop("readmitted_30d_flag").sort_values(key=abs, ascending=False)
print(corr)

fig, ax = plt.subplots(figsize=(7, 5))
corr.plot(kind="barh", ax=ax, color="#55A868")
ax.set_title("Correlation with 30-day readmission")
plt.savefig("../images/correlation_with_target.png", dpi=120, bbox_inches="tight")
plt.show()

# %% [markdown]
# Correlations are individually weak (expected for a binary clinical outcome
# with many contributing factors) -- `number_inpatient` and `number_emergency`
# (prior utilization) are the strongest linear signals, consistent with the
# clinical intuition that past utilization predicts future utilization.
# This motivates using tree-based models that can capture non-linear /
# interaction effects rather than relying on linear correlation alone.

# %% [markdown]
# ## 5. Categorical associations with readmission (chi-square tests)

# %%
cat_cols = ["age_band", "gender", "medical_specialty", "a1c_result", "change_made", "diabetes_med"]
results = []
for col in cat_cols:
    table = pd.crosstab(df[col], df["readmitted_30d_flag"])
    chi2, p, dof, _ = chi2_contingency(table)
    results.append({"feature": col, "chi2": round(chi2, 1), "p_value": p})
chi_df = pd.DataFrame(results).sort_values("chi2", ascending=False)
print(chi_df)

# %% [markdown]
# All tested categorical features show a statistically significant association
# with 30-day readmission (p < 0.05), though statistical significance at this
# sample size (n=101,766) is easy to achieve even for small effects -- chi2
# magnitude (not just p-value) is used to judge practical relevance.

# %% [markdown]
# ## 6. Prior utilization vs. readmission (the key operational relationship)

# %%
df["prior_utilization"] = df["number_inpatient"] + df["number_emergency"]
util_bins = pd.cut(df["prior_utilization"], bins=[-1, 0, 1, 2, 3, 100],
                    labels=["0", "1", "2", "3", "4+"])
readmit_by_util = df.groupby(util_bins, observed=True)["readmitted_30d_flag"].mean() * 100

fig, ax = plt.subplots()
readmit_by_util.plot(kind="bar", ax=ax, color="#C44E52")
ax.set_title("30-day readmission rate by prior inpatient + emergency visits")
ax.set_ylabel("Readmission rate (%)")
ax.set_xlabel("Prior utilization (visits)")
plt.savefig("../images/readmission_by_prior_utilization.png", dpi=120, bbox_inches="tight")
plt.show()
print(readmit_by_util)

# %% [markdown]
# This is the single strongest, most interpretable relationship in the
# dataset and becomes a headline business insight: readmission risk rises
# sharply with prior utilization, which is actionable (these patients can be
# identified *before* discharge for care-coordination follow-up).
