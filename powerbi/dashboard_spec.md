# Power BI Dashboard Specification

The `.pbix` file itself must be built in Power BI Desktop locally (it's a
binary file format Claude can't generate directly). This document gives
everything needed to build it in an afternoon: data source, DAX measures,
and three focused page layouts. Three pages, done well, beats six thin
ones — each page below earns its place.

## Data source

Connect Power BI to PostgreSQL (`Get Data → PostgreSQL database`):
- Server: `localhost` (or your deployed host)
- Database: `diabetes_readmission`
- Import: `vw_encounter_with_diag`, `vw_high_utilizers`
- Also import `data/processed/final_model_comparison.csv` as a static
  table for the Model Insights page (the model runs in Python, not DAX)

## DAX Measures

```dax
Total Encounters = COUNTROWS(vw_encounter_with_diag)

Total Patients = DISTINCTCOUNT(vw_encounter_with_diag[patient_nbr])

30-Day Readmission Rate =
DIVIDE(
    CALCULATE(COUNTROWS(vw_encounter_with_diag), vw_encounter_with_diag[readmitted_30d_flag] = TRUE),
    [Total Encounters]
)

Avg Length of Stay = AVERAGE(vw_encounter_with_diag[time_in_hospital])

High Utilizer Rate =
DIVIDE(
    CALCULATE(COUNTROWS(vw_high_utilizers), vw_high_utilizers[is_high_utilizer] = TRUE),
    COUNTROWS(vw_high_utilizers)
)

Readmission Rate (High Utilizers) =
CALCULATE([30-Day Readmission Rate], vw_high_utilizers[is_high_utilizer] = TRUE)
```

## Pages (3)

### 1. Executive Summary
- KPI cards: Total Encounters (101,766), Total Patients (71,518),
  30-Day Readmission Rate (11.16%), Avg Length of Stay (4.40 days),
  High Utilizer Rate (6.93%)
- Headline visual: bar chart, readmission rate by prior-inpatient-visit
  count (0 through 4+) — the strongest single relationship in the data
- Callout: "High-utilizer patients (3+ prior inpatient visits) are
  readmitted at 25.7% within 30 days, vs. 10.1% for everyone else."

### 2. Readmission Drivers
- Bar chart: readmission rate by primary diagnosis category
- Bar chart: readmission rate by discharge disposition (top 10)
- Bar chart: readmission rate by age band
- Filters: age band, diagnosis category, admission type
- Callout: "Patients discharged to another rehab facility are readmitted
  at 27.7% — worth a closer look at post-rehab handoff, not just
  post-discharge-to-home follow-up."

### 3. Model Insights
- Bar chart: model comparison (precision/recall/F1/ROC-AUC/PR-AUC) from
  `final_model_comparison.csv`
- Static images embedded: `images/roc_pr_curves.png`,
  `images/feature_importance.png`
- Text box: chosen operating threshold (0.466) and what it means —
  "At this threshold, the model catches 70% of true 30-day readmissions,
  at a cost of flagging many low-risk patients too (precision 10.9%) —
  an acceptable trade given a missed readmission is far costlier than an
  unnecessary follow-up call."

## Tooltips to configure
- "High Utilizer" → "3+ prior inpatient visits in the dataset history"
- "30-Day Readmission Rate" → "Share of encounters followed by a new
  inpatient admission within 30 days"
