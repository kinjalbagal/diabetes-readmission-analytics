"""
Diabetes Patient Readmission & Hospital Utilization Analytics — Streamlit Dashboard

Reads directly from the processed CSVs in data/processed/ (no database
connection required), so this deploys as-is on Streamlit Community Cloud
straight from the GitHub repo. Run locally with:

    streamlit run streamlit_app/app.py
"""
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

st.set_page_config(
    page_title="Diabetes Readmission Analytics",
    page_icon="🏥",
    layout="wide",
)

DATA_DIR = "data/processed"

# ---------------------------------------------------------------------
# Data loading (cached — reads once per session)
# ---------------------------------------------------------------------
@st.cache_data
def load_data():
    encounters = pd.read_csv(f"{DATA_DIR}/encounters.csv")
    patients = pd.read_csv(f"{DATA_DIR}/patients.csv")
    proc_labs = pd.read_csv(f"{DATA_DIR}/procedures_labs.csv")
    readmission = pd.read_csv(f"{DATA_DIR}/readmission_outcomes.csv")
    diagnoses = pd.read_csv(f"{DATA_DIR}/diagnoses.csv")
    admission_type = pd.read_csv(f"{DATA_DIR}/admission_type_lookup.csv")
    discharge_disp = pd.read_csv(f"{DATA_DIR}/discharge_disposition_lookup.csv")

    primary_diag = diagnoses[diagnoses["diag_sequence"] == 1][["encounter_id", "diag_category"]]
    primary_diag = primary_diag.rename(columns={"diag_category": "primary_diag_category"})

    df = (
        encounters
        .merge(patients, on="patient_nbr", how="left")
        .merge(proc_labs, on="encounter_id", how="left")
        .merge(readmission, on="encounter_id", how="left")
        .merge(primary_diag, on="encounter_id", how="left")
        .merge(admission_type, on="admission_type_id", how="left")
        .rename(columns={"description": "admission_type"})
        .merge(discharge_disp, on="discharge_disposition_id", how="left")
        .rename(columns={"description": "discharge_disposition"})
    )
    df["readmitted_30d_flag"] = df["readmitted_30d_flag"].astype(bool)
    return df


@st.cache_data
def load_model_results():
    return pd.read_csv(f"{DATA_DIR}/final_model_comparison.csv")


df = load_data()
model_df = load_model_results()

# ---------------------------------------------------------------------
# Sidebar filters
# ---------------------------------------------------------------------
st.sidebar.header("Filters")

age_bands = sorted(df["age_band"].dropna().unique())
diag_categories = sorted(df["primary_diag_category"].dropna().unique())
genders = sorted(df["gender"].dropna().unique())
races = sorted(df["race"].dropna().unique())

f_age = st.sidebar.multiselect("Age Band", age_bands, default=[])
f_diag = st.sidebar.multiselect("Diagnosis Category", diag_categories, default=[])
f_gender = st.sidebar.multiselect("Gender", genders, default=[])
f_race = st.sidebar.multiselect("Race", races, default=[])
f_readmit = st.sidebar.radio(
    "Readmission Status", ["All encounters", "Readmitted <30 days", "Not readmitted <30 days"]
)

if st.sidebar.button("Reset filters"):
    st.rerun()

filtered = df.copy()
if f_age:
    filtered = filtered[filtered["age_band"].isin(f_age)]
if f_diag:
    filtered = filtered[filtered["primary_diag_category"].isin(f_diag)]
if f_gender:
    filtered = filtered[filtered["gender"].isin(f_gender)]
if f_race:
    filtered = filtered[filtered["race"].isin(f_race)]
if f_readmit == "Readmitted <30 days":
    filtered = filtered[filtered["readmitted_30d_flag"]]
elif f_readmit == "Not readmitted <30 days":
    filtered = filtered[~filtered["readmitted_30d_flag"]]

active_filters = bool(f_age or f_diag or f_gender or f_race or f_readmit != "All encounters")

st.sidebar.markdown("---")
st.sidebar.caption(
    f"Showing **{len(filtered):,}** of {len(df):,} encounters"
    + (" (filtered)" if active_filters else "")
)

# ---------------------------------------------------------------------
# Header
# ---------------------------------------------------------------------
st.title("🏥 Diabetes Patient Readmission & Hospital Utilization Analytics")
st.caption(
    "101,766 encounters · 71,518 patients · Diabetes 130-US Hospitals (1999–2008) · UCI ML Repository"
)

