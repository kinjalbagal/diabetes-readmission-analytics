# Diabetes Patient Readmission & Hospital Utilization Analytics

End-to-end healthcare data analytics project: a PostgreSQL data layer, an
18-query curated SQL analytics suite, exploratory analysis, a 30-day
readmission risk classifier (with class imbalance treated as a
first-class design decision), and a Power BI dashboard specification —
built on a real, public clinical dataset. Scoped deliberately: depth over
quantity, so every component is something one person can build, explain,
and defend.

## Business problem

Hospital readmissions within 30 days are a recognized quality and cost
issue in U.S. healthcare — CMS penalizes hospitals for excess readmissions
under the Hospital Readmissions Reduction Program. This project identifies
which diabetic patients are at highest risk of early readmission, what
drives length of stay and treatment complexity, and where care-coordination
resources would have the highest impact.

## Dataset

**Diabetes 130-US Hospitals for Years 1999–2008** (UCI Machine Learning
Repository / Kaggle). 101,766 encounters across 71,518 unique patients,
50 features per encounter (demographics, admission/discharge details,
diagnoses, procedures, medications, and readmission outcome).

Source: https://archive.ics.uci.edu/dataset/296/diabetes+130-us+hospitals+for+years+1999-2008

Citation: Strack, B., et al. (2014). "Impact of HbA1c Measurement on
Hospital Readmission Rates." *BioMed Research International.*

## Architecture

```
Raw CSV (diabetic_data.csv, IDS_mapping.csv)
        ↓
Python ETL (python/etl.py) — cleaning, encoding, derived features
        ↓
PostgreSQL (sql/schema.sql) — normalized schema
        ↓
SQL Analytics Layer (sql/queries/, sql/views/) — 50 queries + dashboard views
        ↓
   ┌────┴────┐
   ↓         ↓
Power BI   Python Modeling (python/modeling.py)
Dashboard  Readmission risk classifier
   ↓         ↓
   └────┬────┘
        ↓
Business Recommendations (docs/interview-prep.md)
```

## Key results

| Metric | Value |
|---|---|
| 30-day readmission rate (overall) | 11.16% |
| Readmission rate — high utilizers (3+ prior inpatient visits) | 25.66% |
| Readmission rate — everyone else | 10.08% |
| Best model (by PR-AUC) | Logistic Regression + class weighting |
| Recall at chosen operating threshold | 70.0% |
| Precision at chosen operating threshold | 10.9% |

See `docs/interview-prep.md` for the full reasoning behind every number
and design decision above.

## Repo structure

```
diabetes-readmission-analytics/
├── data/
│   ├── raw/                  # original CSVs (not committed if large — see .gitignore)
│   └── processed/            # cleaned tables + model comparison results
├── sql/
│   ├── schema.sql
│   ├── views/                # dashboard-facing views
│   └── queries/
│       ├── business_queries.sql   # 18 curated queries, 3 themes
│       └── E_kpi_summary.sql      # executive KPI values
├── python/
│   ├── etl.py
│   ├── eda.ipynb
│   └── modeling.ipynb
├── powerbi/
│   └── dashboard_spec.md      # DAX measures + 3-page layout (build .pbix locally)
├── tableau/
│   └── build_spec.md          # Tableau Public build instructions (Mac-friendly alternative)
├── dashboard.html             # standalone interactive dashboard, viewable immediately
├── images/                    # charts exported from the notebooks
├── docs/
│   ├── data_dictionary.md
│   ├── limitations.md
│   └── interview-prep.md      # study this before interviews
└── README.md
```

## How to run

```bash
# 1. Set up PostgreSQL and create the database
createdb diabetes_readmission

# 2. Install Python dependencies
pip install -r requirements.txt

# 3. Download the dataset into data/raw/
#    (diabetic_data.csv, IDS_mapping.csv from the UCI link above)

# 4. Run the ETL pipeline (creates schema + loads data)
cd python && python3 etl.py

# 5. Create dashboard views
psql -d diabetes_readmission -f ../sql/views/dashboard_views.sql

# 6. Run the notebooks
jupyter notebook eda.ipynb
jupyter notebook modeling.ipynb

# 7. Explore the SQL queries
psql -d diabetes_readmission -f ../sql/queries/business_queries.sql
```

## Key design decisions (short version — full reasoning in interview-prep.md)

- **Dataset reframed from "ED operations" to "readmission risk"** because
  the available data doesn't contain timestamp-level ED operational
  metrics (wait times, staffing) — building fake KPIs from data that
  doesn't support them would not hold up under interview questioning.
- **Modeling dataset deduplicated to one encounter per patient** to avoid
  patient-level leakage across the train/test split.
- **Class imbalance (~11% positive class) treated as an explicit,
  compared decision** — class weighting vs. SMOTE, across three model
  families, evaluated on precision/recall/F1/ROC-AUC/PR-AUC (never
  accuracy alone).
- **Operating threshold tuned for recall (~70%)**, not the default 0.5 —
  justified by the clinical asymmetry between missing a true readmission
  and over-flagging a low-risk patient.

## Limitations

See `docs/limitations.md`. Highlights: data is 1999–2008 (clinical
practice has changed since), no true real-time operational data, and
absolute business-impact estimates are illustrative rather than validated
against a live system.
