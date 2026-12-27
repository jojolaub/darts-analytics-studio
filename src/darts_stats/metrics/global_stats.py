"""Tourweite Gesamtstatistiken ueber alle Spieler (Doppelfelder, Checkouts, Turnierserien & Leg-Laengen)."""

from __future__ import annotations

import duckdb
import polars as pl

from darts_stats.db import query_pl

# Lesbare Turniernamen fuer open_player_splits (split = 'series')
SERIES_LABELS: dict[str, str] = {
    "all": "Alle Turniere (Gesamt)",
    "tv": "Alle TV-Buehnen (Stage: TV)",
    "floor": "Alle Floor-Turniere (Stage: Floor)",
    "sets": "Satzmodus-Turniere (WM & WGP)",
    "legs": "Legmodus-Turniere",
    "world-championship": "World Championship (WM)",
    "premier-league": "Premier League",
    "world-matchplay": "World Matchplay",
    "grand-slam": "Grand Slam of Darts",
    "uk-open": "UK Open",
    "world-grand-prix": "World Grand Prix",
    "european-championship": "European Championship",
    "players-championship-finals": "Players Championship Finals",
    "masters": "The Masters",
    "world-series": "World Series",
    "world-series-finals": "World Series Finals",
    "european-tour": "European Tour",
    "players-championship": "Players Championship (ProTour)",
}


def global_doubles_leaderboard(
    con: duckdb.DuckDBPyConnection,
    season: int | None = None,
    max_world_rank: int | None = None,
    min_attempts: int = 50,
) -> pl.DataFrame:
    """Aggregiert echte PDC-Trefferquoten pro Doppelfeld (D20, D16, D8, DB, ...) ueber alle Spieler.

    Hinweis: season=None nutzt die echte PDC-Gesamtzeile (season=0), um Doppelzaehlungen zu vermeiden.
    """
    season_val = 0 if season is None else int(season)
    rank_filter = "AND COALESCE(o.position, 9999) <= ?" if max_world_rank is not None else ""
    params: list[object] = [season_val]
    if max_world_rank is not None:
        params.append(int(max_world_rank))
    params.append(int(min_attempts))

    sql = f"""
        WITH latest_oom AS (
            SELECT participant_id, position
            FROM open_order_of_merit
            WHERE month_end = (SELECT MAX(month_end) FROM open_order_of_merit)
        ),
        agg AS (
            SELECT
                d.target,
                COUNT(DISTINCT d.participant_id) AS players_count,
                SUM(d.attempts) AS total_attempts,
                SUM(d.hits) AS total_hits,
                ROUND(100.0 * SUM(d.hits) / NULLIF(SUM(d.attempts), 0), 2) AS hit_pct
            FROM open_player_doubles d
            LEFT JOIN latest_oom o ON d.participant_id = o.participant_id
            WHERE d.season = ?
              {rank_filter}
            GROUP BY d.target
            HAVING SUM(d.attempts) >= ?
        ),
        tot AS (
            SELECT SUM(total_attempts) AS grand_attempts FROM agg
        )
        SELECT
            a.target,
            a.players_count,
            CAST(a.total_attempts AS BIGINT) AS total_attempts,
            CAST(a.total_hits AS BIGINT) AS total_hits,
            a.hit_pct,
            ROUND(100.0 * a.total_attempts / NULLIF(t.grand_attempts, 0), 2) AS share_of_attempts_pct
        FROM agg a
        CROSS JOIN tot t
        ORDER BY a.hit_pct DESC, a.total_attempts DESC
    """
    return query_pl(con, sql, params)


def global_checkout_leaderboard(
    con: duckdb.DuckDBPyConnection,
    min_score: int = 2,
    max_score: int = 170,
    only_finishable: bool = True,
    min_visits: int = 100,
) -> pl.DataFrame:
    """Echte PDC-Checkout-Quoten pro Restscore (2–170), filterbar nach z. B. > 100, > 140, > 160."""
    fin_clause = "AND finishable = TRUE AND bogey = FALSE" if only_finishable else ""
    sql = f"""
        SELECT
            CAST(score_left AS INTEGER) AS score_left,
            CAST(visits AS BIGINT) AS visits,
            CAST(checked_out AS BIGINT) AS checked_out,
            ROUND(CAST(checkout_pct AS DOUBLE), 2) AS checkout_pct,
            ROUND(CAST(bust_pct AS DOUBLE), 2) AS bust_pct,
            CAST(fewest_darts AS INTEGER) AS fewest_darts,
            standard_route,
            bogey,
            finishable
        FROM open_checkout_by_score
        WHERE CAST(score_left AS INTEGER) >= ?
          AND CAST(score_left AS INTEGER) <= ?
          AND CAST(visits AS BIGINT) >= ?
          {fin_clause}
        ORDER BY checkout_pct DESC, checked_out DESC
    """
    return query_pl(con, sql, [int(min_score), int(max_score), int(min_visits)])


