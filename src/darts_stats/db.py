"""DuckDB-Verbindung und Hilfsfunktionen fuer die lokale Analytics-Datenbank."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import duckdb
import polars as pl

from darts_stats.config import DB_PATH, ensure_directories


def get_connection(db_path: Path | str | None = None, read_only: bool = False) -> duckdb.DuckDBPyConnection:
    """Oeffnet eine DuckDB-Verbindung (default: data/darts.duckdb)."""
    ensure_directories()
    target = str(db_path or DB_PATH)
    return duckdb.connect(target, read_only=read_only)


def query_pl(
    con: duckdb.DuckDBPyConnection,
    sql: str,
    params: list[Any] | None = None,
) -> pl.DataFrame:
    """Fuehrt eine DuckDB-Abfrage aus und gibt das Ergebnis als Polars DataFrame zurueck."""
    rel = con.sql(sql, params=params) if params is not None else con.sql(sql)
    df = pl.from_arrow(rel.to_arrow_table())
    # DuckDB SUM() liefert teils Decimal(38,0) -> sauber in Int64/Float64 wandeln (fuer Plotly/Pandas)
    casts = []
    for col_name, dtype in df.schema.items():
        if isinstance(dtype, pl.Decimal):
            target_type = pl.Int64 if dtype.scale == 0 else pl.Float64
            casts.append(pl.col(col_name).cast(target_type))
    if casts:
        df = df.with_columns(casts)
    return df
