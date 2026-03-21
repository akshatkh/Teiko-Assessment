import os
import sqlite3

import pandas as pd
import plotly.express as px
from scipy.stats import mannwhitneyu


ROOT_DIR = os.path.dirname(os.path.abspath(__file__))
OUTPUT_DIR = os.path.join(ROOT_DIR, "outputs")
DB_PATH = os.path.join(OUTPUT_DIR, "cell_count.db")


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


def load_trial_subset(conn):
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
            p_value = float(
                mannwhitneyu(responders, nonresponders, alternative="two-sided").pvalue
            )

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
    if not os.path.exists(DB_PATH):
        raise IOError("Database not found: {0}. Run load_data.py first.".format(DB_PATH))

    os.makedirs(OUTPUT_DIR, exist_ok=True)

    with sqlite3.connect(DB_PATH) as conn:
        summary_df = load_summary_table(conn)
        summary_df.to_csv(os.path.join(OUTPUT_DIR, "initial_analysis.csv"), index=False)

        trial_df = load_trial_subset(conn)
        trial_df.to_csv(os.path.join(OUTPUT_DIR, "trial_subset.csv"), index=False)

        sig_df = get_significance_table(trial_df)
        sig_df.to_csv(os.path.join(OUTPUT_DIR, "significance_results.csv"), index=False)

        fig = px.box(
            trial_df,
            x="population",
            y="percentage",
            color="response",
            points="all",
            title="Miraclib melanoma PBMC: population relative frequency by response",
            labels={
                "population": "Cell population",
                "percentage": "Relative frequency (%)",
                "response": "Response",
            },
        )
        fig.write_html(os.path.join(OUTPUT_DIR, "boxplot.html"), include_plotlyjs="cdn")

        baseline_df = load_baseline_subset(conn)
        baseline_df.to_csv(os.path.join(OUTPUT_DIR, "baseline_samples.csv"), index=False)

        samples_per_project = (
            baseline_df.groupby("project")["sample"].nunique().reset_index(name="n_samples")
        )
        samples_per_project.to_csv(
            os.path.join(OUTPUT_DIR, "samples_per_project.csv"), index=False
        )

        response_counts = (
            baseline_df[["subject", "response"]]
            .drop_duplicates()
            .groupby("response")["subject"]
            .nunique()
            .reset_index(name="n_subjects")
        )
        response_counts.to_csv(
            os.path.join(OUTPUT_DIR, "subjects_by_response.csv"), index=False
        )

        sex_counts = (
            baseline_df[["subject", "sex"]]
            .drop_duplicates()
            .groupby("sex")["subject"]
            .nunique()
            .reset_index(name="n_subjects")
        )
        sex_counts.to_csv(os.path.join(OUTPUT_DIR, "subjects_by_sex.csv"), index=False)

    print("Pipeline outputs written to: {0}".format(OUTPUT_DIR))


if __name__ == "__main__":
    main()
