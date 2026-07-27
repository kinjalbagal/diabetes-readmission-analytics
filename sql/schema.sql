-- =====================================================================
-- Diabetes Patient Readmission & Hospital Utilization Analytics
-- PostgreSQL Schema
--
-- Design notes (see docs/interview-prep.md for full rationale):
--   - Source data is one flat CSV at encounter grain. We normalize it
--     into encounter / patient / diagnosis / medication / lookup tables
--     so the SQL layer can answer both encounter-level and
--     patient-level questions without repeated wide-table scans.
--   - Lookup tables exist because admission_type_id, discharge_
--     disposition_id, and admission_source_id are meaningless integers
--     without the IDS_mapping.csv descriptions. Joining them in at the
--     DB layer (once) is better than every downstream query having to
--     know the mapping.
--   - Medications are stored long (one row per encounter per drug)
--     instead of the ~23 wide columns in the source file, because most
--     of those columns are 'No' for most encounters (sparse), and long
--     format lets us aggregate "how many drugs changed" cleanly.
-- =====================================================================

DROP TABLE IF EXISTS readmission_outcomes CASCADE;
DROP TABLE IF EXISTS medications CASCADE;
DROP TABLE IF EXISTS diagnoses CASCADE;
DROP TABLE IF EXISTS procedures_labs CASCADE;
DROP TABLE IF EXISTS encounters CASCADE;
DROP TABLE IF EXISTS patients CASCADE;
DROP TABLE IF EXISTS admission_type_lookup CASCADE;
DROP TABLE IF EXISTS discharge_disposition_lookup CASCADE;
DROP TABLE IF EXISTS admission_source_lookup CASCADE;

-- ---------------------------------------------------------------------
-- Lookup tables
-- ---------------------------------------------------------------------
CREATE TABLE admission_type_lookup (
    admission_type_id   INTEGER PRIMARY KEY,
    description          TEXT
);

CREATE TABLE discharge_disposition_lookup (
    discharge_disposition_id INTEGER PRIMARY KEY,
    description               TEXT
);

CREATE TABLE admission_source_lookup (
    admission_source_id INTEGER PRIMARY KEY,
    description           TEXT
);

-- ---------------------------------------------------------------------
-- Patients: demographic attributes that are stable per patient_nbr.
-- Note: the source data repeats these per encounter; we take the
-- values from each patient's first encounter (see ETL notes).
-- ---------------------------------------------------------------------
CREATE TABLE patients (
    patient_nbr   BIGINT PRIMARY KEY,
    race           TEXT,
    gender         TEXT,
    age_band       TEXT,
    age_band_mid   NUMERIC        -- derived numeric midpoint of the age bucket, for modeling
);

-- ---------------------------------------------------------------------
-- Encounters: one row per hospital encounter (grain of the source file)
-- ---------------------------------------------------------------------
CREATE TABLE encounters (
    encounter_id                BIGINT PRIMARY KEY,
    patient_nbr                  BIGINT REFERENCES patients(patient_nbr),
    admission_type_id            INTEGER REFERENCES admission_type_lookup(admission_type_id),
    discharge_disposition_id     INTEGER REFERENCES discharge_disposition_lookup(discharge_disposition_id),
    admission_source_id          INTEGER REFERENCES admission_source_lookup(admission_source_id),
    time_in_hospital             INTEGER,
    payer_code                   TEXT,
    medical_specialty            TEXT,
    number_diagnoses             INTEGER,
    max_glu_serum                TEXT,
    a1c_result                   TEXT,
    change_made                  BOOLEAN,   -- source column 'change': Ch/No
    diabetes_med                 BOOLEAN,   -- source column 'diabetesMed': Yes/No
    encounter_seq_for_patient    INTEGER,   -- 1 = patient's first encounter in the dataset
    is_first_encounter           BOOLEAN
);

CREATE INDEX idx_encounters_patient ON encounters(patient_nbr);
CREATE INDEX idx_encounters_admission_type ON encounters(admission_type_id);
CREATE INDEX idx_encounters_discharge ON encounters(discharge_disposition_id);

-- ---------------------------------------------------------------------
-- Procedures / labs / medication volume per encounter
-- (kept separate from `encounters` since these are all-numeric
-- utilization measures used heavily in aggregate queries)
-- ---------------------------------------------------------------------
CREATE TABLE procedures_labs (
    encounter_id        BIGINT PRIMARY KEY REFERENCES encounters(encounter_id),
    num_lab_procedures   INTEGER,
    num_procedures        INTEGER,
    num_medications        INTEGER,
    number_outpatient      INTEGER,
    number_emergency        INTEGER,
    number_inpatient         INTEGER,
    total_medication_changes INTEGER   -- derived: count of drugs with status Up/Down
);

CREATE INDEX idx_proc_labs_encounter ON procedures_labs(encounter_id);

-- ---------------------------------------------------------------------
-- Diagnoses: source has diag_1/diag_2/diag_3 wide -> normalized long
-- ---------------------------------------------------------------------
CREATE TABLE diagnoses (
    encounter_id    BIGINT REFERENCES encounters(encounter_id),
    diag_sequence     SMALLINT,   -- 1, 2, or 3
    icd9_code           TEXT,
    diag_category         TEXT,    -- derived clinical grouping
    PRIMARY KEY (encounter_id, diag_sequence)
);

CREATE INDEX idx_diagnoses_category ON diagnoses(diag_category);

-- ---------------------------------------------------------------------
-- Medications: wide -> long (one row per encounter per drug that has
-- a non-'No' status, to keep the table from being 101,766 x 23 mostly
-- empty rows)
-- ---------------------------------------------------------------------
CREATE TABLE medications (
    encounter_id   BIGINT REFERENCES encounters(encounter_id),
    drug_name        TEXT,
    status             TEXT,   -- Steady / Up / Down (No is excluded by design)
    PRIMARY KEY (encounter_id, drug_name)
);

CREATE INDEX idx_medications_drug ON medications(drug_name);

-- ---------------------------------------------------------------------
-- Readmission outcome (target), kept separate for clean modeling joins
-- ---------------------------------------------------------------------
CREATE TABLE readmission_outcomes (
    encounter_id         BIGINT PRIMARY KEY REFERENCES encounters(encounter_id),
    readmitted_raw          TEXT,     -- '<30', '>30', 'NO'
    readmitted_30d_flag    BOOLEAN    -- derived binary target
);

CREATE INDEX idx_readmission_flag ON readmission_outcomes(readmitted_30d_flag);
