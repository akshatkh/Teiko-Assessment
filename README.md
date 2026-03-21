# Teiko-Assessment

Repository for the solution files for Teiko's technical assessment.

---

## Quick Start

### Prerequisites

- Python 3.x
- `pip` (or `pip3`)

### Run Everything

```bash
make setup      # Install dependencies
make pipeline   # Build DB, load data, generate all outputs
make dashboard  # Start interactive dashboard
```

The dashboard will open in your browser (`http://localhost:8501`).

---

## GitHub Codespaces

1. Open the repo in GitHub Codespaces.
2. In the terminal, run:

   ```bash
   make setup
   make pipeline
   make dashboard
   ```

3. When prompted, click **Open in Browser** or use the forwarded port for the Streamlit app.

---

## Outputs

All generated files are written to the `outputs/` directory:

| File | Description |
|------|-------------|
| `cell_count.db` | SQLite database (Part 1) |
| `initial_analysis.csv` | Part 2: relative frequency per sample × population |
| `initial_analysis.csv` | Same as above (pipeline copy) |
| `trial_subset.csv` | Part 3: melanoma + miraclib + PBMC subset |
| `significance_results.csv` | Mann-Whitney U + Bonferroni results |
| `boxplot.html` | Part 3: boxplot (responders vs non-responders) |
| `baseline_samples.csv` | Part 4: baseline melanoma + miraclib + PBMC samples |
| `samples_per_project.csv` | Samples per project |
| `subjects_by_response.csv` | Subject counts by response |
| `subjects_by_sex.csv` | Subject counts by sex |


---

## Makefile Targets

| Target | Description |
|--------|-------------|
| `make setup` | Installs dependencies from `requirements.txt` |
| `make pipeline` | Runs full pipeline: `load_data.py` → `initial_analysis.py` → `run_pipeline.py` |
| `make dashboard` | Starts the dashboard |

---

## Relational Database Schema

### Design

The schema is normalized to avoid redundancy:

- **`projects`** — Project IDs (prj1, prj2, prj3)
- **`subjects`** — One row per subject (project, condition, age, sex, treatment, response)
- **`samples`** — One row per sample (subject, sample_type, time_from_treatment_start)
- **`cell_types`** — Immune cell populations (b_cell, cd8_t_cell, cd4_t_cell, nk_cell, monocyte)
- **`sample_cell_counts`** — Counts per sample × cell type

### Rationale

- **Normalization** — Subject metadata is stored once, and the samples reference subjects with foreign keys.
- **Extensibility** — New projects, subjects, or cell types are added without changing the table structure.
- **Scalability** — Indexes on `project_id`, `subject_id`, `time_from_treatment_start` keep the queries fast as the data grows.

### Scaling

For hundreds of projects, thousands of samples, and varied analytics:

- Partitioning by project or time range can be added.
- SQLite can be replaced with PostgreSQL for concurrency.
- Materialized views or summary tables can cache frequently used aggregates.

---

## Code Structure

| File | Role |
|------|------|
| `load_data.py` | Part 1: creates the schema, loading `cell-count.csv` into SQLite |
| `initial_analysis.py` | Part 2: computes the relative frequencies and writes `initial_analysis.csv` |
| `run_pipeline.py` | Does Parts 2–4 of the assessment: summary table, statistical tests, boxplot, subset summaries |
| `dashboard.py` | Streamlit app: table, boxplot + significance, subset tables |

Design:

- **Separation of parts** — DB loading, analysis, and visualization in separate scripts.
- **Single source** — All analytics read from `outputs/cell_count.db`.
- **Reusable queries** — SQL shared between `run_pipeline.py` and `dashboard.py`.

---

## Dashboard

Run `make dashboard`, then use the URL shown in the **Ports** panel (e.g. `https://*-8501.usw3.devtunnels.ms`). The exact URL is generated when you start the dashboard.
