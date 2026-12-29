"""Unit-Tests fuer alle Stufe-1- und Stufe-2-Metriken inkl. Major-, Ranglisten- & Reaktions-Filter."""

from __future__ import annotations

import duckdb
import pytest

from darts_stats.ingestion.wm_2027_scraper import fetch_and_cache_wm_2027
from darts_stats.metrics.big_game_intelligence import (
    big_game_player_scores,
    player_pit_match_extremes,
)
from darts_stats.metrics.bonus_metrics import bounce_back_tilt_index
from darts_stats.metrics.champion_dna import champion_dna_analysis
from darts_stats.metrics.functional_double import functional_double_rate
from darts_stats.metrics.global_stats import (
    filtered_visit_checkout_leaderboard,
    global_checkout_leaderboard,
    global_doubles_leaderboard,
    global_leg_length_distribution,
    global_season_trends,
    global_tour_summary_kpis,
    global_tournament_series_comparison,
)
from darts_stats.metrics.level_scaling import (
    performance_by_opponent_avg,
    performance_by_opponent_rank,
    performance_vs_pit_top_n,
)
from darts_stats.metrics.match_excitement import rank_matches_by_excitement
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
from darts_stats.metrics.transition_effects import (
    checkout_after_opponent_transition,
    opponent_checkout_after_my_transition,
    own_flow_checkout_and_setup_architect,
)
from darts_stats.metrics.wm_live_engine import (
    compute_wm_session_scores,
    evaluate_live_set_match,
    leg_leverage_sets,
    load_wm_live_data,
    match_win_prob_sets,
)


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


def test_champion_dna_analysis_separates_elite_from_floor_monster() -> None:
    con = duckdb.connect(":memory:")
    con.execute(
        """
        CREATE TABLE open_order_of_merit (month_end VARCHAR, position INTEGER, participant_id INTEGER, name VARCHAR, money BIGINT);
        INSERT INTO open_order_of_merit VALUES
            ('2026-12-31', 1, 101, 'Champion Spieler', 2500000),
            ('2026-12-31', 13, 102, 'Floor Monster', 600000);

        CREATE TABLE open_player_seasons (
            participant_id INTEGER, season INTEGER, scope VARCHAR, matches INTEGER, wins INTEGER,
            legs_won INTEGER, legs_lost INTEGER, legs_won_tracked INTEGER, darts_per_leg_won DOUBLE,
            legs_12 INTEGER, legs_15 INTEGER, b0_59 INTEGER, b140_179 INTEGER, b180 INTEGER,
            dbl_attempts INTEGER, dbl_hits INTEGER, deciding_legs INTEGER, deciding_won INTEGER
        );
        INSERT INTO open_player_seasons VALUES
            (101, 2026, 'all', 100, 80, 500, 330, 500, 14.3, 120, 375, 200, 180, 70, 800, 340, 20, 14),
            (102, 2026, 'all', 100, 72, 500, 350, 500, 14.9,  65, 330, 220, 170, 60, 800, 330, 20, 11);

        CREATE TABLE open_player_splits (
            participant_id INTEGER, season INTEGER, split VARCHAR, split_value VARCHAR,
            matches INTEGER, wins INTEGER, holds INTEGER, legs_on_throw INTEGER, breaks INTEGER, legs_against_throw INTEGER
        );
        INSERT INTO open_player_splits VALUES
            (101, 2026, 'stage', 'tv',    50, 40, 185, 250, 105, 250),
            (101, 2026, 'stage', 'floor', 50, 42, 195, 250, 120, 250),
            (102, 2026, 'stage', 'tv',    20,  8,  60, 100,  40, 100),
            (102, 2026, 'stage', 'floor', 80, 64, 300, 400, 196, 400);

        CREATE TABLE open_head_to_head (player_a INTEGER, player_b INTEGER, matches INTEGER, wins_a INTEGER, wins_b INTEGER);
        INSERT INTO open_head_to_head VALUES
            (101, 101, 40, 28, 12),
            (102, 101, 30,  9, 21);

        CREATE TABLE open_predictions_backtest (date VARCHAR, p1_id INTEGER, p2_id INTEGER, p1_win_prob DOUBLE, p1_won INTEGER);
        INSERT INTO open_predictions_backtest VALUES
            ('2026-05-01', 101, 999, 0.50, 1),
            ('2026-05-02', 101, 999, 0.45, 1),
            ('2026-05-03', 102, 999, 0.50, 0),
            ('2026-05-04', 102, 999, 0.48, 0);
        """
    )
    df = champion_dna_analysis(con, seasons=[2026], min_matches=10, min_est_avg=80.0)
    con.close()
    assert len(df) == 2
    champ = df.filter(df["name"] == "Champion Spieler").to_dicts()[0]
    floor_m = df.filter(df["name"] == "Floor Monster").to_dicts()[0]
    assert champ["champion_dna_score"] > floor_m["champion_dna_score"] + 30.0
    assert champ["player_archetype"] == "Elite-Champion"
    assert floor_m["player_archetype"] == "Floor-Dominator (TV-Drop)"


