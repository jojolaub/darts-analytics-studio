"""Stufe 1 (Match-Level): Gegner Average- & Checkout-Over-/Underperformance gegen Spieler A."""

from __future__ import annotations

import duckdb
import polars as pl

from darts_stats.db import query_pl
from darts_stats.metrics._filters import tournament_where_clause


def opponent_over_underperformance(
    con: duckdb.DuckDBPyConnection,
    min_matches: int = 5,
    tournament_scope: str = "all",
    max_opp_rank: int | None = None,
    televised_only: bool = False,
) -> pl.DataFrame:
    """Berechnet fuer Spieler A, wie Gegner (Average & Checkout-Quote) vs. ihrer Baseline performen.

    - `tournament_scope`: 'all', 'majors', 'tv', 'floor' (schraenkt Spiele gegen A ein;
      Baseline der Gegner bleibt auf dem gesamten Jahres-Datensatz ohne Matches gegen A).
    - `max_opp_rank`: z. B. 16, 20, 32 -> nur Spiele gegen Gegner mit Weltranglistenplatz <= X.
    - Quotient < 1.00 => Gegner spielen schwaecher als ihr eigener Schnitt gegen Spieler A.
    """
    effective_scope = "tv" if televised_only and tournament_scope == "all" else tournament_scope
    scope_cond = tournament_where_clause(effective_scope)
    opp_rank_cond = f"opp_rank <= {int(max_opp_rank)}" if max_opp_rank is not None else "1 = 1"

    return query_pl(
        con,
        f"""
        WITH all_player_matches AS (
            SELECT
                match_id,
                is_televised,
                is_major,
                player1_id AS player_id,
                player1_name AS player_name,
                player1_rank AS player_rank,
                player2_id AS opp_id,
                player2_name AS opp_name,
                player2_rank AS opp_rank,
                player1_avg AS player_avg,
                player2_avg AS opp_avg,
                player2_dbl_hits AS opp_dbl_hits,
                player2_dbl_attempts AS opp_dbl_attempts,
                (player1_legs + player2_legs) AS total_legs
            FROM matches
            UNION ALL
            SELECT
                match_id,
                is_televised,
                is_major,
                player2_id AS player_id,
                player2_name AS player_name,
                player2_rank AS player_rank,
                player1_id AS opp_id,
                player1_name AS opp_name,
                player1_rank AS opp_rank,
                player2_avg AS player_avg,
                player1_avg AS opp_avg,
                player1_dbl_hits AS opp_dbl_hits,
                player1_dbl_attempts AS opp_dbl_attempts,
                (player1_legs + player2_legs) AS total_legs
            FROM matches
        ),
        -- Jahres-Baseline jedes Gegners ueber alle seine Matches
        opp_totals AS (
            SELECT
                opp_id,
                SUM(opp_avg * total_legs) AS total_weighted_avg,
                SUM(total_legs) AS total_legs_all,
                SUM(opp_dbl_hits) AS total_dbl_hits,
                SUM(opp_dbl_attempts) AS total_dbl_attempts
            FROM all_player_matches
            GROUP BY opp_id
        ),
        -- Paar-Summen fuer Leave-one-opponent-out (kein Selbst-Leakage)
        pair_totals AS (
            SELECT
                player_id,
                opp_id,
                SUM(opp_avg * total_legs) AS pair_weighted_avg,
                SUM(total_legs) AS pair_legs,
                SUM(opp_dbl_hits) AS pair_dbl_hits,
                SUM(opp_dbl_attempts) AS pair_dbl_attempts
            FROM all_player_matches
            GROUP BY player_id, opp_id
        ),
        filtered_matches AS (
            SELECT
                pm.player_id,
                pm.player_name,
                MIN(pm.player_rank) AS player_rank,
                pm.opp_id,
                pm.opp_avg,
                pm.opp_dbl_hits,
                pm.opp_dbl_attempts,
                pm.total_legs,
                (ot.total_weighted_avg - pt.pair_weighted_avg)
                    / NULLIF(ot.total_legs_all - pt.pair_legs, 0) AS opp_baseline_avg,
                100.0 * (ot.total_dbl_hits - pt.pair_dbl_hits)
                    / NULLIF(ot.total_dbl_attempts - pt.pair_dbl_attempts, 0) AS opp_baseline_dbl_pct
            FROM all_player_matches pm
            JOIN opp_totals ot ON pm.opp_id = ot.opp_id
            JOIN pair_totals pt ON pm.player_id = pt.player_id AND pm.opp_id = pt.opp_id
            WHERE {scope_cond}
              AND {opp_rank_cond}
            GROUP BY
                pm.match_id, pm.player_id, pm.player_name, pm.opp_id, pm.opp_avg,
                pm.opp_dbl_hits, pm.opp_dbl_attempts, pm.total_legs,
                ot.total_weighted_avg, ot.total_legs_all, ot.total_dbl_hits, ot.total_dbl_attempts,
                pt.pair_weighted_avg, pt.pair_legs, pt.pair_dbl_hits, pt.pair_dbl_attempts
        )
        SELECT
            player_id,
            player_name,
            MIN(player_rank) AS world_rank,
            COUNT(*) AS matches_played,
            SUM(total_legs) AS legs_played,
            -- Gegner Average vs. Baseline
            ROUND(SUM(opp_avg * total_legs) / SUM(total_legs), 2) AS opp_avg_vs_player,
            ROUND(SUM(opp_baseline_avg * total_legs) / SUM(total_legs), 2) AS opp_baseline_avg,
            ROUND(
                (SUM(opp_avg * total_legs) / SUM(total_legs))
                / NULLIF(SUM(opp_baseline_avg * total_legs) / SUM(total_legs), 0),
                4
            ) AS over_under_quotient,
            ROUND(
                (SUM(opp_avg * total_legs) / SUM(total_legs))
                - (SUM(opp_baseline_avg * total_legs) / SUM(total_legs)),
                2
            ) AS avg_delta_pts,
            -- Gegner Checkout-Quote vs. Baseline
            ROUND(100.0 * SUM(opp_dbl_hits) / NULLIF(SUM(opp_dbl_attempts), 0), 2)
                AS opp_dbl_pct_vs_player,
            ROUND(
                SUM(opp_baseline_dbl_pct * opp_dbl_attempts) / NULLIF(SUM(opp_dbl_attempts), 0),
                2
            ) AS opp_baseline_dbl_pct,
            ROUND(
                (100.0 * SUM(opp_dbl_hits) / NULLIF(SUM(opp_dbl_attempts), 0))
                / NULLIF(SUM(opp_baseline_dbl_pct * opp_dbl_attempts) / NULLIF(SUM(opp_dbl_attempts), 0), 0),
                4
            ) AS opp_dbl_quotient,
            ROUND(
                (100.0 * SUM(opp_dbl_hits) / NULLIF(SUM(opp_dbl_attempts), 0))
                - (SUM(opp_baseline_dbl_pct * opp_dbl_attempts) / NULLIF(SUM(opp_dbl_attempts), 0)),
                2
            ) AS opp_dbl_delta_pp
        FROM filtered_matches
        WHERE opp_baseline_avg IS NOT NULL
        GROUP BY player_id, player_name
        HAVING COUNT(*) >= ?
        ORDER BY over_under_quotient ASC
        """,
        [min_matches],
    )
