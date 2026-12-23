"""Unit-Tests fuer alle Stufe-1- und Stufe-2-Metriken inkl. Major-, Ranglisten- & Reaktions-Filter."""

from __future__ import annotations

import duckdb
import pytest

from darts_stats.metrics.bonus_metrics import bounce_back_tilt_index
from darts_stats.metrics.functional_double import functional_double_rate
from darts_stats.metrics.match_rating import player_match_rating_v1
from darts_stats.metrics.opponent_effect import opponent_over_underperformance
from darts_stats.metrics.opponent_reaction import (
    functional_double_after_opponent_error,
    punish_weak_opponent_visit,
    response_to_strong_opponent_visit,
)
from darts_stats.metrics.pressure_checkout import (
    pressure_checkout_buckets,
    pressure_checkout_summary,
)
from darts_stats.metrics.punish_missed_double import punish_after_opponent_missed_double


@pytest.fixture
def mem_con() -> duckdb.DuckDBPyConnection:
    """In-Memory DuckDB mit handgebauten, exakt nachrechenbaren Test-Matches & Visits."""
    con = duckdb.connect(":memory:")

    con.execute(
        """
        CREATE TABLE open_checkout_by_score (
            score_left INTEGER,
            checkout_pct DOUBLE,
            finishable BOOLEAN
        );
        INSERT INTO open_checkout_by_score VALUES
            (32, 60.0, TRUE),
            (40, 60.0, TRUE),
            (121, 15.0, TRUE),
            (170, 2.0, TRUE),
            (169, 0.0, FALSE);
        """
    )

    # Stufe 1: Matches mit Major-Flag, Weltrangliste & Doppel-Statistik
    con.execute(
        """
        CREATE TABLE matches (
            match_id VARCHAR,
            is_televised BOOLEAN,
            is_major BOOLEAN,
            player1_id VARCHAR,
            player1_name VARCHAR,
            player1_rank INTEGER,
            player2_id VARCHAR,
            player2_name VARCHAR,
            player2_rank INTEGER,
            player1_legs INTEGER,
            player2_legs INTEGER,
            player1_avg DOUBLE,
            player2_avg DOUBLE,
            player1_dbl_hits INTEGER,
            player1_dbl_attempts INTEGER,
            player2_dbl_hits INTEGER,
            player2_dbl_attempts INTEGER
        );
        INSERT INTO matches VALUES
            -- Major: A (#1) vs B (#5) -> B wirft 90.0 Avg & 20% Doppel (2/10)
            ('M1', TRUE, TRUE,  'A', 'Spieler A', 1, 'B', 'Spieler B', 5,  6, 4, 102.0, 90.0, 6, 12, 2, 10),
            -- Floor: A (#1) vs C (#25) -> C wirft 90.0 Avg & 25% Doppel (2/8)
            ('M2', FALSE, FALSE, 'A', 'Spieler A', 1, 'C', 'Spieler C', 25, 6, 4, 101.0, 90.0, 6, 12, 2, 8),
            -- Major: B (#5) vs C (#25) -> Beide werfen 100.0 Avg & 50% Doppel (5/10)
            ('M3', TRUE, TRUE,  'B', 'Spieler B', 5, 'C', 'Spieler C', 25, 5, 5, 100.0, 100.0, 5, 10, 5, 10);
        """
    )

    # Stufe 2: Visits inkl. Major-Flag, Rank & vorherige Gegner-Aufnahme
    con.execute(
        """
        CREATE TABLE visits (
            visit_id VARCHAR,
            match_id VARCHAR,
            leg_id VARCHAR,
            leg_number INTEGER,
            visit_number INTEGER,
            is_televised BOOLEAN,
            is_major BOOLEAN,
            player_id VARCHAR,
            player_name VARCHAR,
            player_rank INTEGER,
            opponent_id VARCHAR,
            opponent_name VARCHAR,
            opponent_rank INTEGER,
            score_before INTEGER,
            points INTEGER,
            score_after INTEGER,
            opp_score_before INTEGER,
            darts_used INTEGER,
            double_attempts INTEGER,
            is_checkout BOOLEAN,
            is_bust BOOLEAN,
            is_deciding_leg BOOLEAN,
            opp_missed_double_prev_visit BOOLEAN,
            opp_double_attempts_prev_visit INTEGER,
            opp_points_prev_visit INTEGER,
            opp_score_before_prev_visit INTEGER
        );
        INSERT INTO visits VALUES
            ('V1', 'M1', 'L1', 1, 10, TRUE, TRUE, 'A', 'Spieler A', 1, 'B', 'Spieler B', 5, 32, 32, 0, 32, 3, 3, TRUE, FALSE, FALSE, TRUE, 2, 20, 52),
            ('V2', 'M1', 'L2', 2, 10, TRUE, TRUE, 'A', 'Spieler A', 1, 'B', 'Spieler B', 5, 121, 121, 0, 40, 3, 1, TRUE, FALSE, FALSE, TRUE, 1, 0, 40),
            ('V3', 'M1', 'L3', 3, 10, TRUE, TRUE, 'A', 'Spieler A', 1, 'B', 'Spieler B', 5, 40, 20, 20, 220, 3, 3, FALSE, FALSE, FALSE, FALSE, 0, 100, 320),
            ('V4', 'M1', 'L4', 4, 10, TRUE, TRUE, 'A', 'Spieler A', 1, 'B', 'Spieler B', 5, 40, 40, 0, 200, 1, 1, TRUE, FALSE, FALSE, FALSE, 0, 60, 260),
            -- Scoring-Aufnahmen fuer Rating, Tilt & Gegner-Reaktionen
            ('V5', 'M1', 'L5', 5, 1,  TRUE, TRUE, 'A', 'Spieler A', 1, 'B', 'Spieler B', 5, 501, 41, 460, 501, 3, 0, FALSE, FALSE, FALSE, FALSE, 0, 180, 501),
            ('V6', 'M1', 'L5', 5, 3,  TRUE, TRUE, 'A', 'Spieler A', 1, 'B', 'Spieler B', 5, 460, 140, 320, 321, 3, 0, FALSE, FALSE, FALSE, FALSE, 0, 30, 321),
            ('V7', 'M1', 'L5', 5, 5,  TRUE, TRUE, 'A', 'Spieler A', 1, 'B', 'Spieler B', 5, 320, 100, 220, 291, 3, 0, FALSE, FALSE, FALSE, FALSE, 0, 100, 291);
        """
    )

    yield con
    con.close()


