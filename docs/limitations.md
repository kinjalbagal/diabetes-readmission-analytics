# Limitations

Stated explicitly, on purpose — being upfront about what this project
does *not* do is part of what makes it credible.

## Data limitations

- **Time period**: encounters span 1999–2008. Clinical practice,
  medication guidelines, and hospital readmission policy (including the
  CMS Hospital Readmissions Reduction Program itself, which began in
  2012) have changed since. Findings describe *this historical dataset*,
  not current-day hospital operations.
- **No true timestamps**: the dataset has no encounter date/time, only
  `encounter_id`, which is monotonically increasing but not a calendar
  date. Anything framed as a "trend" in this project is a trend over
  encounter sequence, not calendar time — disclosed explicitly wherever
  it's used (see `sql/queries/business_queries.sql`, query 16-17 area).
- **No real-time operational data**: there is no live bed occupancy,
  staffing, or wait-time data. This is why the project was reframed from
  an "ED operations" concept to a readmission-risk concept — the original
  framing would have required inventing metrics the data can't support.
- **De-identified, aggregated demographics**: race/gender/age are present
  at the bucket level (e.g. 10-year age bands), not exact values.

## Modeling limitations

- **Weak individual predictors**: no single feature strongly predicts
  30-day readmission (see EDA correlation analysis) — this is expected
  and consistent with published research on this dataset; readmission is
  a multi-causal outcome.
- **Precision at the chosen operating threshold is low (10.9%)**: this is
  a deliberate trade-off for higher recall (70%), not a modeling
  shortfall — see `docs/interview-prep.md` for the reasoning. In a real
  deployment, this threshold would need to be validated against the
  actual cost of a follow-up intervention, which this project doesn't
  have real data for.
- **SMOTE-based models underperformed class-weighted models** in this
  case — reported honestly rather than cherry-picking the version that
  looks best, because the comparison itself is part of the deliverable.
- **No external validation**: the model is evaluated on a held-out split
  of the same dataset, not on a separate hospital system or a later time
  period. Real-world generalization is unverified.

## Business-impact limitations

- Any estimated operational impact (e.g. "if care coordination reduces
  readmission by X%...") is **illustrative and directional**, not a
  validated forecast — it demonstrates how to reason from the data to a
  business recommendation, not a guarantee of real-world results.
- The "high utilizer" and other segment definitions used here are
  reasonable, literature-consistent thresholds, not clinically validated
  cutoffs from this specific hospital system.
