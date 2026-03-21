import os
import sqlite3

import pandas as pd
import plotly.express as px
import streamlit as st
from scipy.stats import mannwhitneyu


ROOT_DIR = os.path.dirname(os.path.abspath(__file__))
OUTPUT_DIR = os.path.join(ROOT_DIR, "outputs")
DB_PATH = os.path.join(OUTPUT_DIR, "cell_count.db")


def get_connection():
    return sqlite3.connect(DB_PATH)


def load_summary_table(conn):
    query = """
    WITH sample_totals AS (
        SELECT
            sample_id,
            SUM(cell_count) AS total_count
        FROM sample_cell_counts
        GROUP BY sample_id
    )
    SELECT
        s.sample_id AS sample,
        st.total_count AS total_count,
        ct.cell_type_name AS population,
        scc.cell_count AS count,
        (scc.cell_count * 100.0) / st.total_count AS percentage
    FROM sample_cell_counts scc
    JOIN samples s
        ON s.sample_id = scc.sample_id
    JOIN sample_totals st
        ON st.sample_id = scc.sample_id
    JOIN cell_types ct
        ON ct.cell_type_id = scc.cell_type_id
    ORDER BY s.sample_id, ct.cell_type_name;
    """
    return pd.read_sql_query(query, conn)


def load_miraclib_melanoma_pbmc(conn):
    query = """
    WITH sample_totals AS (
        SELECT
            sample_id,
            SUM(cell_count) AS total_count
        FROM sample_cell_counts
        GROUP BY sample_id
    )
    SELECT
        p.project_id AS project,
        sub.subject_id AS subject,
        sub.response AS response,
        sub.sex AS sex,
        s.sample_id AS sample,
        s.time_from_treatment_start AS time_from_treatment_start,
        ct.cell_type_name AS population,
        scc.cell_count AS count,
        st.total_count AS total_count,
        (scc.cell_count * 100.0) / st.total_count AS percentage
    FROM sample_cell_counts scc
    JOIN samples s
        ON s.sample_id = scc.sample_id
    JOIN subjects sub
        ON sub.subject_id = s.subject_id
    JOIN projects p
        ON p.project_id = sub.project_id
    JOIN cell_types ct
        ON ct.cell_type_id = scc.cell_type_id
    JOIN sample_totals st
        ON st.sample_id = scc.sample_id
    WHERE sub.condition = 'melanoma'
      AND sub.treatment = 'miraclib'
      AND s.sample_type = 'PBMC'
      AND sub.response IN ('yes', 'no')
    ORDER BY s.sample_id, ct.cell_type_name;
    """
    return pd.read_sql_query(query, conn)


def get_significance_table(filtered_df):
    rows = []
    for population in sorted(filtered_df["population"].unique()):
        pop_df = filtered_df[filtered_df["population"] == population]
        responders = pop_df[pop_df["response"] == "yes"]["percentage"]
        nonresponders = pop_df[pop_df["response"] == "no"]["percentage"]

        if len(responders) == 0 or len(nonresponders) == 0:
            p_value = None
        else:
            test_result = mannwhitneyu(
                responders,
                nonresponders,
                alternative="two-sided",
            )
            p_value = float(test_result.pvalue)

        rows.append(
            {
                "population": population,
                "n_responder_samples": int(len(responders)),
                "n_non_responder_samples": int(len(nonresponders)),
                "responder_median_pct": float(responders.median()) if len(responders) else None,
                "non_responder_median_pct": float(nonresponders.median())
                if len(nonresponders)
                else None,
                "p_value": p_value,
            }
        )

    result = pd.DataFrame(rows)
    result["p_value_bonferroni"] = result["p_value"] * len(result)
    result["p_value_bonferroni"] = result["p_value_bonferroni"].clip(upper=1.0)
    result["significant_alpha_0_05"] = result["p_value_bonferroni"] < 0.05
    return result.sort_values("p_value", na_position="last")


def load_baseline_subset(conn):
    query = """
    SELECT
        p.project_id AS project,
        sub.subject_id AS subject,
        sub.response AS response,
        sub.sex AS sex,
        s.sample_id AS sample
    FROM samples s
    JOIN subjects sub
        ON sub.subject_id = s.subject_id
    JOIN projects p
        ON p.project_id = sub.project_id
    WHERE sub.condition = 'melanoma'
      AND sub.treatment = 'miraclib'
      AND s.sample_type = 'PBMC'
      AND s.time_from_treatment_start = 0
    ORDER BY s.sample_id;
    """
    return pd.read_sql_query(query, conn)


