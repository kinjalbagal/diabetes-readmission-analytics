# %% [markdown]
# # Readmission Risk Modeling
# Diabetes Patient Readmission & Hospital Utilization Analytics
#
# This notebook is the core differentiator of the project: a 30-day
# readmission risk classifier, built with class imbalance treated as an
# explicit, compared design decision -- not a default hyperparameter choice.
#
# Structure:
# 1. Build the modeling dataset (with an explicit dedup decision)
# 2. Train/test split (before any resampling, to avoid leakage)
# 3. Compare class-weighting vs. SMOTE, across two model families
# 4. Evaluate with precision / recall / F1 / ROC-AUC / PR-AUC (never accuracy alone)
# 5. Pick an operating threshold using a stated clinical rationale
# 6. Interpret the winning model (feature importance)

# %%
import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
import seaborn as sns
from sklearn.model_selection import train_test_split
from sklearn.preprocessing import OneHotEncoder, StandardScaler
from sklearn.compose import ColumnTransformer
from sklearn.pipeline import Pipeline
from sklearn.linear_model import LogisticRegression
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import (
    precision_score, recall_score, f1_score, roc_auc_score,
    average_precision_score, confusion_matrix, precision_recall_curve,
    RocCurveDisplay, PrecisionRecallDisplay,
)
from imblearn.over_sampling import SMOTENC
import xgboost as xgb

sns.set_style("whitegrid")
RANDOM_STATE = 42

# %% [markdown]
# ## 1. Build the modeling dataset
#
# **Dedup decision (documented explicitly, per project scope):** the source
# data has 101,766 encounters across 71,518 unique patients -- meaning
# ~30K patients appear more than once. If we split encounters into
# train/test at random, the *same patient* could appear in both sets,
# which leaks patient-specific signal across the split and inflates
# apparent performance. To avoid this, the modeling dataset uses **one
# encounter per patient** (their first, chronologically by encounter_id).
# This trades away ~30K rows of data for a valid, leakage-free evaluation --
# the right trade for a model whose credibility depends on honest metrics.

# %%
encounters = pd.read_csv("../data/processed/encounters.csv")
patients = pd.read_csv("../data/processed/patients.csv")
proc_labs = pd.read_csv("../data/processed/procedures_labs.csv")
readmission = pd.read_csv("../data/processed/readmission_outcomes.csv")
diagnoses = pd.read_csv("../data/processed/diagnoses.csv")

primary_diag = diagnoses[diagnoses["diag_sequence"] == 1][["encounter_id", "diag_category"]]

df = (
    encounters[encounters["is_first_encounter"]]
    .merge(patients, on="patient_nbr")
    .merge(proc_labs, on="encounter_id")
    .merge(readmission, on="encounter_id")
    .merge(primary_diag, on="encounter_id", how="left")
)
df["diag_category"] = df["diag_category"].fillna("Missing")
print(f"Modeling dataset: {len(df):,} rows (one encounter per patient)")
print(f"Positive class (30-day readmission) rate: {df['readmitted_30d_flag'].mean()*100:.2f}%")

# %% [markdown]
# ## 2. Feature selection and train/test split

# %%
numeric_features = [
    "time_in_hospital", "num_lab_procedures", "num_procedures", "num_medications",
    "number_outpatient", "number_emergency", "number_inpatient", "number_diagnoses",
    "total_medication_changes", "age_band_mid",
]
categorical_features = [
    "race", "gender", "medical_specialty", "a1c_result", "max_glu_serum",
    "diag_category", "change_made", "diabetes_med",
]
feature_cols = numeric_features + categorical_features

X = df[feature_cols].copy()
y = df["readmitted_30d_flag"].astype(int)

for c in categorical_features:
    X[c] = X[c].astype(str)

