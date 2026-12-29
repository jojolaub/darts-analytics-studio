"""Match Entertainment & Quality Score (MEQS 0-100) – Match-Ranking-Engine.

Bewertet jedes einzelne Match anhand von 18 aus den Visit- und Leg-Daten abgeleiteten Features
in 5 gewichteten Saeulen:

1. Spannung & Match-Verlauf (35 %):
   - Ergebnis-Enge & Decider/Tie-Break
   - Beide Spieler mit Matchdarts / Ueberlebte Matchdarts des Siegers
   - Win-Probability-Swings (Game Excitement Index / GEI), Fuehrungswechsel & Comeback-Tiefe
2. Leg-zu-Leg-Intensitaet (20 %):
   - Dual-Double-Legs (% der Legs, in denen BEIDE Spieler auf Doppel werfen)
   - Kopf-an-Kopf-Aufnahmen (% der Aufnahmen im Finish-/Endbereich mit <= 60 Pkt. Abstand)
   - 3.-Dart-Checkouts (% der Checkouts mit dem letzten Dart in der Hand)
   - Re-Break-Dichte
3. Spielniveau & Crescendo (20 %):
   - Parity-adjustierter Match-Average (0.6 * min(Avg) + 0.4 * max(Avg) -> belohnt beidseitige Weltklasse)
   - 180er-Dichte pro Leg & Back-to-Back-180er (180 direkt mit 180 gekontert)
   - Crescendo-Effekt (Leistungssteigerung im letzten Match-Drittel)
4. Highlight-Momente & Clutch-Finishes (10 %):
   - 9-Darter / <=11-Darter Magic-Momente
   - High-Finishes (100+ & 130+/170), extra gewichtet unter Gegner-Druck (Gegner <= 80) oder im Decider
5. Wichtigkeit & Buehnen-Prestige (15 %, optional ausblendbar fuer 'Pure On-Board Score'):
   - Turnier-Prestige (WM > Major > Premier League > European Tour > ProTour Floor) & Runde (Finale bis R1)

Zusaetzlich berechnet das Modul direkt 3 alternative Score-Architekturen zum Vergleich:
- `score_balanced` (unser empfohlener 5-Saeulen-Hybrid-Score, 0-100)
- `score_pure_onboard` (0-100 komplett ohne Turnier-/Runden-Prestige – findet auch versteckte Floor-Krimis)
- `score_gei_drama` (Drama-fokussierter Win-Probability-Swing / Krimi-Score)
- `score_multiplicative` (Geometrischer Gatekeeper-Score: Qualitaet * Spannung, bestraft einseitige Spiele hart)
"""

from __future__ import annotations

import duckdb
import polars as pl

from darts_stats.db import query_pl
from darts_stats.metrics._filters import tournament_where_clause


