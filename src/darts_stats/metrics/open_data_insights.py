"""Analysen direkt auf den echten PDC Open-Data-Tabellen (Darts Nightly)."""

from __future__ import annotations

import duckdb
import polars as pl

from darts_stats.db import query_pl


def clutch_vs_normal_doubles(
    con: duckdb.DuckDBPyConnection,
    season: int = 2026,
    min_dbl_attempts: int = 200,
    min_clutch_attempts: int = 15,
) -> pl.DataFrame:
    """Vergleicht echte PDC-Clutch-Doppelquote (Deciding Legs) mit der normalen Doppelquote."""
    return query_pl(
        con,
        """
        SELECT
            name,
            season,
            matches,
            dbl_attempts,
            dbl_hits,
            ROUND(dbl_pct, 2) AS dbl_pct,
            clutch_attempts,
            clutch_hits,
            ROUND(clutch_pct, 2) AS clutch_pct,
            ROUND(clutch_pct - dbl_pct, 2) AS clutch_delta_pp,
            ROUND(darts_per_leg_won, 2) AS darts_per_leg_won
        FROM open_player_seasons
        WHERE season = ?
          AND scope = 'all'
          AND dbl_attempts >= ?
          AND clutch_attempts >= ?
          AND clutch_pct IS NOT NULL
        ORDER BY clutch_delta_pp DESC
        """,
        [season, min_dbl_attempts, min_clutch_attempts],
    )


def favorite_doubles_profile(
    con: duckdb.DuckDBPyConnection,
    player_name: str,
    season: int = 2026,
) -> pl.DataFrame:
    """Liefert die echten Trefferquoten eines Spielers pro Doppelfeld (D20, D16, D8, DB, ...)."""
    return query_pl(
        con,
        """
        SELECT
            name,
            season,
            target,
            attempts,
            hits,
            ROUND(hit_pct, 1) AS hit_pct
        FROM open_player_doubles
        WHERE LOWER(name) = LOWER(?)
          AND season = ?
        ORDER BY attempts DESC
        """,
        [player_name, season],
    )