def main():
    st.set_page_config(page_title="Loblaw Bio Immune Dashboard", layout="wide")
    st.title("Loblaw Bio Clinical Trial Dashboard")

    if not os.path.exists(DB_PATH):
        st.error("`cell_count.db` not found. Run `python load_data.py` first.")
        st.stop()

    with get_connection() as conn:
        summary_df = load_summary_table(conn)
        trial_df = load_miraclib_melanoma_pbmc(conn)
        baseline_df = load_baseline_subset(conn)

    tab1, tab2, tab3 = st.tabs(
        [
            "Part 2: Initial Analysis",
            "Part 3: Statistical Analysis",
            "Part 4: Subset Analysis",
        ]
    )

    with tab1:
        st.subheader("Relative frequency of each cell population per sample")
        st.caption("Each row is one population in one sample.")
        st.dataframe(
            summary_df.assign(percentage=summary_df["percentage"].round(4)),
            use_container_width=True,
            hide_index=True,
        )
        st.download_button(
            "Download Part 2 summary as CSV",
            data=summary_df.to_csv(index=False),
            file_name="initial_analysis.csv",
            mime="text/csv",
        )

    with tab2:
        st.subheader("Miraclib melanoma PBMC: responders vs non-responders")
        st.caption(
            "Data is filtered to melanoma + miraclib + PBMC + response yes/no. "
            "Mann-Whitney U test with Bonferroni correction is used per population."
        )

        times = sorted(trial_df["time_from_treatment_start"].unique().tolist())
        selected_times = st.multiselect(
            "Filter by time_from_treatment_start",
            options=times,
            default=times,
        )

        filtered_trial_df = trial_df[trial_df["time_from_treatment_start"].isin(selected_times)]
        if filtered_trial_df.empty:
            st.warning("No rows for selected filter.")
        else:
            fig = px.box(
                filtered_trial_df,
                x="population",
                y="percentage",
                color="response",
                points="all",
                title="Relative frequency by population and response group",
                labels={
                    "population": "Cell population",
                    "percentage": "Relative frequency (%)",
                    "response": "Response",
                },
            )
            st.plotly_chart(fig, use_container_width=True)

            sig_df = get_significance_table(filtered_trial_df)
            st.markdown("**Significance results**")
            st.dataframe(
                sig_df.assign(
                    responder_median_pct=sig_df["responder_median_pct"].round(4),
                    non_responder_median_pct=sig_df["non_responder_median_pct"].round(4),
                    p_value=sig_df["p_value"].round(6),
                    p_value_bonferroni=sig_df["p_value_bonferroni"].round(6),
                ),
                use_container_width=True,
                hide_index=True,
            )

            significant = sig_df[sig_df["significant_alpha_0_05"]]
            if significant.empty:
                st.info("No populations are significant at Bonferroni-adjusted alpha = 0.05.")
            else:
                st.success(
                    "Significant populations (adjusted p < 0.05): "
                    + ", ".join(significant["population"].tolist())
                )

    with tab3:
        st.subheader("Baseline melanoma PBMC samples treated with miraclib")
        st.caption(
            "Subset filter: condition=melanoma, treatment=miraclib, sample_type=PBMC, "
            "time_from_treatment_start=0."
        )
        st.dataframe(baseline_df, use_container_width=True, hide_index=True)

        samples_per_project = (
            baseline_df.groupby("project")["sample"].nunique().reset_index(name="n_samples")
        )
        response_counts = (
            baseline_df[["subject", "response"]]
            .drop_duplicates()
            .groupby("response")["subject"]
            .nunique()
            .reset_index(name="n_subjects")
        )
        sex_counts = (
            baseline_df[["subject", "sex"]]
            .drop_duplicates()
            .groupby("sex")["subject"]
            .nunique()
            .reset_index(name="n_subjects")
        )

        col1, col2, col3 = st.columns(3)
        with col1:
            st.markdown("**Samples per project**")
            st.dataframe(samples_per_project, use_container_width=True, hide_index=True)
        with col2:
            st.markdown("**Subjects by response**")
            st.dataframe(response_counts, use_container_width=True, hide_index=True)
        with col3:
            st.markdown("**Subjects by sex**")
            st.dataframe(sex_counts, use_container_width=True, hide_index=True)


if __name__ == "__main__":
    main()
