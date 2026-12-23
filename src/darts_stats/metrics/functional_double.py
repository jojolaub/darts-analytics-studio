"""Stufe 2 (Visit-Level): Functional Doppelquote vs. klassische Doppelquote."""

from __future__ import annotations

import duckdb
import polars as pl

from darts_stats.db import query_pl
from darts_stats.metrics._filters import visit_scope_where


def functional_double_rate(
    con: duckdb.DuckDBPyConnection,
    min_double_visits: int = 20,
    tournament_scope: str = "all",
    max_opp_rank: int | None = None,
    min_matches: int = 1,
    televised_only: bool = False,
) -> pl.DataFrame:
    """Berechnet die Functional Doppelquote (Checkouts / Aufnahmen mit >= 1 Doppel-Dart)."""
    effective_scope = "tv" if televised_only and tournament_scope == "all" else tournament_scope
    where_sql = visit_scope_where(effective_scope, max_opp_rank)
    return query_pl(
        con,
        f"""
        SELECT
            player_id,
            player_name,
            MIN(player_rank) AS world_rank,
            COUNT(DISTINCT match_id) AS matches_played,
            COUNT(*) AS double_visits,
            SUM(CASE WHEN is_checkout THEN 1 ELSE 0 END) AS checkouts,
            SUM(double_attempts) AS total_double_darts,
            ROUND(
                100.0 * SUM(CASE WHEN is_checkout THEN 1 ELSE 0 END) / COUNT(*),
                2
            ) AS functional_double_pct,
            ROUND(
                100.0 * SUM(CASE WHEN is_checkout THEN 1 ELSE 0 END) / NULLIF(SUM(double_attempts), 0),
                2
            ) AS classic_double_pct,
            ROUND(
                (100.0 * SUM(CASE WHEN is_checkout THEN 1 ELSE 0 END) / COUNT(*))
                - (100.0 * SUM(CASE WHEN is_checkout THEN 1 ELSE 0 END) / NULLIF(SUM(double_attempts), 0)),
                2
            ) AS functional_vs_classic_pp,
            ROUND(AVG(double_attempts), 2) AS avg_double_darts_per_visit
        FROM visits
        WHERE {where_sql}
          AND double_attempts > 0
        GROUP BY player_id, player_name
        HAVING COUNT(DISTINCT match_id) >= ?
           AND COUNT(*) >= ?
        ORDER BY functional_double_pct DESC
        """,
        [min_matches, min_double_visits],
    )
