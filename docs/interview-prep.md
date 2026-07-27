# Interview Prep: Diabetes Patient Readmission & Hospital Utilization Analytics

This document explains every major decision in the project in plain
English, with the real numbers from the actual run. Read this end to end
once, then use it as a reference before interviews. You don't need to
memorize numbers exactly — you need to be able to explain *why* each
decision was made and *what trade-off it represents.*

---

## 1. Why the database schema was designed this way

The source data is one flat CSV — 101,766 rows, 50 columns, one row per
hospital encounter. I normalized it into 9 tables instead of loading it
as-is, for three concrete reasons:

- **The 23 medication columns are sparse.** Most encounters have `No` for
  most drugs. Storing that as 23 wide columns wastes space and makes "how
  many medications changed" an awkward calculation. I pivoted them into a
  long `medications` table (one row per encounter per drug that actually
  had a status other than `No`) — 120,054 rows instead of 101,766 × 23.
- **The three diagnosis columns (`diag_1/2/3`) are really one repeating
  fact**, not three different facts. I normalized them into a `diagnoses`
  table with a `diag_sequence` column, which makes "how many patients had
  X as *any* diagnosis" a simple filter instead of three `OR` conditions.
- **The ID columns are meaningless without their lookup tables.**
  `admission_type_id = 1` tells you nothing on its own. I created three
  small lookup tables (`admission_type_lookup`, etc.) so every downstream
  query joins in a real description once, instead of every analyst
  needing to memorize the ID mapping.

**If asked "why not just load the CSV directly and query it flat?"** —
you could, for a quick one-off script. But a flat table makes multi-drug
and multi-diagnosis questions awkward, and it doesn't scale if this were
a real, growing operational dataset. Normalizing is the standard
relational-database practice for exactly this kind of repeating,
sparse data.

---

## 2. ETL and data cleaning decisions

Three decisions matter here, and each one is a real trade-off, not a
default:

**Missing data — column-by-column, not one blanket rule.**
- `weight`: 96.9% missing → dropped. Not enough signal to impute
  meaningfully.
- `payer_code`: 39.6% missing → dropped. Also not clearly relevant to
  clinical readmission risk.
- `medical_specialty`: 49.1% missing → **kept**, filled as its own
  `"Missing"` category. Dropping it would have thrown away half the
  dataset's rows if done via row-deletion, or thrown away a plausibly
  informative field if done via column-deletion. Treating "missing
  specialty" as its own category preserves the row and lets the model
  learn whether *not having* a specialty on record is itself
  informative.
- `race`, `diag_1/2/3`: under 2.5% missing each → filled as `"Unknown"` /
  `"Missing"` categories rather than dropping rows, since the missing
  share is small enough not to bias the analysis either way.

**Deduplication — two different tables get two different treatments.**
30,248 of 101,766 encounters belong to patients who show up more than
once (71,518 unique patients). For **SQL analytics and the dashboard**,
I kept every encounter — operational questions like "average length of
stay" or "readmission rate by discharge disposition" should reflect real
encounter volume, not be thinned out. For **modeling**, I used only each
patient's first encounter (chronologically, by `encounter_id`). This is
the one decision most likely to get a follow-up question — see the
"common questions" section below for the full reasoning.

**The `'?'` sentinel.** The raw CSV uses the string `"?"` for missing
values instead of a true empty cell. I replaced it with `NaN` immediately
on load — this is a real, easy-to-miss data-quality trap in this dataset
specifically, and catching it before any downstream logic runs is the
kind of detail that separates "ran a notebook" from "actually understood
the data."

---

## 3. SQL query strategy

18 queries, in 3 themes, chosen deliberately over a longer list:

1. **Operational baseline (4 queries)** — what does a typical encounter
   look like? Needed as a reference point before "is X high or low"
   means anything.
2. **Readmission drivers (8 queries)** — where is risk concentrated?
   Age, diagnosis, admission type, discharge disposition, prior
   utilization, A1C testing. This is the core analytical work — every
   one of these queries either confirms or informs a feature in the
   predictive model.
3. **Resource utilization & technique demonstration (6 queries)** —
   medication patterns, and two queries built specifically to demonstrate
   window functions (`RANK`, `NTILE`) on a real question, not as a
   syntax showcase.