X_train, X_test, y_train, y_test = train_test_split(
    X, y, test_size=0.2, stratify=y, random_state=RANDOM_STATE
)
print(f"Train: {X_train.shape}, Test: {X_test.shape}")
print(f"Train positive rate: {y_train.mean()*100:.2f}%  |  Test positive rate: {y_test.mean()*100:.2f}%")

# %% [markdown]
# ## 3. Preprocessing pipeline
# One-hot encode categoricals, scale numerics (for logistic regression;
# tree models don't strictly need scaling but it doesn't hurt them here).

# %%
preprocessor = ColumnTransformer([
    ("num", StandardScaler(), numeric_features),
    ("cat", OneHotEncoder(handle_unknown="ignore"), categorical_features),
])

# %% [markdown]
# ## 4. Class imbalance: comparing class-weighting vs. SMOTE
#
# Two mitigation strategies, compared head-to-head rather than picking one
# by default:
# - **Class weighting**: penalize misclassifying the minority class more
#   heavily during training. No synthetic data, no risk of unrealistic
#   samples, but doesn't add information.
# - **SMOTE**: synthesize new minority-class examples by interpolating
#   between real ones. Applied via `SMOTENC` (the categorical-aware
#   variant, since our feature set is mixed numeric/categorical) -- and
#   critically, fit only on the **training set**, after the split, so the
#   test set stays untouched and evaluation stays honest.

# %%
def evaluate(name, y_true, y_pred, y_proba):
    return {
        "model": name,
        "precision": round(precision_score(y_true, y_pred), 3),
        "recall": round(recall_score(y_true, y_pred), 3),
        "f1": round(f1_score(y_true, y_pred), 3),
        "roc_auc": round(roc_auc_score(y_true, y_proba), 3),
        "pr_auc": round(average_precision_score(y_true, y_proba), 3),
    }

results = []

# --- Preprocess once (dense arrays needed for SMOTENC) ---
X_train_enc = preprocessor.fit_transform(X_train)
X_test_enc = preprocessor.transform(X_test)
if hasattr(X_train_enc, "toarray"):
    X_train_enc = X_train_enc.toarray()
    X_test_enc = X_test_enc.toarray()

n_numeric = len(numeric_features)
cat_indices = list(range(n_numeric, X_train_enc.shape[1]))  # one-hot cols are categorical-derived

# --- SMOTE resampling (train only) ---
smote = SMOTENC(categorical_features=cat_indices, random_state=RANDOM_STATE)
X_train_smote, y_train_smote = smote.fit_resample(X_train_enc, y_train)
print(f"After SMOTE -- train positive rate: {y_train_smote.mean()*100:.2f}% (balanced to ~50%)")

# %% [markdown]
# ### 4a. Logistic Regression: class-weighted vs. SMOTE

# %%
logreg_weighted = LogisticRegression(class_weight="balanced", max_iter=1000, random_state=RANDOM_STATE)
logreg_weighted.fit(X_train_enc, y_train)
pred = logreg_weighted.predict(X_test_enc)
proba = logreg_weighted.predict_proba(X_test_enc)[:, 1]
results.append(evaluate("LogReg + class_weight", y_test, pred, proba))

logreg_smote = LogisticRegression(max_iter=1000, random_state=RANDOM_STATE)
logreg_smote.fit(X_train_smote, y_train_smote)
pred = logreg_smote.predict(X_test_enc)
proba = logreg_smote.predict_proba(X_test_enc)[:, 1]
results.append(evaluate("LogReg + SMOTE", y_test, pred, proba))

# %% [markdown]
# ### 4b. Random Forest: class-weighted vs. SMOTE

# %%
rf_weighted = RandomForestClassifier(
    n_estimators=300, class_weight="balanced", random_state=RANDOM_STATE, n_jobs=-1
)
rf_weighted.fit(X_train_enc, y_train)
pred = rf_weighted.predict(X_test_enc)
proba = rf_weighted.predict_proba(X_test_enc)[:, 1]
results.append(evaluate("RandomForest + class_weight", y_test, pred, proba))