def test_opponent_over_underperformance_and_filters(mem_con: duckdb.DuckDBPyConnection) -> None:
    df_all = opponent_over_underperformance(mem_con, min_matches=1)
    row_a = df_all.filter(df_all["player_id"] == "A").to_dicts()[0]
    assert row_a["opp_avg_vs_player"] == pytest.approx(90.0)
    assert row_a["opp_baseline_avg"] == pytest.approx(100.0)
    assert row_a["over_under_quotient"] == pytest.approx(0.9)
    assert row_a["avg_delta_pts"] == pytest.approx(-10.0)

    # Major + Top-16-Gegner-Filter: nur Match M1 gegen B (#5) bleibt fuer A uebrig
    df_maj_top16 = opponent_over_underperformance(
        mem_con, min_matches=1, tournament_scope="majors", max_opp_rank=16
    )
    row_a_m = df_maj_top16.filter(df_maj_top16["player_id"] == "A").to_dicts()[0]
    assert row_a_m["matches_played"] == 1
    # B traf 20% gegen A vs 50% Baseline -> Delta = -30.0 pp, Quotient = 0.4
    assert row_a_m["opp_dbl_pct_vs_player"] == pytest.approx(20.0)
    assert row_a_m["opp_baseline_dbl_pct"] == pytest.approx(50.0)
    assert row_a_m["opp_dbl_delta_pp"] == pytest.approx(-30.0)
    assert row_a_m["opp_dbl_quotient"] == pytest.approx(0.4)


