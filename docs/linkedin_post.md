# LinkedIn Case Study Post

I built an end-to-end healthcare analytics project on 100K+ real hospital encounters. The most interesting part wasn't the model. It was a decision I almost didn't make explicit.

**The problem:** hospital readmissions within 30 days are a real cost and quality issue. CMS penalizes hospitals for excess readmissions. Using the Diabetes 130-US Hospitals dataset (101,766 encounters, 71,518 patients, 1999-2008), I built a PostgreSQL data layer, an 18-query SQL analytics suite, and a 30-day readmission risk classifier.

**Stack:** PostgreSQL, Python (pandas, scikit-learn, imbalanced-learn, XGBoost), SQL, and two interactive dashboards (HTML/JS and Streamlit), both deployed as free, publicly viewable sites with no BI license or desktop app required.

**The technical decision I want to highlight:** the target is imbalanced. Only 11.16% of encounters are readmitted within 30 days. It would have been easy to train a model, report a high accuracy number, and move on. Instead I compared two imbalance-handling strategies, class weighting and SMOTE, across three model families, and evaluated everything on precision, recall, F1, ROC-AUC, and PR-AUC. I deliberately excluded accuracy, since a model that just predicts "not readmitted" every time would score about 89% accuracy while being clinically useless.

The result surprised me. Class weighting beat SMOTE in every model family tested, and a plain Logistic Regression beat both Random Forest and XGBoost on PR-AUC. Simpler won, a good reminder that model complexity should be justified by the data, not assumed.

**A few findings from the SQL and EDA layer:**
- High-utilizer patients (3+ prior inpatient visits) are just 6.9% of encounters but are readmitted at 2.5x the rate of everyone else (25.7% vs. 10.1%).
- Discharge disposition matters more than most demographic variables. Patients discharged to another rehab facility are readmitted at 27.7%, vs. 9.3% for those discharged straight home.
- Combining risk factors compounds sharply. Patients with diabetes as the primary diagnosis and 3+ prior inpatient visits are readmitted at 31.1%, nearly 3x the baseline, and a genuinely targetable segment for care-coordination follow-up.

**What I'd do differently with more time:** validate the model against a true holdout time period rather than a random split, and get real cost data to ground the precision/recall threshold choice in actual dollars instead of a qualitative rationale.

Repo: [link] | Full write-up on every decision: [interview-prep.md link]

#DataAnalytics #HealthcareAnalytics #SQL #Python #MachineLearning
