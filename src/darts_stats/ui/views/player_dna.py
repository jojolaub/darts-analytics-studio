"""Ebene 2: Spieler-DNA & Match Rating v1 (Zero-Scroll Multi-Sub-View)."""

from __future__ import annotations

import plotly.express as px
import plotly.graph_objects as go
import polars as pl
import streamlit as st

from darts_stats.metrics.champion_dna import champion_dna_analysis
from darts_stats.ui.context import DashboardContext
from darts_stats.ui.theme import render_subview_header, style_fig

ARCHETYPE_COLORS = {
    "Elite-Champion": "#38BDF8",
    "Stage-Spezialist": "#10B981",
    "Tour-Contender": "#64748B",
    "Floor-Dominator (TV-Drop)": "#F43F5E",
}


def render_player_dna(ctx: DashboardContext) -> None:
    """Rendert Champion-DNA (Nijman-Paradoxon, Top-10, 12-Darter Ceiling) & Match Rating v1."""
    c_sub, c_opt = st.columns([4.7, 1.3], vertical_alignment="center")
    with c_sub:
        subview = st.pills(
            "Spieler-DNA Ansicht",
            options=["Champion-DNA & Radar", "Nijman-Paradoxon & Ceiling", "Top-10 & Coin-Flips", "Match Rating v1"],
            default="Champion-DNA & Radar",
            required=True,
            label_visibility="collapsed",
            key="dna_subview_pill",
        )
    with c_opt, st.popover("Zeitfenster / Labels", width="stretch"):
        dna_window = st.radio(
            "Zeitfenster (Champion-DNA):",
            options=["2025–2026 (Empfohlen)", "2024–2026 (3 Jahre)", "Gewaehltes Filter-Jahr"],
            index=0,
            key="dna_win_v2",
        )
        show_names = st.checkbox("Spielernamen in Scattern", value=True, key="dna_names_v2")

    if dna_window.startswith("2025"):
        dna_seasons = [2025, 2026]
    elif dna_window.startswith("2024"):
        dna_seasons = [2024, 2025, 2026]
    else:
        dna_seasons = [ctx.selected_season] if ctx.selected_season is not None else [2024, 2025, 2026]

    if subview != "Match Rating v1":
        df_dna = champion_dna_analysis(
            ctx.con,
            seasons=dna_seasons,
            max_world_rank=ctx.max_display_rank or 40,
            min_matches=ctx.min_matches,
            min_est_avg=ctx.min_avg,
        )
        if ctx.selected_players:
            df_dna = df_dna.filter(pl.col("name").is_in(ctx.selected_players))
    else:
        df_dna = pl.DataFrame()

    # =========================================================================
    # SUBVIEW 1: CHAMPION-DNA & 5-SAEULEN RADAR
    # =========================================================================
    if subview == "Champion-DNA & Radar":
        render_subview_header(
            f"100 % Echte PDC-Daten • Zeitfenster {dna_seasons[0]}–{dna_seasons[-1]}",
            "Champion-DNA: Warum Weltklasse-Spieler Titel gewinnen",
            "Kombiniert Top-10-Siegquote, TV Hold+Break, 12-Darter Ceiling, TV Coin-Flip Clutch & Match-Timing.",
            r"""
            **Vollstaendige Champion-DNA-Formel (0–100):**
            $$\text{DNA} = 0{,}25\,S_{\text{Top10}} + 0{,}25\,S_{\text{TV-HB}} + 0{,}20\,S_{\text{12D}} + 0{,}15\,S_{\text{CoinFlip}} + 0{,}15\,S_{\text{Timing}}$$
            - $S_{\text{Top10}}$: H2H-Siegquote $\frac{\sum \text{Wins}_{\text{Top10}}}{\sum \text{Matches}_{\text{Top10}}}$; $S_{\text{TV-HB}}$: $\text{Hold\%}_{\text{TV}} + \text{Break\%}_{\text{TV}}$ & Stage-Retention.
            - $S_{\text{12D}}$: Anteil gewonnener Legs $\le 12$ Darts; $S_{\text{CoinFlip}}$: TV-Siegquote bei $\hat{p}_i \le 0{,}55$.
            - $S_{\text{Timing}}$: $(\text{MatchWin\%} - \text{LegWin\%})$ & $\frac{\text{140+}}{\text{<60}}$.
            """,
        )
        if len(df_dna) == 0:
            st.info("Keine Spieler fuer diese Filterkombination gefunden.")
            return

        c_l, c_r = st.columns([1.2, 1.0], gap="medium")
        with c_l:
            fig_dna = px.bar(
                df_dna.head(20).to_pandas(),
                x="champion_dna_score",
                y="name",
                orientation="h",
                color="player_archetype",
                color_discrete_map=ARCHETYPE_COLORS,
                text="champion_dna_score",
                title="Champion-DNA-Index (0–100) & Archetyp",
                labels={"champion_dna_score": "Champion-DNA", "name": "", "player_archetype": "Archetyp"},
                hover_data=["world_rank", "win_pct_vs_top10", "tv_hold_break", "floor_hold_break", "legs_12_pct"],
            )
            fig_dna.update_layout(yaxis={"categoryorder": "total ascending"})
            st.plotly_chart(style_fig(fig_dna, height=ctx.chart_h_tall), width="stretch")

        with c_r:
            avail = df_dna["name"].to_list()
            defaults = [p for p in ["Luke Littler", "Luke Humphries", "Michael van Gerwen", "Wessel Nijman"] if p in avail] or avail[:3]
            compare = st.multiselect(
                "Direktvergleich im 5-Saeulen-Radar (max. 5):",
                options=avail,
                default=defaults,
                max_selections=5,
                key="dna_cmp_v2",
            )
            if compare:
                cats = ["Top-10 Siegquote", "TV Hold+Break", "12-Darter Ceiling", "TV Coin-Flip", "Timing & Power/Low"]
                colors = ["#38BDF8", "#10B981", "#A78BFA", "#F43F5E", "#FBBF24"]
                fig_rad = go.Figure()
                for idx, pname in enumerate(compare):
                    r = df_dna.filter(pl.col("name") == pname).row(0, named=True)
                    vals = [
                        r["pillar_top10"],
                        r["pillar_tv_control"],
                        r["pillar_ceiling_12"],
                        r["pillar_tv_clutch"],
                        r["pillar_timing_consistency"],
                    ]
                    fig_rad.add_trace(
                        go.Scatterpolar(
                            r=vals + [vals[0]],
                            theta=cats + [cats[0]],
                            fill="toself",
                            line={"color": colors[idx % len(colors)], "width": 2},
                            name=f"#{r['world_rank']} {pname} ({r['champion_dna_score']:.1f})",
                        )
                    )
                fig_rad.update_layout(
                    title="5-Saeulen Champion-DNA-Radar",
                    polar={
                        "bgcolor": "rgba(6, 10, 21, 0.72)",
                        "radialaxis": {"visible": True, "range": [0, 100], "gridcolor": "rgba(96, 165, 250, 0.16)"},
                        "angularaxis": {"gridcolor": "rgba(96, 165, 250, 0.16)"},
                    },
                )
                st.plotly_chart(style_fig(fig_rad, height=ctx.chart_h), width="stretch")

    # =========================================================================
    # SUBVIEW 2: NIJMAN-PARADOXON & 12-DARTER CEILING / TIMING
    # =========================================================================
    elif subview == "Nijman-Paradoxon & Ceiling":
        render_subview_header(
            "Stage-Retention & Explosions-Ceiling • 100 % Echte PDC-Daten",
            "Das Nijman-Paradoxon (Floor vs. TV) & 12-Darter Kill-Shot-Ceiling",
            "Links: Wer verliert auf TV-Buehnen gegenueber dem Floor? Rechts: 12-Darter-Ceiling oder Match-Timing.",
            r"""
            **Mathematische Formeln:**
            $$\text{Stage-Retention} = (\text{Hold\%}_{\text{TV}} + \text{Break\%}_{\text{TV}}) - (\text{Hold\%}_{\text{Floor}} + \text{Break\%}_{\text{Floor}})$$
            $$\text{Power/Low} = \frac{b_{140\text{–}179} + b_{180}}{b_{0\text{–}59}}, \qquad \text{Match-Timing} = \text{MatchWin\%} - \text{LegWin\%}$$
            """,
        )
        if len(df_dna) == 0:
            st.info("Keine Daten fuer diese Filter.")
            return

        c_l, c_r = st.columns(2, gap="medium")
        with c_l:
            df_sv = df_dna.filter(pl.col("floor_hold_break").is_not_null() & pl.col("tv_hold_break").is_not_null())
            if len(df_sv) > 0:
                fig_p = px.scatter(
                    df_sv.to_pandas(),
                    x="floor_hold_break",
                    y="tv_hold_break",
                    color="player_archetype",
                    size="champion_dna_score",
                    color_discrete_map=ARCHETYPE_COLORS,
                    text="name" if show_names else None,
                    hover_name="name",
                    title="Floor Hold+Break (X) vs. TV Hold+Break (Y)",
                    labels={"floor_hold_break": "ProTour Floor: Hold+Break", "tv_hold_break": "TV-Buehne: Hold+Break"},
                    hover_data=["world_rank", "stage_hb_retention", "floor_win_pct", "tv_win_pct"],
                )
                if show_names:
                    fig_p.update_traces(textposition="top center", textfont={"size": 10, "color": "#E2E8F0"})
                fig_p.add_shape(type="line", x0=88, y0=88, x1=132, y1=132, line={"color": "rgba(148,163,184,0.35)", "dash": "dash"})
                st.plotly_chart(style_fig(fig_p, height=ctx.chart_h_tall), width="stretch")

        with c_r:
            right_pick = st.pills(
                "Rechter Quadrant",
                options=["12-Darter Ceiling", "Match-Timing & Power/Low"],
                default="12-Darter Ceiling",
                required=True,
                label_visibility="collapsed",
                key="dna_right_quad_pill",
            )
            if right_pick == "12-Darter Ceiling":
                fig_r = px.scatter(
                    df_dna.to_pandas(),
                    x="legs_15_pct",
                    y="legs_12_pct",
                    color="player_archetype",
                    size="champion_dna_score",
                    color_discrete_map=ARCHETYPE_COLORS,
                    text="name" if show_names else None,
                    hover_name="name",
                    title="15-Darter-Basis (X) vs. 12-Darter-Explosionsrate (Y)",
                    labels={"legs_15_pct": "Legs <= 15 Darts (%)", "legs_12_pct": "Legs <= 12 Darts (%)"},
                    hover_data=["ceiling_12_share_of_15_pct", "world_rank"],
                )
            else:
                fig_r = px.scatter(
                    df_dna.to_pandas(),
                    x="power_to_low_ratio",
                    y="match_timing_eff_pp",
                    color="player_archetype",
                    size="champion_dna_score",
                    color_discrete_map=ARCHETYPE_COLORS,
                    text="name" if show_names else None,
                    hover_name="name",
                    title="Power-to-Low Ratio (140+ / <60) vs. Match-Timing (pp)",
                    labels={"power_to_low_ratio": "140+ pro <60-Aufnahme", "match_timing_eff_pp": "Match-Win% minus Leg-Win%"},
                    hover_data=["world_rank", "est_winning_avg"],
                )
                fig_r.add_vline(x=1.0, line_dash="dash", line_color="#64748B")
            if show_names:
                fig_r.update_traces(textposition="top center", textfont={"size": 10, "color": "#E2E8F0"})
            st.plotly_chart(style_fig(fig_r, height=ctx.chart_h + 24), width="stretch")

    # =========================================================================
    # SUBVIEW 3: TOP-10-BARRIERE & TV COIN-FLIP CLUTCH
    # =========================================================================
    elif subview == "Top-10 & Coin-Flips":
        render_subview_header(
            "Gegner-Ceiling & Enge TV-Matches • 8.841 echte TV-Spiele",
            "Bilanz gegen die Top 10 & Siegquote in engen TV-Coin-Flips",
            "Links: Direkte H2H-Siegquote gegen Top-10-Spieler. Rechts: Siegquote bei Vorab-Win-Prob <= 55 % auf TV.",
            r"""
            **Mathematische Formeln (100 % echte PDC-Daten):**
            $$\text{Win\%}_{\text{Top10}} = 100 \cdot \frac{\sum_{j \in \text{Top10}} \text{Wins}_j}{\sum_{j \in \text{Top10}} \text{Matches}_j}, \qquad \text{TV-WoE} = \frac{100}{N} \sum_{i=1}^{N} (y_i - \hat{p}_i)$$
            - **Coin-Flip-Quote:** $\frac{100}{|C|} \sum_{i \in C} y_i$ ueber alle TV-Spiele $C$ mit Vorab-Siegwahrscheinlichkeit $\hat{p}_i \le 0{,}55$.
            """,
        )
        if len(df_dna) == 0:
            st.info("Keine Daten fuer diese Filter.")
            return

        c_l, c_r = st.columns(2, gap="medium")
        with c_l:
            df_t10 = df_dna.filter(pl.col("win_pct_vs_top10").is_not_null()).sort("win_pct_vs_top10", descending=True).head(18)
            fig_t10 = px.bar(
                df_t10.to_pandas(),
                x="win_pct_vs_top10",
                y="name",
                orientation="h",
                color="top10_dropoff_pp",
                color_continuous_scale=[[0, "#F43F5E"], [0.5, "#334155"], [1, "#38BDF8"]],
                color_continuous_midpoint=-18.0,
                text="win_pct_vs_top10",
                title="Direkte H2H-Siegquote vs. Top 10 (%)",
                labels={"win_pct_vs_top10": "Siegquote vs. Top 10 (%)", "name": "", "top10_dropoff_pp": "Drop"},
                hover_data=["world_rank", "top10_dropoff_pp"],
            )
            fig_t10.add_vline(x=50, line_dash="dash", line_color="#38BDF8")
            fig_t10.update_layout(yaxis={"categoryorder": "total ascending"})
            st.plotly_chart(style_fig(fig_t10, height=ctx.chart_h_tall), width="stretch")

        with c_r:
            df_cf = df_dna.filter(pl.col("tv_coinflip_win_pct").is_not_null()).sort("tv_coinflip_win_pct", descending=True).head(18)
            fig_cf = px.bar(
                df_cf.to_pandas(),
                x="tv_coinflip_win_pct",
                y="name",
                orientation="h",
                color="tv_woe_pct",
                color_continuous_scale=[[0, "#F43F5E"], [0.5, "#334155"], [1, "#10B981"]],
                color_continuous_midpoint=0.0,
                text="tv_coinflip_win_pct",
                title="TV Coin-Flip & Underdog-Siegquote (Win-Prob <= 55 %)",
                labels={"tv_coinflip_win_pct": "TV Coin-Flip (%)", "name": "", "tv_woe_pct": "WoE"},
                hover_data=["world_rank", "tv_woe_pct"],
            )
            fig_cf.add_vline(x=50, line_dash="dash", line_color="#10B981")
            fig_cf.update_layout(yaxis={"categoryorder": "total ascending"})
            st.plotly_chart(style_fig(fig_cf, height=ctx.chart_h_tall), width="stretch")

    # =========================================================================
    # SUBVIEW 4: MATCH RATING V1 (SIDE-BY-SIDE RANKING + 4-SAEULEN RADAR)
    # =========================================================================
    else:
        render_subview_header(
            "Stufe 2 • Multi-Faktor-Rating",
            "Match Rating v1 (0–100) & 4-Saeulen-Profil",
            "40 % Unpressured Scoring (>170), 30 % Functional Finishing, 20 % Clutch unter Druck, 10 % Konstanz.",
            r"""
            **Vollstaendige Match-Rating-v1-Formel (0–100):**
            $$\text{Rating}_{v1} = 0{,}40\,S_{\text{Score}>170} + 0{,}30\,S_{\text{FuncDbl}} + 0{,}20\,S_{\text{Clutch}} + 0{,}10\,S_{\text{Konst}}$$
            - **Scoring ($>170$):** $3 \cdot \frac{\sum_{v: r_v > 170} \text{pts}_v}{\sum_{v: r_v > 170} \text{darts}_v}$; **FuncDbl:** $\frac{\text{Checkouts}}{\text{Doppel-Aufnahmen}}$; **Konstanz:** $\%_{100+} - \%_{<45}$.
            """,
        )
        if len(ctx.df_rating) == 0:
            st.info("Keine Spieler fuer die aktuellen Filter gefunden.")
            return

        c_l, c_r = st.columns([1.2, 1.0], gap="medium")
        with c_l:
            fig_mr = px.bar(
                ctx.df_rating.head(18).to_pandas(),
                x="match_rating_v1",
                y="player_name",
                orientation="h",
                color="match_rating_v1",
                color_continuous_scale=[[0, "#1E3A8A"], [0.5, "#3B82F6"], [1, "#38BDF8"]],
                text="match_rating_v1",
                title="Top Spieler nach Match Rating v1",
                labels={"match_rating_v1": "Match Rating v1", "player_name": ""},
                hover_data=["world_rank", "matches_played", "overall_avg", "scoring_avg_gt170", "functional_double_pct"],
            )
            fig_mr.update_layout(yaxis={"categoryorder": "total ascending"}, coloraxis_showscale=False)
            st.plotly_chart(style_fig(fig_mr, height=ctx.chart_h_tall), width="stretch")

        with c_r:
            default_r = ctx.df_rating["player_name"].head(3).to_list()
            radar_players = st.multiselect(
                "Spieler im 4-Saeulen-Radar (max. 5):",
                options=ctx.df_rating["player_name"].to_list(),
                default=default_r,
                max_selections=5,
                key="mr_rad_v2",
            )
            if radar_players:
                cats = ["Scoring (>170)", "Finishing (Func.)", "Clutch", "Konstanz"]
                pal = ["#38BDF8", "#10B981", "#A78BFA", "#F472B6", "#FBBF24"]
                fig_rad = go.Figure()
                for i, pname in enumerate(radar_players):
                    row = ctx.df_rating.filter(pl.col("player_name") == pname).row(0, named=True)
                    vals = [row["rating_scoring"], row["rating_finishing"], row["rating_clutch"], row["rating_consistency"]]
                    fig_rad.add_trace(
                        go.Scatterpolar(
                            r=vals + [vals[0]],
                            theta=cats + [cats[0]],
                            fill="toself",
                            line={"color": pal[i % len(pal)], "width": 2},
                            name=f"#{row['world_rank']} {pname} ({row['match_rating_v1']:.1f})",
                        )
                    )
                fig_rad.update_layout(
                    title="4-Saeulen Match-Rating-Radar",
                    polar={
                        "bgcolor": "rgba(6, 10, 21, 0.72)",
                        "radialaxis": {"visible": True, "range": [0, 100], "gridcolor": "rgba(96, 165, 250, 0.16)"},
                        "angularaxis": {"gridcolor": "rgba(96, 165, 250, 0.16)"},
                    },
                )
                st.plotly_chart(style_fig(fig_rad, height=ctx.chart_h), width="stretch")
