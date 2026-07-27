# Tableau Public Build Spec

Tableau Public is free and works on Mac and Windows (unlike Power BI
Desktop, which is Windows-only) — a good alternative if that's your
setup. Same constraint as Power BI applies: the `.twbx` workbook file is
built in the Tableau Public desktop app, not something generated through
code — but everything below should make the build itself fast.

## 1. Get the data in

- Download **Tableau Public Desktop** (free): https://public.tableau.com/en-us/s/download
- Open it → **Connect → Text File** → select `data/processed/tableau_extract.csv`
  (101,766 rows, one flat table — denormalized on purpose, since Tableau
  works best off a single wide table rather than the normalized
  multi-table schema used in PostgreSQL/Power BI)
- Go straight to a new sheet (no joins needed — it's already flattened)

## 2. Set field types on load (Tableau usually gets these right, but verify)

- `readmitted_30d_flag`, `change_made`, `diabetes_med`, `is_first_encounter` → Boolean
- `age_band_mid`, `time_in_hospital`, `num_lab_procedures`, `num_procedures`,
  `num_medications`, `number_outpatient`, `number_emergency`,
  `number_inpatient`, `number_diagnoses`, `total_medication_changes`,
  `prior_utilization_score` → Number (should auto-detect)
- Everything else (race, gender, age_band, admission_type,
  discharge_disposition, primary_diag_category, etc.) → String/Dimension

## 3. Calculated fields to create

```
30-Day Readmit Rate
SUM(IF [readmitted_30d_flag] THEN 1 ELSE 0 END) / COUNT([encounter_id])
```

```
Is High Utilizer
[number_inpatient] >= 3
```

Then right-click `30-Day Readmit Rate` → **Default Properties → Number
Format → Percentage**.

## 4. Sheets to build (one per chart, then combine into a dashboard)

**Sheet 1 — Readmission by Prior Utilization**
- Columns: `number_inpatient` (bin it: right-click → Create → Bins, size 1,
  or just filter to 0-4+ and group 4+ manually)
- Rows: `30-Day Readmit Rate`
- Mark type: Bar

**Sheet 2 — Readmission by Diagnosis Category**
- Columns: `30-Day Readmit Rate`
- Rows: `primary_diag_category`, sorted descending
- Filter: exclude categories with COUNT(encounter_id) < 500 (right-click
  the axis → filter, or add a table calc filter)
- Mark type: Horizontal bar

**Sheet 3 — Readmission by Discharge Disposition**
- Same pattern as Sheet 2, dimension = `discharge_disposition`, filter to
  top 8 by `COUNT(encounter_id)` (right-click field → Sort, or use a Top N filter)

**Sheet 4 — Readmission by Age Band**
- Columns: `age_band` (sort naturally — may need a calculated sort key
  since Tableau sorts `[0-10)` before `[100-110)` alphabetically if not
  handled — a calc field extracting the leading number works)
- Rows: `30-Day Readmit Rate`
- Mark type: Line

**Sheet 5 — High Utilizer Comparison**
- Columns: `Is High Utilizer`
- Rows: `30-Day Readmit Rate`
- Mark type: Bar, 2 bars only — this is your headline callout number (25.66% vs 10.08%)

## 5. Combine into a Dashboard

**New Dashboard** → drag Sheets 1 and 5 onto a "Executive Summary"
dashboard, Sheets 2-4 onto a "Readmission Drivers" dashboard. Tableau
Public dashboards don't tab between pages the way Power BI does — instead,
create a **Story** (Story → New Story) that steps through Executive
Summary → Readmission Drivers → (optionally a static image of the model
comparison chart from `images/model_comparison.png`, added via a Web Page
or Image object, since the model itself runs in Python, not Tableau).

## 6. Publish

**File → Save to Tableau Public** (requires a free Tableau Public
account) → it uploads and gives you a shareable public link, which you
can embed directly in your GitHub README or portfolio site — this is
actually a nice advantage over Power BI, since Power BI Desktop files
need Power BI Service (paid-ish) to get a shareable web link, while
Tableau Public's whole point is the free public link.

## Reference numbers (to sanity-check your build against)

| Check | Expected value |
|---|---|
| Total rows in extract | 101,766 |
| Overall 30-Day Readmit Rate | 11.16% |
| High Utilizer Readmit Rate | 25.66% |
| Non-High-Utilizer Readmit Rate | 10.08% |
| Highest diagnosis category readmit rate | Diabetes, 12.98% |
| Highest discharge disposition readmit rate | Another rehab facility, 27.70% |

If your Tableau numbers don't match these, something's off in a filter or
calculated field — check there before assuming the chart is right.