tab1, tab2, tab3 = st.tabs(["📊 Executive Summary", "🔍 Readmission Drivers", "🤖 Model Insights"])

# ---------------------------------------------------------------------
# TAB 1: Executive Summary
# ---------------------------------------------------------------------
with tab1:
    def readmit_rate(frame):
        if len(frame) == 0:
            return 0.0
        return round(100 * frame["readmitted_30d_flag"].mean(), 2)

    col1, col2, col3, col4, col5 = st.columns(5)
    col1.metric("Total Encounters", f"{len(filtered):,}")
    col2.metric("Unique Patients", f"{filtered['patient_nbr'].nunique():,}")
    col3.metric("30-Day Readmission Rate", f"{readmit_rate(filtered)}%")
    col4.metric("Avg. Length of Stay", f"{filtered['time_in_hospital'].mean():.2f} days" if len(filtered) else "—")
    high_util = filtered["number_inpatient"] >= 3
    col5.metric("High-Utilizer Rate", f"{100 * high_util.mean():.2f}%" if len(filtered) else "—")

    if active_filters:
        st.info(
            f"Filters active — KPIs above reflect the filtered cohort of {len(filtered):,} encounters, "
            f"not the full dataset. Use **Reset filters** in the sidebar to return to the full population."
        )

    st.subheader("30-Day Readmission Rate by Prior Inpatient Visits")
    st.caption("The strongest, most monotonic relationship in the dataset")

    util_bins = filtered["number_inpatient"].clip(upper=4)
    util_summary = (
        filtered.assign(util_bin=util_bins.map({0: "0", 1: "1", 2: "2", 3: "3", 4: "4+"}))
        .groupby("util_bin", observed=True)
        .agg(encounters=("encounter_id", "count"), readmit_rate=("readmitted_30d_flag", lambda s: round(100 * s.mean(), 2)))
        .reindex(["0", "1", "2", "3", "4+"])
        .reset_index()
    )
    fig = px.bar(
        util_summary, x="util_bin", y="readmit_rate",
        labels={"util_bin": "Prior Inpatient Visits", "readmit_rate": "Readmission Rate (%)"},
        hover_data={"encounters": True},
        color_discrete_sequence=["#d1495b"],
    )
    fig.update_layout(showlegend=False, height=400)
    st.plotly_chart(fig, use_container_width=True)

    if not util_summary["encounters"].isna().all():
        high_rate = util_summary.loc[util_summary["util_bin"] == "4+", "readmit_rate"]
        zero_rate = util_summary.loc[util_summary["util_bin"] == "0", "readmit_rate"]
        if len(high_rate) and len(zero_rate) and not high_rate.isna().any() and not zero_rate.isna().any():
            st.markdown(
                f"> High-utilizer patients (3+ prior inpatient visits) are readmitted at a substantially "
                f"higher rate than first-time patients — **{util_summary[util_summary['util_bin']=='4+']['readmit_rate'].values[0]}%** "
                f"at 4+ prior visits vs. **{util_summary[util_summary['util_bin']=='0']['readmit_rate'].values[0]}%** at zero."
            )

