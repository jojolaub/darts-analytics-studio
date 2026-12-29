"""Ebene 2: WM 2027 Studio — Live-Tracker, Spiel-Rangliste & Session-Rangliste im Zero-Scroll-Layout."""

from __future__ import annotations

import html

import plotly.express as px
import plotly.graph_objects as go
import polars as pl
import streamlit as st

from darts_stats.db import query_pl
from darts_stats.ingestion.wm_2027_scraper import fetch_and_cache_wm_2027
from darts_stats.metrics.wm_live_engine import (
    compute_wm_session_scores,
    evaluate_live_set_match,
    load_wm_live_data,
)
from darts_stats.ui.context import DashboardContext
from darts_stats.ui.theme import render_subview_header, style_fig


def _get_player_avg_lookup(ctx: DashboardContext) -> dict[str, float]:
    df_avg = query_pl(
        ctx.con,
        """
        SELECT o.name, ROUND(501.0 * 3.0 / NULLIF(s.darts_per_leg_won, 0), 2) AS est_avg
        FROM open_player_seasons s
        JOIN (
            SELECT participant_id, name FROM open_order_of_merit
            WHERE month_end = (SELECT MAX(month_end) FROM open_order_of_merit)
        ) o ON s.participant_id = o.participant_id
        WHERE s.season = 2026 AND s.scope = 'all' AND s.darts_per_leg_won > 0
        """,
    )
    return dict(zip(df_avg["name"].to_list(), df_avg["est_avg"].to_list(), strict=False))