def filtered_visit_checkout_leaderboard(
    con: duckdb.DuckDBPyConnection,
    min_score: int = 2,
    max_score: int = 170,
    tournament_scope: str = "all",
    tournament_name: str = "Alle",
    year: int | None = None,
    max_opp_rank: int | None = None,
    min_visits: int = 5,
) -> pl.DataFrame:
    """Checkout-Quoten nach Restscore aus Stage-2-Visit-Logs — voll filterbar nach Turnier, Jahr & Gegner-Rang."""
    clauses = [
        "v.score_before >= ?",
        "v.score_before <= ?",
        "v.score_before NOT IN (169, 168, 166, 165, 163, 162, 159)",
    ]
    params: list[object] = [int(min_score), int(max_score)]

    if tournament_scope == "majors":
        clauses.append("m.is_major = TRUE")
    elif tournament_scope == "tv":
        clauses.append("m.is_televised = TRUE")
    elif tournament_scope == "floor":
        clauses.append("m.is_televised = FALSE")

    if tournament_name != "Alle":
        clauses.append("m.tournament = ?")
        params.append(tournament_name)
    if year is not None:
        clauses.append("CAST(EXTRACT(YEAR FROM m.match_date) AS INTEGER) = ?")
        params.append(int(year))
    if max_opp_rank is not None:
        clauses.append("v.opponent_rank <= ?")
        params.append(int(max_opp_rank))

    where_sql = " AND ".join(clauses)
    params.append(int(min_visits))

    sql = f"""
        SELECT
            CAST(v.score_before AS INTEGER) AS score_left,
            COUNT(*) AS visits,
            SUM(CASE WHEN v.is_checkout THEN 1 ELSE 0 END) AS checked_out,
            ROUND(100.0 * SUM(CASE WHEN v.is_checkout THEN 1 ELSE 0 END) / COUNT(*), 2) AS checkout_pct,
            ROUND(100.0 * SUM(CASE WHEN v.is_bust THEN 1 ELSE 0 END) / COUNT(*), 2) AS bust_pct,
            ROUND(
                100.0 * SUM(CASE WHEN v.is_checkout AND v.darts_used = 3 THEN 1 ELSE 0 END)
                / NULLIF(SUM(CASE WHEN v.is_checkout THEN 1 ELSE 0 END), 0),
                1
            ) AS third_dart_share_pct,
            COALESCE(c.standard_route, '—') AS standard_route,
            ROUND(CAST(COALESCE(c.checkout_pct, 0.0) AS DOUBLE), 2) AS pdc_baseline_pct
        FROM visits v
        JOIN matches m ON v.match_id = m.match_id
        LEFT JOIN open_checkout_by_score c ON CAST(c.score_left AS INTEGER) = v.score_before
        WHERE {where_sql}
        GROUP BY v.score_before, c.standard_route, c.checkout_pct
        HAVING COUNT(*) >= ?
        ORDER BY checkout_pct DESC, visits DESC
    """
    return query_pl(con, sql, params)


