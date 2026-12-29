"""Ebene 2: Gegner-Impact, Level-Scaling, Druck-Swing, Punish, Finish-Uebergang & Momentum."""

from __future__ import annotations

import plotly.express as px
import polars as pl
import streamlit as st

from darts_stats.metrics.bonus_metrics import bounce_back_tilt_index
from darts_stats.metrics.functional_double import functional_double_rate
from darts_stats.metrics.level_scaling import (
    performance_by_opponent_avg,
    performance_by_opponent_rank,
    performance_vs_pit_top_n,
    real_pdc_woe_by_opponent_rank,
)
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
from darts_stats.ui.context import DashboardContext
from darts_stats.ui.theme import render_subview_header, style_fig


def render_opponent_pressure(ctx: DashboardContext) -> None:
    """Buendelt alle psychologischen & Gegner-abhaengigen Metriken in 5 sauberen Zero-Scroll Sub-Views."""
    subview = st.pills(
        "Gegner & Druck Ansicht",
        options=[
            "Gegner-Effekt",
            "Level-Scaling",
            "Druck-Swing & Functional",
            "Punish (Doppelfehler)",
            "Finish-Uebergang",
            "Gegner-Aufnahmen & Tilt",
        ],
        default="Gegner-Effekt",
        required=True,
        label_visibility="collapsed",
        key="op_subview_pill",
    )

    # =========================================================================
    # 1) GEGNER OVER-/UNDERPERFORMANCE (AVERAGE & CHECKOUT)
    # =========================================================================
    if subview == "Gegner-Effekt":
        render_subview_header(
            "Stufe 1 • Gegner-Impact ohne Selbst-Leakage",
            "Gegner Over-/Underperformance gegen Spieler A",
            "Wie stark weichen Average und Checkout-Quote der Gegner gegen Spieler A von ihrem eigenen Jahresschnitt ab?",
            """
            **Berechnung ohne Selbst-Leakage (gewichtet nach Legs bzw. Doppel-Darts):**
            Fuer jedes Match von Spieler A gegen Gegner B wird B's Leistung gegen A mit B's eigenem Schnitt aus *allen anderen Spielen* verglichen:
            - **Absolute Abweichung (Default):** `Gegner-Avg gegen A minus Gegner-Jahres-Avg` (in Punkten) bzw. `Gegner-Doppelquote gegen A minus Gegner-Jahres-Doppelquote` (in pp).
            - **Relative Abweichung (%):** `(Gegner-Wert gegen A / Gegner-Baseline - 1) * 100`.
            - **Interpretation:** **Negativ (gruen)** = Gegner spielt schwaecher als normal gegen A; **Positiv (rot)** = Gegner laeuft gegen A heiss.
            """,
        )
        df_opp = ctx.filter_players(
            opponent_over_underperformance(
                ctx.con,
                min_matches=ctx.min_matches,
                tournament_scope=ctx.tournament_scope,
                max_opp_rank=ctx.max_opp_rank,
            )
        )
        if len(df_opp) == 0:
            st.info("Keine Daten fuer diese Filterkombination.")
            return

        c_m1, c_m2 = st.columns([1.8, 1.4])
        with c_m1:
            mode = st.radio(
                "Darstellung:",
                options=["Absolute Abweichung (Punkte / pp)", "Relative Abweichung (%)"],
                index=0,
                horizontal=True,
                key="opp_mode_v2",
            )
        with c_m2:
            layout_opt = st.radio(
                "Ansicht:",
                options=["Average & Checkout (Side-by-Side)", "Kombi-Matrix (Scatter)"],
                index=0,
                horizontal=True,
                key="opp_layout_v2",
            )

        df_p = df_opp.with_columns(
            [
                ((pl.col("over_under_quotient") - 1.0) * 100.0).round(2).alias("avg_rel_delta_pct"),
                ((pl.col("opp_dbl_quotient") - 1.0) * 100.0).round(2).alias("dbl_rel_delta_pct"),
            ]
        )
        is_abs = mode.startswith("Absolute")
        avg_col = "avg_delta_pts" if is_abs else "avg_rel_delta_pct"
        dbl_col = "opp_dbl_delta_pp" if is_abs else "dbl_rel_delta_pct"
        avg_lbl = "Gegner-Avg Abweichung (Pkt)" if is_abs else "Gegner-Avg Abweichung (%)"
        dbl_lbl = "Gegner-Checkout Abweichung (pp)" if is_abs else "Gegner-Checkout Abweichung (%)"

        if layout_opt.startswith("Average"):
            c_l, c_r = st.columns(2, gap="medium")
            with c_l:
                fig_a = px.bar(
                    df_p.sort(avg_col).head(18).to_pandas(),
                    x=avg_col,
                    y="player_name",
                    orientation="h",
                    color="over_under_quotient",
                    color_continuous_scale=[[0, "#10B981"], [0.5, "#334155"], [1, "#F43F5E"]],
                    color_continuous_midpoint=1.0,
                    text=avg_col,
                    title=f"Gegner-Average vs. Baseline ({'Absolut' if is_abs else 'Relativ'})",
                    labels={avg_col: avg_lbl, "player_name": ""},
                    hover_data=["world_rank", "opp_avg_vs_player", "opp_baseline_avg", "over_under_quotient", "matches_played"],
                )
                fig_a.add_vline(x=0, line_dash="dash", line_color="#64748B")
                fig_a.update_layout(yaxis={"categoryorder": "total descending"})
                st.plotly_chart(style_fig(fig_a, height=ctx.chart_h_tall), width="stretch")

            with c_r:
                fig_d = px.bar(
                    df_p.sort(dbl_col).head(18).to_pandas(),
                    x=dbl_col,
                    y="player_name",
                    orientation="h",
                    color="opp_dbl_quotient",
                    color_continuous_scale=[[0, "#10B981"], [0.5, "#334155"], [1, "#F43F5E"]],
                    color_continuous_midpoint=1.0,
                    text=dbl_col,
                    title=f"Gegner-Checkout vs. Baseline ({'Absolut' if is_abs else 'Relativ'})",
                    labels={dbl_col: dbl_lbl, "player_name": ""},
                    hover_data=["world_rank", "opp_dbl_pct_vs_player", "opp_baseline_dbl_pct", "opp_dbl_quotient", "matches_played"],
                )
                fig_d.add_vline(x=0, line_dash="dash", line_color="#64748B")
                fig_d.update_layout(yaxis={"categoryorder": "total descending"})
                st.plotly_chart(style_fig(fig_d, height=ctx.chart_h_tall), width="stretch")
        else:
            fig_sc = px.scatter(
                df_p.to_pandas(),
                x=avg_col,
                y=dbl_col,
                size="matches_played",
                color="over_under_quotient",
                color_continuous_scale="Blues_r",
                text="player_name",
                hover_name="player_name",
                title="Kombi-Matrix: Gegner-Average vs. Gegner-Checkout-Abweichung",
                labels={avg_col: avg_lbl, dbl_col: dbl_lbl},
                hover_data=["world_rank", "matches_played", "opp_avg_vs_player", "opp_dbl_pct_vs_player"],
            )
            fig_sc.update_traces(textposition="top center", textfont={"size": 10.5, "color": "#E2E8F0"})
            fig_sc.add_vline(x=0, line_dash="dash", line_color="#475569")
            fig_sc.add_hline(y=0, line_dash="dash", line_color="#475569")
            st.plotly_chart(style_fig(fig_sc, height=ctx.chart_h_tall), width="stretch")

    # =========================================================================
    # 2) LEVEL-SCALING (NACH GEGNER-RANG, GEGNER-AVG & ECHTER PDC TV WOE)
    # =========================================================================
    elif subview == "Level-Scaling":
        render_subview_header(
            "Point-in-Time Weltrangliste (ASOF JOIN) • Adaptivitaet",
            "Level-Scaling: Average-Drop oder -Anstieg gegen Point-in-Time Top N",
            "Vergleicht den eigenen Average (und Doppelquote) gegen frei waehlbare Top-N-Gegner am Spieltag mit dem sonstigen Schnitt.",
            """
            **Berechnung der Level-Scaling-Metriken:**
            - **Point-in-Time Top N (Drop / Anstieg):** Per `ASOF LEFT JOIN` auf `open_order_of_merit` (`month_end <= match_date`) wird fuer jedes Spiel exakt die **damalige Weltranglisten-Position des Gegners am Spieltag** bestimmt (nicht die Jahresend-Position!).
              - `Avg gegen Top N`: Leg-gewichteter eigener 3-Dart-Average in allen Spielen mit `opp_pit_rank <= N`.
              - `Sonstiger Avg (> Top N)`: Leg-gewichteter eigener Average in allen uebrigen Spielen (`opp_pit_rank > N`).
              - **Drop / Anstieg:** `Avg gegen Top N minus Sonstiger Avg` (oder optional minus `Gesamt-Avg`). Positiv (blau/gruen) = steigert sich gegen Top N; negativ (rot) = Average-Drop!
            - **Rang-Stufen-Heatmap:** Eigener Average/Doppelquote ueber die Gegner-Stufen `Top 8`, `9–16`, `17–32`.
            - **Pace-Coupling (`r`):** Pearson-Korrelation zwischen eigenem Match-Average und Gegner-Match-Average (`r > 0` = Mitzieher).
            - **Echte PDC TV WoE:** `tatsaechliche Siegquote minus Vorab-Erwartung` gegen Top-8-Gegner aus 8.841 echten TV-Spielen.
            """,
        )
        c_sw, c_opt = st.columns([4.4, 1.3], vertical_alignment="center")
        with c_sw:
            lvl_tab = st.radio(
                "Analyse-Typ:",
                options=[
                    "Point-in-Time Top N (Drop / Anstieg)",
                    "Rang-Stufen-Heatmap",
                    "Pace-Coupling (Gegner-Avg)",
                    "Echte PDC TV WoE vs. Top 8",
                ],
                horizontal=True,
                key="lvl_tab_v2",
            )

        if lvl_tab.startswith("Point-in-Time"):
            c_p1, c_p2 = st.columns([3.8, 1.9], vertical_alignment="center")
            with c_p1:
                preset_map = {"Top 8": 8, "Top 10": 10, "Top 16": 16, "Top 20": 20, "Top 32": 32, "Eigener Rang": 0}
                pit_preset = st.pills(
                    "Gegner-Rangliste (am Spieltag)",
                    options=list(preset_map.keys()),
                    default="Top 16",
                    required=True,
                    label_visibility="collapsed",
                    key="lvl_pit_preset",
                )
            with c_opt, st.popover("Top-N Optionen", width="stretch"):
                custom_n = st.slider("Frei waehlbares Top N (Rang <=):", 1, 64, 10, 1, key="lvl_pit_custom_n")
                pit_ref = st.radio(
                    "Vergleichs-Referenz:",
                    options=["vs. Sonstiger Avg (> Top N)", "vs. Gesamt-Avg (alle Spiele)"],
                    index=0,
                    key="lvl_pit_ref",
                )
                pit_min_top = st.slider("Min. Spiele gegen Top N:", 1, 15, 2, 1, key="lvl_pit_min_top")
                pit_min_rest = st.slider("Min. sonstige Spiele (> Top N):", 1, 15, 2, 1, key="lvl_pit_min_rest")
            with c_p2:
                pit_metric = st.radio("Kennzahl:", ["3-Dart-Average (Pkt)", "Doppelquote (pp)"], horizontal=True, key="lvl_pit_metric")

            eff_top_n = custom_n if preset_map[pit_preset] == 0 else preset_map[pit_preset]
            df_pit_raw = performance_vs_pit_top_n(
                ctx.con,
                top_n=eff_top_n,
                tournament_scope=ctx.tournament_scope,
                year=ctx.selected_season,
                min_matches_top_n=int(pit_min_top),
                min_matches_rest=int(pit_min_rest),
            )
            df_pit = ctx.filter_players(df_pit_raw)

            if len(df_pit) == 0:
                st.info(f"Zu wenige Spieler mit genuegend Spielen gegen Point-in-Time Top {eff_top_n} und Rest (Min.-Spiele in 'Top-N Optionen' senken).")
                return

            is_avg_m = pit_metric.startswith("3-Dart")
            is_vs_rest = pit_ref.startswith("vs. Sonstiger")
            if is_avg_m:
                d_col = "avg_delta_vs_rest" if is_vs_rest else "avg_delta_vs_overall"
                x_col = "avg_vs_rest" if is_vs_rest else "overall_avg"
                y_col = "avg_vs_top_n"
                unit_lbl = "Avg-Delta (Punkte)"
                x_lbl = f"Sonstiger Avg (Gegner > Top {eff_top_n})" if is_vs_rest else "Eigener Gesamt-Avg"
                y_lbl = f"Eigener Avg gegen PIT Top {eff_top_n}"
            else:
                d_col = "dbl_delta_vs_rest_pp" if is_vs_rest else "dbl_delta_vs_overall_pp"
                x_col = "dbl_vs_rest_pct" if is_vs_rest else "overall_dbl_pct"
                y_col = "dbl_vs_top_n_pct"
                unit_lbl = "Doppel-Delta (pp)"
                x_lbl = f"Sonstige Doppel % (Gegner > Top {eff_top_n})" if is_vs_rest else "Eigene Gesamt-Doppel %"
                y_lbl = f"Eigene Doppel % gegen PIT Top {eff_top_n}"

            df_pit_sorted = df_pit.sort(d_col, descending=True)

            c_l, c_r = st.columns([1.12, 1.05], gap="medium")
            with c_l:
                fig_pd = px.bar(
                    df_pit_sorted.head(20).to_pandas(),
                    x=d_col,
                    y="player_name",
                    orientation="h",
                    color=d_col,
                    color_continuous_scale=[[0, "#F43F5E"], [0.5, "#334155"], [1, "#10B981"]],
                    color_continuous_midpoint=0.0,
                    text=d_col,
                    title=f"Anstieg / Drop gegen Point-in-Time Top {eff_top_n} ({'vs. Sonstige' if is_vs_rest else 'vs. Gesamt'})",
                    labels={d_col: unit_lbl, "player_name": ""},
                    hover_data=[
                        "avg_vs_top_n",
                        "avg_vs_rest",
                        "overall_avg",
                        "matches_vs_top_n",
                        "matches_vs_rest",
                        "avg_opp_pit_rank_top_n",
                        "win_pct_vs_top_n",
                    ],
                )
                fig_pd.add_vline(x=0, line_dash="dash", line_color="#64748B")
                fig_pd.update_layout(yaxis={"categoryorder": "total ascending"}, coloraxis_showscale=False)
                st.plotly_chart(style_fig(fig_pd, height=ctx.chart_h), width="stretch")

            with c_r:
                r_pit_view = st.pills(
                    "Rechte PIT-Ansicht",
                    options=["Diagonale (Sonstige vs. Top N)", "Detail-Tabelle"],
                    default="Diagonale (Sonstige vs. Top N)",
                    required=True,
                    label_visibility="collapsed",
                    key="lvl_pit_r_pill",
                )
                if r_pit_view.startswith("Diagonale"):
                    fig_psc = px.scatter(
                        df_pit_sorted.to_pandas(),
                        x=x_col,
                        y=y_col,
                        size="matches_vs_top_n",
                        color=d_col,
                        color_continuous_scale=[[0, "#F43F5E"], [0.5, "#94A3B8"], [1, "#10B981"]],
                        color_continuous_midpoint=0.0,
                        text="player_name",
                        hover_name="player_name",
                        title=f"Sonstige Leistung (X) vs. gegen PIT Top {eff_top_n} (Y)",
                        labels={x_col: x_lbl, y_col: y_lbl},
                        hover_data=["matches_vs_top_n", "matches_vs_rest", "avg_opp_pit_rank_top_n", "win_pct_vs_top_n"],
                    )
                    fig_psc.update_traces(textposition="top center", textfont={"size": 10, "color": "#E2E8F0"})
                    lo_v = float(min(df_pit_sorted[x_col].min(), df_pit_sorted[y_col].min())) - 1.0
                    hi_v = float(max(df_pit_sorted[x_col].max(), df_pit_sorted[y_col].max())) + 1.0
                    fig_psc.add_shape(
                        type="line",
                        x0=lo_v,
                        y0=lo_v,
                        x1=hi_v,
                        y1=hi_v,
                        line={"color": "rgba(148,163,184,0.40)", "dash": "dash"},
                    )
                    fig_psc.update_layout(coloraxis_showscale=False)
                    st.plotly_chart(style_fig(fig_psc, height=ctx.chart_h - 38), width="stretch")
                else:
                    st.dataframe(
                        df_pit_sorted.with_row_index("#", offset=1)
                        .select(
                            [
                                "#",
                                pl.col("player_name").alias("Spieler"),
                                pl.col(d_col).alias("Delta"),
                                pl.col("avg_vs_top_n").alias(f"Avg Top {eff_top_n}"),
                                pl.col("avg_vs_rest").alias("Avg Rest"),
                                pl.col("dbl_delta_vs_rest_pp").alias("Dbl-Delta"),
                                pl.col("matches_vs_top_n").alias(f"Sp. Top {eff_top_n}"),
                                pl.col("matches_vs_rest").alias("Sp. Rest"),
                                pl.col("win_pct_vs_top_n").alias("Win% Top N"),
                            ]
                        )
                        .to_pandas(),
                        width="stretch",
                        hide_index=True,
                        height=ctx.chart_h - 38,
                    )

        elif lvl_tab.startswith("Rang-Stufen"):
            with c_opt:
                lvl_m = st.radio("Kennzahl:", ["Average", "Doppel %"], horizontal=True, key="lvl_metric_v2")
            df_bk_raw, df_sum_raw = performance_by_opponent_rank(
                ctx.con, tournament_scope=ctx.tournament_scope, min_matches_total=max(4, ctx.min_matches)
            )
            df_sum = ctx.filter_players(df_sum_raw)
            df_bk = ctx.filter_players(df_bk_raw)
            if len(df_sum) == 0:
                st.info("Zu wenige Spiele ueber verschiedene Ranglisten-Stufen.")
                return
            is_avg = lvl_m == "Average"
            d_col = "top8_vs_lower_avg_delta" if is_avg else "top8_vs_lower_dbl_delta_pp"
            b_col = "own_avg" if is_avg else "own_dbl_pct"

            c_l, c_r = st.columns([1.1, 1.0], gap="medium")
            with c_l:
                fig_d = px.bar(
                    df_sum.sort(d_col, descending=True).head(18).to_pandas(),
                    x=d_col,
                    y="player_name",
                    orientation="h",
                    color=d_col,
                    color_continuous_scale=[[0, "#F43F5E"], [0.5, "#334155"], [1, "#38BDF8"]],
                    color_continuous_midpoint=0.0,
                    text=d_col,
                    title=f"Eigener {lvl_m}: Gegen Top 8 minus Rang 17–32",
                    labels={d_col: "Delta vs. Top 8", "player_name": ""},
                )
                fig_d.add_vline(x=0, line_dash="dash", line_color="#64748B")
                fig_d.update_layout(yaxis={"categoryorder": "total ascending"})
                st.plotly_chart(style_fig(fig_d, height=ctx.chart_h_tall), width="stretch")

            with c_r:
                if len(df_bk) > 0:
                    piv = df_bk.pivot(on="opp_rank_tier", index="player_name", values=b_col).to_pandas().set_index("player_name")
                    piv = piv.reindex(sorted(piv.columns), axis=1)
                    fig_hm = px.imshow(piv, text_auto=".1f", color_continuous_scale="Blues", aspect="auto", title=f"Heatmap: {lvl_m} je Gegner-Stufe")
                    st.plotly_chart(style_fig(fig_hm, height=ctx.chart_h_tall), width="stretch")

        elif lvl_tab.startswith("Pace-Coupling"):
            with c_opt, st.popover("Schwellenwerte", width="stretch"):
                hot_th = st.slider("Heisser Gegner (>=", 93.0, 101.0, 96.0, 0.5, key="hot_th_v2")
                cold_th = st.slider("Kalter Gegner (<", 85.0, 93.0, 90.0, 0.5, key="cold_th_v2")
            df_pa = ctx.filter_players(
                performance_by_opponent_avg(
                    ctx.con,
                    hot_threshold=hot_th,
                    cold_threshold=cold_th,
                    tournament_scope=ctx.tournament_scope,
                    max_opp_rank=ctx.max_opp_rank,
                    min_matches=max(4, ctx.min_matches),
                )
            )
            if len(df_pa) == 0:
                st.info("Keine ausreichenden Spiele in beiden Gegner-Average-Zonen.")
                return
            c_l, c_r = st.columns(2, gap="medium")
            with c_l:
                fig_h = px.bar(
                    df_pa.head(18).to_pandas(),
                    x="hot_vs_cold_avg_delta",
                    y="player_name",
                    orientation="h",
                    color="hot_vs_cold_avg_delta",
                    color_continuous_scale=[[0, "#F43F5E"], [0.5, "#334155"], [1, "#10B981"]],
                    color_continuous_midpoint=0.0,
                    text="hot_vs_cold_avg_delta",
                    title=f"Eigener Avg: Gegner >= {hot_th:.0f} vs. < {cold_th:.0f}",
                    labels={"hot_vs_cold_avg_delta": "Avg-Delta", "player_name": ""},
                )
                fig_h.add_vline(x=0, line_dash="dash", line_color="#64748B")
                fig_h.update_layout(yaxis={"categoryorder": "total ascending"})
                st.plotly_chart(style_fig(fig_h, height=ctx.chart_h_tall), width="stretch")
            with c_r:
                fig_c = px.scatter(
                    df_pa.to_pandas(),
                    x="pace_coupling_corr",
                    y="hot_vs_cold_avg_delta",
                    size="matches_played",
                    color="overall_own_avg",
                    color_continuous_scale="Blues",
                    text="player_name",
                    hover_name="player_name",
                    title="Pace-Coupling r(Eigener Avg, Gegner Avg) vs. Hot-Delta",
                    labels={"pace_coupling_corr": "Korrelation r", "hot_vs_cold_avg_delta": "Hot-vs-Cold Delta"},
                )
                fig_c.update_traces(textposition="top center", textfont={"size": 10, "color": "#E2E8F0"})
                fig_c.add_vline(x=0, line_dash="dash", line_color="#475569")
                fig_c.add_hline(y=0, line_dash="dash", line_color="#475569")
                st.plotly_chart(style_fig(fig_c, height=ctx.chart_h_tall), width="stretch")
        else:
            df_rw = real_pdc_woe_by_opponent_rank(ctx.con, start_year=2023, min_tv_matches=10)
            if ctx.max_display_rank is not None:
                df_rw = df_rw.filter(pl.col("world_rank") <= ctx.max_display_rank)
            if ctx.selected_players:
                df_rw = df_rw.filter(pl.col("name").is_in(ctx.selected_players))
            if len(df_rw) > 0:
                fig_rw = px.bar(
                    df_rw.head(20).to_pandas(),
                    x="woe_vs_top8_pct",
                    y="name",
                    orientation="h",
                    color="big_game_elevation_woe_pp",
                    color_continuous_scale=[[0, "#F43F5E"], [0.5, "#334155"], [1, "#38BDF8"]],
                    color_continuous_midpoint=0.0,
                    text="woe_vs_top8_pct",
                    title="Echte PDC-TV-Daten: Wins Over Expected (%) gegen Top-8-Gegner",
                    labels={"woe_vs_top8_pct": "TV WoE vs. Top 8 (%)", "name": "", "big_game_elevation_woe_pp": "Elevation"},
                )
                fig_rw.add_vline(x=0, line_dash="dash", line_color="#64748B")
                fig_rw.update_layout(yaxis={"categoryorder": "total ascending"})
                st.plotly_chart(style_fig(fig_rw, height=ctx.chart_h_tall), width="stretch")

    # =========================================================================
    # 3) DRUCK-SWING & FUNCTIONAL DOUBLE
    # =========================================================================
    elif subview == "Druck-Swing & Functional":
        render_subview_header(
            "Stufe 2 • Druck-Resilienz & Abschluss-Effizienz",
            "Pressure Swing (Unter Druck vs. Ohne Druck) & Functional Double",
            "Misst, wer seine Functional Doppelquote unter Gegnerdruck steigert — und wer unter Druck einbricht.",
            """
            **Berechnung (Stufe 2 Visit-Telemetrie):**
            - **Functional Doppelquote (%):** `Checkouts / Aufnahmen mit >= 1 Doppel-Dart * 100` (zaehlt Leg-Gewinn pro Aufnahme statt Treffer pro Dart).
            - **Klassische Doppelquote (%):** `Checkouts / gesamt geworfene Doppel-Darts * 100`.
            - **Pressure Swing (pp):** `Functional Double % (gewaehlte Druck-Stufe)` minus `Functional Double % (Ohne Druck: Gegner > 170)`. Positiv = staerker unter Druck; negativ = Einbruch unter Druck.
            """,
        )
        p_modes = {
            "Gegner < 60": "opp_lt_60",
            "Gegner < 100": "opp_lt_100",
            "Gegner 1-Dart-Finish": "opp_1dart",
            "Deciding Leg": "deciding_leg",
        }
        c_p1, c_p2 = st.columns([2.2, 1.3])
        with c_p1:
            p_lbl = st.radio("Druck-Definition:", list(p_modes.keys()), horizontal=True, key="pr_mode_v2")
        with c_p2:
            r_view = st.radio("Rechtes Panel:", ["5-Stufen Heatmap", "Functional vs. Klassisch"], horizontal=True, key="pr_rview_v2")

        df_pr = ctx.filter_players(
            pressure_checkout_summary(
                ctx.con,
                min_pressure_visits=max(3, ctx.min_matches),
                tournament_scope=ctx.tournament_scope,
                max_opp_rank=ctx.max_opp_rank,
                min_matches=ctx.min_matches,
                pressure_mode=p_modes[p_lbl],
            )
        )
        if len(df_pr) == 0:
            st.info("Zu wenige Druck-Aufnahmen fuer die aktuellen Filter.")
            return

        c_l, c_r = st.columns([1.05, 1.05], gap="medium")
        with c_l:
            fig_sw = px.bar(
                df_pr.head(18).to_pandas(),
                x="pressure_swing_pp",
                y="player_name",
                orientation="h",
                color="pressure_swing_pp",
                color_continuous_scale=[[0, "#F43F5E"], [0.5, "#334155"], [1, "#38BDF8"]],
                color_continuous_midpoint=0.0,
                text="pressure_swing_pp",
                title=f"Pressure Swing ({p_lbl} vs. Gegner > 170)",
                labels={"pressure_swing_pp": "Delta Checkout (pp)", "player_name": ""},
            )
            fig_sw.add_vline(x=0, line_dash="dash", line_color="#64748B")
            fig_sw.update_layout(yaxis={"categoryorder": "total ascending"})
            st.plotly_chart(style_fig(fig_sw, height=ctx.chart_h_tall), width="stretch")

        with c_r:
            if r_view == "5-Stufen Heatmap":
                df_pb = ctx.filter_players(
                    pressure_checkout_buckets(
                        ctx.con,
                        min_visits_per_bucket=3,
                        tournament_scope=ctx.tournament_scope,
                        max_opp_rank=ctx.max_opp_rank,
                    )
                )
                if len(df_pb) > 0:
                    piv = df_pb.pivot(on="pressure_bucket", index="player_name", values="functional_double_pct").to_pandas().set_index("player_name")
                    piv = piv.reindex(sorted(piv.columns), axis=1)
                    fig_hm = px.imshow(piv, text_auto=".1f", color_continuous_scale="Blues", aspect="auto", title="Functional Double % ueber 5 Druck-Stufen")
                    st.plotly_chart(style_fig(fig_hm, height=ctx.chart_h_tall), width="stretch")
            else:
                df_fn = ctx.filter_players(
                    functional_double_rate(
                        ctx.con,
                        min_double_visits=max(5, ctx.min_matches * 2),
                        tournament_scope=ctx.tournament_scope,
                        max_opp_rank=ctx.max_opp_rank,
                        min_matches=ctx.min_matches,
                    )
                )
                if len(df_fn) > 0:
                    df_fl = (
                        df_fn.head(15)
                        .select(["player_name", "functional_double_pct", "classic_double_pct"])
                        .unpivot(index="player_name", on=["functional_double_pct", "classic_double_pct"], variable_name="Metrik", value_name="Quote (%)")
                        .with_columns(
                            pl.when(pl.col("Metrik") == "functional_double_pct")
                            .then(pl.lit("Functional (pro Aufnahme)"))
                            .otherwise(pl.lit("Klassisch (pro Dart)"))
                            .alias("Metrik")
                        )
                    )
                    fig_fn = px.bar(
                        df_fl.to_pandas(),
                        x="player_name",
                        y="Quote (%)",
                        color="Metrik",
                        barmode="group",
                        color_discrete_sequence=["#38BDF8", "#334155"],
                        title="Functional vs. Klassische Doppelquote (Top 15)",
                    )
                    fig_fn.update_layout(xaxis_tickangle=-35)
                    st.plotly_chart(style_fig(fig_fn, height=ctx.chart_h_tall), width="stretch")

    # =========================================================================
    # 4) PUNISH SCORE (NACH GEGNER-DOPPELFEEHLER)
    # =========================================================================
    elif subview == "Punish (Doppelfehler)":
        render_subview_header(
            "Stufe 2 • Echte PDC xCO-Gewichtung",
            "Punish-Checkout nach vergebenen Gegner-Doppeln",
            "Links: Tatsaechliche Punish-Quote vs. PDC-Erwartung (xCO-Delta). Rechts: Functional Double direkt nach Gegner-Miss vs. Normal.",
            """
            **Berechnung des Punish Scores (`0–100`, mit echter PDC xCO-Gewichtung):**
            Betrachtet alle finishbaren Aufnahmen (`Rest <= 170`, kein Bogey) unmittelbar nach einem **vergebenen Gegner-Doppel**:
            - **Punish Finish Rate (%):** `Checkouts / alle Punish-Chancen * 100`.
            - **xCO-Delta (pp):** `Punish Finish Rate` minus **echte empirische PDC-Erwartungsquote** (`open_checkout_by_score` fuer exakt denselben Restscore). Ein 121er Punish-Checkout zaehlt dadurch viel mehr als eine 32!
            - **Punish Score:** `clip(50 + 2.5 * xCO-Delta, 0, 100)` (`50` = Tour-Erwartung, `> 65` = Elite-Punisher).
            """,
        )
        df_pun = ctx.filter_players(
            punish_after_opponent_missed_double(
                ctx.con,
                min_punish_double_visits=max(3, ctx.min_matches),
                tournament_scope=ctx.tournament_scope,
                max_opp_rank=ctx.max_opp_rank,
                min_matches=ctx.min_matches,
            )
        )
        if len(df_pun) == 0:
            st.info("Keine Punish-Daten fuer die aktuellen Filter.")
            return

        c_l, c_r = st.columns([1.1, 1.0], gap="medium")
        with c_l:
            fig_p = px.scatter(
                df_pun.to_pandas(),
                x="punish_finish_rate_pct",
                y="punish_xco_delta_pp",
                size="punish_finish_chances",
                color="punish_score",
                color_continuous_scale=[[0, "#1E293B"], [0.5, "#3B82F6"], [1, "#10B981"]],
                text="player_name",
                hover_name="player_name",
                title="Punish-Matrix: Quote vs. xCO-Delta (PDC-Erwartung)",
                labels={"punish_finish_rate_pct": "Punish Finish Rate (%)", "punish_xco_delta_pp": "xCO-Delta (pp)"},
                hover_data=["world_rank", "punish_finish_chances", "punish_checkouts", "punish_score"],
            )
            fig_p.update_traces(textposition="top center", textfont={"size": 10, "color": "#E2E8F0"})
            fig_p.add_hline(y=0, line_dash="dash", line_color="#64748B")
            st.plotly_chart(style_fig(fig_p, height=ctx.chart_h_tall), width="stretch")

        with c_r:
            df_pb = (
                df_pun.head(15)
                .select(["player_name", "punish_func_dbl_pct", "normal_func_dbl_pct"])
                .unpivot(index="player_name", on=["punish_func_dbl_pct", "normal_func_dbl_pct"], variable_name="Typ", value_name="Functional Double (%)")
                .with_columns(
                    pl.when(pl.col("Typ") == "punish_func_dbl_pct")
                    .then(pl.lit("Nach Gegner-Doppelfehler"))
                    .otherwise(pl.lit("Normal"))
                    .alias("Typ")
                )
            )
            fig_pb = px.bar(
                df_pb.to_pandas(),
                x="player_name",
                y="Functional Double (%)",
                color="Typ",
                barmode="group",
                color_discrete_sequence=["#38BDF8", "#334155"],
                title="Functional Double nach Gegner-Doppelfehler vs. Normal",
            )
            fig_pb.update_layout(xaxis_tickangle=-35)
            st.plotly_chart(style_fig(fig_pb, height=ctx.chart_h_tall), width="stretch")

    # =========================================================================
    # 5) FINISH-UEBERGANG & SETUP-SCHOCK (BEIDE RICHTUNGEN + FLOW/ARCHITEKT)
    # =========================================================================
    elif subview == "Finish-Uebergang":
        render_subview_header(
            "Stufe 2 • Transition Telemetry",
            "Checkout-Veraenderung nach starkem Uebergang in den Finishbereich",
            "Beide Richtungen (Meine Schock-Resilienz & Gegner-Einbruch nach meinem Setup) + Eigener Flow-Boost & Setup-Architekt.",
            """
            **Berechnung der Transition-Metriken (Uebergang in den Finishbereich):**
            Ein **starker Uebergang (Transition Shot)** liegt vor, wenn ein Spieler von `Rest > Ziel-Rest` mit `>= 100 / 120 / 135` Punkten direkt auf `Rest <= 60` bzw. `<= 40` stellt:
            1. **Meine Schock-Resilienz (pp):** Meine Functional Doppelquote unmittelbar *nach starkem Gegner-Uebergang* minus meine normale Functional Doppelquote.
            2. **Gegner-Einbruch nach meinem Setup (pp):** Functional Doppelquote *des Gegners* unmittelbar *nach meinem starken Uebergang* minus dessen Normalquote (`negativ = ich setze den Gegner unter Druck`).
            3. **Eigener Flow-Checkout-Boost (pp):** Meine Functional Doppelquote nach meinem *eigenen* starken Uebergang minus nach holprigem Setup.
            4. **Setup-Architekt (%):** Anteil aller Aufnahmen aus `171–240` Rest, die in einem Zug direkt auf einem **1-Dart-Doppel (`<= 40` gerade oder `50`)** landen.
            """,
        )
        c_t1, c_t2, c_t3 = st.columns([1.4, 1.3, 1.3])
        with c_t1:
            t_view = st.radio("Ansicht:", ["Schock & Resilienz (2 Richtungen)", "Flow-Boost & Setup-Architekt"], horizontal=True, key="tr_view_v2")
        with c_t2:
            t_pts = st.radio("Mindest-Aufnahme:", [100, 120, 135], format_func=lambda x: f">={x}", horizontal=True, key="tr_pts_v2")
        with c_t3:
            t_leave = st.radio("Ziel-Rest:", [60, 40], format_func=lambda x: f"<={x}", horizontal=True, key="tr_lv_v2")

        if t_view.startswith("Schock"):
            df_mr = ctx.filter_players(
                checkout_after_opponent_transition(
                    ctx.con,
                    min_transition_points=t_pts,
                    max_leave_score=t_leave,
                    tournament_scope=ctx.tournament_scope,
                    max_opp_rank=ctx.max_opp_rank,
                    min_shock_visits=max(3, ctx.min_matches // 2),
                    min_matches=ctx.min_matches,
                )
            )
            df_os = ctx.filter_players(
                opponent_checkout_after_my_transition(
                    ctx.con,
                    min_transition_points=t_pts,
                    max_leave_score=t_leave,
                    tournament_scope=ctx.tournament_scope,
                    max_opp_rank=ctx.max_opp_rank,
                    min_induced_visits=max(3, ctx.min_matches // 2),
                    min_matches=ctx.min_matches,
                )
            )
            c_l, c_r = st.columns(2, gap="medium")
            with c_l:
                if len(df_mr) > 0:
                    fig_r1 = px.bar(
                        df_mr.head(18).to_pandas(),
                        x="transition_resilience_delta_pp",
                        y="player_name",
                        orientation="h",
                        color="transition_resilience_delta_pp",
                        color_continuous_scale=[[0, "#F43F5E"], [0.5, "#334155"], [1, "#38BDF8"]],
                        color_continuous_midpoint=0.0,
                        text="transition_resilience_delta_pp",
                        title="1) Meine Checkout-Quote nach Gegner-Uebergang (pp)",
                        labels={"transition_resilience_delta_pp": "Delta (pp)", "player_name": ""},
                    )
                    fig_r1.add_vline(x=0, line_dash="dash", line_color="#64748B")
                    fig_r1.update_layout(yaxis={"categoryorder": "total ascending"})
                    st.plotly_chart(style_fig(fig_r1, height=ctx.chart_h_tall), width="stretch")
                else:
                    st.info("Zu wenige Transition-Events.")
            with c_r:
                if len(df_os) > 0:
                    fig_r2 = px.bar(
                        df_os.head(18).to_pandas(),
                        x="opp_checkout_delta_pp",
                        y="player_name",
                        orientation="h",
                        color="opp_checkout_delta_pp",
                        color_continuous_scale=[[0, "#10B981"], [0.5, "#334155"], [1, "#F43F5E"]],
                        color_continuous_midpoint=0.0,
                        text="opp_checkout_delta_pp",
                        title="2) Gegner-Checkout-Quote nach MEINEM Uebergang (pp)",
                        labels={"opp_checkout_delta_pp": "Gegner-Delta (pp)", "player_name": ""},
                    )
                    fig_r2.add_vline(x=0, line_dash="dash", line_color="#64748B")
                    fig_r2.update_layout(yaxis={"categoryorder": "total ascending"})
                    st.plotly_chart(style_fig(fig_r2, height=ctx.chart_h_tall), width="stretch")
                else:
                    st.info("Zu wenige eigene Transition-Events.")
        else:
            df_fl = ctx.filter_players(
                own_flow_checkout_and_setup_architect(
                    ctx.con,
                    min_transition_points=t_pts,
                    max_leave_score=t_leave,
                    tournament_scope=ctx.tournament_scope,
                    max_opp_rank=ctx.max_opp_rank,
                    min_flow_visits=max(3, ctx.min_matches // 2),
                    min_matches=ctx.min_matches,
                )
            )
            if len(df_fl) == 0:
                st.info("Zu wenige Flow-Events.")
                return
            c_l, c_r = st.columns(2, gap="medium")
            with c_l:
                fig_f1 = px.bar(
                    df_fl.sort("flow_boost_delta_pp", descending=True).head(18).to_pandas(),
                    x="flow_boost_delta_pp",
                    y="player_name",
                    orientation="h",
                    color="flow_boost_delta_pp",
                    color_continuous_scale=[[0, "#F43F5E"], [0.5, "#334155"], [1, "#38BDF8"]],
                    color_continuous_midpoint=0.0,
                    text="flow_boost_delta_pp",
                    title="Eigener Flow-Checkout-Boost nach eigenem Setup (pp)",
                    labels={"flow_boost_delta_pp": "Flow-Delta (pp)", "player_name": ""},
                )
                fig_f1.add_vline(x=0, line_dash="dash", line_color="#64748B")
                fig_f1.update_layout(yaxis={"categoryorder": "total ascending"})
                st.plotly_chart(style_fig(fig_f1, height=ctx.chart_h_tall), width="stretch")
            with c_r:
                fig_f2 = px.bar(
                    df_fl.sort("prime_leave_architect_pct", descending=True).head(18).to_pandas(),
                    x="prime_leave_architect_pct",
                    y="player_name",
                    orientation="h",
                    color="prime_leave_architect_pct",
                    color_continuous_scale="Blues",
                    text="prime_leave_architect_pct",
                    title="Setup-Architekt: Direkt auf 1-Dart-Doppel aus 171–240 (%)",
                    labels={"prime_leave_architect_pct": "1-Dart-Leave (%)", "player_name": ""},
                )
                fig_f2.update_layout(yaxis={"categoryorder": "total ascending"})
                st.plotly_chart(style_fig(fig_f2, height=ctx.chart_h_tall), width="stretch")

    # =========================================================================
    # 6) GEGNER-AUFNAHMEN, FEHLER-CHECKOUT & TILT-INDEX
    # =========================================================================
    else:
        render_subview_header(
            "Stufe 2 • Psychologie & Momentum",
            "Reaktion auf starke/schwache Gegner-Aufnahmen & Bounce-Back/Tilt",
            "Kontern nach gegnerischer 140+/180, Bestrafen schwacher Gegner-Aufnahmen (<45/<60) & eigener Tilt-Index.",
            """
            **Berechnung der Psychologie- & Momentum-Metriken:**
            - **Eigene Antwort nach starkem Gegner (`>= 140 / 170 / 180`):** Eigener 3-Dart-Scoring-Average (`Rest > 170`) unmittelbar nach der starken Gegner-Aufnahme minus eigener Normal-Scoring-Average.
            - **Bestrafung nach schwachem Gegner (`< 45 / < 60`):** Eigener 3-Dart-Scoring-Average (`Rest > 170`) unmittelbar nach schwacher Gegner-Aufnahme minus eigener Normal-Scoring-Average.
            - **Functional Double nach Gegnerfehler:** `Checkouts / Doppel-Aufnahmen` direkt nach gegnerischem Doppel-Miss ODER schwacher Gegner-Aufnahme (`< 45 / < 60`) im Vergleich zu normalen Doppel-Aufnahmen.
            - **Eigener Bounce-Back / Tilt-Index:** Eigener Scoring-Average (`Rest > 170`) unmittelbar nach einem *eigenen* Ausreisser (`< 45`) minus eigener Scoring-Average nach `>= 45` (`positiv = Konter`, `negativ = Tilt`).
            """,
        )
        c_m1, c_m2, c_m3 = st.columns([1.4, 1.3, 1.3])
        with c_m1:
            mom_view = st.radio("Ansicht:", ["Gegner-Scoring (Stark vs. Schwach)", "Gegnerfehler-Doppel & Eigener Tilt"], horizontal=True, key="mom_view_v2")
        with c_m2:
            s_th = st.radio("Starker Gegner:", [140, 170, 180], format_func=lambda x: f"={x}" if x == 180 else f">={x}", horizontal=True, key="s_th_v2")
        with c_m3:
            w_th = st.radio("Schwacher Gegner:", [45, 60], format_func=lambda x: f"<{x}", horizontal=True, key="w_th_v2")

        if mom_view.startswith("Gegner-Scoring"):
            df_st = ctx.filter_players(
                response_to_strong_opponent_visit(
                    ctx.con,
                    min_opp_points=s_th,
                    tournament_scope=ctx.tournament_scope,
                    max_opp_rank=ctx.max_opp_rank,
                    min_events=5 if s_th == 180 else 10,
                    min_matches=ctx.min_matches,
                )
            )
            df_wk = ctx.filter_players(
                punish_weak_opponent_visit(
                    ctx.con,
                    max_opp_points=w_th,
                    tournament_scope=ctx.tournament_scope,
                    max_opp_rank=ctx.max_opp_rank,
                    min_events=10,
                    min_matches=ctx.min_matches,
                )
            )
            c_l, c_r = st.columns(2, gap="medium")
            with c_l:
                if len(df_st) > 0:
                    fig_st = px.bar(
                        df_st.head(18).to_pandas(),
                        x="response_delta_pts",
                        y="player_name",
                        orientation="h",
                        color="response_delta_pts",
                        color_continuous_scale=[[0, "#F43F5E"], [0.5, "#334155"], [1, "#38BDF8"]],
                        color_continuous_midpoint=0.0,
                        text="response_delta_pts",
                        title=f"Eigene Antwort nach Gegner >= {s_th} (Avg-Delta)",
                        labels={"response_delta_pts": "Scoring-Delta", "player_name": ""},
                    )
                    fig_st.add_vline(x=0, line_dash="dash", line_color="#64748B")
                    fig_st.update_layout(yaxis={"categoryorder": "total ascending"})
                    st.plotly_chart(style_fig(fig_st, height=ctx.chart_h_tall), width="stretch")
                else:
                    st.info("Zu wenige Events.")
            with c_r:
                if len(df_wk) > 0:
                    fig_wk = px.bar(
                        df_wk.head(18).to_pandas(),
                        x="punish_weak_delta_pts",
                        y="player_name",
                        orientation="h",
                        color="punish_weak_delta_pts",
                        color_continuous_scale=[[0, "#F43F5E"], [0.5, "#334155"], [1, "#10B981"]],
                        color_continuous_midpoint=0.0,
                        text="punish_weak_delta_pts",
                        title=f"Bestrafung nach Gegner < {w_th} (Avg-Delta)",
                        labels={"punish_weak_delta_pts": "Scoring-Delta", "player_name": ""},
                    )
                    fig_wk.add_vline(x=0, line_dash="dash", line_color="#64748B")
                    fig_wk.update_layout(yaxis={"categoryorder": "total ascending"})
                    st.plotly_chart(style_fig(fig_wk, height=ctx.chart_h_tall), width="stretch")
                else:
                    st.info("Zu wenige Events.")
        else:
            df_ed = ctx.filter_players(
                functional_double_after_opponent_error(
                    ctx.con,
                    max_opp_points=w_th,
                    tournament_scope=ctx.tournament_scope,
                    max_opp_rank=ctx.max_opp_rank,
                    min_error_double_visits=max(3, ctx.min_matches),
                    min_matches=ctx.min_matches,
                )
            )
            df_tl = ctx.filter_players(
                bounce_back_tilt_index(
                    ctx.con,
                    low_threshold=45,
                    min_low_events=max(3, ctx.min_matches),
                    tournament_scope=ctx.tournament_scope,
                    max_opp_rank=ctx.max_opp_rank,
                    min_matches=ctx.min_matches,
                )
            )
            c_l, c_r = st.columns(2, gap="medium")
            with c_l:
                if len(df_ed) > 0:
                    df_el = (
                        df_ed.head(15)
                        .select(["player_name", "func_dbl_after_opp_error_pct", "func_dbl_normal_pct"])
                        .unpivot(index="player_name", on=["func_dbl_after_opp_error_pct", "func_dbl_normal_pct"], variable_name="Sit", value_name="Func Dbl (%)")
                        .with_columns(
                            pl.when(pl.col("Sit") == "func_dbl_after_opp_error_pct")
                            .then(pl.lit(f"Nach Fehler (Miss/<{w_th})"))
                            .otherwise(pl.lit("Normal"))
                            .alias("Sit")
                        )
                    )
                    fig_ed = px.bar(
                        df_el.to_pandas(),
                        x="player_name",
                        y="Func Dbl (%)",
                        color="Sit",
                        barmode="group",
                        color_discrete_sequence=["#10B981", "#334155"],
                        title="Functional Double nach Gegnerfehler vs. Normal",
                    )
                    fig_ed.update_layout(xaxis_tickangle=-35)
                    st.plotly_chart(style_fig(fig_ed, height=ctx.chart_h_tall), width="stretch")
                else:
                    st.info("Zu wenige Fehler-Doppel-Events.")
            with c_r:
                if len(df_tl) > 0:
                    fig_tl = px.bar(
                        df_tl.head(18).to_pandas(),
                        x="bounce_back_delta_pts",
                        y="player_name",
                        orientation="h",
                        color="bounce_back_delta_pts",
                        color_continuous_scale=[[0, "#F43F5E"], [0.5, "#334155"], [1, "#38BDF8"]],
                        color_continuous_midpoint=0.0,
                        text="bounce_back_delta_pts",
                        title="Eigener Bounce-Back / Tilt-Index (nach < 45)",
                        labels={"bounce_back_delta_pts": "Scoring-Delta", "player_name": ""},
                    )
                    fig_tl.add_vline(x=0, line_dash="dash", line_color="#64748B")
                    fig_tl.update_layout(yaxis={"categoryorder": "total ascending"})
                    st.plotly_chart(style_fig(fig_tl, height=ctx.chart_h_tall), width="stretch")
                else:
                    st.info("Zu wenige Tilt-Events.")
