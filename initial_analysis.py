from __future__ import print_function

import csv
import os
import sqlite3
import sys


ROOT_DIR = os.path.dirname(os.path.abspath(__file__))
OUTPUT_DIR = os.path.join(ROOT_DIR, "outputs")
DB_PATH = os.path.join(OUTPUT_DIR, "cell_count.db")
OUTPUT_CSV_PATH = os.path.join(OUTPUT_DIR, "initial_analysis.csv")


def get_frequency_rows(conn):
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
        ROUND((scc.cell_count * 100.0) / st.total_count, 4) AS percentage
    FROM sample_cell_counts scc
    JOIN samples s
        ON s.sample_id = scc.sample_id
    JOIN sample_totals st
        ON st.sample_id = scc.sample_id
    JOIN cell_types ct
        ON ct.cell_type_id = scc.cell_type_id
    ORDER BY s.sample_id, ct.cell_type_name;
    """
    return conn.execute(query)


def write_summary_csv(conn):
    with open(OUTPUT_CSV_PATH, "w", newline="") as output_file:
        writer = csv.writer(output_file)
        writer.writerow(["sample", "total_count", "population", "count", "percentage"])
        for row in get_frequency_rows(conn):
            writer.writerow(row)


def main():
    if not os.path.exists(DB_PATH):
        print(
            "Database not found at {0}. Run 'python load_data.py' first.".format(DB_PATH),
            file=sys.stderr,
        )
        sys.exit(1)

    with sqlite3.connect(DB_PATH) as conn:
        write_summary_csv(conn)

    print("Analysis written to: {0}".format(OUTPUT_CSV_PATH))


if __name__ == "__main__":
    main()
