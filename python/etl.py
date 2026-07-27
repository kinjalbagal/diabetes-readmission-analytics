"""
ETL pipeline for the Diabetes Patient Readmission & Hospital Utilization
Analytics project.

Steps (see docs/interview-prep.md for the reasoning behind each):
    1. Load raw CSV, replace '?' sentinel with true NaN
    2. Handle missing data column-by-column (drop / flag-as-category)
    3. Flag first-vs-repeat encounter per patient (no rows are dropped
       at this stage -- deduplication for modeling happens later, in
       modeling.ipynb, so the full encounter volume is still available
       for operational/utilization analytics)
    4. Derive: readmitted_30d_flag, diag_category, age_band_mid,
       total_medication_changes, change_made / diabetes_med booleans
    5. Split into normalized tables matching sql/schema.sql
    6. Load into PostgreSQL

Run:
    python3 etl.py
"""
import re
import numpy as np
import pandas as pd
from sqlalchemy import create_engine, text

RAW_PATH = "../data/raw/diabetic_data.csv"
IDS_MAPPING_PATH = "../data/raw/IDS_mapping.csv"
PROCESSED_DIR = "../data/processed"
DB_URL = "postgresql://postgres:postgres@localhost:5432/diabetes_readmission"

MED_COLUMNS = [
    "metformin", "repaglinide", "nateglinide", "chlorpropamide", "glimepiride",
    "acetohexamide", "glipizide", "glyburide", "tolbutamide", "pioglitazone",
    "rosiglitazone", "acarbose", "miglitol", "troglitazone", "tolazamide",
    "examide", "citoglipton", "insulin", "glyburide-metformin",
    "glipizide-metformin", "glimepiride-pioglitazone",
    "metformin-rosiglitazone", "metformin-pioglitazone",
]

# ICD-9 -> clinical category grouping, following the grouping scheme
# used in the original Strack et al. (2014) analysis of this dataset,
# which is the standard reference grouping for this data.
def icd9_to_category(code):
    if pd.isna(code) or code in ("?", ""):
        return "Missing"
    if code.startswith("V") or code.startswith("E"):
        return "Other"
    try:
        val = float(code)
    except ValueError:
        return "Other"
    if 390 <= val <= 459 or val == 785:
        return "Circulatory"
    if 460 <= val <= 519 or val == 786:
        return "Respiratory"
    if 520 <= val <= 579 or val == 787:
        return "Digestive"
    if str(code).startswith("250"):
        return "Diabetes"
    if 800 <= val <= 999:
        return "Injury"
    if 710 <= val <= 739:
        return "Musculoskeletal"
    if 580 <= val <= 629 or val == 788:
        return "Genitourinary"
    if 140 <= val <= 239:
        return "Neoplasms"
    return "Other"


def load_ids_mapping(path):
    """The IDS_mapping.csv file stacks three lookup tables, separated by a
    ',' -only row, using CRLF line endings. Parse them out individually
    rather than assuming a single clean table -- this is a real data-shape
    quirk worth handling explicitly."""
    with open(path, "r", encoding="utf-8", newline="") as f:
        raw = f.read()
    lines = [l.strip() for l in raw.replace("\r\n", "\n").split("\n")]
    tables = {}
    current_key = None
    current_rows = []
    HEADER_MAP = {
        "admission_type_id": "admission_type",
        "discharge_disposition_id": "discharge_disposition",
        "admission_source_id": "admission_source",
    }

    def flush():
        if current_key and current_rows:
            df = pd.DataFrame(current_rows, columns=[current_key, "description"])
            tables[HEADER_MAP[current_key]] = df

    for line in lines:
        if not line or line == ",":
            flush()
            current_key, current_rows = None, []
            continue
        parts = line.split(",", 1)
        if parts[0] in HEADER_MAP:
            flush()
            current_key = parts[0]
            current_rows = []
        elif current_key:
            current_rows.append(parts if len(parts) == 2 else [parts[0], ""])
    flush()
    return tables


