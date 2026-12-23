"""Stufe 2 (Visit-Level): Punish-Checkout direkt nach vergebenen Gegner-Doppeln."""

from __future__ import annotations

import duckdb
import polars as pl

from darts_stats.db import query_pl
from darts_stats.metrics._filters import visit_scope_where


def punish_after_opponent_missed_double(
    con: duckdb.DuckDBPyConnection,
    min_punish_double_visits: int = 10,
    tournament_scope: str = "all",
    max_opp_rank: int | None = None,
    min_matches: int = 1,
    televised_only: bool = False,
) -> pl.DataFrame:
    """Berechnet Punish-Quoten, Delta zur Normalquote und den xCO-gewichteten Punish Score (0-100)."""
    effective_scope = "tv" if televised_only and tournament_scope == "all" else tournament_scope
    where_sql = visit_scope_where(effective_scope, max_opp_rank, alias="v")
    return query_pl(
        con,
        f"""
        WITH visits_with_xco AS (
            SELECT
                v.*,
                COALESCE(CAST(c.checkout_pct AS DOUBLE) / 100.0, 0.0) AS expected_co_prob,
                COALESCE(c.finishable, FALSE) AS is_finishable
            FROM visits v
            LEFT JOIN open_checkout_by_score c
                ON v.score_before = CAST(c.score_left AS INTEGER)
            WHERE {where_sql}
        ),
        agg AS (
            SELECT
                player_id,
                player_name,
                MIN(player_rank) AS world_rank,
                COUNT(DISTINCT match_id) AS matches_played,
                SUM(CASE WHEN opp_missed_double_prev_visit AND is_finishable THEN 1 ELSE 0 END)
                    AS punish_finish_chances,
                SUM(CASE WHEN opp_missed_double_prev_visit AND is_finishable AND is_checkout THEN 1 ELSE 0 END)
                    AS punish_checkouts,
                SUM(CASE WHEN opp_missed_double_prev_visit AND is_finishable THEN expected_co_prob ELSE 0.0 END)
                    AS punish_expected_checkouts,
                SUM(CASE WHEN opp_missed_double_prev_visit AND double_attempts > 0 THEN 1 ELSE 0 END)
                    AS punish_double_visits,
                SUM(CASE WHEN opp_missed_double_prev_visit AND double_attempts > 0 AND is_checkout THEN 1 ELSE 0 END)
                    AS punish_double_checkouts,
                SUM(CASE WHEN NOT opp_missed_double_prev_visit AND double_attempts > 0 THEN 1 ELSE 0 END)
                    AS normal_double_visits,
                SUM(CASE WHEN NOT opp_missed_double_prev_visit AND double_attempts > 0 AND is_checkout THEN 1 ELSE 0 END)
                    AS normal_double_checkouts
            FROM visits_with_xco
            GROUP BY player_id, player_name
        )
        SELECT
            player_id,
            player_name,
            world_rank,
            matches_played,
            punish_finish_chances,
            punish_checkouts,
            ROUND(100.0 * punish_checkouts / NULLIF(punish_finish_chances, 0), 2)
                AS punish_finish_rate_pct,
            ROUND(100.0 * punish_expected_checkouts / NULLIF(punish_finish_chances, 0), 2)
                AS expected_finish_rate_pct,
            ROUND(
                100.0 * (punish_checkouts - punish_expected_checkouts)
                / NULLIF(punish_finish_chances, 0),
                2
            ) AS punish_xco_delta_pp,
            punish_double_visits,
            ROUND(100.0 * punish_double_checkouts / NULLIF(punish_double_visits, 0), 2)
                AS punish_func_dbl_pct,
            ROUND(100.0 * normal_double_checkouts / NULLIF(normal_double_visits, 0), 2)
                AS normal_func_dbl_pct,
            ROUND(
                (100.0 * punish_double_checkouts / NULLIF(punish_double_visits, 0))
                - (100.0 * normal_double_checkouts / NULLIF(normal_double_visits, 0)),
                2
            ) AS punish_vs_normal_dbl_pp,
            ROUND(
                LEAST(
                    100.0,
                    GREATEST(
                        0.0,
                        50.0
                        + 1.8 * (
                            100.0 * (punish_checkouts - punish_expected_checkouts)
                            / NULLIF(punish_finish_chances, 0)
                        )
                        + 0.4 * (
                            (100.0 * punish_double_checkouts / NULLIF(punish_double_visits, 0))
                            - (100.0 * normal_double_checkouts / NULLIF(normal_double_visits, 0))
                        )
                    )
                ),
                1
            ) AS punish_score
        FROM agg
        WHERE matches_played >= ?
          AND punish_double_visits >= ?
        ORDER BY punish_score DESC
        """,
        [min_matches, min_punish_double_visits],
    )