def test_level_scaling_and_finish_transitions() -> None:
    con = duckdb.connect(":memory:")
    con.execute(
        """
        CREATE TABLE matches (
            match_id VARCHAR, is_televised BOOLEAN, is_major BOOLEAN, winner_id VARCHAR,
            player1_id VARCHAR, player1_name VARCHAR, player1_rank INTEGER,
            player2_id VARCHAR, player2_name VARCHAR, player2_rank INTEGER,
            player1_legs INTEGER, player2_legs INTEGER,
            player1_avg DOUBLE, player2_avg DOUBLE,
            player1_dbl_hits INTEGER, player1_dbl_attempts INTEGER,
            player2_dbl_hits INTEGER, player2_dbl_attempts INTEGER
        );
        INSERT INTO matches VALUES
            ('M1', TRUE, TRUE,  'A', 'A', 'A', 1, 'B1', 'B1', 3,  6, 4, 104.0, 99.0, 6, 10, 4, 10),
            ('M2', TRUE, TRUE,  'A', 'A', 'A', 1, 'B2', 'B2', 5,  6, 4, 102.0, 98.0, 6, 10, 4, 10),
            ('M3', TRUE, FALSE, 'A', 'A', 'A', 1, 'C1', 'C1', 25, 6, 2,  95.0, 86.0, 6, 15, 2,  8),
            ('M4', TRUE, FALSE, 'A', 'A', 'A', 1, 'C2', 'C2', 28, 6, 2,  93.0, 85.0, 6, 15, 2,  8);

        CREATE TABLE visits (
            visit_id VARCHAR, match_id VARCHAR, leg_id VARCHAR, leg_number INTEGER, visit_number INTEGER,
            is_televised BOOLEAN, is_major BOOLEAN,
            player_id VARCHAR, player_name VARCHAR, player_rank INTEGER,
            opponent_id VARCHAR, opponent_name VARCHAR, opponent_rank INTEGER,
            score_before INTEGER, points INTEGER, score_after INTEGER, opp_score_before INTEGER,
            darts_used INTEGER, double_attempts INTEGER, is_checkout BOOLEAN, is_bust BOOLEAN, is_deciding_leg BOOLEAN,
            opp_missed_double_prev_visit BOOLEAN, opp_double_attempts_prev_visit INTEGER,
            opp_points_prev_visit INTEGER, opp_score_before_prev_visit INTEGER
        );
        INSERT INTO visits VALUES
            -- 1) Gegner macht starken Transition-Shot (180 -> 40 via 140), A checkt danach eiskalt (100%)
            ('T1', 'M1', 'L1', 1, 8, TRUE, TRUE, 'A', 'A', 1, 'B1', 'B1', 3,  32,  32,  0,  40, 2, 2, TRUE,  FALSE, FALSE, FALSE, 0, 140, 180),
            -- Normale Doppel-Aufnahme von A ohne Gegner-Transition (0%)
            ('T2', 'M1', 'L2', 2, 8, TRUE, TRUE, 'A', 'A', 1, 'B1', 'B1', 3,  32,  16, 16, 180, 3, 2, FALSE, FALSE, FALSE, FALSE, 0,  60, 240),
            -- 2) A macht starken Transition-Shot (172 -> 32 via 140), Gegner B1 verfehlt danach sein Doppel (0%)
            ('T3', 'M1', 'L3', 3, 7, TRUE, TRUE, 'A', 'A', 1, 'B1', 'B1', 3, 172, 140, 32,  40, 3, 0, FALSE, FALSE, FALSE, FALSE, 0, 100, 140),
            ('T4', 'M1', 'L3', 3, 8, TRUE, TRUE, 'B1','B1',3, 'A',  'A',  1,  40,  20, 20,  32, 3, 3, FALSE, FALSE, FALSE, FALSE, 0, 140, 172),
            -- A checkt anschliessend in L3 Besuch 9 im eigenen Flow nach seinem 140er Setup (100%)!
            ('T5', 'M1', 'L3', 3, 9, TRUE, TRUE, 'A', 'A', 1, 'B1', 'B1', 3,  32,  32,  0,  20, 1, 1, TRUE,  FALSE, FALSE, TRUE,  3,  20,  40),
            -- Normale Doppel-Aufnahme von B1 gegen A ohne vorherigen Transition-Shot von A (100%)
            ('T6', 'M1', 'L4', 4, 8, TRUE, TRUE, 'B1','B1',3, 'A',  'A',  1,  40,  40,  0, 160, 1, 1, TRUE,  FALSE, FALSE, FALSE, 0,  45, 205);
        """
    )
    _, rank_sum = performance_by_opponent_rank(con, min_matches_total=2)
    ra = rank_sum.filter(rank_sum["player_id"] == "A").to_dicts()[0]
    # Gegen Top 8: Schnitt aus 104 (10 Legs) & 102 (10 Legs) = 103.0; gegen 17-32: 95 & 93 (je 8 Legs) = 94.0 -> +9.0
    assert ra["avg_vs_top8"] == pytest.approx(103.0)
    assert ra["avg_vs_rank17_32"] == pytest.approx(94.0)
    assert ra["top8_vs_lower_avg_delta"] == pytest.approx(9.0)

    avg_sum = performance_by_opponent_avg(con, hot_threshold=96.0, cold_threshold=90.0, min_matches=2)
    aa = avg_sum.filter(avg_sum["player_id"] == "A").to_dicts()[0]
    assert aa["hot_vs_cold_avg_delta"] == pytest.approx(9.0)
    assert aa["pace_coupling_corr"] > 0.9

    # Transition 1: A nach Gegner-Transition (T1=100%, T5=keine Gegner-Trans, T2=keine Gegner-Trans -> baseline 1/2=50%)
    df_my_res = checkout_after_opponent_transition(con, min_shock_visits=1)
    r_res = df_my_res.filter(df_my_res["player_id"] == "A").to_dicts()[0]
    assert r_res["func_dbl_after_opp_transition_pct"] == pytest.approx(100.0)
    assert r_res["func_dbl_baseline_pct"] == pytest.approx(50.0)
    assert r_res["transition_resilience_delta_pp"] == pytest.approx(50.0)

    # Transition 2: Gegner-Checkout nach A's Transition (T4=0% vs T6=100% -> -100.0 pp!)
    df_opp_drop = opponent_checkout_after_my_transition(con, min_induced_visits=1)
    r_opp = df_opp_drop.filter(df_opp_drop["player_id"] == "A").to_dicts()[0]
    assert r_opp["opp_func_dbl_after_my_transition_pct"] == pytest.approx(0.0)
    assert r_opp["opp_func_dbl_normal_pct"] == pytest.approx(100.0)
    assert r_opp["opp_checkout_delta_pp"] == pytest.approx(-100.0)

    # Transition 3: Eigener Flow-Checkout (T5 nach T3 172->32 = 100%) + Setup-Architekt (T3: 172->32 = 100%)
    df_flow = own_flow_checkout_and_setup_architect(con, min_flow_visits=1)
    r_fl = df_flow.filter(df_flow["player_id"] == "A").to_dicts()[0]
    assert r_fl["flow_func_dbl_pct"] == pytest.approx(100.0)
    assert r_fl["prime_leave_architect_pct"] == pytest.approx(100.0)
    con.close()


