-- =====================================================================
-- Diabetes Patient Readmission & Hospital Utilization Analytics
-- Core business SQL queries
--
-- 18 queries, each tied to a real business question a hospital analytics
-- team would ask. Grouped into three themes. Deliberately curated rather
-- than exhaustive -- see docs/interview-prep.md for which 3-4 of these
-- to know in the most depth for interviews.
-- =====================================================================

-- =====================================================================
-- THEME 1: Operational baseline (4 queries)
-- What does a "typical" encounter look like, so readmission findings
-- later have something to compare against?
-- =====================================================================

-- 1. Average and median length of stay
SELECT
    ROUND(AVG(time_in_hospital), 2) AS avg_los_days,
    percentile_cont(0.5) WITHIN GROUP (ORDER BY time_in_hospital) AS median_los_days
FROM encounters;

-- 2. Encounter volume by admission type
SELECT atl.description AS admission_type, COUNT(*) AS encounters,
       ROUND(100.0 * COUNT(*) / SUM(COUNT(*)) OVER (), 1) AS pct_of_total
FROM encounters e
JOIN admission_type_lookup atl ON atl.admission_type_id = e.admission_type_id
GROUP BY atl.description
ORDER BY encounters DESC;

-- 3. Encounter volume and average length of stay by primary diagnosis category
SELECT primary_diag_category, COUNT(*) AS encounters, ROUND(AVG(time_in_hospital), 2) AS avg_los
FROM vw_encounter_with_diag
WHERE primary_diag_category IS NOT NULL
GROUP BY primary_diag_category
ORDER BY encounters DESC;

-- 4. Age band distribution (who are the patients?)
SELECT age_band, COUNT(*) AS encounters
FROM patients
GROUP BY age_band
ORDER BY age_band;

-- =====================================================================
-- THEME 2: Readmission drivers (8 queries)
-- Where is 30-day readmission risk concentrated? This is the analysis
-- that directly informs the predictive model and the recommendations.
-- =====================================================================

-- 5. Overall 30-day readmission rate (the headline number)
SELECT ROUND(100.0 * AVG(readmitted_30d_flag::int), 2) AS readmit_rate_pct
FROM readmission_outcomes;

-- 6. Readmission rate by age band
SELECT p.age_band, COUNT(*) AS encounters,
       ROUND(100.0 * AVG(ro.readmitted_30d_flag::int), 2) AS readmit_rate_pct
FROM encounters e
JOIN patients p ON p.patient_nbr = e.patient_nbr
JOIN readmission_outcomes ro ON ro.encounter_id = e.encounter_id
GROUP BY p.age_band
ORDER BY p.age_band;

-- 7. Readmission rate by primary diagnosis category (excludes tiny unmapped group)
SELECT primary_diag_category, COUNT(*) AS encounters,
       ROUND(100.0 * AVG(readmitted_30d_flag::int), 2) AS readmit_rate_pct
FROM vw_encounter_with_diag
WHERE primary_diag_category IS NOT NULL
GROUP BY primary_diag_category
HAVING COUNT(*) > 500
ORDER BY readmit_rate_pct DESC;

-- 8. Readmission rate by admission type
SELECT atl.description AS admission_type, COUNT(*) AS encounters,
       ROUND(100.0 * AVG(ro.readmitted_30d_flag::int), 2) AS readmit_rate_pct
FROM encounters e
JOIN admission_type_lookup atl ON atl.admission_type_id = e.admission_type_id
JOIN readmission_outcomes ro ON ro.encounter_id = e.encounter_id
GROUP BY atl.description
ORDER BY readmit_rate_pct DESC;

-- 9. Readmission rate by discharge disposition (top 10 by volume)
SELECT ddl.description AS discharge_disposition, COUNT(*) AS encounters,
       ROUND(100.0 * AVG(ro.readmitted_30d_flag::int), 2) AS readmit_rate_pct
FROM encounters e
JOIN discharge_disposition_lookup ddl ON ddl.discharge_disposition_id = e.discharge_disposition_id
JOIN readmission_outcomes ro ON ro.encounter_id = e.encounter_id
GROUP BY ddl.description
ORDER BY encounters DESC
LIMIT 10;

-- 10. Readmission rate by prior inpatient visit count (the strongest single driver)
SELECT number_inpatient, COUNT(*) AS encounters,
       ROUND(100.0 * AVG(readmitted_30d_flag::int), 2) AS readmit_rate_pct