def global_tour_summary_kpis(
    con: duckdb.DuckDBPyConnection,
    series_key: str = "all",
    season: int | None = None,
) -> dict[str, float | int | str]:
    """Berechnet echte PDC-Tour-Gesamt-KPIs ueber alle Spieler, filterbar nach Turnier-Serie & Jahr."""
    season_val = 0 if season is None else int(season)

    if series_key == "all":
        sql = """
            SELECT
                CAST(SUM(matches) / 2 AS BIGINT) AS matches_est,
                CAST(SUM(legs_tracked) / 2 AS BIGINT) AS legs_total,
                CAST(SUM(visits) AS BIGINT) AS visits_total,
                ROUND(501.0 * 3.0 / NULLIF(SUM(darts_per_leg_won * legs_won_tracked) / NULLIF(SUM(legs_won_tracked), 0), 0), 2) AS est_win_avg,
                ROUND(100.0 * SUM(dbl_hits) / NULLIF(SUM(dbl_attempts), 0), 2) AS dbl_pct,
                ROUND(100.0 * SUM(clutch_hits) / NULLIF(SUM(clutch_attempts), 0), 2) AS clutch_dbl_pct,
                ROUND(100.0 * SUM(b180) / NULLIF(SUM(visits), 0), 2) AS rate_180_pct,
                ROUND(100.0 * (SUM(b140_179) + SUM(b180)) / NULLIF(SUM(visits), 0), 2) AS rate_140_plus_pct,
                ROUND(100.0 * SUM(b100_139) / NULLIF(SUM(visits), 0), 2) AS rate_100_139_pct,
                ROUND(100.0 * SUM(b60_99) / NULLIF(SUM(visits), 0), 2) AS rate_60_99_pct,
                ROUND(100.0 * SUM(b0_59) / NULLIF(SUM(visits), 0), 2) AS rate_0_59_pct,
                ROUND(100.0 * SUM(holds) / NULLIF(SUM(legs_on_throw), 0), 2) AS hold_pct,
                ROUND(100.0 * SUM(breaks) / NULLIF(SUM(legs_against_throw), 0), 2) AS break_pct,
                ROUND(100.0 * SUM(legs_12) / NULLIF(SUM(legs_won_tracked), 0), 2) AS legs_12_pct,
                ROUND(100.0 * SUM(legs_15) / NULLIF(SUM(legs_won_tracked), 0), 2) AS legs_15_pct
            FROM open_player_seasons
            WHERE season = ? AND scope = 'all'
        """
        df = query_pl(con, sql, [season_val])
    else:
        split_type = "stage" if series_key in {"tv", "floor"} else ("format" if series_key in {"sets", "legs"} else "series")
        # open_player_splits hat season=0 (Gesamt) und season=2026
        eff_season = 2026 if season_val == 2026 else 0
        sql = """
            SELECT
                CAST(SUM(matches) / 2 AS BIGINT) AS matches_est,
                CAST(SUM(legs_tracked) / 2 AS BIGINT) AS legs_total,
                CAST(SUM(visits) AS BIGINT) AS visits_total,
                ROUND(501.0 * 3.0 / NULLIF(SUM(darts_per_leg_won * legs_won_tracked) / NULLIF(SUM(legs_won_tracked), 0), 0), 2) AS est_win_avg,
                ROUND(100.0 * SUM(dbl_hits) / NULLIF(SUM(dbl_attempts), 0), 2) AS dbl_pct,
                ROUND(100.0 * SUM(clutch_hits) / NULLIF(SUM(clutch_attempts), 0), 2) AS clutch_dbl_pct,
                ROUND(100.0 * SUM(b180) / NULLIF(SUM(visits), 0), 2) AS rate_180_pct,
                ROUND(100.0 * (SUM(b140_179) + SUM(b180)) / NULLIF(SUM(visits), 0), 2) AS rate_140_plus_pct,
                ROUND(100.0 * SUM(b100_139) / NULLIF(SUM(visits), 0), 2) AS rate_100_139_pct,
                ROUND(100.0 * SUM(b60_99) / NULLIF(SUM(visits), 0), 2) AS rate_60_99_pct,
                ROUND(100.0 * SUM(b0_59) / NULLIF(SUM(visits), 0), 2) AS rate_0_59_pct,
                ROUND(100.0 * SUM(holds) / NULLIF(SUM(legs_on_throw), 0), 2) AS hold_pct,
                ROUND(100.0 * SUM(breaks) / NULLIF(SUM(legs_against_throw), 0), 2) AS break_pct,
                ROUND(100.0 * SUM(legs_12) / NULLIF(SUM(legs_won_tracked), 0), 2) AS legs_12_pct,
                ROUND(100.0 * SUM(legs_15) / NULLIF(SUM(legs_won_tracked), 0), 2) AS legs_15_pct
            FROM open_player_splits
            WHERE season = ? AND split = ? AND split_value = ?
        """
        df = query_pl(con, sql, [eff_season, split_type, series_key])

    if len(df) == 0:
        return {}
    row = df.row(0, named=True)
    return {k: (0 if v is None else v) for k, v in row.items()}


