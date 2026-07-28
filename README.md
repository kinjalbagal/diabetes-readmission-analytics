# Diabetes Patient Readmission & Hospital Utilization Analytics

End-to-end healthcare analytics project built on a real, public clinical dataset. Includes a PostgreSQL data layer, 18 curated SQL queries, exploratory analysis, a 30-day readmission risk classifier, and two interactive dashboards (HTML/JS and Streamlit).

The project is scoped deliberately. Depth over quantity: every component is something one person can build, explain, and defend in an interview.

🌐 **Live Dashboard:** add link after deploying (see "Interactive dashboards" below)
📂 **Repository:** this repo
📄 **Technical write-up:** [`docs/interview-prep.md`](docs/interview-prep.md)

## Business problem

Hospital readmissions within 30 days are a recognized quality and cost issue in U.S. healthcare. CMS penalizes hospitals for excess readmissions under the Hospital Readmissions Reduction Program. This project identifies which diabetic patients are at highest risk of early readmission, what drives length of stay and treatment complexity, and where care-coordination resources would have the highest impact.

## Dataset

**Diabetes 130-US Hospitals for Years 1999-2008** (UCI Machine Learning Repository / Kaggle). 101,766 encounters across 71,518 unique patients, 50 features per encounter (demographics, admission/discharge details, diagnoses, procedures, medications, and readmission outcome).

Source: https://archive.ics.uci.edu/dataset/296/diabetes+130-us+hospitals+for+years+1999-2008

Citation: Strack, B., et al. (2014). "Impact of HbA1c Measurement on Hospital Readmission Rates." *BioMed Research International.*

## Technology stack

| Layer | Tools |
|---|---|
| Database | PostgreSQL 16 |
| ETL / data processing | Python, pandas, SQLAlchemy, psycopg2 |
| Analytics | SQL (window functions, CTEs, subqueries), pandas |
| Modeling | scikit-learn, imbalanced-learn (SMOTE), XGBoost |
| Visualization (EDA) | matplotlib, seaborn |
| Dashboard | HTML/CSS/JS with Chart.js (no install required), and a Streamlit + Plotly app |
| Notebooks | Jupyter, executed end to end |
| Version control | Git |

## Architecture

```
Raw CSV (diabetic_data.csv, IDS_mapping.csv)
        ↓
Python ETL (python/etl.py): cleaning, encoding, derived features
        ↓
PostgreSQL (sql/schema.sql): normalized schema
        ↓
SQL Analytics Layer (sql/queries/, sql/views/): 18 queries + dashboard views
        ↓
   ┌────┴────┐
   ↓         ↓
Interactive   Python Modeling (python/modeling.py)
Dashboards    Readmission risk classifier
(HTML +         ↓
Streamlit)    ↓
   ↓         ↓
   └────┬────┘
        ↓
Business Recommendations (docs/interview-prep.md)
```

## Key business insights

The three strongest findings (see [`docs/interview-prep.md`](docs/interview-prep.md) for all ten, each grounded in a real query or model result):

1. **Prior hospital utilization is the strongest predictor of readmission.** Readmission rate climbs from 8.44% at zero prior inpatient visits to over 30% at four or more, a clean and actionable relationship.
2. **High utilizers are a small but critical segment.** Just 6.93% of encounters involve patients with three or more prior inpatient visits, but that group is readmitted at **2.5x** the rate of everyone else (25.66% vs. 10.08%).
3. **Discharge disposition matters more than most demographic factors.** Patients discharged to another rehab facility are readmitted at 27.7%, nearly three times the 9.3% rate for patients discharged straight home.

## Key results

| Metric | Value |
|---|---|
| 30-day readmission rate (overall) | 11.16% |
| Readmission rate, high utilizers (3+ prior inpatient visits) | 25.66% |
| Readmission rate, everyone else | 10.08% |
| Best model (by PR-AUC) | Logistic Regression + class weighting |
| Recall at chosen operating threshold | 70.0% |
| Precision at chosen operating threshold | 10.9% |

Every number above is sourced directly from an executed SQL query or the modeling notebook's output. See [Verifying the numbers](#verifying-the-numbers).

## Interactive dashboards

Two dashboard implementations, same underlying data and findings. Pick whichever fits how you want to show it.

| | `dashboard.html` | Streamlit app |
|---|---|---|
| Setup to view | None, opens directly in any browser | `pip install -r requirements.txt`, then `streamlit run streamlit_app/app.py` |
| Filtering | Age Band, Diagnosis Category, Gender, Race, Readmission Status | Same 5 filters, plus multi-select (choose several values per filter at once) |
| Charts | Chart.js | Plotly (native zoom, pan, and hover on every chart) |
| Free public hosting | GitHub Pages | Streamlit Community Cloud |
| Best for | Instant viewing, zero setup, embedding in a static site | Richer filtering, demonstrates Python/pandas directly |

### Streamlit app