def test_match_excitement_ranks_major_thriller_above_floor_blowout() -> None:
    con = duckdb.connect(":memory:")
    con.execute(
        """
        CREATE TABLE matches (
            match_id VARCHAR, match_date DATE, tournament VARCHAR, tournament_tier VARCHAR,
            stage VARCHAR, stage_order INTEGER, is_televised BOOLEAN, is_major BOOLEAN,
            data_source VARCHAR, format_legs INTEGER, winner_id VARCHAR,
            player1_id VARCHAR, player1_name VARCHAR, player1_rank INTEGER,
            player2_id VARCHAR, player2_name VARCHAR, player2_rank INTEGER,
            player1_legs INTEGER, player2_legs INTEGER, player1_avg DOUBLE, player2_avg DOUBLE
        );
        INSERT INTO matches VALUES
            ('THRILLER', DATE '2026-12-20', 'World Championship', 'Major', 'Semi-Final', 5, TRUE, TRUE, 'sim', 3, 'P1',
             'P1', 'Littler', 1, 'P2', 'Humphries', 4, 2, 1, 104.5, 103.8),
            ('BLOWOUT',  DATE '2026-03-10', 'Players Championship', 'ProTour / Floor', 'Last 64', 1, FALSE, FALSE, 'sim', 3, 'P1',
             'P1', 'Littler', 1, 'P3', 'Quali', 60, 2, 0, 96.0, 81.0);

        CREATE TABLE legs (
            leg_id VARCHAR, match_id VARCHAR, leg_number INTEGER, starter_id VARCHAR,
            winner_id VARCHAR, is_deciding_leg BOOLEAN, darts_thrown_winner INTEGER
        );
        INSERT INTO legs VALUES
            ('TL1', 'THRILLER', 1, 'P1', 'P2', FALSE, 12),
            ('TL2', 'THRILLER', 2, 'P2', 'P1', FALSE, 9),
            ('TL3', 'THRILLER', 3, 'P1', 'P1', TRUE,  15),
            ('BL1', 'BLOWOUT',  1, 'P1', 'P1', FALSE, 16),
            ('BL2', 'BLOWOUT',  2, 'P3', 'P1', FALSE, 17);

        CREATE TABLE visits (
            visit_id VARCHAR, match_id VARCHAR, leg_id VARCHAR, leg_number INTEGER, visit_number INTEGER,
            player_id VARCHAR, opponent_id VARCHAR, score_before INTEGER, points INTEGER, score_after INTEGER,
            opp_score_before INTEGER, darts_used INTEGER, double_attempts INTEGER, is_checkout BOOLEAN,
            is_deciding_leg BOOLEAN, opp_points_prev_visit INTEGER
        );
        INSERT INTO visits VALUES
            -- Thriller Leg 1 & 2 & 3: Dual doubles, 9-darter, both match darts, 121 clutch finish on 3rd dart!
            ('TV1', 'THRILLER', 'TL1', 1, 5, 'P1', 'P2', 40,  20, 20, 36,  3, 2, FALSE, FALSE, 140),
            ('TV2', 'THRILLER', 'TL1', 1, 6, 'P2', 'P1', 36,  36,  0, 20,  3, 2, TRUE,  FALSE, 20),
            ('TV3', 'THRILLER', 'TL2', 2, 5, 'P1', 'P2', 141,141,  0, 40,  3, 1, TRUE,  FALSE, 180),
            ('TV4', 'THRILLER', 'TL3', 3, 5, 'P2', 'P1', 32,  16, 16, 121, 3, 2, FALSE, TRUE,  140),
            ('TV5', 'THRILLER', 'TL3', 3, 6, 'P1', 'P2', 121,121,  0, 16,  3, 1, TRUE,  TRUE,  16),
            -- Blowout: Einseitig, kein Gegner-Doppel, weite Abstaende
            ('BV1', 'BLOWOUT',  'BL1', 1, 6, 'P1', 'P3', 40,  40,  0, 240, 1, 1, TRUE,  FALSE, 45),
            ('BV2', 'BLOWOUT',  'BL2', 2, 6, 'P1', 'P3', 32,  32,  0, 210, 1, 1, TRUE,  FALSE, 41);
        """
    )
    df = rank_matches_by_excitement(con)
    df_2026 = rank_matches_by_excitement(con, year=2026)
    df_2020 = rank_matches_by_excitement(con, year=2020)
    con.close()
    assert len(df) == 2
    assert len(df_2026) == 2
    assert len(df_2020) == 0
    top = df.row(0, named=True)
    bot = df.row(1, named=True)
    assert top["match_id"] == "THRILLER"
    assert top["both_had_match_darts"] is True
    assert top["nine_darters"] == 1
    assert top["third_dart_checkouts_count"] == 3
    assert top["pressure_third_dart_checkouts"] == 3
    assert top["pressure_third_dart_checkout_pct"] == pytest.approx(100.0)
    assert bot["pressure_third_dart_checkouts"] == 0
    assert top["match_score"] > 80.0
    assert bot["match_score"] < 40.0
    assert top["score_pure_onboard"] > bot["score_pure_onboard"] + 40.0


