# Data Dictionary

## Source columns (from `diabetic_data.csv`)

| Column | Description |
|---|---|
| `encounter_id` | Unique identifier per hospital encounter |
| `patient_nbr` | Unique identifier per patient (repeats across encounters) |
| `race`, `gender`, `age` | Demographics (`age` is a 10-year bucket, e.g. `[70-80)`) |
| `admission_type_id` | Coded admission type (see `admission_type_lookup`) |
| `discharge_disposition_id` | Coded discharge outcome (see `discharge_disposition_lookup`) |
| `admission_source_id` | Coded admission source (see `admission_source_lookup`) |
| `time_in_hospital` | Length of stay, in days |
| `medical_specialty` | Specialty of the admitting physician |
| `num_lab_procedures`, `num_procedures`, `num_medications` | Volume counts for the encounter |
| `number_outpatient`, `number_emergency`, `number_inpatient` | Count of that visit type in the year prior to this encounter |
| `diag_1`, `diag_2`, `diag_3` | Primary/secondary/tertiary ICD-9 diagnosis codes |
| `number_diagnoses` | Total number of diagnoses recorded |
| `max_glu_serum`, `A1Cresult` | Glucose serum test / A1C test result, if measured |
| 23 medication columns (e.g. `metformin`, `insulin`) | Status of each drug during the encounter: `No`, `Steady`, `Up`, `Down` |
| `change` | Whether any diabetes medication dosage changed (`Ch` / `No`) |
| `diabetesMed` | Whether any diabetes medication was prescribed (`Yes` / `No`) |
| `readmitted` | Target: `<30`, `>30`, or `NO` |

**Dropped columns:** `weight` (96.9% missing), `payer_code` (39.6% missing,
not clinically relevant to readmission risk).

## Derived columns

| Column | Derivation | Purpose |
|---|---|---|
| `readmitted_30d_flag` | `readmitted == '<30'` | Binary modeling target |
| `diag_category` (per diagnosis) | ICD-9 code mapped to clinical category (Circulatory, Respiratory, Digestive, Diabetes, Injury, Musculoskeletal, Genitourinary, Neoplasms, Other) following the Strack et al. (2014) grouping scheme | Makes diagnosis codes analyzable in aggregate instead of ~700 sparse individual codes |
| `age_band_mid` | Numeric midpoint of the age bucket (e.g. `[70-80)` → 75) | Usable numeric feature for modeling |
| `total_medication_changes` | Count of medications with status `Up` or `Down` for that encounter | Single measure of treatment-plan complexity/adjustment |
| `encounter_seq_for_patient`, `is_first_encounter` | Row number per patient, ordered by `encounter_id` | Identifies each patient's first encounter (used for the deduplicated modeling dataset) |
| `is_high_utilizer` | `number_inpatient >= 3` | Flags the patient segment with disproportionately high readmission risk |
| `prior_utilization_score` | `number_inpatient + number_emergency` | Combined prior-utilization measure used in ranking/quartile queries |

## Lookup tables

`admission_type_lookup`, `discharge_disposition_lookup`,
`admission_source_lookup` — sourced from `IDS_mapping.csv`, which maps the
numeric IDs in the main file to human-readable descriptions.