def global_tournament_series_comparison(
    con: duckdb.DuckDBPyConnection,
    season: int | None = None,
) -> pl.DataFrame:
    """Vergleicht echte PDC-Turnierserien (WM, Premier League, Matchplay, ET, Floor...) in Scoring, Doppel & Anwurf."""
    eff_season = 2026 if season == 2026 else 0
    keep_series = [
        "world-championship",
        "premier-league",
        "world-matchplay",
        "grand-slam",
        "uk-open",
        "world-grand-prix",
        "european-championship",
        "players-championship-finals",
        "masters",
        "world-series",
        "european-tour",
        "players-championship",
    ]
    placeholders = ", ".join(["?"] * len(keep_series))
    sql = f"""
        SELECT
            split_value AS series_key,
            CAST(SUM(matches) / 2 AS BIGINT) AS matches_est,
            CAST(SUM(visits) AS BIGINT) AS visits_total,
            ROUND(501.0 * 3.0 / NULLIF(SUM(darts_per_leg_won * legs_won_tracked) / NULLIF(SUM(legs_won_tracked), 0), 0), 2) AS est_win_avg,
            ROUND(100.0 * SUM(dbl_hits) / NULLIF(SUM(dbl_attempts), 0), 2) AS dbl_pct,
            ROUND(100.0 * SUM(b180) / NULLIF(SUM(visits), 0), 2) AS rate_180_pct,
            ROUND(100.0 * (SUM(b140_179) + SUM(b180)) / NULLIF(SUM(visits), 0), 2) AS rate_140_plus_pct,
            ROUND(100.0 * SUM(holds) / NULLIF(SUM(legs_on_throw), 0), 2) AS hold_pct,
            ROUND(100.0 * SUM(legs_12) / NULLIF(SUM(legs_won_tracked), 0), 2) AS legs_12_pct,
            ROUND(100.0 * SUM(legs_15) / NULLIF(SUM(legs_won_tracked), 0), 2) AS legs_15_pct
        FROM open_player_splits
        WHERE season = ?
          AND split = 'series'
          AND split_value IN ({placeholders})
        GROUP BY split_value
        HAVING SUM(visits) > 500
        ORDER BY est_win_avg DESC
    """
    df = query_pl(con, sql, [eff_season, *keep_series])
    if len(df) == 0:
        return df
    return df.with_columns(
        pl.col("series_key")
        .replace_strict(SERIES_LABELS, default=pl.col("series_key"))
        .alias("series_label")
    )


def global_season_trends(con: duckdb.DuckDBPyConnection) -> pl.DataFrame:
    """Entwicklung der PDC Tour Jahr fuer Jahr (2023–2026): Average, 180er, 140+, Doppelquote, Hold %."""
    sql = """
        SELECT
            CAST(season AS INTEGER) AS season,
            CAST(SUM(matches) / 2 AS BIGINT) AS matches_est,
            CAST(SUM(visits) AS BIGINT) AS visits_total,
            ROUND(501.0 * 3.0 / NULLIF(SUM(darts_per_leg_won * legs_won_tracked) / NULLIF(SUM(legs_won_tracked), 0), 0), 2) AS est_win_avg,
            ROUND(100.0 * SUM(dbl_hits) / NULLIF(SUM(dbl_attempts), 0), 2) AS dbl_pct,
            ROUND(100.0 * SUM(b180) / NULLIF(SUM(visits), 0), 2) AS rate_180_pct,
            ROUND(100.0 * (SUM(b140_179) + SUM(b180)) / NULLIF(SUM(visits), 0), 2) AS rate_140_plus_pct,
            ROUND(100.0 * SUM(holds) / NULLIF(SUM(legs_on_throw), 0), 2) AS hold_pct,
            ROUND(100.0 * SUM(legs_12) / NULLIF(SUM(legs_won_tracked), 0), 2) AS legs_12_pct
        FROM open_player_seasons
        WHERE season > 0 AND scope = 'all'
        GROUP BY season
        ORDER BY season ASC
    """
    return query_pl(con, sql)


def global_leg_length_distribution(
    con: duckdb.DuckDBPyConnection,
    season: int | None = None,
    stage: str = "all",
) -> pl.DataFrame:
    """Verteilung gewonnener Legs nach Dart-Anzahl (9 bis 24+ Darts) aus echten PDC-Daten (TV vs. Floor)."""
    clauses = ["1=1"]
    params: list[object] = []
    if season is not None and season > 0:
        clauses.append("season = ?")
        params.append(int(season))
    if stage in {"tv", "floor"}:
        clauses.append("stage = ?")
        params.append(stage)

    where_sql = " AND ".join(clauses)
    sql = f"""
        WITH base AS (
            SELECT
                stage,
                CASE WHEN darts >= 24 THEN 24 ELSE CAST(darts AS INTEGER) END AS darts_bin,
                SUM(legs) AS legs
            FROM open_leg_lengths
            WHERE {where_sql}
            GROUP BY stage, darts_bin
        ),
        tot AS (
            SELECT stage, SUM(legs) AS stage_legs FROM base GROUP BY stage
        )
        SELECT
            b.stage,
            CASE WHEN b.stage = 'tv' THEN 'TV-Buehne' ELSE 'ProTour Floor' END AS stage_label,
            b.darts_bin,
            CASE WHEN b.darts_bin >= 24 THEN '24+' ELSE CAST(b.darts_bin AS VARCHAR) END AS darts_label,
            CAST(b.legs AS BIGINT) AS legs,
            ROUND(100.0 * b.legs / NULLIF(t.stage_legs, 0), 2) AS share_pct
        FROM base b
        JOIN tot t ON b.stage = t.stage
        ORDER BY b.darts_bin ASC, b.stage ASC
    """
    return query_pl(con, sql, params)