**Why 18 and not 50:** the original plan called for 50 queries. I cut it
down deliberately. A long list of near-duplicate queries (e.g. 10
different bucketing variants of the same metric) demonstrates SQL syntax
recall, not analytical judgment — and it's not something one person
builds carefully in a few weeks alongside everything else in this
project. 18 queries, each tied to a specific business question, is more
defensible in an interview: you can explain *why* each one exists, not
just *that* it runs.

**If asked "walk me through your SQL"** — know these three cold:
- Query 11 (high utilizer vs. everyone else) — the simplest, clearest
  finding in the whole project.
- Query 16 (RANK window function) — shows you can rank groups, not just
  aggregate them.
- Query 18 (the nested-subquery high-risk segment query) — shows you can
  combine two conditions into one targeted business answer, not just
  report each dimension separately.

---

## 4. Feature engineering choices

For the model, I used 10 numeric and 8 categorical features. A few
choices worth explaining:

- **`age_band_mid`** (numeric midpoint of each 10-year age bucket) —
  the raw data only gives age as a bucket (e.g. `[70-80)`), not an exact
  age. Converting the bucket to its midpoint gives the model a usable
  numeric signal without pretending we know the exact age.
- **`total_medication_changes`** — a single derived count (how many of
  the 23 drug columns show `Up` or `Down`) rather than feeding the model
  23 raw medication columns. This compresses sparse, repetitive
  information into one meaningful "how much did the treatment plan
  change" signal.
- **`diag_category`** (primary diagnosis only, mapped to 9 clinical
  groups) instead of raw ICD-9 codes — there are hundreds of distinct
  codes with very few examples each; grouping into clinical categories
  (following the standard grouping used in the original published
  research on this dataset) gives the model enough examples per category
  to learn from.
- **What I did NOT engineer:** interaction terms (e.g. diagnosis ×
  utilization) were considered but left out of the model itself — the
  EDA and query 18 explore that interaction directly via SQL instead,
  which is more transparent and interview-defensible than an opaque
  engineered feature.

---

## 5. Why each model was selected

Three model families, each representing a different point on the
complexity/interpretability spectrum:

