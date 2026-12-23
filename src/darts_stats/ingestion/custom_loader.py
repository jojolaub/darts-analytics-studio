"""Drop-in Loader fuer eigene echte Match- und Visit-CSVs/Parquets (z. B. DartConnect / Autodarts).

Sobald du echte Stage-1- (`matches.csv`) oder Stage-2-Daten (`visits.csv`) in
`data/01_raw/custom_imports/` ablegst, reichert dieser Loader automatisch fehlende
Kontext-Spalten wie `opp_missed_double_prev_visit` per SQL-Window-Function an und
laedt sie in dasselbe Silver-Schema.
"""

from __future__ import annotations

from pathlib import Path

import duckdb

from darts_stats.config import CUSTOM_IMPORT_DIR, SILVER_DIR, ensure_directories


def ingest_custom_visits(
    con: duckdb.DuckDBPyConnection,
    visits_file: Path | None = None,
    replace_existing: bool = True,
) -> int:
    """Importiert echte Visit-Daten (CSV oder Parquet) und berechnet Gegner-Vorzugs-Flags."""
    ensure_directories()
    path = visits_file or (CUSTOM_IMPORT_DIR / "visits.csv")
    if not path.exists():
        raise FileNotFoundError(f"Keine Custom-Visit-Datei gefunden unter: {path}")

    path_sql = str(path).replace("\\", "/")
    reader = (
        f"read_parquet('{path_sql}')"
        if path.suffix.lower() == ".parquet"
        else f"read_csv_auto('{path_sql}', header=true)"
    )

    query = f"""
        WITH base AS (
            SELECT * FROM {reader}
        ),
        enriched AS (
            SELECT
                *,
                COALESCE(
                    LAG(double_attempts) OVER (PARTITION BY leg_id ORDER BY visit_number),
                    0
                ) AS calc_opp_double_attempts_prev_visit,
                COALESCE(
                    LAG(double_attempts) OVER (PARTITION BY leg_id ORDER BY visit_number) > 0
                    AND NOT COALESCE(LAG(is_checkout) OVER (PARTITION BY leg_id ORDER BY visit_number), FALSE),
                    FALSE
                ) AS calc_opp_missed_double_prev_visit,
                LAG(points) OVER (PARTITION BY leg_id ORDER BY visit_number) AS calc_opp_points_prev_visit,
                LAG(score_before) OVER (PARTITION BY leg_id ORDER BY visit_number) AS calc_opp_score_before_prev_visit
            FROM base
        )
        SELECT
            visit_id,
            match_id,
            leg_id,
            leg_number,
            visit_number,
            player_id,
            player_name,
            opponent_id,
            opponent_name,
            score_before,
            points,
            score_after,
            opp_score_before,
            darts_used,
            double_attempts,
            is_checkout,
            is_bust,
            is_deciding_leg,
            calc_opp_missed_double_prev_visit AS opp_missed_double_prev_visit,
            calc_opp_double_attempts_prev_visit AS opp_double_attempts_prev_visit,
            calc_opp_points_prev_visit AS opp_points_prev_visit,
            calc_opp_score_before_prev_visit AS opp_score_before_prev_visit,
            COALESCE(data_source, 'custom_import') AS data_source
        FROM enriched
    """

    if replace_existing:
        con.execute(f"CREATE OR REPLACE TABLE visits AS {query}")
    else:
        con.execute(f"INSERT INTO visits {query}")

    silver_sql = str(SILVER_DIR / "visits.parquet").replace("\\", "/")
    con.execute(f"COPY visits TO '{silver_sql}' (FORMAT PARQUET)")
    return int(con.execute("SELECT COUNT(*) FROM visits").fetchone()[0])