**Run locally:**
```bash
pip install -r requirements.txt
streamlit run streamlit_app/app.py
```
Opens at `http://localhost:8501`. Reads directly from the CSVs in `data/processed/`, with no database connection required. This is also what makes it deployable straight from GitHub with no server to manage.

**Deploy for free:**
1. Push this repo to GitHub
2. Go to [share.streamlit.io](https://share.streamlit.io) and sign in with GitHub
3. Click **New app** and point it at this repo and `streamlit_app/app.py`
4. It builds and gives you a public `*.streamlit.app` URL

**Executive Summary**
![Streamlit Executive Summary tab](images/streamlit_executive_summary.png)

**Readmission Drivers**
![Streamlit Readmission Drivers tab](images/streamlit_readmission_drivers.png)

**Model Insights**
![Streamlit Model Insights tab](images/streamlit_model_insights.png)

### HTML dashboard

`dashboard.html` is a self-contained analytics dashboard that opens directly in any browser, no Python runtime needed. Same three tabs and filters as the Streamlit app, with pre-aggregated data embedded directly in the file.

**Executive Summary**
![Executive Summary tab](images/dashboard_executive_summary.png)

**Readmission Drivers**
![Readmission Drivers tab](images/dashboard_readmission_drivers.png)

**Model Insights**
![Model Insights tab](images/dashboard_model_insights.png)

**Deploy for free:**
1. In the repo's GitHub settings, go to **Settings → Pages**
2. Under **Source**, select the branch (usually `main`) and root folder
3. GitHub publishes it at `https://<your-username>.github.io/<repo-name>/dashboard.html`
4. Replace the placeholder link at the top of this README with that URL

## Repo structure

```
diabetes-readmission-analytics/
├── data/
│   ├── raw/                      # original CSVs (gitignored, see "How to run")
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
│   ├── eda.py / eda.ipynb            # paired via jupytext: .py for diffs,
│   └── modeling.py / modeling.ipynb  # .ipynb executed with saved outputs
├── dashboard.html                # standalone interactive dashboard
├── streamlit_app/
│   └── app.py                    # Streamlit dashboard (reads data/processed/ CSVs)
├── images/                       # charts and dashboard screenshots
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

# 4. Run the ETL pipeline (creates schema and loads data)
cd python && python3 etl.py

# 5. Create dashboard-facing views
psql -d diabetes_readmission -f ../sql/views/dashboard_views.sql

# 6. Run the notebooks (both run cleanly top to bottom)
jupyter notebook eda.ipynb
jupyter notebook modeling.ipynb

# 7. Explore the SQL queries
psql -d diabetes_readmission -f ../sql/queries/business_queries.sql
psql -d diabetes_readmission -f ../sql/queries/kpi_queries.sql

# 8. Open the HTML dashboard (no server needed)
open ../dashboard.html

# 9. Or run the Streamlit dashboard
streamlit run ../streamlit_app/app.py
```

## Verifying the numbers

Every metric in this README, the dashboards, and `docs/interview-prep.md` traces back to one of these three sources. Nothing is hand-typed or estimated.
- `sql/queries/business_queries.sql` and `kpi_queries.sql`: run them yourself against the loaded database to reproduce every rate and count
- `python/eda.ipynb`: executed notebook, correlation and chi-square outputs visible inline
- `python/modeling.ipynb`: executed notebook; `data/processed/final_model_comparison.csv` holds the exact precision, recall, F1, ROC-AUC, and PR-AUC values shown here

## Key design decisions

Short version below. Full reasoning in `docs/interview-prep.md`.

- **Dataset reframed from "ED operations" to "readmission risk."** The available data doesn't contain timestamp-level ED operational metrics like wait times or staffing. Building KPIs from data that doesn't support them would not hold up under interview questioning.
- **Modeling dataset deduplicated to one encounter per patient** to avoid patient-level leakage across the train/test split.
- **Class imbalance (about 11% positive class) treated as an explicit, compared decision.** Class weighting vs. SMOTE, across three model families, evaluated on precision, recall, F1, ROC-AUC, and PR-AUC (never accuracy alone).
- **Operating threshold tuned for recall (about 70%), not the default 0.5.** Justified by the clinical asymmetry between missing a true readmission and over-flagging a low-risk patient.
- **SQL analytics scoped to 18 curated queries, not 50.** Chosen for analytical judgment and defensibility over volume. Each query maps to a specific business question rather than a variant of one already asked.
- **Dashboards built as static HTML/JS and Streamlit instead of Power BI or Tableau.** No proprietary desktop software required to build, view, or share either one. Both deploy for free with a real public URL (GitHub Pages and Streamlit Community Cloud, respectively).
- **Streamlit app reads from `data/processed/` CSVs, not a live database connection.** A deliberate portability choice, since Streamlit Community Cloud can't reach a local PostgreSQL instance. This keeps the deployed app self-contained and reproducible from the repo alone.

## Limitations

See [`docs/limitations.md`](docs/limitations.md). In short: the data is from 1999-2008 (clinical practice has changed since), there is no real-time operational data, and business-impact estimates are illustrative rather than validated against a live system.