- **Logistic Regression** — the baseline. Coefficients are directly
  interpretable ("this feature increases log-odds of readmission by
  X"), which matters in healthcare, where "why did the model flag this
  patient" is a real question clinicians ask.
- **Random Forest** — a standard tree-based ensemble, good at capturing
  non-linear relationships and interactions without much tuning.
- **XGBoost** — a stronger gradient-boosted alternative to Random
  Forest, included because it's the most commonly used tree-based model
  in industry right now and is worth being able to speak to directly.

**The actual result — and this is worth knowing cold:** Logistic
Regression with class weighting had the best PR-AUC (0.141) of all six
combinations tested, beating both Random Forest and XGBoost. This is a
genuinely useful thing to be able to discuss in an interview: **more
complex models are not automatically better**, especially on a dataset
where the real signal is weak and spread across many weakly-predictive
features rather than concentrated in a few strong interaction effects.
That's a real, defensible finding — not a failure of the tree-based
models.

---

## 6. How class imbalance was handled

The target is imbalanced: 11.16% of encounters are 30-day readmissions.
Two mitigation strategies were compared head-to-head, not chosen by
default:

- **Class weighting** (`class_weight='balanced'` for scikit-learn
  models, `scale_pos_weight` for XGBoost) — penalizes the model more for
  misclassifying the minority class during training. Doesn't touch the
  data itself.
- **SMOTE** (specifically `SMOTENC`, the variant that handles a mix of
  numeric and categorical features) — generates synthetic minority-class
  examples by interpolating between real ones. Applied **only to the
  training set, after the train/test split** — this ordering matters:
  applying SMOTE before splitting would leak synthetic-but-derived-from-
  test-adjacent information into evaluation, inflating the apparent
  score.

**The actual result:** class weighting outperformed SMOTE in every one
of the three model families on PR-AUC. A plausible reason: with a mix of
many categorical features (one-hot encoded into a high-dimensional
sparse space) and numeric features, SMOTE's interpolation between
nearest neighbors produces synthetic points that don't correspond well
to realistic patients — it blurs the decision boundary rather than
sharpening it. Class weighting keeps the model training on real data
only.

**If asked "why not just try both and pick whichever number is
highest"** — that's close to what happened, but the point of comparing
them explicitly (rather than picking one and not mentioning the other)
is that the comparison itself is a finding. If someone asks you to
justify SMOTE in a future project, you have a real, tested reason to
push back if it doesn't help.

---

## 7. Why specific evaluation metrics were used

**Accuracy was deliberately excluded.** With an 11.16% positive class, a
model that predicts "not readmitted" for every single encounter would
score ~88.8% accuracy while catching zero true readmissions — completely
useless. Reporting accuracy here would be actively misleading.

Instead: **precision, recall, F1, ROC-AUC, and PR-AUC**, for every
model/strategy combination — not just the winner.

- **Precision** — of the encounters the model flags as high-risk, what
  share are actually readmitted?
- **Recall** — of the encounters that are actually readmitted, what
  share did the model catch?
- **PR-AUC over ROC-AUC as the primary ranking metric** — with this
  level of imbalance, ROC-AUC can look deceptively good because it's
  dominated by the large true-negative volume (the model gets easy
  credit for correctly ignoring the 88.8% who aren't readmitted).
  PR-AUC is more sensitive to how well the model distinguishes the
  minority class specifically, which is the class that actually matters
  operationally.

**Threshold selection — not the default 0.5.** The default classification
threshold treats a false positive and a false negative as equally
costly. That's not true here:
- **False negative** (missed high-risk patient) = a preventable
  readmission with no intervention — costly to the patient and to the
  hospital under CMS readmission penalties.
- **False positive** (flagged low-risk patient) = an unnecessary
  follow-up call or care-coordination check — low cost, low harm.

Given that asymmetry, I tuned the threshold to target ~70% recall rather
than accepting the default. At the resulting threshold (0.466):
**precision 10.9%, recall 70.0%** — the model catches 7 out of 10 true
readmissions, at the cost of also flagging many patients who won't be
readmitted (confusion matrix: 881 true positives, 378 false negatives,
7,223 false positives, 5,822 true negatives). That trade is explicitly
justified by the clinical cost asymmetry above, not left implicit.

---

## 8. Dashboard KPIs and business insights

**KPIs** (all sourced from real query output, listed in
`sql/queries/E_kpi_summary.sql`):

| KPI | Value |
|---|---|
| 30-Day Readmission Rate | 11.16% |
| Average Length of Stay | 4.40 days |
| Average Medications per Encounter | 16.02 |
| Average Lab Procedures per Encounter | 43.10 |
| High-Utilizer Rate | 6.93% of encounters |
| Readmission Rate — High Utilizers vs. Others | 25.66% vs. 10.08% |
| Medication Change Rate | 46.20% |
| Model Recall @ chosen threshold | 70.0% |

**Business insights** (10, each grounded in a real query or model
result — not written first and matched to data after):

1. **Prior utilization is the strongest, most actionable signal.**
   Readmission rate climbs steadily with prior inpatient visit count —
   from 8.44% at zero prior visits to over 40% at 8+ — a clean,
   monotonic relationship that's easy to explain and easy to act on.
2. **High utilizers (3+ prior inpatient visits) are a small but
   high-risk group.** Just 6.93% of encounters, but readmitted at 2.5x
   the rate of everyone else (25.66% vs. 10.08%).
3. **Discharge disposition is a stronger differentiator than most
   demographic variables.** Patients discharged to another rehab
   facility are readmitted at 27.7%, vs. 9.3% for those discharged
   straight home — a nearly 3x gap driven by *where* the patient goes,
   not who they are.
4. **Diabetes as the primary diagnosis carries the highest readmission
   rate (12.98%) among major diagnosis categories** — even within a
   diabetes-focused cohort, patients whose *primary* admitting diagnosis
   is diabetes-related are the highest-risk subgroup, ahead of
   circulatory or injury-related admissions.
5. **Combining risk factors compounds risk sharply.** Patients with
   Diabetes as the primary diagnosis *and* 3+ prior inpatient visits
   (975 encounters, under 1% of the dataset) are readmitted at 31.08% —
   nearly 3x the overall rate. This is the most targeted, actionable
   segment identified in the whole analysis.
6. **Clinical complexity has a real but modest relationship with
   readmission.** Resource-intensity quartile (labs + procedures +
   medications combined) shows readmission rising from 9.94% in the
   lowest quartile to 12.55% in the highest — present, but far weaker
   than the utilization or discharge-disposition effects above.
7. **A1C testing status shows a counterintuitive pattern worth flagging
   carefully.** Encounters where A1C was *not* measured show a slightly
   *higher* readmission rate (11.42%) than encounters with a measured
   result (9.66%–10.05%). This is not evidence that testing prevents
   readmission — it more likely reflects that patients who get tested
   are already engaged with more proactive care. Stated as a correlation
   with a plausible confound, not a causal claim.
8. **Medication changes correlate with slightly higher, not lower,
   readmission risk** (11.82% vs. 10.59% for no change). Again, framed
   as a likely confound rather than causation: patients whose treatment
   plan needs adjusting are probably sicker or harder to stabilize to
   begin with, not made worse by the adjustment itself.
9. **A simpler model won.** Logistic Regression with class weighting
   outperformed both Random Forest and XGBoost on PR-AUC — a genuine,
   interview-worthy finding about this specific problem, not a
   modeling shortcut.
10. **The precision/recall trade-off at the chosen threshold is the
    project's central business decision**, not a technical footnote:
    catching 70% of true readmissions costs a roughly 1-in-9 hit rate on
    flagged patients, a trade justified by the asymmetric cost of a
    missed readmission vs. an unnecessary follow-up call.

---

## 9. Common interview questions with strong answers

**Q: Why did you switch from an Emergency Department operations project
to a readmission risk project?**
A: The dataset I chose (Diabetes 130-US Hospitals) doesn't contain
timestamp-level operational data — no wait times, no staffing, no bed
occupancy. Building ED-style KPIs from data that doesn't support them
would mean fabricating numbers, which falls apart under any real
scrutiny. I reframed the project around what the data actually
supports — readmission risk and resource utilization — which let me
build something genuinely defensible, and which better matches my
strengths in predictive modeling anyway.

**Q: Why deduplicate to one encounter per patient for modeling, but not
for the SQL/dashboard layer?**
A: They answer different kinds of questions. Operational questions
("what's our average length of stay") should reflect real encounter
volume — a patient with 5 encounters really did use the hospital 5
times. But for model evaluation specifically, if the same patient
appears in both the training set and the test set, the model can partly
"recognize" that patient rather than generalize to new ones — that's
leakage, and it would make my reported performance look better than it
would be in reality. Using one encounter per patient for the train/test
split keeps the evaluation honest, even though it costs about 30% of the
rows.

**Q: Why is your model's precision so low (10.9%)?**
A: That's the direct result of a deliberate threshold choice, not a
weak model. I tuned the decision threshold to catch about 70% of true
readmissions, because in this context a missed readmission is far more
costly — clinically and financially — than an unnecessary follow-up
call on a patient who turns out not to need one. At the default 0.5
threshold, precision would be higher but recall would drop sharply,
meaning the model would miss more of the patients it exists to catch.
I'd rather report that trade-off honestly than pick a threshold that
makes the metrics look better without a real justification.

**Q: Why didn't XGBoost or Random Forest beat Logistic Regression?**
A: Genuinely not sure there's one clean answer, and I say that directly
in an interview rather than overclaiming — but a plausible explanation
is that the real signal in this dataset is weak and distributed across
many features rather than concentrated in strong non-linear interactions,
which is exactly the setting where tree-based models don't have much
edge over a well-regularized linear model. It's a useful reminder that
model complexity should be justified by the data, not assumed.

**Q: What would you do differently with more time?**
A: Three things: (1) validate the model against a truly held-out time
period or hospital system, not just a random split of the same data;
(2) explore interaction features more systematically instead of relying
on SQL exploration alone; (3) get real cost data for a false positive vs.
false negative, so the threshold choice is grounded in actual dollars
instead of a stated qualitative rationale.

**Q: How do you know your SQL joins are correct — did you validate row
counts?**
A: Yes — after the ETL load, I ran row-count checks across every table
against the expected counts (101,766 encounters, 71,518 patients,
120,054 medication records, 303,496 diagnosis records) before running
any analysis on top of them. Getting the join cardinality wrong
silently (e.g. an unintended fan-out from a one-to-many join) is one of
the easiest ways to produce confidently wrong numbers, so I checked it
explicitly rather than assuming the schema design worked as intended.

**Q: What's the single weakest part of this project, if you're honest?**
A: The model's absolute predictive power. PR-AUC of 0.141 against an
11% base rate means the model is meaningfully better than random, but
it's not a strong classifier in an absolute sense — precision at a
clinically reasonable recall stays under 15%. I'd frame that honestly:
this is a solid first-pass risk-scoring tool that could reasonably
prioritize *who* gets a follow-up call among a large population, not a
tool precise enough to make individual clinical decisions on its own.
