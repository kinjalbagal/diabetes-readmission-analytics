-- =====================================================================
-- Views feeding the interactive HTML dashboard (dashboard.html).
-- Rationale: the dashboard should read from a stable, documented view
-- layer instead of joining raw tables in DAX/Power Query -- this keeps
-- business logic (e.g. what counts as a "high utilizer") in one place.
-- =====================================================================

-- One row per encounter, with all dimensions denormalized for BI import.
CREATE OR REPLACE VIEW vw_encounter_summary AS
SELECT
    e.encounter_id,
    e.patient_nbr,
    p.race,
    p.gender,
    p.age_band,
    p.age_band_mid,
    atl.description  AS admission_type,
    ddl.description  AS discharge_disposition,
    asl.description  AS admission_source,
    e.time_in_hospital,
    e.medical_specialty,
    e.number_diagnoses,
    e.max_glu_serum,
    e.a1c_result,
    e.change_made,
    e.diabetes_med,
    e.is_first_encounter,
    pl.num_lab_procedures,
    pl.num_procedures,
    pl.num_medications,
    pl.number_outpatient,
    pl.number_emergency,
    pl.number_inpatient,
    pl.total_medication_changes,
    ro.readmitted_raw,
    ro.readmitted_30d_flag,
    (pl.number_inpatient + pl.number_emergency) AS prior_utilization_score
FROM encounters e
JOIN patients p                        ON p.patient_nbr = e.patient_nbr
LEFT JOIN admission_type_lookup atl    ON atl.admission_type_id = e.admission_type_id
LEFT JOIN discharge_disposition_lookup ddl ON ddl.discharge_disposition_id = e.discharge_disposition_id
LEFT JOIN admission_source_lookup asl  ON asl.admission_source_id = e.admission_source_id
JOIN procedures_labs pl                ON pl.encounter_id = e.encounter_id
JOIN readmission_outcomes ro           ON ro.encounter_id = e.encounter_id;

-- Primary diagnosis category per encounter (diag_sequence = 1), used for
-- "readmission rate by diagnosis category" style questions.
CREATE OR REPLACE VIEW vw_primary_diagnosis AS
SELECT encounter_id, diag_category AS primary_diag_category
FROM diagnoses
WHERE diag_sequence = 1;

-- High-utilizer flag: patients with 3+ prior inpatient visits, a
-- clinically standard threshold used in readmission literature for this
-- dataset (Strack et al. 2014 uses similar utilization cutoffs).
CREATE OR REPLACE VIEW vw_high_utilizers AS
SELECT
    encounter_id,
    patient_nbr,
    number_inpatient,
    (number_inpatient >= 3) AS is_high_utilizer
FROM procedures_labs pl
JOIN encounters e USING (encounter_id);

-- Encounter + primary diagnosis category combined -- convenience view
-- used by several downstream queries and by the dashboard's "Readmission
-- Drivers" page.
CREATE OR REPLACE VIEW vw_encounter_with_diag AS
SELECT es.*, pd.primary_diag_category
FROM vw_encounter_summary es
LEFT JOIN vw_primary_diagnosis pd ON pd.encounter_id = es.encounter_id;
