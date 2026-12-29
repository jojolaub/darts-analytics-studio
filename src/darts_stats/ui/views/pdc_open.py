"""Ebene 2: 100 % Echte PDC Open Data — Power-Scoring, Clutch, Doppel-Profile & Checkout-Kurve."""

from __future__ import annotations

import plotly.express as px
import polars as pl
import streamlit as st

from darts_stats.db import query_pl
from darts_stats.metrics.bonus_metrics import pdc_power_scoring_and_control
from darts_stats.metrics.open_data_insights import favorite_doubles_profile
from darts_stats.ui.context import DashboardContext
from darts_stats.ui.theme import render_subview_header, style_fig


def render_pdc_open_data(ctx: DashboardContext) -> None:
    """Rendert die echten PDC Open Data in 2 kompakten Side-by-Side Zero-Scroll Sub-Views."""
    subview = st.pills(
        "PDC Open Data Ansicht",
        options=["Power & Clutch (Hold/Break)", "Doppel-Profile & Checkout-Kurve"],
        default="Power & Clutch (Hold/Break)",
        required=True,
        label_visibility="collapsed",
        key="pdc_subview_pill",
    )

    if subview.startswith("Power"):
        render_subview_header(
            f"100 % Echte PDC-Daten • {ctx.selected_season_opt} • {ctx.selected_tour_label}",
            "Hold- vs. Break-Dominanz & Deciding-Leg Clutch-Doppel",
            "Links: Leg-Kontrolle (Hold % vs. Break %, Groesse = 15-Darter, Farbe = 140+). Rechts: Echte Deciding-Leg Clutch-Doppel.",
            """
            **Berechnung (100 % echte PDC Open Data):**
            - **Hold-Quote (%):** `Holds / Legs bei eigenem Anwurf * 100`.
            - **Break-Quote (%):** `Breaks / Legs gegen Anwurf * 100` (`Hold + Break > 120` = Weltspitze).
            - **Blasengroesse (`15-Darter %`):** Anteil gewonnener Legs in `<= 15 Darts`; **Farbe (`140+ %`):** `(140–179 + 180) / alle Aufnahmen`.
            - **Deciding-Leg Clutch-Delta (pp):** `Doppelquote in Deciding Legs (%) minus normale Doppelquote (%)` (nur Spieler mit `>= 8` Decider-Doppel-Darts).
            """,
        )
        df_power = pdc_power_scoring_and_control(
            ctx.con,
            season=ctx.selected_season,
            tournament_scope=ctx.tournament_scope,
            max_world_rank=ctx.max_display_rank,
            min_matches=ctx.min_matches,
            min_est_avg=ctx.min_avg,
        )
        if ctx.selected_players:
            df_power = df_power.filter(pl.col("name").is_in(ctx.selected_players))

        if len(df_power) == 0:
            st.info("Keine echten PDC-Daten fuer diese Filterkombination (z. B. Min. Spiele etwas senken).")
            return

        c_o1, c_o2 = st.columns([1.2, 2.2])
        with c_o1:
            show_hb_names = st.checkbox("Spielernamen anzeigen", value=True, key="hb_names_v2")
        with c_o2:
            max_bubbles = st.slider("Anzahl Spieler im Hold/Break-Scatter", 10, 40, 25, key="hb_max_v2")

        c_l, c_r = st.columns([1.15, 1.0], gap="medium")
        with c_l:
            fig_hb = px.scatter(
                df_power.head(max_bubbles).to_pandas(),
                x="hold_pct",
                y="break_pct",
                size="legs_15_pct",
                color="rate_140_plus_pct",
                color_continuous_scale=[[0, "#1E3A8A"], [0.5, "#38BDF8"], [1, "#10B981"]],
                text="name" if show_hb_names else None,
                hover_name="name",
                title=f"Hold % vs. Break % ({ctx.selected_season_opt})",
                labels={"hold_pct": "Hold-Quote (%)", "break_pct": "Break-Quote (%)", "rate_140_plus_pct": "140+ %"},
                hover_data=["world_rank", "est_winning_avg", "rate_180_pct", "dbl_pct", "matches"],
            )
            if show_hb_names:
                fig_hb.update_traces(textposition="top center", textfont={"size": 10, "color": "#E2E8F0"})
            st.plotly_chart(style_fig(fig_hb, height=ctx.chart_h_tall), width="stretch")

        with c_r:
            df_cl = (
                df_power.filter(pl.col("clutch_delta_pp").is_not_null() & (pl.col("clutch_attempts") >= 8))
                .sort("clutch_delta_pp", descending=True)
                .head(18)
            )
            if len(df_cl) > 0:
                fig_cl = px.bar(
                    df_cl.to_pandas(),
                    x="clutch_delta_pp",
                    y="name",
                    orientation="h",
                    color="clutch_delta_pp",
                    color_continuous_scale=[[0, "#F43F5E"], [0.5, "#334155"], [1, "#38BDF8"]],
                    color_continuous_midpoint=0.0,
                    text="clutch_delta_pp",
                    title="Deciding-Leg Clutch-Delta vs. Normal (pp)",
                    labels={"clutch_delta_pp": "Clutch-Delta (pp)", "name": ""},
                    hover_data=["world_rank", "dbl_pct", "clutch_pct", "clutch_attempts"],
                )
                fig_cl.add_vline(x=0, line_dash="dash", line_color="#64748B")
                fig_cl.update_layout(yaxis={"categoryorder": "total ascending"})
                st.plotly_chart(style_fig(fig_cl, height=ctx.chart_h_tall), width="stretch")
            else:
                st.info("Zu wenige Clutch-Darts in dieser Auswahl.")
    else:
        render_subview_header(
            "100 % Echte PDC-Detaildaten",
            "Lieblingsdoppel-Profil & Empirische PDC Checkout-Kurve (2–170)",
            "Links: Trefferquoten auf D20, D16, D8, DB pro Spieler. Rechts: Reale PDC-Erfolgswahrscheinlichkeit jedes Restscores.",
            """
            **Berechnung (100 % echte PDC-Detaildaten):**
            - **Lieblingsdoppel-Profil (links):** `Treffer / Versuche * 100` je Doppelfeld (`D20`, `D16`, `D8`, `DB`, ...) fuer den gewaehlten Spieler in der ausgewaehlten Saison (aus `open_player_doubles`).
            - **Empirische Checkout-Kurve (rechts):** Reale PDC-Checkout-Quote (`Checkouts / Aufnahmen * 100`) fuer jeden Restscore von `2` bis `170` aus `open_checkout_by_score`; rot markiert sind die 7 mathematischen **Bogey-Zahlen** (`169, 168, 166, 165, 163, 162, 159`).
            """,
        )
        c_l, c_r = st.columns(2, gap="medium")
        with c_l:
            dbl_season = ctx.selected_season or 2026
            avail_p = query_pl(
                ctx.con,
                """
                SELECT DISTINCT name
                FROM open_player_doubles
                WHERE season = ?
                GROUP BY name
                HAVING SUM(attempts) >= 80
                ORDER BY name
                """,
                [dbl_season],
            )["name"].to_list()
            if avail_p:
                d_idx = avail_p.index("Luke Littler") if "Luke Littler" in avail_p else 0
                chosen_p = st.selectbox(f"Spieler ({dbl_season}):", options=avail_p, index=d_idx, key="pdc_dbl_p_v2")
                df_prof = favorite_doubles_profile(ctx.con, chosen_p, season=dbl_season).head(10)
                fig_dbl = px.bar(
                    df_prof.to_pandas(),
                    x="target",
                    y="hit_pct",
                    color="attempts",
                    text="hit_pct",
                    color_continuous_scale=[[0, "#1E3A8A"], [1, "#38BDF8"]],
                    title=f"Top 10 Doppelfelder: {chosen_p} ({dbl_season})",
                    labels={"target": "Doppelfeld", "hit_pct": "Trefferquote (%)", "attempts": "Versuche"},
                )
                st.plotly_chart(style_fig(fig_dbl, height=ctx.chart_h), width="stretch")

        with c_r:
            df_co = query_pl(
                ctx.con,
                """
                SELECT
                    CAST(score_left AS INTEGER) AS score_left,
                    CAST(checkout_pct AS DOUBLE) AS checkout_pct,
                    CASE WHEN bogey THEN 'Bogey-Zahl' ELSE 'Finishbar' END AS status
                FROM open_checkout_by_score
                ORDER BY score_left
                """,
            )
            fig_co = px.scatter(
                df_co.to_pandas(),
                x="score_left",
                y="checkout_pct",
                color="status",
                color_discrete_map={"Finishbar": "#38BDF8", "Bogey-Zahl": "#F43F5E"},
                title="Empirische PDC Checkout-Wahrscheinlichkeit (Rest 2–170)",
                labels={"score_left": "Restscore", "checkout_pct": "Checkout-Quote (%)"},
            )
            st.plotly_chart(style_fig(fig_co, height=ctx.chart_h_tall), width="stretch")
