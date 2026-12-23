"""Stufe 2 (Visit-Level): Reaktion auf starke (140+/180) und schwache (<45/<60) Gegner-Aufnahmen."""

from __future__ import annotations

import duckdb
import polars as pl

from darts_stats.db import query_pl
from darts_stats.metrics._filters import visit_scope_where


def response_to_strong_opponent_visit(
    con: duckdb.DuckDBPyConnection,
    min_opp_points: int = 140,
    tournament_scope: str = "all",
    max_opp_rank: int | None = None,
    min_events: int = 10,
    min_matches: int = 1,
) -> pl.DataFrame:
    """Misst den eigenen Scoring-Average (>170) direkt nach einer starken Gegner-Aufnahme (z. B. >=140 oder =180)."""
    where_sql = visit_scope_where(tournament_scope, max_opp_rank)
    return query_pl(
        con,
        f"""
        SELECT
            player_id,
            player_name,
            MIN(player_rank) AS world_rank,
            COUNT(DISTINCT match_id) AS matches_played,
            SUM(CASE WHEN opp_points_prev_visit >= ? THEN 1 ELSE 0 END) AS strong_opp_events,
            ROUND(AVG(CASE WHEN opp_points_prev_visit >= ? THEN points END), 2)
                AS avg_after_strong_opp,
            ROUND(AVG(CASE WHEN opp_points_prev_visit < ? THEN points END), 2)
                AS avg_after_normal_opp,
            ROUND(
                AVG(CASE WHEN opp_points_prev_visit >= ? THEN points END)
                - AVG(CASE WHEN opp_points_prev_visit < ? THEN points END),
                2
            ) AS response_delta_pts
        FROM visits
        WHERE {where_sql}
          AND score_before > 170
          AND opp_points_prev_visit IS NOT NULL
          AND opp_score_before_prev_visit > 170
        GROUP BY player_id, player_name
        HAVING COUNT(DISTINCT match_id) >= ?
           AND SUM(CASE WHEN opp_points_prev_visit >= ? THEN 1 ELSE 0 END) >= ?
        ORDER BY response_delta_pts DESC
        """,
        [
            min_opp_points,
            min_opp_points,
            min_opp_points,
            min_opp_points,
            min_opp_points,
            min_matches,
            min_opp_points,
            min_events,
        ],
    )


def punish_weak_opponent_visit(
    con: duckdb.DuckDBPyConnection,
    max_opp_points: int = 45,
    tournament_scope: str = "all",
    max_opp_rank: int | None = None,
    min_events: int = 10,
    min_matches: int = 1,
) -> pl.DataFrame:
    """Misst den eigenen Scoring-Average (>170) direkt nach einer schwachen Gegner-Aufnahme (z. B. <45 oder <60)."""
    where_sql = visit_scope_where(tournament_scope, max_opp_rank)
    return query_pl(
        con,
        f"""
        SELECT
            player_id,
            player_name,
            MIN(player_rank) AS world_rank,
            COUNT(DISTINCT match_id) AS matches_played,
            SUM(CASE WHEN opp_points_prev_visit < ? THEN 1 ELSE 0 END) AS weak_opp_events,
            ROUND(AVG(CASE WHEN opp_points_prev_visit < ? THEN points END), 2)
                AS avg_after_weak_opp,
            ROUND(AVG(CASE WHEN opp_points_prev_visit >= ? THEN points END), 2)
                AS avg_after_normal_opp,
            ROUND(
                AVG(CASE WHEN opp_points_prev_visit < ? THEN points END)
                - AVG(CASE WHEN opp_points_prev_visit >= ? THEN points END),
                2
            ) AS punish_weak_delta_pts
        FROM visits
        WHERE {where_sql}
          AND score_before > 170
          AND opp_points_prev_visit IS NOT NULL
          AND opp_score_before_prev_visit > 170
        GROUP BY player_id, player_name
        HAVING COUNT(DISTINCT match_id) >= ?
           AND SUM(CASE WHEN opp_points_prev_visit < ? THEN 1 ELSE 0 END) >= ?
        ORDER BY punish_weak_delta_pts DESC
        """,
        [
            max_opp_points,
            max_opp_points,
            max_opp_points,
            max_opp_points,
            max_opp_points,
            min_matches,
            max_opp_points,
            min_events,
        ],
    )


def functional_double_after_opponent_error(
    con: duckdb.DuckDBPyConnection,
    max_opp_points: int = 45,
    tournament_scope: str = "all",
    max_opp_rank: int | None = None,
    min_error_double_visits: int = 5,
    min_matches: int = 1,
) -> pl.DataFrame:
    """Functional Doppelquote direkt nach einem Gegnerfehler (vergebenes Doppel ODER schwache Aufnahme < max_opp_points)."""
    where_sql = visit_scope_where(tournament_scope, max_opp_rank)
    return query_pl(
        con,
        f"""
        WITH flagged AS (
            SELECT
                match_id,
                player_id,
                player_name,
                player_rank,
                is_checkout,
                double_attempts,
                (
                    opp_missed_double_prev_visit = TRUE
                    OR (opp_points_prev_visit IS NOT NULL AND opp_points_prev_visit < ?)
                ) AS is_opp_error_prev_visit
            FROM visits
            WHERE {where_sql}
              AND double_attempts > 0
        )
        SELECT
            player_id,
            player_name,
            MIN(player_rank) AS world_rank,
            COUNT(DISTINCT match_id) AS matches_played,
            SUM(CASE WHEN is_opp_error_prev_visit THEN 1 ELSE 0 END) AS error_double_visits,
            SUM(CASE WHEN is_opp_error_prev_visit AND is_checkout THEN 1 ELSE 0 END) AS error_checkouts,
            ROUND(
                100.0 * SUM(CASE WHEN is_opp_error_prev_visit AND is_checkout THEN 1 ELSE 0 END)
                / NULLIF(SUM(CASE WHEN is_opp_error_prev_visit THEN 1 ELSE 0 END), 0),
                2
            ) AS func_dbl_after_opp_error_pct,
            SUM(CASE WHEN NOT is_opp_error_prev_visit THEN 1 ELSE 0 END) AS normal_double_visits,
            ROUND(
                100.0 * SUM(CASE WHEN NOT is_opp_error_prev_visit AND is_checkout THEN 1 ELSE 0 END)
                / NULLIF(SUM(CASE WHEN NOT is_opp_error_prev_visit THEN 1 ELSE 0 END), 0),
                2
            ) AS func_dbl_normal_pct,
            ROUND(
                (100.0 * SUM(CASE WHEN is_opp_error_prev_visit AND is_checkout THEN 1 ELSE 0 END)
                 / NULLIF(SUM(CASE WHEN is_opp_error_prev_visit THEN 1 ELSE 0 END), 0))
                -
                (100.0 * SUM(CASE WHEN NOT is_opp_error_prev_visit AND is_checkout THEN 1 ELSE 0 END)
                 / NULLIF(SUM(CASE WHEN NOT is_opp_error_prev_visit THEN 1 ELSE 0 END), 0)),
                2
            ) AS error_vs_normal_dbl_pp
        FROM flagged
        GROUP BY player_id, player_name
        HAVING COUNT(DISTINCT match_id) >= ?
           AND SUM(CASE WHEN is_opp_error_prev_visit THEN 1 ELSE 0 END) >= ?
        ORDER BY func_dbl_after_opp_error_pct DESC
        """,
        [max_opp_points, min_matches, min_error_double_visits],
    )