def test_wm_set_mode_live_and_session_scores() -> None:
    # 1) Satzmodus-Win-Prob & Leverage: 2:2 im Entscheidungssatz (Best of 7 -> 3:3) hat deutlich mehr Leverage als 0:0 in Satz 1
    assert match_win_prob_sets(0, 0, 0, 0, sets_to_win=4) == pytest.approx(0.5)
    lev_start = leg_leverage_sets(0, 0, 0, 0, sets_to_win=4)
    lev_decider_tie = leg_leverage_sets(3, 3, 2, 2, sets_to_win=4)
    lev_sudden_death = leg_leverage_sets(3, 3, 5, 5, sets_to_win=4)
    assert lev_decider_tie > lev_start * 3.0
    assert lev_sudden_death == pytest.approx(1.0)

    # 2) Live-Bewertung & Session-Score auf wm_2027_live.json
    data = load_wm_live_data()
    live_res = evaluate_live_set_match(data["live_match"])
    assert 0.0 <= live_res["live_watch_now_score"] <= 100.0
    assert len(live_res["pillars"]) == 5
    assert len(live_res["curve_df"]) == len(data["live_match"]["legs"]) + 1

    df_sess, df_sess_matches = compute_wm_session_scores(data)
    assert len(df_sess) >= 3
    # Pruefe exakt: Session Score == Durchschnitt der Match Scores in dieser Session
    first_sid = df_sess.row(0, named=True)["session_id"]
    sess_score = df_sess.row(0, named=True)["session_score"]
    mean_m = df_sess_matches.filter(df_sess_matches["session_id"] == first_sid)["match_score"].mean()
    assert sess_score == pytest.approx(round(mean_m, 1), abs=0.1)