def render_wm_2027(ctx: DashboardContext) -> None:
    """Rendert das WM-2027-Studio in 3 fokussierten Sub-Ansichten (alles ohne Scrollen nutzbar)."""
    if "wm_2027_full_data" not in st.session_state:
        st.session_state["wm_2027_full_data"] = fetch_and_cache_wm_2027(force_refresh=False)

    # Top-Leiste innerhalb der WM-Ebene: Sub-Navigation + Live-Refresh-Button
    c_sub, c_upd = st.columns([4.6, 1.4], vertical_alignment="center")
    with c_sub:
        subview = st.pills(
            "WM-Ansicht",
            options=["Live-Match & Ticker", "Spiel-Rangliste", "Session-Rangliste"],
            default="Live-Match & Ticker",
            required=True,
            label_visibility="collapsed",
            key="wm_subview_pill",
        )
    with c_upd:
        if st.button("Live von dartn.de laden", key="wm_btn_scrape_top", type="primary", width="stretch"):
            with st.spinner("Lade WM 2027 von dartn.de ..."):
                st.session_state["wm_2027_full_data"] = fetch_and_cache_wm_2027(force_refresh=True)
                st.session_state.pop("wm_live_state", None)

    wm_full_data = st.session_state["wm_2027_full_data"]
    avg_lookup = _get_player_avg_lookup(ctx)
    df_wm_sessions, df_wm_matches = compute_wm_session_scores(wm_full_data, avg_lookup)

    # =========================================================================
    # SUBVIEW 1: LIVE-MATCH & TICKER (ZERO-SCROLL SPLIT VIEW)
    # =========================================================================
    if subview == "Live-Match & Ticker":
        render_subview_header(
            f"2027 PDC World Championship • Stand: {wm_full_data.get('last_updated', 'Cache')} • {len(df_wm_matches)} Spiele",
            "WM 2027 Live-Tracker im Satzmodus (LMEI)",
            "Zwei-Ebenen-Win-Probability (inkl. Tie-Break im Entscheidungssatz), Live-Spannungskurve und 5-Saeulen-Profil.",
            """
            **Wie funktioniert die Satzmodus-Live-Engine?**
            - **Zwei-Ebenen-Win-Probability:** Normale Saetze gehen *First to 3 Legs*; der Entscheidungssatz nutzt die echte WM-Tie-Break-Regel (*2 Legs Vorsprung bis 5:5 Sudden Death*).
            - **Live-Leverage (`0–100`):** Misst, wie stark *genau das aktuell laufende Leg* die Match-Siegwahrscheinlichkeit verschiebt.
            - **Live Watch-Now Score (`LMEI`):** `45 % Running Quality & Drama (mit Early-Leg-Shrinkage) + 35 % Live-Leverage + 20 % WM-Prestige`.
            - **Live-Feed:** Per `Live von dartn.de laden` wird automatisch das naechste/laufende Spiel aus der aktuellen Session geladen; zusaetzlich kannst du im Ticker-Popover eine eigene Live-JSON-URL anbinden oder einzelne Legs live weiterschalten.
            """,
        )

        # Kompakte Live-Steuerung in 1 Zeile + Popover fuer URL / Auto-Refresh
        ctl1, ctl2, ctl3, ctl4 = st.columns([2.2, 1.3, 1.3, 1.0], vertical_alignment="center")
        with ctl1:
            live_auto_refresh = st.toggle("Live-Auto-Refresh (alle 5s)", value=False, key="wm_live_auto_v2")
        with ctl4, st.popover("Feed-URL / Reset", width="stretch"):
            live_feed_url = st.text_input(
                "Externe Live-JSON-URL (optional):",
                value=st.session_state.get("wm_feed_url_val", ""),
                placeholder="https://.../wm_live.json",
                key="wm_live_url_v2",
            )
            st.session_state["wm_feed_url_val"] = live_feed_url
            if st.button("Live-Match neu initialisieren", key="wm_reset_live_v2", width="stretch"):
                st.session_state.pop("wm_live_state", None)
                st.rerun()

        active_feed_url = st.session_state.get("wm_feed_url_val", "").strip()
        wm_fallback_file = load_wm_live_data(active_feed_url if active_feed_url else None)
        if active_feed_url:
            base_live = wm_fallback_file["live_match"]
        elif wm_full_data.get("live_match"):
            base_live = wm_full_data["live_match"]
        else:
            base_live = wm_fallback_file["live_match"]

        if "wm_live_state" not in st.session_state or live_auto_refresh:
            st.session_state["wm_live_state"] = dict(base_live)
            st.session_state["wm_live_state"]["legs"] = [dict(x) for x in base_live.get("legs", [])]

        cur_live = st.session_state["wm_live_state"]
        p1_nm = str(cur_live.get("player1_name", "Spieler 1"))
        p2_nm = str(cur_live.get("player2_name", "Spieler 2"))

        with ctl2:
            if st.button(f"+ Leg {p1_nm}", key="wm_add_p1_v2", width="stretch"):
                next_idx = len(cur_live["legs"]) + 1
                cur_live["legs"].append(
                    {
                        "leg_idx": next_idx,
                        "set_no": max(1, ((next_idx - 1) // 4) + 1),
                        "winner": 1,
                        "darts": 14,
                        "high_co": 82,
                        "is_break": False,
                    }
                )
        with ctl3:
            if st.button(f"+ Leg {p2_nm}", key="wm_add_p2_v2", width="stretch"):
                next_idx = len(cur_live["legs"]) + 1
                cur_live["legs"].append(
                    {
                        "leg_idx": next_idx,
                        "set_no": max(1, ((next_idx - 1) // 4) + 1),
                        "winner": 2,
                        "darts": 15,
                        "high_co": 64,
                        "is_break": False,
                    }
                )

        @st.fragment(run_every="5s" if live_auto_refresh else None)
        def _render_live_body() -> None:
            lm = st.session_state["wm_live_state"]
            res = evaluate_live_set_match(lm)
            lp1 = str(lm.get("player1_name", "Spieler 1"))
            lp2 = str(lm.get("player2_name", "Spieler 2"))
            alert_lbl = " • ".join(res["alerts"][:2]) if res.get("alerts") else "LIVE"
            cdf = res["curve_df"]
            latest_wp = float(cdf["wp_p1_pct"][-1]) if len(cdf) > 0 else 50.0

            # Broadcast Scoreboard Banner (kompakt & sofort erfassbar)
            st.markdown(
                f"""
                <div class="scoreboard-banner">
                    <div>
                        <span class="live-badge"><span class="live-dot"></span>{html.escape(alert_lbl)}</span>
                        <div class="sb-meta" style="margin-top:0.28rem;">
                            {html.escape(str(lm.get("round", "WM 2027")))} • Best of {lm.get("best_of_sets", 7)} Saetze • {html.escape(str(lm.get("session_label", "")))}
                        </div>
                    </div>
                    <div style="display:flex;align-items:center;gap:0.85rem;">
                        <span class="sb-player">{html.escape(lp1)}</span>
                        <span class="sb-score-box">{res["sets_p1"]} : {res["sets_p2"]}</span>
                        <span class="sb-player">{html.escape(lp2)}</span>
                    </div>
                    <div style="text-align:right;">
                        <div style="font-family:'Space Grotesk',sans-serif;font-size:1.18rem;font-weight:700;color:#38BDF8;">
                            Watch-Now: {res["live_watch_now_score"]:.1f} / 100
                        </div>
                        <div class="sb-meta">
                            Akt. Satz: {res["legs_p1"]}:{res["legs_p2"]} Legs • Leverage: {res["live_leverage"]:.1f} • Win-Prob {html.escape(lp1)}: {latest_wp:.1f} %
                        </div>
                    </div>
                </div>
                """,
                unsafe_allow_html=True,
            )

            c_curve, c_rad = st.columns([1.35, 1.0], gap="medium")
            with c_curve:
                cdf_pd = cdf.to_pandas()
                fig_lwp = px.line(
                    cdf_pd,
                    x="leg_idx",
                    y="wp_p1_pct",
                    markers=True,
                    title=f"Live-Spannungskurve (Satzmodus): Win-Prob {lp1} (%)",
                    labels={"leg_idx": "Gespielte Legs", "wp_p1_pct": f"Win-Prob {lp1} (%)"},
                    hover_data=["sets_str", "legs_str", "leg_winner", "darts", "high_co"],
                )
                fig_lwp.update_traces(line={"color": "#38BDF8", "width": 2.6}, marker={"size": 7})
                fig_lwp.add_hline(y=50, line_dash="dash", line_color="#64748B")
                for b_leg in cdf.filter(pl.col("set_boundary"))["leg_idx"].to_list():
                    fig_lwp.add_vline(x=b_leg, line_dash="dot", line_color="rgba(148,163,184,0.38)")
                fig_lwp.update_yaxes(range=[0, 100])
                st.plotly_chart(style_fig(fig_lwp, height=ctx.chart_h), width="stretch")

            with c_rad:
                p_map = res["pillars"]
                cats = list(p_map.keys())
                vals = list(p_map.values())
                fig_lrad = go.Figure()
                fig_lrad.add_trace(
                    go.Scatterpolar(
                        r=vals + [vals[0]],
                        theta=cats + [cats[0]],
                        fill="toself",
                        line={"color": "#38BDF8", "width": 2.4},
                        fillcolor="rgba(56, 189, 248, 0.22)",
                        name=f"{lp1} vs. {lp2}",
                    )
                )
                fig_lrad.update_layout(
                    title="Live 5-Saeulen-Profil (Satzmodus)",
                    polar={
                        "bgcolor": "rgba(6, 10, 21, 0.74)",
                        "radialaxis": {"visible": True, "range": [0, 100], "gridcolor": "rgba(96, 165, 250, 0.18)"},
                        "angularaxis": {"gridcolor": "rgba(96, 165, 250, 0.18)"},
                    },
                )
                st.plotly_chart(style_fig(fig_lrad, height=ctx.chart_h), width="stretch")

        _render_live_body()

    # =========================================================================
    # SUBVIEW 2: VOLLSTAENDIGE WM 2027 SPIEL-RANGLISTE (SIDE-BY-SIDE INSPECTOR)
    # =========================================================================
    elif subview == "Spiel-Rangliste":
        render_subview_header(
            f"WM 2027 • {len(df_wm_matches)} gespielte Partien (Quelle: dartn.de)",
            "WM 2027 Spiel-Rangliste & Sofort-Inspector",
            "Links alle WM-Spiele filtern und anklicken — rechts erscheinen sofort die Detail-KPIs und das 5-Saeulen-Profil.",
            """
            **Berechnung des WM-2027-Satzmodus-Match-Scores (`0–100`) aus den echten `dartn.de`-Satz-Legs:**
            `Score = 38 % Satz-Drama + 22 % Leg-Intensitaet + 15 % Spielniveau + 12 % Highlights + 13 % WM-Prestige`
            - **Satz-Drama (38 %):** Satz-Enge, Satz-Fuehrungswechsel, Comeback-Tiefe, Satz-GEI-Win-Prob-Swings, Final-Set Tie-Break & Sudden Death (`6:5` / `5:6`).
            - **Leg-Intensitaet (22 %):** Anzahl `3:2`-Satz-Decider + durchschnittliche Legs pro Satz + Gesamt-Leg-Laenge.
            - **Spielniveau (15 %):** Parity-adjustierter Average (`0.6*min + 0.4*max`) aus den echten 2026er PDC-Saisondaten.
            - **Highlights & Upset (12 %):** Bonus fuer Setzlisten-Upsets + Sudden-Death-Finish.
            - **WM-Prestige (13 %):** Basiswert `65` + Runden-Bonus (`Runde 1` bis `Finale`).
            """,
        )

        # Kompakte Filterzeile
        f1, f2, f3 = st.columns([1.15, 1.35, 1.5])
        with f1:
            wm_round_opts = ["Alle Runden"] + sorted(df_wm_matches["round"].unique().to_list())
            wm_round_sel = st.selectbox("Runde:", options=wm_round_opts, index=0, key="wm_round_sel_v2")
        with f2:
            wm_sort_mode = st.radio(
                "Sortierung:",
                options=["Beste (Score)", "Letzte (Datum)"],
                horizontal=True,
                key="wm_m_sort_v2",
            )
        with f3:
            wm_search = st.text_input("Spieler suchen:", placeholder="z. B. Doets, Wattimena, Littler", key="wm_search_v2")

        df_view = df_wm_matches
        if wm_round_sel != "Alle Runden":
            df_view = df_view.filter(pl.col("round") == wm_round_sel)
        if wm_search.strip():
            needle = wm_search.strip().lower()
            df_view = df_view.filter(pl.col("match_label").str.to_lowercase().str.contains(needle))
        if wm_sort_mode.startswith("Letzte"):
            df_view = df_view.sort(["date", "match_id"], descending=[True, True])
        else:
            df_view = df_view.sort("match_score", descending=True)

        # Side-by-Side Split: Links Tabelle, Rechts Match-Inspector (Zero Scroll!)
        c_tbl, c_det = st.columns([1.42, 1.0], gap="medium")
        with c_tbl:
            wm_match_sel = st.dataframe(
                df_view.with_row_index("#", offset=1)
                .select(
                    [
                        "#",
                        pl.col("date").alias("Datum"),
                        pl.col("round").alias("Runde"),
                        pl.col("match_score").alias("Score"),
                        pl.col("match_label").alias("Match (Saetze)"),
                        pl.col("set_scores_str").alias("Satz-Legs"),
                        pl.col("total_legs").alias("Legs"),
                        pl.col("sudden_death").alias("SD"),
                        pl.col("upset").alias("Upset"),
                    ]
                )
                .to_pandas(),
                width="stretch",
                hide_index=True,
                height=ctx.chart_h_tall,
                on_select="rerun",
                selection_mode="single-row",
                key="wm_all_matches_table_v2",
            )

        with c_det, st.container(border=True):
            sel_rows = wm_match_sel.selection.rows if wm_match_sel and wm_match_sel.selection else []
            m_idx = min(sel_rows[0], len(df_view) - 1) if (sel_rows and len(df_view) > 0) else 0
            if len(df_view) == 0:
                st.info("Kein WM-Spiel fuer diesen Filter gefunden.")
            else:
                mf = df_view.row(m_idx, named=True)
                st.markdown(
                    f'<div class="panel-kicker">{html.escape(str(mf["round"]))} • {html.escape(str(mf["date"]))}</div>'
                    f'<div class="panel-title">{html.escape(str(mf["match_label"]))}</div>'
                    f'<div class="panel-sub">Satz-Legs: {html.escape(str(mf["set_scores_str"]))}</div>',
                    unsafe_allow_html=True,
                )
                mk1, mk2, mk3 = st.columns(3)
                mk1.metric("WM Score", f"{mf['match_score']:.1f}")
                mk2.metric("Legs", f"{mf['total_legs']}", f"{mf['set_deciders']}x 3:2", delta_color="off")
                status_txt = "Sudden Death" if mf["sudden_death"] else ("Tie-Break" if mf["tiebreak"] else ("Upset" if mf["upset"] else "Regulaer"))
                mk3.metric("Status", status_txt, f"Comeback: {mf['comeback_sets']}", delta_color="off")

                m_cats = ["Satz-Drama", "Leg-Intensitaet", "Niveau", "Highlights", "WM-Prestige"]
                m_vals = [
                    mf["pillar_suspense"],
                    mf["pillar_leg_drama"],
                    mf["pillar_quality"],
                    mf["pillar_highlights"],
                    mf["pillar_prestige"],
                ]
                fig_mr = go.Figure()
                fig_mr.add_trace(
                    go.Scatterpolar(
                        r=m_vals + [m_vals[0]],
                        theta=m_cats + [m_cats[0]],
                        fill="toself",
                        line={"color": "#38BDF8", "width": 2.2},
                        fillcolor="rgba(56, 189, 248, 0.20)",
                    )
                )
                fig_mr.update_layout(
                    polar={
                        "bgcolor": "rgba(6, 10, 21, 0.72)",
                        "radialaxis": {"visible": True, "range": [0, 100], "gridcolor": "rgba(96, 165, 250, 0.16)"},
                        "angularaxis": {"gridcolor": "rgba(96, 165, 250, 0.16)"},
                    },
                    margin={"l": 26, "r": 26, "t": 18, "b": 18},
                )
                st.plotly_chart(style_fig(fig_mr, height=275), width="stretch")

    # =========================================================================
    # SUBVIEW 3: SESSION-RANGLISTE (SIDE-BY-SIDE: LINKS RANKING, RECHTS SPIELE!)
    # =========================================================================
    else:
        render_subview_header(
            f"WM 2027 • {len(df_wm_sessions)} gespielte Sessions",
            "WM 2027 Session-Rangliste & Einzelspiel-Drilldown",
            "Klicke links auf eine Session (Balken oder Zeile) — rechts erscheinen sofort alle Einzelspiele dieser Session ohne Scrollen.",
            """
            **Berechnung des WM Session Scores (`0–100`):**
            `Session Score = sum(Match Scores aller beendeten Spiele der Session) / Anzahl Spiele der Session`
            - Jeder Klick auf einen Balken links oder eine Zeile in der 25-Sessions-Tabelle oeffnet rechts alle Einzelspiele dieser Session mit ihren exakten Satz-Legs und Einzel-Scores.
            """,
        )

        sess_raw_by_id = {s["session_id"]: s for s in wm_full_data.get("sessions", [])}
        sess_id_list = df_wm_sessions["session_id"].to_list()
        sess_name_to_id = dict(zip(df_wm_sessions["session_name"].to_list(), sess_id_list, strict=False))
        if (
            "wm_active_session_id" not in st.session_state
            or st.session_state["wm_active_session_id"] not in sess_id_list
        ):
            st.session_state["wm_active_session_id"] = sess_id_list[0]

        c_left, c_right = st.columns([1.08, 1.15], gap="medium")
        bar_clicked_id = None
        tbl_clicked_id = None

        with c_left:
            left_mode = st.pills(
                "Session-Ansicht links",
                options=["Top-15 Diagramm (Klick)", "Alle 25 Sessions (Tabelle)"],
                default="Top-15 Diagramm (Klick)",
                required=True,
                label_visibility="collapsed",
                key="wm_sess_left_mode",
            )
            if left_mode.startswith("Top-15"):
                fig_sess = px.bar(
                    df_wm_sessions.head(15).to_pandas(),
                    x="session_score",
                    y="session_name",
                    orientation="h",
                    color="session_score",
                    color_continuous_scale=[[0, "#1E3A8A"], [0.5, "#3B82F6"], [1, "#38BDF8"]],
                    text="session_score",
                    title="Top 15 Sessions (Balken anklicken fuer Spiele)",
                    labels={"session_score": "Session Score", "session_name": ""},
                    hover_data=["matches_count", "best_match", "total_legs"],
                )
                fig_sess.update_layout(yaxis={"categoryorder": "total ascending"}, coloraxis_showscale=False)
                bar_sel = st.plotly_chart(
                    style_fig(fig_sess, height=ctx.chart_h_tall),
                    width="stretch",
                    on_select="rerun",
                    selection_mode="points",
                    key="wm_sess_bar_v2",
                )
                bar_pts = bar_sel.selection.points if bar_sel and bar_sel.selection else []
                bar_name = str(bar_pts[0].get("y")) if bar_pts and bar_pts[0].get("y") else None
                bar_clicked_id = sess_name_to_id.get(bar_name) if bar_name else None
            else:
                sess_sel = st.dataframe(
                    df_wm_sessions.with_row_index("Rang", offset=1)
                    .select(
                        [
                            "Rang",
                            pl.col("session_name").alias("Session"),
                            pl.col("session_score").alias("Score"),
                            pl.col("matches_count").alias("Sp."),
                            pl.col("total_legs").alias("Legs"),
                        ]
                    )
                    .to_pandas(),
                    width="stretch",
                    hide_index=True,
                    height=ctx.chart_h_tall,
                    on_select="rerun",
                    selection_mode="single-row",
                    key="wm_sess_tbl_v2",
                )
                sel_rows = sess_sel.selection.rows if sess_sel and sess_sel.selection else []
                tbl_clicked_id = (
                    sess_id_list[sel_rows[0]]
                    if sel_rows and 0 <= sel_rows[0] < len(sess_id_list)
                    else None
                )

        if bar_clicked_id and bar_clicked_id != st.session_state.get("_wm_prev_bar_v2"):
            st.session_state["wm_active_session_id"] = bar_clicked_id
            st.session_state["wm_sess_drop_v2"] = bar_clicked_id
        st.session_state["_wm_prev_bar_v2"] = bar_clicked_id

        if tbl_clicked_id and tbl_clicked_id != st.session_state.get("_wm_prev_tbl_v2"):
            st.session_state["wm_active_session_id"] = tbl_clicked_id
            st.session_state["wm_sess_drop_v2"] = tbl_clicked_id
        st.session_state["_wm_prev_tbl_v2"] = tbl_clicked_id

        with c_right, st.container(border=True):
            sess_label_map = {
                row["session_id"]: f"#{i + 1} | {row['session_name']} ({row['session_score']:.1f})"
                for i, row in enumerate(df_wm_sessions.to_dicts())
            }
            cur_sid = st.session_state["wm_active_session_id"]
            cur_idx = sess_id_list.index(cur_sid) if cur_sid in sess_id_list else 0
            picked_sid = st.selectbox(
                "Gewaehlte Session:",
                options=sess_id_list,
                index=cur_idx,
                format_func=lambda sid: sess_label_map.get(sid, sid),
                key="wm_sess_drop_v2",
                label_visibility="collapsed",
            )
            if picked_sid != st.session_state.get("_wm_prev_drop_v2"):
                st.session_state["wm_active_session_id"] = picked_sid
            st.session_state["_wm_prev_drop_v2"] = picked_sid

            active_sid = st.session_state["wm_active_session_id"]
            chosen_sess = df_wm_sessions.filter(pl.col("session_id") == active_sid).row(0, named=True)
            df_detail = df_wm_matches.filter(pl.col("session_id") == active_sid).sort("match_score", descending=True)

            sk1, sk2, sk3 = st.columns(3)
            sk1.metric("Session Score", f"{chosen_sess['session_score']:.1f} / 100")
            sk2.metric("Spiele / Legs", f"{chosen_sess['matches_count']} Sp. • {chosen_sess['total_legs']} L.")
            sk3.metric("Top-Spiel", f"{chosen_sess['best_match_score']:.1f}", chosen_sess["best_match"], delta_color="off")

            st.dataframe(
                df_detail.with_row_index("#", offset=1)
                .select(
                    [
                        "#",
                        pl.col("match_label").alias("Match (Saetze)"),
                        pl.col("match_score").alias("Score"),
                        pl.col("set_scores_str").alias("Satz-Legs"),
                        pl.col("total_legs").alias("Legs"),
                        pl.col("set_deciders").alias("3:2"),
                        pl.col("sudden_death").alias("SD"),
                        pl.col("upset").alias("Upset"),
                    ]
                )
                .to_pandas(),
                width="stretch",
                hide_index=True,
                height=305,
            )

            upcoming = sess_raw_by_id.get(active_sid, {}).get("upcoming", [])
            if upcoming:
                up_str = ", ".join(f"{u['player1']} vs. {u['player2']}" for u in upcoming)
                st.caption(f"Noch ausstehend / Live in dieser Session: {up_str}")
