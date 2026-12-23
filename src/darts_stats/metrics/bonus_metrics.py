"""Bonus-Advanced-Stats fuer Stufe 2 (Bounce-Back / Tilt-Index) und echte PDC Open Data."""

from __future__ import annotations

import duckdb
import polars as pl

from darts_stats.db import query_pl
from darts_stats.metrics._filters import visit_scope_where

PDC_MAJOR_SERIES = (
    "world-championship",
    "world-matchplay",
    "world-grand-prix",
    "grand-slam",
    "uk-open",
    "european-championship",
    "players-championship-finals",
    "masters",
    "premier-league",
    "world-series-finals",
)


def bounce_back_tilt_index(
    con: duckdb.DuckDBPyConnection,
    low_threshold: int = 45,
    min_low_events: int = 10,
    tournament_scope: str = "all",
    max_opp_rank: int | None = None,
    min_matches: int = 1,
    televised_only: bool = False,
) -> pl.DataFrame:
    """Stufe 2: Misst den Scoring-Average in der naechsten eigenen Aufnahme nach einer schwachen Aufnahme (<45)."""
    effective_scope = "tv" if televised_only and tournament_scope == "all" else tournament_scope
    where_sql = visit_scope_where(effective_scope, max_opp_rank)
    return query_pl(
        con,
        f"""
        WITH with_prev AS (
            SELECT
                match_id,
                player_id,
                player_name,
                player_rank,
                score_before,
                points,
                LAG(points) OVER (PARTITION BY leg_id, player_id ORDER BY visit_number) AS prev_own_points,
                LAG(score_before) OVER (PARTITION BY leg_id, player_id ORDER BY visit_number) AS prev_own_score_before
            FROM visits
            WHERE {where_sql}
        )
        SELECT
            player_id,
            player_name,
            MIN(player_rank) AS world_rank,
            COUNT(DISTINCT match_id) AS matches_played,
            SUM(CASE WHEN prev_own_score_before > 170 AND prev_own_points < ? THEN 1 ELSE 0 END)
                AS low_visit_events,
            ROUND(
                AVG(CASE WHEN prev_own_score_before > 170 AND prev_own_points < ? THEN points END),
                2
            ) AS avg_after_low_visit,
            ROUND(
                AVG(CASE WHEN prev_own_score_before > 170 AND prev_own_points >= ? THEN points END),
                2
            ) AS avg_after_normal_visit,
            ROUND(
                AVG(CASE WHEN prev_own_score_before > 170 AND prev_own_points < ? THEN points END)
                - AVG(CASE WHEN prev_own_score_before > 170 AND prev_own_points >= ? THEN points END),
                2
            ) AS bounce_back_delta_pts
        FROM with_prev
        WHERE score_before > 170
          AND prev_own_points IS NOT NULL
        GROUP BY player_id, player_name
        HAVING COUNT(DISTINCT match_id) >= ?
           AND SUM(CASE WHEN prev_own_score_before > 170 AND prev_own_points < ? THEN 1 ELSE 0 END) >= ?
        ORDER BY bounce_back_delta_pts DESC
        """,
        [
            low_threshold,
            low_threshold,
            low_threshold,
            low_threshold,
            low_threshold,
            min_matches,
            low_threshold,
            min_low_events,
        ],
    )