def test_wm_2027_real_dartn_cache_sessions_and_matches() -> None:
    wm_data = fetch_and_cache_wm_2027(force_refresh=False)
    df_sess, df_matches = compute_wm_session_scores(wm_data)
    assert len(df_sess) >= 25
    assert len(df_matches) >= 98
    # Stichprobe: reale WM-2027-Spiele vom 27.12.2026 muessen enthalten sein
    matchups = set(df_matches["match_label"].to_list())
    assert any("Dekker" in m and "Doets" in m for m in matchups)
    assert any("Gawlas" in m and "Wattimena" in m for m in matchups)
    # Exakte Konsistenz: Session-Score == Durchschnitt der Match-Scores der jeweiligen Session
    top_sess = df_sess.row(0, named=True)
    mean_top = df_matches.filter(df_matches["session_id"] == top_sess["session_id"])["match_score"].mean()
    assert top_sess["session_score"] == pytest.approx(mean_top, abs=0.1)


def test_global_tour_wide_stats_doubles_checkouts_and_series() -> None:
    con = duckdb.connect(":memory:")
    con.execute(
        """
        CREATE TABLE open_order_of_merit (month_end VARCHAR, position INTEGER, participant_id INTEGER);
        INSERT INTO open_order_of_merit VALUES ('2026-12-31', 1, 1), ('2026-12-31', 25, 2);

        CREATE TABLE open_player_doubles (participant_id INTEGER, season INTEGER, target VARCHAR, attempts INTEGER, hits INTEGER);
        INSERT INTO open_player_doubles VALUES
            (1, 0, 'D8',  100, 45),
            (2, 0, 'D8',  100, 41),
            (1, 0, 'D20', 200, 76),
            (1, 2026, 'D16', 100, 44);

        CREATE TABLE open_checkout_by_score (
            score_left INTEGER, visits BIGINT, checked_out BIGINT, checkout_pct DOUBLE,
            bust_pct DOUBLE, finishable BOOLEAN, bogey BOOLEAN, fewest_darts INTEGER, standard_route VARCHAR
        );
        INSERT INTO open_checkout_by_score VALUES
            (170, 50000, 1050, 2.10, 0.0, TRUE, FALSE, 3, 'T20 T20 DB'),
            (164, 30000,  480, 1.60, 0.0, TRUE, FALSE, 3, 'T20 T18 DB'),
            (169, 10000,    0, 0.00, 0.0, FALSE, TRUE, 0, ''),
            (121, 40000, 5200, 13.0, 0.2, TRUE, FALSE, 3, 'T20 T11 D14'),
            (40, 100000, 62000, 62.0, 1.1, TRUE, FALSE, 1, 'D20');

        CREATE TABLE open_player_seasons (
            season INTEGER, scope VARCHAR, matches INTEGER, legs_tracked INTEGER, visits INTEGER,
            darts_per_leg_won DOUBLE, legs_won_tracked INTEGER, dbl_hits INTEGER, dbl_attempts INTEGER,
            clutch_hits INTEGER, clutch_attempts INTEGER, b180 INTEGER, b140_179 INTEGER,
            b100_139 INTEGER, b60_99 INTEGER, b0_59 INTEGER, holds INTEGER, legs_on_throw INTEGER,
            breaks INTEGER, legs_against_throw INTEGER, legs_12 INTEGER, legs_15 INTEGER
        );
        INSERT INTO open_player_seasons VALUES
            (0, 'all', 200, 1000, 5000, 15.0, 500, 400, 1000, 40, 100, 200, 800, 1500, 1800, 700, 320, 500, 180, 500, 75, 300),
            (2026, 'all', 100, 500, 2500, 14.5, 250, 210, 500, 22, 50, 120, 420, 760, 850, 350, 165, 250, 85, 250, 45, 160);

        CREATE TABLE open_player_splits (
            season INTEGER, split VARCHAR, split_value VARCHAR, matches INTEGER, legs_tracked INTEGER, visits INTEGER,
            darts_per_leg_won DOUBLE, legs_won_tracked INTEGER, dbl_hits INTEGER, dbl_attempts INTEGER,
            clutch_hits INTEGER, clutch_attempts INTEGER, b180 INTEGER, b140_179 INTEGER,
            b100_139 INTEGER, b60_99 INTEGER, b0_59 INTEGER, holds INTEGER, legs_on_throw INTEGER,
            breaks INTEGER, legs_against_throw INTEGER, legs_12 INTEGER, legs_15 INTEGER
        );
        INSERT INTO open_player_splits VALUES
            (0, 'series', 'world-championship', 200, 1200, 6000, 14.8, 600, 480, 1200, 50, 120, 280, 960, 1800, 2100, 860, 390, 600, 210, 600, 96, 370);

        CREATE TABLE open_leg_lengths (season INTEGER, stage VARCHAR, darts INTEGER, legs INTEGER);
        INSERT INTO open_leg_lengths VALUES
            (2026, 'tv', 12, 30), (2026, 'tv', 15, 70), (2026, 'floor', 15, 100);

        CREATE TABLE matches (match_id VARCHAR, match_date DATE, tournament VARCHAR, is_televised BOOLEAN, is_major BOOLEAN);
        INSERT INTO matches VALUES ('M1', DATE '2026-12-20', 'World Championship', TRUE, TRUE);

        CREATE TABLE visits (
            match_id VARCHAR, opponent_rank INTEGER, score_before INTEGER,
            darts_used INTEGER, is_checkout BOOLEAN, is_bust BOOLEAN
        );
        INSERT INTO visits VALUES
            ('M1', 5, 170, 3, TRUE, FALSE),
            ('M1', 5, 170, 3, FALSE, FALSE),
            ('M1', 5, 170, 3, FALSE, FALSE),
            ('M1', 5, 170, 3, FALSE, FALSE),
            ('M1', 5, 170, 3, FALSE, FALSE);
        """
    )

    df_dbl = global_doubles_leaderboard(con, season=None, min_attempts=50)
    assert df_dbl.row(0, named=True)["target"] == "D8"
    assert df_dbl.row(0, named=True)["hit_pct"] == pytest.approx(43.0)
    df_dbl_top16 = global_doubles_leaderboard(con, season=None, max_world_rank=16, min_attempts=50)
    assert df_dbl_top16.row(0, named=True)["hit_pct"] == pytest.approx(45.0)

    df_co_160 = global_checkout_leaderboard(con, min_score=161, max_score=170, only_finishable=True, min_visits=100)
    assert [r["score_left"] for r in df_co_160.to_dicts()] == [170, 164]  # 169 Bogey gefiltert!
    assert df_co_160.row(0, named=True)["standard_route"] == "T20 T20 DB"

    df_vco = filtered_visit_checkout_leaderboard(
        con, min_score=161, max_score=170, tournament_scope="majors", tournament_name="World Championship", year=2026, min_visits=5
    )
    assert len(df_vco) == 1
    assert df_vco.row(0, named=True)["checkout_pct"] == pytest.approx(20.0)

    kpis = global_tour_summary_kpis(con, series_key="all", season=None)
    assert kpis["dbl_pct"] == pytest.approx(40.0)
    assert kpis["hold_pct"] == pytest.approx(64.0)

    df_ser = global_tournament_series_comparison(con, season=None)
    assert df_ser.row(0, named=True)["series_label"] == "World Championship (WM)"

    df_tr = global_season_trends(con)
    assert len(df_tr) == 1 and df_tr.row(0, named=True)["season"] == 2026

    df_ll = global_leg_length_distribution(con, season=2026, stage="tv")
    assert df_ll.filter(df_ll["darts_bin"] == 12)["share_pct"].to_list() == [30.0]
    con.close()


