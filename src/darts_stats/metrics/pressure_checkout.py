"""Stufe 2 (Visit-Level): Checkout-Quote unter Druck & groesster Pressure-Swing."""

from __future__ import annotations

import duckdb
import polars as pl

from darts_stats.db import query_pl
from darts_stats.metrics._filters import visit_scope_where


def pressure_checkout_buckets(
    con: duckdb.DuckDBPyConnection,
    min_visits_per_bucket: int = 10,
    tournament_scope: str = "all",
    max_opp_rank: int | None = None,
    televised_only: bool = False,
) -> pl.DataFrame:
    """Analysiert Functional & Classic Double % pro Spieler nach Druck-Kategorie (Gegner-Restscore)."""
    effective_scope = "tv" if televised_only and tournament_scope == "all" else tournament_scope
    where_sql = visit_scope_where(effective_scope, max_opp_rank)
    return query_pl(
        con,
        f"""
        WITH categorized AS (
            SELECT
                player_id,
                player_name,
                double_attempts,
                is_checkout,
                CASE
                    WHEN opp_score_before IN (50) OR (opp_score_before <= 40 AND opp_score_before % 2 = 0)
                        THEN '1_1dart_finish (<=40/50)'
                    WHEN opp_score_before < 60
                        THEN '2_high (<60)'
                    WHEN opp_score_before < 100
                        THEN '3_medium (60-99)'
                    WHEN opp_score_before <= 170
                        THEN '4_low (100-170)'
                    ELSE '5_no_pressure (>170)'
                END AS pressure_bucket
            FROM visits
            WHERE {where_sql}
              AND double_attempts > 0
        )
        SELECT
            player_id,
            player_name,
            pressure_bucket,
            COUNT(*) AS double_visits,
            SUM(CASE WHEN is_checkout THEN 1 ELSE 0 END) AS checkouts,
            ROUND(100.0 * SUM(CASE WHEN is_checkout THEN 1 ELSE 0 END) / COUNT(*), 2)
                AS functional_double_pct,
            ROUND(100.0 * SUM(CASE WHEN is_checkout THEN 1 ELSE 0 END) / NULLIF(SUM(double_attempts), 0), 2)
                AS classic_double_pct
        FROM categorized
        GROUP BY player_id, player_name, pressure_bucket
        HAVING COUNT(*) >= ?
        ORDER BY player_name, pressure_bucket
        """,
        [min_visits_per_bucket],
    )


def pressure_checkout_summary(
    con: duckdb.DuckDBPyConnection,
    min_pressure_visits: int = 15,
    tournament_scope: str = "all",
    max_opp_rank: int | None = None,
    min_matches: int = 1,
    pressure_mode: str = "opp_lt_60",
    televised_only: bool = False,
) -> pl.DataFrame:
    """Vergleicht Checkout-Quote unter Druck vs. ohne Druck (>170) inkl. Pressure-Swing-Ranking.

    `pressure_mode`:
    - 'opp_lt_60': Gegner < 60 Punkte
    - 'opp_lt_100': Gegner < 100 Punkte
    - 'opp_1dart': Gegner auf 1-Dart-Finish (<= 40 gerade oder 50)
    - 'deciding_leg': Deciding Leg
    """
    effective_scope = "tv" if televised_only and tournament_scope == "all" else tournament_scope
    where_sql = visit_scope_where(effective_scope, max_opp_rank)

    pressure_expr_map = {
        "opp_lt_60": "opp_score_before < 60",
        "opp_lt_100": "opp_score_before < 100",
        "opp_1dart": "(opp_score_before = 50 OR (opp_score_before <= 40 AND opp_score_before % 2 = 0))",
        "deciding_leg": "is_deciding_leg = TRUE",
    }
    p_cond = pressure_expr_map.get(pressure_mode, "opp_score_before < 60")

    return query_pl(
        con,
        f"""
        SELECT
            player_id,
            player_name,
            MIN(player_rank) AS world_rank,
            COUNT(DISTINCT match_id) AS matches_played,
            SUM(CASE WHEN {p_cond} THEN 1 ELSE 0 END) AS visits_under_pressure,
            ROUND(
                100.0 * SUM(CASE WHEN {p_cond} AND is_checkout THEN 1 ELSE 0 END)
                / NULLIF(SUM(CASE WHEN {p_cond} THEN 1 ELSE 0 END), 0),
                2
            ) AS func_dbl_pressure_pct,
            SUM(CASE WHEN opp_score_before < 60 THEN 1 ELSE 0 END) AS visits_opp_lt60,
            ROUND(
                100.0 * SUM(CASE WHEN opp_score_before < 60 AND is_checkout THEN 1 ELSE 0 END)
                / NULLIF(SUM(CASE WHEN opp_score_before < 60 THEN 1 ELSE 0 END), 0),
                2
            ) AS func_dbl_opp_lt60_pct,
            SUM(CASE WHEN opp_score_before < 100 THEN 1 ELSE 0 END) AS visits_opp_lt100,
            ROUND(
                100.0 * SUM(CASE WHEN opp_score_before < 100 AND is_checkout THEN 1 ELSE 0 END)
                / NULLIF(SUM(CASE WHEN opp_score_before < 100 THEN 1 ELSE 0 END), 0),
                2
            ) AS func_dbl_opp_lt100_pct,
            SUM(CASE WHEN opp_score_before > 170 THEN 1 ELSE 0 END) AS visits_no_pressure,
            ROUND(
                100.0 * SUM(CASE WHEN opp_score_before > 170 AND is_checkout THEN 1 ELSE 0 END)
                / NULLIF(SUM(CASE WHEN opp_score_before > 170 THEN 1 ELSE 0 END), 0),
                2
            ) AS func_dbl_no_pressure_pct,
            ROUND(
                (100.0 * SUM(CASE WHEN {p_cond} AND is_checkout THEN 1 ELSE 0 END)
                 / NULLIF(SUM(CASE WHEN {p_cond} THEN 1 ELSE 0 END), 0))
                -
                (100.0 * SUM(CASE WHEN opp_score_before > 170 AND is_checkout THEN 1 ELSE 0 END)
                 / NULLIF(SUM(CASE WHEN opp_score_before > 170 THEN 1 ELSE 0 END), 0)),
                2
            ) AS pressure_swing_pp,
            ROUND(
                (100.0 * SUM(CASE WHEN opp_score_before < 60 AND is_checkout THEN 1 ELSE 0 END)
                 / NULLIF(SUM(CASE WHEN opp_score_before < 60 THEN 1 ELSE 0 END), 0))
                -
                (100.0 * SUM(CASE WHEN opp_score_before > 170 AND is_checkout THEN 1 ELSE 0 END)
                 / NULLIF(SUM(CASE WHEN opp_score_before > 170 THEN 1 ELSE 0 END), 0)),
                2
            ) AS pressure_delta_lt60_pp
        FROM visits
        WHERE {where_sql}
          AND double_attempts > 0
        GROUP BY player_id, player_name
        HAVING COUNT(DISTINCT match_id) >= ?
           AND SUM(CASE WHEN {p_cond} THEN 1 ELSE 0 END) >= ?
           AND SUM(CASE WHEN opp_score_before > 170 THEN 1 ELSE 0 END) >= 1
        ORDER BY pressure_swing_pp DESC
        """,
        [min_matches, min_pressure_visits],
    )