def rank_matches_by_excitement(
    con: duckdb.DuckDBPyConnection,
    tournament_scope: str = "all",
    year: int | None = None,
    tournament_name: str | None = None,
    stage_filter: str | None = None,
    player_filter: str | None = None,
    include_benchmarks: bool = True,
    prestige_weight: float = 0.15,
    limit: int = 200,
) -> pl.DataFrame:
    """Berechnet fuer jedes Match alle 18 Spannungs-/Qualitaets-Features und 4 Ranking-Scores."""
    where_parts = [tournament_where_clause(tournament_scope, alias="m")]
    params: list = []

    if not include_benchmarks:
        where_parts.append("m.data_source != 'historical_benchmark'")
    if year is not None:
        where_parts.append("EXTRACT(YEAR FROM m.match_date) = ?")
        params.append(int(year))
    if tournament_name and tournament_name != "Alle":
        where_parts.append("m.tournament = ?")
        params.append(tournament_name)
    if stage_filter and stage_filter != "Alle":
        where_parts.append("m.stage = ?")
        params.append(stage_filter)
    if player_filter and player_filter != "Alle":
        where_parts.append("(m.player1_name = ? OR m.player2_name = ?)")
        params.extend([player_filter, player_filter])

    where_sql = " AND ".join(where_parts)
    w_p = max(0.0, min(0.40, float(prestige_weight)))
    # Skaliert die 4 On-Board-Saeulen proportional auf (1 - w_p)
    scale_onboard = (1.0 - w_p) / 0.85

    return query_pl(
        con,
        f"""
        WITH scoped_matches AS (
            SELECT
                m.*,
                GREATEST(m.player1_legs, m.player2_legs) AS winner_target_legs,
                LEAST(m.player1_legs, m.player2_legs) AS loser_final_legs,
                (m.player1_legs + m.player2_legs) AS total_legs
            FROM matches m
            WHERE {where_sql}
        ),
        -- 1) Chronologischer Leg-Verlauf: Fuehrungswechsel, Comeback-Defizit, Re-Breaks & Win-Prob-Swings (GEI)
        leg_timeline AS (
            SELECT
                l.match_id,
                l.leg_id,
                l.leg_number,
                l.starter_id,
                l.winner_id,
                l.darts_thrown_winner,
                (l.winner_id != l.starter_id) AS is_break,
                m.player1_id,
                m.player2_id,
                m.winner_id AS match_winner_id,
                m.winner_target_legs,
                SUM(CASE WHEN l.winner_id = m.player1_id THEN 1 ELSE 0 END)
                    OVER (PARTITION BY l.match_id ORDER BY l.leg_number ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW)
                    AS p1_legs_after,
                SUM(CASE WHEN l.winner_id = m.player2_id THEN 1 ELSE 0 END)
                    OVER (PARTITION BY l.match_id ORDER BY l.leg_number ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW)
                    AS p2_legs_after
            FROM legs l
            JOIN scoped_matches m ON l.match_id = m.match_id
        ),
        leg_swings AS (
            SELECT
                *,
                (p1_legs_after - CASE WHEN winner_id = player1_id THEN 1 ELSE 0 END) AS p1_legs_before,
                (p2_legs_after - CASE WHEN winner_id = player2_id THEN 1 ELSE 0 END) AS p2_legs_before,
                SIGN(p1_legs_after - p2_legs_after) AS leader_sign,
                LAG(SIGN(p1_legs_after - p2_legs_after), 1, 0)
                    OVER (PARTITION BY match_id ORDER BY leg_number) AS prev_leader_sign,
                LAG(is_break, 1, FALSE)
                    OVER (PARTITION BY match_id ORDER BY leg_number) AS prev_was_break,
                -- Logistische In-Match Win-Probability fuer Player 1 nach Leg l (fuer GEI)
                1.0 / (
                    1.0 + EXP(
                        -1.35 * (p1_legs_after - p2_legs_after)
                        / SQRT(GREATEST(1.0, winner_target_legs * 2.0 - (p1_legs_after + p2_legs_after)))
                    )
                ) AS wp_after
            FROM leg_timeline
        ),
        leg_swings_lagged AS (
            SELECT
                *,
                COALESCE(LAG(wp_after) OVER (PARTITION BY match_id ORDER BY leg_number), 0.5) AS wp_before
            FROM leg_swings
        ),
        leg_gei AS (
            SELECT
                match_id,
                COUNT(*) AS legs_count,
                -- Fuehrungswechsel (inkl. Ausgleich + Uebernahme ueber Nicht-Null-Vorzeichenwechsel)
                SUM(
                    CASE
                        WHEN leader_sign != 0
                             AND prev_leader_sign != 0
                             AND leader_sign != prev_leader_sign
                        THEN 1
                        WHEN leader_sign = 0 AND prev_leader_sign != 0 THEN 0.5
                        ELSE 0
                    END
                ) AS lead_swing_events,
                -- Groesster Rueckstand, den der spaetere Match-Sieger aufgeholt hat
                MAX(
                    CASE
                        WHEN match_winner_id = player1_id THEN GREATEST(0, p2_legs_after - p1_legs_after)
                        ELSE GREATEST(0, p1_legs_after - p2_legs_after)
                    END
                ) AS max_comeback_deficit,
                SUM(CASE WHEN is_break AND prev_was_break THEN 1 ELSE 0 END) AS rebreaks_count,
                SUM(CASE WHEN darts_thrown_winner = 9 THEN 1 ELSE 0 END) AS nine_darters,
                SUM(CASE WHEN darts_thrown_winner <= 12 THEN 1 ELSE 0 END) AS legs_12_or_less,
                -- Kumulierter Win-Probability-Swing (Game Excitement Index)
                SUM(ABS(wp_after - wp_before)) AS raw_wp_gei
            FROM leg_swings_lagged
            GROUP BY match_id
        ),
        -- 2) Dual-Double-Legs (beide Spieler hatten Darts aufs Doppel im selben Leg)
        per_leg_doubles AS (
            SELECT
                v.match_id,
                v.leg_id,
                SUM(CASE WHEN v.player_id = m.player1_id THEN v.double_attempts ELSE 0 END) > 0 AS p1_had_dbl,
                SUM(CASE WHEN v.player_id = m.player2_id THEN v.double_attempts ELSE 0 END) > 0 AS p2_had_dbl
            FROM visits v
            JOIN scoped_matches m ON v.match_id = m.match_id
            GROUP BY v.match_id, v.leg_id
        ),
        dual_dbl_agg AS (
            SELECT
                match_id,
                ROUND(
                    100.0 * SUM(CASE WHEN p1_had_dbl AND p2_had_dbl THEN 1 ELSE 0 END) / COUNT(*),
                    1
                ) AS dual_double_leg_pct
            FROM per_leg_doubles
            GROUP BY match_id
        ),
        -- 3) Visit-Level-Features: Matchdarts beider Spieler, Kopf-an-Kopf, 3.-Dart-Checkouts, Clutch-High-Finishes, Crescendo
        visit_enriched AS (
            SELECT
                v.*,
                ls.p1_legs_before,
                ls.p2_legs_before,
                m.player1_id AS m_p1_id,
                m.player2_id AS m_p2_id,
                m.winner_id AS m_winner_id,
                m.winner_target_legs,
                m.total_legs
            FROM visits v
            JOIN leg_swings ls ON v.leg_id = ls.leg_id
            JOIN scoped_matches m ON v.match_id = m.match_id
        ),
        visit_agg AS (
            SELECT
                match_id,
                -- Matchdarts: Spieler steht 1 Leg vor dem Sieg (oder im letzten Leg) und wirft auf Doppel
                SUM(
                    CASE
                        WHEN player_id = m_p1_id
                             AND (p1_legs_before >= winner_target_legs - 1 OR is_deciding_leg)
                        THEN double_attempts ELSE 0
                    END
                ) AS p1_match_darts,
                SUM(
                    CASE
                        WHEN player_id = m_p2_id
                             AND (p2_legs_before >= winner_target_legs - 1 OR is_deciding_leg)
                        THEN double_attempts ELSE 0
                    END
                ) AS p2_match_darts,
                SUM(
                    CASE
                        WHEN player_id != m_winner_id
                             AND (
                                 (player_id = m_p1_id AND (p1_legs_before >= winner_target_legs - 1 OR is_deciding_leg))
                                 OR (player_id = m_p2_id AND (p2_legs_before >= winner_target_legs - 1 OR is_deciding_leg))
                             )
                        THEN double_attempts ELSE 0
                    END
                ) AS survived_match_darts,
                -- Kopf-an-Kopf im Leg: ab Aufnahme 5 (Endbereich <= 300) beide innerhalb <= 60 Pkt. Abstand
                ROUND(
                    100.0 * SUM(
                        CASE
                            WHEN score_before <= 300 AND ABS(score_before - opp_score_before) <= 60
                            THEN 1 ELSE 0
                        END
                    ) / NULLIF(SUM(CASE WHEN score_before <= 300 THEN 1 ELSE 0 END), 0),
                    1
                ) AS neck_and_neck_pct,
                -- 3.-Dart-Checkouts (letzter Dart in der Hand!) & Clutch 3.-Dart-Checkouts (Gegner steht auf Finish <=170, kein Bogey)
                SUM(CASE WHEN is_checkout AND darts_used = 3 THEN 1 ELSE 0 END) AS third_dart_checkouts_count,
                ROUND(
                    100.0 * SUM(CASE WHEN is_checkout AND darts_used = 3 THEN 1 ELSE 0 END)
                    / NULLIF(SUM(CASE WHEN is_checkout THEN 1 ELSE 0 END), 0),
                    1
                ) AS third_dart_checkout_pct,
                SUM(
                    CASE
                        WHEN is_checkout
                             AND darts_used = 3
                             AND opp_score_before <= 170
                             AND opp_score_before NOT IN (169, 168, 166, 165, 163, 162, 159)
                        THEN 1 ELSE 0
                    END
                ) AS pressure_third_dart_checkouts,
                ROUND(
                    100.0 * SUM(
                        CASE
                            WHEN is_checkout
                                 AND darts_used = 3
                                 AND opp_score_before <= 170
                                 AND opp_score_before NOT IN (169, 168, 166, 165, 163, 162, 159)
                            THEN 1 ELSE 0
                        END
                    ) / NULLIF(SUM(CASE WHEN is_checkout THEN 1 ELSE 0 END), 0),
                    1
                ) AS pressure_third_dart_checkout_pct,
                -- High-Finishes & Clutch-High-Finishes (100+ wenn Gegner <= 80 wartet oder Deciding Leg)
                SUM(CASE WHEN is_checkout AND score_before >= 100 THEN 1 ELSE 0 END) AS ton_plus_checkouts,
                SUM(
                    CASE
                        WHEN is_checkout
                             AND score_before >= 100
                             AND (opp_score_before <= 80 OR is_deciding_leg)
                        THEN 1 ELSE 0
                    END
                ) AS clutch_ton_checkouts,
                SUM(CASE WHEN is_checkout AND score_before >= 140 THEN 1 ELSE 0 END) AS monster_140_checkouts,
                MAX(CASE WHEN is_checkout THEN score_before ELSE 0 END) AS highest_checkout,
                -- 180er & Back-to-Back 180er
                SUM(CASE WHEN points = 180 THEN 1 ELSE 0 END) AS total_180s,
                SUM(CASE WHEN points = 180 AND opp_points_prev_visit = 180 THEN 1 ELSE 0 END) AS back_to_back_180s,
                -- Crescendo-Effekt: 3-Dart-Avg im letzten Match-Drittel minus in den ersten zwei Dritteln
                ROUND(
                    COALESCE(
                        3.0 * SUM(CASE WHEN leg_number > (total_legs * 2.0 / 3.0) THEN points END)
                        / NULLIF(SUM(CASE WHEN leg_number > (total_legs * 2.0 / 3.0) THEN darts_used END), 0)
                        -
                        3.0 * SUM(CASE WHEN leg_number <= (total_legs * 2.0 / 3.0) THEN points END)
                        / NULLIF(SUM(CASE WHEN leg_number <= (total_legs * 2.0 / 3.0) THEN darts_used END), 0),
                        0.0
                    ),
                    2
                ) AS crescendo_avg_delta
            FROM visit_enriched
            GROUP BY match_id
        ),
        features AS (
            SELECT
                m.match_id,
                m.match_date,
                m.tournament,
                m.tournament_tier,
                m.stage,
                COALESCE(m.stage_order, 2) AS stage_order,
                m.is_major,
                m.is_televised,
                m.data_source,
                m.player1_name,
                m.player1_rank,
                m.player2_name,
                m.player2_rank,
                m.player1_legs,
                m.player2_legs,
                m.total_legs,
                m.player1_avg,
                m.player2_avg,
                CASE WHEN m.winner_id = m.player1_id THEN m.player1_name ELSE m.player2_name END AS winner_name,
                ROUND(0.60 * LEAST(m.player1_avg, m.player2_avg) + 0.40 * GREATEST(m.player1_avg, m.player2_avg), 2)
                    AS parity_adj_avg,
                ROUND(ABS(m.player1_avg - m.player2_avg), 2) AS avg_gap,
                ROUND(
                    GREATEST(
                        0.0,
                        LEAST(
                            1.0,
                            1.0
                            - CAST(m.winner_target_legs - m.loser_final_legs - 1 AS DOUBLE)
                            / GREATEST(1.0, CAST(m.winner_target_legs - 1 AS DOUBLE))
                        )
                    ),
                    3
                ) AS closeness_ratio,
                (m.winner_target_legs - m.loser_final_legs <= 2 AND m.loser_final_legs >= 4)
                    OR (m.winner_target_legs - m.loser_final_legs = 1) AS is_decider_finish,
                (v.p1_match_darts > 0 AND v.p2_match_darts > 0) AS both_had_match_darts,
                v.survived_match_darts,
                g.lead_swing_events,
                g.max_comeback_deficit,
                ROUND(g.raw_wp_gei / SQRT(GREATEST(1.0, m.total_legs / 10.0)), 2) AS norm_wp_gei,
                d.dual_double_leg_pct,
                COALESCE(v.neck_and_neck_pct, 0.0) AS neck_and_neck_pct,
                COALESCE(v.third_dart_checkouts_count, 0) AS third_dart_checkouts_count,
                COALESCE(v.third_dart_checkout_pct, 0.0) AS third_dart_checkout_pct,
                COALESCE(v.pressure_third_dart_checkouts, 0) AS pressure_third_dart_checkouts,
                COALESCE(v.pressure_third_dart_checkout_pct, 0.0) AS pressure_third_dart_checkout_pct,
                ROUND(100.0 * g.rebreaks_count / NULLIF(m.total_legs, 0), 1) AS rebreak_pct,
                ROUND(CAST(v.total_180s AS DOUBLE) / NULLIF(m.total_legs, 0), 2) AS rate_180_per_leg,
                v.total_180s,
                v.back_to_back_180s,
                g.nine_darters,
                ROUND(100.0 * g.legs_12_or_less / NULLIF(m.total_legs, 0), 1) AS fast_legs_12_pct,
                v.crescendo_avg_delta,
                v.ton_plus_checkouts,
                v.clutch_ton_checkouts,
                v.monster_140_checkouts,
                v.highest_checkout
            FROM scoped_matches m
            JOIN leg_gei g ON m.match_id = g.match_id
            JOIN dual_dbl_agg d ON m.match_id = d.match_id
            JOIN visit_agg v ON m.match_id = v.match_id
        ),
        pillars AS (
            SELECT
                *,
                -- SAEULE 1: SPANNUNG & MATCH-VERLAUF (0..100, inkl. Match-Laengen-/Epik-Bonus)
                LEAST(
                    100.0,
                    GREATEST(
                        0.0,
                        34.0 * POWER(closeness_ratio, 1.5)
                        + CASE WHEN is_decider_finish THEN 13.0 ELSE 0.0 END
                        + CASE WHEN both_had_match_darts THEN 21.0 ELSE 0.0 END
                        + LEAST(11.0, survived_match_darts * 3.8)
                        + LEAST(15.0, norm_wp_gei * 9.0)
                        + LEAST(10.0, max_comeback_deficit * 3.2 + lead_swing_events * 1.4)
                        + LEAST(8.0, GREATEST(0.0, (total_legs - 9) * 0.65))
                    )
                ) AS pillar_suspense,

                -- SAEULE 2: LEG-ZU-LEG-INTENSITAET (0..100, inkl. 3.-Dart-Checkouts & Clutch-3.-Dart gegen Gegner auf Finish)
                LEAST(
                    100.0,
                    GREATEST(
                        0.0,
                        0.36 * LEAST(100.0, dual_double_leg_pct * 1.85)
                        + 0.22 * LEAST(100.0, neck_and_neck_pct * 1.85)
                        + 0.14 * LEAST(100.0, third_dart_checkout_pct * 2.4)
                        + 0.16 * LEAST(100.0, pressure_third_dart_checkout_pct * 3.0 + pressure_third_dart_checkouts * 6.5)
                        + 0.12 * LEAST(100.0, rebreak_pct * 4.5)
                    )
                ) AS pillar_leg_drama,

                -- SAEULE 3: SPIELNIVEAU & CRESCENDO (0..100)
                LEAST(
                    100.0,
                    GREATEST(
                        0.0,
                        0.60 * LEAST(100.0, GREATEST(0.0, (parity_adj_avg - 83.0) / 19.5 * 100.0))
                        + 0.20 * LEAST(100.0, rate_180_per_leg / 0.70 * 100.0)
                        + 0.10 * LEAST(100.0, fast_legs_12_pct * 3.5)
                        + 0.10 * LEAST(100.0, GREATEST(0.0, 55.0 + crescendo_avg_delta * 8.0))
                    )
                ) AS pillar_quality,

                -- SAEULE 4: HIGHLIGHT-MOMENTE & CLUTCH-FINISHES (0..100)
                LEAST(
                    100.0,
                    GREATEST(
                        0.0,
                        CASE WHEN nine_darters > 0 THEN 55.0 ELSE 0.0 END
                        + LEAST(38.0, clutch_ton_checkouts * 16.0)
                        + LEAST(22.0, (ton_plus_checkouts - clutch_ton_checkouts) * 8.0)
                        + LEAST(20.0, monster_140_checkouts * 12.0)
                        + LEAST(16.0, back_to_back_180s * 8.0)
                    )
                ) AS pillar_highlights,

                -- SAEULE 5: WICHTIGKEIT & BUEHNEN-PRESTIGE (0..100)
                LEAST(
                    100.0,
                    GREATEST(
                        0.0,
                        (
                            CASE
                                WHEN tournament = 'World Championship' THEN 65.0
                                WHEN tournament = 'Premier League' THEN 54.0
                                WHEN is_major THEN 52.0
                                WHEN is_televised THEN 35.0
                                ELSE 14.0
                            END
                        )
                        + (
                            CASE stage_order
                                WHEN 6 THEN 35.0  -- Finale
                                WHEN 5 THEN 27.0  -- Halbfinale
                                WHEN 4 THEN 20.0  -- Viertelfinale
                                WHEN 3 THEN 14.0  -- Achtelfinale
                                WHEN 2 THEN 8.0   -- Runde 2 / Last 32
                                ELSE 4.0          -- Runde 1 / Last 64
                            END
                        )
                    )
                ) AS pillar_prestige
            FROM features
        )
        SELECT
            match_id,
            match_date,
            tournament,
            tournament_tier,
            stage,
            is_major,
            is_televised,
            data_source,
            player1_name || ' ' || CAST(player1_legs AS VARCHAR) || ':' || CAST(player2_legs AS VARCHAR) || ' ' || player2_name
                AS match_label,
            player1_name,
            player1_rank,
            player2_name,
            player2_rank,
            player1_legs,
            player2_legs,
            total_legs,
            winner_name,
            player1_avg,
            player2_avg,
            parity_adj_avg,
            avg_gap,
            both_had_match_darts,
            survived_match_darts,
            max_comeback_deficit,
            ROUND(lead_swing_events, 1) AS lead_swings,
            norm_wp_gei,
            dual_double_leg_pct,
            neck_and_neck_pct,
            third_dart_checkouts_count,
            third_dart_checkout_pct,
            pressure_third_dart_checkouts,
            pressure_third_dart_checkout_pct,
            total_180s,
            rate_180_per_leg,
            back_to_back_180s,
            nine_darters,
            crescendo_avg_delta,
            ton_plus_checkouts,
            clutch_ton_checkouts,
            highest_checkout,
            ROUND(pillar_suspense, 1) AS pillar_suspense,
            ROUND(pillar_leg_drama, 1) AS pillar_leg_drama,
            ROUND(pillar_quality, 1) AS pillar_quality,
            ROUND(pillar_highlights, 1) AS pillar_highlights,
            ROUND(pillar_prestige, 1) AS pillar_prestige,
            -- 1) Unser primaerer 5-Saeulen-Match-Score (mit dynamischem Prestige-Gewicht)
            ROUND(
                {scale_onboard:.6f} * (
                    0.35 * pillar_suspense
                    + 0.20 * pillar_leg_drama
                    + 0.20 * pillar_quality
                    + 0.10 * pillar_highlights
                )
                + {w_p:.6f} * pillar_prestige,
                1
            ) AS match_score,
            -- 2) Reiner On-Board-Score komplett ohne Prestige (0-100)
            ROUND(
                (0.35 * pillar_suspense + 0.20 * pillar_leg_drama + 0.20 * pillar_quality + 0.10 * pillar_highlights)
                / 0.85,
                1
            ) AS score_pure_onboard,
            -- 3) Alternativ-Modell A: Drama/GEI-Krimi-Score (60% Spannung + 25% Leg-Drama + 15% Highlights)
            ROUND(
                0.60 * pillar_suspense + 0.25 * pillar_leg_drama + 0.15 * pillar_highlights,
                1
            ) AS score_drama_krimi,
            -- 4) Alternativ-Modell B: Multiplikativer Gatekeeper-Score (Geometrisches Mittel aus Qualitaet & Drama)
            ROUND(
                SQRT(
                    GREATEST(1.0, pillar_quality)
                    * GREATEST(1.0, 0.65 * pillar_suspense + 0.35 * pillar_leg_drama)
                ) * 0.88 + 0.12 * pillar_highlights,
                1
            ) AS score_multiplicative
        FROM pillars
        ORDER BY match_score DESC
        LIMIT ?
        """,
        [*params, limit],
    )