def test_big_game_point_in_time_asof_ranking_and_upset_resistance() -> None:
    con = duckdb.connect(":memory:")
    con.execute(
        """
        CREATE TABLE open_players (participant_id INTEGER, name VARCHAR);
        INSERT INTO open_players VALUES
            (1, 'Big Game Legend'),
            (2, 'Banana Skin Star'),
            (3, 'Top Rival'),
            (4, 'Lower Qualifier');

        -- Historische Monats-Weltranglisten:
        -- 2023-11: Legend #10, Banana #2, Rival #3, Qualifier #50
        -- 2025-11: Legend #1,  Banana #12, Rival #2, Qualifier #55
        CREATE TABLE open_order_of_merit (month_end VARCHAR, position INTEGER, participant_id INTEGER, money BIGINT);
        INSERT INTO open_order_of_merit VALUES
            ('2023-11-30', 10, 1, 400000),
            ('2023-11-30',  2, 2, 1200000),
            ('2023-11-30',  3, 3, 1100000),
            ('2023-11-30', 50, 4, 50000),
            ('2025-11-30',  1, 1, 2000000),
            ('2025-11-30', 12, 2, 450000),
            ('2025-11-30',  2, 3, 1500000),
            ('2025-11-30', 55, 4, 45000);

        CREATE TABLE open_predictions_backtest (
            fixture_id INTEGER, date VARCHAR, series VARCHAR,
            p1_id INTEGER, p2_id INTEGER, p1_win_prob DOUBLE, p1_won INTEGER
        );
        INSERT INTO open_predictions_backtest VALUES
            -- Legend schlaegt Top Rival (#3) bei WM 2023 (als #10!) & WM 2025 & gewinnt gegen Qualifier (#50)
            (1, '2023-12-20', 'world-championship', 1, 3, 0.35, 1),
            (2, '2023-12-22', 'world-championship', 1, 4, 0.80, 1),
            (3, '2025-12-20', 'world-championship', 1, 3, 0.55, 1),
            (4, '2025-12-22', 'world-matchplay',    1, 4, 0.85, 1),
            -- Banana Skin Star (#2 in 2023!) verliert bei WM gegen Qualifier (#50) als 85%-Favorit & verliert gegen Rival
            (5, '2023-12-21', 'world-championship', 2, 4, 0.85, 0),
            (6, '2023-12-23', 'world-championship', 2, 3, 0.55, 0),
            (7, '2025-12-21', 'uk-open',            2, 4, 0.78, 0),
            (8, '2025-12-23', 'uk-open',            2, 3, 0.45, 0);
        """
    )
    df = big_game_player_scores(con, start_year=2023, end_year=2025, min_matches=4)
    legend = df.filter(df["name"] == "Big Game Legend").row(0, named=True)
    banana = df.filter(df["name"] == "Banana Skin Star").row(0, named=True)

    # ASOF Point-in-Time Check: Legend war 2023 #10 und 2025 #1 -> Schnitt exakt 5.5!
    assert legend["avg_own_pit_rank"] == pytest.approx(5.5)
    # Legend hat 100 % vs PIT Top 16 & 100 % vs Lower Opp & massiven BGPS-Vorsprung vor Banana
    assert legend["win_vs_pit_top16_pct"] == pytest.approx(100.0)
    assert legend["win_vs_lower_opp_pct"] == pytest.approx(100.0)
    assert legend["big_game_score"] > banana["big_game_score"] + 45.0
    assert banana["banana_skin_shock_pct"] == pytest.approx(100.0)

    # Match-Extremes: pruefe, dass exakt der Point-in-Time-Rang von 2023 (#10 vs #3, #2 vs #50) gezeigt wird!
    scalps, _ = player_pit_match_extremes(con, "Big Game Legend", start_year=2023, end_year=2025)
    top_scalp = scalps.row(0, named=True)
    assert top_scalp["own_pit_rank"] == "10"
    assert top_scalp["opp_pit_rank"] == "3"

    _, upsets = player_pit_match_extremes(con, "Banana Skin Star", start_year=2023, end_year=2025)
    worst_upset = upsets.row(0, named=True)
    assert worst_upset["own_pit_rank"] == "2"
    assert worst_upset["opp_pit_rank"] == "50"
    con.close()