def pdc_power_scoring_and_control(
    con: duckdb.DuckDBPyConnection,
    season: int | None = 2026,
    tournament_scope: str = "all",
    max_world_rank: int | None = None,
    min_matches: int = 10,
    min_est_avg: float = 85.0,
) -> pl.DataFrame:
    """Echte PDC Open Data: Power-Scoring, 15-Darter, Hold/Break & Clutch – filterbar nach Jahr, Majors & Rangliste."""
    season_filter = "AND season = ?" if season is not None else ""
    params: list = []
    if season is not None:
        params.append(season)

    scope = tournament_scope.lower()
    if scope == "majors":
        majors_sql = ", ".join(f"'{s}'" for s in PDC_MAJOR_SERIES)
        source_cte = f"""
            SELECT
                participant_id,
                name,
                season,
                SUM(matches) AS matches,
                SUM(wins) AS wins,
                SUM(holds) AS holds,
                SUM(legs_on_throw) AS legs_on_throw,
                SUM(breaks) AS breaks,
                SUM(legs_against_throw) AS legs_against_throw,
                SUM(legs_won_tracked) AS legs_won_tracked,
                SUM(darts_per_leg_won * legs_won_tracked) / NULLIF(SUM(legs_won_tracked), 0) AS darts_per_leg_won,
                SUM(legs_15) AS legs_15,
                SUM(visits) AS visits,
                SUM(b100_139) AS b100_139,
                SUM(b140_179) AS b140_179,
                SUM(b180) AS b180,
                SUM(dbl_attempts) AS dbl_attempts,
                SUM(dbl_hits) AS dbl_hits,
                SUM(clutch_attempts) AS clutch_attempts,
                SUM(clutch_hits) AS clutch_hits
            FROM open_player_splits
            WHERE split = 'series'
              AND split_value IN ({majors_sql})
              {season_filter}
            GROUP BY participant_id, name, season
        """
    elif scope in ("tv", "floor"):
        source_cte = f"""
            SELECT
                participant_id,
                name,
                season,
                matches,
                wins,
                holds,
                legs_on_throw,
                breaks,
                legs_against_throw,
                legs_won_tracked,
                darts_per_leg_won,
                legs_15,
                visits,
                b100_139,
                b140_179,
                b180,
                dbl_attempts,
                dbl_hits,
                clutch_attempts,
                clutch_hits
            FROM open_player_splits
            WHERE split = 'stage'
              AND split_value = '{scope}'
              {season_filter}
        """
    else:
        source_cte = f"""
            SELECT
                participant_id,
                name,
                season,
                matches,
                wins,
                holds,
                legs_on_throw,
                breaks,
                legs_against_throw,
                legs_won_tracked,
                darts_per_leg_won,
                legs_15,
                visits,
                b100_139,
                b140_179,
                b180,
                dbl_attempts,
                dbl_hits,
                clutch_attempts,
                clutch_hits
            FROM open_player_seasons
            WHERE scope = 'all'
              {season_filter}
        """

    rank_cond = f"AND o.world_rank <= {int(max_world_rank)}" if max_world_rank is not None else ""
    params.extend([min_matches, min_est_avg])

    return query_pl(
        con,
        f"""
        WITH latest_oom AS (
            SELECT
                participant_id,
                CAST(position AS INTEGER) AS world_rank
            FROM open_order_of_merit
            WHERE month_end = (SELECT MAX(month_end) FROM open_order_of_merit)
        ),
        raw_src AS (
            {source_cte}
        ),
        base AS (
            SELECT
                r.name,
                r.season,
                o.world_rank,
                r.matches,
                r.wins,
                ROUND(100.0 * r.wins / NULLIF(r.matches, 0), 1) AS win_pct,
                ROUND(501.0 / NULLIF(r.darts_per_leg_won, 0) * 3.0, 2) AS est_winning_avg,
                ROUND(r.darts_per_leg_won, 2) AS darts_per_leg_won,
                ROUND(100.0 * r.holds / NULLIF(r.legs_on_throw, 0), 1) AS hold_pct,
                ROUND(100.0 * r.breaks / NULLIF(r.legs_against_throw, 0), 1) AS break_pct,
                ROUND(
                    100.0 * r.holds / NULLIF(r.legs_on_throw, 0)
                    + 100.0 * r.breaks / NULLIF(r.legs_against_throw, 0),
                    1
                ) AS hold_plus_break,
                ROUND(100.0 * r.legs_15 / NULLIF(r.legs_won_tracked, 0), 1) AS legs_15_pct,
                ROUND(100.0 * r.b180 / NULLIF(r.visits, 0), 2) AS rate_180_pct,
                ROUND(100.0 * (r.b140_179 + r.b180) / NULLIF(r.visits, 0), 2) AS rate_140_plus_pct,
                ROUND(100.0 * (r.b100_139 + r.b140_179 + r.b180) / NULLIF(r.visits, 0), 2) AS rate_100_plus_pct,
                ROUND(100.0 * r.dbl_hits / NULLIF(r.dbl_attempts, 0), 2) AS dbl_pct,
                ROUND(100.0 * r.clutch_hits / NULLIF(r.clutch_attempts, 0), 2) AS clutch_pct,
                ROUND(
                    (100.0 * r.clutch_hits / NULLIF(r.clutch_attempts, 0))
                    - (100.0 * r.dbl_hits / NULLIF(r.dbl_attempts, 0)),
                    2
                ) AS clutch_delta_pp,
                r.dbl_attempts,
                r.clutch_attempts
            FROM raw_src r
            LEFT JOIN latest_oom o ON r.participant_id = o.participant_id
            WHERE r.darts_per_leg_won IS NOT NULL
              AND r.visits > 0
              {rank_cond}
        )
        SELECT *
        FROM base
        WHERE matches >= ?
          AND est_winning_avg >= ?
        ORDER BY est_winning_avg DESC
        """,
        params,
    )