# ---------------------------------------------------------------------
# TAB 2: Readmission Drivers
# ---------------------------------------------------------------------
with tab2:
    left, right = st.columns(2)

    with left:
        st.subheader("Readmission Rate by Diagnosis Category")
        diag_summary = (
            filtered.dropna(subset=["primary_diag_category"])
            .groupby("primary_diag_category", observed=True)
            .agg(encounters=("encounter_id", "count"), readmit_rate=("readmitted_30d_flag", lambda s: round(100 * s.mean(), 2)))
            .reset_index()
            .sort_values("readmit_rate", ascending=True)
        )
        diag_summary = diag_summary[diag_summary["encounters"] > 0]
        fig = px.bar(
            diag_summary, x="readmit_rate", y="primary_diag_category", orientation="h",
            labels={"primary_diag_category": "", "readmit_rate": "Readmission Rate (%)"},
            hover_data={"encounters": True},
            color_discrete_sequence=["#2f6690"],
        )
        fig.update_layout(height=380)
        st.plotly_chart(fig, use_container_width=True)

    with right:
        st.subheader("Readmission Rate by Discharge Disposition")
        st.caption("Top 8 by volume")
        disp_summary = (
            filtered.dropna(subset=["discharge_disposition"])
            .groupby("discharge_disposition", observed=True)
            .agg(encounters=("encounter_id", "count"), readmit_rate=("readmitted_30d_flag", lambda s: round(100 * s.mean(), 2)))
            .reset_index()
            .sort_values("encounters", ascending=False)
            .head(8)
            .sort_values("readmit_rate", ascending=True)
        )
        fig = px.bar(
            disp_summary, x="readmit_rate", y="discharge_disposition", orientation="h",
            labels={"discharge_disposition": "", "readmit_rate": "Readmission Rate (%)"},
            hover_data={"encounters": True},
            color_discrete_sequence=["#2f6690"],
        )
        fig.update_layout(height=380)
        st.plotly_chart(fig, use_container_width=True)

    st.subheader("Readmission Rate by Age Band")
    age_order = ["[0-10)", "[10-20)", "[20-30)", "[30-40)", "[40-50)", "[50-60)", "[60-70)", "[70-80)", "[80-90)", "[90-100)"]
    age_summary = (
        filtered.groupby("age_band", observed=True)
        .agg(encounters=("encounter_id", "count"), readmit_rate=("readmitted_30d_flag", lambda s: round(100 * s.mean(), 2)))
        .reindex(age_order)
        .reset_index()
    )
    fig = px.line(
        age_summary, x="age_band", y="readmit_rate", markers=True,
        labels={"age_band": "Age Band", "readmit_rate": "Readmission Rate (%)"},
        hover_data={"encounters": True},
    )
    fig.update_traces(line_color="#2f6690")
    fig.update_layout(height=350)
    st.plotly_chart(fig, use_container_width=True)

    st.markdown(
        "> Patients discharged to another rehab facility show a notably higher readmission rate than "
        "those discharged straight home. \"Expired\" shows 0% by definition — a patient who died cannot "
        "be readmitted, which is an interpretation note, not a finding."
    )

# ---------------------------------------------------------------------
# TAB 3: Model Insights
# ---------------------------------------------------------------------
with tab3:
    st.subheader("Model Comparison: Class Weighting vs. SMOTE, Across Three Model Families")
    st.caption(
        "Accuracy excluded deliberately — with an 11.16% positive class, it would be misleading. "
        "Not affected by the sidebar filters — these are trained-model results on a fixed train/test split, "
        "not a live data slice."
    )

    model_df_sorted = model_df.sort_values("pr_auc", ascending=False).reset_index(drop=True)
    best_model = model_df_sorted.iloc[0]["model"]

    def highlight_best(row):
        return ["background-color: #eef7f1; font-weight: 600" if row["model"] == best_model else "" for _ in row]

    st.dataframe(
        model_df_sorted.style.apply(highlight_best, axis=1).format(
            {"precision": "{:.3f}", "recall": "{:.3f}", "f1": "{:.3f}", "roc_auc": "{:.3f}", "pr_auc": "{:.3f}"}
        ),
        use_container_width=True,
        hide_index=True,
    )

    col1, col2 = st.columns([3, 2])

    with col1:
        st.subheader("Precision / Recall / F1 by Model")
        melted = model_df.melt(id_vars="model", value_vars=["precision", "recall", "f1"], var_name="metric", value_name="value")
        fig = px.bar(
            melted, x="model", y="value", color="metric", barmode="group",
            color_discrete_sequence=["#2f6690", "#d1495b", "#79a339"],
        )
        fig.update_layout(height=400, xaxis_tickangle=-30)
        st.plotly_chart(fig, use_container_width=True)

    with col2:
        st.subheader("Chosen Operating Point")
        st.markdown(
            f"Best model by PR-AUC: **{best_model}**.\n\n"
            "Threshold tuned for ~70% recall (0.466), not the default 0.5."
        )

        cm = go.Figure(data=go.Heatmap(
            z=[[5822, 7223], [378, 881]],
            x=["Pred: No Readmit", "Pred: Readmit"],
            y=["Actual: No Readmit", "Actual: Readmit"],
            text=[[5822, 7223], [378, 881]],
            texttemplate="%{text:,}",
            colorscale="Blues",
            showscale=False,
        ))
        cm.update_layout(height=280, margin=dict(l=10, r=10, t=10, b=10))
        st.plotly_chart(cm, use_container_width=True)

        st.markdown(
            "At this threshold: **70.0% recall**, **10.9% precision**. Catching 7 in 10 true readmissions "
            "is worth the false-alarm cost, given a missed readmission is far costlier than an unnecessary "
            "follow-up call."
        )

st.markdown("---")
st.caption(
    "Generated from the processed Diabetes 130-US Hospitals dataset via a PostgreSQL analysis pipeline. "
    "All figures sourced from executed SQL queries and the modeling notebook — none are hard-coded estimates."
)
