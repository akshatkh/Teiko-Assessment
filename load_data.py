from __future__ import print_function

import csv
import io
import os
import sqlite3


ROOT_DIR = os.path.dirname(os.path.abspath(__file__))
OUTPUT_DIR = os.path.join(ROOT_DIR, "outputs")
CSV_PATH = os.path.join(ROOT_DIR, "cell-count.csv")
DB_PATH = os.path.join(OUTPUT_DIR, "cell_count.db")

CELL_TYPE_COLUMNS = [
    "b_cell",
    "cd8_t_cell",
    "cd4_t_cell",
    "nk_cell",
    "monocyte",
]


def initialize_database(conn):
    conn.execute("PRAGMA foreign_keys = ON;")

    conn.executescript(
        """
        CREATE TABLE projects (
            project_id TEXT PRIMARY KEY
        );

        CREATE TABLE subjects (
            subject_id TEXT PRIMARY KEY,
            project_id TEXT NOT NULL,
            condition TEXT NOT NULL,
            age INTEGER NOT NULL,
            sex TEXT NOT NULL CHECK (sex IN ('M', 'F')),
            treatment TEXT NOT NULL,
            response TEXT CHECK (response IN ('yes', 'no') OR response IS NULL),
            FOREIGN KEY (project_id) REFERENCES projects (project_id)
        );

        CREATE TABLE samples (
            sample_id TEXT PRIMARY KEY,
            subject_id TEXT NOT NULL,
            sample_type TEXT NOT NULL,
            time_from_treatment_start INTEGER NOT NULL,
            FOREIGN KEY (subject_id) REFERENCES subjects (subject_id)
        );

        CREATE TABLE cell_types (
            cell_type_id INTEGER PRIMARY KEY AUTOINCREMENT,
            cell_type_name TEXT NOT NULL UNIQUE
        );

        CREATE TABLE sample_cell_counts (
            sample_id TEXT NOT NULL,
            cell_type_id INTEGER NOT NULL,
            cell_count INTEGER NOT NULL CHECK (cell_count >= 0),
            PRIMARY KEY (sample_id, cell_type_id),
            FOREIGN KEY (sample_id) REFERENCES samples (sample_id),
            FOREIGN KEY (cell_type_id) REFERENCES cell_types (cell_type_id)
        );

        CREATE INDEX idx_subjects_project ON subjects (project_id);
        CREATE INDEX idx_samples_subject ON samples (subject_id);
        CREATE INDEX idx_samples_time ON samples (time_from_treatment_start);
        CREATE INDEX idx_counts_cell_type ON sample_cell_counts (cell_type_id);
        """
    )


def load_csv_into_database(conn):
    for cell_type in CELL_TYPE_COLUMNS:
        conn.execute(
            "INSERT INTO cell_types (cell_type_name) VALUES (?)",
            (cell_type,),
        )

    cell_type_map = {
        name: cell_type_id
        for cell_type_id, name in conn.execute(
            "SELECT cell_type_id, cell_type_name FROM cell_types"
        )
    }

    with io.open(CSV_PATH, "r", newline="", encoding="utf-8") as csv_file:
        reader = csv.DictReader(csv_file)

        for row in reader:
            response = row["response"].strip() or None

            conn.execute(
                "INSERT OR IGNORE INTO projects (project_id) VALUES (?)",
                (row["project"],),
            )

            conn.execute(
                """
                INSERT OR IGNORE INTO subjects
                (subject_id, project_id, condition, age, sex, treatment, response)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    row["subject"],
                    row["project"],
                    row["condition"],
                    int(row["age"]),
                    row["sex"],
                    row["treatment"],
                    response,
                ),
            )

            conn.execute(
                """
                INSERT INTO samples
                (sample_id, subject_id, sample_type, time_from_treatment_start)
                VALUES (?, ?, ?, ?)
                """,
                (
                    row["sample"],
                    row["subject"],
                    row["sample_type"],
                    int(row["time_from_treatment_start"]),
                ),
            )

            for cell_type in CELL_TYPE_COLUMNS:
                conn.execute(
                    """
                    INSERT INTO sample_cell_counts
                    (sample_id, cell_type_id, cell_count)
                    VALUES (?, ?, ?)
                    """,
                    (
                        row["sample"],
                        cell_type_map[cell_type],
                        int(row[cell_type]),
                    ),
                )


def main():
    if not os.path.exists(CSV_PATH):
        raise IOError("CSV not found: {0}".format(CSV_PATH))

    os.makedirs(OUTPUT_DIR, exist_ok=True)
    if os.path.exists(DB_PATH):
        os.remove(DB_PATH)

    with sqlite3.connect(DB_PATH) as conn:
        initialize_database(conn)
        load_csv_into_database(conn)
        conn.commit()

    print("Database created at: {0}".format(DB_PATH))


if __name__ == "__main__":
    main()