def main():
    print("Loading raw data...")
    df = pd.read_csv(RAW_PATH)
    df.replace("?", np.nan, inplace=True)
    print(f"Loaded {len(df):,} encounters, {df.shape[1]} columns")

    # --- Missing data strategy -----------------------------------------
    # weight: >96% missing -> drop the column entirely, not usable
    # payer_code: ~40% missing, not clinically relevant to readmission -> drop
    # medical_specialty: ~49% missing -> keep, fill as its own category
    #   ("Missing") rather than dropping, since specialty is plausibly
    #   informative and near half the data would be lost otherwise
    # race: ~2% missing -> fill as "Unknown" category (too small to drop rows)
    # diag_1/2/3: <2% missing -> fill as "Missing" category
    df.drop(columns=["weight", "payer_code"], inplace=True)
    df["medical_specialty"] = df["medical_specialty"].fillna("Missing")
    df["race"] = df["race"].fillna("Unknown")
    for c in ["diag_1", "diag_2", "diag_3"]:
        df[c] = df[c].fillna("Missing")

    # --- Encounter ordering per patient ---------------------------------
    # encounter_id is monotonically assigned in the source data, so sorting
    # by it approximates chronological order per patient. We flag (not drop)
    # each patient's first encounter here -- full-volume operational
    # analytics use every encounter; the modeling notebook decides
    # separately whether to subset to first-encounter-only to avoid
    # patient-level leakage across train/test splits.
    df.sort_values(["patient_nbr", "encounter_id"], inplace=True)
    df["encounter_seq_for_patient"] = df.groupby("patient_nbr").cumcount() + 1
    df["is_first_encounter"] = df["encounter_seq_for_patient"] == 1

    # --- Derived columns --------------------------------------------------
    df["readmitted_30d_flag"] = df["readmitted"] == "<30"
    df["change_made"] = df["change"] == "Ch"
    df["diabetes_med"] = df["diabetesMed"] == "Yes"

    age_midpoints = {f"[{lo}-{lo+10})": lo + 5 for lo in range(0, 100, 10)}
    df["age_band_mid"] = df["age"].map(age_midpoints)

    df["total_medication_changes"] = df[MED_COLUMNS].apply(
        lambda row: sum(v in ("Up", "Down") for v in row), axis=1
    )

    for i in [1, 2, 3]:
        df[f"diag_{i}_category"] = df[f"diag_{i}"].apply(icd9_to_category)

    print("Derived columns created.")

    # --- Build normalized tables -----------------------------------------
    patients = (
        df[df["is_first_encounter"]][["patient_nbr", "race", "gender", "age", "age_band_mid"]]
        .rename(columns={"age": "age_band"})
        .drop_duplicates(subset="patient_nbr")
    )

    encounters = df[[
        "encounter_id", "patient_nbr", "admission_type_id",
        "discharge_disposition_id", "admission_source_id", "time_in_hospital",
        "medical_specialty", "number_diagnoses", "max_glu_serum", "A1Cresult",
        "change_made", "diabetes_med", "encounter_seq_for_patient", "is_first_encounter",
    ]].rename(columns={"A1Cresult": "a1c_result"})

    procedures_labs = df[[
        "encounter_id", "num_lab_procedures", "num_procedures", "num_medications",
        "number_outpatient", "number_emergency", "number_inpatient",
        "total_medication_changes",
    ]]

    diag_frames = []
    for i in [1, 2, 3]:
        d = df[["encounter_id", f"diag_{i}", f"diag_{i}_category"]].copy()
        d["diag_sequence"] = i
        d.rename(columns={f"diag_{i}": "icd9_code", f"diag_{i}_category": "diag_category"}, inplace=True)
        diag_frames.append(d[["encounter_id", "diag_sequence", "icd9_code", "diag_category"]])
    diagnoses = pd.concat(diag_frames, ignore_index=True)
    diagnoses = diagnoses[diagnoses["icd9_code"] != "Missing"]

    med_frames = []
    for drug in MED_COLUMNS:
        sub = df[["encounter_id", drug]].rename(columns={drug: "status"})
        sub = sub[sub["status"] != "No"]
        sub["drug_name"] = drug
        med_frames.append(sub[["encounter_id", "drug_name", "status"]])
    medications = pd.concat(med_frames, ignore_index=True)

    readmission_outcomes = df[["encounter_id", "readmitted", "readmitted_30d_flag"]].rename(
        columns={"readmitted": "readmitted_raw"}
    )

    print(f"patients: {len(patients):,}")
    print(f"encounters: {len(encounters):,}")
    print(f"procedures_labs: {len(procedures_labs):,}")
    print(f"diagnoses (long): {len(diagnoses):,}")
    print(f"medications (long, non-'No' only): {len(medications):,}")
    print(f"readmission_outcomes: {len(readmission_outcomes):,}")

    # --- Save processed CSVs (for reproducibility / inspection without DB) --
    patients.to_csv(f"{PROCESSED_DIR}/patients.csv", index=False)
    encounters.to_csv(f"{PROCESSED_DIR}/encounters.csv", index=False)
    procedures_labs.to_csv(f"{PROCESSED_DIR}/procedures_labs.csv", index=False)
    diagnoses.to_csv(f"{PROCESSED_DIR}/diagnoses.csv", index=False)
    medications.to_csv(f"{PROCESSED_DIR}/medications.csv", index=False)
    readmission_outcomes.to_csv(f"{PROCESSED_DIR}/readmission_outcomes.csv", index=False)

    # --- Lookup tables from IDS_mapping.csv --------------------------------
    ids_tables = load_ids_mapping(IDS_MAPPING_PATH)
    ids_tables["admission_type"].to_csv(f"{PROCESSED_DIR}/admission_type_lookup.csv", index=False)
    ids_tables["discharge_disposition"].to_csv(f"{PROCESSED_DIR}/discharge_disposition_lookup.csv", index=False)
    ids_tables["admission_source"].to_csv(f"{PROCESSED_DIR}/admission_source_lookup.csv", index=False)

    # --- Load into PostgreSQL ----------------------------------------------
    print("Connecting to PostgreSQL...")
    engine = create_engine(DB_URL)

    with engine.begin() as conn:
        with open("../sql/schema.sql") as f:
            conn.execute(text(f.read()))
    print("Schema created.")

    ids_tables["admission_type"].rename(
        columns={"description": "description"}
    ).to_sql("admission_type_lookup", engine, if_exists="append", index=False)
    ids_tables["discharge_disposition"].to_sql(
        "discharge_disposition_lookup", engine, if_exists="append", index=False
    )
    ids_tables["admission_source"].to_sql(
        "admission_source_lookup", engine, if_exists="append", index=False
    )
    patients.to_sql("patients", engine, if_exists="append", index=False)
    encounters.rename(columns={"admission_type_id": "admission_type_id"}).to_sql(
        "encounters", engine, if_exists="append", index=False
    )
    procedures_labs.to_sql("procedures_labs", engine, if_exists="append", index=False)
    diagnoses.to_sql("diagnoses", engine, if_exists="append", index=False)
    medications.to_sql("medications", engine, if_exists="append", index=False)
    readmission_outcomes.to_sql("readmission_outcomes", engine, if_exists="append", index=False)

    print("Load complete.")


if __name__ == "__main__":
    main()