def test_performance_vs_pit_top_n_uses_exact_match_date_rank() -> None:
    con = duckdb.connect(":memory:")
    con.execute(
        """
        -- Gegner 'Rising Star' war im Jan 2025 noch Rang #25, im Dez 2025 aber Rang #6 (Top 10!)
        -- Statisches Jahresend-Ranking waere #6 fuer beide Spiele — Point-in-Time muss sie sauber trennen!
        CREATE TABLE open_order_of_merit (month_end VARCHAR, name VARCHAR, position INTEGER);
        INSERT INTO open_order_of_merit VALUES
            ('2025-01-31', 'Rising Star', 25),
            ('2025-11-30', 'Rising Star',  6),
            ('2025-01-31', 'Steady Pro',  40),
            ('2025-11-30', 'Steady Pro',  40);

        CREATE TABLE matches (
            match_id VARCHAR, match_date DATE, is_televised BOOLEAN, is_major BOOLEAN, winner_id VARCHAR,
            player1_id VARCHAR, player1_name VARCHAR, player1_rank INTEGER,
            player2_id VARCHAR, player2_name VARCHAR, player2_rank INTEGER,
            player1_legs INTEGER, player2_legs INTEGER,
            player1_avg DOUBLE, player2_avg DOUBLE,
            player1_dbl_hits INTEGER, player1_dbl_attempts INTEGER,
            player2_dbl_hits INTEGER, player2_dbl_attempts INTEGER
        );
        INSERT INTO matches VALUES
            -- Match 1 (Feb 2025): Rising Star ist am Spieltag #25 (> Top 10) -> A spielt 90.0
            ('M1', DATE '2025-02-15', TRUE, TRUE, 'A', 'A', 'Player A', 5, 'R', 'Rising Star', 6, 6, 4,  90.0, 88.0, 6, 15, 4, 12),
            -- Match 2 (Dez 2025): Rising Star ist am Spieltag #6 (<= Top 10!) -> A spielt 104.0
            ('M2', DATE '2025-12-10', TRUE, TRUE, 'A', 'A', 'Player A', 5, 'R', 'Rising Star', 6, 6, 4, 104.0, 99.0, 6, 10, 4, 10),
            -- Match 3 (Dez 2025): Rising Star ist am Spieltag #6 (<= Top 10!) -> A spielt 102.0
            ('M3', DATE '2025-12-15', TRUE, TRUE, 'A', 'A', 'Player A', 5, 'R', 'Rising Star', 6, 6, 4, 102.0, 98.0, 6, 10, 4, 10),
            -- Match 4 (Dez 2025): Steady Pro ist am Spieltag #40 (> Top 10) -> A spielt 92.0
            ('M4', DATE '2025-12-18', TRUE, TRUE, 'A', 'A', 'Player A', 5, 'S', 'Steady Pro', 40, 6, 4,  92.0, 85.0, 6, 15, 4, 12);
        """
    )
    df = performance_vs_pit_top_n(con, top_n=10, min_matches_top_n=2, min_matches_rest=2)
    row_a = df.filter(df["player_name"] == "Player A").row(0, named=True)
    # Gegen PIT Top 10 (M2=104, M3=102 -> 103.0) vs Rest (M1=90, M4=92 -> 91.0) -> +12.0 Punkte Anstieg!
    assert row_a["matches_vs_top_n"] == 2
    assert row_a["matches_vs_rest"] == 2
    assert row_a["avg_vs_top_n"] == pytest.approx(103.0)
    assert row_a["avg_vs_rest"] == pytest.approx(91.0)
    assert row_a["avg_delta_vs_rest"] == pytest.approx(12.0)
    # Doppelquote: 12/20 = 60% vs 12/30 = 40% -> +20.0 pp!
    assert row_a["dbl_delta_vs_rest_pp"] == pytest.approx(20.0)
    con.close()




