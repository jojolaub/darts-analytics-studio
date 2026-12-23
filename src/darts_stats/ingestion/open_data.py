"""Laedt die echten PDC Open-Data-CSVs (Darts Nightly) in Silver-Parquet und DuckDB."""

from __future__ import annotations

from pathlib import Path

import duckdb

from darts_stats.config import OPEN_DATA_DIR, SILVER_DIR, ensure_directories

OPEN_DATA_TABLES: dict[str, str] = {
    "open_players": "players.csv",
    "open_player_seasons": "player-seasons.csv",
    "open_player_doubles": "player-doubles.csv",
    "open_checkout_by_score": "checkout-by-score.csv",
    "open_head_to_head": "head-to-head.csv",
    "open_player_splits": "player-splits.csv",
    "open_leg_lengths": "leg-lengths.csv",
    "open_order_of_merit": "order-of-merit-history.csv",
    "open_predictions_backtest": "predictions-backtest.csv",
    "open_roll_of_honour": "roll-of-honour.csv",
    "open_player_throw_splits": "player-throw-splits.csv",
    "open_titles": "titles.csv",
}


def ingest_open_data(
    con: duckdb.DuckDBPyConnection,
    source_dir: Path | None = None,
) -> dict[str, int]:
    """Liest echte Open-Data-CSVs ein, speichert Silver-Parquet und erstellt DuckDB-Tabellen."""
    ensure_directories()
    src = source_dir or OPEN_DATA_DIR
    if not src.exists():
        raise FileNotFoundError(
            f"Open-Data-Verzeichnis nicht gefunden: {src}. "
            "Bitte pruefe data/01_raw/darts-analytics-open-data."
        )

    row_counts: dict[str, int] = {}
    for table_name, filename in OPEN_DATA_TABLES.items():
        csv_path = src / filename
        if not csv_path.exists():
            continue

        parquet_path = SILVER_DIR / f"{table_name}.parquet"
        csv_sql = str(csv_path).replace("\\", "/")
        parquet_sql = str(parquet_path).replace("\\", "/")

        con.execute(
            f"""
            CREATE OR REPLACE TABLE {table_name} AS
            SELECT * FROM read_csv_auto('{csv_sql}', header=true, ignore_errors=true)
            """
        )
        con.execute(f"COPY {table_name} TO '{parquet_sql}' (FORMAT PARQUET)")
        count = con.execute(f"SELECT COUNT(*) FROM {table_name}").fetchone()[0]
        row_counts[table_name] = int(count)

    return row_counts
