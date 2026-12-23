"""Stufe 2: Match Rating v1 (0-100) auf Basis von 4 gewichteten Saeulen."""

from __future__ import annotations

import duckdb
import polars as pl

from darts_stats.db import query_pl
from darts_stats.metrics._filters import visit_scope_where


def player_match_rating_v1(
    con: duckdb.DuckDBPyConnection,
    min_visits: int = 50,
    min_matches: int = 1,
    tournament_scope: str = "all",
    max_opp_rank: int | None = None,
    televised_only: bool = False,
) -> pl.DataFrame:
    """Berechnet das aggregierte Match Rating v1 (0-100) pro Spieler inkl. aller 4 Teilsaeulen."""
    effective_scope = "tv" if televised_only and tournament_scope == "all" else tournament_scope
    where_sql = visit_scope_where(effective_scope, max_opp_rank)
    return query_pl(
        con,
        f"""
        WITH agg AS (
            SELECT
                player_id,
                player_name,
                MIN(player_rank) AS world_rank,
                COUNT(DISTINCT match_id) AS matches_played,
                COUNT(*) AS total_visits,
                ROUND(3.0 * SUM(points) / NULLIF(SUM(darts_used), 0), 2) AS overall_avg,
                ROUND(AVG(CASE WHEN score_before > 170 THEN points END), 2) AS scoring_avg_gt170,
                ROUND(
                    100.0 * SUM(CASE WHEN double_attempts > 0 AND is_checkout THEN 1 ELSE 0 END)
                    / NULLIF(SUM(CASE WHEN double_attempts > 0 THEN 1 ELSE 0 END), 0),
                    2
                ) AS functional_double_pct,
                ROUND(
                    100.0 * SUM(
                        CASE
                            WHEN double_attempts > 0
                                 AND (opp_score_before < 100 OR is_deciding_leg)
                                 AND is_checkout
                            THEN 1 ELSE 0
                        END
                    )
                    / NULLIF(
                        SUM(
                            CASE
                                WHEN double_attempts > 0
                                     AND (opp_score_before < 100 OR is_deciding_leg)
                                THEN 1 ELSE 0
                            END
                        ),
                        0
                    ),
                    2
                ) AS clutch_func_dbl_pct,
                ROUND(
                    100.0 * SUM(CASE WHEN score_before > 170 AND points >= 100 THEN 1 ELSE 0 END)
                    / NULLIF(SUM(CASE WHEN score_before > 170 THEN 1 ELSE 0 END), 0),
                    2
                ) AS ton_plus_pct,
                ROUND(
                    100.0 * SUM(CASE WHEN score_before > 170 AND points < 45 THEN 1 ELSE 0 END)
                    / NULLIF(SUM(CASE WHEN score_before > 170 THEN 1 ELSE 0 END), 0),
                    2
                ) AS low_visit_lt45_pct
            FROM visits
            WHERE {where_sql}
            GROUP BY player_id, player_name
            HAVING COUNT(*) >= ?
               AND COUNT(DISTINCT match_id) >= ?
        ),
        scored AS (
            SELECT
                *,
                LEAST(100.0, GREATEST(0.0, (scoring_avg_gt170 - 75.0) / 35.0 * 100.0))
                    AS score_scoring,
                LEAST(100.0, GREATEST(0.0, (functional_double_pct - 30.0) / 40.0 * 100.0))
                    AS score_finishing,
                LEAST(100.0, GREATEST(0.0, (COALESCE(clutch_func_dbl_pct, functional_double_pct) - 30.0) / 40.0 * 100.0))
                    AS score_clutch,
                LEAST(100.0, GREATEST(0.0, ((ton_plus_pct - low_visit_lt45_pct) - 10.0) / 45.0 * 100.0))
                    AS score_consistency
            FROM agg
        )
        SELECT
            player_id,
            player_name,
            world_rank,
            matches_played,
            overall_avg,
            scoring_avg_gt170,
            functional_double_pct,
            clutch_func_dbl_pct,
            ton_plus_pct,
            low_visit_lt45_pct,
            ROUND(score_scoring, 1) AS rating_scoring,
            ROUND(score_finishing, 1) AS rating_finishing,
            ROUND(score_clutch, 1) AS rating_clutch,
            ROUND(score_consistency, 1) AS rating_consistency,
            ROUND(
                0.40 * score_scoring
                + 0.30 * score_finishing
                + 0.20 * score_clutch
                + 0.10 * score_consistency,
                1
            ) AS match_rating_v1
        FROM scored
        ORDER BY match_rating_v1 DESC
        """,
        [min_visits, min_matches],
    )
