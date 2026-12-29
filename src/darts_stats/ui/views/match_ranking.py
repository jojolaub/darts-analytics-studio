"""Ebene 2: Match-Ranking (MEQS 0–100) — Explorer, Top-20 & Archetypen, TV Schnell-Rechner."""

from __future__ import annotations

import html

import plotly.express as px
import plotly.graph_objects as go
import polars as pl
import streamlit as st

from darts_stats.db import query_pl
from darts_stats.metrics.match_excitement import rank_matches_by_excitement
from darts_stats.ui.context import DashboardContext
from darts_stats.ui.theme import render_subview_header, style_fig


def render_match_ranking(ctx: DashboardContext) -> None:
    """Rendert den Match Entertainment & Quality Score (MEQS 0–100) in 3 Zero-Scroll Sub-Views."""
    c_sub, c_pop = st.columns([4.8, 1.2], vertical_alignment="center")
    with c_sub:
        subview = st.pills(
            "Match-Ranking Ansicht",
            options=["Match-Explorer", "Top-20 & Archetypen", "TV Schnell-Rechner"],
            default="Match-Explorer",
            required=True,
            label_visibility="collapsed",
            key="mr_subview_pill",
        )

    # Lokale Filter kompakt in einem Popover (kein Scroll-Overhead!)
    avail_years: list[str | int] = ["Alle Jahre"] + [
        int(y)
        for y in query_pl(
            ctx.con,
            "SELECT DISTINCT CAST(EXTRACT(YEAR FROM match_date) AS INTEGER) AS yr FROM matches ORDER BY yr DESC",
        )["yr"].to_list()
    ]
    avail_tours = ["Alle"] + query_pl(ctx.con, "SELECT DISTINCT tournament FROM matches ORDER BY tournament")["tournament"].to_list()
    avail_stages = ["Alle", "Final", "Semi-Final", "Quarter-Final", "Last 16", "Last 32", "Last 64"]
    score_model_map = {
        "5-Saeulen Hybrid (Empfohlen)": "match_score",
        "Pure On-Board (0 % Prestige)": "score_pure_onboard",
        "Drama / Krimi-GEI": "score_drama_krimi",
        "Multiplikativer Gatekeeper": "score_multiplicative",
    }

    with c_pop, st.popover("Match-Filter", width="stretch"):
        mr_year_opt = st.selectbox("Jahr:", options=avail_years, index=0, key="mr_yr_v2")
        mr_tour_filter = st.selectbox("Turnier:", options=avail_tours, index=0, key="mr_tour_v2")
        mr_stage_filter = st.selectbox("Runde:", options=avail_stages, index=0, key="mr_stage_v2")
        mr_player_filter = st.selectbox("Spieler:", options=["Alle"] + ctx.all_s2_players, index=0, key="mr_pl_v2")
        chosen_model_label = st.selectbox("Score-Modell:", options=list(score_model_map.keys()), index=0, key="mr_mod_v2")
        prestige_pct = st.slider("Prestige-Gewicht (%)", 0, 30, 15, 5, key="mr_pres_v2")
        inc_bench = st.checkbox("Referenz-Klassiker einblenden", value=True, key="mr_bench_v2")

    mr_year_filter: int | None = None if mr_year_opt == "Alle Jahre" else int(mr_year_opt)
    active_score_col = score_model_map[chosen_model_label]

    df_mrank = rank_matches_by_excitement(
        ctx.con,
        tournament_scope=ctx.tournament_scope,
        year=mr_year_filter,
        tournament_name=mr_tour_filter,
        stage_filter=mr_stage_filter,
        player_filter=mr_player_filter,
        include_benchmarks=inc_bench,
        prestige_weight=prestige_pct / 100.0,
        limit=250,
    ).with_columns(
        pl.when(pl.col(active_score_col) >= 80)
        .then(pl.lit("All-Time Classic"))
        .when(pl.col(active_score_col) >= 70)
        .then(pl.lit("Top-Match"))
        .when(pl.col(active_score_col) >= 58)
        .then(pl.lit("Sehenswert"))
        .when(pl.col(active_score_col) >= 45)
        .then(pl.lit("Solide"))
        .otherwise(pl.lit("Einseitig"))
        .alias("bewertung_tier")
    )

    # =========================================================================
    # SUBVIEW 1: MATCH-EXPLORER (SIDE-BY-SIDE LISTE + DETAIL-INSPECTOR)
    # =========================================================================
    if subview == "Match-Explorer":
        render_subview_header(
            f"MEQS 0–100 • {chosen_model_label} • {len(df_mrank)} Spiele",
            "Match-Explorer: Spiele anklicken & sofort analysieren",
            "Links Letzte Spiele oder Bestenliste waehlen — rechts erscheinen sofort alle Detail-KPIs, Radar und Spannungskurve.",
            """
            **5 Saeulen des Match Entertainment & Quality Score (MEQS 0–100):**
            1. **Spannung & Match-Verlauf (35 %):** Ergebnis-Enge, Matchdarts auf beiden Seiten, Comebacks, Match-Laenge & GEI-Win-Prob-Swings.
            2. **Leg-Intensitaet (20 %):**
               - `36 %` **Dual-Double-Legs (%)** (beide Spieler hatten Darts auf Doppel im selben Leg)
               - `22 %` **Kopf-an-Kopf-Aufnahmen (%)** (`<= 60` Punkte Abstand im Endbereich `<= 300`)
               - `14 %` **3.-Dart-Checkouts (%)** (Checkouts mit dem letzten Dart in der Hand)
               - `16 %` **Clutch 3.-Dart-Checkouts (Gegner auf Finish):** Checkouts mit dem **3. Dart**, waehrend der Gegner bereits auf einem finishbaren Restscore (`<= 170`, kein Bogey) wartet!
               - `12 %` **Re-Breaks (%)**
            3. **Spielniveau & Crescendo (20 %):** Parity-adjustierter Average (`0.6*min + 0.4*max`), 180er-Dichte, `<=12`-Darter & Endphasen-Steigerung.
            4. **Highlights & Clutch (10 %):** 9-Darter, `100+` Clutch-Checkouts, `140+`-Finishes & Back-to-Back-180er.
            5. **Buehnen-Prestige (15 %, im Match-Filter einstellbar):** Turnier-Tier + Runde.
            """,
        )

        if len(df_mrank) == 0:
            st.info("Keine Spiele fuer diese Filterkombination gefunden.")
            return

        c_left, c_right = st.columns([1.18, 1.15], gap="medium")
        with c_left:
            sort_mode = st.pills(
                "Sortierung",
                options=["Letzte Spiele", "Bestenliste (Score)"],
                default="Bestenliste (Score)",
                required=True,
                label_visibility="collapsed",
                key="mr_sort_pill_v2",
            )
            df_disp = (
                df_mrank.sort(["match_date", active_score_col], descending=[True, True])
                if sort_mode.startswith("Letzte")
                else df_mrank.sort(active_score_col, descending=True)
            )
            sel = st.dataframe(
                df_disp.with_row_index("#", offset=1)
                .select(
                    [
                        "#",
                        pl.col("match_date").alias("Datum"),
                        pl.col(active_score_col).alias("Score"),
                        pl.col("bewertung_tier").alias("Tier"),
                        pl.col("tournament").alias("Turnier"),
                        pl.col("match_label").alias("Match"),
                        pl.col("total_legs").alias("Legs"),
                    ]
                )
                .to_pandas(),
                width="stretch",
                hide_index=True,
                height=ctx.chart_h_tall,
                on_select="rerun",
                selection_mode="single-row",
                key="mr_explorer_table_v2",
            )

        sel_rows = sel.selection.rows if sel and sel.selection else []
        idx = min(sel_rows[0], len(df_disp) - 1) if sel_rows else 0
        fr = df_disp.row(idx, named=True)

        with c_right, st.container(border=True):
            st.markdown(
                f'<div class="panel-kicker">#{idx + 1} • {html.escape(str(fr["tournament"]))} ({html.escape(str(fr["stage"]))}) • {fr["match_date"]}</div>'
                f'<div class="panel-title">{html.escape(str(fr["match_label"]))} — {fr[active_score_col]:.1f} / 100</div>'
                f'<div class="panel-sub">{html.escape(str(fr["player1_name"]))} {fr["player1_avg"]:.2f} vs. {html.escape(str(fr["player2_name"]))} {fr["player2_avg"]:.2f} (Parity: {fr["parity_adj_avg"]:.2f})</div>',
                unsafe_allow_html=True,
            )
            k1, k2, k3, k4 = st.columns(4)
            k1.metric("Matchdarts", f"Beide ({fr['survived_match_darts']})" if fr["both_had_match_darts"] else "Einseitig", f"Dual-Dbl: {fr['dual_double_leg_pct']:.0f} %", delta_color="off")
            k2.metric(
                "3.-Dart-Checkouts",
                f"{fr['third_dart_checkouts_count']}x ({fr['third_dart_checkout_pct']:.0f} %)",
                f"Gegner auf Finish: {fr['pressure_third_dart_checkouts']}x",
                delta_color="off",
            )
            k3.metric("100+ CO", f"{fr['ton_plus_checkouts']} ({fr['clutch_ton_checkouts']} Cl.)", f"Max {fr['highest_checkout']}", delta_color="off")
            k4.metric("180er", f"{fr['total_180s']}x", f"Cresc: {fr['crescendo_avg_delta']:+.1f}", delta_color="off")

            chart_pick = st.pills(
                "Inspector Chart",
                options=["Spannungskurve", "5-Saeulen-Radar"],
                default="Spannungskurve",
                required=True,
                label_visibility="collapsed",
                key="mr_det_chart_pill",
            )
            if chart_pick == "5-Saeulen-Radar":
                cats = ["Spannung", "Leg-Intensitaet", "Niveau", "Highlights", "Prestige"]
                vals = [
                    fr["pillar_suspense"],
                    fr["pillar_leg_drama"],
                    fr["pillar_quality"],
                    fr["pillar_highlights"],
                    fr["pillar_prestige"],
                ]
                fig_rad = go.Figure()
                fig_rad.add_trace(
                    go.Scatterpolar(
                        r=vals + [vals[0]],
                        theta=cats + [cats[0]],
                        fill="toself",
                        line={"color": "#38BDF8", "width": 2.4},
                        fillcolor="rgba(56, 189, 248, 0.20)",
                    )
                )
                fig_rad.update_layout(
                    polar={
                        "bgcolor": "rgba(6, 10, 21, 0.72)",
                        "radialaxis": {"visible": True, "range": [0, 100], "gridcolor": "rgba(96, 165, 250, 0.16)"},
                        "angularaxis": {"gridcolor": "rgba(96, 165, 250, 0.16)"},
                    },
                    margin={"l": 24, "r": 24, "t": 16, "b": 16},
                )
                st.plotly_chart(style_fig(fig_rad, height=285), width="stretch")
            else:
                df_leg_curve = query_pl(
                    ctx.con,
                    """
                    WITH tl AS (
                        SELECT
                            l.leg_number,
                            l.darts_thrown_winner,
                            CASE WHEN l.winner_id = m.player1_id THEN m.player1_name ELSE m.player2_name END AS leg_winner,
                            SUM(CASE WHEN l.winner_id = m.player1_id THEN 1 ELSE 0 END)
                                OVER (ORDER BY l.leg_number ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW) AS p1_legs,
                            SUM(CASE WHEN l.winner_id = m.player2_id THEN 1 ELSE 0 END)
                                OVER (ORDER BY l.leg_number ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW) AS p2_legs,
                            GREATEST(m.player1_legs, m.player2_legs) AS target_legs
                        FROM legs l
                        JOIN matches m ON l.match_id = m.match_id
                        WHERE l.match_id = ?
                        ORDER BY l.leg_number
                    )
                    SELECT
                        leg_number,
                        leg_winner,
                        darts_thrown_winner,
                        CAST(p1_legs AS VARCHAR) || ':' || CAST(p2_legs AS VARCHAR) AS score_str,
                        ROUND(
                            100.0 / (
                                1.0 + EXP(
                                    -1.35 * (p1_legs - p2_legs)
                                    / SQRT(GREATEST(1.0, target_legs * 2.0 - (p1_legs + p2_legs)))
                                )
                            ),
                            1
                        ) AS p1_win_prob_pct
                    FROM tl
                    """,
                    [fr["match_id"]],
                )
                if len(df_leg_curve) > 0:
                    fig_wp = px.line(
                        df_leg_curve.to_pandas(),
                        x="leg_number",
                        y="p1_win_prob_pct",
                        markers=True,
                        labels={"leg_number": "Leg", "p1_win_prob_pct": f"Win-Prob {fr['player1_name']} (%)"},
                        hover_data=["score_str", "leg_winner", "darts_thrown_winner"],
                    )
                    fig_wp.update_traces(line={"color": "#38BDF8", "width": 2.4}, marker={"size": 6})
                    fig_wp.add_hline(y=50, line_dash="dash", line_color="#64748B")
                    fig_wp.update_yaxes(range=[0, 100])
                    st.plotly_chart(style_fig(fig_wp, height=285), width="stretch")
                else:
                    st.info("Keine Leg-Verlaufsdaten fuer dieses Spiel verfuegbar.")

    # =========================================================================
    # SUBVIEW 2: TOP-20 & ARCHETYPEN (SIDE-BY-SIDE)
    # =========================================================================
    elif subview == "Top-20 & Archetypen":
        render_subview_header(
            f"MEQS 0–100 • {chosen_model_label}",
            "Top-20 Match-Bestenliste & Match-Archetypen-Matrix",
            "Links die 20 hoechstbewerteten Spiele, rechts Niveau & Crescendo (X) gegen Spannung & Drama (Y).",
            """
            **Berechnung der 4 Score-Modelle & der Quadranten-Matrix:**
            - **5-Saeulen Hybrid (Default):** `35 % Spannung + 20 % Leg-Intensitaet + 20 % Spielniveau & Crescendo + 10 % Highlights + 15 % Prestige` (Prestige im `Match-Filter` von `0–30 %` einstellbar).
            - **Pure On-Board (0 % Prestige):** Gewichtet ausschliesslich die 4 spielerischen Saeulen am Board (Turnier & Runde zaehlen 0 %).
            - **Drama / Krimi-GEI:** Fokussiert stark auf Matchdarts, GEI-Win-Prob-Swings, Dual-Double-Legs & Deciding Legs.
            - **Multiplikativer Gatekeeper:** `sqrt(Spielniveau * Spannung)` — bestraft einseitige Blowouts und schwaechere Krimis staerker.
            - **Quadranten-Achsen (rechts):** `X = Spielniveau & Crescendo`, `Y = 0.65 * Spannung + 0.35 * Leg-Intensitaet`. Rechts oben (`> 55 / > 55`) liegen echte **All-Time Classics**.
            """,
        )
        if len(df_mrank) == 0:
            st.info("Keine Spiele fuer diese Filterkombination gefunden.")
            return

        c_l, c_r = st.columns([1.12, 1.0], gap="medium")
        with c_l:
            df_top = df_mrank.sort(active_score_col, descending=True).head(18).with_columns(
                (pl.col("tournament") + " • " + pl.col("match_label")).alias("display_match")
            )
            fig_lead = px.bar(
                df_top.to_pandas(),
                x=active_score_col,
                y="display_match",
                orientation="h",
                color="tournament_tier",
                color_discrete_map={"Major": "#38BDF8", "European Tour": "#10B981", "ProTour / Floor": "#64748B"},
                text=active_score_col,
                title=f"Top 18 Spiele ({chosen_model_label})",
                labels={active_score_col: "Score", "display_match": "", "tournament_tier": "Tier"},
                hover_data=["player1_avg", "player2_avg", "both_had_match_darts", "clutch_ton_checkouts"],
            )
            fig_lead.update_layout(yaxis={"categoryorder": "total ascending"})
            st.plotly_chart(style_fig(fig_lead, height=ctx.chart_h_tall), width="stretch")

        with c_r:
            df_quad = df_mrank.head(120).with_columns(
                (0.65 * pl.col("pillar_suspense") + 0.35 * pl.col("pillar_leg_drama")).round(1).alias("combined_drama")
            )
            fig_quad = px.scatter(
                df_quad.to_pandas(),
                x="pillar_quality",
                y="combined_drama",
                size=active_score_col,
                color="tournament_tier",
                color_discrete_map={"Major": "#38BDF8", "European Tour": "#10B981", "ProTour / Floor": "#64748B"},
                hover_name="match_label",
                title="Niveau & Crescendo (X) vs. Spannung & Drama (Y)",
                labels={"pillar_quality": "Niveau & Crescendo", "combined_drama": "Spannung & Drama", "tournament_tier": "Tier"},
                hover_data=["tournament", "stage", "player1_avg", "player2_avg", active_score_col],
            )
            fig_quad.add_vline(x=55, line_dash="dash", line_color="#475569")
            fig_quad.add_hline(y=55, line_dash="dash", line_color="#475569")
            st.plotly_chart(style_fig(fig_quad, height=ctx.chart_h_tall), width="stretch")

    # =========================================================================
    # SUBVIEW 3: TV SCHNELL-RECHNER & EXPORT
    # =========================================================================
    else:
        render_subview_header(
            "MEQS Schnell-Rechner",
            "Gerade beendetes TV-Spiel sofort bewerten",
            "Eckdaten eines laufenden oder gerade beendeten TV-Spiels eingeben und sofort den 5-Saeulen-Score erhalten.",
            """
            **Berechnung im TV Schnell-Rechner (`0–100`):**
            `Score = 42 % Spannung + 30 % Spielniveau + 13 % Highlights + 15 % Prestige`
            - **Spannung:** Ergebnis-Enge (`1 - (Sieger - Verlierer - 1) / (Sieger - 1)`), Decider-Bonus (`+16`), beide hatten Matchdarts (`+26`).
            - **Spielniveau:** Parity-Average `0.6 * min(Avg1, Avg2) + 0.4 * max(Avg1, Avg2)` (skaliert ab 83 Avg) + 180er-Bonus.
            - **Highlights:** 9-Darter (`+55`) + `100+`-Checkouts (`+12` je Checkout, max. 45).
            - **Prestige:** Turnier-Basis (`WM 65`, `PL 54`, `Major 52`, `ET 35`, `Floor 14`) + Runden-Bonus (`Finale +35` bis `Last 64 +4`).
            """,
        )
        with st.container(border=True):
            q1, q2, q3, q4 = st.columns(4)
            with q1:
                qm_tour = st.selectbox(
                    "Turnier",
                    ["World Championship", "Premier League", "Major (sonstige)", "European Tour", "ProTour / Floor"],
                    index=0,
                    key="qm_tour_v2",
                )
                qm_stage = st.selectbox(
                    "Runde",
                    ["Final", "Semi-Final", "Quarter-Final", "Last 16", "Last 32", "Last 64"],
                    index=4,
                    key="qm_stage_v2",
                )
            with q2:
                qm_p1 = st.text_input("Spieler 1", value="Jermaine Wattimena", key="qm_p1_v2")
                qm_p2 = st.text_input("Spieler 2", value="Adam Gawlas", key="qm_p2_v2")
            with q3:
                qm_s1 = st.number_input("Saetze/Legs Spieler 1", 0, 30, 4, key="qm_s1_v2")
                qm_s2 = st.number_input("Saetze/Legs Spieler 2", 0, 30, 2, key="qm_s2_v2")
                qm_avg1 = st.number_input("Avg Spieler 1", 60.0, 125.0, 93.5, 0.1, key="qm_a1_v2")
                qm_avg2 = st.number_input("Avg Spieler 2", 60.0, 125.0, 90.8, 0.1, key="qm_a2_v2")
            with q4:
                qm_both_md = st.checkbox("Beide hatten Matchdarts?", value=False, key="qm_bmd_v2")
                qm_tons = st.number_input("100+ Checkouts gesamt", 0, 15, 2, key="qm_tons_v2")
                qm_180s = st.number_input("180er gesamt", 0, 45, 9, key="qm_180_v2")
                qm_9d = st.checkbox("9-Darter im Match?", value=False, key="qm_9d_v2")

        w_s, l_s = max(qm_s1, qm_s2), min(qm_s1, qm_s2)
        closeness_q = max(0.0, min(1.0, 1.0 - (w_s - l_s - 1) / max(1.0, w_s - 1)))
        p_susp = min(100.0, 42.0 * (closeness_q**1.5) + (16.0 if (w_s - l_s) == 1 else 0.0) + (26.0 if qm_both_md else 0.0) + 14.0 * closeness_q)
        p_avg = 0.6 * min(qm_avg1, qm_avg2) + 0.4 * max(qm_avg1, qm_avg2)
        p_qual = min(100.0, max(0.0, (p_avg - 83.0) / 19.5 * 80.0 + min(20.0, qm_180s * 1.4)))
        p_high = min(100.0, (55.0 if qm_9d else 0.0) + min(45.0, qm_tons * 12.0))
        tour_pts = {"World Championship": 65.0, "Premier League": 54.0, "Major (sonstige)": 52.0, "European Tour": 35.0, "ProTour / Floor": 14.0}[qm_tour]
        stage_pts = {"Final": 35.0, "Semi-Final": 27.0, "Quarter-Final": 20.0, "Last 16": 14.0, "Last 32": 8.0, "Last 64": 4.0}[qm_stage]
        p_pres = min(100.0, tour_pts + stage_pts)
        q_score = round(0.42 * p_susp + 0.30 * p_qual + 0.13 * p_high + 0.15 * p_pres, 1)

        r1, r2, r3, r4, r5 = st.columns(5)
        r1.metric(f"{qm_p1} {qm_s1}:{qm_s2} {qm_p2}", f"{q_score:.1f} / 100")
        r2.metric("Spannung", f"{p_susp:.1f}")
        r3.metric("Spielniveau", f"{p_qual:.1f}")
        r4.metric("Highlights", f"{p_high:.1f}")
        r5.metric("Prestige", f"{p_pres:.1f}")
