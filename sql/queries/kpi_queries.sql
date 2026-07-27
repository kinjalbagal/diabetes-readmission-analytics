-- =====================================================================
-- Executive KPI queries -- these feed the "Executive Summary" tab of
-- the interactive HTML dashboard (dashboard.html) and are also the
-- numbers referenced in docs/interview-prep.md and the LinkedIn case study.
-- =====================================================================

-- KPI 1: 30-Day Readmission Rate
SELECT ROUND(100.0 * AVG(readmitted_30d_flag::int), 2) AS kpi_30d_readmission_rate_pct
FROM readmission_outcomes;

-- KPI 2: Average Length of Stay
SELECT ROUND(AVG(time_in_hospital), 2) AS kpi_avg_length_of_stay_days
FROM encounters;

-- KPI 3: Average Number of Medications per Encounter
SELECT ROUND(AVG(num_medications), 2) AS kpi_avg_medications
FROM procedures_labs;

-- KPI 4: Average Lab Procedures per Encounter
SELECT ROUND(AVG(num_lab_procedures), 2) AS kpi_avg_lab_procedures
FROM procedures_labs;

-- KPI 5: High-Utilizer Rate (3+ prior inpatient visits)
SELECT ROUND(100.0 * AVG(is_high_utilizer::int), 2) AS kpi_high_utilizer_rate_pct
FROM vw_high_utilizers;

-- KPI 6: Readmission Rate for High-Utilizers vs. Others (gap = key insight)
SELECT
    hu.is_high_utilizer,
    ROUND(100.0 * AVG(ro.readmitted_30d_flag::int), 2) AS readmit_rate_pct
FROM vw_high_utilizers hu
JOIN readmission_outcomes ro ON ro.encounter_id = hu.encounter_id
GROUP BY hu.is_high_utilizer;

-- KPI 7: Medication Change Rate
SELECT ROUND(100.0 * AVG(change_made::int), 2) AS kpi_medication_change_rate_pct
FROM encounters;

-- KPI 8: Model Recall @ chosen operating threshold
-- ("intervention coverage" -- see docs/interview-prep.md; sourced from
-- python/modeling.py output, not computed in SQL)
-- Recall at chosen threshold: see data/processed/final_model_comparison.csv

-- KPI 9: Diagnosis category with highest readmission rate (headline driver)
-- (excludes the small number of encounters with no resolvable primary
-- diagnosis category -- 21 rows -- since a tiny group can show a
-- misleadingly extreme rate)
SELECT primary_diag_category, COUNT(*) AS encounters, ROUND(100.0 * AVG(readmitted_30d_flag::int), 2) AS readmit_rate_pct
FROM vw_encounter_with_diag
WHERE primary_diag_category IS NOT NULL
GROUP BY primary_diag_category
HAVING COUNT(*) > 500
ORDER BY readmit_rate_pct DESC
LIMIT 1;

-- KPI 10: Total encounters and unique patients (volume context)
SELECT
    (SELECT COUNT(*) FROM encounters) AS total_encounters,
    (SELECT COUNT(*) FROM patients) AS unique_patients;