def test_functional_double_rate(mem_con: duckdb.DuckDBPyConnection) -> None:
    df = functional_double_rate(mem_con, min_double_visits=1)
    row_a = df.filter(df["player_id"] == "A").to_dicts()[0]
    assert row_a["double_visits"] == 4
    assert row_a["checkouts"] == 3
    assert row_a["functional_double_pct"] == pytest.approx(75.0)
    assert row_a["classic_double_pct"] == pytest.approx(37.5)


def test_pressure_checkout_and_swing(mem_con: duckdb.DuckDBPyConnection) -> None:
    summary = pressure_checkout_summary(mem_con, min_pressure_visits=1, pressure_mode="opp_lt_60")
    row_a = summary.filter(summary["player_id"] == "A").to_dicts()[0]
    assert row_a["func_dbl_pressure_pct"] == pytest.approx(100.0)
    assert row_a["func_dbl_no_pressure_pct"] == pytest.approx(50.0)
    assert row_a["pressure_swing_pp"] == pytest.approx(50.0)

    buckets = pressure_checkout_buckets(mem_con, min_visits_per_bucket=1)
    assert len(buckets) == 2


def test_punish_after_opponent_missed_double(mem_con: duckdb.DuckDBPyConnection) -> None:
    df = punish_after_opponent_missed_double(mem_con, min_punish_double_visits=1)
    row_a = df.filter(df["player_id"] == "A").to_dicts()[0]
    assert row_a["punish_finish_chances"] == 2
    assert row_a["punish_checkouts"] == 2
    assert row_a["punish_xco_delta_pp"] == pytest.approx(62.5)
    assert row_a["punish_score"] == 100.0


def test_match_rating_tilt_and_opponent_reactions(mem_con: duckdb.DuckDBPyConnection) -> None:
    df_mr = player_match_rating_v1(mem_con, min_visits=1)
    row_a = df_mr.filter(df_mr["player_id"] == "A").to_dicts()[0]
    assert 0.0 <= row_a["match_rating_v1"] <= 100.0

    df_tilt = bounce_back_tilt_index(mem_con, low_threshold=45, min_low_events=1)
    row_t = df_tilt.filter(df_tilt["player_id"] == "A").to_dicts()[0]
    assert row_t["bounce_back_delta_pts"] == pytest.approx(40.0)

    # Nach Gegner 180 (V5) wirft A 41 vs normal (V6=140, V7=100 -> Schnitt 120) -> Delta = -79.0
    df_strong = response_to_strong_opponent_visit(mem_con, min_opp_points=180, min_events=1)
    row_s = df_strong.filter(df_strong["player_id"] == "A").to_dicts()[0]
    assert row_s["avg_after_strong_opp"] == pytest.approx(41.0)
    assert row_s["avg_after_normal_opp"] == pytest.approx(120.0)
    assert row_s["response_delta_pts"] == pytest.approx(-79.0)

    # Nach Gegner <45 (V6: opp warf 30) wirft A 140 vs normal (V5=41, V7=100 -> Schnitt 70.5) -> Delta = +69.5
    df_weak = punish_weak_opponent_visit(mem_con, max_opp_points=45, min_events=1)
    row_w = df_weak.filter(df_weak["player_id"] == "A").to_dicts()[0]
    assert row_w["avg_after_weak_opp"] == pytest.approx(140.0)
    assert row_w["avg_after_normal_opp"] == pytest.approx(70.5)
    assert row_w["punish_weak_delta_pts"] == pytest.approx(69.5)

    # Functional Doppelquote nach Gegnerfehler (V1 & V2: Doppel-Miss -> 2/2 = 100%, V3 & V4: kein Fehler -> 1/2 = 50%)
    df_err_dbl = functional_double_after_opponent_error(mem_con, max_opp_points=45, min_error_double_visits=1)
    row_e = df_err_dbl.filter(df_err_dbl["player_id"] == "A").to_dicts()[0]
    assert row_e["func_dbl_after_opp_error_pct"] == pytest.approx(100.0)
    assert row_e["func_dbl_normal_pct"] == pytest.approx(50.0)
    assert row_e["error_vs_normal_dbl_pp"] == pytest.approx(50.0)