FROM vw_encounter_summary
GROUP BY number_inpatient
ORDER BY number_inpatient;

-- 11. Readmission rate: high utilizers (3+ prior inpatient visits) vs. everyone else
SELECT hu.is_high_utilizer, COUNT(*) AS encounters,
       ROUND(100.0 * AVG(ro.readmitted_30d_flag::int), 2) AS readmit_rate_pct
FROM vw_high_utilizers hu
JOIN readmission_outcomes ro ON ro.encounter_id = hu.encounter_id
GROUP BY hu.is_high_utilizer;

-- 12. Readmission rate by A1C test result (was diabetes control even measured/managed?)
SELECT a1c_result, COUNT(*) AS encounters,
       ROUND(100.0 * AVG(readmitted_30d_flag::int), 2) AS readmit_rate_pct
FROM vw_encounter_summary
GROUP BY a1c_result
ORDER BY readmit_rate_pct DESC;

-- =====================================================================
-- THEME 3: Resource utilization & analytical techniques (6 queries)
-- Where is clinical/medication complexity concentrated, and does it
-- relate to outcomes? Also demonstrates window-function and ranking
-- technique on real business questions (not as a checklist exercise).
-- =====================================================================

-- 13. Average medications and lab procedures by discharge disposition (top 10 by volume)
SELECT discharge_disposition, COUNT(*) AS encounters,
       ROUND(AVG(num_medications), 2) AS avg_medications,
       ROUND(AVG(num_lab_procedures), 2) AS avg_lab_procedures
FROM vw_encounter_summary
GROUP BY discharge_disposition
ORDER BY encounters DESC
LIMIT 10;

-- 14. Medication change rate and its relationship to readmission
SELECT change_made, COUNT(*) AS encounters,
       ROUND(100.0 * AVG(readmitted_30d_flag::int), 2) AS readmit_rate_pct
FROM vw_encounter_summary
GROUP BY change_made;

-- 15. Most frequently up/down-titrated medications (what's actually being adjusted?)
SELECT drug_name, status, COUNT(*) AS occurrences
FROM medications
WHERE status IN ('Up', 'Down')
GROUP BY drug_name, status
ORDER BY occurrences DESC
LIMIT 10;

-- 16. Rank diagnosis categories by readmission rate (window function: RANK)
SELECT
    primary_diag_category,
    ROUND(100.0 * AVG(readmitted_30d_flag::int), 2) AS readmit_rate_pct,
    RANK() OVER (ORDER BY AVG(readmitted_30d_flag::int) DESC) AS readmit_rank
FROM vw_encounter_with_diag
WHERE primary_diag_category IS NOT NULL
GROUP BY primary_diag_category;

-- 17. Resource-intensity quartile vs. readmission rate (window function: NTILE)
-- Answers: does higher clinical complexity (labs + procedures + meds)
-- correlate with higher readmission risk?
SELECT
    resource_intensity_quartile,
    ROUND(AVG(resource_score), 1) AS avg_resource_score,
    ROUND(100.0 * AVG(readmitted_30d_flag::int), 2) AS readmit_rate_pct
FROM (
    SELECT
        (num_lab_procedures + num_procedures + num_medications) AS resource_score,
        readmitted_30d_flag,
        NTILE(4) OVER (ORDER BY num_lab_procedures + num_procedures + num_medications) AS resource_intensity_quartile
    FROM vw_encounter_summary
) t
GROUP BY resource_intensity_quartile
ORDER BY resource_intensity_quartile;

-- 18. High-risk segment: high utilizers within the highest-readmission diagnosis category
-- (a targeted subquery-based combination -- the kind of "who exactly do we
-- prioritize" question this analysis exists to answer)
SELECT COUNT(*) AS high_risk_encounters,
       ROUND(100.0 * AVG(readmitted_30d_flag::int), 2) AS readmit_rate_pct
FROM vw_encounter_with_diag ewd
WHERE ewd.primary_diag_category = (
    SELECT primary_diag_category
    FROM vw_encounter_with_diag
    WHERE primary_diag_category IS NOT NULL
    GROUP BY primary_diag_category
    HAVING COUNT(*) > 500
    ORDER BY AVG(readmitted_30d_flag::int) DESC
    LIMIT 1
)
AND ewd.number_inpatient >= 3;
