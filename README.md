# Diabetes Patient Readmission & Hospital Utilization Analytics

End-to-end healthcare data analytics project: a PostgreSQL data layer, an
18-query curated SQL analytics suite, exploratory analysis, a 30-day
readmission risk classifier (with class imbalance treated as a
first-class design decision), and an interactive HTML analytics
dashboard — built on a real, public clinical dataset. Scoped
deliberately: depth over quantity, so every component is something one
person can build, explain, and defend.

🌐 **Live Dashboard:** [add link after deploying — see "Deploying the dashboard" below]
📂 **Repository:** [this repo]
📄 **Technical write-up:** [`docs/interview-prep.md`](docs/interview-prep.md)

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

## Technology stack

| Layer | Tools |
|---|---|
| Database | PostgreSQL 16 |
| ETL / data processing | Python, pandas, SQLAlchemy, psycopg2 |
| Analytics | SQL (window functions, CTEs, subqueries), pandas |
| Modeling | scikit-learn, imbalanced-learn (SMOTE), XGBoost |
| Visualization (EDA) | matplotlib, seaborn |
| Dashboard | HTML, CSS, vanilla JavaScript, Chart.js (no build step — opens directly in a browser) |
| Notebooks | Jupyter (via jupytext, executed end-to-end) |
| Version control | Git |

## Architecture

```
Raw CSV (diabetic_data.csv, IDS_mapping.csv)
        ↓
Python ETL (python/etl.py) — cleaning, encoding, derived features
        ↓
PostgreSQL (sql/schema.sql) — normalized schema
        ↓
SQL Analytics Layer (sql/queries/, sql/views/) — 18 queries + dashboard views
        ↓
   ┌────┴────┐
   ↓         ↓
Interactive   Python Modeling (python/modeling.py)
HTML          Readmission risk classifier
Dashboard       ↓
   ↓         ↓
   └────┬────┘
        ↓
Business Recommendations (docs/interview-prep.md)
```

## Key business insights

The three strongest, most actionable findings (see
[`docs/interview-prep.md`](docs/interview-prep.md) for all ten, each
grounded in a real query or model result):

1. **Prior hospital utilization is the strongest predictor of readmission.**
   Readmission rate climbs from 8.44% at zero prior inpatient visits to
   over 30% at 4+ — a clean, monotonic, actionable relationship.
2. **High utilizers are a small but critical segment.** Just 6.93% of
   encounters involve patients with 3+ prior inpatient visits, but that
   group is readmitted at **2.5x** the rate of everyone else (25.66% vs.
   10.08%).
3. **Discharge disposition matters more than most demographic factors.**
   Patients discharged to another rehab facility are readmitted at
   27.7%, nearly 3x the 9.3% rate for patients discharged straight home.

## Key results

| Metric | Value |
|---|---|
| 30-day readmission rate (overall) | 11.16% |
| Readmission rate — high utilizers (3+ prior inpatient visits) | 25.66% |
| Readmission rate — everyone else | 10.08% |
| Best model (by PR-AUC) | Logistic Regression + class weighting |
| Recall at chosen operating threshold | 70.0% |
| Precision at chosen operating threshold | 10.9% |

Every number above is sourced directly from an executed SQL query or the
modeling notebook's output — see [Verifying the numbers](#verifying-the-numbers).

## Interactive dashboard

`dashboard.html` is a self-contained, no-install analytics dashboard —
opens directly in any browser. Three tabs, with live filtering
(Age Band, Diagnosis Category, Gender, Race, Readmission Status) on the
cohort-level charts and KPIs.

**Executive Summary**
![Executive Summary tab](images/dashboard_executive_summary.png)

**Readmission Drivers**
![Readmission Drivers tab](images/dashboard_readmission_drivers.png)

**Model Insights**
![Model Insights tab](images/dashboard_model_insights.png)

### Deploying the dashboard

`dashboard.html` has no dependencies beyond a CDN-hosted Chart.js
script, so it deploys as a static site with zero configuration:

1. In the repo's GitHub settings, go to **Settings → Pages**
2. Under **Source**, select the branch (usually `main`) and root folder
3. GitHub will publish it at `https://<your-username>.github.io/<repo-name>/dashboard.html`
4. Replace the placeholder link at the top of this README with that URL

## Repo structure

```
diabetes-readmission-analytics/
├── data/
│   ├── raw/                      # original CSVs (gitignored — see "How to run")
│   └── processed/                # cleaned tables, model results, dashboard data
├── sql/
│   ├── schema.sql
│   ├── views/
│   │   └── dashboard_views.sql   # dashboard-facing views
│   └── queries/
│       ├── business_queries.sql  # 18 curated queries, 3 themes
│       └── kpi_queries.sql       # executive KPI values
├── python/
│   ├── etl.py
│   ├── eda.py / eda.ipynb           # paired via jupytext — .py is the
│   ├── modeling.py / modeling.ipynb # readable diff, .ipynb is executed w/ outputs
├── dashboard.html                # standalone interactive dashboard
├── images/                       # charts + dashboard screenshots
├── docs/
│   ├── data_dictionary.md
│   ├── limitations.md
│   ├── interview-prep.md         # full reasoning behind every decision
│   └── linkedin_post.md
├── requirements.txt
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

# 5. Create dashboard-facing views
psql -d diabetes_readmission -f ../sql/views/dashboard_views.sql

# 6. Run the notebooks (both run cleanly top to bottom)
jupyter notebook eda.ipynb
jupyter notebook modeling.ipynb

# 7. Explore the SQL queries
psql -d diabetes_readmission -f ../sql/queries/business_queries.sql
psql -d diabetes_readmission -f ../sql/queries/kpi_queries.sql

# 8. Open the dashboard — no server needed
open ../dashboard.html   # or just double-click it
```

## Verifying the numbers

Every metric in this README, the dashboard, and `docs/interview-prep.md`
traces back to one of these three sources — nothing is hand-typed or
estimated:
- `sql/queries/business_queries.sql` and `kpi_queries.sql` — run them
  yourself against the loaded database to reproduce every rate and count
- `python/eda.ipynb` — executed notebook, correlation and chi-square
  outputs visible inline
- `python/modeling.ipynb` — executed notebook; `data/processed/final_model_comparison.csv`
  holds the exact precision/recall/F1/ROC-AUC/PR-AUC values shown here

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
- **SQL analytics scoped to 18 curated queries, not 50** — chosen for
  analytical judgment and defensibility over syntax-recall volume; each
  query maps to a specific business question, not a bucketing variant of
  one already asked.
- **Dashboard built as static HTML/JS instead of Power BI or Tableau** —
  no proprietary desktop software required to build, view, or share it;
  deploys as a free static site (e.g. GitHub Pages) with a real public URL.

## Limitations

See [`docs/limitations.md`](docs/limitations.md). Highlights: data is
1999–2008 (clinical practice has changed since), no true real-time
operational data, and absolute business-impact estimates are
illustrative rather than validated against a live system.