rf_smote = RandomForestClassifier(n_estimators=300, random_state=RANDOM_STATE, n_jobs=-1)
rf_smote.fit(X_train_smote, y_train_smote)
pred = rf_smote.predict(X_test_enc)
proba = rf_smote.predict_proba(X_test_enc)[:, 1]
results.append(evaluate("RandomForest + SMOTE", y_test, pred, proba))

# %% [markdown]
# ### 4c. XGBoost: scale_pos_weight vs. SMOTE

# %%
pos_weight = (y_train == 0).sum() / (y_train == 1).sum()

xgb_weighted = xgb.XGBClassifier(
    n_estimators=300, scale_pos_weight=pos_weight, eval_metric="logloss",
    random_state=RANDOM_STATE, n_jobs=-1,
)
xgb_weighted.fit(X_train_enc, y_train)
pred = xgb_weighted.predict(X_test_enc)
proba = xgb_weighted.predict_proba(X_test_enc)[:, 1]
results.append(evaluate("XGBoost + scale_pos_weight", y_test, pred, proba))

xgb_smote = xgb.XGBClassifier(
    n_estimators=300, eval_metric="logloss", random_state=RANDOM_STATE, n_jobs=-1,
)
xgb_smote.fit(X_train_smote, y_train_smote)
pred = xgb_smote.predict(X_test_enc)
proba = xgb_smote.predict_proba(X_test_enc)[:, 1]
results.append(evaluate("XGBoost + SMOTE", y_test, pred, proba))

# %% [markdown]
# ## 5. Model comparison table
# Accuracy is deliberately excluded -- see docs/interview-prep.md for why.

# %%
results_df = pd.DataFrame(results).sort_values("pr_auc", ascending=False)
print(results_df.to_string(index=False))
results_df.to_csv("../data/processed/model_comparison.csv", index=False)

fig, ax = plt.subplots(figsize=(10, 5))
results_df.set_index("model")[["precision", "recall", "f1", "roc_auc", "pr_auc"]].plot(kind="bar", ax=ax)
ax.set_title("Model comparison: class-weighting vs. SMOTE, across model families")
ax.legend(loc="upper right", fontsize=8)
plt.xticks(rotation=30, ha="right")
plt.tight_layout()
plt.savefig("../images/model_comparison.png", dpi=120, bbox_inches="tight")
plt.show()

# %% [markdown]
# PR-AUC (not ROC-AUC) is used as the primary ranking metric for model
# selection here -- with an ~11% positive class, ROC-AUC can look
# deceptively strong because it's dominated by the large true-negative
# volume; PR-AUC is more sensitive to how well the model actually
# distinguishes the minority (readmitted) class, which is the class that
# matters operationally.

# %% [markdown]
# ## 6. Threshold selection -- the clinical trade-off
#
# The default 0.5 probability threshold is not clinically motivated. In
# this problem:
# - **False negative** (missed high-risk patient) = a preventable
#   readmission slips through with no intervention -- costly both to the
#   patient and to the hospital (CMS readmission penalties).
# - **False positive** (flagged low-risk patient) = a follow-up call or
#   care-coordination check that turns out not to have been necessary --
#   low cost, low harm.
#
# Given this asymmetry, the operating threshold is tuned to prioritize
# **recall** over precision -- catching more true readmissions is worth
# more false alarms, up to a point. The threshold below is chosen to
# target roughly 70% recall and report the precision trade-off explicitly,
# rather than silently accepting whatever the default threshold gives.

# %%
best_model_name = results_df.iloc[0]["model"]
print(f"Best model by PR-AUC: {best_model_name}")

# Use the best-performing model/strategy found above for threshold tuning
model_lookup = {
    "LogReg + class_weight": (logreg_weighted, X_test_enc),
    "LogReg + SMOTE": (logreg_smote, X_test_enc),
    "RandomForest + class_weight": (rf_weighted, X_test_enc),
    "RandomForest + SMOTE": (rf_smote, X_test_enc),
    "XGBoost + scale_pos_weight": (xgb_weighted, X_test_enc),
    "XGBoost + SMOTE": (xgb_smote, X_test_enc),
}
best_model, X_eval = model_lookup[best_model_name]
best_proba = best_model.predict_proba(X_eval)[:, 1]

precisions, recalls, thresholds = precision_recall_curve(y_test, best_proba)
target_recall = 0.70
idx = np.argmin(np.abs(recalls[:-1] - target_recall))
chosen_threshold = thresholds[idx]
print(f"Chosen threshold for ~{target_recall*100:.0f}% recall: {chosen_threshold:.3f}")
print(f"At this threshold -- precision: {precisions[idx]:.3f}, recall: {recalls[idx]:.3f}")

final_pred = (best_proba >= chosen_threshold).astype(int)
cm = confusion_matrix(y_test, final_pred)
print("Confusion matrix [ [TN FP] [FN TP] ]:")
print(cm)

fig, axes = plt.subplots(1, 2, figsize=(13, 5))
RocCurveDisplay.from_predictions(y_test, best_proba, ax=axes[0])
axes[0].set_title(f"ROC Curve -- {best_model_name}")
PrecisionRecallDisplay.from_predictions(y_test, best_proba, ax=axes[1])
axes[1].axhline(precisions[idx], color="red", linestyle="--", alpha=0.5)
axes[1].axvline(recalls[idx], color="red", linestyle="--", alpha=0.5)
axes[1].set_title(f"Precision-Recall Curve -- {best_model_name}\n(chosen operating point marked)")
plt.tight_layout()
plt.savefig("../images/roc_pr_curves.png", dpi=120, bbox_inches="tight")
plt.show()

sns.heatmap(cm, annot=True, fmt="d", cmap="Blues",
            xticklabels=["Pred: No Readmit", "Pred: Readmit"],
            yticklabels=["Actual: No Readmit", "Actual: Readmit"])
plt.title(f"Confusion Matrix at chosen threshold ({chosen_threshold:.2f})")
plt.savefig("../images/confusion_matrix.png", dpi=120, bbox_inches="tight")
plt.show()

# %% [markdown]
# ## 7. Interpretability -- what drives predicted readmission risk

# %%
feature_names = (
    numeric_features
    + list(preprocessor.named_transformers_["cat"].get_feature_names_out(categorical_features))
)

if "RandomForest" in best_model_name:
    importances = best_model.feature_importances_
elif "XGBoost" in best_model_name:
    importances = best_model.feature_importances_
else:
    importances = np.abs(best_model.coef_[0])

importance_df = pd.DataFrame({"feature": feature_names, "importance": importances})
importance_df = importance_df.sort_values("importance", ascending=False).head(15)

fig, ax = plt.subplots(figsize=(9, 6))
sns.barplot(data=importance_df, y="feature", x="importance", ax=ax, color="#4C72B0")
ax.set_title(f"Top 15 features -- {best_model_name}")
plt.tight_layout()
plt.savefig("../images/feature_importance.png", dpi=120, bbox_inches="tight")
plt.show()
print(importance_df.to_string(index=False))

# %% [markdown]
# The top features are expected to be dominated by prior utilization
# (`number_inpatient`, `number_emergency`) and encounter complexity
# (`number_diagnoses`, `num_medications`) -- consistent with the EDA
# correlation findings and with clinical intuition (past utilization
# predicts future utilization). This alignment between the model's
# learned importance and the descriptive SQL/EDA findings is itself worth
# stating explicitly in interviews: the model isn't finding anything that
# contradicts the operational data, it's formalizing it into a scorable
# risk estimate.

# %%
results_df.to_csv("../data/processed/final_model_comparison.csv", index=False)
print("Modeling complete. Comparison table and charts saved.")
